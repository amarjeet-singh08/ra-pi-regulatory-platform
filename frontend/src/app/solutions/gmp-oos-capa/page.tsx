import type { Metadata } from "next";
import PublicGuideLayout from "@/components/PublicGuideLayout";

export const metadata: Metadata = {
  title: "Pharmaceutical GMP, OOS Investigation & CAPA Guide | RA π",
  description:
    "Revised Schedule M, USFDA 21 CFR 211, and ICH Q10 guide for Phase I & Phase II OOS investigations, CAPA effectiveness, ALCOA+ integrity, and CMC post-approval variations.",
  alternates: { canonical: "/solutions/gmp-oos-capa/" },
};

export default function GmpOosCapaGuidePage() {
  return (
    <PublicGuideLayout
      title="Schedule M, EU GMP, OOS Investigation & CAPA Lifecycle Guide"
      breadcrumb="GMP / OOS / CAPA"
      canonicalPath="/solutions/gmp-oos-capa/"
      directAnswer="Under USFDA OOS Guidance, Revised Schedule M, and ICH Q10, Out-of-Specification test results require an immediate Phase I laboratory assessment before sample disposal, escalating to a full QA Phase II manufacturing investigation and CAPA whenever no assignable analytical error explains the result."
      faqs={[
        {
          question: "When can an OOS result be invalidated?",
          answer: "Only when documented objective evidence in Phase I proves a clear assignable laboratory cause (such as instrument malfunction or verified calculation/dilution error) prior to unauthorized retesting.",
        },
        {
          question: "How are post-approval CMC changes classified?",
          answer: "Changes are categorized by risk to quality: Minor (Type IA / Annual Report), Moderate (Type IB / CBE-0 / CBE-30), and Major (Type II / Prior Approval Supplement - PAS) requiring health authority approval prior to market implementation.",
        },
      ]}
    >
      <div className="sap-table-wrap">
        <table className="sap-table">
          <thead>
            <tr>
              <th>Quality Process</th>
              <th>Primary Standard</th>
              <th>Mandatory Controls</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>OOS Phase I (QC Lab)</strong></td>
              <td>USFDA OOS Guidance / 21 CFR 211.192</td>
              <td>Retain solutions/vials; check suitability, calibration, glassware &amp; analyst raw data</td>
            </tr>
            <tr>
              <td><strong>OOS Phase II &amp; CAPA</strong></td>
              <td>ICH Q10 / Revised Schedule M / EU GMP</td>
              <td>BMR audit, stability batch impact, root-cause CAPA &amp; effectiveness verification</td>
            </tr>
            <tr>
              <td><strong>Post-Approval Variations</strong></td>
              <td>ICH Q12 / 21 CFR 314.70 / (EC) 1234/2008</td>
              <td>Classify Type IA / IB / II or CBE / PAS prior to site, spec, or packaging change</td>
            </tr>
          </tbody>
        </table>
      </div>
    </PublicGuideLayout>
  );
}
