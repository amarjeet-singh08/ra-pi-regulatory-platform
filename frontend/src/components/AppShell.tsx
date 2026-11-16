"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  BookOpen,
  Bot,
  Building2,
  CheckSquare,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  FileBarChart2,
  FileCheck2,
  FolderKanban,
  GitCompareArrows,
  Globe2,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareWarning,
  Package,
  Search,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSession } from "@/lib/session";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ size?: number }>;
  visible: (ctx: { isAdmin: boolean; can: (p: string) => boolean }) => boolean;
  labelFn?: (ctx: { isAdmin: boolean }) => string;
}

interface NavGroup {
  group: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    group: "Core",
    items: [
      { label: "Workspace", href: "/", icon: LayoutDashboard, visible: () => true },
      { label: "Product Registry", href: "/products", icon: Package, visible: () => true },
    ],
  },
  {
    group: "Intelligence & Documents",
    items: [
      { label: "Regulatory Intelligence", href: "/regulatory-hub", icon: Globe2, visible: () => true },
      { label: "Document Repository", href: "/documents", icon: FolderKanban, visible: () => true },
      { label: "CTD Dossier", href: "/ctd", icon: FileCheck2, visible: () => true },
    ],
  },
  {
    group: "Analysis",
    items: [
      { label: "Requirements", href: "/requirements", icon: Sparkles, visible: () => true },
      { label: "Evidence & Consistency", href: "/evidence", icon: ShieldCheck, visible: () => true },
      { label: "RA π Assistant", href: "/copilot", icon: Bot, visible: ({ can }) => can("ai:use") },
    ],
  },
  {
    group: "Governance",
    items: [
      { label: "Change Management", href: "/changes", icon: GitCompareArrows, visible: ({ isAdmin, can }) => isAdmin || can("change:write") || can("workflow:approve") },
      { label: "Deficiencies & Responses", href: "/deficiencies", icon: MessageSquareWarning, visible: ({ isAdmin, can }) => isAdmin || can("deficiency:write") || can("workflow:approve") },
      { label: "Workflow & Audit", labelFn: ({ isAdmin }) => (isAdmin ? "Workflow & Users" : "Workflow & Tasks"), href: "/workflow", icon: CheckSquare, visible: ({ isAdmin, can }) => isAdmin || can("requirement:review") || can("workflow:approve") },
      { label: "Reports", href: "/reports", icon: FileBarChart2, visible: () => true },
    ],
  },
];

function PoweredByAsws({ compact = false }: { compact?: boolean }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: compact ? 11.5 : 12, color: "#556B82" }}>
      <img
        src="/assets/asws-logo.png"
        alt="ASWS"
        style={{ height: compact ? 13 : 15, width: "auto", objectFit: "contain", display: "block" }}
      />
      <span>
        Powered by <strong style={{ color: "#1B365D" }}>AS WORKSTATION</strong>
      </span>
    </span>
  );
}

