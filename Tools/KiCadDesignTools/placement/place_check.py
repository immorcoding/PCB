"""Placement metrics (LAY-2, LAY-4, LAY-5, LAY-6, LAY-8): what is placed, overlaps, keep-outs, edges, decoupling
distances, room between neighbouring parts.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.placement.place_check <board> [options] [--json <out.json>]

The board's values come from its board folder: --rules DIR, else the folder the board file is in (core.config.find);
no value is built in (exit 2 when one is missing). Each option below overrides its board.toml key.
  --edge REF=SIDE         connector REF belongs on board side L, R, T or B (repeatable). Its courtyard may
                          cross that side, and the table reports how far its body (F.Fab / B.Fab outline,
                          courtyard when there is none) stands back from the edge (negative = sticks out).
  --hole-keepout MM       [layout] hole_keepout: radius of the keep-out around each mounting hole centre. Holes are
                          footprints whose reference matches --holes ([layout] hole_refs, a regex) and that have a
                          hole of at least [layout] hole_drill_min mm.
  --allow-under REF,...   bottom parts may sit under the pads of these top parts (agreed BGA decoupling, LAY-5)
  --rail REGEX            [layout] rail: nets that count as supply rails for decoupling
  --ic REGEX              [layout] ic: references that are ICs; [layout] cap_refs (no option): capacitors
  --not-supply REF.PIN,.. IC pins on a rail that are not supply inputs (regulator outputs, enables tied to a rail)
  --small NF              [layout] decap_max_nf: capacitors up to this value are the per-pin decoupling
  --limit MM              [layout] decap_limit: per-pin distance limit for those (the rule profile's value, LAY-2)
  --ground NET            [power] ground: a decoupling capacitor has one pad on it
  --silk MM               [layout] silk_height: text height for LAY-8 (the board's silk minimum); a character is taken
                          as 0.9 x this wide. Reported, not enforced (the silk itself is the finishing stage)
  --silk-refs REGEX       [layout] silk_refs: parts that need room; of them [layout] tp_refs (no option) are test
                          points (room for their name), the rest headers
  --origin X Y            [board] origin: subtracted from board coordinates in the report
  --rules DIR             the board folder (values above) whose rule files give LAY-4's values (core.config
                          cfg.rules(): track width, clearance and via of each rule area inside it; outside them the
                          narrowest net class and the smallest class via) and whose board.toml [layout] big_cap_min
                          names the big capacitors; the build driver passes it. Without it the spacing check is skipped
  --big-cap-min SIZE      overrides [layout] big_cap_min: an imperial size code ("0805": capacitors of that length
                          code or longer) or a body length in mm (the F.Fab / B.Fab outline's long side)
  --place DIR             the board folder whose place.toml declares parts placed beside others (east_of / west_of /
                          north_of / south_of, gap, along, rot); the build driver passes it. Without it the beside
                          item is skipped

What it measures (all from the board file; nothing is written to it):
  parts      placed = courtyard centre inside the board outline; parked = the rest (listed)
  outside    placed parts whose courtyard leaves the outline (edge connectors may cross their own side)
  overlap    courtyard pairs on the same side whose intersection is larger than 0.001 mm2 (a part without a
             courtyard uses its bounding box and is listed as such)
  hole       courtyards closer than --hole-keepout to a mounting hole centre
  keepout    footprint and board rule areas (LAY-6): pads of other parts inside one that forbids pads, and
             courtyards of other parts inside one that forbids footprints; areas that forbid tracks, vias or
             fills are listed so that routing respects them
  edge       per --edge part: body distance to its side, and whether it is on that side at all
  under      bottom pads whose outline overlaps a top pad of another part (LAY-5), except under --allow-under
  decoupling per IC supply pin (pad on a --rail net): distance from the pad centre to the rail pad of the
             nearest capacitor of at most --small nF that has a --ground pad; per capacitor on a rail: distance to
             the nearest IC pin of its rail. Pins on rails that have no small capacitor at all are counted
             separately (bulk-only rails such as VCAP).
  spacing    LAY-4 (needs --rules): per pair of parts on the same side, the least copper-to-copper gap between their
             pads on that side's outer layer. A pair is reported when the gap is positive but smaller than a track
             passing between them (track width + 2 x clearance), or, when either part is a capacitor of at least
             big_cap_min, a via (via diameter + 2 x clearance). The values are the rule-area ones when the gap's
             middle (between the two pad centres) is inside a rule area of the rule file, else the narrowest class's;
             only pads closer than the largest of these are compared. Listed apart, not counted: pairs whose facing
             pads are on one net (a decoupling pair sharing a pad net), and bottom pairs both inside a rule area
             (the BGA's back-side decoupling field, LAY-5). A report with a count, not a verdict
  silk       LAY-8, room for labels: a test point (TP*) needs a box for its value (its net name), one text line
             high, beside its courtyard on at least one side, inside the outline and clear of other courtyards;
             a header or connector (J*, JP*) needs --silk of free space to every other courtyard on its side,
             and to the board edge unless it is an --edge part
  beside     per part that place.toml (--place) declares beside another (with a core block, core/place.toml's too),
             measured on the board: the sides of the other part its body lies wholly beyond (bodies: F.Fab / B.Fab
             outlines, courtyard when there is none), on the declared side the body gap (those outlines), the
             ball-field gap of the pad copper and of the pad centres (on the part's own outer layer), the offset of
             the footprint positions along that side, the rotation. Failed: "missing" (either part not on the board
             or not placed), "side" (the declared side is not among the sides), "gap" (the gap the declaration names
             is more than 0.001 mm from its `gap`: with gap_from = "body", place.toml's bodies (they may be larger
             than the Fab outline, a keep-out body) round the footprint positions; with "balls", the pad centres;
             since issue 71), "rot" (rotation not the declared one), "along" (more than 0.001 mm from the declared
             offset)
Exit code 1 when any of outside, overlap, hole, keepout (pads / footprints), under, beside is not zero (spacing and
silk are reported only).
"""
import argparse, json, math, re, sys
import pcbnew
from pcbnew import ToMM

