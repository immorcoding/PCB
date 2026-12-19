"""Regression benchmark for the supplies' block outlines (issue 223, with issue 215): planning/fanout/outline.py (a net's
block shapes on one layer as one polygon per connected piece), neck.blocks (the data level), product.py / caps.py (a
yielding pad block on the merged pieces), draw._pad_zones (one zone per piece, a draw on a board that has the zones
already), check.pad_zones_item (the tool's zones read back from the board).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_blocks.check

Judged from outside; nothing is written into the repository. Two small solves (system Python, scipy) and two DRCs,
each through core.heavy, one at a time.

1. Outlines (outline.pieces, the zone's minimum width 0.25):
   L      VA: [0, 0, 2, 1], [1.5, 0, 2, 3] and [0.5, 0.5, 1.8, 0.9] inside them: one piece, six corners.
   two    VB: [0, 5, 1, 6] and [0.5, 5.5, 1.5, 6.5] overlapping, [3, 5, 4, 6] apart: two pieces.
   ring   VC: four bars round [0.5, 10.5, 2.5, 12.5]: one piece with that square as its hole.
   step   VD: [0, 20, 2, 21] and [0, 21, 2.1, 22]: the 0.1 step closed outward (+0.1 mm2, the edge at x = 2.1);
          with another net's block at [2.05, 20, 3, 21] it is closed inward instead (-0.1 mm2, the edge at x = 2).
   corner VE: [0, 30, 1, 31] and [1, 31, 2, 32] meet at a corner: one piece, bridged by a 0.5 square.
   Every piece: edges at 0 / 90 degrees, none shorter than 0.25, no collinear or repeated corner, corners on the
   1e-4 grid; the area of a piece set without closings equals the rectangles' union (an independent sweep) within
   1e-6 mm2; a shape with a 45 degree edge that touches another of its net is refused.
2. A yielding pad block (tests/fanout_caps' PADMAP, VA on L4, the capacitors' layer) written once as one rectangle
   [-1.2, -0.55, -0.1, 0.55] and once as two overlapping ones: one piece both times (product "pad_blocks" "pieces",
   totals "block_pieces"), the same area, the same yield report (area, after, joined, width), two parts placed.
   Issue 252 (own_pad.py): the block's own part keeps its own pad joined to the block's vias in the placing side's
   checks: an own part whose other-net pad walls its own pad off is refused alone (caps._yield_cut), two other-net
   pads that do it together are refused as a pair (YieldBlock.joined with the own pad).
   Issue 268 (own_three.py): J9's VDD_NPU block, C46 and C101 each pass alone and together on the vias but leave C45's
   own pad (bites nothing) behind a 0.28 mm neck: caps._yield_pairs writes one row over the three (also with C45
   appended after the two were judged), none with C46 at its J8 position; the yield report's judgement agrees.
3. On a board (pcbnew, four copper layers): the blocks of part 1 (VA as an older product's rectangles, the others as
   pieces) and one cut rule area drawn by draw._pad_zones: zones per net VA 1, VB 2, VC 1 with one hole, VD 1, VE 1;
   KiCad's DRC with the zones refilled and saved: no zones_intersect; a second draw on the filled board (issue 215:
   it failed on 'SwigPyObject' object has no attribute 'NewOutline') gives the same zones, text for text; a board
   with the older draw's one zone per rectangle is redrawn to one per piece. check.pad_zones_item: on the new board
   no finding and VB 2 pieces for 2 via groups; on the older draw's board the touching zones are findings.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import collections, json, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, outline
from Tools.KiCadDesignTools.tests.fanout_caps import syn

W = outline.MIN_WIDTH


def union_area(rects):
    """The area of a union of rectangles, by coordinate compression (independent of outline.py)."""
    xs = sorted({v for r in rects for v in (r[0], r[2])})
    ys = sorted({v for r in rects for v in (r[1], r[3])})
    a = 0.0
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if any(r[0] < cx < r[2] and r[1] < cy < r[3] for r in rects):
                a += (xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])
    return a


def quality(pc):
    """The faults of a piece's outline and holes."""
    bad = []
    for r in outline.rings(pc):
        n = len(r)
        if len(set(r)) != n:
            bad.append("repeated corner")
        for k in range(n):
            a, b, c = r[k - 1], r[k], r[(k + 1) % n]
            if a[0] != b[0] and a[1] != b[1]:
                bad.append("edge not at 0 / 90 degrees %s-%s" % (a, b))
            if abs(b[0] - a[0]) + abs(b[1] - a[1]) < W - 1e-9:
                bad.append("edge %s-%s shorter than %g" % (a, b, W))
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) == 0:
                bad.append("collinear corner %s" % (b,))
            if any(abs(v * 1e4 - round(v * 1e4)) > 1e-6 for v in b):
                bad.append("corner off the grid %s" % (b,))
    return bad


