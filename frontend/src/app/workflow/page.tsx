"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckSquare, Eye, EyeOff, KeyRound, Plus, ShieldCheck, Trash2, UserPlus, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

function WorkflowInner() {
  const sp = useSearchParams();
  const { orgId, isAdmin, can, pushToast } = useSession();
  const initialTab = (() => {
    const t = sp.get("tab");
    if (t === "audit") return "audit";
    if (t === "users") return "users";
    return "tasks";
  })();

  const [tab, setTab] = useState<"tasks" | "users" | "rbac" | "audit" | "ai">(initialTab);
  const [taskFilter, setTaskFilter] = useState<string>("All");
  const [data, setData] = useState<any>(null);
  const [userDir, setUserDir] = useState<any[]>([]);
  const [rolesList, setRolesList] = useState<any[]>([]);

  const [newTask, setNewTask] = useState({ task_type: "Evidence Review", title: "", assigned_role: "Regulatory Affairs Reviewer", priority: "High", due_date: "2026-12-18" });

  // Admin Create User form
  const [newUser, setNewUser] = useState({
    username: "",
    full_name: "",
    password: "",
    role_id: "ROLE-RA-REV",
    title: "",
    department: "Regulatory Affairs",
    email: "",
  });
  const [showNewPw, setShowNewPw] = useState(false);
  const [creatingUser, setCreatingUser] = useState(false);

  // Admin Reset Password modal
  const [pwModalUser, setPwModalUser] = useState<any | null>(null);
  const [resetPwVal, setResetPwVal] = useState("");

  useEffect(() => {
    if (!isAdmin && tab !== "tasks") {
      setTab("tasks");
    }
  }, [isAdmin, tab]);

  const loadAll = useCallback(async () => {
    const res = await apiFetch<any>("/api/workflow/overview");
    setData(res);
    if (isAdmin) {
      try {
        const ures = await apiFetch<any>("/api/admin/users");
        setUserDir(ures.users || []);
        setRolesList(ures.roles || []);
      } catch {
        setUserDir([]);
      }
    }
  }, [isAdmin]);

  useEffect(() => {
    loadAll();
  }, [orgId, isAdmin, loadAll]);

  const createTask = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/workflow/tasks", { method: "POST", body: JSON.stringify(newTask) });
      pushToast("success", "Created workflow review task.");
      setNewTask((t) => ({ ...t, title: "" }));
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const moveTask = async (id: string, status: string) => {
    try {
      await apiFetch(`/api/workflow/tasks/${id}/transition`, {
        method: "POST",
        body: JSON.stringify({ new_status: status, comment: `Status transitioned to ${status}` }),
      });
      pushToast("success", `Task ${id} moved to '${status}'.`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingUser(true);
    try {
      const res = await apiFetch<any>("/api/admin/users", {
        method: "POST",
        body: JSON.stringify(newUser),
      });
      pushToast("success", `Created account '${res.username}' (${res.role_name}).`);
      setNewUser({
        username: "",
        full_name: "",
        password: "",
        role_id: "ROLE-RA-REV",
        title: "",
        department: "Regulatory Affairs",
        email: "",
      });
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setCreatingUser(false);
    }
  };

  const updateUserRole = async (uid: string, roleId: string) => {
    try {
      await apiFetch(`/api/admin/users/${uid}`, { method: "PATCH", body: JSON.stringify({ role_id: roleId }) });
      pushToast("success", "Updated user role.");
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const toggleUserActive = async (u: any) => {
    try {
      await apiFetch(`/api/admin/users/${u.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !u.is_active }) });
      pushToast("info", `${u.username} ${u.is_active ? "deactivated" : "activated"}.`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const submitPasswordReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pwModalUser) return;
    try {
      await apiFetch(`/api/admin/users/${pwModalUser.id}`, { method: "PATCH", body: JSON.stringify({ password: resetPwVal }) });
      pushToast("success", `Password updated for '${pwModalUser.username}'.`);
      setPwModalUser(null);
      setResetPwVal("");
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const roleOptions: string[] = data?.role_names || (data?.roles || []).map((r: any) => r.name);
  const filteredTasks = (data?.tasks || []).filter((t: any) => taskFilter === "All" || t.status === taskFilter);
  const selectedNewRoleDesc = rolesList.find((r) => r.id === newUser.role_id)?.description || "";

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>{isAdmin ? "Workflow & Users" : "Workflow & Tasks"}</strong></div>
          <h1 className="sap-page-title">{isAdmin ? "Workflow, User Access & Audit" : "Workflow & Tasks"}</h1>
          <p className="sap-page-desc">
            {isAdmin ? "Manage review tasks, create user credentials and role permissions, and inspect system audit history." : "Assigned review queue and submission approval gates."}
          </p>
        </div>
      </div>

      <SectionHint
        text={
          isAdmin
            ? "Create team user accounts and assign passwords & RBAC roles in User Accounts, approve tasks, and audit system actions."
            : "Filter open regulatory review tasks by state and record progress or approvals."
        }
      />

      {isAdmin && (
        <div className="sap-panel" style={{ marginBottom: 14 }}>
          <div className="sap-tabs">
            <button type="button" className={`sap-tab ${tab === "tasks" ? "active" : ""}`} onClick={() => setTab("tasks")}>Tasks &amp; Approvals ({data?.tasks?.length || 0})</button>
            <button type="button" className={`sap-tab ${tab === "users" ? "active" : ""}`} onClick={() => setTab("users")}>User Accounts ({userDir.length})</button>
            <button type="button" className={`sap-tab ${tab === "rbac" ? "active" : ""}`} onClick={() => setTab("rbac")}>Role Permissions</button>
            <button type="button" className={`sap-tab ${tab === "audit" ? "active" : ""}`} onClick={() => setTab("audit")}>Audit Log ({data?.audit_events?.length || 0})</button>
            <button type="button" className={`sap-tab ${tab === "ai" ? "active" : ""}`} onClick={() => setTab("ai")}>Processing Activity ({data?.ai_runs?.length || 0})</button>
          </div>
        </div>
      )}

      {(tab === "tasks" || !isAdmin) && (
        <>
          {can("requirement:review") && (
            <section className="sap-panel">
              <div className="sap-panel-hdr"><h2 className="sap-panel-title"><Plus size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Assign Task</h2></div>
              <form onSubmit={createTask} className="sap-panel-body">
                <div className="sap-form-grid" style={{ alignItems: "end" }}>
                  <FormField label="Workflow Type">
                    <select className="sap-select" value={newTask.task_type} onChange={(e) => setNewTask({ ...newTask, task_type: e.target.value })}>
                      {["Document Review", "Requirement Review", "Evidence Review", "Regulatory Change Review", "Variation Impact Approval", "Deficiency Response Review"].map((x) => <option key={x} value={x}>{x}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Task Title" required hint="Actionable reviewer summary.">
                    <input required className="sap-input" placeholder="e.g. Verify Zone IVb 12M pull points" value={newTask.title} onChange={(e) => setNewTask({ ...newTask, title: e.target.value })} />
                  </FormField>
                  <FormField label="Assigned Role">
                    <select className="sap-select" value={newTask.assigned_role} onChange={(e) => setNewTask({ ...newTask, assigned_role: e.target.value })}>
                      {roleOptions.map((rName) => <option key={rName} value={rName}>{rName}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Due Date">
                    <input type="date" className="sap-input" value={newTask.due_date} onChange={(e) => setNewTask({ ...newTask, due_date: e.target.value })} />
                  </FormField>
                  <div>
                    <button type="submit" className="sap-btn sap-btn-primary">Add Task</button>
                  </div>
                </div>
              </form>
            </section>
          )}

          <section className="sap-panel">
            <div className="sap-panel-hdr">
              <h2 className="sap-panel-title"><CheckSquare size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Regulatory Workflow Queue ({filteredTasks.length})</h2>
              <div className="sap-btn-wrap">
                {["All", "Open", "In Progress", "Pending Approval", "Completed"].map((st) => (
                  <button key={st} type="button" className={`sap-btn sap-btn-sm ${taskFilter === st ? "sap-btn-primary" : ""}`} onClick={() => setTaskFilter(st)}>
                    {st}
                  </button>
                ))}
              </div>
            </div>
            {filteredTasks.length === 0 ? (
              <div className="sap-empty-state">
                <strong>No workflow tasks in queue</strong>
                <p>Use Assign Task above to delegate a review task to any role.</p>
              </div>
            ) : (
              <div className="sap-table-wrap" style={{ maxHeight: 480, overflowY: "auto" }}>
                <table className="sap-table">
                  <thead><tr><th>ID</th><th>Type</th><th>Title &amp; Linked Entity</th><th>Assigned Role</th><th>Due</th><th>Status</th>{(can("requirement:review") || can("workflow:approve")) && <th>Transitions</th>}</tr></thead>
                  <tbody>
                    {filteredTasks.map((t: any) => (
                      <tr key={t.id}>
                        <td><strong>{t.id}</strong></td>
                        <td>{t.task_type}</td>
                        <td>{t.title}<br /><small style={{ color: "#556B82" }}>{t.entity_type} · {t.entity_id}</small></td>
                        <td>{t.assigned_role}</td>
                        <td style={{ whiteSpace: "nowrap" }}>{t.due_date}</td>
                        <td><span className={`sap-badge ${t.status === "Completed" ? "sap-badge-positive" : t.status === "Rejected" ? "sap-badge-negative" : "sap-badge-warning"}`}>{t.status}</span></td>
                        {(can("requirement:review") || can("workflow:approve")) && (
                          <td>
                            <div style={{ display: "flex", gap: 4 }}>
                              {can("requirement:review") && <button type="button" className="sap-btn sap-btn-sm" onClick={() => moveTask(t.id, "In Progress")}>Start</button>}
                              {can("workflow:approve") && <button type="button" className="sap-btn sap-btn-sm sap-btn-primary" onClick={() => moveTask(t.id, "Completed")}>Approve</button>}
                              {can("requirement:review") && (
                                <button
                                  type="button"
                                  className="sap-btn sap-btn-sm sap-btn-danger"
                                  onClick={async () => {
                                    if (!window.confirm(`Delete workflow task '${t.title}'?`)) return;
                                    try {
                                      await apiFetch(`/api/workflow/tasks/${t.id}`, { method: "DELETE" });
                                      pushToast("success", `Deleted task ${t.id}.`);
                                      await loadAll();
                                    } catch (err: any) {
                                      pushToast("error", err.message);
                                    }
                                  }}
                                >
                                  <Trash2 size={12} /> Delete
                                </button>
                              )}
                            </div>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {isAdmin && tab === "users" && (
        <div className="sap-vstack">
          <section className="sap-panel">
            <div className="sap-panel-hdr">
              <h2 className="sap-panel-title"><UserPlus size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Create User Account &amp; Password</h2>
              <span className="sap-badge sap-badge-info">Administrator Provisioning</span>
            </div>
            <form onSubmit={createUser} className="sap-panel-body">
              <div className="sap-vstack">
                <div className="sap-form-section">
                  <div className="sap-form-section-title">Credentials &amp; Role Assignment</div>
                  <div className="sap-form-grid">
                    <FormField label="Username (Login ID)" required hint="Used by the team member at sign-in.">
                      <input
                        required
                        className="sap-input"
                        placeholder="e.g. reviewer.qa"
                        value={newUser.username}
                        onChange={(e) => setNewUser({ ...newUser, username: e.target.value })}
                      />
                    </FormField>
                    <FormField label="Full Name" required hint="Displayed across reviews and audit logs.">
                      <input
                        required
                        className="sap-input"
                        placeholder="e.g. Dr. Priya Menon"
                        value={newUser.full_name}
                        onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })}
                      />
                    </FormField>
                    <FormField label="Password" required hint="Minimum 4 characters (stored salted PBKDF2-SHA256).">
                      <div style={{ position: "relative" }}>
                        <input
                          required
                          minLength={4}
                          type={showNewPw ? "text" : "password"}
                          className="sap-input"
                          style={{ paddingRight: 36 }}
                          placeholder="Enter account password"
                          value={newUser.password}
                          onChange={(e) => setNewUser({ ...newUser, password: e.target.value })}
                        />
                        <button
                          type="button"
                          onClick={() => setShowNewPw((s) => !s)}
                          style={{ position: "absolute", right: 6, top: 5, background: "transparent", border: "none", cursor: "pointer", padding: 4, color: "#556B82" }}
                          aria-label={showNewPw ? "Hide password" : "Show password"}
                        >
                          {showNewPw ? <EyeOff size={14} /> : <Eye size={14} />}
                        </button>
                      </div>
                    </FormField>
                    <FormField label="Assigned Role" required hint={selectedNewRoleDesc}>
                      <select className="sap-select" value={newUser.role_id} onChange={(e) => setNewUser({ ...newUser, role_id: e.target.value })}>
                        {rolesList.map((r) => (
                          <option key={r.id} value={r.id}>{r.name}</option>
                        ))}
                      </select>
                    </FormField>
                    <FormField label="Job Title / Designation">
                      <input className="sap-input" placeholder="e.g. Senior RA Reviewer" value={newUser.title} onChange={(e) => setNewUser({ ...newUser, title: e.target.value })} />
                    </FormField>
                    <FormField label="Department">
                      <input className="sap-input" value={newUser.department} onChange={(e) => setNewUser({ ...newUser, department: e.target.value })} />
                    </FormField>
                  </div>
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end" }}>
                  <button type="submit" className="sap-btn sap-btn-primary" disabled={creatingUser}>
                    <UserPlus size={14} /> {creatingUser ? "Creating..." : "Create User Account"}
                  </button>
                </div>
              </div>
            </form>
          </section>

          <section className="sap-panel">
            <div className="sap-panel-hdr">
              <h2 className="sap-panel-title"><Users size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Workspace Users ({userDir.length})</h2>
            </div>
            <div className="sap-table-wrap">
              <table className="sap-table">
                <thead><tr><th>Username</th><th>Full Name</th><th>Title / Dept</th><th>Assigned Role</th><th>Status</th><th>Actions</th></tr></thead>
                <tbody>
                  {userDir.map((u: any) => (
                    <tr key={u.id}>
                      <td><strong>{u.username}</strong></td>
                      <td>{u.full_name}</td>
                      <td>{u.title}<br /><small style={{ color: "#556B82" }}>{u.department}</small></td>
                      <td>
                        <select className="sap-select" style={{ minWidth: 200 }} value={u.role_id} onChange={(e) => updateUserRole(u.id, e.target.value)}>
                          {rolesList.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                        </select>
                      </td>
                      <td>
                        <span className={`sap-badge ${u.is_active ? "sap-badge-positive" : "sap-badge-negative"}`}>
                          {u.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <button type="button" className="sap-btn sap-btn-sm" onClick={() => { setPwModalUser(u); setResetPwVal(""); }}>
                            <KeyRound size={12} /> Reset PW
                          </button>
                          <button type="button" className="sap-btn sap-btn-sm" onClick={() => toggleUserActive(u)}>
                            {u.is_active ? "Deactivate" : "Activate"}
                          </button>
                          <button
                            type="button"
                            className="sap-btn sap-btn-sm sap-btn-danger"
                            onClick={async () => {
                              if (!window.confirm(`Delete user account '${u.username}'?`)) return;
                              try {
                                await apiFetch(`/api/admin/users/${u.id}`, { method: "DELETE" });
                                pushToast("success", `Deleted user '${u.username}'.`);
                                await loadAll();
                              } catch (err: any) {
                                pushToast("error", err.message);
                              }
                            }}
                          >
                            <Trash2 size={12} /> Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}

      {isAdmin && tab === "rbac" && (
        <section className="sap-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><ShieldCheck size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Enterprise RBAC Permission Architecture</h2></div>
          <div className="sap-table-wrap">
            <table className="sap-table">
              <thead><tr><th>Role ID</th><th>Role Name</th><th>Responsibility Scope</th><th>Granted Permissions</th></tr></thead>
              <tbody>
                {(data?.roles || []).map((r: any) => {
                  const perms = (data?.role_permissions || []).filter((rp: any) => rp.role_id === r.id).map((rp: any) => rp.permission_code);
                  return (
                    <tr key={r.id}>
                      <td><code>{r.id}</code></td>
                      <td><strong>{r.name}</strong></td>
                      <td>{r.description}</td>
                      <td>{perms.map((p: string) => <span key={p} className="sap-badge sap-badge-info" style={{ marginRight: 4, marginBottom: 4 }}>{p}</span>)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {isAdmin && tab === "audit" && (
        <section className="sap-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title">Immutable Audit Event Log</h2></div>
          <div className="sap-table-wrap">
            <table className="sap-table">
              <thead><tr><th>Event ID</th><th>Timestamp (UTC)</th><th>Actor &amp; Role</th><th>Action</th><th>Entity</th><th>Summary</th></tr></thead>
              <tbody>
                {(data?.audit_events || []).map((a: any) => (
                  <tr key={a.id}>
                    <td><strong>{a.id}</strong></td>
                    <td style={{ whiteSpace: "nowrap" }}>{a.created_at}</td>
                    <td>{a.actor_name}<br /><small>{a.actor_role}</small></td>
                    <td><code>{a.action_type}</code></td>
                    <td>{a.entity_type} ({a.entity_id})</td>
                    <td>{a.summary}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {isAdmin && tab === "ai" && (
        <section className="sap-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title">Processing Activity</h2></div>
          <div className="sap-table-wrap">
            <table className="sap-table">
              <thead><tr><th>Run ID</th><th>Service</th><th>Method</th><th>Latency</th><th>Status</th><th>Timestamp</th></tr></thead>
              <tbody>
                {(data?.ai_runs || []).map((r: any) => {
                  const isAi = String(r.execution_mode || "").toLowerCase().includes("ai") || r.execution_mode === "openrouter";
                  return (
                    <tr key={r.id}>
                      <td><code>{r.id}</code></td>
                      <td>{r.service_name}</td>
                      <td><span className={`sap-badge ${isAi ? "sap-badge-positive" : "sap-badge-info"}`}>{isAi ? "AI Assistant" : "Rule Engine"}</span></td>
                      <td>{r.latency_ms} ms</td>
                      <td>{r.status}</td>
                      <td>{r.created_at}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {pwModalUser && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true" aria-label="Reset Password">
          <form className="sap-modal" style={{ maxWidth: 420 }} onSubmit={submitPasswordReset}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">Reset Password: {pwModalUser.username}</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setPwModalUser(null)}>Close</button>
            </div>
            <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <FormField label="New Password" required hint="Minimum 4 characters.">
                <input required minLength={4} type="password" className="sap-input" value={resetPwVal} onChange={(e) => setResetPwVal(e.target.value)} />
              </FormField>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="sap-btn" onClick={() => setPwModalUser(null)}>Cancel</button>
                <button type="submit" className="sap-btn sap-btn-primary">Update Password</button>
              </div>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default function WorkflowPage() {
  return (
    <Suspense fallback={<div className="sap-panel"><div className="sap-panel-body">Loading Workflow &amp; Users...</div></div>}>
      <WorkflowInner />
    </Suspense>
  );
}
