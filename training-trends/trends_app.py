"""Training Trends: ten years of workouts, heart rate and training before trips, on one page.

    python trends_app.py              start it and open http://localhost:8776

On Windows, run `python install_shortcuts.py` once for a Training Trends icon. Clicking the icon
again while it runs just opens the page; the page's Quit button stops it.

It reads GPS Library\\Workouts\\All workouts.csv, GPS Library\\Health\\*.csv and the trip names in
GPS Library\\Trips, and never changes them. It listens only on 127.0.0.1 and uses no internet.
The only file it writes is Documents\\Training Trends\\trip lines.json (one line per trip, which
the Trip Journal shows).
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from trends import data  # noqa: E402

APP = ROOT / "trends" / "app"
APP_ID = "wilderness-training-trends"
PORT = 8776
MANIFEST = dict(name="Training Trends", short_name="Training", start_url="/", display="standalone",
                background_color="#fbfaf7", theme_color="#30638e",
                icons=[dict(src="/app/icon.png", sizes="256x256", type="image/png")])


class Trends:
    """Works out the trends once, and again only when a table changes."""

    def __init__(self, lib: Path | None = None, out: Path | None = None):
        self.lib = Path(lib) if lib else data.library_dir()
        self.out = out
        self._key = None
        self._res = None
        self.lock = threading.Lock()

    def stamp(self):
        files = []
        for sub, pat in (("Workouts", "*.csv"), ("Health", "*.csv"), ("Trips", "*/*.gpx")):
            d = self.lib / sub
            if d.exists():
                files += [(str(p), p.stat().st_mtime, p.stat().st_size) for p in d.glob(pat)]
        return (data.VERSION, time.strftime("%Y-%m-%d"), tuple(sorted(files)))

    def result(self):
        with self.lock:
            k = self.stamp()
            if k != self._key:
                self._res = data.build(self.lib)
                self._key = k
                try:
                    data.write_trip_lines(self._res, self.out)
                except OSError as e:
                    print("Could not write trip lines:", e)
            return self._res


T: Trends | None = None


class Handler(BaseHTTPRequestHandler):
    server_version = "TrainingTrends/1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)) or body is None:
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, base: Path, rel: str):
        base = base.resolve()
        p = (base / rel).resolve()
        if base not in p.parents or not p.is_file():
            return self._send(404, {"error": "not found"})
        self._send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream")

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        try:
            if path in ("/", "/index.html"):
                return self._file(APP, "index.html")
            if path == "/api/ping":
                return self._send(200, {"app": APP_ID})
            if path == "/manifest.json":
                return self._send(200, MANIFEST, "application/manifest+json")
            if path == "/favicon.ico":
                return self._file(APP, "icon.ico")
            if path.startswith("/app/"):
                return self._file(APP, path[5:])
            if path == "/api/trends":
                return self._send(200, T.result())
            if path == "/api/trip-lines":
                return self._send(200, {t["id"]: t["line"] for t in T.result().get("trips", []) if t.get("line")})
            return self._send(404, {"error": "not found"})
        except Exception as e:   # show the problem on the page instead of a dead request
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin not in (None, "null") and not re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?$", origin or ""):
            return self._send(403, {"error": "only this computer can do that"})
        path = urlparse(self.path).path
        if path == "/api/quit":
            self._send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if path == "/api/open-folder":
            folder = T.lib / "Workouts"
            if not folder.exists():
                folder = T.lib
            if folder.exists() and os.name == "nt":
                os.startfile(str(folder))   # noqa: S606  (opens File Explorer on this computer)
                return self._send(200, {"ok": True})
            return self._send(200, {"ok": False, "path": str(folder)})
        return self._send(404, {"error": "not found"})


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def probe(port: int) -> str:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            pass
    except OSError:
        return "free"
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.5) as r:
            return "ours" if json.loads(r.read()).get("app") == APP_ID else "other"
    except (OSError, ValueError):
        return "other"


def quiet_console():
    if sys.stdout is None or sys.stderr is None:
        log = open(ROOT / "training-trends.log", "a", encoding="utf-8", buffering=1)
        log.write(f"\n--- started {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def main(argv=None):
    global T
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--library", help="the GPS Library folder (default Documents\\GPS Library)")
    ap.add_argument("--data", help="where to write trip lines.json (default Documents\\Training Trends)")
    a = ap.parse_args(argv)
    quiet_console()
    srv = None
    for port in range(a.port, a.port + 10):
        state = probe(port)
        if state == "ours":
            if not a.no_browser:
                webbrowser.open(f"http://localhost:{port}/")
            return 0
        if state == "other":
            continue
        try:
            srv = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if srv is None:
        print(f"Ports {a.port}-{a.port + 9} are all used by other programs. Try --port 9200.")
        return 1
    T = Trends(Path(a.library) if a.library else None, Path(a.data) if a.data else None)
    threading.Thread(target=T.result, daemon=True).start()   # get the numbers ready while the page opens
    url = f"http://localhost:{srv.server_address[1]}/"
    print(f"Training Trends is running at {url}  (Quit on the page, or Ctrl+C, stops it)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
