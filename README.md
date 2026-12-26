# Kegelabend

Erfassung eines Kegelabends für 10 Spieler: Strafen (Gossen, verlorene Spiele, Tageszahl), 10 Spielblätter, Profilbilder und Live-Kamera-Erfassung der gefallenen Kegel über die Lampenanzeige der Bahn.

Aufruf: https://mischu75.github.io/kegelabend/

Ohne Server werden alle Daten nur lokal im Browser des Geräts gespeichert.

## Mini-PC-Betrieb (offline, mehrere Geräte synchron)

Im Ordner `server/` liegt ein kleiner Python-Server für einen Linux-Mini-PC mit Hotspot: Er liefert die App im lokalen WLAN aus, synchronisiert Tablet, Handys und das Großbild am Monitor und betreibt die Kamera-Erkennung direkt am Mini-PC. Einrichtung: siehe [server/ANLEITUNG.md](server/ANLEITUNG.md).
