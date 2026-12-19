# Training Trends: notes for Claude

- Never write to GPS Library. The app only reads `Workouts\`, `Health\` and the trip names in `Trips\`.
  Its one output is `Documents\Training Trends\trip lines.json` (for the Trip Journal).
- Column matching is loose on purpose (`trends/data.py` WORKOUT_COLS / HEALTH_COLS). Add aliases
  there rather than renaming columns in the library.
- Keep it usable without a manual: one page per activity, a plain question as each chart title,
  findings as plain sentences. No dual-axis charts; colors per activity are fixed (app.css / app.js).
- No packages beyond the standard library, no internet, no inline scripts or styles (strict CSP).
- Run `python tests/test_trends.py` after changes.
