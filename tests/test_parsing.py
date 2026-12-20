import json
from datetime import date
from pathlib import Path

import pytest

from common.models import RaceClass
from common.parsing import parse_day, parse_race, parse_race_class, split_race_name

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_data"
REAL_FIXTURE = ROOT / "tests" / "fixtures" / "equibase_2026-11-28.json"


def _load(path: Path):
    return parse_day(json.loads(path.read_text()))


# --- sample data (fake, same shape as the real output) ---------------------------

@pytest.mark.parametrize("path", sorted(SAMPLE_DIR.glob("*.json")), ids=lambda p: p.name)
def test_every_sample_file_parses(path):
    races = _load(path)
    assert races
    for race in races:
        assert race.race_class is not RaceClass.UNKNOWN
        assert race.winner is not None


def test_derby_day():
    races = {r.race_id: r for r in _load(SAMPLE_DIR / "2026-05-02.json")}
    derby = races["2026-05-02-CD-12"]
    assert derby.race_date == date(2026, 5, 2)
    assert derby.name == "Kentucky Derby"
    assert derby.race_class is RaceClass.STAKES
    assert derby.grade == 1
    assert derby.winner.win_payout == 18.40
    assert [r.position for r in derby.results] == [1, 2, 3]
    assert derby.results[1].win_payout is None  # payout only on the winner


def test_same_horse_matches_across_days():
    april = {r.race_id: r for r in _load(SAMPLE_DIR / "2026-04-04.json")}
    may = {r.race_id: r for r in _load(SAMPLE_DIR / "2026-05-02.json")}
    blue_grass = april["2026-04-04-KEE-9"].winner.horse
    derby = may["2026-05-02-CD-12"].winner.horse
    assert blue_grass.name != derby.name  # "(KY)" vs no suffix
    assert blue_grass.normalized_name == derby.normalized_name


# --- real Apify output (trimmed) --------------------------------------------------

@pytest.fixture(scope="module")
def real_races():
    return {r.race_id: r for r in _load(REAL_FIXTURE)}


def test_real_quarter_horse_race_is_skipped(real_races):
    raw = json.loads(REAL_FIXTURE.read_text())
    assert len(raw) == 15
    assert len(real_races) == 14
    assert not any("Quarter Horse" in (r.name or "") for r in real_races.values())


def test_real_graded_race(real_races):
    oaks = real_races["2026-11-28-BEL-7"]
    assert oaks.name == "Jockey Club Oaks"
    assert oaks.grade == 3
    assert oaks.race_class is RaceClass.STAKES
    assert oaks.winner.horse.name == "Paula's Choice"
    assert oaks.winner.win_payout == 68.18
    assert len(oaks.results) == 11


def test_real_names_and_grades(real_races):
    by_name = {r.name: r.grade for r in real_races.values()}
    assert by_name["Seabiscuit Handicap"] == 2
    assert by_name["Man o' War Stakes Presented by Horse Racing Ireland"] == 2
    assert by_name["Long Island Stakes"] == 3
    assert by_name["Ed Brown Stakes"] is None


# --- helpers ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Jockey Club Oaks (Grade III)", ("Jockey Club Oaks", 3)),
        ("Jockey Club Derby (Grade II)", ("Jockey Club Derby", 2)),
        ("Kentucky Derby (Grade I)", ("Kentucky Derby", 1)),
        ("Some Race (G1)", ("Some Race", 1)),
        ("Seabiscuit H. (Grade II)", ("Seabiscuit Handicap", 2)),
        ("Man o' War S. Presented by X (Grade II)", ("Man o' War Stakes Presented by X", 2)),
        ("Belmont S. Presented by Y", ("Belmont Stakes Presented by Y", None)),
        ("West Virginia Futurity", ("West Virginia Futurity", None)),
        ("H. Allen Jerkens H.", ("H. Allen Jerkens Handicap", None)),
        ("Joseph H. Smith S. (Grade III)", ("Joseph H. Smith Stakes", 3)),
        (None, (None, None)),
        ("", (None, None)),
    ],
)
def test_split_race_name(raw, expected):
    assert split_race_name(raw) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Stakes", RaceClass.STAKES),
        ("Handicap", RaceClass.STAKES),
        ("Claiming", RaceClass.CLAIMING),
        ("Starter Optional Claiming", RaceClass.CLAIMING),
        ("Allowance", RaceClass.ALLOWANCE),
        ("Allowance Optional Claiming", RaceClass.ALLOWANCE),
        ("Maiden Special Weight", RaceClass.MAIDEN),
        ("Maiden Claiming", RaceClass.MAIDEN),
        ("Something Else", RaceClass.UNKNOWN),
        (None, RaceClass.UNKNOWN),
    ],
)
def test_parse_race_class(text, expected):
    assert parse_race_class(text) is expected


def _raw(**kw):
    base = {
        "race_date": "2026-11-28", "track_code": "CD", "track_name": "Churchill Downs",
        "race_number": 5, "race_name": "Test S.", "race_type": "Stakes", "race_cancelled": False,
        "win_payout": 5.0,
        "finish_order_detail": [
            {"finish_position": 2, "horse_name": "Second", "horse_registry": "T"},
            {"finish_position": 1, "horse_name": "First", "horse_registry": "T"},
        ],
    }
    base.update(kw)
    return base


def test_parse_race_sorts_results():
    race = parse_race(_raw())
    assert [r.horse.name for r in race.results] == ["First", "Second"]


def test_cancelled_race_is_skipped():
    assert parse_race(_raw(race_cancelled=True)) is None


def test_race_without_results_is_skipped():
    assert parse_race(_raw(finish_order_detail=[])) is None


def test_missing_registry_is_kept():
    raw = _raw(finish_order_detail=[{"finish_position": 1, "horse_name": "X"}])
    assert parse_race(raw) is not None


@pytest.mark.parametrize("code, name, expected", [
    ("CD", None, "Churchill Downs"),
    ("CD", "CD", "Churchill Downs"),
    ("CT", "Charles Town", "Charles Town"),
    ("XYZ", "XYZ", "XYZ"),  # unknown code stays as is
])
def test_track_name(code, name, expected):
    assert parse_race(_raw(track_code=code, track_name=name)).track_name == expected
