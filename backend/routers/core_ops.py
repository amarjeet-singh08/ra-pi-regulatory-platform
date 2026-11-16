"""Routers for Modules 01 (Workspace), 02 (Products), 03 (Regulatory Hub), 04 (Documents), 05 (CTD)."""

from io import BytesIO
import json
import mimetypes
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from backend.config import ROOT_DIR, settings
from backend.db.database import (
    db_session,
    hash_password,
    issue_auth_token,
    new_id,
    record_audit_event,
    row_to_dict,
    rows_to_dicts,
    sign_file_access,
    utc_now,
    verify_file_access,
    verify_password,
)
from backend.deps import ActorContext, assert_perm, get_actor, resolve_optional_actor
from backend.services.document_processor import process_uploaded_enterprise_document, sanitize_filename
from backend.services.openrouter_service import compare_regulatory_versions_ai, summarize_regulatory_text
from backend.services.report_service import export_ctd_index_excel
from src.source_registry import check_source_availability

router = APIRouter()


# ---------------------------------------------------------------------------
# Authentication, Session Bootstrap & Admin User Management
# ---------------------------------------------------------------------------
class LoginPayload(BaseModel):
    username: str
    password: str
    organization_id: str = "ORG-001"


class UserCreatePayload(BaseModel):
    username: str
    full_name: str
    password: str
    role_id: str
    title: str = ""
    department: str = ""
    email: str = ""
    organization_id: Optional[str] = None


class UserUpdatePayload(BaseModel):
    role_id: Optional[str] = None
    full_name: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = None
    is_active: Optional[bool] = None


class ResetWorkspacePayload(BaseModel):
    confirm: str


class OrganizationUpdatePayload(BaseModel):
    country: Optional[str] = None
    environment_label: Optional[str] = None
    code: Optional[str] = None


class OrganizationCreatePayload(BaseModel):
    name: str
    code: str = ""
    country: str = "India"
    environment_label: str = "Regulatory Production"
    admin_username: str = ""
    admin_full_name: str = ""
    admin_password: str = ""


@router.post("/auth/login")
def login_user(payload: LoginPayload) -> Dict[str, Any]:
    uname = (payload.username or "").strip()
    pw = payload.password or ""
    req_org = (payload.organization_id or "ORG-001").strip() or "ORG-001"
    if not uname or not pw:
        raise HTTPException(status_code=400, detail="Username and password are required.")

    with db_session() as conn:
        user = conn.execute(
            """
            SELECT u.*, r.name AS role_name, r.description AS role_description
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE LOWER(TRIM(u.username)) = LOWER(?)
              AND u.organization_id = ?
            LIMIT 1
            """,
            (uname, req_org),
        ).fetchone()

        effective_org = req_org
        if not user and req_org != "ORG-001":
            # Allow Developer Organization Root Administrator to sign into any existing organization cleanly
            if conn.execute("SELECT id FROM organizations WHERE id = ?", (req_org,)).fetchone():
                user = conn.execute(
                    """
                    SELECT u.*, r.name AS role_name, r.description AS role_description
                    FROM users u
                    JOIN roles r ON r.id = u.role_id
                    WHERE LOWER(TRIM(u.username)) = LOWER(?)
                      AND u.organization_id = 'ORG-001'
                      AND u.role_id = 'ROLE-ADMIN'
                    LIMIT 1
                    """,
                    (uname,),
                ).fetchone()

        if not user or not verify_password(pw, user["password_hash"] or ""):
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        if not int(user["is_active"] or 0):
            raise HTTPException(status_code=403, detail="This user account has been deactivated by Administrator.")

        from backend.db.database import get_user_permissions

        perms = get_user_permissions(conn, user["role_id"])
        token = issue_auth_token(user["id"], effective_org, user["role_id"])
        record_audit_event(
            conn,
            effective_org,
            user["id"],
            user["full_name"],
            user["role_name"],
            "USER_SIGN_IN",
            "user",
            user["id"],
            f"Signed in as {user['username']} ({user['role_name']}).",
        )
        return {
            "token": token,
            "actor": {
                "organization_id": effective_org,
                "home_organization_id": user["organization_id"],
                "user_id": user["id"],
                "username": user["username"],
                "full_name": user["full_name"],
                "role_id": user["role_id"],
                "role_name": user["role_name"],
                "is_admin": user["role_id"] == "ROLE-ADMIN" or "*" in perms,
                "is_root_admin": user["organization_id"] == "ORG-001" and user["role_id"] == "ROLE-ADMIN",
                "permissions": perms,
            },
        }


