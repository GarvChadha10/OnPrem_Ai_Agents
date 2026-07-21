"""
TicketStore — Full CRUD for tickets.
"""
import json
import uuid
import random
import string
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from .database import get_db

class TicketStore:

    @staticmethod
    def _new_ticket_id(prefix: str) -> str:
        """Generate readable ticket IDs: LR-3A9F2, COMP-7D1A4, etc."""
        random_str = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        return f"{prefix}-{random_str}"

    async def create_ticket(
        self,
        ticket_type: str,
        created_by: str,
        tenant_id: str,
        title: str,
        data: dict,
        assigned_portal: str,
        assigned_to: Optional[str] = None,
        priority: str = "medium",
    ) -> dict:
        """Insert ticket. Returns full ticket dict with generated ticket_id."""
        prefix_map = {
            "leave_request": "LR",
            "complaint": "COMP",
            "it_ticket": "IT",
            "admin_ticket": "ADM"
        }
        prefix = prefix_map.get(ticket_type, "TKT")
        ticket_id = self._new_ticket_id(prefix)
        now = datetime.now(timezone.utc).isoformat()
        
        async with get_db() as db:
            await db.execute(
                """
                INSERT INTO tickets 
                (ticket_id, ticket_type, created_by, tenant_id, status, priority, title, data, assigned_portal, assigned_to, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                """,
                ticket_id, ticket_type, created_by, tenant_id, 'pending', priority, title, 
                json.dumps(data), assigned_portal, assigned_to, now, now
            )
            
        return await self.get_ticket(ticket_id)

    async def get_ticket(self, ticket_id: str) -> Optional[dict]:
        """Fetch single ticket by ID."""
        async with get_db() as db:
            row = await db.fetchrow("SELECT * FROM tickets WHERE ticket_id = $1", ticket_id)
            if row:
                ticket = dict(row)
                ticket["data"] = json.loads(ticket["data"])
                return ticket
            return None

    async def get_tickets_by_user(self, user_id: str, tenant_id: str) -> List[dict]:
        """All tickets created by a user. Ordered by created_at DESC."""
        async with get_db() as db:
            rows = await db.fetch(
                "SELECT * FROM tickets WHERE created_by = $1 AND tenant_id = $2 ORDER BY created_at DESC", 
                user_id, tenant_id
            )
            tickets = []
            for row in rows:
                t = dict(row)
                t["data"] = json.loads(t["data"])
                tickets.append(t)
            return tickets

    async def get_tickets_by_portal(
        self, portal: str, tenant_id: str, status_filter: Optional[str] = None
    ) -> List[dict]:
        """All tickets assigned to a portal. Optionally filter by status."""
        query = "SELECT * FROM tickets WHERE assigned_portal = $1 AND tenant_id = $2"
        params = [portal, tenant_id]
        if status_filter and status_filter != "all":
            query += " AND status = $3"
            params.append(status_filter)
        query += " ORDER BY created_at DESC"
        
        async with get_db() as db:
            rows = await db.fetch(query, *params)
            tickets = []
            for row in rows:
                t = dict(row)
                t["data"] = json.loads(t["data"])
                tickets.append(t)
            return tickets

    async def update_ticket_status(
        self,
        ticket_id: str,
        new_status: str,
        resolver_id: str,
        resolution_note: str = "",
    ) -> Optional[dict]:
        """Update status, resolver_id, resolution_note, updated_at. Returns updated ticket."""
        now = datetime.now(timezone.utc).isoformat()
        async with get_db() as db:
            await db.execute(
                """
                UPDATE tickets 
                SET status = $1, resolver_id = $2, resolution_note = $3, updated_at = $4
                WHERE ticket_id = $5
                """,
                new_status, resolver_id, resolution_note, now, ticket_id
            )
            
        return await self.get_ticket(ticket_id)

    async def get_pending_by_portal_and_type(
        self, portal: str, ticket_type: str, tenant_id: str
    ) -> List[dict]:
        """Specific query used by portals to show actionable items."""
        async with get_db() as db:
            rows = await db.fetch(
                """
                SELECT * FROM tickets 
                WHERE assigned_portal = $1 AND ticket_type = $2 AND tenant_id = $3 AND status = 'pending'
                ORDER BY created_at DESC
                """, 
                portal, ticket_type, tenant_id
            )
            tickets = []
            for row in rows:
                t = dict(row)
                t["data"] = json.loads(t["data"])
                tickets.append(t)
            return tickets

    async def delete_ticket(self, ticket_id: str, user_id: str) -> bool:
        """Delete a single ticket if created by user."""
        async with get_db() as db:
            status = await db.execute(
                "DELETE FROM tickets WHERE ticket_id = $1 AND created_by = $2", 
                ticket_id, user_id
            )
            return int(status.split()[-1]) > 0

    async def clear_resolved_tickets(self, user_id: str, tenant_id: str) -> int:
        """Delete all non-pending tickets created by user."""
        async with get_db() as db:
            status = await db.execute(
                "DELETE FROM tickets WHERE created_by = $1 AND tenant_id = $2 AND status != 'pending'", 
                user_id, tenant_id
            )
            return int(status.split()[-1])
