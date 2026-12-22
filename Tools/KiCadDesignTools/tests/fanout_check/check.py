"""Regression benchmark for planning/fanout/check.py (the BGA fan-out check that reads the board, issue 73).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_check.check

Judged from outside: a board folder (board.toml, fan.toml, the rule files) and a board file in, the exit code and the
--json report out. Everything is built in a temp folder by pcbnew; nothing is written into the repository. No DRC,
no solver: a few seconds.

The fixture: a 5 x 5 ball array, pitch 0.65, round pads 0.30 on L1, centre at local (20, 20) (origin 100, 100) on a
six-layer board (signal L1, L3, L4, L6). Rule area BGA_MCU: the square +-2.6 mm round the centre. The rule files are
the profile-C files of the busroute bench (inside BGA_MCU: track 0.09, clearance 0.09, via 0.30 / 0.15; hole to
copper 0.2). board.toml: ground GND, supply nets VA, one pair declaration `clk` with bases CK (CK_P / CK_N).
fan.toml: [bga.U1] alone. Positions below relative to the BGA centre; balls (c, r) at ((c - 2) * 0.65, (r - 2) * 0.65),
via sites (i, j) at ((i - 2.5) * 0.65, (j - 2.5) * 0.65); every via 0.30 / 0.15, every track 0.09.

            1     2     3     4     5
        A   S1    S2    S3    S4    S5        ring 1: a straight L1 stub from the pad to 3.0 outside: row A north,
        B   S6    CK_P  GND   VA    S8        row E south, column 1 west, column 5 east
        C   S9    CK_N  S7    VA    S10
        D   S11   GND   S12   VA    S13
        E   S14   S15   S16   S17   S18

    CK_P  via at site (1, 1) (-0.975, -0.975); L3 (-0.975, -0.975) -> (-1.3, -0.65) -> (-3.0, -0.65): west
    CK_N  via at site (1, 3) (-0.975, 0.325); L3 (-0.975, 0.325) -> (-1.3, 0) -> (-1.3, -0.47) -> (-3.0, -0.47): west
          beside CK_P (issue 160: the two ends 0.18 apart, the pair's pitch 0.09 + 0.09, nothing between; CK_N alone
          0.4596 + 0.452 = 0.912 mm until it stays within 1.1 pitches of CK_P, CK_P 0.443; [pairs] uncoupled 1.0)
    S7    via at site (3, 2) (0.325, -0.325); L4 (0.325, -0.325) -> (0, -0.65) -> (0, -3.0): north, past the GND via
          of B3 at 0.325 from its centre: hole edge to track 0.325 - 0.075 - 0.045 = 0.205 >= 0.2
    S12   L1 (0, 0.65) -> (-0.325, 0.975) -> (-0.325, 3.0): south through the strip E2-E3
    GND   B3 via at (3, 1), D2 at (1, 4); VA: B4 and C4 share the via at (4, 2) (0.975, -0.325), D4 at (4, 4)

By hand (the positive): 25 balls, 20 signal, 5 plane; 20 out: L1 17 (16 stubs + S12), L3 2, L4 1, L6 0; 7 vias in
the rule area, all on via sites; one shared via, VA at local (20.975, 19.675) for B4 + C4. Strips: L1 E2-E3 between
two pads has room for (0.65 - 2 x (0.15 + 0.09) = 0.17) one track and holds S12's: full, not over; L3 two strips
with one track each (no via beside: room 3); L4 the strip between sites (2, 1) and (3, 1) beside the GND via holds S7
(room 0.65 - 0.275 = 0.375: two tracks), and the next one north. Pair CK on L3, both west. No failure, exit 0.

Issue 310: the positive beside a fan_assign.json with "resumed": exit 1, the one item `resumed`, the last lines say that
nothing else fails; no_exit's copy beside it: two, "another 1".

Five negatives, each a copy with one change and one failure of its own kind (and nothing else):
  no_exit     S12's L1 track ends at 2.0, inside the rule area            -> no_exit D3; 19 out
  capacity    S7 leaves on L1 instead (no via): (0, 0) -> (-0.415, 0.415) -> (-0.415, 3.0), S12 beside it at x =
              -0.235: strip D2-D3 holds one (room 1), strip E2-E3 two (room 1) -> capacity L1 E2-E3, 2 tracks, room 1
  pair        CK_N's track on L4 instead of L3                            -> pair CK, layers L3 / L4
              (and a variant: CK_N on L3 going south, (-0.975, 0.325) -> (-1.3, 0.65) -> (-1.3, 3.0), past D2's via
              at 0.325, beside it room 2 -> pair CK, sides W / S)
  no_via      D4's via left out (its dog-bone ends in nothing)            -> no_via D4; 6 vias
  hole_track  S7's L4 track at x = 0.025, 0.30 from B3's via: 0.30 - 0.075 - 0.045 = 0.18 < 0.2
                                                                          -> hole_track GND via at (20.325, 19.025)
Issue 153 (issue153() below has them by hand): ties within reach 0 / 1 / 2 on the board (a ball two ties from a
via fails reach 1), own_via (issue 267), per_via, a reserved rectangle with another net's via, via-only balls with and without a
via, plan-only balls of a hand-written assignment against the board (a strip over its room, a via on the planned site;
issue 158: a plan-only ball walking north counted on the strips it crosses).
Issue 161 (issue161() below, by hand): the numbers set beside a reference board on the positive, and the rows of a
[reference.U1] with one far.
Issue 167 (issue167() below): two GND tracks crossing in the rule area, and two meeting at 45 degrees outside every
pad and via, each one `corner` failure.
Issue 173 (issue173() below): the item `plan`: a plan-only ball's planned via with a GND track on L6 0.005 from its hole
(and without: passes), its planned L1 path with a GND track 0.035 from it (and without: passes).
Values from the data: the positive with the rule file's hole to copper at 0.21 fails on that one place (0.205 <
0.21, the via's own room unchanged); without the rule area the check stops (exit 2); escape_check run on U1 says
"容量不在此判"; the route step of the driver runs the check when the board folder has a fan.toml (dry run).

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import contextlib, copy, io, json, os, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.core import heavy
from Tools.KiCadDesignTools.planning.fanout import check

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "..", "busroute", "bga065_bga080_6layer")
OX = OY = 100.0
CX = CY = 20.0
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
origin = [100.0, 100.0]
[layers]
roles = ["signal", "ground", "signal", "signal", "power", "signal"]
[power]
ground = "GND"
nets = ["VA"]
[[pairs.group]]
name = "clk"
bases = ["CK"]
skew = 0.1
[escape_check]
margin = 3.0
max_vias = 2
grid = 0.025
plane_nets = "^VA$"
"""
FAN_TOML = "[bga.U1]\n"


