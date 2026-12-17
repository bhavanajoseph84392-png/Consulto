import os
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth import get_current_user
from app.db import connect_api

router = APIRouter(prefix="/follow-up-settings", tags=["follow-up-settings"])


def get_conn(current_user):
    return connect_api(current_user)


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only admins can change follow-up settings")
    return current_user


def require_sales_or_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(status_code=403, detail="Only admins and sales can view follow-up settings")
    return current_user


class FollowUpSettingsUpdate(BaseModel):
    follow_up_days: list[Literal[1, 3, 5]] = Field(min_length=1)


@router.put("/")
def update_settings(body: FollowUpSettingsUpdate, current_user: dict = Depends(require_admin)):
    # Remove duplicates and sort, so [3, 1, 3] is saved as [1, 3].
    days = sorted(set(body.follow_up_days))

    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE public.follow_up_settings
            SET follow_up_days = %s
            WHERE agency_id = %s
            RETURNING id, follow_up_days
            """,
            (days, current_user["agency_id"]),
        )
        row = cur.fetchone()
        if row is None:
           
            cur.execute(
                """
                INSERT INTO public.follow_up_settings (agency_id, follow_up_days)
                VALUES (%s, %s)
                RETURNING id, follow_up_days
                """,
                (current_user["agency_id"], days),
            )
            row = cur.fetchone()

    return {"id": row[0], "follow_up_days": row[1]}


@router.get("/")
def get_settings(current_user: dict = Depends(require_sales_or_admin)):
    with get_conn(current_user) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, follow_up_days FROM public.follow_up_settings WHERE agency_id = %s",
            (current_user["agency_id"],),
        )
        row = cur.fetchone()

    if row is None:
        return {"follow_up_days": []}
    return {"id": row[0], "follow_up_days": row[1]}