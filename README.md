# Vpmc — serverul Minecraft, controlat din GitHub

Serverul rulează pe **Pterodactyl** (hosting gen Zap-Hosting / PloxHost / PebbleHost / panel propriu).
Cu repo-ul ăsta nu ai nevoie de PC, SSH sau file manager: **editezi fișierele aici, iar GitHub le urcă pe server** — și poți trimite comenzi în consolă, restarta, opri/porni, descărca jar-uri direct pe nod etc.

## Cum funcționează (pe scurt)

```
 tu editezi files/...  ──push──▶  GitHub Actions  ──API──▶  panel Pterodactyl  ──▶  server
        (browser/AI)                (runner, ~15s)                (Wings)
```

- **Sync automat**: la fiecare push pe `main` care atinge `files/**` sau `files.json`, se urcă **doar fișierele modificate** din commit.
- **Restart inteligent**: dacă s-a schimbat ceva din `restart_when` (`/server.properties`, `/plugins/**`, …), serverul e restartat automat și se așteaptă să fie `running`; apoi rulează `command` din `files.json`.
- **Trigger instant din telefon/script**: `./trigger.sh restart`, `./trigger.sh cmd "say hi"`, `./trigger.sh pull <url> /plugins`.
- **Pauză/resume**: workflow-ul **Pause** (buton) + opțional un `cron` care îl pornește la o oră fixă.

## Ce faci o singură dată (~5 minute)

### 1. Cheie API în Pterodactyl
Panel → **Account** → **API Credentials** → **Create API Key**.
Bifează: **Files** (Read + Write), **Control** (console/start/stop/restart), **Backups** dacă vrei.
⚠️ E cheia din contul de **client** (pagina ta), nu „Application API" (aia e de admin și n-are acces la server).

### 2. ID-ul serverului
Pe panelul tău (**Viper-MC**, `http://169.58.65.236`) intri și deschizi serverul; URL-ul arată ca
`http://169.58.65.236/server/1a2b3c4d` → ID-ul e `1a2b3c4d`.
Dacă ai **un singur** server pe cont, poți sări peste `PTERO_SERVER` — scriptul îl detectează singur.

> **Verificare rapidă**: după ce pui `PTERO_API_KEY`, rulează workflow-ul cu comanda **`doctor`** —
> îți spune în clar dacă cheia merge, ce servere vede, ce permisiuni are și dacă API-ul de fișiere răspunde.

### 3. Secrete în GitHub
Repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**:

| Secret | Valoare | Obligatoriu |
|---|---|---|
| `PTERO_API_KEY` | `ptlc_...` cheia de la pasul 1 | **DA** |
| `PTERO_SERVER` | `1a2b3c4d` (dacă ai mai multe servere pe cont) | nu* |
| `PTERO_URL` | `http://169.58.65.236` (e deja implicit în cod) | nu |

\* dacă ai un singur server pe cont, e detectat automat.

> Secretele nu pot fi citite de nimeni din repo, nici de AI. Nu le pune niciodată în fișiere.

## Cum modifici ceva (partea de zi cu zi)

1. Editezi în repo, ex. `files/server.properties` (browser: butonul ✏️; sau ceri AI-ului un PR — orice merge pe `main` declanșează sync-ul).
2. (opțional) adaugi corespondența în `files.json` dacă e un fișier nou.
3. Push → gata. În tab **Actions → Pterodactyl** vezi exact ce s-a urcat, iar dacă a fost nevoie, restartul.

`files.json` complet:

```json
{
  "files": {
    "files/server.properties": "/server.properties",
    "files/plugins/EssentialsX/config.yml": "/plugins/EssentialsX/config.yml"
  },
  "restart_when": ["/server.properties", "/plugins/**", "/config/**", "/world/datapacks/**"],
  "command": "say Serverul a fost actualizat din GitHub!"
}
```

## Butoane și comenzi rapide

