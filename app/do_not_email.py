import os

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

router = APIRouter(prefix="/do-not-email", tags=["do-not-email"])


def get_conn(current_user):
    return connect_api(current_user)


def require_sales_or_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can add Do Not Email")
    return current_user


class DoNotEmailCreate(BaseModel):
    email: str


@router.post("/")
def add_do_not_email(body: DoNotEmailCreate, current_user: dict = Depends(require_sales_or_admin)):
    agency_id = current_user["agency_id"]
    email = body.email.strip().lower()

    with get_conn(current_user) as conn, conn.cursor() as cur:
        
        cur.execute(
            """
            INSERT INTO public.do_not_email (agency_id, email)
            VALUES (%s, %s)
            ON CONFLICT (agency_id, email) DO NOTHING
            """,
            (agency_id, email),
        )
        
        cur.execute(
            """
            UPDATE public.follow_ups AS f
            SET status = 'cancelled', cancelled_reason = 'client_asked_to_stop'
            FROM public.leads AS l
            WHERE f.lead_id = l.id
              AND l.agency_id = %s
              AND lower(l.email) = %s
              AND f.status = 'scheduled'
            RETURNING f.id
            """,
            (agency_id, email),
        )
        cancelled_ids = [row[0] for row in cur.fetchall()]

    return {"email": email, "cancelled_count": len(cancelled_ids), "cancelled_ids": cancelled_ids}