def ball(c, r):
    return ((c - 2) * P, (r - 2) * P)


def site(i, j):
    return ((i - 2.5) * P, (j - 2.5) * P)


def design():
    """The positive as data: {"tracks": [(net, layer, [points])], "vias": [(net, point)]}, relative to the centre."""
    grid = [l.split() for l in MAP.strip().splitlines()]
    nets = {(c, r): grid[r][c + 1] for r in range(5) for c in range(5)}
    T, V = [], []
    for (c, r), n in nets.items():
        x, y = ball(c, r)
        if r == 0:
            T.append((n, "L1", [(x, y), (x, -3.0)]))
        elif r == 4:
            T.append((n, "L1", [(x, y), (x, 3.0)]))
        elif c == 0:
            T.append((n, "L1", [(x, y), (-3.0, y)]))
        elif c == 4:
            T.append((n, "L1", [(x, y), (3.0, y)]))
    T += [("CK_P", "L1", [ball(1, 1), site(1, 1)]), ("CK_P", "L3", [site(1, 1), (-1.3, -0.65), (-3.0, -0.65)]),
          ("CK_N", "L1", [ball(1, 2), site(1, 3)]), ("CK_N", "L3", [site(1, 3), (-1.3, 0.0), (-1.3, -0.47), (-3.0, -0.47)]),
          ("S7", "L1", [ball(2, 2), site(3, 2)]), ("S7", "L4", [site(3, 2), (0.0, -0.65), (0.0, -3.0)]),
          ("S12", "L1", [ball(2, 3), (-0.325, 0.975), (-0.325, 3.0)]),
          ("GND", "L1", [ball(2, 1), site(3, 1)]), ("GND", "L1", [ball(1, 3), site(1, 4)]),
          ("VA", "L1", [ball(3, 1), site(4, 2)]), ("VA", "L1", [ball(3, 2), site(4, 2)]), ("VA", "L1", [ball(3, 3), site(4, 4)])]
    V += [("CK_P", site(1, 1)), ("CK_N", site(1, 3)), ("S7", site(3, 2)), ("GND", site(3, 1)), ("GND", site(1, 4)),
          ("VA", site(4, 2)), ("VA", site(4, 4))]
    return {"nets": nets, "tracks": T, "vias": V}


def replace(d, net, layer, new):
    """d with the track of `net` on `layer` replaced by `new` ([(net, layer, points)], [] removes it)."""
    d = copy.deepcopy(d)
    d["tracks"] = [t for t in d["tracks"] if not (t[0] == net and t[1] == layer)] + list(new)
    return d


