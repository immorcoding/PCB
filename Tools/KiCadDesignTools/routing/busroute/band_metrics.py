r"""Tidiness of routed bands (issue 88; RTE-20's trial: listed only, never a verdict): gap variation, band-width
consistency, area ratio, one row per band per layer.

    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.routing.busroute.band_metrics <board> --band NAME:LAYER:NET1,NET2,... [...] [--json F]

A band is a set of nets in order on one layer: a busroute bundle on its layer (bands_of(job): the routes file's
Bundles; two bundles with the same nets in the same order on one layer are one row, named "a+b"), or given on the
command line (LAYER: L1 .. Ln or the KiCad name). Each net's line is its centre-line polyline on that layer, every
track and arc of the net there (arcs cut into chords of at most SAGITTA = 0.01 mm height); the chains are joined at
coinciding ends (0.1 um), and a chain's free ends (a node with one piece) are the line's end points.

Back-projected gap g(p; A -> B): p a sample on A (every STEP = 0.05 mm along each chain from its start), q the point
of B nearest p, g = min(|pq|, distance from q to A). A sample is dropped when q is an end point of B, when the point
of A nearest q is an end point of A (the band's two ends cut off by themselves), or when p lies in a rule area on that
layer (a named rule area that keeps nothing out, Board.areas: not a track / via keep-out and not a pour keep-out such
as finishing's FIN_* over the serpentines). The samples of A -> B and B -> A are pooled. At nested
45-degree corners g equals the gap exactly (no false variation).

  gap variation (mm)        max g - min g over every pair of neighbouring lines of the band (pooled); the min,
                            median and max of g listed with it
  width consistency (mm)    max W - min W, W = g between the first and the last line; the median of W listed
  area ratio                actual / ideal. Actual: the polygon of the first line's polyline and the last line's
                            polyline reversed (the two ends joined straight). Ideal: median W x the mean of the
                            first and the last line's octagonal distance between their two end points
                            (max(dx, dy) + (sqrt 2 - 1) min(dx, dy))

A band of one line gives no row (None); a band of two lines gets all three. Values rounded to 0.001 mm.
Shapes the definition does not cover are said in the row's "notes", the number left None: the area needs the first
and the last line as one chain each (a line in two pieces on the layer, a branch, a loop: no area). The last line is
taken in the direction that puts its start nearest the first line's start (the polygon "first + last reversed" needs
the two lines running the same way). Lines that part (a band that splits, fans out to pads or changes order) are
measured as they are: the gap there is large and shows in the variation.

Library: band_metrics(board, layer, nets) (board: a busroute Board or a board file) -> dict or None;
measure(pieces, nets, areas) on plain geometry; rows(bands, tracks, arcs, board) for a build (busroute.job: the
model's segments and arcs, the rule areas of the board); bands_of(job); table(rows) the text lines.
"""
import argparse, json, math, os, sys

import numpy as np

STEP = 0.05                  # mm between two samples along a line
SAGITTA = 0.01               # mm: largest chord height when an arc is cut into chords
KEY = 1e4                    # chain ends that coincide to 0.1 um are one node
END_TOL = 1e-6               # mm: a nearest point this close to an end point is that end point
ND = 3                       # decimals of the results


# ---------------------------------------------------------------------------------------------------- geometry
def arc_points(s, m, e, h=SAGITTA):
    """Points of the arc start s, mid m, end e (mm) as a polyline whose chords are at most h high."""
    ax, ay = s
    bx, by = m
    cx, cy = e
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return [tuple(s), tuple(e)]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0, am, a1 = (math.atan2(p[1] - uy, p[0] - ux) for p in (s, m, e))
    sweep = (a1 - a0) % (2 * math.pi)
    if (am - a0) % (2 * math.pi) > sweep:
        sweep -= 2 * math.pi
    step = 2 * math.acos(max(-1.0, 1 - h / r))             # the widest chord angle of height <= h
    n = max(1, int(math.ceil(abs(sweep) / step - 1e-9)))
    return [tuple(s)] + [(ux + r * math.cos(a0 + sweep * i / n), uy + r * math.sin(a0 + sweep * i / n)) for i in range(1, n)] + [tuple(e)]


