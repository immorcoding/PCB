"""The solver worker of planning.fanout.assign: one integer program per BGA on its lattice, then the paths.

    <python with numpy and scipy> -m Tools.KiCadDesignTools.planning.fanout.model <board dir> --fan F --raw OUT.json
                                  [--time S] [--share never|auto|always] [--capacity]

Started by assign.py through core.heavy.run (one at a time, below-normal priority, four cores); not a command of its
own. It writes the raw result (every ball's via site and layer, the flows per layer) for product.py.

The model (after the survey probe ring_capacity.py of branch probe/rk3568-tools, rewritten and widened):

  variables   a plane ball (ground, supply): one via at one of its open corner sites, a[b, s]; u[s, net] = the site
              holds a via of the net (`share` balls of one net per via; sh[s, net] = that via serves more than one);
              a signal ball: t[b] = it leaves from its pad on the pad layer, or z[b, s, L] = a via at s and it leaves
              on layer L, or neither (it is left);
              a supply that leaves as a track: its via y[b, s] always, z[b, s, L] <= y[b, s] its track;
              v[s] = the site holds a via (at most one, none in a power channel);
              per layer and flow class the tracks as a flow: on the pad layer from site to site between the pads, on
              the other layers from lattice point to lattice point between the vias; it ends at a rim node of a side
              the class may leave by.
  constraints a strip between two obstacles takes cap[n] tracks, n = how many of the two are there (pads: fixed;
              vias: v); a via closes its site on the pad layer; a pair leaves on one layer or stays in together.
  objective   balls out (weight OUT), then, far below it: shared vias, signal vias, the distance of each stub to
              its group's target, the path length (fan.toml [cost]). --capacity: balls out only (the survey's count).
  stop        when no further ball can get out (prove = "count": the gap below half a ball) or at the optimum
              (prove = "all"), or at the time limit with the best found.

Supply vias come first: a small model places them alone (which balls can have a via at all); those are then fixed
as "has a via" in the main model, the others are listed. The main model is solved twice unless --capacity asks for
the count alone: first for the count (balls out only), then with the costs; when the solve with the costs ends with
fewer balls out than the count (its time limit), the counting solve's assignment is the result ("kept": "count").
After the main model the vias and layers are fixed and each
layer's tracks are re-solved as an integral least-cost flow, which is what product.py cuts into one path per ball.
A pair whose two paths then end on two sides gets a flow of its own that leaves by one side (route).
"""
import collections, json, math, sys, time, warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from Tools.KiCadDesignTools.planning.fanout import data

INF = float("inf")


class Lp:
    def __init__(self):
        self.lb, self.ub, self.integ, self.obj = [], [], [], []
        self.rows, self.cols, self.vals, self.lo, self.hi = [], [], [], [], []

    def var(self, lb=0.0, ub=1.0, integer=False, gain=0.0):
        self.lb.append(lb), self.ub.append(ub), self.integ.append(1 if integer else 0), self.obj.append(-gain)
        return len(self.lb) - 1

    def gain(self, v, g):
        self.obj[v] -= g

    def con(self, terms, lo, hi):
        acc = collections.defaultdict(float)
        for v, k in terms:
            acc[v] += k
        m = len(self.lo)
        for v, k in acc.items():
            if k:
                self.rows.append(m), self.cols.append(v), self.vals.append(k)
        self.lo.append(lo), self.hi.append(hi)

    def solve(self, limit, seed, threads, abs_gap):
        n, m = len(self.lb), len(self.lo)
        a = coo_matrix((self.vals, (self.rows, self.cols)), shape=(m, n)).tocsr()
        t = time.time()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)              # "options passed to HiGHS verbatim"
            res = milp(np.array(self.obj), constraints=LinearConstraint(a, self.lo, self.hi),
                       integrality=np.array(self.integ), bounds=Bounds(self.lb, self.ub),
                       options={"time_limit": float(limit), "disp": False, "mip_rel_gap": 0.0, "mip_abs_gap": float(abs_gap),
                                "random_seed": int(seed), "threads": int(threads)})
        info = {"vars": n, "cons": m, "seconds": round(time.time() - t, 1), "status": int(res.status),
                "message": str(res.message).split("(")[0].strip()}
        if res.x is not None:
            info["objective"] = float(-res.fun)
            if getattr(res, "mip_dual_bound", None) is not None:
                info["bound"] = float(-res.mip_dual_bound)
        return res.x, info


