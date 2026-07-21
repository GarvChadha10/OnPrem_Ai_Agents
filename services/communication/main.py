"""
Communication Service — FastAPI Application (Layer 3)
Entry point exposing WebSocket endpoints for Web Chat and webhook endpoints for WhatsApp.
Integrates session mapping via Redis and routes requests to the Orchestrator.
"""
import logging
import os
from typing import Dict, Any, Optional
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import httpx

from services.communication.session.manager import SessionManager
from services.communication.whatsapp.parser import WhatsAppParser

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Communication Layer",
    description="Exposes WebSockets and WhatsApp Webhooks",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

session_manager = SessionManager()
ORCHESTRATOR_SERVICE_URL = os.getenv("ORCHESTRATOR_SERVICE_URL", "http://orchestrator:8002")

# WhatsApp Config
VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "your-webhook-verify-token")
ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "your-whatsapp-access-token")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "your-phone-number-id")


# ── Active Web Connection Manager ───────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, client_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"[WS] Connected client: {client_id}")

    def disconnect(self, client_id: str, websocket: WebSocket):
        if client_id in self.active_connections:
            if self.active_connections[client_id] == websocket:
                del self.active_connections[client_id]
                logger.info(f"[WS] Disconnected client: {client_id}")

    async def send_message(self, client_id: str, message: Dict[str, Any]):
        if client_id in self.active_connections:
            await self.active_connections[client_id].send_json(message)


ws_manager = ConnectionManager()


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "communication"}


# ── WebSockets for Web Chat ──────────────────────────────────────────────────

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket, 
    client_id: str,
    session_id: Optional[str] = Query(None)
):
    await ws_manager.connect(client_id, websocket)
    active_session_id = await session_manager.get_or_create_session(client_id, session_id=session_id)

    # [Fix 2 Diagnostic] Verify the session_id the frontend requested matches what
    # was actually stored/returned.  A mismatch here means messages are persisted
    # under a different key than what the frontend uses when fetching history.
    logger.info(
        f"[WS] websocket_endpoint: client_id={client_id} "
        f"requested_session_id={session_id!r} "
        f"active_session_id={active_session_id!r} "
        f"match={session_id == active_session_id if session_id else 'N/A (new session)'}"
    )

    try:
        while True:
            import json
            
            # Receive text message from frontend
            data_raw = await websocket.receive_text()
            logger.info(f"[WS] Received text from client {client_id}: {data_raw}")

            message_text = data_raw
            pdf_mode = False
            if data_raw.strip().startswith("{"):
                try:
                    parsed = json.loads(data_raw)
                    if isinstance(parsed, dict):
                        message_text = parsed.get("message", parsed.get("text", data_raw))
                        pdf_mode = parsed.get("pdf_mode", False)
                except json.JSONDecodeError:
                    pass

            # Guard: never forward an empty/whitespace-only message to the orchestrator.
            # Empty messages arrive when the WebSocket reconnects and the frontend
            # fires an event before the user has typed anything. Sending them causes
            # the LLM to hallucinate by continuing from conversation history alone.
            if not message_text or not message_text.strip():
                logger.warning(f"[WS] Ignoring empty message from {client_id}")
                continue

            # Send typing status
            await ws_manager.send_message(client_id, {"status": "typing"})

            # Forwards message to central orchestrator
            actual_user_id = client_id[4:] if client_id.startswith("web_") else client_id
            
            async with httpx.AsyncClient() as client:
                try:
                    resp = await client.post(
                        f"{ORCHESTRATOR_SERVICE_URL}/api/orchestrate",
                        json={
                            "session_id": active_session_id,
                            "user_id": actual_user_id,
                            "channel": "web",
                            "message": message_text,
                            "pdf_mode": pdf_mode,
                        },
                        timeout=120.0,
                    )
                    if resp.status_code == 200:
                        res_data = resp.json()
                        response_msg = res_data.get("response", "")
                        target_agent = res_data.get("target_agent", "")
                        pdf_url = res_data.get("pdf_url")
                        # Send reply to client
                        await ws_manager.send_message(
                            client_id,
                            {
                                "status": "message",
                                "response": response_msg,
                                "sender": "assistant",
                                "agent": target_agent,
                                "pdf_url": pdf_url,
                            },
                        )
                    elif resp.status_code == 400:
                        # Empty or invalid message — swallow silently, no bubble shown to user.
                        logger.warning(f"[WS] Orchestrator rejected message (400) for {client_id}: {resp.text}")
                        continue
                    else:
                        logger.error(f"[WS] Orchestrator error status: {resp.status_code}")
                        await ws_manager.send_message(
                            client_id,
                            {
                                "status": "error",
                                "response": "Sorry, the orchestrator encountered an error.",
                            },
                        )
                except Exception as e:
                    logger.error(f"[WS] Failed to contact orchestrator: {e}")
                    await ws_manager.send_message(
                        client_id,
                        {
                            "status": "error",
                            "response": "Could not connect to orchestrator service.",
                        },
                    )

    except WebSocketDisconnect:
        ws_manager.disconnect(client_id, websocket)


