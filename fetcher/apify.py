"""Real fetcher: runs the Apify actor jungle_synthesizer/equibase-us-horse-racing-scraper.

Cost (free plan, measured 2026-12-19): ~$0.20 fixed per run (start fee is charged per
MB of memory: 2048 MB -> 2000 x $0.0001) + ~$0.001 per race record. So:
- one actor run covers a whole date range; prefer weekly runs over daily ones,
- only Stakes races at MAJOR_TRACKS are requested (almost every G1/G2 runs there; fewer
  records also stretch the free plan's lifetime cap of 1000 rows for this actor),
- every run has a hard spending cap (max_total_charge_usd),
- a run that hits max_items or the free-plan row cap is treated as incomplete -> FetchError.
"""

from __future__ import annotations

import os
import re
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

# Equibase codes of the big tracks (user decision 2026-12-20). Belmont runs as BEL in the data.
MAJOR_TRACKS = ("AQU", "BEL", "SAR", "CD", "KEE", "SA", "DMR", "GP", "OP", "FG", "PRX", "MTH",
                "PIM", "LRL", "TAM")

# Added to every record on the free plan, e.g. "...you have used 15 of your 1000 free rows for
# this Actor, so this run returned 985 instead of the 1000 you requested..."
_FREE_TIER_RE = re.compile(r"used (\d+) of your (\d+) free rows.*?returned (\d+) instead", re.S)
SATURDAY = 5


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
        track_codes: tuple[str, ...] = MAJOR_TRACKS,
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
        self.track_codes = track_codes
        self.free_rows_left: int | None = None  # set after a run on the free plan

    def run_input(self, start: date, end: date) -> dict[str, Any]:
        return {
            "dateFrom": start.isoformat(),
            "dateTo": end.isoformat(),
            "dataMode": "results",
            "raceTypes": ["stakes"],
            "trackCodes": list(self.track_codes),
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

        self._check_free_tier(items)
        if not items and any((start + timedelta(days=i)).weekday() == SATURDAY
                             for i in range((end - start).days + 1)):
            # Major tracks always run stakes on Saturdays; nothing back means the source
            # (or the free-plan row cap) failed, not that there was no racing.
            raise FetchError("no races returned for a range that includes a Saturday; "
                             "the free-plan row limit may be used up")

        by_day: dict[date, RawDay] = defaultdict(list)
        for item in items:
            day = date.fromisoformat(item["race_date"])
            if start <= day <= end:
                by_day[day].append(item)
        return dict(by_day)

    def _check_free_tier(self, items: list[dict[str, Any]]) -> None:
        notice = next((i.get("free_tier_notice") for i in items if i.get("free_tier_notice")), None)
        match = _FREE_TIER_RE.search(notice or "")
        if not match:
            return
        used, total, allowed = (int(g) for g in match.groups())
        self.free_rows_left = max(total - used - len(items), 0)
        if len(items) >= allowed:
            raise FetchError(f"free-plan row limit reached ({used}/{total} used before this run); "
                             "results are cut off, a paid Apify plan is needed")
