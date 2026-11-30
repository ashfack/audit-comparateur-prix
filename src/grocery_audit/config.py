"""Paramètres de déploiement ; aucun fichier personnel n'est embarqué."""

import os

APP_VERSION = "2.0.0"
SCHEMA_VERSION = "3.3_STRICT_AUDIT_MASTER"
APPS_SCRIPT_URL = os.getenv(
    "APPS_SCRIPT_URL",
    "https://script.google.com/macros/s/AKfycbxFgKjZtwN2Lp8x6AkK1J1w_RHrJwVp9i3C0JDQco_bCPFkdhoeNMLmtf_1Lv5adqdeow/exec",
)
NETWORK_TIMEOUT = 20
