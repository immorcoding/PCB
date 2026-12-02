"""Regression benchmark of routing/busroute/pair_check: the differential-pair checks and table (PROC-15; spec #64 E,
issue 81).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.pair_check.check [--keep]

Fixture (bga065_pairs_6layer/, built in a temp folder): a 50 x 50 mm six-layer board (JLC06161H-3313E stackup), U1 an
0.65 mm BGA with the RK3568's real pads of five pairs and the ground ball beside each pair's channel (0.30 round, at
their real positions in the package footprint, pad-to-die = the real in-package lengths), its rule area (package
19 x 19 mm + 1 mm), U2 the far end (0.4 mm round pads 0.8 apart, a DDR3 part's pitch). Sources, read on
2026-12-01 (not on main):
  ball positions   origin/probe/rk3568-tools rk3568_ddr3_core/lib/rk3568_ddr3_core.pretty/BGA-636_19x19mm_Layout28x28_P0.65mm.kicad_mod
  ball names       ...                       rk3568_ddr3_core/lib/rk3568_pins.json (DDR3_DQS0P = G1 ...; the ground balls VSS_*)
  in-package mm    ...                       rk3568_ddr3_core/lib/rk3568_pin_length_mm.json (Rockchip RK3568_Package_PinLength
                   V1.0 Draft, in mm); P - N: DQS0 -0.2487, DQS1 -0.1631, DQS2 +0.3417, DQS3 +0.0855, CLK +0.2189 (the
                   wiki's ddr3-routing.md: 9.8 / 6.4 / 13.4 / 3.4 / 8.6 mil)
Each pair as the prototype of #37 draws it (origin/prototype/diff-pair-look rk3568_ddr3_core/probes/diffpair_proto/
draw.py; decisions in issue 37): exit 1A (the inner ball's line 45 degrees into the channel on the ground ball's side,
the outer ball's line 0.071 off its pad centre, 0.1016 wide inside the package edge, centres 0.254 apart), then 0.104
wide on L1 at a gap of 0.15; rounded-rectangle ears on the outer (short) line, pointing away from the partner, from the
package edge on: the fewest ears of at most 0.20 mm that add the need (0.7552 mm the inner line runs longer on the board
+ the in-package difference), one height per pair, radius h / 2, legs 3W apart; the far end fans 45 degrees out to the
two pads. CLK changes L1 -> L4 (0.103 wide, gap 0.20) -> L1 through two via pairs (0.4 / 0.2, 0.60 apart, a ground via
0.60 from each on the incoming side); DQS3 carries a pair serpentine (two bends, pitch 0.81, amplitude 1.2, P and N
concentric arcs). The rule file's block is written by rules.len_rules from board.toml [[pairs.group]].

Expected:
  positive  exit 0, no 失败 item; the ears the prototype found: DQS0 5 x 0.176, DQS1 3 x 0.173, DQS2 2 x 0.181,
            DQS3 4 x 0.184, CLK 5 x 0.171 mm (#37), on the outer line; every |skew| <= 0.15; P / N lengths = DRC's to
            0.0001; the predicted uncoupled length of each pair = DRC's to 0.0001 (DRC prints 4 decimals: 0.00015);
            CLK: 2 vias each, layers L1-L4-L1, via pitch 0.600, nearest ground via 0.600; DQS3: one serpentine of 2
            bends x 1.200; gaps of the parallel runs L1 0.15, L4 0.20; every line under the generated skew and gap rules
  budget    [[pairs.group]] uncoupled = 0.1: each pair fails "uncoupled" (no DRC run)
  must fail (each its own kind on its own pair):
            ear-inward  DQS2's ears turned towards its partner
            ear-longer  DQS3's ears on P (the inner, longer line) instead of N
            rule        the skew rule's condition without DQS1_P (KiCad would skip the pair silently, #44 E4)
            layers      CLK_N through L3, CLK_P through L4
Two DRC runs (the positive board and the rule case), each through core.heavy. Prints one line, `OK ...` or `FAIL ...`;
exit code 0 = pass. --keep leaves the temp folder.
"""
import contextlib, io, math, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "bga065_pairs_6layer")
import pcbnew                                                                   # noqa: E402
from Tools.KiCadDesignTools.core import config                                  # noqa: E402
from Tools.KiCadDesignTools.routing.busroute.board import write                 # noqa: E402
from Tools.KiCadDesignTools.routing.busroute import pair_check                  # noqa: E402
from Tools.KiCadDesignTools.rules import len_rules                              # noqa: E402

