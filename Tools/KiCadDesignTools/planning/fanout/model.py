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
  issue 153   the balls of a [[bga.<ref>.plane]] net: h[b] = sum_s a[b, s] <= 1 (its own dog-bone or none); at most
              per_via of them on a via u[s, net], which is there only with one; a tie x between two orthogonal
              neighbours of the net (reach >= 1) takes the pad-layer strip between them (its capacity times 1 - x)
              and keeps vias of other nets off the two sites at its sides (when the tie's width would come too near
              them); feeds f[b <- b'] <= x, <= "b' reached within one step fewer" (h[b'] for the first step), and not
              for a ball with its own dog-bone: h[b] + sum f >= 1 within `reach` steps; a tie only where it feeds;
              each net sum_s u >= ceil(balls / ratio). A via-only ball: one site of its own or none (out when it has
              one). A placeholder (a ball without a net, unconnected = "plan"): a signal ball. A soft channel's
              site costs [cost] channel when it holds a via.
  objective   balls out (weight OUT), then, far below it: shared vias, signal vias, the distance of each stub to
              its group's target, the path length (fan.toml [cost]); issue 153: [cost] tied per ball of a [[plane]]
              net without its own dog-bone, [cost] share per ball more than one on such a net's via, [cost] channel
              per soft channel site with a via. --capacity: balls out only (the survey's count).
  stop        when no further ball can get out (prove = "count": the gap below half a ball) or at the optimum
              (prove = "all"), or at the time limit with the best found.

Supply vias come first: a small model places them alone (which balls can have a via at all); those are then fixed
as "has a via" in the main model, the others are listed. The balls of a [[bga.<ref>.plane]] net take part in that
small model by "has a dog-bone or a tie within reach" (each one 1) and by their net's vias up to the number asked
for (each 0.5): the balls it reaches must be reached in the main model too, the others are listed, and each net
must have the vias it reached there (min(asked, had); the shortfall is listed, not refused). With [share] mode =
"auto" the second pass with shared vias is run only when there are plane balls of no [[plane]] entry (those nets do
not share by [share]). The main model is solved twice unless --capacity asks for
the count alone: first for the count (balls out only), then with the costs; when the solve with the costs ends with
fewer balls out than the count (its time limit), the counting solve's assignment is the result ("kept": "count").
After the main model the vias and layers are fixed and each
layer's tracks are re-solved as an integral least-cost flow, which is what product.py cuts into one path per ball.
A pair whose two paths then end on two sides gets a flow of its own that leaves by one side (route).

Placeholders (unconnected = "plan") are solved in two levels (issue 156; one level with them in the costs did not
converge in 30 minutes on the RK3568 core board): first everything above for the real balls alone, the placeholders
being pads and nothing more (the same model and assignment as with unconnected = "skip"); then the main model once
more with every real ball's via site, layer and ties fixed (a ball it left stays left; its path may move in the
strips), counting the placeholders alone, no cost (`placeholders`). What the second level cannot place is listed
with the bound it proved; it never goes back to the real balls. In the paths (route) a placeholder without a path
costs less than a real ball over all placeholders together.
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
    movers = [b for b in B.balls.values() if b.kind in ("signal", "track", "placeholder")]
    far = max([math.hypot(B.ncol * B.px, B.nrow * B.py) + math.hypot(*c["target"]) for c in B.classes if c["target"]] or [0.0])
    planes = sum(1 for b in B.balls.values() if b.kind == "plane")
    total = len(movers) * (P.cost["via"] + P.cost["target"] * far + P.cost["length"] * span) + P.cost["share"] * planes / 2
    # issue 153: the gains and costs of the plane nets' entries and of the soft channels (only where there are any)
    extra = sum(1 for b in B.balls.values() if b.kind == "plane" and b.policy is not None) * (P.cost["tied"] + P.cost["share"]) \
        + len(B.avoid) * P.cost["channel"]
    if extra:
        total += extra
    return total


def weights(P, B, capacity):
    if capacity:
        return 1.0, {"share": 0.0, "via": 0.0, "target": 0.0, "length": 0.0, "tied": 0.0, "channel": 0.0}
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


# ---------------------------------------------------------------------------------------------------- plane nets
need_vias = data.need_vias


def _policy(M, B, balls, site_terms, u):
    """The balls of the [[bga.<ref>.plane]] nets (issue 153) in a model: a[b, s] its dog-bone to site s (at most one,
    h[b] = sum_s a[b, s]); per site and net at most per_via dog-bones on a via that is there only with one; a tie
    x[e] between two neighbours of a net with reach >= 1; feeds f: b reaches a ball with a dog-bone over chosen ties
    within `reach` steps (a ball with its own dog-bone is not fed; a tie is chosen only to feed). -> a, x {strip: var},
    {ball: the terms of "it has its own dog-bone or is fed" (h + feeds, <= 1 where it counts)}."""
    a = {}
    names = {b.name for b in balls}
    for b in balls:
        row = []
        for s in b.sites:
            a[b.name, s] = M.var(integer=True)
            row.append((a[b.name, s], 1.0))
            if (s, b.net) not in u:
                u[s, b.net] = M.var(integer=True)
                site_terms[s].append((u[s, b.net], 1.0))
        if row:
            M.con(row, -INF, 1.0)
    by = collections.defaultdict(list)
    for (name, s), var in a.items():
        by[s, B.balls[name].net].append((var, 1.0))
    for (s, net), terms in sorted(by.items()):
        per = B.planes[next(B.balls[n].policy for n in names if B.balls[n].net == net)]["per_via"]
        M.con(terms + [(u[s, net], -float(per))], -INF, 0.0)              # at most per_via balls on the via
        M.con([(u[s, net], 1.0)] + [(v, -1.0) for v, _ in terms], -INF, 0.0)   # a via only with a dog-bone on it
    h = {b.name: [(a[b.name, s], 1.0) for s in b.sites] for b in balls}
    x, nb = {}, collections.defaultdict(list)
    for p, q in B.tie_cands:
        if p in names and q in names:
            e = B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r))
            x[e] = M.var(integer=True)
            nb[p].append((q, x[e])), nb[q].append((p, x[e]))
    used = collections.defaultdict(list)
    reach = {b.name: B.planes[b.policy]["reach"] for b in balls}
    prev = dict(h)                                           # the terms of "reached within k - 1 steps"
    cover = {}
    for k in range(1, max(reach.values() or [0]) + 1):
        feeds = collections.defaultdict(list)
        for b in balls:
            if reach[b.name] < k:
                continue
            for o, xe in nb[b.name]:
                f = M.var()
                M.con([(f, 1.0), (xe, -1.0)], -INF, 0.0)
                M.con([(f, 1.0)] + [(v, -c) for v, c in prev[o]], -INF, 0.0)
                M.con([(f, 1.0)] + h[b.name], -INF, 1.0)
                feeds[b.name].append((f, 1.0))
                used[xe].append(f)
        for b in balls:
            if reach[b.name] == k:
                cover[b.name] = h[b.name] + feeds[b.name]
        if k < max(reach.values()):
            nxt = {}
            for b in balls:
                d = M.var()
                M.con([(d, 1.0)] + [(v, -c) for v, c in h[b.name] + feeds[b.name]], -INF, 0.0)
                nxt[b.name] = [(d, 1.0)]
            prev = nxt
    for b in balls:
        cover.setdefault(b.name, h[b.name])
    for xe, fs in used.items():
        M.con([(xe, 1.0)] + [(f, -1.0) for f in fs], -INF, 0.0)
    return a, x, cover


