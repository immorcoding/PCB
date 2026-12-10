"""Counts for the stage-4m comparison (A, C, D, EVB1, LP4X; stage4l count2.py, versions changed), BGA-centre frame. python -I scripts/count2.py > counts_raw.json"""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from clib2 import *

TOL = 0.01


def pt_seg(p, a, b):
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = ux * ux + uy * uy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / L))
    return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)


class UF:
    def __init__(s):
        s.p = {}

    def f(s, x):
        s.p.setdefault(x, x)
        while s.p[x] != x:
            s.p[x] = s.p[s.p[x]]
            x = s.p[x]
        return x

    def u(s, a, b):
        s.p[s.f(a)] = s.f(b)


def graph(d, region=11.5):
    """union-find over copper items near the field: ('t', i) tracks, ('v', i) vias, ('b', name) balls, ('p', ref, n) pads"""
    uf = UF()
    T = [(i, t) for i, t in enumerate(d["tracks"]) if t["net"] and (inf(t["s"], 2.4) or inf(t["e"], 2.4))]
    V = [(i, v) for i, v in enumerate(d["vias"]) if inf(v["at"], 2.4)]
    bynet = collections.defaultdict(list)
    for i, t in T:
        bynet[(t["net"], t["layer"])].append((i, t))
    for (net, L), ts in bynet.items():
        for k, (i, t) in enumerate(ts):
            uf.f(("t", i))
            for j, u in ts[k + 1:]:
                if min(math.dist(p, q) for p in (t["s"], t["e"]) for q in (u["s"], u["e"])) < TOL or \
                        min(pt_seg(p, u["s"], u["e"]) for p in (t["s"], t["e"])) < TOL or \
                        min(pt_seg(p, t["s"], t["e"]) for p in (u["s"], u["e"])) < TOL:
                    uf.u(("t", i), ("t", j))
    vn = collections.defaultdict(list)
    for i, v in V:
        vn[v["net"]].append((i, v))
        uf.f(("v", i))
    for i, t in T:
        for j, v in vn.get(t["net"], []):
            if min(pt_seg(v["at"], t["s"], t["e"]), 9) < v["w"] / 2:
                uf.u(("t", i), ("v", j))
    for n, bl in d["balls"].items():
        uf.f(("b", n))
        r = (bl["size"][0] if bl.get("size") else 0.3) / 2
        for i, t in bynet.get((bl["net"], "L1"), []):
            if min(math.dist(bl["at"], t["s"]), math.dist(bl["at"], t["e"])) < r:
                uf.u(("b", n), ("t", i))
        for j, v in vn.get(bl["net"], []):
            if math.dist(v["at"], bl["at"]) < r:
                uf.u(("b", n), ("v", j))
    return uf, T, V


def lattice_kind(p):
    fx, fy = p[0] / P, p[1] / P
    if abs(fx - round(fx)) < 0.03 and abs(fy - round(fy)) < 0.03:
        return "site"
    if abs(fx - 0.5 - round(fx - 0.5)) < 0.03 and abs(fy - 0.5 - round(fy - 0.5)) < 0.03:
        return "ballpos"
    return "off"


def clip_poly(poly, E=EDGE):
    def clip(pts, inside, inter):
        out = []
        for k in range(len(pts)):
            a, b = pts[k - 1], pts[k]
            if inside(b):
                if not inside(a):
                    out.append(inter(a, b))
                out.append(b)
            elif inside(a):
                out.append(inter(a, b))
        return out
    pts = [tuple(q) for q in poly]
    for ax in (0, 1):
        for sgn in (1, -1):
            ins = lambda q, ax=ax, sgn=sgn: sgn * q[ax] <= E
            def it(a, b, ax=ax, sgn=sgn):
                t = (sgn * E - a[ax]) / (b[ax] - a[ax])
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            pts = clip(pts, ins, it)
            if not pts:
                return []
    return pts


