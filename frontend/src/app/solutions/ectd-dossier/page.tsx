import type { Metadata } from "next";
import PublicGuideLayout from "@/components/PublicGuideLayout";

export const metadata: Metadata = {
  title: "ICH M4 eCTD Dossier Modules 1–5 Checklist | RA π",
  description:
    "Complete ICH M4 eCTD dossier guide covering Modules 1–5 across India CDSCO Form CT-21, USFDA ANDA/NDA, EMA MAA, and WHO Prequalification submissions.",
  alternates: { canonical: "/solutions/ectd-dossier/" },
};

export default function EctdDossierGuidePage() {
  return (
    <PublicGuideLayout
      title="ICH M4 eCTD Dossier Modules 1–5 Structure & Compliance Checklist"
      breadcrumb="eCTD Dossier"
      canonicalPath="/solutions/ectd-dossier/"
      directAnswer="An ICH M4 electronic Common Technical Document (eCTD) organizes pharmaceutical marketing authorization submissions into five standardized modules: Module 1 covers region-specific administrative forms (CDSCO CT-21, FDA 356h, EMA MAA), Module 2 contains Quality and clinical summaries, Module 3 covers CMC quality, Module 4 presents nonclinical reports, and Module 5 provides clinical and bioequivalence studies."
      faqs={[
        {
          question: "Which eCTD modules are common globally versus region-specific?",
          answer: "Modules 2, 3, 4, and 5 follow harmonized ICH M4 technical structure worldwide, whereas Module 1 is region-specific for each health authority (CDSCO, USFDA, EMA, MHRA, TGA, Health Canada).",
        },
        {
          question: "What goes into eCTD Module 3.2.P for finished pharmaceutical dosage forms?",
          answer: "Module 3.2.P includes Description and Composition (3.2.P.1), Pharmaceutical Development (3.2.P.2), Manufacture & Process Validation (3.2.P.3), Control of Excipients (3.2.P.4), Control of Drug Product & Analytical Validation (3.2.P.5), Container Closure (3.2.P.7), and Stability (3.2.P.8).",
        },
      ]}
    >
      <div className="sap-table-wrap">
        <table className="sap-table">
          <thead>
            <tr>
              <th>eCTD Module</th>
              <th>Title</th>
              <th>Key Documents Required</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Module 1</strong></td>
              <td>Regional Administrative &amp; Labeling</td>
              <td>Cover letter, application form (Form CT-21 / 356h), SmPC, PIL, artwork, GMP certificates / COPP</td>
            </tr>
            <tr>
              <td><strong>Module 2</strong></td>
              <td>Common Technical Document Summaries</td>
              <td>2.3 Quality Overall Summary (QOS), 2.4 Nonclinical Overview, 2.5 Clinical Overview</td>
            </tr>
            <tr>
              <td><strong>Module 3</strong></td>
              <td>Quality (CMC — API &amp; Drug Product)</td>
              <td>3.2.S DMF/CEP &amp; impurity profiles; 3.2.P batch formula, PPQ, specifications, AMV, stability</td>
            </tr>
            <tr>
              <td><strong>Module 4</strong></td>
              <td>Nonclinical Study Reports</td>
              <td>Pharmacology, pharmacokinetics &amp; toxicology evaluations (or literature justification for generics)</td>
            </tr>
            <tr>
              <td><strong>Module 5</strong></td>
              <td>Clinical &amp; Bioequivalence Reports</td>
              <td>5.3.1 Fasting/Fed bioequivalence studies, clinical trial reports &amp; literature references</td>
            </tr>
          </tbody>
        </table>
      </div>
    </PublicGuideLayout>
  );
}
