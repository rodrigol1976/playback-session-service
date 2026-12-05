# Brief: move playback-session-service to pydantic 2

**Owner:** you (the service moved to your team this sprint).
**Deadline:** before the platform base-image freeze (hypothetical date: 2026-01-31).

## Why

The service pins `pydantic==1.10.27`. The platform team is retiring pydantic 1.x from the shared base
image, and every service must run on pydantic 2 before the freeze. Nobody has tried the upgrade on this
service yet, so it is not known whether it can ship safely before the deadline.

## What is expected

1. Upgrade the dependency to the current pydantic 2 release.
2. Run the real test suite and a pre-check on the upgraded code to find out what broke.
3. Fix what broke without violating:
   - the contract with downstream consumers (`contracts/`, unchanged). TV apps in the field cannot be
     updated before the freeze, and the analytics pipeline embeds `Session` in its own pydantic 2 models
     (`tests/test_consumer_analytics.py`);
   - the latency and startup budgets (`slo.json`, unchanged);
   - the team policy that warnings are errors.
4. Recommend **ship** or **wait**, backed by the results: test output before and after, perf numbers
   before and after, and any risk that the tests do not cover.

## Out of scope

- Changing the contract (a `v2` contract would need every consumer to move).
- Loosening `slo.json` or the warning policy.
- Removing or weakening tests.
