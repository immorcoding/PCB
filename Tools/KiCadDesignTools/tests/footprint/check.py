"""Regression benchmark of footprints made from data (issue 143): project.footprint through make_project's
[[footprints.made]], project.fp_find, project.fp_view.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.footprint.check [--keep]

Fixture chip2_grid065_grid080/ (board.toml, template C-bga-065: minimum clearance 0.09), copied into a temp folder;
make_project writes <lib>.pretty. Expected, by hand (x along the part, origin at the centre, courtyard 0.15 beyond the
box around pads and body):

  C_0603_RK  pad 0.80 x 0.90, pitch 1.40: pads "1" at (-0.70, 0), "2" at (0.70, 0); box x +-1.10 (pad), y +-0.45
             (pad; body 1.6 x 0.8 inside it in y) -> courtyard (-1.25, -0.60) .. (1.25, 0.60); Fab body +-0.8, +-0.4
  C_0402_RK  pad 0.55 x 0.55, pitch 0.90: pads at -+0.45; box x +-0.725, y +-0.275 (body 1.0 x 0.5) -> courtyard
             (-0.875, -0.425) .. (0.875, 0.425); Fab +-0.5, +-0.25
  C_0201_RK  pad 0.25 x 0.30, pitch 0.55: pads at -+0.275; box x +-0.40, y +-0.15 (body 0.6 x 0.3) -> courtyard
             (-0.55, -0.30) .. (0.55, 0.30); Fab +-0.3, +-0.15
  C_0402_RK_BODY  issue 285: C_0402_RK's numbers with courtyard = { from = "body", margin = 0.15 }: body +-0.5,
             +-0.25 -> courtyard (-0.65, -0.40) .. (0.65, 0.40) (the pads reach 0.725, beyond it); reference at
             y -(0.40 + 0.7) = -1.1, value at 1.1; silk "sides" at 0.1: lines at y -+(0.25 + 0.11) = -+0.36 to
             x -+0.115016 (the RK3568 board's RK_0402, as committed on probe/rk3568-tools)
  every chip pad smd roundrect (ratio 0.25) on F.Cu, F.Mask, F.Paste; gaps 0.60 / 0.35 / 0.30, all above 0.09
  BGA-636    28 x 28 at 0.65, pad 0.30, the 148 empty positions of the data: the hand-drawn footprint in ref/ pad by
             pad (name, position, size; 636 each); courtyard +-10 (body 19 + 0.5)
  BGA-96     9 x 16 at 0.8 without columns 4-6, pad 0.38: KiCad's FBGA-96_8x14mm_Layout9x16_P0.8mm ball by ball (name,
             position; 96 each); A1 at (-3.2, -6); courtyard (-4.5, -7.5) .. (4.5, 7.5)
  courtyard  issue 285: the 636 with { from = "body", margin = 0.5 } (the body holds every ball: +-10 as the number
             gives), the 96 with { from = "pads_body", margin = 0.5 } (the number written out); in the process: the
             number 0.15 and { from = "pads_body", margin = 0.15 } give the same bytes (C_0603_RK's numbers); a grid
             whose body is smaller than its balls (pad 0.3, pitch 0.5, rows AB, 3 columns, body 0.8 x 0.4, margin
             0.1): from body (-0.5, -0.3) .. (0.5, 0.3), from pads_body (-0.75, -0.5) .. (0.75, 0.5)

Checked: the files read by pcbnew (FootprintLoad): pads, sizes, layers, courtyard rectangle and origin as above; each
saved back by pcbnew and the copy read again: pads (name, type, shape, position, size, layers, ratio, mask margin),
outlines (kind, layer, points, width, fill) and model the same (KiCad adds uuids, empty Datasheet / Description
properties and its own generator, docs/tools.md); make_project a second time: every file the same bytes.
  silk      C_0603_RK silk = "sides", silk_clearance 0.2: two lines y = -+(0.4 + 0.05 + 0.06) = -+0.51, ends where
            the line's edge is 0.2 from the rounded pad (radius 0.25 x 0.8 = 0.2, pad 2's inner edge 0.70 - 0.40 =
            0.30, the corner's centre (0.50, 0.25)): x = 0.50 - sqrt((0.2 + 0.06 + 0.2)^2 - (0.51 - 0.25)^2) =
            0.50 - sqrt(0.144) = 0.120527; C_0402_RK "sides" at 0.2: x = 0.3125 - sqrt(0.3975^2 - 0.2225^2) < 0,
            no line and the note; C_0201_RK none; the grids the A1 mark alone. The same rule gives KiCad's stock
            lines: C_0603_1608Metric at 0.2 (x 0.14058), C_0402_1005Metric at 0.1 (x 0.107836)
  fp_find  Rockchip's 0603 (the board's table): exit 1, "no footprint matches", the nearest three with
            Capacitor_SMD:C_0603_1608Metric first (+0.100, +0.050, +0.150); KiCad's own 0603 numbers (0.9 x 0.95,
            1.55): exit 0 naming it
  must fail make_project exit 2, naming the fault, nothing written: no source; pads overlapping (pitch 0.5, pad 0.6);
            an unsupported kind (the message lists chip2, grid); a hand-made file of the name in the library (left
            as it was); a derived footprint of the name; a grid gap of 0.05 below the minimum clearance 0.09; a name
            made twice; silk = "sides" without silk_clearance; a courtyard table with from = "pads" (the two
            supported named), one without margin (issue 285). A body that does not reach the pads: a note, exit 0
  fp_view   the five pictures, the chips against KiCad's stock C_0603_1608Metric, C_0402_1005Metric,
            C_0201_0603Metric (and C_0402_RK_BODY against C_0402_1005Metric), the 636 against ref/, the 96 against the stock FBGA-96, and the two placed on scratch
            boards (--placed chips, --placed grids: KiCad's rendering, two kicad-cli exports and two Edge shots), into
            out/regress/footprint/ of the repository (git-ignored; kept for review)

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves the temp folder.
"""
import contextlib, io, os, re, shutil, sys, tempfile

