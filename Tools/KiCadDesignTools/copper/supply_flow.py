"""Core-area supply check, the flow worker (issue 78): the narrowest cross-section between each supply ball and the
board edge, by a maximum flow on a raster of the net's copper. Needs numpy and scipy; copper.supply_check starts it
through core.heavy.run (one process, below normal priority) with the dump it wrote from the board, not by hand:

    python -m Tools.KiCadDesignTools.copper.supply_flow <dump.json> <result.json>

The model (the dump's format is copper.supply_check's dump()):
  copper     every copper layer of the net on one grid of `grid` mm (cell centres on multiples of the grid + g/2, local
             mm): filled zone polygons (even-odd), tracks as capsules, arcs and pads as polygons, via pads as discs;
             a cell is copper when its centre is.
  layers     a via joins each layer of its span at the copper cells within its pad radius where it has a pad there
             (pcbnew's FlashLayer: also a layer whose unused pad was removed but that a fill of the net reaches), else
             within half its hole and one cell (copper of the net over its hole); it is a node of capacity
             pi x hole, as if it were a track that wide (its plated wall). A cell joins its eight neighbours on
             the layer: capacity 10 across a side, 7 across a corner, so that a cut of length L costs 24 L / grid at
             any angle (the
             Cauchy-Crofton weights of the 8-neighbourhood: 24 at 0 and 24.04 at 45 degrees); widths below are cut
             capacities x grid / 24.
  source     the cells of the ball's pad.
  edge       the cells within `edge_band` of the board outline (its outer rings; the dump gives the copper-to-edge
             clearance plus the zones' minimum width plus two cells), and the wide copper that reaches them: per layer, the cells whose distance to
             the copper's border is at least `wide` / 2 (the centre of a full-copper disc `wide` across), in a
             piece of such cells whose disc reaches the band. Cutting such copper costs at least `wide`, so a cut
             narrower than `wide` is found exactly and a wider one is reported as ">= wide" (the flow graph keeps
             only the narrow copper: the ball field, the necks, the rims).
Per ball: the maximum flow from its pad to the edge, the minimum cut found from the residual graph (the cut next to
the ball when there are several), and that cut in pieces: per layer the 8-connected runs of cells on the ball's side
of the cut, and each via in it. Pieces = the independent ways out at the narrowest place; their widths; total width.
A ball whose pad already touches the edge cells: `at_edge`. A ball whose copper reaches no edge cell: 0 pieces.
Per net, two more flows with all of its checked balls as one source (decision #52: the rail's balls together):
  rail       the source over every ball's pad
  plane      the source over every ball's pad and its own vias (the dump's `own`: the vias its dog-bone reaches),
             the via's barrel uncuttable: the dog-bones and own vias cannot be the cut, so the cut lies in the plane
             and pour copper (and ties, foreign-ball vias): the rail's own bottleneck, e.g. a neck between via rows
Accuracy: one cell (grid) per piece; arcs and pads as the polygons pcbnew gives.
"""
import json, math, sys

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse import csgraph

AXIS, DIAG, UNIT = 10, 7, 24       # 8-neighbour capacities; UNIT capacity per cell length of cut
INF = 1 << 24                      # source and via joins: never cut (far above any cut of a board)
NEIGH = ((0, 1, AXIS), (1, 0, AXIS), (1, 1, DIAG), (1, -1, DIAG))


class Grid:
    def __init__(self, box, g):
        self.g = g
        self.x0 = math.floor(box[0] / g) * g
        self.y0 = math.floor(box[1] / g) * g
        self.nx = int(math.ceil((box[2] - self.x0) / g)) + 1
        self.ny = int(math.ceil((box[3] - self.y0) / g)) + 1

    def xc(self, i):
        return self.x0 + (np.asarray(i) + 0.5) * self.g

    def yc(self, j):
        return self.y0 + (np.asarray(j) + 0.5) * self.g

    def span(self, lo, hi, n, o):
        """Cell indices whose centres lie in [lo, hi] (clipped)."""
        a = max(0, int(math.ceil((lo - o) / self.g - 0.5)))
        b = min(n - 1, int(math.floor((hi - o) / self.g - 0.5)))
        return a, b


