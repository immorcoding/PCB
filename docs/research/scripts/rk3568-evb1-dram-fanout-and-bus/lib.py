"""Shared helpers: normalise the EVB1 dump and our pcbnew dump, canonical DRAM frame, per-net copper graph."""
import json, math, re, collections, heapq

LMAP = {'TOP': 'L1', 'L2-GND1': 'L2', 'L3-POWER': 'L3', 'L4-S1': 'L4', 'L5-GND2': 'L5', 'BOTTOM': 'L6',
        'F.Cu': 'L1', 'L2_GND': 'L2', 'L3_PWR': 'L3', 'L4_SIG': 'L4', 'L5_GND': 'L5', 'B.Cu': 'L6'}


def load(path):
    d = json.load(open(path))
    pk = {}
    for p in d.get('packages', []) + d.get('parts', []):
        pk[p['ref']] = p
        for pd in p['pads']:
            pd['L'] = 'L6' if p.get('layer') in ('BOTTOM', 'B.Cu') else 'L1'
    tracks = [dict(t, L=LMAP.get(t['layer'], t['layer'])) for t in d['tracks']]
    vias = [dict(v) for v in d['vias']]
    zones = [dict(z, Ls=[LMAP.get(l, l) for l in z['layers']]) for z in d.get('zones', [])]
    return {'pk': pk, 'tracks': tracks, 'vias': vias, 'zones': zones}


def ball_split(n):
    m = re.fullmatch(r'([A-Z]+)(\d+)', n)
    return (m.group(1), int(m.group(2))) if m else (None, None)


class Frame:
    """Canonical DRAM frame: u along columns 1 -> 9, v along rows A -> T, origin the ball-field centre.
    Drawn with u right and v down (A1 top-left, seen from the top)."""

    def __init__(self, pkg):
        P = {pd['n']: pd['at'] for pd in pkg['pads']}
        a1, a9, t1 = P['A1'], P['A9'], P['T1']
        xs = [p[0] for p in P.values()]; ys = [p[1] for p in P.values()]
        self.c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        ec = (a9[0] - a1[0], a9[1] - a1[1]); l = math.hypot(*ec); self.ec = (ec[0] / l, ec[1] / l)
        er = (t1[0] - a1[0], t1[1] - a1[1]); l = math.hypot(*er); self.er = (er[0] / l, er[1] / l)
        self.half = (3.2, 6.0)          # ball field (outermost ball centres)
        self.box = (5.0, 8.0)           # rule-area analogue: ours BGA_DDR_A/B (body 8 x 14 + 1 mm)

    def to(self, p):
        dx, dy = p[0] - self.c[0], p[1] - self.c[1]
        return (dx * self.ec[0] + dy * self.ec[1], dx * self.er[0] + dy * self.er[1])

    def back(self, uv):
        u, v = uv
        return (self.c[0] + u * self.ec[0] + v * self.er[0], self.c[1] + u * self.ec[1] + v * self.er[1])

    def compass(self, du, dv):
        """board compass of a canonical direction (KiCad y down: north = -y)."""
        x = du * self.ec[0] + dv * self.er[0]; y = du * self.ec[1] + dv * self.er[1]
        a = math.degrees(math.atan2(-y, x)) % 360
        return ['E', 'NE', 'N', 'NW', 'W', 'SW', 'S', 'SE'][int(((a + 22.5) % 360) // 45)]

    def inside(self, p, box=None):
        u, v = self.to(p); bu, bv = box or self.box
        return abs(u) <= bu + 1e-6 and abs(v) <= bv + 1e-6

    def side(self, p, box=None):
        """side of the box a point outside it lies beyond: 'A' (row A edge), 'T', 'C1' (column 1 edge), 'C9'."""
        u, v = self.to(p); bu, bv = box or self.box
        ex = [(-v - bv, 'A'), (v - bv, 'T'), (-u - bu, 'C1'), (u - bu, 'C9')]
        return max(ex)[1]

    def side_normal(self, s):
        return {'A': (0, -1), 'T': (0, 1), 'C1': (-1, 0), 'C9': (1, 0)}[s]


class SocFrame:
    """SoC rule-area analogue: body 19 x 19 + 1 mm (half 10.5) in the package's own axes."""

    def __init__(self, pkg):
        self.c = tuple(pkg['at'])
        r = math.radians(pkg['rot'])
        # KiCad: rotation counter-clockwise on screen with y down
        self.ex = (math.cos(r), -math.sin(r)); self.ey = (math.sin(r), math.cos(r))
        self.half = 10.5

    def to(self, p):
        dx, dy = p[0] - self.c[0], p[1] - self.c[1]
        return (dx * self.ex[0] + dy * self.ex[1], dx * self.ey[0] + dy * self.ey[1])

    def inside(self, p, h=None):
        u, v = self.to(p); h = h or self.half
        return abs(u) <= h + 1e-6 and abs(v) <= h + 1e-6


def seg_pt_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 == 0:
        return math.dist(p, a), 0.0
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy)), t


