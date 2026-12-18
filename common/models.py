"""Shared data structures passed between modules (fetcher -> database -> filtering -> ui)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from common.names import normalize_horse_name


class RaceClass(str, Enum):
    """Race classes, lowest to highest. Graded stakes are STAKES with a grade set."""

    MAIDEN = "maiden"
    CLAIMING = "claiming"
    ALLOWANCE = "allowance"
    STAKES = "stakes"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Horse:
    name: str  # as written in the source, e.g. "Sovereignty (KY)"

    @property
    def normalized_name(self) -> str:
        """Key used to join data sources (Equibase <-> BloodHorse)."""
        return normalize_horse_name(self.name)


@dataclass(frozen=True)
class Result:
    position: int
    horse: Horse
    jockey: str | None = None
    trainer: str | None = None
    odds: float | None = None  # final odds-to-1, e.g. 8.2 means 8.2-1
    win_payout: float | None = None  # $2 win payout ("ganyan"); only for the winner


@dataclass(frozen=True)
class Race:
    race_date: date
    track_code: str  # e.g. "CD"
    track_name: str  # e.g. "Churchill Downs"
    race_number: int
    name: str | None  # stakes have names; claiming/allowance races usually don't
    race_class: RaceClass
    grade: int | None = None  # 1, 2, 3 for graded stakes, otherwise None
    purse: int | None = None  # USD
    distance: str | None = None
    surface: str | None = None
    results: tuple[Result, ...] = field(default_factory=tuple)

    @property
    def race_id(self) -> str:
        """Stable unique key, e.g. '2026-05-02-CD-12'."""
        return f"{self.race_date.isoformat()}-{self.track_code}-{self.race_number}"

    @property
    def winner(self) -> Result | None:
        return next((r for r in self.results if r.position == 1), None)
