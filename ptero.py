#!/usr/bin/env python3
"""
ptero.py - Controleaza serverul Minecraft (Pterodactyl) din GitHub sau terminal.

Doar biblioteca standard Python. Configurare (o singura data):
  PTERO_URL      = https://panoul-tau.ro   (fara / la final)
  PTERO_SERVER   = id-ul scurt din URL (/server/<ID>); optional daca ai un singur server
  PTERO_API_KEY  = cheia din Account -> API Credentials (Files + Console + Control)

Comenzi:
  status                      stare, uptime, RAM/CPU, adresa de conectare
  list [dir]                  continutul unui director (implicit /)
  read <fisier>               afiseaza un fisier
  logs [n]                    ultimele n linii din logs/latest.log (implicit 40)
  write <remote> <local>      urca un fisier local peste unul de pe server
  upload <local> <dir>        urca un fisier local in directorul dat
  download <remote> <local>   descarca un fisier de pe server
  pull <url> <dir> [nume]     serverul descarca direct un URL (rapid pentru jar-uri)
  push [config] [--changed] [--restart auto|always|never]
                              urca fisierele din config (implicit files.json)
  restart|start|stop|kill     controlul puterii
  cmd <comanda...>            trimite comanda in consola serverului
  mkdir <dir>                 creaza director
  rm <cale...>                sterge fisiere/directoare
  mv <de_la> <la>             redenumeste/muta
  zip <nume_arhiva> <cale...> arhiveaza
  unzip <arhiva> [dir]        dezarhiveaza

Config (files.json) - forma completa:
  {
    "files": {"files/server.properties": "/server.properties"},
    "restart_when": ["/server.properties", "/plugins/**"],
    "command": "say Serverul a fost actualizat din GitHub!"
  }
Forma scurta (doar maparea) e acceptata: {"files/server.properties": "/server.properties"}
"""

import fnmatch
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# Panoul Viper-MC (Pterodactyl). Nu e secret - poate sta linistit in cod.
DEFAULT_PTERO_URL = "http://169.58.65.236"

PTERO_URL = (os.environ.get("PTERO_URL") or DEFAULT_PTERO_URL).rstrip("/")
PTERO_SERVER = os.environ.get("PTERO_SERVER", "").strip()
PTERO_API_KEY = os.environ.get("PTERO_API_KEY", "").strip()
CHANGED_FILE = os.environ.get("CHANGED_FILE", "").strip()

DEFAULT_RESTART_WHEN = ["/server.properties", "/plugins/**", "/config/**", "/world/datapacks/**"]

HEADERS = {
    "Authorization": f"Bearer {PTERO_API_KEY}",
    "Accept": "application/vnd.pterodactyl.v1+json",
    "User-Agent": "vpmc-ptero/2.0",
}


def die(msg: str) -> None:
    print(f"EROARE: {msg}", file=sys.stderr)
    sys.exit(1)


def info(msg: str) -> None:
    print(f"  {msg}")


def check_env(need_server: bool = True) -> None:
    missing = [n for n, v in (("PTERO_API_KEY", PTERO_API_KEY),) if not v]
    if missing:
        die("lipseste PTERO_API_KEY. Fa o cheie pe panel: Account -> API Credentials -> "
            "Create API Key, apoi pune-o in GitHub: Settings -> Secrets and variables -> Actions")


