import json
import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()


def _connect(claims: dict, row_factory):
    """Open a connection as the non-owner API role with the caller's JWT claims."""
    conn = psycopg.connect(os.environ["DATABASE_URL"], row_factory=row_factory)
    with conn.cursor() as cur:
        cur.execute("SET LOCAL ROLE consulto_app")
        cur.execute("SELECT set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))
    return conn


def connect_api(current_user: dict, row_factory=dict_row):
    return _connect({"sub": str(current_user["id"]), "role": "authenticated"}, row_factory)


def connect_as(user_id, row_factory=dict_row):
    return _connect({"sub": str(user_id), "role": "authenticated"}, row_factory)


if __name__ == "__main__":
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM leads;")
            result = cursor.fetchone()
    print("Total leads:", result[0])
