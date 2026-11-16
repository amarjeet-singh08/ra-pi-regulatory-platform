"""Shared FastAPI authentication, organization isolation, RBAC guards, and DB session helpers."""

from dataclasses import dataclass
from typing import List, Optional

from fastapi import Header, HTTPException, Query

from backend.db.database import db_session, get_user_permissions, verify_auth_token


@dataclass
class ActorContext:
    organization_id: str
    user_id: str
    username: str
    full_name: str
    role_id: str
    role_name: str
    permissions: List[str]
    home_organization_id: str = "ORG-001"

    @property
    def is_admin(self) -> bool:
        return self.role_id == "ROLE-ADMIN" or "*" in self.permissions

    @property
    def is_root_admin(self) -> bool:
        return self.is_admin and self.home_organization_id == "ORG-001"

    def can(self, perm: str) -> bool:
        return self.is_admin or perm in self.permissions


def resolve_optional_actor(
    authorization: Optional[str] = None,
    token_param: Optional[str] = None,
    x_org_id: Optional[str] = None,
) -> Optional[ActorContext]:
    """Resolve authenticated actor from Bearer token header or signed query token; return None if absent/invalid."""
    raw_token = ""
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    elif token_param:
        raw_token = token_param.strip()

    if not raw_token:
        return None

    claims = verify_auth_token(raw_token)
    if not claims:
        return None

    uid = claims.get("uid", "")
    requested_org = (x_org_id or claims.get("org") or "").strip()
    with db_session() as conn:
        user = conn.execute(
            """
            SELECT u.id, u.organization_id, u.username, u.full_name, u.role_id, r.name AS role_name
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE u.id = ? AND u.is_active = 1
            """,
            (uid,),
        ).fetchone()
        if not user:
            return None

        home_org = user["organization_id"]
        effective_org = requested_org or home_org
        if effective_org != home_org:
            if not (home_org == "ORG-001" and user["role_id"] == "ROLE-ADMIN"):
                return None
            if not conn.execute("SELECT id FROM organizations WHERE id = ?", (effective_org,)).fetchone():
                return None

        perms = get_user_permissions(conn, user["role_id"])
        return ActorContext(
            organization_id=effective_org,
            user_id=user["id"],
            username=user["username"] or user["full_name"],
            full_name=user["full_name"],
            role_id=user["role_id"],
            role_name=user["role_name"],
            permissions=perms,
            home_organization_id=home_org,
        )


def get_actor(
    authorization: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
    x_org_id: Optional[str] = Header(default=None),
) -> ActorContext:
    """Require valid signed session token and active database user record."""
    actor = resolve_optional_actor(authorization=authorization, token_param=token, x_org_id=x_org_id)
    if not actor:
        raise HTTPException(status_code=401, detail="Authentication required. Sign in with an active workspace account.")
    return actor


def assert_perm(actor: ActorContext, permission: str) -> None:
    if not actor.can(permission):
        raise HTTPException(
            status_code=403,
            detail=f"Permission '{permission}' is denied for role '{actor.role_name}'.",
        )
