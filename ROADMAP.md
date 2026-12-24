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
- ✅ Attività pianificata di Windows `\RunningCoach\SyncGiornaliera`: ogni giorno alle 9 (o appena acceso il PC), sync + backup; registro in `%LOCALAPPDATA%\garmin-running-coach\logs\daily.log`
- ✅ Elenco attività e pagina della corsa: ritmo/GAP, FC, potenza, dinamiche, zone, lap (2026-12-24)
- ✅ Confronto tra pianificato (Garmin Coach) ed eseguito, lap per lap, con tolleranza del 2%
- ✅ Insight deterministici: decoupling, corse facili troppo intense, EF rispetto alla baseline, RPE rispetto al carico, aderenza al piano
- 🔎 Da rivedere con l'utente: "corsa facile troppo intensa" scatta su 40 corse (schema reale o taratura delle zone?)
- ✅ Interfaccia ridisegnata: obiettivo con countdown, elenco per settimana con zone FC, target visivo (2026-12-24)
- ✅ Modalità demo con dati sintetici (`demo --data-dir …`) e banner "DATI SINTETICI"
- ✅ Briefing della corsa per Claude (minimizzato, parziali al km, contesto di 4 settimane) con pulsante "Copia"
- ✅ Pagina Coach con le istruzioni del Claude Project personale
- ✅ Stimatore delle zone FC in Impostazioni: FC max sostenuta 30", LTHR dalla migliore media di 20' a ritmo costante, zone Friel, zone personalizzate con ricalcolo
- ✅ Pulsante "Sincronizza ora" (sync in background, una alla volta; nel demo solo dati sintetici)
- ✅ Backup cifrato (AES-256-GCM, chiave da passphrase con scrypt) in `OneDrive - Accenture\Backup\running-coach`, ultimi 7, verifica automatica; comandi `backup init|run|verify|restore`
- ⏳ L'utente deve lanciare `backup init` nel proprio terminale e conservare la passphrase
- ✅ Briefing v2: dettaglio di ogni lap (metri, tempo, passo, GAP, FC, dinamiche), dinamiche per km, tecnica a parità di passo contro lo storico; istruzioni del Project con sezione Tecnica obbligatoria; pulsante "Copia e apri Claude"
- ❌ Modello AI locale: scartato dall'utente (2026-12-24). L'analisi resta nel Claude Project personale (gratis con l'abbonamento); un'analisi automatica nell'app richiederebbe l'API a pagamento

## Fase 2 · Recupero e Performance ✅ (2026-12-24)
- ✅ Sync wellness (HRV, sonno, FC a riposo, Body Battery, stress, VO2 max) a blocchi di 28 giorni, anche nella sync giornaliera
- ✅ Baseline personali (HRV 60 giorni ± 0,5 DS, FC riposo 30 giorni, sonno vs fabbisogno) e semaforo di prontezza con avvertenza "non diagnosi"
- ✅ Pagina Recupero: HRV con fascia di normalità, FC a riposo, sonno, Body Battery e stress
- ✅ Pagina Performance: CTL/ATL/TSB, volume settimanale, distribuzione d'intensità, EF e dinamiche delle corse facili, VO2 max
- ✅ Dashboard (pagina iniziale): prontezza, ultimi 7 giorni contro i 7 precedenti, ultima corsa, km per settimana
- ✅ Briefing settimanale per il Claude Project + sezione dedicata nelle istruzioni
- ⏳ Trend delle dinamiche per fascia di ritmo (oggi: solo corse facili)

## Fase 3 · Verso Milano (metà febbraio) ⏳
- Race Predictor (Riegel, VDOT, Tanda, confronto con il VO2 max): intervallo rispetto al target 3:30
- Training Override con valutazione deterministica e briefing
- Diario soggettivo (dolori, readiness, malattia)

## Fase 4 · Web e telefono (febbraio-marzo) ⏳
- Decidere l'hosting: dispositivo di casa oppure cloud gratuito/UE, con Tailscale o Cloudflare Tunnel + Access
- PWA installabile (icone, service worker), login

## Dopo Milano 🔵
- Planner adattivo, Workout Builder con export FIT via USB, multisport avanzato, DFA-α1, meteo, LLM integrato (opzionale)
