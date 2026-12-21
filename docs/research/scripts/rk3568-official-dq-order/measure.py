"""Order inversions of the DDR data byte groups on an official board (dump of dump_ddr.py), with the definition of the
fan-out tool (`_orders` in Tools/KiCadDesignTools/planning/fanout/product.py on origin/integration/fanout-tools):

  SoC end: the byte's lines where they leave the SoC ball field, read clockwise round the field centre (top view),
  cut at the widest angular gap; memory end: the same lines where they enter the memory's ball field, read clockwise
  and then reversed (counter-clockwise); inversions = pairs of lines whose order differs between the two lists.

The tool takes its points from the fan-out model's stub ends at the field rim; on a routed board there are no stubs,
so here the point is where the copper path (shortest path along the net's copper, SoC pad -> memory pad) crosses the
field box (ball-centre box of the package, grown by half a pitch, in the package's own frame). Board coordinates,
seen from the top, for both ends (the tool uses the package frame; the two agree for a part on the top side and
the board frame is the one that tests planarity in the top view for a part on the bottom side too).

Usage: python -I measure.py <dump.json> <pins.json> <memtype: ddr3|ddr4|lp4> <out.json>
Prints a table per (byte, memory); writes the details as JSON."""
import heapq
import json
import math
import re
import sys
from collections import defaultdict

dump = json.load(open(sys.argv[1], encoding="utf-8"))
PINS = {p["ball"]: p for p in json.load(open(sys.argv[2], encoding="utf-8"))}
MEM = sys.argv[3]
OUT = sys.argv[4]
# optional: grow the boxes by mm (SoC all round; memory across columns, along rows), to compare with the
# 2026-12-04 EVB1 study, which used a 21 x 21 mm SoC box and a 10 x 16 mm memory box
GROW = [float(v) for v in sys.argv[5].split(",")] if len(sys.argv) > 5 else [0.0, 0.0, 0.0]

ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()

# memory ballouts, x16 parts (JEDEC). DDR3 96-ball checked against our board's U2/U3 nets (from the part's symbol);
# DDR4 96-ball checked against the EVB1 schematic text (see note). Function -> (lane, kind, index)
DDR3_X16 = {"E3": "DQL0", "F7": "DQL1", "F2": "DQL2", "F8": "DQL3", "H3": "DQL4", "H8": "DQL5", "G2": "DQL6", "H7": "DQL7",
            "E7": "DML", "F3": "DQSL_P", "G3": "DQSL_N",
            "D7": "DQU0", "C3": "DQU1", "C8": "DQU2", "C2": "DQU3", "A7": "DQU4", "A2": "DQU5", "B8": "DQU6", "A3": "DQU7",
            "D3": "DMU", "C7": "DQSU_P", "B7": "DQSU_N"}
DDR4_X16 = {"G2": "DQL0", "F7": "DQL1", "H3": "DQL2", "H7": "DQL3", "H2": "DQL4", "H8": "DQL5", "J3": "DQL6", "J7": "DQL7",
            "E7": "DML", "G3": "DQSL_P", "F3": "DQSL_N",
            "A3": "DQU0", "B8": "DQU1", "C3": "DQU2", "C7": "DQU3", "C2": "DQU4", "C8": "DQU5", "D3": "DQU6", "D7": "DQU7",
            "E2": "DMU", "B7": "DQSU_P", "A7": "DQSU_N"}
BALLOUT = {"ddr3": DDR3_X16, "ddr4": DDR4_X16}.get(MEM)


def ball_rc(name):
    m = re.fullmatch(r"([A-Z]+)(\d+)", name or "")
    if not m or m.group(1) not in ROWS:
        return None
    return ROWS.index(m.group(1)), int(m.group(2)) - 1


