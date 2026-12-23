# Garmin Running Intelligence: architettura e MVP

> Stato: **PROPOSTA, da approvare**. Data: 2026-12-23.
> Basata su: `PROJECT_BRIEF.md`, `discovery-notes.md`, `research/garmin-integration-feasibility.md`, `research/personal-api-validation.md`.

**Livelli di fiducia usati nel documento**
- 🟢 **Verificato:** testato sul tuo account.
- 🟡 **Assunzione:** ragionevole, ma non ancora provata.
- 🟠 **Da validare:** va testato prima di farci affidamento.
- 🔵 **Futuro:** fuori dall'MVP.

---

## 1. Contesto e vincoli

| Vincolo | Valore |
|---|---|
| Atleta | Maratoneta amatore, gioca anche a tennis e fa forza. Forerunner 265 con HRM-Pro. Usa Garmin da marzo 2026 |
| Obiettivo | **Maratona di Milano, 4 aprile 2027, in 3:30:00** (4:58/km). Mancano circa 14 settimane |
| Piano | **Garmin Coach**, già attivo. L'app lo affianca e non lo sostituisce prima di Milano |
| Coach AI | **Costo zero:** l'app non chiama nessun LLM. Calcola, spiega con regole deterministiche ed esporta un *briefing* da analizzare in chat con Claude, da un account personale |
| Dati | Garmin Personal API (ufficiale, solo lettura) 🟢. Storico completo da marzo 2026 🟢 |
| Lingua | Interfaccia in italiano |

### Le tue assunzioni che metto in discussione
1. **"Il coach AI dentro l'app".** Senza un LLM nell'app, la parte di apprendimento non sta nel modello ma **nei dati**: baseline personali, la tua risposta ai carichi, lo storico delle decisioni. È la parte più solida. L'LLM serve a interpretare e a fare da sparring partner, in chat.
2. **"Contraddire Garmin quando sbaglia".** Training Readiness e Training Status **non sono disponibili via API** 🟢 (rispondono 404). L'app non può leggere in automatico cosa ti consiglia Garmin. Nel Training Override inserirai tu la raccomandazione (circa 10 secondi). In compenso l'app costruisce una propria readiness trasparente.
3. **Rapporto carico acuto/cronico (ACWR) come predittore di infortuni.** Le evidenze sono deboli e contestate. Lo mostriamo come **andamento del carico**, mai come "rischio infortunio %".
4. **Potenza dal polso.** È un algoritmo proprietario Garmin: utile solo per i **tuoi trend**, non confrontabile con Stryd o con altri.
5. **Running dynamics.** Dipendono dal ritmo: correndo più forte il contatto al suolo si accorcia. Le confrontiamo **a parità di fascia di ritmo**, altrimenti i trend ingannano.
6. **Dove gira l'app.** Questo PC sembra aziendale (Windows Enterprise, OneDrive Accenture) ed è già stato resettato una volta. Va bene **per sviluppare**, non per tenere l'unica copia dei dati né per ospitare l'app per il telefono (vedi §3.4).

---

## 2. Cosa può fare l'app: capacità verificate

| Capacità | Fonte | Stato |
|---|---|---|
| Attività con riepilogo: carico, Training Effect, zone FC, potenza, GCT, oscillazione e rapporto verticale, lunghezza del passo, GAP | `search_activities` | 🟢 |
| FIT completo al secondo, con running dynamics | `download_activity` | 🟢 |
| **Workout Garmin Coach pianificato** per ogni corsa | `get_activity_workouts` | 🟢 |
| RPE e "feel" inseriti sull'orologio, compliance al workout | `get_activity` | 🟢 (campi presenti; serve verificare che siano valorizzati) |
| HRV notturna con baseline e stato, sonno, FC a riposo, Body Battery, SpO2, VO2 max | endpoint wellness | 🟢 |
| Stress | `get_daily_stress` | 🟢 (al massimo 14 giorni per richiesta) |
| Training Readiness, Training Status, Race Predictor, soglia del lattato | — | 🟢 **non disponibili** |
| HRV battito-battito in corsa (DFA-α1) | FIT `hrv_mesgs` | 🟠 serve "Registra HRV" attivo |
| Inviare workout all'orologio | FIT via USB in `GARMIN\NewFiles` | 🟠 non testato · 🔵 |
| Limiti di frequenza dell'API | non pubblicati | 🟡 sync prudente con backoff |

