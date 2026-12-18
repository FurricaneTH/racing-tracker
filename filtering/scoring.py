"""Decide which races are worth a t-shirt design, and why.

Pure logic: no database access. The caller supplies each winner's race history.
All tunable numbers live in the constants below.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from common.models import Horse, Race, RaceClass, Result

# --- tunable rules ---------------------------------------------------------------------------

GRADE_POINTS = {1: 100, 2: 50, 3: 30}
UNGRADED_STAKES_POINTS = 10

# Classes that are never shown.
HIDDEN_CLASSES = {RaceClass.CLAIMING, RaceClass.ALLOWANCE, RaceClass.MAIDEN, RaceClass.UNKNOWN}

# Matched as substrings of the lowercased race name with apostrophes removed.
BIG_EVENTS = {
    "kentucky derby": "Kentucky Derby (Triple Crown)",
    "preakness": "Preakness (Triple Crown)",
    "belmont stakes": "Belmont Stakes (Triple Crown)",
    "breeders cup": "Breeders' Cup",
}
BIG_EVENT_POINTS = 40

SARATOGA_TRACK_CODE = "SAR"
SARATOGA_MONTHS = {7, 8, 9}  # season runs roughly mid-July to Labor Day
SARATOGA_POINTS = 15

# (minimum $2 win payout, points, label), checked from the top; first match wins.
LONGSHOT_TIERS = [
    (50.0, 35, "Büyük sürpriz"),
    (20.0, 20, "Sürpriz kazanan"),
]

STREAK_MIN = 2  # wins in a row (including this race) that count as a story
STREAK_POINTS_PER_EXTRA_WIN = 15

# --- result type -----------------------------------------------------------------------------


@dataclass(frozen=True)
class ScoredRace:
    race: Race
    score: int
    show: bool
    reasons: list[str] = field(default_factory=list)  # human-readable, shown in the UI


HistoryLookup = Callable[[Horse], list[tuple[Race, Result]]]

# --- signals ---------------------------------------------------------------------------------


def big_event_label(race: Race) -> str | None:
    if not race.name:
        return None
    name = race.name.lower().replace("'", "").replace("\u2019", "")
    return next((label for key, label in BIG_EVENTS.items() if key in name), None)


def is_saratoga_season(race: Race) -> bool:
    return race.track_code == SARATOGA_TRACK_CODE and race.race_date.month in SARATOGA_MONTHS


def win_streak(race: Race, winner_history: Iterable[tuple[Race, Result]]) -> int:
    """Consecutive wins ending with this race (this race counts as 1). 0 if nobody won."""
    if race.winner is None:
        return 0
    key = (race.race_date, race.race_number)
    earlier = sorted(
        ((r, res) for r, res in winner_history if (r.race_date, r.race_number) < key),
        key=lambda pair: (pair[0].race_date, pair[0].race_number),
    )
    streak = 1
    for _, res in reversed(earlier):
        if res.position != 1:
            break
        streak += 1
    return streak


# --- scoring ---------------------------------------------------------------------------------


def score_race(race: Race, winner_history: Iterable[tuple[Race, Result]] = ()) -> ScoredRace:
    """Score one race. `winner_history` = all results of the winner (may include this race)."""
    if race.race_class in HIDDEN_CLASSES:
        return ScoredRace(race, 0, False, [f"{race.race_class.value.capitalize()}: gizli"])

    score = 0
    reasons: list[str] = []

    def add(points: int, text: str) -> None:
        nonlocal score
        score += points
        reasons.append(f"{text} (+{points})")

    # Base points from the class.
    if race.grade is not None:
        add(GRADE_POINTS[race.grade], f"G{race.grade}")
    else:
        add(UNGRADED_STAKES_POINTS, "Stakes")

    # Story signals.
    has_story = False
    if label := big_event_label(race):
        add(BIG_EVENT_POINTS, label)
        has_story = True
    if is_saratoga_season(race):
        add(SARATOGA_POINTS, "Saratoga sezonu")
        has_story = True
    payout = race.winner.win_payout if race.winner else None
    if payout is not None:
        for minimum, points, label in LONGSHOT_TIERS:
            if payout >= minimum:
                add(points, f"{label}: ${payout:.2f} ganyan")
                has_story = True
                break
    streak = win_streak(race, winner_history)
    if streak >= STREAK_MIN:
        add(STREAK_POINTS_PER_EXTRA_WIN * (streak - 1), f"Seri galibiyet: üst üste {streak}")
        has_story = True

    # G1 always shows; everything else needs a story.
    show = race.grade == 1 or has_story
    if not show:
        reasons.append("Hikâye yok: gizli")
    return ScoredRace(race, score, show, reasons)


def filter_races(
    races: Iterable[Race], history_for: HistoryLookup, *, include_hidden: bool = False
) -> list[ScoredRace]:
    """Score races, drop hidden ones (unless include_hidden) and sort best first."""
    scored = []
    for race in races:
        history = history_for(race.winner.horse) if race.winner else []
        scored.append(score_race(race, history))
    if not include_hidden:
        scored = [s for s in scored if s.show]
    return sorted(scored, key=lambda s: (-s.score, s.race.race_date, s.race.race_id))