AREA_EPS = 0.001          # mm2


# option -> board.toml key: the board folder's value unless the option is given (no value is built in, issue 72)
FROM_BOARD = {"hole_keepout": "layout.hole_keepout", "holes": "layout.hole_refs", "hole_drill_min": "layout.hole_drill_min",
              "rail": "layout.rail", "ic": "layout.ic", "caps": "layout.cap_refs", "small": "layout.decap_max_nf",
              "limit": "layout.decap_limit", "ground": "power.ground", "silk": "layout.silk_height",
              "silk_refs": "layout.silk_refs", "tps": "layout.tp_refs"}


def opts(argv):
    p = argparse.ArgumentParser()
    p.add_argument("board")
    p.add_argument("--edge", action="append", default=[])
    p.add_argument("--hole-keepout", type=float)
    p.add_argument("--holes")
    p.add_argument("--allow-under", default="")
    p.add_argument("--rail")
    p.add_argument("--ic")
    p.add_argument("--not-supply", default="")
    p.add_argument("--small", type=float)
    p.add_argument("--limit", type=float)
    p.add_argument("--ground")
    p.add_argument("--silk", type=float)
    p.add_argument("--silk-refs")
    p.add_argument("--origin", nargs=2, type=float)
    p.add_argument("--rules")
    p.add_argument("--big-cap-min")
    p.add_argument("--place")
    p.add_argument("--json")
    a = p.parse_args(argv)
    from Tools.KiCadDesignTools.core import config
    cfg = config.load(a.rules) if a.rules else config.find(a.board)
    if cfg is None:
        raise config.ConfigError("%s is in no board folder (board.toml) and --rules names none: no board values" % a.board)
    for k, key in FROM_BOARD.items():
        if getattr(a, k, None) is None:
            setattr(a, k, cfg.need(key))
    a.origin = a.origin or list(cfg.origin)
    return a


def cap_nf(value):
    """'4.7uF/50V' -> 4700.0, '15pF C0G' -> 0.015; None when the value is not a capacitance."""
    m = re.match(r"\s*([0-9]*\.?[0-9]+)\s*([pnuµm]?)F", value)
    if not m:
        return None
    return float(m.group(1)) * {"p": 1e-3, "n": 1.0, "u": 1e3, "µ": 1e3, "m": 1e6, "": 1e9}[m.group(2)]


# ------------------------------------------------------------------------------------------- plain geometry (mm)

def poly_pts(chain):
    return [(ToMM(chain.CPoint(i).x), ToMM(chain.CPoint(i).y)) for i in range(chain.PointCount())]


def seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L = ax * ax + ay * ay
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def inside(p, pts):
    c = False
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i], pts[i - 1]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < x1 + (p[1] - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def point_poly_dist(p, pts):
    """0 inside, else the distance to the outline."""
    if inside(p, pts):
        return 0.0
    return min(seg_dist(p, pts[i - 1], pts[i]) for i in range(len(pts)))


def segs_cross(p1, p2, q1, q2):
    d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = d(q1, q2, p1), d(q1, q2, p2), d(p1, p2, q1), d(p1, p2, q2)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0) and d1 * d2 < 0 and d3 * d4 < 0


def poly_poly_dist(a, b):
    """Least distance between two simple polygons (0 when they touch or overlap, also when they cross with no
    vertex of one inside the other, like a plus sign)."""
    if any(inside(p, b) for p in a) or any(inside(p, a) for p in b):
        return 0.0
    if any(segs_cross(a[i - 1], a[i], b[j - 1], b[j]) for i in range(len(a)) for j in range(len(b))):
        return 0.0
    d = min(seg_dist(p, b[i - 1], b[i]) for p in a for i in range(len(b)))
    return min(d, min(seg_dist(p, a[i - 1], a[i]) for p in b for i in range(len(a))))


# ------------------------------------------------------------------------------------------- the board

