"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FolderPlus } from "lucide-react";
import { apiFetch, downloadBinary } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

export default function CtdWorkspacePage() {
  const { orgId, can, pushToast } = useSession();
  const [dossiers, setDossiers] = useState<any[]>([]);
  const [jurisdictions, setJurisdictions] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [detail, setDetail] = useState<any>(null);
  const [expandedMods, setExpandedMods] = useState<Record<number, boolean>>({ 1: true, 2: true, 3: true, 4: true, 5: true });
  const [editSec, setEditSec] = useState<any>(null);
  const [secStatus, setSecStatus] = useState("Available");
  const [secComment, setSecComment] = useState("");
  const [attachDocId, setAttachDocId] = useState("");

  const loadList = useCallback(async () => {
    const res = await apiFetch<any>("/api/ctd/dossiers");
    setDossiers(res.dossiers || []);
    setJurisdictions(res.jurisdictions || []);
    if (res.dossiers?.length && (!selectedId || !res.dossiers.some((d: any) => d.id === selectedId))) {
      setSelectedId(res.dossiers[0].id);
    }
  }, [selectedId]);

  const loadDetail = useCallback(async (did: string) => {
    if (!did) return;
    const d = await apiFetch<any>(`/api/ctd/dossiers/${did}`);
    setDetail(d);
    if (d.sections?.length) {
      setEditSec(d.sections[0]);
      setSecStatus(d.sections[0].completeness_status);
      setSecComment(d.sections[0].reviewer_comment || "");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (selectedId) loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  const changeJurisdiction = async (jurId: string) => {
    if (!selectedId) return;
    try {
      await apiFetch(`/api/ctd/dossiers/${selectedId}/jurisdiction?jurisdiction_id=${encodeURIComponent(jurId)}`, { method: "POST" });
      pushToast("success", "Regional Module 1 updated.");
      await loadList();
      await loadDetail(selectedId);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const saveSection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editSec) return;
    try {
      await apiFetch(`/api/ctd/sections/${editSec.id}`, {
        method: "PATCH",
        body: JSON.stringify({ completeness_status: secStatus, reviewer_comment: secComment, attach_document_id: attachDocId || null }),
      });
      pushToast("success", `Saved CTD section ${editSec.section_code}.`);
      setAttachDocId("");
      await loadDetail(selectedId);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const sections = detail?.sections || [];
  const linkedDocs = detail?.linked_documents || [];

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb">
            <span>RA π</span> <span>/</span> <strong>CTD Dossier</strong>
          </div>
          <h1 className="sap-page-title">CTD Dossier</h1>
          <p className="sap-page-desc">Modules 1–5 hierarchy, regional Module 1 setup, and dossier index export.</p>
        </div>
        {detail?.dossier && (
          <button
            type="button"
            className="sap-btn sap-btn-primary"
            onClick={() => downloadBinary(`/api/ctd/dossiers/${detail.dossier.id}/export-index`, `${detail.dossier.dossier_code}-Index.xlsx`)}
          >
            <Download size={14} /> Export Index (.xlsx)
          </button>
        )}
      </div>

      <SectionHint text="Expand modules on the left and click any CTD section to link controlled documents or update review status." />

      {dossiers.length === 0 ? (
        <section className="sap-panel">
          <div className="sap-empty-state">
            <strong>No CTD dossiers initialized yet</strong>
            <p>Register a product inside Product Registry to automatically generate its regional Module 1 and Modules 2–5 dossier hierarchy.</p>
          </div>
        </section>
      ) : (
        <>
      <section className="sap-panel">
        <div className="sap-panel-body" style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 10, alignItems: "end" }}>
          <div>
            <label className="sap-label">Active Dossier</label>
            <select className="sap-select" value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
              {dossiers.map((d) => (
                <option key={d.id} value={d.id}>{d.dossier_code} — {d.product_name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="sap-label">Regional Module 1 Profile</label>
            {can("product:write") ? (
              <select
                className="sap-select"
                value={detail?.dossier?.jurisdiction_id || "JUR-IN"}
                onChange={(e) => changeJurisdiction(e.target.value)}
              >
                {jurisdictions.map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}
              </select>
            ) : (
              <div style={{ padding: "6px 10px", background: "#F8FAFC", border: "1px solid #D9DCE0", borderRadius: 4, fontSize: 12.5, fontWeight: 600, color: "#1B365D" }}>
                {detail?.dossier?.jurisdiction_name || "India — CDSCO"}
              </div>
            )}
          </div>
          <div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 6 }}>
              <span className="sap-badge sap-badge-info">Sections: {sections.length}</span>
              <span className="sap-badge sap-badge-positive">Available: {sections.filter((s: any) => s.completeness_status === "Available").length}</span>
              <span className="sap-badge sap-badge-negative">Missing: {sections.filter((s: any) => s.completeness_status === "Missing").length}</span>
            </div>
            <div style={{ height: 6, background: "#E2E8F0", borderRadius: 3, overflow: "hidden" }}>
              <div style={{ height: "100%", width: `${sections.length ? Math.round((sections.filter((s: any) => s.completeness_status === "Available").length / sections.length) * 100) : 0}%`, background: "#107E3E", transition: "width 0.2s" }} />
            </div>
          </div>
        </div>
      </section>

      <div className="sap-workbench">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title">Module Hierarchy</h2>
          </div>
          <div className="sap-panel-body sap-pane-scroll">
            <div className="sap-vstack">
              {[1, 2, 3, 4, 5].map((mod) => {
                const modSecs = sections.filter((s: any) => s.module_number === mod);
                const modTitles: Record<number, string> = {
                  1: `Module 1 — Regional (${detail?.dossier?.jurisdiction_name || "National"})`,
                  2: "Module 2 — Summaries",
                  3: "Module 3 — Quality",
                  4: "Module 4 — Nonclinical",
                  5: "Module 5 — Clinical",
                };
                return (
                  <div key={mod} style={{ border: "1px solid #E2E8F0", borderRadius: 6, background: "#FFFFFF" }}>
                    <button
                      type="button"
                      style={{ width: "100%", padding: "9px 12px", background: "#F8FAFC", border: "none", borderBottom: expandedMods[mod] ? "1px solid #E2E8F0" : "none", display: "flex", justifyContent: "space-between", alignItems: "center", fontWeight: 600, fontSize: 12.5, color: "#1B365D", cursor: "pointer", borderRadius: expandedMods[mod] ? "6px 6px 0 0" : 6 }}
                      onClick={() => setExpandedMods((m) => ({ ...m, [mod]: !m[mod] }))}
                    >
                      <span>{modTitles[mod]}</span>
                      <span className="sap-badge sap-badge-neutral">{modSecs.length}</span>
                    </button>
                    {expandedMods[mod] && (
                      <table className="sap-table">
                        <tbody>
                          {modSecs.map((s: any) => {
                            const sDocs = linkedDocs.filter((d: any) => d.ctd_section_id === s.id);
                            return (
                              <tr
                                key={s.id}
                                className={editSec?.id === s.id ? "selected" : ""}
                                style={{ cursor: "pointer" }}
                                onClick={() => { setEditSec(s); setSecStatus(s.completeness_status); setSecComment(s.reviewer_comment || ""); }}
                              >
                                <td>
                                  <div style={{ fontWeight: 500, color: "#1D2D3E" }}>{s.section_title}</div>
                                  {sDocs.length > 0 && <div style={{ fontSize: 11.5, color: "#0A6ED1", marginTop: 2 }}>Linked: {sDocs.map((x: any) => `${x.filename} (${x.current_version})`).join(", ")}</div>}
                                </td>
                                <td style={{ textAlign: "right", width: 105, whiteSpace: "nowrap" }}>
                                  <span className={`sap-badge ${s.completeness_status === "Available" ? "sap-badge-positive" : s.completeness_status === "Missing" ? "sap-badge-negative" : "sap-badge-warning"}`}>
                                    {s.completeness_status}
                                  </span>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </section>

        {editSec && (
          <form onSubmit={saveSection} className="sap-panel sap-pane-detail">
            <div className="sap-panel-hdr">
              <h2 className="sap-panel-title">Section Inspection</h2>
              <span className="sap-badge sap-badge-neutral">{editSec.is_regional_m1 ? "Regional M1" : "ICH Common"}</span>
            </div>
            <div className="sap-panel-body sap-pane-scroll">
              <div className="sap-vstack">
                <div className="sap-form-section">
                  <div className="sap-label">Active CTD Section</div>
                  <div style={{ fontWeight: 600, color: "#1B365D", fontSize: 13 }}>{editSec.section_title}</div>
                </div>
                <FormField label="Completeness Status" required={can("evidence:review")} hint="Available marks section ready for index export; Missing flags dossier gaps.">
                  <select className="sap-select" disabled={!can("evidence:review")} value={secStatus} onChange={(e) => setSecStatus(e.target.value)}>
                    {["Available", "Needs Review", "Missing", "Not Applicable"].map((st) => <option key={st} value={st}>{st}</option>)}
                  </select>
                </FormField>
                {can("evidence:review") && (
                  <FormField label="Link Repository Document" hint="Associates an uploaded or seeded document directly with this section.">
                    <select className="sap-select" value={attachDocId} onChange={(e) => setAttachDocId(e.target.value)}>
                      <option value="">-- Optional: Link Existing Document --</option>
                      {(detail?.available_documents || []).map((d: any) => <option key={d.id} value={d.id}>{d.title} ({d.current_version})</option>)}
                    </select>
                  </FormField>
                )}
                <FormField label="Reviewer Comments" hint="Optional verification notes saved into exported CTD Index.">
                  <textarea className="sap-textarea" readOnly={!can("evidence:review")} value={secComment} onChange={(e) => setSecComment(e.target.value)} />
                </FormField>
              </div>
            </div>
            {can("evidence:review") && (
              <div className="sap-pane-footer">
                <button type="submit" className="sap-btn sap-btn-primary">
                  Save Section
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
