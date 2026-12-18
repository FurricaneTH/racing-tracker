from datetime import date

import pytest

from fetcher import SampleFetcher, get_fetcher


def test_sample_fetcher_returns_raw_day():
    raw = SampleFetcher().fetch_day(date(2026, 5, 2))
    assert raw["date"] == "2026-05-02"
    assert raw["tracks"][0]["track_code"] == "CD"


def test_sample_fetcher_missing_day_is_none():
    assert SampleFetcher().fetch_day(date(2026, 1, 1)) is None


def test_get_fetcher():
    assert get_fetcher("sample").source == "sample"
    with pytest.raises(ValueError):
        get_fetcher("nope")
