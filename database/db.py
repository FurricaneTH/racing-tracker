"""SQLite storage for races, horses and results. Stores data; makes no decisions."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from common.models import Horse, Race, RaceClass, Result

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "racing.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS races (
    race_id      TEXT PRIMARY KEY,
    race_date    TEXT NOT NULL,
    track_code   TEXT NOT NULL,
    track_name   TEXT NOT NULL,
    race_number  INTEGER NOT NULL,
    name         TEXT,
    race_class   TEXT NOT NULL,
    grade        INTEGER,
    purse        INTEGER,
    distance     TEXT,
    surface      TEXT
);
CREATE INDEX IF NOT EXISTS idx_races_date ON races(race_date);

CREATE TABLE IF NOT EXISTS horses (
    horse_id        INTEGER PRIMARY KEY,
    normalized_name TEXT NOT NULL UNIQUE,
    display_name    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS results (
    race_id     TEXT NOT NULL REFERENCES races(race_id) ON DELETE CASCADE,
    horse_id    INTEGER NOT NULL REFERENCES horses(horse_id),
    horse_name  TEXT NOT NULL,  -- name exactly as the source wrote it
    position    INTEGER NOT NULL,
    jockey      TEXT,
    trainer     TEXT,
    odds        REAL,
    win_payout  REAL,
    PRIMARY KEY (race_id, horse_id)
);
CREATE INDEX IF NOT EXISTS idx_results_horse ON results(horse_id);

-- Which dates were already fetched from which source (avoid paid re-fetches).
CREATE TABLE IF NOT EXISTS fetch_log (
    source      TEXT NOT NULL,
    fetch_date  TEXT NOT NULL,
    fetched_at  TEXT NOT NULL,
    PRIMARY KEY (source, fetch_date)
);
"""


def connect(path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open (and create if needed) the database. Use ':memory:' in tests."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(_SCHEMA)
    return conn


def _upsert_horse(conn: sqlite3.Connection, horse: Horse) -> int:
    conn.execute(
        """INSERT INTO horses (normalized_name, display_name) VALUES (?, ?)
           ON CONFLICT(normalized_name) DO UPDATE SET display_name = excluded.display_name""",
        (horse.normalized_name, horse.name),
    )
    row = conn.execute(
        "SELECT horse_id FROM horses WHERE normalized_name = ?", (horse.normalized_name,)
    ).fetchone()
    return row["horse_id"]


def save_races(conn: sqlite3.Connection, races: Iterable[Race]) -> int:
    """Insert or update races and replace their results. Safe to call twice. Returns count."""
    count = 0
    with conn:  # one transaction
        for race in races:
            conn.execute(
                """INSERT INTO races (race_id, race_date, track_code, track_name, race_number,
                                      name, race_class, grade, purse, distance, surface)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(race_id) DO UPDATE SET
                       track_name = excluded.track_name, name = excluded.name,
                       race_class = excluded.race_class, grade = excluded.grade,
                       purse = excluded.purse, distance = excluded.distance,
                       surface = excluded.surface""",
                (race.race_id, race.race_date.isoformat(), race.track_code, race.track_name,
                 race.race_number, race.name, race.race_class.value, race.grade, race.purse,
                 race.distance, race.surface),
            )
            conn.execute("DELETE FROM results WHERE race_id = ?", (race.race_id,))
            for res in race.results:
                conn.execute(
                    """INSERT INTO results (race_id, horse_id, horse_name, position,
                                            jockey, trainer, odds, win_payout)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (race.race_id, _upsert_horse(conn, res.horse), res.horse.name, res.position,
                     res.jockey, res.trainer, res.odds, res.win_payout),
                )
            count += 1
    return count


def get_races(conn: sqlite3.Connection, start: date, end: date) -> list[Race]:
    """All races with start <= race_date <= end, each with its results, ordered by date/track/number."""
    race_rows = conn.execute(
        """SELECT * FROM races WHERE race_date BETWEEN ? AND ?
           ORDER BY race_date, track_code, race_number""",
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    return [_race_from_row(conn, row) for row in race_rows]


def get_date_bounds(conn: sqlite3.Connection) -> tuple[date, date] | None:
    """(earliest, latest) race date stored, or None when the database is empty."""
    row = conn.execute("SELECT MIN(race_date), MAX(race_date) FROM races").fetchone()
    if row[0] is None:
        return None
    return date.fromisoformat(row[0]), date.fromisoformat(row[1])


def get_horse_results(conn: sqlite3.Connection, horse: Horse) -> list[tuple[Race, Result]]:
    """Every result of one horse (matched by normalized name), oldest first. Useful for win streaks."""
    rows = conn.execute(
        """SELECT res.race_id FROM results res
           JOIN horses h ON h.horse_id = res.horse_id
           JOIN races r ON r.race_id = res.race_id
           WHERE h.normalized_name = ?
           ORDER BY r.race_date, r.race_number""",
        (horse.normalized_name,),
    ).fetchall()
    out = []
    for row in rows:
        race_row = conn.execute("SELECT * FROM races WHERE race_id = ?", (row["race_id"],)).fetchone()
        race = _race_from_row(conn, race_row)
        result = next(r for r in race.results if r.horse.normalized_name == horse.normalized_name)
        out.append((race, result))
    return out


def _race_from_row(conn: sqlite3.Connection, row: sqlite3.Row) -> Race:
    result_rows = conn.execute(
        "SELECT * FROM results WHERE race_id = ? ORDER BY position", (row["race_id"],)
    ).fetchall()
    results = tuple(
        Result(position=r["position"], horse=Horse(r["horse_name"]), jockey=r["jockey"],
               trainer=r["trainer"], odds=r["odds"], win_payout=r["win_payout"])
        for r in result_rows
    )
    return Race(
        race_date=date.fromisoformat(row["race_date"]), track_code=row["track_code"],
        track_name=row["track_name"], race_number=row["race_number"], name=row["name"],
        race_class=RaceClass(row["race_class"]), grade=row["grade"], purse=row["purse"],
        distance=row["distance"], surface=row["surface"], results=results,
    )


# --- fetch log: which dates were already fetched -------------------------------------------

def mark_fetched(conn: sqlite3.Connection, source: str, day: date) -> None:
    with conn:
        conn.execute(
            """INSERT INTO fetch_log (source, fetch_date, fetched_at) VALUES (?, ?, ?)
               ON CONFLICT(source, fetch_date) DO UPDATE SET fetched_at = excluded.fetched_at""",
            (source, day.isoformat(), datetime.now(timezone.utc).isoformat()),
        )


def is_fetched(conn: sqlite3.Connection, source: str, day: date) -> bool:
    return conn.execute(
        "SELECT 1 FROM fetch_log WHERE source = ? AND fetch_date = ?", (source, day.isoformat())
    ).fetchone() is not None


def missing_dates(conn: sqlite3.Connection, source: str, start: date, end: date) -> list[date]:
    """Dates in [start, end] not yet fetched from source: the only ones worth paying for."""
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return [d for d in days if not is_fetched(conn, source, d)]
