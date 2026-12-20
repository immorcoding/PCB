"""Issue 264 in the geometry step (part of tests/fanout_geom/check.py, which runs it): the pad-layer joins of a lattice
net ([[bga.<ref>.plane]] mesh = "lattice") to a via off the corner sites, and the bend of a thin straight line (R7,
`link`), on a small array with an assignment written by hand (no solver). Pitch 0.65, pads 0.30, the rule area
BGA_MCU's values (track 0.09 .. 0.1016, clearance 0.09, via 0.30 / 0.15, hole to copper 0.2), `bone` and `tie` 0.254;
ball (c, r) is "<row letter><c + 1>", a via site (i, j) the cell corner between columns i - 1, i and rows j - 1, j;
(c, r, 0) a via on the empty position (c, r), (c, r, 2) a corridor midpoint half a pitch south of it (issue 226).
5 x 6, centre between columns 2 and rows 2 / 3: ball (c, r) at ((c - 2) x 0.65, (r - 2.5) x 0.65) mm, site (i, j) at
((i - 2.5) x 0.65, (j - 3) x 0.65), half a pitch 0.325.

          1     2     3     4     5
      A   GND   GND   VA    GND   GND        VA A3: via at site (2, 1), its south-west corner (-0.325, -1.3)
      B   GND   GND   .     GND   GND        GND B2: via on the empty position (2, 1, 0) = (0, -0.975)
      C   GND   GND   .     GND   GND        GND D4: via on the corridor midpoint (2, 2, 2) = (0, 0)
      D   GND   VB    .     GND   GND        VB D2: via at site (2, 4) (-0.325, 0.65); VB F2: via at site (2, 5) (-0.325, 1.3)
      E   GND   GND   .     GND   GND        GND E2: via on the empty position (2, 4, 0) = (0, 0.975)
      F   GND   VB    GND   GND   GND

Column 3 rows B to E is empty (a corridor of four positions). The three GND joins (rules 1 and 2 of the issue):

1. B2 (-0.65, -0.975) to its via on the empty position east of it (0, -0.975). The two corner sites they share: (2, 1)
   at (-0.325, -1.3), which holds VA's via (another net), and (2, 2) at (-0.325, -0.65), empty. So two half-diagonals
   through (2, 2): (-0.65, -0.975) -> (-0.325, -0.65) -> (0, -0.975), 0.4596 each, at `bone` 0.254: from VA's via
   (-0.325, -1.3) both are 0.4596 away at their nearest (B2's centre, the via's centre), 0.4596 - 0.15 - 0.127 = 0.18
   clear; from VA's dog-bone (0, -1.625) -> (-0.325, -1.3), on the parallel line x + y = -1.625, 0.4596 - 0.254 = 0.2056.
   Before: one straight 0.65 east, which passes VA's via at 0.325 (0.325 - 0.15 - 0.127 = 0.048 < 0.09): narrowed to
   0.09 (bones_narrowed); now 0.254 and B2 is no longer in bones_narrowed.
2. D4 (0.65, 0.325) to its midpoint via (0, 0): 45 degrees to the corner site (3, 3) at (0.325, 0) on the via's row,
   then 0 degrees to the via: (0.65, 0.325) -> (0.325, 0) -> (0, 0), 0.4596 and 0.325, at 0.254. Before: one straight
   0.7267 at 26.6 degrees, and the lattice edge from the empty position (2, 3) (0, 0.325) to the site (3, 3) was left
   out (it crossed that bone); now it meets the bone's short piece at the site, a node of the lattice.
3. E2 (-0.65, 0.975) to its via on the empty position (0, 0.975): both shared corners hold VB's vias, (2, 4) and (2, 5):
   the straight dog-bone stays, (-0.65, 0.975) -> (0, 0.975), narrowed to 0.09 as before (0.325 from each via:
   0.325 - 0.15 - 0.045 = 0.13 clear, hole 0.325 - 0.075 - 0.045 = 0.205), and the product lists it (`bent` "kept":
   ball E2, site [2, 4, 0], both corners named).
Every other GND track on the pad layer is a lattice edge at 45 degrees; the only 0 / 90 degree GND pieces are D4's
short piece and E2's kept dog-bone. The two bent dog-bones are one track each (role "bone", three points).

4. The bend of a link (rule 3; geometry._link_bend on node paths in doubled coordinates: a position (c, r) is (2c, 2r),
   a site (i, j) is (2i - 1, 2j - 1)). The two half-diagonals of a link's bend are lattice edges, which the lattice
   pass itself draws wherever they are clear and are no loose end when it runs; so a link that can bend is rare in a
   whole step (lattice.py's RK3568 case 4 has one, -J17#443, which the lattice had left: its numbers there changed) and
   no small array is built for it here: the function is held on hand-made paths:
   a. site (1, 1) to site (2, 1): (1, 1) -> (3, 1), one pitch east; the bend's corner is a position either side, south
      (2, 2) first (the left-hand normal of east in the field's y-down axes is +y): (1, 1) -> (2, 2) -> (3, 1);
   b. the same with (2, 2) taken: (1, 1) -> (2, 0) -> (3, 1);
   c. both taken: none, the reason names both corners;
   d. a 45 degree piece first, then two pitches east: (0, 0) -> (1, 1) -> (5, 1): the corner on the side that carries
      the first piece on in a straight line, (1, 1) -> (2, 2) -> (3, 3) -> (4, 2) -> (5, 1), so (0, 0) -> (3, 3) -> (5, 1);
   e. a step that is not clear (the callback's reason) on the first side: the other side.
"""
import os

