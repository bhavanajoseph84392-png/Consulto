import os
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.db import connect_api

router = APIRouter(prefix="/follow-up-templates", tags=["follow-up-templates"])


def get_conn(current_user):
    return connect_api(current_user)


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage follow-up templates")
    return current_user


def require_sales_or_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can view follow-up templates")
    return current_user


class FollowUpTemplateCreate(BaseModel):
    name: str
    day_offset: Literal[1, 3, 5]
    body: str


@router.post("/")
def create_template(body: FollowUpTemplateCreate, current_user: dict = Depends(require_admin)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        # Only one active template per day in each agency.
        cur.execute(
            """
            SELECT 1 FROM public.follow_up_templates
            WHERE agency_id = %s AND day_offset = %s AND active = true
            """,
            (current_user["agency_id"], body.day_offset),
        )
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="An active template for this day already exists")

        cur.execute(
            """
            INSERT INTO public.follow_up_templates
                (agency_id, name, day_offset, body, active)
            VALUES (%s, %s, %s, %s, true)
            RETURNING id, name, day_offset, body, active
            """,
            (current_user["agency_id"], body.name, body.day_offset, body.body),
        )
        row = cur.fetchone()
        columns = [col.name for col in cur.description]

    return dict(zip(columns, row))


@router.get("/")
def list_templates(current_user: dict = Depends(require_sales_or_admin)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, day_offset, body, active
            FROM public.follow_up_templates
            WHERE agency_id = %s AND active = true
            ORDER BY day_offset
            """,
            (current_user["agency_id"],),
        )
        rows = cur.fetchall()
        columns = [col.name for col in cur.description]

    return {"templates": [dict(zip(columns, row)) for row in rows]}