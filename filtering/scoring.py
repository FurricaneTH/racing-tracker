"""Decide which races are worth a t-shirt design, and why.

Pure logic: no database access. The caller supplies each winner's race history.
All tunable numbers live in the constants below.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from common.models import Horse, Race, RaceClass, Result
from common.names import normalize_horse_name

# --- tunable rules ---------------------------------------------------------------------------

GRADE_POINTS = {1: 100, 2: 50, 3: 30}
UNGRADED_STAKES_POINTS = 10

# Which races are shown (user decision 2026-12-20):
ALWAYS_SHOWN_GRADES = {1, 2}       # G1 and G2: always
SURPRISE_ONLY_GRADES = {3}         # G3: only with a surprise winner (see LONGSHOT_TIERS)
# Ungraded stakes: never. A race with a watched horse: always.

WATCHED_POINTS = 60
WATCHED_LABEL = "Takip ettiğin at"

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
    score: int  # used for sorting only; not shown
    show: bool
    reasons: list[str] = field(default_factory=list)  # story labels shown in the UI, e.g. "Sürpriz kazanan"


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


def watched_runners(race: Race, watched: Iterable[str]) -> list[str]:
    """Names (as written in the race) of runners whose normalized name is in `watched`."""
    keys = {normalize_horse_name(name) for name in watched}
    return [r.horse.name for r in race.results if r.horse.normalized_name in keys]


def score_race(
    race: Race, winner_history: Iterable[tuple[Race, Result]] = (), watched: Iterable[str] = ()
) -> ScoredRace:
    """Score one race. `winner_history` = all results of the winner (may include this race);
    `watched` = horse names from the watchlist (any spelling)."""
    is_watched = bool(watched_runners(race, watched))
    if race.race_class in HIDDEN_CLASSES and not is_watched:
        return ScoredRace(race, 0, False)

    # Base points from the class (grade is already visible in the title, so no label).
    score = GRADE_POINTS.get(race.grade, UNGRADED_STAKES_POINTS)
    reasons: list[str] = []
    if is_watched:
        score += WATCHED_POINTS
        reasons.append(WATCHED_LABEL)

    # Story signals.
    if label := big_event_label(race):
        score += BIG_EVENT_POINTS
        reasons.append(label)
    if is_saratoga_season(race):
        score += SARATOGA_POINTS
        reasons.append("Saratoga sezonu")
    payout = race.winner.win_payout if race.winner else None
    surprise = False
    if payout is not None:
        for minimum, points, label in LONGSHOT_TIERS:
            if payout >= minimum:
                score += points
                reasons.append(label)
                surprise = True
                break
    streak = win_streak(race, winner_history)
    if streak >= STREAK_MIN:
        score += STREAK_POINTS_PER_EXTRA_WIN * (streak - 1)
        reasons.append(f"Seri galibiyet: üst üste {streak}")

    show = (
        is_watched
        or race.grade in ALWAYS_SHOWN_GRADES
        or (race.grade in SURPRISE_ONLY_GRADES and surprise)
    )
    return ScoredRace(race, score, show, reasons)


def filter_races(
    races: Iterable[Race],
    history_for: HistoryLookup,
    *,
    watched: Iterable[str] = (),
    include_hidden: bool = False,
) -> list[ScoredRace]:
    """Score races, drop hidden ones (unless include_hidden) and sort best first."""
    watched = list(watched)
    scored = []
    for race in races:
        history = history_for(race.winner.horse) if race.winner else []
        scored.append(score_race(race, history, watched))
    if not include_hidden:
        scored = [s for s in scored if s.show]
    return sorted(scored, key=lambda s: (-s.score, s.race.race_date, s.race.race_id))
