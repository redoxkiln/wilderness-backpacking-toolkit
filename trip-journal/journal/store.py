"""The journal's own files, kept apart from the GPS files and the app's code.

    Trip Journal\\
      Start here.html                 opens in any browser, no app needed: every trip page
      trips\\2026-07-16 Emigrant Wilderness\\
        journal.json                  your title, story, notes, day notes, cleanup choices
        Trip page.html                a copy of the trip that needs nothing else to open
        recordings\\*.webm            stories you told out loud
        postcard.png, video.webm      things you made
      wishlist.json                   trips you want to do someday
      cache\\                         safe to delete: map tiles and worked-out numbers
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

LOCK = threading.RLock()
FIELDS = ("title", "story", "notes", "day_notes", "cleanup_off", "private", "cover_day")


def _read(p: Path, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(p: Path, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def safe_name(s: str) -> str:
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", s or "").strip(" .")
    return re.sub(r"\s+", " ", s)[:80] or "trip"


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "trips").mkdir(parents=True, exist_ok=True)
        self.cache = self.root / "cache"
        self._index = None

    # --- finding a trip's folder ---
    def _scan(self):
        idx = {}
        for f in (self.root / "trips").glob("*/journal.json"):
            j = _read(f, {})
            if j.get("trip_id"):
                idx[j["trip_id"]] = dict(folder=f.parent, tracks=set(j.get("tracks", [])))
        self._index = idx
        return idx

    def folder(self, trip_id, trip=None, create=False) -> Path | None:
        """A trip's folder. Found by trip id, or by sharing a track if the planner renumbered the trip."""
        with LOCK:
            idx = self._index if self._index is not None else self._scan()
            if trip_id in idx:
                return idx[trip_id]["folder"]
            if trip:
                tracks = set(trip.get("tracks", []))
                for old_id, v in idx.items():
                    if tracks & v["tracks"]:
                        return v["folder"]
            if not create or not trip:
                return None
            base = safe_name(f"{trip.get('start') or 'undated'} {trip.get('name') or ''}")
            p = self.root / "trips" / base
            n = 2
            while p.exists():
                p = self.root / "trips" / f"{base} ({n})"
                n += 1
            p.mkdir(parents=True)
            write_json(p / "journal.json", dict(trip_id=trip_id, tracks=trip.get("tracks", []), name=trip.get("name"),
                                                start=trip.get("start"), created=time.strftime("%Y-%m-%d")))
            self._index = None
            return p

    def get(self, trip_id, trip=None) -> dict:
        f = self.folder(trip_id, trip)
        j = _read(f / "journal.json", {}) if f else {}
        out = {k: j.get(k) for k in FIELDS}
        out["day_notes"] = out["day_notes"] or {}
        out["cleanup_off"] = out["cleanup_off"] or []
        out["recordings"] = []
        out["made"] = []
        if f:
            rec = f / "recordings"
            meta = _read(rec / "recordings.json", {})
            if rec.exists():
                for a in sorted(rec.glob("*.*")):
                    if a.suffix != ".json":
                        out["recordings"].append(dict(file=f"{f.name}/recordings/{a.name}", **meta.get(a.name, {})))
            for name in ("Trip page.html", "postcard.png", "video.webm", "video.mp4"):
                if (f / name).exists():
                    out["made"].append(dict(name=name, file=f"{f.name}/{name}"))
            out["folder"] = str(f)
        return out

    def update(self, trip_id, trip, changes: dict):
        with LOCK:
            f = self.folder(trip_id, trip, create=True)
            j = _read(f / "journal.json", {})
            for k in FIELDS:
                if k in changes:
                    j[k] = changes[k]
            j.update(trip_id=trip_id, tracks=trip.get("tracks", []), name=trip.get("name"), start=trip.get("start"))
            write_json(f / "journal.json", j)
            return f

    def merge(self, trip_id, trip, folders):
        """After trips are joined: one journal folder keeps the stories of all of them.
        The others keep their files and get journal.merged.json, so nothing is deleted."""
        folders = [f for f in dict.fromkeys(folders) if f]
        if len(folders) < 2:
            return
        with LOCK:
            keep = folders[0]
            j = _read(keep / "journal.json", {})
            for f in folders[1:]:
                o = _read(f / "journal.json", {})
                for k in ("story", "notes"):
                    if o.get(k):
                        j[k] = (j.get(k) + "\n\n" if j.get(k) else "") + o[k]
                dn = j.setdefault("day_notes", {})
                for d, txt in (o.get("day_notes") or {}).items():
                    dn[d] = (dn[d] + "\n\n" if dn.get(d) else "") + txt
                rec = f / "recordings"
                if rec.exists():
                    (keep / "recordings").mkdir(exist_ok=True)
                    meta = _read(keep / "recordings" / "recordings.json", {})
                    meta.update(_read(rec / "recordings.json", {}))
                    for a in rec.glob("*.*"):
                        if a.suffix != ".json" and not (keep / "recordings" / a.name).exists():
                            (keep / "recordings" / a.name).write_bytes(a.read_bytes())
                    write_json(keep / "recordings" / "recordings.json", meta)
                (f / "journal.json").replace(f / "journal.merged.json")
            j.update(trip_id=trip_id, tracks=trip.get("tracks", []))
            write_json(keep / "journal.json", j)
            self._index = None

    def add_recording(self, trip_id, trip, data: bytes, ext: str, label: str, day=None, lat=None, lon=None):
        with LOCK:
            f = self.folder(trip_id, trip, create=True) / "recordings"
            f.mkdir(exist_ok=True)
            name = time.strftime("%Y-%m-%d %H%M%S") + "." + ext
            (f / name).write_bytes(data)
            meta = _read(f / "recordings.json", {})
            meta[name] = dict(label=label, day=day, lat=lat, lon=lon)
            write_json(f / "recordings.json", meta)
            return name

    def save_made(self, trip_id, trip, name: str, data: bytes) -> Path:
        f = self.folder(trip_id, trip, create=True)
        p = f / name
        p.write_bytes(data)
        return p

    def has_story(self) -> dict:
        """trip_id -> True for trips with a story, notes or recordings (for the Trips screen)."""
        out = {}
        for f in (self.root / "trips").glob("*/journal.json"):
            j = _read(f, {})
            if j.get("story") or j.get("notes") or any((j.get("day_notes") or {}).values()) or (f.parent / "recordings").exists():
                out[j.get("trip_id")] = dict(title=j.get("title"), private=j.get("private"))
            elif j.get("title"):
                out[j.get("trip_id")] = dict(title=j.get("title"), private=j.get("private"), empty=True)
        return out

    # --- wishlist ---
    def wishlist(self):
        return _read(self.root / "wishlist.json", [])

    def save_wishlist(self, items):
        write_json(self.root / "wishlist.json", items)

    # --- cached numbers ---
    def cached(self, name, key):
        j = _read(self.cache / name, None)
        return j["value"] if j and j.get("key") == key else None

    def put_cache(self, name, key, value):
        write_json(self.cache / name, dict(key=key, value=value))
