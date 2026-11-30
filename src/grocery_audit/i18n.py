"""Traductions de l’interface et modèles de messages."""

import json
from functools import lru_cache
from pathlib import Path

import streamlit as st


@lru_cache(maxsize=2)
def catalog(language):
    return json.loads((Path(__file__).with_name("translations") / f"{language}.json").read_text())


def translate(message_key, language="fr", **values):
    return catalog(language).get(message_key, message_key).format(**values)


def t(message_key, **values):
    return translate(message_key, st.session_state.get("language", "fr"), **values)


def render_message(template, params):
    """Formate un diagnostic à la langue choisie, y compris son chemin."""
    values = dict(params)
    if "path" in values and st.session_state.get("language", "fr") == "en":
        import re

        path = str(values["path"])
        path = re.sub(r"^Ticket (.+?), ligne (.+)$", r"Receipt \1, line \2", path)
        path = re.sub(r"^Ticket (.+)$", r"Receipt \1", path)
        for fr, en in {
            ".facteur catalogue": ".catalogue factor",
            ".quantité totale": ".total quantity",
            ".remise": ".discount",
            ".prix brut": ".gross price",
            ".brut": ".gross",
            ".fidélité": ".loyalty",
            ".prix normalisé": ".unit price",
        }.items():
            path = path.replace(fr, en)
        values["path"] = path
    return t(template, **values)
