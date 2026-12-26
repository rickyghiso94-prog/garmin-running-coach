"""Comandi operativi: backup cifrato, job giornaliero, attività pianificata."""

from __future__ import annotations

import argparse
import getpass
import logging
import time
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

import keyring

from running_coach import backup, config, offsite

log = logging.getLogger("running_coach.daily")


def _stored_passphrase() -> str | None:
    return config.secret(config.BACKUP_KEYRING_SERVICE, config.BACKUP_KEYRING_USER, "backup_passphrase")


def _passphrase_or_prompt() -> str:
    return _stored_passphrase() or getpass.getpass("Passphrase del backup: ")


def cmd_backup_init(args: argparse.Namespace) -> int:
    if _stored_passphrase() and not args.force:
        print("Una passphrase è già salvata. Usa --force solo se vuoi sostituirla:")
        print("i backup esistenti resteranno leggibili solo con la vecchia passphrase.")
        return 1
    phrase = backup.new_passphrase()
    keyring.set_password(config.BACKUP_KEYRING_SERVICE, config.BACKUP_KEYRING_USER, phrase)
    print("Passphrase del backup salvata in Gestione credenziali di Windows.")
    print()
    print(f"    {phrase}")
    print()
    print("Copiala ADESSO nel tuo gestore di password o su carta, fuori da questo PC.")
    print("Senza di lei i backup non si possono aprire (per esempio se il PC viene di nuovo resettato).")
    print("Poi pulisci lo schermo con:  Clear-Host")
    return 0


def cmd_backup_run(args: argparse.Namespace) -> int:
    phrase = _stored_passphrase()
    if not phrase:
        print("Nessuna passphrase: esegui prima  python -m running_coach backup init")
        return 1
    dest = Path(args.dest) if args.dest else config.backup_dir()
    res = backup.create_backup(config.data_dir(), dest, phrase)
    info = backup.verify_backup(res.path, phrase)
    print(f"Backup cifrato: {res.path} ({res.size_bytes / 1e6:.1f} MB, {info['fit_files']} FIT). "
          f"Verificato. Eliminati {res.removed} backup vecchi.")
    return 0


def cmd_backup_verify(args: argparse.Namespace) -> int:
    path = Path(args.file) if args.file else backup.latest_backup(config.backup_dir())
    if not path:
        print("Nessun backup trovato.")
        return 1
    info = backup.verify_backup(path, _passphrase_or_prompt())
    print(f"OK: {path.name} · {info['files']} file, di cui {info['fit_files']} FIT · database integro.")
    return 0


def cmd_backup_restore(args: argparse.Namespace) -> int:
    n = backup.restore_backup(Path(args.file), Path(args.to), _passphrase_or_prompt())
    print(f"Ripristinati {n} file in {args.to}.")
    print(f"Per usarli:  python -m running_coach --data-dir \"{args.to}\" serve")
    return 0


def _daily_logging() -> None:
    log_dir = config.data_dir().parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_dir / "daily.log", maxBytes=500_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(handler)


def cmd_daily(_args: argparse.Namespace) -> int:
    """Job dell'attività pianificata: sync, poi backup cifrato. Nel log solo conteggi, mai valori di salute."""
    from running_coach.db.session import session_factory, upgrade
    from running_coach.ingest.sync import sync_activities
    from running_coach.ingest.wellness import sync_wellness
    from running_coach.providers.garmin import GarminPersonalApiProvider

    _daily_logging()
    code = 0
    try:
        upgrade()
        provider = GarminPersonalApiProvider()
        try:
            r = sync_activities(session_factory(), provider, config.data_dir())
            w = sync_wellness(session_factory(), provider)
        finally:
            provider.close()
        log.info("sync: viste %d, nuove %d, FIT %d, errori %d",
                 r.activities_seen, r.activities_new, r.fit_processed, len(r.errors))
        log.info("benessere: %d giorni, errori %d", w.days_updated, len(w.errors))
        code = 2 if (r.errors or w.errors) else 0
    except Exception as e:  # noqa: BLE001
        log.error("sync non riuscita: %s", type(e).__name__)
        code = 1
    phrase = _stored_passphrase()
    if not phrase:
        log.warning("backup saltato: passphrase non impostata (backup init)")
        return code
    try:
        res = backup.create_backup(config.data_dir(), config.backup_dir(), phrase)
        backup.verify_backup(res.path, phrase)
        log.info("backup: %s, %.1f MB, verificato, eliminati %d", res.path.name, res.size_bytes / 1e6, res.removed)
    except Exception as e:  # noqa: BLE001
        log.error("backup non riuscito: %s", type(e).__name__)
        return code or 1
    _copy_offsite(res.path)
    return code


