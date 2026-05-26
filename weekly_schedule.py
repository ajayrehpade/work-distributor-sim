"""Weekly workflow schedule — each workflow has its own days, time, and duration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Optional
import random
import uuid

from models import Department, PrimaryPosition, Workflow, WorkflowStatus


WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
MINUTES_PER_UNIT = 60  # 1 capacity unit = 60 minutes


class ScheduleFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY_ONCE = "weekly_once"
    WEEKLY_TWICE = "weekly_twice"
    WEEKLY_THRICE = "weekly_thrice"
    BIWEEKLY = "biweekly"
    MONTHLY = "monthly"


class RunStatus(str, Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    MISSED = "missed"
    SKIPPED = "skipped"
    ORPHANED = "orphaned"
    CONFLICT = "conflict"


FREQUENCY_WEEKDAY_COUNT = {
    ScheduleFrequency.DAILY: 5,
    ScheduleFrequency.WEEKLY_ONCE: 1,
    ScheduleFrequency.WEEKLY_TWICE: 2,
    ScheduleFrequency.WEEKLY_THRICE: 3,
    ScheduleFrequency.BIWEEKLY: 1,
    ScheduleFrequency.MONTHLY: 1,
}


def minutes_to_units(minutes: int) -> int:
    return max(1, (minutes + MINUTES_PER_UNIT - 1) // MINUTES_PER_UNIT)


def pick_schedule_weekdays(frequency: ScheduleFrequency) -> list[int]:
    if frequency == ScheduleFrequency.DAILY:
        return [0, 1, 2, 3, 4]
    count = FREQUENCY_WEEKDAY_COUNT.get(frequency, 1)
    return sorted(random.sample(range(5), min(count, 5)))


def pick_duration_minutes() -> int:
    return random.choice([15, 20, 30, 45, 60, 75, 90, 120])


def pick_start_time() -> time:
    hour = random.randint(8, 16)
    minute = random.choice([0, 15, 30, 45])
    return time(hour=hour, minute=minute)


def add_minutes(t: time, minutes: int) -> time:
    base = datetime.combine(date.today(), t)
    end = base + timedelta(minutes=minutes)
    return end.time()


@dataclass
class WorkflowRun:
    """One scheduled execution of a workflow on a specific day."""

    run_id: str
    week_start: date
    run_date: date
    weekday_index: int
    weekday_name: str
    workflow_id: str
    workflow_name: str
    department: str
    required_position: PrimaryPosition
    duration_minutes: int
    start_time: time
    end_time: time
    assigned_to: Optional[str] = None
    assigned_name: Optional[str] = None
    status: RunStatus = RunStatus.SCHEDULED
    slot_adjusted: bool = False  # True if start time was moved to avoid overlap

    @property
    def duration_units(self) -> int:
        return minutes_to_units(self.duration_minutes)

    @property
    def time_label(self) -> str:
        return f"{self.start_time.strftime('%H:%M')}–{self.end_time.strftime('%H:%M')}"

    def start_datetime(self) -> datetime:
        return datetime.combine(self.run_date, self.start_time)

    def end_datetime(self) -> datetime:
        return datetime.combine(self.run_date, self.end_time)


@dataclass
class ScheduleConflict:
    conflict_id: str
    run_date: date
    weekday_name: str
    employee_id: str
    employee_name: str
    run_a_id: str
    run_b_id: str
    workflow_a: str
    workflow_b: str
    time_a: str
    time_b: str
    overlap_minutes: int

    @classmethod
    def create(
        cls,
        run_a: WorkflowRun,
        run_b: WorkflowRun,
        overlap_minutes: int,
    ) -> ScheduleConflict:
        return cls(
            conflict_id=str(uuid.uuid4())[:8],
            run_date=run_a.run_date,
            weekday_name=run_a.weekday_name,
            employee_id=run_a.assigned_to or "",
            employee_name=run_a.assigned_name or "Unknown",
            run_a_id=run_a.run_id,
            run_b_id=run_b.run_id,
            workflow_a=run_a.workflow_name,
            workflow_b=run_b.workflow_name,
            time_a=run_a.time_label,
            time_b=run_b.time_label,
            overlap_minutes=overlap_minutes,
        )


@dataclass
class WeeklyWorkflowPlan:
    week_start: date
    week_end: date
    runs: list[WorkflowRun] = field(default_factory=list)
    conflicts: list[ScheduleConflict] = field(default_factory=list)
    regeneration_count: int = 0
    conflicts_avoided: int = 0  # slots reassigned or shifted during distribution

    def runs_for_date(self, d: date) -> list[WorkflowRun]:
        return sorted(
            [r for r in self.runs if r.run_date == d],
            key=lambda r: (r.start_time, r.workflow_name),
        )

    def runs_for_employee(self, employee_id: str, d: date) -> list[WorkflowRun]:
        return [
            r
            for r in self.runs_for_date(d)
            if r.assigned_to == employee_id and r.status == RunStatus.SCHEDULED
        ]

    def orphan_runs_for_employee(self, employee_id: str, from_date: Optional[date] = None) -> int:
        count = 0
        for run in self.runs:
            if run.assigned_to != employee_id:
                continue
            if from_date and run.run_date < from_date:
                continue
            if run.status in (RunStatus.COMPLETED, RunStatus.CONFLICT):
                continue
            run.status = RunStatus.ORPHANED
            run.assigned_to = None
            run.assigned_name = None
            count += 1
        return count

    def clear_conflicts(self) -> None:
        self.conflicts = []
        for run in self.runs:
            if run.status == RunStatus.CONFLICT:
                run.status = RunStatus.SCHEDULED


def workflow_runs_on_day(
    workflow: Workflow,
    run_date: date,
    week_start: date,
) -> bool:
    weekday = run_date.weekday()
    if weekday not in workflow.schedule_weekdays:
        return False
    if workflow.frequency == ScheduleFrequency.BIWEEKLY.value:
        return week_start.isocalendar()[1] % 2 == 1
    if workflow.frequency == ScheduleFrequency.MONTHLY.value:
        return run_date.day <= 7 and weekday == 0
    return True


def runs_overlap_slot(
    run_date: date,
    start_a: time,
    end_a: time,
    start_b: time,
    end_b: time,
) -> bool:
    dt_start_a = datetime.combine(run_date, start_a)
    dt_end_a = datetime.combine(run_date, end_a)
    dt_start_b = datetime.combine(run_date, start_b)
    dt_end_b = datetime.combine(run_date, end_b)
    return dt_start_a < dt_end_b and dt_start_b < dt_end_a


def employee_busy_at(
    plan: WeeklyWorkflowPlan,
    employee_id: str,
    run_date: date,
    start_time: time,
    end_time: time,
    exclude_run_id: Optional[str] = None,
) -> bool:
    busy_statuses = {
        RunStatus.SCHEDULED,
        RunStatus.IN_PROGRESS,
        RunStatus.CONFLICT,
    }
    for run in plan.runs:
        if run.run_id == exclude_run_id:
            continue
        if run.assigned_to != employee_id or run.run_date != run_date:
            continue
        if run.status not in busy_statuses:
            continue
        if runs_overlap_slot(run_date, start_time, end_time, run.start_time, run.end_time):
            return True
    return False


def count_employee_runs_on_day(
    plan: WeeklyWorkflowPlan,
    employee_id: str,
    run_date: date,
) -> int:
    return sum(
        1
        for r in plan.runs
        if r.assigned_to == employee_id
        and r.run_date == run_date
        and r.status in (RunStatus.SCHEDULED, RunStatus.IN_PROGRESS)
    )


def find_free_slot_for_employee(
    plan: WeeklyWorkflowPlan,
    employee_id: str,
    run_date: date,
    duration_minutes: int,
    preferred_start: time,
    work_start: time = time(8, 0),
    work_end: time = time(17, 0),
) -> Optional[tuple[time, time]]:
    """Find a gap in the employee calendar, preferring near preferred_start."""
    step = 15
    start_min = work_start.hour * 60 + work_start.minute
    end_limit = work_end.hour * 60 + work_end.minute - duration_minutes
    pref = preferred_start.hour * 60 + preferred_start.minute

    try_order: list[int] = []
    for delta in range(0, (end_limit - start_min) // step + 1):
        for signed in (0, delta, -delta):
            m = pref + signed
            if start_min <= m <= end_limit and m not in try_order:
                try_order.append(m)

    for m in range(start_min, end_limit + 1, step):
        if m not in try_order:
            try_order.append(m)

    for minutes in try_order:
        slot_start = time(minutes // 60, minutes % 60)
        slot_end = add_minutes(slot_start, duration_minutes)
        if not employee_busy_at(plan, employee_id, run_date, slot_start, slot_end):
            return slot_start, slot_end
    return None


def distribute_run_to_employee(
    dept: Department,
    workflow: Workflow,
    plan: WeeklyWorkflowPlan,
    run_date: date,
    exclude_ids: Optional[set[str]] = None,
) -> tuple[Optional[str], Optional[str], time, time, bool]:
    """
    Pick employee + time slot with NO overlap on their calendar.
    Returns (emp_id, emp_name, start, end, slot_adjusted).
    """
    candidates = dept.employees_for_position(workflow.required_position)
    if exclude_ids:
        candidates = [e for e in candidates if e.employee_id not in exclude_ids]
    if not candidates:
        end_t = add_minutes(workflow.scheduled_start_time, workflow.duration_minutes)
        return None, None, workflow.scheduled_start_time, end_t, False

    preferred_start = workflow.scheduled_start_time
    preferred_end = add_minutes(preferred_start, workflow.duration_minutes)

    # 1) Prefer employee who is FREE at the workflow's natural time (least loaded first)
    free_at_natural: list = []
    for emp in candidates:
        if not employee_busy_at(plan, emp.employee_id, run_date, preferred_start, preferred_end):
            free_at_natural.append(emp)

    if free_at_natural:
        chosen = min(free_at_natural, key=lambda e: count_employee_runs_on_day(plan, e.employee_id, run_date))
        return chosen.employee_id, chosen.name, preferred_start, preferred_end, False

    # 2) No one free at natural time — find an alternate slot (shift time, same employee)
    ranked = sorted(candidates, key=lambda e: count_employee_runs_on_day(plan, e.employee_id, run_date))
    for emp in ranked:
        slot = find_free_slot_for_employee(
            plan, emp.employee_id, run_date, workflow.duration_minutes, preferred_start
        )
        if slot:
            return emp.employee_id, emp.name, slot[0], slot[1], True

    end_t = add_minutes(preferred_start, workflow.duration_minutes)
    return None, None, preferred_start, end_t, False


def assign_employee_for_run(
    dept: Department,
    workflow: Workflow,
    plan: Optional[WeeklyWorkflowPlan] = None,
    run_date: Optional[date] = None,
    exclude_ids: Optional[set[str]] = None,
) -> tuple[Optional[str], Optional[str]]:
    """Legacy wrapper — use distribute_run_to_employee when plan + date are known."""
    if plan and run_date:
        emp_id, emp_name, _, _, _ = distribute_run_to_employee(dept, workflow, plan, run_date, exclude_ids)
        return emp_id, emp_name
    candidates = dept.employees_for_position(workflow.required_position)
    if exclude_ids:
        candidates = [e for e in candidates if e.employee_id not in exclude_ids]
    if not candidates:
        return None, None
    chosen = random.choice(candidates)
    return chosen.employee_id, chosen.name


def runs_time_overlap(a: WorkflowRun, b: WorkflowRun) -> bool:
    if a.run_date != b.run_date:
        return False
    if not a.assigned_to or a.assigned_to != b.assigned_to:
        return False
    if a.run_id == b.run_id:
        return False
    active = {
        RunStatus.SCHEDULED,
        RunStatus.IN_PROGRESS,
        RunStatus.CONFLICT,
    }
    if a.status not in active or b.status not in active:
        return False
    start_a, end_a = a.start_datetime(), a.end_datetime()
    start_b, end_b = b.start_datetime(), b.end_datetime()
    return start_a < end_b and start_b < end_a


def overlap_minutes(a: WorkflowRun, b: WorkflowRun) -> int:
    if not runs_time_overlap(a, b):
        return 0
    latest_start = max(a.start_datetime(), b.start_datetime())
    earliest_end = min(a.end_datetime(), b.end_datetime())
    return max(0, int((earliest_end - latest_start).total_seconds() // 60))


def detect_schedule_conflicts(plan: WeeklyWorkflowPlan) -> list[ScheduleConflict]:
    """Find overlapping workflow runs for the same employee on the same day."""
    plan.clear_conflicts()
    found: list[ScheduleConflict] = []
    seen_pairs: set[tuple[str, str]] = set()

    active_runs = [
        r
        for r in plan.runs
        if r.assigned_to
        and r.status in (RunStatus.SCHEDULED, RunStatus.IN_PROGRESS, RunStatus.CONFLICT)
    ]

    for i, run_a in enumerate(active_runs):
        for run_b in active_runs[i + 1 :]:
            if not runs_time_overlap(run_a, run_b):
                continue
            pair_key = tuple(sorted([run_a.run_id, run_b.run_id]))
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            minutes = overlap_minutes(run_a, run_b)
            conflict = ScheduleConflict.create(run_a, run_b, minutes)
            found.append(conflict)
            later = run_b if run_b.start_datetime() >= run_a.start_datetime() else run_a
            later.status = RunStatus.CONFLICT

    plan.conflicts = found
    return found


def find_department_for_run(departments: list[Department], run: WorkflowRun) -> Optional[Department]:
    for dept in departments:
        if dept.name == run.department:
            return dept
    return None


def find_workflow_in_dept(dept: Department, workflow_id: str) -> Optional[Workflow]:
    for wf in dept.workflows:
        if wf.workflow_id == workflow_id:
            return wf
    return None


def regenerate_plan_after_departure(
    plan: WeeklyWorkflowPlan,
    departments: list[Department],
    departed_employee_id: str,
    from_date: date,
) -> dict[str, int]:
    """
    Reassign orphaned runs from from_date onward after an employee leaves.
    Preserves completed runs; rebuilds future assignments and re-checks conflicts.
    """
    reassigned = 0
    still_orphaned = 0

    for run in plan.runs:
        if run.run_date < from_date:
            continue
        if run.status != RunStatus.ORPHANED:
            continue

        dept = find_department_for_run(departments, run)
        if not dept:
            still_orphaned += 1
            continue

        workflow = find_workflow_in_dept(dept, run.workflow_id)
        if not workflow:
            still_orphaned += 1
            continue

        emp_id, emp_name, start_t, end_t, adjusted = distribute_run_to_employee(
            dept,
            workflow,
            plan,
            run.run_date,
            exclude_ids={departed_employee_id},
        )
        if emp_id:
            run.assigned_to = emp_id
            run.assigned_name = emp_name
            run.start_time = start_t
            run.end_time = end_t
            run.slot_adjusted = adjusted
            run.status = RunStatus.SCHEDULED
            if adjusted:
                plan.conflicts_avoided += 1
            workflow.assigned_to = emp_id
            if workflow.status == WorkflowStatus.ORPHANED:
                workflow.status = WorkflowStatus.ACTIVE
            reassigned += 1
        else:
            run.status = RunStatus.SKIPPED
            still_orphaned += 1

    plan.regeneration_count += 1
    conflicts = detect_schedule_conflicts(plan)
    return {
        "reassigned": reassigned,
        "still_orphaned": still_orphaned,
        "conflicts": len(conflicts),
        "regeneration_count": plan.regeneration_count,
    }


def conflict_summary_rows(plan: WeeklyWorkflowPlan) -> list[dict]:
    return [
        {
            "id": c.conflict_id,
            "day": c.weekday_name,
            "date": str(c.run_date),
            "employee": c.employee_name,
            "workflow_a": c.workflow_a,
            "time_a": c.time_a,
            "workflow_b": c.workflow_b,
            "time_b": c.time_b,
            "overlap_min": c.overlap_minutes,
        }
        for c in plan.conflicts
    ]


def build_weekly_workflow_plan(
    departments: list[Department],
    week_start: date,
    week_days: list[date],
) -> WeeklyWorkflowPlan:
    """
    Create the full workflow run schedule for one Mon–Fri week.

    Distribution rules (prevents duplicate/overlapping work):
    1. Assign per RUN slot, not once per workflow for the whole week.
    2. Only assign to an employee who is FREE at that time on that day.
    3. If the natural time is taken, shift to the next free slot OR assign
       to another employee with the same primary position who is free.
    4. Conflict detection runs last as an audit — should find zero overlaps.
    """
    plan = WeeklyWorkflowPlan(
        week_start=week_start,
        week_end=week_days[-1] if week_days else week_start,
    )

    pending: list[tuple[Department, Workflow, date]] = []
    for dept in departments:
        for workflow in dept.workflows:
            if workflow.status in (WorkflowStatus.COMPLETED, WorkflowStatus.ORPHANED):
                continue
            for run_date in week_days:
                if workflow_runs_on_day(workflow, run_date, week_start):
                    pending.append((dept, workflow, run_date))

    # Schedule earlier times first so distribution fills the calendar cleanly
    pending.sort(
        key=lambda x: (
            x[2],
            x[1].scheduled_start_time,
            x[1].name,
        )
    )

    for dept, workflow, run_date in pending:
        emp_id, emp_name, start_t, end_t, adjusted = distribute_run_to_employee(
            dept, workflow, plan, run_date
        )
        if emp_id:
            workflow.assigned_to = emp_id
            if workflow.status == WorkflowStatus.PENDING:
                workflow.status = WorkflowStatus.ACTIVE
            if adjusted:
                plan.conflicts_avoided += 1
            status = RunStatus.SCHEDULED
        else:
            status = RunStatus.SKIPPED

        plan.runs.append(
            WorkflowRun(
                run_id=str(uuid.uuid4())[:8],
                week_start=week_start,
                run_date=run_date,
                weekday_index=run_date.weekday(),
                weekday_name=WEEKDAY_NAMES[run_date.weekday()],
                workflow_id=workflow.workflow_id,
                workflow_name=workflow.name,
                department=dept.name,
                required_position=workflow.required_position,
                duration_minutes=workflow.duration_minutes,
                start_time=start_t,
                end_time=end_t,
                assigned_to=emp_id,
                assigned_name=emp_name,
                status=status,
                slot_adjusted=adjusted,
            )
        )

    detect_schedule_conflicts(plan)
    return plan


def plan_summary_rows(plan: WeeklyWorkflowPlan) -> list[dict]:
    return [
        {
            "day": r.weekday_name,
            "date": str(r.run_date),
            "time": r.time_label,
            "duration_min": r.duration_minutes,
            "units": r.duration_units,
            "workflow": r.workflow_name,
            "department": r.department,
            "position": r.required_position.value,
            "employee": r.assigned_name or "—",
            "status": r.status.value,
            "conflict": r.status == RunStatus.CONFLICT,
            "time_adjusted": r.slot_adjusted,
        }
        for r in sorted(plan.runs, key=lambda x: (x.run_date, x.start_time, x.workflow_name))
    ]


def plan_timeline_rows(plan: WeeklyWorkflowPlan) -> list[dict]:
    rows: list[dict] = []
    for r in plan.runs:
        if r.status in (RunStatus.SKIPPED, RunStatus.ORPHANED):
            continue
        start_dt = datetime.combine(r.run_date, r.start_time)
        end_dt = datetime.combine(r.run_date, r.end_time)
        rows.append(
            {
                "workflow": r.workflow_name,
                "department": r.department,
                "employee": r.assigned_name or "Unassigned",
                "day": r.weekday_name,
                "start": start_dt,
                "end": end_dt,
                "duration_min": r.duration_minutes,
                "status": r.status.value,
            }
        )
    return rows


def plan_by_day_counts(plan: WeeklyWorkflowPlan) -> list[dict]:
    rows: list[dict] = []
    for day_name in WEEKDAY_NAMES:
        day_runs = [r for r in plan.runs if r.weekday_name == day_name]
        rows.append(
            {
                "day": day_name[:3],
                "scheduled": len(day_runs),
                "completed": sum(1 for r in day_runs if r.status == RunStatus.COMPLETED),
                "minutes": sum(r.duration_minutes for r in day_runs),
            }
        )
    return rows
