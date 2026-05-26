"""Simulation engine — Mon–Fri working week, task distribution, accountability."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional
import random

from models import (
    CentralBoard,
    Department,
    Employee,
    IssueType,
    PrimaryPosition,
    Task,
    TaskStatus,
    WorkPace,
    Workflow,
    WorkflowStatus,
    DEPARTMENT_NAMES,
)
from story_cast import MID_DAY_LEAVE_DAY_INDEX, STORY_NAMES, install_story_cast
from work_division import EmployeeWorkSplit, VISION_DAY_ATTEMPT_RATE, MINUTES_PER_UNIT
from weekly_schedule import (
    RunStatus,
    WeeklyWorkflowPlan,
    build_weekly_workflow_plan,
    detect_schedule_conflicts,
    regenerate_plan_after_departure,
)


WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
POSITIONS = list(PrimaryPosition)
FIRST_NAMES = [
    "Alex", "Jordan", "Sam", "Taylor", "Casey", "Riley", "Morgan",
    "Quinn", "Avery", "Blake", "Drew", "Jamie", "Kai", "Logan",
]


def is_working_day(d: date) -> bool:
    return d.weekday() < 5


def next_working_day(d: date) -> date:
    nxt = d + timedelta(days=1)
    while not is_working_day(nxt):
        nxt += timedelta(days=1)
    return nxt


def working_days_in_range(start: date, count: int) -> list[date]:
    days: list[date] = []
    current = start
    while len(days) < count:
        if is_working_day(current):
            days.append(current)
        current += timedelta(days=1)
    return days


@dataclass
class WeekScenario:
    """Story scenarios: mid-day departure, fast worker, slow worker."""

    mid_day_leave_day_index: int = MID_DAY_LEAVE_DAY_INDEX
    mid_day_leaver_id: Optional[str] = None
    fast_employee_id: Optional[str] = None
    slow_employee_id: Optional[str] = None
    fast_employee_name: str = "Avery Mar1"
    slow_employee_name: str = "Drew Pro4"
    leaver_employee_name: str = "Quinn Mar4"


@dataclass
class DayReport:
    day_index: int
    calendar_date: date
    weekday_name: str
    tasks_completed: int = 0
    tasks_orphaned: int = 0
    workflows_completed: int = 0
    workflows_orphaned: int = 0
    employees_left: list[str] = field(default_factory=list)
    mid_day_departures: list[str] = field(default_factory=list)
    pace_events: list[str] = field(default_factory=list)
    problems_raised: int = 0
    solutions_proposed: int = 0
    evidence_logged: int = 0
    vision_board_progress: float = 0.0
    schedule_conflicts: int = 0
    plan_runs_reassigned: int = 0
    plan_regenerations: int = 0


@dataclass
class WeekReport:
    start_date: date
    end_date: date
    day_reports: list[DayReport] = field(default_factory=list)
    total_tasks: int = 0
    total_workflows: int = 0
    total_employees_start: int = 0
    total_employees_end: int = 0
    open_problems: int = 0
    vision_board_completion_rate: float = 0.0
    workflow_plan: Optional["WeeklyWorkflowPlan"] = None


class WorkDistributorSimulation:
    """Simulates 7 departments with position-dependent workflows."""

    def __init__(self, seed: Optional[int] = None):
        if seed is not None:
            random.seed(seed)
        self.central_board = CentralBoard()
        self.departments: list[Department] = []
        self.current_day_index = 0
        self.start_date = date.today()
        self.current_week_plan: Optional[WeeklyWorkflowPlan] = None
        self.current_week_start: Optional[date] = None
        self.scenario: Optional[WeekScenario] = None
        while not is_working_day(self.start_date):
            self.start_date += timedelta(days=1)

    def setup(self) -> None:
        self.departments = []
        self.central_board = CentralBoard()
        self.current_day_index = 0
        self.current_week_plan = None
        self.current_week_start = None

        for dept_id, dept_name in enumerate(DEPARTMENT_NAMES, start=1):
            dept = Department(department_id=dept_id, name=dept_name)

            employee_count = random.randint(0, 4)
            for i in range(employee_count):
                position = random.choice(POSITIONS)
                emp = Employee.create(
                    name=f"{random.choice(FIRST_NAMES)} {dept_name[:3]}{i + 1}",
                    department=dept_name,
                    primary_position=position,
                    vision_items=random.randint(2, 5),
                    start_date=self.start_date,
                )
                dept.employees.append(emp)

            new_task_count = random.randint(0, 50)
            for t in range(new_task_count):
                position = random.choice(POSITIONS)
                dept.tasks.append(
                    Task.create(
                        title=f"Task {t + 1}: {dept_name} deliverable",
                        department=dept_name,
                        required_position=position,
                        created_day=0,
                    )
                )

            workflow_count = random.randint(50, 200)
            for w in range(workflow_count):
                position = random.choice(POSITIONS)
                dept.workflows.append(
                    Workflow.create(
                        name=f"WF-{dept_name[:3]}-{w + 1}",
                        department=dept_name,
                        required_position=position,
                    )
                )

            self.departments.append(dept)

    def apply_week_scenario(self) -> Optional[WeekScenario]:
        """Lock story to Avery (fast), Drew (slow), Quinn (mid-day leaver)."""
        cast = install_story_cast(self.departments, self.start_date)
        fast_emp = cast["fast"]
        slow_emp = cast["slow"]
        leave_emp = cast["leaver"]

        fast_emp.work_pace = 2.0
        fast_emp.pace_label = WorkPace.FAST
        slow_emp.work_pace = 0.5
        slow_emp.pace_label = WorkPace.SLOW
        leave_emp.work_pace = 1.0
        leave_emp.pace_label = WorkPace.NORMAL

        self.scenario = WeekScenario(
            mid_day_leaver_id=leave_emp.employee_id,
            fast_employee_id=fast_emp.employee_id,
            slow_employee_id=slow_emp.employee_id,
        )
        return self.scenario

    def _find_employee(self, employee_id: str) -> tuple[Optional[Department], Optional[Employee]]:
        for dept in self.departments:
            for emp in dept.employees:
                if emp.employee_id == employee_id:
                    return dept, emp
        return None, None

    def _is_mid_day_departure_today(self, emp: Employee, day_index: int) -> bool:
        if not self.scenario or not self.scenario.mid_day_leaver_id:
            return False
        return (
            emp.active
            and emp.employee_id == self.scenario.mid_day_leaver_id
            and day_index == self.scenario.mid_day_leave_day_index
        )

    def _assign_work(self, dept: Department) -> None:
        for task in dept.tasks:
            if task.status != TaskStatus.NEW:
                continue
            candidates = dept.employees_for_position(task.required_position)
            if candidates:
                chosen = min(candidates, key=lambda e: e.tasks_completed)
                task.status = TaskStatus.ASSIGNED
                task.assigned_to = chosen.employee_id

        for workflow in dept.workflows:
            if workflow.status != WorkflowStatus.PENDING:
                continue
            candidates = dept.employees_for_position(workflow.required_position)
            if candidates:
                chosen = random.choice(candidates)
                workflow.status = WorkflowStatus.ACTIVE
                workflow.assigned_to = chosen.employee_id

    def _ensure_week_plan(self, calendar_date: date) -> WeeklyWorkflowPlan:
        week_days = working_days_in_range(calendar_date, 1)
        monday = calendar_date
        while monday.weekday() != 0:
            monday -= timedelta(days=1)

        if (
            self.current_week_plan is None
            or self.current_week_start != monday
        ):
            full_week = working_days_in_range(monday, 5)
            self.current_week_plan = build_weekly_workflow_plan(
                self.departments, monday, full_week
            )
            self.current_week_start = monday
            self._log_plan_conflicts(self.current_week_plan)
        return self.current_week_plan

    def _log_plan_conflicts(self, plan: WeeklyWorkflowPlan, limit: int = 5) -> None:
        if not plan.conflicts:
            return
        for conflict in plan.conflicts[:limit]:
            self.central_board.raise_problem(
                title=f"Schedule conflict: {conflict.employee_name}",
                description=(
                    f"{conflict.weekday_name} {conflict.run_date}: "
                    f"'{conflict.workflow_a}' ({conflict.time_a}) overlaps "
                    f"'{conflict.workflow_b}' ({conflict.time_b}) by {conflict.overlap_minutes}m"
                ),
                raised_by="System",
                department="Scheduling",
            )
        if len(plan.conflicts) > limit:
            self.central_board.raise_problem(
                title=f"Schedule: {len(plan.conflicts)} workflow time conflicts",
                description=(
                    f"Week {plan.week_start}: {len(plan.conflicts)} overlapping runs "
                    f"for the same employee. See dashboard for full list."
                ),
                raised_by="System",
                department="Scheduling",
            )

    def _process_employee_work(
        self,
        dept: Department,
        emp: Employee,
        report: DayReport,
        calendar_date: date,
        plan: WeeklyWorkflowPlan,
        capacity_fraction: float = 1.0,
    ) -> None:
        if not emp.active:
            return

        pace = max(0.25, min(4.0, emp.work_pace))
        split = EmployeeWorkSplit(capacity_fraction=capacity_fraction)
        missed_runs = 0

        emp_tasks = [
            t
            for t in dept.tasks
            if t.assigned_to == emp.employee_id
            and t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS)
        ]
        for task in emp_tasks:
            if not split.can_do_task(pace):
                emp.tasks_missed += 1
                break
            split.use_task(pace)
            emp.task_units_spent += 1
            task.status = TaskStatus.IN_PROGRESS
            completion_chance = min(1.0, (emp.accountability_score * pace) / 120)
            if random.random() < completion_chance:
                task.status = TaskStatus.COMPLETED
                task.completed_day = self.current_day_index
                emp.tasks_completed += 1
                report.tasks_completed += 1
                emp.adjust_accountability(0.5)
                self.central_board.log_evidence(
                    title=f"Completed: {task.title}",
                    description=(
                        f"{emp.name} finished task at {pace}x pace "
                        f"(accountability {emp.accountability_score:.1f})"
                    ),
                    created_by=emp.name,
                    related_entity_type="task",
                    related_entity_id=task.task_id,
                )
                emp.evidence_logged += 1
                report.evidence_logged += 1
            elif random.random() < 0.15:
                task.status = TaskStatus.BLOCKED
                block_evidence = self.central_board.log_evidence(
                    title=f"Blocked: {task.title}",
                    description=f"Task blocked by {emp.name} - needs {task.required_position.value}",
                    created_by=emp.name,
                    related_entity_type="task",
                    related_entity_id=task.task_id,
                )
                self.central_board.raise_problem(
                    title=f"Blocked: {task.title}",
                    description=f"Task blocked - position {task.required_position.value} needs attention",
                    raised_by=emp.name,
                    department=dept.name,
                    evidence_ids=[block_evidence.evidence_id],
                )
                emp.evidence_logged += 1
                report.evidence_logged += 1
                emp.problems_raised += 1
                report.problems_raised += 1

        emp_runs = plan.runs_for_employee(emp.employee_id, calendar_date)
        for run in emp_runs:
            if not split.can_do_workflow_minutes(run.duration_minutes, pace):
                run.status = RunStatus.MISSED
                missed_runs += 1
                emp.workflows_missed += 1
                continue
            split.use_workflow_minutes(run.duration_minutes, pace)
            emp.workflow_units_spent += run.duration_units
            run.status = RunStatus.IN_PROGRESS
            completion_chance = min(1.0, (emp.accountability_score * pace) / 130)
            if random.random() < completion_chance:
                run.status = RunStatus.COMPLETED
                report.workflows_completed += 1
                emp.workflows_completed += 1
                emp.adjust_accountability(0.3)
                for wf in dept.workflows:
                    if wf.workflow_id == run.workflow_id:
                        wf.status = WorkflowStatus.COMPLETED
                        break
                self.central_board.log_evidence(
                    title=f"Workflow done: {run.workflow_name}",
                    description=(
                        f"{run.time_label} ({run.duration_minutes}m at {pace}x) - "
                        f"{emp.name} ({run.required_position.value})"
                    ),
                    created_by=emp.name,
                    related_entity_type="workflow",
                    related_entity_id=run.workflow_id,
                )
                emp.evidence_logged += 1
                report.evidence_logged += 1
            else:
                run.status = RunStatus.SCHEDULED

        if split.can_do_vision() and random.random() < VISION_DAY_ATTEMPT_RATE:
            split.use_vision()
            emp.vision_units_spent += 1
            emp.work_on_vision_board()

        incomplete = [v for v in emp.vision_board if not v.completed]
        if incomplete:
            report.vision_board_progress += sum(v.progress for v in incomplete) / len(
                incomplete
            )

        emp.idle_units_today = split.remaining
        if pace >= 1.75 and split.remaining >= 1.0:
            report.pace_events.append(
                f"{emp.name} ({dept.name}): double-speed, finished early "
                f"({split.remaining:.1f} capacity units left)"
            )
        if pace <= 0.6 and missed_runs > 0:
            report.pace_events.append(
                f"{emp.name} ({dept.name}): slow pace, missed {missed_runs} scheduled run(s)"
            )
            self.central_board.raise_problem(
                title=f"Missed deadlines: {emp.name}",
                description=(
                    f"{emp.name} could not finish {missed_runs} workflow run(s) within "
                    f"today's capacity at half speed. Reassign or extend schedule."
                ),
                raised_by=emp.name,
                department=dept.name,
            )
            emp.problems_raised += 1
            report.problems_raised += 1

    def _process_work(
        self,
        dept: Department,
        report: DayReport,
        calendar_date: date,
    ) -> None:
        plan = self._ensure_week_plan(calendar_date)
        for emp in dept.active_employees():
            half_day = self._is_mid_day_departure_today(emp, report.day_index)
            cap = 0.5 if half_day else 1.0
            self._process_employee_work(dept, emp, report, calendar_date, plan, cap)
            if half_day:
                self._employee_depart(
                    dept, emp, report, calendar_date, mid_day=True
                )

    def _employee_depart(
        self,
        dept: Department,
        emp: Employee,
        report: DayReport,
        calendar_date: date,
        mid_day: bool = False,
    ) -> None:
        if not emp.active:
            return

        emp.active = False
        emp.left_mid_day = mid_day
        orphaned_t, orphaned_w = dept.orphan_work_for_employee(emp.employee_id)
        emp.tasks_orphaned += orphaned_t
        report.tasks_orphaned += orphaned_t

        orphaned_runs = 0
        if self.current_week_plan:
            orphaned_runs = self.current_week_plan.orphan_runs_for_employee(
                emp.employee_id, from_date=calendar_date
            )
            report.workflows_orphaned += orphaned_runs

            regen = regenerate_plan_after_departure(
                self.current_week_plan,
                self.departments,
                emp.employee_id,
                calendar_date,
            )
            report.plan_runs_reassigned += regen["reassigned"]
            report.plan_regenerations += 1
            report.schedule_conflicts += regen["conflicts"]

            for conflict in self.current_week_plan.conflicts:
                if conflict.run_date >= calendar_date:
                    self.central_board.raise_problem(
                        title=f"Conflict after replan: {conflict.employee_name}",
                        description=(
                            f"Post-departure schedule: '{conflict.workflow_a}' "
                            f"({conflict.time_a}) vs '{conflict.workflow_b}' "
                            f"({conflict.time_b}) - {conflict.overlap_minutes}m overlap"
                        ),
                        raised_by="System",
                        department=dept.name,
                    )
        else:
            report.workflows_orphaned += orphaned_w

        label = f"{emp.name} ({dept.name})"
        if mid_day:
            report.mid_day_departures.append(label)
            report.employees_left.append(f"{label} [mid-day]")
        else:
            report.employees_left.append(label)

        when = "mid-day (no handover)" if mid_day else "no handover"
        self.central_board.raise_problem(
            title=f"Employee departed: {emp.name}",
            description=(
                f"Left {when}. {orphaned_t} tasks and {orphaned_runs or orphaned_w} "
                f"workflow runs orphaned in {dept.name}. "
                f"Plan regenerated: {report.plan_runs_reassigned} runs reassigned."
            ),
            raised_by="System",
            department=dept.name,
        )
        report.problems_raised += 1
        emp.adjust_accountability(-5)

    def _maybe_employee_leaves(
        self,
        dept: Department,
        report: DayReport,
        calendar_date: date,
    ) -> None:
        for emp in list(dept.active_employees()):
            if emp.name in STORY_NAMES:
                continue
            if random.random() < 0.04:
                self._employee_depart(dept, emp, report, calendar_date, mid_day=False)

    def _maybe_propose_solutions(self, report: DayReport) -> None:
        open_problems = self.central_board.open_problems()
        for problem in open_problems[:2]:
            if random.random() < 0.25:
                dept = random.choice(self.departments)
                active = dept.active_employees()
                if not active:
                    continue
                emp = random.choice(active)
                self.central_board.propose_solution(
                    title=f"Fix: {problem.title[:40]}",
                    description=f"Proposed by {emp.name} - reassign orphaned work by primary position",
                    raised_by=emp.name,
                    department=dept.name,
                    problem_id=problem.entry_id,
                )
                report.solutions_proposed += 1

    def simulate_day(self, calendar_date: Optional[date] = None) -> DayReport:
        if calendar_date is None:
            calendar_date = working_days_in_range(self.start_date, self.current_day_index + 1)[
                -1
            ]

        weekday_name = WEEKDAY_NAMES[calendar_date.weekday()]
        report = DayReport(
            day_index=self.current_day_index,
            calendar_date=calendar_date,
            weekday_name=weekday_name,
        )

        plan = self._ensure_week_plan(calendar_date)
        report.schedule_conflicts = len(plan.conflicts)

        for dept in self.departments:
            self._assign_work(dept)
            self._process_work(dept, report, calendar_date)
            self._maybe_employee_leaves(dept, report, calendar_date)

        self._maybe_propose_solutions(report)
        self.current_day_index += 1
        return report

    def simulate_week(self, start: Optional[date] = None, scenario: bool = False) -> WeekReport:
        if start:
            self.start_date = start
            while not is_working_day(self.start_date):
                self.start_date += timedelta(days=1)

        if not self.departments:
            self.setup()

        if scenario:
            self.apply_week_scenario()
        else:
            self.scenario = None

        employees_start = sum(len(d.active_employees()) for d in self.departments)
        days = working_days_in_range(self.start_date, 5)
        self.current_week_plan = build_weekly_workflow_plan(self.departments, days[0], days)
        self.current_week_start = days[0]
        self._log_plan_conflicts(self.current_week_plan)
        day_reports: list[DayReport] = []

        for day_date in days:
            day_reports.append(self.simulate_day(day_date))

        employees_end = sum(len(d.active_employees()) for d in self.departments)
        total_tasks = sum(len(d.tasks) for d in self.departments)
        total_workflows = sum(len(d.workflows) for d in self.departments)

        all_vision = [
            item
            for d in self.departments
            for e in d.employees
            for item in e.vision_board
        ]
        completed_vision = sum(1 for v in all_vision if v.completed)
        vision_rate = (completed_vision / len(all_vision) * 100) if all_vision else 0.0

        return WeekReport(
            start_date=days[0],
            end_date=days[-1],
            day_reports=day_reports,
            total_tasks=total_tasks,
            total_workflows=total_workflows,
            total_employees_start=employees_start,
            total_employees_end=employees_end,
            open_problems=len(self.central_board.open_problems()),
            vision_board_completion_rate=vision_rate,
            workflow_plan=self.current_week_plan,
        )

    def summary(self) -> dict:
        return {
            "departments": len(self.departments),
            "employees": sum(len(d.active_employees()) for d in self.departments),
            "tasks": sum(len(d.tasks) for d in self.departments),
            "workflows": sum(len(d.workflows) for d in self.departments),
            "evidence_count": len(self.central_board.evidence),
            "problems": len(
                [i for i in self.central_board.issues if i.issue_type == IssueType.PROBLEM]
            ),
            "solutions": len(
                [i for i in self.central_board.issues if i.issue_type == IssueType.SOLUTION]
            ),
        }
