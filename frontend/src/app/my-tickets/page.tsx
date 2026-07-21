"use client";

import { useState, useEffect } from "react";
import { portalApi, Ticket } from "@/lib/api";
import { isAuthenticated } from "@/lib/auth";
import { useRouter } from "next/navigation";
import AppShell from "../components/AppShell";

export default function MyTicketsPage() {
  const router = useRouter();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    if (!isAuthenticated()) {
      router.push("/login");
      return;
    }
    loadTickets();
  }, [router, mounted]);

  const loadTickets = async () => {
    try {
      const data = await portalApi.getMyTickets();
      setTickets(data);
    } catch (error) {
      console.error("Failed to load my tickets", error);
    } finally {
      setLoading(false);
    }
  };

  const handleClearResolved = async () => {
    if (!confirm("Are you sure you want to clear all resolved and completed tickets?")) return;
    try {
      await portalApi.clearMyResolvedTickets();
      await loadTickets();
    } catch (e) {
      alert("Failed to clear tickets");
    }
  };

  const handleCancelTicket = async (ticketId: string) => {
    if (!confirm("Are you sure you want to cancel this ticket?")) return;
    try {
      await portalApi.cancelMyTicket(ticketId);
      await loadTickets();
    } catch (e) {
      alert("Failed to cancel ticket");
    }
  };

  if (!mounted || loading) {
    return (
      <AppShell>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%" }}>
          Loading your tickets...
        </div>
      </AppShell>
    );
  }

  const hasResolved = tickets.some(t => t.status !== 'pending');

  const renderStatusPill = (status: string) => {
    let bg, color, border;
    switch (status) {
      case 'pending':
        bg = 'var(--warning-bg)';
        color = 'var(--warning)';
        border = 'var(--warning-border)';
        break;
      case 'approved':
      case 'resolved':
        bg = 'var(--success-bg)';
        color = 'var(--success)';
        border = 'var(--success-border)';
        break;
      case 'denied':
        bg = 'var(--error-bg)';
        color = 'var(--error)';
        border = 'var(--error-border)';
        break;
      case 'cancelled':
      default:
        bg = 'var(--bg-overlay)';
        color = 'var(--text-muted)';
        border = 'var(--border-subtle)';
        break;
    }

    return (
      <span style={{
        background: bg,
        color: color,
        border: `1px solid ${border}`,
        fontSize: "10px",
        textTransform: "uppercase",
        fontWeight: 700,
        borderRadius: "var(--radius-full)",
        padding: "3px 10px"
      }}>
        {status}
      </span>
    );
  };

  return (
    <AppShell>
      <div style={{ padding: "40px 48px", maxWidth: "900px", margin: "0 auto", width: "100%", overflowY: "auto" }}>
        
        {/* Page Header */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end", marginBottom: "32px", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "24px" }}>
          <div>
            <h1 style={{ fontSize: "24px", fontFamily: "var(--font-heading)", fontWeight: 700, color: "var(--text-primary)", marginBottom: "4px" }}>
              My Tickets
            </h1>
            <p style={{ fontSize: "14px", color: "var(--text-muted)" }}>
              Track and manage your submitted requests.
            </p>
          </div>
          {hasResolved && (
            <button
              onClick={handleClearResolved}
              style={{
                background: "var(--error-bg)",
                color: "var(--error)",
                border: "1px solid var(--error-border)",
                borderRadius: "var(--radius-md)",
                fontSize: "13px",
                fontWeight: 500,
                padding: "8px 14px",
                cursor: "pointer",
                transition: "filter var(--duration-fast)",
              }}
              onMouseEnter={(e) => e.currentTarget.style.filter = "brightness(1.1)"}
              onMouseLeave={(e) => e.currentTarget.style.filter = "none"}
            >
              Clear Resolved
            </button>
          )}
        </div>

        {/* Tickets List */}
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {tickets.length === 0 ? (
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "64px 0" }}>
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ marginBottom: "16px" }}>
                <path d="M22 13V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h8"></path><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path><path d="M19 16v6"></path><path d="M16 19h6"></path>
              </svg>
              <span style={{ fontSize: "18px", color: "var(--text-secondary)", fontWeight: 500, marginBottom: "8px" }}>No tickets yet</span>
              <span style={{ fontSize: "14px", color: "var(--text-muted)" }}>Requests you make through the chat will appear here.</span>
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
                        Ticket ID: {ticketIdShort} • {(t.assigned_portal || t.portal_type || 'UNKNOWN').replace('_', ' ').toUpperCase()} • {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    {renderStatusPill(t.status)}
                  </div>

                  {/* Data Section if ticket has it */}
                  {t.data && Object.keys(t.data).length > 0 && (
                    <div style={{ background: "var(--bg-overlay)", border: "1px solid var(--border-subtle)", borderRadius: "var(--radius-md)", padding: "12px 14px", display: "flex", flexDirection: "column", gap: "8px" }}>
                      {Object.entries(t.data).map(([key, value]) => (
                        <div key={key} style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "8px" }}>{key}:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500 }}>
                            {typeof value === 'object' && value !== null 
                              ? Object.entries(value).map(([k, v]) => `${k}: ${v}`).join(', ') 
                              : String(value)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}

                  {t.resolution_note && (
                    <div style={{ background: "rgba(13, 148, 136, 0.06)", border: "1px solid rgba(13, 148, 136, 0.14)", borderRadius: "var(--radius-md)", padding: "12px 14px", fontSize: "14px" }}>
                      <span style={{ color: "var(--teal-500)", fontWeight: 600, marginRight: "8px" }}>Resolution:</span>
                      <span style={{ color: "var(--text-primary)" }}>{t.resolution_note}</span>
                    </div>
                  )}

                  {t.status === 'pending' && (
                    <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "8px" }}>
                      <button
                        onClick={() => handleCancelTicket(t.ticket_id)}
                        style={{
                          background: "none",
                          border: "none",
                          color: "var(--error)",
                          fontSize: "13px",
                          fontWeight: 500,
                          cursor: "pointer",
                          padding: "4px 8px",
                          borderRadius: "var(--radius-sm)",
                          transition: "background var(--duration-fast)"
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.background = "var(--error-bg)"}
                        onMouseLeave={(e) => e.currentTarget.style.background = "transparent"}
                      >
                        Cancel Ticket
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </AppShell>
  );
}
