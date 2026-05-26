"""Tests for dashboard data serialization."""

from datetime import date
import unittest

from dashboard_data import (
    central_board_rows,
    department_metrics,
    employee_metrics,
    kpi_summary,
    task_status_counts,
)
from simulation import WorkDistributorSimulation


class TestDashboardData(unittest.TestCase):
    def setUp(self):
        self.sim = WorkDistributorSimulation(seed=42)
        self.sim.simulate_week(start=date(2026, 5, 25))

    def test_kpi_summary_has_required_keys(self):
        kpis = kpi_summary(self.sim)
        for key in (
            "departments",
            "employees_active",
            "tasks_total",
            "workflows_total",
            "evidence",
            "open_problems",
            "vision_rate",
        ):
            self.assertIn(key, kpis)

    def test_department_metrics_seven_rows(self):
        rows = department_metrics(self.sim)
        self.assertEqual(len(rows), 7)
        self.assertIn("tasks_orphaned", rows[0])

    def test_employee_metrics_include_accountability(self):
        rows = employee_metrics(self.sim)
        self.assertGreater(len(rows), 0)
        self.assertIn("accountability", rows[0])
        self.assertIn("vision_progress", rows[0])

    def test_central_board_rows(self):
        evidence, issues = central_board_rows(self.sim)
        self.assertGreater(len(evidence), 0)
        self.assertGreater(len(issues), 0)

    def test_task_status_counts(self):
        counts = task_status_counts(self.sim)
        self.assertIn("completed", counts)


if __name__ == "__main__":
    unittest.main()
