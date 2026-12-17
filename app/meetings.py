"""Transcript ingestion for Zoom/Fathom. Stores raw transcript text; no AI summary."""
import os
from typing import Literal
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/meetings", tags=["Meetings"])


def require_admin_or_sales(user: dict):
    if user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can manage meetings")


class MeetingCreate(BaseModel):
    lead_id: UUID | None = None
    calendar_event_id: str | None = None
    title: str | None = None
    starts_at: str  # ISO timestamp


class TranscriptIngest(BaseModel):
    source: Literal["zoom", "fathom"]
    external_id: str | None = None
    starts_at: str | None = None
    raw_text: str


@router.post("/")
def create_meeting(meeting: MeetingCreate = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin_or_sales(current_user)
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        if meeting.lead_id:
            cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (meeting.lead_id, agency_id))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Lead not found in your agency")
        cur.execute(
            """
            INSERT INTO public.meetings (agency_id, lead_id, calendar_event_id, title, starts_at)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, agency_id, lead_id, calendar_event_id, title, starts_at
            """,
            (agency_id, meeting.lead_id, meeting.calendar_event_id, meeting.title, meeting.starts_at),
        )
        return cur.fetchone()


@router.get("/")
def list_meetings(current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, lead_id, calendar_event_id, title, starts_at, created_at FROM public.meetings WHERE agency_id = %s ORDER BY starts_at DESC",
            (agency_id,),
        )
        return {"meetings": cur.fetchall()}


@router.post("/{meeting_id}/transcripts")
def ingest_transcript(meeting_id: UUID, body: TranscriptIngest = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin_or_sales(current_user)
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.meetings WHERE id = %s AND agency_id = %s", (meeting_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Meeting not found in your agency")
        cur.execute(
            """
            INSERT INTO public.transcripts (meeting_id, source, external_id, starts_at, raw_text)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (meeting_id, source, external_id) DO UPDATE SET raw_text = EXCLUDED.raw_text, starts_at = EXCLUDED.starts_at
            RETURNING id, meeting_id, source, external_id, starts_at
            """,
            (meeting_id, body.source, body.external_id, body.starts_at, body.raw_text),
        )
        return cur.fetchone()


@router.get("/{meeting_id}/transcripts")
def list_transcripts(meeting_id: UUID, current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.meetings WHERE id = %s AND agency_id = %s", (meeting_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Meeting not found in your agency")
        cur.execute(
            """
            SELECT t.id, t.meeting_id, t.source, t.external_id, t.starts_at
            FROM public.transcripts t
            JOIN public.meetings m ON m.id = t.meeting_id
            WHERE t.meeting_id = %s AND m.agency_id = %s
            ORDER BY t.starts_at NULLS LAST
            """,
            (meeting_id, agency_id),
        )
        return {"transcripts": cur.fetchall()}
