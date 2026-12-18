"""Trip pages that open in any browser, with no app, no internet and no account.

Each is one HTML file: the track as a drawing, the elevation, the numbers, your story and notes.
They are meant to last: plain HTML and SVG, nothing to install, nothing fetched.
"""
from __future__ import annotations

import html
import math
from datetime import datetime
from pathlib import Path

# The same day colors as the app (a set checked to stay distinct for color-blind readers)
DAY_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

CSS = """
body{font:18px/1.6 Georgia,'Times New Roman',serif;max-width:900px;margin:0 auto;padding:24px;color:#222;background:#fbfaf7}
h1{font-size:2.1em;margin:0 0 4px}h2{margin-top:1.6em;border-bottom:1px solid #ccc}
.sub{color:#555;font-size:1.05em}.stats{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}
.stat{background:#fff;border:1px solid #ddd;border-radius:10px;padding:8px 14px}.stat b{display:block;font-size:1.3em}
svg{width:100%;height:auto;background:#fff;border:1px solid #ddd;border-radius:10px}
table{border-collapse:collapse;width:100%;font-size:.95em}td,th{padding:6px 8px;border-bottom:1px solid #e3e3e3;text-align:left}
.dot{display:inline-block;width:12px;height:12px;border-radius:6px;margin-right:6px}
.story{white-space:pre-wrap}.note{background:#fff;border-left:4px solid #ccc;padding:6px 12px;margin:8px 0}
footer{margin-top:3em;color:#777;font-size:.85em}a{color:#30638e}
@media print{body{background:#fff}}
"""


def esc(s):
    return html.escape(str(s or ""))


def _proj(days):
    pts = [(p[0], p[1]) for d in days for p in d["line"]]
    if not pts:
        return None
    lons = [p[0] for p in pts]
    lats = [p[1] for p in pts]
    k = math.cos(math.radians(sum(lats) / len(lats)))
    x0, x1, y0, y1 = min(lons) * k, max(lons) * k, min(lats), max(lats)
    w, h, pad = 860, 560, 24
    s = min((w - 2 * pad) / max(x1 - x0, 1e-6), (h - 2 * pad) / max(y1 - y0, 1e-6))
    ox = (w - (x1 - x0) * s) / 2
    oy = (h - (y1 - y0) * s) / 2
    return lambda lon, lat: (round(ox + (lon * k - x0) * s, 1), round(h - (oy + (lat - y0) * s), 1)), w, h


def map_svg(days):
    pr = _proj(days)
    if not pr:
        return ""
    f, w, h = pr
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Map of the route">']
    for i, d in enumerate(days):
        c = DAY_COLORS[i % len(DAY_COLORS)]
        xy = " ".join("%s,%s" % f(p[0], p[1]) for p in d["line"])
        parts.append(f'<polyline points="{xy}" fill="none" stroke="{c}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')
        if d["line"]:
            x, y = f(d["line"][-1][0], d["line"][-1][1])
            parts.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#fff" stroke="{c}" stroke-width="3"/>'
                         f'<text x="{x + 10}" y="{y + 5}" font-size="16" font-family="sans-serif">{i + 1}</text>')
    parts.append("</svg>")
    return "".join(parts)


def profile_svg(days):
    pts = []
    dist = 0.0
    for i, d in enumerate(days):
        prev = None
        for p in d["line"]:
            if prev:
                dist += math.hypot((p[0] - prev[0]) * 88, (p[1] - prev[1]) * 111) / 1.609
            if p[2] is not None:
                pts.append((dist, p[2], i))
            prev = p
    if len(pts) < 2:
        return ""
    w, h, pad = 860, 220, 40
    e0, e1 = min(p[1] for p in pts), max(p[1] for p in pts)
    e1 = max(e1, e0 + 100)
    sx = (w - 2 * pad) / max(dist, 0.1)
    sy = (h - 2 * pad) / (e1 - e0)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Elevation along the route">']
    for i in range(len(days)):
        seg = [p for p in pts if p[2] == i]
        if seg:
            xy = " ".join(f"{pad + p[0] * sx:.1f},{h - pad - (p[1] - e0) * sy:.1f}" for p in seg)
            out.append(f'<polyline points="{xy}" fill="none" stroke="{DAY_COLORS[i % len(DAY_COLORS)]}" stroke-width="3"/>')
    out.append(f'<text x="4" y="{pad}" font-size="14" font-family="sans-serif">{round(e1):,} ft</text>')
    out.append(f'<text x="4" y="{h - pad}" font-size="14" font-family="sans-serif">{round(e0):,} ft</text>')
    out.append(f'<text x="{w - pad}" y="{h - 10}" font-size="14" font-family="sans-serif" text-anchor="end">{dist:.1f} miles</text>')
    out.append("</svg>")
    return "".join(out)


