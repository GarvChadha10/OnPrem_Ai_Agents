"""
Orchestrator — LangGraph Nodes
Implements the node functions that manipulate AgentState.
"""
import logging
import os
import sys
import httpx
from typing import Dict, Any

from services.orchestrator.graph.state import AgentState
from services.orchestrator.intent.classifier import IntentClassifier
from services.orchestrator.tenant.detector import TenantDetector
from services.orchestrator.memory.coordinator import MemoryCoordinator, _strip_tool_result_prefix
from services.data.user_resolver import UserResolver

logger = logging.getLogger(__name__)

# Service urls
KNOWLEDGE_SERVICE_URL = os.getenv("KNOWLEDGE_SERVICE_URL", "http://knowledge:8004")
AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "http://agent:8003")
INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "change-this-to-a-random-secret-key")

intent_classifier = IntentClassifier()
tenant_detector = TenantDetector()
memory_coordinator = MemoryCoordinator()

_background_tasks: set = set()

def _spawn_background(coro):
    import asyncio
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return task


async def initialize_and_load_memory(state: AgentState) -> Dict[str, Any]:
    """Node: Load session memory, preferences, and details."""
    session_id = state.get("session_id")
    user_id = state.get("user_id")
    channel = state.get("channel", "web")
    tenant_id = state.get("tenant_id", "enterprise_corp")

    logger.info(f"[Node: load_memory] Session={session_id}, User={user_id}")

    # Ensure user exists in PG
    await memory_coordinator.ensure_user(user_id, channel, tenant_id)

    # Ensure session exists
    session = await memory_coordinator.long_term.create_session(session_id, user_id, tenant_id)

    # Load session state
    mem = await memory_coordinator.load_session(session_id, user_id, tenant_id)

    # Resolve user profile
    user_profile = UserResolver.instance().get_user(user_id) or {}

    return {
        "conversation_history": mem.get("history", []),
        "user_preferences": mem.get("preferences", {}),
        "short_term_context": mem.get("context", {}),
        "semantic_context": mem.get("semantic_context", ""),
        "session_title": session.get("title"),
        "session_turn_count": session.get("message_count", 0),
        "user_profile": user_profile
    }


async def detect_tenant_node(state: AgentState) -> Dict[str, Any]:
    """Node: Identify tenant context from request."""
    raw_message = state.get("raw_message")
    user_id = state.get("user_id")
    channel = state.get("channel")

    res = await tenant_detector.detect(raw_message, user_id, channel)
    return {
        "tenant_id": res["tenant_id"],
    }


async def classify_intent_node(state: AgentState) -> Dict[str, Any]:
    """Node: Classify intent of user query."""
    raw_message = state.get("raw_message")
    history = state.get("conversation_history", [])
    session_context = state.get("short_term_context", {})

    # ── Context-carryover detection ───────────────────────────────────────────
    # Short vague follow-ups ("tell me more about it", "can you explain that")
    # must NOT be classified in isolation — "it" / "that" matches IT intents.
    # We read last_intent from the Redis session context (set by save_turn).
    def _is_followup(msg: str) -> bool:
        import re
        msg_lower = msg.strip().lower()
        words = msg_lower.split()
        FOLLOWUP_KEYWORDS = {
            "more", "elaborate", "explain", "continue", "expand",
            "detail", "details", "further", "clarify", "go on",
            "about it", "about that", "about this",
        }
        PRONOUN_PATTERNS = [
            r"\babout\s+(it|that|this|these|those)\b",
        ]
        if len(words) <= 10:
            for kw in FOLLOWUP_KEYWORDS:
                if kw in msg_lower:
                    return True
            for pat in PRONOUN_PATTERNS:
                if re.search(pat, msg_lower):
                    return True
        return False

    inherited_intent = None
    if _is_followup(raw_message):
        last_intent = session_context.get("last_intent")
        # Only carry over meaningful HR/IT intents (not small_talk / unknown)
        CARRYOVER_ALLOWED = {
            "hr_leave", "hr_profile", "hr_payroll", "hr_benefits",
            "hr_policy", "hr_complaint", "it_support"
        }
        if last_intent and last_intent in CARRYOVER_ALLOWED:
            inherited_intent = last_intent
            logger.info(
                f"[Classifier] Context-carryover: follow-up detected — "
                f"inheriting intent '{inherited_intent}' from session context"
            )

    if inherited_intent:
        res = {"intent": inherited_intent, "intents": [inherited_intent],
               "confidence": 0.9, "reasoning": "Context carryover from previous turn"}
        # Enrich the query with the last meaningful user topic so agents
        # (policy_search, etc.) can find the right content.
        last_topic = session_context.get("last_user_message", "")
        enriched_message = last_topic if last_topic else raw_message
    else:
        res = await intent_classifier.classify(raw_message, history)
        enriched_message = raw_message

    intent = res.get("intent", "knowledge_query")
    # ── End context-carryover ─────────────────────────────────────────────────

    # Map intent to agent
    agent_mapping = {
        "hr_leave": "hr_agent",
        "hr_profile": "hr_agent",
        "hr_payroll": "hr_agent",
        "hr_benefits": "hr_agent",
        "hr_policy": "hr_agent",
        "hr_complaint": "hr_agent",
        "it_support": "it_agent",
        "small_talk": "hr_agent",
        "escalation": "hr_agent",
        "out_of_scope": "hr_agent",
        "knowledge_query": "kb_agent"
    }
    target_agent = agent_mapping.get(intent, "kb_agent")

    return {
        "intent": intent,
        "classified_intents": res.get("intents", [intent]),
        "intent_confidence": res.get("confidence", 0.0),
        "target_agent": target_agent,
        "routing_reason": f"Classified intent: {intent}",
        # Pass enriched_message through state for execute_agent_node to use
        "raw_message": enriched_message if inherited_intent else raw_message,
    }



