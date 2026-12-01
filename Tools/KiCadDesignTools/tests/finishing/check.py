"""Regression benchmark for the values of finishing/ that come from the board folder: fiducials (finish.py),
teardrops (teardrops.py), references on the silkscreen (silk_refs.py).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.finishing.check

A 20 x 15 mm two-layer board in a temp board folder (board.toml, place.toml with the outline, silk.toml) with R1 (0402)
at (10, 7.5), a track from its pad 1 to a via at (6, 7.5). The board's values are deliberately not the old built-in
ones:
  fiducials  [finish.fiducials] ref_text = [0.7, 0.1], ref_offset = 1.2: FID1 at (4, 4) has its Fab reference
             0.7 mm high, 0.1 mm stroke, 1.2 mm below its centre; `strip` takes FID1 away again (by the references of
             [finish.fiducials], not by a prefix: a footprint FIDX stays)
  silk_refs  silk.toml [refs] size = [0.9, 0.7, 0.12]: R1's reference 0.9 high, 0.7 wide, 0.12 stroke, on F.Silkscreen
  teardrops  [finish.teardrops] params max_length 0.8, curved_edges true: written into the board file as
             (max_length 0.8) (curved_edges yes), enabled; kicad-cli DRC then builds the teardrop areas (one run)
Must fail: the board file outside a board folder (teardrops alone: exit != 0, "no board folder"); a board.toml
without ref_text (fiducials: exit != 0 naming it).
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import os, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM

from Tools.KiCadDesignTools.core import heavy

LIB = r"D:\KiCad\share\kicad\footprints"
OX, OY = 100.0, 100.0
V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))
BOARD_TOML = '''[board]
name = "bench"
origin = [100.0, 100.0]

[layers]
roles = ["signal", "signal"]

[power]
ground = "GND"

[finish.fiducials]
footprint = "Fiducial:Fiducial_1mm_Mask2mm"
keepout_r = 1.5
edge_min = 2.0
top = { FID1 = [4.0, 4.0] }
%s
[finish.teardrops]
skip_boxes = []
params = { best_length_ratio = 0.5, max_length = 0.8, best_width_ratio = 1, max_width = 2, curved_edges = true, filter_ratio = 0.9, allow_two_segments = true, prefer_zone_connections = true }
'''
REF_TEXT = "ref_text = [0.7, 0.1]\nref_offset = 1.2\n"


def build(path):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    nets = {}
    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
        return nets[n]
    for x0, y0, x1, y1 in ((0, 0, 20, 0), (20, 0, 20, 15), (20, 15, 0, 15), (0, 15, 0, 0)):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); s.SetWidth(mm(0.1)); b.Add(s)
    f = pcbnew.FootprintLoad(os.path.join(LIB, "Resistor_SMD.pretty"), "R_0402_1005Metric")
    f.SetReference("R1"); b.Add(f); f.SetPosition(V(10, 7.5))
    pad1 = None
    for p in f.Pads():
        p.SetNet(net("S" + p.GetNumber()))
        if p.GetNumber() == "1":
            pad1 = p.GetPosition()
    g = pcbnew.FootprintLoad(os.path.join(LIB, "Fiducial.pretty"), "Fiducial_1mm_Mask2mm")
    g.SetReference("FIDX"); b.Add(g); g.SetPosition(V(16, 12))
    t = pcbnew.PCB_TRACK(b); t.SetStart(pad1); t.SetEnd(V(6, 7.5)); t.SetWidth(mm(0.2)); t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net("S1")); b.Add(t)
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(6, 7.5)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(net("S1")); b.Add(v)
    pcbnew.SaveBoard(path, b)


def run(*args):
    r = heavy.kicad_py(*args)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def fp(path, ref):
    return next((f for f in pcbnew.LoadBoard(path).GetFootprints() if f.GetReference() == ref), None)


def main():
    tmp = tempfile.mkdtemp(prefix="finishing_")
    fails = []
    F = fails.append
    try:
        d = os.path.join(tmp, "board")
        os.makedirs(d)
        w = lambda name, text: open(os.path.join(d, name), "w", encoding="utf-8").write(text)
        w("board.toml", BOARD_TOML % REF_TEXT)
        w("place.toml", "[outline]\nwidth = 20.0\nheight = 15.0\ncorner_r = 0.0\n\n[parts]\n")
        w("silk.toml", "[refs]\nsize = [0.9, 0.7, 0.12]\npad_gap = 0.15\nsilk_gap = 0.05\nedge = 0.4\n")
        path = os.path.join(d, "bench.kicad_pcb")
        build(path)
        loose = os.path.join(tmp, "loose.kicad_pcb")
        shutil.copyfile(path, loose)

        rc, out = run("Tools.KiCadDesignTools.finishing.finish", d, "fiducials", path)
        f1 = fp(path, "FID1")
        if rc != 0 or f1 is None:
            F("fiducials: exit %d, FID1 %s\n%s" % (rc, f1, out))
        else:
            r = f1.Reference()
            got = (round(ToMM(r.GetTextSize().y), 3), round(ToMM(r.GetTextThickness()), 3), round(ToMM(r.GetPosition().y) - OY - 4.0, 3))
            if got != (0.7, 0.1, 1.2):
                F("fiducials: FID1's reference (height, stroke, offset) %r, expected (0.7, 0.1, 1.2)" % (got,))
        rc, out = run("Tools.KiCadDesignTools.finishing.finish", d, "strip", path)
        if rc != 0 or fp(path, "FID1") is not None or fp(path, "FIDX") is None:
            F("strip: exit %d, FID1 left %s, FIDX kept %s\n%s" % (rc, fp(path, "FID1") is not None, fp(path, "FIDX") is not None, out))

        rc, out = run("Tools.KiCadDesignTools.finishing.silk_refs", d, path)
        r1 = fp(path, "R1")
        r = r1.Reference() if r1 else None
        got = (round(ToMM(r.GetTextSize().y), 3), round(ToMM(r.GetTextSize().x), 3), round(ToMM(r.GetTextThickness()), 3),
               r.GetLayer() == pcbnew.F_SilkS) if r else None
        if rc != 0 or got != (0.9, 0.7, 0.12, True):
            F("silk_refs: exit %d, R1's reference (height, width, stroke, on F.Silkscreen) %r, expected (0.9, 0.7, 0.12, True)\n%s"
              % (rc, got, out))

        rc, out = run("Tools.KiCadDesignTools.finishing.finish", d, "teardrops", path)
        text = open(path, encoding="utf-8").read()
        if rc != 0 or "(max_length 0.8)" not in text or "(curved_edges yes)" not in text or "(enabled yes)" not in text:
            F("teardrops: exit %d, max_length 0.8 %s, curved_edges yes %s\n%s" % (rc, "(max_length 0.8)" in text, "(curved_edges yes)" in text, out))

        rc, out = run("Tools.KiCadDesignTools.finishing.teardrops", loose)
        if rc == 0 or "no board folder" not in out:
            F("teardrops outside a board folder: exit %d, expected an error naming it\n%s" % (rc, out[-600:]))
        w("board.toml", BOARD_TOML % "")
        rc, out = run("Tools.KiCadDesignTools.finishing.finish", d, "fiducials", path)
        if rc == 0 or "ref_text" not in out:
            F("fiducials without ref_text: exit %d, expected an error naming it\n%s" % (rc, out[-600:]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL finishing: " + "\n".join(fails))
        return 1
    print("OK finishing: fiducial reference text and offset, strip by the fiducials' references, silkscreen reference size, "
          "teardrop params from the board folder; no board folder / no ref_text stop")
    return 0


if __name__ == "__main__":
    sys.exit(main())