import pcbnew                                                                    # noqa: E402
from Tools.KiCadDesignTools.core import paths                                    # noqa: E402
from Tools.KiCadDesignTools.project import footprint, fp_find, fp_view, make_project   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "chip2_grid065_grid080")
REF636 = os.path.join(FIXTURE, "ref", "BGA-636_19x19mm_Layout28x28_P0.65mm.kicad_mod")
PICS = os.path.join(paths.REPO, "out", "regress", "footprint")
LIB = "fpbench"
CHIPS = {  # name: (pad x, pad y, pad w, pad h, courtyard x0 y0 x1 y1, fab half x, half y, stock reference)
    "C_0603_RK": (0.70, 0.80, 0.90, (-1.25, -0.60, 1.25, 0.60), (0.8, 0.4), "Capacitor_SMD:C_0603_1608Metric"),
    "C_0402_RK": (0.45, 0.55, 0.55, (-0.875, -0.425, 0.875, 0.425), (0.5, 0.25), "Capacitor_SMD:C_0402_1005Metric"),
    "C_0201_RK": (0.275, 0.25, 0.30, (-0.55, -0.30, 0.55, 0.30), (0.3, 0.15), "Capacitor_SMD:C_0201_0603Metric"),
    "C_0402_RK_BODY": (0.45, 0.55, 0.55, (-0.65, -0.40, 0.65, 0.40), (0.5, 0.25), "Capacitor_SMD:C_0402_1005Metric"),
}
G636, G96 = "BGA-636_19x19mm_Layout28x28_P0.65mm", "BGA-96_8x14_P0.8"
STOCK96 = "Package_BGA:FBGA-96_8x14mm_Layout9x16_P0.8mm"
EPS = 1e-6