class Part:
    def __init__(self, fp):
        self.fp = fp
        self.ref = fp.GetReference()
        self.bottom = fp.GetLayer() == pcbnew.B_Cu
        cy = fp.GetCourtyard(pcbnew.B_CrtYd if self.bottom else pcbnew.F_CrtYd)
        self.has_cy = cy.OutlineCount() > 0
        if self.has_cy:
            self.poly = pcbnew.SHAPE_POLY_SET(cy)
        else:
            bb = fp.GetBoundingBox(False)
            self.poly = pcbnew.SHAPE_POLY_SET()
            ch = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()),
                         (bb.GetLeft(), bb.GetBottom())):
                ch.Append(x, y)
            ch.SetClosed(True)
            self.poly.AddOutline(ch)
        self.pts = [pt for k in range(self.poly.OutlineCount()) for pt in poly_pts(self.poly.Outline(k))]
        self.outlines = [poly_pts(self.poly.Outline(k)) for k in range(self.poly.OutlineCount())]
        bb = self.poly.BBox()
        self.bbox = (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom()))
        self.centre = ((self.bbox[0] + self.bbox[2]) / 2, (self.bbox[1] + self.bbox[3]) / 2)


def pad_poly(pad, layer):
    ps = pad.GetEffectivePolygon(layer, pcbnew.ERROR_INSIDE)
    return [poly_pts(ps.Outline(k)) for k in range(ps.OutlineCount())]


