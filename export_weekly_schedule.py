"""Export the current week's workflow schedule to CSV."""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path

from simulation import WorkDistributorSimulation, working_days_in_range
from weekly_schedule import build_weekly_workflow_plan, plan_summary_rows


def export_weekly_schedule(
    output_path: Path,
    seed: int = 42,
    week_start: date | None = None,
) -> int:
    sim = WorkDistributorSimulation(seed=seed)
    sim.setup()
    start = week_start or date(2026, 5, 25)
    days = working_days_in_range(start, 5)
    plan = build_weekly_workflow_plan(sim.departments, days[0], days)
    rows = plan_summary_rows(plan)

    with output_path.open("w", newline="", encoding="utf-8") as f:
        if not rows:
            return 0
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export weekly workflow schedule CSV")
    parser.add_argument("-o", "--output", default="weekly_workflow_schedule.csv")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--week-start", default="2026-05-25")
    args = parser.parse_args()

    y, m, d = (int(x) for x in args.week_start.split("-"))
    count = export_weekly_schedule(Path(args.output), args.seed, date(y, m, d))
    print(f"Exported {count} scheduled runs to {args.output}")


if __name__ == "__main__":
    main()
