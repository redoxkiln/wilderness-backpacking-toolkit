"""Sunrise and sunset, computed offline (NOAA solar position equations).

Accurate to about a minute for the Sierra. Times are local clock time in
the Pacific time zone, with daylight saving time applied by date. Ridges
and canyon walls hide the sun earlier than the flat horizon these assume,
so treat sunset as the end of usable light on a ridge, not in a canyon.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    _PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:  # noqa: BLE001  (no tz database: fall back to US rules below)
    _PACIFIC = None


def _pacific_offset_h(d: date) -> int:
    if _PACIFIC is not None:
        return int(datetime(d.year, d.month, d.day, 12, tzinfo=_PACIFIC).utcoffset().total_seconds() // 3600)
    # US rule: second Sunday in March to first Sunday in November
    mar = date(d.year, 3, 8)
    start = mar + timedelta(days=(6 - mar.weekday()) % 7)
    nov = date(d.year, 11, 1)
    end = nov + timedelta(days=(6 - nov.weekday()) % 7)
    return -7 if start <= d < end else -8


def _utc_event_min(d: date, lat, lon, rising: bool, zenith=90.833):
    """Minutes after UTC midnight of the event, or None (polar day/night)."""
    jd = (datetime(d.year, d.month, d.day, tzinfo=timezone.utc) - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).days + 2451545.0
    t = (jd - 2451545.0) / 36525.0
    L0 = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360
    M = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    Mr = math.radians(M)
    C = (math.sin(Mr) * (1.914602 - t * (0.004817 + 0.000014 * t)) + math.sin(2 * Mr) * (0.019993 - 0.000101 * t)
         + math.sin(3 * Mr) * 0.000289)
    true_long = L0 + C
    omega = 125.04 - 1934.136 * t
    lam = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * math.cos(math.radians(omega))
    decl = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(lam))))
    y = math.tan(math.radians(eps / 2)) ** 2
    L0r = math.radians(L0)
    eqtime = 4 * math.degrees(y * math.sin(2 * L0r) - 2 * e * math.sin(Mr) + 4 * e * y * math.sin(Mr) * math.cos(2 * L0r)
                              - 0.5 * y * y * math.sin(4 * L0r) - 1.25 * e * e * math.sin(2 * Mr))
    latr, dr = math.radians(lat), math.radians(decl)
    cos_ha = math.cos(math.radians(zenith)) / (math.cos(latr) * math.cos(dr)) - math.tan(latr) * math.tan(dr)
    if not -1 <= cos_ha <= 1:
        return None
    ha = math.degrees(math.acos(cos_ha))
    if not rising:
        ha = -ha
    return 720 - 4 * (lon + ha) - eqtime


def sun_times(d: date, lat: float, lon: float):
    """Local sunrise, sunset, civil dusk (as 'H:MM AM') and daylight hours."""
    off = _pacific_offset_h(d)

    def local(minutes):
        if minutes is None:
            return None
        return datetime(d.year, d.month, d.day) + timedelta(minutes=minutes + off * 60)

    rise = local(_utc_event_min(d, lat, lon, True))
    sset = local(_utc_event_min(d, lat, lon, False))
    dusk = local(_utc_event_min(d, lat, lon, False, zenith=96.0))
    return dict(date=d.isoformat(), sunrise=fmt(rise), sunset=fmt(sset), civil_dusk=fmt(dusk),
                daylight_h=round((sset - rise).total_seconds() / 3600, 2) if rise and sset else None,
                tz="PDT" if off == -7 else "PST")


def fmt(t):
    if t is None:
        return "none"
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None
