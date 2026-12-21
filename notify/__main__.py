"""Preview or test-send the digest for dates already in the database (no Apify call).

    python -m notify --start 2026-11-23 --end 2026-11-29             # print the mail text
    python -m notify --start 2026-11-23 --end 2026-11-29 --send-to-me  # send it to MAIL_FROM only
    python -m notify --start 2026-11-23 --end 2026-11-29 --send        # send it to MAIL_TO and a copy to MAIL_FROM
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import database as db
from common.watchlist import load_watchlist
from notify import MailConfig, build_digest, send
from ui.view import load_featured


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--db", type=Path, default=db.DEFAULT_DB_PATH)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--send-to-me", action="store_true", help="send to MAIL_FROM instead of printing")
    target.add_argument("--send", action="store_true", help="send to MAIL_TO (and a copy to MAIL_FROM) instead of printing")
    args = parser.parse_args()

    conn = db.connect(args.db)
    try:
        msg = build_digest(load_featured(conn, args.start, args.end, load_watchlist()), args.start, args.end)
    finally:
        conn.close()
    if args.send_to_me or args.send:
        config = MailConfig.from_env()
        send(msg, config, to=(config.sender,) if args.send_to_me
             else tuple(dict.fromkeys((*config.recipients, config.sender))))
        print("sent to", "MAIL_FROM" if args.send_to_me else f"MAIL_TO ({len(config.recipients)} address(es)) + MAIL_FROM")
    else:
        print("Subject:", msg["Subject"], "\n")
        body = msg.get_body(("plain",))
        print(body.get_content())


if __name__ == "__main__":
    main()
