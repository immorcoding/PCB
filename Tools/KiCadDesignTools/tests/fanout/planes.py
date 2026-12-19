"""Issue 153 on small arrays (part of tests/fanout/check.py): the plane nets' entries ([[bga.U1.plane]] ratio, per_via,
reach), soft power channels, reserved rectangles, via-only balls and low-priority balls, each solved by the assignment step
and by an enumeration written here, which knows nothing of the model: every choice of via site per ball and every
set of ties is tried, and the balls that get out are a maximum flow (augmenting paths) over the pad layer.

The arrays: pitch 0.65, pads 0.30, track and clearance 0.09, via 0.30 / 0.15, hole to copper 0.2, tie 0.254. A strip
of the pad layer between two pads takes 1 track, beside one pad 2, with no pad 3 (CAPS, worked out in check.py's
8 x 8 text). Signals leave on the pad layer L1 alone (no inner layer: every via is a plane ball's, a via-only ball's
or none) by the north side. Ball (c, r) of a map is "<row letter><c + 1>"; a via site (i, j) is the cell corner
between columns i - 1, i and rows j - 1, j; the north rim is j = 0. With ring 1 along the north side, the strips
north between two balls of row A are the "gaps" 1 .. ncol - 1 (one track each): every ball of row B needs one.

What both sides hold (the issue's rules): one net per site; at most per_via balls on a via of a [[plane]] net, one on
any other; a ball of a [[plane]] net has its own dog-bone or reaches one over chosen ties within `reach` steps; a
chosen tie takes the pad-layer strip between its two balls and keeps vias of other nets off the two sites at its
sides (the tie's 0.127 half-width + 0.09 + 0.15 > 0.325); a site with a via takes no pad-layer track; each [[plane]]
net has at least ceil(balls / ratio) vias. The order, as the tool's: first the supply side (the placing model: each
[[plane]] ball reached counts 2, each of its net's vias up to the number asked for 1, each other plane ball with a
via 2), then the balls out, then the least cost: 20 per [[plane]] ball on ties, 50 per ball more than one on a via,
10 per soft channel site with a via (fan.toml [cost] defaults; the path lengths, 0.1 per mm, are not counted here and
decide nothing in these cases).

The enumeration and the product are compared by numbers: balls out, the [[plane]] balls on ties, those reached by
neither, the extra balls on shared vias, the soft channel sites used, the vias of each [[plane]] net.

The cases (rows of the map, north first; "." no ball, "-" a ball without a net):
  a          S1 S2 S3 S4 S5 / S6 GND GND GND S7 / S8 .. S12, GND ratio 1.5, per_via 4, reach 1: a via at each ground
             ball would close sites the signals pass, so some hang on ties
  b          S1 GND GND S2 / S3 S4 S5 S6, GND ratio 2, reach 1, the sites of gaps 2 and 3 reserved for VA (no VA
             ball): A3 has no site and hangs on a tie to A2, whose via closes gap 1; the tie takes gap 2: one ball
             of row B gets out, by gap 3, and no track passes the tie's strip
  c_*        S1 GND GND GND S2 / S3 .. S7: a chain of three ground balls whose sites are reserved for VA (no VA ball)
             but those of A2 (sites (1, 0), (1, 1)); ratio 3 (one via):
             c_reach0  A3, A4 reached by nothing (listed); A2's via closes gap 1: 2 + 3 out
             c_reach1  A3 on a tie to A2 (the tie takes gap 2), A4 listed: 2 + 2 out
             c_reach2  A3 one step, A4 two (ties in gaps 2 and 3): 2 + 1 out
             c_ratio1  reach 1, ratio 1: three vias asked, one can be had: short by 2, listed (exit 1)
             c_pervia2 / c_pervia1: only site (2, 1) open (between A2 and A3), reach 0: per_via 2 puts A2 and A3 on it
             (one extra ball), per_via 1 one of them; A4 listed either way
  d_used     S1 S2 S3 S4 / S5 VA VA S6 / . . . . / VB . . VB, a soft channel along row C: VA (one via each) on
             sites of the channel (cost 2 x 10), so that S5 and S6 both get out; VB (one via each) off it
  d_unused   the same without S5, S6: VA's vias stay off the channel
  e_reserve  S1 S2 S3 / VA GND S4, VA's four sites reserved for VA: VA's via lies in the rectangle, GND's
             outside it
  e_via      S1 RZQ S2 / S3 S4 S5, RZQ via-only: its via (in a gap) counts as out
  e_plan     S1 S2 S3 / S4 - S5 with unconnected = "low": the low-priority ball counts and takes a gap; e_skip the same
             with "skip"
"""
import collections, itertools, json, math, os

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry, product

PITCH, PAD = 0.65, 0.30
CAPS = (3, 2, 1)
INF = 10 ** 9
BOARD = """
[board]
name = "planes"
[layers]
roles = ["signal", "ground", "power", "signal"]
[power]
ground = "GND"
nets = ["VA", "VB"]
"""
PLANES = ("GND", "VA", "VB")
LETTERS = "ABCDEFGH"
COST = {"tied": 20, "share": 50, "channel": 10, "edge_site": 300}


