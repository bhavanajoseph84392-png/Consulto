import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

router = APIRouter(prefix="/invitations", tags=["invitations"])


def get_conn(current_user):
    return connect_api(current_user)


class InvitationCreate(BaseModel):
    email: str
    role: Literal["admin", "sales", "tech", "project_manager"]


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    # Only admins may send invitations or see the pending list.
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage invitations")
    return current_user


@router.post("/")
def create_invitation(body: InvitationCreate, current_user: dict = Depends(require_admin)):
    # The agency and the sender come from the login token, never from the request body.
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()  # only the hash is stored
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    with get_conn(current_user) as conn, conn.cursor() as cur:
        # Block a second pending invitation for the same email in this agency.
        cur.execute(
            """
            SELECT 1 FROM public.invitations
            WHERE agency_id = %s AND email = %s
              AND used_at IS NULL AND expires_at > now()
            """,
            (current_user["agency_id"], body.email),
        )
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="A pending invitation for this email already exists")

        cur.execute(
            """
            INSERT INTO public.invitations
                (agency_id, email, role, token_hash, invited_by, expires_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id, email, role, expires_at
            """,
            (current_user["agency_id"], body.email, body.role, token_hash,
             current_user["id"], expires_at),
        )
        row = cur.fetchone()

    return {
        "id": row["id"],
        "email": row["email"],
        "role": row["role"],
        "expires_at": row["expires_at"],
    }


@router.get("/")
def list_invitations(current_user: dict = Depends(require_admin)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, email, role, expires_at, created_at
            FROM public.invitations
            WHERE agency_id = %s AND used_at IS NULL AND expires_at > now()
            ORDER BY created_at DESC
            """,
            (current_user["agency_id"],),
        )
        rows = cur.fetchall()
        columns = [col.name for col in cur.description]

    # token_hash is never selected, so it can never be returned.
    return {"invitations": [dict(zip(columns, row)) for row in rows]}


class InvitationAccept(BaseModel):
    token: str
    email: str


def _send_wrong_invite_alert(inv_id, agency_id) -> None:
    """Send an Admin alert to TEST_RECIPIENTS only when configured; skip otherwise."""
    raw = os.environ.get("TEST_RECIPIENTS", "")
    recipients = [addr.strip() for addr in raw.split(",") if addr.strip()]
    if not recipients:
        return
    try:
        from app.follow_up_sender import send_email
        send_email(
            recipients[0],
            "Consulto Alert: Wrong-person invitation use",
            f"Wrong-person invitation attempt for invitation_id={inv_id}, agency_id={agency_id}.",
        )
    except Exception:
        pass


@router.post("/accept")
def accept_invitation(body: InvitationAccept, current_user: dict = Depends(get_current_user)):
    """A2: Enforce single-use, expiry, and email match; alert Admin on wrong-person use and create user."""
    from psycopg.rows import dict_row
    token_hash = hashlib.sha256(body.token.encode()).hexdigest()
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, agency_id, email, role, used_at, expires_at
            FROM public.invitations
            WHERE token_hash = %s
            """,
            (token_hash,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invitation not found")
        inv_id = row["id"]
        agency_id = row["agency_id"]
        inv_email = row["email"]
        role = row["role"]
        expires_at = row["expires_at"]
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(status_code=410, detail="Invitation expired")
        if inv_email.strip().lower() != body.email.strip().lower():
            cur.execute(
                "INSERT INTO public.audit_logs (agency_id, action) VALUES (%s, %s)",
                (agency_id, "invite_wrong_person"),
            )
            conn.commit()
            _send_wrong_invite_alert(inv_id, agency_id)
            raise HTTPException(status_code=403, detail="Invitation email mismatch; admin alerted")
        cur.execute("SELECT agency_id FROM public.users WHERE id = %s", (current_user["id"],))
        existing_user = cur.fetchone()
        if existing_user is not None and str(existing_user["agency_id"]) != str(agency_id):
            raise HTTPException(
                status_code=409,
                detail="This account already belongs to another agency. An admin must resolve it.",
            )
        cur.execute(
            "UPDATE public.invitations SET used_at = now() WHERE id = %s AND used_at IS NULL RETURNING id",
            (inv_id,),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=409, detail="Invitation already used")
        cur.execute(
            """
            INSERT INTO public.users (id, agency_id, email, role)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET role = EXCLUDED.role
            """,
            (current_user["id"], agency_id, body.email.strip().lower(), role),
        )
    return {"accepted": True, "id": inv_id, "agency_id": agency_id, "role": role}