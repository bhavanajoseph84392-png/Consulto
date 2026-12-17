import unittest
import uuid

from tests.asgi_client import call, owner_conn, real_users


class ScopePhase5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.lead_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for lid in self.lead_ids:
                cur.execute("DELETE FROM public.scope_versions WHERE lead_id = %s", (lid,))
                cur.execute("DELETE FROM public.scope_locks WHERE lead_id = %s", (lid,))
                cur.execute("DELETE FROM public.leads WHERE id = %s", (lid,))

    def _create_lead(self):
        s, data = call(
            "POST", "/leads/",
            body={"full_name": "Scope Test", "company": "TestCo", "email": f"scope-{uuid.uuid4().hex[:8]}@example.com", "phone": "000", "status": "new"},
            user=self.sales,
        )
        self.assertEqual(s, 200)
        lid = data["lead"]["id"]
        self.lead_ids.append(lid)
        return lid

    def test_d2_d3_clashes_and_not_included(self):
        lid = self._create_lead()
        s1, c = call("POST", f"/scope/{lid}/clashes", body={"meeting_text": "Budget is $5000", "email_text": "Budget is $7000"}, user=self.sales)
        self.assertEqual(s1, 200)
        self.assertTrue(c["clash"])
        self.assertEqual(c["status"], "Pending Confirmation")

        s2, nq = call("POST", f"/scope/{lid}/not-included-and-questions", body={"text": "Mobile app is out of scope.\nWhat is the launch date?"}, user=self.sales)
        self.assertEqual(s2, 200)
        self.assertEqual(len(nq["out_of_scope"]), 1)
        self.assertEqual(len(nq["open_questions"]), 1)

    def test_d4_to_d8_versions_locks_and_409_conflict(self):
        lid = self._create_lead()
        s_ed, ed = call("PUT", f"/scope/{lid}/edit", body={"sections": {"overview": "V2"}, "expected_version": 1}, user=self.sales)
        self.assertEqual(s_ed, 200)
        self.assertTrue(ed["needs_confirmation"])
        self.assertEqual(ed["version_number"], 2)

        # Simultaneous edit with stale version -> 409
        s_stale, _ = call("PUT", f"/scope/{lid}/edit", body={"sections": {"overview": "Stale"}, "expected_version": 1}, user=self.sales)
        self.assertEqual(s_stale, 409)

        # Both locks -> read-only (409 on edit), then new-version unlocks
        call("POST", f"/scope/{lid}/lock", body={"lock_type": "sales"}, user=self.sales)
        s_lk, lk = call("POST", f"/scope/{lid}/lock", body={"lock_type": "tech"}, user=self.admin)
        self.assertEqual(s_lk, 200)
        self.assertTrue(lk["read_only"])

        s_ro, _ = call("PUT", f"/scope/{lid}/edit", body={"sections": {"overview": "Blocked"}, "expected_version": 2}, user=self.sales)
        self.assertEqual(s_ro, 409)

        s_nv, nv = call("POST", f"/scope/{lid}/new-version", user=self.sales)
        self.assertEqual(s_nv, 200)
        self.assertFalse(nv["sales_locked"])

        s_ver, vers = call("GET", f"/scope/{lid}/versions", user=self.sales)
        self.assertEqual(s_ver, 200)
        self.assertEqual(len(vers["versions"]), 1)


if __name__ == "__main__":
    unittest.main()

    def test_a1_d1_scope_section_role_mapping(self):
        lid = self._create_lead()
        tech_user = {"id": self.sales["id"], "agency_id": self.sales["agency_id"], "role": "tech"}
        pm_user = {"id": self.sales["id"], "agency_id": self.sales["agency_id"], "role": "project_manager"}

        s_tech_deny, _ = call("PUT", f"/scope/{lid}/edit", body={"sections": {"budget": "$5k"}, "expected_version": 1}, user=tech_user)
        self.assertEqual(s_tech_deny, 403)

        s_pm_ok, res = call("PUT", f"/scope/{lid}/edit", body={"sections": {"budget": "$5k"}, "expected_version": 1}, user=pm_user)
        self.assertEqual(s_pm_ok, 200)
        self.assertEqual(res["version_number"], 2)