# ------------------------------------------------------------------ package frames (similarity fit, reflection tried)
def fit_frame(pads):
    src, dst = [], []
    for p in pads:
        rc = ball_rc(p["n"])
        if rc:
            src.append((rc[1], rc[0]))       # (col, row) grid units
            dst.append(tuple(p["at"]))
    # general affine fit (grid col, row) -> board (x, y): handles rotation, mirroring (bottom side) and a row pitch
    # that differs from the column pitch (200-ball LPDDR4)
    import numpy as np
    A = np.array([[c, r, 1.0] for c, r in src])
    X = np.array(dst)
    M, *_ = np.linalg.lstsq(A, X, rcond=None)          # 3 x 2
    L = M[:2].T                                          # 2 x 2 linear part
    t = M[2]
    Li = np.linalg.inv(L)
    fwd = lambda q: tuple(L @ np.array(q, float) + t)
    inv = lambda q: tuple(Li @ (np.array(q, float) - t))
    res = max(math.dist(fwd(q), d) for q, d in zip(src, dst))
    best = {"res": res, "pitch": (float(np.hypot(*L[:, 0])), float(np.hypot(*L[:, 1]))),
            "rot": math.degrees(math.atan2(L[1, 0], L[0, 0])), "refl": bool(np.linalg.det(L) < 0), "inv": inv, "fwd": fwd}
    cs = [c for c, r in src]
    rs = [r for c, r in src]
    best["box"] = (min(cs) - 0.5, min(rs) - 0.5, max(cs) + 0.5, max(rs) + 0.5)
    best["centre"] = best["fwd"](((min(cs) + max(cs)) / 2, (min(rs) + max(rs)) / 2))
    return best


fps = dump["footprints"]
soc = next(f for f in fps if len(f["pads"]) >= 630)
DATA_NET = lambda n: bool(n) and bool(re.search(r"DQ|DM", n)) and "VREF" not in n
mems = [f for f in fps if f is not soc and sum(1 for p in f["pads"] if DATA_NET(p["net"])) >= 6]
frames = {f["ref"]: fit_frame(f["pads"]) for f in [soc] + mems}
for f in [soc] + mems:
    fr = frames[f["ref"]]
    gx, gy = (GROW[0], GROW[0]) if f is soc else (GROW[1], GROW[2])
    x0, y0, x1, y1 = fr["box"]
    px, py = fr["pitch"]
    fr["box"] = (x0 - gx / px, y0 - gy / py, x1 + gx / px, y1 + gy / py)
for f in [soc] + mems:
    fr = frames[f["ref"]]
    print("%s %s pads %d pitch %s rot %.1f refl %s fit residual %.4f" % (f["ref"], f["layer"], len(f["pads"]), fr["pitch"],
                                                                          fr["rot"], fr["refl"], fr["res"]))
    assert fr["res"] < 0.02, f["ref"]


def inside(ref, q):
    c, r = frames[ref]["inv"](q)
    x0, y0, x1, y1 = frames[ref]["box"]
    return x0 <= c <= x1 and y0 <= r <= y1


def crossing(ref, a, b):
    """The point where segment a (inside) -> b (outside) leaves ref's box (bisection; the box is convex)."""
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        q = (a[0] + (b[0] - a[0]) * m, a[1] + (b[1] - a[1]) * m)
        if inside(ref, q):
            lo = m
        else:
            hi = m
    return (a[0] + (b[0] - a[0]) * lo, a[1] + (b[1] - a[1]) * lo)


# ------------------------------------------------------------------ copper graph per net
LAYERS = dump["layers"]
LIDX = {l: i for i, l in enumerate(LAYERS)}


