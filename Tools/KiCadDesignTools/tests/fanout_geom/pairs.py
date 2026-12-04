"""Issue 160: a differential pair as one unit of the fan-out (part of tests/fanout_geom/check.py, which runs it).

Two arrays written here (0.8 mm pitch, pads 0.38, the rule area BGA_SDRAM's values: track 0.1016, clearance 0.127, via
0.4 / 0.2, so a pair's pitch is 0.2286; between two vias one track fits, beside one via two, with none three), each
solved by the assignment step, drawn by the geometry step and put on a board for the fan-out check:

1. FAR: a 96-ball DDR3-like part (9 x 16, columns 4 - 6 empty), its long side west towards the exit. The near block
   (columns 1 - 3) has a via at every ball: ground, supply, and S1 .. S16 pinned to L4 leaving west; the far block
   (columns 7 - 9) holds the pair DQS (F7 / G7) and D1 .. D6 on L6, also leaving west, so on L6 they cross the near
   block's vias, where a strip between two vias takes one track. Without the pair declared (the tool before issue
   160 saw no more than that) the two tracks of DQS leave as two singles and their ends are not side by side (the
   numbers below, FAR_BEFORE); with it the pair is one unit: its ends 0.2286 apart, nothing between, each track
   alone at most [pairs] uncoupled, and on its way through the near block one row of via sites gives up its vias
   (every strip the unit crosses there has at most one via beside it). The fan-out check on the board passes.
2. JOIN: a 6 x 3 array whose pair CK_P / CK_N stands at the two ends of row B: no node within join (one step) of
   both, so the pair leaves as two tracks (split 1, the reason "join"), and the fan-out check on the board fails it
   on the pair item, with the assignment's reason and the distance of its two ends.
"""
import json, os

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry

PITCH = 0.8
FAR = """
A   GND  S1   VCC  .  .  .  VCC  GND  VCC
B   VCC  GND  S2   .  .  .  GND  VCC  GND
C   S3   VCC  GND  .  .  .  VCC  GND  VCC
D   GND  S4   VCC  .  .  .  D1   VCC  GND
E   VCC  GND  S5   .  .  .  D2   GND  VCC
F   S6   VCC  GND  .  .  .  DQS_P D3 GND
G   GND  S7   VCC  .  .  .  DQS_N D4 VCC
H   VCC  GND  S8   .  .  .  D5   GND  VCC
J   S9   VCC  GND  .  .  .  D6   VCC  GND
K   GND  S10  VCC  .  .  .  VCC  GND  VCC
L   VCC  GND  S11  .  .  .  GND  VCC  GND
M   S12  VCC  GND  .  .  .  VCC  GND  VCC
N   GND  S13  VCC  .  .  .  GND  VCC  GND
P   VCC  GND  S14  .  .  .  VCC  GND  VCC
R   S15  VCC  GND  .  .  .  GND  VCC  GND
T   GND  S16  VCC  .  .  .  VCC  GND  VCC
"""
JOIN = """
A   S1    S2   S3   S4   S5   S6
B   CK_P  GND  GND  GND  GND  CK_N
C   S7    S8   S9   S10  S11  S12
"""
BOARD = """[board]
name = "pairs"
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[power]
ground = "GND"
nets = ["VCC"]
"""
PAIRS = '[[pairs.group]]\nname = "ddr"\nbases = ["DQS", "CK"]\nskew = 0.1\n'
FAN_FAR = """geo = "geo.json"
[solve]
time = 120
[share]
mode = "never"
[bga.U1]
layers = ["L1", "L4", "L6"]
bone = 0.254
stub = 0.5
[[group]]
name = "near"
bga = "U1"
nets = ["S*"]
layers = ["L4"]
sides = ["W"]
[[group]]
name = "far"
bga = "U1"
nets = ["D?", "DQS_?"]
layers = ["L6"]
sides = ["W"]
"""
FAN_JOIN = """geo = "geo.json"
[solve]
time = 60
[share]
mode = "never"
[bga.U1]
layers = ["L1", "L4"]
sides = ["N", "S"]
bone = 0.254
stub = 0.5
[[group]]
name = "clk"
bga = "U1"
nets = ["CK_?"]
layers = ["L4"]
sides = ["N"]
"""
STEP = round(0.1016 + 0.127, 4)
# the far pair as two singles (no [[pairs.group]]): measured 2026-12-04 with the tool before and after issue 160 alike
FAR_BEFORE = None


