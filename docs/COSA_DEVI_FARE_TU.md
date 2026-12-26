# Cosa resta da fare a te

Questi passi li fai tu perché toccano segreti, account o password: non devono passare dalla chat.
Falli in quest'ordine.

> **Come copiare i comandi:** copia solo le righe *dentro* i blocchi di codice, non le righe
> ```` ```powershell ```` e ```` ``` ```` che li aprono e chiudono: PowerShell non le riconosce e dà un errore innocuo.

| # | Attività | Tempo | Dove |
|---|----------|-------|------|
| 1 | ✅ Creare la passphrase dei backup (fatto il 2026-12-26) | 5 min | PC, PowerShell |
| 2 | Aggiornare le istruzioni del Claude Project | 3 min | app (pagina Coach) + claude.ai |
| 3 | Attivare il server per il telefono | circa 1 ora | browser + telefono |
| 4 | Attivare la copia dei backup fuori dal server | 15 min | console Oracle + server |
| 5 | Togliere la sync delle 9 dal PC | 1 min | PC, PowerShell |

---

## 1. Passphrase dei backup (sul PC) ✅ fatto il 2026-12-26

Oggi la sync delle 9 salta il backup con l'avviso "passphrase non impostata". Per attivarlo:

1. Apri **PowerShell** (non serve come amministratore).
2. Esegui:
   ```powershell
   cd C:\dev\garmin-running-coach\backend
   .\.venv\Scripts\python.exe -m running_coach backup init
   ```
3. Il comando stampa una passphrase. **Copiala subito fuori dal PC**: in un gestore di password personale o su carta.
   Se il PC viene resettato di nuovo, senza passphrase i backup non si aprono.
4. Pulisci lo schermo con `Clear-Host`.
5. Fai il primo backup e verificalo:
   ```powershell
   .\.venv\Scripts\python.exe -m running_coach backup run
   .\.venv\Scripts\python.exe -m running_coach backup verify
   ```
   Il secondo comando deve rispondere con il numero di file letti, senza errori.

Da quel momento la sync delle 9 fa anche il backup cifrato in `OneDrive - Accenture\Backup\running-coach` (ultimi 7).
Non incollare la passphrase in chat né in un file dentro il repository.

## 2. Istruzioni del Claude Project (una volta, e dopo ogni aggiornamento delle istruzioni)

Le istruzioni sono cambiate con l'analisi completa della tecnica. Va rifatto il copia e incolla:

1. Avvia l'app: `.\.venv\Scripts\python.exe -m running_coach serve` e apri http://127.0.0.1:8765.
2. Vai in **Coach** → "Istruzioni del Project" → **Copia**.
3. Su claude.ai, con il tuo **account personale**, apri il Project "Running Coach" → Instructions → sostituisci tutto
   il testo con quello copiato → salva.

Uso quotidiano: dopo una corsa, apri la corsa → "Prepara briefing" → "Copia e apri Claude", e incolla in una nuova chat
del Project. La domenica fai lo stesso con il briefing settimanale.

## 3. Server per il telefono (Oracle Cloud + Tailscale)

Segui la guida passo per passo: [`DEPLOY_ORACLE.md`](DEPLOY_ORACLE.md). In breve:

1. Crea l'account Oracle Cloud Free Tier, con regione UE (Milano o Francoforte). Non si può cambiare dopo.
2. Crea la VM Ubuntu 24.04 "Always Free" (A1.Flex 1 OCPU / 6 GB, oppure E2.1.Micro).
3. Da **Cloud Shell** nel browser: installa Docker e Tailscale, clona il repository con una deploy key di sola lettura.
4. Salva nei file segreti la chiave Garmin e la **stessa passphrase del passo 1**.
5. `docker compose up -d --build`, poi imposta la password dell'app (almeno 12 caratteri).
6. Prima sync dal server: `docker compose exec app python -m running_coach sync --since 2025-01-01`.
7. `sudo tailscale serve --bg 8765`, poi sul telefono installa Tailscale, apri l'indirizzo `https://….ts.net` e
   aggiungi l'app alla schermata Home.

Usa il PC aziendale solo come browser: non installarci Tailscale senza l'ok dell'IT.
Se ti blocchi, scrivimi a che passo sei e cosa vedi sullo schermo (senza chiavi né password).

## 4. Copia dei backup fuori dal server

Oracle può recuperare le VM gratuite inattive: se succede, i backup che stanno solo sul server si perdono.
Questo passo li copia anche su Object Storage, gratuito fino a 20 GB. Fallo quando il server del passo 3 funziona.
La guida è nella sezione **11** di [`DEPLOY_ORACLE.md`](DEPLOY_ORACLE.md).

## 5. Togliere la sync delle 9 dal PC (quando il server funziona)

Con il server attivo, la sync sul PC diventa una seconda copia indipendente. Puoi toglierla:
```powershell
cd C:\dev\garmin-running-coach\backend
.\.venv\Scripts\python.exe -m running_coach schedule remove
```
Tienila se vuoi una copia dei dati anche sul PC.

---

## Da decidere con me (nessuna urgenza)

- **Zone FC**: controlla in Impostazioni che le zone corrispondano a quelle che usi sull'orologio. Influiscono
  sull'avviso "corsa facile troppo intensa" (vedi la nota di taratura in `ROADMAP.md`).
