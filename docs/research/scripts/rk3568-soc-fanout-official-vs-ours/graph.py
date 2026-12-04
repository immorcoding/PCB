"""Copper connectivity of one normalized board (norm.py output): nodes are track ends, vias, ball pads and part pads;
edges are track pieces (length, layer, width, geometry) and zero-length joins. Same-net joins only."""
import collections, heapq, math

P = 0.65
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
EDGE = 9.1            # ball field edge: outer ball centre 8.775 + half pitch
TOL = 0.004


def ball_rc(name):
    i = 0
    while not name[i].isdigit():
        i += 1
    return ROWS.index(name[:i]), int(name[i:]) - 1


def ring_of(name):
    r, c = ball_rc(name)
    return 1 + min(r, c, 27 - r, 27 - c)


def site_of(x, y, tol=0.03):
    i, j = x / P + 14, y / P + 14
    if abs(i - round(i)) * P > tol or abs(j - round(j)) * P > tol:
        return None
    return int(round(i)), int(round(j))


def seg_pt(p, a, b):
    ux, uy = b[0] - a[0], b[1] - a[1]
    L = ux * ux + uy * uy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / L))
    q = (a[0] + t * ux, a[1] + t * uy)
    return math.dist(p, q), t, q


def seg_seg(a, b, c, d):
    """distance between segments ab and cd"""
    def inter(p1, p2, p3, p4):
        def cr(o, a, b):
            return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        d1, d2, d3, d4 = cr(p3, p4, p1), cr(p3, p4, p2), cr(p1, p2, p3), cr(p1, p2, p4)
        return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))
    if inter(a, b, c, d):
        return 0.0
    return min(seg_pt(a, c, d)[0], seg_pt(b, c, d)[0], seg_pt(c, a, b)[0], seg_pt(d, a, b)[0])


class Grid:
    def __init__(self, cell=0.5):
        self.c = cell
        self.g = collections.defaultdict(list)

    def add_box(self, x0, y0, x1, y1, item):
        c = self.c
        for i in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for j in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1):
                self.g[(i, j)].append(item)

    def near(self, x0, y0, x1, y1):
        c = self.c
        seen = set()
        for i in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for j in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1):
                for it in self.g.get((i, j), ()):
                    if id(it) not in seen:
                        seen.add(id(it))
                        yield it


