"""Regression benchmark for the ball fields read without pcbnew (placement.ball_field, issue 141): views.sketch_view
puts a part declared with gap_from = "balls" where placement.place puts it.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.sketch_balls.check

The sketch's positions are views.sketch_view.sketch_plan(cfg) (the Plan the picture draws, ball fields from the
footprint files the board file names); the placement step's are read from the board after placement.place has run
on it (KiCad's python, through core.heavy). Both go through ball_field.box; T checks box against pcbnew's own turn and
flip. Expected values by hand (mm):

  T  box against pcbnew: three footprints (core_back_a1/benchlib.pretty A1_ORIGIN_4x3, origin at ball A1; the made
     GRID_MADE_2x5; the stock BGA-96_9.0x13.0mm_Layout2x3x16_P0.8mm) at rotations 0 / 90 / 180 / 270, top and back:
     the box of the file's pad centres by ball_field.box = the box of the pads pcbnew puts there (Flip left-right,
     SetOrientationDegrees, as placement.place moves a part), 24 cases, to 0.001
  J  tests/place's fixture with U2 and U3 declared 7.5 from U1 with gap_from = "balls" (its case J; footprints from
     KiCad's stock library): sketch U2 (7.8, 21) rot 0, U3 (21, 7.8) rot 90, the same as the placement step's
  C  core_back_a1/ (a core block at (20, 20); every part in core/place.toml; U1 = A1_ORIGIN_4x3 on the back, balls
     at x 0..3, y -2..0 from its position there; block mm):
       U2 rot 90, A1_ORIGIN_4x3 (balls x 0..2, y -3..0)   east 2.0:  x = 3 + 2.0 - 0 = 5            -> local (25, 20)
       U3 rot 0, the made grid (balls +-0.4 x +-1.3)      south 1.5: y = 0 + 1.5 + 1.3 = 2.8        -> local (20, 22.8)
       U4 rot 0, A1_ORIGIN_4x3 (balls x 0..3, y 0..2)     west 2.5:  x = 0 - 2.5 - 3 = -5.5         -> local (14.5, 20)
       U5 rot 270, the derived BGA-96 (balls +-6.0 x +-3.2) north 3.0: y = -2 - 3.0 - 3.2 = -8.2   -> local (20, 11.8)
     sketch and placement step the same (0.001) and as above; U5's rule area BGA_MEM_N centred on it, 13 x 9 (the
     core block's part drawn); the footprints read from benchlib.pretty, the [[footprints.made]] table and the
     derived table's stock source (the sketch's), the board's built from make_project.plan_footprints' texts.
     One case each: rotated 90 (U2), on the back (U1: a top-side reading would give U3 y 4.8, U5 y -6.2), an origin
     off the ball field's centre (U2, U4).
  the placement picture (issue 147: a board without a copper sketch got no picture at all; sketch_view.pictures, what
  main draws, decided before matplotlib is imported):
     P1 J's and C's folders (no [copper] sketch): one picture place.png, no layer; its parts every part of place.toml
        (C: core/place.toml's) but the holes, each at the placement step's position, rotation and side (0.001);
        main(cfg, out) gets as far as importing matplotlib (KiCad's python has none: ModuleNotFoundError naming it,
        nothing raised before)
     P2 C's folder with [copper] sketch naming a sketch of `whole` regions only: one place.png, its title naming the
        sketch
     P3 templates/demo_board (a sketch with drawn regions on L1 and L5): copper_L1.png and copper_L5.png with the
        titles as before issue 147 (the layers that have drawn regions, the `whole` nets named), no parts drawn
     P4 must fail: [copper] sketch naming a file that does not exist: ConfigError naming it
  must fail (the sketch: ConfigError, no position, never the body):
     E1 A1_ORIGIN_4x3.kicad_mod removed: names every place looked in (benchlib.pretty file, made and derived tables,
        KiCad's stock library)
     E2 A1_ORIGIN_4x3.kicad_mod without pads: "has no pads" and the file
     E3 the board names "A1_ORIGIN_4x3" without a library: "names no library"
     E4 a part beside U1 the board does not hold (U9): "not on the board"
     E5 no board file: names the board file

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. Two placement runs through core.heavy, one at a time:
about 4 s.
"""
import os, re, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.placement import ball_field
from Tools.KiCadDesignTools.project import footprint, make_project
from Tools.KiCadDesignTools.tests.place import check as place_bench
from Tools.KiCadDesignTools.views import sketch_view

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "core_back_a1")
LIB = paths.KICAD_FP
OX, OY = 100.0, 100.0
TOL = 0.001
STOCK = ("Package_BGA", "BGA-96_9.0x13.0mm_Layout2x3x16_P0.8mm")
# core_back_a1: ref -> footprint ("benchlib:..." as net2pcb names the board's own library)
CORE_PARTS = {"U1": "A1_ORIGIN_4x3", "U2": "A1_ORIGIN_4x3", "U3": "GRID_MADE_2x5", "U4": "A1_ORIGIN_4x3",
              "U5": "BGA-96_DERIVED_PAD0.35"}
