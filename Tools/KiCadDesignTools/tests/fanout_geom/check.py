"""Regression benchmark for the BGA fan-out's geometry step and what goes with it (issue 75): planning/fanout/
geometry.py (the drawing), draw.py (onto the board), read.py (the track ends for routes files), the route step's call.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_geom.check

Judged from outside: an assignment and the data files in; the product fan_geom.json, the board file and the verdict of
the fan-out check (planning.fanout.check, which reads the board and knows nothing of the geometry step) out. Boards
are built by pcbnew in a temp folder with the profile-C rule files of the busroute bench; nothing is written into
the repository. Two small solves (system Python, scipy) and two DRCs, each through core.heavy, one at a time.

1. A 5 x 5 array by hand: pitch 0.65, pads 0.30, centre (20, 20), rule area +-2.6, the stub 0.3 (the rule values'
   `extend`); track / clearance 0.09, via 0.30 / 0.15, hole to copper 0.2; `bone` and `tie` 0.254. It is the array of
   the fan-out check's benchmark, whose positive board was drawn by hand; here the assignment is written by hand and
   the geometry step has to draw that board. Positions relative to the centre; balls (c, r) at ((c - 2) * 0.65,
   (r - 2) * 0.65), via sites (i, j) at ((i - 2.5) * 0.65, (j - 2.5) * 0.65).

            1     2     3     4     5
        A   S1    S2    S3    S4    S5        ring 1 leaves on L1: row A north, row E south, column 1 west, column 5
        B   S6    CK_P  GND   VA    S8        east: one segment from the pad to 2.9 (0.3 outside the rule area)
        C   S9    CK_N  S7    VA    S10
        D   S11   GND   S12   VA    S13
        E   S14   S15   S16   S17   S18

   CK_P  via at its NW site (1, 1); L3 west through the lattice point (0, 1):
         (-0.975, -0.975) -> 45 degrees onto the row line -> (-1.3, -0.65) -> (-2.9, -0.65)
   CK_N  via at its SW site (1, 3); L3 west through (0, 2): (-0.975, 0.325) -> (-1.3, 0) -> (-2.9, 0)
   S7    via at its NE site (3, 2); L4 north through (2, 1), (2, 0): (0.325, -0.325) -> (0, -0.65) -> (0, -2.9); it
         passes the GND via of B3 at 0.325: hole edge to track 0.325 - 0.075 - 0.045 = 0.205
   S12   L1 from its pad south through the sites (2, 4), (2, 5): (0, 0.65) -> (-0.325, 0.975) -> (-0.325, 2.9)
   GND   B3 via at (3, 1), D2 at (1, 4); VA: B4 and C4 share the via at (4, 2), D4 at (4, 4)
   Dog-bones: pad centre to via centre, 0.4596 long; 0.09 for the three signals, 0.254 for the two GND and three VA
   balls (each 0.46 from the next pad or via centre: 0.46 - 0.15 - 0.127 = 0.183 clear).
   Ties: VA C4 - D4 is drawn (0.254; nothing near). VA B4 - C4 is not: S7's via stands in the cell beside it, its pad
   edge 0.325 - 0.15 = 0.175 from the tie's centre line, 0.048 from its edge (clearance 0.09). GND has no two
   neighbours.
   Totals: 20 track ends (L1 17, L3 2, L4 1; N 6, E 3, S 6, W 5), 7 vias, 8 dog-bones, 1 tie + 1 left out, 33
   segments. Track ends in order, left to right going out: north on L1 S1 .. S5; west on L3 CK_N (y 0) then CK_P
   (y -0.65): the pair CK beside each other, 0.65 apart. On the board the fan-out check has the numbers of its own
   benchmark: 20 / 20 out, 7 vias on sites, one shared via (VA, B4 + C4); since issue 160 it fails the pair CK alone
   (its ends 0.65 apart, the pair's pitch 0.18: this hand-made pair is two tracks, not a unit).
   Variants: `wide` 0.1016: S7's L4 track passes the GND via 0.9 um short of what 0.1016 needs; since issue 177 its
   lane moves that much west (the GND via's side has no other copper) and it is 0.1016 all the way (before: 0.09 only
   where it passed the via, 0.1016 before and after; by hand below), every track end 0.1016 but the pair CK's (0.09:
   since issue 181 `wide` never applies to a pair); two runs give the same bytes, on the board too; a product edited by hand is refused by `draw
   --check`; a crossing the assignment lists is not drawn (the second ball has no track, the check says no_exit); a
   pair leaving by two sides is a finding; the track ends through planning.fanout.read, and a routes file that
   builds on `lead` passes busroute's geometry checks; the route step of the driver draws the fan-out (dry run).
   Two pieces by hand below: one cell with a lead and a turn that only fit when the lead gives way (geometry._cell),
   and two flows that cross (product.embed).

2. The RK3568 package (fixtures of tests/fanout: the four stored assignments of the survey's cases): each is drawn
   with the values decided for it (wide 0.1016, bone and tie 0.254), the product has no finding, and the board passes
   the fan-out check with all 342 signal balls out, the layers and the via count of the assignment, as many shared
   vias as the assignment shares, each with its dog-bones in a KiCad group (issue 128). A DRC of case 4 (the pairs)
   with the profile's rule file (the frozen copy below, its area rules written per area (issue 130), plus the template's corner_shared_via) must be free of
   clearance, hole clearance, short, crossing, short-segment and track_angle findings. A second DRC without the
   exception (the frozen copy as it is) reports track_angle exactly at the shared vias of fan_geom.json whose two
   dog-bones meet at 90 degrees (net, layer, position; one corner, two reports each; docs/tools.md K68) and nowhere
   else. Issue 160: case 4's stored assignment is a count (no costs: the units are the paths' alone, 43 of 49, six
   left as two tracks because their unit crossed another track or turned back in one cell): the check fails some of
   its 49 pairs on the pair item (most for a ring-1 / ring-2 track alone over 1.0 mm, K107) and nothing else (the
   number is printed).

3. A 96-ball DDR3 memory, 0.8 mm pitch (fixture bga080_96ball_6layer/: KiCad's footprint and the JEDEC ball-out of its
   symbol; rule values 0.1016 / 0.127, via 0.4 / 0.2, its rule area BGA_SDRAM's own (issue 130); the lower byte lane pinned to L6, the
   address lines to L4): solved here (a few seconds), drawn, on the board: 52 / 52 out, L4 18, L6 11, the three pairs
   each by one side. This fixture is where a pair first left by two sides (DDR_CK round a corner of the block): the
   assignment now gives such a pair a flow of its own. Issue 160: the pairs leave as units; the check may fail one
   only for a track that runs alone a little over [pairs] uncoupled (the ball behind the other one's pad on the pad
   layer, about 1.016 mm, K109), and the line names them.

4. The H743's BGA (fixture bga065_201ball_6layer/: U201 of the frozen board, read only, its numbers stored below):
   solved, drawn, on the board, all 129 signal balls out. Compared by numbers only, nothing of that board is touched:
   the fan-out as drawn there (planning.fanout.check on a copy, 2026-12-02) has 129 / 129 out on L1 20, L3 35, L4 34,
   L6 40 with 194 vias in the rule area, and 42 of its 59 supply and ground balls reach a via of their own.

5. Issue 156: the cell of the RK3568 core board's DRAM A (U2, L1, DDR_DQ0 and DDR_DQS0_P 0.0506 mm apart, rule 0.127)
   in a 4 x 7 array of its own: pitch 0.8, pads 0.38, rule area BGA_SDRAM (0.1016 / 0.127, via 0.4 / 0.2), the
   assignment by hand. Column 4 holds B4 (DQS0_N), C4 (DQS0_P), D4 (DQ0) and E4 (no net); columns 2 and 3 are empty
   (a DDR3 part's depopulated middle). Site (3, 4) is the cell between C4 / D4 and E4: D4 leaves its pad into it
   (south), C4 comes from the north and shifts west by one lane, B4 comes from the north and turns west into the
   empty columns. Half pitch 0.4, a lane 0.2286, the 45 degree pieces need 0.3247 apart in intercept: B4's turn at
   most -0.2994 (its 0.1 legs), D4's lead at most 0.19 (its pad's radius): 0.54 for 0.6494, short by 0.0775 mm. With
   the move switched off (geometry.RESPREAD) the geometry step lists the cell and four clearances, C4 to D4 0.0500 (0.0506 with a shortest segment of 0.1; issue 228: 0.1016 here)
   (the board's numbers). With it, B4's west strip (one track, no pad either side) moves north by two quarter lanes
   (0.1142): the turn's piece at -0.4642, C4's at -0.1347, D4's at 0.19 (out to its pad's radius); the least gap
   between two nets 0.127, the tracks as CELL_AFTER; on the board the fan-out check fails only the hand-made pair
   DQS0 (two tracks, ends 0.5714 apart; issue 160) and the DRC has no clearance, short, crossing, short-segment or
   angle finding.

6. Issue 160 (pairs.py has the arrays and the numbers): a 96-ball array whose pair in the far block has to cross a
   near block with a via at every ball, first as two singles (no pair declared: its ends 0.8 apart), then as one
   unit (0.2286 apart, nothing between, alone at most 1.0 mm, one via per strip on its way; the check passes), and a
   pair too far apart to meet within join (split, reason "join"; the check on the board fails it on the pair item).

7. Issue 161 (prefs.py has the arrays and the numbers): the mesh pass (a ring of eight GND round a signal that leaves
   through it: 10 ties, 3 of them diagonal, one piece), [geometry] space (fits: the two ends 0.1916 apart; does not:
   back to 0.18), a pair unit's pitch with pair_gap (0.24) and without (0.18), a [[track]] width (0.2 alone, 0.09
   beside another track). Since issue 161 the default [cost] edge_site changes parts 3, 4 and 6: the 96-ball memory
   keeps its numbers; the H743 BGA solves to L1 104 / L3 12 / L4 6 / L6 7 with 84 vias (before 101 / 8 / 11 / 9, 87);
   part 6's far pair, with the default edge_site, crossed a track when laid out and left as two tracks until issue 164
   (K110, K111); since then it is a unit with the default costs (K116). Issue 164 stored case 4 again with its pairs
   (tests/fanout): its outward vias are no via sites on the board (part 2), and the mesh pass's dog-bones to a
   neighbour's via (prefs.py, per_via 4: four of them).
8. Issue 167: the far pair of part 6 redrawn from its assignment with pair_width 0.0965 and pair_gap 0.152 (the
   official DRAM boards'): 0.2485 apart all the way, no strip falls back, its tracks 0.0965 (pair_gap alone: 0.2536);
   prefs.py: #69 of the RK3568 board cut down to a 4 x 3 array (two L4 supplies into one strip beside two GND vias,
   [geometry] space none .. 0.2: no finding at any value; before issue 167 0.12, 0.127, 0.15, 0.2 had a cell or a
   short segment), and #68 (a 2 x 2 GND block under mesh = true: one diagonal through the middle site, not two).

9. Issue 169 (prefs.py): the mesh pass's links (link = true): rows GND / VA / GND, a via under A1 and one over C1 on
   two adjacent sites: 2 pieces, then 1 with a 0.09 strap between the two VA pads (0.254 does not fit); rows GND / VA .
   VA / GND: 2 pieces, then 1 with a straight 0.254 link through the empty position.

10. Issue 171: the two link cases of part 9 drawn onto a board (draw refused every link before: the link's number
   "#k" taken for a ball), the fan-out check on the board finds GND in one piece as the product does, and the DRC has
   no clearance, hole, short, crossing, short-segment or angle finding (links171). prefs.py: #71 cut down (a pair unit
   turning and shifting lanes, pair_gap 0.15: its 45 degree pieces at gap 0.091 with the cells' old way, three
   `pair_gap` findings; now 0.15 on every segment within 1.1 pitches, no finding) and #72 (track_min 0.1016 on the
   WIDTH array with `wide` 0.1016: no 0.09 left, the lanes 0.1916 apart, between two vias no track fits any more, a
   value outside the area's width range refused).
11. Issue 173 (prefs.py, each before with geometry.PLAN or WIDE_GAP as they were, and now): the mesh pass over a
   plan-only ball's planned via, across its planned L1 path through a site and across it through a strip (the tie drawn
   and a `plan` finding before; left out now, reason "plan_only"); a [[track]] width 0.2 beside a planned via (0.2
   and a `plan` finding before; 0.09 beside it now) and two lanes beside one (in the strip's middle before, 0.04 from
   the via's pad even at 0.09; kept off it now); two lanes at track + space = wide + clearance past a tight place
   (narrow to the track ends before, L4 82.7 %; wide again past the last via now, 17.7 %, its narrow end 1.4287 inside
   the edge; since issue 175 17.6 %, 1.4368).
12. Issue 175 (prefs.py has the array and the numbers): [geometry] space before `wide`: two tracks between two pads
   (pitch 0.8, pads 0.32) where track + space fits and wide + space does not: 0.1016 wide at gap 0.09 before, 0.09 at
   gap 0.1016 now, 0.1016 and 0.2032 apart past the tight strip; #69's ends at space 0.1016 / 0.11 now wide + space.
   On the board (space175): the fan-out check's share below space on L1 inside the ball field equals the product's
   (67.2 % before, 0 now), DRC without clearance, hole, short, crossing, short-segment or angle findings.
13. Issue 177 (prefs.py has the arrays and the numbers): a track's width changes once at most, narrow inside: three
   rows of vias each 1.6 um short of `wide` (6 changes before, 0 now: the lanes move 1.6 um), vias on both sides (6
   -> 1), a [[track]] width (2 -> 1), a pair unit's two at one place. On the board (steps177): the rows drawn the way
   before fail the fan-out check's `steps` (one track, 6 changes, its widths and first place), now it passes; the
   check's per-layer count (practice.steps) equals the product's (steps); DRC without clearance, hole, short,
   crossing, short-segment or angle findings.
14. Issue 179 (lattice.py has the arrays and the numbers): [[plane]] mesh = "lattice", the official boards' 45 degree
   diamond lattice: a 3 x 3 GND block with the middle empty (29 edges, stars at the empty position and the three inner
   sites, no orthogonal tie; two dog-bones to a neighbour's via with per_via 4, none with 1), a signal's L1 lead
   through the lattice (no edge to its sites, the loose ends it leaves taken off), a GND ball walled in by other nets'
   vias joined by a thin straight line 0.09 between two vias (thin = false: listed apart), the item `lattice` and the
   data checks by hand; the RK3568 case 4 drawn with mesh = true and with the lattice (the same 342 ends and 42 pair
   units; per net the share on the lattice, orthogonal ties, thin length, pieces, tracks per ball as measured). On the
   board (BOARD: the block with a via per ball): the fan-out check gives the product's numbers and passes (`lattice`,
   `corner`), fails `lattice` on an orthogonal tie and a loose end added by hand; DRC without clearance, hole, short,
   crossing or short-segment findings (its track_angle at the lattice's nodes counted, K145).
15. Issue 181 (prefs.py has the array and the numbers): a differential pair keeps one width inside the rule area
   (pair_width, else the narrow width; `wide` never; pitch that width + pair_gap). A unit between two GND vias in each
   of three strips (pitch 0.9, `wide` 0.1016, pair_gap 0.15): as issue 177 drew it (geometry.PAIR_ONE off) 0.09 between
   the vias, 0.1016 past them at pitch 0.2516 (one change per track, a `pair_gap` finding and two `steps` findings);
   now 0.09 all the way at 0.24, no finding; with pair_width 0.0965 that width all the way (issue 177: 0.1016 on the
   first 45 degree piece); issue 177's pair case (PAIR171) now 0.09 all the way, no finding (six `pair_gap` before).
   The RK3568 case 4: its 49 pairs each at one width, on the board too. On the board (pairs181): the check passes and
   lists the pair's widths; with the last piece of one track set to 0.1016 by hand it fails `steps` (one change, one
   pair with a width change); DRC without clearance, hole, short, crossing, short-segment or angle findings.
16. Issue 236 (prefs.py has the array and the numbers): the RK3568 core board's L6 round D17-F18 cut down to 3 x 6 (five
   leads north from their vias, two cells whose bends do not fit with or without the lane shift, the local repair
   making them clean): with the shift as issue 177 had it (geometry.LANES_TIGHT off) 12 strips move 0.1 um, the width
   step widens DQ30 inside cell [1, 2] and the repair can no longer move its bend: 2 cell and 13 clearance findings;
   without the shift none; now the strips at the sides of the two cells stay (7 move), no finding.
17. Issue 264 (mesh264.py has the array and the end points by hand): a lattice net's dog-bone to a via off the corner
   sites bends at a corner site: to a via on an empty position by two half-diagonals through the shared corner that is
   free (the other holds another net's via), to a corridor midpoint by a half-diagonal to the corner on the via's row
   and a short straight; both corners taken: the straight dog-bone kept and listed (`bent` "kept"); the bend of a link
   (geometry._link_bend) on hand-made paths. On the board (mesh264): the three balls reach their own vias in the
   fan-out check, no `corner`, `exception`, `lattice` or `hole_track` item; DRC without clearance, hole, short,
   crossing, short-segment or angle findings.
18. Issue 265 (thin265.py has the array and the end points by hand): a small supply's line inside its own channel at
   the width the small level laid: a step beside one via that the thin run kept on the line moves, with the rest of the
   straight, to where its class width fits, one jog of a 45 degree piece as long as it is wide; widen_small's 0.01 mm
   grid on a segment it leaves at one width; widen_small at the width step's margin (two small supplies exactly
   `beside` apart).

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import collections, contextlib, copy, io, json, math, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign, check, data, draw, geometry, product, read
from Tools.KiCadDesignTools.project import make_project
from Tools.KiCadDesignTools.routing.busroute.profile import AreaValues
from Tools.KiCadDesignTools.rules import drc_probe

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "..", "busroute", "bga065_bga080_6layer")
RK = os.path.join(HERE, "..", "fanout", "bga065_636ball_6layer")
RKP = os.path.join(HERE, "..", "fanout", "bga065_636ball_6layer_pairs")
CASES = {1: (RK, "fan_1.toml", "expect_1.json"), 2: (RK, "fan_2.toml", "expect_2.json"), 3: (RK, "fan_3.toml", "expect_3.json"),
         4: (RKP, "fan.toml", "expect.json")}
# the H743's fan-out as drawn on its board (see the module text): what planning.fanout.check read there
H743 = {"out": 129, "movers": 129, "by_layer": {"L1": 20, "L3": 35, "L4": 34, "L6": 40}, "vias": 194, "plane": 59, "plane_with_via": 42}
P = 0.65
MAP = """
A   S1    S2    S3    S4    S5
B   S6    CK_P  GND   VA    S8
C   S9    CK_N  S7    VA    S10
D   S11   GND   S12   VA    S13
E   S14   S15   S16   S17   S18
"""
BOARD_TOML = """
[board]
name = "bench"
[layers]
roles = ["signal", "ground", "signal", "signal", "power", "signal"]
[power]
ground = "GND"
nets = ["VA"]
[[pairs.group]]
name = "clk"
bases = ["CK"]
skew = 0.1
"""
FAN_TOML = 'geo = "geo.json"\n[bga.U1]\nbone = 0.254\ntie = 0.254\n%s'
ROUTES = '''import os
from Tools.KiCadDesignTools.planning.fanout import read
BOARD = "bench.kicad_pcb"
GROUP = "leads"
OPEN_ENDS = True
def routes(job):
    fan = read.load(os.path.dirname(os.path.abspath(__file__)), job.board)
    return {"S7": fan.lead("U1", "C3"), "S12": fan.lead("U1", "D3")}
'''


def ball(c, r):
    return (round((c - 2) * P, 4), round((r - 2) * P, 4))


def site(i, j):
    return (round((i - 2.5) * P, 4), round((j - 2.5) * P, 4))


def synthetic_geo():
    grid = [l.split() for l in MAP.strip().splitlines()]
    pads = [{"ref": "U1", "num": "%s%d" % (grid[r][0], c + 1), "net": grid[r][c + 1], "layers": ["L1"], "r": 0.15,
             "pos": [round(20 + ball(c, r)[0], 4), round(20 + ball(c, r)[1], 4)]} for r in range(5) for c in range(5)]
    # the rule area's values: an RK3568-like SoC area, tracks 0.09 to 0.1016 (issue 48; per area since issue 130)
    return {"pads": pads, "rules": {"area_values": {"BGA_MCU": {"w": 0.09, "w_max": 0.1016, "clr": 0.09, "via": [0.30, 0.15]}},
                                    "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
            "areas": {"BGA_MCU": {"rect": [17.4, 17.4, 22.6, 22.6]}}}


def hand_assignment():
    """The assignment of the module text, as the assignment step would write the keys the geometry step reads."""
    balls = {}
    for r, row in enumerate("ABCDE"):
        for c in range(5):
            d = {"via": None, "layer": None, "nodes": None, "exit": None}
            if r == 0:
                d.update(layer="L1", nodes=[[c, 0]], exit={"side": "N"})
            elif r == 4:
                d.update(layer="L1", nodes=[[c, 5]], exit={"side": "S"})
            elif c == 0:
                d.update(layer="L1", nodes=[[0, r]], exit={"side": "W"})
            elif c == 4:
                d.update(layer="L1", nodes=[[5, r]], exit={"side": "E"})
            balls["%s%d" % (row, c + 1)] = d
    balls["B2"].update(via={"site": [1, 1]}, layer="L3", nodes=[[0, 1], [-1, 1]], exit={"side": "W"})
    balls["C2"].update(via={"site": [1, 3]}, layer="L3", nodes=[[0, 2], [-1, 2]], exit={"side": "W"})
    balls["C3"].update(via={"site": [3, 2]}, layer="L4", nodes=[[2, 1], [2, 0], [2, -1]], exit={"side": "N"})
    balls["D3"].update(layer="L1", nodes=[[2, 4], [2, 5]], exit={"side": "S"})
    balls["B3"].update(via={"site": [3, 1]})
    balls["D2"].update(via={"site": [1, 4]})
    balls["B4"].update(via={"site": [4, 2]})
    balls["C4"].update(via={"site": [4, 2]})
    balls["D4"].update(via={"site": [4, 4]})
    return {"tool": "planning.fanout.assign", "version": product.VERSION, "bga": {"U1": {"balls": balls, "no_via": [], "crossings": []}}}


def hand_tracks():
    """{(role, ball, layer): (points, widths)} of the module text."""
    T = {}
    for r, row in enumerate("ABCDE"):
        for c in range(5):
            x, y = ball(c, r)
            end = (x, -2.9) if r == 0 else (x, 2.9) if r == 4 else (-2.9, y) if c == 0 else (2.9, y) if c == 4 else None
            if end:
                T["lead", "%s%d" % (row, c + 1), "L1"] = ([(x, y), end], [0.09])
    T["lead", "B2", "L3"] = ([site(1, 1), (-1.3, -0.65), (-2.9, -0.65)], [0.09, 0.09])
    T["lead", "C2", "L3"] = ([site(1, 3), (-1.3, 0.0), (-2.9, 0.0)], [0.09, 0.09])
    T["lead", "C3", "L4"] = ([site(3, 2), (0.0, -0.65), (0.0, -2.9)], [0.09, 0.09])
    T["lead", "D3", "L1"] = ([ball(2, 3), (-0.325, 0.975), (-0.325, 2.9)], [0.09, 0.09])
    for name, b, s, w in (("B2", ball(1, 1), site(1, 1), 0.09), ("C2", ball(1, 2), site(1, 3), 0.09), ("C3", ball(2, 2), site(3, 2), 0.09),
                          ("B3", ball(2, 1), site(3, 1), 0.254), ("D2", ball(1, 3), site(1, 4), 0.254), ("B4", ball(3, 1), site(4, 2), 0.254),
                          ("C4", ball(3, 2), site(4, 2), 0.254), ("D4", ball(3, 3), site(4, 4), 0.254)):
        T["bone", name, "L1"] = ([b, s], [w])
    T["tie", "C4-D4", "L1"] = ([ball(3, 2), ball(3, 3)], [0.254])
    return T


def make_board(path, geo, n_layers=6):
    """A board with the geometry's pads (one footprint per part), its rule areas and an outline; no copper."""
    import pcbnew
    from pcbnew import VECTOR2I, FromMM as mm
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(n_layers)
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(nets[n])
        return nets[n]
    V = lambda p: VECTOR2I(mm(p[0]), mm(p[1]))
    xs = [v for a in geo["areas"].values() for v in a["rect"][0::2]]
    ys = [v for a in geo["areas"].values() for v in a["rect"][1::2]]
    x0, y0, x1, y1 = min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3
    for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetStart(V(a)); s.SetEnd(V(c)); s.SetWidth(mm(0.1))
        b.Add(s)
    by_ref = collections.defaultdict(list)
    for p in geo["pads"]:
        by_ref[p["ref"]].append(p)
    for ref, pads in by_ref.items():
        f = pcbnew.FOOTPRINT(b)
        f.SetReference(ref)
        b.Add(f)
        f.SetPosition(V(((min(p["pos"][0] for p in pads) + max(p["pos"][0] for p in pads)) / 2,
                         (min(p["pos"][1] for p in pads) + max(p["pos"][1] for p in pads)) / 2)))
        for q in pads:
            p = pcbnew.PAD(f)
            p.SetNumber(q["num"])
            p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, VECTOR2I(mm(2 * q["r"]), mm(2 * q["r"])))
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)
            p.SetLayerSet(ls)
            p.SetPosition(V(q["pos"]))
            f.Add(p)
            if q.get("net"):
                p.SetNet(net(q["net"]))
    for name, a in geo["areas"].items():
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetZoneName(name); z.SetLayerSet(pcbnew.LSET.AllCuMask())
        for k in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
            getattr(z, k)(False)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        r = a["rect"]
        for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
            ch.Append(V((x, y)))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    pcbnew.SaveBoard(path, b)


