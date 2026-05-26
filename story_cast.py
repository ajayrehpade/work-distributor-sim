"""Fixed named cast for the weekly lesson story (same characters every run)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import random

from models import Department, Employee, PrimaryPosition

POSITIONS = list(PrimaryPosition)


@dataclass(frozen=True)
class StoryCharacter:
    key: str
    name: str
    department: str
    slot: int
    pace: float
    pace_label: str
    story_line: str


STORY_FAST = StoryCharacter(
    key="fast",
    name="Avery Mar1",
    department="Marketing",
    slot=1,
    pace=2.0,
    pace_label="fast",
    story_line="Works at double speed - finishes tasks early with capacity to spare.",
)
STORY_SLOW = StoryCharacter(
    key="slow",
    name="Drew Pro4",
    department="Product",
    slot=4,
    pace=0.5,
    pace_label="slow",
    story_line="Works at half speed — misses scheduled workflow slots before the day ends.",
)
STORY_LEAVER = StoryCharacter(
    key="leaver",
    name="Quinn Mar4",
    department="Marketing",
    slot=4,
    pace=1.0,
    pace_label="normal",
    story_line="Leaves mid-day Wednesday — no handover; afternoon work is orphaned.",
)

STORY_CAST: tuple[StoryCharacter, ...] = (STORY_FAST, STORY_SLOW, STORY_LEAVER)
STORY_NAMES: frozenset[str] = frozenset(c.name for c in STORY_CAST)
MID_DAY_LEAVE_DAY_INDEX = 2


def _dept(departments: list[Department], name: str) -> Department:
    for dept in departments:
        if dept.name == name:
            return dept
    raise ValueError(f"Department not found: {name}")


def _ensure_slot(
    dept: Department,
    slot: int,
    name: str,
    start_date: date,
) -> Employee:
    while len(dept.employees) < slot:
        idx = len(dept.employees)
        dept.employees.append(
            Employee.create(
                name=f"Staff {dept.name[:3]}{idx + 1}",
                department=dept.name,
                primary_position=random.choice(POSITIONS),
                vision_items=random.randint(2, 5),
                start_date=start_date,
            )
        )
    emp = dept.employees[slot - 1]
    emp.name = name
    return emp


def install_story_cast(departments: list[Department], start_date: date) -> dict[str, Employee]:
    """Ensure Avery, Drew, and Quinn exist and return them by story key."""
    marketing = _dept(departments, STORY_FAST.department)
    product = _dept(departments, STORY_SLOW.department)

    cast: dict[str, Employee] = {
        STORY_FAST.key: _ensure_slot(marketing, STORY_FAST.slot, STORY_FAST.name, start_date),
        STORY_SLOW.key: _ensure_slot(product, STORY_SLOW.slot, STORY_SLOW.name, start_date),
        STORY_LEAVER.key: _ensure_slot(
            marketing, STORY_LEAVER.slot, STORY_LEAVER.name, start_date
        ),
    }
    return cast
