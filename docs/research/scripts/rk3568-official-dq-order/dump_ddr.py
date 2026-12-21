"""Dump the DDR data copper of a board (Allegro .brd through KiCad's importer, in memory, nothing saved; or .kicad_pcb).

Writes: the BGA footprints (>= 60 pads: the SoC and the memories) with every pad (number, position, net, size,
copper layers), and every track, arc (as two chords through its mid point) and via of the nets whose name looks like
a DDR data net (contains DQ, DM or DBI), whole board. Raw board mm (KiCad y down, seen from the top).
Usage: <kicad python> -I dump_ddr.py <board> <out.json>"""
import json
import re
import sys

import pcbnew

src, out = sys.argv[1], sys.argv[2]
if src.lower().endswith(".brd"):
    b = pcbnew.PCB_IO_MGR.Load(pcbnew.PCB_IO_MGR.ALLEGRO, src)
else:
    b = pcbnew.LoadBoard(src)
MM = 1e-6
lname = lambda l: b.GetLayerName(l)
DATA = re.compile(r"(DQ|DM|DBI)", re.I)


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


fps = []
for f in b.GetFootprints():
    if len(f.Pads()) < 60:
        continue
    fps.append({"ref": f.GetReference(), "value": f.GetValue(), "fpid": str(f.GetFPID().GetLibItemName()),
                "layer": lname(f.GetLayer()), "at": xy(f.GetPosition()), "rot": round(f.GetOrientationDegrees(), 2),
                "pads": [{"n": p.GetNumber(), "at": xy(p.GetPosition()), "net": p.GetNetname(), "size": psize(p),
                          "layers": [lname(l) for l in p.GetLayerSet().CuStack()]} for p in f.Pads()]})
vias, tracks, arcs = [], [], 0
for t in b.GetTracks():
    net = t.GetNetname()
    if not DATA.search(net or ""):
        continue
    if t.Type() == pcbnew.PCB_VIA_T:
        try:
            w = t.GetWidth(pcbnew.F_Cu) * MM
        except TypeError:
            w = t.GetWidth() * MM
        vias.append({"at": xy(t.GetPosition()), "net": net, "drill": round(t.GetDrillValue() * MM, 4), "w": round(w, 4),
                     "layers": [lname(t.TopLayer()), lname(t.BottomLayer())]})
    elif t.Type() == pcbnew.PCB_ARC_T:
        arcs += 1
        m = xy(t.GetMid())
        for s, e in ((xy(t.GetStart()), m), (m, xy(t.GetEnd()))):
            tracks.append({"s": s, "e": e, "w": round(t.GetWidth() * MM, 4), "layer": lname(t.GetLayer()), "net": net, "arc": 1})
    else:
        tracks.append({"s": xy(t.GetStart()), "e": xy(t.GetEnd()), "w": round(t.GetWidth() * MM, 4),
                       "layer": lname(t.GetLayer()), "net": net})
res = {"file": src, "layers": [lname(l) for l in b.GetEnabledLayers().CuStack()], "footprints": fps, "vias": vias,
       "tracks": tracks, "arcs": arcs}
json.dump(res, open(out, "w", encoding="utf-8"))
print("ok", [(f["ref"], len(f["pads"]), f["layer"], f["rot"]) for f in fps], "vias", len(vias), "tracks", len(tracks),
      "arcs", arcs, "layers", res["layers"])
