"""Stage 4n extra counts (issue 99): back-side parts (package, overlaps, gaps, 45 deg, shared vias, stubs), track width
and shortest segment inside the field, differential pairs by net name (split by layer / side), tracks through other
parts' bodies, close vias. BGA-centre mm (x east, y south). python -I scripts/extra.py [evb1 lp4x C E] -> extra_raw.json"""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clib2 import *

BODY = {"0201": (0.6, 0.3), "0402": (1.0, 0.5), "0603": (1.6, 0.8)}
CRT = 0.15
TOL = 0.01


def pkg(f):
    if len(f["pads"]) != 2:
        return None
    dd = math.dist(f["pads"][0]["at"], f["pads"][1]["at"])
    return "0201" if dd < 0.7 else "0402" if dd < 1.15 else "0603" if dd < 1.9 else None


def axis(f):
    a, b = f["pads"][0]["at"], f["pads"][1]["at"]
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ang


def rect(c, ang, hu, hv):
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    return [(c[0] + ux * u + vx * v, c[1] + uy * u + vy * v) for u, v in ((-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv))]


def body(f, grow=0.0):
    c, ang = axis(f)
    bu, bv = BODY[pkg(f)]
    return rect(c, ang, bu / 2 + grow, bv / 2 + grow)


def _proj(P, ax):
    v = [p[0] * ax[0] + p[1] * ax[1] for p in P]
    return min(v), max(v)


def overlap(P, Q):
    """convex polygons intersect (SAT; touching counts as not)"""
    for poly in (P, Q):
        for k in range(len(poly)):
            a, b = poly[k - 1], poly[k]
            ax = (-(b[1] - a[1]), b[0] - a[0])
            p0, p1 = _proj(P, ax)
            q0, q1 = _proj(Q, ax)
            if p1 <= q0 + 1e-9 or q1 <= p0 + 1e-9:
                return False
    return True


def pt_seg(p, a, b):
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = ux * ux + uy * uy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / L))
    return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)