def cost_bound(P, B):
    """An upper bound of what the cost terms can add up to (so that one ball out always weighs more)."""
    span = (B.ncol + B.nrow + 4) * max(B.px, B.py)
    movers = [b for b in B.balls.values() if b.kind in ("signal", "track")]
    far = max([math.hypot(B.ncol * B.px, B.nrow * B.py) + math.hypot(*c["target"]) for c in B.classes if c["target"]] or [0.0])
    planes = sum(1 for b in B.balls.values() if b.kind == "plane")
    return len(movers) * (P.cost["via"] + P.cost["target"] * far + P.cost["length"] * span) + P.cost["share"] * planes / 2


def weights(P, B, capacity):
    if capacity:
        return 1.0, {"share": 0.0, "via": 0.0, "target": 0.0, "length": 0.0}
    out = 1e4
    while out < 4 * cost_bound(P, B):
        out *= 10
    return out, dict(P.cost)


# ---------------------------------------------------------------------------------------------------- flows
def _flows(M, B, layer, classes, src, cap_terms, w, fixed_via=None, specs=None):
    """The tracks of one layer as flows, one per class in `classes` (indices of B.classes, or keys of `specs`:
    {key: {"sides", "target"}} for flows that are not a class).

    src: {(class, node): [(var, 1.0)]} what starts at a node. cap_terms(edge a, b) -> (cap0, [(var, k)]) the strip's
    capacity as cap0 - sum(k * var) (or, with fixed_via, the number). Returns {class: {(a, b): (f_ab, f_ba)}},
    {class: {node: sink var}} and, per node, the terms of everything arriving there (to close a site under a via)."""
    edges = B.edges(layer)
    f, sink = {k: {} for k in classes}, {k: {} for k in classes}
    bal = collections.defaultdict(list)
    arrive = collections.defaultdict(list)
    for a, b in edges:
        cap0, terms = cap_terms(a, b)
        if cap0 <= 0:
            continue
        ln = math.hypot((b[0] - a[0]) * B.px, (b[1] - a[1]) * B.py)
        both = []
        for k in classes:
            f1, f2 = M.var(ub=cap0, gain=-w["length"] * ln), M.var(ub=cap0, gain=-w["length"] * ln)
            f[k][a, b] = (f1, f2)
            both += [(f1, 1.0), (f2, 1.0)]
            bal[k, a] += [(f1, -1.0), (f2, 1.0)]
            bal[k, b] += [(f1, 1.0), (f2, -1.0)]
            arrive[a].append((f2, 1.0)), arrive[b].append((f1, 1.0))
        M.con(both + terms, -INF, cap0)                      # both directions and every class share the strip
    for k in classes:
        c = (specs or {}).get(k) or B.classes[k]
        for n in B.nodes(layer):
            sides = B.rim_sides(layer, n)
            if sides and any(s in c["sides"] for s in sides):
                d = math.hypot(*(p - q for p, q in zip(B.node_xy(layer, n), c["target"]))) if c["target"] else 0.0
                sink[k][n] = M.var(ub=INF, gain=-w["target"] * d)
                bal[k, n].append((sink[k][n], -1.0))
            for v, kk in src.get((k, n), []):
                bal[k, n].append((v, kk))
                arrive[n].append((v, kk))
            if bal[k, n]:
                M.con(bal[k, n], 0.0, 0.0)
    return f, sink, arrive


def _in_cap(B, caps, vq):
    """The capacity of a strip between two via sites as linear pieces in the via variables vq (0, 1 or 2 of them
    exist; a closed site never holds a via). -> cap0, [[(var, k)]] one list per piece."""
    c0, c1, c2 = caps
    if len(vq) < 2 or c0 - c1 == c1 - c2:
        return c0, [[(v, float(c0 - c1)) for v in vq]]
    if c0 - c1 < c1 - c2:                                   # concave: the lower of two lines
        return c0, [[(v, float(c0 - c1)) for v in vq], [(v, float(c1 - c2)) for v in vq] + [(None, float(c1 - c2 - (c0 - c1)))]]
    return c0, None                                         # convex: needs the product of the two (see the caller)


