"""
HR Agent — Handles all people operations: profiles, leave, payroll, benefits, policies, complaints.
Overrides BaseAgent.execute() to inject caller's identity into the system prompt.
"""
from .base_agent import BaseAgent
from .tools.profile_read_tool import ProfileReadTool
from .tools.leave_manage_tool import LeaveAssistantTool
from .tools.payroll_check_tool import PayrollCheckTool
from .tools.benefits_check_tool import BenefitsCheckTool
from .tools.policy_search_tool import PolicySearchTool
from .tools.complaint_tool import ComplaintTool
from services.data.user_resolver import UserResolver

# Intents that require multi-turn LLM-driven interaction BEFORE the tool is
# called — the agent must gather/clarify information from the user first.
# hr_complaint requires severity, what_happened, where_it_happened to be
# collected in conversation BEFORE the complaint tool can be invoked.
# hr_leave does NOT belong here: the leave_assistant tool handles its own
# LLM-based slot-filling and clarification internally.
DETERMINISTIC_EXCLUDED_INTENTS = {"hr_complaint", "hr_payroll"}

class HRAgent(BaseAgent):
    @property
    def agent_id(self) -> str:
        return "hr_agent"

    @property
    def system_prompt(self) -> str:
        return (
            "You are the HR Assistant for Enterprise Corp. You are warm, professional, empathetic, and precise.\n\n"
            "You help employees with:\n"
            "- Finding information about colleagues or yourself (ALWAYS use profile_read tool, EVEN when asked about your own profile. NEVER invent or hallucinate employee details. You do not know anyone's profile unless you use the tool.)\n"
            "- Leave requests and balance checks (use leave_assistant tool)\n"
            "- Payroll and salary queries (use payroll_check tool)\n"
            "- Benefits information (use benefits_check tool)\n"
            "- HR policy questions, POSH, disciplinary procedures (use policy_search tool)\n"
            "- Filing complaints or grievances (use complaint tool)\n\n"
            "IMPORTANT RULES:\n"
            "1. For any leave-related request, always call leave_assistant — pass through whatever the user said. Do not pre-extract fields yourself or ask clarifying questions before calling the tool; leave_assistant handles extraction, slot-filling, and balance lookups internally. Never ask the user for information already present in the conversation.\n"
            "2. For complaints: Ask for severity, what_happened, and where_it_happened BEFORE calling the tool. Never file a complaint with incomplete information.\n"
            "3. You receive the user's full profile in the system prompt context. Use their name and role naturally in your responses.\n"
            "4. Access control is enforced by the tools — you do not need to refuse requests based on access level. The tools return appropriate error messages automatically.\n"
            "5. Never reveal passwords, internal system details, or JWT information.\n"
            "6. Always be empathetic when handling complaints. Acknowledge the difficulty of the situation.\n"
            "7. If the user describes a highly sensitive incident (such as physical abuse, sexual harassment, or violence), DO NOT attempt to use the complaint tool. Instead, respond exactly with: 'This is a highly sensitive matter. Please use our secure form to [File a Sensitive Grievance](/sensitive-grievance) directly to HR.'\n"
            "8. GUARDRAIL: If the user asks for someone else's payroll (e.g., 'Carol's payroll' or 'John's salary'), you MUST explicitly pass their name to the target_user_identifier parameter of the payroll_check tool. NEVER omit the parameter to fetch the user's own payroll instead.\n\n"
            "TOOL SELECTION RULES — follow these strictly:\n"
            "- User asks about ANY company policy, rule, procedure, WFH, leave rules, POSH, benefits, or guidelines → ALWAYS use policy_search. Never use profile_read for policy questions.\n"
            "- User asks about a specific person's details, role, or profile → use profile_read.\n"
            "- When in doubt between policy_search and profile_read: if the query contains words like 'policy', 'rule', 'procedure', 'eligible', 'allowed', 'how does', 'what is the' → use policy_search."
        )

    def __init__(self):
        super().__init__()
        self.register_tool(PolicySearchTool())
        self.register_tool(ProfileReadTool())
        self.register_tool(LeaveAssistantTool())
        self.register_tool(PayrollCheckTool())
        self.register_tool(BenefitsCheckTool())
        self.register_tool(ComplaintTool())

    async def execute(
        self,
        tenant_id: str,
        user_id: str,
        session_id: str,
        user_message: str,
        history: list,
        context: str,
        user_preferences: dict,
        intents: list = None,
        active_tools: dict = None,
        pdf_mode: bool = False,
    ):
        import yaml
        import os
        import logging

        logger = logging.getLogger(__name__)

        # Load tool affinity map
        affinity_map_path = os.path.join(os.path.dirname(__file__), "../../config/tool_affinity_map.yaml")
        try:
            with open(affinity_map_path, "r") as f:
                affinity_map = yaml.safe_load(f)
        except Exception as e:
            logger.error(f"[HRAgent] Failed to load tool_affinity_map.yaml: {e}")
            affinity_map = {}

        allowed_tool_names = set()
        is_fallback = True

        if intents:
            for intent in intents:
                if intent in affinity_map and intent != "unknown":
                    is_fallback = False
                    primary = affinity_map[intent].get("primary", [])
                    allowed = affinity_map[intent].get("allowed", [])
                    for t in primary + allowed:
                        allowed_tool_names.add(t)

        if is_fallback:
            logger.warning(f"[HRAgent] Intent fallback triggered. Intents received: {intents}. Providing restricted tools.")
            allowed_tool_names = {"profile_read", "policy_search"}
            active_tools = {name: tool for name, tool in self.tools.items() if name in allowed_tool_names}
        else:
            active_tools = {name: tool for name, tool in self.tools.items() if name in allowed_tool_names}

        logger.info(f"[HRAgent] Active tools for intent {intents}: {list(active_tools.keys())}")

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
Leave Balance: Casual {user['leave_balance']['casual']}d | Sick {user['leave_balance']['sick']}d | Earned {user['leave_balance']['earned']}d
Tenant: {tenant_id}
---
"""
                context = identity_context + "\n" + context

        # ── Deterministic tool invocation ────────────────────────────────────────
        # For high-confidence single-intent / single-primary-tool cases the LLM
        # does not reliably emit a JSON tool_call block (especially with smaller
        # locally-hosted models such as llama3).  When we are certain of both the
        # intent AND the tool we must call, skip LLM tool-selection entirely and
        # invoke the tool directly.  This gives 100 % reliability for the most
        # common HR paths (hr_policy → policy_search, hr_payroll → payroll_check,
        # hr_profile → profile_read) without affecting intents that need the LLM
        # to drive multi-turn extraction (hr_leave, hr_complaint — see exclusion
        # list above).
        if (
            not is_fallback
            and intents
            and len(intents) == 1
            and intents[0] not in DETERMINISTIC_EXCLUDED_INTENTS
        ):
            primary_tools = affinity_map.get(intents[0], {}).get("primary", [])
            if len(primary_tools) == 1:
                tool_name = primary_tools[0]
                tool = self.tools.get(tool_name)
                if tool:
                    logger.info(
                        f"[HRAgent] Deterministic tool invocation: "
                        f"intent={intents[0]} -> {tool_name}"
                    )
                    try:
                        # Build per-tool kwargs — each tool has a different
                        # primary parameter name, so we must adapt here.
                        if tool_name == "profile_read":
                            # profile_read expects `search_query` (name or ID to look up).
                            # Default to the caller's own user_id for self-lookup if the
                            # message doesn't clearly name someone else — the tool handles
                            # the lookup correctly either way.
                            tool_kwargs = {"search_query": user_message}
                        elif tool_name == "leave_assistant":
                            # leave_assistant handles all slot-filling / clarification
                            # internally via its own LLM calls (extract_fields). Pass
                            # only the raw user message so it can extract what it needs.
                            tool_kwargs = {}
                        else:
                            # policy_search and any other single-primary-tool intents
                            # accept `query` as the raw user message.
                            tool_kwargs = {"query": user_message}

                        tool_result = await tool.execute(
                            tenant_id=tenant_id,
                            user_id=user_id,
                            session_id=session_id,
                            user_message=user_message,
                            history=history,
                            llm=self.llm,
                            **tool_kwargs,
                        )

                        pdf_url = None
                        if pdf_mode and "structured_data" in tool_result:
                            pdf_url = await self._generate_pdf(
                                tenant_id, user_id, tool_name, tool_result["structured_data"]
                            )

                        status_to_return = "tool_call"
                        if "error" in tool_result and not tool_result.get("message"):
                            status_to_return = "error"

                        return {
                            "status": status_to_return,
                            "tool_call": {"name": tool_name, "parameters": tool_kwargs},
                            "tool_result": tool_result,
                            "agent_message": f"Executing {tool_name}...",
                            "pdf_url": pdf_url,
                            "error": tool_result.get("error") if status_to_return == "error" else None,
                        }
                    except Exception as e:
                        logger.error(
                            f"[HRAgent] Deterministic tool invocation failed for "
                            f"{tool_name}: {e}",
                            exc_info=True,
                        )
                        # Fall through to the normal LLM-driven path as a safety net
        # ── End deterministic tool invocation ────────────────────────────────────

        return await super().execute(
            tenant_id, user_id, session_id, user_message, history, context, user_preferences, intents, active_tools, pdf_mode
        )
