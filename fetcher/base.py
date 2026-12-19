"""The interface every data source implements. A fetcher only returns raw data."""

from __future__ import annotations

from datetime import date
from typing import Any, Protocol

RawDay = list[dict[str, Any]]  # raw race records of one day


class FetchError(RuntimeError):
    """The source failed (or the answer may be incomplete). Nothing should be marked as fetched."""


class Fetcher(Protocol):
    source: str  # stored in fetch_log, e.g. "sample", "equibase"

    def fetch_range(self, start: date, end: date) -> dict[date, RawDay]:
        """Raw records per day for [start, end]. A day missing from the result had no data
        (e.g. no racing). Raises FetchError when the source failed."""
        ...