class Board:
    def __init__(self, d):
        self.d = d
        self.nodes = []          # (kind, layer, x, y, ref)
        self.adj = collections.defaultdict(list)
        self.net_of = []
        self.ptgrid = collections.defaultdict(lambda: Grid(0.25))   # (net, layer) -> track-end nodes
        self.build()

    def node(self, kind, layer, x, y, ref, net):
        self.nodes.append((kind, layer, x, y, ref))
        self.net_of.append(net)
        return len(self.nodes) - 1

    def end_node(self, net, layer, p):
        g = self.ptgrid[(net, layer)]
        for n in g.near(p[0] - TOL, p[1] - TOL, p[0] + TOL, p[1] + TOL):
            k = n[0]
            if math.dist(p, self.nodes[k][2:4]) <= TOL:
                return k
        k = self.node("end", layer, p[0], p[1], None, net)
        g.add_box(p[0], p[1], p[0], p[1], [k])
        return k

    def edge(self, u, v, w, info):
        self.adj[u].append((v, w, info))
        self.adj[v].append((u, w, info))

    def build(self):
        d = self.d
        self.ball_node = {}
        self.tracks = [t for t in d["tracks"] if t["net"]]
        segs_by = collections.defaultdict(lambda: Grid(0.5))
        self.seg_ends = []
        for t in self.tracks:
            a = self.end_node(t["net"], t["layer"], tuple(t["s"]))
            b = self.end_node(t["net"], t["layer"], tuple(t["e"]))
            L = math.dist(t["s"], t["e"])
            info = ("trk", t["layer"], t["w"], tuple(t["s"]), tuple(t["e"]))
            if a != b:
                self.edge(a, b, L, info)
            self.seg_ends.append((a, b, t))
            x0, x1 = sorted((t["s"][0], t["e"][0]))
            y0, y1 = sorted((t["s"][1], t["e"][1]))
            segs_by[(t["net"], t["layer"])].add_box(x0, y0, x1, y1, (a, b, t))
        self.segs_by = segs_by

        def attach(k, net, layers, p, rad):
            """join node k (centre p) to every same-net track end or track body within rad on the given layers"""
            for L in layers:
                for (a, b, t) in segs_by[(net, L)].near(p[0] - rad, p[1] - rad, p[0] + rad, p[1] + rad):
                    dd, tt, q = seg_pt(p, t["s"], t["e"])
                    if dd > rad + t["w"] / 2 * 0 + 1e-6 and dd > rad:
                        continue
                    if tt <= 1e-9 or tt >= 1 - 1e-9:
                        e = a if tt <= 1e-9 else b
                        self.edge(k, e, math.dist(p, self.nodes[e][2:4]), ("join", L, 0, p, tuple(self.nodes[e][2:4])))
                    else:
                        La = math.dist(q, t["s"])
                        Lb = math.dist(q, t["e"])
                        self.edge(k, a, dd + La, ("trk", L, t["w"], p, tuple(t["s"])))
                        self.edge(k, b, dd + Lb, ("trk", L, t["w"], p, tuple(t["e"])))
        # vias: through all layers they span (all through on these boards)
        self.vias = []
        for v in d["vias"]:
            if not v["net"]:
                continue
            k = self.node("via", "via", v["at"][0], v["at"][1], v, v["net"])
            self.vias.append(k)
            attach(k, v["net"], ["L1", "L2", "L3", "L4", "L5", "L6"], tuple(v["at"]), v["w"] / 2)
        for n, bl in d["balls"].items():
            if not bl["net"]:
                continue
            k = self.node("ball", "L1", bl["at"][0], bl["at"][1], n, bl["net"])
            self.ball_node[n] = k
            attach(k, bl["net"], ["L1"], tuple(bl["at"]), min(bl["size"]) / 2)
        self.part_pads = []
        for f in d["parts"]:
            for p in f["pads"]:
                if not p["net"]:
                    continue
                k = self.node("part", p["layers"][0] if p["layers"] else f["layer"], p["at"][0], p["at"][1], (f["ref"], p["n"]), p["net"])
                self.part_pads.append(k)
                attach(k, p["net"], p["layers"] or [f["layer"]], tuple(p["at"]), min(p["size"]) / 2)
        # T junctions: a track end on the body of another same-net track
        for (a, b, t) in self.seg_ends:
            for k in (a, b):
                p = self.nodes[k][2:4]
                for (c, e, u) in self.segs_by[(t["net"], t["layer"])].near(p[0] - TOL, p[1] - TOL, p[0] + TOL, p[1] + TOL):
                    if u is t or k in (c, e):
                        continue
                    dd, tt, q = seg_pt(p, u["s"], u["e"])
                    if dd <= TOL and 1e-6 < tt < 1 - 1e-6:
                        self.edge(k, c, math.dist(p, u["s"]), ("trk", t["layer"], u["w"], p, tuple(u["s"])))
                        self.edge(k, e, math.dist(p, u["e"]), ("trk", t["layer"], u["w"], p, tuple(u["e"])))
        # track ends that sit on a via / ball / part pad: terminals of that object (several tracks ending at one via
        # centre share one end node, which would otherwise let a path pass the via without entering it)
        self.attached = {}
        for k, (kind, layer, x, y, ref) in enumerate(self.nodes):
            if kind not in ("via", "ball", "part"):
                continue
            for e, w, info in self.adj[k]:
                if self.nodes[e][0] == "end" and info[0] == "join":
                    if e not in self.attached or self.nodes[self.attached[e]][0] != "via":
                        self.attached[e] = k

    def inside(self, p, m=EDGE + 1e-3):
        return abs(p[0]) <= m and abs(p[1]) <= m

    def dijkstra(self, src, stop=None, allow=None, maxd=1e9):
        dist = {src: 0.0}
        prev = {}
        h = [(0.0, src)]
        while h:
            dd, u = heapq.heappop(h)
            if dd > dist.get(u, 1e18) or dd > maxd:
                continue
            if stop and u != src and stop(u):
                continue
            for v, w, info in self.adj[u]:
                if allow and not allow(info, v):
                    continue
                nd = dd + w
                if nd < dist.get(v, 1e18):
                    dist[v] = nd
                    prev[v] = (u, info)
                    heapq.heappush(h, (nd, v))
        return dist, prev

    def path(self, prev, v):
        out = []
        while v in prev:
            u, info = prev[v]
            out.append((u, v, info))
            v = u
        return out[::-1]


def crossing(a, b, m=EDGE):
    """first point where segment a->b (a inside the box) leaves |x|,|y| <= m"""
    best = None
    for k, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
        da, db = a[k], b[k]
        lim = s * m
        if (s > 0 and db > lim >= da) or (s < 0 and db < lim <= da):
            t = (lim - da) / (db - da)
            q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            o = q[1 - k]
            if abs(o) <= m + 1e-6 and (best is None or t < best[0]):
                side = {(0, 1): "E", (0, -1): "W", (1, 1): "S", (1, -1): "N"}[(k, s)]
                best = (t, q, side)
    return best
