"""Copper trial, step 4: per trial zone on the filled board copy (KiCad's python, through core.heavy):
asked / filled area, filled pieces, the net's vias in the zone outline joined by the fill / total, the net's U1 balls
joined (ball pad -> L1 fan-out tracks -> a via the fill touches), the net's vias in the zone not joined (and the
nearest other-net item), and the passages between two other-net vias 0.65 mm apart inside the outline (the
midpoint at least 0.2 mm from every edge): copper at
their midpoint or not (the zone-to-via clearance check of plan.md item 5).

    D:\\KiCad\\bin\\python.exe conn_l3.py <board> <out.json>     (run through core.heavy: hpy.py <this file> ...)
"""
import json, math, sys

import pcbnew

B, OUT = sys.argv[1], sys.argv[2]
board = pcbnew.LoadBoard(B)
NM = 1e6
L3 = board.GetLayerID("In2.Cu")
F = board.GetLayerID("F.Cu")
NETS = ["VCC_DDR", "VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU"]
u1 = board.FindFootprintByReference("U1")
cx, cy = u1.GetPosition().x / NM, u1.GetPosition().y / NM


def V(x, y):
    return pcbnew.VECTOR2I(int(round(x * NM)), int(round(y * NM)))


def mm(p):
    return (round(p.x / NM, 4), round(p.y / NM, 4))


def in_field(p):
    return abs(p[0] - cx) <= 10.5 and abs(p[1] - cy) <= 10.5


zones = {z.GetZoneName(): z for z in board.Zones()}
vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]


class UF:
    def __init__(self):
        self.p = {}

    def f(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def u(self, a, b):
        self.p[self.f(a)] = self.f(b)


res = {"board": B, "u1": [cx, cy], "nets": {}}
for net in NETS:
    z = zones["cu:%s_L3" % net.lower()]
    fp = z.GetFilledPolysList(L3)
    pieces = fp.OutlineCount()
    ol = z.Outline()
    asked = ol.Area() / NM / NM
    filled = fp.Area() / NM / NM
    nv = [v for v in vias if v.GetNetname() == net and in_field(mm(v.GetPosition()))]
    inside = [v for v in nv if ol.Contains(v.GetPosition())]
    joined, notj = [], []
    for v in inside:
        r = v.GetWidth(F) // 2
        hit = fp.Contains(v.GetPosition()) or fp.Collide(v.GetPosition(), r)
        (joined if hit else notj).append(v)
    # what lies nearest a via not joined (other-net vias and tracks on L3, within 1 mm)
    notj_rec = []
    for v in notj:
        p = mm(v.GetPosition())
        near = []
        for o in vias:
            if o.GetNetname() != net:
                d = math.dist(p, mm(o.GetPosition()))
                if d < 1.0:
                    near.append((round(d, 3), "via " + o.GetNetname(), mm(o.GetPosition())))
        near.sort()
        notj_rec.append({"pos": p, "near": near[:4]})
    # L1 connectivity: pads of U1 on the net, F.Cu tracks of the net, the net's vias
    uf = UF()
    pads = [pd for pd in u1.Pads() if pd.GetNetname() == net]
    ftr = [t for t in tracks if t.GetNetname() == net and t.GetLayer() == F]
    allv = [v for v in vias if v.GetNetname() == net]
    for t in ftr:
        uf.u(("t", t.m_Uuid.AsString()), ("t", t.m_Uuid.AsString()))
        for e in (t.GetStart(), t.GetEnd()):
            for pd in pads:
                if pd.HitTest(e):
                    uf.u(("t", t.m_Uuid.AsString()), ("p", pd.GetNumber()))
            for v in allv:
                if math.dist(mm(e), mm(v.GetPosition())) <= v.GetWidth(F) / 2 / NM + 1e-6:
                    uf.u(("t", t.m_Uuid.AsString()), ("v", mm(v.GetPosition())))
            for t2 in ftr:
                if t2 is not t and t2.HitTest(e):
                    uf.u(("t", t.m_Uuid.AsString()), ("t", t2.m_Uuid.AsString()))
    for pd in pads:                                   # a via on the pad itself
        for v in allv:
            if pd.HitTest(v.GetPosition()):
                uf.u(("p", pd.GetNumber()), ("v", mm(v.GetPosition())))
    roots_joined = {uf.f(("v", mm(v.GetPosition()))) for v in joined}
    balls_j = sorted(pd.GetNumber() for pd in pads if uf.f(("p", pd.GetNumber())) in roots_joined)
    balls_n = sorted(pd.GetNumber() for pd in pads if uf.f(("p", pd.GetNumber())) not in roots_joined)
    # passages between two other-net vias 0.65 apart (orthogonal) inside the outline
    fv = [o for o in vias if o.GetNetname() != net and ol.Contains(o.GetPosition())]
    pos = {mm(o.GetPosition()): o for o in fv}
    pas_cu, pas_none = 0, []
    for p in pos:
        for dx, dy in ((0.65, 0), (0, 0.65)):
            qd = (round(p[0] + dx, 4), round(p[1] + dy, 4))
            if qd in pos:
                mx, my = (p[0] + qd[0]) / 2, (p[1] + qd[1]) / 2
                mid = V(mx, my)
                if not all(ol.Contains(V(mx + ex, my + ey)) for ex, ey in ((0.2, 0), (-0.2, 0), (0, 0.2), (0, -0.2))):
                    continue                          # the passage must lie wholly inside the outline (0.2 around)
                if fp.Contains(mid):
                    pas_cu += 1
                else:
                    pas_none.append([p, qd, pos[p].GetNetname(), pos[qd].GetNetname()])
    res["nets"][net] = {"zone": z.GetZoneName(), "asked_mm2": round(asked, 4), "filled_mm2": round(filled, 4),
                        "pieces": pieces, "min_width": z.GetMinThickness() / NM, "clearance": z.GetLocalClearance(),
                        "vias_in_field": len(nv), "vias_inside": len(inside), "vias_joined": len(joined),
                        "vias_not_joined": notj_rec, "balls": len(pads), "balls_joined": balls_j,
                        "balls_not_joined": balls_n,
                        "passages_065": {"with_copper": pas_cu, "without": len(pas_none), "list_without": pas_none}}
    print(net, "asked %.2f filled %.2f pieces %d | vias %d/%d (in field %d) | balls %d/%d %s | 0.65 passages cu %d none %d" % (
        asked, filled, pieces, len(joined), len(inside), len(nv), len(balls_j), len(pads), balls_n, pas_cu, len(pas_none)),
        flush=True)
json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1, default=str)
