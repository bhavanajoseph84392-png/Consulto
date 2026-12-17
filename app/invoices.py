"""Invoice tracking. Stripe test mode only."""
import json
import os
import urllib.parse
import urllib.request

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Body
from psycopg.rows import dict_row
from pydantic import BaseModel

from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/invoices", tags=["Invoices"])


def require_admin(user: dict):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage invoices")


class InvoiceCreate(BaseModel):
    amount_cents: int
    currency: str = "usd"
    description: str | None = None
    customer_email: str
    customer_name: str | None = None


def _stripe_post(key: str, path: str, data: dict) -> dict:
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(f"https://api.stripe.com/v1/{path}", data=body, method="POST")
    req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Stripe error: {exc.read().decode()}")
    except OSError as exc:
        raise HTTPException(status_code=502, detail=f"Stripe error: {exc}")


def _stripe_invoice(amount_cents: int, currency: str, description: str | None, email: str, name: str | None, customer_id: str | None) -> tuple[dict, str]:
    key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    if not customer_id:
        customer = _stripe_post(key, "customers", {
            "email": email,
            **({"name": name} if name else {}),
        })
        customer_id = customer["id"]
    invoice = _stripe_post(key, "invoices", {
        "customer": customer_id,
        "collection_method": "send_invoice",
        "days_until_due": "30",
        **({"description": description} if description else {}),
    })
    _stripe_post(key, "invoiceitems", {
        "customer": customer_id,
        "invoice": invoice["id"],
        "amount": str(amount_cents),
        "currency": currency,
        **({"description": description} if description else {}),
    })
    finalized = _stripe_post(key, f"invoices/{invoice['id']}/finalize", {})
    return finalized, customer_id


@router.post("/")
def create_invoice(body: InvoiceCreate = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="STRIPE_SECRET_KEY is not configured")
    if not key.startswith("sk_test_"):
        raise HTTPException(status_code=400, detail="Only Stripe test keys (sk_test_) are allowed")
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT stripe_customer_id FROM public.invoices
            WHERE agency_id = %s AND lower(customer_email) = lower(%s) AND stripe_customer_id IS NOT NULL
            ORDER BY created_at DESC LIMIT 1
            """,
            (agency_id, body.customer_email),
        )
        existing = cur.fetchone()
        customer_id = existing["stripe_customer_id"] if existing else None
        cur.execute(
            """
            INSERT INTO public.invoices (agency_id, payment_status, customer_email, stripe_customer_id)
            VALUES (%s, 'pending', %s, %s)
            RETURNING id, agency_id, invoice_id, payment_status
            """,
            (agency_id, body.customer_email, customer_id),
        )
        row = cur.fetchone()
        conn.commit()
    try:
        stripe_inv, customer_id = _stripe_invoice(body.amount_cents, body.currency, body.description, body.customer_email, body.customer_name, customer_id)
    except HTTPException as exc:
        raise HTTPException(
            status_code=502,
            detail={"message": "Stripe failed; invoice left pending", "invoice_id": str(row["id"]), "payment_status": "pending", "error": exc.detail},
        )
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE public.invoices
            SET invoice_id = %s, payment_status = 'unpaid', stripe_customer_id = %s
            WHERE id = %s AND agency_id = %s
            RETURNING id, agency_id, invoice_id, payment_status
            """,
            (stripe_inv["id"], customer_id, row["id"], agency_id),
        )
        row = cur.fetchone()
    return {
        "invoice": row,
        "stripe_status": stripe_inv.get("status"),
        "hosted_invoice_url": stripe_inv.get("hosted_invoice_url"),
    }


@router.get("/")
def list_invoices(current_user: dict = Depends(get_current_user)):
    agency_id = current_user["agency_id"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute("SELECT id, invoice_id, payment_status FROM public.invoices WHERE agency_id = %s ORDER BY id DESC", (agency_id,))
        return {"invoices": cur.fetchall()}
