"""Issue 265 in the geometry step (part of tests/fanout_geom/check.py, which runs it): a small supply's line inside its
own channel at the width the small level laid, on a small array with an assignment written by hand (no solver). Pitch
0.65, pads 0.30, the rule area BGA_MCU's values (track 0.09, clearance 0.09, via 0.30 / 0.15, hole to copper 0.2:
a via keeps max(0.15 + 0.09, 0.075 + 0.2) = 0.275 from a track's edge), min_seg_k 1.0 (a piece at least as long as it
is wide); [solve] small_first = "lanes" with issue 258's small_window_lines (the thin run). 8 x 3, ball (c, r) at
((c - 3.5) x 0.65, (r - 1) x 0.65) mm, site (i, j) at ((i - 4) x 0.65, (j - 1.5) x 0.65).

          1     2     3     4     5     6     7     8
      A   GND   GND   GND   GND   GND   GND   GND   GND      A2, A3, A4: vias at their SE sites (2, 1), (3, 1), (4, 1)
      B   VS    .     .     .     .     .     .     .        VS: via at its NE site (1, 1), L4 east along row B
      C   GND   GND   GND   GND   GND   GND   GND   GND      C2, C3: vias at their NE sites (2, 2), (3, 2)

VS's path on L4: lattice points (1, 1) .. (8, 1) (row B's line, y = 0), out east. Its steps 0 and 1 ((1,1)-(2,1),
(2,1)-(3,1)) pass between two vias (sites (2, 1) / (2, 2) and (3, 1) / (3, 2), at x -1.3 and -0.65, y -+0.325): room for
0.65 - 2 x 0.275 = 0.1, one 0.09 track on the line; step 2 ((3,1)-(4,1), x -0.325 .. 0.325) has A4's via (0, -0.325) on
its north flank only; steps 3 .. 6 have none. The small level's record: thin start 2 steps, wide [F, F, T, T, T, T, T].

1. ONE (VS class 0.2). Before (issue 258's thin run): steps 2 .. 6 keep the thin start's lane on y = 0; beside A4's via
   0.2 does not fit there (0.325 - 0.275 = 0.05 from the line, 0.1 needed), so the width step runs 0.09 to the last place
   it is tight, x = 0.1873 (sqrt(0.375^2 - 0.325^2) = 0.1871 past the via, on the grid), and 0.2 after it: 0.09 from
   (-1.625, 0) to (0.1873, 0), 1.8123 mm.
   Now: step 2 needs y >= -0.325 + 0.275 + 0.1 + 0.00001 = 0.05001 (south, the free flank); steps 3 .. 6 hold 0.2 at
   any |y| <= 0.325 - 0.045 - 0.1 = 0.18 (half the clearance from each free site line); the jog off the pinned step 1's
   line must be a 45 degree piece at least 0.2 long: 0.2 / sqrt(2) = 0.14142, 0.1415 on the grid. The fewest jogs: one,
   steps 2 .. 6 together at y = 0.1415 (in all their rooms), the jog centred on lattice point (3, 1) at x = -0.325:
   -0.325 -+ 0.07075 -> (-0.3957, 0) .. (-0.2542, 0.1415) (0.2001 mm, at 0.2), then 0.2 to the track end (3.875, 0.1415)
   (the rule area's edge 3.575 + the stub 0.3). The thin start ends at the jog: 0.09 from (-1.625, 0) to (-0.3957, 0),
   1.2293 mm. VS's first piece, from its via (-1.95, -0.325) to (-1.625, 0), 0.2 as before. The product lists the move
   (small_line.moved: VS, L4, 5 strips, 0.1415) and the thin pieces of the thin start as class B (steps 0 and 1).
2. GRID (VS class 0.4, the level's record: every step laid wide. No lane moves: 0.4 fits in no strip beside a via,
   2 x 0.275 + 0.4 > 0.65 and 0.275 + 0.4 + 0.045 > 0.65, and steps 3 .. 6 hold it on the line). The first
   piece from the via to (-1.625, 0) at 45 degrees: A2's and C2's vias (-1.3, -+0.325) are 0.4596 from its end (-1.625, 0),
   its nearest point to them: at most 2 x (0.45962 - 0.275 - 0.00001) = 0.3692 wide. Before: widen_small's steps (thin
   0.18 / 0.15 / 0.13 and the class 0.4): 0.18. Now a segment widen_small leaves at one width throughout takes the
   widest on a 0.01 mm grid that is clear, where the level laid its step (step 0) at the class width: 0.36. Everything else as before (widths 0.36, 0.09, 0.18, 0.09, 0.18, 0.09,
   0.4: the straight cut where the pinned vias leave 0.18 between them, as widen_small cuts it).
3. MARGIN (geometry.widen_small alone, segments laid by hand): two small supplies of two nets 0.3 apart centre to
   centre, P at 0.2 and Q at 0.09, both class 0.2, `beside` 0.1: Q fits 0.2 exactly (0.3 = 0.1 + 0.1 + 0.1). Before,
   widen_small kept 0.2 um more than the width step does (+ 2 grid units): 0.18. Now the width step's margin: 0.2.
"""
import shutil

