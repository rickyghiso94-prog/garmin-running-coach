# Running Coach: guida al progetto per Claude

Piattaforma personale di running intelligence sui dati Garmin, per un solo atleta.
Obiettivo attuale: **Maratona di Milano, 4 aprile 2027, in 3:30**. Garmin Coach è il piano attivo: l'app lo affianca.

Da leggere quando serve:
- `docs/PROJECT_BRIEF.md` (visione)
- `docs/ARCHITETTURA_E_MVP.md` (decisioni **approvate il 2026-12-23**)
- `ROADMAP.md` (stato)
- `docs/research/personal-api-validation.md` (cosa dà davvero l'API Garmin)

## Regole non negoziabili
- **Mai dati personali nel repository, nei log o in chat.** I dati reali stanno in `%LOCALAPPDATA%\garmin-running-coach\`. Nei test si usano solo dati sintetici, in `backend/tests/fixtures/`.
- **Segreti solo in Gestione credenziali di Windows**, tramite `keyring` (servizio `garmin-personal-api`, utente `garmin`). Sul server: file in `RUNNING_COACH_SECRETS_DIR` (permessi 600). Mai in `.env`, variabili d'ambiente, immagini Docker o log.
- **Nessuna scrittura su Garmin**: la Personal API è di sola lettura; niente librerie non ufficiali.
- **Ogni numero viene da `analytics/`**: funzioni pure, testate, senza I/O. Nessun LLM produce o modifica numeri.
- **L'app non chiama LLM.** Il coach è fatto di insight deterministici (`insights/`) più un briefing Markdown (`briefing/`) che l'utente incolla in un Progetto Claude personale. I briefing sono minimizzati: niente GPS, nome, ID o località.
- **Dati simulati, mancanti o a bassa affidabilità vanno sempre etichettati** nell'interfaccia e nei briefing.
- **Mai presentare stime come previsioni mediche** (rischio infortuni, diagnosi).
- **Chiedere approvazione** prima di: modifiche architetturali, nuove dipendenze pesanti, servizi a pagamento, trasferimenti di dati verso l'esterno.
- **Interfaccia in italiano.** Codice, identificatori e commit in inglese o italiano, ma coerenti dentro ogni file.

## Struttura
```
backend/   Python 3.12+ · FastAPI · SQLAlchemy 2 · Alembic · pacchetto src/running_coach
  providers/  DataProvider (Garmin Personal API, import FIT)
  ingest/     sync incrementale e archivio dei payload grezzi
  analytics/  calcoli puri e testati
  insights/   regole → spiegazioni
  briefing/   export per Claude
  api/        endpoint REST
  db/         modelli e migrazioni
frontend/  React + TypeScript + Vite (+ ECharts) · PWA · servito da FastAPI dopo la build
spike/     script esplorativi (non usati dall'app)
docs/      brief, architettura, ricerche
```

## Comandi (PowerShell)
```powershell
# Backend
cd backend; .\.venv\Scripts\python.exe -m pytest -q
cd backend; .\.venv\Scripts\python.exe -m ruff check src tests
cd backend; .\.venv\Scripts\python.exe -m running_coach serve     # http://127.0.0.1:8765, dati reali
cd backend; .\.venv\Scripts\python.exe -m running_coach --data-dir "$env:LOCALAPPDATA\garmin-running-coach-demo" serve --port 8766   # demo sintetica
cd backend; .\.venv\Scripts\python.exe -m running_coach sync      # attività + benessere (HRV, sonno, FC riposo…)
cd backend; .\.venv\Scripts\python.exe -m running_coach daily     # sync + backup cifrato (usato dall'attività pianificata delle 9:00)
cd backend; .\.venv\Scripts\python.exe -m running_coach backup run|verify|restore|offsite   # backup init lo lancia SOLO l'utente; offsite = copia su Object Storage (PAR in secrets/backup_par_url)
cd backend; .\.venv\Scripts\python.exe -m running_coach schedule status
# Server (fase 4): Docker, vedi docs/DEPLOY_ORACLE.md. Login con RUNNING_COACH_REQUIRE_LOGIN=1; password solo con `running_coach auth set-password` (la digita l'utente)

# Frontend
cd frontend; npm run dev      # sviluppo con proxy verso /api
cd frontend; npm run build    # produce frontend/dist, servito dal backend
```

## Fatti verificati sull'API Garmin (vedi la validazione per i dettagli)
- Disponibili: attività con running dynamics e potenza, FIT originale completo, workout Garmin Coach associato, HRV, sonno, FC a riposo, Body Battery, stress (al massimo 14 giorni per richiesta), VO2 max.
- **Non disponibili** (404): Training Readiness, Training Status, Race Predictor, soglia del lattato. Si calcolano in casa.
- Il token dura 24 h, senza refresh. Limiti di frequenza non pubblicati: sync prudente con backoff.
