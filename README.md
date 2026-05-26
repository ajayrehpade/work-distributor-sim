# Work Distributor Simulation

Python simulation game modelling a 7-department work distributor with position-based workflows, accountability tracking, and a central evidence/issue board.

## Rules modelled

- **7 departments** with **0–4 employees** each
- **0–50 new tasks** and **50–200 workflows** per department
- Each workflow has its own **schedule** (days, start time) and **duration**; a **weekly plan** is built every Mon–Fri
- Workflows depend on **primary position**
- **Central board** for evidence, problems, and solutions
- Employees may **leave anytime** with **no handover** (work becomes orphaned)
- **Accountability scores** reflect task completion and evidence logging
- **Vision boards** are rarely completed (focus stays on daily work)
- Simulation runs **Monday–Friday** only

## Run

```bash
cd work-distributor-sim
pip install -r requirements.txt
streamlit run dashboard.py       # visual dashboard (recommended)
python game.py                   # interactive CLI game
python game.py --demo            # auto-run one week
python week_lesson_game.py       # weekly lesson game (actors, wins, FAQ links)
python test_week_lesson_game.py  # test lesson game
python test_simulation.py        # run tests
python export_weekly_schedule.py   # export this week's schedule CSV
```

## Weekly workflow schedule

Each workflow is created with:

| Field | Example |
|-------|---------|
| `frequency` | daily, weekly_once, weekly_twice, biweekly, monthly |
| `schedule_weekdays` | Mon/Wed/Fri (0–4) |
| `scheduled_start_time` | 09:30 |
| `duration_minutes` | 15–120 |

At the **start of each week**, `build_weekly_workflow_plan()` creates every run for Mon–Fri:
- which day it runs
- start → end time
- assigned employee (by primary position)
- status (scheduled / completed / missed / orphaned / **conflict**)

**Conflict detection:** runs last as an **audit**. The distributor assigns per time slot and checks the employee calendar first — it should not give two workflows to the same person at the same time. If no free slot exists, the run is `skipped`.

**Mid-week regeneration:** when an employee leaves, orphaned runs from that day forward are reassigned by primary position and conflicts are re-checked.

View in dashboard (**Weekly workflow schedule** section) or export:

```bash
python export_weekly_schedule.py -o week_25_may.csv --seed 42
```

## Visual dashboard

Launch with `streamlit run dashboard.py` — opens in your browser at `http://localhost:8501`.

**Panels:**
- KPI cards — staff, tasks, workflows, evidence, open problems
- Mon–Fri daily output chart (tasks, workflows, orphaned work)
- **Weekly workflow schedule** timeline + run table (generated each week)
- Department load, task/workflow status donuts
- Employee accountability bars and vision board progress
- Central board tables (evidence, problems, solutions)

**Sidebar controls:** new simulation (seed), advance one day, run full week.

## Interactive menu

1. Advance one working day  
2. Run full week (Mon–Fri)  
3. Department overview  
4. Central board  
5. Accountability & vision boards  
6. Raise a problem  
7. Propose a solution  
8. New simulation  

## FAQ for HR & staff

See **[docs/FAQ-HR-AND-STAFF.md](docs/FAQ-HR-AND-STAFF.md)** — answers for workload complaints, tasks vs workflows, departures, schedule conflicts, and how to use the central board.
