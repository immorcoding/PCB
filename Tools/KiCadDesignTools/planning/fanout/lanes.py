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
`small_first.lanes` (JSON)}. The assignment's count with the plan fixed is model.py's (`_lanes_level`): a group whose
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
        FZ = getattr(B, "_frozen", None)                     # issue 299: level 1's signals frozen: their vias and the
        fz_shut = (set(FZ["closed"]) | set(FZ["vias"])) if FZ else set()     # sites their tracks need are no one else's
        ok = lambda b, s: (s not in closed or (b.net is not None and b.net in closed[s])) and \
            (s not in fz_shut or (FZ is not None and (FZ["balls"].get(b.name) or {}).get("site") == tuple(s)))
        self.cands, self.match, self.at, self.gone, self.active = {}, {}, {}, set(), set()
        self.want = collections.Counter()                    # site -> the balls that have it among their candidates
        self.sites_of = {}                                   # ball -> its candidates (for want)
        self.taken = {}                                      # site -> who surely has a via there
        self.pinned = {}                                     # small ball -> the site a capacitor holds for its net
        self.cover = {}                                      # a [[plane]] net's ball -> its candidates
        self.ties = collections.defaultdict(list)            # ... -> [(neighbour of its net, the site a diagonal tie passes)]
        # (issue 299: no tie across a frozen pad-layer track, as the models hold it)
        fz_ld, fz_on = ((FZ["load"].get(B.pad_layer) or {}), FZ["pad_nodes"]) if FZ else ({}, ())
        for p, q in getattr(B, "tie_cands", ()):
            if fz_ld:
                e_ = B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r))
                if (min(e_), max(e_)) in fz_ld:
                    continue
            self.ties[p].append((q, None)), self.ties[q].append((p, None))
        for p, q, s in getattr(B, "diag_cands", ()):
            if tuple(s) in fz_on:
                continue
            self.ties[p].append((q, tuple(s))), self.ties[q].append((p, tuple(s)))
        self.by_site = collections.defaultdict(set)          # site -> the [[plane]] balls whose cover it touches
        lows = set(lows)
        need = data.need_vias(B)
        tokens = {net: (targets or {}).get(net, k) for net, (_, k) in need.items()}
        by_net = collections.defaultdict(list)
        f1 = (FZ or {}).get("balls") or {}                   # issue 243: level 1's balls, decided: no demand,
        for n in sorted(B.balls, key=_key):                  # its via where it stands (issue 299)
            b = B.balls[n]
            kind = "low" if n in lows else b.kind
            if n in f1 and (f1[n] or {}).get("site") is not None and b.sites:
                self.cands["b", n] = tuple(s for s in b.sites if tuple(s) == f1[n]["site"])
                self.sites_of[n] = (self.cands["b", n], 1.0)
                for s in self.cands["b", n]:
                    self.want[s] += 1.0
                continue
            if kind == "nc" or not b.sites or n in f1:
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
        FZ = getattr(B, "_frozen", None)                     # issue 299: a lane takes no lattice point of a frozen track
        for n_, r_ in ((FZ or {}).get("balls") or {}).items():
            if r_.get("layer") in self.nodes and r_.get("nodes"):
                self.nodes[r_["layer"]] -= set(map(tuple, r_["nodes"]))
        self.shut = {}
        self.groups = self._groups()
        self.group_of = {n: g for g in self.groups for n in g["balls"]}
        # [solve] lanes: the groups laid ("must": the required ones; the others stay tracks like any other, and keep a way)
        self.todo = [g for g in self.groups if g["must"] or P.solve.get("lanes", "must") == "all"]
        from Tools.KiCadDesignTools.planning.fanout import neck
        self.pinch_t = collections.defaultdict(set)          # site -> the nets whose way out a via there pinches
        for (net_, s_), ts in neck.pinches(B).items():
            for t in ts:
                self.pinch_t[tuple(t)].add(net_)
        lows_ = set(lows) | set((FZ or {}).get("balls") or ())     # (issue 243: level 1 decided)
        self.others = sorted((n for n, b in B.balls.items() if n not in lows_ and not b.small
                              and b.kind in ("track", "via") and getattr(b, "net", None)), key=_key)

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
        ties = {frozenset((p, q)): (p, q, e, sides) for p, q, e, sides in getattr(B, "tie_joins", None) or ()}
        for k, g in enumerate(out):
            g["id"] = k
            if len(g["balls"]) == 2 and frozenset(g["balls"]) in ties:     # issue 252: [solve] join_tie
                g["tie"] = ties[frozenset(g["balls"])]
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
        # issue 247 (lanes.choices): every layer of the entry (wide_layers) or one layer alone (layer_only)
        lay = (lambda m: _entry_layers(B, m)) if getattr(self, "wide_layers", False) else (lambda m: B.balls[m].layers)
        only = getattr(self, "layer_only", None)
        tie_mode = getattr(self, "tie_mode", None)
        if part is None and len(g["balls"]) == 2 and tie_mode and g.get("tie"):
            return self._tie_options(S, g, site_ok, lay, only, tie_mode)
        if part is None and len(g["balls"]) == 2:
            for kind, lead, joiner, sl, sj in g["joins"]:
                if not (site_ok(lead, sl) and site_ok(joiner, sj)):
                    continue
                for L in lay(lead):
                    if L not in lay(joiner) or L == B.pad_layer or (only is not None and L != only):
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
                        if self._frozen_in(L, o["strip"]):   # issue 299: the join would fill a frozen track's strip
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
        for L in lay(n):
            if L == B.pad_layer or (only is not None and L != only):
                continue
            for s in sites:
                out.append({"lead": n, "joiner": None, "kind": None, "sites": [s], "layer": L, "strip": None, "skip": ()})
        return out

    def _frozen_in(self, L, e):
        """Issue 299: a track of level 1's frozen signals runs in the strip e of layer L."""
        ld = ((getattr(self.B, "_frozen", None) or {}).get("load") or {}).get(L) or {}
        return (min(map(tuple, e)), max(map(tuple, e))) in ld

    def _tie_options(self, S, g, site_ok, lay, only, mode):
        """Issue 252, [solve] join_tie: the group's two balls each on a via of its own (corner sites), tied on the pad
        layer by a track from pad to pad (data.tie_joins), the lane from the lead's via; the tie's side sites that are
        not the group's own vias stay free of vias (`beside`, as a join's empty positions). mode "only": these alone
        (`tie_joiner`: that ball the joiner)."""
        B, out = self.B, []
        p, q, e, sides = g["tie"]
        if self._frozen_in(B.pad_layer, e):                  # issue 299: a frozen pad-layer track runs through the tie's strip
            return out
        want_j = getattr(self, "tie_joiner", None)
        for lead, joiner in ((p, q), (q, p)):
            if want_j is not None and joiner != want_j:
                continue
            for sl in B.balls[lead].sites:
                if len(sl) != 2 or not site_ok(lead, sl):
                    continue
                for sj in B.balls[joiner].sites:
                    if len(sj) != 2 or sj == sl or not site_ok(joiner, sj):
                        continue
                    beside = tuple(x for x in sides if x not in (sl, sj))
                    if any(S.occupied.get(x) is not None for x in beside):
                        continue
                    for L in lay(lead):
                        if L not in lay(joiner) or L == B.pad_layer or (only is not None and L != only):
                            continue
                        out.append({"lead": lead, "joiner": joiner, "kind": "tie", "sites": [sl, sj], "layer": L,
                                    "strip": None, "skip": (), "beside": beside, "tie": tuple(e)})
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
                        if self._frozen_in(L, par):          # issue 299: a frozen track runs in it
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
        bump, hard, held = {}, set(getattr(self, "avoid", None) or ()), []      # (issue 247: a way that avoids another's points)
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
                    feeds = {q for L_ in b_.layers if L_ != B.pad_layer for s_ in b_.sites for q in B.feed(L_, s_)}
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
        for n in (self.small if getattr(self, "strand_small", True) else []) + self.others:     # (issue 247: choices
            if n in S.done or n in g["balls"]:                                                  # of one group alone)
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
        if len(g["balls"]) == 1 or (getattr(self, "tie_mode", None) == "only" and g.get("tie")):
            r, held = self._lay(S, g)                        # (issue 252: a tie layout, joined or none)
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
                elif o["kind"] == "tie":                     # issue 252
                    _tie_in(B, fix, o, L)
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
                if o["kind"] in ("via", "tie"):
                    lane["joiner_site"] = list(o["sites"][1])
                if o["kind"] == "tie":                       # issue 252: the pad-layer strip the tie crosses
                    lane["tie"] = [list(x) for x in o["tie"]]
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


