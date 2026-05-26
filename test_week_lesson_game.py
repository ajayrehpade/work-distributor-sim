"""Tests for the weekly lesson game."""

from datetime import date
import unittest

from actors import ActorRole, OutcomeType
from week_lesson_game import analyze_week, run_week_lesson_game


class TestWeekLessonGame(unittest.TestCase):
    def test_runs_full_week(self):
        report = run_week_lesson_game(seed=42, week_start=date(2026, 5, 25))
        self.assertEqual(len(report.week.day_reports), 5)
        self.assertEqual(report.week.start_date.weekday(), 0)
        self.assertEqual(report.week.end_date.weekday(), 4)

    def test_all_actors_have_events(self):
        report = run_week_lesson_game(seed=42)
        for role in ActorRole:
            profile = report.cast[role]
            total = len(profile.wins) + len(profile.failures) + len(profile.lessons)
            self.assertGreater(total, 0, f"{role.value} should have events")

    def test_events_link_to_policies(self):
        report = run_week_lesson_game(seed=42)
        for ev in report.all_events():
            self.assertTrue(ev.policy_code.startswith("POL-"))
            self.assertIsNotNone(ev.policy.title)

    def test_distributor_mon_fri_lesson(self):
        report = run_week_lesson_game(seed=42)
        distributor = report.cast[ActorRole.DISTRIBUTOR]
        codes = {e.policy_code for e in distributor.wins + distributor.lessons + distributor.failures}
        self.assertIn("POL-Q17", codes)

    def test_connections_populated(self):
        report = run_week_lesson_game(seed=42)
        self.assertGreater(len(report.connections), 5)


if __name__ == "__main__":
    unittest.main()
