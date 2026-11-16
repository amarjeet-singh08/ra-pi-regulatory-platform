import type { Metadata } from "next";
import PublicGuideLayout from "@/components/PublicGuideLayout";

export const metadata: Metadata = {
  title: "ICH M7 Nitrosamine Risk Assessment Steps 1–3 | RA π",
  description:
    "Structured pharmaceutical nitrosamine evaluation guide under ICH M7(R2), USFDA, EMA, and CDSCO: Step 1 risk assessment, Step 2 LC-MS/MS confirmatory testing, and Step 3 variations.",
  alternates: { canonical: "/solutions/nitrosamine-assessment/" },
};

export default function NitrosamineGuidePage() {
  return (
    <PublicGuideLayout
      title="ICH M7 Nitrosamine Risk Assessment (Steps 1–3) & Acceptable Intake Limits"
      breadcrumb="Nitrosamine Assessment"
      canonicalPath="/solutions/nitrosamine-assessment/"
      directAnswer="Health authorities (USFDA, EMA, CDSCO, TGA) require a 3-step nitrosamine lifecycle program under ICH M7(R2): Step 1 paper risk assessment across API synthesis, excipients, and packaging; Step 2 validated LC-MS/MS or GC-MS/MS confirmatory testing against CPCA Acceptable Intake limits; and Step 3 CMC mitigation variations."
      faqs={[
        {
          question: "Where is Nitrosamine documentation filed in an eCTD dossier?",
          answer: "API synthetic route and purged impurity evaluations go into CTD Module 3.2.S.3.2, while drug product nitrite-excipient, packaging, and NDSRI confirmatory data are filed in Module 3.2.P.5.5 and 3.2.P.5.6.",
        },
        {
          question: "What triggers Step 2 confirmatory testing?",
          answer: "Any identified risk of secondary/tertiary amine formation alongside nitrosating agents (nitrite traces in excipients, recovered solvents, contaminated reagents, or nitrocellulose blister inks) requires confirmatory testing.",
        },
      ]}
    >
      <div className="sap-table-wrap">
        <table className="sap-table">
          <thead>
            <tr>
              <th>Lifecycle Step</th>
              <th>Regulatory Scope</th>
              <th>Deliverable / Control</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Step 1 — Risk Evaluation</strong></td>
              <td>API synthesis, solvents, water, excipients &amp; primary packaging</td>
              <td>Written root-cause evaluation report across 3.2.S.3.2 &amp; 3.2.P.5.5</td>
            </tr>
            <tr>
              <td><strong>Step 2 — Confirmatory Testing</strong></td>
              <td>Products with identified theoretical risk (&ge;3 batches)</td>
              <td>Validated LC-MS/MS or GC-MS/MS data vs CPCA Category 1–5 AI limits</td>
            </tr>
            <tr>
              <td><strong>Step 3 — Risk Mitigation</strong></td>
              <td>Detections exceeding 10% or 100% Acceptable Intake</td>
              <td>Specification tightening, scavenger/pH control, Type IB/II or PAS/CBE-30 variation</td>
            </tr>
          </tbody>
        </table>
      </div>
    </PublicGuideLayout>
  );
}
