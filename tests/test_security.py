import os
import subprocess
import sys
import unittest

from tests.asgi_client import call, owner_conn, real_users
from app.crypto import decrypt_token, encrypt_token, require_token_key, rotate_all_integrations, rotate_token
from app.integrations import sanitize_audit_fields


class TokenEncryptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def test_refuses_to_start_without_key(self):
        old = os.environ.pop("TOKEN_ENCRYPTION_KEY", None)
        try:
            with self.assertRaises(RuntimeError):
                require_token_key()
            env = {k: v for k, v in os.environ.items() if k != "TOKEN_ENCRYPTION_KEY"}
            result = subprocess.run(
                [sys.executable, "-c", "import app.main"],
                cwd=os.getcwd(),
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("TOKEN_ENCRYPTION_KEY", result.stderr)
        finally:
            if old is not None:
                os.environ["TOKEN_ENCRYPTION_KEY"] = old

    def test_round_trip(self):
        token = "test-secret-value-123"
        encrypted = encrypt_token(token)
        self.assertNotIn(token.encode(), encrypted)
        self.assertEqual(decrypt_token(encrypted), token)

    def test_api_stores_encrypted_token(self):
        user = self.sales
        token = "test-integration-token-xyz"
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (user["id"],))
        try:
            status, data = call("POST", "/integrations/", body={"provider": "zoom", "token": token}, user=user)
            self.assertEqual(status, 200)
            self.assertNotIn("token", data)
            self.assertNotIn("encrypted_token", data)
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT encrypted_token FROM public.integrations WHERE id = %s",
                    (data["id"],),
                )
                stored = cur.fetchone()["encrypted_token"]
            self.assertIsInstance(stored, (bytes, bytearray, memoryview))
            self.assertNotIn(token.encode(), bytes(stored))
            self.assertEqual(decrypt_token(bytes(stored)), token)
            status2, listing = call("GET", "/integrations/", user=user)
            self.assertEqual(status2, 200)
            self.assertTrue(any(row["provider"] == "zoom" for row in listing["integrations"]))
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (user["id"],))

    def test_a4_rotate_key_endpoint_and_rollback(self):
        s_forbidden, _ = call("POST", "/integrations/rotate-key", body={"old_key": "a", "new_key": "b"}, user=self.sales)
        self.assertEqual(s_forbidden, 403)

        old_key = f"old-{os.urandom(4).hex()}"
        new_key = f"new-{os.urandom(4).hex()}"
        old_env = os.environ.get("TOKEN_ENCRYPTION_KEY")
        os.environ["TOKEN_ENCRYPTION_KEY"] = old_key
        try:
            enc_good = encrypt_token("tok-good")
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO public.integrations (user_id, provider, encrypted_token) VALUES (%s, 'zoom', %s) ON CONFLICT (user_id, provider) DO UPDATE SET encrypted_token = EXCLUDED.encrypted_token",
                    (self.sales["id"], enc_good),
                )
            with owner_conn() as conn:
                rotated = rotate_all_integrations(conn, old_key, new_key)
                self.assertGreaterEqual(rotated, 1)

            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT encrypted_token FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (self.sales["id"],))
                stored = cur.fetchone()["encrypted_token"]
            os.environ["TOKEN_ENCRYPTION_KEY"] = new_key
            self.assertEqual(decrypt_token(bytes(stored)), "tok-good")

            with self.assertRaises(Exception):
                with owner_conn() as conn:
                    rotate_all_integrations(conn, "wrong-old-key", "another-key")
        finally:
            if old_env is not None:
                os.environ["TOKEN_ENCRYPTION_KEY"] = old_env
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (self.sales["id"],))

    def test_a2_invitation_single_use_and_wrong_email_alerts_admin(self):
        import hashlib, uuid
        from datetime import datetime, timedelta, timezone
        email = f"invitee-{os.urandom(3).hex()}@example.com"
        status, inv = call("POST", "/invitations/", body={"email": email, "role": "sales"}, user=self.admin)
        self.assertEqual(status, 200)
        self.assertNotIn("token", inv)

        raw_token = f"test-tok-{uuid.uuid4().hex}"
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        inv_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO public.invitations (id, agency_id, email, role, token_hash, invited_by, expires_at) VALUES (%s, %s, %s, 'sales', %s, %s, %s)",
                (inv_id, self.admin["agency_id"], f"known-{email}", token_hash, self.admin["id"], datetime.now(timezone.utc) + timedelta(days=1)),
            )
        try:
            s_wrong, _ = call("POST", "/invitations/accept", body={"token": raw_token, "email": "wrong@example.com"}, user=self.sales)
            self.assertEqual(s_wrong, 403)
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT count(*) AS n FROM public.audit_logs WHERE agency_id = %s AND action = 'invite_wrong_person'", (self.admin["agency_id"],))
                self.assertGreaterEqual(cur.fetchone()["n"], 1)

            s_ok, acc = call("POST", "/invitations/accept", body={"token": raw_token, "email": f"known-{email}"}, user=self.sales)
            self.assertEqual(s_ok, 200)
            self.assertTrue(acc["accepted"])

            s_reuse, _ = call("POST", "/invitations/accept", body={"token": raw_token, "email": f"known-{email}"}, user=self.sales)
            self.assertEqual(s_reuse, 409)
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.invitations WHERE id IN (%s, %s)", (inv["id"], inv_id))

    def test_a3_shared_inbox_rule(self):
        import uuid
        inbox_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO public.inboxes (id, agency_id, email_address, provider) VALUES (%s, %s, %s, 'gmail')",
                (inbox_id, self.admin["agency_id"], f"shared-{uuid.uuid4().hex[:6]}@example.com"),
            )
            cur.execute(
                "INSERT INTO public.user_inboxes (user_id, inbox_id) VALUES (%s, %s)",
                (self.admin["id"], inbox_id),
            )
            cur.execute(
                "SELECT id, agency_id, role FROM public.users WHERE agency_id <> %s LIMIT 1",
                (self.admin["agency_id"],),
            )
            other_user = cur.fetchone()
        try:
            s_ok, _ = call("GET", f"/integrations/inboxes/{inbox_id}/access", user=self.admin)
            self.assertEqual(s_ok, 200)
            s_unlinked, _ = call("GET", f"/integrations/inboxes/{inbox_id}/access", user=self.sales)
            self.assertEqual(s_unlinked, 403)
            s_other, _ = call("GET", f"/integrations/inboxes/{inbox_id}/access", user=other_user)
            self.assertEqual(s_other, 404)
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.user_inboxes WHERE inbox_id = %s", (inbox_id,))
                cur.execute("DELETE FROM public.inboxes WHERE id = %s", (inbox_id,))

    def test_a4_key_rotation_and_audit_log_fields(self):
        old_key = "old-test-key-1"
        new_key = "new-test-key-2"
        old_env = os.environ.get("TOKEN_ENCRYPTION_KEY")
        os.environ["TOKEN_ENCRYPTION_KEY"] = old_key
        try:
            enc = encrypt_token("secret-token-abc")
            rotated = rotate_token(enc, old_key, new_key)
            os.environ["TOKEN_ENCRYPTION_KEY"] = new_key
            self.assertEqual(decrypt_token(rotated), "secret-token-abc")
        finally:
            if old_env is not None:
                os.environ["TOKEN_ENCRYPTION_KEY"] = old_env

        sanitized = sanitize_audit_fields({"email": "a@example.com", "name": "A", "phone": "123", "token": "secret"})
        self.assertEqual(set(sanitized.keys()), {"email", "name", "phone"})

        status, logs = call("GET", "/integrations/audit-logs", user=self.admin)
        self.assertEqual(status, 200)
        self.assertNotIn("allowed_fields", logs)
        for row in logs["logs"]:
            self.assertTrue(set(row.keys()).issubset({"email", "name", "phone"}))

    def test_a4_duplicate_integration_upsert(self):
        user = self.sales
        try:
            s1, _ = call("POST", "/integrations/", body={"provider": "zoom", "token": "tok-1"}, user=user)
            s2, _ = call("POST", "/integrations/", body={"provider": "zoom", "token": "tok-2"}, user=user)
            self.assertEqual((s1, s2), (200, 200))
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT count(*) AS n FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (user["id"],))
                self.assertEqual(cur.fetchone()["n"], 1)
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (user["id"],))

    def test_a4_rotate_key_endpoint_and_rollback(self):
        s_forbidden, _ = call("POST", "/integrations/rotate-key", body={"old_key": "a", "new_key": "b"}, user=self.sales)
        self.assertEqual(s_forbidden, 403)

        old_key = f"old-{os.urandom(4).hex()}"
        new_key = f"new-{os.urandom(4).hex()}"
        old_env = os.environ.get("TOKEN_ENCRYPTION_KEY")
        os.environ["TOKEN_ENCRYPTION_KEY"] = old_key
        try:
            enc_good = encrypt_token("tok-good")
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO public.integrations (user_id, provider, encrypted_token) VALUES (%s, 'zoom', %s) ON CONFLICT (user_id, provider) DO UPDATE SET encrypted_token = EXCLUDED.encrypted_token",
                    (self.sales["id"], enc_good),
                )
            with owner_conn() as conn:
                rotated = rotate_all_integrations(conn, old_key, new_key)
                self.assertGreaterEqual(rotated, 1)

            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT encrypted_token FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (self.sales["id"],))
                stored = cur.fetchone()["encrypted_token"]
            os.environ["TOKEN_ENCRYPTION_KEY"] = new_key
            self.assertEqual(decrypt_token(bytes(stored)), "tok-good")

            with self.assertRaises(Exception):
                with owner_conn() as conn:
                    rotate_all_integrations(conn, "wrong-old-key", "another-key")
        finally:
            if old_env is not None:
                os.environ["TOKEN_ENCRYPTION_KEY"] = old_env
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.integrations WHERE user_id = %s AND provider = 'zoom'", (self.sales["id"],))


