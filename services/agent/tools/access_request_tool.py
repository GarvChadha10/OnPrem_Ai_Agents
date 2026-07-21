import logging
from typing import Any, Dict
from .base_tool import BaseTool
from services.memory.short_term import get_short_term_memory
from services.agent.extraction.field_extractor import extract_fields
from services.db.ticket_store import TicketStore
from services.data.user_resolver import UserResolver

logger = logging.getLogger(__name__)

# Full schema used ONLY for field extraction via extract_fields().
# Contains justification/urgency with explicit factual vs classification rules.
ACCESS_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "system_name": {
            "type": "string",
            "description": "Name of the system, software, or hardware being requested.",
        },
        "access_type": {
            "type": "string",
            "enum": ["repo_access", "vpn", "software_license", "hardware", "shared_drive", "admin_rights"],
            "description": "The category of access being requested.",
        },
        "justification": {
            "type": "string",
            "description": "Reason or business justification for the request. FACTUAL — only fill if the user explicitly stated why they need this access. If not stated, return null. Never invent a reason.",
        },
        "urgency": {
            "type": "string",
            "enum": ["low", "medium", "high"],
            "description": "Urgency of the request. CLASSIFICATION — use the rubric: high = blocking work today, cannot start a task without it; medium = needed this week but workaround exists; low = no specific deadline.",
        },
        "urgency_reason": {
            "type": "string",
            "description": "One-line reasoning for the chosen urgency level based on the rubric above."
        }
    }
}

# Minimal schema exposed to the LLM agent for tool invocation.
# justification, urgency, and urgency_reason are INTENTIONALLY excluded.
# The LLM must NOT inject these via tool_call parameters — they are
# obtained exclusively from extract_fields() validating against the user message.
ACCESS_SCHEMA = {
    "type": "object",
    "properties": {
        "system_name": {
            "type": "string",
            "description": "Name of the system, software, or hardware being requested.",
        },
        "access_type": {
            "type": "string",
            "enum": ["repo_access", "vpn", "software_license", "hardware", "shared_drive", "admin_rights"],
            "description": "The category of access being requested.",
        },
    }
}

class RequestAccessTool(BaseTool):
    @property
    def name(self) -> str:
        return "request_it_access"

    @property
    def description(self) -> str:
        return (
            "Submit a request for IT access, software licenses, hardware, or permissions. "
            "Call this tool when a user asks for something they do not yet have (e.g., VPN access, a new laptop, repo access). "
            "You MUST provide system_name and access_type in your tool call parameters. "
            "Do NOT include justification or urgency as parameters — those are captured separately from the user message."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return ACCESS_SCHEMA

    async def execute(self, tenant_id: str, user_id: str, session_id: str = None, user_message: str = "", history: list = None, llm = None, system_name: str = None, access_type: str = None, justification: str = None, urgency: str = None, urgency_reason: str = None, **kwargs) -> Dict[str, Any]:
        history = history or []
        stm = get_short_term_memory()
        
        already_known = {}
        if session_id:
            already_known = await stm.get_slot_state(tenant_id, user_id, session_id, "it_access_request")
            
        if llm and user_message:
            # Use the full extraction schema so justification/urgency are extracted
            # from the user message — NOT from tool_call parameters the LLM injected.
            extracted = await extract_fields(llm, ACCESS_EXTRACTION_SCHEMA, user_message, history, already_known)
        else:
            extracted = dict(already_known)
            
        # Only accept system_name and access_type from the LLM tool_call params.
        # justification/urgency come ONLY from extract_fields — ignore any LLM-injected values.
        for k, v in [("system_name", system_name), ("access_type", access_type)]:
            if v and not extracted.get(k):
                extracted[k] = v
                
        if session_id:
            await stm.set_slot_state(tenant_id, user_id, session_id, "it_access_request", extracted)
            
        r_system = extracted.get("system_name")
        r_type = extracted.get("access_type")
        r_just = extracted.get("justification")
        r_urgency = extracted.get("urgency")
        r_urgency_reason = extracted.get("urgency_reason", "No reason provided.")
        
        missing = []
        if not r_system or len(r_system) < 2: missing.append("the name of the system/software/hardware")
        if not r_type or r_type not in ["repo_access", "vpn", "software_license", "hardware", "shared_drive", "admin_rights"]: missing.append("the type of access (repo_access/vpn/software_license/hardware/shared_drive/admin_rights)")
        if not r_just or len(r_just) < 5: missing.append("a brief business justification")
        if not r_urgency or r_urgency not in ["low", "medium", "high"]: missing.append("the urgency (low/medium/high)")
        
        if missing:
            return {"message": f"I can help you submit an access request. Please provide: {', '.join(missing)}."}

        resolver = UserResolver.instance()
        user = resolver.get_user(user_id)
        
        store = TicketStore()
        ticket = await store.create_ticket(
            ticket_type="it_ticket",
            created_by=user_id,
            tenant_id=tenant_id,
            title=f"Access Request — {r_type} — {r_system}",
            data={
                "system_name": r_system,
                "access_type": r_type,
                "justification": r_just,
                "urgency": r_urgency,
                "urgency_reason": r_urgency_reason
            },
            assigned_portal="it_portal",
            assigned_to=None,
            priority=r_urgency,
        )
        ticket_id = ticket["ticket_id"]

        logger.info(
            f"[RequestAccessTool] Ticket {ticket_id} created for tenant {tenant_id}, "
            f"user {user_id}. System: {r_system}. Urgency Reason: {r_urgency_reason}"
        )
        
        if session_id:
            await stm.clear_slot_state(tenant_id, user_id, session_id, "it_access_request")

        return {
            "status": "created",
            "ticket_id": ticket_id,
            "message": f"✅ IT access request {ticket_id} has been submitted successfully.\nAccess Type: {r_type}\nSystem: {r_system}\nUrgency: {r_urgency}\nReasoning: {r_urgency_reason}\nJustification: {r_just}",
            "structured_data": {
                "type": "it_access_request_receipt",
                "ticket_id": ticket_id,
                "access_type": r_type,
                "system_name": r_system,
                "urgency": r_urgency,
                "justification": r_just,
                "status": ticket.get("status", "open"),
                "created_at": ticket.get("created_at")
            }
        }
