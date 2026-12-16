"""BGA fan-out, the outlines of the supplies' blocks (issue 223): the shapes of one net's [[bga.<ref>.block]] entries on
one layer (rectangles, rectilinear polygons, polygons with holes) as one polygon per connected piece, the way copper is
drawn here (docs/shape/power-copper.md PWR-3: one region, one outline, edges at 0 / 45 / 90 degrees). Pure Python (no
shapely, no numpy: KiCad's own python runs the draw step and the fan-out check).

A piece is {"outline": [(x, y), ...], "holes": [[(x, y), ...], ...]} (BGA-centre mm). `pieces(shapes)` is the exact
union of the shapes on the tool's grid (GRID: the four decimals the products write); shapes that overlap or touch along
an edge become one piece, pieces that do not touch stay apart, a region the union encloses is a hole of its piece.

Outline quality (the union of rectilinear shapes; a shape with 45 degree edges is kept as it is when it touches no
other, and refused when it does):
  - only 0 / 90 degree edges, collinear points removed, vertices on the grid, no zero-length edge;
  - no self-touching vertex: where two parts of the net meet at a corner only (two pieces, or a piece and its own
    hole), a square of BRIDGE x the minimum width is added in one of the two empty quadrants at that corner (one minimum
    width would leave a passage of exactly the minimum width, which the zone fill can lose); when both quadrants would
    reach into an obstacle (another net's block on the layer), a square of the minimum width is cut from one of the two
    parts instead, so that they stand apart;
  - an edge shorter than the minimum width between two perpendicular edges is closed: a step (one corner concave, one
    convex) by filling the strip beside it outward (along the edge at its concave corner), or, when that strip would
    reach into an obstacle, by cutting the strip on the other side; a notch (both corners concave) by filling it
    outward (left as it is when that is blocked); a tab (both corners convex) by cutting it.
Every change is reported (`notes`). The minimum width is the zone's (MIN_WIDTH, what planning.fanout.draw writes).
Keep-outs on the board are not known here; the obstacles are the caller's (the other nets' blocks on the layer).
"""
import bisect, math

GRID = 1e-4           # mm: the tool's grid (the products' four decimals)
Q = 10000             # grid units per mm
MIN_WIDTH = 0.25      # mm: the zone's minimum width as planning.fanout.draw writes it (KiCad's default for a new zone, K23)
BRIDGE = 2.0          # a corner where two parts meet: a square of this many minimum widths joins them
ROUNDS = 200          # closing rounds at most (each closes one place)


class OutlineError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------------- input
def _q(v):
    return int(round(float(v) * Q))


def _mm(v):
    return round(v / Q, 4) + 0.0


def as_piece(shape):
    """A piece from a piece, a polygon [(x, y), ...] or a rectangle [x0, y0, x1, y1]."""
    if isinstance(shape, dict):
        return {"outline": [tuple(map(float, p)) for p in shape["outline"]],
                "holes": [[tuple(map(float, p)) for p in h] for h in shape.get("holes", [])]}
    if len(shape) == 4 and not isinstance(shape[0], (list, tuple)):
        x0, y0, x1, y1 = (float(v) for v in shape)
        x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return {"outline": [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "holes": []}
    return {"outline": [tuple(map(float, p)) for p in shape], "holes": []}


def rings(piece):
    """The outline and the holes of a piece."""
    return [piece["outline"]] + list(piece.get("holes", []))


def _clean(ring):
    """A ring of grid points without repeats, zero-length edges and collinear points."""
    pts = []
    for p in ring:
        if not pts or p != pts[-1]:
            pts.append(p)
    while len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    changed = True
    while changed and len(pts) >= 3:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) == 0:
                del pts[i]
                changed = True
                break
    return pts


def _qring(ring):
    return _clean([(_q(x), _q(y)) for x, y in ring])


def _rectilinear(r):
    return all(a[0] == b[0] or a[1] == b[1] for a, b in zip(r, r[1:] + r[:1]))


