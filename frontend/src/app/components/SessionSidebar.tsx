"use client";

import React, { useEffect, useState } from "react";
import { sessionApi, SessionGroup, SessionMessage } from "../../lib/sessions";

interface SessionSidebarProps {
  userId: string;
  tenantId: string;
  activeSessionId: string;
  onSessionSelect: (sessionId: string, messages: SessionMessage[]) => void;
  onNewChat: (newSessionId: string) => void;
}

export default function SessionSidebar({
  userId,
  tenantId,
  activeSessionId,
  onSessionSelect,
  onNewChat,
}: SessionSidebarProps) {
  const [sessionGroup, setSessionGroup] = useState<SessionGroup | null>(null);

  const fetchSessions = async () => {
    try {
      const data = await sessionApi.list(userId, tenantId);
      setSessionGroup(data);
    } catch (e) {
      console.error("Failed to fetch sessions", e);
    }
  };

  useEffect(() => {
    fetchSessions();
    const interval = setInterval(fetchSessions, 30000);
    return () => clearInterval(interval);
  }, [userId, tenantId]);

  const handleNewChatClick = async () => {
    const newSessionId = sessionApi.generateLocalId();
    try {
      await sessionApi.create(userId, tenantId, newSessionId);
    } catch (e) {
      console.error("Error pre-creating session in DB", e);
    }
    onNewChat(newSessionId);
    setTimeout(fetchSessions, 1000);
  };

  const handleSessionClick = async (sessionId: string) => {
    try {
      const messages = await sessionApi.getMessages(sessionId, userId);
      onSessionSelect(sessionId, messages);
    } catch (e) {
      console.error("Error loading session messages", e);
    }
  };

  const handleArchive = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    try {
      await sessionApi.archive(sessionId);
      fetchSessions();
    } catch (err) {
      console.error("Error archiving session", err);
    }
  };

  const renderGroup = (label: string, sessions: any[]) => {
    if (!sessions || sessions.length === 0) return null;
    return (
      <div style={{ marginBottom: "12px" }}>
        <div style={{
          fontSize: '11px',
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.08em',
          color: 'var(--text-muted)',
          padding: '14px 12px 5px 12px',
        }}>
          {label}
        </div>
        <div style={{ paddingRight: "4px" }}>
          {sessions.map((session) => {
            const isActive = session.session_id === activeSessionId;
            return (
              <div
                key={session.session_id}
                className={`session-item ${isActive ? "active" : ""}`}
                onClick={() => handleSessionClick(session.session_id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  padding: '7px 10px',
                  borderRadius: isActive ? '0 var(--radius-sm) var(--radius-sm) 0' : 'var(--radius-md)',
                  cursor: 'pointer',
                  background: isActive ? 'rgba(37, 99, 235, 0.06)' : 'transparent',
                  borderLeft: isActive ? '3px solid var(--primary-500)' : '3px solid transparent',
                  paddingLeft: '10px',
                  transition: 'background var(--duration-fast) var(--ease-smooth)',
                  position: 'relative',
                  marginBottom: '2px'
                }}
              >
                {/* Session title */}
                <span style={{
                  flex: 1,
                  fontSize: '13px',
                  color: isActive ? 'var(--text-primary)' : 'var(--text-secondary)',
                  overflow: 'hidden',
                  whiteSpace: 'nowrap',
                  textOverflow: 'ellipsis',
                  fontWeight: isActive ? 600 : 400,
                  pointerEvents: 'none',
                }}>
                  {session.title || 'New conversation'}
                </span>

                {/* Delete button — only visible on hover via CSS class */}
                <button
                  className="session-delete-btn"
                  onClick={(e) => handleArchive(e, session.session_id)}
                  aria-label="Delete conversation"
                  style={{
                    flexShrink: 0,
                    background: 'none',
                    border: 'none',
                    cursor: 'pointer',
                    color: 'var(--text-secondary)',
                    padding: '2px 4px',
                    borderRadius: '4px',
                    fontSize: '16px',
                    lineHeight: 1,
                    opacity: 0,       // hidden by default
                    transition: 'opacity var(--duration-fast), color var(--duration-fast)',
                  }}
                  onMouseEnter={(e) => e.currentTarget.style.color = "var(--danger, #dc2626)"}
                  onMouseLeave={(e) => e.currentTarget.style.color = "var(--text-secondary)"}
                >
                  ✕
                </button>
              </div>
            );
          })}
        </div>
      </div>
    );
  };

  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      <button
        onClick={handleNewChatClick}
        style={{
          background: "var(--primary-gradient)",
          color: "white",
          border: "none",
          width: "100%",
          borderRadius: "var(--radius-md)",
          padding: "10px",
          cursor: "pointer",
          fontWeight: 600,
          fontSize: "13px",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          gap: "8px",
          transition: "transform var(--duration-fast), filter var(--duration-fast)"
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.transform = "translateY(-1px)";
          e.currentTarget.style.filter = "brightness(1.1)";
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.transform = "none";
          e.currentTarget.style.filter = "none";
        }}
      >
        ✦ New Chat
      </button>

      {sessionGroup ? (
        (sessionGroup.today?.length === 0 && sessionGroup.yesterday?.length === 0 && sessionGroup.this_week?.length === 0 && sessionGroup.earlier?.length === 0) ? (
          <div style={{
            padding: '24px 12px',
            textAlign: 'center',
            color: 'var(--text-muted)',
            fontSize: '13px',
            lineHeight: 1.6,
          }}>
            No conversations yet.<br/>
            <span style={{ fontSize: '12px' }}>Start a new chat above.</span>
          </div>
        ) : (
          <div style={{ marginTop: "12px", overflowY: "auto", flex: 1 }} className="sidebar-scroll-area">
            {renderGroup("Today", sessionGroup.today)}
            {renderGroup("Yesterday", sessionGroup.yesterday)}
            {renderGroup("This Week", sessionGroup.this_week)}
            {renderGroup("Older", sessionGroup.earlier)}
          </div>
        )
      ) : null}

      <style jsx>{`
        .sidebar-scroll-area::-webkit-scrollbar {
          width: 3px;
          background: transparent;
        }
        .sidebar-scroll-area::-webkit-scrollbar-thumb {
          background: rgba(15, 23, 42, 0.06);
          border-radius: 3px;
        }
        .session-item:hover .session-delete-btn {
          opacity: 1 !important;
        }
        .session-delete-btn:hover {
          background: rgba(15, 23, 42, 0.08) !important;
          color: var(--error) !important;
        }
      `}</style>
    </div>
  );
}