OX = OY = 100.0
CU = {"L%d" % (i + 1): n for i, n in enumerate(["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"])}
C = (35.0, 35.0)                      # U1's centre, local mm
TOL = 0.00015                         # DRC prints 4 decimals
# the real data (module text): ball -> position in the footprint (mm), in-package length (mm)
BALL = {"G1": (-8.775, -4.875), "G2": (-8.125, -4.875), "F1": (-8.775, -5.525),
        "L1": (-8.775, -2.275), "L2": (-8.125, -2.275), "K1": (-8.775, -2.925),
        "A11": (-2.275, -8.775), "B11": (-2.275, -8.125), "A10": (-2.925, -8.775),
        "A15": (0.325, -8.775), "B15": (0.325, -8.125), "A14": (-0.325, -8.775),
        "A4": (-6.825, -8.775), "B4": (-6.825, -8.125), "A3": (-7.475, -8.775)}
DIE = {"G1": 6.8402, "G2": 7.0889, "L1": 6.1193, "L2": 5.9562, "A11": 6.5096, "B11": 6.1679,
       "A15": 6.7307, "B15": 6.8162, "A4": 7.97, "B4": 8.1889}
# base, outer ball (its net), inner ball (its net), the ground ball on the channel side
PAIRS = [("DQS0", "G1", "DQS0_P", "G2", "DQS0_N", "F1"), ("DQS1", "L1", "DQS1_N", "L2", "DQS1_P", "K1"),
         ("DQS2", "A11", "DQS2_P", "B11", "DQS2_N", "A10"), ("DQS3", "A15", "DQS3_N", "B15", "DQS3_P", "A14"),
         ("CLK", "A4", "CLK_N", "B4", "CLK_P", "A3")]
PROTO = {"DQS0": (5, 0.176), "DQS1": (3, 0.173), "DQS2": (2, 0.181), "DQS3": (4, 0.184), "CLK": (5, 0.171)}   # #37
P_ = 0.65                             # ball pitch
W_IN, W, W4 = 0.1016, 0.104, 0.103    # inside the package edge; L1 / L6; L4
CC, CC4 = 0.254, 0.303                # centre distance of the pair on L1, L4
OFF = P_ / 2 - CC                     # 0.071
VO, VI = -OFF, -P_ / 2                # outer / inner line (v); the channel and its ground ball are on -v
VC = (VO + VI) / 2
U0 = 9.5 - 8.775                      # package edge (19 mm package, outer row at 8.775)
AREA = 9.5 + 1.0                      # rule area half size: package + 1 mm (profile C, the survey's place.toml)
EAR_MAX = 0.20
BOARD_A = CC * math.sqrt(2) + (OFF + P_ / 2)    # 0.7552: what the inner line runs longer on the board (exit 1A)
U_F, FAN = 13.0, 0.4 - CC / 2         # far end: the fan starts here, the pads 0.8 apart
UV = (6.0, 10.0)                      # CLK's two via pairs
VIA = (0.4, 0.2)
UM, PITCH, AMP = 5.0, 0.81, 1.2       # DQS3's pair serpentine
GV = math.sqrt(0.6 ** 2 - 0.25 ** 2)  # a ground via 0.25 out from the signal via's line, 0.60 from it


