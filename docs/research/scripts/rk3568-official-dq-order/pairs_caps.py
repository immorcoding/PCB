"""Differential pairs and capacitors at the DRAMs and the SoC of an official board (dump of dump_full.py).

Part 1: each DQS pair and CK, and a one-line summary of each byte's DQ / DM: layer leaving the SoC field, layers
between, layer entering the DRAM field, vias per line, and whether the last via before the DRAM ball is inside the
DRAM field. Paths: shortest copper path (tracks, T-joins, vias, pads), through 0-ohm series resistors.
Part 2: decoupling capacitors at each DRAM (2-pad parts GND <-> a DRAM supply net): side, under the field or in the
ring, connection, distances by value class; supply / ground balls per via; bottom-layer DDR tracks under the field.
Part 3: at the SoC, the nearest back-side capacitor to each DQS / CK ball pair; back-side capacitors near L6 DDR
tracks; the SoC's VCC_DDR capacitors by value class.
Part 4: vias and part pads in the DRAM's empty middle columns.
Field box = ball-centre box + half a pitch, in the package frame. The printout has no coordinates; the JSON written
(scratch only) keeps the pair polylines for the pictures.
Usage: python -I pairs_caps.py <dump.json> <pins.json> <ddr3|ddr4> <out.json>"""
import heapq
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict

import numpy as np

dump = json.load(open(sys.argv[1], encoding="utf-8"))
PINS = {p["ball"]: p for p in json.load(open(sys.argv[2], encoding="utf-8"))}
MEM = sys.argv[3]
OUT = sys.argv[4]
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
LS = {"TOP": "L1", "L2-GND1": "L2", "L3-POWER": "L3", "L4-S1": "L4", "L5-GND2": "L5", "BOTTOM": "L6"}
ls = lambda l: LS.get(l, l) if l else "-"
LAYERS = dump["layers"]
LIDX = {l: i for i, l in enumerate(LAYERS)}
fps = dump["footprints"]
soc = next(f for f in fps if len(f["pads"]) >= 630)
mems = [f for f in fps if f is not soc and len(f["pads"]) in (96, 78) and
        sum(1 for p in f["pads"] if re.search(r"DQ", p["net"] or "")) >= 8]
two = [f for f in fps if len(f["pads"]) == 2]
out = {"board": dump["file"]}


def ball_rc(name):
    m = re.fullmatch(r"([A-Z]+)(\d+)", name or "")
    if not m or m.group(1) not in ROWS:
        return None
    return ROWS.index(m.group(1)), int(m.group(2)) - 1


def fit_frame(pads):
    src, dst = [], []
    for p in pads:
        rc = ball_rc(p["n"])
        if rc:
            src.append((rc[1], rc[0]))
            dst.append(tuple(p["at"]))
    A = np.array([[c, r, 1.0] for c, r in src])
    M, *_ = np.linalg.lstsq(A, np.array(dst), rcond=None)
    L, t = M[:2].T, M[2]
    Li = np.linalg.inv(L)
    fr = {"fwd": lambda q: tuple(float(v) for v in L @ np.array(q, float) + t),
          "inv": lambda q: tuple(float(v) for v in Li @ (np.array(q, float) - t)),
          "pitch": (float(np.hypot(*L[:, 0])), float(np.hypot(*L[:, 1])))}
    fr["res"] = max(math.dist(fr["fwd"](q), d) for q, d in zip(src, dst))
    cs, rs = [c for c, r in src], [r for c, r in src]
    fr["box"] = (min(cs) - 0.5, min(rs) - 0.5, max(cs) + 0.5, max(rs) + 0.5)
    fr["cols"] = sorted(set(cs))
    return fr


F = {f["ref"]: fit_frame(f["pads"]) for f in [soc] + mems}
for k, fr in F.items():
    assert fr["res"] < 0.02, k


def inside(ref, q, grow=0.0):
    c, r = F[ref]["inv"](q)
    x0, y0, x1, y1 = F[ref]["box"]
    gx, gy = grow / F[ref]["pitch"][0], grow / F[ref]["pitch"][1]
    return x0 - gx <= c <= x1 + gx and y0 - gy <= r <= y1 + gy


def box_dist(ref, q):
    """mm from q to ref's field box edge: positive outside, negative (depth) inside."""
    c, r = F[ref]["inv"](q)
    x0, y0, x1, y1 = F[ref]["box"]
    px, py = F[ref]["pitch"]
    dx, dy = max(x0 - c, 0, c - x1) * px, max(y0 - r, 0, r - y1) * py
    if dx == 0 and dy == 0:
        return -min((c - x0) * px, (x1 - c) * px, (r - y0) * py, (y1 - r) * py)
    return math.hypot(dx, dy)


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy)), t


