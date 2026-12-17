import hashlib
import hmac
import unittest

from tests.asgi_client import call


class PmConnectorTests(unittest.TestCase):
    def setUp(self):
        self.user = {"id": "00000000-0000-0000-0000-000000000001", "agency_id": "11111111-1111-1111-1111-111111111111", "role": "admin"}

    def test_pm_cards_create_comment_move_and_board_guard(self):
        s_bad, _ = call("POST", "/pm/cards", body={"board_id": "live-board", "title": "Nope"}, user=self.user)
        self.assertEqual(s_bad, 403)

        s_ok, card = call("POST", "/pm/cards", body={"board_id": "test-board-1", "title": "Build login"}, user=self.user)
        self.assertEqual(s_ok, 200)

        s_com, com = call("POST", f"/pm/cards/{card['id']}/comment", body={"text": "Looks good"}, user=self.user)
        self.assertEqual(s_com, 200)
        self.assertEqual(com["comments_count"], 1)

        s_mv, mv = call("PATCH", f"/pm/cards/{card['id']}/move", body={"list_name": "In Progress"}, user=self.user)
        self.assertEqual(s_mv, 200)
        self.assertEqual(mv["list_name"], "In Progress")

    def test_pm_webhook_signature_dedupe_and_classification(self):
        event_id = "evt-pm-1"
        sig = hmac.new(b"test-webhook-secret", event_id.encode(), hashlib.sha256).hexdigest()

        s_bad, _ = call("POST", "/pm/webhooks", body={"event_id": event_id, "event_type": "comment", "comment_text": "bug"}, headers={"X-PM-Signature": "bad"})
        self.assertEqual(s_bad, 401)

        s1, r1 = call("POST", "/pm/webhooks", body={"event_id": event_id, "event_type": "comment", "comment_text": "Login is broken"}, headers={"X-PM-Signature": sig})
        self.assertEqual(s1, 200)
        self.assertEqual(r1["status"], "processed")
        self.assertEqual(r1["category"], "bug")

        s2, r2 = call("POST", "/pm/webhooks", body={"event_id": event_id, "event_type": "comment", "comment_text": "Login is broken"}, headers={"X-PM-Signature": sig})
        self.assertEqual(s2, 200)
        self.assertEqual(r2["status"], "duplicate_ignored")


if __name__ == "__main__":
    unittest.main()
