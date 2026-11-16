import type { Metadata } from "next";
import "./globals.css";
import { SessionProvider } from "@/lib/session";
import AppShell from "@/components/AppShell";

export const metadata: Metadata = {
  title: "RA π — Regulatory & Pharma Intelligence",
  description: "Enterprise Pharmaceutical Regulatory Intelligence & Dossier Lifecycle Platform",
  icons: {
    icon: [
      { url: "/assets/favicon.ico" },
      { url: "/assets/favicon.png", type: "image/png" },
    ],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <SessionProvider>
          <AppShell>{children}</AppShell>
        </SessionProvider>
      </body>
    </html>
  );
}