def area(pts):
    return abs(sum(pts[k - 1][0] * pts[k][1] - pts[k][0] * pts[k - 1][1] for k in range(len(pts)))) / 2 if len(pts) > 2 else 0.0


def must_trace(d, uf, T, V, ball):
    """the ball's via (L1-connected, nearest), then the path on inner/back layers from that via to the farthest node"""
    bl = d["balls"][ball]
    net = bl["net"]
    root = uf.f(("b", ball))
    vias = [(math.dist(v["at"], bl["at"]), i, v) for i, v in V if v["net"] == net and uf.f(("v", i)) == root]
    if not vias:
        return {"via": None}
    _, vi, via = min(vias)
    segs = [t for i, t in T if t["net"] == net and t["layer"] != "L1" and uf.f(("t", i)) == root]
    # graph of points
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    adj = collections.defaultdict(list)
    for t in segs:
        a, b = key(t["s"]), key(t["e"])
        L = math.dist(t["s"], t["e"])
        adj[a].append((b, L, t))
        adj[b].append((a, L, t))
    starts = [k for k in adj if math.dist(k, via["at"]) < via["w"] / 2 + 0.01]
    if not starts:
        return {"via": via["at"], "layer": None}
    import heapq
    dist, prev = {}, {}
    h = [(0.0, s) for s in starts]
    for s in starts:
        dist[s] = 0.0
    while h:
        dd, u = heapq.heappop(h)
        if dd > dist[u]:
            continue
        for w, L, t in adj[u]:
            if dd + L < dist.get(w, 9e9):
                dist[w] = dd + L
                prev[w] = (u, t)
                heapq.heappush(h, (dd + L, w))
    outs = [k for k in dist if not inf(k)]
    end = min(outs, key=lambda k: dist[k]) if outs else max(dist, key=lambda k: max(abs(k[0]), abs(k[1])))
    path = []
    u = end
    while u in prev:
        p, t = prev[u]
        path.append((p, u, t))
        u = p
    path.reverse()
    pieces = []
    for a, b, t in path:
        L = clip_len(a, b)
        if L <= 0:
            continue
        if pieces and pieces[-1][0] == t["w"] and pieces[-1][2] == t["layer"]:
            pieces[-1][1] += L
        else:
            pieces.append([t["w"], L, t["layer"]])
    infield = sum(p[1] for p in pieces)
    ge = sum(p[1] for p in pieces if p[0] >= 0.2 - 1e-6)
    layers = sorted({p[2] for p in pieces})
    # exit point: first path point outside the field
    ex = None
    for a, b, t in path:
        if not inf(b):
            ex = b
            break
    return {"via": [round(c, 3) for c in via["at"]], "layers": layers, "exit": side(ex) if ex else None,
            "exit_at": [round(c, 2) for c in ex] if ex else None, "reached_edge": bool(outs),
            "pieces": [(round(w, 4), round(L, 2), Ly) for w, L, Ly in pieces], "infield": round(infield, 2),
            "ge02": round(ge, 2)}


