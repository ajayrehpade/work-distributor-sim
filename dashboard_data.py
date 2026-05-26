"""Serialize simulation state for the visual dashboard."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from models import IssueType, TaskStatus, WorkflowStatus
from simulation import DayReport, WeekReport, WorkDistributorSimulation
from work_division import (
    DAILY_CAPACITY_UNITS,
    TASK_CAPACITY_UNITS,
    VISION_CAPACITY_UNITS,
    WORKFLOW_CAPACITY_MINUTES,
    WORKFLOW_CAPACITY_UNITS,
    WORK_DIVISION_RULES,
)


def task_status_counts(sim: WorkDistributorSimulation) -> dict[str, int]:
    counts: dict[str, int] = {}
    for dept in sim.departments:
        for task in dept.tasks:
            key = task.status.value
            counts[key] = counts.get(key, 0) + 1
    return counts


def workflow_status_counts(sim: WorkDistributorSimulation) -> dict[str, int]:
    counts: dict[str, int] = {}
    for dept in sim.departments:
        for wf in dept.workflows:
            key = wf.status.value
            counts[key] = counts.get(key, 0) + 1
    return counts


def department_metrics(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dept in sim.departments:
        rows.append(
            {
                "department": dept.name,
                "employees": len(dept.active_employees()),
                "total_employees": len(dept.employees),
                "tasks": len(dept.tasks),
                "workflows": len(dept.workflows),
                "tasks_completed": sum(1 for t in dept.tasks if t.status == TaskStatus.COMPLETED),
                "tasks_orphaned": sum(1 for t in dept.tasks if t.status == TaskStatus.ORPHANED),
                "workflows_completed": sum(
                    1 for w in dept.workflows if w.status == WorkflowStatus.COMPLETED
                ),
                "workflows_orphaned": sum(
                    1 for w in dept.workflows if w.status == WorkflowStatus.ORPHANED
                ),
            }
        )
    return rows


def employee_metrics(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dept in sim.departments:
        for emp in dept.employees:
            vision_done = sum(1 for v in emp.vision_board if v.completed)
            vision_total = len(emp.vision_board)
            vision_pct = (
                sum(v.progress for v in emp.vision_board) / vision_total if vision_total else 0
            )
            total_units = (
                emp.task_units_spent + emp.workflow_units_spent + emp.vision_units_spent
            )
            rows.append(
                {
                    "name": emp.name,
                    "department": dept.name,
                    "position": emp.primary_position.value,
                    "active": emp.active,
                    "accountability": round(emp.accountability_score, 1),
                    "tasks_assigned": emp.assigned_task_count(dept),
                    "tasks_completed": emp.tasks_completed,
                    "tasks_orphaned": emp.tasks_orphaned,
                    "workflows_assigned": emp.assigned_workflow_count(dept),
                    "workflows_completed": emp.workflows_completed,
                    "evidence_logged": emp.evidence_logged,
                    "problems_raised": emp.problems_raised,
                    "vision_done": vision_done,
                    "vision_total": vision_total,
                    "vision_progress": round(vision_pct, 1),
                    "capacity_tasks": emp.task_units_spent,
                    "capacity_workflows": emp.workflow_units_spent,
                    "capacity_vision": emp.vision_units_spent,
                    "capacity_total": total_units,
                }
            )
    return rows


def employee_work_split_chart(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    """Stacked capacity data for dashboard — how each employee divides their day."""
    rows: list[dict[str, Any]] = []
    for dept in sim.departments:
        for emp in dept.active_employees():
            label = f"{emp.name} ({dept.name[:3]})"
            rows.append({"employee": label, "bucket": "Tasks", "units": emp.task_units_spent})
            rows.append(
                {"employee": label, "bucket": "Workflows", "units": emp.workflow_units_spent}
            )
            rows.append(
                {"employee": label, "bucket": "Vision", "units": emp.vision_units_spent}
            )
            idle = max(
                0,
                DAILY_CAPACITY_UNITS * sim.current_day_index
                - emp.task_units_spent
                - emp.workflow_units_spent
                - emp.vision_units_spent,
            )
            if sim.current_day_index > 0:
                rows.append({"employee": label, "bucket": "Unused", "units": idle})
    return rows


def work_division_rules_table() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for bucket, rules in WORK_DIVISION_RULES.items():
        rows.append(
            {
                "bucket": bucket,
                "owner": rules["owner"],
                "stored_on": rules["lives_on"],
                "match": rules["match_rule"],
                "priority": str(rules["priority"]),
                "accountability": rules["accountability"],
            }
        )
    return rows


def daily_capacity_limits() -> dict[str, int]:
    return {
        "daily_total": DAILY_CAPACITY_UNITS,
        "tasks_max": TASK_CAPACITY_UNITS,
        "workflows_max": WORKFLOW_CAPACITY_UNITS,
        "workflow_minutes_max": WORKFLOW_CAPACITY_MINUTES,
        "vision_max": VISION_CAPACITY_UNITS,
    }


def weekly_schedule_rows(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    plan = sim.current_week_plan
    if not plan:
        return []
    from weekly_schedule import plan_summary_rows

    return plan_summary_rows(plan)


def schedule_conflict_rows(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    plan = sim.current_week_plan
    if not plan:
        return []
    from weekly_schedule import conflict_summary_rows

    return conflict_summary_rows(plan)


def weekly_schedule_by_day(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    plan = sim.current_week_plan
    if not plan:
        return []
    from weekly_schedule import plan_by_day_counts

    return plan_by_day_counts(plan)


def workflow_template_rows(sim: WorkDistributorSimulation) -> list[dict[str, Any]]:
    from weekly_schedule import WEEKDAY_NAMES

    rows: list[dict[str, Any]] = []
    for dept in sim.departments:
        for wf in dept.workflows[:200]:
            days = ", ".join(WEEKDAY_NAMES[d] for d in wf.schedule_weekdays)
            rows.append(
                {
                    "workflow": wf.name,
                    "department": dept.name,
                    "position": wf.required_position.value,
                    "frequency": wf.frequency,
                    "days": days,
                    "start": wf.scheduled_start_time.strftime("%H:%M"),
                    "duration_min": wf.duration_minutes,
                }
            )
    return rows


def central_board_rows(sim: WorkDistributorSimulation) -> tuple[list[dict], list[dict]]:
    evidence = [
        {
            "id": ev.evidence_id,
            "title": ev.title,
            "by": ev.created_by,
            "type": ev.related_entity_type,
            "when": ev.created_at.strftime("%Y-%m-%d %H:%M"),
        }
        for ev in sim.central_board.evidence
    ]
    issues: list[dict[str, Any]] = []
    for issue in sim.central_board.issues:
        resolved = False
        if issue.issue_type == IssueType.PROBLEM:
            resolved = bool(sim.central_board.solutions_for(issue.entry_id))
        issues.append(
            {
                "id": issue.entry_id,
                "type": issue.issue_type.value,
                "title": issue.title,
                "department": issue.department,
                "by": issue.raised_by,
                "status": "resolved" if resolved else "open",
                "linked": issue.linked_problem_id or "",
                "when": issue.created_at.strftime("%Y-%m-%d %H:%M"),
            }
        )
    return evidence, issues


def day_report_rows(reports: list[DayReport]) -> list[dict[str, Any]]:
    return [
        {
            "day": r.weekday_name[:3],
            "date": str(r.calendar_date),
            "tasks_completed": r.tasks_completed,
            "workflows_completed": r.workflows_completed,
            "tasks_orphaned": r.tasks_orphaned,
            "workflows_orphaned": r.workflows_orphaned,
            "problems": r.problems_raised,
            "solutions": r.solutions_proposed,
            "evidence": r.evidence_logged,
            "departures": len(r.employees_left),
            "mid_day_departures": len(r.mid_day_departures),
            "pace_events": len(r.pace_events),
        }
        for r in reports
    ]


def story_cast_rows() -> list[dict[str, Any]]:
    from story_cast import STORY_CAST

    return [
        {
            "character": char.name,
            "department": char.department,
            "pace": char.pace_label,
            "pace_multiplier": char.pace,
            "story": char.story_line,
        }
        for char in STORY_CAST
    ]


def week_story_event_rows(lesson_report) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for ev in lesson_report.all_events():
        rows.append(
            {
                "actor": ev.actor_name,
                "role": ev.actor_role.value,
                "outcome": ev.outcome.value,
                "headline": ev.headline,
                "policy": ev.policy_code,
                "faq": ev.policy.faq_id,
                "day": ev.day or "",
            }
        )
    return rows


def kpi_summary(sim: WorkDistributorSimulation, week: Optional[WeekReport] = None) -> dict[str, Any]:
    s = sim.summary()
    task_counts = task_status_counts(sim)
    wf_counts = workflow_status_counts(sim)
    all_vision = [
        item for d in sim.departments for e in d.employees for item in e.vision_board
    ]
    vision_complete = sum(1 for v in all_vision if v.completed)
    return {
        "departments": s["departments"],
        "employees_active": s["employees"],
        "tasks_total": s["tasks"],
        "workflows_total": s["workflows"],
        "evidence": s["evidence_count"],
        "problems": s["problems"],
        "solutions": s["solutions"],
        "open_problems": len(sim.central_board.open_problems()),
        "tasks_completed": task_counts.get("completed", 0),
        "tasks_orphaned": task_counts.get("orphaned", 0),
        "workflows_completed": wf_counts.get("completed", 0),
        "workflows_orphaned": wf_counts.get("orphaned", 0),
        "vision_items": len(all_vision),
        "vision_complete": vision_complete,
        "vision_rate": round(vision_complete / len(all_vision) * 100, 1) if all_vision else 0,
        "day_index": sim.current_day_index,
        "week_complete": sim.current_day_index >= 5,
        "employees_start": week.total_employees_start if week else s["employees"],
        "employees_end": week.total_employees_end if week else s["employees"],
        "schedule_conflicts": len(sim.current_week_plan.conflicts) if sim.current_week_plan else 0,
        "conflicts_avoided": sim.current_week_plan.conflicts_avoided if sim.current_week_plan else 0,
        "plan_regenerations": sim.current_week_plan.regeneration_count if sim.current_week_plan else 0,
    }