def pad_poly(p):
    w, h = (p["size"] or [0.3, 0.3])
    a = math.radians(-p.get("rot", 0.0))
    c, s = math.cos(a), math.sin(a)
    return [(p["at"][0] + c * x - s * y, p["at"][1] + s * x + c * y) for x, y in
            ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def _local(p, q):
    a = math.radians(p.get("rot", 0.0))
    dx, dy = q[0] - p["at"][0], q[1] - p["at"][1]
    return math.cos(a) * dx - math.sin(a) * dy, math.sin(a) * dx + math.cos(a) * dy


def in_pad(p, q, tol=0.0):
    w, h = (p["size"] or [0.3, 0.3])
    x, y = _local(p, q)
    return abs(x) <= w / 2 + tol and abs(y) <= h / 2 + tol


def pad_dist(p, q):
    w, h = (p["size"] or [0.3, 0.3])
    x, y = _local(p, q)
    return math.hypot(max(abs(x) - w / 2, 0), max(abs(y) - h / 2, 0))


TR = defaultdict(list)
for t in dump["tracks"]:
    TR[t["net"]].append(t)
VI = defaultdict(list)
for v in dump["vias"]:
    VI[v["net"]].append(v)
PADS = defaultdict(list)
for f in fps:
    for p in f["pads"]:
        PADS[p["net"]].append((f, p))
ZERO = [f for f in two if re.fullmatch(r"0R?|0R0", (f["value"] or "").strip(), re.I)]
_GC = {}


class Graph:
    def __init__(self, nets):
        self.nodes, self.adj, node_of = [], defaultdict(list), {}

        def node(l, q, kind="pt"):
            k = (l, round(q[0], 3), round(q[1], 3))
            if k not in node_of:
                node_of[k] = len(self.nodes)
                self.nodes.append((l, q[0], q[1], kind))
            elif kind != "pt" and self.nodes[node_of[k]][3] == "pt":
                l0, x0, y0, _ = self.nodes[node_of[k]]
                self.nodes[node_of[k]] = (l0, x0, y0, kind)
            return node_of[k]

        def link(i, j, w):
            self.adj[i].append((j, w))
            self.adj[j].append((i, w))
        self.pad_node = {}
        for net in nets:
            tr, vi = TR[net], VI[net]
            pts = defaultdict(list)
            for t in tr:
                pts[t["layer"]] += [tuple(t["s"]), tuple(t["e"])]
            for v in vi:
                for l in LAYERS[LIDX[v["layers"][0]]: LIDX[v["layers"][1]] + 1]:
                    pts[l].append(tuple(v["at"]))
            here = set()
            for t in tr:
                a, b = tuple(t["s"]), tuple(t["e"])
                cut = [(0.0, a), (1.0, b)]
                lo_x, hi_x = min(a[0], b[0]) - 0.02, max(a[0], b[0]) + 0.02
                for q in pts[t["layer"]]:
                    if not lo_x <= q[0] <= hi_x:
                        continue
                    d, s = seg_dist(q, a, b)
                    if d < 0.01 and 1e-6 < s < 1 - 1e-6:
                        cut.append((s, (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)))
                cut.sort()
                for (s0, p0), (s1, p1) in zip(cut, cut[1:]):
                    i, j = node(t["layer"], p0), node(t["layer"], p1)
                    here |= {i, j}
                    link(i, j, math.dist(p0, p1))
            ends = defaultdict(list)
            for i in here:
                l, x, y, _ = self.nodes[i]
                ends[l].append((i, (x, y)))
            for l, lst in ends.items():
                lst.sort(key=lambda e: e[1])
                for ii in range(len(lst)):
                    for jj in range(ii + 1, len(lst)):
                        if lst[jj][1][0] - lst[ii][1][0] > 0.01:
                            break
                        if math.dist(lst[ii][1], lst[jj][1]) < 0.01:
                            link(lst[ii][0], lst[jj][0], 0.0)
            vnodes = []
            for v in vi:
                span = LAYERS[LIDX[v["layers"][0]]: LIDX[v["layers"][1]] + 1]
                vn = [node(l, tuple(v["at"]), "via") for l in span]
                for x in vn[1:]:
                    link(vn[0], x, 0.0)
                for l, x in zip(span, vn):
                    for i, q in ends.get(l, []):
                        if i != x and abs(q[0] - v["at"][0]) < 1 and math.dist(q, v["at"]) <= v["w"] / 2 + 0.01:
                            link(x, i, math.dist(q, v["at"]))
                vnodes.append((v, vn))
            for f, p in PADS[net]:
                for l in p["layers"]:
                    pn = node(l, tuple(p["at"]), "pad")
                    self.pad_node[(f["ref"], p["n"], l)] = pn
                    for i, q in ends.get(l, []):
                        if i != pn and abs(q[0] - p["at"][0]) < 3 and in_pad(p, q, 0.01):
                            link(pn, i, math.dist(q, p["at"]))
                    for v, vn in vnodes:
                        if abs(v["at"][0] - p["at"][0]) > 3:
                            continue
                        for x in vn:
                            if self.nodes[x][0] == l and pad_dist(p, v["at"]) <= v["w"] / 2:
                                link(pn, x, math.dist(v["at"], p["at"]))
        for f in ZERO:
            a, b = f["pads"]
            na = [v for k, v in self.pad_node.items() if k[0] == f["ref"] and k[1] == a["n"]]
            nb = [v for k, v in self.pad_node.items() if k[0] == f["ref"] and k[1] == b["n"]]
            for i in na:
                for j in nb:
                    link(i, j, math.dist(a["at"], b["at"]))

    def pad(self, ref, n):
        return [v for k, v in self.pad_node.items() if k[0] == ref and k[1] == n]

    def dists(self, src, limit=1e18):
        dist, h = {s: 0.0 for s in src}, [(0.0, s) for s in src]
        while h:
            d, u = heapq.heappop(h)
            if d > dist.get(u, 1e18) or d > limit:
                continue
            for v, w in self.adj[u]:
                if d + w < dist.get(v, 1e18) - 1e-12:
                    dist[v] = d + w
                    heapq.heappush(h, (d + w, v))
        return dist

    def path(self, src, dst):
        dist, prev, h, dst = {s: 0.0 for s in src}, {}, [(0.0, s) for s in src], set(dst)
        while h:
            d, u = heapq.heappop(h)
            if d > dist.get(u, 1e18):
                continue
            if u in dst:
                o = [u]
                while o[-1] in prev:
                    o.append(prev[o[-1]])
                return o[::-1], d
            for v, w in self.adj[u]:
                if d + w < dist.get(v, 1e18) - 1e-12:
                    dist[v] = d + w
                    prev[v] = u
                    heapq.heappush(h, (d + w, v))
        return None, None


def graph(nets):
    k = tuple(sorted(nets))
    if k not in _GC:
        _GC[k] = Graph(k)
    return _GC[k]


def chain(net):
    s, todo = {net}, [net]
    while todo:
        n = todo.pop()
        for f in ZERO:
            ns = [p["net"] for p in f["pads"]]
            if n in ns:
                for m in ns:
                    if m not in s:
                        s.add(m)
                        todo.append(m)
    return s


def trace(soc_ball, mref, mball, net):
    G = graph(chain(net))
    nodes, length = G.path(G.pad(soc["ref"], soc_ball), G.pad(mref, mball))
    if nodes is None:
        return None
    P = [(G.nodes[i][0], (G.nodes[i][1], G.nodes[i][2])) for i in nodes]
    segs = [(l0, a, b) for (l0, a), (l1, b) in zip(P, P[1:]) if l0 == l1 and math.dist(a, b) > 1e-6]
    exit_l = next((l for l, a, b in segs if inside(soc["ref"], a) and not inside(soc["ref"], b)), None)
    entry_l = next((l for l, a, b in reversed(segs) if inside(mref, b) and not inside(mref, a)), None)
    between = []
    for l, a, b in segs:
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if not inside(soc["ref"], m) and not inside(mref, m) and (not between or between[-1] != l):
            between.append(l)
    used, vias = [], []
    for l, a, b in segs:
        if used and used[-1] != l:
            vias.append(a)
        if not used or used[-1] != l:
            used.append(l)
    in_field = [l for l, a, b in segs if inside(mref, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))]
    lv = vias[-1] if vias else None
    return {"exit": exit_l, "between": between, "entry": entry_l, "in_field_layers": sorted(set(in_field)),
            "to_ball": segs[-1][0] if segs else None, "vias": len(vias),
            "last_via": None if lv is None else ("in DRAM field" if inside(mref, lv) else
                                                  ("in SoC field" if inside(soc["ref"], lv) else
                                                   "outside, %.2f mm from DRAM field" % box_dist(mref, lv))),
            "length": round(length, 2), "segs": [(l, a, b) for l, a, b in segs]}


