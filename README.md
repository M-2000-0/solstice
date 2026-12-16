# solstice

[![CI](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/M-2000-0/solstice/actions/workflows/ci.yml)

A small recurrence (RRULE) engine that treats daylight saving time as the
correctness problem it is. Python 3.12, standard library only (`zoneinfo`),
~235 lines of source.

Most schedulers start from an absolute UTC instant and add 24 hours at a time.
That is how a 09:00 standup quietly becomes 08:00 the week after a clock change,
and how a job in the 02:00–03:00 window stops running once a year. `solstice`
takes the opposite approach: it works in **local wall-clock time**, then converts
each occurrence to an instant exactly once.

## Wall time first, instant second

A rule is expanded as *naive local dates + the original wall time* (`09:00`,
`09:00`, `09:00`, …). Each of those wall times is then resolved against the IANA
database to an absolute instant. The interesting cases are the two where a wall
time does not map cleanly onto the timeline:

| Wall time… | Result |
|---|---|
| exists exactly once | fires at that instant |
| falls in a spring-forward gap | shifts forward past the gap (02:30 → 03:30), `shifted=True` |
| occurs twice at fall-back | fires once, at the earlier instant, `ambiguous=True` |
| is a month-end day with no such date that month (e.g. the 31st) | that month is skipped, never rolled over |

Fire-once-at-the-first-instant is a deliberate choice: a duplicate job is
usually worse than a slightly early one, and callers who care can see
`ambiguous`.

## Finding the gap without comparing offsets

The obvious way to detect a DST transition is to compare the UTC offset before
and after it. That quietly breaks on zones whose shift is not a whole hour —
Lord Howe Island moves by **30 minutes**, so "the offset changed" is not the
same question as "does this wall time exist?"

Instead, `resolve()` asks the zone database directly. It interprets the naive
wall time with `fold=0` and with `fold=1`, converts each to UTC, and converts
back:

- both folds round-trip to the requested wall time → the time occurs **twice**
  (overlap);
- neither round-trips → the time does **not exist** (gap);
- otherwise → an ordinary instant.

The zone data supplies the offsets; the code only checks whether an instant maps
back to the wall time that was asked for. That single rule gets New York right,
gets Lord Howe's half-hour shift right, and does not need to special-case the
southern hemisphere or zones that have abolished midnight DST.

Repeated instants are also de-duplicated: every resolved instant is recorded, so
a rule whose occurrences collapse onto the same instant after resolution still
fires once.

## Supported subset — and what it refuses

Supported: `FREQ=DAILY|WEEKLY|MONTHLY`, `INTERVAL`, `BYDAY` (including
ordinals such as `2TU` and `-1FR`, and as a weekday *filter* when combined with
`FREQ=DAILY`), `COUNT`, and `UNTIL` (interpreted as UTC, inclusive).

Everything else is refused with `ValueError` rather than approximated: an
unknown frequency, an unknown rule part such as `BYMONTH` or `WKST`, an ordinal
`BYDAY` on a non-monthly rule, or `INTERVAL`/`COUNT` below 1. Silently ignoring
a part would mean running a *different* rule than the one that was written, so
the parser rejects parts it does not implement.

## Quickstart

```python
from datetime import datetime
from solstice import occurrences, parse

rule = parse("FREQ=MONTHLY;BYDAY=2TU;COUNT=3")
for slot in occurrences(datetime(2024, 1, 9, 9, 0), "America/New_York", rule):
    flag = " (shifted)" if slot.shifted else ""
    print(slot.wall, "->", slot.utc, flag)
```

A naive start time is read as local time in the target zone; pass an
aware datetime to anchor it explicitly.

## Tests

```sh
python -m unittest discover -s tests -v
```

15 tests, all passing. They pin exact UTC instants across five zones:
New York (spring-forward and fall-back), Sydney's southern-hemisphere
fall-back, Lord Howe's 30-minute shift, and São Paulo's abolished midnight DST,
plus month-end and ordinal-weekday rules, `BYDAY` filtering on daily rules,
`UNTIL` inclusivity, and the refusals above.

## License

MIT. See [LICENSE](LICENSE).
