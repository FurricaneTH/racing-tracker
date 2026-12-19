"""Real fetcher: runs the Apify actor jungle_synthesizer/equibase-us-horse-racing-scraper.

Cost (free plan, measured 2026-12-19): ~$0.20 fixed per run (start fee is charged per
MB of memory: 2048 MB -> 2000 x $0.0001) + ~$0.001 per race record. So:
- one actor run covers a whole date range; prefer weekly runs over daily ones,
- only Stakes races are requested (the UI never shows the rest),
- every run has a hard spending cap (max_total_charge_usd),
- a run that hits max_items is treated as possibly incomplete -> FetchError.
"""

from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from fetcher.base import FetchError, RawDay

ACTOR_ID = "jungle_synthesizer/equibase-us-horse-racing-scraper"
DEFAULT_MAX_ITEMS = 1000
DEFAULT_MAX_CHARGE_USD = Decimal("1.00")
# Actor allows 1024-4096 MB; a 2-day run peaked at ~1.24 GB, so 1024 MB risks crashing.
MEMORY_MB = 2048


def _as_dict(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    return obj.model_dump(by_alias=True)  # apify-client returns pydantic models


class ApifyFetcher:
    source = "equibase"

    def __init__(
        self,
        client: Any = None,
        *,
        token: str | None = None,
        max_items: int = DEFAULT_MAX_ITEMS,
        max_charge_usd: Decimal = DEFAULT_MAX_CHARGE_USD,
    ) -> None:
        if client is None:
            from apify_client import ApifyClient
            from dotenv import load_dotenv

            load_dotenv()
            token = token or os.environ.get("APIFY_TOKEN")
            if not token:
                raise FetchError("APIFY_TOKEN is not set (put it in .env)")
            client = ApifyClient(token)
        self.client = client
        self.max_items = max_items
        self.max_charge_usd = max_charge_usd

    def run_input(self, start: date, end: date) -> dict[str, Any]:
        return {
            "dateFrom": start.isoformat(),
            "dateTo": end.isoformat(),
            "dataMode": "results",
            "raceTypes": ["stakes"],
            "maxItems": self.max_items,
        }

    def fetch_range(self, start: date, end: date) -> dict[date, RawDay]:
        try:
            run = _as_dict(
                self.client.actor(ACTOR_ID).call(
                    run_input=self.run_input(start, end),
                    max_items=self.max_items,
                    max_total_charge_usd=self.max_charge_usd,
                    memory_mbytes=MEMORY_MB,
                    run_timeout=timedelta(minutes=30),
                    logger=None,
                )
            )
        except Exception as exc:  # network, auth, quota ...
            raise FetchError(f"Apify call failed: {exc}") from exc

        status = run.get("status")
        if status != "SUCCEEDED":
            raise FetchError(f"Apify run {run.get('id')} ended with status {status!r}")

        items = list(self.client.dataset(run["defaultDatasetId"]).iterate_items())
        if len(items) >= self.max_items:
            raise FetchError(
                f"got {len(items)} records = max_items; the range may be incomplete, use a shorter range"
            )

        by_day: dict[date, RawDay] = defaultdict(list)
        for item in items:
            day = date.fromisoformat(item["race_date"])
            if start <= day <= end:
                by_day[day].append(item)
        return dict(by_day)