def seg_seg(a, b, c, d):
    def ccw(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = ccw(c, d, a), ccw(c, d, b), ccw(a, b, c), ccw(a, b, d)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return min(pt_seg(a, c, d), pt_seg(b, c, d), pt_seg(c, a, b), pt_seg(d, a, b))


def pdist(P, Q):
    if overlap(P, Q):
        return 0.0
    return min(seg_seg(P[i - 1], P[i], Q[j - 1], Q[j]) for i in range(len(P)) for j in range(len(Q)))


def inpoly(p, P):
    s = None
    for k in range(len(P)):
        a, b = P[k - 1], P[k]
        c = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        if abs(c) < 1e-12:
            continue
        if s is None:
            s = c > 0
        elif s != (c > 0):
            return False
    return True


def in_any(p, P):
    """point in a (non-convex) polygon, ray casting"""
    x, y = p
    c = False
    for k in range(len(P)):
        (x1, y1), (x2, y2) = P[k - 1], P[k]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def stats(v):
    v = sorted(v)
    if not v:
        return None
    q = lambda f: v[min(len(v) - 1, int(f * (len(v) - 1) + 0.5))]
    return {"n": len(v), "min": round(v[0], 3), "p10": round(q(0.10), 3), "median": round(q(0.5), 3), "max": round(v[-1], 3)}


def seg_through_poly(a, b, P):
    """length of segment a-b inside convex polygon P (sampled)"""
    n = max(2, int(math.dist(a, b) / 0.01))
    k = sum(1 for i in range(n + 1) if inpoly((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), P))
    return k / (n + 1) * math.dist(a, b)


def run(b):
    d = load(b)
    cls = d["cls"]
    R = {}
    parts = [f for f in d["parts"] if f["layer"] == "L6" and inf(f["at"]) and pkg(f)]
    R["parts_by_pkg"] = dict(sorted(collections.Counter(pkg(f) for f in parts).items()))
    R["parts_other_L6_field"] = [f["ref"] for f in d["parts"] if f["layer"] == "L6" and inf(f["at"]) and not pkg(f)]
    pads = {f["ref"]: [pad_rect(d, p) for p in f["pads"]] for f in parts}
    bod = {f["ref"]: body(f) for f in parts}
    crt = {f["ref"]: body(f, CRT) for f in parts}
    ov_body, ov_crt, ov_pad = [], [], []
    near_pad, near_body, near_pad_x, close_pairs = {}, {}, {}, []
    for i, f in enumerate(parts):
        for g in parts[i + 1:]:
            if math.dist(f["at"], g["at"]) > 3.0:
                continue
            r1, r2 = f["ref"], g["ref"]
            db = pdist(bod[r1], bod[r2])
            dp = min(pdist(P, Q) for P in pads[r1] for Q in pads[r2])
            dpx = min([pdist(P, Q) for P, p1 in zip(pads[r1], f["pads"]) for Q, p2 in zip(pads[r2], g["pads"]) if p1["net"] != p2["net"]] or [9])
            for r in (r1, r2):
                near_pad_x[r] = min(near_pad_x.get(r, 9), dpx)
            if dp < 0.28:
                close_pairs.append([r1, r2, round(dp, 3), round(dpx, 3)])
            if db <= 0:
                ov_body.append([r1, r2, [round(c, 2) for c in ((f["at"][0] + g["at"][0]) / 2, (f["at"][1] + g["at"][1]) / 2)]])
            if overlap(crt[r1], crt[r2]):
                ov_crt.append([r1, r2, round(db, 3)])
            if dp <= 0:
                ov_pad.append([r1, r2])
            for r, x in ((r1, dp), (r2, dp)):
                near_pad[r] = min(near_pad.get(r, 9), x)
            for r, x in ((r1, db), (r2, db)):
                near_body[r] = min(near_body.get(r, 9), x)
    R["overlap_body"] = ov_body
    R["overlap_courtyard_body015"] = ov_crt
    R["overlap_pad"] = ov_pad
    R["gap_pad"] = stats([v for v in near_pad.values() if v < 9])
    R["gap_pad_other_net"] = stats([v for v in near_pad_x.values() if v < 9])
    R["pads_closer_028"] = close_pairs
    R["gap_body"] = stats([v for v in near_body.values() if v < 9])
    R["closest_pad"] = sorted(([r, round(v, 3)] for r, v in near_pad.items()), key=lambda x: x[1])[:6]
    R["closest_body"] = sorted(([r, round(v, 3)] for r, v in near_body.items()), key=lambda x: x[1])[:6]
    R["at45"] = [f["ref"] for f in parts if abs(math.degrees(axis(f)[1]) % 90 - 45) < 1]
    R["skewed"] = [[f["ref"], round(math.degrees(axis(f)[1]), 1)] for f in parts
                   if min(abs(math.degrees(axis(f)[1]) % 45), 45 - abs(math.degrees(axis(f)[1]) % 45)) > 1]
    # vias near the field, tracks on L6
    V = [v for v in d["vias"] if inf(v["at"], 1.5)]
    L6 = [t for t in d["tracks"] if t["layer"] == "L6" and t["net"] and (inf(t["s"], 1.5) or inf(t["e"], 1.5))]
    l6n = collections.defaultdict(list)
    for t in L6:
        l6n[t["net"]].append(t)
    vn = collections.defaultdict(list)
    for v in V:
        vn[v["net"]].append(v)
    kind_of = lambda net: "gnd" if cls(net) == "gnd" else ("supply" if cls(net) in ("big", "small") else "signal")
    serve = collections.defaultdict(set)
    stub_rows = []
    for f in parts:
        for p, poly in zip(f["pads"], pads[f["ref"]]):
            k = kind_of(p["net"])
            if k == "signal":
                continue
            hit = [v for v in vn.get(p["net"], []) if inpoly(v["at"], poly) or pdist(poly, rect(v["at"], 0, v["w"] / 2, v["w"] / 2)) <= 0]
            if hit:
                for v in hit:
                    serve[(k, tuple(v["at"]))].add(f["ref"])
                stub_rows.append({"ref": f["ref"], "kind": k, "net": p["net"], "how": "via", "len": 0.0})
                continue
            # walk L6 tracks of the net from the pad (Dijkstra) to the first via
            key = lambda q: (round(q[0], 3), round(q[1], 3))
            adj = collections.defaultdict(list)
            for t in l6n.get(p["net"], []):
                adj[key(t["s"])].append((key(t["e"]), math.dist(t["s"], t["e"])))
                adj[key(t["e"])].append((key(t["s"]), math.dist(t["s"], t["e"])))
            starts = [q for q in adj if inpoly(q, poly)]
            import heapq
            dist = {q: 0.0 for q in starts}
            h = [(0.0, q) for q in starts]
            found = None
            while h:
                dd, u = heapq.heappop(h)
                if dd > dist.get(u, 9e9):
                    continue
                vs = [v for v in vn.get(p["net"], []) if math.dist(v["at"], u) < v["w"] / 2 + TOL]
                if vs:
                    found = (dd, vs[0])
                    break
                for w, L in adj[u]:
                    if dd + L < dist.get(w, 9e9):
                        dist[w] = dd + L
                        heapq.heappush(h, (dd + L, w))
            if found:
                serve[(k, tuple(found[1]["at"]))].add(f["ref"])
                stub_rows.append({"ref": f["ref"], "kind": k, "net": p["net"], "how": "stub", "len": round(found[0], 3)})
            else:
                inz = any(any(in_any(p["at"], q["outline"]) for q in z["filled"].get("L6", [])) for z in d["zones"] if z["net"] == p["net"])
                stub_rows.append({"ref": f["ref"], "kind": k, "net": p["net"], "how": "pour" if inz else ("track" if starts else "none"),
                                  "len": None})
    sv = {}
    for k in ("gnd", "supply"):
        c = collections.Counter(min(len(s), 3) for (kk, _), s in serve.items() if kk == k)
        sv[k] = {"1": c.get(1, 0), "2": c.get(2, 0), "3+": c.get(3, 0)}
        sv[k + "_shared"] = [[sorted(s), [round(x, 2) for x in at]] for (kk, at), s in serve.items() if kk == k and len(s) > 1]
    R["vias_serving"] = sv
    st = {}
    for k in ("gnd", "supply"):
        rows = [r for r in stub_rows if r["kind"] == k]
        st[k] = {"pads": len(rows), "on_via": sum(r["how"] == "via" for r in rows), "on_stub": sum(r["how"] == "stub" for r in rows),
                 "by_pour": sum(r["how"] == "pour" for r in rows), "track_no_via": sum(r["how"] == "track" for r in rows),
                 "none": sum(r["how"] == "none" for r in rows),
                 "stub_len": stats([r["len"] for r in rows if r["how"] == "stub"]),
                 "longest": sorted(([r["ref"], r["net"], r["len"]] for r in rows if r["how"] == "stub"), key=lambda x: -x[2])[:5],
                 "unconnected": [[r["ref"], r["net"]] for r in rows if r["how"] == "none"]}
    R["stubs"] = st
    # L6 tracks through other parts' bodies
    thr = []
    for t in L6:
        if not (inf(t["s"]) or inf(t["e"])):
            continue
        for f in parts:
            if math.dist(f["at"], t["s"]) > 2.5 and math.dist(f["at"], t["e"]) > 2.5:
                continue
            if t["net"] in {p["net"] for p in f["pads"]}:
                continue
            L = seg_through_poly(t["s"], t["e"], bod[f["ref"]])
            if L > 0.02:
                thr.append([f["ref"], t["net"], round(L, 2), [round(c, 2) for c in t["s"]], [round(c, 2) for c in t["e"]]])
    R["tracks_through_bodies"] = thr
    # vias close together in the field (centre distance < 0.5)
    Vf = [v for v in V if inf(v["at"])]
    close = []
    for i, v in enumerate(Vf):
        for w in Vf[i + 1:]:
            dd = math.dist(v["at"], w["at"])
            if dd < 0.5 and v["net"] != w["net"]:
                close.append([v["net"], w["net"], round(dd, 3), [round(c, 2) for c in v["at"]]])
    R["vias_close_other_net"] = sorted(close, key=lambda x: x[2])[:30]
    R["via_nn"] = stats([min(math.dist(v["at"], w["at"]) for w in Vf if w is not v) for v in Vf]) if len(Vf) > 1 else None
    # tracks in the field: width and shortest segment, signals and power
    tw = collections.defaultdict(collections.Counter)
    segs = collections.defaultdict(list)
    for t in d["tracks"]:
        if not (inf(t["s"]) and inf(t["e"])) or not t["net"]:
            continue
        k = kind_of(t["net"])
        tw[k][round(t["w"], 4)] += round(math.dist(t["s"], t["e"]), 3)
        segs[k].append(math.dist(t["s"], t["e"]))
    R["width_len"] = {k: {("%g" % w): round(L, 1) for w, L in sorted(c.items())} for k, c in tw.items()}
    R["segment"] = {k: dict(stats(v), lt009=sum(x < 0.09 - 1e-6 for x in v), lt01=sum(x < 0.1 - 1e-6 for x in v))
                    for k, v in segs.items()}
    # differential pairs by net name (both nets on U1 balls): edge crossing layer / side per net
    nets_u1 = collections.defaultdict(list)
    for n, bl in d["balls"].items():
        if bl["net"]:
            nets_u1[bl["net"]].append(n)
    pairs = []
    for net in sorted(nets_u1):
        for a, bb in (("_P", "_N"), ("P", "N"), ("DP", "DM"), ("P_IN", "N_IN")):
            if net.endswith(a) and net[: -len(a)] + bb in nets_u1 and not net.startswith("DDR_"):
                pairs.append((net, net[: -len(a)] + bb))
                break
    seen, out = set(), []
    for p, n in pairs:
        if p in seen or n in seen:
            continue
        seen |= {p, n}
        ex = {}
        for net in (p, n):
            cr = [(t["layer"], side(t["e"] if inf(t["s"]) else t["s"])) for t in d["tracks"]
                  if t["net"] == net and inf(t["s"]) != inf(t["e"])]
            ex[net] = sorted(set(cr))
        split = ex[p] != ex[n] or not ex[p]
        out.append({"p": p, "n": n, "balls": [nets_u1[p], nets_u1[n]], "exit_p": ex[p], "exit_n": ex[n], "split": split})
    R["pairs_named"] = len(out)
    R["pairs_split"] = [x for x in out if x["split"]]
    R["pairs_all"] = out
    return R


if __name__ == "__main__":
    bs = sys.argv[1:] or ["evb1", "lp4x", "C", "E"]
    out = {b: run(b) for b in bs}
    json.dump(out, open(os.path.join(BASE, "extra_raw.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for b, R in out.items():
        print("==", b)
        for k, v in R.items():
            if k in ("pairs_all",):
                continue
            s = json.dumps(v, ensure_ascii=False)
            print(" ", k, s[:700])
