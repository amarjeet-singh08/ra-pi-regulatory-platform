import type { Metadata } from "next";
import "./globals.css";
import { SessionProvider } from "@/lib/session";
import AppShell from "@/components/AppShell";

const SITE_URL = "https://ra-pi-app-production.up.railway.app";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: "RA π — Pharmaceutical Regulatory & eCTD Intelligence",
  description:
    "AI-powered pharmaceutical regulatory intelligence, eCTD Modules 1–5 dossier management, compliance traceability, and audit exports by AS WORKSTATION.",
  keywords: [
    "RA pi",
    "RA π",
    "Pharmaceutical Regulatory Intelligence",
    "eCTD Dossier Management",
    "CTD Modules 1 to 5",
    "CDSCO USFDA EMA WHO Compliance",
    "CMC Stability Nitrosamine Assessment",
    "Deficiency Response Management",
    "Cross-Document Consistency Pharmaceutical",
    "AS WORKSTATION",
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
    siteName: "RA π — Regulatory & Pharma Intelligence",
    title: "RA π — Pharmaceutical Regulatory & eCTD Intelligence",
    description:
      "Pharmaceutical regulatory intelligence platform for eCTD Modules 1–5 dossiers, evidence traceability, consistency review, and AI compliance guidance by AS WORKSTATION.",
    images: [{ url: "/assets/ra-pi-emblem.png", width: 512, height: 512, alt: "RA π Emblem" }],
  },
  twitter: {
    card: "summary",
    title: "RA π — Pharmaceutical Regulatory & eCTD Intelligence",
    description:
      "Pharmaceutical regulatory intelligence, eCTD dossier management, and AI compliance guidance developed by AS WORKSTATION.",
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
      alternateName: "ASWS",
      url: SITE_URL,
      logo: `${SITE_URL}/assets/asws-logo.png`,
    },
    {
      "@type": "SoftwareApplication",
      "@id": `${SITE_URL}/#software`,
      name: "RA π — Regulatory & Pharma Intelligence",
      alternateName: "RA pi",
      applicationCategory: "BusinessApplication",
      applicationSubCategory: "Pharmaceutical Regulatory Affairs & eCTD Compliance",
      operatingSystem: "Web",
      url: SITE_URL,
      description:
        "Pharmaceutical regulatory intelligence and eCTD dossier lifecycle platform connecting product registration, CDSCO/USFDA/EMA intelligence, ICH M4 CTD mapping, cross-document consistency verification, deficiency management, and AI regulatory assistance.",
      creator: { "@id": `${SITE_URL}/#organization` },
      publisher: { "@id": `${SITE_URL}/#organization` },
      featureList: [
        "Product Portfolio & Manufacturing Site Registry",
        "ICH M4 eCTD Modules 1–5 Dossier Management",
        "Regulatory Intelligence & Authority Version Comparison",
        "AI Evidence Traceability & Cross-Document Consistency",
        "Pharmaceutical Regulatory AI Assistant",
        "Change Control, Deficiency Response & Audit Reports (PDF/Excel)",
      ],
    },
    {
      "@type": "FAQPage",
      "@id": `${SITE_URL}/#faq`,
      mainEntity: [
        {
          "@type": "Question",
          name: "What is RA π (Regulatory & Pharma Intelligence)?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "RA π is an industrial pharmaceutical regulatory intelligence platform developed by AS WORKSTATION that connects product registrations, CDSCO/USFDA/EMA regulatory requirements, technical documents, ICH M4 eCTD dossier Modules 1–5, cross-document consistency checks, deficiency query responses, and audit-ready PDF and Excel reporting.",
          },
        },
        {
          "@type": "Question",
          name: "Who develops and maintains RA π?",
          acceptedAnswer: {
            "@type": "Answer",
            text: "RA π is developed by AS WORKSTATION (ASWS) for pharmaceutical Regulatory Affairs, Quality Assurance, CMC, and Pharmacovigilance operations.",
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
