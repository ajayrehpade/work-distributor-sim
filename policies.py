"""FAQ & policy references linked to simulation lessons."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyRef:
    code: str
    faq_id: str
    title: str
    lesson: str
    doc_section: str


POLICIES: dict[str, PolicyRef] = {
    "POL-Q1": PolicyRef(
        "POL-Q1", "Q1",
        "Workflow catalogue vs daily load",
        "Many workflows in the system are definitions - not today's to-do list.",
        "FAQ - Workload Q1",
    ),
    "POL-Q2": PolicyRef(
        "POL-Q2", "Q2",
        "Daily capacity limits",
        "One day has ~8 capacity units; overload may be a week-view issue.",
        "FAQ - Workload Q2",
    ),
    "POL-Q3": PolicyRef(
        "POL-Q3", "Q3",
        "No double-booking",
        "Two jobs at the same time should not happen - calendar check first.",
        "FAQ - Workload Q3",
    ),
    "POL-Q4": PolicyRef(
        "POL-Q4", "Q4",
        "Vision board is lowest priority",
        "Personal goals come after tasks and workflows.",
        "FAQ - Workload Q4",
    ),
    "POL-Q5": PolicyRef(
        "POL-Q5", "Q5",
        "No handover on departure",
        "When someone leaves, work is orphaned then replanned by role.",
        "FAQ - Workload Q5",
    ),
    "POL-Q6": PolicyRef(
        "POL-Q6", "Q6",
        "Solo primary position",
        "Only one person in a role absorbs more scheduled work.",
        "FAQ - Workload Q6",
    ),
    "POL-Q7": PolicyRef(
        "POL-Q7", "Q7",
        "Tasks vs workflows",
        "Tasks are ad-hoc; workflows are recurring and scheduled.",
        "FAQ - Workload Q7",
    ),
    "POL-Q8": PolicyRef(
        "POL-Q8", "Q8",
        "Role-based assignment",
        "Work is assigned by primary position - opt-in is not required.",
        "FAQ - Workload Q8",
    ),
    "POL-Q9": PolicyRef(
        "POL-Q9", "Q9",
        "Accountability score",
        "Complete work, log evidence, raise blockers - don't go silent.",
        "FAQ - Workload Q9",
    ),
    "POL-Q10": PolicyRef(
        "POL-Q10", "Q10",
        "Department backlog",
        "Your list clear != department queue empty.",
        "FAQ - Workload Q10",
    ),
    "POL-Q11": PolicyRef(
        "POL-Q11", "Q11",
        "HR complaint handling",
        "Acknowledge, separate task/workflow/vision, pull data, central board.",
        "FAQ - For HR Q11",
    ),
    "POL-Q12": PolicyRef(
        "POL-Q12", "Q12",
        "Staffing vs overload",
        "Skipped runs and solo roles signal workforce planning need.",
        "FAQ - For HR Q12",
    ),
    "POL-Q13": PolicyRef(
        "POL-Q13", "Q13",
        "System vs performance",
        "Use data - overlaps are system; silent stale tasks are behaviour.",
        "FAQ - For HR Q13",
    ),
    "POL-Q14": PolicyRef(
        "POL-Q14", "Q14",
        "HR can change rules",
        "Frequency, intake caps, headcount - not 'ignore the system'.",
        "FAQ - For HR Q14",
    ),
    "POL-Q15": PolicyRef(
        "POL-Q15", "Q15",
        "Central board purpose",
        "One place for evidence, problems, and solutions.",
        "FAQ - Central board Q15",
    ),
    "POL-Q16": PolicyRef(
        "POL-Q16", "Q16",
        "Good problem report",
        "Name, dates, IDs, evidence, and what you need.",
        "FAQ - Central board Q16",
    ),
    "POL-Q17": PolicyRef(
        "POL-Q17", "Q17",
        "Mon-Fri only",
        "Planning runs Monday through Friday.",
        "FAQ - Working week Q17",
    ),
    "POL-Q18": PolicyRef(
        "POL-Q18", "Q18",
        "Vision board expectations",
        "Not everything on the vision board must finish each week.",
        "FAQ - Working week Q18",
    ),
    "POL-ESC": PolicyRef(
        "POL-ESC", "Escalation",
        "Escalation path",
        "Staff -> central board -> lead -> HR -> solution -> Monday follow-up.",
        "FAQ - Escalation path",
    ),
    "POL-WORK-DIV": PolicyRef(
        "POL-WORK-DIV", "Work division",
        "Three buckets per day",
        "Tasks 50% -> Workflows 37% -> Vision 12% (optional).",
        "work_division.py / FAQ quick picture",
    ),
    "POL-HR-CHEAT": PolicyRef(
        "POL-HR-CHEAT", "HR cheat sheet",
        "Too much work - 8 steps",
        "Type, day, schedule, conflicts, position, departures, board, decision.",
        "FAQ - HR first response",
    ),
    "POL-Q19": PolicyRef(
        "POL-Q19", "Q19",
        "Different work pace",
        "Fast workers finish early; slow workers miss slots - check pace not just volume.",
        "FAQ - Work pace",
    ),
    "POL-Q20": PolicyRef(
        "POL-Q20", "Q20",
        "Mid-day departure",
        "Leaving at lunch orphans afternoon work - same as no-handover rule.",
        "FAQ - Mid-day departure",
    ),
}


def get_policy(code: str) -> PolicyRef:
    return POLICIES[code]