def _keep_off(M, B, x, site_terms, u):
    """A chosen tie keeps the vias of other nets off the two via sites at its sides (data: B.tie_keep)."""
    if not B.tie_keep:
        return
    net_of = {}
    for p, q in B.tie_cands:
        net_of[B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r))] = B.balls[p].net
    for e, xe in x.items():
        for s in e:
            own = u.get((s, net_of[e]))
            other = [(v, k) for v, k in site_terms.get(s, []) if v != own]
            if other:
                M.con([(xe, 1.0)] + other, -INF, 1.0)


# ---------------------------------------------------------------------------------------------------- the models
def place(P, B, share, limit):
    """Supply vias alone: as many plane and track balls as possible with a via. -> {ball: site}, info.

    The balls of a [[bga.<ref>.plane]] net (issue 153) count here when they have a dog-bone or a tie within their
    reach to one (`cover`), and each via of such a net up to the number its entry asks for counts half (`vias`: what
    can be had); the main model then holds both."""
    M = Lp()
    site_terms = collections.defaultdict(list)
    a, u = {}, {}
    for b in B.balls.values():
        if b.kind == "plane" and b.policy is not None:
            continue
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
    pol = [b for b in B.balls.values() if b.kind == "plane" and b.policy is not None]
    cov, m, need = {}, {}, need_vias(B)
    if pol:
        _, tx, cover = _policy(M, B, pol, site_terms, u)
        for b in pol:
            cov[b.name] = M.var(integer=True, gain=1.0)
            M.con([(cov[b.name], 1.0)] + [(var, -k) for var, k in cover[b.name]], -INF, 0.0)
        for net, (_, want) in need.items():
            if want:
                m[net] = M.var(ub=float(want), gain=0.5)
                M.con([(m[net], 1.0)] + [(var, -1.0) for (s, nn), var in u.items() if nn == net], -INF, 0.0)
        _keep_off(M, B, tx, site_terms, u)
    for s, terms in site_terms.items():
        M.con(terms, -INF, 1.0)
    if not a and not pol:
        return {}, {"vars": 0, "cons": 0, "seconds": 0.0, "status": 0, "message": "no supply ball"}
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], 0.5)
    got = {name: s for (name, s), v in a.items() if x is not None and x[v] > 0.5}
    if pol:
        info["cover"] = sorted(n for n, var in cov.items() if x is not None and x[var] > 0.5)
        info["vias"] = {net: min(want, sum(1 for (s, nn), var in u.items() if nn == net and x is not None and x[var] > 0.5))
                        for net, (_, want) in need.items()}
    return got, info


