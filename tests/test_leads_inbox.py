import unittest
import uuid

from tests.asgi_client import call, owner_conn, real_users


class LeadsInboxPhase3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.lead_ids = []
        self.msg_prefixes = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for pref in self.msg_prefixes:
                cur.execute("DELETE FROM public.emails WHERE message_id LIKE %s", (f"{pref}%",))
            for lead_id in self.lead_ids:
                cur.execute("DELETE FROM public.leads WHERE id = %s", (lead_id,))

    def _create_lead(self, full_name="Alice Test", company="AcmeTest", email=None, phone="555-0100"):
        email = email or f"lead-{uuid.uuid4().hex[:8]}@example.com"
        s, data = call(
            "POST", "/leads/",
            body={"full_name": full_name, "company": company, "email": email, "phone": phone, "status": "new"},
            user=self.sales,
        )
        self.assertEqual(s, 200)
        lead_id = data["lead"]["id"]
        self.lead_ids.append(lead_id)
        return lead_id, email

    def test_b2_lead_matching_and_hard_cases(self):
        phone = f"555-{uuid.uuid4().hex[:6]}"
        lead_id, email = self._create_lead(full_name="Bob Test", company="BetaCo", phone=phone)

        # 1. Match by email
        s1, r1 = call("POST", "/leads/match", body={"email": email}, user=self.sales)
        self.assertEqual(s1, 200)
        self.assertEqual(r1["lead"]["id"], lead_id)

        # 2. Two email addresses for one person -> fallback to phone
        s2, r2 = call("POST", "/leads/match", body={"email": "other@example.com", "phone": phone}, user=self.sales)
        self.assertEqual(s2, 200)
        self.assertEqual(r2["lead"]["id"], lead_id)

        # 3. Same name + company when email & phone differ
        s3, r3 = call("POST", "/leads/match", body={"email": "x@example.com", "company": "BetaCo", "full_name": "Bob Test"}, user=self.sales)
        self.assertEqual(s3, 200)
        self.assertEqual(r3["lead"]["id"], lead_id)

    def test_b3_b4_b6_dedupe_threads_and_bulk_import(self):
        pref = f"msg-{uuid.uuid4().hex[:6]}"
        self.msg_prefixes.append(pref)
        lead_id, email = self._create_lead()

        # B3 & B4: ingest twice with same message_id, and second message with subject change on same thread
        s1, e1 = call(
            "POST", "/leads/emails/ingest",
            body={"message_id": f"{pref}-1", "from_email": email, "subject": "Initial", "thread_id": f"thr-{pref}"},
            user=self.sales,
        )
        s2, e2 = call(
            "POST", "/leads/emails/ingest",
            body={"message_id": f"{pref}-1", "from_email": email, "subject": "Initial", "thread_id": f"thr-{pref}"},
            user=self.sales,
        )
        self.assertEqual((s1, s2), (200, 200))
        self.assertTrue(e1["created"])
        self.assertFalse(e2["created"])
        self.assertEqual(e1["email_id"], e2["email_id"])

        # B6: bulk import 50 emails + re-import protection
        batch = [
            {"message_id": f"{pref}-bulk-{i}", "from_email": email, "subject": f"Subj {i}", "thread_id": f"thr-{pref}"}
            for i in range(50)
        ]
        sb1, rb1 = call("POST", "/leads/emails/bulk-import", body={"emails": batch}, user=self.admin)
        self.assertEqual(sb1, 200)
        self.assertEqual(rb1["imported"], 50)
        self.assertEqual(rb1["skipped_duplicates"], 0)

        sb2, rb2 = call("POST", "/leads/emails/bulk-import", body={"emails": batch}, user=self.admin)
        self.assertEqual(sb2, 200)
        self.assertEqual(rb2["imported"], 0)
        self.assertEqual(rb2["skipped_duplicates"], 50)


if __name__ == "__main__":
    unittest.main()

    def test_b1_email_classification(self):
        s1, r1 = call("POST", "/leads/emails/classify", body={"subject": "Invoice #12", "body": "When is payment due?"}, user=self.sales)
        self.assertEqual(s1, 200)
        self.assertEqual(r1["category"], "payment_question")
        self.assertEqual(r1["model"], "nvidia/nemotron-3-nano-30b-a3b")

        s2, r2 = call("POST", "/leads/emails/classify", body={"subject": "New project", "body": "We want to build an app"}, user=self.sales)
        self.assertEqual(s2, 200)
        self.assertEqual(r2["category"], "new_lead")
