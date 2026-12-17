"""Lessons learned from AI corrections."""
from difflib import SequenceMatcher, ndiff
import re
from uuid import UUID

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body, Query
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


def should_save_lesson(
    ai_output: str,
    corrected_output: str,
    reason: str | None = None,
    client_specific: bool = False,
) -> tuple[bool, str]:
    """H2: Ignore no-op or spelling-only edits unless a reason is given or client_specific is true."""
    a = re.sub(r"\s+", " ", ai_output.strip())
    b = re.sub(r"\s+", " ", corrected_output.strip())
    if a == b:
        return False, "no_change"
    if client_specific:
        return True, "client_specific"
    if not reason:
        words_a = re.findall(r"\w+", a.lower())
        words_b = re.findall(r"\w+", b.lower())
        if len(words_a) == len(words_b) and SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.9:
            return False, "spelling_only"
    return True, "meaningful_edit"


def edit_rate(ai_output: str, corrected_output: str) -> float:
    """H5: Return changed_words / total_words of corrected_output, rounded to 2 decimals."""
    changed = [
        line for line in ndiff(ai_output.split(), corrected_output.split())
        if line.startswith(("- ", "+ "))
    ]
    total = len(corrected_output.split())
    return round(len(changed) / total, 2) if total > 0 else 0.0


def select_relevant_lessons(lessons: list[dict], draft_type: str | None = None, limit: int = 10) -> list[dict]:
    """H3/H4: Filter active lessons, rank by draft_type match then recency, and cap at limit."""
    active = [row for row in lessons if row.get("status") == "active"]
    if draft_type:
        active.sort(key=lambda r: (r.get("draft_type") == draft_type, str(r.get("created_at", ""))), reverse=True)
    else:
        active.sort(key=lambda r: str(r.get("created_at", "")), reverse=True)
    return active[: max(1, min(limit, 50))]


@router.post("/evaluate-correction/{correction_id}")
def evaluate_correction(
    correction_id: UUID,
    reason: str | None = None,
    client_specific: bool = False,
    client_name: str | None = None,
    current_user: dict = Depends(get_current_user),
):
    """H2: Check whether a stored correction should become a lesson."""
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, ai_output, corrected_output FROM public.ai_corrections WHERE id = %s AND agency_id = %s",
            (correction_id, agency_id),
        )
        corr = cur.fetchone()
        if corr is None:
            raise HTTPException(status_code=404, detail="Correction not found in your agency")
    save, code = should_save_lesson(corr["ai_output"], corr["corrected_output"], reason, client_specific=client_specific)
    stored_reason = f"[client: {client_name}] {reason or ''}".strip() if (client_specific and client_name) else reason
    return {"correction_id": correction_id, "should_save": save, "reason_code": code, "reason": stored_reason}


@router.get("/relevant")
def get_relevant_lessons(
    draft_type: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """H3/H4: Return a ranked, capped subset of active lessons for a draft."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, description, reason, draft_type, correction_id, status, created_at FROM public.lessons WHERE agency_id = %s AND status = 'active' ORDER BY created_at DESC",
            (agency_id,),
        )
        rows = cur.fetchall()
    selected = select_relevant_lessons(rows, draft_type=draft_type, limit=limit)
    return {"lessons": selected, "total_active": len(rows), "cap": limit}


@router.get("/before-after/{correction_id}")
def before_after_check(correction_id: UUID, current_user: dict = Depends(get_current_user)):
    """H5: Compare original AI output vs corrected output for a correction."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, context_type, ai_output, corrected_output FROM public.ai_corrections WHERE id = %s AND agency_id = %s",
            (correction_id, agency_id),
        )
        corr = cur.fetchone()
        if corr is None:
            raise HTTPException(status_code=404, detail="Correction not found in your agency")
    changed_words = [
        line for line in ndiff(corr["ai_output"].split(), corr["corrected_output"].split())
        if line.startswith(("- ", "+ "))
    ]
    return {
        "correction_id": correction_id,
        "before": corr["ai_output"],
        "after": corr["corrected_output"],
        "changed_words": changed_words,
        "edit_rate": edit_rate(corr["ai_output"], corr["corrected_output"]),
    }


@router.get("/draft-comparison")
def draft_comparison(draft_type: str, current_user: dict = Depends(get_current_user)):
    """H5: Compare average edit_rate of the first half vs second half of corrections, filtering ai_corrections.context_type by draft_type."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT ai_output, corrected_output FROM public.ai_corrections WHERE agency_id = %s AND context_type = %s ORDER BY created_at ASC",
            (agency_id, draft_type),
        )
        rows = cur.fetchall()
    if len(rows) < 2:
        return {
            "draft_type": draft_type,
            "message": "Need at least 2 corrections to compare drafts.",
            "first_half_avg": None,
            "second_half_avg": None,
            "improved": False,
        }
    mid = len(rows) // 2
    first_rates = [edit_rate(r["ai_output"], r["corrected_output"]) for r in rows[:mid]]
    second_rates = [edit_rate(r["ai_output"], r["corrected_output"]) for r in rows[mid:]]
    first_avg = round(sum(first_rates) / len(first_rates), 2)
    second_avg = round(sum(second_rates) / len(second_rates), 2)
    return {
        "draft_type": draft_type,
        "first_half_avg": first_avg,
        "second_half_avg": second_avg,
        "improved": second_avg < first_avg,
    }


# Pairwise comparison, O(n²) over active lessons; fine for small agencies, revisit before large volumes.
@router.get("/conflicts")
def find_lesson_conflicts(current_user: dict = Depends(get_current_user)):
    """H6: Detect active lessons with the same draft_type that both say 'Prefer' for different outputs or share a correction_id."""
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, description, draft_type, correction_id FROM public.lessons WHERE agency_id = %s AND status = 'active' ORDER BY created_at DESC",
            (agency_id,),
        )
        rows = cur.fetchall()
    conflicts = []
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            if a["draft_type"] != b["draft_type"]:
                continue
            same_corr = a["correction_id"] == b["correction_id"]
            both_prefer_diff = (
                "Prefer" in a["description"]
                and "Prefer" in b["description"]
                and a["description"] != b["description"]
            )
            if same_corr or both_prefer_diff:
                conflicts.append({"draft_type": a["draft_type"] or "general", "lesson_ids": [a["id"], b["id"]]})
    return {"conflicts": conflicts}


@router.delete("/{lesson_id}")
def remove_lesson(lesson_id: UUID, current_user: dict = Depends(get_current_user)):
    """H6: Deactivate a wrong or conflicting lesson."""
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE public.lessons SET status = 'inactive' WHERE id = %s AND agency_id = %s RETURNING id, status",
            (lesson_id, agency_id),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Lesson not found in your agency")
        return row


@router.get("/edits-over-time")
def edits_over_time(current_user: dict = Depends(get_current_user)):
    """H7: Daily count and average edit_rate of AI corrections for the edits-over-time chart."""
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT created_at::date::text AS date, ai_output, corrected_output
            FROM public.ai_corrections
            WHERE agency_id = %s
            ORDER BY created_at ASC
            """,
            (agency_id,),
        )
        rows = cur.fetchall()
    by_date: dict[str, list[float]] = {}
    for row in rows:
        by_date.setdefault(row["date"], []).append(edit_rate(row["ai_output"], row["corrected_output"]))
    return {
        "series": [
            {"date": d, "count": len(rates), "avg_edit_rate": round(sum(rates) / len(rates), 2)}
            for d, rates in by_date.items()
        ]
    }
