"""The interface every data source implements. A fetcher only returns raw data."""

from __future__ import annotations

from datetime import date
from typing import Any, Protocol


class Fetcher(Protocol):
    source: str  # stored in fetch_log, e.g. "sample", "equibase"

    def fetch_day(self, day: date) -> dict[str, Any] | None:
        """Raw results for one day, or None when the source has nothing for that day."""
        ...
