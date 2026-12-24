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
- ⏳ Generatore di dati sintetici di test (attività, FIT, wellness)

## Fase 1 · Vertical slice "Analisi corsa" (metà gennaio) ⏳
- Modelli DB e migrazione iniziale
- GarminPersonalApiProvider con sync incrementale delle attività e dei FIT da marzo 2026, archivio dei dati grezzi
- Comando `sync` e attività pianificata in Windows
- Elenco attività e pagina della corsa: ritmo/GAP, FC, potenza, dinamiche, zone, split
- Confronto tra pianificato (Garmin Coach) ed eseguito
- Analytics: decoupling, EF, GAP, tempo in zona, con test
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
