"""Interactive CLI game for the Work Distributor simulation."""

from __future__ import annotations

import sys
from datetime import date

from models import IssueType
from simulation import WorkDistributorSimulation, working_days_in_range, WEEKDAY_NAMES


def print_header(text: str) -> None:
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)


def print_department_overview(sim: WorkDistributorSimulation) -> None:
    print_header("DEPARTMENT OVERVIEW")
    for dept in sim.departments:
        active = len(dept.active_employees())
        new_tasks = sum(1 for t in dept.tasks if t.status.value == "new")
        orphaned = sum(1 for t in dept.tasks if t.status.value == "orphaned")
        print(
            f"  [{dept.department_id}] {dept.name}: "
            f"{active} employees | {len(dept.tasks)} tasks ({new_tasks} new, {orphaned} orphaned) | "
            f"{len(dept.workflows)} workflows"
        )


def print_central_board(sim: WorkDistributorSimulation) -> None:
    board = sim.central_board
    print_header("CENTRAL BOARD — Evidence & Issues")
    print(f"\n  Evidence logged: {len(board.evidence)}")
    for ev in board.evidence[-5:]:
        print(f"    [{ev.evidence_id}] {ev.title} — by {ev.created_by}")

    problems = [i for i in board.issues if i.issue_type == IssueType.PROBLEM]
    solutions = [i for i in board.issues if i.issue_type == IssueType.SOLUTION]
    print(f"\n  Problems raised: {len(problems)} | Solutions proposed: {len(solutions)}")
    for prob in problems[-5:]:
        linked = board.solutions_for(prob.entry_id)
        status = "RESOLVED" if linked else "OPEN"
        print(f"    [{prob.entry_id}] [{status}] {prob.title} ({prob.department})")
        for sol in linked:
            print(f"      -> Solution: {sol.title} by {sol.raised_by}")


def print_accountability(sim: WorkDistributorSimulation) -> None:
    print_header("EMPLOYEE ACCOUNTABILITY & VISION BOARDS")
    for dept in sim.departments:
        print(f"\n  --- {dept.name} ---")
        for emp in dept.employees:
            status = "ACTIVE" if emp.active else "LEFT"
            vision_done = sum(1 for v in emp.vision_board if v.completed)
            vision_total = len(emp.vision_board)
            print(
                f"    {emp.name} [{status}] {emp.primary_position.value} | "
                f"Accountability: {emp.accountability_score:.1f} | "
                f"Tasks done: {emp.tasks_completed} | Orphaned: {emp.tasks_orphaned} | "
                f"Vision: {vision_done}/{vision_total} complete"
            )


def print_day_report(report) -> None:
    print(
        f"\n  {report.weekday_name} ({report.calendar_date}) — "
        f"Tasks +{report.tasks_completed} | Workflows +{report.workflows_completed} | "
        f"Orphaned T:{report.tasks_orphaned} W:{report.workflows_orphaned} | "
        f"Problems +{report.problems_raised} | Solutions +{report.solutions_proposed}"
    )
    if report.employees_left:
        print(f"    Departures: {', '.join(report.employees_left)}")


def print_week_report(week) -> None:
    print_header("WEEK SUMMARY")
    print(f"  Period: {week.start_date} to {week.end_date} (Mon–Fri)")
    print(f"  Departments: 7 | Tasks: {week.total_tasks} | Workflows: {week.total_workflows}")
    print(
        f"  Employees: {week.total_employees_start} -> {week.total_employees_end} "
        f"(no handover on departure)"
    )
    print(f"  Open problems: {week.open_problems}")
    print(f"  Vision board completion: {week.vision_board_completion_rate:.1f}% (typically low)")
    total_completed = sum(d.tasks_completed for d in week.day_reports)
    total_wf = sum(d.workflows_completed for d in week.day_reports)
    print(f"  Week output: {total_completed} tasks, {total_wf} workflows completed")


def player_raise_problem(sim: WorkDistributorSimulation) -> None:
    print("\n  Raise a problem on the central board:")
    title = input("  Title: ").strip() or "Unnamed problem"
    desc = input("  Description: ").strip() or "No description"
    dept_name = input("  Department: ").strip() or "General"
    sim.central_board.raise_problem(
        title=title,
        description=desc,
        raised_by="Player",
        department=dept_name,
    )
    print("  Problem logged.")


