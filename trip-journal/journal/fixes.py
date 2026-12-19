"""Fix the automatic trip grouping by hand: join trips, split off a day, move a track to another
trip, say a track is not a trip at all, rename, change the kind of trip, hide, and undo.

Fixes are kept in the route planner's trip_fixes.json (next to library.json), so both apps show
the same trips and the fixes survive every re-import. GPX files are never changed.
"""
from __future__ import annotations

TRIP_FIELDS = ("name", "type", "hidden")
TYPES = ("backpack", "day hike")


def _fixes(lib):
    te = lib.setdefault("trip_edits", {})
    te.setdefault("groups", [])
    te.setdefault("ignored", [])
    return te


def _ungroup(te, tracks):
    """Takes tracks out of any group you made before (a track belongs to one trip only)."""
    tracks = set(tracks)
    te["groups"] = [g2 for g2 in ([k for k in g if k not in tracks] for g in te["groups"]) if g2]


def _group(te, tracks):
    tracks = list(dict.fromkeys(tracks))
    if tracks:
        _ungroup(te, tracks)
        te["groups"].append(tracks)


def trip_of(lib, track):
    return next((k for k, t in lib["trips"].items() if track in t.get("tracks", [])), None)


def apply(lib, body):
    """Changes lib in place (not saved, not regrouped). Returns a track to find the trip by afterwards."""
    te = _fixes(lib)
    act = body.get("action")
    trips = lib["trips"]
    if act == "join":
        ids = [i for i in body.get("trips", []) if i in trips]
        if len(ids) < 2:
            raise ValueError("Pick at least two trips to join.")
        tracks = [k for i in ids for k in trips[i]["tracks"]]
        _group(te, tracks)
        # the joined trip keeps the name you gave the first one, if any
        return sorted(tracks, key=lambda k: (lib["tracks"][k].get("start") or "9999"))[0]
    if act in ("split", "move"):
        tid = body.get("trip")
        moving = [k for k in body.get("tracks", []) if tid in trips and k in trips[tid]["tracks"]]
        if not moving:
            raise ValueError("Pick the day or track to move.")
        rest = [k for k in trips[tid]["tracks"] if k not in moving]
        if act == "move":
            to = body.get("to")
            if to not in trips or to == tid:
                raise ValueError("Pick the trip to move it to.")
            _group(te, rest)
            _group(te, trips[to]["tracks"] + moving)
        else:
            _group(te, rest)
            _group(te, moving)
        return moving[0]
    if act == "ignore":
        tracks = [k for k in body.get("tracks", []) if k in lib["tracks"]]
        _ungroup(te, tracks)
        te["ignored"] = sorted(set(te["ignored"]) | set(tracks))
        return None
    if act == "unignore":
        te["ignored"] = [k for k in te["ignored"] if k not in body.get("tracks", [])]
        return (body.get("tracks") or [None])[0]
    if act == "reset":
        tid = body.get("trip")
        if tid in trips:
            mine = set(trips[tid]["tracks"])
            te["groups"] = [g for g in te["groups"] if not mine & set(g)]
            t = trips[tid]
            for f in TRIP_FIELDS:
                if t.get("edited", {}).pop(f, None):
                    t.pop(f, None)
            return trips[tid]["tracks"][0]
        return None
    if act == "set":
        tid = body.get("trip")
        if tid not in trips:
            raise ValueError("No such trip.")
        t = trips[tid]
        for f in TRIP_FIELDS:
            if f in body:
                v = body[f]
                if f == "type" and v not in TYPES:
                    raise ValueError("Unknown kind of trip.")
                if f == "name":
                    v = str(v).strip()[:120] or t.get("auto_name")
                t[f] = v
                t.setdefault("edited", {})[f] = True
        return t["tracks"][0]
    raise ValueError("Unknown change.")


def is_fixed(lib, trip):
    """True if you changed this trip by hand (so the page can say so and offer to undo it)."""
    te = lib.get("trip_edits") or {}
    mine = set(trip.get("tracks", []))
    return any(mine & set(g) for g in te.get("groups", [])) or any(trip.get("edited", {}).get(f) for f in TRIP_FIELDS)