def grid(rows):
    """rows: ["S1 GND . -", ...] -> {(c, r): net or None ('-': a ball without a net)}, ncol, nrow."""
    g = {}
    cells = [r.split() for r in rows]
    for r, row in enumerate(cells):
        for c, t in enumerate(row):
            if t != ".":
                g[c, r] = None if t == "-" else t
    return g, max(len(r) for r in cells), len(cells)


def site_xy(i, j, ncol, nrow):
    return (round((i - 0.5 - (ncol - 1) / 2) * PITCH, 4), round((j - 0.5 - (nrow - 1) / 2) * PITCH, 4))


def folder(root, name, rows, bga="", sides=("N",), layers=("L1",), beyond=1.0, top=""):
    """beyond: the rule area's edge this many pitches beyond the outermost balls (issue 161: at 1.0 an outward via
    would stand on the edge, so none is offered); top: fan.toml text before [bga.U1] (its own tables)."""
    d = os.path.join(root, name)
    os.makedirs(d)
    g, ncol, nrow = grid(rows)
    pads = [{"ref": "U1", "num": "%s%d" % (LETTERS[r], c + 1), "net": net or "unconnected-(U1-x-Pad%s%d)" % (LETTERS[r], c + 1),
             "layers": ["L1"], "r": PAD / 2, "pos": [round(20 + (c - (ncol - 1) / 2) * PITCH, 4), round(20 + (r - (nrow - 1) / 2) * PITCH, 4)]}
            for (c, r), net in sorted(g.items())]
    geo = {"pads": pads, "rules": {"w_area": 0.09, "clr_area": 0.09, "via_area": [0.30, 0.15], "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
           "areas": {"BGA": {"rect": [round(20 - ((ncol - 1) / 2 + beyond) * PITCH, 4), round(20 - ((nrow - 1) / 2 + beyond) * PITCH, 4),
                                      round(20 + ((ncol - 1) / 2 + beyond) * PITCH, 4), round(20 + ((nrow - 1) / 2 + beyond) * PITCH, 4)]}}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(
        'geo = "geo.json"\n[solve]\ntime = 60\nprove = "all"\n[share]\nmode = "never"\n%s[bga.U1]\nlayers = %s\nsides = %s\n'
        'tie = 0.254\nbone = 0.254\n%s\n' % (top, json.dumps(list(layers)), json.dumps(list(sides)), bga))
    return d


# ---------------------------------------------------------------------------------------------------- enumeration
def maxflow(n_nodes, arcs, s, t):
    """Augmenting paths (breadth first) on [(u, v, cap)]. -> the flow's value."""
    head, to, cap = [[] for _ in range(n_nodes)], [], []
    for u, v, c in arcs:
        head[u].append(len(to)); to.append(v); cap.append(c)
        head[v].append(len(to)); to.append(u); cap.append(0)
    flow = 0
    while True:
        prev = [-1] * n_nodes
        prev[s] = -2
        q = collections.deque([s])
        while q and prev[t] == -1:
            u = q.popleft()
            for k in head[u]:
                if cap[k] > 0 and prev[to[k]] == -1:
                    prev[to[k]] = k
                    q.append(to[k])
        if prev[t] == -1:
            return flow
        k, push = prev[t], INF
        while k != -2:
            push = min(push, cap[k])
            k = prev[to[k ^ 1]]
        k = prev[t]
        while k != -2:
            cap[k] -= push
            cap[k ^ 1] += push
            k = prev[to[k ^ 1]]
        flow += push


def signals_out(g, ncol, nrow, movers, vias, blocked, sides):
    """How many of `movers` (ball positions) leave on the pad layer: sites with a via take nothing, `blocked` strips
    (a tie's) take nothing, the others CAPS[pads beside them]; a path ends at a rim site of an allowed side; no strip
    between two rim sites."""
    sites = [(i, j) for i in range(ncol + 1) for j in range(nrow + 1)]
    idx = {p: k for k, p in enumerate(sites)}
    S, T = len(sites), len(sites) + 1
    ball = {p: T + 1 + k for k, p in enumerate(movers)}
    rim = lambda p: "".join(sd for sd, hit in (("N", p[1] == 0), ("E", p[0] == ncol), ("S", p[1] == nrow), ("W", p[0] == 0)) if hit)
    arcs = []
    for p in sites:
        if p in vias:
            continue
        if any(sd in sides for sd in rim(p)):
            arcs.append((idx[p], T, INF))
        for q in ((p[0] + 1, p[1]), (p[0], p[1] + 1)):
            if q not in idx or q in vias or (rim(p) and rim(q)) or (p, q) in blocked:
                continue
            flank = [(p[0], p[1] - 1), (p[0], p[1])] if q[0] != p[0] else [(p[0] - 1, p[1]), (p[0], p[1])]
            c = CAPS[sum(1 for f in flank if f in g)]
            arcs += [(idx[p], idx[q], c), (idx[q], idx[p], c)]
    for (c, r), k in ball.items():
        arcs.append((S, k, 1))
        for q in ((c, r), (c + 1, r), (c, r + 1), (c + 1, r + 1)):
            if q not in vias:
                arcs.append((k, idx[q], 1))
    return maxflow(T + 1 + len(movers), arcs, S, T)


def tie_strip(p, q):
    """The pad-layer strip between two orthogonal neighbours (its two ends are the sites at the tie's sides)."""
    (c, r), (c2, r2) = sorted([p, q])
    return ((c + 1, r), (c + 1, r + 1)) if r == r2 else ((c, r + 1), (c + 1, r + 1))


def enumerate_best(rows, sides=("N",), policy=None, avoid=(), reserved=None, via_only=(), plan=False, keep=False):
    """The best assignment by trying every one. policy: {net: (ratio, per_via, reach)}; avoid: soft channel sites;
    reserved: {site: net}. -> {"out", "tied", "none", "extra", "channel", "vias": {net: n}, "cost"}; keep: and every
    best assignment as (via sites, tie strips)."""
    g, ncol, nrow = grid(rows)
    policy, reserved = policy or {}, reserved or {}
    corners = lambda c, r: [(c, r), (c + 1, r), (c, r + 1), (c + 1, r + 1)]
    takers, movers = [], []                                  # takers: (position, net, choices, kind)
    for (c, r), net in sorted(g.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if net is None:
            if plan:
                movers.append((c, r))
            continue
        ok = [s for s in corners(c, r) if reserved.get(s, net) == net]
        if net in PLANES:
            takers.append(((c, r), net, [None] + ok if net in policy else ok, "policy" if net in policy else "plane"))
        elif net in via_only:
            takers.append(((c, r), net, [None] + ok, "via"))
        else:
            movers.append((c, r))
    pol = [t[0] for t in takers if t[3] == "policy"]
    cands = [(p, q) for p in pol for q in pol if p < q and abs(p[0] - q[0]) + abs(p[1] - q[1]) == 1
             and g[p] == g[q] and policy[g[p]][2] > 0]
    need = {net: math.ceil(sum(1 for p in pol if g[p] == net) / policy[net][0] - 1e-9) for net in policy}
    flows, best = {}, None
    for choice in itertools.product(*[t[2] for t in takers]):
        at = collections.defaultdict(list)
        for (pos, net, _, kind), s in zip(takers, choice):
            if s is not None:
                at[s].append((pos, net, kind))
        if any(len({n for _, n, _ in items}) > 1 or (len(items) > 1 and (items[0][2] != "policy" or len(items) > policy[items[0][1]][1]))
               for items in at.values()):
            continue
        vias = {net: sum(1 for items in at.values() if items[0][1] == net) for net in policy}
        own = {t[0] for t, s in zip(takers, choice) if s is not None}
        for k in range(len(cands) + 1):
            for ties in itertools.combinations(cands, k):
                if any(s in at and at[s][0][1] != g[p] for p, q in ties for s in tie_strip(p, q)):
                    continue
                nb = collections.defaultdict(list)
                for p, q in ties:
                    nb[p].append(q), nb[q].append(p)
                steps = {p: 0 for p in pol if p in own}
                todo = list(steps)
                while todo:
                    nxt = []
                    for p in todo:
                        for q in nb[p]:
                            if q not in steps:
                                steps[q] = steps[p] + 1
                                nxt.append(q)
                    todo = nxt
                reached = [p for p in pol if steps.get(p, INF) <= policy[g[p]][2]]
                supply = 2 * len(reached) + sum(min(vias[n], need[n]) for n in policy) + 2 * sum(1 for t, s in zip(takers, choice) if t[3] == "plane" and s)
                key = (frozenset(at), frozenset(tie_strip(p, q) for p, q in ties))
                if key not in flows:
                    flows[key] = signals_out(g, ncol, nrow, movers, set(at), key[1], sides)
                out = flows[key] + sum(1 for t, s in zip(takers, choice) if t[3] == "via" and s is not None)
                tied = sum(1 for p in reached if steps[p] > 0)
                extra = sum(len(items) - 1 for items in at.values())
                chan = sum(1 for s in at if s in avoid)
                edge = sum(1 for s in at if s[0] in (0, ncol) or s[1] in (0, nrow))
                cost = COST["tied"] * tied + COST["share"] * extra + COST["channel"] * chan + COST["edge_site"] * edge
                score = (supply, out, -cost)
                if best is None or score > best[0]:
                    best = (score, {"out": out, "tied": tied, "none": len(pol) - len(reached), "extra": extra, "channel": chan,
                                    "edge": edge, "vias": vias, "cost": cost})
                    optima = []
                if score == best[0]:
                    optima.append(key)
    return (best[1], sorted(set(optima), key=repr)) if keep else best[1]


def enumerate_two_level(rows, sides=("N",), **kw):
    """Issue 156: the high-priority balls first, by enumerate_best with the balls without a net as pads and nothing more (as
    with unconnected = "skip"); then, for each best assignment of theirs, the low-priority balls that get out with every via
    and tie of it fixed. The high-priority balls' paths may move, so that is the maximum flow of the high-priority balls and the
    low-priority balls together less the high-priority balls: every high-priority ball is out in these cases (asserted), and an augmenting
    path never takes a ball out again. -> (the high-priority balls' numbers, {(via sites, tie strips): low-priority balls out})."""
    best, optima = enumerate_best(rows, sides=sides, keep=True, **kw)
    g, ncol, nrow = grid(rows)
    policy, via_only = kw.get("policy") or {}, kw.get("via_only", ())
    high = [p for p, net in sorted(g.items()) if net is not None and net not in PLANES and net not in via_only]
    lows = [p for p, net in sorted(g.items()) if net is None]
    if best["out"] - sum(1 for net in g.values() if net in via_only) != len(high):
        raise ValueError("enumerate_two_level: a case with a high-priority ball left (the level-2 count would depend on which)")
    return best, {key: signals_out(g, ncol, nrow, high + lows, set(key[0]), key[1], sides) - len(high) for key in optima}


# ---------------------------------------------------------------------------------------------------- the product's numbers
def numbers(prod, avoid=()):
    D = prod["bga"]["U1"]
    P = D.get("planes", {})
    tied = sum(len(s["tied"]) for s in P.values())
    extra = sum(len(v["balls"]) - 1 for v in D["vias"])
    chan = sum(1 for v in D["vias"] if tuple(v["site"]) in set(avoid))
    edge = len(D["edge"]["vias"])
    return {"out": D["totals"]["out"], "tied": tied, "none": sum(len(s["none"]) for s in P.values()), "extra": extra, "channel": chan,
            "edge": edge, "vias": {net: s["vias"] for net, s in P.items()},
            "cost": COST["tied"] * tied + COST["share"] * extra + COST["channel"] * chan + COST["edge_site"] * edge}


def plane(net, ratio, per_via, reach):
    return '[[bga.U1.plane]]\nnets = ["%s"]\nratio = %s\nper_via = %d\nreach = %d\n' % (net, ratio, per_via, reach)


def plane_own(net, own, per_via, reach):
    """Issue 267: the entry with own_via (a count) instead of ratio."""
    return '[[bga.U1.plane]]\nnets = ["%s"]\nown_via = %d\nper_via = %d\nreach = %d\n' % (net, own, per_via, reach)


def reserve(net, rect):
    return '[[bga.U1.reserve]]\nnet = "%s"\nrect = %s\n' % (net, json.dumps(rect))


ROW_A, ROW_B = "S1  GND GND GND S2", "S3  S4  S5  S6  S7"
CHAIN = [ROW_A, ROW_B]
# the chain's sites but A2's two (5 x 2 array: site x = (i - 2.5) * 0.65, y = (j - 1) * 0.65)
CHAIN_RES = reserve("VA", [-0.325, -0.65, 0.975, 0.0])
CHAIN_SITES = [(i, j) for i in (2, 3, 4) for j in (0, 1)]
# all of them but (2, 1)
ONE_RES = reserve("VA", [-0.975, -0.65, -0.975, 0.0]) + reserve("VA", [-0.325, -0.65, -0.325, -0.65]) + reserve("VA", [0.325, -0.65, 0.975, 0.0])
ONE_SITES = [(1, 0), (1, 1), (2, 0), (3, 0), (3, 1), (4, 0), (4, 1)]
D_ROWS = ["S1 S2 S3 S4", "S5 VA VA S6", ". . . .", "VB . . VB"]
D_AVOID = [(i, j) for i in range(5) for j in (2, 3)]
CHANNEL = '[[bga.U1.channel]]\nfrom = "C1"\nto = "C4"\nmode = "avoid"\n'
E_ROWS = ["S1 S2 S3", "VA GND S4"]      # VA's sites (0, 1), (1, 1), (0, 2), (1, 2): x -0.975 .. -0.325, y 0 .. 0.65
E_SITES = [(0, 1), (0, 2), (1, 1), (1, 2)]

# name, rows, fan.toml [bga.U1] additions, the enumeration's arguments, {reserved sites by hand}
CASES = [
    ("a", ["S1  S2  S3  S4  S5", "S6  GND GND GND S7", "S8  S9  S10 S11 S12"], plane("GND", 1.5, 4, 1), {"policy": {"GND": (1.5, 4, 1)}}, None),
    ("b", ["S1  GND GND S2", "S3  S4  S5  S6"], plane("GND", 2, 4, 1) + reserve("VA", [0.0, -0.65, 0.65, 0.0]), {"policy": {"GND": (2, 4, 1)}},
     [(2, 0), (2, 1), (3, 0), (3, 1)]),
    ("c_reach0", CHAIN, plane("GND", 3, 4, 0) + CHAIN_RES, {"policy": {"GND": (3, 4, 0)}}, CHAIN_SITES),
    ("c_reach1", CHAIN, plane("GND", 3, 4, 1) + CHAIN_RES, {"policy": {"GND": (3, 4, 1)}}, CHAIN_SITES),
    ("c_reach2", CHAIN, plane("GND", 3, 4, 2) + CHAIN_RES, {"policy": {"GND": (3, 4, 2)}}, CHAIN_SITES),
    ("c_ratio1", CHAIN, plane("GND", 1, 4, 1) + CHAIN_RES, {"policy": {"GND": (1, 4, 1)}}, CHAIN_SITES),
    ("c_pervia2", CHAIN, plane("GND", 3, 2, 0) + ONE_RES, {"policy": {"GND": (3, 2, 0)}}, ONE_SITES),
    ("c_pervia1", CHAIN, plane("GND", 3, 1, 0) + ONE_RES, {"policy": {"GND": (3, 1, 0)}}, ONE_SITES),
    ("d_used", D_ROWS, CHANNEL, {"avoid": D_AVOID}, None),
    ("d_unused", ["S1 S2 S3 S4", ". VA VA .", ". . . .", "VB . . VB"], CHANNEL, {"avoid": D_AVOID}, None),
    ("e_reserve", E_ROWS, plane("GND", 1, 1, 0) + reserve("VA", [-0.975, 0.0, -0.325, 0.65]), {"policy": {"GND": (1, 1, 0)}}, E_SITES),
    ("e_via", ["S1 RZQ S2", "S3 S4 S5"], '[[bga.U1.via_only]]\nnets = ["RZQ"]\n', {"via_only": ("RZQ",)}, None),
    # the low-priority ball counted in the balls out; since issue 156 it is the second level (TWO below): the high-priority balls
    # first, here all five, so the enumeration's number is the high-priority balls' alone
    ("e_plan", ["S1 S2 S3", "S4 - S5"], 'unconnected = "low"\n', {}, None),
    ("e_skip", ["S1 S2 S3", "S4 - S5"], "", {}, None),
]

# Issue 156, the low-priority level: name, rows, fan.toml [bga.U1] additions (unconnected = "low" added; the same
# without it is the high-priority balls' run), the enumeration's arguments.
#   t_none  S1 S2 S3 / S4 - S5: the high-priority balls take both gaps of row A, the low-priority ball none (0 / 1, bound 0)
#   t_room  S1 . S3 S4 S5 / S6 - - S7 - / - S8 - . -: six low-priority balls, three get out beside the eight high-priority balls
#   t_gnd   S1 . S2 . S3 / - GND - GND - / S4 - . - S5: the high-priority balls' first level places the two GND vias without
#           seeing the low-priority balls; depending on which sites it takes (its best choices are equal for the high-priority
#           balls) 1 to 3 low-priority balls get out: the solver's must match the enumeration of its own choice
#   t_tie   S1 GND GND S2 / S3 - S4 -: GND ratio 2, reach 1: the high-priority level's via and tie stay, the low-priority balls 0 / 2
TWO = [
    ("t_none", ["S1 S2 S3", "S4 - S5"], "", {}),
    ("t_room", ["S1 .  S3 S4 S5", "S6 -  -  S7 -", "-  S8 -  .  -"], "", {}),
    ("t_gnd", ["S1 .  S2 .  S3", "-  GND -  GND -", "S4 -  .  -  S5"], "", {}),
    ("t_tie", ["S1 GND GND S2", "S3 - S4 -"], plane("GND", 2, 4, 1), {"policy": {"GND": (2, 4, 1)}}),
]


def two_level(root, bad):
    """Issue 156: each case of TWO solved with unconnected = "low" and without it. The high-priority balls' via sites and
    layers are the same in both (the first level is the run without low-priority balls); the run without them matches the
    enumeration's high-priority numbers; the low-priority balls out are the enumeration's for the high-priority level the solver chose (one of
    the enumeration's best), the bound is proven, those left are listed. -> {name: (plan product's BGA, skip's)},
    [summary]."""
    said, got = [], {}
    pos = lambda n: (int(n[1:]) - 1, LETTERS.index(n[0]))
    for name, rows, bga, kw in TWO:
        dp = folder(root, "tl_" + name, rows, 'unconnected = "low"\n' + bga)
        ds = folder(root, "ts_" + name, rows, bga)
        cp, prod_p, prob_p = assign.run(dp, quiet=True)
        cs, prod_s, prob_s = assign.run(ds, quiet=True)
        Dp, Ds = prod_p["bga"]["U1"], prod_s["bga"]["U1"]
        best, opts = enumerate_two_level(rows, **kw)
        high = lambda D: {n: json.dumps([d["via"] and d["via"]["site"], d["layer"]]) for n, d in D["balls"].items()
                          if d["kind"] not in ("low", "nc")}
        if prob_p or prob_s:
            bad.append("two levels %s: product check %r %r" % (name, prob_p[:2], prob_s[:2]))
        if high(Dp) != high(Ds):
            bad.append("two levels %s: the high-priority balls differ from the run without low-priority balls: %r" % (
                name, sorted(set(high(Dp).items()) ^ set(high(Ds).items()))[:4]))
        n_s = numbers(prod_s)
        if n_s != best:
            bad.append("two levels %s: high-priority balls %r, enumeration %r" % (name, n_s, best))
        key = (frozenset(tuple(v["site"]) for v in Dp["vias"]),
               frozenset(tie_strip(pos(t["balls"][0]), pos(t["balls"][1])) for t in Dp.get("ties", [])))
        Ph = Dp["solve"]["low"]
        lows = sorted(n for n, d in Dp["balls"].items() if d["kind"] == "low")
        left = sorted(n for n in lows if not Dp["balls"][n]["layer"])
        if key not in opts or Ph["out"] != opts[key] or Ph["bound"] != Ph["out"] or not Ph["proven"] or sorted(Ph["left"]) != left \
                or Dp["totals"]["low_out"] != Ph["out"] or Dp["solve"]["high"]["out"] != best["out"] or cp != (1 if left else 0):
            bad.append("two levels %s: low-priority balls %r (exit %d), enumeration %s for the solver's vias %r (all best: %r)" % (
                name, Ph, cp, opts.get(key), sorted(key[0]), sorted(set(opts.values()))))
        got[name] = (Dp, Ds)
        said.append("%s %d+%d/%d" % (name, Dp["solve"]["high"]["out"], Ph["out"], Ph["of"]))
    return got, said


def unused(root, bad, skip):
    """[bga.<ref>] unused (user 2026-12-08): t_room with unconnected = "low" and B2, B3 (two of its six balls without a
    net) left out: they stay kind "nc" (no via, no layer, not left), four low-priority balls are planned, the high-priority balls are
    those of the run without low-priority balls (`skip`: that run's BGA), the product check passes; a listed ball that carries
    a net (S1) and a name that is no ball (Z9) are refused. -> summary."""
    rows = TWO[1][1]
    d = folder(root, "un_t_room", rows, 'unconnected = "low"\nunused = ["B2", "B3"]\n')
    code, prod, problems = assign.run(d, quiet=True)
    D = prod["bga"]["U1"]
    high = lambda D_: {n: json.dumps([x["via"] and x["via"]["site"], x["layer"]]) for n, x in D_["balls"].items()
                       if x["kind"] not in ("low", "nc")}
    got = ([D["balls"][n]["kind"] for n in ("B2", "B3")], [D["balls"][n]["via"] or D["balls"][n]["layer"] for n in ("B2", "B3")],
           D["solve"]["low"]["of"], D["totals"]["low"], sorted(set(D["left"]) & {"B2", "B3"}), problems, high(D) == high(skip))
    if got != (["nc", "nc"], [None, None], 4, 4, [], [], True):
        bad.append("unused: %r, by hand (nc, no via or layer, 4 low-priority balls, not left, no problem, high-priority balls as without low-priority balls)" % (got,))
    for name, key in (("net", '"S1"'), ("none", '"Z9"')):
        try:
            data.load(folder(root, "un_" + name, rows, 'unconnected = "low"\nunused = [%s]\n' % key))
            bad.append("unused = [%s] was accepted" % key)
        except data.FanError:
            pass
    return "unused: B2, B3 left out (4 low-priority balls planned, high-priority balls unchanged), a ball with a net and an unknown name refused"


# Issue 167, the low-priority second solve ([cost] layer): name, rows, layers, fan.toml [cost] layer, the board's
# signal layers. With the count proven the same number again with the fewest low-priority vias, then the fewest on the
# layers that cost. The high-priority balls as without the key.
#   l_straight  S1 - S2 / S3 . ., L1 / L4: S3 takes the gap A1-A2; the low-priority ball A2 out straight from its pad (no
#               via) or down a via at its east corners to L4,
#               one out either way; layer = {} takes the pad
#   l_layer     S1 S2 S3 / S4 - S5, L1 / L4 / L6: S4 and S5 take the two gaps of row A on L1, so the low-priority ball B2 needs
#               a via (the count alone took L6); layer = {L6 = 1} puts it on L4
BOARD6 = BOARD.replace('roles = ["signal", "ground", "power", "signal"]', 'roles = ["signal", "ground", "power", "signal", "ground", "signal"]')
LEAST = [
    ("l_straight", ["S1 - S2", "S3 . ."], ("L1", "L4"), "{}", BOARD, (0, {"L1": 1})),
    ("l_layer", ["S1 S2 S3", "S4 - S5"], ("L1", "L4", "L6"), "{L6 = 1}", BOARD6, (1, {"L4": 1})),
]


def least(root, bad):
    """Issue 167: each case of LEAST solved with unconnected = "low" without and with [cost] layer: the high-priority balls'
    via sites and layers the same, the low-priority balls out the same, after the second solve the vias and layers by hand."""
    said = []
    for name, rows, layers, lay, board, want in LEAST:
        got = {}
        for key, top in (("count", ""), ("least", "[cost]\nlayer = %s\n" % lay)):
            d = folder(root, "%s_%s" % (name, key), rows, 'unconnected = "low"\n', layers=layers, top=top)
            open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(board)
            code, prod, problems = assign.run(d, quiet=True)
            D = prod["bga"]["U1"]
            lows = [n for n, b in D["balls"].items() if b["kind"] == "low"]
            got[key] = (code, problems, {n: (b["via"] and b["via"]["site"], b["layer"]) for n, b in D["balls"].items() if b["kind"] not in ("low", "nc")},
                        D["solve"]["low"]["out"], sum(1 for n in lows if D["balls"][n]["via"]),
                        dict(collections.Counter(D["balls"][n]["layer"] for n in lows if D["balls"][n]["layer"])), D["solve"]["low"].get("least"))
        c, l = got["count"], got["least"]
        if (c[0], c[1], l[0], l[1]) != (0, [], 0, []) or c[2] != l[2] or c[3] != l[3] or (l[4], l[5]) != want or not l[6] or l[6]["kept"] != "least":
            bad.append("least %s: count-only %r, with [cost] layer %r, by hand %r" % (name, c, l, want))
        said.append("%s: %d via(s) %s before, %d %s after" % (name, c[4], c[5], l[4], l[5]))
    return said


# Issue 167, the plane nets' ties and vias in one model: a 4 x 4 block of GND inside a ring of 20 signals that leave
# straight from their pads on L1 (all four sides; L1 / L4). GND ratio 4, per_via 1, reach 1, mesh = true. [cost]
# plane_via 0: every GND ball its own via (a tie costs [cost] tied 20, a via nothing); 30 (above tied): the vias down
# to ratio's floor, 4, every other ball one tie (orthogonal or diagonal through an empty via site) from a ball with
# one; never two diagonals through one site. Drawn by the geometry step (mesh): one piece of 16 either way.
MESH_ROWS = ["S1 S2 S3 S4 S5 S6", "S7 GND GND GND GND S8", "S9 GND GND GND GND S10", "S11 GND GND GND GND S12",
             "S13 GND GND GND GND S14", "S15 S16 S17 S18 S19 S20"]
# by hand / measured: plane_via -> (GND vias, balls on ties, of them on a diagonal, the assignment's pieces of GND on L1)
# Issue 259 (the three levels the only way): plane_via 30 gives 2 diagonal ties, not the two-level run's 5. Both are
# proven optima of the same cost solve, objective 1999960 either way (8a7fce1 two levels / 478eb84 three levels, no
# level-1 ball moved, so no LEVEL1_MOVE term): an equal optimum the three-level way reaches; the vias, the balls on
# ties and the pieces are unchanged.
MESH_WANT = {"0": (16, 0, 0, 16), "30": (4, 12, 2, 4)}


def mesh(root, bad):
    """Issue 167: MESH_ROWS solved with [cost] plane_via 0 and 30, drawn by the geometry step."""
    said = []
    for pv, want in MESH_WANT.items():
        d = folder(root, "mesh167_" + pv, MESH_ROWS, plane("GND", 4, 1, 1) + "mesh = true\n", sides=("N", "E", "S", "W"),
                   layers=("L1", "L4"), top="[cost]\nplane_via = %s\n" % pv)
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        S = D["planes"]["GND"]
        diag = [t for t in D.get("ties", []) if "site" in t]
        sites = collections.Counter(tuple(t["site"]) for t in diag)
        gcode, gprod, _ = geometry.run(d, quiet=True)
        G = gprod["bga"]["U1"]
        got = (S["vias"], len(S["tied"]), len(diag) if want[2] is not None else None, S["pieces"])
        if (code, problems, D["totals"]["left"], gcode, G["problems"]) != (0, [], 0, 0, []) or got != want or max(sites.values() or [0]) > 1 \
                or (G["mesh"]["GND"]["pieces"], G["mesh"]["GND"]["largest"]) != (1, 16) or (pv == "30" and not diag):
            bad.append("mesh plane_via %s: exit %d, %r, left %d, geometry %d %r; %r, by hand %r; diagonal sites %r; mesh %r" % (
                pv, code, problems[:2], D["totals"]["left"], gcode, G["problems"][:2], got, want, dict(sites), G["mesh"]["GND"]))
        said.append("plane_via %s: %d GND vias, %d on ties (%d diagonal), %d assigned pieces, drawn %d piece(s)" % (
            pv, S["vias"], len(S["tied"]), len(diag), S["pieces"], G["mesh"]["GND"]["pieces"]))
    return said


# Issue 169, ties worth something ([cost] tie_gain): MESH_ROWS with plane_via 30 and tie_gain 1: every tie that can
# be drawn is chosen, 24 orthogonal and one diagonal in each of the 9 sites between the GND balls (the 4 vias stand on
# the block's rim of sites), one piece. GAIN_ROWS: SX in the block's middle (C3), its way out north across the block:
# the signal leaves as without tie_gain (layer, side) and the ties give way to it.
GAIN_ROWS = ["S1 S2 S3 S4 S5 S6", "S7 GND GND GND GND S8", "S9 GND SX GND GND S10", "S11 GND GND GND GND S12",
             "S13 GND GND GND GND S14", "S15 S16 S17 S18 S19 S20"]
# rows, tie_gain -> (ties, of them diagonal, the assignment's pieces of GND)
GAIN_WANT = {("mesh", "0"): None, ("mesh", "1"): (33, 9, 1), ("sx", "0"): None, ("sx", "0.05"): (27, 8, 1), ("sx", "1"): (27, 8, 1)}


def tie_gain(root, bad):
    """Issue 169: GND ties with and without [cost] tie_gain; the signals' layers and sides the same either way."""
    said, got = [], {}
    for (name, tg), want in GAIN_WANT.items():
        rows = MESH_ROWS if name == "mesh" else GAIN_ROWS
        # issue 267: own_via = 4, as ratio 4 asked (16 / 4; GAIN_ROWS' 15 GND balls: ceil(15 / 4) = 4, no whole number)
        d = folder(root, "gain169_%s_%s" % (name, tg), rows, plane_own("GND", 4, 1, 1) + "mesh = true\n", sides=("N", "E", "S", "W"),
                   layers=("L1", "L4"), top="[cost]\nplane_via = 30\ntie_gain = %s\n" % tg)
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        S = D["planes"]["GND"]
        ties = D.get("ties", [])
        sig = {n: (b["layer"], b["exit"] and b["exit"]["side"]) for n, b in D["balls"].items() if b["kind"] == "signal"}
        gcode, gprod, _ = geometry.run(d, quiet=True)
        G = gprod["bga"]["U1"]
        got[name, tg] = (len(ties), sum(1 for t in ties if "site" in t), S["pieces"])
        if (code, problems, D["totals"]["left"], gcode, G["problems"]) != (0, [], 0, 0, []) or (want is not None and got[name, tg] != want):
            bad.append("tie_gain %s %s: exit %d %r, left %d, geometry %d %r; %r, by hand %r" % (
                name, tg, code, problems[:2], D["totals"]["left"], gcode, G["problems"][:2], got[name, tg], want))
        got[name, tg, "sig"] = sig
        said.append("%s tie_gain %s: %d ties (%d diagonal), %d assigned piece(s), drawn %d" % (
            name, tg, got[name, tg][0], got[name, tg][1], S["pieces"], G["mesh"]["GND"]["pieces"]))
    for name, tg in (("mesh", "1"), ("sx", "0.05"), ("sx", "1")):          # every signal out on the layer it had
        lay = lambda k: {n: v[0] for n, v in got[k].items()}
        if lay((name, "0", "sig")) != lay((name, tg, "sig")):
            bad.append("tie_gain %s %s: a signal changed layer: %r" % (name, tg, sorted(set(lay((name, "0", "sig")).items()) ^ set(lay((name, tg, "sig")).items()))))
    said.append("SX on %s by side %s without tie_gain, by side %s with it (N and W are as far)" % (
        got["sx", "0", "sig"]["C3"][0], got["sx", "0", "sig"]["C3"][1], got["sx", "1", "sig"]["C3"][1]))
    return said


# Issue 169, [cost] ring: the low-priority balls B3 (ring 2) and C3 (ring 3) can both reach the one slot of row A the high-priority
# balls leave free (A3-A4, north only, L1 / L4); one leaves there on L1, the other down a via to L4: one via either
# way. ring = [1, 10] keeps ring 2 off a via (B3 on L1, C3 on L4); ring = [1, 1, 10] the other way round.
RING_ROWS = ["S1 S2 S3 S4 S5", "S6 S7 - . S9", ". . - . .", ". . . . .", "S10 . . . ."]
RING_WANT = {"[1, 10]": {"B3": "L1", "C3": "L4"}, "[1, 1, 10]": {"B3": "L4", "C3": "L1"}}
PIN_E1 = '[[pin]]\nbga = "U1"\nballs = ["E1"]\nlayer = "L4"\n'      # S10 down a via, not up the empty columns on L1


def ring(root, bad):
    """Issue 169: RING_ROWS with unconnected = "low" and [cost] ring, the high-priority balls as without the key."""
    said, high = [], None
    for rg, want in RING_WANT.items():
        d = folder(root, "ring169_%d" % len(rg), RING_ROWS, 'unconnected = "low"\n' + PIN_E1, layers=("L1", "L4"), top="[cost]\nring = %s\n" % rg)
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        got = {n: D["balls"][n]["layer"] for n in want}
        r = {n: (b["layer"], b["via"] and b["via"]["site"]) for n, b in D["balls"].items() if b["kind"] == "signal"}
        Lq = D["solve"]["low"].get("least") or {}
        if (code, problems, got, Lq.get("kept")) != (0, [], want, "least") or (high is not None and r != high):
            bad.append("ring %s: exit %d %r, low-priority balls %r (by hand %r), least %r, high-priority balls %s" % (
                rg, code, problems[:2], got, want, Lq, "the same" if high is None or r == high else "changed"))
        high = r
        said.append("ring %s: B3 %s, C3 %s, low-priority vias by ring %s" % (rg, got["B3"], got["C3"], Lq.get("after", {}).get("rings")))
    return said


def run(root, bad):
    said, got_all = [], {}
    for name, rows, bga, kw, res in CASES:
        d = folder(root, "pl_" + name, rows, bga)
        code, prod, problems = assign.run(d, quiet=True)
        kw = dict(kw)
        if res is not None:
            kw["reserved"] = {s: "VA" for s in res}
            sites = sorted(tuple(s) for r in prod["bga"]["U1"]["reserves"] for s in r["sites"])
            if sites != sorted(res):
                bad.append("planes %s: reserved sites %r, by hand %r" % (name, sites, sorted(res)))
        got, want = numbers(prod, kw.get("avoid", ())), enumerate_best(rows, **kw)
        if problems or got != want:
            bad.append("planes %s: solver %r, enumeration %r, product check %r" % (name, got, want, problems[:3]))
        got_all[name] = (code, prod["bga"]["U1"], got, d)
        said.append("%s %d/%d/%d" % (name, got["out"], got["tied"], got["extra"]))
    return got_all, said
