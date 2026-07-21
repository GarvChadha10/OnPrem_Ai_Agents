"use client";

import { useState, useEffect } from "react";
import { portalApi, Ticket } from "@/lib/api";
import { isAuthenticated, hasPortalAccess } from "@/lib/auth";
import { useRouter } from "next/navigation";
import AppShell from "../../components/AppShell";

export default function HRPortal() {
  const router = useRouter();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    if (!isAuthenticated() || !hasPortalAccess("hr_portal")) {
      router.push("/");
      return;
    }
    loadTickets();
  }, [router, mounted]);

  const loadTickets = async () => {
    try {
      const data = await portalApi.getHRTickets("pending");
      setTickets(data);
    } catch (error) {
      console.error("Failed to load HR tickets", error);
    } finally {
      setLoading(false);
    }
  };

  const handleResolve = async (ticketId: string) => {
    try {
      await portalApi.resolveHRTicket(ticketId, "Resolved by HR team.", "resolved");
      loadTickets();
    } catch (error) {
      console.error("Failed to resolve ticket", error);
    }
  };

  if (!mounted || loading) {
    return (
      <AppShell>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%" }}>
          Loading HR Portal...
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
              <div style={{ width: "32px", height: "32px", borderRadius: "8px", background: "rgba(37, 99, 235, 0.12)", display: "flex", alignItems: "center", justifyContent: "center", color: "var(--primary-500)" }}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>
              </div>
              <h1 style={{ fontSize: "24px", fontFamily: "var(--font-heading)", fontWeight: 700, color: "var(--text-primary)" }}>
                HR Portal
              </h1>
            </div>
            <p style={{ fontSize: "14px", color: "var(--text-muted)" }}>
              Manage employee complaints and HR inquiries.
            </p>
          </div>
          <div style={{ fontSize: "13px", color: "var(--text-secondary)", fontWeight: 500 }}>
            {tickets.length} Pending {tickets.length === 1 ? 'Item' : 'Items'}
          </div>
        </div>

        {/* Tickets List */}
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {tickets.length === 0 ? (
            <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: "64px 0" }}>
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" style={{ marginBottom: "16px" }}>
                <path d="M22 13V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h8"></path><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"></path><path d="M19 16v6"></path><path d="M16 19h6"></path>
              </svg>
              <span style={{ fontSize: "18px", color: "var(--text-secondary)", fontWeight: 500, marginBottom: "8px" }}>No pending HR tickets</span>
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
                        Ticket ID: {ticketIdShort} • PRIORITY: {t.priority?.toUpperCase() || 'NORMAL'} • {new Date(t.created_at).toLocaleDateString()}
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
                      {Object.entries(t.data).map(([key, value]) => (
                        <div key={key} style={{ fontSize: "14px" }}>
                          <span style={{ color: "var(--text-secondary)", marginRight: "8px", textTransform: "capitalize" }}>{key.replace(/_/g, ' ')}:</span>
                          <span style={{ color: "var(--text-primary)", fontWeight: 500 }}>{String(value)}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  <div style={{ display: "flex", justifyContent: "flex-end", marginTop: "8px" }}>
                    <button
                      onClick={() => handleResolve(t.ticket_id)}
                      style={{
                        background: "var(--primary-gradient)",
                        color: "white",
                        border: "none",
                        fontSize: "13px",
                        fontWeight: 500,
                        cursor: "pointer",
                        padding: "7px 14px",
                        borderRadius: "var(--radius-md)",
                        transition: "transform var(--duration-fast)",
                      }}
                      onMouseEnter={(e) => e.currentTarget.style.transform = "translateY(-1px)"}
                      onMouseLeave={(e) => e.currentTarget.style.transform = "none"}
                    >
                      Mark as Resolved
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
