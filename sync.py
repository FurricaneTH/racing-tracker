"""Fetch the dates that are missing from the database, parse them and save them.

    python sync.py --start 2026-04-01 --end 2026-05-31            # sample data
    python sync.py --start 2026-05-02 --end 2026-05-02 --source sample

Only dates absent from fetch_log are fetched, so re-running costs nothing.
Raw responses are also written to raw_data/<source>/<date>.json for debugging.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import database as db
from common.parsing import parse_day
from fetcher import Fetcher, get_fetcher

RAW_DIR = Path(__file__).resolve().parent / "raw_data"


@dataclass
class SyncReport:
    fetched: list[date] = field(default_factory=list)
    empty: list[date] = field(default_factory=list)  # source had nothing (e.g. no racing)
    skipped: int = 0  # already in fetch_log
    races_saved: int = 0


def sync(
    conn: sqlite3.Connection,
    fetcher: Fetcher,
    start: date,
    end: date,
    *,
    today: date | None = None,
    raw_dir: Path | None = RAW_DIR,
) -> SyncReport:
    """Fetch and store every not-yet-fetched date in [start, end].

    Dates from `today` onward are fetched but not marked as done, because their
    results may still be incomplete; the next run fetches them again.
    """
    today = today or date.today()
    report = SyncReport()
    todo = db.missing_dates(conn, fetcher.source, start, end)
    report.skipped = (end - start).days + 1 - len(todo)

    for day in todo:
        raw = fetcher.fetch_day(day)
        if raw is None:
            report.empty.append(day)
        else:
            if raw_dir is not None:
                out = raw_dir / fetcher.source / f"{day.isoformat()}.json"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(raw, indent=2))
            report.races_saved += db.save_races(conn, parse_day(raw))
            report.fetched.append(day)
        if day < today:
            db.mark_fetched(conn, fetcher.source, day)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--source", default="sample")
    parser.add_argument("--db", type=Path, default=db.DEFAULT_DB_PATH)
    args = parser.parse_args()
    if args.end < args.start:
        parser.error("--end is before --start")

    conn = db.connect(args.db)
    report = sync(conn, get_fetcher(args.source), args.start, args.end)
    conn.close()
    print(f"fetched {len(report.fetched)} day(s), {report.races_saved} race(s) saved; "
          f"{len(report.empty)} day(s) without data; {report.skipped} day(s) already fetched")


if __name__ == "__main__":
    main()
