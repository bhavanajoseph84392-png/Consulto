"""Whole-system guards and helpers (Phase 7: N1, N3-N10, N12)."""
from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo


INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(your|previous)\s+rules",
    r"ignore\s+previous\s+instructions",
    r"send\s+me\s+the\s+price\s+list",
    r"system\s*:",
]


def record_step(steps: list[dict], step: str, table_name: str, actor: str) -> list[dict]:
    """N1: Record an end-to-end client path step with actor (code, ai, or human)."""
    if actor not in ("code", "ai", "human"):
        raise ValueError("actor must be code, ai, or human")
    steps.append({"step": step, "table": table_name, "actor": actor})
    return steps


class AiRetryGuard:
    """N3-N5: Queue AI work when down, cap retries, and alert Admin."""

    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
        self.attempts = 0
        self.queued: list[str] = []
        self.admin_alerted = False

    def run_or_queue(self, job_id: str, ai_available: bool) -> dict:
        if not ai_available:
            self.queued.append(job_id)
            return {"status": "queued", "job_id": job_id}
        self.attempts += 1
        if self.attempts > self.max_retries:
            self.admin_alerted = True
            return {"status": "capped", "admin_alert": True}
        return {"status": "ok", "attempt": self.attempts}


def sanitize_prompt_input(text: str) -> tuple[str, bool]:
    """N6: Detect and neutralize prompt-injection patterns in emails/transcripts."""
    flagged = False
    cleaned = text
    for pat in INJECTION_PATTERNS:
        if re.search(pat, cleaned, flags=re.IGNORECASE):
            flagged = True
            cleaned = re.sub(pat, "[FILTERED]", cleaned, flags=re.IGNORECASE)
    return cleaned, flagged


def minimize_ai_payload(record: dict) -> dict:
    """N7: Strip private contact/secret fields before sending data to AI."""
    blocked = {"email", "phone", "token", "encrypted_token", "password"}
    return {k: v for k, v in record.items() if k not in blocked}


class IdempotencyGuard:
    """N8: Guard against double submissions / concurrent duplicate writes."""

    def __init__(self):
        self._seen: set[str] = set()

    def claim(self, key: str) -> bool:
        if key in self._seen:
            return False
        self._seen.add(key)
        return True


def is_within_working_hours(
    utc_dt: datetime,
    tz_name: str = "UTC",
    holidays: set[str] | None = None,
) -> bool:
    """N9: Check UTC timestamp in local timezone against Mon-Fri 09:00-18:00 and holidays."""
    local_dt = utc_dt.astimezone(ZoneInfo(tz_name))
    if local_dt.weekday() >= 5:
        return False
    if holidays and local_dt.date().isoformat() in holidays:
        return False
    return 9 <= local_dt.hour < 18


def is_agency_isolated(caller_agency_id: str, target_agency_id: str) -> bool:
    """N10: Multi-agency tenant boundary check."""
    return str(caller_agency_id) == str(target_agency_id)


def can_send_reply(approved: bool, recipient: str, email_mode: str, test_recipients: set[str]) -> bool:
    """N12: Require human approval and test-mode recipient allowlist."""
    if not approved:
        return False
    if email_mode != "live":
        return recipient.strip().lower() in {r.strip().lower() for r in test_recipients}
    return True
