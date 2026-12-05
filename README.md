# solstice

[![CI](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml)

A recurrence engine that treats daylight saving time as a first-class correctness problem, in ~250 lines of dependency-free Python.

**The failure it prevents:** daily 09:00 meetings that silently drift by an hour, monthly reports that fire twice in November, and jobs scheduled in the 02:00–03:00 window that never run at all. Calendar math is where most scheduling bugs in SaaS actually live.

## The policy, stated explicitly

Occurrences are generated as **local wall-clock times**, then resolved to absolute instants:

| Situation | Behavior |
|---|---|
| Wall time exists once | Fire at that instant |
| Wall time falls in a spring-forward gap | Shift forward by the gap (02:30 → 03:30) and flag `shifted` |
| Wall time occurs twice at fall-back | Fire once, at the earlier instant, flag `ambiguous` |
| Monthly rule with day 31 | Skip months without that day (no rollover into the next month) |

Silent deduplication is deliberate: firing twice is usually worse than firing late.

## Supported subset

`FREQ=DAILY|WEEKLY|MONTHLY`, `INTERVAL`, `BYDAY` (including `2TU`, `-1FR`), `COUNT`, `UNTIL` (UTC, inclusive). Anything else raises `ValueError` rather than guessing.

## Quickstart

```python
from datetime import datetime
from solstice import occurrences, parse

rule = parse("FREQ=MONTHLY;BYDAY=2TU;COUNT=3")
for slot in occurrences(datetime(2024, 1, 9, 9, 0), "America/New_York", rule):
    flag = " (shifted)" if slot.shifted else ""
    print(slot.wall, "->", slot.utc, flag)
```

The start time is naive local time in the target zone; pass an aware datetime to
anchor it explicitly.

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite pins exact UTC instants across six zones and transitions: New York spring-forward and fall-back, Sydney fall-back (southern hemisphere), Lord Howe's 30-minute shift, Sao Paulo's abolished midnight DST, month-end and ordinal weekday rules, and UNTIL inclusivity.

Status: passing — 13 tests on CI ([run history](https://github.com/M-2000-0/solstice/actions)).

---

Part of a ten-repo systems portfolio — [M-2000-0](https://github.com/M-2000-0). MIT licensed.
