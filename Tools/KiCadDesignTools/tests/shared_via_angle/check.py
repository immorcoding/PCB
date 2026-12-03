"""Regression benchmark for the corner exception at shared vias (issue 128): the profile-C rule file's corner_shared_via,
the KiCad groups planning.fanout.draw writes for it, and planning.fanout.check's audit of those groups.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.shared_via_angle.check

Decided (user, 2026-12-02): two balls of one net that share a via have their two dog-bones meet at 90 degrees on it;
not a violation. Everything else that corner_angle reports stays reported. The fixture is built here, by pcbnew in a
temp folder: a 5 x 5 array, pitch 0.65, pads 0.30, centre (20, 20), rule area BGA_U1 +-2.6; the rule files are the
profile-C template's (templates/C-bga-065: its rule-area block written for BGA_U1 as make_project writes it, its
project file). Balls (c, r) at ((c - 2) * 0.65, (r - 2) * 0.65), via sites (i, j) at ((i - 2.5) * 0.65,
(j - 2.5) * 0.65), relative to the centre.

            1     2     3     4     5
        A   S1    S2    S3    S4    S5          ring: signals out on L1, one segment each to 0.3 outside the area
        B   S6    VDD_A VDD_A GND   S7
        C   S8    VDD_B GND   VDD_C S9
        D   S10   GND   VDD_B VDD_C S11
        E   S12   S13   S14   S15   S16

   O1  VDD_A B2 + B3 share site (2, 2) (-0.325, -0.325): dog-bones at 90 degrees
   O2  VDD_C C4 + D4 share site (4, 3) (0.975, 0.325): dog-bones at 90 degrees
   D   VDD_B C2 + D3 share site (2, 3) (-0.325, 0.325): diagonal, the dog-bones are in line (180 degrees)
   GND B4 site (4, 1), C3 site (3, 2), D2 site (1, 4): a via of each ball's own
   Dog-bones 0.254 (fan.toml bone), no ties. Drawn by the geometry step and planning.fanout.draw: three shared vias,
   three KiCad groups fanout_shared_via_U1_<balls> of two dog-bones each.
   By hand on the board (pcbnew, before the drawing), the counter-examples:
   x1  a GND track 0.09 x 0.15 from D2's via (-0.975, 0.975) towards (+, +): 90 degrees to D2's dog-bone, at a via
       no balls share
   x2  a VDD_C track 0.09 x 0.15 from O2's via towards (+, -): 90 degrees to C4's dog-bone (in line with D4's), a
       third track at a shared via
   x3  a 90 degree corner on L6 inside the rule area: SIG_C (22.0, 22.0) -> (22.4, 22.0) -> (22.4, 22.4)

Expected:
 1. the fan-out check on the board passes: 3 shared vias, 3 grouped, none left out.
 2. DRC with the template's rule file: track_angle at x1, x2, x3 only (net, layer and corner position each; two
    reports per corner), none between the dog-bones of O1, O2, D (at O2's via only x2's corner); the template's rule file is loaded (corner_angle fires) and names
    corner_shared_via.
 3. DRC with the same rule file less corner_shared_via: the same three plus O1 and O2 (the corner at the via's
    position, its net, F.Cu): the exception takes away exactly the corners of the two orthogonal shared vias of
    fan_geom.json, matched by position, layer and net; D (in line) is not a corner in either run.
 4. Must fail: a group fanout_shared_via_hand put round x3's two tracks (not a shared via) is an `exception` failure
    of the fan-out check (DRC would let that corner pass).
 5. A second draw writes the same bytes (the groups replaced, not added); stripping the fan-out group
    (core.boardtext strip) removes its groups with its copper.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. Two small DRCs through core.heavy, one at a time; a few
seconds.
"""
import collections, contextlib, io, json, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.core import boardtext, config, heavy, paths
from Tools.KiCadDesignTools.planning.fanout import check, draw, geometry, product
from Tools.KiCadDesignTools.project import make_project
from Tools.KiCadDesignTools.rules import drc_probe

TPL = os.path.join(paths.TEMPLATES, "C-bga-065")
P, H = 0.65, 0.325
C0 = (20.0, 20.0)
AREA = "BGA_U1"
MAP = """
A   S1    S2    S3    S4    S5
B   S6    VDD_A VDD_A GND   S7
C   S8    VDD_B GND   VDD_C S9
D   S10   GND   VDD_B VDD_C S11
E   S12   S13   S14   S15   S16
"""
VIAS = {"B2": (2, 2), "B3": (2, 2), "C4": (4, 3), "D4": (4, 3), "C2": (2, 3), "D3": (2, 3), "B4": (4, 1), "C3": (3, 2), "D2": (1, 4)}
BOARD_TOML = """
[board]
name = "bench"
template = "C-bga-065"
[layers]
roles = ["signal", "ground", "signal", "signal", "power", "signal"]
[power]
ground = "GND"
nets = ["VDD_A", "VDD_B", "VDD_C"]
"""
FAN_TOML = 'geo = "geo.json"\n[bga.U1]\nbone = 0.254\n'


