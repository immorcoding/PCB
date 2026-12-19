"""Regression benchmark for every differential pair of a BGA (issue 222): data.py (board.toml [pairs] detect, the pairs
by name, [[pairs.class]] with its width / gap from numbers or a net class, its default layers from the layer roles,
the error for a pair of no class), model.py (a class's layers only, a via pair on two adjacent sites, a low-priority pair
as one unit or not at all), product.py (per pair: class, via sites, what fails), geometry.py (each class at its own
width and pitch, the ring-1 lead starting off its pad towards its partner: the pair's pitch inside the field).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_pairs.check

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy; nothing is written into the repository.

The array (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15), 10 x 10, six layers
(signal, ground, power, signal, ground, signal: the classes' default layers are L1 and L6), the fan-out on L1, L4, L6:
   A3 / B3   AP / AN     ring 1 / 2, one behind the other (north): class "a" 0.104 / 0.15 (numbers)
   A5 / B6   DCP / DCN   ring 1 / 2, diagonal, low-priority balls ([bga.U1.low]: a strict unit): class "a"
   A9 / B9   UDP / UDM   DP / DM names, ring 1 / 2: class "b", net class USBX -> [project.diff_pairs] 0.1146 / 0.11
   D4 / D5   WP / WN     ring 4, side by side along the north edge: class "a"; the pad layer has no room for a unit
                         (one track between two pads): through vias on L6, never L4
   E5 / E6   RCP / RCN   a `late` class "rc" (same layer and side; coupling not required; issue 228: a unit too)
   S1 ..     single nets competing for the same channels, ground balls, balls without a net.
Expected: the 5 pairs found (names A, DC, UD, W, RC), each on one layer of its class and by one side, none on L4; the
ring-1 / 2 pairs on L1 without vias, units, the pitch reached inside the field's edge, the ring-1 lead started off its
pad; the W pair's two vias on adjacent sites on L6; nothing between any two; class a drawn at 0.104, b at 0.1146.
`behind` (issue 228, its own array): see behind(). `move263` (issue 263): the same array with plane_move = "all", no
parts: way a the key-off product; way b (every plane via free) every pair a unit, no moved via on a site the pair
units keep free; without that constraint one there; the split pair's sentence with moved vias named. `noclass`: the same with class "a" not matching W*: the assignment refuses it and names the pair W. `names`: detection
on a list of names (_P / _N, P / N, DP / DM, P_IN / N_IN, nets that only look like halves).

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import os, sys, tempfile, shutil

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = """
A GND S1 AP S2 - - GND S4 UDP GND
B S5 GND AN GND S6 - S7 GND UDM S8
C S9 GND S10 GND - GND - GND S12 GND
D GND S13 - WP WN - GND S14 GND S15
E GND - S16 GND RCP RCN - GND S17 -
F - S18 GND - GND - GND S19 - GND
G - GND - - - GND - - GND -
H GND - - GND - - GND - - GND
J - GND - - - DCN - - - GND
K GND - GND - DCP GND - GND - GND
"""
BOARD = """
[board]
name = "synpairs"
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[power]
ground = "GND"
nets = []
[project.diff_pairs]
usbx = { width = 0.1146, gap = 0.11, via_gap = 0.2 }
[netclasses]
USBX = { diff_pair = "usbx", priority = 12 }
[pairs]
detect = true
[[pairs.class]]
name = "rc"
match = ["RC*"]
width = 0.104
gap = 0.15
late = true
[[pairs.class]]
name = "a"
match = %s
width = 0.104
gap = 0.15
[[pairs.class]]
name = "b"
match = ["UD*"]
netclass = "USBX"
"""
FAN = """[solve]
time = 60
[cost]
layer = { L4 = 1 }
ring = [10, 10]
[bga.U1]
layers = ["L1", "L4", "L6"]
outward = false
[[group]]
name = "spare"
bga = "U1"
nets = ["DCP", "DCN"]
[bga.U1.low]
nets = ["DCP", "DCN"]
"""
NAMES = ["DDR_CK_P", "DDR_CK_N", "HDMI_TX_CLKP", "HDMI_TX_CLKN", "USB2_HOST2_DP", "USB2_HOST2_DM", "PCIE30_REFCLKP_IN",
         "PCIE30_REFCLKN_IN", "DDR_CASN", "PMIC_SLEEP", "XIN24M", "GPU_PWREN", "LVDS_A+"]
WANT_NAMES = [("DDR_CK_P", "DDR_CK_N", "DDR_CK"), ("HDMI_TX_CLKP", "HDMI_TX_CLKN", "HDMI_TX_CLK"),
              ("PCIE30_REFCLKP_IN", "PCIE30_REFCLKN_IN", "PCIE30_REFCLK_IN"), ("USB2_HOST2_DP", "USB2_HOST2_DM", "USB2_HOST2_D")]


# issue 228: a low-priority ball (SX, D6) behind a wall of seven diagonal low-priority pairs (ring 1 / ring 2, the RK3568 eDP / USB3
# east side) that may only leave east; a capacitor on the back (L4) so that the "local" back-off runs
ROWS_BEHIND = """
A GND - GND - GND - GND DAP
B - GND - GND - GND DAN DBP
C GND - GND - GND - DBN DCP
D - GND - GND - SX DCN DDP
E GND - GND - GND - DDN DEP
F - GND - GND - GND DEN DFP
G GND - VA - GND - DFN DGP
H - GND - GND - GND DGN -
"""
BOARD_BEHIND = syn.BOARD + """
[pairs]
detect = true
[[pairs.class]]
name = "d"
match = ["D*"]
width = 0.09
gap = 0.12
"""
FAN_BEHIND = """[solve]
time = 60
[caps]
solve = "count"
[bga.U1]
layers = ["L1", "L4"]
outward = false
[[bga.U1.cap]]
refs = ["C1"]
[[group]]
name = "spare"
bga = "U1"
nets = ["DAP", "DAN", "DBP", "DBN", "DCP", "DCN", "DDP", "DDN", "DEP", "DEN", "DFP", "DFN", "DGP", "DGN"]
[[group]]
name = "sx"
bga = "U1"
nets = ["SX"]
sides = ["E"]
[bga.U1.low]
nets = ["D[A-G][PN]", "SX"]
"""


def behind(root, bad, info):
    """Issue 228: the low-priority count puts SX on L1, where the pad layer's paths, the seven pairs laid as units, do
    not bring it out (without the pairs they do): model._pad_crossers names it, the pad layer is closed to it, its via
    site is held in the placing model before the part. Expected: the record via_need {balls: [D6], by_via: [D6]}; SX out
    by a via on L4 to the east; the seven pairs units on L1; 15 / 15 low-priority balls; C1 placed; the geometry clean."""
    import json
    d = syn.folder(root, "behind", ROWS_BEHIND, FAN_BEHIND, {"C1": ("0201", "VA", "GND")}, BOARD_BEHIND)
    code, prod, problems = assign.run(d, quiet=True)
    U = prod["bga"]["U1"]
    L = json.load(open(os.path.join(d, "fan_assign.log"), encoding="utf-8"))["U1"]
    vn = (L["passes"][0].get("caps") or {}).get("via_need")
    sx = U["balls"]["D6"]
    units = sum(1 for r in U["pairs"] if r["unit"] and r["layer"] == "L1")
    Ph = U["solve"].get("low") or {}
    gc, gp, _ = geometry.run(d, quiet=True)
    info.append("behind: via_need %s, SX %s %s, units %d, low-priority balls %s / %s, parts %s, geometry %d" % (
        vn, (sx.get("via") or {}).get("site"), sx.get("layer"), units, Ph.get("out"), Ph.get("of"),
        U["capacitors"]["totals"]["placed"], gc))
    if code != 0 or problems:
        bad.append("behind: assign exit %d %s" % (code, problems[:3]))
    if vn != {"balls": ["D6"], "by_via": ["D6"]}:
        bad.append("behind: via_need %s (want D6, by a via)" % vn)
    if not sx.get("via") or sx.get("layer") != "L4" or (sx.get("exit") or {}).get("side") != "E":
        bad.append("behind: SX %s (want a via, L4, east)" % {k: sx.get(k) for k in ("via", "layer", "exit")})
    if units != 7 or Ph.get("out") != 15 or Ph.get("of") != 15 or U["capacitors"]["totals"]["placed"] != 1:
        bad.append("behind: units %d (7), low-priority balls %s / %s (15), parts %s (1)" % (units, Ph.get("out"), Ph.get("of"),
                                                                                   U["capacitors"]["totals"]["placed"]))
    if gc != 0 or gp["bga"]["U1"]["problems"]:
        bad.append("behind: geometry exit %d %s" % (gc, [p_["text"] for p_ in gp["bga"]["U1"]["problems"]][:3]))


def _plain(v):
    """A product less its timings (seconds, the solves' tallies), for comparing two runs."""
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items() if k not in ("seconds", "nominal", "solve_seconds")}
    return [_plain(x) for x in v] if isinstance(v, list) else v


