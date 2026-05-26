"""Tests for locked story cast and dashboard story data."""

from datetime import date
import unittest

from dashboard_data import story_cast_rows, week_story_event_rows
from simulation import WorkDistributorSimulation
from week_lesson_game import run_week_lesson_game


class TestStoryCast(unittest.TestCase):
    def test_story_cast_rows_has_three_characters(self):
        rows = story_cast_rows()
        self.assertEqual(len(rows), 3)
        names = {r["character"] for r in rows}
        self.assertEqual(names, {"Avery Mar1", "Drew Pro4", "Quinn Mar4"})

    def test_week_story_events_from_lesson(self):
        report = run_week_lesson_game(seed=42)
        rows = week_story_event_rows(report)
        self.assertGreater(len(rows), 10)
        headlines = " ".join(r["headline"] for r in rows)
        self.assertIn("Avery Mar1", headlines)

    def test_quinn_leaves_wednesday_only(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25), scenario=True)
        wed = week.day_reports[2]
        self.assertEqual(wed.weekday_name, "Wednesday")
        self.assertTrue(any("Quinn Mar4" in d for d in wed.mid_day_departures))


if __name__ == "__main__":
    unittest.main()
