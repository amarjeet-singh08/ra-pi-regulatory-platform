# UI/UX Engineering & Design Decisions
## Dossier Review — Pharmaceutical Submission Review (Version 3.0)

### 1. Executive Design Philosophy: Indian Pharmaceutical Regulatory Portal Standard
**Dossier Review** adopts the visual language and usability architecture of official Indian pharmaceutical and health-education regulatory portals — primarily inspired by **CDSCO SUGAM** (`cdscoonline.gov.in`), alongside **Pharmacy Council of India (PCI)** (`pci.gov.in`) and the **Department of Pharmaceuticals** (`pharma-dept.gov.in`) — grounded in **GIGW / NIC e-Governance** clarity on a crisp white `#FFFFFF` surface. Four original design mockups were generated and reviewed ahead of implementation (`Main Dashboard`, `Sources & Documents`, `Dossier Review`, and `CTD Modules & Gap Analysis`) to calibrate header hierarchy, table structure, and color discipline.

All pages clearly identify **Dossier Review** as an independent academic prototype (no official seals, National Emblem, or ministry claims).

| Dimension | Generic Dashboard / Earlier Revisions | Indian Pharmaceutical Regulatory Portal (v3.0) |
| :--- | :--- | :--- |
| **Header & Masthead** | Single plain banner bar. | Three-layer GIGW masthead: 4px subtle saffron/white/green hairline, single concise utility notice (`Dossier Review · Local academic prototype (non-official)`, `Skip to main content`, `ICH CTD (M1–M5)`), clean white masthead (`#0D3B66` geometric dossier mark, `Dossier Review` / `Pharmaceutical Submission Review`, stage & authority pills), and flush `#0D3B66` navbar synced with left navigation. |
| **Orientation & Hierarchy** | Flat headings without path trails. | Location breadcrumbs (`Home / Workspace / ...`) paired with `Step X of 4` badge pills on active workflow steps and a wrap-safe 4-stage progress bar (`1. Submission` to `4. Reports`). |
| **Workspace Empty State** | Decorative hero banner or repeated disclaimers. | Concise non-official prototype notice strip paired with the **Review Workflow** table (`Not started`, `Completed`, `Not ready`, `Needs review`, `Reviewed`, `Ready`) and collapsible **Submission Summary** once started. |
| **Sources & Documents** | Combined upload controls inside one frame. | Two clean panels: **Sample Dataset** (`8 records`) and **Document Upload** (`PDF or TXT`, optional dossier CSV checklist) above the collapsible **Official regulatory sources** directory (`Check link status`). |
| **Review & CTD Analysis** | Single stacked list with CTD summary collapsed inside an expander. | Top 4-column integer count summary (`Total Requirements`, `Available`, `Missing`, `Needs Review` — strictly integer counts, zero fake compliance scores) and structured **st.tabs**: **Requirements & Inspector** (6-col table + dark-navy `Requirement Inspection` panel + **Compare wording (TF-IDF)**) and **CTD Modules (M1–M5)** (`CTD Module Summary (M1–M5)`, `Discipline Breakdown`, and `Items Requiring Attention`). |
| **Notice & Attribution** | Permanent warning banner overlapping workspace content. | Initial modal dialog (`@st.dialog("Scope notice")`) paired with the footer badge **Powered by AS WORKSTATION**. |

---

## 2. Design System Tokens & Semantic Color Palette

### A. Surfaces, Masthead, and Hairlines
- **Main Canvas (`--canvas`):** `#FFFFFF` — Plain high-contrast workspace surface.
- **Secondary / Sidebar Surface (`--quiet`):** `#F4F6F9` with `#CBD5E1` border (`--line-soft`).
- **Institutional Navy (`--brand`):** `#0D3B66` horizontal navigation bar and panel accents, paired with active `#1D5FA8` (`--brand-bar`), `#F59E0B` (`--brand-gold`) active bottom border, and `#EEF4FB` notice/table tint (`--surface-blue`).
- **Structural Rules:** `--line` (`#94A3B8`) and `--line-hair` (`#E2E8F0`) for clean portal table separators.

### B. Typography & Accessibility Contrast
- **Primary Ink (`--ink`):** `#0B0C0C` on `#FFFFFF` (>19:1 contrast).
- **Muted Metadata Ink (`--muted`):** `#475569` (>7:1 contrast on white and `#F4F6F9`).
- **High-Visibility Focus (`--focus`):** `#FFDD00` keyboard focus highlight with `#0B0C0C` text/border contrast.
- **Font Stack:** `'Noto Sans', 'Segoe UI', system-ui, -apple-system, Roboto, Arial, sans-serif`.

### C. Regulatory Status Tags (GIGW / Accessibility Safe)
- **Available / Completed / Verified:** `#166534` on `#DCFCE7`
- **Missing / Gap identified:** `#991B1B` on `#FEE2E2`
- **Needs review / Pending review:** `#92400E` on `#FEF3C7`
- **Ready:** `#1E40AF` on `#DBEAFE`
- **Not started / Not ready / No items:** `#334155` on `#F1F5F9`
- *Rule:* Status is always conveyed via explicit text labels alongside border/tint hues.

---

## 3. Five-Section Information Flow

```text
[1. Workspace] ──────> [2. Submission] ──────> [3. Sources & Documents] ──────> [4. Review] ──────> [5. Reports]
   Review Workflow        Product Details         Sample Dataset (8)             KPI Integer Strip     Submission Summary
   Notice Strip           CDSCO / EMA / FDA       Document Upload (PDF/TXT/CSV)  Tab 1: Inspector      PDF / XLSX / CSV
   Submission Summary     Step 1 of 4             Official Sources Expander      Tab 2: CTD (M1–M5)    Step 4 of 4
```

---

## 4. Layout Architecture & Verified Cross-Viewport QA
1. **Desktop & Tablet (`chrome-devtools-mcp` live verification):** Inspected across `1440x900` (`1283px` inner) and `768x900` viewports covering empty Workspace, Submission, Sources & Documents, Review (`Requirements & Inspector` + `CTD Modules (M1–M5)` + TF-IDF similarity), Reports, and Academic notice dialog — zero horizontal overflow (`hOverflow: false`), zero HTML `<pre>` escape artifacts (`preCount: 0`), flush card/navbar alignment, and responsive 2x2 step indicator / multi-row top navigation wrapping on tablet panes.
2. **Material Symbols Icon Guard:** Preserved `[data-testid="stIconMaterial"]` and Material Symbols font-family selectors so sidebar toggle/expander glyphs render properly rather than ligature strings.