def frozen_dru():
    return open(os.path.join(RULES, "bench.kicad_dru"), encoding="utf-8").read()


# the in-area values of the two rule areas of the fixtures (issue 48), one group each (issue 130): the SoC's tracks
# 0.09 to 0.1016 (the RK3568 cases draw `wide` 0.1016), the memory's 0.1016 with clearance 0.127 and via 0.4 / 0.2
AREA_GROUPS = [("", ["BGA_MCU"], AreaValues(0.09, 0.1016, 0.09, (0.30, 0.15))),
               ("_g2", ["BGA_SDRAM"], AreaValues(0.1016, 0.1016, 0.127, (0.4, 0.2)))]


def _cut_rule(text, name):
    """The rule file text without the rule `name` (its parentheses matched)."""
    i = text.index('(rule "%s"' % name)
    depth, j = 0, i
    while True:
        depth += {"(": 1, ")": -1}.get(text[j], 0)
        j += 1
        if depth == 0:
            break
    return text[:i] + text[j:].lstrip("\n")


def profile_dru():
    """The busroute bench's frozen profile-C rule file with its four rule-area rules written per area by make_project
    (AREA_GROUPS, issue 130; before xtal_width, which still wins) and the template's exception corner_shared_via
    (issue 128) added at its end, as a board's rule file has it after corner_angle."""
    tpl = open(os.path.join(paths.TEMPLATES, "C-bga-065", "C-bga-065.kicad_dru"), encoding="utf-8").read()
    rule = re.search(r'\n\(rule "corner_shared_via"\n.*?\)\)\)\n', tpl, re.S).group(0)
    rule += re.search(r'\n# The second exception.*?\(rule "corner_lattice"\n.*?\)\)\)\n', tpl, re.S).group(0)      # issue 179
    text = frozen_dru()
    for name in ("bga_width", "bga_width_inside", "bga_via", "bga_clearance"):
        text = _cut_rule(text, name)
    # issue 228 round 4: the general shortest segment before the block (as the template has it), so that the block's
    # bga_min_segment (min_seg_k x the width) wins inside the areas
    seg = re.search(r'\(rule "min_segment"\n.*?\)\)\)\n', text, re.S).group(0)
    text = _cut_rule(text, "min_segment")
    block = make_project.area_block(tpl, [n for _, ns, _ in AREA_GROUPS for n in ns], AREA_GROUPS)
    i = text.index('(rule "xtal_width"')
    return text[:i] + seg + "\n" + block + "\n" + text[i:] + rule


