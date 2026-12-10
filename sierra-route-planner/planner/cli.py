"""Command-line options shared by plan_trip.py and revise.py."""
import json
import re

from .settings import TripSettings

SIMPLE = [  # flag, setting, type, help
    ("--miles-per-day", "miles_per_day", float, "flat on-trail miles per day at your average pack (default 10)"),
    ("--days", "days", int, "force the number of trip days (otherwise chosen from miles per day)"),
    ("--max-class", "max_class", int, "hardest terrain class to allow, 1-4 (default 2)"),
    ("--body-weight", "body_weight_lb", float, "body weight in lb (default 170)"),
    ("--base-weight", "base_weight_lb", float, "pack base weight in lb (default 14)"),
    ("--food-per-day", "food_lb_per_day", float, "food lb per day (default 1.75)"),
    ("--climb-cost", "climb_miles_per_1000ft", float, "flat miles per 1000 ft of gain (default 1.5)"),
    ("--off-trail-factor", "off_trail_speed_factor", float, "off-trail speed vs trail on easy ground (default 0.65)"),
    ("--start-date", "start_date", str, "first day of the trip, YYYY-MM-DD (adds dates, sunrise and sunset)"),
    ("--day-shape", "day_shape", str, "auto, even, easy-first, big-first, easy-last, big-last or custom"),
    ("--longest-day", "longest_day", int, "make this day the longest (-1 = the last day)"),
    ("--shortest-day", "shortest_day", int, "make this day the shortest (-1 = the last day)"),
    ("--shape-strength", "shape_strength", float, "how much longer or shorter those days are (0.25 = 25%%)"),
    ("--max-day-hours", "max_day_hours", float, "never plan a day with more moving hours than this"),
    ("--camp-water", "camp_water", str, "camps by: any, lake, big-lake or stream"),
    ("--camp-trees", "camp_trees", str, "camps: any, wooded or open"),
    ("--camp-min-elev", "camp_min_elev_ft", float, "lowest camp elevation in feet"),
    ("--camp-max-elev", "camp_max_elev_ft", float, "highest camp elevation in feet (default 11000)"),
    ("--group-size", "group_size", int, "people in the group (for permits and limits)"),
    ("--entry-trailhead", "entry_trailhead", str, "entry trailhead name, for the permit and shuttle"),
    ("--exit-trailhead", "exit_trailhead", str, "exit trailhead name, for a point-to-point shuttle"),
]


def add_flags(ap):
    for flag, _, typ, hlp in SIMPLE:
        ap.add_argument(flag, type=typ, help=hlp)
    ap.add_argument("--day-weights", help="one factor per day, e.g. 0.8,1,1,1.3 (sets day shape custom)")
    ap.add_argument("--camp", action="append", default=[], metavar="NIGHT=PLACE",
                    help="choose a night's camp, e.g. 2=\"Buck Lakes\" (repeat; NIGHT=auto clears it)")
    ap.add_argument("--day-hours", action="append", default=[], metavar="DAY=HOURS",
                    help="fix a day's moving hours, e.g. 3=4.5 (repeat; DAY=auto clears it)")
    ap.add_argument("--prefer-lake", action="append", default=[], help="a lake to aim camps at (repeat)")
    ap.add_argument("--avoid-lake", action="append", default=[], help="a lake to keep camps away from (repeat)")
    ap.add_argument("--pack-in", metavar="STATION", help="horse or mule pack station for a one-way drop")
    ap.add_argument("--drop", metavar="PLACE", help="where the stock drops you (walking starts here)")
    ap.add_argument("--hike-same-day", action="store_true", help="start walking on the pack-in day")
    ap.add_argument("--no-pack-in", action="store_true", help="remove the pack-in")
    ap.add_argument("--avoid-repeat", action="store_true", help="steer away from your own past tracks")
    ap.add_argument("--allow-repeat", action="store_true", help="stop steering away from past tracks")
    ap.add_argument("--track-role", action="append", default=[], metavar="TRACK=ROLE",
                    help="evidence, prefer, avoid or ignore for an imported track (repeat)")
    ap.add_argument("--avoid-trails", action="store_true", help="prefer cross-country over trail")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="change any setting by name, e.g. --set fatigue_per_day=0.05")
    ap.add_argument("--weather", action="store_true", help="get the National Weather Service forecast now (internet)")
    ap.add_argument("--online", action="store_true", help="also look up drive times (internet)")