def _run_with(d, worker):
    """assign.run with another solver worker module (move263.py: way b), the product's U1, the log's U1."""
    import json
    keep = assign.WORKER
    assign.WORKER = worker
    try:
        code, prod, problems = assign.run(d, quiet=True)
    finally:
        assign.WORKER = keep
    return code, prod["bga"]["U1"], problems, json.load(open(os.path.join(d, "fan_assign.log"), encoding="utf-8"))["U1"]


def _on_keep(B, U, L):
    """Issue 263: the plane vias level 3 moved onto a site the high-priority level's pair units kept free (the passes'
    unit_keep less the sites that held a via in that level's result). -> [[ball, from, to, P ball]]."""
    at = ((U["solve"].get("low") or {}).get("room") or {}).get("at") or {}
    moved = {n: v for n, v in at.items() if v[0] != v[1]}
    held = {tuple(v[0]) for v in moved.values()} | {tuple((r.get("via") or {}).get("site") or ()) for n, r in U["balls"].items()
                                                    if n not in moved and B.balls[n].kind != "low"}
    keep = {}
    for p_ in L["passes"]:
        for s_, own in ((p_.get("assign") or {}).get("unit_keep") or {}).get("sites", []):
            if tuple(s_) not in held:
                keep[tuple(s_)] = own
    return sorted([n, a_, b_, keep[tuple(b_)]] for n, (a_, b_) in moved.items() if tuple(b_) in keep)