**Tab Actions → Pterodactyl → Run workflow** — câmpul `command`:

| comandă | target | ce face |
|---|---|---|
| `doctor` | — | verifică cheia + serverul + permisiunile (rulează-l primul) |
| `push` | — | urcă fișierele din `files.json` |
| `status` | — | stare, RAM/CPU, uptime, adresa de conectare |
| `list` | `/plugins` | ce e pe server în directorul respectiv |
| `read` | `/logs/latest.log` | afișează un fișier |
| `logs` | `80` | ultimele linii din `logs/latest.log` |
| `cmd` | `say Salut!` | trimite comandă în consolă |
| `restart` / `start` / `stop` / `kill` | — | controlul puterii |
| `pull` | `https://.../Plugin.jar` + target2 `/plugins` | **nodul descarcă singur jar-ul** (rapid, fără upload prin GitHub) |
| `mkdir` / `rm` / `mv` | calea (și a doua cale la `mv`) | operații pe fișiere |
| `zip` / `unzip` | `/nume.zip` | arhivează / dezarhivează |

**Trigger instant** (fără să intri în GitHub):

```bash
# o dată: pune token-ul într-un fișier
cat > ~/.ptero-sync <<'EOF'
GH_TOKEN=github_pat_...      # fine-grained, doar Actions: Read and write pe acest repo
REPO=iZentric/Vpmc
EOF
chmod 600 ~/.ptero-sync

./trigger.sh                 # sync
./trigger.sh restart         # restart
./trigger.sh cmd "say yo"    # consolă
./trigger.sh pull https://cdn.../EssentialsX.jar /plugins
```

Pe telefon: faci o **scurtătură iOS / widget Android** care deschide un URL — vezi secțiunea de mai jos. Cel mai simplu: deschizi `https://github.com/iZentric/Vpmc/actions/workflows/pterodactyl.yml` → **Run workflow** (merge și din browserul telefonului).

## Opțional: porește/oprește serverul ca să economisești resurse

Workflow-ul **Pause** are butoane `pause` / `resume` / `toggle`.
În `.github/workflows/pause.yml` există un `cron` comentat — dacă vrei ca serverul să pornească singur la o oră fixă (ex. 11:00 RO = 09:00 UTC), decomentează linia:

```yaml
schedule:
  - cron: "0 9 * * *"   # pornește zilnic la 11:00 ora României (iarna)
```

> Notă: GitHub poate întârzia cron-urile cu câteva minute și nu garantează ora exactă.

## Rulare locală (dacă ai terminal)

```bash
export PTERO_URL=https://panel.exemplu.ro PTERO_API_KEY=ptlc_... PTERO_SERVER=1a2b3c4d
python3 ptero.py status
python3 ptero.py list /plugins
python3 ptero.py logs 100
python3 ptero.py pull https://cdn.modrinth.com/.../LuckPerms.jar /plugins
python3 ptero.py push files.json --restart always
```

## Dacă ceva nu merge

| Eroare | Cauză |
|---|---|
| `HTTP 401` | cheie greșită/expirată → refă API Key |
| `HTTP 403` | cheii îi lipsesc permisiuni (Files write / Control / Console) sau ai folosit „Application API" |
| `HTTP 404` | `PTERO_SERVER` greșit sau calea nu există |
| `nu pot ajunge la ...` | `PTERO_URL` greșit / panelul nu e public |
| `Server Offline (400)` la `cmd` | serverul e oprit — dă `start` întâi |
| Actions nu are butonul „Run workflow" | workflow-ul trebuie să fie pe branch-ul `main` |

## Siguranță

- Cheia API poate face tot ce ai bifat — lasă bifat minimul necesar (Files + Control + Console).
- Nu comite cheia. Doar în GitHub Secrets.
- `files.json` nu urcă fișiere care nu-s în repo; `rm` e permanentă — fă un backup înainte (`zip /backup-$(date +%F).zip /world`).
