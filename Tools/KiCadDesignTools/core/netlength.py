"""The length convention (spec #64 section J, decision tickets #35 / #36): how long a net, or a path of a net, is as
KiCad's DRC measures it. One function for routing (routing.busroute.routes.lengths), planning (planning.measure,
planning.plan) and rule generation (rules.len_rules); KiCad DRC is the independent judge (tests/len_rules).

    from Tools.KiCadDesignTools.core import netlength
    r = netlength.measure(tracks, vias, pads, via_h)
    r["length"]          track + via + die, mm (what a `length` / `skew` rule compares)
    r["track"], r["via"], r["die"], r["layers"]  {L: track mm}, r["fold"] (track after the in-pad / in-via folds minus
                         the drawn geometry), r["unmodelled"] (folds left as drawn, see below)
    netlength.layer_distance(stack, "F.Cu", "In3.Cu")    a via's height between two copper layers

Input (local or absolute mm, the same frame for all; coordinates are compared on the 1 nm grid, as KiCad does):
  tracks  [(layer, a, b)] straight segments and [(layer, a, m, b)] arcs (start, a point on the arc, end); layer: any
          name the via_h and order functions take (busroute's L1 .. Ln by default)
  vias    [((x, y), diameter)]
  pads    objects with .pos (x, y), .die (pad-to-die mm, 0 when absent), .inside (the pad's copper on its layers as
          KiCad's ERROR_INSIDE polygon [(x, y), ...], or None: no fold), .layers (a set of layer names, None = all)
  via_h   via_h(layer a, layer b) -> mm (layer_distance of the board's stackup)
  order   order(layer) -> its position top to bottom (default: the number of an L name)

What is counted (KiCad 10.0.8 LENGTH_DELAY_CALCULATION::CalculateLengthDetails with the DRC's options: optimise vias,
merge tracks, optimise traces in pads; tests/len_rules checks every rule against DRC):
  1. via height: each via spans the outermost layers among the tracks that end on it (an end exactly on its centre,
     or inside its circle) and the first copper layer of an SMD pad that holds it (a via in a pad; a through-hole
     pad's footprint side is not known here and is not added); one layer or none: 0.
     Height = via_h of the two layers (KiCad's BOARD_STACKUP::GetLayerDistance: everything between, an outer end
     copper whole, an inner end copper half; layer_distance below)
  2. tracks of one layer joined end to end where exactly two of them meet (vias and pads do not stop a join)
  3. a joined line that starts (or ends) inside a via's circle: from the via centre straight to where the line
     leaves the circle, then on as drawn (clipLineToVia)
  4. a joined line that starts (or ends) exactly on a pad's centre and inside its polygon: from the centre straight
     to where the line leaves the pad, then on as drawn (clipLineToPad); a bend inside a pad is so measured short
     (docs/tools.md K53)
  5. track = the folded lines (an arc: KiCad's radius times angle about KiCad's own centre, kicad_arc_centre, when
     `origin` is given; the exact circle without it); die = the pad-to-die of every pad given; length = track +
     via + die. The SoC side's in-package length enters only through its pads' die_length in the board (#35: written
     into the board's copy of the footprint; the memory side has none); this module adds what the board holds.
A fold that would start inside an arc (the line leaves the pad or via on an arc) is left as drawn and counted in
"unmodelled": KiCad's arc vertices are a polyline there; no tool of the chain draws arcs inside a pad or via.
A whole net (rules.len_rules) passes every item of the net, as DRC does; a path (busroute, planning) passes its own
items and the pads at its two ends.
"""
import math

NM = 1e6


def _k(p):
    """A point on KiCad's 1 nm grid (an int pair)."""
    return (int(round(p[0] * NM)), int(round(p[1] * NM)))


def _mm(q):
    return (q[0] / NM, q[1] / NM)


def default_order(layer):
    return int(layer[1:]) if isinstance(layer, str) and layer[:1] == "L" and layer[1:].isdigit() else 0


