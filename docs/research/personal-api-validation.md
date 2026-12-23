# Validazione della Garmin Personal API con l'account reale

Data: 2026-12-23. Orologio Forerunner 265 con HRM-Pro.
Client `garmin-connect-personal-api-python` 1.1.0 e `garmin-fit-sdk` 21.223.0.
Script in `spike/`. Dati grezzi solo sul PC, in `%LOCALAPPDATA%\garmin-running-coach\spike-data`.

Livelli di fiducia:
- **VERIFICATO:** testato sull'account reale.
- **DA CONFERMARE:** non ancora testato.

## Disponibile (VERIFICATO)
| Area | Endpoint | Contenuto utile |
|---|---|---|
| Attività (elenco) | `search_activities` | Training Load per attività, Training Effect aerobico e anaerobico, FC media e massima, tempo nelle 5 zone FC, potenza media e massima, GCT, bilanciamento GCT, oscillazione e rapporto verticale, lunghezza del passo, cadenza, velocità corretta per pendenza (GAP), split migliori, frequenza respiratoria, variazione di Body Battery |
| Attività (dettaglio) | `get_activity` | Split, sensori usati, **compliance al workout, feel e RPE inseriti sull'orologio** (`directWorkoutComplianceScore`, `directWorkoutFeel`, `directWorkoutRpe`) |
| Workout pianificato | `get_activity_workouts` | Il workout Garmin Coach associato alla corsa, con step e target: **si può confrontare il pianificato con l'eseguito** |
| File FIT | `download_activity` | ZIP con il FIT originale. Tutti i campi di running dynamics e potenza per secondo. **Non è stato ripulito:** ci sono 8, 9 e 2 campi non documentati in record, session e lap (smentisce l'ipotesi del report precedente) |
| Sonno | `get_daily_sleep(_summaries)` | Fasi, punteggi, FC e respirazione notturne, SpO2, `sleepNeed` con aggiustamenti per HRV e allenamento |
| HRV | `get_daily_hrv(_summaries)` | Media notturna, baseline, stato, media settimanale, letture ogni 5 minuti |
| FC a riposo | `get_daily_heart_rate` | FC a riposo e media degli ultimi 7 giorni |
| Body Battery | `get_daily_body_battery` | Caricata, consumata ed eventi |
| Stress | `get_daily_stress` | Valori giornalieri. **Intervallo massimo tra 14 e 28 giorni** (28 giorni → HTTP 400) |
| VO2 max | `get_daily_vo2_max` | Serie giornaliera (`generic`): 9 valori in 30 giorni |
| Zone FC | `get_heart_rate_zones` | Soglie delle zone, FC massima e a riposo usate. `lactateThresholdHeartRateUsed` = null |
| Altro | `daily_summaries`, `spo2`, `weight`, `fitness_age` | Ok |

## Non disponibile (VERIFICATO: HTTP 404 sull'API Personal)
Training Readiness, Training Status (compreso Acute Load), Race Predictor, Endurance Score, Hill Score, soglia del lattato.
→ Le metriche equivalenti si calcolano in casa, in modo trasparente:
- carico acuto e cronico partendo dal Training Load per attività;
- readiness da HRV, FC a riposo, sonno e carico;
- previsioni gara dai nostri modelli.

## Limiti dello storico
- Attività raggiungibili: 142, **dal 2026-03-06**. Corsa 114, tapis roulant 10, tennis 10, HIIT 3, sci 3, forza 2.
- HRV e sonno di 1, 2 e 3 anni fa: vuoti.
- CONFERMATO dall'utente: usa Garmin da marzo 2026, quindi lo storico è completo. Il bulk export non serve.

## Da fare / note
- Intervalli RR durante la corsa: 0 righe. Per avere l'HRV in corsa (per esempio DFA-α1 per stimare la soglia aerobica) bisogna attivare "Registra HRV" sull'orologio e usare la fascia. Facoltativo, è un'idea per il futuro.
- `wellness_activity_summaries`: risposta vuota, non serve.
- Token: dura 24 h, in cache in `%LOCALAPPDATA%\garmin-running-coach\bearer-token-cache.json`.
- L'invio di workout all'orologio non è stato testato (via prevista: file FIT via USB).
