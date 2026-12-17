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
from app.db import connect_api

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
    with connect_api(current_user) as conn, conn.cursor() as cur:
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
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, lead_id, calendar_event_id, title, starts_at, created_at FROM public.meetings WHERE agency_id = %s ORDER BY starts_at DESC",
            (agency_id,),
        )
        return {"meetings": cur.fetchall()}


@router.post("/{meeting_id}/transcripts")
def ingest_transcript(meeting_id: UUID, body: TranscriptIngest = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin_or_sales(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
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
    with connect_api(current_user) as conn, conn.cursor() as cur:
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


from datetime import datetime, timezone
from difflib import SequenceMatcher
import re


class MeetingMatchIn(BaseModel):
    title: str
    starts_at: datetime


@router.post("/match")
def match_meeting_to_recording(body: MeetingMatchIn = Body(...), current_user: dict = Depends(get_current_user)):
    """C2: Match a calendar meeting to a recording by time (<=30m) and fuzzy title (>=0.6)."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, title, starts_at FROM public.meetings WHERE agency_id = %s",
            (agency_id,),
        )
        rows = cur.fetchall()
    best = None
    best_score = 0.0
    for r in rows:
        m_time = r["starts_at"]
        if m_time is None:
            continue
        diff_mins = abs((m_time - body.starts_at).total_seconds()) / 60.0
        score = SequenceMatcher(None, r["title"].lower(), body.title.lower()).ratio()
        if diff_mins <= 30 and score >= 0.6 and score > best_score:
            best = r
            best_score = score
    return {"matched": best is not None, "meeting": best, "score": round(best_score, 2)}


def chunk_transcript(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """C9: Split long transcript into overlapping chunks in order."""
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(text):
        chunks.append(text[start : start + chunk_size])
        start += step
    return chunks


def extract_points(raw_text: str) -> tuple[list[dict], bool]:
    """C3/C7: Extract points from transcript lines; flag missing speaker names."""
    points = []
    missing_speaker = False
    for line in raw_text.splitlines():
        ln = line.strip()
        if not ln:
            continue
        if ":" in ln:
            speaker, content = ln.split(":", 1)
            if speaker.strip().lower() in ("speaker 1", "speaker 2", "unknown", ""):
                missing_speaker = True
        else:
            missing_speaker = True
            content = ln
        points.append({"text": content.strip(), "raw": ln})
    return points, missing_speaker


def merge_transcript_points(transcripts: list[dict]) -> dict:
    """C4/C5/C6/C8: Merge 1 or 2 transcripts, keep unique points, and detect budget clashes."""
    merged: list[dict] = []
    budgets: list[dict] = []
    missing_speaker = False
    for t in transcripts:
        pts, miss = extract_points(t["raw_text"])
        if miss:
            missing_speaker = True
        for p in pts:
            nums = re.findall(r"\$?\d[\d,]*(?:\.\d+)?", p["text"])
            if any(k in p["text"].lower() for k in ("budget", "$", "price", "cost")) and nums:
                budgets.append({"source": t["source"], "value": nums[0], "text": p["text"]})
            is_dup = False
            for existing in merged:
                sim = SequenceMatcher(None, existing["text"].lower(), p["text"].lower()).ratio()
                existing_nums = re.findall(r"\$?\d[\d,]*(?:\.\d+)?", existing["text"])
                if sim >= 0.85 and existing_nums == nums:
                    is_dup = True
                    break
            if not is_dup:
                merged.append({"source": t["source"], "text": p["text"]})
    clash = len({b["value"] for b in budgets}) > 1
    return {
        "points": merged,
        "budget_clash": clash,
        "budget_status": "Pending Confirmation" if clash else "ok",
        "budget_sources": budgets if clash else [],
        "missing_speaker_flag": missing_speaker,
    }


def filter_hallucinated_points(proposed_points: list[str], source_text: str) -> dict:
    """C10: Reject AI points not grounded in the source transcript."""
    src_words = set(re.findall(r"\w{4,}", source_text.lower()))
    accepted = []
    rejected = []
    for pt in proposed_points:
        pt_words = set(re.findall(r"\w{4,}", pt.lower()))
        if pt_words and len(pt_words & src_words) / len(pt_words) >= 0.5:
            accepted.append(pt)
        else:
            rejected.append(pt)
    return {"accepted": accepted, "rejected_for_review": rejected}


@router.post("/{meeting_id}/process")
def process_meeting_transcripts(meeting_id: UUID, current_user: dict = Depends(get_current_user)):
    """C3-C8: Process 1 or 2 transcripts for a meeting into merged points and clash flags."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.meetings WHERE id = %s AND agency_id = %s", (meeting_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Meeting not found in your agency")
        cur.execute(
            "SELECT source, raw_text FROM public.transcripts WHERE meeting_id = %s ORDER BY starts_at NULLS LAST",
            (meeting_id,),
        )
        rows = cur.fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="No transcripts found for this meeting")
    return merge_transcript_points(rows)
