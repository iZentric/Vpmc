#!/usr/bin/env python3
"""
ptero.py - Modifica fisiere pe serverul tau Minecraft (Pterodactyl) din GitHub.

Nu ai nevoie de PC, SSH sau file manager: comenzile ruleaza pe un runner GitHub
si vorbesc cu panoul tau prin API-ul de client Pterodactyl.

Ce faci o singura data (5 minute):
  1. In panoul Pterodactyl: Account -> API Credentials -> Create API Key
     (cheia trebuie sa aiba permisiunile Files: Read + Write).
  2. In GitHub: Settings -> Secrets and variables -> Actions -> New repository secret
       PTERO_URL      = https://panoul-tau.ro          (fara / la final)
       PTERO_SERVER   = id-ul serverului (din URL-ul panoului: /server/<ID>)
       PTERO_API_KEY  = cheia creata la pasul 1
  3. Ruleaza workflow-ul "Pterodactyl" din tab-ul Actions.

Comenzi: list | read | write | upload | push | restart

Rulare locala (optional):
  PTERO_URL=... PTERO_SERVER=... PTERO_API_KEY=... python3 ptero.py list /
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

PTERO_URL = os.environ.get("PTERO_URL", "").rstrip("/")
PTERO_SERVER = os.environ.get("PTERO_SERVER", "").strip()
PTERO_API_KEY = os.environ.get("PTERO_API_KEY", "").strip()
FILES_JSON = os.environ.get("FILES_JSON", "").strip()

HEADERS = {
    "Authorization": f"Bearer {PTERO_API_KEY}",
    "Accept": "Application/vnd.pterodactyl.v1+json",
    "User-Agent": "vpmc-ptero/1.0",
}


def die(msg: str) -> None:
    print(f"EROARE: {msg}", file=sys.stderr)
    sys.exit(1)


def check_env() -> None:
    missing = [n for n, v in (
        ("PTERO_URL", PTERO_URL),
        ("PTERO_SERVER", PTERO_SERVER),
        ("PTERO_API_KEY", PTERO_API_KEY),
    ) if not v]
    if missing:
        die("lipsesc setarile: " + ", ".join(missing) +
            " (GitHub: Settings -> Secrets and variables -> Actions)")


def api(method: str, path: str, params=None, body: bytes | None = None,
        content_type: str = "application/json") -> bytes:
    url = f"{PTERO_URL}/api/client/servers/{PTERO_SERVER}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=body, method=method, headers=dict(HEADERS))
    if body is not None:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:1000]
        die(f"{method} {path} a esuat (HTTP {e.code}): {detail}")
    except urllib.error.URLError as e:
        die(f"nu pot ajunge la {PTERO_URL}: {e.reason} - verifica PTERO_URL")
    raise AssertionError("unreachable")


def list_dir(directory: str = "/") -> None:
    data = json.loads(api("GET", "/files/list", {"directory": directory}) or b"{}")
    print(f"Continutul lui {directory}:")
    for item in data.get("data", []):
        a = item["attributes"]
        kind = "DIR " if not a["is_file"] else "FILE"
        print(f"  [{kind}] {a['size']:>10}  {a['name']}")


def read_file(path: str) -> None:
    sys.stdout.write(api("GET", "/files/contents", {"file": path}).decode("utf-8", "replace"))


def power(action: str) -> None:
    """action: start | restart | stop | kill"""
    api("POST", "/power", body=json.dumps({"signal": action}).encode())
    print(f"  OK  semnal trimis: {action}")


def write_remote(remote_path: str, local_path: str) -> None:
    """Copiaza un fisier local peste un fisier de pe server (creaza-l daca nu exista)."""
    if not os.path.isfile(local_path):
        die(f"fisierul local nu exista: {local_path}")
    directory, name = os.path.split(remote_path)
    target = (directory or "/").rstrip("/") + "/" + (name or os.path.basename(local_path))
    with open(local_path, "rb") as f:
        content = f.read()
    api("POST", "/files/write", {"file": target}, body=content, content_type="text/plain")
    print(f"  OK  {local_path}  ->  {target}  ({len(content)} bytes)")


def push(source: str | None = None) -> None:
    """Urca fisierele din mapping: fie din fisierul `source` (cale locala),
    fie din variabila de mediu FILES_JSON."""
    raw = ""
    if source:
        if not os.path.isfile(source):
            die(f"fisierul de config nu exista: {source}")
        with open(source, encoding="utf-8") as f:
            raw = f.read()
    elif FILES_JSON:
        raw = FILES_JSON
    if not raw.strip():
        die("nu stiu ce fisiere sa urc: da-mi un files.json sau seteaza FILES_JSON. "
            'Exemplu: {"files/server.properties": "/server.properties"}')
    try:
        mapping = json.loads(raw)
    except json.JSONDecodeError as e:
        die(f"files.json nu e JSON valid: {e}")
    if isinstance(mapping, list):
        mapping = {item["local"]: item["remote"] for item in mapping}
    if not isinstance(mapping, dict):
        die("files.json trebuie sa fie obiect {local: remote} sau lista [{local, remote}]")
    if not mapping:
        print("files.json e gol - nu am ce sa urc. Adauga o linie si ruleaza din nou.")
        return
    for local, remote in mapping.items():
        write_remote(remote, local)


def main() -> None:
    check_env()
    args = sys.argv[1:]
    if not args:
        die("comenzi: list [dir] | read <fisier> | write <fisier_remote> <fisier_local> | "
            "upload <local> <dir_remote> | push [files.json] | restart")
    cmd = args[0]
    if cmd in ("restart", "start", "stop", "kill"):
        power(cmd)
        return
    if cmd == "list":
        list_dir(args[1] if len(args) > 1 else "/")
    elif cmd == "read" and len(args) > 1:
        read_file(args[1])
    elif cmd == "write" and len(args) > 2:
        write_remote(args[1], args[2])
    elif cmd == "upload" and len(args) > 2:
        write_remote(args[2].rstrip("/") + "/" + os.path.basename(args[1]), args[1])
    elif cmd == "push":
        push(args[1] if len(args) > 1 else None)
    else:
        die(f"comanda necunoscuta sau argumente lipsa: {' '.join(args)}")


if __name__ == "__main__":
    main()
