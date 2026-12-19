from datetime import date
from decimal import Decimal

import pytest

from fetcher import FetchError, SampleFetcher, get_fetcher
from fetcher.apify import ACTOR_ID, ApifyFetcher


def test_sample_fetcher_returns_days_with_data():
    out = SampleFetcher().fetch_range(date(2026, 5, 1), date(2026, 5, 3))
    assert sorted(out) == [date(2026, 5, 2), date(2026, 5, 3)]
    assert out[date(2026, 5, 2)][0]["track_code"] == "CD"


def test_get_fetcher():
    assert get_fetcher("sample").source == "sample"
    with pytest.raises(ValueError):
        get_fetcher("nope")


# --- ApifyFetcher with a fake client (no network, no cost) ----------------------

class FakeClient:
    def __init__(self, status="SUCCEEDED", items=(), raise_on_call=None):
        self.status, self.items, self.raise_on_call = status, list(items), raise_on_call
        self.calls = []

    def actor(self, actor_id):
        client = self

        class _Actor:
            def call(self, **kwargs):
                client.calls.append((actor_id, kwargs))
                if client.raise_on_call:
                    raise client.raise_on_call
                return {"id": "run1", "status": client.status, "defaultDatasetId": "ds1"}

        return _Actor()

    def dataset(self, dataset_id):
        client = self

        class _Dataset:
            def iterate_items(self):
                return iter(client.items)

        return _Dataset()


def _item(day, number=1):
    return {"race_date": day, "race_number": number}


def test_apify_fetcher_groups_by_day_and_sends_safe_input():
    client = FakeClient(items=[_item("2026-11-28", 1), _item("2026-11-28", 2), _item("2026-11-29")])
    fetcher = ApifyFetcher(client, max_items=50, max_charge_usd=Decimal("0.25"))
    out = fetcher.fetch_range(date(2026, 11, 28), date(2026, 11, 30))
    assert {d: len(v) for d, v in out.items()} == {date(2026, 11, 28): 2, date(2026, 11, 29): 1}

    actor_id, kwargs = client.calls[0]
    assert actor_id == ACTOR_ID
    assert kwargs["run_input"] == {
        "dateFrom": "2026-11-28", "dateTo": "2026-11-30", "dataMode": "results",
        "raceTypes": ["stakes"], "maxItems": 50,
    }
    assert kwargs["max_total_charge_usd"] == Decimal("0.25")
    assert kwargs["max_items"] == 50
    assert kwargs["memory_mbytes"] == 2048  # start fee depends on memory; keep it fixed


def test_apify_fetcher_failed_run_raises():
    with pytest.raises(FetchError, match="FAILED"):
        ApifyFetcher(FakeClient(status="FAILED")).fetch_range(date(2026, 11, 28), date(2026, 11, 28))


def test_apify_fetcher_call_exception_raises_fetch_error():
    client = FakeClient(raise_on_call=ConnectionError("boom"))
    with pytest.raises(FetchError, match="boom"):
        ApifyFetcher(client).fetch_range(date(2026, 11, 28), date(2026, 11, 28))


def test_apify_fetcher_hitting_max_items_raises():
    client = FakeClient(items=[_item("2026-11-28", n) for n in range(3)])
    with pytest.raises(FetchError, match="incomplete"):
        ApifyFetcher(client, max_items=3).fetch_range(date(2026, 11, 28), date(2026, 11, 28))


def test_apify_fetcher_needs_token(monkeypatch):
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    with pytest.raises(FetchError, match="APIFY_TOKEN"):
        ApifyFetcher()
