/**
 * Auth utility — JWT storage, decode, and access helpers.
 * Uses localStorage for Phase 1. Upgrade to httpOnly cookies in production.
 */

const TOKEN_KEY = "onprem_auth_token";
const PROFILE_KEY = "onprem_user_profile";

export interface UserProfile {
  user_id: string;
  username: string;
  full_name: string;
  role: string;
  access_level: "L1" | "L2" | "L3";
  tenant_id: string;
  portal_access: string[];
  leave_balance: { casual: number; sick: number; earned: number };
  manager_id: string | null;
}

export function storeAuth(token: string, profile: UserProfile): void {
  if (typeof window !== "undefined") {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
  }
}

export function getToken(): string | null {
  if (typeof window !== "undefined") {
    return localStorage.getItem(TOKEN_KEY);
  }
  return null;
}

export function getProfile(): UserProfile | null {
  if (typeof window !== "undefined") {
    const profile = localStorage.getItem(PROFILE_KEY);
    if (profile) {
      try {
        return JSON.parse(profile) as UserProfile;
      } catch (e) {
        console.error("Failed to parse user profile from localStorage", e);
        return null;
      }
    }
  }
  return null;
}

export function clearAuth(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(PROFILE_KEY);
    localStorage.removeItem("last_session_id");
  }
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

export function hasPortalAccess(portal: string): boolean {
  const profile = getProfile();
  if (!profile) return false;
  return profile.portal_access.includes(portal);
}

export function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}