def ddr3_name(ball):
    return next((f for f in PINS[ball]["funcs"] if f.startswith("DDR3_")), None) if ball in PINS else None


soc_net = {p["n"]: p["net"] for p in soc["pads"] if p["n"]}
side = lambda l: "top" if l == "TOP" else "bot"
# ------------------------------------------------------------------ part 1
pairs = {}
for b, net in soc_net.items():
    nm = ddr3_name(b)
    if not nm:
        continue
    m = re.fullmatch(r"DDR3_(ECC_)?DQS(\d?)([PN])", nm)
    if m:
        pairs.setdefault("DQS" + ("ECC" if m.group(1) else m.group(2)), {})[m.group(3)] = (b, net)
    m = re.fullmatch(r"DDR3_CLK([PN])", nm)
    if m:
        pairs.setdefault("CK", {})[m.group(1)] = (b, net)
PAIRNET = set()
for name, pn in pairs.items():
    for pol in "PN":
        PAIRNET |= chain(pn[pol][1])
res1 = []
print("== part 1: pairs (L1 top .. L6 bottom)")
for name, pn in sorted(pairs.items()):
    for m in mems:
        for pol in "PN":
            b, net = pn[pol]
            mb = [p["n"] for p in m["pads"] if p["net"] in chain(net)]
            if not mb:
                continue
            r = trace(b, m["ref"], mb[0], net)
            if r is None:
                print("  no path", name, pol, m["ref"])
                continue
            r.update(pair=name, pol=pol, mem=m["ref"], mem_side=m["layer"], soc_ball=b, mem_ball=mb[0])
            res1.append(r)