def _tie_in(B, fix, o, L):
    """Issue 252: a tie layout's joiner into fix: its own via at its site (its layer the lane's: counted out there, no
    path of its own), "join_kind" "tie"; the pad-layer strip the tie crosses closed to every other track ("strips" of
    the pad layer; the side sites are in the lane's free sites)."""
    fix["balls"][o["joiner"]] = {"site": list(o["sites"][1]), "layer": L, "nodes": None, "thin": None,
                                 "join": o["lead"], "join_kind": "tie"}
    fix["strips"][B.pad_layer].add(tuple(tuple(x) for x in o["tie"]))
    fix.setdefault("pad_layer", B.pad_layer)


def _tie_out(fix, ln):
    """Issue 252: a tie lane's pad-layer strip given back (a lane record with "tie"; anything else: nothing)."""
    if ln and ln.get("tie") and fix.get("pad_layer"):
        fix["strips"][fix["pad_layer"]].discard(tuple(tuple(x) for x in ln["tie"]))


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
        if r.get("join_kind") == "tie":                      # issue 252: its tie's pad-layer strip
            _tie_out(fix, next((ln for x in record["groups"] if n in x["balls"] for ln in x["lanes"] if ln.get("joiner") == n), None))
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
    if o["kind"] in ("via", "tie"):
        lane["joiner_site"] = list(o["sites"][1])
    if o["kind"] == "tie":                                   # issue 252
        lane["tie"] = [list(x) for x in o["tie"]]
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
        if g.get("tie") and len(alts[0]["joiners"]) == 1:   # issue 252, [solve] join_tie: the tie layouts, each ball
            alts += tie_layouts(planner, S, g, seen, thin_max=alts[0]["thin_mm"])     # in turn the joiner on each site
        out[gid] = alts
    return out, bad_pairs(out)


