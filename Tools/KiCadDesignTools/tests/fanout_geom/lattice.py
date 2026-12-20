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
PLANE = '[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = "lattice"\n%s'
BOARD2 = prefs.BOARD.replace('nets = ["VA"]', 'nets = ["VA", "VB"]')
BLOCK = ["GND GND GND", "GND . GND", "GND GND GND"]
BLOCK_VIAS = {"A1": {"via": {"site": [0, 0]}}, "A2": {"via": {"site": [2, 1]}}, "C3": {"via": {"site": [3, 3]}}}
# check.py lattice179: the block with a via for every GND ball (the fan-out check wants each to reach one), on the
# outermost row of sites but A2's (2, 1)
BOARD_VIAS = {n: {"via": {"site": s}} for n, s in (("A1", [0, 0]), ("A2", [2, 1]), ("A3", [3, 0]), ("B1", [0, 2]), ("B3", [3, 2]),
                                                    ("C1", [0, 3]), ("C2", [1, 3]), ("C3", [3, 3]))}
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


# 4. The RK3568 package (tests/fanout's case 4, the 49 pairs: its stored assignment, 342 signal balls, 42 pairs as one
# unit) drawn with [[plane]] entries for GND (per_via 4, thin 0.127 / 0.1016) and the big supplies (VDD_CPU, VDD_LOGIC,
# VDD_GPU, VDD_NPU, DDRPHY_VDDQ, DDRPHY_VDDQL; per_via 2, as the case shares two balls on a via; thin = false), reach 0
# (the stored assignment has no ties), link = true; once with mesh = true (issues 161 - 171) and once with the lattice.
# The assignment is the same: the track ends, the pairs and their units do not change. Per net: the share on the
# lattice, orthogonal ball-to-ball tracks, the length thinner than `tie` (mm), pieces / largest, tracks per ball. The
# official boards (LP4X / EVB1, the same package, issue 179): GND 82 / 83 %, 2 / 2, 58.8 / 48.9 mm, 14 / 15 pieces,
# largest 194 / 193; the big supplies 97 - 100 %, 0, none thinner, one piece each but VDD_LOGIC (6 + 4). This case's
# signal balls are all connected (the survey's 342; the core board leaves 268 balls without a net), so its GND rings 1
# to 6 are cut by L1 leads: far more pieces than the official boards. As measured with issue 179's tools:
RK_NETS = ("GND", "VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU", "DDRPHY_VDDQ", "DDRPHY_VDDQL")
# mode -> net -> (on_lattice, ortho, thin_mm, pieces, largest, per_ball)
RK179 = {
    True: {
        'GND': (0.5961, 90, 46.748, 33, 118, {'1': 48, '2': 65, '3': 50, '4': 28, '5': 11, '6': 4, '7': 1, '8': 1}),
        'VDD_CPU': (0.507, 11, 0.0, 1, 10, {'2': 1, '3': 3, '4': 3, '5': 3}),
        'VDD_LOGIC': (0.5858, 6, 0.65, 2, 6, {'2': 6, '3': 4}),
        'VDD_GPU': (0.6796, 2, 0.0, 1, 5, {'1': 1, '2': 3, '3': 1}),
        'VDD_NPU': (0.614, 3, 0.65, 1, 5, {'2': 1, '3': 3, '4': 1}),
        'DDRPHY_VDDQ': (0.3613, 4, 2.6, 1, 8, {'2': 2, '3': 6}),
        'DDRPHY_VDDQL': (0.459, 3, 0.65, 2, 3, {'2': 4, '3': 2}),
    },
    'lattice': {
        # issue 264, rule 3: the link -J17#443 (0.127) bent from a straight pitch (0.65) into two half-diagonals
        # through the empty position (15, 7): thin 17.596 -> 17.865 mm (+ 2 x 0.4596 - 0.65), on the lattice 0.9435 -> 0.9457
        'GND': (0.9457, 0, 17.865, 36, 142, {'1': 68, '2': 69, '3': 57, '4': 14}),
        'VDD_CPU': (1.0, 0, 0.0, 1, 10, {'2': 3, '3': 7}),
        'VDD_LOGIC': (1.0, 0, 0.0, 2, 6, {'2': 5, '3': 2, '4': 3}),
        'VDD_GPU': (1.0, 0, 0.0, 1, 5, {'1': 1, '2': 3, '3': 1}),
        'VDD_NPU': (1.0, 0, 0.0, 1, 5, {'1': 1, '2': 1, '3': 3}),
        'DDRPHY_VDDQ': (1.0, 0, 0.0, 4, 2, {'1': 2, '2': 4, '3': 2}),
        'DDRPHY_VDDQL': (1.0, 0, 0.0, 2, 3, {'2': 3, '3': 2, '4': 1}),
    },
}


