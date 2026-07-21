"""
Layer 7B — Long-Term Memory (PostgreSQL)
Persists user profiles, preferences, conversation summaries, and interaction history.
"""
import logging
import os
from datetime import datetime
from typing import Optional
from uuid import uuid4

import asyncpg

logger = logging.getLogger(__name__)

POSTGRES_DSN = (
    f"postgresql://{os.getenv('POSTGRES_USER', 'agentuser')}:"
    f"{os.getenv('POSTGRES_PASSWORD', 'changeme_in_production')}@"
    f"{os.getenv('POSTGRES_HOST', 'postgres')}:"
    f"{os.getenv('POSTGRES_PORT', '5432')}/"
    f"{os.getenv('POSTGRES_DB', 'agentplatform')}"
)


class LongTermMemory:
    """PostgreSQL-backed long-term user memory."""

    def __init__(self, dsn: str = POSTGRES_DSN):
        self._dsn = dsn
        self._pool: Optional[asyncpg.Pool] = None

    async def init(self) -> None:
        """Initialize connection pool."""
        self._pool = await asyncpg.create_pool(self._dsn, min_size=2, max_size=10)
        logger.info("[LongTerm] PostgreSQL pool initialized")

    async def _pool_or_raise(self) -> asyncpg.Pool:
        if self._pool is None:
            await self.init()
        return self._pool  # type: ignore

    async def get_pool(self) -> asyncpg.Pool:
        """Get the connection pool, initializing it if necessary."""
        return await self._pool_or_raise()

    async def run_migrations(self) -> None:
        """Run SQL migrations to initialize tables at startup."""
        pool = await self._pool_or_raise()
        await pool.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                session_id    TEXT PRIMARY KEY,
                user_id       TEXT NOT NULL,
                tenant_id     TEXT NOT NULL,
                title         TEXT,
                created_at    TIMESTAMPTZ DEFAULT NOW(),
                last_message_at TIMESTAMPTZ,
                message_count INTEGER DEFAULT 0,
                is_archived   BOOLEAN DEFAULT FALSE
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, last_message_at DESC);

            CREATE TABLE IF NOT EXISTS messages (
                message_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                session_id    TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
                user_id       TEXT NOT NULL,
                role          TEXT NOT NULL,
                content       TEXT NOT NULL,
                intent        TEXT,
                agent_used    TEXT,
                created_at    TIMESTAMPTZ DEFAULT NOW()
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at ASC);

            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id     TEXT PRIMARY KEY,
                ticket_type   TEXT NOT NULL,
                created_by    TEXT NOT NULL,
                tenant_id     TEXT NOT NULL,
                status        TEXT NOT NULL DEFAULT 'pending',
                priority      TEXT NOT NULL DEFAULT 'medium',
                title         TEXT NOT NULL,
                data          TEXT NOT NULL,
                assigned_portal TEXT,
                assigned_to   TEXT,
                resolver_id   TEXT,
                resolution_note TEXT,
                created_at    TEXT NOT NULL,
                updated_at    TEXT NOT NULL
            );
        """)
        logger.info("[LongTerm] Ran PostgreSQL migrations successfully.")

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    async def create_session(
        self,
        session_id: str,
        user_id: str,
        tenant_id: str,
    ) -> dict:
        pool = await self._pool_or_raise()
        row = await pool.fetchrow(
            """
            INSERT INTO sessions (session_id, user_id, tenant_id, created_at, message_count)
            VALUES ($1, $2, $3, NOW(), 0)
            ON CONFLICT (session_id) DO UPDATE
              SET last_message_at = EXCLUDED.last_message_at
            RETURNING *
            """,
            session_id, user_id, tenant_id
        )
        return dict(row) if row else {}

    async def list_sessions(
        self,
        user_id: str,
        tenant_id: str,
        limit: int = 50,
        include_archived: bool = False,
    ) -> list[dict]:
        pool = await self._pool_or_raise()
        query = """
            SELECT session_id, title, created_at, last_message_at, message_count, is_archived
            FROM sessions
            WHERE user_id = $1 AND tenant_id = $2
        """
        if not include_archived:
            query += " AND is_archived = FALSE"
        query += " ORDER BY COALESCE(last_message_at, created_at) DESC LIMIT $3"
        
        rows = await pool.fetch(query, user_id, tenant_id, limit)
        return [dict(r) for r in rows]

    async def update_session_title(self, session_id: str, title: str) -> None:
        pool = await self._pool_or_raise()
        await pool.execute(
            "UPDATE sessions SET title = $1 WHERE session_id = $2",
            title, session_id
        )

    async def update_session_activity(self, session_id: str) -> None:
        pool = await self._pool_or_raise()
        await pool.execute(
            """
            UPDATE sessions
            SET last_message_at = NOW(),
                message_count = message_count + 1
            WHERE session_id = $1
            """,
            session_id
        )

    async def archive_session(self, session_id: str) -> None:
        pool = await self._pool_or_raise()
        await pool.execute(
            "UPDATE sessions SET is_archived = TRUE WHERE session_id = $1",
            session_id
        )

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    async def save_message(
        self,
        session_id: str,
        user_id: str,
        role: str,
        content: str,
        intent: str = "",
        agent_used: str = "",
    ) -> dict:
        # [Fix 2 Diagnostic] Record content length at the database write boundary.
        logger.info(
            f"[LongTerm.save_message] session={session_id} role={role} "
            f"content_len={len(content or '')}"
        )
        pool = await self._pool_or_raise()
        row = await pool.fetchrow(
            """
            INSERT INTO messages (session_id, user_id, role, content, intent, agent_used, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, NOW())
            RETURNING *
            """,
            session_id, user_id, role, content, intent, agent_used
        )
        return dict(row) if row else {}

    async def get_messages(
        self,
        session_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict]:
        pool = await self._pool_or_raise()
        rows = await pool.fetch(
            """
            SELECT message_id, session_id, user_id, role, content, intent, agent_used, created_at
            FROM messages
            WHERE session_id = $1
            ORDER BY created_at ASC
            LIMIT $2 OFFSET $3
            """,
            session_id, limit, offset
        )
        # return messages in ASC order for LLM context / frontend viewing
        return [dict(r) for r in rows]


    # ------------------------------------------------------------------
    # User Profile
    # ------------------------------------------------------------------

    async def upsert_user(
        self,
        user_id: str,
        channel: str,
        tenant_id: str,
        display_name: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> None:
        pool = await self._pool_or_raise()
        await pool.execute(
            """
            INSERT INTO users (user_id, channel, tenant_id, display_name, metadata, created_at, updated_at)
            VALUES ($1, $2, $3, $4, $5::jsonb, NOW(), NOW())
            ON CONFLICT (user_id) DO UPDATE
              SET display_name = EXCLUDED.display_name,
                  metadata = EXCLUDED.metadata,
                  updated_at = NOW()
            """,
            user_id,
            channel,
            tenant_id,
            display_name,
            str(metadata or {}),
        )

    async def get_user(self, user_id: str) -> Optional[dict]:
        pool = await self._pool_or_raise()
        row = await pool.fetchrow(
            "SELECT * FROM users WHERE user_id = $1", user_id
        )
        return dict(row) if row else None

    # ------------------------------------------------------------------
    # Preferences
    # ------------------------------------------------------------------

    async def set_preference(self, user_id: str, key: str, value: str) -> None:
        pool = await self._pool_or_raise()
        await pool.execute(
            """
            INSERT INTO user_preferences (user_id, pref_key, pref_value, updated_at)
            VALUES ($1, $2, $3, NOW())
            ON CONFLICT (user_id, pref_key) DO UPDATE
              SET pref_value = EXCLUDED.pref_value, updated_at = NOW()
            """,
            user_id, key, value,
        )

    async def get_preferences(self, user_id: str) -> dict:
        pool = await self._pool_or_raise()
        rows = await pool.fetch(
            "SELECT pref_key, pref_value FROM user_preferences WHERE user_id = $1",
            user_id,
        )
        return {r["pref_key"]: r["pref_value"] for r in rows}

    # ------------------------------------------------------------------
    # Conversation Summary
    # ------------------------------------------------------------------

    async def save_conversation_summary(
        self,
        session_id: str,
        user_id: str,
        tenant_id: str,
        summary: str,
        intent: str,
        agent_used: str,
    ) -> str:
        pool = await self._pool_or_raise()
        record_id = str(uuid4())
        await pool.execute(
            """
            INSERT INTO conversation_summaries
              (id, session_id, user_id, tenant_id, summary, intent, agent_used, created_at)
            VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
            """,
            record_id, session_id, user_id, tenant_id, summary, intent, agent_used,
        )
        return record_id

    async def get_recent_summaries(self, user_id: str, limit: int = 5) -> list[dict]:
        pool = await self._pool_or_raise()
        rows = await pool.fetch(
            """
            SELECT session_id, summary, intent, agent_used, created_at
            FROM conversation_summaries
            WHERE user_id = $1
            ORDER BY created_at DESC
            LIMIT $2
            """,
            user_id, limit,
        )
        return [dict(r) for r in rows]

    async def ping(self) -> bool:
        try:
            pool = await self._pool_or_raise()
            await pool.fetchval("SELECT 1")
            return True
        except Exception:
            return False


_long_term_memory: Optional[LongTermMemory] = None


def get_long_term_memory() -> LongTermMemory:
    global _long_term_memory
    if _long_term_memory is None:
        _long_term_memory = LongTermMemory()
    return _long_term_memory
