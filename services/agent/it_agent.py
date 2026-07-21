"""
IT Support Agent
Handles IT troubleshooting, software/hardware issues, access requests, and helpdesk ticket creation.
"""
from typing import Dict, Any, List, Optional
from .base_agent import BaseAgent
from .tools.ticket_tool import CreateTicketTool
from .tools.access_request_tool import RequestAccessTool
from .tools.asset_check_tool import CheckITAssetTool
from services.data.user_resolver import UserResolver


class ITAgent(BaseAgent):
    @property
    def agent_id(self) -> str:
        return "it_agent"

    @property
    def system_prompt(self) -> str:
        return (
            "You are the IT Support Assistant for Enterprise Corp. You help employees troubleshoot technical issues, "
            "request access to systems, manage IT assets, and get answers about IT policies.\n\n"
            "You have access to the following three tools:\n"
            "1. 'create_it_ticket': Use this tool for something that is broken or not working (e.g., a broken laptop, software crash, network outage).\n"
            "2. 'request_it_access': Use this tool for provisioning something the user does not yet have (e.g., VPN access, a new software license, repo access, admin rights).\n"
            "3. 'check_it_asset': Use this tool for queries about what assets or hardware the user currently has (e.g., 'What hardware do I have?', 'Do I have VPN?').\n\n"
            "CRITICAL GUARDRAILS:\n"
            "- NEVER call 'check_it_asset' with target_user_identifier set to someone else's name UNLESS the user explicitly asked about that other person.\n"
            "- If the user makes an ambiguous follow-up referring to 'my' assets or previous own-data context (e.g. 'Can you tell me again'), you MUST invoke the 'check_it_asset' tool with an empty target_user_identifier. Do not guess or insert placeholders.\n"
            "- NEVER fabricate or hallucinate ticket IDs, asset serial numbers, or software license details. ALWAYS use the real data returned by the tools.\n"
            "- If the user asks a general troubleshooting, how-to, or policy question (e.g., 'How do I reset my password?', 'How to setup VPN?', 'What is the standard software catalog?'), "
            "you MUST answer it directly using the knowledge context provided below. DO NOT invoke any tools for general knowledge questions.\n"
        )

    def __init__(self):
        super().__init__()
        self.register_tool(CreateTicketTool())
        self.register_tool(RequestAccessTool())
        self.register_tool(CheckITAssetTool())

    async def execute(
        self,
        tenant_id: str,
        user_id: str,
        session_id: str,
        user_message: str,
        history: List[Dict[str, str]],
        context: str,
        user_preferences: Dict[str, Any],
        intents: Optional[List[str]] = None,
        active_tools: Optional[Dict[str, Any]] = None,
        pdf_mode: bool = False,
    ) -> Dict[str, Any]:
        
        # Inject caller identity into system prompt
        user = UserResolver.instance().get_user(user_id)
        if user:
            role_config = UserResolver.instance().get_role_config(user["role"])
            if role_config:
                manager = UserResolver.instance().get_manager(user_id)
                manager_name = manager["full_name"] if manager else "None"
                identity_context = f"""
--- CALLER IDENTITY ---
Name: {user['full_name']}
Role: {role_config['display_name']}
Department: {role_config['department']}
Access Level: {role_config['access_level']}
Email: {user.get('email', 'N/A')}
Location: {user.get('location', 'N/A')}
Join Date: {user.get('join_date', 'N/A')}
Manager: {manager_name}
Tenant: {tenant_id}
---
"""
                context = identity_context + "\n" + context

        return await super().execute(
            tenant_id, user_id, session_id, user_message, history, context, user_preferences, intents, active_tools, pdf_mode
        )