def write(folder, d, area=True, hole_clr=None, fan=FAN_TOML, assignment=None):
    os.makedirs(folder)
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    netinfo = {}

    def net(n):
        if n not in netinfo:
            netinfo[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(netinfo[n])
        return netinfo[n]
    V = lambda p: VECTOR2I(mm(OX + CX + p[0]), mm(OY + CY + p[1]))
    lid = {"L1": pcbnew.F_Cu, "L3": pcbnew.In2_Cu, "L4": pcbnew.In3_Cu, "L6": pcbnew.B_Cu}
    for a, c in (((-20, -20), (20, -20)), ((20, -20), (20, 20)), ((20, 20), (-20, 20)), ((-20, 20), (-20, -20))):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetStart(V(a)); s.SetEnd(V(c)); s.SetWidth(mm(0.1))
        b.Add(s)
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("U1")
    b.Add(f)
    f.SetPosition(V((0, 0)))
    rows = "ABCDE"
    for (c, r), n in sorted(d["nets"].items()):
        p = pcbnew.PAD(f)
        p.SetNumber("%s%d" % (rows[r], c + 1))
        p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, VECTOR2I(mm(0.30), mm(0.30)))
        p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)
        p.SetLayerSet(ls)
        p.SetPosition(V(ball(c, r)))
        f.Add(p)
        if n:
            p.SetNet(net(n))
    if area:
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True); z.SetZoneName("BGA_MCU"); z.SetLayerSet(pcbnew.LSET.AllCuMask())
        for k in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
            getattr(z, k)(False)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((-2.6, -2.6), (2.6, -2.6), (2.6, 2.6), (-2.6, 2.6)):
            ch.Append(V((x, y)))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    for n, L, pts in d["tracks"]:
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(V(a)); t.SetEnd(V(c)); t.SetWidth(mm(0.09)); t.SetLayer(lid[L]); t.SetNet(net(n))
            b.Add(t)
    for n, p in d["vias"]:
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(p)); v.SetWidth(mm(0.30)); v.SetDrill(mm(0.15)); v.SetNet(net(n))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(v)
    path = os.path.join(folder, "bench.kicad_pcb")
    pcbnew.SaveBoard(path, b)
    # the rule files of profile C (SaveBoard wrote a default project file: replaced)
    shutil.copyfile(os.path.join(RULES, "bench.kicad_dru"), os.path.join(folder, "bench.kicad_dru"))
    pro = json.load(open(os.path.join(RULES, "bench.kicad_pro"), encoding="utf-8"))
    if hole_clr is not None:
        pro["board"]["design_settings"]["rules"]["min_hole_clearance"] = hole_clr
    json.dump(pro, open(os.path.join(folder, "bench.kicad_pro"), "w", encoding="utf-8"), indent=2)
    open(os.path.join(folder, "board.toml"), "w", encoding="utf-8").write(BOARD_TOML)
    open(os.path.join(folder, "fan.toml"), "w", encoding="utf-8").write(fan)
    if assignment is not None:
        json.dump(assignment, open(os.path.join(folder, "fan_assign.json"), "w", encoding="utf-8"))
    return folder


def rename(d, old, new):
    """The design with net `old` called `new`."""
    d = copy.deepcopy(d)
    d["nets"] = {k: (new if n == old else n) for k, n in d["nets"].items()}
    d["tracks"] = [((new if n == old else n), L, pts) for n, L, pts in d["tracks"]]
    d["vias"] = [((new if n == old else n), p) for n, p in d["vias"]]
    return d


PLANE = '[bga.U1]\ntie = 0.254\n[[bga.U1.plane]]\nnets = ["%s"]\nratio = %s\nper_via = %d\nreach = %d\n'


