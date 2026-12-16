
import os
from uuid import UUID

import jwt
import psycopg

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt import PyJWKClient
from psycopg.rows import dict_row

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
DATABASE_URL = os.getenv("DATABASE_URL")

if not SUPABASE_URL:
    raise RuntimeError("SUPABASE_URL is not configured")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is not configured")

JWKS_URL = (
    f"{SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
)

ISSUER = f"{SUPABASE_URL.rstrip('/')}/auth/v1"

jwks_client = PyJWKClient(JWKS_URL)

security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is required"
        )

    token = credentials.credentials

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=ISSUER
        )

        user_id = UUID(payload["sub"])

    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token"
        )

    try:
        with psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, agency_id, role
                    FROM public.users
                    WHERE id = %s
                    """,
                    (user_id,)
                )

                user = cursor.fetchone()

                if user is None:
                    raise HTTPException(
                        status_code=403,
                        detail="User is not registered in Consulto"
                    )

                return user

    except HTTPException:
        raise

    except psycopg.Error:
        raise HTTPException(
            status_code=500,
            detail="User authentication database error"
        )
