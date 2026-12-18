"""BGA fan-out, the supplies' copper under the part (issue 196): the copper blocks of fan.toml [[bga.<ref>.block]] as
regions, the power channels with mode = "one_side", and the widest way out of every via of a supply through its
block. Pure Python (no numpy, no scipy: KiCad's own python runs the geometry step and the fan-out check).

The block (data.py's docstring has the keys): a net's entries on one layer are one region, the union of their
rectangles (`rects`, `rect`) and polygons (`poly`); where it borders another net's region on that layer each side
keeps half of the larger `gap` away from the common edge. The region ends at the field's edge (the rectangle through
the outermost row of via sites): beyond it the plane is open, so the block's edges there do not count.

The widest way out (`widest`): the copper of the region less a hole round every via of another net (the via's pad
plus the clearance, or its hole plus the hole to copper, the larger: the rule area's values, or on the board each
via's own size); for each via of the net the widest strip of copper that joins it to the field's edge, i.e. the
bottleneck of the best way. Counted on the half-pitch lattice (the ball positions, the via sites and the points
between them; straight and diagonal steps): a step's width is twice the least distance from its segment to a hole or
to the region's edge. A gap between two vias is so the centre distance less the two holes' radii, exactly (both
centres on the lattice, the gap's middle a point of it); where the block's edge lies off that lattice the width may
come out lower by that offset. A via counts as joined to a strip whose centre line comes within its pad plus half
the strip's width. Widths above CAP are reported as CAP.

The one-sided channel (`one_side`): of the two rows of via sites beside the empty row or column, one may hold vias of
other nets (any: signal balls, plan-only balls' planned ones, plane balls, supplies that leave as tracks, the vias filled in last); the
other holds none but the channel's net's own. The solver picks the side (model.py `_one_side`); `must` refuses a
channel both of whose sides hold a ball that cannot do without them.
"""
import collections, heapq, math

CAP = 3.0             # mm: a width at least this is reported as CAP
EPS = 1e-9


# ---------------------------------------------------------------------------------------------------- small geometry
def pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0.0 if L <= 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def seg_seg(a, b, c, d):
    """Least distance between the segments a-b and c-d (0 where they cross)."""
    d1, d2, d3, d4 = _cross(c, d, a), _cross(c, d, b), _cross(a, b, c), _cross(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))


