#!/bin/bash
# Öffnet die Kegelabend-App auf dem Mini-PC selbst, um die Kamera einzurichten
# (Lampen antippen, Messlinien festlegen). Das Großbild wird dafür beendet.
[ -f "$HOME/kegelabend/einstellungen.conf" ] && . "$HOME/kegelabend/einstellungen.conf"
DIR="$(dirname "$(readlink -f "$0")")"
"$DIR/grossbild.sh" aus >/dev/null
BR="$(command -v chromium || command -v chromium-browser || command -v google-chrome)"
[ -z "$BR" ] && { zenity --error --text="Chromium fehlt: sudo apt install chromium" 2>/dev/null; exit 1; }
exec "$BR" --user-data-dir="$HOME/.config/kegelabend-browser" --no-first-run --password-store=basic \
  --use-fake-ui-for-media-stream --start-maximized --app="http://localhost:${PORT:-8080}/#games"
