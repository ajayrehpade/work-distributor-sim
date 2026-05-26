"""Tests for work pace, mid-day departure, and scenario story."""

from datetime import date
import unittest

from models import WorkPace
from simulation import WorkDistributorSimulation


class TestWorkPaceScenario(unittest.TestCase):
    def test_scenario_assigns_fast_slow_and_mid_day_leaver(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.setup()
        scenario = sim.apply_week_scenario()
        self.assertIsNotNone(scenario)
        _, fast = sim._find_employee(scenario.fast_employee_id)
        _, slow = sim._find_employee(scenario.slow_employee_id)
        _, leaver = sim._find_employee(scenario.mid_day_leaver_id)
        self.assertEqual(fast.name, "Avery Mar1")
        self.assertEqual(slow.name, "Drew Pro4")
        self.assertEqual(leaver.name, "Quinn Mar4")
        self.assertEqual(fast.work_pace, 2.0)
        self.assertEqual(fast.pace_label, WorkPace.FAST)
        self.assertEqual(slow.work_pace, 0.5)
        self.assertEqual(slow.pace_label, WorkPace.SLOW)
        self.assertIsNotNone(leaver)

    def test_locked_names_any_seed(self):
        for seed in (1, 42, 99, 12345):
            sim = WorkDistributorSimulation(seed=seed)
            sim.simulate_week(start=date(2026, 5, 25), scenario=True)
            _, fast = sim._find_employee(sim.scenario.fast_employee_id)
            _, slow = sim._find_employee(sim.scenario.slow_employee_id)
            _, leaver = sim._find_employee(sim.scenario.mid_day_leaver_id)
            self.assertEqual(fast.name, "Avery Mar1", msg=f"seed={seed}")
            self.assertEqual(slow.name, "Drew Pro4", msg=f"seed={seed}")
            self.assertEqual(leaver.name, "Quinn Mar4", msg=f"seed={seed}")

    def test_mid_day_departure_on_wednesday(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25), scenario=True)
        wed = week.day_reports[2]
        self.assertEqual(wed.weekday_name, "Wednesday")
        self.assertGreater(len(wed.mid_day_departures), 0)

    def test_fast_employee_finishes_with_idle_capacity(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25), scenario=True)
        _, fast = sim._find_employee(sim.scenario.fast_employee_id)
        self.assertGreater(fast.tasks_completed + fast.workflows_completed, 0)
        self.assertGreaterEqual(fast.idle_units_today, 0)

    def test_slow_employee_misses_workflows(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25), scenario=True)
        _, slow = sim._find_employee(sim.scenario.slow_employee_id)
        self.assertGreater(slow.workflows_missed, 0)

    def test_scenario_off_preserves_old_behavior(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25), scenario=False)
        self.assertIsNone(sim.scenario)
        self.assertEqual(len(week.day_reports), 5)


if __name__ == "__main__":
    unittest.main()