def in_poly(p, poly, tol=1e-7):
    """p inside the polygon or within tol of its edge."""
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if pt_seg(p, (x1, y1), (x2, y2)) <= tol:
            return True
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _params(a, b, c, d):
    """The parameters t on a-b where c-d meets it (a crossing, or c / d on it)."""
    out = []
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    for q in (c, d):
        if pt_seg(q, a, b) <= 1e-9:
            out.append(((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L)
    ex, ey = d[0] - c[0], d[1] - c[1]
    den = dx * ey - dy * ex
    if abs(den) > 1e-12:
        t = ((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / den
        u = ((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / den
        if -1e-12 <= t <= 1 + 1e-12 and -1e-12 <= u <= 1 + 1e-12:
            out.append(t)
    return out


def _clip(a, b, rect):
    """The part of a-b inside the rectangle (x0, y0, x1, y1), or None (Liang-Barsky)."""
    x0, y0, x1, y1 = rect
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if abs(p) < 1e-15:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
    if t1 - t0 < 1e-12:
        return None
    return (a[0] + t0 * dx, a[1] + t0 * dy), (a[0] + t1 * dx, a[1] + t1 * dy)


def _on_border(a, b, rect, tol=1e-7):
    """The segment lies on a side of the rectangle."""
    x0, y0, x1, y1 = rect
    return any(abs(a[k] - v) <= tol and abs(b[k] - v) <= tol for k, v in ((0, x0), (0, x1), (1, y0), (1, y1)))


# ---------------------------------------------------------------------------------------------------- blocks
def field_rect(B):
    """The field's edge, BGA-centre mm: the rectangle through the outermost row of via sites."""
    a, b = B.site_xy(0, 0), B.site_xy(B.ncol, B.nrow)
    return (a[0], a[1], b[0], b[1])


def _in_piece(p, pc, tol=1e-7):
    """Issue 223: p inside a piece of planning.fanout.outline (not in one of its holes) or within tol of its edges."""
    if not pc["holes"]:
        return in_poly(p, pc["outline"], tol)
    if any(pt_seg(p, a, b) <= tol for r in [pc["outline"]] + pc["holes"] for a, b in zip(r, r[1:] + r[:1])):
        return True
    return in_poly(p, pc["outline"], -1.0) and not any(in_poly(p, h, -1.0) for h in pc["holes"])


class Region:
    """One net's copper on one layer: the union of its shapes, less half the gap along the edges it shares with
    another net's region of that layer, cut at the field's edge. Issue 223: a shape is a polygon or a piece of
    planning.fanout.outline ({"outline", "holes"}); `shapes` then holds every ring (outlines and holes), `parts` the
    pieces."""

    def __init__(self, net, layer, shapes, others, rect):
        from Tools.KiCadDesignTools.planning.fanout import outline
        self.net, self.layer, self.rect = net, layer, rect
        self.parts = [outline.as_piece(s) for s, _ in shapes]
        oparts = [(outline.as_piece(s), g) for s, g in others]
        self.shapes = [r for pc in self.parts for r in outline.rings(pc)]
        self.pieces = []                                     # (a, b, offset)
        every = self.shapes + [r for pc, _ in oparts for r in outline.rings(pc)]
        edges = [(p, q) for poly in every for p, q in zip(poly, poly[1:] + poly[:1])]
        for pc, gap in zip(self.parts, [g for _, g in shapes]):
            for a, b in [(a, b) for poly in outline.rings(pc) for a, b in zip(poly, poly[1:] + poly[:1])]:
                ts = {0.0, 1.0}
                for c, d in edges:
                    ts.update(t for t in _params(a, b, c, d) if 0.0 < t < 1.0)
                ts = sorted(ts)
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                if L <= 0:
                    continue
                nx, ny = -(b[1] - a[1]) / L * 1e-5, (b[0] - a[0]) / L * 1e-5
                for t0, t1 in zip(ts, ts[1:]):
                    if t1 - t0 < 1e-12:
                        continue
                    p = (a[0] + t0 * (b[0] - a[0]), a[1] + t0 * (b[1] - a[1]))
                    q = (a[0] + t1 * (b[0] - a[0]), a[1] + t1 * (b[1] - a[1]))
                    m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                    s1, s2 = (m[0] + nx, m[1] + ny), (m[0] - nx, m[1] - ny)
                    i1, i2 = self._in(s1, 0.0), self._in(s2, 0.0)
                    if i1 == i2:
                        continue
                    o = s2 if i1 else s1
                    gaps = [g for pc2, g in oparts if _in_piece(o, pc2, 0.0)]
                    off = max([gap] + gaps) / 2.0 if gaps else 0.0
                    cut = _clip(p, q, rect)
                    if cut is None or _on_border(cut[0], cut[1], rect):
                        continue                             # at or beyond the field's edge: the plane goes on
                    self.pieces.append((cut[0], cut[1], off))
        self.box = (min(x for poly in self.shapes for x, _ in poly), min(y for poly in self.shapes for _, y in poly),
                    max(x for poly in self.shapes for x, _ in poly), max(y for poly in self.shapes for _, y in poly))

    def _in(self, p, tol=1e-7):
        return any(_in_piece(p, pc, tol) for pc in self.parts)

    def clear(self, p):
        """Distance from p to the region's edge (with the gaps); <= 0 outside."""
        if not self._in(p):                                  # outside: minus the distance to the nearest shape
            return -min(pt_seg(p, q1, q2) for poly in self.shapes for q1, q2 in zip(poly, poly[1:] + poly[:1]))
        return min([pt_seg(p, a, b) - off for a, b, off in self.pieces] + [CAP / 2])

    def clear_seg(self, p, q):
        return min([seg_seg(p, q, a, b) - off for a, b, off in self.pieces] + [CAP / 2])

    def contains(self, p, margin=0.0):
        return self._in(p) and self.clear(p) >= margin - 1e-9


def blocks(P, B, entries, where):
    """fan.toml [[bga.<ref>.block]] -> (B.blocks, B.regions {(net, layer): Region}, B.necks {(net, layer): neck}). An
    entry without the keys of issue 196 (rects, layer, gap, neck) stays as it was ({"net", "poly", "margin"}).

    Issue 196 part 2: an entry whose layer is the back-side capacitors' layer (the side opposite the balls) is a pad
    block: none of the above (no neck, no via kept inside it), but B.pad_blocks {net: {"region", "margin", "vias",
    "polys", "layer"}}: the net's capacitors may stand with their supply pad on it (caps.py), at least `vias` vias of
    the net inside it (model.py), no other net's track on that layer through it."""
    from Tools.KiCadDesignTools.planning.fanout import data, outline
    out, new, pads = [], [], []
    B.neck_by = P.solve.get("neck_by", "via")               # issue 204
    cap_layer = P.all_layers[-1] if B.pad_layer == P.all_layers[0] else P.all_layers[0]
    for bl in entries:
        net = data._need(bl, "net", where + " block")
        bad = set(bl) - {"net", "rect", "rects", "poly", "outline", "holes", "margin", "layer", "gap", "neck", "vias", "yield"}
        if "yield" in bl and (not isinstance(bl["yield"], bool) or bl.get("layer") != cap_layer):
            raise data.FanError("%s: block %s: yield = true is for a pad block (layer = %s, the capacitors' layer)" % (where, net, cap_layer))
        if bad:
            raise data.FanError("%s: block %s: unknown key(s) %s" % (where, net, sorted(bad)))
        shapes = []
        if "rect" in bl:
            shapes.append(list(bl["rect"]))
        for r in bl.get("rects", []):
            shapes.append(list(r))
        polys = []
        for r in shapes:
            if len(r) != 4:
                raise data.FanError("%s: block %s: a rectangle is [x0, y0, x1, y1] (%r)" % (where, net, r))
            x0, y0, x1, y1 = (float(v) for v in r)
            x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            polys.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        if "poly" in bl:
            polys.append([tuple(float(v) for v in p) for p in bl["poly"]])
        if "holes" in bl and "outline" not in bl:
            raise data.FanError("%s: block %s: holes without an outline" % (where, net))
        if "outline" in bl:                                  # issue 223: a piece, its holes inside it
            try:
                polys.append({"outline": [(float(p[0]), float(p[1])) for p in bl["outline"]],
                              "holes": [[(float(p[0]), float(p[1])) for p in h] for h in bl.get("holes", [])]})
            except (TypeError, ValueError, IndexError):
                raise data.FanError("%s: block %s: outline is [[x, y], ...], holes [[[x, y], ...], ...]" % (where, net))
        if not polys:
            raise data.FanError("%s: block %s: rect, rects, poly or outline is missing" % (where, net))
        rec = {"net": net, "poly": polys[0], "margin": float(bl.get("margin", 0.0))}
        if any(k in bl for k in ("rects", "layer", "gap", "neck", "outline")) or len(polys) > 1:
            lay = bl.get("layer")
            if lay is None:
                if len(P.power_layers) != 1:
                    raise data.FanError("%s: block %s: layer is missing (board.toml has %s layer(s) of role power: %s)" % (
                        where, net, len(P.power_layers), " ".join(P.power_layers) or "none"))
                lay = P.power_layers[0]
            if lay not in P.all_layers:
                raise data.FanError("%s: block %s: layer %s is no layer of board.toml" % (where, net, lay))
            gap, nk = float(bl.get("gap", 0.0)), bl.get("neck")
            if gap < 0 or (nk is not None and float(nk) <= 0):
                raise data.FanError("%s: block %s: gap %g (>= 0), neck %r (> 0)" % (where, net, gap, nk))
            rec.update(polys=polys, layer=lay, gap=gap, neck=None if nk is None else float(nk))
            if lay == cap_layer:                             # issue 196 part 2: a pad block
                nv = bl.get("vias", 1)
                if isinstance(nv, bool) or not isinstance(nv, int) or nv < 0 or nk is not None:
                    raise data.FanError("%s: block %s on %s (the capacitors' layer): vias = %r (an integer >= 0), no neck" % (
                        where, net, lay, nv))
                rec["vias"] = nv
                rec["yield"] = bool(bl.get("yield", False))  # issue 216
                pads.append(rec)
                continue
            new.append(rec)
        elif "vias" in bl:
            raise data.FanError("%s: block %s: vias is for a pad block (layer = the capacitors' layer)" % (where, net))
        out.append(rec)
    regions, necks = {}, {}
    rect = field_rect(B)
    # issue 223: a net's shapes on one layer as one polygon per connected piece (planning.fanout.outline), the other
    # nets' shapes on that layer the obstacles of its closing; each piece keeps the largest gap of the net's entries
    B.block_outlines = {}
    for key in sorted({(r["net"], r["layer"]) for r in new + pads}):
        mine = [p for r in new + pads if (r["net"], r["layer"]) == key for p in r["polys"]]
        other = [p for r in new + pads if r["layer"] == key[1] and r["net"] != key[0] for p in r["polys"]]
        try:
            pcs, notes = outline.pieces(mine, other)
        except outline.OutlineError as e:
            raise data.FanError("%s: block %s on %s: %s" % (where, key[0], key[1], e))
        B.block_outlines[key] = {"pieces": pcs, "notes": notes}
    merged = lambda key: B.block_outlines[key]["pieces"]
    gap_of = lambda key, rs: max(r["gap"] for r in rs if (r["net"], r["layer"]) == key)
    for key in sorted({(r["net"], r["layer"]) for r in new}):
        mine = [(p, gap_of(key, new)) for p in merged(key)]
        other = [(p, gap_of(k, new)) for k in sorted({(r["net"], r["layer"]) for r in new}) if k[1] == key[1] and k != key
                 for p in merged(k)]
        regions[key] = Region(key[0], key[1], mine, other, rect)
        nk = [r["neck"] for r in new if (r["net"], r["layer"]) == key and r["neck"] is not None]
        if nk:
            necks[key] = max(nk)
    for r in new:
        r["region"] = regions[r["net"], r["layer"]]
    B.pad_blocks = {}                                        # issue 196 part 2
    for net in sorted({r["net"] for r in pads}):
        key = (net, cap_layer)
        mine = [(p, gap_of(key, pads)) for p in merged(key)]
        other = [(p, gap_of(k, pads)) for k in sorted({(r["net"], r["layer"]) for r in pads}) if k != key for p in merged(k)]
        rs = [r for r in pads if r["net"] == net]
        # "polys": the pieces' outlines (their union is the block but for the holes: "pieces" has them, issue 223)
        B.pad_blocks[net] = {"region": Region(net, cap_layer, mine, other, rect), "margin": max(r["margin"] for r in rs),
                             "vias": max(r["vias"] for r in rs), "polys": [pc["outline"] for pc in merged(key)],
                             "pieces": merged(key), "notes": B.block_outlines[key]["notes"], "layer": cap_layer}
        if any(r["yield"] for r in rs):                      # issue 216: a pour claim, cut back round other nets' parts
            B.pad_blocks[net]["yield"] = True
    return out, regions, necks


def in_block(entry, p):
    """data.py: a via site at p (BGA-centre mm) inside the block entry (its region for an entry of issue 196)."""
    from Tools.KiCadDesignTools.planning.fanout import data
    if entry.get("region") is not None:
        return entry["region"].contains(p, entry["margin"])
    return data._inside(entry["poly"], p, entry["margin"])


def keep_of(B):
    """The hole round a via of the rule area's size on another layer: its pad plus the clearance, or its hole plus the
    hole to copper."""
    R = B.rules
    return max(R["via"] / 2 + R["clearance"], R["hole"] / 2 + R["hole_clearance"])


# ---------------------------------------------------------------------------------------------------- one-sided channels
def one_side(B, ch, cells, sites, where):
    """A [[bga.<ref>.channel]] mode = "one_side" entry: its net and its two rows of sites. -> fields of the channel's
    record: {"mode", "net", "sides": {side: [sites]}} (N / S beside a row, W / E beside a column)."""
    from Tools.KiCadDesignTools.planning.fanout import data
    net = ch.get("net")
    name = "%s-%s" % (ch.get("from"), ch.get("to"))
    if not net:
        raise data.FanError("%s: channel %s: mode = \"one_side\" needs net = \"<supply>\"" % (where, name))
    if not any(b.net == net for b in B.balls.values()):
        raise data.FanError("%s: channel %s: no ball of %s on %s" % (where, name, net, B.ref))
    rows, cols = {r for _, r in cells}, {c for c, _ in cells}
    if len(cells) < 2:
        raise data.FanError("%s: channel %s: one position has no direction (one_side needs a row or a column)" % (where, name))
    if len(rows) == 1:
        r = rows.pop()
        sides = {"N": sorted(s for s in sites if s[1] == r), "S": sorted(s for s in sites if s[1] == r + 1)}
    else:
        c = cols.pop()
        sides = {"W": sorted(s for s in sites if s[0] == c), "E": sorted(s for s in sites if s[0] == c + 1)}
    return {"mode": "one_side", "net": net, "sides": sides}


def needs(B, b):
    """A ball that cannot do without a via at one of its sites (a one-sided channel's side holding all of them)."""
    if b.kind in ("track", "via"):
        return True
    if b.kind == "plane":
        return b.policy is None or not B.planes[b.policy]["reach"]
    return b.kind in ("signal", "low") and bool(b.pin) and "site" in b.pin


def must(B, where):
    """Refuse a one-sided channel both of whose sides hold a ball of another net whose every via site lies on it."""
    from Tools.KiCadDesignTools.planning.fanout import data
    for ch in getattr(B, "one_side", []):
        hit = {}
        for side, sites in sorted(ch["sides"].items()):
            S = set(sites)
            hit[side] = sorted((b.name for b in B.balls.values() if b.net != ch["net"] and b.sites and needs(B, b)
                                and set(b.sites) <= S), key=lambda n: (B.balls[n].r, B.balls[n].c))
        if all(hit.values()):
            raise data.FanError("%s: channel %s-%s (one_side, %s): both sides hold balls that need them: %s" % (
                where, ch["from"], ch["to"], ch["net"], "; ".join("%s side %s" % (s, ", ".join(n)) for s, n in sorted(hit.items()))))


def foreign(ch, at_net):
    """{side: [sites holding a via of another net]}; at_net: {site: net of its via} (None: a plan-only ball's)."""
    return {side: [s for s in sites if s in at_net and at_net[s] != ch["net"]] for side, sites in sorted(ch["sides"].items())}


def closed_side(ch, held):
    """The side kept free: the one without another net's via (both free: the second; both held: None)."""
    free = [side for side in sorted(ch["sides"]) if not held[side]]
    return free[-1] if free else None


def channel_record(B, ch, at_net, left):
    """The product's record of a one-sided channel: its net and sides, the sites of each side with another net's via,
    the side kept free, and the balls left (not out, or a supply without a via) with a corner on that side."""
    held = foreign(ch, at_net)
    shut = closed_side(ch, held)
    near = []
    if shut is not None:
        S = set(ch["sides"][shut])
        near = sorted((n for n in left if any(c in S for c in B.balls[n].corners())), key=lambda n: (B.balls[n].r, B.balls[n].c))
    return {"mode": "one_side", "net": ch["net"], "sides": {k: [list(s) for s in v] for k, v in sorted(ch["sides"].items())},
            "held": {k: [list(s) for s in v] for k, v in held.items()}, "free": shut, "left_beside": near}


def closed_sites(B, D):
    """The sites of the free side of each one-sided channel, as the assignment D left them (the fill keeps off them)."""
    out = {}
    for c, rec in zip(B.channels, D.get("channels", [])):
        if c.get("mode") == "one_side" and rec.get("free"):
            for s in c["sides"][rec["free"]]:
                out[tuple(s)] = "%s-%s (%s)" % (c["from"], c["to"], c["net"])
    return out


# ---------------------------------------------------------------------------------------------------- the widest way out
class Field:
    """The half-pitch lattice of one region with the holes of the other nets' vias: the width of each step and of each
    point, and the widest way from every point to the field's edge."""

    def __init__(self, B, region, vias, tracks=()):
        """vias: [(pos, net, radius of its hole, label)] of every net (the region's own are not holes); tracks: [(a, b,
        net, layer, radius, label, half width)] (issue 196 follow-up, `track`): the other nets' tracks on the region's
        layer cut it too, a strip of the radius (half the track plus the clearance) each side of the segment a-b."""
        self.B, self.region = B, region
        self.segs, self.seg_buckets = [], collections.defaultdict(list)
        for t in tracks:
            if t[2] != region.net and t[3] == region.layer:
                self.add_seg(t)
        self.hx, self.hy = B.px / 2.0, B.py / 2.0
        self.ox, self.oy = B.xy(0, 0)
        self.kmax = (2 * B.ncol - 1, 2 * B.nrow - 1)
        self.buckets = collections.defaultdict(list)
        self.holes = []
        for v in vias:
            if v[1] != region.net:
                self.add_hole(v, index_only=True)
        self.nodes = {}
        x0, y0, x1, y1 = region.box
        for kx in range(-1, self.kmax[0] + 1):
            x = self.ox + kx * self.hx
            if x < x0 - 1e-9 or x > x1 + 1e-9:
                continue
            for ky in range(-1, self.kmax[1] + 1):
                y = self.oy + ky * self.hy
                if y < y0 - 1e-9 or y > y1 + 1e-9:
                    continue
                c = region.clear((x, y))
                if c > 1e-9:
                    self.nodes[kx, ky] = (x, y)
        self.base = {}                                       # step -> half-width by the region alone
        for k, p in self.nodes.items():
            for d in ((1, 0), (0, 1), (1, 1), (1, -1)):
                q = (k[0] + d[0], k[1] + d[1])
                if q in self.nodes:
                    c = region.clear_seg(p, self.nodes[q])
                    if c > 1e-9:
                        self.base[k, q] = c
        self.node_base = {k: region.clear(p) for k, p in self.nodes.items()}
        self.edges = collections.defaultdict(list)
        for (a, b) in self.base:
            self.edges[a].append(b)
            self.edges[b].append(a)

        self.nw, self.ew = self._widths(self.nodes, self.base)

    def _reach(self, r):
        return CAP / 2 + max(self.hx, self.hy) * 1.5 + r

    def _widths(self, nodes, steps, extra=None):
        """{node: half-width}, {step: half-width} of the given nodes and steps with the holes (and `extra`)."""
        nw, ew = {}, {}
        r = max([v[2] for v in self.holes] + [0.0])
        for k in nodes:
            p = self.nodes[k]
            hs = self.near(p, self._reach(r)) + ([extra] if extra else [])
            nw[k] = min([self.node_base[k]] + [math.hypot(p[0] - v[0][0], p[1] - v[0][1]) - v[2] for v in hs]
                        + [pt_seg(p, t[0], t[1]) - t[4] for t in self.near_segs(p, self._reach(r))])
        for (a, b) in steps:
            p, q = self.nodes[a], self.nodes[b]
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            hs = self.near(m, self._reach(r)) + ([extra] if extra else [])
            na = nw[a] if a in nw else self.nw[a]
            nb = nw[b] if b in nw else self.nw[b]
            ew[a, b] = min([self.base[a, b], na, nb] + [pt_seg(v[0], p, q) - v[2] for v in hs]
                           + [seg_seg(p, q, t[0], t[1]) - t[4] for t in self.near_segs(m, self._reach(r))])
        return nw, ew

    def _around(self, p, r):
        """The nodes and steps a hole of radius r at p can narrow."""
        reach = self._reach(r)
        ks = [k for k, q in self.nodes.items() if abs(q[0] - p[0]) <= reach and abs(q[1] - p[1]) <= reach]
        ks_ = set(ks)
        steps = [(a, b) for (a, b) in self.base if a in ks_ or b in ks_]
        return ks, steps

    def add_hole(self, v, index_only=False):
        self.holes.append(v)
        p = v[0]
        self.buckets[int(math.floor(p[0])), int(math.floor(p[1]))].append(v)
        if not index_only:
            ks, steps = self._around(p, v[2])
            nw, ew = self._widths(ks, steps)
            self.nw.update(nw)
            self.ew.update(ew)

    def near(self, p, reach):
        out = []
        for i in range(int(math.floor(p[0] - reach)), int(math.floor(p[0] + reach)) + 1):
            for j in range(int(math.floor(p[1] - reach)), int(math.floor(p[1] + reach)) + 1):
                out.extend(self.buckets.get((i, j), ()))
        return out

    def add_seg(self, t):
        """Issue 196 follow-up: another net's track (a, b, net, layer, radius, label), indexed by the 1 mm cells its
        bounding box covers."""
        self.segs.append(t)
        (ax, ay), (bx, by) = t[0], t[1]
        for i in range(int(math.floor(min(ax, bx))), int(math.floor(max(ax, bx))) + 1):
            for j in range(int(math.floor(min(ay, by))), int(math.floor(max(ay, by))) + 1):
                self.seg_buckets[i, j].append(t)

    def near_segs(self, p, reach):
        if not self.segs:
            return []
        out, seen = [], set()
        for i in range(int(math.floor(p[0] - reach)), int(math.floor(p[0] + reach)) + 1):
            for j in range(int(math.floor(p[1] - reach)), int(math.floor(p[1] + reach)) + 1):
                for t in self.seg_buckets.get((i, j), ()):
                    if id(t) not in seen:
                        seen.add(id(t))
                        out.append(t)
        return out

    def sink(self, k):
        return k[0] <= -1 or k[1] <= -1 or k[0] >= self.kmax[0] or k[1] >= self.kmax[1]

    def widths(self, extra=None):
        """-> {node: half-width}, {step: half-width} with the holes (and `extra`, one more hole, not kept)."""
        if extra is None:
            return self.nw, self.ew
        ks, steps = self._around(extra[0], extra[2])
        nw, ew = self._widths(ks, steps, extra)
        return _merge(self.nw, nw), _merge(self.ew, ew)

    def widest(self, nw, ew):
        """The widest way from every node to the field's edge: {node: (width, next node or None)}."""
        best, nxt = {}, {}
        heap = []
        for k in self.nodes:
            if self.sink(k) and nw[k] > 1e-9:
                best[k], nxt[k] = 2 * min(nw[k], CAP / 2), None
                heapq.heappush(heap, (-best[k], k))
        while heap:
            w, k = heapq.heappop(heap)
            if -w < best[k] - 1e-12:
                continue
            for q in self.edges[k]:
                e = ew.get((k, q), ew.get((q, k)))
                c = min(best[k], 2 * e)
                if c > 1e-9 and c > best.get(q, 0.0) + 1e-12:
                    best[q], nxt[q] = c, k
                    heapq.heappush(heap, (-c, q))
        return best, nxt

    def via_value(self, pos, rpad, best):
        """The widest way out of an own via at pos: (width, the node it starts from) or (0.0, None)."""
        if self.region.clear(pos) <= -rpad + 1e-9:           # its pad does not reach its block
            return 0.0, None
        # the join: a node within the pad plus half a step (the via's pad is its net's copper, poured round; the gap
        # to the next block is the plane's, not the pad's), as wide as the other nets' holes beside that short way
        top = (0.0, None)
        reach = rpad + max(self.hx, self.hy) * 1.5 + 1e-9
        hs = self.near(pos, reach + CAP)
        for k, p in self.nodes.items():
            d = math.hypot(p[0] - pos[0], p[1] - pos[1])
            if d > reach or k not in best:
                continue
            if d <= rpad + best[k] / 2 + 1e-9:               # the strip itself reaches the pad
                w = best[k]
            else:                                            # else a short way to it, narrowed by holes beside it
                w = min(best[k], 2 * min([CAP / 2] + [pt_seg(v[0], pos, p) - v[2] for v in hs]
                                         + [seg_seg(pos, p, t[0], t[1]) - t[4] for t in self.near_segs(pos, reach + CAP)]))
            if (w, k) > (top[0], top[1] or (0, 0)):
                top = (w, k)
        return top

    def neck_of(self, start, nxt, ew):
        """The narrowest step on the way from `start`: (width, its middle, the two nearest holes or edges)."""
        k, low = start, None
        while nxt.get(k) is not None:
            q = nxt[k]
            e = 2 * ew.get((k, q), ew.get((q, k)))
            if low is None or e < low[0] - 1e-12:
                low = (e, k, q)
            k = q
        if low is None:
            return None
        p, q = self.nodes[low[1]], self.nodes[low[2]]
        cand = [(pt_seg(v[0], p, q) - v[2], v[3]) for v in self.near(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 2.0)]
        cand += [(seg_seg(p, q, a, b) - off, "the block's edge") for a, b, off in self.region.pieces]
        cand += [(seg_seg(p, q, t[0], t[1]) - t[4], t[5]) for t in self.near_segs(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), 2.0)]
        cand.sort()
        two, seen = [], set()
        for d, lab in cand:
            if lab not in seen:
                seen.add(lab)
                two.append(lab)
            if len(two) == 2:
                break
        return round(low[0], 4), [round((p[0] + q[0]) / 2, 4), round((p[1] + q[1]) / 2, 4)], two


def judge(B, regions, necks, vias, rpad, extra=None, tracks=(), groups=None):
    """Each (net, layer) region with a neck: every own via's widest way out. vias: [(pos, net, hole radius, label)],
    every via of the BGA (BGA-centre mm); tracks (issue 196 follow-up): [`track`(...)], the
    tracks of every net. -> [{"net", "layer", "neck", "vias", "least", "at", "between", "via", "below": [labels],
    "median", "outside": [labels], "tracks": [labels of other nets' tracks with copper in the region]}].
    Issue 204: groups {net: {ball: [via positions it reaches on the pad layer]}} (ball_groups) adds the count per
    ball: a ball has a way out where any via it reaches has one ("ball_least", "ball", "ball_below", "ball_values";
    its best via's narrowest step in "ball_at", "ball_between")."""
    out = []
    for key in sorted(necks):
        region = regions[key]
        F = Field(B, region, vias, tracks)
        nw, ew = F.widths()
        best, nxt = F.widest(nw, ew)
        rec = _record(F, key, necks[key], [v for v in vias if v[1] == key[0]], rpad, best, nxt, ew)
        rec["tracks"] = sorted({t[5] for t in F.segs if _cuts(region, t)})
        if groups is not None:
            _by_ball(F, rec, groups.get(key[0], {}), [v for v in vias if v[1] == key[0]], rpad, best, nxt, ew)
        out.append(rec)
    return out


def _by_ball(F, rec, balls, own, rpad, best, nxt, ew):
    """Issue 204: the record's count per ball (judge): each ball's best via among those it reaches."""
    val = {}
    for v in own:
        if F.region.rect[0] - 1e-9 < v[0][0] < F.region.rect[2] + 1e-9 and F.region.rect[1] - 1e-9 < v[0][1] < F.region.rect[3] + 1e-9:
            w, k = F.via_value(v[0], rpad, best)
            val[_pk(v[0])] = (round(min(w, CAP), 4), k, v[3])
    vals = []
    for b, ps in sorted(balls.items()):
        got = [val[_pk(p)] for p in ps if _pk(p) in val]
        if got:
            w, k, lab = max(got, key=lambda t: (t[0], t[2]))
            vals.append((w, b, k, lab))
    rec.update(ball_least=None, ball=None, ball_via=None, ball_below=[], ball_values={}, ball_at=None, ball_between=[])
    if vals:
        vals.sort(key=lambda t: (t[0], t[1]))
        w, b, k, lab = vals[0]
        rec.update(ball_least=w, ball=b, ball_via=lab, ball_below=[t[1] for t in vals if t[0] < rec["neck"] - 1e-9],
                   ball_values={t[1]: t[0] for t in vals})
        if k is not None:
            got = F.neck_of(k, nxt, ew)
            if got is not None:
                rec["ball_at"], rec["ball_between"] = got[1], got[2]


def _pk(p):
    return (round(p[0], 3), round(p[1], 3))


def ball_groups(B, via_site_net, ball_site):
    """Issue 204: per supply net with a neck, each of its balls' via positions on the pad layer: its own via, a via it
    shares with other balls, and for a [[plane]] net with mesh = "lattice" every via of the net on its lattice piece
    (geometry.py `_lattice`: half-diagonals from the net's balls and the positions without a ball to the corner sites
    that are empty or hold a via of the net). The lattice's clearances are not judged here: where the geometry step
    could not draw a half-diagonal the count per ball is the better by it. via_site_net {site: net}; ball_site {ball:
    its via site}. -> {net: {ball: [positions]}}."""
    nets = sorted({k[0] for k in (getattr(B, "necks", None) or {})})
    at = {(b.c, b.r): b for b in B.balls.values()}
    out = {}
    for net in nets:
        mine = [b for b in B.balls.values() if b.net == net]
        lattice = any(b.policy is not None and B.planes[b.policy].get("mesh") == "lattice" for b in mine if b.kind == "plane")
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(x, y):
            parent[find(x)] = find(y)
        site_ok = lambda s: via_site_net.get(s) in (None, net)
        for b in mine:
            s = ball_site.get(b.name)
            if s is not None and len(s) == 2:
                union(("p", b.c, b.r), ("s",) + tuple(s))
        if lattice:
            for c in range(B.ncol):
                for r in range(B.nrow):
                    o = at.get((c, r))
                    if o is not None and o.net != net:
                        continue
                    for s in ((c, r), (c + 1, r), (c, r + 1), (c + 1, r + 1)):
                        if site_ok(s):
                            union(("p", c, r), ("s",) + s)
        comp = collections.defaultdict(list)
        for s, n in via_site_net.items():
            if n == net and len(s) == 2:
                comp[find(("s",) + tuple(s))].append(s)
        res = {}
        for b in mine:
            sites = set(comp.get(find(("p", b.c, b.r)), []))
            s = ball_site.get(b.name)
            if s is not None:
                sites.add(tuple(s))
            res[b.name] = [B.via_xy(q) for q in sorted(sites, key=lambda q: (len(q), q))]
        out[net] = res
    return out


def _cuts(region, t):
    """Issue 196 follow-up: another net's track whose copper (half its width, t[6]) reaches into the region."""
    a, b, half = t[0], t[1], t[6]
    if region._in(a, 0.0) or region._in(b, 0.0):
        return True
    return any(seg_seg(a, b, p, q) < half - 1e-9 for poly in region.shapes for p, q in zip(poly, poly[1:] + poly[:1]))


def track(a, b, net, layer, width, clearance, label):
    """Issue 196 follow-up: a track as judge() and Field take it: (a, b, net, layer, the strip it holds each side of
    its centre line (half the width plus the clearance), label, half the width)."""
    return (tuple(a), tuple(b), net, layer, width / 2 + clearance, label, width / 2)


def _record(F, key, nk, own, rpad, best, nxt, ew):
    vals = []
    outside = []
    for v in own:
        if not (F.region.rect[0] - 1e-9 < v[0][0] < F.region.rect[2] + 1e-9 and F.region.rect[1] - 1e-9 < v[0][1] < F.region.rect[3] + 1e-9):
            continue                                     # beyond the field's edge: in the open plane
        if F.region.clear(v[0]) <= -rpad + 1e-9:
            outside.append(v[3])
        w, k = F.via_value(v[0], rpad, best)
        vals.append((round(min(w, CAP), 4), v[3], k))
    rec = {"net": key[0], "layer": key[1], "neck": nk, "vias": len(vals), "least": None, "via": None, "at": None, "between": [],
           "below": [], "median": None, "outside": sorted(outside)}
    if vals:
        vals.sort(key=lambda t: (t[0], t[1]))
        w, lab, k = vals[0]
        rec.update(least=w, via=lab, median=sorted(t[0] for t in vals)[len(vals) // 2],
                   below=[t[1] for t in vals if t[0] < nk - 1e-9])
        if k is not None:
            got = F.neck_of(k, nxt, ew)
            if got is not None:
                rec["at"], rec["between"] = got[1], got[2]
        rec["values"] = {t[1]: t[0] for t in vals}
    return rec


def _merge(a, b):
    c = dict(a)
    c.update(b)
    return c


class Guard:
    """The fill's question (fill.py): would a via of `net` at p take some supply's via below its neck (and below
    what it had)? Holds the fields and every via so far; `take` adds one."""

    def __init__(self, B, regions, necks, vias, rpad, tracks=()):
        self.B, self.rpad = B, rpad
        self.fields = {}
        for key in sorted(necks):
            F = Field(B, regions[key], vias, tracks)
            nw, ew = F.widths()
            best, _ = F.widest(nw, ew)
            own = [v for v in vias if v[1] == key[0]]
            self.fields[key] = [F, necks[key], own, {v[3]: F.via_value(v[0], rpad, best)[0] for v in own}]

    def judge(self, p, net, radius):
        for key, (F, nk, own, had) in sorted(self.fields.items()):
            if key[0] == net:
                continue
            x0, y0, x1, y1 = F.region.box
            reach = radius + CAP / 2
            if not (x0 - reach <= p[0] <= x1 + reach and y0 - reach <= p[1] <= y1 + reach):
                continue
            extra = (p, net, radius, "new")
            nw, ew = F.widths(extra)
            best, _ = F.widest(nw, ew)
            for v in own:
                w = F.via_value(v[0], self.rpad, best)[0]
                if w < nk - 1e-9 and w < had[v[3]] - 1e-9:
                    return "neck", "%s's via %s would fall to %.3f mm (from %.3f; neck %g)" % (key[0], v[3], w, had[v[3]], nk)
        return None

    def take(self, p, net, radius, label):
        for key, rec in self.fields.items():
            if key[0] != net:
                rec[0].add_hole((p, net, radius, label))
        for key, rec in self.fields.items():
            if key[0] != net:
                F = rec[0]
                nw, ew = F.widths()
                best, _ = F.widest(nw, ew)
                rec[3] = {v[3]: F.via_value(v[0], self.rpad, best)[0] for v in rec[2]}


# ---------------------------------------------------------------------------------------------------- pinches (issue 213)
def pinches(B):
    """Issue 213: the pairs of via sites that pinch a supply's way out below its block's neck, for the models to keep
    apart: {(net, s): [t, ...]}: a via of `net` at s and a via of any other net at t (and no other hole) leave that via
    less than `neck` to the field's edge through its block, while s alone leaves at least `neck`. Every site of the
    net's balls whose pad reaches the block is an s; every via site whose hole (the rule area's via) reaches into the
    block is a t. One widest-way search per t (the Field with that one hole). Cached on B (the models call it once
    per BGA). Without a block with `neck`: {}."""
    got = getattr(B, "_pinches", None)
    if got is not None:
        return got
    out = {}
    if has_neck(B):
        R, rpad = keep_of(B), B.rules["via"] / 2
        every = [(i, j) for i in range(B.ncol + 1) for j in range(B.nrow + 1)]
        every += sorted({tuple(s) for b in B.balls.values() for s in b.sites if len(s) == 3})     # issue 161: outward vias
        for key in sorted(B.necks):
            net, nk = key[0], B.necks[key]
            F = Field(B, B.regions[key], [])
            nw, ew = F.widths()
            best, _ = F.widest(nw, ew)
            own = sorted({tuple(s) for b in B.balls.values() if b.net == net for s in b.sites})
            own = [s for s in own if F.region.clear(B.via_xy(s)) > -rpad + 1e-9]
            alone = {s: F.via_value(B.via_xy(s), rpad, best)[0] for s in own}
            judged = [s for s in own if alone[s] >= nk - 1e-9]
            if not judged:
                continue
            for t in every:
                p = B.via_xy(t)
                if F.region.clear(p) <= -R + 1e-9:
                    continue                                 # its hole does not reach the block
                nw, ew = F.widths((p, None, R, "t"))
                best_t, _ = F.widest(nw, ew)
                for s in judged:
                    if s != t and F.via_value(B.via_xy(s), rpad, best_t)[0] < nk - 1e-9:
                        out.setdefault((net, s), []).append(t)
    if getattr(B, "neck_by", "via") == "ball":               # issue 204: kept apart only where a ball has nothing else
        out = {key: [t for t in ts if not _rescued(B, key[0], key[1], t)] for key, ts in out.items()}
        out = {key: ts for key, ts in out.items() if ts}
    B._pinches = out
    return out


def _rescued(B, net, s, t):
    """Issue 204, neck_by = "ball": every ball of `net` that may take site s shares another corner site (neither s nor t)
    with a ball of its net, through which the pad layer joins it to that ball's via (the guard judges the rest)."""
    mine = [b for b in B.balls.values() if b.net == net]
    users = [b for b in mine if tuple(s) in {tuple(q) for q in b.sites}]
    if not users:
        return False
    for b in users:
        corners = {tuple(q) for q in b.sites if len(q) == 2} - {tuple(s), tuple(t)}
        if not any(o is not b and corners & {tuple(q) for q in o.sites} for o in mine):
            return False
    return True


# ---------------------------------------------------------------------------------------------------- the three users
def has_neck(B):
    return bool(getattr(B, "necks", None))


def apply(P, prod):
    """The assignment step (after the fill): prod["bga"][ref]["power"] for each BGA with a block's neck, from the
    product's vias (every net, the plan-only balls' and the filled ones too), each the rule area's via, and (issue 196
    follow-up) its tracks: each ball's path from its via (or its pad on the pad layer), at its [[track]] width where
    the product has it wide, else the rule area's track."""
    for ref, B in P.bgas.items():
        if not has_neck(B):
            continue
        D = prod["bga"][ref]
        R = keep_of(B)
        if "vias" in D:
            vias = [(tuple(v["pos"]), v["net"], R, _label(v)) for v in D["vias"]]
        else:                                                # an assignment written by hand: from its balls
            at = {}
            for n, d in sorted(D["balls"].items()):
                if d.get("via"):
                    at.setdefault(tuple(d["via"]["site"]), []).append(n)
            vias = [(B.via_xy(s), B.balls[ns[0]].net, R, "%s %s" % (B.balls[ns[0]].net, "+".join(ns))) for s, ns in sorted(at.items())]
        vias += [(tuple(v["pos"]), v["net"], R, "%s fill %s" % (v["net"], v["site"])) for v in (D.get("fill") or {}).get("vias", [])]
        groups = None
        if getattr(B, "neck_by", "via") == "ball":           # issue 204: the count per ball too
            vsn = {tuple(v["site"]): v["net"] for v in list(D.get("vias", [])) + list((D.get("fill") or {}).get("vias", []))}
            groups = ball_groups(B, vsn, {n: tuple(d["via"]["site"]) for n, d in D["balls"].items() if d.get("via")})
        D["power"] = judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, tracks=product_tracks(B, D), groups=groups)
    return prod


def product_tracks(B, D):
    """Issue 196 follow-up: the assignment's tracks as `track`s (BGA-centre mm)."""
    out = []
    for n, d in sorted(D["balls"].items()):
        b = B.balls.get(n)
        if b is None or not d.get("layer") or not d.get("path"):
            continue
        start = tuple(d["pos"]) if d["layer"] == B.pad_layer or not d.get("via") else tuple(d["via"]["pos"])
        pts = [start] + [tuple(q) for q in d["path"]]
        wd = b.width if b.width and d.get("wide") else B.track
        lab = "track of %s %s" % (b.net or "plan-only", n)
        out += [track(a, c, b.net, d["layer"], wd, B.rules["clearance"], lab) for a, c in zip(pts, pts[1:]) if a != c]
    return out


def _label(v):
    return "%s %s" % (v["net"] or "plan-only", "+".join(v["balls"]) if v.get("balls") else list(v["site"]))


def geometry_item(B, via_at, plan_via, G, problem, segs=(), plan_lines=()):
    """The geometry step's self-check item `neck` (positions in its grid units, G per mm); issue 196 follow-up: the
    copper drawn (segs, geometry.Seg) and the plan-only balls' planned lines [(layer, ball, points)] at the rule area's
    track cut the blocks too. -> the product's "power"."""
    if not has_neck(B):
        return None
    s = B.rules["clearance"]
    tracks = seg_tracks(B, segs, G)
    for L, g, pts in plan_lines:
        tracks += [track((a[0] / G, a[1] / G), (c[0] / G, c[1] / G), None, L, B.track, s, "plan-only ball %s" % g)
                   for a, c in zip(pts, pts[1:]) if a != c]
    R = keep_of(B)
    vias = [((v["pos"][0] / G, v["pos"][1] / G), v["net"], R, "%s %s" % (v["net"], "+".join(v["balls"]) or list(q)))
            for q, v in sorted(via_at.items())]
    vias += [((pos[0] / G, pos[1] / G), None, R, "plan-only ball %s" % g) for q, (pos, g) in sorted(plan_via.items()) if q not in via_at]
    groups = None
    if getattr(B, "neck_by", "via") == "ball":               # issue 204: judged per ball
        vsn = {q: None for q in plan_via}
        vsn.update({q: v["net"] for q, v in via_at.items()})
        groups = ball_groups(B, vsn, {n: q for q, v in via_at.items() for n in v["balls"]})
    recs = judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, tracks=tracks, groups=groups)
    for r in recs:
        if groups is not None and r.get("ball_below"):     # issue 204
            problem("neck", "%s %s: %d of its balls have no way out of %g mm through any via they reach; least %s at %s "
                            "(%s), between %s" % (r["layer"], r["net"], len(r["ball_below"]), r["neck"], r["ball_least"], r["ball"],
                                                  r["ball_at"], " / ".join(r["ball_between"])),
                    r["layer"], None if r["ball_at"] is None else (r["ball_at"][0] * G, r["ball_at"][1] * G), [])
        elif groups is None and r["below"]:
            problem("neck", "%s %s: %d of %d vias have no way out of %g mm; least %s at %s (%s), between %s" % (
                r["layer"], r["net"], len(r["below"]), r["vias"], r["neck"], r["least"], r["via"], r["at"], " / ".join(r["between"])),
                r["layer"], None if r["at"] is None else (r["at"][0] * G, r["at"][1] * G), [])
        if r["tracks"]:                                      # issue 196 follow-up
            problem("neck", "%s %s: other nets' tracks in the block: %s" % (r["layer"], r["net"], ", ".join(r["tracks"])),
                    r["layer"], None, [])
    return recs


def seg_tracks(B, segs, G):
    """Issue 196 follow-up: the geometry step's copper (geometry.Seg, G grid units per mm) as `track`s."""
    s = B.rules["clearance"]
    return [track((g.a[0] / G, g.a[1] / G), (g.b[0] / G, g.b[1] / G), g.net, g.layer, g.w / G, s,
                  "%s of %s %s" % (g.role, g.net, g.ball)) for g in segs if g.a != g.b]


def check_item(B, cu, C, plan, s, h2c):
    """The fan-out check's item `neck` on the board: cu.vias [(net, pos, diameter, hole)] in local mm, C the BGA
    centre; each via's hole its own size; the plan-only balls' planned vias (the assignment) at the rule area's; issue
    196 follow-up: cu.segs [(net, layer, a, b, width)] cut the blocks too, and a block with another net's track in it
    fails. -> (failures, the record)."""
    vias = []
    for n, p, d, h in cu.vias:
        q = (p[0] - C[0], p[1] - C[1])
        vias.append((q, n, max(d / 2 + s, h / 2 + h2c), "%s (%.4f, %.4f)" % (n, p[0], p[1])))
    if plan is not None:
        R = keep_of(B)
        for name, d in plan.get("balls", {}).items():
            b = B.balls.get(name)
            if b is not None and b.plan_only and d.get("via"):
                q = B.via_xy(tuple(d["via"]["site"]))
                if not any(math.hypot(q[0] - v[0][0], q[1] - v[0][1]) < 1e-3 for v in vias):
                    vias.append((q, None, R, "plan-only ball %s" % name))
    tracks = [track((a[0] - C[0], a[1] - C[1]), (e[0] - C[0], e[1] - C[1]), n, lay, w, s, "track of %s (%.4f, %.4f)" % (n, a[0], a[1]))
              for n, lay, a, e, w in cu.segs if tuple(a) != tuple(e)]
    groups = None
    if getattr(B, "neck_by", "via") == "ball" and plan is not None:     # issue 204: judged per ball (the assignment's sites)
        vsn = {tuple(v["site"]): v["net"] for v in plan.get("vias", [])}
        groups = ball_groups(B, vsn, {n: tuple(d["via"]["site"]) for n, d in plan.get("balls", {}).items() if d.get("via")})
    recs = judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, tracks=tracks, groups=groups)
    low = (lambda r: r.get("ball_below")) if groups is not None else (lambda r: r["below"])
    fails = [dict({"net": r["net"], "layer": r["layer"], "neck": r["neck"], "least": r["least"], "via": r["via"], "at": r["at"],
                   "between": r["between"], "below": len(r["below"]), "of": r["vias"], "tracks": r["tracks"]},
                  **({"ball_least": r["ball_least"], "ball": r["ball"], "ball_below": len(r["ball_below"])} if groups is not None else {}))
             for r in recs if low(r) or r["tracks"]]
    return fails, recs


def report(w, recs):
    """The report's lines (one per supply)."""
    for r in recs or []:
        w("铜皮块最宽通路 %s（%s，neck %g）：过孔 %d 个，最窄 %s mm（%s），中位 %s；卡在 %s，%s；不到 neck 的过孔 %d 个%s%s" % (
            r["net"], r["layer"], r["neck"], r["vias"], "-" if r["least"] is None else "%.3f" % r["least"], r["via"] or "-",
            "-" if r["median"] is None else "%.3f" % r["median"], " 和 ".join(r["between"]) or "-",
            "(%.3f, %.3f)" % tuple(r["at"]) if r["at"] else "-", len(r["below"]),
            "：" + "，".join(r["below"][:12]) + ("…" if len(r["below"]) > 12 else "") if r["below"] else "",
            "；块外的过孔 %d 个" % len(r["outside"]) if r["outside"] else ""))
        if "ball_least" in r:                                # issue 204: per ball
            w("  按球：最窄 %s mm（%s，经 %s），不到 neck 的球 %d 个%s" % (
                "-" if r["ball_least"] is None else "%.3f" % r["ball_least"], r["ball"] or "-", r["ball_via"] or "-",
                len(r["ball_below"]), "：" + "，".join(r["ball_below"][:12]) if r["ball_below"] else ""))
        if r.get("tracks"):                                  # issue 196 follow-up
            w("  块里有别的网络的线 %d 根：%s%s" % (len(r["tracks"]), "，".join(r["tracks"][:12]), "…" if len(r["tracks"]) > 12 else ""))
