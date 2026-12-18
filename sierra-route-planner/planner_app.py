"""The route planner's map app: your trip library on a map, in your browser.

    python planner_app.py                 start it and open http://localhost:8765
    python planner_app.py --import "C:\\Users\\you\\Documents\\Garmin"   read GPX files first

On Windows, run `python install_shortcuts.py` once: it puts a Route Planner icon on the
desktop and in the Start menu that starts this with no console window. Clicking the icon
again while it runs just opens the page. The page's Quit button stops it.

It runs only on this computer (it listens on 127.0.0.1, so nothing else on the network can
reach it) and only reads your GPX folders.
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta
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

from planner import basemaps, clickplan, library  # noqa: E402

APP = ROOT / "planner" / "app"
LOCK = threading.Lock()
EDITABLE_TRIP = ("name", "notes", "hidden")
EDITABLE_WPT = ("name", "kind", "note")
APP_ID = "wilderness-route-planner"
MANIFEST = dict(name="Route Planner", short_name="Route Planner", start_url="/", display="standalone",
                background_color="#ffffff", theme_color="#2f6b4f",
                icons=[dict(src="/app/icon-192.png", sizes="192x192", type="image/png"),
                       dict(src="/app/icon.png", sizes="256x256", type="image/png")])


def trip_list(lib):
    out = []
    for k, t in lib["trips"].items():
        out.append(dict(id=k, **{f: t.get(f) for f in ("name", "status", "type", "region", "start", "end", "days", "mi",
                                                         "gain_ft", "high_ft", "mph", "hidden", "auto_hidden", "bbox")},
                        n_wpts=len(t.get("waypoints", []))))
    for k, t in library.planned_trips(ROOT).items():
        out.append(dict(id=k, **t))
    return out


def trip_detail(lib, tid):
    if tid.startswith("p-"):
        folder = tid[2:]
        t = library.planned_trips(ROOT).get(tid)
        if not t:
            return None
        raw = json.loads((ROOT / "trips" / folder / "trip.json").read_text(encoding="utf-8"))
        days = [dict(day=d.get("day"), date=d.get("date"), mi=d.get("miles"), gain_ft=d.get("gain_ft"), loss_ft=d.get("loss_ft"),
                     high_ft=d.get("high_ft"), hours=d.get("hours"), off_trail_pct=d.get("off_trail_pct"),
                     camp=(d.get("camp") or {}).get("label")) for d in raw.get("days", [])]
        return dict(id=tid, **t, days_list=days, geojson=with_elevation(library.planned_geojson(folder, ROOT), t.get("area")), waypoints=[],
                    map_url=f"/trips/{folder}/map.html" if t.get("has_map") else None)
    t = lib["trips"].get(tid)
    if not t:
        return None
    feats, days = [], {}
    for k in t["tracks"]:
        tr = lib["tracks"][k]
        g = library.geom_path(k)
        pts = json.loads(g.read_text(encoding="utf-8")) if g.exists() else []
        feats.append(dict(type="Feature", properties=dict(track=k, date=tr["date"], name=tr["name"]),
                          geometry=dict(type="LineString", coordinates=[[p[1], p[0], p[2] if len(p) > 2 else None] for p in pts])))
        d = days.setdefault(tr["date"] or "", dict(date=tr["date"], mi=0, gain_ft=0, high_ft=0, moving_h=0))
        d["mi"] += tr["mi"]
        d["gain_ft"] += tr["gain_ft"]
        d["high_ft"] = max(d["high_ft"], tr["high_ft"] or 0)
        d["moving_h"] += tr["moving_h"] or 0
    if t.get("start") and t.get("end") and t.get("type") != "route":
        # a day inside the trip with nothing recorded (a layover) still gets its row
        day = date.fromisoformat(t["start"])
        while day <= date.fromisoformat(t["end"]):
            days.setdefault(day.isoformat(), dict(date=day.isoformat(), mi=0, gain_ft=0, high_ft=0, moving_h=0, rest=True))
            day += timedelta(days=1)
    dl = sorted(days.values(), key=lambda d: d["date"] or "")
    for i, d in enumerate(dl):
        d["day"] = i + 1
        d["mi"] = round(d["mi"], 1)
        d["moving_h"] = round(d["moving_h"], 1) or None
        d["mph"] = round(d["mi"] / d["moving_h"], 2) if d["moving_h"] else None
    wp = [dict(id=w, **lib["waypoints"][w]) for w in t.get("waypoints", [])]
    return dict(id=tid, **{k: v for k, v in t.items() if k not in ("tracks", "waypoints", "edited")},
                days_list=dl, geojson=dict(type="FeatureCollection", features=feats), waypoints=wp,
                files=sorted({f for k in t["tracks"] for f in lib["tracks"][k].get("files", [])}))


def with_elevation(gj, area):
    """Planned trips' lines carry no heights: read them from the area's elevation grid."""
    if not gj or not area or not clickplan.area_ready(area, ROOT):
        return gj
    try:
        g = clickplan.load_area(area, ROOT)["grid"]
    except Exception:  # noqa: BLE001  the profile is optional
        return gj
    import numpy as np
    for f in gj.get("features", []):
        geo = f.get("geometry") or {}
        if geo.get("type") != "LineString" or not geo.get("coordinates"):
            continue
        cs = geo["coordinates"]
        r, c = g.lonlat_to_rc([p[0] for p in cs], [p[1] for p in cs])
        r = np.clip(r, 0, g.shape[0] - 1)
        c = np.clip(c, 0, g.shape[1] - 1)
        z = g.z[r, c] * 3.28084
        geo["coordinates"] = [[p[0], p[1], round(float(h))] for p, h in zip(cs, z)]
    return gj


class Handler(BaseHTTPRequestHandler):
    server_version = "RoutePlanner/1"

    def log_message(self, fmt, *args):   # quiet
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, base: Path, rel: str):
        p = (base / rel).resolve()
        if base.resolve() not in p.parents and p != base.resolve() or not p.is_file():
            return self._send(404, {"error": "not found"})
        self._send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream")

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html"):
            html = (APP / "app.html").read_text(encoding="utf-8")
            html = html.replace("/*BASEMAPS_JS*/", basemaps.basemaps_js())
            return self._send(200, html, "text/html; charset=utf-8")
        if path == "/api/ping":
            return self._send(200, {"app": APP_ID})
        if path == "/manifest.json":
            return self._send(200, MANIFEST, "application/manifest+json")
        if path == "/favicon.ico":
            return self._file(APP, "icon.ico")
        if path.startswith("/app/"):
            return self._file(APP, path[5:])
        if path.startswith("/vendor/"):
            return self._file(ROOT / "vendor", path[8:])
        if path.startswith("/trips/"):
            return self._file(ROOT / "trips", path[7:])
        if path.startswith("/areas/"):
            return self._file(ROOT / "areas", path[7:])
        if path == "/api/library":
            lib = library.load()
            areas = [json.loads(f.read_text(encoding="utf-8")) | {"built": (f.parent / f.stem / "grid.npz").exists()}
                     for f in sorted((ROOT / "areas").glob("*.json")) if not f.name.endswith(".prefs.json")]
            return self._send(200, dict(trips=trip_list(lib), pace=lib.get("pace"), sources=lib.get("sources", []),
                                        basemaps=basemaps.basemap_list("/areas/emigrant/tiles"),
                                        areas=[dict(name=a.get("name"), title=a.get("title"), built=a["built"], bbox=a.get("bbox")) for a in areas]))
        m = re.fullmatch(r"/api/plan/load/([\w-]+)", path)
        if m:
            d = clickplan.load_clicked(m.group(1), ROOT)
            return self._send(200, d) if d else self._send(404, {"error": "This trip wasn't drawn on the map, so it can't be edited here."})
        m = re.fullmatch(r"/api/trip/([^/]+)", path)
        if m:
            d = trip_detail(library.load(), m.group(1))
            return self._send(200, d) if d else self._send(404, {"error": "no such trip"})
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.headers.get("Origin") not in (None, "null") and not re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?$", self.headers.get("Origin", "")):
            return self._send(403, {"error": "only this computer can change the library"})
        path = urlparse(self.path).path
        if path == "/api/quit":
            self._send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad request"})
        if path.startswith("/api/plan/"):
            return self._plan(path, body)
        with LOCK:
            lib = library.load()
            m = re.fullmatch(r"/api/trip/(\w+)", path)
            if m and m.group(1) in lib["trips"]:
                t = lib["trips"][m.group(1)]
                for f in EDITABLE_TRIP:
                    if f in body:
                        t[f] = body[f]
                        t.setdefault("edited", {})[f] = True
                library.save(lib)
                return self._send(200, {"ok": True})
            m = re.fullmatch(r"/api/waypoint/(\w+)", path)
            if m and m.group(1) in lib["waypoints"]:
                w = lib["waypoints"][m.group(1)]
                for f in EDITABLE_WPT:
                    if f in body and (f != "kind" or body[f] in library.WAYPOINT_KINDS):
                        w[f] = body[f]
                library.save(lib)
                return self._send(200, {"ok": True})
            if path == "/api/import":
                folders = [f for f in body.get("folders", []) if f]
                missing = [f for f in folders if not Path(f).exists()]
                if missing:
                    return self._send(400, {"error": "Not found on this computer: " + ", ".join(missing)})
                msgs = []
                library.import_folders(folders, log=msgs.append)
                return self._send(200, {"ok": True, "message": " ".join(msgs)})
        self._send(404, {"error": "not found"})

    def _plan(self, path, body):
        try:
            if path == "/api/plan/leg":
                a, b = body.get("a"), body.get("b")
                leg = clickplan.route_leg(body.get("area"), (float(a[0]), float(a[1])), (float(b[0]), float(b[1])),
                                          body.get("mode", "trail"), ROOT)
                return self._send(200, leg)
            if path == "/api/plan/save":
                plan = body.get("plan") or {}
                folder = clickplan.folder_name(plan.get("name") or "")
                out = ROOT / "trips" / folder
                if out.exists() and not (body.get("replace") and (out / "clicked_plan.json").exists()):
                    return self._send(409, {"error": f"A trip named '{plan.get('name')}' already exists. Give this one another name."})
                msgs = []
                folder = clickplan.save_trip(plan, ROOT, log=msgs.append)
                return self._send(200, {"ok": True, "id": "p-" + folder, "folder": folder})
        except clickplan.PlanError as e:
            return self._send(400, {"error": str(e)})
        except (TypeError, ValueError, IndexError, KeyError) as e:
            return self._send(400, {"error": f"Bad request: {e}"})
        except SystemExit as e:            # the trip pipeline reports problems this way
            return self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001  keep the app running; say what went wrong
            import traceback
            traceback.print_exc()
            return self._send(500, {"error": f"Something went wrong: {e}"})
        self._send(404, {"error": "not found"})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--import", dest="folders", nargs="*", default=None, help="GPX folders or files to read into the library first")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    quiet_console()
    srv = None
    for port in range(a.port, a.port + 10):
        state = probe(port)
        if state == "ours":              # clicked the icon again: just show the page
            if not a.no_browser:
                webbrowser.open(f"http://localhost:{port}/")
            return 0
        if state == "other":             # another program has this port: try the next one
            continue
        try:
            srv = Server(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if srv is None:
        print(f"Ports {a.port}-{a.port + 9} are all used by other programs. Try --port 9000.")
        return 1
    if a.folders:
        library.import_folders(a.folders)
    url = f"http://localhost:{srv.server_address[1]}/"
    print(f"Route planner is running at {url}  (press Ctrl+C or use Quit on the page to stop it)")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    srv.server_close()
    return 0


class Server(ThreadingHTTPServer):
    # On Windows, address reuse lets a second program bind a port that is already in use,
    # and requests then go to either one. Refuse instead, so we move to the next port.
    allow_reuse_address = os.name != "nt"


def probe(port: int) -> str:
    """'ours' if the route planner answers on this port, 'other' if something else does, else 'free'."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            pass
    except OSError:
        return "free"
    return "ours" if already_running(port) else "other"


def already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == APP_ID
    except (OSError, ValueError):
        return False


def quiet_console():
    """Under pythonw (no console window) there is nowhere to print, so write to a log file."""
    if sys.stdout is None or sys.stderr is None:
        log = open(ROOT / "route-planner.log", "a", encoding="utf-8", buffering=1)
        log.write(f"\n--- started {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


if __name__ == "__main__":
    sys.exit(main())
