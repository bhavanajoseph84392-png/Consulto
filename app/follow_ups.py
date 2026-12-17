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
    follow_up_type: Literal["proposal", "invoice"] = "proposal"
    now_override: Optional[datetime] = None


@router.post("/")
def create_follow_up(body: FollowUpCreate, current_user: dict = Depends(require_sales_or_admin)):
    now = body.now_override or datetime.now(timezone.utc)  # I9: test clock or real time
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

    res = dict(zip(columns, row))
    res["follow_up_type"] = body.follow_up_type
    return res


@router.get("/due")
def list_due_follow_ups(
    now_override: Optional[datetime] = None,
    current_user: dict = Depends(require_sales_or_admin),
):
    """I8/I9: Return all scheduled follow-ups due at now_override (or now), including missed downtime rows."""
    check_at = now_override or datetime.now(timezone.utc)
    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT f.id, f.lead_id, f.due_at, f.days_after, f.status
            FROM public.follow_ups f
            JOIN public.leads l ON l.id = f.lead_id
            WHERE l.agency_id = %s AND f.status = 'scheduled' AND f.due_at <= %s
            ORDER BY f.due_at ASC
            """,
            (current_user["agency_id"], check_at),
        )
        rows = cur.fetchall()
        columns = [col.name for col in cur.description]
    return {"due": [dict(zip(columns, r)) for r in rows], "checked_at": check_at}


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