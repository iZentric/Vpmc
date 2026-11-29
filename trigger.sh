#!/usr/bin/env bash
# trigger.sh - porneste sync-ul INSTANT, fara sa intri in GitHub.
# Folosire:
#   ./trigger.sh                      -> push (sync fisiere)
#   ./trigger.sh restart              -> restart server
#   ./trigger.sh cmd "say yo"         -> comanda in consola
#   ./trigger.sh status               -> stare server
#   ./trigger.sh pull https://x/a.jar /plugins
#
# Config o singura data in ~/.ptero-sync (se citeste automat):
#   GH_TOKEN=github_pat_...     # fine-grained, doar Actions: Read and write, pe acest repo
#   REPO=iZentric/Vpmc
set -euo pipefail

CONF="${HOME}/.ptero-sync"
if [ -f "$CONF" ]; then set -a; . "$CONF"; set +a; fi

: "${GH_TOKEN:?Pune GH_TOKEN in $CONF (token cu Actions: Read and write)}"
: "${REPO:?Pune REPO in $CONF (ex: iZentric/Vpmc)}"

command="${1:-push}"
shift || true

payload=$(python3 -c '
import json, sys
cmd = sys.argv[1]
rest = sys.argv[2:]
print(json.dumps({
    "event_type": "ptero-sync",
    "client_payload": {
        "command": cmd,
        "target": rest[0] if len(rest) > 0 else "",
        "target2": rest[1] if len(rest) > 1 else "",
        "restart": "auto",
    },
}))
' "$command" "$@")

code=$(curl -sS -X POST \
  -H "Authorization: Bearer ${GH_TOKEN}" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  "https://api.github.com/repos/${REPO}/dispatches" \
  -d "$payload" -o /tmp/ptero-trigger.out -w "%{http_code}")

if [ "$code" = "204" ]; then
  echo "OK - sync pornit pe GitHub Actions ($command)."
  sleep 3
  curl -sS -H "Authorization: Bearer ${GH_TOKEN}" \
    "https://api.github.com/repos/${REPO}/actions/runs?event=repository_dispatch&per_page=1" \
    | python3 -c 'import json,sys; r=json.load(sys.stdin)["workflow_runs"]; print("Run:", r[0]["html_url"]) if r else print("(run-ul apare in cateva secunde: https://github.com/'$REPO'/actions)")'
else
  echo "EROARE: HTTP $code"; cat /tmp/ptero-trigger.out; echo; exit 1
fi
