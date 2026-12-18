"""Convert raw source JSON (Equibase-like, see sample_data/) into model objects.

The raw shape is a guess until the real Apify output is seen; keep all
source-specific field names in this file so only it has to change.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from common.models import Horse, Race, RaceClass, Result

# Equibase race-type codes -> our classes.
_RACE_TYPE_MAP = {
    "MSW": RaceClass.MAIDEN,  # maiden special weight
    "MCL": RaceClass.MAIDEN,  # maiden claiming
    "CLM": RaceClass.CLAIMING,
    "SOC": RaceClass.CLAIMING,  # starter optional claiming
    "STR": RaceClass.CLAIMING,  # starter allowance (for former claimers)
    "ALW": RaceClass.ALLOWANCE,
    "AOC": RaceClass.ALLOWANCE,  # allowance optional claiming
    "STK": RaceClass.STAKES,
}


def parse_race_class(code: str | None) -> RaceClass:
    return _RACE_TYPE_MAP.get((code or "").upper(), RaceClass.UNKNOWN)


def parse_grade(value: Any) -> int | None:
    if value in (None, ""):
        return None
    grade = int(str(value).upper().removeprefix("G"))
    if grade not in (1, 2, 3):
        raise ValueError(f"unexpected grade: {value!r}")
    return grade


def _parse_result(raw: dict[str, Any]) -> Result:
    return Result(
        position=int(raw["finish_position"]),
        horse=Horse(raw["horse_name"]),
        jockey=raw.get("jockey"),
        trainer=raw.get("trainer"),
        odds=raw.get("odds"),
        win_payout=raw.get("win_payout"),
    )


def parse_day(raw: dict[str, Any]) -> list[Race]:
    """One day's raw results -> list of Race (with results)."""
    race_date = date.fromisoformat(raw["date"])
    races: list[Race] = []
    for track in raw.get("tracks", []):
        for r in track.get("races", []):
            races.append(
                Race(
                    race_date=race_date,
                    track_code=track["track_code"],
                    track_name=track["track_name"],
                    race_number=int(r["race_number"]),
                    name=r.get("race_name"),
                    race_class=parse_race_class(r.get("race_type")),
                    grade=parse_grade(r.get("grade")),
                    purse=r.get("purse"),
                    distance=r.get("distance"),
                    surface=r.get("surface"),
                    results=tuple(
                        sorted(
                            (_parse_result(x) for x in r.get("results", [])),
                            key=lambda res: res.position,
                        )
                    ),
                )
            )
    return races