def pieces_on(tracks, arcs, layer):
    """{net: [polyline]} of the straight tracks (net, layer, a, b, ...) and arcs (net, layer, start, mid, end, ...)
    on `layer`."""
    out = {}
    for t in tracks:
        if t[1] == layer and (t[2][0] != t[3][0] or t[2][1] != t[3][1]):
            out.setdefault(t[0], []).append([tuple(t[2]), tuple(t[3])])
    for a in arcs:
        if a[1] == layer:
            out.setdefault(a[0], []).append(arc_points(a[2], a[3], a[4]))
    return out


def _key(p):
    return (int(round(p[0] * KEY)), int(round(p[1] * KEY)))


class Line:
    """One net on one layer: its chains (polylines), segments as arrays, free end points."""

    def __init__(self, net, pieces):
        self.net = net
        adj, at = {}, {}
        for i, pts in enumerate(pieces):
            for p in (pts[0], pts[-1]):
                adj.setdefault(_key(p), []).append(i)
                at.setdefault(_key(p), p)
        used, chains = set(), []

        def walk(k0, i):
            pts = list(pieces[i]) if _key(pieces[i][0]) == k0 else list(pieces[i][::-1])
            used.add(i)
            k = _key(pts[-1])
            while len(adj[k]) == 2:
                nxt = [j for j in adj[k] if j not in used]
                if not nxt:
                    break                                     # a loop closed
                j = nxt[0]
                more = pieces[j] if _key(pieces[j][0]) == k else pieces[j][::-1]
                pts += list(more[1:])
                used.add(j)
                k = _key(pts[-1])
            return pts
        for k0 in sorted(adj):
            if len(adj[k0]) != 2:
                for i in adj[k0]:
                    if i not in used:
                        chains.append(walk(k0, i))
        for i in range(len(pieces)):                          # loops: no node of another degree
            if i not in used:
                chains.append(walk(_key(pieces[i][0]), i))
        self.chains = chains
        self.ends = np.array([at[k] for k in sorted(adj) if len(adj[k]) == 1], dtype=float).reshape(-1, 2)
        self.p0 = np.array([a for c in chains for a in c[:-1]], dtype=float).reshape(-1, 2)
        self.p1 = np.array([b for c in chains for b in c[1:]], dtype=float).reshape(-1, 2)

    def samples(self, step=STEP):
        out = []
        for c in self.chains:
            P = np.array(c, dtype=float)
            seg = np.hypot(*(P[1:] - P[:-1]).T)
            cum = np.concatenate([[0.0], np.cumsum(seg)])
            s = np.arange(0, int(math.floor(cum[-1] / step + 1e-9)) + 1) * step
            out.append(np.column_stack([np.interp(s, cum, P[:, 0]), np.interp(s, cum, P[:, 1])]))
        return np.concatenate(out) if out else np.zeros((0, 2))

    def nearest(self, X, chunk=2000000):
        """The nearest point of the line to each point of X (k x 2) and its distance."""
        Q, D = np.zeros_like(X), np.zeros(len(X))
        d = self.p1 - self.p0
        dd = np.maximum((d * d).sum(1), 1e-30)
        n = max(1, chunk // max(1, len(self.p0)))
        for a in range(0, len(X), n):
            x = X[a:a + n]
            t = np.clip(((x[:, None, :] - self.p0[None]) * d[None]).sum(2) / dd[None], 0.0, 1.0)
            q = self.p0[None] + t[..., None] * d[None]
            r2 = ((x[:, None, :] - q) ** 2).sum(2)
            k = r2.argmin(1)
            Q[a:a + n] = q[np.arange(len(x)), k]
            D[a:a + n] = np.sqrt(r2[np.arange(len(x)), k])
        return Q, D

    def at_end(self, Q):
        if not len(self.ends) or not len(Q):
            return np.zeros(len(Q), dtype=bool)
        return (np.hypot(Q[:, None, 0] - self.ends[None, :, 0], Q[:, None, 1] - self.ends[None, :, 1]) <= END_TOL).any(1)

    def length(self):
        return float(sum(np.hypot(*(np.array(c[1:]) - np.array(c[:-1])).T).sum() for c in self.chains))


def inside(X, polys):
    """Points of X inside any of the polygons (even-odd rule; the edge counts as inside)."""
    hit = np.zeros(len(X), dtype=bool)
    for poly in polys:
        P = np.array(poly, dtype=float)
        x, y = X[:, 0:1], X[:, 1:2]
        a, b = P, np.roll(P, -1, axis=0)
        cross = ((a[:, 1] > y) != (b[:, 1] > y))
        with np.errstate(divide="ignore", invalid="ignore"):
            xs = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
        hit |= ((cross & (x < xs)).sum(1) % 2 == 1)
        ex, ey = b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]           # on an edge: counted inside
        cr = np.abs(ex * (y - a[:, 1]) - ey * (x - a[:, 0]))
        on = (cr <= 1e-9) & (np.minimum(a[:, 0], b[:, 0]) - 1e-9 <= x) & (x <= np.maximum(a[:, 0], b[:, 0]) + 1e-9) \
            & (np.minimum(a[:, 1], b[:, 1]) - 1e-9 <= y) & (y <= np.maximum(a[:, 1], b[:, 1]) + 1e-9)
        hit |= on.any(1)
    return hit


