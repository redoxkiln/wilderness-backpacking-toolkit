"""Read the workout and health tables in GPS Library and work out the trends.

Everything here is plain Python (no packages). The tables are the ones the Garmin export sort
writes:

    GPS Library\\Workouts\\All workouts.csv        one row per watch activity
    GPS Library\\Health\\Daily health*.csv          one row per day
    GPS Library\\Health\\Body measurements.csv      VO2 max and weight by date (optional)
    GPS Library\\Trips\\YYYY\\YYYY-MM-DD_Place.gpx   the trips (only their names and times are read)

Column names are matched loosely ("Avg HR", "Average heart rate", "avg_hr" all work), so a small
change in the export does not break the app. Nothing is ever written to GPS Library.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "settings.json"
VERSION = 1

# The groups the app shows, in the order of their colors (see app.js GROUPS).
GROUPS = ["polo", "hill", "rowing", "hikes", "paddling", "trip", "other"]
GROUP_NAMES = dict(polo="Kayak polo", hill="Training hikes", rowing="Rowing machine", hikes="Other hikes and runs",
                   paddling="Kayaking", trip="Backpacking trips", other="Everything else")

WEEKS_BEFORE = 8          # training window before a trip
MAX_WALK_MPH = 4.0        # faster than this on a backpacking trip is a GPS glitch or a drive
FT_PER_MI = 5280.0
M_PER_MI = 1609.344


# --------------------------------------------------------------------------- where things are

def settings() -> dict:
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def library_dir() -> Path:
    s = settings().get("library") or os.environ.get("TRAINING_TRENDS_LIBRARY")
    return Path(s) if s else Path.home() / "Documents" / "GPS Library"


def data_dir() -> Path:
    """Where the app keeps its own small files (the one-line-per-trip summary for the journal)."""
    s = settings().get("data") or os.environ.get("TRAINING_TRENDS_DATA")
    return Path(s) if s else Path.home() / "Documents" / "Training Trends"


# --------------------------------------------------------------------------- reading tables

def key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


# Each field: list of accepted column names (compared with key()). First match wins.
WORKOUT_COLS = {
    "id": ["activityid", "id"],
    "start": ["start", "localstart", "starttime", "startlocal", "localstartdatetime", "startdatetime", "date"],
    "category": ["category"],
    "type": ["type", "activitytype"],
    "subtype": ["subtype", "sport", "subsport"],
    "trip": ["trip"],
    "name": ["name", "activityname"],
    "location": ["location", "locationname"],
    "dur_min": ["durationmin", "duration", "elapsedtimemin", "elapsedmin"],
    "moving_min": ["movingtimemin", "movingtime", "movingmin"],
    "mi": ["distancemi", "distancemiles", "miles"],
    "km": ["distancekm", "km"],
    "m": ["distancem", "meters", "metres"],
    "gain_ft": ["elevationgainft", "gainft", "elevgainft", "climbft", "ascentft"],
    "gain_m": ["elevationgainm", "gainm", "ascentm"],
    "avg_hr": ["avghr", "averagehr", "averageheartrate", "avgheartrate"],
    "max_hr": ["maxhr", "maxheartrate"],
    "calories": ["calories"],
    "te_aer": ["aerobicte", "aerobictrainingeffect", "trainingeffectaerobic"],
    "te_ana": ["anaerobicte", "anaerobictrainingeffect", "trainingeffectanaerobic"],
    "load": ["trainingload", "load", "activitytrainingload"],
    "speed_mph": ["avgspeedmph", "averagespeedmph"],
    "strokes": ["strokes", "totalstrokes"],
    "stroke_rate": ["avgstrokerate", "strokerate"],
    "loop": ["loop", "route"],
    "same_hill": ["samehillyn", "samehill", "usualhill"],
    "lat": ["startlat", "latitude", "lat"],
    "lon": ["startlon", "longitude", "lon", "startlng"],
    "fit": ["fitfile", "fitfilepath", "file"],
    "same_time": ["sametimeasactivity", "duplicateof", "sametimeas"],
}
for _z in range(1, 6):
    WORKOUT_COLS[f"z{_z}"] = [f"hrzone{_z}min", f"zone{_z}min", f"hrtimeinzone{_z}", f"timeinzone{_z}min"]

HEALTH_COLS = {
    "date": ["date", "day", "calendardate"],
    "rhr": ["restinghr", "restingheartrate", "rhr"],
    "hrv": ["hrvms", "hrv", "hrvovernightavg", "overnighthrv", "hrvovernightavgms"],
    "sleep_h": ["sleeph", "sleephours", "sleep", "sleepduration", "sleepdurationh"],
    "sleep_score": ["sleepscore"],
    "stress": ["avgstress", "averagestress", "stress"],
    "steps": ["steps", "totalsteps"],
    "bb_high": ["bodybatteryhigh", "bbhigh"],
    "vo2": ["vo2max", "vo2"],
    "weight": ["weightlb", "weightlbs", "weight", "weightkg"],
}


def pick(header: list[str], wanted: dict) -> dict:
    """Map each field to the column index that holds it."""
    keys = [key(h) for h in header]
    out = {}
    for field, names in wanted.items():
        for n in names:
            if n in keys:
                out[field] = keys.index(n)
                break
        else:   # looser: a column whose name starts with the wanted name (e.g. "Duration (minutes)")
            for n in names:
                hit = next((i for i, k in enumerate(keys) if len(n) > 3 and k.startswith(n)), None)
                if hit is not None:
                    out[field] = hit
                    break
    return out


def read_rows(path: Path, wanted: dict):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        r = csv.reader(f)
        header = next(r, [])
        idx = pick(header, wanted)
        for row in r:
            if not row:
                continue
            yield {k: (row[i].strip() if i < len(row) else "") for k, i in idx.items()}, header


def num(s):
    if s is None:
        return None
    s = str(s).strip().replace(",", "")
    if not s or s.lower() in ("nan", "none", "null", "-", "--"):
        return None
    m = re.fullmatch(r"(\d+):(\d\d)(?::(\d\d))?", s)   # 1:23:45 or 23:45 -> minutes
    if m:
        a, b, c = m.groups()
        return int(a) * 60 + int(b) + int(c) / 60 if c else int(a) + int(b) / 60
    try:
        v = float(s)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def when(s) -> datetime | None:
    s = (s or "").strip()
    if not s:
        return None
    s = s.replace("T", " ").replace("Z", "")
    s = re.sub(r"[+-]\d\d:\d\d$", "", s)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%m/%d/%Y %H:%M", "%m/%d/%Y %I:%M %p",
                "%m/%d/%Y", "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:26].split(".")[0], fmt)
        except ValueError:
            continue
    return None


def group_of(category: str, typ: str, trip: str) -> str:
    c = (category or "").lower()
    t = (typ or "").lower()
    both = c + " " + t
    if "polo" in both:
        return "polo"
    if "backpack" in c or (trip and not c):
        return "trip"
    if "rowing" in both or "rower" in both or "erg" == t:
        return "rowing"
    if "training hike" in c or "training" in c and "hike" in c:
        return "hill"
    if "kayak" in both or "paddl" in both or "whitewater" in both or "canoe" in both:
        return "paddling"
    if "hik" in both or "run" in both or "walk" in both:
        return "hikes"
    return "other"


def yes(s) -> bool | None:
    s = (s or "").strip().lower()
    if not s:
        return None
    return s in ("y", "yes", "true", "1", "x")


def load_workouts(lib: Path) -> list[dict]:
    p = lib / "Workouts" / "All workouts.csv"
    if not p.exists():
        cands = sorted((lib / "Workouts").glob("*.csv")) if (lib / "Workouts").exists() else []
        if not cands:
            return []
        p = cands[0]
    out = []
    for r, _ in read_rows(p, WORKOUT_COLS):
        t = when(r.get("start"))
        if not t:
            continue
        mi = num(r.get("mi"))
        if mi is None and num(r.get("km")) is not None:
            mi = num(r.get("km")) / 1.609344
        if mi is None and num(r.get("m")) is not None:
            mi = num(r.get("m")) / M_PER_MI
        gain = num(r.get("gain_ft"))
        if gain is None and num(r.get("gain_m")) is not None:
            gain = num(r.get("gain_m")) * 3.28084
        dur = num(r.get("dur_min"))
        mov = num(r.get("moving_min"))
        zones = [num(r.get(f"z{z}")) for z in range(1, 6)]
        trip = (r.get("trip") or "").strip()
        w = dict(id=r.get("id") or "", t=t, day=t.date(), category=r.get("category") or "", type=r.get("type") or "",
                 name=r.get("name") or "", location=r.get("location") or "", trip=trip,
                 group=group_of(r.get("category"), (r.get("type") or "") + " " + (r.get("subtype") or ""), trip),
                 dur=dur if dur is not None else mov, moving=mov if mov is not None else dur, mi=mi, gain=gain,
                 avg_hr=num(r.get("avg_hr")), max_hr=num(r.get("max_hr")), load=num(r.get("load")),
                 te_aer=num(r.get("te_aer")), te_ana=num(r.get("te_ana")), calories=num(r.get("calories")),
                 strokes=num(r.get("strokes")), stroke_rate=num(r.get("stroke_rate")),
                 zones=zones if any(z is not None for z in zones) else None,
                 loop=r.get("loop") or "", same_hill=yes(r.get("same_hill")))
        if w["avg_hr"] is not None and not 30 <= w["avg_hr"] <= 230:
            w["avg_hr"] = None
        w["lat"], w["lon"] = num(r.get("lat")), num(r.get("lon"))
        # A watch left recording for days (one "workout" of 95 days) would swamp the hours: a workout
        # longer than 8 hours (36 on a trip, where one recording can span a night) keeps its row but no time.
        limit = 36 * 60 if w["group"] == "trip" else 8 * 60
        if (w["dur"] or 0) > limit or (w["dur"] is not None and w["dur"] <= 0):
            w["dur"] = w["moving"] = None
            w["bad_time"] = True
        if w["moving"] is not None and w["dur"] is not None and w["moving"] > w["dur"] * 1.05:
            w["moving"] = w["dur"]
        w["same_time"] = [x.strip() for x in re.split(r"[;,| ]+", r.get("same_time") or "") if x.strip()]
        out.append(w)
    out.sort(key=lambda w: w["t"])
    return drop_doubles(out)


def drop_doubles(ws: list[dict]) -> list[dict]:
    """An activity recorded on two watches at once is listed twice, linked by "Same time as activity".
    Keep one of each pair: the one with heart rate, then the longer one."""
    by_id = {w["id"]: w for w in ws if w["id"]}
    drop = set()
    for w in ws:
        for other_id in w["same_time"]:
            o = by_id.get(other_id)
            if not o or id(o) in drop or id(w) in drop or o is w:
                continue
            score = lambda x: (x["avg_hr"] is not None, x["dur"] or 0, -int(x["id"]) if x["id"].isdigit() else 0)
            drop.add(id(o) if score(w) >= score(o) else id(w))
    return [w for w in ws if id(w) not in drop]


def load_health(lib: Path) -> dict:
    """Daily health by date. Body measurements (VO2 max, weight) are merged in by date."""
    days: dict[date, dict] = {}
    hd = lib / "Health"
    if not hd.exists():
        return days
    files = sorted(hd.glob("Daily health*.csv")) + sorted(hd.glob("Body measurements*.csv"))
    for p in files:
        for r, header in read_rows(p, HEALTH_COLS):
            d = when(r.get("date"))
            if not d:
                continue
            rec = days.setdefault(d.date(), {})
            wcol = pick(header, {"w": HEALTH_COLS["weight"]}).get("w")
            kg = wcol is not None and "kg" in header[wcol].lower()
            for f in ("rhr", "hrv", "sleep_h", "sleep_score", "stress", "steps", "bb_high", "vo2", "weight"):
                v = num(r.get(f))
                if v is None:
                    continue
                if f == "sleep_h" and v > 24:      # minutes or seconds slipped through
                    v = v / 60 if v < 24 * 60 else v / 3600
                if f == "weight" and kg:
                    v *= 2.20462
                if f in ("rhr", "hrv", "stress", "vo2") and v <= 0:
                    continue
                rec[f] = v
    return days


TIME_RE = re.compile(rb"<time>([^<]+)</time>")


def gpx_span(p: Path):
    """First and last time in a GPX file, read from its first and last 64 KB."""
    try:
        size = p.stat().st_size
        with open(p, "rb") as f:
            head = f.read(65536)
            f.seek(max(0, size - 65536))
            tail = f.read()
    except OSError:
        return None, None
    ts = [when(m.decode("ascii", "ignore")) for m in TIME_RE.findall(head)[:200] + TIME_RE.findall(tail)[-200:]]
    ts = [t for t in ts if t and t.year > 1995]
    # the <metadata> time can be the export date: ignore anything more than 40 days from the median
    if not ts:
        return None, None
    mid = sorted(ts)[len(ts) // 2]
    ts = [t for t in ts if abs((t - mid).days) <= 40]
    return min(ts).date(), max(ts).date()


NAME_RE = re.compile(r"(\d{4})-(\d\d)-(\d\d)_(.+)")


def load_trips(lib: Path, workouts: list[dict]) -> list[dict]:
    """Trips from the library's Trips folder, plus any trip named only in the workouts table."""
    trips = {}
    td = lib / "Trips"
    if td.exists():
        for p in sorted(td.glob("*/*.gpx")):
            m = NAME_RE.fullmatch(p.stem)
            if not m:
                continue
            start = date(int(m[1]), int(m[2]), int(m[3]))
            a, b = gpx_span(p)
            end = b if b and start <= b <= start + timedelta(days=40) else start
            trips[p.stem] = dict(id=p.stem, name=m[4], start=start, end=end)
    # trips named in the table that have no GPX (or a slightly different name)
    by_trip: dict[str, list] = {}
    for w in workouts:
        if w["trip"]:
            by_trip.setdefault(Path(w["trip"]).stem, []).append(w)
    for name, ws in by_trip.items():
        if name in trips:
            t = trips[name]
            t["start"] = min(t["start"], min(w["day"] for w in ws))
            t["end"] = max(t["end"], max(w["day"] for w in ws))
            continue
        m = NAME_RE.fullmatch(name)
        trips[name] = dict(id=name, name=m[4] if m else name, start=min(w["day"] for w in ws), end=max(w["day"] for w in ws))
    out = sorted(trips.values(), key=lambda t: t["start"])
    for t in out:
        t["days"] = (t["end"] - t["start"]).days + 1
    return out


