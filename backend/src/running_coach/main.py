"""Applicazione FastAPI: espone le API e serve il frontend compilato."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from running_coach import __version__, auth, config
from running_coach.api.activities import router as activities_router
from running_coach.api.auth import router as auth_router
from running_coach.api.deps import get_session
from running_coach.api.race import router as race_router
from running_coach.api.settings import router as settings_router
from running_coach.api.sync import router as sync_router
from running_coach.api.wellbeing import router as wellbeing_router

# Online (login obbligatorio) la documentazione automatica delle API non viene esposta.
_DOCS = {} if not config.require_login() else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="Running Coach", version=__version__, **_DOCS)
app.include_router(auth_router)
app.include_router(activities_router)
app.include_router(race_router)
app.include_router(settings_router)
app.include_router(sync_router)
app.include_router(wellbeing_router)

OPEN_PATHS = ("/api/auth/", "/api/health")


def _secret() -> str | None:
    """Segreto delle sessioni, letto con la stessa dipendenza degli endpoint (così i test possono sostituirla)."""
    dep = app.dependency_overrides.get(get_session, get_session)
    gen = dep()
    session = next(gen)
    try:
        rec = auth.record(session)
        return rec["secret"] if rec else None
    finally:
        gen.close()


@app.middleware("http")
async def require_login(request: Request, call_next):
    """Con RUNNING_COACH_REQUIRE_LOGIN=1 ogni API (tranne login e health) vuole una sessione valida.

    Il guscio statico dell'app (HTML, JS, icone) resta pubblico: non contiene dati.
    """
    path = request.url.path
    if config.require_login() and path.startswith("/api/") and not path.startswith(OPEN_PATHS):
        if not auth.check_token(_secret(), request.cookies.get(auth.COOKIE)):
            return JSONResponse({"detail": "Accesso richiesto"}, status_code=401)
    response = await call_next(request)
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"  # i dati di salute non restano nelle cache intermedie
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


# Il frontend compilato (frontend/dist) viene servito dallo stesso processo: un solo programma da avviare.
# Nel container il percorso arriva da RUNNING_COACH_FRONTEND_DIR.
_FRONTEND_DIST = Path(os.environ.get("RUNNING_COACH_FRONTEND_DIR")
                      or Path(__file__).resolve().parents[3] / "frontend" / "dist")
if _FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")


def run(port: int = 8765, host: str = "127.0.0.1") -> None:
    """Avvio. Fuori da localhost solo con login obbligatorio (controllato dal comando `serve`)."""
    import uvicorn

    uvicorn.run("running_coach.main:app", host=host, port=port, reload=False, proxy_headers=True,
                forwarded_allow_ips="127.0.0.1")


if __name__ == "__main__":
    run()
