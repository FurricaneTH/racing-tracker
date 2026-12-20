"""Convert raw source data (Apify actor jungle_synthesizer/equibase-us-horse-racing-scraper)
into model objects. One raw day = the list of race records the actor returned for that day.

Keep all source-specific field names in this file so only it has to change.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from common.models import Horse, Race, RaceClass, Result

THOROUGHBRED = "T"  # Equibase horse_registry code; "Q" = Quarter Horse

# Full names for track codes; used only when the source sends the bare code.
TRACK_NAMES = {
    "AQU": "Aqueduct", "BEL": "Belmont Park", "CD": "Churchill Downs", "CNL": "Colonial Downs",
    "CT": "Charles Town", "DED": "Delta Downs", "DMR": "Del Mar", "ELP": "Ellis Park",
    "EVD": "Evangeline Downs", "FG": "Fair Grounds", "GG": "Golden Gate Fields", "GP": "Gulfstream Park",
    "HAW": "Hawthorne", "IND": "Horseshoe Indianapolis", "KD": "Kentucky Downs", "KEE": "Keeneland",
    "LA": "Los Alamitos", "LRL": "Laurel Park", "LS": "Lone Star Park", "MNR": "Mountaineer",
    "MTH": "Monmouth Park", "OP": "Oaklawn Park", "PEN": "Penn National", "PIM": "Pimlico",
    "PRM": "Prairie Meadows", "PRX": "Parx Racing", "RP": "Remington Park", "SA": "Santa Anita",
    "SAR": "Saratoga", "TAM": "Tampa Bay Downs", "TP": "Turfway Park", "TUP": "Turf Paradise",
    "WO": "Woodbine",
}

# "(Grade I)", "(Grade III)", "(G2)" ... inside the race name.
_GRADE_RE = re.compile(r"\s*\((?:grade\s*|g)(iii|ii|i|[123])\)", re.IGNORECASE)
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "1": 1, "2": 2, "3": 3}
# Equibase abbreviates "Stakes" / "Handicap" as "S." / "H.". Only expanded at the end of the
# name or before "Presented by", so a person's initial ("H. Allen Jerkens H.") is kept.
_ABBR_END = r"(?=\s*$|\s+Presented\b)"
_ABBREVIATIONS = [
    (re.compile(r"\bS\." + _ABBR_END), "Stakes"),
    (re.compile(r"\bH\." + _ABBR_END), "Handicap"),
]


def parse_race_class(race_type: str | None) -> RaceClass:
    """Equibase race_type text -> class. Order matters: 'Maiden Claiming' is maiden,
    'Allowance Optional Claiming' is allowance."""
    text = (race_type or "").lower()
    if "maiden" in text:
        return RaceClass.MAIDEN
    if "allowance" in text:
        return RaceClass.ALLOWANCE
    if "claiming" in text:
        return RaceClass.CLAIMING
    if "stakes" in text or "handicap" in text:
        return RaceClass.STAKES
    return RaceClass.UNKNOWN


def split_race_name(raw_name: str | None) -> tuple[str | None, int | None]:
    """'Jockey Club Oaks (Grade III)' -> ('Jockey Club Oaks', 3); 'Long Island S.' -> ('Long Island Stakes', None)."""
    if not raw_name:
        return None, None
    grade = None
    if match := _GRADE_RE.search(raw_name):
        grade = _ROMAN[match.group(1).lower()]
    name = _GRADE_RE.sub("", raw_name)
    for pattern, full in _ABBREVIATIONS:
        name = pattern.sub(full, name)
    return " ".join(name.split()) or None, grade


def _track_name(raw: dict[str, Any]) -> str:
    code = raw["track_code"]
    name = raw.get("track_name")
    if name and name != code:
        return name
    return TRACK_NAMES.get(code, code)


def _winner_registry(raw: dict[str, Any]) -> str | None:
    finishers = raw.get("finish_order_detail") or []
    winner = next((f for f in finishers if f.get("finish_position") == 1), None)
    return winner.get("horse_registry") if winner else None


def parse_race(raw: dict[str, Any]) -> Race | None:
    """One race record -> Race, or None when it should be skipped
    (cancelled, no result yet, or not a Thoroughbred race)."""
    finishers = raw.get("finish_order_detail") or []
    if raw.get("race_cancelled") or not finishers:
        return None
    if _winner_registry(raw) not in (THOROUGHBRED, None):
        return None

    name, grade = split_race_name(raw.get("race_name"))
    results = tuple(
        sorted(
            (
                Result(
                    position=int(f["finish_position"]),
                    horse=Horse(f["horse_name"]),
                    win_payout=raw.get("win_payout") if f["finish_position"] == 1 else None,
                )
                for f in finishers
                if f.get("finish_position") is not None
            ),
            key=lambda r: r.position,
        )
    )
    return Race(
        race_date=date.fromisoformat(raw["race_date"]),
        track_code=raw["track_code"],
        track_name=_track_name(raw),
        race_number=int(raw["race_number"]),
        name=name,
        race_class=parse_race_class(raw.get("race_type")),
        grade=grade,
        purse=raw.get("purse_usd"),
        distance=raw.get("distance"),
        surface=raw.get("surface"),
        results=results,
    )


def parse_day(raw_races: list[dict[str, Any]]) -> list[Race]:
    """One day's raw race records -> list of Race (skipped races left out)."""
    return [race for raw in raw_races if (race := parse_race(raw)) is not None]
