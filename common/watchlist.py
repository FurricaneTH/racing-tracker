"""The user's watchlist: one horse name per line in watchlist.txt."""

from __future__ import annotations

from pathlib import Path

DEFAULT_WATCHLIST_PATH = Path(__file__).resolve().parent.parent / "watchlist.txt"


def load_watchlist(path: Path | str = DEFAULT_WATCHLIST_PATH) -> list[str]:
    """Horse names in file order; blank lines and '#' comments are skipped. Missing file -> []."""
    path = Path(path)
    if not path.exists():
        return []
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and line not in names:
            names.append(line)
    return names
