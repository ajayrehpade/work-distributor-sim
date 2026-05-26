"""Visual dashboard for the Work Distributor simulation (Streamlit + Plotly)."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard_data import (
    central_board_rows,
    daily_capacity_limits,
    day_report_rows,
    department_metrics,
    employee_metrics,
    employee_work_split_chart,
    kpi_summary,
    story_cast_rows,
    task_status_counts,
    week_story_event_rows,
    weekly_schedule_by_day,
    weekly_schedule_rows,
    schedule_conflict_rows,
    work_division_rules_table,
    workflow_template_rows,
    workflow_status_counts,
)
from story_cast import STORY_CAST, STORY_FAST, STORY_LEAVER, STORY_SLOW
from week_lesson_game import analyze_week
from simulation import WorkDistributorSimulation, working_days_in_range


st.set_page_config(
    page_title="Work Distributor Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

COLORS = {
    "bg": "#0f1419",
    "card": "#1a2332",
    "accent": "#3b82f6",
    "success": "#22c55e",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "muted": "#94a3b8",
    "text": "#e2e8f0",
}

STATUS_COLORS = {
    "new": "#64748b",
    "assigned": "#3b82f6",
    "in_progress": "#8b5cf6",
    "blocked": "#f59e0b",
    "completed": "#22c55e",
    "orphaned": "#ef4444",
    "pending": "#64748b",
    "active": "#3b82f6",
}


def inject_css() -> None:
    st.markdown(
        """
        <style>
        .stApp { background: linear-gradient(160deg, #0f1419 0%, #1a1f2e 50%, #0f1419 100%); }
        [data-testid="stSidebar"] { background: #121820; border-right: 1px solid #2d3748; }
        div[data-testid="metric-container"] {
            background: #1a2332; border: 1px solid #2d3748; border-radius: 12px;
            padding: 12px 16px; box-shadow: 0 4px 12px rgba(0,0,0,0.25);
        }
        [data-testid="stMetricValue"] { color: #e2e8f0; font-weight: 700; }
        [data-testid="stMetricLabel"] { color: #94a3b8; }
        h1, h2, h3 { color: #f1f5f9 !important; }
        .block-container { padding-top: 1.5rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session() -> None:
    if "sim" not in st.session_state:
        seed = 42
        sim = WorkDistributorSimulation(seed=seed)
        sim.setup()
        st.session_state.sim = sim
        st.session_state.seed = seed
        st.session_state.day_reports = []
        st.session_state.week_report = None
        st.session_state.week_lesson = None
        st.session_state.week_days = working_days_in_range(sim.start_date, 5)
        st.session_state.day_in_week = 0


def reset_simulation(seed: int | None) -> None:
    sim = WorkDistributorSimulation(seed=seed)
    sim.setup()
    st.session_state.sim = sim
    st.session_state.seed = seed
    st.session_state.day_reports = []
    st.session_state.week_report = None
    st.session_state.week_lesson = None
    st.session_state.week_days = working_days_in_range(sim.start_date, 5)
    st.session_state.day_in_week = 0


def kpi_card(label: str, value: str | int, delta: str | None = None) -> None:
    st.metric(label=label, value=value, delta=delta)


def chart_daily_progress(reports: list) -> go.Figure:
    if not reports:
        fig = go.Figure()
        fig.add_annotation(text="Advance days or run a week to see trends", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=320)
        return fig

    df = pd.DataFrame(day_report_rows(reports))
    fig = go.Figure()
    fig.add_trace(
        go.Bar(name="Tasks done", x=df["day"], y=df["tasks_completed"], marker_color=COLORS["success"])
    )
    fig.add_trace(
        go.Bar(
            name="Workflows done",
            x=df["day"],
            y=df["workflows_completed"],
            marker_color=COLORS["accent"],
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Orphaned (T+W)",
            x=df["day"],
            y=df["tasks_orphaned"] + df["workflows_orphaned"],
            mode="lines+markers",
            line=dict(color=COLORS["danger"], width=2),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        barmode="group",
        height=320,
        margin=dict(l=20, r=20, t=30, b=20),
        legend=dict(orientation="h", y=1.12),
        title="Mon–Fri daily output",
    )
    return fig


def chart_department_load(sim: WorkDistributorSimulation) -> go.Figure:
    df = pd.DataFrame(department_metrics(sim))
    if df.empty:
        return go.Figure()

    fig = go.Figure()
    fig.add_trace(go.Bar(name="Tasks", x=df["department"], y=df["tasks"], marker_color="#6366f1"))
    fig.add_trace(
        go.Bar(name="Workflows", x=df["department"], y=df["workflows"], marker_color="#0ea5e9")
    )
    fig.add_trace(
        go.Bar(name="Employees", x=df["department"], y=df["employees"], marker_color="#22c55e")
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        barmode="group",
        height=320,
        margin=dict(l=20, r=20, t=30, b=20),
        legend=dict(orientation="h", y=1.12),
        title="Load by department",
    )
    return fig


def chart_task_status(sim: WorkDistributorSimulation) -> go.Figure:
    counts = task_status_counts(sim)
    labels = list(counts.keys())
    values = list(counts.values())
    colors = [STATUS_COLORS.get(l, "#64748b") for l in labels]
    fig = go.Figure(data=[go.Pie(labels=labels, values=values, hole=0.45, marker=dict(colors=colors))])
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        height=300,
        margin=dict(l=20, r=20, t=30, b=20),
        title="Task status",
        showlegend=True,
    )
    return fig


def chart_workflow_status(sim: WorkDistributorSimulation) -> go.Figure:
    counts = workflow_status_counts(sim)
    labels = list(counts.keys())
    values = list(counts.values())
    colors = [STATUS_COLORS.get(l, "#64748b") for l in labels]
    fig = go.Figure(data=[go.Pie(labels=labels, values=values, hole=0.45, marker=dict(colors=colors))])
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        height=300,
        margin=dict(l=20, r=20, t=30, b=20),
        title="Workflow status",
        showlegend=True,
    )
    return fig


def chart_accountability(sim: WorkDistributorSimulation) -> go.Figure:
    df = pd.DataFrame(employee_metrics(sim))
    if df.empty:
        fig = go.Figure()
        fig.add_annotation(text="No employees in simulation", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=320)
        return fig

    df = df.sort_values("accountability", ascending=True)
    colors = [COLORS["success"] if a else COLORS["danger"] for a in df["active"]]
    fig = go.Figure(
        go.Bar(
            x=df["accountability"],
            y=df["name"] + " (" + df["department"].str[:3] + ")",
            orientation="h",
            marker_color=colors,
            text=df["position"],
            textposition="outside",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=max(280, len(df) * 28),
        margin=dict(l=20, r=80, t=30, b=20),
        title="Employee accountability (green=active, red=left)",
        xaxis=dict(range=[0, 100]),
    )
    return fig


def chart_weekly_schedule_timeline(sim: WorkDistributorSimulation) -> go.Figure:
    if not sim.current_week_plan:
        fig = go.Figure()
        fig.add_annotation(text="Run a week to generate the workflow schedule", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=400)
        return fig

    from weekly_schedule import plan_timeline_rows

    rows = plan_timeline_rows(sim.current_week_plan)
    if not rows:
        fig = go.Figure()
        fig.add_annotation(text="No scheduled runs this week", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=400)
        return fig

    df = pd.DataFrame(rows)
    fig = px.timeline(
        df,
        x_start="start",
        x_end="end",
        y="employee",
        color="department",
        hover_data=["workflow", "day", "duration_min", "status"],
        title=f"Weekly workflow schedule ({sim.current_week_plan.week_start} – {sim.current_week_plan.week_end})",
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=max(400, len(df["employee"].unique()) * 24),
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h", y=1.08),
    )
    return fig


def chart_weekly_schedule_load(sim: WorkDistributorSimulation) -> go.Figure:
    rows = weekly_schedule_by_day(sim)
    if not rows:
        fig = go.Figure()
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=280)
        return fig
    df = pd.DataFrame(rows)
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Runs scheduled", x=df["day"], y=df["scheduled"], marker_color=COLORS["accent"]))
    fig.add_trace(go.Bar(name="Completed", x=df["day"], y=df["completed"], marker_color=COLORS["success"]))
    fig.add_trace(
        go.Scatter(
            name="Total minutes",
            x=df["day"],
            y=df["minutes"],
            mode="lines+markers",
            yaxis="y2",
            line=dict(color=COLORS["warning"]),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=300,
        barmode="group",
        yaxis2=dict(title="Minutes", overlaying="y", side="right"),
        title="Scheduled workflow load by day",
    )
    return fig


def chart_employee_work_split(sim: WorkDistributorSimulation) -> go.Figure:
    rows = employee_work_split_chart(sim)
    if not rows:
        fig = go.Figure()
        fig.add_annotation(text="Run simulation to see work split", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=320)
        return fig

    df = pd.DataFrame(rows)
    colors = {
        "Tasks": COLORS["accent"],
        "Workflows": COLORS["success"],
        "Vision": "#a855f7",
        "Unused": "#475569",
    }
    fig = px.bar(
        df,
        x="employee",
        y="units",
        color="bucket",
        color_discrete_map=colors,
        title="Employee daily capacity split (tasks → workflows → vision)",
    )
    limits = daily_capacity_limits()
    fig.add_hline(
        y=limits["daily_total"],
        line_dash="dash",
        line_color=COLORS["muted"],
        annotation_text="1 day max (8 units)",
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=360,
        margin=dict(l=20, r=20, t=40, b=80),
        legend=dict(orientation="h", y=1.12),
        barmode="stack",
    )
    return fig


def chart_vision_board(sim: WorkDistributorSimulation) -> go.Figure:
    df = pd.DataFrame(employee_metrics(sim))
    if df.empty or df["vision_total"].sum() == 0:
        fig = go.Figure()
        fig.add_annotation(text="No vision board items", showarrow=False)
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", height=280)
        return fig

    fig = go.Figure(
        go.Bar(
            x=df["name"],
            y=df["vision_progress"],
            marker_color="#a855f7",
            text=df.apply(lambda r: f"{r['vision_done']}/{r['vision_total']}", axis=1),
            textposition="outside",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=280,
        margin=dict(l=20, r=20, t=30, b=60),
        title="Vision board progress (% — rarely completes)",
        yaxis=dict(range=[0, 100]),
    )
    return fig


def chart_issues_timeline(reports: list) -> go.Figure:
    if not reports:
        return go.Figure()
    df = pd.DataFrame(day_report_rows(reports))
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["day"],
            y=df["problems"],
            name="Problems",
            mode="lines+markers",
            line=dict(color=COLORS["danger"]),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["day"],
            y=df["solutions"],
            name="Solutions",
            mode="lines+markers",
            line=dict(color=COLORS["success"]),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=260,
        margin=dict(l=20, r=20, t=30, b=20),
        title="Central board activity",
    )
    return fig


def render_sidebar() -> None:
    st.sidebar.title("Controls")
    seed_input = st.sidebar.number_input("Random seed", min_value=0, max_value=99999, value=st.session_state.seed or 42)
    if st.sidebar.button("New simulation", use_container_width=True):
        reset_simulation(int(seed_input))
        st.rerun()

    st.sidebar.divider()
    st.sidebar.subheader("Simulation (Mon–Fri)")

    day_idx = st.session_state.day_in_week
    if day_idx < 5:
        next_day = st.session_state.week_days[day_idx]
        st.sidebar.caption(f"Next: **{next_day.strftime('%A %d %b')}** (day {day_idx + 1}/5)")
    else:
        st.sidebar.caption("Week complete")

    col_a, col_b = st.sidebar.columns(2)
    with col_a:
        if st.button("▶ Day", use_container_width=True, disabled=day_idx >= 5):
            sim = st.session_state.sim
            report = sim.simulate_day(st.session_state.week_days[day_idx])
            st.session_state.day_reports.append(report)
            st.session_state.day_in_week += 1
            st.rerun()
    with col_b:
        if st.button("Week", use_container_width=True):
            reset_simulation(st.session_state.seed)
            sim = st.session_state.sim
            week = sim.simulate_week(start=date(2026, 5, 25), scenario=True)
            st.session_state.day_reports = list(week.day_reports)
            st.session_state.week_report = week
            st.session_state.week_lesson = analyze_week(sim, week)
            st.session_state.day_in_week = 5
            st.rerun()

    st.sidebar.divider()
    st.sidebar.markdown(
        "**Rules:** 7 depts · story cast (Avery/Drew/Quinn) · "
        "position workflows · no handover · evidence board"
    )


def render_week_story_tab(sim: WorkDistributorSimulation, lesson) -> None:
    st.subheader("Week story")
    st.caption(
        "Fixed cast every run: **Avery Mar1** (fast), **Drew Pro4** (slow), "
        "**Quinn Mar4** (mid-day leaver Wed). Linked to FAQ policies."
    )

    c1, c2, c3 = st.columns(3)
    for col, char in zip((c1, c2, c3), STORY_CAST):
        with col:
            badge = {"fast": "success", "slow": "warning", "normal": "info"}.get(
                char.pace_label, "info"
            )
            st.markdown(f"**{char.name}**")
            st.caption(f"{char.department} · {char.pace_label} ({char.pace}x)")
            if badge == "success":
                st.success(char.story_line)
            elif badge == "warning":
                st.warning(char.story_line)
            else:
                st.info(char.story_line)

    if lesson is None:
        st.info("Click **Week** in the sidebar to run the full story week (Mon-Fri).")
        st.dataframe(
            pd.DataFrame(story_cast_rows()),
            use_container_width=True,
            hide_index=True,
        )
        return

    week = lesson.week
    st.markdown(
        f"**Week {week.start_date} to {week.end_date}** · "
        f"Staff {week.total_employees_start} to {week.total_employees_end} · "
        f"Vision {week.vision_board_completion_rate:.1f}%"
    )

    st.markdown("#### Daily narrative")
    for line in lesson.day_stories:
        if "MID-DAY LEAVE" in line or "Quinn Mar4" in line:
            st.warning(line)
        elif STORY_FAST.name in line or "double-speed" in line:
            st.success(line)
        elif STORY_SLOW.name in line or "slow pace" in line:
            st.error(line)
        else:
            st.write(line)

    st.markdown("#### Actor scorecards")
    for role, profile in lesson.cast.items():
        with st.expander(
            f"{profile.role.value}: {profile.name} — score {profile.score}",
            expanded=role.value == "Employee",
        ):
            if profile.wins:
                st.markdown("**Wins**")
                for w in profile.wins:
                    st.markdown(f"- {w.headline} (`{w.policy_code}`)")
            if profile.failures:
                st.markdown("**Failures**")
                for f in profile.failures:
                    st.markdown(f"- {f.headline} (`{f.policy_code}`)")
            if profile.lessons:
                st.markdown("**Lessons**")
                for le in profile.lessons:
                    st.markdown(f"- {le.headline} (`{le.policy_code}`)")

    st.markdown("#### FAQ & policy links")
    events_df = pd.DataFrame(week_story_event_rows(lesson))
    if not events_df.empty:
        st.dataframe(events_df, use_container_width=True, hide_index=True, height=360)

    st.markdown("#### Story character stats (this run)")
    if sim.scenario:
        stats = []
        for label, emp_id, char in (
            ("Fast", sim.scenario.fast_employee_id, STORY_FAST),
            ("Slow", sim.scenario.slow_employee_id, STORY_SLOW),
            ("Mid-day leaver", sim.scenario.mid_day_leaver_id, STORY_LEAVER),
        ):
            _, emp = sim._find_employee(emp_id or "")
            if emp:
                stats.append(
                    {
                        "character": char.name,
                        "role": label,
                        "tasks_done": emp.tasks_completed,
                        "workflows_done": emp.workflows_completed,
                        "workflows_missed": emp.workflows_missed,
                        "idle_units_last_day": round(emp.idle_units_today, 1),
                        "left_mid_day": emp.left_mid_day,
                        "still_active": emp.active,
                    }
                )
        if stats:
            st.dataframe(pd.DataFrame(stats), use_container_width=True, hide_index=True)

    st.caption("Full FAQ: docs/FAQ-HR-AND-STAFF.md · CLI: python week_lesson_game.py 42")


def render_overview(
    sim: WorkDistributorSimulation,
    week,
    kpis: dict,
    reports: list,
) -> None:
    # KPI row
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        kpi_card("Departments", kpis["departments"])
    with c2:
        kpi_card("Active staff", kpis["employees_active"], f"{kpis['employees_start']}→{kpis['employees_end']}" if week else None)
    with c3:
        kpi_card("Tasks", kpis["tasks_total"], f"{kpis['tasks_completed']} done")
    with c4:
        kpi_card("Workflows", kpis["workflows_total"], f"{kpis['workflows_orphaned']} orphaned")
    with c5:
        kpi_card("Evidence", kpis["evidence"])
    with c6:
        kpi_card("Open problems", kpis["open_problems"], f"{kpis['solutions']} solutions")

    if kpis.get("schedule_conflicts", 0) > 0:
        st.error(
            f"**{kpis.get('schedule_conflicts', 0)}** unresolved schedule conflicts — "
            "no free employee/slot (audit only; should be rare)"
        )
    elif kpis.get("conflicts_avoided", 0) > 0:
        st.success(
            f"Distributor avoided **{kpis.get('conflicts_avoided', 0)}** overlaps "
            "by shifting time or assigning to another free employee"
        )
    if kpis.get("plan_regenerations", 0) > 0:
        st.info(f"**{kpis.get('plan_regenerations', 0)}** mid-week plan regenerations after departures")

    st.divider()

    # Charts row 1
    left, right = st.columns([3, 2])
    with left:
        st.plotly_chart(chart_daily_progress(reports), use_container_width=True)
    with right:
        st.plotly_chart(chart_issues_timeline(reports), use_container_width=True)

    # Charts row 2
    c1, c2, c3 = st.columns(3)
    with c1:
        st.plotly_chart(chart_department_load(sim), use_container_width=True)
    with c2:
        st.plotly_chart(chart_task_status(sim), use_container_width=True)
    with c3:
        st.plotly_chart(chart_workflow_status(sim), use_container_width=True)

    st.divider()

    st.subheader("Weekly workflow schedule")
    if sim.current_week_plan:
        st.caption(
            f"Week **{sim.current_week_plan.week_start}** → **{sim.current_week_plan.week_end}** · "
            f"**{len(sim.current_week_plan.runs)}** runs · each workflow has its own days, start time & duration"
        )
    else:
        st.caption("Click **Week** in the sidebar to generate this week's schedule.")

    t1, t2 = st.columns([2, 1])
    with t1:
        st.plotly_chart(chart_weekly_schedule_timeline(sim), use_container_width=True)
    with t2:
        st.plotly_chart(chart_weekly_schedule_load(sim), use_container_width=True)

    tab_sched, tab_conflicts, tab_tpl = st.tabs(
        ["This week's runs", "Schedule conflicts", "Workflow templates"]
    )
    with tab_sched:
        sched = weekly_schedule_rows(sim)
        if sched:
            st.dataframe(pd.DataFrame(sched), use_container_width=True, hide_index=True, height=320)
        else:
            st.write("No schedule yet — run the week simulation.")
    with tab_conflicts:
        conflicts = schedule_conflict_rows(sim)
        if conflicts:
            st.error(f"{len(conflicts)} overlapping workflow runs detected for the same employee")
            st.dataframe(pd.DataFrame(conflicts), use_container_width=True, hide_index=True)
            st.caption(
                "Conflicts are flagged when two runs overlap in time. "
                "The later run is marked `conflict` and skipped until replanned."
            )
        else:
            st.success("No schedule conflicts — distributor assigned each run to a free calendar slot.")
        if sim.current_week_plan and sim.current_week_plan.conflicts_avoided > 0:
            st.info(
                f"**{sim.current_week_plan.conflicts_avoided}** runs were time-shifted or reassigned "
                "to prevent duplicate work on the same employee."
            )
        if sim.current_week_plan and sim.current_week_plan.regeneration_count > 0:
            st.info(
                f"Plan regenerated **{sim.current_week_plan.regeneration_count}** time(s) "
                "after employee departures (orphaned runs reassigned by primary position)."
            )
    with tab_tpl:
        tpl = workflow_template_rows(sim)
        if tpl:
            st.dataframe(
                pd.DataFrame(tpl).head(100),
                use_container_width=True,
                hide_index=True,
            )
            st.caption("Showing first 100 workflow templates (frequency, days, time, duration).")

    st.divider()

    st.subheader("How work is divided within each employee")
    limits = daily_capacity_limits()
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Daily capacity", f"{limits['daily_total']} units")
    r2.metric("Tasks slot", f"{limits['tasks_max']} units (50%)")
    r3.metric("Workflows slot", f"{limits['workflows_max']} units (~37%)")
    r4.metric("Vision slot", f"{limits['vision_max']} unit (~12%)")

    st.plotly_chart(chart_employee_work_split(sim), use_container_width=True)
    with st.expander("Division rules — tasks vs workflows vs vision board"):
        st.dataframe(
            pd.DataFrame(work_division_rules_table()),
            use_container_width=True,
            hide_index=True,
        )
        st.markdown(
            """
**Summary**
- **Tasks** — department queue, matched by `primary_position`, highest priority, drives accountability & evidence.
- **Workflows** — department recurring processes, also position-matched, second priority.
- **Vision board** — lives *on the employee*, not reassigned when they leave; only uses leftover capacity and rarely completes.
            """
        )

    st.divider()

    # Accountability & vision
    a1, a2 = st.columns(2)
    with a1:
        st.plotly_chart(chart_accountability(sim), use_container_width=True)
    with a2:
        st.plotly_chart(chart_vision_board(sim), use_container_width=True)
        st.info(
            f"Vision board completion: **{kpis['vision_rate']}%** "
            f"({kpis['vision_complete']}/{kpis['vision_items']} items) — "
            "employees focus on daily work, not long-term goals."
        )

    st.divider()
    st.subheader("Central board — evidence, problems & solutions")

    evidence_rows, issue_rows = central_board_rows(sim)
    tab_ev, tab_pr, tab_dept, tab_emp = st.tabs(
        ["Evidence", "Problems & solutions", "Departments", "Employees"]
    )

    with tab_ev:
        if evidence_rows:
            st.dataframe(pd.DataFrame(evidence_rows), use_container_width=True, hide_index=True)
        else:
            st.write("No evidence logged yet. Advance the simulation.")

    with tab_pr:
        if issue_rows:
            df_issues = pd.DataFrame(issue_rows)
            open_count = len(df_issues[df_issues["status"] == "open"])
            st.caption(f"{open_count} open · {len(df_issues) - open_count} resolved")
            st.dataframe(df_issues, use_container_width=True, hide_index=True)
        else:
            st.write("No problems or solutions yet.")

    with tab_dept:
        st.dataframe(pd.DataFrame(department_metrics(sim)), use_container_width=True, hide_index=True)

    with tab_emp:
        df_emp = pd.DataFrame(employee_metrics(sim))
        if not df_emp.empty:
            df_emp["active"] = df_emp["active"].map({True: "Yes", False: "Left"})
        st.dataframe(df_emp, use_container_width=True, hide_index=True)


def main() -> None:
    inject_css()
    init_session()
    render_sidebar()

    sim: WorkDistributorSimulation = st.session_state.sim
    week = st.session_state.week_report
    lesson = st.session_state.get("week_lesson")
    kpis = kpi_summary(sim, week)
    reports = st.session_state.day_reports

    st.title("Work Distributor Dashboard")
    st.caption("7 departments · position-based workflows · Mon-Fri · central evidence & issues board")

    tab_overview, tab_story = st.tabs(["Overview", "Week story"])

    with tab_overview:
        render_overview(sim, week, kpis, reports)

    with tab_story:
        render_week_story_tab(sim, lesson)


if __name__ == "__main__":
    main()
