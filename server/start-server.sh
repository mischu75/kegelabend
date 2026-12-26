#!/bin/bash
# Startet den Kegelabend-Server und startet ihn nach einem Absturz neu.
# Wird beim Anmelden automatisch über ~/.config/autostart aufgerufen.
APP="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
BASE="$HOME/kegelabend"
mkdir -p "$BASE"
exec 9>"$BASE/.server.lock"
flock -n 9 || exit 0          # läuft schon
[ -f "$BASE/einstellungen.conf" ] && . "$BASE/einstellungen.conf"
PORT="${PORT:-8080}"
EXTRA=""
[ "${GROSSBILD_AUTOSTART:-0}" = "1" ] && EXTRA="--grossbild"
while true; do
  [ -f "$BASE/server.log" ] && [ "$(stat -c %s "$BASE/server.log")" -gt 2000000 ] && mv -f "$BASE/server.log" "$BASE/server.log.1"
  python3 "$APP/server/kegelserver.py" --port "$PORT" --daten "$BASE/daten" $EXTRA >>"$BASE/server.log" 2>&1
  EXTRA=""                    # Großbild nur beim ersten Start automatisch
  sleep 3
done
