"""Provider-independent OpenRouter AI Service Gateway & Deterministic Fallback Engine.

Implements all 9 AI services specified in the Master Development Plan:
1. Regulatory summarization
2. Requirement extraction
3. Regulatory classification
4. Applicability assessment
5. Evidence matching
6. Consistency analysis
7. Change impact assessment
8. Deficiency response drafting
9. Copilot RAG conversation

Security & Reliability Guarantees:
- API key remains strictly server-side (loaded via backend.config.settings).
- Request timeout, 429 rate-limit fallback across verified free OpenRouter models,
  and deterministic offline fallback mode when API key is missing or gateway unavailable.
- Structured JSON extraction & schema validation before returning or saving records.
- Every AI run is recorded in ai_processing_runs and cited chunks in ai_source_references
  without storing API secrets or full confidential document dumps.
"""

import json
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from backend.config import settings
from backend.db.database import new_id, utc_now
from backend.services.retrieval_service import retrieve_relevant_chunks
from src.classifier import classify_requirement
from src.ctd_mapping import suggest_ctd_module
from src.requirement_extractor import extract_candidate_requirements


ALLOWED_DISCIPLINES = ["Quality/CMC", "Clinical", "Non-clinical", "Labelling", "GMP", "Needs review"]
ALLOWED_REQ_CATEGORIES = [
    "Mandatory Requirement",
    "Recommended Practice",
    "Conditional Requirement",
    "Product-Specific Requirement",
    "Market-Specific Requirement",
    "Submission-Related Requirement",
    "Effective Date",
    "Exception",
    "Supporting Documentation Requirement",
]


def _extract_json_block(raw: str) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    cleaned = raw.strip()
    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    m = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if m:
        try:
            parsed = json.loads(m.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return None
    return None


def _log_ai_run(
    conn: sqlite3.Connection,
    organization_id: str,
    service_name: str,
    model_used: str,
    execution_mode: str,
    status: str,
    latency_ms: int,
    token_estimate: int = 0,
    error_message: str = "",
    cited_chunks: Optional[List[Dict[str, Any]]] = None,
) -> str:
    run_id = new_id("AIR")
    conn.execute(
        """
        INSERT INTO ai_processing_runs (
            id, organization_id, service_name, model_used, execution_mode,
            status, latency_ms, token_estimate, error_message, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            organization_id,
            service_name,
            model_used,
            execution_mode,
            status,
            latency_ms,
            token_estimate,
            (error_message or "")[:400],
            utc_now(),
        ),
    )
    if cited_chunks:
        for c in cited_chunks:
            conn.execute(
                """
                INSERT INTO ai_source_references (
                    id, ai_run_id, document_id, chunk_id, doc_title, section_ref, page_ref
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("REF"),
                    run_id,
                    c.get("document_id"),
                    c.get("chunk_id"),
                    c.get("doc_title", "Retrieved Source"),
                    c.get("section_heading", c.get("section_ref", "—")),
                    str(c.get("page_number", c.get("page_ref", "—"))),
                ),
            )
    return run_id


def call_openrouter_json(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 900,
    temperature: float = 0.15,
) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """Invoke OpenRouter Chat Completions server-side across configured primary + fallback models."""
    api_key = settings.openrouter_api_key
    if not api_key or api_key.startswith("your-"):
        return None, {
            "execution_mode": "Local Rule Engine",
            "model_used": "Local Rule Engine",
            "status": "Local Rule Analysis",
            "latency_ms": 0,
            "error": "",
        }

    models_to_try = [settings.openrouter_model] + [
        m for m in settings.openrouter_fallback_models if m != settings.openrouter_model
    ]

    last_err = ""
    t0 = time.perf_counter()
    for model in models_to_try:
        if (time.perf_counter() - t0) > 28.0:
            break
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "RA pi Enterprise Regulatory Intelligence",
            }
            models_payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": max(max_tokens, 2400),
                "temperature": temperature,
            }
            with httpx.Client(timeout=min(settings.openrouter_timeout, 15.0)) as client:
                resp = client.post(settings.openrouter_base_url, headers=headers, json=models_payload)

            if resp.status_code == 429:
                if "free-models-per-day" in resp.text or "daily" in resp.text.lower():
                    last_err = "Daily free-tier limit reached; using built-in synthesis engine."
                    break
                last_err = f"Model {model} returned 429 rate-limit; switched to fallback."
                continue
            if resp.status_code >= 400:
                last_err = f"HTTP {resp.status_code} from {model}"
                continue

            data = resp.json()
            choice = (data.get("choices") or [{}])[0]
            msg = choice.get("message") or {}
            content = (msg.get("content") or "").strip()
            reasoning = (msg.get("reasoning") or "").strip()
            parsed = _extract_json_block(content)
            if parsed is None and reasoning:
                parsed = _extract_json_block(reasoning)
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            usage = data.get("usage") or {}
            tokens = int(usage.get("total_tokens", 0) or 0)

            if parsed is not None:
                return parsed, {
                    "execution_mode": "AI Assistant",
                    "model_used": "RA π AI Engine",
                    "status": "Completed",
                    "latency_ms": elapsed_ms,
                    "token_estimate": tokens,
                    "error": "",
                }
            # Allow plain text fallback parsed softly if model didn't wrap JSON cleanly
            if content:
                return {"raw_text": content}, {
                    "execution_mode": "AI Assistant",
                    "model_used": "RA π AI Engine",
                    "status": "Completed",
                    "latency_ms": elapsed_ms,
                    "token_estimate": tokens,
                    "error": "",
                }
            last_err = "Empty model payload"
        except Exception:
            last_err = "Request timeout"
            continue

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return None, {
        "execution_mode": "Local Rule Engine",
        "model_used": "Local Rule Engine",
        "status": "Local Rule Fallback",
        "latency_ms": elapsed_ms,
        "token_estimate": 0,
        "error": last_err or "Switched to deterministic rule engine",
    }


# ---------------------------------------------------------------------------
# 1. Regulatory Summarization & 2/3/4 Extraction / Classification / Applicability
# ---------------------------------------------------------------------------
def summarize_regulatory_text(
    conn: sqlite3.Connection,
    organization_id: str,
    title: str,
    text: str,
) -> Dict[str, Any]:
    sys_p = (
        "You are an enterprise Pharmaceutical Regulatory Affairs AI analyst for RA pi. "
        "Distinguish evidence from interpretation, do not invent regulatory provisions, and reply ONLY with JSON keys: "
        '{"executive_summary": str, "key_obligations": [str], "affected_disciplines": [str], "uncertainty_note": str}'
    )
    usr_p = f"Document Title: {title}\n\nExcerpt:\n{text[:4500]}"
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=600)
    if not parsed or "executive_summary" not in parsed:
        # Local deterministic fallback
        lines = [ln.strip() for ln in text.splitlines() if len(ln.strip()) > 20][:4]
        parsed = {
            "executive_summary": (parsed or {}).get("raw_text") or (f"Local fallback summary for {title}: " + " ".join(lines[:2])),
            "key_obligations": lines[:3] or ["Review full source text manually."],
            "affected_disciplines": ["Quality/CMC", "Clinical"],
            "uncertainty_note": "Generated using local deterministic fallback; verify against primary official text.",
        }
    run_id = _log_ai_run(
        conn, organization_id, "regulatory_summarization", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
    )
    return {"summary": parsed, "meta": {**meta, "ai_run_id": run_id}}


