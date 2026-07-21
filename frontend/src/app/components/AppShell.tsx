"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import SessionSidebar from "./SessionSidebar";
import { clearAuth, getProfile, hasPortalAccess } from '@/lib/auth';
import { SessionMessage } from "../../lib/sessions";

interface AppShellProps {
  children: React.ReactNode;
  showSessionSidebar?: boolean;
  userId?: string;
  tenantId?: string;
  activeSessionId?: string;
  onSessionSelect?: (sessionId: string, messages: SessionMessage[]) => void;
  onNewChat?: (newSessionId: string) => void;
}

// Simple SVG Icons
const Icons = {
  Chat: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path></svg>,
  Tickets: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>,
  HR: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>,
  IT: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg>,
  Manager: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>,
  Admin: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path></svg>,
  Grievance: () => <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>,
};

export default function AppShell({
  children,
  showSessionSidebar = false,
  userId,
  tenantId,
  activeSessionId,
  onSessionSelect,
  onNewChat,
}: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const profile = getProfile();
  const displayName = profile?.full_name || profile?.username || 'User';
  const initial = displayName.charAt(0).toUpperCase();

  const handleLogout = () => {
    clearAuth();
    router.push('/login');
  };

  const getLinkStyle = (href: string) => {
    const isActive = pathname === href || (href !== "/" && pathname.startsWith(href));
    return {
      display: "flex",
      alignItems: "center",
      gap: "12px",
      padding: "10px 16px",
      borderRadius: isActive ? "0 var(--radius-sm) var(--radius-sm) 0" : "var(--radius-md)",
      textDecoration: "none",
      fontSize: "14px",
      fontWeight: isActive ? 600 : 500,
      color: isActive ? "var(--text-primary)" : "var(--text-secondary)",
      background: isActive ? "rgba(37, 99, 235, 0.06)" : "transparent",
      borderLeft: isActive ? "3px solid var(--primary-500)" : "3px solid transparent",
      transition: "background var(--duration-base) var(--ease-smooth), color var(--duration-base)",
    };
  };

  const linkEventHandlers = (href: string) => {
    const isActive = pathname === href || (href !== "/" && pathname.startsWith(href));
    return {
      onMouseEnter: (e: React.MouseEvent<HTMLAnchorElement>) => {
        if (!isActive) e.currentTarget.style.background = "var(--bg-subtle)";
      },
      onMouseLeave: (e: React.MouseEvent<HTMLAnchorElement>) => {
        if (!isActive) e.currentTarget.style.background = "transparent";
      }
    };
  };

  return (
    <div style={{ display: "flex", height: "100vh", width: "100vw", overflow: "hidden" }}>
      {/* Sidebar */}
      <div
        style={{
          width: "280px",
          background: "var(--bg-surface)",
          borderRight: "1px solid var(--border-subtle)",
          display: "flex",
          flexDirection: "column",
          overflowY: "auto",
        }}
      >
        {/* 1. Logo mark */}
        <div style={{ padding: "24px 20px 20px 20px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "20px" }}>
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="url(#logo-grad)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <defs>
                <linearGradient id="logo-grad" x1="0%" y1="0%" x2="100%" y2="100%">
                  <stop offset="0%" stopColor="#2563eb" />
                  <stop offset="100%" stopColor="#1d4ed8" />
                </linearGradient>
              </defs>
              <polygon points="12 2 2 7 12 12 22 7 12 2"></polygon>
              <polyline points="2 17 12 22 22 17"></polyline>
              <polyline points="2 12 12 17 22 12"></polyline>
            </svg>
            <span
              style={{
                fontFamily: "var(--font-heading)",
                fontWeight: 800,
                fontSize: "16px",
                letterSpacing: "0.5px",
                background: "var(--primary-gradient)",
                WebkitBackgroundClip: "text",
                WebkitTextFillColor: "transparent",
              }}
            >
              ON-PREM AGENTIC
            </span>
          </div>
          <div style={{ height: "1px", background: "var(--border-subtle)", width: "100%" }} />
        </div>

        {/* 2. Navigation links */}
        <ul style={{ display: "flex", flexDirection: "column", padding: "0 12px", gap: "4px", listStyle: "none", margin: 0 }}>
          <li>
            <Link href="/" style={getLinkStyle("/")} {...linkEventHandlers("/")}>
              <Icons.Chat />
              <span>Chat Workspace</span>
            </Link>
          </li>

          {hasPortalAccess('hr_portal') && (
            <li>
              <Link href="/portals/hr" style={getLinkStyle("/portals/hr")} {...linkEventHandlers("/portals/hr")}>
                <Icons.HR />
                <span>HR Portal</span>
              </Link>
            </li>
          )}

          {hasPortalAccess('manager_portal') && (
            <li>
              <Link href="/portals/manager" style={getLinkStyle("/portals/manager")} {...linkEventHandlers("/portals/manager")}>
                <Icons.Manager />
                <span>Manager Portal</span>
              </Link>
            </li>
          )}

          {hasPortalAccess('it_portal') && (
            <li>
              <Link href="/portals/it" style={getLinkStyle("/portals/it")} {...linkEventHandlers("/portals/it")}>
                <Icons.IT />
                <span>IT Portal</span>
              </Link>
            </li>
          )}

          {hasPortalAccess('admin_portal') && (
            <li>
              <Link href="/admin" style={getLinkStyle("/admin")} {...linkEventHandlers("/admin")}>
                <Icons.Admin />
                <span>Admin Portal</span>
              </Link>
            </li>
          )}

          <li>
            <Link href="/my-tickets" style={getLinkStyle("/my-tickets")} {...linkEventHandlers("/my-tickets")}>
              <Icons.Tickets />
              <span>My Tickets</span>
            </Link>
          </li>
          
          <li>
            <Link href="/sensitive-grievance" style={getLinkStyle("/sensitive-grievance")} {...linkEventHandlers("/sensitive-grievance")}>
              <Icons.Grievance />
              <span>Confidential</span>
            </Link>
          </li>
        </ul>

        {/* 3. Session Sidebar (if Chat) */}
        {showSessionSidebar && userId && tenantId && onSessionSelect && onNewChat && (
          <div style={{ padding: "0 12px", marginTop: "16px" }}>
            <SessionSidebar
              userId={userId}
              tenantId={tenantId}
              activeSessionId={activeSessionId || ""}
              onSessionSelect={onSessionSelect}
              onNewChat={onNewChat}
            />
          </div>
        )}

        {/* 4. Spacer */}
        <div style={{ flex: 1 }} />

        {/* 5. Bottom section */}
        <div style={{ padding: "20px" }}>
          {/* User profile card */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "12px",
              padding: "12px",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border-subtle)",
              marginBottom: "12px",
              background: "rgba(15, 23, 42, 0.02)",
            }}
          >
            <div
              style={{
                width: "36px",
                height: "36px",
                borderRadius: "50%",
                background: "var(--primary-gradient)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 600,
                fontSize: "14px",
                color: "white",
              }}
            >
              {initial}
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span style={{ fontSize: "14px", fontWeight: 600, color: "var(--text-primary)" }}>{displayName}</span>
              <span style={{ fontSize: "12px", color: "var(--text-muted)", textTransform: "capitalize" }}>{profile?.role || "Employee Access"}</span>
            </div>
          </div>

          <button
            onClick={handleLogout}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              background: "none",
              border: "none",
              color: "var(--text-muted)",
              cursor: "pointer",
              fontSize: "14px",
              fontWeight: 500,
              padding: "8px 12px",
              width: "100%",
              transition: "color var(--duration-base)",
            }}
            onMouseEnter={(e) => (e.currentTarget.style.color = "var(--error)")}
            onMouseLeave={(e) => (e.currentTarget.style.color = "var(--text-muted)")}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path><polyline points="16 17 21 12 16 7"></polyline><line x1="21" y1="12" x2="9" y2="12"></line></svg>
            Sign Out
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: "6px", marginTop: "16px", paddingLeft: "12px" }}>
            <div style={{ width: "6px", height: "6px", borderRadius: "50%", background: "var(--success)", boxShadow: "0 0 8px var(--success)" }} />
            <span style={{ fontSize: "10px", color: "var(--text-muted)", textTransform: "uppercase", fontWeight: 600, letterSpacing: "0.5px" }}>System Online</span>
          </div>
        </div>
      </div>

      {/* Main content area */}
      <main style={{ flex: 1, display: "flex", flexDirection: "column", height: "100vh", position: "relative", overflow: "hidden" }}>
        {children}
      </main>
    </div>
  );
}
