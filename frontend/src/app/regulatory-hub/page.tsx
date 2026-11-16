"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ExternalLink, GitCompareArrows, Plus, RefreshCw, Sparkles, Trash2, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

export default function RegulatoryHubPage() {
  const { orgId, can, pushToast } = useSession();
  const [authorities, setAuthorities] = useState<any[]>([]);
  const [publications, setPublications] = useState<any[]>([]);
  const [comparisons, setComparisons] = useState<any[]>([]);
  const [selectedAuth, setSelectedAuth] = useState<any>(null);
  const [selectedPubDetail, setSelectedPubDetail] = useState<any>(null);
  const [linkChecks, setLinkChecks] = useState<any>(null);
  const [busyAction, setBusyAction] = useState("");
  const [summaryResult, setSummaryResult] = useState<any>(null);
  const [importOpen, setImportOpen] = useState(false);

  const [impForm, setImpForm] = useState({
    authority_id: "AUTH-CDSCO",
    title: "Oral Solid Stability & Impurity Update",
    document_number: "COMP-2026-04",
    jurisdiction: "India",
    previous_version_label: "v1.0",
    previous_version_text: "Real-time stability tested at 30C/65%RH for 12 months. Specified related impurity NMT 0.15%.",
    updated_version_label: "v2.0",
    updated_version_text: "Real-time stability must use Zone IVb 30C/75%RH for 12 months plus 6 months accelerated 40C/75%RH. Specified impurity tightened to NMT 0.05%. Step 1 Nitrosamine risk assessment required.",
  });

  const loadHub = useCallback(async () => {
    try {
      const res = await apiFetch<any>("/api/regulatory/authorities");
      setAuthorities(res.authorities || []);
      setPublications(res.publications || []);
      setComparisons(res.comparisons || []);
      if (res.authorities?.length && !selectedAuth) {
        setSelectedAuth(res.authorities[0]);
      }
      if (res.publications?.length) {
        const pd = await apiFetch<any>(`/api/regulatory/publications/${res.publications[0].id}`);
        setSelectedPubDetail(pd);
      } else {
        setSelectedPubDetail(null);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  }, [pushToast]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadHub();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  const openPublication = async (pubId: string) => {
    setSummaryResult(null);
    const pd = await apiFetch<any>(`/api/regulatory/publications/${pubId}`);
    setSelectedPubDetail(pd);
  };

  const runLivePortalCheck = async () => {
    setBusyAction("links");
    try {
      const res = await apiFetch<any>("/api/regulatory/check-sources", { method: "POST" });
      setLinkChecks(res);
      pushToast("success", `Verified ${res.reachable_count} of ${res.total_sources} official links.`);
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusyAction("");
    }
  };

  const runChangeDetection = async (pubId: string) => {
    setBusyAction("compare");
    try {
      const res = await apiFetch<any>(`/api/regulatory/publications/${pubId}/compare`, { method: "POST" });
      pushToast("success", `Change detection completed (${res.meta.execution_mode}).`);
      await openPublication(pubId);
      await loadHub();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusyAction("");
    }
  };

  const runSummarize = async (pubId: string) => {
    setBusyAction("summarize");
    try {
      const res = await apiFetch<any>(`/api/regulatory/publications/${pubId}/summarize`, { method: "POST" });
      setSummaryResult(res);
      pushToast("success", "Summary generated.");
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setBusyAction("");
    }
  };

  const submitImport = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<any>("/api/regulatory/publications/import", { method: "POST", body: JSON.stringify(impForm) });
      pushToast("success", "Imported publication versions.");
      setImportOpen(false);
      await loadHub();
      await openPublication(res.id);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const activeCmp = selectedPubDetail?.comparisons?.[0] || comparisons[0];
  const parseList = (raw: string | undefined) => {
    try {
      return JSON.parse(raw || "[]") as string[];
    } catch {
      return [];
    }
  };

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb">
            <span>RA π</span> <span>/</span> <strong>Regulatory Intelligence</strong>
          </div>
          <h1 className="sap-page-title">Regulatory Intelligence</h1>
          <p className="sap-page-desc">Authorities, regulatory documents, and clause comparison.</p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="sap-btn" disabled={busyAction === "links"} onClick={runLivePortalCheck}>
            <RefreshCw size={13} /> {busyAction === "links" ? "Checking..." : "Verify Official Links"}
          </button>
          {can("document:write") && (
            <button type="button" className="sap-btn sap-btn-primary" onClick={() => setImportOpen(true)}>
              <Plus size={14} /> Import Document
            </button>
          )}
        </div>
      </div>

      <SectionHint text="Select a health authority or click Compare on any guidance publication to view added, removed, and modified clauses." />

      <div className="sap-split">
        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title">Regulatory Authorities</h2>
          </div>
          <div className="sap-table-wrap">
            <table className="sap-table">
              <thead><tr><th>Code</th><th>Authority &amp; Jurisdiction</th><th>Status</th></tr></thead>
              <tbody>
                {authorities.map((a) => (
                  <tr
                    key={a.id}
                    className={selectedAuth?.id === a.id ? "selected" : ""}
                    style={{ cursor: "pointer" }}
                    onClick={() => setSelectedAuth(a)}
                  >
                    <td><strong>{a.code}</strong></td>
                    <td>{a.name}<br /><small style={{ color: "#556B82" }}>{a.jurisdiction}</small></td>
                    <td><span className="sap-badge sap-badge-info">Reference Link</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title">{selectedAuth ? `${selectedAuth.name} (${selectedAuth.code})` : "Select Authority"}</h2>
            {selectedAuth && (
              <a href={selectedAuth.official_website} target="_blank" rel="noreferrer" className="sap-btn sap-btn-sm">
                Official Portal <ExternalLink size={12} />
              </a>
            )}
          </div>
          {selectedAuth && (
            <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <span className="sap-badge sap-badge-neutral">{selectedAuth.jurisdiction}</span>
                <span className="sap-badge sap-badge-positive">Indexed: {selectedAuth.latest_indexed_update}</span>
              </div>
              <p style={{ margin: 0 }}>{selectedAuth.notes}</p>
              <div>
                <div className="sap-label">Document Categories</div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {parseList(selectedAuth.document_categories_json).map((c) => (
                    <span key={c} className="sap-badge sap-badge-info">{c}</span>
                  ))}
                </div>
              </div>
              {linkChecks?.results && (
                <div style={{ background: "#F9FAFB", border: "1px solid #D9DCE0", padding: 10, borderRadius: 4, fontSize: 12 }}>
                  <strong>Portal Verification ({linkChecks.checked_at}): {linkChecks.reachable_count}/{linkChecks.total_sources} Reachable</strong>
                  <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 3 }}>
                    {(linkChecks.results || []).map((r: any) => (
                      <div key={r.id || r.source}>
                        <span>{r.source}: </span>
                        <strong style={{ color: r.reachable ? "#107E3E" : "#B45309" }}>{r.status_label || r.status}</strong>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="sap-panel">
        <div className="sap-panel-hdr">
          <h2 className="sap-panel-title">Publications &amp; Comparative Scenarios ({publications.length})</h2>
        </div>
        <div className="sap-table-wrap">
          <table className="sap-table">
            <thead>
              <tr>
                <th>Doc No.</th>
                <th>Publication Title</th>
                <th>Jurisdiction</th>
                <th>Version</th>
                <th>Source Classification</th>
                {can("ai:use") && <th>Action</th>}
              </tr>
            </thead>
            <tbody>
              {publications.map((pub) => (
                <tr
                  key={pub.id}
                  className={selectedPubDetail?.publication?.id === pub.id ? "selected" : ""}
                  onClick={() => openPublication(pub.id)}
                  style={{ cursor: "pointer" }}
                >
                  <td><strong>{pub.document_number}</strong></td>
                  <td>{pub.title}<br /><small style={{ color: "#556B82" }}>Published: {pub.publication_date} · Effective: {pub.effective_date || "—"}</small></td>
                  <td>{pub.jurisdiction}</td>
                  <td>{pub.current_version}</td>
                  <td>
                    <span className={`sap-badge ${pub.source_classification.includes("Non-Official") || pub.source_classification.includes("Scenario") ? "sap-badge-demo" : "sap-badge-info"}`}>
                      {pub.source_classification}
                    </span>
                  </td>
                  {can("ai:use") && (
                    <td style={{ whiteSpace: "nowrap" }}>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          type="button"
                          className="sap-btn sap-btn-sm sap-btn-primary"
                          disabled={busyAction === "compare"}
                          onClick={(e) => { e.stopPropagation(); openPublication(pub.id).then(() => runChangeDetection(pub.id)); }}
                        >
                          <GitCompareArrows size={12} /> Compare
                        </button>
                        {can("document:write") && (
                          <button
                            type="button"
                            className="sap-btn sap-btn-sm sap-btn-danger"
                            onClick={async (e) => {
                              e.stopPropagation();
                              if (!window.confirm(`Delete regulatory publication '${pub.title}'?`)) return;
                              try {
                                await apiFetch(`/api/regulatory/publications/${pub.id}`, { method: "DELETE" });
                                pushToast("success", `Deleted '${pub.title}'.`);
                                await loadHub();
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
      </section>

      {selectedPubDetail && (
        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <div>
              <h2 className="sap-panel-title">Version Comparison: {selectedPubDetail.publication.title}</h2>
              <small style={{ color: "#556B82" }}>{selectedPubDetail.publication.verification_status}</small>
            </div>
            {can("ai:use") && (
              <div style={{ display: "flex", gap: 8 }}>
                <button type="button" className="sap-btn sap-btn-sm" disabled={busyAction === "summarize"} onClick={() => runSummarize(selectedPubDetail.publication.id)}>
                  <Sparkles size={12} /> {busyAction === "summarize" ? "Summarizing..." : "Summarize"}
                </button>
                <button type="button" className="sap-btn sap-btn-sm sap-btn-navy" disabled={busyAction === "compare"} onClick={() => runChangeDetection(selectedPubDetail.publication.id)}>
                  <GitCompareArrows size={12} /> {busyAction === "compare" ? "Comparing..." : "Run Change Detection"}
                </button>
              </div>
            )}
          </div>

          <div className="sap-panel-body" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {summaryResult && (
              <div style={{ background: "#F0F7FF", border: "1px solid #BFDBFE", padding: 12, borderRadius: 4 }}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                  <strong style={{ color: "#1B365D" }}>Summary</strong>
                  <span className="sap-badge sap-badge-info">{summaryResult.meta.execution_mode}</span>
                </div>
                <p style={{ margin: "4px 0" }}>{summaryResult.summary.executive_summary}</p>
                <small style={{ color: "#556B82" }}>{summaryResult.summary.uncertainty_note}</small>
              </div>
            )}

            <div className="sap-grid-2">
              {selectedPubDetail.versions.map((v: any) => (
                <div key={v.id} style={{ border: "1px solid #D9DCE0", borderRadius: 4, padding: 12, background: v.is_current ? "#F8FAFC" : "#FFFFFF" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                    <strong>{v.version_label}</strong>
                    <span className={`sap-badge ${v.is_current ? "sap-badge-positive" : "sap-badge-neutral"}`}>{v.is_current ? "Updated" : "Previous"}</span>
                  </div>
                  <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: 12.5 }}>{v.full_text}</pre>
                </div>
              ))}
            </div>

            {activeCmp && (
              <div style={{ border: "1px solid #D9DCE0", borderRadius: 4, padding: 12, background: "#FFFFFF" }}>
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 8 }}>
                  <strong style={{ color: "#1B365D" }}>Clause Diff ({activeCmp.previous_version} → {activeCmp.updated_version})</strong>
                  <span className="sap-badge sap-badge-warning">{activeCmp.review_status}</span>
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 10, marginBottom: 8 }}>
                  <div style={{ background: "#F1FDF5", border: "1px solid #BCE3C9", padding: 10, borderRadius: 4 }}>
                    <strong style={{ color: "#107E3E", fontSize: 12 }}>Added Content</strong>
                    <ul style={{ margin: "6px 0 0", paddingLeft: 16, fontSize: 12 }}>
                      {parseList(activeCmp.added_clauses_json).map((c, idx) => <li key={idx}>{c}</li>)}
                    </ul>
                  </div>
                  <div style={{ background: "#FFF4F4", border: "1px solid #F5C2C2", padding: 10, borderRadius: 4 }}>
                    <strong style={{ color: "#BB0000", fontSize: 12 }}>Removed Content</strong>
                    <ul style={{ margin: "6px 0 0", paddingLeft: 16, fontSize: 12 }}>
                      {parseList(activeCmp.removed_clauses_json).map((c, idx) => <li key={idx}>{c}</li>)}
                    </ul>
                  </div>
                  <div style={{ background: "#FFFBEB", border: "1px solid #FCD34D", padding: 10, borderRadius: 4 }}>
                    <strong style={{ color: "#B45309", fontSize: 12 }}>Modified Provisions</strong>
                    <ul style={{ margin: "6px 0 0", paddingLeft: 16, fontSize: 12 }}>
                      {parseList(activeCmp.modified_clauses_json).map((c, idx) => <li key={idx}>{c}</li>)}
                    </ul>
                  </div>
                </div>
                <div style={{ fontSize: 12.5 }}>
                  <strong>Impact Explanation:</strong> {activeCmp.impact_explanation}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {importOpen && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true">
          <div className="sap-modal" style={{ maxWidth: 660 }}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">Import Comparative Document</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setImportOpen(false)}><X size={13} /></button>
            </div>
            <form onSubmit={submitImport} className="sap-panel-body" style={{ overflowY: "auto" }}>
              <div className="sap-vstack">
                <div className="sap-form-section">
                  <h3 className="sap-form-section-title">1. Publication Metadata</h3>
                  <div className="sap-form-grid">
                    <FormField label="Authority">
                      <select className="sap-select" value={impForm.authority_id} onChange={(e) => setImpForm({ ...impForm, authority_id: e.target.value })}>
                        {authorities.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.code})</option>)}
                      </select>
                    </FormField>
                    <FormField label="Document Number" required hint="e.g. COMP-2026-04">
                      <input required className="sap-input" value={impForm.document_number} onChange={(e) => setImpForm({ ...impForm, document_number: e.target.value })} />
                    </FormField>
                    <FormField label="Title" required fullWidth>
                      <input required className="sap-input" value={impForm.title} onChange={(e) => setImpForm({ ...impForm, title: e.target.value })} />
                    </FormField>
                  </div>
                </div>
                <div className="sap-form-section">
                  <h3 className="sap-form-section-title">2. Version Clause Texts (For Automated Diff)</h3>
                  <div className="sap-form-grid">
                    <FormField label="Previous Version Text" hint="Paste baseline clauses line by line.">
                      <textarea className="sap-textarea" style={{ minHeight: 96 }} value={impForm.previous_version_text} onChange={(e) => setImpForm({ ...impForm, previous_version_text: e.target.value })} />
                    </FormField>
                    <FormField label="Updated Version Text" hint="Paste revised clauses to detect changes.">
                      <textarea className="sap-textarea" style={{ minHeight: 96 }} value={impForm.updated_version_text} onChange={(e) => setImpForm({ ...impForm, updated_version_text: e.target.value })} />
                    </FormField>
                  </div>
                </div>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                  <button type="button" className="sap-btn" onClick={() => setImportOpen(false)}>Cancel</button>
                  <button type="submit" className="sap-btn sap-btn-primary">Import &amp; Compare</button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
