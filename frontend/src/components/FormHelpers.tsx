"use client";

import React from "react";
import { Info } from "lucide-react";

/** Calm single-line SAP Fiori-style guidance hint shown across workspace sections. */
export function SectionHint({ text }: { text: string }) {
  return (
    <div className="sap-hint-bar" role="note">
      <Info size={14} style={{ color: "#0A6ED1", flexShrink: 0 }} />
      <span>{text}</span>
    </div>
  );
}

/** SAP Fiori Form Element wrapper with leading required marker and optional input hint. */
export function FormField({
  label,
  required = false,
  hint,
  fullWidth = false,
  children,
}: {
  label: string;
  required?: boolean;
  hint?: string;
  fullWidth?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div style={fullWidth ? { gridColumn: "1 / -1" } : undefined}>
      <label className="sap-label">
        {required && <span className="sap-req">*</span>}
        {label}
      </label>
      {children}
      {hint && <div className="sap-field-hint">{hint}</div>}
    </div>
  );
}