def issue153(root, bad, expect):
    """The checks of issue 153 on the same 5 x 5 board (each a copy with one change):
      ties     VA renamed GND (GND then B3, D2, B4, C4, D4; B3 and B4 neighbours, no tie drawn between them).
               D4's dog-bone and via left out, a GND tie C4-D4 (0.254, pad centre to pad centre) drawn instead:
               with reach 1 it passes (D4 one step from C4, whose own copper reaches the shared via); with reach 0
               no_via D4 (one step, none allowed). The shared via of B4 + C4 left out too and a tie B4-C4 drawn:
               B4 is two steps from D4's via: reach 1 fails it (no_via B4, 2 steps), reach 2 passes.
      own_via  (issue 267) VA (3 balls, B4 + C4 on one via, per_via 2) with ratio 1: every ball with a via of its own
               asked, 2 have one (a via credited to one ball): own_via VA 2 / 3, C4 lacking (shares B4's via); with
               own_via = 2 it passes.
      per_via  VA with per_via 1: the shared via of B4 + C4 fails.
      reserve  a rectangle round site (3, 1), where B3's GND via stands, reserved for VA: reserve; for GND: passes.
      via_only S7 (its via and an L4 track) passes; S12 (an L1 track, no via) fails via_only D3.
      plan     S12's ball without a net (no copper) and unconnected = "low": the assignment (written here) plans it
               on L1 south through E2-E3 (room 1): passes; with S7 on L1 through the same strip (the capacity
               negative's track) the strip has 1 track + 1 plan-only ball: plan_only; the plan-only ball planned with a
               via on D2's GND via site (1, 4): plan_only.
      north    (issue 158) S15's ball E2 without a net too, planned on L1 north up the column between 2 and 3 (nodes
               (2, 4) .. (2, 0): strips D2-D3, C2-C3, B2-B3, A2-A3, each with nothing else), D3 south as in `pass`
               (E2-E3): passes. Each strip holds one plan-only ball; the two meet only in the cell between D2, D3, E2
               and E3 (E2 from its south-west corner up the west side, D3 from its north-east corner down the east
               side). Before issue 158 the check passed the two nodes of a step in walking order to Bga.flank, which
               wants them sorted, and counted the step (2, 4) -> (2, 3) on E2-E3: plan_only, 0 tracks + 2 > 1."""
    base = design()
    fails = lambda D: {k: v for k, v in D["fail"].items() if v}
    gnd = rename(base, "VA", "GND")
    tie_cd = ("GND", "L1", [ball(3, 2), ball(3, 3)])
    one = dict(replace(gnd, "GND", "L1", [t for t in gnd["tracks"] if t[0] == "GND" and t[2][0] != ball(3, 3)] + [tie_cd]),
               vias=[v for v in gnd["vias"] if v[1] != site(4, 4)])
    for reach, want in ((1, {}), (0, {"no_via": [{"ball": "D4", "net": "GND", "pos": [20.65, 20.65], "steps": 1, "reach": 0}]})):
        rc, D, _ = run(write(os.path.join(root, "tie%d" % reach), one, fan=PLANE % ("GND", 5, 2, reach)))
        expect("issue 153 tie, reach %d" % reach, (rc, fails(D), D["planes"]["GND"]["tied"]), (1 if want else 0, want, ["D4"]))
    two = dict(replace(gnd, "GND", "L1", [t for t in gnd["tracks"] if t[0] == "GND" and t[2][1] in (site(3, 1), site(1, 4), site(4, 4))]
                       + [("GND", "L1", [ball(3, 1), ball(3, 2)]), tie_cd]),
               vias=[v for v in gnd["vias"] if v[1] != site(4, 2)])
    for reach, want in ((1, {"no_via": [{"ball": "B4", "net": "GND", "pos": [20.65, 19.35], "steps": 2, "reach": 1}]}), (2, {})):
        rc, D, _ = run(write(os.path.join(root, "two%d" % reach), two, fan=PLANE % ("GND", 5, 2, reach)))
        expect("issue 153 two steps, reach %d" % reach, (rc, fails(D)), (1 if want else 0, want))
    for name, fan, want in (
            # issue 267: a via credited to one ball: B4 + C4 on one via (per_via 2) count once, so 2 of VA's 3 balls
            # have a via of their own: "all" (ratio 1) fails (C4 shares B4's via; the copper alone, no fan_assign.json)
            ("own_via", PLANE % ("VA", 1, 2, 0), {"own_via": [{"net": "VA", "balls": 3, "need": 3, "have": 2, "reading": "copper",
                                                               "lacking": ["C4"]}]}),
            ("own_via_2", PLANE.replace("ratio = %s", "own_via = %s") % ("VA", 2, 2, 0), {}),
            ("per_via", PLANE % ("VA", 1.5, 1, 0), {"per_via": [{"via": [20.975, 19.675], "net": "VA", "balls": ["B4", "C4"], "per_via": 1}]}),
            ("reserve", '[bga.U1]\n[[bga.U1.reserve]]\nnet = "VA"\nrect = [0.3, -1.0, 0.35, -0.95]\n',
             {"reserve": [{"net": "VA", "rect": [20.3, 19.0, 20.35, 19.05], "via": [20.325, 19.025], "via_net": "GND"}]}),
            ("reserve_own", '[bga.U1]\n[[bga.U1.reserve]]\nnet = "GND"\nrect = [0.3, -1.0, 0.35, -0.95]\n', {}),
            ("via_only", '[bga.U1]\n[[bga.U1.via_only]]\nnets = ["S7"]\n', {}),
            ("via_only_no", '[bga.U1]\n[[bga.U1.via_only]]\nnets = ["S12"]\n', {"via_only": [{"ball": "D3", "net": "S12", "pos": [20.0, 20.65]}]})):
        rc, D, text = run(write(os.path.join(root, "i153_" + name), base, fan=fan))
        expect("issue 153 %s" % name, (rc, fails(D)), (1 if want else 0, want))
        for k in want:
            if check.TITLE[k] not in text:
                bad.append("issue 153 %s: the report does not name it" % name)
    # plan-only balls
    nc = replace(base, "S12", "L1", [])
    nc["nets"][2, 3] = None
    planned = lambda d3: {"tool": "planning.fanout.assign", "bga": {"U1": {"balls": {"D3": d3}}}}
    south = {"via": None, "layer": "L1", "nodes": [[2, 4], [2, 5]]}
    crowd = replace(dict(nc, vias=[v for v in nc["vias"] if v[0] != "S7"]), "S7", "L4", [])
    crowd = replace(crowd, "S7", "L1", [("S7", "L1", [ball(2, 2), (-0.415, 0.415), (-0.415, 3.0)])])
    for name, dd, d3, want in (
            ("pass", nc, south, {}),
            ("strip", crowd, south, {"plan_only": [{"what": "strip", "layer": "L1", "between": "E2-E3", "pos": [19.675, 21.3], "tracks": 1,
                                                      "plan_only": 1, "room": 1, "nets": ["S7"]}]}),
            ("site", nc, {"via": {"site": [1, 4]}, "layer": None, "nodes": None},
             {"plan_only": [{"ball": "D3", "what": "via site", "site": [1, 4], "pos": [19.025, 20.975], "net": "GND"}]})):
        rc, D, _ = run(write(os.path.join(root, "plan_" + name), dd, fan='[bga.U1]\nunconnected = "low"\n', assignment=planned(d3)))
        expect("issue 153 plan-only ball %s" % name, (rc, fails(D), D["balls_by_kind"].get("low")), (1 if want else 0, want, 1))
    # issue 158: a step north (or west) is counted on the strip it crosses, not on the one a step further south (east)
    pair = replace(nc, "S15", "L1", [])
    pair["nets"][1, 4] = None
    north = {"via": None, "layer": "L1", "nodes": [[2, 4], [2, 3], [2, 2], [2, 1], [2, 0]]}
    rc, D, _ = run(write(os.path.join(root, "plan_north"), pair, fan='[bga.U1]\nunconnected = "low"\n',
                         assignment={"tool": "planning.fanout.assign", "bga": {"U1": {"balls": {"D3": south, "E2": north}}}}))
    expect("issue 158 plan-only balls north and south through one cell", (rc, fails(D), D["balls_by_kind"].get("low")), (0, {}, 2))
    return "issue 153: ties within reach 0 / 1 / 2, own_via, per_via, reserve, via_only, plan-only balls against the board; " \
           "issue 158: a plan-only ball's step north counted on the strip it crosses"


