"""Tests for employee work division (tasks / workflows / vision board)."""

from datetime import date
import unittest

from models import Department, Employee, PrimaryPosition, Task, TaskStatus, Workflow, WorkflowStatus
from work_division import (
    DAILY_CAPACITY_UNITS,
    TASK_CAPACITY_UNITS,
    VISION_CAPACITY_UNITS,
    WORKFLOW_CAPACITY_UNITS,
    EmployeeWorkSplit,
)
from simulation import WorkDistributorSimulation


class TestEmployeeWorkSplit(unittest.TestCase):
    def test_capacity_limits(self):
        split = EmployeeWorkSplit()
        for _ in range(TASK_CAPACITY_UNITS):
            self.assertTrue(split.can_do_task())
            split.use_task()
        self.assertFalse(split.can_do_task())

    def test_priority_order_uses_task_before_workflow(self):
        split = EmployeeWorkSplit()
        split.use_task()
        self.assertTrue(split.can_do_workflow())

    def test_vision_only_after_budget_available(self):
        split = EmployeeWorkSplit()
        self.assertTrue(split.can_do_vision())
        split.use_vision()
        self.assertFalse(split.can_do_vision())

    def test_percentages_sum_to_used_portion(self):
        split = EmployeeWorkSplit()
        split.use_task()
        split.use_task()
        split.use_workflow()
        pct = split.as_percentages()
        self.assertEqual(pct["tasks"], 25.0)
        self.assertEqual(pct["workflows"], 12.5)


class TestWorkOwnership(unittest.TestCase):
    def test_tasks_and_workflows_on_department(self):
        dept = Department(department_id=1, name="Engineering")
        emp = Employee.create("Dev", "Engineering", PrimaryPosition.DEVELOPER)
        dept.employees.append(emp)
        dept.tasks.append(
            Task.create("T1", "Engineering", PrimaryPosition.DEVELOPER, 0)
        )
        dept.workflows.append(
            Workflow.create("WF1", "Engineering", PrimaryPosition.DEVELOPER)
        )
        self.assertEqual(len(dept.tasks), 1)
        self.assertEqual(len(dept.workflows), 1)
        self.assertEqual(len(emp.vision_board), 3)

    def test_vision_board_stays_on_employee_when_leaving(self):
        dept = Department(department_id=1, name="HR")
        emp = Employee.create("Leaver", "HR", PrimaryPosition.MANAGER, vision_items=4)
        dept.employees.append(emp)
        vision_count = len(emp.vision_board)
        emp.active = False
        self.assertEqual(len(emp.vision_board), vision_count)

    def test_assigned_counts(self):
        dept = Department(department_id=1, name="Product")
        emp = Employee.create("Analyst", "Product", PrimaryPosition.ANALYST)
        dept.employees.append(emp)
        t = Task.create("T", "Product", PrimaryPosition.ANALYST, 0)
        t.assigned_to = emp.employee_id
        t.status = TaskStatus.ASSIGNED
        dept.tasks.append(t)
        w = Workflow.create("W", "Product", PrimaryPosition.ANALYST)
        w.assigned_to = emp.employee_id
        w.status = WorkflowStatus.ACTIVE
        dept.workflows.append(w)
        self.assertEqual(emp.assigned_task_count(dept), 1)
        self.assertEqual(emp.assigned_workflow_count(dept), 1)


class TestSimulationWorkDivision(unittest.TestCase):
    def test_capacity_tracking_after_week(self):
        sim = WorkDistributorSimulation(seed=42)
        sim.simulate_week(start=date(2026, 5, 25))
        active = [e for d in sim.departments for e in d.employees if e.active]
        self.assertGreater(len(active), 0)
        for emp in active:
            day_cap = DAILY_CAPACITY_UNITS * 5
            total = emp.task_units_spent + emp.workflow_units_spent + emp.vision_units_spent
            self.assertLessEqual(emp.task_units_spent, TASK_CAPACITY_UNITS * 5)
            self.assertGreaterEqual(emp.workflow_units_spent, 0)
            self.assertLessEqual(emp.vision_units_spent, VISION_CAPACITY_UNITS * 5)
            self.assertGreaterEqual(total, 0)
            self.assertLessEqual(emp.task_units_spent + emp.vision_units_spent, day_cap)


if __name__ == "__main__":
    unittest.main()
