"""Approvals for AI output. Nothing is final until approved."""
import os
from typing import Literal
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

load_dotenv()

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def has_approved(cur, agency_id, item_type: str, item_id: UUID) -> bool:
    cur.execute(
        """
        SELECT 1 FROM public.approvals
        WHERE agency_id = %s AND item_type = %s AND item_id = %s AND status = 'approved'
        LIMIT 1
        """,
        (agency_id, item_type, item_id),
    )
    return cur.fetchone() is not None


def latest_status(cur, agency_id, item_type: str, item_id: UUID) -> str | None:
    cur.execute(
        """
        SELECT status FROM public.approvals
        WHERE agency_id = %s AND item_type = %s AND item_id = %s
        ORDER BY created_at DESC LIMIT 1
        """,
        (agency_id, item_type, item_id),
    )
    row = cur.fetchone()
    return row["status"] if row else None


class ApprovalCreate(BaseModel):
    item_type: Literal["draft", "scope", "estimate"]
    item_id: UUID


class ApprovalDecision(BaseModel):
    status: Literal["approved", "rejected"]


@router.post("/")
def create_approval(body: ApprovalCreate = Body(...), current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can request approval")
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        if body.item_type == "draft":
            cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (body.item_id, agency_id))
        elif body.item_type == "scope":
            cur.execute(
                """
                SELECT 1 FROM public.scope_of_work s
                JOIN public.leads l ON l.id = s.lead_id
                WHERE s.id = %s AND l.agency_id = %s
                """,
                (body.item_id, agency_id),
            )
        else:
            cur.execute(
                "SELECT 1 FROM public.estimates WHERE id = %s AND agency_id = %s",
                (body.item_id, agency_id),
            )
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Item to approve was not found in your agency")
        cur.execute(
            """
            INSERT INTO public.approvals (agency_id, item_type, item_id, status)
            VALUES (%s, %s, %s, 'pending')
            RETURNING id, agency_id, item_type, item_id, status, approved_by, decided_at, created_at
            """,
            (agency_id, body.item_type, body.item_id),
        )
        return cur.fetchone()


@router.get("/")
def list_approvals(status: str | None = None, current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, item_type, item_id, status, approved_by, decided_at, created_at
            FROM public.approvals WHERE agency_id = %s AND (%s::text IS NULL OR status = %s)
            ORDER BY created_at DESC
            """,
            (agency_id, status, status),
        )
        return {"approvals": cur.fetchall()}


@router.post("/{approval_id}/decide")
def decide_approval(approval_id: UUID, body: ApprovalDecision = Body(...), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can approve or reject")
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE public.approvals
            SET status = %s, approved_by = %s, decided_at = now()
            WHERE id = %s AND agency_id = %s AND status = 'pending'
            RETURNING id, item_type, item_id, status, approved_by, decided_at
            """,
            (body.status, current_user["id"], approval_id, agency_id),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Pending approval not found in your agency")
        return row
