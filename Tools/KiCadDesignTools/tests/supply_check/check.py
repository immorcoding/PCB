"""Regression benchmark for copper/supply_check.py (the core-area supply check, issue 78).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.supply_check.check

Judged from outside: a board folder (board.toml with [supply_check], a board file filled by kicad-cli) in, the exit
code and the --json report out. Everything is built in a temp folder by pcbnew; nothing is written into the
repository. One refill (kicad-cli pcb drc --refill-zones --save-board, through core.heavy) and the flow worker (a
Python with scipy, through core.heavy): about half a minute.

The fixture: a six-layer board 30 x 30 mm (local mm, origin (100, 100); layers signal / ground / power / signal /
ground / signal, the power layer L3 = In2.Cu). A 5 x 5 ball array U1, pitch 0.65, round pads 0.30 on L1, centre at
(15, 15); ball (c, r) at (15 + (c - 2) 0.65, 15 + (r - 2) 0.65), via site (i, j) at (15 + (i - 2.5) 0.65, ...). Every
via 0.30 / 0.15 through all layers; every dog-bone 0.20 on L1 from the ball to its via site. Three supply nets, each
with an L3 zone (clearance 0.2, minimum width 0.1, islands kept, vias solid) drawn to a board edge:

            1     2     3     4     5
        A   .     .     .     .     .
        B   .     VA    .     VB    .        VA  B2 -> site (1, 1), C2 -> site (1, 3); a 0.254 tie B2 - C2 on L1;
        C   .     VA    .     VB    .            L3 zone x 0 .. 14.6, y 12 .. 15.65: west to the edge
        D   .     VD    .     VC    .        VB  B4 -> site (4, 1), C4 -> site (4, 3); L3 zone x 15.6 .. 30,
        E   .     VD    VD    .     .            y 12 .. 15.6: east to the edge, cut at x = 21 by ten vias of net
                                                 SX (y 12.0 .. 15.6, every 0.4: their 0.35 knock-outs overlap)
                                             VC  D4 -> site (4, 4); L3 zone: a 1.0 x 1.25 pad x 15.6 .. 16.6,
                                                 y 15.75 .. 17.0, then a corridor x 16.00 .. 16.15 (0.15 wide)
                                                 south to the edge (y 30)
                                             VD  D2 -> site (1, 4), E2 -> site (1, 5), E3 -> site (2, 5), no ties;
                                                 L3 zone: a box x 12.5 .. 15.2, y 15.8 .. 17.2 round the three vias,
                                                 then a neck y 16.4 .. 16.7 (0.30 wide) west to the edge (x 0)
By hand (widths to one grid cell, 0.0125, per piece):
  VA  B2 and C2 each: 2 ways out, 0.40 in all, narrowest 0.20: the cut takes the two dog-bones (0.20 + 0.20 = 0.40)
      rather than the ball's own dog-bone and the tie (0.20 + 0.254 = 0.454), the vias (pi x 0.15 = 0.471 each) or L3
      (wide); both pieces on L1, one at each ball's dog-bone.
  VB  B4 and C4: no way to the edge (the cut piece of L3 holds both vias and reaches no edge): listed by name, the
      net's "没接上 2"; the exit code stays 0 (the failure lines are not decided, issue 78).
  VC  D4: 1 way out, 0.15, on L3 in the corridor (narrower than the 0.20 dog-bone).
  VD  each ball alone: 1 way, 0.20 (its dog-bone: the neck hides behind it). The rail together (整路, the three pads
      as one source): 1 way, 0.30, on L3 in the neck (x <= 12.5, y 16.4 .. 16.7), narrower than the three dog-bones
      (0.60); with the dog-bones uncuttable (狗骨不算切口, source = pads + own vias, 3 of them) the same neck.
  Per rail also: VA together 2 ways, 0.40 (its two dog-bones), VB none (整路 and 狗骨不算切口 both 0 pieces), VC the
  corridor in both.
Positive, then the same board with the ten SX vias removed (VB: 2 balls with one way each, 0.20, their dog-bones), and
the data: a ref not on the board, a net pattern that matches no ball, no [supply_check]: exit 2, nothing measured;
the driver's route step runs the check when board.toml has [supply_check] (dry run) and not otherwise.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import contextlib, io, json, os, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.core import heavy
from Tools.KiCadDesignTools.copper import supply_check

OX = OY = 100.0
C = 15.0
P = 0.65
TOL = 0.02                       # mm: a hand width against the measured one (one grid cell per piece, and the end cells)
BOARD_TOML = """
[board]
name = "bench"
origin = [100.0, 100.0]
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[power]
ground = "GND"
[supply_check]
refs = %s
nets = %s
"""
BALLS = {(1, 1): "VA", (1, 2): "VA", (3, 1): "VB", (3, 2): "VB", (3, 3): "VC",
         (1, 3): "VD", (1, 4): "VD", (2, 4): "VD"}
VIAS = {(1, 1): (1, 1), (1, 2): (1, 3), (3, 1): (4, 1), (3, 2): (4, 3), (3, 3): (4, 4), (1, 3): (1, 4), (1, 4): (1, 5),
        (2, 4): (2, 5)}
ZONES = {
    "VA": [(0, 12), (14.6, 12), (14.6, 15.65), (0, 15.65)],
    "VB": [(15.6, 12), (30, 12), (30, 15.6), (15.6, 15.6)],
    "VC": [(15.6, 15.75), (16.6, 15.75), (16.6, 17.0), (16.15, 17.0), (16.15, 30), (16.0, 30), (16.0, 17.0), (15.6, 17.0)],
    "VD": [(0, 16.4), (12.5, 16.4), (12.5, 15.8), (15.2, 15.8), (15.2, 17.2), (12.5, 17.2), (12.5, 16.7), (0, 16.7)],
}
CUT = [(21.0, round(12.0 + 0.4 * k, 3)) for k in range(10)]


def ball(c, r):
    return (C + (c - 2) * P, C + (r - 2) * P)


def site(i, j):
    return (C + (i - 2.5) * P, C + (j - 2.5) * P)


def write(folder, cut=True, refs='["U1"]', nets='["V?"]', section=True):
    os.makedirs(folder)
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    netinfo = {}

    def net(n):
        if n not in netinfo:
            netinfo[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(netinfo[n])
        return netinfo[n]
    V = lambda p: VECTOR2I(mm(OX + p[0]), mm(OY + p[1]))
    for a, c in (((0, 0), (30, 0)), ((30, 0), (30, 30)), ((30, 30), (0, 30)), ((0, 30), (0, 0))):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetStart(V(a)); s.SetEnd(V(c)); s.SetWidth(mm(0.1))
        b.Add(s)
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("U1")
    b.Add(f)
    f.SetPosition(V((C, C)))
    for r in range(5):
        for c in range(5):
            p = pcbnew.PAD(f)
            p.SetNumber("%s%d" % ("ABCDE"[r], c + 1))
            p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, VECTOR2I(mm(0.30), mm(0.30)))
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)
            p.SetLayerSet(ls)
            p.SetPosition(V(ball(c, r)))
            f.Add(p)
            p.SetNet(net(BALLS.get((c, r), "GND")))

    def track(n, a, c, w):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(a)); t.SetEnd(V(c)); t.SetWidth(mm(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net(n))
        b.Add(t)

    def via(n, p):
        v = pcbnew.PCB_VIA(b); v.SetPosition(V(p)); v.SetWidth(mm(0.30)); v.SetDrill(mm(0.15)); v.SetNet(net(n))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        b.Add(v)
    for bc, n in BALLS.items():
        track(n, ball(*bc), site(*VIAS[bc]), 0.20)
        via(n, site(*VIAS[bc]))
    track("VA", ball(1, 1), ball(1, 2), 0.254)
    if cut:
        for p in CUT:
            via("SX", p)
    for k, (n, pts) in enumerate(ZONES.items()):
        z = pcbnew.ZONE(b)
        z.SetLayer(pcbnew.In2_Cu); z.SetNet(net(n)); z.SetAssignedPriority(k)
        z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.1))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for p in pts:
            ch.Append(V(p))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    path = os.path.join(folder, "bench.kicad_pcb")
    pcbnew.SaveBoard(path, b)
    toml = BOARD_TOML % (refs, nets)
    if not section:
        toml = toml.split("[supply_check]")[0]
    open(os.path.join(folder, "board.toml"), "w", encoding="utf-8").write(toml)
    heavy.kicad_cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--format", "json", "-o",
                    os.path.join(folder, "drc.json"), path, outputs=[os.path.join(folder, "drc.json")])
    return folder


def run(folder):
    """The check as a command: (exit code, its --json or None, its text)."""
    js = os.path.join(folder, "supply_check.json")
    if os.path.exists(js):
        os.remove(js)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = supply_check.main([folder, "--json", js])
    return rc, (json.load(open(js, encoding="utf-8")) if os.path.isfile(js) else None), buf.getvalue()


def main():
    root = tempfile.mkdtemp(prefix="supply_check_")
    bad, said = [], []

    def expect(what, got, want):
        if got != want:
            bad.append("%s: %r, expected %r" % (what, got, want))

    def near(what, got, want):
        if got is None or abs(got - want) > TOL:
            bad.append("%s: %r, expected %r +- %g" % (what, got, want, TOL))

    def balls(D, n):
        return {x["ball"]: x for x in D["nets"][n]["ball"]}
    try:
        # ---- the positive: VA fed twice, VB cut off by the via row, VC through the 0.15 corridor
        d = write(os.path.join(root, "pass"))
        rc, D, text = run(d)
        expect("positive: exit", rc, 0)
        if D is None:
            raise RuntimeError("no report:\n" + text)
        expect("positive: nets", sorted(D["nets"]), ["VA", "VB", "VC", "VD"])
        A = balls(D, "VA")
        for k in ("B2", "C2"):
            x = A[k]
            expect("VA %s: paths, layers" % k, (x["paths"], [p["layer"] for p in x["pieces"]]), (2, ["L1", "L1"]))
            near("VA %s: width" % k, x["width"], 0.40)
            near("VA %s: narrowest" % k, x["narrowest"], 0.20)
        # the two pieces sit on the two dog-bones (between ball and via, the midpoints)
        for k, (bc, s) in {"B2": ((1, 1), (1, 1)), "C2": ((1, 2), (1, 3))}.items():
            mids = sorted(tuple(round((u + v) / 2, 1) for u, v in zip(ball(*q), site(*VIAS[q]))) for q in ((1, 1), (1, 2)))
            got = sorted(tuple(round(c, 1) for c in p["at"]) for p in A[k]["pieces"])
            if any(abs(g[0] - m[0]) > 0.15 or abs(g[1] - m[1]) > 0.15 for g, m in zip(got, mids)):
                bad.append("VA %s: pieces at %s, expected near the dog-bones %s" % (k, got, mids))
        B = balls(D, "VB")
        expect("VB: no way out", sorted((k, x["paths"]) for k, x in B.items()), [("B4", 0), ("C4", 0)])
        expect("VB: listed", D["nets"]["VB"]["unfed"], ["U1.B4", "U1.C4"])
        expect("unfed in all", D["unfed"], 2)
        Cx = balls(D, "VC")["D4"]
        expect("VC D4: paths, layer", (Cx["paths"], [p["layer"] for p in Cx["pieces"]]), (1, ["L3"]))
        near("VC D4: width", Cx["width"], 0.15)
        if Cx["pieces"] and not (16.0 <= Cx["pieces"][0]["at"][0] <= 16.15 and Cx["pieces"][0]["at"][1] >= 16.9):
            bad.append("VC D4: the piece at %s, expected in the corridor (x 16.00 .. 16.15, south of 17.0)" % Cx["pieces"][0]["at"])
        # ---- per rail: the balls together, then with the dog-bones uncuttable
        R = D["nets"]["VD"]
        for k in ("D2", "E2", "E3"):
            x = balls(D, "VD")[k]
            expect("VD %s alone: paths, layer" % k, (x["paths"], [p["layer"] for p in x["pieces"]]), (1, ["L1"]))
            near("VD %s alone: width" % k, x["width"], 0.20)
        for key in ("rail", "plane"):
            x = R[key]
            expect("VD %s: paths, layer" % key, (x["paths"], [p["layer"] for p in x["pieces"]]), (1, ["L3"]))
            near("VD %s: width" % key, x["width"], 0.30)
            if x["pieces"] and not (x["pieces"][0]["at"][0] <= 12.6 and 16.4 <= x["pieces"][0]["at"][1] <= 16.7):
                bad.append("VD %s: the piece at %s, expected in the neck (x <= 12.5, y 16.4 .. 16.7)" % (key, x["pieces"][0]["at"]))
        expect("VD plane: own vias, balls without", (R["plane"]["own_vias"], R["plane"]["no_own_via"]), (3, []))
        x = D["nets"]["VA"]["rail"]
        expect("VA rail: paths, layers", (x["paths"], [p["layer"] for p in x["pieces"]]), (2, ["L1", "L1"]))
        near("VA rail: width", x["width"], 0.40)
        if not D["nets"]["VA"]["plane"]["width"] or D["nets"]["VA"]["plane"]["width"] <= 0.40:
            bad.append("VA plane: %r, expected wider than its two dog-bones" % D["nets"]["VA"]["plane"]["width"])
        expect("VB rail / plane: no way out", (D["nets"]["VB"]["rail"]["paths"], D["nets"]["VB"]["plane"]["paths"]), (0, 0))
        for key in ("rail", "plane"):
            x = D["nets"]["VC"][key]
            expect("VC %s: paths, layer" % key, (x["paths"], [p["layer"] for p in x["pieces"]]), (1, ["L3"]))
            near("VC %s: width" % key, x["width"], 0.15)
        said.append("VD alone 0.20 each (dog-bones); VD together %.3f and with the dog-bones uncuttable %.3f, both on L3 "
                    "in the neck at %s; VA together %.3f, VB none, VC %.3f" % (
                        R["rail"]["width"], R["plane"]["width"], R["plane"]["pieces"][0]["at"] if R["plane"]["pieces"] else None,
                        D["nets"]["VA"]["rail"]["width"], D["nets"]["VC"]["rail"]["width"]))
        for s in ("== VB：2 个球，接到板边 0，没接上 2（U1.B4 U1.C4）", "U1 B4（15.650, 14.350）：没有路到板边",
                  "整路（全部球的焊盘一起）：没有路到板边",
                  "合计：2 个球没有路到板边", "失败线未定"):
            if s not in text:
                bad.append("positive report: no %r" % s)
        said.append("VA B2 / C2: 2 ways, %.3f / %.3f, narrowest %.3f (two dog-bones); VB cut off by the via row: B4, C4 "
                    "listed, exit 0; VC D4: 1 way, %.3f on L3 (the corridor)" % (A["B2"]["width"], A["C2"]["width"],
                                                                              A["B2"]["narrowest"], Cx["width"]))

        # ---- the same without the via row: VB fed through its dog-bones
        rc, D2, text = run(write(os.path.join(root, "nocut"), cut=False))
        B = balls(D2, "VB") if D2 else {}
        expect("no cut: exit, unfed", (rc, D2 and D2["unfed"]), (0, 0))
        for k in ("B4", "C4"):
            if k in B:
                expect("no cut: VB %s paths" % k, B[k]["paths"], 1)
                near("no cut: VB %s width" % k, B[k]["width"], 0.20)
        said.append("without the via row VB B4 / C4: 1 way each, %s" % ", ".join("%.3f" % B[k]["width"] for k in sorted(B)))

        # ---- data the check cannot use: exit 2, nothing measured
        for name, kw, words in (("noref", {"refs": '["U1", "U9"]'}, "U9 not on the board"),
                                ("nonet", {"nets": '["V?", "VDD_*"]'}, "VDD_* match no ball"),
                                ("nosection", {"section": False}, "supply_check.refs is missing")):
            folder = os.path.join(root, name)
            os.makedirs(folder)
            shutil.copy(os.path.join(d, "bench.kicad_pcb"), folder)
            toml = BOARD_TOML % (kw.get("refs", '["U1"]'), kw.get("nets", '["V?"]'))
            if not kw.get("section", True):
                toml = toml.split("[supply_check]")[0]
            open(os.path.join(folder, "board.toml"), "w", encoding="utf-8").write(toml)
            rc, Dx, text = run(folder)
            expect("%s: exit 2, no report, says %r" % (name, words), (rc, Dx is None, words in text), (2, True, True))
        said.append("a ref not on the board, a pattern with no ball, no [supply_check]: exit 2")

        # ---- the driver's route step runs it when board.toml has [supply_check]
        from Tools.KiCadDesignTools import build
        from Tools.KiCadDesignTools.core import config
        for folder, want in ((d, True), (os.path.join(root, "nosection"), False)):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                build.Build(config.load(folder), os.path.join(root, "out"), dry=True).supply_check(os.path.join(root, "out"), "x.kicad_pcb")
            got = "copper.supply_check" in buf.getvalue() and "supply_check.json" in buf.getvalue()
            expect("driver: route step runs the check (%s)" % os.path.basename(folder), got, want)
        said.append("route step runs it with [supply_check]")
    except Exception as e:
        import traceback
        bad.append("stopped: %s\n%s" % (e, traceback.format_exc()))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(("FAIL supply_check: " if bad else "OK supply_check: ") + "; ".join(said))
    for x in bad:
        print("    " + x)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
