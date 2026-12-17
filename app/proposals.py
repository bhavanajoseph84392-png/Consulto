"""Proposal drafting (minimal). Builds a draft from scope + estimates; requires approval before final."""
import os
from uuid import UUID

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.approvals import latest_status
from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/proposals", tags=["Proposals"])


class ProposalDraft(BaseModel):
    lead_id: UUID
    final: bool = False


@router.post("/draft")
def draft_proposal(body: ProposalDraft = Body(...), current_user: dict = Depends(get_current_user)):
    """Draft a proposal from scope and estimates. Returns draft text; not sent or saved as final."""
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can draft proposals")
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT full_name, company FROM public.leads WHERE id = %s AND agency_id = %s", (body.lead_id, agency_id))
        lead = cur.fetchone()
        if lead is None:
            raise HTTPException(status_code=404, detail="Lead not found in your agency")
        cur.execute(
            """
            SELECT s.section, s.content FROM public.scope_of_work s
            JOIN public.leads l ON l.id = s.lead_id
            WHERE s.lead_id = %s AND l.agency_id = %s
            ORDER BY s.updated_at DESC
            """,
            (body.lead_id, agency_id),
        )
        scope_rows = cur.fetchall()
        if not scope_rows:
            raise HTTPException(status_code=400, detail="No scope found for this lead; draft scope first")
        # keep latest per section
        seen = set()
        scope = []
        for r in scope_rows:
            if r["section"] in seen:
                continue
            seen.add(r["section"])
            scope.append(r)
        cur.execute("SELECT feature_name, updated_hours, original_ai_estimate FROM public.estimates WHERE agency_id = %s ORDER BY created_at DESC LIMIT 50", (agency_id,))
        estimates = cur.fetchall()
        cur.execute("SELECT hourly_rate, taxes, discount_limits FROM public.price_rules WHERE agency_id = %s LIMIT 1", (agency_id,))
        rule = cur.fetchone()
        approved = latest_status(cur, agency_id, "draft", body.lead_id) == "approved"
    if body.final and not approved:
        raise HTTPException(status_code=403, detail="Proposal is not approved; cannot be used as final")
    lines = [f"Proposal for {lead['full_name'] or 'Client'} ({lead['company'] or 'Company'})", "", "Scope:"]
    for s in scope:
        lines.append(f"- {s['section']}: {s['content'] or ''}")
    lines += ["", "Estimates:"]
    total_hours = 0.0
    for e in estimates:
        hours = float(e["updated_hours"] or e["original_ai_estimate"] or 0)
        total_hours += hours
        lines.append(f"- {e['feature_name']}: {hours} hrs")
    if rule:
        rate = float(rule["hourly_rate"])
        subtotal = total_hours * rate
        total = subtotal + float(rule["taxes"] or 0) - float(rule["discount_limits"] or 0)
        lines += ["", f"Rate: {rate}/hr, Hours: {total_hours}, Taxes: {rule['taxes']}, Discount cap: {rule['discount_limits']}", f"Total: {total}"]
    else:
        lines += ["", "Price rule not set; total not calculated."]
    return {"lead_id": str(body.lead_id), "status": "final" if body.final else "draft", "proposal_text": "\n".join(lines)}
