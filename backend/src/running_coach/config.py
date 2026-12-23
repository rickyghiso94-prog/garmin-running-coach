"""Percorsi e impostazioni. I dati personali vivono FUORI dal repository e da OneDrive."""

import os
from pathlib import Path


def data_dir() -> Path:
    """Cartella dei dati operativi (database, FIT, JSON grezzi).

    Si può cambiare con la variabile d'ambiente RUNNING_COACH_DATA_DIR (utile nei test).
    """
    override = os.environ.get("RUNNING_COACH_DATA_DIR")
    if override:
        return Path(override)
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "garmin-running-coach" / "data"


def database_url() -> str:
    return f"sqlite:///{data_dir() / 'running_coach.db'}"


# Nome con cui la chiave Garmin è salvata in Gestione credenziali di Windows.
KEYRING_SERVICE = "garmin-personal-api"
KEYRING_USER = "garmin"