# ---------------------------------------------------------------------------------------------------- the models
def place(P, B, share, limit):
    """Supply vias alone: as many plane and track balls as possible with a via. -> {ball: site}, info."""
    M = Lp()
    site_terms = collections.defaultdict(list)
    a, u = {}, {}
    for b in B.balls.values():
        if b.kind == "plane":
            row = []
            for s in b.sites:
                a[b.name, s] = M.var(integer=True, gain=1.0)
                row.append((a[b.name, s], 1.0))
                if (s, b.net) not in u:
                    u[s, b.net] = M.var(integer=True)
                    site_terms[s].append((u[s, b.net], 1.0))
                M.con([(a[b.name, s], 1.0), (u[s, b.net], -1.0)], -INF, 0.0)
            M.con(row, -INF, 1.0)
        elif b.kind == "track":
            row = []
            for s in b.sites:
                a[b.name, s] = M.var(integer=True, gain=1.0)
                row.append((a[b.name, s], 1.0))
                site_terms[s].append((a[b.name, s], 1.0))
            M.con(row, -INF, 1.0)
    by = collections.defaultdict(list)
    for (name, s), v in a.items():
        if B.balls[name].kind == "plane":
            by[s, B.balls[name].net].append((v, 1.0))
    for key, terms in by.items():
        M.con(terms + [(u[key], -float(share))], -INF, 0.0)
    for s, terms in site_terms.items():
        M.con(terms, -INF, 1.0)
    if not a:
        return {}, {"vars": 0, "cons": 0, "seconds": 0.0, "status": 0, "message": "no supply ball"}
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], 0.5)
    got = {name: s for (name, s), v in a.items() if x is not None and x[v] > 0.5}
    return got, info


