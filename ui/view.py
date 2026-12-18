"""Page logic without Streamlit: date ranges, loading scored races, display formatting."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import database as db
from common.models import Race
from filtering import ScoredRace, filter_races


def week_range(day: date) -> tuple[date, date]:
    """Monday..Sunday of the week containing day."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def load_scored(conn: sqlite3.Connection, start: date, end: date) -> tuple[list[ScoredRace], list[ScoredRace]]:
    """(shown, hidden) races in [start, end]; shown is sorted best first."""
    races = db.get_races(conn, start, end)
    scored = filter_races(races, lambda h: db.get_horse_results(conn, h), include_hidden=True)
    return [s for s in scored if s.show], [s for s in scored if not s.show]


def race_title(race: Race) -> str:
    name = race.name or f"Race {race.race_number}"
    level = f"G{race.grade}" if race.grade else race.race_class.value.capitalize()
    return f"{name} · {level}"


def race_subtitle(race: Race) -> str:
    parts = [race.race_date.strftime("%d.%m.%Y"), race.track_name, f"Koşu {race.race_number}"]
    parts += [x for x in (race.distance, race.surface) if x]
    if race.purse:
        parts.append(f"${race.purse:,}")
    return " · ".join(parts)


def money(value: float | None) -> str:
    return "—" if value is None else f"${value:,.2f}"


def results_rows(race: Race) -> list[dict]:
    return [
        {
            "Sıra": r.position,
            "At": r.horse.name,
            "Jokey": r.jockey or "—",
            "Antrenör": r.trainer or "—",
            "Oran": "—" if r.odds is None else f"{r.odds:g}-1",
            "Ganyan": money(r.win_payout) if r.position == 1 else "",
        }
        for r in race.results
    ]
