"""Routers for Modules 09 (Change Impact), 10 (Deficiencies), 11 (Workflow & Audit), 12 (Reports)."""

from io import BytesIO
import json
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.db.database import db_session, new_id, record_audit_event, row_to_dict, rows_to_dicts, utc_now
from backend.deps import ActorContext, assert_perm, get_actor
from backend.services.openrouter_service import assess_change_impact_ai, draft_deficiency_response_ai
from backend.services.report_service import REPORT_DEFINITIONS, export_report_excel, export_report_pdf, fetch_report_dataset

router = APIRouter()


# ---------------------------------------------------------------------------
# Module 09: Change Impact & Variation Management
# ---------------------------------------------------------------------------
class ChangeEventPayload(BaseModel):
    product_id: str
    change_category: str
    title: str
    existing_state: str
    proposed_state: str
    reason: str
    supporting_doc_ids: List[str] = []
    proposed_date: str = "2027-01-31"
    reviewer_name: str = ""


class ChangeReviewPayload(BaseModel):
    decision: str  # Sent to RA/QA Approval | Variation Confirmed by RA | Rejected
    rationale: str = ""


@router.get("/changes")
def list_changes(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        events = rows_to_dicts(
            conn.execute(
                """
                SELECT c.*, p.product_name, a.id AS assessment_id, a.affected_products_json,
                       a.affected_registrations_json, a.relevant_ctd_sections_json,
                       a.evidence_requiring_review_json, a.applicable_provisions_json,
                       a.draft_impact_report, a.suggested_tasks_json, a.suggested_variation_type,
                       a.execution_mode, a.review_decision
                FROM change_events c
                JOIN products p ON p.id = c.product_id
                LEFT JOIN regulatory_assessments a ON a.change_event_id = c.id
                WHERE c.organization_id = ?
                ORDER BY c.created_at DESC
                """,
                (actor.organization_id,),
            ).fetchall()
        )
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT id, title, ctd_module FROM documents WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"changes": events, "products": products, "documents": docs}