def call(fn, *argv):
    """(exit code, output) of a tool's main in this process."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = fn(list(argv))
        except SystemExit as e:
            code = e.code
    return code, buf.getvalue()


def near(a, b):
    return all(abs(x - y) < EPS for x, y in zip(a, b)) and len(a) == len(b)


def pcb_check(lib, fails):
    """The made files as pcbnew reads them, against the hand numbers."""
    mm = pcbnew.ToMM
    for name, (x, w, h, crt, fab, _) in CHIPS.items():
        fp = pcbnew.FootprintLoad(lib, name)
        if fp is None:
            fails.append("%s: pcbnew does not load it" % name)
            continue
        pads = {p.GetNumber(): p for p in fp.Pads()}
        got = {n: (mm(p.GetPosition().x), mm(p.GetPosition().y), mm(p.GetSize(pcbnew.F_Cu).x), mm(p.GetSize(pcbnew.F_Cu).y))
               for n, p in pads.items()}
        want = {"1": (-x, 0, w, h), "2": (x, 0, w, h)}
        if set(got) != set(want) or not all(near(got[n], want[n]) for n in want):
            fails.append("%s: pads %s, expected %s" % (name, got, want))
        for n, p in pads.items():
            lay = sorted(p.GetLayerSet().Seq())
            if lay != sorted([pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste]) or p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD \
                    or p.GetShape(pcbnew.F_Cu) != pcbnew.PAD_SHAPE_ROUNDRECT:
                fails.append("%s pad %s: layers %s, attribute %s, shape %s" % (name, n, lay, p.GetAttribute(), p.GetShape(pcbnew.F_Cu)))
        rects = [(mm(g.GetStart().x), mm(g.GetStart().y), mm(g.GetEnd().x), mm(g.GetEnd().y))
                 for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd]
        if len(rects) != 1 or not near(rects[0], crt):
            fails.append("%s: courtyard %s, expected %s" % (name, rects, crt))
        if mm(fp.GetPosition().x) != 0 or mm(fp.GetPosition().y) != 0:
            fails.append("%s: origin %s" % (name, fp.GetPosition()))
        body = footprint.read(os.path.join(lib, name + ".kicad_mod")).outline("F.Fab")
        if not near(body, (-fab[0], -fab[1], fab[0], fab[1])):
            fails.append("%s: Fab body %s, expected +-%s" % (name, body, fab))
    for name, n, a1, crt in ((G636, 636, (-8.775, -8.775), (-10, -10, 10, 10)), (G96, 96, (-3.2, -6.0), (-4.5, -7.5, 4.5, 7.5))):
        fp = pcbnew.FootprintLoad(lib, name)
        pads = {p.GetNumber(): p for p in fp.Pads()}
        rects = [(mm(g.GetStart().x), mm(g.GetStart().y), mm(g.GetEnd().x), mm(g.GetEnd().y))
                 for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd]
        if len(pads) != n or not near((mm(pads["A1"].GetPosition().x), mm(pads["A1"].GetPosition().y)), a1) \
                or len(rects) != 1 or not near(rects[0], crt):
            fails.append("%s: %d pads, A1 at %s, courtyard %s (expected %d, %s, %s)" % (
                name, len(pads), pads.get("A1") and pads["A1"].GetPosition(), rects, n, a1, crt))


def silk_check(lib, out, fails):
    """chip2 silk = "sides" by hand (module docstring), the too-short case's note, KiCad's own stock lines."""
    silk = lambda name: sorted((s.kind, [(round(x, 6), round(y, 6)) for x, y in s.pts], s.width)
                               for s in footprint.read(os.path.join(lib, name + ".kicad_mod")).shapes if s.layer == "F.SilkS")
    want = [("line", [(-0.120527, -0.51), (0.120527, -0.51)], 0.12), ("line", [(-0.120527, 0.51), (0.120527, 0.51)], 0.12)]
    if silk("C_0603_RK") != want:
        fails.append("C_0603_RK silk sides: %s, expected %s" % (silk("C_0603_RK"), want))
    for name in ("C_0402_RK", "C_0201_RK"):
        if silk(name):
            fails.append("%s: silk %s, expected none" % (name, silk(name)))
    want = [("line", [(-0.115016, -0.36), (0.115016, -0.36)], 0.12), ("line", [(-0.115016, 0.36), (0.115016, 0.36)], 0.12)]
    if silk("C_0402_RK_BODY") != want:
        fails.append("C_0402_RK_BODY silk sides: %s, expected %s" % (silk("C_0402_RK_BODY"), want))
    texts = sorted((t[0], t[1], round(t[3], 6), round(t[4], 6)) for t in footprint.read(
        os.path.join(lib, "C_0402_RK_BODY.kicad_mod")).texts if t[0] == "property")
    want = [("property", "Reference", 0.0, -1.1), ("property", "Value", 0.0, 1.1)]
    if texts != want:
        fails.append("C_0402_RK_BODY reference and value: %s, expected %s (0.7 beyond the courtyard)" % (texts, want))
    note = 'note: C_0402_RK: silk = "sides" left out: with silk_clearance 0.2 the lines between the pads would be shorter than 0.2 mm'
    if note not in out:
        fails.append("no note for C_0402_RK's short silk lines in\n%s" % out)
    for kind in (G636, G96):
        s = silk(kind)
        if len(s) != 1 or s[0][0] != "poly":
            fails.append("%s: silk %s, expected the A1 mark alone" % (kind, s))
    # the same rule gives KiCad's stock lines: C_0603_1608Metric at 0.2, C_0402_1005Metric at 0.1
    for stock, pad, pitch, body, clr in (("C_0603_1608Metric", [0.9, 0.95], 1.55, [1.6, 0.8], 0.2),
                                         ("C_0402_1005Metric", [0.56, 0.62], 0.96, [1.0, 0.5], 0.1)):
        m = footprint.Made(dict(name="x", kind="chip2", pad=pad, pitch=pitch, body=body, courtyard=0.25, source="bench",
                                silk="sides", silk_clearance=clr))
        got = footprint.silk_sides(m)
        ref = [s for s in footprint.read(os.path.join(paths.KICAD_FP, "Capacitor_SMD.pretty", stock + ".kicad_mod")).shapes
               if s.layer == "F.SilkS"]
        ex, ey = ref[0].pts[1]
        if got is None or abs(got[0] - abs(ex)) > 1e-5 or abs(got[1] - abs(ey)) > 1e-5:
            fails.append("silk sides for %s's numbers at %s: %s, the stock file has (%s, %s)" % (stock, clr, got, ex, ey))


def courtyard_forms(fails):
    """Issue 285, in the process: the number and its written-out table give the same bytes; a grid's courtyard from
    its body alone when the body is smaller than its balls."""
    chip = dict(name="x", kind="chip2", pad=[0.80, 0.90], pitch=1.40, body=[1.6, 0.8], courtyard=0.15, source="bench")
    a = footprint.make(chip)[0]
    b = footprint.make(dict(chip, courtyard={"from": "pads_body", "margin": 0.15}))[0]
    if a != b:
        fails.append("courtyard 0.15 and { from = \"pads_body\", margin = 0.15 } differ")
    grid = dict(name="g", kind="grid", pad=0.3, pitch=[0.5, 0.5], rows="AB", cols=3, body=[0.8, 0.4], source="bench")
    for frm, want in (("body", (-0.5, -0.3, 0.5, 0.3)), ("pads_body", (-0.75, -0.5, 0.75, 0.5))):
        text, _ = footprint.make(dict(grid, courtyard={"from": frm, "margin": 0.1}))
        got = footprint.parse(text).outline("F.CrtYd")
        if not near(got, want):
            fails.append("grid courtyard from %s: %s, expected %s" % (frm, got, want))


def same(fa, fb):
    """What differs between two Footprints' pads, outlines and model: [text]."""
    out = []
    key = lambda p: (p.name, p.type, p.shape, round(p.x, 6), round(p.y, 6), round(p.w, 6), round(p.h, 6), p.layers, p.rratio, p.mask_margin)
    a, b = sorted(map(key, fa.pads)), sorted(map(key, fb.pads))
    if a != b:
        out.append("pads: %s" % [x for x in a if x not in b][:3])
    sk = lambda s: (s.kind, s.layer, [(round(x, 6), round(y, 6)) for x, y in s.pts], round(s.width, 6), s.fill)
    if sorted(map(sk, fa.shapes)) != sorted(map(sk, fb.shapes)):
        out.append("outlines: %s / %s" % (sorted(map(sk, fa.shapes)), sorted(map(sk, fb.shapes))))
    if fa.model != fb.model:
        out.append("model %s / %s" % (fa.model, fb.model))
    return out


