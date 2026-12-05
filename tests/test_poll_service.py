from datetime import datetime, timezone

from src.poll_service import PollRequest, accept_vote


def test_vote_after_deadline_is_rejected_even_when_choice_is_valid():
    poll = PollRequest(
        "python-basics",
        "Which collection preserves insertion order?",
        ("set", "dict", "tuple"),
        datetime(2026, 10, 25, 10, 0, tzinfo=timezone.utc),
    )
    assert accept_vote(poll, "dict", datetime(2026, 10, 25, 10, 1, tzinfo=timezone.utc)) is False
    assert accept_vote(poll, "dict", datetime(2026, 10, 25, 9, 59, tzinfo=timezone.utc)) is True
