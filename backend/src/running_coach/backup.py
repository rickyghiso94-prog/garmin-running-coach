"""Backup cifrato: database + FIT in uno zip, cifrato con AES-256-GCM e chiave derivata con scrypt.

Formato del file `.rcbak`:  MAGIC (4 byte) | salt (16) | nonce (12) | testo cifrato con tag GCM.
L'intestazione (MAGIC+salt+nonce) è usata come dati associati: se viene alterata la decifratura fallisce.
Senza passphrase il file è illeggibile: la passphrase sta in Gestione credenziali di Windows e l'utente
ne conserva una copia fuori dal PC (gestore di password).
"""

from __future__ import annotations

import io
import os
import secrets
import sqlite3
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"RCB1"
SALT_LEN, NONCE_LEN = 16, 12
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**15, 8, 1
KEEP_LAST = 7
DB_NAME = "running_coach.db"
SUFFIX = ".rcbak"


class BackupError(Exception):
    pass


def new_passphrase() -> str:
    """Passphrase casuale (~190 bit), facile da copiare in un gestore di password."""
    return "-".join(secrets.token_urlsafe(6) for _ in range(5))


def _key(passphrase: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(passphrase.encode("utf-8"))


def encrypt(data: bytes, passphrase: str) -> bytes:
    salt, nonce = os.urandom(SALT_LEN), os.urandom(NONCE_LEN)
    header = MAGIC + salt + nonce
    return header + AESGCM(_key(passphrase, salt)).encrypt(nonce, data, header)


def decrypt(blob: bytes, passphrase: str) -> bytes:
    if blob[:4] != MAGIC:
        raise BackupError("non è un backup di Running Coach")
    salt = blob[4:4 + SALT_LEN]
    nonce = blob[4 + SALT_LEN:4 + SALT_LEN + NONCE_LEN]
    header = blob[:4 + SALT_LEN + NONCE_LEN]
    try:
        return AESGCM(_key(passphrase, salt)).decrypt(nonce, blob[len(header):], header)
    except Exception as e:  # InvalidTag
        raise BackupError("passphrase sbagliata o file danneggiato") from e


def _db_snapshot(db_path: Path) -> bytes:
    """Copia coerente del database anche con l'app aperta (API di backup di SQLite)."""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / DB_NAME
        src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        dst = sqlite3.connect(target)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return target.read_bytes()


def _zip_data(data_dir: Path) -> bytes:
    db_path = data_dir / DB_NAME
    if not db_path.exists():
        raise BackupError(f"database non trovato in {data_dir}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(DB_NAME, _db_snapshot(db_path))
        fit_dir = data_dir / "fit"
        if fit_dir.is_dir():
            for f in sorted(fit_dir.glob("*.fit")):
                zf.write(f, f"fit/{f.name}")
    return buf.getvalue()


@dataclass
class BackupResult:
    path: Path
    size_bytes: int
    removed: int


def create_backup(data_dir: Path, dest_dir: Path, passphrase: str, keep: int = KEEP_LAST,
                  now: datetime | None = None) -> BackupResult:
    blob = encrypt(_zip_data(data_dir), passphrase)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    target = dest_dir / f"running-coach-{stamp}{SUFFIX}"
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(blob)
    os.replace(tmp, target)  # mai un backup scritto a metà con il nome definitivo
    old = sorted(dest_dir.glob(f"running-coach-*{SUFFIX}"))[:-keep] if keep > 0 else []
    for f in old:
        f.unlink()
    return BackupResult(target, len(blob), len(old))


def verify_backup(path: Path, passphrase: str) -> dict[str, int]:
    """Decifra in memoria e controlla lo zip e il database. Non scrive nulla."""
    data = decrypt(path.read_bytes(), passphrase)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        bad = zf.testzip()
        if bad:
            raise BackupError(f"file danneggiato nello zip: {bad}")
        names = zf.namelist()
        if DB_NAME not in names:
            raise BackupError("database mancante nel backup")
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / DB_NAME
            db.write_bytes(zf.read(DB_NAME))
            con = sqlite3.connect(db)
            try:
                ok = con.execute("PRAGMA integrity_check").fetchone()[0]
            finally:
                con.close()
        if ok != "ok":
            raise BackupError("database del backup non integro")
    return {"files": len(names), "fit_files": sum(n.startswith("fit/") for n in names)}


def restore_backup(path: Path, target_dir: Path, passphrase: str) -> int:
    """Ripristina in una cartella VUOTA (mai sopra i dati in uso). Restituisce il numero di file."""
    if target_dir.exists() and any(target_dir.iterdir()):
        raise BackupError(f"la cartella di destinazione non è vuota: {target_dir}")
    verify_backup(path, passphrase)
    data = decrypt(path.read_bytes(), passphrase)
    target_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            dest = (target_dir / name).resolve()
            if target_dir.resolve() not in dest.parents:
                raise BackupError(f"percorso non valido nel backup: {name}")
        zf.extractall(target_dir)
        return len(zf.namelist())


def latest_backup(dest_dir: Path) -> Path | None:
    files = sorted(dest_dir.glob(f"running-coach-*{SUFFIX}")) if dest_dir.is_dir() else []
    return files[-1] if files else None
