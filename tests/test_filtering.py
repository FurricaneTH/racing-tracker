import json
from datetime import date
from pathlib import Path

import pytest

import database as db
from common.models import Horse, Race, RaceClass, Result
from common.parsing import parse_day
from filtering import filter_races, score_race
from filtering.scoring import big_event_label, is_saratoga_season, watched_runners, win_streak

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_data"
REAL_FIXTURE = ROOT / "tests" / "fixtures" / "equibase_2026-11-28.json"


def race(*, day=date(2026, 6, 6), track="CD", number=8, name="Some Stakes",
         cls=RaceClass.STAKES, grade=None, payout=6.0, winner="Hero (KY)"):
    results = (Result(position=1, horse=Horse(winner), win_payout=payout),) if winner else ()
    return Race(race_date=day, track_code=track, track_name="X", race_number=number,
                name=name, race_class=cls, grade=grade, results=results)


def win(day, number=5, position=1):
    r = race(day=day, number=number)
    return (r, Result(position=position, horse=Horse("Hero")))


# --- class / grade rules -------------------------------------------------------

@pytest.mark.parametrize("cls", [RaceClass.CLAIMING, RaceClass.ALLOWANCE, RaceClass.MAIDEN, RaceClass.UNKNOWN])
def test_low_classes_always_hidden(cls):
    # Even a huge longshot in a claiming race stays hidden.
    s = score_race(race(cls=cls, name=None, payout=120.0))
    assert not s.show and s.score == 0


def test_g1_always_shown_without_story():
    s = score_race(race(grade=1, payout=3.0))
    assert s.show and s.score == 100


def test_g2_always_shown_without_story():
    s = score_race(race(grade=2, payout=5.0))
    assert s.show and s.reasons == []


def test_g3_shown_only_with_surprise_winner():
    assert not score_race(race(grade=3, payout=19.0)).show
    assert score_race(race(grade=3, payout=20.0)).show


@pytest.mark.parametrize("payout", [5.0, 25.0, 120.0])
def test_ungraded_stakes_never_shown(payout):
    assert not score_race(race(grade=None, payout=payout)).show


def test_g3_streak_or_saratoga_alone_is_not_enough():
    streak = [win(date(2026, 4, 1)), win(date(2026, 5, 1))]
    assert not score_race(race(grade=3, payout=4.0), streak).show
    assert not score_race(race(grade=3, payout=4.0, track="SAR", day=date(2026, 8, 1))).show


# --- watchlist -------------------------------------------------------------------

def two_horse_race(**kw):
    r = race(**kw)
    runner_up = Result(position=2, horse=Horse("The Puma (KY)"))
    return Race(race_date=r.race_date, track_code=r.track_code, track_name=r.track_name,
                race_number=r.race_number, name=r.name, race_class=r.race_class, grade=r.grade,
                results=r.results + (runner_up,))


def test_watched_runner_matches_any_spelling():
    assert watched_runners(two_horse_race(), ["the puma"]) == ["The Puma (KY)"]
    assert watched_runners(two_horse_race(), ["Sovereignty"]) == []


@pytest.mark.parametrize("grade", [None, 3])
def test_watched_horse_always_shown_even_when_it_loses(grade):
    s = score_race(two_horse_race(grade=grade, payout=4.0), watched=["The Puma"])
    assert s.show
    assert s.reasons == ["Takip ettiğin at"]


def test_watched_horse_shown_even_in_hidden_class():
    assert score_race(two_horse_race(cls=RaceClass.ALLOWANCE), watched=["The Puma"]).show


# --- story signals --------------------------------------------------------------

@pytest.mark.parametrize("payout, points", [(19.99, 0), (20.0, 20), (49.0, 20), (50.0, 35), (None, 0)])
def test_longshot_tiers(payout, points):
    assert score_race(race(grade=1, payout=payout)).score == 100 + points


@pytest.mark.parametrize("name, expected", [
    ("Kentucky Derby", "Kentucky Derby (Triple Crown)"),
    ("Kentucky Derby presented by Somebody", "Kentucky Derby (Triple Crown)"),
    ("Breeders' Cup Classic", "Breeders' Cup"),
    ("Breeders\u2019 Cup Turf", "Breeders' Cup"),
    ("Preakness Stakes", "Preakness (Triple Crown)"),
    ("Belmont Stakes", "Belmont Stakes (Triple Crown)"),
    ("Belmont Derby", None),  # different race at the same track
    ("Kentucky Oaks", None),
    (None, None),
])
def test_big_event_label(name, expected):
    assert big_event_label(race(name=name)) == expected


