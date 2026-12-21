"""Turn featured races into an e-mail (plain text + HTML). Pure: no network, no database."""

from __future__ import annotations

from datetime import date
from email.message import EmailMessage
from html import escape

from filtering import ScoredRace
from ui.view import other_horses, photo_search_url, race_subtitle, race_title, range_label

LOW_FREE_ROWS = 100  # warn the owner when the Apify free-plan rows get this low


def _subject(start: date, end: date, count: int) -> str:
    when = range_label(start, end)
    return f"🏇 {count} öne çıkan yarış · {when}" if count else f"🏇 Öne çıkan yarış yok · {when}"


def _text_block(item: ScoredRace) -> str:
    race, winner = item.race, item.race.winner
    lines = [race_title(race), race_subtitle(race)]
    if item.reasons:
        lines.append("⭐ " + " · ".join(item.reasons))
    if winner:
        lines.append(f"🏆 Kazanan: {winner.horse.name}")
    if others := other_horses(race):
        lines.append(f"Diğer atlar: {others}")
    if url := photo_search_url(race):
        lines.append(f"Fotoğraflar: {url}")
    return "\n".join(lines)


def _html_block(item: ScoredRace) -> str:
    race, winner = item.race, item.race.winner
    parts = [f'<h3 style="margin:0 0 4px">{escape(race_title(race))}</h3>',
             f'<div style="color:#666">{escape(race_subtitle(race))}</div>']
    if item.reasons:
        parts.append(f"<div>⭐ {escape(' · '.join(item.reasons))}</div>")
    if winner:
        parts.append(f"<div>🏆 <b>Kazanan: {escape(winner.horse.name)}</b></div>")
    if others := other_horses(race):
        parts.append(f'<div style="color:#666">Diğer atlar: {escape(others)}</div>')
    if url := photo_search_url(race):
        parts.append(f'<div><a href="{escape(url)}">📷 Fotoğraflara bak</a></div>')
    return ('<div style="border:1px solid #ddd;border-radius:8px;padding:12px;margin:0 0 12px">'
            + "".join(parts) + "</div>")


def build_digest(featured: list[ScoredRace], start: date, end: date) -> EmailMessage:
    """Mail with the featured races of [start, end]; sender/recipient are set by send()."""
    msg = EmailMessage()
    msg["Subject"] = _subject(start, end, len(featured))
    intro = f"{range_label(start, end)} arasındaki öne çıkan yarışlar:"
    if not featured:
        msg.set_content(f"{range_label(start, end)} arasındaki yarışlar incelendi; kayda değer yarış yok.\n"
                        "(G1/G2 yarış, sürpriz kazananlı G3 veya takip edilen atların koştuğu bir yarış olmadı.)")
        return msg
    msg.set_content(intro + "\n\n" + "\n\n".join(_text_block(i) for i in featured))
    msg.add_alternative(
        f'<div style="font-family:sans-serif;max-width:600px"><p>{escape(intro)}</p>'
        + "".join(_html_block(i) for i in featured) + "</div>",
        subtype="html",
    )
    return msg


def build_problem_mail(errors: list[str], free_rows_left: int | None) -> EmailMessage | None:
    """Mail for the owner (not the digest readers) when a run failed or rows are running low."""
    lines = []
    if errors:
        lines.append("Veri çekimi başarısız oldu; eksik günler bir sonraki çekimde tekrar denenecek.")
        lines += [f"- {e}" for e in errors]
    if free_rows_left is not None and free_rows_left < LOW_FREE_ROWS:
        lines.append(f"Apify ücretsiz yarış hakkı azaldı: {free_rows_left} kaldı.")
    if not lines:
        return None
    msg = EmailMessage()
    msg["Subject"] = "⚠️ Horse Racing Tracker: dikkat"
    msg.set_content("\n".join(lines))
    return msg
