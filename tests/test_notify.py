import json
from datetime import date
from pathlib import Path

import pytest

import database as db
from common.parsing import parse_day
from filtering import filter_races
from notify import MailConfig, MailError, build_digest, build_problem_mail, send
from sync import SyncReport, mail_report

ROOT = Path(__file__).resolve().parent.parent
REAL_FIXTURE = ROOT / "tests" / "fixtures" / "equibase_2026-11-28.json"
DAY = date(2026, 11, 28)
CONFIG = MailConfig("me@example.com", "app-password", ("sister@example.com",))


@pytest.fixture(scope="module")
def featured():
    return filter_races(parse_day(json.loads(REAL_FIXTURE.read_text())), lambda h: [])


def _plain(msg):
    return msg.get_body(("plain",)).get_content()


def test_digest_lists_featured_races_without_betting_details(featured):
    msg = build_digest(featured, DAY, DAY)
    assert msg["Subject"] == f"🏇 {len(featured)} öne çıkan yarış · 28 Kasım 2026"
    text, html = _plain(msg), msg.get_body(("html",)).get_content()
    assert "Jockey Club Oaks · G3" in text and "🏆 Kazanan: Paula's Choice" in text
    assert "Paula&#x27;s Choice" in html and "Fotoğraflara bak" in html
    assert "Ed Brown" not in text  # ungraded: not featured
    for banned in ("Jokey", "Antrenör", "Ganyan", "Oran", "$"):
        assert banned not in text, banned


def test_empty_digest_says_so():
    msg = build_digest([], DAY, date(2026, 11, 29))
    assert msg["Subject"].startswith("🏇 Öne çıkan yarış yok")
    assert "incelendi; kayda değer yarış yok" in _plain(msg)


def test_problem_mail_only_when_needed():
    assert build_problem_mail([], 500) is None
    assert build_problem_mail([], None) is None
    assert "boom" in _plain(build_problem_mail(["boom"], None))
    assert "50 kaldı" in _plain(build_problem_mail([], 50))


def test_config_from_env(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    monkeypatch.setenv("MAIL_FROM", "me@example.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setenv("MAIL_TO", "a@example.com, b@example.com")
    config = MailConfig.from_env()
    assert config.password == "abcdefghijklmnop"
    assert config.recipients == ("a@example.com", "b@example.com")


def test_config_missing_values(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: False)
    for key in ("MAIL_FROM", "GMAIL_APP_PASSWORD", "MAIL_TO"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(MailError, match="MAIL_FROM, GMAIL_APP_PASSWORD, MAIL_TO"):
        MailConfig.from_env()


class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, user, password):
        self.user = user

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def test_send_sets_addresses(featured):
    FakeSMTP.sent.clear()
    send(build_digest(featured, DAY, DAY), CONFIG, smtp_factory=FakeSMTP)
    msg = FakeSMTP.sent[-1]
    assert msg["From"] == "me@example.com" and msg["To"] == "sister@example.com"
    send(build_digest([], DAY, DAY), CONFIG, to=("me@example.com",), smtp_factory=FakeSMTP)
    assert FakeSMTP.sent[-1]["To"] == "me@example.com"


def test_send_failure_becomes_mail_error():
    class Broken(FakeSMTP):
        def login(self, user, password):
            raise OSError("no network")
    with pytest.raises(MailError, match="no network"):
        send(build_digest([], DAY, DAY), CONFIG, smtp_factory=Broken)


def test_mail_report_digest_to_recipients_and_sender_problems_to_sender(monkeypatch):
    sent = []
    monkeypatch.setattr("notify.MailConfig.from_env", classmethod(lambda cls: CONFIG))
    monkeypatch.setattr("notify.send", lambda msg, config, to=None: sent.append((msg["Subject"], to)))
    monkeypatch.setattr("common.watchlist.load_watchlist", lambda *a: [])
    conn = db.connect(":memory:")
    db.save_races(conn, parse_day(json.loads(REAL_FIXTURE.read_text())))

    mail_report(conn, SyncReport(fetched=[DAY], empty=[date(2026, 11, 27)]))
    assert len(sent) == 1
    subject, to = sent[0]
    assert subject.endswith("öne çıkan yarış · 27 Kasım 2026 – 28 Kasım 2026")
    assert to == (*CONFIG.recipients, CONFIG.sender)

    sent.clear()
    mail_report(conn, SyncReport(failed=[DAY], errors=["boom"]))
    assert sent == [("⚠️ Horse Racing Tracker: dikkat", ("me@example.com",))]