def run(b):
    d = load(b)
    cls = d["cls"]
    R = {}
    uf, T, V = graph(d)
    Vf = [(i, v) for i, v in V if inf(v["at"])]
    # balls with a via
    own = anyv = 0
    roots_with_via = collections.defaultdict(list)
    for i, v in V:
        roots_with_via[uf.f(("v", i))].append(v)
    for n, bl in d["balls"].items():
        vs = roots_with_via.get(uf.f(("b", n)), [])
        vs = [v for v in vs if v["net"] == bl["net"]]
        if vs:
            anyv += 1
            if min(math.dist(v["at"], bl["at"]) for v in vs) <= 0.5:
                own += 1
    R["balls_own_via"] = own
    R["balls_any_via_L1"] = anyv
    # via in L1 pour (official): ball inside a same-net filled L1 polygon that also holds a via
    R["vias_field"] = len(Vf)
    R["vias_by_class"] = dict(collections.Counter(cls(v["net"]) for _, v in Vf))
    R["via_sizes"] = dict(collections.Counter("%g/%g" % (v["w"], v["drill"]) for _, v in Vf))
    R["vias_lattice"] = dict(collections.Counter(lattice_kind(v["at"]) for _, v in Vf))
    # parts
    pf = [f for f in d["parts"] if f["layer"] == "L6" and inf(f["at"])]
    R["parts_L6_field"] = len(pf)
    R["parts_L6_field_plus1"] = len([f for f in d["parts"] if f["layer"] == "L6" and inf(f["at"], 1.0)])
    if b in GEOM:
        c = json.load(open(GEOM[b], encoding="utf-8"))["bga"]["U1"]["capacitors"]
        R["parts_planned"] = len(c["placed"]) + len(c["unplaced"])
        R["parts_placed_geom"] = len(c["placed"])
        R["parts_unplaced"] = c["unplaced"]
    # GND vias serving parts (via inside a GND pad, or reached by copper from it)
    serve = collections.defaultdict(set)
    gv = [(i, v) for i, v in V if cls(v["net"]) == "gnd" and inf(v["at"], 1.0)]
    for f in d["parts"]:
        if f["layer"] != "L6" or not inf(f["at"], 1.0):
            continue
        for p in f["pads"]:
            if cls(p["net"]) != "gnd":
                continue
            poly = pad_rect(d, p)
            xs = [q[0] for q in poly]
            ys = [q[1] for q in poly]
            box = (min(xs) - TOL, min(ys) - TOL, max(xs) + TOL, max(ys) + TOL)
            inbox = lambda q, m=0.0: box[0] - m <= q[0] <= box[2] + m and box[1] - m <= q[1] <= box[3] + m
            for i, v in gv:
                if inbox(v["at"], v["w"] / 2):
                    serve[i].add(f["ref"])                      # via in / on the pad
            # walk the pad's own L6 stubs (same net) up to 4 segments; stop at the first via met
            l6 = [t for _, t in T if t["layer"] == "L6" and t["net"] == p["net"]]
            front = [q for t in l6 for q in ((t["s"], t["e"]), (t["e"], t["s"])) if inbox(q[0])]
            seen = set()
            for depth in range(4):
                nxt = []
                for a0, a1 in front:
                    if (tuple(a0), tuple(a1)) in seen:
                        continue
                    seen.add((tuple(a0), tuple(a1)))
                    hit = [i for i, v in gv if math.dist(v["at"], a1) < v["w"] / 2]
                    if hit:
                        for i in hit:
                            serve[i].add(f["ref"])
                        continue
                    for t in l6:
                        for q0, q1 in ((t["s"], t["e"]), (t["e"], t["s"])):
                            if math.dist(q0, a1) < TOL and (tuple(q0), tuple(q1)) not in seen and not inbox(q1):
                                nxt.append((q0, q1))
                front = nxt
    cnt = collections.Counter(min(len(s), 3) for s in serve.values())
    R["gnd_vias_serving"] = {"1": cnt.get(1, 0), "2": cnt.get(2, 0), "3+": cnt.get(3, 0)}
    R["gnd_vias_field"] = len([1 for _, v in Vf if cls(v["net"]) == "gnd"])
    # small supplies
    sb = [n for n, bl in d["balls"].items() if cls(bl["net"]) == "small"]
    R["small_nets"] = len({d["balls"][n]["net"] for n in sb})
    R["small_balls"] = len(sb)
    leave = collections.defaultdict(set)
    nseg = 0
    for t in d["tracks"]:
        if cls(t["net"]) == "small" and inf(t["s"]) != inf(t["e"]):
            leave[t["layer"]].add(t["net"])
            nseg += 1
    R["small_leaving_segments"] = nseg
    R["small_leaving_nets"] = len(set().union(*leave.values())) if leave else 0
    R["small_leaving_by_layer"] = {L: len(s) for L, s in sorted(leave.items())}
    tot = ge = 0.0
    byL = collections.defaultdict(lambda: [0.0, 0.0])
    for t in d["tracks"]:
        if cls(t["net"]) != "small":
            continue
        L = clip_len(t["s"], t["e"])
        tot += L
        byL[t["layer"]][0] += L
        if t["w"] >= 0.2 - 1e-6:
            ge += L
            byL[t["layer"]][1] += L
    R["small_len"] = round(tot, 1)
    R["small_ge02"] = round(ge / tot * 100, 1) if tot else None
    inner = sum(v[0] for L, v in byL.items() if L != "L1")
    R["small_len_noL1"] = round(inner, 1)
    R["small_ge02_noL1"] = round(sum(v[1] for L, v in byL.items() if L != "L1") / inner * 100, 1) if inner else None
    R["small_len_byL"] = {L: [round(a, 1), round(b / a * 100, 1) if a else None] for L, (a, b) in sorted(byL.items())}
    R["must"] = {n: must_trace(d, uf, T, V, n) for n in MUST}
    R["must_nets"] = {n: d["balls"][n]["net"] for n in MUST}
    seen, mt, mg = set(), 0.0, 0.0
    for n, m in R["must"].items():
        k = (m.get("via") and tuple(m["via"]))
        if k and k not in seen and m.get("pieces") is not None:
            seen.add(k)
            mt += m["infield"]
            mg += m["ge02"]
    R["must_len"] = round(mt, 2)
    R["must_ge02"] = round(mg / mt * 100, 1) if mt else None
    # L3 copper per supply in the field
    l3 = {}
    if b in ("evb1", "lp4x"):
        for z in d["zones"]:
            for p in z["filled"].get("L3", []):
                a = area(clip_poly(p["outline"])) - sum(area(clip_poly(h)) for h in p["holes"])
                if a > 0.01:
                    l3[z["net"]] = round(l3.get(z["net"], 0) + a, 1)
    else:
        g = 0.01
        gx = np.arange(-EDGE + g / 2, EDGE, g)
        X, Y = np.meshgrid(gx, gx)
        for bk in blocks(b):
            if bk.get("layer", "L3") != "L3":
                continue
            M = np.zeros(X.shape, bool)
            for r in bk["rects"]:
                M |= (X >= r[0]) & (X <= r[2]) & (Y >= r[1]) & (Y <= r[3])
            raw = M.sum() * g * g
            C = M.copy()
            for v in d["vias"]:
                if v["net"] != bk["net"] and inf(v["at"], 0.5):
                    C &= (X - v["at"][0]) ** 2 + (Y - v["at"][1]) ** 2 > (v["w"] / 2 + 0.2) ** 2
            for t in d["tracks"]:
                if t["layer"] == "L3" and t["net"] != bk["net"]:
                    a, e = np.array(t["s"]), np.array(t["e"])
                    u = e - a
                    LL = max(float(u @ u), 1e-12)
                    tt = np.clip(((X - a[0]) * u[0] + (Y - a[1]) * u[1]) / LL, 0, 1)
                    C &= (X - a[0] - tt * u[0]) ** 2 + (Y - a[1] - tt * u[1]) ** 2 > (t["w"] / 2 + 0.2) ** 2
            l3[bk["net"]] = [round(raw, 1), round(C.sum() * g * g, 1)]
    R["L3_area"] = l3
    if b in GEOM:
        pw = json.load(open(GEOM[b], encoding="utf-8"))["bga"]["U1"]["power"]
        R["neck"] = {p["net"]: {"least": p["least"], "median": p["median"], "max": max(p["values"].values()),
                                "at": p["via"], "between": p["between"]} for p in pw}
    return R


if __name__ == "__main__":
    out = {b: run(b) for b in (sys.argv[1:] or ["A", "C", "D", "evb1", "lp4x"])}
    json.dump(out, open(os.path.join(BASE, "counts_raw.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for b, R in out.items():
        print("==", b)
        for k, v in R.items():
            if k != "must":
                print(" ", k, v)
        for n, m in R["must"].items():
            print("  must", n, R["must_nets"][n], m)
