import os

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_current_user

router = APIRouter(prefix="/follow-up-sender", tags=["follow-up-sender"])


def get_conn():
    return psycopg.connect(os.environ["DATABASE_URL"])


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can run the follow-up sender")
    return current_user


def send_email_stub(to_email: str, subject: str, body: str) -> None:
   
    print(f"[STUB EMAIL] to={to_email} subject={subject!r} body={body!r}")


@router.post("/run-due/")
def run_due_follow_ups(current_user: dict = Depends(require_admin)):
    agency_id = current_user["agency_id"]
    sent_ids = []
    skipped = []

    with get_conn() as conn, conn.cursor() as cur:
        # Skip follow-ups that are not scheduled or not due yet, and skip
        # any lead whose email is on the Do Not Email list.
        cur.execute(
            """
            SELECT f.id, f.days_after, l.email
            FROM public.follow_ups AS f
            JOIN public.leads AS l ON l.id = f.lead_id
            WHERE l.agency_id = %s
              AND f.status = 'scheduled'
              AND f.due_at <= now()
              AND NOT EXISTS (
                SELECT 1 FROM public.do_not_email AS d
                WHERE d.agency_id = l.agency_id
                  AND d.email = lower(l.email)
              )
            ORDER BY f.due_at
            """,
            (agency_id,),
        )
        due = cur.fetchall()

        for follow_up_id, days_after, email in due:
            cur.execute(
                """
                SELECT name, body FROM public.follow_up_templates
                WHERE agency_id = %s AND day_offset = %s AND active = true
                LIMIT 1
                """,
                (agency_id, days_after),
            )
            template = cur.fetchone()
            if template is None:
                skipped.append({"follow_up_id": follow_up_id, "reason": "no active template"})
                continue

            send_email_stub(email, template[0], template[1])
            cur.execute(
                "UPDATE public.follow_ups SET status = 'sent' WHERE id = %s",
                (follow_up_id,),
            )
            sent_ids.append(follow_up_id)

    return {"sent_count": len(sent_ids), "sent_ids": sent_ids, "skipped": skipped}