def extract_and_classify_requirements_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    source_name: str,
    pages: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Run requirement extraction with OpenRouter JSON schema validation + rule-based baseline."""
    rule_records = extract_candidate_requirements(pages, source_filename=source_name)
    for rec in rule_records:
        cat, _, reason = classify_requirement(rec["Requirement_Text"])
        mod, _, ctd_reason = suggest_ctd_module(cat, rec["Requirement_Text"])
        rec["discipline"] = cat if cat in ALLOWED_DISCIPLINES else "Needs review"
        rec["suggested_ctd"] = mod
        rec["reason"] = f"{reason}; {ctd_reason}"

    joined = "\n\n".join(f"[Page {p.get('page_number', 1)} · {p.get('section', 'Section')}]\n{p.get('text', '')}" for p in pages)[:5000]
    sys_p = (
        "Extract pharmaceutical regulatory obligations strictly from the supplied text. "
        "Reply ONLY with valid JSON: "
        '{"items": [{"requirement_text": str, "requirement_category": str, "discipline": str, '
        '"suggested_ctd_module": str, "section": str, "page": str, "applicability_explanation": str, '
        '"effective_date": str, "exceptions_note": str}]}'
    )
    usr_p = f"Source Document: {source_name}\n\n{joined}"
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=1100)

    items: List[Dict[str, Any]] = []
    if parsed and isinstance(parsed.get("items"), list) and len(parsed["items"]) > 0:
        for raw in parsed["items"][:12]:
            req_txt = str(raw.get("requirement_text", "")).strip()
            if len(req_txt) < 15:
                continue
            disc = str(raw.get("discipline", "Needs review"))
            if disc not in ALLOWED_DISCIPLINES:
                disc, _, _ = classify_requirement(req_txt)
            rcat = str(raw.get("requirement_category", "Mandatory Requirement"))
            if rcat not in ALLOWED_REQ_CATEGORIES:
                rcat = "Mandatory Requirement"
            ctd_mod = str(raw.get("suggested_ctd_module", ""))
            if not ctd_mod.startswith("Module "):
                ctd_mod, _, _ = suggest_ctd_module(disc, req_txt)
            items.append({
                "requirement_text": req_txt,
                "requirement_category": rcat,
                "discipline": disc,
                "suggested_ctd_module": ctd_mod,
                "original_section": str(raw.get("section", "Extracted Section")),
                "page_ref": str(raw.get("page", "1")),
                "applicability_explanation": str(raw.get("applicability_explanation", "AI-extracted; awaiting human regulatory verification.")),
                "effective_date": str(raw.get("effective_date", "")),
                "exceptions_note": str(raw.get("exceptions_note", "")),
                "ai_generated": 1,
                "extraction_method": meta["model_used"],
            })

    if not items:
        # Local deterministic rule-based extraction fallback
        for rec in rule_records:
            items.append({
                "requirement_text": rec["Requirement_Text"],
                "requirement_category": "Mandatory Requirement",
                "discipline": rec["discipline"],
                "suggested_ctd_module": rec["suggested_ctd"],
                "original_section": rec.get("Section", "Not detected"),
                "page_ref": str(rec.get("Page", "1")),
                "applicability_explanation": rec["reason"],
                "effective_date": "",
                "exceptions_note": "",
                "ai_generated": 0,
                "extraction_method": "Local Modal-Cue Extractor (src.requirement_extractor)",
            })

    run_id = _log_ai_run(
        conn, organization_id, "requirement_extraction", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
    )
    return {"items": items, "meta": {**meta, "ai_run_id": run_id}}


# ---------------------------------------------------------------------------
# 5. Evidence Matching (Hybrid Retrieval + Citation-Checked Reranking)
# ---------------------------------------------------------------------------
def run_evidence_assessment_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    requirement: Dict[str, Any],
    product_id: Optional[str] = None,
) -> Dict[str, Any]:
    req_txt = requirement.get("requirement_text", "")
    chunks = retrieve_relevant_chunks(
        conn,
        organization_id=organization_id,
        query=req_txt,
        product_id=product_id,
        source_filter="Company Documents Only",
        top_k=4,
    )
    if not chunks:
        run_id = _log_ai_run(
            conn, organization_id, "evidence_matching", "Local Rule Engine",
            "Local Rule Engine", "Completed (No evidence chunks matched)", 5,
        )
        return {
            "matched_document_id": None,
            "matched_doc_title": "Not located in current repository",
            "matched_doc_version": "—",
            "page_ref": "—",
            "section_ref": requirement.get("suggested_ctd_module", "Unmapped"),
            "extracted_evidence": "No matching excerpt located across authorized repository chunks for this organization/product.",
            "match_explanation": "Hybrid keyword + morphological search found zero qualifying evidence chunks.",
            "retrieval_signals": {"keyword_hits": [], "hybrid_rank": 0},
            "uncertainty_note": "Evidence not located; manual document upload or broader product search recommended.",
            "assessment_status": "Evidence not located",
            "meta": {"execution_mode": "Local Rule Engine", "model_used": "Local Rule Engine", "ai_run_id": run_id},
        }

    top = chunks[0]
    context_lines = [
        f"chunk_id={c['chunk_id']} | doc={c['doc_title']} ({c['doc_version']}) | page={c['page_number']} | section={c['section_heading']}\n{c['chunk_text']}"
        for c in chunks
    ]
    sys_p = (
        "You are an AI Evidence Assessment Assistant in RA pi. Do NOT declare regulatory compliance. "
        "Cite ONLY a chunk_id provided in the retrieved candidates. Reply ONLY with valid JSON: "
        '{"best_chunk_id": str, "extracted_evidence": str, "match_explanation": str, '
        '"uncertainty_note": str, "suggested_state": "Potential evidence found"|"Awaiting review"|"Evidence not located"|"Reassessment required"}'
    )
    usr_p = f"Requirement ({requirement.get('id', 'REQ')}): {req_txt}\n\nRetrieved Chunks:\n" + "\n---\n".join(context_lines)
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=500)

    valid_ids = {c["chunk_id"]: c for c in chunks}
    chosen = valid_ids.get((parsed or {}).get("best_chunk_id")) or top

    allowed_states = {"Potential evidence found", "Awaiting review", "Evidence not located", "Reassessment required"}
    suggested_state = (parsed or {}).get("suggested_state", "Potential evidence found")
    if suggested_state not in allowed_states:
        suggested_state = "Potential evidence found"

    extracted = (parsed or {}).get("extracted_evidence") or chosen["chunk_text"][:320]
    explanation = (parsed or {}).get("match_explanation") or (
        f"Hybrid lexical + morphological retrieval matched '{chosen['doc_title']}' "
        f"(Page {chosen['page_number']}, {chosen['section_heading']}) via cues: {', '.join(chosen.get('keyword_hits', []) or ['topical overlap'])}."
    )
    uncertainty = (parsed or {}).get("uncertainty_note") or (
        "AI-assisted preliminary evidence identification; requires human RA reviewer verification (never auto-certified compliant)."
    )

    run_id = _log_ai_run(
        conn, organization_id, "evidence_matching", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
        cited_chunks=[chosen],
    )
    return {
        "matched_document_id": chosen["document_id"],
        "matched_doc_title": chosen["doc_title"],
        "matched_doc_version": chosen["doc_version"],
        "page_ref": f"Page {chosen['page_number']}",
        "section_ref": chosen["section_heading"],
        "extracted_evidence": extracted,
        "match_explanation": explanation,
        "retrieval_signals": {"keyword_hits": chosen.get("keyword_hits", []), "retrieval_score": chosen.get("retrieval_score", 0.0)},
        "uncertainty_note": uncertainty,
        "assessment_status": suggested_state,
        "meta": {**meta, "ai_run_id": run_id},
    }


# ---------------------------------------------------------------------------
# 6. Regulatory Change Detection & Comparison
# ---------------------------------------------------------------------------
def compare_regulatory_versions_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    publication_title: str,
    v1_text: str,
    v2_text: str,
    product_names: List[str],
) -> Dict[str, Any]:
    sys_p = (
        "Compare two versions of a pharmaceutical regulatory document. Extract added, removed, and modified provisions. "
        "Reply ONLY with valid JSON: "
        '{"added": [str], "removed": [str], "modified": [str], "affected_disciplines": [str], "explanation": str}'
    )
    usr_p = (
        f"Publication: {publication_title}\nPortfolio Products: {', '.join(product_names)}\n\n"
        f"--- PREVIOUS VERSION ---\n{v1_text[:2500]}\n\n--- UPDATED VERSION ---\n{v2_text[:2500]}"
    )
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=750)
    if not parsed or not isinstance(parsed.get("added"), list):
        v1_lines = [l.strip() for l in v1_text.splitlines() if l.strip()]
        v2_lines = [l.strip() for l in v2_text.splitlines() if l.strip()]
        s1, s2 = set(v1_lines), set(v2_lines)
        added = [l for l in v2_lines if l not in s1]
        removed = [l for l in v1_lines if l not in s2]
        parsed = {
            "added": added[:6],
            "removed": removed[:6],
            "modified": ["Line-level comparison identified differences across stability/specification limits."],
            "affected_disciplines": ["Quality/CMC", "Clinical"],
            "explanation": f"Line diff identified {len(added)} new/updated clause(s) and {len(removed)} removed/superseded clause(s). Review impact across {', '.join(product_names[:3])}.",
        }
    run_id = _log_ai_run(
        conn, organization_id, "regulatory_change_detection", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
    )
    return {"comparison": parsed, "meta": {**meta, "ai_run_id": run_id}}


# ---------------------------------------------------------------------------
# 7. Cross-Document Consistency Analysis
# ---------------------------------------------------------------------------
def scan_product_consistency_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    product_id: str,
    product_name: str,
) -> Dict[str, Any]:
    chunks = retrieve_relevant_chunks(
        conn,
        organization_id=organization_id,
        query="batch size shelf life storage condition strength dissolution assay manufacturer supplier packaging",
        product_id=product_id,
        source_filter="Company Documents Only",
        top_k=8,
    )
    if len(chunks) < 2:
        return {"findings": [], "meta": {"execution_mode": "Local Rule Engine", "model_used": "Local Rule Engine"}}

    chunk_ctx = "\n".join(
        f"[{c['chunk_id']}] doc_id={c['document_id']} title={c['doc_title']} (Page {c['page_number']}, {c['section_heading']}): {c['chunk_text'][:500]}"
        for c in chunks
    )
    sys_p = (
        "Scan technical pharmaceutical document excerpts for potential numeric or attribute discrepancies "
        "(strength, batch size, shelf life, storage conditions, dissolution limits, API supplier, manufacturing site). "
        "Do NOT declare regulatory violations; flag potential discrepancies for investigation. Reply ONLY with valid JSON: "
        '{"findings": [{"attribute_category": str, "doc_a_chunk_id": str, "doc_a_value": str, '
        '"doc_b_chunk_id": str, "doc_b_value": str, "severity": "High"|"Medium"|"Low", "explanation": str}]}'
    )
    usr_p = f"Product: {product_name}\n\nDocument Excerpts:\n{chunk_ctx}"
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=850)

    valid_map = {c["chunk_id"]: c for c in chunks}
    clean_findings = []
    for raw in (parsed or {}).get("findings", []):
        ca = valid_map.get(raw.get("doc_a_chunk_id"))
        cb = valid_map.get(raw.get("doc_b_chunk_id"))
        if not ca or not cb or ca["document_id"] == cb["document_id"]:
            continue
        clean_findings.append({
            "attribute_category": str(raw.get("attribute_category", "Specification Attribute")),
            "doc_a_id": ca["document_id"],
            "doc_a_title": ca["doc_title"],
            "doc_a_ref": f"Page {ca['page_number']} · {ca['section_heading']}",
            "doc_a_value": str(raw.get("doc_a_value", ca["chunk_text"][:160])),
            "doc_b_id": cb["document_id"],
            "doc_b_title": cb["doc_title"],
            "doc_b_ref": f"Page {cb['page_number']} · {cb['section_heading']}",
            "doc_b_value": str(raw.get("doc_b_value", cb["chunk_text"][:160])),
            "severity": str(raw.get("severity", "Medium")) if raw.get("severity") in ("High", "Medium", "Low") else "Medium",
            "ai_explanation": str(raw.get("explanation", "Cross-document comparison detected potential divergence.")),
        })

    run_id = _log_ai_run(
        conn, organization_id, "consistency_analysis", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
        cited_chunks=chunks[:4],
    )
    return {"findings": clean_findings, "meta": {**meta, "ai_run_id": run_id}}


# ---------------------------------------------------------------------------
# 8. Change Impact Assessment & Deficiency Response Drafting
# ---------------------------------------------------------------------------
def assess_change_impact_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    change_row: Dict[str, Any],
    product_name: str,
    regs: List[Dict[str, Any]],
    docs: List[Dict[str, Any]],
) -> Dict[str, Any]:
    sys_p = (
        "Prepare an AI-assisted pharmaceutical Change Impact Assessment. Never approve changes or determine official variation classification automatically. "
        "Reply ONLY with valid JSON: "
        '{"affected_registrations": [str], "relevant_ctd_sections": [str], "evidence_to_review": [str], '
        '"applicable_provisions": [str], "suggested_variation_type": str, "draft_impact_report": str, "suggested_tasks": [str]}'
    )
    usr_p = (
        f"Product: {product_name}\nChange Category: {change_row['change_category']}\nTitle: {change_row['title']}\n"
        f"Existing State: {change_row['existing_state']}\nProposed State: {change_row['proposed_state']}\n"
        f"Reason: {change_row['reason']}\nRegistrations: {[r['authority_name'] + ' (' + r['dossier_ref'] + ')' for r in regs]}\n"
        f"Product Docs: {[d['title'] + ' [' + d['ctd_module'] + ']' for d in docs]}"
    )
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=850)
    if not parsed or "draft_impact_report" not in parsed:
        parsed = {
            "affected_registrations": [f"{r['authority_name']} — {r['dossier_ref']}" for r in regs] or ["India — CDSCO"],
            "relevant_ctd_sections": ["3.2.P.3 Manufacture", "3.2.P.5 Specifications & Analytical", "3.2.P.8 Stability"],
            "evidence_to_review": [d["title"] for d in docs[:4]] or ["Current Dossier Baseline Documents"],
            "applicable_provisions": ["Applicable national post-approval variation guideline & ICH Q12 change management expectations (Manual Verification Required)"],
            "suggested_variation_type": "Candidate Quality / CMC Variation (Requires RA/QA Final Classification)",
            "draft_impact_report": (
                f"AI Impact Assessment Summary for '{change_row['title']}': Transitioning from '{change_row['existing_state']}' "
                f"to '{change_row['proposed_state']}' requires CMC comparability & bridging evaluation across {len(docs)} associated document(s) "
                f"and {len(regs)} registration(s). Awaiting formal RA/QA decision before filing or implementation."
            ),
            "suggested_tasks": [
                "Compile before/after comparability protocol across affected CTD Module 3 sections",
                "Check stability bridging impact under Zone IVb",
                "Route Change Assessment Package to QA & RA Head for formal classification",
            ],
        }
    run_id = _log_ai_run(
        conn, organization_id, "change_impact_assessment", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
    )
    return {"assessment": parsed, "meta": {**meta, "ai_run_id": run_id}}


def draft_deficiency_response_ai(
    conn: sqlite3.Connection,
    organization_id: str,
    deficiency: Dict[str, Any],
    product_id: str,
) -> Dict[str, Any]:
    chunks = retrieve_relevant_chunks(
        conn,
        organization_id=organization_id,
        query=deficiency["question_text"],
        product_id=product_id,
        source_filter="All Authorized Sources",
        top_k=5,
    )
    ctx = "\n".join(
        f"[{c['chunk_id']}] {c['doc_title']} ({c['doc_version']}, Page {c['page_number']}, {c['section_heading']}): {c['chunk_text'][:400]}"
        for c in chunks
    )
    sys_p = (
        "Draft a structured regulatory deficiency response grounded ONLY in retrieved company documents. Explicitly list missing evidence. "
        "Reply ONLY with valid JSON: "
        '{"draft_text": str, "additional_docs_needed": [str], "cited_sources": [str]}'
    )
    usr_p = (
        f"Authority: {deficiency['authority_name']} | CTD: {deficiency['ctd_section_ref']}\n"
        f"Question: {deficiency['question_text']}\n\nRetrieved Evidence:\n{ctx or 'No company evidence chunks retrieved.'}"
    )
    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=850)
    citations = [f"{c['doc_title']} (Page {c['page_number']}, {c['section_heading']})" for c in chunks]
    if not parsed or "draft_text" not in parsed:
        parsed = {
            "draft_text": (
                f"Draft Regulatory Response ({deficiency['authority_name']} — Pending Human RA Approval):\n\n"
                f"With reference to query ({deficiency['ctd_section_ref']}): \"{deficiency['question_text']}\"\n\n"
                + (
                    "Available Dossier References Located:\n" + "\n".join(f"- {c['doc_title']} (Page {c['page_number']}): {c['chunk_text'][:220]}..." for c in chunks[:3])
                    if chunks else "No supporting repository excerpts were automatically located for this query."
                )
                + "\n\nHuman RA & CMC Verification Note: Confirm completeness of additional documents prior to authority dispatch."
            ),
            "additional_docs_needed": json.loads(deficiency.get("required_additional_docs_json", "[]") or "[]"),
            "cited_sources": citations,
        }
    run_id = _log_ai_run(
        conn, organization_id, "deficiency_response_drafting", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
        cited_chunks=chunks,
    )
    return {"draft": parsed, "citations": citations, "meta": {**meta, "ai_run_id": run_id}}


# ---------------------------------------------------------------------------
# 9. RA pi AI Copilot (Structured RAG with Strict Citation Grounding)
# ---------------------------------------------------------------------------
def _extract_relevant_sentences(query: str, chunks: List[Dict[str, Any]], max_sentences: int = 4) -> List[str]:
    """Select complete, non-truncated sentences from top chunks ranked by overlap with the user query."""
    q_terms = {t.lower() for t in re.findall(r"[a-zA-Z0-9]{3,}", query)}
    scored: List[Tuple[int, str]] = []
    seen = set()
    for c in chunks:
        raw = re.sub(r"\s+", " ", c.get("chunk_text", "")).strip()
        for sent in re.split(r"(?<=[.!?])\s+|\n+", raw):
            s = sent.strip()
            if len(s) < 28 or s in seen:
                continue
            seen.add(s)
            s_terms = {t.lower() for t in re.findall(r"[a-zA-Z0-9]{3,}", s)}
            overlap = len(q_terms & s_terms)
            scored.append((overlap, f"{c['doc_title']} (p.{c['page_number']}): {s[:240]}"))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:max_sentences]]


_PHARMA_ALLOW_TERMS = {
    "pharma", "pharmaceutical", "drug", "medicine", "medicinal", "api", "excipient", "formulation",
    "dosage", "tablet", "capsule", "injectable", "parenteral", "sterile", "lyophilized", "ophthalmic",
    "ctd", "ectd", "actd", "module 1", "module 2", "module 3", "module 4", "module 5", "qos", "dossier",
    "regulatory", "regulation", "guideline", "ich", "cdsco", "fda", "usfda", "ema", "mhra", "tga", "who",
    "pmda", "anvisa", "hc", "health canada", "sugam", "form 44", "ct-21", "ct21", "anda", "nda", "bla", "ind",
    "maa", "dmf", "asmf", "cep", "certificate of suitability", "copp", "fsc", "gmp", "cgmp", "glp", "gcp",
    "gdp", "gvp", "schedule m", "annex", "21 cfr", "part 11", "alcoa", "data integrity", "stability",
    "zone iv", "zone ivb", "zone ii", "accelerated", "long term", "shelf life", "expiry", "retest",
    "dissolution", "assay", "impurity", "impurities", "nitrosamine", "ndma", "elemental", "ich q", "ich e",
    "ich m", "ich s", "q1a", "q1e", "q2", "q3", "q3d", "q6", "q7", "q8", "q9", "q10", "q11", "q12", "m7",
    "m4", "bioequivalence", "bioavailability", "pk", "pd", "pharmacokinetic", "clinical", "trial", "protocol",
    "informed consent", "ethics", "irb", "iec", "pv", "pharmacovigilance", "psur", "pbrer", "rmp", "icsr",
    "adverse event", "adr", "signal detection", "smpc", "pil", "leaflet", "artwork", "labeling", "labelling",
    "serialization", "batch", "bpr", "bmr", "mfr", "coa", "certificate of analysis", "specification", "spec",
    "validation", "amv", "pv", "ppq", "cleaning validation", "process validation", "media fill", "hold time",
    "oos", "oot", "deviation", "capa", "change control", "variation", "cbe", "pas", "type ia", "type ib",
    "type ii", "renewal", "deficiency", "query", "crl", "complete response", "rtq", "audit", "inspection",
    "483", "warning letter", "eip", "usp", "ip", "ep", "bp", "jp", "pharmacopoeia", "monograph", "qa", "qc",
    "microbiology", "endotoxin", "lal", "bioburden", "sterility", "water system", "hvac", "cleanroom",
    "iso 14644", "cold chain", "packaging", "blister", "hdpe", "extractable", "leachable", "tech transfer",
    "product", "site", "facility", "manufacturer", "marketing authorization", "mah",
}

_APP_ALLOW_TERMS = {
    "ra pi", "ra π", "rapi", "as workstation", "asws", "workspace", "login", "sign in", "password",
    "user", "role", "admin", "administrator", "upload", "document", "repository", "requirement", "evidence",
    "consistency", "copilot", "assistant", "hub", "workflow", "task", "approval", "report", "excel", "pdf",
    "export", "delete", "remove", "reset", "organization", "notification", "audit trail", "how to", "how do i",
    "this app", "platform", "feature", "button", "page", "section", "filter", "module",
}

_OFF_TOPIC_INDICATORS = {
    "recipe", "cook", "cooking", "pizza", "biryani", "cake", "movie", "film", "song", "music", "lyrics",
    "cricket", "football", "soccer", "nba", "ipl", "fifa", "score", "match winner", "horoscope", "zodiac",
    "astrology", "joke", "poem", "story", "novel", "anime", "game", "minecraft", "valorant", "gta",
    "bitcoin", "crypto", "stock tip", "forex", "weather", "flight", "hotel", "vacation", "dating",
    "relationship", "girlfriend", "boyfriend", "meme", "fashion", "outfit", "workout", "gym diet",
    "python homework", "sort an array", "leetcode", "html css tutorial", "translate into spanish",
}


_PHARMA_ALLOW_PATTERNS = [
    re.compile(rf"\b{re.escape(term)}\b")
    for term in _PHARMA_ALLOW_TERMS
]
_APP_ALLOW_PATTERNS = [
    re.compile(rf"\b{re.escape(term)}\b")
    for term in _APP_ALLOW_TERMS
]
_OFF_TOPIC_PATTERNS = [
    re.compile(rf"\b{re.escape(term)}\b")
    for term in _OFF_TOPIC_INDICATORS
]


def _is_off_topic_query(query: str, has_repo_context: bool) -> bool:
    """Reject clearly non-pharmaceutical / non-platform topics cleanly using word boundaries."""
    ql = (query or "").strip().lower()
    if not ql:
        return True
    has_pharma = any(pat.search(ql) for pat in _PHARMA_ALLOW_PATTERNS)
    has_app = any(pat.search(ql) for pat in _APP_ALLOW_PATTERNS)
    if has_pharma or has_app:
        return False
    if any(pat.search(ql) for pat in _OFF_TOPIC_PATTERNS):
        return True
    if has_repo_context and len(ql.split()) >= 2:
        return False
    return True


def _synthesize_app_guide(ql: str) -> Optional[Dict[str, Any]]:
    """Deterministic guide for RA π platform operation and workflow troubleshooting."""
    if not any(k in ql for k in ("how to", "how do i", "use ra", "app", "platform", "login", "user", "role", "password", "admin", "organization", "as workstation", "workflow", "upload", "document", "ctd", "ectd", "dossier", "product", "site", "delete", "export", "report", "excel", "pdf")):
        return None
    if any(k in ql for k in ("user", "login", "role", "password", "admin", "organization", "as workstation")):
        return {
            "direct_response": "User accounts, roles, and organization access are managed centrally by the AS WORKSTATION Administrator.",
            "key_points": [
                "On the Sign-In screen, select your Username from the dropdown and enter your Password.",
                "Administrators open Workflow & Approvals -> User Administration to create accounts, assign roles, reset passwords, or delete users.",
                "AS WORKSTATION is configured as the Developer Organization under Application Settings.",
                "Audit trails and user provisioning remain strictly limited to the Administrator role.",
            ],
            "supporting_explanation": "Role-based access controls ensure Regulatory Writers, Quality Reviewers, RA Heads, and Viewers only see and act on permitted dossier workflows.",
            "source_documents": ["RA π Operational Guide — AS WORKSTATION"],
            "page_and_section_refs": ["Sign-In & Workflow Administration"],
            "relevant_provisions": ["RBAC & 21 CFR Part 11 Traceability"],
            "uncertainty_or_missing": "Contact your AS WORKSTATION Administrator if your username is missing or locked.",
            "suggested_next_action": "Open Workflow & Approvals if signed in as Administrator to provision team credentials.",
            "recommended_actions": ["Assign least-privilege roles per department", "Verify active users appear in the Sign-In username list"],
        }
    return {
        "direct_response": "RA π connects Product Registration, Document Upload, eCTD Dossier Mapping, and Regulatory Export in a structured lifecycle.",
        "key_points": [
            "1. Register a Pharmaceutical Product and Manufacturing Site in Product Registry.",
            "2. Upload PDF, DOCX, TXT, or XLSX technical/regulatory files in Document Repository for instant viewing and download links.",
            "3. Extract Requirements, map them into eCTD Modules 1–5, and link Repository Evidence & Cross-Document Consistency checks.",
            "4. Export clean PDF Dossier Briefs or Excel Matrices with active document links under Audit & Reports, or remove obsolete records via Delete.",
        ],
        "supporting_explanation": "Every uploaded file receives a SHA-256 checksum, indexed page text, and downloadable reference link inside exported reports.",
        "source_documents": ["RA π Platform Workflow — AS WORKSTATION"],
        "page_and_section_refs": ["Product Registry -> Repository -> eCTD -> Reports"],
        "relevant_provisions": ["ICH M4 eCTD Structure"],
        "uncertainty_or_missing": "Ensure uploaded PDFs contain selectable text rather than flat image scans for instant indexing.",
        "suggested_next_action": "Navigate to Product Registry or Document Repository from the left sidebar to begin.",
        "recommended_actions": ["Register a product with target market before uploading", "Run Requirement & Evidence linking prior to exporting reports"],
    }


def _synthesize_pharma_domain_answer(ql: str) -> Optional[Dict[str, Any]]:
    """Provide structured pharmaceutical regulatory & quality guidance even before company documents are uploaded."""
    if any(k in ql for k in ("nitrosamine", "ndma", "ndea", "m7", "confirmatory")):
        return {
            "direct_response": "Nitrosamine control requires a 3-step lifecycle evaluation under ICH M7(R2) and EMA/FDA/CDSCO nitrosamine guidance.",
            "key_points": [
                "Step 1 (Risk Assessment): Evaluate API synthesis routes, secondary/tertiary amines, nitrosating agents, recovered solvents, catalysts, and blister/excipient nitrites.",
                "Step 2 (Confirmatory Testing): Perform validated LC-MS/MS or GC-MS/MS testing if root-cause risk exists, verifying Acceptable Intake (AI) limits (e.g., CPCA Potency Category 1–5).",
                "Step 3 (Risk Mitigation / Variation): Submit CMC variations to tighten specifications, modify synthesis/excipients, or adjust shelf life prior to dossier approval.",
            ],
            "supporting_explanation": "Regulators require documented Step 1 risk assessments across CTD Module 3.2.S.3.2 (API Impurities) and 3.2.P.5.5 (Characterization of Impurities).",
            "source_documents": ["ICH M7(R2) & Health Authority Nitrosamine Guidance"],
            "page_and_section_refs": ["CTD Module 3.2.S.3.2 & 3.2.P.5.5"],
            "relevant_provisions": ["ICH M7(R2)", "USFDA/EMA Nitrosamine AI Guidance"],
            "uncertainty_or_missing": "No company-specific confirmatory COA is linked yet; upload analytical reports to ground product-specific numbers.",
            "suggested_next_action": "Upload the API/DP Nitrosamine Risk Evaluation PDF to Document Repository and map it to Module 3.2.P.5.",
            "recommended_actions": ["Verify nitrite levels in excipients and primary packaging", "Check CPCA limit against Maximum Daily Dose (MDD)"],
        }
    if any(k in ql for k in ("stability", "zone iv", "zone ivb", "zone ii", "shelf life", "q1a", "q1e")):
        return {
            "direct_response": "Climatic Zone stability requirements depend on target registration markets under ICH Q1A(R2), Q1E, and WHO Technical Report Series.",
            "key_points": [
                "Zone IVb (Hot & Humid — e.g., India CDSCO, ASEAN, Brazil): Long-term at 30°C ± 2°C / 75% RH ± 5% RH; Accelerated at 40°C ± 2°C / 75% RH ± 5% RH.",
                "Zone II (Temperate — US/EU): Long-term at 25°C ± 2°C / 60% RH ± 5% RH; Accelerated at 40°C / 75% RH.",
                "Dossier Submission Minimum: Typically 6 months accelerated + 6–12 months long-term on 3 primary batches.",
                "Statistical Extrapolation (ICH Q1E): Proposed shelf life must never exceed real-time data + 12 months (max 2x real-time) without significant change.",
            ],
            "supporting_explanation": "Storage statements on Module 1 SmPC/Labeling must match exact Module 3.2.P.8 stability protocol conditions.",
            "source_documents": ["ICH Q1A(R2), Q1E & WHO TRS 1010 Stability Guidelines"],
            "page_and_section_refs": ["CTD Module 3.2.P.8 & Module 1.3 Product Information"],
            "relevant_provisions": ["ICH Q1A(R2)", "ICH Q1E", "WHO Annex 10"],
            "uncertainty_or_missing": "Upload your Stability Summary Report to cross-check labeled storage conditions against raw batch data.",
            "suggested_next_action": "Run Cross-Document Consistency between Stability Protocols and Labeling Artwork.",
            "recommended_actions": ["Confirm 30°C/75% RH data availability for India/ASEAN filings", "Align photostability (ICH Q1B) if light-sensitive"],
        }
    if any(k in ql for k in ("oos", "oot", "deviation", "capa", "investigation", "out of specification")):
        return {
            "direct_response": "OOS and Deviation handling must follow USFDA OOS Guidance (2022) and EU GMP / ICH Q10 Phase I & Phase II root-cause investigations.",
            "key_points": [
                "Phase I (Laboratory Assessment): Retain test preparations immediately; verify calculations, calibration, suitability, and glassware before discarding samples.",
                "Phase II (Full-Scale Manufacturing Investigation): Escalate to QA whenever no assignable lab error exists; inspect BMR, raw materials, equipment logs, and stability batches.",
                "CAPA & Effectiveness: Define preventive actions addressing systemic root causes and verify effectiveness over subsequent batches.",
            ],
            "supporting_explanation": "Retesting without documented Phase I laboratory error or a pre-approved retest protocol violates ALCOA+ data integrity.",
            "source_documents": ["USFDA Guidance: Investigating OOS Test Results & ICH Q10"],
            "page_and_section_refs": ["Quality Management System / QC Laboratory Compliance"],
            "relevant_provisions": ["21 CFR 211.192", "ICH Q10 Pharmaceutical Quality System"],
            "uncertainty_or_missing": "Upload Deviation/CAPA or CoA files to review batch-level disposition details.",
            "suggested_next_action": "Log open manufacturing/analytical impacts under Change Management & Deficiencies if dossier commitments are affected.",
            "recommended_actions": ["Preserve original analytical preparations prior to invalidation", "Assess impact on distributed and stability batches"],
        }
    if any(k in ql for k in ("variation", "change control", "cbe", "pas", "type ia", "type ib", "type ii")):
        return {
            "direct_response": "Post-approval CMC and labeling changes require risk classification under USFDA Scales/Changes (21 CFR 314.70) or EU Variations Regulation (EC) 1234/2008.",
            "key_points": [
                "Minor Administrative/Editorial (Type IA / Annual Report): Low quality risk notifications submitted within prescribed timelines.",
                "Moderate Changes (Type IB / CBE-0 / CBE-30): Minor specification tightening, alternate validated QC site, or minor process adjustments.",
                "Major Changes (Type II / Prior Approval Supplement - PAS): Critical site transfer, formulation change, shelf-life extension beyond protocol, or new API supplier without CEP.",
            ],
            "supporting_explanation": "ICH Q12 Established Conditions clarify which dossier commitments require formal authority filings versus internal PQS change control.",
            "source_documents": ["21 CFR 314.70, EU Variations Classification Guideline & ICH Q12"],
            "page_and_section_refs": ["Post-Approval Lifecycle / Change Management"],
            "relevant_provisions": ["ICH Q12", "USFDA Changes to an Approved NDA/ANDA", "EMA Variation Guidelines"],
            "uncertainty_or_missing": "Create a Change Event in RA π Change Management to link impacted product registrations.",
            "suggested_next_action": "Log the proposed technical change in Change Management to generate market-by-market assessment tasks.",
            "recommended_actions": ["Compare pre- vs post-change comparative dissolution and stability commitments", "Verify target country regional filing category"],
        }
    if any(pat.search(ql) for pat in _PHARMA_ALLOW_PATTERNS):
        return {
            "direct_response": "Pharmaceutical regulatory submissions and manufacturing compliance follow harmonized ICH M4 eCTD architecture and regional authority regulations.",
            "key_points": [
                "eCTD Structure: Module 1 (Regional Admin — FDA Form 356h / EMA Application / CDSCO Form CT-21), Module 2 (QOS & Overviews), Module 3 (CMC Quality 3.2.S & 3.2.P), Module 4 (Nonclinical), Module 5 (Clinical / Bioequivalence).",
                "Quality & GMP Baseline: Revised Schedule M (India), US 21 CFR 210/211, and EU GMP Vol. 4 require validated Analytical Methods (ICH Q2(R2)), 3 PPQ batches, and ALCOA+ data integrity.",
                "Bioequivalence & Clinical: Oral immediate-release generics require crossover studies confirming 90% CI of AUC & Cmax within 80.00%–125.00%.",
            ],
            "supporting_explanation": "RA π combines pharmaceutical regulatory knowledge with your uploaded product documentation so reviewers verify obligations, evidence, and consistency in one controlled workflow.",
            "source_documents": ["ICH M4 / Q2(R2) / Q7–Q12 & Regional Health Authority Standards"],
            "page_and_section_refs": ["eCTD Modules 1–5 & GMP/GCP Frameworks"],
            "relevant_provisions": ["ICH M4 eCTD", "ICH Q2(R2)", "USFDA / EMA / CDSCO Regulations"],
            "uncertainty_or_missing": "Upload your specific product dossier files to receive page-cited document analysis.",
            "suggested_next_action": "Ask a specific regulatory, CMC, GMP, stability, validation, bioequivalence, or RA π workflow question.",
            "recommended_actions": ["Register target markets in Product Registry", "Map extracted obligations in CTD Dossier"],
        }
    return None


def _synthesize_local_copilot_response(
    conn: sqlite3.Connection,
    organization_id: str,
    user_query: str,
    product_id: Optional[str],
    chunks: List[Dict[str, Any]],
    req_summary: List[Dict[str, Any]],
    con_summary: List[Dict[str, Any]],
    real_sources: List[str],
    real_refs: List[str],
) -> Dict[str, Any]:
    """Build a crisp, intent-aware structured answer from grounded repository records, pharma expertise, or RA π operational help."""
    ql = user_query.lower()
    if _is_off_topic_query(user_query, bool(chunks or req_summary or con_summary)):
        return {
            "direct_response": "I am limited exclusively to Pharmaceutical Industry topics and RA π platform guidance.",
            "key_points": [
                "Supported areas: Regulatory Affairs (CDSCO, USFDA, EMA, WHO PQ, MHRA), eCTD Modules 1–5, Quality/CMC, Stability, Impurities/Nitrosamines, GMP, Pharmacovigilance, and Clinical/Bioequivalence.",
                "Platform support: User administration, Product Registry, Document Repository, Requirements, Evidence Linking, Consistency Checks, Deficiencies, Changes, and Report Exports.",
                "General topics unrelated to pharmaceuticals, regulatory compliance, or RA π cannot be answered here.",
            ],
            "supporting_explanation": "This domain guardrail keeps RA π focused strictly on pharmaceutical regulatory intelligence and controlled dossier workflows.",
            "source_documents": ["RA π Scope & Guardrail Policy"],
            "page_and_section_refs": ["Domain Restriction"],
            "relevant_provisions": ["Pharmaceutical & Regulatory Compliance Only"],
            "uncertainty_or_missing": "Rephrase your question with pharmaceutical, regulatory, quality, or RA π context.",
            "suggested_next_action": "Ask about eCTD sections, ICH stability/impurities, GMP compliance, or how to operate any RA π module.",
            "recommended_actions": ["Ask a pharmaceutical regulatory or CMC question", "Ask how to perform a workflow step in RA π"],
        }

    pending_reqs = [r for r in req_summary if r["review_status"] in ("Pending Review", "Uncertain")]
    accepted_reqs = [r for r in req_summary if r["review_status"] == "Accepted"]
    open_cons = [c for c in con_summary if "Resolved" not in c["investigation_status"]]

    def_sql = "SELECT id, authority_name, letter_reference, question_number, ctd_section_ref, question_text, status, due_date FROM deficiency_queries WHERE organization_id = ?"
    def_params: List[Any] = [organization_id]
    if product_id:
        def_sql += " AND product_id = ?"
        def_params.append(product_id)
    def_rows = [dict(r) for r in conn.execute(def_sql + " ORDER BY due_date ASC LIMIT 5", tuple(def_params)).fetchall()]

    cmp_rows = [
        dict(r)
        for r in conn.execute(
            "SELECT c.*, p.title AS publication_title FROM regulatory_change_comparisons c JOIN regulatory_publications p ON p.id = c.publication_id WHERE c.organization_id = ? LIMIT 3",
            (organization_id,),
        ).fetchall()
    ]

    if any(k in ql for k in ("how to", "how do i", "create user", "user account", "login", "sign in")):
        app_guide = _synthesize_app_guide(ql)
        if app_guide:
            return app_guide
    is_guideline_question = any(
        k in ql
        for k in (
            "what is", "what are", "explain", "outline", "guide me", "tell me about",
            "ich ", "zone ivb", "zone iv", "nitrosamine", "oos", "capa", "schedule m", "bioequivalence",
        )
    )
    if is_guideline_question:
        pharma_guide = _synthesize_pharma_domain_answer(ql)
        if pharma_guide:
            if chunks:
                pharma_guide["key_points"] = pharma_guide["key_points"] + _extract_relevant_sentences(user_query, chunks, 2)
                pharma_guide["source_documents"] = list(dict.fromkeys(pharma_guide["source_documents"] + real_sources))
                pharma_guide["page_and_section_refs"] = list(dict.fromkeys(pharma_guide["page_and_section_refs"] + real_refs))
            return pharma_guide

    if any(k in ql for k in ("inconsisten", "discrepanc", "mismatch", "conflict")):
        headline = (
            f"Identified {len(open_cons)} open cross-document discrepancy finding(s) requiring resolution before final dossier lock."
            if open_cons
            else "No unresolved cross-document discrepancies were found in the active scope."
        )
        key_points = [
            f"{c['attribute_category']} ({c['severity']} Severity): {c['doc_a_title']} vs {c['doc_b_title']} — {c['ai_explanation']}"
            for c in con_summary[:5]
        ] or ["Run a consistency scan under Evidence & Consistency to evaluate newly uploaded files."]
        explanation = "Cross-document checks compare specifications, manufacturing batch records, stability reports, and labelling artwork for conflicting numeric limits and commitments."
        next_step = "Open Evidence & Consistency -> Cross-Document Consistency to assign CAPAs or reconcile conflicting values."
        actions = ["Review each High-severity conflict side-by-side", "Update specification or artwork before final eCTD assembly"]
    elif any(k in ql for k in ("await", "pending", "confirm", "review status", "which requirement")):
        headline = (
            f"{len(pending_reqs)} requirement(s) currently await reviewer confirmation, while {len(accepted_reqs)} requirement(s) are accepted."
        )
        key_points = [
            f"{r['id']} [{r['review_status']} · {r['suggested_ctd_module']}]: {r['requirement_text'][:180]}"
            for r in (pending_reqs or req_summary)[:5]
        ] or ["No extracted requirements match the selected product filter."]
        explanation = "Obligations flagged Pending Review or Uncertain retain human sign-off gates so automated extraction never self-approves regulatory applicability."
        next_step = "Inspect each Pending item in Requirements and record Accept, Edit, Uncertain, or Reject."
        actions = ["Verify CTD section mapping for Pending Review obligations", "Accept or revise statement wording before dossier readiness check"]
    elif any(k in ql for k in ("comparison", "update", "guideline", "amendment", "regulatory change")) and cmp_rows:
        headline = f"Found {len(cmp_rows)} tracked regulatory version comparison(s) with highlighted clause modifications."
        key_points = [f"{cm['publication_title']} ({cm['previous_version']} -> {cm['updated_version']}): {cm['impact_explanation']}" for cm in cmp_rows[:3]]
        explanation = "Regulatory change comparisons isolate added, removed, and tightened requirements (such as Zone IVb stability or nitrosamine risk evaluation)."
        next_step = "Review clause diffs in Regulatory Intelligence to verify impact on registered dossiers."
        actions = ["Verify effective dates on modified provisions", "Assess affected products in Change Management"]
    elif any(k in ql for k in ("deficien", "query", "queries", "authority", "response draft")) and def_rows:
        headline = f"Found {len(def_rows)} authority deficiency query/queries requiring tracked response packages."
        key_points = [
            f"{d['letter_reference']} {d['question_number']} ({d['ctd_section_ref']} · Due {d['due_date']}): {d['question_text'][:170]}"
            for d in def_rows
        ]
        explanation = "Each deficiency response should pair retrieved repository evidence with any missing confirmatory stability or risk evaluation documents."
        next_step = "Open Deficiencies & Responses to generate or finalize response text for pending queries."
        actions = ["Attach missing confirmatory documents referenced in queries", "Submit draft responses for RA Head approval"]
    elif any(k in ql for k in ("gap", "readiness", "missing", "compliance status")) and (pending_reqs or open_cons or chunks):
        headline = (
            f"Scope summary: {len(accepted_reqs)} accepted & {len(pending_reqs)} pending requirement(s), "
            f"{len(open_cons)} open consistency conflict(s), and {len(def_rows)} tracked authority query/queries."
        )
        key_points = []
        for r in pending_reqs[:3]:
            key_points.append(f"Requirement Gap ({r['id']} · {r['suggested_ctd_module']}): {r['requirement_text'][:160]}")
        for c in open_cons[:2]:
            key_points.append(f"Discrepancy ({c['attribute_category']}): {c['ai_explanation'][:160]}")
        if not key_points:
            key_points = _extract_relevant_sentences(user_query, chunks, 4) or ["Review product dossier completeness under CTD Dossier."]
        explanation = "Gaps combine missing CTD supporting modules (e.g., Nitrosamine Step 1 evaluation or bioequivalence documentation), OCR-blocked scanned PDFs, and unresolved specification discrepancies."
        next_step = "Resolve open High-severity consistency findings and upload missing CTD Module 1/3/5 evidence."
        actions = ["Resolve batch size / shelf-life / storage mismatches", "Complete pending reviewer confirmations in Requirements"]
    elif chunks:
        sents = _extract_relevant_sentences(user_query, chunks, 4)
        headline = f"Retrieved {len(chunks)} relevant document section(s) matching your query across authorized files."
        key_points = sents or [f"{r['id']} ({r['suggested_ctd_module']}): {r['requirement_text'][:160]}" for r in req_summary[:3]]
        explanation = "Answer synthesized directly from complete sentences extracted from the highest-scoring document pages."
        next_step = "Inspect the cited pages directly under Document Repository or Evidence & Consistency."
        actions = ["Verify numeric criteria on the cited pages", "Cross-check alignment across CTD Module 3 specs"]
    else:
        app_guide = _synthesize_app_guide(ql)
        if app_guide:
            return app_guide
        pharma_guide = _synthesize_pharma_domain_answer(ql)
        if pharma_guide:
            return pharma_guide
        headline = "RA π Assistant supports Pharmaceutical Regulations, CMC/GMP Quality, eCTD Dossiers, and Platform Workflows."
        key_points = [
            "Upload product or regulatory documents to receive page-cited repository analysis.",
            "Ask general pharmaceutical industry questions (ICH guidelines, CDSCO/FDA/EMA rules, Zone IVb stability, nitrosamines, OOS/CAPA, variations, validation).",
            "Ask how to configure users, products, eCTD mappings, deficiency responses, or exports in RA π.",
        ]
        explanation = "No matching uploaded passages were found in the active filter; RA π Assistant can still guide you on global pharmaceutical regulations or app operation."
        next_step = "Ask any pharmaceutical regulatory/quality question or upload a file in Document Repository."
        actions = ["Ask about ICH stability, nitrosamines, or Schedule M", "Ask how to register a product or create team users"]

    return {
        "direct_response": headline,
        "key_points": key_points,
        "supporting_explanation": explanation,
        "source_documents": list(dict.fromkeys(real_sources)) or ["Active Dossier Records"],
        "page_and_section_refs": list(dict.fromkeys(real_refs)) or ["Indexed Repository"],
        "relevant_provisions": [f"{r['id']} ({r['discipline']} / {r['suggested_ctd_module']} · {r['review_status']})" for r in req_summary[:4]] or ["None linked"],
        "uncertainty_or_missing": "Human RA verification required prior to regulatory submission decisions.",
        "suggested_next_action": next_step,
        "recommended_actions": actions,
    }


def run_copilot_rag(
    conn: sqlite3.Connection,
    organization_id: str,
    user_query: str,
    product_id: Optional[str] = None,
    document_id: Optional[str] = None,
    source_filter: str = "All Authorized Sources",
) -> Dict[str, Any]:
    chunks = retrieve_relevant_chunks(
        conn,
        organization_id=organization_id,
        query=user_query,
        product_id=product_id or None,
        document_id=document_id or None,
        source_filter=source_filter,
        top_k=6,
    )

    q_sql_req = "SELECT id, requirement_text, discipline, suggested_ctd_module, review_status FROM requirements WHERE organization_id = ?"
    req_params: List[Any] = [organization_id]
    if product_id:
        q_sql_req += " AND product_id = ?"
        req_params.append(product_id)
    req_summary = [dict(r) for r in conn.execute(q_sql_req + " LIMIT 12", tuple(req_params)).fetchall()]

    con_sql = "SELECT id, attribute_category, doc_a_title, doc_b_title, severity, investigation_status, ai_explanation FROM consistency_findings WHERE organization_id = ?"
    con_params: List[Any] = [organization_id]
    if product_id:
        con_sql += " AND product_id = ?"
        con_params.append(product_id)
    con_summary = [dict(r) for r in conn.execute(con_sql + " LIMIT 8", tuple(con_params)).fetchall()]

    real_sources = [f"{c['doc_title']} ({c['doc_version']})" for c in chunks]
    real_refs = [f"{c['doc_title']} · Page {c['page_number']} · {c['section_heading']}" for c in chunks]

    if _is_off_topic_query(user_query, bool(chunks or req_summary or con_summary)):
        parsed = _synthesize_local_copilot_response(
            conn, organization_id, user_query, product_id, chunks, req_summary, con_summary, real_sources, real_refs
        )
        run_id = _log_ai_run(
            conn, organization_id, "copilot_rag", "ra-pi-domain-guardrail",
            "local-guardrail", "success", 1, 0, "", cited_chunks=[],
        )
        return {"structured": parsed, "cited_chunks": [], "meta": {"model_used": "ra-pi-domain-guardrail", "execution_mode": "local-guardrail", "ai_run_id": run_id}}

    chunk_context = "\n\n".join(
        f"[{c['chunk_id']}] {c['origin_scope']} | {c['doc_title']} ({c['doc_version']}) | Page {c['page_number']} | {c['section_heading']}\n{c['chunk_text'][:550]}"
        for c in chunks
    )

    sys_p = (
        "You are RA π Assistant — an authoritative Pharmaceutical Industry Regulatory Affairs, Quality/CMC, GMP, Pharmacovigilance, Clinical/BE Specialist AND RA π Platform Guide.\n"
        "STRICT TOPIC LIMITATION:\n"
        "- Answer ONLY questions related to: (1) Pharmaceutical industry (Regulatory Affairs, CDSCO/USFDA/EMA/WHO PQ/MHRA, eCTD Modules 1–5, Quality/CMC, API/Formulation, Stability, Impurities/Nitrosamines, Analytical Validation, GMP/Schedule M, OOS/CAPA, Deviations, Variations/Change Control, Clinical Trials/Bioequivalence, Pharmacovigilance, Labeling/SmPC), (2) Uploaded/indexed dossier context, OR (3) Using RA π platform modules (Sign-In, User Admin, Organization AS WORKSTATION, Products, Sites, Documents, Requirements, Evidence, Consistency, Deficiencies, Workflow, Reports).\n"
        "- If asked ANY unrelated topic (sports, cooking, entertainment, non-pharma coding homework, politics, trivia), politely refuse in direct_response stating you are limited exclusively to pharmaceutical industry matters and RA π operations.\n"
        "ACCURACY RULES:\n"
        "- When uploaded repository chunks exist, prioritize and cite exact retrieved doc titles/pages; never invent uploaded filenames or batch metrics absent from context.\n"
        "- For general pharmaceutical regulatory or RA π workflow questions with no matching uploaded chunk, give authoritative pharmaceutical/platform guidance and note no company file is cited yet.\n"
        "- Never declare submissions approved or compliant.\n"
        "Reply ONLY with valid JSON containing ALL keys:\n"
        '{"direct_response": "1-2 clear summary sentences answering the question directly", '
        '"key_points": ["3 to 5 crisp, readable bullet points highlighting exact facts or findings"], '
        '"supporting_explanation": "Brief contextual reasoning in 2-3 clear sentences", '
        '"source_documents": [str], "page_and_section_refs": [str], "relevant_provisions": [str], '
        '"uncertainty_or_missing": "Specific missing documents, data gaps, or verification cautions", '
        '"suggested_next_action": "Clear, actionable 1-2 step recommendation", '
        '"recommended_actions": ["Short step 1", "Short step 2"]}'
    )
    usr_p = (
        f"Question: {user_query}\n"
        f"Source Filter: {source_filter}\n"
        f"RA π Modules: Workspace, Regulatory Hub, Product Registry, Document Repository, CTD Dossier, Requirements, Evidence & Consistency, AI Assistant, Change Management, Deficiencies & Responses, Workflow & User Admin (AS WORKSTATION), Audit & Reports.\n\n"
        f"=== RETRIEVED CHUNKS ===\n{chunk_context or 'No document chunks matched this filter.'}\n\n"
        f"=== TRACKED REQUIREMENTS SNAPSHOT ===\n{json.dumps(req_summary, ensure_ascii=False)[:1500]}\n\n"
        f"=== CONSISTENCY FINDINGS SNAPSHOT ===\n{json.dumps(con_summary, ensure_ascii=False)[:1200]}"
    )

    parsed, meta = call_openrouter_json(sys_p, usr_p, max_tokens=2600, temperature=0.15)

    if parsed and "raw_text" in parsed and "direct_response" not in parsed:
        raw = str(parsed["raw_text"])
        parsed = {
            "direct_response": raw[:700],
            "key_points": [s.strip() for s in raw.splitlines() if len(s.strip()) > 15][:4],
            "supporting_explanation": raw[700:1400] or "Synthesized from pharmaceutical guidance and active dossier context.",
            "source_documents": list(dict.fromkeys(real_sources)) or ["Pharmaceutical & Regulatory Guidance"],
            "page_and_section_refs": list(dict.fromkeys(real_refs)) or ["Indexed Reference"],
            "relevant_provisions": [f"{r['id']} ({r['discipline']} / {r['suggested_ctd_module']})" for r in req_summary[:4]] or ["General Regulatory Scope"],
            "uncertainty_or_missing": "Human regulatory review required prior to submission decisions.",
            "suggested_next_action": "Inspect cited pages or verify against regional authority guidelines.",
            "recommended_actions": ["Review applicable eCTD module expectations", "Verify product-specific specifications"],
        }
    elif not parsed or "direct_response" not in parsed or (
        "could not retrieve" in str(parsed.get("direct_response", "")).lower()
    ):
        parsed = _synthesize_local_copilot_response(
            conn, organization_id, user_query, product_id, chunks, req_summary, con_summary, real_sources, real_refs
        )
    else:
        if chunks:
            parsed["source_documents"] = list(dict.fromkeys(real_sources))
            parsed["page_and_section_refs"] = list(dict.fromkeys(real_refs))
        elif not parsed.get("source_documents"):
            parsed["source_documents"] = ["Pharmaceutical & Regulatory Guidance"]
            parsed["page_and_section_refs"] = ["Industry Standard / RA π Guide"]
        if not isinstance(parsed.get("key_points"), list):
            parsed["key_points"] = []
        if not isinstance(parsed.get("recommended_actions"), list):
            parsed["recommended_actions"] = [str(parsed.get("suggested_next_action", "")).strip()] if parsed.get("suggested_next_action") else []

    run_id = _log_ai_run(
        conn, organization_id, "copilot_rag", meta["model_used"],
        meta["execution_mode"], meta["status"], meta["latency_ms"], meta.get("token_estimate", 0), meta.get("error", ""),
        cited_chunks=chunks,
    )
    return {
        "structured": parsed,
        "cited_chunks": chunks,
        "meta": {**meta, "ai_run_id": run_id},
    }
