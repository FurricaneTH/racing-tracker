import json
from datetime import date
from pathlib import Path

import pytest

from common.models import RaceClass
from common.parsing import parse_day, parse_grade, parse_race_class

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def _load(day: str):
    return parse_day(json.loads((SAMPLE_DIR / f"{day}.json").read_text()))


@pytest.mark.parametrize("path", sorted(SAMPLE_DIR.glob("*.json")), ids=lambda p: p.name)
def test_every_sample_file_parses(path):
    races = parse_day(json.loads(path.read_text()))
    assert races
    for race in races:
        assert race.race_class is not RaceClass.UNKNOWN
        assert race.winner is not None


def test_derby_day():
    races = {r.race_id: r for r in _load("2026-05-02")}
    derby = races["2026-05-02-CD-12"]
    assert derby.race_date == date(2026, 5, 2)
    assert derby.name == "Kentucky Derby"
    assert derby.race_class is RaceClass.STAKES
    assert derby.grade == 1
    assert derby.winner.win_payout == 18.40
    assert [r.position for r in derby.results] == [1, 2, 3]


def test_same_horse_matches_across_days():
    april = {r.race_id: r for r in _load("2026-04-04")}
    may = {r.race_id: r for r in _load("2026-05-02")}
    blue_grass = april["2026-04-04-KEE-9"].winner.horse
    derby = may["2026-05-02-CD-12"].winner.horse
    assert blue_grass.name != derby.name  # "(KY)" vs no suffix
    assert blue_grass.normalized_name == derby.normalized_name


@pytest.mark.parametrize(
    "code, expected",
    [("CLM", RaceClass.CLAIMING), ("alw", RaceClass.ALLOWANCE), ("MSW", RaceClass.MAIDEN),
     ("STK", RaceClass.STAKES), ("XYZ", RaceClass.UNKNOWN), (None, RaceClass.UNKNOWN)],
)
def test_parse_race_class(code, expected):
    assert parse_race_class(code) is expected


@pytest.mark.parametrize("value, expected", [("1", 1), (2, 2), ("G3", 3), (None, None), ("", None)])
def test_parse_grade(value, expected):
    assert parse_grade(value) == expected


def test_parse_grade_rejects_garbage():
    with pytest.raises(ValueError):
        parse_grade("4")