def assign(P, B, share, placed, limit, capacity, plan=None, fixed=None):
    """The main model. placed: the balls the placing model gave a via (they keep one; the site is free again).
    plan (issue 153): {"cover": the balls of [[bga.<ref>.plane]] nets the placing model reached, which must have a
    dog-bone or a tie within reach here; "target": {net: the vias it must have}}.
    fixed (issue 156, the placeholders' level): {"balls": {ball: {"site", "layer"} or None (left)}, "ties": [[ball,
    ball]]}: every ball named keeps that via site and layer (its path may move), the ties are those; the balls not
    named (the placeholders) are free.
    -> raw assignment {ball: {"site": .., "layer": ..}} or None, info (with "ties": [[ball, ball]] chosen)."""
    W, w = weights(P, B, capacity)
    M = Lp()
    pad = B.pad_layer
    v = {}                                                   # site -> "holds a via"
    site_terms = collections.defaultdict(list)

    def site(s):
        if s not in v:
            v[s] = M.var()
        return v[s]

    a, u, sh, y, t, z, o = {}, {}, {}, {}, {}, {}, {}
    for b in B.balls.values():
        if b.kind == "plane" and b.policy is None and b.name in placed:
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
        elif b.kind in ("signal", "placeholder"):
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
        elif b.kind == "via":                                # a via of its own and nothing else: out (issue 153)
            row = []
            for s in b.sites:
                o[b.name, s] = M.var(integer=True, gain=W)
                row.append((o[b.name, s], 1.0))
                site_terms[s].append((o[b.name, s], 1.0))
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
    # the plane nets of [[bga.<ref>.plane]] (issue 153): every ball the placing model reached has a dog-bone or a tie
    # within reach; each net at least its vias; costs per ball without a dog-bone and per ball more on a via
    pol = [b for b in B.balls.values() if b.kind == "plane" and b.policy is not None and plan and b.name in plan["cover"]]
    ap, tx = {}, {}
    if pol:
        ap, tx, cover = _policy(M, B, pol, site_terms, u)
        for b in pol:
            M.con(cover[b.name], 1.0, INF)
        nets = {b.net for b in pol}
        for var in ap.values():
            if w["tied"] - w["share"]:
                M.gain(var, w["tied"] - w["share"])
        for (s, net), var in u.items():
            if net in nets and w["share"]:
                M.gain(var, w["share"])
        for net, want in sorted(plan["target"].items()):
            terms = [(var, 1.0) for (s, nn), var in u.items() if nn == net]
            if want and terms:
                M.con(terms, float(want), INF)
        _keep_off(M, B, tx, site_terms, u)
    for s, terms in site_terms.items():
        M.con(terms + [(site(s), -1.0)], 0.0, 0.0)                         # v[s] = everything that puts a via there
    for s in sorted(B.avoid):                                # a soft channel's site with a via (issue 153)
        if s in v and w["channel"]:
            M.gain(v[s], -w["channel"])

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
            cap = B.caps(pad, width)[sum(1 for k in fl if k in B.at)]
            if (p, q) in tx:                                               # a chosen tie takes the strip (issue 153)
                return cap, [(tx[p, q], float(cap))]
            return cap, []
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

    if fixed is not None:                                    # issue 156: the real balls as the first level left them
        F = fixed["balls"]
        site_of = lambda n: tuple(F[n]["site"]) if F.get(n) and F[n].get("site") else None
        layer_of = lambda n: F[n].get("layer") if F.get(n) else None

        def pin(var, on):
            M.lb[var] = M.ub[var] = 1.0 if on else 0.0
        for (n, s), var in list(a.items()) + list(ap.items()) + list(y.items()) + list(o.items()):
            if n in F:
                pin(var, site_of(n) == s)
        for n, var in t.items():
            if n in F:
                pin(var, layer_of(n) == pad)
        for (n, s, L), var in z.items():
            if n in F:
                pin(var, site_of(n) == s and layer_of(n) == L)
        keep = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)) for p, q in fixed.get("ties", [])}
        for e, var in tx.items():
            pin(var, e in keep)
    gap = 0.5 * W if (capacity or P.solve["prove"] == "count") else 1e-6
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap)
    info["out_weight"] = W
    if x is None:
        return None, info
    raw = {}
    for (n, s), var in list(a.items()) + list(y.items()) + list(ap.items()) + list(o.items()):
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": None}
    for n, var in t.items():
        if x[var] > 0.5:
            raw[n] = {"site": None, "layer": pad}
    for (n, s, L), var in z.items():
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": L}
    if B.tie_cands:
        strip = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)): [p, q] for p, q in B.tie_cands}
        info["ties"] = sorted(strip[e] for e, var in tx.items() if x[var] > 0.5)
    movers = sum(1 for n, r in raw.items() if r["layer"] or (B.balls[n].kind == "via" and r["site"]))
    info["out"] = movers
    if "bound" in info:                                      # no solution has more balls out than this
        slack = 0.0 if capacity else cost_bound(P, B)
        info["bound_out"] = movers if info["status"] == 0 else int(math.floor((info["bound"] + slack) / W + 1e-6))
    return raw, info