---

## 3. Architettura proposta

### 3.1 Schema

```
┌──────────────── Browser (PC) / PWA (telefono, fase 4) ─────────────────┐
│  React + TypeScript + Vite · ECharts · interfaccia in italiano          │
└───────────────────────────────▲─────────────────────────────────────────┘
                                │ HTTP/JSON (solo localhost nell'MVP)
┌───────────────────────────────┴─────────────────────────────────────────┐
│ Backend Python · FastAPI (serve anche il frontend compilato)            │
│                                                                         │
│  providers/   → interfaccia DataProvider                                │
│                 ├ GarminPersonalApiProvider  (primario)                 │
│                 └ FitFolderProvider          (import manuale di FIT)    │
│  ingest/      → sync incrementale, archivio dei payload grezzi          │
│  analytics/   → FUNZIONI PURE e testate: carico, decoupling, EF,        │
│                 baseline, previsioni (nessun LLM)                       │
│  insights/    → regole deterministiche → testi spiegati in italiano     │
│  briefing/    → export Markdown "per Claude" (dati minimizzati)         │
│  api/         → endpoint REST                                           │
└───────────────────────────────▲─────────────────────────────────────────┘
                                │
   SQLite (dati + derivati) · file FIT originali · JSON grezzi
   in %LOCALAPPDATA%\garmin-running-coach  →  backup cifrato (§3.3)
   Segreti: Gestione credenziali di Windows (keyring)
```

### 3.2 Scelte tecnologiche e compromessi

| Strato | Scelta | Perché | Alternative scartate |
|---|---|---|---|
| Backend | **Python 3.14 + FastAPI** | Il client Garmin ufficiale e il FIT SDK ufficiale sono in Python 🟢. Per le analisi l'ecosistema migliore è numpy/pandas. Le funzioni pure sono facili da testare | **Next.js full-stack:** un solo linguaggio, ma parsing FIT e analisi in JS sono più deboli e il client ufficiale andrebbe riscritto |
| Database | **SQLite** + SQLAlchemy 2 + Alembic | Un solo file, nessun server, backup banale. Il volume è piccolo: circa 150 attività e 365 giorni all'anno | **PostgreSQL:** inutile per un solo utente; da rivalutare solo per il multi-utente 🔵 |
| Dati al secondo | Tabella `activity_stream` in SQLite, con il FIT originale sempre conservato | Circa 3.000 righe per corsa, quindi circa 0,5 milioni all'anno: SQLite regge senza problemi. Dal FIT si può sempre ricalcolare | Parquet: più efficiente ma aggiunge complessità; lo si adotta se servirà |
| Parsing FIT | **garmin-fit-sdk** (ufficiale) | Mantenuto, legge e scrive (servirà per esportare workout) 🟢 | fitparse (fermo dal 2020), fitdecode (alternativa valida) |
| Frontend | **React + TypeScript + Vite**, SPA servita da FastAPI | Nessun bisogno di rendering lato server: un solo utente, dietro login. Build statica e un solo processo da avviare | Next.js: SSR e routing server non servono e aggiungono un secondo runtime in produzione |
| Grafici | **Apache ECharts** | Regge serie da migliaia di punti (tracce al secondo) e grafici di dashboard con una sola libreria | Recharts (lento con molti punti) + uPlot (due librerie) |
| Mobile | **PWA** (fase 4) | Si installa su iPhone e Android, senza store | App nativa o React Native 🔵 |
| Sync | Comando `sync` + **Utilità di pianificazione di Windows** (e pulsante "Sincronizza ora") | Semplice e robusto, gira anche ad app chiusa | Scheduler interno (gira solo se il server è acceso) |
| Segreti | **keyring** → Gestione credenziali di Windows 🟢 | Mai chiavi in file o nei log | File `.env` |

