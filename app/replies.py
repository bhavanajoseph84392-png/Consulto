from typing import Optional
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api
from app.reply_checker import fetch_replies_from

router = APIRouter(prefix="/replies", tags=["replies"])


def get_conn(current_user):
    return connect_api(current_user)


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can check the reply inbox")
    return current_user


class ReplyReceived(BaseModel):
    email: str
    lead_id: Optional[UUID] = None
    alternate_email: Optional[str] = None


def cancel_scheduled_for_email(cur, agency_id, email: str) -> dict | None:
    cur.execute(
        """
        SELECT id FROM public.leads
        WHERE agency_id = %s AND lower(email) = lower(%s)
        """,
        (agency_id, email),
    )
    lead = cur.fetchone()
    if lead is None:
        return None
    lead_id = lead[0]

    cur.execute(
        """
        UPDATE public.follow_ups AS f
        SET status = 'cancelled', cancelled_reason = 'client_replied'
        FROM public.leads AS l
        WHERE f.lead_id = l.id
          AND l.agency_id = %s
          AND f.lead_id = %s
          AND f.status = 'scheduled'
        RETURNING f.id
        """,
        (agency_id, lead_id),
    )
    cancelled_ids = [row[0] for row in cur.fetchall()]
    return {
        "lead_id": lead_id,
        "cancelled_count": len(cancelled_ids),
        "cancelled_ids": cancelled_ids,
    }


@router.post("/")
def reply_received(body: ReplyReceived, current_user: dict = Depends(get_current_user)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        if body.lead_id is not None:
            cur.execute(
                """
                UPDATE public.follow_ups AS f
                SET status = 'cancelled', cancelled_reason = 'client_replied'
                FROM public.leads AS l
                WHERE f.lead_id = l.id
                  AND l.agency_id = %s
                  AND f.lead_id = %s
                  AND f.status = 'scheduled'
                RETURNING f.id
                """,
                (current_user["agency_id"], body.lead_id),
            )
            cancelled_ids = [row["id"] if isinstance(row, dict) else row[0] for row in cur.fetchall()]
            return {"lead_id": body.lead_id, "cancelled_count": len(cancelled_ids), "cancelled_ids": cancelled_ids}
        result = cancel_scheduled_for_email(cur, current_user["agency_id"], body.email)
    if result is None:
        raise HTTPException(status_code=404, detail="No lead with this email in your agency")
    return result


@router.post("/check-inbox/")
def check_inbox(current_user: dict = Depends(require_admin)):
    agency_id = current_user["agency_id"]

    with get_conn(current_user) as conn, conn.cursor() as cur:
        # Only leads that still have a scheduled follow-up need checking.
        cur.execute(
            """
            SELECT DISTINCT lower(l.email)
            FROM public.follow_ups AS f
            JOIN public.leads AS l ON l.id = f.lead_id
            WHERE l.agency_id = %s AND f.status = 'scheduled'
            """,
            (agency_id,),
        )
        addresses = {row[0] for row in cur.fetchall()}

        if not addresses:
            return {"checked": 0, "replies_found": 0, "cancelled": []}

        replies = fetch_replies_from(addresses)

        cancelled = []
        for addr in {r["from_email"] for r in replies}:
            result = cancel_scheduled_for_email(cur, agency_id, addr)
            if result and result["cancelled_count"]:
                cancelled.append({"email": addr, **result})

    return {
        "checked": len(addresses),
        "replies_found": len(replies),
        "cancelled": cancelled,
    }