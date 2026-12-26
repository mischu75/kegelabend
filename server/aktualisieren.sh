#!/bin/bash
# Holt die neueste Version von GitHub (Internet nötig) und startet den Server neu.
APP="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
cd "$APP" || exit 1
echo "Hole neueste Version …"
if git pull --ff-only; then
  pkill -f "server/kegelserver.py" && echo "Server wird neu gestartet …"
  echo "Fertig."
else
  echo "Aktualisieren hat nicht geklappt (Internet verbunden?)."
fi
read -r -p "Enter zum Schließen " _
