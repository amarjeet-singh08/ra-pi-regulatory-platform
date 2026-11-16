"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, setApiContext } from "./api";

export interface Organization {
  id: string;
  name: string;
  code: string;
  country: string;
  environment_label: string;
}

export interface UserAccount {
  id: string;
  organization_id: string;
  role_id: string;
  username: string;
  full_name: string;
  email: string;
  title: string;
  department: string;
  is_active?: number;
  role_name: string;
  role_description?: string;
}

export interface ToastItem {
  id: string;
  kind: "success" | "error" | "info";
  text: string;
}

export interface LoginUserOption {
  id: string;
  organization_id: string;
  username: string;
  full_name: string;
}

export interface BootstrapData {
  authenticated?: boolean;
  developer_organization?: string;
  actor: {
    organization_id: string;
    home_organization_id?: string;
    user_id: string;
    username: string;
    full_name: string;
    role_id: string;
    role_name: string;
    is_admin: boolean;
    is_root_admin?: boolean;
    permissions: string[];
  } | null;
  organizations: Organization[];
  login_users?: LoginUserOption[];
  users: UserAccount[];
  notifications: {
    open_tasks: number;
    deadlines: any[];
    alerts: any[];
  };
  runtime: {
    app_name: string;
    app_descriptor: string;
    app_version: string;
    ai_enabled: boolean;
    ai_status: string;
  };
}

interface SessionContextValue {
  signedIn: boolean;
  isAdmin: boolean;
  isRootAdmin: boolean;
  orgId: string;
  userId: string;
  token: string;
  bootstrap: BootstrapData | null;
  loading: boolean;
  toasts: ToastItem[];
  pushToast: (kind: "success" | "error" | "info", text: string) => void;
  loginWithCredentials: (username: string, password: string, orgId?: string) => Promise<void>;
  signOut: () => void;
  switchOrganization: (newOrgId: string) => void;
  refreshBootstrap: () => Promise<void>;
  can: (perm: string) => boolean;
}

const SESSION_STORAGE_KEY = "ra_pi_auth_session_v3";
const SessionContext = createContext<SessionContextValue | null>(null);

function purgeLegacyBrowserCaches() {
  try {
    window.sessionStorage.removeItem("ra_pi_active_session");
    const keys: string[] = [];
    for (let i = 0; i < window.localStorage.length; i += 1) {
      const k = window.localStorage.key(i);
      if (k && k.startsWith("ra_pi_")) keys.push(k);
    }
    keys.forEach((k) => window.localStorage.removeItem(k));
  } catch {
    // ignore storage restrictions
  }
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [signedIn, setSignedIn] = useState(false);
  const [orgId, setOrgId] = useState("ORG-001");
  const [userId, setUserId] = useState("");
  const [token, setToken] = useState("");
  const [bootstrap, setBootstrap] = useState<BootstrapData | null>(null);
  const [loading, setLoading] = useState(true);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((kind: "success" | "error" | "info", text: string) => {
    const id = Math.random().toString(36).slice(2, 9);
    setToasts((prev) => [...prev, { id, kind, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const signOut = useCallback(() => {
    setSignedIn(false);
    setToken("");
    setUserId("");
    setApiContext("ORG-001", "", "");
    try {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      purgeLegacyBrowserCaches();
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    purgeLegacyBrowserCaches();
    try {
      const saved = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed?.token && parsed?.orgId && parsed?.userId) {
          setOrgId(parsed.orgId);
          setUserId(parsed.userId);
          setToken(parsed.token);
          setApiContext(parsed.orgId, parsed.userId, parsed.token);
          setSignedIn(true);
        }
      }
    } catch {
      // require fresh login
    }
    const onExpired = () => signOut();
    window.addEventListener("ra-pi-auth-expired", onExpired);
    return () => window.removeEventListener("ra-pi-auth-expired", onExpired);
  }, [signOut]);

  const loadBootstrap = useCallback(async (oId: string, uId: string, tkn: string) => {
    setApiContext(oId, uId, tkn);
    setLoading(true);
    try {
      const data = await apiFetch<BootstrapData>("/api/shell/bootstrap");
      setBootstrap(data);
      if (tkn && !data.authenticated) {
        signOut();
      }
    } catch (err: any) {
      pushToast("error", err.message || "Unable to connect to RA π service");
    } finally {
      setLoading(false);
    }
  }, [pushToast, signOut]);

  useEffect(() => {
    loadBootstrap(orgId, userId, token);
  }, [orgId, userId, token, loadBootstrap]);

  const loginWithCredentials = useCallback(async (username: string, password: string, selectedOrg = "ORG-001") => {
    setApiContext(selectedOrg, "", "");
    const res = await apiFetch<any>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password, organization_id: selectedOrg }),
    });
    const nextToken = res.token;
    const nextOrg = res.actor.organization_id;
    const nextUid = res.actor.user_id;
    setToken(nextToken);
    setOrgId(nextOrg);
    setUserId(nextUid);
    setApiContext(nextOrg, nextUid, nextToken);
    setSignedIn(true);
    try {
      window.sessionStorage.setItem(
        SESSION_STORAGE_KEY,
        JSON.stringify({ token: nextToken, orgId: nextOrg, userId: nextUid })
      );
    } catch {
      // ignore
    }
    await loadBootstrap(nextOrg, nextUid, nextToken);
    pushToast("success", `Welcome, ${res.actor.full_name} (${res.actor.role_name}).`);
  }, [loadBootstrap, pushToast]);

  const switchOrganization = useCallback((newOrgId: string) => {
    setOrgId(newOrgId);
    setApiContext(newOrgId, userId, token);
    try {
      if (token) {
        window.sessionStorage.setItem(
          SESSION_STORAGE_KEY,
          JSON.stringify({ token, orgId: newOrgId, userId })
        );
      }
    } catch {
      // ignore
    }
    pushToast("info", "Workspace organization updated.");
  }, [userId, token, pushToast]);

  const refreshBootstrap = useCallback(async () => {
    await loadBootstrap(orgId, userId, token);
  }, [orgId, userId, token, loadBootstrap]);

  const isAdmin = Boolean(bootstrap?.actor?.is_admin || (bootstrap?.actor?.permissions || []).includes("*"));
  const isRootAdmin = Boolean(
    bootstrap?.actor?.is_root_admin ||
      (isAdmin && (!bootstrap?.actor?.home_organization_id || bootstrap.actor.home_organization_id === "ORG-001"))
  );

  const can = useCallback((perm: string) => {
    const perms = bootstrap?.actor?.permissions || [];
    return perms.includes("*") || perms.includes(perm);
  }, [bootstrap]);

  return (
    <SessionContext.Provider
      value={{
        signedIn,
        isAdmin,
        isRootAdmin,
        orgId,
        userId,
        token,
        bootstrap,
        loading,
        toasts,
        pushToast,
        loginWithCredentials,
        signOut,
        switchOrganization,
        refreshBootstrap,
        can,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}
