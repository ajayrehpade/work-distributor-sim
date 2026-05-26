"""Core domain models for the Work Distributor simulation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import Enum
from typing import Optional
import random
import uuid


class PrimaryPosition(str, Enum):
    MANAGER = "Manager"
    DEVELOPER = "Developer"
    ANALYST = "Analyst"
    DESIGNER = "Designer"
    QA = "QA Engineer"
    SUPPORT = "Support"
    LEAD = "Team Lead"
    SPECIALIST = "Specialist"


DEPARTMENT_NAMES = [
    "Engineering",
    "Operations",
    "Marketing",
    "Finance",
    "HR",
    "Customer Success",
    "Product",
]


class TaskStatus(str, Enum):
    NEW = "new"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    ORPHANED = "orphaned"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    ORPHANED = "orphaned"
    MISSED = "missed"


class WorkPace(str, Enum):
    SLOW = "slow"
    NORMAL = "normal"
    FAST = "fast"


class IssueType(str, Enum):
    PROBLEM = "problem"
    SOLUTION = "solution"


@dataclass
class Evidence:
    evidence_id: str
    title: str
    description: str
    created_by: str
    created_at: datetime
    related_entity_type: str
    related_entity_id: str

    @classmethod
    def create(
        cls,
        title: str,
        description: str,
        created_by: str,
        related_entity_type: str,
        related_entity_id: str,
    ) -> Evidence:
        return cls(
            evidence_id=str(uuid.uuid4())[:8],
            title=title,
            description=description,
            created_by=created_by,
            created_at=datetime.now(),
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )


@dataclass
class IssueEntry:
    entry_id: str
    issue_type: IssueType
    title: str
    description: str
    raised_by: str
    department: str
    created_at: datetime
    evidence_ids: list[str] = field(default_factory=list)
    linked_problem_id: Optional[str] = None
    resolved: bool = False

    @classmethod
    def create(
        cls,
        issue_type: IssueType,
        title: str,
        description: str,
        raised_by: str,
        department: str,
        evidence_ids: Optional[list[str]] = None,
        linked_problem_id: Optional[str] = None,
    ) -> IssueEntry:
        return cls(
            entry_id=str(uuid.uuid4())[:8],
            issue_type=issue_type,
            title=title,
            description=description,
            raised_by=raised_by,
            department=department,
            created_at=datetime.now(),
            evidence_ids=evidence_ids or [],
            linked_problem_id=linked_problem_id,
        )


@dataclass
class VisionBoardItem:
    item_id: str
    title: str
    target_date: date
    progress: float = 0.0
    completed: bool = False

    @classmethod
    def create(cls, title: str, target_date: date) -> VisionBoardItem:
        return cls(
            item_id=str(uuid.uuid4())[:8],
            title=title,
            target_date=target_date,
        )


@dataclass
class Employee:
    employee_id: str
    name: str
    department: str
    primary_position: PrimaryPosition
    accountability_score: float = 50.0
    active: bool = True
    vision_board: list[VisionBoardItem] = field(default_factory=list)
    tasks_completed: int = 0
    tasks_orphaned: int = 0
    workflows_completed: int = 0
    evidence_logged: int = 0
    problems_raised: int = 0
    # Work pace: 2.0 = double speed (finishes early), 0.5 = half speed (misses deadlines)
    work_pace: float = 1.0
    pace_label: WorkPace = WorkPace.NORMAL
    tasks_missed: int = 0
    workflows_missed: int = 0
    idle_units_today: float = 0.0
    left_mid_day: bool = False
    # Cumulative capacity used (units) across the simulation
    task_units_spent: int = 0
    workflow_units_spent: int = 0
    vision_units_spent: int = 0

    @classmethod
    def create(
        cls,
        name: str,
        department: str,
        primary_position: PrimaryPosition,
        vision_items: int = 3,
        start_date: Optional[date] = None,
    ) -> Employee:
        start = start_date or date.today()
        board = [
            VisionBoardItem.create(
                title=f"Goal {i + 1}: {primary_position.value} excellence",
                target_date=date.fromordinal(start.toordinal() + random.randint(30, 90)),
            )
            for i in range(vision_items)
        ]
        return cls(
            employee_id=str(uuid.uuid4())[:8],
            name=name,
            department=department,
            primary_position=primary_position,
            vision_board=board,
        )

    def work_on_vision_board(self) -> None:
        """Employees rarely complete vision board items — accountability focus is daily work."""
        if not self.active or not self.vision_board:
            return
        for item in self.vision_board:
            if item.completed:
                continue
            if random.random() < 0.08:
                item.progress = min(100.0, item.progress + random.uniform(5, 15))
            if item.progress >= 100:
                item.completed = True

    def adjust_accountability(self, delta: float) -> None:
        self.accountability_score = max(0.0, min(100.0, self.accountability_score + delta))

    def assigned_task_count(self, dept: "Department") -> int:
        return sum(
            1
            for t in dept.tasks
            if t.assigned_to == self.employee_id
            and t.status in (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED)
        )

    def assigned_workflow_count(self, dept: "Department") -> int:
        return sum(
            1
            for w in dept.workflows
            if w.assigned_to == self.employee_id
            and w.status in (WorkflowStatus.ACTIVE, WorkflowStatus.BLOCKED)
        )


@dataclass
class Task:
    task_id: str
    title: str
    department: str
    required_position: PrimaryPosition
    status: TaskStatus = TaskStatus.NEW
    assigned_to: Optional[str] = None
    created_day: int = 0
    completed_day: Optional[int] = None

    @classmethod
    def create(
        cls,
        title: str,
        department: str,
        required_position: PrimaryPosition,
        created_day: int,
    ) -> Task:
        return cls(
            task_id=str(uuid.uuid4())[:8],
            title=title,
            department=department,
            required_position=required_position,
            created_day=created_day,
        )


@dataclass
class Workflow:
    workflow_id: str
    name: str
    department: str
    required_position: PrimaryPosition
    status: WorkflowStatus = WorkflowStatus.PENDING
    assigned_to: Optional[str] = None
    frequency: str = "weekly_once"
    duration_minutes: int = 30
    schedule_weekdays: list[int] = field(default_factory=lambda: [0])
    scheduled_start_time: time = field(default_factory=lambda: time(9, 0))

    @classmethod
    def create(
        cls,
        name: str,
        department: str,
        required_position: PrimaryPosition,
    ) -> Workflow:
        from weekly_schedule import (
            ScheduleFrequency,
            pick_duration_minutes,
            pick_schedule_weekdays,
            pick_start_time,
        )

        frequency = random.choice(list(ScheduleFrequency))
        weekdays = pick_schedule_weekdays(frequency)
        return cls(
            workflow_id=str(uuid.uuid4())[:8],
            name=name,
            department=department,
            required_position=required_position,
            frequency=frequency.value,
            duration_minutes=pick_duration_minutes(),
            schedule_weekdays=weekdays,
            scheduled_start_time=pick_start_time(),
        )


@dataclass
class Department:
    department_id: int
    name: str
    employees: list[Employee] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)
    workflows: list[Workflow] = field(default_factory=list)

    def active_employees(self) -> list[Employee]:
        return [e for e in self.employees if e.active]

    def employees_for_position(self, position: PrimaryPosition) -> list[Employee]:
        return [
            e
            for e in self.active_employees()
            if e.primary_position == position
        ]

    def orphan_work_for_employee(self, employee_id: str) -> tuple[int, int]:
        orphaned_tasks = 0
        orphaned_workflows = 0
        for task in self.tasks:
            if task.assigned_to == employee_id and task.status not in (
                TaskStatus.COMPLETED,
                TaskStatus.ORPHANED,
            ):
                task.status = TaskStatus.ORPHANED
                task.assigned_to = None
                orphaned_tasks += 1
        for workflow in self.workflows:
            if workflow.assigned_to == employee_id and workflow.status not in (
                WorkflowStatus.COMPLETED,
                WorkflowStatus.ORPHANED,
            ):
                workflow.status = WorkflowStatus.ORPHANED
                workflow.assigned_to = None
                orphaned_workflows += 1
        return orphaned_tasks, orphaned_workflows


@dataclass
class CentralBoard:
    """Central place for evidence, problems, and solutions."""

    evidence: list[Evidence] = field(default_factory=list)
    issues: list[IssueEntry] = field(default_factory=list)

    def log_evidence(
        self,
        title: str,
        description: str,
        created_by: str,
        related_entity_type: str,
        related_entity_id: str,
    ) -> Evidence:
        entry = Evidence.create(
            title=title,
            description=description,
            created_by=created_by,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
        )
        self.evidence.append(entry)
        return entry

    def raise_problem(
        self,
        title: str,
        description: str,
        raised_by: str,
        department: str,
        evidence_ids: Optional[list[str]] = None,
    ) -> IssueEntry:
        entry = IssueEntry.create(
            issue_type=IssueType.PROBLEM,
            title=title,
            description=description,
            raised_by=raised_by,
            department=department,
            evidence_ids=evidence_ids or [],
        )
        self.issues.append(entry)
        return entry

    def propose_solution(
        self,
        title: str,
        description: str,
        raised_by: str,
        department: str,
        problem_id: str,
        evidence_ids: Optional[list[str]] = None,
    ) -> IssueEntry:
        entry = IssueEntry.create(
            issue_type=IssueType.SOLUTION,
            title=title,
            description=description,
            raised_by=raised_by,
            department=department,
            evidence_ids=evidence_ids or [],
            linked_problem_id=problem_id,
        )
        self.issues.append(entry)
        return entry

    def open_problems(self) -> list[IssueEntry]:
        resolved_ids = {
            i.linked_problem_id
            for i in self.issues
            if i.issue_type == IssueType.SOLUTION and i.linked_problem_id
        }
        return [
            i
            for i in self.issues
            if i.issue_type == IssueType.PROBLEM and i.entry_id not in resolved_ids
        ]

    def solutions_for(self, problem_id: str) -> list[IssueEntry]:
        return [
            i
            for i in self.issues
            if i.issue_type == IssueType.SOLUTION and i.linked_problem_id == problem_id
        ]
