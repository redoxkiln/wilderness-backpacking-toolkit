"""Least-time routing on the terrain graph (Dijkstra)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage
from scipy.sparse.csgraph import connected_components, dijkstra


class Router:
    def __init__(self, grid, graph):
        self.grid = grid
        self.G = graph
        R, C = grid.shape
        self.R, self.C = R, C
        # passable = part of the largest connected network of ground, so
        # islands and walled-in pockets never become start or end points
        _, labels = connected_components(graph, directed=True, connection="strong")
        main = np.bincount(labels).argmax()
        self.passable = (labels == main).reshape(R, C)

    def snap(self, r, c, max_cells=60):
        """Nearest passable cell (lakes are impassable, so lake names snap to shore)."""
        r = int(np.clip(r, 0, self.R - 1))
        c = int(np.clip(c, 0, self.C - 1))
        if self.passable[r, c]:
            return r, c
        r0, r1 = max(0, r - max_cells), min(self.R, r + max_cells + 1)
        c0, c1 = max(0, c - max_cells), min(self.C, c + max_cells + 1)
        sub = self.passable[r0:r1, c0:c1]
        if not sub.any():
            raise ValueError("no passable ground near that point")
        rr, cc = np.nonzero(sub)
        k = np.argmin((rr + r0 - r) ** 2 + (cc + c0 - c) ** 2)
        return int(rr[k] + r0), int(cc[k] + c0)

    def node(self, rc):
        return rc[0] * self.C + rc[1]

    def leg(self, a, b, graph=None):
        """Fastest path from node a to node b. Returns (nodes, cumulative seconds)."""
        G = self.G if graph is None else graph
        dist, pred = dijkstra(G, directed=True, indices=a, return_predecessors=True)
        if not np.isfinite(dist[b]):
            raise RuntimeError("no route found between these points with the current class limit")
        path = [b]
        while path[-1] != a:
            path.append(pred[path[-1]])
        path = path[::-1]
        return np.array(path), dist[path]

    def route(self, nodes, graph=None):
        """Chain legs through waypoints. Returns nodes, cum_seconds, leg_starts."""
        all_nodes, all_t, starts = [], [], []
        t0 = 0.0
        for a, b in zip(nodes[:-1], nodes[1:]):
            p, t = self.leg(a, b, graph)
            if all_nodes:
                p, t = p[1:], t[1:]
            starts.append(len(np.concatenate(all_nodes)) if all_nodes else 0)
            all_nodes.append(p)
            all_t.append(t + t0)
            t0 = (t + t0)[-1]
        return np.concatenate(all_nodes), np.concatenate(all_t), starts

    def alternative(self, path_nodes, waypoints, radius_m=300.0, factor=1.8):
        """A different route: make cells near the first route slower and re-solve."""
        mask = np.zeros((self.R, self.C), bool)
        mask.flat[path_nodes] = True
        # keep waypoints themselves cheap so legs can still start/end there
        near = ndimage.binary_dilation(mask, iterations=max(1, int(radius_m / self.grid.res)))
        for w in waypoints:
            r, c = divmod(int(w), self.C)
            k = int(600 / self.grid.res)
            near[max(0, r - k):r + k + 1, max(0, c - k):c + k + 1] = False
        node_factor = np.where(near.ravel(), factor, 1.0)
        G2 = self.G.copy()
        G2.data = G2.data * np.repeat(node_factor, np.diff(G2.indptr)).astype(G2.data.dtype)
        return self.route(waypoints, graph=G2), G2


def detour_candidates(router, route_nodes, names, grid, max_extra_h=8.0, min_extra_h=0.25, limit=12):
    """Named lakes and passes near the route that it does not visit, ranked by
    the side-trip cost: moving time from the nearest point on the route out to
    the place and back to the route."""
    from scipy.sparse.csgraph import dijkstra as _dj
    src = np.unique(route_nodes[::3])
    d_from = _dj(router.G, directed=True, indices=src, min_only=True)
    d_back = _dj(router.G.T.tocsr(), directed=True, indices=src, min_only=True)
    on_route = np.zeros(grid.shape, bool)
    on_route.flat[route_nodes] = True
    on_route = ndimage.binary_dilation(on_route, iterations=max(1, int(400 / grid.res)))
    seen, out = set(), []
    for r in names.rows:
        if r["cls"] not in ("Lake", "Gap") or r["name"] in seen:
            continue
        rr, cc = grid.lonlat_to_rc(r["lon"], r["lat"])
        if not (0 <= rr < grid.shape[0] and 0 <= cc < grid.shape[1]):
            continue
        try:
            sr, sc = router.snap(int(rr), int(cc), max_cells=40)
        except ValueError:
            continue
        if on_route[sr, sc]:
            continue
        n = router.node((sr, sc))
        extra = (d_from[n] + d_back[n]) / 3600.0
        if np.isfinite(extra) and min_extra_h <= extra <= max_extra_h:
            seen.add(r["name"])
            out.append(dict(name=r["name"], cls=r["cls"], extra_h=float(extra), lon=r["lon"], lat=r["lat"]))
    out.sort(key=lambda x: x["extra_h"])
    return out[:limit]
