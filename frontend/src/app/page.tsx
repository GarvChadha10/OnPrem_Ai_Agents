'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { getProfile, clearAuth, isAuthenticated, getAuthHeaders } from '@/lib/auth';
import { sessionApi, SessionMessage } from '@/lib/sessions';
import AppShell from './components/AppShell';
import ReactMarkdown from 'react-markdown';
import remarkBreaks from 'remark-breaks';

interface Message {
  id: string;
  sender: 'user' | 'assistant' | 'system';
  text: string;
  timestamp: Date;
  agent?: 'hr' | 'it' | 'kb';
  pdf_url?: string;
  type?: 'pdf_download' | 'text';
}

const isToolCallMessage = (text: string) => {
  if (!text) return false;
  try {
    const parsed = JSON.parse(text);
    return parsed && typeof parsed === 'object' && ('tool_call' in parsed || 'tool_calls' in parsed || 'function_call' in parsed);
  } catch {
    if (text.includes('"tool_call"')) {
      try {
        const cleaned = text.replace(/```json/g, '').replace(/```/g, '').trim();
        const parsed = JSON.parse(cleaned);
        return parsed && typeof parsed === 'object' && ('tool_call' in parsed || 'tool_calls' in parsed);
      } catch {
        return false;
      }
    }
    return false;
  }
};