def _angle_ok(r):
    return all(a[0] == b[0] or a[1] == b[1] or abs(b[0] - a[0]) == abs(b[1] - a[1]) for a, b in zip(r, r[1:] + r[:1]))


def area2(r):
    """Twice the signed area of a ring (positive: counter-clockwise with y up)."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))


def area(piece):
    """mm2 of a piece (its holes taken out)."""
    return abs(area2(piece["outline"])) / 2 - sum(abs(area2(h)) / 2 for h in piece.get("holes", []))


# ---------------------------------------------------------------------------------------------------- the union
class _Grid:
    """The union on the grid of the shapes' own coordinates: cells (i, j) between xs[i]..xs[i + 1], ys[j]..ys[j + 1]."""

    def __init__(self, adds, subs):
        xs, ys = set(), set()
        for r in [r for pc in adds for r in pc] + list(subs):
            for x, y in r:
                xs.add(x)
                ys.add(y)
        self.xs, self.ys = sorted(xs), sorted(ys)
        nx, ny = len(self.xs) - 1, len(self.ys) - 1
        self.nx, self.ny = nx, ny
        self.on = set()
        for pc in adds:
            self.on |= self._cells(pc)
        for r in subs:
            self.on -= self._cells([r])

    def _cells(self, prings):
        """The cells inside a piece (its rings even-odd), by rows: each row's crossings of the rings' vertical edges."""
        out = set()
        xs = self.xs
        for j in range(self.ny):
            cy2 = self.ys[j] + self.ys[j + 1]                    # twice the row's centre: never on a vertex
            cut = []
            for r in prings:
                for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
                    if x1 == x2 and (2 * y1 > cy2) != (2 * y2 > cy2):
                        cut.append(x1)
            cut.sort()
            for a, b in zip(cut[0::2], cut[1::2]):
                i0, i1 = bisect.bisect_left(xs, a), bisect.bisect_left(xs, b)
                for i in range(i0, i1):
                    out.add((i, j))
        return out

    def get(self, i, j):
        return (i, j) in self.on

    def pinch(self):
        """The first grid point where two cells of the union meet at a corner only (rows first), else None."""
        for j in range(1, self.ny):
            for i in range(1, self.nx):
                a, b, c, d = self.get(i - 1, j - 1), self.get(i, j - 1), self.get(i - 1, j), self.get(i, j)
                if (a and d and not b and not c) or (b and c and not a and not d):
                    return (self.xs[i], self.ys[j]), (a and d)
        return None

    def trace(self):
        """The boundary as rings, the inside on the left (outlines counter-clockwise with y up, holes clockwise)."""
        xs, ys = self.xs, self.ys
        nxt = {}
        for (i, j) in self.on:
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            if (i, j - 1) not in self.on:
                nxt.setdefault((x0, y0), []).append((x1, y0))
            if (i + 1, j) not in self.on:
                nxt.setdefault((x1, y0), []).append((x1, y1))
            if (i, j + 1) not in self.on:
                nxt.setdefault((x1, y1), []).append((x0, y1))
            if (i - 1, j) not in self.on:
                nxt.setdefault((x0, y1), []).append((x0, y0))
        out = []
        while nxt:
            start = min(nxt)
            ring, p = [start], start
            while True:
                q = nxt[p].pop()
                if not nxt[p]:
                    del nxt[p]
                if q == start:
                    break
                ring.append(q)
                p = q
                if p not in nxt:
                    raise OutlineError("open boundary at %s" % (p,))
            out.append(_clean(ring))
        return out


