"""The routes format, and how a route becomes board copper.

A route is, per net, a list of pieces from one pad to another:

    ROUTES = {"FMC_D10": [("L1", ["U201.N11", (15.275, 15.575)]),      # a track piece: layer, points
                          ("via", (15.275, 15.575)),                    # or ("via", (x, y), (diameter, drill))
                          ("L4", [(15.275, 15.575), (19.1, 15.575), (22.225, 18.7)]), ...]}

Points are local mm on the 0.1 um grid; a string is a pad: "REF.PAD", or "REF" = the net's only pad on
that part. Each piece starts where the one before ended; layers change only at a via; segments are exactly
0/45/90 degrees and corners exactly 45 degrees.

A net may instead take a list of such chains, each from a pad to wherever it ends (short ties of power and
ground pads to their vias; with OPEN_ENDS a chain may end in the open, e.g. at a via):

    ROUTES = {"GND": [[("L1", ["C101.2", (4.0, 2.0)]), ("via", (4.0, 2.0), (0.45, 0.2))],
                      [("L1", ["C102.2", (6.0, 2.0)], 0.2), ("via", (6.0, 2.0), (0.45, 0.2))]]}

A net with three pads or more: one chain through the middle pads (a pad string inside the point list: a daisy
chain), or several chains where a branch starts or ends on a pad or on a POINT of another chain of the net (a point of
its track piece on the same layer, or one of its vias), never between two of its points (put a point there). Where
three tracks meet, RTE-11 wants a pad centre or a declared via (DRC's corner_angle compares every two tracks that meet:
a fork on the line is a CORNER finding, one at a via a NOTE):

    ROUTES = {"TEE": [[("L1", ["U1.F15", (19.5, 10.7), (22.2, 8.0), (24.0, 8.0), (24.6, 8.6), (24.6, 9.0)]), ("via", (24.6, 9.0))],
                      [("L3", [(24.6, 9.0), (24.0, 9.0), (23.8, 9.2)]), ("via", (23.8, 9.2)), ("L1", [(23.8, 9.2), "U2.A1"])],
                      [("L3", [(24.6, 9.0), (25.2, 9.0), (25.4, 9.2)]), ("via", (25.4, 9.2)), ("L1", [(25.4, 9.2), "U2.A3"])]]}

(a via must join two layers: a via with tracks on one layer only is DRC's via_dangling.)

Without OPEN_ENDS the chains together must join every pad of the net into one piece (PATH findings say which pad is
not reached, or which pads are left in separate pieces). The length (lengths below) is the whole net's, as KiCad's
DRC measures a net with branches: every track and via of it, the pad-to-die of every pad it reaches.

A track piece may carry a third element, its width outside the rule areas (default: the net class width); for
a net of a class in Profile.area_free_classes (PROFILE = {"area_free_classes": ["PWR"]}) that width holds inside
the rule areas too.

Track width and via size are NOT written (profile C): inside a rule area, and for `extend` (0.3 mm) of
straight beyond its edge, a track is the area's in-area width (Profile.area(name).w, the narrowest of the area's
range: profile C 0.09; each rule area its own since issue 130); elsewhere it has its net class width. The cut is on
the straight, never at a bend, and a thin piece always touches the area itself (a 0.09 piece that does not
is a DRC width error). A via is the area's (0.30 / 0.15 in profile C) only when all of it is inside a rule area.
"""
import math
from Tools.KiCadDesignTools.core import netlength
from .geom import RouteError, ipt, dir_of, turn, shape_errors, sharp_errors, clip, in_rect, pt_seg, R2


def F(kind, text, net=None, at=None, **kw):
    """A finding. kind decides whether it stops a build (see checks.HARD)."""
    d = {"kind": kind, "net": net, "text": text, "at": [round(at[0], 4), round(at[1], 4)] if at else None}
    d.update(kw)
    return d


def _on_grid(p):
    """A pad centre snapped to the 0.1 um grid when it is within 10 nm of it (KiCad leaves some pads of rotated
    footprints 1 nm off, e.g. 132.649999 mm); farther off it is returned unchanged and ipt() refuses it."""
    q = tuple(round(v, 4) for v in p)
    return q if all(abs(a - b) < 1e-5 for a, b in zip(p, q)) else tuple(p)


