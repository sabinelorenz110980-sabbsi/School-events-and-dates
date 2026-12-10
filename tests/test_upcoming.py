import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import upcoming  # noqa: E402

D = dt.date


class UpcomingTests(unittest.TestCase):
    def setUp(self):
        self.events = upcoming.load_events(upcoming.DEFAULT_EVENTS)

    def test_example_file_loads(self):
        self.assertTrue(self.events)
        for ev in self.events:
            self.assertIn(ev["type"], {"event", "trip"})

    def test_upcoming_window(self):
        titles = [e["title"] for e in upcoming.upcoming(self.events, D(2027, 2, 1), 7)]
        self.assertEqual(titles, ["Example museum day trip"])

    def test_multi_day_trip_in_progress(self):
        titles = [e["title"] for e in upcoming.upcoming(self.events, D(2027, 5, 19), 0)]
        self.assertEqual(titles, ["Example residential trip"])

    def test_reminders_due(self):
        due = upcoming.reminders_due(self.events, D(2027, 1, 13), 10)
        labels = [(d, label) for d, label, _ in due]
        self.assertIn((D(2027, 1, 15), "Reminder"), labels)
        self.assertIn((D(2027, 1, 22), "Consent / payment due"), labels)

    def test_ics_export(self):
        ics = upcoming.to_ics(self.events, now=dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc))
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n"))
        self.assertTrue(ics.endswith("END:VCALENDAR\r\n"))
        self.assertIn("DTSTART;VALUE=DATE:20270518", ics)
        self.assertIn("DTEND;VALUE=DATE:20270521", ics)
        self.assertIn("Consent / payment due: Example museum day trip", ics)
        for line in ics.split("\r\n"):
            self.assertLessEqual(len(line.encode()), 75)


if __name__ == "__main__":
    unittest.main()