def rule_files(folder):
    """The profile-C rule files next to the board folder's own board name (SaveBoard writes a default project file)."""
    cfg = config.load(folder)
    open(cfg.dru, "w", encoding="utf-8", newline="\n").write(profile_dru())
    shutil.copyfile(os.path.join(RULES, "bench.kicad_pro"), cfg.pro)
    return cfg


def run_check(folder, board=None, fan=None):
    """planning.fanout.check as a command: (exit code, its --json for U1, its text)."""
    js = os.path.join(folder, "fanout_check.json")
    if os.path.isfile(js):
        os.remove(js)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = check.main([folder] + ([board] if board else []) + (["--fan", fan] if fan else []) + ["--json", js])
    return rc, (json.load(open(js, encoding="utf-8"))["bga"]["U1"] if os.path.isfile(js) else None), buf.getvalue()


def quiet_draw(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = draw.main(list(argv))
    return rc, buf.getvalue()


def synth_folder(root, name, extra="", assignment=None, board_toml=BOARD_TOML):
    d = os.path.join(root, name)
    os.makedirs(d)
    geo = synthetic_geo()
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(board_toml)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(FAN_TOML % extra)
    json.dump(assignment or hand_assignment(), open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    make_board(os.path.join(d, "bench.kicad_pcb"), geo)
    rule_files(d)
    return d


def synthetic(root, bad):
    def expect(what, got, want):
        if got != want:
            bad.append("5x5 %s: %r, by hand %r" % (what, got, want))

    # ---- the board of the module text
    d = synth_folder(root, "hand")
    code, prod, text = geometry.run(d, quiet=True)
    D = prod["bga"]["U1"]
    expect("exit and findings", (code, D["problems"], D["not_drawn"], D["left"]), (0, [], [], []))
    got = {(t["role"], t["ball"], t["layer"]): ([tuple(p) for p in t["pts"]], t["w"]) for t in D["tracks"]}
    want = hand_tracks()
    expect("tracks drawn", sorted(got), sorted(want))
    for k in sorted(want):
        if k in got:
            expect("track %s %s %s" % k, got[k], want[k])
    expect("vias", sorted((tuple(v["pos"]), v["net"], v["balls"], v["size"], v["drill"]) for v in D["vias"]),
           sorted([(site(1, 1), "CK_P", ["B2"], 0.3, 0.15), (site(1, 3), "CK_N", ["C2"], 0.3, 0.15), (site(3, 2), "S7", ["C3"], 0.3, 0.15),
                   (site(3, 1), "GND", ["B3"], 0.3, 0.15), (site(1, 4), "GND", ["D2"], 0.3, 0.15), (site(4, 2), "VA", ["B4", "C4"], 0.3, 0.15),
                   (site(4, 4), "VA", ["D4"], 0.3, 0.15)]))
    expect("tie left out", [(x["balls"], x["net"], "via of S7" in x["why"]) for x in D["ties"]["skipped"]], [(["B4", "C4"], "VA", True)])
    T = D["totals"]
    expect("totals", (T["ends"], T["by_layer"], T["by_side"], T["vias"], T["bones"], T["ties"], T["ties_skipped"], T["segments"], T["vias_off_site"]),
           (20, {"L1": 17, "L3": 2, "L4": 1, "L6": 0}, {"N": 6, "E": 3, "S": 6, "W": 5}, 7, 8, 1, 1, 33, 0))
    S = D["stubs"]
    expect("track end of CK_P", {k: S["B2"][k] for k in ("net", "layer", "side", "pos", "width", "index", "of", "pair")},
           {"net": "CK_P", "layer": "L3", "side": "W", "pos": [-2.9, -0.65], "width": 0.09, "index": 1, "of": 2, "pair": "CK"})
    expect("ends in order, north on L1", [n for n in sorted(S, key=lambda n: S[n]["index"]) if S[n]["side"] == "N" and S[n]["layer"] == "L1"],
           ["A1", "A2", "A3", "A4", "A5"])
    expect("pair CK", D["pairs"], [{"pair": "CK", "balls": ["B2", "C2"], "layer": ["L3", "L3"], "side": ["W", "W"], "beside": True,
                                    "gap": 0.65, "ok": True, "widths": [[0.09], [0.09]]}])     # issue 181: widths
    for s in ("线头：20 / 20", "过孔 7 个（全部在过孔位上），狗骨 8 条", "画了 1 条，没画 1 条", "自查：通过"):
        if s not in text:
            bad.append("5x5 report: no %r" % s)
    # ---- on the board: the check that reads the board
    first = open(os.path.join(d, "fan_geom.json"), "rb").read()
    rc, said = quiet_draw(d)
    expect("draw", (rc, "33 segments, 7 vias written" in said), (0, True))
    rc, C, _ = run_check(d)
    expect("fan-out check on the board", (rc, C["failures"], C["balls_out"], C["by_layer"], C["vias"], C["vias_on_sites"], C["off_site"]),
           (1, 1, 20, {"L1": 17, "L3": 2, "L4": 1, "L6": 0}, 7, 7, []))
    # issue 160: the hand-made CK leaves by one side on one layer, but its two ends 0.65 apart: the one failure
    expect("fan-out check: the pair CK", [(f["pair"], f["why"]) for f in C["fail"]["pair"]] + [k for k, v in C["fail"].items() if v and k != "pair"],
           [("CK", ["track ends 0.6500 apart, the pair's pitch 0.1800", "its two tracks are not together at their ends"])])
    expect("shared via on the board", C["shared"], [{"pos": [20.975, 19.675], "net": "VA", "balls": ["B4", "C4"]}])
    # ---- the same again: the same bytes, product and board
    board1 = open(os.path.join(d, "bench.kicad_pcb"), "rb").read()
    geometry.run(d, quiet=True)
    rc, said = quiet_draw(d, "--check", os.path.join(d, "again"))
    expect("second run", (open(os.path.join(d, "fan_geom.json"), "rb").read() == first, rc, "40 old items removed" in said,
                          open(os.path.join(d, "bench.kicad_pcb"), "rb").read() == board1), (True, 0, True, True))
    # ---- a product edited by hand is not drawn
    edited = first.replace(b"[-2.9, -0.65]", b"[-2.9, -0.66]")
    open(os.path.join(d, "fan_geom.json"), "wb").write(edited)
    rc, said = quiet_draw(d, "--check", os.path.join(d, "again"))
    expect("edited product", (edited != first, rc, "is not what the geometry step gives" in said,
                              open(os.path.join(d, "bench.kicad_pcb"), "rb").read() == board1), (True, 3, True, True))
    open(os.path.join(d, "fan_geom.json"), "wb").write(first)
    # ---- the reader, and a routes file that builds on it
    fan = read.load(d)
    st = fan.stub("U1", "C3")
    expect("reader: track end", (st.net, st.layer, st.side, st.pos, st.dir, st.width, st.group, st.pair), ("S7", "L4", "N", (20.0, 17.1), (0.0, -1.0), 0.09, None, None))
    expect("reader: ends of the west side", [(s.ball, s.layer, s.pos) for s in fan.stubs("U1", side="W")],
           [("D1", "L1", (17.1, 20.65)), ("C1", "L1", (17.1, 20.0)), ("B1", "L1", (17.1, 19.35)), ("C2", "L3", (17.1, 20.0)), ("B2", "L3", (17.1, 19.35))])
    expect("reader: the pair", [s.ball for s in fan.stubs("U1", pair="CK")], ["C2", "B2"])
    expect("reader: lead through a via", fan.lead("U1", "C3"),
           [("L1", ["U1.C3", (20.325, 19.675)]), ("via", (20.325, 19.675), (0.3, 0.15)), ("L4", [(20.325, 19.675), (20.0, 19.35), (20.0, 17.1)])])
    expect("reader: lead from the pad", fan.lead("U1", "D3"), [("L1", ["U1.D3", (19.675, 20.975), (19.675, 22.9)])])
    expect("reader: a ball without a track end", fan.stub("U1", "B3"), None)
    r = os.path.join(root, "routes")                         # a fresh board (no fan-out on it), the product, a routes file
    shutil.copytree(d, r, ignore=shutil.ignore_patterns("bench.kicad_pcb", "bench.busroute.json", "again"))
    make_board(os.path.join(r, "bench.kicad_pcb"), synthetic_geo())
    rule_files(r)
    open(os.path.join(r, "routes_leads.py"), "w", encoding="utf-8").write(ROUTES)
    from Tools.KiCadDesignTools.routing.busroute import job
    said = []
    m, rc = job.run(os.path.join(r, "routes_leads.py"), fast=True, log=said.append)
    hard = [f for f in m.get("findings", []) if f.get("hard")] if isinstance(m, dict) else ["?"]
    if rc != 0 or hard or m.get("built", {}).get("nets") != 2:
        bad.append("5x5 routes file on fan.lead: busroute exit %s, %r\n%s" % (rc, hard[:3], "\n".join(said)[-600:]))
    # ---- the driver's route step draws it (dry run, nothing started)
    from Tools.KiCadDesignTools import build
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        build.Build(config.load(d), os.path.join(root, "out"), dry=True).fanout_draw(os.path.join(root, "out"), "x.kicad_pcb")
    if "planning.fanout.draw" not in buf.getvalue() or "--check" not in buf.getvalue():
        bad.append("driver: the route step does not draw the fan-out\n%s" % buf.getvalue())

    # ---- wide where the room allows: S7 on L4 passes the GND via of B3 (0.325 from its centre). At 0.1016 the track's
    # edge would be 0.325 - 0.075 - 0.0508 = 0.1992 from the hole (0.2 needed): before issue 177 it was 0.09 where its
    # centre is nearer than 0.275 + 0.0508 to the via (0.1 long about y = -0.975, from the bend: 0.1016 on the 45 degree
    # piece, 0.09 to (0, -1.025), 0.1016 on). Since issue 177 (lane_shift 0.005) the lanes of the two strips S7 runs
    # straight through move 0.9 um west (0.3259 from the via: 0.275 + 0.0508 + the width step's 0.1 um), and S7 is
    # 0.1016 all the way.
    d2 = synth_folder(root, "wide", extra="wide = 0.1016\n")
    code, prod, _ = geometry.run(d2, quiet=True)
    D = prod["bga"]["U1"]
    got = {(t["role"], t["ball"], t["layer"]): ([tuple(p) for p in t["pts"]], t["w"]) for t in D["tracks"]}
    expect("wide: exit and findings", (code, D["problems"]), (0, []))
    expect("wide: S7 on L4", got.get(("lead", "C3", "L4")), ([site(3, 2), (-0.0009, -0.6509), (-0.0009, -2.9)], [0.1016, 0.1016]))
    expect("wide: lanes moved", D["lanes"], {"strips": 2, "tracks": 2, "max": 0.0009, "shift": 0.005})
    expect("wide: S12 on L1 (0.124 from the pads either side)", got.get(("lead", "D3", "L1")), ([ball(2, 3), (-0.325, 0.975), (-0.325, 2.9)], [0.1016, 0.1016]))
    # issue 181: the pair CK (B2 / C2) keeps the narrow width, `wide` never applies to a pair; every other end 0.1016
    expect("wide: widths of the track ends", sorted({(s["width"], s["pair"] is not None) for s in D["stubs"].values()}), [(0.09, True), (0.1016, False)])
    expect("wide: dog-bones", (got[("bone", "C3", "L1")][1], got[("bone", "B3", "L1")][1]), ([0.1016], [0.254]))
    quiet_draw(d2)
    rc, C, _ = run_check(d2)
    expect("wide: fan-out check", (rc, C["failures"], C["balls_out"], [f["pair"] for f in C["fail"]["pair"]]), (1, 1, 20, ["CK"]))

    # ---- a crossing the assignment lists is not drawn: the second ball stays without a track
    A = hand_assignment()
    A["bga"]["U1"]["crossings"] = [{"layer": "L3", "node": [0, 1], "pos": [-1.3, -0.65], "balls": ["B2", "C2"]}]
    d3 = synth_folder(root, "crossing", assignment=A)
    code, prod, text = geometry.run(d3, quiet=True)
    D = prod["bga"]["U1"]
    expect("crossing: exit, not drawn, ends", (code, [(x["ball"], "crosses B2" in x["why"]) for x in D["not_drawn"]], D["left"], D["totals"]["ends"],
                                               any(t["ball"] == "C2" and t["role"] == "lead" for t in D["tracks"])), (1, [("C2", True)], ["C2"], 19, False))
    quiet_draw(d3)
    rc, C, _ = run_check(d3)
    expect("crossing: fan-out check", (rc, [f["ball"] for f in C["fail"]["no_exit"]], C["balls_out"]), (1, ["C2"], 19))

    # ---- a pair leaving by two sides is a finding (CK_N south instead: (0, 2), (0, 3), (0, 4), (0, 5))
    A = hand_assignment()
    A["bga"]["U1"]["balls"]["C2"].update(nodes=[[0, 2], [0, 3], [0, 4], [0, 5]], exit={"side": "S"})
    code, prod, _ = geometry.run(synth_folder(root, "pairsplit", assignment=A), quiet=True)
    D = prod["bga"]["U1"]
    expect("pair by two sides", (code, [p["kind"] for p in D["problems"]], D["pairs"][0]["ok"], D["pairs"][0]["side"]), (1, ["pair"], False, ["W", "S"]))

    # ---- one cell by hand: a lead and a turn that only fit when the lead gives way. Half pitch 0.325; four pads at
    # the corners, each kept 0.285 from a track's centre (0.15 + 0.09 + 0.045). A lead from the south-west pad to the
    # north gate's middle runs up the cell's diagonal (u + v = 0); a track turns from the south gate's middle to the
    # east gate's middle round the south-east pad. The turn's 45 degree piece may lie at most at u + v = 0.65 -
    # sqrt(2) * 0.286 = 0.2455 (the pad, 1 um to spare) and at least sqrt(2) * 0.181 = 0.256 beyond the lead's
    # (0.18 between centres): no room, by 0.01. The lead gives way: 0.1 north along the cell's edge inside its own
    # pad, then on u + v = -0.1 to the gate line (0, -0.1). The turn stays at 0.2455: (0, 0.2455) -> (0.2455, 0).
    V = {"leg": 500, "emin": 708, "sep": 2560, "tmin": 1000, "tmax": 1500}
    conns = [{"ball": "X", "a": ("src", "sw"), "b": ("N", 0)}, {"ball": "Y", "a": ("S", 0), "b": ("E", 0)}]
    keep = {k: 2850 for k in ("nw", "ne", "se", "sw")}
    expect("cell: lead and turn", geometry._cell(3250, conns, keep, V), ([[(-3250, 2250), (0, -1000)], [(0, 2455), (2455, 0)]], []))
    expect("cell: the lead alone", geometry._cell(3250, conns[:1], keep, V), ([[(0, 0)]], []))
    expect("cell: the turn alone", geometry._cell(3250, conns[1:], keep, V), ([[(0, 2455), (2455, 0)]], []))

    # ---- two flows on one layer. CK_P (via at site (1, 1)) runs south down the column c = 0: (0, 1) .. (0, 5); CK_N
    # (via at (1, 3)) runs west along the row r = 2: (1, 2), (0, 2), (-1, 2). They cross at (0, 2). When both groups
    # may leave south and west, they change tails there: CK_P turns west, CK_N south, no crossing. When CK_P may only
    # leave south and CK_N only west, the crossing stays and is listed.
    paths = {"B2": [(0, 1), (0, 2), (0, 3), (0, 4), (0, 5)], "C2": [(1, 2), (0, 2), (-1, 2)]}
    sites = {"B2": (1, 1), "C2": (1, 3)}
    group = '[[group]]\nname = "%s"\nbga = "U1"\nnets = ["%s"]\nsides = %s\n'
    Pb = data.load(synth_folder(root, "flows_free", extra=group % ("a", "CK_P", '["S", "W"]') + group % ("b", "CK_N", '["S", "W"]')))
    got, lanes, slots, cross = product.embed(Pb.bgas["U1"], "L3", paths, sites)
    expect("two flows, tails changed", (got, cross), ({"B2": [[0, 1], [0, 2], [-1, 2]], "C2": [[1, 2], [0, 2], [0, 3], [0, 4], [0, 5]]}, []))
    Pb = data.load(synth_folder(root, "flows_fixed", extra=group % ("a", "CK_P", '["S"]') + group % ("b", "CK_N", '["W"]')))
    got, lanes, slots, cross = product.embed(Pb.bgas["U1"], "L3", paths, sites)
    expect("two flows, crossing listed", (got == {n: [list(q) for q in p] for n, p in paths.items()}, [(c["node"], c["balls"]) for c in cross]),
           (True, [([0, 2], ["B2", "C2"])]))
    return "5x5 by hand (20 ends, 7 vias, 8 dog-bones, 1 tie + 1 left out; check on the board passes; wide, crossing, pair, reader, same bytes)"


def on_board(root, name, folder, fan, assignment, geo):
    """A fixture's assignment drawn and put on a board in `root`/`name`: (geometry exit, its BGA, check exit, check's
    BGA, the board file)."""
    d = os.path.join(root, name)
    os.makedirs(d)
    code, prod, _ = geometry.run(folder, fan=fan, assignment=assignment, out=d, quiet=True)
    board = os.path.join(d, "board.kicad_pcb")
    make_board(board, geo)
    rule_files(folder)
    open(os.path.join(d, "board.kicad_dru"), "w", encoding="utf-8", newline="\n").write(profile_dru())   # next to the
    shutil.copyfile(os.path.join(RULES, "bench.kicad_pro"), os.path.join(d, "board.kicad_pro"))      # board too: DRC
    rc, said = quiet_draw(folder, board, "--geom", os.path.join(d, "fan_geom.json"))
    if rc != 0:
        return code, prod["bga"]["U1"], "draw %s: %s" % (rc, said), None, board
    crc, C, _ = run_check(folder, board, fan)
    return code, prod["bga"]["U1"], crc, C, board


# issue 177: per RK3568 case the width changes of the leads (each track at most one) and the narrow / wide lead length
# (mm), as measured with issue 177's tools. Before it (geometry.NECK and LANES off): 634 / 585 / 533 / 532 changes, up
# to 14 on one track, 108 / 107 / 106 / 108 tracks with more than one; narrow / wide 397.4 / 772.8, 429.9 / 751.5,
# 447.9 / 734.1, 581.4 / 643.8 mm. Now 263 to 276 strips moved, at most 0.9 um
# issue 228 round 4 (the shortest segment min_seg_k x the width; a signal's short wide piece moves its one change out):
# before it 82 / 66 / 65 / 46 changes, 534.0 / 636.2, 565.8 / 615.5, 576.6 / 605.5, 786.5 / 438.8 mm
# issue 266 (min_seg_k 0.7, the profile's default: the stored cases' geometry files have no key; a wide piece may be
# 0.7 x its width long, so fewer signals change width at a short piece): at 1.0 they were 90 / 72 / 73 / 54 changes,
# 534.7 / 635.5, 568.2 / 613.1, 579.3 / 602.7, 787.1 / 438.0 mm
RK177 = {1: (82, 533.8, 636.3), 2: (66, 567.6, 613.6), 3: (65, 578.3, 603.6), 4: (46, 786.1, 438.9)}
# issue 181: case 4's 49 pairs keep the narrow width all the way (before 52 changes, 757.4 / 467.9 mm)


def rk3568(root, bad):
    # the fixtures of tests/fanout, copied: the rule files are written next to them
    shutil.copytree(RK, os.path.join(root, os.path.basename(RK)))
    shutil.copytree(RKP, os.path.join(root, os.path.basename(RKP)))
    geo = json.load(open(os.path.join(RK, "geo.json"), encoding="utf-8"))
    said = []
    for k in (1, 2, 3, 4):
        folder = os.path.join(root, os.path.basename(CASES[k][0]))
        fan, exp = os.path.join(folder, CASES[k][1]), os.path.join(folder, CASES[k][2])
        A = json.load(open(exp, encoding="utf-8"))["bga"]["U1"]
        code, D, crc, C, board = on_board(root, "rk%d" % k, folder, fan, exp, geo)
        T = D["totals"]
        if code != 0 or D["problems"] or D["not_drawn"] or T["ends"] != 342:
            bad.append("RK3568 case %d: geometry exit %s, %d findings (%r), %d track ends" % (k, code, len(D["problems"]), D["problems"][:3], T["ends"]))
        # issue 160: case 4's stored assignment is a count (no costs, so no pair as one unit): the check lists the
        # pairs whose ends are not side by side, and nothing else
        other = C and {a: len(b) for a, b in C["fail"].items() if b and not (k == 4 and a == "pair")}
        if C is None or crc not in ((0, 1) if k == 4 else (0,)) or other:
            bad.append("RK3568 case %d: the fan-out check on the board: %s %r" % (k, crc, C and {a: len(b) for a, b in C["fail"].items()}))
            continue
        if k == 4:
            said.append("4: %d of 49 pairs fail the pair item (a count: units only where the paths make them; ring 1 / 2 "
                        "pairs alone over 1.0 mm, K107)" % len(C["fail"]["pair"]))
        # issue 161: an outward via (one pitch beyond a ring-1 ball, case 4 stored again in issue 164) is no via site
        outward = len({tuple(d["via"]["site"]) for d in A["balls"].values() if d.get("via") and len(d["via"]["site"]) == 3})
        want = (342, A["totals"]["by_layer"], A["totals"]["vias"], A["totals"]["vias"] - outward, A["totals"]["shared"], [])
        got = (C["balls_out"], {L: n for L, n in C["by_layer"].items() if L in A["totals"]["by_layer"]}, C["vias"], C["vias_on_sites"], len(C["shared"]), C["off_site"])
        if got != want:
            bad.append("RK3568 case %d: the board has (out, layers, vias, on sites, shared, off site) %r, the assignment %r" % (k, got, want))
        if C["shared_grouped"] != len(C["shared"]) or C["shared_ungrouped"]:
            bad.append("RK3568 case %d: %d of %d shared vias with their dog-bones grouped" % (k, C["shared_grouped"], len(C["shared"])))
        if k == 4 and (T["pairs"] != 49 or T["pairs_split"] or len(C["pairs"]) != 49):
            bad.append("RK3568 case 4: pairs %r, on the board %d" % ((T["pairs"], T["pairs_split"]), len(C["pairs"])))
        if k == 4:
            # issue 181: each pair's two tracks at one width (no `pair_width` here: the narrowest, 0.09), in the product
            # and on the board; none with a width change
            one = sorted({w_ for p in D["pairs"] for ws in p["widths"] for w_ in ws})
            board_w = sorted({w_ for e in C["pair_ends"] for ws in e["widths"] for w_ in ws})
            if any(len(ws) != 1 for p in D["pairs"] for ws in p["widths"]) or T["pairs_stepped"] or C["practice"]["pairs_stepped"] \
                    or one != [0.09] or board_w != [0.09]:
                bad.append("RK3568 case 4: pairs with a width change %d (board %d), widths %r (board %r)" % (
                    T["pairs_stepped"], C["practice"]["pairs_stepped"], one, board_w))
            said.append("4: the 49 pairs each at one width (%s), none changes, on the board too" % "/".join("%g" % x for x in one))
        # issue 177: a track's width changes once at most (narrow inside, `wide` outside), so no piece of one width
        # lies between two changes (the RK3568 SoC's 0.1 mm "beads"); the check on the board finds no `steps` either.
        # Before it every piece was wide wherever clear and wide outweighed narrow; now a track is narrow up to its last
        # tight place, and narrow outweighs wide in these dense cases (case 4: 757.4 / 467.9 mm): both lengths listed
        most = max((q["max"] for by in D["steps"].values() for q in by.values()), default=0)
        nchg = sum(q["changes"] for by in D["steps"].values() for q in by.values())
        meas = (nchg, round(T["lead_mm"]["narrow"], 1), round(T["lead_mm"]["wide"], 1))
        if most > 1 or meas != RK177[k]:
            bad.append("RK3568 case %d: at most one width change per track: %d; changes, narrow / wide mm %r, as measured %r" % (
                k, most, meas, RK177[k]))
        said.append("%d: %d vias, ties %d + %d out; %d width changes (at most 1 a track), narrow / wide %.1f / %.1f mm" % (
            k, T["vias"], T["ties"], T["ties_skipped"], nchg, T["lead_mm"]["narrow"], T["lead_mm"]["wide"]))
        if k == 4:
            # DRC of the drawn board with the profile's rule file: clearances, hole clearance, shortest segment and
            # corner rule, none reported (the corners of the shared vias' dog-bones are corner_shared_via's, issue 128)
            vio = drc_probe.run_drc(board)["violations"]
            by = collections.Counter(v["type"] for v in vio)
            hit = {t: by[t] for t in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t]}
            if hit:
                bad.append("RK3568 case 4 DRC: %r" % hit)
            # the same without the exception (the frozen rule file): the corners DRC reports then are exactly the shared
            # vias of fan_geom.json whose two dog-bones are not in line, by net, layer and position, one corner each
            before = drc_probe.corners(drc_probe.run_drc(board, frozen_dru()), board)
            cx, cy = C["centre"]
            ends = {t["ball"]: t["pts"] for t in D["tracks"] if t["role"] == "bone"}
            bent = set()
            for v in D["vias"]:
                if len(v["balls"]) == 2:
                    (a, b) = [[q for q in ends[x] if q != v["pos"]][0] for x in v["balls"]]
                    u = (a[0] - v["pos"][0], a[1] - v["pos"][1]); w = (b[0] - v["pos"][0], b[1] - v["pos"][1])
                    ang = math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * w[0] + u[1] * w[1]) / math.hypot(*u) / math.hypot(*w)))))
                    if ang < 134:
                        bent.add((v["net"], "F.Cu", (round(cx + v["pos"][0], 4), round(cy + v["pos"][1], 4))))
            got = sorted(c[:3] for c in before)
            if got != sorted(bent) or set(before.values()) != {2} or any(c[3] != "corner_angle" for c in before):
                bad.append("RK3568 case 4 without the exception: %d corners (%d reports), %d shared vias with bent dog-bones; "
                           "not at one: %r" % (len(before), sum(before.values()), len(bent), sorted(set(got) - bent)[:3]))
            said.append("DRC of case 4: no clearance / hole / short / crossing / short segment / track_angle; without the "
                        "exception %d track_angle at %d corners = the %d of %d shared vias whose dog-bones meet at 90 degrees" % (
                            sum(before.values()), len(before), len(bent), A["totals"]["shared"]))
    return "RK3568 four cases drawn, 342 / 342 on the board each, check passes (%s)" % "; ".join(said)