def resolve(board, profile, routes, open_ok=False):
    """-> ({net: [piece]}, findings). piece = ("L1", [(x, y), ...][, width]) | ("via", (x, y), size or None).
    A net given as several chains comes out as the chains' pieces one after the other.
    Raises RouteError for what cannot be read at all (unknown pad, unknown layer, off-grid coordinate)."""
    out, finds = {}, []
    for net, given in routes.items():
        if net not in board.nets:
            raise RouteError("%s: no such net on the board" % net)
        chains = given if given and isinstance(given[0], list) else [given]
        res = [_chain(board, profile, net, pieces, finds) for pieces in chains]
        out[net] = [pc for r in res for pc in r]
        _ends(board, net, res, finds, open_ok)
    return out, finds


def _junction(chains, p, layer, vias=()):
    """Where point p (an end of a chain on `layer`) lies on the other chains of its net: "point" (a point of a track
    piece on that layer, or a via; at a via of the net (`vias`, nm keys) a point on any layer), "between" (on a track
    piece of that layer between two of its points), or None."""
    k = netlength._k(p)
    if k in vias:                                           # at a via of the net any layer joins
        layer = None
    between = False
    for res in chains:
        for pc in res:
            if pc[0] == "via":
                if netlength._k(pc[1]) == k:
                    return "point"
                continue
            if any(netlength._k(q) == k for q in pc[1]) and layer in (None, pc[0]):
                return "point"
            if pc[0] != layer:
                continue
            between = between or any(pt_seg(p, a, c)[0] < 1e-7 for a, c in zip(pc[1], pc[1][1:]))
    return "between" if between else None


def _forks(board, net, chains, finds):
    """Forks: points where three or more tracks of the net meet (RTE-11: a fork only at a pad centre, or at a via that
    DESIGN.md's topology table declares). KiCad's track_angle rule (`corner_angle`, min 134 degrees) compares every two
    tracks of one layer that meet, on a line and at a via (docs/tools.md K42, K62), and three tracks always have two less
    than 134 degrees apart: three on one layer at a point is a DRC error (tests/busroute, case tee_track). On a line:
    CORNER. At a via (the tracks of all layers counted): a NOTE, whether it is declared is not checked here (the trunk
    on one layer and two branches opposite each other on another pass DRC: case tee). At a pad centre: nothing."""
    pads = {netlength._k(_on_grid(q.pos)) for q in board.net_pads(net)}
    dirs, vias = {}, set()
    for res in chains:
        for pc in res:
            if pc[0] == "via":
                vias.add(netlength._k(pc[1]))
                continue
            for a, c in zip(pc[1], pc[1][1:]):
                if math.dist(a, c) > 1e-9:
                    dirs.setdefault((pc[0], netlength._k(a)), []).append(math.atan2(c[1] - a[1], c[0] - a[0]))
                    dirs.setdefault((pc[0], netlength._k(c)), []).append(math.atan2(a[1] - c[1], a[0] - c[0]))
    for k in sorted(vias - pads):                           # at a via the tracks of every layer meet
        ds = {lay: d for (lay, q), d in dirs.items() if q == k}
        n = sum(len(d) for d in ds.values())
        if n >= 3:
            p = netlength._mm(k)
            finds.append(F("NOTE", "%d tracks fork at the via at (%.4f, %.4f) (%s): a fork at a via only where DESIGN.md declares it "
                           "(RTE-11)" % (n, p[0], p[1], ", ".join("%d on %s" % (len(d), lay) for lay, d in sorted(ds.items()))), net, p))
    for (lay, k), ds in sorted(dirs.items()):
        if len(ds) < 3 or k in pads or k in vias:
            continue
        worst = min(abs(math.degrees(math.remainder(x - y, 2 * math.pi))) for i, x in enumerate(ds) for y in ds[i + 1:])
        p = netlength._mm(k)
        finds.append(F("CORNER", "%d tracks fork on %s at (%.4f, %.4f) on the line, two of them %.0f degrees apart: a fork only at a pad "
                       "centre or a declared via (RTE-11); DRC's track_angle compares every two" % (len(ds), lay, p[0], p[1], worst), net, p, layer=lay))


