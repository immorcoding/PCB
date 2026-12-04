"""Regression benchmark for placement/place.py (parts placed beside another on any side), place_check's beside item
and the driver's layout step on a board without a line-order sketch, copper sketch or [probe] (issue 70).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.place.check

Fixture main_mem_west_north/ (board.toml, place.toml, DESIGN.md): one main chip U1 (BGA-196, 15 x 15 mm body) at
(25, 25), two memories (BGA-96, 9 x 13 mm body, balls +-3.2 x +-6.0, 0.4 mm pads) 7.5 mm from its body and moved
4 mm towards its north-west corner, a 0402 R1 east of it in the old form, R2 not listed. The bench copies the folder
into a temp directory, builds the board file there from KiCad library footprints (every part at the origin) and
copies the busroute bench's profile-C rule files next to it. Expected values, by hand (local mm):

  U2 west_of U1, rot 0:   x = 25 - 7.5 - 7.5 - 4.5 = 5.5,  y = 25 - 4 = 21
  U3 north_of U1, rot 90: body 13 wide x 9 tall: y = 25 - 7.5 - 7.5 - 4.5 = 5.5,  x = 25 - 4 = 21
  R1 east_of U1, rot 0:   x = 25 + 7.5 + 2 + 0.525 = 35.025,  y = 25
  rule areas (body + 1): BGA_MCU 16.5..33.5 square, BGA_SDRAM x 0..11 y 13.5..28.5, BGA_MEM_N x 13.5..28.5 y 0..11
  place_check beside: body gap 7.5 / 7.5 / 2.0; ball-field gap (pad copper) 25 - 6.7 - (5.5 + 3.4) = 9.4 for both
  memories, R1 (35.025 - 0.78) - 31.7 = 2.545; along -4 / -4 / 0; side W / N / E; exit 0

  A  the driver's layout step (build <dir> layout): exit 0; positions, rotations and rule areas as above; R2 parked;
     place_check.json beside as above with no failure; the escape run on the placed board itself (no sketch copy)
  B  place --rot U3=0 --rot U1=90 on a copy: U3 9 wide x 13 tall -> y = 25 - 7.5 - 7.5 - 6.5 = 3.5; U1 (square body)
     turned in place; U2 unchanged
  C  place --rot 180 (bare angle: the first part placed beside another, U2) on a copy: U2 at (5.5, 21) rot 180
  must fail:
  D  place_check on B's copy: U3 rotation 0, declared 90 -> exit 1, U3 failed "rot"
  E  U3 moved by hand south of U1 (21, 40) -> exit 1, U3 failed "side"
  F  U2 moved by hand 0.5 mm south -> exit 1, U2 failed "along" (along -3.5)
  G  place.toml with U2 before its anchor U1 -> place exit 2, says U1 is not listed before U2
  H  a part beside another at rotation 45 -> place exit 2 (multiples of 90 only)
  I  a part with two sides (west_of and north_of) -> place exit 2
  gap_from = "balls" (issue 71: the gap between the outermost pad centres, as decision #34 gives 7.5 mm):
  J  U2 and U3 declared 7.5 from U1 with gap_from = "balls" (U1's balls +-6.5; U3 at rotation 90, its balls +-6.0 x
     +-3.2): U2 x = 25 - 6.5 - 7.5 - 3.2 = 7.8, y = 21; U3 y = 25 - 6.5 - 7.5 - 3.2 = 7.8, x = 21; place_check with
     J's place.toml: gap 7.5 judged on the ball centres, no failure (exit 0); listed for U2: Fab body gap
     (25 - 7.5) - (7.8 + 4.5) = 5.2, pad copper 7.5 - 0.2 - 0.2 = 7.1
  K  must fail: J's board judged by the fixture's place.toml (gap 7.5 between the bodies): U2 and U3 failed "gap"
     (5.2 between place.toml's bodies), exit 1
  L  gap_from = "pads" -> place exit 2 (body or balls)
  the outline (issue 147):
  M  [outline] corner_r = 0 (square corners): Edge.Cuts four lines (0, 0) - (45, 0) - (45, 45) - (0, 45) - (0, 0)
     and no arc; KiCad DRC (rules.drc_probe, through core.heavy) reports 0 invalid_outline (before issue 147: 8, four
     "arc size too small" and four "self-intersecting")
  R  the rounded outline of A (corner_r = 1.0) unchanged: lines (1, 0) - (44, 0), (45, 1) - (45, 44), (44, 45) -
     (1, 45), (0, 44) - (0, 1), quarter arcs centred (1, 1), (44, 1), (44, 44), (1, 44) of radius 1; DRC 0
     invalid_outline
  N  must fail: corner_r = -1 and corner_r = 22.5 (half the side) -> place exit 2

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. About a minute (two DRCs for M and R; 38 s in the full run of 2026-12-04).
"""
import json, os, re, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