def _val(txt):
    t = txt.strip()
    if t.lower() in ("none", "null", "auto", ""):
        return None
    if t.lower() in ("true", "yes", "on"):
        return True
    if t.lower() in ("false", "no", "off"):
        return False
    try:
        return json.loads(t)
    except ValueError:
        return t


def _pairs(items, what):
    out = {}
    for it in items:
        if "=" not in it:
            raise SystemExit(f"Use {what}, e.g. 2=\"Buck Lakes\" (got '{it}').")
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip().strip('"')
    return out


def apply_flags(a, s: TripSettings):
    """Apply command-line options to settings in place. Returns the names changed."""
    before = json.loads(s.to_json())
    for flag, attr, _, _ in SIMPLE:
        v = getattr(a, flag[2:].replace("-", "_"))
        if v is not None:
            setattr(s, attr, None if isinstance(v, str) and v.lower() in ("auto", "none") and attr != "day_shape" else v)
    if a.day_weights:
        s.day_weights = None if a.day_weights.lower() in ("none", "auto") else [float(x) for x in re.split(r"[,\s]+", a.day_weights) if x]
        if s.day_weights:
            s.day_shape = "custom"
    if s.longest_day is not None or s.shortest_day is not None:
        if s.day_shape in ("auto", "even"):
            pass  # auto/even plus a named long or short day both work
    camps = dict(s.camps)
    for k, v in _pairs(a.camp, "NIGHT=PLACE").items():
        if v.lower() in ("auto", "none", ""):
            camps.pop(k, None)
        else:
            camps[k] = v
    s.camps = camps
    hours = dict(s.day_hours)
    for k, v in _pairs(a.day_hours, "DAY=HOURS").items():
        if v.lower() in ("auto", "none", ""):
            hours.pop(k, None)
        else:
            hours[k] = float(v)
    s.day_hours = hours
    if a.prefer_lake:
        s.camp_prefer_lakes = list(dict.fromkeys(s.camp_prefer_lakes + a.prefer_lake))
    if a.avoid_lake:
        s.camp_avoid_lakes = list(dict.fromkeys(s.camp_avoid_lakes + a.avoid_lake))
    if a.no_pack_in:
        s.pack_in = None
    elif a.pack_in or a.drop:
        p = dict(s.pack_in or {})
        if a.pack_in:
            p["station"] = a.pack_in
        if a.drop:
            p["drop"] = a.drop
        if not p.get("station") or not p.get("drop"):
            raise SystemExit("A pack-in needs both --pack-in STATION and --drop PLACE.")
        p["hike_same_day"] = bool(a.hike_same_day)
        s.pack_in = p
    if a.avoid_repeat:
        s.avoid_repeat = True
    if a.allow_repeat:
        s.avoid_repeat = False
    if a.track_role:
        roles = dict(s.track_roles)
        for k, v in _pairs(a.track_role, "TRACK=ROLE").items():
            if v not in ("evidence", "prefer", "avoid", "ignore"):
                raise SystemExit(f"Track role must be evidence, prefer, avoid or ignore (got '{v}').")
            roles[k] = v
        s.track_roles = roles
    if a.avoid_trails:
        s.trail_preference = 1.6
    sets = {}
    for k, v in _pairs(a.set, "NAME=VALUE").items():
        sets[k] = _val(v)
    try:
        s.update(sets)
    except KeyError as e:
        raise SystemExit(e.args[0])
    after = json.loads(s.to_json())
    return [k for k in after if after[k] != before.get(k)]
