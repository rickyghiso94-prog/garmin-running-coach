"""Sincronizzazione su richiesta ("Sincronizza ora"), in background e una alla volta."""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException

from running_coach import config, settings_store
from running_coach.api.deps import _factory
from running_coach.ingest.sync import sync_activities
from running_coach.ingest.wellness import sync_wellness

router = APIRouter(prefix="/api/sync")
log = logging.getLogger(__name__)

_lock = threading.Lock()
_state: dict[str, Any] = {"running": False, "started_at": None, "finished_at": None, "result": None, "error": None}


def _make_provider(demo: bool):  # noqa: ANN202
    # Nel database demo si sincronizzano solo dati sintetici: mai l'account Garmin reale.
    if demo:
        from running_coach.demo import DemoProvider

        return DemoProvider()
    from running_coach.providers.garmin import GarminPersonalApiProvider

    return GarminPersonalApiProvider()


def _run() -> None:
    from running_coach.providers.garmin import MissingApiKeyError

    sessions = _factory(config.database_url())
    provider = None
    try:
        with sessions() as s:
            demo = bool(settings_store.get(s, "demo"))
        provider = _make_provider(demo)
        report = sync_activities(sessions, provider, config.data_dir())
        wellness = sync_wellness(sessions, provider)
        _state["result"] = {"seen": report.activities_seen, "new": report.activities_new,
                            "fit": report.fit_processed, "wellness_days": wellness.days_updated,
                            "errors": len(report.errors) + len(wellness.errors)}
    except MissingApiKeyError:
        _state["error"] = "Chiave API Garmin non trovata in Gestione credenziali di Windows."
    except Exception as e:  # noqa: BLE001  (il messaggio può contenere dettagli: in UI solo il tipo)
        log.warning("Sync non riuscita: %s", type(e).__name__)
        _state["error"] = f"Sincronizzazione non riuscita ({type(e).__name__}). Riprova più tardi."
    finally:
        if provider is not None:
            provider.close()
        _state["running"] = False
        _state["finished_at"] = datetime.now().isoformat()
        _lock.release()


@router.get("")
def sync_status() -> dict[str, Any]:
    return dict(_state)


@router.post("", status_code=202)
def start_sync() -> dict[str, Any]:
    if not _lock.acquire(blocking=False):
        raise HTTPException(409, "Sincronizzazione già in corso")
    _state.update(running=True, started_at=datetime.now().isoformat(), finished_at=None, result=None, error=None)
    threading.Thread(target=_run, name="sync", daemon=True).start()
    return dict(_state)