def fab_bbox(fp, bottom):
    layer = pcbnew.B_Fab if bottom else pcbnew.F_Fab
    box = None
    for g in fp.GraphicalItems():
        if g.GetLayer() == layer and g.GetClass() != "PCB_TEXT" and g.GetClass() != "PCB_FIELD":
            bb = g.GetBoundingBox()
            w = ToMM(g.GetWidth()) / 2 if hasattr(g, "GetWidth") else 0.0      # the box includes half the stroke
            b = (ToMM(bb.GetLeft()) + w, ToMM(bb.GetTop()) + w, ToMM(bb.GetRight()) - w, ToMM(bb.GetBottom()) - w)
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def measure(a):
    board = pcbnew.LoadBoard(a.board)
    ox, oy = a.origin
    L = lambda p: (round(p[0] - ox, 3), round(p[1] - oy, 3))
    out = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(out, True)
    edge = poly_pts(out.Outline(0))
    ex0, ey0 = min(p[0] for p in edge), min(p[1] for p in edge)
    ex1, ey1 = max(p[0] for p in edge), max(p[1] for p in edge)
    parts = [Part(fp) for fp in board.GetFootprints()]
    placed = [p for p in parts if inside(p.centre, edge)]
    parked = sorted(p.ref for p in parts if p not in placed)
    R = {"board": a.board, "parts": {"total": len(parts), "placed": len(placed), "parked": parked}}
    edges = {}
    for e in a.edge:
        ref, side = e.split("=")
        edges[ref] = side.upper()

    # outside the outline (edge connectors may cross their own side only)
    bad = []
    for p in placed:
        side = edges.get(p.ref)
        for x, y in p.pts:
            if inside((x, y), edge) or point_poly_dist((x, y), edge) < 1e-4:
                continue
            ok = side and ((side == "L" and x < ex0 + 1e-6) or (side == "R" and x > ex1 - 1e-6) or
                           (side == "T" and y < ey0 + 1e-6) or (side == "B" and y > ey1 - 1e-6))
            if not ok:
                bad.append(p.ref)
                break
    R["outside"] = sorted(set(bad))

    # courtyard overlaps, same side
    ov, nocy = [], sorted(p.ref for p in placed if not p.has_cy)
    for i, p in enumerate(placed):
        for q in placed[i + 1:]:
            if p.bottom != q.bottom:
                continue
            if p.bbox[2] <= q.bbox[0] or q.bbox[2] <= p.bbox[0] or p.bbox[3] <= q.bbox[1] or q.bbox[3] <= p.bbox[1]:
                continue
            s = pcbnew.SHAPE_POLY_SET(p.poly)
            s.BooleanIntersection(q.poly)
            area = s.Area() / 1e12
            if area > AREA_EPS:
                ov.append((p.ref, q.ref, round(area, 3)))
    R["overlap"] = ov
    R["no_courtyard"] = nocy

    # mounting-hole keep-out
    holes = []
    for p in placed:
        if re.search(a.holes, p.ref) and any(ToMM(pd.GetDrillSize().x) >= a.hole_drill_min for pd in p.fp.Pads()):
            holes.append((p.ref, (ToMM(p.fp.GetPosition().x), ToMM(p.fp.GetPosition().y))))
    hk = []
    for p in placed:
        if any(p.ref == h for h, _ in holes):
            continue
        for h, c in holes:
            d = min(point_poly_dist(c, o) for o in p.outlines)
            if d < a.hole_keepout - 1e-6:
                hk.append((p.ref, h, round(d, 3)))
    R["hole"] = hk
    R["hole_keepout_mm"] = a.hole_keepout

    # rule areas (footprint and board) - LAY-6
    areas = []
    for p in placed:
        for z in p.fp.Zones():
            if z.GetIsRuleArea():
                areas.append((p.ref, z))
    for z in board.Zones():
        if z.GetIsRuleArea():
            areas.append(("board", z))
    ko, ko_info = [], []
    for owner, z in areas:
        flags = [n for n, f in (("pads", z.GetDoNotAllowPads()), ("footprints", z.GetDoNotAllowFootprints()),
                                ("tracks", z.GetDoNotAllowTracks()), ("vias", z.GetDoNotAllowVias()),
                                ("fills", z.GetDoNotAllowZoneFills())) if f]
        if not flags:
            continue
        zo = [poly_pts(z.Outline().Outline(k)) for k in range(z.Outline().OutlineCount())]
        layers = [l for l in z.GetLayerSet().Seq()]
        zb = z.GetBoundingBox()
        ko_info.append({"owner": owner, "name": z.GetZoneName(), "forbids": flags,
                        "layers": [board.GetLayerName(l) for l in layers],
                        "box": [*L((ToMM(zb.GetLeft()), ToMM(zb.GetTop()))), *L((ToMM(zb.GetRight()), ToMM(zb.GetBottom())))]})
        for p in placed:
            if p.ref == owner:
                continue
            if "footprints" in flags and any(poly_poly_dist(o, zz) == 0 for o in p.outlines for zz in zo):
                ko.append((p.ref, owner, z.GetZoneName() or "keep-out", "footprint"))
                continue
            if "pads" in flags:
                for pd in p.fp.Pads():
                    for l in layers:
                        if pd.IsOnLayer(l) and any(poly_poly_dist(pp, zz) == 0 for pp in pad_poly(pd, l) for zz in zo):
                            ko.append((p.ref, owner, z.GetZoneName() or "keep-out", "pad " + pd.GetNumber()))
                            break
    R["keepout"] = ko
    R["keepout_areas"] = ko_info

    # connectors on their edge
    ed = {}
    for ref, side in edges.items():
        p = next((q for q in placed if q.ref == ref), None)
        if p is None:
            ed[ref] = {"side": side, "placed": False}
            continue
        body = fab_bbox(p.fp, p.bottom) or p.bbox
        gap = {"L": body[0] - ex0, "R": ex1 - body[2], "T": body[1] - ey0, "B": ey1 - body[3]}
        nearest = min(gap, key=gap.get)
        ed[ref] = {"side": side, "placed": True, "body_gap": round(gap[side], 3), "nearest_side": nearest}
    R["edge"] = ed

    # LAY-5: bottom pads under top pads
    allow = set(r for r in a.allow_under.split(",") if r)
    tops = [(p.ref, pd, pad_poly(pd, pcbnew.F_Cu)) for p in placed if not p.bottom for pd in p.fp.Pads()
            if pd.IsOnLayer(pcbnew.F_Cu) and p.ref not in allow]
    under = []
    for p in placed:
        if not p.bottom:
            continue
        for pd in p.fp.Pads():
            if not pd.IsOnLayer(pcbnew.B_Cu) or pd.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                continue
            bp = pad_poly(pd, pcbnew.B_Cu)
            for ref, tp, tpp in tops:
                if ref == p.ref:
                    continue
                if any(poly_poly_dist(x, y) == 0 for x in bp for y in tpp):
                    under.append((p.ref + "." + pd.GetNumber(), ref + "." + tp.GetNumber()))
    R["under"] = under

    # decoupling
    rail = re.compile(a.rail)
    icre = re.compile(a.ic)
    caps = []
    for p in placed:
        if not re.search(a.caps, p.ref):
            continue
        nf = cap_nf(p.fp.GetValue())
        pads = list(p.fp.Pads())
        nets = [pd.GetNetname() for pd in pads]
        if nf is None or len(pads) != 2 or a.ground not in nets:
            continue
        rp = pads[0] if nets[1] == a.ground else pads[1]
        if not rail.search(rp.GetNetname()):
            continue
        c = rp.GetPosition()
        caps.append({"ref": p.ref, "nf": nf, "net": rp.GetNetname(), "xy": (ToMM(c.x), ToMM(c.y)), "bottom": p.bottom})
    pins = []
    skip = set(x for x in a.not_supply.split(",") if x)
    for p in placed:
        if not icre.search(p.ref):
            continue
        for pd in p.fp.Pads():
            n = pd.GetNetname()
            if n and rail.search(n) and "%s.%s" % (p.ref, pd.GetNumber()) not in skip:
                c = pd.GetPosition()
                pins.append({"ic": p.ref, "pin": pd.GetNumber(), "net": n, "xy": (ToMM(c.x), ToMM(c.y))})
    small_nets = set(c["net"] for c in caps if c["nf"] <= a.small + 1e-9)
    per_ic = {}
    for pn in pins:
        cand = [c for c in caps if c["net"] == pn["net"] and c["nf"] <= a.small + 1e-9]
        d, cref = (None, None)
        if cand:
            best = min(cand, key=lambda c: math.dist(c["xy"], pn["xy"]))
            d, cref = round(math.dist(best["xy"], pn["xy"]), 3), best["ref"]
        pn.update(dist=d, cap=cref)
        s = per_ic.setdefault(pn["ic"], {"pins": 0, "bulk_only": 0, "le1": 0, "le_limit": 0, "over": [], "worst": 0.0})
        if pn["net"] not in small_nets:
            s["bulk_only"] += 1
            continue
        s["pins"] += 1
        s["worst"] = max(s["worst"], d)
        if d <= 1.0:
            s["le1"] += 1
        if d <= a.limit + 1e-9:
            s["le_limit"] += 1
        else:
            s["over"].append((pn["pin"], pn["net"], d, cref))
    for c in caps:
        own = [pn for pn in pins if pn["net"] == c["net"]]
        if own:
            best = min(own, key=lambda pn: math.dist(c["xy"], pn["xy"]))
            c.update(pin=best["ic"] + "." + best["pin"], dist=round(math.dist(c["xy"], best["xy"]), 3))
        else:
            c.update(pin=None, dist=None)
    R["decoupling"] = {"limit": a.limit, "small_nf": a.small, "per_ic": per_ic,
                       "caps": [{k: (L(v) if k == "xy" else v) for k, v in c.items()} for c in caps]}

    R["spacing"] = spacing(a, board, placed, L)
    R["beside"] = beside(a, parts, placed)

    # silk room (reported only)
    sr = re.compile(a.silk_refs)
    silk = []
    near = lambda p, q, m: not (q.bbox[0] > p.bbox[2] + m or q.bbox[2] < p.bbox[0] - m or q.bbox[1] > p.bbox[3] + m or q.bbox[3] < p.bbox[1] - m)
    for p in placed:
        if not sr.search(p.ref):
            continue
        others = [q for q in placed if q is not p and q.bottom == p.bottom and near(p, q, 6)]
        if re.search(a.tps, p.ref):
            text = p.fp.GetValue()
            w, h = len(text) * 0.9 * a.silk + 0.3, a.silk + 0.3
            x0, y0, x1, y1 = p.bbox
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            boxes = {"N": (cx - w / 2, y0 - h, cx + w / 2, y0), "S": (cx - w / 2, y1, cx + w / 2, y1 + h),
                     "W": (x0 - w, cy - h / 2, x0, cy + h / 2), "E": (x1, cy - h / 2, x1 + w, cy + h / 2)}
            ok = []
            for side, b in boxes.items():
                pts = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]
                if not all(inside(q_, edge) for q_ in pts):
                    continue
                # blocked by a courtyard that overlaps the box with area (touching edges is fine)
                if any(min(x for x, _ in oo) < b[2] - 1e-6 and max(x for x, _ in oo) > b[0] + 1e-6 and
                       min(y for _, y in oo) < b[3] - 1e-6 and max(y for _, y in oo) > b[1] + 1e-6 and
                       poly_poly_dist(pts, oo) == 0
                       for q in others for oo in q.outlines):
                    continue
                ok.append(side)
            silk.append((p.ref, "".join(ok) or "-", not ok))
        else:
            d, who = min(((poly_poly_dist(o, oo), q.ref) for q in others for o in p.outlines for oo in q.outlines), default=(99.0, ""))
            de = 99.0 if p.ref in edges else min(min(p.bbox[0] - ex0, ex1 - p.bbox[2]), min(p.bbox[1] - ey0, ey1 - p.bbox[3]))
            if de < d:
                d, who = de, "edge"
            silk.append((p.ref, "%.2f %s" % (d, who), d < a.silk))
    R["silk"] = silk
    R["silk_mm"] = a.silk
    return R


