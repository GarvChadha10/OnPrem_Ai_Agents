"""
Layer 7A — Short-Term Memory (Redis)
Stores conversation windows, active sessions, and ephemeral context.
TTL-based auto-expiry for conversation history.
"""
import json
import logging
import os
from typing import Optional

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")
REDIS_TTL = int(os.getenv("REDIS_TTL_SECONDS", "3600"))
MAX_HISTORY_MESSAGES = 20


class ShortTermMemory:
    """Redis-backed short-term conversation memory."""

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

    def _conv_key(self, session_id: str) -> str:
        return f"conv:{session_id}:history"

    def _context_key(self, session_id: str) -> str:
        return f"conv:{session_id}:context"

    async def add_message(self, session_id: str, role: str, content: str) -> None:
        """Append a message to the conversation history."""
        client = await self._get_client()
        key = self._conv_key(session_id)
        message = json.dumps({"role": role, "content": content})

        async with client.pipeline() as pipe:
            pipe.rpush(key, message)
            pipe.ltrim(key, -MAX_HISTORY_MESSAGES, -1)  # keep last N messages
            pipe.expire(key, REDIS_TTL)
            await pipe.execute()

        logger.debug(f"[ShortTerm] Added {role} message to session {session_id}")

    async def get_history(self, session_id: str) -> list[dict]:
        """Return the full conversation history for a session."""
        client = await self._get_client()
        raw = await client.lrange(self._conv_key(session_id), 0, -1)
        return [json.loads(m) for m in raw]

    async def set_context(self, session_id: str, context: dict) -> None:
        """Store arbitrary session context (intent, tenant, etc.)."""
        client = await self._get_client()
        key = self._context_key(session_id)
        await client.set(key, json.dumps(context), ex=REDIS_TTL)

    async def get_context(self, session_id: str) -> dict:
        """Retrieve session context."""
        client = await self._get_client()
        raw = await client.get(self._context_key(session_id))
        return json.loads(raw) if raw else {}

    async def set_slot_state(self, tenant_id: str, user_id: str, session_id: str, slot_key: str, state: dict) -> None:
        """Store slot filling state for a specific tool flow."""
        client = await self._get_client()
        key = f"slot:{tenant_id}:{user_id}:{session_id}:{slot_key}"
        await client.set(key, json.dumps(state), ex=REDIS_TTL)

    async def get_slot_state(self, tenant_id: str, user_id: str, session_id: str, slot_key: str) -> dict:
        """Retrieve slot filling state."""
        client = await self._get_client()
        key = f"slot:{tenant_id}:{user_id}:{session_id}:{slot_key}"
        raw = await client.get(key)
        return json.loads(raw) if raw else {}

    async def clear_slot_state(self, tenant_id: str, user_id: str, session_id: str, slot_key: str) -> None:
        """Clear slot filling state."""
        client = await self._get_client()
        key = f"slot:{tenant_id}:{user_id}:{session_id}:{slot_key}"
        await client.delete(key)

    async def clear_session(self, session_id: str) -> None:
        """Delete all keys for a session."""
        client = await self._get_client()
        keys = await client.keys(f"conv:{session_id}:*")
        if keys:
            await client.delete(*keys)
        logger.info(f"[ShortTerm] Cleared session {session_id}")

    async def ping(self) -> bool:
        """Health check."""
        try:
            client = await self._get_client()
            return await client.ping()
        except Exception:
            return False


# Module-level singleton
_short_term_memory: Optional[ShortTermMemory] = None


def get_short_term_memory() -> ShortTermMemory:
    global _short_term_memory
    if _short_term_memory is None:
        _short_term_memory = ShortTermMemory()
    return _short_term_memory
