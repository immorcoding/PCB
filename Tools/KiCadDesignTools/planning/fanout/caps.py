"""Back-side capacitors of a BGA (issue 76): where each capacitor of a [[bga.<ref>.cap]] entry may stand, as pure
geometry (plain Python, no solver). model.py `place` chooses among these candidates together with the supply and
ground vias; the chosen ones are then fixed for the signals (the main model and the paths).

A capacitor's two pads: the rail pad (its supply) and the ground pad (data.py _cap_parts). It stands on the side
opposite the balls (B.cap_layer), turned by one of [caps] angles or that + 180 (both polarities). Its rail pad is
aligned with a via site a ball of its rail may use (the four corners of the ball, an outward site of issue 161; with
`balls` only those balls' sites) in one of three ways:
  in      the via's centre at the pad's centre ([caps] in_pad; tried only where the via's copper lies inside the pad:
          not on a 0201's 0.25 x 0.30 pad with a 0.30 via, whose rail pad touches its via instead)
  touch   the via's copper overlaps the pad's edge by OVERLAP (centre on one of the pad's two axes, outside it)
  stub    a straight track from the pad's centre in one of 8 directions to the via, its part outside the pad 0.1,
          0.2 .. [caps] stub_max long (and the via clear of the pad), at most `within` when the entry gives one
That fixes the capacitor; its ground pad must then reach a site a ground ball may use: in (the via's centre inside
the pad, [caps] in_pad; the official boards' sense, K156), touch (the via's copper over a straight part of the pad's edge) or stub (a track from the pad's centre to
the via, straight or with one 45 degree bend, its part outside the pad at most stub_max, no piece shorter than the rule
values' min_seg). The two best ground ways
(in, touch, stub; shorter first) of each position are kept. A stub is [caps] stub_width wide; where that does not keep
the clearance to the other pad, the rule area's narrowest track (the report lists it).

Per candidate:
  forbid  {via site: the nets it may hold}: a via whose copper (or hole) would come nearer a pad or a stub than the
          rule area's clearance (hole to copper) holds that pad's (stub's) net or nothing; a site whose centre lies in
          the courtyard holds one of the capacitor's two nets or nothing (an empty set: no via at all)
  edges   the lattice edges of B.cap_layer (the strips the model counts on that layer) a track can no longer take: the
          edge's centre line plus the farthest a lane of its strip may stand from it (half a pitch less half a track
          and half a clearance) nearer than the clearance and half a track to a pad or stub, or to the courtyard
  cells   the squares of a grid of a quarter pitch that the courtyard (and every stub) meets: no two capacitors' on
          one square, none on a square of another part's courtyard on that side (B.cap_fixed)
  cost    [cost] cap_ring when a pad or the body between them reaches into the outermost [caps] signal_rings rings,
          cap_stub per mm of stub, cap_far per mm from the capacitor's centre to the nearest ball of its rail (of
          `balls` when given)
A candidate that meets something fixed (a site closed for the rail or ground net, a via site of a pinned signal ball
that it would close, another part's courtyard) is not kept. Capacitors of one entry, footprint and pair of nets are
one type: one candidate list, the model places up to that many of it (no symmetric copies).

Issue 186: the turns are data.cap_angles (per package with a [caps] angles table); [cost] cap_diag is added to a
candidate turned by 45 degrees; the pruning is [caps] prune (0: keep all); an entry with signal = true whose rail is on
signal balls of the BGA stands on those balls' via sites (the candidate carries "signal": the main model then makes
that ball leave by that site).

Issue 216: [caps] gap may be a table per package (data.gap_of: each part's squares reach its own gap less half the
smallest, so two parts' squares keep the larger of their two gaps); with [caps] pair, `pairs` lists the candidates of
two parts that may share one ground via although their squares meet (the placing model lets them).

Issue 229, [caps] part_gap: the parts apart exactly instead of the squares. Each candidate carries its footprint's own
courtyard ("crt", "crt_box") and its region as closed boxes ("xb", _xboxes: the courtyard grown by CRT_MIN / 2, a pad by
part_gap / 2 where that reaches beyond it, each stub piece by half the clearance); two clash when a box of one meets one
of the other (`clash`), and `reindex` gives every candidate its `cells`: the rows (cliques) at the corners where two
boxes meet, which cover every clash and nothing else. An 0603 pad may stand over two or four via sites of its net
("covers"); with pair = true and per_via rail >= 2, `pairs` offers two parts on one rail via too; the stubs into a
shared via at least SHARE_ANGLE apart; the stub as wide as the pad's narrow side when stub_width is not written; [caps]
far weighs cap_far per package; a yielding block of several pieces is judged piece by piece (YieldBlock).
"""
import collections, heapq, math, time

from Tools.KiCadDesignTools.planning.fanout import data

OVERLAP = 0.05        # mm: a via that touches a pad overlaps its edge this much
IN_MARGIN = 0.01      # mm: a via counts as in the pad with its centre this far inside the edge (on the edge: touch)
STEP = 0.1            # mm: the stub lengths tried, stub_max included
BLK = (-99, -99)      # issue 196 part 2: the "rail site" of a candidate whose supply pad stands on its pad block
# issue 186: the pruning is fan.toml [caps] prune (pair = 2 candidates kept per (type, rail site, ground site), rail = 6
# per (type, rail site), ground = 2 ground ways per position; 0 keeps all), the issue-76 numbers its default
DIRS = [(1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (-1.0, 1.0), (-1.0, 0.0), (-1.0, -1.0), (0.0, -1.0), (1.0, -1.0)]
DIRS = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in DIRS]
RANK = {"in": 0, "touch": 1, "stub": 2}
EPS = 1e-9
CRT_MIN = 0.001       # issue 229: mm, two courtyards at least this far apart (KiCad's DRC calls touching ones overlapping)
SHARE_ANGLE = 135.0   # issue 229: degrees, two stubs into one shared via at least this far apart (DRC corner_angle 134)


# ---------------------------------------------------------------------------------------------------- geometry
def rot(theta, x, y):
    """KiCad's turn by theta degrees (counter-clockwise seen from the top, y down)."""
    a = math.radians(theta)
    c, s = math.cos(a), math.sin(a)
    return (x * c + y * s, -x * s + y * c)


def place_vec(theta, back, x, y):
    """A vector of a footprint's own frame on the board (data.part_xy without the position)."""
    return rot(theta, x, -y if back else y)


def seg_pt(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d):
    """The distance between two segments (0 when they cross)."""
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(seg_pt(a, c, d), seg_pt(b, c, d), seg_pt(c, a, b), seg_pt(d, a, b))


def in_poly(p, poly):
    hit = False
    x, y = p
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def poly_seg(poly, a, b):
    """The distance between a polygon (filled) and a segment."""
    if in_poly(a, poly) or in_poly(b, poly):
        return 0.0
    return min(seg_seg(a, b, p, q) for p, q in zip(poly, poly[1:] + poly[:1]))


class Box:
    """An oriented rectangle: centre c, unit axes u and v, half sizes hu (along u) and hv; corner radius rr."""
    __slots__ = ("c", "u", "v", "hu", "hv", "rr")

    def __init__(self, c, u, v, hu, hv, rr=0.0):
        self.c, self.u, self.v, self.hu, self.hv, self.rr = tuple(c), tuple(u), tuple(v), hu, hv, rr

    def moved(self, d):
        return Box((self.c[0] + d[0], self.c[1] + d[1]), self.u, self.v, self.hu, self.hv, self.rr)

    def local(self, p):
        dx, dy = p[0] - self.c[0], p[1] - self.c[1]
        return dx * self.u[0] + dy * self.u[1], dx * self.v[0] + dy * self.v[1]

    def dist(self, p):
        lu, lv = self.local(p)
        return math.hypot(max(abs(lu) - self.hu, 0.0), max(abs(lv) - self.hv, 0.0))

    def inside(self, p, m=0.0):
        lu, lv = self.local(p)
        return abs(lu) <= self.hu + m and abs(lv) <= self.hv + m

    def corners(self):
        u, v, c = self.u, self.v, self.c
        return [(c[0] + a * self.hu * u[0] + b * self.hv * v[0], c[1] + a * self.hu * u[1] + b * self.hv * v[1])
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    def seg_dist(self, a, b):
        """Distance from the segment ab to the rectangle (0 when they meet)."""
        la, lb = self.local(a), self.local(b)
        t0, t1 = 0.0, 1.0
        dx, dy = lb[0] - la[0], lb[1] - la[1]
        ok = True
        for p_, q_ in ((-dx, la[0] + self.hu), (dx, self.hu - la[0]), (-dy, la[1] + self.hv), (dy, self.hv - la[1])):
            if p_ == 0:
                if q_ < 0:
                    ok = False
                    break
            else:
                t = q_ / p_
                if p_ < 0:
                    t0 = max(t0, t)
                else:
                    t1 = min(t1, t)
        if ok and t0 <= t1:
            return 0.0
        # apart: the nearest points are an end of the segment or a corner of the rectangle
        best = min(math.hypot(max(abs(la[0]) - self.hu, 0.0), max(abs(la[1]) - self.hv, 0.0)),
                   math.hypot(max(abs(lb[0]) - self.hu, 0.0), max(abs(lb[1]) - self.hv, 0.0)))
        for cu, cv in ((-self.hu, -self.hv), (self.hu, -self.hv), (self.hu, self.hv), (-self.hu, self.hv)):
            best = min(best, seg_pt((cu, cv), la, lb))
        return best

    def meets(self, o):
        """The two rectangles' insides overlap (separating axes; touching is apart)."""
        dx, dy = o.c[0] - self.c[0], o.c[1] - self.c[1]
        for ax in (self.u, self.v, o.u, o.v):
            ra = self.hu * abs(ax[0] * self.u[0] + ax[1] * self.u[1]) + self.hv * abs(ax[0] * self.v[0] + ax[1] * self.v[1])
            rb = o.hu * abs(ax[0] * o.u[0] + ax[1] * o.u[1]) + o.hv * abs(ax[0] * o.v[0] + ax[1] * o.v[1])
            if abs(dx * ax[0] + dy * ax[1]) >= ra + rb - 1e-9:
                return False
        return True

    def inside_len(self, a, b):
        """The length of the segment ab inside the rectangle."""
        la, lb = self.local(a), self.local(b)
        t0, t1 = 0.0, 1.0
        dx, dy = lb[0] - la[0], lb[1] - la[1]
        for p_, q_ in ((-dx, la[0] + self.hu), (dx, self.hu - la[0]), (-dy, la[1] + self.hv), (dy, self.hv - la[1])):
            if p_ == 0:
                if q_ < 0:
                    return 0.0
            else:
                t = q_ / p_
                if p_ < 0:
                    t0 = max(t0, t)
                else:
                    t1 = min(t1, t)
        return max(0.0, t1 - t0) * math.hypot(b[0] - a[0], b[1] - a[1])

    def exit(self, d):
        """From the centre along the unit direction d: the distance to the edge."""
        du, dv = abs(d[0] * self.u[0] + d[1] * self.u[1]), abs(d[0] * self.v[0] + d[1] * self.v[1])
        return min(self.hu / du if du > EPS else 1e9, self.hv / dv if dv > EPS else 1e9)

    def touch_ok(self, p):
        """p (a via centre outside) faces a straight part of the edge (not a rounded corner)."""
        lu, lv = self.local(p)
        return abs(lu) <= self.hu - self.rr + EPS or abs(lv) <= self.hv - self.rr + EPS


def rect_of(poly):
    """A polygon that is a rectangle (four corners, right angles) as a Box, else None."""
    if len(poly) == 5 and math.hypot(poly[0][0] - poly[4][0], poly[0][1] - poly[4][1]) < 1e-9:
        poly = poly[:4]
    if len(poly) != 4:
        return None
    a, b, c, d = poly
    e1, e2 = (b[0] - a[0], b[1] - a[1]), (d[0] - a[0], d[1] - a[1])
    l1, l2 = math.hypot(*e1), math.hypot(*e2)
    if l1 < EPS or l2 < EPS or abs(e1[0] * e2[0] + e1[1] * e2[1]) > 1e-6 * l1 * l2 \
            or math.hypot(c[0] - (b[0] + e2[0]), c[1] - (b[1] + e2[1])) > 1e-6:
        return None
    return Box(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2), (e1[0] / l1, e1[1] / l1), (e2[0] / l2, e2[1] / l2), l1 / 2, l2 / 2)


def poly_dist(a, b):
    """Issue 186: the distance between two polygons (0 when they meet)."""
    if any(in_poly(p, b) for p in a) or any(in_poly(p, a) for p in b):
        return 0.0
    return min(seg_seg(p, q, r, t) for p, q in zip(a, a[1:] + a[:1]) for r, t in zip(b, b[1:] + b[:1]))


def hull_box(pts):
    """Issue 186: the axis-aligned rectangle round points (four corners)."""
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def path_len(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))


def outside_len(path, box):
    return max(0.0, path_len(path) - sum(box.inside_len(a, b) for a, b in zip(path, path[1:])))


def octo(c, s):
    """The ways from c to s with at most one 45 degree bend: [straight then diagonal, diagonal then straight] (one
    path when the two coincide)."""
    dx, dy = s[0] - c[0], s[1] - c[1]
    m = min(abs(dx), abs(dy))
    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
    if m < EPS or abs(abs(dx) - abs(dy)) < EPS:
        return [[c, s]]
    if abs(dx) > abs(dy):
        st = (sx * (abs(dx) - m), 0.0)
    else:
        st = (0.0, sy * (abs(dy) - m))
    a = (c[0] + st[0], c[1] + st[1])
    b = (c[0] + sx * m, c[1] + sy * m)
    return [[c, a, s], [c, b, s]]


# ---------------------------------------------------------------------------------------------------- the grid
class Grid:
    """The squares (a quarter pitch) over the ball field and two pitches round it, BGA-centre mm."""

    def __init__(self, B, cell=None):
        self.c = cell or min(B.px, B.py) / 4.0
        self.x0 = -(B.ncol / 2.0 + 2) * B.px
        self.y0 = -(B.nrow / 2.0 + 2) * B.py
        self.nx = int(math.ceil(-2 * self.x0 / self.c))
        self.ny = int(math.ceil(-2 * self.y0 / self.c))

    def span(self, x0, y0, x1, y1):
        i0, i1 = int(math.floor((x0 - self.x0) / self.c)), int(math.floor((x1 - self.x0) / self.c))
        j0, j1 = int(math.floor((y0 - self.y0) / self.c)), int(math.floor((y1 - self.y0) / self.c))
        return i0, j0, i1, j1

    def square(self, i, j):
        h = self.c / 2 - 1e-6
        return Box((self.x0 + (i + 0.5) * self.c, self.y0 + (j + 0.5) * self.c), (1.0, 0.0), (0.0, 1.0), h, h)

    def poly_cells(self, poly, box=None):
        """The squares that meet the polygon's inside (box: the same polygon as a Box when it is a rectangle); None
        when it leaves the grid."""
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        i0, j0, i1, j1 = self.span(min(xs), min(ys), max(xs), max(ys))
        if i0 < 0 or j0 < 0 or i1 >= self.nx or j1 >= self.ny:
            return None
        if box is not None:
            return [i * self.ny + j for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if self.square(i, j).meets(box)]
        out = []
        edges = list(zip(poly, poly[1:] + poly[:1]))
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                sq = self.square(i, j)
                if in_poly(sq.c, poly) or any(sq.inside(p) for p in poly) or any(sq.seg_dist(a, b) <= 0.0 for a, b in edges):
                    out.append(i * self.ny + j)
        return out

    def seg_cells(self, a, b, half):
        """The squares a track from a to b of half width `half` meets."""
        i0, j0, i1, j1 = self.span(min(a[0], b[0]) - half, min(a[1], b[1]) - half, max(a[0], b[0]) + half, max(a[1], b[1]) + half)
        if i0 < 0 or j0 < 0 or i1 >= self.nx or j1 >= self.ny:
            return None
        return [i * self.ny + j for i in range(i0, i1 + 1) for j in range(j0, j1 + 1) if self.square(i, j).seg_dist(a, b) < half - 1e-9]


