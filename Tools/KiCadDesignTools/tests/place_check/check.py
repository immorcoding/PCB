"""Regression benchmark for placement/place_check.py and placement/escape_check.py.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.place_check.check

Builds a 40 x 30 mm six-layer board in a temp directory (origin 100, 100) from KiCad library footprints:

    H1   M3 hole at (4, 4)                      R4 3.9 mm from its centre          -> hole 1
    U1   QFN-16 3 x 3 at (20, 15)               pin 1 +3V3 with C1 2.000 mm away   -> within the limit; escape "plane"
                                                pin 14 +3V3B with C3 3.000 mm away -> over the 2.5 mm limit; "plane"
                                                pin 3 XTAL with C5 beside it        -> escape "local"
                                                pin 5 boxed in by a foreign L1 track -> escape "blocked"
                                                EP GND                              -> escape "plane", 1 via
                                                the other 12 pins: a foreign ring of L1 track around the part,
                                                L4 open                             -> escape "out", 1 via
    C2   +5V capacitor with no IC pin on its rail
    C4   bottom capacitor, its pad 1 under U1 pin 9                                  -> under 1
    R1 / R2 courtyards overlapping (area from the outlines)                                  -> overlap 1
    R3   across the right edge (centre inside)                                     -> outside 1
    R5   inside a board rule area that forbids footprints                          -> keepout 1
    R6   off the board                                                             -> parked 1 (29 of 30 placed)
    J1   1x2 header across the left edge, declared --edge J1=L                     -> not outside, body -0.27
    TP1  test pad boxed in by R7..R10, no room for its label                       -> silk 1; TP2 free
  LAY-4 spacing (--rules: board.toml with [layout] big_cap_min = "0805" and the profile-C rule files of the busroute
  bench next to the board: a track needs 0.1016 + 2 x 0.127 = 0.3556 outside the rule areas, a via beside a big
  capacitor 0.45 + 2 x 0.127 = 0.704; inside BGA_MCU 0.27 / 0.48):
    R11 / R12  0402, pads 0.32 apart                                                -> counted (track)
    R13 / R14  0402, pads 0.50 apart                                                -> passes
    C6 / C7    0805, pads 0.50 apart                                                -> counted (via)
    C8 / C9    0402, pads 0.32 apart, the facing pads both on net SN               -> one net, not counted
    C10 / C11  bottom 0805 + 0402 inside rule area BGA_MCU, pads 0.45 apart        -> BGA field, not counted

The values of both tools come from the board folder's board.toml ([layout], [escape_check]; issue 72: the bench's are
the numbers the tools had built in). A copy of the board in a second folder with other values: hole keep-out 3 mm (no
hole item), rails ^\+3V3$ (U1 has one supply pin), escape plane nets that leave out the rails (pins 1 and 14 are no
longer `plane`, the GND pad still is); without hole_keepout / max_vias the tools exit 2 naming the key.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. About 10 s.
"""
import json, os, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

from Tools.KiCadDesignTools.core import heavy

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
LIB = r"D:\KiCad\share\kicad\footprints"
OX, OY = 100.0, 100.0
V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))


def fp(board, lib, name, ref, x, y, rot=0, value="", bottom=False):
    f = pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name)
    f.SetReference(ref)
    f.SetValue(value or name)
    board.Add(f)
    if bottom:
        f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    f.SetPosition(V(x, y))
    return f