def api(method: str, path: str, params=None, body=None,
        content_type: str = "application/json", ignore_errors: bool = False):
    """Cerere catre API. path e relativ la /api/client. body poate fi dict/bytes/str."""
    url = f"{PTERO_URL}/api/client{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    if body is None or isinstance(body, bytes):
        data = body
    elif isinstance(body, str):
        data = body.encode("utf-8")
    else:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method, headers=dict(HEADERS))
    if data is not None:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            content = resp.read()
            head = content[:200].lstrip().lower()
            if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
                die(f"panelul {PTERO_URL} a raspuns cu o pagina HTML in loc de API. "
                    "Verifica PTERO_API_KEY si PTERO_URL.")
            return content
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1000]
        if ignore_errors:
            return None
        hint = ""
        if e.code == 401:
            hint = " -> cheia API e gresita/expirata"
        elif e.code == 403:
            hint = " -> cheii ii lipsesc permisiuni (Files/Control/Console)"
        elif e.code == 404:
            hint = " -> PTERO_SERVER gresit sau calea nu exista"
        elif e.code == 400:
            hint = " -> actiune nepermisa in starea actuala a serverului"
        where = "API" if path == "" else path
        die(f"{method} {where} a esuat (HTTP {e.code}){hint}: {detail}")
    except urllib.error.URLError as e:
        die(f"nu pot ajunge la {PTERO_URL}: {e.reason}")
    return None


def get_json(method: str, path: str, params=None, body=None, ignore_errors=False):
    raw = api(method, path, params=params, body=body, ignore_errors=ignore_errors)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


# ---------- server ----------

def resolve_server() -> str:
    """PTERO_SERVER sau, daca lipseste, singurul server din cont."""
    if PTERO_SERVER:
        return PTERO_SERVER
    data = get_json("GET", "")
    servers = data.get("data", [])
    if len(servers) == 1:
        ident = servers[0]["attributes"]["identifier"]
        print(f"  (PTERO_SERVER lipseste - folosesc singurul server: {ident})")
        return ident
    if not servers:
        die("contul API nu are niciun server accesibil")
    names = ", ".join(f"{s['attributes']['identifier']} ({s['attributes']['name']})" for s in servers)
    die(f"ai mai multe servere, pune PTERO_SERVER: {names}")


_server_path = ""


def spath() -> str:
    global _server_path
    if not _server_path:
        _server_path = f"/servers/{resolve_server()}"
    return _server_path


def server_details() -> dict:
    data = get_json("GET", spath(), params={"include": "allocations"})
    return data.get("attributes", {})


def resources() -> dict:
    data = get_json("GET", spath() + "/resources")
    return data.get("attributes", {})


def current_state() -> str:
    return resources().get("current_state", "unknown")


def power(action: str) -> None:
    api("POST", spath() + "/power", body={"signal": action})
    info(f"semnal trimis: {action}")


def send_command(command: str) -> bool:
    resp = api("POST", spath() + "/command", body={"command": command}, ignore_errors=True)
    ok = resp is not None
    if ok:
        info(f"comanda trimisa: {command}")
    else:
        info(f"nu am putut trimite comanda (serverul e pornit?): {command}")
    return ok


def wait_state(wanted: str, timeout: int = 180) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        if current_state() == wanted:
            return True
        time.sleep(5)
    return False


def status() -> None:
    d = server_details()
    r = resources()
    res = r.get("resources", {})
    alloc = d.get("relationships", {}).get("allocations", {}).get("data", [])
    addr = ""
    for a in alloc:
        at = a.get("attributes", {})
        if at.get("is_default"):
            addr = f"{at.get('ip_alias') or at.get('ip')}:{at.get('port')}"
    mem_limit = d.get("limits", {}).get("memory", 0)
    print(f"Server: {d.get('name', '?')} ({d.get('identifier', '?')})")
    print(f"  stare:        {r.get('current_state', '?')}")
    if addr:
        print(f"  conectare:    {addr}")
    print(f"  RAM:          {res.get('memory_bytes', 0) / 1048576:.1f} MB / {mem_limit} MB")
    print(f"  CPU:          {res.get('cpu_absolute', 0):.1f} %")
    print(f"  disc:         {res.get('disk_bytes', 0) / 1048576:.1f} MB")
    up = res.get("uptime", 0) / 1000
    if up:
        print(f"  uptime:       {int(up // 3600)}h {int(up % 3600 // 60)}m")


