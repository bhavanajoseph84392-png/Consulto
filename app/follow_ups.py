import os
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

router = APIRouter(prefix="/follow-ups", tags=["follow-ups"])


def get_conn(current_user):
    return connect_api(current_user)


def require_sales_or_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can manage follow-ups")
    return current_user


class FollowUpCreate(BaseModel):
    lead_id: UUID
    days_after: Literal[1, 3, 5]


@router.post("/")
def create_follow_up(body: FollowUpCreate, current_user: dict = Depends(require_sales_or_admin)):
    now = datetime.now(timezone.utc)  # the moment the proposal goes out
    due_at = now + timedelta(days=body.days_after)

    with get_conn(current_user) as conn, conn.cursor() as cur:
        # follow_ups has no agency_id, so check the lead's agency instead.
        cur.execute(
            "SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s",
            (body.lead_id, current_user["agency_id"]),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")

        cur.execute(
            """
            INSERT INTO public.follow_ups
                (lead_id, proposal_sent_at, due_at, days_after, status)
            VALUES (%s, %s, %s, %s, 'scheduled')
            RETURNING id, lead_id, proposal_sent_at, due_at, days_after, status
            """,
            (body.lead_id, now, due_at, body.days_after),
        )
        row = cur.fetchone()
        columns = [col.name for col in cur.description]

    return dict(zip(columns, row))


@router.get("/")
def list_follow_ups(lead_id: Optional[UUID] = None, current_user: dict = Depends(require_sales_or_admin)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        # Join through leads so only this agency's follow-ups are returned.
        cur.execute(
            """
            SELECT f.id, f.lead_id, f.proposal_sent_at, f.due_at,
                   f.days_after, f.status, f.cancelled_reason
            FROM public.follow_ups f
            JOIN public.leads l ON l.id = f.lead_id
            WHERE l.agency_id = %s
              AND (%s::uuid IS NULL OR f.lead_id = %s::uuid)
            ORDER BY f.due_at
            """,
            (current_user["agency_id"], lead_id, lead_id),
        )
        rows = cur.fetchall()
        columns = [col.name for col in cur.description]

    return {"follow_ups": [dict(zip(columns, row)) for row in rows]}
class FollowUpStop(BaseModel):
    reason: Literal[
        "client_replied",
        "client_interested",
        "client_not_interested",
        "client_asked_to_stop",
        "lead_converted",
        "admin_stopped",
    ] = "client_replied"


@router.post("/stop/{lead_id}")
def stop_follow_ups(
    lead_id: UUID,
    body: FollowUpStop,
    current_user: dict = Depends(require_sales_or_admin),
):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s",
            (lead_id, current_user["agency_id"]),
        )
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")

        cur.execute(
            """
            UPDATE public.follow_ups AS f
            SET status = 'cancelled', cancelled_reason = %s
            FROM public.leads AS l
            WHERE f.lead_id = l.id
              AND l.agency_id = %s
              AND f.lead_id = %s
              AND f.status = 'scheduled'
            RETURNING f.id
            """,
            (body.reason, current_user["agency_id"], lead_id),
        )
        cancelled_ids = [row[0] for row in cur.fetchall()]

    return {"cancelled_count": len(cancelled_ids), "cancelled_ids": cancelled_ids}