if __name__ == "__main__":
    unittest.main()


class InvitationPhase0Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def test_a2_wrong_person_alert_skips_when_test_recipients_unset(self):
        import hashlib, uuid
        from datetime import datetime, timedelta, timezone
        raw_token = f"tok-{uuid.uuid4().hex}"
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        inv_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO public.invitations (id, agency_id, email, role, token_hash, invited_by, expires_at) VALUES (%s, %s, %s, 'sales', %s, %s, %s)",
                (inv_id, self.admin["agency_id"], "expected@example.com", token_hash, self.admin["id"], datetime.now(timezone.utc) + timedelta(days=1)),
            )
        old_rec = os.environ.pop("TEST_RECIPIENTS", None)
        try:
            status, _ = call("POST", "/invitations/accept", body={"token": raw_token, "email": "wrong@example.com"}, user=self.sales)
            self.assertEqual(status, 403)
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT count(*) AS n FROM public.audit_logs WHERE agency_id = %s AND action = 'invite_wrong_person'", (self.admin["agency_id"],))
                self.assertGreaterEqual(cur.fetchone()["n"], 1)
        finally:
            if old_rec is not None:
                os.environ["TEST_RECIPIENTS"] = old_rec
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.invitations WHERE id = %s", (inv_id,))

    def test_a2_accept_creates_user_in_invited_agency(self):
        import hashlib, uuid
        from datetime import datetime, timedelta, timezone
        new_user_id = str(uuid.uuid4())
        email = f"new-invitee-{uuid.uuid4().hex[:6]}@example.com"
        raw_token = f"tok-{uuid.uuid4().hex}"
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        inv_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO auth.users (id, email) VALUES (%s, %s)", (new_user_id, email))
            cur.execute(
                "INSERT INTO public.invitations (id, agency_id, email, role, token_hash, invited_by, expires_at) VALUES (%s, %s, %s, 'tech', %s, %s, %s)",
                (inv_id, self.admin["agency_id"], email, token_hash, self.admin["id"], datetime.now(timezone.utc) + timedelta(days=1)),
            )
        try:
            caller = {"id": new_user_id, "agency_id": "00000000-0000-0000-0000-000000000000", "role": "sales"}
            status, acc = call("POST", "/invitations/accept", body={"token": raw_token, "email": email}, user=caller)
            self.assertEqual(status, 200)
            self.assertEqual(acc["agency_id"], str(self.admin["agency_id"]))
            self.assertEqual(acc["role"], "tech")
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT agency_id, role FROM public.users WHERE id = %s", (new_user_id,))
                u = cur.fetchone()
                self.assertEqual(str(u["agency_id"]), str(self.admin["agency_id"]))
                self.assertEqual(u["role"], "tech")
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.invitations WHERE id = %s", (inv_id,))
                cur.execute("DELETE FROM public.users WHERE id = %s", (new_user_id,))
                cur.execute("DELETE FROM auth.users WHERE id = %s", (new_user_id,))

    def test_a2_accept_updates_existing_user_to_invited_role(self):
        import hashlib, uuid
        from datetime import datetime, timedelta, timezone
        user_id = str(uuid.uuid4())
        email = f"existing-{uuid.uuid4().hex[:6]}@example.com"
        raw_token = f"tok-{uuid.uuid4().hex}"
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        inv_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO auth.users (id, email) VALUES (%s, %s)", (user_id, email))
            cur.execute("INSERT INTO public.users (id, agency_id, email, role) VALUES (%s, %s, %s, 'sales')", (user_id, self.admin["agency_id"], email))
            cur.execute(
                "INSERT INTO public.invitations (id, agency_id, email, role, token_hash, invited_by, expires_at) VALUES (%s, %s, %s, 'project_manager', %s, %s, %s)",
                (inv_id, self.admin["agency_id"], email, token_hash, self.admin["id"], datetime.now(timezone.utc) + timedelta(days=1)),
            )
        try:
            caller = {"id": user_id, "agency_id": self.admin["agency_id"], "role": "sales"}
            status, acc = call("POST", "/invitations/accept", body={"token": raw_token, "email": email}, user=caller)
            self.assertEqual(status, 200)
            self.assertEqual(acc["role"], "project_manager")
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.invitations WHERE id = %s", (inv_id,))
                cur.execute("DELETE FROM public.users WHERE id = %s", (user_id,))
                cur.execute("DELETE FROM auth.users WHERE id = %s", (user_id,))

    def test_a2_existing_user_in_other_agency_gets_409(self):
        import hashlib, uuid
        from datetime import datetime, timedelta, timezone
        agency_a = str(uuid.uuid4())
        agency_b = str(uuid.uuid4())
        user_id = str(uuid.uuid4())
        email = f"cross-{uuid.uuid4().hex[:6]}@example.com"
        raw_token = f"tok-{uuid.uuid4().hex}"
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        inv_id = str(uuid.uuid4())
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO public.agencies (id, name) VALUES (%s, %s), (%s, %s)", (agency_a, "TEST A", agency_b, "TEST B"))
            cur.execute("INSERT INTO auth.users (id, email) VALUES (%s, %s)", (user_id, email))
            cur.execute("INSERT INTO public.users (id, agency_id, email, role) VALUES (%s, %s, %s, 'sales')", (user_id, agency_a, email))
            cur.execute(
                "INSERT INTO public.invitations (id, agency_id, email, role, token_hash, invited_by, expires_at) VALUES (%s, %s, %s, 'tech', %s, %s, %s)",
                (inv_id, agency_b, email, token_hash, self.admin["id"], datetime.now(timezone.utc) + timedelta(days=1)),
            )
        try:
            caller = {"id": user_id, "agency_id": agency_a, "role": "sales"}
            status, _ = call("POST", "/invitations/accept", body={"token": raw_token, "email": email}, user=caller)
            self.assertEqual(status, 409)
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("SELECT agency_id, role FROM public.users WHERE id = %s", (user_id,))
                u = cur.fetchone()
                self.assertEqual(str(u["agency_id"]), agency_a)
                self.assertEqual(u["role"], "sales")
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.invitations WHERE id = %s", (inv_id,))
                cur.execute("DELETE FROM public.users WHERE id = %s", (user_id,))
                cur.execute("DELETE FROM auth.users WHERE id = %s", (user_id,))
                cur.execute("DELETE FROM public.agencies WHERE id IN (%s, %s)", (agency_a, agency_b))
