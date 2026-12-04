"""Regression benchmark for the core block and its origin (issue 71, decision #60): a board folder's core/ holds data
in the block's coordinates, board.toml [core] origin places it, and the steps that read it (placement, fan-out,
routing, length rules) give the same block wherever it stands: only translated.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.core_block.check [--store]

Fixture block_bga5x5_mem_east/: board.toml ([core] origin = [12, 15], the route group core/routes_mem.py), the
board's own place.toml (outline 30 x 30, R1 at (3, 3)) and length_groups.json (empty); core/: place.toml (U1 a 5 x 5
BGA of pitch 0.65 at (0, 0), its rule area BGA_MCU body 4.2 + 0.5 a side; U2, three pads in a column at y -0.8 / 0 /
0.8, east of U1 with gap_from = "balls", gap 4.0; C1 on the back at (0, 4) rot 90), fan.toml with the assignment by
hand (fan_assign.json, the 5 x 5 array of tests/fanout_geom) and its geometry (fan_geom.json / .txt, `--store`
writes them from board A), routes_mem.py (B5, C5, D5 to U2's pads, starting with the fan-out's leads; block
coordinates, no BOARD) and length_groups.json (S8 and S13 within +-1 of S10). The bench builds the board file (every
part at the origin, the nets of tests/fanout_geom's array) and the profile-C rule files in a temp folder, twice:
board A with the fixture's origin, board B with [core] origin = [16.5, 11.25]; on each, one after the other: place,
bga_dump, the geometry step (into a scratch folder), fanout.draw --check, busroute.build of core/routes_mem.py
(--write-board), len_rules. Expected, by hand (board-file mm, [board] origin (100, 100)):

  A  board A: U1 at (112, 115) rot 0; U2 at x 112 + 1.3 + 4.0 - 0 = 117.3, y 115 (U1's outermost ball centres at
     +-1.3, U2's at x 0); C1 at (112, 119) on the back, rot 90; R1 at (103, 103); the rule area BGA_MCU local (9.4,
     12.4) .. (14.6, 17.6); the geometry from A's board the same bytes as core/fan_geom.json (its centre (0, 0), the
     block's); draw --check exit 0, 33 segments and 7 vias; the reader: C5's track end (14.9, 15.0) in local board
     mm, (2.9, 0.0) in the block's frame (a Board read with the block origin, as a routes file of core/ reads it);
     issue 156: core/fan.toml copied to out/trial/ (outside core/) and drawn from there gives the same bytes as
     core/fan_geom.json (U1 is a part of the block: its centre (0, 0)), and the reader puts C5's end at (14.9, 15.0);
     busroute exit 0, the three nets connected; len_rules exit 0 with the rule mem_window
  B  board B: the same, every item of the block (footprints, pads, tracks, vias, the rule area) at A's position +
     (4.5, -3.75) to the nanometre, R1 and the outline where they are on A; the geometry from B's board the same
     bytes; the same lengths per net (busroute) and the same generated block of length rules
  must fail (core.config, the place command): [core] rotation = 90, mirror = true, origin = [12, 15, 90] (translation
     only: place exit 2); core/ without [core] (place exit 2); [core] without core/; a part in both place.toml and
     core/place.toml; core/place.toml with [outline]; fan.toml both in the board folder and in core/; a length group
     of the same rule in both
  driver: the route step draws the block's fan-out and checks it (dry run); `build init --from` copies core/ byte for
     byte (dry run: no file of core/ renamed or its text edited, the board's own files are)

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. A few KiCad runs through core.heavy, one at a time, two
DRCs per board (busroute, len_rules): about a minute.
"""
import contextlib, io, json, os, re, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.planning.fanout import draw, geometry, read
from Tools.KiCadDesignTools.routing.busroute.board import Board
from Tools.KiCadDesignTools.rules import len_rules
from Tools.KiCadDesignTools.tests.fanout_geom.check import MAP, ball, hand_assignment, rule_files

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "block_bga5x5_mem_east")
OA, OB = (12.0, 15.0), (16.5, 11.25)
BO = (100.0, 100.0)
U2_PADS = (("1", "S8", -0.8), ("2", "S10", 0.0), ("3", "S13", 0.8))