def bad_pairs(out):
    """Issue 229: {((g, i), (h, j))}: two layouts of two groups that cannot both be taken (a via site in common, one's
    via on a site the other keeps free, one lattice point of one layer in common); only pairs with a later layout."""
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
    return bad


TIE_ALTS = 8          # issue 252: tie layouts per group at most (each ball in turn the joiner, each of its corners)


def tie_layouts(planner, S, g, seen, thin_max=None, layer=None):
    """Issue 252, [solve] join_tie: up to TIE_ALTS layouts of group g as a tie (each ball its own via, tied on the pad
    layer, the lane from the other's via): for each ball as the joiner and each of its corner sites (its other sites
    banned) the planner's cheapest such way on S (layer: that one only). Kept when whole, new (`seen`, the layouts'
    site signatures, updated) and no thinner than thin_max. -> [layout (_alt)]."""
    B, out = planner.B, []
    old = (getattr(planner, "tie_mode", None), getattr(planner, "tie_joiner", None), getattr(planner, "ban", None),
           getattr(planner, "layer_only", None))
    try:
        for n in g["balls"]:
            for s in sorted((x for x in B.balls[n].sites if len(x) == 2), key=str):
                if len(out) >= TIE_ALTS:
                    break
                planner.tie_mode, planner.tie_joiner = "only", n
                planner.ban = dict(old[2] or {}, **{n: set(B.balls[n].sites) - {s}})
                if layer is not None:
                    planner.layer_only = layer
                snap = planner._snapshot(S)
                new, _h = planner._group(S, g)
                planner._restore(S, snap)
                if not new or not planner._whole(g, new):
                    continue
                a = _alt(planner, g, new)
                sig = tuple(sorted(a["sites"].items())) if layer is None else \
                    (layer, tuple(sorted(a["sites"].items())), tuple(sorted((L_, tuple(sorted(ns))) for L_, ns in a["nodes"].items())))
                if sig in seen or (thin_max is not None and a["thin_mm"] > thin_max + 1e-9):
                    continue
                seen.add(sig)
                a["tie"] = True
                out.append(a)
    finally:
        planner.tie_mode, planner.tie_joiner, planner.ban, planner.layer_only = old
    return out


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
            _tie_out(fix, ln)                                # (issue 252)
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
            _tie_out(fix, ln)                                # (issue 252)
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
            elif o["kind"] == "tie":                         # issue 252
                _tie_in(B, fix, o, L)
            fix["strips"][L] |= set(_run_ends(B, L, nd, g["width"], r["pars"]))
            for n in (o["lead"], o["joiner"]):
                if n:
                    fix["groups"][n] = gid
        gr["lanes"] = [dict(x) for x in a["recs"]]
        gr["alternative"] = i
    _refree(fix, record)
    record["alternatives"] = {str(k): v for k, v in sorted(chosen.items()) if v}
    return fix, record


