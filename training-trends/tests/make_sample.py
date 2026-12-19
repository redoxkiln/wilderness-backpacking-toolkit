"""Make a made-up GPS Library with ten years of workouts and health, for tests and screenshots.

    python tests/make_sample.py OUT_FOLDER

The numbers are invented (seeded, so they are the same every time). They only have the same
shape as the real tables.
"""
from __future__ import annotations

import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HEADER = ["Activity id", "Start", "Category", "Trip", "Name", "Location", "Type", "Duration (min)", "Moving time (min)",
          "Distance (mi)", "Elevation gain (ft)", "Avg HR", "Max HR", "Calories", "Aerobic TE", "Anaerobic TE",
          "Training load", "Avg speed (mph)", "HR zone 1 (min)", "HR zone 2 (min)", "HR zone 3 (min)", "HR zone 4 (min)",
          "HR zone 5 (min)", "Start lat", "Start lon", "Strokes", "Avg stroke rate", "Loop", "Same hill (y/n)", "FIT file"]
TRIPS = [("2016-08-02", 5, "Sierra High Route"), ("2017-08-11", 4, "Trinity Alps"), ("2019-04-02", 4, "Grand Canyon"),
         ("2020-08-03", 5, "Emigrant Wilderness"), ("2021-07-29", 5, "Hetch Hetchy - North Yosemite"),
         ("2022-08-08", 6, "Kings Canyon"), ("2023-07-24", 5, "Desolation Wilderness"),
         ("2024-06-30", 5, "Emigrant Wilderness"), ("2025-07-22", 6, "Kings Canyon - Granite Basin"),
         ("2026-07-16", 6, "Emigrant Wilderness")]


