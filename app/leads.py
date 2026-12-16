
import os

import psycopg
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Query, Body
from psycopg.rows import dict_row

load_dotenv()

router = APIRouter(prefix="/leads", tags=["Leads"])



class LeadCreate(BaseModel):
    full_name: str
    company: str
    email: str
    phone: str
    status: str



@router.get("/")
def get_leads(user_id: str = Query(...)):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    try:
        with psycopg.connect(
            database_url,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT agency_id FROM users WHERE id = %s",
                    (user_id,)
                )

                user = cursor.fetchone()

                if user is None:
                    raise HTTPException(
                        status_code=404,
                        detail="User not found"
                    )

                agency_id = user["agency_id"]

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
            "user_id": user_id,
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
    user_id: str = Query(...),
    lead: LeadCreate = Body(...)
):
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise HTTPException(
            status_code=500,
            detail="Database configuration is missing"
        )

    try:
        with psycopg.connect(
            database_url,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:

                # Step 1: Find the user's agency ID
                cursor.execute(
                    "SELECT agency_id, role FROM users WHERE id = %s",
                    (user_id,)
                )

                user = cursor.fetchone()

                if user is None:
                    raise HTTPException(
                        status_code=404,
                        detail="User not found"
                    )
                agency_id = user["agency_id"]
                if user ["role"] not in ("admin","sales"):
                    raise HTTPException(
                        status_code=403,
                        detail = "Your role is not allowed to create leads"
                        
                    )
            

                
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