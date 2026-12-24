"""Comandi: `python -m running_coach sync | serve`."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import date, timedelta

from running_coach import config


def _cmd_sync(args: argparse.Namespace) -> int:
    from running_coach.db.session import session_factory, upgrade
    from running_coach.ingest.sync import sync_activities
    from running_coach.ingest.wellness import sync_wellness
    from running_coach.providers.garmin import GarminPersonalApiProvider, MissingApiKeyError

    upgrade()
    provider = GarminPersonalApiProvider()
    since = date.fromisoformat(args.since) if args.since else None
    try:
        report = sync_activities(session_factory(), provider, config.data_dir(), since=since)
        wellness = sync_wellness(session_factory(), provider, since=since)
    except MissingApiKeyError as e:
        print(e)
        return 1
    finally:
        provider.close()
    print(f"Attività viste: {report.activities_seen} · nuove: {report.activities_new} · "
          f"FIT elaborati: {report.fit_processed} · errori: {len(report.errors)}")
    print(f"Benessere: {wellness.days_updated} giorni aggiornati · errori: {len(wellness.errors)}")
    for err in report.errors[:10]:
        print(f"  - {err}")
    return 0 if not (report.errors or wellness.errors) else 2


def _cmd_serve(args: argparse.Namespace) -> int:
    from running_coach.db.session import upgrade
    from running_coach.main import run

    upgrade()
    run(port=args.port)
    return 0


def _cmd_demo(_args: argparse.Namespace) -> int:
    """Crea un database di DATI SINTETICI nella cartella indicata da --data-dir."""
    from running_coach import settings_store
    from running_coach.db.session import session_factory, upgrade
    from running_coach.demo import DemoProvider
    from running_coach.ingest.sync import sync_activities

    if not os.environ.get("RUNNING_COACH_DATA_DIR"):
        print("Per sicurezza il demo richiede --data-dir: non scrive mai nella cartella dei dati reali.")
        return 1
    upgrade()
    sessions = session_factory()
    demo_provider = DemoProvider()
    report = sync_activities(sessions, demo_provider, config.data_dir(), since=date(2020, 1, 1))
    from running_coach.ingest.wellness import sync_wellness

    sync_wellness(sessions, demo_provider, since=date.today() - timedelta(days=60))
    with sessions() as s:
        settings_store.put(s, "demo", True)
        s.commit()
    print(f"Demo creato in {config.data_dir()}: {report.activities_new} attività sintetiche, "
          f"errori {len(report.errors)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # La libreria Garmin registra ogni chiamata: troppo rumore, e gli URL contengono ID delle attività.
    logging.getLogger("garmin_personal_api").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="running_coach")
    parser.add_argument("--data-dir", help="Cartella dati alternativa (per esempio per il database demo)")
    sub = parser.add_subparsers(dest="command", required=True)
    p_demo = sub.add_parser("demo", help="Crea un database di dati SINTETICI (richiede --data-dir)")
    p_demo.set_defaults(func=_cmd_demo)
    p_sync = sub.add_parser("sync", help="Scarica le attività nuove da Garmin")
    p_sync.add_argument("--since", help="Data di inizio AAAA-MM-GG (default: ultima attività meno 3 giorni)")
    p_sync.set_defaults(func=_cmd_sync)
    p_serve = sub.add_parser("serve", help="Avvia l'app su http://127.0.0.1:8765")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.set_defaults(func=_cmd_serve)
    from running_coach import cli_ops

    cli_ops.register(sub)
    args = parser.parse_args(argv)
    if args.data_dir:
        os.environ["RUNNING_COACH_DATA_DIR"] = args.data_dir
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
