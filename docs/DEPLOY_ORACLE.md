# App sul telefono: server gratuito Oracle Cloud + Tailscale

Scelta dell'utente (2026-12-24): **cloud gratuito UE**. Questa guida porta l'app su una macchina virtuale "Always Free"
di Oracle Cloud, raggiungibile **solo dai tuoi dispositivi** tramite Tailscale (rete privata, HTTPS), con login.

## Cosa cambia per i tuoi dati (leggilo prima)
- Dati di salute e chiave Garmin stanno su un server di **terzi** (Oracle), in una regione **UE** scelta da te.
  Il disco delle VM Oracle è cifrato a riposo; i backup dell'app sono cifrati con la tua passphrase.
- **Nessuna porta pubblica per l'app**: l'app ascolta solo sul server; da fuori ci arrivi soltanto con Tailscale
  dai dispositivi collegati al tuo account Tailscale. In più serve la password dell'app.
- Rischio da conoscere: Oracle può **recuperare le VM gratuite inattive** (uso CPU molto basso per 7 giorni). Per questo
  il server tiene 7 backup cifrati e ti conviene scaricarne uno ogni tanto (passo 10).
- Il PC aziendale **non serve**: tutto si fa dal browser (Oracle Cloud Shell) e dal telefono. Non installare Tailscale
  sul PC aziendale senza l'ok dell'IT.

## 1. Account Oracle Cloud (circa 15 minuti, da fare tu)
1. Su oracle.com/cloud/free crea l'account "Free Tier". Serve una carta di credito per la verifica: restando su risorse
   "Always Free" non paghi nulla.
2. **Home region**: scegli una regione UE (per esempio *Italy Northwest (Milan)* o *Germany Central (Frankfurt)*).
   Non si cambia più, e le risorse gratuite esistono solo lì.

