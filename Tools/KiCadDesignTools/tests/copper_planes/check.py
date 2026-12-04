"""Regression benchmark for the copper tools on a board with several plane layers and a ground net not called GND
(issue 77): copper/cu_sketch.py (planes from the layer roles, an area's own minimum width, measure), copper/plane_slots.py,
copper/copper_table.py (the general part, no power group), finishing/pour.py (the return-path report per plane),
finishing/stitch.py (the via sites on the planes), and the driver's copper step without power groups.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.copper_planes.check

The fixture, built by pcbnew in a temp board folder (nothing is written into the repository): a 30 x 30 mm six-layer
board, origin (100, 100), layer roles signal / ground / power / signal / ground / signal (two ground planes L2, L5 and
a power plane L3: the case of the RK3568 core board, DESIGN 4), ground net VSS, supplies VA and VB. Rule area BGA_U1
(10, 10)-(20, 20) on every copper layer. The rule files are the busroute bench's (copper to edge 0.254). Local mm:

    L2, L5  VSS whole                   L1  VSS whole, minwidth=0.3 (an outer pour)
    L3      VA: a dumbbell, west lobe (2, 2)-(11, 28), east lobe (13, 12)-(16, 18), joined by a bar x 11..13, 0.15 mm
            wide (y 14.925..15.075), inside BGA_U1; VB: (17, 2)-(28, 28); VSS: the whole remainder (gap 0.5)
    sketch  no `planes` line (the board folder's roles give L2 L3 L5); area BGA_U1 minwidth=0.1 10,10 20,20
    vias    0.6 / 0.3 through: VA (5, 5), (5, 25) feeds, (14.5, 13), (14.5, 17) in the east lobe ("balls");
            VB (25, 5), (25, 25), (18.5, 15); VSS (14, 4) in the remainder's top bay and a row of six at y 15,
            x 4.0 .. 8.0 every 0.8, in VA's west lobe
    pads    J1 through-hole 1.6 / 0.8: 1 VA (4, 20), 2 VB (26, 20), 3 VSS (14, 26), 4 VA (4, 23); TP1 an SMD pad of
            VA at (25, 10) on L1 with nothing joining it (VA's main piece holds J1.1 and J1.4: the larger one)
    tracks  L4, 0.15: SIG (16.3, 13)-(16.3, 17) in the 1 mm gap between VA's east lobe and VB (0.3 from VA);
            SIG2 (6, 14)-(6, 16) across the VSS via row

By hand:
  check     without a board: 0 errors (the 0.15 bar lies inside BGA_U1). Each a single error of its own: the area
            line left out -> [narrow] 0.150 below 0.2; the area moved to 14,10 20,20 (the bar outside) -> [narrow];
            the area's minwidth 0.16 -> [narrow] below 0.16 (inside area BGA_U1); `planes L2 L3` -> [planes] naming
            L2 L3 L5; with the board: the area's corner 20,21 -> [area]; an area BGA_X -> [area] no rule area
  apply     6 zones; minimum width 0.1 for the L2, L3, L5 zones (each reaches into BGA_U1), 0.3 for the L1 pour (an
            outer layer: the area holds on the planes by default); with `layers=L3` L2 and L5 keep 0.2; read back
            with --sketch gives the text unchanged
  measure   (KiCad's fill; ground and planes from board.toml, no --ground) ground VSS; planes L2 L3 L5, L1 not;
            plane pieces L2 1, L3 3, L5 1; the VSS zones not shrunk; VA on L3 one piece, its narrowest connection
            the bar, 0.150 (+-0.01): with the zone's 0.2 the bar would not fill and the east lobe would be cut off.
            A copy of the board outside a board folder without --ground: exit 2
  slots     L3, zone VA: one slot of the six VSS antipads, 4.0 + 2 x (0.3 + 0.127) = 4.854 (+-0.02) long, crossed
            by SIG2 on L4; VA's block (blocks = {VA = BGA_U1}) on L3: 2 feed vias, 2 vias in the area, narrowest
            connection 0.15 (+-0.01); no via cut off
  table     general part only: VA in 2 pieces (TP1.1 apart): exit 1; planes "L2 地  L3 电源  L5 地"; VSS 7 vias
  pours     return paths: L3 only (L2 and L5 have no drawn blocks): SIG 4.000 mm on L4 in a gap, 0 covered
  stitch    legal via sites (the finish step's rules): (14, 7) in the L3 VSS remainder: yes (under the one-power-plane
            rule it was no: not inside a VA / VB fill); (16.75, 7) in the L3 void between VSS and VB: no; (6, 22) deep
            in VA: yes; (10.7, 22) 0.3 from VA's edge, web 0.6: no
  driver    the copper step's pre-flight asks for nothing more (no [layout] sketch, no power group); its commands
            refill the board, measure it, run plane_slots on the board and the table; no busroute
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass. About half a minute.
"""
import contextlib, io, json, os, shutil, sys, tempfile, time
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.core import config, heavy
from Tools.KiCadDesignTools.copper import cu_sketch

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "..", "busroute", "bga065_bga080_6layer")
NAME = "planes"
OX, OY = 100.0, 100.0
NECK, NECK_TOL, SLOT, SLOT_TOL = 0.15, 0.01, 4.854, 0.02

