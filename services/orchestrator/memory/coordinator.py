"""
Orchestrator — Memory Coordinator
Orchestrates reads/writes across all three memory tiers:
  - Short-term: Redis (conversation window)
  - Long-term:  PostgreSQL (user profile, preferences, summaries)
  - Semantic:   Qdrant (contextually relevant memories)
"""
import logging
import os
import sys
import json
import re
from typing import Optional

def _strip_tool_result_prefix(text: str) -> str:
    """
    Remove 'TOOL EXECUTION RESULT (from '...'):' prefix that the LLM 
    sometimes includes verbatim in its final response.
    Handles optional leading whitespace and newlines after the colon.
    """
    if not text:
        return text
    pattern = r"^TOOL EXECUTION RESULT \(from '[^']+'\):\s*"
    return re.sub(pattern, "", text.strip(), flags=re.IGNORECASE)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))

from services.memory.short_term import get_short_term_memory
from services.memory.long_term import get_long_term_memory
from services.memory.semantic import get_semantic_memory

logger = logging.getLogger(__name__)


def _is_tool_call_content(content: str) -> bool:
    """Returns True if a message content is a raw tool_call JSON blob (not user-visible)."""
    if not content:
        return False
    try:
        parsed = json.loads(content)
        return isinstance(parsed, dict) and ("tool_call" in parsed or "tool_calls" in parsed or "function_call" in parsed)
    except (json.JSONDecodeError, ValueError):
        return False


class MemoryCoordinator:
    """Unified interface for all memory operations in the orchestrator."""

    def __init__(self):
        self.short_term = get_short_term_memory()
        self.long_term = get_long_term_memory()
        self.semantic = get_semantic_memory()
        self._embedding_model = None

    def _get_embedding_model(self):
        if self._embedding_model is None:
            from sentence_transformers import SentenceTransformer
            self._embedding_model = SentenceTransformer("multi-qa-MiniLM-L6-cos-v1")
        return self._embedding_model

    async def load_session(self, session_id: str, user_id: str, tenant_id: str) -> dict:
        """
        Load all memory layers for a session.
        Returns combined context dict.
        """
        # Short-term: conversation history
        history = await self.short_term.get_history(session_id)
        if not history:
            try:
                # Warm from PG if Redis is empty
                pg_history = await self.long_term.get_messages(session_id, limit=20)
                # Filter out tool_call JSON rows before loading into context
                history = [
                    {"role": m["role"], "content": m["content"]}
                    for m in pg_history
                    if not _is_tool_call_content(m["content"])
                ]
                for msg in history:
                    await self.short_term.add_message(session_id, msg["role"], msg["content"])
            except Exception as e:
                logger.warning(f"[MemCoord] Could not warm history from LT: {e}")

        context = await self.short_term.get_context(session_id)

        # Long-term: user preferences
        preferences = {}
        try:
            preferences = await self.long_term.get_preferences(user_id)
        except Exception as e:
            logger.warning(f"[MemCoord] Could not load LT preferences: {e}")

        # Semantic context (cross-session facts)
        semantic_context = ""
        try:
            # Query embedding based on last message if exists, else zero vector
            query_text = history[-1]["content"] if history else "user profile"
            model = self._get_embedding_model()
            query_embedding = model.encode(query_text).tolist()
            
            memories = await self.semantic.search(query_embedding, user_id, tenant_id, top_k=3)
            if memories:
                facts = [m["content"] for m in memories]
                semantic_context = "Relevant past facts:\n" + "\n".join(f"- {f}" for f in facts)
        except Exception as e:
            logger.warning(f"[MemCoord] Could not retrieve semantic memory: {e}")

        # Recent conversation summaries for context enrichment
        recent_summaries = []
        try:
            recent_summaries = await self.long_term.get_recent_summaries(user_id, limit=3)
        except Exception as e:
            logger.warning(f"[MemCoord] Could not load summaries: {e}")

        return {
            "history": history,
            "context": context,
            "preferences": preferences,
            "recent_summaries": recent_summaries,
            "semantic_context": semantic_context,
        }

    async def save_turn(
        self,
        session_id: str,
        user_id: str,
        tenant_id: str,
        user_message: str,
        assistant_response: str,
        intent: str,
        session_context: dict,
        agent_used: str = "",
        assistant_role: str = "assistant",
        tool_call_json: Optional[str] = None
    ) -> None:
        """Persist user turn to short-term memory and update context."""
        assistant_response = _strip_tool_result_prefix(assistant_response)
        await self.short_term.add_message(session_id, "user", user_message)
        await self.long_term.save_message(session_id, user_id, "user", user_message, intent, "")
        
        if tool_call_json:
            # Save tool call JSON to Redis only (for LLM context within session)
            # but NEVER to PostgreSQL (it must not appear in user-visible history)
            await self.short_term.add_message(session_id, "assistant", tool_call_json)
            
            # Save only the clean human-readable response to both tiers
            await self.short_term.add_message(session_id, "assistant", assistant_response)
            await self.long_term.save_message(session_id, user_id, "assistant", assistant_response, intent, agent_used)
        else:
            await self.short_term.add_message(session_id, assistant_role, assistant_response)
            await self.long_term.save_message(session_id, user_id, assistant_role, assistant_response, intent, agent_used)

        try:
            await self.long_term.update_session_activity(session_id)
        except Exception as e:
            logger.error(f"[MemCoord] Failed to update session activity: {e}")

        await self.short_term.set_context(session_id, {
            **session_context,
            "last_intent": intent,
            "last_user_message": user_message,
        })

    async def save_session_summary(
        self,
        session_id: str,
        user_id: str,
        tenant_id: str,
        summary: str,
        intent: str,
        agent_used: str,
    ) -> None:
        """Persist session summary to long-term memory."""
        try:
            await self.long_term.save_conversation_summary(
                session_id=session_id,
                user_id=user_id,
                tenant_id=tenant_id,
                summary=summary,
                intent=intent,
                agent_used=agent_used,
            )
        except Exception as e:
            logger.error(f"[MemCoord] Failed to save summary: {e}")
    async def ensure_user(
        self,
        user_id: str,
        channel: str,
        tenant_id: str,
        display_name: Optional[str] = None,
    ) -> None:
        """Upsert user record in long-term memory."""
        try:
            await self.long_term.upsert_user(
                user_id=user_id,
                channel=channel,
                tenant_id=tenant_id,
                display_name=display_name,
            )
        except Exception as e:
            logger.warning(f"[MemCoord] Could not upsert user: {e}")
