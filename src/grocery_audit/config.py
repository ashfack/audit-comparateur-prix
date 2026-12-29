"""Paramètres de déploiement ; aucun fichier personnel n'est embarqué."""

import os

APP_VERSION = "2.1.0"
SCHEMA_VERSION = "4.0_GROCERY_AUDIT"
APPS_SCRIPT_URL = os.getenv(
    "APPS_SCRIPT_URL",
    "https://script.google.com/macros/s/AKfycbzW5b-K6OxRb9zbVLyUyVw2bif_9bVjvIo2KpuFttKQugJIYuWarOnb2YmL6SkNoHY6sg/exec",
)
NETWORK_TIMEOUT = 20