# ---------------------------------------------------------------------------------------------------- raster
def fill_polys(G, mask, polys):
    """Even-odd fill of each polygon (a list of rings) into mask; cells whose centre is inside."""
    rows, xs, keys = [], [], []
    for k, rings in enumerate(polys):
        for ring in rings:
            P = np.asarray(ring, float)
            if len(P) < 3:
                continue
            A, B = P, np.roll(P, -1, axis=0)
            for (xa, ya), (xb, yb) in zip(A, B):
                if ya == yb:
                    continue
                lo, hi = min(ya, yb), max(ya, yb)
                j0 = max(0, int(math.ceil((lo - G.y0) / G.g - 0.5)))
                j1 = min(G.ny - 1, int(math.ceil((hi - G.y0) / G.g - 0.5)) - 1)      # centres in [lo, hi)
                if j1 < j0:
                    continue
                j = np.arange(j0, j1 + 1)
                y = G.yc(j)
                rows.append(j)
                xs.append(xa + (y - ya) * (xb - xa) / (yb - ya))
                keys.append(np.full(len(j), k))
    if not rows:
        return
    r, x, k = np.concatenate(rows), np.concatenate(xs), np.concatenate(keys)
    o = np.lexsort((x, r, k))
    r, x = r[o], x[o]
    a, b = x[0::2], x[1::2]
    rr = r[0::2]
    ia = np.clip(np.ceil((a - G.x0) / G.g - 0.5).astype(np.int64), 0, G.nx)
    ib = np.clip(np.ceil((b - G.x0) / G.g - 0.5).astype(np.int64), 0, G.nx)
    keep = ib > ia
    diff = np.zeros((G.ny, G.nx + 1), np.int32)
    np.add.at(diff, (rr[keep], ia[keep]), 1)
    np.add.at(diff, (rr[keep], ib[keep]), -1)
    mask |= np.cumsum(diff, axis=1)[:, :G.nx] > 0


def fill_capsule(G, mask, a, b, w):
    r = w / 2.0
    i0, i1 = G.span(min(a[0], b[0]) - r, max(a[0], b[0]) + r, G.nx, G.x0)
    j0, j1 = G.span(min(a[1], b[1]) - r, max(a[1], b[1]) + r, G.ny, G.y0)
    if i1 < i0 or j1 < j0:
        return
    X, Y = np.meshgrid(G.xc(np.arange(i0, i1 + 1)), G.yc(np.arange(j0, j1 + 1)))
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = np.zeros_like(X) if L2 == 0 else np.clip(((X - a[0]) * dx + (Y - a[1]) * dy) / L2, 0.0, 1.0)
    d2 = (X - a[0] - t * dx) ** 2 + (Y - a[1] - t * dy) ** 2
    mask[j0:j1 + 1, i0:i1 + 1] |= d2 <= r * r


def disc_cells(G, c, r):
    """(j, i) index arrays of the cells whose centre is within r of c."""
    i0, i1 = G.span(c[0] - r, c[0] + r, G.nx, G.x0)
    j0, j1 = G.span(c[1] - r, c[1] + r, G.ny, G.y0)
    if i1 < i0 or j1 < j0:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    J, I = np.meshgrid(np.arange(j0, j1 + 1), np.arange(i0, i1 + 1), indexing="ij")
    k = (G.xc(I) - c[0]) ** 2 + (G.yc(J) - c[1]) ** 2 <= r * r
    return J[k], I[k]


def nearest_cell(G, p):
    return (min(G.ny - 1, max(0, int((p[1] - G.y0) / G.g))), min(G.nx - 1, max(0, int((p[0] - G.x0) / G.g))))


