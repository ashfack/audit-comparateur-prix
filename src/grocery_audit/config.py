"""Paramètres de déploiement ; aucun fichier personnel n'est embarqué."""

import os

APP_VERSION = "2.1.0"
SCHEMA_VERSION = "4.0_GROCERY_AUDIT"
APPS_SCRIPT_URL = os.getenv(
    "APPS_SCRIPT_URL",
    "https://script.google.com/macros/s/AKfycbylnR2q0o5PBE0C9H9-NjEoaY0egy5i8lISLRNn0bom5gmpgR5rjA59XAFtlXAUfKPV7A/exec",
)
NETWORK_TIMEOUT = 20