def shapes(bad):
    got = {}
    cases = {"VA": [[0, 0, 2, 1], [1.5, 0, 2, 3], [0.5, 0.5, 1.8, 0.9]],
             "VB": [[0, 5, 1, 6], [0.5, 5.5, 1.5, 6.5], [3, 5, 4, 6]],
             "VC": [[0, 10, 3, 10.5], [0, 12.5, 3, 13], [0, 10, 0.5, 13], [2.5, 10, 3, 13]],
             "VD": [[0, 20, 2, 21], [0, 21, 2.1, 22]],
             "VE": [[0, 30, 1, 31], [1, 31, 2, 32]]}
    want = {"VA": (1, [0]), "VB": (2, [0, 0]), "VC": (1, [1]), "VD": (1, [0]), "VE": (1, [0])}
    out = {}
    for net, rs in cases.items():
        pcs, notes = outline.pieces(rs)
        out[net] = pcs
        n, holes = want[net]
        if len(pcs) != n or [len(pc["holes"]) for pc in pcs] != holes:
            bad.append("%s: %d piece(s), holes %s (want %d, %s)" % (net, len(pcs), [len(pc["holes"]) for pc in pcs], n, holes))
        for pc in pcs:
            for f in quality(pc):
                bad.append("%s: %s" % (net, f))
        a = sum(outline.area(pc) for pc in pcs)
        added = sum(x["area"] for x in notes)
        if abs(a - added - union_area(rs)) > 1e-6:
            bad.append("%s: area %.6f, closings %+.4f, the rectangles' union %.6f" % (net, a, added, union_area(rs)))
        got[net] = "%d/%s%s" % (len(pcs), "+".join(str(len(pc["outline"])) for pc in pcs),
                               "".join(" %s %s %+.3f" % (x["kind"], x["way"], x["area"]) for x in notes))
    if [len(pc["outline"]) for pc in out["VA"]] != [6]:
        bad.append("VA: corners %s (want 6)" % [len(pc["outline"]) for pc in out["VA"]])
    vd = out["VD"][0]
    if max(x for x, _ in vd["outline"]) != 2.1:
        bad.append("VD: the step not closed outward (%s)" % vd["outline"])
    pcs, notes = outline.pieces([[0, 20, 2, 21], [0, 21, 2.1, 22]], obstacles=[[2.05, 20, 3, 21]])
    if len(pcs) != 1 or max(x for x, _ in pcs[0]["outline"]) != 2 or [(x["kind"], x["way"]) for x in notes] != [("step", "in")]:
        bad.append("VD beside another net: %s %s (want closed inward, x <= 2)" % ([pc["outline"] for pc in pcs], notes))
    got["VD_in"] = " ".join("%s %s %+.3f" % (x["kind"], x["way"], x["area"]) for x in notes)
    ve = outline.pieces([[0, 30, 1, 31], [1, 31, 2, 32]])[1]
    if [x["kind"] for x in ve] != ["bridge"] or abs(ve[0]["area"] - (2 * W) ** 2) > 1e-9:
        bad.append("VE: closings %s (want one bridge of %g)" % (ve, (2 * W) ** 2))
    try:
        outline.pieces([[(0, 0), (1, 0), (1, 1)], [1, 0, 2, 1]])
        bad.append("a 45 degree shape touching a rectangle of its net not refused")
    except outline.OutlineError:
        pass
    return got, out


