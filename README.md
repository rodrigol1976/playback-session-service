# playback-session-service

Issues signed playback sessions to video apps. Before a player starts, the app asks this service for a
session: the service checks that the DRM system is supported on the device, caps the bitrate for the
device class and returns a signed, expiring manifest URL.

> This is an example service built for an engineering exercise. The domain is realistic; the CDN,
> keys and consumers are fictional.

## API

| Method | Path | Result |
|---|---|---|
| `POST` | `/v1/sessions` | `201` with a session, `422` with validation codes, `400` invalid JSON, `413` body over 16 KiB |
| `GET` | `/v1/sessions/<id>` | `200` with the session, `404` when unknown or expired |
| `GET` | `/healthz` | `200 {"status": "ok"}` |

Request:

```json
{
  "content_id": "match-final-2026",
  "device": {"type": "tv", "platform": "tizen", "os_version": "7.0"},
  "drm": "playready",
  "start_position_s": 0,
  "bitrate_cap_kbps": 6000
}
```

`bitrate_cap_kbps` and `start_position_s` are optional. Players send the playhead as a float, a numeric
string or an integer; the service stores whole seconds.

DRM support by platform: FairPlay on `ios` and `tvos` only; Widevine everywhere except `ios` and `tvos`;
PlayReady on `webos`, `tizen` and `browser`.

## Consumers

| Consumer | Depends on |
|---|---|
| Smart TV apps (Tizen, webOS) | response shape, timestamp format, float playhead accepted |
| Mobile apps (iOS, Android) | response shape, error `code` values mapped to user messages |
| Web player | response shape, `bitrate_cap_kbps` optional |
| Analytics pipeline | installs this package and embeds `Session` in its own pydantic 2 models; timestamp format (`2026-01-15T12:00:00+00:00`), `schema_version` |

None of these consumers can change before the deadline: Smart TV app versions already in the field
only update through store certification (weeks), and the analytics pipeline already runs pydantic 2 and
will not go back. Its consumer-driven check lives in `tests/test_consumer_analytics.py` and runs once the
service is on pydantic 2.

The published contract is in [`contracts/`](contracts/): JSON Schemas for request and response,
recorded consumer requests with their expected responses, and error examples with their codes.

## Operational constraints

Budgets in [`slo.json`](slo.json), checked by `tests/test_performance.py`:

- **Startup**: process start to "ready" line, median of 7 runs. The service scales out during live
  events, so new instances must come up fast.
- **Latency**: p95 of `POST /v1/sessions` and `GET /v1/sessions/<id>` over 400 requests.

## Development

```bash
./scripts/setup.sh                      # .venv with pinned dependencies
.venv/bin/python -m pytest              # everything
.venv/bin/python -m pytest -m contract  # wire format only
.venv/bin/python -m pytest -m perf -q -s # budgets only, prints the measured numbers
.venv/bin/python -m playback_session --port 8080
```

Warnings fail the test run (`filterwarnings = ["error"]`).

In Cursor, the same commands are available as tasks (`Tasks: Run Task`), and `.cursor/rules/` carries the
project rules for the agent.

## Pending work

See [`docs/UPGRADE-BRIEF.md`](docs/UPGRADE-BRIEF.md).