REFERENCE = """[bga.U1]
[reference.U1]
boards = ["R1"]
edge_vias = [0, 1]
track_gap = 0.102
[reference.U1.rings]
"1" = 16
[reference.U1.planes.GND]
vias = 10
pieces = 1
"""


def issue161(root, base, expect):
    """Issue 161: the numbers listed beside a reference board's, on the positive board, by hand: no via on the
    outermost row of sites (i or j 0 or 5), none of ring 1's 16 slots blocked; straight from the pad on L1 ring 1 16 /
    16, ring 2 1 / 3 (S12; CK_P and CK_N go down a via), ring 3 0 / 1 (S7); GND's two balls two pieces of one ball,
    VA's three two pieces (B4 and C4 on their shared via; D4 alone, no tie drawn on this board); the least gap between
    a signal track and another net's, one layer: CK_P to CK_N on L3, 0.18 - 0.09 = 0.09. The reference ([reference.U1],
    one board): 0 vias against 0 .. 1 (not far), ring 1 16 against 16, GND 2 vias against 10 (far: outside the range
    by 8), 2 pieces against 1 (outside by 1, not more than 2: not far), 0.09 against 0.102 (within 20 %)."""
    rc, D, text = run(write(os.path.join(root, "ref161"), base, fan=REFERENCE))
    X = D["practice"]
    expect("issue 161 numbers", (rc, X["edge_vias"], X["ring1_slots"], X["ring1_blocked"], X["rings"],
                                 {n: (p["balls"], p["vias"], p["pieces"], p["largest"]) for n, p in X["planes"].items()}, X["track_gap"]),
           (0, 0, 16, 0, {"1": [16, 16], "2": [1, 3], "3": [0, 1]}, {"GND": (2, 2, 2, 1), "VA": (3, 2, 2, 2)}, 0.09))
    R = D["reference"]
    expect("issue 161 reference", [(r["what"], r["ours"], r["far"]) for r in R["rows"]] + [R["far"]],
           [("最外一排过孔位上的过孔", 0, False), ("第 1 圈从焊盘层直出的信号球", 16, False), ("GND 过孔", 2, True),
            ("GND 焊盘层上的块数", 2, False), ("信号线到线的最小间距", 0.09, False), 1])
    if "和参考板对照（R1" not in text or "≠ GND 过孔" not in text:
        expect("issue 161 report", text[-1500:], "the comparison lines")
    return "issue 161: numbers beside a reference board (%d of %d rows far), signal tracks at the clearance %.0f %%" % (
        R["far"], len(R["rows"]), 100 * X["at_min"])


