import type { Metadata } from "next";
import PublicGuideLayout from "@/components/PublicGuideLayout";

export const metadata: Metadata = {
  title: "ICH Q1A(R2) Zone IVb Stability Testing Guide | RA π",
  description:
    "Pharmaceutical stability conditions for Climatic Zone II and Zone IVb (30°C/75% RH), minimum registration batches, accelerated criteria, and ICH Q1E extrapolation.",
  alternates: { canonical: "/solutions/zone-ivb-stability/" },
};

export default function ZoneIvbStabilityPage() {
  return (
    <PublicGuideLayout
      title="ICH Q1A(R2) Zone IVb Stability Testing & CTD Module 3.2.P.8 Requirements"
      breadcrumb="Zone IVb Stability"
      canonicalPath="/solutions/zone-ivb-stability/"
      directAnswer="For hot and humid Climatic Zone IVb markets including India (CDSCO), ASEAN, and Brazil, long-term stability testing requires 30°C ± 2°C / 75% RH ± 5% RH alongside accelerated studies at 40°C ± 2°C / 75% RH ± 5% RH across three primary batches under ICH Q1A(R2) and WHO TRS 1010."
      faqs={[
        {
          question: "How is shelf life extrapolated under ICH Q1E?",
          answer: "When real-time and accelerated data show little or no change or variability, ICH Q1E permits proposing a shelf life up to twice the real-time period, provided it does not exceed real-time + 12 months.",
        },
        {
          question: "Must labeled storage conditions match Module 3.2.P.8?",
          answer: "Yes. Module 1 labeling and SmPC storage statements must match exact tested stability conditions in Module 3.2.P.8; mismatches between 25°C and 30°C triggers regulatory deficiency queries.",
        },
      ]}
    >
      <div className="sap-table-wrap">
        <table className="sap-table">
          <thead>
            <tr>
              <th>Study Type</th>
              <th>Zone II (US / EU)</th>
              <th>Zone IVb (India / ASEAN / Brazil)</th>
              <th>Submission Minimum</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><strong>Long-Term Stability</strong></td>
              <td>25°C ± 2°C / 60% RH ± 5% RH</td>
              <td>30°C ± 2°C / 75% RH ± 5% RH</td>
              <td>6–12 months on 3 primary batches</td>
            </tr>
            <tr>
              <td><strong>Intermediate Study</strong></td>
              <td>30°C ± 2°C / 65% RH ± 5% RH</td>
              <td>Not required (covered by 30°C/75% RH)</td>
              <td>Triggered on significant accelerated change</td>
            </tr>
            <tr>
              <td><strong>Accelerated Stability</strong></td>
              <td>40°C ± 2°C / 75% RH ± 5% RH</td>
              <td>40°C ± 2°C / 75% RH ± 5% RH</td>
              <td>6 months testing at 0, 3, 6 months</td>
            </tr>
          </tbody>
        </table>
      </div>
    </PublicGuideLayout>
  );
}
