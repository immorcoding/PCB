r"""Regression benchmark of routing/busroute/band_metrics: the three tidiness metrics of a band (issue 88, RTE-20).

    D:\KiCad\bin\python.exe -m Tools.KiCadDesignTools.tests.band_metrics.check [--keep]

Pure geometry, no DRC: each fixture is a board written by pcbnew in a temp folder (no board.toml: board-file mm), five
nets B0 .. B4 in that order, tracks 0.10 wide, 0.30 apart, on F.Cu, no rule area; read back by the command
(`band_metrics <board> --band NAME:F.Cu:B0,...,B4 --json F`). The expected numbers are the issue's (to 0.005):

  fixture   drawn                                                     gap variation   width consistency  area ratio
  straight  y = 0, 0.3, 0.6, 0.9, 1.2, x 0 .. 20                      0.000           0.000              1.000
  pulled    as straight, B2 at y 0.75 between x 8 and 12 (two 45-    0.300 (max 0.45, 0.000              1.000
            degree jogs, 0.15 across: (8, 0.6) -> (8.15, 0.75),       min 0.15)
            (11.85, 0.75) -> (12, 0.6))
  detour    a nested parallel band, both ends cut square at x 0 and   0.000 (to 0.002)  0.000 (to 0.002)  (12 + 8 sqrt 2)
            x 20 at one height; the centre line B2: 5 straight, 45                                         / 20 = 1.166
            degrees up over 4, 6 straight, 45 down over 4, 1 straight;
            the other lines offset in parallel (corners on the
            bisector), coordinates to 1 nm

Variants (the same fixtures):
  area      pulled with a rule area (named, not a keep-out) over x 7 .. 13 on F.Cu: the jog's samples are not counted:
            gap variation 0.000 (min = max = 0.300)
  pour      the same area as a pour keep-out (no zone fills, as finishing's FIN_* over serpentines): not a rule area in
            this sense, the samples count (0.300 as pulled)
  two       straight, band B0,B1: all three (0.000, 0.000, 1.000; W median 0.300)
  one       straight, band B0 alone: no row
  arcs      two concentric quarter arcs (radius 2.0 and 2.3, F.Cu) as a two-line band: the gap 0.300 within the arcs'
            chord height (variation <= 2 x SAGITTA = 0.02)
  library   bands_of() merges two bundles with the same nets and order on one layer into one band "a+b"; rows() on
            the plain geometry of `pulled` gives the command's numbers

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves the temp folder.
"""
import contextlib, io, json, math, os, shutil, sys, tempfile, time
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.routing.busroute import band_metrics as bm

OX, OY = 100.0, 100.0
NETS = ["B0", "B1", "B2", "B3", "B4"]
TOL, TOL3 = 0.005, 0.002
EXPECT = {"straight": (0.000, 0.000, 1.000), "pulled": (0.300, 0.000, 1.000),
          "detour": (0.000, 0.000, round((12 + 8 * math.sqrt(2)) / 20, 3))}


def straight():
    return [(n, [(0, 0.3 * i), (20, 0.3 * i)]) for i, n in enumerate(NETS)]


def pulled():
    out = straight()
    out[2] = ("B2", [(0, 0.6), (8, 0.6), (8.15, 0.75), (11.85, 0.75), (12, 0.6), (20, 0.6)])
    return out


def detour():
    """The centre line (local y down, 'up' = -y) and its parallel offsets, corners on the bisector."""
    y0 = 0.6
    c = [(0, y0), (5, y0), (9, y0 - 4), (15, y0 - 4), (19, y0), (20, y0)]
    nrm = []
    for a, b in zip(c, c[1:]):
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm.append((-u[1], u[0]))
    out = []
    for i, n in enumerate(NETS):
        d = 0.3 * (i - 2)
        pts = [(c[0][0] + d * nrm[0][0], c[0][1] + d * nrm[0][1])]
        for j in range(1, len(c) - 1):
            n1, n2 = nrm[j - 1], nrm[j]
            k = d / (1 + n1[0] * n2[0] + n1[1] * n2[1])
            pts.append((c[j][0] + k * (n1[0] + n2[0]), c[j][1] + k * (n1[1] + n2[1])))
        pts.append((c[-1][0] + d * nrm[-1][0], c[-1][1] + d * nrm[-1][1]))
        out.append((n, pts))
    return out