def build(path):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    nets = {}
    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
            nets[n] = ni
        return nets[n]
    def setnets(f, m):
        for p in f.Pads():
            if p.GetNumber() in m:
                p.SetNet(net(m[p.GetNumber()]))
    for x0, y0, x1, y1 in ((0, 0, 40, 0), (40, 0, 40, 30), (40, 30, 0, 30), (0, 30, 0, 0)):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); s.SetWidth(mm(0.1)); b.Add(s)
    h = fp(b, "MountingHole", "MountingHole_3.2mm_M3_Pad_Via", "H1", 4, 4)
    for p in h.Pads():
        p.SetNet(net("GND"))
    u = fp(b, "Package_DFN_QFN", "QFN-16-1EP_3x3mm_P0.5mm_EP1.7x1.7mm", "U1", 20, 15)
    m = {str(k): "SIG%d" % k for k in range(1, 17)}
    m.update({"1": "+3V3", "3": "XTAL", "14": "+3V3B", "17": "GND"})
    setnets(u, m)
    pin = {p.GetNumber(): (ToMM(p.GetPosition().x) - OX, ToMM(p.GetPosition().y) - OY) for p in u.Pads()}
    cap = lambda ref, x, y, rot, n1, n2, val="100nF", bottom=False: setnets(
        fp(b, "Capacitor_SMD", "C_0402_1005Metric", ref, x, y, rot, val, bottom), {"1": n1, "2": n2})
    # C1: rail pad (pad 1; at +y for rotation 90) 2.0 mm due west of pin 1
    cap("C1", pin["1"][0] - 2.0, pin["1"][1] - 0.48, 90, "+3V3", "GND")
    # C3: rail pad (pad 1; at -x for rotation 0) 3.0 mm due north of pin 14
    cap("C3", pin["14"][0] + 0.48, pin["14"][1] - 3.0, 0, "+3V3B", "GND")
    cap("C5", pin["3"][0] - 1.6, pin["3"][1] + 0.3, 0, "GND", "XTAL", "15pF")
    cap("C2", 30, 25, 0, "+5V", "GND")
    # C4 on the bottom, its pad 1 (-x) under pin 9, pad 2 beyond the pin's end
    cap("C4", pin["9"][0] + 0.48, pin["9"][1], 0, "SIG20", "SIG21", bottom=True)
    res = lambda ref, x, y, rot=0, n1="R_A", n2="R_B": setnets(
        fp(b, "Resistor_SMD", "R_0402_1005Metric", ref, x, y, rot, "10k"), {"1": n1, "2": n2})
    res("R1", 30, 5); res("R2", 31.0, 5)
    res("R3", 39.5, 10)
    res("R4", 8.5, 6)
    res("R5", 30, 15)
    res("R6", 60, 40)
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True); z.SetZoneName("no_parts"); ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); z.SetLayerSet(ls)
    for f_ in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills"):
        getattr(z, f_)(False)
    z.SetDoNotAllowFootprints(True)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((28, 13), (32, 13), (32, 17), (28, 17)):
        ch.Append(mm(OX + x), mm(OY + y))
    ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    j = fp(b, "Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical", "J1", 1.0, 20)
    setnets(j, {"1": "J_A", "2": "J_B"})
    t1 = fp(b, "TestPoint", "TestPoint_Pad_D1.0mm", "TP1", 10, 25, 0, "+3V3")
    t2 = fp(b, "TestPoint", "TestPoint_Pad_D1.0mm", "TP2", 33, 22, 0, "+5V")
    setnets(t1, {"1": "+3V3"}); setnets(t2, {"1": "+5V"})
    for ref, x, y, rot in (("R7", 10, 23.2, 0), ("R8", 10, 26.8, 0), ("R9", 7.7, 25, 90), ("R10", 12.3, 25, 90)):
        res(ref, x, y, rot)
    # LAY-4: 0402 pad edges 0.78 (R) / 0.76 (C) from the centre, 0805 1.45; courtyards 0.15 / 0.25 beyond the pads
    res("R11", 15, 27, 0, "S11", "S12"); res("R12", 16.88, 27, 0, "S13", "S14")
    res("R13", 20, 27, 0, "S15", "S16"); res("R14", 22.06, 27, 0, "S17", "S18")
    c0805 = lambda ref, x, y, n1, n2, bottom=False: setnets(
        fp(b, "Capacitor_SMD", "C_0805_2012Metric", ref, x, y, 0, "10uF", bottom), {"1": n1, "2": n2})
    c0805("C6", 15, 23.5, "S21", "S22"); c0805("C7", 18.4, 23.5, "S23", "S24")
    cap("C8", 25, 27, 0, "S31", "SN", "1nF"); cap("C9", 26.84, 27, 0, "SN", "S32", "1nF")
    c0805("C10", 34, 28, "S41", "S42", bottom=True)
    cap("C11", 36.66, 28, 0, "S43", "S44", "1nF", bottom=True)
    za = pcbnew.ZONE(b)
    za.SetIsRuleArea(True); za.SetZoneName("BGA_MCU"); za.SetLayerSet(pcbnew.LSET.AllCuMask())
    for f_ in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
        getattr(za, f_)(False)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((32, 25.5), (39, 25.5), (39, 29.5), (32, 29.5)):
        ch.Append(mm(OX + x), mm(OY + y))
    ch.SetClosed(True); za.Outline().AddOutline(ch); b.Add(za)
    # foreign copper: a ring of L1 track around U1 (L4 stays open) and a U around pin 5
    def trk(pts, w, layer=pcbnew.F_Cu, n="WALL"):
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(V(xa, ya)); t.SetEnd(V(xb, yb)); t.SetWidth(mm(w))
            t.SetLayer(layer); t.SetNet(net(n)); b.Add(t)
    trk([(14.5, 9.5), (25.5, 9.5), (25.5, 20.5), (14.5, 20.5), (14.5, 9.5)], 0.2)
    p5 = pin["5"]
    # (the U starts at the exposed pad's edge, so the pin cannot slip out between the two)
    trk([(p5[0] - 0.25, p5[1] - 0.6), (p5[0] - 0.25, p5[1] + 0.55), (p5[0] + 0.25, p5[1] + 0.55),
         (p5[0] + 0.25, p5[1] - 0.6)], 0.1)
    pcbnew.SaveBoard(path, b)
    return pin


