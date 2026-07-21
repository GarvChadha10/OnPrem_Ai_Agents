"use client";

import { useState, useRef } from "react";
import AppShell from "../components/AppShell";

export default function AdminPage() {
  const [file, setFile] = useState<File | null>(null);
  const [tenantId, setTenantId] = useState("enterprise_corp");
  const [status, setStatus] = useState<{ type: "idle" | "loading" | "success" | "error"; message: string }>({
    type: "idle",
    message: "",
  });
  
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setStatus({ type: "error", message: "Please select a file first." });
      return;
    }

    setStatus({ type: "loading", message: "Ingesting document into vector DB..." });

    const formData = new FormData();
    formData.append("file", file);
    formData.append("tenant_id", tenantId);
    formData.append("metadata", JSON.stringify({ uploaded_by: "admin_portal" }));

    const apiUrl = process.env.NEXT_PUBLIC_API_URL || `${window.location.origin}/api`;

    try {
      const resp = await fetch(`${apiUrl}/knowledge/ingest/file`, {
        method: "POST",
        body: formData,
      });

      if (resp.ok) {
        const data = await resp.json();
        setStatus({
          type: "success",
          message: `Successfully ingested "${file.name}"! Generated ${data.chunks_ingested} chunks in Qdrant.`,
        });
        setFile(null);
        if (fileInputRef.current) fileInputRef.current.value = "";
      } else {
        const errData = await resp.json();
        setStatus({ type: "error", message: errData.detail || "Failed to ingest file." });
      }
    } catch (e) {
      setStatus({ type: "error", message: "Connection to Knowledge Service failed." });
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  return (
    <AppShell>
      <div style={{ padding: "40px 48px", maxWidth: "900px", margin: "0 auto", width: "100%", overflowY: "auto" }}>
        
        {/* Page Header */}
        <div style={{ marginBottom: "40px", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "24px" }}>
          <h1 style={{ fontSize: "24px", fontFamily: "var(--font-heading)", fontWeight: 700, color: "var(--text-primary)", marginBottom: "4px" }}>
            Knowledge Base Administration
          </h1>
          <p style={{ fontSize: "14px", color: "var(--text-muted)" }}>
            Upload manuals, SOPs, and policies to enrich RAG retrieval.
          </p>
        </div>

        <div style={{ display: "flex", justifyContent: "center" }}>
          <div style={{ 
            width: "100%", 
            maxWidth: "560px", 
            background: "var(--bg-elevated)", 
            border: "1px solid var(--border-default)", 
            borderRadius: "var(--radius-lg)", 
            padding: "32px" 
          }}>
            <h3 style={{ fontSize: "18px", fontWeight: 600, color: "var(--text-primary)", marginBottom: "24px" }}>
              Ingest New Knowledge Document
            </h3>
            
            <form onSubmit={handleUpload} style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
              
              {/* Tenant Context */}
              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>Tenant Context</label>
                <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
                  <select 
                    value={tenantId} 
                    onChange={(e) => setTenantId(e.target.value)}
                    className="input"
                    style={{ appearance: "none" }}
                  >
                    <option value="enterprise_corp">Enterprise Corp (Default Tenant)</option>
                    <option value="guest_tenant">Guest Tenant</option>
                  </select>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--text-muted)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ position: "absolute", right: "14px", pointerEvents: "none" }}>
                    <polyline points="6 9 12 15 18 9"></polyline>
                  </svg>
                </div>
              </div>

              {/* Drag and Drop File Upload */}
              <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                <label style={{ fontSize: "14px", fontWeight: 500, color: "var(--text-secondary)" }}>Document</label>
                <div 
                  onDrop={handleDrop}
                  onDragOver={handleDragOver}
                  onClick={() => fileInputRef.current?.click()}
                  style={{
                    border: `2px dashed ${file ? 'var(--primary-500)' : 'var(--border-default)'}`,
                    borderRadius: "var(--radius-lg)",
                    padding: "40px",
                    textAlign: "center",
                    cursor: "pointer",
                    background: file ? 'var(--primary-glow)' : 'transparent',
                    transition: "background var(--duration-base), border-color var(--duration-base)",
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    gap: "12px"
                  }}
                >
                  <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke={file ? "var(--primary-400)" : "var(--text-muted)"} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                    <polyline points="17 8 12 3 7 8"></polyline>
                    <line x1="12" y1="3" x2="12" y2="15"></line>
                  </svg>
                  
                  {file ? (
                    <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                      <span style={{ fontSize: "15px", color: "var(--text-primary)", fontWeight: 500 }}>{file.name}</span>
                      <span style={{ fontSize: "13px", color: "var(--text-muted)" }}>{formatFileSize(file.size)}</span>
                    </div>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                      <span style={{ fontSize: "15px", color: "var(--text-secondary)" }}>Drop a PDF, CSV, or TXT here</span>
                      <span style={{ fontSize: "13px", color: "var(--primary-400)" }}>or click to browse</span>
                    </div>
                  )}
                  
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.csv,.txt"
                    onChange={handleFileChange}
                    style={{ display: "none" }}
                  />
                </div>
              </div>

              {/* Status Banner */}
              {status.message && (
                <div style={{
                  background: status.type === 'error' ? 'var(--error-bg)' : status.type === 'success' ? 'var(--success-bg)' : 'var(--primary-glow)',
                  border: `1px solid ${status.type === 'error' ? 'var(--error-border)' : status.type === 'success' ? 'var(--success-border)' : 'var(--primary-500)'}`,
                  color: status.type === 'error' ? 'var(--error)' : status.type === 'success' ? 'var(--success)' : 'var(--text-primary)',
                  padding: "12px 16px",
                  borderRadius: "var(--radius-md)",
                  fontSize: "14px",
                  display: "flex",
                  alignItems: "center",
                  gap: "8px"
                }}>
                  {status.type === 'loading' && <div className="spinner" style={{ width: '14px', height: '14px', borderWidth: '2px' }} />}
                  {status.message}
                </div>
              )}

              <button
                type="submit"
                disabled={status.type === 'loading' || !file}
                style={{
                  background: "var(--primary-gradient)",
                  color: "white",
                  border: "none",
                  padding: "14px 28px",
                  borderRadius: "var(--radius-md)",
                  fontWeight: 600,
                  fontSize: "15px",
                  cursor: (status.type === 'loading' || !file) ? "not-allowed" : "pointer",
                  opacity: (status.type === 'loading' || !file) ? 0.7 : 1,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  transition: "transform var(--duration-fast)",
                }}
                onMouseEnter={(e) => { if (status.type !== 'loading' && file) e.currentTarget.style.transform = "translateY(-1px)" }}
                onMouseLeave={(e) => { if (status.type !== 'loading' && file) e.currentTarget.style.transform = "none" }}
              >
                {status.type === 'loading' ? "Ingesting..." : "Ingest Document"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
