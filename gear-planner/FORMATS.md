# File formats the gear planner reads and writes

The gear planner is meant to work alongside the Sierra route planner and the food planner. These are the
files it trades with them. All are plain JSON or CSV.

## Reads: route planner trip.json

The route planner writes `trip.json` in each trip folder (for example `trips/<name>/trip.json` or
`examples/emigrant_demo/trip.json`). On the Trip tab, **Import route from the route planner** reads it and uses:

- `title`, and the number of entries in `days` (which becomes the trip's days on trail and, unless you
  changed it, days of food);
- `days[].miles`, `days[].gain_ft`, `days[].camp.label` for the route summary line;
- `water[].mile` and `totals.miles` to find the longest stretch between water sources, which becomes a
  suggested water carry;
- `cruxes[].label` (kept for later use).

Nothing else in the file is needed, and the route planner does not have to change.

## Writes: weights for the route planner

Data and settings > **Send weights to the Sierra route planner** saves one small file per person, named
`route-settings-<name>.json`, using the route planner's own setting names:

```json
{ "base_weight_lb": 16.0, "food_lb_per_day": 1.75, "water_lb": 4.4, "body_weight_lb": 170 }
```

`base_weight_lb` includes the group gear that person carries. These four keys can be merged into a route
planner `settings.json` (its other settings stay as they are) so it paces each day with the real pack weight.

## Reads: food plan (for the food planner to write)

On the Trip tab, **Import food plan** reads a JSON file in this shape. Only `format` and some weight are
required; everything else is optional.

```json
{
  "format": "backpacking-food-plan",
  "version": 1,
  "title": "Emigrant menu",
  "days": 5,
  "people": [
    { "name": "Hiker 1", "total_lb": 8.2, "volume_l": 9.0 },
    { "name": "Hiker 2", "total_g": 3300, "volume_l": 8.1 }
  ],
  "fuel_g_total": 280
}
```

- **Weight** for a person can be any one of `total_g`, `total_kg`, `total_oz` or `total_lb`.
- **Volume** can be `volume_l` or `volume_in3`. Volume is what goes in the bear canister, so it matters.
- **people** are matched by name (not case sensitive). If names don't match but the counts are the same,
  they are matched in order.
- Instead of `people`, a file can give one group total (`"group": {"total_lb": 24, "volume_l": 27}`, split
  evenly) or a daily rate (`"per_person_per_day": {"total_lb": 1.6, "volume_l": 1.8}`, times `days`).
- `days` sets the trip's days of food. `fuel_g_total` replaces the fuel-per-person-per-day estimate.

`examples/sample-food-plan.json` is a working example.

## Reads and writes: LighterPack CSV

Data and settings > **Import LighterPack CSV** reads the CSV that lighterpack.com exports (columns
`Item Name, Category, desc, qty, weight, unit, url, price, worn, consumable`). **Export library as CSV**
writes the same columns, so the library can go to LighterPack or a spreadsheet.

## Backup file

**Save backup file** writes everything (library, people, kit lists, trips, settings) as one JSON file.
**Load backup file** replaces what's in the browser with it.