from Tools.KiCadDesignTools.core import heavy
from Tools.KiCadDesignTools.rules import drc_probe

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "main_mem_west_north")
RULES = os.path.join(HERE, "..", "busroute", "bga065_bga080_6layer", "bench")
LIB = r"D:\KiCad\share\kicad\footprints"
OX, OY = 100.0, 100.0
PARTS = (("U1", "Package_BGA", "BGA-196_15x15mm_Layout14x14_P1.0mm"),
         ("U2", "Package_BGA", "BGA-96_9.0x13.0mm_Layout2x3x16_P0.8mm"),
         ("U3", "Package_BGA", "BGA-96_9.0x13.0mm_Layout2x3x16_P0.8mm"),
         ("R1", "Resistor_SMD", "R_0402_1005Metric"),
         ("R2", "Resistor_SMD", "R_0402_1005Metric"))


def folder(tmp, name, place_toml=None):
    """A copy of the fixture with its board file (every part at the origin) and the rule files."""
    d = os.path.join(tmp, name)
    shutil.copytree(FIX, d)
    if place_toml is not None:
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8").write(place_toml)
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    nets = {}
    for ref, lib, name_ in PARTS:
        f = pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name_)
        f.SetFPID(pcbnew.LIB_ID(lib, name_))      # "LIB:NAME" as net2pcb writes it (tests/sketch_balls reads it)
        f.SetReference(ref)
        f.SetValue(name_)
        b.Add(f)
        f.SetPosition(VECTOR2I(mm(OX), mm(OY)))
        if ref == "R1":
            for p, n in zip(f.Pads(), ("SIG_A", "GND")):
                if n not in nets:
                    nets[n] = pcbnew.NETINFO_ITEM(b, n)
                    b.Add(nets[n])
                p.SetNet(nets[n])
    pcbnew.SaveBoard(os.path.join(d, "bench.kicad_pcb"), b)
    for ext in (".kicad_pro", ".kicad_dru"):
        shutil.copyfile(RULES + ext, os.path.join(d, "bench" + ext))
    return d