# ---------- fisiere ----------

def list_dir(directory: str = "/") -> None:
    data = get_json("GET", spath() + "/files/list", params={"directory": directory})
    print(f"Continutul lui {directory}:")
    for item in sorted(data.get("data", []), key=lambda i: not i["attributes"]["is_file"]):
        a = item["attributes"]
        kind = "FILE" if a["is_file"] else "DIR "
        print(f"  [{kind}] {a['size']:>10}  {a['name']}")


def read_file(path: str) -> None:
    raw = api("GET", spath() + "/files/contents", params={"file": path})
    sys.stdout.write(raw.decode("utf-8", "replace") if raw else "")


def tail_logs(lines: int = 40) -> None:
    raw = api("GET", spath() + "/files/contents", params={"file": "/logs/latest.log"}, ignore_errors=True)
    if not raw:
        info("nu exista /logs/latest.log (serverul a pornit macar o data?)")
        return
    out = raw.decode("utf-8", "replace").splitlines()
    print("\n".join(out[-lines:]))


def ensure_dir(remote_dir: str) -> None:
    """Creaza recursiv directoarele de pe server (ignora cele care exista deja)."""
    if not remote_dir or remote_dir == "/":
        return
    current = ""
    for part in [p for p in remote_dir.split("/") if p]:
        parent = current or "/"
        current = current + "/" + part
        api("POST", spath() + "/files/create-folder",
            body={"root": parent, "name": part}, ignore_errors=True)


def write_remote(remote_path: str, local_path: str) -> None:
    if not os.path.isfile(local_path):
        die(f"fisierul local nu exista: {local_path}")
    remote_path = "/" + remote_path.strip("/")
    directory, name = os.path.split(remote_path)
    ensure_dir(directory)
    with open(local_path, "rb") as f:
        content = f.read()
    api("POST", spath() + "/files/write", params={"file": remote_path},
        body=content, content_type="application/octet-stream")
    info(f"OK  {local_path}  ->  {remote_path}  ({len(content)} bytes)")
    print(f"PUSHED:{remote_path}")


def download(remote: str, local: str) -> None:
    data = get_json("GET", spath() + "/files/download", params={"file": remote})
    url = data.get("attributes", {}).get("url", "")
    if not url:
        die("nu am primit link de descarcare")
    with urllib.request.urlopen(url, timeout=300) as resp, open(local, "wb") as f:
        while chunk := resp.read(65536):
            f.write(chunk)
    info(f"OK  {remote}  ->  {local}  ({os.path.getsize(local)} bytes)")


def pull(url: str, directory: str, filename: str = "") -> None:
    """Nodul descarca singur fisierul -> mult mai rapid pentru jar-uri/arhive."""
    # trimit si cheile vechi (directory/filename) si pe cele noi (root/file_name)
    body = {"url": url, "directory": directory, "root": directory,
            "filename": filename, "file_name": filename}
    api("POST", spath() + "/files/pull", body=body)
    info(f"OK  serverul descarca {url}  ->  {directory.rstrip('/')}/{filename or ''}")


def mkdir(path: str) -> None:
    path = "/" + path.strip("/")
    parent, name = os.path.split(path)
    api("POST", spath() + "/files/create-folder", body={"root": parent or "/", "name": name})
    info(f"OK  director creat: {path}")


def remove(paths) -> None:
    groups: dict[str, list[str]] = {}
    for p in paths:
        p = "/" + p.strip("/")
        parent, name = os.path.split(p)
        groups.setdefault(parent or "/", []).append(name)
    for root, files in groups.items():
        api("POST", spath() + "/files/delete", body={"root": root, "files": files})
        info(f"OK  sters din {root}: {', '.join(files)}")