SIZE_CODE = re.compile(r"(?<!\d)(\d{4})_\d{4}Metric")


def big_capacitor(p, big, caps):
    """True when part p is a capacitor of at least `big`: an imperial code ("0805": length code, the first two digits,
    compared) or a body length in mm (long side of the Fab outline, else of the courtyard)."""
    if big is None or not re.search(caps, p.ref):
        return False
    if isinstance(big, str) and re.fullmatch(r"\d{4}", big.strip()):
        m = SIZE_CODE.search(str(p.fp.GetFPID().GetLibItemName()))
        return bool(m) and int(m.group(1)[:2]) >= int(big.strip()[:2])
    box = fab_bbox(p.fp, p.bottom) or p.bbox
    return max(box[2] - box[0], box[3] - box[1]) >= float(big) - 1e-9


def spacing(a, board, placed, L):
    """LAY-4: the pairs of neighbouring parts on one side with too little room between their pads (module text)."""
    if not a.rules:
        return None
    from Tools.KiCadDesignTools.core import config
    cfg = config.load(a.rules)
    pr = cfg.rules()
    big = a.big_cap_min if a.big_cap_min is not None else cfg.get("layout.big_cap_min")
    names = pr.area_names
    areas = []
    for z in board.Zones():
        if not z.GetIsRuleArea():
            continue
        flags = (z.GetDoNotAllowPads() or z.GetDoNotAllowFootprints() or z.GetDoNotAllowTracks() or z.GetDoNotAllowVias()
                 or z.GetDoNotAllowZoneFills())
        if (z.GetZoneName() in names) if names is not None else not flags:
            areas.append((z.GetZoneName(), [poly_pts(z.Outline().Outline(k)) for k in range(z.Outline().OutlineCount())]))
    # outside (None): the narrowest net class; inside each rule area its own values (issue 130)
    need = {None: {"track": pr.w_out() + 2 * pr.clr_out(), "via": pr.via_out_min()[0] + 2 * pr.clr_out()}}
    for n, _ in areas:
        v = pr.area(n)
        need[n] = {"track": v.w + 2 * v.clr, "via": v.via[0] + 2 * v.clr}
    reach = max(v for d in need.values() for v in d.values())
    area_at = lambda q: next((n for n, ol in areas if any(inside(q, o) for o in ol)), None)

    def pads(p):
        layer = pcbnew.B_Cu if p.bottom else pcbnew.F_Cu
        out = []
        for pd in p.fp.Pads():
            if not pd.IsOnLayer(layer):
                continue
            polys = [o for o in pad_poly(pd, layer) if o]
            if not polys:
                continue
            xs = [x for o in polys for x, _ in o]
            ys = [y for o in polys for _, y in o]
            c = pd.GetPosition()
            out.append((pd.GetNumber(), pd.GetNetname(), polys, (min(xs), min(ys), max(xs), max(ys)), (ToMM(c.x), ToMM(c.y))))
        return out
    P = {p.ref: pads(p) for p in placed}
    box = {}
    for p in placed:
        bs = [x[3] for x in P[p.ref]]
        if bs:
            box[p.ref] = (min(x[0] for x in bs), min(x[1] for x in bs), max(x[2] for x in bs), max(x[3] for x in bs))
    apart = lambda u, v, m: u[0] > v[2] + m or v[0] > u[2] + m or u[1] > v[3] + m or v[1] > u[3] + m
    bigs = {p.ref for p in placed if big_capacitor(p, big, a.caps)}
    counted, same_net, field, n_pairs = [], [], [], 0
    nat = lambda r: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", r)]
    parts = sorted((p for p in placed if p.ref in box), key=lambda p: nat(p.ref))     # pairs and rows in reference order
    for i, p in enumerate(parts):
        for q in parts[i + 1:]:
            if p.bottom != q.bottom or apart(box[p.ref], box[q.ref], reach):
                continue
            best = None
            for pa in P[p.ref]:
                for qa in P[q.ref]:
                    if apart(pa[3], qa[3], reach):
                        continue
                    d = min(poly_poly_dist(x, y) for x in pa[2] for y in qa[2])
                    if best is None or d < best[0]:
                        best = (d, pa, qa)
            if best is None or best[0] <= 1e-6:            # touching or overlapping pads: not this check's case
                continue
            n_pairs += 1
            d, pa, qa = best
            mid = ((pa[4][0] + qa[4][0]) / 2, (pa[4][1] + qa[4][1]) / 2)
            ar = area_at(mid)
            kind = "via" if (p.ref in bigs or q.ref in bigs) else "track"
            lim = need[ar][kind]
            if d >= lim - 1e-6:
                continue
            row = {"a": p.ref + "." + pa[0], "b": q.ref + "." + qa[0], "gap": round(d, 3), "need": round(lim, 4), "for": kind,
                   "area": ar, "side": "B" if p.bottom else "F", "at": list(L(mid))}
            if pa[1] and pa[1] == qa[1]:
                same_net.append(dict(row, net=pa[1]))
            elif p.bottom and ar is not None and area_at(p.centre) and area_at(q.centre):
                field.append(row)
            else:
                counted.append(row)
    # the report's "inside": one set when the areas agree (as before issue 130: also without areas, from the
    # in-area values the rule file gives or its floors), else {area: set}
    rnd = lambda d: {k: round(x, 4) for k, x in d.items()}
    ins = {n: rnd(d) for n, d in need.items() if n is not None}
    if len({str(d) for d in ins.values()}) != 1:
        u = pr.uniform()
        ins = ins or ({} if u is None else rnd({"track": u.w + 2 * u.clr, "via": u.via[0] + 2 * u.clr}))
    else:
        ins = next(iter(ins.values()))
    return {"need": {"outside": rnd(need[None]), "inside": ins},
            "areas": [n for n, _ in areas], "big_cap_min": big, "big_caps": sorted(bigs), "pairs_checked": n_pairs,
            "count": len(counted), "pairs": counted, "same_net": same_net, "bga_field": field}


