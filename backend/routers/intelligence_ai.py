"""Routers for Modules 06 (AI Requirement Extraction), 07 (Evidence & Consistency), 08 (RA pi Copilot)."""

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from backend.db.database import db_session, new_id, record_audit_event, row_to_dict, rows_to_dicts, utc_now
from backend.deps import ActorContext, assert_perm, get_actor
from backend.services.openrouter_service import (
    extract_and_classify_requirements_ai,
    run_copilot_rag,
    run_evidence_assessment_ai,
    scan_product_consistency_ai,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Module 06: AI Requirement Extraction & Reviewer Actions
# ---------------------------------------------------------------------------
class ExtractReqPayload(BaseModel):
    document_id: Optional[str] = None
    product_id: Optional[str] = None
    source_name: str = "Uploaded Guidance Extract"
    authority_name: str = "CDSCO / Regulatory Source"
    jurisdiction: str = "India"
    raw_text: str = ""


class ReqReviewPayload(BaseModel):
    action: str  # Accepted | Edited | Rejected | Uncertain | Request Reassessment
    requirement_text: Optional[str] = None
    discipline: Optional[str] = None
    suggested_ctd_module: Optional[str] = None
    requirement_category: Optional[str] = None
    reviewer_comments: str = ""


@router.get("/requirements")
def list_requirements(product_id: str = "", discipline: str = "", category: str = "", status: str = "", actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = "SELECT r.*, p.product_name FROM requirements r LEFT JOIN products p ON p.id = r.product_id WHERE r.organization_id = ?"
        params: List[Any] = [actor.organization_id]
        if product_id:
            sql += " AND r.product_id = ?"
            params.append(product_id)
        if discipline:
            sql += " AND r.discipline = ?"
            params.append(discipline)
        if category:
            sql += " AND r.requirement_category = ?"
            params.append(category)
        if status:
            sql += " AND r.review_status = ?"
            params.append(status)
        sql += " ORDER BY r.id"
        reqs = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT id, title, filename, file_format FROM documents WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"requirements": reqs, "products": products, "documents": docs}


@router.post("/requirements/extract")
def run_requirement_extraction(payload: ExtractReqPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    pages: List[Dict[str, Any]] = []
    source_label = payload.source_name

    with db_session() as conn:
        if payload.document_id:
            doc = row_to_dict(conn.execute("SELECT * FROM documents WHERE id = ? AND organization_id = ?", (payload.document_id, actor.organization_id)).fetchone())
            if not doc:
                raise HTTPException(status_code=404, detail="Source document not found")
            source_label = doc["filename"]
            chunks = rows_to_dicts(conn.execute("SELECT page_number, section_heading, chunk_text FROM document_chunks WHERE document_id = ? ORDER BY page_number, chunk_index", (payload.document_id,)).fetchall())
            for ch in chunks:
                pages.append({"page_number": ch["page_number"], "section": ch["section_heading"], "text": ch["chunk_text"]})
        elif payload.raw_text.strip():
            pages = [{"page_number": 1, "section": "Submitted Regulatory Excerpt", "text": payload.raw_text.strip()}]
        else:
            raise HTTPException(status_code=400, detail="Select a processed document or provide regulatory text to extract.")

        res = extract_and_classify_requirements_ai(conn, actor.organization_id, source_label, pages)
        saved_ids: List[str] = []
        now = utc_now()
        for item in res["items"]:
            rid = new_id("REQ")
            conn.execute(
                "INSERT INTO requirements VALUES (?, ?, ?, NULL, ?, ?, ?, ?, 'v1.0', ?, ?, ?, ?, ?, ?, 'High', ?, ?, ?, ?, ?, 'Pending Review', '', '', 0, ?)",
                (
                    rid, actor.organization_id, payload.product_id or None, payload.document_id or None,
                    payload.authority_name, payload.jurisdiction, source_label,
                    item["original_section"], f"p. {item['page_ref']}", item["requirement_text"],
                    item["requirement_category"], item["discipline"], item["suggested_ctd_module"],
                    item["applicability_explanation"], item.get("effective_date", ""), item.get("exceptions_note", ""),
                    item["extraction_method"], int(item["ai_generated"]), now,
                ),
            )
            saved_ids.append(rid)

        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REQUIREMENTS_EXTRACTED", "requirement_batch", source_label, f"Extracted {len(saved_ids)} candidate requirement(s) via {res['meta']['model_used']}.", {"ids": saved_ids})
        return {"extracted_count": len(saved_ids), "requirement_ids": saved_ids, "meta": res["meta"]}


@router.post("/requirements/{req_id}/review")
def review_requirement(req_id: str, payload: ReqReviewPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "requirement:review")
    allowed = {"Accepted", "Edited", "Rejected", "Uncertain", "Reassessment Requested"}
    status_val = "Reassessment Requested" if payload.action == "Request Reassessment" else payload.action
    if status_val not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid review action: {payload.action}")

    with db_session() as conn:
        req = row_to_dict(conn.execute("SELECT * FROM requirements WHERE id = ? AND organization_id = ?", (req_id, actor.organization_id)).fetchone())
        if not req:
            raise HTTPException(status_code=404, detail="Requirement not found")

        conn.execute(
            """
            UPDATE requirements SET
                requirement_text = ?, discipline = ?, suggested_ctd_module = ?,
                requirement_category = ?, review_status = ?, reviewer_comments = ?,
                reviewed_by = ?, updated_at = ?
            WHERE id = ? AND organization_id = ?
            """,
            (
                payload.requirement_text or req["requirement_text"],
                payload.discipline or req["discipline"],
                payload.suggested_ctd_module or req["suggested_ctd_module"],
                payload.requirement_category or req["requirement_category"],
                status_val,
                payload.reviewer_comments,
                actor.full_name,
                utc_now(),
                req_id,
                actor.organization_id,
            ),
        )
        conn.execute(
            "INSERT INTO reviews VALUES (?, ?, 'requirement', ?, ?, ?, ?, ?, ?, ?)",
            (new_id("REV"), actor.organization_id, req_id, actor.user_id, actor.full_name, actor.role_name, status_val, payload.reviewer_comments, utc_now()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REQUIREMENT_REVIEWED", "requirement", req_id, f"Reviewer marked requirement {req_id} as '{status_val}'.")
        return {"updated": True, "review_status": status_val}


@router.delete("/requirements/{req_id}")
def delete_requirement(req_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "requirement:review")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, requirement_text FROM requirements WHERE id = ? AND organization_id = ?", (req_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Requirement not found")
        conn.execute("DELETE FROM reviews WHERE entity_type = 'requirement' AND entity_id = ? AND organization_id = ?", (req_id, actor.organization_id))
        conn.execute("DELETE FROM requirements WHERE id = ? AND organization_id = ?", (req_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REQUIREMENT_DELETED", "requirement", req_id, f"Deleted requirement '{row['requirement_text'][:80]}'.")
        return {"deleted": True, "id": req_id}


# ---------------------------------------------------------------------------
# Module 07: AI Evidence Intelligence & Cross-Document Consistency
# ---------------------------------------------------------------------------
class AssessEvidencePayload(BaseModel):
    requirement_id: str
    product_id: Optional[str] = None


class UpdateEvidencePayload(BaseModel):
    assessment_status: str
    reviewer_comments: str = ""


class ConsistencyScanPayload(BaseModel):
    product_id: str


class UpdateConsistencyPayload(BaseModel):
    investigation_status: str
    resolution_notes: str = ""
    assigned_to: str = ""


ALLOWED_EVIDENCE_STATES = {
    "Evidence not located",
    "Potential evidence found",
    "Awaiting review",
    "Evidence verified",
    "Confirmed gap",
    "Not applicable",
    "Reassessment required",
}


@router.get("/evidence")
def list_evidence_workspace(product_id: str = "", status: str = "", actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = """
            SELECT e.*, r.requirement_text, r.discipline, r.suggested_ctd_module, r.authority_name, r.priority, p.product_name
            FROM evidence_matches e
            JOIN requirements r ON r.id = e.requirement_id
            LEFT JOIN products p ON p.id = e.product_id
            WHERE e.organization_id = ?
        """
        params: List[Any] = [actor.organization_id]
        if product_id:
            sql += " AND e.product_id = ?"
            params.append(product_id)
        if status:
            sql += " AND e.assessment_status = ?"
            params.append(status)
        sql += " ORDER BY e.id"
        matches = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        requirements = rows_to_dicts(conn.execute("SELECT id, requirement_text, product_id, suggested_ctd_module FROM requirements WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"evidence_matches": matches, "products": products, "requirements": requirements}


@router.post("/evidence/assess")
def run_evidence_match(payload: AssessEvidencePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    with db_session() as conn:
        req = row_to_dict(conn.execute("SELECT * FROM requirements WHERE id = ? AND organization_id = ?", (payload.requirement_id, actor.organization_id)).fetchone())
        if not req:
            raise HTTPException(status_code=404, detail="Requirement not found")
        prod_id = payload.product_id or req.get("product_id")
        res = run_evidence_assessment_ai(conn, actor.organization_id, req, product_id=prod_id)
        evd_id = new_id("EVD")
        dos_row = conn.execute("SELECT id FROM ctd_dossiers WHERE product_id = ? AND organization_id = ? LIMIT 1", (prod_id, actor.organization_id)).fetchone() if prod_id else None
        conn.execute(
            "INSERT INTO evidence_matches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, '', '', ?)",
            (
                evd_id, actor.organization_id, prod_id, dos_row["id"] if dos_row else None,
                payload.requirement_id, res["matched_document_id"], res["matched_doc_title"],
                res["matched_doc_version"], res["page_ref"], res["section_ref"],
                res["extracted_evidence"], res["match_explanation"], json.dumps(res["retrieval_signals"]),
                res["uncertainty_note"], res["assessment_status"], utc_now(),
            ),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "EVIDENCE_ASSESSMENT_RUN", "evidence_match", evd_id, f"Ran hybrid AI evidence retrieval for {payload.requirement_id} -> '{res['assessment_status']}'.")
        return {"id": evd_id, **res}


@router.patch("/evidence/{evd_id}")
def update_evidence_status(evd_id: str, payload: UpdateEvidencePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "evidence:review")
    if payload.assessment_status not in ALLOWED_EVIDENCE_STATES:
        raise HTTPException(status_code=400, detail="Unsupported assessment state")
    with db_session() as conn:
        if not conn.execute("SELECT id FROM evidence_matches WHERE id = ? AND organization_id = ?", (evd_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Evidence record not found")
        conn.execute(
            "UPDATE evidence_matches SET assessment_status = ?, reviewer_name = ?, reviewer_comments = ?, updated_at = ? WHERE id = ?",
            (payload.assessment_status, actor.full_name, payload.reviewer_comments, utc_now(), evd_id),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "EVIDENCE_STATUS_UPDATED", "evidence_match", evd_id, f"Set evidence {evd_id} state to '{payload.assessment_status}'.")
        return {"updated": True}


@router.delete("/evidence/{evd_id}")
def delete_evidence_match(evd_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "evidence:review")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, matched_doc_title FROM evidence_matches WHERE id = ? AND organization_id = ?", (evd_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Evidence record not found")
        conn.execute("DELETE FROM evidence_matches WHERE id = ? AND organization_id = ?", (evd_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "EVIDENCE_DELETED", "evidence_match", evd_id, f"Deleted evidence record {evd_id} ({row['matched_doc_title']}).")
        return {"deleted": True, "id": evd_id}


@router.get("/consistency")
def list_consistency_findings(product_id: str = "", actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = "SELECT f.*, p.product_name FROM consistency_findings f JOIN products p ON p.id = f.product_id WHERE f.organization_id = ?"
        params: List[Any] = [actor.organization_id]
        if product_id:
            sql += " AND f.product_id = ?"
            params.append(product_id)
        sql += " ORDER BY f.id"
        findings = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"findings": findings, "products": products}


@router.post("/consistency/scan")
def run_consistency_scan(payload: ConsistencyScanPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    now = utc_now()
    with db_session() as conn:
        prod = row_to_dict(conn.execute("SELECT id, product_name FROM products WHERE id = ? AND organization_id = ?", (payload.product_id, actor.organization_id)).fetchone())
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found")
        res = scan_product_consistency_ai(conn, actor.organization_id, prod["id"], prod["product_name"])
        created = []
        for f in res["findings"]:
            fid = new_id("CON")
            conn.execute(
                "INSERT INTO consistency_findings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open Finding', '', ?, 1, ?, ?)",
                (
                    fid, actor.organization_id, prod["id"], f["attribute_category"],
                    f["doc_a_id"], f["doc_a_title"], f["doc_a_ref"], f["doc_a_value"],
                    f["doc_b_id"], f["doc_b_title"], f["doc_b_ref"], f["doc_b_value"],
                    f["severity"], f["ai_explanation"], actor.full_name, now, now,
                ),
            )
            created.append(fid)
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CONSISTENCY_SCAN_RUN", "product", prod["id"], f"Executed cross-document consistency scan on {prod['product_name']}; {len(created)} new finding(s).")
        return {"created_ids": created, "meta": res["meta"]}


@router.patch("/consistency/{finding_id}")
def update_consistency_finding(finding_id: str, payload: UpdateConsistencyPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "evidence:review")
    with db_session() as conn:
        if not conn.execute("SELECT id FROM consistency_findings WHERE id = ? AND organization_id = ?", (finding_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Finding not found")
        conn.execute(
            "UPDATE consistency_findings SET investigation_status = ?, resolution_notes = ?, assigned_to = ?, updated_at = ? WHERE id = ?",
            (payload.investigation_status, payload.resolution_notes, payload.assigned_to or actor.full_name, utc_now(), finding_id),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CONSISTENCY_UPDATED", "consistency_finding", finding_id, f"Updated finding {finding_id} to '{payload.investigation_status}'.")
        return {"updated": True}


@router.delete("/consistency/{finding_id}")
def delete_consistency_finding(finding_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "evidence:review")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, attribute_category FROM consistency_findings WHERE id = ? AND organization_id = ?", (finding_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Consistency finding not found")
        conn.execute("DELETE FROM consistency_findings WHERE id = ? AND organization_id = ?", (finding_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CONSISTENCY_DELETED", "consistency_finding", finding_id, f"Deleted consistency finding {finding_id} ({row['attribute_category']}).")
        return {"deleted": True, "id": finding_id}


# ---------------------------------------------------------------------------
# Module 08: RA pi AI Copilot (OpenRouter RAG)
# ---------------------------------------------------------------------------
class CreateConversationPayload(BaseModel):
    title: str = "New Regulatory Consultation"
    product_id: str = ""
    document_id: str = ""
    source_filter: str = "All Authorized Sources"


class CopilotAskPayload(BaseModel):
    question: str
    product_id: str = ""
    document_id: str = ""
    source_filter: str = "All Authorized Sources"


class FeedbackPayload(BaseModel):
    feedback: str  # up | down


@router.get("/copilot/conversations")
def list_copilot_conversations(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        convs = rows_to_dicts(conn.execute("SELECT * FROM copilot_conversations WHERE organization_id = ? ORDER BY updated_at DESC", (actor.organization_id,)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT id, title, current_version FROM documents WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"conversations": convs, "products": products, "documents": docs}


@router.post("/copilot/conversations")
def create_copilot_conversation(payload: CreateConversationPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    cid = new_id("COP")
    now = utc_now()
    with db_session() as conn:
        conn.execute(
            "INSERT INTO copilot_conversations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, actor.organization_id, actor.user_id, payload.title, payload.product_id, payload.document_id, payload.source_filter, now, now),
        )
        return {"id": cid}


@router.get("/copilot/conversations/{conv_id}")
def get_copilot_messages(conv_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        conv = row_to_dict(conn.execute("SELECT * FROM copilot_conversations WHERE id = ? AND organization_id = ?", (conv_id, actor.organization_id)).fetchone())
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        msgs = rows_to_dicts(conn.execute("SELECT * FROM copilot_messages WHERE conversation_id = ? ORDER BY created_at ASC, id ASC", (conv_id,)).fetchall())
        return {"conversation": conv, "messages": msgs}


@router.delete("/copilot/conversations/{conv_id}")
def clear_copilot_conversation(
    conv_id: str,
    delete_thread: bool = Query(default=False),
    actor: ActorContext = Depends(get_actor),
) -> Dict[str, Any]:
    with db_session() as conn:
        if not conn.execute("SELECT id FROM copilot_conversations WHERE id = ? AND organization_id = ?", (conv_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Conversation not found")
        conn.execute("DELETE FROM copilot_messages WHERE conversation_id = ?", (conv_id,))
        if delete_thread:
            conn.execute("DELETE FROM copilot_conversations WHERE id = ? AND organization_id = ?", (conv_id, actor.organization_id))
            return {"deleted": True, "id": conv_id}
        return {"cleared": True}


@router.post("/copilot/conversations/{conv_id}/ask")
def ask_copilot(conv_id: str, payload: CopilotAskPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    now = utc_now()
    with db_session() as conn:
        conv = row_to_dict(conn.execute("SELECT * FROM copilot_conversations WHERE id = ? AND organization_id = ?", (conv_id, actor.organization_id)).fetchone())
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")

        conn.execute(
            "INSERT INTO copilot_messages VALUES (?, ?, 'user', ?, '{}', '', 'user', ?)",
            (new_id("MSG"), conv_id, payload.question.strip(), now),
        )
        rag = run_copilot_rag(
            conn,
            organization_id=actor.organization_id,
            user_query=payload.question.strip(),
            product_id=payload.product_id or conv.get("product_id") or None,
            document_id=payload.document_id or conv.get("document_id") or None,
            source_filter=payload.source_filter or conv.get("source_filter") or "All Authorized Sources",
        )
        st = rag["structured"]
        md = (
            f"**Direct Response:** {st.get('direct_response', '')}\n\n"
            f"**Supporting Explanation:** {st.get('supporting_explanation', '')}\n\n"
            f"**Uncertainty / Missing Information:** {st.get('uncertainty_or_missing', '')}\n\n"
            f"**Suggested Next Action:** {st.get('suggested_next_action', '')}"
        )
        asst_id = new_id("MSG")
        conn.execute(
            "INSERT INTO copilot_messages VALUES (?, ?, 'assistant', ?, ?, '', ?, ?)",
            (asst_id, conv_id, md, json.dumps(st), rag["meta"]["execution_mode"], utc_now()),
        )
        conn.execute(
            "UPDATE copilot_conversations SET title = CASE WHEN title = 'New Regulatory Consultation' THEN ? ELSE title END, product_id = ?, document_id = ?, source_filter = ?, updated_at = ? WHERE id = ?",
            (payload.question.strip()[:48], payload.product_id, payload.document_id, payload.source_filter, utc_now(), conv_id),
        )
        return {"message_id": asst_id, "structured": st, "cited_chunks": rag["cited_chunks"], "meta": rag["meta"]}


@router.post("/copilot/messages/{msg_id}/feedback")
def set_message_feedback(msg_id: str, payload: FeedbackPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        conn.execute("UPDATE copilot_messages SET feedback = ? WHERE id = ?", (payload.feedback, msg_id))
        return {"updated": True}
