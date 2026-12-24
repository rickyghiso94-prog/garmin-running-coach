"""Applicazione FastAPI: espone le API e serve il frontend compilato."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from running_coach import __version__
from running_coach.api.activities import router as activities_router
from running_coach.api.settings import router as settings_router
from running_coach.api.sync import router as sync_router
from running_coach.api.wellbeing import router as wellbeing_router

app = FastAPI(title="Running Coach", version=__version__)
app.include_router(activities_router)
app.include_router(settings_router)
app.include_router(sync_router)
app.include_router(wellbeing_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


# Il frontend compilato (frontend/dist) viene servito dallo stesso processo: un solo programma da avviare.
_FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")


def run(port: int = 8765) -> None:
    """Avvio locale. Ascolta solo su localhost finché non si decide l'hosting (fase 4)."""
    import uvicorn

    uvicorn.run("running_coach.main:app", host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    run()