def solved(root, name, bad):
    """A fixture folder solved here, drawn, on a board. -> (assignment's BGA, geometry's BGA, check's BGA)."""
    folder = os.path.join(root, name)
    shutil.copytree(os.path.join(HERE, name), folder)
    code, prod, problems = assign.run(folder, quiet=True)
    if code != 0 or problems:
        bad.append("%s: assignment exit %s, product check %r" % (name, code, problems[:3]))
    geo = json.load(open(os.path.join(folder, "geo.json"), encoding="utf-8"))
    gcode, D, crc, C, _ = on_board(root, name + "_board", folder, None, None, geo)
    if gcode != 0 or D["problems"] or D["not_drawn"]:
        bad.append("%s: geometry exit %s, findings %r" % (name, gcode, D["problems"][:3]))
    # issue 160: a pair unit whose track behind the other ball's pad runs alone a little longer than [pairs]
    # uncoupled (two balls one behind the other on the pad layer, K109) is the only failure allowed
    alone = C and all(k == "pair" and all(w_.startswith("runs alone") for f in v for w_ in f["why"]) for k, v in C["fail"].items() if v)
    if C is None or (crc != 0 and not alone):
        bad.append("%s: the fan-out check on the board: %s %r" % (name, crc, C and {a: len(b) for a, b in C["fail"].items()}))
    # the same assignment drawn twice: the same bytes
    first = open(os.path.join(root, name + "_board", "fan_geom.json"), "rb").read()
    geometry.run(folder, out=os.path.join(root, name + "_again"), quiet=True)
    if open(os.path.join(root, name + "_again", "fan_geom.json"), "rb").read() != first:
        bad.append("%s: two geometry runs differ" % name)
    return prod["bga"]["U1"], D, C


