"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Bot, FileCheck2, FileUp, FolderKanban, PackagePlus, ShieldCheck, Sparkles, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { SectionHint } from "@/components/FormHelpers";
import { useSession } from "@/lib/session";

export default function WorkspacePage() {
  const router = useRouter();
  const { orgId, isAdmin, can, bootstrap } = useSession();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiFetch("/api/workspace")
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [orgId]);

  const k = data?.kpis || {};
  const canChanges = isAdmin || can("change:write") || can("workflow:approve");
  const canDeficiencies = isAdmin || can("deficiency:write") || can("workflow:approve");
  const canWorkflow = isAdmin || can("requirement:review") || can("workflow:approve");
  const portfolio = data?.product_portfolio || [];
  const pendingActions = data?.pending_reviewer_actions || [];
  const alerts = data?.regulatory_alerts || [];
  const deadlines = data?.upcoming_deadlines || [];
  const changeAssessments = data?.change_assessments || [];
  const recentDocs = data?.recent_documents || [];
  const activities = data?.recent_activities || [];
  const dossierReadiness = data?.dossier_readiness || [];

  const isBlankWorkspace = portfolio.length === 0 && recentDocs.length === 0;

  return (
    <div>
      <div className="sap-page-header">
        <div>
          <div className="sap-breadcrumb">
            <span>RA π</span> <span>/</span> <strong>Workspace</strong>
          </div>
          <h1 className="sap-page-title">Regulatory Operations Workspace</h1>
          <p className="sap-page-desc">
            Signed in as <strong>{bootstrap?.actor?.full_name || "Workspace User"}</strong> · {bootstrap?.actor?.role_name || "Role"} · Local Workspace Overview
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {can("product:write") && (
            <Link href="/products" className="sap-btn">
              <PackagePlus size={14} /> Register Product
            </Link>
          )}
          {can("document:write") && (
            <Link href="/documents" className="sap-btn">
              <FileUp size={14} /> Upload Document
            </Link>
          )}
          {isAdmin && (
            <Link href="/workflow?tab=users" className="sap-btn">
              <Users size={14} /> Users &amp; Roles
            </Link>
          )}
          {can("ai:use") && (
            <Link href="/copilot" className="sap-btn sap-btn-primary">
              <Bot size={14} /> Ask Assistant
            </Link>
          )}
        </div>
      </div>

      <SectionHint
        text={
          isBlankWorkspace
            ? "Your workspace starts completely clean with zero default sample data. Follow the 5 lifecycle steps below to register products, upload local documents, map CTD modules, and export reports."
            : "Click any lifecycle step, metric tile, or table row below to jump directly to regulatory operations."
        }
      />

      {/* SAP Fiori Launchpad 5-Step Workflow Guide */}
      <div className="sap-launchpad-flow" role="region" aria-label="Regulatory Dossier Lifecycle">
        <button type="button" className="sap-launchpad-step" onClick={() => router.push("/products")}>
          <span className="sap-launchpad-num">01 · Product Registry</span>
          <span className="sap-launchpad-title">Products &amp; Sites</span>
          <span className="sap-launchpad-desc">Register product ID, API manufacturer, site &amp; target markets.</span>
        </button>
        <button type="button" className="sap-launchpad-step" style={{ borderTopColor: "#107E3E" }} onClick={() => router.push("/documents")}>
          <span className="sap-launchpad-num" style={{ color: "#107E3E" }}>02 · Local Vault</span>
          <span className="sap-launchpad-title">Upload Documents</span>
          <span className="sap-launchpad-desc">Securely store PDF, DOCX, XLSX, CSV &amp; artwork locally with SHA-256.</span>
        </button>
        <button type="button" className="sap-launchpad-step" style={{ borderTopColor: "#1B365D" }} onClick={() => router.push("/ctd")}>
          <span className="sap-launchpad-num" style={{ color: "#1B365D" }}>03 · Dossier Structure</span>
          <span className="sap-launchpad-title">CTD Modules 1–5</span>
          <span className="sap-launchpad-desc">Configure regional Module 1 and link uploaded technical files.</span>
        </button>
        <button type="button" className="sap-launchpad-step" style={{ borderTopColor: "#B45309" }} onClick={() => router.push("/requirements")}>
          <span className="sap-launchpad-num" style={{ color: "#B45309" }}>04 · Obligations &amp; QA</span>
          <span className="sap-launchpad-title">Rules &amp; Evidence</span>
          <span className="sap-launchpad-desc">Extract requirements, trace evidence citations &amp; check consistency.</span>
        </button>
        <button type="button" className="sap-launchpad-step" style={{ borderTopColor: "#0F766E" }} onClick={() => router.push("/reports")}>
          <span className="sap-launchpad-num" style={{ color: "#0F766E" }}>05 · Package Export</span>
          <span className="sap-launchpad-title">PDF &amp; Excel Reports</span>
          <span className="sap-launchpad-desc">Export compliance packages with direct document download links.</span>
        </button>
      </div>

      {loading ? (
        <div className="sap-panel"><div className="sap-panel-body">Loading workspace metrics...</div></div>
      ) : (
        <>
          <div className="sap-kpi-strip">
            <button type="button" className="sap-kpi-tile" onClick={() => router.push("/products")}>
              <div className="sap-kpi-val">{k.active_products ?? 0}</div>
              <div className="sap-kpi-label">Active Products ↗</div>
              <div className="sap-kpi-desc">Registered dosage forms</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push("/ctd")}>
              <div className="sap-kpi-val">{k.open_dossier_assessments ?? 0}</div>
              <div className="sap-kpi-label">Open CTD Dossiers ↗</div>
              <div className="sap-kpi-desc">Active Modules 1–5 dossiers</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push("/documents")}>
              <div className="sap-kpi-val">{k.documents_requiring_verification ?? 0}</div>
              <div className="sap-kpi-label">Docs Pending Review ↗</div>
              <div className="sap-kpi-desc">Uploaded technical files</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push("/requirements")}>
              <div className="sap-kpi-val">{k.pending_requirement_reviews ?? 0}</div>
              <div className="sap-kpi-label">Pending Obligations ↗</div>
              <div className="sap-kpi-desc">Awaiting reviewer sign-off</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push("/regulatory-hub")}>
              <div className="sap-kpi-val">{k.regulatory_changes_awaiting ?? 0}</div>
              <div className="sap-kpi-label">Regulatory Updates ↗</div>
              <div className="sap-kpi-desc">Version diffs to inspect</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push(canChanges ? "/changes" : "/products")}>
              <div className="sap-kpi-val">{k.open_change_events ?? 0}</div>
              <div className="sap-kpi-label">Open Change Events {canChanges ? "↗" : ""}</div>
              <div className="sap-kpi-desc">CMC &amp; variation filings</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push(canDeficiencies ? "/deficiencies" : "/regulatory-hub")}>
              <div className="sap-kpi-val">{k.open_deficiencies ?? 0}</div>
              <div className="sap-kpi-label">Open Queries {canDeficiencies ? "↗" : ""}</div>
              <div className="sap-kpi-desc">Authority response letters</div>
            </button>
            <button type="button" className="sap-kpi-tile" onClick={() => router.push(canWorkflow ? "/workflow" : "/ctd")}>
              <div className="sap-kpi-val">{k.upcoming_deadlines ?? 0}</div>
              <div className="sap-kpi-label">Deadlines {canWorkflow ? "↗" : ""}</div>
              <div className="sap-kpi-desc">Tracked submission dates</div>
            </button>
          </div>

          <div className="sap-grid-2">
            <section className="sap-panel">
              <div className="sap-panel-hdr">
                <h2 className="sap-panel-title">Product Portfolio ({portfolio.length})</h2>
                <Link href="/products" className="sap-btn sap-btn-sm">Manage <ArrowRight size={12} /></Link>
              </div>
              {portfolio.length === 0 ? (
                <div className="sap-empty-state">
                  <Sparkles size={20} color="#0A6ED1" />
                  <strong>No products registered yet</strong>
                  <p>Register your first pharmaceutical product in Product Registry to automatically initialize its CTD Modules 1–5 dossier.</p>
                  {can("product:write") && (
                    <Link href="/products" className="sap-btn sap-btn-primary sap-btn-sm">Register First Product</Link>
                  )}
                </div>
              ) : (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead>
                      <tr>
                        <th>Code</th>
                        <th>Product</th>
                        <th>Dosage Form</th>
                        <th>Status</th>
                        <th>Owner</th>
                      </tr>
                    </thead>
                    <tbody>
                      {portfolio.map((p: any) => (
                        <tr key={p.id} style={{ cursor: "pointer" }} onClick={() => router.push(`/products?id=${p.id}`)}>
                          <td><strong>{p.product_code}</strong></td>
                          <td>{p.product_name}</td>
                          <td>{p.strength} · {p.dosage_form}</td>
                          <td><span className="sap-badge sap-badge-info">{p.registration_status}</span></td>
                          <td>{p.product_owner}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="sap-panel">
              <div className="sap-panel-hdr">
                <h2 className="sap-panel-title">Recent Documents ({recentDocs.length})</h2>
                <Link href="/documents" className="sap-btn sap-btn-sm">Repository <ArrowRight size={12} /></Link>
              </div>
              {recentDocs.length === 0 ? (
                <div className="sap-empty-state">
                  <FolderKanban size={20} color="#107E3E" />
                  <strong>Document Vault is empty</strong>
                  <p>Upload PDF, DOCX, XLSX, CSV, TXT, or artwork specimens to index text and generate clickable report links.</p>
                  {can("document:write") && (
                    <Link href="/documents" className="sap-btn sap-btn-primary sap-btn-sm">Upload First Document</Link>
                  )}
                </div>
              ) : (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead>
                      <tr>
                        <th>Document</th>
                        <th>Format</th>
                        <th>CTD</th>
                        <th>Ver</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recentDocs.map((doc: any) => (
                        <tr key={doc.id} style={{ cursor: "pointer" }} onClick={() => router.push(`/documents?id=${doc.id}`)}>
                          <td>{doc.title}</td>
                          <td><span className="sap-badge sap-badge-neutral">{doc.file_format}</span></td>
                          <td>{doc.ctd_module}</td>
                          <td>{doc.current_version}</td>
                          <td><span className={`sap-badge ${doc.status === "Verified" ? "sap-badge-positive" : doc.status === "OCR Required" ? "sap-badge-negative" : "sap-badge-warning"}`}>{doc.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>

          <div className="sap-grid-2">
            <section className="sap-panel">
              <div className="sap-panel-hdr">
                <h2 className="sap-panel-title">Pending Reviewer Actions ({pendingActions.length})</h2>
                {canWorkflow && <Link href="/workflow" className="sap-btn sap-btn-sm">Task Board <ArrowRight size={12} /></Link>}
              </div>
              {pendingActions.length === 0 ? (
                <div className="sap-empty-state">
                  <strong>No pending review tasks</strong>
                  <p>Tasks created manually or triggered by regulatory change comparisons and variations appear here for sign-off.</p>
                </div>
              ) : (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead>
                      <tr>
                        <th>Type</th>
                        <th>Action Item</th>
                        <th>Role</th>
                        <th>Due</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pendingActions.map((t: any) => (
                        <tr key={t.id}>
                          <td><span className="sap-badge sap-badge-neutral">{t.task_type}</span></td>
                          <td>{t.title}</td>
                          <td>{t.assigned_role}</td>
                          <td style={{ whiteSpace: "nowrap" }}>{t.due_date}</td>
                          <td><span className="sap-badge sap-badge-warning">{t.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="sap-panel">
              <div className="sap-panel-hdr">
                <h2 className="sap-panel-title">Consistency &amp; Compliance Alerts ({alerts.length})</h2>
                <Link href="/evidence?tab=consistency" className="sap-btn sap-btn-sm">Investigate <ArrowRight size={12} /></Link>
              </div>
              {alerts.length === 0 ? (
                <div className="sap-empty-state">
                  <ShieldCheck size={20} color="#107E3E" />
                  <strong>Zero open cross-document discrepancies</strong>
                  <p>Run a consistency scan inside Evidence &amp; Consistency after uploading batch records, specs, and stability sheets.</p>
                </div>
              ) : (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead>
                      <tr>
                        <th>Finding</th>
                        <th>Severity</th>
                        <th>Documents Compared</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {alerts.map((a: any) => (
                        <tr key={a.id}>
                          <td><strong>{a.attribute_category}</strong></td>
                          <td><span className={`sap-badge ${a.severity === "High" ? "sap-badge-negative" : "sap-badge-warning"}`}>{a.severity}</span></td>
                          <td>{a.doc_a_title} vs {a.doc_b_title}</td>
                          <td>{a.investigation_status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>

          <div className="sap-grid-2">
            <section className="sap-panel">
              <div className="sap-panel-hdr">
                <h2 className="sap-panel-title">Deadlines &amp; Change Events ({deadlines.length + changeAssessments.length})</h2>
                {canChanges && <Link href="/changes" className="sap-btn sap-btn-sm">Change Hub <ArrowRight size={12} /></Link>}
              </div>
              {deadlines.length === 0 && changeAssessments.length === 0 ? (
                <div className="sap-empty-state">
                  <strong>No change events or deadlines scheduled</strong>
                  <p>Proposed CMC, site, and artwork change evaluations will appear here alongside their target timelines.</p>
                </div>
              ) : (
                <div className="sap-table-wrap">
                  <table className="sap-table">
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Milestone / Change</th>
                        <th>Scope</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {deadlines.map((d: any) => (
                        <tr key={d.id}>
                          <td style={{ whiteSpace: "nowrap" }}><strong>{d.due_date}</strong></td>
                          <td>{d.title}</td>
                          <td>{d.jurisdiction}</td>
                          <td><span className="sap-badge sap-badge-warning">{d.status}</span></td>
                        </tr>
                      ))}
                      {changeAssessments.map((c: any) => (
                        <tr key={c.id}>
                          <td style={{ whiteSpace: "nowrap" }}><strong>{c.proposed_date}</strong></td>
                          <td>{c.title}</td>
                          <td>{c.change_category}</td>
                          <td><span className="sap-badge sap-badge-info">{c.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {isAdmin ? (
              <section className="sap-panel">
                <div className="sap-panel-hdr">
                  <h2 className="sap-panel-title">Recent Audit Activity ({activities.length})</h2>
                  <Link href="/workflow?tab=audit" className="sap-btn sap-btn-sm">Audit Log <ArrowRight size={12} /></Link>
                </div>
                {activities.length === 0 ? (
                  <div className="sap-empty-state">
                    <strong>No audit trail activity yet</strong>
                    <p>Sign-ins, user creation, document uploads, reviews, and exports are logged chronologically here for Administrators.</p>
                  </div>
                ) : (
                  <div className="sap-table-wrap">
                    <table className="sap-table">
                      <thead>
                        <tr>
                          <th>Timestamp</th>
                          <th>User</th>
                          <th>Activity Summary</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activities.map((ev: any) => (
                          <tr key={ev.id}>
                            <td style={{ whiteSpace: "nowrap" }}>{ev.created_at}</td>
                            <td><strong>{ev.actor_name}</strong><br /><small style={{ color: "#556B82" }}>{ev.actor_role}</small></td>
                            <td>{ev.summary}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            ) : (
              <section className="sap-panel">
                <div className="sap-panel-hdr">
                  <h2 className="sap-panel-title">CTD Dossier Readiness ({dossierReadiness.length})</h2>
                  <Link href="/ctd" className="sap-btn sap-btn-sm">Open CTD <ArrowRight size={12} /></Link>
                </div>
                {dossierReadiness.length === 0 ? (
                  <div className="sap-empty-state">
                    <FileCheck2 size={20} color="#0A6ED1" />
                    <strong>No CTD dossiers initialized</strong>
                    <p>CTD Module 1–5 structures are generated automatically when products are added to the registry.</p>
                  </div>
                ) : (
                  <div className="sap-table-wrap">
                    <table className="sap-table">
                      <thead>
                        <tr>
                          <th>Dossier</th>
                          <th>Product</th>
                          <th>Available</th>
                          <th>Missing</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dossierReadiness.map((dr: any) => {
                          const pct = dr.total_sections ? Math.round(((dr.available_sections || 0) / dr.total_sections) * 100) : 0;
                          return (
                            <tr key={dr.id} style={{ cursor: "pointer" }} onClick={() => router.push("/ctd")}>
                              <td><strong>{dr.dossier_code}</strong></td>
                              <td>{dr.product_name}</td>
                              <td>{dr.available_sections || 0}/{dr.total_sections || 0} ({pct}%)</td>
                              <td><span className={`sap-badge ${(dr.missing_sections || 0) > 0 ? "sap-badge-negative" : "sap-badge-positive"}`}>{dr.missing_sections || 0}</span></td>
                              <td><span className="sap-badge sap-badge-info">{dr.status}</span></td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            )}
          </div>
        </>
      )}
    </div>
  );
}