# ----------------------------------------------------------------------------------------------- stackup height
def layer_distance(stack, a, b):
    """Height KiCad adds to a length for a via between copper layers a and b (BOARD_STACKUP::GetLayerDistance).
    stack: [(copper layer name or None for a dielectric, thickness mm)] top to bottom. 0 for a == b."""
    if a == b:
        return 0.0
    names = [n for n, _ in stack]
    i, j = sorted((names.index(a), names.index(b)))
    h = 0.0
    for k in range(i, j + 1):
        n, th = stack[k]
        h += th / 2 if (k in (i, j) and n is not None and n not in ("F.Cu", "B.Cu")) else th
    return h


# ----------------------------------------------------------------------------------------------- geometry (nm)
def arc_center(a, m, b):
    """(centre, radius) of the circle through a, m, b (float points), or (None, None) when they are collinear."""
    ax, ay, bx, by, cx, cy = a[0], a[1], m[0], m[1], b[0], b[1]
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return None, None
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), math.hypot(ax - ux, ay - uy)


def _div(a, b):
    """a / b with IEEE semantics (C++ double division: x / 0 = +-inf, 0 / 0 = nan)."""
    if b != 0:
        return a / b
    if a == 0 or a != a:
        return math.nan
    return math.copysign(math.inf, a) * math.copysign(1.0, b)


def _floor(x):
    return math.floor(x) if math.isfinite(x) else x


def kicad_arc_centre(s, m, e):
    """The centre KiCad 10.0.8 gives the arc s -> m -> e (CalcArcCenter of libs/kimath/src/trigo.cpp, the VECTOR2I
    overload: points and result in integer nm of the board file, absolute). It snaps the centre to a 100 nm, else a
    10 nm grid when that lies within its own error estimate, so an arc's radius and angle (and its length in DRC)
    differ from the exact circle through the three points: up to about 50 nm on an arc of radius 0.09 mm."""
    S, M, E = [(float(p[0]), float(p[1])) for p in (s, m, e)]
    if max(S[0], M[0], E[0]) - min(S[0], M[0], E[0]) < 5.0 and max(S[1], M[1], E[1]) - min(S[1], M[1], E[1]) < 5.0:
        cx, cy = (S[0] + M[0] + E[0]) / 3.0, (S[1] + M[1] + E[1]) / 3.0
        return (_kiround(cx), _kiround(cy))
    y21, x21, y32, x32 = M[1] - S[1], M[0] - S[0], E[1] - M[1], E[0] - M[0]
    if (x21 == 0.0 and y32 == 0.0) or (y21 == 0.0 and x32 == 0.0):
        return (_kiround((S[0] + E[0]) / 2.0), _kiround((S[1] + E[1]) / 2.0))
    eps = 2.220446049250313e-16
    if x21 == 0.0:
        x21 = eps
    if x32 == 0.0:
        x32 = -eps
    aS, bS = _div(y21, x21), _div(y32, x32)
    daS = aS * math.hypot(_div(0.5, y21), _div(0.5, x21))
    dbS = bS * math.hypot(_div(0.5, y32), _div(0.5, x32))
    if aS == bS:
        if S == E:
            return (_kiround((S[0] + M[0]) / 2.0), _kiround((S[1] + M[1]) / 2.0))
        aS += eps
        bS -= eps
    if aS == 0.0:
        aS = 1e-10
    if bS == 0.0:
        bS = 1e-10
    r2 = 0.7071067811865476                                         # M_SQRT1_2
    sq = lambda *v: math.sqrt(sum(x * x for x in v))
    ab = aS * bS * (S[1] - E[1])
    dab = ab * sq(_div(daS, aS), _div(dbS, bS), _div(r2, S[1] - E[1]))
    bsm = bS * (S[0] + M[0])
    dbsm = bsm * sq(_div(dbS, bS), _div(r2, S[0] + M[0]))
    ame = aS * (M[0] + E[0])
    dame = ame * sq(_div(daS, aS), _div(r2, M[0] + E[0]))
    tw = 2 * (bS - aS)
    dtw = 2 * math.sqrt(dbS * dbS + daS * daS)
    num = ab + bsm - ame
    dnum = sq(dab, dbsm, dame)
    cx = _div(ab + bsm - ame, tw)
    dcx = cx * math.sqrt(_div(dnum, num) ** 2 + _div(dtw, tw) ** 2)
    ny = (S[0] + M[0]) / 2.0 - cx
    dny = math.sqrt(1.0 / 8.0 + dcx * dcx)
    first = _div(ny, aS)
    dfirst = first * math.sqrt(_div(dny, ny) ** 2 + _div(daS, aS) ** 2)
    cy = first + (S[1] + M[1]) / 2.0
    dcy = math.sqrt(dfirst * dfirst + 1.0 / 8.0)
    r100x, r100y = _floor((cx + 50.0) / 100.0) * 100.0, _floor((cy + 50.0) / 100.0) * 100.0
    r10x, r10y = _floor((cx + 5.0) / 10.0) * 10.0, _floor((cy + 5.0) / 10.0) * 10.0
    if abs(r100x - cx) < dcx and abs(r100y - cy) < dcy:
        cx, cy = r100x, r100y
    elif abs(r10x - cx) < dcx and abs(r10y - cy) < dcy:
        cx, cy = r10x, r10y
    return (_kiround(cx), _kiround(cy))


