"""List horse and mule pack stations for a one-way pack-in, with how far they go.

  python pack_stations.py                         every station in the reference list
  python pack_stations.py --trailhead "Kennedy Meadows"
  python pack_stations.py --station "Kennedy Meadows" --drop "Emigrant Lake"

Facts come from each station's own pages (see data/sierra_reference.json for the
sources and the date read). Where a station doesn't publish a limit, it says
"check with the station". The planner never books or contacts anyone.
"""
import argparse

from planner import lands, logistics


def show(st, full=False):
    print(f"\n{st['name']}  ({st.get('official_or_own_site', '')})")
    print(f"  Trailheads: {', '.join(st.get('serves_trailheads') or [])}")
    print(f"  One-way drop: {st.get('one_way_drop_offered')}")
    print(f"  How far: {st.get('max_range_note') or 'not published: check with the station'}")
    if full:
        print(f"  Prices: {st.get('pricing', '')}")
        print(f"  Season: {st.get('season', '')}")
        dests = st.get("published_destinations") or []
        if dests:
            print("  Published destinations:")
            for d in dests:
                mi = d.get("miles_from_trailhead")
                print(f"    {d['name']}" + (f": {mi:g} mi" if mi else "") + (f" ({d['notes']})" if d.get("notes") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trailhead")
    ap.add_argument("--station")
    ap.add_argument("--drop")
    a = ap.parse_args()
    ref = lands.load_reference()
    sts = ref.get("pack_stations", [])
    if a.station:
        st = logistics.find_station(a.station, ref)
        if not st:
            raise SystemExit(f"No station like '{a.station}'.")
        show(st, full=True)
        if a.drop:
            dest, note = logistics.drop_check(st, a.drop)
            print(f"\n  {a.drop}: {note}")
        print("\n  Ask when you book:")
        for q in ref.get("booking_questions_one_way", {}).get("questions", []):
            print(f"    - {q}")
        return
    if a.trailhead:
        key = logistics._loose(a.trailhead)
        sts = [s for s in sts if any(key in logistics._loose(t) or logistics._loose(t) in key for t in s.get("serves_trailheads") or [])]
        if not sts:
            raise SystemExit(f"No station in the list serves a trailhead like '{a.trailhead}'.")
    for st in sts:
        show(st)
    print(f"\nFacts read {ref.get('retrieved', '')}. Prices and limits change: confirm with the station.")


if __name__ == "__main__":
    main()