def ball(c, r):
    return (round((c - 2) * P, 4), round((r - 2) * P, 4))


def site(i, j):
    return (round((i - 2.5) * P, 4), round((j - 2.5) * P, 4))


def at(p):
    return (round(C0[0] + p[0], 4), round(C0[1] + p[1], 4))


def grid():
    return [l.split() for l in MAP.strip().splitlines()]


def geo():
    pads = [{"ref": "U1", "num": "%s%d" % (row[0], c + 1), "net": row[c + 1], "layers": ["L1"], "r": 0.15, "pos": list(at(ball(c, r)))}
            for r, row in enumerate(grid()) for c in range(5)]
    return {"pads": pads, "rules": {"w_area": 0.09, "clr_area": 0.09, "via_area": [0.30, 0.15], "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
            "areas": {AREA: {"rect": [17.4, 17.4, 22.6, 22.6]}}}


def assignment():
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
    for name, s in VIAS.items():
        balls[name]["via"] = {"site": list(s)}
    return {"tool": "planning.fanout.assign", "version": product.VERSION, "bga": {"U1": {"balls": balls, "no_via": [], "crossings": []}}}


# the counter-examples drawn by hand: (case, net, layer, points, width)
HAND = [("x1", "GND", "F.Cu", [at(site(1, 4)), at((site(1, 4)[0] + 0.1061, site(1, 4)[1] + 0.1061))], 0.09),
        ("x2", "VDD_C", "F.Cu", [at(site(4, 3)), at((site(4, 3)[0] + 0.1061, site(4, 3)[1] - 0.1061))], 0.09),
        ("x3", "SIG_C", "B.Cu", [(22.0, 22.0), (22.4, 22.0), (22.4, 22.4)], 0.09)]


def make_board(path, hand_group=False):
    """The pads (one footprint), the rule area, an outline and the hand-drawn tracks; the fan-out is drawn later."""
    import pcbnew
    from pcbnew import VECTOR2I, FromMM as mm
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(nets[n])
        return nets[n]
    V = lambda p: VECTOR2I(mm(p[0]), mm(p[1]))
    for a, c in (((14, 14), (26, 14)), ((26, 14), (26, 26)), ((26, 26), (14, 26)), ((14, 26), (14, 14))):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts); s.SetStart(V(a)); s.SetEnd(V(c)); s.SetWidth(mm(0.1))
        b.Add(s)
    f = pcbnew.FOOTPRINT(b)
    f.SetReference("U1"); b.Add(f); f.SetPosition(V(C0))
    for q in geo()["pads"]:
        p = pcbnew.PAD(f)
        p.SetNumber(q["num"]); p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, VECTOR2I(mm(0.3), mm(0.3))); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); p.SetLayerSet(ls)
        p.SetPosition(V(q["pos"])); f.Add(p); p.SetNet(net(q["net"]))
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True); z.SetZoneName(AREA); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    for k in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
        getattr(z, k)(False)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((17.4, 17.4), (22.6, 17.4), (22.6, 22.6), (17.4, 22.6)):
        ch.Append(V((x, y)))
    ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    lay = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
    for case, n, L, pts, w in HAND:
        made = []
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(V(a)); t.SetEnd(V(c)); t.SetWidth(mm(w)); t.SetLayer(lay[L]); t.SetNet(net(n)); b.Add(t)
            made.append(t)
        if hand_group and case == "x3":
            g = pcbnew.PCB_GROUP(b); g.SetName(draw.SHARED + "_hand"); b.Add(g)
            for t in made:
                g.AddItem(t)
    pcbnew.SaveBoard(path, b)


