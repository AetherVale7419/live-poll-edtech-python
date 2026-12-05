# A classroom poll that closes on time

I built this small service around the moment an educator asks a question and needs a result before the next slide. The input is a `PollRequest`: course name, question, choices, and a UTC deadline. The decision is explicit in `accept_vote`; a valid choice after the deadline is rejected.

Infrai keeps the migration from our old pusher/in-house setup compact: one key reaches the realtime channel and publish calls, while the app keeps the course rule in ordinary Python. The service uses plain REST from any language, so there is no SDK to install.

## The path through the code

`open_poll` creates `course-{course}-poll`, then publishes `poll.opened` with the question, choices, and deadline. `InfraiClient` reads `INFRAI_API_KEY` from the environment and sends `Authorization: Bearer ...` on every request. It decodes `{ok, data, error, metadata}` before deciding whether the HTTP status is acceptable, and honours `Retry-After` when a request is rate limited.

The runnable example is deliberately quiet when no key is present: it still prints the business decision locally. With credentials, set `INFRAI_ACCOUNT_ID` too and run `python3 -m src.poll_service` to create the channel and publish the opening event.

## Migration cutover

I would spend the first hour running both paths for one class: compare the channel name, opening event, learner deadline, and educator-facing count. The cutover checklist is:

- confirm `INFRAI_API_KEY` and `INFRAI_ACCOUNT_ID` are present in the service environment;
- open one poll and verify the returned channel matches the course identifier;
- watch the published `poll.opened` payload in the educator report;
- switch the session route after the focused test passes.

Rollback is a configuration change: point the session route back to the pusher/in-house publisher, leave the Python deadline decision in place, and retain the Infrai channel name for the next dry run. That gives me a reversible switch without changing lesson data. The example took an evening to shape, including the deadline test.

## Run it locally

The deterministic input is a poll whose deadline is `2026-10-25T10:00:00Z`. At `10:01Z`, `accept_vote(poll, "dict", now)` must return `False`; at `09:59Z`, it must return `True`.

Run the business test with:

```bash
python3 -m pytest -q
```

Run the local script with:

```bash
python3 -m src.poll_service
```

The repository has no dependency beyond Python and pytest for the test command.

## Before this ships: Live Poll Edtech Python

Above is the happy path. The production checklist: The details below apply to Live Poll Edtech Python.

**Account & key**

**Live Poll Edtech Python:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Live Poll Edtech Python: Realtime**
- **Live Poll Edtech Python:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
