"""Tests for Work Distributor simulation — Mon–Fri working days."""

from datetime import date, timedelta
import unittest

from models import (
    CentralBoard,
    Department,
    Employee,
    PrimaryPosition,
    Task,
    TaskStatus,
    Workflow,
    WorkflowStatus,
    DEPARTMENT_NAMES,
)
from simulation import (
    WorkDistributorSimulation,
    is_working_day,
    next_working_day,
    working_days_in_range,
    WEEKDAY_NAMES,
)


class TestWorkingDays(unittest.TestCase):
    """Monday to Friday are working days; Sat/Sun are not."""

    def test_monday_through_friday_are_working(self):
        monday = date(2026, 5, 25)
        self.assertEqual(monday.weekday(), 0)
        for offset in range(5):
            d = monday + timedelta(days=offset)
            self.assertTrue(
                is_working_day(d),
                f"{d} ({d.strftime('%A')}) should be a working day",
            )

    def test_saturday_sunday_not_working(self):
        saturday = date(2026, 5, 30)
        sunday = date(2026, 5, 31)
        self.assertFalse(is_working_day(saturday))
        self.assertFalse(is_working_day(sunday))

    def test_working_days_in_range_returns_five_weekdays(self):
        start = date(2026, 5, 25)
        days = working_days_in_range(start, 5)
        self.assertEqual(len(days), 5)
        self.assertEqual(days[0], date(2026, 5, 25))
        self.assertEqual(days[4], date(2026, 5, 29))
        for d in days:
            self.assertTrue(is_working_day(d))

    def test_weekday_names_match_calendar(self):
        monday = date(2026, 5, 25)
        days = working_days_in_range(monday, 5)
        for d, name in zip(days, WEEKDAY_NAMES):
            self.assertEqual(d.strftime("%A"), name)

    def test_next_working_day_skips_weekend(self):
        friday = date(2026, 5, 29)
        nxt = next_working_day(friday)
        self.assertEqual(nxt, date(2026, 6, 1))
        self.assertEqual(nxt.weekday(), 0)


class TestSimulationSetup(unittest.TestCase):
    def test_seven_departments(self):
        sim = WorkDistributorSimulation(seed=1)
        sim.setup()
        self.assertEqual(len(sim.departments), 7)
        names = {d.name for d in sim.departments}
        self.assertEqual(names, set(DEPARTMENT_NAMES))

    def test_employees_per_department_zero_to_four(self):
        sim = WorkDistributorSimulation(seed=99)
        sim.setup()
        for dept in sim.departments:
            self.assertGreaterEqual(len(dept.employees), 0)
            self.assertLessEqual(len(dept.employees), 4)

    def test_tasks_per_department_zero_to_fifty(self):
        sim = WorkDistributorSimulation(seed=7)
        sim.setup()
        for dept in sim.departments:
            self.assertGreaterEqual(len(dept.tasks), 0)
            self.assertLessEqual(len(dept.tasks), 50)

    def test_workflows_per_department_fifty_to_two_hundred(self):
        sim = WorkDistributorSimulation(seed=7)
        sim.setup()
        for dept in sim.departments:
            self.assertGreaterEqual(len(dept.workflows), 50)
            self.assertLessEqual(len(dept.workflows), 200)


class TestPositionDependentWorkflows(unittest.TestCase):
    def test_workflow_requires_primary_position(self):
        wf = Workflow.create("Test WF", "Engineering", PrimaryPosition.DEVELOPER)
        self.assertEqual(wf.required_position, PrimaryPosition.DEVELOPER)

    def test_assignment_matches_primary_position(self):
        dept = Department(department_id=1, name="Engineering")
        dev = Employee.create("Dev One", "Engineering", PrimaryPosition.DEVELOPER)
        qa = Employee.create("QA One", "Engineering", PrimaryPosition.QA)
        dept.employees.extend([dev, qa])
        task = Task.create("Build feature", "Engineering", PrimaryPosition.DEVELOPER, 0)
        dept.tasks.append(task)

        candidates = dept.employees_for_position(task.required_position)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0].employee_id, dev.employee_id)


class TestNoHandoverOnDeparture(unittest.TestCase):
    def test_orphan_work_when_employee_leaves(self):
        dept = Department(department_id=1, name="HR")
        emp = Employee.create("Leaver", "HR", PrimaryPosition.MANAGER)
        dept.employees.append(emp)
        task = Task.create("Review", "HR", PrimaryPosition.MANAGER, 0)
        task.status = TaskStatus.IN_PROGRESS
        task.assigned_to = emp.employee_id
        dept.tasks.append(task)
        wf = Workflow.create("Monthly review", "HR", PrimaryPosition.MANAGER)
        wf.status = WorkflowStatus.ACTIVE
        wf.assigned_to = emp.employee_id
        dept.workflows.append(wf)

        emp.active = False
        orphaned_t, orphaned_w = dept.orphan_work_for_employee(emp.employee_id)

        self.assertEqual(orphaned_t, 1)
        self.assertEqual(orphaned_w, 1)
        self.assertEqual(task.status, TaskStatus.ORPHANED)
        self.assertIsNone(task.assigned_to)
        self.assertEqual(wf.status, WorkflowStatus.ORPHANED)


class TestCentralBoard(unittest.TestCase):
    def test_evidence_and_problem_solution_flow(self):
        board = CentralBoard()
        ev = board.log_evidence(
            "Screenshot", "Bug reproduced", "Alice", "task", "t1"
        )
        prob = board.raise_problem(
            "Blocked deploy", "Pipeline down", "Alice", "Engineering", [ev.evidence_id]
        )
        sol = board.propose_solution(
            "Restart pipeline", "Clear cache and redeploy", "Bob", "Engineering", prob.entry_id
        )
        self.assertEqual(len(board.evidence), 1)
        self.assertEqual(len(board.open_problems()), 0)
        self.assertEqual(sol.linked_problem_id, prob.entry_id)


class TestVisionBoardIncomplete(unittest.TestCase):
    def test_vision_board_stays_mostly_incomplete(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25))
        all_items = [
            item
            for d in sim.departments
            for e in d.employees
            for item in e.vision_board
        ]
        self.assertGreater(len(all_items), 0)
        completed = sum(1 for v in all_items if v.completed)
        rate = completed / len(all_items)
        self.assertLess(rate, 0.5, "Vision boards should rarely be fully completed")


class TestWeekSimulation(unittest.TestCase):
    def test_simulate_week_runs_exactly_five_days(self):
        sim = WorkDistributorSimulation(seed=42)
        week = sim.simulate_week(start=date(2026, 5, 25))
        self.assertEqual(len(week.day_reports), 5)
        self.assertEqual(week.start_date.weekday(), 0)
        self.assertEqual(week.end_date.weekday(), 4)

    def test_week_produces_evidence_and_issues(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25))
        self.assertGreater(len(sim.central_board.evidence), 0)
        problems = [
            i for i in sim.central_board.issues if i.issue_type.value == "problem"
        ]
        self.assertGreater(len(problems), 0)

    def test_accountability_scores_stay_in_range(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25))
        for dept in sim.departments:
            for emp in dept.employees:
                self.assertGreaterEqual(emp.accountability_score, 0)
                self.assertLessEqual(emp.accountability_score, 100)


if __name__ == "__main__":
    unittest.main()
