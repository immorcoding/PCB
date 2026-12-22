"""Regression benchmark for the corridors of a BGA's ball field (issue 226): data.py (the corridors from the footprint,
the via sites on a corridor's line: an empty position's centre and the midpoint between two of them, their clashes,
what they do to the strips beside them and what a midpoint's dog-bone closes, corridor_room), model.py (the room a
corridor position loses as a cost; a pair's two vias on two line sites one pitch apart), product.py (the corridors'
record), geometry.py (the vias and dog-bones on the line drawn clean) and check.py (the item `corridors`, counted
from copper).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_corridor.check

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy; nothing is written into the repository.

The array (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15, hole to copper 0.2),
9 x 7, six layers, the fan-out on L1, L4, L6; row D empty from D2 to D8 (one corridor of 7 positions, balls on both
sides), every other position a ball; the site rows beyond rows C and E reserved for a net without balls (VX), so a
ball of rows C and E has its via on the corridor's flank row or on its line. By hand, at these rules (a track's
centre keeps 0.32 mm from a via's centre): straight along the corridor between the two ball rows' centre lines fit 7
tracks per position with no via, 4 with one row (either flank or the line), 1 with both flank rows, 2 with a flank
row and the line (corridor_room).
   few    C3, C6, E5 ground: each takes the centre of the empty position beside it (one position's room 7 -> 4; a
          flank site would take it from two positions): no corridor position with vias on both flank rows.
   both   C3, C5, C7, E4, E6, E8 ground: all six on the line (centres D3 .. D8), none on a flank row.
   dense  C2 .. C8 and E2 .. E8 ground (14 vias, the line holds 7 at most): every ball has its via; two rows allowed.
   pair   C4 / C5 a `late` pair pinned to L6, the ground balls beside it (C3, C6) pinned to the flank sites at its
          sides (so no two adjacent flank sites are left: on two adjacent flank sites the pair would leave as a unit,
          [cost] split 200 more than the room): its two vias on two line sites one pitch apart (the centres D4, D5),
          one layer, one side, one unit (issue 228: a late pair is a unit; from a centre one track runs a step more
          alone, data.pair_steps); drawn clean.
   lead   the signal SX (C4) on L6 from the centre D4, then by hand from the midpoint D4-D5: its lead drawn from the
          side of its first cell, at 0 / 45 / 90 degrees, clean.
   low    `few` with the balls without a net as low-priority balls (unconnected = "low"): the low-priority room solve
          (model._low_corridor) keeps every low-priority ball out and the room no less.
   supply (issue 303) VS (C4), a supply that leaves as a track 0.2 wide on L4, its four corner sites taken by four signals pinned
          there, other tracks on L1: its via on a line site (before, its one dog-bone counted twice on the strip it
          crosses, so no line site was to be had and a signal stayed in); every ball out, drawn clean.
   hand   (data, no solve) the midpoint between D3 and D4: it clashes with the two flank sites beside it and the two
          centres, not with the four corner sites one pitch away (0.727 mm); its via closes the L4 strip D3-D4 and the
          L1 strip between the two positions, and stands at the flank of the four strips across the corridor beside
          it (L4) and of the four L1 strips along the site rows beside it; the dog-bone from C3 crosses the L1 strip
          between C3 and D3 and closes the site between them (0.145 mm from it); a centre's site and a corner site do
          not clash (0.46 mm); corridor_room 7 / 4 / 4 / 4 / 1 / 2 / 2 / 0 and its decomposition; pair_adjacent;
          check.corridors_item on hand-placed vias: 7 per position with none, 4 with one flank row, 1 with both, 4 with
          the line (centres), 2 with a flank row and the line.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import copy, os, sys, tempfile, shutil

from Tools.KiCadDesignTools.planning.fanout import assign, check, data, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn

OUTER = "- - - - - - - - -"
MAP = """
A %s
B %s
C %s
D - . . . . . . . -
E %s
F %s
G %s
"""
CASES = {"few": ("- - GND - - GND - - -", "- - - - GND - - - -"),
         "both": ("- - GND - GND - GND - -", "- - - GND - GND - GND -"),
         "dense": ("- GND GND GND GND GND GND GND -", "- GND GND GND GND GND GND GND -"),
         "pair": ("- - GND REFP REFN GND - - -", OUTER),
         "lead": ("- - - SX - - - - -", OUTER),
         "low": ("- - GND - - GND - - -", "- - - - GND - - - -"),
         "supply": ("- - S1 VS S2 - - - -", OUTER)}
BOARD = """
[board]
name = "syncorr"
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[power]
ground = "GND"
nets = []
[pairs]
detect = true
[[pairs.class]]
name = "ref"
match = ["REF*"]
width = 0.09
gap = 0.12
late = true
"""
FAN = """[solve]
time = 60
[bga.U1]
layers = ["L1", "L4", "L6"]
outward = false
[[bga.U1.reserve]]
net = "VX"
rect = [-3.0, -0.975, 3.0, -0.975]
[[bga.U1.reserve]]
net = "VX"
rect = [-3.0, 0.975, 3.0, 0.975]
"""
SUPPLY_B = "S5 S6 S7 S3 S4 S8 S9 S10 S11"                   # row B of the case `supply` (S5 .. leave on L1 beside them)
PIN_SUPPLY = """[[bga.U1.track]]
nets = ["VS"]
layers = ["L4"]
width = 0.2
""" + "".join('[[pin]]\nbga = "U1"\nballs = ["%s"]\nsite = "%s"\nlayer = "L6"\n' % x
              for x in (("B4", "SW"), ("B5", "SW"), ("C3", "SE"), ("C5", "SW")))
PIN_LEAD = """[[pin]]
bga = "U1"
balls = ["C4"]
layer = "L6"
"""
PIN = """[[pin]]
bga = "U1"
balls = ["C4", "C5"]
layer = "L6"
[[pin]]
bga = "U1"
balls = ["C3"]
site = "SE"
[[pin]]
bga = "U1"
balls = ["C6"]
site = "SW"
"""


class _Pad:
    def __init__(self, pos, r, layers):
        self.shape, self.pos, self.r, self.box, self.poly, self.layers, self.net = "circle", tuple(pos), r, None, None, layers, None


class _Cu:
    def __init__(self, vias, pads):
        self.vias, self.pads, self.segs = vias, pads, []


def hand(B, bad):
    """The data-level checks of `hand` on the dense case's data (every line site there)."""
    if [(k["name"], k["dir"], len(k["cells"])) for k in B.corridors] != [("D2-D8", "row", 7)]:
        bad.append("hand: corridors %s" % [(k["name"], k["dir"], len(k["cells"])) for k in B.corridors])
        return
    m = (2, 3, 1)                                            # between D3 (2, 3) and D4 (3, 3)
    if m not in B.mid_sites or (2, 3, 0) not in B.empty_sites or len(B.mid_sites) != 6 or len(B.line_sites) != 13:
        bad.append("hand: line sites %d (mids %d)" % (len(B.line_sites), len(B.mid_sites)))
        return
    near = sorted({q for p, q in B.clash if p == m} | {p for p, q in B.clash if q == m})
    if near != sorted([(3, 3), (3, 4), (2, 3, 0), (3, 3, 0)]):
        bad.append("hand: the midpoint's clashes %s" % near)
    if any(m_ in (p, q) and c in (p, q) for p, q in B.clash for m_ in [(3, 3, 0)] for c in [(3, 3), (4, 3), (3, 4), (4, 4)]):
        bad.append("hand: a centre clashes with a corner site")
    fx = B.line_fx[m]
    if fx["in_closed"] != [((2, 3), (3, 3))] or fx["pad_closed"] != [((3, 3), (3, 4))]:
        bad.append("hand: closed %s / %s" % (fx["in_closed"], fx["pad_closed"]))
    if sorted(fx["in_stand"]) != sorted([(((2, 2), (2, 3)), 1), (((2, 3), (2, 4)), 1), (((3, 2), (3, 3)), 0), (((3, 3), (3, 4)), 0)]):
        bad.append("hand: stand-ins L4 %s" % fx["in_stand"])
    if sorted(fx["pad_stand"]) != sorted([(((2, 3), (3, 3)), 1), (((2, 4), (3, 4)), 0), (((3, 3), (4, 3)), 1), (((3, 4), (4, 4)), 0)]):
        bad.append("hand: stand-ins L1 %s" % fx["pad_stand"])
    if data.bone_fx(B, "C3", m) != ([((2, 3), (3, 3))], [(3, 3)]):
        bad.append("hand: C3's bone %s" % (data.bone_fx(B, "C3", m),))
    room = [data.corridor_room(B, "row", *x) for x in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 0), (0, 1, 1), (1, 1, 1))]
    if room != [7, 4, 4, 4, 1, 2, 2, 0]:
        bad.append("hand: corridor_room %s" % room)
    if data.room_terms(B, "row") != {(0,): 3, (1,): 3, (2,): 3, (0, 1): -1, (1, 2): -1}:
        bad.append("hand: room_terms %s" % data.room_terms(B, "row"))
    if sorted(data.pair_adjacent(B, (3, 3, 0))) != [(2, 3, 0), (4, 3, 0)] or sorted(data.pair_adjacent(B, m)) != [(1, 3, 1), (3, 3, 1)]:
        bad.append("hand: pair_adjacent %s / %s" % (data.pair_adjacent(B, (3, 3, 0)), data.pair_adjacent(B, m)))
    # issue 228: a bend in the first cell of a track from a line-centre via (it comes in from the south on the cell's
    # centre line and turns east 0.21 mm south of it, the RK3568 PCIE20_REFCLK case at 0.1 um a unit): with the shortest
    # segment's leg on that side it is 0.0041 mm short; the straight from the via is that leg
    V = {"leg": 500, "emin": 708, "sep": 2888, "tmin": 1000, "tmax": 1500, "psep": 3487}
    pres = {"nw": 3200, "ne": 3200, "se": None, "sw": None}
    for free, want in ((None, True), ("S", False)):
        _, bad_ = geometry._cell(3250, [{"ball": "X", "i": 1, "a": ("S", 0), "b": ("E", 2100), "free": free}], pres, V)
        if bool(bad_) != want:
            bad.append("hand: first-cell bend with free side %s: %s" % (free, bad_ or "fits"))
    # the check's counting on hand-placed vias (C: the array's centre in the geometry's frame)
    C = B.centre
    at = lambda xy: (C[0] + xy[0], C[1] + xy[1])
    via = lambda s: ("X", at(B.via_xy(s)), 0.30, 0.15)
    north = [(i, 3) for i in range(1, 9)]
    south = [(i, 4) for i in range(1, 9)]
    pads = [_Pad(at(B.xy(b.c, b.r)), 0.15, ["L1"]) for b in B.balls.values()]
    for what, vias, want in (("none", [], 7 * 7), ("one row", north, 4 * 7), ("both rows", north + south, 1 * 7),
                             ("line", [(c, 3, 0) for c in range(1, 8)], 4 * 7), ("row and line", north + [(c, 3, 0) for c in range(1, 8)], 2 * 7)):
        got = check.corridors_item(B, _Cu([via(s) for s in vias], pads), C, ["L1", "L4", "L6"], 0.09, 0.09, 0.2)
        if got["totals"]["room"].get("L4") != want:
            bad.append("hand: corridors item, %s: L4 %s (want %d)" % (what, got["totals"]["room"], want))


