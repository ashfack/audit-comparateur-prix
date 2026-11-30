"""Filtres globaux et leur réinitialisation."""

import streamlit as st

from grocery_audit.i18n import t

from grocery_audit.analysis import filter_choices
from grocery_audit.views.common import select

FILTERS = {
    "store": "labels.store",
    "month": "labels.month",
    "category": "labels.category",
    "brand_type": "labels.product_type",
}


def filters_view(data):
    def reset():
        for field in FILTERS:
            st.session_state.pop("filter_" + field, None)

    st.sidebar.header(t("ui.filters"))
    st.sidebar.button(t("ui.reset_filters"), on_click=reset)
    choices, selected = filter_choices(data), {}
    with st.sidebar:
        for field, label in FILTERS.items():

            def formatter(value, is_month=field == "month", all_label=t("filters.all")):
                if value == "ALL":
                    return all_label
                return f"{value[5:7]}/{value[:4]}" if is_month else value

            selected[field] = select(t(label), ["ALL", *choices[field]], "filter_" + field, formatter)
    return selected
