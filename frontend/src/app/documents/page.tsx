"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Download, ExternalLink, FileUp, GitBranch, Search, Trash2 } from "lucide-react";
import { apiFetch, resolveApiUrl } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const DOC_TABS = ["Preview", "Pipeline Stages", "Tables", "Versions", "Requirements"];

function DocumentsInner() {
  const sp = useSearchParams();
  const { orgId, can, pushToast } = useSession();

  const [docs, setDocs] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [filterMod, setFilterMod] = useState("");
  const [q, setQ] = useState("");
  const [selectedId, setSelectedId] = useState(sp.get("id") || "");
  const [detail, setDetail] = useState<any>(null);
  const [tabIdx, setTabIdx] = useState(0);

  const [file, setFile] = useState<File | null>(null);
  const [upTitle, setUpTitle] = useState("");
  const [upProd, setUpProd] = useState("");
  const [upMod, setUpMod] = useState("Module 3");
  const [upCat, setUpCat] = useState("Technical Document");
  const [uploading, setUploading] = useState(false);

  const [verFile, setVerFile] = useState<File | null>(null);
  const [verSummary, setVerSummary] = useState("");
  const [showUpload, setShowUpload] = useState(false);
  const [previewMode, setPreviewMode] = useState<"extracted" | "original">("extracted");

  const loadDocs = useCallback(async () => {
    try {
      const qs = new URLSearchParams();
      if (filterMod) qs.set("ctd_module", filterMod);
      if (q) qs.set("q", q);
      const res = await apiFetch<any>(`/api/documents?${qs.toString()}`);
      setDocs(res.documents || []);
      setProducts(res.products || []);
      if (res.products?.length && !upProd) setUpProd(res.products[0].id);
      if (res.documents?.length && (!selectedId || !res.documents.some((d: any) => d.id === selectedId))) {
        setSelectedId(res.documents[0].id);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  }, [filterMod, q, selectedId, upProd, pushToast]);

  useEffect(() => {
    loadDocs();
  }, [orgId, filterMod, q]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!selectedId) return;
    apiFetch<any>(`/api/documents/${selectedId}`).then(setDetail).catch(() => setDetail(null));
  }, [selectedId]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", upTitle || file.name);
      fd.append("product_id", upProd);
      fd.append("ctd_module", upMod);
      fd.append("document_category", upCat);
      const res = await apiFetch<any>("/api/documents/upload", { method: "POST", body: fd });
      pushToast("success", `Processed '${file.name}' (${res.status}).`);
      setFile(null);
      setUpTitle("");
      await loadDocs();
      setSelectedId(res.id);
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleNewVersion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!verFile || !selectedId) return;
    try {
      const fd = new FormData();
      fd.append("file", verFile);
      fd.append("change_summary", verSummary || "Updated revision");
      const res = await apiFetch<any>(`/api/documents/${selectedId}/versions`, { method: "POST", body: fd });
      pushToast("success", `Created ${res.new_version}.`);
      setVerFile(null);
      setVerSummary("");
      await loadDocs();
      const d = await apiFetch<any>(`/api/documents/${selectedId}`);
      setDetail(d);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const handleDeleteDocument = async (docId: string, docTitle: string) => {
    if (!window.confirm(`Delete document '${docTitle}' and all indexed versions?`)) return;
    try {
      await apiFetch(`/api/documents/${docId}`, { method: "DELETE" });
      pushToast("success", `Deleted '${docTitle}'.`);
      if (selectedId === docId) {
        setSelectedId("");
        setDetail(null);
      }
      await loadDocs();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const stages = (() => {
    try { return JSON.parse(detail?.extraction?.pipeline_stages_json || "[]"); } catch { return []; }
  })();
  const tables = (() => {
    try { return JSON.parse(detail?.extraction?.detected_tables_json || "[]"); } catch { return []; }
  })();
  const warnings = (() => {
    try { return JSON.parse(detail?.extraction?.extraction_warnings_json || "[]"); } catch { return []; }
  })();

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb">
            <span>RA π</span> <span>/</span> <strong>Document Repository</strong>
          </div>
          <h1 className="sap-page-title">Document Repository</h1>
          <p className="sap-page-desc">Controlled CMC, clinical, stability, and regulatory dossier files with version tracking.</p>
        </div>
        {can("document:write") && (
          <button type="button" className={`sap-btn ${showUpload ? "" : "sap-btn-primary"}`} onClick={() => setShowUpload((s) => !s)}>
            <FileUp size={14} /> {showUpload ? "Close Upload" : "Upload Document"}
          </button>
        )}
      </div>

      <SectionHint text="Upload pharmaceutical files for text indexing, inline viewing, and clickable links in PDF/Excel reports." />

      {can("document:write") && showUpload && (
        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title"><FileUp size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Upload Document</h2>
            <span className="sap-badge sap-badge-info">Controlled Vault · Versioned</span>
          </div>
          <form onSubmit={handleUpload} className="sap-panel-body">
            <div className="sap-vstack">
              <div className="sap-form-section">
                <div className="sap-form-grid">
                  <FormField label="Document File" required hint="PDF, DOCX, XLSX, CSV, TXT, PNG, JPG · Max 25 MB · SHA-256 verified." fullWidth>
                    <div className="sap-dropzone">
                      <input type="file" accept=".pdf,.docx,.xlsx,.xls,.csv,.txt,.png,.jpg,.jpeg" onChange={(e) => setFile(e.target.files?.[0] || null)} />
                    </div>
                  </FormField>
                  <FormField label="Document Title" hint="Optional display title (defaults to filename).">
                    <input className="sap-input" placeholder="e.g. Stability Study Report 12M" value={upTitle} onChange={(e) => setUpTitle(e.target.value)} />
                  </FormField>
                  <FormField label="Linked Product">
                    <select className="sap-select" value={upProd} onChange={(e) => setUpProd(e.target.value)}>
                      <option value="">-- Optional: Unlinked / General --</option>
                      {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                    </select>
                  </FormField>
                  <FormField label="CTD Module" hint="Target ICH / M1 classification.">
                    <select className="sap-select" value={upMod} onChange={(e) => setUpMod(e.target.value)}>
                      {["Module 1", "Module 2", "Module 3", "Module 4", "Module 5"].map((m) => <option key={m} value={m}>{m}</option>)}
                    </select>
                  </FormField>
                  <FormField label="Document Category" hint="e.g. Specifications, Validation, Artwork">
                    <input className="sap-input" value={upCat} onChange={(e) => setUpCat(e.target.value)} />
                  </FormField>
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                <button type="button" className="sap-btn" onClick={() => setShowUpload(false)}>Cancel</button>
                <button type="submit" className="sap-btn sap-btn-primary" disabled={!file || uploading}>
                  {uploading ? "Uploading & Indexing..." : "Upload & Index"}
                </button>
              </div>
            </div>
          </form>
        </section>
      )}

      <div className="sap-workbench">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr">
            <h2 className="sap-panel-title">Documents ({docs.length})</h2>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <div style={{ position: "relative" }}>
                <Search size={12} style={{ position: "absolute", left: 8, top: 8, color: "#556B82" }} />
                <input className="sap-input" style={{ width: 145, paddingLeft: 24, height: 28 }} placeholder="Search..." value={q} onChange={(e) => setQ(e.target.value)} />
              </div>
              <select className="sap-select" style={{ width: 110, height: 28 }} value={filterMod} onChange={(e) => setFilterMod(e.target.value)}>
                <option value="">All CTD</option>
                {["Module 1", "Module 2", "Module 3", "Module 4", "Module 5"].map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            </div>
          </div>
          <div className="sap-pane-scroll">
            <table className="sap-table">
              <thead><tr><th>Document Title</th><th>Module</th><th>Status</th></tr></thead>
              <tbody>
                {docs.length === 0 ? (
                  <tr>
                    <td colSpan={3}>
                      <div className="sap-empty-state">
                        <strong>No uploaded documents yet</strong>
                        <p>Click Upload Document above to securely verify, hash, and store files locally.</p>
                      </div>
                    </td>
                  </tr>
                ) : docs.map((d) => (
                  <tr key={d.id} className={d.id === selectedId ? "selected" : ""} style={{ cursor: "pointer" }} onClick={() => setSelectedId(d.id)}>
                    <td>
                      <strong>{d.title}</strong>
                      <br />
                      <small style={{ color: "#556B82" }}>{d.filename} · {d.file_format} · {d.current_version}</small>
                    </td>
                    <td style={{ whiteSpace: "nowrap" }}>{d.ctd_module}</td>
                    <td><span className={`sap-badge ${d.status === "Verified" ? "sap-badge-positive" : d.status === "OCR Required" ? "sap-badge-negative" : "sap-badge-warning"}`}>{d.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {detail?.document && (
          <section className="sap-panel sap-pane-detail">
            <div className="sap-panel-hdr">
              <div>
                <h2 className="sap-panel-title">{detail.document.title}</h2>
                <small style={{ color: "#556B82" }}>{detail.document.filename} · {detail.document.current_version} · {detail.document.owner_name}</small>
              </div>
              <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                <span className={`sap-badge ${detail.document.status === "Verified" ? "sap-badge-positive" : "sap-badge-warning"}`}>{detail.document.status}</span>
                {detail.document.file_view_url && (
                  <a href={resolveApiUrl(detail.document.file_view_url)} target="_blank" rel="noreferrer" className="sap-btn sap-btn-sm">
                    <ExternalLink size={12} /> View File
                  </a>
                )}
                {detail.document.file_download_url && (
                  <a href={resolveApiUrl(detail.document.file_download_url)} target="_blank" rel="noreferrer" className="sap-btn sap-btn-sm sap-btn-primary">
                    <Download size={12} /> Download
                  </a>
                )}
                {can("document:write") && (
                  <button type="button" className="sap-btn sap-btn-sm sap-btn-danger" onClick={() => handleDeleteDocument(detail.document.id, detail.document.title)}>
                    <Trash2 size={12} /> Delete
                  </button>
                )}
              </div>
            </div>

            {warnings.length > 0 && (
              <div style={{ background: "#FFF4F4", borderBottom: "1px solid #F5C2C2", padding: "8px 14px", color: "#BB0000", fontSize: 12, display: "flex", alignItems: "center", gap: 8, flexShrink: 0 }}>
                <AlertCircle size={14} />
                <span>{warnings.join(" ")}</span>
              </div>
            )}

            <div className="sap-tabs" style={{ flexShrink: 0 }}>
              {DOC_TABS.map((t, idx) => (
                <button key={t} type="button" className={`sap-tab ${tabIdx === idx ? "active" : ""}`} onClick={() => setTabIdx(idx)}>{t}</button>
              ))}
            </div>

            <div className="sap-panel-body sap-pane-scroll">
              {tabIdx === 0 && (
                <div className="sap-vstack">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
                    <div className="sap-btn-wrap">
                      <button type="button" className={`sap-btn sap-btn-sm ${previewMode === "extracted" ? "sap-btn-primary" : ""}`} onClick={() => setPreviewMode("extracted")}>
                        Extracted Text
                      </button>
                      <button type="button" className={`sap-btn sap-btn-sm ${previewMode === "original" ? "sap-btn-primary" : ""}`} onClick={() => setPreviewMode("original")}>
                        Uploaded / Stored File View
                      </button>
                    </div>
                    <span className="sap-field-hint">
                      {detail.document.has_stored_file ? "Controlled repository file" : "Generated text summary"}
                    </span>
                  </div>

                  {previewMode === "original" && detail.document.file_view_url ? (
                    (() => {
                      const fmt = String(detail.document.file_format || "").toUpperCase();
                      const url = resolveApiUrl(detail.document.file_view_url);
                      if (fmt === "PNG" || fmt === "JPG" || fmt === "JPEG") {
                        return (
                          <div style={{ border: "1px solid #E2E8F0", borderRadius: 6, padding: 10, background: "#F8FAFC", textAlign: "center" }}>
                            <img src={url} alt={detail.document.title} style={{ maxWidth: "100%", maxHeight: 420, objectFit: "contain", borderRadius: 4 }} />
                          </div>
                        );
                      }
                      if (fmt.includes("PDF") || fmt === "TXT" || fmt === "CSV") {
                        return (
                          <iframe
                            title={detail.document.title}
                            src={url}
                            style={{ width: "100%", height: 420, border: "1px solid #CBD5E1", borderRadius: 6, background: "#FFFFFF" }}
                          />
                        );
                      }
                      return (
                        <div style={{ border: "1px solid #E2E8F0", borderRadius: 6, padding: 16, background: "#F8FAFC" }}>
                          <div style={{ fontWeight: 600, color: "#1B365D", marginBottom: 6 }}>{detail.document.filename} ({fmt})</div>
                          <p style={{ margin: "0 0 10px", fontSize: 12.5, color: "#475569" }}>Download to open Office documents in your desktop viewer.</p>
                          <a href={resolveApiUrl(detail.document.file_download_url)} target="_blank" rel="noreferrer" className="sap-btn sap-btn-sm sap-btn-primary">
                            <Download size={12} /> Download {detail.document.filename}
                          </a>
                        </div>
                      );
                    })()
                  ) : (
                    (detail.chunks || []).map((c: any) => (
                      <div key={c.id} style={{ border: "1px solid #E2E8F0", borderRadius: 5, padding: 10, background: "#F8FAFC" }}>
                        <div style={{ fontSize: 11.5, fontWeight: 600, color: "#1B365D", marginBottom: 4 }}>
                          Page {c.page_number} · {c.section_heading}
                        </div>
                        <div style={{ fontSize: 12.5, whiteSpace: "pre-wrap" }}>{c.chunk_text}</div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {tabIdx === 1 && (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead><tr><th>Stage</th><th>Step</th><th>Outcome</th></tr></thead>
                    <tbody>
                      {stages.map((s: any) => (
                        <tr key={s.stage}>
                          <td><strong>{s.stage}</strong></td>
                          <td>{s.name}</td>
                          <td>
                            <span className={`sap-badge ${String(s.status).includes("Warning") || String(s.status).includes("Blocked") || String(s.status).includes("Failed") ? "sap-badge-negative" : "sap-badge-positive"}`}>
                              <CheckCircle2 size={11} /> {s.status}
                            </span>
                            {s.detail && <div style={{ fontSize: 11.5, color: "#556B82", marginTop: 2 }}>{s.detail}</div>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {tabIdx === 2 && (
                tables.length === 0 ? <p>No structured tables extracted.</p> : tables.map((tbl: any, idx: number) => (
                  <div key={idx} style={{ marginBottom: 12 }} className="sap-table-wrap">
                    <strong style={{ color: "#1B365D" }}>{tbl.table_title}</strong>
                    <table className="sap-table" style={{ marginTop: 6 }}>
                      <tbody>
                        {(tbl.rows || []).map((row: any[], ri: number) => (
                          <tr key={ri}>{row.map((cell, ci) => <td key={ci}>{cell}</td>)}</tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))
              )}

              {tabIdx === 3 && (
                <div className="sap-vstack">
                  <div className="sap-table-wrap">
                    <table className="sap-table">
                      <thead><tr><th>Ver</th><th>State</th><th>Checksum</th><th>Uploaded</th><th>Notes</th><th>File</th></tr></thead>
                      <tbody>
                        {(detail.versions || []).map((v: any) => (
                          <tr key={v.id}>
                            <td><strong>{v.version_label}</strong></td>
                            <td><span className={`sap-badge ${v.is_current ? "sap-badge-positive" : "sap-badge-neutral"}`}>{v.is_current ? "Current" : "Superseded"}</span></td>
                            <td><code>{String(v.sha256_checksum || "").slice(0, 12)}</code></td>
                            <td>{v.uploaded_by}<br /><small>{v.uploaded_at}</small></td>
                            <td>{v.change_summary}</td>
                            <td>
                              {v.file_download_url && (
                                <a href={resolveApiUrl(v.file_download_url)} target="_blank" rel="noreferrer" className="sap-btn sap-btn-sm">
                                  <Download size={11} /> Download
                                </a>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {can("document:write") && (
                    <form onSubmit={handleNewVersion} className="sap-form-section">
                      <h3 className="sap-form-section-title"><GitBranch size={13} style={{ verticalAlign: "text-bottom", marginRight: 5 }} />Upload New Revision</h3>
                      <div className="sap-form-grid">
                        <FormField label="Replacement File" required hint="Replaces active text index while archiving prior version.">
                          <input type="file" onChange={(e) => setVerFile(e.target.files?.[0] || null)} />
                        </FormField>
                        <FormField label="Revision Notes" hint="Summary of changes in this version.">
                          <input className="sap-input" placeholder="e.g. Updated Zone IVb pull points" value={verSummary} onChange={(e) => setVerSummary(e.target.value)} />
                        </FormField>
                      </div>
                      <div style={{ marginTop: 10 }}>
                        <button type="submit" className="sap-btn sap-btn-sm sap-btn-primary" disabled={!verFile}>Commit Version</button>
                      </div>
                    </form>
                  )}
                </div>
              )}

              {tabIdx === 4 && (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead><tr><th>Req ID</th><th>Discipline &amp; CTD</th><th>Requirement</th><th>Status</th></tr></thead>
                    <tbody>
                      {(detail.related_requirements || []).length === 0 ? <tr><td colSpan={4}>No requirements linked directly.</td></tr> : detail.related_requirements.map((r: any) => (
                        <tr key={r.id}><td><strong>{r.id}</strong></td><td>{r.discipline} / {r.suggested_ctd_module}</td><td>{r.requirement_text}</td><td>{r.review_status}</td></tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

export default function DocumentsPage() {
  return (
    <Suspense fallback={<div className="sap-panel"><div className="sap-panel-body">Loading...</div></div>}>
      <DocumentsInner />
    </Suspense>
  );
}
