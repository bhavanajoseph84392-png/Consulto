"""Scope-of-work drafting from meeting transcripts (no AI). Stores section drafts for team approval."""
import os
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/scope", tags=["Scope of work"])


def require_sales_or_admin(user: dict):
    if user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can manage scope")


SECTIONS = ["overview", "client_requirements", "out_of_scope", "open_questions", "budget", "timeline"]


class ScopeDraft(BaseModel):
    lead_id: UUID
    meeting_id: UUID | None = None


def _draft_from_text(text: str) -> dict[str, str]:
    # shortcut: keyword/line heuristic, not AI. Upgrade to LLM when an approved prompt + key are configured.
    lower = text.lower()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    budget = next((ln for ln in lines if any(k in ln.lower() for k in ["budget", "$", "price", "cost"])), "")
    timeline = next((ln for ln in lines if any(k in ln.lower() for k in ["timeline", "deadline", "week", "month", "launch"])), "")
    reqs = [ln for ln in lines if any(k in ln.lower() for k in ["need", "want", "feature", "build", "require"])]
    return {
        "overview": (lines[0][:500] if lines else "Draft scope from meeting transcript."),
        "client_requirements": "\n".join(reqs[:20]) or "To be confirmed from transcript.",
        "out_of_scope": "To be confirmed.",
        "open_questions": "Confirm scope, budget and timeline with the client.",
        "budget": budget or "To be confirmed.",
        "timeline": timeline or "To be confirmed.",
    }


@router.post("/draft")
def draft_scope(body: ScopeDraft = Body(...), current_user: dict = Depends(get_current_user)):
    """Create draft scope sections from a meeting's transcripts. Does not mark as approved."""
    require_sales_or_admin(current_user)
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (body.lead_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")
        if body.meeting_id:
            cur.execute("SELECT 1 FROM public.meetings WHERE id = %s AND agency_id = %s", (body.meeting_id, agency_id))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Meeting not found in your agency")
            cur.execute("SELECT raw_text FROM public.transcripts WHERE meeting_id = %s ORDER BY starts_at NULLS LAST", (body.meeting_id,))
            text = "\n".join((r["raw_text"] or "") for r in cur.fetchall())
        else:
            # fallback: latest meeting for this lead
            cur.execute("SELECT id FROM public.meetings WHERE agency_id = %s AND lead_id = %s ORDER BY starts_at DESC LIMIT 1", (agency_id, body.lead_id))
            m = cur.fetchone()
            if m is None:
                raise HTTPException(status_code=404, detail="No meeting found for this lead")
            body.meeting_id = m["id"]
            cur.execute("SELECT raw_text FROM public.transcripts WHERE meeting_id = %s ORDER BY starts_at NULLS LAST", (body.meeting_id,))
            text = "\n".join((r["raw_text"] or "") for r in cur.fetchall())
        if not text.strip():
            raise HTTPException(status_code=400, detail="No transcript text found for this meeting")
        draft = _draft_from_text(text)
        rows = []
        for section in SECTIONS:
            cur.execute(
                """
                INSERT INTO public.scope_of_work (lead_id, meeting_id, section, content, edited_by)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, lead_id, meeting_id, section, content, updated_at
                """,
                (body.lead_id, body.meeting_id, section, draft[section], current_user["id"]),
            )
            rows.append(cur.fetchone())
    return {"lead_id": body.lead_id, "meeting_id": body.meeting_id, "sections": rows, "status": "draft"}


@router.get("/{lead_id}")
def get_scope(lead_id: UUID, current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (lead_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")
        cur.execute(
            "SELECT id, lead_id, meeting_id, section, content, edited_by, updated_at FROM public.scope_of_work WHERE lead_id = %s ORDER BY updated_at DESC",
            (lead_id,),
        )
        return {"lead_id": str(lead_id), "sections": cur.fetchall()}