CORE_WANT = {"U1": (20.0, 20.0), "U2": (25.0, 20.0), "U3": (20.0, 22.8), "U4": (14.5, 20.0), "U5": (20.0, 11.8)}


def run(*args):
    r = heavy.kicad_py(*args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + (r.stderr or "")


def positions(path):
    b = pcbnew.LoadBoard(path)
    return {f.GetReference(): (round(ToMM(f.GetPosition().x) - OX, 6), round(ToMM(f.GetPosition().y) - OY, 6),
                               round(f.GetOrientationDegrees()) % 360, f.GetLayer() == pcbnew.B_Cu)
            for f in b.GetFootprints()}


def near(a, b):
    return a is not None and b is not None and all(abs(x - y) <= TOL for x, y in zip(a, b))


def pcbnew_box(fp, rot, bottom):
    """The box of fp's pads relative to its position after pcbnew's own flip and turn (as placement.place moves it)."""
    if (fp.GetLayer() == pcbnew.B_Cu) != bottom:
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    c = fp.GetPosition()
    pts = [(ToMM(p.GetPosition().x - c.x), ToMM(p.GetPosition().y - c.y)) for p in fp.Pads()]
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))


def core_folder(tmp, name):
    """A copy of core_back_a1 with its board file: every part at the origin, its footprint loaded from benchlib.pretty
    or, for the made and derived ones, from make_project.plan_footprints' texts (what the project step would write),
    named "benchlib:NAME"."""
    d = os.path.join(tmp, name)
    shutil.copytree(FIX, d)
    cfg = config.load(d)
    scratch = os.path.join(tmp, name + "_made.pretty")
    os.makedirs(scratch, exist_ok=True)
    for n, text, _what in make_project.plan_footprints(cfg)[0]:
        open(os.path.join(scratch, n + ".kicad_mod"), "w", encoding="utf-8", newline="\n").write(text)
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(4)
    for ref, n in CORE_PARTS.items():
        lib = os.path.join(d, "benchlib.pretty") if os.path.isfile(os.path.join(d, "benchlib.pretty", n + ".kicad_mod")) else scratch
        f = pcbnew.FootprintLoad(lib, n)
        f.SetFPID(pcbnew.LIB_ID("benchlib", n))
        f.SetReference(ref)
        b.Add(f)
        f.SetPosition(VECTOR2I(mm(OX), mm(OY)))
    pcbnew.SaveBoard(os.path.join(d, "bench.kicad_pcb"), b)
    return d


def placement_picture(d, P, tag, fails):
    """P1 on folder d (no copper sketch) against the placement step's positions P: the one picture's parts."""
    cfg = config.load(d)
    plan, _regions, pics = sketch_view.pictures(cfg)
    if [(p["file"], p["layer"]) for p in pics] != [("place.png", None)]:
        fails.append("P1 %s: pictures %r, expected one place.png" % (tag, [(p["file"], p["layer"]) for p in pics]))
        return 0
    got = {ref: (xy, rot % 360, back) for ref, xy, rot, back, _body in pics[0]["parts"]}
    want_refs = sorted(r for r in cfg.placement()["parts"] if r not in plan.holes)
    if sorted(got) != want_refs:
        fails.append("P1 %s: parts %s, expected %s" % (tag, sorted(got), want_refs))
    for ref, (xy, rot, back) in got.items():
        p = P.get(ref)
        if not (p and near(xy, p[:2]) and rot == p[2] and back == p[3]):
            fails.append("P1 %s %s: picture %r, placement step %r" % (tag, ref, (xy, rot, back), p))
    try:
        sketch_view.main(cfg, os.path.join(d, "out", "sketch"))
        if not os.path.isfile(os.path.join(d, "out", "sketch", "place.png")):     # a python with matplotlib draws it
            fails.append("P1 %s: main wrote no place.png" % tag)
    except ModuleNotFoundError as e:
        if e.name != "matplotlib":
            fails.append("P1 %s: main raised %r before drawing" % (tag, e))
    except Exception as e:                          # noqa: anything else is raised before drawing
        fails.append("P1 %s: main raised %s: %s before drawing" % (tag, type(e).__name__, e))
    return len(got)


def sketch_error(d):
    try:
        sketch_view.sketch_plan(config.load(d))
    except config.ConfigError as e:
        return str(e)
    return None


