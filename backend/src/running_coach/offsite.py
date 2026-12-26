"""Copia dei backup cifrati fuori dal server: Object Storage di Oracle tramite una Pre-Authenticated Request (PAR).

La PAR è un URL che consente solo di scrivere oggetti in un bucket: niente SDK né credenziali dell'account.
L'URL è un segreto (chi lo ha può scrivere nel bucket): sta in un file in RUNNING_COACH_SECRETS_DIR e non va mai
nei log. I file caricati sono già cifrati con la passphrase dei backup.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

from running_coach import config

SECRET_FILE = "backup_par_url"
KEYRING_SERVICE = "garmin-running-coach-offsite"
KEYRING_USER = "par"
ATTEMPTS = 3
BACKOFF_S = (5.0, 30.0)  # attesa prima del 2° e del 3° tentativo
TIMEOUT_S = 300


class OffsiteError(Exception):
    """Errore di caricamento. Il messaggio non contiene mai l'URL."""


def par_url() -> str | None:
    return config.secret(KEYRING_SERVICE, KEYRING_USER, SECRET_FILE)


def _object_url(base: str, name: str) -> str:
    parts = urlsplit(base)
    local = parts.hostname in ("127.0.0.1", "localhost")
    if parts.scheme != "https" and not (parts.scheme == "http" and local):
        raise OffsiteError("l'URL della PAR deve iniziare con https://")
    if not base.endswith("/o/"):
        raise OffsiteError("l'URL della PAR deve essere di tipo bucket e finire con /o/")
    return base + quote(name)


def upload(path: Path, base_url: str, attempts: int = ATTEMPTS,
           backoff: tuple[float, ...] | None = None) -> int:
    """Carica il file con HTTP PUT. Restituisce i byte inviati. Riprova su errori di rete, 429 e 5xx."""
    url = _object_url(base_url, path.name)
    backoff = backoff if backoff is not None else BACKOFF_S
    data = path.read_bytes()
    last = "errore sconosciuto"
    for i in range(attempts):
        if i:
            time.sleep(backoff[min(i - 1, len(backoff) - 1)])
        req = urllib.request.Request(url, data=data, method="PUT",
                                     headers={"Content-Type": "application/octet-stream"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (schema verificato sopra)
                if 200 <= resp.status < 300:
                    return len(data)
                last = f"HTTP {resp.status}"
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                break  # 401/403/404: PAR scaduta o sbagliata, inutile riprovare
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = type(e).__name__
    raise OffsiteError(f"caricamento non riuscito ({last})")
