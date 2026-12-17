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

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for lesson_id in self.lesson_ids:
                cur.execute("DELETE FROM public.lessons WHERE id = %s", (lesson_id,))
            for correction_id in self.correction_ids:
                cur.execute("DELETE FROM public.lessons WHERE correction_id = %s", (correction_id,))
                cur.execute("DELETE FROM public.ai_corrections WHERE id = %s", (correction_id,))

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


if __name__ == "__main__":
    unittest.main()
