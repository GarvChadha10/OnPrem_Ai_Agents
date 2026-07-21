"""
UserResolver — Shared utility for user profile and hierarchy lookups.
Loaded once, cached in memory. Imported by all HR tools and auth.
"""
import json
import os
from typing import Optional, List, Dict

# Paths relative to project root
USERS_FILE = os.path.join(os.path.dirname(__file__), "../../data/users.json")
HIERARCHY_FILE = os.path.join(os.path.dirname(__file__), "../../config/hierarchy.json")

class UserResolver:
    _instance = None
    _users: dict = {}           # keyed by user_id
    _users_by_username: dict = {} # keyed by username
    _hierarchy: dict = {}

    @classmethod
    def instance(cls) -> "UserResolver":
        """Singleton access."""
        if cls._instance is None:
            cls._instance = cls()
            cls._instance._load_data()
        return cls._instance

    def _load_data(self):
        try:
            with open(USERS_FILE, "r") as f:
                users_list = json.load(f)
                for u in users_list:
                    self._users[u["user_id"]] = u
                    self._users_by_username[u["username"]] = u
        except Exception as e:
            print(f"Error loading users.json: {e}")

        try:
            with open(HIERARCHY_FILE, "r") as f:
                self._hierarchy = json.load(f)
        except Exception as e:
            print(f"Error loading hierarchy.json: {e}")

    def get_user(self, user_id: str) -> Optional[dict]:
        """Return full user dict by user_id. None if not found."""
        return self._users.get(user_id)

    def get_user_by_username(self, username: str) -> Optional[dict]:
        """Return full user dict by username. None if not found."""
        return self._users_by_username.get(username)

    def get_role_config(self, role: str) -> Optional[dict]:
        """Return role config from hierarchy.json."""
        return self._hierarchy.get("roles", {}).get(role)

    def get_access_level(self, user_id: str) -> str:
        """Return 'L1', 'L2', or 'L3' for a user."""
        user = self.get_user(user_id)
        if not user:
            return "L1"
        role_config = self.get_role_config(user["role"])
        if not role_config:
            return "L1"
        return role_config.get("access_level", "L1")

    def get_portal_access(self, user_id: str) -> List[str]:
        """Return list of portals this user can access."""
        user = self.get_user(user_id)
        if not user:
            return []
        role_config = self.get_role_config(user["role"])
        if not role_config:
            return []
        return role_config.get("portal_access", [])

    def get_manager(self, user_id: str) -> Optional[dict]:
        """Return the manager's full user dict, or None if no manager."""
        user = self.get_user(user_id)
        if not user or not user.get("manager_id"):
            return None
        return self.get_user(user["manager_id"])

    def get_direct_reports(self, user_id: str) -> List[dict]:
        """Return list of full user dicts who report directly to this user."""
        user = self.get_user(user_id)
        if not user or not user.get("direct_reports"):
            return []
        return [self.get_user(uid) for uid in user["direct_reports"] if self.get_user(uid)]

    def get_org_chain_up(self, user_id: str) -> List[dict]:
        """Walk up reporting chain to CEO. Returns list of managers in order."""
        chain = []
        current_user = self.get_user(user_id)
        while current_user and current_user.get("manager_id"):
            manager = self.get_user(current_user["manager_id"])
            if manager:
                chain.append(manager)
                current_user = manager
            else:
                break
        return chain

    def get_all_users(self, tenant_id: str) -> List[dict]:
        """Return all users for a given tenant."""
        return [u for u in self._users.values() if u.get("tenant_id") == tenant_id]

    def search_users(self, query: str, tenant_id: str) -> List[dict]:
        """
        Fuzzy search by full_name or username. 
        Returns up to 5 matches. Used by profile_read_tool.
        """
        query_lower = query.lower()
        matches = []
        for user in self._users.values():
            if user.get("tenant_id") != tenant_id:
                continue
            if query_lower in user["full_name"].lower() or query_lower in user["username"].lower() or query_lower == user["user_id"].lower():
                matches.append(user)
                if len(matches) >= 5:
                    break
        return matches

    def can_view_payroll_of(self, requester_id: str, target_id: str) -> bool:
        """
        Returns True if:
        - requester_id == target_id (own payroll), OR
        - requester has can_view_all_payroll: true in their role config
        """
        if requester_id == target_id:
            return True
        requester = self.get_user(requester_id)
        if not requester:
            return False
        role_config = self.get_role_config(requester["role"])
        if not role_config:
            return False
        return role_config.get("can_view_all_payroll", False)

    def can_view_assets_of(self, requester_id: str, target_id: str) -> bool:
        """
        Returns True if:
        - requester_id == target_id (own assets), OR
        - requester has L2 or higher access level
        """
        if requester_id == target_id:
            return True
        requester = self.get_user(requester_id)
        if not requester:
            return False
        role_config = self.get_role_config(requester["role"])
        if not role_config:
            return False
        access_level = role_config.get("access_level", "L1")
        return access_level in ["L2", "L3"]

    def get_manager_portal_owner(self, user_id: str) -> Optional[str]:
        """
        Returns the user_id of the person who should receive the leave request.
        Walks up the chain to find the first user whose role has can_approve_leaves: true.
        """
        chain = self.get_org_chain_up(user_id)
        for manager in chain:
            role_config = self.get_role_config(manager["role"])
            if role_config and role_config.get("can_approve_leaves"):
                return manager["user_id"]
        return None

    def deduct_leave(self, user_id: str, leave_type: str, days: int) -> bool:
        """
        Deducts leave from a user's balance and writes to users.json.
        Returns True if successful, False if insufficient balance.
        """
        user = self.get_user(user_id)
        if not user or not user.get("leave_balance"):
            return False

        if leave_type not in user["leave_balance"]:
            return False

        current_balance = user["leave_balance"][leave_type]
        if current_balance < days:
            return False

        # Deduct the balance
        user["leave_balance"][leave_type] -= days

        # Save back to file
        try:
            with open(USERS_FILE, "r") as f:
                users_list = json.load(f)
            
            # Find and update the user in the list
            for u in users_list:
                if u["user_id"] == user_id:
                    u["leave_balance"][leave_type] -= days
                    break
                    
            with open(USERS_FILE, "w") as f:
                json.dump(users_list, f, indent=2)
                
            return True
        except Exception as e:
            print(f"Error saving leave deduction to users.json: {e}")
            # Revert in-memory change if save fails
            user["leave_balance"][leave_type] += days
            return False

    def grant_it_access(self, user_id: str, access_type: str, system_name: str) -> bool:
        """
        Grants IT access to a user based on the access_type.
        Updates the user's asset JSON file.
        Returns True on success, False otherwise.
        """
        import logging
        logger = logging.getLogger(__name__)
        
        if access_type == "hardware":
            logger.info(f"Manual fulfillment required for hardware '{system_name}' for user {user_id}. Asset record untouched.")
            return True
            
        assets_dir = os.path.join(os.path.dirname(__file__), "../../data/it_data/assets")
        asset_path = os.path.join(assets_dir, f"{user_id}.json")
        
        if not os.path.exists(asset_path):
            logger.error(f"Asset file not found for user {user_id}")
            return False
            
        try:
            from datetime import datetime, timedelta
            with open(asset_path, "r") as f:
                assets = json.load(f)
                
            if access_type == "vpn":
                assets["vpn_access"] = True
            elif access_type == "software_license":
                expiry = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d")
                if "software_licenses" not in assets:
                    assets["software_licenses"] = []
                assets["software_licenses"].append({
                    "name": system_name,
                    "license_type": "Pro",
                    "expiry": expiry
                })
            elif access_type in ["repo_access", "shared_drive", "admin_rights"]:
                logger.info(f"Granted {access_type} for '{system_name}' to user {user_id} outside of standard asset tracking.")
                return True
                
            assets["last_updated"] = datetime.now().strftime("%Y-%m-%d")
            
            with open(asset_path, "w") as f:
                json.dump(assets, f, indent=2)
                
            return True
        except Exception as e:
            logger.error(f"Error updating asset file for {user_id}: {e}")
            return False
