"""Small ASGI client and test-DB helpers (no extra dependencies)."""
import asyncio
import json
import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()
_test_db = os.environ.get("TEST_DATABASE_URL", "").strip()
if not _test_db:
    raise RuntimeError("TEST_DATABASE_URL is not set; tests will not run against the app database.")
_app_db = os.environ.get("DATABASE_URL", "").strip()
if _app_db and _test_db == _app_db:
    raise RuntimeError("TEST_DATABASE_URL must point to a separate database.")
os.environ["DATABASE_URL"] = _test_db

# Test-only key: the real TOKEN_ENCRYPTION_KEY stays in the environment.
os.environ.setdefault("TOKEN_ENCRYPTION_KEY", "consulto-test-only-encryption-key")

from app.auth import get_current_user  # noqa: E402
from app.main import app  # noqa: E402


_verified_db_name: str | None = None


def assert_test_database() -> str:
    global _verified_db_name
    if _verified_db_name is None:
        with psycopg.connect(os.environ["TEST_DATABASE_URL"].strip(), row_factory=dict_row) as conn, conn.cursor() as cur:
            cur.execute("SELECT current_database() AS db")
            _verified_db_name = cur.fetchone()["db"]
            print("Test database:", _verified_db_name)
    return _verified_db_name


def owner_conn():
    test_db = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not test_db:
        raise RuntimeError("TEST_DATABASE_URL is not set; tests will not run against the app database.")
    if test_db == os.environ.get("DATABASE_URL", "").strip() and _verified_db_name is None:
        pass
    assert_test_database()
    return psycopg.connect(test_db, row_factory=dict_row)


def real_users():
    """Return the admin and sales users of one agency, as {role: row}."""
    with owner_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, agency_id, role FROM public.users
            WHERE agency_id = (
                SELECT agency_id FROM public.users GROUP BY agency_id
                HAVING bool_or(role = 'admin') AND bool_or(role = 'sales')
                LIMIT 1
            )
            """
        )
        rows = cur.fetchall()
    return {row["role"]: row for row in rows}


def test_email(prefix: str) -> str:
    return prefix + "@" + "example.com"


async def _asgi_call(method, path, body=None, user=None, headers=None):
    if user is not None:
        app.dependency_overrides[get_current_user] = lambda: user
    else:
        app.dependency_overrides.pop(get_current_user, None)

    raw = b""
    req_headers = []
    if body is not None:
        raw = json.dumps(body).encode()
        req_headers.append((b"content-type", b"application/json"))
        req_headers.append((b"content-length", str(len(raw)).encode()))
    for k, v in (headers or {}).items():
        req_headers.append((k.lower().encode(), v.encode()))

    path_only, _, query = path.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode(),
        "query_string": query.encode(),
        "root_path": "",
        "headers": req_headers,
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 1234),
    }
    messages = []

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(message):
        messages.append(message)

    try:
        await app(scope, receive, send)
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    status = next(m["status"] for m in messages if m["type"] == "http.response.start")
    payload = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    try:
        data = json.loads(payload) if payload else None
    except ValueError:
        data = payload.decode(errors="replace")
    return status, data


def call(method, path, body=None, user=None, headers=None):
    return asyncio.run(_asgi_call(method, path, body, user, headers))