def _ends(board, net, chains, finds, open_ok):
    """The ends of a net's chains and what they join. Each chain starts and ends on a pad of the net or on a point of
    another chain of the net (a branch: a point of a track piece on the same layer, or a via). Without OPEN_ENDS the
    chains together join every pad of the net into one (a net with three pads and more: branches, or one chain through
    the middle pads)."""
    pads = board.net_pads(net)
    at_pad = lambda p: [q.name for q in pads if math.dist(_on_grid(q.pos), p) < 1e-7]
    kind = "OPEN" if open_ok else "PATH"
    n0 = len(finds)
    vias = {netlength._k(pc[1]) for res in chains for pc in res if pc[0] == "via"}
    for ci, res in enumerate(chains):
        tr = [p for p in res if p[0] != "via"]
        others = chains[:ci] + chains[ci + 1:]
        first, last = tr[0][1][0], tr[-1][1][-1]
        a, b = at_pad(first), at_pad(last)
        for which, p, lay, hit in (("start", first, tr[0][0], a), ("end", last, tr[-1][0], b)):
            if hit:
                continue
            j = _junction(others, p, lay, vias)
            if j == "point":
                continue
            if j == "between":
                finds.append(F("PATH", "the route %ss at %s on a track of the net but between two of its points: a branch joins at a "
                               "point of the other route (add the point there)" % (which, p), net, p))
            else:
                finds.append(F(kind, "the route does not %s on a pad of the net (%ss at %s)" % (which, which, p), net, p))
        if a and b and a == b:
            finds.append(F("PATH", "the route starts and ends on the same pad %s" % a[0], net, first))
    ended = len(finds) > n0                                 # an end already reported says enough about this net
    _forks(board, net, chains, finds)
    if open_ok or ended:
        return
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    pts = {}                                                # point -> the copper layers the route has there
    for res in chains:
        for pc in res:
            if pc[0] == "via":
                pts.setdefault(netlength._k(pc[1]), set()).add(None)
                continue
            ks = [netlength._k(q) for q in pc[1]]
            for k in ks:
                pts.setdefault(k, set()).add(pc[0])
            for u, v in zip(ks, ks[1:]):
                parent[find((pc[0], u))] = find((pc[0], v))
    for k, lays in pts.items():
        if None in lays:                                    # a via joins every layer the route has at its centre
            for lay in lays - {None}:
                parent[find((lay, k))] = find((None, k))
    reached = {}
    for q in pads:
        k = netlength._k(_on_grid(q.pos))
        for lay in pts.get(k, ()):
            if lay is None or q.layers is None or lay in q.layers:
                parent[find(("pad", q.name, id(q)))] = find((lay, k))
                reached[q.name] = find(("pad", q.name, id(q)))
    names = sorted({q.name for q in pads})
    miss = [n for n in names if n not in reached]
    roots = {}
    for q in pads:
        if q.name in reached:
            roots.setdefault(find(("pad", q.name, id(q))), []).append(q.name)
    if miss:
        finds.append(F("PATH", "the route does not reach %s of the net's %d pads: %s" % ("one" if len(miss) == 1 else len(miss), len(names), " ".join(miss)), net,
                       next(q.pos for q in pads if q.name == miss[0])))
    if len(roots) > 1:
        parts = sorted(sorted(set(v)) for v in roots.values())
        finds.append(F("PATH", "the route falls apart into %d pieces: %s" % (len(parts), " | ".join(" ".join(p) for p in parts)), net,
                       next(q.pos for q in pads if q.name == parts[1][0])))


