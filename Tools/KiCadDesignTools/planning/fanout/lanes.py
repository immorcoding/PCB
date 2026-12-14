"""BGA fan-out, the small supplies' lanes (issue 211, `[solve] small_first = "lanes"`): every small supply ([[track]]
entry with width) gets its via site, layer and way out of the ball field before the integer programs decide the other
balls, as the official boards do it: a lane first, the signals in what is left. Pure Python, no solver, no random
number: the same data give the same plan, byte for byte, in well under a minute.

What it decides, per group (one ball, or two of one net that the entry's `join` lets leave as one track: "ball" on one
via, "via" the joiner's track to the lead's via), in the order must first, the wider class first, then by name:

  graph   a state is (lattice point of the layer, the direction it was entered by, thin or at class width, the side
          kept free in the last strip); a step crosses the strip between two via sites (data.Bga.flank). At its class
          width W a strip needs via sites free: data.max_vias (at 0.65 mm: one side for 0.2 - 0.33, both for 0.4) or,
          beside two empty ball positions, that side alone (data.ext_side, issue 206). Closed: the lattice points of
          the lanes already laid on that layer, the strips their joins fill, another net's supply block on a power
          layer (the track's half width, the clearance and the lane's stand-off), a lattice point that holds a via
          (an empty position's, an outward one). A thin start (no site asked for) is a state of its own, at THIN per
          mm, and only before the class width (the geometry step draws thin, then the class width, once).
  cost    the via sites newly kept free, each weighing [cost] lane_site (1 when absent) times the balls that still
          have it among their candidates (the balls that need a via: plane balls, signals and balls without a net from
          ring VIA_RING in, via-only balls, the small supplies not yet planned; a ball that may leave on the pad layer
          counts OPTIONAL); a site an earlier lane keeps free costs nothing, on any layer, so lanes of two layers stack
          on one row of sites and two lanes of one layer share the row between them. Plus LENGTH per mm, BEND per
          turn, SWITCH where a straight run changes the side it keeps free, NODE per lattice point of a signal layer
          (a power layer's are free: a lane there takes nothing from the signals). A site that surely holds a via (a
          back-side capacitor's, a pinned ball's only one, an earlier lane's own) cannot be kept free. A lattice point
          that is an empty position's via site is freed like a site (so lanes run beside an empty row, not on it).
  guard   a bipartite matching, kept as the lanes are laid: every ball that needs a via keeps a site of its own among
          its candidates (data: `sites`, the empty positions with `empty_sites`), each [[plane]] net as many as its
          ratio asks (tokens over the union of its balls' sites). A way that leaves some ball without a site is not
          taken: the sites of it that the starved balls wanted cost more (BUMP, doubled each time) and the search runs
          again, RETRIES times; after that they cannot be freed for this group at all (it goes round, or thin up to
          there), and the group records the balls that held it. A must group left thin is a failure, reported.
  again   when every group is laid, each is taken out and searched again with all the others in place (the same
          order, PASSES times at most); the new way is kept only where it is cheaper.
  swap    (round 4) two required groups whose lanes come within NEAR lattice steps are taken out together and laid
          the other way round; kept when the plan as a whole (_plan_price: each group priced on those before it, a
          site two lanes keep free counted once) costs less and no group is short or thinner (_swap).

-> plan(): {"fix": what the later solves keep (model.py B._small: per ball site, layer, nodes, thin, join; the
lattice points and join strips closed to other tracks; "free": the via sites no via may take), "record": the product's
`small_first.lanes` (JSON)}. Issue 238, [solve] lanes = "sites" (trial): planned as "all", then `reserve` releases the
best-effort groups and keeps only the sites their lanes kept free (budget [solve] lane_sites) in "free" (K333). Issue
239 ([cost] lane_via): `soft_sites` takes the same sites from such a plan without closing or releasing anything, each a
weight per via standing there (model.py). The assignment's count with the plan fixed is model.py's (`_lanes_level`): a group whose
lane costs a ball its way out is released there (`release`).
"""
import collections, heapq, math, time

from Tools.KiCadDesignTools.planning.fanout import data

LENGTH = 1.0          # per mm of lane
BEND = 1.0            # per turn
SWITCH = 2.0          # per change of the free side along a straight run
NODE = 0.3            # per lattice point of a signal layer
THIN = 200.0          # per mm of thin start (a must track's MUST times that)
MUST = 100.0
THIN_BEST = 10.0      # per mm of a best-effort lane's thin stretch (anywhere along it: it gives way to a part or a ball)
CHANGE = 1.0          # per change from class width to thin along a lane
RESERVED = 12.0       # a via site inside a corridor reserved for another net's way out, kept free by a lane
PINCH = 40.0          # a lane's via at a site that pinches another net's way out of its block (neck.pinches)
PART_SITE = 12.0      # a via site a back-side part's position needs (the placing model's capacitors without lanes)
OPTIONAL = 0.25       # the weight of a ball that may leave on the pad layer (it needs no via)
VIA_RING = 3          # signals and balls without a net from this ring in need a via (rings 1, 2 leave from the pad)
RETRIES = 6           # searches with the refused sites' cost raised before they are closed to the group
BUMP = 8.0
HARD_TRIES = 12       # searches more with refused sites closed
PASSES = 2            # passes of taking each group out and laying it again
NEAR = 2              # a group without a way: the groups with a lane within this many lattice steps of its balls are moved
STAND = 0.17          # mm a lane may stand off its lattice line (towards the free side / the empty positions)
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))
INF = float("inf")


def _key(n):
    return (len(n), n)


def needs_via(B, b):
    """A signal ball or a ball without a net that cannot leave from its pad: the pad layer is not among its layers, or
    it lies in ring VIA_RING or further in (and has another layer to leave on)."""
    return bool(b.sites) and (B.pad_layer not in b.layers or (B.ring(b.c, b.r) >= VIA_RING and len(b.layers) > 1))


