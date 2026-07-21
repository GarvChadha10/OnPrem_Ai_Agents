import json
from datetime import datetime
from .base_tool import BaseTool
from services.data.user_resolver import UserResolver
from services.db.ticket_store import TicketStore
from services.memory.short_term import get_short_term_memory
from services.agent.extraction.field_extractor import extract_fields
from services.agent.extraction.confidence import flag_low_confidence

LEAVE_SCHEMA = {
    "type": "object",
    "properties": {
        "reason": { "type": "string", "description": "The reason for the leave." },
        "leave_type": { "type": "string", "enum": ["casual", "sick", "earned"] },
        "start_date": { "type": "string", "description": "Format MUST be YYYY-MM-DD." },
        "end_date": { "type": "string", "description": "Format MUST be YYYY-MM-DD." }
    }
}

class LeaveAssistantTool(BaseTool):
    @property
    def name(self) -> str:
        return "leave_assistant"

    @property
    def description(self) -> str:
        return "Assist the user with leave balance queries and leave requests. Call this immediately when a user asks about leave. Pass the user's raw message in the tool call if possible, otherwise leave parameters blank."

    @property
    def parameters_schema(self) -> dict:
        return LEAVE_SCHEMA

    async def execute(
        self, 
        tenant_id: str, 
        user_id: str, 
        session_id: str = None,
        user_message: str = "",
        history: list = None,
        llm = None,
        reason: str = None, 
        leave_type: str = None, 
        start_date: str = None, 
        end_date: str = None, 
        **kwargs
    ) -> dict:
        history = history or []
        stm = get_short_term_memory()
        
        # 1. Load prior state
        already_known = {}
        if session_id:
            already_known = await stm.get_slot_state(tenant_id, user_id, session_id, "leave_request")
        
        # 2. Extract fields via LLM if we have one and we have a message
        if llm and user_message:
            extracted = await extract_fields(llm, LEAVE_SCHEMA, user_message, history, already_known)
        else:
            extracted = dict(already_known)
            
        # Also fold in any direct parameters passed by the routing LLM call (Goal 6 optimization)
        for k, v in [("reason", reason), ("leave_type", leave_type), ("start_date", start_date), ("end_date", end_date)]:
            if v and not extracted.get(k):
                extracted[k] = v
                
        # Persist new state
        if session_id:
            await stm.set_slot_state(tenant_id, user_id, session_id, "leave_request", extracted)

        # 3. Fetch User and Balance
        resolver = UserResolver.instance()
        user = resolver.get_user(user_id)
        if not user:
            return {"message": "Could not identify user profile."}
        balances = user.get("leave_balance", {"casual": 0, "sick": 0, "earned": 0})
        
        # Extract variables for readability
        r_type = extracted.get("leave_type")
        r_reason = extracted.get("reason")
        r_start = extracted.get("start_date")
        r_end = extracted.get("end_date")

        # 4. Branch logic
        
        # Case A: Ambiguous leave type
        if r_type and flag_low_confidence("leave_type", r_type, user_message):
            # The LLM guessed a type from ambiguous wording like "time off". Ask for clarification.
            # Clear the bad guess
            extracted["leave_type"] = None
            if session_id:
                await stm.set_slot_state(tenant_id, user_id, session_id, "leave_request", extracted)
            return {"message": "Could you clarify what type of leave you need? (casual, sick, or earned)"}

        # Case B: Have leave_type, but missing other fields (Show balance)
        if r_type and not (r_reason and r_start and r_end):
            if r_type not in balances:
                # Invalid type extracted?
                return {"message": f"I don't recognize the leave type '{r_type}'. We have casual, sick, and earned leave."}
                
            msg = f"You have **{balances[r_type]} days** of {r_type} leave remaining.\n\n"
            missing = []
            if not r_reason: missing.append("a reason")
            if not r_start: missing.append("a start date")
            if not r_end: missing.append("an end date")
            msg += f"To submit a request, I still need: {', '.join(missing)}."
            return {"message": msg}

        # Case C: Missing leave_type, but have other fields
        if not r_type and (r_reason or r_start or r_end):
            return {"message": "What type of leave is this for? (casual, sick, or earned)"}

        # Case D: Missing everything (Initial query without details)
        if not r_type and not r_reason and not r_start and not r_end:
            msg = f"""Here are your current leave balances:
  🟢 Casual Leave: {balances.get('casual', 0)} days remaining
  🟡 Sick Leave: {balances.get('sick', 0)} days remaining
  🔵 Earned Leave: {balances.get('earned', 0)} days remaining"""
            return {"message": msg}

        # Case E: All fields present -> Execute Validation and Submission
        if r_type not in balances:
            return {"message": f"Invalid leave type: {r_type}"}
            
        try:
            start_dt = datetime.strptime(r_start, "%Y-%m-%d")
            end_dt = datetime.strptime(r_end, "%Y-%m-%d")
            days_requested = (end_dt - start_dt).days
        except ValueError:
            return {"message": f"I couldn't understand the dates. Please provide them in YYYY-MM-DD format. You provided: {r_start} to {r_end}."}
            
        if days_requested <= 0:
            return {"message": "The end date must be strictly after the start date."}
            
        if balances[r_type] < days_requested:
            msg = f"❌ Insufficient {r_type} leave balance. You have {balances[r_type]} days but requested {days_requested} days.\n"
            msg += "Please choose a different leave type or adjust your dates."
            return {"message": msg}
            
        mgr_id = resolver.get_manager_portal_owner(user_id)
        if not mgr_id:
            return {"message": "Could not find a manager capable of approving leaves in your reporting chain."}
            
        mgr = resolver.get_user(mgr_id)
        
        priority = "high" if r_type == "sick" else "medium"
        title = f"Leave Request — {user['full_name']} ({r_start} to {r_end})"
        data = {
            "reason": r_reason,
            "leave_type": r_type,
            "start_date": r_start,
            "end_date": r_end,
            "days_requested": days_requested,
            "leave_balance_at_submission": balances,
            "status": "pending"
        }
        
        store = TicketStore()
        ticket = await store.create_ticket(
            ticket_type="leave_request",
            created_by=user_id,
            tenant_id=tenant_id,
            title=title,
            data=data,
            assigned_portal="manager_portal",
            assigned_to=mgr_id,
            priority=priority
        )
        
        # Clear slot state on successful submission
        if session_id:
            await stm.clear_slot_state(tenant_id, user_id, session_id, "leave_request")
        
        msg = f"""✅ Leave request submitted successfully!

Ticket ID: {ticket['ticket_id']}
Type: {r_type} | Dates: {r_start} to {r_end} ({days_requested} days)
Reason: {r_reason}
Status: Pending approval from {mgr['full_name']}

Your request is now visible in your My Tickets section. You'll see it updated once {mgr.get('full_name').split()[0]} reviews it."""
        
        return {
            "message": msg,
            "structured_data": {
                "type": "leave_receipt",
                "ticket_id": ticket['ticket_id'],
                "employee_name": user.get('full_name', 'Unknown'),
                "leave_type": r_type,
                "start_date": r_start,
                "end_date": r_end,
                "days_requested": days_requested,
                "reason": r_reason,
                "status": "Pending Approval",
                "manager_name": mgr.get('full_name', 'Unknown')
            }
        }
