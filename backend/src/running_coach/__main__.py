"""Comandi: `python -m running_coach sync | serve`."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date

from running_coach import config


def _cmd_sync(args: argparse.Namespace) -> int:
    from running_coach.db.session import session_factory, upgrade
    from running_coach.ingest.sync import sync_activities
    from running_coach.providers.garmin import GarminPersonalApiProvider, MissingApiKeyError

    upgrade()
    provider = GarminPersonalApiProvider()
    try:
        report = sync_activities(
            session_factory(), provider, config.data_dir(),
            since=date.fromisoformat(args.since) if args.since else None,
        )
    except MissingApiKeyError as e:
        print(e)
        return 1
    finally:
        provider.close()
    print(f"Attività viste: {report.activities_seen} · nuove: {report.activities_new} · "
          f"FIT elaborati: {report.fit_processed} · errori: {len(report.errors)}")
    for err in report.errors[:10]:
        print(f"  - {err}")
    return 0 if not report.errors else 2


def _cmd_serve(_args: argparse.Namespace) -> int:
    from running_coach.db.session import upgrade
    from running_coach.main import run

    upgrade()
    run()
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # La libreria Garmin registra ogni chiamata: troppo rumore, e gli URL contengono ID delle attività.
    logging.getLogger("garmin_personal_api").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="running_coach")
    sub = parser.add_subparsers(dest="command", required=True)
    p_sync = sub.add_parser("sync", help="Scarica le attività nuove da Garmin")
    p_sync.add_argument("--since", help="Data di inizio AAAA-MM-GG (default: ultima attività meno 3 giorni)")
    p_sync.set_defaults(func=_cmd_sync)
    p_serve = sub.add_parser("serve", help="Avvia l'app su http://127.0.0.1:8765")
    p_serve.set_defaults(func=_cmd_serve)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
