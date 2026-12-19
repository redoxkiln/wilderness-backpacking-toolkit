"""Checks for Training Trends. No internet and no extra packages:

    python tests/test_trends.py
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import make_sample  # noqa: E402
import trends_app  # noqa: E402
from trends import data  # noqa: E402

TODAY = date(2026, 12, 19)


class Sample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lib = make_sample.make(Path(cls.tmp.name) / "GPS Library")
        cls.res = data.build(cls.lib, TODAY)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_counts(self):
        r = self.res
        self.assertGreater(r["have"]["workouts"], 1000)
        self.assertEqual(r["have"]["trips"], len(make_sample.TRIPS))
        groups = {g for w in r["calendar"] for g in w["groups"]}
        self.assertTrue({"polo", "hill", "rowing", "trip"} <= groups)

    def test_trip_dates_ignore_export_time(self):
        t = next(t for t in self.res["trips"] if t["id"].startswith("2024-06-30"))
        self.assertEqual((t["start"], t["end"], t["days"]), ("2024-06-30", "2024-07-04", 5))

    def test_training_before_trip(self):
        t = next(t for t in self.res["trips"] if t["id"].startswith("2025-07-22"))
        b = t["before"]
        self.assertGreater(b["hill"], 10)
        self.assertGreater(b["hours"], 20)
        self.assertTrue(t["line"].startswith("Trained "))
        self.assertIn("8 weeks before", t["line"])
        self.assertGreater(t["went"]["mi"], 40)

    def test_trends_show_the_made_up_fitness_gain(self):
        hill = [h for h in self.res["hill"] if h["same"]]
        early = data.med([h["min"] for h in hill if h["d"] < "2017"])
        late = data.med([h["min"] for h in hill if h["d"] >= "2025"])
        self.assertLess(late, early)
        texts = " ".join(f["text"] for f in self.res["findings"])
        self.assertIn("usual hill hike", texts)
        self.assertIn("resting heart rate", texts)
        self.assertIn("rowing machine", texts)
        self.assertIn("last 8 weeks", texts)

    def test_rowing_pace_is_sensible(self):
        paces = [r["pace"] for r in self.res["rowing"] if r["pace"]]
        self.assertTrue(paces and all(90 < p < 160 for p in paces))

    def test_health_series(self):
        for k in ("rhr", "hrv", "vo2", "sleep_h"):
            self.assertTrue(any(v is not None for _, v in self.res["health"][k]), k)

    def test_no_bad_numbers(self):
        s = json.dumps(self.res)
        for bad in ("NaN", "Infinity"):
            self.assertNotIn(bad, s)

    def test_trip_lines_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = data.write_trip_lines(self.res, Path(d))
            got = json.loads(p.read_text(encoding="utf-8"))
            self.assertIn("2026-07-16_Emigrant Wilderness", got["by_trip"])

    def test_server(self):
        trends_app.T = trends_app.Trends(self.lib, Path(self.tmp.name) / "out")
        srv = trends_app.Server(("127.0.0.1", 0), trends_app.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            for path in ("/", "/app/app.js", "/app/app.css", "/app/icon.png", "/api/ping"):
                with urllib.request.urlopen(base + path) as r:
                    self.assertEqual(r.status, 200, path)
            with urllib.request.urlopen(base + "/api/trends") as r:
                self.assertFalse(json.loads(r.read()).get("empty"))
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/app/../trends_app.py")
        finally:
            srv.shutdown()
            srv.server_close()


class LooseColumns(unittest.TestCase):
    def test_other_names_and_units(self):
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            (lib / "Workouts").mkdir()
            with open(lib / "Workouts" / "All workouts.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["activityId", "Start time", "Category", "Duration", "Distance (km)", "Average heart rate"])
                w.writerow([1, "2024-03-05T18:30:00", "Kayak polo", "1:30:00", "", "140"])
                w.writerow([2, "03/07/2024 07:10 AM", "Indoor rowing", "30", "6", "nan"])
            r = data.build(lib, TODAY)
            self.assertEqual(r["polo"][0]["min"], 90)
            self.assertEqual(r["polo"][0]["hr"], 140)
            self.assertEqual(r["rowing"][0]["m"], 6000)
            self.assertIsNone(r["rowing"][0]["hr"])

    def test_real_export_headers(self):
        """The header lines the Garmin export sort actually wrote (2026-12-19)."""
        head = ("Activity id,Start,Category,Trip,Name,Location,Type,Duration (min),Moving time (min),Distance (mi),"
                "Elevation gain (ft),Avg HR,Max HR,Calories,Aerobic TE,Anaerobic TE,Training load,Avg speed (mph),"
                "HR zone 1 (min),HR zone 2 (min),HR zone 3 (min),HR zone 4 (min),HR zone 5 (min),Start lat,Start lon,"
                "Strokes,Avg stroke rate,Loop,Same hill (y/n),FIT file,End,Elevation loss (ft),Max speed (mph),Steps,"
                "Device,Why this category,Same time as activity,Original FIT name").split(",")
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            (lib / "Workouts").mkdir()
            (lib / "Health").mkdir()
            rows = []
            for i in range(8):
                r = dict.fromkeys(head, "")
                r.update({"Activity id": str(100 + i), "Start": f"2025-0{i % 9 + 1}-05 07:00", "Category": "Training hikes",
                          "Duration (min)": "50", "Moving time (min)": "48", "Distance (mi)": "2.5", "Elevation gain (ft)": "1000",
                          "Avg HR": "125", "Loop": "Home hill"})
                rows.append(r)
            # the same polo game from two watches
            rows.append(dict(dict.fromkeys(head, ""), **{"Activity id": "200", "Start": "2025-03-02 10:00", "Category": "Kayak polo",
                             "Duration (min)": "90", "Avg HR": "140", "Same time as activity": "201"}))
            rows.append(dict(dict.fromkeys(head, ""), **{"Activity id": "201", "Start": "2025-03-02 10:01", "Category": "Kayak polo",
                             "Duration (min)": "88", "Same time as activity": "200"}))
            with open(lib / "Workouts" / "All workouts.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, head, quoting=csv.QUOTE_ALL)
                w.writeheader()
                w.writerows(rows)
            with open(lib / "Health" / "Body measurements.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Date", "Time", "Weight (lb)", "Weight (kg)", "BMI", "Body fat (%)"])
                for i in range(12):
                    w.writerow([f"2025-{i + 1:02d}-01", "07:00", "180", "81.6", "24", "20"])
            r = data.build(lib, TODAY)
            self.assertEqual(len(r["polo"]), 1)
            self.assertEqual(r["polo"][0]["hr"], 140)
            self.assertTrue(all(h["same"] for h in r["hill"]))
            self.assertIn("Home hill", r["hill_rule"])
            self.assertEqual(r["health"]["weight"][-1][1], 180)

    def test_bad_rows_from_the_real_export(self):
        head = ["Activity id", "Start", "Category", "Trip", "Duration (min)", "Moving time (min)", "Distance (mi)",
                "Avg HR", "Strokes", "Loop", "Start lat", "Start lon"]
        rows = [["1", "2021-04-13 08:00", "Yoga & other", "", "136542", "", "", "", "", "", "", ""],   # watch left on for 95 days
                ["2", "2021-04-20 08:00", "Yoga & other", "", "60", "", "", "", "", "", "", ""]]
        for i in range(4):   # a real trip, plus a GPS glitch day
            rows.append([str(10 + i), f"2026-07-{16 + i} 08:00", "Backpacking trip", "2026-07-16_Emigrant Wilderness", "480", "400",
                         "212.1" if i == 2 else "9", "110", "", "", "", ""])
        for i in range(12):   # rowing with strokes but no distance
            rows.append([str(100 + i), f"2025-{i + 1:02d}-03 18:00", "Indoor rowing", "", "30", "", "", "150", "900", "", "", ""])
        for i in range(12):   # hill hikes near the old home, then the new one
            old = i < 6
            rows.append([str(200 + i), f"{2019 + i // 2}-05-{i + 1:02d} 07:00", "Training hikes", "", "40" if old else "28", "", "2",
                         "115" if old else "130", "", "Home hill", "37.30" if old else "37.12", "-121.90" if old else "-122.12"])
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            (lib / "Workouts").mkdir()
            with open(lib / "Workouts" / "All workouts.csv", "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([head] + rows)
            r = data.build(lib, TODAY)
            y2021 = next(y for y in r["years"] if y["year"] == 2021)
            self.assertLess(y2021["groups"]["other"][0], 2)
            trip = r["trips"][0]
            self.assertEqual(trip["went"]["mi"], 27)
            self.assertTrue(trip["backpacking"])
            self.assertTrue(all(x["pace"] is None and x["spm"] == 30 for x in r["rowing"]))
            same = [h for h in r["hill"] if h["same"]]
            self.assertEqual(len(same), 6)
            self.assertIn("since 2022", r["hill_rule"])

    def test_hill_without_start_places(self):
        self.hill_routes(with_place=False)

    def test_hill_same_door_different_route(self):
        self.hill_routes(with_place=True)

    def hill_routes(self, with_place):
        head = ["Activity id", "Start", "Category", "Duration (min)", "Distance (mi)", "Elevation gain (ft)", "Avg HR", "Loop",
                "Start lat", "Start lon"]
        rows = [[str(i), f"{2019 + i // 4}-05-{i + 1:02d} 07:00", "Training hikes", "40" if i < 8 else "28",
                 "3.0" if i < 8 else "1.6", "700" if i < 8 else "1000", "115", "Home hill",
                 "37.12" if with_place else "", "-122.12" if with_place else ""] for i in range(16)]
        with tempfile.TemporaryDirectory() as d:
            lib = Path(d)
            (lib / "Workouts").mkdir()
            with open(lib / "Workouts" / "All workouts.csv", "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([head] + rows)
            r = data.build(lib, TODAY)
            self.assertEqual(sum(h["same"] for h in r["hill"]), 8)
            self.assertIn("since 2021", r["hill_rule"])

    def test_empty_library(self):
        with tempfile.TemporaryDirectory() as d:
            r = data.build(Path(d), TODAY)
            self.assertTrue(r["empty"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
