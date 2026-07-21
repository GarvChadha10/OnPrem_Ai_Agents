import logging
from typing import Any, Dict
from uuid import uuid4
from .base_tool import BaseTool
from services.memory.short_term import get_short_term_memory
from services.agent.extraction.field_extractor import extract_fields
from services.db.ticket_store import TicketStore
from services.data.user_resolver import UserResolver

logger = logging.getLogger(__name__)

# Full schema for extract_fields() — contains rubric descriptions for classification fields
TICKET_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "issue_summary": {
            "type": "string",
            "description": "Short description of the technical issue reported by the user. FACTUAL — copy the user's own words, do not rephrase.",
        },
        "severity": {
            "type": "string",
            "enum": ["low", "medium", "high"],
            "description": "Ticket severity. CLASSIFICATION — use the rubric: high = user cannot work at all / total device failure / security incident / production outage; medium = partial functionality loss, workaround exists, single feature broken; low = cosmetic issue, minor inconvenience, non-blocking.",
        },
        "severity_reason": {
            "type": "string",
            "description": "One-line reasoning for the chosen severity level based on the rubric."
        },
        "category": {
            "type": "string",
            "enum": ["hardware", "software", "network", "access", "other"],
            "description": "CLASSIFICATION — pick the category that best describes the issue type.",
        },
    }
}

# Minimal schema exposed to the LLM for tool invocation.
# severity and severity_reason are INTENTIONALLY excluded so the LLM cannot
# inject a hardcoded value via tool_call JSON. They come from extract_fields() only.
TICKET_SCHEMA = {
    "type": "object",
    "properties": {
        "issue_summary": {
            "type": "string",
            "description": "Short description of the technical issue reported by the user.",
        },
        "category": {
            "type": "string",
            "enum": ["hardware", "software", "network", "access", "other"],
            "description": "The category of the issue.",
        },
    }
}

class CreateTicketTool(BaseTool):
    @property
    def name(self) -> str:
        return "create_it_ticket"

    @property
    def description(self) -> str:
        return (
            "Create a new IT support ticket. "
            "Call this tool immediately when a user reports a technical issue. "
            "It will extract issue summary, severity, and category."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return TICKET_SCHEMA

    async def execute(self, tenant_id: str, user_id: str, session_id: str = None, user_message: str = "", history: list = None, llm = None, issue_summary: str = None, severity: str = None, severity_reason: str = None, category: str = None, **kwargs) -> Dict[str, Any]:
        history = history or []
        stm = get_short_term_memory()
        
        already_known = {}
        if session_id:
            already_known = await stm.get_slot_state(tenant_id, user_id, session_id, "it_ticket")
            
        if llm and user_message:
            # Always use the full extraction schema so severity is classified
            # from user context — NOT from any value the LLM injected in tool_call.
            extracted = await extract_fields(llm, TICKET_EXTRACTION_SCHEMA, user_message, history, already_known)
        else:
            extracted = dict(already_known)
            
        # Only accept issue_summary and category from the LLM tool_call params.
        # severity/severity_reason must come from extract_fields, never from the LLM tool call.
        for k, v in [("issue_summary", issue_summary), ("category", category)]:
            if v and not extracted.get(k):
                extracted[k] = v
                
        if session_id:
            await stm.set_slot_state(tenant_id, user_id, session_id, "it_ticket", extracted)
            
        r_summary = extracted.get("issue_summary")
        r_severity = extracted.get("severity")
        r_severity_reason = extracted.get("severity_reason", "No reason provided.")
        r_category = extracted.get("category")
        
        missing = []
        if not r_summary or len(r_summary) < 3: missing.append("a description of the issue")
        if not r_severity or r_severity not in ["low", "medium", "high"]: missing.append("the severity (low/medium/high)")
        if not r_category or r_category not in ["hardware", "software", "network", "access", "other"]: missing.append("the category (hardware/software/network/access/other)")
        
        if missing:
            return {"message": f"I can help create an IT ticket for you. Please provide: {', '.join(missing)}."}

        store = TicketStore()
        ticket = await store.create_ticket(
            ticket_type="it_ticket",
            created_by=user_id,
            tenant_id=tenant_id,
            title=f"IT Ticket — {r_category} — {r_severity.upper()}",
            data={"issue_summary": r_summary, "severity": r_severity, "severity_reason": r_severity_reason, "category": r_category},
            assigned_portal="it_portal",
            assigned_to=None,
            priority=r_severity,
        )
        ticket_id = ticket["ticket_id"]

        logger.info(
            f"[CreateTicketTool] Ticket {ticket_id} created for tenant {tenant_id}, "
            f"user {user_id}. Summary: {r_summary}. Severity Reason: {r_severity_reason}"
        )
        
        if session_id:
            await stm.clear_slot_state(tenant_id, user_id, session_id, "it_ticket")

        return {
            "status": "created",
            "ticket_id": ticket_id,
            "issue_summary": r_summary,
            "severity": r_severity,
            "category": r_category,
            "assigned_to": "IT On-Call Queue",
            "message": f"✅ IT support ticket {ticket_id} has been created successfully.\nCategory: {r_category}\nSeverity: {r_severity}\nReasoning: {r_severity_reason}\nSummary: {r_summary}",
            "structured_data": {
                "type": "it_ticket_receipt",
                "ticket_id": ticket_id,
                "category": r_category,
                "severity": r_severity,
                "issue_summary": r_summary,
                "status": ticket.get("status", "open"),
                "created_at": ticket.get("created_at")
            }
        }
