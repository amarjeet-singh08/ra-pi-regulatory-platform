import type { Metadata } from "next";
import Link from "next/link";
import PublicGuideLayout from "@/components/PublicGuideLayout";

export const metadata: Metadata = {
  title: "RA π Solutions — Pharmaceutical Regulatory & eCTD Platform",
  description:
    "Explore RA π pharmaceutical regulatory solutions by AS WORKSTATION: eCTD Modules 1–5, ICH Zone IVb stability, M7 nitrosamine risk evaluation, and GMP CAPA workflows.",
  alternates: { canonical: "/solutions/" },
};

const SOLUTIONS = [
  {
    href: "/solutions/ectd-dossier",
    badge: "ICH M4",
    title: "eCTD Dossier Modules 1–5 Checklist",
    summary: "Regional Module 1 mapping across India CDSCO, USFDA, EMA, and WHO PQ alongside Quality, Nonclinical, and Clinical modules.",
  },
  {
    href: "/solutions/zone-ivb-stability",
    badge: "ICH Q1A / Q1E",
    title: "Zone IVb Stability & Module 3.2.P.8",
    summary: "Climatic zone storage conditions (30°C/75% RH), accelerated protocols, and statistical shelf-life extrapolation criteria.",
  },
  {
    href: "/solutions/nitrosamine-assessment",
    badge: "ICH M7(R2)",
    title: "Nitrosamine Risk Assessment (Steps 1–3)",
    summary: "Root-cause evaluation, LC-MS/MS confirmatory testing, CPCA acceptable intake categories, and post-approval mitigation.",
  },
  {
    href: "/solutions/gmp-oos-capa",
    badge: "Schedule M / Q10",
    title: "GMP, OOS Investigations & CAPA Lifecycle",
    summary: "Phase I laboratory and Phase II manufacturing OOS investigations, variation classifications (Type IA/IB/II, CBE/PAS), and ALCOA+ controls.",
  },
];

export default function SolutionsIndexPage() {
  return (
    <PublicGuideLayout
      title="RA π — Pharmaceutical Regulatory & Compliance Solutions"
      breadcrumb="Solutions"
      canonicalPath="/solutions/"
      directAnswer="RA π is an enterprise pharmaceutical regulatory intelligence platform developed by AS WORKSTATION that connects product registration, CDSCO/USFDA/EMA guidance, ICH M4 eCTD Modules 1–5 dossiers, evidence traceability, cross-document consistency auditing, and deficiency response generation."
      faqs={[
        {
          question: "How does RA π help pharmaceutical Regulatory Affairs teams?",
          answer: "RA π centralizes product profiles, validates uploaded CoAs/stability/BMR files with SHA-256 checksums, extracts compliance obligations for human sign-off, identifies numerical conflicts across documents, and exports submission-ready PDF and Excel packages.",
        },
        {
          question: "Which organization developed RA π?",
          answer: "RA π is developed and maintained by AS WORKSTATION (ASWS) specifically for pharmaceutical manufacturing, CMC, Quality Assurance, Pharmacovigilance, and Regulatory Affairs operations.",
        },
      ]}
    >
      <div className="sap-grid-2">
        {SOLUTIONS.map((s) => (
          <Link
            key={s.href}
            href={s.href}
            style={{
              textDecoration: "none",
              border: "1px solid #D9DCE0",
              borderRadius: 6,
              padding: 16,
              background: "#FFFFFF",
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            <span className="sap-badge sap-badge-info" style={{ alignSelf: "flex-start" }}>{s.badge}</span>
            <h2 style={{ margin: 0, fontSize: 15.5, fontWeight: 600, color: "#1B365D" }}>{s.title}</h2>
            <p style={{ margin: 0, fontSize: 13, lineHeight: 1.5, color: "#475569" }}>{s.summary}</p>
            <span style={{ fontSize: 12.5, fontWeight: 600, color: "#0A6ED1", marginTop: 4 }}>Read Reference Guide -&gt;</span>
          </Link>
        ))}
      </div>

      <section>
        <h2 style={{ fontSize: 16, fontWeight: 600, color: "#1B365D", margin: "0 0 8px" }}>
          Core Platform Capabilities
        </h2>
        <div className="sap-table-wrap">
          <table className="sap-table">
            <thead>
              <tr>
                <th>Module</th>
                <th>Pharmaceutical Function</th>
                <th>Regulatory Output</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><strong>Product &amp; Site Registry</strong></td>
                <td>Dosage form, strength, API source, WHO-GMP / EU-GMP facilities</td>
                <td>Auto-initialized eCTD dossier &amp; registration tracking</td>
              </tr>
              <tr>
                <td><strong>Document Repository</strong></td>
                <td>PDF, DOCX, XLSX, CSV &amp; artwork verification + version control</td>
                <td>SHA-256 fingerprint, indexed text &amp; download URLs</td>
              </tr>
              <tr>
                <td><strong>Evidence &amp; Consistency</strong></td>
                <td>Requirement mapping &amp; cross-document limit reconciliation</td>
                <td>Detects shelf-life, batch size &amp; assay mismatches</td>
              </tr>
              <tr>
                <td><strong>RA π AI Assistant</strong></td>
                <td>Dossier-grounded Q&amp;A + ICH/CDSCO/FDA/EMA guidance</td>
                <td>Page-cited regulatory summaries with human review gates</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </PublicGuideLayout>
  );
}