function LoginScreen() {
  const { bootstrap, orgId, loginWithCredentials } = useSession();
  const orgs = bootstrap?.organizations?.length
    ? bootstrap.organizations
    : [{ id: "ORG-001", name: "AS WORKSTATION", code: "ASWS", country: "India", environment_label: "Regulatory Production" }];

  const [chosenOrg, setChosenOrg] = useState(orgId || "ORG-001");
  const orgUsers = React.useMemo(() => {
    if (!bootstrap?.login_users) {
      return chosenOrg === "ORG-001"
        ? [{ id: "USR-ADMIN", organization_id: "ORG-001", username: "AS WORKSTATION", full_name: "AS WORKSTATION" }]
        : [];
    }
    return bootstrap.login_users.filter((u) => u.organization_id === chosenOrg);
  }, [bootstrap?.login_users, chosenOrg]);

  const [username, setUsername] = useState(orgUsers[0]?.username || "");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    if (orgUsers.length === 0) {
      setUsername("");
    } else if (!orgUsers.some((u) => u.username === username)) {
      setUsername(orgUsers[0].username);
    }
  }, [chosenOrg, orgUsers]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg("");
    setSubmitting(true);
    try {
      await loginWithCredentials(username, password, chosenOrg);
    } catch (err: any) {
      setErrorMsg(err.message || "Invalid username or password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ minHeight: "100vh", background: "#F5F6F7", display: "flex", flexDirection: "column" }}>
      <div style={{ background: "#FFFFFF", borderBottom: "2px solid #1B365D", padding: "10px 24px", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <img src="/assets/ra-pi-emblem.png" alt="RA π" width={30} height={30} style={{ objectFit: "contain" }} />
          <div>
            <div style={{ fontWeight: 700, fontSize: 16, color: "#1B365D" }}>RA π</div>
            <div style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.08em", color: "#556B82" }}>REGULATORY &amp; PHARMA INTELLIGENCE</div>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
          <Link
            href="/solutions"
            className="sap-btn"
            style={{
              background: "#1B365D",
              borderColor: "#1B365D",
              color: "#FFFFFF",
              fontWeight: 600,
              fontSize: 12.5,
              padding: "7px 14px",
              gap: 7,
              textDecoration: "none",
              boxShadow: "0 2px 6px rgba(27, 54, 93, 0.16)",
            }}
          >
            <BookOpen size={14} />
            <span>Pharma Solutions &amp; eCTD Guides</span>
            <ChevronRight size={13} />
          </Link>
          <PoweredByAsws compact />
        </div>
      </div>

      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: 24 }}>
        <div className="sap-panel" style={{ width: "100%", maxWidth: 430, boxShadow: "0 8px 26px rgba(27, 54, 93, 0.08)" }}>
          <div style={{ padding: "22px 24px 16px", borderBottom: "1px solid #D9DCE0", display: "flex", alignItems: "center", gap: 14, background: "#FFFFFF" }}>
            <img src="/assets/ra-pi-emblem.png" alt="RA π" width={48} height={48} style={{ objectFit: "contain", flexShrink: 0 }} />
            <div>
              <h1 style={{ margin: 0, fontSize: 20, color: "#1B365D", fontWeight: 600, letterSpacing: "-0.015em" }}>Sign in to RA π</h1>
              <div style={{ fontSize: 12, color: "#556B82", marginTop: 2 }}>Pharmaceutical Regulatory &amp; eCTD Platform</div>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 14, padding: "20px 24px 22px" }}>
            <div>
              <label className="sap-label" htmlFor="login-org">Organization</label>
              <select id="login-org" className="sap-select" value={chosenOrg} onChange={(e) => setChosenOrg(e.target.value)}>
                {orgs.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
              </select>
            </div>

            <div>
              <label className="sap-label" htmlFor="login-username"><span className="sap-req">*</span> Username</label>
              <select
                id="login-username"
                className="sap-select"
                required
                disabled={orgUsers.length === 0}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
              >
                {orgUsers.length === 0 ? (
                  <option value="">No users stored in this organization yet</option>
                ) : (
                  orgUsers.map((u) => (
                    <option key={u.id} value={u.username}>
                      {u.full_name && u.full_name !== u.username ? `${u.full_name} (${u.username})` : u.username}
                    </option>
                  ))
                )}
              </select>
              {orgUsers.length === 0 && (
                <div style={{ fontSize: 11.5, color: "#B45309", marginTop: 4 }}>
                  Sign in as AS WORKSTATION Admin and add users under this organization first.
                </div>
              )}
            </div>

            <div>
              <label className="sap-label" htmlFor="login-password"><span className="sap-req">*</span> Password</label>
              <div style={{ position: "relative" }}>
                <input
                  id="login-password"
                  className="sap-input"
                  type={showPw ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="Enter password"
                  style={{ paddingRight: 36 }}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  aria-label={showPw ? "Hide password" : "Show password"}
                  onClick={() => setShowPw((v) => !v)}
                  style={{
                    position: "absolute", right: 6, top: 5, background: "transparent", border: "none",
                    cursor: "pointer", padding: 4, color: "#556B82", display: "inline-flex", alignItems: "center",
                  }}
                >
                  {showPw ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>

            {errorMsg && (
              <div style={{ padding: "8px 10px", borderRadius: 6, background: "#FFF4F4", border: "1px solid #F5C2C2", color: "#BB0000", fontSize: 12, fontWeight: 500 }}>
                {errorMsg}
              </div>
            )}

            <button
              type="submit"
              className="sap-btn sap-btn-primary"
              disabled={submitting || !username}
              style={{ height: 38, fontSize: 13.5, marginTop: 2 }}
            >
              <ShieldCheck size={15} /> {submitting ? "Signing In..." : "Sign In"}
            </button>

            <div style={{ fontSize: 11.5, color: "#556B82", borderTop: "1px solid #E5E7EB", paddingTop: 12, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <span>Developer Organization: <strong style={{ color: "#1B365D" }}>{bootstrap?.developer_organization || "AS WORKSTATION"}</strong></span>
              <PoweredByAsws compact />
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { signedIn, isAdmin, isRootAdmin, can, orgId, bootstrap, toasts, pushToast, switchOrganization, refreshBootstrap, signOut } = useSession();

  const [collapsed, setCollapsed] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({
    Core: true,
    "Intelligence & Documents": true,
    Analysis: true,
    Governance: true,
  });

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any | null>(null);
  const [notifOpen, setNotifOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settingsTab, setSettingsTab] = useState<"general" | "orgs" | "reset">("general");
  const [resetInput, setResetInput] = useState("");
  const [resetting, setResetting] = useState(false);
  const [orgCountry, setOrgCountry] = useState("India");
  const [orgEnv, setOrgEnv] = useState("Regulatory Production");
  const [savingOrg, setSavingOrg] = useState(false);
  const [newOrgName, setNewOrgName] = useState("");
  const [newOrgCode, setNewOrgCode] = useState("");
  const [newOrgCountry, setNewOrgCountry] = useState("India");
  const [newOrgEnv, setNewOrgEnv] = useState("Regulatory Production");
  const [newOrgAdminUser, setNewOrgAdminUser] = useState("");
  const [newOrgAdminFull, setNewOrgAdminFull] = useState("");
  const [newOrgAdminPw, setNewOrgAdminPw] = useState("");
  const [creatingOrg, setCreatingOrg] = useState(false);

  useEffect(() => {
    setNotifOpen(false);
    setUserMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    const curOrg = (bootstrap?.organizations || []).find((o) => o.id === orgId);
    if (curOrg) {
      setOrgCountry(curOrg.country || "India");
      setOrgEnv(curOrg.environment_label || "Regulatory Production");
    }
  }, [bootstrap?.organizations, orgId]);

  useEffect(() => {
    const q = searchQuery.trim();
    if (!q || !signedIn) {
      setSearchResults(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiFetch<any>(`/api/search?q=${encodeURIComponent(q)}`);
        setSearchResults(res.results);
      } catch {
        setSearchResults(null);
      }
    }, 220);
    return () => clearTimeout(timer);
  }, [searchQuery, orgId, signedIn]);

  if (!signedIn) {
    if (pathname?.startsWith("/solutions")) {
      return <>{children}</>;
    }
    return <LoginScreen />;
  }

  const activeOrg = (bootstrap?.organizations || []).find((o) => o.id === orgId);
  const unreadCount =
    (bootstrap?.notifications?.deadlines?.length || 0) +
    (bootstrap?.notifications?.alerts?.length || 0);

  const handleWorkspaceReset = async () => {
    if (resetInput.trim().toUpperCase() !== "RESET") {
      pushToast("error", "Type RESET to confirm clearing workspace records.");
      return;
    }
    setResetting(true);
    try {
      await apiFetch("/api/admin/reset-workspace", { method: "POST", body: JSON.stringify({ confirm: "RESET" }) });
      setResetInput("");
      setSettingsOpen(false);
      pushToast("success", "All user workspace records cleared.");
      await refreshBootstrap();
      router.push("/");
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setResetting(false);
    }
  };

  const handleSaveOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingOrg(true);
    try {
      await apiFetch("/api/admin/organization", {
        method: "PATCH",
        body: JSON.stringify({ country: orgCountry, environment_label: orgEnv }),
      });
      pushToast("success", "Updated organization settings.");
      await refreshBootstrap();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setSavingOrg(false);
    }
  };

  const handleCreateOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newOrgName.trim()) return;
    setCreatingOrg(true);
    try {
      const res = await apiFetch<any>("/api/admin/organizations", {
        method: "POST",
        body: JSON.stringify({
          name: newOrgName.trim(),
          code: newOrgCode.trim(),
          country: newOrgCountry,
          environment_label: newOrgEnv,
          admin_username: newOrgAdminUser.trim(),
          admin_full_name: newOrgAdminFull.trim(),
          admin_password: newOrgAdminPw,
        }),
      });
      pushToast("success", `Created organization '${res.organization.name}'.`);
      setNewOrgName("");
      setNewOrgCode("");
      setNewOrgAdminUser("");
      setNewOrgAdminFull("");
      setNewOrgAdminPw("");
      await refreshBootstrap();
      switchOrganization(res.id);
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setCreatingOrg(false);
    }
  };

  const handleDeleteOrg = async (targetId: string, targetName: string) => {
    if (!window.confirm(`Delete organization '${targetName}' and all of its products, documents, dossiers, and users?`)) return;
    try {
      await apiFetch(`/api/admin/organizations/${targetId}`, { method: "DELETE" });
      pushToast("success", `Deleted organization '${targetName}'.`);
      if (orgId === targetId) {
        switchOrganization("ORG-001");
      } else {
        await refreshBootstrap();
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  return (
    <div className="sap-shell">
      <header className="sap-shellbar">
        <div className="sap-shellbar-left">
          <button
            type="button"
            className="sap-btn sap-btn-sm"
            aria-label="Toggle navigation"
            title={collapsed ? "Expand navigation" : "Collapse navigation"}
            onClick={() => setCollapsed((c) => !c)}
          >
            <Menu size={15} />
          </button>

          <Link href="/" className="sap-brand" style={{ textDecoration: "none" }}>
            <img
              src="/assets/ra-pi-emblem.png"
              alt="RA π"
              width={28}
              height={28}
              style={{ objectFit: "contain", flexShrink: 0 }}
            />
            <div className="sap-brand-text-wrap">
              <div className="sap-brand-title">RA π</div>
              <div className="sap-brand-sub">REGULATORY &amp; PHARMA INTELLIGENCE</div>
            </div>
          </Link>
        </div>

        <div className="sap-global-search">
          <Search size={14} style={{ position: "absolute", left: 10, top: 9, color: "#556B82", pointerEvents: "none" }} />
          <input
            type="search"
            className="sap-search-input"
            placeholder="Search products, documents, CTD, requirements..."
            aria-label="Global search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchResults && (
            <div className="sap-popover" style={{ left: 0, right: 0, width: "100%", top: 36, padding: 10 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                <span style={{ fontSize: 11, fontWeight: 700, color: "#556B82", textTransform: "uppercase" }}>Search Results</span>
                <button type="button" className="sap-btn sap-btn-sm" onClick={() => { setSearchQuery(""); setSearchResults(null); }}>
                  <X size={12} />
                </button>
              </div>
              {Object.entries(searchResults).every(([, arr]: any) => !arr || arr.length === 0) ? (
                <div style={{ fontSize: 12, color: "#556B82", padding: "8px 4px" }}>No matching records found.</div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 6, fontSize: 12 }}>
                  {(searchResults.products || []).map((p: any) => (
                    <button key={p.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/products?id=${p.id}`); }}>
                      <Package size={13} /> <span><strong>{p.product_code}</strong> · {p.product_name}</span>
                    </button>
                  ))}
                  {(searchResults.documents || []).map((d: any) => (
                    <button key={d.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/documents?id=${d.id}`); }}>
                      <FolderKanban size={13} /> <span><strong>{d.ctd_module}</strong> · {d.title}</span>
                    </button>
                  ))}
                  {(searchResults.publications || []).map((pub: any) => (
                    <button key={pub.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/regulatory-hub`); }}>
                      <Globe2 size={13} /> <span><strong>{pub.document_number}</strong> · {pub.title}</span>
                    </button>
                  ))}
                  {(searchResults.requirements || []).map((r: any) => (
                    <button key={r.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/requirements`); }}>
                      <Sparkles size={13} /> <span><strong>{r.id}</strong> · {r.requirement_text.slice(0, 72)}...</span>
                    </button>
                  ))}
                  {(can("change:write") || can("workflow:approve") || isAdmin) && (searchResults.changes || []).map((c: any) => (
                    <button key={c.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/changes`); }}>
                      <GitCompareArrows size={13} /> <span><strong>{c.id}</strong> · {c.title}</span>
                    </button>
                  ))}
                  {(can("deficiency:write") || can("workflow:approve") || isAdmin) && (searchResults.deficiencies || []).map((dq: any) => (
                    <button key={dq.id} type="button" className="sap-btn sap-btn-wrap" onClick={() => { setSearchQuery(""); setSearchResults(null); router.push(`/deficiencies`); }}>
                      <MessageSquareWarning size={13} /> <span><strong>{dq.id}</strong> · {dq.letter_reference}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="sap-shellbar-right">
          <div className="sap-org-wrap">
            <Building2 size={14} style={{ color: "#556B82", flexShrink: 0 }} />
            <select
              aria-label="Organization selector"
              className="sap-select sap-org-select"
              value={orgId}
              onChange={(e) => switchOrganization(e.target.value)}
            >
              {(bootstrap?.organizations || [{ id: "ORG-001", name: "AS WORKSTATION", code: "ASWS" }]).map((o: any) => (
                <option key={o.id} value={o.id}>{o.name}</option>
              ))}
            </select>
            {isRootAdmin && (
              <button
                type="button"
                className="sap-btn sap-btn-sm"
                title="Create or manage organizations"
                onClick={() => { setSettingsTab("orgs"); setSettingsOpen(true); }}
                style={{ padding: "2px 6px", fontSize: 11, whiteSpace: "nowrap" }}
              >
                + Org
              </button>
            )}
          </div>

          <div style={{ position: "relative" }}>
            <button
              type="button"
              className="sap-btn sap-btn-sm"
              aria-label="Notifications"
              title="Alerts and deadlines"
              onClick={() => { setNotifOpen((v) => !v); setUserMenuOpen(false); }}
            >
              <Bell size={14} />
              <span>{unreadCount}</span>
            </button>
            {notifOpen && (
              <div className="sap-popover" style={{ padding: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                  <strong style={{ fontSize: 13, color: "#1B365D" }}>Alerts &amp; Deadlines</strong>
                  <button type="button" className="sap-btn sap-btn-sm" onClick={() => setNotifOpen(false)}><X size={12} /></button>
                </div>
                {unreadCount === 0 ? (
                  <div style={{ fontSize: 12, color: "#556B82", padding: "8px 4px" }}>No open consistency alerts or deadlines.</div>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {(bootstrap?.notifications?.alerts || []).map((a: any) => (
                      <div key={a.id} style={{ border: "1px solid #FCD34D", background: "#FFFBEB", padding: 8, borderRadius: 4, fontSize: 12 }}>
                        <div style={{ fontWeight: 600, color: "#92400E" }}>{a.severity} Discrepancy: {a.source}</div>
                        <div style={{ color: "#1D2D3E", marginTop: 2 }}>{a.title}</div>
                        <button type="button" className="sap-btn sap-btn-sm" style={{ marginTop: 6 }} onClick={() => { setNotifOpen(false); router.push("/evidence?tab=consistency"); }}>
                          Inspect
                        </button>
                      </div>
                    ))}
                    {(bootstrap?.notifications?.deadlines || []).map((d: any) => (
                      <div key={d.id} style={{ border: "1px solid #D9DCE0", background: "#F9FAFB", padding: 8, borderRadius: 4, fontSize: 12 }}>
                        <div style={{ fontWeight: 600, color: "#1B365D" }}>Due {d.due_date}</div>
                        <div>{d.title}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <button type="button" className="sap-btn sap-btn-sm" aria-label="Help and scope" title="Scope Notice" onClick={() => setHelpOpen(true)}>
            <HelpCircle size={14} />
          </button>

          <button type="button" className="sap-btn sap-btn-sm" aria-label="Settings" title="Workspace Settings" onClick={() => { setSettingsTab("general"); setSettingsOpen(true); }}>
            <Settings size={14} />
          </button>

          <div style={{ position: "relative" }}>
            <button
              type="button"
              className="sap-btn sap-btn-sm"
              aria-label="User profile menu"
              onClick={() => { setUserMenuOpen((v) => !v); setNotifOpen(false); }}
            >
              <UserCheck size={14} />
              <span className="sap-user-label">{bootstrap?.actor?.full_name || "User"}</span>
              <ChevronDown size={12} />
            </button>

            {userMenuOpen && (
              <div className="sap-popover" style={{ padding: 12, width: 270 }}>
                <div style={{ borderBottom: "1px solid #D9DCE0", paddingBottom: 8, marginBottom: 10 }}>
                  <div style={{ fontWeight: 600, color: "#1B365D" }}>{bootstrap?.actor?.full_name}</div>
                  <div style={{ fontSize: 12, color: "#556B82", marginTop: 2 }}>{bootstrap?.actor?.role_name}</div>
                  {bootstrap?.actor?.username && (
                    <div style={{ fontSize: 11, color: "#64748B", marginTop: 2 }}>ID: {bootstrap.actor.username}</div>
                  )}
                </div>
                {isAdmin && (
                  <button
                    type="button"
                    className="sap-btn sap-btn-sm"
                    style={{ width: "100%", marginBottom: 8, justifyContent: "flex-start" }}
                    onClick={() => { setUserMenuOpen(false); router.push("/workflow?tab=users"); }}
                  >
                    <Users size={13} /> Manage Users &amp; Roles
                  </button>
                )}
                <button type="button" className="sap-btn sap-btn-sm" style={{ width: "100%" }} onClick={() => { setUserMenuOpen(false); signOut(); }}>
                  <LogOut size={13} /> Sign Out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <div className="sap-body">
        <nav className={`sap-sidenav ${collapsed ? "collapsed" : ""}`} aria-label="Module navigation">
          <div className="sap-sidenav-hdr" style={{ padding: "8px 10px 4px", display: "flex", justifyContent: collapsed ? "center" : "space-between", alignItems: "center", borderBottom: "1px solid #E5E7EB" }}>
            {!collapsed && <span style={{ fontSize: 10.5, fontWeight: 700, color: "#556B82", textTransform: "uppercase" }}>Modules</span>}
            <button type="button" className="sap-btn sap-btn-sm" title={collapsed ? "Expand Sidebar" : "Collapse Sidebar"} onClick={() => setCollapsed((c) => !c)}>
              {collapsed ? <ChevronRight size={13} /> : <ChevronLeft size={13} />}
            </button>
          </div>

          <div style={{ flex: 1, paddingBottom: 16 }}>
            {NAV_GROUPS.map((grp) => {
              const visibleItems = grp.items.filter((it) => it.visible({ isAdmin, can }));
              if (visibleItems.length === 0) return null;
              const isOpen = openGroups[grp.group] !== false;
              return (
                <div key={grp.group}>
                  {!collapsed && (
                    <button
                      type="button"
                      className="sap-nav-group-hdr"
                      onClick={() => setOpenGroups((prev) => ({ ...prev, [grp.group]: !isOpen }))}
                    >
                      <span>{grp.group}</span>
                      <ChevronDown size={12} style={{ transform: isOpen ? "rotate(0deg)" : "rotate(-90deg)", transition: "transform 0.15s" }} />
                    </button>
                  )}
                  {(isOpen || collapsed) &&
                    visibleItems.map((item) => {
                      const Icon = item.icon;
                      const displayLabel = item.labelFn ? item.labelFn({ isAdmin }) : item.label;
                      const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          className={`sap-nav-item ${active ? "active" : ""}`}
                          title={displayLabel}
                        >
                          <Icon size={15} />
                          <span className="sap-nav-text">{displayLabel}</span>
                        </Link>
                      );
                    })}
                </div>
              );
            })}
          </div>
        </nav>

        <main className="sap-main">
          {(() => {
            const matched = NAV_GROUPS.flatMap((g) => g.items).find((it) =>
              it.href === "/" ? pathname === "/" : pathname.startsWith(it.href),
            );
            if (matched && !matched.visible({ isAdmin, can })) {
              return (
                <div className="sap-panel" style={{ maxWidth: 520, margin: "40px auto" }}>
                  <div className="sap-panel-hdr"><h2 className="sap-panel-title">Restricted Access</h2></div>
                  <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <p style={{ margin: 0, color: "#475569" }}>
                      This module is hidden for your signed-in role (<strong>{bootstrap?.actor?.role_name}</strong>).
                    </p>
                    <div>
                      <button type="button" className="sap-btn sap-btn-primary" onClick={() => router.push("/")}>
                        Return to Workspace
                      </button>
                    </div>
                  </div>
                </div>
              );
            }
            return children;
          })()}
        </main>
      </div>

      <footer className="sap-footer">
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <span><strong>RA π</strong> · v{bootstrap?.runtime?.app_version || "2.5.0"}</span>
          <span>Regulatory &amp; Pharma Intelligence</span>
          <span>{activeOrg?.name || "AS WORKSTATION"}</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
          <button type="button" className="sap-btn sap-btn-sm" onClick={() => setHelpOpen(true)}>Scope Notice</button>
          <PoweredByAsws compact />
        </div>
      </footer>

      {toasts.length > 0 && (
        <div style={{ position: "fixed", bottom: 44, right: 20, zIndex: 120, display: "flex", flexDirection: "column", gap: 8, maxWidth: 360 }}>
          {toasts.map((t) => (
            <div
              key={t.id}
              style={{
                padding: "9px 12px",
                borderRadius: 4,
                fontSize: 12.5,
                fontWeight: 600,
                boxShadow: "0 6px 18px rgba(0,0,0,0.12)",
                background: t.kind === "error" ? "#FFF4F4" : t.kind === "success" ? "#F1FDF5" : "#F0F7FF",
                color: t.kind === "error" ? "#BB0000" : t.kind === "success" ? "#107E3E" : "#0A6ED1",
                border: `1px solid ${t.kind === "error" ? "#F5C2C2" : t.kind === "success" ? "#BCE3C9" : "#BFDBFE"}`,
              }}
            >
              {t.text}
            </div>
          ))}
        </div>
      )}

      {helpOpen && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true" aria-label="Scope Notice">
          <div className="sap-modal">
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">RA π — Scope &amp; Regulatory Notice</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setHelpOpen(false)}><X size={13} /></button>
            </div>
            <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 10, fontSize: 13 }}>
              <p style={{ margin: 0 }}>RA π is an enterprise workspace for regulatory intelligence, CTD dossier mapping, requirement extraction, and cross-document traceability.</p>
              <p style={{ margin: 0 }}>AI-assisted findings always require human verification by a qualified regulatory professional prior to authority submission.</p>
            </div>
          </div>
        </div>
      )}

      {settingsOpen && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true" aria-label="Organization & Workspace Settings">
          <div className="sap-modal" style={{ maxWidth: 560 }}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">Organization &amp; Workspace Settings</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setSettingsOpen(false)}><X size={13} /></button>
            </div>
            <div className="sap-tabs" role="tablist">
              <button type="button" role="tab" aria-selected={settingsTab === "general"} className={`sap-tab ${settingsTab === "general" ? "active" : ""}`} onClick={() => setSettingsTab("general")}>
                General Settings
              </button>
              {isRootAdmin && (
                <button type="button" role="tab" aria-selected={settingsTab === "orgs"} className={`sap-tab ${settingsTab === "orgs" ? "active" : ""}`} onClick={() => setSettingsTab("orgs")}>
                  Organizations ({(bootstrap?.organizations || []).length})
                </button>
              )}
              {isAdmin && (
                <button type="button" role="tab" aria-selected={settingsTab === "reset"} className={`sap-tab ${settingsTab === "reset" ? "active" : ""}`} onClick={() => setSettingsTab("reset")}>
                  Data Reset
                </button>
              )}
            </div>
            <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 14, fontSize: 13 }}>
              {settingsTab === "general" && (
                <>
                  <table className="sap-table">
                    <tbody>
                      <tr><th>Platform</th><td>RA π — Regulatory &amp; Pharma Intelligence ({bootstrap?.runtime?.app_version || "2.5.0"})</td></tr>
                      <tr><th>Developer Organization</th><td><strong>{bootstrap?.developer_organization || "AS WORKSTATION"}</strong></td></tr>
                      <tr><th>Active Organization</th><td>{activeOrg?.name || "AS WORKSTATION"} ({activeOrg?.country || "India"})</td></tr>
                      <tr><th>Account</th><td>{bootstrap?.actor?.full_name} ({bootstrap?.actor?.role_name})</td></tr>
                      <tr><th>AI Engine</th><td>{bootstrap?.runtime?.ai_status || "Active"}</td></tr>
                    </tbody>
                  </table>

                  {isAdmin && (
                    <form onSubmit={handleSaveOrg} style={{ border: "1px solid #D9DCE0", background: "#F9FAFB", borderRadius: 6, padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
                      <div style={{ fontWeight: 600, fontSize: 12.5, color: "#1B365D" }}>
                        {activeOrg?.name || "AS WORKSTATION"} — Organization Settings
                      </div>
                      <div className="sap-form-grid">
                        <div>
                          <label className="sap-label" htmlFor="org-country">Primary Jurisdiction / Country</label>
                          <select id="org-country" className="sap-select" value={orgCountry} onChange={(e) => setOrgCountry(e.target.value)}>
                            <option value="India">India (CDSCO)</option>
                            <option value="United States">United States (USFDA)</option>
                            <option value="European Union">European Union (EMA)</option>
                            <option value="United Kingdom">United Kingdom (MHRA)</option>
                            <option value="Global">Global Multi-Market (WHO / ICH)</option>
                          </select>
                        </div>
                        <div>
                          <label className="sap-label" htmlFor="org-env">Environment</label>
                          <select id="org-env" className="sap-select" value={orgEnv} onChange={(e) => setOrgEnv(e.target.value)}>
                            <option value="Regulatory Production">Regulatory Production</option>
                            <option value="GXP Validation">GXP Validation</option>
                            <option value="Submission Review">Submission Review</option>
                          </select>
                        </div>
                      </div>
                      <div style={{ display: "flex", justifyContent: "flex-end" }}>
                        <button type="submit" className="sap-btn sap-btn-primary sap-btn-sm" disabled={savingOrg}>
                          {savingOrg ? "Saving..." : "Save Organization Option"}
                        </button>
                      </div>
                    </form>
                  )}
                </>
              )}

              {isRootAdmin && settingsTab === "orgs" && (
                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 170, overflowY: "auto" }}>
                    {(bootstrap?.organizations || []).map((o) => (
                      <div key={o.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, padding: "7px 10px", border: "1px solid #E2E8F0", borderRadius: 4, fontSize: 12, background: "#FFFFFF" }}>
                        <div>
                          <strong>{o.name}</strong> <span style={{ color: "#556B82" }}>({o.code}) · {o.country}</span>
                        </div>
                        <div style={{ display: "flex", gap: 6 }}>
                          {o.id !== orgId && (
                            <button type="button" className="sap-btn sap-btn-sm" onClick={() => switchOrganization(o.id)}>
                              Switch
                            </button>
                          )}
                          {o.id === orgId && <span className="sap-badge sap-badge-info">Active</span>}
                          {o.id !== "ORG-001" && (
                            <button type="button" className="sap-btn sap-btn-sm sap-btn-danger" onClick={() => handleDeleteOrg(o.id, o.name)}>
                              Delete
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>

                  <form onSubmit={handleCreateOrg} style={{ border: "1px solid #D9DCE0", background: "#F9FAFB", borderRadius: 6, padding: 12, display: "flex", flexDirection: "column", gap: 10 }}>
                    <div style={{ fontWeight: 600, fontSize: 12.5, color: "#1B365D" }}>Create New Organization</div>
                    <div className="sap-form-grid">
                      <div>
                        <label className="sap-label" htmlFor="new-org-name"><span className="sap-req">*</span> Organization Name</label>
                        <input id="new-org-name" required className="sap-input" placeholder="e.g. Acme Pharma Ltd" value={newOrgName} onChange={(e) => setNewOrgName(e.target.value)} />
                      </div>
                      <div>
                        <label className="sap-label" htmlFor="new-org-code">Short Code</label>
                        <input id="new-org-code" className="sap-input" placeholder="e.g. ACME" value={newOrgCode} onChange={(e) => setNewOrgCode(e.target.value)} />
                      </div>
                      <div>
                        <label className="sap-label" htmlFor="new-org-country">Primary Jurisdiction</label>
                        <select id="new-org-country" className="sap-select" value={newOrgCountry} onChange={(e) => setNewOrgCountry(e.target.value)}>
                          <option value="India">India (CDSCO)</option>
                          <option value="United States">United States (USFDA)</option>
                          <option value="European Union">European Union (EMA)</option>
                          <option value="United Kingdom">United Kingdom (MHRA)</option>
                          <option value="Global">Global Multi-Market (WHO / ICH)</option>
                        </select>
                      </div>
                      <div>
                        <label className="sap-label" htmlFor="new-org-env">Environment</label>
                        <select id="new-org-env" className="sap-select" value={newOrgEnv} onChange={(e) => setNewOrgEnv(e.target.value)}>
                          <option value="Regulatory Production">Regulatory Production</option>
                          <option value="GXP Validation">GXP Validation</option>
                          <option value="Submission Review">Submission Review</option>
                        </select>
                      </div>
                    </div>
                    <div className="sap-form-grid">
                      <div>
                        <label className="sap-label" htmlFor="new-org-admin-user">Initial Org Admin Username (Optional)</label>
                        <input id="new-org-admin-user" className="sap-input" placeholder="Optional username" value={newOrgAdminUser} onChange={(e) => setNewOrgAdminUser(e.target.value)} />
                      </div>
                      <div>
                        <label className="sap-label" htmlFor="new-org-admin-pw">Initial Password (Optional)</label>
                        <input id="new-org-admin-pw" type="password" className="sap-input" placeholder="Min 4 chars" value={newOrgAdminPw} onChange={(e) => setNewOrgAdminPw(e.target.value)} />
                      </div>
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                      <small style={{ color: "#556B82" }}>Developer Org stays AS WORKSTATION.</small>
                      <button type="submit" className="sap-btn sap-btn-primary sap-btn-sm" disabled={creatingOrg || !newOrgName.trim()}>
                        {creatingOrg ? "Creating..." : "Create Organization"}
                      </button>
                    </div>
                  </form>
                </div>
              )}

              {isAdmin && settingsTab === "reset" && (
                <div style={{ border: "1px solid #F5C2C2", background: "#FFF9F9", borderRadius: 6, padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
                  <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#BB0000", fontWeight: 600, fontSize: 12.5 }}>
                    <ShieldAlert size={14} /> Clear Workspace Records (Administrator)
                  </div>
                  <div style={{ fontSize: 12, color: "#475569" }}>
                    Removes products, uploaded documents, dossiers, requirements, and logs while preserving user accounts.
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    <input
                      className="sap-input"
                      placeholder="Type RESET to confirm"
                      value={resetInput}
                      onChange={(e) => setResetInput(e.target.value)}
                    />
                    <button
                      type="button"
                      className="sap-btn sap-btn-danger"
                      disabled={resetting || resetInput.trim().toUpperCase() !== "RESET"}
                      onClick={handleWorkspaceReset}
                    >
                      {resetting ? "Clearing..." : "Reset Data"}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