CHOICES = 12          # issue 247: [solve] lane_choices when not written
DETOUR = 1.0          # issue 247: a layout's mm beyond its group's shortest count this much against its class-width mm


def _entry_layers(B, n):
    """Issue 247: the layers a small supply's lane may take in the choices: every layer of its entry (win_layers, with
    prefer) the BGA has, but the pad layer."""
    b = B.balls[n]
    return [L for L in (getattr(b, "win_layers", None) or b.layers) if L in B.layers and L != B.pad_layer]


def shape(B, g, a):
    """Issue 247: what a layout (an _alt) takes beyond its sites: {"edges": {layer: lattice edges}, "strips": {layer:
    strips closed to the others (its joins, the ends of its stand-off runs)}, "mm", "wide_mm"}."""
    edges, strips = collections.defaultdict(set), collections.defaultdict(set)
    mm = wide = 0.0
    for r in a["lanes"]:
        o, L, nd = r["opt"], r["opt"]["layer"], [tuple(q) for q in r["nodes"]]
        edges[L] |= {(min(p, q), max(p, q)) for p, q in zip(nd, nd[1:])}
        strips[L] |= set(_run_ends(B, L, nd, g["width"], r["pars"]))
        if o.get("strip") is not None:
            strips[L].add(tuple(o["strip"]))
        mm += r["mm"]
        wide += r["mm"] - r["thin_mm"]
    return {"edges": dict(edges), "strips": dict(strips), "mm": round(mm, 4), "wide_mm": round(wide, 4)}