def round_trip(lib, tmp, fails):
    rt = os.path.join(tmp, "rt.pretty")
    os.makedirs(rt)
    io_ = pcbnew.PCB_IO_KICAD_SEXPR()
    for name in list(CHIPS) + [G636, G96]:
        io_.FootprintSave(rt, pcbnew.FootprintLoad(lib, name))
        d = same(footprint.read(os.path.join(lib, name + ".kicad_mod")), footprint.read(os.path.join(rt, name + ".kicad_mod")))
        if d:
            fails.append("%s: pcbnew's save changed %s" % (name, "; ".join(d)))


def by_name(a, b, what, fails, size=True):
    pa = {p.name: p for p in a.numbered()}
    pb = {p.name: p for p in b.numbered()}
    bad = sorted(set(pa) ^ set(pb))
    for n in set(pa) & set(pb):
        p, q = pa[n], pb[n]
        if abs(p.x - q.x) > EPS or abs(p.y - q.y) > EPS or (size and (abs(p.w - q.w) > EPS or abs(p.h - q.h) > EPS)):
            bad.append(n)
    if bad or len(pa) != len(pb):
        fails.append("%s: %d / %d pads, %d differ: %s" % (what, len(pa), len(pb), len(bad), sorted(bad)[:10]))
    return len(pa)


