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
- ✅ Taratura "corsa facile troppo intensa" (2026-12-26): su 40 avvisi, 34 erano corse "Base" di Garmin Coach corse nel target di passo; quasi tutto il tempo extra è in Z3 (Z4+ circa 0). Se il piano è rispettato l'avviso diventa informativo e rimanda alle zone; resta "attenzione" solo per le corse fuori target o senza piano (circa 6)
- 🔎 Da decidere con l'utente: le zone Garmin in uso mettono l'inizio della Z3 intorno all'80% della LTHR stimata (Friel: circa 90%). Con le zone proposte dallo stimatore gli sforamenti nelle corse facili passano da 36 a 0
- ✅ Interfaccia ridisegnata: obiettivo con countdown, elenco per settimana con zone FC, target visivo (2026-12-24)
- ✅ Modalità demo con dati sintetici (`demo --data-dir …`) e banner "DATI SINTETICI"
- ✅ Briefing della corsa per Claude (minimizzato, parziali al km, contesto di 4 settimane) con pulsante "Copia"
- ✅ Pagina Coach con le istruzioni del Claude Project personale
- ✅ Stimatore delle zone FC in Impostazioni: FC max sostenuta 30", LTHR dalla migliore media di 20' a ritmo costante, zone Friel, zone personalizzate con ricalcolo
- ✅ Pulsante "Sincronizza ora" (sync in background, una alla volta; nel demo solo dati sintetici)
- ✅ Backup cifrato (AES-256-GCM, chiave da passphrase con scrypt) in `OneDrive - Accenture\Backup\running-coach`, ultimi 7, verifica automatica; comandi `backup init|run|verify|restore`
- ✅ `backup init` fatto dall'utente; primo backup verificato (2026-12-26)
- ✅ Briefing v2: dettaglio di ogni lap (metri, tempo, passo, GAP, FC, dinamiche), dinamiche per km, tecnica a parità di passo contro lo storico; istruzioni del Project con sezione Tecnica obbligatoria; pulsante "Copia e apri Claude"
- ✅ Analisi completa della tecnica: fasce Garmin, confronto con te allo stesso passo, deriva con la fatica (ultimo terzo vs prima metà a passo costante), osservazioni con impatto; pannello "Tecnica di corsa" nella pagina della corsa; briefing settimanale con tutti i dati di ogni corsa, lap delle sedute strutturate e andamento della tecnica
- ❌ Modello AI locale: scartato dall'utente (2026-12-24). L'analisi resta nel Claude Project personale (gratis con l'abbonamento); un'analisi automatica nell'app richiederebbe l'API a pagamento

## Fase 2 · Recupero e Performance ✅ (2026-12-24)
- ✅ Sync wellness (HRV, sonno, FC a riposo, Body Battery, stress, VO2 max) a blocchi di 28 giorni, anche nella sync giornaliera
- ✅ Baseline personali (HRV 60 giorni ± 0,5 DS, FC riposo 30 giorni, sonno vs fabbisogno) e semaforo di prontezza con avvertenza "non diagnosi"
- ✅ Pagina Recupero: HRV con fascia di normalità, FC a riposo, sonno, Body Battery e stress
- ✅ Pagina Performance: CTL/ATL/TSB, volume settimanale, distribuzione d'intensità, EF e dinamiche delle corse facili, VO2 max
- ✅ Dashboard (pagina iniziale): prontezza, ultimi 7 giorni contro i 7 precedenti, ultima corsa, km per settimana
- ✅ Briefing settimanale per il Claude Project + sezione dedicata nelle istruzioni
- ✅ Trend delle dinamiche per fascia di ritmo (2026-12-26): cadenza, contatto al suolo e rapporto verticale per settimana in 4 fasce rispetto al passo gara (GAP); sotto 15 minuti nella settimana il punto è a bassa affidabilità

## Fase 3 · Verso Milano ✅ (2026-12-24)
- ✅ Race Predictor: VDOT dalle migliori prestazioni dentro le corse, VO2 max Garmin come VDOT, Tanda (volume e passo, 8 settimane); intervallo, accordo tra metodi, confronto con 3:30, andamento su 12 settimane, avvisi su lungo e volume
- ✅ Training Override: valutazione deterministica (segnali di recupero, diario, raccomandazione Garmin inserita a mano), alternativa a step pronta per Garmin Connect, scelta ed esito registrati, briefing "seconda opinione"
- ✅ Diario soggettivo (energia, sonno percepito, indolenzimento, dolore e zona, malattia, note) dentro valutazione e briefing settimanale
- Decisione: la Personal API è di sola lettura e i workout di Garmin Coach non si modificano. L'alternativa si inserisce a mano in Connect (via Bluetooth) o con gli Intervalli dell'orologio; niente librerie non ufficiali

## Fase 4 · Web e telefono 🔄
- ✅ Hosting scelto: Oracle Cloud Always Free (UE) + Tailscale (nessuna porta pubblica), guida in `docs/DEPLOY_ORACLE.md`
- ✅ PWA installabile (manifest, icone, service worker che non mette in cache i dati), navigazione da telefono
- ✅ Login a utente singolo (scrypt, cookie firmato, blocco dopo 5 errori), segreti da file sul server, Docker + pianificatore
- ⏳ Attivazione del server: la fa l'utente seguendo la guida (account Oracle, VM, Tailscale)
- ✅ Copia dei backup su Object Storage con PAR di sola scrittura, dopo il backup giornaliero e con `backup offsite` (2026-12-26); guida al passo 11 di `docs/DEPLOY_ORACLE.md`
- ⏳ Attivazione della copia esterna: la fa l'utente (bucket, regola di pulizia, PAR)

## Dopo Milano 🔵
- Planner adattivo, Workout Builder con export FIT via USB, multisport avanzato, DFA-α1, meteo, LLM integrato (opzionale)