def choices(planner, record, k=CHOICES, others=(), witnesses=False):
    """Issue 247, [solve] lanes = "choose": up to k layouts of each best-effort group for the placing model, each
    searched alone on the plan's required lanes (those still planned; no other best-effort group taken as laid), with
    the guard and the reserved sites, blocks and regions as the plan has them: per layer of its entry, per via corner of
    its first ball (the other one's free), the cheapest way (the planner's search: a thin start or thin stretch allowed,
    THIN_BEST per mm), then once more avoiding that way's lattice points past its first step (vias at corner sites
    only: K341); `others`: more planners
    (the one that prices the sites the parts placed without lanes used, PART_SITE) searched the same way. Kept when the
    group is whole; no two with the same sites, layer and points; per layer in turn the cheapest first (the plan's
    price of the layout on the required lanes). -> {group id: [layout]} (lanes._alt with "layer", "price", "how" and
    shape()'s "edges", "strips", "mm", "wide_mm"; "value": what the placing model earns for it: the entry's weight times
    the class-width mm less DETOUR times the mm beyond the group's shortest layout), and the record per group."""
    B = planner.B
    live = set()
    for gr in record["groups"]:
        if gr.get("released") or not gr["lanes"]:
            continue
        g = next((x for x in planner.todo if x["balls"] == gr["balls"]), None)
        if g is not None:
            live.add(g["id"])
    laid = {gid: (planner.laid.get(gid, []) if gid in live else []) for gid in planner.laid}
    best = [g for g in planner.groups if not g["must"]]
    cands = {g["id"]: [] for g in best}
    wit = {g["id"]: [] for g in best}                        # issue 249 round 2: the thin witnesses
    seen = {g["id"]: set() for g in best}
    t0 = time.time()
    for how, PL in [("plan", planner)] + [("parts", x) for x in others]:
        S = PL._replay(laid, None)
        PL.wide_layers, PL.strand_small = True, False
        try:
            for g in best:
                first = g["balls"][0]
                Ls = sorted({L for n in g["balls"] for L in _entry_layers(B, n)}, key=lambda L: B.layers.index(L))
                # a layout's vias at corner sites only (K341: a fixed lane's via on an empty position's site, which
                # closes its own lattice point, left the count after the placing model without a solution)
                off = {n: {x for x in B.balls[n].sites if len(x) != 2} for n in g["balls"]}
                for L in Ls:
                    for s in sorted((x for x in B.balls[first].sites if len(x) == 2), key=str):
                        PL.layer_only, PL.avoid = L, None
                        PL.ban = dict(off, **{first: set(B.balls[first].sites) - {s}})
                        for var in ("first", "other"):
                            snap = PL._snapshot(S)
                            new, _h = PL._group(S, g)
                            PL._restore(S, snap)
                            if not new or not PL._whole(g, new):
                                break
                            a = _alt(PL, g, new)
                            sig = (L, tuple(sorted(a["sites"].items())), tuple(sorted((L_, tuple(sorted(ns))) for L_, ns in a["nodes"].items())))
                            if sig not in seen[g["id"]]:
                                seen[g["id"]].add(sig)
                                a.update(shape(B, g, a), layer=L, how=how if var == "first" else how + " (another way)",
                                         price=round(PL._price(S, g, new), 3))
                                cands[g["id"]].append(a)
                            PL.avoid = {("node", tuple(q)) for r in new for q in r["nodes"][2:]}
                        if how == "plan" and witnesses:          # issue 249 round 2: a thin way out from this corner
                            PL.avoid = None                      # on this layer (the track's own width: no via site
                            gt = dict(g, width=B.track)          # beside it asked free), a witness only
                            snap = PL._snapshot(S)
                            new, _h = PL._group(S, gt)
                            PL._restore(S, snap)
                            if new and PL._whole(g, new):
                                a = _alt(PL, gt, new)
                                sig = ("w", L, tuple(sorted(a["sites"].items())), tuple(sorted((L_, tuple(sorted(ns))) for L_, ns in a["nodes"].items())))
                                if sig not in seen[g["id"]]:
                                    seen[g["id"]].add(sig)
                                    a.update(shape(B, gt, a), layer=L, how="witness", price=round(PL._price(S, gt, new), 3), witness=True)
                                    a["wide_mm"] = 0.0
                                    wit[g["id"]].append(a)
                    if g.get("tie"):                         # issue 252, [solve] join_tie: the tie layouts on L
                        cands[g["id"]] += tie_choices(PL, S, g, L, seen[g["id"]], how)
        finally:
            PL.wide_layers, PL.strand_small, PL.layer_only, PL.ban, PL.avoid = False, True, None, {}, None
    out, rec = {}, {}
    for g in best:
        cs = [a for a in cands[g["id"]] if not a.get("tie")]
        ties = [a for a in cands[g["id"]] if a.get("tie")]  # issue 252: beside the k, up to TIE_ALTS of them
        by_l = collections.defaultdict(list)
        for a in sorted(cs, key=lambda a: (a["price"], a["layer"], a["how"])):
            by_l[a["layer"]].append(a)
        pick, i = [], 0
        while len(pick) < k and any(by_l.values()):
            L = sorted(by_l, key=lambda L: B.layers.index(L))[i % len(by_l)]
            if by_l[L]:
                pick.append(by_l[L].pop(0))
            i += 1
            by_l = collections.defaultdict(list, {L_: v for L_, v in by_l.items() if v})
            if not by_l:
                break
        pick += pick_ties(B, ties)
        if pick:
            revalue(B, g, pick)
        ws = []                                              # issue 249 round 2: the witnesses, per layer in turn
        by_w = collections.defaultdict(list)
        for a in sorted(wit[g["id"]], key=lambda a: (a["price"], a["layer"])):
            by_w[a["layer"]].append(a)
        while len(ws) < k and any(by_w.values()):
            for L in sorted(by_w, key=lambda L: B.layers.index(L)):
                if by_w[L] and len(ws) < k:
                    ws.append(by_w[L].pop(0))
        for a in ws:
            a["value"] = 0.0
        if pick or ws:
            out[g["id"]] = pick + ws
        rec[str(g["id"])] = {"balls": g["balls"], "net": B.balls[g["balls"][0]].net, "width": g["width"], "found": len(cs),
                             "kept": len(pick), "layers": sorted({a["layer"] for a in pick}), "witnesses": len(ws)}
        if ties:                                             # issue 252
            rec[str(g["id"])]["ties"] = {"found": len(ties), "kept": sum(1 for a in pick if a.get("tie"))}
    return out, {"groups": rec, "seconds": round(time.time() - t0, 1)}


