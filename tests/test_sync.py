from datetime import date

import pytest

import database as db
from fetcher import SampleFetcher
from sync import sync

TODAY = date(2026, 12, 18)


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def test_sync_saves_and_reports(conn, tmp_path):
    report = sync(conn, SampleFetcher(), date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=tmp_path)
    assert report.fetched == [date(2026, 5, 2), date(2026, 5, 3)]
    assert report.empty == [date(2026, 5, 1)]
    assert report.races_saved == 7
    assert len(db.get_races(conn, date(2026, 5, 1), date(2026, 5, 3))) == 7
    assert (tmp_path / "sample" / "2026-05-02.json").exists()


def test_second_sync_makes_no_calls(conn):
    sync(conn, SampleFetcher(), date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=None)
    fetcher = SampleFetcher()
    report = sync(conn, fetcher, date(2026, 4, 30), date(2026, 5, 3), today=TODAY, raw_dir=None)
    assert fetcher.calls == [date(2026, 4, 30)]  # only the new day
    assert report.skipped == 3


def test_today_is_not_marked_done(conn):
    day = date(2026, 5, 2)
    sync(conn, SampleFetcher(), day, day, today=day, raw_dir=None)
    assert not db.is_fetched(conn, "sample", day)
    fetcher = SampleFetcher()
    sync(conn, fetcher, day, day, today=day, raw_dir=None)
    assert fetcher.calls == [day]  # fetched again, results may have changed
    assert len(db.get_races(conn, day, day)) == 4  # but no duplicates
