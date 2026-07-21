"""
Orchestrator Service — FastAPI Application (Layer 4)
Exposes an endpoint to run the compiled LangGraph workflow.
"""
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.orchestrator.graph.workflow import orchestrator_graph
from services.memory.long_term import get_long_term_memory

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Orchestrator Service starting...")
    lt = get_long_term_memory()
    await lt.run_migrations()
    
    from services.orchestrator.intent.store import IntentStore
    from services.orchestrator.intent.seed_intents import seed_qdrant
    store = IntentStore.instance()
    if not store.check_is_seeded():
        logger.warning("[Startup] Intent collection is empty — auto-seeding now.")
        seed_qdrant(force=True)
        logger.info("[Startup] Intent seeding complete.")
        
    yield
    logger.info("Orchestrator Service shutting down.")


app = FastAPI(
    title="Central Orchestrator Service",
    description="LangGraph routing, intent classification, and multi-agent coordination",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Models ──────────────────────────────────────────────────────────────────

class OrchestrateRequest(BaseModel):
    session_id: str
    user_id: str
    channel: str = "web"
    message: str
    pdf_mode: bool = False


class CreateSessionRequest(BaseModel):
    user_id: str
    tenant_id: str = "enterprise_corp"
    session_id: Optional[str] = None


class OrchestrateResponse(BaseModel):
    session_id: str
    response: str
    intent: str
    target_agent: str
    tenant_id: str
    pdf_url: Optional[str] = None


class SensitiveGrievanceRequest(BaseModel):
    user_id: str
    tenant_id: str = "enterprise_corp"
    severity: str
    what_happened: str
    where_it_happened: str
    accused_name: Optional[str] = None


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "orchestrator"}

@app.post("/api/sessions")
async def create_session(req: CreateSessionRequest):
    lt = get_long_term_memory()
    import uuid
    sid = req.session_id or str(uuid.uuid4())
    session = await lt.create_session(sid, req.user_id, req.tenant_id)
    return session

@app.get("/api/sessions/{user_id}")
async def list_sessions(user_id: str, tenant_id: str = "enterprise_corp"):
    lt = get_long_term_memory()
    sessions = await lt.list_sessions(user_id, tenant_id)
    
    # Group by time period
    from datetime import datetime, timezone, timedelta
    now = datetime.now(timezone.utc)
    
    grouped = {
        "today": [],
        "yesterday": [],
        "this_week": [],
        "earlier": []
    }
    
    for s in sessions:
        if s.get("message_count", 0) == 0:
            continue
            
        dt = s.get("last_message_at") or s.get("created_at")
        if not dt: continue
        diff = (now - dt).days
        if diff == 0:
            grouped["today"].append(s)
        elif diff == 1:
            grouped["yesterday"].append(s)
        elif diff < 7:
            grouped["this_week"].append(s)
        else:
            grouped["earlier"].append(s)
            
    return grouped

@app.get("/api/sessions/{session_id}/messages")
async def get_session_messages(session_id: str, user_id: str):
    lt = get_long_term_memory()
    messages = await lt.get_messages(session_id)
    return messages

@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str):
    lt = get_long_term_memory()
    await lt.archive_session(session_id)
    return {"status": "archived", "session_id": session_id}


@app.post("/api/tickets/sensitive")
async def create_sensitive_ticket(req: SensitiveGrievanceRequest):
    from services.db.ticket_store import TicketStore
    from services.data.user_resolver import UserResolver
    
    resolver = UserResolver.instance()
    user = resolver.get_user(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    accused_user_id = None
    if req.accused_name:
        matches = resolver.search_users(req.accused_name, req.tenant_id)
        if matches:
            accused_user_id = matches[0]["user_id"]
            
    title = f"Sensitive Grievance — {req.severity.upper()} — Filed by {user['full_name']}"
    data = {
        "severity": req.severity,
        "what_happened": req.what_happened,
        "where_it_happened": req.where_it_happened,
        "accused_user_id": accused_user_id,
        "accused_name": req.accused_name,
        "is_sensitive": True
    }
    
    store = TicketStore()
    ticket = await store.create_ticket(
        ticket_type="complaint",
        created_by=req.user_id,
        tenant_id=req.tenant_id,
        title=title,
        data=data,
        assigned_portal="hr_portal",
        assigned_to=None,
        priority=req.severity
    )
    return ticket


@app.post("/api/orchestrate", response_model=OrchestrateResponse, summary="Orchestrate request")
async def orchestrate(req: OrchestrateRequest):
    # Guard: never run the graph with an empty user message — an empty raw_message
    # causes the LLM to hallucinate by generating what it thinks the user would say
    # next (from conversation history context), producing nonsensical assistant replies.
    if not req.message or not req.message.strip():
        logger.warning(f"[Orchestrate] Received empty message for session={req.session_id}. Ignoring.")
        raise HTTPException(status_code=400, detail="Message must not be empty.")

    logger.info(f"[Orchestrate] session={req.session_id} channel={req.channel} msg='{req.message[:50]}'")

    # Initial state
    inputs = {
        "session_id": req.session_id,
        "user_id": req.user_id,
        "channel": req.channel,
        "raw_message": req.message,
        "pdf_mode": req.pdf_mode,
        "tenant_id": "default",
        "intent": "",
        "classified_intents": [],
        "intent_confidence": 0.0,
        "sub_intents": [],
        "conversation_history": [],
        "user_preferences": {},
        "short_term_context": {},
        "retrieved_chunks": [],
        "formatted_context": "",
        "target_agent": "",
        "routing_reason": "",
        "tool_calls": [],
        "tool_results": [],
        "agent_response": "",
        "final_response": "",
        "response_metadata": {},
        "error": None,
        "should_escalate": False,
        "iteration_count": 0,
    }

    try:
        # Run state machine graph
        final_state = await orchestrator_graph.ainvoke(inputs)

        # Check for errors in state
        if final_state.get("error"):
            logger.error(f"[Orchestrate] State contains error: {final_state['error']}")
            raise HTTPException(status_code=500, detail=final_state["error"])

        return OrchestrateResponse(
            session_id=final_state.get("session_id"),
            response=final_state.get("final_response", "No response generated."),
            intent=final_state.get("intent", "unknown"),
            target_agent=final_state.get("target_agent", "unknown"),
            tenant_id=final_state.get("tenant_id", "default"),
            pdf_url=final_state.get("pdf_url"),
        )
    except Exception as e:
        logger.error(f"[Orchestrate] Error in LangGraph run: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Orchestrator failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8002, reload=True)
