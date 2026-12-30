# solstice

[![CI](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml)

## Scope & invariant
A small Python recurrence (RRULE subset) engine that resolves recurrences in local wall-clock time, then converts each occurrence to an absolute instant. Core invariant: DST gaps/overlaps are handled by zone-database fold round-tripping (not offset arithmetic), so ambiguous/nonexistent local times get explicit, deterministic outcomes.

## Assumes / Guarantees / Non-Goals
| | |
|---|---|
| **Assumes** | IANA timezone names available via `zoneinfo`. Naive start datetimes are interpreted as local time in the target zone; aware datetimes anchor explicitly. Python >=3.10 (`pyproject`), CI on 3.12. |
| **Guarantees** | Supported RRULE subset: `FREQ=DAILY|WEEKLY|MONTHLY`, `INTERVAL`, `BYDAY` (weekday filter; ordinal `BYDAY` on monthly), `COUNT`, `UNTIL` (UTC, inclusive). Gap wall times shift forward past gap (`shifted=True`); overlap wall times fire once at earlier instant (`ambiguous=True`). Repeated instants after resolution are de-duplicated. Invalid/unsupported rule parts are rejected (`ValueError`) rather than approximated. |
| **Non-goals** | Not a full RFC 5545 RRULE implementation (`BYMONTH`, `WKST`, etc. unsupported). No persistence, scheduler/worker runtime, cron daemon, or distributed job execution. No clock-skew correction, leap-second handling, or holiday/calendar exception model. |

## Verification & how to reproduce
```sh
python -m unittest discover -s tests -v
```

CI: `.github/workflows/ci.yml` runs the same command on Python 3.12 (`ubuntu-latest`, push/pull_request).

Verified in code/config: 15 `def test_...` cases in `tests/test_dst.py`. README/test scope covers New York spring-forward/fall-back, Sydney southern-hemisphere fall-back, Lord Howe 30-minute shift, São Paulo abolished midnight DST, month-end/ordinal-weekday rules, daily `BYDAY` filtering, `UNTIL` inclusivity, and refusal of unsupported/invalid parts.

## Known failure modes & what still breaks
- Unsupported RRULE parts are intentionally rejected; valid but unimplemented schedules must be modeled differently.
- Correctness depends on the host/system IANA tzdata available to `zoneinfo`.
- “Fire once at earlier instant” is a policy choice; callers needing both fold instants must handle it themselves.
- No job-run persistence/idempotency ledger; duplicate execution outside this library is still possible.
- No monotonic-clock/runtime scheduling guarantees (library computes occurrences only).

## Status & license
- **Status:** Research/sketch recurrence library.
- **License:** MIT (`LICENSE`).
- **Proof:** [CI runs](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml) · [tests](https://github.com/M-2000-0/solstice/tree/main/tests) · [src](https://github.com/M-2000-0/solstice/tree/main/solstice)
