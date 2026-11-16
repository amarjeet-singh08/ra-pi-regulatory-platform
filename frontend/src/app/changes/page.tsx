"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, GitCompareArrows, Plus, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const CHANGE_CATEGORIES = [
  "API Supplier Change",
  "API Manufacturer Change",
  "Manufacturing Site Change",
  "Manufacturing Process Change",
  "Formulation Change",
  "Specification Change",
  "Analytical Method Change",
  "Packaging Change",
  "Shelf-Life Change",
];

export default function ChangesPage() {
  const { orgId, can, pushToast } = useSession();
  const [changes, setChanges] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [showCreate, setShowCreate] = useState(false);

  const [form, setForm] = useState({
    product_id: "",
    change_category: CHANGE_CATEGORIES[0],
    title: "",
    existing_state: "",
    proposed_state: "",
    reason: "",
    proposed_date: "2027-02-01",
  });

  const loadChanges = useCallback(async () => {
    const res = await apiFetch<any>("/api/changes");
    setChanges(res.changes || []);
    setProducts(res.products || []);
    if (res.products?.length && !form.product_id) setForm((f) => ({ ...f, product_id: res.products[0].id }));
    if (res.changes?.length) {
      const match = res.changes.find((c: any) => c.id === selected?.id) || res.changes[0];
      setSelected(match);
    } else {
      setSelected(null);
    }
  }, [form.product_id, selected?.id]);

  useEffect(() => {
    loadChanges();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  const registerChange = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<any>("/api/changes", { method: "POST", body: JSON.stringify(form) });
      pushToast("success", `Registered change ${res.id}.`);
      setForm((f) => ({ ...f, title: "", existing_state: "", proposed_state: "", reason: "" }));
      await loadChanges();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const assessChange = async (cid: string) => {
    setBusy(true);
    try {
      await apiFetch<any>(`/api/changes/${cid}/assess`, { method: "POST" });
      pushToast("success", "Impact assessment drafted for RA/QA review.");
      await loadChanges();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusy(false);
    }
  };

  const reviewChange = async (cid: string, decision: string) => {
    try {
      await apiFetch(`/api/changes/${cid}/review`, { method: "POST", body: JSON.stringify({ decision, rationale: "Reviewed via Change Management" }) });
      pushToast("success", `Recorded decision: ${decision}.`);
      await loadChanges();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const parseArr = (raw: string | undefined) => {
    try { return JSON.parse(raw || "[]") as string[]; } catch { return []; }
  };

  const canApprove = can("workflow:approve");

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>Change Management</strong></div>
          <h1 className="sap-page-title">Change Management</h1>
          <p className="sap-page-desc">Post-approval variation events, impact reports, and RA/QA review.</p>
        </div>
        {can("change:write") && (
          <button type="button" className={`sap-btn ${showCreate ? "" : "sap-btn-primary"}`} onClick={() => setShowCreate((s) => !s)}>
            <Plus size={14} /> {showCreate ? "Close Form" : "Register Change"}
          </button>
        )}
      </div>

      <SectionHint text="Register a manufacturing or specification change, click Assess to draft impact analysis, and confirm RA/QA sign-off below." />

      {can("change:write") && showCreate && (
        <section className="sap-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><Plus size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Register Change Event</h2></div>
          <form onSubmit={registerChange} className="sap-panel-body">
            <div className="sap-vstack">
              <div className="sap-form-section">
                <h3 className="sap-form-section-title">1. Scope &amp; Target Timing</h3>
                <div className="sap-form-grid">
                  <FormField label="Product" required>
                    <select className="sap-select" value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value })}>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Change Category" required>
                    <select className="sap-select" value={form.change_category} onChange={(e) => setForm({ ...form, change_category: e.target.value })}>
                      {CHANGE_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Change Title" required hint="Concise change description.">
                    <input required className="sap-input" placeholder="e.g. Blister foil thickness upgrade" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
                  </FormField>
                  <FormField label="Target Implementation Date">
                    <input type="date" className="sap-input" value={form.proposed_date} onChange={(e) => setForm({ ...form, proposed_date: e.target.value })} />
                  </FormField>
                </div>
              </div>
              <div className="sap-form-section">
                <h3 className="sap-form-section-title">2. Approved vs Proposed State</h3>
                <div className="sap-form-grid">
                  <FormField label="Existing Approved State" required>
                    <input required className="sap-input" placeholder="Current specification / vendor" value={form.existing_state} onChange={(e) => setForm({ ...form, existing_state: e.target.value })} />
                  </FormField>
                  <FormField label="Proposed New State" required>
                    <input required className="sap-input" placeholder="Proposed update" value={form.proposed_state} onChange={(e) => setForm({ ...form, proposed_state: e.target.value })} />
                  </FormField>
                  <FormField label="Technical Rationale" required fullWidth hint="Explain the quality, supply, or regulatory driver.">
                    <input required className="sap-input" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
                  </FormField>
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="sap-btn" onClick={() => setShowCreate(false)}>Cancel</button>
                <button type="submit" className="sap-btn sap-btn-primary">Register Change</button>
              </div>
            </div>
          </form>
        </section>
      )}

      <div className="sap-workbench">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><GitCompareArrows size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Change Register ({changes.length})</h2></div>
          <div className="sap-pane-scroll">
            <table className="sap-table">
              <thead><tr><th>Change &amp; Product</th><th>Category</th><th>Status</th>{can("ai:use") && <th>Action</th>}</tr></thead>
              <tbody>
                {changes.length === 0 ? (
                  <tr>
                    <td colSpan={can("ai:use") ? 4 : 3}>
                      <div className="sap-empty-state">
                        <strong>No change events logged</strong>
                        <p>Click New Change Event above after registering a product to evaluate variation classification and impacted registrations.</p>
                      </div>
                    </td>
                  </tr>
                ) : changes.map((c) => (
                  <tr key={c.id} className={selected?.id === c.id ? "selected" : ""} style={{ cursor: "pointer" }} onClick={() => setSelected(c)}>
                    <td><strong>{c.id}</strong> · {c.product_name}<br /><small>{c.title}</small></td>
                    <td>{c.change_category}</td>
                    <td><span className="sap-badge sap-badge-warning">{c.status}</span></td>
                    {can("ai:use") && (
                      <td>
                        <button type="button" className="sap-btn sap-btn-sm sap-btn-primary" disabled={busy} onClick={(e) => { e.stopPropagation(); assessChange(c.id); }}>
                          <Sparkles size={12} /> Assess
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {selected && (
          <section className="sap-panel sap-pane-detail">
            <div className="sap-panel-hdr">
              <div>
                <h2 className="sap-panel-title">{selected.title}</h2>
                <small style={{ color: "#556B82" }}>{selected.change_category} · Target {selected.proposed_date} · {selected.owner_name}</small>
              </div>
              <span className="sap-badge sap-badge-info">{selected.review_decision || selected.status}</span>
            </div>
            <div className="sap-panel-body sap-pane-scroll">
              <div className="sap-vstack">
                <div className="sap-grid-2">
                  <div style={{ background: "#F8FAFC", border: "1px solid #E2E8F0", padding: 9, borderRadius: 6 }}>
                    <div className="sap-label">Existing State</div>
                    <div>{selected.existing_state}</div>
                  </div>
                  <div style={{ background: "#F0F7FF", border: "1px solid #BFDBFE", padding: 9, borderRadius: 6 }}>
                    <div className="sap-label">Proposed State</div>
                    <div>{selected.proposed_state}</div>
                  </div>
                </div>

              {selected.draft_impact_report ? (
                <div style={{ border: "1px solid #D9DCE0", borderRadius: 4, padding: 12, display: "flex", flexDirection: "column", gap: 8 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong style={{ color: "#1B365D" }}>Impact Assessment Draft</strong>
                    <span className="sap-badge sap-badge-warning">Awaiting Approval</span>
                  </div>
                  <p style={{ margin: 0 }}>{selected.draft_impact_report}</p>
                  <div><strong>Candidate Classification:</strong> {selected.suggested_variation_type}</div>
                  <div><strong>Registrations:</strong> {parseArr(selected.affected_registrations_json).join(" · ")}</div>
                  <div><strong>CTD Sections:</strong> {parseArr(selected.relevant_ctd_sections_json).join(", ")}</div>
                  <div><strong>Evidence Requiring Review:</strong>
                    <ul style={{ margin: "4px 0", paddingLeft: 18 }}>
                      {parseArr(selected.evidence_requiring_review_json).map((x, idx) => <li key={idx}>{x}</li>)}
                    </ul>
                  </div>
                  <div><strong>Suggested Tasks:</strong>
                    <ul style={{ margin: "4px 0", paddingLeft: 18 }}>
                      {parseArr(selected.suggested_tasks_json).map((x, idx) => <li key={idx}>{x}</li>)}
                    </ul>
                  </div>
                </div>
              ) : (
                <div style={{ padding: 12, border: "1px dashed #B0B7BF", borderRadius: 4, color: "#556B82" }}>
                  Click <strong>Assess</strong> to evaluate affected registrations and CTD sections.
                </div>
              )}
              </div>
            </div>
            {((canApprove && selected.draft_impact_report) || can("change:write")) && (
              <div className="sap-pane-footer">
                {canApprove && selected.draft_impact_report && (
                  <>
                    <button type="button" className="sap-btn sap-btn-primary" onClick={() => reviewChange(selected.id, "Approved by RA/QA")}>
                      <Check size={13} /> Confirm RA/QA Decision
                    </button>
                    <button type="button" className="sap-btn" onClick={() => reviewChange(selected.id, "Additional Data Requested")}>
                      Request Data
                    </button>
                  </>
                )}
                {can("change:write") && (
                  <button
                    type="button"
                    className="sap-btn sap-btn-danger"
                    onClick={async () => {
                      if (!selected || !window.confirm(`Delete change event '${selected.title}'?`)) return;
                      try {
                        await apiFetch(`/api/changes/${selected.id}`, { method: "DELETE" });
                        pushToast("success", `Deleted ${selected.id}.`);
                        await loadChanges();
                      } catch (err: any) {
                        pushToast("error", err.message);
                      }
                    }}
                  >
                    <Trash2 size={13} /> Delete
                  </button>
                )}
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
