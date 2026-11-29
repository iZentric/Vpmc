# Modifica fisierele serverului tau Minecraft din GitHub

Serverul e pe Pterodactyl (probabil prin hosting gen Zap-Hosting / PloxHost / PebbleHost / un panel propriu).
Nu ai nevoie de PC pornit, SSH sau file manager: tu editezi fisierele in acest repo, iar GitHub le urca pe server.

## Ce faci o singura data (5 minute)

### 1. Faci o cheie API in panoul Pterodactyl
- Intri in panoul serverului (linkul tau, ex. `https://panel.exemplu.ro`)
- Sus dreapta: **Account** → **API Credentials** → **Create API Key**
  - Atentie: e cea din contul tau de **client**, NU "Application API" (aia e doar pentru admin)
  - Permisiuni: **Files → Read + Write** (si restul pot ramane bifate, nu strica)
- Copiaza cheia (incepe de obicei cu `ptlc_`) si salveaza-o undeva sigur

### 2. Afli ID-ul serverului
Din linkul panoului: `https://panel.exemplu.ro/server/1a2b3c4d` → ID-ul e `1a2b3c4d`
(este asa-numitul *short UUID*; il gasesti si in lista de servere, fiecare are un link asemanator)

### 3. Pui setarile in GitHub (nu in cod!)
In acest repo: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| Secret | Valoare |
|---|---|
| `PTERO_URL` | `https://panel.exemplu.ro` (fara `/` la final) |
| `PTERO_SERVER` | `1a2b3c4d` (ID-ul de la pasul 2) |
| `PTERO_API_KEY` | cheia de la pasul 1 |

> Secrets nu pot fi citite de nimeni din repo, nici de mine. Nu le pune niciodata direct in fisiere.

## Cum modifici fisiere (partea rapida, de fiecare data)

1. Editi in repo fisierul dorit (ex. `files/server.properties`) — ori direct in browser pe GitHub (butonul ✏️), ori prin PR-uri facute de AI (Arena etc.)
2. Spui in `files.json` ce se urca si unde:

```json
{
  "files/server.properties": "/server.properties",
  "files/plugins/EssentialsX/config.yml": "/plugins/EssentialsX/config.yml"
}
```

3. **Actions** → **Pterodactyl** → **Run workflow** → `push` → Run
4. Gandit! Nu uita ca de obicei trebuie **restart la server** ca sa se aplice (de ex. `server.properties`, configurarile de plugin)

Vrei sa vezi ce e pe server inainte sa schimbi ceva? Ruleaza workflow-ul cu `list` (si directorul in campul `target`, ex. `/plugins`) sau cu `read` si calea fisierului.

## Cazul cel mai frecvent: server.properties

In repo, fisierul e `files/server.properties`. Workflow-ul il urca exact peste `/server.properties` de pe server.
Poti verifica rezultatul ruland din nou workflow-ul cu `read` si `target=/server.properties`.

## Merge si local, daca ai terminalul la indemana

```bash
export PTERO_URL=https://panel.exemplu.ro
export PTERO_SERVER=1a2b3c4d
export PTERO_API_KEY=ptlc_...
python3 ptero.py list /
python3 ptero.py read /server.properties
python3 ptero.py write /server.properties files/server.properties
python3 ptero.py push          # urca tot din files.json
```

## Daca ceva nu merge

| Eroare | Cauza cel mai probabil |
|---|---|
| `HTTP 401` | cheia e gresita / expirata. Refă-o in Account → API Credentials |
| `HTTP 403` | cheii ii lipseste `Files: Write`, sau ai folosit "Application API" in loc de "Account API" |
| `HTTP 404` | `PTERO_SERVER` gresit (trebuie ID-ul scurt din `/server/<ID>`) |
| `nu pot ajunge la ...` | `PTERO_URL` gresit sau panoul nu e accesibil public |

## Note de siguranta

- Cheia API poate face orice are bifat; daca vrei minim de risc, lasa bifat doar **Files**.
- Nu comite niciodata cheia in repo. Doar in Secrets.
- Workflow-ul poate rula doar cine are drept de scriere in repo.
