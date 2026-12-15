import os

import psycopg
from dotenv import load_dotenv

if __name__ == "__main__":
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM leads;")
            result = cursor.fetchone()
    print("Total leads:", result[0])