def route(P, B, raw, ties=()):
    """Vias and layers fixed: each layer's tracks as an integral least-cost flow. -> {layer: {flow: [[a, b, n]]}},
    {layer: {flow: [[node, n]]}} sinks, {ball: node} where each path starts, [balls that found no way], {ball: flow}
    and {ball: side} of the pairs that have a flow of their own. ties: the chosen ties [[ball, ball]], whose strips
    no pad-layer track passes (issue 153).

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
    blocked = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)) for p, q in ties}
    flows, sinks, start, lost, own, side_of = {}, {}, {}, [], {}, {}
    for L in B.layers:
        movers = [n for n, r in raw.items() if r["layer"] == L]
        if not movers:
            continue
        pairs = [(p, q) for p, q in B.pairs if raw.get(p, {}).get("layer") == L and raw.get(q, {}).get("layer") == L]
        apart = []
        for _ in range(len(pairs) + 1):
            fl, sk, st, gone, mine, chosen = _route_layer(P, B, L, movers, vias, w, apart, blocked)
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


def _route_layer(P, B, L, movers, vias, w, apart, blocked=frozenset()):
    """One layer of route(): the classes' flows, and one flow for each pair of `apart`, which chooses its side;
    `blocked`: pad-layer strips a chosen tie takes."""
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
    # a ball without a path costs 1e6; a placeholder (issue 156) less than that over all of them: never a real ball
    # for any number of placeholders
    ghost = 1e6 / (1 + sum(1 for n in movers if B.balls[n].kind == "placeholder"))
    for n in movers:
        b = B.balls[n]
        nodes = [s for s in b.corners() if s not in vias] if L == B.pad_layer else B.feed(L, b._site)
        slack[n] = M.var(integer=True, gain=-(ghost if b.kind == "placeholder" else 1e6))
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
            if p in vias or q in vias or (p, q) in blocked:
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
    """One BGA. With placeholders (unconnected = "plan", issue 156) in two levels: first the real balls as if there
    were none (they are pads, nothing more: the same model, the same assignment as with unconnected = "skip"), then
    the placeholders alone with every real ball's via site, layer and ties fixed (`placeholders`)."""
    ghosts = [b for b in B.balls.values() if b.kind == "placeholder"]
    for b in ghosts:
        b.kind = "nc"
    try:
        raw, rec, kept = _real(P, B, share_mode, limit, capacity)
    finally:
        for b in ghosts:
            b.kind = "placeholder"
    passes = kept["passes"]
    level2 = None
    if ghosts:
        raw, level2 = placeholders(P, B, raw, rec, kept, limit)
    ties = rec.get("ties", [])
    flows, sinks, start, lost, own, side_of = route(P, B, raw, ties)
    for n in lost:
        raw[n]["layer"] = None
        if B.balls[n].kind in ("signal", "placeholder"):
            raw[n]["site"] = None
    out = {"passes": passes, "used": passes.index(rec), "share": rec["share"], "no_via": rec["no_via"], "balls": raw,
           "flows": flows, "sinks": sinks, "start": start, "lost": lost, "own": own, "side": side_of,
           "status": rec["assign"]["status"], "message": rec["assign"]["message"]}
    if B.tie_cands:
        out["ties"] = ties
    if level2 is not None:
        out["placeholders"] = level2
    return out