def assign(P, B, share, placed, limit, capacity):
    """The main model. placed: the balls the placing model gave a via (they keep one; the site is free again).
    -> raw assignment {ball: {"site": .., "layer": ..}} or None, info."""
    W, w = weights(P, B, capacity)
    M = Lp()
    pad = B.pad_layer
    v = {}                                                   # site -> "holds a via"
    site_terms = collections.defaultdict(list)

    def site(s):
        if s not in v:
            v[s] = M.var()
        return v[s]

    a, u, sh, y, t, z = {}, {}, {}, {}, {}, {}
    for b in B.balls.values():
        if b.kind == "plane" and b.name in placed:
            row = []
            for s in b.sites:
                a[b.name, s] = M.var(integer=True)
                row.append((a[b.name, s], 1.0))
                if (s, b.net) not in u:
                    u[s, b.net] = M.var(integer=True)
                    site_terms[s].append((u[s, b.net], 1.0))
                M.con([(a[b.name, s], 1.0), (u[s, b.net], -1.0)], -INF, 0.0)
            M.con(row, 1.0, 1.0)
        elif b.kind == "track" and b.name in placed:
            row = []
            for s in b.sites:
                y[b.name, s] = M.var(integer=True)
                row.append((y[b.name, s], 1.0))
                site_terms[s].append((y[b.name, s], 1.0))
                zs = []
                for L in b.layers:
                    z[b.name, s, L] = M.var(integer=True, gain=W)
                    zs.append((z[b.name, s, L], 1.0))
                M.con(zs + [(y[b.name, s], -1.0)], -INF, 0.0)
            M.con(row, 1.0, 1.0)
        elif b.kind == "signal":
            row = []
            if pad in b.layers:
                t[b.name] = M.var(integer=True, gain=W)
                row.append((t[b.name], 1.0))
            for s in b.sites:
                for L in b.layers:
                    if L != pad:
                        z[b.name, s, L] = M.var(integer=True, gain=W - w["via"])
                        row.append((z[b.name, s, L], 1.0))
                        site_terms[s].append((z[b.name, s, L], 1.0))
            if row:
                M.con(row, -INF, 1.0)
    by = collections.defaultdict(list)
    for (name, s), var in a.items():
        by[s, B.balls[name].net].append((var, 1.0))
    n_shared = []
    for key, terms in by.items():
        M.con(terms + [(u[key], -float(share))], -INF, 0.0)
        if share > 1 and len(terms) > 1:
            sh[key] = M.var(gain=-w["share"])
            M.con(terms + [(sh[key], -float(share - 1))], -INF, 1.0)        # sum - 1 <= (share - 1) * sh
            n_shared.append((sh[key], 1.0))
    if n_shared and P.share["max"] is not None:
        M.con(n_shared, -INF, float(P.share["max"]))
    for s, terms in site_terms.items():
        M.con(terms + [(site(s), -1.0)], 0.0, 0.0)                         # v[s] = everything that puts a via there

    # the pad layer: tracks between the pads, from site to site
    classes = sorted({B.balls[n].cls for n in t})
    if classes:
        src = collections.defaultdict(list)
        for n in t:
            b = B.balls[n]
            row = []
            for s in b.corners():
                x = M.var()
                row.append((x, 1.0))
                src[b.cls, s].append((x, 1.0))
            M.con(row + [(t[n], -1.0)], 0.0, 0.0)

        def top_cap(p, q):
            fl, width = B.flank(pad, p, q)
            return B.caps(pad, width)[sum(1 for k in fl if k in B.at)], []
        _, _, arrive = _flows(M, B, pad, classes, src, top_cap, w)
        big = 4.0 * max(B.top_caps["x"][0], B.top_caps["y"][0])
        for s, terms in arrive.items():
            if s in v:
                M.con(terms + [(v[s], big)], -INF, big)                    # a via closes its site on the pad layer

    # the other layers: tracks between the vias, from lattice point to lattice point
    for L in B.layers:
        if L == pad:
            continue
        zl = collections.defaultdict(list)
        for (n, s, LL), var in z.items():
            if LL == L:
                zl[B.balls[n].cls, s].append((var, 1.0))
        classes = sorted({k for k, _ in zl})
        if not classes:
            continue
        src = collections.defaultdict(list)
        for (k, s), terms in zl.items():
            row = []
            for q in B.feed(L, s):
                x = M.var()
                row.append((x, 1.0))
                src[k, q].append((x, 1.0))
            M.con(row + [(var, -kk) for var, kk in terms], 0.0, 0.0)
        extra = []

        def in_cap(p, q):
            fl, width = B.flank(L, p, q)
            caps = B.caps(L, width)
            vq = [v[k] for k in fl if k in v]
            c0, pieces = _in_cap(B, caps, vq)
            if pieces is None:                                             # convex in the number of vias
                both = M.var()
                M.con([(both, 1.0), (vq[0], -1.0)], -INF, 0.0), M.con([(both, 1.0), (vq[1], -1.0)], -INF, 0.0)
                return c0, [(k, float(caps[0] - caps[1])) for k in vq] + [(both, -float(caps[0] - 2 * caps[1] + caps[2]))]
            if len(pieces) > 1:
                extra.append((p, q, pieces[1]))
            return c0, pieces[0]
        f, _, _ = _flows(M, B, L, classes, src, in_cap, w)
        for p, q, piece in extra:                                          # the second line of a concave capacity
            caps = B.caps(L, B.flank(L, p, q)[1])
            rhs = caps[1] + (caps[1] - caps[2])
            M.con([(var, 1.0) for k in classes if (p, q) in f[k] for var in f[k][p, q]] + [(var, kk) for var, kk in piece if var is not None],
                  -INF, float(rhs))

    # a pair leaves on one layer, or neither ball leaves
    for p, q in B.pairs:
        if (p in t) != (q in t):
            continue
        if p in t:
            M.con([(t[p], 1.0), (t[q], -1.0)], 0.0, 0.0)
        for L in B.layers:
            tp = [(var, 1.0) for (n, s, LL), var in z.items() if n == p and LL == L]
            tq = [(var, -1.0) for (n, s, LL), var in z.items() if n == q and LL == L]
            if tp or tq:
                M.con(tp + tq, 0.0, 0.0)

    gap = 0.5 * W if (capacity or P.solve["prove"] == "count") else 1e-6
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap)
    info["out_weight"] = W
    if x is None:
        return None, info
    raw = {}
    for (n, s), var in list(a.items()) + list(y.items()):
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": None}
    for n, var in t.items():
        if x[var] > 0.5:
            raw[n] = {"site": None, "layer": pad}
    for (n, s, L), var in z.items():
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": L}
    movers = sum(1 for n, r in raw.items() if r["layer"])
    info["out"] = movers
    if "bound" in info:                                      # no solution has more balls out than this
        slack = 0.0 if capacity else cost_bound(P, B)
        info["bound_out"] = movers if info["status"] == 0 else int(math.floor((info["bound"] + slack) / W + 1e-6))
    return raw, info