# ---------------------------------------------------------------------------------------------------- issue 229: exact
def box_sep(a, b):
    """Issue 229: how far apart two oriented rectangles stand (the largest gap along their axes; < 0 when they
    overlap, by how much)."""
    best = -1e9
    dx, dy = b.c[0] - a.c[0], b.c[1] - a.c[1]
    for ax in (a.u, a.v, b.u, b.v):
        ra = a.hu * abs(ax[0] * a.u[0] + ax[1] * a.u[1]) + a.hv * abs(ax[0] * a.v[0] + ax[1] * a.v[1])
        rb = b.hu * abs(ax[0] * b.u[0] + ax[1] * b.u[1]) + b.hv * abs(ax[0] * b.v[0] + ax[1] * b.v[1])
        best = max(best, abs(dx * ax[0] + dy * ax[1]) - ra - rb)
    return best


def box_dist(a, b):
    """Issue 229: the distance between two oriented rectangles (0 when they meet)."""
    if box_sep(a, b) < 0:
        return 0.0
    ca, cb = a.corners(), b.corners()
    return min(min(b.seg_dist(p, q) for p, q in zip(ca, ca[1:] + ca[:1])), min(a.seg_dist(p, q) for p, q in zip(cb, cb[1:] + cb[:1])))


STUB_PIECE = 0.2      # issue 229: mm, a diagonal stub's pieces at most this long, each boxed on its own


