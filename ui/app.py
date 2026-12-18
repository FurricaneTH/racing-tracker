"""Streamlit page:  streamlit run ui/app.py"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # project root, for imports

import streamlit as st

import database as db
from filtering import ScoredRace
from ui.view import load_scored, money, race_subtitle, race_title, results_rows, week_range

DB_PATH = Path(os.environ.get("RACING_DB", db.DEFAULT_DB_PATH))

st.set_page_config(page_title="Horse Racing Tracker", page_icon="🏇", layout="wide")


def render_race(item: ScoredRace, *, muted: bool = False) -> None:
    race, winner = item.race, item.race.winner
    with st.container(border=True):
        left, right = st.columns([5, 1])
        with left:
            st.markdown(f"#### {'' if muted else '🏆 '}{race_title(race)}")
            st.caption(race_subtitle(race))
            if winner:
                st.markdown(
                    f"**Kazanan:** {winner.horse.name} &nbsp;·&nbsp; "
                    f"**Jokey:** {winner.jockey or '—'} &nbsp;·&nbsp; "
                    f"**Antrenör:** {winner.trainer or '—'} &nbsp;·&nbsp; "
                    f"**Ganyan:** {money(winner.win_payout)}"
                )
            st.markdown(" ".join(f"`{reason}`" for reason in item.reasons))
        with right:
            st.metric("Puan", item.score)
        if race.results:
            with st.expander("Tüm sonuçlar"):
                st.dataframe(results_rows(race), hide_index=True, width="stretch")


conn = db.connect(DB_PATH)
try:
    bounds = db.get_date_bounds(conn)

    st.title("🏇 Horse Racing Tracker")
    st.caption("Tişört tasarımına değer yarışlar: G1'ler, büyük organizasyonlar ve hikâyesi olan yarışlar.")

    with st.sidebar:
        st.header("Tarih")
        mode = st.radio("Aralık", ["Hafta", "Gün"], horizontal=True)
        default_day = bounds[1] if bounds else date.today()
        day = st.date_input("Tarih", value=default_day, format="DD.MM.YYYY")
        show_hidden = st.toggle("Gizlenenleri de göster", value=False)
        if bounds:
            st.caption(f"Veritabanında veri: {bounds[0]:%d.%m.%Y} – {bounds[1]:%d.%m.%Y}")

    start, end = week_range(day) if mode == "Hafta" else (day, day)

    if bounds is None:
        st.warning("Veritabanı boş. Önce veri çek:  `python sync.py --start 2026-04-01 --end 2026-05-31`")
        st.stop()

    shown, hidden = load_scored(conn, start, end)
    label = f"{start:%d.%m.%Y}" if start == end else f"{start:%d.%m.%Y} – {end:%d.%m.%Y}"
    st.subheader(label)

    c1, c2, c3 = st.columns(3)
    c1.metric("Taranan yarış", len(shown) + len(hidden))
    c2.metric("Öne çıkan", len(shown))
    c3.metric("Gizlenen", len(hidden))

    if not shown and not hidden:
        st.info("Bu aralıkta kayıtlı yarış yok.")
    elif not shown:
        st.info("Bu aralıkta tasarıma değer yarış çıkmadı.")
    for item in shown:
        render_race(item)

    if show_hidden and hidden:
        st.divider()
        st.markdown("##### Gizlenenler")
        for item in hidden:
            render_race(item, muted=True)

    st.divider()
    st.markdown("##### Yaklaşan büyük yarışlar")
    st.caption("Kayıt (entry) verisi bağlanınca burada görünecek.")
finally:
    conn.close()