def move263(root, U0, bad, info):
    """Issue 263: the main array with [solve] plane_move = "all", no parts (no back-off, no list of plane vias to move).
    Before: every GND via free in level 3 at no cost (on tools/259-cleanup 24 moved and RC split, on 8a7fce1 27 moved
    and W split for "room"; exit 1 either way): W's unit lost its way north (B4's via to (4, 2)); the level's model
    still counted it a unit (its flows take a zig-zag that turns back), the paths found the U-turn and split it.
    (a) way a (model.PLANE_NEED_LIST, the default): no list, no move: the key-off product. (b) way b (move263.py: every
    plane via free) with the constraint (model._unit_ban: no moved plane via on a site the high-priority level's pair
    units keep free): exit 0, every pair a unit, no moved via on such a site. (c) the same without the constraint
    (move263_noban.py): a moved via on such a site (the constraint is what holds (b)). Then the report sentence of a
    pair split after level 3 moved plane vias (product.pair_moved / pair_split_text on the product's own records, a
    moved via made up): not "几何上不可能", the moved via named."""
    import json
    from Tools.KiCadDesignTools.planning.fanout import product
    d = syn.folder(root, "pairs_move", ROWS, FAN.replace("[solve]\n", '[solve]\nplane_move = "all"\n', 1), {},
                   BOARD % '["A*", "DC*", "W*"]')
    code, prod, problems = assign.run(d, quiet=True)
    U = prod["bga"]["U1"]
    pr = {r["pair"]: r for r in U["pairs"]}
    rc = pr.get("RC", {})
    same = json.dumps(_plain(U), sort_keys=True, default=str) == json.dumps(_plain(U0), sort_keys=True, default=str)
    info.append("move263 (a): exit %d, RC unit %s (%s), low %s, same product as without the key %s" % (
        code, rc.get("unit"), rc.get("why"), (U["solve"].get("low") or {}).get("out"), same))
    if code != 0 or problems or not rc.get("unit"):
        bad.append("move263 (a): exit %d %s, RC %s" % (code, problems[:3], {k: rc.get(k) for k in ("unit", "why", "fail")}))
    if not same:
        a, b = _plain(U0), _plain(U)
        diff = sorted(k for k in set(a) | set(b) if json.dumps(a.get(k), sort_keys=True, default=str) != json.dumps(b.get(k), sort_keys=True, default=str))
        bad.append("move263 (a): the product differs from the key-off one in %s" % diff)
    P = data.load(d)
    B = P.bgas["U1"]
    for tag, worker in (("b", "Tools.KiCadDesignTools.tests.fanout_pairs.move263"),
                        ("c", "Tools.KiCadDesignTools.tests.fanout_pairs.move263_noban")):
        d_ = syn.folder(root, "pairs_move_" + tag, ROWS, FAN.replace("[solve]\n", '[solve]\nplane_move = "all"\n', 1), {},
                        BOARD % '["A*", "DC*", "W*"]')
        code_, U_, problems_, L_ = _run_with(d_, worker)
        at = ((U_["solve"].get("low") or {}).get("room") or {}).get("at") or {}
        split = sorted(r["pair"] for r in U_["pairs"] if not r["unit"])
        hit = _on_keep(B, U_, L_)
        info.append("move263 (%s): exit %d, pairs split %s, plane vias moved %d, on a kept site %s" % (
            tag, code_, split, sum(1 for v in at.values() if v[0] != v[1]), hit))
        if tag == "b" and (code_ != 0 or problems_ or split or hit or not any(v[0] != v[1] for v in at.values())):
            bad.append("move263 (b): exit %d %s, split %s, on kept sites %s" % (code_, problems_[:3], split, hit))
        if tag == "c" and not hit:
            bad.append("move263 (c): no moved via on a kept site without the constraint (exit %d, split %s)" % (code_, split))
    # the sentence: RC's record as if split for "room" after level 3 moved D7's via next to it
    P = data.load(d)
    B = P.bgas["U1"]
    r_ = dict(rc, unit=False, why="room", meet=None)
    product.pair_moved(B, [r_], {"D7": [[7, 4], [6, 3]], "A1": [[0, 0], [0, 0]], "K10": [[9, 9], [10, 10]]})
    txt = product.pair_split_text(r_)
    info.append("move263: sentence %s" % txt)
    if "几何上不可能" in txt or "D7" not in txt or "A1" in txt or r_.get("moved_count") != 2 or \
            [m[0] for m in r_.get("moved") or []] != ["D7", "K10"]:
        bad.append("move263 sentence: %s %s" % (txt, r_.get("moved")))
    r0 = dict(rc, unit=False, why="room", meet=None)
    product.pair_moved(B, [r0], {})
    if "几何上不可能" not in product.pair_split_text(r0) or "moved" in r0:
        bad.append("move263 sentence without moves: %s" % product.pair_split_text(r0))


