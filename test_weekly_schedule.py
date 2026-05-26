"""Tests for weekly workflow schedule generation."""

from datetime import date, time
import unittest

from models import Department, Employee, PrimaryPosition, Workflow, WorkflowStatus
from simulation import WorkDistributorSimulation, working_days_in_range
from weekly_schedule import (
    RunStatus,
    ScheduleFrequency,
    build_weekly_workflow_plan,
    minutes_to_units,
    pick_schedule_weekdays,
    workflow_runs_on_day,
)


class TestWorkflowScheduleFields(unittest.TestCase):
    def test_workflow_has_duration_and_schedule(self):
        wf = Workflow.create("WF-1", "Engineering", PrimaryPosition.DEVELOPER)
        self.assertGreaterEqual(wf.duration_minutes, 15)
        self.assertLessEqual(wf.duration_minutes, 120)
        self.assertGreater(len(wf.schedule_weekdays), 0)
        self.assertIsInstance(wf.scheduled_start_time, time)

    def test_daily_runs_all_weekdays(self):
        wf = Workflow(
            workflow_id="w1",
            name="Daily check",
            department="Ops",
            required_position=PrimaryPosition.SUPPORT,
            frequency=ScheduleFrequency.DAILY.value,
            duration_minutes=30,
            schedule_weekdays=[0, 1, 2, 3, 4],
            scheduled_start_time=time(9, 0),
        )
        week = working_days_in_range(date(2026, 5, 25), 5)
        for d in week:
            self.assertTrue(workflow_runs_on_day(wf, d, week[0]))


class TestWeeklyPlanGeneration(unittest.TestCase):
    def test_plan_covers_mon_to_fri(self):
        sim = WorkDistributorSimulation(seed=1)
        sim.setup()
        days = working_days_in_range(date(2026, 5, 25), 5)
        plan = build_weekly_workflow_plan(sim.departments, days[0], days)
        self.assertEqual(plan.week_start, date(2026, 5, 25))
        self.assertEqual(plan.week_end, date(2026, 5, 29))
        self.assertGreater(len(plan.runs), 0)

    def test_each_run_has_time_and_duration(self):
        sim = WorkDistributorSimulation(seed=2)
        sim.setup()
        days = working_days_in_range(date(2026, 5, 25), 5)
        plan = build_weekly_workflow_plan(sim.departments, days[0], days)
        for run in plan.runs:
            self.assertGreater(run.duration_minutes, 0)
            self.assertIsNotNone(run.start_time)
            self.assertIsNotNone(run.end_time)
            self.assertIn(run.weekday_index, range(5))

    def test_runs_created_per_week_not_once_only(self):
        sim = WorkDistributorSimulation(seed=3)
        sim.setup()
        days = working_days_in_range(date(2026, 5, 25), 5)
        plan = build_weekly_workflow_plan(sim.departments, days[0], days)
        daily = [r for r in plan.runs if r.weekday_name == "Monday"]
        self.assertGreater(len(daily), 0)


class TestSimulationWeeklyPlan(unittest.TestCase):
    def test_simulate_week_attaches_plan(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25))
        self.assertIsNotNone(week.workflow_plan)
        self.assertIsNotNone(sim.current_week_plan)
        self.assertGreater(len(sim.current_week_plan.runs), 0)

    def test_completed_runs_after_week(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25))
        completed = [
            r for r in sim.current_week_plan.runs if r.status == RunStatus.COMPLETED
        ]
        self.assertGreater(len(completed), 0)


class TestMinutesToUnits(unittest.TestCase):
    def test_conversion(self):
        self.assertEqual(minutes_to_units(30), 1)
        self.assertEqual(minutes_to_units(60), 1)
        self.assertEqual(minutes_to_units(90), 2)


if __name__ == "__main__":
    unittest.main()
