# Training Trends

Ten years of your watch workouts on one page: kayak polo, training hikes up the hill, the rowing
machine, resting heart rate, sleep and VO2 max, and how your training in the 8 weeks before each
backpacking trip lined up with how the trip went. A few plain sentences at the top say what stands
out.

Pages:

- **Ten years**: every week as a colored square (what you did most that week), and hours each year.
- **Kayak polo**: heart rate in each game, minutes at hard effort, games each month.
- **Training hikes**: time up your usual hill, heart rate on it, and heartbeats it costs you.
- **Rowing**: pace per 500 m, heart rate, metres per heartbeat.
- **Health**: resting heart rate, HRV, VO2 max, sleep, steps, stress, with your trips shaded.
- **Before each trip**: your last 8 weeks next to the 8 weeks before each past trip, and training
  against trip pace.

Point at any dot, bar or square to see its numbers. "See the numbers" under a chart opens a table.

## Start it

Windows: run `python install_shortcuts.py` once. It puts a **Training Trends** icon on the desktop
and in the Start menu. The icon opens the page in your browser. **Quit** at the top right stops it.

Anywhere else: `python trends_app.py`, then open http://localhost:8776.

It needs plain Python 3.10 or newer and nothing else, and uses no internet.

## Where the numbers come from

It reads your GPS Library (default `Documents\GPS Library`) and never changes it:

- `Workouts\All workouts.csv`: one row per watch activity
- `Health\Daily health*.csv` and `Health\Body measurements.csv`: one row per day
- `Trips\YYYY\YYYY-MM-DD_Place.gpx`: only the trip names and dates

Column names are matched loosely, so "Avg HR", "Average heart rate" and "avg_hr" all work.
The usual hill loop is the hikes marked in the "Same hill" column, else the most common "Loop",
else the training hikes close to your usual distance and climb.

The only file it writes is `Documents\Training Trends\trip lines.json`: one line per trip, such as
"Trained 19 training hikes and 13 polo games in the 8 weeks before (42 hours)", for the Trip
Journal to show.

To use other folders, make `settings.json` next to `trends_app.py`:

```json
{"library": "D:\\GPS Library", "data": "D:\\Training Trends"}
```

## Checks

`python tests/test_trends.py` (no internet, no extra packages). `python tests/make_sample.py OUT`
makes a made-up library with ten years of data, for trying the page without your own.
