import React from "react";
import Link from "next/link";

export interface GuideFaq {
  question: string;
  answer: string;
}

interface PublicGuideLayoutProps {
  title: string;
  breadcrumb: string;
  directAnswer: string;
  canonicalPath: string;
  faqs: GuideFaq[];
  children: React.ReactNode;
}

const SITE_URL = "https://ra-pi-app-production.up.railway.app";

export default function PublicGuideLayout({
  title,
  breadcrumb,
  directAnswer,
  canonicalPath,
  faqs,
  children,
}: PublicGuideLayoutProps) {
  const schema = {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "TechArticle",
        headline: title,
        description: directAnswer,
        url: `${SITE_URL}${canonicalPath}`,
        keywords:
          "RA π, RA PI, RA pi, ra pi, Pharmaceutical Regulatory & eCTD Platform, Regulatory & Pharma Intelligence, Regulatory and Pharmacy Intelligence, AS WORKSTATION",
        isPartOf: { "@id": `${SITE_URL}/#website` },
        about: { "@id": `${SITE_URL}/#software` },
        author: { "@type": "Organization", "@id": `${SITE_URL}/#organization`, name: "AS WORKSTATION", url: SITE_URL },
        publisher: { "@type": "Organization", "@id": `${SITE_URL}/#organization`, name: "AS WORKSTATION", url: SITE_URL },
      },
      ...(faqs.length > 0
        ? [
            {
              "@type": "FAQPage",
              mainEntity: faqs.map((f) => ({
                "@type": "Question",
                name: f.question,
                acceptedAnswer: { "@type": "Answer", text: f.answer },
              })),
            },
          ]
        : []),
    ],
  };

  return (
    <div style={{ minHeight: "100vh", background: "#F5F6F7", display: "flex", flexDirection: "column" }}>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(schema) }} />

      <header
        style={{
          background: "#FFFFFF",
          borderBottom: "2px solid #1B365D",
          padding: "10px 24px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          flexWrap: "wrap",
        }}
      >
        <Link href="/" style={{ display: "flex", alignItems: "center", gap: 10, textDecoration: "none" }}>
          <img src="/assets/ra-pi-emblem.png" alt="RA π" width={30} height={30} style={{ objectFit: "contain" }} />
          <div>
            <div style={{ fontWeight: 700, fontSize: 16, color: "#1B365D" }}>RA π</div>
            <div style={{ fontSize: 10, fontWeight: 600, letterSpacing: "0.08em", color: "#556B82" }}>
              REGULATORY &amp; PHARMA INTELLIGENCE
            </div>
          </div>
        </Link>

        <nav aria-label="Public Solutions Navigation" style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
          <Link href="/solutions" className="sap-btn sap-btn-sm">
            All Solutions
          </Link>
          <Link href="/solutions/ectd-dossier" className="sap-btn sap-btn-sm">
            eCTD Modules 1–5
          </Link>
          <Link href="/solutions/zone-ivb-stability" className="sap-btn sap-btn-sm">
            Zone IVb Stability
          </Link>
          <Link href="/solutions/nitrosamine-assessment" className="sap-btn sap-btn-sm">
            Nitrosamines (ICH M7)
          </Link>
          <Link href="/solutions/gmp-oos-capa" className="sap-btn sap-btn-sm">
            GMP / OOS / CAPA
          </Link>
          <Link href="/" className="sap-btn sap-btn-sm sap-btn-primary">
            Sign in to RA π
          </Link>
        </nav>
      </header>

      <main style={{ flex: 1, maxWidth: 980, width: "100%", margin: "0 auto", padding: "24px 20px" }}>
        <div className="sap-breadcrumb" style={{ marginBottom: 8 }}>
          <Link href="/" style={{ color: "#0A6ED1", textDecoration: "none" }}>RA π</Link>
          <span>/</span>
          <Link href="/solutions" style={{ color: "#0A6ED1", textDecoration: "none" }}>Solutions</Link>
          {breadcrumb !== "Solutions" && (
            <>
              <span>/</span>
              <strong>{breadcrumb}</strong>
            </>
          )}
        </div>

        <article className="sap-panel" style={{ marginBottom: 16 }}>
          <div className="sap-panel-body" style={{ padding: "22px 24px", display: "flex", flexDirection: "column", gap: 16 }}>
            <header>
              <h1 className="sap-page-title" style={{ fontSize: 22, marginBottom: 8 }}>
                {title}
              </h1>
              <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6, color: "#1E293B", background: "#F0F7FF", borderLeft: "3px solid #0A6ED1", padding: "10px 14px", borderRadius: 4 }}>
                {directAnswer}
              </p>
            </header>

            {children}

            {faqs.length > 0 && (
              <section style={{ borderTop: "1px solid #E2E8F0", paddingTop: 14 }}>
                <h2 style={{ fontSize: 16, fontWeight: 600, color: "#1B365D", margin: "0 0 10px" }}>
                  Frequently Asked Questions
                </h2>
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {faqs.map((faq) => (
                    <div key={faq.question} style={{ border: "1px solid #E2E8F0", borderRadius: 6, padding: "10px 14px", background: "#FFFFFF" }}>
                      <h3 style={{ margin: "0 0 4px", fontSize: 13.5, fontWeight: 600, color: "#1B365D" }}>
                        {faq.question}
                      </h3>
                      <p style={{ margin: 0, fontSize: 13, lineHeight: 1.55, color: "#334155" }}>{faq.answer}</p>
                    </div>
                  ))}
                </div>
              </section>
            )}

            <div style={{ borderTop: "1px solid #E2E8F0", paddingTop: 14, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
              <span style={{ fontSize: 12.5, color: "#556B82" }}>
                Apply these standards inside <strong>RA π</strong> for automated document tracing, consistency audits, and exportable compliance reports.
              </span>
              <Link href="/" className="sap-btn sap-btn-primary">
                Launch RA π Platform
              </Link>
            </div>
          </div>
        </article>
      </main>

      <footer className="sap-footer">
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
          <strong>RA π (RA PI)</strong>
          <span>· Pharmaceutical Regulatory &amp; eCTD Platform · Regulatory and Pharmacy Intelligence</span>
        </div>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 12, color: "#556B82" }}>
          <img src="/assets/asws-logo.png" alt="ASWS" style={{ height: 14, width: "auto" }} />
          <span>Developer Organization: <strong style={{ color: "#1B365D" }}>AS WORKSTATION</strong></span>
        </span>
      </footer>
    </div>
  );
}