# ── WhatsApp Webhook Endpoints ───────────────────────────────────────────────

@app.get("/api/webhook/whatsapp")
async def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_challenge: Optional[int] = Query(None, alias="hub.challenge"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
):
    """WhatsApp verification endpoint for configuring webhooks in Meta dashboard."""
    if hub_mode == "subscribe" and hub_verify_token == VERIFY_TOKEN:
        logger.info("[WhatsApp] Webhook verified successfully!")
        return Response(content=str(hub_challenge))
    logger.warning("[WhatsApp] Webhook verification failed due to token mismatch.")
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@app.post("/api/webhook/whatsapp")
async def receive_whatsapp_message(request: Request):
    """Handles incoming messages sent from WhatsApp users."""
    payload = await request.json()
    logger.debug(f"[WhatsApp] Webhook payload: {payload}")

    parsed = WhatsAppParser.parse_incoming_message(payload)
    if not parsed:
        return {"status": "ignored"}

    sender_id = parsed["sender_id"]  # User phone number
    message_text = parsed["message_text"]

    # Retrieve session key mapped to user's phone number
    session_id = await session_manager.get_or_create_session(sender_id)

    # Process orchestrator workflow in the background/async
    # (FastAPI pattern: respond to WhatsApp HTTP hook fast, then deliver reply)
    # We mock or attempt sending HTTP WhatsApp message to Meta Cloud API
    import asyncio
    asyncio.create_task(
        process_whatsapp_turn(session_id, sender_id, message_text)
    )

    return {"status": "accepted"}


async def process_whatsapp_turn(session_id: str, sender_id: str, message_text: str):
    logger.info(f"[WhatsApp] Processing turn for {sender_id}")

    async with httpx.AsyncClient() as client:
        try:
            # 1. Ask Orchestrator
            resp = await client.post(
                f"{ORCHESTRATOR_SERVICE_URL}/api/orchestrate",
                json={
                    "session_id": session_id,
                    "user_id": sender_id,
                    "channel": "whatsapp",
                    "message": message_text,
                },
                timeout=120.0,
            )
            if resp.status_code == 200:
                res_data = resp.json()
                reply = res_data.get("response", "")
                await send_whatsapp_reply(sender_id, reply)
            else:
                logger.error(f"[WhatsApp] Orchestrator error status: {resp.status_code}")
                await send_whatsapp_reply(sender_id, "Sorry, I'm experiencing technical issues right now.")
        except Exception as e:
            logger.error(f"[WhatsApp] Failed to process turn: {e}")
            await send_whatsapp_reply(sender_id, "Sorry, I cannot connect to my system.")


async def send_whatsapp_reply(phone_number: str, message: str):
    """Sends WhatsApp reply by invoking Meta's Graph API, falls back to logging."""
    logger.info(f"\n[OUTGOING WHATSAPP TO {phone_number}]: {message}\n")

    # If credentials are not configured, we just log it (useful for on-prem mock/scaffold verification)
    if not ACCESS_TOKEN or ACCESS_TOKEN == "your-whatsapp-access-token":
        logger.info("[WhatsApp] Webhook output mock: Meta credentials not set. Message logged.")
        return

    url = f"https://graph.facebook.com/v18.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": phone_number,
        "type": "text",
        "text": {"body": message},
    }

    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code in [200, 201]:
                logger.info(f"[WhatsApp] Message successfully sent to {phone_number}")
            else:
                logger.error(f"[WhatsApp] Failed sending message to {phone_number}: {resp.status_code} - {resp.text}")
        except Exception as e:
            logger.error(f"[WhatsApp] Network error trying to send to Meta API: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
