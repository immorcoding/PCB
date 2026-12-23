"""Regression benchmark for planning/fanout (the assignment step of the BGA fan-out, issue 74).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout.check [--full]

Everything is judged from outside: data files in, the product fan_assign.json, the report and the exit code out. The
solves run in the system Python (scipy) through core.heavy, one at a time. Nothing is written into the repository.

1. A synthetic 8 x 8 array, small enough to solve by hand (written to a temp folder from the map below).
   Pitch 0.65, pad 0.30, track / clearance 0.09, via 0.30 / 0.15, hole to copper 0.2: a strip between two pads or
   two vias takes 1 track, with one of them missing 2, with both missing 3. Four layers, signal layers L1 (the pads)
   and L4. Tracks may leave by the north side only.

            1    2    3    4    5    6    7    8
        A   A1   A2   A3   .    A5   A6   A7   A8       signals, pinned to L1
        B   D0   D1   D3   D2   D4   D5   D7   D6       signals, pinned to L1; with DM the group "byte"
        C   .    .    DM   CK_P CK_N .    .    .        DM a signal; CK_P / CK_N a pair, the group "clk"
        D   .    .    .    .    .    .    .    .        an empty row: a power channel
        E   .    .    VA   VA   VA   .    .    .        supply VA
        F   .    .    VB   VB   VB   .    .    .        supply VB
        G   .    .    .    .    .    .    .    .        an empty row: a power channel
        H   GND  .    .    .    .    .    .    GND

   By hand. Via sites are named (i, j): the cell centre between columns i, i+1 (1-based) and rows j, j+1 (A = 1), so
   (3, 1) lies between A3, A4, B3, B4; (i, 0) is outside the north side.
   - Row A leaves L1 straight to the north, no strip used. Every other L1 track has to cross the fence of row A:
     the strips at i = 1 .. 7 take 1, 1, 2, 2, 1, 1, 1 tracks (A4 is missing), 9 in all.
   - Row B is pinned to L1: 8 tracks. B1 can only use strip 1, so B2 takes 2 and B3 takes 3; B8 can only use strip 7,
     so B7 takes 6, B6 takes 5, B5 takes 4. One place is left, in strip 3 or 4 (B4 takes the other).
   - Three more signals want out: DM, CK_P, CK_N. A via costs more than any detour, so the one place on L1 is used,
     and the pair cannot use it (both or none, on one layer): DM leaves on L1, the pair takes two vias to L4.
   - The shortest L1 solution is unique: DM straight up through (3, 2), (3, 1), (3, 0), sharing strip 3 with B3, and
     B4 in strip 4 with B5 (any other way costs a third step for somebody).
   - Row D is a power channel: the pair's vias go to the row of sites above row C. CK_P could take (3, 2) or (4, 2),
     CK_N (4, 2) or (5, 2); (3, 2) is where DM's track runs, so CK_P is at (4, 2) = its NE corner and CK_N at
     (5, 2) = its NE corner.
   - The group "clk" has its target outside the north side above column 7; on L4 nothing is in the way (no vias in
     rows A and B), the strip there takes 3 tracks, so both stubs end at that lattice point, 0.18 mm apart, CK_P
     west of CK_N (their vias stand that way round and the paths do not cross).
   - Supplies: rows D and G are channels, so E3, E4, E5 (VA) and F3, F4, F5 (VB) can only use the four sites between
     rows E and F, (2, 5) .. (5, 5): six balls, four sites. Without sharing two balls get no via. With two balls per
     via each net needs two sites: one shared, one single, and all four sites are used (VA at (3, 5) + (5, 5) and VB
     at (2, 5) + (4, 5), or the mirror image). H1 and H8 take a site outside the south side.
   - Totals: 18 signal balls out (L1 16, L4 2), 8 vias (2 signal, 4 supply, 2 ground), 2 shared vias.
   - Group "byte", clockwise along the north side: D0 D1 D3 DM D2 D4 D5 D7 D6 (D3 and DM share strip 3, D3 on the
     west; D2 and D4 share strip 4). Against the far end's D0 D1 D2 D3 DM D4 D5 D6 D7 that is 3 inversions (D3-D2,
     DM-D2, D7-D6). D0 .. D7 may swap: B3 takes D2, B4 takes D3, B7 takes D6, B8 takes D7; DM stays, 1 inversion
     is left (DM before D3).
   Variants: without the two channels no via is shared; with them never a via on the channels' sites; DM pinned to
   L4 and H1's via pinned to its SE corner are obeyed; the pair is the one of board.toml [[pairs.group]] (a fan.toml
   that declares pairs itself is refused, exit 2); the count comes first (the product names both solves and which
   one it kept); two flows on one layer laid out together (product.embed: two tracks that cross change tails when
   both may leave by the other's side, else the crossing is listed); sharing switched off leaves two supply balls without a via
   (exit 1, listed); a ground block round H1's SE site puts its via there and lists H8 (no site in the block); VB
   declared as a supply that leaves as tracks on L4 gives each of its balls a via and a track (21 out, L4 5); a
   channel drawn through supply balls is refused (exit 2); two runs give the same file; five wrong products (a via
   on a channel, a split pair, a strip over capacity, an ignored pin, an unlisted shared via) fail the product check;
   the far end given as a second BGA (peer) instead of a written order; issue 160: the pair CK leaves as one unit
   (its two tracks meet at the node (4, 1), which both vias feed: no step alone; the stubs as above); other
   rule values through the geometry's
   rule values (0.8 mm pitch with the values outside a rule area: 3 / 2 / 0 tracks between vias; a 0.6 / 0.3 via:
   3 / 1 / 0), their expected numbers worked out beside each case below; issue 130: the values of the BGA's own
   rule area when the geometry gives values per area (two areas with different values, the BGA in one of them),
   fan.toml's `width` / `clearance` / `via_size` of earlier versions refused with a pointer to place.toml
   [rule_areas], `wide` outside the area's width range refused.

2. The real RK3568 package (fixture bga065_636ball_6layer/: bga_dump's geometry of the survey board and its nets,
   cut down to the keys the tool reads): the survey's four cases, count only (--capacity), must give
   341 / 342 / 342 / 342 balls out of 342. The default run is the quick tier: the four stored products
   (expect_*.json, written by a full run, not by hand) pass the product check against the problem and hold those
   numbers, and a run cut off after 3 seconds still writes a product that passes its check and lists the balls
   left (exit 1). --full (or FANOUT_FULL=1) solves the four cases again (about 3 minutes: 63 / 48 / 35 / 27 s on
   2026-12-01) and compares the numbers; --full --store also rewrites the stored products.
   Case 1 is not the survey's number: the survey's run of that case ended at its time limit with 341 found (U19
   left) and a bound of 342, "not proven". This tool finds 342 with one via per ball and proves it; the survey
   probe's own model, with the choices of that product fixed, also says 342 (docs/tools.md K63). The benchmark holds
   exactly 342 for every case (issue 75; until then case 1 accepted 341 .. 342).
   Since issue 75 the pairs are declared in board.toml [[pairs.group]] only: cases 1 - 3 (no pairs) are the fixture
   bga065_636ball_6layer/, case 4 the fixture bga065_636ball_6layer_pairs/ (the same geometry file, its board.toml
   with the 49 pairs; the 98 balls carry the nets <base>_P / <base>_N).

3. Issue 153 (planes.py has the cases and the enumeration): fourteen small arrays (at most 5 x 4) solved by the
   assignment step and by an exhaustive enumeration written in planes.py, compared by balls out, balls on ties, balls
   reached by nothing, extra balls on shared vias, soft channel sites used and vias per plane net; beside the
   comparison, by hand: a tie takes its strip (no track through it), reach 0 / 1 / 2 give 5 / 4 / 3 balls out on a
   chain whose sites are mostly reserved (K94), ratio 1 there is short by 2 (exit 1, listed), per_via 2 / 1 share or
   list, a soft channel used once and not at all, a reserved rectangle that gets its net's via, a via-only ball out
   with its via, a low-priority ball counted (plan) or not (skip). Must fail: a tie the assignment chose next to another
   net's via (tests/fanout_geom's 5 x 5 assignment) is a `tie` finding of the geometry step. The RK3568 package with
   GND under own_via 139 (issue 267: was ratio 1.5, 208 / 1.5 = 138.67 no whole number; 139 the old ceil), per_via 4,
   reach 1 and every other supply one via per ball (fan_plane.toml, stored product
   expect_plane.json, solved with the costs, 300 s per solve; --full solves it again, --full --store rewrites it): all
   342 signal balls out, at least 140 GND vias (the issue's ceil(209 / 1.5); this fixture has 208 GND balls, its TVSS
   ball is a signal here, so the tool asks for 139), every GND ball without a dog-bone one tie from one with; the
   per-ring numbers are printed after the OK line beside the LP4X board's ground balls per ring (not asserted). The
   stored solve (2026-12-04, 83 s, proven optimal): 208 GND vias, no ball on a tie: with nothing else on the package
   one via per ball lets every signal out, and a ball on a tie costs more than anything it could save (K97).

4. Issue 156, low-priority balls in two levels (planes.TWO, planes.two_level; and planes.unused, `unused` of 2026-12-08: t_room
   with two of its balls without a net left out, 4 low-priority balls, the high-priority balls unchanged, two refusals): four small arrays with balls without a net,
   each solved with unconnected = "low" and without it. The high-priority balls' via sites and layers are the same in both
   runs (the first level is the run without low-priority balls), the run without them equals the enumeration's best for the
   high-priority balls, and the low-priority balls out equal the enumeration's maximum for the very high-priority level the solver chose
   (planes.enumerate_two_level: the maximum flow of high-priority balls and low-priority balls with those vias and ties, less the
   high-priority balls; every high-priority ball is out in these cases), the bound proven, the low-priority balls left listed: t_none 5 + 0 / 1,
   t_room 7 + 3 / 6, t_gnd 5 + (1 .. 3) / 5 (the high-priority level's two GND vias, equally good for the high-priority balls, decide it;
   the solver's choice gives 3), t_tie 4 + 0 / 2. The 636-ball package as in fan_plane.toml, every signal ball whose
   net does not name DDR without a net (geo_plan.json, written by plan_folder: 87 high-priority signal balls, 255
   low-priority balls; fan_plan.toml; stored product expect_plan.json, --full solves it again in two levels, --full --store
   rewrites it): all 87 high-priority balls out, the low-priority balls out, their bound and whether it is proven printed. The stored
   solve (2026-12-04, 507 s in all): the high-priority level's solve with the costs at its 300 s limit, all 87 out (the count
   proven); the low-priority balls 228 / 255, bound 228 proven, in 198 s; the 27 left are listed in the product.

5. Issue 161 (issue161 below): a 5 x 2 array whose two ground balls of row A stand between the four north slots of
   row B's five signals, solved without the outward site (outward = false: 2 of row B on L1, 3 down a via, 3 vias on
   the outermost row, none avoidable) and with it (the ground vias one pitch north, corner N; 4 on L1, 1 via). Since
   issue 161 the enumeration of planes.py counts [cost] edge_site 300 per via on the outermost row of sites (any
   net) as the solver does; d_used / d_unused changed by it: VB's two balls of the south row now take their one site
   off the rim, beside the soft channel (10 each), so the channel holds 3 / 2 vias instead of 1 / 0. The stored
   products (expect_*.json) are checked against the problem as before (the outward sites are new choices they do
   not use); --full solves them again with issue 161's model.

6. Issue 164: case 4 (49 pairs, count only) stored again with its pairs: at least PAIRS_UNIT (42) as units, every other
   pair with a reason of PAIR_REASONS (no "cross"): 2026-12-04 DDR3_DQS2, DDR3_DQS3, EDP_TX_D2 "ball" (F7, F8, J23),
   EDP_TX_D0, EDP_TX_D1, MULTI_PHY1_REFCLK, PCIE20_REFCLK "far" (docs/tools.md K116, K117).

7. Issue 167 (planes.mesh, planes.least): a 4 x 4 GND block (ratio 4, per_via 1, reach 1, mesh) inside a ring of 20
   signals that leave straight from their pads: [cost] plane_via 0 gives every GND ball its own via (16), 30 (above
   tied 20) the 4 vias ratio asks for, the 12 other balls one tie from a ball with a via (some of them diagonal, through
   an empty via site, never two in one site), the assignment's pieces 4, one piece of 16 once the geometry step's mesh
   pass has drawn the rest; the low-priority second solve: S1 - S2 / S3 . . (L1 / L4) where the count alone took a via
   to L4 and `layer = {}` takes the pad, and S1 S2 S3 / S4 - S5 (L1 / L4 / L6) where the count alone took L6 and
   `layer = {L6 = 1}` takes L4; the high-priority balls as without the key.

8. Issue 169 (planes.tie_gain, planes.ring): MESH_ROWS with plane_via 30 and tie_gain 1: every tie that can be drawn
   is chosen, 33 (24 orthogonal, 9 diagonal), one piece in the assignment (12 ties, 4 pieces without); GAIN_ROWS (SX in
   the block, out across it): 27 ties (8 diagonal) at tie_gain 0.05 and 1, every signal on the layer it had without
   tie_gain (SX's side is one of two as far, either may come out); RING_ROWS: the low-priority balls B3 (ring 2) and C3
   (ring 3) and one free slot, ring = [1, 10] keeps B3 off a via, [1, 1, 10] C3.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass. Issue 153's per-ring table follows.
"""
import collections, json, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry, product
from Tools.KiCadDesignTools.tests.fanout import planes

HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, "bga065_636ball_6layer")
RKP = os.path.join(HERE, "bga065_636ball_6layer_pairs")
# the survey's four cases: (board folder, fan file, stored product)
CASES = {1: (RK, "fan_1.toml", "expect_1.json"), 2: (RK, "fan_2.toml", "expect_2.json"), 3: (RK, "fan_3.toml", "expect_3.json"),
         4: (RKP, "fan.toml", "expect.json")}

MAP = """
A   A1   A2   A3   .    A5   A6   A7   A8
B   D0   D1   D3   D2   D4   D5   D7   D6
C   .    .    DM   CK_P CK_N .    .    .
D   .    .    .    .    .    .    .    .
E   .    .    VA   VA   VA   .    .    .
F   .    .    VB   VB   VB   .    .    .
G   .    .    .    .    .    .    .    .
H   GND  .    .    .    .    .    .    GND
"""
BOARD = """
[board]
name = "syn8"
[layers]
roles = ["signal", "ground", "power", "signal"]
[power]
ground = "GND"
nets = ["VA", "VB"]
[[pairs.group]]
name = "clk"
bases = ["CK"]
skew = 0.1
"""
FAN = """
geo = "geo.json"
[solve]
time = 60
prove = "all"
[bga.U1]
sides = ["N"]
%(channels)s
[[group]]
name = "byte"
bga = "U1"
nets = ["D[0-7]", "DM"]
%(order)s
swap = ["D[0-7]"]
[[group]]
name = "clk"
bga = "U1"
nets = ["CK_?"]
target = [%(tx).4f, %(ty).4f]
[[pin]]
bga = "U1"
nets = ["A?", "D[0-7]"]
layer = "L1"
%(pins)s
"""
CHANNELS = """
[[bga.U1.channel]]
from = "D1"
to = "D8"
[[bga.U1.channel]]
from = "G1"
to = "G8"
"""
PINS = """
[[pin]]
bga = "U1"
balls = ["C3"]
layer = "L4"
[[pin]]
bga = "U1"
balls = ["H1"]
site = "SE"
"""


