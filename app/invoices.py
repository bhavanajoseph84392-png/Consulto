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


def _stripe_invoice(amount_cents: int, currency: str, description: str | None, email: str, name: str | None) -> dict:
    key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="STRIPE_SECRET_KEY is not configured")
    if not key.startswith("sk_test_"):
        raise HTTPException(status_code=400, detail="Only Stripe test keys (sk_test_) are allowed")
    customer = _stripe_post(key, "customers", {
        "email": email,
        **({"name": name} if name else {}),
    })
    invoice = _stripe_post(key, "invoices", {
        "customer": customer["id"],
        "collection_method": "send_invoice",
        "days_until_due": "30",
        **({"description": description} if description else {}),
    })
    _stripe_post(key, "invoiceitems", {
        "customer": customer["id"],
        "invoice": invoice["id"],
        "amount": str(amount_cents),
        "currency": currency,
        **({"description": description} if description else {}),
    })
    return _stripe_post(key, f"invoices/{invoice['id']}/finalize", {})


@router.post("/")
def create_invoice(body: InvoiceCreate = Body(...), current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    agency_id = current_user["agency_id"]
    stripe_inv = _stripe_invoice(body.amount_cents, body.currency, body.description, body.customer_email, body.customer_name)
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.invoices (agency_id, invoice_id, payment_status)
            VALUES (%s, %s, %s)
            RETURNING id, agency_id, invoice_id, payment_status
            """,
            (agency_id, stripe_inv["id"], "unpaid"),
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
