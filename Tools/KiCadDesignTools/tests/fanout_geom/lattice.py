"""Issue 179 in the geometry step (part of tests/fanout_geom/check.py, which runs it): the pad-layer ground drawn as the
official boards' 45 degree diamond lattice ([[bga.<ref>.plane]] mesh = "lattice"), each case on a small array with an
assignment written by hand (no solver). Pitch 0.65, pads 0.30, the rule area BGA_MCU's values (track 0.09 .. 0.1016,
clearance 0.09, via 0.30 / 0.15, hole to copper 0.2), `tie` 0.254; ball (c, r) is "<row letter><c + 1>", a via site (i,
j) the cell corner between columns i - 1, i and rows j - 1, j. An edge of the lattice is the half-diagonal (0.4596 mm)
from a ball position to one of its four corner sites.

1. BLOCK (3 x 3 GND, B2 empty), vias A1 (0, 0) and C3 (3, 3) outside, A2's at (2, 1) inside, per_via 4: 36 half-
   diagonals from the 9 positions, 3 of them the dog-bones; (0, 3) and (3, 0), the outer corners of A3 and C1, have no
   other edge: the two edges to them are loose ends and come off (loose 2); A3 and B3 reach A2's via as dog-bones to it
   (R1: role "mesh", in the via's list, as issue 164's), the empty B2 too (a position to a via of the net); 29 lattice
   edges besides, all 0.254. The empty position B2 and the three inner sites without a via are stars (4 edges each);
   no orthogonal ball-to-ball track; all of the length on the lattice; one piece of 8. With per_via 1 (the default):
   A3 and B3 do not reach A2's via (it would be a second dog-bone on it), the rest as before.
2. TRACK (prefs.MESH with A2 empty): SX (C2) leaves on L1 from its north-west site (1, 2) north through (1, 1) and
   between A1 and the empty A2: no edge to those three sites (the lead crosses them); A2's edges to (1, 1) and (1, 0)
   are not drawn, its edge to the rim site (2, 0) has nothing else there, and so the edge to (2, 1) is a loose end too
   and comes off with it; with B1's edge to (0, 1) and D3's to (3, 4): loose 4. 23 edges, the stars (2, 2), (1, 3),
   (2, 3), one piece of 8.
3. TRAP (5 x 4; GND row A, rows B to D VA / VB alternating so that no two neighbours share a net, B3 empty, C3 GND):
   the VA / VB vias of B2, B4, C2, C4 stand at C3's four corners, so C3 has no lattice edge. A thin straight line (R7,
   link = true) runs north from C3 to the empty B3, which the lattice joins to row A: it passes between the vias at
   (2, 2) and (3, 2), 0.325 from each: 0.127 and 0.1016 (thin) are not clear of their holes (0.325 - 0.075 - 0.2 = 0.05
   for half the width), the rule area's narrowest 0.09 is: one piece of 6. With thin = false the line would be 0.254,
   which is not clear: C3 stays apart and is listed (unjoined).
"""
import os

from Tools.KiCadDesignTools.planning.fanout import geometry
from Tools.KiCadDesignTools.tests.fanout_geom import prefs

lead = prefs.lead
PLANE = '[[bga.U1.plane]]\nnets = ["GND"]\nmesh = "lattice"\n%s'
BOARD2 = prefs.BOARD.replace('nets = ["VA"]', 'nets = ["VA", "VB"]')
BLOCK = ["GND GND GND", "GND . GND", "GND GND GND"]
BLOCK_VIAS = {"A1": {"via": {"site": [0, 0]}}, "A2": {"via": {"site": [2, 1]}}, "C3": {"via": {"site": [3, 3]}}}
TRACK = ["S1 . S3", "GND GND GND", "GND SX GND", "GND GND GND"]
TRACK_BALLS = {"A1": lead("L1", [[0, 0]], "N"), "A3": lead("L1", [[2, 0]], "N"), "C2": lead("L1", [[1, 2], [1, 1], [1, 0]], "N"),
               "B3": {"via": {"site": [3, 1]}}, "D1": {"via": {"site": [0, 4]}}}
TRAP = ["GND GND GND GND GND", "VA VB . VA VB", "VB VA GND VB VA", "VA VB VA VB VA"]
TRAP_VIAS = {"A1": {"via": {"site": [0, 0]}}, "B2": {"via": {"site": [2, 2]}}, "B4": {"via": {"site": [3, 2]}},
             "C2": {"via": {"site": [2, 3]}}, "C4": {"via": {"site": [3, 3]}}}