@router.post("/changes")
def create_change_event(payload: ChangeEventPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "change:write")
    cid = new_id("CHG")
    with db_session() as conn:
        if not conn.execute("SELECT id FROM products WHERE id = ? AND organization_id = ?", (payload.product_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Product not found")
        conn.execute(
            "INSERT INTO change_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Registered — Awaiting Impact Run', ?)",
            (
                cid, actor.organization_id, payload.product_id, payload.change_category, payload.title,
                payload.existing_state, payload.proposed_state, payload.reason,
                json.dumps(payload.supporting_doc_ids), payload.proposed_date, actor.full_name, payload.reviewer_name, utc_now(),
            ),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CHANGE_EVENT_CREATED", "change_event", cid, f"Registered change event '{payload.title}' ({payload.change_category}).")
        return {"id": cid}


@router.post("/changes/{change_id}/assess")
def run_change_impact_assessment(change_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    with db_session() as conn:
        ch = row_to_dict(conn.execute("SELECT * FROM change_events WHERE id = ? AND organization_id = ?", (change_id, actor.organization_id)).fetchone())
        if not ch:
            raise HTTPException(status_code=404, detail="Change event not found")
        prod = row_to_dict(conn.execute("SELECT * FROM products WHERE id = ?", (ch["product_id"],)).fetchone())
        regs = rows_to_dicts(conn.execute("SELECT * FROM product_registrations WHERE product_id = ?", (ch["product_id"],)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT * FROM documents WHERE product_id = ?", (ch["product_id"],)).fetchall())

        ai_res = assess_change_impact_ai(conn, actor.organization_id, ch, prod["product_name"], regs, docs)
        a = ai_res["assessment"]
        asm_id = new_id("ASM")
        conn.execute("DELETE FROM regulatory_assessments WHERE change_event_id = ?", (change_id,))
        conn.execute(
            "INSERT INTO regulatory_assessments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Awaiting RA/QA Review', ?)",
            (
                asm_id, actor.organization_id, change_id, json.dumps([prod["product_name"]]),
                json.dumps(a["affected_registrations"]), json.dumps(a["relevant_ctd_sections"]),
                json.dumps([d["id"] for d in docs]), json.dumps(a["evidence_to_review"]),
                json.dumps(a["applicable_provisions"]), a["draft_impact_report"],
                json.dumps(a["suggested_tasks"]), a["suggested_variation_type"],
                ai_res["meta"]["execution_mode"], utc_now(),
            ),
        )
        conn.execute("UPDATE change_events SET status = 'Pending RA/QA Review' WHERE id = ?", (change_id,))
        qa = conn.execute(
            "SELECT id FROM users WHERE organization_id = ? AND role_id = 'ROLE-QA-REV' AND is_active = 1 LIMIT 1",
            (actor.organization_id,),
        ).fetchone()
        qa_uid = qa["id"] if qa else actor.user_id
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?, 'Variation Impact Approval', ?, 'change_event', ?, ?, 'Quality Assurance Reviewer', 'High', ?, 'Pending Approval', ?)",
            (new_id("TSK"), actor.organization_id, f"Review Change Impact: {ch['title'][:65]}", change_id, qa_uid, ch["proposed_date"], utc_now()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CHANGE_IMPACT_ASSESSED", "change_event", change_id, f"Generated AI impact assessment for {change_id} (never auto-approved).")
        return {"assessment_id": asm_id, "assessment": a, "meta": ai_res["meta"]}


@router.post("/changes/{change_id}/review")
def review_change_assessment(change_id: str, payload: ChangeReviewPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "workflow:approve")
    with db_session() as conn:
        if not conn.execute("SELECT id FROM change_events WHERE id = ? AND organization_id = ?", (change_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Change event not found")
        conn.execute("UPDATE regulatory_assessments SET review_decision = ? WHERE change_event_id = ?", (payload.decision, change_id))
        conn.execute("UPDATE change_events SET status = ? WHERE id = ?", (payload.decision, change_id))
        conn.execute(
            "INSERT INTO approvals VALUES (?, ?, 'change_event', ?, ?, ?, ?, ?, ?, ?)",
            (new_id("APR"), actor.organization_id, change_id, actor.user_id, actor.full_name, actor.role_name, payload.decision, payload.rationale, utc_now()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CHANGE_REVIEW_RECORDED", "change_event", change_id, f"RA/QA review decision: '{payload.decision}'.")
        return {"updated": True}


@router.delete("/changes/{change_id}")
def delete_change_event(change_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "change:write")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, title FROM change_events WHERE id = ? AND organization_id = ?", (change_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Change event not found")
        conn.execute("DELETE FROM change_events WHERE id = ? AND organization_id = ?", (change_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CHANGE_DELETED", "change_event", change_id, f"Deleted change event '{row['title']}'.")
        return {"deleted": True, "id": change_id}


# ---------------------------------------------------------------------------
# Module 10: Deficiency & Response Management
# ---------------------------------------------------------------------------
class DeficiencyCreatePayload(BaseModel):
    product_id: str
    authority_name: str
    letter_reference: str
    letter_text: str
    due_date: str = "2026-12-20"
    owner_name: str = ""


class DeficiencyUpdatePayload(BaseModel):
    status: str  # Open | Assigned | Draft | Pending review | Approved | Closed
    draft_text: Optional[str] = None
    owner_name: Optional[str] = None
    due_date: Optional[str] = None


@router.get("/deficiencies")
def list_deficiencies(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        queries = rows_to_dicts(
            conn.execute(
                "SELECT d.*, p.product_name FROM deficiency_queries d JOIN products p ON p.id = d.product_id WHERE d.organization_id = ? ORDER BY d.created_at DESC",
                (actor.organization_id,),
            ).fetchall()
        )
        drafts = rows_to_dicts(conn.execute("SELECT * FROM response_drafts WHERE organization_id = ? ORDER BY version_number DESC", (actor.organization_id,)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"deficiencies": queries, "drafts": drafts, "products": products}


@router.post("/deficiencies")
def ingest_deficiency_questions(payload: DeficiencyCreatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "deficiency:write")
    raw_lines = [ln.strip() for ln in payload.letter_text.splitlines() if ln.strip()]
    # Parse numbered questions cleanly (Q1., 1., Query 1:) or treat entire block as Q1
    questions: List[str] = []
    cur: List[str] = []
    q_prefix = r"^(?:(?:Q|Query)\s*\d+[\.\:\)\-\s]+|\d+[\.\)\:]\s+)"
    for ln in raw_lines:
        cleaned = re.sub(q_prefix, "", ln, flags=re.IGNORECASE).strip()
        if re.match(q_prefix, ln, re.IGNORECASE) and cur:
            questions.append(" ".join(cur))
            cur = [cleaned]
        else:
            cur.append(cleaned)
    if cur:
        questions.append(" ".join(cur))
    questions = [q for q in questions if len(q) >= 10] or [payload.letter_text.strip()]

    created_ids = []
    now = utc_now()
    with db_session() as conn:
        for idx, qtxt in enumerate(questions[:12], start=1):
            did = new_id("DEF")
            qlow = qtxt.lower()
            cat = "Quality/CMC" if any(k in qlow for k in ("assay", "dissolution", "stability", "impurity", "nitrosamine", "batch")) else ("GMP Compliance" if "gmp" in qlow else ("Labelling" if "label" in qlow or "carton" in qlow else "Clinical / Regulatory"))
            ctd_ref = "Module 3.2.P.8" if "stability" in qlow else ("Module 3.2.P.5.5" if "nitrosamine" in qlow else ("Module 1.3" if "label" in qlow else "Module 3 / 5"))
            conn.execute(
                "INSERT INTO deficiency_queries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', '[\"Verify supporting module PDF attachment\"]', ?, ?, 'Open', ?)",
                (did, actor.organization_id, payload.product_id, payload.authority_name, payload.letter_reference, f"Q{idx}", qtxt, cat, ctd_ref, payload.owner_name or actor.full_name, payload.due_date, now),
            )
            created_ids.append(did)
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DEFICIENCY_INGESTED", "deficiency_letter", payload.letter_reference, f"Parsed {len(created_ids)} authority question(s) from '{payload.letter_reference}'.")
        return {"created_ids": created_ids}


@router.post("/deficiencies/{def_id}/draft")
def ai_draft_deficiency_response(def_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    with db_session() as conn:
        q = row_to_dict(conn.execute("SELECT * FROM deficiency_queries WHERE id = ? AND organization_id = ?", (def_id, actor.organization_id)).fetchone())
        if not q:
            raise HTTPException(status_code=404, detail="Deficiency query not found")
        res = draft_deficiency_response_ai(conn, actor.organization_id, q, q["product_id"])
        ver_no = conn.execute("SELECT COALESCE(MAX(version_number), 0) + 1 FROM response_drafts WHERE deficiency_id = ?", (def_id,)).fetchone()[0]
        drf_id = new_id("DRF")
        conn.execute(
            "INSERT INTO response_drafts VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', ?)",
            (drf_id, actor.organization_id, def_id, ver_no, res["draft"]["draft_text"], json.dumps(res["citations"]), res["meta"]["execution_mode"], actor.full_name, utc_now()),
        )
        conn.execute("UPDATE deficiency_queries SET status = 'Draft' WHERE id = ?", (def_id,))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DEFICIENCY_DRAFT_CREATED", "deficiency", def_id, f"Generated AI response draft v{ver_no} ({res['meta']['model_used']}).")
        return {"draft_id": drf_id, "version_number": ver_no, "draft": res["draft"], "meta": res["meta"]}


@router.patch("/deficiencies/{def_id}")
def update_deficiency_query(def_id: str, payload: DeficiencyUpdatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if payload.status in ("Approved", "Closed"):
        assert_perm(actor, "workflow:approve")
    else:
        assert_perm(actor, "deficiency:write")

    with db_session() as conn:
        q = row_to_dict(conn.execute("SELECT * FROM deficiency_queries WHERE id = ? AND organization_id = ?", (def_id, actor.organization_id)).fetchone())
        if not q:
            raise HTTPException(status_code=404, detail="Deficiency query not found")
        conn.execute(
            "UPDATE deficiency_queries SET status = ?, owner_name = COALESCE(?, owner_name), due_date = COALESCE(?, due_date) WHERE id = ?",
            (payload.status, payload.owner_name, payload.due_date, def_id),
        )
        if payload.draft_text is not None:
            ver_no = conn.execute("SELECT COALESCE(MAX(version_number), 0) + 1 FROM response_drafts WHERE deficiency_id = ?", (def_id,)).fetchone()[0]
            conn.execute(
                "INSERT INTO response_drafts VALUES (?, ?, ?, ?, ?, '[]', 'Reviewer Edited', ?, ?, ?)",
                (new_id("DRF"), actor.organization_id, def_id, ver_no, payload.draft_text, actor.full_name, actor.full_name if payload.status == "Approved" else "", utc_now()),
            )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DEFICIENCY_UPDATED", "deficiency", def_id, f"Updated deficiency {def_id} to '{payload.status}'.")
        return {"updated": True}


@router.delete("/deficiencies/{def_id}")
def delete_deficiency_query(def_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "deficiency:write")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, letter_reference, question_number FROM deficiency_queries WHERE id = ? AND organization_id = ?", (def_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Deficiency query not found")
        conn.execute("DELETE FROM deficiency_queries WHERE id = ? AND organization_id = ?", (def_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DEFICIENCY_DELETED", "deficiency", def_id, f"Deleted deficiency {row['letter_reference']} {row['question_number']}.")
        return {"deleted": True, "id": def_id}


# ---------------------------------------------------------------------------
# Module 11: Workflow, RBAC Roles & Audit History
# ---------------------------------------------------------------------------
class TaskCreatePayload(BaseModel):
    task_type: str
    title: str
    entity_type: str = "general"
    entity_id: str = "DEMO"
    assigned_role: str = "Regulatory Affairs Reviewer"
    priority: str = "High"
    due_date: str = "2026-12-15"


class TaskTransitionPayload(BaseModel):
    new_status: str  # In Progress | Pending Approval | Completed | Rejected
    comment: str = ""


@router.get("/workflow/overview")
def workflow_overview(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    org = actor.organization_id
    with db_session() as conn:
        tasks = rows_to_dicts(conn.execute("SELECT * FROM tasks WHERE organization_id = ? ORDER BY due_date ASC", (org,)).fetchall())
        roles_all = rows_to_dicts(conn.execute("SELECT * FROM roles ORDER BY id").fetchall())
        role_names = [r["name"] for r in roles_all]
        reviews = rows_to_dicts(conn.execute("SELECT * FROM reviews WHERE organization_id = ? ORDER BY created_at DESC LIMIT 40", (org,)).fetchall())
        approvals = rows_to_dicts(conn.execute("SELECT * FROM approvals WHERE organization_id = ? ORDER BY approved_at DESC LIMIT 40", (org,)).fetchall())
        if actor.is_admin:
            roles = roles_all
            role_perms = rows_to_dicts(conn.execute("SELECT role_id, permission_code FROM role_permissions").fetchall())
            audit = rows_to_dicts(conn.execute("SELECT * FROM audit_events WHERE organization_id = ? ORDER BY created_at DESC LIMIT 100", (org,)).fetchall())
            ai_runs = rows_to_dicts(conn.execute("SELECT * FROM ai_processing_runs WHERE organization_id = ? ORDER BY created_at DESC LIMIT 40", (org,)).fetchall())
        else:
            roles = []
            role_perms = []
            audit = []
            ai_runs = []
        return {
            "tasks": tasks,
            "role_names": role_names,
            "roles": roles,
            "role_permissions": role_perms,
            "reviews": reviews,
            "approvals": approvals,
            "audit_events": audit,
            "ai_runs": ai_runs,
        }


@router.post("/workflow/tasks")
def create_workflow_task(payload: TaskCreatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "requirement:review")
    tid = new_id("TSK")
    with db_session() as conn:
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?)",
            (tid, actor.organization_id, payload.task_type, payload.title, payload.entity_type, payload.entity_id, actor.user_id, payload.assigned_role, payload.priority, payload.due_date, utc_now()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "TASK_CREATED", "task", tid, f"Created workflow task '{payload.title}' assigned to {payload.assigned_role}.")
        return {"id": tid}


@router.post("/workflow/tasks/{task_id}/transition")
def transition_task(task_id: str, payload: TaskTransitionPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if payload.new_status in ("Completed", "Rejected"):
        assert_perm(actor, "workflow:approve")
    else:
        assert_perm(actor, "requirement:review")

    with db_session() as conn:
        t = row_to_dict(conn.execute("SELECT * FROM tasks WHERE id = ? AND organization_id = ?", (task_id, actor.organization_id)).fetchone())
        if not t:
            raise HTTPException(status_code=404, detail="Task not found")
        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (payload.new_status, task_id))
        if payload.comment.strip():
            conn.execute(
                "INSERT INTO comments VALUES (?, ?, 'task', ?, ?, ?, ?, ?)",
                (new_id("CMT"), actor.organization_id, task_id, actor.full_name, actor.role_name, payload.comment.strip(), utc_now()),
            )
        if payload.new_status in ("Completed", "Rejected"):
            conn.execute(
                "INSERT INTO approvals VALUES (?, ?, 'task', ?, ?, ?, ?, ?, ?, ?)",
                (new_id("APR"), actor.organization_id, task_id, actor.user_id, actor.full_name, actor.role_name, payload.new_status, payload.comment.strip() or "Workflow decision confirmed", utc_now()),
            )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "TASK_TRANSITION", "task", task_id, f"Moved task {task_id} from '{t['status']}' -> '{payload.new_status}'.")
        return {"updated": True, "status": payload.new_status}


@router.delete("/workflow/tasks/{task_id}")
def delete_workflow_task(task_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "requirement:review")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, title FROM tasks WHERE id = ? AND organization_id = ?", (task_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Task not found")
        conn.execute("DELETE FROM comments WHERE entity_type = 'task' AND entity_id = ? AND organization_id = ?", (task_id, actor.organization_id))
        conn.execute("DELETE FROM tasks WHERE id = ? AND organization_id = ?", (task_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "TASK_DELETED", "task", task_id, f"Deleted workflow task '{row['title']}'.")
        return {"deleted": True, "id": task_id}


# ---------------------------------------------------------------------------
# Module 12: Enterprise Reports & Analytics
# ---------------------------------------------------------------------------
@router.get("/reports/types")
def list_report_types(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
    visible_reports = [rt for rt in REPORT_DEFINITIONS if actor.is_admin or rt["id"] != "audit-history"]
    return {"report_types": visible_reports, "products": products}


@router.get("/reports/preview")
def preview_report(request: Request, report_type: str = Query("dossier-evidence"), product_id: str = Query(""), actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if report_type == "audit-history" and not actor.is_admin:
        raise HTTPException(status_code=403, detail="Audit History is restricted to Administrators.")
    base_url = str(request.base_url).rstrip("/")
    with db_session() as conn:
        return fetch_report_dataset(conn, actor.organization_id, report_type, product_id=product_id or None, base_url=base_url)


@router.get("/reports/export")
def download_report(request: Request, report_type: str = Query("dossier-evidence"), format: str = Query("pdf"), product_id: str = Query(""), actor: ActorContext = Depends(get_actor)):
    assert_perm(actor, "report:export")
    if report_type == "audit-history" and not actor.is_admin:
        raise HTTPException(status_code=403, detail="Audit History is restricted to Administrators.")
    base_url = str(request.base_url).rstrip("/")
    with db_session() as conn:
        dataset = fetch_report_dataset(conn, actor.organization_id, report_type, product_id=product_id or None, base_url=base_url)
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REPORT_EXPORTED", "report", report_type, f"Exported {dataset['title']} ({format.upper()}, {dataset['row_count']} rows).")

    slug = re.sub(r"[^a-zA-Z0-9\-]+", "-", dataset["title"]).strip("-")
    if format.lower() == "xlsx":
        raw = export_report_excel(dataset)
        return StreamingResponse(BytesIO(raw), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f'attachment; filename="RA-Pi-{slug}.xlsx"'})
    raw = export_report_pdf(dataset)
    return StreamingResponse(BytesIO(raw), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="RA-Pi-{slug}.pdf"'})
