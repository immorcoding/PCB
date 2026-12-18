"""Copper trial: the filled L3 copper along the line between two other-net vias 0.65 mm apart (a few samples of
conn_l3.json's passages, with and without copper): the copper interval, the vias' sizes and their pads on In2.Cu.
KiCad's python through core.heavy: hpy.py <this file> <board> <conn_l3.json>"""
import json, sys
import pcbnew
board = pcbnew.LoadBoard(sys.argv[1])
R = json.load(open(sys.argv[2]))
L3 = board.GetLayerID("In2.Cu")
NM = 1e6
zones = {z.GetZoneName(): z for z in board.Zones()}
vias = {(round(v.GetPosition().x / NM, 4), round(v.GetPosition().y / NM, 4)): v for v in board.GetTracks() if v.GetClass() == "PCB_VIA"}
V = lambda x, y: pcbnew.VECTOR2I(int(round(x * NM)), int(round(y * NM)))
samples = []
for net, d in R["nets"].items():
    for p, q, a, b in d["passages_065"]["list_without"]:
        samples.append((net, p, q, "without"))
# with copper: rebuild a few from the board: pairs of other-net vias 0.65 apart inside VCC_DDR's outline, first 4
z = zones["cu:vcc_ddr_L3"]
ol = z.Outline()
fv = sorted(k for k, v in vias.items() if v.GetNetname() != "VCC_DDR" and ol.Contains(V(*k)))
n = 0
for p in fv:
    qd = (round(p[0] + 0.65, 4), p[1])
    if qd in vias and n < 4:
        samples.append(("VCC_DDR", list(p), list(qd), "sample"))
        n += 1
for net, p, q, kind in samples:
    fp = zones["cu:%s_L3" % net.lower()].GetFilledPolysList(L3)
    horiz = abs(p[1] - q[1]) < 1e-6
    steps = int(round(0.65 / 0.001))
    on = []
    for k in range(steps + 1):
        t = k / steps
        x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
        if fp.Contains(V(x, y)):
            on.append(round(t * 0.65, 3))
    va, vb = vias[tuple(p)], vias[tuple(q)]
    print(net, kind, p, q, va.GetNetname(), vb.GetNetname(), "sizes", va.GetWidth(L3) / NM, vb.GetWidth(L3) / NM,
          "flash L3", va.FlashLayer(L3), vb.FlashLayer(L3),
          "copper from %s to %s mm (%.3f wide)" % (on[0], on[-1], on[-1] - on[0]) if on else "no copper on the line")
