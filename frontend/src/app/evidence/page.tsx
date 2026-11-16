"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, GitCompare, SearchCheck, ShieldAlert, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const EVIDENCE_STATES = [
  "Evidence not located",
  "Potential evidence found",
  "Awaiting review",
  "Evidence verified",
  "Confirmed gap",
  "Not applicable",
  "Reassessment required",
];

function EvidenceInner() {
  const sp = useSearchParams();
  const { orgId, can, pushToast } = useSession();
  const [tab, setTab] = useState<"evidence" | "consistency">(sp.get("tab") === "consistency" ? "consistency" : "evidence");

  const [matches, setMatches] = useState<any[]>([]);
  const [findings, setFindings] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [reqs, setReqs] = useState<any[]>([]);

  const [selectedMatch, setSelectedMatch] = useState<any>(null);
  const [selectedFinding, setSelectedFinding] = useState<any>(null);

  const [assessProd, setAssessProd] = useState("");
  const [assessReq, setAssessReq] = useState("");
  const [busy, setBusy] = useState(false);

  const [evStatus, setEvStatus] = useState("Evidence verified");
  const [evNote, setEvNote] = useState("");

  const [conStatus, setConStatus] = useState("Under Investigation");
  const [conNotes, setConNotes] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [evRes, conRes] = await Promise.all([
        apiFetch<any>("/api/evidence"),
        apiFetch<any>("/api/consistency"),
      ]);
      setMatches(evRes.evidence_matches || []);
      setProducts(evRes.products || []);
      setReqs(evRes.requirements || []);
      setFindings(conRes.findings || []);
      if (evRes.products?.length && !assessProd) setAssessProd(evRes.products[0].id);
      if (evRes.requirements?.length && !assessReq) setAssessReq(evRes.requirements[0].id);

      if (evRes.evidence_matches?.length) {
        const cur = evRes.evidence_matches.find((m: any) => m.id === selectedMatch?.id) || evRes.evidence_matches[0];
        setSelectedMatch(cur);
        setEvStatus(cur.assessment_status);
        setEvNote(cur.reviewer_comments || "");
      } else {
        setSelectedMatch(null);
      }
      if (conRes.findings?.length) {
        const cf = conRes.findings.find((f: any) => f.id === selectedFinding?.id) || conRes.findings[0];
        setSelectedFinding(cf);
        setConStatus(cf.investigation_status);
        setConNotes(cf.resolution_notes || "");
      } else {
        setSelectedFinding(null);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  }, [assessProd, assessReq, selectedMatch?.id, selectedFinding?.id, pushToast]);

  useEffect(() => {
    loadAll();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  const runAssess = async () => {
    if (!assessReq) return;
    setBusy(true);
    try {
      const res = await apiFetch<any>("/api/evidence/assess", {
        method: "POST",
        body: JSON.stringify({ requirement_id: assessReq, product_id: assessProd || null }),
      });
      pushToast("success", `Evidence matched (${res.assessment_status}).`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusy(false);
    }
  };

  const saveEvidenceReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedMatch) return;
    try {
      await apiFetch(`/api/evidence/${selectedMatch.id}`, {
        method: "PATCH",
        body: JSON.stringify({ assessment_status: evStatus, reviewer_comments: evNote }),
      });
      pushToast("success", `Updated ${selectedMatch.id} to '${evStatus}'.`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const runConsistencyScan = async () => {
    if (!assessProd) return;
    setBusy(true);
    try {
      const res = await apiFetch<any>("/api/consistency/scan", {
        method: "POST",
        body: JSON.stringify({ product_id: assessProd }),
      });
      pushToast("success", `Scan completed (${res.created_ids.length} new discrepancy alert(s)).`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusy(false);
    }
  };

  const saveConsistencyFinding = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFinding) return;
    try {
      await apiFetch(`/api/consistency/${selectedFinding.id}`, {
        method: "PATCH",
        body: JSON.stringify({ investigation_status: conStatus, resolution_notes: conNotes }),
      });
      pushToast("success", `Updated ${selectedFinding.id}.`);
      await loadAll();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const badgeClass = (s: string) => {
    if (s.includes("verified") || s.includes("Resolved")) return "sap-badge-positive";
    if (s.includes("Confirmed gap") || s.includes("not located") || s.includes("Open")) return "sap-badge-negative";
    return "sap-badge-warning";
  };

  const canReview = can("evidence:review");

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>Evidence &amp; Consistency</strong></div>
          <h1 className="sap-page-title">Evidence &amp; Consistency</h1>
          <p className="sap-page-desc">Requirement evidence mapping and cross-document discrepancy checks.</p>
        </div>
      </div>

      <SectionHint text="Compare matched repository excerpts or audit side-by-side numeric conflicts; review decisions stay pinned below." />

      <div className="sap-panel" style={{ marginBottom: 14 }}>
        <div className="sap-tabs">
          <button type="button" className={`sap-tab ${tab === "evidence" ? "active" : ""}`} onClick={() => setTab("evidence")}>
            <SearchCheck size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Requirement-to-Evidence ({matches.length})
          </button>
          <button type="button" className={`sap-tab ${tab === "consistency" ? "active" : ""}`} onClick={() => setTab("consistency")}>
            <GitCompare size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Cross-Document Consistency ({findings.length})
          </button>
        </div>
      </div>

      {tab === "evidence" ? (
        <>
          {can("ai:use") && (
            <section className="sap-panel">
              <div className="sap-panel-body" style={{ display: "grid", gridTemplateColumns: "minmax(180px, 1fr) minmax(240px, 2fr) auto", gap: 10, alignItems: "end" }}>
                <div>
                  <label className="sap-label">Product</label>
                  <select className="sap-select" value={assessProd} onChange={(e) => setAssessProd(e.target.value)}>
                    {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="sap-label">Requirement</label>
                  <select className="sap-select" value={assessReq} onChange={(e) => setAssessReq(e.target.value)}>
                    {reqs.map((r) => <option key={r.id} value={r.id}>{r.id} ({r.suggested_ctd_module}): {r.requirement_text.slice(0, 80)}...</option>)}
                  </select>
                </div>
                <button type="button" className="sap-btn sap-btn-primary" disabled={busy} onClick={runAssess}>
                  {busy ? "Searching..." : "Locate Evidence"}
                </button>
              </div>
            </section>
          )}

          <div className="sap-workbench">
            <section className="sap-panel sap-pane-list">
              <div className="sap-panel-hdr"><h2 className="sap-panel-title">Evidence Matches</h2></div>
              <div className="sap-pane-scroll">
                <table className="sap-table">
                  <thead><tr><th>Requirement</th><th>Matched Document &amp; Page</th><th>Status</th></tr></thead>
                  <tbody>
                    {matches.length === 0 ? (
                      <tr>
                        <td colSpan={3}>
                          <div className="sap-empty-state">
                            <strong>No evidence assessments yet</strong>
                            <p>Select a product and requirement above, then click Locate Evidence to trace supporting dossier text.</p>
                          </div>
                        </td>
                      </tr>
                    ) : matches.map((m) => (
                      <tr
                        key={m.id}
                        className={selectedMatch?.id === m.id ? "selected" : ""}
                        style={{ cursor: "pointer" }}
                        onClick={() => { setSelectedMatch(m); setEvStatus(m.assessment_status); setEvNote(m.reviewer_comments || ""); }}
                      >
                        <td><strong>{m.requirement_id}</strong> · {m.suggested_ctd_module}<br /><small>{m.product_name}</small></td>
                        <td><strong>{m.matched_doc_title}</strong> ({m.matched_doc_version})<br /><small>{m.page_ref} · {m.section_ref}</small></td>
                        <td><span className={`sap-badge ${badgeClass(m.assessment_status)}`}>{m.assessment_status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {selectedMatch && (
              <form onSubmit={saveEvidenceReview} className="sap-panel sap-pane-detail">
                <div className="sap-panel-hdr">
                  <div>
                    <h2 className="sap-panel-title">Inspection: {selectedMatch.requirement_id}</h2>
                    <small style={{ color: "#556B82" }}>{selectedMatch.authority_name} · {selectedMatch.discipline}</small>
                  </div>
                  <span className={`sap-badge ${badgeClass(selectedMatch.assessment_status)}`}>{selectedMatch.assessment_status}</span>
                </div>
                <div className="sap-panel-body sap-pane-scroll">
                  <div className="sap-vstack">
                    <div className="sap-form-section">
                      <div className="sap-label">Requirement</div>
                      <div>{selectedMatch.requirement_text}</div>
                    </div>
                    <div style={{ background: "#F0F7FF", border: "1px solid #BFDBFE", padding: 10, borderRadius: 6 }}>
                      <div className="sap-label">Extracted Evidence ({selectedMatch.matched_doc_title} · {selectedMatch.page_ref})</div>
                      <div>{selectedMatch.extracted_evidence}</div>
                    </div>
                    <div className="sap-form-grid">
                      <div style={{ fontSize: 12 }}><strong>Rationale:</strong> {selectedMatch.match_explanation}</div>
                      <div style={{ fontSize: 12, color: "#B45309" }}><strong>Uncertainty:</strong> {selectedMatch.uncertainty_note}</div>
                    </div>
                    <FormField label="Reviewer State" required={canReview} hint="Only Evidence Verified marks a requirement fulfilled.">
                      <select className="sap-select" disabled={!canReview} value={evStatus} onChange={(e) => setEvStatus(e.target.value)}>
                        {EVIDENCE_STATES.map((st) => <option key={st} value={st}>{st}</option>)}
                      </select>
                    </FormField>
                    <FormField label="Reviewer Notes" hint="Optional justification or gap reference.">
                      <textarea className="sap-textarea" style={{ minHeight: 54 }} readOnly={!canReview} value={evNote} onChange={(e) => setEvNote(e.target.value)} />
                    </FormField>
                  </div>
                </div>
                {canReview && (
                  <div className="sap-pane-footer">
                    <button type="submit" className="sap-btn sap-btn-primary">
                      <CheckCircle2 size={13} /> Save Decision
                    </button>
                    <button
                      type="button"
                      className="sap-btn sap-btn-danger"
                      onClick={async () => {
                        if (!selectedMatch || !window.confirm(`Delete evidence match '${selectedMatch.id}'?`)) return;
                        try {
                          await apiFetch(`/api/evidence/${selectedMatch.id}`, { method: "DELETE" });
                          pushToast("success", `Deleted ${selectedMatch.id}.`);
                          await loadAll();
                        } catch (err: any) {
                          pushToast("error", err.message);
                        }
                      }}
                    >
                      <Trash2 size={13} /> Delete
                    </button>
                  </div>
                )}
              </form>
            )}
          </div>
        </>
      ) : (
        <>
          {can("ai:use") && (
            <section className="sap-panel">
              <div className="sap-panel-body" style={{ display: "flex", gap: 10, alignItems: "end", flexWrap: "wrap" }}>
                <div style={{ minWidth: 240 }}>
                  <label className="sap-label">Product Documents Scope</label>
                  <select className="sap-select" value={assessProd} onChange={(e) => setAssessProd(e.target.value)}>
                    {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                  </select>
                </div>
                <button type="button" className="sap-btn sap-btn-primary" disabled={busy} onClick={runConsistencyScan}>
                  <ShieldAlert size={13} /> {busy ? "Scanning..." : "Run Consistency Scan"}
                </button>
              </div>
            </section>
          )}

          <div className="sap-workbench">
            <section className="sap-panel sap-pane-list">
              <div className="sap-panel-hdr"><h2 className="sap-panel-title">Discrepancy Findings</h2></div>
              <div className="sap-pane-scroll">
                <table className="sap-table">
                  <thead><tr><th>Attribute</th><th>Documents</th><th>Severity</th><th>Status</th></tr></thead>
                  <tbody>
                    {findings.map((f) => (
                      <tr
                        key={f.id}
                        className={selectedFinding?.id === f.id ? "selected" : ""}
                        style={{ cursor: "pointer" }}
                        onClick={() => { setSelectedFinding(f); setConStatus(f.investigation_status); setConNotes(f.resolution_notes || ""); }}
                      >
                        <td><strong>{f.attribute_category}</strong><br /><small>{f.product_name}</small></td>
                        <td>{f.doc_a_title} vs {f.doc_b_title}</td>
                        <td><span className={`sap-badge ${f.severity === "High" ? "sap-badge-negative" : "sap-badge-warning"}`}>{f.severity}</span></td>
                        <td><span className={`sap-badge ${badgeClass(f.investigation_status)}`}>{f.investigation_status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {selectedFinding && (
              <form onSubmit={saveConsistencyFinding} className="sap-panel sap-pane-detail">
                <div className="sap-panel-hdr">
                  <h2 className="sap-panel-title">Comparison: {selectedFinding.attribute_category}</h2>
                  <span className="sap-badge sap-badge-neutral">{selectedFinding.id}</span>
                </div>
                <div className="sap-panel-body sap-pane-scroll">
                  <div className="sap-vstack">
                    <div className="sap-grid-2">
                      <div style={{ border: "1px solid #E2E8F0", padding: 10, borderRadius: 6, background: "#F8FAFC" }}>
                        <strong style={{ color: "#1B365D", fontSize: 12 }}>{selectedFinding.doc_a_title}</strong>
                        <div style={{ fontSize: 11, color: "#556B82", marginBottom: 4 }}>{selectedFinding.doc_a_ref}</div>
                        <div style={{ fontSize: 12.5 }}>{selectedFinding.doc_a_value}</div>
                      </div>
                      <div style={{ border: "1px solid #FCD34D", padding: 10, borderRadius: 6, background: "#FFFBEB" }}>
                        <strong style={{ color: "#92400E", fontSize: 12 }}>{selectedFinding.doc_b_title}</strong>
                        <div style={{ fontSize: 11, color: "#556B82", marginBottom: 4 }}>{selectedFinding.doc_b_ref}</div>
                        <div style={{ fontSize: 12.5 }}>{selectedFinding.doc_b_value}</div>
                      </div>
                    </div>
                    <div style={{ fontSize: 12.5 }}><strong>Analysis:</strong> {selectedFinding.ai_explanation}</div>
                    <FormField label="Investigation Status" required={canReview} hint="Select Resolved once conflicting specification values match.">
                      <select className="sap-select" disabled={!canReview} value={conStatus} onChange={(e) => setConStatus(e.target.value)}>
                        {["Open Finding", "Under Investigation", "CAPA / Document Revision Raised", "Resolved — Verified Compatible"].map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                    </FormField>
                    <FormField label="Resolution Notes" hint="CAPA reference or alignment summary.">
                      <textarea className="sap-textarea" style={{ minHeight: 54 }} readOnly={!canReview} value={conNotes} onChange={(e) => setConNotes(e.target.value)} />
                    </FormField>
                  </div>
                </div>
                {canReview && (
                  <div className="sap-pane-footer">
                    <button type="submit" className="sap-btn sap-btn-primary">Save Resolution</button>
                    <button
                      type="button"
                      className="sap-btn sap-btn-danger"
                      onClick={async () => {
                        if (!selectedFinding || !window.confirm(`Delete discrepancy finding '${selectedFinding.id}'?`)) return;
                        try {
                          await apiFetch(`/api/consistency/${selectedFinding.id}`, { method: "DELETE" });
                          pushToast("success", `Deleted ${selectedFinding.id}.`);
                          await loadAll();
                        } catch (err: any) {
                          pushToast("error", err.message);
                        }
                      }}
                    >
                      <Trash2 size={13} /> Delete
                    </button>
                  </div>
                )}
              </form>
            )}
          </div>
        </>
      )}
    </div>
  );
}

export default function EvidencePage() {
  return (
    <Suspense fallback={<div className="sap-panel"><div className="sap-panel-body">Loading...</div></div>}>
      <EvidenceInner />
    </Suspense>
  );
}