def _kiround(v):
    """KiROUND: to the nearest integer, halves away from zero."""
    return int(math.floor(v + 0.5)) if v >= 0 else -int(math.floor(-v + 0.5))


def kicad_arc_length(s, m, e):
    """An arc's length as KiCad 10.0.8 measures it (SHAPE_ARC::GetLength, PCB_ARC::GetLength): the radius from KiCad's
    centre (kicad_arc_centre) to the start, times the angle at that centre from start to end, the way the mid point
    turns. Points in integer nm, absolute; result in nm."""
    c = kicad_arc_centre(s, m, e)
    if tuple(s) == tuple(e):
        return 2 * math.pi * math.dist(s, c)
    r = math.hypot(s[0] - c[0], s[1] - c[1])
    t0 = math.degrees(math.atan2(s[1] - c[1], s[0] - c[0]))
    t1 = math.degrees(math.atan2(e[1] - c[1], e[0] - c[0]))
    ang = t1 - t0
    ccw = (e[0] - m[0]) * (s[1] - m[1]) - (e[1] - m[1]) * (s[0] - m[0]) > 0        # SHAPE_ARC::IsCCW
    if ccw and ang < 0:
        ang += 360.0
    elif not ccw and ang > 0:
        ang -= 360.0
    return abs(r * math.radians(ang))


def arc_length(a, m, b):
    """True length of the arc a -> m -> b (the chord when the points are collinear); any unit."""
    c, r = arc_center(a, m, b)
    if c is None:
        return math.dist(a, b)
    t0, t1, t2 = (math.atan2(p[1] - c[1], p[0] - c[0]) for p in (a, m, b))
    sweep = (t2 - t0) % (2 * math.pi)
    if (t1 - t0) % (2 * math.pi) > sweep:
        sweep = 2 * math.pi - sweep
    return sweep * r


def _elem_len(e, org=None):
    """Length of an element in nm: a segment as drawn; an arc as KiCad measures it when `org` (the frame's origin in
    the board file, integer nm) is given, else the exact circle."""
    if len(e) == 2:
        return math.dist(e[0], e[-1])
    if org is None:
        return arc_length(*e)
    return kicad_arc_length(*[(p[0] + org[0], p[1] + org[1]) for p in e])


def _inside_poly(p, poly):
    """p strictly inside the polygon (a point on an edge is outside, as KiCad's Contains)."""
    x, y = p
    n = len(poly)
    inside = False
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        cr = (x2 - x1) * (y - y1) - (y2 - y1) * (x - x1)
        if cr == 0 and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            return False
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _seg_cross(p, q, a, b):
    """Intersection point of segments p-q and a-b (floats), or None."""
    r = (q[0] - p[0], q[1] - p[1])
    s = (b[0] - a[0], b[1] - a[1])
    den = r[0] * s[1] - r[1] * s[0]
    if den == 0:
        return None
    t = ((a[0] - p[0]) * s[1] - (a[1] - p[1]) * s[0]) / den
    u = ((a[0] - p[0]) * r[1] - (a[1] - p[1]) * r[0]) / den
    if -1e-12 <= t <= 1 + 1e-12 and -1e-12 <= u <= 1 + 1e-12:
        return (p[0] + t * r[0], p[1] + t * r[1])
    return None