def memory(root, bad):
    A, D, C = solved(root, "bga080_96ball_6layer", bad)
    T, v = D["totals"], D["values"]
    if (T["ends"], T["by_layer"]["L4"], T["by_layer"]["L6"], T["pairs"], T["pairs_split"]) != (52, 18, 11, 3, 0):
        bad.append("96 balls: ends, L4, L6, pairs, split %r, expected (52, 18, 11, 3, 0)" % ((T["ends"], T["by_layer"]["L4"], T["by_layer"]["L6"], T["pairs"], T["pairs_split"]),))
    if (v["track"], v["wide"], v["clearance"], v["via"], v["hole"], v["bone"], v["tie"]) != (0.1016, None, 0.127, 0.4, 0.2, 0.254, 0.254):
        bad.append("96 balls: values %r" % v)
    widths = sorted({w for t in D["tracks"] for w in t["w"]})
    if widths != [0.1016, 0.254] or sorted({(x["size"], x["drill"]) for x in D["vias"]}) != [(0.4, 0.2)]:
        bad.append("96 balls: widths %r, vias %r" % (widths, sorted({(x["size"], x["drill"]) for x in D["vias"]})))
    if C and (C["balls_out"], C["movers"], C["by_layer"]["L4"], C["by_layer"]["L6"], sorted(C["pairs"]), C["off_site"]) != (
            52, 52, 18, 11, ["DDR_CK", "DDR_DQSL", "DDR_DQSU"], []):
        bad.append("96 balls on the board: %r" % ((C["balls_out"], C["movers"], C["by_layer"], C["pairs"]),))
    return "96 balls 0.8 mm: 52 / 52 on the board (%s), %d vias 0.4 / 0.2, 3 pairs each by one side, %d as units; the check " \
           "fails only %s" % (", ".join("%s %d" % kv for kv in T["by_layer"].items()), T["vias"], T.get("pairs_unit", 0),
                              "; ".join("%s (%s)" % (f["pair"], ", ".join(f["why"])) for f in (C or {}).get("fail", {}).get("pair", [])) or "nothing")