def seg_inter(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


class NetGraph:
    """Copper graph of one net: nodes are ('L', x, y) points per layer, vias join layers, pads are terminal nodes."""

    def __init__(self, B, net, tol=0.003):
        self.net = net
        self.segs = [t for t in B['tracks'] if t['net'] == net]
        self.vias = [v for v in B['vias'] if v['net'] == net]
        self.pads = [(ref, pd) for ref, p in B['pk'].items() for pd in p['pads'] if pd['net'] == net]
        self.adj = collections.defaultdict(list)
        self.pts = {}
        grid = {}
        def node(L, p):
            gx, gy = int(round(p[0] / tol)), int(round(p[1] / tol))
            for ix in (gx - 1, gx, gx + 1):
                for iy in (gy - 1, gy, gy + 1):
                    q = grid.get((L, ix, iy))
                    if q is not None and abs(q[1] - p[0]) <= tol and abs(q[2] - p[1]) <= tol:
                        return q
            k = (L, round(p[0], 4), round(p[1], 4))
            grid[(L, gx, gy)] = k
            self.byL[L].append(k)
            return k
        self.byL = collections.defaultdict(list)
        segn = []
        for s in self.segs:
            a = node(s['L'], s['s']); b = node(s['L'], s['e'])
            segn.append((a, b, s))
        # T junctions: an end lying on another segment's interior (1 mm buckets)
        buck = collections.defaultdict(list)
        for L, lst in self.byL.items():
            for k in lst:
                buck[(L, int(k[1] // 1), int(k[2] // 1))].append(k)
        extra = collections.defaultdict(list)
        for a, b, s in segn:
            L = s['L']
            x0, x1 = sorted((a[1], b[1])); y0, y1 = sorted((a[2], b[2]))
            for bx in range(int(x0 // 1) - 1, int(x1 // 1) + 2):
                for by in range(int(y0 // 1) - 1, int(y1 // 1) + 2):
                    for k in buck.get((L, bx, by), ()):
                        if k in (a, b):
                            continue
                        dd, t = seg_pt_dist(k[1:], a[1:], b[1:])
                        if dd <= max(tol, 0.25 * s['w']) and 0 < t < 1:
                            extra[id(s)].append((t, k))
        self.edges = []
        for a, b, s in segn:
            chain = [a] + [n for _, n in sorted(extra[id(s)])] + [b]
            for p, q in zip(chain, chain[1:]):
                l = math.dist(p[1:], q[1:])
                self.adj[p].append((q, l, 'seg', s)); self.adj[q].append((p, l, 'seg', s))
                self.edges.append((p, q, s))
        # vias
        self.vnode = []
        for i, v in enumerate(self.vias):
            vn = ('V', round(v['at'][0], 4), round(v['at'][1], 4))
            self.vnode.append(vn)
            r = v['w'] / 2 + tol
            for L, lst in self.byL.items():
                for k in lst:
                    if math.dist(k[1:], v['at']) <= r:
                        self.adj[vn].append((k, 0.0, 'via', v)); self.adj[k].append((vn, 0.0, 'via', v))
        # pads (on their layer; a via inside a pad joins too)
        self.pnode = {}
        for ref, pd in self.pads:
            pn = ('P', ref, pd['n'])
            self.pnode[(ref, pd['n'])] = pn
            r = max(pd['size']) / 2 + tol
            for k in self.byL.get(pd['L'], []):
                if math.dist(k[1:], pd['at']) <= r:
                    self.adj[pn].append((k, 0.0, 'pad', pd)); self.adj[k].append((pn, 0.0, 'pad', pd))
            for vn, v in zip(self.vnode, self.vias):
                if math.dist(v['at'], pd['at']) <= r:
                    self.adj[pn].append((vn, 0.0, 'pad', pd)); self.adj[vn].append((pn, 0.0, 'pad', pd))

    def path(self, src, dst):
        dist = {src: 0.0}; prev = {}
        h = [(0.0, src)]
        while h:
            d, n = heapq.heappop(h)
            if n == dst:
                break
            if d > dist.get(n, 1e18):
                continue
            for m, l, kind, obj in self.adj[n]:
                nd = d + l
                if nd < dist.get(m, 1e18) - 1e-12:
                    dist[m] = nd; prev[m] = (n, kind, obj); heapq.heappush(h, (nd, m))
        if dst not in dist:
            return None
        out = [dst]
        while out[-1] != src:
            out.append(prev[out[-1]][0])
        return out[::-1]


def path_polyline(nodes):
    """path nodes -> list of (L, (x,y)) points (vias and pads as layer changes)."""
    pts = []
    for n in nodes:
        if n[0] in ('L1', 'L2', 'L3', 'L4', 'L5', 'L6'):
            pts.append((n[0], (n[1], n[2])))
        elif n[0] == 'V':
            pts.append(('V', (n[1], n[2])))
    return pts


def runs(pts):
    """polyline points -> list of runs [(layer, [p0, p1, ...])] split at vias; 'vias' list of positions."""
    out, vias = [], []
    cur = None
    for L, p in pts:
        if L == 'V':
            vias.append(p)
            cur = None
            continue
        if cur is None or cur[0] != L:
            cur = (L, [p]); out.append(cur)
        else:
            cur[1].append(p)
    return out, vias


def plen(pl):
    return sum(math.dist(a, b) for a, b in zip(pl, pl[1:]))
