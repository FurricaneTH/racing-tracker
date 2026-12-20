import json
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from streamlit.testing.v1 import AppTest

import database as db
from common.parsing import parse_day
from ui.view import other_horses, photo_search_url, race_subtitle, race_title, range_label, week_range

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "ui" / "app.py")
REAL_FIXTURE = ROOT / "tests" / "fixtures" / "equibase_2026-11-28.json"


@pytest.fixture(scope="module")
def real():
    return {r.race_id: r for r in parse_day(json.loads(REAL_FIXTURE.read_text()))}


@pytest.mark.parametrize("day", [date(2026, 11, 23), date(2026, 11, 28), date(2026, 11, 29)])
def test_week_range_is_monday_to_sunday(day):
    assert week_range(day) == (date(2026, 11, 23), date(2026, 11, 29))


def test_texts(real):
    oaks = real["2026-11-28-BEL-7"]
    assert race_title(oaks) == "Jockey Club Oaks · G3"
    assert race_title(real["2026-11-28-CD-11"]) == "Ed Brown Stakes"
    assert race_subtitle(oaks) == "28 Kasım 2026 · Belmont Park"
    assert other_horses(oaks).startswith("2. Bless Her · 3. Mary Goodnight")
    assert "Paula's Choice" not in other_horses(oaks)
    assert range_label(date(2026, 11, 23), date(2026, 11, 29)) == "23 Kasım 2026 – 29 Kasım 2026"


def test_photo_link_is_a_google_images_search(real):
    url = urlparse(photo_search_url(real["2026-11-28-BEL-7"]))
    assert url.netloc == "www.google.com"
    q = parse_qs(url.query)
    assert q["tbm"] == ["isch"]
    assert "\"Paula's Choice\"" in q["q"][0]


@pytest.fixture
def real_db(tmp_path, monkeypatch):
    path = tmp_path / "ui.db"
    conn = db.connect(path)
    db.save_races(conn, parse_day(json.loads(REAL_FIXTURE.read_text())))
    conn.close()
    monkeypatch.setenv("RACING_DB", str(path))
    return path


def _markdown(at):
    return "\n".join(m.value for m in at.markdown)


def test_app_shows_only_featured_and_no_betting_details(real_db):
    at = AppTest.from_file(APP).run()
    assert not at.exception
    text = _markdown(at)
    assert "Jockey Club Oaks · G3" in text
    assert "Kazanan: Paula's Choice" in text
    assert "Fotoğraflara bak" in text
    assert "Seabiscuit Handicap · G2" in text   # G2: always shown
    assert "Long Island" not in text            # G3 without a surprise
    assert "Ed Brown" not in text               # ungraded
    for banned in ("Jokey", "Antrenör", "Ganyan", "Oran", "$"):
        assert banned not in text, banned


def test_app_watchlist_section(real_db, tmp_path, monkeypatch):
    wl = tmp_path / "watchlist.txt"
    wl.write_text("# comment\nPaula's Choice\n\nNobody Here\n")
    monkeypatch.setenv("RACING_WATCHLIST", str(wl))
    at = AppTest.from_file(APP).run()
    assert not at.exception
    text = _markdown(at)
    assert "Takip ettiğim atlar" in "\n".join(h.value for h in at.subheader)
    assert "**Paula's Choice** · Son yarış: Jockey Club Oaks · G3 · 28 Kasım 2026 · Belmont Park · 1." in text
    assert "**Nobody Here** · Henüz yarış verisi yok." in text


def test_app_watched_loser_is_shown(real_db, tmp_path, monkeypatch):
    wl = tmp_path / "watchlist.txt"
    wl.write_text("Mary Goodnight\n")   # 3rd in the Jockey Club Oaks
    monkeypatch.setenv("RACING_WATCHLIST", str(wl))
    at = AppTest.from_file(APP).run()
    assert "Takip ettiğin at" in _markdown(at)


def test_app_day_without_races(real_db):
    at = AppTest.from_file(APP).run()
    at.radio[0].set_value("Gün").run()
    at.date_input[0].set_value(date(2026, 11, 27)).run()
    assert not at.exception
    assert any("öne çıkan yarış yok" in i.value for i in at.info)


def test_app_empty_database(tmp_path, monkeypatch):
    monkeypatch.setenv("RACING_DB", str(tmp_path / "empty.db"))
    at = AppTest.from_file(APP).run()
    assert not at.exception
    assert any("Henüz veri yok" in w.value for w in at.warning)