def r6(p):
    return (round(p[0], 6), round(p[1], 6))


def ear_plan(need):
    """#37's rule: the fewest ears of at most EAR_MAX, then one height that adds `need` (an ear adds h (pi - 2))."""
    n = max(1, math.ceil(need / (EAR_MAX * (math.pi - 2)) - 1e-9))
    return n, need / (n * (math.pi - 2))


class Line:
    """One line of a pair in the pair's frame (u out of the package, v across), as pieces."""

    def __init__(self, net, start, layer, w):
        self.net, self.p, self.layer, self.w, self.items = net, start, layer, w, []

    def to(self, q, w=None):
        q = r6(q)
        self.items.append(("seg", self.layer, self.p, q, w or self.w))
        self.p = q

    def arc(self, m, b):
        m, b = r6(m), r6(b)
        self.items.append(("arc", self.layer, self.p, m, b, self.w))
        self.p = b

    def via(self, layer, w):
        self.items.append(("via", self.p))
        self.layer, self.w = layer, w


def ears(line, n, h, s, vb):
    """n rounded-rectangle ears of height h on `line` (at v = vb, heading +u), pointing to s * v."""
    r = h / 2
    top = max(0.15, 4 * W - 2 * r)           # legs 3W apart, edge to edge (#37 correction)
    c45 = math.cos(math.pi / 4)
    x = line.p[0]
    for k in range(n):
        line.arc((x + r * c45, vb + s * (r - r * c45)), (x + r, vb + s * r))
        line.arc((x + 2 * r - r * c45, vb + s * (r + r * c45)), (x + 2 * r, vb + s * h))
        line.to((x + 2 * r + top, vb + s * h))
        line.arc((x + 2 * r + top + r * c45, vb + s * (r + r * c45)), (x + 3 * r + top, vb + s * r))
        line.arc((x + 4 * r + top - r * c45, vb + s * (r - r * c45)), (x + 4 * r + top, vb))
        x += 4 * r + top
        if k < n - 1:
            line.to((x + top, vb))
            x += top


def serpentine(line, d, humps):
    """RTE-7 humps of the pair's centre line (pitch PITCH, amplitude AMP, towards +v) offset by d (P and N concentric)."""
    r = PITCH / 2
    x0 = line.p[0]
    for _ in range(humps):
        c = (x0, VC + r); q = r - d
        line.arc((c[0] + q * math.cos(-math.pi / 4), c[1] + q * math.sin(-math.pi / 4)), (x0 + r - d, VC + r))
        line.to((x0 + r - d, VC + AMP - r))
        c = (x0 + 2 * r, VC + AMP - r); q = r + d
        line.arc((c[0], c[1] + q), (x0 + 3 * r + d, VC + AMP - r))
        line.to((x0 + 3 * r + d, VC + r))
        c = (x0 + 4 * r, VC + r); q = r - d
        line.arc((c[0] + q * math.cos(5 * math.pi / 4), c[1] + q * math.sin(5 * math.pi / 4)), (x0 + 4 * r, VC + d))
        x0 += 4 * r