def tie_choices(PL, S, g, L, seen, how="plan"):
    """Issue 252: a best-effort group's tie layouts on layer L for the choices (lanes.tie_layouts with the choices'
    off-corner sites banned), each with shape(), "layer", "how" and "price" as the others. -> [layout]."""
    B = PL.B
    PL.layer_only, PL.avoid = L, None
    PL.ban = {n: {x for x in B.balls[n].sites if len(x) != 2} for n in g["balls"]}
    out = []
    for a in tie_layouts(PL, S, g, seen, layer=L):
        a.update(shape(B, g, a), layer=L, how=how + " (tie)", price=round(PL._price(S, g, a["lanes"]), 3))
        out.append(a)
    return out


def pick_ties(B, ties):
    """Issue 252: of a group's tie layouts up to TIE_ALTS, per layer in turn the cheapest first (beside the k others)."""
    by_t, out = collections.defaultdict(list), []
    for a in sorted(ties, key=lambda a: (a["price"], a["layer"], a["how"])):
        by_t[a["layer"]].append(a)
    while len(out) < TIE_ALTS and any(by_t.values()):
        for L in sorted(by_t, key=lambda L: B.layers.index(L)):
            if by_t[L] and len(out) < TIE_ALTS:
                out.append(by_t[L].pop(0))
    return out


def revalue(B, g, pick):
    """Issue 247: what the placing model earns for each of a group's layouts: the entry's weight times its class-width
    mm less DETOUR times its mm beyond the group's shortest."""
    short = min(a["mm"] for a in pick)
    w = max(getattr(B.balls[n], "lane_weight", 1.0) for n in g["balls"])
    for a in pick:
        a["value"] = round(w * (a["wide_mm"] - DETOUR * (a["mm"] - short)), 4)


def choice_rows(items):
    """Issue 247: the rows between layouts of different groups the placing model needs beyond its sites: one per
    lattice point of a layer two or more layouts take (at most one of them: two lanes never share a point), and one per
    pair where one layout's closed strip is an edge of the other's way. items: {key: layout with "nodes", "edges",
    "strips"}. -> (cliques [[key]], pairs [(key, key)])."""
    at = collections.defaultdict(list)
    for key in sorted(items):
        for L, ns in sorted(items[key]["nodes"].items()):
            for q in sorted(ns):
                at[L, tuple(q)].append(key)
    cliques, seenc = [], set()
    for (L, q), ks in sorted(at.items()):
        ks = tuple(ks)
        if len({x[0] for x in ks}) > 1 and ks not in seenc:
            seenc.add(ks)
            cliques.append(list(ks))
    by_edge = collections.defaultdict(set)
    for key in sorted(items):
        for L, es in (items[key].get("edges") or {}).items():
            for e in es:
                by_edge[L, e].add(key)
    pairs = set()
    for key in sorted(items):
        for L, ss in (items[key].get("strips") or {}).items():
            for e in ss:
                for other in by_edge.get((L, tuple(e)), ()):
                    if other[0] != key[0]:
                        pairs.add(tuple(sorted((key, other))))
    return cliques, sorted(pairs)


