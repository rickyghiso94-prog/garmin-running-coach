# Roadmap e stato

Legenda: ✅ fatto · 🔄 in corso · ⏳ da fare · 🔵 dopo Milano

## Fase 0 · Fondamenta (inizio gennaio) 🔄
- ✅ Brief, discovery, ricerca sull'integrazione e validazione dell'API Personal (2026-12-23)
- ✅ Architettura e MVP approvati (2026-12-23)
- ✅ git installato, struttura del repository in `C:\dev\garmin-running-coach`
- ✅ Scheletro del backend (FastAPI, health check, test, ruff)
- ✅ Scheletro del frontend (React/Vite/TS, navigazione in italiano, manifest PWA), servito dal backend
- ✅ Identità git (solo per questo repository) e primo commit
- ✅ Repository remoto privato `github.com/rickyghiso94-prog/garmin-running-coach`, primo push (2026-12-24)
- ✅ Copia in OneDrive dismessa
- ✅ Generatore di dati sintetici: corse (costanti, ripetute) e file FIT veri (il wellness arriverà in fase 2)

## Fase 1 · Vertical slice "Analisi corsa" (metà gennaio) 🔄
- ✅ Analytics: GAP (Minetti), decoupling, EF, tempo in zona, con test su dati sintetici calcolati a mano
- ✅ Modelli DB e migrazione iniziale (Alembic)
- ✅ GarminPersonalApiProvider, sync incrementale di attività e FIT, archivio dei dati grezzi, comando `sync`
- ✅ Prima sync reale (2026-12-24): 143 attività, 125 corse con FIT, 0 errori
  - 109 corse con workout Garmin Coach associato, 125 con RPE
  - decoupling valutabile su 42 corse; le altre sono brevi o a ripetute
- ⏳ Attività pianificata in Windows per la sync automatica
- ✅ Elenco attività e pagina della corsa: ritmo/GAP, FC, potenza, dinamiche, zone, lap (2026-12-24)
- ✅ Confronto tra pianificato (Garmin Coach) ed eseguito, lap per lap, con tolleranza del 2%
- ✅ Insight deterministici: decoupling, corse facili troppo intense, EF rispetto alla baseline, RPE rispetto al carico, aderenza al piano
- 🔎 Da rivedere con l'utente: "corsa facile troppo intensa" scatta su 40 corse (schema reale o taratura delle zone?)
- Insight deterministici e briefing della corsa per Claude
- Istruzioni per il Progetto Claude personale
- Backup cifrato verso l'OneDrive personale

## Fase 2 · Recupero e Performance (fine gennaio) ⏳
- Sync wellness (HRV, sonno, FC a riposo, Body Battery, stress, VO2 max)
- Baseline personali, dashboard Recupero
- Carico acuto e cronico e forma, distribuzione d'intensità, trend di EF e dinamiche per fascia di ritmo
- Dashboard, briefing settimanale

## Fase 3 · Verso Milano (metà febbraio) ⏳
- Race Predictor (Riegel, VDOT, Tanda, confronto con il VO2 max): intervallo rispetto al target 3:30
- Training Override con valutazione deterministica e briefing
- Diario soggettivo (dolori, readiness, malattia)

## Fase 4 · Web e telefono (febbraio-marzo) ⏳
- Decidere l'hosting: dispositivo di casa oppure cloud gratuito/UE, con Tailscale o Cloudflare Tunnel + Access
- PWA installabile (icone, service worker), login

## Dopo Milano 🔵
- Planner adattivo, Workout Builder con export FIT via USB, multisport avanzato, DFA-α1, meteo, LLM integrato (opzionale)
