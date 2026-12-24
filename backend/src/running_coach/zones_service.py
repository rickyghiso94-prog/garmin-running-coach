"""Zone FC: quelle di Garmin, quelle scelte dall'atleta, la proposta stimata dallo storico e il ricalcolo."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from running_coach import settings_store
from running_coach.analytics.hr_profile import (
    best_window_hr,
    floors_pct_of,
    friel_floors,
    is_hard_effort,
    sustained_max_hr,
)
from running_coach.analytics.zones import time_in_hr_zones
from running_coach.db.models import Activity, ActivityStream, DerivedActivity, RawPayload
from running_coach.ingest.mapping import running_zone_floors
from running_coach.ingest.streams_store import load_stream
from running_coach.insights.labels import EASY_TE_LABELS, rpe_from_raw
from running_coach.insights.run import EASY_RUN_MAX_Z3PLUS

PROFILE_DAYS = 365
MAX_CONFIRM_BPM = 3  # altre corse entro 3 bpm dal massimo lo rendono più credibile


def garmin_floors(session: Session) -> list[int] | None:
    row = session.scalar(select(RawPayload).where(RawPayload.endpoint == "hr_zones"))
    return running_zone_floors(json.loads(row.payload)) if row else None


def effective_floors(session: Session) -> tuple[list[int] | None, str]:
    """Soglie in uso: quelle personalizzate se impostate, altrimenti quelle di Garmin."""
    custom = settings_store.get(session, "custom_hr_zones")
    if custom and custom.get("floors"):
        return list(custom["floors"]), "personalizzate"
    return garmin_floors(session), "garmin"


def validate_floors(floors: list[int]) -> list[int]:
    if len(floors) != 5 or any(not isinstance(f, int) for f in floors):
        raise ValueError("servono 5 soglie intere (Z1…Z5)")
    if any(b <= a for a, b in zip(floors, floors[1:], strict=False)):
        raise ValueError("le soglie devono essere strettamente crescenti")
    if floors[0] < 60 or floors[-1] > 220:
        raise ValueError("soglie fuori dall'intervallo plausibile (60-220 bpm)")
    return floors


def _easy_share_over(zone_seconds: dict[str, float]) -> float:
    total = sum(v for k, v in zone_seconds.items() if k != "n/d") or 1.0
    return sum(zone_seconds.get(z, 0.0) for z in ("Z3", "Z4", "Z5")) / total


def hr_profile(session: Session, today: date) -> dict[str, Any]:
    """Stima dal proprio storico: FC max sostenuta, migliore media di 20' (stima della LTHR), proposta di zone."""
    since = datetime.combine(today - timedelta(days=PROFILE_DAYS), datetime.min.time())
    rows = session.execute(
        select(Activity, ActivityStream)
        .join(ActivityStream, ActivityStream.activity_id == Activity.id)
        .where(Activity.sport_group == "running", Activity.start_time_local >= since)
        .order_by(Activity.start_time_local)
    ).all()

    runs = []
    for a, s in rows:
        st = load_stream(s.data)
        fb = a.feedback
        runs.append({
            "date": a.start_time_local.date(),
            "max30": sustained_max_hr(st),
            "best20": best_window_hr(st),
            "hard": is_hard_effort(a.te_label, a.aerobic_te, rpe_from_raw(fb.rpe_raw) if fb else None),
            "easy": a.te_label in EASY_TE_LABELS,
            "stream": st,
        })

    result: dict[str, Any] = {"runs_analysed": len(runs), "days": PROFILE_DAYS, "max_hr": None, "lthr": None,
                              "proposal": None, "easy_check": None}
    with_max = [r for r in runs if r["max30"] is not None]
    if with_max:
        top = max(with_max, key=lambda r: r["max30"])
        confirm = sum(1 for r in with_max if r["max30"] >= top["max30"] - MAX_CONFIRM_BPM) - 1
        result["max_hr"] = {"bpm": round(top["max30"]), "date": top["date"].isoformat(), "confirmed_by": confirm}

    hard = [r for r in runs if r["hard"] and r["best20"] is not None]
    pool, reliability = (hard, "media") if hard else ([r for r in runs if r["best20"] is not None], "bassa")
    if pool:
        best = max(pool, key=lambda r: r["best20"])
        lthr = best["best20"]
        result["lthr"] = {"bpm": round(lthr), "date": best["date"].isoformat(), "reliability": reliability,
                          "from_hard_session": bool(hard), "hard_sessions": len(hard)}
        proposal = friel_floors(lthr)
        current = garmin_floors(session)
        result["proposal"] = {"floors": proposal, "method": "Friel, % della LTHR stimata"}
        result["garmin_pct_of_lthr"] = floors_pct_of(current, lthr) if current else None

        easy = [r for r in runs if r["easy"]]
        if easy:
            def over(floors: list[int]) -> int:
                return sum(
                    1 for r in easy
                    if _easy_share_over(time_in_hr_zones(r["stream"].t, r["stream"].heart_rate, floors))
                    > EASY_RUN_MAX_Z3PLUS
                )
            result["easy_check"] = {
                "easy_runs": len(easy),
                "over_with_current": over(current) if current else None,
                "over_with_proposal": over(proposal),
            }
    return result


def set_custom_zones(session: Session, floors: list[int] | None) -> int:
    """Salva (o cancella, con None) le zone personalizzate e ricalcola il tempo in zona.

    Restituisce il numero di attività aggiornate.
    """
    if floors is not None:
        validate_floors(floors)
        settings_store.put(session, "custom_hr_zones", {"floors": floors, "set_at": datetime.now().isoformat()})
    else:
        settings_store.put(session, "custom_hr_zones", None)
    session.flush()
    effective, _ = effective_floors(session)
    updated = 0
    rows = session.execute(
        select(DerivedActivity, ActivityStream)
        .join(ActivityStream, ActivityStream.activity_id == DerivedActivity.activity_id)
    ).all()
    for derived, s in rows:
        st = load_stream(s.data)
        derived.hr_zone_seconds = time_in_hr_zones(st.t, st.heart_rate, effective) if effective else None
        updated += 1
    return updated