# --------------------------------------------------------------------------- small helpers

def r1(v, n=1):
    return None if v is None else round(v, n)


def med(vals):
    vals = [v for v in vals if v is not None]
    return median(vals) if vals else None


def mean(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pairs)
    if n < 4:
        return None
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    sx = math.sqrt(sum((p[0] - mx) ** 2 for p in pairs))
    sy = math.sqrt(sum((p[1] - my) ** 2 for p in pairs))
    if sx == 0 or sy == 0:
        return None
    return sum((p[0] - mx) * (p[1] - my) for p in pairs) / (sx * sy)


def iso(d):
    return d.isoformat() if d else None


def plural(n, word, many=None):
    n = int(round(n))
    return f"{n:,} {word if n == 1 else (many or word + 's')}"


def fmt_min(m):
    if m is None:
        return "?"
    m = int(round(m))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def fmt_pace(sec):
    sec = int(round(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def heartbeats(w):
    mins = w["moving"] or w["dur"]
    return w["avg_hr"] * mins if w["avg_hr"] and mins else None


# --------------------------------------------------------------------------- the analysis

def km_apart(a, b):
    dy = (a["lat"] - b["lat"]) * 111.2
    dx = (a["lon"] - b["lon"]) * 111.2 * math.cos(math.radians(a["lat"]))
    return math.hypot(dx, dy)


def near_latest(ws: list[dict], km=1.5):
    """Only the hikes that start where the most recent one did, so a hill near an old home
    is not compared with the hill near the new one."""
    located = [w for w in ws if w["lat"] is not None and w["lon"] is not None]
    if len(located) < 5:
        return like_latest(ws)
    last = max(located, key=lambda w: w["t"])
    near = [w for w in located if km_apart(w, last) <= km]
    if len(near) < 5:
        return like_latest(ws)
    # same start, but maybe a different route (a longer loop from the same door): match distance and climb too,
    # but only when the recent hikes really differ from the rest; otherwise trust the start place
    recent = sorted(near, key=lambda w: w["t"])[-10:]
    md_all, md_new = med([w["mi"] for w in near]), med([w["mi"] for w in recent])
    mg_all, mg_new = med([w["gain"] for w in near]), med([w["gain"] for w in recent])
    differs = (md_all and md_new and abs(md_new - md_all) > 0.25 * md_all) or (mg_all and mg_new and abs(mg_new - mg_all) > 0.3 * mg_all)
    like = like_latest(near)[0] if differs else near
    if len(like) == len(ws):
        return ws, None
    return like, min(w["day"].year for w in like)


def like_latest(ws: list[dict]):
    """Without start places: only the hikes whose distance and climb match the last ten hikes."""
    recent = sorted(ws, key=lambda w: w["t"])[-10:]
    md = med([w["mi"] for w in recent])
    mg = med([w["gain"] for w in recent])
    if not md or not mg:
        return ws, None
    like = [w for w in ws if w["mi"] and w["gain"] and abs(w["mi"] - md) <= 0.2 * md and abs(w["gain"] - mg) <= 0.25 * mg]
    if len(like) < 5 or len(like) == len(ws):
        return ws, None
    return like, min(w["day"].year for w in like)


def typical_hill(hikes: list[dict]):
    """The usual training loop: the 'same hill' rows if the table marks them, else the hikes whose
    distance and climb are close to the most common ones. Then only those starting near the latest one."""
    same, how = typical_hill_any(hikes)
    near, since = near_latest(same)
    if since:
        return near, f"{how}, starting near your current home (since {since})"
    return same, how


def typical_hill_any(hikes: list[dict]):
    marked = [w for w in hikes if w["same_hill"]]
    if len(marked) >= 5:
        return marked, "the hikes marked as your usual hill"
    loops: dict[str, list] = {}
    for w in hikes:
        if w["loop"]:
            loops.setdefault(w["loop"], []).append(w)
    if loops:
        name, ws = max(loops.items(), key=lambda kv: len(kv[1]))
        if len(ws) >= 5:
            return ws, f"your usual loop ({name})"
    with_d = [w for w in hikes if w["mi"] and w["gain"]]
    if len(with_d) < 5:
        return hikes, "all training hikes"
    md, mg = med([w["mi"] for w in with_d]), med([w["gain"] for w in with_d])
    same = [w for w in with_d if abs(w["mi"] - md) <= 0.2 * md and abs(w["gain"] - mg) <= 0.25 * mg]
    if len(same) >= 5:
        return same, f"hikes close to your usual loop (about {md:.1f} mi and {mg:,.0f} ft of climb)"
    return hikes, "all training hikes"


def by_year(rows, f):
    ys: dict[int, list] = {}
    for w in rows:
        v = f(w)
        if v is not None:
            ys.setdefault(w["day"].year, []).append(v)
    return ys


def compare_years(rows, f, min_n=6):
    """Median of f in the latest year with enough sessions, and in the earliest such year."""
    ys = {y: v for y, v in by_year(rows, f).items() if len(v) >= min_n}
    if len(ys) < 2:
        return None
    a, b = min(ys), max(ys)
    return dict(first=a, last=b, first_v=median(ys[a]), last_v=median(ys[b]), first_n=len(ys[a]), last_n=len(ys[b]))


def training_before(workouts, start: date, weeks=WEEKS_BEFORE):
    lo = start - timedelta(weeks=weeks)
    ws = [w for w in workouts if lo <= w["day"] < start and w["group"] != "trip"]
    hours = sum((w["dur"] or 0) for w in ws) / 60
    hill = [w for w in ws if w["group"] == "hill"]
    polo = [w for w in ws if w["group"] == "polo"]
    row = [w for w in ws if w["group"] == "rowing"]
    other = [w for w in ws if w["group"] in ("hikes", "paddling", "other")]
    return dict(sessions=len(ws), hours=r1(hours), hill=len(hill), polo=len(polo), rowing=len(row), other=len(other),
                hill_gain_ft=round(sum(w["gain"] or 0 for w in hill)), load=round(sum(w["load"] or 0 for w in ws)) or None)


def trip_effort(trip, workouts):
    """How the trip went, from the watch: distance, climb, moving time, heart rate.
    'Effort pace' counts each 1,000 ft of climb as 1.5 extra miles (Naismith's rule)."""
    ws = [w for w in workouts if (w["trip"] and Path(w["trip"]).stem == trip["id"])
          or (not w["trip"] and w["group"] == "trip" and trip["start"] <= w["day"] <= trip["end"])]
    if not ws:
        return None
    # only walking, and only recordings with a believable speed (a GPS glitch once logged 212 miles in an afternoon)
    ws = [w for w in ws if w["group"] in ("trip", "hikes", "hill") and w["moving"] and w["mi"] is not None
          and w["mi"] / (w["moving"] / 60) <= MAX_WALK_MPH]
    if not ws:
        return None
    mi = sum(w["mi"] or 0 for w in ws)
    # a barometer glitch can add thousands of feet: count at most 1,000 ft per mile and 7,000 ft a day
    gain = sum(min(w["gain"] or 0, 1000 * (w["mi"] or 0), 7000) for w in ws)
    mov = sum(w["moving"] or 0 for w in ws) / 60
    hr = [(w["avg_hr"], w["moving"] or 0) for w in ws if w["avg_hr"] and w["moving"]]
    avg_hr = sum(a * b for a, b in hr) / sum(b for _, b in hr) if hr and sum(b for _, b in hr) else None
    effort = (mi + gain / 1000 * 1.5) / mov if mov > 1 and mi > 1 else None
    if effort is not None and effort > 1.6 * (mi / mov) + 0.5:
        # the climb is out of all proportion to the distance (a drifting barometer): leave it out
        gain, effort = None, None
    return dict(activities=len(ws), mi=r1(mi), gain_ft=round(gain) if gain is not None else None, moving_h=r1(mov), avg_hr=r1(avg_hr, 0),
                effort_mph=r1(effort, 2), mph=r1(mi / mov, 2) if mov > 0.5 else None)


def rolling(series: list[tuple[date, float]], days=30, step=7, min_n=None):
    """Average over the last `days` days, sampled every `step` days. Gaps longer than the window stay gaps."""
    if not series:
        return []
    series = sorted(series)
    out = []
    d = series[0][0] + timedelta(days=days // 2)
    end = series[-1][0]
    j = 0
    win = []
    i = 0
    while d <= end + timedelta(days=step):
        lo = d - timedelta(days=days)
        while i < len(series) and series[i][0] <= d:
            win.append(series[i])
            i += 1
        win = [p for p in win if p[0] > lo]
        if len(win) >= (min_n or max(3, days // 6)):
            out.append([iso(d), round(sum(p[1] for p in win) / len(win), 2)])
        else:
            out.append([iso(d), None])
        d += timedelta(days=step)
        j += 1
    while out and out[-1][1] is None:
        out.pop()
    return out


def build(lib: Path | None = None, today: date | None = None) -> dict:
    lib = Path(lib) if lib else library_dir()
    today = today or date.today()
    workouts = load_workouts(lib)
    health = load_health(lib)
    trips = load_trips(lib, workouts)
    res = dict(version=VERSION, library=str(lib), today=iso(today), groups=GROUPS, group_names=GROUP_NAMES,
               have=dict(workouts=len(workouts), health_days=len(health), trips=len(trips)),
               workouts_file=str(lib / "Workouts" / "All workouts.csv"), health_folder=str(lib / "Health"))
    if not workouts and not health:
        res["empty"] = True
        res["findings"] = []
        return res
    first_w = workouts[0]["day"] if workouts else None
    res["first_day"] = iso(min([d for d in [first_w, min(health) if health else None] if d]))
    res["last_day"] = iso(max([workouts[-1]["day"] if workouts else date.min, max(health) if health else date.min]))

    # --- calendar: minutes per week per group
    weeks: dict[date, dict] = {}
    for w in workouts:
        wk = weeks.setdefault(week_start(w["day"]), {})
        g = wk.setdefault(w["group"], [0, 0])
        g[0] += w["dur"] or 0
        g[1] += 1
    res["calendar"] = [dict(week=iso(k), groups={g: [round(v[0]), v[1]] for g, v in sorted(gs.items())})
                       for k, gs in sorted(weeks.items())]
    years: dict[int, dict] = {}
    for w in workouts:
        y = years.setdefault(w["day"].year, {g: [0.0, 0] for g in GROUPS})
        y[w["group"]][0] += (w["dur"] or 0) / 60
        y[w["group"]][1] += 1
    res["years"] = [dict(year=y, groups={g: [r1(v[0]), v[1]] for g, v in gs.items() if v[1]}) for y, gs in sorted(years.items())]

    # --- kayak polo
    polo = [w for w in workouts if w["group"] == "polo"]
    res["polo"] = [dict(d=iso(w["day"]), t=w["t"].strftime("%H:%M"), min=r1(w["dur"], 0), hr=r1(w["avg_hr"], 0),
                        max=r1(w["max_hr"], 0), load=r1(w["load"], 0), te=r1(w["te_aer"]), ana=r1(w["te_ana"]),
                        hard=r1(sum(z or 0 for z in w["zones"][3:]), 0) if w["zones"] else None,
                        hard_pct=r1(100 * sum(z or 0 for z in w["zones"][3:]) / sum(z or 0 for z in w["zones"]), 0)
                        if w["zones"] and sum(z or 0 for z in w["zones"]) > 0 else None,
                        zones=[r1(z, 0) for z in w["zones"]] if w["zones"] else None,
                        where=w["location"] or w["name"]) for w in polo]

    # --- training hikes on the hill
    hikes = [w for w in workouts if w["group"] == "hill"]
    same, how = typical_hill(hikes)
    same_ids = {id(w) for w in same}
    res["hill_rule"] = how
    res["hill"] = [dict(d=iso(w["day"]), min=r1(w["moving"] or w["dur"], 0), hr=r1(w["avg_hr"], 0), mi=r1(w["mi"], 2),
                        gain=r1(w["gain"], 0), beats=r1(heartbeats(w), -2), same=id(w) in same_ids,
                        ftmin=r1(w["gain"] / w["moving"], 1) if w["gain"] and w["moving"] else None) for w in hikes]

    # --- rowing machine
    rowing = [w for w in workouts if w["group"] == "rowing"]
    rr = []
    for w in rowing:
        m = (w["mi"] or 0) * M_PER_MI
        mins = w["moving"] or w["dur"]
        pace = mins * 60 / (m / 500) if m > 200 and mins else None
        if pace is not None and not 60 <= pace <= 400:
            pace = None
        spm = w["stroke_rate"] or (w["strokes"] / mins if w["strokes"] and mins else None)
        if spm is not None and not 8 <= spm <= 60:
            spm = None
        rr.append(dict(d=iso(w["day"]), min=r1(mins, 0), m=round(m) if m else None, pace=r1(pace, 1), hr=r1(w["avg_hr"], 0),
                       per_beat=r1(m / heartbeats(w), 2) if m and heartbeats(w) else None, spm=r1(spm, 1),
                       strokes=r1(w["strokes"], 0)))
    res["rowing"] = rr

    # --- health: 30-day averages, one series per measure
    hs = {}
    for f in ("rhr", "hrv", "sleep_h", "vo2", "steps", "stress", "weight"):
        pts = [(d, v[f]) for d, v in health.items() if f in v]
        if len(pts) >= 10:
            sparse = f in ("vo2", "weight")   # measured now and then, not every day
            hs[f] = rolling(pts, days=90 if sparse else 30, min_n=1 if sparse else None)
    res["health"] = hs

    # --- trips: training before, and how the trip went
    tlist = []
    for t in trips:
        before = training_before(workouts, t["start"]) if first_w and t["start"] - timedelta(weeks=WEEKS_BEFORE) >= first_w else None
        eff = trip_effort(t, workouts)
        # a backpacking trip: two or more nights out, walking at least 15 miles on the watch
        bp = bool(eff and t["days"] >= 3 and (eff["mi"] or 0) >= 15)
        tlist.append(dict(id=t["id"], name=t["name"], start=iso(t["start"]), end=iso(t["end"]), days=t["days"],
                          before=before, went=eff, backpacking=bp, line=journal_line(before)))
    res["trips"] = tlist
    res["now"] = training_before(workouts, today + timedelta(days=1)) if workouts else None
    res["findings"] = findings(res, workouts, health, trips, same, today)
    return res


def journal_line(before):
    if not before or not before["sessions"]:
        return "No watch workouts in the 8 weeks before." if before else None
    bits = []
    if before["hill"]:
        bits.append(plural(before["hill"], "training hike"))
    if before["polo"]:
        bits.append(plural(before["polo"], "polo game"))
    if before["rowing"]:
        bits.append(plural(before["rowing"], "rowing session"))
    if before["other"]:
        bits.append(plural(before["other"], "other workout"))
    s = ", ".join(bits[:-1]) + (" and " if len(bits) > 1 else "") + bits[-1]
    return f"Trained {s} in the 8 weeks before ({before['hours']:g} hours)."


# --------------------------------------------------------------------------- plain-sentence findings

def findings(res, workouts, health, trips, hill_same, today) -> list[dict]:
    out = []

    def add(text, tab, kind="info"):
        out.append(dict(text=text, tab=tab, kind=kind))

    # readiness: last 8 weeks vs before past multi-day trips
    now = res.get("now")
    past = [t for t in res["trips"] if t["backpacking"] and t["before"]]
    recent = [t for t in past if t["start"] >= iso(today - timedelta(days=5 * 365))]
    if len(recent) >= 3:
        past = recent
    if now and past:
        typical = med([t["before"]["hours"] for t in past])
        typ_hill = med([t["before"]["hill"] for t in past])
        if typical:
            ratio = now["hours"] / typical if typical else 0
            word = ("more than" if ratio > 1.15 else "less than" if ratio < 0.85 else "about the same as")
            hikes = f" (and {plural(typ_hill, 'training hike')})" if typ_hill else ""
            add(f"In the last 8 weeks you trained {now['hours']:.0f} hours, including {plural(now['hill'], 'training hike')}. "
                f"That is {word} the {typical:.0f} hours{hikes} you usually did in the 8 weeks before a backpacking trip"
                f"{' in the last five years' if past is recent else ''}.",
                "trips", "good" if ratio >= 0.85 else "warn")

    # hill: time and heartbeats, first year vs latest year on the same loop
    c = compare_years(hill_same, lambda w: w["moving"] or w["dur"])
    if c and c["first_v"] and abs(c["last_v"] - c["first_v"]) >= 1:
        faster = c["last_v"] < c["first_v"]
        add(f"Your usual hill hike takes {fmt_min(c['last_v'])} in {c['last']}, "
            f"{'down' if faster else 'up'} from {fmt_min(c['first_v'])} in {c['first']} (typical hike each year).",
            "hill", "good" if faster else "info")
    c = compare_years(hill_same, lambda w: w["avg_hr"])
    if c and abs(c["last_v"] - c["first_v"]) >= 2:
        add(f"Your heart rate on the hill averages {c['last_v']:.0f} bpm in {c['last']}, "
            f"{abs(c['last_v'] - c['first_v']):.0f} bpm {'lower' if c['last_v'] < c['first_v'] else 'higher'} than in {c['first']}.",
            "hill", "good" if c["last_v"] < c["first_v"] else "info")

    # polo
    polo = [w for w in workouts if w["group"] == "polo"]
    c = compare_years(polo, lambda w: w["avg_hr"])
    if c and abs(c["last_v"] - c["first_v"]) >= 2:
        add(f"Your kayak polo heart rate averages {c['last_v']:.0f} bpm in {c['last']}, "
            f"{abs(c['last_v'] - c['first_v']):.0f} bpm {'lower' if c['last_v'] < c['first_v'] else 'higher'} than in {c['first']}.",
            "polo")
    if polo:
        this = [w for w in polo if w["day"].year == today.year]
        last = [w for w in polo if w["day"].year == today.year - 1]
        if this or last:
            add(f"You played {plural(len(this), 'polo game')} this year" +
                (f" and {len(last)} last year." if last else "."), "polo")

    # rowing
    rows = [w for w in res["rowing"] if w["pace"]]
    ys: dict[str, list] = {}
    for w in rows:
        ys.setdefault(w["d"][:4], []).append(w["pace"])
    ys = {y: v for y, v in ys.items() if len(v) >= 4}
    if len(ys) >= 2:
        a, b = min(ys), max(ys)
        pa, pb = median(ys[a]), median(ys[b])
        if abs(pa - pb) >= 2:
            add(f"On the rowing machine your typical pace is {fmt_pace(pb)} per 500 m in {b}, "
                f"{'faster' if pb < pa else 'slower'} than {fmt_pace(pa)} in {a}.", "rowing", "good" if pb < pa else "info")

    # resting heart rate and VO2 max: latest 90 days vs the same 90 days in the earliest year with data
    def window(f, end, n=90):
        return mean([v[f] for d, v in health.items() if end - timedelta(days=n) < d <= end and f in v])

    if health:
        last_d = max(health)
        first_y = min(d.year for d, v in health.items() if "rhr" in v) if any("rhr" in v for v in health.values()) else None
        if first_y and first_y < last_d.year:
            now_r = window("rhr", last_d)
            then_end = date(first_y, 12, 31)
            then_r = window("rhr", then_end, 365)
            if now_r and then_r and abs(now_r - then_r) >= 1.5:
                add(f"Your resting heart rate is about {now_r:.0f} bpm lately, "
                    f"{'down' if now_r < then_r else 'up'} from {then_r:.0f} in {first_y}.", "health",
                    "good" if now_r < then_r else "info")
        vo2 = sorted((d, v["vo2"]) for d, v in health.items() if "vo2" in v)
        if len(vo2) >= 10:
            peak = max(vo2, key=lambda p: p[1])
            latest = vo2[-1]
            add(f"Your watch puts your VO2 max at {latest[1]:.0f} now; your highest was {peak[1]:.0f} in {peak[0].year}.", "health")

    # training before trips vs how they went
    paired = [t for t in res["trips"] if t["backpacking"] and t["before"] and t["went"]["effort_mph"]]
    if len(paired) >= 5:
        r = pearson([t["before"]["hours"] for t in paired], [t["went"]["effort_mph"] for t in paired])
        if r is not None and r >= 0.4:
            add(f"Across {len(paired)} backpacking trips with watch data, the ones after more training went faster.", "trips", "good")
        elif r is not None and r <= -0.4:
            add(f"Across {len(paired)} backpacking trips, more training before did not mean a faster trip "
                f"(the tougher trips may have had more training).", "trips")
        else:
            add(f"Across {len(paired)} backpacking trips, there is no clear link yet between training before and trip pace.", "trips")

    # busiest year
    if res.get("years"):
        tot = [(y["year"], sum(v[0] or 0 for v in y["groups"].values())) for y in res["years"]]
        full = [p for p in tot if p[0] < today.year] or tot
        best = max(full, key=lambda p: p[1])
        add(f"Your busiest year for workouts was {best[0]}, with {best[1]:,.0f} hours.", "overview")
    return out


def write_trip_lines(res: dict, folder: Path | None = None) -> Path | None:
    """One line per trip for the Trip Journal: Documents\\Training Trends\\trip lines.json."""
    folder = Path(folder) if folder else data_dir()
    lines = {t["id"]: dict(start=t["start"], end=t["end"], line=t["line"], before=t["before"], went=t["went"])
             for t in res.get("trips", []) if t.get("line")}
    if not lines:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "trip lines.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(made=res["today"], by_trip=lines), indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return p
