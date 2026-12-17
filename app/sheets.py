"""Google Sheets lead import. Reads a sheet (CSV export or provided rows) into leads."""
import csv
import io
import os
import urllib.request
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/sheets", tags=["Sheets import"])


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can import sheets")


class SheetLink(BaseModel):
    sheet_id: str
    name: str | None = None


class SheetImport(BaseModel):
    sheet_id: str
    # public CSV export URL; if omitted we build from sheet_id (sheet must be readable)
    csv_url: str | None = None


@router.post("/link")
def link_sheet(body: SheetLink = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.google_sheets (agency_id, sheet_id, name)
            VALUES (%s, %s, %s)
            ON CONFLICT (agency_id, sheet_id) DO UPDATE SET name = EXCLUDED.name
            RETURNING id, agency_id, sheet_id, name
            """,
            (agency_id, body.sheet_id, body.name),
        )
        return cur.fetchone()


@router.post("/import")
def import_sheet(body: SheetImport = Body(...), current_user: dict = Depends(get_current_user)):
    """Import leads from a Google Sheet's CSV export. Sheet must be accessible to the server."""
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    url = body.csv_url or f"https://docs.google.com/spreadsheets/d/{body.sheet_id}/export?format=csv"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Consulto/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read().decode("utf-8-sig")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not fetch sheet CSV: {exc}")
    reader = csv.DictReader(io.StringIO(content))
    created, skipped = 0, 0
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1 FROM public.google_sheets WHERE agency_id = %s AND sheet_id = %s", (agency_id, body.sheet_id))
        if cur.fetchone() is None:
            # auto-link so import works in one step
            cur.execute("INSERT INTO public.google_sheets (agency_id, sheet_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (agency_id, body.sheet_id))
        for row in reader:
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
    return {"sheet_id": body.sheet_id, "created": created, "skipped": skipped}