def pair_lines(base, outer_net, inner_net, need, case):
    """The two lines of one pair, the ground vias, the far pads (all in the pair's frame)."""
    o = Line(outer_net, (0.0, 0.0), "L1", W_IN)
    i = Line(inner_net, (-P_, 0.0), "L1", W_IN)
    o.to((OFF, VO)); o.to((U0, VO)); o.w = W
    i.to((-P_ / 2, VI)); i.to((U0, VI)); i.w = W
    n, h = ear_plan(need)
    on_inner = case == "longer" and base == "DQS3"
    s = -1 if case == "inward" and base == "DQS2" else 1
    if on_inner:
        ears(i, n, h, -1, VI)
    else:
        ears(o, n, h, s, VO)
    gnd = []
    if base == "DQS3":
        for ln, d in ((o, VO - VC), (i, VI - VC)):
            ln.to((UM, ln.p[1])); serpentine(ln, d, 2)
    if base == "CLK":
        mid = {o.net: "L4", i.net: "L4"}
        if case == "layers":
            mid[o.net] = "L3"
        for k, uv in enumerate(UV):
            for ln, sg in ((o, 1), (i, -1)):
                lay, w, cc = ("L1", W, CC) if k == 1 else (mid[ln.net], W4, CC4)
                hc = (CC if k == 0 else CC4) / 2
                ln.to((uv - (0.30 - hc), VC + sg * hc))
                ln.to((uv, VC + sg * 0.30))
                ln.via(lay, w)
                ln.to((uv + 0.30 - cc / 2, VC + sg * cc / 2))
                gnd.append(r6((uv - GV, VC + sg * 0.55)))
    for ln, sg in ((o, 1), (i, -1)):
        ln.to((U_F, ln.p[1]))
        ln.to((U_F + (0.4 - abs(ln.p[1] - VC)), VC + sg * 0.4))
    return o, i, gnd


def make_board(tmp, case=None):
    """The fixture board in tmp (bench.kicad_pcb, its data files, the rule block from len_rules)."""
    pcb = os.path.join(tmp, "bench.kicad_pcb")
    shutil.copyfile(os.path.join(FIXTURE, "six_layer.kicad_pcb"), pcb)
    b = pcbnew.LoadBoard(pcb)
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    nets = {}

    def net(name):
        if name not in nets:
            nets[name] = pcbnew.NETINFO_ITEM(b, name); b.Add(nets[name])
        return nets[name]
    for a, c in (((0, 0), (50, 0)), ((50, 0), (50, 50)), ((50, 50), (0, 50)), ((0, 50), (0, 0))):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    segs, vias, arcs, far = [], [], [], []
    soc = []
    for base, ob, onet, ib, inet, gb in PAIRS:
        need = BOARD_A + DIE[ib] - DIE[ob]
        U = (-1.0, 0.0) if BALL[ob][0] == -8.775 else (0.0, -1.0)      # out of the package: west or north edge
        Vv = ((BALL[ob][0] - BALL[gb][0]) / P_, (BALL[ob][1] - BALL[gb][1]) / P_)
        X = lambda p, ob=ob, U=U, Vv=Vv: r6((C[0] + BALL[ob][0] + p[0] * U[0] + p[1] * Vv[0], C[1] + BALL[ob][1] + p[0] * U[1] + p[1] * Vv[1]))
        o, i, gnd = pair_lines(base, onet, inet, need, case)
        soc += [(ob, onet, DIE[ob]), (ib, inet, DIE[ib]), (gb, "GND", 0.0)]
        for ln in (o, i):
            for it in ln.items:
                if it[0] == "seg":
                    segs.append((ln.net, it[1], X(it[2]), X(it[3]), it[4]))
                elif it[0] == "arc":
                    arcs.append((ln.net, it[1], X(it[2]), X(it[3]), X(it[4]), it[5]))
                else:
                    vias.append((ln.net, X(it[1])) + VIA + (True,))
            far.append((ln.net, X(ln.p)))
        vias += [("GND", X(g)) + VIA + (False,) for g in gnd]
    for ref, pads, size in (("U1", [(BALL[bl], n, d) for bl, n, d in soc], 0.3), ("U2", [((x - C[0], y - C[1]), n, 0.0) for n, (x, y) in far], 0.4)):
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(ref); fp.SetPosition(V(*C))
        for k, (xy, n, die) in enumerate(pads):
            p = pcbnew.PAD(fp); p.SetNumber(str(k + 1)); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetLayerSet(pcbnew.PAD.SMDMask())
            p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.VECTOR2I(mm(size), mm(size)))
            p.SetPosition(V(C[0] + xy[0], C[1] + xy[1])); p.SetNet(net(n))
            if die:
                p.SetPadToDieLength(mm(die))
            fp.Add(p)
        b.Add(fp)
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True); z.SetZoneName("BGA_SOC"); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    for flag in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
        if hasattr(z, flag):
            getattr(z, flag)(False)
    ol = z.Outline(); ol.NewOutline()
    for x, y in ((-AREA, -AREA), (AREA, -AREA), (AREA, AREA), (-AREA, AREA)):
        ol.Append(V(C[0] + x, C[1] + y))
    b.Add(z)
    owned = sorted({s[0] for s in segs} | {"GND"})
    for n in owned:
        net(n)
    pcbnew.SaveBoard(pcb, b)
    write(pcb, pcb, "bench", segs, vias, owned, (OX, OY), CU, arcs=arcs)
    for f in ("board.toml", "bench.kicad_pro", "bench.kicad_dru", "routes_pairs.py"):    # the project after SaveBoard
        shutil.copyfile(os.path.join(FIXTURE, f), os.path.join(tmp, f))
    quiet = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")     # len_rules prints its report (and reconfigures stdout)
    with contextlib.redirect_stdout(quiet):
        code = len_rules.main([pcb])
    if code != 0:
        quiet.seek(0)
        raise RuntimeError("len_rules on the fixture: exit %d %s" % (code, quiet.buffer.getvalue().decode("utf-8")))
    if case == "rule":                                          # the skew rule loses DQS1_P
        dru = os.path.join(tmp, "bench.kicad_dru")
        t = open(dru, encoding="utf-8").read()
        m = re.search(r'\(rule "ddr_skew"\n  \(condition "([^"]*)"\)', t)
        cond = " || ".join(x for x in m.group(1).split(" || ") if x != "A.NetName == 'DQS1_P'")
        open(dru, "w", encoding="utf-8", newline="\n").write(t[:m.start(1)] + cond + t[m.end(1):])
    return pcb


