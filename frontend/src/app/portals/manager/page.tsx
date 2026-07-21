"use client";

import { useState, useEffect } from "react";
import { portalApi, Ticket } from "@/lib/api";
import { isAuthenticated, hasPortalAccess } from "@/lib/auth";
import { useRouter } from "next/navigation";
import AppShell from "../../components/AppShell";

export default function ManagerPortal() {
  const router = useRouter();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    if (!isAuthenticated() || !hasPortalAccess("manager_portal")) {
      router.push("/");
      return;
    }
    loadTickets();
  }, [router, mounted]);

  const loadTickets = async () => {
    try {
      const data = await portalApi.getManagerTickets();
      setTickets(data);
    } catch (error) {
      console.error("Failed to load Manager tickets", error);
    } finally {
      setLoading(false);
    }
  };

  const handleDecision = async (ticketId: string, decision: "approved" | "denied") => {
    try {
      const note = notes[ticketId] || `Leave ${decision} by manager.`;
      await portalApi.decideLeave(ticketId, decision, note);
      loadTickets();
      setNotes(prev => ({ ...prev, [ticketId]: "" }));
    } catch (error) {
      console.error("Failed to make decision on leave", error);
    }
  };

  const handleNoteChange = (ticketId: string, value: string) => {
    setNotes(prev => ({ ...prev, [ticketId]: value }));
  };

  if (!mounted || loading) {
    return (
      <AppShell>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%" }}>
          Loading Manager Portal...
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div style={{ padding: "40px 48px", maxWidth: "900px", margin: "0 auto", width: "100%", overflowY: "auto" }}>
        
        {/* Page Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "32px", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "24px" }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "4px" }}>
              <div style={{ width: "32px", height: "32px", borderRadius: "8px", background: "rgba(29, 78, 216, 0.12)", display: "flex", alignItems: "center", justifyContent: "center", color: "#1d4ed8" }}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>
              </div>
              <h1 style={{ fontSize: "24px", fontFamily: "var(--font-heading)", fontWeight: 700, color: "var(--text-primary)" }}>
                Manager Portal
              </h1>
            </div>
            <p style={{ fontSize: "14px", color: "var(--text-muted)" }}>
              Review and approve leave requests from your direct reports.
            </p>
          </div>
          <div style={{ fontSize: "13px", color: "var(--text-secondary)", fontWeight: 500 }}>
            {tickets.length} Pending {tickets.length === 1 ? 'Request' : 'Requests'}
          </div>
        </div>

        {/* Tickets List */}
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {tickets.length === 0 ? (
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "64px 0" }}>
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ marginBottom: "16px" }}>
                <path d="M22 13V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h8"></path><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path><path d="M19 16v6"></path><path d="M16 19h6"></path>
              </svg>
              <span style={{ fontSize: "18px", color: "var(--text-secondary)", fontWeight: 500, marginBottom: "8px" }}>No pending leave requests</span>
            </div>
          ) : (
            tickets.map(t => {
              const ticketIdShort = t.ticket_id.slice(-8).toUpperCase();
              return (
                <div key={t.ticket_id} style={{ background: "var(--bg-elevated)", border: "1px solid var(--border-default)", borderRadius: "var(--radius-lg)", padding: "20px", display: "flex", flexDirection: "column", gap: "16px" }}>
                  
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                      <span style={{ fontSize: "16px", fontWeight: 600, color: "var(--text-primary)" }}>{t.title}</span>
                      <span style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                        Ticket ID: {ticketIdShort} • TYPE: {t.data?.leave_type?.toUpperCase() || 'LEAVE'} • {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <span style={{
                      background: "var(--warning-bg)",
                      color: "var(--warning)",
                      border: "1px solid var(--warning-border)",
                      fontSize: "10px",
                      textTransform: "uppercase",
                      fontWeight: 700,
                      borderRadius: "var(--radius-full)",
                      padding: "3px 10px"
                    }}>
                      {t.status}
                    </span>
                  </div>

                  {/* Data Section */}
                  {t.data && Object.keys(t.data).length > 0 && (
                    <div style={{ background: "var(--bg-overlay)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: "12px 14px", display: "flex", flexDirection: "column", gap: "8px" }}>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: "16px" }}>
                        <div style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "6px" }}>Type:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500, textTransform: "capitalize" }}>{t.data.leave_type}</span>
                        </div>
                        <div style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "6px" }}>Days:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500 }}>{t.data.days_requested}</span>
                        </div>
                        <div style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "6px" }}>From:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500 }}>{t.data.start_date}</span>
                        </div>
                        <div style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "6px" }}>To:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500 }}>{t.data.end_date}</span>
                        </div>
                      </div>
                      <div style={{ fontSize: "14px", marginTop: "4px" }}>
                        <span style={{ color: "var(--text-secondary)", marginRight: "6px" }}>Reason:</span>
                        <span style={{ color: "var(--text-primary)" }}>{t.data.reason}</span>
                      </div>
                    </div>
                  )}

                  <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                    <label style={{ fontSize: "12px", color: "var(--text-muted)", marginLeft: "2px" }}>Optional note</label>
                    <textarea
                      className="input"
                      style={{ resize: "vertical", minHeight: "72px" }}
                      placeholder="Add resolution note (optional)..."
                      value={notes[t.ticket_id] || ""}
                      onChange={(e) => handleNoteChange(t.ticket_id, e.target.value)}
                    />
                  </div>

                  <div style={{ display: "flex", justifyContent: "flex-end", gap: "12px", marginTop: "4px" }}>
                    <button
                      onClick={() => handleDecision(t.ticket_id, "denied")}
                      style={{
                        background: "var(--error-bg)",
                        color: "var(--error)",
                        border: "1px solid var(--error-border)",
                        fontSize: "13px",
                        fontWeight: 500,
                        cursor: "pointer",
                        padding: "7px 14px",
                        borderRadius: "var(--radius-md)",
                        transition: "filter var(--duration-fast)",
                      }}
                      onMouseEnter={(e) => e.currentTarget.style.filter = "brightness(1.1)"}
                      onMouseLeave={(e) => e.currentTarget.style.filter = "none"}
                    >
                      Deny
                    </button>
                    <button
                      onClick={() => handleDecision(t.ticket_id, "approved")}
                      style={{
                        background: "var(--success-bg)",
                        color: "var(--success)",
                        border: "1px solid var(--success-border)",
                        fontSize: "13px",
                        fontWeight: 500,
                        cursor: "pointer",
                        padding: "7px 14px",
                        borderRadius: "var(--radius-md)",
                        transition: "filter var(--duration-fast)",
                      }}
                      onMouseEnter={(e) => e.currentTarget.style.filter = "brightness(1.1)"}
                      onMouseLeave={(e) => e.currentTarget.style.filter = "none"}
                    >
                      Approve
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </AppShell>
  );
}