def run(*args):
    r = heavy.kicad_py(*args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + (r.stderr or "")


def positions(path):
    b = pcbnew.LoadBoard(path)
    P = {f.GetReference(): (round(ToMM(f.GetPosition().x) - OX, 4), round(ToMM(f.GetPosition().y) - OY, 4),
                            round(f.GetOrientationDegrees()) % 360) for f in b.GetFootprints()}
    Z = {}
    for z in b.Zones():
        if z.GetIsRuleArea():
            bb = z.GetBoundingBox()
            Z[z.GetZoneName()] = (round(ToMM(bb.GetLeft()) - OX, 4), round(ToMM(bb.GetTop()) - OY, 4),
                                  round(ToMM(bb.GetRight()) - OX, 4), round(ToMM(bb.GetBottom()) - OY, 4))
    return P, Z


def edges(path):
    """Edge.Cuts of the board in local mm: (sorted lines as ((x, y), (x, y)) with the ends sorted, sorted arcs as
    (centre, radius))."""
    b = pcbnew.LoadBoard(path)
    loc = lambda p: (round(ToMM(p.x) - OX, 4), round(ToMM(p.y) - OY, 4))
    lines, arcs = [], []
    for d in b.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        if d.GetShape() == pcbnew.SHAPE_T_ARC:
            arcs.append((loc(d.GetCenter()), round(ToMM(d.GetRadius()), 4)))
        else:
            lines.append(tuple(sorted((loc(d.GetStart()), loc(d.GetEnd())))))
    return sorted(lines), sorted(arcs)


def invalid_outline(path):
    """The invalid_outline reports of KiCad's DRC on the board (rules.drc_probe: through core.heavy)."""
    return [v["description"] for v in drc_probe.run_drc(path)["violations"] if v["type"] == "invalid_outline"]


def moved(src, dst, ref, x, y):
    """A copy of board src with part ref moved by hand to local (x, y)."""
    b = pcbnew.LoadBoard(src)
    f = next(f for f in b.GetFootprints() if f.GetReference() == ref)
    f.SetPosition(VECTOR2I(mm(OX + x), mm(OY + y)))
    pcbnew.SaveBoard(dst, b)
    return dst


def place_check(d, pcb, js):
    rc, out = run("Tools.KiCadDesignTools.placement.place_check", pcb, "--limit", "2.5", "--ground", "GND",
                  "--place", d, "--json", js)
    R = json.load(open(js, encoding="utf-8")) if os.path.isfile(js) else {}
    return rc, {b["ref"]: b for b in (R.get("beside") or [])}, out


def main():
    tmp = tempfile.mkdtemp(prefix="place_")
    fails = []
    def want(name, got, exp):
        if got != exp:
            fails.append("%s: got %r, expected %r" % (name, got, exp))
    try:
        # A: the driver's layout step
        d = folder(tmp, "a")
        rc, out = run("Tools.KiCadDesignTools.build", d, "layout")
        want("A layout step exit", rc, 0)
        if rc:
            fails.append("A output: " + " | ".join(out.strip().splitlines()[-6:]))
        pcb = os.path.join(d, "bench.kicad_pcb")
        P, Z = positions(pcb)
        want("A U1", P.get("U1"), (25.0, 25.0, 0))
        want("A U2 west", P.get("U2"), (5.5, 21.0, 0))
        want("A U3 north", P.get("U3"), (21.0, 5.5, 90))
        want("A R1 east", P.get("R1"), (35.025, 25.0, 0))
        want("A R2 parked", P.get("R2", (0, 0))[1] > 45.0, True)
        want("A rule areas", {k: Z.get(k) for k in ("BGA_MCU", "BGA_SDRAM", "BGA_MEM_N")},
             {"BGA_MCU": (16.5, 16.5, 33.5, 33.5), "BGA_SDRAM": (0.0, 13.5, 11.0, 28.5), "BGA_MEM_N": (13.5, 0.0, 28.5, 11.0)})
        js = os.path.join(d, "out", "layout", "place_check.json")
        R = json.load(open(js, encoding="utf-8")) if os.path.isfile(js) else {}
        B = {b["ref"]: b for b in (R.get("beside") or [])}
        got = {r: (b["of"], b["side"], b["sides"], b["body_gap"], b["field_gap"], b["along"], b["rot"], b["fail"]) for r, b in B.items()}
        want("A beside", got, {"U2": ("U1", "W", ["W"], 7.5, 9.4, -4.0, 0, []),
                               "U3": ("U1", "N", ["N"], 7.5, 9.4, -4.0, 90, []),
                               "R1": ("U1", "E", ["E"], 2.0, 2.545, 0.0, 0, [])})
        want("A escape on the board", os.path.isfile(os.path.join(d, "out", "layout", "escape_r1.json")), True)

        # B, C: trials on copies
        cb = os.path.join(d, "trial_b.kicad_pcb")
        shutil.copyfile(pcb, cb)
        rc, out = run("Tools.KiCadDesignTools.placement.place", d, "--pcb", cb, "--rot", "U3=0", "--rot", "U1=90")
        P, _ = positions(cb)
        want("B exit", rc, 0)
        want("B U1 turned (a part placed by position)", P.get("U1"), (25.0, 25.0, 90))
        want("B U3 turned", P.get("U3"), (21.0, 3.5, 0))
        want("B U2 unchanged", P.get("U2"), (5.5, 21.0, 0))
        want("B message", bool(re.search(r"MEM_N at \(21\.00, 3\.50\) rot 0", out)), True)
        cc = os.path.join(d, "trial_c.kicad_pcb")
        shutil.copyfile(pcb, cc)
        rc, out = run("Tools.KiCadDesignTools.placement.place", d, "--pcb", cc, "--rot", "180")
        P, _ = positions(cc)
        want("C exit", rc, 0)
        want("C U2 turned", P.get("U2"), (5.5, 21.0, 180))
        want("C U3 unchanged", P.get("U3"), (21.0, 5.5, 90))

        # D, E, F: place_check must fail
        rc, B, _ = place_check(d, cb, os.path.join(tmp, "d.json"))
        want("D exit", rc, 1)
        want("D U3 failed", B.get("U3", {}).get("fail"), ["rot"])
        rc, B, _ = place_check(d, moved(pcb, os.path.join(d, "e.kicad_pcb"), "U3", 21.0, 40.0), os.path.join(tmp, "e.json"))
        want("E exit", rc, 1)
        want("E U3 failed", (B.get("U3", {}).get("sides"), B.get("U3", {}).get("fail")), (["S"], ["side"]))
        rc, B, _ = place_check(d, moved(pcb, os.path.join(d, "f.kicad_pcb"), "U2", 5.5, 21.5), os.path.join(tmp, "f.json"))
        want("F exit", rc, 1)
        want("F U2 failed", (B.get("U2", {}).get("along"), B.get("U2", {}).get("fail")), (-3.5, ["along"]))

        # G, H, I: place refuses the declaration
        text = open(os.path.join(FIX, "place.toml"), encoding="utf-8").read()
        cases = {
            "G": (text.replace('U1 = [25.0, 25.0, 0]             # the main chip\n', "")
                  .replace("R1 = {", "U1 = [25.0, 25.0, 0]\nR1 = {"), r"U1.*not listed before.*U2|U2.*U1.*not listed before"),
            "H": (text.replace("north_of = \"U1\", gap = 7.5, rot = 90", "north_of = \"U1\", gap = 7.5, rot = 45"), r"multiple of 90"),
            "I": (text.replace("U3 = { north_of = \"U1\"", "U3 = { west_of = \"U1\", north_of = \"U1\""), r"one side"),
        }
        for k, (t, pat) in cases.items():
            dk = folder(tmp, k.lower(), t)
            rc, out = run("Tools.KiCadDesignTools.placement.place", dk)
            want("%s exit" % k, rc, 2)
            want("%s message" % k, bool(re.search(pat, out)), True)
            if not re.search(pat, out):
                fails.append("%s output: %s" % (k, " | ".join(out.strip().splitlines()[-3:])))

        # J, K, L: gap_from = "balls"
        balls = (text.replace('U2 = { west_of = "U1", gap = 7.5,', 'U2 = { west_of = "U1", gap = 7.5, gap_from = "balls",')
                 .replace('U3 = { north_of = "U1", gap = 7.5,', 'U3 = { north_of = "U1", gap = 7.5, gap_from = "balls",'))
        want("J place.toml edited", balls.count('gap_from = "balls"'), 2)
        dj = folder(tmp, "j", balls)
        rc, out = run("Tools.KiCadDesignTools.placement.place", dj)
        want("J exit", rc, 0)
        pj = os.path.join(dj, "bench.kicad_pcb")
        P, _ = positions(pj)
        want("J U2 by the ball fields", P.get("U2"), (7.8, 21.0, 0))
        want("J U3 by the ball fields, turned", P.get("U3"), (21.0, 7.8, 90))
        rc, B, out = place_check(dj, pj, os.path.join(tmp, "j.json"))
        want("J place_check exit", rc, 0)
        want("J U2 gaps", {k: B.get("U2", {}).get(k) for k in ("gap", "ball_gap", "body_gap", "field_gap", "fail")},
             {"gap": 7.5, "ball_gap": 7.5, "body_gap": 5.2, "field_gap": 7.1, "fail": []})
        want("J U3 gaps", {k: B.get("U3", {}).get(k) for k in ("gap", "ball_gap", "fail")}, {"gap": 7.5, "ball_gap": 7.5, "fail": []})
        rc, B, out = place_check(d, pj, os.path.join(tmp, "k.json"))
        want("K exit", rc, 1)
        want("K failed", {r: (B.get(r, {}).get("gap"), B.get(r, {}).get("fail")) for r in ("U2", "U3", "R1")},
             {"U2": (5.2, ["gap"]), "U3": (5.2, ["gap"]), "R1": (2.0, [])})
        dl = folder(tmp, "l", text.replace('U2 = { west_of = "U1", gap = 7.5,', 'U2 = { west_of = "U1", gap = 7.5, gap_from = "pads",'))
        rc, out = run("Tools.KiCadDesignTools.placement.place", dl)
        want("L exit", (rc, bool(re.search(r'gap_from = .pads.*body.*balls', out))), (2, True))

        # M, R, N: the outline (issue 147)
        want("M place.toml edited", text.count("corner_r = 1.0"), 1)
        dm = folder(tmp, "m", text.replace("corner_r = 1.0", "corner_r = 0.0"))
        rc, out = run("Tools.KiCadDesignTools.placement.place", dm)
        want("M exit", rc, 0)
        pm = os.path.join(dm, "bench.kicad_pcb")
        want("M square outline", edges(pm), ([((0.0, 0.0), (0.0, 45.0)), ((0.0, 0.0), (45.0, 0.0)),
                                              ((0.0, 45.0), (45.0, 45.0)), ((45.0, 0.0), (45.0, 45.0))], []))
        bad_m = invalid_outline(pm)
        want("M DRC invalid_outline", bad_m, [])
        want("R rounded outline", edges(pcb), ([((0.0, 1.0), (0.0, 44.0)), ((1.0, 0.0), (44.0, 0.0)),
                                                ((1.0, 45.0), (44.0, 45.0)), ((45.0, 1.0), (45.0, 44.0))],
                                               [((1.0, 1.0), 1.0), ((1.0, 44.0), 1.0), ((44.0, 1.0), 1.0), ((44.0, 44.0), 1.0)]))
        want("R DRC invalid_outline", invalid_outline(pcb), [])
        for r_ in ("-1.0", "22.5"):
            dn = folder(tmp, "n" + r_.replace("-", "m").replace(".", "_"), text.replace("corner_r = 1.0", "corner_r = %s" % r_))
            rc, out = run("Tools.KiCadDesignTools.placement.place", dn)
            want("N corner_r %s" % r_, (rc, "corner_r = %g" % float(r_) in out), (2, True))
        if fails:
            print("FAIL " + "; ".join(fails))
            return 1
        print("OK place: memories west (5.5, 21) and north (21, 5.5, rot 90) of the main chip, R1 east (35.025, 25); "
              "beside gaps 7.5 / 7.5 / 2.0, ball fields 9.4 / 9.4; layout step without sketch, copper sketch or probe; "
              "--rot REF=ANGLE and bare angle; gap_from balls: (7.8, 21) and (21, 7.8), judged 7.5 between ball centres; "
              "outline corner_r 0: four lines, no arc, DRC 0 invalid_outline (corner_r 1: four lines and four arcs, 0); "
              "must fail: rot, side, along, gap (place_check), order, 45 deg, two sides, gap_from, corner_r -1 / 22.5 "
              "(place)")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
