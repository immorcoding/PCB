"""Regression benchmark for the board values of views/ (pictures are qualitative, PROC-14: only what the board's data
decides is checked, by a pixel or a number).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.views.check

A 20 x 15 mm two-layer board in a temp board folder whose origin is (90, 95) and whose ground net is VSS: R1 (0402)
at local (10, 7.5), pad 1 on S1 with a track to a via at local (6, 7.5), pad 2 on VSS.
  layer_view   window 0 0 20 15 at 20 px/mm: the via is drawn at pixel (120, 150), i.e. in the folder's local
               coordinates (with the old built-in 100, 100 it would lie outside the picture)
  pcb_view     [pcb_view] colours [["^S1$", green]]: pad 1 green; pad 2 on the ground net dark grey (70, 70, 70 drawn at
               alpha 200: about 110; another net would be about 145)
  copper_view  runs with the folder's [copper_view] and [power] ground, writes L1.png
  place_view   dump: R1 at local (10, 7.5)
(sketch_view and place_view draw need matplotlib, which KiCad's python lacks: not run here.)
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import json, os, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm, ToMM
from PIL import Image

from Tools.KiCadDesignTools.core import heavy

LIB = r"D:\KiCad\share\kicad\footprints"
OX, OY = 90.0, 95.0
V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))
BOARD_TOML = '''[board]
name = "bench"
origin = [90.0, 95.0]

[layers]
roles = ["signal", "signal"]

[power]
ground = "VSS"

[pcb_view]
colours = [["^S1$", [0, 200, 0]]]

[copper_view]
layers = ["L1"]
'''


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
    for p in f.Pads():
        p.SetNet(net("S1" if p.GetNumber() == "1" else "VSS"))
    pad1 = next(p.GetPosition() for p in f.Pads() if p.GetNumber() == "1")
    t = pcbnew.PCB_TRACK(b); t.SetStart(pad1); t.SetEnd(V(6, 7.5)); t.SetWidth(mm(0.2)); t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net("S1")); b.Add(t)
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(6, 7.5)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(net("S1")); b.Add(v)
    pcbnew.SaveBoard(path, b)


def run(*args):
    r = heavy.kicad_py(*args)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="views_")
    fails = []
    F = fails.append
    try:
        d = os.path.join(tmp, "board")
        os.makedirs(d)
        open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD_TOML)
        path = os.path.join(d, "bench.kicad_pcb")
        build(path)
        b = pcbnew.LoadBoard(path)
        pads = {p.GetNumber(): (ToMM(p.GetPosition().x), ToMM(p.GetPosition().y)) for f in b.GetFootprints() for p in f.Pads()}

        png = os.path.join(tmp, "layer.png")
        rc, out = run("Tools.KiCadDesignTools.views.layer_view", path, png, "F.Cu", "0", "0", "20", "15", "20")
        px = Image.open(png).convert("RGB").getpixel((120, 150)) if rc == 0 and os.path.isfile(png) else None
        if px is None or max(px) > 60:
            F("layer_view: exit %d, pixel at the via (120, 150) %r, expected dark\n%s" % (rc, px, out))

        png = os.path.join(tmp, "pcb.png")
        rc, out = run("Tools.KiCadDesignTools.views.pcb_view", path, png)
        if rc != 0 or not os.path.isfile(png):
            F("pcb_view: exit %d\n%s" % (rc, out))
        else:
            im = Image.open(png).convert("RGB")
            bb = b.GetBoardEdgesBoundingBox()
            x0, y0 = ToMM(bb.GetLeft()) - 2, ToMM(bb.GetTop()) - 2
            at = lambda x, y: im.getpixel((int((x - x0) * 36), int((y - y0) * 36)))
            p1 = at(pads["1"][0] - 0.2, pads["1"][1] + 0.22)        # beside the track and the reference text
            p2 = at(pads["2"][0] + 0.2, pads["2"][1] + 0.22)
            if not (p1[1] > p1[0] + 60 and p1[1] > p1[2] + 60):
                F("pcb_view: pad 1 (S1, [pcb_view] colours green) drawn %r" % (p1,))
            if max(p2) > 125 or max(p2) - min(p2) > 15:            # (70, 70, 70) at alpha 200 over the courtyard; another net: about (140, 148, 155)
                F("pcb_view: pad 2 (the ground net VSS) drawn %r, expected the dark grey of the ground net (about 110)" % (p2,))

        outd = os.path.join(tmp, "copper")
        os.makedirs(outd)
        rc, out = run("Tools.KiCadDesignTools.views.copper_view", d, path, outd)
        if rc != 0 or not os.path.isfile(os.path.join(outd, "L1.png")):
            F("copper_view: exit %d, L1.png %s\n%s" % (rc, os.path.isfile(os.path.join(outd, "L1.png")), out))

        rc, out = run("Tools.KiCadDesignTools.views.place_view", d, "dump", path)
        js = os.path.join(d, "out", "layout", "place_view.json")
        r1 = next((p for p in json.load(open(js))["parts"] if p["ref"] == "R1"), None) if rc == 0 and os.path.isfile(js) else None
        if not r1 or [round(v, 3) for v in r1["pos"]] != [10.0, 7.5]:
            F("place_view dump: exit %d, R1 %r, expected at (10, 7.5)\n%s" % (rc, r1 and r1["pos"], out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL views: " + "\n".join(fails))
        return 1
    print("OK views: layer_view in the folder's origin, pcb_view colours and ground net from board.toml, copper_view runs "
          "on the folder's values, place_view dump in local coordinates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
