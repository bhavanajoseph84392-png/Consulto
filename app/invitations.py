import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user

router = APIRouter(prefix="/invitations", tags=["invitations"])


def get_conn():
    # Same DATABASE_URL the rest of the app uses.
    return psycopg.connect(os.environ["DATABASE_URL"])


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

    with get_conn() as conn, conn.cursor() as cur:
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
        "id": row[0],
        "email": row[1],
        "role": row[2],
        "expires_at": row[3],
        # Shown once, for testing only. No email is sent yet.
        "token": raw_token,
    }


@router.get("/")
def list_invitations(current_user: dict = Depends(require_admin)):
    with get_conn() as conn, conn.cursor() as cur:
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