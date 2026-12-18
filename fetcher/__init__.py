from fetcher.base import Fetcher
from fetcher.sample import SampleFetcher

__all__ = ["Fetcher", "SampleFetcher", "get_fetcher"]


def get_fetcher(source: str) -> Fetcher:
    if source == "sample":
        return SampleFetcher()
    raise ValueError(f"unknown source: {source!r} (available: sample)")
