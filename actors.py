"""Actors, wins, failures, and lessons for the weekly game."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from policies import PolicyRef, get_policy


class ActorRole(str, Enum):
    EMPLOYEE = "Employee"
    TEAM_LEAD = "Team Lead"
    HR = "HR"
    DISTRIBUTOR = "Work Distributor"
    DEPARTMENT = "Department"


class OutcomeType(str, Enum):
    WIN = "WIN"
    FAILURE = "FAILURE"
    LESSON = "LESSON"


@dataclass
class LessonEvent:
    actor_role: ActorRole
    actor_name: str
    outcome: OutcomeType
    headline: str
    story: str
    policy_code: str
    day: Optional[str] = None

    @property
    def policy(self) -> PolicyRef:
        return get_policy(self.policy_code)


@dataclass
class ActorProfile:
    role: ActorRole
    name: str
    title: str
    wins: list[LessonEvent] = field(default_factory=list)
    failures: list[LessonEvent] = field(default_factory=list)
    lessons: list[LessonEvent] = field(default_factory=list)

    def add(self, event: LessonEvent) -> None:
        if event.outcome == OutcomeType.WIN:
            self.wins.append(event)
        elif event.outcome == OutcomeType.FAILURE:
            self.failures.append(event)
        else:
            self.lessons.append(event)

    @property
    def score(self) -> int:
        return len(self.wins) * 2 + len(self.lessons) - len(self.failures) * 2


# Named cast for the narrative game
CAST = {
    ActorRole.EMPLOYEE: ActorProfile(
        ActorRole.EMPLOYEE, "Staff collective", "Employees across 7 departments"
    ),
    ActorRole.TEAM_LEAD: ActorProfile(
        ActorRole.TEAM_LEAD, "Marcus Chen", "Team Lead - Operations"
    ),
    ActorRole.HR: ActorProfile(
        ActorRole.HR, "Priya Nair", "HR Business Partner"
    ),
    ActorRole.DISTRIBUTOR: ActorProfile(
        ActorRole.DISTRIBUTOR, "Aria", "Work Distributor (scheduling engine)"
    ),
    ActorRole.DEPARTMENT: ActorProfile(
        ActorRole.DEPARTMENT, "All departments", "Engineering, Ops, Marketing, Finance, HR, CS, Product"
    ),
}


def event(
    role: ActorRole,
    name: str,
    outcome: OutcomeType,
    headline: str,
    story: str,
    policy_code: str,
    day: Optional[str] = None,
) -> LessonEvent:
    return LessonEvent(role, name, outcome, headline, story, policy_code, day)