def evaluate(tmp, drc):
    cfg = config.load(tmp)
    lim = pair_check.limits_from(os.path.join(tmp, "routes_pairs.py"))
    return pair_check.run(cfg, os.path.join(tmp, "bench.kicad_pcb"), lim, drc=drc)


def kinds(res):
    return {(r["base"], k) for r in res["pairs"] for k, _ in r["fail"]}


def main(argv):
    keep = "--keep" in argv
    tmp = tempfile.mkdtemp(prefix="pair_check_")
    fails, F = [], None
    F = fails.append
    numbers = {}
    try:
        t = os.path.join(tmp, "pos"); os.makedirs(t)
        make_board(t)
        res = evaluate(t, drc=True)
        numbers["table"] = pair_check.table(res)
        rows = {r["base"]: r for r in res["pairs"]}
        if sorted(rows) != sorted(p[0] for p in PAIRS):
            F("pairs found: %s" % sorted(rows))
        for r in res["pairs"]:
            for k, t_ in r["fail"]:
                F("positive %s %s: %s" % (r["base"], k, t_))
        for base, ob, onet, ib, inet, gb in PAIRS:
            r = rows.get(base)
            if not r or "uncoupled" not in r:
                continue
            e = r["ears"].get(onet)
            got = (e["count"], sorted(set(e["heights"]))) if e else None
            if got != (PROTO[base][0], [PROTO[base][1]]) or set(r["ears"]) != {onet}:
                F("%s ears %r on %s, prototype %d x %.3f on %s" % (base, got, sorted(r["ears"]), PROTO[base][0], PROTO[base][1], onet))
            if abs(r["skew"]) > 0.15:
                F("%s skew %.4f over 0.15" % (base, r["skew"]))
            for n in (r["P"], r["N"]):
                d = r["drc_len"].get(n)
                if d is None or abs(d - r["len"][n]) > TOL:
                    F("%s length %.4f, DRC %s" % (n, r["len"][n], d))
            u = r["uncoupled"]
            if u.get("drc") is None or abs(u["drc"] - u["predicted"]) > TOL:
                F("%s uncoupled predicted %.4f, DRC %s" % (base, u["predicted"], u.get("drc")))
            numbers[base] = (u["predicted"], u.get("drc"), r["skew"])
            if r["rules"]["skew"] != {r["P"]: "ddr_skew", r["N"]: "ddr_skew"} or r["rules"]["gap"] != {r["P"]: ["ddr_gap"], r["N"]: ["ddr_gap"]}:
                F("%s rules %r" % (base, r["rules"]))
            want_gap = {"L1": [0.15, 0.15]} if base != "CLK" else {"L1": [0.15, 0.15], "L4": [0.2, 0.2]}
            if r["gap"] != want_gap:
                F("%s gaps %r, want %r" % (base, r["gap"], want_gap))
        ck = rows.get("CLK")
        if ck and "vias" in ck:
            if ck["vias"] != {"CLK_P": 2, "CLK_N": 2} or ck["layers"]["CLK_P"] != ["L1", "L4", "L1"] or ck["layers"]["CLK_N"] != ["L1", "L4", "L1"]:
                F("CLK vias %r layers %r" % (ck["vias"], ck["layers"]))
            if [round(d, 3) for d in ck["via_pitch"]] != [0.6] * 2 or len(ck["gnd_via"]) != 4 or any(abs(d - 0.6) > 0.0005 for d in ck["gnd_via"]):
                F("CLK via pitch %r, ground vias %r" % (ck["via_pitch"], ck["gnd_via"]))
        d3 = rows.get("DQS3")
        if d3 and d3.get("serpentines") != [{"bends": 2, "amp": 1.2}]:
            F("DQS3 serpentines %r" % (d3.get("serpentines"),))
        # ---- the budget: [[pairs.group]] uncoupled below every pair's prediction
        bt = os.path.join(t, "board.toml")
        txt = open(bt, encoding="utf-8").read()
        open(bt, "w", encoding="utf-8").write(txt.replace("skew = 0.15 ", "skew = 0.15\nuncoupled = 0.1 "))
        rb = evaluate(t, drc=False)
        if {b for b, k in kinds(rb) if k == "uncoupled"} != set(rows) or {k for b, k in kinds(rb)} != {"uncoupled"}:
            F("budget 0.1: fails %r, want uncoupled on every pair" % sorted(kinds(rb)))
        # ---- must fail
        for case, base, kind, drc in (("inward", "DQS2", "ear-inward", False), ("longer", "DQS3", "ear-longer", False),
                                      ("rule", "DQS1", "rule", True), ("layers", "CLK", "layers", False)):
            t2 = os.path.join(tmp, case); os.makedirs(t2)
            make_board(t2, case)
            rn = evaluate(t2, drc=drc)
            got = kinds(rn)
            if (base, kind) not in got or any(k == kind and b != base for b, k in got):
                F("must fail %s: %s %s expected, got %r" % (case, base, kind, sorted(got)))
            numbers[case] = sorted(got)
    finally:
        if fails:
            print("FAIL pair_check (%d); temp dir kept: %s" % (len(fails), tmp))
            print("\n".join("  " + f for f in fails))
            if "table" in numbers:
                print("\n".join(numbers["table"]))
        else:
            if not keep:
                shutil.rmtree(tmp, ignore_errors=True)
            print("OK pair_check: 5 RK3568 pairs (real balls, in-package lengths), ears as the prototype, uncoupled "
                  "predicted = DRC to 0.0001 (%s); budget; 4 must-fail cases" % ", ".join(
                      "%s %.4f" % (b, numbers[b][1]) for b in [p[0] for p in PAIRS] if b in numbers))
            if keep:
                print("\n".join(numbers.get("table", [])))
                for c in ("inward", "longer", "rule", "layers"):
                    print("  %s: %s" % (c, numbers.get(c)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