def gaps(A, B, areas):
    """Back-projected gaps of A -> B and B -> A pooled: (g array, the sample points)."""
    G, Pts = [], []
    for a, b in ((A, B), (B, A)):
        p = a.samples()
        if areas and len(p):
            p = p[~inside(p, areas)]
        if not len(p) or not len(b.p0):
            continue
        q, dq = b.nearest(p)
        r, dr = a.nearest(q)
        keep = ~b.at_end(q) & ~a.at_end(r)
        G.append(np.minimum(dq, dr)[keep]); Pts.append(p[keep])
    if not G:
        return np.zeros(0), np.zeros((0, 2))
    return np.concatenate(G), np.concatenate(Pts)


def octile(p, q):
    dx, dy = abs(p[0] - q[0]), abs(p[1] - q[1])
    return max(dx, dy) + (math.sqrt(2) - 1) * min(dx, dy)


def shoelace(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _r(v):
    return None if v is None else round(float(v), ND)


def _stats(g, pts):
    if not len(g):
        return {"min": None, "median": None, "max": None, "samples": 0}
    i, j = int(g.argmin()), int(g.argmax())
    return {"min": _r(g[i]), "median": _r(np.median(g)), "max": _r(g[j]), "samples": int(len(g)),
            "at_min": [_r(pts[i][0]), _r(pts[i][1])], "at_max": [_r(pts[j][0]), _r(pts[j][1])]}


# ---------------------------------------------------------------------------------------------------- the metrics
def measure(pieces, nets, areas=()):
    """pieces: {net: [polyline]} on one layer; nets: the band's order; areas: rule-area polygons on that layer.
    -> the row (without band name and layer), None for fewer than two lines."""
    nets = list(nets)
    if len(nets) < 2:
        return None
    notes = []
    lines = {}
    for n in nets:
        if not pieces.get(n):
            notes.append("%s: no copper on this layer" % n)
        else:
            lines[n] = Line(n, pieces[n])
    row = {"nets": nets, "lines": len(nets), "notes": notes, "gap": _stats(np.zeros(0), None), "gap_variation": None,
           "width": _stats(np.zeros(0), None), "width_consistency": None, "area": None, "area_ratio": None, "pairs": []}
    if len(lines) < len(nets):
        return row
    allg, allp = [], []
    for a, b in zip(nets, nets[1:]):
        g, p = gaps(lines[a], lines[b], areas)
        allg.append(g); allp.append(p)
        st = _stats(g, p)
        row["pairs"].append({"a": a, "b": b, "min": st["min"], "median": st["median"], "max": st["max"], "samples": st["samples"]})
    g, p = np.concatenate(allg), np.concatenate(allp)
    row["gap"] = _stats(g, p)
    row["gap_variation"] = _r(g.max() - g.min()) if len(g) else None
    first, last = lines[nets[0]], lines[nets[-1]]
    W, pw = gaps(first, last, areas) if len(nets) > 2 else (g, p)
    row["width"] = _stats(W, pw)
    row["width_consistency"] = _r(W.max() - W.min()) if len(W) else None
    for ln in (first, last):
        if len(ln.chains) != 1 or len(ln.ends) != 2:
            notes.append("%s: %d pieces, %d free ends on this layer: no area" % (ln.net, len(ln.chains), len(ln.ends)))
    if not any(n.endswith("no area") for n in notes) and len(W):
        F, L = np.array(first.chains[0], dtype=float), np.array(last.chains[0], dtype=float)
        if np.hypot(*(F[0] - L[-1])) + np.hypot(*(F[-1] - L[0])) < np.hypot(*(F[0] - L[0])) + np.hypot(*(F[-1] - L[-1])):
            L = L[::-1]                                        # the last line the same way as the first
        actual = shoelace(np.concatenate([F, L[::-1]]))
        ideal = float(np.median(W)) * (octile(F[0], F[-1]) + octile(L[0], L[-1])) / 2
        row["area"] = {"actual": _r(actual), "ideal": _r(ideal)}
        row["area_ratio"] = _r(actual / ideal) if ideal > 0 else None
    return row


def area_polys(board, layer):
    """The rule areas of the board on `layer` as polygons: Board.areas (named, no track or via keep-out) without the
    pour keep-outs (no zone fills: finishing's FIN_* over serpentines, place's no_pour), which are no area the rules
    work in and would hide the serpentines from the gap."""
    out = []
    for a in board.areas.values():
        if layer in a["layers"] and not a.get("no_fill"):
            out += a.get("polys") or [[(a["rect"][0], a["rect"][1]), (a["rect"][2], a["rect"][1]), (a["rect"][2], a["rect"][3]), (a["rect"][0], a["rect"][3])]]
    return out


def _layer(board, layer):
    if layer in board.cu:
        return layer
    for L, k in board.cu.items():
        if k == layer:
            return L
    raise ValueError("no copper layer %r on the board (%s)" % (layer, ", ".join("%s = %s" % kv for kv in board.cu.items())))


def _board(board):
    if not isinstance(board, str):
        return board
    from Tools.KiCadDesignTools.core import config
    from .board import Board
    cfg = config.find(board)
    return Board(board, cfg.origin if cfg is not None else (0.0, 0.0))


def band_metrics(board, layer, nets):
    """The band `nets` (in order) on `layer` (L1 .. Ln or the KiCad name) of `board` (a busroute Board, or a board
    file: its folder's [board] origin, else the file's coordinates). -> dict (module docstring) or None (one line)."""
    board = _board(board)
    L = _layer(board, layer)
    tracks = [t for t in board.tracks if not t[5]]
    row = measure(pieces_on(tracks, board.arc_items, L), nets, area_polys(board, L))
    if row is not None:
        row["layer"] = L
    return row


def bands_of(job):
    """[(name, layer, nets)] of the routes file's bundles; the same nets in the same order on one layer: one band."""
    out = {}
    for bus in job.buses:
        for b in bus.bundles:
            k = (b.layer, tuple(b.nets))
            out.setdefault(k, []).append(b.name)
    return [("+".join(names), lay, list(nets)) for (lay, nets), names in out.items()]


def rows(bands, tracks, arcs, board):
    """One row per band of two lines or more: bands [(name, layer, nets)], tracks [(net, layer, a, b, ...)], arcs
    [(net, layer, start, mid, end, ...)] in the board's local mm; the rule areas from `board` (a busroute Board)."""
    out = []
    for name, lay, nets in bands:
        r = measure(pieces_on(tracks, arcs, lay), nets, area_polys(board, lay))
        if r is not None:
            out.append(dict(band=name, layer=lay, **r))
    return out


def _f(v, fmt="%.3f"):
    return "—" if v is None else fmt % v


def table(rs):
    """Text lines of the rows (metrics.table, the command)."""
    if not rs:
        return []
    o = ["%-32s %-3s %4s  %-23s %8s  %8s  %10s  %6s" % ("线带", "层", "线数", "线距 最小 / 中位 / 最大", "线距波动", "宽度中位", "宽度一致性", "面积比")]
    for r in rs:
        o.append("  %-30s %-3s %4d  %s / %s / %s  %8s  %8s  %10s  %6s" % (
            r["band"], r["layer"], r["lines"], _f(r["gap"]["min"]), _f(r["gap"]["median"]), _f(r["gap"]["max"]),
            _f(r["gap_variation"]), _f(r["width"]["median"]), _f(r["width_consistency"]), _f(r["area_ratio"])))
        for n in r["notes"]:
            o.append("      %s" % n)
    return o


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board")
    ap.add_argument("--band", action="append", default=[], help="NAME:LAYER:NET1,NET2,...")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if not a.band:
        ap.error("give at least one --band NAME:LAYER:NET1,NET2,...")
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    board = _board(a.board)
    rs = []
    for spec in a.band:
        parts = spec.split(":")
        if len(parts) != 3:
            ap.error("--band %r: NAME:LAYER:NET1,NET2,..." % spec)
        name, lay, nets = parts
        r = band_metrics(board, lay, [n for n in nets.split(",") if n])
        if r is not None:
            rs.append(dict(band=name, **r))
        else:
            print("%s: one line, no row" % name)
    print("\n".join(table(rs)))
    if a.json:
        json.dump(rs, open(a.json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
