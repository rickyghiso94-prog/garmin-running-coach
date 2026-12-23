# Discovery: risposte e decisioni

Aggiornato: 2026-12-23

## Ambiente (PC Windows 11, 31 GB RAM)
- Installati: Python 3.14.4, Node 26.15.1, npm 11.21.3
- Mancano: git, Docker, uv, pnpm
- Cartella progetto: OneDrive personale `Progetti\garmin-running-coach` (backup cloud: il PC è già stato resettato una volta)

## Risposte dell'atleta
| Tema | Risposta |
|---|---|
| Orologio | Forerunner recente (255/265/955/965/970); modello esatto da confermare |
| Sensori | Fascia HRM-Pro/600 (running dynamics + HR affidabile) |
| Accesso dati | Decidere dopo la ricerca di fattibilità |
| Provider AI | Aperto; chiesta la stima dei costi |
| Mobile | **Vuole usare l'app anche dal cellulare.** Impatta il "local-first" del brief |

## Stima dei costi AI (listino Anthropic al 2026-12, $ per milione di token input/output)
Opus 5.6: 4/20 · Sonnet 5.6: 2/10 · Haiku 5.5: 0.10/0.50

Uso ipotizzato al mese: 30 analisi post-corsa, 15 valutazioni override, circa 100 domande in chat, 5 riepiloghi.
Totale circa 2.8M token in input e 0.4M in output.

| Modello | Costo stimato/mese |
|---|---|
| Opus 5.6 | circa $19 |
| Sonnet 5.6 | circa $9 |
| Haiku 5.5 | circa $0.50 |
| Mix (Sonnet per analisi e override, Haiku per la chat semplice) | circa $3-6 |

Il prompt caching riduce ancora il costo dell'input. È un'ASSUNZIONE da verificare con l'uso reale.
L'API si paga a consumo, separata dagli abbonamenti claude.ai.

## Decisioni del 2026-12-23
- **Gara obiettivo:** Maratona di Milano, domenica 4 aprile 2027 (circa 14 settimane). Tempo target da definire.
- **Piano:** Garmin Coach è già attivo per questa gara. L'app lo AFFIANCA (analisi e override) e non lo sostituisce prima di Milano.
- **Prima vertical slice:** analisi delle corse + coach.
- **Mobile:** da decidere insieme all'architettura.
- **Provider AI:** l'utente vorrebbe usare la licenza Claude Enterprise aziendale. Sconsigliato, motivi in chat del 2026-12-23. Da decidere.

## Integrazione Garmin: sintesi
Report completo in `research/garmin-integration-feasibility.md`.
- Garmin ha un'API Personal ufficiale (self-service, solo pull, uso personale). Va validata con una chiave reale.
- Training Readiness, Acute Load e Race Predictor non risultano disponibili via API: le metriche si calcolano in casa.
- Allenamenti sull'orologio: file FIT copiati via USB in `GARMIN\NewFiles` (via ufficiale).
- intervals.icu e Strava non sono ponti affidabili. garth è deprecato. python-garminconnect è ad alto rischio.

## Decisioni (seconda tornata)
- **Orologio:** Forerunner 265, con fascia HRM-Pro/600.
- **Obiettivo Milano 2027:** 3:30:00, cioè circa 4:58/km.
- **Planner:** NESSUN planner per Milano. Resta Garmin Coach.
- **Coach AI a costo zero:** l'app non chiama nessun LLM. Calcola le metriche ed esporta un riepilogo strutturato (Markdown/JSON) da analizzare in chat con Claude.
  - Il layer AI resta astratto, così un provider API potrà essere aggiunto in futuro.
  - L'utente ha scelto questa strada dopo aver sentito le riserve sull'uso della licenza aziendale per dati di salute personali.

## Chiave Garmin Personal API
- Si genera su https://connect.garmin.com/app/settings/personalApiToken
- Viene mostrata una sola volta. Durata a scelta: 30, 90, 180 o 365 giorni.
- Salvarla in Gestione credenziali di Windows, credenziale generica con indirizzo `garmin-personal-api` e utente `garmin`. Mai in file o in chat.
- Scambio con un access token (24 h, nessun refresh): `POST https://personal.connectapi.garmin.com/personalapitoken-service/personal-api/personal-api-key/token`, header `Authorization: ApiKey <key>`

## Domande aperte
- Accesso da mobile (si decide con l'architettura)
