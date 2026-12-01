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
  5. track = the folded lines (arcs by their true length); die = the pad-to-die of every pad given; length = track +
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


def _elem_len(e):
    return math.dist(e[0], e[-1]) if len(e) == 2 else arc_length(*e)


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

    def length(self):
        return sum(_elem_len(e) for e in self.el) / NM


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
def measure(tracks, vias, pads, via_h, order=default_order):
    """The length of the given items as KiCad's DRC counts them (module text). -> dict (mm)."""
    lines = []
    for t in tracks:
        layer, pts = t[0], [_k(p) for p in t[1:]]
        if pts[0] == pts[-1] and len(pts) == 2:
            continue
        lines.append(_Line(layer, [tuple(pts)]))
    drawn = sum(ln.length() for ln in lines)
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
        layers[ln.layer] = layers.get(ln.layer, 0.0) + ln.length()
    track = sum(layers.values())
    die = sum(float(getattr(p, "die", 0.0) or 0.0) for p in pads)
    return {"length": track + via_mm + die, "track": track, "via": via_mm, "die": die, "layers": layers,
            "fold": track - drawn, "unmodelled": unmodelled}


def polyline(layer, pts):
    """The segments of a polyline as tracks for measure()."""
    return [(layer, a, b) for a, b in zip(pts, pts[1:])]
