#!/bin/bash
# Einmalige Einrichtung des Kegelabend-Servers auf dem Mini-PC (Debian, Xfce).
# Aufruf aus dem Repository-Ordner:  bash server/installieren.sh
set -e
APP="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
BASE="$HOME/kegelabend"
echo "== Kegelabend-Server einrichten =="
echo "App-Ordner:  $APP"
echo "Daten:       $BASE/daten"

# 1) Pakete (Python ist dabei; Chromium für Großbild und Kamera)
NEED=""
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || NEED="$NEED chromium"
command -v git >/dev/null || NEED="$NEED git"
command -v python3 >/dev/null || NEED="$NEED python3"
if [ -n "$NEED" ]; then
  echo "Installiere:$NEED (Passwort für sudo wird abgefragt)"
  sudo apt-get update && sudo apt-get install -y $NEED
fi

# 2) Ordner, Einstellungen, Rechte
mkdir -p "$BASE/daten"
[ -f "$BASE/einstellungen.conf" ] || cat > "$BASE/einstellungen.conf" <<CONF
# Einstellungen für den Kegelabend-Server
PORT=8080
# 1 = Großbild beim Einschalten automatisch auf dem Monitor öffnen
GROSSBILD_AUTOSTART=0
CONF
chmod +x "$APP"/server/*.sh

# 3) Autostart beim Anmelden
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/kegelabend-server.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Kegelabend-Server
Exec=$APP/server/start-server.sh
X-GNOME-Autostart-enabled=true
Hidden=false
NoDisplay=false
DESK

# 4) Symbole im Menü und auf dem Desktop
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$HOME/.local/share/applications" "$DESKTOP_DIR"
mk(){ # Datei Name Befehl Symbol Terminal
  local f="$1"
  cat > "$f" <<DESK
[Desktop Entry]
Type=Application
Name=$2
Exec=$3
Icon=$4
Terminal=$5
Categories=Game;
DESK
  chmod +x "$f"
  command -v gio >/dev/null && gio set "$f" metadata::xfce-exe-checksum "$(sha256sum "$f" | cut -d' ' -f1)" 2>/dev/null || true
}
for D in "$HOME/.local/share/applications" "$DESKTOP_DIR"; do
  mk "$D/kegelabend-grossbild.desktop" "Kegelabend – Großbild" "$APP/server/grossbild.sh" "video-display" false
  mk "$D/kegelabend-kamera.desktop" "Kegelabend – Kamera einrichten" "$APP/server/kamera-einrichten.sh" "camera-web" false
  mk "$D/kegelabend-update.desktop" "Kegelabend – Aktualisieren" "$APP/server/aktualisieren.sh" "system-software-update" true
done

# 5) Server jetzt starten
if ! pgrep -f "server/kegelserver.py" >/dev/null; then
  nohup "$APP/server/start-server.sh" >/dev/null 2>&1 &
  sleep 2
fi
IP="$(ip -4 -o addr show 2>/dev/null | awk '$4 ~ /^10\.42\./ {split($4,a,"/"); print a[1]; exit}')"
PORT="$(. "$BASE/einstellungen.conf"; echo "${PORT:-8080}")"
echo
echo "Fertig! Der Server startet ab jetzt automatisch beim Anmelden."
echo "Am Tablet (im Hotspot-WLAN) aufrufen:  http://${IP:-10.42.0.1}:$PORT"
echo "Auf diesem PC:                        http://localhost:$PORT"
