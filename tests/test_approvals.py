import unittest
import uuid

from tests.asgi_client import call, owner_conn, real_users


class ApprovalGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.lead_ids = []
        self.meeting_ids = []
        self.approval_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for approval_id in self.approval_ids:
                cur.execute("DELETE FROM public.approvals WHERE id = %s", (approval_id,))
            for lead_id in self.lead_ids:
                cur.execute("DELETE FROM public.approvals WHERE item_id IN (SELECT id FROM public.scope_of_work WHERE lead_id = %s)", (lead_id,))
                cur.execute("DELETE FROM public.scope_of_work WHERE lead_id = %s", (lead_id,))
                cur.execute("DELETE FROM public.transcripts WHERE meeting_id IN (SELECT id FROM public.meetings WHERE lead_id = %s)", (lead_id,))
                cur.execute("DELETE FROM public.meetings WHERE lead_id = %s", (lead_id,))
                cur.execute("DELETE FROM public.leads WHERE id = %s", (lead_id,))

    def _create_lead_scope(self):
        status, data = call(
            "POST", "/leads/",
            body={"full_name": "Test", "company": "TestCo", "email": f"approval-lead-{uuid.uuid4().hex[:8]}@example.com",
                  "phone": "000", "status": "new"},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        lead_id = data["lead"]["id"]
        self.lead_ids.append(lead_id)

        status, meeting = call(
            "POST", "/meetings/",
            body={"lead_id": lead_id, "title": "Test meeting", "starts_at": "2026-01-01T10:00:00Z"},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        self.meeting_ids.append(meeting["id"])
        self.assertEqual(meeting["lead_id"], lead_id)

        status, _ = call(
            "POST", f"/meetings/{meeting['id']}/transcripts",
            body={"source": "fathom", "external_id": "test-ext-1",
                  "raw_text": "Test overview line.\nWe need a feature. Budget is 1000. Timeline is 4 weeks."},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        status, scope = call("POST", "/scope/draft", body={"lead_id": lead_id, "meeting_id": meeting["id"]}, user=self.sales)
        self.assertEqual(status, 200)
        return lead_id, scope["sections"]

    def test_scope_final_requires_all_sections_approved(self):
        lead_id, sections = self._create_lead_scope()
        status, _ = call("GET", f"/scope/{lead_id}?final=true", user=self.sales)
        self.assertEqual(status, 403)

        for section in sections:
            status, created = call(
                "POST", "/approvals/",
                body={"item_type": "scope", "item_id": section["id"]}, user=self.sales,
            )
            self.assertEqual(status, 200)
            self.assertEqual(created["status"], "pending")
            self.approval_ids.append(created["id"])

            status, _ = call("POST", f"/approvals/{created['id']}/decide", body={"status": "approved"}, user=self.sales)
            self.assertEqual(status, 403)

            status, decided = call(
                "POST", f"/approvals/{created['id']}/decide", body={"status": "approved"}, user=self.admin,
            )
            self.assertEqual(status, 200)
            self.assertEqual(decided["status"], "approved")

        status, data = call("GET", f"/scope/{lead_id}?final=true", user=self.sales)
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "approved")

    def test_proposal_final_requires_approval(self):
        lead_id, _ = self._create_lead_scope()
        status, _ = call("POST", "/proposals/draft", body={"lead_id": lead_id, "final": True}, user=self.sales)
        self.assertEqual(status, 403)

        status, created = call(
            "POST", "/approvals/",
            body={"item_type": "draft", "item_id": lead_id}, user=self.sales,
        )
        self.assertEqual(status, 200)
        self.approval_ids.append(created["id"])
        status, _ = call("POST", f"/approvals/{created['id']}/decide", body={"status": "approved"}, user=self.admin)
        self.assertEqual(status, 200)

        status, data = call("POST", "/proposals/draft", body={"lead_id": lead_id, "final": True}, user=self.sales)
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "final")

    def test_approval_requires_existing_item_in_agency(self):
        status, _ = call(
            "POST", "/approvals/",
            body={"item_type": "estimate", "item_id": str(uuid.uuid4())}, user=self.sales,
        )
        self.assertEqual(status, 404)

    def test_decided_approval_cannot_be_decided_again(self):
        lead_id, sections = self._create_lead_scope()
        status, created = call(
            "POST", "/approvals/",
            body={"item_type": "scope", "item_id": sections[0]["id"]}, user=self.admin,
        )
        self.assertEqual(status, 200)
        self.approval_ids.append(created["id"])
        status, _ = call("POST", f"/approvals/{created['id']}/decide", body={"status": "rejected"}, user=self.admin)
        self.assertEqual(status, 200)
        status, _ = call("POST", f"/approvals/{created['id']}/decide", body={"status": "approved"}, user=self.admin)
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
