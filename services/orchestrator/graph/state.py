"""
Orchestrator — LangGraph AgentState
Defines the typed state that flows through every node in the workflow graph.
"""
from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
import operator


class AgentState(TypedDict):
    # ── Input ────────────────────────────────────────
    session_id: str
    user_id: str
    channel: str                        # whatsapp | web | voice
    raw_message: str                    # original user input
    tenant_id: str

    # ── Session metadata ──────────────────────────────────────
    session_title: Optional[str]           # auto-generated title
    session_turn_count: int                # total messages in this session

    # ── Semantic context ──────────────────────────────────────
    semantic_context: str                  # relevant memories from Qdrant

    # ── Classification results ────────────────────────
    intent: str                         # reservation | order | hr | it | kb | ...
    classified_intents: list[str]       # list of intents from classifier
    intent_confidence: float
    sub_intents: list[str]
    pdf_mode: bool
    pdf_url: Optional[str]

    # ── Context & Memory ──────────────────────────────
    conversation_history: list[dict]    # [{role, content}, ...]
    user_preferences: dict
    short_term_context: dict            # redis session context
    retrieved_chunks: list[dict]        # RAG results
    formatted_context: str             # combined context string for LLM
    user_profile: dict                 # Decoded from JWT, injected at load_memory node

    # ── Routing ───────────────────────────────────────
    target_agent: str                   # hr_agent | it_agent | kb_agent
    routing_reason: str

    # ── Tool execution ────────────────────────────────
    tool_calls: Annotated[list[dict], operator.add]
    tool_results: Annotated[list[dict], operator.add]

    # ── Response ──────────────────────────────────────
    agent_response: str
    final_response: str
    response_metadata: dict

    # ── Control flow ─────────────────────────────────
    error: Optional[str]
    should_escalate: bool
    iteration_count: int