def issue173(root, base, expect):
    """Issue 173, the item `plan` on the board of issue153's plan-only balls (S12's ball D3 without a net, nothing of
    it on the board; unconnected = "low"):
      via   D3 planned with a via at site (2, 4) (-0.325, 0.975): nothing within the rules (the GND dog-bone of D2
            0.34 from its hole, the stubs of E2 / E3 0.46 from its centre): passes. A GND track on L6 from D2's via
            at site (1, 4) east to (-0.45, 0.975): its end 0.125 from the planned via's centre, the via's pad
            0.125 - 0.045 - 0.15 = -0.07 from it, its hole 0.005 (hole to copper 0.2): plan (via, L6).
      path  D3 planned south on L1 through E2-E3 (pass of issue153): passes; the same GND track on L1 instead: its
            end 0.125 from the planned path's corner at site (2, 4), 0.125 - 0.045 - 0.045 = 0.035 from a track of
            the narrow width on the path's centre line (clearance 0.09): plan (path, L1). It crosses the strip D2-E2
            alone (room 1): no capacity failure."""
    fails = lambda D: {k: v for k, v in D["fail"].items() if v}
    nc = replace(base, "S12", "L1", [])
    nc["nets"][2, 3] = None
    planned = lambda d3: {"tool": "planning.fanout.assign", "bga": {"U1": {"balls": {"D3": d3}}}}
    via = {"via": {"site": [2, 4]}, "layer": None, "nodes": None}
    south = {"via": None, "layer": "L1", "nodes": [[2, 4], [2, 5]]}
    strap = lambda L: dict(nc, tracks=nc["tracks"] + [("GND", L, [site(1, 4), (-0.45, 0.975)])])
    got = []
    for name, dd, d3, want in (
            ("via_pass", nc, via, {}),
            ("via", strap("L6"), via, {"plan": [{"ball": "D3", "what": "via", "site": [2, 4], "pos": [19.675, 20.975], "net": "GND",
                                                "layer": "L6", "gap": -0.07, "hole_gap": 0.005}]}),
            ("path_pass", nc, south, {}),
            ("path", strap("L1"), south, {"plan": [{"ball": "D3", "what": "path", "layer": "L1", "pos": [19.8375, 20.8125], "net": "GND",
                                                   "by": "track", "gap": 0.035}]})):
        rc, D, text = run(write(os.path.join(root, "i173_" + name), dd, fan='[bga.U1]\nunconnected = "low"\n', assignment=planned(d3)))
        expect("issue 173 plan %s" % name, (rc, fails(D)), (1 if want else 0, want))
        if want and check.TITLE["plan"] not in text:
            expect("issue 173 plan %s: the report names it" % name, False, True)
        got.append("%s %s" % (name, "fails plan" if (D["fail"].get("plan")) else "passes"))
    return "issue 173: the plan-only balls' plan on the board (%s)" % ", ".join(got)


def issue167(root, base, expect):
    """Issue 167 (#68 of the RK3568 board: two ground ties crossing in one empty via site): two GND tracks on L1 that
    cross at (2.15, 2.15) (an X of two diagonals, 90 degrees), and two that meet at (2.2, 2.4) outside every pad and
    via at 45 degrees, both in the rule area clear of the fan-out: one corner failure each (the crossing's angle the
    smaller one between the two). A tie and a dog-bone meeting inside a pad (issue 153's cases) and a shared via's
    dog-bones at its centre (the positive) pass."""
    out = []
    for name, extra, want in (
            ("cross", [("GND", "L1", [(1.95, 1.95), (2.35, 2.35)]), ("GND", "L1", [(2.35, 1.95), (1.95, 2.35)])],
             [{"net": "GND", "layer": "L1", "pos": [22.15, 22.15], "angle": 90.0, "crossing": True}]),
            ("sharp", [("GND", "L1", [(1.8, 2.4), (2.2, 2.4)]), ("GND", "L1", [(2.2, 2.4), (1.9, 2.1)])],
             [{"net": "GND", "layer": "L1", "pos": [22.2, 22.4], "angle": 45.0, "crossing": False}])):
        dd = dict(base, tracks=base["tracks"] + extra)
        rc, D, text = run(write(os.path.join(root, "corner_" + name), dd))
        F = {k: v for k, v in D["fail"].items() if v}
        expect("issue 167 %s" % name, (rc, F), (1, {"corner": want}))
        if check.TITLE["corner"] not in text:
            expect("issue 167 %s report" % name, text[-800:], "the corner line")
        out.append("%s %g°" % (name, want[0]["angle"]))
    return "issue 167: same-net tracks crossing / meeting sharply outside pads and vias fail (%s)" % ", ".join(out)