def corr(U):
    return (U.get("totals") or {}).get("corridors") or {}


def main():
    bad, info = [], []
    root = tempfile.mkdtemp(prefix="fanout_corridor_")
    try:
        got, prods = {}, {}
        for name, (rc, re_) in CASES.items():
            rows = MAP % (OUTER, SUPPLY_B if name == "supply" else OUTER, rc, re_, OUTER, OUTER)
            fan = FAN.replace("outward = false", "outward = false\nunconnected = \"low\"") if name == "low" else \
                FAN.split("[[bga.U1.reserve]]")[0] if name == "supply" else FAN
            d = syn.folder(root, name, rows, fan + {"pair": PIN, "lead": PIN_LEAD, "supply": PIN_SUPPLY}.get(name, ""), {},
                           BOARD.replace("nets = []", 'nets = ["VS"]') if name == "supply" else BOARD)
            code, prod, problems = assign.run(d, quiet=True)
            U = prod["bga"]["U1"]
            got[name] = (d, U)
            prods[name] = prod
            if code != 0 or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            T = corr(U)
            vias = {n: b["via"]["site"] for n, b in U["balls"].items() if b.get("via")}
            info.append("%s: corridors %s; vias %s" % (name, {k: T.get(k) for k in ("vias", "line_vias", "mid_vias", "two_rows", "room")},
                                                        " ".join("%s%s" % (n, v) for n, v in sorted(vias.items()))))
            if name in ("few", "both", "pair", "supply"):
                gc, gp, _ = geometry.run(d, quiet=True)
                G = gp["bga"]["U1"]
                if gc != 0 or G["problems"]:
                    bad.append("%s: geometry exit %d %s" % (name, gc, [p["text"] for p in G["problems"]][:4]))
        U = got["few"][1]
        if corr(U).get("two_rows") or U["no_via"] or min(min(c["room"]) for c in U["corridors"]) < 4:
            bad.append("few: two rows %s, no via %s, least room %s" % (corr(U).get("two_rows"), U["no_via"],
                                                                     min(min(c["room"]) for c in U["corridors"])))
        U = got["both"][1]
        if corr(U).get("two_rows") or corr(U).get("line_vias") != 6 or U["no_via"]:
            bad.append("both: two rows %s, line vias %s (6), no via %s" % (corr(U).get("two_rows"), corr(U).get("line_vias"), U["no_via"]))
        U = got["low"][1]                                 # the low-priority room solve: no fewer out, no less room
        Ph = U["solve"].get("low") or {}
        cr = Ph.get("corridor") or {}
        info.append("low: low-priority balls %s / %s, room solve %s" % (Ph.get("out"), Ph.get("of"), cr))
        if not cr or cr["out"][1] < cr["out"][0] or (cr["kept"] and cr["room"][1] < cr["room"][0]) or Ph.get("out") != Ph.get("of"):
            bad.append("low: %s / %s out, room solve %s" % (Ph.get("out"), Ph.get("of"), cr))
        U = got["dense"][1]
        if U["no_via"] or corr(U).get("vias") != 14:
            bad.append("dense: no via %s, corridor vias %s (14)" % (U["no_via"], corr(U).get("vias")))
        U = got["supply"][1]                                 # issue 303
        vs = U["balls"]["C4"]
        on_l1 = sum(1 for b in U["balls"].values() if b.get("layer") == "L1" and len(b.get("nodes") or ()) > 1)
        if U["left"] or vs.get("layer") != "L4" or len((vs.get("via") or {}).get("site") or ()) != 3 or not on_l1:
            bad.append("supply: left %s, VS on %s at %s, %d tracks through the field on L1 (want none left, L4, a line site, some)" % (
                U["left"], vs.get("layer"), (vs.get("via") or {}).get("site"), on_l1))
        U = got["pair"][1]
        pr = (U.get("pairs") or [{}])[0]
        v = pr.get("vias") or [None, None]
        if not (v[0] and v[1] and len(v[0]) == 3 and tuple(v[1]) in data.pair_adjacent(data_of(got["pair"][0]), tuple(v[0]))) \
                or pr.get("fail") or pr.get("layer") != "L6" or not pr.get("side") or not pr.get("unit"):
            bad.append("pair: %s" % {k: pr.get(k) for k in ("vias", "layer", "side", "unit", "fail", "why")})
        # lead: the signal SX (C4, pinned to L6) on the centre D4, moved by hand to the midpoint D4-D5 (its path from the
        # same node D4): the geometry draws its lead from the side of the cell, at 0 / 45 / 90 degrees, clean
        d, U = got["lead"]
        sx = U["balls"]["C4"]
        if not (sx.get("via") and sx["via"]["site"] == [3, 3, 0] and sx.get("nodes") and tuple(sx["nodes"][0]) == (3, 3)):
            bad.append("lead: SX not on the centre D4 from (3, 3) (%s, %s)" % (sx.get("via"), sx.get("nodes")))
        else:
            A = copy.deepcopy(prods["lead"])
            A["bga"]["U1"]["balls"]["C4"]["via"] = dict(sx["via"], site=[3, 3, 1])
            gc, gp, _ = geometry.run(d, assignment=A, quiet=True, write=False)
            G = gp["bga"]["U1"]
            lead = next((t for t in G["tracks"] if t.get("ball") == "C4" and t["role"] == "lead"), None)
            vx = tuple(round(v_, 4) for v_ in data_of(d).via_xy((3, 3, 1)))      # (the product's frame: the BGA's centre)
            info.append("lead: geometry %d, first points %s, via %s" % (gc, (lead or {}).get("pts", [])[:3], vx))
            if gc != 0 or G["problems"] or lead is None or tuple(round(v_, 4) for v_ in lead["pts"][0]) != vx:
                bad.append("lead: geometry exit %d %s, lead %s" % (gc, [p["text"] for p in G["problems"]][:4], (lead or {}).get("pts", [])[:3]))
        hand(data_of(got["dense"][0]), bad)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_corridor: %s" % "; ".join(bad))
        print("\n".join(info))
        return 1
    print("OK fanout_corridor: one corridor D2-D8; few / both: vias on the line, no two rows; dense: every ball its via; "
          "a late pair on two adjacent line sites; a supply track on a line site; the line sites' clashes, stand-ins, dog-bones and room by hand")
    print("\n".join(info))
    return 0


def data_of(d):
    return data.load(d).bgas["U1"]


if __name__ == "__main__":
    sys.exit(main())