# ---------------------------------------------------------------------------------------------------- the guard
class Guard:
    """The matching of the balls that need a via to via sites. Demands: ("b", ball) one site of its own; ("n", net, k)
    the k-th via of a [[plane]] net (any site of its balls)."""

    def __init__(self, B, small, placed=None, targets=None, held=(), closed=None, lows=(), cover=None):
        closed = closed or {}
        ok = lambda b, s: s not in closed or (b.net is not None and b.net in closed[s])
        self.cands, self.match, self.at, self.gone, self.active = {}, {}, {}, set(), set()
        self.want = collections.Counter()                    # site -> the balls that have it among their candidates
        self.sites_of = {}                                   # ball -> its candidates (for want)
        self.taken = {}                                      # site -> who surely has a via there
        self.pinned = {}                                     # small ball -> the site a capacitor holds for its net
        self.cover = {}                                      # a [[plane]] net's ball -> its candidates
        self.ties = collections.defaultdict(list)            # ... -> [(neighbour of its net, the site a diagonal tie passes)]
        for p, q in getattr(B, "tie_cands", ()):
            self.ties[p].append((q, None)), self.ties[q].append((p, None))
        for p, q, s in getattr(B, "diag_cands", ()):
            self.ties[p].append((q, tuple(s))), self.ties[q].append((p, tuple(s)))
        self.by_site = collections.defaultdict(set)          # site -> the [[plane]] balls whose cover it touches
        lows = set(lows)
        need = data.need_vias(B)
        tokens = {net: (targets or {}).get(net, k) for net, (_, k) in need.items()}
        by_net = collections.defaultdict(list)
        for n in sorted(B.balls, key=_key):
            b = B.balls[n]
            kind = "low" if n in lows else b.kind
            if kind == "nc" or not b.sites:
                continue
            cs = tuple(s for s in b.sites if ok(b, s))
            w = 1.0
            if kind == "plane" and b.policy is not None and b.net in tokens:
                by_net[b.net] += cs
                if cover is None or n in cover:              # it keeps a dog-bone or a tie to a neighbour with one
                    self.cover[n] = cs
            elif kind == "plane" or (kind == "track" and n not in small):
                if placed is not None and n not in placed:
                    continue
                self.cands["b", n] = cs
            elif kind == "track" or kind == "via":
                self.cands["b", n] = cs
            elif kind in ("signal", "low"):
                if needs_via(B, b):
                    self.cands["b", n] = cs
                elif list(b.layers) == [B.pad_layer]:
                    continue                                 # it takes no via at all
                else:
                    w = OPTIONAL
            else:
                continue
            self.sites_of[n] = (cs, w)
            for s in cs:
                self.want[s] += w
        blocks = getattr(B, "pad_blocks", None) or {}         # issue 196: a pad block's own vias stand inside it
        for net, k in sorted(tokens.items()):
            cs = tuple(sorted(set(by_net.get(net, ())), key=lambda s: (len(s), s)))
            pb = blocks.get(net)
            ins = tuple(s for s in cs if len(s) == 2 and pb["region"].contains(B.via_xy(s), pb["margin"])) if pb and pb.get("vias") else ()
            for i in range(k):
                self.cands["n", net, i] = ins if i < (pb["vias"] if ins else 0) else cs
        # the vias that are there already (the capacitors'): the site is taken, its net's demand met
        for s, net in sorted(held, key=lambda x: (len(x[0]), x[0], str(x[1]))):
            s = tuple(s)
            if s in self.taken:
                continue
            self.taken[s] = "%s (capacitor)" % net
            self.gone.add(s)
            toks = sorted(d for d in self.cands if d[0] == "n" and d[1] == net)
            if toks:
                del self.cands[toks[-1]]
                continue
            mine = [n for n in sorted(B.balls, key=_key) if B.balls[n].net == net and ("b", n) in self.cands
                    and s in B.balls[n].sites and n not in self.pinned]
            if mine and mine[0] in small:
                self.pinned[mine[0]] = s
            elif mine:
                del self.cands["b", mine[0]]
        # a ball with one candidate surely has its via there
        self.taken_net = {s: net for s, net in held}             # site -> the net of the via surely there
        for d in sorted(self.cands, key=str):
            cs = [s for s in self.cands[d] if s not in self.gone]
            if d[0] == "b" and len(cs) == 1 and d[1] not in small and cs[0] not in self.taken:
                self.taken[cs[0]] = d[1]
                self.taken_net[cs[0]] = B.balls[d[1]].net
        self.taken_net = {tuple(s): net for s, net in self.taken_net.items()}
        self.net_of = {n: B.balls[n].net for n in self.cover}
        for n, cs in self.cover.items():
            for s in cs:
                self.by_site[s].add(n)
            for q, s in self.ties[n]:
                if s is not None:
                    self.by_site[s].add(n)
                for s2 in B.balls[q].sites:
                    self.by_site[s2].add(n)
        self.active = set(self.cands)
        self.unmatched = []
        for d in sorted(self.cands, key=str):                # greedy first, then augmenting ways
            for s in self.cands[d]:
                if s not in self.gone and s not in self.at:
                    self.match[d], self.at[s] = s, d
                    break
        for d in sorted(self.cands, key=str):
            if d not in self.match and not self._augment(d)[0]:
                self.unmatched.append(d)
                self.active.discard(d)

    def _augment(self, d):
        """An augmenting way from demand d (breadth first, the candidates in their order). -> (True, None) or (False,
        the demands reached: a set without enough sites)."""
        prev, seen, queue = {}, {d}, collections.deque([d])
        while queue:
            x = queue.popleft()
            for s in self.cands[x]:
                if s in self.gone or s in prev:
                    continue
                prev[s] = x
                y = self.at.get(s)
                if y is None:
                    while True:
                        x2 = prev[s]
                        old = self.match.get(x2)
                        self.match[x2], self.at[s] = s, x2
                        if x2 == d:
                            return True, None
                        s = old
                if y not in seen:
                    seen.add(y)
                    queue.append(y)
        return False, seen

    def snap(self):
        return dict(self.match), dict(self.at), set(self.gone), set(self.active)

    def restore(self, snap):
        self.match, self.at, self.gone, self.active = snap

    def take(self, sites, drop=()):
        """The sites leave the pool (kept free, or a lane's own via), the demands `drop` (the lane's balls) with them.
        -> (True, None), or (False, (the demand left without a site, the demands that share its want)) with nothing
        changed."""
        snap = self.snap()
        for d in drop:
            if d in self.active:
                self.active.discard(d)
                s = self.match.pop(d, None)
                if s is not None:
                    del self.at[s]
        out = []
        for s in sorted(sites, key=lambda s: (len(s), s)):
            if s in self.gone:
                continue
            self.gone.add(s)
            y = self.at.pop(s, None)
            if y is not None:
                del self.match[y]
                out.append(y)
        for y in out:
            ok, seen = self._augment(y)
            if not ok:
                self.restore(snap)
                clash = sorted((s for s in sites if any(s in self.cands[x] for x in seen)), key=lambda s: (len(s), s))
                who = sorted({x[1] for x in seen if any(s in self.cands[x] for s in clash)}, key=_key)
                return False, {"ball": y[1], "sites": clash, "with": who[:8]}
        for n in sorted({n for s in sites for n in self.by_site.get(s, ())}, key=_key):
            if not self._covered(n):
                self.restore(snap)
                near = set(self.cover[n]) | {s for q, t in self.ties[n] for s in tuple(self.cover.get(q, ())) + ((t,) if t else ())}
                return False, {"ball": n, "sites": sorted((s for s in sites if s in near), key=lambda s: (len(s), s)), "with": [n], "tie": True}
        return True, None

    def _covered(self, n):
        """A [[plane]] net's ball keeps a site of its own, or a tie to a neighbour of its net that keeps one (a diagonal
        tie through a site without a sure via). A site that surely holds another net's via (a ball's only candidate,
        a capacitor's) is no site of its (issue 211 round 4: V20, GND, between U19's pinned via, U20's and V19's)."""
        net = self.net_of.get(n)
        ok = lambda s: s not in self.gone and self.taken_net.get(s, net) == net
        if any(ok(s) for s in self.cover[n]):
            return True
        return any((t is None or t not in self.taken) and any(ok(s) for s in self.cover.get(q, ()))
                   for q, t in self.ties[n])


# ---------------------------------------------------------------------------------------------------- the state
class State:
    """What the lanes laid so far hold: the sites kept free, the sure vias, per layer the lattice points and edges
    taken, the strips closed."""

    def __init__(self, B, G):
        self.B, self.G = B, G
        self.freed = {}                                      # site -> the groups that keep it free
        self.occupied = dict(G.taken)                        # site -> who
        self.used = collections.defaultdict(dict)            # layer -> {lattice point: group}
        self.edges = collections.defaultdict(set)            # layer -> the lanes' lattice edges
        self.strips = collections.defaultdict(set)           # layer -> edges closed (joins, the strips beside a 206 lane)
        self.want = collections.Counter(G.want)
        self.done = set()                                    # the small balls with a lane
        self.universe = set(G.want) | set(B.empty_sites) | set(getattr(B, "out_sites", {}) or {})


def _shut(B, L, W, net):
    """The lattice edges and rim points of layer L closed to a lane W wide: in another net's supply block or nearer to
    it than half the width, the clearance and the lane's stand-off (issue 196's blocks: no other net's track there)."""
    edges, rims = set(), set()
    regs = [reg for (net_, lay), reg in sorted((getattr(B, "regions", None) or {}).items()) if lay == L and net_ != net]
    edges |= set((getattr(B, "block_edges", None) or {}).get(L, ()))
    rims |= set((getattr(B, "block_rims", None) or {}).get(L, ()))
    if not regs or L == B.pad_layer:
        return edges, rims
    keep = W / 2 + B.rules["clearance"] + STAND
    pitch = max(B.px, B.py)
    for reg in regs:
        x0, y0, x1, y1 = reg.box
        for a, b in B.edges(L):
            pa, pb = B.xy(*a), B.xy(*b)
            if max(pa[0], pb[0]) < x0 - keep - pitch or min(pa[0], pb[0]) > x1 + keep + pitch \
                    or max(pa[1], pb[1]) < y0 - keep - pitch or min(pa[1], pb[1]) > y1 + keep + pitch:
                continue
            if reg._in(pa, 0.0) or reg._in(pb, 0.0) or reg.clear_seg(pa, pb) < keep - 1e-9:
                edges.add((a, b))
        for n in B.nodes(L):
            if B.rim_sides(L, n):
                p = B.xy(*n)
                if reg._in(p, 0.0) or -reg.clear(p) < keep - 1e-9:
                    rims.add(n)
    return edges, rims