def run(folder):
    """The check as a command: (exit code, its --json, its text)."""
    js = os.path.join(folder, "fanout_check.json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = check.main([folder, "--json", js])
    return rc, (json.load(open(js, encoding="utf-8"))["bga"]["U1"] if os.path.isfile(js) else None), buf.getvalue()


def main():
    root = tempfile.mkdtemp(prefix="fanout_check_")
    bad, said = [], []

    def expect(what, got, want):
        if got != want:
            bad.append("%s: %r, expected %r" % (what, got, want))
    try:
        base = design()
        # ---- the positive
        d = write(os.path.join(root, "pass"), base)
        rc, D, text = run(d)
        F = {k: v for k, v in D["fail"].items() if v}
        expect("positive: exit, failures", (rc, D["failures"], F), (0, 0, {}))
        expect("positive: balls", D["balls_by_kind"], {"signal": 20, "track": 0, "plane": 5, "nc": 0})
        expect("positive: out, per layer", (D["balls_out"], D["movers"], D["by_layer"]), (20, 20, {"L1": 17, "L3": 2, "L4": 1, "L6": 0}))
        expect("positive: vias", (D["vias"], D["vias_on_sites"], D["off_site"]), (7, 7, []))
        expect("positive: shared via", D["shared"], [{"pos": [20.975, 19.675], "net": "VA", "balls": ["B4", "C4"]}])
        expect("positive: rule area, pairs", (D["rule_area"], D["rect"], D["pairs"]), ("BGA_MCU", [17.4, 17.4, 22.6, 22.6], ["CK"]))
        expect("positive: pair exits", [(D["balls"][n]["layers"], D["balls"][n]["sides"]) for n in ("B2", "C2")], [(["L3"], ["W"])] * 2)
        expect("positive: strips used, full", (D["strips_used"], D["strips_full"]), ({"L1": 1, "L3": 2, "L4": 2}, 1))
        expect("positive: S7 north on L4", (D["balls"]["C3"]["layers"], D["balls"]["C3"]["sides"]), (["L4"], ["N"]))
        for s in ("扇出成立", "VA：B4 + C4 共用（20.9750, 19.6750）", "L1 17，L3 2，L4 1，L6 0"):
            if s not in text:
                bad.append("positive report: no %r" % s)
        said.append("positive passes (20 / 20 out: L1 17, L3 2, L4 1; 7 vias; shared VA B4 + C4 at (20.975, 19.675))")

        # ---- the five negatives, each failing on its own item alone
        crowd = dict(base, vias=[v for v in base["vias"] if v[0] != "S7"])          # S7 without its via, on L1
        crowd = replace(crowd, "S7", "L4", [])
        crowd = replace(crowd, "S7", "L1", [("S7", "L1", [ball(2, 2), (-0.415, 0.415), (-0.415, 3.0)])])
        crowd = replace(crowd, "S12", "L1", [("S12", "L1", [ball(2, 3), (-0.235, 0.885), (-0.235, 3.0)])])
        cases = [
            ("no_exit", replace(base, "S12", "L1", [("S12", "L1", [ball(2, 3), (-0.325, 0.975), (-0.325, 2.0)])]),
             [{"ball": "D3", "net": "S12", "pos": [20.0, 20.65]}]),
            ("capacity", crowd,
             [{"layer": "L1", "between": "E2-E3", "pos": [19.675, 21.3], "tracks": 2, "room": 1, "obstacles": 2, "nets": ["S12", "S7"]}]),
            ("pair", replace(base, "CK_N", "L3", [("CK_N", "L4", [site(1, 3), (-1.3, 0.0), (-3.0, 0.0)])]),
             [{"pair": "CK", "balls": [["B2"], ["C2"]], "layers": [["L3"], ["L4"]], "sides": [["W"], ["W"]]}]),
            ("no_via", dict(base, vias=[v for v in base["vias"] if v[1] != site(4, 4)]),
             [{"ball": "D4", "net": "VA", "pos": [20.65, 20.65]}]),
            ("hole_track", replace(base, "S7", "L4", [("S7", "L4", [site(3, 2), (0.025, -0.625), (0.025, -3.0)])]),
             [{"via": [20.325, 19.025], "net": "GND", "hole": 0.15, "track_net": "S7", "layer": "L4", "gap": 0.18, "need": 0.2}]),
        ]
        for kind, dd, want in cases:
            rc, D, text = run(write(os.path.join(root, kind), dd))
            F = {k: v for k, v in D["fail"].items() if v}
            expect("%s: exit and failures" % kind, (rc, F), (1, {kind: want}))
            if check.TITLE[kind] not in text or "不成立，1 处" not in text:
                bad.append("%s: the report does not name it" % kind)
            if kind == "no_exit":
                expect("no_exit: out", (D["balls_out"], D["by_layer"]["L1"]), (19, 16))
            if kind == "no_via":
                expect("no_via: vias", D["vias"], 6)
        said.append("5 negatives fail on their own item alone (no_exit, capacity 2 > 1, pair L3 / L4, no_via, hole_track 0.18 < 0.2)")
        # issue 310: an assignment made from a saved stage fails by itself, and the last lines say whether anything else does
        rec = {"from": "level3", "saved": "2026-12-22 10:00:00", "version": "0123456789", "differs": ["caps.rounds: 8 -> 3"], "chain": []}
        for name, dd, n, said_ in (("resumed", base, 1, "不成立，1 处（续跑的结果，此外没有别的问题）"),
                                   ("resumed_more", cases[0][1], 2, "不成立，2 处（续跑的结果，另有 1 处）")):
            d = write(os.path.join(root, name), dd, assignment={"bga": {"U1": {"resumed": rec}}})
            rc, D, text = run(d)
            expect("%s: exit, failures, item" % name, (rc, D["failures"], D["fail"].get("resumed")), (1, n, [rec]))
            for s in (said_, check.TITLE["resumed"], "changed since: caps.rounds: 8 -> 3"):
                if s not in text:
                    bad.append("%s: the report has no %r" % (name, s))
        # the pair by sides
        dd = replace(base, "CK_N", "L3", [("CK_N", "L3", [site(1, 3), (-1.3, 0.65), (-1.3, 3.0)])])
        rc, D, _ = run(write(os.path.join(root, "pair_side"), dd))
        F = {k: v for k, v in D["fail"].items() if v}
        expect("pair by sides", (rc, F), (1, {"pair": [{"pair": "CK", "balls": [["B2"], ["C2"]], "layers": [["L3"], ["L3"]],
                                                         "sides": [["W"], ["S"]]}]}))
        # issue 160: CK_N straight west as before issue 160 (its end 0.65 from CK_P's), and a piece of S9 on L3 between
        # the two ends: one pair failure with three reasons
        dd = replace(base, "CK_N", "L3", [("CK_N", "L3", [site(1, 3), (-1.3, 0.0), (-3.0, 0.0)]), ("S9", "L3", [(-2.0, -0.3), (-3.2, -0.3)])])
        rc, D, text = run(write(os.path.join(root, "pair_apart"), dd))
        F = {k: v for k, v in D["fail"].items() if v}
        expect("pair apart (issue 160)", (rc, list(F), [f["why"] for f in F.get("pair", [])]),
               (1, ["pair"], [["track ends 0.6500 apart, the pair's pitch 0.1800", "between its two ends: S9",
                               "its two tracks are not together at their ends"]]))
        expect("pair apart: its numbers", [(e["pair"], e["pitch"], e["between"], e["uncoupled"]) for e in D["pair_ends"]], [("CK", 0.65, ["S9"], None)])
        expect("positive: the pair beside each other (issue 160)", [(e["pitch"], e["between"]) for e in run(d)[1]["pair_ends"]], [(0.18, [])])
        said.append("issue 160: the pair's ends 0.18 apart pass, 0.65 apart with S9 between fail on the pair item")

        # ---- values from the data: the rule file's hole to copper; a BGA without a rule area
        rc, D, _ = run(write(os.path.join(root, "hole021"), base, hole_clr=0.21))
        F = {k: v for k, v in D["fail"].items() if v}
        expect("hole to copper 0.21 from the rule file", (rc, F), (1, {"hole_track": [
            {"via": [20.325, 19.025], "net": "GND", "hole": 0.15, "track_net": "S7", "layer": "L4", "gap": 0.205, "need": 0.21}]}))
        rc, D, text = run(write(os.path.join(root, "noarea"), base, area=False))
        expect("no rule area: exit 2 naming U1", (rc, D is None, "U1: no rule area" in text), (2, True, True))
        said.append(issue153(root, bad, expect))
        said.append(issue161(root, base, expect))
        said.append(issue167(root, base, expect))
        said.append(issue173(root, base, expect))

        # ---- escape_check on the BGA says the capacity is not judged there
        r = heavy.kicad_py("Tools.KiCadDesignTools.placement.escape_check", d, os.path.join(d, "bench.kicad_pcb"), "--ref", "U1",
                           "--window", "15", "15", "25", "25", "--layers", "L1", "L3", "L4", "L6")
        out = heavy.decode(r.stdout or b"")
        if "容量不在此判" not in out:
            bad.append("escape_check on the BGA: no note (exit %s)\n%s" % (r.returncode, out[-800:]))

        # ---- the driver's route step runs it when the board folder has a fan.toml (dry run, nothing started)
        from Tools.KiCadDesignTools import build
        from Tools.KiCadDesignTools.core import config
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            build.Build(config.load(d), os.path.join(root, "out"), dry=True).fanout_check(os.path.join(root, "out"), "x.kicad_pcb")
        if "planning.fanout.check" not in buf.getvalue() or "fanout_check.json" not in buf.getvalue():
            bad.append("driver: the route step does not run the check\n%s" % buf.getvalue())
        nofan = os.path.join(root, "nofan")
        shutil.copytree(d, nofan)
        os.remove(os.path.join(nofan, "fan.toml"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = build.Build(config.load(nofan), os.path.join(root, "out"), dry=True).fanout_check(os.path.join(root, "out"), "x.kicad_pcb")
        expect("driver without fan.toml", (rc, "no fan.toml" in buf.getvalue()), ("-", True))
        said.append("hole to copper read from the rule file; no rule area exits 2; escape_check notes 容量不在此判; route step runs it")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(("FAIL fanout_check: " if bad else "OK fanout_check: ") + "; ".join(said))
    for b in bad:
        print("    " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
