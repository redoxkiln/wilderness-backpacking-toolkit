"""Trip and terrain settings. Everything here can be overridden from the
command line or a JSON file passed with --settings."""
from dataclasses import dataclass, asdict, field
import json


@dataclass
class TripSettings:
    # --- your pace -------------------------------------------------------
    # Miles per day you are willing to do, measured as flat, on-trail miles
    # with your average pack weight for the trip. Climbing, rough ground and
    # off-trail travel all eat into this, so real miles per day come out lower.
    miles_per_day: float = 10.0
    flat_trail_mph: float = 2.5          # moving pace on flat trail with a pack
    climb_miles_per_1000ft: float = 1.5  # 1000 ft of gain costs this many flat miles of time
    # Off-trail speed as a fraction of trail speed on easy open ground
    # (granite slab, meadow). Tobler's classic off-path factor is 0.6.
    off_trail_speed_factor: float = 0.65
    days: int | None = None              # force the trip into this many days

    # --- your pack -------------------------------------------------------
    body_weight_lb: float = 170.0
    base_weight_lb: float = 14.0         # everything except food and water, incl. bear can
    food_lb_per_day: float = 1.75
    water_lb: float = 4.4                # typical water carried between sources (2 L)
    acclimatize: bool = True             # go easier on days 1-2 when the route is high

    # --- terrain limits --------------------------------------------------
    # Highest Sierra class you are willing to route through. This sets the
    # steepest DEM slope the router may use. A 10 m elevation model smooths
    # short cliffs, so a class 3 crux can hide inside a "class 2" slope.
    max_class: int = 2
    trail_preference: float = 1.0        # >1 avoids trails, <1 favors them
    camp_max_elev_ft: float = 11000.0
    camp_min_water_distance_ft: float = 200.0  # Leave No Trace setback
    dry_stretch_warn_miles: float = 4.0

    # --- day shape -------------------------------------------------------
    # The plan starts from your miles per day, adjusted for pack weight (heavy
    # early, lighter later), altitude on days 1-2 and tiredness later in the
    # trip. Then the day shape decides where the long and short days fall.
    #   auto        the body model only (default)
    #   even        every day the same effort, no pack or fatigue adjustment
    #   easy-first  day 1 shortest     big-first  day 1 longest
    #   easy-last   last day shortest  big-last   last day longest
    #   custom      use longest_day / shortest_day / day_weights below
    day_shape: str = "auto"
    longest_day: int | None = None       # day number; -1 means the last day
    shortest_day: int | None = None
    shape_strength: float = 0.25         # how much longer/shorter (0.25 = 25%)
    day_weights: list | None = None      # e.g. [0.8, 1, 1, 1.2]: one factor per day
    fresh_start: float = 1.0             # day-1 bonus for being fresh (1.1 = 10% more)
    fatigue_per_day: float = 0.03        # each day after day 2 is 3% shorter...
    fatigue_max: float = 0.12            # ...up to 12% shorter
    max_day_hours: float | None = None   # never plan a day longer than this (moving hours)
    day_hours: dict = field(default_factory=dict)   # pin a day's moving hours: {"3": 4.5}
    camps: dict = field(default_factory=dict)       # pin a night's camp: {"2": "Buck Lakes"}

    # --- camps -----------------------------------------------------------
    camp_water: str = "any"              # any, lake, big-lake, stream
    camp_lake_min_acres: float = 0.0     # with lake/big-lake (big-lake defaults to 10)
    camp_prefer_lakes: list = field(default_factory=list)   # lake names to aim for
    camp_avoid_lakes: list = field(default_factory=list)    # lake names to stay away from
    camp_min_elev_ft: float | None = None
    camp_trees: str = "any"              # any, wooded (shelter), open (views)

    # --- calendar, daylight and party ------------------------------------
    start_date: str | None = None        # first day of the trip, YYYY-MM-DD
    break_hours_per_day: float = 1.5     # lunch and rests on top of moving time
    group_size: int = 2

    # --- imported tracks and OpenStreetMap -------------------------------
    avoid_repeat: bool = False           # push away from all your own past tracks
    track_roles: dict = field(default_factory=dict)  # {"2024 Emigrant loop": "avoid"}
    avoid_radius_m: float = 150.0
    avoid_factor: float = 2.0            # how strongly to avoid (time multiplier)
    prefer_factor: float = 0.85          # travel on a preferred track
    use_osm_trails: bool = True          # treat OpenStreetMap paths as trails

    # --- trailheads and stock --------------------------------------------
    entry_trailhead: str | None = None   # for permits and shuttles, e.g. "Kennedy Meadows"
    exit_trailhead: str | None = None
    # Horse or mule pack-in: {"station": "Kennedy Meadows", "drop": "Emigrant Lake",
    # "hike_same_day": false}. The walking route starts at the drop point.
    pack_in: dict | None = None

    # --- grid ------------------------------------------------------------
    resolution_m: float = 15.0

    def to_json(self):
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def from_json(cls, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def update(self, data):
        """Apply a dict of settings; unknown names raise a clear error."""
        for k, v in data.items():
            if k not in self.__dataclass_fields__:
                close = [f for f in self.__dataclass_fields__ if k.split("_")[0] in f]
                raise KeyError(f"'{k}' is not a setting." + (f" Did you mean: {', '.join(close[:6])}?" if close else ""))
            setattr(self, k, v)


# Steepest slope (degrees, measured on the 10-15 m elevation grid) the router
# will use for each Sierra class setting, and the slope where heavy penalties
# start. These are rules of thumb, not ratings.
CLASS_SLOPE_LIMITS = {
    1: (25.0, 30.0),
    2: (32.0, 40.0),
    3: (38.0, 47.0),
    4: (42.0, 55.0),
}

M_PER_MI = 1609.344
FT_PER_M = 3.28084
