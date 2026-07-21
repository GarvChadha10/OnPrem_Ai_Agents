"""
Portal Router — All management portal endpoints.
Mounted at /portal in main.py.
All endpoints require JWT via Depends(get_current_user).
Portal access is validated against user's portal_access list from JWT.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from services.auth.auth_manager import get_current_user
from services.db.ticket_store import TicketStore

portal_router = APIRouter()
store = TicketStore()

class ResolveRequest(BaseModel):
    resolution_note: str
    status: str = "resolved"

class LeaveDecisionRequest(BaseModel):
    decision: str
    note: str

def check_portal_access(current_user: dict, required_portal: str):
    if required_portal not in current_user.get("portal_access", []):
        raise HTTPException(status_code=403, detail="You do not have access to this portal")

# --- HR PORTAL ---

@portal_router.get("/hr-portal")
async def get_hr_tickets(status: str = "pending", current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "hr_portal")
    return await store.get_tickets_by_portal("hr_portal", current_user["tenant_id"], status)

@portal_router.patch("/hr-portal/{ticket_id}/resolve")
async def resolve_hr_ticket(ticket_id: str, req: ResolveRequest, current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "hr_portal")
    if req.status not in ["resolved", "dismissed", "in_progress"]:
        raise HTTPException(status_code=400, detail="Invalid status")
    return await store.update_ticket_status(ticket_id, req.status, current_user["sub"], req.resolution_note)

# --- MANAGER PORTAL ---

@portal_router.get("/manager-portal")
async def get_manager_tickets(current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "manager_portal")
    tickets = await store.get_tickets_by_portal("manager_portal", current_user["tenant_id"], "pending")
    # L3 can see all, others only see assigned to them
    if current_user.get("access_level") == "L3":
        return tickets
    return [t for t in tickets if t.get("assigned_to") == current_user["sub"]]

@portal_router.patch("/manager-portal/{ticket_id}/decision")
async def decide_leave(ticket_id: str, req: LeaveDecisionRequest, current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "manager_portal")
    if req.decision not in ["approved", "denied"]:
        raise HTTPException(status_code=400, detail="Decision must be approved or denied")
    
    ticket = await store.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
        
    if current_user.get("access_level") != "L3" and ticket.get("assigned_to") != current_user["sub"]:
        raise HTTPException(status_code=403, detail="Not authorized to approve this request")

    # Update ticket status first
    result = await store.update_ticket_status(ticket_id, req.decision, current_user["sub"], req.note)

    # If approved, deduct leave
    if req.decision == "approved":
        from services.data.user_resolver import UserResolver
        leave_type = ticket.get("data", {}).get("leave_type")
        days = ticket.get("data", {}).get("days_requested", 0)
        user_id = ticket.get("created_by")
        
        if leave_type and days > 0 and user_id:
            success = UserResolver.instance().deduct_leave(user_id, leave_type, days)
            if not success:
                # Revert ticket status if leave deduction fails
                await store.update_ticket_status(ticket_id, "pending", current_user["sub"], "Reverted due to insufficient balance.")
                raise HTTPException(status_code=400, detail="Insufficient leave balance for this request.")
                
    return result

# --- IT PORTAL ---

@portal_router.get("/it-portal")
async def get_it_tickets(current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "it_portal")
    return await store.get_tickets_by_portal("it_portal", current_user["tenant_id"], "pending")

@portal_router.patch("/it-portal/{ticket_id}/resolve")
async def resolve_it_ticket(ticket_id: str, req: ResolveRequest, current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "it_portal")
    if req.status not in ["resolved", "in_progress", "dismissed"]:
        raise HTTPException(status_code=400, detail="Invalid status")
        
    ticket = await store.get_ticket(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
        
    result = await store.update_ticket_status(ticket_id, req.status, current_user["sub"], req.resolution_note)
    
    if req.status == "resolved" and ticket.get("ticket_type") == "it_ticket":
        access_type = ticket.get("data", {}).get("access_type")
        system_name = ticket.get("data", {}).get("system_name")
        user_id = ticket.get("created_by")
        
        if access_type and user_id:
            from services.data.user_resolver import UserResolver
            UserResolver.instance().grant_it_access(user_id, access_type, system_name)
            
    return result

# --- ADMIN PORTAL ---

@portal_router.get("/admin-portal")
async def get_admin_tickets(current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "admin_portal")
    return await store.get_tickets_by_portal("admin_portal", current_user["tenant_id"], "pending")

@portal_router.patch("/admin-portal/{ticket_id}/resolve")
async def resolve_admin_ticket(ticket_id: str, req: ResolveRequest, current_user: dict = Depends(get_current_user)):
    check_portal_access(current_user, "admin_portal")
    return await store.update_ticket_status(ticket_id, req.status, current_user["sub"], req.resolution_note)

# --- MY TICKETS ---

@portal_router.get("/my-tickets")
async def get_my_tickets(current_user: dict = Depends(get_current_user)):
    return await store.get_tickets_by_user(current_user["sub"], current_user["tenant_id"])

@portal_router.delete("/my-tickets/resolved/clear")
async def clear_my_resolved_tickets(current_user: dict = Depends(get_current_user)):
    count = await store.clear_resolved_tickets(current_user["sub"], current_user["tenant_id"])
    return {"message": f"Cleared {count} tickets"}

@portal_router.delete("/my-tickets/{ticket_id}")
async def cancel_my_ticket(ticket_id: str, current_user: dict = Depends(get_current_user)):
    success = await store.delete_ticket(ticket_id, current_user["sub"])
    if not success:
        raise HTTPException(status_code=404, detail="Ticket not found or not authorized to delete")
    return {"message": "Ticket cancelled successfully"}