@router.get("/auth/me")
def get_current_actor(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    return {
        "actor": {
            "organization_id": actor.organization_id,
            "home_organization_id": actor.home_organization_id,
            "user_id": actor.user_id,
            "username": actor.username,
            "full_name": actor.full_name,
            "role_id": actor.role_id,
            "role_name": actor.role_name,
            "is_admin": actor.is_admin,
            "is_root_admin": actor.is_root_admin,
            "permissions": actor.permissions,
        }
    }


@router.get("/admin/users")
def admin_list_users(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only System Administrator can view user accounts.")
    with db_session() as conn:
        users = rows_to_dicts(
            conn.execute(
                """
                SELECT u.id, u.organization_id, u.role_id, u.username, u.full_name,
                       u.email, u.title, u.department, u.is_active, u.created_at,
                       r.name AS role_name, r.description AS role_description
                FROM users u
                JOIN roles r ON r.id = u.role_id
                WHERE u.organization_id = ?
                ORDER BY CASE WHEN u.role_id = 'ROLE-ADMIN' THEN 0 ELSE 1 END, u.created_at, u.full_name
                """,
                (actor.organization_id,),
            ).fetchall()
        )
        roles = rows_to_dicts(conn.execute("SELECT id, name, description FROM roles ORDER BY id").fetchall())
        return {"users": users, "roles": roles}


@router.post("/admin/users")
def admin_create_user(payload: UserCreatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only System Administrator can create user accounts.")
    uname = (payload.username or "").strip()
    fname = (payload.full_name or "").strip()
    pw = payload.password or ""
    if not uname or not fname:
        raise HTTPException(status_code=400, detail="Username and Full Name are required.")
    if len(pw) < 4:
        raise HTTPException(status_code=400, detail="Password must be at least 4 characters.")

    org_id = (payload.organization_id or actor.organization_id).strip()
    with db_session() as conn:
        role_row = conn.execute("SELECT id, name FROM roles WHERE id = ?", (payload.role_id,)).fetchone()
        if not role_row:
            raise HTTPException(status_code=400, detail="Selected role does not exist.")
        dup = conn.execute(
            "SELECT id FROM users WHERE LOWER(TRIM(username)) = LOWER(?) AND organization_id = ?",
            (uname, org_id),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail=f"Username '{uname}' already exists.")

        uid = new_id("USR")
        now = utc_now()
        conn.execute(
            """
            INSERT INTO users (
                id, organization_id, role_id, username, password_hash,
                full_name, email, title, department, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                uid, org_id, payload.role_id, uname, hash_password(pw),
                fname, (payload.email or "").strip(), (payload.title or role_row["name"]).strip(),
                (payload.department or "Regulatory Affairs").strip(), now,
            ),
        )
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "USER_CREATED",
            "user",
            uid,
            f"Administrator created account '{uname}' ({fname}) with role '{role_row['name']}'.",
        )
        return {"id": uid, "username": uname, "full_name": fname, "role_name": role_row["name"]}


@router.patch("/admin/users/{user_id}")
def admin_update_user(user_id: str, payload: UserUpdatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only System Administrator can modify user accounts.")
    with db_session() as conn:
        u = row_to_dict(
            conn.execute("SELECT * FROM users WHERE id = ? AND organization_id = ?", (user_id, actor.organization_id)).fetchone()
        )
        if not u:
            raise HTTPException(status_code=404, detail="User account not found.")

        next_role = payload.role_id or u["role_id"]
        if not conn.execute("SELECT id FROM roles WHERE id = ?", (next_role,)).fetchone():
            raise HTTPException(status_code=400, detail="Invalid role specified.")

        next_active = int(payload.is_active) if payload.is_active is not None else int(u["is_active"])
        if u["role_id"] == "ROLE-ADMIN" and (next_role != "ROLE-ADMIN" or next_active == 0):
            other_admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE organization_id = ? AND role_id = 'ROLE-ADMIN' AND is_active = 1 AND id != ?",
                (actor.organization_id, user_id),
            ).fetchone()[0]
            if other_admins == 0:
                raise HTTPException(status_code=400, detail="Cannot remove or deactivate the last active Administrator account.")

        pw_hash = hash_password(payload.password) if (payload.password and len(payload.password) >= 4) else u["password_hash"]
        if payload.password is not None and 0 < len(payload.password) < 4:
            raise HTTPException(status_code=400, detail="Password must be at least 4 characters.")

        conn.execute(
            """
            UPDATE users
            SET role_id = ?, full_name = ?, title = ?, department = ?, email = ?, is_active = ?, password_hash = ?
            WHERE id = ? AND organization_id = ?
            """,
            (
                next_role,
                (payload.full_name or u["full_name"]).strip(),
                (payload.title if payload.title is not None else u["title"]).strip(),
                (payload.department if payload.department is not None else u["department"]).strip(),
                (payload.email if payload.email is not None else u["email"]).strip(),
                next_active,
                pw_hash,
                user_id,
                actor.organization_id,
            ),
        )
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "USER_UPDATED",
            "user",
            user_id,
            f"Updated user account '{u['username']}' (role={next_role}, active={bool(next_active)}).",
        )
        return {"updated": True, "id": user_id}


@router.delete("/admin/users/{user_id}")
def delete_user_account(user_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only Administrator can delete user accounts.")
    if user_id == actor.user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own signed-in Administrator account.")
    with db_session() as conn:
        u = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ? AND organization_id = ?", (user_id, actor.organization_id)).fetchone())
        if not u:
            raise HTTPException(status_code=404, detail="User not found")
        if u["role_id"] == "ROLE-ADMIN" and actor.organization_id == "ORG-001":
            other_admins = conn.execute("SELECT COUNT(*) FROM users WHERE organization_id = ? AND role_id = 'ROLE-ADMIN' AND id != ? AND is_active = 1", (actor.organization_id, user_id)).fetchone()[0]
            if other_admins == 0:
                raise HTTPException(status_code=400, detail="At least one active Administrator account is required.")
        conn.execute("UPDATE tasks SET assigned_to_user_id = ? WHERE assigned_to_user_id = ? AND organization_id = ?", (actor.user_id, user_id, actor.organization_id))
        conn.execute("UPDATE reviews SET reviewer_user_id = NULL WHERE reviewer_user_id = ? AND organization_id = ?", (user_id, actor.organization_id))
        conn.execute("UPDATE approvals SET approver_user_id = NULL WHERE approver_user_id = ? AND organization_id = ?", (user_id, actor.organization_id))
        conn.execute("UPDATE copilot_conversations SET user_id = ? WHERE user_id = ? AND organization_id = ?", (actor.user_id, user_id, actor.organization_id))
        conn.execute("DELETE FROM users WHERE id = ? AND organization_id = ?", (user_id, actor.organization_id))
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "USER_DELETED",
            "user",
            user_id,
            f"Deleted user account '{u['username']}'.",
        )
        return {"deleted": True, "id": user_id}


@router.get("/admin/organization")
def get_organization_profile(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        org = row_to_dict(conn.execute("SELECT id, name, code, country, environment_label, created_at FROM organizations WHERE id = ?", (actor.organization_id,)).fetchone())
        return {"organization": org, "developer_organization": "AS WORKSTATION"}


@router.patch("/admin/organization")
def update_organization_profile(payload: OrganizationUpdatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only Administrator can update AS WORKSTATION organization profile.")
    with db_session() as conn:
        org = row_to_dict(conn.execute("SELECT * FROM organizations WHERE id = ?", (actor.organization_id,)).fetchone())
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        next_country = (payload.country if payload.country is not None else org["country"]).strip() or org["country"]
        next_env = (payload.environment_label if payload.environment_label is not None else org["environment_label"]).strip() or org["environment_label"]
        next_code = (payload.code if payload.code is not None else org["code"]).strip() or org["code"]
        conn.execute(
            "UPDATE organizations SET country = ?, environment_label = ?, code = ? WHERE id = ?",
            (next_country, next_env, next_code, actor.organization_id),
        )
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "ORGANIZATION_UPDATED",
            "organization",
            actor.organization_id,
            f"Updated AS WORKSTATION organization settings (region={next_country}, env={next_env}).",
        )
        updated = row_to_dict(conn.execute("SELECT id, name, code, country, environment_label, created_at FROM organizations WHERE id = ?", (actor.organization_id,)).fetchone())
        return {"updated": True, "organization": updated, "developer_organization": "AS WORKSTATION"}


@router.get("/admin/organizations")
def list_organizations(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = """
            SELECT o.id, o.name, o.code, o.country, o.environment_label, o.created_at,
                   (SELECT COUNT(*) FROM users u WHERE u.organization_id = o.id AND u.is_active = 1) AS user_count,
                   (SELECT COUNT(*) FROM products p WHERE p.organization_id = o.id) AS product_count
            FROM organizations o
        """
        if actor.is_root_admin:
            orgs = rows_to_dicts(conn.execute(sql + " ORDER BY CASE WHEN o.id = 'ORG-001' THEN 0 ELSE 1 END, o.created_at ASC").fetchall())
        else:
            orgs = rows_to_dicts(conn.execute(sql + " WHERE o.id = ?", (actor.organization_id,)).fetchall())
        return {"organizations": orgs, "developer_organization": "AS WORKSTATION"}


@router.post("/admin/organizations")
def create_organization(payload: OrganizationCreatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_root_admin:
        raise HTTPException(status_code=403, detail="Only AS WORKSTATION Developer Administrator can create additional organizations.")
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Organization Name is required.")
    raw_code = (payload.code or "".join(ch for ch in name.upper() if ch.isalnum())[:8]).strip().upper()
    if not raw_code:
        raw_code = new_id("ORG")[-6:]
    admin_uname = (payload.admin_username or "").strip()
    admin_pw = payload.admin_password or ""
    if admin_uname and len(admin_pw) < 4:
        raise HTTPException(status_code=400, detail="Organization admin password must be at least 4 characters.")

    with db_session() as conn:
        dup = conn.execute(
            "SELECT id FROM organizations WHERE LOWER(TRIM(name)) = LOWER(?) OR LOWER(TRIM(code)) = LOWER(?)",
            (name, raw_code),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail=f"Organization name '{name}' or code '{raw_code}' already exists.")
        oid = new_id("ORG")
        now = utc_now()
        conn.execute(
            "INSERT INTO organizations (id, name, code, country, environment_label, is_demo, created_at) VALUES (?, ?, ?, ?, ?, 0, ?)",
            (oid, name, raw_code, (payload.country or "India").strip(), (payload.environment_label or "Regulatory Production").strip(), now),
        )
        created_user_id = None
        if admin_uname:
            created_user_id = new_id("USR")
            conn.execute(
                """
                INSERT INTO users (
                    id, organization_id, role_id, username, password_hash,
                    full_name, email, title, department, is_active, created_at
                ) VALUES (?, ?, 'ROLE-ADMIN', ?, ?, ?, '', 'Organization Administrator', 'Administration', 1, ?)
                """,
                (
                    created_user_id,
                    oid,
                    admin_uname,
                    hash_password(admin_pw),
                    (payload.admin_full_name or admin_uname).strip(),
                    now,
                ),
            )
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "ORGANIZATION_CREATED",
            "organization",
            oid,
            f"Created organization '{name}' ({raw_code}).",
        )
        created = row_to_dict(conn.execute("SELECT id, name, code, country, environment_label, created_at FROM organizations WHERE id = ?", (oid,)).fetchone())
        return {"id": oid, "organization": created, "admin_user_id": created_user_id}


@router.delete("/admin/organizations/{org_id}")
def delete_organization(org_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_root_admin:
        raise HTTPException(status_code=403, detail="Only AS WORKSTATION Developer Administrator can delete organizations.")
    if org_id == "ORG-001":
        raise HTTPException(status_code=400, detail="Developer organization 'AS WORKSTATION' cannot be deleted.")
    with db_session() as conn:
        org = row_to_dict(conn.execute("SELECT id, name FROM organizations WHERE id = ?", (org_id,)).fetchone())
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        file_paths = rows_to_dicts(conn.execute("SELECT storage_path FROM document_versions WHERE organization_id = ?", (org_id,)).fetchall())
        conn.execute("DELETE FROM copilot_messages WHERE conversation_id IN (SELECT id FROM copilot_conversations WHERE organization_id = ?)", (org_id,))
        conn.execute("DELETE FROM copilot_conversations WHERE organization_id = ?", (org_id,))
        conn.execute("DELETE FROM tasks WHERE organization_id = ?", (org_id,))
        conn.execute("DELETE FROM reviews WHERE organization_id = ?", (org_id,))
        conn.execute("DELETE FROM approvals WHERE organization_id = ?", (org_id,))
        conn.execute("DELETE FROM users WHERE organization_id = ?", (org_id,))
        conn.execute("DELETE FROM organizations WHERE id = ?", (org_id,))
        record_audit_event(
            conn,
            actor.home_organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "ORGANIZATION_DELETED",
            "organization",
            org_id,
            f"Deleted organization '{org['name']}' ({org_id}).",
        )
    base_dir = settings.upload_dir.resolve()
    for fp in file_paths:
        sp = (fp.get("storage_path") or "").strip()
        if sp:
            try:
                p = Path(sp).resolve()
                if p.is_relative_to(base_dir) and p.is_file():
                    p.unlink()
            except Exception:
                pass
    return {"deleted": True, "id": org_id}


@router.post("/admin/reset-workspace")
def admin_reset_workspace(payload: ResetWorkspacePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    if not actor.is_admin:
        raise HTTPException(status_code=403, detail="Only System Administrator can clear workspace data.")
    if (payload.confirm or "").strip().upper() != "RESET":
        raise HTTPException(status_code=400, detail="Type RESET to confirm clearing workspace records.")
    with db_session() as conn:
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
        ):
            conn.execute(f"DELETE FROM {tbl} WHERE organization_id = ?", (actor.organization_id,))
        record_audit_event(
            conn,
            actor.organization_id,
            actor.user_id,
            actor.full_name,
            actor.role_name,
            "WORKSPACE_CLEARED",
            "organization",
            actor.organization_id,
            "Administrator cleared all user workspace records cleanly.",
        )
    return {"cleared": True}


@router.get("/shell/bootstrap")
def shell_bootstrap(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
    x_org_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    actor = resolve_optional_actor(authorization=authorization, token_param=token, x_org_id=x_org_id)
    with db_session() as conn:
        all_orgs = rows_to_dicts(
            conn.execute(
                "SELECT id, name, code, country, environment_label FROM organizations ORDER BY CASE WHEN id = 'ORG-001' THEN 0 ELSE 1 END, created_at ASC, name ASC"
            ).fetchall()
        )
        login_users = rows_to_dicts(
            conn.execute(
                """
                SELECT id, organization_id, username, full_name
                FROM users
                WHERE is_active = 1
                ORDER BY CASE WHEN role_id = 'ROLE-ADMIN' THEN 0 ELSE 1 END, full_name ASC
                """
            ).fetchall()
        )
        if not actor:
            return {
                "authenticated": False,
                "actor": None,
                "developer_organization": "AS WORKSTATION",
                "organizations": all_orgs,
                "login_users": login_users,
                "users": [],
                "notifications": {"open_tasks": 0, "deadlines": [], "alerts": []},
                "runtime": settings.get_safe_status(),
            }

        visible_orgs = (
            all_orgs
            if actor.is_root_admin
            else [o for o in all_orgs if o["id"] == actor.organization_id]
        )

        open_tasks = conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE organization_id = ? AND status != 'Completed'",
            (actor.organization_id,),
        ).fetchone()[0]
        deadlines = rows_to_dicts(
            conn.execute(
                "SELECT * FROM regulatory_deadlines WHERE organization_id = ? ORDER BY due_date ASC LIMIT 6",
                (actor.organization_id,),
            ).fetchall()
        )
        alerts = rows_to_dicts(
            conn.execute(
                """
                SELECT id, (attribute_category || ': ' || doc_a_title || ' vs ' || doc_b_title) AS title,
                       severity, attribute_category AS source, investigation_status AS status, product_id
                FROM consistency_findings WHERE organization_id = ? AND investigation_status != 'Resolved — Verified Compatible'
                LIMIT 5
                """,
                (actor.organization_id,),
            ).fetchall()
        )
        return {
            "authenticated": True,
            "actor": {
                "organization_id": actor.organization_id,
                "home_organization_id": actor.home_organization_id,
                "user_id": actor.user_id,
                "username": actor.username,
                "full_name": actor.full_name,
                "role_id": actor.role_id,
                "role_name": actor.role_name,
                "is_admin": actor.is_admin,
                "is_root_admin": actor.is_root_admin,
                "permissions": actor.permissions,
            },
            "developer_organization": "AS WORKSTATION",
            "organizations": visible_orgs,
            "login_users": login_users,
            "users": [],
            "notifications": {
                "open_tasks": open_tasks,
                "deadlines": deadlines,
                "alerts": alerts,
            },
            "runtime": settings.get_safe_status(),
        }


@router.get("/search")
def global_search(q: str = Query(..., min_length=1), actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    like = f"%{q.strip()}%"
    with db_session() as conn:
        products = rows_to_dicts(
            conn.execute(
                "SELECT id, product_code, product_name, dosage_form, registration_status FROM products WHERE organization_id = ? AND (product_name LIKE ? OR generic_name LIKE ? OR product_code LIKE ?) LIMIT 6",
                (actor.organization_id, like, like, like),
            ).fetchall()
        )
        documents = rows_to_dicts(
            conn.execute(
                "SELECT id, title, filename, ctd_module, status, product_id FROM documents WHERE organization_id = ? AND (title LIKE ? OR filename LIKE ? OR ctd_module LIKE ?) LIMIT 6",
                (actor.organization_id, like, like, like),
            ).fetchall()
        )
        publications = rows_to_dicts(
            conn.execute(
                "SELECT id, title, document_number, jurisdiction, status FROM regulatory_publications WHERE organization_id = ? AND (title LIKE ? OR document_number LIKE ?) LIMIT 6",
                (actor.organization_id, like, like),
            ).fetchall()
        )
        requirements = rows_to_dicts(
            conn.execute(
                "SELECT id, requirement_text, discipline, suggested_ctd_module, review_status FROM requirements WHERE organization_id = ? AND (requirement_text LIKE ? OR id LIKE ? OR original_section LIKE ?) LIMIT 6",
                (actor.organization_id, like, like, like),
            ).fetchall()
        )
        changes = rows_to_dicts(
            conn.execute(
                "SELECT id, title, change_category, status FROM change_events WHERE organization_id = ? AND (title LIKE ? OR change_category LIKE ?) LIMIT 5",
                (actor.organization_id, like, like),
            ).fetchall()
        )
        deficiencies = rows_to_dicts(
            conn.execute(
                "SELECT id, authority_name, letter_reference, question_text, status FROM deficiency_queries WHERE organization_id = ? AND (question_text LIKE ? OR letter_reference LIKE ?) LIMIT 5",
                (actor.organization_id, like, like),
            ).fetchall()
        )
        return {
            "query": q,
            "results": {
                "products": products,
                "documents": documents,
                "publications": publications,
                "requirements": requirements,
                "changes": changes,
                "deficiencies": deficiencies,
            },
        }


# ---------------------------------------------------------------------------
# Module 01: Workspace
# ---------------------------------------------------------------------------
@router.get("/workspace")
def get_workspace(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    org = actor.organization_id
    with db_session() as conn:
        active_products = conn.execute("SELECT COUNT(*) FROM products WHERE organization_id = ?", (org,)).fetchone()[0]
        open_dossiers = conn.execute("SELECT COUNT(*) FROM ctd_dossiers WHERE organization_id = ? AND status != 'Approved Baseline'", (org,)).fetchone()[0]
        pending_reviews = conn.execute("SELECT COUNT(*) FROM requirements WHERE organization_id = ? AND review_status IN ('Pending Review', 'Uncertain')", (org,)).fetchone()[0]
        reg_changes_awaiting = conn.execute("SELECT COUNT(*) FROM regulatory_change_comparisons WHERE organization_id = ? AND review_status LIKE '%Awaiting%'", (org,)).fetchone()[0]
        docs_verification = conn.execute("SELECT COUNT(*) FROM documents WHERE organization_id = ? AND status IN ('Pending Review', 'Needs Discrepancy Check', 'OCR Required', 'Awaiting Review')", (org,)).fetchone()[0]
        open_changes = conn.execute("SELECT COUNT(*) FROM change_events WHERE organization_id = ? AND status != 'Closed'", (org,)).fetchone()[0]
        open_deficiencies = conn.execute("SELECT COUNT(*) FROM deficiency_queries WHERE organization_id = ? AND status != 'Closed'", (org,)).fetchone()[0]
        deadlines = rows_to_dicts(conn.execute("SELECT * FROM regulatory_deadlines WHERE organization_id = ? ORDER BY due_date ASC", (org,)).fetchall())

        portfolio = rows_to_dicts(conn.execute("SELECT id, product_code, product_name, dosage_form, strength, regulatory_markets_json, registration_status, product_owner, updated_at FROM products WHERE organization_id = ? ORDER BY id", (org,)).fetchall())
        active_dossiers = rows_to_dicts(conn.execute("SELECT d.*, p.product_name FROM ctd_dossiers d JOIN products p ON p.id = d.product_id WHERE d.organization_id = ? ORDER BY d.id", (org,)).fetchall())
        pending_tasks = rows_to_dicts(conn.execute("SELECT * FROM tasks WHERE organization_id = ? AND status != 'Completed' ORDER BY due_date ASC LIMIT 8", (org,)).fetchall())
        alerts = rows_to_dicts(conn.execute("SELECT id, product_id, attribute_category, severity, doc_a_title, doc_b_title, investigation_status, ai_explanation FROM consistency_findings WHERE organization_id = ? AND investigation_status != 'Resolved — Verified Compatible' ORDER BY id LIMIT 6", (org,)).fetchall())
        recent_docs = rows_to_dicts(conn.execute("SELECT id, title, filename, file_format, ctd_module, current_version, status, upload_date FROM documents WHERE organization_id = ? ORDER BY upload_date DESC LIMIT 6", (org,)).fetchall())
        change_events = rows_to_dicts(conn.execute("SELECT c.*, p.product_name FROM change_events c JOIN products p ON p.id = c.product_id WHERE c.organization_id = ? ORDER BY c.created_at DESC LIMIT 6", (org,)).fetchall())
        activities = rows_to_dicts(conn.execute("SELECT * FROM audit_events WHERE organization_id = ? ORDER BY created_at DESC LIMIT 10", (org,)).fetchall()) if actor.is_admin else []
        dossier_readiness = rows_to_dicts(
            conn.execute(
                """
                SELECT d.id, d.dossier_code, p.product_name, d.status,
                       COUNT(s.id) AS total_sections,
                       SUM(CASE WHEN s.completeness_status = 'Available' THEN 1 ELSE 0 END) AS available_sections,
                       SUM(CASE WHEN s.completeness_status = 'Missing' THEN 1 ELSE 0 END) AS missing_sections
                FROM ctd_dossiers d
                JOIN products p ON p.id = d.product_id
                LEFT JOIN ctd_sections s ON s.dossier_id = d.id
                WHERE d.organization_id = ?
                GROUP BY d.id
                ORDER BY d.id
                """,
                (org,),
            ).fetchall()
        )

        return {
            "kpis": {
                "active_products": active_products,
                "open_dossier_assessments": open_dossiers,
                "pending_requirement_reviews": pending_reviews,
                "regulatory_changes_awaiting": reg_changes_awaiting,
                "documents_requiring_verification": docs_verification,
                "open_change_events": open_changes,
                "open_deficiencies": open_deficiencies,
                "upcoming_deadlines": len(deadlines),
            },
            "product_portfolio": portfolio,
            "active_dossier_reviews": active_dossiers,
            "pending_reviewer_actions": pending_tasks,
            "regulatory_alerts": alerts,
            "upcoming_deadlines": deadlines,
            "recent_documents": recent_docs,
            "change_assessments": change_events,
            "recent_activities": activities,
            "dossier_readiness": dossier_readiness,
        }


# ---------------------------------------------------------------------------
# Module 02: Product & Registration Management
# ---------------------------------------------------------------------------
class ProductPayload(BaseModel):
    product_id: Optional[str] = None
    product_code: str
    product_name: str
    generic_name: str
    brand_name: Optional[str] = ""
    dosage_form: str
    strength: str
    route_of_admin: str = "Oral"
    api_name: str
    api_manufacturer: str
    manufacturing_site_id: Optional[str] = None
    product_category: str = "Solid Oral"
    therapeutic_area: Optional[str] = ""
    regulatory_markets: List[str] = ["India — CDSCO"]
    registration_status: str = "Dossier Assembly"
    product_owner: Optional[str] = None
    shelf_life: Optional[str] = "24 months"
    storage_condition: Optional[str] = "Store below 25°C"
    packaging_description: Optional[str] = "Blister pack"


class RegistrationPayload(BaseModel):
    jurisdiction_id: str = "JUR-IN"
    authority_name: str
    application_type: str
    dossier_ref: str
    registration_number: Optional[str] = "Pending"
    status: str = "Dossier Assembly In Progress"
    submitted_date: Optional[str] = ""
    next_renewal_date: Optional[str] = ""


@router.get("/products")
def list_products(q: str = "", status: str = "", actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = """
            SELECT p.*, ms.name AS manufacturing_site_name, ms.country AS site_country
            FROM products p
            LEFT JOIN manufacturing_sites ms ON ms.id = p.manufacturing_site_id
            WHERE p.organization_id = ?
        """
        params: List[Any] = [actor.organization_id]
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (p.product_name LIKE ? OR p.generic_name LIKE ? OR p.product_code LIKE ? OR p.api_name LIKE ?)"
            params.extend([like, like, like, like])
        if status.strip():
            sql += " AND p.registration_status = ?"
            params.append(status.strip())
        sql += " ORDER BY p.id"
        products = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        sites = rows_to_dicts(conn.execute("SELECT * FROM manufacturing_sites WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        jurisdictions = rows_to_dicts(conn.execute("SELECT id, name, region_code FROM jurisdictions").fetchall())
        return {"products": products, "manufacturing_sites": sites, "jurisdictions": jurisdictions}


class SitePayload(BaseModel):
    site_code: str
    name: str
    country: str = "India"
    city: str = ""
    gmp_status: str = "WHO-GMP Compliant"
    dosage_lines: str = "Solid Oral"


@router.post("/products/sites")
def create_manufacturing_site(payload: SitePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    sid = new_id("SITE")
    with db_session() as conn:
        conn.execute(
            "INSERT INTO manufacturing_sites VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', 0)",
            (sid, actor.organization_id, payload.site_code.strip(), payload.name.strip(), payload.country.strip(), payload.city.strip(), payload.gmp_status.strip(), payload.dosage_lines.strip()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "SITE_CREATED", "manufacturing_site", sid, f"Created manufacturing facility '{payload.name}' ({payload.site_code}).")
        return {"id": sid}


@router.post("/products")
def create_product(payload: ProductPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    now = utc_now()
    pid = (payload.product_id or payload.product_code or "").strip()
    if not pid:
        raise HTTPException(status_code=400, detail="Product ID is required and must be entered by the user.")
    site_id = (payload.manufacturing_site_id or "").strip() or None
    with db_session() as conn:
        if site_id and not conn.execute("SELECT id FROM manufacturing_sites WHERE id = ? AND organization_id = ?", (site_id, actor.organization_id)).fetchone():
            site_id = None
        dup = conn.execute(
            "SELECT id FROM products WHERE id = ? OR (organization_id = ? AND product_code = ?)",
            (pid, actor.organization_id, payload.product_code.strip() or pid),
        ).fetchone()
        if dup:
            raise HTTPException(status_code=409, detail=f"Product ID '{pid}' already exists. Enter a unique Product ID.")
        conn.execute(
            """
            INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid, actor.organization_id, (payload.product_code or pid).strip(), payload.product_name.strip(), payload.generic_name.strip(),
                payload.brand_name or "", payload.dosage_form, payload.strength, payload.route_of_admin,
                payload.api_name, payload.api_manufacturer, site_id,
                payload.product_category, payload.therapeutic_area or "",
                json.dumps(payload.regulatory_markets), payload.registration_status,
                payload.product_owner or actor.full_name, payload.shelf_life or "",
                payload.storage_condition or "", payload.packaging_description or "", 0, now,
            ),
        )
        # Auto-initialize CTD Dossier & baseline sections for immediate traceability
        did = new_id("CTD")
        jur_row = conn.execute("SELECT id, module1_profile_json FROM jurisdictions WHERE id = 'JUR-IN'").fetchone()
        conn.execute(
            "INSERT INTO ctd_dossiers VALUES (?, ?, ?, ?, ?, ?, '0000', 'Initial Submission', 'Assembly In Progress', 0, ?)",
            (did, actor.organization_id, pid, f"ECTD-{pid}", f"{payload.product_name.strip()} — CTD Dossier", "JUR-IN", now),
        )
        if jur_row:
            order = 1
            for item in json.loads(jur_row["module1_profile_json"]):
                conn.execute(
                    "INSERT INTO ctd_sections VALUES (?, ?, ?, 1, ?, ?, 1, 'Needs Review', '', ?)",
                    (new_id("SEC"), actor.organization_id, did, item["code"], item["title"], order),
                )
                order += 1
            for m, sc, st in [(2, "2.3", "2.3 Quality Overall Summary (QOS)"), (3, "3.2.P.5.1", "3.2.P.5.1 Control of Drug Product — Specifications"), (3, "3.2.P.8", "3.2.P.8 Stability Summary"), (4, "4.2.3", "4.2.3 Toxicology Literature"), (5, "5.3.1", "5.3.1 Bioequivalence Reports")]:
                conn.execute(
                    "INSERT INTO ctd_sections VALUES (?, ?, ?, ?, ?, ?, 0, 'Needs Review', '', ?)",
                    (new_id("SEC"), actor.organization_id, did, m, sc, st, order),
                )
                order += 1

        record_audit_event(
            conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name,
            "PRODUCT_CREATED", "product", pid, f"Created demonstration product record '{payload.product_name}' ({payload.product_code}).",
            {"dossier_id": did},
        )
        return {"id": pid, "dossier_id": did}


@router.patch("/products/{product_id}")
def update_product(product_id: str, payload: ProductPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    now = utc_now()
    with db_session() as conn:
        exists = conn.execute("SELECT id FROM products WHERE id = ? AND organization_id = ?", (product_id, actor.organization_id)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Product not found in current organization")
        conn.execute(
            """
            UPDATE products SET
                product_code = ?, product_name = ?, generic_name = ?, brand_name = ?, dosage_form = ?,
                strength = ?, route_of_admin = ?, api_name = ?, api_manufacturer = ?, manufacturing_site_id = ?,
                product_category = ?, therapeutic_area = ?, regulatory_markets_json = ?, registration_status = ?,
                product_owner = ?, shelf_life = ?, storage_condition = ?, packaging_description = ?, updated_at = ?
            WHERE id = ? AND organization_id = ?
            """,
            (
                payload.product_code, payload.product_name, payload.generic_name, payload.brand_name or "",
                payload.dosage_form, payload.strength, payload.route_of_admin, payload.api_name,
                payload.api_manufacturer, payload.manufacturing_site_id, payload.product_category,
                payload.therapeutic_area or "", json.dumps(payload.regulatory_markets),
                payload.registration_status, payload.product_owner or actor.full_name,
                payload.shelf_life or "", payload.storage_condition or "", payload.packaging_description or "",
                now, product_id, actor.organization_id,
            ),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "PRODUCT_UPDATED", "product", product_id, f"Updated product '{payload.product_name}'.")
        return {"updated": True, "id": product_id}


@router.get("/products/{product_id}")
def get_product_detail(product_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    org = actor.organization_id
    with db_session() as conn:
        prod = row_to_dict(conn.execute("SELECT p.*, ms.name AS manufacturing_site_name FROM products p LEFT JOIN manufacturing_sites ms ON ms.id = p.manufacturing_site_id WHERE p.id = ? AND p.organization_id = ?", (product_id, org)).fetchone())
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found in active organization")
        compositions = rows_to_dicts(conn.execute("SELECT * FROM product_compositions WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        mfg_links = rows_to_dicts(conn.execute("SELECT ml.*, ms.name AS site_name, ms.site_code, ms.country, ms.city, ms.gmp_status FROM product_manufacturing_links ml JOIN manufacturing_sites ms ON ms.id = ml.site_id WHERE ml.product_id = ? AND ml.organization_id = ?", (product_id, org)).fetchall())
        registrations = rows_to_dicts(conn.execute("SELECT * FROM product_registrations WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        dossiers = rows_to_dicts(conn.execute("SELECT * FROM ctd_dossiers WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        documents = rows_to_dicts(conn.execute("SELECT * FROM documents WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        requirements = rows_to_dicts(conn.execute("SELECT * FROM requirements WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        changes = rows_to_dicts(conn.execute("SELECT * FROM change_events WHERE product_id = ? AND organization_id = ?", (product_id, org)).fetchall())
        activity_log = rows_to_dicts(conn.execute("SELECT * FROM audit_events WHERE organization_id = ? AND (entity_id = ? OR details_json LIKE ?) ORDER BY created_at DESC LIMIT 30", (org, product_id, f"%{product_id}%")).fetchall()) if actor.is_admin else []
        return {
            "product": prod,
            "compositions": compositions,
            "manufacturing": mfg_links,
            "registrations": registrations,
            "dossiers": dossiers,
            "documents": documents,
            "requirements": requirements,
            "changes": changes,
            "activity_log": activity_log,
        }


@router.post("/products/{product_id}/registrations")
def add_product_registration(product_id: str, payload: RegistrationPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    rid = new_id("REG")
    with db_session() as conn:
        if not conn.execute("SELECT id FROM products WHERE id = ? AND organization_id = ?", (product_id, actor.organization_id)).fetchone():
            raise HTTPException(status_code=404, detail="Product not found")
        conn.execute(
            "INSERT INTO product_registrations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
            (rid, actor.organization_id, product_id, payload.jurisdiction_id, payload.authority_name, payload.application_type, payload.dossier_ref, payload.registration_number or "Pending", payload.status, payload.submitted_date or utc_now()[:10], payload.next_renewal_date or "", actor.full_name),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REGISTRATION_ADDED", "registration", rid, f"Added registration {payload.dossier_ref} for {payload.authority_name}.")
        return {"id": rid}


@router.delete("/products/{product_id}")
def delete_product(product_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    with db_session() as conn:
        prod = row_to_dict(conn.execute("SELECT id, product_name FROM products WHERE id = ? AND organization_id = ?", (product_id, actor.organization_id)).fetchone())
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found")
        conn.execute("DELETE FROM products WHERE id = ? AND organization_id = ?", (product_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "PRODUCT_DELETED", "product", product_id, f"Deleted product '{prod['product_name']}' ({product_id}).")
        return {"deleted": True, "id": product_id}


@router.delete("/products/sites/{site_id}")
def delete_manufacturing_site(site_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    with db_session() as conn:
        site = row_to_dict(conn.execute("SELECT id, name FROM manufacturing_sites WHERE id = ? AND organization_id = ?", (site_id, actor.organization_id)).fetchone())
        if not site:
            raise HTTPException(status_code=404, detail="Manufacturing site not found")
        conn.execute("UPDATE products SET manufacturing_site_id = NULL WHERE manufacturing_site_id = ? AND organization_id = ?", (site_id, actor.organization_id))
        conn.execute("DELETE FROM product_manufacturing_links WHERE site_id = ? AND organization_id = ?", (site_id, actor.organization_id))
        conn.execute("DELETE FROM manufacturing_sites WHERE id = ? AND organization_id = ?", (site_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "SITE_DELETED", "manufacturing_site", site_id, f"Deleted manufacturing site '{site['name']}'.")
        return {"deleted": True, "id": site_id}


@router.delete("/products/{product_id}/registrations/{reg_id}")
def delete_product_registration(product_id: str, reg_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    with db_session() as conn:
        row = row_to_dict(conn.execute("SELECT id, dossier_ref FROM product_registrations WHERE id = ? AND product_id = ? AND organization_id = ?", (reg_id, product_id, actor.organization_id)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Registration not found")
        conn.execute("DELETE FROM product_registrations WHERE id = ? AND organization_id = ?", (reg_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "REGISTRATION_DELETED", "registration", reg_id, f"Deleted registration {row['dossier_ref']}.")
        return {"deleted": True, "id": reg_id}


# ---------------------------------------------------------------------------
# Module 03: Regulatory Intelligence Hub
# ---------------------------------------------------------------------------
class PublicationImportPayload(BaseModel):
    authority_id: str = "AUTH-CDSCO"
    title: str
    document_number: str
    category: str = "Imported Demonstration Guidance"
    jurisdiction: str = "India"
    previous_version_label: str = "v1.0"
    previous_version_text: str
    updated_version_label: str = "v2.0"
    updated_version_text: str


@router.get("/regulatory/authorities")
def list_authorities(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        auths = rows_to_dicts(conn.execute("SELECT * FROM regulatory_authorities ORDER BY id").fetchall())
        pubs = rows_to_dicts(conn.execute("SELECT * FROM regulatory_publications WHERE organization_id = ? ORDER BY publication_date DESC", (actor.organization_id,)).fetchall())
        cmps = rows_to_dicts(conn.execute("SELECT c.*, p.title AS publication_title FROM regulatory_change_comparisons c JOIN regulatory_publications p ON p.id = c.publication_id WHERE c.organization_id = ? ORDER BY c.created_at DESC", (actor.organization_id,)).fetchall())
        return {"authorities": auths, "publications": pubs, "comparisons": cmps}


@router.post("/regulatory/check-sources")
def check_official_links(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    raw = check_source_availability(timeout_sec=3.0)
    normalized = []
    for idx, item in enumerate(raw.get("results", []), start=1):
        code = item.get("http_code")
        normalized.append({
            **item,
            "id": f"LINK-{idx}",
            "reachable": bool(code and 200 <= int(code) < 400),
            "status_label": item.get("status", "Unavailable"),
        })
    raw["results"] = normalized
    with db_session() as conn:
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "SOURCE_LINKS_CHECKED", "regulatory_authorities", "CATALOG", "Verified official authority portal availability.")
    return raw


@router.get("/regulatory/publications/{pub_id}")
def get_publication_detail(pub_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        pub = row_to_dict(conn.execute("SELECT * FROM regulatory_publications WHERE id = ? AND organization_id = ?", (pub_id, actor.organization_id)).fetchone())
        if not pub:
            raise HTTPException(status_code=404, detail="Publication not found")
        versions = rows_to_dicts(conn.execute("SELECT * FROM regulatory_versions WHERE publication_id = ? ORDER BY published_date DESC", (pub_id,)).fetchall())
        provisions = rows_to_dicts(conn.execute("SELECT * FROM regulatory_provisions WHERE publication_id = ?", (pub_id,)).fetchall())
        comparisons = rows_to_dicts(conn.execute("SELECT * FROM regulatory_change_comparisons WHERE publication_id = ? AND organization_id = ? ORDER BY created_at DESC", (pub_id, actor.organization_id)).fetchall())
        return {"publication": pub, "versions": versions, "provisions": provisions, "comparisons": comparisons}


@router.post("/regulatory/publications/import")
def import_publication_demo(payload: PublicationImportPayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "document:write")
    pub_id = new_id("PUB")
    now = utc_now()
    with db_session() as conn:
        conn.execute(
            "INSERT INTO regulatory_publications VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Imported Demonstration Text', '', 'User-Imported Demonstration Document', 'Requires Manual Official Verification', ?, 1)",
            (pub_id, actor.organization_id, payload.authority_id, payload.title, payload.document_number, payload.category, payload.jurisdiction, now[:10], now[:10], payload.updated_version_label, payload.updated_version_text[:280]),
        )
        conn.execute("INSERT INTO regulatory_versions VALUES (?, ?, ?, ?, ?, 0)", (new_id("VER"), pub_id, payload.previous_version_label, "2024-01-01", payload.previous_version_text))
        conn.execute("INSERT INTO regulatory_versions VALUES (?, ?, ?, ?, ?, 1)", (new_id("VER"), pub_id, payload.updated_version_label, now[:10], payload.updated_version_text))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "PUBLICATION_IMPORTED", "publication", pub_id, f"Imported comparative regulatory document '{payload.title}'.")
        return {"id": pub_id}


@router.post("/regulatory/publications/{pub_id}/compare")
def run_publication_change_detection(pub_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    with db_session() as conn:
        pub = row_to_dict(conn.execute("SELECT * FROM regulatory_publications WHERE id = ? AND organization_id = ?", (pub_id, actor.organization_id)).fetchone())
        if not pub:
            raise HTTPException(status_code=404, detail="Publication not found")
        versions = rows_to_dicts(conn.execute("SELECT * FROM regulatory_versions WHERE publication_id = ? ORDER BY is_current ASC", (pub_id,)).fetchall())
        v1 = versions[0] if len(versions) >= 1 else {"version_label": "v1.0", "full_text": pub["summary"]}
        v2 = versions[-1] if len(versions) >= 2 else {"version_label": pub["current_version"], "full_text": pub["summary"]}
        prods = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())

        ai_res = compare_regulatory_versions_ai(
            conn, actor.organization_id, pub["title"], v1["full_text"], v2["full_text"], [p["product_name"] for p in prods]
        )
        comp = ai_res["comparison"]
        cmp_id = new_id("CMP")
        conn.execute(
            "INSERT INTO regulatory_change_comparisons VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Awaiting Human Review', '', ?)",
            (
                cmp_id, actor.organization_id, pub_id, v1["version_label"], v2["version_label"],
                json.dumps(comp.get("added", [])), json.dumps(comp.get("removed", [])), json.dumps(comp.get("modified", [])),
                json.dumps(comp.get("affected_disciplines", [])), json.dumps([p["id"] for p in prods]),
                comp.get("explanation", ""), ai_res["meta"]["execution_mode"], utc_now(),
            ),
        )
        mgr = conn.execute(
            "SELECT id FROM users WHERE organization_id = ? AND role_id = 'ROLE-RA-MGR' AND is_active = 1 LIMIT 1",
            (actor.organization_id,),
        ).fetchone()
        assignee_id = mgr["id"] if mgr else actor.user_id
        conn.execute(
            "INSERT INTO tasks VALUES (?, ?, 'Regulatory Change Review', ?, 'regulatory_change', ?, ?, 'Regulatory Affairs Manager', 'High', '2026-12-05', 'Pending Approval', ?)",
            (new_id("TSK"), actor.organization_id, f"Review Change Detection: {pub['title'][:65]}", cmp_id, assignee_id, utc_now()),
        )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "AI_CHANGE_DETECTION", "regulatory_comparison", cmp_id, f"Executed AI regulatory version comparison ({ai_res['meta']['model_used']}).")
        return {"comparison_id": cmp_id, "comparison": comp, "meta": ai_res["meta"]}


@router.post("/regulatory/publications/{pub_id}/summarize")
def summarize_publication(pub_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "ai:use")
    with db_session() as conn:
        pub = row_to_dict(conn.execute("SELECT * FROM regulatory_publications WHERE id = ? AND organization_id = ?", (pub_id, actor.organization_id)).fetchone())
        if not pub:
            raise HTTPException(status_code=404, detail="Publication not found")
        vers = rows_to_dicts(conn.execute("SELECT full_text FROM regulatory_versions WHERE publication_id = ? ORDER BY is_current DESC", (pub_id,)).fetchall())
        text = vers[0]["full_text"] if vers else pub["summary"]
        return summarize_regulatory_text(conn, actor.organization_id, pub["title"], text)


@router.delete("/regulatory/publications/{pub_id}")
def delete_regulatory_publication(pub_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "document:write")
    with db_session() as conn:
        pub = row_to_dict(conn.execute("SELECT id, title FROM regulatory_publications WHERE id = ? AND organization_id = ?", (pub_id, actor.organization_id)).fetchone())
        if not pub:
            raise HTTPException(status_code=404, detail="Regulatory publication not found")
        conn.execute("DELETE FROM regulatory_publications WHERE id = ? AND organization_id = ?", (pub_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "PUBLICATION_DELETED", "publication", pub_id, f"Deleted regulatory publication '{pub['title']}'.")
        return {"deleted": True, "id": pub_id}


# ---------------------------------------------------------------------------
# Module 04: Document & Dossier Management
# ---------------------------------------------------------------------------
@router.get("/documents")
def list_documents(product_id: str = "", ctd_module: str = "", status: str = "", q: str = "", actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        sql = """
            SELECT d.*, p.product_name
            FROM documents d
            LEFT JOIN products p ON p.id = d.product_id
            WHERE d.organization_id = ?
        """
        params: List[Any] = [actor.organization_id]
        if product_id:
            sql += " AND d.product_id = ?"
            params.append(product_id)
        if ctd_module:
            sql += " AND d.ctd_module = ?"
            params.append(ctd_module)
        if status:
            sql += " AND d.status = ?"
            params.append(status)
        if q.strip():
            like = f"%{q.strip()}%"
            sql += " AND (d.title LIKE ? OR d.filename LIKE ? OR d.document_category LIKE ?)"
            params.extend([like, like, like])
        sql += " ORDER BY d.upload_date DESC, d.id"
        docs = rows_to_dicts(conn.execute(sql, tuple(params)).fetchall())
        products = rows_to_dicts(conn.execute("SELECT id, product_name FROM products WHERE organization_id = ?", (actor.organization_id,)).fetchall())
        return {"documents": docs, "products": products}


@router.get("/documents/{doc_id}")
def get_document_detail(doc_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    org = actor.organization_id
    with db_session() as conn:
        doc = row_to_dict(conn.execute("SELECT d.*, p.product_name FROM documents d LEFT JOIN products p ON p.id = d.product_id WHERE d.id = ? AND d.organization_id = ?", (doc_id, org)).fetchone())
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        versions = rows_to_dicts(conn.execute("SELECT * FROM document_versions WHERE document_id = ? AND organization_id = ? ORDER BY uploaded_at DESC", (doc_id, org)).fetchall())
        sig = sign_file_access(org, doc_id)
        for v in versions:
            sp = (v.get("storage_path") or "").strip()
            has_disk = bool(sp and Path(sp).exists())
            if not has_disk and v.get("is_current"):
                raw_fallback = ROOT_DIR / "data" / "raw_regulatory_documents" / doc["filename"]
                has_disk = raw_fallback.exists()
            v["has_stored_file"] = has_disk
            v["file_view_url"] = f"/api/documents/{doc_id}/file?org_id={org}&version_id={v['id']}&sig={sig}"
            v["file_download_url"] = f"/api/documents/{doc_id}/file?org_id={org}&version_id={v['id']}&download=1&sig={sig}"
        ext = row_to_dict(conn.execute("SELECT * FROM document_extraction_records WHERE document_id = ? AND organization_id = ? ORDER BY processed_at DESC LIMIT 1", (doc_id, org)).fetchone())
        chunks = rows_to_dicts(conn.execute("SELECT * FROM document_chunks WHERE document_id = ? AND organization_id = ? ORDER BY page_number, chunk_index", (doc_id, org)).fetchall())
        reqs = rows_to_dicts(conn.execute("SELECT id, requirement_text, discipline, suggested_ctd_module, review_status FROM requirements WHERE document_id = ? AND organization_id = ?", (doc_id, org)).fetchall())
        current_ver = next((v for v in versions if v.get("is_current")), versions[0] if versions else None)
        doc["has_stored_file"] = bool(current_ver and current_ver.get("has_stored_file"))
        doc["file_view_url"] = f"/api/documents/{doc_id}/file?org_id={org}&sig={sig}"
        doc["file_download_url"] = f"/api/documents/{doc_id}/file?org_id={org}&download=1&sig={sig}"
        return {"document": doc, "versions": versions, "extraction": ext, "chunks": chunks, "related_requirements": reqs}


@router.get("/documents/{doc_id}/file")
def serve_document_file(
    doc_id: str,
    version_id: str = Query(""),
    org_id: str = Query(""),
    download: int = Query(0),
    sig: str = Query(""),
    token: Optional[str] = Query(default=None),
    authorization: Optional[str] = Header(default=None),
    x_org_id: Optional[str] = Header(default=None),
) -> Response:
    """Serve locally saved binary documents with strict token or HMAC link signature verification."""
    actor = resolve_optional_actor(authorization=authorization, token_param=token, x_org_id=x_org_id)
    eff_org = (actor.organization_id if actor else (x_org_id or org_id or "")).strip()
    if not actor and not verify_file_access(eff_org, doc_id, sig):
        raise HTTPException(status_code=401, detail="Unauthorized file access request.")
    with db_session() as conn:
        doc = row_to_dict(
            conn.execute("SELECT * FROM documents WHERE id = ? AND organization_id = ?", (doc_id, eff_org)).fetchone()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        if version_id:
            ver = row_to_dict(
                conn.execute(
                    "SELECT * FROM document_versions WHERE id = ? AND document_id = ? AND organization_id = ?",
                    (version_id, doc_id, eff_org),
                ).fetchone()
            )
        else:
            ver = row_to_dict(
                conn.execute(
                    "SELECT * FROM document_versions WHERE document_id = ? AND organization_id = ? ORDER BY is_current DESC, uploaded_at DESC LIMIT 1",
                    (doc_id, eff_org),
                ).fetchone()
            )

        storage_path = Path((ver or {}).get("storage_path") or "") if (ver and ver.get("storage_path")) else None
        raw_bundled = ROOT_DIR / "data" / "raw_regulatory_documents" / sanitize_filename(doc["filename"])

        file_bytes: Optional[bytes] = None
        out_name = sanitize_filename(doc["filename"])
        if storage_path and storage_path.exists() and storage_path.is_file():
            file_bytes = storage_path.read_bytes()
        elif raw_bundled.exists() and raw_bundled.is_file():
            file_bytes = raw_bundled.read_bytes()
        else:
            chunks = rows_to_dicts(
                conn.execute(
                    "SELECT page_number, section_heading, chunk_text FROM document_chunks WHERE document_id = ? ORDER BY page_number, chunk_index",
                    (doc_id,),
                ).fetchall()
            )
            lines = [f"{doc['title']} ({doc['current_version']})", f"Module: {doc['ctd_module']} | Status: {doc['status']}", ""]
            for ch in chunks:
                lines.append(f"[Page {ch['page_number']} - {ch['section_heading']}]")
                lines.append(ch["chunk_text"])
                lines.append("")
            file_bytes = "\n".join(lines).encode("utf-8")
            out_name = f"{Path(out_name).stem}_record.txt"

    guessed, _ = mimetypes.guess_type(out_name)
    media_type = guessed or "application/octet-stream"
    disp = "attachment" if download else "inline"
    safe_name = out_name.replace('"', "")
    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'{disp}; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    title: str = Form(""),
    product_id: str = Form(""),
    ctd_module: str = Form("Module 3"),
    document_category: str = Form("Technical Submission Document"),
    regulatory_market: str = Form("India — CDSCO"),
    actor: ActorContext = Depends(get_actor),
) -> Dict[str, Any]:
    assert_perm(actor, "document:write")
    content = await file.read()
    fname = sanitize_filename(file.filename or "uploaded_document.pdf")
    proc = process_uploaded_enterprise_document(content, fname, ctd_module=ctd_module, document_category=document_category)
    if not proc.get("success"):
        err_msg = (proc.get("warnings") or ["Security check rejected uploaded file."])[0]
        raise HTTPException(status_code=400, detail=err_msg)

    doc_id = new_id("DOC")
    ver_id = new_id("VER")
    now = utc_now()
    saved_path = (settings.upload_dir / f"{doc_id}_{fname}").resolve()
    if not saved_path.is_relative_to(settings.upload_dir.resolve()):
        raise HTTPException(status_code=400, detail="Unsafe file path rejected.")
    saved_path.write_bytes(content)

    doc_status = "OCR Required" if proc["is_scanned"] else "Indexed — Pending Review"

    with db_session() as conn:
        pid = product_id.strip() or None
        dossier_id = None
        if pid:
            drow = conn.execute("SELECT id FROM ctd_dossiers WHERE product_id = ? AND organization_id = ? LIMIT 1", (pid, actor.organization_id)).fetchone()
            dossier_id = drow["id"] if drow else None

        conn.execute(
            "INSERT INTO documents VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, 'v1.0', ?, ?, ?, 'Uploaded User Document (Local)', 0)",
            (doc_id, actor.organization_id, pid, dossier_id, title.strip() or fname, fname, proc["file_format"], regulatory_market, ctd_module, document_category, doc_status, actor.full_name, now[:10]),
        )
        conn.execute(
            "INSERT INTO document_versions VALUES (?, ?, ?, 'v1.0', 1, ?, ?, ?, ?, ?, ?, ?, 'Initial upload')",
            (ver_id, actor.organization_id, doc_id, proc["file_size_bytes"], proc["sha256_checksum"], str(saved_path), proc.get("page_count", 1), actor.full_name, now, doc_status),
        )
        conn.execute(
            "INSERT INTO document_extraction_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (new_id("EXT"), actor.organization_id, doc_id, ver_id, json.dumps(proc["stages"]), proc.get("preview_text", ""), json.dumps(proc.get("detected_tables", [])), json.dumps(proc.get("warnings", [])), json.dumps(proc.get("metadata", {})), 1 if proc["is_scanned"] else 0, now),
        )
        for idx, p in enumerate(proc.get("pages", [])):
            txt = (p.get("text") or "").strip()
            if txt:
                conn.execute(
                    "INSERT INTO document_chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (new_id("CHK"), actor.organization_id, doc_id, ver_id, pid, ctd_module, int(p.get("page_number", 1)), str(p.get("section", "General")), idx + 1, txt),
                )

        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DOCUMENT_UPLOADED", "document", doc_id, f"Uploaded & processed '{fname}' ({proc['file_format']}, status={doc_status}).")
        return {"id": doc_id, "version_id": ver_id, "status": doc_status, "processing": proc}


@router.post("/documents/{doc_id}/versions")
async def upload_new_document_version(
    doc_id: str,
    file: UploadFile = File(...),
    change_summary: str = Form("Updated version replacement"),
    actor: ActorContext = Depends(get_actor),
) -> Dict[str, Any]:
    assert_perm(actor, "document:write")
    content = await file.read()
    fname = sanitize_filename(file.filename or "updated_document.pdf")
    now = utc_now()

    with db_session() as conn:
        doc = row_to_dict(conn.execute("SELECT * FROM documents WHERE id = ? AND organization_id = ?", (doc_id, actor.organization_id)).fetchone())
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        proc = process_uploaded_enterprise_document(content, fname, ctd_module=doc["ctd_module"], document_category=doc["document_category"])
        if not proc.get("success"):
            err_msg = (proc.get("warnings") or ["Security check rejected uploaded file."])[0]
            raise HTTPException(status_code=400, detail=err_msg)
        ver_cnt = conn.execute("SELECT COUNT(*) FROM document_versions WHERE document_id = ?", (doc_id,)).fetchone()[0]
        new_ver = f"v{ver_cnt + 1}.0"
        ver_id = new_id("VER")
        saved_path = (settings.upload_dir / f"{doc_id}_{new_ver}_{fname}").resolve()
        if not saved_path.is_relative_to(settings.upload_dir.resolve()):
            raise HTTPException(status_code=400, detail="Unsafe file path rejected.")
        saved_path.write_bytes(content)

        # Mark prior versions Superseded
        conn.execute("UPDATE document_versions SET is_current = 0, review_status = 'Superseded' WHERE document_id = ?", (doc_id,))
        doc_status = "OCR Required" if proc["is_scanned"] else "Indexed — Pending Review"
        conn.execute("UPDATE documents SET filename = ?, file_format = ?, current_version = ?, status = ?, upload_date = ? WHERE id = ?", (fname, proc["file_format"], new_ver, doc_status, now[:10], doc_id))
        conn.execute(
            "INSERT INTO document_versions VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ver_id, actor.organization_id, doc_id, new_ver, proc["file_size_bytes"], proc["sha256_checksum"], str(saved_path), proc.get("page_count", 1), actor.full_name, now, doc_status, change_summary),
        )
        conn.execute(
            "INSERT INTO document_extraction_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (new_id("EXT"), actor.organization_id, doc_id, ver_id, json.dumps(proc["stages"]), proc.get("preview_text", ""), json.dumps(proc.get("detected_tables", [])), json.dumps(proc.get("warnings", [])), json.dumps(proc.get("metadata", {})), 1 if proc["is_scanned"] else 0, now),
        )
        conn.execute("DELETE FROM document_chunks WHERE document_id = ?", (doc_id,))
        for idx, p in enumerate(proc.get("pages", [])):
            txt = (p.get("text") or "").strip()
            if txt:
                conn.execute(
                    "INSERT INTO document_chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (new_id("CHK"), actor.organization_id, doc_id, ver_id, doc["product_id"], doc["ctd_module"], int(p.get("page_number", 1)), str(p.get("section", "General")), idx + 1, txt),
                )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DOCUMENT_VERSION_CREATED", "document", doc_id, f"Created {new_ver} for '{doc['title']}': {change_summary}.")
        return {"document_id": doc_id, "new_version": new_ver, "status": doc_status, "processing": proc}


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "document:write")
    with db_session() as conn:
        doc = row_to_dict(conn.execute("SELECT id, title FROM documents WHERE id = ? AND organization_id = ?", (doc_id, actor.organization_id)).fetchone())
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")
        versions = rows_to_dicts(conn.execute("SELECT storage_path FROM document_versions WHERE document_id = ? AND organization_id = ?", (doc_id, actor.organization_id)).fetchall())
        conn.execute("DELETE FROM documents WHERE id = ? AND organization_id = ?", (doc_id, actor.organization_id))
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "DOCUMENT_DELETED", "document", doc_id, f"Deleted document '{doc['title']}' ({doc_id}).")
    base_dir = settings.upload_dir.resolve()
    for v in versions:
        sp = (v.get("storage_path") or "").strip()
        if sp:
            try:
                p = Path(sp).resolve()
                if p.is_relative_to(base_dir) and p.is_file():
                    p.unlink()
            except Exception:
                pass
    return {"deleted": True, "id": doc_id}


# ---------------------------------------------------------------------------
# Module 05: CTD / eCTD Dossier Workspace
# ---------------------------------------------------------------------------
class SectionUpdatePayload(BaseModel):
    completeness_status: str
    reviewer_comment: str = ""
    attach_document_id: Optional[str] = None


@router.get("/ctd/dossiers")
def list_ctd_dossiers(actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    with db_session() as conn:
        dossiers = rows_to_dicts(
            conn.execute(
                """
                SELECT d.*, p.product_name, j.name AS jurisdiction_name
                FROM ctd_dossiers d
                JOIN products p ON p.id = d.product_id
                JOIN jurisdictions j ON j.id = d.jurisdiction_id
                WHERE d.organization_id = ?
                ORDER BY d.id
                """,
                (actor.organization_id,),
            ).fetchall()
        )
        jurisdictions = rows_to_dicts(conn.execute("SELECT id, name, region_code FROM jurisdictions").fetchall())
        return {"dossiers": dossiers, "jurisdictions": jurisdictions}


@router.get("/ctd/dossiers/{dossier_id}")
def get_ctd_dossier_detail(dossier_id: str, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    org = actor.organization_id
    with db_session() as conn:
        dossier = row_to_dict(
            conn.execute(
                "SELECT d.*, p.product_name, j.name AS jurisdiction_name FROM ctd_dossiers d JOIN products p ON p.id = d.product_id JOIN jurisdictions j ON j.id = d.jurisdiction_id WHERE d.id = ? AND d.organization_id = ?",
                (dossier_id, org),
            ).fetchone()
        )
        if not dossier:
            raise HTTPException(status_code=404, detail="Dossier not found")
        sections = rows_to_dicts(conn.execute("SELECT * FROM ctd_sections WHERE dossier_id = ? AND organization_id = ? ORDER BY module_number, sort_order", (dossier_id, org)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT id, title, filename, file_format, ctd_module, ctd_section_id, current_version, status FROM documents WHERE organization_id = ? AND (dossier_id = ? OR product_id = ?)", (org, dossier_id, dossier["product_id"])).fetchall())
        all_org_docs = rows_to_dicts(conn.execute("SELECT id, title, current_version, ctd_module FROM documents WHERE organization_id = ?", (org,)).fetchall())
        return {"dossier": dossier, "sections": sections, "linked_documents": docs, "available_documents": all_org_docs}


@router.patch("/ctd/sections/{section_id}")
def update_ctd_section(section_id: str, payload: SectionUpdatePayload, actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "evidence:review")
    with db_session() as conn:
        sec = row_to_dict(conn.execute("SELECT * FROM ctd_sections WHERE id = ? AND organization_id = ?", (section_id, actor.organization_id)).fetchone())
        if not sec:
            raise HTTPException(status_code=404, detail="CTD section not found")
        conn.execute(
            "UPDATE ctd_sections SET completeness_status = ?, reviewer_comment = ? WHERE id = ?",
            (payload.completeness_status, payload.reviewer_comment, section_id),
        )
        if payload.attach_document_id:
            conn.execute(
                "UPDATE documents SET dossier_id = ?, ctd_section_id = ? WHERE id = ? AND organization_id = ?",
                (sec["dossier_id"], section_id, payload.attach_document_id, actor.organization_id),
            )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "CTD_SECTION_UPDATED", "ctd_section", section_id, f"Updated CTD section {sec['section_code']} to '{payload.completeness_status}'.")
        return {"updated": True}


@router.post("/ctd/dossiers/{dossier_id}/jurisdiction")
def configure_ctd_jurisdiction(dossier_id: str, jurisdiction_id: str = Query(...), actor: ActorContext = Depends(get_actor)) -> Dict[str, Any]:
    assert_perm(actor, "product:write")
    with db_session() as conn:
        dos = row_to_dict(conn.execute("SELECT * FROM ctd_dossiers WHERE id = ? AND organization_id = ?", (dossier_id, actor.organization_id)).fetchone())
        jur = row_to_dict(conn.execute("SELECT * FROM jurisdictions WHERE id = ?", (jurisdiction_id,)).fetchone())
        if not dos or not jur:
            raise HTTPException(status_code=404, detail="Dossier or Jurisdiction not found")
        conn.execute("UPDATE ctd_dossiers SET jurisdiction_id = ?, updated_at = ? WHERE id = ?", (jurisdiction_id, utc_now(), dossier_id))
        conn.execute("DELETE FROM ctd_sections WHERE dossier_id = ? AND module_number = 1", (dossier_id,))
        for idx, item in enumerate(json.loads(jur["module1_profile_json"]), start=1):
            conn.execute(
                "INSERT INTO ctd_sections VALUES (?, ?, ?, 1, ?, ?, 1, 'Needs Review', ?, ?)",
                (new_id("SEC"), actor.organization_id, dossier_id, item["code"], item["title"], f"Reconfigured for {jur['name']}", idx),
            )
        record_audit_event(conn, actor.organization_id, actor.user_id, actor.full_name, actor.role_name, "MODULE1_RECONFIGURED", "ctd_dossier", dossier_id, f"Reconfigured Module 1 structure to {jur['name']}.")
        return {"updated": True, "jurisdiction": jur["name"]}


@router.get("/ctd/dossiers/{dossier_id}/export-index")
def export_ctd_index_xlsx(dossier_id: str, request: Request, actor: ActorContext = Depends(get_actor)):
    assert_perm(actor, "report:export")
    with db_session() as conn:
        dos = row_to_dict(conn.execute("SELECT d.*, p.product_name, j.name AS jurisdiction_name FROM ctd_dossiers d JOIN products p ON p.id = d.product_id JOIN jurisdictions j ON j.id = d.jurisdiction_id WHERE d.id = ? AND d.organization_id = ?", (dossier_id, actor.organization_id)).fetchone())
        if not dos:
            raise HTTPException(status_code=404, detail="Dossier not found")
        sections = rows_to_dicts(conn.execute("SELECT * FROM ctd_sections WHERE dossier_id = ? ORDER BY module_number, sort_order", (dossier_id,)).fetchall())
        docs = rows_to_dicts(conn.execute("SELECT id, ctd_section_id, title, current_version, status FROM documents WHERE organization_id = ? AND (dossier_id = ? OR product_id = ?)", (actor.organization_id, dossier_id, dos["product_id"])).fetchall())

    doc_map: Dict[str, List[Dict[str, str]]] = {}
    base_url = str(request.base_url).rstrip("/")
    for d in docs:
        sid = d.get("ctd_section_id") or ""
        sig = sign_file_access(actor.organization_id, d["id"])
        doc_map.setdefault(sid, []).append({
            "id": d["id"],
            "label": f"{d['title']} ({d['current_version']} — {d['status']})",
            "url": f"{base_url}/api/documents/{d['id']}/file?org_id={actor.organization_id}&download=1&sig={sig}",
        })

    raw_bytes = export_ctd_index_excel(dos, sections, doc_map)
    return StreamingResponse(
        BytesIO(raw_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{dos["dossier_code"]}-Index.xlsx"'},
    )