def _rect_ring(x0, y0, x1, y1):
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _in_ring(p, r):
    """p (grid units, may be a half unit) inside ring r (ray casting; p never on an edge here)."""
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _seg_hits_open_rect(a, b, R):
    """The segment a-b passes through the open rectangle R (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = R
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q <= 0:
                return False
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
    return t1 - t0 > 1e-12


def _hits(R, obstacles):
    """The open rectangle R (grid units) meets the inside of an obstacle piece (its rings, grid units)."""
    x0, y0, x1, y1 = R
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    for rs in obstacles:
        bx = (min(p[0] for p in rs[0]), min(p[1] for p in rs[0]), max(p[0] for p in rs[0]), max(p[1] for p in rs[0]))
        if bx[2] <= x0 or bx[0] >= x1 or bx[3] <= y0 or bx[1] >= y1:
            continue
        if sum(1 for r in rs if _in_ring(c, r)) % 2:
            return True
        for r in rs:
            for a, b in zip(r, r[1:] + r[:1]):
                if x0 < a[0] < x1 and y0 < a[1] < y1:
                    return True
                if _seg_hits_open_rect(a, b, R):
                    return True
    return False


def _short(rings_, w):
    """The first edge shorter than w between two perpendicular edges: (kind, edge a, edge b, rectangle out, rectangle
    in) with the rectangles (grid units) that close it outward and inward (None where there is none)."""
    for r in rings_:
        n = len(r)
        if n < 4:
            continue
        for k in range(n):
            a, b = r[k], r[(k + 1) % n]
            L = abs(b[0] - a[0]) + abs(b[1] - a[1])
            if L >= w:
                continue
            p, q = r[k - 1], r[(k + 2) % n]
            d0 = (a[0] - p[0], a[1] - p[1])
            d1 = (b[0] - a[0], b[1] - a[1])
            d2 = (q[0] - b[0], q[1] - b[1])
            t0 = d0[0] * d1[1] - d0[1] * d1[0]              # > 0: a left turn (convex, the inside on the left)
            t1 = d1[0] * d2[1] - d1[1] * d2[0]
            if t0 == 0 or t1 == 0:
                continue
            l0 = abs(d0[0]) + abs(d0[1])
            l2 = abs(d2[0]) + abs(d2[1])
            u = (d1[0] // L, d1[1] // L)
            right = (u[1], -u[0])                           # the outside of the edge
            left = (-u[1], u[0])

            def strip(nrm, depth):
                e = (a[0] + nrm[0] * depth, a[1] + nrm[1] * depth)
                f = (b[0] + nrm[0] * depth, b[1] + nrm[1] * depth)
                xs_ = [a[0], b[0], e[0], f[0]]
                ys_ = [a[1], b[1], e[1], f[1]]
                return (min(xs_), min(ys_), max(xs_), max(ys_))

            if t0 < 0 and t1 < 0:
                return "notch", a, b, strip(right, min(l0, l2)), None
            if t0 > 0 and t1 > 0:
                return "tab", a, b, None, strip(left, min(l0, l2))
            if t0 < 0:                                      # concave at a, convex at b
                return "step", a, b, strip(right, l0), strip(left, l2)
            return "step", a, b, strip(right, l2), strip(left, l0)
    return None


def _assemble(rs):
    """Rings -> pieces (grid units): each hole to the smallest outline round it."""
    outs = [r for r in rs if area2(r) > 0]
    holes = [r for r in rs if area2(r) < 0]
    pcs = [{"outline": r, "holes": []} for r in outs]
    for h in holes:
        a, b = h[0], h[1]
        m = ((a[0] + b[0]) / 2 + (b[1] - a[1]) * 1e-3, (a[1] + b[1]) / 2 - (b[0] - a[0]) * 1e-3)   # just outside the hole
        cand = [pc for pc in pcs if _in_ring(m, pc["outline"])]
        if not cand:
            raise OutlineError("a hole with no outline round it")
        min(cand, key=lambda pc: area2(pc["outline"]))["holes"].append(h)
    return pcs


def _start(r):
    """The ring turned to start at its least (y, x) vertex."""
    k = min(range(len(r)), key=lambda i: (r[i][1], r[i][0]))
    return r[k:] + r[:k]


def pieces(shapes, obstacles=(), min_width=MIN_WIDTH):
    """The union of `shapes` (pieces, polygons, rectangles; BGA-centre mm) -> (pieces sorted by their least (y, x),
    notes [{"kind": bridge / separate / step / notch / tab / notch_open, "at": [x, y], "area": mm2 added (+) or taken (-),
    "way": out / in}]). `obstacles`: shapes (of other nets) no closing may reach into. Raises OutlineError for a shape
    with an edge at another angle than 0 / 45 / 90 degrees, or with 45 degree edges that touches another shape."""
    w = _q(min_width)
    rect, diag = [], []
    for s in shapes:
        pc = as_piece(s)
        rs = [_qring(r) for r in rings(pc)]
        rs = [r for r in rs if len(r) >= 3]
        if not rs:
            continue
        for r in rs:
            if not _angle_ok(r):
                raise OutlineError("a block shape with an edge at another angle than 0, 45 or 90 degrees (%s)" % (
                    [(_mm(x), _mm(y)) for x, y in r[:4]],))
        (rect if all(_rectilinear(r) for r in rs) else diag).append(rs)
    obst = []
    for s in obstacles:
        rs = [_qring(r) for r in rings(as_piece(s))]
        rs = [r for r in rs if len(r) >= 3]
        if rs:
            obst.append(rs)
    notes = []
    out = []
    if rect:
        adds, subs = list(rect), []
        for _ in range(ROUNDS):
            G = _Grid(adds, subs)
            pin = G.pinch()
            if pin is not None:
                (X, Y), ad = pin
                s = int(round(BRIDGE * w))
                quads = [(X, Y - s, X + s, Y), (X - s, Y, X, Y + s)] if ad else [(X - s, Y - s, X, Y), (X, Y, X + s, Y + s)]
                ok = [R for R in quads if not _hits(R, obst)]
                if ok:
                    adds.append([_rect_ring(*ok[0])])
                    notes.append({"kind": "bridge", "at": [_mm(X), _mm(Y)], "area": round(s * s / Q / Q, 4), "way": "out"})
                else:
                    cut = (X - w, Y - w, X, Y) if ad else (X, Y - w, X + w, Y)
                    subs.append(_rect_ring(*cut))
                    notes.append({"kind": "separate", "at": [_mm(X), _mm(Y)], "area": -round(w * w / Q / Q, 4), "way": "in"})
                continue
            rs = G.trace()
            sh = _short(rs, w)
            if sh is None:
                break
            kind, a, b, R_out, R_in = sh
            at = [_mm((a[0] + b[0]) / 2), _mm((a[1] + b[1]) / 2)]
            if R_out is not None and not _hits(R_out, obst):
                adds.append([_rect_ring(*R_out)])
                notes.append({"kind": kind, "at": at, "area": round((R_out[2] - R_out[0]) * (R_out[3] - R_out[1]) / Q / Q, 4), "way": "out"})
            elif R_in is not None:
                subs.append(_rect_ring(*R_in))
                notes.append({"kind": kind, "at": at, "area": -round((R_in[2] - R_in[0]) * (R_in[3] - R_in[1]) / Q / Q, 4), "way": "in"})
            else:
                notes.append({"kind": "notch_open", "at": at, "area": 0.0, "way": "none"})
                break
        else:
            raise OutlineError("the block's outline did not settle in %d rounds" % ROUNDS)
        out = _assemble(rs)
    for rs in diag:                                          # a shape with 45 degree edges: alone, as it is
        for o in out + [{"outline": r[0], "holes": r[1:]} for r in diag if r is not rs]:
            if _touch(rs, rings(o)):
                raise OutlineError("a block shape with 45 degree edges overlaps or touches another of its net on the layer "
                                   "(%s): write their union as one shape" % ([(_mm(x), _mm(y)) for x, y in rs[0][:4]],))
        out.append({"outline": rs[0], "holes": rs[1:]})
    return _finish(out), notes


def _finish(out):
    """Pieces (grid units) -> pieces in mm, outlines counter-clockwise and holes clockwise, each ring from its least
    (y, x) vertex, sorted by that vertex."""
    res = []
    for pc in out:
        o = _start(pc["outline"] if area2(pc["outline"]) > 0 else pc["outline"][::-1])
        hs = sorted((_start(h if area2(h) < 0 else h[::-1]) for h in pc["holes"]), key=lambda h: (h[0][1], h[0][0]))
        res.append({"outline": [(_mm(x), _mm(y)) for x, y in o], "holes": [[(_mm(x), _mm(y)) for x, y in h] for h in hs]})
    res.sort(key=lambda pc: (pc["outline"][0][1], pc["outline"][0][0]))
    return res


def _touch(ra, rb):
    """Two pieces (rings, grid units) overlap or touch."""
    for r in ra:
        for s in rb:
            for a, b in zip(r, r[1:] + r[:1]):
                for c, d in zip(s, s[1:] + s[:1]):
                    if seg_seg(a, b, c, d) == 0:
                        return True
    pa, pb = ra[0][0], rb[0][0]
    return (sum(1 for r in rb if _in_ring(pa, r)) % 2 == 1) or (sum(1 for r in ra if _in_ring(pb, r)) % 2 == 1)


# ---------------------------------------------------------------------------------------------------- measuring
def seg_pt(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d):
    """The distance between two segments (0 where they cross or touch)."""
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(seg_pt(a, c, d), seg_pt(b, c, d), seg_pt(c, a, b), seg_pt(d, a, b))


def _in_poly(p, poly):
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def edges(piece):
    return [(a, b) for r in rings(piece) for a, b in zip(r, r[1:] + r[:1])]


def contains(piece, p, tol=1e-7):
    """p inside the piece (not in a hole) or within tol of one of its edges."""
    if any(seg_pt(p, a, b) <= tol for a, b in edges(piece)):
        return True
    return _in_poly(p, piece["outline"]) and not any(_in_poly(p, h) for h in piece.get("holes", []))


def poly_dist(poly, piece):
    """The distance between a polygon (filled) and a piece (0 when they meet)."""
    d = min(seg_seg(p, q, a, b) for p, q in zip(poly, poly[1:] + poly[:1]) for a, b in edges(piece))
    if d <= 0:
        return 0.0
    if any(contains(piece, p, 0.0) for p in poly) or any(_in_poly(p, poly) for p in piece["outline"]):
        return 0.0
    return d


def seg_dist(piece, a, b):
    """The distance between a piece and the segment a-b (0 when it reaches in)."""
    if contains(piece, a, 0.0) or contains(piece, b, 0.0):
        return 0.0
    return min(seg_seg(a, b, p, q) for p, q in edges(piece))


def of_record(pb, others=()):
    """A pad block of a product ({"pieces": [...]}, or an older product's {"polys": [...]}, merged here with the other
    blocks of the layer `others` as obstacles) -> pieces."""
    if "pieces" in pb:
        return [as_piece(pc) for pc in pb["pieces"]]
    return pieces(pb["polys"], [s for o in others for s in (o.get("pieces") or o.get("polys") or [])])[0]


def of_records(pbs):
    """{net: pieces} of a product's pad blocks (one layer)."""
    return {pb["net"]: of_record(pb, [o for o in pbs if o["net"] != pb["net"] and o["layer"] == pb["layer"]]) for pb in pbs}


def as_json(pc):
    """A piece as the products write it ({"outline"}, "holes" only when there are)."""
    out = {"outline": [[float(x), float(y)] for x, y in pc["outline"]]}
    if pc.get("holes"):
        out["holes"] = [[[float(x), float(y)] for x, y in h] for h in pc["holes"]]
    return out
