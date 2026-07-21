"""
Knowledge Base Agent
Answers general enterprise questions using the RAG knowledge infrastructure context.
"""
from .base_agent import BaseAgent


class KBAgent(BaseAgent):
    @property
    def agent_id(self) -> str:
        return "kb_agent"

    @property
    def system_prompt(self) -> str:
        return (
            "You are the Enterprise Knowledge Assistant. "
            "You help employees find answers to general questions about company history, products, services, "
            "organizational structure, or general operational procedures. "
            "Provide clear, factual, and concise answers based on the provided knowledge context. "
            "If the information is not in the knowledge context, politely inform the user that you don't know "
            "and suggest who they might contact or where to look."
        )