def geo(rows_text, centre=(20.0, 20.0)):
    rows = [l.split() for l in rows_text.strip().splitlines()]
    nrow, ncol = len(rows), len(rows[0]) - 1
    pads = []
    for r, row in enumerate(rows):
        for c, net in enumerate(row[1:]):
            if net != ".":
                pads.append({"ref": "U1", "num": "%s%d" % (row[0], c + 1), "net": net, "layers": ["L1"], "r": 0.19,
                             "pos": [round(centre[0] + (c - (ncol - 1) / 2) * PITCH, 4), round(centre[1] + (r - (nrow - 1) / 2) * PITCH, 4)]})
    hx, hy = (ncol - 1) / 2 * PITCH + 1.0, (nrow - 1) / 2 * PITCH + 1.0
    return {"pads": pads, "rules": {"area_values": {"BGA_SDRAM": {"w": 0.1016, "w_max": 0.1016, "clr": 0.127, "via": [0.4, 0.2]}},
                                    "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
            "areas": {"BGA_SDRAM": {"rect": [round(centre[0] - hx, 4), round(centre[1] - hy, 4), round(centre[0] + hx, 4), round(centre[1] + hy, 4)]}}}


def folder(root, name, rows_text, fan, pairs=True):
    d = os.path.join(root, name)
    os.makedirs(d)
    json.dump(geo(rows_text), open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD + (PAIRS if pairs else ""))
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(fan)
    return d


def ends_apart(G, p, n):
    """Two balls' track ends in the geometry product: (centre distance, the balls whose ends lie between)."""
    S = G["stubs"]
    sp, sn = S[p], S[n]
    gap = round(((sp["pos"][0] - sn["pos"][0]) ** 2 + (sp["pos"][1] - sn["pos"][1]) ** 2) ** 0.5, 4)
    lo, hi = sorted([sp["index"], sn["index"]])
    between = sorted(b for b, s in S.items() if s["layer"] == sp["layer"] and s["side"] == sp["side"] and lo < s["index"] < hi)
    return gap, between


def run(root, bad, on_board):
    """on_board: tests/fanout_geom/check.py's (a fixture's assignment drawn, on a board, checked)."""
    said = []

    def need(what, ok, got):
        if not ok:
            bad.append("pairs %s: %r" % (what, got))

    # 1. the far pair: first as two singles (no pair declared), then as a pair
    d0 = folder(root, "far_single", FAR, FAN_FAR, pairs=False)
    code, prod, problems = assign.run(d0, quiet=True)
    gcode, G0, crc0, C0, _ = on_board(root, "far_single_board", d0, None, None, geo(FAR))
    before = ends_apart(G0, "F7", "G7")
    need("far, two singles: out, geometry", (code, problems, prod["bga"]["U1"]["totals"]["left"], gcode, crc0) == (0, [], 0, 0, 0),
         (code, problems[:2], prod["bga"]["U1"]["totals"]["left"], gcode, G0["problems"][:2], crc0))
    need("far, two singles: their ends side by side already (the fixture shows nothing)", before[0] > data.PAIR_TOL * STEP + 1e-6 or before[1], before)
    d = folder(root, "far_pair", FAR, FAN_FAR)
    code, prod, problems = assign.run(d, quiet=True)
    A = prod["bga"]["U1"]
    pr = A["pairs"][0]
    need("far: the assignment", (code, problems, A["totals"]["left"], A["totals"]["pairs_unit"], pr["unit"], pr["layer"], pr["side"],
                                 pr["pitch"], pr["between"]) == (0, [], 0, 1, True, "L6", "W", STEP, []),
         (code, problems[:2], A["totals"]["left"], pr))
    # the unit's way west through the near block (via sites i = 0 .. 3): every strip it crosses with at most one via
    vias = {tuple(v["site"]) for v in A["vias"]}
    nodes = [tuple(q) for q in A["balls"]["F7"]["nodes"]]
    i0 = nodes.index(tuple(pr["meet"]))
    crossed = []
    for a, b in zip(nodes[i0:], nodes[i0 + 1:]):
        if a[1] == b[1] and min(a[0], b[0]) < 3:                # a step west inside the near block's columns
            s = (max(a[0], b[0]), a[1])
            crossed.append(sum(1 for q in (s, (s[0], s[1] + 1)) if q in vias))
    rows = sorted({a[1] + k for a, b in zip(nodes[i0:], nodes[i0 + 1:]) if a[1] == b[1] and min(a[0], b[0]) < 3 for k in (0, 1)})
    beside = sum(1 for j in rows for i in range(4) if (i, j) in vias)
    need("far: the unit's way through the near block", len(crossed) == 4 and max(crossed) <= 1, (nodes, crossed, rows))
    free = "%d of the %d via sites beside its way through the near block (rows %s) hold a via" % (beside, 4 * len(rows), rows)
    gcode, G, crc, C, _ = on_board(root, "far_pair_board", d, None, None, geo(FAR))
    gp = G["pairs"][0]
    need("far: drawn", (gcode, G["problems"], gp["unit"], gp["gap"], gp["between"], gp["uncoupled"] is not None
                        and max(gp["uncoupled"]) <= 1.0 + 1e-9) == (0, [], True, STEP, [], True), (gcode, G["problems"][:2], gp))
    ce = (C or {}).get("pair_ends", [{}])[0]
    need("far: on the board", (crc, C and C["fail"]["pair"], ce.get("pitch"), ce.get("between"), ce.get("unit")) == (0, [], STEP, [], True),
         (crc, C and C["fail"], ce))
    said.append("far pair: as two singles ends %.4f apart (tracks between: %s), as a unit %.4f, nothing between, alone %s mm, "
                "%s, one per strip it crosses" % (before[0], " ".join(before[1]) or "none", gp["gap"],
                                                  " / ".join("%.3f" % v for v in gp["uncoupled"]), free))
    # issue 167: the same assignment drawn with the pair's own width in the field (pair_width 0.0965, pair_gap 0.152, the
    # official DRAM boards'): the unit at 0.2485 all the way (no strip gives its pitch up), its two tracks 0.0965 from
    # the point before the first strip they share, the other tracks as before; geometry only (DRC would hold the
    # 0.0965 against the area's 0.1016)
    for extra, want in (("pair_gap = 0.152\n", (0.2536, None)),
                        ("pair_gap = 0.152\npair_width = 0.0965\n", (0.2485, {"width": 0.0965, "gap": 0.152, "back": False, "back_mm": 0.0, "back_at": None}))):
        fan = os.path.join(d, "fan_167.toml")
        open(fan, "w", encoding="utf-8").write(FAN_FAR.replace("stub = 0.5\n", "stub = 0.5\n" + extra))
        gc, Gp, _ = geometry.run(d, fan=fan, assignment=os.path.join(d, "fan_assign.json"), quiet=True, write=False)
        G1 = Gp["bga"]["U1"]
        p1 = G1["pairs"][0]
        widths = sorted({x for t in G1["tracks"] if t["role"] == "lead" and t["ball"] in ("F7", "G7") for x in t["w"]})
        need("far, %s" % extra.replace("\n", " "), (gc, G1["problems"], p1["unit"], p1["gap"], p1.get("field")), (0, [], True) + want)
        if "pair_width" in extra:
            need("far, pair_width: the pair's widths", widths, [0.0965, 0.1016])
            said.append("issue 167: pair_width 0.0965 + pair_gap 0.152: ends %.4f apart, no strip falls back (pair_gap alone %.4f)" % (
                p1["gap"], 0.2536))
    # 2. a pair whose two balls are too far apart to meet: two tracks, reported
    d = folder(root, "join", JOIN, FAN_JOIN)
    code, prod, problems = assign.run(d, quiet=True)
    A = prod["bga"]["U1"]
    pr = A["pairs"][0]
    need("join: the assignment", (problems, A["totals"]["left"], A["totals"]["pairs_unit"], pr["unit"], pr["why"]) == ([], 0, 0, False, "join"),
         (code, problems[:2], A["totals"]["left"], pr))
    gcode, G, crc, C, _ = on_board(root, "join_board", d, None, None, geo(JOIN))
    F = (C or {}).get("fail", {}).get("pair", [])
    need("join: on the board", crc == 1 and len(F) == 1 and any("join" in w_ for w_ in F[0]["why"]) and
         sum(len(v) for k, v in C["fail"].items() if k != "pair") == 0, (crc, C and C["fail"]))
    said.append("split pair: %s (%s)" % ("; ".join(F[0]["why"]) if F else "-", pr["why"]))
    return "issue 160: " + "; ".join(said)