def _chain(board, profile, net, pieces, finds):
    """The pieces of one chain of a net, resolved; findings are appended to `finds`."""
    res, where, layer, ends = [], None, None, []
    for pc in pieces:
        if pc[0] == "via":
            xy = (float(pc[1][0]), float(pc[1][1])); ipt(xy)
            if where is None or math.dist(where, xy) > 1e-7:
                finds.append(F("PATH", "via at %s is not at the end of the piece before it (%s)" % (xy, where), net, xy))
            res.append(("via", xy, tuple(pc[2]) if len(pc) > 2 and pc[2] else None))
            layer = None
            continue
        lay, width = pc[0], (pc[2] if len(pc) > 2 else None)
        if lay not in board.cu:
            raise RouteError("%s: unknown layer %r (the board has %s)" % (net, lay, " ".join(board.layers)))
        if lay in getattr(board, "planes", ()):
            raise RouteError("%s: %s is a plane layer (type power in the board's layer table): no tracks there" % (net, lay))
        pts = []
        for k, p in enumerate(pc[1]):
            if isinstance(p, str):
                try:
                    pad = board.pad(p, net)
                except KeyError as e:
                    raise RouteError("%s: %s" % (net, e.args[0]))
                if pad.net != net:
                    finds.append(F("PATH", "%s is a pad of net %s" % (pad.name, pad.net or "(none)"), net, pad.pos))
                if pad.layers is not None and lay not in pad.layers:
                    finds.append(F("PATH", "pad %s is not on %s" % (pad.name, lay), net, pad.pos))
                ends.append((pad.name, len(res), k))
                p = _on_grid(pad.pos)
            pts.append((float(p[0]), float(p[1])))
        ip = [ipt(p) for p in pts]
        if where is not None and math.dist(where, pts[0]) > 1e-7:
            finds.append(F("PATH", "piece on %s starts at %s but the net was at %s" % (lay, pts[0], where), net, pts[0], layer=lay))
        if layer is not None:
            finds.append(F("PATH", "two track pieces in a row without a via (%s then %s)" % (layer, lay), net, pts[0]))
        for kind, text, at in shape_errors(ip, profile.min_seg) + sharp_errors(ip, profile.chamfer):
            finds.append(F(kind, text, net, at, layer=lay))
        res.append((lay, pts) if width is None else (lay, pts, float(width)))
        where, layer = pts[-1], lay
    tr = [p for p in res if p[0] != "via"]
    if not tr:
        raise RouteError("%s: the route has no track piece" % net)
    for k, pc in enumerate(res):                        # change of direction across a via (RTE-11)
        if pc[0] == "via" and 0 < k < len(res) - 1 and res[k - 1][0] != "via" and res[k + 1][0] != "via":
            d1 = dir_of(ipt(res[k - 1][1][-2]), ipt(res[k - 1][1][-1])) if len(res[k - 1][1]) > 1 else None
            d2 = dir_of(ipt(res[k + 1][1][0]), ipt(res[k + 1][1][1])) if len(res[k + 1][1]) > 1 else None
            if d1 and d2 and turn(d1, d2) >= 2:
                finds.append(F("VIATURN", "the track turns %d degrees across the via at %s" % (45 * turn(d1, d2), pc[1]), net, pc[1]))
    return res


def area_widths(profile, areas):
    """{area name: its in-area track width} of the rule areas `areas` (issue 130: each area its own, Profile.area)."""
    return {n: profile.area(n).w for n in areas}


def split_widths(pts, areas, w_in, w_out, extend, min_seg):
    """[(a, c, width)] for one layer piece: thin inside the rule areas and `extend` of track beyond them. w_in: the
    in-area width, one for every area or {area name: width} (issue 130); an area whose width is not below w_out
    leaves the track at w_out. Two areas of different widths whose thin stretches meet on one segment: RouteError."""
    out = []
    win = w_in if isinstance(w_in, dict) else {n: w_in for n in areas}
    if all(win[n] >= w_out - 1e-9 for n in areas):
        return [(a, c, w_out) for a, c in zip(pts, pts[1:])]
    for a, c in zip(pts, pts[1:]):
        L = math.dist(a, c)
        thin = []
        for n, R in areas.items():
            if win[n] >= w_out - 1e-9:
                continue
            iv = clip(a, c, R)
            if iv:
                thin.append([max(0.0, iv[0] * L - extend), min(L, iv[1] * L + extend), win[n], n])
        thin.sort()
        merged = []
        for iv in thin:
            if merged and iv[0] <= merged[-1][1] + min_seg + 1e-9:   # a wide gap under min_seg is not worth two width changes
                if abs(iv[2] - merged[-1][2]) > 1e-9:
                    raise RouteError("a track from %s to %s runs from rule area %s (width %g) into %s (width %g) within %g "
                                     "mm: no room to change width between them" % (a, c, merged[-1][3], merged[-1][2], iv[3], iv[2], extend))
                merged[-1][1] = max(merged[-1][1], iv[1])
            else:
                merged.append(iv)
        cuts = []
        for iv in merged:                                   # a cut closer than min_seg to a route point moves onto it
            s0 = 0.0 if iv[0] < min_seg + 1e-6 else iv[0]
            s1 = L if L - iv[1] < min_seg + 1e-6 else iv[1]
            cuts.append((s0, s1, iv[2]))
        ux, uy = (c[0] - a[0]) / L, (c[1] - a[1]) / L
        k = R2 if abs(ux) > 1e-9 and abs(uy) > 1e-9 else 1.0

        def at(s):                                          # the point at arclength s, on a 1 um grid and exactly on the line
            if s <= 0.0:
                return a
            if s >= L:
                return c
            st = round(s / k * 1000) / 1000
            sx = (ux > 1e-9) - (ux < -1e-9)
            sy = (uy > 1e-9) - (uy < -1e-9)
            return (round(a[0] + sx * st, 6), round(a[1] + sy * st, 6))
        pos = 0.0
        for s0, s1, w in cuts:
            if s0 > pos:
                out.append((at(pos), at(s0), w_out))
            out.append((at(s0), at(s1), w))
            pos = s1
        if pos < L:
            out.append((at(pos), c, w_out))
    return out