def _xboxes(rec, g, clr=0.0, via_r=0.0):
    """Issue 229, [caps] part_gap: a candidate's boxes (closed, axis-parallel: x0, y0, x1, y1). Returned: its body: the
    courtyard grown by CRT_MIN / 2 (two courtyards clash when less than CRT_MIN apart: exactly, for parts on the axes)
    and a pad grown by g / 2 where that reaches beyond it (pads at least part_gap apart; the RK footprints' courtyards
    stand 0.15 round the pads, so with part_gap <= 0.30 the courtyards decide); none for a part at 45 degrees (its
    body clashes are judged pair by pair). Set as rec["xc"]: its copper, [(kind, box)]: each pad ("pad") and each piece
    of a stub ("stub", a diagonal one in STUB_PIECE steps), the box round the copper grown by clr / 2, a stub's last
    via_r + clr before its own via left out (inside the via and its keep: other parts' stubs into one via meet there;
    their angle is a row of its own). A stub box meeting another part's copper box is a clash, whatever the nets (a
    stub may still run under another part's body); two pads only through the bodies."""
    copper = []
    r = rec["width"] / 2 + clr / 2
    for k in ("rail", "gnd"):
        ps = rec["boxes"][k].corners()
        copper.append(("pad", (min(p[0] for p in ps) - clr / 2, min(p[1] for p in ps) - clr / 2,
                               max(p[0] for p in ps) + clr / 2, max(p[1] for p in ps) + clr / 2)))
    for k in ("rail", "gnd"):
        path = [tuple(q) for q in (rec[k]["path"] or [])]
        if len(path) < 2:
            continue
        end, cut = path[-1], via_r + clr
        for a, b in zip(path, path[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy)
            if L < EPS:
                continue
            n = 1 if abs(dx) < EPS or abs(dy) < EPS else max(1, int(math.ceil(L / STUB_PIECE - 1e-9)))
            for i in range(n):
                p = (a[0] + dx * i / n, a[1] + dy * i / n)
                q = (a[0] + dx * (i + 1) / n, a[1] + dy * (i + 1) / n)
                dp, dq = math.hypot(p[0] - end[0], p[1] - end[1]), math.hypot(q[0] - end[0], q[1] - end[1])
                if dp <= cut + EPS:
                    continue                                 # wholly inside the via's keep
                if dq < cut:                                 # cut back to the keep's edge
                    t = (dp - cut) / max(dp - dq, EPS)
                    q = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                copper.append(("stub", (min(p[0], q[0]) - r, min(p[1], q[1]) - r, max(p[0], q[0]) + r, max(p[1], q[1]) + r)))
    rnd = lambda bx: tuple(round(v, 6) for v in bx)
    rec["xc"] = [(t, rnd(bx)) for t, bx in copper]
    if rec["theta"] % 90:
        return []
    h = CRT_MIN / 2
    cs = rec["crt_box"].corners()
    crt = (min(p[0] for p in cs) - h, min(p[1] for p in cs) - h, max(p[0] for p in cs) + h, max(p[1] for p in cs) + h)
    out = [crt]
    for k in ("rail", "gnd"):
        ps = rec["boxes"][k].corners()
        pb = (min(p[0] for p in ps) - g / 2, min(p[1] for p in ps) - g / 2, max(p[0] for p in ps) + g / 2, max(p[1] for p in ps) + g / 2)
        if pb[0] < crt[0] - EPS or pb[1] < crt[1] - EPS or pb[2] > crt[2] + EPS or pb[3] > crt[3] + EPS:
            out.append(pb)
    return [rnd(bx) for bx in out]


def _meet(a, b):
    """Issue 229: two closed boxes (x0, y0, x1, y1) meet (touching counts)."""
    return a[0] <= b[2] + 1e-7 and b[0] <= a[2] + 1e-7 and a[1] <= b[3] + 1e-7 and b[1] <= a[3] + 1e-7


def _stub_dir(rec, role):
    """Issue 229: the direction (0..7, 45 degree steps) a candidate's stub of `role` comes into its own via from, None
    without a stub."""
    path = rec[role]["path"]
    if not path or len(path) < 2 or rec[role]["site"] is None:
        return None
    a, b = path[-2], path[-1]
    return int(round(math.degrees(math.atan2(a[1] - b[1], a[0] - b[0])) / 45.0)) % 8


def _bodies_clash(a, b, g):
    """Issue 229: the bodies of two candidates clash: courtyards less than CRT_MIN apart, or pads less than g."""
    if box_sep(a["crt_box"], b["crt_box"]) < CRT_MIN - EPS:
        return True
    return any(box_dist(a["boxes"][x], b["boxes"][y]) < g - 1e-7 for x in ("rail", "gnd") for y in ("rail", "gnd"))


def _angle_clash(a, b):
    """Issue 229: two stubs into one via less than SHARE_ANGLE (here: three neighbouring 45 degree directions) apart."""
    for role in ("rail", "gnd"):
        da, db = a.get("_dir", {}).get(role), b.get("_dir", {}).get(role)
        if da is not None and db is not None and tuple(a[role]["site"]) == tuple(b[role]["site"]) \
                and min((da - db) % 8, (db - da) % 8) <= 2:
            return True
    return False


def clash(a, b, g, clr=None):
    """Issue 229: two candidates may not stand together: their bodies clash (on the axes: a body box of one meets one
    of the other; else `_bodies_clash`), a stub box of one meets a copper box of the other, or their stubs come into
    one via less than SHARE_ANGLE apart."""
    if a.get("xb") and b.get("xb"):
        if any(_meet(p, q) for p in a["xb"] for q in b["xb"]):
            return True
    elif _bodies_clash(a, b, g):
        return True
    for x, y in ((a, b), (b, a)):
        if any(t == "stub" and _meet(p, q) for t, p in x.get("xc", ()) for _, q in y.get("xc", ())):
            return True
    return _angle_clash(a, b)


def _helly_rows(own, stubs=False):
    """Issue 229: clique rows of closed boxes `own` [(candidate, box, tag)]: every two boxes of two candidates that meet
    (with stubs: one of them a stub, tag 1) share the point (larger x0, larger y0); at each such point the candidates
    with a box holding it clash pairwise (bodies), or (stubs) every candidate with a stub box there clashes with every
    other one there and two with only pads there do not: the stubs and each pad-only candidate one row. -> (member
    tuples, points)."""
    import numpy as np
    if not own:
        return [], 0
    K = np.array([k for k, _, _ in own])
    T = np.array([t for _, _, t in own])
    X0, Y0, X1, Y1 = (np.array([bx[i] for _, bx, _ in own]) for i in range(4))
    BK, tol = 0.5, 1e-7
    G0, G1 = np.floor(X0 / BK).astype(int), np.floor(X1 / BK).astype(int)
    H0, H1 = np.floor(Y0 / BK).astype(int), np.floor(Y1 / BK).astype(int)
    grid = collections.defaultdict(list)
    for i in range(len(own)):
        for gx in range(G0[i], G1[i] + 1):
            for gy in range(H0[i], H1[i] + 1):
                grid[gx, gy].append(i)
    chunks = []
    for (gx, gy), ids in grid.items():
        ids = np.array(ids)
        if len(ids) < 2:
            continue
        a, b = np.triu_indices(len(ids), 1)
        a, b = ids[a], ids[b]
        m = (K[a] != K[b]) & (X0[a] <= X1[b] + tol) & (X0[b] <= X1[a] + tol) & (Y0[a] <= Y1[b] + tol) & (Y0[b] <= Y1[a] + tol)
        if stubs:
            m &= (T[a] == 1) | (T[b] == 1)
        px, py = np.maximum(X0[a[m]], X0[b[m]]), np.maximum(Y0[a[m]], Y0[b[m]])
        mine = (np.floor(px / BK).astype(int) == gx) & (np.floor(py / BK).astype(int) == gy)     # each pair's point once
        chunks.append(np.stack([px[mine], py[mine]], 1))
    P_ = np.unique(np.round(np.concatenate(chunks), 6), axis=0) if chunks else np.zeros((0, 2))
    if not len(P_):
        return [], 0
    members = [{} for _ in range(len(P_))]
    PX, PY = P_[:, 0], P_[:, 1]
    cx, cy = np.floor(PX / BK).astype(int), np.floor(PY / BK).astype(int)
    pb = collections.defaultdict(list)
    for i in range(len(P_)):
        pb[int(cx[i]), int(cy[i])].append(i)
    pb = {c: np.array(v) for c, v in pb.items()}
    for i in range(len(own)):
        idx = [pb[c] for c in ((gx, gy) for gx in range(G0[i], G1[i] + 1) for gy in range(H0[i], H1[i] + 1)) if c in pb]
        if not idx:
            continue
        idx = np.concatenate(idx)
        m = (PX[idx] >= X0[i] - tol) & (PX[idx] <= X1[i] + tol) & (PY[idx] >= Y0[i] - tol) & (PY[idx] <= Y1[i] + tol)
        k, t = int(K[i]), int(T[i])
        for j in idx[m].tolist():
            members[j][k] = max(members[j].get(k, 0), t)
    rows = set()
    for m in members:
        if len(m) < 2:
            continue
        if not stubs:
            rows.add(tuple(sorted(m)))
            continue
        st = {k for k, t in m.items() if t == 1}
        pads = sorted(k for k, t in m.items() if t == 0)
        if not st:
            continue
        if len(pads) <= 1:
            rows.add(tuple(sorted(st | set(pads))))
        else:
            for k in pads:
                rows.add(tuple(sorted(st | {k})))
    return [r for r in rows if len(r) > 1], int(len(P_))


def reindex(C):
    """Issue 229, [caps] part_gap: the placing model's rows for the parts apart, as `clash` has it. The candidates are
    the via pairs (a via of the part's supply among the balls it serves x a ground via within reach x the poses: pad on
    the via, over its edge, or beside it on a stub up to stub_max: supply and ground each their own limit), every via a
    ball's fan-out via. Rows: the bodies of parts on the axes as cliques (two closed boxes that meet share the point
    (larger x0, larger y0); at each such point every candidate with a body box holding it); the copper the same way
    with the stubs (_helly_rows); per via and three neighbouring directions the stubs coming into it from those; a
    part at 45 degrees and another whose bodies clash a pair row of its own (C._conf). Rows of the same members once,
    a row inside another one dropped. Each candidate's `cells`: its clique rows. C.index_stats: boxes, points, rows,
    pairs, seconds."""
    import numpy as np
    t0 = time.time()
    own = [(k, bx, 0) for k, r in enumerate(C.cands) for bx in r.get("xb", ())]
    rows, npts = _helly_rows(own)
    ownc = [(k, bx, 1 if t == "stub" else 0) for k, r in enumerate(C.cands) for t, bx in r.get("xc", ())]
    rc, nptc = _helly_rows(ownc, stubs=True)
    rows += rc
    win = collections.defaultdict(list)
    for k, r in enumerate(C.cands):
        for role in ("rail", "gnd"):
            d = r.get("_dir", {}).get(role)
            if d is not None:
                win[role, tuple(r[role]["site"])].append((d, k))
    for key, ds in win.items():
        if len(ds) > 1:
            for i in range(8):
                ks = tuple(sorted({k for d, k in ds if (d - i) % 8 <= 2}))
                if len(ks) > 1:
                    rows.append(ks)
    rows = sorted(set(rows), key=lambda t: (-len(t), t))
    by_el = collections.defaultdict(list)
    kept = []
    for t in rows:                                           # the largest first: a row inside a kept one is dropped
        s = set(t)
        rare = min(t, key=lambda e: len(by_el[e]))
        if any(s <= kept[i][1] for i in by_el[rare]):
            continue
        kept.append((t, s))
        for e in t:
            by_el[e].append(len(kept) - 1)
    for r in C.cands:
        r["cells"] = []
    for i, (t, _) in enumerate(kept):
        for k in t:
            C.cands[k]["cells"].append(i)
    t1 = time.time()
    g = C.part_gap
    n = len(C.cands)                                         # a part at 45 degrees: its body clashes pair by pair
    diag = [k for k, r in enumerate(C.cands) if r["theta"] % 90]
    conf = set()
    if diag:
        bb = np.zeros((n, 4))
        for k, r in enumerate(C.cands):
            cs = r["crt_box"].corners()
            bb[k] = (min(p[0] for p in cs) - g, min(p[1] for p in cs) - g, max(p[0] for p in cs) + g, max(p[1] for p in cs) + g)
        cells = [set(r["cells"]) for r in C.cands]
        for j in diag:
            ks = np.nonzero((bb[:, 0] <= bb[j, 2]) & (bb[:, 2] >= bb[j, 0]) & (bb[:, 1] <= bb[j, 3]) & (bb[:, 3] >= bb[j, 1]))[0]
            for k in ks.tolist():
                if k == j or not cells[j].isdisjoint(cells[k]):
                    continue
                if _bodies_clash(C.cands[j], C.cands[k], g):
                    conf.add((min(j, k), max(j, k)))
    C._conf = conf
    C.index_stats = {"candidates": n, "boxes": len(own) + len(ownc), "points": npts + nptc, "rows": len(kept),
                     "entries": sum(len(t) for t, _ in kept), "pairs": len(conf), "seconds": round(time.time() - t0, 1),
                     "pair_seconds": round(time.time() - t1, 1)}
    C._indexed = n
    return C.index_stats


def lazy_clashes(C, chosen):
    """Issue 229: the clashing pairs among the chosen candidates (exact: `clash`)."""
    g = C.part_gap
    out = []
    ch = sorted(chosen)
    for i, j in enumerate(ch):
        a = C.cands[j]
        for k in ch[i + 1:]:
            b = C.cands[k]
            if abs(a["centre"][0] - b["centre"][0]) > 4.0 or abs(a["centre"][1] - b["centre"][1]) > 4.0:
                continue
            if clash(a, b, g):
                out.append((j, k))
    return out


def lazy_clique(C, j, k, pool, limit=24):
    """Issue 229: a clique round a clashing pair (j, k): the candidates of `pool` near them (their types' first) that
    clash with every member, nearest first, at most `limit`."""
    g = C.part_gap
    mid = ((C.cands[j]["centre"][0] + C.cands[k]["centre"][0]) / 2, (C.cands[j]["centre"][1] + C.cands[k]["centre"][1]) / 2)
    near = sorted((q for q in pool if q not in (j, k) and abs(C.cands[q]["centre"][0] - mid[0]) < 2.0 and abs(C.cands[q]["centre"][1] - mid[1]) < 2.0),
                  key=lambda q: (math.hypot(C.cands[q]["centre"][0] - mid[0], C.cands[q]["centre"][1] - mid[1]), q))
    out = [j, k]
    for q in near:
        if len(out) >= limit:
            break
        if all(clash(C.cands[q], C.cands[m], g) for m in out):
            out.append(q)
    return out


def conflicts(C):
    """Issue 229: the clashes the clique rows do not hold (pairs (j, k), j < k): the placing model's rows of their own."""
    return getattr(C, "_conf", set())


def _fixed_hit(rec, poly, g):
    """Issue 229: a candidate's courtyard or stub copper meets another part's courtyard (B.cap_fixed) on its side."""
    if poly_dist(rec["crt_box"].corners(), poly) < CRT_MIN - EPS:
        return True
    for k in ("rail", "gnd"):
        path = rec[k]["path"] or []
        for a, b in zip(path, path[1:]):
            if poly_seg(poly, tuple(a), tuple(b)) < rec["width"] / 2 - EPS:
                return True
    return False


def _keep_box(C, P, c0, theta, back, org):
    """Issue 232 round 3 ([caps] spacing = "body", the user's decision 2026-12-11): the box a part keeps others out of is
    its body ([caps] body per package, the length along its pads) grown by body_gap / 2 on every side, so two parts'
    boxes apart means their bodies body_gap apart (the official boards keep 0.30; JLCPCB's minimum for chip pairs 0.15 /
    0.18, its guide 0.3); "courtyard": the footprint's own courtyard (round 2). A package without a body entry keeps its
    courtyard."""
    cp = P.caps
    if cp.get("spacing", "body") == "body":
        hit = data.pkg_keys(cp.get("body") or BODY, c0["lib"])
        if hit:
            L, W = (cp.get("body") or BODY)[hit[0]]
            g = cp.get("body_gap", BODY_GAP) / 2.0
            pr, pg = c0["pads"]["rail"]["pos"], c0["pads"]["gnd"]["pos"]
            ax = (pg[0] - pr[0], pg[1] - pr[1])
            n_ = math.hypot(*ax) or 1.0
            ax = (ax[0] / n_, ax[1] / n_)
            u, v = place_vec(theta, back, *ax), place_vec(theta, back, -ax[1], ax[0])
            return Box((org[0], org[1]), u, v, L / 2 + g, W / 2 + g)
    return _crt_box(c0, theta, back, org)


BODY = {"0201": (0.6, 0.3), "0402": (1.0, 0.5), "0603": (1.6, 0.8)}     # round 3: mm, the chip bodies (EIA), [caps] body
BODY_GAP = 0.30       # round 3: mm, two parts' bodies at least this far apart ([caps] body_gap)


def _crt_box(c0, theta, back, org):
    """Issue 229: the part's courtyard (the footprint's, a rectangle in its own frame) turned and placed, as a Box;
    a courtyard that is no rectangle: the rectangle round it in the part's axes."""
    pts = [tuple(q) for q in c0["court"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    c = place_vec(theta, back, cx, cy)
    u, v = place_vec(theta, back, 1.0, 0.0), place_vec(theta, back, 0.0, 1.0)
    return Box((org[0] + c[0], org[1] + c[1]), u, v, (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2)


# ---------------------------------------------------------------------------------------------------- the candidates
class Cands:
    """The candidates of one BGA. types: [{"refs", "rail", "gnd", "entry", "lib", "cands": [index]}]; cands: [dict];
    none: {ref: why there is no candidate at all}; grid: the Grid."""


def _pad_box(pad, theta, back, origin=(0.0, 0.0)):
    """A pad of the footprint's own frame (data.py _cap_parts) turned to theta on its side: Box relative to the
    footprint's position."""
    ox, oy = place_vec(theta, back, *pad["pos"])
    ux, uy = place_vec(theta, back, *rot(pad["angle"], 1.0, 0.0))
    vx, vy = place_vec(theta, back, *rot(pad["angle"], 0.0, 1.0))
    return Box((origin[0] + ox, origin[1] + oy), (ux, uy), (vx, vy), pad["size"][0] / 2, pad["size"][1] / 2,
               min(pad.get("rr", 0.0), pad["size"][0] / 2, pad["size"][1] / 2))


def _r4(p):
    return (round(p[0], 4), round(p[1], 4))


def build(P, B):
    """-> Cands for the capacitors of B (B.cap_parts), or None when it has none."""
    if not B.cap_parts:
        return None
    C = Cands()
    R = B.rules
    cp = P.caps
    via_r, hole_r = R["via"] / 2, R["hole"] / 2
    clr, h2c = R["clearance"], R["hole_clearance"]
    keep = max(via_r + clr, hole_r + h2c)                    # a via's centre to another net's copper edge
    back = B.cap_layer != "L1"
    stub_max = cp["stub_max"]
    stub_g = cp.get("_stub_ground") or stub_max              # issue 229: the ground stub's own limit
    min_seg = float(P.geo_rules.get("min_seg", 0.0))          # a stub's pieces not shorter (DRC's min_segment)
    widths = [cp["stub_width"]] + ([R["track"]] if R["track"] < cp["stub_width"] - EPS else [])
    lane = max(0.0, min(B.px, B.py) / 2 - B.track / 2 - clr / 2)     # the farthest a lane stands from its edge's line
    track_keep = clr + B.track / 2 + lane
    pitch = min(B.px, B.py)
    gap = data.gap_min(cp["gap"])                            # issue 186, third round: pad-copper gap, not courtyards
    G = Grid(B, min(min(B.px, B.py) / 4.0, gap / 2.0) if gap else None)
    C.grid, C.layer, C.keep, C.lane = G, B.cap_layer, keep, lane
    C.part_gap = cp.get("part_gap")                          # issue 229: the exact model (boxes, reindex)
    C.exact = C.part_gap is not None
    C.clr = clr
    C.more_vias = bool(P.caps.get("more_vias"))              # issue 252 (model.cap_fix: a signal part on a more via)
    C.two_step = None                                        # issue 232: with part_gap, the parts in two steps (parts.py)
    if C.exact:
        from Tools.KiCadDesignTools.planning.fanout import parts
        C.two_step = parts.options(P)
        C.grid4 = Grid(B)                                    # the occupancy grid of a quarter pitch (centres on its nodes)
        C.nudge = C.two_step["nudge"] if C.two_step["nudge"] is not None else C.grid4.c / 2
        C.via_r = via_r
        C.crt_margin = float(cp.get("crt_margin", parts.CRT_MARGIN))     # step 2's courtyard margin (a rule value)
        C.track_min = R["track"]                             # a moved stub narrowed down to this at most (parts.geometry)
        C._vcell = {}                                        # (via site, net, window) -> a cell of its own (_make_two)
        seg_k = float(P.geo_rules.get("min_seg_k", data.MIN_SEG_K))     # issue 228 round 4: a piece's shortest
        C.min_piece = lambda w, _k=seg_k: _k * w                             # segment, k x its width
        C.topo = {}                                          # type -> step 1's counts
        if cp.get("_notice"):                                # stub_max read as the reach
            import sys
            print("notice: %s" % cp["_notice"], file=sys.stderr)
    C.per_via = dict(cp["per_via"])                          # issue 220 (round 3): model.cap_fix's touching pads
    # who may hold a via where: the sites a ball of a net may use
    sites_of = collections.defaultdict(lambda: collections.defaultdict(list))   # net -> site -> [balls]
    sig_sites = collections.defaultdict(lambda: collections.defaultdict(list))  # issue 186: the signal balls' sites
    for b in B.balls.values():
        if b.net and b.kind in ("plane", "track", "via"):
            for s in b.sites:
                sites_of[b.net][tuple(s)].append(b.name)
        elif b.net and b.kind == "signal":
            for s in b.sites:
                sig_sites[b.net][tuple(s)].append(b.name)
    pinned = {}                                             # site -> (ball, net) of a pinned signal ball
    for n in B.pins:
        b = B.balls[n]
        if b.kind in ("signal", "low") and b.pin and "site" in b.pin:
            pinned[tuple(b.sites[0])] = (n, b.net)
    all_sites = [(i, j) for i in range(B.ncol + 1) for j in range(B.nrow + 1) if (i, j) not in B.closed] + sorted(B.out_sites) + \
        sorted(B.empty_sites) + sorted(getattr(B, "mid_sites", {}))          # issue 226: a corridor's midpoints too
    site_xy = {s: B.via_xy(s) for s in all_sites}
    # issue 295: the sites a part of a ground = "own" entry may put a via of its own on: every lattice site inside the
    # field's box (rows and columns without balls too), no power channel's, none reserved for another net
    reserved = getattr(B, "reserved", None) or {}
    own_sites = {(i, j) for i in range(1, B.ncol) for j in range(1, B.nrow) if (i, j) in site_xy}
    C.own_sites = own_sites
    by_cell = collections.defaultdict(list)                  # a coarse index of the sites, one pitch per bucket
    for s, (x, y) in site_xy.items():
        by_cell[int(math.floor(x / pitch)), int(math.floor(y / pitch))].append(s)

    def sites_near(x0, y0, x1, y1):
        out = []
        for i in range(int(math.floor(x0 / pitch)), int(math.floor(x1 / pitch)) + 1):
            for j in range(int(math.floor(y0 / pitch)), int(math.floor(y1 / pitch)) + 1):
                for s in by_cell.get((i, j), ()):
                    x, y = site_xy[s]
                    if x0 <= x <= x1 and y0 <= y <= y1:
                        out.append(s)
        return sorted(out)
    edges = []
    if B.cap_layer in B.layers and B.cap_layer != B.pad_layer:
        edges = [(e, B.xy(*e[0]), B.xy(*e[1])) for e in B.edges(B.cap_layer)]
    edge_at = collections.defaultdict(list)
    for e in edges:
        x, y = (e[1][0] + e[2][0]) / 2, (e[1][1] + e[2][1]) / 2
        edge_at[int(math.floor(x / pitch)), int(math.floor(y / pitch))].append(e)
    C._edge_ctx = (edge_at, pitch, track_keep, B.track / 2 + lane)     # issue 232: the edges again at the final places
    C.edges = edges
    C.frozen_by = collections.defaultdict(collections.Counter)      # issue 299: {part type: {the frozen balls in a candidate's way: such candidates}}
    C.frozen_strips = frozen_strips(C, B)
    fixed = set()
    for f in B.cap_fixed:
        cells = G.poly_cells([tuple(p) for p in f["poly"]])
        fixed |= set(cells or [])
    depth = lambda p: min((B.ncol * B.px / 2 - abs(p[0])) / B.px, (B.nrow * B.py / 2 - abs(p[1])) / B.py)
    C.yields = {}                                            # issue 216: the pad blocks with yield = true, rastered
    for net, pb in sorted((getattr(B, "pad_blocks", None) or {}).items()):
        if pb.get("yield"):
            C.yields[net] = YieldBlock(net, pb, [site_xy[s] for s in sorted(sites_of.get(net, {})) if s in site_xy], via_r, clr)
    C.site_xy = site_xy
    C.nogood = set()                                         # issue 220 (B): pairs of candidates that cut a yielding block
    C._ygone = {}                                            # together: (j, k); net -> {candidate: (gone, grown)}
    C._ysite = {}                                            # net -> {site: (gone, grown)} of another net's via there
    C._yown, C._yneck = {}, {}                               # issue 268: net -> {own pad's candidate: [Box]}, [(j, k)];
                                                             # C.nogood then holds triples (j, k, own) too
    C.yield_pairs = {"pairs": 0, "sites": 0, "seconds": 0.0}
    for net, yb in sorted(C.yields.items()):
        C._ygone[net] = {}
        C._ysite[net] = {}
        for q in all_sites:
            g = yb.gone([("disc", site_xy[q], keep - clr)])
            if g is not None:
                C._ysite[net][q] = g

    # the types: capacitors of one entry, footprint, nets and pads
    types = collections.OrderedDict()
    for c in B.cap_parts:
        key = (c["entry"], c["lib"], c["rail"], c["gnd"], repr(c["pads"]["rail"]), repr(c["pads"]["gnd"]), repr(c["court"]))
        if c.get("large"):                                   # issue 252: a large part ([caps] large) a type of its own
            key += ("large",)
        types.setdefault(key, []).append(c)
    C.types, C.cands, C.none = [], [], {}
    C.why = {}                                               # type index -> Counter of what took its positions
    C.guard = {}                                             # type index -> the balls its capacitors guard (`balls`)
    C.sigs = collections.defaultdict(set)                    # issue 186: type -> the candidates it has (widen)

    def make(t_i, members, T, prune):
        """The candidates of one type (appended to C.cands and T["cands"]); prune = (pair, rail, ground), None: all."""
        KEEP, PER_SITE, GROUND_WAYS = prune
        n_start = len(C.cands)
        c0 = members[0]
        why = C.why[t_i]
        own_gap = data.gap_of(cp["gap"], c0["lib"])          # issue 216: per package; two parts the larger apart
        grow = own_gap - gap / 2 if gap else 0.0             # the squares: this much round its body and stubs
        wt = widths
        if cp.get("_stub_pad"):                              # issue 229: the stub as wide as the pad's narrow side
            w0 = min(cp["stub_width"], min(min(c0["pads"][k]["size"]) for k in ("rail", "gnd")))
            wt = [w0] + ([R["track"]] if R["track"] < w0 - EPS else [])
        if C.exact and R.get("track_max") and not any(b.net == c0["rail"] and b.kind in ("plane", "track") for b in B.balls.values()):
            w0 = min(wt[0], R["track_max"])                  # issue 229: a signal net's stub takes the area's width limit
            wt = [w0] + ([R["track"]] if R["track"] < w0 - EPS else [])     # (r1: DRC track_width on DDR_VREFOUT ...)
        far_k = data.far_of(P, c0["lib"])                    # issue 229: cap_far by package (order by package)
        net_sites = sites_of
        if c0.get("signal") and not sites_of.get(c0["rail"]) and sig_sites.get(c0["rail"]):
            net_sites = sig_sites                            # issue 186: on its net's signal balls' vias
            T["signal"] = True
        if not net_sites.get(c0["rail"]):
            kinds = sorted({b.kind for b in B.balls.values() if b.net == c0["rail"]})
            for r in T["refs"]:
                C.none[r] = "%s is on %s balls of %s: capacitors stand on supply, track and via-only balls' vias" % (
                    c0["rail"], "/".join(kinds), B.ref)
            return
        guard = set(c0["balls"]) if c0["balls"] else None
        if guard:
            C.guard[t_i] = sorted(guard)
        rail_sites = {s: ns for s, ns in net_sites[c0["rail"]].items() if guard is None or set(ns) & guard}
        gsites = sites_of.get(c0["gnd"], {})
        if c0.get("own"):                                    # issue 295: any free lattice site too (a via of its own)
            T["own"] = True
            gsites = set(gsites) | {s for s in own_sites if s not in B.closed and reserved.get(s, {c0["gnd"]}) == {c0["gnd"]}}
        rail_xy = [B.xy(B.balls[n].c, B.balls[n].r) for n in sorted(guard or [n for n, b in B.balls.items() if b.net == c0["rail"]])]
        if C.two_step:                                       # issue 232: step 1 (topology), parts.py
            _make_two(C, P, B, t_i, c0, T, wt, far_k, rail_sites, gsites, rail_xy, depth, why, keep, clr, via_r,
                      sites_near, site_xy, pinned, back)
            if c0.get("large") and c0["rail"] in more_nets(B, C):
                _make_large(C, P, B, t_i, c0, T, wt, far_k, rail_sites, gsites, rail_xy, depth, why, keep, clr, via_r,
                            sites_near, site_xy, pinned, back)
            return
        # first every position and ground way with its cost alone (cheap), the best few per key kept; then the full
        # judgement (forbidden sites, clearances), the squares and the edges of the cheapest ones that pass
        heaps = collections.defaultdict(list)                # key -> max-heap of (-cost, n, entry)
        shapes = {}
        seen = set()
        n_push = 0
        diag = P.cost["cap_diag"]                            # issue 186: per capacitor at 45 degrees
        extra = data.cap_diag(P, c0["lib"])                  # issue 220: [caps] diagonal's turns, their own pruning
        for base in data.cap_angles(P, c0["lib"]) + extra:   # issue 186: per package with a table
            for theta in (base, base + 180):
                rp0 = _pad_box(c0["pads"]["rail"], theta, back)
                gp0 = _pad_box(c0["pads"]["gnd"], theta, back)
                court0 = [place_vec(theta, back, *q) for q in c0["court"]]
                shapes[theta] = (rp0, gp0, court0)
                ways = []                                    # (kind, pad centre - via, stub length outside)
                if cp["in_pad"] and via_r <= min(rp0.hu, rp0.hv) + EPS:      # the via's copper inside the pad
                    ways.append(("in", (0.0, 0.0), 0.0, None))
                if cp["in_pad"] and C.exact:                 # issue 229: a pad over 2 or 4 via sites (a bulk part's),
                    own = Box((0.0, 0.0), rp0.u, rp0.v, rp0.hu, rp0.hv)      # its centre between them
                    hx, hy = B.px / 2, B.py / 2
                    for d in ((hx, 0.0), (-hx, 0.0), (0.0, hy), (0.0, -hy), (hx, hy), (-hx, hy), (hx, -hy), (-hx, -hy)):
                        cov = [(0.0, 0.0), (2 * d[0], 0.0), (0.0, 2 * d[1]), (2 * d[0], 2 * d[1])]
                        if all(own.inside((o[0] - d[0], o[1] - d[1]), -IN_MARGIN) for o in cov):
                            ways.append(("in", (round(d[0], 4), round(d[1], 4)), 0.0, None))
                for d, h in ((rp0.u, rp0.hu), ((-rp0.u[0], -rp0.u[1]), rp0.hu), (rp0.v, rp0.hv), ((-rp0.v[0], -rp0.v[1]), rp0.hv)):
                    k = h + via_r - OVERLAP
                    ways.append(("touch", (-d[0] * k, -d[1] * k), 0.0, None))
                for d in DIRS:
                    e = rp0.exit(d)
                    n_ = int(math.floor(stub_max / STEP + 1e-6))
                    for m in range(1, n_ + 1):
                        L = m * STEP
                        if L > c0["within"] + EPS:
                            break
                        k = e + L
                        if d[0] and d[1]:                    # a diagonal stub exactly at 45 degrees on the 0.1 um grid
                            q = round(k / math.sqrt(2.0), 4)
                            ways.append(("stub", (-math.copysign(q, d[0]), -math.copysign(q, d[1])), L, d))
                        else:
                            ways.append(("stub", (round(-d[0] * k, 4), round(-d[1] * k, 4)), L, d))
                for S in sorted(rail_sites):
                    sx, sy = site_xy.get(S, B.via_xy(S))
                    for kind, dp, L, d in ways:
                        pc = (sx + dp[0], sy + dp[1])            # the rail pad's centre
                        org = (pc[0] - rp0.c[0], pc[1] - rp0.c[1])
                        rp, gp = rp0.moved(org), gp0.moved(org)
                        if kind == "stub" and rp.dist((sx, sy)) < via_r - EPS:
                            continue
                        sig = (theta, _r4(org), S)
                        if sig in seen:
                            continue
                        seen.add(sig)
                        if gp.dist((sx, sy)) < keep - EPS:
                            why["its own via too near the other pad"] += 1
                            continue
                        # the ground ways: sites of a ground ball within reach of the ground pad
                        reach = max(gp.hu, gp.hv) + stub_g + via_r
                        gw = []
                        for S2 in sites_near(gp.c[0] - reach, gp.c[1] - reach, gp.c[0] + reach, gp.c[1] + reach):
                            if S2 not in gsites or S2 == S:
                                continue
                            q = site_xy[S2]
                            if rp.dist(q) < keep - EPS:
                                continue
                            d0 = gp.dist(q)
                            if gp.inside(q, -IN_MARGIN):     # the via's centre in the pad: "in" (official boards' sense)
                                if cp["in_pad"]:
                                    gw.append((0, 0.0, S2, "in", None))
                                continue
                            if d0 <= via_r - OVERLAP + EPS:
                                if gp.touch_ok(q):
                                    gw.append((1, 0.0, S2, "touch", None))
                                continue
                            if d0 < via_r - EPS or d0 > stub_g + EPS:      # a stub's outside part is at least d0
                                continue
                            best = None
                            for path in octo(_r4(gp.c), q):
                                if any(math.hypot(b_[0] - a_[0], b_[1] - a_[1]) < min_seg - EPS for a_, b_ in zip(path, path[1:])):
                                    continue                 # a piece below the rule files' shortest segment
                                ol = outside_len(path, gp)
                                if ol <= stub_g + EPS and (best is None or ol < best[0] - EPS):
                                    best = (ol, path)
                            if best is not None:
                                gw.append((2, best[0], S2, "stub", best[1]))
                        if not gw:
                            why["no ground via within reach"] += 1
                            continue
                        gw.sort(key=lambda g: (g[0], g[1], g[2]))
                        base_cost = _cost(P, rp, gp, rail_xy, depth, far_k)
                        if diag and theta % 90:
                            base_cost += diag
                        for rank, glen, S2, gkind, gpath in gw[:GROUND_WAYS]:
                            cost = base_cost + P.cost["cap_stub"] * (L + glen)
                            key = (S, S2, kind) if gap else (S, S2)   # with gap: the stubs kept beside the rest
                            if theta % 180 in extra:             # issue 220: kept beside the straight ones
                                key += ("diag",)
                            h = heaps[key]
                            n_push += 1
                            item = (-round(cost, 6), -n_push, (theta, org, S, kind, L, S2, gkind, gpath, glen, (sx, sy), pc))
                            if KEEP is None or len(h) < KEEP * 4:
                                heapq.heappush(h, item)
                            elif item > h[0]:
                                heapq.heapreplace(h, item)
        blk = (getattr(B, "pad_blocks", None) or {}).get(c0["rail"])
        if blk is not None:                                  # issue 196 part 2: the supply pad on its pad block
            reg, mg = blk["region"], blk["margin"]
            rail_sites[BLK] = []
            reach = max(stub_g, 0.5) + 1.5
            for theta, (rp0, gp0, court0) in sorted(shapes.items()):
                gways = [("in", (0.0, 0.0), 0.0)] if cp["in_pad"] else []
                for d, h in ((gp0.u, gp0.hu), ((-gp0.u[0], -gp0.u[1]), gp0.hu), (gp0.v, gp0.hv), ((-gp0.v[0], -gp0.v[1]), gp0.hv)):
                    k = h + via_r - OVERLAP
                    gways.append(("touch", (-d[0] * k, -d[1] * k), 0.0))
                for d in DIRS:
                    e = gp0.exit(d)
                    for m in range(1, int(math.floor(stub_g / STEP + 1e-6)) + 1):
                        k = e + m * STEP
                        if d[0] and d[1]:
                            q_ = round(k / math.sqrt(2.0), 4)
                            gways.append(("stub", (-math.copysign(q_, d[0]), -math.copysign(q_, d[1])), m * STEP))
                        else:
                            gways.append(("stub", (round(-d[0] * k, 4), round(-d[1] * k, 4)), m * STEP))
                for S2 in sites_near(reg.box[0] - reach, reg.box[1] - reach, reg.box[2] + reach, reg.box[3] + reach):
                    if S2 not in gsites:
                        continue
                    q = site_xy[S2]
                    for gk, dp, Lg in gways:
                        gc = (q[0] + dp[0], q[1] + dp[1])
                        org = (gc[0] - gp0.c[0], gc[1] - gp0.c[1])
                        rp, gp = rp0.moved(org), gp0.moved(org)
                        if gk == "stub" and gp.dist(q) < via_r - EPS:
                            continue
                        if gk == "in" and not gp.inside(q, -IN_MARGIN):
                            continue
                        if rp.dist(q) < keep - EPS or not all(reg.contains(c_, mg) for c_ in rp.corners()):
                            continue
                        sig = (theta, _r4(org), BLK, S2)
                        if sig in seen:
                            continue
                        seen.add(sig)
                        cost = _cost(P, rp, gp, rail_xy, depth, far_k) + P.cost["cap_stub"] * Lg + (diag if diag and theta % 90 else 0.0)
                        key = (BLK, S2, "block") + (("diag",) if theta % 180 in extra else ())
                        h = heaps[key]
                        n_push += 1
                        item = (-round(cost, 6), -n_push, (theta, org, BLK, "block", 0.0, S2, gk, [gc, q] if gk == "stub" else None,
                                                          Lg, None, rp.c))
                        if KEEP is None or len(h) < KEEP * 4:
                            heapq.heappush(h, item)
                        elif item > h[0]:
                            heapq.heapreplace(h, item)
        per_site = collections.defaultdict(list)
        for key in heaps:                                    # issue 220: a diagonal key its own group (and quota)
            per_site[key[0], key[-1] == "diag"] += [(-it[0], -it[1], key, it[2]) for it in heaps[key]]
        for S0, dg in sorted(per_site):
            got, per_key = 0, collections.Counter()
            for _, _, key, e in sorted(per_site[S0, dg], key=lambda it: it[:2]):
                if PER_SITE is not None and got >= PER_SITE * (3 if gap else 1) and S0 != BLK:
                    break
                if KEEP is not None and per_key[key] >= KEEP:
                    continue
                theta, org, S, kind, L, S2, gkind, gpath, glen, sxy, pc = e
                csig = (theta, _r4(org), S, S2, gkind)
                if csig in C.sigs[t_i]:                      # issue 186: already there (a widened type)
                    got += 1
                    per_key[key] += 1
                    continue
                rp0, gp0, court0 = shapes[theta]
                rp, gp = rp0.moved(org), gp0.moved(org)
                court = [(org[0] + x, org[1] + y) for x, y in court0]
                if gap:                                      # the body is the pads' envelope
                    court = [tuple(_r4(q)) for q in _envelope(rp, gp).corners()]
                rpath = [pc, sxy] if kind == "stub" else None
                rec = _judge(B, P, T, t_i, theta, org, rp, gp, court, S, kind, rpath, L, S2, gkind, gpath, glen,
                             wt, keep, clr, sites_near, site_xy, pinned, why, rail_xy, depth, rail_sites, far_k)
                if rec is None:
                    continue
                if S == BLK:                                 # issue 196 part 2: no via of its own, the pad block joins it
                    rec["rail"]["site"] = None
                    rec["block"] = True
                if near_block(B, rec["boxes"], {"rail": rec["rail"]["net"], "gnd": rec["gnd"]["net"]}, clr,
                              [(k, rec[k]["path"], rec["width"]) for k in ("rail", "gnd") if rec[k]["path"]]) is not None:
                    why[NEAR_BLOCK] += 1                     # issue 196 follow-up
                    continue
                if C.yields and _yield_cut(C, rec, keep) is not None:     # issue 216: a yielding block cut apart by it
                    why[YIELD_SPLIT] += 1
                    continue
                if rec["ring"] and cp["rings"] == "ban":    # issue 186: the outer signal_rings rings are the signals'
                    why["in the outer signal rings"] += 1
                    continue
                rec["court_box"] = rect_of(court)
                if gap and rec["court_box"] is None:         # issue 216 (K260): at 45 degrees the corners rounded to
                    rec["court_box"] = _envelope(rp, gp)     # 0.1 um are no exact rectangle: the envelope itself
                if C.exact:                                  # issue 229: the courtyard itself, the body's boxes
                    if theta % 90 and (rec["rail"]["kind"] == "stub" or rec["gnd"]["kind"] == "stub"):
                        why["45 degrees with a stub (only both pads on their vias)"] += 1
                        continue
                    rec["crt_box"] = _crt_box(c0, theta, back, org)
                    rec["crt"] = [tuple(_r4(q)) for q in rec["crt_box"].corners()]
                    rec["xb"] = _xboxes(rec, C.part_gap, clr, via_r)
                    rec["_dir"] = {role: _stub_dir(rec, role) for role in ("rail", "gnd") if _stub_dir(rec, role) is not None}
                    cs_ = rec["crt_box"].corners()
                    if any(q[0] < G.x0 or q[1] < G.y0 or q[0] > -G.x0 or q[1] > -G.y0 for q in cs_):
                        why["outside the grid"] += 1
                        continue
                    if any(_fixed_hit(rec, [tuple(q) for q in f["poly"]], C.part_gap) for f in B.cap_fixed):
                        why["another part's courtyard"] += 1
                        continue
                    cells = set()                            # (the rows: reindex, once every candidate is made)
                elif gap:                                    # the envelope half the gap wider: two parts' squares apart
                    env = rec["court_box"]
                    big = Box(env.c, env.u, env.v, env.hu + grow, env.hv + grow)
                    cells = G.poly_cells(big.corners(), big)
                else:
                    cells = G.poly_cells(rec["court"], rec["court_box"])
                if cells is None:
                    why["outside the grid"] += 1
                    continue
                cells = set(cells)
                for pad in ("rail", "gnd"):
                    path = rec[pad]["path"]
                    if path and not C.exact:                 # (issue 229: the stubs are in the region's points)
                        for a, b in zip(path, path[1:]):
                            sc = G.seg_cells(a, b, rec["width"] / 2 + grow)
                            if sc is None:
                                cells = None
                                break
                            cells |= set(sc)
                    if cells is None:
                        break
                if cells is None:
                    why["outside the grid"] += 1
                    continue
                if not C.exact and cells & fixed:
                    why["another part's courtyard"] += 1
                    continue
                rec["cells"] = sorted(cells)
                rec["edges"] = _edges(rec, edge_at, pitch, track_keep, B.track / 2 + lane)
                fz_ = _frozen_hit(B, rec, C.layer)                  # issue 299: the frozen tracks, before pruning
                if fz_:
                    why[fz_[0]] += 1
                    C.frozen_by[t_i][frozenset(fz_[1])] += 1
                    continue
                tch = _touch(rec, T, site_xy, via_r)                 # issue 220 round 3: per_via counts these too
                if tch:
                    rec["touch"] = tch
                if C.exact and rec["rail"]["site"] is not None:      # issue 229: its net's via sites under the pad
                    cv_ = [q for q in rail_sites if q != BLK and q in site_xy and rp.inside(site_xy[q], -IN_MARGIN)]
                    if len(cv_) > 1:
                        rec["covers"] = sorted(cv_)
                rec["type"] = t_i
                if dg:                                       # issue 220: a turn [caps] diagonal added
                    rec["diag"] = True
                rec["gap"] = own_gap                         # issue 216
                if C.exact:
                    rec["part_gap"] = C.part_gap             # issue 229
                rec["id"] = len(C.cands)
                C.cands.append(rec)
                T["cands"].append(rec["id"])
                C.sigs[t_i].add(csig)
                got += 1
                per_key[key] += 1
        if C.yields and not C.exact:                         # issue 220 (B): the new ones' no-good pairs
            _yield_pairs(C, n_start, keep)

        if not T["cands"]:
            text = "; ".join("%s %d" % kv for kv in sorted(why.items())) or "no position"
            for r in T["refs"]:
                C.none[r] = text

    make_any = make

    def make(t_i, members, T, prune):
        """make, and (issue 295) each candidate of a ground = "own" type marked "own": its ground via may be one of its
        own (model.py: a ball's via there or the part's own)."""
        n0 = len(T["cands"])
        make_any(t_i, members, T, prune)
        if members[0].get("own"):
            for k in T["cands"][n0:]:
                C.cands[k]["own"] = True

    pr = cp["prune"]
    prune = (pr["pair"] or None, pr["rail"] or None, pr["ground"] or None)     # None: keep all
    C.members, C.prune = [], prune
    for t_i, (key, members) in enumerate(types.items()):
        c0 = members[0]
        T = {"refs": [c["ref"] for c in members], "rail": c0["rail"], "gnd": c0["gnd"], "entry": c0["entry"], "lib": c0["lib"],
             "cands": []}
        if P.caps.get("weight"):                             # issue 216: its weight in the placing model's count
            T["weight"] = data.weight_of(P, c0["lib"])
        C.types.append(T)
        C.why[t_i] = collections.Counter()
        C.members.append(members)
        make(t_i, members, T, prune)
    C.make = make
    if C.two_step:                                           # issue 232: step 2 and its feedback as lazy rows
        C.lazy = True
        if C.yields:
            _yield_pairs(C, 0, keep)
    C.block_edges = set()                                    # issue 196 part 2: the capacitors' layer's edges a pad
    for net, pb in sorted((getattr(B, "pad_blocks", None) or {}).items()):     # block closes to every track
        reg = pb["region"]
        for e, a, b in edges:
            if reg._in(a) or reg._in(b) or reg.clear_seg(a, b) < track_keep - EPS:
                C.block_edges.add(e)
    return C


def more_nets(B, C):
    """Issue 252, [caps] more_vias: the nets that may have more vias: every net a part's pad is on, but none whose
    balls are in a differential pair or a [[group]] (high-speed lines; a part declared on such a net: C.more_refused,
    named once on stderr). Empty without the key."""
    if not getattr(C, "more_vias", False):
        return set()
    if getattr(C, "_more_nets", None) is None:
        fast = {B.balls[n].net for pq in B.pairs for n in pq} | {b.net for b in B.balls.values() if b.group and b.net}
        nets = {c[k] for c in B.cap_parts for k in ("rail", "gnd")}
        C.more_refused = {net: sorted(c["ref"] for c in B.cap_parts if net in (c["rail"], c["gnd"])) for net in sorted(nets & fast)}
        if C.more_refused:
            import sys
            print("notice: [caps] more_vias: no more via on %s (a pair or a [[group]] net)" % "; ".join(
                "%s (%s)" % (n, " ".join(r)) for n, r in C.more_refused.items()), file=sys.stderr)
        C._more_nets = nets - fast
    return C._more_nets


def _make_large(C, P, B, t_i, c0, T, wt, far_k, rail_sites, gsites, rail_xy, depth, why, keep, clr, via_r, sites_near,
                site_xy, pinned, back):
    """Issue 252, [caps] large (with more_vias), on a net with more vias: a large part's supply pad may stand up to large.reach
    from a via of its net that is a more via (model._more_track): the candidates beyond the normal reach (step 1 again
    with that reach, only the rows past the normal one), marked "loose" (the placing model puts them on a more via
    only) and "reach_max" (step 2 and the exact check hold that reach)."""
    opts = C.two_step
    R0 = min(opts["reach_supply"], c0["within"]) if c0.get("within") is not None else opts["reach_supply"]
    old = dict(opts)
    n0, topo = len(T["cands"]), C.topo.get(t_i)
    opts.update(reach_supply=P.caps["large"]["reach"], _r_min=R0)
    try:
        _make_two(C, P, B, t_i, dict(c0, within=None), T, wt, far_k, rail_sites, gsites, rail_xy, depth, why, keep, clr, via_r,
                  sites_near, site_xy, pinned, back)
    finally:
        opts.clear()
        opts.update(old)
    for k in T["cands"][n0:]:
        C.cands[k]["loose"] = True
        C.cands[k]["reach_max"] = P.caps["large"]["reach"]
    C.topo[t_i] = dict(topo or {}, large=len(T["cands"]) - n0)


def _make_two(C, P, B, t_i, c0, T, wt, far_k, rail_sites, gsites, rail_xy, depth, why, keep, clr, via_r, sites_near, site_xy,
              pinned, back):
    """Issue 232, step 1 (parts.py): the candidates of one type as (supply site, ground site, orientation, centre on the
    quarter-pitch grid), pruned (parts.enumerate_type), each made a record as _judge has it at its grid position: its
    stubs drawn there (parts.stub_path) for the forbidden sites (a stub's sites within the keep, its width and the
    nudge's reach), its cells the courtyard shrunk by the nudge and the stubs' corridors. Kept in the round-robin order
    until [caps] cands_max are made. C.topo[t_i]: raw, pareto, grounds, kept."""
    import numpy as np
    from Tools.KiCadDesignTools.planning.fanout import parts
    cp, opts = P.caps, C.two_step
    G = C.grid4
    nudge = C.nudge
    R_s = min(opts["reach_supply"], c0["within"]) if c0.get("within") is not None else opts["reach_supply"]
    R_g = opts["reach_ground"]
    w = opts["weights"]
    is0603 = bool(data.pkg_keys({"0603": 1}, c0["lib"]))
    turns = sorted({int(a) % 180 for a in data.cap_angles(P, c0["lib"]) if int(a) % 90 == 0} |
                   ({45, 135} if not is0603 and opts["diagonal_sites"] else set()))     # 45 degrees: diagonal sites only
    shapes = {}
    for base in turns:
        for theta in (base, base + 180):
            shapes[theta] = (_pad_box(c0["pads"]["rail"], theta, back), _pad_box(c0["pads"]["gnd"], theta, back),
                             [place_vec(theta, back, *q) for q in c0["court"]])
    rsites = sorted(s for s in rail_sites if s != BLK and s in site_xy)
    rxy = np.array([site_xy[s] for s in rsites]) if rsites else np.zeros((0, 2))

    def cover(S, theta, ox, oy):
        """the supply sites under the supply pad (a bulk part's pad over two or four)"""
        rp0 = shapes[theta][0]
        s = site_xy[S]
        near = rxy[(np.abs(rxy[:, 0] - s[0]) < 2.0) & (np.abs(rxy[:, 1] - s[1]) < 2.0)] if len(rxy) else rxy
        out = np.zeros(len(ox))
        for q in near:
            dx, dy = q[0] - (ox + rp0.c[0]), q[1] - (oy + rp0.c[1])
            lu, lv = dx * rp0.u[0] + dy * rp0.u[1], dx * rp0.v[0] + dy * rp0.v[1]
            out += (np.abs(lu) <= rp0.hu - IN_MARGIN) & (np.abs(lv) <= rp0.hv - IN_MARGIN)
        return out

    # issue 232 round 3, [caps] order = "size" (default): on a rail with several packages the larger one takes the via
    # (its supply stub dearer by size, parts.SIZE_STUB), the 0201s the stubs, every package as near its ball (no `far`
    # factor); a core rail's (plane net's) 0603 is drawn to the edge of its rail's ball field, not its centre. (Issue 259:
    # "far", issue 229's order, went: K319)
    m_s, far_xy = 1.0, rail_xy
    order = cp.get("order", "size")
    # issue 252: [caps] order may be a table, the supply reach's weight per package
    tbl = order if isinstance(order, dict) else parts.SIZE_STUB      # (the small parts' { "0201" = 4, "0402" = 2,
    hit = data.pkg_keys(tbl, c0["lib"])                              # "0603" = 1 }: the smallest nearest its via)
    m_s = max(tbl[k] for k in hit) if hit else float(tbl.get("default", 1.0))
    far_k = 1.0
    core = any(b.net == c0["rail"] and b.kind == "plane" for b in B.balls.values())
    if is0603 and core:
        mine = {(b.c, b.r) for b in B.balls.values() if b.net == c0["rail"]}
        edge = [B.xy(c, r) for c, r in sorted(mine) if any((c + dc, r + dr) not in mine for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        far_xy = edge or rail_xy

    def cost(theta, org, ds, dg, S=None, S2=None):
        rp0, gp0, _ = shapes[theta]
        rp, gp = rp0.moved(org), gp0.moved(org)
        c_ = _cost(P, rp, gp, far_xy, depth, far_k) + P.cost["cap_stub"] * (w["supply"] * m_s * ds + w["ground"] * dg)
        if theta % 90:                                       # round 3: 45 degrees between two diagonal sites at diag,
            a_, b_ = site_xy.get(S), site_xy.get(S2)         # between any others (both pads reaching) at diag_off
            on = a_ is not None and b_ is not None and abs(abs(a_[0] - b_[0]) - abs(a_[1] - b_[1])) < 1e-6 and abs(a_[0] - b_[0]) > 1e-6
            c_ += w["diag"] if on else w.get("diag_off", w["diag"])
        return round(c_, 6)

    blk = (getattr(B, "pad_blocks", None) or {}).get(c0["rail"])
    if blk is not None:
        rail_sites[BLK] = []
    ctx = {"B": B, "G": G, "via_r": via_r, "keep": keep, "shapes": shapes, "rail_sites": rsites, "blk": blk, "gsites": set(gsites),
           "site_xy": site_xy, "sites_near": sites_near, "R_s": R_s, "R_g": R_g, "in_pad": cp["in_pad"], "opts": opts, "cost": cost,
           "cover": cover, "in_margin": IN_MARGIN, **({"R_min": opts["_r_min"]} if opts.get("_r_min") is not None else {})}
    order, st = parts.enumerate_type(ctx)
    n_max = opts["cands_max"]
    combo = opts.get("prune_by") == "combo"                  # issue 252: per_part times the type's parts, the
    if combo:                                                # combinations' representatives first
        n_max = opts["per_part"] * len(T["refs"])
        if opts.get("_reps_all"):                            # (a trial: every representative, beyond the cap)
            n_max = max(n_max, st["combos"])
    made = reps = 0
    min_piece = C.min_piece

    def one(row):
        """the row judged; its record appended (True) or refused (False)"""
        cst, theta, org, S, S2, ds, dg = row
        rp0, gp0, court0 = shapes[theta]
        rp, gp = rp0.moved(org), gp0.moved(org)
        court = [tuple(_r4(q)) for q in _envelope(rp, gp).corners()]
        w0 = wt[0]
        if S == BLK:
            kind, rpath = "block", None
        else:
            kind, rpath = parts.stub_path(rp, site_xy[S], via_r, OVERLAP, IN_MARGIN, min_piece(w0))
        gkind, gpath = parts.stub_path(gp, site_xy[S2], via_r, OVERLAP, IN_MARGIN, min_piece(w0))
        L, glen = parts.outside_len(rpath, rp), parts.outside_len(gpath, gp)
        rec = _judge(B, P, T, t_i, theta, org, rp, gp, court, S, kind, rpath, L, S2, gkind, gpath, glen, wt, keep, clr,
                     sites_near, site_xy, pinned, why, rail_xy, depth, rail_sites, far_k)
        if rec is None:
            return False
        if any(math.hypot(b[0] - a[0], b[1] - a[1]) < min_piece(rec["width"]) - 1e-9 for p_ in (rpath, gpath) if p_
               for a, b in zip(p_, p_[1:])):
            why["a stub piece shorter than the shortest segment (min_seg_k x its width)"] += 1
            return False
        if S == BLK:
            rec["rail"]["site"] = None
            rec["block"] = True
        if near_block(B, rec["boxes"], {"rail": rec["rail"]["net"], "gnd": rec["gnd"]["net"]}, clr,
                      [(k, rec[k]["path"], rec["width"]) for k in ("rail", "gnd") if rec[k]["path"]]) is not None:
            why[NEAR_BLOCK] += 1
            return False
        if C.yields and _yield_cut(C, rec, keep) is not None:
            why[YIELD_SPLIT] += 1
            return False
        if rec["ring"] and cp["rings"] == "ban":
            why["in the outer signal rings"] += 1
            return False
        rec["court_box"] = rect_of(court) or _envelope(rp, gp)
        rec["crt_box"] = _keep_box(C, P, c0, theta, back, org)     # round 3: body + body_gap / 2, or the courtyard
        rec["crt"] = [tuple(_r4(q)) for q in rec["crt_box"].corners()]
        if any(_fixed_hit(rec, [tuple(q) for q in f["poly"]], C.part_gap) for f in B.cap_fixed):
            why["another part's courtyard"] += 1
            return False
        vias = [(rec[k]["path"], site_xy[tuple(rec[k]["site"])]) for k in ("rail", "gnd") if rec[k]["path"] and rec[k]["site"] is not None]
        g2 = C.part_gap / 2.0                                # round 3: the pads part_gap apart in the cells too (with
        pads_ = [Box(rp.c, rp.u, rp.v, rp.hu + g2, rp.hv + g2), Box(gp.c, gp.u, gp.v, gp.hu + g2, gp.hv + g2)]   # spacing =
        cells = parts.cells_of(G, rec["crt_box"], vias, nudge, via_r + clr, rec["width"] / 2, pads_)     # body they stick out)
        if cells is None:
            why["outside the grid"] += 1
            return False
        for k in ("rail", "gnd"):                            # two stubs into one via at least SHARE_ANGLE apart: per via
            d_ = _stub_dir(rec, k)                           # and three neighbouring 45 degree directions a cell of its own
            if d_ is not None:
                for i in range(3):
                    key = (tuple(rec[k]["site"]), rec[k]["net"], (d_ - i) % 8)
                    cells.append(C._vcell.setdefault(key, 10 ** 9 + len(C._vcell)))
        rec["cells"] = cells
        rec["edges"] = _edges(rec, *C._edge_ctx)
        fz_ = _frozen_hit(B, rec, C.layer)                  # issue 299: the frozen tracks, before cands_max
        if fz_:
            why[fz_[0]] += 1
            C.frozen_by[t_i][frozenset(fz_[1])] += 1
            return False
        tch = _touch(rec, T, site_xy, via_r)
        if tch:
            rec["touch"] = tch
        if rec["rail"]["site"] is not None:                  # its net's via sites under the pad (a bulk part's)
            cv_ = [q for q in rail_sites if q != BLK and q in site_xy and rp.inside(site_xy[q], -IN_MARGIN)]
            if len(cv_) > 1:
                rec["covers"] = sorted(cv_)
        rec["cost"] = cst                                    # step 1's cost (reach weighted, far, rings, 45 degrees)
        rec["reach"] = {"rail": round(ds, 4), "gnd": round(dg, 4)}
        rec["type"] = t_i
        rec["gap"] = data.gap_of(cp["gap"], c0["lib"])
        rec["part_gap"] = C.part_gap
        rec["id"] = len(C.cands)
        C.cands.append(rec)
        T["cands"].append(rec["id"])
        return True

    tried = set()
    if combo:                                                # issue 252: each combination its cheapest valid row
        by_combo = ctx.get("_combo") or {}
        for row in order[:st["combos"]]:
            if made >= n_max:
                break
            for r2 in by_combo.get((row[3], row[4], row[1]), [row]):
                tried.add(id(r2))
                if one(r2):
                    made += 1
                    reps += 1
                    break
    for row in order:
        if made >= n_max:
            break
        if id(row) in tried:
            continue
        if one(row):
            made += 1
    C.topo[t_i] = dict(st, kept=made, **({"reps": reps, "cap": n_max} if combo else {}))
    if not T["cands"]:
        text = "; ".join("%s %d" % kv for kv in sorted(why.items())) or ("no position within reach (%d raw)" % st["raw"])
        for r in T["refs"]:
            C.none[r] = text


NEAR_BLOCK = "a pad nearer than the clearance to another net's pad block"


def frozen_strips(C, B):
    """Issue 299: the strips of the parts' layer level 1's frozen tracks take (parts._model keeps the parts clear of them)."""
    ld = ((getattr(B, "_frozen", None) or {}).get("load") or {}).get(C.layer) or {}
    return [e for e in C.edges if (min(e[0]), max(e[0])) in ld]


def more_of(C, t_i):
    """Issue 299: type t_i's candidates made once more round the tracks frozen now (B._frozen; fewer than at the build), the
    new ones appended. -> how many."""
    T, n0 = C.types[t_i], len(C.cands)
    key = lambda k: (C.cands[k]["theta"], tuple((C.cands[k].get("_grid") or C.cands[k])["centre"]),
                     tuple(C.cands[k]["rail"]["site"] or ()), tuple(C.cands[k]["gnd"]["site"] or ()))
    old = list(T["cands"])
    have = {key(k) for k in old}
    C.make(t_i, C.members[t_i], T, C.prune)
    T["cands"] = old + [k for k in T["cands"][len(old):] if key(k) not in have]
    if len(C.cands) > n0:
        if getattr(C, "exact", False) and not C.two_step:    # (two_step: step 2 judges the parts apart, no rows beforehand)
            reindex(C)
        if C.yields:
            _yield_pairs(C, n0, C.keep)
    return len(T["cands"]) - len(old)


def _frozen_hit(B, rec, layer):
    """Issue 299: model.frozen_hit (what level 1 froze), imported late (model imports this module)."""
    if getattr(B, "_frozen", None) is None:
        return None
    from Tools.KiCadDesignTools.planning.fanout import model
    return model.frozen_hit(B, rec, layer)


def near_block(B, boxes, nets, clr, stubs=()):
    """Issue 196 follow-up: the first pad (of boxes {pad: Box}, nets {pad: net}) nearer than clr to another net's pad
    block: (pad, that block's net, the distance), else None. Issue 213: stubs [(pad, path, width)] too, each piece of
    a pad's stub no nearer than half its width plus clr. Issue 216: a block with yield = true is left out (it is cut back
    round the pad instead: _yield_cut, yield_report)."""
    from Tools.KiCadDesignTools.planning.fanout import outline
    pbs = {n: pb for n, pb in (getattr(B, "pad_blocks", None) or {}).items() if not pb.get("yield")}
    if not pbs:
        return None
    pcs = lambda pb: pb.get("pieces") or [outline.as_piece(p) for p in pb["polys"]]     # issue 223: the pieces, holes too
    for pad, path, w in stubs:
        for net, pb in sorted(pbs.items()):
            if net != nets[pad] and path:
                d = min(outline.seg_dist(pc, a, b) for pc in pcs(pb) for a, b in zip(path, path[1:])) - w / 2
                if d < clr - EPS:
                    return pad, net, d
    for pad in sorted(boxes):
        cs = boxes[pad].corners()
        bx = (min(p[0] for p in cs) - clr, min(p[1] for p in cs) - clr, max(p[0] for p in cs) + clr, max(p[1] for p in cs) + clr)
        for net, pb in sorted(pbs.items()):
            if net == nets[pad]:
                continue
            x0, y0, x1, y1 = pb["region"].box
            if bx[2] < x0 or bx[0] > x1 or bx[3] < y0 or bx[1] > y1:
                continue
            d = min(outline.poly_dist(cs, pc) for pc in pcs(pb))
            if d < clr - EPS:
                return pad, net, d
    return None


YIELD_SPLIT = "a yielding pad block cut apart (narrower than YIELD_WIDTH between its own vias)"
YIELD_WIDTH = 0.35    # issue 216: mm, the narrowest copper a yielding block keeps between its own vias and pads: the
                      # official boards' L6 supply zones under the SoC join theirs at 0.35-1.49 (LP4X VCC_DDR and
                      # VDD_LOGIC 0.35, EVB1 0.39 the narrowest; docs/tools.md K263)
YIELD_GRID = 0.025    # issue 216: mm, the raster a yielding block is judged on


class YieldBlock:
    """Issue 216: a pad block with yield = true as a raster (YIELD_GRID): `mask` the block, `core` the cells a disc of
    YIELD_WIDTH centred there stays inside it, `items` its net's via sites inside it with the core's component each
    touches; `main` the component that joins the most of them (the ones a cut must keep joined)."""

    def __init__(self, net, pb, sites, via_r, clr):
        import numpy as np
        from scipy import ndimage
        self.net, self.pb, self.via_r, self.clr = net, pb, via_r, clr
        g = YIELD_GRID
        xs_ = [p[0] for poly in pb["polys"] for p in poly]
        ys_ = [p[1] for poly in pb["polys"] for p in poly]
        self.x0, self.y0 = min(xs_) - 2 * g, min(ys_) - 2 * g
        nx, ny = int(math.ceil((max(xs_) + 2 * g - self.x0) / g)), int(math.ceil((max(ys_) + 2 * g - self.y0) / g))
        self.X, self.Y = np.meshgrid(self.x0 + (np.arange(nx) + 0.5) * g, self.y0 + (np.arange(ny) + 0.5) * g)
        mask = np.zeros(self.X.shape, bool)
        for pc in pb.get("pieces") or [{"outline": p, "holes": []} for p in pb["polys"]]:    # issue 223: holes out
            m = _in_poly_grid(pc["outline"], self.X, self.Y)
            for h in pc["holes"]:
                m &= ~_in_poly_grid(h, self.X, self.Y)
            mask |= m
        self.mask = mask
        self.dist = ndimage.distance_transform_edt(mask) * g          # to the block's edge
        self.core = self.dist >= YIELD_WIDTH / 2 - 1e-9
        self.items = [p for p in sites if self._at(p) is not None and mask[self._at(p)]]
        lab, _ = ndimage.label(self.core)
        # issue 229 (K273): a block of several pieces (the plan's VDD_LOGIC) is judged piece by piece: in each piece the
        # core component that joins the most of its vias is its main one, `need` the vias on the main ones, each piece's
        # own to stay one piece (before: one main component for the whole block, the other pieces never joined)
        self.plab, self.npieces = ndimage.label(mask)
        hits = collections.Counter((self.piece(p), c) for p in self.items for c in self._touch(lab, p, via_r))
        self.mains = {}
        for (pc, c), n in sorted(hits.items(), key=lambda kv: (-kv[1], kv[0])):
            self.mains.setdefault(pc, c)
        self.main = hits.most_common(1)[0][0][1] if hits else None
        self.need = [p for p in self.items if self.mains.get(self.piece(p)) in self._touch(lab, p, via_r)]

    def piece(self, p):
        """Issue 229: the piece of the block (its mask's component) the point p lies in, 0 outside."""
        at = self._at(p)
        return int(self.plab[at]) if at is not None else 0

    def _groups(self, items, boxes=()):
        """Issue 229: points (with reach via_r) and boxes (reach their larger half) grouped by the block's piece."""
        out = collections.defaultdict(list)
        for p in items:
            out[self.piece(p)].append((p, self.via_r))
        for b in boxes:
            out[self.piece(b.c)].append((b.c, max(b.hu, b.hv)))
        return out

    def _all_joined(self, lab, groups, touch=None):
        """Issue 229: every group's points touch one common component of `lab`."""
        touch = touch or (lambda p, r: self._touch(lab, p, r))
        for pc, its in sorted(groups.items()):
            comps = [touch(p, r) for p, r in its]
            if any(not c for c in comps) or not set.intersection(*comps):
                return False
        return True

    def _at(self, p):
        i, j = int(math.floor((p[0] - self.x0) / YIELD_GRID)), int(math.floor((p[1] - self.y0) / YIELD_GRID))
        return (j, i) if 0 <= j < self.mask.shape[0] and 0 <= i < self.mask.shape[1] else None

    def _win(self, x0, y0, x1, y1):
        g = YIELD_GRID
        i0, j0 = max(0, int(math.floor((x0 - self.x0) / g))), max(0, int(math.floor((y0 - self.y0) / g)))
        i1, j1 = min(self.mask.shape[1], int(math.ceil((x1 - self.x0) / g)) + 1), min(self.mask.shape[0], int(math.ceil((y1 - self.y0) / g)) + 1)
        return (slice(j0, j1), slice(i0, i1)) if i0 < i1 and j0 < j1 else None

    def _touch(self, lab, p, r):
        """the core components within r + YIELD_WIDTH / 2 of the point p"""
        import numpy as np
        reach = r + YIELD_WIDTH / 2
        w = self._win(p[0] - reach, p[1] - reach, p[0] + reach, p[1] + reach)
        if w is None:
            return set()
        near = np.hypot(self.X[w] - p[0], self.Y[w] - p[1]) <= reach
        return set(np.unique(lab[w][near]).tolist()) - {0}

    def near(self, shapes, extra):
        """the raster cells within `extra` of the copper shapes [("box", Box) | ("seg", a, b, half) | ("disc", p, r)]"""
        import numpy as np
        out = np.zeros(self.mask.shape, bool)
        for s in shapes:
            if s[0] == "box":
                bx = s[1]
                cs = bx.corners()
                lo = (min(p[0] for p in cs) - extra, min(p[1] for p in cs) - extra)
                hi = (max(p[0] for p in cs) + extra, max(p[1] for p in cs) + extra)
            elif s[0] == "seg":
                a, b, h = s[1], s[2], s[3]
                lo = (min(a[0], b[0]) - h - extra, min(a[1], b[1]) - h - extra)
                hi = (max(a[0], b[0]) + h + extra, max(a[1], b[1]) + h + extra)
            else:
                p, r = s[1], s[2]
                lo, hi = (p[0] - r - extra, p[1] - r - extra), (p[0] + r + extra, p[1] + r + extra)
            w = self._win(lo[0], lo[1], hi[0], hi[1])
            if w is None:
                continue
            X, Y = self.X[w], self.Y[w]
            if s[0] == "box":
                dx, dy = X - bx.c[0], Y - bx.c[1]
                lu, lv = dx * bx.u[0] + dy * bx.u[1], dx * bx.v[0] + dy * bx.v[1]
                d = np.hypot(np.maximum(np.abs(lu) - bx.hu, 0), np.maximum(np.abs(lv) - bx.hv, 0))
            elif s[0] == "seg":
                ab = (b[0] - a[0], b[1] - a[1])
                L2 = ab[0] ** 2 + ab[1] ** 2
                t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1]) / L2, 0, 1) if L2 else np.zeros(X.shape)
                d = np.hypot(X - a[0] - t * ab[0], Y - a[1] - t * ab[1]) - h
            else:
                d = np.hypot(X - p[0], Y - p[1]) - r
            out[w] |= d < extra - 1e-9
        return out

    def gone(self, shapes):
        """Issue 220: the core cells the copper `shapes` (of other nets) take with the clearance and half YIELD_WIDTH,
        and those grown by YIELD_TOUCH cells: (gone, grown), or None where they take none."""
        import numpy as np
        from scipy import ndimage
        g = self.near(shapes, self.clr + YIELD_WIDTH / 2) & self.core
        if not g.any():
            return None
        return g, ndimage.binary_dilation(g, structure=np.ones((3, 3), bool), iterations=YIELD_TOUCH)

    def joined(self, gone, own=()):
        """Issue 220: the block's vias (`need`) still one piece at YIELD_WIDTH with the core cells `gone` taken (issue
        252: and the own pads `own` [Box] on it, as yield_report joins them)."""
        lab, _ = self.label(gone)
        return self._all_joined(lab, self._groups(self.need, own))     # issue 229: piece by piece

    def label(self, gone):
        """Issue 268: the core with the cells `gone` taken, labelled: (lab, number of components)."""
        from scipy import ndimage
        return ndimage.label(self.core & ~gone)

    def neck(self, lab, n):
        """Issue 268: does the cut core (label's result) leave a neck under YIELD_WIDTH anywhere, that is, is one of the
        uncut core's components now in two or more (more components than the uncut ones it still meets)?"""
        import numpy as np
        if not hasattr(self, "_clab"):
            from scipy import ndimage
            self._clab = ndimage.label(self.core)[0]
        m = lab > 0
        return bool(m.any()) and n > len(np.unique(self._clab[m]))

    def common(self, lab, boxes=()):
        """Issue 268: per piece of the block the components of `lab` that its `need` vias and the pads `boxes` [Box]
        all touch (an empty set: they are not joined there)."""
        out = {}
        for pc, its in self._groups(self.need, boxes).items():
            comps = [self._touch(lab, p, r) for p, r in its]
            out[pc] = set.intersection(*comps) if comps and all(comps) else set()
        return out

    def pads_joined(self, lab, base, boxes):
        """Issue 268: the pads `boxes` [Box] joined to what `base` (common) joins in their piece, as _all_joined would
        judge them all together."""
        acc = {}
        for b in boxes:
            pc = self.piece(b.c)
            t = self._touch(lab, b.c, max(b.hu, b.hv))
            acc[pc] = (acc[pc] if pc in acc else base[pc] if pc in base else t) & t
            if not acc[pc]:
                return False
        return True

    def judge(self, shapes, own=(), items=None):
        """The block cut back round the copper shapes (of other nets) by the clearance: (all of `items` (default: the
        via sites `need`) and the own pads `own` [Box] joined at YIELD_WIDTH, the cut cells). Issue 229: in each piece
        of the block its own items and pads joined."""
        from scipy import ndimage
        cut = self.near(shapes, self.clr) & self.mask
        gone = self.near(shapes, self.clr + YIELD_WIDTH / 2) & self.core
        items = self.need if items is None else items
        if not gone.any() and items is self.need and not own:
            return True, cut
        lab, _ = ndimage.label(self.core & ~gone)
        return self._all_joined(lab, self._groups(items, own)), cut


def _in_poly_grid(poly, X, Y):
    """Issue 216: the raster points (X, Y arrays) inside a polygon (even-odd)."""
    import numpy as np
    inside = np.zeros(X.shape, bool)
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if y1 == y2:
            continue
        cond = (y1 > Y) != (y2 > Y)
        xi = x1 + (Y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= cond & (X < xi)
    return inside


def _shapes(rec, net):
    """Issue 216: a candidate's copper of nets other than `net` as yield shapes."""
    out = []
    for k in ("rail", "gnd"):
        if rec[k]["net"] == net:
            continue
        out.append(("box", rec["boxes"][k]))
        path = rec[k]["path"]
        for a, b in zip(path or [], (path or [])[1:]):
            out.append(("seg", tuple(a), tuple(b), rec["width"] / 2))
    return out


def _own_pad(C, rec, net):
    """Issue 252: the candidate's own pad on the block of `net` (a part of that net standing on it, no via of its own:
    yield_report joins that pad to the block's vias too) as [Box], else []."""
    if rec.get("block") and (rec.get("rail") or {}).get("net") == net and (rec.get("boxes") or {}).get("rail") is not None:
        return [rec["boxes"]["rail"]]
    return []


def _yield_cut(C, rec, keep=None):
    """Issue 216: the net of the first yielding block this candidate alone cuts apart, else None. Issue 220: with
    `keep` (a via's centre to another net's copper) its own vias of other nets count too (they stand with it). Issue
    252: a part of the block's net standing on it keeps its own pad joined too (its other-net pad's cut may cut that
    pad off: J5's VDD_NPU C46, which the geometry's yield report failed)."""
    for net, yb in sorted(C.yields.items()):
        sh = _shapes(rec, net) + (_own_vias(C, rec, net, keep) if keep is not None else [])
        if sh and yb.near(sh, yb.clr + YIELD_WIDTH / 2).any() and not yb.judge(sh, _own_pad(C, rec, net))[0]:
            return net
    return None


def _own_vias(C, rec, net, keep):
    """Issue 220: a candidate's own vias of nets other than `net` as yield shapes (discs as yield_report has them)."""
    out = []
    for k in ("rail", "gnd"):
        s = rec[k]["site"]
        if s is not None and rec[k]["net"] != net and tuple(s) in C.site_xy:
            out.append(("disc", C.site_xy[tuple(s)], keep - C.yields[net].clr))
    return out


YIELD_TOUCH = 1       # issue 220: raster cells (8-neighbourhood) within which two cuts are judged together


def _yield_pairs(C, n0, keep):
    """Issue 220 (B): the joint check of the yielding blocks. Each candidate from n0 on that bites into a block's core
    (its pads, stubs and own vias of other nets, as _yield_cut) is judged with every other candidate and every via site
    whose bite meets its own (within YIELD_TOUCH cells): two that pass alone but leave the block's vias no longer one
    piece at YIELD_WIDTH together become a no-good pair (C.nogood, a row of the placing model); with a via site, that
    site is closed for every net but the block's in the candidate's forbid (the placing model and the main model keep
    them apart as for any closed site). Two bites that do not meet can cut only a block whose core has a hole: not
    looked for (the product's yield report still judges everything together).
    Issue 268 (J9: C46's ground pad and C101's VDDA_0V9 pad left VDD_NPU's block a 0.28 mm neck with C45's own pad behind
    it): the pads of the block's own parts are need points too. Each candidate of the block's net whose pad stands on
    it and that bites nothing (`C._yown`; one whose pad is not joined on the uncut block is left out) is judged with
    every single cutter of that block and with every pair of them that passes but leaves a neck under YIELD_WIDTH
    somewhere (YieldBlock.neck; `C._yneck`, kept for own pads appended later): where its pad is no longer joined, a
    no-good row over the two or three candidates (C.nogood holds pairs and triples; at most len - 1 of them placed)."""
    t0 = time.time()
    for net, yb in sorted(C.yields.items()):
        mine = C._ygone[net]
        owns = C._yown.setdefault(net, {})                  # issue 268: own pads that bite nothing -> [Box]
        necks = C._yneck.setdefault(net, [])                # ... the pairs that pass with a neck
        new, new_own = [], []
        for k in range(n0, len(C.cands)):
            r = C.cands[k]
            g = yb.gone(_shapes(r, net) + _own_vias(C, r, net, keep))
            if g is not None:
                mine[k] = g
                new.append(k)
                continue
            op = _own_pad(C, r, net)
            if op and yb.judge([], op)[0]:
                owns[k] = op
                new_own.append(k)
        fresh, fresh_own = set(new), set(new_own)
        cells = {k: frozenset(C.cands[k]["cells"]) for k in list(mine) + list(owns)}
        gsite = lambda k: tuple(C.cands[k]["gnd"]["site"])
        clash = lambda j, k: bool(cells[j] & cells[k]) and gsite(j) != gsite(k)

        def own_rows(lab, ks, pads, only):
            """issue 268: the own pads `only` judged with the cutters ks (cut core `lab`, the cutters' own pads)"""
            base = yb.common(lab, pads)
            for o in sorted(only):
                if any(clash(o, k) for k in ks) or any((min(k, o), max(k, o)) in C.nogood for k in ks):
                    continue                                 # never together, or a row of two holds them already
                if not yb.pads_joined(lab, base, owns[o]):
                    C.nogood.add(tuple(sorted(tuple(ks) + (o,))))
                    C.yield_pairs["own" if len(ks) == 1 else "triples"] = \
                        C.yield_pairs.get("own" if len(ks) == 1 else "triples", 0) + 1
        if owns:                                             # issue 268: each single cutter with the own pads
            for k in sorted(mine):
                only = owns if k in fresh else fresh_own
                if only:
                    own_rows(yb.label(mine[k][0])[0], (k,), _own_pad(C, C.cands[k], net), only)
            for j, k in list(necks):                         # the pairs with a neck kept before: the new own pads
                if fresh_own:
                    own_rows(yb.label(mine[j][0] | mine[k][0])[0], (j, k),
                             _own_pad(C, C.cands[j], net) + _own_pad(C, C.cands[k], net), fresh_own)
        for k in new:
            gk, wk = mine[k]
            for j in sorted(mine):
                if j == k or (j in fresh and j > k):         # each pair once
                    continue
                if clash(j, k):
                    continue                                 # never placed together anyway (their squares meet)
                gj = mine[j][0]
                if not (wk & gj).any():
                    continue
                pads = _own_pad(C, C.cands[k], net) + _own_pad(C, C.cands[j], net)
                lab, n_ = yb.label(gk | gj)
                if not yb._all_joined(lab, yb._groups(yb.need, pads)):
                    C.nogood.add((min(j, k), max(j, k)))
                    C.yield_pairs["pairs"] += 1
                elif yb.neck(lab, n_):                       # issue 268: passes, but with a neck: the own pads
                    necks.append((min(j, k), max(j, k)))
                    if owns:
                        own_rows(lab, (min(j, k), max(j, k)), pads, owns)
            r = C.cands[k]
            for q, (gq, wq) in sorted(C._ysite[net].items()):
                al = r["forbid"].get(q)
                if (al is not None and al <= {net}) or not (wk & gq).any():
                    continue
                if not yb.joined(gk | gq):
                    r["forbid"][q] = frozenset((al if al is not None else {net}) & {net})
                    C.yield_pairs["sites"] += 1
    C.yield_pairs["seconds"] = round(C.yield_pairs["seconds"] + time.time() - t0, 1)


def block_judge(C, net, recs, vias, keep):
    """The yielding block of `net` cut back round the parts `recs` (candidate records, as placed) and the vias [(pos, net)]:
    -> (its own vias inside it and its own parts' pads on it one piece at YIELD_WIDTH, the cut cells, the shapes that cut
    it, its own vias, those pads). The one measure of the geometry step (yield_report) and, issue 299, of step 2
    (parts.settle), which may not move a part so that the block comes apart."""
    yb = C.yields[net]
    shapes = [s for r in recs for s in _shapes(r, net)] + [("disc", tuple(pos), keep - yb.clr) for pos, n in vias if n != net]
    live = [s for s in shapes if yb.near([s], yb.clr).any()]
    own_v = [tuple(pos) for pos, n in vias if n == net and yb._at(pos) is not None and yb.mask[yb._at(pos)]]
    own_p = [r["boxes"]["rail"] for r in recs if r["rail"]["net"] == net and r.get("block")]     # the parts that stand
    ok, cut = yb.judge(live, own_p, own_v)                                                       # on it (no via of their own)
    return ok, cut, live, own_v, own_p


def yield_report(C, chosen, vias, keep):
    """Issue 216: each yielding block after the solve, cut back round the placed parts' pads and stubs of other nets and
    the other nets' vias (`vias` [(pos, net)], `keep` from the via centre): {net: {"area", "after" (mm2), "joined" (its
    own vias inside it and its own parts' pads on it one piece at YIELD_WIDTH), "width" (the widest W, 0.01 steps, they
    stay one piece at), "cuts" [polygons: the other nets' copper grown by the clearance]}}."""
    import numpy as np
    from scipy import ndimage
    out = {}
    for net, yb in sorted(C.yields.items()):
        polys = []
        ok, cut, live, own_v, own_p = block_judge(C, net, [C.cands[k] for k in chosen], vias, keep)
        left = yb.mask & ~cut
        dist = ndimage.distance_transform_edt(left) * YIELD_GRID
        width = 0.0 if (own_v or own_p) else None              # None: nothing of its own on it to join
        for W in ([round(0.05 + 0.01 * i, 2) for i in range(150)] if width is not None else []):
            lab, _ = ndimage.label(dist >= W / 2 - 1e-9)
            reach = lambda p, r: _comps(yb, lab, p, r, W)
            if not (own_v or own_p) or not yb._all_joined(lab, yb._groups(own_v, own_p), reach):    # issue 229: per piece
                break
            width = W
        for s in live:
            e = yb.clr
            if s[0] == "box":
                b = s[1]
                polys.append([list(_r4(q)) for q in Box(b.c, b.u, b.v, b.hu + e, b.hv + e).corners()])
            elif s[0] == "seg":
                a, b, h = s[1], s[2], s[3]
                L = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
                u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                polys.append([list(_r4(q)) for q in Box(c, u, (-u[1], u[0]), L / 2 + h + e, h + e).corners()])
            else:
                p, r = s[1], s[2] + e
                polys.append([list(_r4((p[0] + r * math.cos(math.pi * (2 * i + 1) / 8) / math.cos(math.pi / 8),
                                        p[1] + r * math.sin(math.pi * (2 * i + 1) / 8) / math.cos(math.pi / 8)))) for i in range(8)])
        g2 = YIELD_GRID ** 2
        out[net] = {"area": round(float(yb.mask.sum()) * g2, 2), "after": round(float(left.sum()) * g2, 2), "joined": bool(ok),
                    "width": width, "need": YIELD_WIDTH, "cuts": polys}
        if yb.npieces > 1:                                   # issue 229: judged piece by piece
            out[net]["pieces"] = int(yb.npieces)
    return out


def _comps(yb, lab, p, r, W):
    """Issue 216: the components of `lab` (a core at width W) within r + W / 2 of p."""
    import numpy as np
    reach = r + W / 2
    w = yb._win(p[0] - reach, p[1] - reach, p[0] + reach, p[1] + reach)
    if w is None:
        return set()
    near = np.hypot(yb.X[w] - p[0], yb.Y[w] - p[1]) <= reach
    return set(np.unique(lab[w][near]).tolist()) - {0}


def widen(C, t_i):
    """Issue 186: more candidates of type t_i: [caps] prune's pair and ground kept, its rail (the cap per rail via site)
    dropped, so that every ground via within reach is tried (those it had stay; the new ones are appended; dropping
    the other two as well made the RK3568 SoC's model 10 GB, K173). -> how many new."""
    T = C.types[t_i]
    n0 = len(C.cands)
    if T["cands"]:
        C.make(t_i, C.members[t_i], T, (C.prune[0], None, C.prune[2]))
        if getattr(C, "exact", False) and len(C.cands) > n0:     # issue 229: the rows again with the new ones
            reindex(C)
            if C.yields:
                _yield_pairs(C, n0, C.keep)
    T.setdefault("widened", True)
    return len(C.cands) - n0


def pairs(C, P):
    """Issue 216, [caps] pair: the candidates (j, k), j < k, of two parts that may stand together on one ground via
    though their squares meet (the official boards' way, docs/tools.md K260): the same ground site, different rail sites
    (or a pad block), and exactly (no squares):
      bodies    the two envelopes (pads and what lies between) at least the pair's gap apart (the larger of the two
                parts' [caps] gap)
      ground    a ground stub may meet the other part's ground pad and ground stub (one net, one via); it keeps the gap
                from the other's rail half (its envelope from the middle between the pad centres to the rail end) and
                from its rail stub
      rail      a rail stub keeps the gap from the other's whole envelope and both its stubs
      vias      neither forbids the other's vias (a via site the one closes is open to the other's net there)
    Two candidates whose squares do not meet are left out (the squares keep them apart already). Of the pairs of one
    ground site and two types the PAIR_KEEP cheapest (the two candidates' cost together) are kept: every pair is a
    variable of the placing model, and all 37318 of the RK3568 SoC (6092 candidates) kept its count solve from any
    solution in its time (docs/tools.md K260). Computed again when candidates were appended (widen). -> set of (j, k).
    Issue 229: with [caps] per_via rail >= 2 also two parts on one rail via (the same rail site, different ground
    sites; the roles swapped in the rules above); with part_gap the bodies are the courtyards (CRT_MIN apart). C._pair_role: {(j, k): "gnd" | "rail"}."""
    if not P.caps.get("pair") or getattr(C, "exact", False):    # (issue 229: sharing by per_via, clashes judged
        C._pair_role = {}                                     # without the pairs: reindex)
        return set()
    st = getattr(C, "_pairs", None)
    if st is not None and st["n"] == len(C.cands):
        return st["set"]
    roles = ["gnd"] + (["rail"] if P.caps["per_via"]["rail"] >= 2 and getattr(C, "exact", False) else [])
    cl = set()
    by = collections.defaultdict(list)
    for k, r in enumerate(C.cands):
        for role in roles:
            s = r[role]["site"]
            if s is not None:
                by[role, tuple(s), r[role]["net"]].append(k)
    best = collections.defaultdict(list)                     # (role, site, type, type) -> [(cost, j, k)]
    for key in sorted(by):
        role, s = key[0], key[1]
        ks = by[key]
        for i, j in enumerate(ks):
            q = C.cands[j]
            cj = set(q["cells"])
            for k in ks[i + 1:]:
                r = C.cands[k]
                if q["type"] == r["type"] and len(C.types[r["type"]]["refs"]) < 2:
                    continue
                if (cj & set(r["cells"]) or (min(j, k), max(j, k)) in cl) and _share_ok(q, r, role):
                    best[role, s, min(q["type"], r["type"]), max(q["type"], r["type"])].append((round(q["cost"] + r["cost"], 6), j, k))
    out, role_of = set(), {}
    for key in sorted(best):
        for _, j, k in sorted(best[key])[:PAIR_KEEP]:
            jk = (min(j, k), max(j, k))
            if jk not in role_of:
                out.add(jk)
                role_of[jk] = key[0]
    C._pairs = {"n": len(C.cands), "set": out, "offered": sum(len(v) for v in best.values())}
    C._pair_role = role_of
    return out


PAIR_KEEP = 2         # issue 216: the pairs kept per ground site and two types (the cheapest)


def _rail_half(r, role="gnd"):
    """Issue 216: the part of a candidate's envelope on its rail pad's side of the middle between the pad centres.
    Issue 229: role "rail" (two parts on one rail via): the half on its ground pad's side."""
    env, rp, gp = r["court_box"], r["boxes"]["rail"], r["boxes"]["gnd"]
    if role == "rail":
        rp, gp = gp, rp
    lr, lg = env.local(rp.c), env.local(gp.c)
    ax = 0 if abs(lg[0] - lr[0]) >= abs(lg[1] - lr[1]) else 1
    half = env.hu if ax == 0 else env.hv
    mid = (lr[ax] + lg[ax]) / 2
    lo, hi = (-half, mid) if lr[ax] < lg[ax] else (mid, half)
    cu = (lo + hi) / 2
    d = env.u if ax == 0 else env.v
    c = (env.c[0] + cu * d[0], env.c[1] + cu * d[1])
    return Box(c, env.u, env.v, (hi - lo) / 2, env.hv) if ax == 0 else Box(c, env.u, env.v, env.hu, (hi - lo) / 2)


def _share_ok(a, b, role="gnd"):
    """Issue 216: two candidates on one ground site may stand together (pairs). Issue 229: role "rail", on one rail
    site; with part_gap (candidates with "crt_box") the courtyards CRT_MIN apart, every pad but the two on the shared
    via part_gap from the other's pads, a stub of the other net half part_gap from the other's courtyard; the two stubs
    into the shared via at least SHARE_ANGLE apart (DRC's corner_angle 134; issue 228 had 90)."""
    o = "rail" if role == "gnd" else "gnd"
    ra, rb = a[o]["site"], b[o]["site"]
    if ra is not None and rb is not None and tuple(ra) == tuple(rb):
        return False
    g = max(a["gap"], b["gap"])
    for x, y in ((a, b), (b, a)):
        for pad in ("rail", "gnd"):
            s = y[pad]["site"]
            if s is not None and y[pad]["net"] not in x["forbid"].get(tuple(s), frozenset([y[pad]["net"]])):
                return False
    exact = "crt_box" in a and "crt_box" in b
    if exact:
        g = max(g, a.get("part_gap") or 0.0, b.get("part_gap") or 0.0)
        if box_sep(a["crt_box"], b["crt_box"]) < CRT_MIN - EPS:
            return False
        for pa in ("rail", "gnd"):
            for pb in ("rail", "gnd"):
                if not pa == pb == role and box_dist(a["boxes"][pa], b["boxes"][pb]) < g - 1e-7:
                    return False
    else:
        ea, eb = a["court_box"], b["court_box"]
        if ea is None or eb is None or poly_dist(ea.corners(), eb.corners()) < g - EPS:
            return False
    ga, gb = a[role]["path"], b[role]["path"]
    if ga and gb and len(ga) > 1 and len(gb) > 1:
        # issue 228: two stubs into the shared via come in at SHARE_ANGLE or more to each other; at less, their copper
        # overlaps outside the via (issue 226 r2: C100 / R8 along one line, DRC track_angle 0 and 45 degrees) or DRC's
        # corner_angle of 134 degrees fails (issue 228 rb: four at 90 degrees)
        cmax = math.cos(math.radians(SHARE_ANGLE))
        for i, j in ((-1, -1), (0, 0), (0, -1), (-1, 0)):
            if math.hypot(ga[i][0] - gb[j][0], ga[i][1] - gb[j][1]) < 1e-6:
                pa, pb = ga[1 if i == 0 else -2], gb[1 if j == 0 else -2]
                va, vb = (pa[0] - ga[i][0], pa[1] - ga[i][1]), (pb[0] - gb[j][0], pb[1] - gb[j][1])
                if va[0] * vb[0] + va[1] * vb[1] > (cmax + 1e-6) * math.hypot(*va) * math.hypot(*vb):
                    return False
                break
    segs = lambda path: list(zip(path, path[1:])) if path else []
    for x, y in ((a, b), (b, a)):
        w = x["width"]
        for pad in ("rail", "gnd"):
            ss = segs(x[pad]["path"])
            if not ss:
                continue
            boxes = [_rail_half(y, role)] if pad == role else [y["court_box"]]
            others = [y[o]["path"]] if pad == role else [y["rail"]["path"], y["gnd"]["path"]]
            for box in boxes:
                if min(box.seg_dist(p, q) for p, q in ss) - w / 2 < g - EPS:
                    return False
            if exact and pad != role and min(y["crt_box"].seg_dist(p, q) for p, q in ss) - w / 2 < g / 2 - EPS:
                return False
            for path in others:
                for p2, q2 in segs(path):
                    if min(seg_seg(p, q, p2, q2) for p, q in ss) - (w + y["width"]) / 2 < g - EPS:
                        return False
    return True


def _envelope(rp, gp):
    """Issue 186, third round: the rectangle round both pads in the rail pad's axes (the body with [caps] gap)."""
    pts = [rp.local(q) for q in rp.corners() + gp.corners()]
    u0, u1 = min(p[0] for p in pts), max(p[0] for p in pts)
    v0, v1 = min(p[1] for p in pts), max(p[1] for p in pts)
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    c = (rp.c[0] + cu * rp.u[0] + cv * rp.v[0], rp.c[1] + cu * rp.u[1] + cv * rp.v[1])
    return Box(c, rp.u, rp.v, (u1 - u0) / 2, (v1 - v0) / 2)


def _cost(P, rp, gp, rail_xy, depth, far_k=1.0):
    """The cost of a position without its stubs: [cost] cap_ring when it reaches into the signal rings, cap_far per mm
    from its centre to the nearest ball of its rail (issue 229: times [caps] far's factor of its package)."""
    ring = min(depth(p) for p in rp.corners() + gp.corners()) < P.caps["signal_rings"] - EPS
    centre = ((rp.c[0] + gp.c[0]) / 2, (rp.c[1] + gp.c[1]) / 2)
    far = min(math.hypot(centre[0] - x, centre[1] - y) for x, y in rail_xy)
    return P.cost["cap_ring"] * ring + P.cost["cap_far"] * far_k * far


def _judge(B, P, T, t_i, theta, org, rp, gp, court, S, kind, rpath, L, S2, gkind, gpath, glen, widths, keep, clr, sites_near,
           site_xy, pinned, why, rail_xy, depth, rail_sites, far_k=1.0):
    """One position with one ground way: its record, or None (counted in `why`)."""
    rail, gnd = T["rail"], T["gnd"]
    width = None
    for w in widths:                                         # the stubs clear of the other pad
        if rpath and any(gp.seg_dist(a, b) < w / 2 + clr - EPS for a, b in zip(rpath, rpath[1:])):    # (232: bent too)
            continue
        if gpath and any(rp.seg_dist(a, b) < w / 2 + clr - EPS for a, b in zip(gpath, gpath[1:])):
            continue
        width = w
        break
    if width is None:
        why["stub too near the other pad"] += 1
        return None
    stubs = []
    if rpath:
        stubs.append((rail, rpath))
    if gpath:
        stubs.append((gnd, gpath))
    pts = rp.corners() + gp.corners() + court + [p for _, path in stubs for p in path]
    m = keep + width
    x0, y0 = min(p[0] for p in pts) - m, min(p[1] for p in pts) - m
    x1, y1 = max(p[0] for p in pts) + m, max(p[1] for p in pts) + m
    forbid = {}
    for q in sites_near(x0, y0, x1, y1):
        xy = site_xy[q]
        allowed = None
        for box, net in ((rp, rail), (gp, gnd)):
            if box.dist(xy) < keep - EPS:
                allowed = {net} if allowed is None else allowed & {net}
        for net, path in stubs:
            if any(seg_pt(xy, a, b) < keep + width / 2 - EPS for a, b in zip(path, path[1:])):
                allowed = {net} if allowed is None else allowed & {net}
        if in_poly(xy, court):
            allowed = {rail, gnd} if allowed is None else allowed & {rail, gnd}
        if allowed is not None:
            forbid[q] = frozenset(allowed)
    if rail not in forbid.get(S, {rail}) or gnd not in forbid.get(S2, {gnd}):
        why["its own via too near the other pad"] += 1
        return None
    for q, allowed in forbid.items():
        if q in pinned and pinned[q][1] not in allowed:
            why["pinned %s" % pinned[q][0]] += 1
            return None
    if (S in pinned and not (T.get("signal") and pinned[S][1] == rail)) or S2 in pinned:    # issue 186: its own signal ball's pin
        why["pinned %s" % pinned[S if (S in pinned and S2 not in pinned) or (S in pinned and not T.get("signal")) else S2][0]] += 1
        return None
    cp, cost = P.caps, P.cost
    corners = rp.corners() + gp.corners()
    ring = min(depth(p) for p in corners) < cp["signal_rings"] - EPS
    centre = ((rp.c[0] + gp.c[0]) / 2, (rp.c[1] + gp.c[1]) / 2)
    far = min(math.hypot(centre[0] - x, centre[1] - y) for x, y in rail_xy)
    dist = min(math.hypot(rp.c[0] - x, rp.c[1] - y) for x, y in rail_xy)
    stub_mm = L + glen
    c = cost["cap_ring"] * ring + cost["cap_stub"] * stub_mm + cost["cap_far"] * far_k * far
    if cost["cap_diag"] and theta % 90:                      # issue 186
        c += cost["cap_diag"]
    pad =lambda box, net, site, k, path, ln: {"centre": list(_r4(box.c)), "net": net, "site": list(site), "kind": k,
                                                "path": [list(_r4(p)) for p in path] if path else None, "len": round(ln, 4)}
    return {"theta": theta % 360, "pos": list(_r4(org)), "centre": list(_r4(centre)), "court": [tuple(_r4(p)) for p in court],
            "rail": pad(rp, rail, S, kind, rpath, L), "gnd": pad(gp, gnd, S2, gkind, gpath, glen),
            "boxes": {"rail": rp, "gnd": gp}, "forbid": forbid, "width": width, "ring": ring, "far": round(far, 4),
            "dist": round(dist, 4), "stub": round(stub_mm, 4), "cost": round(c, 6), "guard": sorted(rail_sites[S]),
            **({"signal": True} if T.get("signal") else {})}


def _touch(rec, T, site_xy, via_r):
    """Issue 220 (round 3): {"rail" / "gnd": the via sites of that pad's net, other than the candidate's own via of it,
    where a via's copper would overlap the pad}: a via of that net standing there is on the pad too (the fan-out check
    counts the pad on it), so [caps] per_via counts the candidate there as well (model._place_caps). A pad on its pad
    block (no via of its own, issue 196 part 2) has only these. Not for a signal = true part's rail (its signal ball's
    via). Issue 223 (K275) made the check count a pad on one via only: of the vias it meets, the one inside it, else
    the nearest to its centre (then by position). So a site that ranks after the part's own via (when that via meets
    the pad: "in", "touch") is never the one the pad is counted on and is left out; with a stub or on the block every
    met site may be (the check then counts the pad there, not at the stub's via)."""
    out = {}
    for role, net in (("rail", T["rail"]), ("gnd", T["gnd"])):
        if role == "rail" and T.get("signal"):
            continue
        own = rec[role]["site"]
        own = tuple(own) if own is not None else None
        box = rec["boxes"][role]
        rank = lambda q: (not box.inside(site_xy[q], -EPS), round(math.hypot(site_xy[q][0] - box.c[0], site_xy[q][1] - box.c[1]), 6),
                          site_xy[q])
        got = [q for q, al in rec["forbid"].items() if net in al and q != own and q in site_xy and box.dist(site_xy[q]) < via_r - EPS]
        if own is not None and own in site_xy and rec[role]["kind"] in ("in", "touch"):
            got = [q for q in got if rank(q) < rank(own)]
        if got:
            out[role] = sorted(got)
    return out


def _edges(rec, edge_at, pitch, track_keep, body_keep):
    """The cap layer's lattice edges a candidate closes (module docstring)."""
    pts = [p for b in rec["boxes"].values() for p in b.corners()] + list(rec["court"])
    x0, y0 = min(p[0] for p in pts) - track_keep - pitch, min(p[1] for p in pts) - track_keep - pitch
    x1, y1 = max(p[0] for p in pts) + track_keep + pitch, max(p[1] for p in pts) + track_keep + pitch
    stubs = [(rec[k]["path"], rec["width"]) for k in ("rail", "gnd") if rec[k]["path"]]
    out = []
    court = [tuple(p) for p in rec["court"]]
    cb = rec.get("court_box")
    for i in range(int(math.floor(x0 / pitch)), int(math.floor(x1 / pitch)) + 1):
        for j in range(int(math.floor(y0 / pitch)), int(math.floor(y1 / pitch)) + 1):
            for e, a, b in edge_at.get((i, j), ()):
                if any(box.seg_dist(a, b) < track_keep - EPS for box in rec["boxes"].values()) \
                        or any(seg_seg(a, b, p, q) < track_keep + w / 2 - EPS for path, w in stubs for p, q in zip(path, path[1:])) \
                        or (cb.seg_dist(a, b) if cb is not None else poly_seg(court, a, b)) < body_keep - EPS:
                    out.append(e)
    return sorted(set(out))
