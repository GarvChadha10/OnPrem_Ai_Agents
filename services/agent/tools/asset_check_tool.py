import json
import os
from .base_tool import BaseTool
from services.data.user_resolver import UserResolver

class CheckITAssetTool(BaseTool):
    @property
    def name(self) -> str:
        return "check_it_asset"

    @property
    def description(self) -> str:
        return (
            "Retrieve assigned IT assets, hardware, and software licenses for an employee. "
            "If the user asks for a specific employee's assets (e.g., 'Carol's laptop'), "
            "you MUST provide that employee's name or ID in the target_user_identifier parameter. "
            "Never omit this parameter if someone else's assets are requested. "
            "If the user explicitly asks for their own assets, leave it empty."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "target_user_identifier": {
                    "type": "string",
                    "description": "The employee name or ID whose assets to retrieve. Leave empty to fetch the requesting user's own assets. NEVER pass placeholder text like 'your name', 'me', or 'myself' as target_user_identifier — leave the parameter completely empty for self-lookups, including vague follow-ups referring back to the user's own previously-discussed data."
                }
            },
            "required": []
        }

    async def execute(self, tenant_id: str, user_id: str, target_user_identifier: str = "", **kwargs) -> dict:
        resolver = UserResolver.instance()
        
        target_user_id = user_id
        if target_user_identifier:
            matches = resolver.search_users(target_user_identifier, tenant_id)
            if not matches:
                return {"message": f"No employee found matching '{target_user_identifier}'."}
            target_user_id = matches[0]["user_id"]
            
        if target_user_id != user_id:
            if not resolver.can_view_assets_of(user_id, target_user_id):
                return {"message": "❌ Access denied. You can only view your own assets. Asset data for other employees requires L2 or higher access level."}
                
        assets_dir = os.path.join(os.path.dirname(__file__), "../../../data/it_data/assets")
        asset_path = os.path.join(assets_dir, f"{target_user_id}.json")
        
        if not os.path.exists(asset_path):
            return {"message": "IT Asset data not found for this employee."}
            
        try:
            with open(asset_path, "r") as f:
                assets = json.load(f)
        except Exception as e:
            return {"message": f"Error loading asset data: {e}"}
            
        hw_lines = []
        for h in assets.get("assigned_hardware", []):
            hw_lines.append(f"- {h.get('type')}: {h.get('model')} (SN: {h.get('serial')}) [Issued: {h.get('issued_date')}]")
        hw_str = "\n".join(hw_lines) if hw_lines else "None"
        
        sw_lines = []
        for s in assets.get("software_licenses", []):
            sw_lines.append(f"- {s.get('name')} ({s.get('license_type')}) [Expiry: {s.get('expiry')}]")
        sw_str = "\n".join(sw_lines) if sw_lines else "None"
        
        vpn_str = "Enabled" if assets.get("vpn_access") else "Disabled"
        last_updated = assets.get("last_updated", "Unknown")
        
        msg = f"""🖥️ IT Assets — {assets.get('full_name')}

Hardware:
{hw_str}

Software Licenses:
{sw_str}

VPN Access: {vpn_str}
Last Updated: {last_updated}
"""
        
        structured_data = {
            "type": "it_asset_summary",
            "user_id": target_user_id,
            "full_name": assets.get("full_name"),
            "assigned_hardware": assets.get("assigned_hardware", []),
            "software_licenses": assets.get("software_licenses", []),
            "vpn_access": assets.get("vpn_access", False),
            "last_updated": last_updated
        }

        return {
            "status": "success",
            "message": msg,
            "structured_data": structured_data
        }