PADMAP = """
A S1  S2  S3  S4  S5  S6
B S7  VA  VA  GND S8  S9
C S10 VA  VA  GND S11 S12
D S13 S14 S15 S16 S17 S18
"""


def yielding(root, bad):
    """Part 2: one rectangle against two overlapping ones (the same union)."""
    cp = '[caps]\ngap = 0.15\nangles = [0, 90]\nper_via = { rail = 1, ground = 1 }\n'
    res = {}
    for name, rects in (("one", "rect = [-1.2, -0.55, -0.1, 0.55]"), ("two", "rects = [[-1.2, -0.55, -0.5, 0.55], [-0.8, -0.55, -0.1, 0.55]]")):
        blk = 'layers = ["L4"]\n[[bga.U1.block]]\nnet = "VA"\nlayer = "L4"\n%s\nmargin = 0.05\nvias = 1\nyield = true\n' % rects
        fan = "[solve]\ntime = 60\n%s[bga.U1]\n%s\n[[bga.U1.cap]]\nrefs = [\"C1\", \"C2\"]\n" % (cp, blk)
        d = syn.folder(root, "y_" + name, PADMAP, fan, {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")})
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        pb = next(p for p in K["pad_blocks"] if p["net"] == "VA")
        y = pb.get("yield") or {}
        res[name] = (len(pb["pieces"]), pb["area"], y.get("area"), y.get("after"), y.get("joined"), y.get("width"), K["totals"]["placed"],
                     D["totals"].get("block_pieces"))
        if problems:
            bad.append("yield %s: product check %s" % (name, problems))
    if res["one"] != res["two"] or res["one"][0] != 1 or abs(res["one"][1] - 1.21) > 1e-6 or not res["one"][4] or res["one"][6] != 2 \
            or res["one"][7] != {"L4 VA": 1}:
        bad.append("yield: one rectangle %s, two %s (want equal: 1 piece, 1.21 mm2, joined, 2 placed, block_pieces L4 VA 1)" % (
            res["one"], res["two"]))
    # issue 252: the block's own part keeps its own pad joined (own_pad.py in the solver's Python)
    import subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_blocks.own_pad", os.path.join(root, "y_one")],
                  cwd=paths.REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    txt = heavy.decode(r.stdout or b"")
    try:
        op = json.loads(txt.strip().splitlines()[-1])
    except Exception:
        op = None
    want = {"single": {"vias": True, "own": False, "yield_cut": "VA"}, "free": True,
            "pair": {"alone": [True, True], "meet": True, "vias": True, "own": False}}
    if op != want:
        bad.append("own pad: %s (want %s)" % (op if op else txt[-600:], want))
    # issue 268: a third part's own pad behind two cutters' neck (J9's VDD_NPU block; own_three.py, the solver's Python)
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_blocks.own_three"],
                  cwd=paths.REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    txt = heavy.decode(r.stdout or b"")
    try:
        o3 = json.loads(txt.strip().splitlines()[-1])
    except Exception:
        o3 = None
    row = [["C46", "C101", "C45"]]
    want3 = {"j9": {"rows": row, "counts": {"pairs": 0, "sites": 0, "triples": 1}, "alone": {"C46": True, "C101": True}},
             "later": row, "j8": [], "report": {"j9": False, "j8": True}}
    if o3 != want3:
        bad.append("own pad behind a neck (issue 268): %s (want %s)" % (o3 if o3 else txt[-600:], want3))
    return ("%d piece, %.2f mm2, yield %.2f -> %.2f joined at %.2f, %d placed; own pad (issue 252): cut off alone refused, a pair "
            "refused; J9's C46 + C101 + C45 (issue 268): one row of three (appended later too), none with J8's C46") % (
        res["two"][0], res["two"][1], res["two"][2], res["two"][3], res["two"][5], res["two"][6])


# ---------------------------------------------------------------------------------------------------- on a board
ORIGIN = (0.0, 0.0)
SHIFT = 20.0          # the fake fan-out's BGA centre (board mm)


class Fan:
    """What draw._pad_zones reads of a fan-out: refs, prod, at()."""

    def __init__(self, pbs):
        self.refs = ["U1"]
        self.prod = {"bga": {"U1": {"capacitors": {"pad_blocks": pbs}}}}

    def at(self, ref, p):
        return (p[0] + SHIFT, p[1] + SHIFT)


def blocks(pieces_of):
    pbs = [{"net": "VA", "layer": "L4", "polys": [[[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]]
                                                   for r in ([0, 0, 2, 1], [1.5, 0, 2, 3], [0.5, 0.5, 1.8, 0.9])],
            "cuts": [[[1.6, 2.0], [1.9, 2.0], [1.9, 2.3], [1.6, 2.3]]]}]
    for net in ("VB", "VC", "VD", "VE"):
        pbs.append({"net": net, "layer": "L4", "pieces": [outline.as_json(pc) for pc in pieces_of[net]]})
    return pbs


VIAS = {"VA": [(1.75, 2.5)], "VB": [(0.75, 5.75), (3.5, 5.5)], "VC": [(0.25, 11.5)], "VD": [(1.0, 21.0)], "VE": [(0.5, 30.5)]}


def make_board(path, legacy=None):
    """Four copper layers, an outline, the nets and a via of each net in each of its pieces; `legacy`: the older draw's
    zones, one per rectangle."""
    import pcbnew
    from pcbnew import FromMM as mm, VECTOR2I
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(4)
    nets = {}
    for n in VIAS:
        nets[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(nets[n])
    x0, y0, x1, y1 = SHIFT - 3, SHIFT - 3, SHIFT + 8, SHIFT + 36
    for a, c in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(VECTOR2I(mm(a[0]), mm(a[1]))); s.SetEnd(VECTOR2I(mm(c[0]), mm(c[1]))); s.SetWidth(mm(0.1))
        b.Add(s)
    for n, ps in VIAS.items():
        for x, y in ps:
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(VECTOR2I(mm(x + SHIFT), mm(y + SHIFT)))
            v.SetWidth(mm(0.3)); v.SetDrill(mm(0.15)); v.SetNet(nets[n])
            b.Add(v)
    for net, rs in (legacy or {}).items():
        for r in rs:
            z = pcbnew.ZONE(b)
            z.SetLayer(pcbnew.B_Cu); z.SetNet(nets[net]); z.SetZoneName("fanout-pad:" + net)
            ch = pcbnew.SHAPE_LINE_CHAIN()
            for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
                ch.Append(mm(x + SHIFT), mm(y + SHIFT))
            ch.SetClosed(True)
            z.AddPolygon(ch)
            b.Add(z)
    pcbnew.SaveBoard(path, b)


def draw_on(path, fan):
    import pcbnew
    from Tools.KiCadDesignTools.planning.fanout import draw
    b = pcbnew.LoadBoard(path)
    n = draw._pad_zones(b, ORIGIN, fan)
    pcbnew.SaveBoard(path, b)
    return n


def items(path):
    text = open(path, encoding="utf-8").read()
    out, depth, start = [], 0, None
    for k in range(text.index("(", 1), len(text)):
        c = text[k]
        if c == "(":
            if depth == 0:
                start = k
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                out.append(text[start:k + 1])
            if depth < 0:
                break
    return out


def zones_of(path):
    return [s for s in items(path) if s.startswith("(zone")]


def per_net(path):
    """{net: [holes per zone]} of the pad zones (not the cuts)."""
    out = collections.defaultdict(list)
    for z in zones_of(path):
        nm = re.search(r'\(name "fanout-pad:([^"]*)"\)', z)
        if nm and not nm.group(1).startswith("cut:"):
            out[nm.group(1)].append(len(re.findall(r"\n\t\t\(polygon", z)) - 1)
    return {k: sorted(v) for k, v in sorted(out.items())}


def drc(path, out):
    from Tools.KiCadDesignTools.core import heavy
    heavy.kicad_cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--format", "json", "-o", out, path)
    R = json.load(open(out, encoding="utf-8"))
    return collections.Counter(v["type"] for v in R["violations"])


class _B:
    px = py = 0.65
    centre = (SHIFT, SHIFT)


def zone_check(path):
    from Tools.KiCadDesignTools.planning.fanout import check
    from Tools.KiCadDesignTools.routing.busroute.board import Board
    b = Board(path, ORIGIN)

    class Cu:
        vias = [(n, q, d, h) for n, q, d, h in b.vias]
    fail = collections.defaultdict(list)
    res = check.pad_zones_item(_B, b, Cu, fail)
    return res, fail["pad_block"]


def board(root, pieces_of, bad):
    got = {}
    fan = Fan(blocks(pieces_of))
    p = os.path.join(root, "zones.kicad_pcb")
    make_board(p)
    n = draw_on(p, fan)
    want = {"VA": [0], "VB": [0, 0], "VC": [1], "VD": [0], "VE": [0]}
    if per_net(p) != want or n != 6:
        bad.append("draw: zones per net (holes each) %s, %d (want %s, 6)" % (per_net(p), n, want))
    cuts = sum(1 for z in zones_of(p) if 'fanout-pad:cut:' in z)
    first = zones_of(p)
    again = os.path.join(root, "again.kicad_pcb")
    shutil.copy(p, again)
    draw_on(again, fan)
    if zones_of(again) != first:
        bad.append("draw: a second draw on the unfilled board changed the zones")
    types = drc(p, os.path.join(root, "drc.json"))
    filled = sum(z.count("(filled_polygon") for z in zones_of(p))
    if types.get("zones_intersect") or not filled:
        bad.append("DRC after the draw: %s, %d filled polygons (want no zones_intersect, fills)" % (dict(types), filled))
    before = zones_of(p)
    try:
        draw_on(p, fan)
    except Exception as e:                                    # issue 215
        bad.append("draw on the filled board: %s: %s" % (type(e).__name__, e))
    if zones_of(p) != before:
        bad.append("draw on the filled board changed the zones")
    res, fails = zone_check(p)
    if fails or res.get("L4 VB", {}).get("pieces") != 2 or res.get("L4 VB", {}).get("groups") != 2:
        bad.append("check on the new board: %s, %s (want no finding, VB 2 pieces / 2 groups)" % (res, fails))
    got["draw"] = "%d zones + %d cut, %s; DRC %s; %d filled; redraw on the filled board the same" % (
        n, cuts, " ".join("%s %d" % (k, len(v)) for k, v in per_net(p).items()), dict(types) or "clean", filled)
    old = os.path.join(root, "older.kicad_pcb")
    make_board(old, legacy={"VA": [[0, 0, 2, 1], [1.5, 0, 2, 3], [0.5, 0.5, 1.8, 0.9]], "VB": [[0, 5, 1, 6], [0.5, 5.5, 1.5, 6.5], [3, 5, 4, 6]]})
    types0 = drc(old, os.path.join(root, "drc_older.json"))  # the older zones filled: a redraw removes filled zones (215)
    res0, fails0 = zone_check(old)
    try:
        draw_on(old, fan)
    except Exception as e:
        bad.append("draw on the older filled board: %s: %s" % (type(e).__name__, e))
    res1, fails1 = zone_check(old)
    if per_net(old) != want or not fails0 or fails1 or not types0.get("zones_intersect"):
        bad.append("older draw: zones %s, findings before %d after %s, DRC before %s (want %s, some, none, zones_intersect)" % (
            per_net(old), len(fails0), fails1, dict(types0), want))
    got["older"] = "DRC zones_intersect %d, findings %d (%s) -> %d; VA %d -> %d zones" % (
        types0.get("zones_intersect", 0), len(fails0), "; ".join(sorted({f["what"][:40] for f in fails0})), len(fails1),
        res0["L4 VA"]["pieces"], res1["L4 VA"]["pieces"])
    return got


def main():
    bad = []
    got, pieces_of = shapes(bad)
    root = tempfile.mkdtemp(prefix="fanout_blocks_")
    try:
        got["yield"] = yielding(root, bad)
        got.update(board(root, pieces_of, bad))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    line = "; ".join("%s %s" % kv for kv in got.items())
    if bad:
        print("FAIL fanout_blocks: %s" % line)
        for b in bad:
            print("  " + b)
        return 1
    print("OK fanout_blocks: %s" % line)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