def _copy_offsite(path: Path) -> bool:
    """Copia il backup su Object Storage se la PAR è configurata. Mai bloccante; nel log mai l'URL."""
    url = offsite.par_url()
    if not url:
        return False
    try:
        sent = offsite.upload(path, url)
        log.info("copia esterna: %s, %.1f MB", path.name, sent / 1e6)
        return True
    except offsite.OffsiteError as e:
        log.error("copia esterna non riuscita: %s", e)
    except Exception as e:  # noqa: BLE001
        log.error("copia esterna non riuscita: %s", type(e).__name__)
    return False


def cmd_backup_offsite(args: argparse.Namespace) -> int:
    """Carica su Object Storage un backup (default: il più recente). Serve anche a verificare la PAR."""
    if not offsite.par_url():
        print(f"PAR non configurata: manca il file {offsite.SECRET_FILE} nella cartella dei segreti.")
        return 1
    path = Path(args.file) if args.file else backup.latest_backup(config.backup_dir())
    if path is None:
        print("Nessun backup da copiare: esegui prima  backup run")
        return 1
    _daily_logging()
    if _copy_offsite(path):
        print(f"Copiato su Object Storage: {path.name}")
        return 0
    print("Copia non riuscita: dettagli (senza URL) in logs/daily.log")
    return 1


def seconds_until(hhmm: str, now: datetime) -> float:
    h, m = (int(x) for x in hhmm.split(":"))
    nxt = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


def cmd_daemon(args: argparse.Namespace) -> int:
    """Sul server (Docker): esegue `daily` ogni giorno all'orario indicato, nel fuso del container (TZ)."""
    _daily_logging()
    log.info("pianificatore avviato: ogni giorno alle %s", args.time)
    while True:
        time.sleep(seconds_until(args.time, datetime.now()))
        cmd_daily(args)


def cmd_schedule(args: argparse.Namespace) -> int:
    from running_coach import scheduler

    if args.action == "install":
        name = scheduler.install(args.time, config.data_dir().parent)
        print(f"Attività pianificata {name}: ogni giorno alle {args.time} (o appena accendi il PC, se era spento).")
        print(f"Registro: {config.data_dir().parent / 'logs' / 'daily.log'}")
    elif args.action == "remove":
        scheduler.remove()
        print("Attività pianificata rimossa.")
    else:
        print(scheduler.status())
    return 0


def register(sub: argparse._SubParsersAction) -> None:  # noqa: SLF001
    p_b = sub.add_parser("backup", help="Backup cifrato di database e FIT")
    bsub = p_b.add_subparsers(dest="backup_command", required=True)
    p = bsub.add_parser("init", help="Genera la passphrase e la salva in Gestione credenziali")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_backup_init)
    p = bsub.add_parser("run", help="Crea un backup cifrato (default: OneDrive\\Backup\\running-coach)")
    p.add_argument("--dest")
    p.set_defaults(func=cmd_backup_run)
    p = bsub.add_parser("verify", help="Verifica un backup (default: il più recente)")
    p.add_argument("file", nargs="?")
    p.set_defaults(func=cmd_backup_verify)
    p = bsub.add_parser("restore", help="Ripristina un backup in una cartella vuota")
    p.add_argument("file")
    p.add_argument("--to", required=True)
    p.set_defaults(func=cmd_backup_restore)

    p = bsub.add_parser("offsite", help="Copia un backup su Object Storage (default: il più recente)")
    p.add_argument("file", nargs="?")
    p.set_defaults(func=cmd_backup_offsite)

    p = sub.add_parser("daily", help="Sync + backup (usato dall'attività pianificata)")
    p.set_defaults(func=cmd_daily)

    p = sub.add_parser("daemon", help="Sul server: sync + backup ogni giorno all'orario indicato")
    p.add_argument("--time", default="09:00")
    p.set_defaults(func=cmd_daemon)

    p = sub.add_parser("schedule", help="Attività pianificata di Windows")
    p.add_argument("action", choices=["install", "remove", "status"])
    p.add_argument("--time", default="09:00", help="Orario giornaliero HH:MM (default 09:00)")
    p.set_defaults(func=cmd_schedule)