def placeholders(P, B, raw, rec, kept, limit):
    """Issue 156, the second level: every real ball keeps the via site and layer (and every tie) the first level gave
    it, a ball it left stays left; its path may move in the strips. The placeholders take what is left, counted only
    (no cost of theirs, none of the real balls' counts again): as many out as can be. -> raw with the placeholders
    added, {"of", "out", "bound" (no assignment of the placeholders gets more out: proven when out), "status",
    "message", "seconds", "vars", "cons"}."""
    ghosts = [n for n, b in B.balls.items() if b.kind == "placeholder"]
    fixed = {"balls": {n: raw.get(n) for n, b in B.balls.items() if b.kind != "placeholder"}, "ties": rec.get("ties", [])}
    raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
    real = sum(1 for n, b in B.balls.items() if b.kind in data.MOVERS and b.kind != "placeholder"
               and (raw.get(n, {}).get("layer") or (b.kind == "via" and raw.get(n, {}).get("site"))))
    out = dict(raw)
    got = 0
    if raw2 is not None:
        for n in ghosts:
            if n in raw2 and raw2[n]["layer"]:
                out[n] = raw2[n]
                got += 1
    bound = None
    if "bound_out" in info:
        bound = max(got, min(len(ghosts), info["bound_out"] - real))
    return out, {"of": len(ghosts), "out": got, "bound": bound, "status": info["status"], "message": info["message"],
                 "seconds": info["seconds"], "vars": info["vars"], "cons": info["cons"]}


def _real(P, B, share_mode, limit, capacity):
    """The real balls (the solve as it was before issue 156). -> raw, the pass used, {"passes", "placed", "plan"}."""
    passes, extra = [], {}

    def one(share):
        placed, pinfo = place(P, B, share, min(limit, 60.0))
        want = [b.name for b in B.balls.values() if b.kind in data.MOVERS]
        out = lambda r: sum(1 for n in want if (r or {}).get(n, {}).get("layer")
                            or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
        plan = None
        if "cover" in pinfo:                                 # [[bga.<ref>.plane]] nets (issue 153)
            plan = {"cover": set(pinfo["cover"]), "target": dict(pinfo["vias"])}
        raw_c = counted = None
        if not capacity:
            # count first: how many balls get out at all. The objective with the costs is much harder to solve and may
            # stop at its time limit a ball short (docs/tools.md K63); then the counting solve's assignment is kept
            raw_c, counted = assign(P, B, share, set(placed), limit, True, plan)
            counted["out"] = out(raw_c)
        raw, info = assign(P, B, share, set(placed), limit, capacity, plan)
        kept = "count" if capacity else "cost"
        if counted is not None and counted["out"] > out(raw):
            raw, info, kept = raw_c, counted, "count"
        elif counted is not None and counted["status"] == 0 and "bound_out" in info:
            info["bound_out"] = min(info["bound_out"], counted["out"])          # the count is proven: no solution has more
        reached = set(plan["cover"]) if plan else set()
        if raw is None:
            raw = {n: {"site": list(s), "layer": None} for n, s in placed.items()}
            info["out"] = 0
            reached = set()                                  # no tie, no via of the plane nets' balls: listed
        need = [b.name for b in B.balls.values() if b.kind in ("plane", "track")]
        rec = {"share": share, "place": pinfo, "assign": info, "count": counted, "kept": kept,
               "no_via": sorted(set(need) - set(placed) - reached),
               "left": sum(1 for n in want if not raw.get(n, {}).get("layer") and not (B.balls[n].kind == "via" and raw.get(n, {}).get("site")))}
        if B.tie_cands:
            rec["ties"] = info.get("ties", []) if reached else []
        passes.append(rec)
        extra[id(rec)] = {"placed": placed, "plan": plan}
        return raw, rec

    first = 1 if share_mode in ("never", "auto") else int(P.share["balls"])
    raw, rec = one(first)
    # [[bga.<ref>.plane]] nets take no second pass with sharing (issue 153): one only when there are other plane balls
    again = not B.planes or any(b.kind == "plane" and b.policy is None for b in B.balls.values())
    if share_mode == "auto" and (rec["no_via"] or rec["left"]) and again:
        raw2, rec2 = one(int(P.share["balls"]))
        if (len(rec2["no_via"]), rec2["left"]) < (len(rec["no_via"]), rec["left"]):
            raw, rec = raw2, rec2
    return raw, rec, dict(extra[id(rec)], passes=passes)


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