def move(src: str, dst: str) -> None:
    src = "/" + src.strip("/")
    dst = "/" + dst.strip("/")
    root, name = os.path.split(src)
    root = root or "/"
    rel = os.path.relpath(dst, root)
    api("PUT", spath() + "/files/rename", body={"root": root, "files": [{"from": name, "to": rel}]})
    info(f"OK  {src}  ->  {dst}")


def compress(archive_name: str, paths) -> None:
    body = {"root": "/", "files": ["/" + p.strip("/") for p in paths]}
    raw = api("POST", spath() + "/files/compress", body=body)
    created = ""
    if raw:
        try:
            created = json.loads(raw).get("attributes", {}).get("name", "")
        except json.JSONDecodeError:
            pass
    if created and archive_name and created != archive_name:
        api("PUT", spath() + "/files/rename",
            body={"root": "/", "files": [{"from": created, "to": archive_name}]})
        created = archive_name
    info(f"OK  arhiva creata: /{created or archive_name}")


def decompress(archive: str, directory: str = "/") -> None:
    api("POST", spath() + "/files/decompress", body={"root": directory, "file": archive.strip("/")})
    info(f"OK  dezarhivat {archive} in {directory}")


# ---------- sync ----------

def load_config(path: str) -> tuple[dict, list[str], str]:
    if not os.path.isfile(path):
        die(f"nu gasesc configul: {path}")
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, list):
        raw = {i["local"]: i["remote"] for i in raw}
    if not isinstance(raw, dict):
        die("files.json trebuie sa fie obiect sau lista")
    if isinstance(raw.get("files"), dict):
        return raw["files"], raw.get("restart_when", DEFAULT_RESTART_WHEN), raw.get("command", "")
    return raw, DEFAULT_RESTART_WHEN, ""


def changed_locals() -> set[str] | None:
    """Fisierele schimbate in commit (din CHANGED_FILE) sau None = nu filtra."""
    if not CHANGED_FILE or not os.path.isfile(CHANGED_FILE):
        return None
    with open(CHANGED_FILE, encoding="utf-8") as f:
        lines = [line.strip().replace("\\", "/").lstrip("./") for line in f if line.strip()]
    return set(lines)


def push(config_path: str = "files.json", restart: str = "auto") -> None:
    files, restart_when, command = load_config(config_path)
    if not files:
        info("files.json e gol - nu am ce sa urca.")
        return
    only = changed_locals()
    todo = {local: remote for local, remote in files.items()
            if only is None or local.replace("\\", "/").lstrip("./") in only}
    if not todo:
        info("niciun fisier din config nu s-a schimbat - nimic de urcat.")
        print("DONE:0")
        return
    print(f"Urc {len(todo)} fisier(e):")
    pushed = []
    for local, remote in todo.items():
        write_remote(remote, local)
        pushed.append("/" + remote.strip("/"))

    want_restart = restart == "always" or (
        restart == "auto" and any(
            fnmatch.fnmatchcase(r, pattern) for r in pushed for pattern in restart_when))
    state = current_state()
    restarted = False
    if want_restart:
        if state in ("running", "starting"):
            print(f"  Restart server (stare: {state})...")
            power("restart")
            ok = wait_state("running", timeout=180)
            restarted = ok
            info("server pornit din nou." if ok else "serverul nu a ajuns in 'running' in 3 minute.")
        else:
            info(f"serverul e '{state}', nu il restartez.")
    else:
        info("fara restart (nu s-a schimbat nimic din restart_when)." if restart == "auto"
             else "fara restart (cerut).")

    if command:
        if current_state() == "running":
            send_command(command)
        else:
            info(f"comanda '{command}' sarita: serverul nu ruleaza.")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### Sync Pterodactyl\n\n**{len(pushed)} fisier(e) urcate**"
                    f"{' + restart' if restarted else ''}\n\n| Fisier pe server |\n|---|\n")
            for p in pushed:
                f.write(f"| `{p}` |\n")
    print(f"DONE:{len(pushed)}")


# ---------- main ----------