def test_big_event_makes_g2_visible():
    s = score_race(race(name="Breeders' Cup Juvenile Turf Sprint", grade=2, payout=4.0))
    assert s.show and s.score == 50 + 40


@pytest.mark.parametrize("track, month, expected", [
    ("SAR", 8, True), ("SAR", 7, True), ("SAR", 9, True), ("SAR", 5, False), ("CD", 8, False),
])
def test_saratoga_season(track, month, expected):
    assert is_saratoga_season(race(track=track, day=date(2026, month, 10))) is expected


def test_win_streak_counts_consecutive_wins_before_this_race():
    r = race(day=date(2026, 6, 6))
    history = [
        win(date(2026, 3, 1), position=2),   # streak broken here
        win(date(2026, 4, 1)),
        win(date(2026, 5, 1)),
        (r, r.winner),                       # this race itself is ignored if present
        win(date(2026, 7, 1), position=3),   # later races are ignored
    ]
    assert win_streak(r, history) == 3


def test_win_streak_one_without_history():
    assert win_streak(race(), []) == 1


def test_win_streak_zero_without_winner():
    assert win_streak(race(winner=None), []) == 0


def test_streak_points_and_label():
    s = score_race(race(grade=2, payout=4.0), [win(date(2026, 4, 1)), win(date(2026, 5, 1))])
    assert s.show
    assert s.score == 50 + 2 * 15
    assert s.reasons == ["Seri galibiyet: üst üste 3"]


def test_reasons_are_plain_labels_without_amounts():
    s = score_race(race(name="Breeders' Cup Classic", grade=1, payout=62.0))
    assert s.reasons == ["Breeders' Cup", "Büyük sürpriz"]
    assert not any("$" in r or "+" in r for r in s.reasons)


def test_race_without_results_does_not_crash():
    s = score_race(race(grade=1, winner=None))
    assert s.show and s.score == 100


# --- end to end on sample data --------------------------------------------------

@pytest.fixture
def sample_db():
    conn = db.connect(":memory:")
    for path in SAMPLE_DIR.glob("*.json"):
        db.save_races(conn, parse_day(json.loads(path.read_text())))
    yield conn
    conn.close()


def test_sample_data_expected_outcomes(sample_db):
    races = db.get_races(sample_db, date(2026, 4, 1), date(2026, 5, 31))
    history = lambda h: db.get_horse_results(sample_db, h)
    all_scored = {s.race.name or s.race.race_id: s for s in filter_races(races, history, include_hidden=True)}

    derby = all_scored["Kentucky Derby"]
    assert derby.show and derby.score == 100 + 40 + 15  # G1 + big event + 2-race streak
    turf = all_scored["Turf Classic Stakes"]
    assert turf.show and turf.score == 100 + 35  # G1 + $62 payout
    assert all_scored["Blue Grass Stakes"].show  # G2
    for hidden in ("Madison Stakes", "Spring Fling Stakes"):  # G3 favourite, ungraded
        assert not all_scored[hidden].show, hidden

    shown = filter_races(races, history)
    assert [s.race.name for s in shown] == ["Kentucky Derby", "Turf Classic Stakes", "Blue Grass Stakes"]

    # A watched horse makes its race visible and is labelled.
    watched = filter_races(races, history, watched=["Copper Lantern"])
    blue_grass = next(s for s in watched if s.race.name == "Blue Grass Stakes")
    assert blue_grass.reasons[0] == "Takip ettiğin at"


def test_real_data_picks_the_story_races():
    races = parse_day(json.loads(REAL_FIXTURE.read_text()))
    shown = filter_races(races, lambda h: [])
    by_name = {s.race.name: s.reasons for s in shown}
    assert by_name["Jockey Club Oaks"] == ["Büyük sürpriz"]       # G3, $68.18
    assert by_name["Jockey Club Derby"] == ["Sürpriz kazanan"]    # G2, $32.56
    assert by_name["Seabiscuit Handicap"] == []                   # G2, favourite won: still shown
    assert "Long Island Stakes" not in by_name                    # G3, favourite won
    assert "Ed Brown Stakes" not in by_name                       # ungraded, even at $88.94