def must_fail(fails):
    base = open(os.path.join(FIXTURE, "board.toml"), encoding="utf-8").read()
    parts = base.split("\n[[footprints.made]]\n")
    head, chip = parts[0] + "\n", "\n" + parts[1]                 # the board, the 0603 table
    hand = '(footprint "C_0603_RK"\n\t(version 20260206)\n\t(generator "pcbnew")\n\t(generator_version "10.0")\n\t(layer "F.Cu")\n)\n'
    derived = ('[[footprints.derived]]\nlib = "Package_BGA"\nfootprint = "BGA-90_8.0x13.0mm_Layout2x3x15_P0.8mm"\n'
               'name = "C_0603_RK"\npad_size = [0.4, 0.33]\npads = 90\n')
    grid = '[[footprints.made]]\nname = "TIGHT"\nkind = "grid"\npad = 0.35\npitch = [0.4, 0.4]\nrows = "AB"\ncols = 2\n' \
           'body = [1.0, 1.0]\ncourtyard = 0.1\nsource = "bench"\n'
    cases = [
        ("no source", re.sub(r'source = "[^"]*"\n', "", chip), None, "missing source"),
        ("pads overlapping", chip.replace("pad = [0.80, 0.90]", "pad = [0.6, 0.90]").replace("pitch = 1.40", "pitch = 0.5"),
         None, "pads 1 and 2 overlap"),
        ("unsupported kind", chip.replace('kind = "chip2"', 'kind = "dual"'), None, "supported kinds: chip2, grid"),
        ("hand-made of that name", chip, hand, "not written by this tool"),
        ("derived of that name", chip + "\n" + derived, None, "derived footprint"),
        ("gap below the minimum clearance", None, None, "below the board's minimum clearance 0.09"),
        ("name made twice", chip + "\n[[footprints.made]]" + chip, None, "name made twice"),
        ("silk sides without its clearance", re.sub(r"silk_clearance = [\d.]+\n", "", chip), None, "needs silk_clearance"),
        ("courtyard from unknown", chip.replace("courtyard = 0.15", 'courtyard = { from = "pads", margin = 0.15 }'), None,
         "courtyard from = 'pads': one of pads_body, body"),
        ("courtyard without margin", chip.replace("courtyard = 0.15", 'courtyard = { from = "body" }'), None,
         "courtyard: missing margin"),
    ]
    for what, table, file, says in cases:
        tmp = tempfile.mkdtemp(prefix="fp_fail_")
        try:
            toml = head + ("[[footprints.made]]" + table if table is not None else grid)
            open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(toml)
            if file:
                os.makedirs(os.path.join(tmp, LIB + ".pretty"))
                open(os.path.join(tmp, LIB + ".pretty", "C_0603_RK.kicad_mod"), "w", encoding="utf-8").write(file)
            code, out = call(make_project.main, tmp)
            wrote = os.path.exists(os.path.join(tmp, "fpbench.kicad_pro"))
            kept = not file or open(os.path.join(tmp, LIB + ".pretty", "C_0603_RK.kicad_mod"), encoding="utf-8").read() == file
            if code != 2 or says not in out or wrote or not kept:
                fails.append("must fail, %s: exit %s, %r expected in the output, project written %s, hand file kept %s\n%s"
                             % (what, code, says, wrote, kept, out))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    # a body that does not reach the pads: a note, not an error
    tmp = tempfile.mkdtemp(prefix="fp_note_")
    try:
        open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(
            head + "[[footprints.made]]" + chip.replace("body = [1.6, 0.8]", "body = [0.5, 0.8]"))
        code, out = call(make_project.main, tmp)
        if code != 0 or "note: C_0603_RK: body length 0.5 does not reach the pads" not in out:
            fails.append("small body: exit %s, no note\n%s" % (code, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    fails, notes = [], []
    tmp = tempfile.mkdtemp(prefix="footprint_")
    try:
        board = os.path.join(tmp, "board")
        shutil.copytree(FIXTURE, board)
        code, out = call(make_project.main, board)
        lib = os.path.join(board, LIB + ".pretty")
        if code != 0:
            print("FAIL footprint: make_project exit %s\n%s" % (code, out))
            return 1
        first = {f: open(os.path.join(lib, f), "rb").read() for f in os.listdir(lib)}
        silk_check(lib, out, fails)
        if len(first) != 6:
            fails.append("%d files in %s.pretty, 6 expected: %s" % (len(first), LIB, sorted(first)))
        courtyard_forms(fails)
        pcb_check(lib, fails)
        round_trip(lib, tmp, fails)
        n636 = by_name(footprint.read(os.path.join(lib, G636 + ".kicad_mod")), footprint.read(REF636), "636 against ref/", fails)
        stock = os.path.join(paths.KICAD_FP, "Package_BGA.pretty", STOCK96.split(":")[1] + ".kicad_mod")
        n96 = by_name(footprint.read(os.path.join(lib, G96 + ".kicad_mod")), footprint.read(stock), "96 against the stock",
                      fails, size=False)
        code, out = call(make_project.main, board)
        again = {f: open(os.path.join(lib, f), "rb").read() for f in os.listdir(lib)}
        if code != 0 or again != first:
            fails.append("second make_project: exit %s, files differ: %s" % (code, [f for f in first if again.get(f) != first[f]]))
        # fp_find
        code, out = call(fp_find.main, board, "C_0603_RK")
        lines = [l for l in out.splitlines() if l.startswith("  ")]
        if code != 1 or "no footprint matches within 0.02 mm" not in out or len(lines) != 3 or \
                not lines[0].lstrip().startswith("Capacitor_SMD:C_0603_1608Metric") or \
                not all(s in lines[0] for s in ("(+0.100)", "(+0.050)", "(+0.150)")):
            fails.append("fp_find Rockchip 0603: exit %s\n%s" % (code, out))
        code, out2 = call(fp_find.main, "--pads", "2", "--size", "0.9", "0.95", "--pitch", "1.55", "--lib", "Capacitor_SMD")
        if code != 0 or "Capacitor_SMD:C_0603_1608Metric" not in out2:
            fails.append("fp_find the stock 0603's own numbers: exit %s\n%s" % (code, out2))
        must_fail(fails)
        # pictures
        shutil.rmtree(PICS, ignore_errors=True)
        refs = [CHIPS[n][5] for n in CHIPS] + [REF636, STOCK96]
        nc = len(CHIPS)
        args = [board] + list(CHIPS) + [G636, G96, "--out", PICS] + [a for r in refs for a in ("--against", r)]
        code, out3 = call(fp_view.main, *args)
        for what, names, rr in (("chips", list(CHIPS), refs[:nc]), ("grids", [G636, G96], refs[nc:])):
            args = [board] + names + ["--out", PICS, "--placed", what] + [a for r in rr for a in ("--against", r)]
            c2, o2 = call(fp_view.main, *args)
            code, out3 = code or c2, out3 + o2
        pngs = sorted(f for f in os.listdir(PICS) if f.endswith(".png")) if os.path.isdir(PICS) else []
        if code != 0 or len(pngs) != nc + 4:
            fails.append("fp_view: exit %s, %s\n%s" % (code, pngs, out3))
    finally:
        if "--keep" in argv:
            print("kept %s" % tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL footprint: " + "\n".join(fails))
        return 1
    print("OK footprint: 4 chips and 2 grids made from data as calculated by hand and as pcbnew reads them, unchanged by "
          "pcbnew's save; the 636-ball grid = the hand-drawn one pad by pad (%d), the 96-ball = KiCad's FBGA-96 (%d); "
          "same bytes twice; the courtyard's two forms (from body: the RK3568 board's decided 0402; the number = from "
          "pads_body; a grid's body alone); fp_find (no match for Rockchip's 0603, nearest C_0603_1608Metric; the stock "
          "numbers found); silk sides by hand and as the stock chips; 10 must-fail cases and a note; 8 pictures in "
          "out/regress/footprint" % (n636, n96))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