BOARD_TOML = """[board]
name = "planes"
origin = [100.0, 100.0]

[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]

[power]
ground = "VSS"

[copper]
sketch = "copper.sketch"
skip_areas = []
pour_check = []

[copper.slots]
ref_layers = { L2 = ["L1"], L3 = ["L4"], L5 = ["L4", "L6"] }
report = 1.0
blocks = { VA = "BGA_U1" }

[copper.table]
nets = ["VSS", "VA", "VB"]

[finish]
pour_layers = ["L1"]

[finish.pour]
layers = ["L4"]
clearance = 0.2
min_width = 0.3
island_min = 2.0
thermal = 0.254
tune_margin = 0.5
sliver_w = 0.6
sliver_len = 1.0
neck_len = 3.0
gap_reach = 0.5
report_min_width = { L1 = 0.3, L2 = 0.2, L3 = 0.2, L4 = 0.3, L5 = 0.2, L6 = 0.3 }

[finish.stitch]
via = { size = 0.45, drill = 0.2 }
gnd_in = 0.05
outer = 0.2
lane = 0.25
pad = 0.25
crt = 0.1
edge = 0.8
plane_web = 0.6
via_gap = 0.3
gnd_spacing = 1.2
d_open = 4.0
d_dense = 3.0
d_rim = 3.5
edge_band = 4.0
min_gain = 6.0
piece_min = 1.5
long = 5.0
thin = 2.5
end_r = 2.5
dense = {}
feed_keep = {}
xtal_refs = []
xtal_grow = 0.6
"""
PLACE_TOML = """[rule_areas]
areas = [{ name = "BGA_U1", ref = "U1", label = "U1" }]
"""
SILK_TOML = """title = []
[sizes]
[place]
icon_width = 0.15
pad_silk = 0.15
silk_gap = 0.12
body_in = 0.25
edge = 0.35
item_gap = 0.2
reach = 1.6
[mask]
fine = {}
[a1]
parts = []
[labels]
texts = []
icons = []
"""
SKETCH = """# benchmark sketch of tests/copper_planes/check.py: two ground planes and a power plane, ground VSS
origin 100 100
gap 0.5
clearance 0.2
plane_clearance 0.127
minwidth 0.2
area BGA_U1 minwidth=0.1  10,10  20,20

region L2_VSS VSS L2 whole
region L5_VSS VSS L5 whole
region L1_VSS VSS L1 whole minwidth=0.3

# the power plane: two blocks, ground around them
region L3_VSS VSS L3 whole
region L3_VA VA L3                # dumbbell, the bar 0.15 wide inside BGA_U1
  2,2  11,2  11,14.925  13,14.925  13,12  16,12
  16,18  13,18  13,15.075  11,15.075  11,28  2,28
region L3_VB VB L3
  17,2  28,2  28,28  17,28
"""
AREA = "area BGA_U1 minwidth=0.1  10,10  20,20"
VARIANTS = {   # name: (replacement of AREA (or a line added), code, words in the one error)
    "no area": ("", "narrow", ("L3_VA", "0.150 mm wide", "minimum width 0.2")),
    "bar outside the area": ("area BGA_U1 minwidth=0.1  14,10  20,20", "narrow", ("L3_VA", "0.150 mm wide", "minimum width 0.2")),
    "area minwidth 0.16": ("area BGA_U1 minwidth=0.16  10,10  20,20", "narrow", ("L3_VA", "0.150 mm wide", "minimum width 0.16 (inside area BGA_U1)")),
    "planes L2 L3": (AREA + "\nplanes L2 L3", "planes", ("planes L2 L3", "L2 L3 L5")),
}
WITH_BOARD = {
    "area corner off": ("area BGA_U1 minwidth=0.1  10,10  20,21", "area", ("BGA_U1", "the rectangle (10, 10)-(20, 20)", "(20, 21)")),
    "area not on the board": ("area BGA_X minwidth=0.1  10,10  20,20", "area", ("BGA_X", "no rule area")),
}
PROBES = {"(14, 7) VSS remainder of L3": ((14.0, 7.0), True), "(16.75, 7) void on L3": ((16.75, 7.0), False),
          "(6, 22) inside VA": ((6.0, 22.0), True), "(10.7, 22) at VA's edge": ((10.7, 22.0), False)}