def seg_dist(p, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    q = (ax + t * dx, ay + t * dy)
    return math.dist(p, q), t


class Graph:
    def __init__(self, net):
        self.net = net
        self.nodes = []          # (layer, x, y, kind)
        self.adj = defaultdict(list)
        tr = [t for t in dump["tracks"] if t["net"] == net]
        vi = [v for v in dump["vias"] if v["net"] == net]
        pads = [(f["ref"], p) for f in fps for p in f["pads"] if p["net"] == net]
        # points on each layer that segments must be split at
        pts = defaultdict(list)
        for t in tr:
            pts[t["layer"]] += [tuple(t["s"]), tuple(t["e"])]
        for v in vi:
            for l in LAYERS[LIDX[v["layers"][0]]: LIDX[v["layers"][1]] + 1]:
                pts[l].append(tuple(v["at"]))
        node_of = {}

        def node(l, q, kind="pt"):
            k = (l, round(q[0], 3), round(q[1], 3))
            if k not in node_of:
                node_of[k] = len(self.nodes)
                self.nodes.append((l, q[0], q[1], kind))
            return node_of[k]

        def link(i, j, w):
            self.adj[i].append((j, w))
            self.adj[j].append((i, w))
        for t in tr:
            a, b = tuple(t["s"]), tuple(t["e"])
            cut = [(0.0, a), (1.0, b)]
            for q in pts[t["layer"]]:
                d, s = seg_dist(q, a, b)
                if d < 0.01 and 1e-6 < s < 1 - 1e-6:
                    cut.append((s, (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)))
            cut.sort()
            for (s0, p0), (s1, p1) in zip(cut, cut[1:]):
                link(node(t["layer"], p0), node(t["layer"], p1), math.dist(p0, p1))
        ends = defaultdict(list)
        for (l, x, y), i in list(node_of.items()):
            ends[l].append((i, (x, y)))
        # merge near points on one layer (track ends meeting within 0.01 mm)
        for l, lst in ends.items():
            for ii in range(len(lst)):
                for jj in range(ii + 1, len(lst)):
                    if math.dist(lst[ii][1], lst[jj][1]) < 0.01:
                        link(lst[ii][0], lst[jj][0], 0.0)
        self.vias = []
        for v in vi:
            span = LAYERS[LIDX[v["layers"][0]]: LIDX[v["layers"][1]] + 1]
            vn = [node(l, tuple(v["at"]), "via") for l in span]
            for x in vn[1:]:
                link(vn[0], x, 0.0)
            for l, x in zip(span, vn):
                for i, q in ends.get(l, []):
                    if i != x and math.dist(q, v["at"]) <= v["w"] / 2 + 0.01:
                        link(x, i, math.dist(q, v["at"]))
            self.vias.append(vn)
        self.pad_node = {}
        for ref, p in pads:
            r = max(p["size"] or [0.3]) / 2 + 0.01
            for l in p["layers"]:
                pn = node(l, tuple(p["at"]), "pad")
                self.pad_node[(ref, p["n"], l)] = pn
                for i, q in ends.get(l, []):
                    if i != pn and math.dist(q, p["at"]) <= r:
                        link(pn, i, math.dist(q, p["at"]))
                for vn in self.vias:
                    vl = [x for x in vn if self.nodes[x][0] == l]
                    for x in vl:
                        if math.dist(self.nodes[x][1:3], p["at"]) <= r:
                            link(pn, x, math.dist(self.nodes[x][1:3], p["at"]))

    def pad(self, ref, n):
        return [v for k, v in self.pad_node.items() if k[0] == ref and k[1] == n]

    def path(self, src, dst):
        dist = {s: 0.0 for s in src}
        prev = {}
        h = [(0.0, s) for s in src]
        dst = set(dst)
        while h:
            d, u = heapq.heappop(h)
            if d > dist.get(u, 1e18):
                continue
            if u in dst:
                out = [u]
                while out[-1] in prev:
                    out.append(prev[out[-1]])
                return out[::-1], d
            for v, w in self.adj[u]:
                nd = d + w
                if nd < dist.get(v, 1e18) - 1e-12:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(h, (nd, v))
        return None, None


# ------------------------------------------------------------------ the byte groups at the SoC
def type_name(ball):
    """The SoC ball's name for this memory type."""
    funcs = PINS[ball]["funcs"]
    want = {"ddr3": "DDR3_", "ddr4": "DDR4_", "lp4": "LPDDR4_"}[MEM]
    for f in funcs:
        if f.startswith(want):
            return f
    return None


def ddr3_byte(ball):
    for f in PINS[ball]["funcs"]:
        m = re.fullmatch(r"DDR3_(?:DQ(\d+)|DM(\d)|DQS(\d)[PN])", f)
        if m:
            return int(m.group(1)) // 8 if m.group(1) else int(m.group(2) or m.group(3))
        if f.startswith("DDR3_ECC_"):
            return "ecc"
    return None


def kind_index(name):
    """(kind, index within byte) of a SoC type name or a memory function: kind DQ / DM / DQS_P / DQS_N."""
    if name is None:
        return None
    if "DQS" in name:
        pn = "P" if re.search(r"(P|_t)(_[AB])?$", name) else "N"
        return ("DQS_" + pn, 0)
    if re.search(r"DM|DBI", name):
        return ("DM", 0)
    m = re.search(r"DQ[LU]?(\d+)", name)
    if m:
        i = int(m.group(1))
        if MEM == "ddr3" and name.startswith("DDR3_") and "ECC" not in name:
            i %= 8
        return ("DQ", i)
    return None


soc_ball_net = {p["n"]: p["net"] for p in soc["pads"] if p["n"]}
groups = defaultdict(list)       # byte -> [soc ball]
for b, net in soc_ball_net.items():
    if b not in PINS:
        continue
    by = ddr3_byte(b)
    if by is None or not net or not re.search(r"DQ|DM", net) or "VREF" in net:
        continue
    groups[by].append(b)


def clockwise(items, centre):
    """[(net, pos)] round centre clockwise (top view, y down), cut at the widest gap (as `_clockwise`)."""
    if not items:
        return []
    ang = lambda p: math.atan2(p[0] - centre[0], -(p[1] - centre[1])) % (2 * math.pi)
    key = sorted(items, key=lambda s: (ang(s[1]), s[0]))
    a = [ang(s[1]) for s in key]
    gaps = [((a[(i + 1) % len(a)] - a[i]) % (2 * math.pi) or (2 * math.pi if len(a) == 1 else 0.0), i) for i in range(len(a))]
    cut = max(gaps, key=lambda g: (g[0], -g[1]))[1] + 1
    return key[cut:] + key[:cut]


def inversions(seq, wanted):
    rank = {n: i for i, n in enumerate(wanted)}
    r = [rank[n] for n in seq if n in rank]
    return sum(1 for i in range(len(r)) for j in range(i + 1, len(r)) if r[i] > r[j])


def inv_pairs(seq, wanted):
    rank = {n: i for i, n in enumerate(wanted)}
    s = [n for n in seq if n in rank]
    return [(s[i], s[j]) for i in range(len(s)) for j in range(i + 1, len(s)) if rank[s[i]] > rank[s[j]]]


def tool_swap(order, wanted, movable):
    """The tool's swap inside a byte: the movable nets, in the places they hold, sorted by their rank in `wanted`."""
    rank = {n: i for i, n in enumerate(wanted)}
    idx = [i for i, n in enumerate(order) if n in rank and n in movable]
    new = list(order)
    for i, n in zip(idx, sorted((order[i] for i in idx), key=rank.get)):
        new[i] = n
    return new


# ------------------------------------------------------------------ per net: path, exits, layers, vias
def poly_of(G, nodes):
    return [(G.nodes[i][0], (G.nodes[i][1], G.nodes[i][2])) for i in nodes]


def analyse(net, soc_ball, mref, mball):
    G = Graph(net)
    s = G.pad(soc["ref"], soc_ball)
    t = G.pad(mref, mball)
    nodes, length = G.path(s, t)
    if nodes is None:
        return None
    P = poly_of(G, nodes)
    # SoC exit: first leaving of the SoC box from the SoC pad
    exit_pt = exit_layer = None
    for (l0, a), (l1, b) in zip(P, P[1:]):
        if inside(soc["ref"], a) and not inside(soc["ref"], b):
            exit_pt, exit_layer = crossing(soc["ref"], a, b), l0
            break
    # memory entry: last entering of the memory box before its pad (walk back from the pad)
    entry_pt = entry_layer = None
    for (l1, b), (l0, a) in zip(P[::-1], P[::-1][1:]):
        if inside(mref, b) and not inside(mref, a):
            entry_pt, entry_layer = crossing(mref, b, a), l1
            break
    vias = []
    for (l0, a), (l1, b) in zip(P, P[1:]):
        if l0 != l1:
            where = "soc" if inside(soc["ref"], a) else (mref if inside(mref, a) else "between")
            vias.append({"from": l0, "to": l1, "where": where})
    # merge consecutive layer changes at the same point (a through via crossed several layers)
    vv = []
    for v in vias:
        if vv and vv[-1]["to"] == v["from"] and vv[-1]["where"] == v["where"] and vv[-1].get("open"):
            vv[-1]["to"] = v["to"]
        else:
            vv.append(dict(v, open=True))
    seq_layers = []
    for l, q in P:
        if not seq_layers or seq_layers[-1] != l:
            seq_layers.append(l)
    # count real vias: a layer change is one via; drop intermediate layers of the same via (no track there)
    used = []
    for (l0, a), (l1, b) in zip(P, P[1:]):
        if l0 == l1 and math.dist(a, b) > 1e-6:
            if not used or used[-1] != l0:
                used.append(l0)
    nvia = max(0, len(used) - 1)
    # where each layer change happens: SoC field, between the fields, this memory's field, another memory's field
    via_at = []
    cur = None
    for (l0, a), (l1, b) in zip(P, P[1:]):
        if l0 == l1 and math.dist(a, b) > 1e-6:
            if cur is not None and l0 != cur:
                if inside(soc["ref"], a):
                    w = "soc"
                elif inside(mref, a):
                    w = "mem"
                elif any(inside(o["ref"], a) for o in mems if o["ref"] != mref):
                    w = "other mem"
                else:
                    w = "between"
                via_at.append(w)
            cur = l0
    return {"net": net, "soc_ball": soc_ball, "mem": mref, "mem_ball": mball, "length": round(length, 3),
            "exit": exit_pt, "exit_layer": exit_layer, "entry": entry_pt, "entry_layer": entry_layer,
            "layers": used, "vias": nvia, "via_at": via_at, "poly": [(l, [round(q[0], 4), round(q[1], 4)]) for l, q in P]}


# ------------------------------------------------------------------ projected crossings of two paths
def seg_x(p1, p2, p3, p4):
    d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
    if abs(d) < 1e-12:
        return None
    t = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
    u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
    if 0 < t < 1 and 0 < u < 1:
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))
    return None


