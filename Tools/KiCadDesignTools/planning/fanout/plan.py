"""BGA fan-out, the big supplies' plan before the assignment (issue 204, part two): each supply's corridor (the via
sites kept free so that its copper reaches the field's edge at least `neck` wide), its territory on the power layer and
its pad block on the capacitors' layer, computed from the ball map; the hand-written [[block]] / [[reserve]] it
replaces. Pure Python, no solver, no random number: the same data give the same bytes.

    python -m Tools.KiCadDesignTools.planning.fanout.plan <board dir> [--fan FILE] [--out DIR] [--no-png]

Input: the ball map and the nets (planning.bga_dump's geometry), fan.toml's classes and rule values, and per BGA the
big supplies with the sides their copper leaves by (a fact of the layout: where the regulator stands):

    [[bga.U1.supply]]
    net = "VDD_CPU"
    exit = ["N", "E"]
    neck = 0.6          # optional (0.6): the least width of the supply's way out, by ball
    gap = 0.2           # optional (0.2): territory to territory on the power layer

Not read: [[block]], [[reserve]], pins (fan.toml must have no [[block]] / [[reserve]] when [solve] plan = "file").

What it computes, per BGA:
  piles      each supply's balls (kind plane) in piles: two balls within CLUSTER pitches (Chebyshev) are one pile.
  corridors  per pile, the most balls first (then the net's name): the cheapest way on the power layer from a lattice
             point of the pile to the field's edge on one of its exit sides at `neck` wide, as lanes.py lays a small
             supply's lane: a step crosses the strip between two via sites, at `neck` (data.max_vias: 0.6 at a 0.65
             pitch keeps both sites free, or beside two empty positions that side alone, data.ext_side); a site costs
             the balls that still have it among their candidates (lanes.Guard.want; a site an earlier corridor keeps
             free and a corner of the supply's own balls cost nothing), plus LENGTH per mm and BEND per turn; no
             lattice point of another supply's ball, no site another supply's corridor keeps; the matching guard
             (lanes.Guard: every other ball that needs a via keeps a site, every [[plane]] net its vias) refuses a way,
             its sites dearer then closed, as lanes.py does; issue 261: the guard takes with a corridor's sites the
             corridors' line sites (issue 226) within a pitch of them, which data.line_ok gives no other net's ball
             once the plan is loaded (K350). The sites it keeps free become [[reserve]] of the net.
  territory  on the power layer, cells of one pitch centred on the ball positions (their edges on the via-site lines,
             so another net's via on a boundary stands in the gap; the field plus two rings beyond it, out to the
             rule area): a supply claims its balls' cells, the cells round every site its corridor keeps free and the
             cells along it, the ring cells beyond the field where the corridor leaves, and the eight cells round each
             of its balls (a contested cell to the nearer ball, a tie to none); a field region nobody claimed goes, when
             it borders one supply only, to it; when it borders several, each cell within NEAR_CELLS of them to the
             nearest (a tie to the one with less area per ball, then by name), the rest to ground; a region that
             borders none is ground. Only the piece holding the supply's balls is kept. Written as [[block]] entries
             with `gap` and `neck`, one per connected piece (`outline`, `holes`: issue 223, planning.fanout.outline);
             ground has none (the plane's pour takes the rest).
  pad block  on the capacitors' layer, per pile: the squares between four ball positions with at least two of the
             supply's balls at their corners (edges on the ball lines, the site in the middle), a square another
             supply has as many balls of left out: [[block]] layer = that layer, margin 0.05, vias 1, yield = true;
             issue 223: the squares merged into one polygon per connected piece (planning.fanout.outline: an exact
             union, a corner where two parts meet bridged, a step or notch below the zone's minimum width closed,
             each closing listed in fan_plan.txt), one [[block]] entry per piece.
  check      per supply, by ball (neck.judge with ball groups): every site in the field that is neither kept free for
             it nor a corner of its own balls holds another net's via (the worst case before the assignment); each
             ball's best corner reaches the field's edge through its territory at least `neck` wide; every ball has a
             corner site inside its territory; territories do not overlap (by construction).
  release    issue 261 (K351): a reserved site s of supply V is left out of [[reserve]] when another net's via at s
             (also where s is a corner of V's balls: once free, the ground fill, a part's via or a neighbour's ball
             may stand there), on top of the check's worst case, lowers no supply's width by ball below its value with
             every site reserved; singly first, then together: in the reserve order (net, then site) a site joins
             the released set when it and those before, all taken at once, still keep every supply at that value,
             and the check is made once more with all of them taken (the set is closed, not unique: another order
             may give another). Only the supplies the via reaches are judged (a corner of their balls, or the via's
             keep within their pieces' bounding boxes; every supply gives the same set on the RK3568 data). Fixed
             behaviour, no key; the planner's own worst case, not a measurement on a finished assignment.

Products (next to the fan.toml, or --out): fan_plan.toml ([bga.<ref>] block / reserve; the assignment reads it with
[solve] plan = "file"; the released sites in a comment), fan_plan.txt (per supply: balls, piles, the corridor's rows
and columns, the sites kept free, the area, the way out by ball and by via; the released sites with each one's width
taken alone, by ball before -> after, the sites released singly but not together), fan_plan.png (power layer:
territories, corridors, sites kept free x, released o, balls by kind; with matplotlib). Exit code: 0 every supply has its way out, 1 one has not (listed), 2 data the tool cannot use.
"""
import collections, heapq, math, os, sys, time

from Tools.KiCadDesignTools.planning.fanout import data, lanes, neck, outline

LENGTH = 1.0          # per mm of corridor
BEND = 1.0            # per turn
CLUSTER = 2           # balls of one supply within this many pitches (Chebyshev) are one pile
RING = 2              # cell rings beyond the field (one pitch each, to the rule area's edge)
RETRIES, BUMP, HARD_TRIES = 6, 8.0, 12
BESIDE = 50.0         # a corridor site at a corner of another supply's ball: its copper would lose that ball's cell
PAD_MARGIN = 0.05
BLOCK_MARGIN = 0.22   # a supply's via at least this far inside its territory (the L3 pour trial's R1: a via on the edge stands
                      # in the gap, its own way out pinched; r1: U13's via [13, 17] at 0.1 until the guard banned it)
