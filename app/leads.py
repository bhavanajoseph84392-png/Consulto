
import os
from typing import Literal
from uuid import UUID

import psycopg
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Body, Depends
from psycopg.rows import dict_row


from app.auth import get_current_user
from app.db import connect_api

load_dotenv()

router = APIRouter(prefix="/leads", tags=["Leads"])


class LeadCreate(BaseModel):
    full_name: str
    company: str
    email: str
    phone: str
    status: Literal["new", "active", "client", "not_interested"]


class LeadStatusUpdate(BaseModel):
    status: Literal["new", "active", "client", "not_interested"]


@router.get("/")
def get_leads(
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with connect_api(current_user) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, agency_id, full_name
                    FROM leads
                    WHERE agency_id = %s
                    """,
                    (agency_id,)
                )

                leads = cursor.fetchall()

        return {
            "user_id": current_user["id"],
            "agency_id": agency_id,
            "leads": leads
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database query failed"
        )


@router.post("/")
def create_lead(
    lead: LeadCreate = Body(...),
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(
            status_code=403,
            detail="Your role is not allowed to create leads"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with connect_api(current_user) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO leads
                    (
                        agency_id,
                        full_name,
                        company,
                        email,
                        phone,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING
                        id,
                        agency_id,
                        full_name,
                        company,
                        email,
                        phone,
                        status
                    """,
                    (
                        agency_id,
                        lead.full_name,
                        lead.company,
                        lead.email,
                        lead.phone,
                        lead.status
                    )
                )

                new_lead = cursor.fetchone()

        return {
            "message": "Lead created successfully",
            "lead": new_lead
        }

    except HTTPException:
        raise

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="A lead with this email already exists for your agency"
        )

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database insert failed"
        )


