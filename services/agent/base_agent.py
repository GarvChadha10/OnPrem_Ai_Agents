"""
Layer 5 — Tenant Agent Cluster
Abstract Base Agent class defining shared capabilities for specialized agents.
Handles prompts, tool binding, and LLM-driven execution/tool routing.
"""
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
import os
import sys
from services.agent.json_utils import extract_json_object

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from services.llm.base_provider import LLMMessage
from services.llm.factory import get_llm_provider
from services.agent.tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Abstract base for specialized tenant agents."""

    def __init__(self):
        self.llm = get_llm_provider()
        self.tools: Dict[str, BaseTool] = {}

    @property
    @abstractmethod
    def agent_id(self) -> str:
        """Unique ID of the agent (e.g. hr_agent, it_agent)."""
        pass

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """The core prompt defining the agent's identity, rules, and workflows."""
        pass

    def register_tool(self, tool: BaseTool) -> None:
        """Registers a tool that the agent can execute."""
        self.tools[tool.name] = tool
        logger.info(f"[{self.agent_id}] Registered tool: {tool.name}")

    def _get_tools_instruction(self, active_tools: Optional[Dict[str, BaseTool]] = None) -> str:
        """Generate text instructions listing available tools and their schemas."""
        tools_to_use = active_tools if active_tools is not None else self.tools
        if not tools_to_use:
            return "You do not have access to any external tools."

        instruction = "You have access to the following tools:\n"
        for tool in tools_to_use.values():
            instruction += (
                f"- Name: {tool.name}\n"
                f"  Description: {tool.description}\n"
                f"  Parameters Schema: {json.dumps(tool.parameters_schema)}\n\n"
            )

        instruction += (
            "To use a tool, format your output as a JSON block with the key 'tool_call'. "
            "Example:\n"
            "```json\n"
            '{\n  "tool_call": {\n    "name": "tool_name",\n    "parameters": {"param1": "val1"}\n  }\n}\n'
            "```\n"
            "CRITICAL RULES — you MUST follow these exactly:\n"
            "1. If you need to use a tool, output ONLY the JSON block. Zero words before it. Zero words after it. No notes, no explanations, no parenthetical comments.\n"
            "2. If you do NOT need a tool, respond naturally with ONLY your message to the user. No JSON.\n"
            "3. NEVER mix prose and JSON in the same response.\n"
            "4. NEVER write '(Note: ...)' or 'I'll use the X tool' or any similar internal commentary. The user must never see your tool-selection reasoning."
        )
        return instruction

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
        active_tools: Optional[Dict[str, BaseTool]] = None,
        pdf_mode: bool = False,
    ) -> Dict[str, Any]:
        """
        Executes a turn for the agent.
        1. Prepares the system prompt with context, instructions, tools.
        2. Calls the LLM.
        3. Processes output: returns direct response or triggers tool execution.
        """
        # Build system prompt with tools and context
        full_sys_prompt = (
            f"{self.system_prompt}\n\n"
            f"--- KNOWLEDGE CONTEXT ---\n{context}\n\n"
            f"--- USER PREFERENCES ---\n{json.dumps(user_preferences)}\n\n"
            f"{self._get_tools_instruction(active_tools)}"
        )
        if not active_tools:
            full_sys_prompt += "\n\nRemember, answer the user's questions based on the knowledge context where applicable."

        messages = self.llm.build_messages(
            system_prompt=full_sys_prompt,
            user_message=user_message,
            history=history,
        )

        logger.info(f"[{self.agent_id}] Running LLM for tenant={tenant_id}, user={user_id}")
        response = await self.llm.complete(messages, temperature=0.2)
        content = response.content.strip()

        # Check for tool call in the output
        tool_call = self._parse_tool_call(content)
        if tool_call:
            tool_name = tool_call.get("name")
            tool_params = tool_call.get("parameters", {})

            if tool_name in self.tools:
                logger.info(f"[{self.agent_id}] Executing tool '{tool_name}' with params: {tool_params}")
                try:
                    tool_result = await self.tools[tool_name].execute(
                        tenant_id=tenant_id,
                        user_id=user_id,
                        session_id=session_id,
                        user_message=user_message,
                        history=history,
                        llm=self.llm,
                        **tool_params
                    )
                    
                    pdf_url = None
                    if pdf_mode and "structured_data" in tool_result:
                        pdf_url = await self._generate_pdf(tenant_id, user_id, tool_name, tool_result["structured_data"])
                        if pdf_url is None:
                            if "message" in tool_result:
                                tool_result["message"] += "\n\n(Note: PDF unavailable for this response)"

                    # If tool returned an error string but also has a message (e.g. no results found),
                    # it is a successful tool execution.
                    status_to_return = "tool_call"
                    if "error" in tool_result and not tool_result.get("message"):
                        status_to_return = "error"

                    # We return the tool call and result back to the orchestrator to resolve
                    return {
                        "status": status_to_return,
                        "tool_call": {
                            "name": tool_name,
                            "parameters": tool_params,
                        },
                        "tool_result": tool_result,
                        "agent_message": f"Executing {tool_name}...",
                        "pdf_url": pdf_url,
                        "error": tool_result.get("error") if status_to_return == "error" else None
                    }
                except Exception as e:
                    logger.error(f"[{self.agent_id}] Tool execution error: {e}", exc_info=True)
                    return {
                        "status": "error",
                        "error": f"Tool execution failed: {str(e)}",
                        "agent_message": "An error occurred while executing the action.",
                    }
            else:
                logger.warning(f"[{self.agent_id}] Tool '{tool_name}' requested but not available.")
        else:
            if "tool_call" in content.lower():
                logger.warning(f"[{self.agent_id}] Failed tool call formatting or mixed prose+JSON. Raw content:\n{content}")
                return {
                    "status": "respond",
                    "response": "I'm having trouble completing that action. Could you rephrase your request?"
                }
            content = self._sanitize_response(content)

        return {
            "status": "respond",
            "response": content,
        }

    def _sanitize_response(self, content: str) -> str:
        import re
        content = re.sub(r'\(Note:.*?\)', '', content, flags=re.IGNORECASE)
        content = re.sub(r'\[.*?tool.*?\]', '', content, flags=re.IGNORECASE)
        content = re.sub(r"(?i)I(?:'ll| will) use the.*?tool.*?(?:\.|$)", "", content)
        
        lines = content.split('\n')
        clean_lines = []
        for line in lines:
            if line.strip().startswith('```json') or line.strip().startswith('{"tool_call'):
                break
            clean_lines.append(line)
        content = '\n'.join(clean_lines).strip()
        
        if not content:
            return "I'm sorry, I ran into an issue processing that. Please try again."
        return content

    def _parse_tool_call(self, text: str) -> Optional[Dict[str, Any]]:
        """Attempt to parse a tool_call JSON object from LLM response text."""
        import re
        import json
        
        match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                if isinstance(data, dict) and "tool_call" in data:
                    return data["tool_call"]
            except json.JSONDecodeError:
                pass

        data = extract_json_object(text)
        if data and "tool_call" in data:
            return data["tool_call"]
        return None

    async def _generate_pdf(self, tenant_id: str, user_id: str, tool_name: str, structured_data: dict) -> str:
        """Generate a PDF for the given tool result. Uses PDFManager which handles caching internally."""
        try:
            from services.agent.pdf.manager import PDFManager
            if structured_data is None:
                return None
            file_id = await PDFManager.generate_pdf(tool_name, structured_data, tenant_id, user_id)
            return f"/api/files/pdf/{file_id}"
        except ValueError as e:
            logger.warning(f"[{self.agent_id}] PDF generation unmapped or invalid for {tool_name}: {e}")
            return None
        except Exception as e:
            logger.error(f"[{self.agent_id}] PDF generation failed for {tool_name}: {e}", exc_info=True)
            return None
