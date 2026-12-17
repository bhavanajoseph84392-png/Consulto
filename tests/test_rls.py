import unittest
import uuid

import psycopg

from tests.asgi_client import call, owner_conn, real_users, test_email
from app.db import connect_as


class RlsApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, agency_id, role FROM public.users
                WHERE agency_id <> %s AND role = 'admin' LIMIT 1
                """,
                (cls.admin["agency_id"],),
            )
            cls.other_admin = cur.fetchone()
            cur.execute("SELECT count(*) AS n FROM public.leads")
            cls.total_leads = cur.fetchone()["n"]

    def test_api_queries_run_as_non_owner_role(self):
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT relowner::regrole::text AS owner FROM pg_class WHERE oid = 'public.leads'::regclass")
            self.assertEqual(cur.fetchone()["owner"], "postgres")
            cur.execute("SELECT rolbypassrls, rolsuper FROM pg_roles WHERE rolname = 'consulto_app'")
            role = cur.fetchone()
            self.assertFalse(role["rolbypassrls"])
            self.assertFalse(role["rolsuper"])

        status, data = call("GET", "/leads/", user=self.admin)
        self.assertEqual(status, 200)
        self.assertTrue(all(lead["agency_id"] == str(self.admin["agency_id"]) for lead in data["leads"]))

    def test_agencies_are_isolated(self):
        status1, data1 = call("GET", "/leads/", user=self.admin)
        status2, data2 = call("GET", "/leads/", user=self.other_admin)
        self.assertEqual((status1, status2), (200, 200))
        ids1 = {lead["id"] for lead in data1["leads"]}
        ids2 = {lead["id"] for lead in data2["leads"]}
        self.assertEqual(ids1 & ids2, set())
        self.assertEqual(len(ids1) + len(ids2), self.total_leads)

    def test_unknown_user_claim_sees_nothing(self):
        with connect_as(uuid.uuid4()) as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM public.leads")
            self.assertEqual(cur.fetchone()["n"], 0)
            cur.execute("SELECT count(*) AS n FROM public.users")
            self.assertEqual(cur.fetchone()["n"], 0)

    def test_rls_blocks_cross_agency_insert(self):
        with connect_as(self.admin["id"]) as conn, conn.cursor() as cur:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                cur.execute(
                    "INSERT INTO public.leads (agency_id, full_name, email) VALUES (%s, %s, %s)",
                    (self.other_admin["agency_id"], "Test", test_email("rls-deny")),
                )
            conn.rollback()

    def test_created_lead_invisible_to_other_agency(self):
        email = test_email("rls-lead")
        status, data = call(
            "POST",
            "/leads/",
            body={"full_name": "Test", "company": "TestCo", "email": email, "phone": "000", "status": "new"},
            user=self.admin,
        )
        self.assertEqual(status, 200)
        lead_id = data["lead"]["id"]
        try:
            status2, data2 = call("GET", "/leads/", user=self.other_admin)
            self.assertEqual(status2, 200)
            self.assertNotIn(lead_id, {lead["id"] for lead in data2["leads"]})
            status3, _ = call("PATCH", f"/leads/{lead_id}", body={"status": "active"}, user=self.other_admin)
            self.assertEqual(status3, 404)
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.leads WHERE id = %s", (lead_id,))

    def test_sales_refused_admin_only_actions(self):
        cases = [
            ("GET", "/invitations/", None),
            ("POST", "/invitations/", {"email": test_email("invite-deny"), "role": "sales"}),
            ("PUT", "/estimates/price-rules", {"hourly_rate": 1, "taxes": 0, "discount_limits": 0}),
            ("GET", "/estimates/price-rules", None),
            ("PUT", "/follow-up-settings/", {"follow_up_days": [1, 3]}),
            ("POST", "/follow-up-templates/", {"name": "t", "day_offset": 1, "body": "b"}),
            ("POST", "/replies/check-inbox/", None),
            ("POST", "/invoices/", {"amount_cents": 1, "customer_email": test_email("inv-deny")}),
        ]
        for method, path, body in cases:
            with self.subTest(path=path):
                status, _ = call(method, path, body=body, user=self.sales)
                self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