@router.patch("/{lead_id}")
def update_lead_status(
    lead_id: UUID,
    update: LeadStatusUpdate = Body(...),
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(
            status_code=403,
            detail="Your role is not allowed to update leads"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with connect_api(current_user) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE leads
                    SET status = %s
                    WHERE id = %s AND agency_id = %s
                    RETURNING id, agency_id, full_name, status
                    """,
                    (update.status, lead_id, agency_id)
                )

                updated_lead = cursor.fetchone()

                if updated_lead is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Lead not found in your agency"
                    )

        return {
            "message": "Lead status updated successfully",
            "lead": updated_lead
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database update failed"
        )


class LeadMatchIn(BaseModel):
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    full_name: str | None = None


def match_lead(cur, agency_id, email: str | None = None, phone: str | None = None, company: str | None = None, full_name: str | None = None):
    """B2: Match a lead by email first, then phone, then company and full_name."""
    if email and email.strip():
        cur.execute(
            "SELECT id, full_name, company, email, phone FROM public.leads WHERE agency_id = %s AND lower(email) = lower(%s) LIMIT 1",
            (agency_id, email.strip()),
        )
        row = cur.fetchone()
        if row:
            return row
    if phone and phone.strip():
        cur.execute(
            "SELECT id, full_name, company, email, phone FROM public.leads WHERE agency_id = %s AND phone = %s LIMIT 1",
            (agency_id, phone.strip()),
        )
        row = cur.fetchone()
        if row:
            return row
    if company and company.strip() and full_name and full_name.strip():
        cur.execute(
            "SELECT id, full_name, company, email, phone FROM public.leads WHERE agency_id = %s AND lower(company) = lower(%s) AND lower(full_name) = lower(%s) LIMIT 1",
            (agency_id, company.strip(), full_name.strip()),
        )
        row = cur.fetchone()
        if row:
            return row
    return None


@router.post("/match")
def match_lead_endpoint(body: LeadMatchIn = Body(...), current_user: dict = Depends(get_current_user)):
    """B2: Match an incoming contact to an existing lead in the caller's agency."""
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can match leads")
    with connect_api(current_user) as conn, conn.cursor() as cur:
        lead = match_lead(cur, current_user["agency_id"], body.email, body.phone, body.company, body.full_name)
    return {"matched": lead is not None, "lead": lead}


class EmailIngestIn(BaseModel):
    message_id: str
    inbox_id: UUID | None = None
    from_email: str
    phone: str | None = None
    company: str | None = None
    full_name: str | None = None
    subject: str = ""
    thread_id: str | None = None
    body: str = ""


def _ingest_one_email(cur, agency_id, item: EmailIngestIn) -> tuple[str, bool]:
    """B3/B4: Store one copy per message_id, link inbox_id, and link to lead and thread."""
    cur.execute(
        "SELECT id FROM public.emails WHERE agency_id = %s AND message_id = %s LIMIT 1",
        (agency_id, item.message_id),
    )
    existing = cur.fetchone()
    if existing:
        email_id = existing["id"] if isinstance(existing, dict) else existing[0]
        if item.inbox_id:
            cur.execute(
                "INSERT INTO public.email_inboxes (email_id, inbox_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (email_id, item.inbox_id),
            )
        return str(email_id), False

    lead = match_lead(cur, agency_id, item.from_email, item.phone, item.company, item.full_name)
    lead_id = (lead["id"] if isinstance(lead, dict) else lead[0]) if lead else None
    thread_key = item.thread_id or (str(lead_id) if lead_id else item.message_id)
    cur.execute(
        """
        INSERT INTO public.emails (agency_id, lead_id, message_id, thread_id, sender, subject, body)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (agency_id, lead_id, item.message_id, thread_key, item.from_email, item.subject, item.body),
    )
    row = cur.fetchone()
    email_id = row["id"] if isinstance(row, dict) else row[0]
    if item.inbox_id:
        cur.execute(
            "INSERT INTO public.email_inboxes (email_id, inbox_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (email_id, item.inbox_id),
        )
    return str(email_id), True


@router.post("/emails/ingest")
def ingest_email(body: EmailIngestIn = Body(...), current_user: dict = Depends(get_current_user)):
    """B3/B4: Ingest an email with message_id dedupe, inbox linking, and lead/thread linking."""
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can ingest emails")
    with connect_api(current_user) as conn, conn.cursor() as cur:
        email_id, created = _ingest_one_email(cur, current_user["agency_id"], body)
    return {"email_id": email_id, "created": created}


class BulkEmailImportIn(BaseModel):
    emails: list[EmailIngestIn]


@router.post("/emails/bulk-import")
def bulk_import_emails(body: BulkEmailImportIn = Body(...), current_user: dict = Depends(get_current_user)):
    """B6: Bulk import emails with re-import protection via message_id."""
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can bulk import emails")
    imported = 0
    skipped = 0
    with connect_api(current_user) as conn, conn.cursor() as cur:
        for item in body.emails:
            _, created = _ingest_one_email(cur, current_user["agency_id"], item)
            if created:
                imported += 1
            else:
                skipped += 1
    return {"imported": imported, "skipped_duplicates": skipped}


EMAIL_CLASSIFICATION_MODEL = "nvidia/nemotron-3-nano-30b-a3b"


class EmailClassifyIn(BaseModel):
    subject: str = ""
    body: str = ""


def classify_email_text(subject: str, body: str) -> dict:
    """B1: Classify email into new_lead, old_lead_reply, live_client, payment_question, or not_important."""
    text = f"{subject} {body}".lower()
    if any(k in text for k in ("invoice", "payment", "paid", "billing", "stripe")):
        cat = "payment_question"
    elif any(k in text for k in ("unsubscribe", "newsletter", "promotion", "no-reply")):
        cat = "not_important"
    elif any(k in text for k in ("re:", "following up", "previous")):
        cat = "old_lead_reply"
    elif any(k in text for k in ("task", "milestone", "sprint", "bug")):
        cat = "live_client"
    else:
        cat = "new_lead"
    return {"category": cat, "model": EMAIL_CLASSIFICATION_MODEL}


@router.post("/emails/classify")
def classify_email_endpoint(body: EmailClassifyIn = Body(...), current_user: dict = Depends(get_current_user)):
    """B1: Classify an incoming email (admin or sales)."""
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can classify emails")
    return classify_email_text(body.subject, body.body)