async def retrieve_knowledge_node(state: AgentState) -> Dict[str, Any]:
    """Node: Query knowledge base if needed for the intent."""
    intent = state.get("intent")
    raw_message = state.get("raw_message")
    tenant_id = state.get("tenant_id", "default")

    # Only run retrieval for informational queries
    # Note: "hr_policy" is excluded because hr_agent.policy_search owns retrieval end-to-end.
    if intent not in ["it_support", "knowledge_query"]:
        return {
            "formatted_context": "",
            "retrieved_chunks": [],
        }

    logger.info(f"[Node: retrieve] Retrieving context for query: '{raw_message[:40]}...'")

    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{KNOWLEDGE_SERVICE_URL}/retrieve",
                json={
                    "query": raw_message,
                    "tenant_id": tenant_id,
                    "top_k": 3,
                    "score_threshold": 0.55,
                },
                timeout=10.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "formatted_context": data.get("context", ""),
                    "retrieved_chunks": data.get("results", []),
                }
            else:
                logger.error(f"[Node: retrieve] KB service error: {resp.status_code} - {resp.text}")
        except Exception as e:
            logger.error(f"[Node: retrieve] Failed to call Knowledge Service: {e}")

    return {
        "formatted_context": "Failed to retrieve knowledge context.",
        "retrieved_chunks": [],
    }


async def execute_agent_node(state: AgentState) -> Dict[str, Any]:
    """Node: Route request to routed agent and get execution result."""
    agent_id = state.get("target_agent")
    tenant_id = state.get("tenant_id")
    user_id = state.get("user_id")
    raw_message = state.get("raw_message")
    history = state.get("conversation_history", [])
    context = state.get("formatted_context", "")
    semantic_ctx = state.get("semantic_context", "")
    if semantic_ctx:
        context = f"{semantic_ctx}\n\n---\n\n{context}"
    preferences = state.get("user_preferences", {})

    logger.info(f"[Node: execute_agent] Invoking agent '{agent_id}'")

    headers = {"X-API-Key": INTERNAL_API_KEY}
    payload = {
        "agent_id": agent_id,
        "tenant_id": tenant_id,
        "user_id": user_id,
        "session_id": state.get("session_id"),
        "user_message": raw_message,
        "history": [
            {"role": m["role"], "content": m["content"]}
            for m in history[-20:]
            if not (m.get("content", "").strip().startswith("{") and "tool_call" in m.get("content", ""))
        ],
        "context": context,
        "user_preferences": preferences,
        "intents": state.get("classified_intents", []),
        "pdf_mode": state.get("pdf_mode", False),
    }

    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                f"{AGENT_SERVICE_URL}/execute",
                json=payload,
                headers=headers,
                timeout=120.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                status = data.get("status")
                pdf_url = data.get("pdf_url")

                if status == "respond":
                    response_text = data.get("response", "")
                    response_text = _strip_tool_result_prefix(response_text)
                    return {
                        "agent_response": response_text,
                        "final_response": response_text,
                        "pdf_url": pdf_url,
                    }
                elif status == "tool_call":
                    # Tool executed inside agent service, return confirmation or intermediate text
                    tool_call = data.get("tool_call")
                    tool_result = data.get("tool_result")
                    logger.info(f"[Node: execute_agent] Agent executed tool: {tool_call}")

                    # Format a message informing the user about the action taken
                    # Let's generate a final response telling them it succeeded.
                    msg = tool_result.get("message", "Action completed.")
                    return {
                        "tool_calls": [tool_call] if tool_call else [],
                        "tool_results": [tool_result] if tool_result else [],
                        "agent_response": msg,
                        "final_response": msg,
                        "pdf_url": pdf_url,
                    }
                else:
                    err = data.get("error", "Unknown agent execute status")
                    return {"error": err, "final_response": f"Error: {err}"}
            else:
                logger.error(f"[Node: execute_agent] Agent service status error: {resp.status_code} - {resp.text}")
                return {"error": "Agent service returned an error status."}
        except Exception as e:
            logger.error(f"[Node: execute_agent] Agent communication failure: {e}")
            return {"error": f"Agent communication failed: {str(e)}"}


