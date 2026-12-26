# Kegelabend auf dem Mini-PC

Der Mini-PC an der Bahn ist die Zentrale:

- **Webcam** (USB) → erkennt die gefallenen Kegel und misst das Tempo
- **Monitor** (HDMI) → zeigt das Großbild
- **Hotspot** → Tablet und Handys verbinden sich per WLAN
- **Kegelabend-Server** → hält alle Geräte synchron und speichert alles auf dem Mini-PC

Am Kegelabend wird **kein Internet** gebraucht.

## Einmalig einrichten

Der Mini-PC braucht dafür **einmal Internet**, z. B. per Netzwerkkabel.
Terminal öffnen und eingeben:

```bash
git clone https://github.com/mischu75/kegelabend.git ~/kegelabend/app
bash ~/kegelabend/app/server/installieren.sh
```

Das Skript:

- installiert bei Bedarf **Chromium** (fragt dazu nach dem Passwort),
- richtet den **Autostart** ein: Der Server startet bei jedem Einschalten mit,
- legt drei Symbole auf den Desktop und ins Menü:
  - **Kegelabend – Großbild**: Großbild auf dem Monitor öffnen
  - **Kegelabend – Kamera einrichten**: Lampen und Messlinien festlegen
  - **Kegelabend – Aktualisieren**: neue Version holen (Internet nötig)

Die Fotobox (Photobooth, Port 8000) bleibt unberührt. Beide können gleichzeitig laufen.

## Kamera einrichten (einmal, wenn die Webcam da ist)

1. Webcam einstecken und auf die Kegel-Anzeige der Bahn ausrichten.
2. Auf dem Mini-PC **„Kegelabend – Kamera einrichten“** öffnen.
3. Unter *Spielblätter → Live-Kamera* auf **Kamera starten** klicken. Falls mehrere Kameras angezeigt werden, die Webcam auswählen.
4. **Lampen festlegen**: die vier äußeren Lampen der Anzeige anklicken.
5. Optional **Messlinien festlegen** für die Geschwindigkeit.
6. Fenster schließen. Die Einstellungen bleiben gespeichert.

## Am Kegelabend

1. Mini-PC einschalten. Hotspot und Server starten von allein.
2. Tablet mit dem Hotspot-WLAN verbinden und **http://10.42.0.1:8080** öffnen.
   Tipp: im Browser „Zum Startbildschirm hinzufügen“, dann ist es ein App-Symbol.
3. Am Tablet unter *Spielblätter → Mini-PC* auf **„Großbild auf dem Monitor starten“** tippen.
   Das Großbild öffnet sich im Vollbild, die Kamera läuft unsichtbar im Hintergrund mit.
4. Spielen! Erkannte Würfe erscheinen automatisch auf Tablet und Monitor.
   Am Tablet kann jederzeit korrigiert werden.

Handys funktionieren genauso: mit dem Hotspot verbinden und dieselbe Adresse öffnen. Alle sehen und bearbeiten denselben Abend.

### Gut zu wissen

- **„Kein Internet“-Meldung** am Tablet oder Handy: „Trotzdem verbunden bleiben“ wählen. Sonst wechselt das Gerät ins Mobilfunknetz und findet den Mini-PC nicht.
- **Oben in der Leiste** zeigt ein grüner Punkt „● Mini-PC“, dass alles synchron ist. Bei „● getrennt“ werden Eingaben gemerkt und nachgereicht, sobald die Verbindung wieder da ist.
- **Töne**: Am Tablet gibt es die Option „Töne über den Monitor statt über dieses Gerät“. Damit kommen Jingles und Effekte aus den Lautsprechern am Mini-PC bzw. Monitor.
- **Großbild beenden**: am Tablet „Großbild beenden“ oder am Mini-PC Alt+F4.

## Daten und Sicherungen

- Der aktuelle Stand liegt in `~/kegelabend/daten/stand.json`.
- Automatische Sicherungen liegen in `~/kegelabend/daten/sicherungen/`: täglich eine und zusätzlich eine nach jedem archivierten Abend. Die letzten 90 bleiben erhalten.
- **Bisherige Daten vom Tablet übernehmen** (Spieler, Fotos, Figuren, Archiv): in der alten Version (GitHub-Seite) unter *Archiv → Sicherung speichern*. Dann in der Mini-PC-Version (10.42.0.1:8080) unter *Archiv → Sicherung laden*.

## Einstellungen

In `~/kegelabend/einstellungen.conf`:

- `PORT=8080`: Port des Servers
- `GROSSBILD_AUTOSTART=1`: Großbild öffnet sich beim Einschalten von selbst

## Wenn etwas nicht geht

- Server-Protokoll: `~/kegelabend/server.log`
- Läuft der Server? `http://localhost:8080/api/ping` auf dem Mini-PC öffnen.
- Server von Hand starten: `~/kegelabend/app/server/start-server.sh`
