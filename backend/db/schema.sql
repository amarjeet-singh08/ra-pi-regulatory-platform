-- RA pi — Normalized Enterprise Relational Schema (SQLite Runtime)
-- Implements strict organization-level isolation across all operational workflows.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS organizations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL,
    environment_label TEXT NOT NULL DEFAULT 'Demonstration Tenant',
    is_demo INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS roles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS permissions (
    code TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_code TEXT NOT NULL REFERENCES permissions(code) ON DELETE CASCADE,
    PRIMARY KEY (role_id, permission_code)
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    role_id TEXT NOT NULL REFERENCES roles(id),
    username TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    title TEXT NOT NULL,
    department TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS jurisdictions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    region_code TEXT NOT NULL,
    module1_profile_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS manufacturing_sites (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    site_code TEXT NOT NULL,
    name TEXT NOT NULL,
    country TEXT NOT NULL,
    city TEXT NOT NULL,
    gmp_status TEXT NOT NULL,
    dosage_lines TEXT NOT NULL,
    last_inspection_date TEXT,
    is_demo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_code TEXT NOT NULL,
    product_name TEXT NOT NULL,
    generic_name TEXT NOT NULL,
    brand_name TEXT,
    dosage_form TEXT NOT NULL,
    strength TEXT NOT NULL,
    route_of_admin TEXT NOT NULL,
    api_name TEXT NOT NULL,
    api_manufacturer TEXT NOT NULL,
    manufacturing_site_id TEXT REFERENCES manufacturing_sites(id),
    product_category TEXT NOT NULL,
    therapeutic_area TEXT,
    regulatory_markets_json TEXT NOT NULL,
    registration_status TEXT NOT NULL,
    product_owner TEXT NOT NULL,
    shelf_life TEXT,
    storage_condition TEXT,
    packaging_description TEXT,
    is_demo INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_compositions (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    ingredient_name TEXT NOT NULL,
    role_type TEXT NOT NULL,
    pharmacopoeial_grade TEXT NOT NULL,
    qty_per_unit TEXT NOT NULL,
    supplier_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_manufacturing_links (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    site_id TEXT NOT NULL REFERENCES manufacturing_sites(id) ON DELETE CASCADE,
    manufacturing_role TEXT NOT NULL,
    batch_size TEXT NOT NULL,
    approval_reference TEXT
);

CREATE TABLE IF NOT EXISTS product_registrations (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    jurisdiction_id TEXT NOT NULL REFERENCES jurisdictions(id),
    authority_name TEXT NOT NULL,
    application_type TEXT NOT NULL,
    dossier_ref TEXT NOT NULL,
    registration_number TEXT,
    status TEXT NOT NULL,
    submitted_date TEXT,
    next_renewal_date TEXT,
    owner_name TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS regulatory_authorities (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    official_website TEXT NOT NULL,
    document_categories_json TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    latest_indexed_update TEXT NOT NULL,
    notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regulatory_publications (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    authority_id TEXT NOT NULL REFERENCES regulatory_authorities(id),
    title TEXT NOT NULL,
    document_number TEXT NOT NULL,
    category TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    publication_date TEXT NOT NULL,
    effective_date TEXT,
    current_version TEXT NOT NULL,
    status TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_classification TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    summary TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS regulatory_versions (
    id TEXT PRIMARY KEY,
    publication_id TEXT NOT NULL REFERENCES regulatory_publications(id) ON DELETE CASCADE,
    version_label TEXT NOT NULL,
    published_date TEXT NOT NULL,
    full_text TEXT NOT NULL,
    is_current INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS regulatory_provisions (
    id TEXT PRIMARY KEY,
    publication_id TEXT NOT NULL REFERENCES regulatory_publications(id) ON DELETE CASCADE,
    version_id TEXT NOT NULL REFERENCES regulatory_versions(id) ON DELETE CASCADE,
    section_ref TEXT NOT NULL,
    page_ref TEXT NOT NULL,
    provision_type TEXT NOT NULL,
    discipline TEXT NOT NULL,
    provision_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regulatory_change_comparisons (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    publication_id TEXT NOT NULL REFERENCES regulatory_publications(id) ON DELETE CASCADE,
    previous_version TEXT NOT NULL,
    updated_version TEXT NOT NULL,
    added_clauses_json TEXT NOT NULL,
    removed_clauses_json TEXT NOT NULL,
    modified_clauses_json TEXT NOT NULL,
    affected_disciplines_json TEXT NOT NULL,
    affected_product_ids_json TEXT NOT NULL,
    impact_explanation TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    review_status TEXT NOT NULL,
    reviewed_by TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ctd_dossiers (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    dossier_code TEXT NOT NULL,
    title TEXT NOT NULL,
    jurisdiction_id TEXT NOT NULL REFERENCES jurisdictions(id),
    ectd_sequence TEXT NOT NULL DEFAULT '0000',
    submission_type TEXT NOT NULL,
    status TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ctd_sections (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    dossier_id TEXT NOT NULL REFERENCES ctd_dossiers(id) ON DELETE CASCADE,
    module_number INTEGER NOT NULL,
    section_code TEXT NOT NULL,
    section_title TEXT NOT NULL,
    is_regional_m1 INTEGER NOT NULL DEFAULT 0,
    completeness_status TEXT NOT NULL DEFAULT 'Needs Review',
    reviewer_comment TEXT DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    dossier_id TEXT REFERENCES ctd_dossiers(id) ON DELETE SET NULL,
    ctd_section_id TEXT REFERENCES ctd_sections(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_format TEXT NOT NULL,
    regulatory_market TEXT NOT NULL,
    ctd_module TEXT NOT NULL,
    document_category TEXT NOT NULL,
    current_version TEXT NOT NULL DEFAULT 'v1.0',
    status TEXT NOT NULL DEFAULT 'Pending Review',
    owner_name TEXT NOT NULL,
    upload_date TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'Company Technical Document (Demo)',
    is_demo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS document_versions (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    version_label TEXT NOT NULL,
    is_current INTEGER NOT NULL DEFAULT 1,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    sha256_checksum TEXT NOT NULL,
    storage_path TEXT NOT NULL DEFAULT '',
    page_count INTEGER NOT NULL DEFAULT 1,
    uploaded_by TEXT NOT NULL,
    uploaded_at TEXT NOT NULL,
    review_status TEXT NOT NULL,
    change_summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS document_extraction_records (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    version_id TEXT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
    pipeline_stages_json TEXT NOT NULL,
    extracted_text_preview TEXT NOT NULL,
    detected_tables_json TEXT NOT NULL,
    extraction_warnings_json TEXT NOT NULL,
    metadata_json TEXT NOT NULL,
    is_scanned INTEGER NOT NULL DEFAULT 0,
    processed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    version_id TEXT NOT NULL REFERENCES document_versions(id) ON DELETE CASCADE,
    product_id TEXT,
    ctd_module TEXT NOT NULL,
    page_number INTEGER NOT NULL DEFAULT 1,
    section_heading TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    chunk_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS requirements (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE SET NULL,
    publication_id TEXT REFERENCES regulatory_publications(id) ON DELETE SET NULL,
    document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    authority_name TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    source_doc_name TEXT NOT NULL,
    source_doc_version TEXT NOT NULL,
    original_section TEXT NOT NULL,
    page_ref TEXT NOT NULL,
    requirement_text TEXT NOT NULL,
    requirement_category TEXT NOT NULL,
    discipline TEXT NOT NULL,
    suggested_ctd_module TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Medium',
    applicability_explanation TEXT NOT NULL,
    effective_date TEXT DEFAULT '',
    exceptions_note TEXT DEFAULT '',
    extraction_method TEXT NOT NULL,
    ai_generated INTEGER NOT NULL DEFAULT 0,
    review_status TEXT NOT NULL DEFAULT 'Pending Review',
    reviewer_comments TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence_matches (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE CASCADE,
    dossier_id TEXT REFERENCES ctd_dossiers(id) ON DELETE SET NULL,
    requirement_id TEXT NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
    matched_document_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    matched_doc_title TEXT NOT NULL,
    matched_doc_version TEXT NOT NULL,
    page_ref TEXT NOT NULL,
    section_ref TEXT NOT NULL,
    extracted_evidence TEXT NOT NULL,
    match_explanation TEXT NOT NULL,
    retrieval_signals_json TEXT NOT NULL,
    uncertainty_note TEXT NOT NULL,
    assessment_status TEXT NOT NULL,
    ai_generated INTEGER NOT NULL DEFAULT 1,
    reviewer_name TEXT DEFAULT '',
    reviewer_comments TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS consistency_findings (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    attribute_category TEXT NOT NULL,
    doc_a_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    doc_a_title TEXT NOT NULL,
    doc_a_ref TEXT NOT NULL,
    doc_a_value TEXT NOT NULL,
    doc_b_id TEXT REFERENCES documents(id) ON DELETE SET NULL,
    doc_b_title TEXT NOT NULL,
    doc_b_ref TEXT NOT NULL,
    doc_b_value TEXT NOT NULL,
    severity TEXT NOT NULL,
    ai_explanation TEXT NOT NULL,
    investigation_status TEXT NOT NULL DEFAULT 'Open Finding',
    resolution_notes TEXT NOT NULL DEFAULT '',
    assigned_to TEXT DEFAULT '',
    ai_generated INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS change_events (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    change_category TEXT NOT NULL,
    title TEXT NOT NULL,
    existing_state TEXT NOT NULL,
    proposed_state TEXT NOT NULL,
    reason TEXT NOT NULL,
    supporting_doc_ids_json TEXT NOT NULL,
    proposed_date TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    reviewer_name TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regulatory_assessments (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    change_event_id TEXT NOT NULL REFERENCES change_events(id) ON DELETE CASCADE,
    affected_products_json TEXT NOT NULL,
    affected_registrations_json TEXT NOT NULL,
    relevant_ctd_sections_json TEXT NOT NULL,
    related_doc_ids_json TEXT NOT NULL,
    evidence_requiring_review_json TEXT NOT NULL,
    applicable_provisions_json TEXT NOT NULL,
    draft_impact_report TEXT NOT NULL,
    suggested_tasks_json TEXT NOT NULL,
    suggested_variation_type TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    review_decision TEXT NOT NULL DEFAULT 'Awaiting RA/QA Review',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS deficiency_queries (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    authority_name TEXT NOT NULL,
    letter_reference TEXT NOT NULL,
    question_number TEXT NOT NULL,
    question_text TEXT NOT NULL,
    category TEXT NOT NULL,
    ctd_section_ref TEXT NOT NULL,
    existing_evidence_json TEXT NOT NULL,
    required_additional_docs_json TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS response_drafts (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    deficiency_id TEXT NOT NULL REFERENCES deficiency_queries(id) ON DELETE CASCADE,
    version_number INTEGER NOT NULL DEFAULT 1,
    draft_text TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    created_by TEXT NOT NULL,
    approved_by TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    task_type TEXT NOT NULL,
    title TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    assigned_to_user_id TEXT REFERENCES users(id),
    assigned_role TEXT NOT NULL,
    priority TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    reviewer_user_id TEXT REFERENCES users(id),
    reviewer_name TEXT NOT NULL,
    reviewer_role TEXT NOT NULL,
    decision TEXT NOT NULL,
    comments TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS comments (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    author_name TEXT NOT NULL,
    author_role TEXT NOT NULL,
    comment_text TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    approver_user_id TEXT REFERENCES users(id),
    approver_name TEXT NOT NULL,
    approver_role TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    rationale TEXT NOT NULL,
    approved_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id TEXT,
    actor_name TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action_type TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    summary TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_processing_runs (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    service_name TEXT NOT NULL,
    model_used TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    status TEXT NOT NULL,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    token_estimate INTEGER NOT NULL DEFAULT 0,
    error_message TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_source_references (
    id TEXT PRIMARY KEY,
    ai_run_id TEXT NOT NULL REFERENCES ai_processing_runs(id) ON DELETE CASCADE,
    document_id TEXT,
    chunk_id TEXT,
    doc_title TEXT NOT NULL,
    section_ref TEXT NOT NULL,
    page_ref TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS copilot_conversations (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    product_id TEXT DEFAULT '',
    document_id TEXT DEFAULT '',
    source_filter TEXT DEFAULT 'All Authorized Sources',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS copilot_messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES copilot_conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content_markdown TEXT NOT NULL,
    structured_json TEXT DEFAULT '{}',
    feedback TEXT DEFAULT '',
    execution_mode TEXT DEFAULT 'openrouter',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regulatory_deadlines (
    id TEXT PRIMARY KEY,
    organization_id TEXT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    product_id TEXT REFERENCES products(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    due_date TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL,
    owner_name TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_org ON products(organization_id);
CREATE INDEX IF NOT EXISTS idx_docs_org_prod ON documents(organization_id, product_id);
CREATE INDEX IF NOT EXISTS idx_chunks_org_doc ON document_chunks(organization_id, document_id);
CREATE INDEX IF NOT EXISTS idx_reqs_org_prod ON requirements(organization_id, product_id);
CREATE INDEX IF NOT EXISTS idx_evidence_org_req ON evidence_matches(organization_id, requirement_id);
CREATE INDEX IF NOT EXISTS idx_consistency_org_prod ON consistency_findings(organization_id, product_id);
CREATE INDEX IF NOT EXISTS idx_changes_org_prod ON change_events(organization_id, product_id);
CREATE INDEX IF NOT EXISTS idx_deficiencies_org ON deficiency_queries(organization_id, product_id);
CREATE INDEX IF NOT EXISTS idx_tasks_org_status ON tasks(organization_id, status);
CREATE INDEX IF NOT EXISTS idx_audit_org_time ON audit_events(organization_id, created_at);
