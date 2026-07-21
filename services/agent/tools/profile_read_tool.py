import json
from .base_tool import BaseTool
from services.data.user_resolver import UserResolver

class ProfileReadTool(BaseTool):
    @property
    def name(self) -> str:
        return "profile_read"

    @property
    def description(self) -> str:
        return "Search for any employee's profile by name or employee ID. Returns their full name, role, department, direct manager, and everyone who reports to them. Use this when the user asks about who someone is, who their manager is, or who reports to them."

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "search_query": {
                    "type": "string",
                    "description": "Full name, partial name, or employee ID of the person to look up."
                }
            },
            "required": ["search_query"]
        }

    async def execute(self, tenant_id: str, user_id: str, search_query: str, **kwargs) -> dict:
        resolver = UserResolver.instance()
        matches = resolver.search_users(search_query, tenant_id)
        
        if not matches:
            return {"message": f"No employee found matching '{search_query}'. Please try a different name or ID."}
            
        if len(matches) > 1:
            names = [f"{m['full_name']} ({m['role']})" for m in matches]
            return {"message": f"Found multiple matches: {', '.join(names)}. Please be more specific."}
            
        target = matches[0]
        t_id = target["user_id"]
        role_config = resolver.get_role_config(target["role"])
        manager = resolver.get_manager(t_id)
        direct_reports = resolver.get_direct_reports(t_id)
        chain = resolver.get_org_chain_up(t_id)
        
        dept = role_config.get("department", "Unknown") if role_config else "Unknown"
        disp_name = role_config.get("display_name", "Unknown") if role_config else "Unknown"
        acc_level = role_config.get("access_level", "Unknown") if role_config else "Unknown"
        
        manager_str = "None"
        manager_manager_str = "None"
        if manager:
            mgr_role = resolver.get_role_config(manager['role']).get('display_name', manager['role'])
            manager_str = f"{manager['full_name']} ({mgr_role})"
            
            mgr_manager = resolver.get_manager(manager["user_id"])
            if mgr_manager:
                mgr_mgr_role = resolver.get_role_config(mgr_manager['role']).get('display_name', mgr_manager['role'])
                manager_manager_str = f"{mgr_manager['full_name']} ({mgr_mgr_role})"
        
        reports_list = "\n".join([f"  - {r['full_name']} ({resolver.get_role_config(r['role']).get('display_name', r['role'])})" for r in direct_reports])
        if not reports_list:
            reports_list = "  None"
            
        chain_names = [target["full_name"]] + [m["full_name"] for m in chain]
        chain_str = " → ".join(chain_names) + (" → CEO" if not any(c.get("role") == "ceo" for c in chain) and target["role"] != "ceo" else "")
        
        msg = f"""Employee Profile: {target['full_name']}
Role: {disp_name} | Department: {dept} | Access Level: {acc_level}
Email: {target['email']} | Location: {target.get('location', 'Unknown')}
Join Date: {target.get('join_date', 'Unknown')}

Reporting Structure:
  Reports to: {manager_str}
  Their manager: {manager_manager_str}

Direct Reports ({len(direct_reports)}):
{reports_list}

Org Chain (bottom to top): {chain_str}
"""
        return {"message": msg}