def guard232(bad, info):
    """Issue 232 (K323): guard232.py (the paths' rounds and the guard after the parts by hand; in the solver's Python
    through core.heavy). Expected: once: the pair out on other sites than the first, a kept path round, no guard;
    always: the pair lost and listed by the guard (unknown = "go"), the default stops naming K323; off (no path rounds):
    the pair lost and listed."""
    import json, subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = None
    for _ in range(40):
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_pairs.guard232"], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(30)
    said = heavy.decode(r.stdout or b"")
    try:
        y = json.loads(said.strip().splitlines()[-1])
    except Exception:
        bad.append("guard232: no result (exit %s) %s" % (r.returncode, said[-600:]))
        return
    pair = ["B2", "B3"]
    o, a, f = y["once"], y["always"], y["off"]
    info.append("guard232: once %s; always %s; stop %s; off %s; single %s; ban %s; parts %s" % (o, a, (y["stop"] or "")[:80], f, y["single"], y["ban"], y["parts"]))
    same = bool(o["seen"]) and [list(s or []) for s in o["sites"]] == [list(s) for s in o["seen"][0][:2]]
    if set(pair) & set(o["lost"]) or o["guard"] or not any(r_.get("kept") for r_ in o["rounds"]) or not o["seen"] or same:
        bad.append("guard232 once: %s (want the pair out on other sites, a kept path round, no guard)" % o)
    if not set(pair) <= set(a["lost"]) or not a["guard"] or sorted(sum(a["guard"]["pairs"], [])) != pair:
        bad.append("guard232 always: %s (want the pair lost and listed by the guard)" % a)
    if not y["stop"] or "K323" not in y["stop"] or "B2" not in y["stop"]:
        bad.append("guard232 stop: %s (want the assign step stopped naming the pair and K323)" % y["stop"])
    if not set(pair) <= set(f["lost"]) or not f["guard"] or f["rounds"]:
        bad.append("guard232 off: %s (want the pair lost, listed, no path round)" % f)
    s_, b_ = y["single"], y["ban"]
    first = lambda r_: [list(x) if isinstance(x, list) else x for x in r_["seen"][0]] if r_["seen"] else None
    now = lambda r_: [list(x) if x else None for x in r_["sites"]] + [r_["layers"][0]]
    if "D3" in s_["lost"] or not any(r_.get("windows") for r_ in s_["rounds"]) or not any(r_.get("banned") for r_ in s_["rounds"]) \
            or now(s_) == first(s_):
        bad.append("guard232 single: %s (want SX out on another choice after a window round and a ban round)" % s_)
    if set(pair) & set(b_["lost"]) or not any(r_.get("kept") and r_.get("banned") for r_ in b_["rounds"]):
        bad.append("guard232 ban: %s (want the pair out after a ban round)" % b_)
    g_ = y["parts"]
    gave = [r_.get("parts_gave") for r_ in g_["rounds"] if r_.get("parts_gave")]
    if "D3" in g_["lost"] or g_["guard"] or not gave or "C1" not in str(gave) or (g_["layers"] or [None])[0] in (None, "L1") \
            or "C1" in g_["parts"]:
        bad.append("guard232 parts: %s (want C1 to give way, SX out by a via, no guard)" % g_)
    k_ = y["back"]                                           # issue 246: a round not kept gives the part back
    info.append("guard232: back %s" % k_)
    gave = [r_ for r_ in k_["rounds"] if "C1" in str(r_.get("parts_gave"))]
    if "D3" not in k_["lost"] or not gave or any(r_.get("kept") for r_ in gave) or not all(r_.get("parts_back") for r_ in gave) \
            or "C1" not in k_["parts"]:
        bad.append("guard232 back: %s (want C1 given in a round that is not kept, and back in the product)" % k_)


