"""SQLite database management, RBAC guards, password hashing, signed tokens, and immutable audit logging for RA pi."""

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
import time
from typing import Any, Dict, Generator, List, Optional
import uuid

from backend.config import settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24 hours


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


def hash_password(password: str) -> str:
    """Derive a salted PBKDF2-SHA256 password digest for local credential storage."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-SHA256 digest in constant time."""
    if not password or not stored_hash or not stored_hash.startswith("pbkdf2_sha256$"):
        return False
    parts = stored_hash.split("$", 2)
    if len(parts) != 3:
        return False
    _, salt, expected_hex = parts
    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(computed, expected_hex)


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64_decode(token_part: str) -> bytes:
    pad = "=" * (-len(token_part) % 4)
    return base64.urlsafe_b64decode(token_part + pad)


def issue_auth_token(user_id: str, organization_id: str, role_id: str) -> str:
    """Issue a compact HMAC-SHA256 signed session bearer token."""
    payload = {
        "uid": user_id,
        "org": organization_id,
        "rid": role_id,
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = _b64_encode(raw)
    sig = hmac.new(settings.auth_secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_auth_token(token: str) -> Optional[Dict[str, Any]]:
    """Validate signature and expiry of a session bearer token."""
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(settings.auth_secret.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        payload = json.loads(_b64_decode(b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def sign_file_access(organization_id: str, document_id: str) -> str:
    """Create a tamper-proof HMAC signature scoped to (org_id, doc_id) for report download links."""
    msg = f"{organization_id}:{document_id}".encode("utf-8")
    return hmac.new(settings.auth_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:32]


def verify_file_access(organization_id: str, document_id: str, sig: str) -> bool:
    if not sig:
        return False
    expected = sign_file_access(organization_id, document_id)
    return hmac.compare_digest(sig.strip(), expected)


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or settings.sqlite_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(row) if row is not None else None


def init_database(db_path: Optional[Path] = None) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "username" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN username TEXT NOT NULL DEFAULT ''")
        if "password_hash" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''")
        if "created_at" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")


def record_audit_event(
    conn: sqlite3.Connection,
    organization_id: str,
    user_id: Optional[str],
    actor_name: str,
    actor_role: str,
    action_type: str,
    entity_type: str,
    entity_id: str,
    summary: str,
    details: Optional[Dict[str, Any]] = None,
) -> str:
    event_id = new_id("AUD")
    conn.execute(
        """
        INSERT INTO audit_events (
            id, organization_id, user_id, actor_name, actor_role,
            action_type, entity_type, entity_id, summary, details_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event_id,
            organization_id,
            user_id,
            actor_name,
            actor_role,
            action_type,
            entity_type,
            entity_id,
            summary,
            json.dumps(details or {}, ensure_ascii=False),
            utc_now(),
        ),
    )
    return event_id


def get_user_permissions(conn: sqlite3.Connection, role_id: str) -> List[str]:
    rows = conn.execute(
        "SELECT permission_code FROM role_permissions WHERE role_id = ?",
        (role_id,),
    ).fetchall()
    return [r["permission_code"] for r in rows]


def user_has_permission(
    conn: sqlite3.Connection, user_id: str, organization_id: str, permission_code: str
) -> bool:
    row = conn.execute(
        """
        SELECT u.role_id FROM users u
        WHERE u.id = ? AND u.organization_id = ? AND u.is_active = 1
        """,
        (user_id, organization_id),
    ).fetchone()
    if not row:
        return False
    perms = get_user_permissions(conn, row["role_id"])
    return "*" in perms or permission_code in perms