def route(P, B, raw):
    """Vias and layers fixed: each layer's tracks as an integral least-cost flow. -> {layer: {flow: [[a, b, n]]}},
    {layer: {flow: [[node, n]]}} sinks, {ball: node} where each path starts, [balls that found no way], {ball: flow}
    and {ball: side} of the pairs that have a flow of their own.

    A pair leaves by one side. The flow of a class does not know pairs: the two tracks of one may part round a corner
    of the array. A pair found so (its two paths end on no common side) gets a flow of its own, two tracks that
    choose one side, and the layer is solved again, until no pair is split."""
    w = dict(P.cost)
    if w["length"] <= 0:
        w["length"] = data.COST["length"]                    # a path needs a length cost to be a path
    from Tools.KiCadDesignTools.planning.fanout import product
    vias = {tuple(r["site"]) for r in raw.values() if r["site"]}
    for n, r in raw.items():
        if r["site"]:
            B.balls[n]._site = tuple(r["site"])
    flows, sinks, start, lost, own, side_of = {}, {}, {}, [], {}, {}
    for L in B.layers:
        movers = [n for n, r in raw.items() if r["layer"] == L]
        if not movers:
            continue
        pairs = [(p, q) for p, q in B.pairs if raw.get(p, {}).get("layer") == L and raw.get(q, {}).get("layer") == L]
        apart = []
        for _ in range(len(pairs) + 1):
            fl, sk, st, gone, mine, chosen = _route_layer(P, B, L, movers, vias, w, apart)
            ends = {}
            for k in fl:
                flow = {(tuple(a), tuple(b2)): n for a, b2, n in fl[k]}
                snk = {tuple(n): m for n, m in sk[k]}
                starts = {n: tuple(q) for n, q in st.items() if (mine.get(n) == k if k in mine.values() else (n not in mine and str(B.balls[n].cls) == k))}
                for n, (path, _, _) in product._paths(B, L, k, flow, snk, starts).items():
                    ends[n] = [sd for sd in B.rim_sides(L, path[-1]) if sd in B.classes[B.balls[n].cls]["sides"]]
            split = [(p, q) for p, q in pairs if (p, q) not in apart and p in ends and q in ends and not set(ends[p]) & set(ends[q])]
            if not split:
                break
            apart += split
        flows[L], sinks[L] = fl, sk
        start.update(st), own.update(mine), side_of.update(chosen)
        lost += gone
    return flows, sinks, start, sorted(lost), own, side_of


def _route_layer(P, B, L, movers, vias, w, apart):
    """One layer of route(): the classes' flows, and one flow for each pair of `apart`, which chooses its side."""
    M = Lp()
    key_of = {}
    specs = {}
    for p, q in apart:
        k = "pair:%s:%s" % (p, q)
        key_of[p] = key_of[q] = k
        specs[k] = B.classes[B.balls[p].cls]
    classes = sorted({B.balls[n].cls for n in movers if n not in key_of}) + sorted(specs)
    src = collections.defaultdict(list)
    entry, slack = {}, {}
    for n in movers:
        b = B.balls[n]
        nodes = [s for s in b.corners() if s not in vias] if L == B.pad_layer else B.feed(L, b._site)
        slack[n] = M.var(integer=True, gain=-1e6)
        row = [(slack[n], 1.0)]
        for q in nodes:
            x = M.var(integer=True)
            entry[n, q] = x
            row.append((x, 1.0))
            src[key_of.get(n, b.cls), q].append((x, 1.0))
        M.con(row, 1.0, 1.0)

    def cap(p, q):
        fl, width = B.flank(L, p, q)
        caps = B.caps(L, width)
        if L == B.pad_layer:
            if p in vias or q in vias:
                return 0, []
            return caps[sum(1 for k in fl if k in B.at)], []
        return caps[sum(1 for k in fl if k in vias)], []
    n0 = len(M.lb)
    f, sk, _ = _flows(M, B, L, classes, src, cap, w, specs=specs)
    for i in range(n0, len(M.lb)):
        M.integ[i] = 1
    pick = {}
    for k, c in specs.items():                               # the pair's two tracks end on the one side it picks
        pick[k] = {sd: M.var(integer=True) for sd in c["sides"]}
        M.con([(v, 1.0) for v in pick[k].values()], 1.0, 1.0)
        for n, var in sk[k].items():
            M.con([(var, 1.0)] + [(pick[k][sd], -2.0) for sd in B.rim_sides(L, n) if sd in pick[k]], -INF, 0.0)
    x, info = M.solve(max(30.0, P.solve["time"]), P.solve["seed"], P.solve["threads"], 1e-6)
    if x is None:
        raise RuntimeError("%s %s: the path model gave no result (%s)" % (B.ref, L, info["message"]))
    flows, sinks, start, lost = {}, {}, {}, []
    for k in classes:
        fl = []
        for (p, q), (f1, f2) in f[k].items():
            g = int(round(x[f1] - x[f2]))
            if g > 0:
                fl.append([list(p), list(q), g])
            elif g < 0:
                fl.append([list(q), list(p), -g])
        flows[str(k)] = fl
        sinks[str(k)] = [[list(n), int(round(x[var]))] for n, var in sk[k].items() if x[var] > 0.5]
    for n in movers:
        if x[slack[n]] > 0.5:
            lost.append(n)
    for (n, q), var in entry.items():
        if x[var] > 0.5:
            start[n] = list(q)
    chosen = {}
    for k, ys in pick.items():
        sd = next(sd for sd, v in ys.items() if x[v] > 0.5)
        for n in k.split(":")[1:]:
            chosen[n] = sd
    return flows, sinks, start, lost, {n: k for n, k in key_of.items() if n not in lost}, chosen


