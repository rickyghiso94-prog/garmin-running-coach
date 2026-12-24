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

# Passphrase del backup cifrato, anch'essa in Gestione credenziali (l'utente ne tiene una copia altrove).
BACKUP_KEYRING_SERVICE = "garmin-running-coach-backup"
BACKUP_KEYRING_USER = "backup"


def secret(service: str, user: str, file_name: str) -> str | None:
    """Legge un segreto: prima da Gestione credenziali (PC), poi da un file in RUNNING_COACH_SECRETS_DIR (server).

    Sul server (Docker) i segreti sono file leggibili solo dal servizio, montati in /run/secrets; mai variabili
    d'ambiente, che finiscono facilmente nei log e in `docker inspect`.
    """
    try:
        import keyring
        from keyring.errors import KeyringError

        try:
            value = keyring.get_password(service, user)
        except KeyringError:
            value = None
    except ImportError:  # pragma: no cover
        value = None
    if value:
        return value
    folder = os.environ.get("RUNNING_COACH_SECRETS_DIR")
    if folder:
        path = Path(folder) / file_name
        if path.is_file():
            return path.read_text(encoding="utf-8").strip() or None
    return None


def require_login() -> bool:
    """Login obbligatorio quando l'app è raggiungibile da altri dispositivi (server della fase 4)."""
    return os.environ.get("RUNNING_COACH_REQUIRE_LOGIN", "").lower() in ("1", "true", "yes")


def backup_dir() -> Path:
    """Destinazione dei backup CIFRATI: OneDrive (scelta dell'utente, 2026-12-24).

    Si può cambiare con RUNNING_COACH_BACKUP_DIR. Nel cloud finiscono solo file cifrati.
    """
    override = os.environ.get("RUNNING_COACH_BACKUP_DIR")
    if override:
        return Path(override)
    onedrive = os.environ.get("OneDriveCommercial") or os.environ.get("OneDrive")
    base = Path(onedrive) if onedrive else Path.home() / "Backup"
    return base / "Backup" / "running-coach"
