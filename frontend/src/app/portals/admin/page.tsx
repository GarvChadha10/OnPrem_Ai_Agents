"use client";

import { useState, useEffect } from "react";
import { portalApi, Ticket } from "@/lib/api";
import { isAuthenticated, hasPortalAccess } from "@/lib/auth";
import { useRouter } from "next/navigation";

export default function AdminPortal() {
  const router = useRouter();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!isAuthenticated() || !hasPortalAccess("admin_portal")) {
      router.push("/");
      return;
    }
    loadTickets();
  }, [router]);

  const loadTickets = async () => {
    try {
      const data = await portalApi.getAdminTickets();
      setTickets(data);
    } catch (error) {
      console.error("Failed to load Admin tickets", error);
    } finally {
      setLoading(false);
    }
  };

  const handleResolve = async (ticketId: string) => {
    try {
      await portalApi.resolveAdminTicket(ticketId, "Resolved by Admin team.");
      loadTickets();
    } catch (error) {
      console.error("Failed to resolve ticket", error);
    }
  };

  if (loading) return <div className="p-8 text-white">Loading Admin Portal...</div>;

  return (
    <div className="p-8 max-w-6xl mx-auto text-white">
      <h1 className="text-3xl font-bold mb-6 text-primary">Admin Portal</h1>
      <p className="text-text-muted mb-8">Manage administrative and facility requests.</p>

      <div className="space-y-4">
        {tickets.length === 0 ? (
          <div className="glass p-8 text-center text-text-muted rounded-xl">No pending Admin tickets.</div>
        ) : (
          tickets.map(t => (
            <div key={t.ticket_id} className="glass p-5 rounded-xl border border-white/10">
              <div className="flex justify-between items-start mb-3">
                <div>
                  <h3 className="text-lg font-semibold">{t.title}</h3>
                  <div className="text-sm text-text-muted mt-1">Ticket ID: {t.ticket_id} • Priority: {t.priority}</div>
                </div>
                <span className="badge hr">{t.status}</span>
              </div>
              
              <div className="bg-black/30 p-3 rounded-lg text-sm mb-4">
                <p><strong>Summary:</strong> {t.data.issue_summary}</p>
                <p><strong>Category:</strong> {t.data.category}</p>
              </div>

              <div className="flex justify-end">
                <button 
                  onClick={() => handleResolve(t.ticket_id)}
                  className="bg-primary hover:bg-primary/90 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors"
                >
                  Mark as Resolved
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
