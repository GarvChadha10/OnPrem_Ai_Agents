"""
Layer 3 — Communication Service
Session Manager using Redis to map external identifiers (phone numbers, web client IDs)
to active platform session IDs and track session metadata.
"""
import logging
import os
import uuid
from typing import Optional

import redis.asyncio as aioredis
import httpx

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")
REDIS_TTL = int(os.getenv("REDIS_TTL_SECONDS", "3600"))
ORCHESTRATOR_SERVICE_URL = os.getenv("ORCHESTRATOR_SERVICE_URL", "http://orchestrator:8002")


class SessionManager:
    """Manages active communication sessions."""

    def __init__(self, redis_url: str = REDIS_URL):
        self._redis_url = redis_url
        self._client: Optional[aioredis.Redis] = None

    async def _get_client(self) -> aioredis.Redis:
        if self._client is None:
            self._client = await aioredis.from_url(
                self._redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
        return self._client

    def _mapping_key(self, external_id: str) -> str:
        return f"session:map:{external_id}"

    async def create_session_in_postgres(self, session_id: str, user_id: str, tenant_id: str) -> None:
        """Call the orchestrator to ensure the session is created in PG."""
        try:
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"{ORCHESTRATOR_SERVICE_URL}/api/sessions",
                    json={"session_id": session_id, "user_id": user_id, "tenant_id": tenant_id},
                    timeout=5.0
                )
        except Exception as e:
            logger.warning(f"[SessionManager] Could not create PG session {session_id}: {e}")

    async def get_or_create_session(self, external_id: str, session_id: Optional[str] = None) -> str:
        """
        Maps an external user identifier (like a phone number or web client id)
        to a stable UUID session ID. Creates one if it doesn't exist.
        If session_id is provided, sets it directly.
        """
        client = await self._get_client()
        key = self._mapping_key(external_id)

        if session_id:
            # Overwrite current mapping with the provided session_id
            await client.set(key, session_id, ex=REDIS_TTL)
            logger.info(f"[SessionManager] Set explicit session {session_id} for external_id {external_id}")
            actual_user_id = external_id[4:] if external_id.startswith("web_") else external_id
            await self.create_session_in_postgres(session_id, actual_user_id, "enterprise_corp")
            # [Fix 2 Diagnostic] Confirm the session_id being returned to the WebSocket handler
            logger.info(f"[SessionManager.get_or_create_session] Returning explicit session_id={session_id} for external_id={external_id}")
            return session_id

        existing_session_id = await client.get(key)
        if not existing_session_id:
            existing_session_id = str(uuid.uuid4())
            await client.set(key, existing_session_id, ex=REDIS_TTL)
            logger.info(f"[SessionManager] Created new session {existing_session_id} for external_id {external_id}")
            actual_user_id = external_id[4:] if external_id.startswith("web_") else external_id
            await self.create_session_in_postgres(existing_session_id, actual_user_id, "enterprise_corp")
        else:
            # Refresh TTL
            await client.expire(key, REDIS_TTL)

        # [Fix 2 Diagnostic] Confirm the final session_id being handed back
        logger.info(f"[SessionManager.get_or_create_session] Returning session_id={existing_session_id} for external_id={external_id}")
        return existing_session_id

    async def get_session(self, external_id: str) -> Optional[str]:
        client = await self._get_client()
        return await client.get(self._mapping_key(external_id))

    async def close_session(self, external_id: str) -> None:
        client = await self._get_client()
        await client.delete(self._mapping_key(external_id))
        logger.info(f"[SessionManager] Closed session mapping for external_id {external_id}")