def via_size(profile, areas, net, p):
    """(diameter, drill) of a via at p: the rule area's own (Profile.area, issue 130) when all of the via is inside
    one, else the net class's."""
    for n, R in areas.items():
        v = profile.area(n).via
        if in_rect(p, R, -v[0] / 2):
            return tuple(v)
    return tuple(profile.via_out(net))


def area_of(areas, p, grow=0.0):
    """The name of the rule area (of {name: rect}) that holds p, each rectangle grown by `grow` (geom.in_rect); None
    when none does."""
    return next((n for n, R in areas.items() if in_rect(p, R, grow)), None)


def expand(board, profile, resolved, extras=()):
    """-> (segs [(net, layer, a, c, width)], vias [(net, p, diameter, drill, owned)]) in a fixed order."""
    areas = board.rule_areas(profile.area_names)
    segs, vias = [], []
    for net in sorted(resolved):
        for pc in resolved[net]:
            if pc[0] == "via":
                d, h = pc[2] or via_size(profile, areas, net, pc[1])
                vias.append((net, pc[1], d, h, True))
            else:
                given = pc[2] if len(pc) > 2 and pc[2] else None
                w_out = given or profile.width(net)
                free = given and profile.net_class(net) in profile.area_free_classes
                w_in = {n: w_out if free else min(w, w_out) for n, w in area_widths(profile, areas).items()}
                segs += [(net, pc[0], a, c, w) for a, c, w in split_widths(pc[1], areas, w_in, w_out, profile.extend, profile.min_seg)]
    for net, p in extras:
        d, h = via_size(profile, areas, net, p)
        vias.append((net, (float(p[0]), float(p[1])), d, h, False))
    return segs, vias


def lengths(board, resolved, vias=()):
    """{net: {"length", "track", "via_mm", "die", "fold", "vias", "layers": {L: mm}, "direct", "ends", "pads"}}: the
    length convention (core.netlength, what DRC measures) of the routed pieces: track centre lines with a bend inside an
    end pad (or a via) folded as KiCad does, every via the height between the layers it joins (a via that does not
    change layer adds nothing but is counted), and the pad-to-die of the net's pads the route reaches (a point of a
    track piece on the pad's centre: its ends, or the middle of a daisy chain). A net with branches is measured whole,
    as DRC measures it. direct / ends: the 0/45/90 distance between the route's first and last point, or with three
    pads and more reached, between the two of them farthest apart; pads: the pads reached.
    vias: expand()'s [(net, p, diameter, drill, owned)] (a via's circle for the fold; without them no via fold)."""
    out = {}
    dia = {(n, netlength._k(p)): d for (n, p, d, *_rest) in vias}
    for net, pieces in resolved.items():
        tracks, vs, ends = [], [], set()
        for pc in pieces:
            if pc[0] == "via":
                d = pc[2][0] if len(pc) > 2 and pc[2] else dia.get((net, netlength._k(pc[1])), 0.0)
                vs.append((pc[1], d))
                continue
            tracks += netlength.polyline(pc[0], pc[1])
            ends.update(netlength._k(q) for q in pc[1])     # a pad in the middle of a chain (a daisy chain) counts too
        pads = [p for p in board.net_pads(net) if netlength._k(_on_grid(p.pos)) in ends]
        m = netlength.measure(tracks, vs, pads, board.via_height)
        tr = [p for p in pieces if p[0] != "via"]
        oct_ = lambda a, c: max(abs(a[0] - c[0]), abs(a[1] - c[1])) - min(abs(a[0] - c[0]), abs(a[1] - c[1])) + min(abs(a[0] - c[0]), abs(a[1] - c[1])) * R2
        at = sorted({_on_grid(p.pos) for p in pads})
        if len(at) > 2:                                     # three pads and more: the two farthest apart
            a, c = max(((a, c) for i, a in enumerate(at) for c in at[i + 1:]), key=lambda ac: (oct_(*ac), ac))
        else:
            a, c = tr[0][1][0], tr[-1][1][-1]
        out[net] = {"length": round(m["length"], 4), "track": round(m["track"], 4), "via_mm": round(m["via"], 4),
                    "die": round(m["die"], 4), "fold": round(m["fold"], 4), "vias": len(vs),
                    "layers": {k: round(v, 4) for k, v in sorted(m["layers"].items())},
                    "direct": round(oct_(a, c), 4), "ends": [list(a), list(c)], "pads": len(pads)}
    return out
