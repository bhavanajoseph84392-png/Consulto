import unittest
import uuid
from datetime import datetime, timedelta, timezone

from tests.asgi_client import call, owner_conn, real_users


class FollowUpPhase2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.lead_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for lead_id in self.lead_ids:
                cur.execute("DELETE FROM public.follow_ups WHERE lead_id = %s", (lead_id,))
                cur.execute("DELETE FROM public.leads WHERE id = %s", (lead_id,))

    def _create_lead(self):
        email = f"fu-{uuid.uuid4().hex[:8]}@example.com"
        s, data = call(
            "POST", "/leads/",
            body={"full_name": "Test Lead", "company": "TestCo", "email": email, "phone": "000", "status": "new"},
            user=self.sales,
        )
        self.assertEqual(s, 200)
        lead_id = data["lead"]["id"]
        self.lead_ids.append(lead_id)
        return lead_id, email

    def test_i8_i9_i10_test_clock_downtime_and_types(self):
        lead_id, _ = self._create_lead()
        t0 = datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc)
        s1, fu1 = call(
            "POST", "/follow-ups/",
            body={"lead_id": lead_id, "days_after": 1, "follow_up_type": "proposal", "now_override": t0.isoformat()},
            user=self.sales,
        )
        self.assertEqual(s1, 200)
        self.assertEqual(fu1["follow_up_type"], "proposal")

        s2, fu2 = call(
            "POST", "/follow-ups/",
            body={"lead_id": lead_id, "days_after": 3, "follow_up_type": "invoice", "now_override": t0.isoformat()},
            user=self.sales,
        )
        self.assertEqual(s2, 200)
        self.assertEqual(fu2["follow_up_type"], "invoice")

        # Simulate 3-day downtime: both 1-day and 3-day follow-ups are due
        from urllib.parse import quote
        t_after_downtime = quote((t0 + timedelta(days=3, hours=1)).isoformat())
        s_due, due = call("GET", f"/follow-ups/due?now_override={t_after_downtime}", user=self.sales)
        self.assertEqual(s_due, 200)
        due_ids = {r["id"] for r in due["due"]}
        self.assertIn(fu1["id"], due_ids)
        self.assertIn(fu2["id"], due_ids)

    def test_i5_alternate_email_and_thread_cancels_followup(self):
        lead_id, _ = self._create_lead()
        s1, _ = call("POST", "/follow-ups/", body={"lead_id": lead_id, "days_after": 1}, user=self.sales)
        self.assertEqual(s1, 200)

        s_rep, rep = call(
            "POST", "/replies/",
            body={"email": "alt-sender@example.com", "alternate_email": "alt-sender@example.com", "lead_id": lead_id},
            user=self.sales,
        )
        self.assertEqual(s_rep, 200)
        self.assertEqual(rep["cancelled_count"], 1)


if __name__ == "__main__":
    unittest.main()
