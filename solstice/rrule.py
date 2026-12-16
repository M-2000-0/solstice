"""A deliberately small RRULE subset with explicit DST semantics."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

WEEKDAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


@dataclass(frozen=True)
class Rule:
    freq: str
    interval: int = 1
    byday: tuple[tuple[int | None, int], ...] = ()
    count: int | None = None
    until: datetime | None = None


@dataclass(frozen=True)
class Occurrence:
    wall: datetime  # local wall time, naive
    utc: datetime  # absolute instant
    shifted: bool = False  # wall time fell in a DST gap and moved forward
    ambiguous: bool = False  # wall time occurred twice; first instant used


def parse(text: str) -> Rule:
    parts: dict[str, str] = {}
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        key, sep, value = chunk.partition("=")
        if not sep:
            raise ValueError(f"bad RRULE segment: {chunk!r}")
        parts[key.strip().upper()] = value.strip()

    unsupported = set(parts) - {"FREQ", "INTERVAL", "BYDAY", "COUNT", "UNTIL"}
    if unsupported:
        raise ValueError(
            f"unsupported RRULE part(s): {', '.join(sorted(unsupported))}"
        )

    freq = parts.get("FREQ", "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY"):
        raise ValueError(f"unsupported FREQ: {freq!r}")

    interval = int(parts.get("INTERVAL", "1"))
    if interval < 1:
        raise ValueError("INTERVAL must be >= 1")

    byday: list[tuple[int | None, int]] = []
    for token in parts.get("BYDAY", "").upper().replace(" ", "").split(","):
        if not token:
            continue
        weekday = token[-2:]
        if weekday not in WEEKDAYS:
            raise ValueError(f"bad weekday in BYDAY: {token!r}")
        prefix = token[:-2]
        ordinal = int(prefix) if prefix else None
        if ordinal == 0:
            raise ValueError(f"ordinal must be non-zero: {token!r}")
        if ordinal is not None and freq != "MONTHLY":
            raise ValueError("ordinal BYDAY requires FREQ=MONTHLY")
        byday.append((ordinal, WEEKDAYS[weekday]))

    count = int(parts["COUNT"]) if "COUNT" in parts else None
    if count is not None and count < 1:
        raise ValueError("COUNT must be >= 1")

    until = None
    if "UNTIL" in parts:
        raw = parts["UNTIL"]
        if raw.endswith("Z"):
            until = datetime.strptime(raw, "%Y%m%dT%H%M%SZ").replace(
                tzinfo=timezone.utc
            )
        else:
            until = datetime.fromisoformat(raw)
            if until.tzinfo is None:
                until = until.replace(tzinfo=timezone.utc)

    return Rule(
        freq=freq, interval=interval, byday=tuple(byday), count=count, until=until
    )


def resolve(wall: datetime, zone: ZoneInfo) -> tuple[datetime, bool, bool]:
    """Map a naive local wall time to UTC, reporting gap/overlap handling."""
    early = wall.replace(tzinfo=zone, fold=0).astimezone(timezone.utc)
    late = wall.replace(tzinfo=zone, fold=1).astimezone(timezone.utc)
    if early == late:
        return early, False, False

    back_early = early.astimezone(zone).replace(tzinfo=None)
    back_late = late.astimezone(zone).replace(tzinfo=None)

    if back_early == wall and back_late == wall:
        # Fall-back overlap: both folds are valid, so the wall time exists
        # twice. Emit once, at the earlier instant.
        return early, False, True
    if back_early != wall and back_late != wall:
        # Spring-forward gap: no instant maps to this wall time. fold=0
        # applies the pre-transition offset and lands after the gap, which
        # is the conventional shift-forward behavior.
        return early, True, False
    if back_early == wall:
        return early, False, False
    return late, False, False


def occurrences(
    dtstart: datetime,
    tz: str | ZoneInfo,
    rule: Rule,
    limit: int = 1000,
) -> list[Occurrence]:
    zone = ZoneInfo(tz) if isinstance(tz, str) else tz
    if dtstart.tzinfo is None:
        local_start = dtstart.replace(tzinfo=zone)
    else:
        local_start = dtstart.astimezone(zone)

    wall_time = local_start.time().replace(microsecond=0)
    result: list[Occurrence] = []
    seen: set[datetime] = set()

    for day in _dates(local_start.date(), rule):
        wall = datetime.combine(day, wall_time)
        instant, shifted, ambiguous = resolve(wall, zone)
        if rule.until is not None and instant > rule.until:
            break
        if instant in seen:
            continue
        seen.add(instant)
        result.append(
            Occurrence(
                wall=instant.astimezone(zone).replace(tzinfo=None),
                utc=instant,
                shifted=shifted,
                ambiguous=ambiguous,
            )
        )
        if rule.count is not None and len(result) >= rule.count:
            break
        if len(result) >= limit:
            break

    return result


def _dates(start: date, rule: Rule):
    if rule.freq == "DAILY":
        weekdays = {wd for _, wd in rule.byday}
        step = 0
        while True:
            day = start + timedelta(days=step * rule.interval)
            if not weekdays or day.weekday() in weekdays:
                yield day
            step += 1
        return

    if rule.freq == "WEEKLY":
        monday = start - timedelta(days=start.weekday())
        weekdays = sorted({wd for _, wd in rule.byday}) or [start.weekday()]
        step = 0
        while True:
            week = monday + timedelta(weeks=step * rule.interval)
            for wd in weekdays:
                day = week + timedelta(days=wd)
                if day >= start:
                    yield day
            step += 1
        return

    index = start.year * 12 + (start.month - 1)
    while True:
        year, month = divmod(index, 12)
        month += 1
        days: list[date] = []
        if rule.byday:
            for ordinal, weekday in rule.byday:
                if ordinal is None:
                    days.extend(_all_weekdays(year, month, weekday))
                else:
                    day = _nth_weekday(year, month, weekday, ordinal)
                    if day is not None:
                        days.append(day)
        else:
            last = calendar.monthrange(year, month)[1]
            if start.day <= last:
                days.append(date(year, month, start.day))
        for day in sorted(set(days)):
            if day >= start:
                yield day
        index += rule.interval


def _all_weekdays(year: int, month: int, weekday: int) -> list[date]:
    day = date(year, month, 1)
    day += timedelta(days=(weekday - day.weekday()) % 7)
    days = []
    while day.month == month:
        days.append(day)
        day += timedelta(days=7)
    return days


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date | None:
    if n > 0:
        first = date(year, month, 1)
        day = first + timedelta(days=(weekday - first.weekday()) % 7 + (n - 1) * 7)
    else:
        last = date(year, month, calendar.monthrange(year, month)[1])
        day = last - timedelta(days=(last.weekday() - weekday) % 7 + (-n - 1) * 7)
    return day if day.month == month else None


__all__ = ["Occurrence", "Rule", "occurrences", "parse", "resolve", "WEEKDAYS"]

# `time` is re-exported for callers that build wall times themselves.
_ = time