TOL_ALONG = 0.001         # mm: a part's offset along its side against the declared one


def beside(a, parts, placed):
    """The parts place.toml (--place) declares beside another, measured on the board (module text)."""
    if not a.place:
        return None
    from Tools.KiCadDesignTools.core import config
    from Tools.KiCadDesignTools.placement.place import beside_of, gap_from
    pl = config.load(a.place).placement()
    decl, bodies = pl.get("parts", {}), {k: tuple(v) for k, v in pl.get("bodies", {}).items()}
    by, on = {p.ref: p for p in parts}, {p.ref for p in placed}

    def pad_box(p, centres=False):
        """The box of the part's pads on its side: their copper, or (centres) their centres."""
        layer = pcbnew.B_Cu if p.bottom else pcbnew.F_Cu
        pads = [pd for pd in p.fp.Pads() if pd.IsOnLayer(layer)]
        if not pads:
            return None
        if centres:
            ps = [pd.GetPosition() for pd in pads]
            return (min(ToMM(q.x) for q in ps), min(ToMM(q.y) for q in ps), max(ToMM(q.x) for q in ps), max(ToMM(q.y) for q in ps))
        bs = [pd.GetBoundingBox() for pd in pads]
        return (min(ToMM(b.GetLeft()) for b in bs), min(ToMM(b.GetTop()) for b in bs),
                max(ToMM(b.GetRight()) for b in bs), max(ToMM(b.GetBottom()) for b in bs))
    def body_box(p):
        """The box of the part's body as place.toml gives it ([bodies], at the part's rotation) round its position."""
        c = p.fp.GetPosition()
        w, h = bodies[p.ref] if round(p.fp.GetOrientationDegrees()) % 180 == 0 else bodies[p.ref][::-1]
        return (ToMM(c.x) - w / 2, ToMM(c.y) - h / 2, ToMM(c.x) + w / 2, ToMM(c.y) + h / 2)
    # room between box u (the part) and box w (the one it stands beside) on each side of w
    gaps = lambda u, w: {"E": u[0] - w[2], "W": w[0] - u[2], "N": w[1] - u[3], "S": u[1] - w[3]}
    rows = []
    for ref, v in decl.items():
        if not isinstance(v, dict):
            continue
        of, side = beside_of(ref, v)
        row = {"ref": ref, "of": of, "side": side,
               "declared": {"gap": v["gap"], "gap_from": gap_from(ref, v), "along": v.get("along", 0.0), "rot": v["rot"] % 360},
               "sides": [], "body_gap": None, "field_gap": None, "ball_gap": None, "gap": None, "along": None, "rot": None,
               "fail": []}
        rows.append(row)
        p, q = by.get(ref), by.get(of)
        if p is None or q is None or ref not in on or of not in on:
            row["fail"].append("missing")
            continue
        gb = gaps(fab_bbox(p.fp, p.bottom) or p.bbox, fab_bbox(q.fp, q.bottom) or q.bbox)
        row["sides"] = [s for s in "ENSW" if gb[s] >= -1e-6]
        row["body_gap"] = round(gb[side], 4)
        fp_, fq = pad_box(p), pad_box(q)
        if fp_ and fq:
            row["field_gap"] = round(gaps(fp_, fq)[side], 4)
            row["ball_gap"] = round(gaps(pad_box(p, True), pad_box(q, True))[side], 4)
        pp, pq = p.fp.GetPosition(), q.fp.GetPosition()
        along = (pp.y - pq.y) if side in "EW" else (pp.x - pq.x)
        row["along"] = round(ToMM(along), 4)
        r = round(p.fp.GetOrientationDegrees(), 3) % 360
        row["rot"] = int(r) if r == int(r) else r
        if side not in row["sides"]:
            row["fail"].append("side")
        else:                           # the declared gap, measured as declared (issue 71): bodies or ball fields
            if row["declared"]["gap_from"] == "balls":
                row["gap"] = row["ball_gap"]
            elif ref in bodies and of in bodies:      # place.toml's bodies (may be larger than F.Fab) where they stand
                row["gap"] = round(gaps(body_box(p), body_box(q))[side], 4)
            if row["gap"] is None or abs(row["gap"] - row["declared"]["gap"]) > TOL_ALONG:
                row["fail"].append("gap")
        if abs((row["rot"] - row["declared"]["rot"] + 180) % 360 - 180) > 1e-3:
            row["fail"].append("rot")
        if abs(row["along"] - row["declared"]["along"]) > TOL_ALONG:
            row["fail"].append("along")
    return rows


