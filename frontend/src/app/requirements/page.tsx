"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, Edit, HelpCircle, RotateCcw, Sparkles, Trash2, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const REQ_CATEGORIES = [
  "Mandatory Requirement",
  "Recommended Practice",
  "Conditional Requirement",
  "Product-Specific Requirement",
  "Market-Specific Requirement",
  "Submission-Related Requirement",
  "Effective Date",
  "Exception",
  "Supporting Documentation Requirement",
];

export default function RequirementsPage() {
  const { orgId, can, pushToast } = useSession();
  const [reqs, setReqs] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);

  const [filterDisc, setFilterDisc] = useState("");
  const [filterStatus, setFilterStatus] = useState("");

  const [extractDocId, setExtractDocId] = useState("");
  const [extractProdId, setExtractProdId] = useState("");
  const [rawText, setRawText] = useState("");
  const [extracting, setExtracting] = useState(false);

  const [editText, setEditText] = useState("");
  const [editDisc, setEditDisc] = useState("");
  const [editCtd, setEditCtd] = useState("");
  const [editCat, setEditCat] = useState("");
  const [comments, setComments] = useState("");
  const [showExtract, setShowExtract] = useState(false);

  const loadReqs = useCallback(async () => {
    try {
      const qs = new URLSearchParams();
      if (filterDisc) qs.set("discipline", filterDisc);
      if (filterStatus) qs.set("status", filterStatus);
      const res = await apiFetch<any>(`/api/requirements?${qs.toString()}`);
      setReqs(res.requirements || []);
      setProducts(res.products || []);
      setDocs(res.documents || []);
      if (res.products?.length && !extractProdId) setExtractProdId(res.products[0].id);
      if (res.documents?.length && !extractDocId) setExtractDocId(res.documents[0].id);
      if (res.requirements?.length) {
        const match = res.requirements.find((r: any) => r.id === selected?.id) || res.requirements[0];
        setSelected(match);
        setEditText(match.requirement_text);
        setEditDisc(match.discipline);
        setEditCtd(match.suggested_ctd_module);
        setEditCat(match.requirement_category);
        setComments(match.reviewer_comments || "");
      } else {
        setSelected(null);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  }, [filterDisc, filterStatus, extractDocId, extractProdId, selected?.id, pushToast]);

  useEffect(() => {
    loadReqs();
  }, [orgId, filterDisc, filterStatus]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleExtract = async (e: React.FormEvent) => {
    e.preventDefault();
    setExtracting(true);
    try {
      const res = await apiFetch<any>("/api/requirements/extract", {
        method: "POST",
        body: JSON.stringify({
          document_id: rawText.trim() ? null : extractDocId || null,
          product_id: extractProdId || null,
          source_name: rawText.trim() ? "Manual Regulatory Excerpt" : "Repository Document",
          raw_text: rawText.trim(),
        }),
      });
      pushToast("success", `Extracted ${res.extracted_count} candidate requirement(s) for review.`);
      setRawText("");
      await loadReqs();
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setExtracting(false);
    }
  };

  const submitDecision = async (action: string) => {
    if (!selected) return;
    try {
      await apiFetch(`/api/requirements/${selected.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          action,
          requirement_text: editText,
          discipline: editDisc,
          suggested_ctd_module: editCtd,
          requirement_category: editCat,
          reviewer_comments: comments,
        }),
      });
      pushToast("success", `Updated ${selected.id}: ${action}.`);
      await loadReqs();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const canReview = can("requirement:review");
  const pendingCount = reqs.filter((r) => r.review_status === "Pending Review").length;
  const acceptedCount = reqs.filter((r) => r.review_status === "Accepted").length;

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>Requirements</strong></div>
          <h1 className="sap-page-title">Requirements</h1>
          <p className="sap-page-desc">
            Verify regulatory obligations, CTD mappings, and reviewer decisions.
          </p>
        </div>
        <div className="sap-btn-wrap" style={{ alignItems: "center" }}>
          <span className="sap-badge sap-badge-positive">Accepted: {acceptedCount}</span>
          <span className="sap-badge sap-badge-warning">Pending: {pendingCount}</span>
          {can("ai:use") && (
            <button type="button" className={`sap-btn ${showExtract ? "" : "sap-btn-primary"}`} onClick={() => setShowExtract((s) => !s)}>
              <Sparkles size={13} /> {showExtract ? "Close Extractor" : "Extract Obligations"}
            </button>
          )}
        </div>
      </div>

      <SectionHint text="Select an obligation on the left to verify its regulatory mapping. Review action buttons stay pinned below." />

      {can("ai:use") && showExtract && (
        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title"><Sparkles size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Extract Regulatory Obligations</h2>
          </div>
          <form onSubmit={handleExtract} className="sap-panel-body">
            <div className="sap-vstack">
              <div className="sap-form-section">
                <div className="sap-form-grid">
                  <FormField label="Document Source" hint="Selected repository document when no excerpt text is pasted.">
                    <select className="sap-select" value={extractDocId} onChange={(e) => setExtractDocId(e.target.value)}>
                      {docs.map((d) => <option key={d.id} value={d.id}>{d.filename} ({d.ctd_module})</option>)}
                    </select>
                  </FormField>
                  <FormField label="Target Product">
                    <select className="sap-select" value={extractProdId} onChange={(e) => setExtractProdId(e.target.value)}>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Custom Regulatory Excerpt" fullWidth hint="Optional: paste regulatory clauses here to extract instead of reading a repository file.">
                    <textarea className="sap-textarea" style={{ minHeight: 60 }} placeholder="e.g. Finished product assay shall remain between 95.0% and 105.0%..." value={rawText} onChange={(e) => setRawText(e.target.value)} />
                  </FormField>
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="sap-btn" onClick={() => setShowExtract(false)}>Cancel</button>
                <button type="submit" className="sap-btn sap-btn-primary" disabled={extracting}>
                  <Sparkles size={13} /> {extracting ? "Extracting..." : "Extract Requirements"}
                </button>
              </div>
            </div>
          </form>
        </section>
      )}

      <div className="sap-workbench">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title">Obligations ({reqs.length})</h2>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <select className="sap-select" style={{ width: 120, height: 28 }} value={filterDisc} onChange={(e) => setFilterDisc(e.target.value)}>
                <option value="">All Disciplines</option>
                {["Quality/CMC", "Clinical", "Non-clinical", "Labelling", "GMP", "Needs review"].map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
              <select className="sap-select" style={{ width: 130, height: 28 }} value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
                <option value="">All States</option>
                {["Accepted", "Pending Review", "Edited", "Rejected", "Uncertain", "Reassessment Requested"].map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>
          <div className="sap-pane-scroll">
            <table className="sap-table">
              <thead><tr><th>ID &amp; Source</th><th>Category / Discipline</th><th>CTD</th><th>Status</th></tr></thead>
              <tbody>
                {reqs.length === 0 ? (
                  <tr>
                    <td colSpan={4}>
                      <div className="sap-empty-state">
                        <strong>No requirements extracted yet</strong>
                        <p>Click Extract Obligations above to parse rules from an uploaded document or regulatory excerpt.</p>
                      </div>
                    </td>
                  </tr>
                ) : reqs.map((r) => (
                  <tr
                    key={r.id}
                    className={selected?.id === r.id ? "selected" : ""}
                    style={{ cursor: "pointer" }}
                    onClick={() => { setSelected(r); setEditText(r.requirement_text); setEditDisc(r.discipline); setEditCtd(r.suggested_ctd_module); setEditCat(r.requirement_category); setComments(r.reviewer_comments || ""); }}
                  >
                    <td>
                      <strong>{r.id}</strong>{" "}
                      {r.ai_generated ? <span className="sap-badge sap-badge-info">AI Assisted</span> : null}
                      <div style={{ fontSize: 11.5, color: "#556B82", marginTop: 2 }}>{r.source_doc_name} ({r.original_section}, {r.page_ref})</div>
                    </td>
                    <td>{r.requirement_category}<br /><small>{r.discipline}</small></td>
                    <td>{r.suggested_ctd_module}</td>
                    <td>
                      <span className={`sap-badge ${r.review_status === "Accepted" ? "sap-badge-positive" : r.review_status === "Rejected" ? "sap-badge-negative" : "sap-badge-warning"}`}>
                        {r.review_status}
                      </span>
                    </td>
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
                <h2 className="sap-panel-title">Verification: {selected.id}</h2>
                <small style={{ color: "#556B82" }}>{selected.authority_name} · {selected.original_section} ({selected.page_ref})</small>
              </div>
              <span className={`sap-badge ${selected.review_status === "Accepted" ? "sap-badge-positive" : selected.review_status === "Rejected" ? "sap-badge-negative" : "sap-badge-warning"}`}>{selected.review_status}</span>
            </div>
            <div className="sap-panel-body sap-pane-scroll">
              <div className="sap-vstack">
                <div className="sap-form-section" style={{ fontSize: 12.5 }}>
                  <strong>Applicability:</strong> {selected.applicability_explanation}
                  {selected.effective_date && <div><strong>Effective:</strong> {selected.effective_date}</div>}
                  {selected.exceptions_note && <div><strong>Exceptions:</strong> {selected.exceptions_note}</div>}
                </div>

                <FormField label="Requirement Statement" required={canReview} hint="Edit wording if ambiguous before accepting.">
                  <textarea className="sap-textarea" style={{ minHeight: 84 }} readOnly={!canReview} value={editText} onChange={(e) => setEditText(e.target.value)} />
                </FormField>

                <div className="sap-form-grid">
                  <FormField label="Category">
                    <select className="sap-select" disabled={!canReview} value={editCat} onChange={(e) => setEditCat(e.target.value)}>
                      {REQ_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Discipline">
                    <select className="sap-select" disabled={!canReview} value={editDisc} onChange={(e) => setEditDisc(e.target.value)}>
                      {["Quality/CMC", "Clinical", "Non-clinical", "Labelling", "GMP", "Needs review"].map((d) => <option key={d} value={d}>{d}</option>)}
                    </select>
                  </FormField>
                </div>

                <FormField label="Suggested CTD Module">
                  <select className="sap-select" disabled={!canReview} value={editCtd} onChange={(e) => setEditCtd(e.target.value)}>
                    {["Module 1", "Module 2", "Module 3", "Module 4", "Module 5", "Needs review"].map((m) => <option key={m} value={m}>{m}</option>)}
                  </select>
                </FormField>

                <FormField label="Reviewer Comments" hint="Recorded permanently into review history.">
                  <textarea className="sap-textarea" style={{ minHeight: 54 }} readOnly={!canReview} value={comments} onChange={(e) => setComments(e.target.value)} />
                </FormField>
              </div>
            </div>

            {canReview && (
              <div className="sap-pane-footer">
                <button type="button" className="sap-btn sap-btn-primary" onClick={() => submitDecision("Accepted")}><Check size={13} /> Accept</button>
                <button type="button" className="sap-btn" onClick={() => submitDecision("Edited")}><Edit size={13} /> Save Edits</button>
                <button type="button" className="sap-btn" onClick={() => submitDecision("Uncertain")}><HelpCircle size={13} /> Uncertain</button>
                <button type="button" className="sap-btn" onClick={() => submitDecision("Request Reassessment")}><RotateCcw size={13} /> Reassess</button>
                <button type="button" className="sap-btn" style={{ color: "#BB0000" }} onClick={() => submitDecision("Rejected")}><XCircle size={13} /> Reject</button>
                <button
                  type="button"
                  className="sap-btn sap-btn-danger"
                  onClick={async () => {
                    if (!selected || !window.confirm(`Delete requirement '${selected.id}'?`)) return;
                    try {
                      await apiFetch(`/api/requirements/${selected.id}`, { method: "DELETE" });
                      pushToast("success", `Deleted ${selected.id}.`);
                      await loadReqs();
                    } catch (err: any) {
                      pushToast("error", err.message);
                    }
                  }}
                >
                  <Trash2 size={13} /> Delete
                </button>
              </div>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
