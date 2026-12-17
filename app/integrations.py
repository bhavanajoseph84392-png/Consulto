"""Per-user integration tokens, encrypted at rest."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.crypto import encrypt_token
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
            "SELECT id FROM public.integrations WHERE user_id = %s AND provider = %s LIMIT 1",
            (current_user["id"], body.provider),
        )
        existing = cur.fetchone()
        if existing:
            cur.execute(
                """
                UPDATE public.integrations SET encrypted_token = %s
                WHERE id = %s AND user_id = %s
                RETURNING id, user_id, provider, created_at
                """,
                (encrypted, existing["id"], current_user["id"]),
            )
        else:
            cur.execute(
                """
                INSERT INTO public.integrations (user_id, provider, encrypted_token)
                VALUES (%s, %s, %s)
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
