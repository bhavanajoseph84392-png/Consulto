import unittest
import uuid

from tests.asgi_client import call, owner_conn, real_users


class LessonsFromCorrectionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.correction_ids = []
        self.lesson_ids = []
        self.test_user_ids = []
        self.test_agency_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for lesson_id in self.lesson_ids:
                cur.execute("DELETE FROM public.lessons WHERE id = %s", (lesson_id,))
            for correction_id in self.correction_ids:
                cur.execute("DELETE FROM public.lessons WHERE correction_id = %s", (correction_id,))
                cur.execute("DELETE FROM public.ai_corrections WHERE id = %s", (correction_id,))
            for user_id in self.test_user_ids:
                cur.execute("DELETE FROM public.users WHERE id = %s", (user_id,))
                cur.execute("DELETE FROM auth.users WHERE id = %s", (user_id,))
            for agency_id in self.test_agency_ids:
                cur.execute("DELETE FROM public.agencies WHERE id = %s", (agency_id,))

    def _correction(self):
        status, data = call(
            "POST", "/lessons/corrections",
            body={"context_type": "email", "ai_output": "Test AI draft", "corrected_output": "Test corrected draft"},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        self.correction_ids.append(data["id"])
        return data["id"]

    def test_turn_correction_into_lesson_admin_only_and_idempotent(self):
        correction_id = self._correction()

        status, _ = call("POST", f"/lessons/from-correction/{correction_id}", user=self.sales)
        self.assertEqual(status, 403)

        status, lesson = call("POST", f"/lessons/from-correction/{correction_id}", user=self.admin)
        self.assertEqual(status, 200)
        self.lesson_ids.append(lesson["id"])
        self.assertEqual(lesson["correction_id"], correction_id)
        self.assertEqual(lesson["status"], "active")

        status, again = call("POST", f"/lessons/from-correction/{correction_id}", user=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(again["id"], lesson["id"])

        status, listing = call("GET", "/lessons/", user=self.sales)
        self.assertEqual(status, 200)
        self.assertIn(lesson["id"], {row["id"] for row in listing["lessons"]})

    def test_manual_lesson_requires_own_correction(self):
        correction_id = self._correction()
        status, _ = call("POST", "/lessons/", body={"correction_id": correction_id, "description": "x"}, user=self.sales)
        self.assertEqual(status, 403)
        status, lesson = call(
            "POST", "/lessons/",
            body={"correction_id": correction_id, "description": "Test lesson", "reason": "Test reason"},
            user=self.admin,
        )
        self.assertEqual(status, 200)
        self.lesson_ids.append(lesson["id"])
        status, _ = call(
            "POST", "/lessons/",
            body={"correction_id": str(uuid.uuid4()), "description": "Test lesson"}, user=self.admin,
        )
        self.assertEqual(status, 404)

    def test_correction_requires_sales_or_admin(self):
        status, _ = call(
            "POST", "/lessons/corrections",
            body={"context_type": "email", "ai_output": "a", "corrected_output": "b"},
            user={"id": self.sales["id"], "agency_id": self.sales["agency_id"], "role": "tech"},
        )
        self.assertEqual(status, 403)

    def test_h2_save_and_ignore_rules(self):
        status, corr = call(
            "POST", "/lessons/corrections",
            body={"context_type": "email", "ai_output": "Hello client, we will send the draft.", "corrected_output": "Hello client, we will send teh draft."},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        self.correction_ids.append(corr["id"])
        status, res = call("POST", f"/lessons/evaluate-correction/{corr['id']}", user=self.admin)
        self.assertEqual(status, 200)
        self.assertFalse(res["should_save"])
        self.assertEqual(res["reason_code"], "spelling_only")

        status_cs, res_cs = call("POST", f"/lessons/evaluate-correction/{corr['id']}?client_specific=true", user=self.admin)
        self.assertEqual(status_cs, 200)
        self.assertTrue(res_cs["should_save"])
        self.assertEqual(res_cs["reason_code"], "client_specific")

        corr2_id = self._correction()
        status, res2 = call("POST", f"/lessons/evaluate-correction/{corr2_id}", user=self.admin)
        self.assertEqual(status, 200)
        self.assertTrue(res2["should_save"])

    def test_h3_h4_relevant_selection_and_cap(self):
        c1 = self._correction()
        c2 = self._correction()
        unique_dt = f"email-{uuid.uuid4().hex[:8]}"
        _, l1 = call("POST", "/lessons/", body={"correction_id": c1, "description": "Email rule", "draft_type": unique_dt}, user=self.admin)
        _, l2 = call("POST", "/lessons/", body={"correction_id": c2, "description": "Scope rule", "draft_type": f"scope-{uuid.uuid4().hex[:8]}"}, user=self.admin)
        self.lesson_ids.extend([l1["id"], l2["id"]])

        status, res = call("GET", f"/lessons/relevant?draft_type={unique_dt}&limit=1", user=self.sales)
        self.assertEqual(status, 200)
        self.assertEqual(len(res["lessons"]), 1)
        self.assertEqual(res["lessons"][0]["id"], l1["id"])

    def test_h5_h6_h7_before_after_conflicts_removal_and_chart(self):
        c1 = self._correction()
        c2 = self._correction()
        status, ba = call("GET", f"/lessons/before-after/{c1}", user=self.sales)
        self.assertEqual(status, 200)
        self.assertNotIn("improved", ba)
        self.assertEqual(ba["changed_words"], ["- AI", "+ corrected"])
        self.assertEqual(ba["edit_rate"], 0.67)

        unique_ctx = f"cmp-{uuid.uuid4().hex[:8]}"
        _, few = call("GET", f"/lessons/draft-comparison?draft_type={unique_ctx}", user=self.sales)
        self.assertFalse(few["improved"])
        self.assertIn("message", few)

        for ai_txt, corr_txt in [
            ("one two three four", "one five six four"),
            ("one two three four", "one five six four"),
            ("one two three four", "one two three four"),
            ("one two three four", "one two three four"),
        ]:
            _, c = call("POST", "/lessons/corrections", body={"context_type": unique_ctx, "ai_output": ai_txt, "corrected_output": corr_txt}, user=self.sales)
            self.correction_ids.append(c["id"])
        s_cmp, cmp_res = call("GET", f"/lessons/draft-comparison?draft_type={unique_ctx}", user=self.sales)
        self.assertEqual(s_cmp, 200)
        self.assertTrue(cmp_res["improved"])
        self.assertGreater(cmp_res["first_half_avg"], cmp_res["second_half_avg"])

        _, l1 = call("POST", "/lessons/", body={"correction_id": c1, "description": "Prefer concise A", "draft_type": "email"}, user=self.admin)
        _, l2 = call("POST", "/lessons/", body={"correction_id": c2, "description": "Prefer concise B", "draft_type": "email"}, user=self.admin)
        _, l3 = call("POST", "/lessons/", body={"correction_id": c2, "description": "Keep tone", "draft_type": "scope"}, user=self.admin)
        self.lesson_ids.extend([l1["id"], l2["id"], l3["id"]])

        status, conflicts = call("GET", "/lessons/conflicts", user=self.admin)
        self.assertEqual(status, 200)
        pairs = {frozenset(c["lesson_ids"]) for c in conflicts["conflicts"]}
        self.assertIn(frozenset([l1["id"], l2["id"]]), pairs)
        self.assertNotIn(frozenset([l1["id"], l3["id"]]), pairs)

        status, removed = call("DELETE", f"/lessons/{l1['id']}", user=self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(removed["status"], "inactive")

        status, rel = call("GET", "/lessons/relevant?draft_type=email&limit=50", user=self.sales)
        self.assertEqual(status, 200)
        self.assertNotIn(l1["id"], {row["id"] for row in rel["lessons"]})

        status, chart = call("GET", "/lessons/edits-over-time", user=self.sales)
        self.assertEqual(status, 200)
        self.assertTrue(len(chart["series"]) >= 1)
        self.assertIn("avg_edit_rate", chart["series"][0])

    def test_agency_isolation_for_new_get_endpoints(self):
        agency_b_id = str(uuid.uuid4())
        user_b_id = str(uuid.uuid4())
        email_b = f"test.agencyb.admin.{uuid.uuid4().hex[:6]}@example.com"
        self.test_agency_ids.append(agency_b_id)
        self.test_user_ids.append(user_b_id)
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO public.agencies (id, name) VALUES (%s, %s)", (agency_b_id, "TEST agency B"))
            cur.execute("INSERT INTO auth.users (id, email) VALUES (%s, %s)", (user_b_id, email_b))
            cur.execute(
                "INSERT INTO public.users (id, agency_id, email, role) VALUES (%s, %s, %s, 'admin')",
                (user_b_id, agency_b_id, email_b),
            )
        other_admin = {"id": user_b_id, "agency_id": agency_b_id, "role": "admin"}

        _, corr_a = call("POST", "/lessons/corrections", body={"context_type": "email", "ai_output": "A1", "corrected_output": "A2"}, user=self.admin)
        self.correction_ids.append(corr_a["id"])
        _, la1 = call("POST", "/lessons/", body={"correction_id": corr_a["id"], "description": "Prefer A email", "draft_type": "email"}, user=self.admin)
        _, la2 = call("POST", "/lessons/", body={"correction_id": corr_a["id"], "description": "Prefer A prop", "draft_type": "proposal"}, user=self.admin)
        self.lesson_ids.extend([la1["id"], la2["id"]])

        _, corr_b = call("POST", "/lessons/corrections", body={"context_type": "email", "ai_output": "B1", "corrected_output": "B2"}, user=other_admin)
        self.correction_ids.append(corr_b["id"])
        _, lb1 = call("POST", "/lessons/", body={"correction_id": corr_b["id"], "description": "Prefer B email", "draft_type": "email"}, user=other_admin)
        self.lesson_ids.append(lb1["id"])

        s_rel, rel = call("GET", "/lessons/relevant?draft_type=email&limit=50", user=other_admin)
        self.assertEqual(s_rel, 200)
        rel_ids = {r["id"] for r in rel["lessons"]}
        self.assertIn(lb1["id"], rel_ids)
        self.assertNotIn(la1["id"], rel_ids)
        self.assertNotIn(la2["id"], rel_ids)

        s_conf, conf = call("GET", "/lessons/conflicts", user=other_admin)
        self.assertEqual(s_conf, 200)
        conf_ids = {lid for c in conf["conflicts"] for lid in c["lesson_ids"]}
        self.assertNotIn(la1["id"], conf_ids)
        self.assertNotIn(la2["id"], conf_ids)

        s_ba, _ = call("GET", f"/lessons/before-after/{corr_a['id']}", user=other_admin)
        self.assertEqual(s_ba, 404)

        s_chart, chart = call("GET", "/lessons/edits-over-time", user=other_admin)
        self.assertEqual(s_chart, 200)
        self.assertGreaterEqual(sum(p["count"] for p in chart["series"]), 1)

    def test_h2_client_specific_edit(self):
        status, corr = call(
            "POST", "/lessons/corrections",
            body={"context_type": "email", "ai_output": "Hello client, we will send the draft.", "corrected_output": "Hello client, we will send teh draft."},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        self.correction_ids.append(corr["id"])
        status_cs, res_cs = call("POST", f"/lessons/evaluate-correction/{corr['id']}?client_specific=true&client_name=AcmeCo", user=self.admin)
        self.assertEqual(status_cs, 200)
        self.assertTrue(res_cs["should_save"])
        self.assertEqual(res_cs["reason_code"], "client_specific")
        self.assertIn("[client: AcmeCo]", res_cs["reason"])

        status_no, res_no = call("POST", f"/lessons/evaluate-correction/{corr['id']}?client_specific=false&client_name=AcmeCo", user=self.admin)
        self.assertEqual(status_no, 200)
        self.assertFalse(res_no["should_save"])
        self.assertIsNone(res_no["reason"])

    def test_h5_edit_rate_and_draft_comparison(self):
        unique_ctx = f"cmp-{uuid.uuid4().hex[:8]}"
        _, few = call("GET", f"/lessons/draft-comparison?draft_type={unique_ctx}", user=self.sales)
        self.assertFalse(few["improved"])
        self.assertIn("message", few)
        for ai_txt, corr_txt in [
            ("one two three four", "one five six four"),
            ("one two three four", "one five six four"),
            ("one two three four", "one two three four"),
            ("one two three four", "one two three four"),
        ]:
            _, c = call("POST", "/lessons/corrections", body={"context_type": unique_ctx, "ai_output": ai_txt, "corrected_output": corr_txt}, user=self.sales)
            self.correction_ids.append(c["id"])
        s_cmp, cmp_res = call("GET", f"/lessons/draft-comparison?draft_type={unique_ctx}", user=self.sales)
        self.assertEqual(s_cmp, 200)
        self.assertTrue(cmp_res["improved"])
        self.assertGreater(cmp_res["first_half_avg"], cmp_res["second_half_avg"])


if __name__ == "__main__":
    unittest.main()
