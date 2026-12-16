import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from solstice import Occurrence, occurrences, parse


def run(start, tz, rrule, **kwargs):
    return occurrences(start, tz, parse(rrule), **kwargs)


class DailyAcrossTransitions(unittest.TestCase):
    def test_wall_clock_survives_spring_forward(self):
        start = datetime(2024, 3, 8, 9, 0, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=DAILY;COUNT=4")
        self.assertEqual(
            [o.utc for o in got],
            [
                datetime(2024, 3, 8, 14, 0, tzinfo=timezone.utc),
                datetime(2024, 3, 9, 14, 0, tzinfo=timezone.utc),
                datetime(2024, 3, 10, 13, 0, tzinfo=timezone.utc),
                datetime(2024, 3, 11, 13, 0, tzinfo=timezone.utc),
            ],
        )
        self.assertTrue(all(o.wall.strftime("%H:%M") == "09:00" for o in got))
        self.assertFalse(any(o.shifted or o.ambiguous for o in got))

    def test_nonexistent_wall_time_shifts_forward(self):
        start = datetime(2024, 3, 10, 2, 30, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=DAILY;COUNT=1")
        self.assertEqual(got[0].utc, datetime(2024, 3, 10, 7, 30, tzinfo=timezone.utc))
        self.assertEqual(got[0].wall.strftime("%H:%M"), "03:30")
        self.assertTrue(got[0].shifted)

    def test_ambiguous_wall_time_fires_once_at_first_instant(self):
        start = datetime(2024, 11, 3, 1, 30, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=DAILY;COUNT=2")
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0].utc, datetime(2024, 11, 3, 5, 30, tzinfo=timezone.utc))
        self.assertTrue(got[0].ambiguous)
        self.assertEqual(got[0].wall.strftime("%H:%M"), "01:30")
        self.assertEqual(got[1].utc, datetime(2024, 11, 4, 6, 30, tzinfo=timezone.utc))
        self.assertFalse(got[1].ambiguous)

    def test_byday_limits_daily_frequency(self):
        # BYDAY on a DAILY rule is a filter, not decoration: only the named
        # weekdays fire. This used to be silently ignored (every day fired).
        start = datetime(2024, 3, 4, 9, 0, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=DAILY;BYDAY=MO,WE,FR;COUNT=5")
        self.assertEqual(
            [o.wall.date().isoformat() for o in got],
            ["2024-03-04", "2024-03-06", "2024-03-08", "2024-03-11", "2024-03-13"],
        )
        # The filtered wall clock still survives the spring-forward on 03-10.
        self.assertTrue(all(o.wall.strftime("%H:%M") == "09:00" for o in got))
        self.assertEqual(got[3].utc, datetime(2024, 3, 11, 13, 0, tzinfo=timezone.utc))
        self.assertEqual(got[4].utc, datetime(2024, 3, 13, 13, 0, tzinfo=timezone.utc))


class MonthlyRules(unittest.TestCase):
    def test_second_tuesday_crosses_dst(self):
        start = datetime(2024, 1, 9, 9, 0, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=MONTHLY;BYDAY=2TU;COUNT=4")
        self.assertEqual(
            [o.wall.date().isoformat() for o in got],
            ["2024-01-09", "2024-02-13", "2024-03-12", "2024-04-09"],
        )
        self.assertEqual(got[2].utc, datetime(2024, 3, 12, 13, 0, tzinfo=timezone.utc))

    def test_last_friday(self):
        start = datetime(2024, 1, 26, 17, 0, tzinfo=timezone.utc)
        got = run(start, "UTC", "FREQ=MONTHLY;BYDAY=-1FR;COUNT=3")
        self.assertEqual(
            [o.wall.date().isoformat() for o in got],
            ["2024-01-26", "2024-02-23", "2024-03-29"],
        )

    def test_month_end_skips_short_months(self):
        start = datetime(2024, 1, 31, 9, 0, tzinfo=timezone.utc)
        got = run(start, "UTC", "FREQ=MONTHLY;COUNT=3")
        self.assertEqual(
            [o.wall.date().isoformat() for o in got],
            ["2024-01-31", "2024-03-31", "2024-05-31"],
        )


class WeeklyRules(unittest.TestCase):
    def test_every_other_week_on_three_days(self):
        start = datetime(2024, 6, 3, 8, 0, tzinfo=ZoneInfo("America/New_York"))
        got = run(
            start,
            "America/New_York",
            "FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE,FR;COUNT=4",
        )
        self.assertEqual(
            [o.wall.date().isoformat() for o in got],
            ["2024-06-03", "2024-06-05", "2024-06-07", "2024-06-17"],
        )


class HemisphereAndFractionalOffset(unittest.TestCase):
    def test_sydney_fall_back_overlap(self):
        start = datetime(2024, 4, 7, 2, 30, tzinfo=ZoneInfo("Australia/Sydney"))
        got = run(start, "Australia/Sydney", "FREQ=DAILY;COUNT=1")
        self.assertTrue(got[0].ambiguous)
        self.assertEqual(got[0].utc, datetime(2024, 4, 6, 15, 30, tzinfo=timezone.utc))

    def test_lord_howe_thirty_minute_gap(self):
        start = datetime(2024, 10, 6, 2, 15, tzinfo=ZoneInfo("Australia/Lord_Howe"))
        got = run(start, "Australia/Lord_Howe", "FREQ=DAILY;COUNT=1")
        self.assertTrue(got[0].shifted)
        self.assertEqual(got[0].wall.strftime("%H:%M"), "02:45")
        self.assertEqual(got[0].utc, datetime(2024, 10, 5, 15, 45, tzinfo=timezone.utc))

    def test_sao_paulo_midnight_gap(self):
        start = datetime(2018, 11, 4, 0, 30, tzinfo=ZoneInfo("America/Sao_Paulo"))
        got = run(start, "America/Sao_Paulo", "FREQ=DAILY;COUNT=1")
        self.assertTrue(got[0].shifted)
        self.assertEqual(got[0].wall.strftime("%H:%M"), "01:30")
        self.assertEqual(got[0].utc, datetime(2018, 11, 4, 3, 30, tzinfo=timezone.utc))


class LimitsAndParsing(unittest.TestCase):
    def test_until_is_inclusive_and_in_utc(self):
        start = datetime(2024, 3, 8, 9, 0, tzinfo=ZoneInfo("America/New_York"))
        got = run(start, "America/New_York", "FREQ=DAILY;UNTIL=20240310T130000Z")
        self.assertEqual(len(got), 3)
        self.assertEqual(got[-1].utc, datetime(2024, 3, 10, 13, 0, tzinfo=timezone.utc))

    def test_naive_start_is_interpreted_in_target_zone(self):
        got = run(datetime(2024, 6, 3, 8, 0), "America/New_York", "FREQ=DAILY;COUNT=1")
        self.assertEqual(got[0].utc, datetime(2024, 6, 3, 12, 0, tzinfo=timezone.utc))

    def test_invalid_rules_raise(self):
        for text in [
            "FREQ=HOURLY",
            "FREQ=DAILY;BYDAY=XX",
            "FREQ=DAILY;BYDAY=2TU",
            "FREQ=MONTHLY;BYDAY=0TU",
            "FREQ=DAILY;INTERVAL=0",
            "FREQ=DAILY;COUNT=0",
        ]:
            with self.assertRaises(ValueError, msg=text):
                parse(text)

    def test_unsupported_parts_raise(self):
        # Parts the engine does not implement must be refused, never ignored
        # (ignoring BYMONTH/WKST would silently approximate a different rule).
        for text in [
            "FREQ=DAILY;WKST=SU",
            "FREQ=MONTHLY;BYMONTH=3",
            "FREQ=MONTHLY;BYDAY=MO;BYSETPOS=1",
            "FREQ=DAILY;BOGUS=1",
        ]:
            with self.assertRaises(ValueError, msg=text):
                parse(text)


if __name__ == "__main__":
    unittest.main()
