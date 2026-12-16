
import os
from typing import Literal
from uuid import UUID

import psycopg
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Body, Depends
from psycopg.rows import dict_row


from app.auth import get_current_user

load_dotenv()

router = APIRouter(prefix="/leads", tags=["Leads"])


class LeadCreate(BaseModel):
    full_name: str
    company: str
    email: str
    phone: str
    status: Literal["new", "active", "client", "not_interested"]


class LeadStatusUpdate(BaseModel):
    status: Literal["new", "active", "client", "not_interested"]


@router.get("/")
def get_leads(
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with psycopg.connect(
            database_url,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, agency_id, full_name
                    FROM leads
                    WHERE agency_id = %s
                    """,
                    (agency_id,)
                )

                leads = cursor.fetchall()

        return {
            "user_id": current_user["id"],
            "agency_id": agency_id,
            "leads": leads
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database query failed"
        )


@router.post("/")
def create_lead(
    lead: LeadCreate = Body(...),
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(
            status_code=403,
            detail="Your role is not allowed to create leads"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with psycopg.connect(
            database_url,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO leads
                    (
                        agency_id,
                        full_name,
                        company,
                        email,
                        phone,
                        status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING
                        id,
                        agency_id,
                        full_name,
                        company,
                        email,
                        phone,
                        status
                    """,
                    (
                        agency_id,
                        lead.full_name,
                        lead.company,
                        lead.email,
                        lead.phone,
                        lead.status
                    )
                )

                new_lead = cursor.fetchone()

        return {
            "message": "Lead created successfully",
            "lead": new_lead
        }

    except HTTPException:
        raise

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="A lead with this email already exists for your agency"
        )

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database insert failed"
        )


@router.patch("/{lead_id}")
def update_lead_status(
    lead_id: UUID,
    update: LeadStatusUpdate = Body(...),
    current_user: dict = Depends(get_current_user)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    if current_user["role"] not in ("admin", "sales"):
        raise HTTPException(
            status_code=403,
            detail="Your role is not allowed to update leads"
        )

    agency_id = current_user["agency_id"]

    if agency_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to an agency"
        )

    try:
        with psycopg.connect(
            database_url,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE leads
                    SET status = %s
                    WHERE id = %s AND agency_id = %s
                    RETURNING id, agency_id, full_name, status
                    """,
                    (update.status, lead_id, agency_id)
                )

                updated_lead = cursor.fetchone()

                if updated_lead is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Lead not found in your agency"
                    )

        return {
            "message": "Lead status updated successfully",
            "lead": updated_lead
        }

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="Database update failed"
        )