const renderToolExecutionMessage = (text: string) => {
  const lines = text.split('\n');
  const firstLine = lines.shift() || "";
  const match = firstLine.match(/TOOL EXECUTION RESULT \(from '(.*?)'\):/);
  const rawToolName = match ? match[1] : 'tool';
  
  const toolMap: Record<string, string> = {
    'payroll_check': 'Payroll Check',
    'ticket_tool': 'Ticket System',
    'policy_search': 'Policy Search',
    'leave_manage': 'Leave Management',
    'benefits_check': 'Benefits',
    'profile_read': 'Employee Profile',
    'complaint_tool': 'Grievance System'
  };
  
  const toolLabel = toolMap[rawToolName] || rawToolName.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');

  let headerLine = "";
  while (lines.length > 0 && !headerLine.trim()) {
    headerLine = lines.shift() || "";
  }
  
  let icon = "";
  let title = headerLine;
  let subtitle = "";
  
  const pipeParts = headerLine.split('|').map(s => s.trim());
  if (pipeParts.length > 1) {
    subtitle = pipeParts.pop() || "";
    title = pipeParts.join(' | ');
  }
  
  const spaceIndex = title.indexOf(' ');
  if (spaceIndex !== -1 && !/^\w+$/.test(title.substring(0, spaceIndex))) {
    icon = title.substring(0, spaceIndex);
    title = title.substring(spaceIndex + 1);
  }

  const blocks: React.ReactNode[] = [];
  let currentGrid: {label: string, value: string}[] = [];
  let gridKey = 0;
  
  const pushGrid = () => {
    if (currentGrid.length > 0) {
      gridKey++;
      blocks.push(
        <div key={`grid-${gridKey}`} className="structured-data-grid" style={{ display: "grid", gridTemplateColumns: "max-content 1fr", rowGap: "6px", columnGap: "24px", alignItems: "baseline" }}>
          {currentGrid.map((row, idx) => {
             const isTotal = row.label.toLowerCase().includes('net salary') || row.label.toLowerCase() === 'total' || row.label.toLowerCase() === 'net';
             if (isTotal) {
                return (
                  <div key={idx} style={{ gridColumn: "1 / -1", background: "var(--bg-subtle)", borderRadius: "var(--radius-md)", padding: "12px 16px", margin: "8px 0", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <span style={{ fontSize: "14px", fontWeight: 600, color: "var(--text-primary)" }}>{row.label}</span>
                    <span style={{ fontSize: "18px", fontWeight: 700, color: "var(--primary-600)", fontFamily: "var(--font-mono)" }}>{row.value}</span>
                  </div>
                );
             }
             return (
               <React.Fragment key={idx}>
                 <div style={{ fontSize: "13px", color: "var(--text-secondary)", fontWeight: 500 }}>{row.label}</div>
                 <div style={{ fontSize: "14px", color: "var(--text-primary)", fontWeight: 600, fontFamily: "var(--font-mono)", justifySelf: "end", textAlign: "right" }}>{row.value}</div>
               </React.Fragment>
             );
          })}
        </div>
      );
      currentGrid = [];
    }
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed) {
      return;
    }
    
    if (trimmed.includes('|')) {
      const parts = trimmed.split('|');
      let allKVs = true;
      const tempRows: {label: string, value: string}[] = [];
      parts.forEach(p => {
         const pTrim = p.trim();
         const kvMatch = pTrim.match(/^([^:]+):\s+(.+)$/);
         if (kvMatch) {
            tempRows.push({
               label: kvMatch[1].trim(),
               value: kvMatch[2].trim()
            });
         } else {
            allKVs = false;
         }
      });
      
      if (allKVs) {
         currentGrid.push(...tempRows);
         return;
      }
    }
    
    const kvMatch = trimmed.match(/^([^:]+):\s+(.+)$/);
    if (kvMatch) {
       currentGrid.push({
          label: kvMatch[1].trim(),
          value: kvMatch[2].trim()
       });
    } else {
      pushGrid();
      let headerText = trimmed;
      if (headerText.endsWith(':')) headerText = headerText.slice(0, -1);
      
      gridKey++;
      blocks.push(
        <div key={`header-${gridKey}`} style={{ fontSize: "11px", fontWeight: 700, letterSpacing: "0.05em", textTransform: "uppercase", color: "var(--text-muted)", margin: "14px 0 8px 0" }}>
          {headerText}
        </div>
      );
    }
  });
  pushGrid();

  return (
    <div style={{ width: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", paddingBottom: "12px", marginBottom: "14px", borderBottom: "1px solid var(--border-subtle)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          {icon && <span style={{ fontSize: "20px" }}>{icon}</span>}
          <span style={{ fontSize: "16px", fontWeight: 700, color: "var(--text-primary)" }}>{title}</span>
          {subtitle && (
            <>
              <span style={{ color: "var(--text-muted)" }}>·</span>
              <span style={{ fontSize: "13px", fontWeight: 400, color: "var(--text-secondary)" }}>{subtitle}</span>
            </>
          )}
        </div>
        <div style={{ display: "inline-flex", alignItems: "center", gap: "4px", fontSize: "11px", fontWeight: 600, letterSpacing: "0.03em", textTransform: "uppercase", color: "var(--primary-600)", background: "rgba(37, 99, 235, 0.08)", border: "1px solid rgba(37, 99, 235, 0.15)", borderRadius: "var(--radius-full)", padding: "3px 10px", flexShrink: 0 }}>
          Via {toolLabel}
        </div>
      </div>
      {blocks}
    </div>
  );
};

export default function ChatPage() {
  const router = useRouter();
  const profile = getProfile();
  
  const userId = profile?.user_id || 'guest';
  const clientId = profile?.user_id ? `web_${profile.user_id}` : `web_${Math.random().toString(36).substring(2, 9)}`;
  const tenantId = 'enterprise_corp'; 

  const [sessionId, setSessionId] = useState<string>('');
  
  const welcomeMessage: Message = {
    id: 'welcome',
    sender: 'assistant',
    text: 'Hello! I am your Enterprise AI Assistant. How can I help you today with HR policies, IT support tickets, or general information?',
    timestamp: new Date(),
    type: 'text',
  };

  const [messages, setMessages] = useState<Message[]>([welcomeMessage]);
  const [inputValue, setInputValue] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<'connecting' | 'connected' | 'disconnected'>('connecting');
  const [pdfMode, setPdfMode] = useState<boolean>(false);
  
  const wsRef = useRef<WebSocket | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const currentSessionRef = useRef<string>('');
  const isNewSessionRef = useRef<boolean>(false);

  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (mounted && !isAuthenticated()) {
      router.push('/login');
    }
  }, [router, mounted]);

  // 1. Resolve session ID once
  useEffect(() => {
    if (!mounted || !isAuthenticated()) return;
    
    if (!sessionId) {
      let currentSessionId = localStorage.getItem("last_session_id");
      if (!currentSessionId) {
        currentSessionId = sessionApi.generateLocalId();
        localStorage.setItem("last_session_id", currentSessionId);
        isNewSessionRef.current = true;
      }
      setSessionId(currentSessionId);
    }
  }, [mounted, sessionId]);

  // 2. Load history and connect WS when sessionId changes
  useEffect(() => {
    if (!mounted || !isAuthenticated() || !sessionId) return;
    
    if (currentSessionRef.current === sessionId) return;
    currentSessionRef.current = sessionId;
    
    const fetchSessionId = sessionId; // Capture for closure

    if (isNewSessionRef.current) {
      console.log(`[STATE LOG] Session ${fetchSessionId} is new. Skipping getMessages fetch.`);
      isNewSessionRef.current = false;
    } else {
      sessionApi.getMessages(sessionId, userId).then((history) => {
        // Guard against stale fetch
        if (currentSessionRef.current !== fetchSessionId) return;

        if (history.length > 0) {
          console.log(`[STATE OVERWRITE] Effect fetch resolved for session ${fetchSessionId}. Fetched ${history.length} messages. Overwriting state!`);
          const filtered = history.filter(m => !isToolCallMessage(m.content));
          setMessages(filtered.map(m => ({
            id: crypto.randomUUID(),
            sender: (m.role === 'user' || m.sender === 'user' || m.role === 'human') ? 'user' : 'assistant',
            text: m.content || m.text || '',
            timestamp: (m.timestamp && !isNaN(new Date(m.timestamp).getTime())) ? new Date(m.timestamp) : new Date(),
            type: 'text' as const,
          })));
        } else {
          console.log(`[STATE LOG] Effect fetch resolved for session ${fetchSessionId}. Fetched 0 messages. Doing nothing.`);
        }
      }).catch(e => console.error("Could not fetch initial messages", e));
    }
    
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = process.env.NEXT_PUBLIC_WS_URL || `${protocol}//${window.location.host}/ws`;
    
    const socket = new WebSocket(`${wsUrl}/${clientId}?session_id=${sessionId}`);
    wsRef.current = socket;

    socket.onopen = () => {
      setConnectionStatus('connected');
    };

    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.status === 'typing') {
        setIsTyping(true);
      } else if (data.status === 'message') {
        setIsTyping(false);
        const autoAgent = data.agent ? data.agent.split('_')[0] : detectAgentFromContent(data.response);
        setMessages((prev) => {
          const newMsgs = [
            ...prev,
            {
              id: Math.random().toString(),
              sender: 'assistant' as const,
              type: 'text' as const,
              text: data.response,
              timestamp: new Date(),
              agent: autoAgent,
            }
          ];
          if (data.pdf_url) {
            newMsgs.push({
              id: Math.random().toString(),
              sender: 'assistant' as const,
              type: 'pdf_download' as const,
              text: '',
              pdf_url: data.pdf_url,
              timestamp: new Date(),
            });
          }
          return newMsgs;
        });
      } else if (data.status === 'error') {
        setIsTyping(false);
        if (data.final_response || (data.response && data.response !== 'An error occurred.')) {
            const autoAgent = data.agent ? data.agent.split('_')[0] : detectAgentFromContent(data.final_response || data.response);
            setMessages((prev) => [
              ...prev,
              {
                id: Math.random().toString(),
                sender: 'assistant',
                text: data.final_response || data.response,
                timestamp: new Date(),
                agent: autoAgent,
                type: 'text' as const,
              },
            ]);
        } else {
            setMessages((prev) => [
              ...prev,
              {
                id: Math.random().toString(),
                sender: 'system',
                text: 'Sorry, the orchestrator encountered an error.',
                timestamp: new Date(),
                type: 'text' as const,
              },
            ]);
        }
      }
    };

    socket.onclose = () => {
      setConnectionStatus('disconnected');
    };

    return () => {
      socket.close();
      if (wsRef.current === socket) {
        wsRef.current = null;
      }
    };
  }, [clientId, mounted, sessionId, userId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  const detectAgentFromContent = (text: string): 'hr' | 'it' | 'kb' | undefined => {
    const lower = text.toLowerCase();
    if (lower.includes('leave') || lower.includes('hr') || lower.includes('policy')) return 'hr';
    if (lower.includes('ticket') || lower.includes('it support') || lower.includes('system admin')) return 'it';
    return 'kb';
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
    }
  };

  const sendMessage = () => {
    if (!inputValue.trim() || !wsRef.current || connectionStatus !== 'connected') return;

    const userText = inputValue;
    setInputValue('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
    
    console.log(`[STATE APPEND] sendMessage appending user message to state. (inputValue: ${userText})`);
    setMessages((prev) => [
      ...prev,
      {
        id: Math.random().toString(),
        sender: 'user',
        text: userText,
        timestamp: new Date(),
        type: 'text' as const,
      },
    ]);

    wsRef.current.send(JSON.stringify({ message: userText, pdf_mode: pdfMode }));
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const handleNewChat = (newSessionId: string) => {
    console.log(`[STATE OVERWRITE] handleNewChat replacing messages for new session ${newSessionId}.`);
    isNewSessionRef.current = true;
    setSessionId(newSessionId);
    setMessages([welcomeMessage]);
    localStorage.setItem("last_session_id", newSessionId);
  };

  const handleSessionSelect = (newSessionId: string, history: SessionMessage[]) => {
    setSessionId(newSessionId);
    if (history.length === 0) {
      console.log(`[STATE OVERWRITE] handleSessionSelect replacing with welcome message for session ${newSessionId}.`);
      setMessages([welcomeMessage]);
    } else {
      console.log(`[STATE OVERWRITE] handleSessionSelect replacing with ${history.length} fetched messages for session ${newSessionId}.`);
      const filtered = history.filter(m => !isToolCallMessage(m.content));
      setMessages(filtered.map(m => ({
        id: crypto.randomUUID(),
        sender: (m.role === 'user' || m.sender === 'user' || m.role === 'human') ? 'user' : 'assistant',
        text: m.content || m.text || '',
        timestamp: (m.timestamp && !isNaN(new Date(m.timestamp).getTime())) ? new Date(m.timestamp) : new Date(),
        type: 'text' as const,
      })));
    }
    localStorage.setItem("last_session_id", newSessionId);
  };

  if (!mounted || !isAuthenticated() || !profile) {
    return <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center" }}>Loading...</div>;
  }

  return (
    <AppShell
      showSessionSidebar={true}
      userId={userId}
      tenantId={tenantId}
      activeSessionId={sessionId}
      onSessionSelect={handleSessionSelect}
      onNewChat={handleNewChat}
    >
      {/* Zone 1 — Chat header */}
      <header
        style={{
          flexShrink: 0,
          height: "60px",
          padding: "0 24px",
          borderBottom: "1px solid var(--border-subtle)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          background: "var(--bg-surface)",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span style={{ fontSize: "16px", fontWeight: 600 }}>Active Agent Stream</span>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: "var(--text-muted)", cursor: "pointer" }}>
              <path d="M12 20h9"></path>
              <path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"></path>
            </svg>
          </div>
          <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>Single-Tenant · Enterprise Corp</span>
        </div>
        
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "8px",
            background: connectionStatus === 'connected' ? 'var(--success-bg)' : connectionStatus === 'disconnected' ? 'var(--error-bg)' : 'var(--warning-bg)',
            padding: "4px 12px",
            borderRadius: "var(--radius-full)",
            border: `1px solid ${connectionStatus === 'connected' ? 'var(--success-border)' : connectionStatus === 'disconnected' ? 'var(--error-border)' : 'var(--warning-border)'}`,
          }}
        >
          <div
            style={{
              width: "6px",
              height: "6px",
              borderRadius: "50%",
              background: connectionStatus === 'connected' ? 'var(--success)' : connectionStatus === 'disconnected' ? 'var(--error)' : 'var(--warning)',
              boxShadow: `0 0 8px ${connectionStatus === 'connected' ? 'var(--success)' : connectionStatus === 'disconnected' ? 'var(--error)' : 'var(--warning)'}`,
              animation: connectionStatus === 'connecting' ? 'pulse 1s infinite' : 'none',
            }}
          />
          <span
            style={{
              fontSize: "12px",
              fontWeight: 500,
              color: connectionStatus === 'connected' ? 'var(--success)' : connectionStatus === 'disconnected' ? 'var(--error)' : 'var(--warning)',
            }}
          >
            {connectionStatus === 'connected' ? 'Connected' : connectionStatus === 'disconnected' ? 'Disconnected' : 'Connecting'}
          </span>
        </div>
      </header>

      {/* Zone 2 — Message stream */}
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "16px 20px",
          display: "flex",
          flexDirection: "column",
          gap: "12px",
        }}
      >
        {messages.filter(msg => !isToolCallMessage(msg.text)).map((msg) => (
          <div key={msg.id} style={{ display: "flex", justifyContent: msg.sender === 'user' ? 'flex-end' : 'flex-start', width: "100%" }}>
            {msg.sender === 'system' ? (
              <div style={{ textAlign: "center", fontSize: "13px", color: "var(--text-muted)", fontStyle: "italic" }}>
                {msg.text}
              </div>
            ) : (
              <div style={{ display: "flex", alignItems: "flex-start", gap: "12px", maxWidth: msg.sender === 'user' ? '72%' : '100%', width: msg.sender === 'user' ? 'auto' : '100%' }}>
                {msg.sender === 'assistant' && (
                  <div
                    style={{
                      width: "32px",
                      height: "32px",
                      borderRadius: "50%",
                      background: "var(--bg-elevated)",
                      border: "1px solid var(--border-default)",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      flexShrink: 0,
                      marginTop: "4px",
                    }}
                  >
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: "var(--primary-500)" }}>
                      <rect x="3" y="11" width="18" height="10" rx="2"></rect>
                      <circle cx="12" cy="5" r="2"></circle>
                      <path d="M12 7v4"></path>
                      <line x1="8" y1="16" x2="8" y2="16"></line>
                      <line x1="16" y1="16" x2="16" y2="16"></line>
                    </svg>
                  </div>
                )}
                
                <div
                  className="message-enter"
                  style={{
                    background: msg.sender === 'user' ? 'var(--primary-gradient)' : 'var(--bg-elevated)',
                    border: msg.sender === 'user' ? 'none' : '1px solid var(--border-default)',
                    boxShadow: msg.sender === 'user' ? 'none' : 'var(--shadow-sm)',
                    borderRadius: msg.sender === 'user' ? 'var(--radius-xl)' : 'var(--radius-lg)',
                    borderBottomRightRadius: msg.sender === 'user' ? 'var(--radius-sm)' : 'var(--radius-lg)',
                    borderBottomLeftRadius: msg.sender === 'assistant' ? 'var(--radius-sm)' : 'var(--radius-lg)',
                    padding: msg.sender === 'user' ? '8px 14px' : '12px 16px',
                    color: msg.sender === 'user' ? 'white' : 'var(--text-primary)',
                    fontSize: "15px",
                    lineHeight: msg.sender === 'user' ? 1.6 : 1.7,
                    width: msg.sender === 'assistant' ? '100%' : 'auto',
                  }}
                >
                  {msg.sender === 'assistant' && msg.agent && (
                    <div style={{ marginBottom: "8px" }}>
                      <span
                        style={{
                          background: msg.agent === 'hr' ? 'rgba(37, 99, 235, 0.10)' : msg.agent === 'it' ? 'rgba(13, 148, 136, 0.10)' : 'rgba(217, 119, 6, 0.08)',
                          color: msg.agent === 'hr' ? '#1d4ed8' : msg.agent === 'it' ? '#0d9488' : '#d97706',
                          border: `1px solid ${msg.agent === 'hr' ? 'rgba(37, 99, 235, 0.15)' : msg.agent === 'it' ? 'rgba(13, 148, 136, 0.14)' : 'rgba(217, 119, 6, 0.14)'}`,
                          padding: "2px 8px",
                          borderRadius: "var(--radius-full)",
                          fontSize: "10px",
                          textTransform: "uppercase",
                          fontWeight: 600,
                        }}
                      >
                        {msg.agent} agent
                      </span>
                    </div>
                  )}

                  {msg.type === 'pdf_download' && msg.pdf_url ? (
                    <div style={{
                      background: "var(--bg-elevated)",
                      border: "1px solid var(--border-default)",
                      borderRadius: "var(--radius-lg)",
                      padding: "16px",
                      display: "flex",
                      alignItems: "center",
                      gap: "12px",
                      marginTop: "4px"
                    }}>
                      <div style={{
                        background: "rgba(37, 99, 235, 0.08)",
                        padding: "10px",
                        borderRadius: "8px",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center"
                      }}>
                        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--primary-500)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                          <polyline points="14 2 14 8 20 8"></polyline>
                          <line x1="16" y1="13" x2="8" y2="13"></line>
                          <line x1="16" y1="17" x2="8" y2="17"></line>
                          <polyline points="10 9 9 9 8 9"></polyline>
                        </svg>
                      </div>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 500, fontSize: "14px", color: "var(--text-primary)" }}>Document Generated</div>
                        <div style={{ fontSize: "12px", color: "var(--text-muted)" }}>PDF Report</div>
                      </div>
                      <button
                        onClick={async () => {
                          try {
                            const fileId = msg.pdf_url!.split('/').pop();
                            const authHeaders = getAuthHeaders();
                            if (!authHeaders.Authorization) {
                              clearAuth();
                              router.push('/login');
                              return;
                            }
                            const tokenStr = authHeaders.Authorization.split(' ')[1];
                            const baseUrl = process.env.NEXT_PUBLIC_API_URL ? process.env.NEXT_PUBLIC_API_URL.replace('/api', '') : '';
                            const downloadUrl = `${baseUrl}/api/files/pdf/${fileId}?token=${tokenStr}`;
                            
                            // Use a native browser download link instead of JS fetch + blob
                            // This prevents Chrome from breaking when clicking the file in the download tray
                            const a = document.createElement('a');
                            a.href = downloadUrl;
                            a.download = `document_${fileId?.slice(0,8)}.pdf`;
                            document.body.appendChild(a);
                            a.click();
                            document.body.removeChild(a);
                          } catch (e) {
                            alert('Failed to trigger PDF download. Please try again.');
                          }
                        }}
                        style={{
                          background: "var(--primary-gradient)",
                          color: "white",
                          padding: "8px 16px",
                          borderRadius: "var(--radius-md)",
                          fontSize: "13px",
                          fontWeight: 500,
                          textDecoration: "none",
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "6px",
                          border: "none",
                          cursor: "pointer",
                          transition: "transform 0.2s, filter 0.2s"
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.filter = "brightness(1.1)"}
                        onMouseLeave={(e) => e.currentTarget.style.filter = "none"}
                      >
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                          <polyline points="7 10 12 15 17 10"></polyline>
                          <line x1="12" y1="15" x2="12" y2="3"></line>
                        </svg>
                        Download PDF
                      </button>
                    </div>
                  ) : msg.sender === 'assistant' && msg.text.startsWith("TOOL EXECUTION RESULT") ? (
                    renderToolExecutionMessage(msg.text)
                  ) : msg.sender === 'assistant' ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
                      <ReactMarkdown
                        remarkPlugins={[remarkBreaks]}
                        components={{
                          p: ({children}) => (
                            <p style={{ 
                              margin: '0 0 4px 0', 
                              lineHeight: '1.6',
                              color: 'var(--text-primary)'
                            }}>
                              {children}
                            </p>
                          ),
                          br: () => <br style={{ display: 'block', marginBottom: '4px' }} />,
                          strong: ({children}) => <strong style={{color: 'var(--text-primary)', fontWeight: 600}}>{children}</strong>,
                          code: ({children}) => {
                            const childText = String(children);
                            if (childText.startsWith('badge:')) {
                              return (
                                <span style={{
                                  display: 'inline-block',
                                  fontSize: '11px',
                                  fontWeight: 600,
                                  letterSpacing: '0.03em',
                                  textTransform: 'uppercase',
                                  color: 'var(--text-muted)',
                                  background: 'var(--bg-subtle)',
                                  border: '1px solid var(--border-subtle)',
                                  borderRadius: 'var(--radius-sm)',
                                  padding: '2px 8px',
                                  marginBottom: '8px',
                                }}>
                                  {childText.replace('badge:', '')}
                                </span>
                              );
                            }
                            return (
                              <code style={{
                                background: 'rgba(15, 23, 42, 0.08)',
                                border: '1px solid var(--border-default)',
                                borderRadius: 'var(--radius-sm)',
                                padding: '2px 6px',
                                fontSize: '13px',
                                fontFamily: 'var(--font-mono)',
                                color: 'var(--primary-600)'
                              }}>{children}</code>
                            );
                          },
                          ul: ({children}) => <ul style={{paddingLeft: '20px', marginBottom: '8px'}}>{children}</ul>,
                          li: ({children}) => <li style={{marginBottom: '4px', lineHeight: '1.6'}}>{children}</li>,
                        }}
                      >
                        {msg.text.replace(/(?:^|\n)\[(.*?)\]/g, '\n`badge:$1`').replace(/(?:^|\n)Source: (.*)/g, '\n`badge:Source: $1`')}
                      </ReactMarkdown>
                    </div>
                  ) : (
                    <div style={{ whiteSpace: "pre-wrap" }}>{msg.text}</div>
                  )}

                  <div
                    suppressHydrationWarning
                    style={{
                      fontSize: "11px",
                      color: msg.sender === 'user' ? 'rgba(255,255,255,0.7)' : 'var(--text-muted)',
                      textAlign: "right",
                      marginTop: "6px",
                    }}
                  >
                    {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                  </div>
                </div>
              </div>
            )}
          </div>
        ))}

        {isTyping && (
          <div style={{ display: "flex", gap: "12px", width: "100%", maxWidth: "78%" }}>
            <div
              style={{
                width: "28px",
                height: "28px",
                borderRadius: "50%",
                background: "var(--bg-elevated)",
                border: "1px solid var(--border-default)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                flexShrink: 0,
              }}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ color: "var(--primary-400)" }}>
                <rect x="3" y="11" width="18" height="10" rx="2"></rect>
                <circle cx="12" cy="5" r="2"></circle>
                <path d="M12 7v4"></path>
                <line x1="8" y1="16" x2="8" y2="16"></line>
                <line x1="16" y1="16" x2="16" y2="16"></line>
              </svg>
            </div>
            <div
              className="message-enter"
              style={{
                background: "var(--bg-elevated)",
                border: "1px solid var(--border-default)",
                borderRadius: "var(--radius-xl)",
                borderBottomLeftRadius: "var(--radius-sm)",
                padding: "14px 18px",
                display: "flex",
                gap: "6px",
                alignItems: "center",
              }}
            >
              <span style={{ width: "6px", height: "6px", borderRadius: "50%", background: "var(--primary-400)", animation: "bounce 1.4s infinite ease-in-out both", animationDelay: "0s" }} />
              <span style={{ width: "6px", height: "6px", borderRadius: "50%", background: "var(--primary-400)", animation: "bounce 1.4s infinite ease-in-out both", animationDelay: "0.15s" }} />
              <span style={{ width: "6px", height: "6px", borderRadius: "50%", background: "var(--primary-400)", animation: "bounce 1.4s infinite ease-in-out both", animationDelay: "0.3s" }} />
            </div>
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Zone 3 — Input bar */}
      <div
        style={{
          flexShrink: 0,
          padding: "12px 16px 24px 16px",
          background: "transparent",
        }}
      >
        <div style={{
          display: "flex",
          alignItems: "center",
          gap: "8px",
          width: "100%",
          margin: "0",
          background: "#ffffff",
          border: "1px solid var(--border-default)",
          boxShadow: "var(--shadow-sm)",
          borderRadius: "var(--radius-xl)",
          padding: "8px 8px 8px 8px",
        }}>
          {/* B2 - PDF toggle button */}
          <button
            title="PDF Mode"
            onClick={() => setPdfMode(!pdfMode)}
            style={{
              width: "36px",
              height: "36px",
              borderRadius: "var(--radius-md)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              cursor: "pointer",
              transition: "all var(--duration-base) var(--ease-smooth)",
              flexShrink: 0,
              background: pdfMode ? "rgba(37, 99, 235, 0.10)" : "transparent",
              color: pdfMode ? "var(--primary-600)" : "var(--text-muted)",
              border: pdfMode ? "1px solid rgba(37, 99, 235, 0.20)" : "1px solid transparent",
            }}
            onMouseEnter={(e) => e.currentTarget.style.background = "var(--bg-subtle)"}
            onMouseLeave={(e) => e.currentTarget.style.background = pdfMode ? "rgba(37, 99, 235, 0.10)" : "transparent"}
          >
            <span className="sr-only" style={{ display: 'none' }}>PDF Mode: {pdfMode ? 'ON' : 'OFF'}</span>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
              <polyline points="14 2 14 8 20 8"></polyline>
              <line x1="16" y1="13" x2="8" y2="13"></line>
              <line x1="16" y1="17" x2="8" y2="17"></line>
              <polyline points="10 9 9 9 8 9"></polyline>
            </svg>
          </button>

          <textarea
            ref={textareaRef}
            rows={1}
            placeholder="Ask about HR, IT, policies or submit a ticket..."
            value={inputValue}
            onChange={handleInput}
            onKeyDown={handleKeyDown}
            disabled={connectionStatus !== 'connected'}
            style={{
              flex: 1,
              background: "transparent",
              border: "none",
              padding: "8px 0",
              fontSize: "15px",
              fontFamily: "var(--font-body)",
              resize: "none",
              outline: "none",
              color: "var(--text-primary)",
              opacity: connectionStatus !== 'connected' ? 0.5 : 1,
              cursor: connectionStatus !== 'connected' ? 'not-allowed' : 'text',
              maxHeight: "160px",
            }}
          />

          <button
            onClick={sendMessage}
            disabled={connectionStatus !== 'connected'}
            style={{
              width: "40px",
              height: "40px",
              borderRadius: "var(--radius-lg)",
              background: "var(--primary-gradient)",
              border: "none",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
              color: "#ffffff",
              cursor: connectionStatus !== 'connected' ? 'not-allowed' : 'pointer',
              opacity: connectionStatus !== 'connected' ? 0.4 : 1,
              transition: "transform var(--duration-fast), filter var(--duration-fast)",
            }}
            onMouseEnter={(e) => {
              if (connectionStatus === 'connected') {
                e.currentTarget.style.transform = "translateY(-1px)";
                e.currentTarget.style.filter = "brightness(1.1)";
              }
            }}
            onMouseLeave={(e) => {
              if (connectionStatus === 'connected') {
                e.currentTarget.style.transform = "none";
                e.currentTarget.style.filter = "none";
              }
            }}
            onMouseDown={(e) => {
              if (connectionStatus === 'connected') {
                e.currentTarget.style.transform = "scale(0.96)";
              }
            }}
            onMouseUp={(e) => {
              if (connectionStatus === 'connected') {
                e.currentTarget.style.transform = "translateY(-1px)";
              }
            }}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>

        <div style={{ textAlign: "center", marginTop: "10px", fontSize: "12px", color: "var(--text-muted)" }}>
          AI responses may be inaccurate. Verify important decisions.
        </div>
      </div>
    </AppShell>
  );
}
