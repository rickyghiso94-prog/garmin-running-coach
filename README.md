# Running Coach

Piattaforma personale di analisi della corsa e supporto alle decisioni di allenamento, basata sui dati Garmin (Garmin Personal API).

- Visione: [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md)
- Architettura e MVP: [docs/ARCHITETTURA_E_MVP.md](docs/ARCHITETTURA_E_MVP.md)
- Stato: [ROADMAP.md](ROADMAP.md)

## Avvio rapido (Windows, PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd ..\frontend
npm install
npm run build
cd ..\backend
.\.venv\Scripts\python.exe -m running_coach.main   # apri http://127.0.0.1:8765
```

La chiave della Garmin Personal API va in Gestione credenziali di Windows: credenziale generica con indirizzo `garmin-personal-api` e utente `garmin`.
Questo repository non contiene, né deve contenere, dati personali.
