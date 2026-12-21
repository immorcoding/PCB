"""Dump for the pair / capacitor study (Allegro .brd through KiCad's importer, in memory, nothing saved).

Writes: footprints with >= 60 pads (SoC, memories) and every 2-pad footprint (pads with shape size and rotation,
courtyard bbox if the import has one), every via, every track (arcs as two chords). Raw board mm, top view.
Usage: <kicad python> -I dump_full.py <board> <out.json>"""
import json
import sys

import pcbnew

src, out = sys.argv[1], sys.argv[2]
b = pcbnew.PCB_IO_MGR.Load(pcbnew.PCB_IO_MGR.ALLEGRO, src) if src.lower().endswith(".brd") else pcbnew.LoadBoard(src)
MM = 1e-6
lname = lambda l: b.GetLayerName(l)
xy = lambda p: [round(p.x * MM, 4), round(p.y * MM, 4)]


def psize(p):
    for args in ((pcbnew.F_Cu,), (pcbnew.B_Cu,), ()):
        try:
            s = p.GetSize(*args)
            return [round(s.x * MM, 4), round(s.y * MM, 4)]
        except Exception:
            pass
    return None


def crt(f):
    for l in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        try:
            s = f.GetCourtyard(l)
            if s.OutlineCount():
                bb = s.BBox()
                return [round(bb.GetLeft() * MM, 4), round(bb.GetTop() * MM, 4), round(bb.GetRight() * MM, 4),
                        round(bb.GetBottom() * MM, 4)]
        except Exception:
            pass
    return None


fps = []
for f in b.GetFootprints():
    n = len(f.Pads())
    if n >= 60 or n == 2:
        fps.append({"ref": f.GetReference(), "value": f.GetValue(), "fpid": str(f.GetFPID().GetLibItemName()),
                    "layer": lname(f.GetLayer()), "at": xy(f.GetPosition()), "rot": round(f.GetOrientationDegrees(), 2),
                    "crt": crt(f) if n == 2 else None,
                    "pads": [{"n": p.GetNumber(), "at": xy(p.GetPosition()), "net": p.GetNetname(), "size": psize(p),
                              "rot": round(p.GetOrientation().AsDegrees(), 2),
                              "layers": [lname(l) for l in p.GetLayerSet().CuStack()]} for p in f.Pads()]})
vias, tracks = [], []
for t in b.GetTracks():
    net = t.GetNetname()
    if t.Type() == pcbnew.PCB_VIA_T:
        try:
            w = t.GetWidth(pcbnew.F_Cu) * MM
        except TypeError:
            w = t.GetWidth() * MM
        vias.append({"at": xy(t.GetPosition()), "net": net, "drill": round(t.GetDrillValue() * MM, 4), "w": round(w, 4),
                     "layers": [lname(t.TopLayer()), lname(t.BottomLayer())]})
    elif t.Type() == pcbnew.PCB_ARC_T:
        m = xy(t.GetMid())
        for s, e in ((xy(t.GetStart()), m), (m, xy(t.GetEnd()))):
            tracks.append({"s": s, "e": e, "w": round(t.GetWidth() * MM, 4), "layer": lname(t.GetLayer()), "net": net})
    else:
        tracks.append({"s": xy(t.GetStart()), "e": xy(t.GetEnd()), "w": round(t.GetWidth() * MM, 4),
                       "layer": lname(t.GetLayer()), "net": net})
json.dump({"file": src, "layers": [lname(l) for l in b.GetEnabledLayers().CuStack()], "footprints": fps, "vias": vias,
           "tracks": tracks}, open(out, "w", encoding="utf-8"))
print("ok fps", len(fps), "2-pad with courtyard", sum(1 for f in fps if f["crt"]), "vias", len(vias), "tracks", len(tracks))