def _solver_json(mod, bad, name):
    """Run a fixture module in the solver's Python through core.heavy; its last line as JSON (None: noted in bad)."""
    import json, subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = None
    for _ in range(40):
        r = heavy.run([assign.solver_python(), "-m", mod], cwd=paths.REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                      timeout=1800)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(30)
    said = heavy.decode(r.stdout or b"")
    try:
        return json.loads(said.strip().splitlines()[-1])
    except Exception:
        bad.append("%s: no result (exit %s) %s" % (name, r.returncode, said[-600:]))
        return None


def nodes246(bad, info):
    """Issue 246 (K340): nodes246.py, [solve] unit_nodes on the array of `behind` without its part. Expected: off (key
    absent, no path rounds): SX (D6) lost by the paths after a `block` although the level had it out; rounds (key
    absent): the same loss in the first paths, a path round, SX out; hard: SX out by a via, seven units, the first paths
    lose nothing, nothing lost after a `block`, no path round."""
    y = _solver_json("Tools.KiCadDesignTools.tests.fanout_pairs.nodes246", bad, "nodes246")
    if y is None:
        return
    o, r, h = y["off"], y["rounds"], y["hard"]
    info.append("nodes246: off %s; rounds %s; hard %s" % (o, r, h))
    after = lambda x: sorted({n for c in x["first"][1:] for n in c["lost"]})
    if "D6" not in o["lost"] or "D6" not in after(o) or o["rounds"]:
        bad.append("nodes246 off: %s (want D6 lost by the paths after a block)" % o)
    if "D6" in r["lost"] or "D6" not in after(r) or not r["rounds"]:
        bad.append("nodes246 rounds: %s (want D6 lost after a block in the first paths, out after a path round)" % r)
    if h["lost"] or (h["first"] and h["first"][0]["lost"]) or after(h) or h["rounds"] or h["units"] != 7 \
            or not h["sx"]["site"] or h["sx"]["layer"] != "L4":
        bad.append("nodes246 hard: %s (want D6 out by a via at once, 7 units, nothing lost in the paths)" % h)


