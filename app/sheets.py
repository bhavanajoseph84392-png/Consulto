"""Google Sheets lead import from an uploaded CSV file."""
import csv
import io
import os
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from psycopg.rows import dict_row

from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/sheets", tags=["Sheets import"])


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can import sheets")


def _read_csv(file: UploadFile) -> list[dict]:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only a .csv file upload is accepted")
    try:
        content = file.file.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded")
    return list(csv.DictReader(io.StringIO(content)))


def _import_rows(cur, agency_id, rows: list[dict]) -> tuple[int, int]:
    created, skipped = 0, 0
    for row in rows:
        email = (row.get("email") or row.get("Email") or "").strip()
        full_name = (row.get("full_name") or row.get("name") or row.get("Name") or "").strip() or None
        company = (row.get("company") or row.get("Company") or "").strip() or None
        phone = (row.get("phone") or row.get("Phone") or "").strip() or None
        if not email:
            skipped += 1
            continue
        cur.execute(
            """
            INSERT INTO public.leads (agency_id, full_name, company, email, phone, status)
            VALUES (%s,%s,%s,%s,%s,'new')
            ON CONFLICT DO NOTHING
            RETURNING id
            """,
            (agency_id, full_name, company, email, phone),
        )
        if cur.fetchone():
            created += 1
        else:
            skipped += 1
    return created, skipped


@router.post("/")
def upload_sheet(
    file: UploadFile = File(...),
    sheet_id: str = Form(...),
    name: str | None = Form(None),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    rows = _read_csv(file)
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.google_sheets (agency_id, sheet_id, name)
            VALUES (%s, %s, %s)
            ON CONFLICT (agency_id, sheet_id) DO UPDATE SET name = EXCLUDED.name
            RETURNING id, agency_id, sheet_id, name
            """,
            (agency_id, sheet_id, name),
        )
        sheet = cur.fetchone()
        created, skipped = _import_rows(cur, agency_id, rows)
    return {"sheet": sheet, "created": created, "skipped": skipped}


@router.post("/{sheet_id}/import")
def import_sheet(
    sheet_id: UUID,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    rows = _read_csv(file)
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, agency_id, sheet_id, name FROM public.google_sheets WHERE id = %s AND agency_id = %s",
            (sheet_id, agency_id),
        )
        sheet = cur.fetchone()
        if sheet is None:
            raise HTTPException(status_code=404, detail="Sheet not found in your agency")
        created, skipped = _import_rows(cur, agency_id, rows)
    return {"sheet": sheet, "created": created, "skipped": skipped}