def h743(root, bad):
    A, D, C = solved(root, "bga065_201ball_6layer", bad)
    T = D["totals"]
    if T["ends"] < H743["out"] or T["movers"] != H743["movers"]:
        bad.append("H743 BGA: %d of %d track ends, as drawn on that board %d of %d" % (T["ends"], T["movers"], H743["out"], H743["movers"]))
    plane = sum(1 for x in D["vias"] if x["role"] == "plane" for _ in x["balls"])
    if plane != H743["plane"]:
        bad.append("H743 BGA: %d supply and ground balls with a via, the package has %d" % (plane, H743["plane"]))
    return "H743 BGA by numbers: %d / %d out (%s), %d vias, %d / %d supply and ground balls with a via; as drawn on that board %d / %d (%s), %d vias, %d / %d" % (
        T["ends"], T["movers"], ", ".join("%s %d" % kv for kv in T["by_layer"].items()), T["vias"], plane, H743["plane"],
        H743["out"], H743["movers"], ", ".join("%s %d" % kv for kv in H743["by_layer"].items()), H743["vias"], H743["plane_with_via"], H743["plane"])


# ---------------------------------------------------------------------------------------------------- issue 156
CELL_MAP = {(0, 0): None, (1, 0): None, (0, 6): None, (3, 0): None, (3, 1): "DQS0_N", (3, 2): "DQS0_P", (3, 3): "DQ0",
            (3, 4): None, (3, 5): None, (3, 6): None}
CELL_BOARD = BOARD_TOML.replace('bases = ["CK"]', 'bases = ["DQS0"]').replace('nets = ["VA"]', 'nets = ["VDD"]')
# the three tracks after the move, by hand (module text, part 5)
CELL_AFTER = {"B4": [(1.2, -1.6), (0.8, -1.2), (0.8, -0.7248), (0.5714, -0.4962), (0.5714, 0.1652), (0.4508, 0.2858), (0.3492, 0.2858),
                     (0.0, 0.635), (0.0, 3.7)],        # issue 228 round 4: the shortest segment 0.1016 (k x 0.1016), was 0.1
              "C4": [(1.2, -0.8), (0.8, -0.4), (0.8, 0.2652), (0.5714, 0.4938), (0.5714, 3.7)],
              "D4": [(1.2, 0.0), (1.2, 0.19), (0.8, 0.59), (0.8, 3.7)]}


def cell_geo():
    """The 0.8 mm array of part 5: 4 x 7 positions, pads 0.38, centre (20, 20), its rule area BGA_SDRAM (0.1016 /
    0.127, via 0.4 / 0.2) +-2.0 x +-3.2."""
    pads = []
    for (c, r), net in sorted(CELL_MAP.items()):
        name = "%s%d" % ("ABCDEFG"[r], c + 1)
        pads.append({"ref": "U1", "num": name, "net": net or "unconnected-(U1-x-Pad%s)" % name, "layers": ["L1"], "r": 0.19,
                     "pos": [round(20 + (c - 1.5) * 0.8, 4), round(20 + (r - 3) * 0.8, 4)]})
    return {"pads": pads, "rules": {"area_values": {"BGA_SDRAM": {"w": 0.1016, "w_max": 0.1016, "clr": 0.127, "via": [0.4, 0.2]}},
                                    "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1,
                                    "min_seg_k": 1.0},     # issue 266: the case was worked out at 1.0 (the default is 0.7)
            "areas": {"BGA_SDRAM": {"rect": [18.0, 16.8, 22.0, 23.2]}}}


def cell_assignment():
    """B4 down the column's west strips and west round E4's pad into the empty columns; C4 and D4 south beside it."""
    balls = {"%s%d" % ("ABCDEFG"[r], c + 1): {"via": None, "layer": None, "nodes": None, "exit": None} for c, r in CELL_MAP}
    balls["B4"].update(layer="L1", nodes=[[3, 2], [3, 3], [3, 4], [2, 4], [2, 5], [2, 6], [2, 7]], exit={"side": "S"})
    balls["C4"].update(layer="L1", nodes=[[3, 3], [3, 4], [3, 5], [3, 6], [3, 7]], exit={"side": "S"})
    balls["D4"].update(layer="L1", nodes=[[3, 4], [3, 5], [3, 6], [3, 7]], exit={"side": "S"})
    return {"tool": "planning.fanout.assign", "version": product.VERSION, "bga": {"U1": {"balls": balls, "no_via": [], "crossings": []}}}


def least_gap(D):
    """The least distance between tracks of two nets on one layer (mm, on the product's 0.1 um grid)."""
    g = lambda p: (round(p[0] * geometry.G), round(p[1] * geometry.G))
    segs = [(t["net"], t["layer"], g(a), g(b), w) for t in D["tracks"] for (a, b), w in zip(zip(t["pts"], t["pts"][1:]), t["w"])]
    return round(min(geometry._seg_seg(x[2], x[3], y[2], y[3]) / geometry.G - x[4] / 2 - y[4] / 2
                     for i, x in enumerate(segs) for y in segs[i + 1:] if x[0] != y[0] and x[1] == y[1]), 4)


def cell08(root, bad):
    d = os.path.join(root, "cell08")
    os.makedirs(d)
    geo = cell_geo()
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(CELL_BOARD)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write('geo = "geo.json"\n[bga.U1]\nlayers = ["L1", "L4", "L6"]\nbone = 0.254\n'
                                                                     'tie = 0.254\nstub = 0.5\n')
    json.dump(cell_assignment(), open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    # before: the cell as issue 75 spread it (the move switched off), the finding of the geometry step itself
    geometry.RESPREAD = geometry.REPAIR = False              # (issue 228: the before without the repair)
    try:
        code, prod, text = geometry.run(d, out=os.path.join(root, "cell08_before"), quiet=True)
    finally:
        geometry.RESPREAD = geometry.REPAIR = True
    D = prod["bga"]["U1"]
    before = least_gap(D)
    found = [(p["kind"], p["balls"], p["pos"]) for p in D["problems"]]
    # (issue 228 round 4: the shortest segment 0.1016 here, k x 0.1016; with 0.1 the second pair at 0.3748, gap 0.0506)
    want = [("cell", ["B4", "C4", "D4"], [0.8, 0.4])] + [("clearance", ["C4", "D4"], q) for q in ([0.8, -0.4], [0.8, -0.4], [0.8, 0.3756], [0.8, 0.3756])]
    if code != 1 or found != want or before != 0.05 or "short by" not in text or "DQS0_P (C4) and DQ0 (D4) 0.0500 mm apart" not in text:
        bad.append("0.8 mm cell, without the move: exit %d, least gap %s, findings %r" % (code, before, found))
    # after: the move, then on a board: the fan-out check and a DRC
    code, D, crc, C, board = on_board(root, "cell08_board", d, None, None, geo)
    after = least_gap(D)
    got = {t["ball"]: [tuple(p) for p in t["pts"]] for t in D["tracks"] if t["role"] == "lead"}
    if code != 0 or D["problems"] or after < 0.127 or got != CELL_AFTER:
        bad.append("0.8 mm cell: exit %d, findings %r, least gap %s, tracks %r" % (code, D["problems"][:3], after, got))
    # issue 160: the hand-made DQS0 is two tracks (ends 0.5714 apart): the pair item's one failure
    if C is None or crc != 1 or C["balls_out"] != 3 or {k: [f["pair"] for f in v] for k, v in C["fail"].items() if v} != {"pair": ["DQS0"]}:
        bad.append("0.8 mm cell on the board: check %s %r" % (crc, C and C["fail"]))
    vio = drc_probe.run_drc(board)["violations"]
    by = collections.Counter(v["type"] for v in vio)
    hit = {t: by[t] for t in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t]}
    if hit:
        bad.append("0.8 mm cell DRC: %r" % hit)
    return "0.8 mm cell with three bends (issue 156): least gap %.4f before (cell and clearance findings), %.4f after the move; check and DRC clean" % (
        before, after)


