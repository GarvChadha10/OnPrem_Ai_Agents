from .base_tool import BaseTool
from services.data.user_resolver import UserResolver
from services.db.ticket_store import TicketStore
from services.memory.short_term import get_short_term_memory
from services.agent.extraction.field_extractor import extract_fields

COMPLAINT_SCHEMA = {
    "type": "object",
    "properties": {
        "severity": {
            "type": "string",
            "enum": ["low", "medium", "high"],
            "description": "Severity of the complaint."
        },
        "what_happened": {
            "type": "string",
            "description": "Full description of the incident."
        },
        "where_it_happened": {
            "type": "string",
            "description": "Location or context where the incident occurred."
        },
        "accused_name": {
            "type": "string",
            "description": "Name of the person the complaint is against. Optional."
        }
    }
}

class ComplaintTool(BaseTool):
    @property
    def name(self) -> str:
        return "complaint"

    @property
    def description(self) -> str:
        return "File a formal complaint or grievance. Call this tool immediately when a user expresses a grievance or complaint to extract and fill details. Do not use for highly sensitive incidents like harassment or violence."

    @property
    def parameters_schema(self) -> dict:
        return COMPLAINT_SCHEMA

    async def execute(self, tenant_id: str, user_id: str, session_id: str = None, user_message: str = "", history: list = None, llm = None, severity: str = None, what_happened: str = None, where_it_happened: str = None, accused_name: str = None, **kwargs) -> dict:
        history = history or []
        stm = get_short_term_memory()
        
        # 1. Load prior state
        already_known = {}
        if session_id:
            already_known = await stm.get_slot_state(tenant_id, user_id, session_id, "complaint")
            
        # 2. Extract fields
        if llm and user_message:
            extracted = await extract_fields(llm, COMPLAINT_SCHEMA, user_message, history, already_known)
        else:
            extracted = dict(already_known)
            
        # Fold in direct parameters
        for k, v in [("severity", severity), ("what_happened", what_happened), ("where_it_happened", where_it_happened), ("accused_name", accused_name)]:
            if v and not extracted.get(k):
                extracted[k] = v
                
        # Persist new state
        if session_id:
            await stm.set_slot_state(tenant_id, user_id, session_id, "complaint", extracted)

        resolver = UserResolver.instance()
        user = resolver.get_user(user_id)
        if not user:
            return {"message": "User profile not found."}
            
        r_severity = extracted.get("severity")
        r_what = extracted.get("what_happened")
        r_where = extracted.get("where_it_happened")
        r_accused = extracted.get("accused_name")

        missing = []
        if not r_severity or r_severity.lower() not in ["low", "medium", "high"]:
            missing.append("the severity (low, medium, or high)")
        if not r_what or len(r_what) < 5 or r_what.lower() in ["unknown", "n/a", "none"]:
            missing.append("what happened")
        if not r_where or len(r_where) < 2 or r_where.lower() in ["unknown", "n/a", "none"]:
            missing.append("where it happened")
            
        if missing:
            return {"message": f"I am here to help you file the complaint. Could you please provide: {', '.join(missing)}?"}
            
        accused_user_id = None
        if r_accused:
            matches = resolver.search_users(r_accused, tenant_id)
            if matches:
                accused_user_id = matches[0]["user_id"]
                
        priority = r_severity
        title = f"Complaint — {r_severity.upper()} — Filed by {user['full_name']}"
        data = {
            "severity": r_severity,
            "what_happened": r_what,
            "where_it_happened": r_where,
            "accused_user_id": accused_user_id,
            "accused_name": r_accused
        }
        
        store = TicketStore()
        ticket = await store.create_ticket(
            ticket_type="complaint",
            created_by=user_id,
            tenant_id=tenant_id,
            title=title,
            data=data,
            assigned_portal="hr_portal",
            assigned_to=None,
            priority=priority
        )
        
        if session_id:
            await stm.clear_slot_state(tenant_id, user_id, session_id, "complaint")
        
        msg = f"""✅ Complaint filed successfully. Your complaint is being treated with confidentiality.

Ticket ID: {ticket['ticket_id']}
Severity: {r_severity.upper()}
Status: Pending HR review

Your complaint has been sent to the HR team. You can track its status in your My Tickets section. A member of HR will reach out if any additional information is needed.

If this is an urgent safety matter, please contact HR directly or speak with your manager immediately."""

        return {"message": msg}
