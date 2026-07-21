export interface Session {
  session_id: string;
  title: string | null;
  last_message_at: string | null;
  message_count: number;
  created_at: string;
  is_archived: boolean;
}

export interface SessionGroup {
  today: Session[];
  yesterday: Session[];
  this_week: Session[];
  earlier: Session[];
}

export interface SessionMessage {
  role: "user" | "assistant";
  content: string;
  timestamp: string;
}

const ORCHESTRATOR_URL = process.env.NEXT_PUBLIC_API_URL?.replace('/api', '') || "";

export const sessionApi = {
  create: async (userId: string, tenantId: string, sessionId?: string): Promise<Session> => {
    const res = await fetch(`${ORCHESTRATOR_URL}/api/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, tenant_id: tenantId, session_id: sessionId })
    });
    if (!res.ok) throw new Error("Failed to create session");
    return res.json();
  },

  list: async (userId: string, tenantId: string): Promise<SessionGroup> => {
    const res = await fetch(`${ORCHESTRATOR_URL}/api/sessions/${userId}?tenant_id=${tenantId}`);
    if (!res.ok) throw new Error("Failed to list sessions");
    return res.json();
  },

  getMessages: async (sessionId: string, userId: string): Promise<SessionMessage[]> => {
    const res = await fetch(`${ORCHESTRATOR_URL}/api/sessions/${sessionId}/messages?user_id=${userId}`);
    if (!res.ok) throw new Error("Failed to get messages");
    return res.json();
  },

  archive: async (sessionId: string): Promise<void> => {
    // API endpoint not fully defined in requirements but assumed
    const res = await fetch(`${ORCHESTRATOR_URL}/api/sessions/${sessionId}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Failed to archive session");
  },

  generateLocalId: (): string => {
    return crypto.randomUUID();
  },
};