from Tools.KiCadDesignTools.planning.fanout import geometry
from Tools.KiCadDesignTools.tests.fanout_geom import prefs

ROWS = ["GND GND VA GND GND", "GND GND . GND GND", "GND GND . GND GND", "GND VB . GND GND", "GND GND . GND GND",
        "GND VB GND GND GND"]
VIAS = {"A3": {"via": {"site": [2, 1]}}, "B2": {"via": {"site": [2, 1, 0]}}, "D4": {"via": {"site": [2, 2, 2]}},
        "D2": {"via": {"site": [2, 4]}}, "F2": {"via": {"site": [2, 5]}}, "E2": {"via": {"site": [2, 4, 0]}}}
PLANE = '[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = "lattice"\nper_via = 4\nthin = [0.127, 0.1016]\nlink = true\n'
BOARD = prefs.BOARD.replace('nets = ["VA"]', 'nets = ["VA", "VB"]')
# the GND dog-bones by hand: ball -> (points, widths)
BONES = {"B2": ([[-0.65, -0.975], [-0.325, -0.65], [0.0, -0.975]], [0.254, 0.254]),
         "D4": ([[0.65, 0.325], [0.325, 0.0], [0.0, 0.0]], [0.254, 0.254]),
         "E2": ([[-0.65, 0.975], [0.0, 0.975]], [0.09])}
BENT = [{"ball": "B2", "net": "GND", "site": [2, 1, 0], "kind": "position", "corner": [-0.325, -0.65], "w": 0.254, "at": "empty"},
        {"ball": "D4", "net": "GND", "site": [2, 2, 2], "kind": "midpoint", "corner": [0.325, 0.0], "w": 0.254, "at": "empty"}]
KEPT = [{"ball": "E2", "net": "GND", "site": [2, 4, 0], "kind": "position",
         "why": "(-0.325, 0.65): the via of VB; (-0.325, 1.3): the via of VB"}]
# the 0 / 90 degree GND pieces on the pad layer: (from, to)
ORTHO = [((-0.65, 0.975), (0.0, 0.975)), ((0.325, 0.0), (0.0, 0.0))]
# 4. the link's bend by hand: (path, taken nodes, a step not clear) -> (bent path or None, the reason's words)
LINKS = [("a", [(1, 1), (3, 1)], set(), None, [(1, 1), (2, 2), (3, 1)]),
         ("b", [(1, 1), (3, 1)], {(2, 2)}, None, [(1, 1), (2, 0), (3, 1)]),
         ("c", [(1, 1), (3, 1)], {(2, 2), (2, 0)}, None, None),
         ("d", [(0, 0), (1, 1), (5, 1)], set(), None, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 2), (5, 1)]),
         ("e", [(1, 1), (3, 1)], set(), ((2, 2), (3, 1)), [(1, 1), (2, 0), (3, 1)])]


def folder(root, name="mesh264"):
    return prefs.folder(root, name, ROWS, bga=PLANE, balls=VIAS, board=BOARD)


def angle(a, b):
    return round(geometry.math.degrees(geometry.math.atan2(b[1] - a[1], b[0] - a[0]))) % 180


def run(root, bad):
    def need(what, got, want):
        if got != want:
            bad.append("issue 264 %s: %r, by hand %r" % (what, got, want))
    code, prod, text = geometry.run(folder(root), quiet=True)
    G = prod["bga"]["U1"]
    need("exit, findings", (code, G["problems"]), (0, []))
    bones = {t["ball"]: (t["pts"], t["w"]) for t in G["tracks"] if t["role"] == "bone" and t["net"] == "GND"}
    need("the GND dog-bones", bones, BONES)
    bent = G.get("bent") or {}
    need("the product's record", (bent.get("bones"), bent.get("kept")), (BENT, KEPT))
    need("bones narrowed", [x["ball"] for x in G["bones_narrowed"]], ["E2"])
    segs = [(tuple(a), tuple(b)) for t in G["tracks"] if t["net"] == "GND" and t["layer"] == "L1" for a, b in zip(t["pts"], t["pts"][1:])]
    need("GND pieces at 0 / 90 degrees", sorted(s for s in segs if angle(*s) in (0, 90)), sorted(ORTHO))
    need("GND pieces at other angles", sorted(s for s in segs if angle(*s) not in (0, 45, 90, 135)), [])
    if "格网外的过孔" not in text:
        bad.append("issue 264: the report has no line on the joins to vias off the corner sites")
    # 4. the link's bend
    said = []
    for name, path, taken, block, want in LINKS:
        free = lambda q, taken=taken: q not in taken
        clear = lambda p, q, block=block: "not clear" if block and {p, q} == set(block) else None
        try:
            got, why = geometry._link_bend(path, free, clear)
        except AttributeError as e:
            bad.append("issue 264 link %s: %s" % (name, e))
            continue
        need("link %s" % name, got, want)
        if want is None and not ("(2, 2)" in why and "(2, 0)" in why):
            bad.append("issue 264 link %s: the reason %r does not name both corners" % (name, why))
        said.append(name)
    return "issue 264: B2 and D4 bent at a corner site, E2 kept (both corners VB's), link bends %s" % " ".join(said)
