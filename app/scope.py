"""Scope-of-work drafting from meeting transcripts (no AI). Stores section drafts for team approval."""
import os
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.approvals import has_approved
from app.auth import get_current_user
from app.db import connect_api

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
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (body.lead_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")
        if body.meeting_id:
            cur.execute("SELECT 1 FROM public.meetings WHERE id = %s AND agency_id = %s", (body.meeting_id, agency_id))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Meeting not found in your agency")
            cur.execute(
                """
                SELECT t.raw_text FROM public.transcripts t
                JOIN public.meetings m ON m.id = t.meeting_id
                WHERE t.meeting_id = %s AND m.agency_id = %s
                ORDER BY t.starts_at NULLS LAST
                """,
                (body.meeting_id, agency_id),
            )
            text = "\n".join((r["raw_text"] or "") for r in cur.fetchall())
        else:
            # fallback: latest meeting for this lead
            cur.execute("SELECT id FROM public.meetings WHERE agency_id = %s AND lead_id = %s ORDER BY starts_at DESC LIMIT 1", (agency_id, body.lead_id))
            m = cur.fetchone()
            if m is None:
                raise HTTPException(status_code=404, detail="No meeting found for this lead")
            body.meeting_id = m["id"]
            cur.execute(
                """
                SELECT t.raw_text FROM public.transcripts t
                JOIN public.meetings m ON m.id = t.meeting_id
                WHERE t.meeting_id = %s AND m.agency_id = %s
                ORDER BY t.starts_at NULLS LAST
                """,
                (body.meeting_id, agency_id),
            )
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
def get_scope(lead_id: UUID, final: bool = False, current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.lead_id, s.meeting_id, s.section, s.content, s.edited_by, s.updated_at
            FROM public.scope_of_work s
            JOIN public.leads l ON l.id = s.lead_id
            WHERE s.lead_id = %s AND l.agency_id = %s
            ORDER BY s.updated_at DESC
            """,
            (lead_id, agency_id),
        )
        sections = cur.fetchall()
        if not sections:
            cur.execute("SELECT 1 FROM public.leads WHERE id = %s AND agency_id = %s", (lead_id, agency_id))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Lead not found in your agency")
        for s in sections:
            s["approved"] = has_approved(cur, agency_id, "scope", s["id"])
        all_approved = bool(sections) and all(s["approved"] for s in sections)
    if final and not all_approved:
        raise HTTPException(status_code=403, detail="Scope is not approved; cannot be used as final")
    return {"lead_id": str(lead_id), "status": "approved" if all_approved else "draft", "sections": sections}


import json as _json
from typing import Literal


class ClashCheckIn(BaseModel):
    meeting_text: str
    email_text: str


@router.post("/{lead_id}/clashes")
def detect_scope_clashes(lead_id: UUID, body: ClashCheckIn = Body(...), current_user: dict = Depends(get_current_user)):
    """D2: Show meeting vs email clash with sources and Pending Confirmation."""
    require_sales_or_admin(current_user)
    m_nums = [w for w in body.meeting_text.split() if any(c.isdigit() for c in w)]
    e_nums = [w for w in body.email_text.split() if any(c.isdigit() for c in w)]
    clash = bool(m_nums and e_nums and set(m_nums) != set(e_nums))
    return {
        "lead_id": lead_id,
        "clash": clash,
        "status": "Pending Confirmation" if clash else "ok",
        "meeting_source": body.meeting_text,
        "email_source": body.email_text,
    }


@router.post("/{lead_id}/not-included-and-questions")
def generate_not_included_and_questions(lead_id: UUID, text: str = Body(..., embed=True), current_user: dict = Depends(get_current_user)):
    """D3: Generate out_of_scope (not included) and open_questions from text."""
    require_sales_or_admin(current_user)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    not_included = [ln for ln in lines if any(k in ln.lower() for k in ("not included", "out of scope", "exclude"))]
    open_q = [ln for ln in lines if "?" in ln or "tbd" in ln.lower() or "confirm" in ln.lower()]
    return {"lead_id": lead_id, "out_of_scope": not_included, "open_questions": open_q}


class ScopeLockIn(BaseModel):
    lock_type: Literal["sales", "tech"]


@router.post("/{lead_id}/lock")
def lock_scope(lead_id: UUID, body: ScopeLockIn = Body(...), current_user: dict = Depends(get_current_user)):
    """D5: Separate Sales lock and Tech lock; read-only when both locks are on."""
    agency_id = current_user["agency_id"]
    col = "sales_locked" if body.lock_type == "sales" else "tech_locked"
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            f"""
            INSERT INTO public.scope_locks (lead_id, agency_id, {col})
            VALUES (%s, %s, true)
            ON CONFLICT (lead_id) DO UPDATE SET {col} = true, updated_at = now()
            RETURNING lead_id, sales_locked, tech_locked, version_number
            """,
            (lead_id, agency_id),
        )
        row = cur.fetchone()
    row["read_only"] = bool(row["sales_locked"] and row["tech_locked"])
    return row


class ScopeEditIn(BaseModel):
    sections: dict[str, str]
    expected_version: int


SCOPE_SECTION_ROLES: dict[str, set[str]] = {
    "overview": {"admin", "sales"},
    "client_requirements": {"admin", "sales"},
    "out_of_scope": {"admin", "sales", "tech"},
    "open_questions": {"admin", "sales", "tech"},
    "budget": {"admin", "project_manager"},
    "timeline": {"admin", "project_manager"},
}


def can_edit_scope_section(role: str, section: str) -> bool:
    """A1/D1: Enforce per-section role permissions for Scope of Work."""
    allowed = SCOPE_SECTION_ROLES.get(section)
    return allowed is not None and role in allowed


@router.put("/{lead_id}/edit")
def edit_scope_versioned(lead_id: UUID, body: ScopeEditIn = Body(...), current_user: dict = Depends(get_current_user)):
    """D5-D8: Enforce locks, optimistic 409 conflict check, version history, and human confirmation."""
    for section in body.sections:
        if not can_edit_scope_section(current_user["role"], section):
            raise HTTPException(status_code=403, detail=f"Role {current_user['role']} cannot edit section {section}")
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT sales_locked, tech_locked, version_number FROM public.scope_locks WHERE lead_id = %s AND agency_id = %s",
            (lead_id, agency_id),
        )
        lock = cur.fetchone()
        if lock and lock["sales_locked"] and lock["tech_locked"]:
            raise HTTPException(status_code=409, detail="Scope is locked by both Sales and Tech; start a new version")
        current_ver = lock["version_number"] if lock else 1
        if body.expected_version != current_ver:
            raise HTTPException(status_code=409, detail=f"Version conflict: expected {body.expected_version}, current {current_ver}")
        new_ver = current_ver + 1
        cur.execute(
            """
            INSERT INTO public.scope_locks (lead_id, agency_id, sales_locked, tech_locked, version_number)
            VALUES (%s, %s, false, false, %s)
            ON CONFLICT (lead_id) DO UPDATE SET version_number = EXCLUDED.version_number, updated_at = now()
            """,
            (lead_id, agency_id, new_ver),
        )
        cur.execute(
            """
            INSERT INTO public.scope_versions (agency_id, lead_id, version_number, sections_json, edited_by)
            VALUES (%s, %s, %s, %s::jsonb, %s)
            RETURNING id, version_number, created_at
            """,
            (agency_id, lead_id, new_ver, _json.dumps(body.sections), current_user["id"]),
        )
        ver_row = cur.fetchone()
    return {"version_number": ver_row["version_number"], "needs_confirmation": True, "edited_by": current_user["id"]}


@router.post("/{lead_id}/new-version")
def start_new_scope_version(lead_id: UUID, current_user: dict = Depends(get_current_user)):
    """D6: Client change after both locks starts a new unlocked version."""
    require_sales_or_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE public.scope_locks
            SET sales_locked = false, tech_locked = false, version_number = version_number + 1, updated_at = now()
            WHERE lead_id = %s AND agency_id = %s
            RETURNING lead_id, sales_locked, tech_locked, version_number
            """,
            (lead_id, agency_id),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Scope lock not found")
    return row


@router.get("/{lead_id}/versions")
def list_scope_versions(lead_id: UUID, current_user: dict = Depends(get_current_user)):
    """D4: Return saved scope versions for comparison."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, version_number, sections_json, edited_by, created_at FROM public.scope_versions WHERE lead_id = %s AND agency_id = %s ORDER BY version_number ASC",
            (lead_id, agency_id),
        )
        return {"versions": cur.fetchall()}