def edge_distance(px, py, rings):
    """Distance of points to the outline's rings (segments)."""
    d = np.full(px.shape, np.inf)
    for ring in rings:
        P = np.asarray(ring, float)
        A, B = P, np.roll(P, -1, axis=0)
        for (xa, ya), (xb, yb) in zip(A, B):
            dx, dy = xb - xa, yb - ya
            L2 = dx * dx + dy * dy
            t = np.zeros_like(px) if L2 == 0 else np.clip(((px - xa) * dx + (py - ya) * dy) / L2, 0.0, 1.0)
            d = np.minimum(d, np.hypot(px - xa - t * dx, py - ya - t * dy))
    return d


# ---------------------------------------------------------------------------------------------------- one net
class Net:
    def __init__(self, name, N, D):
        self.name = name
        g = D["grid"]
        self.g = g
        self.wide = D["wide"]
        self.band = D["edge_band"]
        pts = []
        for p in N["polys"]:
            for ring in p["rings"]:
                pts += ring
        for s in N["segs"]:
            pts += [[s["a"][0] - s["w"], s["a"][1] - s["w"]], [s["b"][0] + s["w"], s["b"][1] + s["w"]],
                    [s["a"][0] + s["w"], s["a"][1] + s["w"]], [s["b"][0] - s["w"], s["b"][1] - s["w"]]]
        for d in N["discs"]:
            pts += [[d["c"][0] - d["r"], d["c"][1] - d["r"]], [d["c"][0] + d["r"], d["c"][1] + d["r"]]]
        for b in N["balls"]:
            pts += b["poly"]
        P = np.asarray(pts, float)
        self.G = G = Grid((P[:, 0].min() - 2 * g, P[:, 1].min() - 2 * g, P[:, 0].max() + 2 * g, P[:, 1].max() + 2 * g), g)
        self.layers = sorted({p["layer"] for p in N["polys"]} | {s["layer"] for s in N["segs"]} |
                             {d["layer"] for d in N["discs"]} | {b["layer"] for b in N["balls"]} |
                             {L for v in N["vias"] for L in v["span"]}, key=lambda L: int(L[1:]))
        self.mask = {L: np.zeros((G.ny, G.nx), bool) for L in self.layers}
        for L in self.layers:
            fill_polys(G, self.mask[L], [p["rings"] for p in N["polys"] if p["layer"] == L] +
                       [[b["poly"]] for b in N["balls"] if b["layer"] == L])
        for s in N["segs"]:
            fill_capsule(G, self.mask[s["layer"]], s["a"], s["b"], s["w"])
        for d in N["discs"]:
            fill_capsule(G, self.mask[d["layer"]], d["c"], d["c"], 2 * d["r"])
        self.vias = N["vias"]
        self.balls = N["balls"]
        self._sink(D["outline"])
        self._graph()

    def _sink(self, outline):
        """The edge cells and the wide copper that reaches them, per layer."""
        G, g = self.G, self.g
        self.sink = {}
        self.edge_cells = 0
        for L, m in self.mask.items():
            J, I = np.nonzero(m)
            de = edge_distance(G.xc(I), G.yc(J), outline)
            band = np.zeros_like(m)
            band[J[de <= self.band], I[de <= self.band]] = True
            self.edge_cells += int(band.sum())
            half = ndimage.distance_transform_edt(m) * g - g / 2          # cell centre to the copper's border
            core = m & (half >= self.wide / 2)
            lab, n = ndimage.label(core, structure=np.ones((3, 3), int))
            reach = np.zeros(n + 1, bool)
            if n:
                k = core[J, I]
                hit = de[k] - half[J[k], I[k]] <= self.band                # the disc reaches into the band
                reach[np.unique(lab[J[k][hit], I[k][hit]])] = True
            reach[0] = False
            self.sink[L] = band | reach[lab]

    def _graph(self):
        """The base graph: cell nodes, T (the edge), via nodes in / out; S (the source) last, without arcs."""
        G = self.G
        self.ids, self.cell_layer, self.cell_j, self.cell_i = {}, [], [], []
        n = 0
        for L in self.layers:
            m, s = self.mask[L], self.sink[L]
            ids = np.full(m.shape, -1, np.int64)
            J, I = np.nonzero(m & ~s)
            ids[J, I] = np.arange(n, n + len(J))
            n += len(J)
            self.ids[L] = ids
            self.cell_layer += [L] * len(J)
            self.cell_j.append(J)
            self.cell_i.append(I)
        self.cell_j = np.concatenate(self.cell_j) if self.cell_j else np.zeros(0, np.int64)
        self.cell_i = np.concatenate(self.cell_i) if self.cell_i else np.zeros(0, np.int64)
        self.cell_layer = np.asarray(self.cell_layer)
        self.ncell = n
        self.T = n
        self.via0 = n + 1
        self.S = n + 1 + 2 * len(self.vias)
        self.n = self.S + 1
        T = self.T
        U, V, C = [], [], []
        for L in self.layers:
            ids = self.ids[L].copy()
            ids[self.sink[L] & self.mask[L]] = T
            ny, nx = ids.shape
            for dj, di, c in NEIGH:
                lo, hi = max(0, -di), nx - max(0, di)
                a = ids[0:ny - dj, lo:hi]
                b = ids[dj:ny, lo + di:hi + di]
                k = (a >= 0) & (b >= 0) & ~((a == T) & (b == T))
                a, b = a[k], b[k]
                U += [a, b]
                V += [b, a]
                C += [np.full(len(a), c, np.int64)] * 2
            self.ids[L] = ids                                     # T on the sink cells from here on
        self.via_cap = []
        for k, v in enumerate(self.vias):
            vin, vout = self.via0 + 2 * k, self.via0 + 2 * k + 1
            cap = max(1, int(round(math.pi * v["drill"] / self.g * UNIT)))
            self.via_cap.append(cap)
            U.append(np.array([vin])); V.append(np.array([vout])); C.append(np.array([cap]))
            for L in v["span"]:
                if L not in self.ids:
                    continue
                r = v["r"].get(L) or (v["drill"] / 2 + self.g)
                J, I = disc_cells(self.G, v["pos"], r)
                cells = self.ids[L][J, I]
                cells = np.unique(cells[cells >= 0])
                if not len(cells):
                    continue
                U += [cells, np.full(len(cells), vout)]
                V += [np.full(len(cells), vin), cells]
                C += [np.full(len(cells), INF, np.int64)] * 2
        u, v, c = np.concatenate(U), np.concatenate(V), np.concatenate(C)
        keep = u != T                                             # nothing leaves the edge
        A = sparse.coo_matrix((c[keep], (u[keep], v[keep])), shape=(self.n, self.n)).tocsr()
        A.sum_duplicates()
        A.sort_indices()
        A.data = np.minimum(A.data, INF)                          # many joins of one via to the edge: still INF
        self.A = A

    def ball_cells(self, b):
        G = self.G
        m = np.zeros((G.ny, G.nx), bool)
        fill_polys(G, m, [[b["poly"]]])
        J, I = np.nonzero(m)
        if not len(J):
            j, i = nearest_cell(G, b["pos"])
            J, I = np.array([j]), np.array([i])
        return self.ids[b["layer"]][J, I]

    # ------------------------------------------------------------------ one flow
    def ball(self, b):
        out = {"ref": b["ref"], "ball": b["name"], "net": self.name, "pos": b["pos"], "layer": b["layer"]}
        return dict(out, **self.flow(self.ball_cells(b)))

    def rail(self, balls):
        """The rail's balls together: the source over all their pads (rail), and over their pads and their own vias,
        a via's barrel uncuttable (plane: the dog-bones cannot be the cut, only the plane and pour copper)."""
        cells = np.concatenate([self.ball_cells(b) for b in balls]) if balls else np.zeros(0, np.int64)
        vouts = sorted({self.via0 + 2 * k + 1 for b in balls for k in b.get("own", [])})
        return {"rail": self.flow(cells), "plane": dict(self.flow(cells, vouts), own_vias=len(vouts),
                                                         no_own_via=[b["ref"] + "." + b["name"] for b in balls if not b.get("own")])}

    def flow(self, cells, vouts=()):
        """Maximum flow from the source (these cells and via nodes, INF) to the edge; the minimum cut next to the
        source in pieces."""
        if (cells == self.T).any():
            return dict(at_edge=True, paths=None, width=None, narrowest=None, capped=False, pieces=[])
        cells = np.unique(np.concatenate([cells[cells >= 0], np.asarray(vouts, np.int64)]))
        A = self.A
        k = len(cells)
        indptr = A.indptr.copy()
        indptr[self.S + 1:] += k
        G2 = sparse.csr_matrix((np.concatenate([A.data, np.full(k, INF, A.data.dtype)]).astype(np.int32),
                                np.concatenate([A.indices, cells]).astype(np.int32), indptr.astype(np.int32)),
                               shape=A.shape)
        res = csgraph.maximum_flow(G2, self.S, self.T, method="dinic")
        F = res.flow if hasattr(res, "flow") else res.residual
        value = int(res.flow_value)
        R = (G2 - F).tocsr()
        R.data[R.data < 0] = 0
        R.eliminate_zeros()
        order = csgraph.breadth_first_order(R, self.S, directed=True, return_predecessors=False)
        seen = np.zeros(self.n, bool)
        seen[order] = True
        Gc = G2.tocoo()
        cut = seen[Gc.row] & ~seen[Gc.col]
        u, v, c = Gc.row[cut], Gc.col[cut], Gc.data[cut].astype(np.int64)
        pieces = []
        cellu = u < self.ncell
        # copper: the ball's side of the cut, per layer, in 8-connected runs
        uu, cc = u[cellu], c[cellu]
        for L in self.layers:
            on = self.cell_layer[uu] == L if len(uu) else np.zeros(0, bool)
            if not on.any():
                continue
            nodes, cap = uu[on], cc[on]
            J, I = self.cell_j[nodes], self.cell_i[nodes]
            j0, i0 = J.min(), I.min()
            m = np.zeros((J.max() - j0 + 1, I.max() - i0 + 1), bool)
            m[J - j0, I - i0] = True
            lab, n = ndimage.label(m, structure=np.ones((3, 3), int))
            which = lab[J - j0, I - i0]
            for k2 in range(1, n + 1):
                sel = which == k2
                un = np.unique(nodes[sel])
                pieces.append({"layer": L, "width": round(float(cap[sel].sum()) * self.g / UNIT, 4),
                               "at": [round(float(self.G.xc(self.cell_i[un]).mean()), 3),
                                      round(float(self.G.yc(self.cell_j[un]).mean()), 3)]})
        # vias in the cut
        for x, y, cap in zip(u[~cellu], v[~cellu], c[~cellu]):
            if self.via0 <= x < self.S and (x - self.via0) % 2 == 0 and y == x + 1:
                kv = (x - self.via0) // 2
                pieces.append({"layer": "via", "width": round(float(cap) * self.g / UNIT, 4),
                               "at": [round(self.vias[kv]["pos"][0], 3), round(self.vias[kv]["pos"][1], 3)]})
        pieces.sort(key=lambda p: (p["width"], p["layer"], p["at"]))
        width = round(value * self.g / UNIT, 4)
        return dict(at_edge=False, paths=len(pieces), width=width,
                    narrowest=pieces[0]["width"] if pieces else 0.0, capped=width >= self.wide, pieces=pieces)


def run(D):
    out = {"grid": D["grid"], "wide": D["wide"], "edge_band": D["edge_band"], "nets": {}}
    for name, N in D["nets"].items():
        net = Net(name, N, D)
        out["nets"][name] = dict({"cells": int(net.ncell), "edge_cells": net.edge_cells, "vias": len(net.vias),
                                  "balls": [net.ball(b) for b in N["balls"]]}, **net.rail(N["balls"]))
    return out


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    D = json.load(open(argv[0], encoding="utf-8"))
    res = run(D)
    with open(argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
