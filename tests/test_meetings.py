import unittest
import uuid
from datetime import datetime, timezone

from app.meetings import chunk_transcript, filter_hallucinated_points
from tests.asgi_client import call, owner_conn, real_users


class MeetingsPhase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        users = real_users()
        cls.admin = users["admin"]
        cls.sales = users["sales"]

    def setUp(self):
        self.meeting_ids = []

    def tearDown(self):
        with owner_conn() as conn, conn.cursor() as cur:
            for mid in self.meeting_ids:
                cur.execute("DELETE FROM public.transcripts WHERE meeting_id = %s", (mid,))
                cur.execute("DELETE FROM public.meetings WHERE id = %s", (mid,))

    def _create_meeting(self, title="Discovery Call"):
        s, m = call(
            "POST", "/meetings/",
            body={"title": title, "starts_at": "2026-02-01T10:00:00Z"},
            user=self.admin,
        )
        self.assertEqual(s, 200)
        self.meeting_ids.append(m["id"])
        return m["id"]

    def test_c2_fuzzy_calendar_match(self):
        mid = self._create_meeting(title="Acme Discovery Call")
        s, res = call(
            "POST", "/meetings/match",
            body={"title": "Acme Discovry Call", "starts_at": "2026-02-01T10:15:00Z"},
            user=self.sales,
        )
        self.assertEqual(s, 200)
        self.assertTrue(res["matched"])
        self.assertEqual(res["meeting"]["id"], mid)

    def test_c3_to_c8_merge_dedupe_clash_and_missing_speaker(self):
        mid = self._create_meeting()
        call(
            "POST", f"/meetings/{mid}/transcripts",
            body={"source": "zoom", "external_id": f"z-{uuid.uuid4().hex[:6]}", "raw_text": "Alice: Budget is $5000.\nAlice: Need login page."},
            user=self.admin,
        )
        call(
            "POST", f"/meetings/{mid}/transcripts",
            body={"source": "fathom", "external_id": f"f-{uuid.uuid4().hex[:6]}", "raw_text": "Speaker 1: Budget is $8000.\nBob: Need dashboard."},
            user=self.admin,
        )
        s, res = call("POST", f"/meetings/{mid}/process", user=self.sales)
        self.assertEqual(s, 200)
        self.assertTrue(res["budget_clash"])
        self.assertEqual(res["budget_status"], "Pending Confirmation")
        self.assertTrue(res["missing_speaker_flag"])
        texts = " ".join(p["text"] for p in res["points"])
        self.assertIn("login page", texts)
        self.assertIn("dashboard", texts)

    def test_c9_c10_chunking_and_hallucination_rejection(self):
        chunks = chunk_transcript("A" * 1200, chunk_size=500, overlap=50)
        self.assertEqual(len(chunks), 3)
        res = filter_hallucinated_points(
            ["Build login page", "Add quantum blockchain"],
            "Client asked to build login page.",
        )
        self.assertEqual(res["accepted"], ["Build login page"])
        self.assertEqual(res["rejected_for_review"], ["Add quantum blockchain"])


if __name__ == "__main__":
    unittest.main()
