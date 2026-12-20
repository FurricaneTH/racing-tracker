"""Fetch the dates that are missing from the database, parse them and save them.

    python sync.py --start 2026-11-28 --end 2026-11-29 --source equibase   # real data (paid)
    python sync.py --start 2026-04-01 --end 2026-05-31                     # fake sample data
    python sync.py --auto --source equibase   # scheduled run: missing days of the last week
    python sync.py --auto --source equibase --mail   # ... and mail the featured races (.env)

Only dates absent from fetch_log are fetched, so re-running costs nothing.
Consecutive missing dates are fetched in one call (one paid actor run).
Raw responses are also written to raw_data/<source>/<date>.json for debugging.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import database as db
from common.parsing import parse_day
from fetcher import Fetcher, FetchError, get_fetcher

RAW_DIR = Path(__file__).resolve().parent / "raw_data"
MAX_DAYS_PER_SYNC = 31  # guard against an accidental expensive range
# --auto looks this many days back (ending yesterday). On the Sat/Sun/Mon schedule only the
# days since the last run are missing; a failed run is caught up by the next one.
AUTO_LOOKBACK_DAYS = 7


@dataclass
class SyncReport:
    fetched: list[date] = field(default_factory=list)
    empty: list[date] = field(default_factory=list)  # source had nothing (e.g. no racing)
    failed: list[date] = field(default_factory=list)  # source error: not marked, retried next run
    errors: list[str] = field(default_factory=list)
    skipped: int = 0  # already in fetch_log
    races_saved: int = 0
    free_rows_left: int | None = None  # Apify free-plan rows left, when known


def auto_range(today: date) -> tuple[date, date]:
    """The last AUTO_LOOKBACK_DAYS days, ending yesterday (today's results are not final)."""
    end = today - timedelta(days=1)
    return end - timedelta(days=AUTO_LOOKBACK_DAYS - 1), end


def contiguous_ranges(days: list[date]) -> list[tuple[date, date]]:
    """[1, 2, 3, 5, 6] -> [(1, 3), (5, 6)] (dates assumed sorted)."""
    ranges: list[tuple[date, date]] = []
    for day in days:
        if ranges and day == ranges[-1][1] + timedelta(days=1):
            ranges[-1] = (ranges[-1][0], day)
        else:
            ranges.append((day, day))
    return ranges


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

    for range_start, range_end in contiguous_ranges(todo):
        days = [range_start + timedelta(days=i) for i in range((range_end - range_start).days + 1)]
        try:
            by_day = fetcher.fetch_range(range_start, range_end)
        except FetchError as exc:
            report.failed.extend(days)
            report.errors.append(str(exc))
            continue

        for day in days:
            raw = by_day.get(day)
            if raw:
                if raw_dir is not None:
                    out = raw_dir / fetcher.source / f"{day.isoformat()}.json"
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(json.dumps(raw, indent=2, default=str))
                report.races_saved += db.save_races(conn, parse_day(raw))
                report.fetched.append(day)
            else:
                report.empty.append(day)
            if day < today:
                db.mark_fetched(conn, fetcher.source, day)
    report.free_rows_left = getattr(fetcher, "free_rows_left", None)
    return report


def mail_report(conn: sqlite3.Connection, report: SyncReport) -> None:
    """Mail the featured races of the days fetched in this run to the recipients and the sender;
    problems go to the sender only."""
    from common.watchlist import load_watchlist
    from notify import MailConfig, build_digest, build_problem_mail, send
    from ui.view import load_featured

    config = MailConfig.from_env()
    done = sorted(report.fetched + report.empty)
    if done:
        start, end = done[0], done[-1]
        # The sender gets a copy too, to see exactly what the recipients got.
        to = tuple(dict.fromkeys((*config.recipients, config.sender)))
        send(build_digest(load_featured(conn, start, end, load_watchlist()), start, end), config, to=to)
        print(f"mail sent to {len(to)} address(es) for {start}..{end}")
    if problem := build_problem_mail(report.errors, report.free_rows_left):
        send(problem, config, to=(config.sender,))
        print("problem mail sent to the sender")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--auto", action="store_true",
                        help=f"fetch missing days of the last {AUTO_LOOKBACK_DAYS} days up to yesterday")
    parser.add_argument("--source", default="sample", help="sample (free, fake) or equibase (paid)")
    parser.add_argument("--db", type=Path, default=db.DEFAULT_DB_PATH)
    parser.add_argument("--mail", action="store_true", help="mail the featured races (settings in .env)")
    args = parser.parse_args()
    if args.auto:
        if args.start or args.end:
            parser.error("--auto cannot be combined with --start/--end")
        args.start, args.end = auto_range(date.today())
    elif not (args.start and args.end):
        parser.error("give --start and --end, or --auto")
    if args.end < args.start:
        parser.error("--end is before --start")
    if (args.end - args.start).days + 1 > MAX_DAYS_PER_SYNC:
        parser.error(f"range is longer than {MAX_DAYS_PER_SYNC} days; split it")

    try:
        fetcher = get_fetcher(args.source)
    except FetchError as exc:
        sys.exit(f"error: {exc}")
    conn = db.connect(args.db)
    try:
        report = sync(conn, fetcher, args.start, args.end)
        if args.mail:
            mail_report(conn, report)
    finally:
        conn.close()
    print(f"fetched {len(report.fetched)} day(s), {report.races_saved} race(s) saved; "
          f"{len(report.empty)} day(s) without data; {report.skipped} day(s) already fetched")
    if report.free_rows_left is not None:
        print(f"Apify free-plan rows left: {report.free_rows_left}")
    if report.failed:
        print(f"FAILED {len(report.failed)} day(s), will be retried next run:", *report.errors, sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()
