"""Backup cifrato e attività pianificata, su dati SINTETICI."""

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from running_coach import backup
from running_coach.ingest.sync import sync_activities
from running_coach.scheduler import task_xml

PHRASE = "frase-di-prova-sintetica"


@pytest.fixture(autouse=True)
def fast_scrypt(monkeypatch):
    monkeypatch.setattr(backup, "SCRYPT_N", 2**10)  # nei test basta una derivazione leggera


@pytest.fixture
def data_dir(tmp_path: Path, db, fake_provider) -> Path:
    # Il fixture `db` crea test.db in tmp_path: lo copiamo con il nome atteso dentro una cartella dati con i FIT.
    d = tmp_path / "data"
    sync_activities(db, fake_provider, d, since=date(2026, 3, 1))
    (d / backup.DB_NAME).write_bytes((tmp_path / "test.db").read_bytes())
    return d


def test_encrypt_roundtrip_and_tamper() -> None:
    blob = backup.encrypt(b"dati sintetici", PHRASE)
    assert b"dati sintetici" not in blob
    assert backup.decrypt(blob, PHRASE) == b"dati sintetici"
    with pytest.raises(backup.BackupError):
        backup.decrypt(blob, "passphrase-sbagliata")
    tampered = bytearray(blob)
    tampered[-1] ^= 1
    with pytest.raises(backup.BackupError):
        backup.decrypt(bytes(tampered), PHRASE)
    with pytest.raises(backup.BackupError):
        backup.decrypt(b"XXXX" + blob[4:], PHRASE)


def test_backup_verify_restore(data_dir: Path, tmp_path: Path) -> None:
    dest = tmp_path / "onedrive"
    res = backup.create_backup(data_dir, dest, PHRASE)
    assert res.path.suffix == ".rcbak" and res.path.exists()
    info = backup.verify_backup(res.path, PHRASE)
    assert info["fit_files"] == 2  # le due corse sintetiche

    out = tmp_path / "ripristino"
    n = backup.restore_backup(res.path, out, PHRASE)
    assert n == info["files"] and (out / backup.DB_NAME).exists()
    with pytest.raises(backup.BackupError):  # mai sopra una cartella con dei dati
        backup.restore_backup(res.path, out, PHRASE)


def test_keeps_last_backups(data_dir: Path, tmp_path: Path) -> None:
    dest = tmp_path / "onedrive"
    start = datetime(2026, 12, 1, 9, 0)
    for i in range(4):
        res = backup.create_backup(data_dir, dest, PHRASE, keep=2, now=start + timedelta(days=i))
    files = sorted(p.name for p in dest.glob("*.rcbak"))
    assert files == ["running-coach-20261203-090000.rcbak", "running-coach-20261204-090000.rcbak"]
    assert res.removed == 1 and backup.latest_backup(dest).name.endswith("20261204-090000.rcbak")


def test_task_xml() -> None:
    xml = task_xml("09:00", Path(r"C:\venv\Scripts\pythonw.exe"), Path(r"C:\dati"))
    assert "T09:00:00" in xml and "<StartWhenAvailable>true</StartWhenAvailable>" in xml
    assert "<LogonType>InteractiveToken</LogonType>" in xml and "-m running_coach daily" in xml
    with pytest.raises(ValueError):
        task_xml("9", Path("x"), Path("y"))