INF = float("inf")
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def _key(n):
    return (len(n), n)


# ---------------------------------------------------------------------------------------------------- piles
def piles(B, net):
    """The supply's balls in piles (CLUSTER pitches, Chebyshev), each sorted by name, the piles by their first."""
    balls = sorted((n for n, b in B.balls.items() if b.net == net and b.kind == "plane"), key=_key)
    left, out = list(balls), []
    while left:
        pile, todo = [left.pop(0)], None
        todo = list(pile)
        while todo:
            p = B.balls[todo.pop()]
            near = [n for n in left if max(abs(B.balls[n].c - p.c), abs(B.balls[n].r - p.r)) <= CLUSTER]
            for n in near:
                left.remove(n)
                pile.append(n)
                todo.append(n)
        out.append(sorted(pile, key=_key))
    return sorted(out, key=lambda pl: _key(pl[0]))


# ---------------------------------------------------------------------------------------------------- the planner
class Planner:
    def __init__(self, P, B):
        self.P, self.B = P, B
        self.L = P.power_layers[0] if len(P.power_layers) == 1 else None
        if self.L is None:
            raise data.FanError("planning.fanout.plan: board.toml has %d layers of role power (one is needed)" % len(P.power_layers))
        self.sup = {s["net"]: s for s in B.supplies}
        self.nets = sorted(self.sup)
        self.own = {net: {s for n, b in B.balls.items() if b.net == net and b.kind == "plane" for s in b.corners()} for net in self.nets}
        self.ball_at = {(b.c, b.r): b for b in B.balls.values()}
        self.lows = sorted(n for n, b in B.balls.items() if b.kind == "low")
        self.G = lanes.Guard(B, set(), lows=self.lows)
        self.lines = sorted(getattr(B, "line_sites", ()) or (), key=lambda k: (len(k), k))     # issue 226's line sites
        self.pitch = min(B.px, B.py)
        self.coef = float(P.cost.get("lane_site") or 0.0) or 1.0
        self.nodes = set(B.nodes(self.L))
        self.freed = {}                                      # site -> net that keeps it free
        cnt = collections.Counter((b.net, s) for b in B.balls.values() if b.kind == "plane" and b.net in self.sup for s in b.corners())
        self.inside_other = {s: net for (net, s), k in sorted(cnt.items()) if k >= 2}       # a corner of two balls of a supply
        self.beside = collections.defaultdict(set)           # site -> the supplies with a ball at that corner
        for (net, s) in cnt:
            self.beside[s].add(net)
        self.corr = []                                       # [{net, pile, nodes, sites, side, cost, held}]

    # ---- the corridors
    def _search(self, net, pile, bump, hard, goal_sites=None):
        """The cheapest corridor of a pile: a way over the via sites (a row or a column of sites kept free: the copper
        runs along it between the vias of the rows beside it, two pitches less what each keeps: 0.75 at 0.65), from a
        corner of one of the pile's balls to a site of the field's outermost row on an exit side. -> None or {"nodes"
        (the sites in order), "sites" (those kept free: not the supply's own corners), "cost", "side"}."""
        B, W = self.B, self.sup[net]["neck"]
        R_ = B.rules
        keep = max(R_["via"] / 2 + R_["clearance"], R_["hole"] / 2 + R_["hole_clearance"])
        if 2 * min(B.px, B.py) - 2 * keep < W - 1e-9:
            return None
        exits = set(self.sup[net]["exit"])
        own = self.own[net]
        want = self.G.want
        inside = self.inside_other                           # site -> another supply whose pile it lies in

        def cost(s):
            if s in own:
                return BESIDE if self.beside.get(s, set()) - {net} else 0.0
            if s in self.freed:
                return 0.0 if self.freed[s] == net else None
            if s in hard or s in self.G.taken or inside.get(s, net) != net or B.reserved.get(s, {net}) != {net}:
                return None
            return self.coef * want.get(s, 0.0) + bump.get(s, 0.0) + (BESIDE if self.beside.get(s, set()) - {net} else 0.0)

        def side(s):
            return "".join(x for x, hit in (("N", s[1] == 0), ("E", s[0] == B.ncol), ("S", s[1] == B.nrow), ("W", s[0] == 0)) if hit)

        heap, best, parent = [], {}, {}
        for n in pile:
            for q in B.balls[n].corners():
                st = (q, -1)
                c0 = BESIDE if self.beside.get(q, set()) - {net} else 0.0      # (a corner another supply's ball shares)
                if c0 < best.get(st, INF):
                    best[st], parent[st] = c0, None
                    heapq.heappush(heap, (c0, st))
        goal = None
        while heap:
            c, st = heapq.heappop(heap)
            if c > best.get(st, INF) + 1e-12:
                continue
            a, d = st
            if (a in goal_sites) if goal_sites is not None else bool(set(side(a)) & exits):
                goal = st
                break
            if d >= 0 and B.is_edge(a):                      # the outermost row of sites: an end, not a way along the edge
                continue
            for k, (dx, dy) in enumerate(DIRS):
                b = (a[0] + dx, a[1] + dy)
                if not (0 <= b[0] <= B.ncol and 0 <= b[1] <= B.nrow):
                    continue
                cs = cost(b)
                if cs is None:
                    continue
                c2 = c + cs + LENGTH * (B.px if dx else B.py) + (BEND if d >= 0 and k != d else 0.0)
                st2 = (b, k)
                if c2 < best.get(st2, INF) - 1e-12:
                    best[st2], parent[st2] = c2, st
                    heapq.heappush(heap, (c2, st2))
        if goal is None:
            return None
        path, st = [], goal
        while st is not None:
            path.append(st[0])
            st = parent[st]
        path.reverse()
        keep_ = {s for s in path if s not in own}
        return {"nodes": path, "sites": keep_, "all": set(path), "cost": best[goal], "side": side(goal[0])}

    def _lines_near(self, sites):
        """Issue 261: the corridors' line sites (issue 226) within a pitch of the sites -> {line site: [those sites]}.
        Once the plan is loaded, data.line_ok gives no other net's ball such a line site (a via there would stand in
        the corridor kept free), so the matching guard takes them together with the corridor's sites."""
        B, out = self.B, {}
        for k in self.lines:
            kx, ky = B.via_xy(k)
            near = [s for s in sites if math.hypot(B.site_xy(*s)[0] - kx, B.site_xy(*s)[1] - ky) < self.pitch - 1e-9]
            if near:
                out[k] = near
        return out

    def corridor(self, net, pile, goal_sites=None):
        bump, hard, held = {}, set(), []
        for attempt in range(RETRIES + HARD_TRIES):
            r = self._search(net, pile, bump, hard, goal_sites)
            if r is None:
                return None, held
            new = sorted((s for s in r["sites"] if s not in self.freed), key=lambda s: (len(s), s))
            lines = self._lines_near(new)
            ok, why = self.G.take(new + sorted(lines, key=lambda s: (len(s), s)))
            if not ok:                                       # a line site's clash is the corridor sites beside it
                why["sites"] = sorted({t for s in why["sites"] for t in (lines.get(s) or [s])}, key=lambda s: (len(s), s))
            if ok:
                # every site of the way is kept for the net (its own corners too: another net's via there would cut
                # the corridor, r2: VCCA_1V8 N10 on VCC_DDR's, 0.369), but a corner another supply's ball shares
                for s in r["all"]:
                    if not (self.beside.get(s, set()) - {net}):
                        self.freed.setdefault(s, net)
                r["kept"] = sorted(s for s in r["all"] if self.freed.get(s) == net)
                return r, held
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

    def _joined(self, net, r):
        """The sites kept for the net joined to corridor r, a pitch apart, from the corridor's sites (a ball with a
        corner among them is joined; another gets a spur)."""
        ok = {s for s, n in self.freed.items() if n == net}
        seen = set(s for s in r["all"] if s in ok or s in r["sites"])
        todo = list(seen)
        while todo:
            a = todo.pop()
            for dx, dy in DIRS:
                b = (a[0] + dx, a[1] + dy)
                if b in ok and b not in seen:
                    seen.add(b)
                    todo.append(b)
        return seen

    # ---- the territories
    def cells(self):
        """{half-pitch cell (u, v): net} over the field and RING rings beyond it (u = 2 c + 0 / 1 of the ball cell c)."""
        B = self.B
        lo, hx, hy = -RING, B.ncol + RING, B.nrow + RING
        allc = [(c, r) for c in range(lo, hx) for r in range(lo, hy)]
        field = lambda q: 0 <= q[0] < B.ncol and 0 <= q[1] < B.nrow
        owner = {}
        ballpos = {(b.c, b.r): b.net for b in B.balls.values() if b.kind == "plane" and b.net in self.sup}
        # 1. the balls' own cells
        for q, net in ballpos.items():
            owner[q] = net
        # 2. the corridors: their lattice points, the cells round each site they keep free, the rings where they leave
        claim = collections.defaultdict(set)
        for cr in self.corr:
            net = cr["net"]
            for (i, j) in cr["all"]:
                for q in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j)):
                    claim[q].add(net)
            end = cr["nodes"][-1]
            for side in cr["side"]:
                if side not in self.sup[net]["exit"]:
                    continue
                for q in self._beyond(end, side, [q for q in claim if net in claim[q]]):
                    claim[q].add(net)
        for q in sorted(claim):
            if q in owner:
                continue
            if len(claim[q]) == 1:
                owner[q] = next(iter(claim[q]))
        # 2b. the four cells round every corner of a supply's balls that no other supply's ball shares (its vias may
        # stand there: the assignment keeps a [[plane]] ball's vias inside its block); a cell two supplies claim so: none
        cc = collections.defaultdict(set)
        for b in B.balls.values():
            if b.kind != "plane" or b.net not in self.sup:
                continue
            for s_ in b.corners():
                if self.beside.get(s_, set()) - {b.net}:
                    continue
                for q in ((s_[0] - 1, s_[1] - 1), (s_[0], s_[1] - 1), (s_[0] - 1, s_[1]), (s_[0], s_[1])):
                    if field(q) and q not in owner:
                        cc[q].add(b.net)
        for q in sorted(cc):
            if len(cc[q]) == 1:
                owner[q] = next(iter(cc[q]))
        # 3. the eight cells round each ball: the nearer ball's supply, a tie to none
        near = {}
        for q, net in sorted(ballpos.items()):
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    p = (q[0] + dc, q[1] + dr)
                    if p in owner or not field(p):
                        continue
                    dist = (max(abs(dc), abs(dr)), abs(dc) + abs(dr))
                    if p not in near or dist < near[p][0]:
                        near[p] = (dist, {net})
                    elif dist == near[p][0]:
                        near[p][1].add(net)
        for p, (dist, nets) in sorted(near.items()):
            if len(nets) == 1:
                owner[p] = next(iter(nets))
        # 4. the field nobody claimed: each supply spreads from its cells into its sector (the side of its balls
        # towards its exits: exits W and N, the cells west of its easternmost ball and north of its southernmost; one
        # exit E, the cells east of its westernmost ball in the rows of its balls; ...), breadth first, all supplies in
        # step; a cell two reach at once goes to the one with less area per ball (then by name); what none reaches
        # (outside every sector, or cut off) is ground
        area = collections.Counter(n for q, n in owner.items() if field(q))
        nb = {net: max(1, sum(1 for b in B.balls.values() if b.net == net and b.kind == "plane")) for net in self.nets}
        per = {net: area[net] / nb[net] for net in self.nets}
        sector = {net: self._sector(net) for net in self.nets}
        frontier = {q: n for q, n in owner.items() if field(q) and n in self.sup}
        while frontier:
            nxt = {}
            for q in sorted(frontier):
                n = frontier[q]
                for dx, dy in DIRS:
                    p = (q[0] + dx, q[1] + dy)
                    if not field(p) or p in owner or not sector[n](p):
                        continue
                    if p not in nxt or (per[n], n) < (per[nxt[p]], nxt[p]):
                        nxt[p] = n
            for p, n in nxt.items():
                owner[p] = n
            frontier = nxt
        # 4a. beyond the field on its exit sides, out to the rule area: every cell of the outermost row there
        for net in self.nets:
            mine = [q for q, n in owner.items() if n == net and field(q)]
            for side in self.sup[net]["exit"]:
                for q in self._beyond(None, side, mine):
                    owner.setdefault(q, net)
        # 4b. every ball of a supply has a corner site inside its territory (the four cells round it): where none
        # has, the corner whose cells hold the fewest other supplies' balls is claimed (none: left, listed)
        for q, net in sorted(ballpos.items()):
            i0, j0 = q
            corners = [(i0, j0), (i0 + 1, j0), (i0, j0 + 1), (i0 + 1, j0 + 1)]
            cl = lambda s_: [(s_[0] - 1, s_[1] - 1), (s_[0], s_[1] - 1), (s_[0] - 1, s_[1]), (s_[0], s_[1])]
            if any(all(owner.get(p) == net for p in cl(s_)) for s_ in corners):
                continue
            ok = [s_ for s_ in corners if all(ballpos.get(p, net) == net for p in cl(s_))]
            if ok:
                s_ = min(ok, key=lambda s_: (sum(1 for p in cl(s_) if owner.get(p) not in (None, net)), s_))
                for p in cl(s_):
                    owner[p] = net
        # 5. half-pitch cells (quarters of a ball cell, edges on the via-site and the ball lines): every corner of a
        # supply's balls that no other supply's ball shares, and every site its corridors keep free, holds the four
        # quarters round it (the square of the site: its edges on the ball lines, 0.325 from the via), whatever
        # the ball cells said (not a quarter of another supply's ball cell): where two supplies' own vias are
        # neighbours the boundary runs on the ball line between them, elsewhere on the site lines
        quarter = {}
        for (c, r), n in owner.items():
            for a in (0, 1):
                for b in (0, 1):
                    quarter[2 * c + a, 2 * r + b] = n
        sq = lambda s_: [(2 * s_[0] - 1, 2 * s_[1] - 1), (2 * s_[0], 2 * s_[1] - 1), (2 * s_[0] - 1, 2 * s_[1]), (2 * s_[0], 2 * s_[1])]
        for b in sorted(B.balls.values(), key=lambda b: _key(b.name)):
            if b.kind != "plane" or b.net not in self.sup:
                continue
            for s_ in b.corners():
                if not (self.beside.get(s_, set()) - {b.net}):
                    for q in sq(s_):
                        cq = (q[0] // 2, q[1] // 2)
                        if ballpos.get(cq, b.net) == b.net and not (claim.get(cq, set()) - {b.net}):
                            quarter[q] = b.net       # (not into another supply's corridor: its band needs the whole cells)
        for cr in self.corr:
            for s_ in cr["all"]:
                for q in sq(s_):
                    if ballpos.get((q[0] // 2, q[1] // 2), cr["net"]) == cr["net"]:
                        quarter[q] = cr["net"]
        # 5b. a small supply that may leave on the power layer (a [[track]] entry naming it) keeps its corners out of
        # every territory (the square of each corner site, but a supply's own ball cell or a corridor's square): its
        # via and the start of its track are not in a big supply's block (the official boards: no big-supply outline
        # covers a small supply's L3 track; r2: MIPI_AVDD_0V9 W14's lead in VDD_GPU's block)
        corr_q = {q for cr in self.corr for s_ in cr["all"] for q in sq(s_)}
        for b in sorted(B.balls.values(), key=lambda b: _key(b.name)):
            if not b.small or self.L not in b.layers:
                continue
            for s_ in b.corners():
                for q in sq(s_):
                    if q in corr_q or (q[0] // 2, q[1] // 2) in ballpos:
                        continue
                    quarter.pop(q, None)
        # 6. one piece per supply: the piece with its balls (and its corridors), the rest dropped
        out = {}
        for net in self.nets:
            mine = {q for q, n in quarter.items() if n == net}
            keep = {(2 * q[0] + a, 2 * q[1] + b) for q, n in ballpos.items() if n == net for a in (0, 1) for b in (0, 1)}
            todo = list(keep)
            while todo:
                q = todo.pop()
                for dx, dy in DIRS:
                    p = (q[0] + dx, q[1] + dy)
                    if p in mine and p not in keep:
                        keep.add(p)
                        todo.append(p)
            for q in keep:
                out[q] = net
        return out

    def _sector(self, net):
        """The cells towards a supply's exit sides from its balls (a function of the cell)."""
        B = self.B
        bs = [b for b in B.balls.values() if b.net == net and b.kind == "plane"]
        c0, c1 = min(b.c for b in bs), max(b.c for b in bs)
        r0, r1 = min(b.r for b in bs), max(b.r for b in bs)
        ex = set(self.sup[net]["exit"])
        def axis(v, lo, hi, minus, plus):
            if minus and plus:
                return True
            if minus:
                return v <= hi
            if plus:
                return v >= lo
            return lo <= v <= hi
        return lambda q: axis(q[0], c0, c1, "W" in ex, "E" in ex) and axis(q[1], r0, r1, "N" in ex, "S" in ex)

    def _beyond(self, end, side, mine):
        """The ring cells beyond the field where a corridor leaves by `side`: straight out from the corridor's cells
        on the field's outermost row of that side (to RING)."""
        B = self.B
        if side == "N":
            cols = sorted({q[0] for q in mine if q[1] == 0})
            return [(c, -k) for c in cols for k in range(1, RING + 1)]
        if side == "S":
            cols = sorted({q[0] for q in mine if q[1] == B.nrow - 1})
            return [(c, B.nrow - 1 + k) for c in cols for k in range(1, RING + 1)]
        if side == "W":
            rows = sorted({q[1] for q in mine if q[0] == 0})
            return [(-k, r) for r in rows for k in range(1, RING + 1)]
        rows = sorted({q[1] for q in mine if q[0] == B.ncol - 1})
        return [(B.ncol - 1 + k, r) for r in rows for k in range(1, RING + 1)]

    def rects(self, cells):
        """Half-pitch cells -> rectangles [x0, y0, x1, y1] (BGA-centre mm): runs along each row, joined with the same
        run below."""
        B = self.B
        x = lambda u: round(B.site_xy(0, 0)[0] + u * B.px / 2, 4)
        y = lambda v: round(B.site_xy(0, 0)[1] + v * B.py / 2, 4)
        runs = collections.defaultdict(list)
        for r in sorted({q[1] for q in cells}):
            cs = sorted(q[0] for q in cells if q[1] == r)
            start = prev = None
            for c in cs + [None]:
                if c is not None and prev is not None and c == prev + 1:
                    prev = c
                    continue
                if start is not None:
                    runs[(start, prev)].append(r)
                start = prev = c
        out = []
        for (c0, c1), rows in sorted(runs.items()):
            rows = sorted(rows)
            s = rows[0]
            for a, b in zip(rows, rows[1:] + [None]):
                if b is not None and b == a + 1:
                    continue
                out.append([x(c0), y(s), x(c1 + 1), y(a + 1)])
                s = b
        return sorted(out, key=lambda t: (t[1], t[0]))

    # ---- the pad blocks
    def pads(self, net, pile):
        B = self.B
        mine = {(B.balls[n].c, B.balls[n].r) for n in pile}
        sq = set()
        for (c, r) in mine:
            for i, j in ((c - 1, r - 1), (c, r - 1), (c - 1, r), (c, r)):
                corners = [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)]
                k = sum(1 for q in corners if q in mine)
                other = collections.Counter(self.ball_at[q].net for q in corners if q in self.ball_at and q not in mine
                                            and self.ball_at[q].net in self.sup)
                if k >= 2 and all(v < k for v in other.values()):
                    sq.add((i, j))
        out = []
        for (i, j) in sorted(sq, key=lambda t: (t[1], t[0])):
            x0, y0 = B.xy(i, j)
            x1, y1 = B.xy(i + 1, j + 1)
            out.append([x0, y0, x1, y1])
        return out

    # ---- everything
    def run(self):
        t0 = time.time()
        B = self.B
        order = []
        for net in self.nets:
            for k, pile in enumerate(piles(B, net)):
                order.append((net, k, pile))
        order.sort(key=lambda t: (-len(t[2]), t[0], t[1]))
        short = []
        for net, k, pile in order:
            r, held = self.corridor(net, pile)
            if r is None:
                short.append({"net": net, "pile": pile, "why": "no way to %s" % "/".join(self.sup[net]["exit"]), "held": held[-3:]})
                continue
            r.update(net=net, pile=pile, held=held)
            self.corr.append(r)
            # every ball of the pile joined to its corridor over sites of the net (its corners, a pitch apart, or
            # sites kept free): a ball whose corners are not gets a spur of its own, laid like a corridor
            for n in pile:
                comp = self._joined(net, r)
                if any(s in comp for s in B.balls[n].corners()):
                    continue
                sp, held2 = self.corridor(net, [n], goal_sites=comp)
                if sp is None:
                    short.append({"net": net, "pile": [n], "why": "no spur to its corridor", "held": held2[-3:]})
                    continue
                sp.update(net=net, pile=[n], held=held2, spur=True)
                self.corr.append(sp)
        owner = self.cells()
        territory = {net: sorted(q for q, n in owner.items() if n == net) for net in self.nets}
        blocks, pads = [], []
        cap_layer = self.P.all_layers[-1] if B.pad_layer == self.P.all_layers[0] else self.P.all_layers[0]
        for net in self.nets:
            rs = self.rects(territory[net])
            if rs:
                blocks.append({"net": net, "layer": self.L, "rects": rs, "gap": self.sup[net]["gap"], "neck": self.sup[net]["neck"],
                               "margin": BLOCK_MARGIN})
        for net in self.nets:
            sq = [q for k, pile in enumerate(piles(B, net)) for q in self.pads(net, pile)]
            if sq:
                pads.append({"net": net, "layer": cap_layer, "rects": sq, "margin": PAD_MARGIN, "vias": 1, "yield": True})
        for lst in (blocks, pads):                           # issue 223: one polygon per connected piece
            for b in lst:
                others = [r for o in lst if o["net"] != b["net"] for r in o["rects"]]
                try:
                    b["pieces"], b["notes"] = outline.pieces(b["rects"], others)
                except outline.OutlineError as e:
                    raise data.FanError("planning.fanout.plan: %s on %s: %s" % (b["net"], b["layer"], e))
        reserve = sorted(((s, net) for s, net in self.freed.items()), key=lambda t: (t[1], t[0]))
        base = self.check(blocks, reserve)
        rel = self.release(blocks, reserve, base)            # issue 261: the reserved sites nobody's width needs
        gone = {s for s, _ in rel["released"]}
        reserve = [t for t in reserve if t[0] not in gone]
        checks = self.check(blocks, reserve, taken=gone) if gone else base
        rel["after"] = {net: checks[net]["ball_least"] for net in self.nets}
        return {"corridors": self.corr, "short": short, "territory": territory, "blocks": blocks, "pads": pads,
                "reserve": reserve, "checks": checks, "release": rel, "seconds": round(time.time() - t0, 2)}

    # ---- issue 261: the reserved sites whose occupation lowers no supply's width
    def _reaches(self, blocks, s):
        """The supplies a via at site s may change: s is a corner of their balls (their own via there in the worst
        case), or the via's keep reaches their territory's pieces (their bounding boxes)."""
        B = self.B
        x, y = B.site_xy(*s)
        r = neck.keep_of(B) + 1e-6
        out = set()
        for b in blocks:
            for pc in b["pieces"]:
                xs = [p[0] for p in pc["outline"]]
                ys = [p[1] for p in pc["outline"]]
                if min(xs) - r <= x <= max(xs) + r and min(ys) - r <= y <= max(ys) + r:
                    out.add(b["net"])
        return out | {net for net in self.nets if s in self.own[net]}

    def release(self, blocks, reserve, base, naive=False):
        """Issue 261. A reserved site s of supply V is released when another net's via at s (also where s is a corner
        of V's balls: once free, the ground fill, a part's via or a neighbour's ball may stand there), on top of the
        worst case of check(), lowers no supply's width by ball below its value with every site reserved (`base`);
        tried singly, then together: in the reserve order (net, then site) a site joins the released set R when R and
        it, all taken at once, still keep every supply at its base (the set is closed; another order may give another
        closed set: it is not unique). Only the supplies the via reaches are judged (_reaches; `naive`: every supply,
        the same set on the RK3568 data, issue 261 round 2). -> {"order", "base", "single": [{site, net, width (V's
        ball_least with s alone taken), drops {net: ball_least below its base}}], "released": [(site, net)],
        "single_only": [(site, net)] (singly yes, not together)}."""
        bl = {net: (base[net] or {}).get("ball_least") for net in self.nets}
        has = {b["net"] for b in blocks}
        low = lambda got: {n: w for n, w in got.items() if bl[n] is None or w is None or w < bl[n] - 1e-9}
        single, ok1 = [], []
        for s, net in reserve:
            if net not in has or bl[net] is None:
                single.append({"site": s, "net": net, "width": None, "drops": {}, "skip": "no territory"})
                continue
            nets = self.nets if naive else sorted(self._reaches(blocks, s) & has)
            got = {n: c["ball_least"] for n, c in self.check(blocks, reserve, taken={s}, nets=nets).items()}
            d = low(got)
            single.append({"site": s, "net": net, "width": got.get(net), "drops": d})
            if not d:
                ok1.append((s, net))
        rel, only = [], []
        for s, net in ok1:
            taken = {t for t, _ in rel} | {s}
            nets = self.nets if naive else sorted(self._reaches(blocks, s) & has)
            got = {n: c["ball_least"] for n, c in self.check(blocks, reserve, taken=taken, nets=nets).items()}
            (only if low(got) else rel).append((s, net))
        return {"order": "reserve order (net, then site)", "base": bl, "single": single, "released": rel, "single_only": only}

    def check(self, blocks, reserve, taken=(), nets=None):
        """Per supply, by ball and by via, with every other site of the field holding another net's via; the sites in
        `taken` (issue 261) hold another net's via whatever they are (reserved, a corner of the supply's balls);
        `nets`: only these supplies."""
        B, P = self.B, self.P
        rect = neck.field_rect(B)
        polys = {b["net"]: b["pieces"] for b in blocks}                  # issue 223: the pieces as written
        gaps = {b["net"]: b["gap"] for b in blocks}
        res = dict(reserve)
        hole = neck.keep_of(B)
        rpad = B.rules["via"] / 2
        out = {}
        for net in (self.nets if nets is None else nets):
            if net not in polys:
                out[net] = {"least": None, "ball_least": None, "inside": [], "outside": sorted(n for n, b in B.balls.items() if b.net == net and b.kind == "plane")}
                continue
            region = neck.Region(net, self.L, [(p, gaps[net]) for p in polys[net]],
                                 [(p, gaps[n]) for n in polys if n != net for p in polys[n]], rect)
            vias = []
            for i in range(B.ncol + 1):
                for j in range(B.nrow + 1):
                    s = (i, j)
                    pos = B.site_xy(i, j)
                    if s in taken:
                        vias.append((pos, "other", hole, "other %d,%d" % (i, j)))
                    elif s in self.own[net]:
                        vias.append((pos, net, hole, "%s %d,%d" % (net, i, j)))
                    elif res.get(s) == net:
                        continue
                    else:
                        vias.append((pos, res.get(s, "other"), hole, "%s %d,%d" % (res.get(s, "other"), i, j)))
            groups = {net: {n: [B.site_xy(*s) for s in b.corners()] for n, b in B.balls.items() if b.net == net and b.kind == "plane"}}
            rec = neck.judge(B, {(net, self.L): region}, {(net, self.L): self.sup[net]["neck"]}, vias, rpad, groups=groups)[0]
            inside = [n for n, b in B.balls.items() if b.net == net and b.kind == "plane"
                      and any(region.contains(B.site_xy(*s), rpad) for s in b.corners())]
            outside = sorted((n for n, b in B.balls.items() if b.net == net and b.kind == "plane" and n not in inside), key=_key)
            out[net] = {"least": rec.get("least"), "ball_least": rec.get("ball_least"), "ball": rec.get("ball"),
                        "ball_below": rec.get("ball_below", []), "ball_at": rec.get("ball_at"), "ball_between": rec.get("ball_between", []),
                        "inside": sorted(inside, key=_key), "outside": outside}
        return out


# ---------------------------------------------------------------------------------------------------- products
def _f(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def toml_text(plans):
    """{ref: run()} -> fan_plan.toml's text."""
    lines = ["# fan_plan.toml: written by planning.fanout.plan (issue 204), never edited by hand: change the [[bga.<ref>.supply]]",
             "# entries of fan.toml and run the planner again. The assignment reads it with [solve] plan = \"file\".", ""]
    for ref in sorted(plans):
        R = plans[ref]
        for b in R["blocks"]:                                # issue 223: one entry per piece, its outline and holes
            for pc in b["pieces"]:
                lines += ["[[bga.%s.block]]" % ref, 'net = "%s"' % b["net"], 'layer = "%s"' % b["layer"]] + _outline_lines(pc) + [
                          "gap = %s" % _f(b["gap"]), "neck = %s" % _f(b["neck"]), "margin = %s" % _f(b["margin"]), ""]
        for b in R["pads"]:
            for pc in b["pieces"]:
                lines += ["[[bga.%s.block]]" % ref, 'net = "%s"' % b["net"], 'layer = "%s"' % b["layer"]] + _outline_lines(pc) + [
                          "margin = %s" % _f(b["margin"]), "vias = %d" % b["vias"], "yield = true", ""]
        rel = (R.get("release") or {}).get("released") or []
        if rel:                                              # issue 261: not data, a record (fan_plan.txt has the widths)
            lines += ["# issue 261: %d reserved sites released (another net's via there, singly and all together, lowers no" % len(rel),
                      "# supply's width by ball in the planner's worst case; tried in the reserve order, the set is not unique):"]
            for net in sorted({n for _, n in rel}):
                lines.append("#   %s %s" % (net, " ".join("(%s, %s)" % tuple(_f(v) for v in R["_B"].site_xy(*s)) for s, n in rel if n == net)))
            lines.append("")
        for s, net in R["reserve"]:
            x, y = R["_B"].site_xy(*s)
            lines += ["[[bga.%s.reserve]]" % ref, 'net = "%s"' % net, "rect = [%s, %s, %s, %s]" % (_f(x), _f(y), _f(x), _f(y)), ""]
    return "\n".join(lines)


def _ring_text(r):
    return "[%s]" % ", ".join("[%s, %s]" % (_f(x), _f(y)) for x, y in r)


def _outline_lines(pc):
    """Issue 223: a piece as the lines of its [[block]] entry."""
    out = ["outline = %s" % _ring_text(pc["outline"])]
    if pc["holes"]:
        out.append("holes = [%s]" % ", ".join(_ring_text(h) for h in pc["holes"]))
    return out


def _area(B, cells):
    """mm² of the half-pitch cells inside the field."""
    return round(sum(1 for q in cells if 0 <= q[0] < 2 * B.ncol and 0 <= q[1] < 2 * B.nrow) * B.px * B.py / 4, 2)


def report(plans):
    out = ["BGA 扇出：大电源的规划（planning.fanout.plan，issue 204）", ""]
    for ref in sorted(plans):
        R, B = plans[ref], plans[ref]["_B"]
        rel = R.get("release") or {"released": [], "single_only": [], "single": [], "base": {}, "after": {}}
        out.append("== %s：%d 路大电源，%d 条走廊，留空的孔位 %d 个（放开 %d 个，issue 261）" % (
            ref, len(B.supplies), len(R["corridors"]), len(R["reserve"]), len(rel["released"])))
        out.append("  放开预留孔位：一个预留孔位被别的网络的过孔占掉（自家球的角孔位也算），在规划的最坏情况下任何一路电源按球的宽度"
                   "都不低于全部预留时的值，才放开；按预留的次序（网络、孔位）逐个试，和已放开的合在一起再判一次，集合闭合但不唯一"
                   "（换个次序可能不同）")
        for net in sorted({s["net"] for s in B.supplies}):
            sup = next(s for s in B.supplies if s["net"] == net)
            pls = piles(B, net)
            nb = sum(len(p) for p in pls)
            C = R["checks"][net]
            out.append("  %s：%d 球，%d 堆；出口 %s；分区面积（球区内）%.2f mm²，每球 %.2f；通路按球 %s / 按孔 %s（要 %s）%s%s" % (
                net, nb, len(pls), "/".join(sup["exit"]), _area(B, R["territory"][net]), _area(B, R["territory"][net]) / max(1, nb),
                C["ball_least"], C["least"], _f(sup["neck"]),
                "；最窄的球 %s 在 %s（%s）" % (C["ball"], C["ball_at"], "、".join(C["ball_between"])) if C.get("ball_at") else "",
                "；没有角孔位在分区里的球：%s" % " ".join(C["outside"]) if C["outside"] else ""))
            width = {(tuple(d["site"]), d["net"]): d["width"] for d in rel["single"]}
            mine = [s for s, n in rel["released"] if n == net]
            only = [s for s, n in rel["single_only"] if n == net]
            out.append("    放开的预留孔位 %d 个%s；按球 %s → %s%s" % (
                len(mine), "：" + " ".join("%d,%d（单独 %s）" % (s[0], s[1], _w(width.get((s, net)))) for s in mine) if mine else "",
                _w(rel["base"].get(net)), _w(rel["after"].get(net)),
                "；单独可放、合在一起不行（留着）：%s" % " ".join("%d,%d（单独 %s）" % (s[0], s[1], _w(width.get((s, net)))) for s in only) if only else ""))
            for b in [b for b in R["blocks"] + R["pads"] if b["net"] == net]:       # issue 223: the outlines
                out.append("    %s 层的块：%d 块（外形 %s 个顶点%s），面积 %.2f mm²%s" % (
                    b["layer"], len(b["pieces"]), " / ".join(str(len(pc["outline"])) for pc in b["pieces"]),
                    "，洞 %d 个" % sum(len(pc["holes"]) for pc in b["pieces"]) if any(pc["holes"] for pc in b["pieces"]) else "",
                    sum(outline.area(pc) for pc in b["pieces"]),
                    "；收口 %s" % "，".join(note_text(n) for n in b["notes"]) if b["notes"] else ""))
            for cr in [c for c in R["corridors"] if c["net"] == net]:
                rows = sorted({q[1] for q in cr["nodes"]})
                cols = sorted({q[0] for q in cr["nodes"]})
                out.append("    %s（%s 起，%d 球）：%s，%d 步，经过孔位行 %s、列 %s；留给本网络 %d 个孔位：%s；代价 %.2f%s" % (
                    "支线" if cr.get("spur") else "走廊", cr["pile"][0], len(cr["pile"]), "接到走廊" if cr.get("spur") else "朝 " + cr["side"],
                    len(cr["nodes"]) - 1, _span(rows), _span(cols), len(cr["kept"]),
                    " ".join("%d,%d" % s for s in cr["kept"]), cr["cost"],
                    "；守卫拒过 %d 次" % len(cr["held"]) if cr["held"] else ""))
        for s in R["short"]:
            out.append("  没有走廊：%s（%s 起）：%s" % (s["net"], s["pile"][0], s["why"]))
        out.append("")
    return "\n".join(out) + "\n"


NOTE_KIND = {"bridge": "角接补块", "separate": "角接切开", "step": "台阶", "notch": "缺口", "tab": "细条", "notch_open": "缺口未补"}


def note_text(n):
    """Issue 223: one closing of planning.fanout.outline as text."""
    return "%s（%s，%+.4f mm²，在 %s, %s）" % (NOTE_KIND.get(n["kind"], n["kind"]), {"out": "向外", "in": "向内"}.get(n["way"], "未改"),
                                         n["area"], _f(n["at"][0]), _f(n["at"][1]))


def _w(v):
    return "-" if v is None else _f(v)


def _span(v):
    return "%d..%d" % (v[0], v[-1]) if len(v) > 1 else str(v[0])


def picture(plans, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False
    cols = ["#d95f02", "#1b9e77", "#7570b3", "#e7298a", "#66a61e", "#e6ab02", "#a6761d", "#1f78b4"]
    refs = sorted(plans)
    fig, axes = plt.subplots(1, len(refs), figsize=(10 * len(refs), 10), squeeze=False)
    for ax, ref in zip(axes[0], refs):
        R, B = plans[ref], plans[ref]["_B"]
        nets = sorted({s["net"] for s in B.supplies})
        col = {n: cols[k % len(cols)] for k, n in enumerate(nets)}
        for net in nets:
            for q in R["territory"][net]:
                x0, y0 = B.site_xy(0, 0)[0] + q[0] * B.px / 2, B.site_xy(0, 0)[1] + q[1] * B.py / 2
                ax.add_patch(plt.Rectangle((x0, y0), B.px / 2, B.py / 2, color=col[net], alpha=0.25, lw=0))
        for cr in R["corridors"]:
            xs = [B.site_xy(*q)[0] for q in cr["nodes"]]
            ys = [B.site_xy(*q)[1] for q in cr["nodes"]]
            ax.plot(xs, ys, "-", color=col[cr["net"]], lw=3)
        for s, net in R["reserve"]:
            x, y = B.site_xy(*s)
            ax.plot([x], [y], "x", color=col[net], ms=6)
        for s, net in (R.get("release") or {}).get("released", []):          # issue 261: released, an open circle
            x, y = B.site_xy(*s)
            ax.plot([x], [y], "o", mfc="none", mec=col[net], ms=7, mew=1.2)
        for b in B.balls.values():
            x, y = B.xy(b.c, b.r)
            if b.net in col and b.kind == "plane":
                ax.plot([x], [y], "o", color=col[b.net], ms=6)
            elif b.net == getattr(plans[ref].get("_P"), "ground", None):
                ax.plot([x], [y], "o", color="#888888", ms=2.5)
            elif b.kind == "track":
                ax.plot([x], [y], "s", color="#000000", ms=3)
            else:
                ax.plot([x], [y], ".", color="#bbbbbb", ms=2)
        x0, y0, x1, y1 = neck.field_rect(B)
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, color="k", lw=0.8))
        for k, n in enumerate(nets):
            ax.text(x0, y0 - 0.6 - 0.45 * k, n, color=col[n], fontsize=9)
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.set_title("%s: power-layer plan (territories, corridors, sites kept free x, released o)" % ref)
    fig.savefig(path, dpi=110, metadata={"Software": None})
    plt.close(fig)
    return True


def run(board_dir, fan=None, out=None, png=True, quiet=False):
    """-> (exit code, {ref: plan}). Writes fan_plan.toml / .txt (/ .png) into `out` (default: the fan.toml's folder)."""
    P = data.load(board_dir, fan, use_plan=False)
    out = out or os.path.dirname(os.path.abspath(P.fan_path))
    plans = {}
    for ref, B in sorted(P.bgas.items()):
        if not getattr(B, "supplies", None):
            continue
        R = Planner(P, B).run()
        R["_B"], R["_P"] = B, P
        plans[ref] = R
    if not plans:
        raise data.FanError("%s: no [[bga.<ref>.supply]] entry: nothing to plan" % P.fan_path)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "fan_plan.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(toml_text(plans))
    text = report(plans)
    with open(os.path.join(out, "fan_plan.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if png:
        picture(plans, os.path.join(out, "fan_plan.png"))
    bad = [(ref, net) for ref, R in plans.items() for net, C in R["checks"].items()
           if C["ball_least"] is None or C["ball_least"] < next(s["neck"] for s in R["_B"].supplies if s["net"] == net) - 1e-9 or C["outside"]]
    bad += [(ref, s["net"]) for ref, R in plans.items() for s in R["short"]]
    if not quiet:
        sys.stdout.write(text)
        print("wrote %s (.toml, .txt%s)" % (os.path.join(out, "fan_plan").replace("\\", "/"), ", .png" if png else ""))
    return (1 if bad else 0), plans


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    try:
        code, _ = run(argv[0], fan=opt("--fan"), out=opt("--out"), png="--no-png" not in argv)
    except data.FanError as e:
        print("fan.toml: %s" % e)
        return 2
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
