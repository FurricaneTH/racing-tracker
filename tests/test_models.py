from datetime import date

from common.models import Horse, Race, RaceClass, Result


def _race(**kw):
    base = dict(
        race_date=date(2026, 5, 2),
        track_code="CD",
        track_name="Churchill Downs",
        race_number=12,
        name="Kentucky Derby",
        race_class=RaceClass.STAKES,
        grade=1,
    )
    base.update(kw)
    return Race(**base)


def test_race_id():
    assert _race().race_id == "2026-05-02-CD-12"


def test_winner():
    results = (
        Result(position=2, horse=Horse("Second (KY)")),
        Result(position=1, horse=Horse("First (KY)"), win_payout=18.4),
    )
    race = _race(results=results)
    assert race.winner.horse.name == "First (KY)"
    assert race.winner.horse.normalized_name == "first"


def test_winner_none_when_no_results():
    assert _race().winner is None