def board_toml(hole_keepout=6.0, rail=r"^\\+|VDD|VCAP", plane_nets=r"^\\+"):
    """The bench's board.toml: ground net, origin, layer roles, place_check's values ([layout]; LAY-4's big_cap_min) and
    escape_check's ([escape_check]); the defaults are the values the two tools had built in before issue 72."""
    return ('[board]\nname = "bench"\norigin = [100.0, 100.0]\n\n[layers]\nroles = ["signal", "ground", "signal", "signal", '
            '"power", "signal"]\n\n[power]\nground = "GND"\n\n[layout]\nbig_cap_min = "0805"\ndecap_limit = 2.5\n'
            'hole_keepout = %g\nhole_refs = "^H"\nhole_drill_min = 2.5\nrail = "%s"\nic = "^U"\ncap_refs = "^C"\n'
            'decap_max_nf = 100\nsilk_height = 1.0\nsilk_refs = "^(J|TP|JP)"\ntp_refs = "^TP"\n\n'
            '[escape_check]\nmargin = 3.0\nmax_vias = 2\ngrid = 0.025\nplane_nets = "%s"\n' % (hole_keepout, rail, plane_nets))


def run(args):
    r = heavy.kicad_py(*args)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="place_check_")
    try:
        path = os.path.join(tmp, "bench.kicad_pcb")
        build(path)
        # expected geometry from the courtyard outlines themselves (not the bounding boxes, which include the line)
        b = pcbnew.LoadBoard(path)
        F = {f.GetReference(): f for f in b.GetFootprints()}
        def cy(ref):
            ch = F[ref].GetCourtyard(pcbnew.F_CrtYd).Outline(0)
            pts = [(ToMM(ch.CPoint(i).x) - OX, ToMM(ch.CPoint(i).y) - OY) for i in range(ch.PointCount())]
            return min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)
        r1, r2, r4 = cy("R1"), cy("R2"), cy("R4")
        exp_area = round((r1[2] - r2[0]) * (min(r1[3], r2[3]) - max(r1[1], r2[1])), 2)
        exp_hole = round(((r4[0] - 4) ** 2 + (r4[1] - 4) ** 2) ** 0.5, 2)          # R4's nearest corner to (4, 4)
        fails = []
        def want(name, got, exp):
            if got != exp:
                fails.append("%s: got %r, expected %r" % (name, got, exp))
        # the board folder: board.toml (ground net, origin, [layout] big_cap_min for place_check's LAY-4) and the rule
        # files of profile C (the busroute bench's, next to the board: SaveBoard wrote a default project file, replaced
        # here); the layers of the four-layer plan escape_check's part was written for
        open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(board_toml())
        for ext in (".kicad_pro", ".kicad_dru"):
            shutil.copyfile(os.path.join(HERE, "..", "busroute", "bga065_bga080_6layer", "bench" + ext), os.path.join(tmp, "bench" + ext))
        js = os.path.join(tmp, "place.json")
        rc, out = run(["Tools.KiCadDesignTools.placement.place_check", path, "--edge", "J1=L", "--limit", "2.5", "--ground", "GND",
                       "--rules", tmp, "--json", js])
        R = json.load(open(js, encoding="utf-8"))
        want("exit code", rc, 1)
        want("placed", (R["parts"]["placed"], R["parts"]["total"]), (29, 30))
        want("parked", R["parts"]["parked"], ["R6"])
        want("outside", R["outside"], ["R3"])
        want("overlap", [(a, b) for a, b, _ in R["overlap"]], [("R1", "R2")] if R["overlap"] and R["overlap"][0][0] == "R1" else [("R2", "R1")])
        if R["overlap"]:
            want("overlap area", round(R["overlap"][0][2], 2), exp_area)
        want("hole", [(r, h, round(d, 2)) for r, h, d in R["hole"]], [("R4", "H1", exp_hole)])
        want("keepout", [k[0] for k in R["keepout"]], ["R5"])
        want("edge", (R["edge"]["J1"]["body_gap"], R["edge"]["J1"]["nearest_side"]), (-0.27, "L"))
        want("under", [tuple(u) for u in R["under"]], [("C4.1", "U1.9")])
        u1 = R["decoupling"]["per_ic"]["U1"]
        want("decoupling", (u1["pins"], u1["le_limit"], round(u1["worst"], 3), [o[0] for o in u1["over"]]), (2, 1, 3.0, ["14"]))
        caps = {c["ref"]: c for c in R["decoupling"]["caps"]}
        want("cap without pin", caps["C2"]["pin"], None)
        want("C1 distance", caps["C1"]["dist"], 2.0)
        want("silk", sorted(s[0] for s in R["silk"] if s[2]), ["TP1"])
        S = R["spacing"]
        rows = lambda k: [(r["a"], r["b"], r["gap"], r["need"], r["for"]) for r in S[k]]
        want("spacing needs", (S["need"], S["big_caps"]), ({"outside": {"track": 0.3556, "via": 0.704}, "inside": {"track": 0.27, "via": 0.48}},
                                                           ["C10", "C6", "C7"]))
        want("spacing counted", (S["count"], rows("pairs")), (2, [("C6.2", "C7.1", 0.5, 0.704, "via"), ("R11.2", "R12.1", 0.32, 0.3556, "track")]))
        want("spacing one net", rows("same_net"), [("C8.2", "C9.1", 0.32, 0.3556, "track")])
        want("spacing BGA field", [(r["a"], r["b"], r["gap"], r["need"], r["area"]) for r in S["bga_field"]], [("C10.2", "C11.1", 0.45, 0.48, "BGA_MCU")])

        # the values come from the board folder: other values there change the result; a missing one stops (exit 2)
        alt = os.path.join(tmp, "alt")
        os.makedirs(alt)
        for ext in (".kicad_pro", ".kicad_dru", ".kicad_pcb"):
            shutil.copyfile(os.path.join(tmp, "bench" + ext), os.path.join(alt, "bench" + ext))
        alt_pcb = os.path.join(alt, "bench.kicad_pcb")
        open(os.path.join(alt, "board.toml"), "w", encoding="utf-8").write(board_toml(hole_keepout=3.0, rail=r"^\\+3V3$"))
        ja = os.path.join(tmp, "alt.json")
        rc, out = run(["Tools.KiCadDesignTools.placement.place_check", alt_pcb, "--edge", "J1=L", "--json", ja])
        A = json.load(open(ja, encoding="utf-8")) if os.path.isfile(ja) else {}
        want("other values (the board file's folder): hole keep-out, rails",
             (A.get("hole_keepout_mm"), A.get("hole"), A.get("decoupling", {}).get("per_ic", {}).get("U1", {}).get("pins")), (3.0, [], 1))
        open(os.path.join(alt, "board.toml"), "w", encoding="utf-8").write(board_toml().replace("hole_keepout = 6\n", ""))
        rc, out = run(["Tools.KiCadDesignTools.placement.place_check", alt_pcb])
        want("missing [layout] hole_keepout: exit 2 naming it", (rc, "hole_keepout" in out), (2, True))
        open(os.path.join(alt, "board.toml"), "w", encoding="utf-8").write(board_toml(plane_nets="^NONE$"))
        jb = os.path.join(tmp, "alt_escape.json")
        rc, out = run(["Tools.KiCadDesignTools.placement.escape_check", alt, alt_pcb, "--ref", "U1", "--window", "12", "7", "28", "23",
                       "--layers", "L1", "L4", "L6", "--json", jb])
        B = json.load(open(jb, encoding="utf-8"))["U1"] if os.path.isfile(jb) else {}
        want("escape: [escape_check] plane_nets without the rails", [B.get(k, {}).get("status") == "plane" for k in ("1", "14", "17")],
             [False, False, True])
        open(os.path.join(alt, "board.toml"), "w", encoding="utf-8").write(board_toml().replace("max_vias = 2\n", ""))
        rc, out = run(["Tools.KiCadDesignTools.placement.escape_check", alt, alt_pcb, "--ref", "U1"])
        want("escape: missing [escape_check] max_vias: exit 2 naming it", (rc, "max_vias" in out), (2, True))

        je = os.path.join(tmp, "escape.json")
        # escape_check reads the same board folder (written above)
        rc, out = run(["Tools.KiCadDesignTools.placement.escape_check", tmp, path, "--ref", "U1", "--window", "12", "7", "28", "23",
                       "--layers", "L1", "L4", "L6", "--json", je])
        E = json.load(open(je, encoding="utf-8"))["U1"]
        want("escape exit code", rc, 1)
        want("escape: a QFN is not a ball grid (no 容量不在此判 note)", "容量不在此判" in out, False)
        st = {p: (r["status"], r["vias"]) for p, r in E.items()}
        want("escape local", sorted(p for p, s in st.items() if s == ("local", 0)), ["3"])
        want("escape plane rails", (st.get("1"), st.get("14")), (("plane", 1), ("plane", 1)))
        want("escape blocked", sorted(p for p, s in st.items() if s[0] == "blocked"), ["5"])
        want("escape plane", st.get("17"), ("plane", 1))
        outs = sorted((p for p, s in st.items() if s == ("out", 1)), key=int)
        want("escape out via 1", outs, [str(k) for k in range(1, 17) if k not in (1, 3, 5, 14)])
        if fails:
            print("FAIL " + "; ".join(fails))
            return 1
        print("OK place_check: 29/30 placed, 1 parked, outside 1, overlap 1, hole 1, keepout 1, under 1, decoupling "
              "2.000 / 3.000 mm, silk 1, spacing 2 (track, via; one net 1, BGA field 1 apart, one pair passes); "
              "escape_check: local 1, plane 3, blocked 1, out via 1 x12; values from the board folder (other values change the result, a missing one exits 2)")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
