#!/usr/bin/env python3
"""Kegelabend-Server für den Mini-PC.

Liefert die Kegelabend-App im lokalen Netz (Hotspot) aus und hält den Stand
des Abends für alle Geräte synchron: Tablet, Handys und das Großbild am
Monitor des Mini-PCs. Nur Python-Standardbibliothek, kein Internet nötig.

Start:  python3 kegelserver.py [--port 8080] [--daten ~/kegelabend/daten]
"""
import argparse
import copy
import datetime as dt
import glob
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

VERSION = "1.0"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.dirname(APP_DIR)  # Repository-Ordner mit index.html
MAX_BODY = 60 * 1024 * 1024
KEEP_SNAPSHOTS = 60
KEEP_BACKUPS = 90

lock = threading.RLock()
state = None          # aktueller Stand (dict) oder None
rev = 0               # Versionszähler
snapshots = {}        # rev -> Stand, für das Zusammenführen gleichzeitiger Änderungen
clients = {}          # Kennung -> Queue der Server-Sent-Events
display = {"proc": None}
args = None


# ---------------------------------------------------------------- Speichern
def data_path(*p):
    return os.path.join(args.daten, *p)


def write_json_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def load_state():
    global state, rev
    p = data_path("stand.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            state, rev = d.get("state"), int(d.get("rev", 0))
        except Exception as e:  # beschädigte Datei: letzte Sicherung nehmen
            log(f"stand.json nicht lesbar ({e}), versuche letzte Sicherung")
            bk = sorted(glob.glob(data_path("sicherungen", "*.json")))
            if bk:
                with open(bk[-1], encoding="utf-8") as f:
                    d = json.load(f)
                state, rev = d.get("state"), int(d.get("rev", 0))
    if state is not None:
        snapshots[rev] = state


def save_state(old):
    write_json_atomic(data_path("stand.json"), {"rev": rev, "state": state})
    # Sicherung: einmal pro Tag und jedes Mal, wenn ein Abend archiviert wurde
    today = dt.date.today().isoformat()
    day_file = data_path("sicherungen", f"kegelabend-{today}.json")
    arch_new = len((state or {}).get("archive") or [])
    arch_old = len((old or {}).get("archive") or [])
    if arch_new > arch_old:
        stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
        write_json_atomic(data_path("sicherungen", f"kegelabend-{stamp}-archiviert.json"), {"rev": rev, "state": state})
    write_json_atomic(day_file, {"rev": rev, "state": state})
    files = sorted(glob.glob(data_path("sicherungen", "*.json")))
    for f in files[:-KEEP_BACKUPS]:
        try:
            os.remove(f)
        except OSError:
            pass


# ------------------------------------------------- Zusammenführen (3-Wege)
_MISSING = object()


def _ids(lst):
    if not lst or not all(isinstance(x, dict) and "id" in x for x in lst):
        return None
    ids = [x["id"] for x in lst]
    return ids if len(set(ids)) == len(ids) else None


def merge(base, mine, theirs):
    """Änderungen von 'mine' (gegenüber 'base') auf 'theirs' übertragen."""
    if mine == base:
        return theirs
    if theirs == base or mine == theirs:
        return mine
    if isinstance(base, dict) and isinstance(mine, dict) and isinstance(theirs, dict):
        out = {}
        for k in list(theirs.keys()) + [k for k in mine.keys() if k not in theirs]:
            b, m, t = base.get(k, _MISSING), mine.get(k, _MISSING), theirs.get(k, _MISSING)
            if m is _MISSING:
                if b is not _MISSING and t == b:
                    continue  # von mir gelöscht
                out[k] = t
            elif t is _MISSING:
                if b is not _MISSING and m == b:
                    continue  # von den anderen gelöscht
                out[k] = m
            else:
                out[k] = m if b is _MISSING else merge(b, m, t)
        return out
    if isinstance(base, list) and isinstance(mine, list) and isinstance(theirs, list):
        bi, mi, ti = _ids(base), _ids(mine), _ids(theirs)
        if bi is not None and mi is not None and ti is not None:   # z. B. Spiele
            bmap = {x["id"]: x for x in base}
            mmap = {x["id"]: x for x in mine}
            tmap = {x["id"]: x for x in theirs}
            order = [i for i in ti] + [i for i in mi if i not in tmap]
            out = []
            for i in order:
                b = bmap.get(i, _MISSING)
                if i not in mmap:
                    if b is not _MISSING:
                        continue  # von mir gelöscht
                    out.append(tmap[i])
                elif i not in tmap:
                    if b is not _MISSING:
                        continue  # von den anderen gelöscht
                    out.append(mmap[i])
                else:
                    out.append(merge(b if b is not _MISSING else mmap[i], mmap[i], tmap[i]))
            return out
        if len(base) == len(mine) == len(theirs):                 # z. B. Spieler
            return [merge(b, m, t) for b, m, t in zip(base, mine, theirs)]
        n = len(base)
        if mine[:n] == base and theirs[:n] == base:               # z. B. Würfe angehängt
            return base + theirs[n:] + mine[n:]
        if base[:len(mine)] == mine and theirs[:n] == base:       # ich habe gelöscht, andere angehängt
            return mine + theirs[n:]
        return mine
    return mine


# -------------------------------------------------------------- Ereignisse
def broadcast(event, payload):
    data = json.dumps(payload, ensure_ascii=False)
    with lock:
        for q in list(clients.values()):
            try:
                q.put_nowait((event, data))
            except queue.Full:
                pass


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


# ---------------------------------------------------- Großbild am Monitor
def find_browser():
    for b in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        p = shutil.which(b)
        if p:
            return p
    return None


def display_running():
    p = display["proc"]
    return p is not None and p.poll() is None


def display_start():
    if display_running():
        return True, "läuft bereits"
    br = find_browser()
    if not br:
        return False, "Chromium ist nicht installiert (sudo apt install chromium)"
    env = dict(os.environ)
    env.setdefault("DISPLAY", ":0")
    profile = os.path.expanduser("~/.config/kegelabend-browser")
    url = f"http://localhost:{args.port}/?tv&cam"
    cmd = [br, "--kiosk", f"--user-data-dir={profile}", "--no-first-run", "--noerrdialogs",
           "--disable-session-crashed-bubble", "--disable-infobars", "--password-store=basic",
           "--autoplay-policy=no-user-gesture-required", "--use-fake-ui-for-media-stream",
           "--disable-features=Translate", "--check-for-update-interval=31536000", url]
    try:
        display["proc"] = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           start_new_session=True)
    except Exception as e:
        return False, str(e)
    for c in (["xset", "s", "off"], ["xset", "-dpms"], ["xset", "s", "noblank"]):  # Monitor nicht abschalten
        try:
            subprocess.run(c, env=env, timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    log("Großbild gestartet")
    return True, "gestartet"


def display_stop():
    p = display["proc"]
    if p is not None and p.poll() is None:
        try:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=5)
        except Exception:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except Exception:
                pass
        log("Großbild beendet")
    display["proc"] = None
    return True, "beendet"


