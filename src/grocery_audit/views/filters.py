"""Filtres globaux et leur réinitialisation."""

import streamlit as st

from grocery_audit.analysis import filter_choices
from grocery_audit.views.common import select

FILTERS = {"store": "Enseigne", "month": "Mois", "category": "Catégorie", "brand_type": "Gamme"}


def filters_view(data):
    def reset():
        for field in FILTERS:
            st.session_state.pop("filter_" + field, None)

    st.sidebar.header("Périmètre")
    st.sidebar.button("Réinitialiser les filtres", on_click=reset)
    choices, selected = filter_choices(data), {}
    with st.sidebar:
        for field, label in FILTERS.items():

            def formatter(value, is_month=field == "month"):
                if value == "ALL":
                    return "Tous"
                return f"{value[5:7]}/{value[:4]}" if is_month else value

            selected[field] = select(label, ["ALL", *choices[field]], "filter_" + field, formatter)
    return selected
