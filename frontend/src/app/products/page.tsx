"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Edit3, Plus, Search, Trash2, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { FormField, SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

const BASE_PRODUCT_TABS = [
  "Overview",
  "Composition",
  "Manufacturing",
  "Markets",
  "Registrations",
  "Dossiers",
  "Documents",
  "Requirements",
  "Change History",
];

function ProductsInner() {
  const sp = useSearchParams();
  const { orgId, isAdmin, can, pushToast } = useSession();
  const PRODUCT_TABS = isAdmin ? [...BASE_PRODUCT_TABS, "Activity Log"] : BASE_PRODUCT_TABS;

  const [products, setProducts] = useState<any[]>([]);
  const [sites, setSites] = useState<any[]>([]);
  const [jurisdictions, setJurisdictions] = useState<any[]>([]);
  const [q, setQ] = useState("");
  const [selectedId, setSelectedId] = useState<string>(sp.get("id") || "");
  const [detail, setDetail] = useState<any>(null);
  const [activeTab, setActiveTab] = useState(0);

  const [modalMode, setModalMode] = useState<"create" | "edit" | null>(null);
  const [regModal, setRegModal] = useState(false);
  const [siteModal, setSiteModal] = useState(false);
  const [siteForm, setSiteForm] = useState({
    site_code: "",
    name: "",
    country: "India",
    city: "",
    gmp_status: "WHO-GMP Compliant",
    dosage_lines: "Solid Oral",
  });
  const [form, setForm] = useState({
    product_code: "",
    product_name: "",
    generic_name: "",
    brand_name: "",
    dosage_form: "Immediate-release oral tablet",
    strength: "",
    route_of_admin: "Oral",
    api_name: "",
    api_manufacturer: "",
    manufacturing_site_id: "",
    product_category: "Solid Oral Dosage",
    therapeutic_area: "",
    regulatory_markets: "India — CDSCO",
    registration_status: "Dossier Assembly",
    shelf_life: "24 months",
    storage_condition: "Store below 25°C",
    packaging_description: "Blister pack",
  });
  const [regForm, setRegForm] = useState({
    jurisdiction_id: "JUR-IN",
    authority_name: "Central Drugs Standard Control Organization (CDSCO)",
    application_type: "Subsequent New Drug / Form CT-23",
    dossier_ref: "",
    status: "Dossier Assembly",
    next_renewal_date: "2029-12-31",
  });

  const loadList = useCallback(async () => {
    try {
      const res = await apiFetch<any>(`/api/products?q=${encodeURIComponent(q)}`);
      setProducts(res.products || []);
      setSites(res.manufacturing_sites || []);
      setJurisdictions(res.jurisdictions || []);
      if (res.products?.length > 0 && (!selectedId || !res.products.some((p: any) => p.id === selectedId))) {
        setSelectedId(res.products[0].id);
      } else if (!res.products?.length) {
        setSelectedId("");
        setDetail(null);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  }, [q, selectedId, pushToast]);

  useEffect(() => {
    loadList();
  }, [orgId, q]); // eslint-disable-line react-hooks/exhaustive-deps

  const loadDetail = useCallback(async (pid: string) => {
    if (!pid) return;
    try {
      const d = await apiFetch<any>(`/api/products/${pid}`);
      setDetail(d);
    } catch {
      setDetail(null);
    }
  }, []);

  useEffect(() => {
    if (selectedId) loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  const openCreate = () => {
    setForm({
      product_code: "",
      product_name: "",
      generic_name: "",
      brand_name: "",
      dosage_form: "Immediate-release oral tablet",
      strength: "",
      route_of_admin: "Oral",
      api_name: "",
      api_manufacturer: sites[0]?.name || "",
      manufacturing_site_id: sites[0]?.id || "",
      product_category: "Solid Oral",
      therapeutic_area: "",
      regulatory_markets: "India — CDSCO",
      registration_status: "Dossier Assembly",
      shelf_life: "24 months",
      storage_condition: "Store below 25°C",
      packaging_description: "Alu-Alu 10x10 blister",
    });
    setModalMode("create");
  };

  const openEdit = () => {
    if (!detail?.product) return;
    const p = detail.product;
    let mkts = "India — CDSCO";
    try {
      mkts = JSON.parse(p.regulatory_markets_json || "[]").join(", ");
    } catch {
      mkts = String(p.regulatory_markets_json || "");
    }
    setForm({
      product_code: p.product_code || "",
      product_name: p.product_name || "",
      generic_name: p.generic_name || "",
      brand_name: p.brand_name || "",
      dosage_form: p.dosage_form || "",
      strength: p.strength || "",
      route_of_admin: p.route_of_admin || "Oral",
      api_name: p.api_name || "",
      api_manufacturer: p.api_manufacturer || "",
      manufacturing_site_id: p.manufacturing_site_id || "",
      product_category: p.product_category || "",
      therapeutic_area: p.therapeutic_area || "",
      regulatory_markets: mkts,
      registration_status: p.registration_status || "",
      shelf_life: p.shelf_life || "",
      storage_condition: p.storage_condition || "",
      packaging_description: p.packaging_description || "",
    });
    setModalMode("edit");
  };

  const submitProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    const userPid = form.product_code.trim();
    if (!userPid) {
      pushToast("error", "Please enter a Product ID.");
      return;
    }
    const body = {
      ...form,
      product_id: modalMode === "create" ? userPid : selectedId,
      product_code: userPid,
      manufacturing_site_id: form.manufacturing_site_id || null,
      regulatory_markets: form.regulatory_markets.split(",").map((s) => s.trim()).filter(Boolean),
    };
    try {
      if (modalMode === "create") {
        const res = await apiFetch<any>("/api/products", { method: "POST", body: JSON.stringify(body) });
        pushToast("success", `Created product ${userPid}.`);
        setModalMode(null);
        await loadList();
        setSelectedId(res.id);
      } else if (modalMode === "edit" && selectedId) {
        await apiFetch(`/api/products/${selectedId}`, { method: "PATCH", body: JSON.stringify(body) });
        pushToast("success", `Updated ${form.product_name}.`);
        setModalMode(null);
        await loadList();
        await loadDetail(selectedId);
      }
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const submitRegistration = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    try {
      await apiFetch(`/api/products/${selectedId}/registrations`, { method: "POST", body: JSON.stringify(regForm) });
      pushToast("success", `Added registration ${regForm.dossier_ref}.`);
      setRegModal(false);
      await loadDetail(selectedId);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const submitSite = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await apiFetch<any>("/api/products/sites", { method: "POST", body: JSON.stringify(siteForm) });
      pushToast("success", `Added facility ${siteForm.name}.`);
      setSiteModal(false);
      setSiteForm({ site_code: "", name: "", country: "India", city: "", gmp_status: "WHO-GMP Compliant", dosage_lines: "Solid Oral" });
      await loadList();
      if (modalMode) setForm((f) => ({ ...f, manufacturing_site_id: res.id }));
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const handleDeleteProduct = async (pid: string, pname: string) => {
    if (!window.confirm(`Delete product '${pname}' and its linked CTD dossiers?`)) return;
    try {
      await apiFetch(`/api/products/${pid}`, { method: "DELETE" });
      pushToast("success", `Deleted ${pname}.`);
      if (selectedId === pid) {
        setSelectedId("");
        setDetail(null);
      }
      await loadList();
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const handleDeleteRegistration = async (regId: string, refCode: string) => {
    if (!selectedId || !window.confirm(`Delete registration '${refCode}'?`)) return;
    try {
      await apiFetch(`/api/products/${selectedId}/registrations/${regId}`, { method: "DELETE" });
      pushToast("success", `Removed registration ${refCode}.`);
      await loadDetail(selectedId);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const handleDeleteSite = async (siteId: string, sname: string) => {
    if (!window.confirm(`Delete manufacturing facility '${sname}'?`)) return;
    try {
      await apiFetch(`/api/products/sites/${siteId}`, { method: "DELETE" });
      pushToast("success", `Deleted facility ${sname}.`);
      await loadList();
      if (selectedId) await loadDetail(selectedId);
    } catch (err: any) {
      pushToast("error", err.message);
    }
  };

  const p = detail?.product;
  let marketsList: string[] = [];
  if (p?.regulatory_markets_json) {
    try {
      marketsList = JSON.parse(p.regulatory_markets_json);
    } catch {
      marketsList = [p.regulatory_markets_json];
    }
  }

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb">
            <span>RA π</span> <span>/</span> <strong>Product Registry</strong>
          </div>
          <h1 className="sap-page-title">Product Registry</h1>
          <p className="sap-page-desc">Registered products, formulation profiles, sites, and target markets.</p>
        </div>
        {can("product:write") && (
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="sap-btn" onClick={() => setSiteModal(true)}>
              <Plus size={14} /> Add Facility
            </button>
            <button type="button" className="sap-btn sap-btn-primary" onClick={openCreate}>
              <Plus size={14} /> Create Product
            </button>
          </div>
        )}
      </div>

      <SectionHint text="Click any product row to inspect its composition, sites, markets, registrations, and CTD dossiers." />

      <section className="sap-panel">
        <div className="sap-panel-hdr">
          <h2 className="sap-panel-title">Registered Products ({products.length})</h2>
          <div style={{ position: "relative", width: 260 }}>
            <Search size={13} style={{ position: "absolute", left: 9, top: 9, color: "#556B82" }} />
            <input
              type="search"
              className="sap-input"
              style={{ paddingLeft: 28 }}
              placeholder="Filter name, ID, generic, API..."
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
        </div>
        <div className="sap-table-wrap" style={{ maxHeight: 280, overflowY: "auto" }}>
          <table className="sap-table">
            <thead>
              <tr>
                <th>Product ID</th>
                <th>Product Name &amp; Generic</th>
                <th>Form &amp; Strength</th>
                <th>Manufacturing Site</th>
                <th>Status</th>
                <th>Owner</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {products.length === 0 ? (
                <tr>
                  <td colSpan={7}>
                    <div className="sap-empty-state">
                      <strong>No products registered in this workspace</strong>
                      <p>Click Create Product above to register your first product ID, API, and CTD Module 1–5 dossier.</p>
                    </div>
                  </td>
                </tr>
              ) : products.map((item) => (
                <tr
                  key={item.id}
                  className={item.id === selectedId ? "selected" : ""}
                  style={{ cursor: "pointer" }}
                  onClick={() => setSelectedId(item.id)}
                >
                  <td style={{ whiteSpace: "nowrap" }}><strong>{item.product_code}</strong></td>
                  <td><strong>{item.product_name}</strong><br /><small style={{ color: "#556B82" }}>{item.generic_name}</small></td>
                  <td>{item.dosage_form} · {item.strength} ({item.route_of_admin})</td>
                  <td>{item.manufacturing_site_name || item.api_manufacturer}</td>
                  <td><span className="sap-badge sap-badge-info" style={{ whiteSpace: "nowrap" }}>{item.registration_status}</span></td>
                  <td>{item.product_owner}</td>
                  <td style={{ whiteSpace: "nowrap" }}>{String(item.updated_at || "").slice(0, 10)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {p && (
        <section className="sap-panel">
          <div className="sap-panel-hdr">
            <div>
              <h2 className="sap-panel-title">{p.product_name} ({p.product_code})</h2>
              <div style={{ fontSize: 12, color: "#556B82", marginTop: 2 }}>
                {p.generic_name} · {p.dosage_form} · {p.strength}
              </div>
            </div>
            {can("product:write") && (
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button type="button" className="sap-btn sap-btn-sm" onClick={openEdit}>
                  <Edit3 size={13} /> Edit
                </button>
                <button type="button" className="sap-btn sap-btn-sm sap-btn-danger" onClick={() => handleDeleteProduct(p.id, p.product_name)}>
                  <Trash2 size={13} /> Delete Product
                </button>
                <button type="button" className="sap-btn sap-btn-sm sap-btn-primary" onClick={() => setRegModal(true)}>
                  <Plus size={13} /> Add Registration
                </button>
              </div>
            )}
          </div>

          <div className="sap-tabs" role="tablist">
            {PRODUCT_TABS.map((tab, i) => (
              <button
                key={tab}
                type="button"
                role="tab"
                aria-selected={activeTab === i}
                className={`sap-tab ${activeTab === i ? "active" : ""}`}
                onClick={() => setActiveTab(i)}
              >
                {tab}
              </button>
            ))}
          </div>

          <div className="sap-panel-body">
            {activeTab === 0 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <tbody>
                    <tr><th style={{ width: 190 }}>Product ID</th><td>{p.product_code}</td><th style={{ width: 190 }}>Brand Name</th><td>{p.brand_name || "Unbranded"}</td></tr>
                    <tr><th>Generic Name</th><td>{p.generic_name}</td><th>Category</th><td>{p.product_category}</td></tr>
                    <tr><th>Dosage Form &amp; Route</th><td>{p.dosage_form} ({p.route_of_admin})</td><th>Strength</th><td>{p.strength}</td></tr>
                    <tr><th>API &amp; Manufacturer</th><td>{p.api_name} — {p.api_manufacturer}</td><th>Owner</th><td>{p.product_owner}</td></tr>
                    <tr><th>Shelf Life &amp; Storage</th><td>{p.shelf_life} · {p.storage_condition}</td><th>Primary Packaging</th><td>{p.packaging_description}</td></tr>
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 1 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Ingredient</th><th>Function</th><th>Grade</th><th>Qty / Unit</th><th>Supplier</th></tr></thead>
                  <tbody>
                    {(detail.compositions || []).length === 0 ? (
                      <tr><td colSpan={5}>No composition entries recorded.</td></tr>
                    ) : detail.compositions.map((c: any) => (
                      <tr key={c.id}><td><strong>{c.ingredient_name}</strong></td><td>{c.role_type}</td><td>{c.pharmacopoeial_grade}</td><td>{c.qty_per_unit}</td><td>{c.supplier_name}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 2 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Site</th><th>Location</th><th>GMP Status</th><th>Role</th><th>Batch Size</th><th>License</th></tr></thead>
                  <tbody>
                    {(detail.manufacturing || []).length === 0 ? (
                      <tr><td colSpan={6}>Primary Site: {p.manufacturing_site_name || p.api_manufacturer}</td></tr>
                    ) : detail.manufacturing.map((m: any) => (
                      <tr key={m.id}><td><strong>{m.site_code}</strong> · {m.site_name}</td><td>{m.city}, {m.country}</td><td><span className="sap-badge sap-badge-positive">{m.gmp_status}</span></td><td>{m.manufacturing_role}</td><td>{m.batch_size}</td><td>{m.approval_reference}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 3 && (
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {marketsList.map((m) => (
                  <span key={m} className="sap-badge sap-badge-info" style={{ padding: "5px 10px", fontSize: 12.5 }}>{m}</span>
                ))}
              </div>
            )}

            {activeTab === 4 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>ID</th><th>Authority</th><th>Application Type</th><th>Dossier Ref</th><th>Status</th><th>Submitted</th><th>Renewal</th>{can("product:write") && <th>Action</th>}</tr></thead>
                  <tbody>
                    {(detail.registrations || []).length === 0 ? (
                      <tr><td colSpan={can("product:write") ? 8 : 7}>No registration filings added yet.</td></tr>
                    ) : detail.registrations.map((r: any) => (
                      <tr key={r.id}>
                        <td><strong>{r.id}</strong></td>
                        <td>{r.authority_name}</td>
                        <td>{r.application_type}</td>
                        <td>{r.dossier_ref}</td>
                        <td><span className="sap-badge sap-badge-warning">{r.status}</span></td>
                        <td>{r.submitted_date}</td>
                        <td>{r.next_renewal_date || "—"}</td>
                        {can("product:write") && (
                          <td>
                            <button type="button" className="sap-btn sap-btn-sm sap-btn-danger" onClick={() => handleDeleteRegistration(r.id, r.dossier_ref)}>
                              <Trash2 size={12} /> Delete
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 5 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Dossier Code</th><th>Title</th><th>Sequence</th><th>Submission Type</th><th>Status</th></tr></thead>
                  <tbody>
                    {(detail.dossiers || []).map((d: any) => (
                      <tr key={d.id}><td><strong>{d.dossier_code}</strong></td><td>{d.title}</td><td>{d.ectd_sequence}</td><td>{d.submission_type}</td><td><span className="sap-badge sap-badge-info">{d.status}</span></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 6 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Doc ID</th><th>Title</th><th>Format</th><th>Module</th><th>Ver</th><th>Status</th></tr></thead>
                  <tbody>
                    {(detail.documents || []).length === 0 ? <tr><td colSpan={6}>No supporting documents linked.</td></tr> : detail.documents.map((d: any) => (
                      <tr key={d.id}><td><strong>{d.id}</strong></td><td>{d.title}</td><td>{d.file_format}</td><td>{d.ctd_module}</td><td>{d.current_version}</td><td><span className="sap-badge sap-badge-info">{d.status}</span></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 7 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Req ID</th><th>Category &amp; Discipline</th><th>CTD</th><th>Requirement Statement</th><th>Status</th></tr></thead>
                  <tbody>
                    {(detail.requirements || []).length === 0 ? <tr><td colSpan={5}>No requirements linked.</td></tr> : detail.requirements.map((r: any) => (
                      <tr key={r.id}><td><strong>{r.id}</strong></td><td>{r.requirement_category}<br /><small>{r.discipline}</small></td><td>{r.suggested_ctd_module}</td><td>{r.requirement_text}</td><td><span className="sap-badge sap-badge-warning">{r.review_status}</span></td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 8 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Change ID</th><th>Category</th><th>Title</th><th>Existing -&gt; Proposed</th><th>Target Date</th><th>Status</th></tr></thead>
                  <tbody>
                    {(detail.changes || []).length === 0 ? <tr><td colSpan={6}>No change events recorded.</td></tr> : detail.changes.map((c: any) => (
                      <tr key={c.id}><td><strong>{c.id}</strong></td><td>{c.change_category}</td><td>{c.title}</td><td>{c.existing_state} → {c.proposed_state}</td><td>{c.proposed_date}</td><td>{c.status}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {activeTab === 9 && (
              <div className="sap-table-wrap">
                <table className="sap-table">
                  <thead><tr><th>Timestamp</th><th>Actor</th><th>Action</th><th>Summary</th></tr></thead>
                  <tbody>
                    {(detail.activity_log || []).map((a: any) => (
                      <tr key={a.id}><td>{a.created_at}</td><td>{a.actor_name} ({a.actor_role})</td><td>{a.action_type}</td><td>{a.summary}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Create / Edit Modal (SAP Fiori Grouped Form Sections) */}
      {modalMode && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true">
          <div className="sap-modal" style={{ maxWidth: 680 }}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">{modalMode === "create" ? "Create Product Record" : "Edit Product Profile"}</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setModalMode(null)}><X size={13} /></button>
            </div>
            <form onSubmit={submitProduct} className="sap-panel-body" style={{ overflowY: "auto" }}>
              <div className="sap-vstack">
                <div className="sap-form-section">
                  <h3 className="sap-form-section-title">1. Product Identity</h3>
                  <div className="sap-form-grid">
                    <FormField label="Product ID" required hint={modalMode === "create" ? "Enter a unique code without spaces (e.g. PRD-ATOR-20)." : "Locked after creation."}>
                      <input
                        required
                        className="sap-input"
                        disabled={modalMode === "edit"}
                        placeholder="e.g. PRD-ATOR-20"
                        value={form.product_code}
                        onChange={(e) => setForm({ ...form, product_code: e.target.value })}
                      />
                    </FormField>
                    <FormField label="Product Name" required hint="Full strength and dosage form title.">
                      <input required className="sap-input" placeholder="e.g. Atorvastatin 20 mg Tablet" value={form.product_name} onChange={(e) => setForm({ ...form, product_name: e.target.value })} />
                    </FormField>
                    <FormField label="Generic Name" required>
                      <input required className="sap-input" placeholder="INN / pharmacopoeial name" value={form.generic_name} onChange={(e) => setForm({ ...form, generic_name: e.target.value })} />
                    </FormField>
                    <FormField label="Brand Name" hint="Optional commercial trademark.">
                      <input className="sap-input" value={form.brand_name} onChange={(e) => setForm({ ...form, brand_name: e.target.value })} />
                    </FormField>
                    <FormField label="Dosage Form" required>
                      <input required className="sap-input" value={form.dosage_form} onChange={(e) => setForm({ ...form, dosage_form: e.target.value })} />
                    </FormField>
                    <FormField label="Strength" required hint="Include unit (e.g. 20 mg, 500 mg/5 mL).">
                      <input required className="sap-input" placeholder="e.g. 20 mg" value={form.strength} onChange={(e) => setForm({ ...form, strength: e.target.value })} />
                    </FormField>
                  </div>
                </div>

                <div className="sap-form-section">
                  <h3 className="sap-form-section-title">2. API &amp; Manufacturing Site</h3>
                  <div className="sap-form-grid">
                    <FormField label="API Name" required>
                      <input required className="sap-input" value={form.api_name} onChange={(e) => setForm({ ...form, api_name: e.target.value })} />
                    </FormField>
                    <FormField label="API Manufacturer" required>
                      <input required className="sap-input" value={form.api_manufacturer} onChange={(e) => setForm({ ...form, api_manufacturer: e.target.value })} />
                    </FormField>
                    <FormField label="Finished Product Manufacturing Site" hint="Links product batches to facility GMP records.">
                      <select className="sap-select" value={form.manufacturing_site_id} onChange={(e) => setForm({ ...form, manufacturing_site_id: e.target.value })}>
                        <option value="">-- Select Site --</option>
                        {sites.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.site_code})</option>)}
                      </select>
                    </FormField>
                    <FormField label="Registration Status">
                      <input className="sap-input" value={form.registration_status} onChange={(e) => setForm({ ...form, registration_status: e.target.value })} />
                    </FormField>
                  </div>
                </div>

                <div className="sap-form-section">
                  <h3 className="sap-form-section-title">3. Target Markets &amp; Storage</h3>
                  <div className="sap-form-grid">
                    <FormField label="Regulatory Markets" fullWidth hint="Separate multiple authorities with commas (e.g. India — CDSCO, US FDA).">
                      <input className="sap-input" value={form.regulatory_markets} onChange={(e) => setForm({ ...form, regulatory_markets: e.target.value })} />
                    </FormField>
                    <FormField label="Shelf Life" hint="e.g. 24 months">
                      <input className="sap-input" value={form.shelf_life} onChange={(e) => setForm({ ...form, shelf_life: e.target.value })} />
                    </FormField>
                    <FormField label="Storage Condition" hint="Matches stability protocol & artwork label.">
                      <input className="sap-input" value={form.storage_condition} onChange={(e) => setForm({ ...form, storage_condition: e.target.value })} />
                    </FormField>
                  </div>
                </div>

                <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                  <button type="button" className="sap-btn" onClick={() => setModalMode(null)}>Cancel</button>
                  <button type="submit" className="sap-btn sap-btn-primary">Save Product</button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {regModal && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true">
          <div className="sap-modal" style={{ maxWidth: 480 }}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">Add Registration Filing</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setRegModal(false)}><X size={13} /></button>
            </div>
            <form onSubmit={submitRegistration} className="sap-panel-body">
              <div className="sap-vstack">
                <FormField label="Jurisdiction">
                  <select className="sap-select" value={regForm.jurisdiction_id} onChange={(e) => setRegForm({ ...regForm, jurisdiction_id: e.target.value })}>
                    {jurisdictions.map((j) => <option key={j.id} value={j.id}>{j.name}</option>)}
                  </select>
                </FormField>
                <FormField label="Regulatory Authority" required>
                  <input required className="sap-input" value={regForm.authority_name} onChange={(e) => setRegForm({ ...regForm, authority_name: e.target.value })} />
                </FormField>
                <FormField label="Application Type" required hint="e.g. Subsequent New Drug / Form CT-23, ANDA, MAA.">
                  <input required className="sap-input" value={regForm.application_type} onChange={(e) => setRegForm({ ...regForm, application_type: e.target.value })} />
                </FormField>
                <FormField label="Dossier Reference" required hint="Unique authority dossier tracking reference.">
                  <input required className="sap-input" placeholder="e.g. DOS-IN-2026-09" value={regForm.dossier_ref} onChange={(e) => setRegForm({ ...regForm, dossier_ref: e.target.value })} />
                </FormField>
                <FormField label="Renewal Date" hint="Format: YYYY-MM-DD">
                  <input className="sap-input" placeholder="2029-12-31" value={regForm.next_renewal_date} onChange={(e) => setRegForm({ ...regForm, next_renewal_date: e.target.value })} />
                </FormField>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                  <button type="button" className="sap-btn" onClick={() => setRegModal(false)}>Cancel</button>
                  <button type="submit" className="sap-btn sap-btn-primary">Save</button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {siteModal && (
        <div className="sap-modal-backdrop" role="dialog" aria-modal="true" aria-label="Add Manufacturing Facility">
          <div className="sap-modal" style={{ maxWidth: 480 }}>
            <div className="sap-panel-hdr">
              <strong className="sap-panel-title">Add Manufacturing Facility</strong>
              <button type="button" className="sap-btn sap-btn-sm" onClick={() => setSiteModal(false)}><X size={13} /></button>
            </div>
            <form onSubmit={submitSite} className="sap-panel-body">
              <div className="sap-vstack">
                <FormField label="Site Code" required hint="Unique facility identifier (e.g. MFG-01).">
                  <input required className="sap-input" placeholder="e.g. MFG-01" value={siteForm.site_code} onChange={(e) => setSiteForm({ ...siteForm, site_code: e.target.value })} />
                </FormField>
                <FormField label="Facility Name" required>
                  <input required className="sap-input" placeholder="e.g. Oral Solid Manufacturing Plant" value={siteForm.name} onChange={(e) => setSiteForm({ ...siteForm, name: e.target.value })} />
                </FormField>
                <div className="sap-form-grid">
                  <FormField label="Country"><input className="sap-input" value={siteForm.country} onChange={(e) => setSiteForm({ ...siteForm, country: e.target.value })} /></FormField>
                  <FormField label="City"><input className="sap-input" value={siteForm.city} onChange={(e) => setSiteForm({ ...siteForm, city: e.target.value })} /></FormField>
                </div>
                <FormField label="GMP Compliance Status"><input className="sap-input" value={siteForm.gmp_status} onChange={(e) => setSiteForm({ ...siteForm, gmp_status: e.target.value })} /></FormField>
                <FormField label="Dosage Lines"><input className="sap-input" value={siteForm.dosage_lines} onChange={(e) => setSiteForm({ ...siteForm, dosage_lines: e.target.value })} /></FormField>
                <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
                  <button type="button" className="sap-btn" onClick={() => setSiteModal(false)}>Cancel</button>
                  <button type="submit" className="sap-btn sap-btn-primary">Save Facility</button>
                </div>
                {sites.length > 0 && (
                  <div style={{ borderTop: "1px solid #E2E8F0", paddingTop: 10, marginTop: 4 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, color: "#1B365D", marginBottom: 6 }}>Registered Facilities ({sites.length})</div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 150, overflowY: "auto" }}>
                      {sites.map((s) => (
                        <div key={s.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, fontSize: 12, padding: "6px 8px", border: "1px solid #E2E8F0", borderRadius: 4 }}>
                          <span><strong>{s.site_code}</strong> · {s.name} ({s.country})</span>
                          <button type="button" className="sap-btn sap-btn-sm sap-btn-danger" onClick={() => handleDeleteSite(s.id, s.name)}>
                            <Trash2 size={11} /> Delete
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ProductsPage() {
  return (
    <Suspense fallback={<div className="sap-panel"><div className="sap-panel-body">Loading...</div></div>}>
      <ProductsInner />
    </Suspense>
  );
}
