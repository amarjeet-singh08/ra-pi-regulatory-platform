import type { Metadata } from "next";
import "./globals.css";
import { SessionProvider } from "@/lib/session";
import AppShell from "@/components/AppShell";

const SITE_URL = "https://ra-pi-app-production.up.railway.app";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform | AS WORKSTATION",
  description:
    "RA π (RA PI / ra pi) is a Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence — managing eCTD Modules 1–5 dossiers, CDSCO/USFDA/EMA/WHO compliance, traceability, and audit exports by AS WORKSTATION.",
  keywords: [
    "RA π",
    "RA PI",
    "RA pi",
    "ra pi",
    "Pharmaceutical Regulatory & eCTD Platform",
    "Regulatory & Pharma Intelligence",
    "Regulatory and Pharmacy Intelligence",
    "Pharmaceutical Regulatory Intelligence",
    "Pharmacy Regulatory Intelligence",
    "eCTD Dossier Management",
    "CTD Modules 1 to 5",
    "CDSCO USFDA EMA WHO Compliance",
    "CMC Stability Nitrosamine Assessment",
    "Deficiency Response Management",
    "Cross-Document Consistency Pharmaceutical",
    "AS WORKSTATION",
    "ASWS",
  ],
  authors: [{ name: "AS WORKSTATION", url: SITE_URL }],
  creator: "AS WORKSTATION",
  publisher: "AS WORKSTATION",
  alternates: {
    canonical: "/",
  },
  robots: {
    index: true,
    follow: true,
    googleBot: {
      index: true,
      follow: true,
      "max-snippet": -1,
      "max-image-preview": "large",
      "max-video-preview": -1,
    },
  },
  openGraph: {
    type: "website",
    url: SITE_URL,
    siteName: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform",
    title: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform",
    description:
      "RA π (RA PI / ra pi): Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence — eCTD Modules 1–5 dossiers, evidence traceability, consistency review, and AI compliance guidance by AS WORKSTATION.",
    images: [{ url: "/assets/ra-pi-emblem.png", width: 512, height: 512, alt: "RA π (RA PI) Emblem" }],
  },
  twitter: {
    card: "summary",
    title: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform",
    description:
      "RA π (RA PI / ra pi) Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence, eCTD Modules 1–5 dossier management, and AI compliance by AS WORKSTATION.",
    images: ["/assets/ra-pi-emblem.png"],
  },
  icons: {
    icon: [
      { url: "/assets/favicon.ico" },
      { url: "/assets/favicon.png", type: "image/png" },
    ],
  },
};

const SCHEMA_JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": `${SITE_URL}/#organization`,
      name: "AS WORKSTATION",
      alternateName: ["ASWS", "AS Workstation"],
      url: SITE_URL,
      logo: `${SITE_URL}/assets/asws-logo.png`,
    },
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#website`,
      name: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform",
      alternateName: [
        "RA π",
        "RA PI",
        "RA pi",
        "ra pi",
        "Pharmaceutical Regulatory & eCTD Platform",
        "Regulatory & Pharma Intelligence",
        "Regulatory and Pharmacy Intelligence",
        "Pharmacy Regulatory Intelligence",
      ],
      url: SITE_URL,
      publisher: { "@id": `${SITE_URL}/#organization` },
      inLanguage: "en",
    },
    {
      "@type": "SoftwareApplication",
      "@id": `${SITE_URL}/#software`,
      name: "RA π (RA PI) — Pharmaceutical Regulatory & eCTD Platform",
      alternateName: [
        "RA π",
        "RA PI",
        "RA pi",
        "ra pi",
        "Pharmaceutical Regulatory & eCTD Platform",
        "Regulatory & Pharma Intelligence",
        "Regulatory and Pharmacy Intelligence",
        "Pharmacy Regulatory Intelligence",
      ],
      applicationCategory: "BusinessApplication",
      applicationSubCategory: "Pharmaceutical Regulatory Affairs & eCTD Compliance",
      operatingSystem: "Web",
      url: SITE_URL,
      keywords:
        "RA π, RA PI, RA pi, ra pi, Pharmaceutical Regulatory & eCTD Platform, Regulatory & Pharma Intelligence, Regulatory and Pharmacy Intelligence, ICH M4 eCTD, CDSCO, USFDA, EMA, WHO, AS WORKSTATION",
      description:
        "RA π (also searchable as RA PI or ra pi) is a Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence developed by AS WORKSTATION — connecting product registration, CDSCO/USFDA/EMA guidance, ICH M4 eCTD Modules 1–5, cross-document consistency verification, deficiency responses, and audit reporting.",
      creator: { "@id": `${SITE_URL}/#organization` },
      publisher: { "@id": `${SITE_URL}/#organization` },
      featureList: [
        "Product Portfolio & Manufacturing Site Registry",
        "ICH M4 eCTD Modules 1–5 Dossier Management",
        "Regulatory Intelligence & Authority Version Comparison",
        "AI Evidence Traceability & Cross-Document Consistency",
        "Pharmaceutical & Pharmacy Regulatory AI Assistant",
        "Change Control, Deficiency Response & Audit Reports (PDF/Excel)",
      ],
    },
    {
      "@type": "FAQPage",
      "@id": `${SITE_URL}/#faq`,
      mainEntity: [
        {
          "@type": "Question",
          name: "What is RA π (RA PI / ra pi — Regulatory & Pharma Intelligence)?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "RA π (also referenced as RA PI or ra pi) is an industrial Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence developed by AS WORKSTATION. It connects product registrations, CDSCO/USFDA/EMA regulatory requirements, technical documents, ICH M4 eCTD dossier Modules 1–5, cross-document consistency checks, deficiency query responses, and audit-ready PDF and Excel reporting.",
          },
        },
        {
          "@type": "Question",
          name: "How does RA PI serve Pharmaceutical Regulatory & eCTD Platform and Pharmacy Intelligence teams?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "As a unified Pharmaceutical Regulatory & eCTD Platform for Regulatory and Pharmacy Intelligence, RA π (RA PI) provides product and manufacturing site tracking, SHA-256 document version control, cross-document specification consistency checks, ICH M7 nitrosamine workflows, ICH Q1A(R2) Zone IVb stability tracking, and cited regulatory AI copilot guidance.",
          },
        },
        {
          "@type": "Question",
          name: "Who develops and maintains RA π (RA PI)?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "RA π (RA PI) is developed and maintained by AS WORKSTATION (ASWS) for pharmaceutical manufacturing, pharmacy regulatory intelligence, Regulatory Affairs, Quality Assurance, CMC, and Pharmacovigilance operations.",
          },
        },
        {
          "@type": "Question",
          name: "Which pharmaceutical guidelines and dossier standards does RA π support?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "RA π supports ICH M4 eCTD dossier structures, ICH Q1A/Q1E stability, ICH Q3D elemental impurities, ICH M7 nitrosamine risk assessments, CDSCO Schedule M/CT-21, USFDA ANDA/NDA, EMA variations, and WHO Prequalification submissions.",
          },
        },
      ],
    },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(SCHEMA_JSON_LD) }}
        />
        <SessionProvider>
          <AppShell>{children}</AppShell>
        </SessionProvider>
      </body>
    </html>
  );
}