def build_board(path):
    """The board file: U1 (the 5 x 5 array, MAP's nets), U2 (three pads), C1 and R1 (two pads, no net), every part at
    the origin (place moves them), six layers, no outline (place draws it)."""
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    nets = {}

    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n)
            b.Add(nets[n])
        return nets[n]

    def part(ref, pads):
        f = pcbnew.FOOTPRINT(b)
        f.SetReference(ref)
        f.Reference().SetLayer(pcbnew.F_Fab)       # no silkscreen over the pads (DRC's silk_over_copper)
        f.Value().SetLayer(pcbnew.F_Fab)
        b.Add(f)
        f.SetPosition(VECTOR2I(0, 0))
        for num, (x, y), d, n in pads:
            p = pcbnew.PAD(f)
            p.SetNumber(num)
            p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
            p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, VECTOR2I(mm(d), mm(d)))
            p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)
            p.SetLayerSet(ls)
            p.SetPosition(VECTOR2I(mm(x), mm(y)))
            f.Add(p)
            if n:
                p.SetNet(net(n))
    grid = [l.split() for l in MAP.strip().splitlines()]
    part("U1", [("%s%d" % (grid[r][0], c + 1), ball(c, r), 0.3, grid[r][c + 1]) for r in range(5) for c in range(5)])
    part("U2", [(num, (0.0, y), 0.4, n) for num, n, y in U2_PADS])
    part("C1", [("1", (-0.5, 0.0), 0.5, None), ("2", (0.5, 0.0), 0.5, None)])
    part("R1", [("1", (-0.5, 0.0), 0.5, None), ("2", (0.5, 0.0), 0.5, None)])
    pcbnew.SaveBoard(path, b)


def board_folder(tmp, name, origin=None, edit=None):
    """A copy of the fixture with [core] origin set, `edit` {file: (old, new)} applied, its board and rule files."""
    d = os.path.join(tmp, name)
    shutil.copytree(FIX, d)
    if origin is not None:
        edit = dict(edit or {}, **{"board.toml": ("origin = [12.0, 15.0]", "origin = [%r, %r]" % origin)})
    for f, (old, new) in (edit or {}).items():
        p = os.path.join(d, f)
        text = open(p, encoding="utf-8").read() if os.path.isfile(p) else ""
        if old and old not in text:
            raise AssertionError("%s has no %r" % (f, old))
        open(p, "w", encoding="utf-8").write(text.replace(old, new) if old else text + new)
    build_board(os.path.join(d, "bench.kicad_pcb"))
    try:
        cfg = rule_files(d)
    except config.ConfigError:              # the must-fail folders: their rule files are not needed
        return d
    # len_rules' generated block last in the rule file (tests/fanout_geom's file has the exception after it)
    dru = open(cfg.dru, encoding="utf-8").read()
    i = len_rules.begin_index(dru)
    j = dru.index(len_rules.END, i) + len(len_rules.END)
    open(cfg.dru, "w", encoding="utf-8", newline="\n").write(dru[:i] + dru[j:].lstrip("\n") + "\n" + dru[i:j] + "\n")
    return d


