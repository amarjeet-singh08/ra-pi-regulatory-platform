"""Minimal clean bootstrap initializer for RA pi (Zero default sample records).

Strict Guarantees:
- Never seeds sample/demo products, documents, dossiers, requirements, evidence, findings, changes, deficiencies, or tasks.
- Ensures only system structural definitions exist (RBAC role definitions, CTD regional Module 1 jurisdiction templates,
  and official authority bookmark links).
- Provisions strictly ONE initial Administrator login (`AS WORKSTATION` / `AS@WS`); all other user accounts, roles,
  passwords, products, and documents are created cleanly by users and stored locally.
"""

import json
import sqlite3

from backend.db.database import hash_password, utc_now


def _purge_legacy_demo_records(conn: sqlite3.Connection) -> None:
    """Remove any leftover legacy demo records if an older database exists on disk."""
    has_demo_orgs = conn.execute("SELECT COUNT(*) FROM organizations WHERE is_demo = 1").fetchone()[0]
    has_legacy_users = conn.execute("SELECT COUNT(*) FROM users WHERE id IN ('USR-001','USR-002','USR-003','USR-004','USR-005','USR-006','USR-007','USR-008')").fetchone()[0]
    if not has_demo_orgs and not has_legacy_users:
        return

    for tbl in (
        "copilot_messages", "copilot_conversations", "ai_processing_runs",
        "audit_events", "comments", "approvals", "reviews", "tasks",
        "response_drafts", "deficiency_queries", "regulatory_assessments", "change_events",
        "consistency_findings", "evidence_matches", "requirements",
        "document_chunks", "document_extraction_records", "document_versions", "documents",
        "ctd_sections", "ctd_dossiers",
        "regulatory_change_comparisons", "regulatory_provisions", "regulatory_versions", "regulatory_publications",
        "regulatory_deadlines", "product_registrations", "product_manufacturing_links",
        "product_compositions", "products", "manufacturing_sites",
        "users", "organizations",
    ):
        try:
            conn.execute(f"DELETE FROM {tbl}")
        except sqlite3.OperationalError:
            pass


