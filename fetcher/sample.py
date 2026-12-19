"""Fake fetcher: reads sample_data/<date>.json. Free; used for tests and offline work."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from fetcher.base import RawDay

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


class SampleFetcher:
    source = "sample"

    def __init__(self, sample_dir: Path = SAMPLE_DIR) -> None:
        self.sample_dir = Path(sample_dir)
        self.calls: list[tuple[date, date]] = []  # lets tests check that no extra "paid" calls happen

    def fetch_range(self, start: date, end: date) -> dict[date, RawDay]:
        self.calls.append((start, end))
        out: dict[date, RawDay] = {}
        day = start
        while day <= end:
            path = self.sample_dir / f"{day.isoformat()}.json"
            if path.exists():
                out[day] = json.loads(path.read_text())
            day += timedelta(days=1)
        return out