def run(*args):
    r = heavy.kicad_py(*args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + (r.stderr or "")


def snapshot(pcb):
    """Every item of the board in board-file nm: footprints, pads, tracks, arcs, vias, rule areas, the outline."""
    b = pcbnew.LoadBoard(pcb)
    xy = lambda v: (v.x, v.y)
    S = {"fp": {}, "pads": {}, "tracks": [], "vias": [], "areas": {}, "edge": []}
    for f in b.GetFootprints():
        S["fp"][f.GetReference()] = (xy(f.GetPosition()), round(f.GetOrientationDegrees(), 3) % 360, f.GetLayer())
        for p in f.Pads():
            S["pads"][(f.GetReference(), p.GetNumber())] = xy(p.GetPosition())
    for t in b.GetTracks():
        c = t.GetClass()
        if c == "PCB_VIA":
            S["vias"].append((t.GetNetname(), xy(t.GetPosition()), t.GetWidth(pcbnew.F_Cu), t.GetDrill()))
        elif c == "PCB_ARC":
            S["tracks"].append((t.GetNetname(), t.GetLayer(), xy(t.GetStart()), xy(t.GetMid()), xy(t.GetEnd()), t.GetWidth()))
        else:
            S["tracks"].append((t.GetNetname(), t.GetLayer(), xy(t.GetStart()), xy(t.GetEnd()), t.GetWidth()))
    for z in b.Zones():
        if z.GetIsRuleArea():
            o = z.Outline().Outline(0)
            S["areas"][z.GetZoneName()] = [xy(o.CPoint(i)) for i in range(o.PointCount())]
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            S["edge"].append((d.GetShape(), xy(d.GetStart()), xy(d.GetEnd())))
    S["tracks"].sort(); S["vias"].sort(); S["edge"].sort()
    return S


def moved(S, dx, dy, keep=("R1",)):
    """The snapshot with every item of the block moved by (dx, dy) nm (the board's own parts and outline kept)."""
    m = lambda p: (p[0] + dx, p[1] + dy)
    shift = lambda t: tuple(m(v) if isinstance(v, tuple) and len(v) == 2 and all(isinstance(c, int) for c in v) else v for v in t)
    return {"fp": {r: (v if r in keep else (m(v[0]),) + v[1:]) for r, v in S["fp"].items()},
            "pads": {k: (v if k[0] in keep else m(v)) for k, v in S["pads"].items()},
            "tracks": sorted(shift(t) for t in S["tracks"]), "vias": sorted(shift(v) for v in S["vias"]),
            "areas": {n: [m(p) for p in pts] for n, pts in S["areas"].items()}, "edge": S["edge"]}


def nm(x, y):
    return (mm(x), mm(y))


def build(d, scratch, bad, tag):
    """The steps on board folder d, one after the other -> (snapshot, geometry bytes, lengths, length block, said)."""
    def expect(what, got, want):
        if got != want:
            bad.append("%s %s: %r, expected %r" % (tag, what, got, want))
    pcb = os.path.join(d, "bench.kicad_pcb")
    rc, out = run("Tools.KiCadDesignTools.placement.place", d)
    expect("place", (rc, "MEM_E at" in out), (0, True))
    if rc:
        bad.append("%s place said: %s" % (tag, out.strip()[-400:]))
    rc, out = run("Tools.KiCadDesignTools.planning.bga_dump", d)
    expect("bga_dump", rc, 0)
    code, prod, _ = geometry.run(d, out=scratch, quiet=True)
    expect("geometry exit", code, 0)
    geom = open(os.path.join(scratch, "fan_geom.json"), "rb").read()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = draw.main([d, "--check", os.path.join(scratch, "check")])
    expect("draw --check", (rc, "33 segments, 7 vias written" in buf.getvalue()), (0, True))
    if rc:
        bad.append("%s draw said: %s" % (tag, buf.getvalue().strip()[-400:]))
    rc, out = run("Tools.KiCadDesignTools.routing.busroute.build", os.path.join(d, "core", "routes_mem.py"), "--write-board",
                  "--no-refill", "--no-pictures", "--out", os.path.join(d, "out", "mem"))
    expect("busroute", rc, 0)
    if rc:
        bad.append("%s busroute said: %s" % (tag, out.strip()[-600:]))
    m = json.load(open(os.path.join(d, "out", "mem", "metrics.json"), encoding="utf-8")) if os.path.isfile(
        os.path.join(d, "out", "mem", "metrics.json")) else {}
    lens = {n: (v.get("length"), (m["length"].get("drc") or {}).get(n)) for n, v in (m.get("length", {}).get("nets") or {}).items()}
    rc, out = run("Tools.KiCadDesignTools.rules.len_rules", pcb)
    expect("len_rules", (rc, "mem_window" in out), (0, True))
    if rc:
        bad.append("%s len_rules said: %s" % (tag, out.strip()[-400:]))
    dru = open(os.path.join(d, "bench.kicad_dru"), encoding="utf-8").read()
    i = dru.find(len_rules.BEGIN)
    block = dru[i:dru.find(len_rules.END, i)] if i >= 0 else None
    return snapshot(pcb), geom, lens, block, m


def must_fail(tmp, bad):
    """The data the core block refuses: (name, edit, what raises, pattern)."""
    cases = [
        ("rotation", {"board.toml": ("origin = [12.0, 15.0]", "origin = [12.0, 15.0]\nrotation = 90")}, "load", r"translation only"),
        ("mirror", {"board.toml": ("origin = [12.0, 15.0]", "origin = [12.0, 15.0]\nmirror = true")}, "load", r"translation only"),
        ("origin with an angle", {"board.toml": ("origin = [12.0, 15.0]", "origin = [12.0, 15.0, 90]")}, "load", r"translation only"),
        ("core/ without [core]", {"board.toml": ("[core]\norigin = [12.0, 15.0]", "")}, "core", r"no \[core\] origin"),
        ("a part in both", {"place.toml": ("R1 = [3.0, 3.0, 0]", "R1 = [3.0, 3.0, 0]\nU1 = [5.0, 5.0, 0]")}, "placement", r"U1 in both"),
        ("[outline] in the block", {os.path.join("core", "place.toml"): ("", "\n[outline]\nwidth = 5.0\n")}, "placement", r"\[outline\].*board's own"),
        ("fan.toml in both", {"fan.toml": ("", "[bga.U1]\n")}, "fan", r"fan\.toml is both"),
        ("a length group in both", {"length_groups.json": ('"groups": []', '"groups": [{"rule": "mem_window", "members": "A.NetName == \'S8\'", "ref": ["S10"]}]')},
         "lengths", r"mem_window in both"),
    ]
    for name, edit, what, pat in cases:
        d = board_folder(tmp, "fail_" + re.sub(r"\W+", "_", name), edit=edit)
        try:
            cfg = config.load(d)
            {"load": lambda: None, "core": lambda: cfg.core, "placement": cfg.placement, "fan": lambda: cfg.data_path("fan.toml"),
             "lengths": cfg.length_groups}[what]()
            bad.append("must fail, %s: no error" % name)
        except config.ConfigError as e:
            if not re.search(pat, str(e)):
                bad.append("must fail, %s: %s (not /%s/)" % (name, e, pat))
        if name in ("rotation", "core/ without [core]"):
            rc, out = run("Tools.KiCadDesignTools.placement.place", d)
            if rc != 2 or not re.search(pat, out):
                bad.append("must fail, %s: place exit %s: %s" % (name, rc, out.strip()[-300:]))
    d = os.path.join(tmp, "fail_no_core_folder")
    shutil.copytree(FIX, d, ignore=shutil.ignore_patterns("core"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(
        open(os.path.join(FIX, "board.toml"), encoding="utf-8").read().split("[[route.group]]")[0])
    try:
        config.load(d).core
        bad.append("must fail, [core] without core/: no error")
    except config.ConfigError as e:
        if "no folder core/" not in str(e):
            bad.append("must fail, [core] without core/: %s" % e)
    return len(cases) + 1


def driver(d, tmp, bad):
    """The route step (dry run) draws and checks the block's fan-out; init --from copies core/ byte for byte (dry run)."""
    from Tools.KiCadDesignTools import build
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        B = build.Build(config.load(d), os.path.join(tmp, "out"), dry=True)
        B.fanout_draw(os.path.join(tmp, "out"), "x.kicad_pcb")
        B.fanout_check(os.path.join(tmp, "out"), "x.kicad_pcb")
    said = buf.getvalue()
    if "planning.fanout.draw" not in said or "planning.fanout.check" not in said:
        bad.append("driver: the route step does not draw / check the block's fan-out:\n%s" % said[-600:])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = build.init("core_block_init_dry", src=FIX, parent=os.path.join(paths.REPO, "out", "regress"), dry=True)
    lines = [l for l in buf.getvalue().splitlines() if l.startswith("cp ")]
    core = [l for l in lines if "/core/" in l.replace("\\", "/").split(" ")[1]]
    own = [l for l in lines if l not in core]
    n_core = len([n for n in os.listdir(os.path.join(FIX, "core")) if n != "__pycache__"])
    if rc != 0 or len(core) != n_core or any("name replaced" in l for l in core) \
            or not any("name replaced" in l for l in own):
        bad.append("init --from: core/ not copied byte for byte (exit %s):\n%s" % (rc, "\n".join(lines)))


def main(argv):
    store = "--store" in argv
    tmp = tempfile.mkdtemp(prefix="core_block_")
    bad = []
    try:
        if store:                           # the block's committed products: the assignment by hand, its geometry
            with open(os.path.join(FIX, "core", "fan_assign.json"), "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(hand_assignment(), indent=1, sort_keys=True) + "\n")
        da = board_folder(tmp, "a", OA)
        db = board_folder(tmp, "b", OB)
        if store:
            run("Tools.KiCadDesignTools.placement.place", da)
            run("Tools.KiCadDesignTools.planning.bga_dump", da)
            code, _, _ = geometry.run(da, quiet=True)
            for ext in (".json", ".txt"):
                shutil.copyfile(os.path.join(da, "core", "fan_geom" + ext), os.path.join(FIX, "core", "fan_geom" + ext))
            print("stored core/fan_assign.json, core/fan_geom.json / .txt (geometry exit %d): run again without --store" % code)
            return 0
        # the committed product as written (a checkout may have turned its line ends into CRLF)
        committed = open(os.path.join(FIX, "core", "fan_geom.json"), "rb").read().replace(b"\r\n", b"\n")
        SA, GA, LA, KA, MA = build(da, os.path.join(tmp, "geo_a"), bad, "A")
        SB, GB, LB, KB, MB = build(db, os.path.join(tmp, "geo_b"), bad, "B")
        # ---- A by hand
        fa = SA["fp"]
        want = {"U1": (nm(112, 115), 0.0, pcbnew.F_Cu), "U2": (nm(117.3, 115), 0.0, pcbnew.F_Cu),
                "C1": (nm(112, 119), 90.0, pcbnew.B_Cu), "R1": (nm(103, 103), 0.0, pcbnew.F_Cu)}
        for r, w in want.items():
            if fa.get(r) != w:
                bad.append("A %s: %r, by hand %r" % (r, fa.get(r), w))
        ar = SA["areas"].get("BGA_MCU") or []
        box = (min(p[0] for p in ar), min(p[1] for p in ar), max(p[0] for p in ar), max(p[1] for p in ar)) if ar else None
        if box != (mm(109.4), mm(112.4), mm(114.6), mm(117.6)):
            bad.append("A rule area BGA_MCU: %r" % (box,))
        if GA != committed or GB != committed:
            bad.append("geometry from the boards: A %s, B %s the committed core/fan_geom.json" % (
                "is" if GA == committed else "is not", "is" if GB == committed else "is not"))
        if json.loads(committed)["bga"]["U1"]["centre"] != [0.0, 0.0]:
            bad.append("core/fan_geom.json: U1's centre %r, the block's (0, 0) expected" % json.loads(committed)["bga"]["U1"]["centre"])
        # issue 156: a trial fan.toml outside core/ (a copy of the block's in out/trial/) records U1, a part of the
        # block, in the block's coordinates: the same bytes as core/, and the reader puts it where core/'s is
        trial = os.path.join(da, "out", "trial")
        os.makedirs(trial, exist_ok=True)
        shutil.copyfile(os.path.join(da, "core", "fan.toml"), os.path.join(trial, "fan.toml"))
        geometry.run(da, fan=os.path.join(trial, "fan.toml"), assignment=os.path.join(da, "core", "fan_assign.json"), out=trial, quiet=True)
        GT = open(os.path.join(trial, "fan_geom.json"), "rb").read()
        stt = read.load(da, geom=os.path.join(trial, "fan_geom.json")).stub("U1", "C5")
        if GT != committed or stt.pos != (14.9, 15.0):
            bad.append("trial fan.toml outside core/: centre %r (the block's (0, 0) expected), C5's track end %r" % (
                json.loads(GT)["bga"]["U1"]["centre"], stt.pos))
        st = read.load(da).stub("U1", "C5")
        stc = read.load(os.path.join(da, "core"), board=Board(os.path.join(da, "bench.kicad_pcb"), (112.0, 115.0))).stub("U1", "C5")
        if (st.pos, stc.pos) != ((14.9, 15.0), (2.9, 0.0)):
            bad.append("reader: C5's track end %r local, %r in the block's frame" % (st.pos, stc.pos))
        conn = (MA.get("connectivity") or {}).get("pcbnew") or {}
        if sorted(LA) != ["S10", "S13", "S8"] or conn.get("open") != [] or conn.get("fully_connected") != 3:
            bad.append("A busroute: lengths %r, connectivity %r" % (LA, conn))
        # ---- B: A translated
        dx, dy = mm(OB[0] - OA[0]), mm(OB[1] - OA[1])
        MA_ = moved(SA, dx, dy)
        for k in ("fp", "pads", "tracks", "vias", "areas", "edge"):
            if MA_[k] != SB[k]:
                diff = (sorted(set(map(repr, MA_[k].items() if isinstance(MA_[k], dict) else MA_[k])) ^
                               set(map(repr, SB[k].items() if isinstance(SB[k], dict) else SB[k])))[:6])
                bad.append("B %s is not A's moved by (4.5, -3.75): %s" % (k, diff))
        if not SA["tracks"] or not SA["vias"]:
            bad.append("A: no copper (%d tracks, %d vias)" % (len(SA["tracks"]), len(SA["vias"])))
        if LA != LB:
            bad.append("lengths A %r, B %r" % (LA, LB))
        if KA is None or KA != KB:
            bad.append("the generated length rules differ (or are missing):\nA %s\nB %s" % (KA, KB))
        n = must_fail(tmp, bad)
        driver(da, tmp, bad)
        if bad:
            print("FAIL " + "; ".join(bad[:12]))
            return 1
        print("OK core_block: block at (12, 15) and (16.5, 11.25): %d footprints, %d pads, %d tracks, %d vias, rule area "
              "the same moved by (4.5, -3.75) to the nm, R1 and outline kept; fan_geom.json from both boards = the "
              "committed one (centre (0, 0)); lengths %s the same, length rules the same; %d must-fail cases (rotation, "
              "mirror, angle refused: translation only); driver dry runs" % (
                  len(SA["fp"]), len(SA["pads"]), len(SA["tracks"]), len(SA["vias"]),
                  " ".join("%s %.4f (DRC %s)" % (k, v[0], v[1]) for k, v in sorted(LA.items())), n))
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