def seed_database(conn: sqlite3.Connection, force: bool = False) -> bool:
    """Ensure minimal system definitions and single Administrator account exist without any default demo data."""
    _purge_legacy_demo_records(conn)
    now = utc_now()

    # 1. Default Workspace Organization (clean local container; zero demo entities inside)
    org_count = conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]
    if org_count == 0 or force:
        conn.execute(
            "INSERT OR IGNORE INTO organizations (id, name, code, country, environment_label, is_demo, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            ("ORG-001", "AS WORKSTATION", "ASWS", "India", "Regulatory Production", now),
        )

    # 2. Structural RBAC Roles & Permissions Catalog (no demo users!)
    roles = [
        ("ROLE-ADMIN", "System Administrator", "Full platform configuration, user account administration, audit oversight, and workspace management."),
        ("ROLE-RA-HEAD", "Regulatory Affairs Head", "Final RA sign-off authority across dossiers, variation filings, deficiency packages, and compliance governance."),
        ("ROLE-RA-MGR", "Regulatory Affairs Manager", "Leads dossier planning, task assignment, regulatory change assessment routing, and team review supervision."),
        ("ROLE-RA-REV", "Regulatory Affairs Reviewer", "Evaluates extracted requirements, verifies dossier evidence, manages CTD section completeness, and drafts query responses."),
        ("ROLE-QA-REV", "Quality Assurance Reviewer", "Reviews GMP, manufacturing site changes, specification consistency, and QA sign-off gates."),
        ("ROLE-CMC", "CMC Specialist", "Authors and verifies Module 3 quality specifications, analytical validation, stability, and manufacturing process impact."),
        ("ROLE-VIEWER", "Read-only Viewer", "Read-only inspection across workspaces, documents, requirements, and reports without mutation or approval rights."),
    ]
    conn.executemany("INSERT OR IGNORE INTO roles VALUES (?, ?, ?)", roles)

    permissions = [
        ("*", "Full administrative and operational workspace privileges"),
        ("read:all", "View operational modules inside assigned organization"),
        ("product:write", "Create and edit product profiles and registrations"),
        ("document:write", "Upload documents and create document versions"),
        ("requirement:review", "Accept, edit, reject, or mark requirements uncertain"),
        ("evidence:review", "Assess evidence matches and resolve consistency findings"),
        ("change:write", "Create change events and trigger AI impact assessment"),
        ("deficiency:write", "Upload deficiency queries and draft authority responses"),
        ("workflow:approve", "Perform final RA/QA approvals and close workflow tasks"),
        ("ai:use", "Run AI extraction, analysis, and RA π Assistant"),
        ("report:export", "Generate and export PDF, Excel, and CTD dossier packages"),
    ]
    conn.executemany("INSERT OR IGNORE INTO permissions VALUES (?, ?)", permissions)

    role_perms = [
        ("ROLE-ADMIN", "*"),
        ("ROLE-RA-HEAD", "read:all"), ("ROLE-RA-HEAD", "product:write"), ("ROLE-RA-HEAD", "document:write"),
        ("ROLE-RA-HEAD", "requirement:review"), ("ROLE-RA-HEAD", "evidence:review"), ("ROLE-RA-HEAD", "change:write"),
        ("ROLE-RA-HEAD", "deficiency:write"), ("ROLE-RA-HEAD", "workflow:approve"), ("ROLE-RA-HEAD", "ai:use"), ("ROLE-RA-HEAD", "report:export"),
        ("ROLE-RA-MGR", "read:all"), ("ROLE-RA-MGR", "product:write"), ("ROLE-RA-MGR", "document:write"),
        ("ROLE-RA-MGR", "requirement:review"), ("ROLE-RA-MGR", "evidence:review"), ("ROLE-RA-MGR", "change:write"),
        ("ROLE-RA-MGR", "deficiency:write"), ("ROLE-RA-MGR", "workflow:approve"), ("ROLE-RA-MGR", "ai:use"), ("ROLE-RA-MGR", "report:export"),
        ("ROLE-RA-REV", "read:all"), ("ROLE-RA-REV", "document:write"), ("ROLE-RA-REV", "requirement:review"),
        ("ROLE-RA-REV", "evidence:review"), ("ROLE-RA-REV", "deficiency:write"), ("ROLE-RA-REV", "ai:use"), ("ROLE-RA-REV", "report:export"),
        ("ROLE-QA-REV", "read:all"), ("ROLE-QA-REV", "evidence:review"), ("ROLE-QA-REV", "change:write"),
        ("ROLE-QA-REV", "workflow:approve"), ("ROLE-QA-REV", "ai:use"), ("ROLE-QA-REV", "report:export"),
        ("ROLE-CMC", "read:all"), ("ROLE-CMC", "product:write"), ("ROLE-CMC", "document:write"),
        ("ROLE-CMC", "evidence:review"), ("ROLE-CMC", "change:write"), ("ROLE-CMC", "ai:use"), ("ROLE-CMC", "report:export"),
        ("ROLE-VIEWER", "read:all"), ("ROLE-VIEWER", "report:export"),
    ]
    conn.executemany("INSERT OR IGNORE INTO role_permissions VALUES (?, ?)", role_perms)

    # 3. Single Built-In Administrator Account (AS WORKSTATION / AS@WS)
    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0 or force:
        conn.execute(
            """
            INSERT OR IGNORE INTO users (
                id, organization_id, role_id, username, password_hash,
                full_name, email, title, department, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                "USR-ADMIN-001",
                "ORG-001",
                "ROLE-ADMIN",
                "AS WORKSTATION",
                hash_password("AS@WS"),
                "AS WORKSTATION",
                "admin@asworkstation.local",
                "Workspace Administrator",
                "Administration",
                now,
            ),
        )

    # 4. Regional CTD Module 1 Templates (structural standards, zero user records)
    jurisdictions = [
        (
            "JUR-IN",
            "India — CDSCO",
            "IN",
            json.dumps([
                {"code": "1.0", "title": "1.0 Covering Letter & Fee Chalan (Form CT-21 / Form 44)"},
                {"code": "1.1", "title": "1.1 Table of Contents (CDSCO e-Submission Index)"},
                {"code": "1.2", "title": "1.2 Application Forms (CT-04 / CT-23 / Import & Registration Form 40)"},
                {"code": "1.3", "title": "1.3 Prescribing Information, Carton & Label Artwork (Schedule H / NRx)"},
                {"code": "1.4", "title": "1.4 Expert Summaries & Curriculum Vitae"},
                {"code": "1.5", "title": "1.5 Manufacturing Site License (Form 28/25) & WHO-GMP Certificate"},
                {"code": "1.6", "title": "1.6 Post-Approval Commitments & Pharmacovigilance Plan (PvPI)"},
            ]),
        ),
        (
            "JUR-US",
            "United States — US FDA",
            "US",
            json.dumps([
                {"code": "1.1", "title": "1.1 Forms — FDA Form 356h & User Fee Cover Sheet (GDUFA/PDUFA)"},
                {"code": "1.2", "title": "1.2 Cover Letters & Debarment Certification"},
                {"code": "1.3", "title": "1.3 Administrative Information & DMF Letters of Authorization"},
                {"code": "1.12", "title": "1.12 Other Correspondence & Environmental Analysis Exclusion"},
                {"code": "1.14", "title": "1.14 Labeling — SPL (Structured Product Labeling) & Carton/Container"},
            ]),
        ),
        (
            "JUR-EU",
            "European Union — EMA",
            "EU",
            json.dumps([
                {"code": "1.0", "title": "1.0 Cover Letter & EU Validation Checklist"},
                {"code": "1.2", "title": "1.2 EU Electronic Application Form (eAF)"},
                {"code": "1.3", "title": "1.3 Product Information (SmPC, Labelling, Package Leaflet — QRD Template)"},
                {"code": "1.4", "title": "1.4 Information about Experts (Quality, Nonclinical, Clinical)"},
                {"code": "1.6", "title": "1.6 Environmental Risk Assessment (ERA)"},
                {"code": "1.8", "title": "1.8 Pharmacovigilance System Summary (PSMF) & Risk Management Plan (RMP)"},
            ]),
        ),
        (
            "JUR-WHO",
            "WHO Prequalification",
            "WHO",
            json.dumps([
                {"code": "1.0", "title": "1.0 Cover Letter & WHO PQT Product Screening Form"},
                {"code": "1.2", "title": "1.2 Quality Information Summary (QIS-FPP)"},
                {"code": "1.3", "title": "1.3 Product Information (SmPC, PIL, Label)"},
                {"code": "1.5", "title": "1.5 Site Master File & WHO-GMP Status"},
            ]),
        ),
    ]
    conn.executemany("INSERT OR IGNORE INTO jurisdictions VALUES (?, ?, ?, ?)", jurisdictions)

    # 5. Public Official Regulatory Authority Reference Directory (static official portal URLs)
    authorities = [
        ("AUTH-CDSCO", "CDSCO", "Central Drugs Standard Control Organization", "India (National)", "https://cdsco.gov.in/", json.dumps(["New Drugs & Clinical Trials Rules", "CTD Format Guidance", "Form CT-23 / Form 44 Checklists", "Nitrosamine & Quality Alerts"]), "Official Public Portal", "—", "Primary national regulatory authority under the Drugs and Cosmetics Act, 1940 and Rules, 1945."),
        ("AUTH-MOHFW", "MoHFW", "Ministry of Health and Family Welfare", "India (Federal Ministry)", "https://mohfw.gov.in/", json.dumps(["Statutory Gazette Notifications", "NDCT Rules Amendments", "Schedule M & GMP Revisions"]), "Official Public Portal", "—", "Issues statutory notifications and rules amending the Drugs Rules and New Drugs & Clinical Trials Rules."),
        ("AUTH-DOP", "DoP", "Department of Pharmaceuticals", "India (Ministry of Chemicals & Fertilizers)", "https://pharma-dept.gov.in/", json.dumps(["DPCO Pricing Orders", "Uniform Code for Pharmaceutical Marketing Practices", "PLI & Bulk Drug Policies"]), "Official Public Portal", "—", "Oversees pharmaceutical sector policy, pricing regulation (NPPA/DPCO), and API manufacturing schemes."),
        ("AUTH-IPC", "IPC", "Indian Pharmacopoeia Commission", "India (Pharmacopoeial Standards)", "https://www.ipc.gov.in/", json.dumps(["IP Monographs & General Chapters", "Pharmacovigilance Programme of India (PvPI)", "Reference Standards Updates"]), "Official Public Portal", "—", "Publishes Indian Pharmacopoeia (IP) quality monographs and operates the National Coordination Centre for PvPI."),
        ("AUTH-ICH", "ICH", "International Council for Harmonisation", "Global Harmonised Standards", "https://www.ich.org/", json.dumps(["M4 CTD / eCTD Structure", "Q1–Q14 Quality Guidelines", "E6(R3) GCP & E2E Pharmacovigilance", "M7 Mutagenic Impurities"]), "Official Public Portal", "—", "Defines harmonised ICH M4 CTD architecture and Q/S/E/M technical guidelines globally adopted."),
        ("AUTH-WHO", "WHO", "World Health Organization — Prequalification & Norms", "Global / UN Prequalification", "https://extranet.who.int/prequal/", json.dumps(["WHO GMP Technical Report Series", "WHO PQT/MED Dossier Guidance", "Stability Testing Zones IVa/IVb"]), "Official Public Portal", "—", "Provides prequalification norms and Zone IVb climatic stability standards critical for tropical regions."),
        ("AUTH-FDA", "US FDA", "U.S. Food and Drug Administration (CDER)", "United States", "https://www.fda.gov/drugs", json.dumps(["21 CFR Part 314 ANDA/NDA", "CDER Quality & BE Guidances", "eCTD Technical Conformance Guide"]), "Official Public Portal", "—", "Publishes FDA CDER guidance documents covering ANDA filing, dissolution, bioequivalence, and nitrosamines."),
        ("AUTH-EMA", "EMA", "European Medicines Agency", "European Union", "https://www.ema.europa.eu/", json.dumps(["EU Module 1 & eAF Guidance", "CHMP Quality/Clinical Scientific Guidelines", "Variations Classification Regulation (EC) 1234/2008"]), "Official Public Portal", "—", "Coordinates centralised human medicine evaluations, variation guidelines, and QRD labelling templates."),
    ]
    conn.executemany("INSERT OR IGNORE INTO regulatory_authorities VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", authorities)

    return True