## 2. Macchina virtuale
Console Oracle → Compute → Instances → Create instance:
- Image: **Ubuntu 24.04**.
- Shape: **VM.Standard.A1.Flex** (Ampere) con 1 OCPU e 6 GB, contrassegnata "Always Free eligible".
  Se risponde "out of capacity", riprova più tardi oppure usa **VM.Standard.E2.1.Micro** (anch'essa gratuita, più lenta).
- SSH keys: "Generate a key pair for me" e scarica la chiave privata sul **telefono o PC personale**; oppure, più
  semplice, usa **Cloud Shell** (icona `>_` in alto nella console) che si collega da browser.

## 3. Prima configurazione (da Cloud Shell o SSH)
```bash
ssh ubuntu@IP_PUBBLICO_DELLA_VM
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
sudo usermod -aG docker ubuntu && newgrp docker
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --ssh          # apri il link che stampa e accedi con il tuo account Tailscale
```
Nel pannello di Tailscale (login.tailscale.com → DNS) attiva **MagicDNS** e **HTTPS Certificates**.

## 4. Codice (repository privato, accesso in sola lettura)
```bash
ssh-keygen -t ed25519 -f ~/.ssh/github_deploy -N ""
cat ~/.ssh/github_deploy.pub     # GitHub → repo → Settings → Deploy keys → Add (senza "write access")
printf 'Host github.com\n  IdentityFile ~/.ssh/github_deploy\n' >> ~/.ssh/config
git clone git@github.com:rickyghiso94-prog/garmin-running-coach.git ~/running-coach
cd ~/running-coach
```

## 5. Segreti (file leggibili solo dal servizio; non finiscono nella cronologia della shell)
```bash
mkdir -p secrets data && chmod 700 secrets
read -rs -p "Chiave Garmin Personal API: " K && printf '%s' "$K" > secrets/garmin_api_key && unset K; echo
read -rs -p "Passphrase dei backup: " P && printf '%s' "$P" > secrets/backup_passphrase && unset P; echo
chmod 600 secrets/* && sudo chown -R 1000:1000 secrets data
```
Usa la **stessa passphrase** del PC: così i backup del PC e del server si aprono con la stessa chiave.

## 6. Avvio e password dell'app
```bash
docker compose up -d --build
docker compose exec app python -m running_coach auth set-password   # almeno 12 caratteri
```

## 7. Dati: prima sincronizzazione direttamente da Garmin (consigliata)
Il server scarica tutto da Garmin: nessun dato passa dal PC.
```bash
docker compose exec app python -m running_coach sync --since 2025-01-01
```
Poi, dall'app, rimetti le zone FC personalizzate in Impostazioni (se le avevi salvate).
Da quel momento ci pensa il servizio `scheduler`: sync e backup cifrato ogni giorno alle 9:00.

*Alternativa:* ripristinare un backup `.rcbak` del PC (`backup restore`) conserva anche le impostazioni, ma richiede
di copiare un file dal PC al server: non necessario.

## 8. Accesso HTTPS privato
```bash
sudo tailscale serve --bg 8765
tailscale serve status            # mostra l'indirizzo https://NOME.TAILNET.ts.net
```

## 9. Sul telefono
1. Installa l'app **Tailscale** e accedi con lo stesso account.
2. Apri l'indirizzo `https://NOME.TAILNET.ts.net` (Safari su iPhone, Chrome su Android) ed entra con la password.
3. Condividi → **Aggiungi alla schermata Home**: l'app si apre a tutto schermo come un'app installata.

## 10. Manutenzione
- Aggiornare: `cd ~/running-coach && git pull && docker compose up -d --build`
- Registro della sync giornaliera: `tail -n 30 data/logs/daily.log` (solo conteggi, nessun valore di salute)
- Backup: `ls data/backups`. Con la copia su Object Storage (passo 11) sono anche fuori dal server.
- Chiudere SSH pubblico: quando `tailscale ssh ubuntu@NOME` funziona, togli la regola di ingresso della porta 22
  nella Security List della VCN.
- Sul PC, quando il server funziona, puoi togliere la sync delle 9:
  `python -m running_coach schedule remove` (altrimenti restano due copie indipendenti).

## 11. Copia dei backup su Object Storage (circa 15 minuti, da fare tu)
Se Oracle recupera la VM, i backup che stanno solo sul server si perdono. Con questo passo il servizio copia ogni
giorno il backup cifrato anche in un **bucket privato** di Object Storage (gratuito fino a 20 GB in tutto; un backup
pesa circa 20-30 MB). L'app non usa credenziali dell'account: usa una **Pre-Authenticated Request (PAR)**, un URL che
permette solo di **scrivere** file nel bucket, non di leggerli né di elencarli. I file sono già cifrati con la tua
passphrase.

**a. Bucket privato** — Console Oracle → Storage → Buckets → *Create Bucket*:
- nome `running-coach-backup`, tier **Standard**, nella tua home region UE;
- lascia la visibilità **Private** (è il valore predefinito).

**b. Pulizia automatica dopo 60 giorni**
1. Prima serve un permesso per il servizio di Object Storage. Identity & Security → Policies → *Create Policy*
   nel compartment root, con questa regola (sostituisci la regione, per esempio `eu-milan-1` o `eu-frankfurt-1`):
   ```
   Allow service objectstorage-eu-milan-1 to manage object-family in tenancy
   ```
2. Nel bucket → *Lifecycle Policy Rules* → *Create Rule*: nome `cancella-dopo-60-giorni`, Lifecycle Action
   **Delete**, **60** giorni, stato Enabled.

**c. PAR di sola scrittura** — nel bucket → *Pre-Authenticated Requests* → *Create Pre-Authenticated Request*:
- Pre-Authenticated Request Target: **Bucket**;
- Access Type: **Permit object writes**;
- Expiration: una data lontana (per esempio tra un anno). Segnati in calendario la scadenza.

Oracle mostra l'URL **una volta sola**: copialo subito. Finisce con `/o/`. Trattalo come una password.

**d. Salvala sul server** (non finisce nella cronologia della shell):
```bash
cd ~/running-coach
read -rs -p "URL della PAR: " U && printf '%s' "$U" > secrets/backup_par_url && unset U; echo
chmod 600 secrets/backup_par_url && sudo chown 1000:1000 secrets/backup_par_url
git pull && docker compose up -d --build      # serve la versione dell'app con la copia esterna
```

**e. Verifica**
```bash
docker compose exec scheduler python -m running_coach backup run       # crea un backup adesso
docker compose exec scheduler python -m running_coach backup offsite   # e lo copia nel bucket
```
Deve rispondere `Copiato su Object Storage: running-coach-….rcbak`, e il file deve comparire nella console in
Bucket → Objects. Da quel momento la copia avviene da sola dopo il backup delle 9; nel registro trovi la riga
`copia esterna: …` (mai l'URL).

**Se smette di funzionare**: nel registro compare `copia esterna non riuscita (HTTP 404)` o `(HTTP 401)`. Di solito
la PAR è scaduta: creane una nuova (punto c) e risalvala (punto d, senza `git pull`). La copia non blocca mai
sync e backup.

**Ripristino da Object Storage**: la PAR non permette di leggere. Scarica il file dalla console (Bucket → Objects
→ ⋮ → Download), poi usa `backup restore` con la tua passphrase.
