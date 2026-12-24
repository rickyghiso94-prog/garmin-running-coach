"""Provider: Garmin Personal API (ufficiale, solo lettura, uso personale).

- La chiave si legge da Gestione credenziali di Windows e non viene mai salvata, stampata o messa nei log.
- Il token (24 h, senza refresh) viene messo in cache fuori dal repository.
- I limiti di frequenza non sono pubblicati: pausa breve tra le chiamate e backoff su 429/5xx.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date
from typing import Any

from garmin_personal_api import GarminPersonalApiClient, PersonalApiAuthenticator

from running_coach import config
from running_coach.ingest.fit_parser import extract_fit_bytes

log = logging.getLogger(__name__)

PAUSE_S = 0.3
RETRY_STATUSES = {429, 500, 502, 503, 504}
PAGE_SIZE = 100


class MissingApiKeyError(RuntimeError):
    pass


class GarminPersonalApiProvider:
    name = "garmin"

    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        self._client: GarminPersonalApiClient | None = None
        self._sleep = sleep

    # ---- connessione ----
    def _connect(self) -> GarminPersonalApiClient:
        if self._client is None:
            api_key = config.secret(config.KEYRING_SERVICE, config.KEYRING_USER, "garmin_api_key")
            if not api_key:
                raise MissingApiKeyError(
                    "Chiave Garmin non trovata in Gestione credenziali "
                    f"(indirizzo '{config.KEYRING_SERVICE}', utente '{config.KEYRING_USER}') "
                    "né nel file garmin_api_key della cartella dei segreti."
                )
            cache = config.data_dir().parent / "bearer-token-cache.json"
            with PersonalApiAuthenticator(bearer_token_cache_file=cache) as auth:
                token = auth.obtain_token(api_key)
            del api_key
            self._client = GarminPersonalApiClient(token.access_token)
        return self._client

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def _call(self, fn_name: str, *args: Any, **kwargs: Any) -> Any:
        client = self._connect()
        for attempt in range(4):
            self._sleep(PAUSE_S)
            try:
                return getattr(client, fn_name)(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                status = getattr(e, "status_code", None)
                if status in RETRY_STATUSES and attempt < 3:
                    wait = 2 ** (attempt + 1) * 2
                    log.warning("Garmin %s: HTTP %s, nuovo tentativo tra %ss", fn_name, status, wait)
                    self._sleep(wait)
                    continue
                raise
        raise RuntimeError("non raggiungibile")

    # ---- DataProvider ----
    def list_activities(self, start: date, end: date) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        offset = 0
        while True:
            page = self._call(
                "search_activities",
                start=offset,
                limit=PAGE_SIZE,
                start_date=start.isoformat(),
                end_date=end.isoformat(),
            )
            if not page:
                break
            out.extend(page)
            if len(page) < PAGE_SIZE:
                break
            offset += PAGE_SIZE
        return out

    def get_activity_detail(self, activity_id: str) -> dict[str, Any]:
        return self._call("get_activity", activity_id)

    def get_planned_workout(self, activity_id: str) -> Any:
        return self._call("get_activity_workouts", activity_id)

    def download_fit(self, activity_id: str) -> bytes:
        return extract_fit_bytes(self._call("download_activity", activity_id))

    def get_hr_zones(self) -> Any:
        return self._call("get_heart_rate_zones")

    def get_wellness(self, start: date, end: date) -> dict[str, Any]:
        """Benessere giornaliero, a blocchi di massimo 28 giorni (verificati fino a 31 su questi endpoint)."""
        s, e = start.isoformat(), end.isoformat()
        out: dict[str, Any] = {}
        for kind, fn, kwargs in (
            ("daily", "get_daily_summaries", {}),  # FC a riposo, Body Battery, stress, respirazione
            ("hrv", "get_daily_hrv_summaries", {}),
            ("sleep", "get_daily_sleep_summaries", {}),
            ("vo2max", "get_daily_vo2_max", {"sport": ["RUNNING"]}),
        ):
            try:
                out[kind] = self._call(fn, s, e, **kwargs)
            except Exception as ex:  # noqa: BLE001  (un tipo mancante non blocca gli altri)
                log.warning("Benessere %s non disponibile: %s", kind, type(ex).__name__)
                out[kind] = None
        return out
