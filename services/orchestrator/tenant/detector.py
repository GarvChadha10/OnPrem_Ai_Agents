"""
Orchestrator — Tenant Detector
Detects which tenant (business unit) should handle the request.
Phase 1: single-tenant, resolves from env. Phase 2+: multi-tenant routing.
"""
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_TENANT_ID = os.getenv("DEFAULT_TENANT_ID", "enterprise_corp")
DEFAULT_TENANT_NAME = os.getenv("DEFAULT_TENANT_NAME", "Enterprise Corp")


from typing import Optional

class TenantDetector:
    """
    Phase 1: Returns the configured single tenant.
    Phase 2: Will extract tenant from message context, user mapping, or API key.
    """

    def __init__(self):
        # Phase 2: load tenant registry from DB or config file
        self._tenant_registry = {
            DEFAULT_TENANT_ID: {
                "name": DEFAULT_TENANT_NAME,
                "agents": ["hr_agent", "it_agent", "kb_agent"],
                "active": True,
            }
        }

    async def detect(
        self,
        message: str,
        user_id: str,
        channel: str,
        api_key: Optional[str] = None,
    ) -> dict:
        """
        Detect the tenant for this request.
        Returns: {tenant_id, tenant_name, available_agents}
        """
        # Phase 1: always return default tenant
        tenant_id = DEFAULT_TENANT_ID
        tenant = self._tenant_registry.get(tenant_id, {})

        logger.info(f"[TenantDetector] Resolved tenant: {tenant_id}")
        return {
            "tenant_id": tenant_id,
            "tenant_name": tenant.get("name", tenant_id),
            "available_agents": tenant.get("agents", ["kb_agent"]),
        }

    def get_tenant(self, tenant_id: str) -> dict:
        return self._tenant_registry.get(tenant_id, {})
