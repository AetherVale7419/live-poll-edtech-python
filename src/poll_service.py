"""Live polling workflow for a short classroom session."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    """A business response returned by Infrai."""

    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    """Small authenticated HTTP client with envelope-first response handling."""

    def __init__(self, key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(4):
            request = Request(self.base_url + path, data=body, headers=headers, method=method)
            try:
                with urlopen(request, timeout=15) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as error:
                status = error.code
                raw = error.read()
                retry_after = error.headers.get("Retry-After")
                if status == 429 and attempt < 3:
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                if status >= 500 and attempt < 3:
                    time.sleep(2**attempt)
                    continue
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status >= 400:
                raise InfraiError("HTTP_REJECTED", envelope, status)
            return envelope
        raise RuntimeError("request attempts exhausted")

    def create_channel(self, channel: str) -> dict[str, Any]:
        return self.request("POST", "/v1/realtime/channel/create", {"channel": channel, "type": "poll", "vendor": "infrai"})

    def publish(self, channel: str, event: str, data: dict[str, Any], account_id: str) -> dict[str, Any]:
        # canonical call: infrai.realtime.publish
        return self.request("POST", "/v1/realtime/publish", {"channel": channel, "event": event, "data": data, "account_id": account_id})

    def presence(self, channel: str) -> dict[str, Any]:
        return self.request("GET", f"/v1/realtime/presence/get/{channel}")


@dataclass(frozen=True)
class PollRequest:
    course: str
    question: str
    choices: tuple[str, ...]
    deadline: datetime


def accept_vote(poll: PollRequest, choice: str, now: datetime) -> bool:
    """The business decision: accept a choice only before the learner deadline."""
    return choice in poll.choices and now.astimezone(timezone.utc) < poll.deadline.astimezone(timezone.utc)


def open_poll(client: InfraiClient, poll: PollRequest, account_id: str) -> dict[str, Any]:
    channel = f"course-{poll.course}-poll"
    client.create_channel(channel)
    client.publish(channel, "poll.opened", {"course": poll.course, "question": poll.question, "choices": list(poll.choices), "deadline": poll.deadline.isoformat()}, account_id)
    return {"channel": channel, "question": poll.question, "deadline": poll.deadline.isoformat()}


def main() -> None:
    poll = PollRequest("python-basics", "Which collection preserves insertion order?", ("set", "dict", "tuple"), datetime.now(timezone.utc))
    print("poll ready:", poll.question)
    print("vote accepted:", accept_vote(poll, "dict", datetime.now(timezone.utc)))
    if os.environ.get("INFRAI_API_KEY"):
        print(open_poll(InfraiClient(), poll, os.environ.get("INFRAI_ACCOUNT_ID", "course-service")))


if __name__ == "__main__":
    main()