def _poly_exit(out_pt, in_pt, poly):
    """Where the segment from the outside vertex to the inside one meets the polygon's outline: the first edge (in
    outline order) that it crosses, as SHAPE_POLY_SET::Collide(SEG) reports it."""
    n = len(poly)
    for i in range(n):
        x = _seg_cross(out_pt, in_pt, poly[i], poly[(i + 1) % n])
        if x is not None:
            return (int(round(x[0])), int(round(x[1])))
    return None


def _circle_exit(out_pt, in_pt, c, r):
    """Of the points where segment out_pt-in_pt meets the circle, the one nearest out_pt (SHAPE_CIRCLE::Intersect)."""
    dx, dy = in_pt[0] - out_pt[0], in_pt[1] - out_pt[1]
    fx, fy = out_pt[0] - c[0], out_pt[1] - c[1]
    A = dx * dx + dy * dy
    if A == 0:
        return None
    B = 2 * (fx * dx + fy * dy)
    C = fx * fx + fy * fy - r * r
    disc = B * B - 4 * A * C
    if disc < 0:
        return None
    sq = math.sqrt(disc)
    ts = [t for t in ((-B - sq) / (2 * A), (-B + sq) / (2 * A)) if -1e-12 <= t <= 1 + 1e-12]
    if not ts:
        return None
    t = min(ts)
    return (int(round(out_pt[0] + t * dx)), int(round(out_pt[1] + t * dy)))


# ----------------------------------------------------------------------------------------------- lines
class _Line:
    """A joined line of one layer: elements [(a, b) | (a, m, b)] in nm, end to end."""
    __slots__ = ("layer", "el")

    def __init__(self, layer, el):
        self.layer, self.el = layer, el

    def start(self):
        return self.el[0][0]

    def end(self):
        return self.el[-1][-1]

    def verts(self):
        return [e[0] for e in self.el] + [self.el[-1][-1]]

    def reverse(self):
        self.el = [tuple(reversed(e)) for e in reversed(self.el)]

    def length(self, org=None):
        return sum(_elem_len(e, org) for e in self.el) / NM


def _rev(e):
    return tuple(reversed(e))


def _merge(lines):
    """KiCad's mergeLines: join lines of one layer at a point where exactly two of them end."""
    at = {}
    for i, ln in enumerate(lines):
        at.setdefault((ln.layer, ln.start()), []).append(i)
        at.setdefault((ln.layer, ln.end()), []).append(i)
    used = [False] * len(lines)
    out = []
    for i, ln in enumerate(lines):
        if used[i]:
            continue
        used[i] = True
        chain = _Line(ln.layer, list(ln.el))
        for side in ("end", "start"):
            while True:
                p = chain.end() if side == "end" else chain.start()
                ids = at.get((chain.layer, p), [])
                if len(ids) != 2:
                    break
                o = [j for j in ids if not used[j]]
                if len(o) != 1:
                    break
                j = o[0]
                el = list(lines[j].el)
                if side == "end":
                    if lines[j].start() != p:
                        el = [_rev(e) for e in reversed(el)]
                    chain.el += el
                else:
                    if lines[j].end() != p:
                        el = [_rev(e) for e in reversed(el)]
                    chain.el = el + chain.el
                used[j] = True
        out.append(chain)
    return out


