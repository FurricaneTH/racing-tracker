"""Streamlit page:  streamlit run ui/app.py --server.address localhost"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # project root, for imports

import streamlit as st

import database as db
from filtering import ScoredRace
from ui.view import (load_featured, other_horses, photo_search_url, race_subtitle, race_title,
                     range_label, week_range)

DB_PATH = Path(os.environ.get("RACING_DB", db.DEFAULT_DB_PATH))

st.set_page_config(page_title="Horse Racing Tracker", page_icon="🏇", layout="centered")


def render_race(item: ScoredRace) -> None:
    race, winner = item.race, item.race.winner
    with st.container(border=True):
        st.markdown(f"#### {race_title(race)}")
        st.caption(race_subtitle(race))
        if item.reasons:
            st.markdown("⭐ " + " · ".join(item.reasons))
        if winner:
            st.markdown(f"🏆 **Kazanan: {winner.horse.name}**")
        if others := other_horses(race):
            st.caption(f"Diğer atlar: {others}")
        if url := photo_search_url(race):
            st.markdown(f"[📷 Fotoğraflara bak]({url})")


conn = db.connect(DB_PATH)
try:
    bounds = db.get_date_bounds(conn)

    st.title("🏇 Öne çıkan yarışlar")

    with st.sidebar:
        mode = st.radio("Aralık", ["Hafta", "Gün"], horizontal=True)
        day = st.date_input("Tarih", value=bounds[1] if bounds else date.today(), format="DD.MM.YYYY")

    if bounds is None:
        st.warning("Henüz veri yok. Önce veri çek:  `python sync.py --source equibase --start ... --end ...`")
        st.stop()

    start, end = week_range(day) if mode == "Hafta" else (day, day)
    st.caption(range_label(start, end))

    featured = load_featured(conn, start, end)
    if not featured:
        st.info("Bu tarihlerde öne çıkan yarış yok.")
    for item in featured:
        render_race(item)
finally:
    conn.close()
