import json
from datetime import date
from pathlib import Path

import pytest

import database as db
from common.models import Horse
from common.parsing import parse_day

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def _sample(day: str):
    return parse_day(json.loads((SAMPLE_DIR / f"{day}.json").read_text()))


def _count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_round_trip_is_lossless(conn):
    races = _sample("2026-05-02")
    db.save_races(conn, races)
    loaded = db.get_races(conn, date(2026, 5, 2), date(2026, 5, 2))
    key = lambda r: r.race_id
    assert sorted(loaded, key=key) == sorted(races, key=key)


def test_saving_twice_does_not_duplicate(conn):
    races = _sample("2026-05-02")
    db.save_races(conn, races)
    before = (_count(conn, "races"), _count(conn, "results"), _count(conn, "horses"))
    db.save_races(conn, races)
    assert (_count(conn, "races"), _count(conn, "results"), _count(conn, "horses")) == before


def test_date_range_filter(conn):
    for day in ("2026-04-04", "2026-05-02", "2026-05-03"):
        db.save_races(conn, _sample(day))
    may = db.get_races(conn, date(2026, 5, 1), date(2026, 5, 31))
    assert {r.race_date for r in may} == {date(2026, 5, 2), date(2026, 5, 3)}
    assert db.get_races(conn, date(2026, 6, 1), date(2026, 6, 30)) == []


def test_same_horse_different_spelling_is_one_row(conn):
    db.save_races(conn, _sample("2026-04-04"))  # "Copper Lantern (KY)"
    db.save_races(conn, _sample("2026-05-02"))  # "Copper Lantern"
    rows = conn.execute(
        "SELECT * FROM horses WHERE normalized_name = 'copper lantern'"
    ).fetchall()
    assert len(rows) == 1


def test_horse_history_across_days(conn):
    for day in ("2026-04-04", "2026-05-02"):
        db.save_races(conn, _sample(day))
    history = db.get_horse_results(conn, Horse("COPPER LANTERN"))
    assert [(race.name, res.position) for race, res in history] == [
        ("Blue Grass Stakes", 1),
        ("Kentucky Derby", 1),
    ]


def test_fetch_log(conn):
    d = date(2026, 5, 2)
    assert not db.is_fetched(conn, "equibase", d)
    db.mark_fetched(conn, "equibase", d)
    db.mark_fetched(conn, "equibase", d)  # idempotent
    assert db.is_fetched(conn, "equibase", d)
    assert not db.is_fetched(conn, "bloodhorse", d)
    assert db.missing_dates(conn, "equibase", date(2026, 5, 1), date(2026, 5, 3)) == [
        date(2026, 5, 1),
        date(2026, 5, 3),
    ]


def test_file_database_persists(tmp_path):
    path = tmp_path / "test.db"
    c = db.connect(path)
    db.save_races(c, _sample("2026-05-03"))
    c.close()
    c = db.connect(path)
    assert len(db.get_races(c, date(2026, 5, 3), date(2026, 5, 3))) == 3
    c.close()


def test_date_bounds(conn):
    assert db.get_date_bounds(conn) is None
    for day in ("2026-05-03", "2026-04-04"):
        db.save_races(conn, _sample(day))
    assert db.get_date_bounds(conn) == (date(2026, 4, 4), date(2026, 5, 3))
