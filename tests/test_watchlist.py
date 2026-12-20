from common.watchlist import DEFAULT_WATCHLIST_PATH, load_watchlist


def test_load_skips_comments_blanks_and_duplicates(tmp_path):
    p = tmp_path / "w.txt"
    p.write_text("# header\n The Puma \n\nSovereignty\nThe Puma\n", encoding="utf-8")
    assert load_watchlist(p) == ["The Puma", "Sovereignty"]


def test_missing_file_is_empty(tmp_path):
    assert load_watchlist(tmp_path / "nope.txt") == []


def test_project_watchlist_has_the_four_horses():
    assert load_watchlist(DEFAULT_WATCHLIST_PATH) == ["Golden Tempo", "Sovereignty", "The Puma", "Forever Young"]
