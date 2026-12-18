"""Fake fetcher: reads sample_data/<date>.json. Free; used until the Apify token exists."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"


class SampleFetcher:
    source = "sample"

    def __init__(self, sample_dir: Path = SAMPLE_DIR) -> None:
        self.sample_dir = Path(sample_dir)
        self.calls: list[date] = []  # lets tests check that no extra "paid" calls happen

    def fetch_day(self, day: date) -> dict[str, Any] | None:
        self.calls.append(day)
        path = self.sample_dir / f"{day.isoformat()}.json"
        if not path.exists():
            return None
        return json.loads(path.read_text())