def nice_date(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%A, %B %d, %Y").replace(" 0", " ")
    except (TypeError, ValueError):
        return iso or ""


def trip_page(trip, an, j, recordings=()):
    """trip: planner library entry. an: analysis. j: journal entry (story, notes...)."""
    title = j.get("title") or trip.get("name") or "Trip"
    days = an["days"]
    tot = an["total"]
    first = days[0]["date"] if days else trip.get("start")
    last = days[-1]["date"] if days else trip.get("end")
    when = nice_date(first)
    if last and last != first:
        when += " to " + nice_date(last)
    stats = [("Miles", tot["mi"]), ("Days", tot["days"]), ("Climbing", f"{tot['gain_ft']:,} ft"),
             ("Highest point", f"{tot['high_ft']:,} ft" if tot.get("high_ft") else "–"), ("Hours walking", tot["moving_h"])]
    out = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
           f"<title>{esc(title)}</title><style>{CSS}</style></head><body>",
           f"<h1>{esc(title)}</h1><div class='sub'>{esc(when)} · {esc(trip.get('region'))}</div>",
           "<div class='stats'>" + "".join(f"<div class='stat'>{esc(k)}<b>{esc(v)}</b></div>" for k, v in stats) + "</div>",
           map_svg(days),
           "<p>" + " ".join(f"<span class='dot' style='background:{DAY_COLORS[i % len(DAY_COLORS)]}'></span>Day {i + 1} &nbsp;"
                            for i in range(len(days))) + "</p>",
           profile_svg(days)]
    if j.get("story"):
        out.append(f"<h2>The story</h2><div class='story'>{esc(j['story'])}</div>")
    if an.get("insights"):
        out.append("<h2>What the tracks show</h2><ul>" + "".join(f"<li>{esc(s)}</li>" for s in an["insights"]) + "</ul>")
    out.append("<h2>Day by day</h2>")
    notes = j.get("day_notes") or {}
    items = [("day", d["date"], d) for d in days] + [("missing", m["date"], m) for m in an.get("missing", [])]
    for kind, date, d in sorted(items, key=lambda x: x[1]):
        if kind == "missing":
            out.append(f"<h3>{esc(nice_date(date))}</h3><p>No track this day. The next camp was {d['moved_mi']} miles away.</p>")
        else:
            c = DAY_COLORS[(d["n"] - 1) % len(DAY_COLORS)]
            line = f"{d['mi']} miles"
            if d.get("gain_ft") is not None:
                line += f", up {d['gain_ft']:,} ft and down {d['loss_ft']:,} ft"
            line += f". Walking from {d['start']} to {d['end']}, {d['moving_h']} hours on the move."
            out.append(f"<h3><span class='dot' style='background:{c}'></span>Day {d['n']}: {esc(nice_date(date))}</h3><p>{esc(line)}</p>")
            br = [b for b in d["breaks"] if b["min"] >= 20]
            if br:
                out.append("<p>Breaks: " + ", ".join(f"{esc(b['clock'])} ({b['min']} min)" for b in br) + "</p>")
        if notes.get(date):
            out.append(f"<div class='note story'>{esc(notes[date])}</div>")
    if recordings:
        out.append("<h2>Stories told out loud</h2>")
        for r in recordings:
            src = "recordings/" + r["file"].rsplit("/", 1)[-1]
            out.append(f"<p>{esc(r.get('label') or 'Story')}<br><audio controls src='{esc(src)}'></audio></p>")
    if j.get("notes"):
        out.append(f"<h2>Notes</h2><div class='story'>{esc(j['notes'])}</div>")
    out.append(f"<footer>Made with Trip Journal on {datetime.now():%B %d, %Y}. This page needs nothing else to open.</footer></body></html>")
    return "\n".join(out)


def start_here(entries):
    """entries: list of dict(title, when, mi, days, href, story) newest first."""
    rows = "".join(
        f"<tr><td><a href='{esc(e['href'])}'>{esc(e['title'])}</a>{' ✎' if e.get('story') else ''}</td>"
        f"<td>{esc(e['when'])}</td><td>{esc(e['mi'])} mi</td><td>{esc(e['days'])}</td></tr>" for e in entries)
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Our trips</title><style>{CSS}</style></head><body><h1>Our trips</h1>"
            f"<p class='sub'>Every trip that has a page. Click a name to open it. ✎ means there is a story.</p>"
            f"<table><tr><th>Trip</th><th>When</th><th>Distance</th><th>Days</th></tr>{rows}</table>"
            f"<footer>Made with Trip Journal. These pages open in any web browser and need nothing else.</footer></body></html>")