# ------------------------------------------------------------------ HTTP
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".svg": "image/svg+xml",
        ".woff2": "font/woff2", ".ico": "image/x-icon", ".webmanifest": "application/manifest+json"}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Kegelserver/" + VERSION

    def log_message(self, fmt, *a):
        pass

    # --- Hilfen
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("zu groß")
        return self.rfile.read(n) if n else b""

    # --- GET
    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        if path == "/api/ping":
            return self.send_json({"app": "kegelabend", "version": VERSION, "rev": rev,
                                   "display": display_running(), "browser": bool(find_browser())})
        if path == "/api/state":
            with lock:
                return self.send_json({"rev": rev, "state": state})
        if path == "/api/events":
            return self.events(parse_qs(u.query).get("id", ["?"])[0])
        m = re.fullmatch(r"/api/sound/(\d)", path)
        if m:
            f = data_path("sounds", f"p{m.group(1)}.bin")
            if not os.path.exists(f):
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            with open(f, "rb") as fh:
                body = fh.read()
            ctype = "application/octet-stream"
            if os.path.exists(f + ".type"):
                ctype = open(f + ".type").read().strip() or ctype
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        return self.static(path)

    def static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        rel = os.path.normpath(path.lstrip("/"))
        if rel.startswith("..") or rel.startswith(".git") or rel.startswith("server"):
            return self.not_found()
        f = os.path.join(WEB_DIR, rel)
        if not os.path.isfile(f):
            return self.not_found()
        with open(f, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(os.path.splitext(f)[1].lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def not_found(self):
        body = b"Nicht gefunden"
        self.send_response(404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def events(self, cid):
        q = queue.Queue(maxsize=200)
        key = f"{cid}-{id(q)}"
        with lock:
            clients[key] = q
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(f"retry: 2000\nevent: hello\ndata: {json.dumps({'rev': rev})}\n\n".encode())
            self.wfile.flush()
            while True:
                try:
                    ev, data = q.get(timeout=15)
                    self.wfile.write(f"event: {ev}\ndata: {data}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with lock:
                clients.pop(key, None)

    # --- POST / PUT
    def do_POST(self):
        global state, rev
        path = urlparse(self.path).path
        try:
            raw = self.read_body()
        except ValueError:
            return self.send_json({"error": "zu groß"}, 413)
        if path == "/api/state":
            try:
                d = json.loads(raw or b"{}")
                mine, base, sender = d["state"], int(d.get("base", -1)), str(d.get("from", ""))
                if not isinstance(mine, dict) or "players" not in mine:
                    raise ValueError
            except Exception:
                return self.send_json({"error": "ungültig"}, 400)
            with lock:
                old = state
                merged = False
                if state is None or base == rev or d.get("force"):
                    new = mine
                elif base in snapshots:
                    new = merge(snapshots[base], mine, state)
                    merged = True
                else:
                    new = mine  # zu alt zum Zusammenführen: letzte Änderung gilt
                    merged = True
                rev += 1
                state = new
                snapshots[rev] = new
                for r in [r for r in snapshots if r < rev - KEEP_SNAPSHOTS]:
                    del snapshots[r]
                try:
                    save_state(old)
                except Exception as e:
                    log(f"Speichern fehlgeschlagen: {e}")
                cur_rev, cur = rev, state
            broadcast("state", {"rev": cur_rev, "from": sender, "state": cur})
            return self.send_json({"rev": cur_rev, "merged": merged, "state": cur if merged else None})
        if path == "/api/msg":
            try:
                d = json.loads(raw or b"{}")
            except Exception:
                return self.send_json({"error": "ungültig"}, 400)
            broadcast("msg", {"from": str(d.get("from", "")), "m": d.get("m")})
            return self.send_json({"ok": True})
        if path == "/api/display":
            try:
                on = bool(json.loads(raw or b"{}").get("on"))
            except Exception:
                on = False
            ok, msg = display_start() if on else display_stop()
            return self.send_json({"ok": ok, "msg": msg, "display": display_running()}, 200 if ok else 500)
        return self.send_json({"error": "unbekannt"}, 404)

    def do_PUT(self):
        m = re.fullmatch(r"/api/sound/(\d)", urlparse(self.path).path)
        if not m:
            return self.send_json({"error": "unbekannt"}, 404)
        try:
            raw = self.read_body()
        except ValueError:
            return self.send_json({"error": "zu groß"}, 413)
        f = data_path("sounds", f"p{m.group(1)}.bin")
        if raw:
            with open(f, "wb") as fh:
                fh.write(raw)
            with open(f + ".type", "w") as fh:
                fh.write(self.headers.get("Content-Type", "application/octet-stream"))
        else:
            for x in (f, f + ".type"):
                if os.path.exists(x):
                    os.remove(x)
        return self.send_json({"ok": True})


def main():
    global args
    ap = argparse.ArgumentParser(description="Kegelabend-Server")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--daten", default=os.path.expanduser("~/kegelabend/daten"))
    ap.add_argument("--grossbild", action="store_true", help="Großbild beim Start sofort auf dem Monitor öffnen")
    args = ap.parse_args()
    for d in (args.daten, data_path("sicherungen"), data_path("sounds")):
        os.makedirs(d, exist_ok=True)
    load_state()
    srv = ThreadingHTTPServer(("0.0.0.0", args.port), Handler)
    srv.daemon_threads = True
    log(f"Kegelabend-Server {VERSION} läuft auf Port {args.port} · Daten: {args.daten}")
    if args.grossbild:
        threading.Timer(3, display_start).start()

    def stop(*_):
        display_stop()
        threading.Thread(target=srv.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        stop()


if __name__ == "__main__":
    main()