def crossings_of(A, B, mref):
    out = []
    pa, pb = A["poly"], B["poly"]
    for (la, a0), (la1, a1) in zip(pa, pa[1:]):
        if la != la1 or a0 == a1:
            continue
        for (lb, b0), (lb1, b1) in zip(pb, pb[1:]):
            if lb != lb1 or b0 == b1:
                continue
            q = seg_x(a0, a1, b0, b1)
            if q:
                where = "soc field" if inside(soc["ref"], q) else ("memory field" if inside(mref, q) else "between")
                out.append({"layers": (la, lb), "where": where})
    return out


# ------------------------------------------------------------------ memory functions
def mem_function(ball):
    return BALLOUT.get(ball) if BALLOUT else None


results = []
for by in sorted(groups, key=str):
    balls = groups[by]
    nets = {soc_ball_net[b]: b for b in balls}
    for m in mems:
        mp = {p["net"]: p["n"] for p in m["pads"] if p["net"] in nets}
        if len(mp) < 6:
            continue
        lines = []
        for net, sb in sorted(nets.items()):
            if net not in mp:
                continue
            r = analyse(net, sb, m["ref"], mp[net])
            if r is None:
                print("  no copper path", net, m["ref"])
                continue
            r["soc_name"] = type_name(sb)
            r["mem_func"] = mem_function(mp[net])
            lines.append(r)
        ok = [r for r in lines if r["exit"] and r["entry"]]
        soc_order = [n for n, _ in clockwise([(r["net"], r["exit"]) for r in ok], frames[soc["ref"]]["centre"])]
        mem_cw = [n for n, _ in clockwise([(r["net"], r["entry"]) for r in ok], frames[m["ref"]]["centre"])]
        wanted = mem_cw[::-1]
        inv = inversions(soc_order, wanted)
        # DQS as one line: keep P, drop N
        n_of = {r["net"]: kind_index(r["soc_name"]) for r in ok}
        one = lambda seq: [n for n in seq if not (n_of.get(n) and n_of[n][0] == "DQS_N")]
        inv1 = inversions(one(soc_order), one(wanted))
        # nominal mapping (no swap inside the byte): memory ball with function (kind, i) takes the SoC net whose
        # type name has the same (kind, i); the byte -> memory lane assignment stays as built
        nominal = None
        swapped = []
        lanes = sorted({r["mem_func"][:3] if r["mem_func"] else "?" for r in ok})
        if BALLOUT and all(r["mem_func"] for r in ok):
            by_ki = {}
            for r in ok:
                by_ki[kind_index(r["soc_name"])] = r["net"]
            ball_nominal = {}
            for r in ok:
                f = r["mem_func"]
                ki = kind_index(f)
                ball_nominal[r["net"]] = by_ki.get(ki)
                if kind_index(r["soc_name"]) != ki:
                    swapped.append({"net": r["net"], "soc_name": r["soc_name"], "mem_ball": r["mem_ball"], "mem_func": f})
            if None not in ball_nominal.values():
                wanted_nom = [ball_nominal[n] for n in wanted]
                inv_nom = inversions(soc_order, wanted_nom)
                inv_nom1 = inversions(one(soc_order), one(wanted_nom))
                movable = {r["net"] for r in ok if n_of[r["net"]][0] == "DQ"}
                tool_from_nom = inversions(tool_swap(soc_order, wanted_nom, movable), wanted_nom)
                tool_from_built = inversions(tool_swap(soc_order, wanted, movable), wanted)
                nominal = {"wanted": wanted_nom, "inversions": inv_nom, "inversions_dqs_one": inv_nom1,
                           "tool_swap_from_nominal": tool_from_nom, "tool_swap_from_built": tool_from_built}
        pairs = inv_pairs(soc_order, wanted)
        by_net = {r["net"]: r for r in ok}
        how = []
        for a, b in pairs:
            xs = crossings_of(by_net[a], by_net[b], m["ref"])
            how.append({"pair": [a, b], "crossings": xs})
        kinds = {r["net"]: n_of[r["net"]][0] for r in ok}
        comp = defaultdict(int)
        for a, b in pairs:
            ka, kb = kinds[a], kinds[b]
            if {ka, kb} == {"DQS_P", "DQS_N"}:
                comp["DQS P-N"] += 1
            elif ka == "DQ" and kb == "DQ":
                comp["DQ-DQ"] += 1
            elif "DQ" in (ka, kb):
                comp["DQ-" + ("DM" if "DM" in (ka, kb) else "DQS")] += 1
            else:
                comp["DM-DQS"] += 1
        lp = defaultdict(int)
        for h in how:
            for x in {"/".join(sorted(c["layers"])) for c in h["crossings"]}:
                lp[x] += 1
        rec = {"composition": dict(comp), "crossing_layers": dict(lp), "byte": by, "mem": m["ref"], "mem_layer": m["layer"], "lanes": lanes, "n_lines": len(ok),
               "missing": [r["net"] for r in lines if not (r["exit"] and r["entry"])],
               "soc_order": soc_order, "wanted": wanted, "inversions": inv, "inversions_dqs_one": inv1,
               "nominal": nominal, "swapped": swapped, "pairs": how,
               "lines": [{k: v for k, v in r.items() if k != "poly"} for r in lines]}
        results.append(rec)
        lay = defaultdict(int)
        for r in ok:
            lay["+".join(r["layers"])] += 1
        vc = defaultdict(int)
        for r in ok:
            vc[r["vias"]] += 1
        print("byte %-3s %-6s %-6s lanes %-8s lines %2d  swapped %2d  inv %3s (DQS one %3s)  nominal %s  layers %s  vias/line %s"
              % (by, m["ref"], m["layer"], ",".join(lanes), len(ok), len(swapped), inv, inv1,
                 (nominal and "%d (one %d; tool swap from nominal %d, from built %d)" % (
                     nominal["inversions"], nominal["inversions_dqs_one"], nominal["tool_swap_from_nominal"],
                     nominal["tool_swap_from_built"])), dict(lay), dict(vc)))
        cat = defaultdict(int)
        for h in how:
            if not h["crossings"]:
                cat["no projected crossing"] += 1
            else:
                for x in {(c["where"], "same layer" if c["layers"][0] == c["layers"][1] else "different layers") for c in h["crossings"]}:
                    cat["%s, %s" % x] += 1
        va = defaultdict(int)
        for r in ok:
            va["/".join(r["via_at"]) or "none"] += 1
        print("      via places per line:", dict(va))
        print("      inverted pairs by where their paths cross:", dict(cat))
        print("      inverted pairs by kind:", dict(comp), " layer pairs at the crossings:", dict(lp))
json.dump(results, open(OUT, "w", encoding="utf-8"), indent=1)