async def _generate_and_set_title(session_id: str, raw_message: str, final_response: str) -> None:
    logger.info(f"[Title] Generating title for session {session_id}")
    # Phase 1 heuristic
    words = [w for w in raw_message.split() if len(w) > 3][:6]
    title = " ".join(words).title() if words else "New Conversation"
    try:
        await memory_coordinator.long_term.update_session_title(session_id, title)
    except Exception as e:
        logger.warning(f"[Title] Failed to set title: {e}")

async def persist_and_summarize(state: AgentState) -> Dict[str, Any]:
    """Node: Save the conversation turn, and generate summary asynchronously."""
    import asyncio
    session_id = state.get("session_id")
    user_id = state.get("user_id")
    tenant_id = state.get("tenant_id")
    raw_message = state.get("raw_message")
    final_response = state.get("final_response", "Sorry, I encountered an internal error.")
    intent = state.get("intent")
    target_agent = state.get("target_agent")
    context = state.get("short_term_context", {})
    turn_count = state.get("session_turn_count", 0)

    # Save to short term memory
    import json
    history_response = final_response
    tool_call_json_str = None
    if state.get("tool_calls"):
        tool_name = state.get("tool_calls")[0]["name"]
        tool_call_json_str = json.dumps({"tool_call": state.get("tool_calls")[0]}, indent=2)
        history_response = f"TOOL EXECUTION RESULT (from '{tool_name}'):\n{final_response}"

    # [Fix 2 Diagnostic] Log message content lengths before persistence so we can
    # trace exactly where an empty-bubble turn originates.
    logger.info(
        f"[Persist] raw_message len={len(raw_message or '')} "
        f"repr={raw_message!r:.200}"
    )
    logger.info(
        f"[Persist] final_response len={len(final_response or '')} "
        f"repr={final_response!r:.200}"
    )
    logger.info(
        f"[Persist] history_response len={len(history_response or '')} "
        f"repr={history_response!r:.200}"
    )

    await memory_coordinator.save_turn(
        session_id=session_id,
        user_id=user_id,
        tenant_id=tenant_id,
        user_message=raw_message,
        assistant_response=history_response,
        intent=intent,
        session_context=context,
        agent_used=target_agent,
        tool_call_json=tool_call_json_str
    )

    if turn_count == 0:
        _spawn_background(
            _generate_and_set_title(session_id, raw_message, final_response)
        )

    if turn_count > 0 and turn_count % 10 == 0:
        history = state.get("conversation_history", [])
        intents = list(set([m.get("intent", "") for m in history if m.get("intent")]))
        summary = f"Conversation about {intent}. User asked: {raw_message[:100]}. Key topics: {', '.join(intents)}."
        _spawn_background(
            memory_coordinator.save_session_summary(
                session_id=session_id,
                user_id=user_id,
                tenant_id=tenant_id,
                summary=summary,
                intent=intent,
                agent_used=target_agent,
            )
        )

    return {"response_metadata": {"persisted": True}}
