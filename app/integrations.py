"""Per-user integration tokens, encrypted at rest."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.crypto import encrypt_token, rotate_all_integrations
from app.db import connect_api

router = APIRouter(prefix="/integrations", tags=["integrations"])


class IntegrationCreate(BaseModel):
    provider: Literal["fathom", "zoom", "google_calendar"]
    token: str


@router.post("/")
def save_integration(body: IntegrationCreate, current_user: dict = Depends(get_current_user)):
    if not body.token.strip():
        raise HTTPException(status_code=400, detail="Token is required")
    encrypted = encrypt_token(body.token.strip())
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.integrations (user_id, provider, encrypted_token)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, provider) DO UPDATE SET encrypted_token = EXCLUDED.encrypted_token
            RETURNING id, user_id, provider, created_at
            """,
            (current_user["id"], body.provider, encrypted),
        )
        return cur.fetchone()


@router.get("/")
def list_integrations(current_user: dict = Depends(get_current_user)):
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, provider, created_at FROM public.integrations WHERE user_id = %s ORDER BY created_at",
            (current_user["id"],),
        )
        return {"integrations": cur.fetchall()}


def sanitize_audit_fields(data: dict) -> dict:
    """A4: Keep only approved contact fields (email, name, phone) in audit entries."""
    return {k: data[k] for k in ("email", "name", "phone") if k in data}


@router.get("/inboxes/{inbox_id}/access")
def check_inbox_access(inbox_id: str, current_user: dict = Depends(get_current_user)):
    """A3: A user may use an inbox only when linked in user_inboxes and in the caller's agency."""
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM public.inboxes WHERE id = %s AND agency_id = %s",
            (inbox_id, current_user["agency_id"]),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Inbox not found in your agency")
        cur.execute(
            "SELECT 1 FROM public.user_inboxes WHERE user_id = %s AND inbox_id = %s",
            (current_user["id"], inbox_id),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=403, detail="User is not linked to this inbox")
    return {"inbox_id": inbox_id, "access": True}


@router.get("/audit-logs")
def list_audit_logs(current_user: dict = Depends(get_current_user)):
    """A4: Return audit log entries limited to approved contact fields (email, name, phone)."""
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can view audit logs")
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT u.email, COALESCE(u.full_name, '') AS name, '' AS phone
            FROM public.audit_logs a
            LEFT JOIN public.users u ON u.id = a.user_id
            WHERE a.agency_id = %s
            ORDER BY a.created_at DESC LIMIT 50
            """,
            (current_user["agency_id"],),
        )
        rows = [sanitize_audit_fields(r) for r in cur.fetchall()]
    return {"logs": rows}


class KeyRotateIn(BaseModel):
    old_key: str
    new_key: str


@router.post("/rotate-key")
def rotate_key(body: KeyRotateIn, current_user: dict = Depends(get_current_user)):
    """A4: Admin-only key rotation across all stored integration tokens."""
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can rotate encryption keys")
    with connect_api(current_user) as conn:
        rotated = rotate_all_integrations(conn, body.old_key, body.new_key)
    return {"rotated": rotated}
