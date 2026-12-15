import os

import psycopg
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Query
from psycopg.rows import dict_row

load_dotenv()

router = APIRouter(prefix="/leads", tags=["Leads"])


@router.get("/")
def get_leads(user_id: str = Query(...)):
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=500, detail="Database configuration is missing")

    try:
        with psycopg.connect(database_url, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT agency_id FROM users WHERE id = %s", (user_id,))
                user = cursor.fetchone()
                if user is None:
                    raise HTTPException(status_code=404, detail="User not found")

                agency_id = user["agency_id"]
                cursor.execute(
                   "SELECT id, agency_id, full_name FROM leads WHERE agency_id = %s",
                    (agency_id,),
                )  
                leads = cursor.fetchall()

        return {"user_id": user_id, "agency_id": agency_id, "leads": leads}
    except HTTPException:
        raise
    except psycopg.Error:
        raise HTTPException(status_code=500, detail="Database query failed")