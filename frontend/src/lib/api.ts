import { getAuthHeaders, UserProfile } from './auth';

const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "";

export interface Ticket {
  ticket_id: string;
  ticket_type: string;
  created_by: string;
  tenant_id: string;
  status: string;
  priority: string;
  title: string;
  data: Record<string, any>;
  assigned_portal: string;
  resolution_note: string | null;
  resolver_id: string | null;
  created_at: string;
  updated_at: string;
}

async function fetchWithAuth(url: string, options: RequestInit = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...getAuthHeaders(),
    ...options.headers,
  };
  
  const response = await fetch(`${BASE_URL}${url}`, { 
    cache: 'no-store',
    ...options, 
    headers 
  });
  
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `HTTP error! status: ${response.status}`);
  }
  
  return response.json();
}

export const authApi = {
  login: async (username: string, password: string): Promise<{token: string, user_profile: UserProfile}> => {
    const response = await fetch(`${BASE_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    if (!response.ok) {
        throw new Error("Invalid username or password");
    }
    return response.json();
  },
  me: () => fetchWithAuth('/auth/me'),
}

export const portalApi = {
  getHRTickets: (status?: string) => fetchWithAuth(`/portal/hr-portal${status ? `?status=${status}` : ''}`),
  resolveHRTicket: (ticketId: string, resolution_note: string, status: string) => 
    fetchWithAuth(`/portal/hr-portal/${ticketId}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify({ resolution_note, status })
    }),

  getManagerTickets: () => fetchWithAuth('/portal/manager-portal'),
  decideLeave: (ticketId: string, decision: "approved" | "denied", note: string) => 
    fetchWithAuth(`/portal/manager-portal/${ticketId}/decision`, {
      method: 'PATCH',
      body: JSON.stringify({ decision, note })
    }),

  getITTickets: () => fetchWithAuth('/portal/it-portal'),
  resolveITTicket: (ticketId: string, resolution_note: string, status: string) => 
    fetchWithAuth(`/portal/it-portal/${ticketId}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify({ resolution_note, status })
    }),

  getAdminTickets: () => fetchWithAuth('/portal/admin-portal'),
  resolveAdminTicket: (ticketId: string, resolution_note: string) => 
    fetchWithAuth(`/portal/admin-portal/${ticketId}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify({ resolution_note, status: "resolved" })
    }),

  getMyTickets: () => fetchWithAuth('/portal/my-tickets'),
  cancelMyTicket: (ticketId: string) => fetchWithAuth(`/portal/my-tickets/${ticketId}`, { method: 'DELETE' }),
  clearMyResolvedTickets: () => fetchWithAuth('/portal/my-tickets/resolved/clear', { method: 'DELETE' }),
}
