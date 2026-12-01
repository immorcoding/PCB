"""Regression benchmark for copper/pour_islands.py (pour pieces without a via, PWR-6).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.pour_islands.check

A 20 x 10 mm two-layer board in a temp board folder (board.toml: origin 100, 100) with a GND pour on F.Cu, split in
two by a foreign track across it at x = 10: the left piece holds a GND via at (5, 5), the right one only the pad of a
0402 at (15, 5). Expected: "2 pieces, 1 without a via", the right piece listed with its box and the pad in local
coordinates (x from about 10 to 20); with --origin 90 100 the same piece 10 mm further right; the board copied out of
the board folder: board-file coordinates (x from about 110). Prints one line, `OK ...` or `FAIL ...`; exit 0 = pass.
"""
import os, re, shutil, sys, tempfile
import pcbnew
from pcbnew import VECTOR2I, FromMM as mm

from Tools.KiCadDesignTools.core import heavy

LIB = r"D:\KiCad\share\kicad\footprints"
OX, OY = 100.0, 100.0
V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))


def build(path):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(2)
    nets = {}
    def net(n):
        if n not in nets:
            nets[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(nets[n])
        return nets[n]
    for x0, y0, x1, y1 in ((0, 0, 20, 0), (20, 0, 20, 10), (20, 10, 0, 10), (0, 10, 0, 0)):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(V(x0, y0)); s.SetEnd(V(x1, y1)); s.SetWidth(mm(0.1)); b.Add(s)
    z = pcbnew.ZONE(b); z.SetLayer(pcbnew.F_Cu); z.SetNet(net("GND")); z.SetZoneName("cu-whole:L1_GND")
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)     # the via-only piece stays
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((0.5, 0.5), (19.5, 0.5), (19.5, 9.5), (0.5, 9.5)):
        ch.Append(mm(OX + x), mm(OY + y))
    ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    t = pcbnew.PCB_TRACK(b); t.SetStart(V(10, -1)); t.SetEnd(V(10, 11)); t.SetWidth(mm(0.3)); t.SetLayer(pcbnew.F_Cu)
    t.SetNet(net("SIG")); b.Add(t)
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(5, 5)); v.SetWidth(mm(0.6)); v.SetDrill(mm(0.3)); v.SetNet(net("GND")); b.Add(v)
    f = pcbnew.FootprintLoad(os.path.join(LIB, "Resistor_SMD.pretty"), "R_0402_1005Metric")
    f.SetReference("R1"); b.Add(f); f.SetPosition(V(15, 5))
    for p in f.Pads():
        p.SetNet(net("GND" if p.GetNumber() == "1" else "SIG2"))
    pcbnew.SaveBoard(path, b)


def run(*args):
    r = heavy.kicad_py("Tools.KiCadDesignTools.copper.pour_islands", *args)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def main():
    tmp = tempfile.mkdtemp(prefix="pour_islands_")
    fails = []
    try:
        d = os.path.join(tmp, "board")
        os.makedirs(d)
        open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(
            '[board]\nname = "bench"\norigin = [100.0, 100.0]\n\n[layers]\nroles = ["signal", "signal"]\n')
        path = os.path.join(d, "bench.kicad_pcb")
        build(path)
        loose = os.path.join(tmp, "loose.kicad_pcb")
        shutil.copyfile(path, loose)
        for args, x0 in (((path,), 10), ((path, "--origin", "90", "100"), 20), ((loose,), 110)):
            rc, out = run(*args)
            m = re.search(r"cu-whole:L1_GND piece \d+: x\[([-\d.]+),([-\d.]+)\] y\[[-\d.]+,[-\d.]+\] area [\d.]+ mm2  pads: R1\.1\(([-\d.]+), ([-\d.]+)\)", out)
            if rc != 0 or "cu-whole:L1_GND: 2 pieces, 1 without a via" not in out or not m:
                fails.append("%s: exit %d\n%s" % (args[1:] or "board folder", rc, out))
                continue
            if not (x0 <= float(m.group(1)) <= x0 + 1 and x0 + 9 <= float(m.group(2)) <= x0 + 10 and abs(float(m.group(3)) - (x0 + 4.52)) < 0.1):
                fails.append("%s: piece x [%s, %s], pad at %s; expected x from about %d\n%s" % (args[1:] or "board folder", m.group(1), m.group(2), m.group(3), x0, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if fails:
        print("FAIL pour_islands: " + "\n".join(fails))
        return 1
    print("OK pour_islands: 2 pieces, 1 without a via, listed in the board folder's local coordinates, --origin, and board-file "
          "coordinates outside a board folder")
    return 0


if __name__ == "__main__":
    sys.exit(main())
