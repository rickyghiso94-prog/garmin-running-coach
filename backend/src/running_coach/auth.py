"""Login a utente singolo per l'app online (fase 4). Solo libreria standard.

- Password: scrypt (n=2^15, r=8, p=1) con sale casuale; si imposta da riga di comando, mai via web.
- Sessione: cookie HttpOnly, SameSite=Strict, Secure sul server, firmato con HMAC-SHA256; scade dopo 30 giorni.
  Cambiare la password rigenera il segreto e chiude tutte le sessioni aperte.
- Tentativi errati: dopo 5 errori in 15 minuti il login si blocca per 15 minuti.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import deque
from typing import Any

from sqlalchemy.orm import Session

from running_coach import settings_store

COOKIE = "rc_session"
SESSION_S = 30 * 24 * 3600
MIN_PASSWORD_LEN = 12
MAX_FAILS = 5
LOCK_S = 15 * 60
_SCRYPT = {"n": 2**15, "r": 8, "p": 1}
SETTING_KEY = "auth"


def _hash(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=128 * 1024 * 1024, dklen=32)


def set_password(session: Session, password: str) -> None:
    if len(password) < MIN_PASSWORD_LEN:
        raise ValueError(f"La password deve avere almeno {MIN_PASSWORD_LEN} caratteri.")
    salt = os.urandom(16)
    settings_store.put(session, SETTING_KEY, {
        **_SCRYPT, "salt": salt.hex(), "hash": _hash(password, salt, **_SCRYPT).hex(),
        "secret": secrets.token_hex(32), "set_at": int(time.time()),
    })
    session.commit()
    _cache.clear()


def record(session: Session) -> dict[str, Any] | None:
    return settings_store.get(session, SETTING_KEY)


def verify_password(rec: dict[str, Any] | None, password: str) -> bool:
    if not rec:
        return False
    got = _hash(password, bytes.fromhex(rec["salt"]), rec["n"], rec["r"], rec["p"])
    return hmac.compare_digest(got, bytes.fromhex(rec["hash"]))


def make_token(secret_hex: str, now: float | None = None) -> str:
    exp = int((now or time.time()) + SESSION_S)
    sig = hmac.new(bytes.fromhex(secret_hex), str(exp).encode(), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def check_token(secret_hex: str | None, token: str | None, now: float | None = None) -> bool:
    if not secret_hex or not token or "." not in token:
        return False
    exp_s, sig = token.split(".", 1)
    if not exp_s.isdigit() or int(exp_s) < (now or time.time()):
        return False
    expected = hmac.new(bytes.fromhex(secret_hex), exp_s.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


# Il segreto si rilegge dal DB al massimo ogni 30 s: un cambio di password da riga di comando vale subito o quasi.
_cache: dict[str, tuple[float, str | None]] = {}


def cached_secret(session_factory) -> str | None:
    hit = _cache.get("secret")
    if hit and time.monotonic() - hit[0] < 30:
        return hit[1]
    with session_factory() as s:
        rec = record(s)
    value = rec["secret"] if rec else None
    _cache["secret"] = (time.monotonic(), value)
    return value


class LoginLimiter:
    """Unico limitatore globale: l'app ha un solo utente e dietro al proxy tutti gli IP sono uguali."""

    def __init__(self) -> None:
        self._fails: deque[float] = deque()
        self._locked_until = 0.0
        self._lock = threading.Lock()

    def locked_for(self, now: float | None = None) -> int:
        now = now or time.time()
        return max(0, int(self._locked_until - now))

    def fail(self, now: float | None = None) -> None:
        now = now or time.time()
        with self._lock:
            self._fails.append(now)
            while self._fails and self._fails[0] < now - LOCK_S:
                self._fails.popleft()
            if len(self._fails) >= MAX_FAILS:
                self._locked_until = now + LOCK_S
                self._fails.clear()

    def success(self) -> None:
        with self._lock:
            self._fails.clear()


limiter = LoginLimiter()
