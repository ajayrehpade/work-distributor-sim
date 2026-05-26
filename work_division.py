"""
How work is divided within each employee's day (Mon–Fri).

Three buckets — different owner, assignment rule, and priority:

  TASKS       Department-owned, ad-hoc new work (0–50/dept)
  WORKFLOWS   Department-owned, recurring position-based processes (50–200/dept)
  VISION      Employee-owned personal goals (2–5 items, rarely completed)

Daily capacity is 8 units (~one working day). Employee spends units in priority order:
  1. Tasks first      (accountability / evidence)
  2. Workflows second (primary-position duty)
  3. Vision last      (optional; usually skipped)
"""

from __future__ import annotations

from dataclasses import dataclass

# --- daily capacity (8 = full Mon–Fri working day) ---
DAILY_CAPACITY_UNITS = 8

TASK_CAPACITY_UNITS = 4       # 50% — new deliverables, highest accountability
WORKFLOW_CAPACITY_UNITS = 3   # ~37% — recurring flows tied to primary position
VISION_CAPACITY_UNITS = 1     # ~12% — personal goals; low completion rate

# Vision board: probability an employee uses their vision slot on a given day
VISION_DAY_ATTEMPT_RATE = 0.08

MINUTES_PER_UNIT = 60
WORKFLOW_CAPACITY_MINUTES = WORKFLOW_CAPACITY_UNITS * MINUTES_PER_UNIT


@dataclass
class EmployeeWorkSplit:
    """Tracks how one employee spent capacity today."""

    task_units_used: int = 0
    workflow_units_used: int = 0
    workflow_minutes_used: int = 0
    vision_units_used: int = 0

    @property
    def workflow_units_effective(self) -> int:
        if self.workflow_minutes_used <= 0:
            return self.workflow_units_used
        return max(1, (self.workflow_minutes_used + MINUTES_PER_UNIT - 1) // MINUTES_PER_UNIT)

    @property
    def total_used(self) -> int:
        return self.task_units_used + self.workflow_units_effective + self.vision_units_used

    @property
    def remaining(self) -> int:
        return max(0, DAILY_CAPACITY_UNITS - self.total_used)

    def can_do_task(self) -> bool:
        return self.task_units_used < TASK_CAPACITY_UNITS and self.remaining > 0

    def can_do_workflow(self) -> bool:
        return (
            self.workflow_minutes_used < WORKFLOW_CAPACITY_MINUTES
            and self.remaining > 0
        )

    def can_do_workflow_minutes(self, minutes: int) -> bool:
        return (
            self.workflow_minutes_used + minutes <= WORKFLOW_CAPACITY_MINUTES
            and self.remaining > 0
        )

    def use_workflow_minutes(self, minutes: int) -> None:
        self.workflow_minutes_used += minutes
        self.workflow_units_used += max(1, (minutes + MINUTES_PER_UNIT - 1) // MINUTES_PER_UNIT)

    def can_do_vision(self) -> bool:
        return self.vision_units_used < VISION_CAPACITY_UNITS and self.remaining > 0

    def use_task(self) -> None:
        self.task_units_used += 1

    def use_workflow(self) -> None:
        self.workflow_units_used += 1
        self.workflow_minutes_used += MINUTES_PER_UNIT

    def use_vision(self) -> None:
        self.vision_units_used += 1

    def as_percentages(self) -> dict[str, float]:
        total = DAILY_CAPACITY_UNITS
        return {
            "tasks": round(self.task_units_used / total * 100, 1),
            "workflows": round(self.workflow_units_used / total * 100, 1),
            "vision": round(self.vision_units_used / total * 100, 1),
            "idle": round(self.remaining / total * 100, 1),
        }


# --- assignment rules (reference for UI / docs) ---
WORK_DIVISION_RULES = {
    "tasks": {
        "owner": "Department",
        "lives_on": "Department.tasks",
        "link_to_employee": "task.assigned_to = employee_id",
        "match_rule": "task.required_position == employee.primary_position",
        "assign_strategy": "Load-balance: employee with fewest tasks_completed",
        "priority": 1,
        "accountability": "High — completion logs evidence; blocked raises problem",
    },
    "workflows": {
        "owner": "Department",
        "lives_on": "Department.workflows",
        "link_to_employee": "workflow.assigned_to = employee_id",
        "match_rule": "workflow.required_position == employee.primary_position",
        "assign_strategy": "Random among matching position (recurring duty)",
        "priority": 2,
        "accountability": "Medium — recurring execution; orphaned if employee leaves",
    },
    "vision_board": {
        "owner": "Employee",
        "lives_on": "Employee.vision_board",
        "link_to_employee": "Embedded on employee (no assigned_to field)",
        "match_rule": "No position match — personal goals only",
        "assign_strategy": "Created at hire; never reassigned on departure",
        "priority": 3,
        "accountability": "Low — optional slot; employees rarely finish items",
    },
}
