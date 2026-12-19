from datetime import date

import pytest

import database as db
from fetcher import FetchError, SampleFetcher
from sync import contiguous_ranges, sync

TODAY = date(2026, 12, 19)


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def test_sync_saves_and_reports(conn, tmp_path):
    fetcher = SampleFetcher()
    report = sync(conn, fetcher, date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=tmp_path)
    assert fetcher.calls == [(date(2026, 5, 1), date(2026, 5, 3))]  # one call for the range
    assert report.fetched == [date(2026, 5, 2), date(2026, 5, 3)]
    assert report.empty == [date(2026, 5, 1)]
    assert report.races_saved == 7
    assert len(db.get_races(conn, date(2026, 5, 1), date(2026, 5, 3))) == 7
    assert (tmp_path / "sample" / "2026-05-02.json").exists()


def test_second_sync_only_fetches_new_days(conn):
    sync(conn, SampleFetcher(), date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=None)
    fetcher = SampleFetcher()
    report = sync(conn, fetcher, date(2026, 4, 30), date(2026, 5, 5), today=TODAY, raw_dir=None)
    assert fetcher.calls == [(date(2026, 4, 30), date(2026, 4, 30)), (date(2026, 5, 4), date(2026, 5, 5))]
    assert report.skipped == 3


def test_fully_fetched_range_makes_no_calls(conn):
    sync(conn, SampleFetcher(), date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=None)
    fetcher = SampleFetcher()
    sync(conn, fetcher, date(2026, 5, 1), date(2026, 5, 3), today=TODAY, raw_dir=None)
    assert fetcher.calls == []


def test_today_is_not_marked_done(conn):
    day = date(2026, 5, 2)
    sync(conn, SampleFetcher(), day, day, today=day, raw_dir=None)
    assert not db.is_fetched(conn, "sample", day)
    fetcher = SampleFetcher()
    sync(conn, fetcher, day, day, today=day, raw_dir=None)
    assert fetcher.calls == [(day, day)]  # fetched again, results may have changed
    assert len(db.get_races(conn, day, day)) == 4  # but no duplicates


class BrokenFetcher:
    source = "broken"

    def fetch_range(self, start, end):
        raise FetchError("run failed")


def test_failed_fetch_marks_nothing(conn):
    report = sync(conn, BrokenFetcher(), date(2026, 5, 1), date(2026, 5, 2), today=TODAY, raw_dir=None)
    assert report.failed == [date(2026, 5, 1), date(2026, 5, 2)]
    assert report.errors == ["run failed"]
    assert db.missing_dates(conn, "broken", date(2026, 5, 1), date(2026, 5, 2)) == [
        date(2026, 5, 1), date(2026, 5, 2)]


def test_contiguous_ranges():
    d = lambda n: date(2026, 5, n)
    assert contiguous_ranges([d(1), d(2), d(3), d(5), d(6), d(9)]) == [(d(1), d(3)), (d(5), d(6)), (d(9), d(9))]
    assert contiguous_ranges([]) == []