def main():
    tmp = tempfile.mkdtemp(prefix="sketch_balls_")
    fails = []
    def want(name, got, exp):
        if got != exp:
            fails.append("%s: got %r, expected %r" % (name, got, exp))
    try:
        # T: ball_field.box against pcbnew's flip and turn
        made = footprint.make(config.load(FIX).get("footprints.made")[0])[0]
        mdir = os.path.join(tmp, "t_made.pretty")
        os.makedirs(mdir)
        open(os.path.join(mdir, "GRID_MADE_2x5.kicad_mod"), "w", encoding="utf-8").write(made)
        cases = 0
        for folder, n in ((os.path.join(FIX, "benchlib.pretty"), "A1_ORIGIN_4x3"), (mdir, "GRID_MADE_2x5"),
                          (os.path.join(LIB, STOCK[0] + ".pretty"), STOCK[1])):
            centres = [(p.x, p.y) for p in footprint.read(os.path.join(folder, n + ".kicad_mod")).pads]
            b = pcbnew.BOARD()
            fp = pcbnew.FootprintLoad(folder, n)
            b.Add(fp)
            fp.SetPosition(VECTOR2I(mm(OX), mm(OY)))
            for bottom in (False, True):
                for rot in (0, 90, 180, 270):
                    got, exp = ball_field.box(centres, rot, bottom), pcbnew_box(fp, rot, bottom)
                    cases += 1
                    if not near(got, exp):
                        fails.append("T %s rot %d %s: box %r, pcbnew %r" % (n, rot, "back" if bottom else "top", got, exp))
        want("T cases", cases, 24)

        # J: tests/place's gap_from = "balls" group
        text = open(os.path.join(place_bench.FIX, "place.toml"), encoding="utf-8").read()
        balls = (text.replace('U2 = { west_of = "U1", gap = 7.5,', 'U2 = { west_of = "U1", gap = 7.5, gap_from = "balls",')
                 .replace('U3 = { north_of = "U1", gap = 7.5,', 'U3 = { north_of = "U1", gap = 7.5, gap_from = "balls",'))
        want("J place.toml edited", balls.count('gap_from = "balls"'), 2)
        dj = place_bench.folder(tmp, "j", balls)
        sk = sketch_view.sketch_plan(config.load(dj)).place
        rc, out = run("Tools.KiCadDesignTools.placement.place", dj)
        want("J place exit", rc, 0)
        if rc:
            fails.append("J output: " + " | ".join(out.strip().splitlines()[-4:]))
        P = positions(os.path.join(dj, "bench.kicad_pcb"))
        for ref, exp in (("U2", (7.8, 21.0, 0)), ("U3", (21.0, 7.8, 90))):
            s, p = sk.get(ref), P.get(ref)
            if not (near(s[:2], p[:2]) and s[2] == p[2] and near(s[:2], exp[:2]) and s[2] == exp[2]):
                fails.append("J %s: sketch %r, placement step %r, expected %r" % (ref, s, p and p[:3], exp))
        n_pic = placement_picture(dj, P, "J", fails)

        # C: the core block: back side, turned, origin off the ball field's centre; made and derived footprints
        dc = core_folder(tmp, "c")
        plan = sketch_view.sketch_plan(config.load(dc))
        rc, out = run("Tools.KiCadDesignTools.placement.place", dc)
        want("C place exit", rc, 0)
        if rc:
            fails.append("C output: " + " | ".join(out.strip().splitlines()[-4:]))
        P = positions(os.path.join(dc, "bench.kicad_pcb"))
        for ref, exp in CORE_WANT.items():
            s, p = plan.place.get(ref), P.get(ref)
            if not (s and p and near(s[:2], p[:2]) and near(s[:2], exp) and s[2] % 360 == p[2]):
                fails.append("C %s: sketch %r, placement step %r, expected %r" % (ref, s, p and p[:3], exp))
        want("C U1 on the back (placement step)", P.get("U1", (0, 0, 0, False))[3], True)
        a = next((a for a in plan.areas if a["name"] == "BGA_MEM_N"), None)
        want("C rule area of the block's U5", a and (a["centre"], a["size"]), ((20.0, 11.8), (13.0, 9.0)))
        where = {n: ball_field.footprint_file(config.load(dc), "benchlib:" + n)[1] for n in set(CORE_PARTS.values())}
        want("C footprint sources", {n: os.path.basename(w) if os.path.isfile(w) else re.sub(r".*(\[\[.*)", r"\1", w)
                                     for n, w in where.items()},
             {"A1_ORIGIN_4x3": "A1_ORIGIN_4x3.kicad_mod", "GRID_MADE_2x5": "[[footprints.made]] GRID_MADE_2x5",
              "BGA-96_DERIVED_PAD0.35": STOCK[1] + ".kicad_mod"})
        n_pic += placement_picture(dc, P, "C", fails)

        # P2: a copper sketch of `whole` regions only; P3: a sketch with drawn regions (the demo board); P4: no file
        open(os.path.join(dc, "copper.sketch"), "w", encoding="utf-8").write("region L1_GND GND L1 whole\n")
        open(os.path.join(dc, "board.toml"), "a", encoding="utf-8").write('\n[copper]\nsketch = "copper.sketch"\n')
        _p, _r, pics = sketch_view.pictures(config.load(dc))
        want("P2 pictures (sketch without a drawn region)", [(p["file"], p["layer"], "no drawn region in copper.sketch" in p["title"])
                                                             for p in pics], [("place.png", None, True)])
        demo = config.load(os.path.join(paths.REPO, "templates", "demo_board"))
        regions = sketch_view.read_sketch(demo.path(demo.need("copper.sketch")))
        _p, _r, pics = sketch_view.pictures(demo)
        want("P3 demo board pictures", [(p["file"], p["layer"], p["title"], p["parts"]) for p in pics],
             [("copper_L1.png", "L1", "L1: drawn regions; the rest of the layer is GND", None),
              ("copper_L5.png", "L5", "L5: drawn regions; the rest of the layer is GND", None)])
        want("P3 demo board regions handed to the drawing", _r, regions)
        s = open(os.path.join(dc, "board.toml"), encoding="utf-8").read()
        open(os.path.join(dc, "board.toml"), "w", encoding="utf-8").write(s.replace('sketch = "copper.sketch"', 'sketch = "gone.sketch"'))
        try:
            sketch_view.pictures(config.load(dc))
            fails.append("P4 (no sketch file): no error")
        except config.ConfigError as e:
            if "gone.sketch" not in str(e):
                fails.append("P4 (no sketch file): %s" % e)

        # must fail
        d1 = core_folder(tmp, "e1")
        own = os.path.join(d1, "benchlib.pretty", "A1_ORIGIN_4x3.kicad_mod")
        os.remove(own)
        e = sketch_error(d1)
        stock = os.path.join(LIB, "benchlib.pretty", "A1_ORIGIN_4x3.kicad_mod")
        if not (e and "looked in" in e and own in e and stock in e and "[[footprints.made]]" in e
                and "[[footprints.derived]]" in e):
            fails.append("E1 (no footprint file): %r" % e)
        d2 = core_folder(tmp, "e2")
        p2 = os.path.join(d2, "benchlib.pretty", "A1_ORIGIN_4x3.kicad_mod")
        s = re.sub(r"\t\(pad .*\n", "", open(p2, encoding="utf-8").read())
        open(p2, "w", encoding="utf-8").write(s)
        e = sketch_error(d2)
        if not (e and "has no pads" in e and p2 in e):
            fails.append("E2 (no pads): %r" % e)
        d3 = core_folder(tmp, "e3")
        pcb = os.path.join(d3, "bench.kicad_pcb")
        s = open(pcb, encoding="utf-8").read()
        want("E3 board edited", s.count('(footprint "benchlib:A1_ORIGIN_4x3"'), 3)
        open(pcb, "w", encoding="utf-8").write(s.replace('(footprint "benchlib:A1_ORIGIN_4x3"', '(footprint "A1_ORIGIN_4x3"'))
        e = sketch_error(d3)
        if not (e and "names no library" in e):
            fails.append("E3 (no library name): %r" % e)
        d4 = core_folder(tmp, "e4")
        cp = os.path.join(d4, "core", "place.toml")
        open(cp, "a", encoding="utf-8").write('U9 = { east_of = "U2", gap = 1.0, gap_from = "balls", rot = 0 }\n')
        e = sketch_error(d4)
        if not (e and "U9 is not on the board" in e):
            fails.append("E4 (part not on the board): %r" % e)
        d5 = core_folder(tmp, "e5")
        os.remove(os.path.join(d5, "bench.kicad_pcb"))
        e = sketch_error(d5)
        if not (e and "no board file" in e and os.path.join(d5, "bench.kicad_pcb") in e):
            fails.append("E5 (no board file): %r" % e)
        if fails:
            print("FAIL sketch_balls: " + "; ".join(fails))
            return 1
        print("OK sketch_balls: ball_field.box = pcbnew's flip and turn in %d cases (3 footprints x 4 rotations x 2 "
              "sides); sketch = placement step (%.3f mm): tests/place J U2 (7.8, 21), U3 (21, 7.8) rot 90; core block "
              "U2 (25, 20) rot 90, U3 (20, 22.8), U4 (14.5, 20), U5 (20, 11.8) rot 270 beside U1 on the back (origin at "
              "A1; own library, made and derived sources); without a copper sketch one placement picture, its %d parts "
              "where the placement step puts them (J and C; a sketch of whole regions only: the same), main up to "
              "matplotlib; the demo board's sketch: copper_L1 / copper_L5 as before; must fail: no file (every place "
              "named), no pads, no library name, part not on the board, no board file, no sketch file"
              % (cases, TOL, n_pic))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