from Tools.KiCadDesignTools.planning.fanout import geometry
from Tools.KiCadDesignTools.tests.fanout_geom import prefs

ROWS = ["GND GND GND GND GND GND GND GND", "VS . . . . . . .", "GND GND GND GND GND GND GND GND"]
TOP = '[solve]\nsmall_first = "lanes"\nsmall_window = "C"\nsmall_window_lines = true\n'
TRACK = '[[bga.U1.track]]\nnets = ["VS"]\nlayers = ["L4"]\nwidth = %s\n'
BOARD = prefs.BOARD.replace('nets = ["VA"]', 'nets = ["VS"]')
PINS = {"A2": {"via": {"site": [2, 1]}}, "A3": {"via": {"site": [3, 1]}}, "A4": {"via": {"site": [4, 1]}},
        "C2": {"via": {"site": [2, 2]}}, "C3": {"via": {"site": [3, 2]}}}
PATH = [[1, 1], [2, 1], [3, 1], [4, 1], [5, 1], [6, 1], [7, 1], [8, 1]]
CASES = {"one": ("0.2", {"width": 0.2, "fixed": True, "thin": 2, "wide": [False, False, True, True, True, True, True]}),
         "grid": ("0.4", {"width": 0.4, "fixed": True, "thin": 0, "wide": [True] * 7})}
# VS's lead on L4 by hand: (points, widths)
WANT = {"one": ([[-1.95, -0.325], [-1.625, 0.0], [-0.3957, 0.0], [-0.2542, 0.1415], [3.875, 0.1415]], [0.2, 0.09, 0.2, 0.2]),
        "grid": ([[-1.95, -0.325], [-1.625, 0.0], [-1.1336, 0.0], [-0.8164, 0.0], [-0.4836, 0.0], [-0.1664, 0.0], [0.6467, 0.0], [3.875, 0.0]],
                 [0.36, 0.09, 0.18, 0.09, 0.18, 0.09, 0.4])}
MOVED = {"one": [{"ball": "B1", "layer": "L4", "strips": 5, "max_mm": 0.1415}], "grid": []}
THIN_B = {"one": [(0, 0.6523), (1, 0.577)]}


def folder(root, name):
    width, small = CASES[name]
    balls = dict(PINS, B1=dict(prefs.lead("L4", PATH, "E", [1, 1]), small=small))
    return prefs.folder(root, "thin265_" + name, ROWS, top=TOP, bga=TRACK % width, balls=balls, board=BOARD)


def run(root, bad):
    def need(what, got, want):
        if got != want:
            bad.append("issue 265 %s: %r, by hand %r" % (what, got, want))
    said = []
    for name in CASES:
        code, prod, text = geometry.run(folder(root, name), quiet=True)
        G = prod["bga"]["U1"]
        need("%s: exit, findings" % name, (code, G["problems"]), (0, []))
        lead = [(t["pts"], t["w"]) for t in G["tracks"] if t["role"] == "lead" and t["ball"] == "B1"]
        need("%s: VS's lead" % name, lead, [WANT[name]])
        sl = G.get("small_line") or {}
        need("%s: the moves" % name, sl.get("moved"), MOVED[name])
        if name in THIN_B:
            need("%s: the thin pieces" % name, [(x["step"], x["mm"]) for x in sl.get("thin", []) if x["class"] == "B"], THIN_B[name])
            need("%s: class A thin" % name, [x for x in sl.get("thin", []) if x["class"] == "A"], [])
        said.append(name)
    # 3. the margin, widen_small alone (grid units: 0.1 um)
    S = geometry.Seg
    segs = [S("VP", "L4", (0, 0), (20000, 0), 2000, "lead", "P"), S("VQ", "L4", (0, 3000), (20000, 3000), 900, "lead", "Q")]
    K = dict(s=900, rvia=1500, rhole=750, h2c=2000, min_len=3000, ms=lambda w_: w_, cell=13000, gap=lambda p, q: 1000)
    out, rec = geometry.widen_small([("Q", [1300, 1500, 1800, 2000])], segs, [], [], "L1", K)
    need("margin: Q's width", [x.w for x in out if x.ball == "Q"], [2000])
    said.append("margin")
    return "issue 265: " + ", ".join(said)
