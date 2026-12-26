#!/bin/bash
# Großbild auf dem Monitor starten (oder mit "aus" beenden)
[ -f "$HOME/kegelabend/einstellungen.conf" ] && . "$HOME/kegelabend/einstellungen.conf"
ON=true; [ "$1" = "aus" ] && ON=false
python3 - "$ON" "${PORT:-8080}" <<'PY'
import sys, json, urllib.request
on = sys.argv[1] == "true"
try:
    r = urllib.request.urlopen(urllib.request.Request(f"http://localhost:{sys.argv[2]}/api/display",
        data=json.dumps({"on": on}).encode(), method="POST"), timeout=5)
    print(json.load(r).get("msg"))
except Exception as e:
    print("Kegelabend-Server nicht erreichbar:", e)
PY
