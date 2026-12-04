"""Dump the copper around the 636-ball SoC of a board (KiCad .kicad_pcb, or Allegro .brd through KiCad's importer,
in memory, nothing saved): the SoC pads, 2-4 pad parts, vias, tracks (arcs as chords, counted), zones (outline with
holes, and filled polygons if any) within the SoC pad bbox + 3 mm. Raw board mm (KiCad y down).
Usage: <kicad python> -I dump.py <board> <out.json>"""
import json, sys
import pcbnew

src, out = sys.argv[1], sys.argv[2]
if src.lower().endswith(".brd"):
    b = pcbnew.PCB_IO_MGR.Load(pcbnew.PCB_IO_MGR.ALLEGRO, src)
else:
    b = pcbnew.LoadBoard(src)
MM = 1e-6
lname = lambda l: b.GetLayerName(l)


def xy(p):
    return [round(p.x * MM, 4), round(p.y * MM, 4)]


def psize(p):
    for args in ((pcbnew.F_Cu,), (pcbnew.B_Cu,), ()):
        try:
            s = p.GetSize(*args)
            return [round(s.x * MM, 4), round(s.y * MM, 4)]
        except Exception:
            pass
    return None


def fpinfo(f):
    return {"ref": f.GetReference(), "value": f.GetValue(), "layer": lname(f.GetLayer()), "at": xy(f.GetPosition()),
            "rot": round(f.GetOrientationDegrees(), 2), "npads": len(f.Pads()),
            "pads": [{"n": p.GetNumber(), "at": xy(p.GetPosition()), "net": p.GetNetname(), "size": psize(p),
                      "rot": round(p.GetOrientation().AsDegrees(), 2),
                      "layers": [lname(l) for l in p.GetLayerSet().CuStack()]} for p in f.Pads()]}


soc = None
for f in b.GetFootprints():
    named = [p for p in f.Pads() if p.GetNumber() and p.GetNumber()[0].isalpha() and p.GetNumber()[-1].isdigit()]
    if len(named) >= 630:
        soc = f
        break
xs = [p.GetPosition().x * MM for p in soc.Pads() if p.GetNumber()]
ys = [p.GetPosition().y * MM for p in soc.Pads() if p.GetNumber()]
R = (min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3)
inreg = lambda q: R[0] <= q[0] <= R[2] and R[1] <= q[1] <= R[3]
parts = [fpinfo(f) for f in b.GetFootprints() if 2 <= len(f.Pads()) <= 4 and inreg(xy(f.GetPosition()))]
vias, tracks, arcs = [], [], 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        q = xy(t.GetPosition())
        if inreg(q):
            try:
                w = t.GetWidth(pcbnew.F_Cu) * MM
            except TypeError:
                w = t.GetWidth() * MM
            vias.append({"at": q, "net": t.GetNetname(), "drill": round(t.GetDrillValue() * MM, 4), "w": round(w, 4),
                         "layers": [lname(t.TopLayer()), lname(t.BottomLayer())]})
    else:
        s, e = xy(t.GetStart()), xy(t.GetEnd())
        if inreg(s) or inreg(e):
            if t.Type() == pcbnew.PCB_ARC_T:
                arcs += 1
            tracks.append({"s": s, "e": e, "w": round(t.GetWidth() * MM, 4), "layer": lname(t.GetLayer()),
                           "net": t.GetNetname()})


def polys(ps):
    res = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        holes = [[xy(ps.Hole(i, h).CPoint(k)) for k in range(ps.Hole(i, h).PointCount())] for h in range(ps.HoleCount(i))]
        res.append({"outline": [xy(o.CPoint(k)) for k in range(o.PointCount())], "holes": holes})
    return res


zones = []
for z in b.Zones():
    ol = z.Outline()
    pts = [xy(ol.Outline(i).CPoint(k)) for i in range(ol.OutlineCount()) for k in range(ol.Outline(i).PointCount())]
    if not pts:
        continue
    zx = [p[0] for p in pts]
    zy = [p[1] for p in pts]
    if zx and (max(zx) < R[0] or min(zx) > R[2] or max(zy) < R[1] or min(zy) > R[3]):
        continue
    layers = [lname(l) for l in z.GetLayerSet().CuStack()]
    fills = {}
    for l in z.GetLayerSet().CuStack():
        try:
            fp = z.GetFilledPolysList(l)
            if fp.OutlineCount():
                fills[lname(l)] = polys(fp)
        except Exception as ex:
            fills[lname(l)] = "err %s" % ex
    zones.append({"net": z.GetNetname(), "layers": layers, "outline": polys(ol), "filled": fills,
                  "is_filled": bool(z.IsFilled()), "keepout": bool(z.GetIsRuleArea()), "name": z.GetZoneName(),
                  "clearance": round(z.GetLocalClearance().value_or(0) * MM, 4) if hasattr(z.GetLocalClearance(), "value_or") else None,
                  "min_width": round(z.GetMinThickness() * MM, 4)})
res = {"file": src, "layers": [lname(l) for l in b.GetEnabledLayers().CuStack()], "soc": fpinfo(soc), "region": R,
       "parts": parts, "vias": vias, "tracks": tracks, "arcs": arcs, "zones": zones}
json.dump(res, open(out, "w", encoding="utf-8"))
print("ok", soc.GetReference(), len(soc.Pads()), lname(soc.GetLayer()), soc.GetOrientationDegrees(), "parts", len(parts),
      "vias", len(vias), "tracks", len(tracks), "arcs", arcs, "zones", len(zones),
      "filled", sum(1 for z in zones if z["filled"]))
