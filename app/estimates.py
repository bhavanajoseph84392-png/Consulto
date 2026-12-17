"""Estimates and price rules."""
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

router = APIRouter(prefix="/estimates", tags=["Estimates"])


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage price rules")


def require_sales_or_admin(user: dict):
    if user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can manage estimates")


class PriceRuleIn(BaseModel):
    hourly_rate: float
    taxes: float = 0
    discount_limits: float = 0


class EstimateIn(BaseModel):
    feature_name: str
    project_details: str | None = None
    original_ai_estimate: float | None = None
    updated_hours: float | None = None
    correction_id: UUID | None = None


@router.put("/price-rules")
def upsert_price_rule(body: PriceRuleIn = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM public.price_rules WHERE agency_id = %s LIMIT 1", (agency_id,))
        row = cur.fetchone()
        if row:
            cur.execute(
                "UPDATE public.price_rules SET hourly_rate=%s, taxes=%s, discount_limits=%s WHERE id=%s AND agency_id=%s RETURNING id, agency_id, hourly_rate, taxes, discount_limits",
                (body.hourly_rate, body.taxes, body.discount_limits, row["id"], agency_id),
            )
        else:
            cur.execute(
                "INSERT INTO public.price_rules (agency_id, hourly_rate, taxes, discount_limits) VALUES (%s,%s,%s,%s) RETURNING id, agency_id, hourly_rate, taxes, discount_limits",
                (agency_id, body.hourly_rate, body.taxes, body.discount_limits),
            )
        return cur.fetchone()


@router.get("/price-rules")
def get_price_rule(current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT id, agency_id, hourly_rate, taxes, discount_limits FROM public.price_rules WHERE agency_id = %s LIMIT 1", (agency_id,))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="No price rule set for this agency")
        return row


@router.post("/")
def create_estimate(body: EstimateIn = Body(...), current_user: dict = Depends(get_current_user)):
    require_sales_or_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        if body.correction_id:
            cur.execute("SELECT 1 FROM public.ai_corrections WHERE id = %s AND agency_id = %s", (body.correction_id, agency_id))
            if cur.fetchone() is None:
                raise HTTPException(status_code=404, detail="Correction not found in your agency")
        cur.execute(
            """
            INSERT INTO public.estimates (agency_id, feature_name, project_details, original_ai_estimate, updated_hours, correction_id)
            VALUES (%s,%s,%s,%s,%s,%s)
            RETURNING id, agency_id, feature_name, project_details, original_ai_estimate, updated_hours, correction_id, created_at
            """,
            (agency_id, body.feature_name, body.project_details, body.original_ai_estimate, body.updated_hours, body.correction_id),
        )
        return cur.fetchone()


@router.get("/")
def list_estimates(current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, feature_name, project_details, original_ai_estimate, updated_hours, correction_id, created_at FROM public.estimates WHERE agency_id = %s ORDER BY created_at DESC",
            (agency_id,),
        )
        return {"estimates": cur.fetchall()}


class DiscountCheckIn(BaseModel):
    estimate_id: UUID
    requested_discount: float


@router.post("/discount-check")
def check_discount_limit(body: DiscountCheckIn = Body(...), current_user: dict = Depends(get_current_user)):
    """E4: If discount exceeds price_rules.discount_limits, create a pending approval and never auto-send."""
    require_sales_or_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT discount_limits FROM public.price_rules WHERE agency_id = %s LIMIT 1", (agency_id,))
        rule = cur.fetchone()
        limit = float(rule["discount_limits"]) if rule else 0.0
        if body.requested_discount > limit:
            cur.execute(
                """
                INSERT INTO public.approvals (agency_id, item_type, item_id, status)
                VALUES (%s, 'estimate', %s, 'pending')
                RETURNING id, status
                """,
                (agency_id, body.estimate_id),
            )
            app_row = cur.fetchone()
            return {"approved": False, "status": "pending", "approval_id": app_row["id"]}
    return {"approved": True, "status": "within_limit"}


class ScopeChangeEstimateIn(BaseModel):
    old_estimate_id: UUID
    feature_name: str
    updated_hours: float


@router.post("/on-scope-change")
def create_estimate_on_scope_change(body: ScopeChangeEstimateIn = Body(...), current_user: dict = Depends(get_current_user)):
    """E5: When scope changes after a proposal, create a new estimate linked to the old one."""
    require_sales_or_admin(current_user)
    agency_id = current_user["agency_id"]
    with connect_api(current_user) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM public.estimates WHERE id = %s AND agency_id = %s", (body.old_estimate_id, agency_id))
        if cur.fetchone() is None:
            raise HTTPException(status_code=404, detail="Original estimate not found in your agency")
        cur.execute(
            """
            INSERT INTO public.estimates (agency_id, feature_name, updated_hours)
            VALUES (%s, %s, %s)
            RETURNING id, agency_id, feature_name, updated_hours, created_at
            """,
            (agency_id, body.feature_name, body.updated_hours),
        )
        new_est = cur.fetchone()
    return {"old_estimate_id": body.old_estimate_id, "new_estimate": new_est, "new_proposal_status": "draft"}
