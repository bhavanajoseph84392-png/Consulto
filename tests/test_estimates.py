import unittest

from tests.asgi_client import call, owner_conn, real_users


class EstimatesAndPriceRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def test_price_rule_admin_only_and_round_trip(self):
        agency_id = self.admin["agency_id"]
        with owner_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id, hourly_rate, taxes, discount_limits FROM public.price_rules WHERE agency_id = %s LIMIT 1",
                (agency_id,),
            )
            before = cur.fetchone()

        status, _ = call(
            "PUT", "/estimates/price-rules",
            body={"hourly_rate": 100, "taxes": 5, "discount_limits": 10}, user=self.sales,
        )
        self.assertEqual(status, 403)
        status, _ = call("GET", "/estimates/price-rules", user=self.sales)
        self.assertEqual(status, 403)

        try:
            status, data = call(
                "PUT", "/estimates/price-rules",
                body={"hourly_rate": 100, "taxes": 5, "discount_limits": 10}, user=self.admin,
            )
            self.assertEqual(status, 200)
            self.assertEqual(float(data["hourly_rate"]), 100.0)
            status, data = call("GET", "/estimates/price-rules", user=self.admin)
            self.assertEqual(status, 200)
            self.assertEqual(float(data["taxes"]), 5.0)
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                if before is None:
                    cur.execute("DELETE FROM public.price_rules WHERE agency_id = %s", (agency_id,))
                else:
                    cur.execute(
                        "UPDATE public.price_rules SET hourly_rate=%s, taxes=%s, discount_limits=%s WHERE id=%s",
                        (before["hourly_rate"], before["taxes"], before["discount_limits"], before["id"]),
                    )

    def test_estimate_create_and_list(self):
        status, created = call(
            "POST", "/estimates/",
            body={"feature_name": "Test feature", "project_details": "Test details",
                  "original_ai_estimate": 12, "updated_hours": 10},
            user=self.sales,
        )
        self.assertEqual(status, 200)
        estimate_id = created["id"]
        try:
            status, listing = call("GET", "/estimates/", user=self.admin)
            self.assertEqual(status, 200)
            self.assertIn(estimate_id, {row["id"] for row in listing["estimates"]})
        finally:
            with owner_conn() as conn, conn.cursor() as cur:
                cur.execute("DELETE FROM public.estimates WHERE id = %s", (estimate_id,))

    def test_estimate_rejects_foreign_correction(self):
        import uuid
        status, _ = call(
            "POST", "/estimates/",
            body={"feature_name": "Test feature", "correction_id": str(uuid.uuid4())},
            user=self.admin,
        )
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()


class EstimatesPhase6Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.estimate_ids = []
        self.approval_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for aid in self.approval_ids:
                cur.execute("DELETE FROM public.approvals WHERE id = %s", (aid,))
            for eid in self.estimate_ids:
                cur.execute("DELETE FROM public.estimates WHERE id = %s", (eid,))

    def test_e4_e5_discount_approval_and_scope_change(self):
        call("PUT", "/estimates/price-rules", body={"hourly_rate": 100, "taxes": 0, "discount_limits": 10}, user=self.admin)
        s, est = call("POST", "/estimates/", body={"feature_name": "Auth", "updated_hours": 10}, user=self.sales)
        self.assertEqual(s, 200)
        self.estimate_ids.append(est["id"])

        # E4: within limit
        s_ok, r_ok = call("POST", "/estimates/discount-check", body={"estimate_id": est["id"], "requested_discount": 10}, user=self.sales)
        self.assertEqual(s_ok, 200)
        self.assertTrue(r_ok["approved"])

        # E4: over limit -> pending approval
        s_over, r_over = call("POST", "/estimates/discount-check", body={"estimate_id": est["id"], "requested_discount": 25}, user=self.sales)
        self.assertEqual(s_over, 200)
        self.assertFalse(r_over["approved"])
        self.assertEqual(r_over["status"], "pending")
        self.approval_ids.append(r_over["approval_id"])

        # E5: scope change creates new estimate linked to old
        s_sc, r_sc = call("POST", "/estimates/on-scope-change", body={"old_estimate_id": est["id"], "feature_name": "Auth v2", "updated_hours": 15}, user=self.sales)
        self.assertEqual(s_sc, 200)
        self.assertEqual(r_sc["old_estimate_id"], est["id"])
        self.estimate_ids.append(r_sc["new_estimate"]["id"])
