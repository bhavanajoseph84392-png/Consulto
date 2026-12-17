"""Project-management connector (Trello test-mode outbound + webhook inbound)."""
import hashlib
import hmac
import os
from typing import Literal

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user

router = APIRouter(prefix="/pm", tags=["Project Management"])

_SEEN_EVENTS: set[str] = set()
_CARDS: dict[str, dict] = {}


def _require_test_board(board_id: str) -> None:
    allowed = os.environ.get("TRELLO_TEST_BOARD_ID", "test-board-1").strip()
    if board_id != allowed:
        raise HTTPException(status_code=403, detail="Only the configured test board is allowed")


class CardCreateIn(BaseModel):
    board_id: str = "test-board-1"
    list_name: Literal["To Do", "In Progress", "Review", "Done"] = "To Do"
    title: str
    description: str = ""


class CardCommentIn(BaseModel):
    text: str


class CardMoveIn(BaseModel):
    list_name: Literal["To Do", "In Progress", "Review", "Done"]


@router.post("/cards")
def create_pm_card(body: CardCreateIn = Body(...), current_user: dict = Depends(get_current_user)):
    """Create a project-management card on the allowlisted test board."""
    _require_test_board(body.board_id)
    card_id = f"card-{len(_CARDS) + 1}"
    card = {
        "id": card_id,
        "agency_id": str(current_user["agency_id"]),
        "board_id": body.board_id,
        "list_name": body.list_name,
        "title": body.title,
        "description": body.description,
        "comments": [],
    }
    _CARDS[card_id] = card
    return card


@router.post("/cards/{card_id}/comment")
def comment_pm_card(card_id: str, body: CardCommentIn = Body(...), current_user: dict = Depends(get_current_user)):
    """Post a comment to a project-management card."""
    card = _CARDS.get(card_id)
    if not card or card["agency_id"] != str(current_user["agency_id"]):
        raise HTTPException(status_code=404, detail="Card not found")
    card["comments"].append(body.text)
    return {"card_id": card_id, "comments_count": len(card["comments"])}


@router.patch("/cards/{card_id}/move")
def move_pm_card(card_id: str, body: CardMoveIn = Body(...), current_user: dict = Depends(get_current_user)):
    """Move a project-management card to another list."""
    card = _CARDS.get(card_id)
    if not card or card["agency_id"] != str(current_user["agency_id"]):
        raise HTTPException(status_code=404, detail="Card not found")
    card["list_name"] = body.list_name
    return {"card_id": card_id, "list_name": card["list_name"]}


class PmWebhookIn(BaseModel):
    event_id: str
    event_type: str
    comment_text: str = ""


def classify_pm_comment(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ("bug", "broken", "error", "crash")):
        return "bug"
    if any(k in lower for k in ("new feature", "quote", "add ", "extra")):
        return "new_change"
    return "small_edit"


@router.post("/webhooks")
def receive_pm_webhook(
    body: PmWebhookIn = Body(...),
    x_pm_signature: str | None = Header(default=None),
):
    """Receive and verify project-management webhooks with event_id deduplication."""
    secret = os.environ.get("PM_WEBHOOK_SECRET", "test-webhook-secret")
    expected = hmac.new(secret.encode(), body.event_id.encode(), hashlib.sha256).hexdigest()
    if not x_pm_signature or not hmac.compare_digest(x_pm_signature, expected):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")
    if body.event_id in _SEEN_EVENTS:
        return {"status": "duplicate_ignored", "event_id": body.event_id}
    _SEEN_EVENTS.add(body.event_id)
    return {
        "status": "processed",
        "event_id": body.event_id,
        "category": classify_pm_comment(body.comment_text),
    }
