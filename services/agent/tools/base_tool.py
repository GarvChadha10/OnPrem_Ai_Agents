"""
Layer 8 — Tool Execution Layer
Abstract base class for all tools available to agents.
"""
from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTool(ABC):
    """Abstract base for all tools."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique identifier for the tool."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Detailed description explaining when and how the agent should use this tool."""
        pass

    @property
    @abstractmethod
    def parameters_schema(self) -> Dict[str, Any]:
        """JSON schema defining the input parameters for the tool."""
        pass

    @abstractmethod
    async def execute(self, tenant_id: str, user_id: str, **kwargs) -> Dict[str, Any]:
        """Execute the tool action."""
        pass