def player_propose_solution(sim: WorkDistributorSimulation) -> None:
    open_probs = sim.central_board.open_problems()
    if not open_probs:
        print("  No open problems to solve.")
        return
    print("\n  Open problems:")
    for i, p in enumerate(open_probs, 1):
        print(f"    {i}. [{p.entry_id}] {p.title}")
    choice = input("  Select problem # (or Enter to cancel): ").strip()
    if not choice.isdigit():
        return
    idx = int(choice) - 1
    if idx < 0 or idx >= len(open_probs):
        return
    prob = open_probs[idx]
    title = input("  Solution title: ").strip() or f"Fix for {prob.title}"
    desc = input("  Solution description: ").strip() or "Proposed fix"
    sim.central_board.propose_solution(
        title=title,
        description=desc,
        raised_by="Player",
        department=prob.department,
        problem_id=prob.entry_id,
    )
    print("  Solution proposed.")


def show_menu() -> None:
    print("\n  --- MENU ---")
    print("  1. Advance one working day")
    print("  2. Run full week (Mon–Fri)")
    print("  3. Department overview")
    print("  4. Central board (evidence / problems / solutions)")
    print("  5. Employee accountability & vision boards")
    print("  6. Raise a problem")
    print("  7. Propose a solution")
    print("  8. New simulation (re-seed)")
    print("  0. Quit")


def run_game(seed: int | None = None) -> None:
    sim = WorkDistributorSimulation(seed=seed)
    sim.setup()

    print_header("WORK DISTRIBUTOR SIMULATION")
    print("  7 departments | 0–4 employees each | position-based workflows")
    print("  Employees may leave anytime (no handover) | Mon–Fri working days")
    s = sim.summary()
    print(
        f"\n  Loaded: {s['employees']} employees, {s['tasks']} tasks, "
        f"{s['workflows']} workflows across {s['departments']} departments"
    )

    day_in_week = 0
    week_days = working_days_in_range(sim.start_date, 5)

    while True:
        show_menu()
        choice = input("\n  Choice: ").strip()

        if choice == "0":
            print("\n  Goodbye.\n")
            break
        elif choice == "1":
            if day_in_week >= 5:
                print("\n  Week complete. Choose 'Run full week' to start fresh or 'New simulation'.")
                continue
            report = sim.simulate_day(week_days[day_in_week])
            print_day_report(report)
            day_in_week += 1
            if day_in_week >= 5:
                print("\n  *** Week finished (Mon–Fri) ***")
        elif choice == "2":
            sim = WorkDistributorSimulation(seed=seed)
            sim.setup()
            week = sim.simulate_week()
            for dr in week.day_reports:
                print_day_report(dr)
            print_week_report(week)
            day_in_week = 5
        elif choice == "3":
            print_department_overview(sim)
        elif choice == "4":
            print_central_board(sim)
        elif choice == "5":
            print_accountability(sim)
        elif choice == "6":
            player_raise_problem(sim)
        elif choice == "7":
            player_propose_solution(sim)
        elif choice == "8":
            seed_input = input("  Seed (Enter for random): ").strip()
            seed = int(seed_input) if seed_input.isdigit() else None
            sim = WorkDistributorSimulation(seed=seed)
            sim.setup()
            day_in_week = 0
            week_days = working_days_in_range(sim.start_date, 5)
            s = sim.summary()
            print(f"\n  New simulation: {s['employees']} employees, {s['tasks']} tasks")
        else:
            print("  Invalid choice.")


def run_auto_demo(seed: int = 42) -> None:
    """Non-interactive demo for quick verification."""
    sim = WorkDistributorSimulation(seed=seed)
    week = sim.simulate_week(start=date(2026, 5, 25))
    print_header("AUTO DEMO — Mon 25 May 2026 to Fri 29 May 2026")
    for dr in week.day_reports:
        print_day_report(dr)
    print_week_report(week)
    print_central_board(sim)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--demo":
        run_auto_demo()
    else:
        run_game()