def folder(root, name, hand_group=False):
    d = os.path.join(root, name)
    os.makedirs(d)
    json.dump(geo(), open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD_TOML)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(FAN_TOML)
    json.dump(assignment(), open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    cfg = config.load(d)
    make_board(cfg.pcb, hand_group)
    # the template's project file and rule file, the rule-area block written for this board's area (make_project's)
    shutil.copyfile(os.path.join(TPL, "C-bga-065.kicad_pro"), cfg.pro)
    tpl = open(os.path.join(TPL, "C-bga-065.kicad_dru"), encoding="utf-8").read()
    open(cfg.dru, "w", encoding="utf-8", newline="\n").write(
        make_project.AREA_BLOCK.sub(lambda m: make_project.area_block(tpl, [AREA]), tpl, count=1))
    return cfg


def quiet(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*a)
    return rc, buf.getvalue()


def run_check(cfg):
    js = os.path.join(cfg.dir, "fanout_check.json")
    rc, text = quiet(check.main, [cfg.dir, "--json", js])
    return rc, json.load(open(js, encoding="utf-8"))["bga"]["U1"], text


def main(argv):
    root = tempfile.mkdtemp(prefix="shared_via_angle_")
    bad, said = [], []

    def expect(what, got, want):
        if got != want:
            bad.append("%s: %r, expected %r" % (what, got, want))
    try:
        cfg = folder(root, "board")
        code, prod, _ = geometry.run(cfg.dir, quiet=True)
        D = prod["bga"]["U1"]
        expect("geometry exit, findings", (code, D["problems"], D["not_drawn"]), (0, [], []))
        shared = sorted((tuple(at(v["pos"])), v["net"], tuple(v["balls"])) for v in D["vias"] if len(v["balls"]) > 1)
        expect("shared vias of fan_geom.json", shared, sorted([(at(site(2, 2)), "VDD_A", ("B2", "B3")), (at(site(4, 3)), "VDD_C", ("C4", "D4")),
                                                               (at(site(2, 3)), "VDD_B", ("C2", "D3"))]))
        rc, text = quiet(draw.main, [cfg.dir])
        expect("draw", (rc, "3 shared vias' dog-bones grouped" in text), (0, True))
        board1 = open(cfg.pcb, "rb").read()
        names = re.findall(r'\n\t\(group "([^"]+)"', board1.decode("utf-8"))
        expect("KiCad groups on the board", sorted(names), ["fanout_shared_via_U1_B2_B3", "fanout_shared_via_U1_C2_D3", "fanout_shared_via_U1_C4_D4"])

        # 1. the fan-out check
        rc, C, _ = run_check(cfg)
        expect("fan-out check", (rc, C["failures"], len(C["shared"]), C["shared_grouped"], C["shared_ungrouped"]), (0, 0, 3, 3, []))

        # 2. DRC with the template's rule file; 3. without the exception
        dru = open(cfg.dru, encoding="utf-8").read()
        if not re.search(r'\(rule "corner_shared_via"', dru):
            bad.append("the template's rule file has no corner_shared_via")
        less = re.sub(r'\n\(rule "corner_shared_via"\n.*?\n\n', "\n\n", dru, count=1, flags=re.S)
        expect("rule file less the exception", ("corner_shared_via" in drc_probe.strip_comments(less), less != dru), (False, True))
        with_ex = drc_probe.corners(drc_probe.run_drc(cfg.pcb), cfg.pcb)
        without = drc_probe.corners(drc_probe.run_drc(cfg.pcb, less), cfg.pcb)
        K = "corner_angle"
        if any(n != 2 for n in list(with_ex.values()) + list(without.values())):
            bad.append("a corner not reported twice: %r %r" % (with_ex, without))
        place = lambda cs: dict(collections.Counter(k[:4] for k in cs))      # corners per (net, layer, position, rule)
        x = {(n, L, pts[0] if c != "x3" else pts[1], K): 1 for c, n, L, pts, w in HAND}
        expect("corners with the exception", place(with_ex), x)
        y = collections.Counter(x)
        y.update({("VDD_A", "F.Cu", at(site(2, 2)), K): 1, ("VDD_C", "F.Cu", at(site(4, 3)), K): 1})
        expect("corners without the exception", place(without), dict(y))
        taken = sorted(k[:3] for k in set(without) - set(with_ex))
        ortho = sorted((n, "F.Cu", p) for p, n, b in shared if n != "VDD_B")
        expect("corners the exception takes away = the orthogonal shared vias (net, layer, position)", taken, ortho)
        said.append("DRC: %d reports at %d corners with the exception, %d at %d without; taken away exactly the 2 orthogonal "
                    "of 3 shared vias" % (sum(with_ex.values()), len(with_ex), sum(without.values()), len(without)))

        # 4. a group of the name round a corner that is no shared via: the check fails it
        c2 = folder(root, "hand_group", hand_group=True)
        geometry.run(c2.dir, quiet=True)
        quiet(draw.main, [c2.dir])
        rc, C, text = run_check(c2)
        F = {k: v for k, v in C["fail"].items() if v}
        expect("must fail: a group off a shared via", (rc, list(F), [f["group"] for f in F.get("exception", [])], C["shared_grouped"]),
               (1, ["exception"], [draw.SHARED + "_hand"], 3))
        if "fanout_shared_via_hand" not in text:
            bad.append("the check's report does not name the group:\n" + text)

        # 5. the same bytes again; stripped with the copper
        rc, _ = quiet(draw.main, [cfg.dir])
        expect("second draw: same bytes", (rc, open(cfg.pcb, "rb").read() == board1), (0, True))
        rc, _ = quiet(boardtext.strip, cfg.pcb, [draw.GROUP], cfg.origin)
        left = open(cfg.pcb, encoding="utf-8").read()
        expect("strip: groups and dog-bones left", (left.count("\n\t(group "), left.count('\n\t\t(net "VDD_A")')), (0, 0))
        said.append("check: 3 shared vias, 3 grouped; a hand group off a shared via fails; same bytes twice; strip removes the groups")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(("FAIL shared_via_angle: " if bad else "OK shared_via_angle: ") + "; ".join(said))
    for b in bad:
        print("    " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