def pairs160(root, bad):
    from Tools.KiCadDesignTools.tests.fanout_geom import pairs
    return pairs.run(root, bad, on_board)


def prefs161(root, bad):
    from Tools.KiCadDesignTools.tests.fanout_geom import prefs
    return prefs.run(root, bad)


def links171(root, bad):
    """Issue 171 (#70): prefs.py's two link cases (issue 169) drawn onto a board (planning.fanout.draw: before issue 171
    it refused every link, "U1.A1-C1#0 carries no pad"), the fan-out check reading the board (GND one piece, as the
    product has it) and a DRC with the profile's rule file: no clearance, hole clearance, short, crossing, short
    segment or corner finding."""
    from Tools.KiCadDesignTools.tests.fanout_geom import prefs
    said = []
    for name, rows in prefs.LINK_ROWS.items():
        balls = {n: {"via": {"site": list(s)}} for n, s in prefs.LINK_VIAS[name].items()}
        d = prefs.folder(root, "link171_" + name, rows, bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\nlink = true\n', balls=balls)
        geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
        code, D, crc, C, board = on_board(root, "link171_%s_board" % name, d, None, None, geo)
        if C is None:
            bad.append("link %s: not drawn: %s" % (name, crc))
            continue
        links = [t for t in D["tracks"] if t["role"] == "link"]
        gnd = C["practice"]["planes"]["GND"]
        if code != 0 or D["problems"] or not links or (gnd["pieces"], gnd["largest"]) != (D["mesh"]["GND"]["pieces"], D["mesh"]["GND"]["largest"]) \
                or gnd["pieces"] != 1:
            bad.append("link %s: geometry %s %r, links %d, on the board GND %r, the product %r" % (
                name, code, D["problems"][:2], len(links), gnd, D["mesh"]["GND"]))
        by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
        hit = {t: by[t] for t in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t]}
        if hit:
            bad.append("link %s DRC: %r" % (name, hit))
        said.append("%s: %d link(s) drawn (%s), GND on the board %d piece of %d, DRC clean" % (
            name, len(links), "/".join("%g" % w for w in sorted({w for t in links for w in t["w"]})), gnd["pieces"], gnd["largest"]))
    return "issue 171 links on the board: " + "; ".join(said)


def space175(root, bad):
    """Issue 175: prefs.py's fixture (two tracks between two pads that fit track + space, not wide + space) drawn onto
    a board before (geometry.SPACE_FIRST off) and now: the fan-out check reading the board gives the share below
    [geometry] space on L1 inside the ball field as the product does (0.6721 before, 0 now; all: the tracks in the
    rule area), its only failures the four GND balls without a via (none drawn by hand: `no_via`), and the DRC has no
    clearance, hole clearance, short, crossing, short-segment or angle finding."""
    from Tools.KiCadDesignTools.tests.fanout_geom import prefs
    said = []
    for name, first in (("before", False), ("now", True)):
        d = prefs.folder(root, "space175_" + name, prefs.F175, top="[geometry]\nspace = 0.1016\n", bga="wide = 0.1016\n",
                         balls=prefs.F175_BALLS, P=0.8, pad=0.32)
        geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
        geometry.SPACE_FIRST = geometry.REPAIR = first      # (issue 228: the before without the repair)
        try:
            code, D, crc, C, board = on_board(root, "space175_%s_board" % name, d, None, None, geo)
        finally:
            geometry.SPACE_FIRST = geometry.REPAIR = True
        if C is None:
            bad.append("space175 %s: not drawn: %s" % (name, crc))
            continue
        mine, theirs = D["spacing"]["layers"]["L1"], C["practice"].get("space", {}).get("layers", {}).get("L1")
        want = {"before": 0.6721, "now": 0.0}[name]
        fails = {k: sorted(f.get("ball", "") for f in v) for k, v in C["fail"].items() if v}
        if code != 0 or fails != {"no_via": ["B1", "B2", "B3", "C3"]} or D["problems"] or not theirs or mine["below_space_field"] != want \
                or abs(theirs["below_space_field"] - want) > 0.001 or (name == "now" and theirs["below_space"] != 0.0):
            bad.append("space175 %s: geometry %s %r, check %s %r; product %r, board %r" % (name, code, D["problems"][:2], crc, fails, mine, theirs))
        by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
        hit = {t: by[t] for t in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t]}
        if hit:
            bad.append("space175 %s DRC: %r" % (name, hit))
        said.append("%s: L1 below space in the field %.1f %% (board %.1f %%, all %.1f %%)" % (
            name, 100 * mine["below_space_field"], 100 * theirs["below_space_field"], 100 * theirs["below_space"]) if theirs else name)
    return "issue 175 on the board: " + "; ".join(said) + ", DRC clean"


def steps177(root, bad):
    """Issue 177: prefs.py's three rows of vias (SX on L4, here with `wide` 0.1016: 0.9 um short at each) drawn onto a board the way
    before (geometry.NECK and LANES off: 6 width changes) and now (none): the fan-out check fails `steps` before (SX,
    6 changes, its widths) and passes now; its per-layer count (practice.steps) equals the product's; DRC clean of
    clearance, hole clearance, short, crossing, short-segment and angle findings."""
    from Tools.KiCadDesignTools.tests.fanout_geom import prefs
    # the rows with `wide` 0.1016 (the board's rule file has the area's widest at 0.1016 and the check refuses a
    # wider `wide`: 0.103 as in prefs.py would stop it, exit 2): 0.9 um short at each via, the lanes move 0.9 um
    rows, vias, _ = prefs.F177_ROWS["rows"]
    wide = 0.1016
    balls = {n: {"via": {"site": list(s)}} for n, s in vias.items()}
    balls["D2"] = prefs.lead("L4", [[1, 3], [1, 2], [1, 1], [1, 0], [1, -1]], "N", [2, 4])
    said = []
    for name, way in (("before", prefs.old_way), ("now", contextlib.nullcontext)):
        d = prefs.folder(root, "steps177_" + name, rows, bga="wide = %g\n" % wide, balls=balls, w_max=wide)
        geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
        with way():
            code, D, crc, C, board = on_board(root, "steps177_%s_board" % name, d, None, None, geo)
        if C is None:
            bad.append("steps177 %s: not drawn: %s" % (name, crc))
            continue
        fails = {k: v for k, v in C["fail"].items() if v}
        steps = [(f["ball"], f["layer"], f["changes"], f["widths"]) for f in fails.get("steps", [])]
        mine = {L: {k: q["changes"] for k, q in by.items()} for L, by in D["steps"].items()}
        theirs = {L: {k: q["changes"] for k, q in by.items()} for L, by in C["practice"]["steps"].items()}
        want = {"before": (1, ["steps"], [("D2", "L4", 6, [0.1016, 0.09, 0.1016, 0.09, 0.1016, 0.09, 0.1016])]), "now": (0, [], [])}[name]
        if code != 0 or D["problems"] or (crc, sorted(fails), steps) != want or mine != theirs:
            bad.append("steps177 %s: geometry %s %r; check %s %r; product %r, board %r" % (name, code, D["problems"][:2], crc, fails, mine, theirs))
        by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
        hit = {t_: by[t_] for t_ in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t_]}
        if hit:
            bad.append("steps177 %s DRC: %r" % (name, hit))
        said.append("%s: check %s, L4 changes %s" % (name, "fails steps" if steps else "passes", theirs.get("L4")))
    return "issue 177 on the board: " + "; ".join(said) + ", DRC clean"


def pairs181(root, bad):
    """Issue 181: prefs.py's pair between two vias (F181, the unit CK on L4, no pair_width) drawn onto a board: the
    fan-out check passes (each track 0.09 alone, the pair's widths listed, no pair with a width change), DRC clean of
    clearance, hole clearance, short, crossing, short-segment and angle findings; then by hand the product with the
    last piece of D1's track at 0.1016, drawn again: the check fails `steps` (D1, one change, 0.09 -> 0.1016), one
    pair with a width change."""
    from Tools.KiCadDesignTools.tests.fanout_geom import prefs
    d = prefs.folder(root, "pairs181", prefs.F181, bga="pair_gap = 0.15\nwide = 0.1016\n", balls=prefs.f181_balls(),
                     pairs=prefs.F181_UNIT, board=prefs.F181_BOARD, P=0.9)
    geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
    code, D, crc, C, board = on_board(root, "pairs181_board", d, None, None, geo)
    if C is None:
        bad.append("pairs181: not drawn: %s" % crc)
        return "issue 181 on the board: not drawn"
    fails = {k: len(v) for k, v in C["fail"].items() if v}
    e = C["pair_ends"][0] if C["pair_ends"] else {}
    got = (code, D["problems"], crc, fails, e.get("widths"), C["practice"].get("pairs_stepped"), D["pairs"][0]["widths"])
    want = (0, [], 0, {}, [[0.09], [0.09]], 0, [[0.09], [0.09]])
    if got != want:
        bad.append("pairs181: geometry, findings, check, its failures, the pair's widths on the board, pairs stepped, the "
                   "product's %r, by hand %r" % (got, want))
    by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
    hit = {t_: by[t_] for t_ in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t_]}
    if hit:
        bad.append("pairs181 DRC: %r" % hit)
    # by hand: D1's last piece (from the last bend to the track end, outside the vias) at 0.1016
    gp = os.path.join(root, "pairs181_board", "fan_geom.json")
    G = json.load(open(gp, encoding="utf-8"))
    t = next(x for x in G["bga"]["U1"]["tracks"] if x["role"] == "lead" and x["ball"] == "D1")
    t["w"][-1] = 0.1016
    bad_geom = os.path.join(root, "pairs181_board", "fan_geom_bad.json")
    json.dump(G, open(bad_geom, "w", encoding="utf-8"))
    rc, said_ = quiet_draw(d, board, "--geom", bad_geom)
    crc2, C2, _ = run_check(d, board)
    F = C2["fail"] if C2 else {}
    got = (rc, crc2, {k: len(v) for k, v in F.items() if v}, [(f["ball"], f["changes"], f["widths"]) for f in F.get("steps", [])],
           C2 and C2["pair_ends"][0]["widths"], C2 and C2["practice"].get("pairs_stepped"))
    want = (0, 1, {"steps": 1}, [("D1", 1, [0.09, 0.1016])], [[0.09, 0.1016], [0.09]], 1)
    if got != want:
        bad.append("pairs181 by hand: draw, check, its failures, steps, the pair's widths, pairs stepped %r, by hand %r" % (got, want))
    return "issue 181 on the board: CK 0.09 / 0.09, check passes, DRC clean; by hand D1 0.09 -> 0.1016: the check fails `steps` (one pair)"


