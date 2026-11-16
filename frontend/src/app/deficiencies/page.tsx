"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, MessageSquareWarning, Plus, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const DEF_STATUSES = ["Open", "Assigned", "Draft", "Pending review", "Approved", "Closed"];

export default function DeficienciesPage() {
  const { orgId, can, pushToast } = useSession();
  const [queries, setQueries] = useState<any[]>([]);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [busy, setBusy] = useState(false);

  const [newForm, setNewForm] = useState({
    product_id: "",
    authority_name: "Central Drugs Standard Control Organization (CDSCO)",
    letter_reference: `CDSCO-DEF-${new Date().getFullYear()}-01`,
    letter_text: "",
    due_date: "2026-12-22",
  });

  const [editStatus, setEditStatus] = useState("Draft");
  const [draftText, setDraftText] = useState("");
  const [showAdd, setShowAdd] = useState(false);

  const loadData = useCallback(async () => {
    const res = await apiFetch<any>("/api/deficiencies");
    setQueries(res.deficiencies || []);
    setDrafts(res.drafts || []);
    setProducts(res.products || []);
    if (res.products?.length && !newForm.product_id) setNewForm((f) => ({ ...f, product_id: res.products[0].id }));
    if (res.deficiencies?.length) {
      const match = res.deficiencies.find((q: any) => q.id === selected?.id) || res.deficiencies[0];
      setSelected(match);
      setEditStatus(match.status);
      const qDrafts = (res.drafts || []).filter((d: any) => d.deficiency_id === match.id);
      setDraftText(qDrafts[0]?.draft_text || "");
    } else {
      setSelected(null);
    }
  }, [newForm.product_id, selected?.id]);

  useEffect(() => {
    loadData();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  const ingestLetter = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<any>("/api/deficiencies", { method: "POST", body: JSON.stringify(newForm) });
      pushToast("success", `Extracted ${res.created_ids.length} numbered authority question(s).`);
      setNewForm((f) => ({ ...f, letter_text: "" }));
      await loadData();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const generateDraft = async (defId: string) => {
    setBusy(true);
    try {
      const res = await apiFetch<any>(`/api/deficiencies/${defId}/draft`, { method: "POST" });
      pushToast("success", `Created response draft v${res.version_number}.`);
      await loadData();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusy(false);
    }
  };

  const saveDeficiency = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await apiFetch(`/api/deficiencies/${selected.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: editStatus, draft_text: draftText }),
      });
      pushToast("success", `Saved deficiency ${selected.id} status '${editStatus}' & revision history.`);
      await loadData();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const selectedDrafts = selected ? drafts.filter((d) => d.deficiency_id === selected.id) : [];
  const canWrite = can("deficiency:write");
  const canApprove = can("workflow:approve");
  const availableStatuses = canApprove ? DEF_STATUSES : DEF_STATUSES.filter((s) => s !== "Approved" && s !== "Closed");

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>Deficiencies &amp; Responses</strong></div>
          <h1 className="sap-page-title">Deficiencies &amp; Responses</h1>
          <p className="sap-page-desc">Authority queries, evidence linking, and response drafting.</p>
        </div>
        {canWrite && (
          <button type="button" className={`sap-btn ${showAdd ? "" : "sap-btn-primary"}`} onClick={() => setShowAdd((s) => !s)}>
            <Plus size={14} /> {showAdd ? "Close Form" : "Add Authority Query"}
          </button>
        )}
      </div>

      <SectionHint text="Select a tracked query to draft an evidence-linked reply with AI Assistant or edit response status below." />

      {canWrite && showAdd && (
        <section className="sap-panel">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><Plus size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Add Authority Query Letter</h2></div>
          <form onSubmit={ingestLetter} className="sap-panel-body">
            <div className="sap-vstack">
              <div className="sap-form-section">
                <div className="sap-form-grid">
                  <FormField label="Product" required>
                    <select className="sap-select" value={newForm.product_id} onChange={(e) => setNewForm({ ...newForm, product_id: e.target.value })}>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Authority" required>
                    <input required className="sap-input" value={newForm.authority_name} onChange={(e) => setNewForm({ ...newForm, authority_name: e.target.value })} />
                  </FormField>
                  <FormField label="Letter Reference" required hint="e.g. CDSCO-DEF-2026-01">
                    <input required className="sap-input" value={newForm.letter_reference} onChange={(e) => setNewForm({ ...newForm, letter_reference: e.target.value })} />
                  </FormField>
                  <FormField label="Response Due Date">
                    <input type="date" className="sap-input" value={newForm.due_date} onChange={(e) => setNewForm({ ...newForm, due_date: e.target.value })} />
                  </FormField>
                  <FormField label="Numbered Deficiency Questions" required fullWidth hint="Prefix questions with Q1., Q2. or 1., 2. to auto-split into separate tracked records.">
                    <textarea required className="sap-textarea" style={{ minHeight: 80 }} placeholder="Q1. Provide 12-month Zone IVb stability...\nQ2. Submit Step 1 Nitrosamine risk assessment..." value={newForm.letter_text} onChange={(e) => setNewForm({ ...newForm, letter_text: e.target.value })} />
                  </FormField>
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="sap-btn" onClick={() => setShowAdd(false)}>Cancel</button>
                <button type="submit" className="sap-btn sap-btn-primary">Extract &amp; Log Questions</button>
              </div>
            </div>
          </form>
        </section>
      )}

      <div className="sap-workbench">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><MessageSquareWarning size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Tracked Queries ({queries.length})</h2></div>
          <div className="sap-pane-scroll">
            <table className="sap-table">
              <thead><tr><th>Query</th><th>Product &amp; CTD</th><th>Due</th><th>Status</th></tr></thead>
              <tbody>
                {queries.length === 0 ? (
                  <tr>
                    <td colSpan={4}>
                      <div className="sap-empty-state">
                        <strong>No authority deficiency queries recorded</strong>
                        <p>Click Ingest Deficiency Letter above to parse regulatory questions and generate cited draft responses.</p>
                      </div>
                    </td>
                  </tr>
                ) : queries.map((q) => (
                  <tr
                    key={q.id}
                    className={selected?.id === q.id ? "selected" : ""}
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      setSelected(q);
                      setEditStatus(q.status);
                      const qd = drafts.filter((d) => d.deficiency_id === q.id);
                      setDraftText(qd[0]?.draft_text || "");
                    }}
                  >
                    <td><strong>{q.id} ({q.question_number})</strong><br /><small>{q.authority_name} · {q.letter_reference}</small></td>
                    <td>{q.product_name}<br /><small>{q.ctd_section_ref}</small></td>
                    <td>{q.due_date}</td>
                    <td><span className={`sap-badge ${q.status === "Approved" || q.status === "Closed" ? "sap-badge-positive" : "sap-badge-warning"}`}>{q.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {selected && (
          <form onSubmit={saveDeficiency} className="sap-panel sap-pane-detail">
            <div className="sap-panel-hdr">
              <div>
                <h2 className="sap-panel-title">{selected.letter_reference} — {selected.question_number} ({selected.category})</h2>
                <small style={{ color: "#556B82" }}>Owner: {selected.owner_name} · CTD: {selected.ctd_section_ref} · Due {selected.due_date}</small>
              </div>
              {can("ai:use") && (
                <button type="button" className="sap-btn sap-btn-sm sap-btn-primary" disabled={busy} onClick={() => generateDraft(selected.id)}>
                  <Sparkles size={12} /> {busy ? "Drafting..." : "AI Draft Response"}
                </button>
              )}
            </div>
            <div className="sap-panel-body sap-pane-scroll">
              <div className="sap-vstack">
                <div className="sap-form-section">
                  <div className="sap-label">Authority Question</div>
                  <div>{selected.question_text}</div>
                </div>

                <div className="sap-form-grid">
                  <FormField label="Workflow Status" hint={canApprove ? "Full lifecycle approval enabled." : "Final approval requires RA Head / Manager."}>
                    <select className="sap-select" disabled={!canWrite && !canApprove} value={editStatus} onChange={(e) => setEditStatus(e.target.value)}>
                      {availableStatuses.map((st) => <option key={st} value={st}>{st}</option>)}
                      {!availableStatuses.includes(editStatus) && <option value={editStatus}>{editStatus}</option>}
                    </select>
                  </FormField>
                  <div>
                    <div className="sap-label">Additional Docs Potentially Required</div>
                    <div style={{ fontSize: 12, color: "#B45309" }}>
                      {(() => { try { return JSON.parse(selected.required_additional_docs_json || "[]").join("; "); } catch { return "Check attachments"; } })()}
                    </div>
                  </div>
                </div>

                <FormField label="Response Package Text" hint="Human verification required prior to authority dispatch.">
                  <textarea className="sap-textarea" style={{ minHeight: 135 }} readOnly={!canWrite && !canApprove} value={draftText} onChange={(e) => setDraftText(e.target.value)} />
                </FormField>

                {selectedDrafts.length > 0 && (
                  <div style={{ borderTop: "1px solid #E2E8F0", paddingTop: 8 }}>
                    <div className="sap-label">Draft Revision History ({selectedDrafts.length})</div>
                    {selectedDrafts.map((d) => (
                      <div key={d.id} style={{ fontSize: 11.5, color: "#556B82", marginBottom: 3 }}>
                        <strong>v{d.version_number}</strong> · {d.created_by} · {d.created_at} {d.approved_by ? `· Approved by ${d.approved_by}` : ""}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
            {(canWrite || canApprove) && (
              <div className="sap-pane-footer">
                <button type="submit" className="sap-btn sap-btn-primary">
                  <Check size={13} /> Save Revision &amp; Status
                </button>
                {canWrite && (
                  <button
                    type="button"
                    className="sap-btn sap-btn-danger"
                    onClick={async () => {
                      if (!selected || !window.confirm(`Delete deficiency query '${selected.id}'?`)) return;
                      try {
                        await apiFetch(`/api/deficiencies/${selected.id}`, { method: "DELETE" });
                        pushToast("success", `Deleted ${selected.id}.`);
                        await loadData();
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
          </form>
        )}
      </div>
    </div>
  );
}
