"use client";

export interface ApiHeaders {
  orgId: string;
  userId: string;
  token: string;
}

let activeContext: ApiHeaders = {
  orgId: "ORG-001",
  userId: "",
  token: "",
};

export function setApiContext(orgId: string, userId: string, token = "") {
  activeContext = { orgId, userId, token };
}

export function getApiContext(): ApiHeaders {
  return activeContext;
}

export function resolveApiUrl(path: string): string {
  if (!path) return path;
  if (/^https?:\/\//i.test(path)) {
    if (typeof window !== "undefined") {
      try {
        const parsed = new URL(path);
        if (
          (parsed.hostname === "127.0.0.1" || parsed.hostname === "localhost") &&
          (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost")
        ) {
          parsed.hostname = window.location.hostname;
          return parsed.toString();
        }
      } catch {
        // leave URL intact
      }
    }
    return path;
  }
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (
    typeof window !== "undefined" &&
    (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost") &&
    (window.location.port === "3000" || window.location.port === "3001")
  ) {
    return `http://${window.location.hostname}:8000${normalized}`;
  }
  return normalized;
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (activeContext.orgId) {
    headers.set("X-Org-Id", activeContext.orgId);
  }
  if (activeContext.token) {
    headers.set("Authorization", `Bearer ${activeContext.token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(resolveApiUrl(path), {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    if (res.status === 401 && activeContext.token && typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("ra-pi-auth-expired"));
    }
    let msg = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      msg = errBody.detail || errBody.message || msg;
    } catch {
      // keep HTTP message
    }
    throw new Error(msg);
  }

  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

export async function downloadBinary(path: string, filename: string): Promise<void> {
  const headers: Record<string, string> = {};
  if (activeContext.orgId) headers["X-Org-Id"] = activeContext.orgId;
  if (activeContext.token) headers["Authorization"] = `Bearer ${activeContext.token}`;

  const res = await fetch(resolveApiUrl(path), { headers, cache: "no-store" });
  if (!res.ok) {
    let msg = `Download failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // keep message
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