def lattice179(root, bad):
    """Issue 179: lattice.py's synthetic cases (the product), then BOARD (the block of lattice.py with a via of its own
    for every GND ball, per_via 4) drawn onto a board: the fan-out check reading the board finds what the product has
    (GND one piece of 8, on the lattice 100 %, no orthogonal ball-to-ball track, the same tracks thinner than `tie`),
    its new item `lattice` (orthogonal ball-to-ball, loose ends) and `corner` (the lattice's crossings and turns at its
    nodes are not counted) pass, every other item too; the DRC with the profile's rule file has no clearance, hole
    clearance, short, crossing, short-segment or track_angle finding (corner_lattice, the rule file's second exception:
    GND's copper is in the group fanout_lattice_U1_GND); without that rule its track_angle reports all lie on the
    lattice's nodes. By hand: an orthogonal tie and a loose end fail `lattice`; a 90 degree corner of two tracks of the
    group off the lattice's nodes is `corner` and `exception` of the check (DRC cannot see where two tracks of the group
    meet and lets it pass); a GND track outside the group from the empty B2 into A2's pad (45 degrees to the lattice
    there) is DRC's corner_angle, the one corner DRC reports."""
    from Tools.KiCadDesignTools.tests.fanout_geom import lattice, prefs
    said = [lattice.run(root, bad)]
    d = prefs.folder(root, "lattice179_board", lattice.BLOCK, bga=lattice.PLANE % "per_via = 4\n", balls=lattice.BOARD_VIAS)
    geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
    code, D, crc, C, board = on_board(root, "lattice179_board_b", d, None, None, geo)
    if C is None:
        bad.append("lattice179 board: not drawn: %s" % crc)
        return said[0]
    m, p = D["mesh"]["GND"], C["practice"]["planes"]["GND"]
    fails = {k: len(v) for k, v in C["fail"].items() if v}
    got = (code, D["problems"], crc, fails, (p["pieces"], p["largest"], p["on_lattice"], p["ortho"], p["thin_mm"]))
    want = (0, [], 0, {}, (m["pieces"], m["largest"], m["on_lattice"], m["ortho"], m["thin_mm"]))
    if got != want or "lattice" not in C["fail"]:
        bad.append("lattice179 board: geometry, findings, check, its failures, GND on the board %r; the product %r" % (got, want))
    # DRC with the profile's rule file (corner_shared_via and, issue 179, corner_lattice): nothing, track_angle included
    # (the lattice's crossings and turns at its nodes are corner_lattice's: draw puts GND's copper into its group)
    by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
    hit = {t_: by[t_] for t_ in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t_]}
    if hit:
        bad.append("lattice179 board DRC: %r" % hit)
    # without corner_lattice the same board reports the lattice's corners (all at its nodes)
    less = re.sub(r'\n# The second exception.*?\(rule "corner_lattice"\n.*?\)\)\)\n', "\n", profile_dru(), count=1, flags=re.S)
    before = drc_probe.corners(drc_probe.run_drc(board, less), board)
    cx, cy = C["centre"]
    LB = data.load(d).bgas["U1"]
    off_node = [k for k in before if k[2] is None or not geometry.lattice_node(LB, (geometry.gi(k[2][0] - cx), geometry.gi(k[2][1] - cy)), 3250)]
    if not before or off_node or "corner_lattice" in drc_probe.strip_comments(less):
        bad.append("lattice179 board without corner_lattice: %d corners, off the lattice's nodes %r" % (len(before), off_node[:3]))
    # by hand on the product, drawn again (all three in GND's lattice group): an orthogonal tie A1-A2 (`lattice`), a
    # stub from B1 east to (-0.3, 0) and on south to (-0.3, 0.2): a 90 degree corner off the lattice's nodes (`corner`;
    # DRC's corner_lattice lets it pass, it cannot see where two tracks meet: the check fails the group, `exception`)
    # and a loose end at (-0.3, 0.2) (`lattice`)
    gp = os.path.join(root, "lattice179_board_b", "fan_geom.json")
    G = json.load(open(gp, encoding="utf-8"))
    G["bga"]["U1"]["tracks"] += [{"role": "tie", "ball": "A1-A2", "net": "GND", "layer": "L1", "pts": [[-0.65, -0.65], [0.0, -0.65]], "w": [0.254]},
                                 {"role": "lattice", "ball": "B1-#99", "net": "GND", "layer": "L1", "pts": [[-0.65, 0.0], [-0.3, 0.0], [-0.3, 0.2]],
                                  "w": [0.254, 0.254]}]
    bad_geom = os.path.join(root, "lattice179_board_b", "fan_geom_bad.json")
    json.dump(G, open(bad_geom, "w", encoding="utf-8"))
    rc, said_ = quiet_draw(d, board, "--geom", bad_geom)
    # and on the board by hand (pcbnew), outside every group: a GND track from the empty B2's star 0.6 north into A2's pad, 45
    # degrees to the lattice's edges there: a real sharp corner at a lattice node, which DRC reports (corner_angle)
    import pcbnew
    pb = pcbnew.LoadBoard(board)
    tr = pcbnew.PCB_TRACK(pb)
    tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy))); tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy - 0.6)))
    tr.SetWidth(pcbnew.FromMM(0.254)); tr.SetLayer(pcbnew.F_Cu); tr.SetNet(pb.FindNet("GND"))
    pb.Add(tr)
    pcbnew.SaveBoard(board, pb)
    crc2, C2, _ = run_check(d, board)
    F = C2["fail"] if C2 else {}
    got = (rc, crc2, {k: len(v) for k, v in F.items() if v}, sorted((f["what"], f.get("balls"), f["pos"]) for f in F.get("lattice", [])),
           [(f["pos"], f["angle"]) for f in F.get("corner", [])], [(f["group"], f["why"][:40]) for f in F.get("exception", [])])
    r4 = lambda v: round(v, 4)
    want = (0, 1, {"lattice": 2, "corner": 1, "exception": 1},
            [("loose", None, [r4(cx - 0.3), r4(cy + 0.2)]), ("ortho", ["A1", "A2"], [r4(cx - 0.65), r4(cy - 0.65)])],
            [([r4(cx - 0.3), r4(cy)], 90.0)], [("fanout_lattice_U1_GND", "3 track end(s) not on a node of the latt")])
    if got != want:
        bad.append("lattice179 board, by hand: draw, check, its failures, the lattice / corner / exception items %r, by hand %r" % (got, want))
    hand = drc_probe.corners(drc_probe.run_drc(board), board)
    at = sorted({(k[0], k[1], k[2], k[3]) for k in hand})
    if at != [("GND", "F.Cu", (r4(cx), r4(cy)), "corner_angle")]:
        bad.append("lattice179 board, by hand: DRC's corners %r, expected the hand-made track's at the empty B2 only (corner_angle)" % at)
    said.append("on the board GND %d piece of %d, %.0f %% on the lattice, check passes (lattice, corner, exception); DRC clean, "
                "track_angle 0 (%d corners at the lattice's nodes without corner_lattice); by hand: an orthogonal tie and a loose "
                "end fail `lattice`, a corner off the nodes `corner` and `exception`, a track outside the group at a node is "
                "DRC's corner_angle" % (p["pieces"], p["largest"], 100 * p["on_lattice"], len({k[2] for k in before})))
    return "; ".join(said)


def mesh264(root, bad):
    """Issue 264: mesh264.py's array (the product), then drawn onto a board: the fan-out check finds that B2, D4 and E2
    each reach their own via (B2's and D4's dog-bones bend at a corner site, a node of the lattice where the check's
    own copper of a lattice net would otherwise end), no `corner`, `exception` (D4's short piece ends on its midpoint
    via, a corridor line site), `lattice` or `hole_track` item; the DRC with the profile's rule file has no clearance,
    hole clearance, short, crossing, short-segment or track_angle finding (the bends are in GND's lattice group)."""
    from Tools.KiCadDesignTools.tests.fanout_geom import mesh264 as m264
    said = [m264.run(root, bad)]
    d = m264.folder(root, "mesh264_board")
    geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
    code, D, crc, C, board = on_board(root, "mesh264_board_b", d, None, None, geo)
    if C is None:
        bad.append("mesh264 board: not drawn: %s" % crc)
        return said[0]
    own = {n: C["balls"][n]["vias"] for n in ("B2", "D4", "E2")}
    items = {k: len(C["fail"].get(k) or []) for k in ("corner", "exception", "lattice", "hole_track")}
    want = ({"B2": [[20.0, 19.025]], "D4": [[20.0, 20.0]], "E2": [[20.0, 20.975]]}, {"corner": 0, "exception": 0, "lattice": 0, "hole_track": 0})
    if (code, D["problems"], own, items) != (0, []) + want:
        bad.append("mesh264 board: geometry, findings, the three balls' own vias, the items %r, by hand %r" % ((code, D["problems"], own, items), (0, []) + want))
    by = collections.Counter(v["type"] for v in drc_probe.run_drc(board)["violations"])
    hit = {t_: by[t_] for t_ in ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "track_segment_length", "track_angle") if by[t_]}
    if hit:
        bad.append("mesh264 board DRC: %r" % hit)
    said.append("on the board B2, D4, E2 reach their vias, no corner / exception / lattice item, DRC clean")
    return "; ".join(said)


def thin265(root, bad):
    """Issue 265: thin265.py's cases (the product, widen_small)."""
    from Tools.KiCadDesignTools.tests.fanout_geom import thin265 as t265
    return t265.run(root, bad)


def main(argv):
    root = tempfile.mkdtemp(prefix="fanout_geom_")
    bad, said = [], []
    parts = (synthetic, rk3568, memory, h743, cell08, pairs160, prefs161, links171, space175, steps177, lattice179, pairs181, mesh264, thin265)
    if argv and argv[0] == "--only":                         # one or more parts by name (while working on one)
        parts = [globals()[n] for n in argv[1:]]
    try:
        for part in parts:
            said.append(part(root, bad))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(("FAIL fanout_geom: " if bad else "OK fanout_geom: ") + "; ".join(said))
    for b in bad:
        print("    " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