# ---------------------------------------------------------------------------------------------------- one BGA
def solve_bga(P, B, share_mode, limit, capacity):
    passes = []

    def one(share):
        placed, pinfo = place(P, B, share, min(limit, 60.0))
        want = [b.name for b in B.balls.values() if b.kind in ("signal", "track")]
        out = lambda r: sum(1 for n in want if (r or {}).get(n, {}).get("layer"))
        raw_c = counted = None
        if not capacity:
            # count first: how many balls get out at all. The objective with the costs is much harder to solve and may
            # stop at its time limit a ball short (docs/tools.md K63); then the counting solve's assignment is kept
            raw_c, counted = assign(P, B, share, set(placed), limit, True)
            counted["out"] = out(raw_c)
        raw, info = assign(P, B, share, set(placed), limit, capacity)
        kept = "count" if capacity else "cost"
        if counted is not None and counted["out"] > out(raw):
            raw, info, kept = raw_c, counted, "count"
        elif counted is not None and counted["status"] == 0 and "bound_out" in info:
            info["bound_out"] = min(info["bound_out"], counted["out"])          # the count is proven: no solution has more
        if raw is None:
            raw = {n: {"site": list(s), "layer": None} for n, s in placed.items()}
            info["out"] = 0
        need = [b.name for b in B.balls.values() if b.kind in ("plane", "track")]
        rec = {"share": share, "place": pinfo, "assign": info, "count": counted, "kept": kept,
               "no_via": sorted(set(need) - set(placed)), "left": sum(1 for n in want if not raw.get(n, {}).get("layer"))}
        passes.append(rec)
        return raw, rec

    first = 1 if share_mode in ("never", "auto") else int(P.share["balls"])
    raw, rec = one(first)
    if share_mode == "auto" and (rec["no_via"] or rec["left"]):
        raw2, rec2 = one(int(P.share["balls"]))
        if (len(rec2["no_via"]), rec2["left"]) < (len(rec["no_via"]), rec["left"]):
            raw, rec = raw2, rec2
    flows, sinks, start, lost, own, side_of = route(P, B, raw)
    for n in lost:
        raw[n]["layer"] = None
        if B.balls[n].kind == "signal":
            raw[n]["site"] = None
    return {"passes": passes, "used": passes.index(rec), "share": rec["share"], "no_via": rec["no_via"], "balls": raw,
            "flows": flows, "sinks": sinks, "start": start, "lost": lost, "own": own, "side": side_of,
            "status": rec["assign"]["status"], "message": rec["assign"]["message"]}


def main(argv):
    if len(argv) < 1 or "--raw" not in argv:
        print(__doc__)
        return 2
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    P = data.load(argv[0], opt("--fan"))
    if opt("--time"):
        P.solve["time"] = float(opt("--time"))
    mode = opt("--share", P.share["mode"])
    out = {}
    for ref, B in P.bgas.items():
        out[ref] = solve_bga(P, B, mode, float(P.solve["time"]), "--capacity" in argv)
    with open(opt("--raw"), "w", encoding="utf-8") as f:
        json.dump({"capacity": "--capacity" in argv, "share_mode": mode, "time": P.solve["time"], "bga": out}, f)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
