"""Page logic without Streamlit: date ranges, loading featured races, display text."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from urllib.parse import quote_plus

import database as db
from common.models import Horse, Race, Result
from filtering import ScoredRace, filter_races

MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
             "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def week_range(day: date) -> tuple[date, date]:
    """Monday..Sunday of the week containing day."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def load_featured(
    conn: sqlite3.Connection, start: date, end: date, watched: list[str] = ()
) -> list[ScoredRace]:
    """Races in [start, end] worth showing, best first."""
    races = db.get_races(conn, start, end)
    return filter_races(races, lambda h: db.get_horse_results(conn, h), watched=watched)


def last_races(conn: sqlite3.Connection, names: list[str]) -> list[tuple[str, Race | None, Result | None]]:
    """For each watched horse: (name, its latest race, its result there) or (name, None, None)."""
    out = []
    for name in names:
        history = db.get_horse_results(conn, Horse(name))
        out.append((name, *history[-1]) if history else (name, None, None))
    return out


def last_race_text(race: Race, result: Result) -> str:
    """'Son yarış: Pegasus World Cup · G1 · 30 Ocak 2027 · Gulfstream Park · 1.'"""
    return f"Son yarış: {race_title(race)} · {race_subtitle(race)} · {result.position}."


def tr_date(day: date) -> str:
    return f"{day.day} {MONTHS_TR[day.month - 1]} {day.year}"


def range_label(start: date, end: date) -> str:
    return tr_date(start) if start == end else f"{tr_date(start)} – {tr_date(end)}"


def race_title(race: Race) -> str:
    name = race.name or f"Koşu {race.race_number}"
    return f"{name} · G{race.grade}" if race.grade else name


def race_subtitle(race: Race) -> str:
    return f"{tr_date(race.race_date)} · {race.track_name}"


def other_horses(race: Race) -> str:
    """'2. Bless Her · 3. Mary Goodnight · ...' (everyone except the winner)."""
    return " · ".join(f"{r.position}. {r.horse.name}" for r in race.results if r.position != 1)


def photo_search_url(race: Race) -> str | None:
    """Google Images search for the winner; just a link, nothing is downloaded."""
    if race.winner is None:
        return None
    query = f'"{race.winner.horse.name}" {race.name or ""} horse race'
    return "https://www.google.com/search?tbm=isch&q=" + quote_plus(" ".join(query.split()))