def make(out: Path, seed=7):
    rnd = random.Random(seed)
    out = Path(out)
    (out / "Workouts").mkdir(parents=True, exist_ok=True)
    (out / "Health").mkdir(parents=True, exist_ok=True)
    rows = []
    aid = 1000
    d = date(2016, 3, 1)
    end = date(2026, 12, 13)
    fit = 0.0   # grows over the years, dips in a 2020 gap
    trip_days = {}
    for s, n, name in TRIPS:
        s0 = date.fromisoformat(s)
        for i in range(n):
            trip_days[s0 + timedelta(days=i)] = (f"{s}_{name}", i)
    while d <= end:
        y = (d - date(2016, 1, 1)).days / 365
        fit = min(1.0, y / 7) - (0.25 if date(2020, 3, 15) <= d <= date(2020, 9, 1) else 0)
        dow = d.weekday()
        acts = []
        if d in trip_days:
            trip, i = trip_days[d]
            acts.append(("Backpacking trip", trip, "hiking", 7 * 60 + rnd.randint(-60, 60), 8 + rnd.random() * 5,
                         1500 + rnd.random() * 2500, 112 - 6 * fit + rnd.gauss(0, 4)))
        else:
            # kayak polo Tue/Thu evenings, from 2017; not in spring 2020
            if dow in (1, 3) and d.year >= 2017 and not (date(2020, 3, 15) <= d <= date(2020, 9, 1)) and rnd.random() < 0.8:
                acts.append(("Kayak polo", "", "other", 90 + rnd.randint(-15, 15), 0, 0, 142 - 7 * fit + rnd.gauss(0, 5)))
            # training hikes: more in the 8 weeks before a summer trip
            pre = any(0 < (date.fromisoformat(s) - d).days <= 56 for s, _, _ in TRIPS)
            if dow in (0, 2, 5) and rnd.random() < (0.85 if pre else 0.35):
                mins = 58 - 9 * fit + rnd.gauss(0, 3)
                acts.append(("Training hike (weighted, near home)", "", "hiking", mins, 2.6 + rnd.gauss(0, 0.05),
                             1050 + rnd.gauss(0, 25), 128 - 8 * fit + rnd.gauss(0, 4)))
            # rowing machine in winter
            if d.month in (11, 12, 1, 2, 3) and dow in (4, 6) and d.year >= 2018 and rnd.random() < 0.6:
                acts.append(("Indoor rowing", "", "indoor_rowing", 30 + rnd.randint(-5, 10), 0, 0, 138 - 6 * fit + rnd.gauss(0, 4)))
            if dow == 6 and rnd.random() < 0.15:
                acts.append(("Hiking (other day hikes)", "", "hiking", 180 + rnd.randint(-40, 60), 7 + rnd.random() * 3,
                             1500 + rnd.random() * 1500, 115 + rnd.gauss(0, 5)))
            if rnd.random() < 0.03:
                acts.append(("Cycling", "", "cycling", 70, 14, 600, 125))
        for cat, trip, typ, mins, mi, gain, hr in acts:
            aid += 1
            mins = max(10, mins)
            t = datetime(d.year, d.month, d.day, 19 if cat == "Kayak polo" else 7, rnd.randint(0, 59))
            zones = ["", "", "", "", ""]
            strokes = rate = ""
            if cat == "Kayak polo":
                hard = mins * (0.25 + 0.1 * rnd.random() - 0.08 * fit)
                rest = mins - hard
                zones = [round(rest * 0.3, 1), round(rest * 0.35, 1), round(rest * 0.35, 1), round(hard * 0.7, 1), round(hard * 0.3, 1)]
            if cat == "Indoor rowing":
                pace = 128 - 10 * fit + rnd.gauss(0, 2)      # seconds per 500 m
                m = mins * 60 / pace * 500
                mi = m / 1609.344
                rate = round(24 + rnd.gauss(0, 1.5))
                strokes = round(rate * mins)
            rows.append([aid, t.strftime("%Y-%m-%d %H:%M"), cat, trip, cat.split(" (")[0], "Boulder Creek" if d.year >= 2021 else "San Jose",
                         typ, round(mins, 1), round(mins * 0.95, 1), round(mi, 2), round(gain), round(hr), round(hr + 25 + rnd.random() * 10),
                         round(mins * 9), round(2.5 + rnd.random() * 2, 1), round(rnd.random() * 2.5, 1), round(mins * 1.2 + rnd.random() * 30),
                         round(mi / (mins / 60), 2) if mi else "", *zones, 37.1, -122.1, strokes, rate,
                         "Hill loop" if cat.startswith("Training") else "", "y" if cat.startswith("Training") and rnd.random() < 0.9 else "",
                         f"Workouts/{aid}.fit"])
        d += timedelta(days=1)
    with open(out / "Workouts" / "All workouts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)

    with open(out / "Health" / "Daily health 2016-2026.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Resting HR", "HRV (ms)", "Sleep (h)", "Sleep score", "Avg stress", "Steps", "Body battery high",
                    "Body battery low", "VO2 max"])
        d = date(2016, 3, 1)
        while d <= end:
            y = (d - date(2016, 1, 1)).days / 365
            fit = min(1.0, y / 7)
            hrv = round(48 + 6 * fit + rnd.gauss(0, 5)) if d >= date(2021, 6, 1) else ""
            vo2 = round(44 + 4 * fit + rnd.gauss(0, 0.3)) if d.day == 1 else ""
            w.writerow([d.isoformat(), round(56 - 5 * fit + rnd.gauss(0, 1.5)), hrv, round(6.8 + rnd.gauss(0, 0.6), 2),
                        round(75 + rnd.gauss(0, 8)), round(30 + rnd.gauss(0, 6)), round(9000 + rnd.gauss(0, 2500)),
                        round(80 + rnd.gauss(0, 10)), round(20 + rnd.gauss(0, 8)), vo2])
            d += timedelta(days=1)
    for s, n, name in TRIPS:
        p = out / "Trips" / s[:4] / f"{s}_{name}.gpx"
        p.parent.mkdir(parents=True, exist_ok=True)
        s0 = date.fromisoformat(s)
        last = s0 + timedelta(days=n - 1)
        p.write_text(f'<?xml version="1.0"?><gpx><metadata><time>2026-12-17T10:00:00Z</time></metadata><trk><trkseg>'
                     f'<trkpt lat="37" lon="-119"><time>{s}T15:00:00Z</time></trkpt>'
                     f'<trkpt lat="37" lon="-119"><time>{last.isoformat()}T22:00:00Z</time></trkpt></trkseg></trk></gpx>',
                     encoding="utf-8")
    return out


if __name__ == "__main__":
    print(make(Path(sys.argv[1] if len(sys.argv) > 1 else "sample library")))