def main():
    bad, info = [], []
    got = data.detect_pairs(NAMES)
    if got != WANT_NAMES:
        bad.append("names: %s" % got)
    root = tempfile.mkdtemp(prefix="fanout_pairs_")
    try:
        d = syn.folder(root, "pairs", ROWS, FAN, {}, BOARD % '["A*", "DC*", "W*"]')
        code, prod, problems = assign.run(d, quiet=True)
        U = prod["bga"]["U1"]
        gc, gp, _ = geometry.run(d, quiet=True)
        G = gp["bga"]["U1"]
        if code != 0 or problems:
            bad.append("assign exit %d %s" % (code, problems[:3]))
        if gc != 0 or G["problems"]:
            bad.append("geometry exit %d %s" % (gc, [p["text"] for p in G["problems"]][:4]))
        pr = {r["pair"]: r for r in U["pairs"]}
        if sorted(pr) != ["A", "DC", "RC", "UD", "W"]:
            bad.append("pairs found %s" % sorted(pr))
        gpr = {r["pair"]: r for r in G["pairs"]}
        for name, r in sorted(pr.items()):
            g = gpr.get(name, {})
            info.append("%s %s %s %s vias %s why %s %s reach %s off %s unc %s narrowed %s" % (name, r.get("class"), r["layer"], r["side"], r.get("vias"), r["why"], r.get("lost_why"),
                                                                                  g.get("reach"), g.get("offset"), g.get("uncoupled"), g.get("narrowed")))
            if r.get("fail"):
                bad.append("%s fails: %s" % (name, r["fail"]))
            if r["layer"] not in ("L1", "L6") or not r["side"]:
                bad.append("%s: layer %s side %s" % (name, r["layer"], r["side"]))
            if r["between"] or g.get("between"):
                bad.append("%s: between %s / %s" % (name, r["between"], g.get("between")))
            if not r["unit"]:                                # (issue 228: the late RC too)
                bad.append("%s: not a unit (%s)" % (name, r["why"]))
        for name in ("A", "DC", "UD"):
            r, g = pr.get(name, {}), gpr.get(name, {})
            if r.get("layer") != "L1" or any(r.get("vias") or []):
                bad.append("%s: not on L1 from its pads (%s, %s)" % (name, r.get("layer"), r.get("vias")))
            if not (g.get("reach") is not None and g["reach"] > 0):
                bad.append("%s: the pitch not reached inside the field (reach %s)" % (name, g.get("reach")))
        if name and "A" in gpr and not gpr["A"].get("offset"):
            bad.append("A: the ring-1 lead starts on its pad's centre")
        for name in ("A", "DC", "UD"):                       # round 3: narrowed only between two vias
            if (gpr.get(name) or {}).get("narrowed"):
                bad.append("%s narrowed %s" % (name, gpr[name]["narrowed"]))
        w = pr.get("W", {})
        v = w.get("vias") or [None, None]
        if w.get("layer") != "L6" or not (v[0] and v[1]) or abs(v[0][0] - v[1][0]) + abs(v[0][1] - v[1][1]) != 1:
            bad.append("W: layer %s vias %s (L6, adjacent)" % (w.get("layer"), v))
        widths = {}
        for t in G["tracks"]:
            if t["role"] == "lead" and t["ball"] in ("A3", "B3", "A9", "B9"):
                widths.setdefault(t["ball"], set()).update(t["w"])
        if widths.get("A3") != {0.104} or widths.get("B3") != {0.104} or widths.get("A9") != {0.1146} or widths.get("B9") != {0.1146}:
            bad.append("widths %s" % {k: sorted(v_) for k, v_ in widths.items()})
        move263(root, U, bad, info)                          # issue 263
        behind(root, bad, info)                              # issue 228
        guard232(bad, info)                                  # issue 232 (K323)
        nodes246(bad, info)                                  # issue 246 (K340)
        # a pair of no class: refused, named
        d2 = syn.folder(root, "noclass", ROWS, FAN, {}, BOARD % '["A*", "DC*"]')
        try:
            assign.run(d2, quiet=True)
            bad.append("noclass: no error")
        except data.FanError as e:
            if "W (WP / WN)" not in str(e):
                bad.append("noclass: %s" % e)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_pairs: %s" % "; ".join(bad))
        print("\n".join(info))
        return 1
    print("OK fanout_pairs: 5 pairs (A, DC, UD, W, RC) on their classes' layers, ring 1 / 2 at pitch inside the field, W on "
          "adjacent sites on L6, nothing between; a pair of no class refused; a low-priority ball behind seven pair units "
          "leaves by a via (issue 228); a pair the paths lose: banned in that choice and out on other sites, else the "
          "guard stops (issue 232, K323), a round not kept gives its part back; unit_nodes: the level knows a lone way's "
          "nodes, the paths lay its answer at once (issue 246, K340)")
    print("\n".join(info))
    return 0


if __name__ == "__main__":
    sys.exit(main())