def write(path, lines, arcs=(), area=None, no_fill=False):
    """A board with the polylines [(net, points)] and arcs [(net, start, mid, end)] on F.Cu (local mm + origin); area:
    a rule area (x0, y0, x1, y1) on F.Cu, a pour keep-out with no_fill."""
    b = pcbnew.BOARD()
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(nets[n])
        return nets[n]
    V = lambda p: VECTOR2I(mm(OX + p[0]), mm(OY + p[1]))
    for n, pts in lines:
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(V(a)); t.SetEnd(V(c)); t.SetWidth(mm(0.10)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net(n))
            b.Add(t)
    for n, s, m, e in arcs:
        t = pcbnew.PCB_ARC(b); t.SetStart(V(s)); t.SetMid(V(m)); t.SetEnd(V(e)); t.SetWidth(mm(0.10)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net(n))
        b.Add(t)
    if area:
        z = pcbnew.ZONE(b)
        ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu)
        z.SetIsRuleArea(True); z.SetZoneName("AREA"); z.SetLayerSet(ls)
        for k in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
            getattr(z, k)(False)
        z.SetDoNotAllowZoneFills(no_fill)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        x0, y0, x1, y1 = area
        for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ch.Append(V(p))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    pcbnew.SaveBoard(path, b)
    return path


def run(path, bands):
    """The command: {band name: row}, its text."""
    js = path + ".json"
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = bm.main([path] + ["--band=%s:%s:%s" % (n, lay, ",".join(ns)) for n, lay, ns in bands] + ["--json", js])
    if code != 0:
        raise RuntimeError("exit %d\n%s" % (code, buf.getvalue()))
    return {r["band"]: r for r in json.load(open(js, encoding="utf-8"))}, buf.getvalue()


def near(a, b, tol):
    return a is not None and abs(a - b) <= tol


