"""Tests for schedule conflict detection and mid-week plan regeneration."""

from datetime import date, time
import unittest

from models import Department, Employee, PrimaryPosition, Workflow, WorkflowStatus
from simulation import WorkDistributorSimulation, working_days_in_range
from weekly_schedule import (
    RunStatus,
    WeeklyWorkflowPlan,
    WorkflowRun,
    build_weekly_workflow_plan,
    detect_schedule_conflicts,
    regenerate_plan_after_departure,
    runs_time_overlap,
)


def _make_run(
    run_id: str,
    run_date: date,
    emp_id: str,
    emp_name: str,
    start: time,
    end: time,
    wf_name: str = "WF-1",
) -> WorkflowRun:
    return WorkflowRun(
        run_id=run_id,
        week_start=date(2026, 5, 25),
        run_date=run_date,
        weekday_index=run_date.weekday(),
        weekday_name="Monday",
        workflow_id="wf1",
        workflow_name=wf_name,
        department="Engineering",
        required_position=PrimaryPosition.DEVELOPER,
        duration_minutes=60,
        start_time=start,
        end_time=end,
        assigned_to=emp_id,
        assigned_name=emp_name,
        status=RunStatus.SCHEDULED,
    )


class TestConflictDetection(unittest.TestCase):
    def test_overlapping_runs_detected(self):
        plan = WeeklyWorkflowPlan(week_start=date(2026, 5, 25), week_end=date(2026, 5, 29))
        mon = date(2026, 5, 25)
        plan.runs = [
            _make_run("r1", mon, "e1", "Alice", time(9, 0), time(10, 0), "WF-A"),
            _make_run("r2", mon, "e1", "Alice", time(9, 30), time(10, 30), "WF-B"),
        ]
        conflicts = detect_schedule_conflicts(plan)
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].overlap_minutes, 30)
        conflict_run = [r for r in plan.runs if r.status == RunStatus.CONFLICT]
        self.assertEqual(len(conflict_run), 1)

    def test_non_overlapping_runs_no_conflict(self):
        plan = WeeklyWorkflowPlan(week_start=date(2026, 5, 25), week_end=date(2026, 5, 29))
        mon = date(2026, 5, 25)
        plan.runs = [
            _make_run("r1", mon, "e1", "Alice", time(9, 0), time(10, 0)),
            _make_run("r2", mon, "e1", "Alice", time(10, 0), time(11, 0)),
        ]
        conflicts = detect_schedule_conflicts(plan)
        self.assertEqual(len(conflicts), 0)

    def test_different_employees_no_conflict(self):
        plan = WeeklyWorkflowPlan(week_start=date(2026, 5, 25), week_end=date(2026, 5, 29))
        mon = date(2026, 5, 25)
        plan.runs = [
            _make_run("r1", mon, "e1", "Alice", time(9, 0), time(10, 0)),
            _make_run("r2", mon, "e2", "Bob", time(9, 0), time(10, 0)),
        ]
        self.assertFalse(runs_time_overlap(plan.runs[0], plan.runs[1]))


class TestMidWeekRegeneration(unittest.TestCase):
    def test_reassign_orphaned_runs_after_departure(self):
        dept = Department(department_id=1, name="Engineering")
        leaver = Employee.create("Leaver", "Engineering", PrimaryPosition.DEVELOPER)
        replacer = Employee.create("Replacer", "Engineering", PrimaryPosition.DEVELOPER)
        dept.employees.extend([leaver, replacer])

        wf = Workflow(
            workflow_id="wf99",
            name="WF-Eng-99",
            department="Engineering",
            required_position=PrimaryPosition.DEVELOPER,
            status=WorkflowStatus.ACTIVE,
            assigned_to=leaver.employee_id,
            frequency="weekly_once",
            duration_minutes=30,
            schedule_weekdays=[0, 2],
            scheduled_start_time=time(10, 0),
        )
        dept.workflows.append(wf)

        wed = date(2026, 5, 27)
        plan = WeeklyWorkflowPlan(week_start=date(2026, 5, 25), week_end=date(2026, 5, 29))
        plan.runs.append(
            WorkflowRun(
                run_id="run1",
                week_start=date(2026, 5, 25),
                run_date=wed,
                weekday_index=2,
                weekday_name="Wednesday",
                workflow_id=wf.workflow_id,
                workflow_name=wf.name,
                department="Engineering",
                required_position=PrimaryPosition.DEVELOPER,
                duration_minutes=30,
                start_time=time(10, 0),
                end_time=time(10, 30),
                assigned_to=None,
                assigned_name=None,
                status=RunStatus.ORPHANED,
            )
        )

        leaver.active = False
        stats = regenerate_plan_after_departure(
            plan, [dept], leaver.employee_id, date(2026, 5, 26)
        )

        self.assertEqual(stats["reassigned"], 1)
        self.assertEqual(plan.runs[0].assigned_to, replacer.employee_id)
        self.assertEqual(plan.runs[0].status, RunStatus.SCHEDULED)
        self.assertEqual(plan.regeneration_count, 1)

    def test_simulation_regenerates_on_departure(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25))
        departures = [d for d in week.day_reports if d.employees_left]
        if departures:
            self.assertGreaterEqual(departures[0].plan_regenerations, 1)
        self.assertIsNotNone(sim.current_week_plan)
        self.assertEqual(len(sim.current_week_plan.conflicts), 0)


class TestPlanBuildIncludesConflictScan(unittest.TestCase):
    def test_build_plan_populates_conflicts_list(self):
        sim = WorkDistributorSimulation(seed=1)
        sim.setup()
        days = working_days_in_range(date(2026, 5, 25), 5)
        plan = build_weekly_workflow_plan(sim.departments, days[0], days)
        self.assertIsInstance(plan.conflicts, list)

    def test_distributor_avoids_overlaps_for_same_employee(self):
        """After smart distribution, no employee should have two runs at the same time."""
        sim = WorkDistributorSimulation(seed=42)
        sim.setup()
        days = working_days_in_range(date(2026, 5, 25), 5)
        plan = build_weekly_workflow_plan(sim.departments, days[0], days)
        self.assertEqual(len(plan.conflicts), 0, "Distributor should prevent overlaps, not just detect them")


if __name__ == "__main__":
    unittest.main()