def board(path):
    b = pcbnew.CreateEmptyBoard()
    b.SetCopperLayerCount(6)
    nets = {}
    for n in ("VSS", "VA", "VB", "SIG", "SIG2"):
        nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
    P = lambda x, y: VECTOR2I(mm(x + OX), mm(y + OY))
    for x1, y1, x2, y2 in ((0, 0, 30, 0), (30, 0, 30, 30), (30, 30, 0, 30), (0, 30, 0, 0)):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    vias = [("VA", 5, 5), ("VA", 5, 25), ("VA", 14.5, 13), ("VA", 14.5, 17), ("VB", 25, 5), ("VB", 25, 25), ("VB", 18.5, 15),
            ("VSS", 14, 4)] + [("VSS", round(4.0 + 0.8 * k, 1), 15) for k in range(6)]
    for net, x, y in vias:
        v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(pcbnew.F_Cu, mm(0.6)); v.SetDrill(mm(0.3))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(nets[net]); b.Add(v)

    def footprint(ref, pads):
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(ref); fp.SetPosition(P(pads[0][2], pads[0][3])); b.Add(fp)
        for num, net, x, y, w, drill in pads:
            p = pcbnew.PAD(fp); p.SetNumber(num); p.SetPosition(P(x, y)); p.SetSize(pcbnew.F_Cu, VECTOR2I(mm(w), mm(w)))
            if drill:
                p.SetAttribute(pcbnew.PAD_ATTRIB_PTH); p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
                p.SetDrillSize(VECTOR2I(mm(drill), mm(drill))); p.SetLayerSet(pcbnew.PAD.PTHMask())
            else:
                p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT); p.SetLayerSet(pcbnew.PAD.SMDMask())
            p.SetNet(nets[net]); fp.Add(p)
    footprint("J1", [("1", "VA", 4, 20, 1.6, 0.8), ("2", "VB", 26, 20, 1.6, 0.8), ("3", "VSS", 14, 26, 1.6, 0.8), ("4", "VA", 4, 23, 1.6, 0.8)])
    footprint("TP1", [("1", "VA", 25, 10, 1.0, 0)])
    for net, x1, y1, x2, y2 in (("SIG", 16.3, 13, 16.3, 17), ("SIG2", 6, 14, 6, 16)):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(mm(0.15))
        t.SetLayer(pcbnew.In3_Cu); t.SetNet(nets[net]); b.Add(t)
    z = pcbnew.ZONE(b); z.SetZoneName("BGA_U1"); z.SetIsRuleArea(True); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    for f in (z.SetDoNotAllowZoneFills, z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
        f(False)
    o = z.Outline(); o.NewOutline()
    for x, y in ((10, 10), (20, 10), (20, 20), (10, 20)):
        o.Append(mm(x + OX), mm(y + OY))
    b.Add(z)
    pcbnew.SaveBoard(path, b)


def folder(root):
    d = os.path.join(root, NAME)
    os.makedirs(d)
    board(os.path.join(d, NAME + ".kicad_pcb"))
    # SaveBoard wrote a default project file (K12): the busroute bench's rule files instead
    shutil.copyfile(os.path.join(RULES, "bench.kicad_dru"), os.path.join(d, NAME + ".kicad_dru"))
    shutil.copyfile(os.path.join(RULES, "bench.kicad_pro"), os.path.join(d, NAME + ".kicad_pro"))
    for f, text in (("board.toml", BOARD_TOML), ("place.toml", PLACE_TOML), ("silk.toml", SILK_TOML), ("copper.sketch", SKETCH)):
        open(os.path.join(d, f), "w", encoding="utf-8", newline="\n").write(text)
    return d


def run(module, *args):
    r = heavy.kicad_py("Tools.KiCadDesignTools." + module, *args, encoding="utf-8", errors="replace")
    return r.returncode, "\n".join(l for l in (r.stdout + r.stderr).splitlines() if "image handler" not in l)


def errors(problems):
    return [p for p in problems if p[0] == "ERROR"]


def main():
    t0 = time.time()
    root = tempfile.mkdtemp(prefix="copper_planes_")
    fails, said = [], []

    def want(ok, text):
        if not ok:
            fails.append(text)
        return ok
    try:
        d = folder(root)
        pcb, sketch = os.path.join(d, NAME + ".kicad_pcb"), os.path.join(d, "copper.sketch")
        out = os.path.join(root, "out")
        os.makedirs(out)

        # ---- check: the text alone, then with the board
        sk = cu_sketch.load_sketch(sketch)
        want(sk.planes == {2, 3, 5} and sk.layers == 6, "planes from the board folder: %s, layers %s" % (sk.planes, sk.layers))
        probs = cu_sketch.check(sk)
        want(not errors(probs), "check without a board: %s" % probs)
        bad = os.path.join(d, "bad.sketch")
        for name, (line, code, words) in list(VARIANTS.items()) + list(WITH_BOARD.items()):
            open(bad, "w", encoding="utf-8", newline="\n").write(SKETCH.replace(AREA, line))
            if name in WITH_BOARD:
                rc, txt = run("copper.cu_sketch", "check", bad, "--board", pcb)
                errs = [l for l in txt.splitlines() if l.strip().startswith("ERROR")]
                want(rc == 1, "%s: exit %d" % (name, rc))
            else:
                errs = ["[%s] %s: %s" % (c, r, t) for lv, c, r, t in errors(cu_sketch.check(cu_sketch.load_sketch(bad)))]
            want(len(errs) == 1 and "[%s]" % code in errs[0] and all(w in errs[0] for w in words),
                 "variant '%s': wanted one [%s] error with %s, got %s" % (name, code, words, errs))
        os.remove(bad)
        rc, txt = run("copper.cu_sketch", "check", sketch, "--board", pcb)
        want(rc == 0 and "0 error(s)" in txt, "check with the board: exit %d\n%s" % (rc, txt))
        said.append("check (no board, 6 must-fail)")

        # ---- apply: the zones' minimum widths
        rc, txt = run("copper.cu_sketch", "apply", sketch, pcb)
        want(rc == 0 and "6 zones written" in txt, "apply: exit %d\n%s" % (rc, txt))
        b = pcbnew.LoadBoard(pcb)
        got = {z.GetZoneName(): round(z.GetMinThickness() / 1e6, 4) for z in b.Zones() if not z.GetIsRuleArea()}
        exp = {"cu-whole:L2_VSS": 0.1, "cu-whole:L5_VSS": 0.1, "cu-whole:L3_VSS": 0.1, "cu:L3_VA": 0.1, "cu:L3_VB": 0.1,
               "cu-whole:L1_VSS": 0.3}
        want(got == exp, "zone minimum widths: %s, wanted %s" % (got, exp))
        del b
        bi = cu_sketch.BoardInfo(pcb)
        l3 = cu_sketch.parse(SKETCH.replace(AREA, AREA.replace("minwidth=0.1", "minwidth=0.1 layers=L3")), bi.layers, cu_sketch.folder_of(sketch))
        w3 = {w["name"]: w["minwidth"] / 1e6 for w in bi.wanted(l3)}
        want(w3.get("cu-whole:L2_VSS") == 0.2 and w3.get("cu-whole:L5_VSS") == 0.2 and w3.get("cu:L3_VA") == 0.1,
             "area with layers=L3: %s" % w3)
        rc, txt = run("copper.cu_sketch", "read", pcb, "--sketch", sketch, "-o", os.path.join(root, "back.sketch"))
        back = open(os.path.join(root, "back.sketch"), encoding="utf-8").read() if rc == 0 else ""
        want(back == SKETCH, "read --sketch changed the sketch: exit %d\n%s\n%s" % (rc, txt, back))
        said.append("apply (minimum width 0.1 on the planes in the area, 0.3 on L1; layers=L3), read back")

        # ---- KiCad's fill, measure (ground and planes from board.toml)
        mj, dj = os.path.join(out, "measure.json"), os.path.join(out, "drc.json")
        rc, txt = run("copper.cu_sketch", "measure", pcb, "--refill", "--drc", dj, "--json", mj)
        want(rc == 0 and os.path.isfile(mj), "measure: exit %d\n%s" % (rc, txt))
        if os.path.isfile(mj):
            m = json.load(open(mj, encoding="utf-8"))
            z = {r["zone"]: r for r in m["zones"]}
            want(m["ground"] == ["VSS"], "measure's ground: %s" % m["ground"])
            want({k: v["plane"] for k, v in m["layers"].items()} == {"L1": False, "L2": True, "L3": True, "L5": True},
                 "plane layers: %s" % {k: v["plane"] for k, v in m["layers"].items()})
            want(m["plane_blocks"] == {"L2": 1, "L3": 3, "L5": 1}, "plane pieces: %s" % m["plane_blocks"])
            want(all(r["neck_note"] == "ground: not measured" for r in m["zones"] if r["net"] == "VSS"),
                 "VSS zones shrunk: %s" % {k: r["neck_note"] for k, r in z.items()})
            va = z.get("cu:L3_VA", {})
            want(va.get("pieces") == 1 and va.get("neck_mm") is not None and abs(va["neck_mm"] - NECK) <= NECK_TOL,
                 "VA on L3: pieces %s, neck %s %s" % (va.get("pieces"), va.get("neck_mm"), va.get("neck_note")))
        lone = os.path.join(root, "lone")
        os.makedirs(lone)
        shutil.copy(pcb, os.path.join(lone, NAME + ".kicad_pcb"))
        rc, txt = run("copper.cu_sketch", "measure", os.path.join(lone, NAME + ".kicad_pcb"))
        want(rc == 2 and "--ground" in txt, "measure outside a board folder without --ground: exit %d\n%s" % (rc, txt))
        said.append("measure (VSS from board.toml, planes L2 L3 L5, L3 3 pieces, VA neck %.3f)" % (va.get("neck_mm") or -1))

        # ---- plane slots
        rc, txt = run("copper.plane_slots", d, pcb, out)
        sj = json.load(open(os.path.join(out, "slots.json"), encoding="utf-8")) if rc == 0 else {}
        want(rc == 0, "plane_slots: exit %d\n%s" % (rc, txt))
        rows = [r for r in sj.get("slots", []) if r["layer"] == "L3" and r["zone"] == "cu:L3_VA" and r["vias"] == 6]
        want(len(rows) == 1 and abs(rows[0]["length"] - SLOT) <= SLOT_TOL and rows[0]["via_nets"] == ["VSS"] and rows[0]["crossing"] == ["SIG2"],
             "the slot of the VSS via row in VA on L3: %s" % rows)
        nk = sj.get("necks", {}).get("VA", {})
        want(nk.get("layer") == "L3" and nk.get("feeds") == 2 and nk.get("field_vias") == 2 and abs(nk.get("neck_mm", 0) - NECK) <= NECK_TOL,
             "VA's block neck: %s" % nk)
        want(sj.get("cut_off") == [], "vias cut off: %s" % sj.get("cut_off"))
        said.append("slots (VA's L3 slot %.3f, block neck %.3f)" % (rows[0]["length"] if rows else -1, nk.get("neck_mm", -1)))

        # ---- the copper table, general part only
        rc, txt = run("copper.copper_table", d, pcb, out)
        tt = open(os.path.join(out, "table.txt"), encoding="utf-8").read() if os.path.isfile(os.path.join(out, "table.txt")) else ""
        want(rc == 1 and "铜皮类未连接（pcbnew 连通块，填充后的板）: 1（3 个网络）" in tt and "未连上 VA" in tt and "[TP1.1]" in tt
             and "平面层（[layers] roles）: L2 地  L3 电源  L5 地" in tt and "地网络 VSS: 过孔 7 个" in tt and "Traceback" not in txt,
             "copper table: exit %d\n%s\n%s" % (rc, txt[-1500:], tt))
        said.append("table (general part, VA in 2 pieces: exit 1)")

        # ---- the pour report's return paths, per plane with blocks
        rc, txt = run("finishing.finish", d, "report", pcb, out, "fixture")
        pj = os.path.join(out, "pours_fixture.json")
        gr = json.load(open(pj, encoding="utf-8")).get("gap_runs") if os.path.isfile(pj) else None
        ok = gr is not None and list(gr) == ["L3"] and list(gr["L3"]["nets"]) == ["SIG"]
        want(ok and abs(gr["L3"]["total"]["L4"][0] - 4.0) < 1e-6 and gr["L3"]["total"]["L4"][1] == 0.0,
             "return paths: exit %d %s\n%s" % (rc, gr, txt[-1500:]))
        said.append("pours (SIG 4.000 mm in an L3 gap)")

        # ---- stitching via sites on the planes
        from Tools.KiCadDesignTools.finishing import stitch
        stitch.setup(config.load(d))
        S = stitch.scene(pcb)
        ok_, X, Y = stitch.legal_mask(S)
        R = S["R"]
        got = {k: bool(ok_[int(round((y - R.y0) * stitch.RES)), int(round((x - R.x0) * stitch.RES))]) for k, ((x, y), _) in PROBES.items()}
        want(got == {k: v for k, (_, v) in PROBES.items()}, "legal via sites: %s" % got)
        said.append("stitch (4 sites)")

        # ---- the driver's copper step: no line-order sketch, no power group
        from Tools.KiCadDesignTools import build
        cfg = config.load(d)
        miss = build.missing(cfg, "copper")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            build.Build(cfg, out, dry=True).step_copper()
        s = buf.getvalue()
        want(not miss and "--refill-zones" in s and "cu_sketch measure" in s
             and "copper.plane_slots %s %s" % (build.fw(d), build.fw(pcb)) in s and "copper.copper_table" in s and "busroute" not in s,
             "driver's copper step: missing %s\n%s" % (miss, s))
        said.append("driver (copper step without power groups)")
    except Exception:
        import traceback
        fails.append("exception: " + traceback.format_exc())
    secs = time.time() - t0
    if fails:
        print("FAIL copper_planes (%d) in %.0f s; temp dir kept: %s" % (len(fails), secs, root))
        print("\n".join("  " + f for f in fails))
    else:
        shutil.rmtree(root, ignore_errors=True)
        print("OK copper_planes: two ground planes and a power plane, ground VSS: %s; %.0f s" % ("; ".join(said), secs))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
