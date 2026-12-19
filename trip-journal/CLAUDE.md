# Trip Journal: notes for Claude

- Read the route planner's `CLAUDE.md` (../sierra-route-planner) too; its rules apply here.
- Never write to GPX files. The only planner files the journal changes are trip fixes made by hand
  (`journal/fixes.py`): they go in `library/trip_fixes.json`, and the planner's own
  `group_trips` and `save` then rebuild `library.json`. Everything else the journal keeps goes in
  its data folder (default Documents\Trip Journal), never in this repo.
- Use the planner's `planner/library.py` (via `journal/places.py`) rather than a second copy of GPX
  reading or trip grouping. A grouping fix belongs in the planner.
- Keep it usable without a manual: three main screens (Trips, a trip, All my trips) plus Someday.
  New analysis shows up as a plain sentence in "What the tracks show", not as a new panel.
- No family mode or user profiles (Andrew decided against them).
- No packages beyond the standard library. MapLibre GL JS is vendored in `vendor/maplibre-gl`.
- Run `python tests/test_journal.py` and the planner's `tests/test_library.py` after changes.
