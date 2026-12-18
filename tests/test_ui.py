import json
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import database as db
from common.parsing import parse_day
from ui.view import money, race_title, results_rows, week_range

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "ui" / "app.py")


@pytest.mark.parametrize("day", [date(2026, 4, 27), date(2026, 5, 2), date(2026, 5, 3)])
def test_week_range_is_monday_to_sunday(day):
    assert week_range(day) == (date(2026, 4, 27), date(2026, 5, 3))


def test_formatting():
    assert money(18.4) == "$18.40"
    assert money(None) == "—"
    races = {r.race_id: r for r in parse_day(json.loads((ROOT / "sample_data" / "2026-05-02.json").read_text()))}
    assert race_title(races["2026-05-02-CD-12"]) == "Kentucky Derby · G1"
    assert race_title(races["2026-05-02-CD-3"]) == "Race 3 · Claiming"
    rows = results_rows(races["2026-05-02-CD-12"])
    assert rows[0]["At"] == "Copper Lantern" and rows[0]["Ganyan"] == "$18.40"
    assert rows[1]["Ganyan"] == "" and rows[1]["Oran"] == "3.5-1"


@pytest.fixture
def sample_db(tmp_path, monkeypatch):
    path = tmp_path / "ui.db"
    conn = db.connect(path)
    for f in (ROOT / "sample_data").glob("*.json"):
        db.save_races(conn, parse_day(json.loads(f.read_text())))
    conn.close()
    monkeypatch.setenv("RACING_DB", str(path))
    return path


def _markdown(at):
    return "\n".join(m.value for m in at.markdown)


def test_app_default_week_shows_only_featured(sample_db):
    at = AppTest.from_file(APP).run()
    assert not at.exception
    text = _markdown(at)
    assert "Kentucky Derby · G1" in text
    assert "Turf Classic Stakes · G1" in text
    assert "Claiming" not in text
    assert [m.value for m in at.metric][:3] == ["7", "2", "5"]


def test_app_show_hidden_toggle(sample_db):
    at = AppTest.from_file(APP).run()
    at.toggle[0].set_value(True).run()
    assert not at.exception
    assert "Race 3 · Claiming" in _markdown(at)


def test_app_single_day_without_featured(sample_db):
    at = AppTest.from_file(APP).run()
    at.radio[0].set_value("Gün").run()
    at.date_input[0].set_value(date(2026, 5, 3)).run()
    assert not at.exception
    assert any("tasarıma değer yarış çıkmadı" in i.value for i in at.info)


def test_app_empty_database(tmp_path, monkeypatch):
    monkeypatch.setenv("RACING_DB", str(tmp_path / "empty.db"))
    at = AppTest.from_file(APP).run()
    assert not at.exception
    assert any("Veritabanı boş" in w.value for w in at.warning)
