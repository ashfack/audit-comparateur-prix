"""Chargement du style visuel commun, indépendant des vues métier."""

from pathlib import Path

import streamlit as st


def apply_style():
    st.html(Path(__file__).with_name("style.css"))
