"""
Agent Service — FastAPI Application (Layer 5)
Exposes REST endpoints to run specific agents (HR, IT, KB) with session contexts.
"""
import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.agent.hr_agent import HRAgent
from services.agent.it_agent import ITAgent
from services.agent.kb_agent import KBAgent
from services.db.database import init_db
from services.portal.portal_router import portal_router
from services.auth.auth_manager import login as auth_login, get_current_user

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# Instantiation of agent cluster
agents = {
    "hr_agent": HRAgent(),
    "it_agent": ITAgent(),
    "kb_agent": KBAgent(),
}

INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "change-this-to-a-random-secret-key")


def verify_api_key(x_api_key: Optional[str] = Header(None)):
    if x_api_key != INTERNAL_API_KEY:
        raise HTTPException(status_code=403, detail="Forbidden: Invalid Internal API Key")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Agent Service starting...")
    await init_db()
    logger.info("Database initialized.")

    import asyncio
    from services.agent.pdf.manager import PDFManager
    async def hourly_cleanup():
        while True:
            await asyncio.sleep(3600)
            await PDFManager.cleanup_expired()
    asyncio.create_task(hourly_cleanup())

    yield
    logger.info("Agent Service shutting down.")


app = FastAPI(
    title="Tenant Agent Service",
    description="Isolated agent clusters (HR, IT, KB) serving tenant interactions",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(portal_router, prefix="/portal")



# ── Models ──────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str

class AgentExecuteRequest(BaseModel):
    agent_id: str
    tenant_id: str
    user_id: str
    session_id: str = "default_session"
    user_message: str
    history: List[Dict[str, str]] = []
    context: str = ""
    user_preferences: Dict[str, Any] = {}
    intents: List[str] = []
    pdf_mode: bool = False


class AgentExecuteResponse(BaseModel):
    status: str                         # "respond" | "tool_call" | "error"
    response: Optional[str] = None      # Text response if status="respond"
    tool_call: Optional[Dict[str, Any]] = None  # Tool details if status="tool_call"
    tool_result: Optional[Dict[str, Any]] = None  # Tool output if status="tool_call"
    error: Optional[str] = None
    pdf_url: Optional[str] = None


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "agent"}

@app.post("/auth/login")
async def login(body: LoginRequest):
    """
    body: {username: str, password: str}
    Returns: {token: str, user_profile: {...}}
    No API key required — this is the public auth endpoint.
    """
    return auth_login(body.username, body.password)

@app.get("/auth/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    """Returns the decoded user profile from JWT."""
    return current_user


@app.post(
    "/execute",
    response_model=AgentExecuteResponse,
    dependencies=[Depends(verify_api_key)],
    summary="Execute agent turn",
)
async def execute_agent(req: AgentExecuteRequest):
    agent = agents.get(req.agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent '{req.agent_id}' not found.")

    try:
        # Convert history formats to LLMMessage if needed, base_agent handles lists of dicts
        result = await agent.execute(
            tenant_id=req.tenant_id,
            user_id=req.user_id,
            session_id=req.session_id,
            user_message=req.user_message,
            history=req.history,
            context=req.context,
            user_preferences=req.user_preferences,
            intents=req.intents,
            pdf_mode=req.pdf_mode,
        )

        pdf_url = result.get("pdf_url")
        # Only generate PDF in main.py if base_agent didn't already produce one.
        # base_agent._generate_pdf already runs when pdf_mode=True, so this is
        # a fallback for cases where base_agent returned no pdf_url.
        if req.pdf_mode and not pdf_url:
            tool_result = result.get("tool_result")
            if tool_result and tool_result.get("structured_data"):
                try:
                    from services.agent.pdf.manager import PDFManager
                    tool_name = result.get("tool_call", {}).get("name", "unknown")
                    file_id = await PDFManager.generate_pdf(
                        tool_name=tool_name,
                        structured_data=tool_result["structured_data"],
                        tenant_id=req.tenant_id,
                        user_id=req.user_id
                    )
                    pdf_url = f"/api/files/pdf/{file_id}"
                except ValueError as e:
                    logger.warning(f"PDF generation skipped (unmapped tool): {e}")
                except Exception as e:
                    logger.error(f"Failed to generate PDF: {e}", exc_info=True)

        return AgentExecuteResponse(
            status=result["status"],
            response=result.get("response"),
            tool_call=result.get("tool_call"),
            tool_result=result.get("tool_result"),
            error=result.get("error"),
            pdf_url=pdf_url,
        )
    except Exception as e:
        logger.error(f"Error executing agent {req.agent_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/files/pdf/{file_id}")
async def get_pdf_file(file_id: str, current_user: dict = Depends(get_current_user)):
    """Serve a generated PDF file ensuring the user owns it."""
    from services.agent.pdf.manager import PDFManager
    from fastapi.responses import FileResponse
    
    tenant_id = current_user.get("tenant_id", "enterprise_corp")
    user_id = current_user.get("sub") or current_user.get("user_id")
    
    try:
        target_file = PDFManager.get_pdf_path(file_id, user_id, tenant_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="File not found.")
    except PermissionError:
        raise HTTPException(status_code=403, detail="Unauthorized to access this file.")
        
    return FileResponse(
        target_file,
        media_type="application/pdf",
        filename=f"document_{file_id[:8]}.pdf"
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8003, reload=True)
