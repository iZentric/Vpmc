#!/usr/bin/env bash
# ptero.sh - opreste / porneste serverul (idempotent, sigur de rulat oricand).
#   ./ptero.sh pause     -> opreste daca ruleaza
#   ./ptero.sh resume    -> porneste daca e oprit
#   ./ptero.sh toggle    -> inverseaza
set -euo pipefail

action="${1:-toggle}"

state=$(python3 ptero.py status 2>/dev/null | sed -n 's/^ *stare: *//p' | head -1 || true)
echo "Starea actuala: ${state:-necunoscuta}"

case "$action" in
  pause)
    if [ "$state" = "running" ] || [ "$state" = "starting" ]; then
      python3 ptero.py stop
    else
      echo "Deja oprit - nu fac nimic."
    fi ;;
  resume)
    if [ "$state" = "offline" ]; then
      python3 ptero.py start
    else
      echo "Deja pornit - nu fac nimic."
    fi ;;
  toggle)
    if [ "$state" = "running" ] || [ "$state" = "starting" ]; then
      python3 ptero.py stop
    else
      python3 ptero.py start
    fi ;;
  *)
    echo "Folosire: $0 pause|resume|toggle"; exit 1 ;;
esac

echo "---"
python3 ptero.py status || true
