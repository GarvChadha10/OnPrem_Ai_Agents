-- PostgreSQL schema for the Agent Platform long-term memory
-- Runs automatically on first container start via docker-entrypoint-initdb.d

-- Users table
CREATE TABLE IF NOT EXISTS users (
    user_id      TEXT PRIMARY KEY,
    channel      TEXT NOT NULL,                         -- whatsapp | web | voice
    tenant_id    TEXT NOT NULL,
    display_name TEXT,
    metadata     JSONB DEFAULT '{}',
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    updated_at   TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_users_tenant ON users (tenant_id);

-- User preferences
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id    TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    pref_key   TEXT NOT NULL,
    pref_value TEXT NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (user_id, pref_key)
);

-- Conversation summaries (one row per session)
CREATE TABLE IF NOT EXISTS conversation_summaries (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id  TEXT NOT NULL,
    user_id     TEXT REFERENCES users(user_id) ON DELETE SET NULL,
    tenant_id   TEXT NOT NULL,
    summary     TEXT NOT NULL,
    intent      TEXT,
    agent_used  TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_conv_user ON conversation_summaries (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_conv_tenant ON conversation_summaries (tenant_id, created_at DESC);

-- Audit log for all agent actions
CREATE TABLE IF NOT EXISTS audit_log (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id   TEXT NOT NULL,
    user_id      TEXT,
    tenant_id    TEXT NOT NULL,
    event_type   TEXT NOT NULL,   -- llm_call | tool_call | retrieval | error
    payload      JSONB DEFAULT '{}',
    created_at   TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_audit_session ON audit_log (session_id);
CREATE INDEX IF NOT EXISTS idx_audit_tenant ON audit_log (tenant_id, created_at DESC);
