import os

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user

router = APIRouter(prefix="/replies", tags=["replies"])


def get_conn():
    return psycopg.connect(os.environ["DATABASE_URL"])


class ReplyReceived(BaseModel):
    email: str


@router.post("/")
def reply_received(body: ReplyReceived, current_user: dict = Depends(get_current_user)):
    with get_conn() as conn, conn.cursor() as cur:
        # Find the lead by email, only inside the user's agency.
        cur.execute(
            """
            SELECT id FROM public.leads
            WHERE agency_id = %s AND lower(email) = lower(%s)
            """,
            (current_user["agency_id"], body.email),
        )
        lead = cur.fetchone()
        if lead is None:
            raise HTTPException(status_code=404, detail="No lead with this email in your agency")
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
            (current_user["agency_id"], lead_id),
        )
        cancelled_ids = [row[0] for row in cur.fetchall()]

    return {
        "lead_id": lead_id,
        "cancelled_count": len(cancelled_ids),
        "cancelled_ids": cancelled_ids,
    }