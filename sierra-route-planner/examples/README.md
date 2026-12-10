# Example trips

Rebuilt by `python tests/run_demos.py`. Open each `map.html` in a browser (the area's tiles
must be at `areas/emigrant/tiles`).

- **Emigrant_XC_demo**: the 4-day cross-country demo starting July 20, 2027.
  - `history/v1`: the first draft (default day shape).
  - `history/v2`: after the change to an easy first day and the longest day last.
  - the folder itself: after one more revision round, night 2 at Buck Lakes and no day over
    4 hours. `changes.md` says what that round changed.
  - `preview/`: a preview with `--avoid-repeat` against `tracks/2025 Emigrant trip.gpx` (a
    copy of the first draft standing in for a past trip): the route's overlap with it drops
    from 100% to 8%. Not accepted.
- **Emigrant_pack_in_to_Crabtree**: Kennedy Meadows pack station drops the group at Emigrant
  Lake on day 1, then they walk out to Crabtree Camp (point to point, with the car shuttle
  section). The kept revision added Boundary Lake, which takes the route across the Yosemite
  boundary for about a mile: see the crossings, the Yosemite rules in `permit.md` and the
  bear canister warning. `history/v1` is the 3-day version before that.

The repo leaves out every `map.html`, `overview.png` and `lib/` folder to keep it small; run
`python tests/run_demos.py` after building the Emigrant area to make them again.
