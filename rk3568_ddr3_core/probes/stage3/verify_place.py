"""Stage 3 (issue 98) read-only check of the placed board (LAY-7: positions read from the board file, not computed by
orientation): U1/U2/U3 positions and rotations, corner balls of each part, ball-field gaps, rule areas, Edge.Cuts.
    D:\KiCad\bin\python.exe rk3568_ddr3_core/probes/stage3/verify_place.py rk3568_ddr3_core/rk3568_ddr3_core.kicad_pcb
Prints local mm (board-file mm - [board] origin 100, 100) and block mm (local - [core] origin 26.475, 26.475)."""
import sys
import pcbnew
from pcbnew import ToMM

OX = OY = 100.0
CX = CY = 26.475
b = pcbnew.LoadBoard(sys.argv[1])
loc = lambda p: (ToMM(p.x) - OX, ToMM(p.y) - OY)
blk = lambda q: (round(q[0] - CX, 4), round(q[1] - CY, 4))
fps = {f.GetReference(): f for f in b.GetFootprints()}
field = {}
for r in ("U1", "U2", "U3"):
    f = fps[r]
    q = loc(f.GetPosition())
    print("%s %s layer %s rot %.1f local (%.4f, %.4f) block %s" % (r, f.GetFPIDAsString(), b.GetLayerName(f.GetLayer()),
          f.GetOrientationDegrees(), q[0], q[1], blk(q)))
    pads = {p.GetNumber(): blk(loc(p.GetPosition())) for p in f.Pads()}
    names = ("A1", "A28", "AH1", "AH28") if r == "U1" else ("A1", "A9", "J3", "T1", "T9")
    print("   " + "  ".join("%s %s" % (n, pads[n]) for n in names))
    xs = [v[0] for v in pads.values()]; ys = [v[1] for v in pads.values()]
    field[r] = (min(xs), min(ys), max(xs), max(ys))
    print("   ball-centre box", tuple(round(v, 4) for v in field[r]))
print("gap U1-U2 (x):", round(field["U1"][0] - field["U2"][2], 4), " gap U1-U3 (y):", round(field["U1"][1] - field["U3"][3], 4))
for z in b.Zones():
    if z.GetIsRuleArea():
        bb = z.GetBoundingBox()
        print("rule area %-10s block x %.4f .. %.4f, y %.4f .. %.4f" % (z.GetZoneName(), ToMM(bb.GetLeft()) - OX - CX,
              ToMM(bb.GetRight()) - OX - CX, ToMM(bb.GetTop()) - OY - CY, ToMM(bb.GetBottom()) - OY - CY))
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
print("Edge.Cuts items:", len(edges), [d.GetShapeStr() for d in edges])
for d in edges:
    print("   %s %s -> %s len %.4f" % (d.GetShapeStr(), loc(d.GetStart()), loc(d.GetEnd()), ToMM(d.GetLength())))
poly = pcbnew.SHAPE_POLY_SET()
ok = b.GetBoardPolygonOutlines(poly, False)
print("board outline polygon ok:", ok, "outlines", poly.OutlineCount())
if poly.OutlineCount():
    o = poly.Outline(0)
    print("   points", [loc(o.CPoint(i)) for i in range(o.PointCount())])