def rk_folder(root, mode):
    """tests/fanout's two RK3568 folders copied, case 4's fan.toml with the [[plane]] entries of `mode` (True, "lattice")."""
    import shutil
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fanout")
    base = os.path.join(root, "rk179_%s" % ("lattice" if mode == "lattice" else "mesh"))
    for d in ("bga065_636ball_6layer", "bga065_636ball_6layer_pairs"):
        shutil.copytree(os.path.join(here, d), os.path.join(base, d))
    f = os.path.join(base, "bga065_636ball_6layer_pairs")
    fan = open(os.path.join(f, "fan.toml"), encoding="utf-8").read()
    m = '"lattice"' if mode == "lattice" else "true"
    extra = ('[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nper_via = 4\nmesh = %s\nlink = true\n%s\n'
             '[[bga.U1.plane]]\nnets = ["VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU", "DDRPHY_VDDQ", "DDRPHY_VDDQL"]\nown_via = "all"\nper_via = 2\n'
             'mesh = %s\nlink = true\n%s\n') % (m, "thin = [0.127, 0.1016]\n" if mode == "lattice" else "", m,
                                               "thin = false\n" if mode == "lattice" else "")
    i = fan.index("[[group]]")
    open(os.path.join(f, "fan.toml"), "w", encoding="utf-8").write(fan[:i] + extra + fan[i:])
    return f


def rk3568(root, bad):
    out = {}
    for mode in (True, "lattice"):
        f = rk_folder(root, mode)
        code, prod, _ = geometry.run(f, assignment=os.path.join(f, "expect.json"), out=os.path.join(f, "out"), quiet=True)
        G = prod["bga"]["U1"]
        T = G["totals"]
        if code != 0 or G["problems"] or (T["ends"], T["pairs"], T.get("pairs_unit")) != (342, 49, 42):
            bad.append("issue 179 RK3568 %s: exit %s, findings %r, ends / pairs / units %r" % (mode, code, G["problems"][:3], (T["ends"], T["pairs"], T.get("pairs_unit"))))
        from Tools.KiCadDesignTools.planning.fanout import data
        B = data.load(f).bgas["U1"]
        gi, h = geometry.gi, geometry.gi(B.px) // 2
        out[mode] = {}
        for net in RK_NETS:
            items = [(tuple(gi(v) for v in a), tuple(gi(v) for v in b), gi(w)) for t in G["tracks"] if t["net"] == net and t["layer"] == "L1"
                     for a, b, w in zip(t["pts"], t["pts"][1:], t["w"])]
            st = geometry.plane_stats(B, net, items, gi(0.254), h, [tuple(gi(v) for v in x["pos"]) for x in G["vias"] if x["net"] == net], gi(0.15))
            out[mode][net] = (st["on_lattice"], st["ortho"], st["thin_mm"], st["pieces"], st["largest"], st["per_ball"])
            if mode == "lattice" and (G["mesh"][net]["on_lattice"], G["mesh"][net]["pieces"]) != (st["on_lattice"], st["pieces"]):
                bad.append("issue 179 RK3568 %s: the product's numbers %r, from its tracks %r" % (net, G["mesh"][net], st))
    if out != RK179:
        bad.append("issue 179 RK3568: per net (on lattice, ortho, thin mm, pieces, largest, per ball) %r, as measured %r" % (out, RK179))
    g0, g1 = out[True]["GND"], out["lattice"]["GND"]
    return "RK3568 case 4 (342 out, 42 units either way): GND on the lattice %.0f %% -> %.0f %% (official 82 / 83), orthogonal %d -> %d (2), " \
           "pieces / largest %d / %d -> %d / %d (14 / 194)" % (100 * g0[0], 100 * g1[0], g0[1], g1[1], g0[3], g0[4], g1[3], g1[4])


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
    # the self-check's item `lattice` (the drawing never makes either): an orthogonal tie A1-A2 and an edge from B1 to
    # the site (1, 2) with nothing else there, in grid units (half a pitch 3250)
    from Tools.KiCadDesignTools.planning.fanout import data
    B = data.load(os.path.join(root, "lattice179_block")).bgas["U1"]          # the folder of case 1 above
    S = geometry.Seg
    got = geometry.lattice_faults(B, "GND", [S("GND", "L1", (-6500, -6500), (0, -6500), 2540, "tie", "A1-A2"),
                                             S("GND", "L1", (-6500, 0), (-3250, 3250), 2540, "lattice", "B1-#0")], [], 3250, 1500)
    need("the item lattice", [(k, p, b) for k, _, p, b in got], [("ortho", (-6500, -6500), ["A1", "A2"]), ("loose", (-3250, 3250), ["B1"])])
    # mesh = true and no thin: refused with "thin" outside the lattice, the lattice with reach needs [cost] plane_via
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
    return "issue 179 lattice: " + "; ".join(said) + "; " + rk3568(root, bad)
