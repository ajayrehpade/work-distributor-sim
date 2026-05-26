"""Weekly lesson game - full Mon-Fri sim with actor wins, failures, and FAQ links."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from actors import (
    CAST,
    ActorProfile,
    ActorRole,
    LessonEvent,
    OutcomeType,
    event,
)
from story_cast import (
    MID_DAY_LEAVE_DAY_INDEX,
    STORY_CAST,
    STORY_FAST,
    STORY_LEAVER,
    STORY_NAMES,
    STORY_SLOW,
    install_story_cast,
)
from models import IssueType, TaskStatus
from policies import POLICIES
from simulation import WorkDistributorSimulation, WeekReport


@dataclass
class WeekLessonReport:
    week: WeekReport
    sim: WorkDistributorSimulation
    day_stories: list[str] = field(default_factory=list)
    connections: list[tuple[str, str, str]] = field(default_factory=list)
    cast: dict[ActorRole, ActorProfile] = field(default_factory=dict)

    def all_events(self) -> list[LessonEvent]:
        out: list[LessonEvent] = []
        for profile in self.cast.values():
            out.extend(profile.wins)
            out.extend(profile.failures)
            out.extend(profile.lessons)
        return sorted(out, key=lambda e: (e.day or "Z", e.actor_role.value))


def _clone_cast() -> dict[ActorRole, ActorProfile]:
    return {
        role: ActorProfile(role, p.name, p.title)
        for role, p in CAST.items()
    }


def analyze_week(sim: WorkDistributorSimulation, week: WeekReport) -> WeekLessonReport:
    report = WeekLessonReport(week=week, sim=sim, cast=_clone_cast())
    cast = report.cast

    def add(ev: LessonEvent) -> None:
        cast[ev.actor_role].add(ev)
        report.connections.append((ev.headline, ev.policy_code, ev.policy.title))

    # --- Day-by-day narrative ---
    for dr in week.day_reports:
        line = (
            f"{dr.weekday_name}: +{dr.tasks_completed} tasks, +{dr.workflows_completed} workflows, "
            f"{dr.problems_raised} problems, {dr.evidence_logged} evidence"
        )
        if dr.employees_left:
            line += f" | DEPARTURE: {', '.join(dr.employees_left)}"
        if dr.plan_regenerations:
            line += f" | plan regenerated ({dr.plan_runs_reassigned} runs reassigned)"
        if dr.mid_day_departures:
            line += f" | MID-DAY LEAVE: {', '.join(dr.mid_day_departures)}"
        if dr.pace_events:
            line += f" | pace: {'; '.join(dr.pace_events)}"
        report.day_stories.append(line)

        if dr.problems_raised > 0 and dr.evidence_logged > 0:
            add(event(
                ActorRole.EMPLOYEE, "Staff collective", OutcomeType.WIN,
                f"Raised blockers with evidence on {dr.weekday_name}",
                f"{dr.problems_raised} problem(s) logged with supporting evidence - accountability, not silence.",
                "POL-Q16", dr.weekday_name,
            ))
            add(event(
                ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.LESSON,
                f"Central board activity on {dr.weekday_name}",
                "Problems hit the central board - HR can track and assign solutions.",
                "POL-Q15", dr.weekday_name,
            ))

        if dr.employees_left:
            for dep in dr.employees_left:
                is_mid = "[mid-day]" in dep
                clean = dep.replace(" [mid-day]", "")
                add(event(
                    ActorRole.EMPLOYEE, clean.split(" (")[0], OutcomeType.FAILURE,
                    f"Departed {'mid-day' if is_mid else 'mid-week'} ({dr.weekday_name}) - no handover",
                    "Open tasks and workflow runs orphaned; team absorbs spike short term.",
                    "POL-Q20" if is_mid else "POL-Q5", dr.weekday_name,
                ))
                add(event(
                    ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.LESSON,
                    f"Departure response on {dr.weekday_name}",
                    "HR must review orphaned count, regeneration, and staffing - not blame one survivor.",
                    "POL-Q11", dr.weekday_name,
                ))
                add(event(
                    ActorRole.TEAM_LEAD, cast[ActorRole.TEAM_LEAD].name, OutcomeType.FAILURE,
                    f"Team gap after departure ({dr.weekday_name})",
                    "Lead should trigger replan review and escalate if load stays high.",
                    "POL-ESC", dr.weekday_name,
                ))

        if dr.plan_runs_reassigned > 0:
            add(event(
                ActorRole.DISTRIBUTOR, "Aria", OutcomeType.WIN,
                f"Replanned {dr.plan_runs_reassigned} runs after departure",
                "Orphaned workflow runs reassigned by primary position.",
                "POL-Q5", dr.weekday_name,
            ))

    # --- Work pace story (fast / slow employees) ---
    if sim.scenario:
        _, fast_emp = sim._find_employee(sim.scenario.fast_employee_id or "")
        _, slow_emp = sim._find_employee(sim.scenario.slow_employee_id or "")
        _, leave_emp = sim._find_employee(sim.scenario.mid_day_leaver_id or "")

        if fast_emp:
            add(event(
                ActorRole.EMPLOYEE, STORY_FAST.name, OutcomeType.WIN,
                f"{STORY_FAST.name} worked at double speed",
                f"Completed {fast_emp.tasks_completed} tasks and {fast_emp.workflows_completed} workflows "
                f"with capacity to spare ({fast_emp.idle_units_today:.1f} units left last day).",
                "POL-Q19",
            ))
        if slow_emp:
            add(event(
                ActorRole.EMPLOYEE, STORY_SLOW.name, OutcomeType.FAILURE,
                f"{STORY_SLOW.name} worked slowly - missed deadlines",
                f"Missed {slow_emp.workflows_missed} scheduled workflow run(s); "
                f"tasks left incomplete when day ran out.",
                "POL-Q19",
            ))
            add(event(
                ActorRole.TEAM_LEAD, cast[ActorRole.TEAM_LEAD].name, OutcomeType.LESSON,
                f"Review load for slow-paced worker {STORY_SLOW.name}",
                "Half-speed employee needs fewer concurrent runs or extended slots.",
                "POL-Q12",
            ))
        if leave_emp and leave_emp.left_mid_day:
            add(event(
                ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.LESSON,
                f"Mid-day departure: {STORY_LEAVER.name}",
                "Left at lunch on Wednesday - afternoon work orphaned with no handover.",
                "POL-Q20",
            ))

    # --- Week-level: distributor ---
    plan = sim.current_week_plan
    if plan:
        if len(plan.conflicts) == 0:
            add(event(
                ActorRole.DISTRIBUTOR, "Aria", OutcomeType.WIN,
                "Zero schedule conflicts all week",
                f"Calendar-aware distribution held - {plan.conflicts_avoided} slots shifted/reassigned to prevent overlap.",
                "POL-Q3",
            ))
        else:
            add(event(
                ActorRole.DISTRIBUTOR, "Aria", OutcomeType.FAILURE,
                f"{len(plan.conflicts)} schedule conflicts detected",
                "Overlapping runs for same employee - audit and fix required.",
                "POL-Q3",
            ))
        if plan.conflicts_avoided > 0:
            add(event(
                ActorRole.DISTRIBUTOR, "Aria", OutcomeType.LESSON,
                f"Avoided {plan.conflicts_avoided} potential overlaps",
                "Distributor shifted times or moved work to free employees - prevents duplicate booking.",
                "POL-Q3",
            ))

    add(event(
        ActorRole.DISTRIBUTOR, "Aria", OutcomeType.LESSON,
        "Mon-Fri planning only",
        f"Week {week.start_date} - {week.end_date}: five working days simulated.",
        "POL-Q17",
    ))

    add(event(
        ActorRole.DEPARTMENT, cast[ActorRole.DEPARTMENT].name, OutcomeType.LESSON,
        "Work divided in three buckets",
        "Tasks (~50%) -> Workflows (~37%) -> Vision (~12%, optional) each day.",
        "POL-WORK-DIV",
    ))

    # --- Employees ---
    total_completed = sum(dr.tasks_completed for dr in week.day_reports)
    total_evidence = sum(dr.evidence_logged for dr in week.day_reports)
    if total_completed > 0:
        add(event(
            ActorRole.EMPLOYEE, "Staff collective", OutcomeType.WIN,
            f"Completed {total_completed} tasks with {total_evidence} evidence entries",
            "Finishing work and logging proof drives accountability scores up.",
            "POL-Q9",
        ))

    for dept in sim.departments:
        for emp in dept.employees:
            vision_done = sum(1 for v in emp.vision_board if v.completed)
            vision_total = len(emp.vision_board)
            if vision_total and vision_done == 0 and emp.tasks_completed > 0:
                add(event(
                    ActorRole.EMPLOYEE, emp.name, OutcomeType.LESSON,
                    "Vision board deferred - expected in busy week",
                    f"{emp.name} finished {emp.tasks_completed} tasks but 0/{vision_total} vision items - policy OK.",
                    "POL-Q18",
                ))

            if not emp.active and emp.tasks_orphaned > 0:
                add(event(
                    ActorRole.EMPLOYEE, emp.name, OutcomeType.FAILURE,
                    "Left with open work orphaned",
                    f"{emp.tasks_orphaned} task(s) orphaned - hurts accountability.",
                    "POL-Q9",
                ))

            if emp.active and emp.problems_raised >= 2:
                add(event(
                    ActorRole.EMPLOYEE, emp.name, OutcomeType.WIN,
                    "Blocked work reported properly",
                    f"{emp.name} raised {emp.problems_raised} problems - correct use of central board.",
                    "POL-Q16",
                ))

        # Solo position check
        from collections import Counter
        from models import PrimaryPosition

        for pos in PrimaryPosition:
            in_role = [e for e in dept.active_employees() if e.primary_position == pos]
            if len(in_role) == 1 and len(dept.tasks) > 10:
                solo = in_role[0]
                add(event(
                    ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.FAILURE,
                    f"Solo {pos.value} in {dept.name} - staffing risk",
                    f"{solo.name} is the only {pos.value}; high catalogue load is a workforce issue.",
                    "POL-Q6",
                ))
                add(event(
                    ActorRole.TEAM_LEAD, cast[ActorRole.TEAM_LEAD].name, OutcomeType.LESSON,
                    f"Escalate solo-role load in {dept.name}",
                    "Compare headcount by position vs scheduled minutes - FAQ Q12.",
                    "POL-Q12",
                ))

    orphaned_tasks = sum(
        1 for d in sim.departments for t in d.tasks if t.status == TaskStatus.ORPHANED
    )
    if orphaned_tasks > 0:
        add(event(
            ActorRole.DEPARTMENT, cast[ActorRole.DEPARTMENT].name, OutcomeType.FAILURE,
            f"{orphaned_tasks} orphaned tasks remain at week end",
            "Department backlog persists even if individuals cleared their lists.",
            "POL-Q10",
        ))

    solutions = [i for i in sim.central_board.issues if i.issue_type == IssueType.SOLUTION]
    if solutions:
        add(event(
            ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.WIN,
            f"{len(solutions)} solutions proposed on central board",
            "HR/team linked fixes to problems - tracked resolution path.",
            "POL-Q15",
        ))

    open_probs = len(sim.central_board.open_problems())
    if open_probs > 3:
        add(event(
            ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.FAILURE,
            f"{open_probs} problems still open at week end",
            "Follow FAQ Q11: assign owners, reassign/defer/hire - follow up Monday.",
            "POL-Q11",
        ))

    total_workflows = week.total_workflows
    if total_workflows > 100:
        add(event(
            ActorRole.EMPLOYEE, "Staff collective", OutcomeType.LESSON,
            "High workflow catalogue - not all due today",
            f"{total_workflows} workflows registered dept-wide; weekly plan assigns by day/time only.",
            "POL-Q1",
        ))

    add(event(
        ActorRole.HR, cast[ActorRole.HR].name, OutcomeType.LESSON,
        "HR cheat sheet for 'too much work' complaints",
        "Ask: task vs workflow vs vision? One day or whole week? Then central board.",
        "POL-HR-CHEAT",
    ))

    return report


def run_week_lesson_game(seed: int = 42, week_start: Optional[date] = None) -> WeekLessonReport:
    start = week_start or date(2026, 5, 25)
    sim = WorkDistributorSimulation(seed=seed)
    week = sim.simulate_week(start=start, scenario=True)
    return analyze_week(sim, week)


def _ascii(text: str) -> str:
    """Make console output safe on Windows cp1252 terminals."""
    return (
        text.replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\u2192", "->")
        .replace("\u2260", "!=")
    )


def _out(*args, **kwargs) -> None:
    print(*(_ascii(str(a)) for a in args), **kwargs)


def format_actor_card(profile: ActorProfile) -> str:
    lines = [
        "",
        f"  {'-' * 56}",
        f"  {profile.role.value.upper()}: {profile.name}",
        f"  {profile.title}",
        f"  Score: {profile.score}  (Wins x2 + Lessons - Failures x2)",
        f"  {'-' * 56}",
    ]
    if profile.wins:
        lines.append("  WINS:")
        for w in profile.wins:
            lines.append(f"    [+] {w.headline}")
            lines.append(f"        -> {w.policy.code} ({w.policy.faq_id}): {w.policy.title}")
    if profile.failures:
        lines.append("  FAILURES:")
        for f in profile.failures:
            lines.append(f"    [-] {f.headline}")
            lines.append(f"        -> {f.policy.code} ({f.policy.faq_id}): {f.policy.title}")
    if profile.lessons:
        lines.append("  LESSONS:")
        for le in profile.lessons:
            lines.append(f"    [~] {le.headline}")
            lines.append(f"        -> {le.policy.code} ({le.policy.faq_id}): {le.policy.title}")
    if not profile.wins and not profile.failures and not profile.lessons:
        lines.append("  (No events this week)")
    return "\n".join(lines)


def print_game(report: WeekLessonReport) -> None:
    week = report.week
    sim = report.sim

    _out("\n" + "=" * 60)
    _out("  WORK DISTRIBUTOR - WEEK LESSON GAME")
    _out("  Full Mon-Fri simulation | Actors | Wins | Failures | FAQ links")
    _out("=" * 60)
    _out(f"\n  Week: {week.start_date} -> {week.end_date}")
    _out(f"  Staff: {week.total_employees_start} -> {week.total_employees_end}")
    _out(f"  Tasks: {week.total_tasks} | Workflows: {week.total_workflows}")
    _out(f"  Vision completion: {week.vision_board_completion_rate:.1f}%")

    _out("\n" + "-" * 60)
    _out("  DAILY STORY (Mon-Fri)")
    _out("-" * 60)
    for story in report.day_stories:
        _out(f"  {story}")

    _out("\n" + "-" * 60)
    _out("  ACTOR SCORECARDS")
    _out("-" * 60)
    for role in ActorRole:
        _out(format_actor_card(report.cast[role]))

    _out("\n" + "-" * 60)
    _out("  HOW EVENTS CONNECT TO FAQ & POLICIES")
    _out("-" * 60)
    seen: set[str] = set()
    for headline, code, title in report.connections:
        key = f"{code}:{headline}"
        if key in seen:
            continue
        seen.add(key)
        pol = POLICIES[code]
        _out(f"\n  Event: {headline}")
        _out(f"    Policy: {code} | FAQ {pol.faq_id} - {title}")
        _out(f"    Lesson: {pol.lesson}")
        _out(f"    Doc: docs/FAQ-HR-AND-STAFF.md ({pol.doc_section})")

    _out("\n" + "-" * 60)
    _out("  TOP TAKEAWAYS FOR HR & STAFF")
    _out("-" * 60)
    _out("  1. 'Too much work' -> check WEEK view + task vs workflow vs vision (POL-HR-CHEAT)")
    _out("  2. Departures: orphan + replan - not unlimited handover to one person (POL-Q5)")
    _out("  3. Accountability = complete + evidence + raise blockers (POL-Q9, POL-Q16)")
    _out("  4. Vision board lag in busy weeks is normal (POL-Q18)")
    _out("  5. All complaints -> central board with evidence (POL-Q15, POL-ESC)")
    _out("\n" + "=" * 60)
    _out("  Game complete. Read: docs/FAQ-HR-AND-STAFF.md")
    _out("=" * 60 + "\n")


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 42
    result = run_week_lesson_game(seed=seed)
    print_game(result)