### 3.3 Dati, sicurezza e backup (la lezione del reset)
- **Dati operativi** in `%LOCALAPPDATA%\garmin-running-coach\`: database, FIT e JSON grezzi. Mai in cartelle sincronizzate in chiaro.
- **Backup automatico cifrato** dopo ogni sync verso l'OneDrive personale: un archivio unico con database, FIT e JSON, cifrato con una passphrase.
  - La passphrase sta in Gestione credenziali **e** in una copia tua fuori dal PC (password manager personale). Senza quella copia, un altro reset renderebbe il backup illeggibile.
- **Codice:** repository git con **copia remota privata** su GitHub o simile, account personale. Solo codice e documenti, **mai dati**. Va installato git.
- **App esposta solo su `localhost`** finché non si decide l'hosting. Quando sarà raggiungibile da fuori: autenticazione obbligatoria.
- **Log:** mai valori di salute né token. Solo ID e conteggi.
- **Briefing per Claude:** dati minimizzati.
  - Niente GPS, nome, ID Garmin o località.
  - Solo aggregati e serie ridotte (per esempio un valore ogni km).
  - Prima di copiarlo vedi sempre esattamente cosa contiene.

### 3.4 Accesso dal telefono: decisione rimandata alla fase 4
| Opzione | Costo | Pro | Contro |
|---|---|---|---|
| **A. Mini-server in casa** (PC personale, mini-PC o Raspberry Pi) + Tailscale | 0 €/mese (eventuale hardware una tantum) | I dati restano a casa, accesso privato | Serve un dispositivo sempre acceso |
| **B. Piccolo server cloud UE** (VPS in UE) + Tailscale o HTTPS con login | circa 4-6 €/mese (esistono anche tier gratuiti, meno affidabili) | Sempre raggiungibile, sync 24/7 | Dati su un server di terzi in UE: serve cifratura del disco e dei backup |
| C. Questo PC + Tailscale | 0 € | — | **Sconsigliata:** PC aziendale, policy IT, già resettato, non sempre acceso |

Raccomandazione: **A** se hai un dispositivo in casa, altrimenti **B**. L'architettura è identica in tutti i casi.

---

## 4. Modello dati (prima versione)

| Tabella | Contenuto principale |
|---|---|
| `athlete` | profilo, FC massima e a riposo di riferimento, zone, preferenze |
| `goal_race` | Milano 2027-04-04, 42,195 km, obiettivo 3:30:00 |
| `race_result` | gare ufficiali passate: data, distanza, tempo, condizioni |
| `activity` | ID del provider, inizio (locale e UTC), sport, gruppo (corsa, tennis, forza…), durata, distanza, riepilogo (FC, potenza, dinamiche, TE, carico Garmin), percorso del FIT, `source` |
| `activity_lap` | lap e split dal FIT |
| `activity_stream` | serie al secondo: tempo, distanza, velocità, FC, cadenza, potenza, altitudine, GCT, oscillazione verticale, rapporto verticale, lunghezza del passo |
| `planned_workout`, `planned_step` | workout Garmin Coach associato: tipo di step, durata, target |
| `workout_compliance` | confronto step per step tra pianificato ed eseguito |
| `activity_feedback` | RPE e feel (da Garmin o inseriti a mano), note |
| `daily_wellness` | data, FC a riposo, HRV media notturna, baseline e stato HRV, sonno (durata, punteggio, fasi), Body Battery, stress, SpO2, VO2 max, peso |
| `subjective_log` | readiness percepita, indolenzimento, dolore (zona e intensità), malattia, note |
| `derived_activity` | decoupling, EF, distribuzione d'intensità, GAP, flag di qualità del dato, `algo_version` |
| `derived_daily` | carico acuto e cronico, forma (TSB), monotonia, componenti della readiness, `algo_version` |
| `prediction` | data, distanza, modello, intervallo basso/centrale/alto, input usati |
| `override_decision` 🔵 | raccomandazione Garmin, alternativa scelta, valutazione, esito |
| `raw_payload` | endpoint, chiave, data di download, JSON originale (permette di riprocessare tutto) |
| `sync_state` | ultimo sync per endpoint, errori |

Principi del modello:
- Il **dato grezzo è sempre conservato**: i derivati portano `algo_version` e si possono ricalcolare.
- I dati simulati o mancanti sono marcati esplicitamente.

---

## 5. Metodologia analitica

Regola: **ogni numero viene da una funzione testata in `analytics/`**. Le regole di `insights/` producono testi spiegati; Claude, in chat, interpreta e basta.

| Metrica | Metodo | Affidabilità e note |
|---|---|---|
| **Carico acuto e cronico, forma** | Media esponenziale del carico per attività (Garmin `activityTrainingLoad`): acuto τ=7 giorni, cronico τ=42 giorni, forma = cronico − acuto | 🟡 Il carico Garmin è proprietario ma coerente sulle tue attività. Controllo incrociato con il TRIMP di Banister dalla FC |
| **Carico soggettivo** | sRPE = RPE × minuti (Foster) | 🟢 se l'RPE viene inserito con regolarità |
| **Distribuzione d'intensità** | % di tempo in Z1-2, Z3 e Z4-5 per settimana e per blocco; confronto con un modello piramidale o polarizzato | 🟡 Dipende dalle zone: oggi sono quelle Garmin. La soglia del lattato non è disponibile via API, la possiamo inserire noi o stimare da un test |
| **Decoupling aerobico (Pa:HR)** | Solo corse continue di almeno 45 minuti: esclusi i primi 10 minuti, confronto tra le due metà del rapporto GAP/FC. Sotto il 5% è buono | 🟢 Con la fascia HRM-Pro la FC è affidabile. Esclusi intervalli e corse con soste |
| **Efficiency Factor** | GAP / FC media sulle corse facili, trend nel tempo | 🟡 Sensibile a caldo e disidratazione |
| **Running dynamics** | Trend di GCT, oscillazione verticale, rapporto verticale e lunghezza del passo **per fascia di ritmo** | 🟢 Dati da fascia; il confronto va fatto a parità di ritmo |
| **Potenza** | Solo trend personali, potenza e FC sulle corse facili | 🟡 Algoritmo proprietario |
| **VO2 max** | Trend della stima Garmin, mai usato da solo | 🟡 Distorto da caldo, sentieri, FC al polso |
| **Readiness propria** | Scostamenti dalla **tua** baseline: lnRMSSD (media mobile a 7 giorni rispetto alla baseline a 60 giorni ± SD), FC a riposo, sonno, forma, sessioni intense nelle ultime 48-72 ore, dati soggettivi. Output: semaforo **più i fattori che lo determinano** | 🟡 Basata sulla letteratura (Plews, Kiviniemi). Servono almeno 21 giorni di dati, altrimenti "dati insufficienti" |
| **Previsione maratona** | Insieme di più modelli trasparenti: (1) Riegel da gare e best effort recenti; (2) VDOT di Daniels; (3) **Tanda** dai km settimanali e dal ritmo medio delle ultime 8 settimane; (4) VO2 max Garmin solo come confronto. Output: **intervallo**, con lo scarto dal target 3:30 | 🟠 Calibrare sulle tue gare. Riegel tende a sottostimare in maratona i runner con volume basso |
| **Pianificato vs eseguito** | Allineamento step per step tra target del workout e lap del FIT | 🟢 I dati ci sono |

Le formule si validano con **test automatici su dati sintetici**: casi calcolati a mano e valori di riferimento dalla letteratura. Solo dopo si usano i dati reali.

---

## 6. Il coach a costo zero: come funziona
1. **Dentro l'app:** gli *insight* deterministici, cioè regole esplicite che spiegano i numeri. Esempi:
   - "Decoupling 7,1% sul lungo (soglia 5%): resistenza aerobica ancora da consolidare."
   - "FC a riposo +6 bpm sulla baseline per 3 giorni."
2. **Pulsante "Prepara briefing per Claude"** su una corsa, una settimana o una domanda di override. Genera un Markdown compatto con:
   - il profilo dell'atleta, l'obiettivo Milano e le settimane alla gara;
   - le baseline, i dati della sessione o del periodo, il confronto tra pianificato ed eseguito;
   - gli insight calcolati, con il loro livello di fiducia;
   - le domande guida.

   Copi il testo e lo incolli in chat.
3. **Progetto Claude personale:** un testo di istruzioni fisse, fornito dall'app, con il ruolo di coach, la metodologia, i limiti e le regole di sicurezza. Lo metti una volta sola nel Project. Le risposte restano coerenti tra una sessione e l'altra.
4. **Più avanti** 🔵: il modulo `briefing/` è già il punto in cui si potrà collegare un provider LLM via API, se un giorno lo vorrai.

---

## 7. MVP e priorità

### 7.1 Valutazione delle funzioni
| Funzione | Valore per Milano | Fattibilità | Complessità | Fase |
|---|---|---|---|---|
| Sync e archivio dati | prerequisito | 🟢 | M | 1 |
| Analisi della corsa (dettaglio, grafici, pianificato vs eseguito, insight, briefing) | **Alto** | 🟢 | M | **1** |
| Dashboard Recupero (HRV, FC a riposo, sonno rispetto alla baseline) | Alto | 🟢 | S | 2 |
| Performance (carico, distribuzione d'intensità, trend di EF e dinamiche) | Alto | 🟢 | M | 2 |
| Briefing settimanale per Claude | Alto | 🟢 | S | 2 |
| Race Predictor con il target 3:30 | Alto | 🟡 | M | 3 |
| Training Override (valutazione deterministica + briefing) | Medio-alto | 🟡 | M | 3 |
| Diario soggettivo (dolori, readiness, malattia) | Medio | 🟢 | S | 3 |
| PWA e hosting per il telefono | Medio | 🟢 | M | 4 |
| Workout Builder + export FIT via USB | Basso prima di Milano | 🟠 | M | 🔵 dopo Milano |
| Planner adattivo | Escluso per Milano | 🟡 | L | 🔵 dopo Milano |
| Coach LLM integrato | — | 🟢 | M | 🔵 opzionale |

### 7.2 Fasi e tempi indicativi (rispetto a Milano)
| Fase | Contenuto | Obiettivo di data |
|---|---|---|
| **0 · Fondamenta** | git e repository remoto, struttura del progetto, `CLAUDE.md`, `ROADMAP.md`, dati sintetici di test | inizio gennaio |
| **1 · Vertical slice "Analisi corsa"** | Sync delle attività e dei FIT da marzo, elenco attività, pagina della corsa (ritmo, FC, potenza, dinamiche, zone, split, pianificato vs eseguito), decoupling, EF e GAP, insight, **briefing della corsa** | metà gennaio |
| **2 · Recupero e Performance** | Sync wellness, baseline, Dashboard, Recupero, carico e forma, distribuzione d'intensità, briefing settimanale | fine gennaio |
| **3 · Verso Milano** | Race Predictor (intervallo rispetto a 3:30), Training Override, diario soggettivo | metà febbraio, prima del blocco specifico e del taper |
| **4 · Mobile** | Decisione sull'hosting (§3.4), PWA, login | febbraio-marzo |
| **Dopo Milano** | Planner, Workout Builder, multisport avanzato, DFA-α1, meteo | 🔵 |

Navigazione dell'MVP:
- **dalla fase 1:** Dashboard, Attività, Coach (briefing), Impostazioni;
- **dalla fase 2:** Performance, Recupero;
- **dalla fase 3:** Race Predictor e Training Override;
- **dopo Milano:** Piano e Workout Builder, al momento nascosti.

---

## 8. Costi e complessità
| Voce | Costo |
|---|---|
| Garmin Personal API | 0 € 🟢 |
| Coach (chat Claude con account personale) | 0 € con il piano gratuito; opzionale un piano a pagamento personale |
| Esecuzione locale (fasi 0-3) | 0 € |
| Hosting per il telefono (fase 4) | 0 € (dispositivo di casa) oppure circa 4-6 €/mese (VPS UE) |
| Repository remoto privato | 0 € |
| **Totale ricorrente nell'MVP** | **0 €**, al massimo circa 6 €/mese dalla fase 4 con il cloud |

Complessità stimata: fase 1 **M**, fasi 2 e 3 **M**, fase 4 **M**. Il rischio tecnico principale è il cambio di policy Garmin (tre cambi nel 2026). È mitigato da tre cose:
- l'astrazione `DataProvider`;
- l'archivio dei dati grezzi;
- l'import manuale dei FIT come ripiego.

---

## 9. Decisioni da approvare
1. **D1 · Stack:** FastAPI + SQLite + React/Vite/TypeScript + ECharts, servito come un solo processo.
2. **D2 · Codice:** installare git, spostare il progetto in `C:\dev\garmin-running-coach` (`node_modules` e `.git` dentro OneDrive creano problemi di sincronizzazione) e collegare un repository remoto **privato** su un account personale. Solo codice e documenti.
3. **D3 · Dati e backup:** dati in `%LOCALAPPDATA%` e backup cifrato automatico sull'OneDrive personale, con la passphrase salvata anche fuori dal PC.
4. **D4 · Coach:** insight deterministici più briefing per un Progetto Claude personale.
5. **D5 · Ambito e ordine:** fasi 0-4 come al §7.2; planner e workout builder dopo Milano.
6. **D6 · Mobile:** si decide in fase 4. Domanda da subito: hai un PC o un dispositivo personale in casa che può restare acceso?
