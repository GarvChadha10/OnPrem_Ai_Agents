"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { getProfile, isAuthenticated } from "@/lib/auth";
import AppShell from "../components/AppShell";

export default function SensitiveGrievancePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<any>(null);
  const [mounted, setMounted] = useState(false);

  const [severity, setSeverity] = useState("high");
  const [whatHappened, setWhatHappened] = useState("");
  const [whereItHappened, setWhereItHappened] = useState("");
  const [accusedName, setAccusedName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!mounted) return;
    if (!isAuthenticated()) {
      router.push("/login");
    } else {
      setProfile(getProfile());
    }
  }, [router, mounted]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    
    setSubmitting(true);
    setError(null);

    const ORCHESTRATOR_URL = process.env.NEXT_PUBLIC_API_URL?.replace('/api', '') || "";

    try {
      const response = await fetch(`${ORCHESTRATOR_URL}/api/tickets/sensitive`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          user_id: profile.user_id,
          tenant_id: profile.tenant_id || "enterprise_corp",
          severity,
          what_happened: whatHappened,
          where_it_happened: whereItHappened,
          accused_name: accusedName || undefined,
        }),
      });

      if (!response.ok) {
        throw new Error("Failed to submit grievance");
      }

      router.push("/my-tickets");
    } catch (err) {
      console.error(err);
      setError("An error occurred while submitting your grievance. Please try again.");
      setSubmitting(false);
    }
  };

  if (!mounted || !profile) {
    return (
      <AppShell>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100%" }}>
          Loading...
        </div>
      </AppShell>
    );
  }

  const getSeverityColor = (val: string) => {
    if (val === 'high') return 'var(--error)';
    if (val === 'medium') return 'var(--warning)';
    return 'var(--success)';
  };

  return (
    <AppShell>
      <div style={{ padding: "40px 48px", maxWidth: "800px", margin: "0 auto", width: "100%", overflowY: "auto" }}>
        
        {/* Banner */}
        <div style={{
          background: "var(--bg-overlay)",
          borderLeft: "3px solid var(--error)",
          borderRadius: "var(--radius-md)",
          padding: "16px 20px",
          display: "flex",
          gap: "16px",
          marginBottom: "32px",
          boxShadow: "var(--shadow-sm)"
        }}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--text-primary)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}>
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
          </svg>
          <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
            <span style={{ fontSize: "15px", fontWeight: 600, color: "var(--text-primary)" }}>Confidential Grievance Report</span>
            <span style={{ fontSize: "13px", color: "var(--text-muted)" }}>This report is encrypted and sent directly to a dedicated HR officer.</span>
          </div>
        </div>

        <div style={{ background: "var(--bg-elevated)", border: "1px solid var(--border-default)", borderRadius: "var(--radius-lg)", padding: "32px" }}>
          <h1 style={{ fontSize: "22px", fontFamily: "var(--font-heading)", color: "var(--text-primary)", marginBottom: "24px" }}>
            File a Sensitive Grievance
          </h1>

          {error && (
            <div style={{ background: "var(--error-bg)", color: "var(--error)", padding: "12px 16px", borderRadius: "var(--radius-md)", marginBottom: "24px", border: "1px solid var(--error-border)", fontSize: "14px", display: "flex", alignItems: "center", gap: "8px" }}>
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
            
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>
                Severity <span style={{ color: "var(--error)" }}>*</span>
              </label>
              <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
                <div style={{ position: "absolute", left: "14px", width: "8px", height: "8px", borderRadius: "50%", background: getSeverityColor(severity) }} />
                <select 
                  value={severity} 
                  onChange={(e) => setSeverity(e.target.value)}
                  className="input"
                  style={{ paddingLeft: "32px", appearance: "none" }}
                  required
                >
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ position: "absolute", right: "14px", pointerEvents: "none" }}>
                  <polyline points="6 9 12 15 18 9"></polyline>
                </svg>
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>
                What happened? <span style={{ color: "var(--error)" }}>*</span>
              </label>
              <textarea 
                value={whatHappened}
                onChange={(e) => setWhatHappened(e.target.value)}
                className="input"
                style={{ minHeight: "120px", resize: "vertical" }}
                placeholder="Please describe the incident in detail..."
                required
              />
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>
                Where did it happen? <span style={{ color: "var(--error)" }}>*</span>
              </label>
              <input 
                type="text"
                value={whereItHappened}
                onChange={(e) => setWhereItHappened(e.target.value)}
                className="input"
                placeholder="Location, meeting, or context..."
                required
              />
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>
                Name of accused <span style={{ color: "var(--text-muted)", fontWeight: 400 }}>(Optional)</span>
              </label>
              <input 
                type="text"
                value={accusedName}
                onChange={(e) => setAccusedName(e.target.value)}
                className="input"
                placeholder="Name of the person involved"
              />
            </div>

            <button 
              type="submit" 
              disabled={submitting}
              style={{
                width: "100%",
                height: "48px",
                marginTop: "8px",
                background: "var(--error)",
                color: "white",
                border: "none",
                borderRadius: "var(--radius-md)",
                fontSize: "15px",
                fontWeight: 600,
                cursor: submitting ? "not-allowed" : "pointer",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                transition: "background var(--duration-fast), transform var(--duration-fast)",
                opacity: submitting ? 0.8 : 1,
              }}
              onMouseEnter={(e) => { if (!submitting) e.currentTarget.style.background = "#dc2626"; }}
              onMouseLeave={(e) => { if (!submitting) e.currentTarget.style.background = "var(--error)"; }}
              onMouseDown={(e) => { if (!submitting) e.currentTarget.style.transform = "scale(0.98)"; }}
              onMouseUp={(e) => { if (!submitting) e.currentTarget.style.transform = "none"; }}
            >
              {submitting ? <div className="spinner" /> : "Submit Securely"}
            </button>
          </form>
        </div>
      </div>
    </AppShell>
  );
}