ORDER = ["D0", "D1", "D2", "D3", "DM", "D4", "D5", "D6", "D7"]


def folder(root, name, channels=CHANNELS, pins="", pitch=0.65, pad=0.30, rules=None, far=False, board=BOARD, fan_extra=""):
    """rules: the geometry's rule values over the profile's one set (issue 130: the in-area values are the rule
    area's, never fan.toml's); with area_values, two rule areas: NEAR round U1, FAR beside it. fan_extra: text put
    into [bga.U1] of fan.toml."""
    d = os.path.join(root, name)
    os.makedirs(d)
    pads = []
    for r, line in enumerate(MAP.strip().splitlines()):
        cells = line.split()
        for c, net in enumerate(cells[1:]):
            if net != ".":
                pads.append({"ref": "U1", "num": "%s%d" % (cells[0], c + 1), "net": net, "layers": ["L1"], "r": pad / 2,
                             "pos": [round(20 + (c - 3.5) * pitch, 4), round(30 + (r - 3.5) * pitch, 4)]})
    order = "order = %s" % json.dumps(ORDER)
    if far:                              # the far end: U2 north of U1, the nine nets in a row facing it, west to east
        for c, net in enumerate(["GND"] + ["."] * 7 + ["GND"]):
            if net != ".":
                pads.append({"ref": "U2", "num": "A%d" % (c + 1), "net": net, "layers": ["L1"], "r": pad / 2, "pos": [20 + c * pitch, 10.0]})
        for c, net in enumerate(ORDER):
            pads.append({"ref": "U2", "num": "B%d" % (c + 1), "net": net, "layers": ["L1"], "r": pad / 2, "pos": [20 + c * pitch, 10.0 + pitch]})
        order = 'peer = "U2"'
        channels = channels + '[bga.U2]\nsides = ["S"]\n'
    R = {"w_area": 0.09, "clr_area": 0.09, "via_area": [0.30, 0.15], "hole_clr": 0.2}
    R.update(rules or {})
    R = {k: v for k, v in R.items() if v is not None}
    geo = {"pads": pads, "rules": R}
    if "area_values" in R:
        h = round(5 * pitch, 4)
        geo["areas"] = {"FAR": {"rect": [0.0, 0.0, 5.0, 5.0]}, "NEAR": {"rect": [20 - h, 30 - h, 20 + h, 30 + h]}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(board)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(FAN % {
        "channels": fan_extra + channels, "pins": pins, "tx": 2.5 * pitch, "ty": -4.5 * pitch, "order": order})
    return d


def site(i, j):
    """The docstring's 1-based (i, j) -> the product's site [i, j]."""
    return [i, j]


def synthetic(root, bad):
    def expect(what, got, want):
        if got != want:
            bad.append("8x8 %s: %r, by hand %r" % (what, got, want))

    d = folder(root, "base")
    code, prod, problems = assign.run(d, quiet=True)
    D = prod["bga"]["U1"]
    B = D["balls"]
    expect("exit code", code, 0)
    expect("product check", problems, [])
    T = D["totals"]
    expect("totals", [T["signal"], T["plane"], T["out"], T["left"], T["by_layer"], T["vias"], T["shared"], T["pairs"]],
           [18, 8, 18, 0, {"L1": 16, "L4": 2}, 8, 2, 1])
    expect("capacities", [D["caps"]["pad_layer"]["x"], D["caps"]["other"]["x"]], [[3, 2, 1], [3, 2, 1]])
    for n in ("A1", "A2", "A3", "A5", "A6", "A7", "A8"):
        expect("row A %s" % n, [B[n]["layer"], B[n]["via"], len(B[n]["nodes"])], ["L1", None, 1])
    # the unique shortest L1 solution: ball -> the sites its track passes
    for n, nodes in {"B1": [[1, 1], [1, 0]], "B2": [[2, 1], [2, 0]], "B3": [[3, 1], [3, 0]], "B4": [[4, 1], [4, 0]],
                     "B5": [[4, 1], [4, 0]], "B6": [[5, 1], [5, 0]], "B7": [[6, 1], [6, 0]], "B8": [[7, 1], [7, 0]],
                     "C3": [[3, 2], [3, 1], [3, 0]]}.items():
        expect("L1 path of %s" % n, [B[n]["layer"], B[n]["via"], B[n]["nodes"], B[n]["exit"]["side"]], ["L1", None, nodes, "N"])
    expect("CK_P", [B["C4"]["layer"], B["C4"]["via"]["site"], B["C4"]["via"]["corner"]], ["L4", site(4, 2), "NE"])
    expect("CK_N", [B["C5"]["layer"], B["C5"]["via"]["site"], B["C5"]["via"]["corner"]], ["L4", site(5, 2), "NE"])
    expect("clk stubs", [B["C4"]["exit"], B["C5"]["exit"]],
           [{"side": "N", "pos": [1.535, -2.925]}, {"side": "N", "pos": [1.715, -2.925]}])
    expect("clk paths end", [B["C4"]["nodes"][-1], B["C5"]["nodes"][-1]], [[6, -1], [6, -1]])
    # issue 160: the pair leaves as one unit, met at (4, 1), which both vias feed (no step alone)
    expect("clk as one unit", [D["pairs"][0][k] for k in ("unit", "layer", "side", "meet", "alone", "pitch", "between", "why")] + [T["pairs_unit"]],
           [True, "L4", "N", [4, 1], [0, 0], 0.18, [], None, 1])
    # supplies: the four sites between rows E and F, one shared via per net
    sup = sorted((v["net"], v["site"], v["balls"]) for v in D["vias"] if v["net"] in ("VA", "VB"))
    one = [("VA", [3, 5], ["E3", "E4"]), ("VA", [5, 5], ["E5"]), ("VB", [2, 5], ["F3"]), ("VB", [4, 5], ["F4", "F5"])]
    two = [("VA", [2, 5], ["E3"]), ("VA", [4, 5], ["E4", "E5"]), ("VB", [3, 5], ["F3", "F4"]), ("VB", [5, 5], ["F5"])]
    if sup not in (one, two):
        bad.append("8x8 supply vias: %r, by hand %r or its mirror image" % (sup, one))
    expect("shared vias listed", sorted((v["net"], len(v["balls"])) for v in D["shared"]), [("VA", 2), ("VB", 2)])
    expect("ground vias", [B["H1"]["via"]["site"][1], B["H8"]["via"]["site"][1]], [8, 8])
    closed = [v["site"] for v in D["vias"] if v["site"][1] in (3, 4, 6, 7)]
    expect("vias on the power channels", closed, [])
    expect("two passes (sharing only when needed)", [(p["share"], p["no_via"]) for p in D["solve"]["passes"]], [(1, 2), (2, 0)])
    g = D["groups"]["byte"]
    expect("byte order", " ".join(g["order"]), "D0 D1 D3 DM D2 D4 D5 D7 D6")
    expect("byte inversions", [g["inversions"], g["inversions_after"]], [3, 1])
    expect("byte swaps", sorted((s["ball"], s["net"], s["takes"]) for s in g["swaps"]),
           [("B3", "D3", "D2"), ("B4", "D2", "D3"), ("B7", "D7", "D6"), ("B8", "D6", "D7")])
    expect("clk order", D["groups"]["clk"]["order"], ["CK_P", "CK_N"])
    txt = open(os.path.join(d, "fan_assign.txt"), encoding="utf-8").read()
    for s in ("共用过孔（2 处", "E3 + E4", "颠倒 3 对", "B3 处的 D3 改接 D2", "换后颠倒 1 对", "没出去的球（0）"):
        if s not in txt and not (s == "E3 + E4" and "E4 + E5" in txt):
            bad.append("8x8 report: no %r" % s)
    # the count comes first (issue 75): each pass solves for the number of balls out, then with the costs, and says
    # which of the two its assignment is from; here both reach 18 and the one with the costs is kept
    S = D["solve"]
    expect("count first", (S["kept"], [(p["share"], p["count"]["out"], p["count"]["status"], p["kept"]) for p in S["passes"]]),
           ("cost", [(1, 18, 0, "cost"), (2, 18, 0, "cost")]))
    if "先数个数：出得去 18 个（已证到上界）" not in txt:
        bad.append("8x8 report: the count-first line is missing")
    # the same run again: the same file but for the wall-clock fields "seconds" / "solve_seconds" of the `levels` record
    # (issue 259: every product carries it now that the three levels are the only way); nothing else may differ
    timeless = lambda t: re.sub(rb'"(seconds|solve_seconds)": [0-9.]+', b"", t)
    first = open(os.path.join(d, "fan_assign.json"), "rb").read()
    assign.run(d, quiet=True)
    expect("second run identical", timeless(open(os.path.join(d, "fan_assign.json"), "rb").read()) == timeless(first), True)
    # a product that is wrong must fail the product check (the check is not a rubber stamp)
    P = data.load(d)
    for what, edit in (("via on a channel", lambda q: q["bga"]["U1"]["balls"]["C4"]["via"].update(site=[4, 3])),
                       ("pair split", lambda q: q["bga"]["U1"]["balls"]["C5"].update(layer="L1")),
                       ("strip over capacity", lambda q: q["bga"]["U1"]["balls"]["B2"].update(nodes=[[1, 1], [1, 0]])),
                       ("pin ignored", lambda q: q["bga"]["U1"]["balls"]["B1"].update(layer="L4")),
                       ("shared via not listed", lambda q: q["bga"]["U1"]["shared"].pop())):
        q = json.loads(first)
        edit(q)
        if not product.verify(P, q):
            bad.append("8x8 product check passes a wrong product: %s" % what)

    # without the channels nothing has to share
    code, prod, problems = assign.run(folder(root, "nochannel", channels=""), quiet=True)
    T = prod["bga"]["U1"]["totals"]
    expect("no channels", [code, problems, T["out"], T["shared"], T["vias"]], [0, [], 18, 0, 10])
    # pinned items
    code, prod, problems = assign.run(folder(root, "pins", pins=PINS), quiet=True)
    B = prod["bga"]["U1"]["balls"]
    T = prod["bga"]["U1"]["totals"]
    expect("pins", [code, problems, B["C3"]["layer"], B["C3"]["via"] is not None, B["H1"]["via"]["site"], T["by_layer"], T["vias"]],
           [0, [], "L4", True, [1, 8], {"L1": 15, "L4": 3}, 9])
    # sharing switched off: two supply balls stay without a via, listed, exit 1
    code, prod, problems = assign.run(folder(root, "never"), share="never", quiet=True)
    D = prod["bga"]["U1"]
    expect("share never", [code, problems, len(D["no_via"]), D["totals"]["shared"], D["totals"]["out"]], [1, [], 2, 0, 18])
    if not set(D["no_via"]) <= {"E3", "E4", "E5", "F3", "F4", "F5"}:
        bad.append("8x8 share never: without a via %r" % D["no_via"])
    # a block: H1's via inside the ground block (only its SE site is, 0.15 from the edge); H8 has none in it: listed
    block = '[[bga.U1.block]]\nnet = "GND"\nrect = [-2.1, 2.4, -1.8, 2.8]\nmargin = 0.1\n'
    code, prod, problems = assign.run(folder(root, "block", channels=CHANNELS + block), quiet=True)
    D = prod["bga"]["U1"]
    expect("block", [code, problems, D["balls"]["H1"]["via"]["site"], D["boundary"]], [0, [], [1, 8], ["H8"]])
    # a supply that leaves as tracks (no channels here): VB's three balls each keep a via of their own and take a
    # track on L4, which then carries 2 + 3 tracks; with the "clk" group that is two flows on one layer
    track = '[[bga.U1.track]]\nnets = ["VB"]\nlayers = ["L4"]\n'
    code, prod, problems = assign.run(folder(root, "track", channels=track), quiet=True)
    D = prod["bga"]["U1"]
    T = D["totals"]
    expect("track", [code, problems, T["track"], T["plane"], T["out"], T["by_layer"], T["vias"], T["shared"]],
           [0, [], 3, 5, 21, {"L1": 16, "L4": 5}, 10, 0])
    for n in ("F3", "F4", "F5"):
        d = D["balls"][n]
        expect("track %s" % n, [d["kind"], d["layer"], d["via"] is not None, d["exit"] and d["exit"]["side"]], ["track", "L4", True, "N"])
    # the far end as a second BGA instead of a written order: U2 stands north of U1 with the nine nets in one row
    # facing it, D0 D1 D2 D3 DM D4 D5 D6 D7 from west to east, leaving by its south side. Read counter-clockwise round
    # U2 that is the same order, so the group has the same 3 inversions and the same swaps; both BGAs in one run
    code, prod, problems = assign.run(folder(root, "peer", far=True), quiet=True)
    g = prod["bga"]["U1"]["groups"]["byte"]
    expect("far end as a BGA", [code, problems, g["wanted"], g["inversions"], g["inversions_after"], len(g["swaps"]),
                                prod["bga"]["U2"]["totals"]["out"], prod["bga"]["U1"]["totals"]["out"]],
           [0, [], ORDER, 3, 1, 4, 9, 18])
    # other rule values, by the geometry's rule values. 0.8 mm pitch, pad 0.33 with the values outside a rule area (track
    # 0.1016, clearance 0.127, via 0.45 / 0.2): between two pads 0.47 - 2 x 0.127 = 0.216, one track; between two vias
    # 0.8 - 2 x (0.225 + 0.127) = 0.096, no track (rule profile C: "short by 0.006"); one via: 0.448, two tracks. The
    # answer by hand stays the same (no L4 track passes between two vias), the stubs 0.2286 apart above column 7.
    wide = {"w_area": 0.1016, "clr_area": 0.127, "via_area": [0.45, 0.2]}
    code, prod, problems = assign.run(folder(root, "pitch080", pitch=0.8, pad=0.33, rules=wide), quiet=True)
    D = prod["bga"]["U1"]
    T = D["totals"]
    expect("0.8 mm pitch", [code, problems, D["caps"]["pad_layer"]["x"], D["caps"]["other"]["x"], T["out"], T["by_layer"], T["shared"],
                            D["balls"]["C4"]["via"]["site"], D["balls"]["C5"]["via"]["site"], D["balls"]["C3"]["nodes"],
                            D["balls"]["C4"]["exit"]["pos"], D["balls"]["C5"]["exit"]["pos"],
                            [D["rules"][k] for k in ("track", "track_max", "clearance", "via", "hole", "area")]],
           [0, [], [3, 2, 1], [3, 2, 0], 18, {"L1": 16, "L4": 2}, 2, [4, 2], [5, 2], [[3, 2], [3, 1], [3, 0]],
            [1.8857, -3.6], [2.1143, -3.6], [0.1016, 0.1016, 0.127, 0.45, 0.2, None]])
    # a big via (0.6 / 0.3) at 0.65 mm: beside one via 0.65 - 0.39 = 0.26, one track; between two none: 3, 1, 0
    code, prod, problems = assign.run(folder(root, "bigvia", rules={"via_area": [0.6, 0.3]}), quiet=True)
    D = prod["bga"]["U1"]
    expect("big via", [code, problems, D["caps"]["other"]["x"], D["totals"]["out"], D["totals"]["by_layer"]],
           [0, [], [3, 1, 0], 18, {"L1": 16, "L4": 2}])
    # issue 130: values per rule area. The array's own area NEAR has the big via (0.6 / 0.3, the case above: 3, 1, 0),
    # FAR beside it the profile's; no one set (the areas differ): U1 takes NEAR's, and `wide` within NEAR's range
    per = {"area_values": {"FAR": {"w": 0.09, "w_max": 0.09, "clr": 0.09, "via": [0.30, 0.15]},
                           "NEAR": {"w": 0.09, "w_max": 0.1016, "clr": 0.09, "via": [0.6, 0.3]}},
           "w_area": None, "clr_area": None, "via_area": None}         # no one set: the dump leaves them out
    code, prod, problems = assign.run(folder(root, "perarea", rules=per, fan_extra="wide = 0.1016\n"), quiet=True)
    D = prod["bga"]["U1"]
    expect("per area", [code, problems, D["rules"]["area"], D["rules"]["via"], D["rules"]["track_max"], D["caps"]["other"]["x"],
                        D["totals"]["out"]], [0, [], "NEAR", 0.6, 0.1016, [3, 1, 0], 18])
    # wide beyond NEAR's range, and the in-area keys of fan.toml before issue 130: refused, with the place to give them
    for what, extra, want in (("wide 0.11", "wide = 0.11\n", "0.09 to 0.1016"),
                              ("bone 0.08", "bone = 0.08\n", "below the narrowest"),
                              ("width", "width = 0.1016\n", "place.toml [rule_areas]"),
                              ("clearance", "clearance = 0.127\n", "place.toml [rule_areas]"),
                              ("via_size", "via_size = [0.4, 0.2]\n", "place.toml [rule_areas]")):
        try:
            assign.run(folder(root, "refuse_" + what.split()[0] + what[-2:].strip(), rules=per, fan_extra=extra), quiet=True)
            bad.append("8x8: fan.toml %s was accepted" % what)
        except data.FanError as e:
            if want not in str(e):
                bad.append("8x8 fan.toml %s: %s" % (what, e))
    # which tracks through one node cross (directions 0 .. 7 = N NE E SE S SW W NW): straight across each other
    # yes; two bends back to back (a knock-knee) no; a track from a via at the SW going north against west to east yes
    expect("crossing rule", [product.crossing(6, 2, 4, 0), product.crossing(6, 0, 4, 2), product.crossing(5, 0, 6, 2),
                             product.crossing(6, 2, 6, 0)], [True, False, True, False])
    # pairs come from board.toml [[pairs.group]] alone (issue 75). Without the declaration CK_P and CK_N are two
    # signals like DM: still 18 out with one of the three on L1's last place and two vias, but no pair in the product
    code, prod, problems = assign.run(folder(root, "nopair", board=BOARD.split("[[pairs.group]]")[0]), quiet=True)
    T = prod["bga"]["U1"]["totals"]
    expect("no pair declared", [code, problems, T["pairs"], T["out"], T["by_layer"]], [0, [], 0, 18, {"L1": 16, "L4": 2}])
    # a fan.toml that declares pairs itself (the two ways of issue 74) is refused and points to board.toml
    for what, kw in (("[pairs]", {"pins": '[pairs]\nsuffix = ["_P", "_N"]\n'}),
                     ("[[bga.U1.pair]]", {"channels": CHANNELS + '[[bga.U1.pair]]\nballs = ["C4", "C5"]\n'})):
        try:
            assign.run(folder(root, "pairs" + str(len(what)), **kw), quiet=True)
            bad.append("8x8: a fan.toml with %s was accepted" % what)
        except data.FanError as e:
            if "board.toml [[pairs.group]]" not in str(e):
                bad.append("8x8 %s in fan.toml: %s" % (what, e))
    # a channel through supply balls is refused
    try:
        assign.run(folder(root, "badchannel", channels='[[bga.U1.channel]]\nfrom = "E1"\nto = "E8"\n'), quiet=True)
        bad.append("8x8: a channel through supply balls was accepted")
    except data.FanError as e:
        if "E3" not in str(e):
            bad.append("8x8 bad channel: %s" % e)
    return "8x8 by hand (18 out, L1 16 / L4 2, 2 shared, channels, pins, order 3 -> 1)"


SURVEY = [341, 342, 342, 342]        # ring_capacity.md of the survey (issue 32); case 1 there: "time limit reached", bound 342
WANT = [342, 342, 342, 342]          # what the benchmark holds (case 1: the proven number, issue 75's hand-over)
# issue 164: case 4's pairs as units at least (the count of 2026-12-04 with each pair a flow of its own, a node where
# a unit crossed a single kept free of others; with the class's pairs one flow and nothing kept free: 38), and the
# reasons a pair that is no unit may have
PAIRS_UNIT = 42
PAIR_REASONS = ("left", "group", "join", "room", "far", "ball", "time")
KEEP = ("via", "layer", "nodes", "exit")


def slim(prod):
    """What the product check reads, for the stored expect_<case>.json (positions and paths as points left out)."""
    D = prod["bga"]["U1"]
    out = {"tool": prod["tool"], "version": prod["version"], "capacity": prod["capacity"], "share_mode": prod["share_mode"],
           "bga": {"U1": {"solve": {"share": D["solve"]["share"], "status": D["solve"]["status"]},
                          "totals": D["totals"], "left": D["left"], "no_via": D["no_via"],
                          "shared": [{"site": v["site"], "net": v["net"], "balls": v["balls"]} for v in D["shared"]],
                          "balls": {n: {k: (({"site": d["via"]["site"]} if d["via"] else None) if k == "via" else
                                            ({"side": d["exit"]["side"]} if d["exit"] else None) if k == "exit" else d[k])
                                        for k in KEEP} for n, d in D["balls"].items()}}}}
    if D.get("pairs"):                                       # issue 164: the pairs, units and reasons
        out["bga"]["U1"]["pairs"] = D["pairs"]
    return out


def judge(case, out, bad):
    """Every case: all 342 signal balls out. Case 1 is the one the survey did not finish (341 found at its time limit,
    bound 342); the tool proves 342 there (docs/tools.md K63), and since issue 75 the benchmark holds exactly that."""
    if out != WANT[case - 1]:
        bad.append("RK3568 case %d: %d balls out, expected %d (the survey: %d)" % (case, out, WANT[case - 1], SURVEY[case - 1]))


def rk3568(root, bad, full, store):
    outs, secs, pair_line = [], [], ""
    for k in (1, 2, 3, 4):
        folder_, fan, exp = CASES[k][0], os.path.join(CASES[k][0], CASES[k][1]), os.path.join(CASES[k][0], CASES[k][2])
        P = data.load(folder_, fan)
        if full:
            import time
            t = time.time()
            code, prod, problems = assign.run(folder_, fan=fan, out=os.path.join(root, "rk%d" % k), capacity=True, quiet=True)
            secs.append(time.time() - t)
            if code != 0 or problems:
                bad.append("RK3568 case %d: exit %d, product check %r" % (k, code, problems[:3]))
            if store:
                with open(exp, "w", encoding="utf-8", newline="\n") as f:
                    f.write(product.dumps(slim(prod)))
        else:
            prod = json.load(open(exp, encoding="utf-8"))
            problems = product.verify(P, prod)
            if problems:
                bad.append("RK3568 case %d: the stored product fails the product check: %r" % (k, problems[:3]))
            B = P.bgas["U1"]
            T = prod["bga"]["U1"]["totals"]
            high = sum(1 for n, b in B.balls.items() if b.kind == "signal" and prod["bga"]["U1"]["balls"][n]["layer"])
            if T["out"] != high:
                bad.append("RK3568 case %d: totals say %d out, the balls %d" % (k, T["out"], high))
        D = prod["bga"]["U1"]
        outs.append(D["totals"]["out"])
        judge(k, outs[-1], bad)
        if k == 1 and D["totals"]["shared"]:
            bad.append("RK3568 case 1: %d shared vias with sharing off" % D["totals"]["shared"])
        if k >= 3:
            inner = [n for n, b in P.bgas["U1"].balls.items() if b.group == "ddr3_data" and D["balls"][n]["layer"] not in ("L1", "L6")]
            if inner or sum(1 for b in P.bgas["U1"].balls.values() if b.group == "ddr3_data") != 44:
                bad.append("RK3568 case %d: DDR3 data balls not on an outer layer: %r" % (k, inner))
        if k == 4 and len(P.bgas["U1"].pairs) != 49:
            bad.append("RK3568 case 4: %d pairs, the survey 49" % len(P.bgas["U1"].pairs))
        if k == 4:                                           # issue 164: units, and a reason for every other pair
            prs = D.get("pairs", [])
            units = sum(1 for r in prs if r["unit"])
            odd = [(r["pair"], r["why"]) for r in prs if not r["unit"] and r["why"] not in PAIR_REASONS]
            if len(prs) != 49 or units < PAIRS_UNIT or odd:
                bad.append("RK3568 case 4: %d pairs, %d units (at least %d), without a reason %r" % (len(prs), units, PAIRS_UNIT, odd))
            pair_line = "case 4: %d of 49 pairs as units, the others %s" % (units, ", ".join(
                "%s %s%s" % (r["pair"], r["why"], " (%s)" % " ".join(r["for"]) if r.get("for") else "") for r in prs if not r["unit"]))
    # cut off by the time limit: the product is written all the same, passes its check, lists the balls left
    d = os.path.join(root, "cut")
    code, prod, problems = assign.run(RK, fan=os.path.join(RK, "fan_1.toml"), out=d, time=3, capacity=True, quiet=True)
    D = prod["bga"]["U1"]
    movers = [n for n, b in data.load(RK, os.path.join(RK, "fan_1.toml")).bgas["U1"].balls.items() if b.kind == "signal"]
    left = sorted(n for n in movers if not D["balls"][n]["layer"])
    if code != 1 or problems or D["solve"]["status"] != "time limit" or not left or sorted(D["left"]) != left \
            or D["totals"]["out"] + len(left) != 342 or D["no_via"] or not os.path.isfile(os.path.join(d, "fan_assign.json")):
        bad.append("RK3568 cut off at 3 s: exit %d, status %s, %d left listed, %d balls without a layer, check %r" % (
            code, D["solve"]["status"], len(D["left"]), len(left), problems[:3]))
    txt = open(os.path.join(d, "fan_assign.txt"), encoding="utf-8").read()
    if "到时限" not in txt or "没出去的球（%d）" % len(left) not in txt:
        bad.append("RK3568 cut off at 3 s: the report does not say so")
    return "RK3568 %s out of 342 (survey %s; case 1 there ended at its time limit, bound 342, here proven)%s; cut off at 3 s: %d left, listed; %s" % (
        " / ".join(str(o) for o in outs), " / ".join(str(s) for s in SURVEY),
        ", solved in %s s" % " / ".join("%.0f" % s for s in secs) if full else ", stored products checked (--full solves them)",
        len(left), pair_line)


# ---------------------------------------------------------------------------------------------------- issue 153
PLANE_CASE = (RK, "fan_plane.toml", "expect_plane.json")
# Rockchip's LP4X template board (docs/wiki/bga-fanout.md, 官方§8.4): its ground balls per ring (11 = rings 11 to 14);
# the same package, so the same counts as here. Beside them, from the issue's text (the official board as a
# comparison only, never asserted): of ring 1's 19 ground balls 4 have a ground via right beside them; the ground
# vias beside 2 / 3 / 4 ground balls: 55 / 21 / 14; ground vias in the ball field (and half a pitch beyond) 179 of
# 209 balls (官方§8.5)
LP4X_GND = {1: 19, 2: 14, 3: 44, 4: 8, 5: 9, 6: 22, 7: 16, 8: 14, 9: 10, 10: 16, 11: 37}


def slim_plane(prod):
    """slim() and what the product check reads of the plane nets: the vias, the ties, the balls' steps, the numbers."""
    s = slim(prod)
    D, S = prod["bga"]["U1"], s["bga"]["U1"]
    S["vias"] = [{"site": v["site"], "net": v["net"], "balls": v["balls"]} for v in D["vias"]]
    S["planes"], S["ties"], S["reserves"] = D["planes"], D["ties"], D["reserves"]
    S["solve"].update(out=D["solve"]["out"], bound_out=D["solve"]["bound_out"], kept=D["solve"]["kept"])
    for n, d in D["balls"].items():
        if "steps" in d:
            S["balls"][n]["steps"] = d["steps"]
    return s


def rings_table(G):
    """The per-ring lines of a plane net's numbers, beside the LP4X board's ground balls per ring."""
    rows = collections.OrderedDict()
    for k, n, boned, tied, vias in G["rings"]:
        key = min(k, 11)
        r = rows.setdefault(key, [0, 0, 0, 0])
        for i, v in enumerate((n, boned, tied, vias)):
            r[i] += v
    out = ["    ring  balls  own via  on a tie  vias   | LP4X ground balls"]
    for k, (n, boned, tied, vias) in rows.items():
        out.append("    %-5s %5d  %7d  %8d  %4d   | %d" % ("11-14" if k == 11 else k, n, boned, tied, vias, LP4X_GND[k]))
    out.append("    all   %5d  %7d  %8d  %4d   | LP4X: 209 balls, 179 ground vias; ring 1: 4 of 19 with a via beside them;"
               " vias beside 2 / 3 / 4 balls 55 / 21 / 14" % (G["balls"], G["boned"], len(G["tied"]), G["vias"]))
    out.append("    balls per via here: %s" % ", ".join("%s: %d" % kv for kv in G["per_via"].items()))
    return out


def issue153(root, bad, full, store):
    got, said = planes.run(root, bad)
    def need(name, cond, what):
        if not cond:
            bad.append("planes %s: %s" % (name, what))
    code, D, n, _ = got["b"]
    tie = D["ties"][0]["balls"] if D["ties"] else None
    need("b", (tie, n["tied"], D["totals"]["left"]) == (["A2", "A3"], 1, 3), "tie %r, tied %d, left %d" % (tie, n["tied"], D["totals"]["left"]))
    used = {(min(map(tuple, (p, q))), max(map(tuple, (p, q)))) for d in D["balls"].values() if d["layer"] == "L1" and d["nodes"]
            for p, q in zip(d["nodes"], d["nodes"][1:])}
    need("b", ((2, 0), (2, 1)) not in used, "a track through the tie's strip")
    for name, want in (("c_reach0", (5, 0, 2, 1)), ("c_reach1", (4, 1, 1, 1)), ("c_reach2", (3, 2, 0, 1)), ("c_ratio1", (4, 1, 1, 1)),
                       ("c_pervia2", (5, 0, 1, 1)), ("c_pervia1", (5, 0, 2, 1))):
        code, D, n, _ = got[name]
        need(name, (n["out"], n["tied"], n["none"], n["vias"]["GND"]) == want, "out, tied, none, vias %r, by hand %r" % (
            (n["out"], n["tied"], n["none"], n["vias"]["GND"]), want))
    need("c_reach2", sorted(d.get("steps") for d in got["c_reach2"][1]["balls"].values() if d["kind"] == "plane") == [0, 1, 2], "steps")
    code, D, n, _ = got["c_ratio1"]
    need("c_ratio1", (code, D["planes"]["GND"]["need"], D["planes"]["GND"]["short"]) == (1, 3, 2), "exit %d, %r" % (code, D["planes"]["GND"]))
    need("c_pervia2", got["c_pervia2"][2]["extra"] == 1 and got["c_pervia1"][2]["extra"] == 0, "shared")
    # issue 161: VB's two balls of row D (the south rim) have one site each off the outermost row, (1, 3) and (3, 3),
    # both beside the soft channel: 10 each there against [cost] edge_site 300 on the rim (before issue 161: on the rim)
    need("d_used", (got["d_used"][2]["channel"], len(got["d_used"][1]["channels"][0]["used"]), got["d_used"][2]["out"], got["d_used"][2]["edge"])
         == (3, 3, 6, 0), "%r" % (got["d_used"][2],))
    need("d_unused", (got["d_unused"][2]["channel"], got["d_unused"][1]["channels"][0]["used"]) == (2, [[1, 3], [3, 3]]), "%r" % (got["d_unused"][2],))
    code, D, n, _ = got["e_reserve"]
    need("e_reserve", [r["vias"] for r in D["reserves"]] == [[D["balls"]["B1"]["via"]["site"]]] and
         tuple(D["balls"]["B2"]["via"]["site"]) not in planes.E_SITES, "reserves %r" % D["reserves"])
    code, D, n, _ = got["e_via"]
    need("e_via", (D["balls"]["A2"]["via"] is not None, D["balls"]["A2"]["layer"], D["totals"]["via"], D["totals"]["via_out"]) == (True, None, 1, 1),
         "RZQ %r" % D["balls"]["A2"])
    need("e_plan", (got["e_plan"][1]["totals"]["low"], got["e_plan"][2]["out"], got["e_plan"][1]["totals"]["left"],
                    got["e_skip"][2]["out"], got["e_skip"][1]["totals"]["left"]) == (1, 5, 1, 5, 0), "plan / skip")
    # the geometry step draws them: every chosen tie, the via-only ball's via, nothing of the plan-only ball; no finding
    for name in ("a", "b", "c_reach2", "e_via", "e_plan"):
        D = got[name][1]
        gcode, gprod, _ = geometry.run(got[name][3], quiet=True)
        Gb = gprod["bga"]["U1"]
        drawn = {tuple(t["ball"].split("-")) for t in Gb["tracks"] if t["role"] == "tie"}
        plan_only = [t for t in Gb["tracks"] if name == "e_plan" and t["ball"] == "B2"]
        need(name + " drawn", not Gb["problems"] and all(tuple(t["balls"]) in drawn for t in D["ties"]) and not plan_only,
             "geometry findings %r, ties %r, drawn %r, plan-only ball %r" % (Gb["problems"][:3], D["ties"], sorted(drawn), plan_only))
    # a tie the assignment chose that cannot be drawn is a finding of the geometry step: tests/fanout_geom's 5 x 5
    # assignment with VA under an entry with reach, C4 without its via, joined to B4 by a tie beside S7's via
    from Tools.KiCadDesignTools.tests.fanout_geom import check as G
    d = os.path.join(root, "tie_blocked")
    os.makedirs(d)
    json.dump(G.synthetic_geo(), open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(G.BOARD_TOML)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(G.FAN_TOML % planes.plane("VA", 3, 2, 1))
    A = G.hand_assignment()
    A["bga"]["U1"]["balls"]["C4"]["via"] = None
    A["bga"]["U1"]["ties"] = [{"balls": ["B4", "C4"], "net": "VA"}]
    json.dump(A, open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    gcode, gprod, _ = geometry.run(d, quiet=True)
    found = [(p["kind"], p["balls"]) for p in gprod["bga"]["U1"]["problems"]]
    need("tie not clear", (gcode, found) == (1, [("tie", ["B4", "C4"])]), "geometry exit %d, findings %r" % (gcode, found))
    # the 636-ball package with GND under own_via 139 (was ratio 1.5), per_via 4, reach 1
    folder_, fan, exp = PLANE_CASE[0], os.path.join(PLANE_CASE[0], PLANE_CASE[1]), os.path.join(PLANE_CASE[0], PLANE_CASE[2])
    P = data.load(folder_, fan)
    secs = None
    if full:
        import time
        t = time.time()
        code, prod, problems = assign.run(folder_, fan=fan, out=os.path.join(root, "rk_plane"), quiet=True)
        secs = time.time() - t
        if store:
            with open(exp, "w", encoding="utf-8", newline="\n") as f:
                f.write(product.dumps(slim_plane(prod)))
    else:
        prod = json.load(open(exp, encoding="utf-8"))
        problems = product.verify(P, prod)
    D = prod["bga"]["U1"]
    Gd = D["planes"]["GND"]
    steps = [D["balls"][x]["steps"] for x in Gd["tied"]]
    others = [x for x, b in P.bgas["U1"].balls.items() if b.kind == "plane" and b.net != "GND" and not D["balls"][x]["via"]]
    ok = (not problems and D["totals"]["out"] == 342 and D["totals"]["left"] == 0 and Gd["balls"] == 208 and Gd["need"] == 139
          and Gd["vias"] >= 140 and not Gd["none"] and all(k == 1 for k in steps) and not others and not D["no_via"])
    if not ok:
        bad.append("RK3568 GND own_via 139: problems %r, out %d, left %d, GND %r, other supplies without a via %r" % (
            problems[:3], D["totals"]["out"], D["totals"]["left"], {k: Gd[k] for k in ("balls", "need", "vias", "boned", "none")}, others[:5]))
    lines = ["  RK3568, GND own_via 139 / per_via 4 / reach 1 (%s): %d / 342 out, GND %d vias (>= %d), %d balls with a dog-bone, %d on "
             "ties, other supplies a via each; per ring:" % ("solved in %.0f s" % secs if secs else "stored product checked",
                                                            D["totals"]["out"], Gd["vias"], Gd["need"], Gd["boned"], len(Gd["tied"]))]
    lines += rings_table(Gd)
    return "small arrays: solver = enumeration in %d cases (%s); a chosen tie that is not clear fails the geometry step; " \
           "RK3568 GND by own_via: %d / 342 out, %d GND vias, %d on ties" % (len(planes.CASES), ", ".join(said), D["totals"]["out"],
                                                                            Gd["vias"], len(Gd["tied"])), lines


# ---------------------------------------------------------------------------------------------------- issue 156
PLAN_CASE = (RK, "fan_plan.toml", "expect_plan.json")


def plan_folder(root):
    """The 636-ball fixture copied into root with geo_plan.json beside it: every signal ball whose net does not name
    DDR without a net (KiCad's name for an unconnected pin), as on the RK3568 core board. -> the copy's folder."""
    d = os.path.join(root, "rk_plan_fixture")
    shutil.copytree(RK, d)
    B = data.load(d, os.path.join(d, "fan_plane.toml")).bgas["U1"]
    cut = {n for n, b in B.balls.items() if b.kind == "signal" and "DDR" not in b.net}
    geo = json.load(open(os.path.join(d, "geo.json"), encoding="utf-8"))
    for p in geo["pads"]:
        if p["ref"] == "U1" and p["num"] in cut:
            p["net"] = "unconnected-(U1-%s-Pad%s)" % (p["num"], p["num"])
    with open(os.path.join(d, "geo_plan.json"), "w", encoding="utf-8") as f:
        json.dump(geo, f)
    return d


def slim_plan(prod):
    """slim_plane() and the two levels' numbers."""
    s = slim_plane(prod)
    S = prod["bga"]["U1"]["solve"]
    s["bga"]["U1"]["solve"].update(high=S["high"], low=S["low"])
    return s


def issue156(root, bad, full, store):
    """Issue 156, the low-priority balls in two levels: the small arrays of planes.TWO against the enumeration, and the
    636-ball package with GND by ratio and 255 low-priority balls (fan_plan.toml; stored product expect_plan.json, --full
    solves it again, --full --store rewrites it)."""
    got, said = planes.two_level(root, bad)
    said.append(planes.unused(root, bad, got["t_room"][1]))     # [bga.<ref>] unused (user 2026-12-08)
    d = plan_folder(root)
    fan, exp = os.path.join(d, PLAN_CASE[1]), os.path.join(PLAN_CASE[0], PLAN_CASE[2])
    P = data.load(d, fan)
    secs = None
    if full:
        import time
        t = time.time()
        code, prod, problems = assign.run(d, fan=fan, out=os.path.join(root, "rk_plan"), quiet=True)
        secs = time.time() - t
        if store:
            with open(exp, "w", encoding="utf-8", newline="\n") as f:
                f.write(product.dumps(slim_plan(prod)))
    else:
        prod = json.load(open(exp, encoding="utf-8"))
        problems = product.verify(P, prod)
    D = prod["bga"]["U1"]
    S, B = D["solve"], P.bgas["U1"]
    lows = sorted(n for n, b in B.balls.items() if b.kind == "low")
    highs = [n for n, b in B.balls.items() if b.kind == "signal"]
    Rr, Ph = S["high"], S["low"]
    left = sorted(n for n in lows if not D["balls"][n]["layer"])
    ok = (not problems and len(lows) == 255 and len(highs) == 87 and Rr["out"] == 87 and Ph["of"] == 255
          and Ph["out"] == 255 - len(left) and sorted(Ph["left"]) == left and Ph["bound"] is not None and Ph["bound"] >= Ph["out"]
          and Ph["proven"] == (Ph["bound"] == Ph["out"]) and not D["no_via"] and not D["planes"]["GND"]["none"])
    if not ok:
        bad.append("RK3568 with low-priority balls: problems %r, high %r, low-priority balls %r (%d left)" % (problems[:3], Rr, {
            k: Ph[k] for k in ("out", "of", "bound", "proven", "status", "seconds")}, len(left)))
    line = "RK3568 with 255 low-priority balls (%s): high-priority %d / %d, low-priority %d / %d, bound %s (%s), level 2 %s in %.1f s" % (
        "solved in %.0f s" % secs if secs else "stored product checked", Rr["out"], Rr["of"], Ph["out"], Ph["of"], Ph["bound"],
        "proven" if Ph["proven"] else "not proven", Ph["status"], Ph["seconds"])
    return "two levels: small arrays high = without low-priority balls, low = enumeration (%s); %s" % (", ".join(said), line)


# ---------------------------------------------------------------------------------------------------- issue 161
OUT_ROWS = ["S1 GND S2 GND S3", "S4 S5 S6 S7 S8"]


def issue161(root, bad):
    """Issue 161, the outward via site of a ring-1 plane ball: OUT_ROWS (5 x 2, north only, L1 and L4, the rule area
    two pitches beyond the balls so that a via one pitch out keeps 0.24 from its edge). Each ground ball of row A has
    four corner sites, each in front of or behind one of the four north slots of ring 1; the five balls of row B have
    those four slots on L1 (one track each). Without the outward site (outward = false) each ground via closes one
    slot: two balls of row B leave on L1, three take a via; five vias, and of the field's sites off the outermost row
    only (1, 1) .. (4, 1) are left, two of them under the L1 tracks: three vias on the outermost row ([cost] edge_site,
    no way round it). With it the ground vias stand one pitch north of their balls (corner "N"), all four slots are
    open: four balls of row B leave on L1, one takes a via, and as (1, 1) .. (4, 1) carry the four tracks it stands on
    the outermost row. Drawn by the geometry step without a finding. (In a two-row array every ball is in ring 1.)"""
    said = []
    got = {}
    for name, extra in (("off", "outward = false\n"), ("on", "")):
        d = planes.folder(root, "out_" + name, OUT_ROWS, extra, layers=("L1", "L4"), beyond=2.0)
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        E = D["edge"]
        gcode, gprod, _ = geometry.run(d, quiet=True)
        G = gprod["bga"]["U1"]
        row_b = collections.Counter(D["balls"][n]["layer"] for n in ("B1", "B2", "B3", "B4", "B5"))
        gnd = [D["balls"][n]["via"]["corner"] for n in ("A2", "A4")]
        got[name] = (code, problems, D["totals"]["out"], dict(sorted(row_b.items())), len(E["outward"]), len(E["vias"]),
                     gnd if name == "on" else None, gcode, G["problems"][:3])
        said.append("%s: row B L1 %d / L4 %d, outward %d, on the outermost row %d" % (
            name, row_b["L1"], row_b["L4"], len(E["outward"]), len(E["vias"])))
    want = {"off": (0, [], 8, {"L1": 2, "L4": 3}, 0, 3, None, 0, []), "on": (0, [], 8, {"L1": 4, "L4": 1}, 2, 1, ["N", "N"], 0, [])}
    for name, w_ in want.items():
        if got[name] != w_:
            bad.append("issue 161 outward %s: %r, by hand %r" % (name, got[name], w_))
    return "outward via sites: " + "; ".join(said)


# ---------------------------------------------------------------------------------------------------- issue 167
def issue167(root, bad):
    """Issue 167: the plane nets' ties and vias in one model (planes.MESH_ROWS, [cost] plane_via 0 / 30, diagonal ties)
    and the low-priority second solve (planes.LEAST: the count fixed, fewer vias, then [cost] layer)."""
    return "issue 167: %s; low-priority second solve: %s" % ("; ".join(planes.mesh(root, bad)), "; ".join(planes.least(root, bad)))


def issue169(root, bad):
    """Issue 169: [cost] tie_gain (planes.GAIN_ROWS / MESH_ROWS) and [cost] ring (planes.RING_ROWS)."""
    return "issue 169: %s; %s" % ("; ".join(planes.tie_gain(root, bad)), "; ".join(planes.ring(root, bad)))


def main(argv):
    full = "--full" in argv or os.environ.get("FANOUT_FULL") == "1"
    root = tempfile.mkdtemp(prefix="fanout_bench_")
    bad, said, lines = [], [], []
    try:
        said.append(synthetic(root, bad))
        said.append(rk3568(root, bad, full, "--store" in argv))
        s, lines = issue153(root, bad, full, "--store" in argv)
        said.append(s)
        said.append(issue156(root, bad, full, "--store" in argv))
        said.append(issue161(root, bad))
        said.append(issue167(root, bad))
        said.append(issue169(root, bad))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(("FAIL fanout: " if bad else "OK fanout: ") + "; ".join(said))
    for b in bad:
        print("    " + b)
    for l in lines:
        print(l)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