def _clip(line, from_start, inside, exit_pt, centre):
    """Fold the end of `line` that lies inside a shape: from `centre` straight to where the line leaves the shape,
    then on from the first vertex outside. -> "folded", "unchanged" or "arc" (left as drawn: leaves on an arc)."""
    if not from_start:
        line.reverse()
    try:
        v = line.verts()
        k = next((i for i in range(1, len(v)) if not inside(v[i])), None)
        if k is None:
            return "unchanged"
        if len(line.el[k - 1]) == 3:
            return "arc"
        x = exit_pt(v[k], v[k - 1])
        head = [(centre, x), (x, v[k])] if x is not None else [(centre, v[k])]
        line.el = [e for e in head if e[0] != e[1]] + line.el[k:]
        return "folded"
    finally:
        if not from_start:
            line.reverse()


# ----------------------------------------------------------------------------------------------- the measure
def measure(tracks, vias, pads, via_h, order=default_order, origin=None):
    """The length of the given items as KiCad's DRC counts them (module text). -> dict (mm).
    origin: where the frame's (0, 0) lies in the board file (mm); with it an arc is measured from KiCad's own centre
    (kicad_arc_centre, which depends on the absolute position), without it on the exact circle (they differ by up to
    about 50 nm on an arc of radius 0.09 mm)."""
    org = None if origin is None else _k(origin)
    lines = []
    for t in tracks:
        layer, pts = t[0], [_k(p) for p in t[1:]]
        if pts[0] == pts[-1] and len(pts) == 2:
            continue
        lines.append(_Line(layer, [tuple(pts)]))
    drawn = sum(ln.length(org) for ln in lines)
    vs = [(_k(p), d * NM / 2) for p, d in vias]
    pd = [(p, _k(p.pos)) for p in pads]
    # 1. via heights from the layers of the lines ending on each via (before the join, as KiCad)
    via_mm = 0.0
    for c, r in vs:
        span = set()
        for ln in lines:
            for q in (ln.start(), ln.end()):
                if q == c or (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2 <= r * r:
                    span.add(ln.layer)
        for p, q in pd:
            poly = getattr(p, "inside", None)
            if q == c or (poly and _inside_poly(c, [_k(v) for v in poly])):
                lay = getattr(p, "layers", None)
                if lay:                                     # an SMD pad: its first copper layer (a through-hole
                    span.add(min(lay, key=order))           # pad's footprint side is not known here: not added)
                break
        if len(span) >= 2:
            via_mm += via_h(min(span, key=order), max(span, key=order))
    # 2. join
    lines = _merge(lines)
    unmodelled = 0
    # 3. vias
    for c, r in vs:
        ins = lambda q, c=c, r=r: (q[0] - c[0]) ** 2 + (q[1] - c[1]) ** 2 <= r * r
        ex = lambda o, i, c=c, r=r: _circle_exit(o, i, c, r)
        for ln in lines:
            if ins(ln.start()):
                unmodelled += _clip(ln, True, ins, ex, c) == "arc"
            elif ins(ln.end()):
                unmodelled += _clip(ln, False, ins, ex, c) == "arc"
    # 4. pads
    for p, c in pd:
        poly = getattr(p, "inside", None)
        if not poly:
            continue
        P = [_k(v) for v in poly]
        lay = getattr(p, "layers", None)
        ins = lambda q, P=P: _inside_poly(q, P)
        ex = lambda o, i, P=P: _poly_exit(o, i, P)
        for ln in lines:
            if (ln.start() != c and ln.end() != c) or (lay is not None and ln.layer not in lay):
                continue
            if ins(ln.start()):
                unmodelled += _clip(ln, True, ins, ex, c) == "arc"
            elif ins(ln.end()):
                unmodelled += _clip(ln, False, ins, ex, c) == "arc"
    layers = {}
    for ln in lines:
        layers[ln.layer] = layers.get(ln.layer, 0.0) + ln.length(org)
    track = sum(layers.values())
    die = sum(float(getattr(p, "die", 0.0) or 0.0) for p in pads)
    return {"length": track + via_mm + die, "track": track, "via": via_mm, "die": die, "layers": layers,
            "fold": track - drawn, "unmodelled": unmodelled}


def polyline(layer, pts):
    """The segments of a polyline as tracks for measure()."""
    return [(layer, a, b) for a, b in zip(pts, pts[1:])]
