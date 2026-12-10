"""National Weather Service forecast and alerts for a trip (api.weather.gov, no key).

The forecast reaches about 7 days ahead, so it only says something useful in
the last week before a trip; before that the plan shows "no forecast yet".
Each pull is saved in the trip folder (weather.json) so the map and plan
can show the last forecast offline, with the time it was fetched.
"""
from __future__ import annotations

import json
import re
import ssl
import urllib.request
from datetime import date, datetime, timedelta, timezone

API = "https://api.weather.gov"
UA = "sierra-route-planner/0.3 (personal trip planner)"

# what counts as bad weather, per forecast period
WIND_MPH = 25
HEAT_F = 90
FREEZE_F = 25
RAIN_POP = 50
BAD_ALERT_WORDS = ("Storm", "Blizzard", "Wind", "Flood", "Red Flag", "Fire", "Heat", "Freeze", "Frost",
                   "Snow", "Thunderstorm", "Avalanche", "Winter", "Smoke", "Air Quality", "Hard Freeze")


def _ctx():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        return ssl.create_default_context()


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ctx()) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch(points, get=_get):
    """points: list of dict(name, lat, lon, elev_ft). Returns the weather record.
    Points that fall in the same NWS forecast grid cell are fetched once."""
    rec = dict(fetched_at=datetime.now(timezone.utc).isoformat(timespec="minutes"), source=API,
               points=[], alerts=[], errors=[])
    seen = {}
    for p in points:
        try:
            meta = get(f"{API}/points/{p['lat']:.4f},{p['lon']:.4f}")["properties"]
            cell = (meta.get("gridId"), meta.get("gridX"), meta.get("gridY"))
            if cell not in seen:
                fc = get(meta["forecast"])["properties"]
                seen[cell] = dict(updated=fc.get("updateTime") or fc.get("updated"),
                                  periods=[_slim(x) for x in fc.get("periods", [])],
                                  office=meta.get("cwa"), grid=f"{cell[0]}/{cell[1]},{cell[2]}")
            rec["points"].append(dict(name=p["name"], lat=p["lat"], lon=p["lon"], elev_ft=p.get("elev_ft"),
                                      **seen[cell]))
        except Exception as exc:  # noqa: BLE001
            rec["errors"].append(f"{p['name']}: {exc}")
    # active alerts for the start and the highest point (alerts are by zone)
    done = set()
    for p in points[:1] + [max(points, key=lambda q: q.get("elev_ft") or 0)]:
        try:
            data = get(f"{API}/alerts/active?point={p['lat']:.4f},{p['lon']:.4f}")
            for f in data.get("features", []):
                a = f["properties"]
                if a.get("id") in done:
                    continue
                done.add(a.get("id"))
                rec["alerts"].append(dict(event=a.get("event"), severity=a.get("severity"), headline=a.get("headline"),
                                          onset=a.get("onset") or a.get("effective"), ends=a.get("ends") or a.get("expires"),
                                          area=a.get("areaDesc"), instruction=(a.get("instruction") or "")[:600]))
        except Exception as exc:  # noqa: BLE001
            rec["errors"].append(f"alerts: {exc}")
    return rec


def _slim(x):
    pop = x.get("probabilityOfPrecipitation") or {}
    return dict(name=x.get("name"), start=x.get("startTime"), end=x.get("endTime"), day=x.get("isDaytime"),
                temp=x.get("temperature"), unit=x.get("temperatureUnit"), wind=x.get("windSpeed"),
                wind_dir=x.get("windDirection"), pop=pop.get("value"), short=x.get("shortForecast"),
                detail=x.get("detailedForecast"))


def _max_mph(text):
    nums = [int(n) for n in re.findall(r"(\d+)\s*(?:to\s*)?", text or "")]
    return max(nums) if nums else 0


def period_flags(p):
    s = (p.get("short") or "") + " " + (p.get("detail") or "")
    low = s.lower()
    flags = []
    if "thunder" in low:
        flags.append("thunderstorms")
    if "snow" in low or "blizzard" in low:
        flags.append("snow")
    if ("rain" in low or "shower" in low) and (p.get("pop") or 0) >= RAIN_POP:
        flags.append(f"rain likely ({p.get('pop')}%)")
    gust = re.search(r"gusts? as high as (\d+)", low)
    wind = max(_max_mph(p.get("wind")), int(gust.group(1)) if gust else 0)
    if wind >= WIND_MPH:
        flags.append(f"wind to {wind} mph")
    t = p.get("temp")
    if t is not None and p.get("unit", "F") == "F":
        if p.get("day") and t >= HEAT_F:
            flags.append(f"heat {t}F")
        if not p.get("day") and t <= FREEZE_F:
            flags.append(f"hard freeze {t}F")
    if "smoke" in low or "haze" in low:
        flags.append("smoke")
    return flags


def by_day(rec, start_date: date, n_days: int):
    """Per trip day: the forecast summary and bad-weather flags (None when the
    day is beyond the forecast)."""
    out = []
    for d in range(n_days):
        day = start_date + timedelta(days=d)
        rows, flags, have = [], [], False
        for pt in rec.get("points", []):
            for p in pt.get("periods", []):
                if p["start"] and p["start"][:10] == day.isoformat():
                    have = True
                    f = period_flags(p)
                    flags += [x for x in f if x not in flags]
                    rows.append(f"{pt['name']}: {p['name']} {p['temp']}{p.get('unit') or ''}, {p['short']}, wind {p['wind']}")
        alerts = []
        for a in rec.get("alerts", []):
            try:
                on = (a.get("onset") or "")[:10]
                en = (a.get("ends") or "")[:10] or on
                if on <= day.isoformat() <= en and any(w in (a.get("event") or "") for w in BAD_ALERT_WORDS):
                    alerts.append(a["event"])
            except Exception:  # noqa: BLE001
                pass
        out.append(dict(date=day.isoformat(), forecast=have, flags=flags + [f"ALERT: {x}" for x in alerts],
                        lines=rows[:6]))
    return out


def load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def age_text(rec):
    try:
        t = datetime.fromisoformat(rec["fetched_at"])
        h = (datetime.now(timezone.utc) - t).total_seconds() / 3600
        when = t.astimezone().strftime("%b %d, %I:%M %p").replace(" 0", " ")
        return f"fetched {when} ({h:.0f} h ago)" if h >= 1 else f"fetched {when} (just now)"
    except Exception:  # noqa: BLE001
        return "fetch time unknown"
