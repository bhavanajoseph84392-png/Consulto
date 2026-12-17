"""Lessons learned from AI corrections."""
import os
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

load_dotenv()

router = APIRouter(prefix="/lessons", tags=["Lessons"])


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage lessons")


class CorrectionIn(BaseModel):
    context_type: str
    ai_output: str
    corrected_output: str


class LessonIn(BaseModel):
    correction_id: UUID
    description: str
    reason: str | None = None
    draft_type: str | None = None


@router.post("/corrections")
def create_correction(body: CorrectionIn = Body(...), current_user: dict = Depends(get_current_user)):
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can record corrections")
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.ai_corrections (agency_id, context_type, ai_output, corrected_output, corrected_by)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING id, agency_id, context_type, ai_output, corrected_output, corrected_by, created_at
            """,
            (agency_id, body.context_type, body.ai_output, body.corrected_output, current_user["id"]),
        )
        return cur.fetchone()


@router.post("/")
def create_lesson(body: LessonIn = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.ai_corrections WHERE id = %s AND agency_id = %s", (body.correction_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Correction not found in your agency")
        cur.execute(
            """
            INSERT INTO public.lessons (agency_id, description, reason, draft_type, correction_id, created_by, status)
            VALUES (%s,%s,%s,%s,%s,%s,'active')
            RETURNING id, agency_id, description, reason, draft_type, correction_id, created_by, status, created_at
            """,
            (agency_id, body.description, body.reason, body.draft_type, body.correction_id, current_user["id"]),
        )
        return cur.fetchone()


@router.post("/from-correction/{correction_id}")
def lesson_from_correction(correction_id: UUID, current_user: dict = Depends(get_current_user)):
    """Turn a stored correction into a lesson automatically."""
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, context_type, ai_output, corrected_output FROM public.ai_corrections WHERE id = %s AND agency_id = %s",
            (correction_id, agency_id),
        )
        corr = cur.fetchone()
        if corr is None:
            raise HTTPException(status_code=404, detail="Correction not found in your agency")
        cur.execute(
            """
            SELECT id, agency_id, description, reason, draft_type, correction_id, created_by, status, created_at
            FROM public.lessons
            WHERE agency_id = %s AND correction_id = %s
            ORDER BY created_at LIMIT 1
            """,
            (agency_id, correction_id),
        )
        existing = cur.fetchone()
        if existing:
            return existing
        cur.execute(
            """
            INSERT INTO public.lessons (agency_id, description, reason, draft_type, correction_id, created_by, status)
            VALUES (%s,%s,%s,%s,%s,%s,'active')
            RETURNING id, agency_id, description, reason, draft_type, correction_id, created_by, status, created_at
            """,
            (
                agency_id,
                f"Prefer the corrected output for {corr['context_type']}.",
                f"AI said: {corr['ai_output'][:500]} | Team corrected to: {corr['corrected_output'][:500]}",
                corr["context_type"],
                correction_id,
                current_user["id"],
            ),
        )
        return cur.fetchone()


@router.get("/")
def list_lessons(current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, description, reason, draft_type, correction_id, status, created_at FROM public.lessons WHERE agency_id = %s ORDER BY created_at DESC",
            (agency_id,),
        )
        return {"lessons": cur.fetchall()}