class Planner:
    def __init__(self, P, B, placed=None, targets=None, cap_fix=None, lows=(), cover=None, demand=None):
        self.P, self.B = P, B
        self.demand = {tuple(s_): net for s_, net in (demand or {}).items()}      # site -> the net of the part's via there
        self.coef = float(P.cost.get("lane_site") or 0.0) or 1.0
        self.join_cost = float(P.cost.get("joined") or 0.0)     # issue 229: a join's price (0: joined first, as before)
        self.small = sorted((n for n, b in B.balls.items() if b.small), key=_key)
        cap_fix = cap_fix or {}
        self.cap_fix = cap_fix
        self.guard_args = dict(placed=placed, targets=targets, held=sorted(cap_fix.get("must", ()), key=str),
                               closed=dict(cap_fix.get("closed", {})), lows=tuple(sorted(lows)), cover=cover)
        self.nodes = {L: set(B.nodes(L)) for L in B.layers if L != B.pad_layer}
        self.shut = {}
        self.groups = self._groups()
        self.group_of = {n: g for g in self.groups for n in g["balls"]}
        # [solve] lanes: the groups laid ("must": the required ones; the others stay tracks like any other, and keep a way)
        self.todo = [g for g in self.groups if g["must"] or P.solve.get("lanes", "must") in ("all", "sites")]     # 238: "sites"
        # issue 238: with lanes = "sites" the best-effort groups may be planned on [solve] lane_layers (their lanes are
        # not fixed, only the sites they keep free: the assignment keeps the entries' own layers)
        self.lane_layers = [L for L in (P.solve.get("lane_layers") or ()) if L in self.nodes] \
            if P.solve.get("lanes", "must") == "sites" else []
        from Tools.KiCadDesignTools.planning.fanout import neck
        self.pinch_t = collections.defaultdict(set)          # site -> the nets whose way out a via there pinches
        for (net_, s_), ts in neck.pinches(B).items():
            for t in ts:
                self.pinch_t[tuple(t)].add(net_)
        lows_ = set(lows)
        self.others = sorted((n for n, b in B.balls.items() if n not in lows_ and not b.small
                              and b.kind in ("track", "via") and getattr(b, "net", None)), key=_key)

    def lay(self, n):
        """The layers ball n is planned on: its own, or (issue 238, lanes = "sites", a best-effort ball) lane_layers."""
        b = self.B.balls[n]
        return list(self.lane_layers) if self.lane_layers and b.small and not b.must else list(b.layers)

    # ---- groups
    def _groups(self):
        """The groups in their order: {"id", "balls", "must", "width", "joins": [(kind, lead, joiner, lead's site,
        joiner's site)]}. Two balls are one group when a join of the data names both (the first such partner)."""
        B = self.B
        pair = {}
        cands = [("ball", p, q, s, s) for p, q, s in B.ball_joins] + \
                [(k, a, b, sa, sb) for p, q, s1, s2 in B.join_cands if B.balls[p].small and B.balls[q].small
                 for k, a, b, sa, sb in (("via", p, q, s1, s2), ("via", q, p, s2, s1))]
        for kind, p, q, _, _ in cands:
            if p not in pair and q not in pair:
                pair[p], pair[q] = q, p
        out, seen = [], set()
        for n in self.small:
            if n in seen:
                continue
            balls = sorted({n, pair.get(n, n)}, key=_key)
            seen |= set(balls)
            out.append({"balls": balls, "must": any(B.balls[m].must for m in balls), "width": max(B.balls[m].width for m in balls),
                        "joins": [c for c in cands if {c[1], c[2]} == set(balls)] if len(balls) == 2 else []})
        out.sort(key=lambda g: (not g["must"], -g["width"], _key(g["balls"][0])))
        for k, g in enumerate(out):
            g["id"] = k
        return out

    def fresh(self):
        G = Guard(self.B, set(self.small), **self.guard_args)
        return State(self.B, G)

    # ---- the search
    def _options(self, S, g, part=None):
        """The ways a group may start: {"lead", "joiner", "kind", "sites", "layer", "strip", "skip"}; part: one ball of
        a group of two laid alone."""
        B, out = self.B, []
        own = lambda s, n: S.occupied.get(s) is None or S.G.pinned.get(n) == s
        ban = getattr(self, "ban", None) or {}               # issue 229: an alternative's search (`alternatives`)
        site_ok = lambda n, s: s in B.balls[n].sites and s not in S.freed and own(s, n) and \
            (S.G.pinned.get(n) in (None, s)) and s in S.G.cands.get(("b", n), ()) and s not in ban.get(n, ())
        if part is None and len(g["balls"]) == 2:
            for kind, lead, joiner, sl, sj in g["joins"]:
                if not (site_ok(lead, sl) and site_ok(joiner, sj)):
                    continue
                for L in self.lay(lead):
                    if L not in self.lay(joiner) or L == B.pad_layer:
                        continue
                    o = {"lead": lead, "joiner": joiner, "kind": kind, "sites": [sl] if kind == "ball" else [sl, sj], "layer": L,
                         "strip": None, "skip": ()}
                    if kind == "via":
                        if data.join_in_block(B, sl, sj, L, B.balls[lead].net, g["width"]):     # issue 213, K221
                            continue
                        o["strip"] = data.join_strip(sl, sj)
                        o["skip"] = tuple(data.join_side(B, sl, sj))
                        if o["strip"] in S.strips[L] or o["strip"] in S.edges[L]:
                            continue
                        # the join track passes beside these empty positions: no via there
                        o["beside"] = tuple((q[0], q[1], 0) for q in o["strip"] if (q[0], q[1], 0) in S.universe)
                        if any(s_ in S.occupied for s_ in o["beside"]):
                            continue
                    out.append(o)
            return out
        n = part or g["balls"][0]
        b = B.balls[n]
        sites = [s for s in b.sites if site_ok(n, s)]
        for L in self.lay(n):
            if L == B.pad_layer:
                continue
            for s in sites:
                out.append({"lead": n, "joiner": None, "kind": None, "sites": [s], "layer": L, "strip": None, "skip": ()})
        return out

    def _search(self, S, g, o, bump, hard):
        """The cheapest way out for option o. -> None or {"cost", "nodes", "thin", "free", "pars", "thin_mm", "opt"}."""
        B, L, W = self.B, o["layer"], g["width"]
        net = B.balls[o["lead"]].net
        if (L, W, net) not in self.shut:
            e_, r_ = _shut(B, L, W, net)
            if self.cap_fix and L == self.cap_fix.get("layer"):          # under a capacitor, through a pad block
                e_ = e_ | set(self.cap_fix.get("blocked", ()))
            self.shut[L, W, net] = (e_, r_)
        shut_e, shut_r = self.shut[L, W, net]
        nodes, used, strips = self.nodes[L], S.used[L], S.strips[L]
        own = set(o["sites"])
        members = [n for n in (o["lead"], o["joiner"]) if n]
        mine = collections.Counter()
        for n in g["balls"]:
            for s in S.G.sites_of.get(n, ((), 0))[0]:
                mine[s] += S.G.sites_of[n][1]
        sides = set(B.classes[B.balls[o["lead"]].cls]["sides"])
        thin_w = THIN * MUST if g["must"] else THIN_BEST
        dem = self.demand
        signal = L in B.sig_layers

        resv = getattr(B, "reserved", None) or {}

        def blocked(s):
            return s in own or s in hard or (s in S.occupied)

        def is_free(s):
            return s in S.freed or s not in S.universe

        def c_free(s):
            if is_free(s):
                return 0.0
            return self.coef * max(0.0, S.want.get(s, 0.0) - mine.get(s, 0.0)) + bump.get(s, 0.0) + (PART_SITE if s in dem else 0.0) +                 (RESERVED if resv.get(s, {net}) - {net} else 0.0)      # (a site reserved for another net's way out)

        start_cost = 0.0
        for s in o["sites"]:
            if s in hard:
                return None
            start_cost += self.coef * max(0.0, S.want.get(s, 0.0) - mine.get(s, 0.0)) + bump.get(s, 0.0)
            if s in dem and dem[s] != net:                   # a part's via of another net stands there
                start_cost += PART_SITE
            if self.pinch_t.get(s, set()) - {net}:           # its via would pinch a block's way out (issue 213)
                start_cost += PINCH
        jfree = tuple(o.get("beside", ()))
        for s in jfree:
            if s in hard:
                return None
            start_cost += c_free(s)
        for n_ in members:                                   # a part's via of its net at another of its sites: there
            if any(dem.get(s_) == net for s_ in B.balls[n_].sites) and not any(dem.get(s_) == net for s_ in o["sites"]):
                start_cost += PART_SITE

        def enter(b):
            """Entering lattice point b: (cost, the site freed there) or None."""
            if b not in nodes or b in used or ("node", b) in hard:
                return None
            c, need = (NODE if signal else 0.0), ()
            rim = B.rim_sides(L, b)
            if rim:
                c = 0.0
                if b in shut_r or not any(x in sides for x in rim):
                    return None
            es = (b[0], b[1], 0)
            if es in own:
                return (c, ())
            if es in S.occupied or es in hard:
                return None
            if es in S.universe:                             # an empty position's via site under the lane: free
                c += c_free(es)                              # (named even when an earlier lane keeps it free
                need = (es,)                                 # already: that lane may be released)
            return (c, need)

        heap, best, parent = [], {}, {}
        first = B.feed(L, o["sites"][0])
        d0 = math.hypot(B.px, B.py) / 2 if len(o["sites"][0]) == 2 else 0.0
        R_ = B.rules
        keep_ = max(R_["via"] / 2 + R_["clearance"], R_["hole"] / 2 + R_["hole_clearance"])
        tight = len(o["sites"][0]) == 2 and W / 2 + keep_ > min(B.px, B.py) / math.sqrt(2) + 1e-9
        for q in first:
            if q in o["skip"]:
                continue
            e = enter(q)
            if e is None:
                continue
            st = (q, -1, 0, 2)
            c = start_cost + e[0] + LENGTH * d0
            beside0 = ()
            if tight:
                # from a corner via into its first cell at class width: the two corner sites of that cell next to
                # the via stand nearer the 45 degree piece than the width allows (0.4 on a 0.65 pitch): free
                s0 = o["sites"][0]
                beside0 = tuple(x for x in ((q[0], q[1]), (q[0] + 1, q[1]), (q[0] + 1, q[1] + 1), (q[0], q[1] + 1))
                                if x != s0 and (x[0] == s0[0] or x[1] == s0[1]) and x not in own and x in S.universe)
                if any(blocked(x) for x in beside0):         # (not to be had: the piece from the via stays thin)
                    beside0 = ()
                    c += thin_w * d0
                else:
                    c += sum(c_free(x) for x in beside0)
            if c < best.get(st, INF):
                best[st] = c
                parent[st] = (None, tuple(e[1]) + jfree + beside0, (), None, False)
                heapq.heappush(heap, (c, st))
        goal = None
        while heap:
            c, st = heapq.heappop(heap)
            if c > best.get(st, INF) + 1e-12:
                continue
            a, d, mode, side = st
            if B.rim_sides(L, a):
                goal = st
                break
            for k, (dx, dy) in enumerate(DIRS):
                if d >= 0 and (k + 2) % 4 == d:
                    continue
                b = (a[0] + dx, a[1] + dy)
                e = enter(b)
                if e is None:
                    continue
                key = (min(a, b), max(a, b))
                if key in strips or key in shut_e:
                    continue
                ln = B.px if dx else B.py
                base = c + e[0] + LENGTH * ln + (BEND if d >= 0 and k != d else 0.0)
                if mode == 0 or not g["must"]:               # thin goes on thin; a best-effort lane may turn thin
                    st2 = (b, k, 0, 2)
                    c2 = base + thin_w * ln + (CHANGE if mode else 0.0)
                    if c2 < best.get(st2, INF) - 1e-12:
                        best[st2] = c2
                        parent[st2] = (st, e[1], (), None, False)
                        heapq.heappush(heap, (c2, st2))
                fl, width = B.flank(L, key[0], key[1])
                m = data.max_vias(B, W, width)
                ways = []                                    # (cost, side, the sites it frees, the strip it closes)
                if m >= 2:
                    ways.append((0.0, 2, (), None))
                elif m == 1:
                    for i, s in enumerate(fl):
                        if not blocked(s):
                            ways.append((c_free(s), i, (s,), None))
                elif m == 0:
                    if not blocked(fl[0]) and not blocked(fl[1]):
                        ways.append((c_free(fl[0]) + c_free(fl[1]), 2, tuple(fl), None))
                    for s_, par in data.ext_side(B, L, key[0], key[1], W):
                        other = fl[1 - fl.index(s_)]
                        if blocked(s_) or (is_free(other) and not blocked(other)):
                            continue
                        if par in strips or par in S.edges[L] or par[0] in used or par[1] in used:
                            continue
                        ways.append((c_free(s_), fl.index(s_), (s_,), par))
                for wc, sd, need, par in ways:
                    turn = SWITCH if (d == k and side in (0, 1) and sd in (0, 1) and sd != side) else 0.0
                    st2 = (b, k, 1, sd)
                    c2 = base + wc + turn
                    if c2 < best.get(st2, INF) - 1e-12:
                        best[st2] = c2
                        parent[st2] = (st, e[1], need, par, True)
                        heapq.heappush(heap, (c2, st2))
        if goal is None:
            return None
        path, free, pars, wide, under, beside = [], set(), set(), [], set(), []
        st = goal
        while st is not None:
            prev, nneed, sneed, par, w_ = parent[st]
            path.append(st[0])
            free |= set(nneed) | set(sneed)
            under |= set(nneed)
            beside.append(sorted(set(sneed) - own, key=lambda x: (len(x), x)))
            if par is not None:
                pars.add(par)
            wide.append(w_)
            st = prev
        path.reverse()
        wide.reverse()                                       # wide[i]: the step into path[i] was at class width
        beside.reverse()
        thin = next((i - 1 for i in range(1, len(path)) if wide[i]), None) if len(path) > 1 else 0
        steps = [B.px if p[0] != q[0] else B.py for p, q in zip(path, path[1:])]
        return {"cost": best[goal], "nodes": path, "thin": thin, "free": free - own, "pars": pars,
                "wide": wide[1:], "under": under - own, "beside": beside[1:],
                "thin_mm": round(sum(x for x, w_ in zip(steps, wide[1:]) if not w_), 4), "mm": round(sum(steps), 4), "opt": o}

    def _best(self, S, g, bump, hard, part=None):
        got = None
        for o in self._options(S, g, part):
            r = self._search(S, g, o, bump, hard)
            if r is not None and (got is None or r["cost"] < got["cost"] - 1e-9):
                got = r
        return got

    def _lay(self, S, g, part=None):
        """One group (or one ball of it) laid on S with the guard. -> its lane (committed) or None, the balls that
        held it."""
        bump, hard, held = {}, set(), []
        B = self.B
        for attempt in range(RETRIES + HARD_TRIES):
            r = self._best(S, g, bump, hard, part)
            if r is None:
                return None, held
            o = r["opt"]
            members = [n for n in (o["lead"], o["joiner"]) if n]
            sites = set(r["free"]) | set(o["sites"])
            snap = self._snapshot(S)
            ok, why = S.G.take(sites, [("b", n) for n in members])
            if ok:
                self._commit(S, g, r)
                lost = self._stranded(S, g, r)
                if not lost:
                    return r, held
                # a small supply still without a lane has no way left (this lane took the lattice points or the sites
                # round its ball): the lane is searched again without those; a ball that had no way before is not its
                self._restore(S, snap)
                lost = [n for n in lost if self._has_way(S, n)]
                block = set()
                for n in lost:
                    b_ = B.balls[n]
                    feeds = {q for L_ in (self.lay(n) if b_.small else b_.layers) if L_ != B.pad_layer for s_ in b_.sites
                             for q in B.feed(L_, s_)}
                    if not b_.small:                         # (another ball: the lattice points round it too)
                        feeds |= {q for q in r["nodes"] if max(abs(q[0] - b_.c), abs(q[1] - b_.r)) <= 1}
                    block |= {("node", q) for q in r["nodes"] if q in feeds} | {s_ for s_ in sites if s_ in b_.sites}
                block -= hard
                if not lost or not block:
                    S.G.take(sites, [("b", n) for n in members])
                    self._commit(S, g, r)
                    return r, held
                held.append({"ball": lost[0], "with": lost[:8], "way": True,
                             "sites": sorted((list(x) for x in block if x[0] != "node"), key=lambda x: (len(x), x)),
                             "nodes": sorted(list(x[1]) for x in block if x[0] == "node")})
                hard |= block
                continue
            clash = why.pop("sites")
            held.append(dict(why, sites=[list(s) for s in clash]))
            if not clash:
                return None, held
            for s in clash:
                if attempt < RETRIES:
                    bump[s] = bump.get(s, 0.0) * 2 + BUMP
                else:
                    hard.add(s)
        return None, held

    def _stranded(self, S, g, r):
        """The small supplies still without a lane, within NEAR lattice steps of lane r, that have no way out on S."""
        B, out = self.B, []
        for n in self.small + self.others:
            if n in S.done or n in g["balls"]:
                continue
            b = B.balls[n]
            if min(max(abs(q[0] - b.c), abs(q[1] - b.r)) for q in r["nodes"]) > NEAR:
                continue
            if not self._has_way(S, n):
                out.append(n)
        return out

    def _has_way(self, S, n):
        """A ball not (yet) laid keeps a way: a small supply a lane of its own (thin counts for a best-effort one); a
        via-only ball a via site; any other track ball a via site and from it, on one of its layers, lattice points
        no lane holds as far as the field's edge (or the pad layer from the two outer rings)."""
        B, b = self.B, self.B.balls[n]
        if b.small:
            return self._best(S, self.group_of[n], {}, set(), part=n) is not None
        sites = [s for s in b.sites if s not in S.freed and S.occupied.get(s) is None]
        if b.kind == "via":
            return bool(sites)
        if B.pad_layer in b.layers and B.ring(b.c, b.r) <= 2:
            return True
        for L in b.layers:
            if L == B.pad_layer:
                continue
            used, nodes = S.used[L], self.nodes[L]
            todo = [q for s in sites for q in B.feed(L, s) if q in nodes and q not in used]
            seen = set(todo)
            while todo:
                q = todo.pop()
                if B.rim_sides(L, q):
                    return True
                for dx, dy in DIRS:
                    p = (q[0] + dx, q[1] + dy)
                    if p in nodes and p not in used and p not in seen:
                        seen.add(p)
                        todo.append(p)
        return False

    def _commit(self, S, g, r):
        o, L = r["opt"], r["opt"]["layer"]
        S.done |= {n for n in (o["lead"], o["joiner"]) if n}
        for s in r["free"]:
            S.freed.setdefault(s, set()).add(g["id"])
        for s in o["sites"]:
            S.occupied[s] = o["lead"]
        for q in r["nodes"]:
            S.used[L][q] = g["id"]
        for a, b in zip(r["nodes"], r["nodes"][1:]):
            S.edges[L].add((min(a, b), max(a, b)))
        S.strips[L] |= set(r["pars"])
        if o["strip"] is not None:
            S.strips[L].add(o["strip"])
        for n in (o["lead"], o["joiner"]):
            if n:
                cs, w = S.G.sites_of.get(n, ((), 0.0))
                for s in cs:
                    S.want[s] -= w

    def _group(self, S, g):
        """A group laid: joined where the data lets it, else (or where that leaves it thin and apart it does not)
        each ball alone. -> [lanes]."""
        if len(g["balls"]) == 1:
            r, held = self._lay(S, g)
            return [r] if r else [], held
        snap = self._snapshot(S)
        r, held = self._lay(S, g)
        if r is not None and r["thin"] == 0 and self.join_cost <= 0:
            return [r], held
        joined = (self._snapshot(S), r, held)
        self._restore(S, snap)
        apart, held2 = [], []
        for n in g["balls"]:
            x, h = self._lay(S, g, part=n)
            held2 += h
            if x is not None:
                apart.append(x)
        thin_j = r["thin_mm"] if r is not None else INF
        thin_a = sum(x["thin_mm"] for x in apart) if len(apart) == 2 else INF
        if self.join_cost > 0 and r is not None and len(apart) == 2 and thin_a <= thin_j + 1e-9:
            # issue 229, [cost] joined: two balls of one small supply on one via cost this more than one via each (each
            # via may then carry its own back-side part); both priced on the plan before either was laid
            cur = self._snapshot(S)
            self._restore(S, snap)
            pj, pa = self._price(S, g, [r]), self._price(S, g, apart)
            self._restore(S, cur)
            g["join_price"] = {"joined": round(pj, 3), "apart": round(pa, 3), "cost": self.join_cost}
            if pa <= pj + self.join_cost + 1e-9:
                return apart, held2
            self._restore(S, joined[0])
            return [r], held
        if r is not None and thin_j <= thin_a + 1e-9:
            self._restore(S, joined[0])
            return [r], held
        return apart, held2

    def _snapshot(self, S):
        return (S.G.snap(), {s: set(v) for s, v in S.freed.items()}, dict(S.occupied), {L: dict(v) for L, v in S.used.items()},
                {L: set(v) for L, v in S.edges.items()}, {L: set(v) for L, v in S.strips.items()}, collections.Counter(S.want),
                set(S.done))

    def _restore(self, S, snap):
        g_, freed, occ, used, edges, strips, want, done = snap
        S.done = set(done)
        S.G.restore((dict(g_[0]), dict(g_[1]), set(g_[2]), set(g_[3])))
        S.freed = {s: set(v) for s, v in freed.items()}
        S.occupied = dict(occ)
        S.used = collections.defaultdict(dict, {L: dict(v) for L, v in used.items()})
        S.edges = collections.defaultdict(set, {L: set(v) for L, v in edges.items()})
        S.strips = collections.defaultdict(set, {L: set(v) for L, v in strips.items()})
        S.want = collections.Counter(want)

    def _replay(self, laid, skip):
        """A fresh state with every group's lanes but `skip`'s, in the groups' order."""
        S = self.fresh()
        for g in self.groups:
            if g["id"] == skip:
                continue
            for r in laid.get(g["id"], ()):
                o = r["opt"]
                S.G.take(set(r["free"]) | set(o["sites"]), [("b", n) for n in (o["lead"], o["joiner"]) if n])
                self._commit(S, g, r)
        return S

    def _price(self, S, g, lanes):
        """What the group's lanes cost on S (the others in place): the search's own terms."""
        B, total = self.B, 0.0
        seen = set()
        for r in lanes:
            o, L = r["opt"], r["opt"]["layer"]
            mine = collections.Counter()
            for n in g["balls"]:
                for s in S.G.sites_of.get(n, ((), 0))[0]:
                    mine[s] += S.G.sites_of[n][1]
            for s in list(r["free"]) + list(o["sites"]):
                if s in seen or s in S.freed or s not in S.universe:
                    continue
                seen.add(s)
                total += self.coef * max(0.0, S.want.get(s, 0.0) - mine.get(s, 0.0)) + (PART_SITE if s in self.demand else 0.0)
            nd = r["nodes"]
            k = len(nd) - 1 if r["thin"] is None else r["thin"]
            total += LENGTH * (r["mm"] + (math.hypot(B.px, B.py) / 2 if len(o["sites"][0]) == 2 else 0.0))
            total += (THIN * MUST if g["must"] else THIN_BEST) * r["thin_mm"]
            total += CHANGE * sum(1 for x, y in zip(r["wide"], r["wide"][1:]) if x and not y)
            total += NODE * sum(1 for q in nd if not B.rim_sides(L, q)) if L in B.sig_layers else 0.0
            dirs = [(q[0] - p[0], q[1] - p[1]) for p, q in zip(nd, nd[1:])]
            total += BEND * sum(1 for x, y in zip(dirs, dirs[1:]) if x != y)
        return total

    def run(self):
        t0 = time.time()
        S = self.fresh()
        unmatched = [d[1] for d in S.G.unmatched]
        laid, held = {g["id"]: [] for g in self.groups}, {}
        for g in self.todo:
            laid[g["id"]], held[g["id"]] = self._group(S, g)
        rescued = self._rescue(laid, held)
        passes = []
        for p in range(PASSES):
            moved = []
            for g in self.todo:
                old = laid[g["id"]]
                S2 = self._replay(laid, g["id"])
                before = self._price(S2, g, old) if len(old) == self._tracks(g, old) else INF
                snap = self._snapshot(S2)
                new, h = self._group(S2, g)
                self._restore(S2, snap)
                after = self._price(S2, g, new) if new and len(new) == self._tracks(g, new) else INF
                if after < before - 1e-6:
                    laid[g["id"]], held[g["id"]] = new, h
                    moved.append({"group": g["balls"], "before": None if before == INF else round(before, 3), "after": round(after, 3)})
            passes.append(moved)
            if not moved:
                break
        rescued += self._rescue(laid, held)
        swapped = self._swap(laid, held)                     # issue 211 round 4: two required groups the other way round
        S = self._replay(laid, None)
        out = self._result(S, laid, held, passes, unmatched, rescued, round(time.time() - t0, 2))
        out["record"]["swapped"] = swapped
        self.laid = {k: list(v) for k, v in laid.items()}     # issue 229: for `alternatives`
        out["planner"] = self
        return out

    def _plan_price(self, laid):
        """What the plan costs as a whole: the groups in their order, each priced on the lanes before it (a site two
        lanes keep free counted once), the groups without all their lanes first. -> (groups short, required thin mm,
        price)."""
        S, short, thin, total = self.fresh(), 0, 0.0, 0.0
        for g in self.todo:
            lanes_ = laid.get(g["id"], [])
            if not lanes_ or len(lanes_) != self._tracks(g, lanes_) or not self._whole(g, lanes_):
                short += 1
            if g["must"]:
                thin += sum(r["thin_mm"] for r in lanes_)
            total += self._price(S, g, lanes_)
            for r in lanes_:
                o = r["opt"]
                S.G.take(set(r["free"]) | set(o["sites"]), [("b", n) for n in (o["lead"], o["joiner"]) if n])
                self._commit(S, g, r)
        return (short, round(thin, 4), round(total, 6))

    def _swap(self, laid, held):
        """Issue 211 round 4: the groups are laid one by one, the widest first, and each pass moves one group with the
        others in place, so a wide lane that takes the row a narrower one needed stays there (RK3568: V19 at 0.4 round
        U19 along row U, U20 + U21 pushed down to row W; 85.6 against 66.8 the other way round). Each two required
        groups whose lanes come within NEAR lattice steps of each other are taken out together and laid again in the
        other order (the later one first); the plan is kept when as a whole it costs less (_plan_price), PASSES rounds
        at most, the pairs in the groups' order. -> [{"groups", "before", "after"}]."""
        B, out = self.B, []
        must = [g for g in self.todo if g["must"]]
        near = lambda a, b: any(max(abs(p[0] - q[0]), abs(p[1] - q[1])) <= NEAR for r in a for p in r["nodes"] for s in b for q in s["nodes"])
        for _round in range(PASSES):
            changed = False
            for i, g in enumerate(must):
                for h in must[i + 1:]:
                    if not laid[g["id"]] or not laid[h["id"]] or not near(laid[g["id"]], laid[h["id"]]):
                        continue
                    trial = dict(laid)
                    trial[g["id"]], trial[h["id"]] = [], []
                    S = self._replay(trial, None)
                    new_h, hh = self._group(S, h)
                    new_g, hg = self._group(S, g)
                    if not (self._whole(h, new_h) and self._whole(g, new_g)):
                        continue
                    trial[g["id"]], trial[h["id"]] = new_g, new_h
                    before, after = self._plan_price(laid), self._plan_price(trial)
                    if after[0] <= before[0] and after[1] <= before[1] + 1e-9 and after[2] < before[2] - 1e-6:
                        laid[g["id"]], laid[h["id"]], held[g["id"]], held[h["id"]] = new_g, new_h, hg, hh
                        out.append({"groups": [g["balls"], h["balls"]], "before": before[2], "after": after[2]})
                        changed = True
            if not changed:
                break
        return out

    def _whole(self, g, lanes):
        return {n for r in lanes for n in (r["opt"]["lead"], r["opt"]["joiner"]) if n} == set(g["balls"])

    def _rescue(self, laid, held):
        """A group without a way (the lanes laid before it took the lattice points round its balls): one of the groups
        whose lanes pass within NEAR lattice steps of its balls is taken out with it, this group laid first, then
        that one again; kept when both then have their lanes and the other is no thinner than before (the nearest
        such group first). -> [{"group", "moved"}]."""
        B, out = self.B, []
        for g in self.todo:
            if self._whole(g, laid[g["id"]]):
                continue
            dist = {}
            for h in self.todo:
                if h["id"] == g["id"]:
                    continue
                d = [max(abs(q[0] - B.balls[n].c), abs(q[1] - B.balls[n].r)) for r in laid[h["id"]] for q in r["nodes"] for n in g["balls"]]
                if d and min(d) <= NEAR:
                    dist[h["id"]] = min(d)
            for hid in sorted(dist, key=lambda k: (dist[k], k)):
                h = self.groups[hid]
                if h["must"] and not g["must"]:              # a required lane stays where it is
                    continue
                trial = dict(laid)
                trial[g["id"]], trial[hid] = [], []
                S = self._replay(trial, None)
                new_g, hg = self._group(S, g)
                if not self._whole(g, new_g):
                    continue
                new_h, hh = self._group(S, h)
                thin = lambda ls: sum(r["thin_mm"] for r in ls)
                if self._whole(h, new_h) and thin(new_h) <= thin(laid[hid]) + 1e-9 and (thin(new_g) < 1e-9 or not g["must"]):
                    laid[g["id"]], laid[hid], held[g["id"]], held[hid] = new_g, new_h, hg, hh
                    out.append({"group": g["balls"], "moved": h["balls"]})
                    break
        return out

    def _tracks(self, g, lanes):
        """The lanes a complete group has: one joined, or one per ball."""
        return 1 if any(r["opt"]["joiner"] for r in lanes) else len(g["balls"])

    # ---- the result
    def _result(self, S, laid, held, passes, unmatched, rescued, seconds):
        B = self.B
        fix = {"balls": {}, "on_lead": set(), "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set),
               "free": set(), "groups": {}}
        groups, short = [], []
        mm = {"must": [0.0, 0.0], "best": [0.0, 0.0]}
        tracks = 0
        for g in self.todo:
            lanes = laid.get(g["id"], [])
            done = {n for r in lanes for n in (r["opt"]["lead"], r["opt"]["joiner"]) if n}
            rec = {"balls": g["balls"], "net": B.balls[g["balls"][0]].net, "must": g["must"], "width": g["width"], "lanes": []}
            for r in lanes:
                o, L, nd = r["opt"], r["opt"]["layer"], r["nodes"]
                tracks += 1
                fix["balls"][o["lead"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": [list(q) for q in nd], "thin": r["thin"],
                                           "wide": list(r["wide"])}
                fix["nodes"][L] |= set(nd)
                if o["kind"] == "ball":
                    fix["balls"][o["joiner"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": None, "thin": None,
                                                 "join": o["lead"], "join_kind": "ball"}
                    fix["on_lead"].add(o["joiner"])
                elif o["kind"] == "via":
                    fix["balls"][o["joiner"]] = {"site": list(o["sites"][1]), "layer": L, "nodes": None, "thin": None,
                                                 "join": o["lead"], "join_kind": "via"}
                    fix["strips"][L].add(o["strip"])
                # round 4: a step that keeps only the side beside the empty positions free stands off towards them and
                # turns back to its lattice line where the run of such steps ends; the strip between those positions
                # (its `par`) at the first and the last step of each run is closed to every other track in the solves
                # too (in the plan alone before: r3_a, R22 there beside V19's turn, which the geometry step left 0.18 x
                # 1.0; closing every such strip cost P24, R24, V24 their way out, r4_b)
                fix["strips"][L] |= set(_run_ends(B, L, nd, g["width"], r["pars"]))
                fix["free"] |= set(r["free"])
                for n in (o["lead"], o["joiner"]):
                    if n:
                        fix["groups"][n] = g["id"]
                side = B.rim_sides(L, nd[-1])
                k = len(nd) - 1 if r["thin"] is None else r["thin"]
                tier = "must" if g["must"] else "best"
                parts = sorted((list(s_) for s_ in set(r["free"]) | set(o["sites"]) if s_ in self.demand
                                and not (s_ in o["sites"] and self.demand[s_] == B.balls[o["lead"]].net)), key=lambda x: (len(x), x))
                mm[tier][0] += r["mm"] - r["thin_mm"]
                mm[tier][1] += r["mm"]
                lane = {"lead": o["lead"], "joiner": o["joiner"], "join": o["kind"], "layer": L, "site": list(o["sites"][0]),
                        "nodes": [list(q) for q in nd], "thin": r["thin"], "thin_mm": r["thin_mm"], "mm": r["mm"], "side": side,
                        "free": sorted((list(s) for s in r["free"]), key=lambda s: (len(s), s)), "cost": round(r["cost"], 3),
                        "beside_empty": self._beside(L, nd), "steps": len(nd) - 1, "wide": list(r["wide"]),
                        "under": sorted((list(s_) for s_ in r["under"]), key=lambda x: (len(x), x)), "beside": [[list(s_) for s_ in b_] for b_ in r["beside"]],
                        "parts": parts, "pars": sorted([list(p_), list(q_)] for p_, q_ in _run_ends(B, L, nd, g["width"], r["pars"]))}
                if o["kind"] == "via":
                    lane["joiner_site"] = list(o["sites"][1])
                rec["lanes"].append(lane)
                if r["thin"] != 0 and (g["must"] or r["thin"] is None):
                    why = {"balls": [n for n in (o["lead"], o["joiner"]) if n], "must": g["must"], "thin": r["thin"],
                           "thin_mm": r["thin_mm"], "why": "guard" if held.get(g["id"]) else "vias",
                           "held_by": self._holders(S, L, nd, k, g["width"], o)}
                    if held.get(g["id"]):
                        why["guard"] = held[g["id"]][-3:]
                    short.append(why)
            miss = [n for n in g["balls"] if n not in done]
            if miss:
                rec["none"] = miss
                short.append({"balls": miss, "must": g["must"], "thin": None, "why": "no way", "guard": (held.get(g["id"]) or [])[-3:]})
            elif held.get(g["id"]):
                rec["refused"] = len(held[g["id"]])
            if g.get("join_price"):                          # issue 229: [cost] joined, the two ways' prices
                rec["join_price"] = dict(g["join_price"])
            groups.append(rec)
        share = lambda a: round(a[0] / a[1], 4) if a[1] else None
        both = [mm["must"][0] + mm["best"][0], mm["must"][1] + mm["best"][1]]
        record = {"groups": groups, "tracks": tracks, "balls": sum(len(g["balls"]) for g in self.todo), "planned": len(fix["balls"]),
                  "scope": self.P.solve.get("lanes", "must"),
                  "free": sorted((list(s) for s in fix["free"]), key=lambda s: (len(s), s)),
                  "share": {"must": share(mm["must"]), "best": share(mm["best"]), "all": share(both)},
                  "mm": {"must": [round(x, 3) for x in mm["must"]], "best": [round(x, 3) for x in mm["best"]]},
                  "short": short, "passes": passes, "rescued": rescued, "unmatched": unmatched, "released": [], "seconds": seconds,
                  "weights": {"lane_site": self.coef, "length": LENGTH, "bend": BEND, "switch": SWITCH, "node": NODE, "thin": THIN}}
        return {"fix": fix, "record": record}

    def _beside(self, L, nd):
        """The steps of a lane with an empty ball position straight beside them (the lane runs along an empty row or
        column of the package)."""
        B, k = self.B, 0
        inside = lambda q: 0 <= q[0] < B.ncol and 0 <= q[1] < B.nrow
        for a, b in zip(nd, nd[1:]):
            ew = a[0] != b[0]
            for p in (a, b):
                sides = [(p[0], p[1] - 1), (p[0], p[1] + 1)] if ew else [(p[0] - 1, p[1]), (p[0] + 1, p[1])]
                if any(inside(q) and q not in B.at for q in sides):
                    k += 1
                    break
        return k

    def _holders(self, S, L, nd, k, W, o):
        """Who holds the sites beside the thin start's strips that its class width would want free."""
        B, out = self.B, set()
        for a, b in zip(nd[:k + 1], nd[1:k + 1]):
            fl, width = B.flank(L, min(a, b), max(a, b))
            if data.max_vias(B, W, width) >= 2:
                continue
            out |= {str(S.occupied[s]) for s in fl if s in S.occupied and s not in o["sites"]}
        return sorted(out)


def _run_ends(B, L, nodes, W, pars):
    """Round 4: of a lane's stand-off strips (`pars`, one per step that keeps only the side beside empty positions
    free), those at the first and the last step of each run of such steps, where the lane turns off and back onto its
    lattice line. -> [strip]."""
    nd = [tuple(q) for q in nodes]
    ext = []
    for a, b in zip(nd, nd[1:]):
        a_, b_ = min(a, b), max(a, b)
        ext.append(next((par for _s, par in data.ext_side(B, L, a_, b_, W) if par in pars), None))
    out = []
    for i, p_ in enumerate(ext):
        if p_ is not None and (i == 0 or ext[i - 1] is None or i == len(ext) - 1 or ext[i + 1] is None) and p_ not in out:
            out.append(p_)
    return out


def plan(P, B, placed=None, targets=None, cap_fix=None, lows=(), cover=None, demand=None):
    """The lanes of B's small supplies. placed: the balls the placing model gave a via (None: all); targets: {net:
    vias} of the [[plane]] nets (None: what their ratio asks); cover: the balls of those nets the placing model reached
    (None: all); cap_fix: model.cap_fix (the capacitors' vias "must" and the sites they close to other nets "closed");
    lows: the low-priority balls (a level that runs without them has them of another kind meanwhile)."""
    return Planner(P, B, placed, targets, cap_fix, lows, cover, demand).run()


def _refree(fix, record):
    """The sites the lanes still planned keep free: under their lattice points, and beside their steps at class width."""
    keep = set()
    for g in record["groups"]:
        for ln in g["lanes"]:
            if ln["lead"] in fix["balls"]:
                keep |= {tuple(s) for s in ln["under"]}
                for w_, b_ in zip(ln["wide"], ln["beside"]):
                    if w_:
                        keep |= {tuple(s) for s in b_}
    keep |= {tuple(s) for s in fix.get("reserved", ())}      # issue 238: lanes = "sites", the sites kept for the others
    fix["free"] = keep
    record["free"] = sorted((list(s) for s in keep), key=lambda s: (len(s), s))


def thin_out(fix, record, group, at, reach, by, why):
    """A group's lanes run thin near `at` (a lattice point; None: all the way): the steps within `reach` lattice steps
    of it are no longer at class width, the sites only they kept free are given back; the lattice points stay the
    lane's. -> the steps made thin (0: nothing to give there)."""
    n_ = 0
    for g in record["groups"]:
        for ln in g["lanes"]:
            if fix["groups"].get(ln["lead"]) != group or ln["lead"] not in fix["balls"]:
                continue
            nd = ln["nodes"]
            for i in range(len(nd) - 1):
                near = at is None or min(max(abs(q[0] - at[0]), abs(q[1] - at[1])) for q in (nd[i], nd[i + 1])) <= reach
                if ln["wide"][i] and near:
                    ln["wide"][i] = False
                    n_ += 1
            first = next((i for i, w_ in enumerate(ln["wide"]) if w_), None)
            ln["thin"] = first
            ln["thin_mm"] = round(ln["mm"] * sum(1 for w_ in ln["wide"] if not w_) / max(1, len(ln["wide"])), 4)
            fix["balls"][ln["lead"]]["wide"] = list(ln["wide"])
            fix["balls"][ln["lead"]]["thin"] = first
    if n_:
        _refree(fix, record)
        record.setdefault("thinned", []).append({"group": group, "balls": sorted(n for n, k in fix["groups"].items() if k == group),
                                                 "at": list(at) if at else None, "steps": n_, "by": by, "why": why})
    return n_


def release(fix, record, group, by, why):
    """A group taken out of the plan (its balls are routed like other tracks again): its lattice points, join strips
    and the sites only it kept free are given back. -> the balls released."""
    balls = sorted((n for n, k in fix["groups"].items() if k == group), key=_key)
    if not balls:
        return []
    for n in balls:
        r = fix["balls"].pop(n)
        fix["on_lead"].discard(n)
        if r.get("nodes"):
            fix["nodes"][r["layer"]] -= {tuple(q) for q in r["nodes"]}
            for g_ in record["groups"]:                      # round 4: its stand-off strips (pars) open again
                for ln in g_["lanes"]:
                    if ln["lead"] == n:
                        fix["strips"][r["layer"]] -= {(tuple(p_), tuple(q_)) for p_, q_ in ln.get("pars", ())}
        if r.get("join_kind") == "via":
            lead = next(x for x in record["groups"] if n in x["balls"])
            for ln in lead["lanes"]:
                if ln.get("joiner") == n:
                    fix["strips"][ln["layer"]].discard(data.join_strip(ln["site"], ln["joiner_site"]))
        del fix["groups"][n]
    _refree(fix, record)
    for g in record["groups"]:
        if set(g["balls"]) & set(balls):
            g["released"] = True
    record["released"].append({"balls": balls, "by": by, "why": why})
    return balls


def _site_pos(B, s):
    return B.via_xy(tuple(s))


def reserve(P, B, fix, record):
    """Issue 238, [solve] lanes = "sites" (trial): the plan was laid for every group (as "all"); here the best-effort
    groups are taken out again (`release`: their balls are tracks like any other, their starts fixed nowhere) and only
    the via sites their lanes kept free stay closed to every via (fix["reserved"], joined into fix["free"] by _refree,
    so the placing model, the counts, the paths and the window step all keep them empty). Which of them, by [solve]
    lane_sites: "all"; "shared" (kept free by two planned lanes or more, the must lanes counted); K (a number): the
    corridors (runs of such sites, neighbours at most one pitch apart) that reach the field's edge (a site in the
    outermost two rows of sites) first, then by planned lanes per site, then the larger, each whole and only while the
    total stays within K. The must lanes' own free sites are kept anyway and not counted. record["reserved"]: the
    budget, the sites (position, the planned lanes that wanted each and their layers, corridor), the corridors (sites,
    lanes per site, edge, kept), "starved": balls that need a via and have no site left outside fix["free"] (the
    planner's guard should leave none). -> the reserved sites."""
    budget, users, must_free, cand, pos, cors, cor_of, keep = _planned_free(P, B, record)
    for gid in sorted({fix["groups"][n] for n in fix["groups"] if not B.balls[n].must}):
        release(fix, record, gid, [], "lanes = \"sites\": its lane not fixed, only the sites it keeps free (issue 238)")
    fix["reserved"] = set(keep)
    _refree(fix, record)
    free = fix["free"]
    starved = []
    for n, b in sorted(B.balls.items()):
        if b.kind in ("plane", "track", "via") or (b.kind in ("signal", "low") and needs_via(B, b)):
            if b.sites and all(tuple(s) in free for s in b.sites):
                starved.append(n)
    record["reserved"] = {
        "budget": budget, "planned": len(cand), "kept": len(keep), "must_free": len(must_free),
        "shared": sum(1 for s in keep if len({l for l, _ in users[s]}) >= 2),
        "layers2": sum(1 for s in keep if len({L for _, L in users[s]}) >= 2),
        "sites": [{"site": list(s), "pos": [round(pos[s][0], 4), round(pos[s][1], 4)], "kept": s in keep, "corridor": cor_of[s],
                   "lanes": sorted({l for l, _ in users[s]}, key=_key), "layers": sorted({L for _, L in users[s]})} for s in cand],
        "corridors": [dict(c, sites=[list(s) for s in c["sites"]]) for c in cors],
        "starved": starved}
    return keep


def soft_sites(P, B, record, closed=()):
    """Issue 239, [cost] lane_via / lane_via_lanes: the via sites the plan of every small supply (`record`, laid as for
    lanes = "sites") keeps free for the best-effort lanes, within [solve] lane_sites as `reserve` picks them, less the
    must lanes' own and `closed` (the sites the real plan closes anyway). Nothing is closed or released: each site only
    weighs [cost] lane_via + lane_via_lanes x the planned lanes that keep it free, per via standing there, in the solves
    after the plan (model.py). -> ({site: weight}, the product's record: the costs, the sites with their lanes, layers
    and weight, the plan's own numbers)."""
    budget, users, must_free, cand, pos, cors, cor_of, keep = _planned_free(P, B, record)
    closed = {tuple(s) for s in closed}
    per, per_lane = float(P.cost.get("lane_via") or 0.0), float(P.cost.get("lane_via_lanes") or 0.0)
    nl = lambda s: len({l for l, _ in users[s]})
    w = {s: round(per + per_lane * nl(s), 6) for s in sorted(keep, key=lambda s: (len(s), s)) if s not in closed}
    rec = {"lane_via": per, "lane_via_lanes": per_lane, "budget": budget, "planned": len(cand), "kept": len(keep),
           "closed": sum(1 for s in keep if s in closed), "sites_n": len(w), "shared": sum(1 for s in w if nl(s) >= 2),
           "weight": round(sum(w.values()), 6),
           "sites": [{"site": list(s), "pos": [round(pos[s][0], 4), round(pos[s][1], 4)], "corridor": cor_of[s],
                      "lanes": sorted({l for l, _ in users[s]}, key=_key), "layers": sorted({L for _, L in users[s]}), "w": w[s]}
                     for s in w],
           "plan": {"balls": record.get("balls"), "planned": record.get("planned"), "tracks": record.get("tracks"),
                    "seconds": record.get("seconds")}}
    return w, rec


def _planned_free(P, B, record):
    """Issue 238 / 239: the via sites the planned lanes of `record` keep free, outside the must lanes' own, and which of
    them [solve] lane_sites keeps (`reserve`'s docstring). -> (budget, users {site: {(lead, layer)}}, the must lanes'
    sites, the candidates, positions, corridors, corridor of each site, the sites kept)."""
    budget = P.solve.get("lane_sites", "all")
    users = collections.defaultdict(set)                     # site -> {(lead, layer)} of every planned lane
    must_free = set()
    for g in record["groups"]:
        for ln in g["lanes"]:
            for s in ln["free"]:
                users[tuple(s)].add((ln["lead"], ln["layer"]))
                if g["must"]:
                    must_free.add(tuple(s))
    cand = sorted((s for s in users if s not in must_free), key=lambda s: (len(s), s))
    # corridors: runs of the candidate sites, neighbours at most one pitch apart
    pos = {s: _site_pos(B, s) for s in cand}
    pitch = max(B.px, B.py)
    par = {s: s for s in cand}

    def root(s):
        while par[s] != s:
            par[s] = par[par[s]]
            s = par[s]
        return s
    for i, a in enumerate(cand):
        for b in cand[i + 1:]:
            if math.dist(pos[a], pos[b]) <= pitch * 1.02:
                par[root(a)] = root(b)
    comp = collections.defaultdict(list)
    for s in cand:
        comp[root(s)].append(s)
    half = min(B.ncol * B.px, B.nrow * B.py) / 2.0
    edge = lambda s: max(abs(pos[s][0]), abs(pos[s][1])) >= half - pitch - 1e-6
    cors = []
    for ss in comp.values():
        ss = sorted(ss, key=lambda s: (len(s), s))
        cors.append({"sites": ss, "size": len(ss), "lanes_per_site": round(sum(len({l for l, _ in users[s]}) for s in ss) / len(ss), 3),
                     "edge": any(edge(s) for s in ss)})
    cors.sort(key=lambda c: (not c["edge"], -c["lanes_per_site"], -c["size"], c["sites"][0]))
    if budget == "all":
        keep = set(cand)
    elif budget == "shared":
        keep = {s for s in cand if len({l for l, _ in users[s]}) >= 2}
    else:
        keep, n = set(), 0
        for c in cors:
            if n + c["size"] <= budget:
                keep |= set(c["sites"])
                n += c["size"]
    for k, c in enumerate(cors):
        c["id"] = k
        c["kept"] = sum(1 for s in c["sites"] if s in keep)
    cor_of = {s: c["id"] for c in cors for s in c["sites"]}
    return budget, users, must_free, cand, pos, cors, cor_of, keep


ALTS = 3              # issue 229: the layouts per group the placing model may choose among (the plan's first)
ALTS_MAX = 8          # issue 232 round 3: at most this many (every corner of each ball tried)


def _lane_free(ln):
    """Issue 229: the sites one lane record keeps free (as _refree has it)."""
    keep = {tuple(s) for s in ln["under"]}
    for w_, b_ in zip(ln["wide"], ln["beside"]):
        if w_:
            keep |= {tuple(s) for s in b_}
    return keep


def _lane_rec(planner, g, r):
    """Issue 229: a laid lane as the record has it (the same fields as Planner._result)."""
    B, o, L, nd = planner.B, r["opt"], r["opt"]["layer"], r["nodes"]
    lane = {"lead": o["lead"], "joiner": o["joiner"], "join": o["kind"], "layer": L, "site": list(o["sites"][0]),
            "nodes": [list(q) for q in nd], "thin": r["thin"], "thin_mm": r["thin_mm"], "mm": r["mm"], "side": B.rim_sides(L, nd[-1]),
            "free": sorted((list(s) for s in r["free"]), key=lambda s: (len(s), s)), "cost": round(r["cost"], 3),
            "beside_empty": planner._beside(L, nd), "steps": len(nd) - 1, "wide": list(r["wide"]),
            "under": sorted((list(s_) for s_ in r["under"]), key=lambda x: (len(x), x)), "beside": [[list(s_) for s_ in b_] for b_ in r["beside"]],
            "parts": [], "pars": sorted([list(p_), list(q_)] for p_, q_ in _run_ends(B, L, nd, g["width"], r["pars"]))}
    if o["kind"] == "via":
        lane["joiner_site"] = list(o["sites"][1])
    return lane


def _alt(planner, g, lanes_):
    """Issue 229: one layout of a group for the placing model: {"sites": {ball: via site}, "free": sites kept free,
    "nodes": {layer: lattice points}, "lanes": the laid lanes, "recs": their records}."""
    recs = [_lane_rec(planner, g, r) for r in lanes_]
    sites, nodes, free = {}, collections.defaultdict(set), set()
    for r, ln in zip(lanes_, recs):
        o = r["opt"]
        sites[o["lead"]] = tuple(o["sites"][0])
        if o["joiner"]:
            sites[o["joiner"]] = tuple(o["sites"][0] if o["kind"] == "ball" else o["sites"][1])
        nodes[o["layer"]] |= {tuple(q) for q in r["nodes"]}
        free |= _lane_free(ln)
    return {"sites": sites, "free": free, "nodes": dict(nodes), "lanes": lanes_, "recs": recs,
            "joiners": sorted(r["opt"]["joiner"] for r in lanes_ if r["opt"]["joiner"]),
            "thin_mm": round(sum(r["thin_mm"] for r in lanes_), 4)}


def alternatives(planner, record, k=ALTS):
    """Issue 229: up to k layouts per group still planned (not released, not thinned): the plan's own first, then the
    group searched again with the others as laid and every via site an earlier layout of it used banned for its balls;
    kept when complete (all its balls), no thinner than the first, with the same joins. -> ({group id: [layout]},
    {((g, i), (h, j))}: two layouts of two groups that cannot both be taken (a via site in common, one's via on a site
    the other keeps free, one lattice point of one layer in common); only pairs with a later layout in them: each later
    layout was searched with every other group at its first)."""
    live = {}
    for gr in record["groups"]:
        if gr.get("released") or not gr["lanes"]:
            continue
        g = next((x for x in planner.todo if x["balls"] == gr["balls"]), None)
        if g is not None and not any(set(t["balls"]) & set(g["balls"]) for t in record.get("thinned", [])):
            live[g["id"]] = g
    laid = {gid: (planner.laid.get(gid, []) if gid in live else []) for gid in planner.laid}
    out = {}
    for gid, g in sorted(live.items()):
        first = laid[gid]
        if not first or not planner._whole(g, first):
            continue
        alts = [_alt(planner, g, first)]
        S = planner._replay(laid, gid)
        seen = {tuple(sorted(alts[0]["sites"].items()))}
        # issue 232 round 3: every corner of each ball of the group tried as that ball's via (its other sites banned),
        # kept when the group is whole, no thinner than the plan's first (full width where that was) and joined as it
        # was; at most ALTS_MAX layouts (the plan's first included). Before: k - 1 searches with every site an earlier
        # layout used banned for all the balls, which gave R20 / R21 on the RK3568 copy none
        tries = [(n, s) for n in g["balls"] for s in sorted(planner.B.balls[n].sites, key=str) if s != alts[0]["sites"].get(n)]
        for n, s in tries:
            if len(alts) >= max(k, ALTS_MAX):
                break
            planner.ban = {n: set(planner.B.balls[n].sites) - {s}}
            snap = planner._snapshot(S)
            new, _h = planner._group(S, g)
            planner._restore(S, snap)
            planner.ban = {}
            if not new or not planner._whole(g, new):
                continue
            a = _alt(planner, g, new)
            sig = tuple(sorted(a["sites"].items()))
            if sig in seen or a["thin_mm"] > alts[0]["thin_mm"] + 1e-9 or a["joiners"] != alts[0]["joiners"]:
                continue
            seen.add(sig)
            alts.append(a)
        out[gid] = alts
    bad = set()
    keys = [(gid, i) for gid in sorted(out) for i in range(len(out[gid]))]
    for x in range(len(keys)):
        for y in range(x + 1, len(keys)):
            (g1, i1), (g2, i2) = keys[x], keys[y]
            if g1 == g2 or (i1 == 0 and i2 == 0):
                continue
            a, b = out[g1][i1], out[g2][i2]
            sa, sb = set(a["sites"].values()), set(b["sites"].values())
            if sa & sb or sa & b["free"] or sb & a["free"] or any(a["nodes"].get(L, set()) & ns for L, ns in b["nodes"].items()):
                bad.add((keys[x], keys[y]))
    return out, bad


def base_without(planner, fix, record, gids):
    """Issue 229: the plan as the placing model takes it with the groups `gids` open (their layout chosen there): their
    lattice points, strips and free sites out (their balls and joiners stay listed: alternatives keep the joins)."""
    import copy
    fix = {k: (copy.deepcopy(v) if k != "groups" else dict(v)) for k, v in fix.items()}
    record = copy.deepcopy(record)
    for gid in gids:
        g = planner.groups[gid]
        gr = next(x for x in record["groups"] if x["balls"] == g["balls"])
        for ln in gr["lanes"]:
            fix["nodes"][ln["layer"]] -= {tuple(q) for q in ln["nodes"]}
            fix["strips"][ln["layer"]] -= {(tuple(p_), tuple(q_)) for p_, q_ in ln.get("pars", ())}
            if ln.get("joiner_site"):
                fix["strips"][ln["layer"]].discard(data.join_strip(ln["site"], ln["joiner_site"]))
        gr["lanes"] = []
    _refree(fix, record)
    return fix


def apply_alts(planner, fix, record, alts, chosen):
    """Issue 229: the plan with the layouts the placing model chose (chosen: {group id: index}; 0 the plan's own):
    each such group's lanes taken out of fix and record (as `release` does, without releasing it) and the chosen
    layout's put in (as Planner._result does), in place (the record is the product's). -> (fix, record)."""
    B = planner.B
    for gid, i in sorted(chosen.items()):
        if not i:
            continue
        g = planner.groups[gid]
        old = [n for n, k in fix["groups"].items() if k == gid]
        for n in old:
            r = fix["balls"].pop(n)
            fix["on_lead"].discard(n)
            if r.get("nodes"):
                fix["nodes"][r["layer"]] -= {tuple(q) for q in r["nodes"]}
            del fix["groups"][n]
        gr = next(x for x in record["groups"] if x["balls"] == g["balls"])
        for ln in gr["lanes"]:
            fix["strips"][ln["layer"]] -= {(tuple(p_), tuple(q_)) for p_, q_ in ln.get("pars", ())}
            if ln.get("joiner_site"):
                fix["strips"][ln["layer"]].discard(data.join_strip(ln["site"], ln["joiner_site"]))
        a = alts[gid][i]
        for r in a["lanes"]:
            o, L, nd = r["opt"], r["opt"]["layer"], r["nodes"]
            fix["balls"][o["lead"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": [list(q) for q in nd], "thin": r["thin"],
                                       "wide": list(r["wide"])}
            fix["nodes"][L] |= set(nd)
            if o["kind"] == "ball":
                fix["balls"][o["joiner"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": None, "thin": None,
                                             "join": o["lead"], "join_kind": "ball"}
                fix["on_lead"].add(o["joiner"])
            elif o["kind"] == "via":
                fix["balls"][o["joiner"]] = {"site": list(o["sites"][1]), "layer": L, "nodes": None, "thin": None,
                                             "join": o["lead"], "join_kind": "via"}
                fix["strips"][L].add(o["strip"])
            fix["strips"][L] |= set(_run_ends(B, L, nd, g["width"], r["pars"]))
            for n in (o["lead"], o["joiner"]):
                if n:
                    fix["groups"][n] = gid
        gr["lanes"] = [dict(x) for x in a["recs"]]
        gr["alternative"] = i
    _refree(fix, record)
    record["alternatives"] = {str(k): v for k, v in sorted(chosen.items()) if v}
    return fix, record


def lines(R):
    """The report's lines of the record."""
    out = []
    sh = R["share"]
    pct = lambda v: "-" if v is None else "%.1f %%" % (100 * v)
    out.append("通道规划（small_first = \"lanes\"）：%d 球，定下 %d 球、%d 根线；清空的孔位 %d 个；预计 ≥ 档宽的长度 必保 %s / 尽量 %s / 合计 %s；%s s" % (
        R["balls"], R["planned"], R["tracks"], len(R["free"]), pct(sh["must"]), pct(sh["best"]), pct(sh["all"]), R["seconds"]))
    if R.get("reserved"):                                    # issue 238
        rv = R["reserved"]
        out.append("  只留孔位（lanes = \"sites\"，预算 %s）：规划要空的 %d 个里留 %d 个（两条以上共用 %d、两层以上 %d），走廊 %d 条留了 %d 条；"
                   "必保自己的 %d 个另算；没有孔位可用的球 %s" % (rv["budget"], rv["planned"], rv["kept"], rv["shared"], rv["layers2"],
                                                    len(rv["corridors"]), sum(1 for c in rv["corridors"] if c["kept"]), rv["must_free"],
                                                    "、".join(rv["starved"]) or "无"))
    if R.get("lane_via"):                                    # issue 239
        lv = R["lane_via"]
        use = lv.get("use") or {}
        f_ = lambda u: "-" if not u else "%d（代价 %g）" % (u["occupied"], u["weight"])
        out.append("  留空孔位的代价（[cost] lane_via = %g，lane_via_lanes = %g）：全部小电源的规划要空的 %d 个里取 %d 个（必保规划已关的 %d 个另算），"
                   "记代价的 %d 个（两条以上共用 %d），满占代价 %g；上面有过孔的：高优先级一级后 %s，窗口前 %s" % (
                       lv["lane_via"], lv["lane_via_lanes"], lv["planned"], lv["kept"], lv["closed"], lv["sites_n"], lv["shared"],
                       lv["weight"], f_(use.get("high")), f_(use.get("before_window"))))
    for g in R["groups"]:
        for ln in g["lanes"]:
            out.append("  %s%s %s %g%s：%s 孔位 (%s) 朝 %s，%d 步%s，贴空球位 %d 步，清空 %d 个，代价 %g" % (
                ln["lead"], " + %s（%s）" % (ln["joiner"], "同一过孔" if ln["join"] == "ball" else "线到前者的过孔") if ln["joiner"] else "",
                g["net"], g["width"], "（必保）" if g["must"] else "", ln["layer"], ",".join(str(x) for x in ln["site"]), ln["side"] or "-",
                ln["steps"], "" if all(ln["wide"]) else "（细到边）" if not any(ln["wide"]) else "（其中 %d 步细）" % sum(1 for w_ in ln["wide"] if not w_),
                ln["beside_empty"], len(ln["free"]), ln["cost"]) + ("；占了器件要的孔位 %d 个" % len(ln["parts"]) if ln.get("parts") else ""))
    for s in R["short"]:
        out.append("  没到档宽：%s%s：%s%s%s" % ("、".join(s["balls"]), "（必保）" if s["must"] else "",
                                         {"guard": "守卫（别的球要这些孔位）", "vias": "已有的过孔挡着", "no way": "没有路"}[s["why"]],
                                         "；挡它的：" + "、".join(s["held_by"]) if s.get("held_by") else "",
                                         "；卡住它的球：" + "；".join("%s（同 %s）" % (h["ball"], "、".join(h["with"][:4])) for h in s.get("guard", [])) if s.get("guard") else ""))
    for r in R.get("swapped", []):
        out.append("  两组换了次序重铺（整体代价 %g → %g）：%s" % (r["before"], r["after"], "、".join("+".join(g) for g in r["groups"])))
    for r in R.get("thinned", []):
        out.append("  让路走细（线路不动）：%s，%d 步，因为 %s（%s）" % ("、".join(r["balls"]), r["steps"], "、".join(r["by"]), r["why"]))
    for r in R["released"]:
        out.append("  放开（改回普通走线）：%s，因为 %s（%s）" % ("、".join(r["balls"]), "、".join(r["by"]), r["why"]))
    if R["unmatched"]:
        out.append("  规划之前就分不到孔位的：%s" % "、".join(str(x) for x in R["unmatched"]))
    return out