def _put(B, g, fix, a, gid):
    """Issue 247 / 249: layout a of group g (id gid) into fix (B._small) as a required lane is; a ball on a layer of its
    entry beyond prefer gets that layer."""
    for r in a["lanes"]:
        o, L, nd = r["opt"], r["opt"]["layer"], r["nodes"]
        fix["balls"][o["lead"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": [list(q) for q in nd], "thin": r["thin"],
                                   "wide": list(r["wide"])}
        fix["nodes"][L] |= {tuple(q) for q in nd}
        if o["kind"] == "ball":
            fix["balls"][o["joiner"]] = {"site": list(o["sites"][0]), "layer": L, "nodes": None, "thin": None,
                                         "join": o["lead"], "join_kind": "ball"}
            fix["on_lead"].add(o["joiner"])
        elif o["kind"] == "via":
            fix["balls"][o["joiner"]] = {"site": list(o["sites"][1]), "layer": L, "nodes": None, "thin": None,
                                         "join": o["lead"], "join_kind": "via"}
            fix["strips"][L].add(tuple(o["strip"]))
        elif o["kind"] == "tie":                             # issue 252
            _tie_in(B, fix, o, L)
        fix["strips"][L] |= set(_run_ends(B, L, nd, g["width"], r["pars"]))
        for n in (o["lead"], o["joiner"]):
            if n:
                fix["groups"][n] = gid
                if L not in B.balls[n].layers:               # a layer of its entry beyond prefer
                    B.balls[n].layers = list(B.balls[n].layers) + [L]


def swap_layout(B, groups, fix, record, gid, a, by, why):
    """Issue 249: a best-effort group's lanes in the plan replaced by its layout a (another of its candidates), in place:
    its lattice points, strips and free sites out as `release` gives them back, a's in; the record's group gets a's
    lanes and "swapped". -> the group's balls."""
    g = groups[gid]
    gr = next(x for x in record["groups"] if x["balls"] == g["balls"] and "choice" in x)
    balls = sorted(n for n, k in fix["groups"].items() if k == gid)
    for n in balls:
        r = fix["balls"].pop(n)
        fix["on_lead"].discard(n)
        if r.get("nodes"):
            fix["nodes"][r["layer"]] -= {tuple(q) for q in r["nodes"]}
        del fix["groups"][n]
    for ln in gr["lanes"]:
        fix["strips"][ln["layer"]] -= {(tuple(p_), tuple(q_)) for p_, q_ in ln.get("pars", ())}
        if ln.get("joiner_site"):
            fix["strips"][ln["layer"]].discard(data.join_strip(ln["site"], ln["joiner_site"]))
        _tie_out(fix, ln)                                    # (issue 252)
    _put(B, g, fix, a, gid)
    gr["lanes"] = [dict(x) for x in a["recs"]]
    gr.update(layer=a["layer"], how=a["how"], value=a.get("value"), wide_mm=a["wide_mm"], mm=a["mm"])
    gr.setdefault("swapped", []).append({"by": by, "why": why, "layer": a["layer"], "sites": sorted(map(list, a["sites"].values()))})
    _refree(fix, record)
    return balls


def apply_choice(B, groups, fix, record, best, pick, info=None):
    """Issue 247: the best-effort layouts the placing model took (pick: {group id: index or None}) put into the plan as
    the required lanes are (fix: B._small, record: the product's lanes record), in place; a ball whose lane runs on a
    layer of its entry beyond prefer gets that layer (the later solves pin it there). The record gets every
    best-effort group with "choice": the index taken or None ("none": its balls are tracks like others), "candidates"
    and its lanes. -> (fix, record)."""
    for gid, i in sorted(pick.items()):
        g = groups[gid]
        old = next((x for x in record["groups"] if x["balls"] == g["balls"] and "choice" in x), None)
        wit_ = best[gid][i] if i is not None and best[gid][i].get("witness") else None
        if wit_ is not None:                                 # issue 249 round 2: a thin witness only: not pinned, the
            i = None                                         # ball a track like others (its way exists)
        if old is not None and i is None:                    # issue 249 (refill): a group left as it was
            continue
        gr = {"balls": g["balls"], "net": B.balls[g["balls"][0]].net, "must": False, "width": g["width"], "lanes": [],
              "choice": i, "candidates": len(best.get(gid) or ())}
        if i is None and wit_ is None and any(a.get("witness") for a in best.get(gid) or ()):
            gr["gave"] = True                                # issue 309 ([solve] lane_give): neither lane nor thin way
        if wit_ is not None:
            gr["witness"] = {"layer": wit_["layer"], "sites": sorted(map(list, wit_["sites"].values())), "mm": wit_["mm"]}
        if old is not None:                                  # issue 249 (refill): taken now, the record updated in place
            old.clear()
            old.update(gr, refilled=True)
            gr = old
        if i is not None:
            a = best[gid][i]
            _put(B, g, fix, a, gid)
            gr["lanes"] = [dict(x) for x in a["recs"]]
            gr.update(layer=a["layer"], how=a["how"], value=a["value"], wide_mm=a["wide_mm"], mm=a["mm"])
        if old is None:
            record["groups"].append(gr)
    _refree(fix, record)
    mm = [0.0, 0.0]
    for gr in record["groups"]:
        if not gr["must"]:
            for ln in gr["lanes"]:
                mm[0] += ln["mm"] - ln["thin_mm"]
                mm[1] += ln["mm"]
    record["mm"]["best"] = [round(x, 3) for x in mm]
    record["share"]["best"] = round(mm[0] / mm[1], 4) if mm[1] else None
    record["tracks"] = sum(len(gr["lanes"]) for gr in record["groups"])
    record["planned"] = len(fix["balls"])
    if info is not None:
        record["choose"] = info
    return fix, record


def lines(R):
    """The report's lines of the record."""
    out = []
    sh = R["share"]
    pct = lambda v: "-" if v is None else "%.1f %%" % (100 * v)
    out.append("通道规划（small_first = \"lanes\"）：%d 球，定下 %d 球、%d 根线；清空的孔位 %d 个；预计 ≥ 档宽的长度 必保 %s / 尽量 %s / 合计 %s；%s s" % (
        R["balls"], R["planned"], R["tracks"], len(R["free"]), pct(sh["must"]), pct(sh["best"]), pct(sh["all"]), R["seconds"]))
    for g in R["groups"]:
        for ln in g["lanes"]:
            out.append("  %s%s %s %g%s：%s 孔位 (%s) 朝 %s，%d 步%s，贴空球位 %d 步，清空 %d 个，代价 %g" % (
                ln["lead"], " + %s（%s）" % (ln["joiner"], "同一过孔" if ln["join"] == "ball" else "各一孔，焊盘层相连" if ln["join"] == "tie" else "线到前者的过孔") if ln["joiner"] else "",
                g["net"], g["width"], "（必保）" if g["must"] else "", ln["layer"], ",".join(str(x) for x in ln["site"]), ln["side"] or "-",
                ln["steps"], "" if all(ln["wide"]) else "（细到边）" if not any(ln["wide"]) else "（其中 %d 步细）" % sum(1 for w_ in ln["wide"] if not w_),
                ln["beside_empty"], len(ln["free"]), ln["cost"]) + ("；占了器件要的孔位 %d 个" % len(ln["parts"]) if ln.get("parts") else ""))
    ch = R.get("choose")
    if ch:                                                   # issue 247: lanes = "choose"
        bg = [g for g in R["groups"] if "choice" in g]
        st = ch.get("steps") or {}
        out.append("  尽量档线带（lanes = \"choose\"）：%d 组里摆位模型铺了 %d 组，到档宽 %g mm（权重后 %s）；候选 %d 个，%s s；模型 %s" % (
            len(bg), sum(1 for g in bg if g["choice"] is not None), round(sum(g.get("wide_mm", 0.0) for g in bg if g["choice"] is not None), 3),
            st.get("kept", "-"), sum(g["candidates"] for g in bg), ch.get("seconds"), ch.get("model")))
        none = [g for g in bg if g["choice"] is None]
        if none:
            gave = ["+".join(g["balls"]) for g in none if g.get("gave")]
            if gave:                                         # issue 309
                out.append("  给器件让出线带和细线通路（lane_give）：" + "、".join(gave))
            out.append("  不铺（当普通细线）：" + "、".join("%s（候选 %d）" % ("+".join(g["balls"]), g["candidates"]) for g in none))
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