def main(argv):
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="band_metrics_")
    fails, got = [], {}
    try:
        boards = {"straight": write(os.path.join(tmp, "straight.kicad_pcb"), straight()),
                  "pulled": write(os.path.join(tmp, "pulled.kicad_pcb"), pulled()),
                  "detour": write(os.path.join(tmp, "detour.kicad_pcb"), detour()),
                  "area": write(os.path.join(tmp, "area.kicad_pcb"), pulled(), area=(7, -1, 13, 2)),
                  "pour": write(os.path.join(tmp, "pour.kicad_pcb"), pulled(), area=(7, -1, 13, 2), no_fill=True)}
        for name, (gv, wc, ar) in EXPECT.items():
            rs, txt = run(boards[name], [(name, "F.Cu", NETS)])
            r = rs[name]
            got[name] = (r["gap_variation"], r["width_consistency"], r["area_ratio"])
            t = TOL3 if name == "detour" else TOL
            if not (near(r["gap_variation"], gv, t) and near(r["width_consistency"], wc, t) and near(r["area_ratio"], ar, TOL)):
                fails.append("%s: gap variation / width consistency / area ratio %r, expected %r\n%s" % (name, got[name], (gv, wc, ar), txt))
            if name == "pulled" and not (near(r["gap"]["max"], 0.45, TOL) and near(r["gap"]["min"], 0.15, TOL)):
                fails.append("pulled: gap min / max %r / %r, expected 0.15 / 0.45" % (r["gap"]["min"], r["gap"]["max"]))
            if r["notes"]:
                fails.append("%s: notes %r" % (name, r["notes"]))
        rs, txt = run(boards["area"], [("area", "L1", NETS)])
        r = rs["area"]
        if not (near(r["gap_variation"], 0.0, TOL) and near(r["gap"]["min"], 0.3, TOL) and near(r["gap"]["max"], 0.3, TOL)):
            fails.append("area: gap %r, variation %r; expected 0.3 throughout (the jog inside the rule area)\n%s" % (r["gap"], r["gap_variation"], txt))
        rs, txt = run(boards["pour"], [("pour", "F.Cu", NETS)])
        if rs["pour"]["gap_variation"] != got["pulled"][0]:
            fails.append("pour: a pour keep-out over the jog changed the gap variation: %r, expected %r\n%s" % (rs["pour"]["gap_variation"], got["pulled"][0], txt))
        rs, txt = run(boards["straight"], [("two", "F.Cu", NETS[:2]), ("one", "F.Cu", NETS[:1])])
        r = rs.get("two")
        if "one" in rs or "one: one line, no row" not in txt:
            fails.append("one: a band of one line gave a row\n%s" % txt)
        if not r or not (near(r["gap_variation"], 0, TOL) and near(r["width_consistency"], 0, TOL) and near(r["area_ratio"], 1, TOL)
                         and near(r["width"]["median"], 0.3, TOL)):
            fails.append("two: %r\n%s" % (r, txt))
        c = (5.0, 5.0)
        arcs = [(n, (c[0] + R, c[1]), (c[0] + R / math.sqrt(2), c[1] + R / math.sqrt(2)), (c[0], c[1] + R)) for n, R in (("B0", 2.0), ("B1", 2.3))]
        rs, txt = run(write(os.path.join(tmp, "arcs.kicad_pcb"), [], arcs=arcs), [("arcs", "F.Cu", ["B0", "B1"])])
        r = rs["arcs"]
        if not (r["gap_variation"] is not None and r["gap_variation"] <= 2 * bm.SAGITTA + 1e-9 and near(r["width"]["median"], 0.3, 2 * bm.SAGITTA)):
            fails.append("arcs: %r\n%s" % (r, txt))
        got["arcs"] = r["gap_variation"]

        class _B:                                                        # bundles as busroute's Job holds them
            def __init__(self, name, layer, nets):
                self.name, self.layer, self.nets = name, layer, nets
        job = type("J", (), {"buses": [type("Bus", (), {"bundles": [_B("a", "L1", NETS), _B("b", "L1", NETS), _B("c", "L1", NETS[::-1]),
                                                                       _B("d", "L3", NETS)]})()]})()
        bands = bm.bands_of(job)
        if [(n, l) for n, l, _ in bands] != [("a+b", "L1"), ("c", "L1"), ("d", "L3")]:
            fails.append("bands_of: %r" % bands)
        segs = [(n, "L1", a, b_, 0.1) for n, pts in pulled() for a, b_ in zip(pts, pts[1:])]
        board = type("Bd", (), {"areas": {}})()
        lib = bm.rows([("a+b", "L1", NETS), ("d", "L3", NETS)], segs, [], board)
        if len(lib) != 2 or (lib[0]["gap_variation"], lib[0]["width_consistency"], lib[0]["area_ratio"]) != got["pulled"] \
                or lib[1]["notes"][:1] != ["B0: no copper on this layer"]:
            fails.append("rows(): %r" % [(r["band"], r["gap_variation"], r["width_consistency"], r["area_ratio"], r["notes"]) for r in lib])
    except Exception as e:
        import traceback
        fails.append("exception: %s\n%s" % (e, traceback.format_exc()))
    finally:
        keep = "--keep" in argv or bool(fails)
        if fails:
            print("FAIL band_metrics (%d); temp dir kept: %s" % (len(fails), tmp))
            print("\n".join("  " + f for f in fails))
        else:
            print("OK band_metrics: gap variation / width consistency / area ratio: straight %s, pulled %s, detour %s; "
                  "rule area, pour keep-out, two lines, one line, arcs (%s), bands_of, rows(); %.0f s%s" % (
                      "/".join("%.3f" % v for v in got["straight"]), "/".join("%.3f" % v for v in got["pulled"]),
                      "/".join("%.3f" % v for v in got["detour"]), "%.3f" % got["arcs"], time.time() - t0, "; kept " + tmp if keep else ""))
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