for r in res1:
    print("  %-6s %s %-6s(%s) exit %s, between %s, enters %s, in DRAM field %s, to ball %s, vias %d, last via %s, len %.1f" % (
        r["pair"], r["pol"], r["mem"], side(r["mem_side"]), ls(r["exit"]), "-".join(map(ls, r["between"])) or "-",
        ls(r["entry"]), "+".join(map(ls, r["in_field_layers"])), ls(r["to_ball"]), r["vias"], r["last_via"], r["length"]))
bytes_ = defaultdict(list)
for b, net in soc_net.items():
    nm = ddr3_name(b)
    m = nm and re.fullmatch(r"DDR3_(?:DQ(\d+)|DM(\d))", nm)
    if m:
        bytes_[int(m.group(1)) // 8 if m.group(1) else int(m.group(2))].append((b, net))
    elif nm and re.fullmatch(r"DDR3_ECC_(DQ\d|DM)", nm):
        bytes_["ecc"].append((b, net))
byte_sum = []
print("== part 1b: DQ / DM per byte")
for k in sorted(bytes_, key=str):
    for m in mems:
        rs = []
        for b, net in bytes_[k]:
            mb = [p["n"] for p in m["pads"] if p["net"] == net]
            if mb:
                r = trace(b, m["ref"], mb[0], net)
                if r:
                    rs.append(r)
        if len(rs) < 5:
            continue
        rec = {"byte": k, "mem": m["ref"], "mem_side": m["layer"], "n": len(rs),
               "exit": dict(Counter(ls(r["exit"]) for r in rs)), "entry": dict(Counter(ls(r["entry"]) for r in rs)),
               "vias": dict(Counter(r["vias"] for r in rs)),
               "last_via": dict(Counter((r["last_via"] or "none").split(",")[0] for r in rs)),
               "in_field": dict(Counter("+".join(map(ls, r["in_field_layers"])) for r in rs))}
        byte_sum.append(rec)
        print("  byte %-3s %s(%s) lines %d: exit %s; enters DRAM field on %s; in field %s; vias %s; last via %s" % (
            k, m["ref"], side(m["layer"]), rec["n"], rec["exit"], rec["entry"], rec["in_field"], rec["vias"], rec["last_via"]))
out["pairs"] = [{k: v for k, v in r.items()} for r in res1]
out["bytes"] = byte_sum

# ------------------------------------------------------------------ part 2: capacitors at the DRAMs
GND = lambda n: bool(re.fullmatch(r"GND|VSS|DGND|TVSS", n or ""))
SUP = set()
for m in mems:
    for p in m["pads"]:
        if re.match(r"(VCC|VDD|VPP|VREF)", p["net"] or "") and not GND(p["net"]):
            SUP.add(p["net"])


def pkg(f):
    d = math.dist(f["pads"][0]["at"], f["pads"][1]["at"])
    return "0201" if d < 0.7 else "0402" if d < 1.25 else "0603" if d < 1.9 else "0805+"


def vclass(f):
    v = (f["value"] or "").lower().replace(" ", "")
    m = re.match(r"([\d.]+)(p|n|u)f?", v)
    if not m:
        return v or "?"
    x = float(m.group(1)) * {"p": 1e-6, "n": 1e-3, "u": 1.0}[m.group(2)]
    return "%gnF" % (x * 1e3) if x < 1 else "%guF" % x


def cap_box(f, margin=0.25):
    if f.get("crt"):
        return f["crt"]
    xs = [q[0] for p in f["pads"] for q in pad_poly(p)]
    ys = [q[1] for p in f["pads"] for q in pad_poly(p)]
    return [min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin]


caps = [f for f in two if any(GND(p["net"]) for p in f["pads"]) and any(p["net"] in SUP for p in f["pads"])
        and re.search(r"[pnu]F?$", (f["value"] or "").strip(), re.I)]
DDRNET = lambda n: bool(re.match(r"DDR", n or ""))


def pad_conn(f, p):
    vs = VI[p["net"]]
    if any(in_pad(p, v["at"]) for v in vs):
        return "via in pad", 0.0
    if any(pad_dist(p, v["at"]) <= v["w"] / 2 + 0.005 for v in vs):
        return "pad touching via", 0.0
    G = graph([p["net"]])
    src = G.pad(f["ref"], p["n"])
    D = G.dists(src, 5.0)
    best = min((d for i, d in D.items() if G.nodes[i][3] == "via"), default=None)
    return ("track", best) if best is not None else ("pour (no track or via found)", None)


def ball_vias(m):
    """{ball: [(via node xy, path length)]} for every supply / ground ball of DRAM m, along copper on its pad layer."""
    resb = {}
    for net in {p["net"] for p in m["pads"] if GND(p["net"]) or p["net"] in SUP}:
        G = graph([net])
        for p in m["pads"]:
            if p["net"] != net:
                continue
            D = G.dists(G.pad(m["ref"], p["n"]), 1.5)
            resb[p["n"]] = sorted(((round(G.nodes[i][1], 3), round(G.nodes[i][2], 3)), d) for i, d in D.items()
                                  if G.nodes[i][3] == "via")
    return resb


BV = {m["ref"]: ball_vias(m) for m in mems}
print("== part 2: DRAM decoupling (supply nets %s)" % sorted(SUP))
cap_recs = []
for f in caps:
    c = ((f["pads"][0]["at"][0] + f["pads"][1]["at"][0]) / 2, (f["pads"][0]["at"][1] + f["pads"][1]["at"][1]) / 2)
    m = min(mems, key=lambda m: box_dist(m["ref"], c))
    dist = box_dist(m["ref"], c)
    if dist > 4.0:
        continue
    sp = next(p for p in f["pads"] if p["net"] in SUP)
    conn = [pad_conn(f, p) for p in f["pads"]]
    # nearest same-net supply ball of this DRAM (and of its mirrored partner, same place)
    sb = [p for mm in mems if box_dist(mm["ref"], c) <= 4.0 for p in mm["pads"] if p["net"] == sp["net"]]
    nb = min(sb, key=lambda p: math.dist(p["at"], sp["at"])) if sb else None
    # copper from the cap's supply pad to that ball's via: tracks / vias only; else the two vias meet in a plane
    path_len, how = None, None
    if nb is not None:
        bref = next(mm["ref"] for mm in mems if nb in mm["pads"])
        bvs = BV[bref].get(nb["n"], [])
        G = graph([sp["net"]])
        D = G.dists(G.pad(f["ref"], sp["n"]), 30.0)
        hit = [d for i, d in D.items() if G.nodes[i][3] == "via" and any(math.dist(G.nodes[i][1:3], q) < 1e-3 for q, _ in bvs)]
        if hit:
            path_len, how = min(hit), "track"
        elif bvs:
            cv = min((d, i) for i, d in D.items() if G.nodes[i][3] == "via") if any(G.nodes[i][3] == "via" for i in D) else None
            if cv:
                path_len = cv[0] + min(math.dist(G.nodes[cv[1]][1:3], q) for q, _ in bvs)
                how = "plane (pad to its via %.2f mm on tracks, then via to via in the pour)" % cv[0]
    rec = {"ref": f["ref"], "value": f["value"], "vclass": vclass(f), "pkg": pkg(f), "side": f["layer"], "mem": m["ref"],
           "mem_side": m["layer"], "supply": sp["net"], "under": dist <= 0, "dist_box": round(dist, 3),
           "pad_to_ball": round(math.dist(nb["at"], sp["at"]), 3) if nb else None,
           "path_to_ball_via": None if path_len is None else round(path_len, 3), "path_how": how,
           "conn": [(k, None if v is None else round(v, 3)) for k, v in conn], "pads": f["pads"]}
    cap_recs.append(rec)
for m in mems:
    rs = [r for r in cap_recs if r["mem"] == m["ref"]]
    grp = Counter(("under field" if r["under"] else "ring %s" % ("≤1 mm" if r["dist_box"] <= 1 else "1-2 mm" if r["dist_box"] <= 2 else "2-4 mm"),
                   side(r["side"]), r["supply"], r["pkg"], r["vclass"]) for r in rs)
    print("  %s (%s): %d caps" % (m["ref"], side(m["layer"]), len(rs)))
    for k, v in sorted(grp.items()):
        print("     %-12s %-3s %-12s %-5s %-7s x%d" % (k + (v,)))
    cc = Counter(k for r in rs for k, _ in r["conn"])
    tl = [v for r in rs for k, v in r["conn"] if k == "track"]
    print("     pad connections:", dict(cc), "track lengths %.2f-%.2f mm" % (min(tl), max(tl)) if tl else "")
out["caps"] = [{k: v for k, v in r.items() if k != "pads"} for r in cap_recs]


def mmm(xs):
    xs = [x for x in xs if x is not None]
    return "-" if not xs else "%.2f / %.2f / %.2f (n %d)" % (min(xs), statistics.median(xs), max(xs), len(xs))


print("== part 2d: DRAM caps by value class: pad->nearest same-net ball, centre->field edge (neg = inside), pad->ball's via")
for m in mems:
    rs = [r for r in cap_recs if r["mem"] == m["ref"]]
    for cls in sorted({(r["supply"], r["vclass"], r["pkg"]) for r in rs}):
        q = [r for r in rs if (r["supply"], r["vclass"], r["pkg"]) == cls]
        hows = Counter((r["path_how"] or "none").split(" (")[0] for r in q)
        print("  %s %-10s %-6s %-5s pad-ball %s | centre-edge %s | copper to ball via %s %s | sides %s" % (
            m["ref"], cls[0], cls[1], cls[2], mmm([r["pad_to_ball"] for r in q]), mmm([r["dist_box"] for r in q]),
            mmm([r["path_to_ball_via"] for r in q]), dict(hows), dict(Counter(side(r["side"]) for r in q))))

print("== part 2b: L6 (bottom) DDR tracks inside each DRAM field, and caps near pair copper")
dram_b = []
for m in mems:
    segs = [t for t in dump["tracks"] if t["layer"] == "BOTTOM" and DDRNET(t["net"]) and
            (inside(m["ref"], t["s"]) or inside(m["ref"], t["e"]))]
    kinds = Counter("DQS/CK" if t["net"] in PAIRNET else ("DQ/DM" if re.search(r"DQ|DM", t["net"]) else "addr/cmd") for t in segs)
    near = []
    for r in cap_recs:
        if r["mem"] != m["ref"] or r["side"] != "BOTTOM":
            continue
        for p in r["pads"]:
            for t in dump["tracks"]:
                if t["net"] in PAIRNET and t["layer"] in p["layers"] and min(math.dist(t["s"], p["at"]), math.dist(t["e"], p["at"])) < 6:
                    n = max(2, int(math.dist(t["s"], t["e"]) / 0.01))
                    d = min(pad_dist(p, (t["s"][0] + (t["e"][0] - t["s"][0]) * i / n, t["s"][1] + (t["e"][1] - t["s"][1]) * i / n))
                            for i in range(n + 1)) - t["w"] / 2
                    near.append((d, "track " + ls(t["layer"]), r["ref"]))
            for v in dump["vias"]:
                if v["net"] in PAIRNET and math.dist(v["at"], p["at"]) < 6:
                    near.append((pad_dist(p, v["at"]) - v["w"] / 2, "via", r["ref"]))
    near.sort()
    rec = {"mem": m["ref"], "l6_ddr_segments_in_field": len(segs), "kinds": dict(kinds),
           "l6_ddr_length_in_field": round(sum(math.dist(t["s"], t["e"]) for t in segs), 1),
           "bottom_caps_under_field": sum(1 for r in cap_recs if r["mem"] == m["ref"] and r["side"] == "BOTTOM" and r["under"]),
           "nearest_bottom_cap_to_pair": [(round(d, 3), k) for d, k, _ in near[:3]]}
    dram_b.append(rec)
    print("  %s: bottom caps under field %d; %d L6 DDR segments touching the field (%s, %.1f mm); nearest bottom-cap pad edge to DQS/CK copper edge: %s" % (
        m["ref"], rec["bottom_caps_under_field"], len(segs), dict(kinds), rec["l6_ddr_length_in_field"],
        ", ".join("%.3f mm (%s)" % (d, k) for d, k, _ in near[:3]) or "none within 6 mm"))
out["dram_l6"] = dram_b

print("== part 2c: DRAM supply / ground balls and their vias (copper path on the pad layer ≤ 1.0 mm)")
balls_via = []
for m in mems:
    for kind, test in (("ground", GND), ("VCC_DDR", lambda n: n == "VCC_DDR"), ("other supply", lambda n: n in SUP and n != "VCC_DDR")):
        bs = [p for p in m["pads"] if test(p["net"])]
        if not bs:
            continue
        used, none = defaultdict(set), 0
        for p in bs:
            vs = [q for q, d in BV[m["ref"]].get(p["n"], []) if d <= 1.0]
            for q in vs:
                used[q].add(p["n"])
            none += not vs
        per = Counter(len(v) for v in used.values())
        rec = {"mem": m["ref"], "kind": kind, "balls": len(bs), "vias": len(used), "balls_per_via": dict(sorted(per.items())),
               "balls_without": none}
        balls_via.append(rec)
        print("  %s %-12s balls %2d, vias reached %2d, vias by balls served %s, balls with no via ≤1 mm %d" % (
            m["ref"], kind, len(bs), len(used), dict(sorted(per.items())), none))
out["balls_via"] = balls_via

# ------------------------------------------------------------------ part 3: SoC
print("== part 3: SoC back side")
P_SOC = 0.65
near_soc = [f for f in two if box_dist(soc["ref"], f["at"]) <= 3.0]
bcaps = [f for f in near_soc if f["layer"] == "BOTTOM" and any(GND(p["net"]) for p in f["pads"])]
balls = {p["n"]: p for p in soc["pads"]}
soc3 = []
for name, pn in sorted(pairs.items()):
    if not any(r["pair"] == name for r in res1):
        continue
    d = min(math.dist(balls[pn[pol][0]]["at"], p["at"]) for pol in "PN" for f in bcaps for p in f["pads"])
    ring = min(min(r, c, 27 - r, 27 - c) + 1 for r, c in (ball_rc(pn[pol][0]) for pol in "PN"))
    soc3.append({"pair": name, "balls": [pn["P"][0], pn["N"][0]], "ring": ring, "nearest_cap_pad_pitches": round(d / P_SOC, 2)})
    print("  %-6s balls %s/%s (ring %d): nearest back-side cap pad centre %.2f pitches (%.2f mm)" % (
        name, pn["P"][0], pn["N"][0], ring, d / P_SOC, d))
l6 = [t for t in dump["tracks"] if t["layer"] == "BOTTOM" and DDRNET(t["net"]) and
      (inside(soc["ref"], t["s"], 3.0) or inside(soc["ref"], t["e"], 3.0))]


def box_seg(bx, t):
    n = max(2, int(math.dist(t["s"], t["e"]) / 0.02))
    best = 1e9
    for i in range(n + 1):
        q = (t["s"][0] + (t["e"][0] - t["s"][0]) * i / n, t["s"][1] + (t["e"][1] - t["s"][1]) * i / n)
        best = min(best, math.hypot(max(bx[0] - q[0], 0, q[0] - bx[2]), max(bx[1] - q[1], 0, q[1] - bx[3])))
    return best - t["w"] / 2


cnt = 0
for f in bcaps:
    bx = cap_box(f)
    if any(box_seg(bx, t) <= P_SOC for t in l6 if min(math.dist(t["s"], f["at"]), math.dist(t["e"], f["at"])) < 6):
        cnt += 1
in_field = sum(1 for f in bcaps if inside(soc["ref"], f["at"]))
l6_in = [t for t in l6 if inside(soc["ref"], t["s"]) or inside(soc["ref"], t["e"])]
print("  back-side caps (one pad on ground) within 3 mm of the SoC field: %d (%d inside the field); L6 DDR segments within 3 mm: %d"
      " (inside the field %d, %.1f mm); caps whose box is within one pitch of an L6 DDR track: %d; courtyards from the import: %d/%d" % (
          len(bcaps), in_field, len(l6), len(l6_in), sum(math.dist(t["s"], t["e"]) for t in l6_in), cnt,
          sum(1 for f in bcaps if f.get("crt")), len(bcaps)))
# SoC VCC_DDR caps by class
sball = [p for p in soc["pads"] if p["net"] == "VCC_DDR"]
sc = []
for f in [f for f in near_soc if any(GND(p["net"]) for p in f["pads"]) and any(p["net"] == "VCC_DDR" for p in f["pads"])]:
    sp = next(p for p in f["pads"] if p["net"] == "VCC_DDR")
    c = ((f["pads"][0]["at"][0] + f["pads"][1]["at"][0]) / 2, (f["pads"][0]["at"][1] + f["pads"][1]["at"][1]) / 2)
    sc.append({"ref": f["ref"], "vclass": vclass(f), "pkg": pkg(f), "side": f["layer"], "under": inside(soc["ref"], c),
               "pad_to_ball": min(math.dist(sp["at"], b["at"]) for b in sball), "dist_box": box_dist(soc["ref"], c),
               "conn": pad_conn(f, sp)[0], "pads": f["pads"]})
for cls in sorted({(r["vclass"], r["pkg"]) for r in sc}):
    q = [r for r in sc if (r["vclass"], r["pkg"]) == cls]
    print("  SoC VCC_DDR %-6s %-5s n %d, sides %s, under field %d: pad->nearest VCC_DDR ball %s | centre->field edge %s | supply pad %s" % (
        cls[0], cls[1], len(q), dict(Counter(side(r["side"]) for r in q)), sum(r["under"] for r in q),
        mmm([r["pad_to_ball"] for r in q]), mmm([r["dist_box"] for r in q]), dict(Counter(r["conn"] for r in q))))
out["soc"] = {"pairs": soc3, "back_caps": len(bcaps), "back_caps_in_field": in_field, "l6_ddr_segments": len(l6),
              "l6_ddr_segments_in_field": len(l6_in), "caps_near_l6_ddr": cnt,
              "vcc_ddr_caps": [{k: v for k, v in r.items() if k != "pads"} for r in sc]}
out["soc_vcc_caps_pads"] = [r["pads"] for r in sc]

# ------------------------------------------------------------------ part 4: empty middle columns
print("== part 4: DRAM empty middle columns")
mid = []
SUPN = lambda n: bool(re.match(r"(VCC|VDD|VPP|VREF)", n or ""))
for m in mems:
    cols = F[m["ref"]]["cols"]
    gaps = [(a, b) for a, b in zip(cols, cols[1:]) if b - a > 1]
    if not gaps:
        continue
    a, b = gaps[0]
    y0, y1 = F[m["ref"]]["box"][1], F[m["ref"]]["box"][3]

    def in_strip(q, a=a, b=b, y0=y0, y1=y1, ref=m["ref"]):
        c, r = F[ref]["inv"](q)
        return a + 0.5 <= c <= b - 0.5 and y0 <= r <= y1
    vs = [v for v in dump["vias"] if in_strip(v["at"])]
    vk = Counter("ground" if GND(v["net"]) else "supply" if SUPN(v["net"]) else "signal" for v in vs)
    sig = Counter("DQS/CK" if v["net"] in PAIRNET else "DQ/DM" if re.search(r"DQ|DM", v["net"]) else "addr/cmd/other"
                  for v in vs if not GND(v["net"]) and not SUPN(v["net"]))
    cp = Counter(side(f["layer"]) for f in two for p in f["pads"] if in_strip(p["at"]))
    rec = {"mem": m["ref"], "empty_cols": list(range(a + 2, b + 1)), "vias": dict(vk), "signal_vias": dict(sig),
           "two_pad_part_pads": dict(cp)}
    mid.append(rec)
    print("  %s: empty columns %s: vias %s (signal: %s); 2-pad part pads in the strip %s" % (
        m["ref"], rec["empty_cols"], dict(vk), dict(sig), dict(cp)))
out["middle"] = mid
out["cap_pads"] = {r["ref"]: r["pads"] for r in cap_recs}
json.dump(out, open(OUT, "w", encoding="utf-8"))
