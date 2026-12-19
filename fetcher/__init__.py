from fetcher.base import Fetcher, FetchError, RawDay
from fetcher.sample import SampleFetcher

__all__ = ["Fetcher", "FetchError", "RawDay", "SampleFetcher", "get_fetcher"]


def get_fetcher(source: str) -> Fetcher:
    if source == "sample":
        return SampleFetcher()
    if source == "equibase":
        from fetcher.apify import ApifyFetcher

        return ApifyFetcher()
    raise ValueError(f"unknown source: {source!r} (available: sample, equibase)")