def report(R):
    P = R["parts"]
    print("[parts]     placed %d / %d; parked %d%s" % (P["placed"], P["total"], len(P["parked"]),
                                                       (": " + " ".join(P["parked"])) if P["parked"] else ""))
    print("[outside]   %d %s" % (len(R["outside"]), " ".join(R["outside"])))
    print("[overlap]   %d %s" % (len(R["overlap"]), " ".join("%s/%s(%.3f)" % o for o in R["overlap"])))
    if R["no_courtyard"]:
        print("            no courtyard (bounding box used): " + " ".join(R["no_courtyard"]))
    print("[hole]      %d within %.1f mm of a hole centre %s" % (len(R["hole"]), R["hole_keepout_mm"],
                                                              " ".join("%s~%s(%.2f)" % h for h in R["hole"])))
    print("[keepout]   %d pads or parts in forbidding areas %s" % (len(R["keepout"]), " ".join("%s@%s" % (k[0], k[1]) for k in R["keepout"])))
    for k in R["keepout_areas"]:
        if k["owner"] != "board":
            print("            %s keep-out %s on %s forbids %s" % (k["owner"], k["box"], ",".join(k["layers"]), ",".join(k["forbids"])))
    print("[edge]      " + "  ".join("%s %s %s" % (r, e["side"], ("%+.2f" % e["body_gap"]) + ("" if e["nearest_side"] == e["side"] else " (nearest side %s)" % e["nearest_side"]))
                                    if e["placed"] else "%s not placed" % r for r, e in sorted(R["edge"].items())))
    print("[under]     %d bottom pads under top pads %s" % (len(R["under"]), " ".join("%s<%s" % u for u in R["under"])))
    D = R["decoupling"]
    print("[decoupling] per supply pin, nearest capacitor <= %g nF (limit %.1f mm):" % (D["small_nf"], D["limit"]))
    for ic, s in sorted(D["per_ic"].items()):
        print("            %-5s pins %3d  <=1mm %3d  <=%.1fmm %3d  worst %.2f%s%s" % (
            ic, s["pins"], s["le1"], D["limit"], s["le_limit"], s["worst"],
            ("  bulk-only rails %d" % s["bulk_only"]) if s["bulk_only"] else "",
            ("  over: " + " ".join("%s(%s %.2f %s)" % o for o in s["over"])) if s["over"] else ""))
    far = sorted((c for c in D["caps"] if c["dist"] is not None), key=lambda c: -c["dist"])
    print("            capacitors to their nearest pin: %d; farthest %s" % (
        len(D["caps"]), " ".join("%s %.2f" % (c["ref"], c["dist"]) for c in far[:6])))
    S = R.get("spacing")
    if S is None:
        print("[spacing]   LAY-4 not checked (no --rules board folder)")
    else:
        n = S["need"]
        ins = n["inside"]                                   # one set for every area, else {area: set} (issue 130)
        per = lambda k: ("%.4g" % ins[k]) if "track" in ins else "/".join("%.4g" % ins[a][k] for a in S["areas"] if a in ins) or "-"
        print("[spacing]   LAY-4: %d pairs with less room than a track (w + 2 x clr: %.4g outside, %s in %s) or, beside a "
              "capacitor >= %s, a via (%.4g / %s) (of %d neighbouring pairs); not counted: %d on one net, %d in a BGA "
              "back-side field" % (S["count"], n["outside"]["track"], per("track"), "/".join(S["areas"]) or "rule areas",
                                   S["big_cap_min"] if S["big_cap_min"] is not None else "(no big_cap_min: off)",
                                   n["outside"]["via"], per("via"), S["pairs_checked"], len(S["same_net"]), len(S["bga_field"])))
        for title, rows in (("", S["pairs"]), ("one net: ", S["same_net"]), ("BGA field: ", S["bga_field"])):
            if rows:
                print("            %s%s" % (title, " ".join("%s|%s %.3f<%.3g%s" % (r["a"], r["b"], r["gap"], r["need"],
                                                                                    "v" if r["for"] == "via" else "") for r in rows)))
    B = R.get("beside")
    if B is not None:
        bad = [b for b in B if b["fail"]]
        print("[beside]    %d of %d parts declared beside another off their declaration (side, gap, rotation, along) %s" % (
            len(bad), len(B), " ".join("%s(%s)" % (b["ref"], ",".join(b["fail"])) for b in bad)))
        f3 = lambda x: "%.3f" % x if x is not None else "-"
        for b in B:
            if "missing" in b["fail"]:
                continue
            dcl = b["declared"]
            print("            %s %s of %s: gap %s between the %s (declared %g); Fab body gap %.3f, ball field %s (pad copper), "
                  "%s (ball centres); along %+.3f (declared %+g), rot %s%s" % (
                b["ref"], b["side"], b["of"], f3(b["gap"]), "bodies" if dcl["gap_from"] == "body" else "ball centres",
                dcl["gap"], b["body_gap"], f3(b["field_gap"]), f3(b["ball_gap"]), b["along"], dcl["along"], b["rot"],
                "" if b["side"] in b["sides"] else " (lies %s)" % ("/".join(b["sides"]) or "across it")))
    flag = [s for s in R["silk"] if s[2]]
    print("[silk]      %d headers / test points; %d without room (test point: no side for its name; header: under %.1f mm "
          "to the next part or edge) %s" % (len(R["silk"]), len(flag), R["silk_mm"],
                                            " ".join("%s(%s)" % (s[0], s[1]) for s in flag)))


def main(argv):
    from Tools.KiCadDesignTools.core import config
    try:
        a = opts(argv)
    except config.ConfigError as e:
        print("place_check: %s" % e)
        return 2
    R = measure(a)
    report(R)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(R, f, indent=1, ensure_ascii=False)
    hard = len(R["outside"]) + len(R["overlap"]) + len(R["hole"]) + len(R["keepout"]) + len(R["under"])
    hard += sum(1 for b in R["beside"] or [] if b["fail"])
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
