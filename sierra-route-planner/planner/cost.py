"""Off-trail travel-time model and the routing graph.

Every move between neighboring grid cells gets a cost in seconds of moving
time for a loaded backpacker:

  horizontal  distance / flat-trail pace, times a terrain multiplier
              (off-trail factor, hillside steepness, broken ground, forest,
              marsh, snow/ice; trails get no penalty)
  climbing    each meter gained costs `climb_miles_per_1000ft` worth of time
  descending  gentle descents are a little faster (Langmuir), steep ones
              slower, very steep ones much slower

Cells steeper than the limit for your class setting, and lakes, are
impassable. Moves use a 16-neighbor stencil (including knight's moves) so
routes are not forced onto 45-degree zigzags.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse

from .settings import CLASS_SLOPE_LIMITS, FT_PER_M, M_PER_MI, TripSettings

OFFSETS = [(0, 1), (1, 0), (1, 1), (1, -1), (1, 2), (2, 1), (2, -1), (1, -2)]
OFFSETS = OFFSETS + [(-dr, -dc) for dr, dc in OFFSETS]


def _intermediates(dr, dc):
    """Cells a straight move passes beside or through (for corner cutting)."""
    if abs(dr) + abs(dc) == 1:
        return []
    if abs(dr) == 1 and abs(dc) == 1:
        return [(0, dc), (dr, 0)]
    # knight's move: passes through the two cells straddling its midpoint
    if abs(dc) == 2:
        return [(0, dc // 2), (dr, dc // 2)]
    return [(dr // 2, 0), (dr // 2, dc)]


def slope_multiplier(slope_deg, max_class):
    soft, hard = CLASS_SLOPE_LIMITS[max_class]
    xs = [0, 12, 22, soft, hard]
    ys = [1.0, 1.0, 1.25, 2.0, 6.0]
    m = np.interp(slope_deg, xs, ys)
    m[slope_deg > hard] = np.inf
    return m


def cell_multipliers(grid, s: TripSettings, extra=None):
    """Horizontal-time multiplier per cell (inf = impassable).

    extra (optional): masks from imported tracks and OpenStreetMap:
      evidence  cells on a track someone walked: allow one class steeper
      prefer    cells on a preferred track: a little faster
      avoid     cells near a track you have done: slower, to vary the trip
      osm_trail cells on an OpenStreetMap path: treated as trail
    """
    extra = extra or {}
    L = grid.layers
    slope = L["slope"]
    sm = slope_multiplier(slope, s.max_class)
    ev = extra.get("evidence")
    if ev is not None and ev.any() and s.max_class < 4:
        sm = np.where(ev, slope_multiplier(slope, s.max_class + 1), sm)
    off = (1.0 / s.off_trail_speed_factor) * sm
    off *= 1.0 + 0.5 * np.clip((L["broken"] - 4.0) / 8.0, 0, 1)
    off *= np.where(L["wood"] > 0, 1.1, 1.0)
    off *= np.where(L["marsh"] > 0, 1.4, 1.0)
    off *= np.where(L["ice"] > 0, 1.8, 1.0)
    pref = extra.get("prefer")
    if pref is not None and pref.any():
        off = np.where(pref, off * s.prefer_factor, off)
    on_trail = L["trail"] > 0
    osm = extra.get("osm_trail")
    if osm is not None and s.use_osm_trails:
        on_trail = on_trail | osm
    m = np.where(on_trail, 1.0 * s.trail_preference, off)
    # trails can cross steep cells legitimately (switchbacks): keep them open
    m = np.where(on_trail, np.minimum(m, 3.0), m)
    av = extra.get("avoid")
    if av is not None and av.any():
        m = np.where(av, m * s.avoid_factor, m)
    m[L["lake"] > 0] = np.inf
    return m.astype(np.float64), on_trail


def edge_time_params(s: TripSettings):
    v = s.flat_trail_mph * M_PER_MI / 3600.0                      # m/s on flat trail
    climb_s_per_m = (s.climb_miles_per_1000ft * M_PER_MI / v) / (1000.0 / FT_PER_M)
    return v, climb_s_per_m


def build_graph(grid, s: TripSettings, extra=None):
    """Directed sparse graph of move times (seconds)."""
    R, C = grid.shape
    N = R * C
    z = grid.z.astype(np.float64)
    mult, _ = cell_multipliers(grid, s, extra)
    v, climb = edge_time_params(s)
    idx = np.arange(N, dtype=np.int64).reshape(R, C)
    rows, cols, data = [], [], []
    for dr, dc in OFFSETS:
        r0, r1 = max(0, -dr), R - max(0, dr)
        c0, c1 = max(0, -dc), C - max(0, dc)
        sl_src = (slice(r0, r1), slice(c0, c1))
        sl_dst = (slice(r0 + dr, r1 + dr), slice(c0 + dc, c1 + dc))
        cells = [mult[sl_src], mult[sl_dst]]
        for ir, ic in _intermediates(dr, dc):
            cells.append(mult[(slice(r0 + ir, r1 + ir), slice(c0 + ic, c1 + ic))])
        m = sum(cells) / len(cells)                  # inf if any cell impassable
        d = grid.res * np.hypot(dr, dc)
        dh = z[sl_dst] - z[sl_src]
        t_h = d / v * m
        t_c = np.maximum(dh, 0) * climb
        desc = np.maximum(-dh, 0)
        ang = np.degrees(np.arctan(desc / d))
        t_d = np.where(ang < 5, 0.0,
              np.where(ang < 12, -1.5 * desc,
              np.where(ang < 25, 2.0 * desc, 5.0 * desc)))
        t = np.maximum(t_h + t_c + t_d, 0.75 * t_h)
        ok = np.isfinite(t)
        rows.append(idx[sl_src][ok])
        cols.append(idx[sl_dst][ok])
        data.append(t[ok].astype(np.float32))
    rows = np.concatenate(rows)
    cols = np.concatenate(cols)
    data = np.concatenate(data)
    G = sparse.csr_matrix((data, (rows, cols)), shape=(N, N))
    return G
