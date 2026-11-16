"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FileBarChart2, FileSpreadsheet } from "lucide-react";
import { apiFetch, downloadBinary, resolveApiUrl } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

export default function ReportsPage() {
  const { orgId, can, pushToast } = useSession();
  const [reportTypes, setReportTypes] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);
  const [selectedType, setSelectedType] = useState("dossier-evidence");
  const [productId, setProductId] = useState("");
  const [preview, setPreview] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const loadMeta = useCallback(async () => {
    const res = await apiFetch<any>("/api/reports/types");
    setReportTypes(res.report_types || []);
    setProducts(res.products || []);
  }, []);

  const loadPreview = useCallback(async (rt: string, pid: string) => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ report_type: rt });
      if (pid) qs.set("product_id", pid);
      const data = await apiFetch<any>(`/api/reports/preview?${qs.toString()}`);
      setPreview(data);
    } catch (err: any) {
      pushToast("error", err.message);
    } finally {
      setLoading(false);
    }
  }, [pushToast]);

  useEffect(() => {
    loadMeta();
  }, [orgId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadPreview(selectedType, productId);
  }, [orgId, selectedType, productId, loadPreview]);

  const exportFile = async (fmt: "pdf" | "xlsx") => {
    try {
      const qs = new URLSearchParams({ report_type: selectedType, format: fmt });
      if (productId) qs.set("product_id", productId);
      await downloadBinary(`/api/reports/export?${qs.toString()}`, `RA-Pi-${selectedType}.${fmt}`);
      pushToast("success", `Exported ${preview?.title || selectedType} (${fmt.toUpperCase()}).`);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb"><span>RA π</span> <span>/</span> <strong>Reports</strong></div>
          <h1 className="sap-page-title">Reports</h1>
          <p className="sap-page-desc">Preview and export regulatory packages in PDF or Excel.</p>
        </div>
        <div className="sap-btn-wrap">
          <button type="button" className="sap-btn" disabled={!can("report:export")} onClick={() => exportFile("xlsx")}>
            <FileSpreadsheet size={14} /> Export Excel (.xlsx)
          </button>
          <button type="button" className="sap-btn sap-btn-primary" disabled={!can("report:export")} onClick={() => exportFile("pdf")}>
            <Download size={14} /> Export PDF Report
          </button>
        </div>
      </div>

      <SectionHint text="Both PDF and Excel exports embed live clickable links to download stored supporting documents." />

      <div className="sap-workbench sap-reports-split">
        <section className="sap-panel sap-pane-list">
          <div className="sap-panel-hdr"><h2 className="sap-panel-title"><FileBarChart2 size={14} style={{ verticalAlign: "text-bottom", marginRight: 6 }} />Report Suites</h2></div>
          <div className="sap-panel-body sap-pane-scroll">
            <div className="sap-vstack">
              <FormField label="Scope by Product" hint="Filter all preview & exported rows by product.">
                <select className="sap-select" value={productId} onChange={(e) => setProductId(e.target.value)}>
                  <option value="">All Products</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.product_name}</option>)}
                </select>
              </FormField>
              {reportTypes.map((rt) => (
                <button
                  key={rt.id}
                  type="button"
                  className={`sap-btn ${selectedType === rt.id ? "sap-btn-primary" : ""}`}
                  style={{ justifyContent: "flex-start", height: "auto", padding: "9px 11px", textAlign: "left", whiteSpace: "normal", flexDirection: "column", alignItems: "flex-start" }}
                  onClick={() => setSelectedType(rt.id)}
                >
                  <span style={{ fontWeight: 700 }}>{rt.title}</span>
                  <small style={{ fontWeight: 400, opacity: selectedType === rt.id ? 0.9 : 0.75 }}>{rt.description}</small>
                </button>
              ))}
            </div>
          </div>
        </section>

        <section className="sap-panel sap-pane-detail">
          <div className="sap-panel-hdr">
            <div>
              <h2 className="sap-panel-title">{preview?.title || "Report Preview"}</h2>
              <small style={{ color: "#556B82" }}>{preview?.organization_name} · Generated: {preview?.generated_at} · {preview?.row_count ?? 0} row(s)</small>
            </div>
            <span className="sap-badge sap-badge-info">Live Preview</span>
          </div>
          {loading ? (
            <div className="sap-panel-body">Generating live preview...</div>
          ) : (
            <div className="sap-pane-scroll">
              <table className="sap-table">
                <thead>
                  <tr>
                    {(preview?.headers || []).map((h: string) => <th key={h}>{h}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {(preview?.rows || []).length === 0 ? (
                    <tr><td colSpan={Math.max(preview?.headers?.length || 1, 1)}>No matching records found for selected product/organization filter.</td></tr>
                  ) : (preview?.rows || []).map((r: any[], idx: number) => (
                    <tr key={idx}>
                      {r.map((cell, ci) => {
                        const lnk = preview?.links?.[`${idx},${ci}`];
                        if (lnk?.url) {
                          return (
                            <td key={ci}>
                              <a href={resolveApiUrl(lnk.url)} target="_blank" rel="noreferrer" style={{ fontWeight: 600, textDecoration: "underline", color: "#0A6ED1" }}>
                                {cell}
                              </a>
                            </td>
                          );
                        }
                        return <td key={ci}>{cell}</td>;
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
