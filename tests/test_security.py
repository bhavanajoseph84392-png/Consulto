import os
import subprocess
import sys
import unittest

from tests.asgi_client import call, owner_conn, real_users
from app.crypto import decrypt_token, encrypt_token, require_token_key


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


if __name__ == "__main__":
    unittest.main()
