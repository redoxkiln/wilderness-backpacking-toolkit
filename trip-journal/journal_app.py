"""Trip Journal: look back at your trips, tell their stories, and keep them for later.

    python journal_app.py              start it and open http://localhost:8775

On Windows, run `python install_shortcuts.py` once for a Trip Journal icon. Clicking the icon
again while it runs just opens the page; the page's Quit button stops it.

It reads the route planner's trip library and your GPX files, and never changes them. Your
stories, notes and the things you make go in Documents\\Trip Journal. It listens only on
127.0.0.1, so nothing else on the network can reach it. The internet is used only for map
pictures and terrain, which are kept in Trip Journal\\cache so they work offline afterwards.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import mimetypes
import os
import re
import socket
import ssl
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from journal import analysis, fixes, pages, places  # noqa: E402
from journal.store import Store, safe_name, write_json  # noqa: E402

APP = ROOT / "journal" / "app"
APP_ID = "wilderness-trip-journal"
PORT = 8775
MANIFEST = dict(name="Trip Journal", short_name="Trip Journal", start_url="/", display="standalone",
                background_color="#fbfaf7", theme_color="#30638e",
                icons=[dict(src="/app/icon-192.png", sizes="192x192", type="image/png"),
                       dict(src="/app/icon.png", sizes="256x256", type="image/png")])

# Map pictures and terrain. Fetched by this program (so pages can be saved as pictures and
# videos) and kept in the cache folder.
TILES = {
    "topo": ("https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile/{z}/{y}/{x}", "jpg"),
    "photo": ("https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}", "jpg"),
    "terrain": ("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png", "png"),
}
MAX_BODY = 400 * 1024 * 1024


class Journal:
    """Everything the pages ask for, in one place."""

    def __init__(self, data_dir: Path | None = None, lib_dir: Path | None = None):
        self.L = places.library_module()
        self.lib_dir = Path(lib_dir) if lib_dir else places.library_dir()
        self.store = Store(data_dir or places.data_dir())
        self.planner = places.planner_dir()
        self._lib = None
        self._lib_mtime = None
        self._gpx_cache = {}
        self.curve = analysis.DEFAULT_CURVE
        self.curve_n = 0
        self.lock = threading.RLock()

    # --- the planner's library ---
    def lib(self):
        p = self.L.lib_path(self.lib_dir)
        m = p.stat().st_mtime if p.exists() else None
        with self.lock:
            if self._lib is None or m != self._lib_mtime:
                self._lib = self.L.load(self.lib_dir)
                self._lib_mtime = m
                self._gpx_cache = {}
            return self._lib

    def journal_trips(self):
        """Trips worth a journal page: real outings with times, not saved routes or drives."""
        lib = self.lib()
        return {k: t for k, t in lib["trips"].items()
                if t.get("type") in ("backpack", "day hike") and t.get("start") and not t.get("hidden")}

    def trip_list(self):
        stories = self.store.has_story()
        out = []
        for k, t in self.journal_trips().items():
            j = stories.get(k, {})
            out.append(dict(id=k, name=j.get("title") or t["name"], planner_name=t["name"], region=t.get("region"),
                            start=t["start"], end=t.get("end"), days=t.get("days"), mi=t.get("mi"), gain_ft=t.get("gain_ft"),
                            high_ft=t.get("high_ft"), type=t["type"], auto_hidden=t.get("auto_hidden", False),
                            story=bool(j) and not j.get("empty"), private=bool(j.get("private")), lat=t.get("lat"), lon=t.get("lon")))
        out.sort(key=lambda x: x["start"], reverse=True)
        return out

    def thumb(self, tid):
        """The trip's line from the planner's simplified copy, for the small pictures on the Trips screen."""
        t = self.lib()["trips"].get(tid)
        if not t:
            return None
        lines = []
        for k in t["tracks"]:
            p = self.L.geom_path(k, self.lib_dir)
            if p.exists():
                pts = json.loads(p.read_text(encoding="utf-8"))
                step = max(1, len(pts) // 150)
                lines.append([[round(q[1], 5), round(q[0], 5)] for q in pts[::step]])
        return lines

    # --- one trip ---
    def analysis(self, tid, off=None):
        lib = self.lib()
        t = lib["trips"].get(tid)
        if not t:
            return None
        if off is None:
            off = self.store.get(tid, t)["cleanup_off"]
        ids = analysis.trip_track_ids(lib, t)
        key = hashlib.sha1(json.dumps([analysis.VERSION, ids, sorted(off), self.curve]).encode()).hexdigest()
        name = f"analysis/{tid}.json"
        got = self.store.cached(name, key)
        if got is not None:
            return got
        with self.lock:
            pts = analysis.trip_points(lib, t, self.L, self._gpx_cache)
        res = analysis.analyze(pts, self.curve, off) if pts else dict(days=[], missing=[], fixes=[], insights=[],
                                                                       total=dict(mi=t.get("mi"), gain_ft=t.get("gain_ft") or 0, high_ft=t.get("high_ft"), moving_h=None, days=t.get("days")))
        if not pts:
            res["no_times"] = True
        self.store.put_cache(name, key, res)
        return res

    def trip(self, tid):
        t = self.lib()["trips"].get(tid)
        if not t:
            return None
        j = self.store.get(tid, t)
        an = self.analysis(tid, j["cleanup_off"])
        wpts = [self.lib()["waypoints"][w] for w in t.get("waypoints", []) if w in self.lib()["waypoints"]]
        lib = self.lib()
        tracks = [dict(id=k, name=lib["tracks"][k].get("name"), date=lib["tracks"][k].get("date"), mi=lib["tracks"][k].get("mi"),
                       file=Path((lib["tracks"][k].get("files") or [""])[0]).name) for k in t["tracks"] if k in lib["tracks"]]
        near = sorted((abs((date.fromisoformat(o["start"]) - date.fromisoformat(t["start"])).days), k)
                      for k, o in self.journal_trips().items() if k != tid and o.get("start") and t.get("start"))
        others = [dict(id=k, name=lib["trips"][k]["name"], start=lib["trips"][k]["start"]) for _, k in near[:25]]
        return dict(id=tid, trip={k: t.get(k) for k in ("name", "region", "start", "end", "days", "mi", "gain_ft", "high_ft", "type", "bbox", "notes", "hidden")},
                    tracks=tracks, others=others, fixed=fixes.is_fixed(lib, t),
                    journal=j, analysis=an, curve=self.curve,
                    waypoints=[dict(name=w["name"], lat=w["lat"], lon=w["lon"], kind=w.get("kind")) for w in wpts])

    def make_page(self, tid):
        t = self.lib()["trips"][tid]
        j = self.store.get(tid, t)
        an = self.analysis(tid, j["cleanup_off"])
        f = self.store.folder(tid, t, create=True)
        (f / "Trip page.html").write_text(pages.trip_page(t, an, j, j["recordings"]), encoding="utf-8")
        self.make_start_here()
        return f / "Trip page.html"

    def make_start_here(self):
        lib = self.lib()
        entries = []
        for jf in (self.store.root / "trips").glob("*/journal.json"):
            if not (jf.parent / "Trip page.html").exists():
                continue
            j = json.loads(jf.read_text(encoding="utf-8"))
            t = lib["trips"].get(j.get("trip_id"), {})
            if j.get("private"):
                continue
            entries.append(dict(title=j.get("title") or t.get("name") or j.get("name"), when=pages.nice_date(t.get("start") or j.get("start")),
                                start=t.get("start") or j.get("start") or "", mi=t.get("mi", ""), days=t.get("days", ""),
                                href=f"trips/{jf.parent.name}/Trip page.html", story=bool(j.get("story"))))
        entries.sort(key=lambda e: e["start"], reverse=True)
        (self.store.root / "Start here.html").write_text(pages.start_here(entries), encoding="utf-8")

    # --- several trips ---
    def group(self, ids):
        rows = []
        for tid in ids:
            t = self.lib()["trips"].get(tid)
            an = self.analysis(tid) if t else None
            if not an or not an["days"]:
                continue
            j = self.store.get(tid, t)
            rows.append(dict(id=tid, name=j.get("title") or t["name"], start=t["start"], analysis=an))
        rows.sort(key=lambda r: r["start"])
        table = [dict(id=r["id"], name=r["name"], start=r["start"], total=r["analysis"]["total"],
                      days=[{k: d.get(k) for k in ("n", "date", "mi", "gain_ft", "moving_h", "mph", "pace_pct", "high_ft")} for d in r["analysis"]["days"]],
                      missing=len(r["analysis"]["missing"])) for r in rows]
        return dict(rows=table, sentences=analysis.group_summary(rows))

    def everything(self):
        years = {}
        for t in self.journal_trips().values():
            if t.get("auto_hidden"):
                continue
            y = years.setdefault(t["start"][:4], dict(year=t["start"][:4], trips=0, nights=0, mi=0.0, gain_ft=0))
            y["trips"] += 1
            y["nights"] += max(0, (t.get("days") or 1) - 1)
            y["mi"] += t.get("mi") or 0
            y["gain_ft"] += t.get("gain_ft") or 0
        for y in years.values():
            y["mi"] = round(y["mi"], 1)
        return dict(years=sorted(years.values(), key=lambda y: y["year"]), curve=self.curve, curve_n=self.curve_n)

    def work_out_pace(self):
        """Your usual pace by slope, from every trip. Kept until the library changes."""
        p = self.L.lib_path(self.lib_dir)
        key = f"{analysis.VERSION}-{p.stat().st_mtime if p.exists() else 0}"
        got = self.store.cached("pace_curve.json", key)
        if got:
            self.curve, self.curve_n = [tuple(c) for c in got["curve"]], got["n"]
            return
        lib = self.lib()
        allpts = []
        for t in self.journal_trips().values():
            with self.lock:
                pts = analysis.trip_points(lib, t, self.L, self._gpx_cache)
            if pts:
                allpts.append(pts)
        curve, n = analysis.pace_curve(allpts)
        self.store.put_cache("pace_curve.json", key, dict(curve=curve, n=n))
        self.curve, self.curve_n = [tuple(c) for c in curve], n

    def hiker_profile(self):
        """Your pace by slope, written for the route planner to use when it estimates hiking times."""
        if not self.planner:
            return None
        g = self.group([t for t in self.journal_trips()])
        hrs = sorted(d["moving_h"] for r in g["rows"] if len(r["days"]) >= 3 for d in r["days"] if d["moving_h"] and d["moving_h"] >= 1)
        prof = dict(made_by="Trip Journal", made=time.strftime("%Y-%m-%d"),
                    pace_kmh_by_slope=[dict(slope_from=a, slope_to=b, kmh=v) for a, b, v in self.curve],
                    stretches=self.curve_n,
                    walking_hours_per_day=dict(typical=hrs[len(hrs) // 2], low=hrs[len(hrs) // 5], high=hrs[len(hrs) * 4 // 5]) if hrs else None)
        p = self.planner / "library" / "hiker_profile.json"
        write_json(p, prof)
        return p

    # --- your fixes to the trip grouping ---
    def fix(self, body):
        """Join, split, move, ignore, rename... then let the planner regroup and save."""
        with self.lock:
            lib = self.L.load(self.lib_dir)
            folders = []
            if body.get("action") == "join":
                folders = [self.store.folder(i, lib["trips"].get(i)) for i in body.get("trips", [])]
            track = fixes.apply(lib, body)
            self.L.group_trips(lib)
            lib["pace"] = self.L.pace_summary(lib)
            self.L.save(lib, self.lib_dir)
            self._lib = None
            new_id = fixes.trip_of(lib, track) if track else None
            if new_id and folders:
                self.store.merge(new_id, lib["trips"][new_id], folders)
            return new_id

    def hidden(self):
        """Trips you hid, very short ones hidden automatically, and tracks you said are not a trip."""
        lib = self.lib()
        trips = [dict(id=k, name=t["name"], start=t.get("start"), mi=t.get("mi"), why="hidden by you" if t.get("hidden") else "very short")
                 for k, t in lib["trips"].items() if t.get("type") in ("backpack", "day hike") and t.get("start")
                 and (t.get("hidden") or t.get("auto_hidden"))]
        tracks = [dict(id=k, name=lib["tracks"][k].get("name"), date=lib["tracks"][k].get("date"), mi=lib["tracks"][k].get("mi"),
                       file=Path((lib["tracks"][k].get("files") or [""])[0]).name)
                  for k in (lib.get("trip_edits") or {}).get("ignored", []) if k in lib["tracks"]]
        trips.sort(key=lambda x: x["start"] or "", reverse=True)
        tracks.sort(key=lambda x: x["date"] or "", reverse=True)
        return dict(trips=trips, tracks=tracks)

    # --- wishlist ---
    def plan_this(self, item):
        if not self.planner:
            raise RuntimeError("Could not find the route planner folder.")
        p = self.planner / "wishlist" / (safe_name(item.get("name") or "trip") + ".json")
        write_json(p, dict(item, sent_from="Trip Journal", sent=time.strftime("%Y-%m-%d %H:%M")))
        return p


J: Journal | None = None
TILE_LOCK = threading.Semaphore(6)


def fetch_tile(src, z, x, y):
    url_t, ext = TILES[src]
    p = J.store.cache / "tiles" / src / str(z) / str(x) / f"{y}.{ext}"
    if p.exists():
        return p.read_bytes(), ext
    url = url_t.format(z=z, x=x, y=y)
    ctx = None
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    req = urllib.request.Request(url, headers={"User-Agent": "TripJournal/1 (personal desktop app)"})
    with TILE_LOCK, urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        data = r.read()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data, ext


class Handler(BaseHTTPRequestHandler):
    server_version = "TripJournal/1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", cache=False):
        if isinstance(body, (dict, list)) or body is None:
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, base: Path, rel: str, cache=False):
        base = base.resolve()
        p = (base / rel).resolve()
        if base not in p.parents or not p.is_file():
            return self._send(404, {"error": "not found"})
        self._send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream", cache)

    def do_GET(self):
        u = urlparse(self.path)
        path = unquote(u.path)
        q = parse_qs(u.query)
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
            if path.startswith("/vendor/"):
                return self._file(ROOT / "vendor", path[8:], cache=True)
            if path.startswith("/media/"):
                return self._file(J.store.root / "trips", path[7:])
            if path == "/data/Start here.html":
                return self._file(J.store.root, "Start here.html")
            m = re.fullmatch(r"/tiles/(\w+)/(\d+)/(\d+)/(\d+)", path)
            if m and m.group(1) in TILES:
                try:
                    data, ext = fetch_tile(m.group(1), *map(int, m.groups()[1:]))
                except Exception:
                    return self._send(404, {"error": "map picture not available (offline?)"})
                return self._send(200, data, "image/png" if ext == "png" else "image/jpeg", cache=True)
            if path == "/api/trips":
                return self._send(200, dict(trips=J.trip_list(), data=str(J.store.root), planner=str(J.planner or ""),
                                            curve_ready=J.curve_n > 0))
            m = re.fullmatch(r"/api/thumb/(\w+)", path)
            if m:
                return self._send(200, J.thumb(m.group(1)))
            m = re.fullmatch(r"/api/trip/(\w+)", path)
            if m:
                d = J.trip(m.group(1))
                return self._send(200, d) if d else self._send(404, {"error": "no such trip"})
            if path == "/api/group":
                ids = [i for i in (q.get("ids", [""])[0]).split(",") if i]
                if not ids:
                    ids = [t["id"] for t in J.trip_list() if t["type"] == "backpack" and not t["auto_hidden"]]
                return self._send(200, J.group(ids))
            if path == "/api/everything":
                return self._send(200, J.everything())
            if path == "/api/wishlist":
                return self._send(200, J.store.wishlist())
            if path == "/api/hidden":
                return self._send(200, J.hidden())
            return self._send(404, {"error": "not found"})
        except Exception as e:   # show the problem on the page instead of a dead request
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin not in (None, "null") and not re.match(r"https?://(localhost|127\.0\.0\.1)(:\d+)?$", origin or ""):
            return self._send(403, {"error": "only this computer can change the journal"})
        u = urlparse(self.path)
        path = u.path
        q = parse_qs(u.query)
        if path == "/api/quit":
            self._send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self._send(413, {"error": "too big"})
        raw = self.rfile.read(n)
        try:
            return self._post(path, q, raw)
        except Exception as e:
            return self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _post(self, path, q, raw):
        is_json = (self.headers.get("Content-Type") or "").startswith("application/json")
        body = json.loads(raw or b"{}") if is_json else {}
        lib = J.lib()
        m = re.fullmatch(r"/api/trip/(\w+)(/\w+)?", path)
        if m and m.group(1) in lib["trips"]:
            tid, what = m.group(1), (m.group(2) or "")[1:]
            t = lib["trips"][tid]
            if what == "":
                J.store.update(tid, t, body)
                return self._send(200, {"ok": True})
            if what == "recording":
                ext = "mp4" if "mp4" in (self.headers.get("Content-Type") or "") else "webm"
                day = q.get("day", [None])[0]
                name = J.store.add_recording(tid, t, raw, ext, q.get("label", ["Story"])[0], day,
                                             *(float(q[k][0]) if k in q else None for k in ("lat", "lon")))
                return self._send(200, {"ok": True, "name": name})
            if what == "page":
                p = J.make_page(tid)
                return self._send(200, {"ok": True, "path": str(p), "url": "/media/" + p.parent.name + "/" + p.name})
            if what == "made":
                name = q.get("name", [""])[0]
                if name not in ("postcard.png", "video.webm", "video.mp4"):
                    return self._send(400, {"error": "bad name"})
                p = J.store.save_made(tid, t, name, raw)
                return self._send(200, {"ok": True, "path": str(p), "url": "/media/" + p.parent.name + "/" + p.name})
        if path == "/api/fix":
            try:
                new_id = J.fix(body)
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            return self._send(200, {"ok": True, "trip": new_id})
        if path == "/api/wishlist":
            items = body.get("items", [])
            J.store.save_wishlist(items)
            return self._send(200, {"ok": True})
        if path == "/api/plan":
            p = J.plan_this(body)
            return self._send(200, {"ok": True, "path": str(p)})
        if path == "/api/hiker-profile":
            p = J.hiker_profile()
            return self._send(200, {"ok": bool(p), "path": str(p or "")})
        if path == "/api/start-here":
            J.make_start_here()
            return self._send(200, {"ok": True, "url": "/data/Start here.html"})
        if path == "/api/open-folder":
            folder = Path(body.get("folder") or J.store.root)
            root = J.store.root.resolve()
            if (folder.resolve() == root or root in folder.resolve().parents) and folder.exists() and os.name == "nt":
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
    return "ours" if already_running(port) else "other"


def already_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.5) as r:
            return json.loads(r.read()).get("app") == APP_ID
    except (OSError, ValueError):
        return False


def quiet_console():
    if sys.stdout is None or sys.stderr is None:
        log = open(ROOT / "trip-journal.log", "a", encoding="utf-8", buffering=1)
        log.write(f"\n--- started {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def main(argv=None):
    global J
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--data", help="folder for your stories and things you make (default Documents\\Trip Journal)")
    ap.add_argument("--library", help="the route planner's library folder (default: the planner's own)")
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
        print(f"Ports {a.port}-{a.port + 9} are all used by other programs. Try --port 9100.")
        return 1
    J = Journal(Path(a.data) if a.data else None, Path(a.library) if a.library else None)
    threading.Thread(target=J.work_out_pace, daemon=True).start()
    url = f"http://localhost:{srv.server_address[1]}/"
    print(f"Trip Journal is running at {url}  (Quit on the page, or Ctrl+C, stops it)")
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