def doctor() -> None:
    """Verifica setarile pas cu pas, cu mesaje clare."""
    print(f"Panel:  {PTERO_URL}")
    print(f"Cheie:  {'setata (' + PTERO_API_KEY[:8] + '...)' if PTERO_API_KEY else 'LIPSA'}")
    if not PTERO_API_KEY:
        die("adauga PTERO_API_KEY (Account -> API Credentials pe panel)")
    servers = get_json("GET", "").get("data", [])
    if not servers:
        die("cheia functioneaza, dar contul nu are servere. Esti sigur ca ai facut cheia "
            "din contul tau (nu din alt cont)?")
    print(f"Servere pe cont: {len(servers)}")
    for s in servers:
        a = s["attributes"]
        print(f"  - {a['identifier']}  {a['name']}")
    ident = resolve_server()
    print(f"Folosesc serverul: {ident}", flush=True)
    d = get_json("GET", spath() + "?include=allocations").get("attributes", {})
    print(f"  nume:       {d.get('name', '?')}")
    print(f"  stare:      {current_state()}")
    perms = set(d.get("user_permissions") or [])
    for need in ("control.console", "control.restart", "file.read", "file.write"):
        mark = "DA" if need in perms else ("?" if not perms else "LIPSA")
        print(f"  permisiune: {need:16} {mark}")
    files = get_json("GET", spath() + "/files/list", params={"directory": "/"}).get("data", [])
    print(f"  fisiere in /: {len(files)}  -> API-ul de fisiere merge")
    print("\nTOTUL E OK. Poti rula: python3 ptero.py status")


def main() -> None:
    args = [a for a in sys.argv[1:] if a != ""]
    if not args:
        die("comenzi: doctor | status | list | read | logs | push | restart | cmd | mkdir | rm | "
            "mv | zip | unzip | pull | download")
    cmd, rest = args[0], args[1:]
    check_env()
    if cmd == "doctor":
        doctor()
    elif cmd == "status":
        status()
    elif cmd == "list":
        list_dir(rest[0] if rest else "/")
    elif cmd == "read" and rest:
        read_file(rest[0])
    elif cmd == "logs":
        tail_logs(int(rest[0]) if rest and rest[0].isdigit() else 40)
    elif cmd == "write" and len(rest) >= 2:
        write_remote(rest[0], rest[1])
    elif cmd == "upload" and len(rest) >= 2:
        write_remote(rest[1].rstrip("/") + "/" + os.path.basename(rest[0]), rest[0])
    elif cmd == "download" and len(rest) >= 2:
        download(rest[0], rest[1])
    elif cmd == "pull" and len(rest) >= 2:
        pull(rest[0], rest[1], rest[2] if len(rest) > 2 else "")
    elif cmd == "push":
        config, restart = "files.json", "auto"
        i = 0
        while i < len(rest):
            if rest[i] == "--restart" and i + 1 < len(rest):
                restart = rest[i + 1]
                i += 2
            elif rest[i] == "--changed":
                i += 1
            else:
                config = rest[i]
                i += 1
        push(config, restart)
    elif cmd in ("restart", "start", "stop", "kill"):
        power(cmd)
    elif cmd == "cmd" and rest:
        if not send_command(" ".join(rest)):
            sys.exit(1)
    elif cmd == "mkdir" and rest:
        mkdir(rest[0])
    elif cmd == "rm" and rest:
        remove(rest)
    elif cmd == "mv" and len(rest) >= 2:
        move(rest[0], rest[1])
    elif cmd == "zip" and len(rest) >= 2:
        compress(rest[0], rest[1:])
    elif cmd == "unzip" and rest:
        decompress(rest[0], rest[1] if len(rest) > 1 else "/")
    else:
        die(f"comanda necunoscuta sau argumente lipsa: {' '.join(args)}\n"
            "Vezi lista de comenzi din README.")


if __name__ == "__main__":
    main()