# the product's numbers per case, as worked out in the module text (the lengths: edges x 0.4596, the line 0.65)
WANT = {
    "block": {"on_lattice": 1.0, "ortho": 0, "widths": {"0.254": 15.627}, "thin_mm": 0.0, "stars": {"site": 3, "position": 1},
              "per_ball": {"3": 2, "4": 6}, "pieces": 1, "largest": 8, "field_mm": 15.627, "balls": 8, "edges": 29, "to_via": 2,
              "loose": 2, "islands": 0},
    "block_pv1": {"on_lattice": 1.0, "ortho": 0, "widths": {"0.254": 14.708}, "thin_mm": 0.0, "stars": {"site": 3, "position": 1},
                  "per_ball": {"2": 1, "3": 2, "4": 5}, "pieces": 1, "largest": 8, "field_mm": 14.708, "balls": 8, "edges": 29,
                  "to_via": 0, "loose": 2, "islands": 0},
    "track": {"on_lattice": 1.0, "ortho": 0, "widths": {"0.254": 11.49}, "thin_mm": 0.0, "stars": {"site": 3, "position": 0},
              "per_ball": {"1": 1, "2": 1, "3": 2, "4": 4}, "pieces": 1, "largest": 8, "field_mm": 11.49, "balls": 8, "edges": 23,
              "to_via": 0, "loose": 4, "islands": 0},
    "trap": {"on_lattice": 0.9307, "ortho": 0, "widths": {"0.09": 0.65, "0.254": 8.733}, "thin_mm": 0.65, "stars": {"site": 2, "position": 1},
             "per_ball": {"1": 1, "2": 1, "3": 1, "4": 3}, "pieces": 1, "largest": 6, "field_mm": 9.383, "balls": 6, "edges": 18,
             "to_via": 0, "loose": 3, "islands": 0, "links": 1, "unjoined": []},
    "trap_thick": {"on_lattice": 1.0, "ortho": 0, "widths": {"0.254": 8.733}, "thin_mm": 0.0, "stars": {"site": 2, "position": 0},
                   "per_ball": {"0": 1, "2": 1, "3": 1, "4": 3}, "pieces": 2, "largest": 5, "field_mm": 8.733, "balls": 6, "edges": 18,
                   "to_via": 0, "loose": 3, "islands": 0, "links": 0, "unjoined": ["C3"]}}
CASES = {"block": (BLOCK, BLOCK_VIAS, "per_via = 4\n", prefs.BOARD), "block_pv1": (BLOCK, BLOCK_VIAS, "", prefs.BOARD),
         "track": (TRACK, TRACK_BALLS, "", prefs.BOARD),
         "trap": (TRAP, TRAP_VIAS, "thin = [0.127, 0.1016]\nlink = true\n", BOARD2),
         "trap_thick": (TRAP, TRAP_VIAS, "thin = false\nlink = true\n", BOARD2)}


def folder(root, name):
    rows, balls, extra, board = CASES[name]
    return prefs.folder(root, "lattice179_" + name, rows, bga=PLANE % extra, balls=balls, board=board)


def run(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 179 %s: %r, by hand %r" % (what, got, want))
    for name in CASES:
        code, prod, text = geometry.run(folder(root, name), quiet=True)
        G = prod["bga"]["U1"]
        need("%s: exit, findings" % name, (code, G["problems"]), (0, []))
        need("%s: numbers" % name, G["mesh"]["GND"], WANT[name])
        if "焊盘层 45° 格网" not in text:
            bad.append("issue 179 %s: the report has no lattice line" % name)
        said.append("%s %d edges, %d pieces" % (name, G["mesh"]["GND"]["edges"], G["mesh"]["GND"]["pieces"]))
        if name == "block":                              # R1: two dog-bones to A2's via, in its list and grouped on the board
            need("block: dog-bones to A2's via", (sorted((t["ball"], t["pts"]) for t in G["tracks"] if t["role"] == "mesh"),
                                                  [v.get("mesh") for v in G["vias"] if v["balls"] == ["A2"]]),
                 ([("A3-A2", [[0.65, -0.65], [0.325, -0.325]]), ("B3-A2", [[0.65, 0.0], [0.325, -0.325]])], [["A3", "B3"]]))
        if name == "trap":                               # R7: the thin line between the two vias, 0.09
            need("trap: the thin line", [(t["pts"], t["w"]) for t in G["tracks"] if t["role"] == "link"], [([[0.0, 0.325], [0.0, -0.325]], [0.09])])
    # mesh = true and no thin: refused with "thin" outside the lattice, the lattice with reach needs [cost] plane_via
    from Tools.KiCadDesignTools.planning.fanout import data
    for what, bga, top, want in (("thin without the lattice", '[[bga.U1.plane]]\nnets = ["GND"]\nmesh = true\nthin = [0.127]\n', "", "thin is the lattice's"),
                                 ("reach without plane_via", PLANE % "reach = 1\n", "", "write [cost] plane_via"),
                                 ("thin below the narrowest", PLANE % "thin = [0.05]\n", "", "below the narrowest"),
                                 ("mesh = 1", '[[bga.U1.plane]]\nnets = ["GND"]\nmesh = 1\n', "", "true, false or \"lattice\"")):
        d = prefs.folder(root, "lattice179_bad_%d" % len(said), BLOCK, top=top, bga=bga, balls=BLOCK_VIAS)
        said.append("")
        try:
            data.load(d)
            bad.append("issue 179 %s: not refused" % what)
        except data.FanError as e:
            if want not in str(e):
                bad.append("issue 179 %s: %s" % (what, e))
    said = [s for s in said if s]
    return "issue 179 lattice: " + "; ".join(said)
