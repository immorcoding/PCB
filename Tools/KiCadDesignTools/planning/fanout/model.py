"""The solver worker of planning.fanout.assign: one integer program per BGA on its lattice, then the paths.

    <python with numpy and scipy> -m Tools.KiCadDesignTools.planning.fanout.model <board dir> --fan F --raw OUT.json
                                  [--time S] [--share never|auto|always] [--capacity] [--bga U2,U3] [--progress FILE]
                                  [--stages DIR [--from STAGE] [--state resumed] [--accept B._x,B._y]]

Started by assign.py through core.heavy.run (one at a time, below-normal priority, four cores); not a command of its
own. It writes the raw result (every ball's via site and layer, the flows per layer) for product.py; with --bga
(issue 291) only the BGAs named are solved and in the raw result (each BGA's solve reads its own data alone).
--stages (issue 310): stages.py saves the state after each stage in DIR; --from starts again from one (assign.py checked it).
--progress (issue 301): progress.py appends its lines to FILE as they happen (not a product; nothing else changes).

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
              vias: v); a via closes its site on the pad layer; a pair leaves on one layer or stays in together;
              issue 160: a pair unit takes two tracks of each strip on its way (below).
  issue 153   the balls of a [[bga.<ref>.plane]] net: h[b] = sum_s a[b, s] <= 1 (its own dog-bone or none); at most
              per_via of them on a via u[s, net], which is there only with one; a tie x between two orthogonal
              neighbours of the net (reach >= 1) takes the pad-layer strip between them (its capacity times 1 - x)
              and keeps vias of other nets off the two sites at its sides (when the tie's width would come too near
              them); feeds f[b <- b'] <= x, <= "b' reached within one step fewer" (h[b'] for the first step), and not
              for a ball with its own dog-bone: h[b] + sum f >= 1 within `reach` steps; a tie only where it feeds;
              each net at least its own_via (issue 267: its vias that carry an assigned dog-bone, each once; a part's
              more via never; data.need_vias). A via-only ball: one site of its own or none (out when it has
              one). A low-priority ball (fan.toml [bga.<ref>.low], or a ball without a net under unconnected = "low"): a signal ball. A soft channel's
              site costs [cost] channel when it holds a via.
  objective   balls out (weight OUT), then, far below it: shared vias, signal vias, the distance of each stub to
              its group's target, the path length (fan.toml [cost]); issue 153: [cost] tied per ball of a [[plane]]
              net without its own dog-bone, [cost] share per ball more than one on such a net's via, [cost] channel
              per soft channel site with a via; issue 160: [cost] split per pair not left as a unit. --capacity:
              balls out only (the survey's count).
  stop        when no further ball can get out (prove = "count": the gap below half a ball) or at the optimum
              (prove = "all"), or at the time limit with the best found.

Supply vias come first: a small model places them alone (which balls can have a via at all); those are then fixed
as "has a via" in the main model, the others are listed. The balls of a [[bga.<ref>.plane]] net take part in that
small model by "has a dog-bone or a tie within reach" (each one 1) and by their net's vias with an assigned dog-bone
up to the number its own_via asks for (each 0.5; issue 267, per net): the balls it reaches must be reached in the main
model too, the others are listed, and each net must have the vias it reached there (min(asked, had): the main model
stays solvable; the product judges the full number, lists the balls without a via of their own and the assignment
exits 1). With [share] mode =
"auto" the second pass with shared vias is run only when there are plane balls of no [[plane]] entry (those nets do
not share by [share]). The main model is solved twice unless --capacity asks for
the count alone: first for the count (balls out only), then with the costs; when the solve with the costs ends with
fewer balls out than the count (its time limit), the counting solve's assignment is the result ("kept": "count").
After the main model the vias and layers are fixed and each
layer's tracks are re-solved as an integral least-cost flow, which is what product.py cuts into one path per ball.
A pair whose two paths then end on two sides gets a flow of its own that leaves by one side (route).

Differential pairs as one unit (issue 160; only for a BGA with pairs, else the model is as before, byte for byte): in
the solve with the costs each pair of board.toml [[pairs.group]] (two signal balls of one line group) may leave as a
unit. Each of its two tracks runs alone at most B.join steps (fan.toml [pairs] join / pitch, at least one) from its
pad (pad layer) or a feed node of its via, along one of the monotone lattice ways (a variable per way, integral,
taking one track of every strip it crosses and closing the sites it passes on the pad layer) to a node where the
other one arrives too (mm[pair, node]); from there the unit is one path of its own pair flow (issue 164: one flow per
pair, unit_key; before, the pairs of a class shared one), an integral flow
whose every unit takes two tracks of each strip (a continuous one would pass a row of one-track strips as two halves).
A strip between two vias that holds one track holds no unit, so the model moves vias off the unit's way by itself.
A pair that leaves otherwise costs [cost] split (the two tracks then leave as before: one layer, one side); a way
whose estimated lone length (pad or via to its first node, then a pitch a step) exceeds [pairs] uncoupled costs half
of it, every lone step its length. The counting solve has no units (they change no count). The paths (route) keep
the units of the assignment far above the low-priority balls and make the other pairs units where that costs less than a
split; the low-priority level (issue 156) keeps the first level's units as hard ones. A pair's flow knows nothing of
the other flows' order (docs/tools.md K110): a layer whose units, laid out (product.embed), cross another track is
solved again with that node kept free of every other track while the pair is a unit (`block`); a unit that turns
back within one cell (no room for a pair's inner and outer track) may not take that strip again (`ban`); only what
is still wrong after that leaves as two tracks. Issue 164 also draws each layer as the geometry step would
(cell_jams): a cell whose bends do not fit costs JAM_COST per track through it beyond one less than it had, and the
layer is solved again (K115). Every pair that is not a unit at the end has its reason from the layer solved once more
with the pair forced to a unit (why_split): "join", "room", "far" (geometric), "ball" (the balls it would cost),
"time"; "layout" would be a defect.

Issue 161, the official boards' ring 1: a ground or supply ball of ring 1 may also take its via on an outward site,
one pitch straight beyond its pad (data.py `outward`, offered inside the rule area only): a site of its own, no site
of the field, so it closes none of ring 1's slots on the pad layer; there a track that leaves by a rim node passes
between the outward vias beside it (strip_cap of two vias one pitch apart, `_outward`), and on the other layers an
outward via closes the lattice point it stands on (the rim node). An outward via and a via site nearer than the
via's copper plus the clearance (or its hole plus the hole to copper) hold one via between them (`B.clash`).
[cost] edge_site (default 300, on without fan.toml) is paid per via on the outermost row of via sites, any net:
above every other cost, far below a ball out, so that row holds a via only where a ball would not get out without
it; the outward site costs nothing. Without an outward site in the data (no rule area room, `outward = false`) the
model is as before but for edge_site.

Low-priority balls (data.py: [bga.<ref>.low], unconnected = "low") are solved in two levels (issue 156; one level with them in the costs did not
converge in 30 minutes on the RK3568 core board): first everything above for the high-priority balls alone, the low-priority balls
being pads and nothing more (the same model and assignment as with unconnected = "skip"); then the main model once
more with every high-priority ball's via site, layer and ties fixed (a ball it left stays left; its path may move in the
strips), counting the low-priority balls alone, no cost (`low_batch`). What the second level cannot place is listed
with the bound it proved; it never goes back to the high-priority balls. In the paths (route) a low-priority ball without a path
costs less than a high-priority ball over all low-priority balls together.

Issue 167, only with the new keys (without them the model is as before, byte for byte):
  [cost] plane_via  the plane nets' ties and vias in one model. A ball of a [[plane]] net with reach may also be tied to
              a diagonal neighbour of its net (data.py B.diag_cands): the tie passes the via site s between the two balls,
              so x_d + v[s] <= 1 and at most one diagonal per site (_diagonals), and it closes s on the pad layer as a via
              does (the flows' terms at s; route: the four strips at s); it feeds like an orthogonal tie (reach). Each
              u[s, net] of such a net costs plane_via: with plane_via above [cost] tied the vias go down to the entry's
              own_via (the floor plan["target"]) and the other balls hang on ties. No piece count in the model; the product
              gives the assignment's pieces, the geometry step's mesh pass joins what it still can. Written as 0 the
              diagonals are offered without a cost per via (K123: that alone moves equal-cost choices).
  [cost] layer  the low-priority level, once its count is proven: the same model with the count fixed (a constraint)
              and an objective of its own, each low-priority via 1 + (the largest layer cost x low-priority balls), each
              low-priority ball on a layer of [cost] layer that cost: the fewest vias first, then the fewest on costly layers.
              At the time limit (or without a proven count) the counted assignment stays; `least` in the result says
              which and the before / after numbers. Issue 241 (issue 259: always): a solution found by the time
              limit is used once _least_check (the low-priority count with every low-priority ball and moved plane via
              pinned there) has the same number out, and no later call is skipped after a time limit; every call's record (status, the objective of the count solution and of
              the one kept, _least_value) goes to the result's low "least_log". [solve] least_nodes: HiGHS's node
              limit for this solve (benchmarks).

Issue 169, only with the new keys:
  [cost] tie_gain  a tie (orthogonal, and diagonal with plane_via) need not feed a ball (`_policy(free=True)`, in the
              main model and the low-priority level, not in the placing model) and each earns tie_gain: the ties are
              as many as the strips and sites the signals leave, and the solver leaves them where it costs nothing.
  [cost] ring  the low-priority second solve weighs each low-priority via by its ring (ring k: ring[k - 1], else 1).

Issue 76, only with a [[bga.<ref>.cap]] entry (without one the model is as before, byte for byte): the back-side
capacitors are decided with the supply and ground vias, the signals after them. caps.py gives each type of capacitor
its candidate positions (pure geometry: the vias it joins, the via sites it closes for other nets, the lattice edges of
its layer it closes, the squares of a quarter-pitch grid its courtyard and stubs cover, its cost). `place` takes them
in (_place_caps): c[k] <= a dog-bone of its rail at its rail site (of a guarded ball with `balls`) and of ground at its
ground site, c[k] + a via of a net its closed sites do not allow <= 1, each type at most its parts, each square at most
one candidate, each via at most [caps] per_via pads; the capacitors earn [cost] cap less their cost, below everything
the placing model had (scaled so that one supply via outweighs them all). The chosen ones are fixed in the main model
and the paths (cap_fix: their vias there, the closed sites closed, the edges closed on the capacitors' layer; the other
layers as before) and in the low-priority level. Back (_caps): the count without capacitors once; while the count
with them has fewer balls out, the capacitors within two pitches of a ball that no longer gets out are banned with
every candidate whose courtyard overlaps theirs, and both are solved again ([caps] rounds); still short, the capacitor
nearest such a ball is taken away (one by one, the count again each time). cap_result gives every part its place or
its reason (site, via, room, ball, time).

Issue 178, only with a [[bga.<ref>.track]] wide = "unit" entry (without one the model is as before, byte for byte): the
small supplies run wide where the official boards run them, in the rows with room. Each such ball's track is a unit of
an integral flow of its class and room (wide_key: ("wide", class, k), k = data.py's ceil((width + space) / (track +
clearance))) that takes k tracks of every strip it crosses, as a pair unit takes 2: a strip between two vias that holds
one narrow track holds no wide one, and the model moves the vias off its way by itself. zt[ball, site, layer] <= z: the
ball leaves there narrow instead (one track of its class's flow) at [cost] thin (`_wide`). The counting solve has no zt
(every such track narrow: the width changes no count); the low-priority level keeps each high-priority ball wide or narrow as
the first level left it. An entry's layers may name a power layer (board.toml role "power"): B.layers holds it, the
other balls' layers do not, so only these nets' flows are built there. join = true (data.py join_cands): jn[lead,
joiner, site, site, layer] (integral, <= both z, one join per ball): the joiner's track goes to the lead's via (the two
vias one pitch apart, straight; the strip between them filled, its capacity times jn taken) and its unit leaves with
the lead's (its source less jn). The paths (route) take the assignment's joins as they are (their strips closed, the
joiner without a path), keep its wide tracks above every low-priority ball (a kept pair unit's price) and make the others
wide where that costs less than [cost] thin; each narrow one has its reason from its layer solved once more with it
forced wide (why_thin): "room", "ball" (the balls it would cost, low-priority balls too), "time", "cost".

Issue 186, only with its keys (without them the model is as issue 76 had it, byte for byte): [caps] angles per package
and [cost] cap_diag (caps.py), [caps] prune (caps.py, how many candidates are kept), [solve] cap_time (the placing
model's seconds), a [[cap]] entry's signal = true (caps.py offers the via sites of its net's signal balls; `_place_caps`
asks no dog-bone there; cap_fix's "signal" makes that ball leave by that site or be left: `_fix_caps`), and (issue 186) the placing model's
count first and its bound (`_place_count`), each type with parts left over placed alone (`_alone`) and every part not
placed with its blockers (`_blockers`). The back-off (second round, `_caps_path`, "local"): one lost ball a round (the high-priority count first, then the low-priority level on it: `_low_count`),
its culprit by taking placed parts away one at a time, then in pairs (`_culprit`), only that candidate banned and the
placing model solved again with one count, the parts near the ball free to move, the others held (issue 259: issue 76's
one objective and its "overlap" back-off, and the "path" back-off with the whole placing model each round, went); balls pinned to the capacitors' layer keep their exit from the
start (`_pinned_exits`); the product's rounds name the ball, the culprit, the candidate banned and the parts placed after.

Issue 196, only with a channel of mode = "one_side" (without one the model is as before, byte for byte): each such
channel has a 0/1 variable that picks the side; on one side every site's vias of other nets sum to at most it, on the
other to at most one less it (`_one_side`: the net's own vias at a site are left out of that sum). In the placing
model and in the main model (and so in the low-priority level, which is the main model with the high-priority balls fixed).
After the counting solve (with capacitors: after their back-off) the main model is solved once more (`assign(...,
small=...)`): every high-priority ball as there, at least as many out as the count had; the small supplies' tracks (the [[track]]
entries with width) in flows of their own on their layers, per class and class width an integral thin flow and one at
that width: a track starts thin or at its width at a lattice point beside its via, a thin one turns to its width at any
point inside (conv), and the one at its width passes only strips with no more vias at their sides than that width
leaves room for (data.max_vias: at 0.65 mm one via for 0.2 - 0.33, none for 0.4; `_small_layer`). Each lattice point of a
layer is a small supply's alone (one) or the others' (any number): a small supply's track and another never cross and
its strips are its own. Joins: join = "ball", two neighbours on one via at a common corner (jb, zj: two balls out by one
track); "via", the joiner's track to the lead's via (sjn, its strip filled). The objective is the small supplies' alone
(SMALL_W, lexicographic in effect): tracks thin at the field's edge, then the thin length, then their length. What it
gives (small_fix: via site, layer, path, where it turns to its width, joins) is fixed (B._small) for the solve with the
costs, the low-priority levels and the paths: their via sites and layers pinned, their lattice points and join strips
closed to every other track, no other via beside their class width where it would leave no room; the paths take the
small supplies' paths as flows of their own (small_name). The solve with the costs short of the count: the small level's
own assignment is kept ("kept": "small"). With low-priority balls left, their count is solved once more with the small
supplies' points open (`_small_blockers`): those that get out only so are listed with the small supplies whose paths
pass within one step of their via's corners.
[solve] small_first = "after_count" (issue 188, second round; the low-priority balls count like the
high-priority balls): after the high-priority balls' count, the high-priority balls and the low-priority balls are counted together, nothing fixed, the
high-priority balls' own count held (`floor`): N. The small level then has the low-priority balls in it too, free to move, each out
worth SMALL_LOW (above every small-supply term; a hard row "at least N" gave HiGHS no solution in 300 s, K207); the
solve with the costs holds them where the small level put them (`hold`: their room is kept), and their own level
decides them again; its layer solve ([cost] layer) runs at its time limit too (C). Without a small-level solution the
solve with the costs runs as before (no low-priority balls in it) and the small supplies are routed like other tracks.
Issue 202, [cost] lane_site (> 0, only with small_first = "must"): in the must level each via site that some must
track's class width needs free (a strip with room for no via: both its sides; with room for one: one of two that could
hold a via) has one 0/1 over all layers (_lane_z; a via there excludes it), weighed lane_site times the number of other
balls with that site among their candidates (lane_weights: high-priority balls, low-priority balls, supply and ground balls; at least
1), so that two must tracks on two layers over one row of sites pay for it once. Objective (LANE_W): tracks thin at the
field's edge, then the thin length, then the sites, then the length; the record's "lane" (sites held, cost, per must
track its layer, side and sites). 0: as before.
Issue 206, [bga.<ref>] empty_sites: an empty ball position (c, r, 0) is a via site of the plane and via-only balls
straight beside it (data); a via there closes its lattice point on the other layers (_outward), stands as a pad beside
the pad-layer strips round it (top_cap), and the straight dog-bone to it fills the pad-layer strip between the two
positions (data.empty_cross). The small level's strip that leaves no via at its sides (m 0) may keep only the side
beside two empty positions free (data.ext_side), the other side's via then stands 1.5 pitches from them; with a via
there the empty positions' strip takes nothing else; the later solves with the must tracks fixed keep the same.
Issue 226, [bga.<ref>] corridor_sites (default true; data.find_corridors): a corridor's centre sites are empty_sites
(above) and its midpoint sites (c, r, 1) / (c, r, 2) are via sites of their four diagonal neighbours; a midpoint's via
closes the strip it stands in on both graphs (_outward, route's cap) and stands at the flank of the strips beside it
(flank_vias: its stand-ins clash with the flank site, so the side holds at most one), its dog-bone fills the
pad-layer strip it crosses and closes the site node it passes (data.bone_fx; also a signal's bone to a line site);
a class pair's two vias may be two line sites of one kind one pitch apart (data.pair_adjacent). The room each
corridor position loses (data.corridor_room through room_terms: a 0/1 per row of the position, n / line / s, and per
pair of rows the loss table needs) costs [cost] corridor per track and layer (_corridor_cost) in the main model, the
placing model's cost with the capacitors and (PH_ROOM_W) the low-priority count. A midpoint on a lane's lattice point
or beside a site a lane keeps free takes no via (lane_mids).
Issue 228: a `late` low-priority pair is strict like the others (a unit or not at all); a late pair's track from a via on an
empty position's centre may run one step more alone (data.pair_steps) and no track alone passes another centre via's
lattice point (_pair_units `centres`). The placing model's supply step is solved again without HiGHS's presolve when
that says infeasible (K285); its neighbourhoods widen once when stuck (LNS_WIDE); the "local" back-off's budget counts
from the end of the first placing model; a least solve that ended at its time limit unkept is not repeated in the cells
rounds. PCB_FANOUT_DUMP (a folder; debugging only) pickles the BGA before the first placing model and before the paths.
Issue 243 (issue 259: the only way; [solve] levels / level1 are refused): the high-priority balls in two levels before
the low-priority one. Level 1 (`_level_one`): `_high` without parts, lanes or small level (the power vias in it, mandatory
as there); of its signal balls (not data.power_level's) the pairs and must signals are laid and frozen (issue 299,
B._frozen), the others' via sites and layers become B._fix1. Level 2: `_high` as before (lanes, placing model, parts and
back-off, counts, costs) with both standing: a ball of B._fix1 keeps its layer and takes any of its own sites (round 2's
"site"; "pin", its site held too, went with issue 259) (`place` and the guard: one site of its own; `assign`: LEVEL1_MOVE
per ball on another site in the solves with the costs, cost_bound counts it). B._fix1 is cleared before level 3, which
holds every high-priority ball by `fixed`. The product's `levels` per level: balls, out, seconds, solves (SOLVES), those
at their limit, the largest model.
Issue 299, what is frozen after level 1: what cannot trade places with another track (`lockable`). Two single tracks that
cross in a plan trade tails behind the crossing (product.embed); a pair's two tracks and a must signal's k cannot. Level
1's second solve (`assign`'s `lock`, after its count) leaves out what the supplies' ties and shares cost; `_freeze` lays level 1 as the product will and
keeps their sites, layers and points. Every later model that has flows (`assign`, the paths step's `_route_layer`) has
their tracks as one more flow key per layer whose variables are constants (`_flows`, FZ_KEY), so each row built from flows
holds them by itself; what no row holds has one of its own: no other track changes sides of one (`_sides`), none on a
frozen pair's lone way (`_keep_out`), no via more beside their bends ("bend"). The placing model has no flows and holds
them as obstacles (`_frozen_rows`), the parts' candidates are made round them (`frozen_hit`), the lanes and the windows
leave them alone. The other signals' tracks of level 1 (B._laid) are obstacles too for the lanes and the first placing model
with the parts (`_round_laid`): it cannot see that a via takes a pad-layer ball's only way. The parts it leaves short get a
second one with the signals in their candidates' way released (`_released`). No count holds them: they move as soon as
one needs it. `check_held` tests, before each solve, what a model takes over from the solves before it against the
model's own rows; a finding, or a model without a solution, where a result is handed on stops the step (`_handed`).
"""
import copy
import collections, contextlib, hashlib, itertools, json, math, os, re, sys, time, types, warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from Tools.KiCadDesignTools.planning.fanout import caps, data, lanes, product, progress, stages

INF = float("inf")
SOLVES = []           # issue 243: every solve of this process ({"vars", "cons", "seconds", "status"}), for the levels' record


# issue 245: the virtual clock ([solve] limit = "nodes": the nominal seconds of every solve so far), the solves the time
# safety stopped and FANOUT_SOLVE_DUMP's counter live in data: the worker runs this module as __main__ and window.py
# imports it again, two module objects that must share them
_VT, SAFETY_HITS, SOLVE_DUMPS = data.VCLOCK, data.SAFETY_HITS, data.SOLVE_DUMPS


def nodes_mode(P):
    """Issue 245: [solve] limit = "nodes" (every solve stops on a node limit, every budget counts nominal seconds)."""
    return P is not None and (getattr(P, "solve", None) or {}).get("limit") == "nodes"


def now(P):
    """Issue 245: what a loop's time budget reads. [solve] limit absent / "seconds": the wall clock (as before);
    "nodes": the virtual clock, advanced by each solve's nominal seconds (Lp._charge), the same on every run."""
    return _VT[0] if nodes_mode(P) else time.time()


def _trace(text):
    if os.environ.get("FANOUT_TRACE"):                       # trials only: on stderr
        print(text, file=sys.stderr, flush=True)


class Lp:
    def __init__(self, P=None, cls="other"):
        self.lb, self.ub, self.integ, self.obj = [], [], [], []
        self.rows, self.cols, self.vals, self.lo, self.hi = [], [], [], [], []
        self.P, self.cls = P, data.CLS_PREFIX[0] + cls       # issue 245: the solve class (data.NODE_RATE; "l1." in level 1)
        self.tag, self.tags = ("", None), []                 # issue 299: per row (its group, where), for check_held

    def group(self, what, at=None):
        """Issue 299: the rows from here on belong to the group `what`, at the site or (layer, strip) `at`."""
        self.tag = (what, at)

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
        self.lo.append(lo), self.hi.append(hi), self.tags.append(self.tag)

    def solve(self, limit, seed, threads, abs_gap, hard=None, presolve=True, step=None):
        """Issue 229: with `lazy` (a callable x -> [rows]: the clashes of the solution as rows "at most one") the rows
        are added and the model solved again until the solution has none, LAZY_ROUNDS times at most; what is left then
        is taken out by `lazy_fix` (x -> x). The rounds, rows and seconds add up in self.lazy_stats.
        step (issue 245): the solve class is self.cls, ".step" added when given."""
        lazy = getattr(self, "lazy", None)
        x, info = self._solve1(limit, seed, threads, abs_gap, hard, presolve, step)
        if lazy is None or x is None:
            return x, info
        st = self.__dict__.setdefault("lazy_stats", {"calls": 0, "rounds": 0, "rows": 0, "seconds": 0.0, "fixed": 0, "max_rounds": 0})
        st["calls"] += 1
        n_ = 0
        t_end = now(self.P) + LAZY_FACTOR * float(limit)    # all the rounds of one solve within this (245: nominal)
        repair = getattr(self, "lazy_hold", None) is not None and step in REPAIR_STEPS      # issue 309
        while n_ < getattr(self, "lazy_rounds", LAZY_ROUNDS):    # (issue 232: [caps] rounds_max)
            rows = lazy(x)
            if not rows:
                break
            for terms in rows:                               # a list of terms ("at most one") or (terms, hi) (issue 232)
                if isinstance(terms, tuple):
                    self.con(terms[0], -INF, terms[1])
                else:
                    self.con(terms, -INF, 1.0)
            st["rows"] += len(rows)
            n_ += 1
            if repair:
                got = self._repair(x, info, seed, threads, abs_gap)
                if got is not None:
                    x, info = got
                    break
            left = t_end - now(self.P)
            if getattr(self, "engine", None) is not None:    # issue 252: highspy's rounds start from the last point less
                from Tools.KiCadDesignTools.planning.fanout import highs    # its clashes, a share of its nodes each
                fix_ = getattr(self, "lazy_fix", None)
                if n_ > highs.RESOLVE_ROUNDS:
                    break
                self._start = fix_(np.array(x, float))[0] if fix_ is not None else None
                left = float(limit)
            if left < 2.0:
                _trace("clock lazy: %.1f s left of %.0f, round %d" % (left, LAZY_FACTOR * float(limit), n_))
                break
            x2, i2 = self._solve1(min(float(limit), left), seed, threads, abs_gap, hard, presolve, step)
            st["seconds"] = round(st["seconds"] + i2["seconds"], 1)
            if x2 is None:
                break
            x, info = x2, i2
        st["rounds"] += n_
        st["max_rounds"] = max(st["max_rounds"], n_)
        fix = getattr(self, "lazy_fix", None)
        if fix is not None and lazy(x):
            x, k = fix(x)
            st["fixed"] += k
            if k and "objective" in info:
                info = dict(info, objective=-float(np.dot(self.obj, x)))
        return x, info

    def _repair(self, x, info, seed, threads, abs_gap):
        """Issue 309: a solution step 2 refuses (its rows are in the model) repaired round the refused sets before the
        whole model is solved again: everything as in it but the parts within REPAIR_MM of them, each distance in turn,
        the vias and lanes free; no worse than it was (one part more asked: that row is the model's), settled again, a
        set refused anew repaired the same way, at most REPAIR_SOLVES solves. -> (x, info with the whole model's status
        and bound), or None. self.repairs: tried, ok, solves, seconds."""
        st = self.__dict__.setdefault("repairs", {"tried": 0, "ok": 0, "solves": 0, "seconds": 0.0})
        st["tried"] += 1
        worth = lambda x_: float(np.dot(self.obj, x_))
        was, cur, i, t0 = worth(x), x, 0, time.time()
        keep = {k: getattr(self, k, None) for k in ("last_bound", "last_nodes", "engine")}
        self.engine, out, n_ = None, None, 0
        for _ in range(REPAIR_SOLVES):
            n_ += 1
            pins = self.lazy_hold(cur, REPAIR_MM[i])
            old = {v: (self.lb[v], self.ub[v]) for v in pins}
            for v, (lb, ub) in pins.items():
                self.lb[v], self.ub[v] = lb, ub
            try:
                x2, _i = self._solve1(REPAIR_TIME, seed, threads, abs_gap, True, True, "repair")
            finally:
                for v, (lb, ub) in old.items():
                    self.lb[v], self.ub[v] = lb, ub
            st["solves"] += 1
            if x2 is None or worth(x2) > was + 1e-6:
                i += 1
                if i == len(REPAIR_MM):
                    break
                continue
            rows = self.lazy(x2)
            if not rows:
                out = x2
                st["ok"] += 1
                break
            for terms, hi in rows:
                self.con(terms, -INF, hi)
            cur = x2
        for k, v in keep.items():
            setattr(self, k, v)
        st["seconds"] = round(st["seconds"] + time.time() - t0, 1)
        _say("the refused solution %s (%d solves, %.0f s)" % ("repaired nearby" if out is not None else
                                                               "not repaired nearby: the whole question again", n_, time.time() - t0))
        return None if out is None else (out, dict(info, objective=-worth(out), seconds=round(info["seconds"] + time.time() - t0, 1)))

    def _solve1(self, limit, seed, threads, abs_gap, hard=None, presolve=True, step=None):
        """hard (issue 186): in a child process killed at the limit plus HARD_GRACE: HiGHS does not hold its time
        limit in the presolve of a large model (K172). Default: every solve whose limit is HARD_MIN or more (the
        same solve, only stopped from outside when it overruns). presolve (issue 228): False turns HiGHS's presolve
        off (K285: it called a feasible placing model infeasible).
        Issue 245, [solve] limit = "nodes": the solve stops on HiGHS's node limit, its class's rate (data.node_rate,
        nodes per second of the limit) times `limit`; the time limit is data.NODE_SAFETY times `limit` (at least
        data.NODE_SAFETY_MIN), a safety only
        (a solve stopped by it is listed: then the run may not repeat). Its nominal seconds advance the virtual clock
        (now(), _charge)."""
        if hard is None:
            hard = float(limit) >= HARD_MIN
        same = None
        cls = self.cls + ("." + step if step else "")
        nodes = nodes_mode(self.P)
        secs, nl = float(limit), getattr(self, "node_limit", None)
        if nodes:
            rate = data.node_rate(self.P, cls)
            if not nl:                                       # ([solve] least_nodes, benchmarks, stays as it was)
                nl = max(1, int(round(rate * float(limit)))) if rate > 0 else 0
            secs = max(data.NODE_SAFETY * float(limit), data.NODE_SAFETY_MIN)
        n, m = len(self.lb), len(self.lo)
        a = coo_matrix((self.vals, (self.rows, self.cols)), shape=(m, n)).tocsr()
        t = time.time()
        args = (np.array(self.obj), a, np.array(self.lo), np.array(self.hi), np.array(self.integ), np.array(self.lb), np.array(self.ub),
                {"time_limit": secs, "disp": False, "mip_rel_gap": float(getattr(self, "rel_gap", None) or 0.0),   # 241
                 "mip_abs_gap": float(abs_gap),
                 "random_seed": int(seed), "threads": int(threads), **({} if presolve else {"presolve": False}),
                 **({"node_limit": int(nl)} if nl else {})})     # issue 241, 245
        eng = getattr(self, "engine", None)                  # issue 252: [solve] engine = "highspy" (this solve only)
        if eng is not None:
            from Tools.KiCadDesignTools.planning.fanout import highs
            nl = int(self.P.solve.get("engine_nodes") or highs.HIGHSPY_NODES)
            start, self._start = getattr(self, "_start", None), None
            share = 1.0 if start is None else highs.RESOLVE_SHARE      # a lazy round from its last point: a share
            nl = max(1, int(round(nl * share)))
            secs = highs.HIGHSPY_SAFETY
            args[-1].update(time_limit=secs, node_limit=nl)
            res = _Res(*highs.run(*args[:-1], args[-1], nl, start))
            limit = highs.HIGHSPY_SECONDS * share            # (its nominal seconds)
        elif nodes and nl == 0:                              # issue 245: a class with rate 0 is not solved (HiGHS's
            res = _Res(None, None, None, 1, "node limit 0 (not solved)", 0)     # own answer to node_limit 0)
        else:
            key = self._same_key(args)                       # issue 311: the very same solve again: its answer
            same, res = data.SAME_SOLVES.get(key, (None, None))
            if res is None:
                res = _milp_hard(args, secs) if hard else _Res(*_milp(*args))
                self._same_keep(key, res)
            res = res.copy()
        info = {"vars": n, "cons": m, "seconds": round(time.time() - t, 1), "status": int(res.status),
                "message": str(res.message).split("(")[0].strip()}
        if res.x is not None:
            info["objective"] = float(-res.fun)
            if getattr(res, "mip_dual_bound", None) is not None:
                info["bound"] = float(-res.mip_dual_bound)
        db = getattr(res, "mip_dual_bound", None)            # issue 186: the bound also when nothing was found
        self.last_bound = float(-db) if db is not None and np.isfinite(db) else None
        self.last_nodes = res.nodes                          # issue 245 (not in info: the products stay as they were)
        by = _limit_by(res)
        if nodes:
            _VT[0] += self._charge(cls, float(limit), nl, res.nodes, by)
            if by == "time":                                 # the safety stopped it: this run may not repeat
                SAFETY_HITS.append({"class": cls, "limit": round(float(limit), 1), "seconds": info["seconds"], "nodes": res.nodes})
        SOLVES.append({"vars": n, "cons": m, "seconds": info["seconds"], "status": info["status"]})    # issue 243
        progress.solve(cls, limit, info, res.nodes, by, nodes, _VT[0] if nodes else None, same)     # issue 301: the progress file
        if os.environ.get("FANOUT_TRACE"):                    # issue 186: each solve on stderr (trials only)
            print("solve %s limit %.0f: %s" % ({k: info[k] for k in ("vars", "cons", "seconds", "status")}, limit,
                                                dict({k: info.get(k) for k in ("objective", "bound")}, nodes=res.nodes, cls=cls, by=by,
                                                     **({"node_limit": nl, "vt": round(_VT[0], 1)} if nodes else {}),
                                                     **({"same": same} if same else {}))),      # issue 311: not solved again
                  file=sys.stderr, flush=True)
        dd = os.environ.get("FANOUT_SOLVE_DUMP")              # issue 245, a debugging aid: the models that stopped at a
        dc = os.environ.get("FANOUT_SOLVE_DUMP_CLASS")        # limit (and every solve of that class), pickled for replays
        if dd and (info["status"] == 1 or (dc and cls.startswith(dc))):
            import pickle
            os.makedirs(dd, exist_ok=True)
            SOLVE_DUMPS[0] += 1
            try:
                with open(os.path.join(dd, "solve_%03d.pkl" % SOLVE_DUMPS[0]), "wb") as f:
                    pickle.dump({"args": args, "limit": float(limit), "cls": cls, "hard": hard, "info": info, "nodes": res.nodes,
                                 "same": same, "x": res.x, "labels": getattr(self, "dump_labels", None)}, f)
            except Exception as e:                           # never stops the solve
                _trace("solve dump: %s" % e)
        return res.x, info

    @staticmethod
    def _same_key(args):
        """Issue 311: the digest of everything the solver is given (objective, matrix, bounds, integrality, options with
        their limits): two solves with the same digest have the same answer."""
        h = hashlib.sha256()
        a = args[1]
        for v in (args[0], a.data, a.indices, a.indptr, *args[2:-1]):
            v = np.ascontiguousarray(v)
            h.update(("%s %s;" % (v.dtype.str, v.shape)).encode())
            h.update(v.tobytes())
        h.update(repr(sorted(args[-1].items())).encode())
        return h.hexdigest()

    @staticmethod
    def _same_keep(key, res):
        """Issue 311: only what is proven (optimal or infeasible) is kept. A solve its limit stopped is made again: on
        the seconds it may get further; at a node limit it would not, but is left out as well (K379). The number is the
        solve's in the progress file (progress.STATE counts for both module objects of this file, SOLVES for one).
        Past data.SAME_BYTES the oldest go; the last one kept stays whatever its size."""
        if int(res.status) not in (0, 2):
            return
        S = data.SAME_SOLVES
        S[key] = (progress.STATE["solves"] + 1, res)
        while len(S) > 1 and sum(r.x.nbytes for _, r in S.values() if r.x is not None) > data.SAME_BYTES:
            del S[next(iter(S))]

    def _charge(self, cls, limit, nl, nodes, by):
        """Issue 245: a solve's nominal seconds on the virtual clock: its limit when it stopped at a limit (or was not
        solved: rate 0), else what such a solve of its class took on the RK3568 copy (data.node_secs: HiGHS counts no
        nodes in the presolve and the root, where most of them end) or its share of the limit by nodes, the more of the
        two, at most its limit."""
        if by is not None or not nl:
            return limit
        return min(limit, max(data.node_secs(cls), limit * float(nodes or 0) / float(nl)))


def check_held(M, B, named):
    """Issue 299: does the model hold together with what it takes over from the solves before it (every variable they
    fixed: level 1's frozen balls and tracks, the balls the placing model placed, the parts' vias, a level's balls held
    for the next)? Bounds are propagated through the rows until nothing moves; a row that cannot hold any more is a
    finding: the two models do not hold the same rows. A proof when it finds one; what only a solve can show stays to the
    solve (status 2, _handed), and what CHECK_VISITS visits per row do not show (said in the log). named: {kind: [{key:
    var}]}, the variables with a ball or a net, for the text.
    -> None, or the text: each finding's row group, where, its two numbers, the held balls behind it."""
    lb, ub, n = [float(x) for x in M.lb], [float(x) for x in M.ub], len(M.lo)
    rows, cols = [[] for _ in range(n)], [[] for _ in lb]
    for r, c, k in zip(M.rows, M.cols, M.vals):
        rows[r].append((c, k))
        cols[c].append(r)
    held = [a == b for a, b in zip(lb, ub)]
    why, bad, queue, waits = {}, [], collections.deque(range(n)), [True] * n
    left = CHECK_VISITS * max(n, 1000)
    while queue and len(bad) < CLASH_MAX:
        if left <= 0 and not bad:                            # (bounds that creep: the solve decides)
            _say("hand-over check stopped after %d row visits (%d rows): nothing found so far" % (CHECK_VISITS * max(n, 1000), n))
            return None
        left -= 1
        r = queue.popleft()
        waits[r] = False
        lo, hi = M.lo[r], M.hi[r]
        least = sum(k * (lb[v] if k > 0 else ub[v]) for v, k in rows[r])
        most = sum(k * (ub[v] if k > 0 else lb[v]) for v, k in rows[r])
        if least > hi + 1e-6 or most < lo - 1e-6:
            bad.append((r, least, most))
            continue
        if most <= hi and least >= lo:
            continue
        for v, k in rows[r]:
            l, u = lb[v], ub[v]
            if l == u:
                continue
            top = (hi - least) / k + (l if k > 0 else u) if hi < INF and least > -INF else None      # k x at most hi less the others
            low = (lo - most) / k + (u if k > 0 else l) if lo > -INF and most < INF else None
            up = min([u] + [x for x, ok in ((top, k > 0), (low, k < 0)) if x is not None and ok])
            dn = max([l] + [x for x, ok in ((top, k < 0), (low, k > 0)) if x is not None and ok])
            if M.integ[v]:
                up, dn = (math.floor(up + 1e-6) if up < INF else up), (math.ceil(dn - 1e-6) if dn > -INF else dn)
            if up < dn - 1e-6:                               # (an integer between two of its values)
                bad.append((r, least, most))
                break
            if up < u - 1e-6 or dn > l + 1e-6:
                lb[v], ub[v] = min(dn, up), up
                why[v] = r
                for r2 in cols[v]:
                    if not waits[r2]:
                        waits[r2] = True
                        queue.append(r2)
                if u == INF or l == -INF:                    # (no difference of infinities)
                    least = sum(k_ * (lb[v_] if k_ > 0 else ub[v_]) for v_, k_ in rows[r])
                    most = sum(k_ * (ub[v_] if k_ > 0 else lb[v_]) for v_, k_ in rows[r])
                else:
                    least += (k * (lb[v] - l) if k > 0 else k * (ub[v] - u))
                    most += (k * (ub[v] - u) if k > 0 else k * (lb[v] - l))
    CHECK_MOST[0] = max(CHECK_MOST[0], (CHECK_VISITS * max(n, 1000) - left) / max(n, 1000))
    if not bad:
        return None
    name = {}
    for kind, ds in named.items():
        for d in ds:
            for key, var in d.items():
                if isinstance(var, int):
                    name.setdefault(var, (kind, key))

    def said(var):
        kind, key = name[var]
        if kind == "tie":
            return "a tie across %s" % (list(map(list, key)) if key[0] != "d" else [key[2], key[3]])
        if kind == "net":
            return "a via of %s at %s" % (key[1], list(key[0]))
        n_ = key[0] if isinstance(key, tuple) else key
        return "%s (%s)%s%s" % (n_, B.balls[n_].net, " at %s" % list(key[1]) if isinstance(key, tuple) else " on the pad layer",
                                " on %s" % key[2] if isinstance(key, tuple) and len(key) > 2 else "")
    out = []
    for r, least, most in bad:
        balls, seen, step = [], {r}, [r]
        while step and len(balls) < CLASH_BALLS:             # the held variables behind it, the nearest first
            nxt = []
            for r_ in step:
                for v, _ in rows[r_]:
                    if held[v] and M.lb[v] > 0 and v in name and said(v) not in balls:
                        balls.append(said(v))
                    if v in why and why[v] not in seen:
                        seen.add(why[v])
                        nxt.append(why[v])
            step = nxt
        what, at = M.tags[r]
        cf = getattr(B, "cap_fix", None) or {}
        if isinstance(at, tuple) and at[0] == cf.get("layer") and at[1] in cf.get("over", {}):
            balls.append("part %s over it" % cf["over"][at[1]])
        fz_ = ((getattr(B, "_frozen", None) or {}).get("who") or {}).get(at[0], {}).get(at[1]) if isinstance(at, tuple) and len(at) == 2 and at[1] else None
        if fz_:
            balls.append("the frozen track%s of %s" % ("s" if len(fz_) > 1 else "", ", ".join("%s (%s)" % (n_, B.balls[n_].net) for n_ in fz_)))
        out.append("%s%s: %s; held: %s" % (what, " at %s" % (list(at) if isinstance(at, tuple) else at) if at is not None else "",
                                          "at least %g, at most %g allowed" % (least, M.hi[r]) if least > M.hi[r] + 1e-6 else
                                          "at most %g, at least %g wanted" % (most, M.lo[r]) if most < M.lo[r] - 1e-6 else
                                          "%g to %g, no whole number that fits %g to %g" % (least, most, M.lo[r], M.hi[r]), "; ".join(balls) or "no ball of its own"))
    return " | ".join(out)


CHECKS = []           # issue 299: the seconds of each check_held of this BGA's main models (_solve_bga's log line)
CHECK_VISITS = 40     # issue 299: check_held's row visits at most, times the model's rows (at least 1000 of them)
CHECK_MOST = [0.0]    # ... and the most this BGA's checks needed (_solve_bga's log line)
CLASH_MAX = 3         # issue 299: the findings check_held names at most
CLASH_BALLS = 6       # ... and the held balls per finding


def _handed(B, clash, info, what):
    """Issue 299: a result handed on to the model `what`: a finding of check_held, or the solver's proof that the model has
    no solution (status 2), stops the assign step: a fault of the tool (or parts that cannot stand together), which no
    longer time limit mends."""
    if clash is None and (info or {}).get("status") != 2:
        return
    clash = clash or (info or {}).get("clash")
    raise data.FanError("%s: %s cannot hold what the solves before it decided%s" % (
        B.ref, what, ": " + clash if clash else ": infeasible says the solver (no single row shows it%s)" % (
            "; without presolve: %s" % info["again"] if (info or {}).get("again") else "")))


def _second(got, again, what):
    """Issue 299: before a "no solution" stops the step: HiGHS's presolve has called a feasible model infeasible (K285), so
    a status 2 that check_held cannot explain is asked once more without presolve. got: (result or None, info); again():
    the same solve with presolve off -> the same. -> got, or the solution the second solve found (said in the log)."""
    raw, info = got
    if raw is not None or (info or {}).get("status") != 2 or info.get("clash"):
        return got
    _say("%s: infeasible says the solver, no single row shows it: once more without presolve" % what)
    raw2, info2 = again()
    if raw2 is None:
        _say("%s: without presolve no solution either (%s)" % (what, (info2 or {}).get("message")))
        return None, dict(info, again=(info2 or {}).get("message") or "no solution")
    _say("%s: solved without presolve in %s s: the presolve's \"infeasible\" was wrong (K285), this solution is used" % (
        what, (info2 or {}).get("seconds")))
    return raw2, dict(info2, presolve="off")


class _Res:
    """milp's result as Lp.solve reads it (issue 245: and its node count)."""
    def __init__(self, x, fun, dual, status, message, nodes=None):
        self.x, self.fun, self.mip_dual_bound, self.status, self.message = x, fun, dual, status, message
        self.nodes = nodes

    def copy(self):
        """Issue 311: with a solution of its own (the callers may write into it)."""
        return _Res(None if self.x is None else np.array(self.x), self.fun, self.mip_dual_bound, self.status, self.message, self.nodes)


def _limit_by(res):
    """Issue 245: which limit stopped a solve: "nodes" (HiGHS 1.2 calls its node limit an iteration limit), "time"
    (its time limit, or killed past it), None (it ended before either)."""
    if int(res.status) != 1:
        return None
    msg = str(res.message).lower()
    return "nodes" if ("iteration" in msg or "node" in msg) else "time"




def _milp(obj, a, lo, hi, integ, lb, ub, options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)              # "options passed to HiGHS verbatim"
        res = milp(obj, constraints=LinearConstraint(a, lo, hi), integrality=integ, bounds=Bounds(lb, ub), options=options)
    nodes = getattr(res, "mip_node_count", None)
    return res.x, res.fun, getattr(res, "mip_dual_bound", None), res.status, str(res.message), None if nodes is None else int(nodes)


def _milp_child(args, q):
    q.put(_milp(*args))


LAZY_ROUNDS = 12        # issue 229: solves again with the clashes found added, at most, per solve
REPAIR_STEPS = ("one_more", "count", "lns", "warm", "packed", "quick")      # issue 309 (Lp._repair): the solves that ask for parts
REPAIR_MM = (1.0, 2.0, 3.0)   # ... the parts within so many mm of a refused set are freed, each distance in turn
REPAIR_SOLVES = 8       # ... solves of one repair at most
REPAIR_TIME = 20.0      # ... seconds of each
LAZY_FACTOR = 2.0       # issue 229: ... all of them within this many times the solve's own limit
VNEED_GAIN = 0.5        # issue 228: a ball that must leave by a via (_pad_crossers) out is worth this part of a ball more:
                        # it wins a tie with another ball for a site, never two balls
PH_ROOM_W = 1.0e4       # issue 226: one low-priority ball out in the low-priority count when it weighs the corridors' room
HARD_GRACE = 15.0       # issue 186: seconds past a solve's limit before the child is killed
RETRY = 4.0             # issue 228 (round 4 follow-up): a solve the later steps depend on that found nothing (or stopped
                        # at its limit short of its bound) is tried once more with this many times its limit
LANES_GAP = 0.05        # issue 252: batch 1's absolute gap on the lanes' mm (its count held by a row)
RESTORE_TRY = 120.0     # issue 252: the lanes' restore pass: one try's limit (nominal s; at it: "does not fit")
RESTORE_PASS = 600.0    # ... and the whole pass's (nominal s, now(P)); tries after it are not made
BACK_R = (3.0, 5.0)     # issue 252 (lanes_back): a lane's question frees what lies within this many pitches of it (then the second)
BACK_PASS = 3600.0      # issue 252 ([solve] lanes_back = "count"): the lanes put back: all its rounds (nominal s)
BACK_GROUP = 5          # ... lanes whose regions are apart asked together, at most this many
MOVE_TIME = 60.0        # issue 252: seconds of the count's second solve, the fewest plane vias moved (plane_move);
                        # issue 275: the back-off's counts only, not level 3's own strict count
PLANE_NEED_LIST = True  # issue 263 (way a): without the back-off's list (B._plane_moved) level 3 and its own strict
                        # count move no plane via under plane_move = "all"; False (way b): every plane via free there
                        # (as issue 252 had it). Both measured for the user's choice
HARD_MIN = 30.0         # issue 186: solves with at least this limit run in a child process (a few seconds to start)


def _milp_hard(args, limit):
    """Issue 186: milp in a child process (spawn), killed at limit + HARD_GRACE. -> _Res (status 1, no x when killed)."""
    import multiprocessing, queue
    ctx = multiprocessing.get_context("spawn")
    q = ctx.Queue()
    p_ = ctx.Process(target=_milp_child, args=(args, q), daemon=True)
    p_.start()
    try:
        out = q.get(timeout=float(limit) + HARD_GRACE)
    except queue.Empty:
        p_.terminate()
        p_.join(5)
        return _Res(None, None, None, 1, "time limit (killed at %.0f s)" % (float(limit) + HARD_GRACE), None)
    p_.join(5)
    return _Res(*out)


def cost_bound(P, B):
    """An upper bound of what the cost terms can add up to (so that one ball out always weighs more)."""
    span = (B.ncol + B.nrow + 4) * max(B.px, B.py)
    movers = [b for b in B.balls.values() if b.kind in ("signal", "track", "low")]
    far = max([math.hypot(B.ncol * B.px, B.nrow * B.py) + math.hypot(*c["target"]) for c in B.classes if c["target"]] or [0.0])
    planes = sum(1 for b in B.balls.values() if b.kind == "plane")
    total = len(movers) * (P.cost["via"] + P.cost["target"] * far + P.cost["length"] * span) + P.cost["share"] * planes / 2
    # issue 153: the gains and costs of the plane nets' entries and of the soft channels (only where there are any)
    extra = sum(1 for b in B.balls.values() if b.kind == "plane" and b.policy is not None) * (P.cost["tied"] + P.cost["share"]) \
        + len(B.avoid) * P.cost["channel"]
    if extra:
        total += extra
    if B.pairs:                                              # issue 160: a pair left as two single tracks
        total += len(B.pairs) * (P.cost["split"] + 2 * P.cost["length"] * span)
        if getattr(B, "pair_cls", None):                     # issue 222: its vias not in line
            total += len(B.pairs) * P.cost["pair_line"]
    if P.cost["edge_site"]:                                  # issue 161: the vias on the outermost row of sites
        total += P.cost["edge_site"] * 2 * (B.ncol + B.nrow)
    if P.cost.get("ring_out"):                               # issue 211 round 4: ring 1's inner corners
        total += P.cost["ring_out"] * sum(1 for b in B.balls.values() if b.kind == "plane" and B.ring(b.c, b.r) == 1)
    if P.cost["plane_via"]:                                  # issue 167: per via of a [[plane]] net
        total += P.cost["plane_via"] * sum(1 for b in B.balls.values() if b.kind == "plane" and b.policy is not None)
    if P.cost["tie_gain"]:                                   # issue 169: every tie a gain, every ball reached by the flow
        total += P.cost["tie_gain"] * (len(B.tie_cands) + len(B.diag_cands))
    units_ = [b.unit for b in B.balls.values() if b.kind == "track" and b.unit]
    if units_:                                               # issue 178: a wide = "unit" ball that leaves narrow, its
        total += sum(P.cost["thin"] + (k - 1) * P.cost["length"] * span for k in units_)    # path's length k times
    sunits = [b.unit for b in B.balls.values() if data.sig_unit(b)]
    if sunits:                                               # issue 279: a must signal's unit, its length k times
        total += sum((k - 1) * P.cost["length"] * span for k in sunits)
    total += corridor_bound(P, B, P.cost.get("corridor", 0.0))      # issue 226
    F1 = getattr(B, "_fix1", None)
    if F1:                                                   # issue 243 (round 2, B): a level-1 ball on another site
        total += LEVEL1_MOVE * len(F1)
    return total


LEVEL1_MOVE = 100.0   # issue 243 (level 1's balls, round 2 "site"): [cost] units per level-1 ball on another via site in level 2
                      # (above via, tied, plane_via, share; below split, thin, edge_site and a ball out)


def lane_mids(B, fix):
    """Issue 226: the corridor midpoints no via may take with the small supplies' lanes (or paths) fixed: one between two
    lattice points a lane passes on any layer (its via would close the lane's strip) or one that clashes with a site the
    lanes keep free (it would stand there for the strips the lane needs)."""
    mids = getattr(B, "mid_sites", None)
    if not mids or not fix:
        return set()
    nodes = set().union(*[set(map(tuple, ns)) for ns in (fix.get("nodes") or {}).values()]) if fix.get("nodes") else set()
    free = {tuple(s) for s in (fix.get("free") or ())}
    near = collections.defaultdict(set)
    for p_, q_ in B.clash:
        near[p_].add(q_), near[q_].add(p_)
    return {m for m in mids if any(q in nodes for q in data.mid_ends(m)) or near[m] & free}


def corridor_layers(B):
    """Issue 226: the layers whose room a corridor's vias take: the BGA's signal layers but the pad layer."""
    return [L for L in getattr(B, "sig_layers", B.layers) if L != B.pad_layer] or [None]


def corridor_bound(P, B, weight):
    """Issue 226: the most the corridor cost can add up to (every position of every corridor full)."""
    if not weight or not getattr(B, "corridors", None) or not getattr(B, "corridor_sites", False):
        return 0.0
    return weight * len(corridor_layers(B)) * sum(data.corridor_room(B, k["dir"], 0, 0, 0) * len(k["cells"]) for k in B.corridors)


def _corridor_cost(M, B, at, weight):
    """Issue 226: the track room each corridor position loses on the layers other than the pad layer (data.corridor_room:
    a via in the row of sites on either side or on the line, as room_terms decomposes it) as a cost, `weight` per
    track and layer. at(site) -> [(var, 1.0)] the vias there (at most one). One 0/1 per position and kind of row (n, l,
    s: at least each via of that row beside the position), one more per pair of kinds the loss table needs. No cost
    without corridor_sites (the corridors are then only reported)."""
    if not weight or not getattr(B, "corridors", None) or not getattr(B, "corridor_sites", False):
        return
    nl = float(len(corridor_layers(B)))
    terms_of = {}
    for k in B.corridors:
        terms = terms_of.setdefault(k["dir"], data.room_terms(B, k["dir"]))
        for p in k["pos"]:
            ind = []
            for g in (p["sides"][0], p["line"], p["sides"][1]):
                tt = [t for s in g for t in at(s)]
                if not tt:
                    ind.append(None)
                    continue
                x = M.var(integer=True)
                for var, _ in tt:
                    M.con([(x, 1.0), (var, -1.0)], 0.0, INF)
                ind.append(x)
            for T, c in sorted(terms.items()):
                xs = [ind[i] for i in T]
                if any(x is None for x in xs):
                    continue
                if len(xs) == 1:
                    M.gain(xs[0], -weight * nl * c)
                    continue
                y = M.var(gain=-weight * nl * c)
                if c > 0:                                    # y = all of them: pushed down, at least their sum less k - 1
                    M.con([(y, 1.0)] + [(x, -1.0) for x in xs], -float(len(xs) - 1), INF)
                else:                                        # pushed up: at most each of them
                    for x in xs:
                        M.con([(y, 1.0), (x, -1.0)], -INF, 0.0)


def weights(P, B, capacity):
    if capacity:
        return 1.0, {"share": 0.0, "via": 0.0, "target": 0.0, "length": 0.0, "tied": 0.0, "channel": 0.0, "split": 0.0, "edge_site": 0.0,
                     "plane_via": None if P.cost["plane_via"] is None else 0.0, "layer": None, "tie_gain": 0.0, "ring": None, "thin": 0.0,
                     "lane_site": 0.0, "corridor": 0.0}
    out = 1e4
    while out < 4 * cost_bound(P, B):
        out *= 10
    return out, dict(P.cost)


# ---------------------------------------------------------------------------------------------------- flows
FZ_KEY = "frozen"      # issue 299: the flow key of a layer's frozen tracks (_flows)


def _flows(M, B, layer, classes, src, cap_terms, w, fixed_via=None, specs=None, weight=None, integer=(), use=None, rows=None,
           came=None, units=None):
    """The tracks of one layer as flows, one per class in `classes` (indices of B.classes, or keys of `specs`:
    {key: {"sides", "target"}} for flows that are not a class).

    src: {(class, node): [(var, 1.0)]} what starts at a node. cap_terms(edge a, b) -> (cap0, [(var, k)]) the strip's
    capacity as cap0 - sum(k * var) (or, with fixed_via, the number). Issue 160: weight {key: tracks per unit of that
    flow} (a pair's unit is 2), integer: the keys whose flow is integral, use {(a, b): [(var, k)]} more tracks in a
    strip (the pairs' tracks before they meet), rows: a dict that gets each strip's terms of tracks. Returns {class:
    {(a, b): (f_ab, f_ba)}}, {class: {node: sink var}} and, per node, the terms of everything arriving there (to
    close a site under a via).
    Issue 299: level 1's frozen tracks of this layer are one more key, FZ_KEY, every variable of it a constant (lb =
    ub: B._frozen "flow", counted in tracks, a must signal's unit its k), so each row built from flows holds them by
    itself and no other track can trade places with them; their starts join src. No other track changes sides of one
    (_sides): came {start variable of src: the direction its track comes from, product.start_angle / via_angle}, units
    the layer's pair units (_pair_units)."""
    edges = B.edges(layer)
    fz = ((getattr(B, "_frozen", None) or {}).get("flow") or {}).get(layer)
    if fz:
        classes = list(classes) + [FZ_KEY]
        M.group("a frozen track's start")
        for n, c in sorted(fz["start"].items()):
            src[FZ_KEY, n].append((M.var(lb=float(c), ub=float(c)), 1.0))
    held = lambda c: M.var(lb=float(c), ub=float(c))
    f, sink = {k: {} for k in classes}, {k: {} for k in classes}
    bal = collections.defaultdict(list)
    arrive = collections.defaultdict(list)
    weight, use = weight or {}, use or {}
    shut = (getattr(B, "block_edges", None) or {}).get(layer, ())       # issue 196 follow-up: in a block
    for a, b in edges:
        M.group("tracks in a strip", (layer, (a, b)))
        cap0, terms = (0, []) if (a, b) in shut else cap_terms(a, b)
        if cap0 <= 0:
            if use.get((a, b)):
                M.con(use[a, b], -INF, 0.0)                  # no pair's lone track through a closed strip either
            if fz and (fz["use"].get((a, b)) or fz["use"].get((b, a))):     # (issue 299: nor a frozen one)
                M.con([(held(fz["use"].get((a, b), 0) + fz["use"].get((b, a), 0)), 1.0)], -INF, 0.0)
            continue
        ln = math.hypot((b[0] - a[0]) * B.px, (b[1] - a[1]) * B.py)
        both = []
        for k in classes:
            wt = float(weight.get(k, 1))
            ik = k in integer
            if k == FZ_KEY:
                f1, f2 = held(fz["use"].get((a, b), 0)), held(fz["use"].get((b, a), 0))
            else:
                f1, f2 = M.var(ub=cap0, gain=-w["length"] * ln * wt, integer=ik), M.var(ub=cap0, gain=-w["length"] * ln * wt, integer=ik)
            f[k][a, b] = (f1, f2)
            both += [(f1, wt), (f2, wt)]
            bal[k, a] += [(f1, -1.0), (f2, 1.0)]
            bal[k, b] += [(f1, 1.0), (f2, -1.0)]
            arrive[a].append((f2, 1.0)), arrive[b].append((f1, 1.0))
        both += use.get((a, b), [])
        if rows is not None:
            rows[a, b] = both
        M.con(both + terms, -INF, cap0)                      # both directions and every class share the strip
    rims = (getattr(B, "block_rims", None) or {}).get(layer, ())       # issue 196 follow-up: an end in a block
    for k in classes:
        c = None if k == FZ_KEY else (specs or {}).get(k) or B.classes[k]
        for n in B.nodes(layer):
            M.group("a track goes on or ends", (layer, n))
            sides = B.rim_sides(layer, n)
            if c is None:
                if fz["end"].get(n):
                    sink[k][n] = held(fz["end"][n])
                    bal[k, n].append((sink[k][n], -1.0))
            elif sides and any(s in c["sides"] for s in sides) and n not in rims:
                d = math.hypot(*(p - q for p, q in zip(B.node_xy(layer, n), c["target"]))) if c["target"] else 0.0
                sink[k][n] = M.var(ub=INF, gain=-w["target"] * d)
                bal[k, n].append((sink[k][n], -1.0))
            for v, kk in src.get((k, n), []):
                bal[k, n].append((v, kk))
                arrive[n].append((v, kk))
            if bal[k, n]:
                M.con(bal[k, n], 0.0, 0.0)
    if fz:
        _sides(M, B, layer, f, sink, src, came or {}, units)
    return f, sink, arrive


def _left(a, came, to):
    """Seen along a track that comes into a point from direction `came` and leaves to `to` (0 .. 7 = N NE E SE S SW W NW):
    does direction a lie on its left? None: a is one of its own two."""
    return None if a in (came, to) else 0 < (a - came) % 8 < (to - came) % 8


def _way_sides(tr, at, way):
    """A pair track's lone way (its trace: [(point, came, to)], the last `to` None) against a frozen track (tr its trace, at
    {point: index}): -> (it changes sides, the side it reaches its last point on: True left, False right, None: that
    point is not the frozen track's, or not known). Between two points of the frozen track along its own strip a way
    keeps its side."""
    side, on = None, False
    for i, (q, a, to) in enumerate(way):
        if q not in at:
            on = False
            continue
        j = at[q]
        if not on:
            side = _left(a, tr[j][1], tr[j][2])
        on = to is not None and i + 1 < len(way) and at.get(way[i + 1][0]) in (j - 1, j + 1) and to in (tr[j][1], tr[j][2])
        if to is None:
            return False, side
        if not on:
            out = _left(to, tr[j][1], tr[j][2])
            if side is not None and out is not None and out != side:
                return True, None
    return False, None


def _sides(M, B, L, f, sink, src, came, units=None):
    """Issue 299: no track that moves changes sides of a frozen one. On one layer that is a fact, no choice: the frozen
    track runs from its pad or via to the rim, so what comes to one of its points on its left leaves on its left (the
    RK3568 SoC's D21: the counts took E18, then E21, then D21 out by a strip only to be reached across B18's track, and
    each round of the paths gave the loss to the next). A row per point of the frozen track and moving flow: the flow on
    the track's left balances by itself: the strips left of it, the left part of the flow in its own strips where they have
    room for another track (a variable each, along the whole run), what starts there from the left (`came`), what ends at
    the rim point on that side. A pair unit starts where its two lone ways meet: on the side both reach that point; a lone
    way that changes sides is none. Rows only where a flow can reach both sides of a run of points (joined by strips
    with room beside the frozen track), written for the side with fewer strips. Linear, so a count's fractional flows
    hold it too. The placing model has no flows: it can put vias and parts where a ball then has no way but across a
    frozen track, and the counts after it say so (the back-off); the windows hold the same at every point a fixed track
    passes (window._order_rows), but for a line that changes sides within a strip it shares with one. -> rows."""
    FZ = B._frozen
    keys = [k for k in f if k != FZ_KEY]
    if not keys:
        return 0
    tag = M.tag
    use, f0, n0 = FZ["flow"][L]["use"], f[keys[0]], len(M.lo)
    open_ = lambda e: e in f0 and M.ub[f0[e][0]] > use.get(e, 0) + use.get((e[1], e[0]), 0) + 1e-9
    begins = collections.defaultdict(list)                   # point -> [(flow, variable, factor)]
    for (k, q), terms in src.items():
        if k in f and k != FZ_KEY:
            begins[q] += [(k, v, c) for v, c in terms]
    ways = collections.defaultdict(list)                     # (P ball, meeting point) -> [(ball, variable, its trace)]
    unit_at = {}                                             # the unit's variable -> (P ball, meeting point)
    step = {(0, -1): 0, (1, 0): 2, (0, 1): 4, (-1, 0): 6}
    if units:
        pair_of = {x: pq for pq in units["mm"] for x in pq}
        for (b, s), lst in units["ap"].items():
            for v, path in lst:
                a = product.start_angle(B, L, b, path[0]) if L == B.pad_layer or s is None else product.via_angle(path[0], s)
                w_ = []
                for i, q in enumerate(path):
                    to = step[path[i + 1][0] - q[0], path[i + 1][1] - q[1]] if i + 1 < len(path) else None
                    w_.append((q, a, to))
                    a = None if to is None else (to + 4) % 8
                ways[pair_of[b][0], path[-1]].append((b, v, w_))
        unit_at = {v: (pq[0], m) for pq, at in units["mm"].items() for m, v in at.items()}
    for n, r in sorted(FZ["balls"].items()):
        if r["layer"] != L or not r["nodes"]:
            continue
        tr = product.trace(B, L, n, r["nodes"], r["site"])
        at = {q: i for i, (q, _, _) in enumerate(tr)}
        own = L != B.pad_layer and len(r["site"]) == 3 and not r["site"][2]      # its via stands on its first point: nobody
        left_of = {}                                         # else passes that; {a way's variable: it arrives on the left}
        for (p, m), lst in ways.items():
            for b, v, w_ in lst:
                if any(q in at for q, _, _ in w_):
                    over, side = _way_sides(tr, at, w_)
                    if over:
                        M.ub[v] = 0.0
                    elif m in at:
                        left_of[v] = side
        strip = [(min(a[0], b[0]), max(a[0], b[0])) for a, b in zip(tr, tr[1:])]
        runs, run = [], []
        for i in range(1 if own else 0, len(tr)):
            run.append(i)
            if i == len(tr) - 1 or not open_(strip[i]):
                runs.append(run)
                run = []
        for run in runs:
            if run == [len(tr) - 1]:                         # the rim point alone: who gets there ends there
                continue
            parts = {i: ([], [], [], [], []) for i in run}   # strips left, right; begins left, right, side not known
            for i in run:
                q, a_, to_ = tr[i]
                for d, dr in step.items():
                    m = (q[0] + d[0], q[1] + d[1])
                    e = (min(q, m), max(q, m))
                    lf = _left(dr, a_, to_)
                    if lf is not None and open_(e):
                        parts[i][0 if lf else 1].append(e)
                for k, v, c in begins.get(q, ()):
                    lf = None if v in unit_at or came.get(v) is None else _left(came[v], a_, to_)
                    parts[i][4 if lf is None else 2 if lf else 3].append((k, v, c))
            if not any(x[0] or x[2] or x[4] for x in parts.values()) or not any(x[1] or x[3] or x[4] for x in parts.values()):
                continue                                     # no flow can reach both sides here
            sd = 0 if sum(len(x[0]) for x in parts.values()) <= sum(len(x[1]) for x in parts.values()) else 1
            half, twin = {}, set()                           # the part on that side of what may be on either
            def on_side(v):
                if v not in half:
                    half[v] = M.var(ub=INF)
                    M.con([(half[v], 1.0), (v, -1.0)], -INF, 0.0)
                return half[v]
            for k in keys:
                for i in run:
                    q = tr[i][0]
                    M.group("a moving track keeps its side of a frozen one", (L, q))
                    terms = []
                    for e in parts[i][sd]:
                        g = 1.0 if e[1] == q else -1.0       # (f1: e[0] -> e[1])
                        terms += [(f[k][e][0], g), (f[k][e][1], -g)]
                    for j in (i - 1, i):                     # its own strips, where another has room beside it
                        if j in run and j + 1 in run:
                            g = 1.0 if strip[j][1] == q else -1.0
                            terms += [(on_side(f[k][strip[j]][0]), g), (on_side(f[k][strip[j]][1]), -g)]
                    terms += [(v, c) for k_, v, c in parts[i][2 + sd] if k_ == k]
                    for k_, v, c in parts[i][4]:
                        if k_ != k:
                            continue
                        if v in unit_at:                     # the unit: as many of its first track's ways reach the point
                            both = {}                        # on that side as of its second's
                            for b, w_v, _ in ways[unit_at[v]]:
                                lf = left_of.get(w_v)
                                x = w_v if lf is not None and lf == (sd == 0) else on_side(w_v) if lf is None else None
                                if x is not None:
                                    both.setdefault(b, []).append((x, 1.0))
                            p, q2 = next(pq for pq in units["mm"] if pq[0] == unit_at[v][0])
                            terms += [(x, c) for x, _ in both.get(p, [])]
                            if v not in twin:
                                twin.add(v)
                                if both:
                                    M.con(both.get(p, []) + [(x, -1.0) for x, _ in both.get(q2, [])], 0.0, 0.0)
                        else:
                            terms.append((on_side(v), c))
                    if q in sink[k]:
                        terms.append((on_side(sink[k][q]), -1.0))
                    if terms:
                        M.con(terms, 0.0, 0.0)
    M.tag = tag
    return len(M.lo) - n0


def _in_cap(B, caps, vq):
    """The capacity of a strip between two via sites as linear pieces in the via variables vq (0, 1 or 2 of them
    exist; a closed site never holds a via). Issue 226: an entry of vq may be a list of (var, 1.0), the vias that stand
    at that side (its site and the corridor midpoints that stand in for it: they clash, so at most one). -> cap0,
    [[(var, k)]] one list per piece."""
    c0, c1, c2 = caps
    vq = [x if isinstance(x, list) else [(x, 1.0)] for x in vq]
    flat = lambda k: [(v, float(k) * c) for side in vq for v, c in side]
    if len(vq) < 2 or c0 - c1 == c1 - c2:
        return c0, [flat(c0 - c1)]
    if c0 - c1 < c1 - c2:                                   # concave: the lower of two lines
        return c0, [flat(c0 - c1), flat(c1 - c2) + [(None, float(c1 - c2 - (c0 - c1)))]]
    return c0, None                                         # convex: needs the product of the two (see the caller)


def flank_vias(B, L, e, have):
    """Issue 226: the two sides of the strip e of layer L as lists of the vias there: its flank site (when `have` holds
    it) and the corridor midpoints that stand in for it (data.line_effects). `have`: {site: var} (a model) -> [[(var,
    1.0)], ...] (sides without a via left out); or a set of sites (fixed vias) -> the number of sides with a via."""
    if not isinstance(have, dict):
        return data.flank_count(B, L, e, have)
    fl, _ = B.flank(L, *e)
    pad = L == B.pad_layer                                   # (the pad layer's flanks are ball positions: the caller
    st = data.stand_list(B, L, e)                            # counts the pads; here the stand-ins)
    out = []
    for i, k in enumerate(fl):
        tt = ([(have[k], 1.0)] if k in have and not pad else []) + ([(have[m], 1.0) for m in st[i] if m in have] if st else [])
        if tt:
            out.append(tt)
    return out


stand_at = data.stand_at


# ---------------------------------------------------------------------------------------------------- outward sites (issue 161)
def rim_edge(B, L, n):
    """The one edge into the rim node n of layer L (from the node inside it), as (lower, higher); None at a corner."""
    lo = 0 if L == B.pad_layer else -1
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        q = (n[0] + d[0], n[1] + d[1])
        if lo <= q[0] <= B.ncol and lo <= q[1] <= B.nrow and not B.rim_sides(L, q):
            return (min(n, q), max(n, q))
    return None


def out_caps(B, width):
    """The tracks between two vias one pitch apart (0, 1, 2 of them there): a pad-layer track that leaves the field
    between two outward vias passes so."""
    return B.in_caps["x" if abs(width - B.px) < 1e-9 else "y"]


def _cap_exact(M, terms, caps, vq):
    """terms (the tracks of a strip) <= caps[how many of vq hold a via], exactly, for 0, 1 or 2 via variables."""
    if not vq:
        M.con(terms, -INF, float(caps[0]))
    elif len(vq) == 1:
        M.con(terms + [(vq[0], float(caps[0] - caps[1]))], -INF, float(caps[0]))
    else:
        both = M.var()
        M.con([(both, 1.0), (vq[0], -1.0)], -INF, 0.0), M.con([(both, 1.0), (vq[1], -1.0)], -INF, 0.0)
        M.con([(both, 1.0), (vq[0], -1.0), (vq[1], -1.0)], -1.0, INF)
        M.con(terms + [(x, float(caps[0] - caps[1])) for x in vq] + [(both, -float(caps[0] - 2 * caps[1] + caps[2]))], -INF, float(caps[0]))


def _outward(M, B, L, rows, v, own=None):
    """The outward vias (issue 161) in a layer's strips: on the pad layer a track that leaves by a rim node passes
    between the outward vias beside it (out_caps); on the other layers an outward via stands on the rim node it
    closes."""
    keys = [k for k in B.out_sites if k in v]
    kind = "pad" if L == B.pad_layer else "in"               # issue 226: a corridor midpoint's via closes its strip
    for m in sorted(k_ for k_ in (getattr(B, "line_fx", None) or {}) if k_ in v):
        for e in B.line_fx[m][kind + "_closed"]:
            if rows.get(e):
                c0 = float(B.caps(L, B.flank(L, *e)[1])[0])
                M.con(rows[e] + [(v[m], c0)], -INF, c0)
    if L != B.pad_layer:                                     # issue 206: a via on an empty ball position closes its point
        for k in sorted(k_ for k_ in B.empty_sites if k_ in v):
            n_ = (k[0], k[1])
            terms, c0 = [], 0.0
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                e = (min(n_, (n_[0] + d[0], n_[1] + d[1])), max(n_, (n_[0] + d[0], n_[1] + d[1])))
                if rows.get(e):
                    terms += rows[e]
                    c0 += float(B.caps(L, B.flank(L, *e)[1])[0])
            if terms:                                        # (second round: only its own ball's track, out of it)
                M.con(terms + [(v[k], c0)] + [(x_, -1.0) for x_ in (own or {}).get(k, [])], -INF, c0)
    if not keys:
        return
    if L == B.pad_layer:
        for n in B.nodes(L):
            near = [k for k in B.rim_out(n) if k in v]
            e = rim_edge(B, L, n) if near else None
            if e is not None and rows.get(e):
                _cap_exact(M, rows[e], out_caps(B, B.flank(L, *e)[1]), [v[k] for k in near])
        return
    for k in keys:
        e = rim_edge(B, L, (k[0], k[1]))
        if e is not None and rows.get(e):
            c0 = float(B.caps(L, B.flank(L, *e)[1])[0])
            M.con(rows[e] + [(v[k], c0)], -INF, c0)


# ---------------------------------------------------------------------------------------------------- pairs (issue 160)
walks, pair_ready, pair_strict, pair_limit, unit_tracks = data.walks, data.pair_ready, data.pair_strict, data.pair_limit, data.unit_tracks
pair_sides, pair_line_ok = data.pair_sides, data.pair_line_ok
# issue 164: each pair a flow of its own ("pair", as issue 160 wrote it) or the pairs of a class one flow ("class", the
# way issue 160 was built); PCB_FANOUT_PAIR_FLOW chooses for a measurement
PAIR_FLOW = os.environ.get("PCB_FANOUT_PAIR_FLOW", "pair")
ROUTE_INFO = []                                              # the path models solved (route), for the log
FAULTS = []                                                  # the units laid out wrong and why (route), for the log


def unit_key(cls, p):
    """The flow key of a pair unit: its own ("unit", class, P ball), or its class's ("unit", class)."""
    return ("unit", cls, p) if PAIR_FLOW == "pair" else ("unit", cls)


def unit_name(k):
    """The product's name of a unit flow key."""
    return "unit:%d:%s" % (k[1], k[2]) if len(k) == 3 else "unit:%d" % k[1]


def lone_mm(B, L, ball, key, path):
    """The model's estimate of how long a pair's track runs alone along a way: from its pad (pad layer) or via (the
    site `key`, else the ball's fixed one) to the way's first node, then a pitch per step."""
    b = B.balls[ball]
    o = B.xy(b.c, b.r) if L == B.pad_layer else B.via_xy(tuple(key if key is not None else b._site))     # (226: a line site)
    a = B.node_xy(L, path[0])
    return math.hypot(a[0] - o[0], a[1] - o[1]) + (len(path) - 1) * min(B.px, B.py)


def _pair_units(M, B, L, pairs, starts, gain, J, banned=frozenset(), lone=0.0, limit=None, long=None, squeeze=None,
                centres=None):
    """The pairs of `pairs` on layer L as units (issue 160): each track from one of its starts runs alone at most J
    steps (a variable per way, integral, at most its start's variable) to a node where the other track arrives too
    (mm[pair, node], the two counts equal); from there the pair is one unit of its class's pair flow.

    starts: {ball: [(key, node, var)]} the nodes a ball's track may start from on L and the variable of that start
    (a via site's z, the pad's t). gain: {pair: what one unit is worth}; lone: the cost per step alone; a way whose
    estimated lone length (lone_mm) exceeds `limit` ([pairs] uncoupled: the fan-out check fails it; issue 222: or
    {pair: limit or None}, its class's) costs long[pair] (half a split: both tracks so cost as much as a split). -> {"ap": {(ball, key): [(var, path)]},
    "mm": {pair: {node: var}}, "use": {(a, b): [(var, 1.0)]}, "at": {node: [(var, 1.0)]}, "src": {(("unit", k),
    node): [(var, 1.0)]}}. Issue 222, squeeze (a layer that is not the pad layer): a set of the via sites that hold a via
    (the paths) or {site: var} (the assignment): a way of a class pair too wide to pass between two vias
    (data.pair_squeeze) takes no strip with a via at both sides (dropped, or a row against the two vias)."""
    U = {"ap": collections.defaultdict(list), "mm": {}, "use": collections.defaultdict(list), "at": collections.defaultdict(list),
         "src": collections.defaultdict(list)}
    for p, q in pairs:
        ways = {}
        for b in (p, q):                                     # issue 228: a step more from a line centre's via
            ways[b] = [(key, var, path) for key, node, var in starts.get(b, [])
                       for path in walks(B, L, node, data.pair_steps(B, L, key if key is not None else getattr(B.balls[b], "_site", None), J,
                                                       ((getattr(B, "pair_cls", None) or {}).get(p) or {}).get("late", False)), banned)]
        # issue 222: a class pair's last step into a node its partner starts from runs beside the partner (the official
        # boards' ring 2 in the channel beside ring 1): not alone in the estimate
        own = {b: {node for _, node, _ in starts.get(b, [])} for b in (p, q)} if p in (getattr(B, "pair_cls", None) or {}) else None
        meet = sorted({w_[2][-1] for w_ in ways[p]} & {w_[2][-1] for w_ in ways[q]})
        if not meet:
            continue
        k = B.balls[p].cls
        U["mm"][p, q] = {}
        for m in meet:
            mm = M.var(integer=True, gain=gain[p, q])
            U["mm"][p, q][m] = mm
            U["src"][unit_key(k, p), m].append((mm, 1.0))
        for b in (p, q):
            at_m = collections.defaultdict(list)
            per_start = collections.defaultdict(list)
            for key, var, path in ways[b]:
                if path[-1] not in U["mm"][p, q]:
                    continue
                lim = limit.get((p, q)) if isinstance(limit, dict) else limit      # issue 222: per pair
                beside = own is not None and len(path) > 1 and path[-1] in own[q if b == p else p]
                far = lim is not None and long and lone_mm(B, L, b, key, path) - (min(B.px, B.py) if beside else 0.0) > lim + 1e-9
                tight = []                                   # issue 222: strips between two vias it does not fit
                if squeeze is not None and L != B.pad_layer and p in B.pair_cls and data.pair_squeeze(B, B.pair_cls[p]):
                    for a, c in zip(path, path[1:]):
                        fl = B.flank(L, min(a, c), max(a, c))[0]
                        tight.append([x for x in fl if x in squeeze])
                    if isinstance(squeeze, (set, frozenset)) and any(len(x) == 2 for x in tight):
                        continue
                # issue 228: a track alone passes no other via's lattice point (a via on an empty position's centre
                # stands on it; its own start excepted): a set of such nodes (the paths) or {node: var} (the assignment)
                past = [n_ for n_ in path[1:] if centres is not None and n_ in centres]
                if past and not isinstance(centres, dict):
                    continue
                v = M.var(integer=True, gain=-lone * (len(path) - 1) - (long[p, q] if far else 0.0))
                for n_ in past:
                    for cv in centres[n_]:
                        M.con([(v, 1.0), (cv, 1.0)], -INF, 1.0)
                for x in tight if isinstance(squeeze, dict) else ():
                    if len(x) == 2:
                        M.con([(v, 1.0), (squeeze[x[0]], 1.0), (squeeze[x[1]], 1.0)], -INF, 2.0)
                U["ap"][b, key].append((v, path))
                at_m[path[-1]].append((v, 1.0))
                per_start[key, var].append((v, 1.0))
                for a, c in zip(path, path[1:]):
                    U["use"][min(a, c), max(a, c)].append((v, 1.0))
                for n in path:
                    U["at"][n].append((v, 1.0))
            for (key, var), terms in per_start.items():
                if var is not None:
                    M.con(terms + [(var, -1.0)], -INF, 0.0)  # a way from a start only when the ball starts there
            for m, mm in U["mm"][p, q].items():
                M.con(at_m.get(m, []) + [(mm, -1.0)], 0.0, 0.0)
    return U


def _unit_nodes(M, B, L, U, f, src):
    """Issue 246 (K340; issue 259: always): the paths step's rule for a pair unit in a level's model. A pair
    track's lone way (its start node to the node where the unit forms: U["ap"]) is crossed by any other track that
    arrives at one of its lattice points; the paths step learns that only when laid out (route: unit_faults, `block`,
    K288). Here, per ball b of a unit and node n on any of its ways: the arrivals at n of everything but its own unit's
    flow and its pair's ways (A_n: every flow's tracks into n, what starts at n, every way through n) <= big_n x (1 -
    the ways of b through n) (b takes one way at most). f: _flows' {key: {(a, b): (f1, f2)}} of layer L, src: {(key,
    node): terms} what starts at a node. big_n: the capacities of n's strips plus what may start or pass there.
    -> the number of rows."""
    if not U or not U["mm"]:
        return 0
    pair_of = {x: pq for pq in U["mm"] for x in pq}
    through, by_pair = collections.defaultdict(list), collections.defaultdict(list)
    for (b, _k), ways in sorted(U["ap"].items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        if b not in pair_of:
            continue
        for v, path in ways:
            for n in sorted(set(path)):
                through[b, n].append(v)
                by_pair[pair_of[b], n].append(v)
    nodes = {n for _, n in through}
    if not nodes:
        return 0
    mine_k = {unit_key(B.balls[pq[0]].cls, pq[0]) for pq in U["mm"]}
    arr, own, cap = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(float)
    k0 = next(iter(f), None)
    for k, edges in f.items():
        for (a, b), (f1, f2) in edges.items():
            for n, fv in ((b, f1), (a, f2)):
                if n in nodes:
                    arr[n].append((fv, 1.0))
                    if k in mine_k:
                        own[k, n].append((fv, 1.0))
                    if k == k0:                              # (each strip once: every key's flow there has the
                        cap[n] += M.ub[fv]                   # strip's capacity as its bound)
    for (k, n), terms in src.items():
        if n in nodes and k in f:
            for v, c in terms:
                if c > 0:
                    arr[n].append((v, c))
                    if k in mine_k:
                        own[k, n].append((v, c))
                    cap[n] += M.ub[v] * c
    for n in nodes:
        for v, c in U["at"].get(n, []):
            arr[n].append((v, c))
            cap[n] += M.ub[v] * c
    A = {}
    for n in sorted(nodes):                                   # A_n = everything that arrives at n
        if math.isfinite(cap[n]):
            A[n] = M.var(ub=cap[n] + 1.0)
            M.con(arr[n] + [(A[n], -1.0)], 0.0, 0.0)
    rows = 0
    for (b, n), vs in sorted(through.items()):
        if n not in A:
            continue
        pq = pair_of[b]
        mine = unit_key(B.balls[pq[0]].cls, pq[0])
        big = cap[n] + 1.0
        terms = [(A[n], 1.0)] + [(v, -c) for v, c in own.get((mine, n), [])] + [(v, -1.0) for v in by_pair[pq, n]]
        M.con(terms + [(v, big) for v in vs], -INF, big)
        rows += 1
    return rows


def _pair_vias(M, B, z, w, least=False):
    """Issue 222: a pair of a class (board.toml [[pairs.class]]) that leaves through vias has them on two orthogonally
    adjacent via sites (each one its own ball's corner: z), hard; not in line at right angles to the side nearest its
    balls costs [cost] pair_line."""
    if not getattr(B, "pair_cls", None):
        return
    by = collections.defaultdict(dict)
    for (n, s_, L), var in z.items():
        by[n, L][s_] = var
    for p, q in B.pairs:
        if p not in B.pair_cls:                              # (round 4: a `late` pair's too; late frees only the coupling)
            continue
        if {p, q} <= set((getattr(B, "_frozen", None) or {}).get("balls") or ()):     # (issue 299: laid)
            continue
        for L in B.balls[p].layers:
            zp, zq = by.get((p, L), {}), by.get((q, L), {})
            if not zp and not zq:
                continue
            for a_, za, zb in ((p, zp, zq), (q, zq, zp)):
                for s_, var in za.items():
                    adj = data.pair_adjacent(B, s_)          # issue 226: two line sites one pitch along a corridor too
                    M.con([(var, 1.0)] + [(zb[x], -1.0) for x in adj if x in zb], -INF, 0.0)
            if w.get("pair_line") or least:
                bad = M.var(gain=-(w.get("pair_line") or 0.0))
                M.pair_line = getattr(M, "pair_line", []) + [bad]
                for s_, var in zp.items():
                    good = [x for x in data.pair_adjacent(B, s_) if pair_line_ok(B, p, q, s_, x)]
                    M.con([(var, 1.0), (bad, -1.0)] + [(zq[x], -1.0) for x in good if x in zq], -INF, 0.0)


# ---------------------------------------------------------------------------------------------------- plane nets
need_vias = data.need_vias


def _own_terms(M, B, u, ap, net, more):
    """Issue 267: the terms of "vias of the net that carry an assigned dog-bone" (each counted once: a via credited to
    one ball). Without more vias every u[s, net] of a [[plane]] net is there only with a dog-bone on it (`_policy`), so
    sum u is that number (the rows as before, byte for byte); with [caps] more_vias a via may carry only parts' more
    dog-bones, so w[s, net] <= the dog-bones of the net's balls at s (continuous, <= 1) counts instead."""
    if more is None:
        return [(var, 1.0) for (s, nn), var in u.items() if nn == net]
    by = collections.defaultdict(list)
    for (name, s), var in ap.items():
        if B.balls[name].net == net:
            by[s].append(var)
    out = []
    for s in sorted(by, key=str):
        w_ = M.var(ub=1.0)
        M.con([(w_, 1.0)] + [(var, -1.0) for var in by[s]], -INF, 0.0)
        out.append((w_, 1.0))
    return out


def _own_count(x, ap, B, net):
    """Issue 267: in a solution x, the vias of the net that carry an assigned dog-bone."""
    if x is None:
        return 0
    return len({s for (name, s), var in ap.items() if B.balls[name].net == net and x[var] > 0.5})


def _policy(M, B, balls, site_terms, u, free=False, more=None):
    """The balls of the [[bga.<ref>.plane]] nets (issue 153) in a model: a[b, s] its dog-bone to site s (at most one,
    h[b] = sum_s a[b, s]); per site and net at most per_via dog-bones on a via that is there only with one; a tie
    x[e] between two neighbours of a net with reach >= 1; feeds f: b reaches a ball with a dog-bone over chosen ties
    within `reach` steps (a ball with its own dog-bone is not fed; a tie is chosen only to feed). -> a, x {strip: var},
    {ball: the terms of "it has its own dog-bone or is fed" (h + feeds, <= 1 where it counts)}.
    Issue 252, [caps] more_vias (`more`: the (site, net) keys a part's pad may use): a ball may carry more dog-bones
    (the half-diagonal to one of its corner sites, as a dog-bone is), M.more_bones {(ball, site): var}: each a via
    there like its own (per_via counts it), never at the site of its own, no cover of its own; the caller allows one
    only where a part's pad uses that via."""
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
    mb = M.__dict__.setdefault("more_bones", {}) if more is not None else {}
    for b in balls if more is not None else ():
        for s in b.sites:
            if (s, b.net) in more and b.may_more(s):        # (a corner site: the half-diagonal; issue 268: the one rule)
                mb[b.name, s] = M.var(integer=True)
                M.con([(mb[b.name, s], 1.0), (a[b.name, s], 1.0)], -INF, 1.0)
                by[s, b.net].append((mb[b.name, s], 1.0))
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
    for p, q, s in B.diag_cands:                             # issue 167: diagonal ties through the via site s
        if p in names and q in names:
            var = M.var(integer=True)
            x[("d", s, p, q)] = var
            nb[p].append((q, var)), nb[q].append((p, var))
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
    if not free:                                             # issue 169: with [cost] tie_gain a tie need not feed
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
        if e[0] == "d":                                      # issue 167: a diagonal tie (_diagonals)
            continue
        for s in e:
            own = u.get((s, net_of[e]))
            other = [(v, k) for v, k in site_terms.get(s, []) if v != own]
            if other:
                M.con([(xe, 1.0)] + other, -INF, 1.0)


def tie_key(B, p, q):
    """The model's key of a tie between the balls p and q: the strip of an orthogonal one, ("d", site, p, q) of a
    diagonal one (issue 167)."""
    bp, bq = B.balls[p], B.balls[q]
    s = B.diag_site((bp.c, bp.r), (bq.c, bq.r))
    if s is not None:
        return ("d", s, p, q)
    return B.tie_strip((bp.c, bp.r), (bq.c, bq.r))


def _diagonals(M, B, x, site_terms, u):
    """Issue 167: a chosen diagonal tie takes the via site it passes: no via there and no other diagonal (its pad-layer
    node is closed in the flows, assign); with B.diag_keep no via of another net at the other corners of its balls.
    -> {site: [diagonal tie vars]}."""
    at = collections.defaultdict(list)
    for e, var in x.items():
        if e[0] == "d":
            at[e[1]].append(var)
    for s, vs in sorted(at.items()):
        M.con([(var, 1.0) for var in vs] + site_terms.get(s, []), -INF, 1.0)
    if B.diag_keep:
        for e, var in x.items():
            if e[0] != "d":
                continue
            net = B.balls[e[2]].net
            for q in sorted({c for n in e[2:] for c in B.balls[n].corners()} - {e[1]}):
                other = [(v, k) for v, k in site_terms.get(q, []) if v != u.get((q, net))]
                if other:
                    M.con([(var, 1.0)] + other, -INF, 1.0)
    return at


def _one_side(M, B, site_terms, *owned):
    """Issue 196: each one-sided channel (data.py, neck.py) gets a 0/1 variable that picks the side whose sites may
    hold vias of other nets; the other side holds none but the channel's net's own. owned: dicts whose keys start with
    a ball name (or, u, are (site, net)) and whose values are the via variables at the key's site. None: as before."""
    if not getattr(B, "one_side", None):
        return
    mine = collections.defaultdict(set)
    for d in owned:
        for key, var in d.items():
            if isinstance(key[0], str):
                mine[key[1], B.balls[key[0]].net].add(var)
            else:
                mine[key].add(var)
    for ch in B.one_side:
        z = M.var(integer=True)
        for k, side in enumerate(sorted(ch["sides"])):
            for s in ch["sides"][side]:
                other = [(v, c) for v, c in site_terms.get(s, []) if v not in mine[s, ch["net"]]]
                if other:                                    # side 0: other <= z; side 1: other <= 1 - z
                    M.con(other + [(z, -1.0 if k == 0 else 1.0)], -INF, 0.0 if k == 0 else 1.0)


def _neck_pairs(M, B, site_terms, u, *owned):
    """Issue 213: a supply's via at s and another net's via at t that would pinch its way out below the block's neck
    (neck.pinches) are kept apart: u[s, net] + other(t) <= 1 (u: the model's "a via of net at s"; owned as for
    _one_side, the terms at t that are the net's own); a site the model has no variable for takes no row. What the
    guard found (B.neck_extra: [(net, s, [t...])]) is banned as issue 213 asks: the site s for the net's vias, each t
    for every other net's (a low-priority ball's too). Every model keeps such pairs apart (issue 213's "hard"; the
    second round's soft rows and its exemption of a part's own ground via, [solve] pinch = "cost", went with issue 259)."""
    from Tools.KiCadDesignTools.planning.fanout import neck
    pairs = neck.pinches(B)
    extra = getattr(B, "neck_extra", None) or []
    if not pairs and not extra:
        return
    mine = collections.defaultdict(set)
    for d in owned:
        for key, var in d.items():
            if isinstance(key[0], str):
                mine[key[1], B.balls[key[0]].net].add(var)
            else:
                mine[key].add(var)
    own = lambda s, net: [(u[s, net], 1.0)] if (s, net) in u else []
    other = lambda t, net: [(v, c) for v, c in site_terms.get(t, []) if v not in mine[t, net]]
    for (net, s), ts in sorted(pairs.items()):
        o = own(s, net)
        if not o:
            continue
        for t in ts:
            ot = other(t, net)
            if not ot:
                continue
            M.con(o + ot, -INF, 1.0)
    for net, s, ts in extra:
        o = own(tuple(s), net)
        if o:
            M.con(o, -INF, 0.0)
        for t in ts:
            ot = other(tuple(t), net)
            if ot:
                M.con(ot, -INF, 0.0)


# ---------------------------------------------------------------------------------------------------- capacitors (issue 76)
def cap_weight(C, k):
    """Issue 216: candidate k's weight in the count ([caps] weight; 1 without it)."""
    return C.types[C.cands[k]["type"]].get("weight", 1.0)


def cap_fix(C, chosen):
    """The chosen candidates as the main model and the paths take them: {"must": {(site, net)} vias that must be there,
    "closed": {site: frozenset(nets it may hold)}, "layer": the capacitors' copper layer, "blocked": {edge} of that
    layer no track may take}."""
    fix = {"must": set(), "closed": {}, "layer": C.layer, "blocked": set(), "over": {}, "by": {}}
    refs = cap_refs(C, chosen)                               # issue 299: "over" {edge: part}, "by" {site: parts}, for
                                                             # check_held's text
    if getattr(C, "two_step", None):                         # issue 232: the chosen parts with their settled geometry
        from Tools.KiCadDesignTools.planning.fanout import parts
        parts.realise(C, list(chosen))
    for k in chosen:
        r = C.cands[k]
        T = C.types[r["type"]]
        fix["must"] |= {(tuple(r["gnd"]["site"]), T["gnd"])} | ({(tuple(r["rail"]["site"]), T["rail"])} if r["rail"]["site"] is not None else set())
        if r.get("signal"):                                  # issue 186: the signal ball leaves by that via or not at all
            fix.setdefault("signal", {})[r["guard"][0]] = tuple(r["rail"]["site"])
            if getattr(C, "more_vias", False):               # issue 252: or the part stands on a more via of its net
                fix.setdefault("signal_sites", {}).setdefault(r["guard"][0], set()).add(tuple(r["rail"]["site"]))
        for q, allowed in r["forbid"].items():
            fix["closed"][q] = fix["closed"].get(q, allowed) & allowed
            fix["by"].setdefault(tuple(q), []).append(refs.get(k, "?"))
        fix["blocked"] |= set(r["edges"])
        fix["over"].update((e, refs.get(k, "?")) for e in r["edges"])
    own, tch = collections.Counter(), collections.Counter()  # issue 220 (round 3): pads over a via site of their net
    for k in chosen:                                         # that is no part's own: more than per_via of them, and no
        r = C.cands[k]                                       # via of that net may stand there (the placing model keeps
        T = C.types[r["type"]]                               # the others, _place_caps)
        own[tuple(r["gnd"]["site"]), T["gnd"], "ground"] += 1
        if r["rail"]["site"] is not None:
            own[tuple(r["rail"]["site"]), T["rail"], "rail"] += 1
        for role, key, net in (("rail", "rail", T["rail"]), ("gnd", "ground", T["gnd"])):
            for q in (r.get("touch") or {}).get(role, ()):
                tch[tuple(q), net, key] += 1
    for (q, net, key), n_ in sorted(tch.items()):
        if not own.get((q, net, key)) and n_ > (getattr(C, "per_via", None) or {}).get(key, 1) and q in fix["closed"]:
            fix["closed"][q] = fix["closed"][q] - {net}
    fix["blocked"] |= getattr(C, "block_edges", set())       # issue 196 part 2: no track through a pad block
    own_ = {(tuple(C.cands[k]["gnd"]["site"]), C.types[C.cands[k]["type"]]["gnd"]) for k in chosen if C.cands[k].get("own")}
    if own_:                                                 # issue 295: ground vias that may be the parts' own (a ball's
        fix["own"] = own_                                    # via there or none: _fix_caps, own_vias_of)
    fix["pairs"] = set()                                     # issue 213 (A): a part's supply via and its own ground via
    for k in chosen:
        r = C.cands[k]
        if r["rail"]["site"] is not None:
            fix["pairs"].add((C.types[r["type"]]["rail"], tuple(r["rail"]["site"]), tuple(r["gnd"]["site"])))
    return fix


def cap_closed(B, L, p, q):
    """Issue 76: the edge p-q of layer L lies under a fixed capacitor (its pads, stubs or body)."""
    fix = getattr(B, "cap_fix", None)
    return bool(fix) and L == fix["layer"] and (min(p, q), max(p, q)) in fix["blocked"]


def _path_bans(M, B, z, t):
    """Issue 232 (the pair guard, K323): the choices of the low-priority level that the paths could not lay
    (B._path_ban, set by _solve_bga's path rounds): ("ball", n, site, L) its via at that site on L (site None: its
    pad-layer exit) switched off; ("pair", p, sp, q, sq, L) the pair's two vias at those sites on L not both (sites
    None: not both on the pad layer)."""
    for ban in getattr(B, "_path_ban", None) or ():
        if ban[0] == "ball":
            _, n, s, L = ban
            var = t.get(n) if s is None else z.get((n, tuple(s), L))
            if var is not None:
                M.ub[var] = 0.0
        else:
            _, p, sp, q, sq, L = ban
            vp = t.get(p) if sp is None else z.get((p, tuple(sp), L))
            vq = t.get(q) if sq is None else z.get((q, tuple(sq), L))
            if vp is not None and vq is not None:
                M.con([(vp, 1.0), (vq, 1.0)], -INF, 1.0)


def _fix_caps(M, B, a, u, y, z, o, ap, t=None, more=None, site_terms=None):
    """Issue 76: the capacitors fixed in the main model (B.cap_fix): their vias there (u, the track balls' y, the
    via-only balls' o at that site), every via of a net a forbidden site does not allow switched off. Issue 186: a
    capacitor on a signal ball's via (fix "signal": {ball: site}): the ball leaves by a via at that site or is left (its
    pad-layer exit and its other sites switched off; the back-off then sees it short). Issue 295: a via of fix "own" (a
    ground = "own" part's) is a ball's via there or the part's own (a 0/1 in site_terms, a via at that site; between two
    equal solutions the ball's, MORE_TIE). -> {(site, net): var} of those own vias ({} without)."""
    fix = getattr(B, "cap_fix", None)
    if not fix:
        return {}
    ow = {}
    for key in sorted(fix.get("own", ())):
        ow[key] = M.var(integer=True)
        if site_terms is not None:
            site_terms[key[0]].append((ow[key], 1.0))
        if key[0] in fix["closed"] and key[1] not in fix["closed"][key[0]]:
            M.ub[ow[key]] = 0.0
    sig_more = {}                                            # issue 252: a signal part's via may be a more via of its net
    for n, sites in sorted((fix.get("signal_sites") or {}).items()):
        if all((n, s) in (more or {}) for s in sites):
            sig_more[n] = sites
    for n, sites in sorted(sig_more.items()):                # the ball leaves by one of these sites or not at all, each
        if t is not None and n in t:                         # site holds its via or the more one
            M.ub[t[n]] = 0.0
        for (m, s2, L), var in z.items():
            if m == n and tuple(s2) not in sites:
                M.ub[var] = 0.0
        for s in sorted(sites):
            M.con([(var, 1.0) for (m, s2, L), var in z.items() if m == n and tuple(s2) == s] + [(more[n, s], 1.0)], 1.0, INF)
    for n, s in sorted((fix.get("signal") or {}).items()):
        if n in sig_more:
            continue
        if t is not None and n in t:
            M.ub[t[n]] = 0.0
        for (m, s2, L), var in z.items():
            if m == n and tuple(s2) != tuple(s):
                M.ub[var] = 0.0
    on = [(var, s, net) for (s, net), var in u.items()]
    on += [(var, s, B.balls[n].net) for (n, s), var in list(a.items()) + list(y.items()) + list(o.items()) + list(ap.items()) +
           sorted((more or {}).items())]
    on += [(var, s, B.balls[n].net) for (n, s, L), var in z.items()]
    for var, s, net in on:
        if s in fix["closed"] and (net is None or net not in fix["closed"][s]):
            M.ub[var] = 0.0
    holds = collections.defaultdict(list)                    # a ball's own via there (u alone could be a via of nobody)
    for (n, s), var in list(a.items()) + list(ap.items()) + list(y.items()) + list(o.items()) + sorted((more or {}).items()):
        holds[s, B.balls[n].net].append(var)                 # (issue 252: or a ball's more dog-bone or more via)
    if more is not None:                                     # issue 252: a signal part's own ball's via (by its layers)
        for (n, s, L), var in sorted(z.items()):
            if B.balls[n].kind == "signal":
                holds[s, B.balls[n].net].append(var)
    for key in sorted(fix["must"]):
        if key in ow:                                        # issue 295: a ball's via there or the part's own
            M.con([(v, 1.0) for v in holds.get(key, [])] + [(ow[key], 1.0)], 1.0, INF)
            if holds.get(key):
                M.gain(ow[key], -MORE_TIE / max(1, len(ow)))
        elif holds.get(key):
            M.con([(v, 1.0) for v in holds[key]], 1.0, INF)
    return ow


# ---------------------------------------------------------------------------------------------------- wide tracks (issue 178)
def wide_key(b):
    """The flow key of a [[track]] wide = "unit" ball's wide track: one integral flow per class and room k."""
    return ("wide", b.cls, b.unit)


def wide_name(k):
    """The product's name of a wide flow key."""
    return "wide:%d:%d" % (k[1], k[2])


def _wide(M, B, z, w, capacity, fixed, least=None, narrow=False):
    """Issue 178: the wide = "unit" balls in the main model. zt[(ball, site, layer)] (integral, <= z): the ball leaves
    there as a narrow track, at [cost] thin; z - zt (less a join) is its wide track, a unit of the wide flow
    (wide_key: k tracks of every strip it crosses). The counting solve (capacity without `fixed`) has no zt: every such
    track narrow, as before (the count does not depend on the width). The low-priority level (`fixed`, its second
    solve too) counts them narrow (kept wide there, or free in the second solve, they cost the RK3568 SoC a placeholder
    and the 600 s limit: K162); the paths make them wide where room is left. jn[(lead, joiner, lead's site, joiner's
    site, layer)] (integral): the joiner's track goes to the lead's via (B.join_cands: their two vias one pitch apart,
    the strip between them filled) and leaves with the lead's; each ball in one join at most; the low-priority level
    keeps the first level's (moving those balls' sites and joins there did not get the RK3568 SoC its placeholder
    back, K162). -> zt, jn (empty without such balls)."""
    zt, jn = {}, {}
    if not any(b.kind == "track" and b.unit for b in B.balls.values()):
        return zt, jn
    F = fixed["balls"] if fixed is not None else None
    # the counting solve and the low-priority level: every such track narrow (K162)
    if not capacity and not narrow:                         # narrow: the fallback of _high (K169)
        for (n, s, L), var in list(z.items()):
            b = B.balls[n]
            if b.kind != "track" or not b.unit:
                continue
            t = zt[n, s, L] = M.var(integer=True, gain=-w.get("thin", 0.0))
            M.con([(t, 1.0), (var, -1.0)], -INF, 0.0)
    per = collections.defaultdict(list)
    for p, q, s1, s2 in B.join_cands:
        for lead, joiner, sl, sj in ((p, q, s1, s2), (q, p, s2, s1)):
            for L in B.balls[lead].layers:
                if (lead, sl, L) not in z or (joiner, sj, L) not in z:
                    continue
                if data.join_in_block(B, sl, sj, L, B.balls[lead].net, B.balls[lead].width or B.track):    # K221
                    continue
                v = jn[lead, joiner, sl, sj, L] = M.var(integer=True)
                M.con([(v, 1.0), (z[lead, sl, L], -1.0)], -INF, 0.0)
                M.con([(v, 1.0), (z[joiner, sj, L], -1.0)] + ([(zt[joiner, sj, L], 1.0)] if (joiner, sj, L) in zt else []), -INF, 0.0)
                per[lead].append((v, 1.0)), per[joiner].append((v, 1.0))
                if F is not None:
                    on = (F.get(joiner) or {}).get("join") == lead and (F.get(joiner) or {}).get("layer") == L and \
                        tuple((F.get(joiner) or {}).get("site") or ()) == sj and tuple((F.get(lead) or {}).get("site") or ()) == sl
                    M.lb[v] = M.ub[v] = 1.0 if on else 0.0
    for n, terms in sorted(per.items()):
        if len(terms) > 1:
            M.con(terms, -INF, 1.0)
    return zt, jn


join_side = data.join_side


def _wide_feeds(B, L, z, zt, jn, skip=()):
    """Issue 178: what the vias of layer L feed in: {(flow key, site): [(var, k)]} for the narrow class flows and the
    wide ones (wide_key), the join variables of L by the strip they fill, and the (ball, site) so fed (the others feed
    in as before). Issue 279: a must signal (data.sig_unit) feeds its wide flow alone (no narrow way). skip: the balls
    that feed nothing (issue 299: level 1's frozen ones, their tracks are the flow FZ_KEY)."""
    narrow, wide, strips = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    off, done = collections.defaultdict(list), set()
    for (lead, joiner, sl, sj, LL), v in jn.items():
        if LL == L:
            off[joiner, sj].append((v, -1.0))
            strips[data.join_strip(sl, sj)].append(v)
    for (n, s, LL), var in z.items():
        if LL != L or n in skip:
            continue
        b = B.balls[n]
        if data.sig_unit(b):                                 # issue 279: a must signal: its unit only, in every solve
            wide[wide_key(b), s].append((var, 1.0))
            done.add((n, s))
        elif (n, s, L) in zt:
            narrow[b.cls, s].append((zt[n, s, L], 1.0))
            wide[wide_key(b), s] += [(var, 1.0), (zt[n, s, L], -1.0)] + off.get((n, s), [])
            done.add((n, s))
        elif off.get((n, s)):
            narrow[b.cls, s] += [(var, 1.0)] + off[n, s]
            done.add((n, s))
    return narrow, wide, strips, done


# ---------------------------------------------------------------------------------------------------- small supplies first (issue 188)
SMALL_W = (1000.0, 5.0, 0.02)   # the small level's objective: per track that reaches the field's edge thin (not at its
                                # class width), per mm of thin start, per mm of small-supply track (lexicographic in effect:
                                # 41 thin starts of a few mm stay below one ball, 200 mm of length below one mm thin)
SMALL_GAP = 0.01                # the small level's absolute gap (half a mm of track length)
SMALL_MUST = 100.0              # third round: a must = true track thin at the field's edge weighs this many times more
SMALL_F_MUST = 100.0            # "guided": a via at a site a must track's class width wants free costs this, another 1
SMALL_LOW = 1e5               # "after_count": per low-priority ball out on the small level (above 100 tracks thin at the edge)
SMALL_BIG = 16.0                # a node's most tracks of the other flows (four strips of three and four vias' starts)
LANE_W = (0.01, 1e-4, 1e-3)     # issue 202, with [cost] lane_site: per unit of lane_site times a site's candidates (a
                                # few hundred units stay below one strip of thin start, 3.25), per mm of track (below one
                                # unit), the level's absolute gap; the thin start stays above the sites (K222)


def small_name(n):
    """The product's flow name of a small supply's fixed path (route)."""
    return "small:%s" % n


max_vias = data.max_vias


def _small_rows(M, B, y, z, site_terms, mode):
    """Issue 188, the small level (mode "solve"): the joins of two small supplies on one via (data.ball_joins): jb[(lead,
    joiner, site)] (integral) is one via at their common corner site with both dog-bones on it, in place of each one's own
    (each ball's row: its own via or a join, exactly one); zj[(lead, joiner, site, layer)] <= jb the one track out (two
    balls). The joins to the other's via (data.join_cands with join = "via"): jn[(lead, joiner, lead's site, joiner's
    site, layer)] <= both z, one join per ball (the joiner's track goes to the lead's via; its own start is taken off).
    -> jb, zj, jn (empty without such balls)."""
    jb, zj, jn = {}, {}, {}
    if mode != "solve":
        return jb, zj, jn
    rows = collections.defaultdict(list)
    for lead, joiner, s in B.ball_joins:
        if (lead, s) not in y or (joiner, s) not in y:
            continue
        v_ = jb[lead, joiner, s] = M.var(integer=True)
        site_terms[s].append((v_, 1.0))
        rows[lead].append((v_, 1.0)), rows[joiner].append((v_, 1.0))
        for L in B.balls[lead].layers:
            if L in B.balls[joiner].layers:
                x = zj[lead, joiner, s, L] = M.var(integer=True)
                M.con([(x, 1.0), (v_, -1.0)], -INF, 0.0)
    for n in sorted({m for lead, joiner, _ in B.ball_joins for m in (lead, joiner)}):
        own = [(var, 1.0) for (m, s), var in y.items() if m == n]
        if own:                                              # placed: its own via or a join (assign leaves it this row)
            M.con(own + rows.get(n, []), 1.0, 1.0)
    per = collections.defaultdict(list)
    for p, q, s1, s2 in B.join_cands:
        if not (B.balls[p].small and B.balls[q].small):
            continue
        for lead, joiner, sl, sj in ((p, q, s1, s2), (q, p, s2, s1)):
            for L in B.balls[lead].layers:
                if (lead, sl, L) not in z or (joiner, sj, L) not in z:
                    continue
                if data.join_in_block(B, sl, sj, L, B.balls[lead].net, B.balls[lead].width or B.track):    # K221
                    continue
                v_ = jn[lead, joiner, sl, sj, L] = M.var(integer=True)
                M.con([(v_, 1.0), (z[lead, sl, L], -1.0)], -INF, 0.0)
                M.con([(v_, 1.0), (z[joiner, sj, L], -1.0)], -INF, 0.0)
                per[lead].append((v_, 1.0)), per[joiner].append((v_, 1.0))
    for n, terms in sorted(per.items()):
        if len(terms) > 1:
            M.con(terms, -INF, 1.0)
    return jb, zj, jn


def _small_layer(M, B, L, f, sinks, src, skeys, sx, conv, v, acc):
    """Issue 188, the small level on layer L: a track at its class width only through strips whose vias leave it its
    room (max_vias: with one via at most for 0.2 - 0.33 at 0.65 mm, none for 0.4), every node theirs alone or the
    others' (a small supply's track and another track never pass one cell: they cannot cross, and the strips a small
    supply takes are its own), the objective's terms into acc (thin sinks, thin length, all length) and what the
    paths are cut from (acc["layers"])."""
    # the vias the capacitors already need (issue 76's cap_fix "must"), where no ball of this model decides them (the
    # fourth round's must level has no plane ball in it): they stand there whatever this level does
    fixed = {tuple(s_) for s_, _ in (getattr(B, "cap_fix", None) or {}).get("must", ())} - set(v)
    must_k = {("swide", b.cls, b.width) for b in B.balls.values() if b.small and b.must}     # issue 202
    for k in skeys:
        if k[0] != "swide":
            continue
        for (a, b), (f1, f2) in f[k].items():
            fl, width = B.flank(L, a, b)
            m = max_vias(B, k[2], width)
            vq = [v[s] for s in fl if s in v]
            nf = sum(1 for s in fl if s in fixed)
            ext = [(s_, par) for s_, par in data.ext_side(B, L, a, b, k[2]) if s_ not in fixed] if m == 0 else []
            if ext:
                # issue 206: one flank beside empty positions free (of the ones that have such), the other may hold a via;
                # with a via there the track stands off it towards the empty positions: their strip takes nothing else
                evs = [v[s_] for s_, _ in ext if s_ in v]
                if len(evs) == len(ext):                     # (a side no via can take is free anyway)
                    M.con([(f1, 1.0), (f2, 1.0)] + [(x_, 1.0) for x_ in evs], -INF, float(len(evs)))
                for s_, par in ext:
                    other = [q for q in fl if q != s_]
                    rr = (acc.get("rows") or {}).get(par)
                    if rr and other and (other[0] in v or other[0] in fixed):
                        c0 = float(B.caps(L, B.flank(L, *par)[1])[0])
                        M.con(rr + [(f1, c0), (f2, c0)] + ([(v[other[0]], c0)] if other[0] in v else []), -INF, c0 * (2.0 if other[0] in v else 1.0))
            elif m < 0 or nf > m:
                M.ub[f1] = M.ub[f2] = 0.0
            elif m == 1 and len(vq) + nf == 2:
                M.con([(f1, 1.0), (f2, 1.0)] + [(x, 1.0) for x in vq], -INF, 2.0 - nf)
            elif m == 0:
                for x in vq:
                    M.con([(f1, 1.0), (f2, 1.0), (x, 1.0)], -INF, 1.0)
            if acc.get("lane") is not None and k in must_k and ext:          # issue 206: the side beside empty positions
                M.con([(f1, 1.0), (f2, 1.0)] + [(_lane_z(M, acc, v, s_), -1.0) for s_, _ in ext], -INF, 0.0)
            elif acc.get("lane") is not None and k in must_k and 0 <= m < 2 and nf <= m:
                # issue 202: the sites this strip needs free (m 0: both sides; m 1: one of two that could hold a via),
                # one 0/1 per site over every layer (lane_z), a via there and the site free never both
                free = [s for s in fl if s not in fixed]
                if m == 0:
                    for s in free:
                        M.con([(f1, 1.0), (f2, 1.0), (_lane_z(M, acc, v, s), -1.0)], -INF, 0.0)
                elif len(free) == 2 and nf == 0:
                    M.con([(f1, 1.0), (f2, 1.0)] + [(_lane_z(M, acc, v, s), -1.0) for s in free], -INF, 0.0)
                elif len(free) == 1 and nf == 1:
                    M.con([(f1, 1.0), (f2, 1.0), (_lane_z(M, acc, v, free[0]), -1.0)], -INF, 0.0)
    sin, oin = collections.defaultdict(list), collections.defaultdict(list)
    for k, edges in f.items():
        to = sin if k in skeys else oin
        for (a, b), (f1, f2) in edges.items():
            to[b].append((f1, 1.0)), to[a].append((f2, 1.0))
    for (k, nd), terms in src.items():
        if k not in skeys:
            oin[nd] += [(var, c) for var, c in terms if c > 0]
    for n, q, xt, xw, T in sx:
        sin[q] += [(xt, 1.0), (xw, 1.0)]
    for nd in sorted(sin):
        M.con(sin[nd], -INF, 1.0)
        if oin.get(nd):
            M.con(oin[nd] + [(var, SMALL_BIG * c) for var, c in sin[nd]], -INF, SMALL_BIG)
    for k in skeys:
        for (a, b), (f1, f2) in f[k].items():
            ln = math.hypot((b[0] - a[0]) * B.px, (b[1] - a[1]) * B.py)
            acc["len"] += [(f1, ln), (f2, ln)]
            if k[0] == "sthin":
                acc["thin_len"] += [(f1, ln), (f2, ln)]
        if k[0] == "sthin":                                  # third round: a must = true class weighs SMALL_MUST times
            must = any(b.small and b.must and b.cls == k[1] and abs(b.width - k[2]) < 1e-9 for b in B.balls.values())
            acc["thin_sink"] += [(v_, SMALL_MUST if must else 1.0) for v_ in sinks[k].values()]
    acc["layers"][L] = {"f": {k: f[k] for k in skeys}, "sx": sx, "conv": conv, "skeys": skeys}


def _lane_z(M, acc, v, s):
    """Issue 202: the 0/1 "a must track needs via site s free" (one per site over all layers; a via at s excludes it)."""
    if s not in acc["lane_z"]:
        z_ = acc["lane_z"][s] = M.var(integer=True)
        M.ub[z_] = 1.0
        if s in v:
            M.con([(z_, 1.0), (v[s], 1.0)], -INF, 1.0)
    return acc["lane_z"][s]


def lane_weights(B, must, lows=()):
    """Issue 202: per via site the number of balls other than `must` with that site among their candidates: the
    balls, the low-priority balls (`lows`, kind "nc" while the must level runs), the supply and ground balls (their sites,
    else their corners that are not closed)."""
    w = collections.Counter()
    for n, b in B.balls.items():
        if n in must or (b.kind == "nc" and n not in lows):
            continue
        for s in (b.sites or [s_ for s_ in b.corners() if s_ not in B.closed]):
            w[s] += 1
    return w


def _low_vars(B, t, z):
    """Issue 188: the variables of the low-priority balls' ways out (t, z)."""
    return {var for n, var in t.items() if B.balls[n].kind == "low"} | \
           {var for (n, s, L), var in z.items() if B.balls[n].kind == "low"}


def _small_solve(P, B, M, small, limit, t, z, o, a, y, ap, tx, jb, zj, sjn, sterms):
    """Issue 188: the small level solved: at least small["count"] high-priority balls out (the counting solve's number), the
    objective SMALL_W alone (tracks thin at the field's edge, thin length, length of the small supplies' tracks).
    -> raw (every high-priority ball's via site and layer, the joins: "join", "join_kind" "ball" | "via") or None, info with
    "small": {"paths": {ball: {"layer", "nodes", "thin" (steps before its class width; None: thin to the edge), "ok"}},
    "thin", "thin_mm", "mm"}."""
    A_, B_, C_ = SMALL_W
    M.obj = [0.0] * len(M.obj)
    lane = sterms.get("lane")
    gap = SMALL_GAP
    if lane is not None:                                     # issue 202: the sites between the thin start and the length
        C_, gap = LANE_W[1], LANE_W[2]
    for var, f_ in sterms["thin_sink"]:
        M.obj[var] += A_ * f_
    for s, z_ in (sterms.get("lane_z") or {}).items():      # issue 202: the sites the must tracks need free
        M.obj[z_] += LANE_W[0] * lane["coef"] * max(1, lane["w"].get(s, 0))
    for var, ln in sterms["thin_len"]:
        M.obj[var] += B_ * ln
    for var, ln in sterms["len"]:
        M.obj[var] += C_ * ln
    outs = [(var, 1.0) for var in list(t.values()) + list(z.values()) + list(o.values())] + [(var, 2.0) for var in zj.values()]
    gv = _low_vars(B, t, z)
    high = [(var, k) for var, k in outs if var not in gv]
    M.con(high, float(small["count"]), INF)
    if small.get("total") is not None:
        # "after_count": the low-priority balls count above everything the small level weighs (SMALL_LOW each, more than
        # every small supply thin at the edge), not as a hard row: with "at least N" HiGHS found no solution in 300 s on
        # the RK3568 copy (K207); the result says how many it kept beside N
        for var in gv:
            M.obj[var] -= SMALL_LOW
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap)
    if x is None:
        return None, info
    raw = {}
    for (n, s), var in list(a.items()) + list(y.items()) + list(ap.items()) + list(o.items()):
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": None}
    for n, var in t.items():
        if x[var] > 0.5:
            raw[n] = {"site": None, "layer": B.pad_layer}
    for (n, s, L), var in z.items():
        if x[var] > 0.5:
            raw[n] = {"site": list(s), "layer": L}
    for (lead, joiner, s), var in jb.items():
        if x[var] > 0.5:
            raw[lead] = {"site": list(s), "layer": None}
            raw[joiner] = {"site": list(s), "layer": None, "join": lead, "join_kind": "ball"}
    for (lead, joiner, s, L), var in zj.items():
        if x[var] > 0.5:
            raw[lead]["layer"] = raw[joiner]["layer"] = L
    for (lead, joiner, sl, sj, L), var in sjn.items():
        if x[var] > 0.5 and joiner in raw:
            raw[joiner]["join"], raw[joiner]["join_kind"] = lead, "via"
    if B.tie_cands or B.diag_cands:
        strip = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)): [p, q] for p, q in B.tie_cands}
        info["ties"] = sorted(strip[e] if e[0] != "d" else [e[2], e[3]] for e, var in tx.items() if x[var] > 0.5)
    paths = {}
    for L, d in sorted(sterms["layers"].items()):
        starts = [(n, q, "thin" if x[xt] > 0.5 else "wide", T) for n, q, xt, xw, T in d["sx"] if x[xt] > 0.5 or x[xw] > 0.5]
        for n, p in _small_paths(B, L, x, d["f"], starts, d["conv"], d["skeys"]).items():
            paths[n] = dict(p, layer=L)
    info["out"] = sum(1 for n, r in raw.items() if r["layer"] or (B.balls[n].kind == "via" and r["site"]))
    info["small"] = {"paths": paths, "thin": int(round(sum(x[v_] for v_, _ in sterms["thin_sink"]))),
                     "thin_mm": round(sum(x[v_] * ln for v_, ln in sterms["thin_len"]), 3),
                     "mm": round(sum(x[v_] * ln for v_, ln in sterms["len"]), 3), "count": small["count"]}
    if lane is not None:                                     # issue 202: the sites held free
        held = {s for s, z_ in sterms["lane_z"].items() if x[z_] > 0.5}
        info["small"]["lane"] = {"coef": lane["coef"], "sites": sorted(list(s) for s in held),
                                 "cost": round(sum(max(1, lane["w"].get(s, 0)) for s in held) * lane["coef"], 3)}
    return raw, info


def small_fix(B, raw, info):
    """Issue 188: the small level's result as the later solves keep it (B._small): {"balls": {ball: {"site", "layer",
    "nodes", "thin", "join", "join_kind"}}, "on_lead": the balls joined on their lead's via, "nodes": {layer: the nodes of
    the small supplies' paths}, "strips": {layer: the strips the joins to a lead's via fill}}. A path that does not reach
    the field's edge (a solve stopped at its time limit) is not kept: that ball is solved as before."""
    paths = info["small"]["paths"]
    fx = {"balls": {}, "on_lead": set(), "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set)}
    for n, b in sorted(B.balls.items()):
        if not b.small or n not in raw:
            continue
        r = raw[n]
        rec = {"site": list(r["site"]) if r["site"] else None, "layer": r["layer"], "nodes": None, "thin": None}
        if r.get("join"):
            rec["join"], rec["join_kind"] = r["join"], r["join_kind"]
        if r.get("join_kind") == "ball":
            fx["on_lead"].add(n)
        elif r.get("join_kind") == "via":
            fx["strips"][r["layer"]].add(data.join_strip(raw[r["join"]]["site"], r["site"]))
        elif r["layer"]:
            p = paths.get(n)
            if not p or not p["ok"]:
                continue
            rec["nodes"], rec["thin"] = p["nodes"], p["thin"]
            fx["nodes"][r["layer"]] |= {tuple(q) for q in p["nodes"]}
        fx["balls"][n] = rec
    for n in sorted(fx["on_lead"]):                          # a lead not kept: its joined ball neither
        if fx["balls"][n]["join"] not in fx["balls"]:
            fx["on_lead"].discard(n)
            del fx["balls"][n]
    return fx


def _wide_steps(r):
    """A fixed small supply's steps at class width: from its `thin` index on, or (issue 211, the lanes: thin stretches
    anywhere) those its `wide` list marks."""
    nd = [tuple(q) for q in r["nodes"]]
    steps = list(zip(nd, nd[1:]))
    if r.get("wide") is not None:
        return [e for e, w_ in zip(steps, r["wide"]) if w_]
    return steps[r["thin"]:]


def _small_joins(raw, sfix):
    """Issue 188: the small level's joins into a later solve's raw (a ball on its lead's via has no variable there)."""
    for n, r in sorted(sfix["balls"].items()):
        if r.get("join_kind") == "ball":
            lead = raw.get(r["join"]) or {}
            raw[n] = {"site": list(r["site"]), "layer": lead.get("layer"), "join": r["join"], "join_kind": "ball"}
        elif r.get("join_kind") in ("via", "tie") and n in raw:          # (issue 252: "tie")
            raw[n]["join"], raw[n]["join_kind"] = r["join"], r["join_kind"]


def _small_paths(B, L, x, f, starts, conv, skeys):
    """Issue 188: the small level's integral flows of layer L cut into one path per track: from its start node along its
    thin flow to the node where it turns to its class width (conv), then along that one to a rim node. The nodes hold one
    small-supply track each, so every step is the one way on. starts: [(ball, node, "thin" | "wide", tier)]. -> {ball:
    {"nodes", "thin": steps before its class width (None: thin to the edge)}}."""
    step = {}                                                # (key, node) -> [next nodes the flow goes to]
    for k in skeys:
        for (a, b2), (f1, f2) in f.get(k, {}).items():
            if x[f1] > 0.5:
                step.setdefault((k, a), []).append(b2)
            if x[f2] > 0.5:
                step.setdefault((k, b2), []).append(a)
    out = {}
    for n, q, kind, T in starts:
        thin_k, wide_k = ("sthin", B.balls[n].cls, T), ("swide", B.balls[n].cls, T)
        path, state, at, conv_at = [q], kind, q, (0 if kind == "wide" else None)
        seen = {q}
        while not B.rim_sides(L, at):
            if state == "thin" and (thin_k, at) in conv and x[conv[thin_k, at]] > 0.5:
                state, conv_at = "wide", len(path) - 1
            nxt = next((m for m in step.get((thin_k if state == "thin" else wide_k, at), []) if m not in seen), None)
            if nxt is None:
                break
            path.append(nxt)
            seen.add(nxt)
            at = nxt
        out[n] = {"nodes": [list(p) for p in path], "thin": conv_at, "ok": bool(B.rim_sides(L, at))}
    return out


# ---------------------------------------------------------------------------------------------------- the models
def place(P, B, share, limit, caps=None, banned=frozenset(), keep=None, warm=(), fix=(), quick=False, one_more=None):
    """Supply vias alone: as many plane and track balls as possible with a via. -> {ball: site}, info.

    The balls of a [[bga.<ref>.plane]] net (issue 153) count here when they have a dog-bone or a tie within their
    reach to one (`cover`), and each via of such a net up to the number its entry asks for counts half (`vias`: what
    can be had); the main model then holds both.

    Issue 76, caps (caps.Cands, the candidates of the back-side capacitors; `banned` candidate indices left out): the
    capacitors are placed in this model too, below everything above (whose gains are scaled so that one of them
    outweighs every capacitor): c[k] <= the via of its rail (of a guarded ball with `balls`) at its rail site and of
    ground at its ground site, c[k] + a via of a net its forbidden sites do not allow <= 1, a type at most its parts,
    a square of the grid at most one courtyard or stub, a via at most [caps] per_via pads; each placed capacitor
    earns [cost] cap less its own cost. The via-only balls of a capacitor's rail take part like track balls. info
    then has "caps" (the chosen candidates) and "_held" ({(site, net)}: the vias of the solution).

    Issue 186, [caps] solve = "count" (_place_count): the most capacitors first (info "caps_bound": no choice of these
    candidates places more, proven when "caps_proven"), then with that count held their cost; `warm` (candidates known to
    fit together: the last round's less what is banned) is placed first with those fixed, its count then the floor of
    the full solve and its solution kept when the full solve finds none; `fix` (candidates) must be placed."""
    M = Lp(P, "place" if caps is None else "parts")         # issue 245: the solve classes (data.NODE_RATE)
    M.group("vias, dog-bones, ties")
    site_terms = collections.defaultdict(list)
    a, u = {}, {}
    gives = {}                                               # issue 299: low-priority ball -> 1: it holds no corner here
    wv = {}                                                  # issue 220: (ball, site) -> var of a signal ball / low-priority ball
    hold = []                                                # issue 220: (var, gain) the count keeps (_place_count)
    fzb = (getattr(B, "_frozen", None) or {}).get("balls") or {}   # issue 299: level 1's frozen balls, each via a constant
    f1 = dict(getattr(B, "_fix1", None) or {}, **fzb)        # at its one site (mine_fz); issue 243: with its other balls
    mine_fz = set()
    lfix = getattr(B, "_small", None)                        # issue 211: the lanes laid before this model (small_first =
    lfix = lfix if lfix and lfix.get("free") is not None else None      # "lanes"): their vias fixed, their free sites closed
    LA = getattr(B, "_lane_alts", None) if caps is not None and (not quick or quick == "refill") and lfix is not None else None    # issue 229
    alt_of, ysel = {}, {}                                    # ball -> group with layouts; (group, i) -> selector
    ball_j = lambda al, n: any(r["opt"]["kind"] == "ball" and r["opt"]["joiner"] == n for r in al["lanes"])
    own_j = set()                                            # issue 252: a joiner on its lead's via in the plan whose
    if LA is not None:                                       # group has a tie layout (a via of its own there)
        lfix = LA["base_fix"]
        own_j = {r["opt"]["joiner"] for alts in LA["alts"].values() for al in alts for r in al["lanes"]
                 if r["opt"]["kind"] == "tie"} & set(lfix["on_lead"])
        for gid, alts in LA["alts"].items():
            for n in alts[0]["sites"]:
                alt_of[n] = gid
            row = []
            for i in range(len(alts)):
                ysel[gid, i] = M.var(integer=True, gain=-LANE_ALT_COST if i else 0.0)
                row.append((ysel[gid, i], 1.0))
            M.con(row, 1.0, 1.0)
        for (g1, i1), (g2, i2) in sorted(LA["bad"]):
            M.con([(ysel[g1, i1], 1.0), (ysel[g2, i2], 1.0)], -INF, 1.0)
    LB = (LA or {}).get("best") or {}                        # issue 247: the best-effort groups' layouts, or none
    M.tie_sites = set()                                      # issue 252: the vias only a group's tie layouts have
    for alts in list((LA or {}).get("alts", {}).values()) + list(LB.values()):
        tie_v = {(tuple(s_), B.balls[n_].net) for al in alts if al.get("tie") for n_, s_ in al["sites"].items()}
        M.tie_sites |= tie_v - {(tuple(s_), B.balls[n_].net) for al in alts if not al.get("tie") for n_, s_ in al["sites"].items()}
    best_of, bsel = {}, {}                                   # ball -> its group; (group, i) -> selector
    for gid, alts in sorted(LB.items()):
        row = []
        for i, al in enumerate(alts):
            bsel[gid, i] = ysel[gid, i] = M.var(integer=True)
            row.append((ysel[gid, i], 1.0))
            for n in al["sites"]:
                best_of[n] = gid
        # (none taken: its balls are tracks like others; issue 249 round 2: with thin witnesses one of them at least, so
        # that a way out exists beside the lanes, parts and vias)
        M.con(row, 1.0 if any(al.get("witness") for al in alts) else -INF, 1.0)
    if caps is not None:                                     # issue 76: a capacitor's via-only rail ball takes part;
        # issue 220 (A1): every via-only ball takes part (not only a rail's), with "at least one" when the count without
        # capacitors gave it a via (B._wayout, _caps); (A2) so does each high-priority signal ball that count gave a via site, and
        # each required low-priority ball the low-priority count gave one as a gain (WAYOUT_GAIN per ball): the forbid rows
        # of _place_caps then keep a part off the last site of any of them
        wo = getattr(B, "_wayout", None) or {}
        wneed, wlow = set(wo.get("high", ())), set(wo.get("low", ()))
        vneed = (getattr(B, "_via_need", None) or set()) & (wneed | wlow)     # issue 228: a via site held, hard
        # issue 252, [caps] corner_rows (and the "one more" question): a low-priority ball the count before the parts
        # gave a via keeps one of its corner sites (a part's via of another net takes none of them all), hard, per ball;
        # a ball that may leave on the pad layer from the outermost ring, or by a tie, is exempt
        corner_need = set()
        if P.caps.get("corner_rows") or one_more is not None:
            tied = {n for pq in (getattr(B, "tie_cands", None) or ()) for n in pq}
            ex_ = {n for n in wlow if n in tied or (B.pad_layer in (B.balls[n].layers or B.layers)
                                                    and B.ring(B.balls[n].c, B.balls[n].r) == 1)}
            corner_need = wlow - ex_
            if getattr(B, "_corner_said", None) != (len(corner_need), len(ex_)):     # (said again when the numbers change:
                _say("corner rows: %d low-priority balls keep a corner, %d exempt (outermost ring on the pad layer, or a tie)" % (
                    len(corner_need), len(ex_)))                 # the first placing, before the parts, has none)
                B._corner_said = (len(corner_need), len(ex_))
        for b in B.balls.values():
            if b.name in f1:                                 # issue 243: level 1's via, fixed (below)
                continue
            if b.kind == "via":
                row = []
                for s in b.sites:
                    a[b.name, s] = M.var(integer=True, gain=1.0)
                    row.append((a[b.name, s], 1.0))
                    site_terms[s].append((a[b.name, s], 1.0))
                if row:
                    M.con(row, 1.0 if b.name in wneed else -INF, 1.0)
            elif (b.name in wneed and b.kind == "signal") or b.name in wlow:
                row = []
                for s in b.sites:
                    wv[b.name, s] = M.var(integer=True)
                    row.append((wv[b.name, s], 1.0))
                    site_terms[s].append((wv[b.name, s], 1.0))
                    if b.name in wlow:
                        hold.append((wv[b.name, s], WAYOUT_GAIN))
                if row and one_more is not None and b.name in corner_need - wneed - vneed - set(one_more.get("ways", ())):
                    gives[b.name] = M.var(integer=True)      # issue 299: the count says whether it gets out all the same
                    row.append((gives[b.name], 1.0))
                if row:
                    M.con(row, 1.0 if b.name in wneed or b.name in vneed or b.name in corner_need else -INF, 1.0)
        if gives:
            M.con([(v_, 1.0) for v_ in gives.values()], -INF, float(CORNER_GIVE))
    for n in sorted(f1, key=lambda n: (len(n), n)):          # issue 243: level 1's vias (in wv: the one-sided channels,
        r = f1[n] or {}                                      # the necks and the parts' closed sites see their net):
        if r.get("site") is None or B.balls[n].kind == "track":      # round 2 (B): a via at one of its sites, any
            continue                                         # (a supply track's is its own a below)
        row = []
        for s in [r["site"]] if n in fzb else B.balls[n].sites:
            wv[n, s] = M.var(integer=True, lb=1.0 if n in fzb else 0.0)
            row.append((wv[n, s], 1.0))
            site_terms[s].append((wv[n, s], 1.0))
        if n in fzb:
            mine_fz.add(wv[n, s])
        else:
            M.con(row, 1.0, 1.0)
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
            if lfix is not None and b.name in lfix["on_lead"] and b.name not in own_j:
                continue                                     # issue 211: on its lead's via (the lanes' join)
            if b.name in f1 and not (f1[b.name] or {}).get("site"):
                continue                                     # issue 299: left by level 1, that is final (assign too)
            row = []
            for s in b.sites:
                a[b.name, s] = M.var(integer=True, gain=1.0)
                row.append((a[b.name, s], 1.0))
                site_terms[s].append((a[b.name, s], 1.0))
                if b.name in alt_of:                         # issue 229: its via where the chosen layout has it
                    alts = LA["alts"][alt_of[b.name]]        # (issue 252: not where a layout joins it on its lead's)
                    M.con([(a[b.name, s], 1.0)] + [(ysel[alt_of[b.name], i], -1.0) for i, al in enumerate(alts)
                                                   if tuple(al["sites"].get(b.name, ())) == s and not ball_j(al, b.name)], 0.0, 0.0)
                elif lfix is not None and b.name in lfix["balls"]:     # issue 211: its via where its lane starts
                    M.lb[a[b.name, s]] = M.ub[a[b.name, s]] = 1.0 if tuple(lfix["balls"][b.name]["site"]) == s else 0.0
            M.con(row, -INF, 1.0)
    more = more_keys(B, caps, banned) if caps is not None and P.caps.get("more_vias") else None
    tv = _more_track(M, B, more, a, site_terms, f1) if more is not None else {}      # issue 252 (more vias)
    ow = _own_vars(M, P, B, caps, banned, site_terms) if caps is not None else {}    # issue 295 (a part's own vias)
    on_best = collections.defaultdict(list)                  # issue 247: a joiner on its lead's via in a layout
    for n in sorted(own_j):                                  # (issue 252: a required group's, with a tie layout)
        gid = alt_of[n]
        on_best[n] += [ysel[gid, i] for i, al in enumerate(LA["alts"][gid]) if ball_j(al, n)]
    for (gid, i), y_ in sorted(bsel.items()):
        al = LB[gid][i]
        ball_join = {r["opt"]["joiner"] for r in al["lanes"] if r["opt"]["kind"] == "ball"}
        for n, s_ in sorted(al["sites"].items()):
            if n in ball_join:                               # no via of its own then
                on_best[n].append(y_)
                M.con([(y_, 1.0)] + [(v_, 1.0) for (m_, _s), v_ in a.items() if m_ == n], -INF, 1.0)
            elif (n, tuple(s_)) in a:
                M.con([(y_, 1.0), (a[n, tuple(s_)], -1.0)], -INF, 0.0)
            else:
                M.ub[y_] = 0.0
    by = collections.defaultdict(list)
    for (name, s), v in a.items():
        if B.balls[name].kind == "plane":
            by[s, B.balls[name].net].append((v, 1.0))
    for key, terms in by.items():
        M.con(terms + [(u[key], -float(share))], -INF, 0.0)
    pol = [b for b in B.balls.values() if b.kind == "plane" and b.policy is not None]
    cov, m, need = {}, {}, need_vias(B)
    ap, tx = {}, {}
    if pol:
        ap, tx, cover = _policy(M, B, pol, site_terms, u, more=more)
        for b in pol:
            cov[b.name] = M.var(integer=True, gain=1.0)
            M.con([(cov[b.name], 1.0)] + [(var, -k) for var, k in cover[b.name]], -INF, 0.0)
        for net, (_, want) in need.items():                  # issue 267: per net, its vias that carry an assigned
            if want:                                         # dog-bone (a part's more via never counts)
                m[net] = M.var(ub=float(want), gain=0.5)
                M.con([(m[net], 1.0)] + [(var, -c) for var, c in _own_terms(M, B, u, ap, net, more)], -INF, 0.0)
        _keep_off(M, B, tx, site_terms, u)
        _diagonals(M, B, tx, site_terms, u)
    lmid = lane_mids(B, lfix) if lfix is not None else set()     # issue 226
    for s, terms in site_terms.items():
        M.group("one via a site, none on a lane's free site", s)
        M.con(terms, -INF, 0.0 if lfix is not None and (s in lfix["free"] or s in lmid) else 1.0)
    if fzb:                                                  # issue 299
        _frozen_rows(M, B, site_terms, mine_fz, tx, _bones(B, a, wv, ap, tv))
    M.group("lanes, channels, parts")
    if LA is not None:                                       # issue 229: a layout's free sites only when it is chosen
        for (gid, i), y in sorted(ysel.items()):
            al = (LA["alts"].get(gid) or LB[gid])[i]
            for s in sorted(set(al["free"]) | lane_mids(B, {"nodes": al["nodes"], "free": al["free"]}), key=str):
                if site_terms.get(s) and not (s in lfix["free"] or s in lmid):
                    M.con(site_terms[s] + [(y, 1.0)], -INF, 1.0)
    if LB:                                                   # issue 247: two lanes never share a lattice point; a strip one
        items = {k_: (LA["alts"].get(k_[0]) or LB[k_[0]])[k_[1]] for k_ in ysel}    # closes is no other's edge
        for k_, al in items.items():
            if "edges" not in al:                            # (a required group's layout)
                g_ = LA["groups"][k_[0]]
                al.update(lanes.shape(B, g_, al))
        cl_, pr_ = lanes.choice_rows(items)
        for keys_ in cl_:
            M.con([(ysel[k_], 1.0) for k_ in keys_], -INF, 1.0)
        for k1, k2 in pr_:
            M.con([(ysel[k1], 1.0), (ysel[k2], 1.0)], -INF, 1.0)
        M.lane_rows = {"layouts": len(bsel), "cliques": len(cl_), "pairs": len(pr_)}
    _one_side(M, B, site_terms, u, a, wv, tv, ow)            # issue 196 (issue 252: tv, the small supplies' more vias)
    if caps is None:
        _neck_pairs(M, B, site_terms, u, u, a, wv)           # issue 213
    for p_, q_ in B.clash:                                   # issue 161: an outward via and a via too near it
        if site_terms.get(p_) and site_terms.get(q_):
            M.con(site_terms[p_] + site_terms[q_], -INF, 1.0)
    if not a and not pol:
        return {}, {"vars": 0, "cons": 0, "seconds": 0.0, "status": 0, "message": "no supply ball"}
    cv, gap = {}, 0.5
    if caps is not None:
        # issue 76, lexicographic: what the placing model without capacitors reached (keep = its {ball: site} and info)
        # is held as constraints (the same balls with a via, the same [[plane]] balls reached, each net at least its
        # vias), the sites free; the objective is the capacitors alone (one model with both, the supply gains scaled
        # above them, stopped at 120 s on the RK3568 SoC with 1 capacitor and 44 supply balls fewer: K158)
        got0, info0 = keep
        for name in sorted(got0):
            row = [(var, 1.0) for (n, s), var in a.items() if n == name]
            if row:
                M.con(row + [(y_, 1.0) for y_ in on_best.get(name, ())], 1.0, INF)     # (issue 247: or on its lead's via)
        for n in info0.get("cover", []):
            if n in cov:
                M.lb[cov[n]] = 1.0
        for net, k in (info0.get("vias") or {}).items():
            if net in m:
                M.lb[m[net]] = float(k)
        M.obj = [0.0] * len(M.obj)
        cv, held = _place_caps(M, P, B, caps, banned, a, u, ap, wv, tv, ow)
        M.via_at = u                                         # issue 309: (site, net) -> a via there (parts.hooks)
        if more is not None:                                 # issue 252: a more via only where a part's pad uses it
            _more_used(M, B, caps, cv, tv)
        req, rsel = {}, {}                                   # issue 252: the required lanes too (a part never closes
        for k_ in ysel:                                      # one of their edges; only the best-effort ones had the row)
            if k_ not in bsel and LA is not None and k_[0] in LA["alts"]:
                al = LA["alts"][k_[0]][k_[1]]
                if "edges" not in al:
                    al.update(lanes.shape(B, LA["groups"][k_[0]], al))
                req[k_], rsel[k_] = al, ysel[k_]
        for n_, r_ in sorted((lfix or {}).get("balls", {}).items()):     # ... and the fixed ones (no layouts to choose)
            if (r_.get("nodes") and r_.get("layer") == caps.layer and n_ not in alt_of and n_ not in best_of
                    and not B.balls[n_].plan_only):
                nd = [tuple(q) for q in r_["nodes"]]
                k_ = ("fixed", n_)
                req[k_] = {"edges": {caps.layer: {(min(p, q), max(p, q)) for p, q in zip(nd, nd[1:])}}, "sites": {n_: r_["site"]}}
                rsel[k_] = M.var(lb=1.0, ub=1.0)
        if req:                                              # (its pairs are not the best-effort ones _lane_conf reads)
            n0_ = len(M.__dict__.setdefault("lane_part_pairs", []))
            _lane_parts(M, B, caps, cv, req, rsel)
            del M.lane_part_pairs[n0_:]
        if bsel:                                             # issue 247: a lane on the parts' layer and a part that closes
            _lane_parts(M, B, caps, cv, {k_: LB[k_[0]][k_[1]] for k_ in bsel}, bsel)    # one of its edges
            M.lane_val = [(bsel[k_], LB[k_[0]][k_[1]]["value"]) for k_ in sorted(bsel)]
            M.lane_groups = {gid: [(bsel[gid, i], al["value"]) for i, al in enumerate(alts)] for gid, alts in sorted(LB.items())}
            M.lane_conf = _lane_conf(B, caps, cv, LB, bsel, getattr(M, "lane_part_pairs", []))
        if getattr(caps, "lazy", False):                     # issue 229: the parts' clashes as rows when a solution has them
            _lazy_hooks(M, caps, cv, set(fix), held)
        _corridor_cost(M, B, lambda s_: site_terms.get(s_, []), P.cost["corridor"])     # issue 226: with the parts' cost
        M.hold = hold                                        # issue 220: the low-priority balls' gains, kept in the count
        M.hold_top = WAYOUT_GAIN * len(wlow)
        gap = CAP_GAP
        _neck_pairs(M, B, site_terms, u, u, a, wv, tv, ow) # issue 213
    if caps is not None:                                     # issue 186: the count first, then the cost
        if one_more is None and not quick and not fix:       # issue 299: the balls and way-out sites the counts keep
            _handed(B, check_held(M, B, {"via": [a, wv, ap, tv], "net": [u], "tie": [tx]}), None, "the placing model with the parts")
        if one_more is not None:                             # issue 252: the "one more" question (_one_more)
            M.one_more = one_more
            quick = "one_more"
            for X in one_more.get("ways", ()):               # a ball an earlier answer lost: one of its via sites free
                bx = B.balls[X]                              # of other nets' vias and of parts that close it for its net
                fs = []
                for s_ in bx.sites:
                    f_ = M.var(integer=True)
                    fs.append((f_, 1.0))
                    for (s2, net_), vs in held.items():
                        if tuple(s2) == tuple(s_) and net_ != bx.net:
                            for v_ in vs:
                                M.con([(f_, 1.0), (v_, 1.0)], -INF, 1.0)
                    for k_, v_ in cv.items():
                        fb_ = caps.cands[k_]["forbid"].get(tuple(s_))
                        if fb_ is not None and bx.net not in fb_:
                            M.con([(f_, 1.0), (v_, 1.0)], -INF, 1.0)
                if fs:
                    M.con(fs, 1.0, INF)
            for X in one_more.get("lanes", ()):              # a small supply an earlier answer lost: a lane of its
                g_ = best_of.get(X)                          # group laid (a witness is no lane)
                ys_ = [(bsel[g_, i], 1.0) for i, al in enumerate(LB.get(g_, [])) if not al.get("witness") and (g_, i) in bsel] \
                    if g_ is not None else []
                if ys_:
                    M.con(ys_, 1.0, INF)
            for ks_ in one_more.get("blocks", ()):           # ... and not all of the parts that took its way together
                ks_ = [k_ for k_ in ks_ if k_ in cv]
                if ks_:
                    M.con([(cv[k_], 1.0) for k_ in ks_], -INF, float(len(ks_) - 1))
        x, info = _place_count(M, P, cv, limit, warm, fix, caps, quick)
        if getattr(caps, "lazy", False) and getattr(M, "lazy_stats", None):     # issue 229: the lazy rows, summed up
            acc = caps.__dict__.setdefault("lazy_total", {"models": 0, "calls": 0, "rounds": 0, "rows": 0, "seconds": 0.0,
                                                          "fixed": 0, "max_rounds": 0, "cons_last": 0})
            st = M.lazy_stats
            acc["models"] += 1
            for k_ in ("calls", "rounds", "rows", "fixed"):
                acc[k_] += st[k_]
            acc["seconds"] = round(acc["seconds"] + st["seconds"], 1)
            acc["max_rounds"] = max(acc["max_rounds"], st["max_rounds"])
            acc["cons_last"] = len(M.lo)
            info["lazy"] = dict(st)
        rp = getattr(M, "repairs", None)
        if rp is not None:                                   # issue 309
            fb = caps.__dict__.get("feedback") or {}
            _say("refused sets: %d of %d solutions repaired nearby, %d solves, %.0f s; %d rows in all now" % (
                rp["ok"], rp["tried"], rp["solves"], rp["seconds"], len(getattr(caps, "_refused", ()))))
            fb["repair tried"] += rp["tried"]
            fb["repair ok"] += rp["ok"]
    else:
        _handed(B, check_held(M, B, {"via": [a, wv, ap, tv], "net": [u], "tie": [tx]}), None, "the placing model without parts")
        x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap)
    got = {name: s for (name, s), v in a.items() if x is not None and x[v] > 0.5}
    if gives:
        info["corner_gave"] = sorted(n for n, v in gives.items() if x is not None and x[v] > 0.5)
    pick = {}
    if LA is not None and x is not None:                     # issue 229: the layouts chosen; the plan follows them
        pick = {gid: next(i for i in range(len(alts)) if x[ysel[gid, i]] > 0.5) for gid, alts in LA["alts"].items()}
        PL_ = types.SimpleNamespace(B=B, groups=LA["groups"])
        B._small, B._lane_record = lanes.apply_alts(PL_, LA["fix"], LA["record"], LA["alts"], pick)
        if LB:                                               # issue 247: the best-effort layouts taken, or none
            pick_b = {gid: next((i for i in range(len(alts)) if x[ysel[gid, i]] > 0.5), None) for gid, alts in LB.items()}
            if LA.get("refill"):                             # issue 249: the groups refilled after the back-off
                lanes.apply_choice(B, LA["groups"], B._small, B._lane_record, LB, pick_b)
                info["refill_pick"] = {gid: i for gid, i in pick_b.items() if i is not None}
            else:
                lanes.apply_choice(B, LA["groups"], B._small, B._lane_record, LB, pick_b,
                                   dict(LA.get("choose") or {}, model=getattr(M, "lane_rows", None), steps=info.get("lanes")))
                B._lane_layouts = {"best": LB, "groups": LA["groups"]}    # issue 249: for the back-off and the refill
        B._lane_choice = {"chosen": {str(k): v for k, v in sorted(pick.items()) if v},
                          "layouts": {str(k): len(v) for k, v in sorted(LA["alts"].items())},
                          "groups": {str(k): LA["alts"][k][0]["recs"][0]["lead"] for k in sorted(LA["alts"])}}
        B._lane_alts = None                                  # decided with the parts; the back-off keeps it
        lfix = B._small
    for n in sorted(lfix["on_lead"]) if lfix is not None and x is not None else ():      # issue 211: on its lead's via
        if lfix["balls"][n]["join"] in got:
            got[n] = tuple(lfix["balls"][n]["site"])
    if pol:
        info["cover"] = sorted(n for n, var in cov.items() if x is not None and x[var] > 0.5)
        info["vias"] = {net: min(want, sum(1 for (s, nn), var in u.items() if nn == net and x is not None and x[var] > 0.5)
                                 if more is None else _own_count(x, ap, B, net))      # issue 267
                        for net, (_, want) in need.items()}
    if caps is not None:
        info["caps"] = sorted(k for k, var in cv.items() if x is not None and x[var] > 0.5)
        info["_held"] = {key for key, vs in held.items() if x is not None and any(x[v] > 0.5 for v in vs)}
    if more is not None and x is not None:                   # issue 252: the more vias taken, [ball, site]
        info["more_vias"] = sorted([n, list(s)] for (n, s), var in list(tv.items()) + list((getattr(M, "more_bones", None) or {}).items())
                                   if x[var] > 0.5)
        info["_bones"] = {n: list(s) for (n, s), var in ap.items() if x[var] > 0.5}
    return got, info


def more_vias_of(B, raw):
    """Issue 252, [caps] more_vias: the vias the placed parts need (B.cap_fix "must") that no ball's own via holds, each
    joined on the pad layer by the half-diagonal to a ball of its net at one of the site's corners (the models kept one
    such ball's more dog-bone or more via there: _policy, _more_track). The ball: the one of the net with the fewest such
    joins so far, then by row and column. -> [{"ball", "site", "net"}]."""
    own = {(tuple(r["site"]), B.balls[n].net) for n, r in raw.items() if r.get("site") and n in B.balls}
    out, n_of = [], collections.Counter()
    for s, net in sorted(B.cap_fix["must"]):
        if (s, net) in own or len(s) != 2 or (s, net) in B.cap_fix.get("own", ()):     # (issue 295: a part's own via)
            continue
        cand = [b for b in B.balls.values() if b.net == net and b.may_more(s)]     # issue 268: the one rule
        if not cand:
            continue
        b = min(cand, key=lambda b_: (n_of[b_.name], b_.r, b_.c))
        n_of[b.name] += 1
        out.append({"ball": b.name, "site": list(s), "net": net})
    return out


def own_vias_of(B, raw):
    """Issue 295: the ground vias of the placed ground = "own" parts (B.cap_fix "own") that no ball's own via holds:
    a via of the part's own, joined to no ball (the main model's own 0/1 there, _fix_caps). -> [{"site", "net"}]."""
    fix = getattr(B, "cap_fix", None) or {}
    if not fix.get("own"):
        return []
    held = {(tuple(r["site"]), B.balls[n].net) for n, r in raw.items() if r.get("site") and n in B.balls}
    return [{"site": list(s), "net": net} for s, net in sorted(fix["own"]) if (s, net) not in held]


def more_keys(B, C, banned=frozenset()):
    """Issue 252, [caps] more_vias: the (site, net) keys some part's pad may use (its supply and its ground via), of the
    candidates not banned: where the placing model offers a more via (never on a net of a pair or a [[group]]:
    caps.more_nets)."""
    out = set()
    ok = caps.more_nets(B, C)
    for t_i, T in enumerate(C.types):
        for k in T["cands"]:
            if k in banned:
                continue
            r = C.cands[k].get("_grid") or C.cands[k]
            if r["rail"]["site"] is not None and T["rail"] in ok:
                out.add((tuple(r["rail"]["site"]), T["rail"]))
            if T["gnd"] in ok and not T.get("own"):          # issue 295: an own type's ground via is its own instead
                out.add((tuple(r["gnd"]["site"]), T["gnd"]))
    return out


def _own_vars(M, P, B, C, banned, site_terms):
    """Issue 295, the placing model: per (site, ground net) some candidate of a ground = "own" type (caps.py "own") may
    stand on, a 0/1 "a via of the part's own stands there" (a via at that site: site_terms; its cost [cost] cap_own and
    "only with a part of such a type on it" are _place_caps' rows, after place zeroes the objective). -> {(site, net):
    var}; {} without such a type."""
    ow = {}
    if C is None or not any(T.get("own") for T in C.types):
        return ow
    for T in C.types:
        if not T.get("own"):
            continue
        for k in T["cands"]:
            if k in banned:
                continue
            r = C.cands[k].get("_grid") or C.cands[k]
            key = (tuple(r["gnd"]["site"]), T["gnd"])
            if key not in ow:
                ow[key] = M.var(integer=True)
                site_terms[key[0]].append((ow[key], 1.0))
    return ow


def _more_track(M, B, more, a, site_terms, f1=()):
    """Issue 252, [caps] more_vias: a net with a part's pad on it (the keys `more`, more_keys) may have a via more at a
    corner site of one of its balls, joined to it on the pad layer by the half-diagonal (as a dog-bone), where that pad
    uses it (_more_used); a [[plane]] net's are its balls' more dog-bones (_policy). -> {(ball, site): var}; each is a via
    there (site_terms), never at its ball's own via site."""
    tv = {}
    for b in sorted(B.balls.values(), key=lambda b_: (b_.r, b_.c)):
        if (b.kind == "plane" and b.policy is not None) or b.name in f1:
            continue
        for s in b.sites:
            if (s, b.net) in more and b.may_more(s):        # issue 268: Ball.may_more, the product's rule too
                tv[b.name, s] = M.var(integer=True)
                site_terms[s].append((tv[b.name, s], 1.0))
                if (b.name, s) in a:
                    M.con([(tv[b.name, s], 1.0), (a[b.name, s], 1.0)], -INF, 1.0)
    return tv


MORE_TIE = 1e-3       # issue 268: [cost] units, what all more vias of a main model cost together (a tie-break)


def _more_tie(M, tv, capacity):
    """Issue 268, [caps] more_vias: among solutions of equal cost the main model takes the fewest more vias (the
    plane balls' more dog-bones, M.more_bones, and the other balls' more vias, tv), so that a ball's own via stands on
    a part's site when it can (J8 / J9: AH27's own via elsewhere and a more via on the part's site cost the same). All
    of them together cost MORE_TIE, less than any [cost] term (the cheapest, length, is 0.1 per mm of track); not in a
    counting solve (`capacity`: no costs there)."""
    vs = sorted(list((getattr(M, "more_bones", None) or {}).values()) + list(tv.values()))
    if capacity or not vs:
        return
    for var in vs:
        M.gain(var, -MORE_TIE / len(vs))


def _more_used(M, B, C, cv, tv):
    """Issue 252: a more via (a plane ball's more dog-bone, M.more_bones, or a small supply's, tv) only where a placed
    part's pad uses that via (its supply or its ground site)."""
    at = collections.defaultdict(list)
    for k, var in cv.items():
        r = C.cands[k].get("_grid") or C.cands[k]
        T = C.types[r["type"]]
        if r["rail"]["site"] is not None:
            at[tuple(r["rail"]["site"]), T["rail"]].append((var, -1.0))
        at[tuple(r["gnd"]["site"]), T["gnd"]].append((var, -1.0))
    for (n, s), var in sorted(list((getattr(M, "more_bones", None) or {}).items()) + list(tv.items())):
        M.con([(var, 1.0)] + at.get((s, B.balls[n].net), []), -INF, 0.0)


def _lane_conf(B, C, cv, LB, bsel, part_pairs):
    """Issue 247: per best-effort selector what stands in its way, for the lanes' neighbourhoods (_place_lanes): {var:
    {"parts": candidates whose via is on one of its sites (its vias, the sites it keeps free), that close its via's site
    to its net, or that close an edge of its way (part_pairs), "lanes": the other groups' selectors that share a lattice
    point with it or put a via where it keeps one free (or the other way round)}}."""
    out = {bsel[k_]: {"parts": set(), "lanes": set()} for k_ in bsel}
    at_site = collections.defaultdict(set)
    for k in cv:
        r = C.cands[k].get("_grid") or C.cands[k]
        for side in ("gnd", "rail"):
            if r[side]["site"] is not None:
                at_site[tuple(r[side]["site"])].add(k)
    via_at, free_at, node_at = collections.defaultdict(set), collections.defaultdict(set), collections.defaultdict(set)
    for k_, y in bsel.items():
        al = LB[k_[0]][k_[1]]
        for n, s_ in al["sites"].items():
            via_at[tuple(s_)].add(k_)
            for k in at_site.get(tuple(s_), ()):
                r = C.cands[k].get("_grid") or C.cands[k]
                if not any(tuple(r[sd]["site"] or ()) == tuple(s_) and C.types[r["type"]][sd] == B.balls[n].net for sd in ("gnd", "rail")):
                    out[y]["parts"].add(k)
        for s_ in al["free"]:
            free_at[tuple(s_)].add(k_)
            out[y]["parts"] |= at_site.get(tuple(s_), set())
        for L, ns in al["nodes"].items():
            for q in ns:
                node_at[L, tuple(q)].add(k_)
    for k in cv:                                             # a part that closes a layout's via site to its net
        r = C.cands[k].get("_grid") or C.cands[k]
        for q, allowed in r["forbid"].items():
            for k_ in via_at.get(tuple(q), ()):
                n_ = next(n for n, s_ in LB[k_[0]][k_[1]]["sites"].items() if tuple(s_) == tuple(q))
                if B.balls[n_].net not in allowed:
                    out[bsel[k_]]["parts"].add(k)
    for k, y in part_pairs:
        out[y]["parts"].add(k)
    cen = {k: tuple((C.cands[k].get("_grid") or C.cands[k])["centre"]) for k in cv}
    grid = collections.defaultdict(list)                     # the parts' centres in squares of LANE_RADIUS
    for k, (cx, cy) in cen.items():
        grid[int(math.floor(cx / LANE_RADIUS)), int(math.floor(cy / LANE_RADIUS))].append(k)
    for k_, y in bsel.items():
        al = LB[k_[0]][k_[1]]
        pts = [B.xy(*q) for ns in al["nodes"].values() for q in ns] + [B.via_xy(tuple(s_)) for s_ in al["sites"].values()]
        near = set()
        for px, py in pts:
            gx, gy = int(math.floor(px / LANE_RADIUS)), int(math.floor(py / LANE_RADIUS))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for k in grid.get((gx + dx, gy + dy), ()):
                        if math.hypot(cen[k][0] - px, cen[k][1] - py) <= LANE_RADIUS:
                            near.add(k)
        out[y]["near"] = near
    for k_, y in bsel.items():
        al = LB[k_[0]][k_[1]]
        near = set()
        for s_ in al["sites"].values():
            near |= via_at[tuple(s_)] | free_at[tuple(s_)]
        for s_ in al["free"]:
            near |= via_at[tuple(s_)]
        for L, ns in al["nodes"].items():
            for q in ns:
                near |= node_at[L, tuple(q)]
        out[y]["lanes"] = {bsel[j] for j in near if j[0] != k_[0]}
    return out


def _lane_parts(M, B, C, cv, items, ysel):
    """Issue 247: a best-effort layout on the parts' copper layer and a part candidate whose pads, stubs or body come
    nearer one of its lattice edges than the lane's half width, the clearance and the stand-off (caps._edges with the
    lane's width instead of the thin track's) are not both taken: one row per such part and edge, the part and the
    layouts through that edge (they share its points, so at most one of them anyway)."""
    from Tools.KiCadDesignTools.planning.fanout import caps as caps_
    L = C.layer
    by_w = collections.defaultdict(lambda: collections.defaultdict(list))     # width -> edge -> selectors
    for key, al in sorted(items.items()):
        w_ = round(B.track if al.get("witness") else max(B.balls[n].width or B.track for n in al["sites"]), 4)
        for e in sorted((al.get("edges") or {}).get(L, ())):
            by_w[w_][e].append(ysel[key])
    if not by_w or getattr(C, "_edge_ctx", None) is None:
        return 0
    edge_at, pitch, track_keep, body_keep = C._edge_ctx
    xs = [B.xy(*e[i]) for w_ in by_w for e in by_w[w_] for i in (0, 1)]
    box = (min(p[0] for p in xs) - 2.0, min(p[1] for p in xs) - 2.0, max(p[0] for p in xs) + 2.0, max(p[1] for p in xs) + 2.0)
    seen, n_ = set(), 0
    pairs = M.__dict__.setdefault("lane_part_pairs", [])
    for k, var in sorted(cv.items()):
        r = C.cands[k].get("_grid") or C.cands[k]
        cx, cy = r["centre"]
        if not (box[0] <= cx <= box[2] and box[1] <= cy <= box[3]):
            continue
        for w_, at in sorted(by_w.items()):
            extra = max(0.0, (w_ - B.track) / 2)
            es = r["edges"] if extra <= 1e-9 else caps_._edges(r, edge_at, pitch, track_keep + extra, body_keep + extra)
            for e in es:
                ys = at.get((min(tuple(e[0]), tuple(e[1])), max(tuple(e[0]), tuple(e[1]))))
                if ys and (var, tuple(ys)) not in seen:
                    seen.add((var, tuple(ys)))
                    M.con([(var, 1.0)] + [(y, 1.0) for y in ys], -INF, 1.0)
                    pairs += [(k, y) for y in ys]
                    n_ += 1
    M.lane_parts = n_
    return n_


WAYOUT_GAIN = 100.0     # issue 220: a required low-priority ball's via site in the placing model's count (a part weighs 1-2)
LANE_ALT_COST = 2.0     # issue 229: a lane layout other than the plan's first ([cost] units, a part is [cost] cap)
CAP_GAP = 1.0           # issue 76: the placing model's gap with capacitors ([cost] units: a capacitor is 250)
WARM_TIME = 30.0        # issue 186: at most this long for the warm start (the last round's capacitors fixed)


LNS_TIME = 30.0         # issue 186: seconds of one neighbourhood solve
LNS_RADIUS = 2.0        # issue 186: mm, the placed capacitors this near a short type's candidates are freed
LNS_FREE = 15           # issue 186: a type's neighbourhood with more placed capacitors than this is not solved whole
LNS_PER_TYPE = 8        # issue 186: insertions tried per short type (its cheapest candidates, at least a pitch apart)
LNS_TRIES = 40          # issue 186: neighbourhood solves at most (per placing model)
LNS_BUDGET = 360.0      # issue 186: seconds of all neighbourhood solves of one placing model together (228: 180 -> 360)
LNS_FACTOR = 6.0        # issue 186: ... and at most this many times the placing model's limit (issue 228: 2 -> 6)
LNS_WIDE = 1.5          # issue 228: the radius of the wider neighbourhoods tried once the small ones are stuck
POLISH_BUDGET = 120.0   # issue 186: seconds of all cost windows together
CULPRIT_BUDGET = 180.0  # issue 186: seconds of one lost ball's culprit search
CULPRIT_LIMIT = 60.0    # issue 186: seconds of one counting solve in the culprit search
ROUND_TIME = 60.0       # issue 186: seconds of each solve of a round's placing model (the other parts held)
LOCAL_BUDGET = 8.0      # issue 186: the "local" back-off (placing included) in [solve] cap_time units
LOW_TIME = 2.0        # issue 186: a low-priority count in the "local" back-off, in cap_time units
POLISH_WINDOW = 3.0     # issue 186: mm, the squares the cost is solved in when the whole cost solve found nothing


def _neighbourhood(M, C, cv, keys, best, n_of, fixed_solve, limit, fix):
    """Issue 186 (L): for each type that has fewer placed than parts: (1) every placed capacitor farther than
    LNS_RADIUS from all its candidates fixed, the rest free, the count solved again, when that frees at most LNS_FREE;
    (2) insertions: one of its candidates placed by force, the placed capacitors within reach of it (LNS_RADIUS beyond
    its courtyard's half diagonal) free, the others fixed, LNS_PER_TYPE candidates spread over the type. A better count
    is kept and the types are gone through again; at most LNS_TRIES solves. HiGHS's time limit does not hold in its
    presolve of a large neighbourhood (84 s against 30 on the RK3568 SoC's widened model): hence the small ones."""
    tries = 0
    tried = set()
    hyp = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1])
    t0 = now(M.P)                                            # (issue 245: nominal seconds with [solve] limit = "nodes")
    budget = min(LNS_BUDGET, LNS_FACTOR * limit)            # issue 186: twice the placing model's limit at most
    radius, nfree, wide = LNS_RADIUS, LNS_FREE, False
    while True:
        if not (tries < LNS_TRIES * (2 if wide else 1) and now(M.P) - t0 < budget):
            if tries < LNS_TRIES * (2 if wide else 1):
                _trace("clock neighbourhoods: %.0f s of %.0f spent after %d tries" % (now(M.P) - t0, budget, tries))
            break
        ch = [k for k in keys if best[0][cv[k]] > 0.5]
        n_t = collections.Counter(C.cands[k]["type"] for k in ch)
        short = [t for t, T in enumerate(C.types) if any(k in cv for k in T["cands"]) and n_t[t] < len(T["refs"])]
        better = False
        trials = []                                          # (type, freed, forced)
        for t in short:
            mine = [k for k in C.types[t]["cands"] if k in cv]
            free = frozenset(k for k in ch if k not in fix and min(hyp(C.cands[k]["centre"], C.cands[j]["centre"]) for j in mine) <= radius)
            if len(free) <= nfree:
                trials.append((t, free, None))
            picked = []
            ts = getattr(M, "tie_sites", None) or set()     # issue 252: a part on a tie layout's via first (the layout
            on_tie = lambda k: bool(ts) and C.cands[k]["rail"]["site"] is not None and \
                (tuple(C.cands[k]["rail"]["site"]), C.types[C.cands[k]["type"]]["rail"]) in ts     # free in the solve)
            for k in sorted(mine, key=lambda k: (not on_tie(k), C.cands[k]["cost"], k)):
                if len(picked) >= LNS_PER_TYPE:
                    break
                if all(hyp(C.cands[k]["centre"], C.cands[j]["centre"]) >= 0.65 for j in picked):
                    picked.append(k)
            for k in picked:
                court = C.cands[k]["court"]
                reach = max(hyp(C.cands[k]["centre"], p) for p in court) + radius
                trials.append((t, frozenset(j for j in ch if j not in fix and hyp(C.cands[j]["centre"], C.cands[k]["centre"]) <= reach), k))
        for t, free, k in trials:
            if (t, free, k) in tried:
                continue
            tried.add((t, free, k))
            tries += 1
            keep_ = [j for j in ch if j not in free] + ([k] if k is not None else [])
            x_, i_ = fixed_solve(keep_, min(limit, LNS_TIME), "neighbourhood %d%s" % (t, "" if k is None else " at %d" % k))
            if x_ is not None and n_of(x_) > n_of(best[0]):
                best, better = (x_, i_), True
                break
            if tries >= LNS_TRIES * (2 if wide else 1) or now(M.P) - t0 >= budget:
                if tries < LNS_TRIES * (2 if wide else 1):
                    _trace("clock neighbourhoods: %.0f s of %.0f spent after %d tries" % (now(M.P) - t0, budget, tries))
                break
        if not better and not wide and short:
            # issue 228: stuck short with the small neighbourhoods: once more with wider ones (LNS_WIDE times the
            # radius, twice the parts freed; RK3568 copy: 58 -> 59 of 63)
            radius, nfree, wide = LNS_RADIUS * LNS_WIDE, LNS_FREE * 2, True
            continue
        if not better:
            break
    return best


def _packed(M, cv, keys, limit, seed, threads, steps):
    """Issue 186 (S), a function of its own for issue 247: the supply vias of the model without capacitors (every
    capacitor off), then those held and the capacitors alone packed on them. -> (x, info) or None."""
    best = None
    capv = {cv[k] for k in keys}
    old_ub = {v: M.ub[v] for v in capv}
    for v in capv:
        M.ub[v] = 0.0
    x0, i0 = M.solve(min(limit, WARM_TIME), seed, threads, 0.5, hard=True, step="supply")
    if i0["status"] == 2:                                    # issue 228 (K285): HiGHS's presolve called it infeasible
        steps.append(dict(i0, step="supply"))                # with this objective (feasible with none): once more
        x0, i0 = M.solve(min(limit, WARM_TIME), seed, threads, 0.5, hard=True, presolve=False, step="supply")     # without it
        i0 = dict(i0, presolve=False)
    for v, ub in old_ub.items():
        M.ub[v] = ub
    steps.append(dict(i0, step="supply"))
    if x0 is not None:
        old = {}
        for v in range(len(M.lb)):
            if v not in capv:
                old[v] = (M.lb[v], M.ub[v])
                val = float(round(x0[v])) if M.integ[v] else float(x0[v])
                M.lb[v] = M.ub[v] = min(max(val, M.lb[v]), M.ub[v])
        xs, is_ = M.solve(min(limit, WARM_TIME * 2), seed, threads, 0.5, hard=True, step="packed")
        for v, (lb, ub) in old.items():
            M.lb[v], M.ub[v] = lb, ub
        steps.append(dict(is_, step="packed on the supply vias"))
        if xs is not None:
            best = (xs, is_)
    return best


def _place_count(M, P, cv, limit, warm=(), fix=(), C=None, quick=False):
    """Issue 186, [caps] solve = "count": the placing model with capacitors in two objectives. (W) with `warm` given:
    those candidates fixed, the count of the others: a solution to start from (HiGHS through scipy takes no start
    point, and a floor row "at least W's count" kept the full solve from finding any solution in 120 s on the RK3568
    SoC: docs/tools.md K170). (A) the count of capacitors (gap half a capacitor: proven when it stops before the time
    limit; its dual bound is the bound). (L) _neighbourhood from the better of W and A. (B) that count held, the
    objective as issue 76 had it (cap less each one's cost); when B finds nothing in time (P) the same cost is solved
    in squares of POLISH_WINDOW, the capacitors outside fixed, each better one kept.
    -> x, info (as Lp.solve: the parts' seconds added up; "caps_count", "caps_bound", "caps_proven", "caps_steps")."""
    seed, threads = P.solve["seed"], P.solve["threads"]
    cost_obj = list(M.obj)
    keys = sorted(cv)
    wk = {k: (C.types[C.cands[k]["type"]].get("weight", 1.0) if C is not None else 1.0) for k in keys}   # issue 216
    stay = getattr(C, "_stay", None) or {}                   # issue 232 neighbours: a freed part where it stood (a tie-break)
    for k in keys:
        if k in stay:
            wk[k] += stay[k]
    cgap = min(0.5, 0.5 * min(stay.values())) if stay else 0.5      # (the count's gap below that tie-break)
    count = [(cv[k], wk[k]) for k in keys]
    M.obj = [0.0] * len(M.obj)
    for k in keys:
        M.obj[cv[k]] = -wk[k]
    hold = getattr(M, "hold", None) or []                   # issue 220: the low-priority balls' via sites, above every part
    for var, g in hold:
        M.obj[var] = -g
    saved = {}
    for k in fix:
        if k in cv:
            saved.setdefault(cv[k], M.lb[cv[k]])
            M.lb[cv[k]] = 1.0
    steps, best = [], None
    n_of = lambda x: sum(1 for k in keys if x[cv[k]] > 0.5)
    vc_of = lambda x: sum(wk[k] for k in keys if x[cv[k]] > 0.5)     # issue 216: the weighted count (n_of without weights)
    h_of = lambda x: sum(g for var, g in hold if x[var] > 0.5)      # issue 220: the low-priority balls kept, as gains
    v_of = lambda x: vc_of(x) + h_of(x)
    weighted = any(w != 1.0 for w in wk.values())

    def fixed_solve(ks, secs, step):
        """The count with the candidates ks fixed (placed), the others free."""
        old = {cv[k]: M.lb[cv[k]] for k in ks}
        for k in ks:
            M.lb[cv[k]] = 1.0
        x_, i_ = M.solve(secs, seed, threads, cgap, hard=True, step="lns" if step.startswith("neighbourhood") else
                         "window" if step.startswith("cost window") else step)
        for v, lb in old.items():
            M.lb[v] = lb
        steps.append(dict(i_, step=step, fixed=len(ks)))
        return x_, i_
    warm = [k for k in warm if k in cv and k not in fix]
    if quick == "one_more":                                  # issue 252: the parts as placed pinned but those within
        om = M.one_more                                      # om["near"], one more in all, no holds (the corner rows
        M.obj = [0.0] * len(M.obj)                           # stand for them), the lazy step-2 rows as usual
        pins = {}
        for k in keys:
            if k not in om["near"]:
                v_ = cv[k]
                pins[v_] = (M.lb[v_], M.ub[v_])
                M.lb[v_] = M.ub[v_] = 1.0 if k in om["chosen"] else 0.0
        M.con([(cv[k], 1.0) for k in keys], float(om["total"]), INF)
        if P.solve.get("engine") == "highspy":
            M.engine = "highspy"
        try:
            xo, io = M.solve(limit, seed, threads, 0.5, hard=True, step="one_more")
        finally:
            M.engine = None
        steps.append(dict(io, step="one_more", free=len(om["near"])))
        if xo is not None and getattr(M, "lane_val", None) and C is not None:     # the lanes step, the parts held
            (xo, io), _lr = _place_lanes(M, P, C, cv, keys, count, [], (xo, io), limit, steps)
        M.obj = cost_obj
        for v_, (lb_, ub_) in pins.items():
            M.lb[v_], M.ub[v_] = lb_, ub_
        for v, lb in saved.items():
            M.lb[v] = lb
        if xo is None:
            return None, dict(io, caps_steps=steps, caps_count=0, caps_bound=None, caps_proven=False)
        return xo, dict(io, caps_steps=steps, caps_count=n_of(xo), caps_bound=None, caps_proven=False)
    if quick == "refill":                                    # issue 249: the parts as they are (fix), the lanes alone
        lv = getattr(M, "lane_val", None) or []
        M.obj = [0.0] * len(M.obj)
        for var, g in hold:
            M.obj[var] = -g * 1000.0                         # (the low-priority balls' via sites first)
        for var, g in lv:
            M.obj[var] -= g
        xr, ir = M.solve(limit, seed, threads, LANE_GAP, hard=True, step="lanes.refill")
        M.obj = cost_obj
        for v, lb in saved.items():
            M.lb[v] = lb
        steps.append(dict(ir, step="refill"))
        return xr, dict(ir, caps_steps=steps)
    if quick == "packed":                                    # issue 247: (S) alone, the parts packed on the supply vias
        best = _packed(M, cv, keys, limit, seed, threads, steps)
        M.obj = cost_obj
        for v, lb in saved.items():
            M.lb[v] = lb
        return (None, dict(steps[-1] if steps else {}, caps_steps=steps)) if best is None else (best[0], dict(best[1], caps_steps=steps))
    if quick:                                                # issue 186: the count alone (_alone)
        xq, iq = M.solve(limit, seed, threads, cgap, hard=True, step="quick")
        M.obj = cost_obj
        for v, lb in saved.items():
            M.lb[v] = lb
        return xq, dict(iq, caps_steps=[{"step": "quick", "status": iq["status"], "seconds": iq["seconds"]}])
    if warm:                                                 # (W)
        xw, iw = fixed_solve(warm, min(limit, WARM_TIME), "warm")
        if xw is not None:
            best = (xw, iw)
    elif C is not None and P.caps["gap"] and not fix:       # (S) issue 186, third round: the supply vias of the model
        best = _packed(M, cv, keys, limit, seed, threads, steps)     # without capacitors held, the capacitors alone packed
    if P.solve.get("engine") == "highspy":                  # issue 252: (A) by the highspy package, node-limited
        M.engine = "highspy"
    try:
        xa, ia = M.solve(limit, seed, threads, cgap, hard=True, step="count")        # (A)
    finally:
        M.engine = None
    a_bound = M.last_bound
    steps.append(dict(ia, step="count"))
    if xa is not None and (best is None or v_of(xa) > v_of(best[0])):
        best = (xa, ia)
    if best is not None and C is not None:                   # (L) the types left short, their neighbourhood freed
        best = _neighbourhood(M, C, cv, keys, best, v_of, fixed_solve, limit, fix)
    top = len(keys) if C is None else min(len(keys), sum(len(T["refs"]) for T in C.types if any(k in cv for k in T["cands"])))
    if best is None:                                         # nothing in time: the bound all the same
        M.obj = cost_obj
        for v, lb in saved.items():
            M.lb[v] = lb
        info = dict(ia, caps_steps=steps, caps_count=0, caps_proven=False,
                    caps_bound=top if a_bound is None else max(0, min(top, int(math.floor(a_bound - getattr(M, "hold_top", 0.0) + 1e-6)))))
        return None, info
    n, v, hb = n_of(best[0]), vc_of(best[0]), h_of(best[0])
    if a_bound is not None:                                  # issue 220: the parts' bound with the low-priority balls kept
        a_bound -= hb
    bound = top if a_bound is None else int(math.floor(a_bound + 1e-6))     # none from A: the parts that have candidates
    bound = max(n, min(bound, top))                          # (weighted: the weighted bound, no fewer than the plain count)
    proven = ia["status"] == 0 and xa is not None and (bound == n if not weighted else
                                                       a_bound is not None and math.floor(a_bound + 1e-6) <= v + 1e-6)
    lane_rec = None
    if getattr(M, "lane_val", None) and C is not None:      # issue 247 (C): the parts' count held, the lanes' length
        best, lane_rec = _place_lanes(M, P, C, cv, keys, count, hold, best, limit, steps)
        n, v, hb = n_of(best[0]), vc_of(best[0]), h_of(best[0])
    M.obj = cost_obj                                         # (B)
    M.con(count, float(v), INF)
    if hold:                                                 # issue 220: and the low-priority balls kept
        M.con([(var, 1.0) for var, g in hold], float(sum(1 for var, g in hold if best[0][var] > 0.5)), INF)
    if lane_rec is not None and lane_rec["value"] > 0:       # issue 247: and the lanes' length
        M.con([(var, g) for var, g in M.lane_val], lane_rec["value"] - LANE_GAP, INF)
    xb, ib = M.solve(limit, seed, threads, CAP_GAP, hard=True, step="cost")
    steps.append(dict(ib, step="cost"))
    if xb is not None and vc_of(xb) >= v - 1e-6 and h_of(xb) >= hb - 1e-6:
        best = (xb, ib)
    elif C is not None:                                      # (P) B found nothing: the cost window by window
        value = lambda x_: -float(np.dot(M.obj, x_))
        cur = value(best[0])
        ch = [k for k in keys if best[0][cv[k]] > 0.5]
        wins = collections.defaultdict(list)
        for k in ch:
            wins[int(math.floor(C.cands[k]["centre"][0] / POLISH_WINDOW)), int(math.floor(C.cands[k]["centre"][1] / POLISH_WINDOW))].append(k)
        tp = now(P)                                          # (issue 245: nominal seconds with [solve] limit = "nodes")
        for w_ in sorted(wins):
            if now(P) - tp >= min(POLISH_BUDGET, limit):
                _trace("clock cost windows: %.0f s of %.0f spent" % (now(P) - tp, min(POLISH_BUDGET, limit)))
                break
            ch = [k for k in keys if best[0][cv[k]] > 0.5]
            inside = set(wins[w_])
            x_, i_ = fixed_solve([k for k in ch if k not in inside], min(limit, LNS_TIME), "cost window %s" % (w_,))
            if x_ is not None and vc_of(x_) >= v - 1e-6 and h_of(x_) >= hb - 1e-6 and value(x_) > cur + 1e-6:
                best, cur = (x_, i_), value(x_)
    for v, lb in saved.items():
        M.lb[v] = lb
    x, info = best[0], dict(best[1])
    info.update(seconds=round(sum(s["seconds"] for s in steps), 1), caps_count=n, caps_bound=bound, caps_proven=proven,
                caps_steps=[{k: s.get(k) for k in ("step", "status", "seconds", "objective", "bound", "fixed") if k in s} for s in steps],
                vars=ia["vars"], cons=ia["cons"])
    info["status"] = ia["status"] if xb is None else ib["status"]
    if lane_rec is not None:                                 # issue 247
        lane_rec["kept"] = round(sum(g for var, g in M.lane_val if x[var] > 0.5), 3)
        info["lanes"] = lane_rec
    return x, info


LANE_GAP = 0.5          # issue 247: mm of the lanes' weighted class-width length the placing model may stop short of
LANE_FIX_TIME = 60.0    # ... the first lanes solve (the parts as placed held), seconds at most
LANE_LNS_TIME = 30.0    # ... one neighbourhood (a group without a layout freed with the parts and lanes in its way)
LANE_LNS_BUDGET = 300.0  # ... all of them
LANE_RADIUS = 1.5       # ... mm: the placed parts this near a group's layouts are freed with it
LANE_SLACK = 0.0        # ... the parts' weighted count held less this (replays only: what a part fewer would buy)
LANE_CLUSTER = 6        # issue 249: the groups of one cluster neighbourhood at most


def _place_lanes(M, P, C, cv, keys, count, hold, best, limit, steps, fixed_solve=None):
    """Issue 247, the placing model's step (C) between the parts' count and their cost: with the parts' weighted count
    (less LANE_SLACK, 0) and the low-priority balls' via sites held (rows), the best-effort layouts' value (M.lane_val:
    per selector the entry's weight times the class-width mm, less the detour) is maximised: (C0) every part as placed
    held (a lower bound fast), (C1) the whole model, (C2) neighbourhoods: per group still without a layout (the most it
    could earn first) its layouts free with the placed parts in their way or within LANE_RADIUS mm of them
    (M.lane_conf) and the groups whose taken layout meets one of its layouts, everything else as it is; after a better
    one the groups are gone through again, within LANE_LNS_BUDGET. -> best, the record {"value", "laid", "start",
    "steps"}."""
    seed, threads = P.solve["seed"], P.solve["threads"]
    lv = M.lane_val
    val = lambda x_: sum(g for var, g in lv if x_[var] > 0.5)
    v0 = sum(c * 1.0 for var, c in count if best[0][var] > 0.5) - LANE_SLACK
    M.con(count, v0 - 1e-6, INF)
    if hold:
        M.con([(var, 1.0) for var, g in hold], float(sum(1 for var, g in hold if best[0][var] > 0.5)), INF)
    M.obj = [0.0] * len(M.obj)
    for var, g in lv:
        M.obj[var] = -g

    def held(ks, ys, secs, step, cls="lanes"):
        """The lanes' value with the parts ks and the selectors ys placed (held), the rest free."""
        old = {cv[k]: M.lb[cv[k]] for k in ks}
        old.update({y: M.lb[y] for y in ys})
        for v_ in old:
            M.lb[v_] = 1.0
        try:
            x_, i_ = M.solve(secs, seed, threads, LANE_GAP, hard=True, step=cls)     # (issue 249: parts.lanes)
        finally:
            for v_, lb in old.items():
                M.lb[v_] = lb
        steps.append(dict(i_, step=step, fixed=len(ks)))
        return x_, i_
    rec = {"start": round(val(best[0]), 3), "steps": []}
    ok = lambda x_: x_ is not None and sum(c for var, c in count if x_[var] > 0.5) >= v0 - 1e-6
    ch = [k for k in keys if best[0][cv[k]] > 0.5]
    x0, i0 = held(ch, [], min(limit, LANE_FIX_TIME), "lanes, parts held")
    rec["steps"].append({"step": "parts held", "status": i0["status"], "seconds": i0["seconds"], "value": None if x0 is None else round(val(x0), 3)})
    if ok(x0) and val(x0) > val(best[0]) + 1e-6:
        best = (x0, i0)
    x1, i1 = M.solve(min(limit, LANE_FIX_TIME), seed, threads, LANE_GAP, hard=True, step="lanes.whole")
    steps.append(dict(i1, step="lanes"))
    rec["steps"].append({"step": "whole", "status": i1["status"], "seconds": i1["seconds"], "value": None if x1 is None else round(val(x1), 3),
                         "bound": None if M.last_bound is None else round(M.last_bound, 3)})
    if ok(x1) and val(x1) > val(best[0]) + 1e-6:
        best = (x1, i1)
    conf = getattr(M, "lane_conf", None) or {}
    groups = getattr(M, "lane_groups", None) or {}            # group -> [(selector, value)]
    gid_of = {y: gid for gid, ys in groups.items() for y, _ in ys}
    meets = {gid: {gid_of[y2] for y, _ in ys for y2 in conf.get(y, {}).get("lanes", ()) if y2 in gid_of} - {gid}
             for gid, ys in groups.items()}                  # issue 249: the groups whose layouts meet one of its layouts

    def hood(gids, x_, tag, kind):
        """One neighbourhood: the groups gids free with the placed parts in their way or near them and the lanes that
        meet them, the rest held. -> True when it gained."""
        nonlocal best
        mine = {y for gid in gids for y, _ in groups[gid]}
        free_k = {k for y in mine for key in ("parts", "near") for k in conf.get(y, {}).get(key, ())}
        free_y = mine | {y2 for y in mine for y2 in conf.get(y, {}).get("lanes", ()) if x_[y2] > 0.5}
        ch_ = [k for k in keys if x_[cv[k]] > 0.5 and k not in free_k]
        held_y = [y2 for ys in groups.values() for y2, _ in ys if x_[y2] > 0.5 and y2 not in free_y]
        lim = min(limit, LANE_LNS_TIME * (2 if kind == "cluster" else 1))
        xn, in_ = held(ch_, held_y, lim, "lanes neighbourhood %s" % tag)
        rec["steps"].append({"step": "%s %s" % (kind, tag), "pass": passes, "freed_parts": sum(1 for k in keys if x_[cv[k]] > 0.5 and k in free_k),
                             "freed_lanes": len(free_y - mine), "status": in_["status"], "seconds": in_["seconds"],
                             "value": None if xn is None else round(val(xn), 3)})
        if ok(xn) and val(xn) > val(best[0]) + 1e-6:
            best = (xn, in_)
            return True
        return False
    t0, tries, passes = now(P), 0, 0                         # (issue 245: nominal seconds with [solve] limit = "nodes")
    done = set()
    while now(P) - t0 < LANE_LNS_BUDGET:
        passes += 1
        x_ = best[0]
        empty = [gid for gid, ys in groups.items() if not any(x_[y] > 0.5 and g > 0 for y, g in ys)]     # (a witness: empty)
        empty.sort(key=lambda gid: (-max(g for _, g in groups[gid]), gid))
        better = False
        for gid in empty:
            if any(best[0][y] > 0.5 and g > 0 for y, g in groups[gid]):
                continue
            tries += 1
            better = hood([gid], best[0], gid, "group") or better
            if now(P) - t0 >= LANE_LNS_BUDGET:
                break
        # issue 249: clusters: a group still without a layout with every group that meets it and those groups' own
        # neighbours still without one, LANE_CLUSTER groups at most, the parts between them free too (each cluster once:
        # on the RK3568 copy the same cluster solved again in every pass took 85 s each, G3)
        for gid in [g for g in empty if not any(best[0][y] > 0.5 and v > 0 for y, v in groups[g])]:
            if now(P) - t0 >= LANE_LNS_BUDGET:
                break
            cl = [gid] + sorted(meets[gid], key=lambda h: (-max(g for _, g in groups[h]), h))
            more = [h2 for h in cl[1:] for h2 in sorted(meets[h]) if h2 not in cl and not any(best[0][y] > 0.5 and v > 0 for y, v in groups[h2])]
            cl = list(dict.fromkeys(cl + more))[:LANE_CLUSTER]
            key = tuple(sorted(cl))
            if len(cl) < 2 or key in done:
                continue
            done.add(key)
            tries += 1
            better = hood(cl, best[0], "+".join(map(str, key)), "cluster") or better
        if not better:
            break
    rec.update(value=round(val(best[0]), 3), laid=sum(1 for ys in groups.values() if any(best[0][y] > 0.5 and v > 0 for y, v in ys)),
               groups=len(groups), tries=tries, passes=passes, seconds=round(sum(x.get("seconds", 0) for x in rec["steps"]), 1))
    return best, rec


class _ClashSet:
    """Issue 229: `(j, k) in it` judges the two candidates exactly (caps.clash), for the reports' reasons."""
    def __init__(self, C):
        self.C = C

    def __contains__(self, jk):
        from Tools.KiCadDesignTools.planning.fanout import caps as caps_
        a, b = self.C.cands[jk[0]], self.C.cands[jk[1]]
        if abs(a["centre"][0] - b["centre"][0]) > 4.0 or abs(a["centre"][1] - b["centre"][1]) > 4.0:
            return False
        return caps_.clash(a, b, self.C.part_gap)


def _lazy_hooks(M, C, cv, forced=(), held=None):
    """Issue 229: M.lazy / M.lazy_fix for the placing model with [caps] part_gap (no clash rows built beforehand): the
    clashing pairs of a solution's parts (caps.lazy_clashes) each become a clique row of the two parts' types' candidates
    round them (caps.lazy_clique); still clashing after the rounds, the lighter of two (not a forced one) is taken out."""
    from Tools.KiCadDesignTools.planning.fanout import caps as caps_
    if getattr(C, "two_step", None):                        # issue 232: step 2 (geometry) and its feedback
        from Tools.KiCadDesignTools.planning.fanout import parts
        return parts.hooks(M, C, cv, forced, held)
    by_type = collections.defaultdict(list)
    for k in cv:
        by_type[C.cands[k]["type"]].append(k)

    def rows(x):
        ch = [k for k, v in cv.items() if x[v] > 0.5]
        out, seen = [], set()
        for j, k in caps_.lazy_clashes(C, ch):
            pool = set(by_type[C.cands[j]["type"]]) | set(by_type[C.cands[k]["type"]])
            cl = tuple(sorted(caps_.lazy_clique(C, j, k, pool)))
            if cl not in seen:
                seen.add(cl)
                out.append([(cv[q], 1.0) for q in cl])
        return out

    def fix(x):
        x = np.array(x, dtype=float)
        n_ = 0
        while True:
            ch = [k for k, v in cv.items() if x[v] > 0.5]
            bad = caps_.lazy_clashes(C, ch)
            if not bad:
                return x, n_
            j, k = bad[0]
            if j in forced or k in forced:
                drop = k if j in forced else j
            else:
                drop = k if cap_weight(C, k) <= cap_weight(C, j) else j
            x[cv[drop]] = 0.0
            n_ += 1
    M.lazy, M.lazy_fix = rows, fix


def _place_caps(M, P, B, C, banned, a, u, ap, wv=None, tv=None, ow=None):
    """Issue 76: the back-side capacitors in the placing model (place's docstring). -> ({candidate: var}, {(site,
    net): [vars that put a via of net there]}). Issue 220: wv, the signal balls' and low-priority balls' via variables
    (a low-priority ball's net None: every closed site forbids it). Issue 295: ow, the parts' own vias (_own_vars): a
    candidate of a ground = "own" type has its ground via there by a ball's via or that one (no other part's), each
    costs [cost] cap_own and stands only with such a part on it; the vias of other nets see it as a ground via."""
    # held: the dog-bones (a ball's own via there), not u (a via of a net is there only with a dog-bone on it; u alone
    # carries no gain of its own, so without this a capacitor would buy a via no ball has)
    wv = wv or {}
    held, byball = collections.defaultdict(list), {}
    for (name, s), var in list(a.items()) + list(ap.items()) + [(k, v) for k, v in wv.items() if B.balls[k[0]].net]:
        byball[name, s] = var
        held[s, B.balls[name].net].append(var)
    more_ = sorted(list((getattr(M, "more_bones", None) or {}).items()) + list((tv or {}).items()))     # issue 252
    for (name, s), var in more_:
        held[s, B.balls[name].net].append(var)
    site_net = collections.defaultdict(list)
    for (s, net), var in u.items():
        site_net[s].append((var, net))
    for (name, s), var in list(a.items()) + list(wv.items()):
        if B.balls[name].kind in ("track", "via") or (name, s) in wv:
            site_net[s].append((var, B.balls[name].net))
    for (name, s), var in (tv or {}).items():                # (issue 299: a supply ball's more via is in no u: unseen here,
        site_net[s].append((var, B.balls[name].net))         # one part closed its site and another stood on it, and the
                                                             # count had no solution)
    ow = ow or {}
    for (s, net), var in sorted(ow.items()):                 # issue 295: a part's own via is a via of its net there
        site_net[s].append((var, net))
        M.gain(var, -data.cap_own(P))
    own_on = collections.defaultdict(list)                   # (site, net) -> the own-type parts that may stand on it
    cv = {}
    straight = getattr(C, "straight", False)
    per_via = collections.defaultdict(list)
    by_cell = collections.defaultdict(list)
    two = bool(getattr(C, "two_step", None))                 # issue 232
    closes = collections.defaultdict(list)                   # (site, the vias it closes) -> the parts that close them
    for t_i, T in enumerate(C.types):
        guard = C.guard.get(t_i)
        mine = []
        for k in T["cands"]:
            if k in banned:
                continue
            r = C.cands[k].get("_grid") or C.cands[k]        # (issue 232: the grid record of one realised before)
            if straight and r.get("diag"):                   # issue 220: [caps] diagonal's first, straight solve
                continue
            if r.get("diag") and getattr(C, "diag_only", None) is not None and r["type"] not in C.diag_only:
                continue                                     # issue 229: 45 degrees only for the types left short
            rs, gs = tuple(r["rail"]["site"]) if r["rail"]["site"] is not None else None, tuple(r["gnd"]["site"])
            rt = [] if rs is None else [byball[n, rs] for n in guard if (n, rs) in byball] if guard else held.get((rs, T["rail"]), [])
            if r.get("loose"):                               # issue 252: [caps] large beyond the normal reach: a more via
                rt = [v for (n_, s_), v in more_ if s_ == rs and B.balls[n_].net == T["rail"]]
                if not rt:
                    continue
            gt = held.get((gs, T["gnd"]), [])
            if T.get("own") and (gs, T["gnd"]) in ow:        # issue 295: or a via of its own there
                gt = gt + [ow[gs, T["gnd"]]]
            if (not rt and not T.get("signal") and rs is not None) or not gt:   # issue 186: a signal ball's via is the main
                continue                                     # model's; issue 196 part 2: a pad block needs none
                continue
            var = M.var(integer=True, gain=P.cost["cap"] - r["cost"])
            cv[k] = var
            mine.append((var, 1.0))
            if rt:
                M.con([(var, 1.0)] + [(v, -1.0) for v in rt], -INF, 0.0)
            M.con([(var, 1.0)] + [(v, -1.0) for v in gt], -INF, 0.0)
            if T.get("own") and (gs, T["gnd"]) in ow:
                own_on[gs, T["gnd"]].append(var)
            for q, allowed in sorted(r["forbid"].items()):
                other = [(v, 1.0) for v, net in site_net.get(q, []) if net not in allowed]
                if other and two:                            # issue 232: gathered per site and closed vias (below)
                    closes[q, tuple(sorted(v for v, _ in other))].append(var)
                elif other:
                    M.con([(var, 1.0)] + other, -INF, 1.0)
            if rs is not None:
                per_via[rs, T["rail"], "rail"].append((var, 1.0))
            per_via[gs, T["gnd"], "ground"].append((var, 1.0))
            for c in r["cells"]:
                by_cell[c].append((var, 1.0))
        if mine:
            M.con(mine, -INF, float(len(T["refs"])))
    for key, var in sorted(ow.items()):                      # issue 295: an own via only under a part that may use it
        M.con([(var, 1.0)] + [(v, -1.0) for v in own_on.get(key, [])], -INF, 0.0)
        held[key].append(var)                                # (the solution's vias: info "_held", step 2's vias)
    for (q, others), vs in sorted(closes.items()):           # issue 232: n parts that close a site to these vias: one
        n_ = float(len(vs))                                  # row, sum(parts) + n sum(vias) <= n (at most one via there)
        M.con([(v, 1.0) for v in vs] + [(o, n_) for o in others], -INF, n_)
    for net, pb in sorted((getattr(B, "pad_blocks", None) or {}).items()):     # issue 196 part 2: a pad block's own vias
        inside = [v for (s, nn), vs in held.items() if nn == net and len(s) == 2 and pb["region"].contains(B.via_xy(s), pb["margin"])
                  for v in vs]
        if pb["vias"] and inside:
            M.con([(v, 1.0) for v in inside], float(pb["vias"]), INF)
    for (s, net, role), terms in sorted(per_via.items()):
        if len(terms) > P.caps["per_via"][role]:
            M.con(terms, -INF, float(P.caps["per_via"][role]))
        free = P.caps["per_via_free"][role]                  # issue 186: [cost] cap_share per pad beyond the free ones
        if P.cost["cap_share"] and len(terms) > free:
            e = M.var(ub=float(len(terms) - free), integer=True, gain=-P.cost["cap_share"])
            M.con(terms + [(e, -1.0)], -INF, float(free))
    # issue 220 (round 3): a pad whose copper would overlap a via of its net at another site (caps.py `touch`; a pad on
    # its pad block has only these) is on that via too when one stands there: per_via counts it with the parts whose
    # own via it is (h: a via of the net at s; the row binds only then). Before, C40 (on the VDD_GPU block) and C41 (its
    # rail via at 11,17, which C40's pad overlapped) were two pads on one rail via.
    touch = collections.defaultdict(list)
    for k, var in cv.items():
        r = C.cands[k].get("_grid") or C.cands[k]
        T = C.types[r["type"]]
        for role, key, net in (("rail", "rail", T["rail"]), ("gnd", "ground", T["gnd"])):
            for q in (r.get("touch") or {}).get(role, ()):
                touch[tuple(q), net, key].append((var, 1.0))
    for (s, net, role), tt in sorted(touch.items()):
        hv = held.get((s, net), [])
        if not hv:
            continue
        h = M.var()
        for x_ in hv:
            M.con([(h, 1.0), (x_, -1.0)], 0.0, INF)
        nb = float(len(tt))
        M.con(per_via.get((s, net, role), []) + tt + [(h, nb)], -INF, float(P.caps["per_via"][role]) + nb)
    shared, on_site, of = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    zpair = {}
    prs = caps.pairs(C, P)
    role_of = getattr(C, "_pair_role", {})
    for j, k in sorted(prs):                                 # issue 216: two parts on one ground via (caps.pairs)
        if j in cv and k in cv:                              # (issue 229: or on one rail via)
            role = role_of.get((j, k), "gnd")
            z = M.var()                                      # both placed: z = 1 frees the squares they share
            zpair[j, k] = z
            of[j, role].append((z, 1.0))
            of[k, role].append((z, 1.0))
            for c in sorted(set(C.cands[j]["cells"]) & set(C.cands[k]["cells"])):
                shared[c].append((z, -1.0))
            on_site[role, tuple(C.cands[j][role]["site"])].append((z, 1.0))
    for (j, role), zs in sorted(of.items()):                 # its pairs share its one ground via: at most one, and only
        M.con(zs + [(cv[j], -1.0)], -INF, 0.0)               # with it placed
    for s, zs in sorted(on_site.items()):                    # one such pair per via (more parts there: apart)
        if len(zs) > 1:
            M.con(zs, -INF, 1.0)
    if getattr(C, "two_step", None) and not shared:          # issue 232: a cell row once per set of candidates, and not
        sets = {}                                            # when another cell's row holds them all
        for c, terms in sorted(by_cell.items()):
            if len(terms) > 1:
                sets.setdefault(frozenset(v for v, _ in terms), c)
        by_el, kept = collections.defaultdict(list), []
        for s in sorted(sets, key=lambda s: (-len(s), sorted(s))):     # the largest first
            rare = min(s, key=lambda e: len(by_el[e]))
            if any(s <= kept[i] for i in by_el[rare]):
                continue
            kept.append(s)
            for e in s:
                by_el[e].append(len(kept) - 1)
        for s in kept:
            M.con([(v, 1.0) for v in sorted(s)], -INF, 1.0)
        C.cell_rows = {"cells": sum(1 for t in by_cell.values() if len(t) > 1), "rows": len(kept)}
    else:
        for c, terms in sorted(by_cell.items()):
            if len(terms) > 1:
                M.con(terms + shared.get(c, []), -INF, 1.0)
    for j, k in sorted(caps.conflicts(C)):                   # issue 229: the clashes outside the clique rows
        if j in cv and k in cv:
            M.con([(cv[j], 1.0), (cv[k], 1.0)], -INF, 1.0)
    for ks in sorted(getattr(C, "nogood", None) or ()):     # issue 220 (B): two parts that cut a yielding block together
        if all(k in cv for k in ks):                         # (issue 268: or three, two cutters and an own pad)
            M.con([(cv[k], 1.0) for k in ks], -INF, float(len(ks) - 1))
    return cv, held


def lockable(B, balls):
    """Issue 299: the balls of `balls` whose tracks cannot trade places with another behind a crossing (product.embed), so
    that level 1 locks them: both balls of a pair that can leave as a unit, and the must signals (data.sig_unit)."""
    on = {n for n in balls if B.balls[n].kind in data.MOVERS}
    return {n for pq in B.pairs if pair_ready(B, *pq) and set(pq) <= on for n in pq} | {n for n in on if data.sig_unit(B.balls[n])}


def assign(P, B, share, placed, limit, capacity, plan=None, fixed=None, least=None, narrow=False, small=None, hold=None, floor=None, fmin=None,
           step=None, presolve=True, lock=None):
    """The main model. placed: the balls the placing model gave a via (they keep one; the site is free again).
    plan (issue 153): {"cover": the balls of [[bga.<ref>.plane]] nets the placing model reached, which must have a
    dog-bone or a tie within reach here; "target": {net: the vias it must have}}.
    fixed (issue 156, the low-priority level): {"balls": {ball: {"site", "layer"} or None (left)}, "ties": [[ball,
    ball]]}: every ball named keeps that via site and layer (its path may move), the ties are those; the balls not
    named (the low-priority balls) are free.
    least (issue 167, with fixed): {"count": n, "layer": {layer: cost}}: at least n low-priority balls out, the objective
    their vias first (each one more than every layer cost together), then [cost] layer per low-priority ball on that layer.
    small (issue 188, the small supplies' level): {"count": n}: at least n high-priority balls out, the small supplies' tracks in
    flows of their own (a thin start, then their class width), each node of a layer theirs alone or the others', the
    objective theirs alone (SMALL_W); info["small"] has their paths. With B._small (that level's result) every small
    supply keeps its via site, layer and path: its nodes and join strips are closed to every other track.
    step (issue 245): added to the solve class ("least.square", "low.check"). presolve (issue 299): False for a second
    look at an "infeasible" (_second).
    lock (issue 299, level 1's second solve): the balls its count brought out: each of them out again, as rows; priced
    are the signals (a pair that is no unit, the vias and lengths) and where a via stands (channel, edge row, corridor),
    not the supplies' ties and shares (decided again) and no ball: with those two the solve took 36 min on the RK3568 SoC,
    not 35 s. The single signals' lengths belong to it: without
    them a pair took the straight way and left the ball beside it without one (DRAM A).
    -> raw assignment {ball: {"site": .., "layer": ..}} or None, info (with "ties": [[ball, ball]] chosen)."""
    W, w = weights(P, B, capacity or lock is not None)
    if lock is not None:
        W = 0.0
        w.update({k: P.cost[k] for k in ("split", "pair_line", "via", "length", "target", "channel", "edge_site", "corridor") if k in P.cost})
    # issue 226: the low-priority room solve (low_batch(): a neighbourhood of the counted low-priority balls, the others
    # fixed) also weighs the corridors' room, far below one low-priority ball out. Round 1 had it in every low-priority count:
    # the count stopped at its time limit with 47 of 253 (K283)
    ph_room = bool(capacity and fixed is not None and fixed.get("room") and least is None and small is None and fmin is None and
                   corridor_bound(P, B, P.cost.get("corridor", 0.0)))
    if ph_room:
        W = PH_ROOM_W
        while W < 4 * corridor_bound(P, B, P.cost["corridor"]):
            W *= 10
    M = Lp(P, "small" if small is not None else ("least.ties" if least.get("fix") is not None else "least") if least is not None
           else "room" if ph_room else "low" if fixed is not None else "guided" if fmin is not None
           else "count" if capacity else "lock" if lock is not None else "cost")      # issue 245: the solve classes
    smode = "solve" if small is not None else None           # issue 188
    sfix = getattr(B, "_small", None) if smode is None else None
    defer = {n for lead, joiner, _ in B.ball_joins for n in (lead, joiner)} if smode == "solve" else set()
    pad = B.pad_layer
    M.group("vias, dog-bones, ties, parts")
    sunit = {n for n, b in B.balls.items() if data.sig_unit(b)}     # issue 279: must signals, units of k tracks
    vneed = getattr(B, "_via_need", None) or set()           # issue 228
    FZ = getattr(B, "_frozen", None)                         # issue 299: level 1's locked balls, laid and frozen: their
    fzb = FZ["balls"] if FZ else {}                          # variables constants (below), their tracks the key FZ_KEY
    on_fz = lambda L: bool(FZ and FZ["flow"].get(L))         # of _flows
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
            if sfix is not None and b.name in sfix["on_lead"]:
                continue                                     # issue 188: on its lead's via (the small level's join)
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
            if b.name not in defer:                          # issue 188: a join on one via: _small_rows' row
                M.con(row, 1.0, 1.0)
        elif b.kind in ("signal", "low"):
            row = []
            if pad in b.layers:
                t[b.name] = M.var(integer=True, gain=W)
                row.append((t[b.name], 1.0))
                if b.name in vneed:                          # issue 228: it leaves by a via (_pad_crossers)
                    M.ub[t[b.name]] = 0.0
            for s in b.sites:
                for L in b.layers:
                    if L != pad:
                        z[b.name, s, L] = M.var(integer=True, gain=W - w["via"] + (VNEED_GAIN * W if b.name in vneed else 0.0))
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
    # issue 251 (lanes = "choose", the low-priority level): the best-effort lanes as choices (B._lane_ind; B._small is
    # then the plan without them): full, thin (its points kept, its free sites not) or released (its ball a track that
    # must get out: its via site and layer are held by `fixed`)
    ind = getattr(B, "_lane_ind", None) if (fixed is not None and smode is None and least is None) else None
    LI = _lane_ind(M, ind) if ind else {}
    ind_src, ind_node, ind_strip = {}, collections.defaultdict(lambda: collections.defaultdict(list)), \
        collections.defaultdict(lambda: collections.defaultdict(list))
    for gid, g_ in sorted((ind or {}).get("spec", {}).items()):
        ind_src[g_["ball"]] = (gid, g_["site"], g_["layer"])
        for L_, qs in g_["nodes"].items():
            for q_ in qs:
                ind_node[L_][q_].append(gid)
        for L_, es in g_["strips"].items():
            for p_, q_ in es:
                ind_strip[L_][p_, q_].append(gid)
                ind_strip[L_][q_, p_].append(gid)
    # issue 178: the wide = "unit" tracks (thin parts zt, joins jn); none without such an entry
    zt, jn = _wide(M, B, z, w, capacity, fixed, least, narrow)
    jb, zj, sjn = _small_rows(M, B, y, z, site_terms, smode)    # issue 188: the small level's joins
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
    ap, tx, xd = {}, {}, {}
    mfix = getattr(B, "cap_fix", None)                       # issue 252, [caps] more_vias: the parts' vias may be a
    more = set(mfix["must"]) - set(mfix.get("own", ())) if mfix and P.caps.get("more_vias") else None     # ball's more
    # dog-bone or more via (issue 295: not where a part's own via may stand instead)
    tv = _more_track(M, B, more, y, site_terms) if more is not None else {}
    if pol:
        ap, tx, cover = _policy(M, B, pol, site_terms, u, free=P.cost["tie_gain"] > 0, more=more)
        for b in pol:
            M.con(cover[b.name], 1.0, INF)
        nets = {b.net for b in pol}
        if w.get("tie_gain"):                                # issue 169: every tie is worth tie_gain
            for var in tx.values():
                M.gain(var, w["tie_gain"])
        for var in ap.values():
            if w["tied"] - w["share"]:
                M.gain(var, w["tied"] - w["share"])
        for (s, net), var in u.items():
            if net in nets and w["share"]:
                M.gain(var, w["share"])
            if net in nets and w.get("plane_via"):           # issue 167: per via of a [[plane]] net
                M.gain(var, -w["plane_via"])
        for net, want in sorted(plan["target"].items()):    # issue 267: per net, its vias with an assigned dog-bone
            terms = _own_terms(M, B, u, ap, net, more) if want else []
            if want and terms:
                M.con(terms, float(want), INF)
        _keep_off(M, B, tx, site_terms, u)
        xd = _diagonals(M, B, tx, site_terms, u)
    pow_ = _fix_caps(M, B, a, u, y, z, o, ap, t, more=None if more is None else {**(getattr(M, "more_bones", None) or {}), **tv},
                     site_terms=site_terms)                  # (issue 295: pow_, the parts' own vias)
    _more_tie(M, tv, capacity)                               # issue 268: the own via on the part's site when it can
    _path_bans(M, B, z, t)                                   # issue 232 (K323): what the paths could not lay
    def freeze(n, var, on, s_):
        """Issue 299: a frozen ball's variable a constant; one that something before closed (ub 0: a part over the via's
        site, _fix_caps) stays closed, its row says so (check_held), never silently open again."""
        if on and M.ub[var] <= 0.0:
            by_ = ((mfix or {}).get("by") or {}).get(s_) if s_ is not None else None
            M.group("%s (%s), frozen, closed%s" % (n, B.balls[n].net, " by part %s" % ", ".join(sorted(set(by_))) if by_ else ""), s_)
            M.con([(var, 1.0)], 1.0, INF)
            M.group("vias, dog-bones, ties, parts")
            return
        M.lb[var] = M.ub[var] = 1.0 if on else 0.0
    for n, r_ in fzb.items():                                # issue 299: a frozen ball where level 1 laid it
        if n in t:
            freeze(n, t[n], r_["layer"] == pad and r_["site"] is None, None)
        for s_ in B.balls[n].sites:
            at_ = r_["site"] is not None and tuple(s_) == r_["site"]
            for var in (o.get((n, s_)), y.get((n, s_))):
                if var is not None:
                    freeze(n, var, at_, tuple(s_))
            for L in B.layers:
                if (n, s_, L) in z:
                    freeze(n, z[n, s_, L], at_ and L == r_["layer"], tuple(s_))
    for s_ in FZ["bend"] if FZ else ():                      # ... and no via more beside a bend of theirs (_freeze)
        for var, _ in site_terms.get(s_, ()):
            M.ub[var] = 0.0
    for s, terms in site_terms.items():
        M.group("one via a site", s)
        M.con(terms + [(site(s), -1.0)], 0.0, 0.0)                         # v[s] = everything that puts a via there
    M.group("channels, necks, clashing sites")
    _one_side(M, B, site_terms, u, y, z, o, tv, pow_)        # issue 196 (issue 252: tv)
    _neck_pairs(M, B, site_terms, u, u, y, z, o, tv, pow_)   # issue 213
    for s in sorted(B.avoid):                                # a soft channel's site with a via (issue 153)
        if s in v and w["channel"]:
            M.gain(v[s], -w["channel"])
    for s in sorted(v):                                      # issue 161: a via on the outermost row of sites
        if w["edge_site"] and B.is_edge(s):
            M.gain(v[s], -w["edge_site"])
    if w.get("ring_out"):                                    # issue 211 round 4: ring 1's ground / supply via at an
        for (n, s), var in list(a.items()) + list(ap.items()):      # inner corner, where it has an outward site
            b_ = B.balls[n]
            if b_.kind == "plane" and len(s) == 2 and not B.is_edge(s) and B.ring(b_.c, b_.r) == 1 and any(x in B.out_sites for x in b_.sites):
                M.gain(var, -w["ring_out"])
    for p_, q_ in B.clash:                                   # issue 161: an outward via and a via too near it
        if p_ in v and q_ in v:
            M.con([(v[p_], 1.0), (v[q_], 1.0)], -INF, 1.0)
    if ph_room or (not capacity and smode is None and least is None and fmin is None):     # issue 226
        _corridor_cost(M, B, lambda s_: [(v[s_], 1.0)] if s_ in v else [], P.cost["corridor"] if ph_room else w.get("corridor", 0.0))

    # issue 160: a pair as one unit, in the solve with the costs (a pair that does not costs [cost] split); the
    # low-priority level (fixed) keeps the units of the first level, as hard ones (issue 299: a frozen pair is laid)
    M.group("pair units")
    hard = [tuple(pq) for pq in fixed.get("coupled", []) if not set(pq) & set(fzb)] if fixed is not None else []
    soft = [] if (capacity or fixed is not None or smode) else [pq for pq in B.pairs if pair_ready(B, *pq) and not set(pq) & set(fzb)]
    # issue 222: the low-priority level (fixed): a low-priority pair of a class leaves as a unit or not at all
    strict = [pq for pq in B.pairs if pair_strict(B, *pq) and not set(pq) & set(fzb)] if fixed is not None and not smode else []
    units = {}
    for L in B.layers:
        here = [pq for pq in soft + hard + strict if L in B.balls[pq[0]].layers]
        if not here:
            continue
        starts = {}
        for pq in here:
            for n in pq:
                if L == pad:
                    starts[n] = [(None, s, t[n]) for s in B.balls[n].corners()] if n in t else []
                else:
                    starts[n] = [(s, f, z[n, s, L]) for s in B.balls[n].sites if (n, s, L) in z for f in B.feed(L, s)
                                 if not (sfix and f in sfix["nodes"].get(L, ()))]     # issue 188: a small supply's node
        lim = {pq: pair_limit(B, pq[0], L) for pq in here} if B.pair_cls else P.pairs["uncoupled"]       # issue 222
        cen = None if L == pad else {(s_[0], s_[1]): [v[s_]] for s_ in v if len(s_) == 3 and not s_[2]}     # issue 228
        units[L] = _pair_units(M, B, L, here, starts, {pq: w["split"] for pq in here}, B.join, lone=w["length"] * min(B.px, B.py),
                               limit=lim, long={pq: w["split"] / 2 for pq in here}, centres=cen)
        if LI and ind_node.get(L):                           # issue 251: a pair's lone way or meeting point on a lane's
            for (b_, k_), lst in units[L]["ap"].items():     # points only with that lane released
                for var_, path in lst:
                    for gid in sorted({g for q_ in path for g in ind_node[L].get(tuple(q_), ())}):
                        M.con([(var_, 1.0), (LI[gid][0], 1.0), (LI[gid][1], 1.0)], -INF, 1.0)
            for pq_, at_ in units[L]["mm"].items():
                for m_, var_ in at_.items():
                    for gid in ind_node[L].get(tuple(m_), ()):
                        M.con([(var_, 1.0), (LI[gid][0], 1.0), (LI[gid][1], 1.0)], -INF, 1.0)
    for pq in soft:
        if w["split"] and any(pq in U["mm"] for U in units.values()):
            for var in ([t[pq[0]]] if pq[0] in t else []) + [var for (n, s, L), var in z.items() if n == pq[0]]:
                M.gain(var, -w["split"])
    for pq in hard:
        M.con([(var, 1.0) for U in units.values() for var in U["mm"].get(pq, {}).values()], 1.0, 1.0)
    for pq in strict:                                        # issue 222: a unit on the layer it leaves on, or it stays in
        for L in B.balls[pq[0]].layers:
            leave = ([(t[pq[0]], -1.0)] if pq[0] in t else []) if L == pad else \
                [(var, -1.0) for (n_, s_, LL), var in z.items() if n_ == pq[0] and LL == L]
            mm_ = [(var, 1.0) for var in units.get(L, {"mm": {}})["mm"].get(pq, {}).values()]
            if leave or mm_:
                M.con(mm_ + leave, 0.0, 0.0)

    nodes_on = not (fixed or {}).get("pre")                  # issue 246 (K340; issue 259: always)

    def unit_keys(U):
        keys = sorted({k for k, _ in U["src"]}) if U else []
        return keys, {k: B.classes[k[1]] for k in keys}, {k: unit_tracks(B, k) for k in keys}, set(keys)

    # the pad layer: tracks between the pads, from site to site
    classes = sorted({B.balls[n].cls for n in t if n not in sunit and n not in fzb})
    pk = sorted({wide_key(B.balls[n]) for n in t if n in sunit and n not in fzb})     # issue 279: the must signals' units (k tracks)
    pspec, pwt = {k: B.classes[k[1]] for k in pk}, {k: k[2] for k in pk}
    if classes or pk or on_fz(pad):
        U = units.get(pad)
        src, came = collections.defaultdict(list), {}        # came: where each start comes from (_sides)
        for n in t:
            if n in fzb:                                     # issue 299: its track is in FZ_KEY
                continue
            b = B.balls[n]
            row = []
            for s in b.corners():
                x = M.var(integer=n in sunit)                # issue 279: a unit starts whole at one corner
                row.append((x, 1.0))
                src[wide_key(b) if n in sunit else b.cls, s].append((x, 1.0))
                came[x] = product.start_angle(B, pad, n, s)
            M.con(row + [(t[n], -1.0)] + ([(var, 1.0) for var, _ in U["ap"].get((n, None), [])] if U else []), 0.0, 0.0)

        tie_s = (sfix["strips"].get(pad) or set()) if sfix else set()     # issue 252: a tie join's strip

        def top_cap(p, q):
            if tie_s and ((p, q) in tie_s or (q, p) in tie_s):
                return 0, []
            fl, width = B.flank(pad, p, q)
            n_at = sum(1 for k in fl if k in B.at)
            cap = B.caps(pad, width)[n_at]
            # issue 206: a via on an empty position beside the strip as a pad there (issue 226: or a corridor midpoint's
            # via that stands in for that position; the two clash)
            ev = [v[(k[0], k[1], 0)] for k in fl if (k[0], k[1], 0) in B.empty_sites and (k[0], k[1], 0) in v]
            ev += [x_ for side in flank_vias(B, pad, (p, q), v) for x_, _ in side]
            more = [(x_, float(cap - B.caps(pad, width)[min(2, n_at + 1)])) for x_ in ev]
            if (p, q) in tx:                                               # a chosen tie takes the strip (issue 153)
                return cap, [(tx[p, q], float(cap))] + more
            return cap, more
        pad_rows = {}
        if U:
            keys, specs, wts, integ = unit_keys(U)
            for key, terms in U["src"].items():
                src[key] += terms
            fpad, _, arrive = _flows(M, B, pad, classes + keys + pk, src, top_cap, w, specs={**specs, **pspec}, weight={**wts, **pwt},
                                     integer=integ | set(pk), use=U["use"], rows=pad_rows, came=came, units=U)
            if nodes_on:                                      # issue 246 (K340): no track through a lone way's node
                M.unit_rows = getattr(M, "unit_rows", 0) + _unit_nodes(M, B, pad, U, fpad, src)
            for n, terms in U["at"].items():
                arrive[n] += terms
        elif pk:                                              # issue 279
            fpad, _, arrive = _flows(M, B, pad, classes + pk, src, top_cap, w, specs=pspec, weight=pwt, integer=set(pk), rows=pad_rows,
                                     came=came)
        else:
            fpad, _, arrive = _flows(M, B, pad, classes, src, top_cap, w, rows=pad_rows, came=came)
        if nodes_on and FZ:                                  # issue 299
            _keep_out(M, B, pad, fpad, src, FZ["lone"].get(pad), (U or {}).get("at"))
        M.group("outward vias and corridor midpoints on the pad layer")
        _outward(M, B, pad, pad_rows, v)
        for nd, lim in sorted((getattr(B, "_cell_lim", None) or {}).get(pad, {}).items()):     # issue 220 (round 3)
            if arrive.get(nd):
                M.con(arrive[nd], -INF, float(lim))
        big = 4.0 * max(B.top_caps["x"][0], B.top_caps["y"][0])
        if B.empty_sites or getattr(B, "mid_sites", None):  # issue 206: a dog-bone to an empty position fills the strip
            by_ns = collections.defaultdict(list)             # it crosses on the pad layer (issue 226: a midpoint's bone
            for d_ in (a, y, o, ap):                          # too, and closes the node it passes; a signal's bone to
                for (n_, s_), var in d_.items():              # a line site too)
                    if len(s_) == 3 and (s_ in B.empty_sites or s_ in B.mid_sites):
                        by_ns[n_, s_].append((var, 1.0))
            for (n_, s_, L_), var in z.items():              # (issue 303: a track ball's z <= its y, one and the same
                if len(s_) == 3 and s_ in B.line_sites and (n_, s_) not in y:     # bone: counted twice it filled the
                    by_ns[n_, s_].append((var, 1.0))         # strip twice over, no line site for a track ball)
            for (n_, s_), terms in sorted(by_ns.items()):
                M.group("a dog-bone across a strip or point of the pad layer", s_)
                edges_, nodes_ = data.bone_fx(B, n_, s_)
                for e in edges_:
                    if pad_rows.get(e):
                        c0 = float(B.caps(pad, B.flank(pad, *e)[1])[0])
                        M.con(pad_rows[e] + [(var, c0) for var, _ in terms], -INF, c0)
                for q_ in nodes_:
                    if arrive.get(q_):
                        M.con(arrive[q_] + [(var, big) for var, _ in terms], -INF, big)
        for s, terms in arrive.items():
            M.group("a via or a diagonal tie on a point of the pad layer", s)
            if s in v:
                M.con(terms + [(v[s], big)], -INF, big)                    # a via closes its site on the pad layer
            if s in xd:                                                    # issue 167: so does a diagonal tie
                M.con(terms + [(var, big) for var in xd[s]], -INF, big)

    # the other layers: tracks between the vias, from lattice point to lattice point
    sterms = {"thin_sink": [], "thin_len": [], "len": [], "layers": {},      # issue 188: the small level's
              "lane": getattr(B, "_lane", None) if smode == "solve" else None, "lane_z": {}}       # issue 202
    for L in B.layers:
        if L == pad:
            continue
        zl = collections.defaultdict(list)
        U = units.get(L)
        nz, wz, jstrips, done = _wide_feeds(B, L, z, zt, jn, fzb) if (zt or jn or sunit) else ({}, {}, {}, set())     # issue 178 (279)
        # issue 188: the small supplies' tracks are the small level's flows (smode) or fixed (sfix: their nodes closed)
        sdone = {(n, s) for (n, s, LL) in z if LL == L and B.balls[n].small and (smode or n in sfix["balls"])} if (smode or sfix) else set()
        blk = sfix["nodes"].get(L, set()) if sfix else set()
        sstrips = sfix["strips"].get(L, set()) if sfix else set()
        for (n, s, LL), var in z.items():
            if LL == L:
                if (n, s) in done or (n, s) in sdone or n in fzb:     # (issue 299: its track is in FZ_KEY)
                    continue
                if n in ind_src:                             # issue 251: a lane's ball starts a track when released
                    gid_, s_i, L_i = ind_src[n]
                    if (s, L) == (s_i, L_i):
                        zl[B.balls[n].cls, s].append((LI[gid_][2], 1.0))
                    continue
                zl[B.balls[n].cls, s].append((var, 1.0))
                if U:                                        # a pair's track that meets the other one (issue 160)
                    zl[B.balls[n].cls, s] += [(v_, -1.0) for v_, _ in U["ap"].get((n, s), [])]
        for key, terms in nz.items():
            zl[key] += terms
        classes = sorted({k for k, _ in zl})
        wkeys = sorted({k for k, _ in wz})
        sstart = []                                          # issue 188: [(ball, site, var, tier)] the small tracks' starts
        if smode == "solve":
            off = collections.defaultdict(list)
            for (lead, joiner, sl, sj, LL), v_ in sjn.items():
                if LL == L:
                    off[joiner, sj].append((v_, -1.0))
            for (n, s, LL), var in sorted(z.items()):
                if LL == L and B.balls[n].small:
                    sstart.append((n, s, [(var, 1.0)] + off.get((n, s), []), B.balls[n].width))
            for (lead, joiner, s, LL), var in sorted(zj.items()):
                if LL == L:
                    sstart.append((lead, s, [(var, 1.0)], B.balls[lead].width))
        skeys = sorted({(kind, B.balls[n].cls, T) for n, _, _, T in sstart for kind in ("sthin", "swide")})
        if not classes and not wkeys and not skeys and not on_fz(L):
            continue
        M.group("a track's start at its via", (L, None))
        src, came = collections.defaultdict(list), {}
        feedx = collections.defaultdict(list)
        for (k, s), terms in list(zl.items()) + list(wz.items()):
            row = []
            for q in B.feed(L, s):
                if blk and q in blk:                                 # issue 188: a small supply's node
                    continue
                x = M.var(integer=True) if k in wkeys else M.var()   # issue 178: a wide unit starts whole at one node
                row.append((x, 1.0))
                src[k, q].append((x, 1.0))
                came[x] = product.via_angle(q, s)
                for gid in ind_node.get(L, {}).get(q, ()) if LI else ():      # issue 251: a lane's point, released only
                    M.con([(x, 1.0), (LI[gid][2], -1.0)], -INF, 0.0)
                if jn:
                    feedx[s, q].append((x, 1.0))
            M.con(row + [(var, -kk) for var, kk in terms], 0.0, 0.0)
        for (lead, joiner, sl, sj, LL), v_ in jn.items():           # issue 178: a lead joined leaves its via away from
            if LL == L:                                              # the joiner's side (else a 45 degree corner there)
                M.con([t_ for q in join_side(B, sl, sj) for t_ in feedx.get((sl, q), [])] + [(v_, 1.0)], -INF, 1.0)
        sx, conv = [], {}                                    # issue 188: the small starts' variables, the turns to width
        if skeys:
            for n, s, terms, T in sstart:
                tk, wk = ("sthin", B.balls[n].cls, T), ("swide", B.balls[n].cls, T)
                row = []
                for q in B.feed(L, s):
                    xt, xw = M.var(integer=True), M.var(integer=True)
                    row += [(xt, 1.0), (xw, 1.0)]
                    src[tk, q].append((xt, 1.0)), src[wk, q].append((xw, 1.0))
                    came[xt] = came[xw] = product.via_angle(q, s)
                    sx.append((n, q, xt, xw, T))
                    feedx[s, q] += [(xt, 1.0), (xw, 1.0)]
                M.con(row + [(var, -kk) for var, kk in terms], 0.0, 0.0)
            for (lead, joiner, sl, sj, LL), v_ in sjn.items():       # a lead joined leaves its via away from the join
                if LL == L:
                    M.con([t_ for q in join_side(B, sl, sj) for t_ in feedx.get((sl, q), [])] + [(v_, 1.0)], -INF, 1.0)
            for k in skeys:
                if k[0] != "sthin":
                    continue
                for nd in B.nodes(L):
                    if not B.rim_sides(L, nd):
                        cv = conv[k, nd] = M.var(integer=True)
                        src[k, nd].append((cv, -1.0)), src[("swide",) + k[1:], nd].append((cv, 1.0))
        extra = []
        rows = {}
        lane_e = (lambda p, q: sorted(set(ind_node[L].get(p, ())) | set(ind_node[L].get(q, ())) | set(ind_strip[L].get((p, q), ())))) \
            if LI and (ind_node.get(L) or ind_strip.get(L)) else None

        lane_cap = {}

        def in_cap(p, q):
            c0, terms = in_cap0(p, q)
            gs = lane_e(p, q) if lane_e is not None and c0 else ()
            if gs:                                                         # issue 251: a lane kept (full or thin)
                lane_cap[p, q] = (float(c0), gs)                           # closes its strips to the tracks (a row of
                big = sum(k_ for v_, k_ in terms if v_ is not None and k_ > 0)     # its own); the vias beside them are
                if big > 0:                                                # then as free as with the strip closed
                    terms = list(terms) + [(LI[g][i], -float(big)) for g in gs for i in (0, 1)]
            return c0, terms

        def in_cap0(p, q):
            if blk and (p in blk or q in blk):                             # issue 188: a small supply's node
                return 0, []
            if sstrips and (p, q) in sstrips:                              # ... and a strip its join fills
                return 0, []
            if cap_closed(B, L, p, q):                                     # issue 76: under a capacitor
                return 0, []
            fl, width = B.flank(L, p, q)
            caps = B.caps(L, width)
            vq = flank_vias(B, L, (p, q), v)                               # issue 226: with the midpoints' stand-ins
            c0, pieces = _in_cap(B, caps, vq)
            if pieces is None:                                             # convex in the number of vias
                both = M.var()
                M.con([(both, 1.0)] + [(x_, -1.0) for x_, _ in vq[0]], -INF, 0.0), M.con([(both, 1.0)] + [(x_, -1.0) for x_, _ in vq[1]], -INF, 0.0)
                return c0, [(x_, float(caps[0] - caps[1])) for side in vq for x_, _ in side] + [(both, -float(caps[0] - 2 * caps[1] + caps[2]))]
            if len(pieces) > 1:
                extra.append((p, q, pieces[1]))
            return c0, pieces[0]
        if U:
            keys, specs, wts, integ = unit_keys(U)
            for key, terms in U["src"].items():
                src[key] += terms
            wspec = {k: B.classes[k[1]] for k in wkeys}                    # issue 178: the wide flows, k tracks a unit
            f, _, _ = _flows(M, B, L, classes + keys + wkeys, src, in_cap, w, specs={**specs, **wspec},
                             weight={**wts, **{k: k[2] for k in wkeys}}, integer=integ | set(wkeys),
                             use=U["use"], rows=rows, came=came, units=U)
            if nodes_on:                                      # issue 246 (K340)
                M.unit_rows = getattr(M, "unit_rows", 0) + _unit_nodes(M, B, L, U, f, src)
        elif wkeys and not skeys:
            f, _, _ = _flows(M, B, L, classes + wkeys, src, in_cap, w, specs={k: B.classes[k[1]] for k in wkeys},
                             weight={k: k[2] for k in wkeys}, integer=set(wkeys), rows=rows, came=came)
        elif skeys:                                                        # issue 188: the small level (issue 279:
            f, sk_, _ = _flows(M, B, L, classes + skeys + wkeys, src, in_cap, w,      # with the must signals' units)
                               specs={k: B.classes[k[1]] for k in skeys + wkeys}, weight={k: k[2] for k in wkeys},
                               integer=set(skeys) | set(wkeys), rows=rows, came=came)
            sterms["rows"] = rows                                          # issue 206: the strips' tracks
            _small_layer(M, B, L, f, sk_, src, skeys, sx, conv, v, sterms)
            for (lead, joiner, sl, sj, LL), v_ in sjn.items():            # a join to the lead's via fills its strip
                e = data.join_strip(sl, sj)
                if LL == L and rows.get(e):
                    c0 = float(B.caps(L, B.flank(L, *e)[1])[0])
                    M.con(rows[e] + [(v_, c0)], -INF, c0)
                for q_ in e if LL == L else ():               # issue 211: no via on an empty position beside it
                    if (q_[0], q_[1], 0) in v and (q_[0], q_[1], 0) in B.empty_sites:
                        M.con([(v[q_[0], q_[1], 0], 1.0), (v_, 1.0)], -INF, 1.0)
        else:
            f, _, _ = _flows(M, B, L, classes, src, in_cap, w, specs=None, rows=rows, came=came)
        if nodes_on and FZ:                                  # issue 299
            _keep_out(M, B, L, f, src, FZ["lone"].get(L), (U or {}).get("at"))
        M.group("a cell the paths could not draw", (L, None))
        _cell_rows(M, B, L, f, src, dict(wts) if U else {}, wkeys)    # issue 220 (round 3)
        M.group("lanes, joins, outward vias and empty positions", (L, None))
        for e_, (c0_, gs_) in sorted(lane_cap.items()):     # issue 251: no track through a strip of a lane kept
            for g in gs_ if rows.get(e_) else ():              # (one row per lane: a strip between two lanes' points)
                M.con(rows[e_] + [(LI[g][0], c0_), (LI[g][1], c0_)], -INF, c0_)
        for p, q, piece in extra:                                          # the second line of a concave capacity
            caps = B.caps(L, B.flank(L, p, q)[1])
            rhs = caps[1] + (caps[1] - caps[2])
            relax = []                                                     # issue 251: (as in_cap: a lane kept)
            if (p, q) in lane_cap:
                big = sum(kk for var, kk in piece if var is not None and kk > 0)
                relax = [(LI[g][i], -float(big)) for g in lane_cap[p, q][1] for i in (0, 1)] if big > 0 else []
            M.con(rows.get((p, q), []) + [(var, kk) for var, kk in piece if var is not None] + relax, -INF, float(rhs))
        for e, js in sorted(jstrips.items()):                              # issue 178: a join fills its strip
            if rows.get(e):
                c0 = float(B.caps(L, B.flank(L, *e)[1])[0])
                M.con(rows[e] + [(v_, c0) for v_ in js], -INF, c0)
            for q_ in e:                                     # issue 211: no via on an empty position beside it
                if (q_[0], q_[1], 0) in v and (q_[0], q_[1], 0) in B.empty_sites:
                    M.con([(v[q_[0], q_[1], 0], 1.0)] + [(v_, 1.0) for v_ in js], -INF, 1.0)
        own_e = collections.defaultdict(list)                # issue 206: the tracks that start on an empty position
        for (n_, s_, LL), var in z.items():
            if LL == L and len(s_) == 3 and s_ in B.empty_sites:
                own_e[s_].append(var)
        _outward(M, B, L, rows, v, own_e)
        if sfix and B.empty_sites and not sfix.get("open"):  # issue 206: a fixed small path beside empty positions with a
            for n_, r_ in sorted(sfix["balls"].items()):     # via on its other side: their strip takes nothing
                if r_.get("layer") != L or not r_.get("nodes") or r_["thin"] is None:
                    continue
                nd = [tuple(q) for q in r_["nodes"]]
                for p_, q_ in _wide_steps(r_):
                    e_ = (min(p_, q_), max(p_, q_))
                    fl_, width_ = B.flank(L, *e_)
                    if max_vias(B, B.balls[n_].width, width_) != 0:
                        continue
                    for s_, par in data.ext_side(B, L, e_[0], e_[1], B.balls[n_].width):
                        other = [q for q in fl_ if q != s_ and q in v]
                        if rows.get(par) and other:
                            c0 = float(B.caps(L, B.flank(L, *par)[1])[0])
                            M.con(rows[par] + [(v[other[0]], c0)], -INF, c0)
        for gid, g_ in sorted((ind or {}).get("spec", {}).items()) if LI and B.empty_sites else ():
            r_ = g_["fix"]                                   # issue 251: the same for a best-effort lane kept full
            if g_["layer"] != L or r_["thin"] is None:
                continue
            for p_, q_ in _wide_steps(r_):
                e_ = (min(p_, q_), max(p_, q_))
                fl_, width_ = B.flank(L, *e_)
                if max_vias(B, B.balls[g_["ball"]].width, width_) != 0:
                    continue
                for s_, par in data.ext_side(B, L, e_[0], e_[1], B.balls[g_["ball"]].width):
                    other = [q for q in fl_ if q != s_ and q in v]
                    if rows.get(par) and other:
                        c0 = float(B.caps(L, B.flank(L, *par)[1])[0])
                        M.con(rows[par] + [(v[other[0]], c0), (LI[gid][0], c0)], -INF, 2.0 * c0)

    # a pair leaves on one layer, or neither ball leaves
    for p, q in B.pairs:
        if (p in t) != (q in t) or (p in fzb and q in fzb):  # (issue 299: a frozen pair is laid)
            continue
        M.group("a pair's layer and vias", (p, q))
        if p in t:
            M.con([(t[p], 1.0), (t[q], -1.0)], 0.0, 0.0)
        for L in B.layers:
            tp = [(var, 1.0) for (n, s, LL), var in z.items() if n == p and LL == L]
            tq = [(var, -1.0) for (n, s, LL), var in z.items() if n == q and LL == L]
            if tp or tq:
                M.con(tp + tq, 0.0, 0.0)
    _pair_vias(M, B, z, w, least is not None)                # issue 222: a class pair's two vias on adjacent sites

    F1 = getattr(B, "_fix1", None) or {}
    if F1:                                                   # issue 243: a level-1 ball leaves as level 1 left it or not
        site1 = lambda n: tuple(F1[n]["site"]) if F1[n] and F1[n].get("site") is not None else None       # at all (a loss
        layer1 = lambda n: F1[n].get("layer") if F1[n] else None      # shows in the count; never infeasible), round 2 (B):
        mv = 0.0 if capacity else LEVEL1_MOVE                # the layer held, another site of its own at LEVEL1_MOVE in
        for key, var in list(a.items()) + list(ap.items()) + list(y.items()) + list(o.items()) + list(z.items()):    # the
            n, s = key[:2]                                   # solves with the costs
            if n not in F1:
                continue
            if site1(n) is None or (len(key) > 2 and layer1(n) != key[2]):
                M.ub[var] = 0.0
            elif site1(n) != s:
                M.gain(var, -mv)
        for n, var in t.items():
            if n in F1 and layer1(n) != pad:
                M.ub[var] = 0.0
    M.group("lanes, held counts")
    if fixed is not None:                                    # issue 156: the high-priority balls as the first level left them
        F = fixed["balls"]
        site_of = lambda n: tuple(F[n]["site"]) if F.get(n) and F[n].get("site") else None
        layer_of = lambda n: F[n].get("layer") if F.get(n) else None

        def pin(var, on):
            M.lb[var] = M.ub[var] = 1.0 if on else 0.0
        free_ = fixed.get("move") or set()                   # issue 211 round 4: plane balls the low-priority balls may move
        for (n, s), var in list(a.items()) + list(ap.items()) + list(y.items()) + list(o.items()):
            if n in F and n not in free_ and n not in fzb:   # (issue 299: a frozen ball is a constant already)
                pin(var, site_of(n) == s)
        for n, var in t.items():
            if n in F and n not in fzb:
                pin(var, layer_of(n) == pad)
        for (n, s, L), var in z.items():
            if n in F and n not in fzb:
                pin(var, site_of(n) == s and layer_of(n) == L)
        keep = {tie_key(B, p, q) for p, q in fixed.get("ties", [])}
        for e, var in tx.items():
            if P.cost["tie_gain"] <= 0:                      # issue 169: with tie_gain the ties stay free here
                pin(var, e in keep)
    if sfix is not None:                                     # issue 188: the small supplies as the small level left them
        SB = sfix["balls"]
        for (n, s), var in y.items():
            if n in SB:
                M.lb[var] = M.ub[var] = 1.0 if tuple(SB[n]["site"]) == s else 0.0
        for (n, s, L), var in z.items():
            if n in SB:
                M.lb[var] = M.ub[var] = 1.0 if tuple(SB[n]["site"]) == s and SB[n]["layer"] == L else 0.0
        for n, r in sorted(SB.items()) if not sfix.get("open") else ():   # (open: _small_blockers' count)
            for q in r.get("nodes") or ():                   # no outward via on their lattice points (issue 161)
                if (q[0], q[1], 0) in v and (q[0], q[1], 0) != tuple(r.get("site") or ()):     # (206: its own)
                    M.ub[v[(q[0], q[1], 0)]] = 0.0
        for n, r in sorted(SB.items()) if not sfix.get("open") else ():
            if not r.get("nodes") or r["thin"] is None:      # no via beside their class width that leaves it no room
                continue
            for p_, q_ in _wide_steps(r):
                fl, width = B.flank(r["layer"], min(p_, q_), max(p_, q_))
                m, vq = max_vias(B, B.balls[n].width, width), [v[k] for k in fl if k in v]
                ext = data.ext_side(B, r["layer"], min(p_, q_), max(p_, q_), B.balls[n].width) if m == 0 else []
                if ext:                                      # issue 206: a side beside empty positions free
                    ev = [v[s_] for s_, _ in ext if s_ in v]
                    if len(ev) == len(ext):
                        M.con([(x_, 1.0) for x_ in ev], -INF, float(len(ev) - 1))
                elif m == 1 and len(vq) == 2:
                    M.con([(x_, 1.0) for x_ in vq], -INF, 1.0)
                elif m <= 0:
                    for x_ in vq:
                        M.ub[x_] = 0.0
        for s_ in sorted(sfix.get("free") or (), key=lambda s: (len(s), s)) if not sfix.get("open") else ():
            if s_ in v:                                      # issue 211: the sites the lanes keep free
                M.ub[v[s_]] = 0.0
        for m_ in sorted(lane_mids(B, sfix)) if not sfix.get("open") else ():
            if m_ in v:                                      # issue 226: a corridor midpoint on a lane or by its free site
                M.ub[v[m_]] = 0.0
    if LI:                                                   # issue 251: what a best-effort lane takes, kept full or thin
        _lane_ind_vias(M, B, ind["spec"], LI, v)
    if hold:                                              # issue 188 "after_count": the low-priority balls where the small
        for n, var in t.items():                             # level left them (the solve with the costs keeps their room)
            if n in hold:
                M.lb[var] = M.ub[var] = 1.0 if (hold[n] or {}).get("layer") == pad else 0.0
        for (n, s, L), var in z.items():
            if n in hold:
                r_ = hold[n] or {}
                M.lb[var] = M.ub[var] = 1.0 if r_.get("layer") == L and tuple(r_.get("site") or ()) == s else 0.0
    need = lock if lock is not None else (fixed or {}).get("need")
    if need:                                                 # issue 249 (_still_fits): these balls out, each of them
        ex = collections.defaultdict(list)
        for n, var in t.items():
            ex[n].append(var)
        for (n, s_, L), var in z.items():
            ex[n].append(var)
        for (n, s_), var in o.items():
            ex[n].append(var)
        for n in sorted(need):
            M.con([(var, 1.0) for var in ex.get(n, [])], 1.0, INF)
    if fixed is not None and fixed.get("low_floor") is not None:      # issue 251 (the lanes' restore pass): at least
        M.con([(var, 1.0) for var in sorted(_low_vars(B, t, z))], float(fixed["low_floor"]), INF)    # this many out
    if floor:                                                # issue 188 "after_count": the high-priority balls' count kept
        gv = _low_vars(B, t, z)
        M.con([(var, 1.0) for var in list(t.values()) + list(z.values()) + list(o.values()) if var not in gv], float(floor["high"]), INF)
    if fmin is not None:                                     # issue 188 "guided": the count held, the fewest vias at the
        M.obj = [0.0] * len(M.obj)                           # sites the small supplies' class width wants free
        M.con([(var, 1.0) for var in list(t.values()) + list(z.values()) + list(o.values())], float(fmin["count"]), INF)
        for s_, f_ in sorted(fmin["sites"].items()):
            if s_ in v:
                M.obj[v[s_]] += f_
    if smode == "solve":                                     # issue 188: the small level's count and objective
        return _small_solve(P, B, M, small, limit, t, z, o, a, y, ap, tx, jb, zj, sjn, sterms)
    def unheld():
        """Issue 299: check_held before the solve -> its finding as an infeasible solve's info ("clash": the text)."""
        t_c = time.time()
        clash = check_held(M, B, {"via": [z, y, a, ap, o, tv], "pad": [t], "net": [u], "tie": [tx]})
        CHECKS.append(time.time() - t_c)
        return clash and {"status": 2, "message": "what it holds does not fit its rows", "clash": clash, "seconds": round(CHECKS[-1], 1),
                          "vars": len(M.lb), "cons": len(M.lo)}
    gap = 0.5 * W if (capacity or P.solve["prove"] == "count") else 1e-6
    if ph_room:                                              # issue 226: the room itself (whole tracks), the count above it
        gap = 0.5
    if lock is not None:                                     # issue 299: no pair more could be a unit
        gap = 0.5 * w["split"]
    if fixed is not None and fixed.get("zero"):              # issue 251: a question of feasibility (no objective)
        M.obj = [0.0] * len(M.obj)
    if fixed is not None and fixed.get("lanes_only") and LI:   # issue 252: level 3's batch 1 with the count's number
        M.obj = [0.0] * len(M.obj)                           # held (low_floor): the best-effort lanes' mm only
        for gid, (f_, h_, r_) in LI.items():
            M.obj[f_] -= ind["spec"][gid]["value"]
            M.obj[h_] -= LANE_THIN_PREF
        gap = LANES_GAP
    if fixed is not None and fixed.get("min_move"):          # issue 252: the count held (low_floor), the fewest plane
        M.obj = [0.0] * len(M.obj)                           # vias moved off their sites
        for (n, s_), var in list(a.items()) + list(ap.items()):
            if n in (fixed.get("move") or ()) and site_of(n) is not None and s_ != site_of(n):
                M.obj[var] += 1.0
    if least is not None:                                    # issue 167: the low-priority second solve
        lay = least["layer"]
        low_t = [(var, lay.get(pad, 0.0)) for n, var in t.items() if B.balls[n].kind == "low"]
        low_z = [(var, lay.get(L, 0.0)) for (n, s, L), var in z.items() if B.balls[n].kind == "low"]
        rings = least.get("ring") or []                      # issue 169: a low-priority via's weight by its ring
        ring_of = {var: B.ring(B.balls[n].c, B.balls[n].r) for (n, s, L), var in z.items() if B.balls[n].kind == "low"}
        rw = lambda var: rings[ring_of[var] - 1] if ring_of[var] <= len(rings) else 1.0
        per = max(list(lay.values()) + [0.0])
        VW = 1.0 + per * sum(1 for b in B.balls.values() if b.kind == "low")
        M.obj = [0.0] * len(M.obj)
        for var, c in low_t:
            M.obj[var] = c
        for n in least.get("dear_pad") or ():                # issue 211 round 4: a starved low-priority ball (_low_room)
            if n in t:                                       # leaves by a via where one can be had
                M.obj[t[n]] = VW * max([1.0] + [float(x) for x in rings]) + per + 1.0
        for var, c in low_z:
            M.obj[var] = VW * rw(var) + c
        for var in getattr(M, "pair_line", ()):              # issue 222: a pair's vias not in line, below a via
            M.obj[var] = 1.0
        M.con([(var, 1.0) for var, _ in low_t + low_z], float(least["count"]), INF)
        if least.get("fix") is not None:                     # issue 169: the low-priority balls as the second solve left them,
            F2 = least["fix"]                                # then as many ties as they leave (one each)
            for n, var in t.items():
                if B.balls[n].kind == "low":
                    M.lb[var] = M.ub[var] = 1.0 if F2.get(n, {}).get("layer") == pad else 0.0
            for (n, s_, L), var in z.items():
                if B.balls[n].kind == "low":
                    on = F2.get(n, {}).get("layer") == L and tuple(F2[n].get("site") or ()) == s_
                    M.lb[var] = M.ub[var] = 1.0 if on else 0.0
            M.obj = [0.0] * len(M.obj)
            for var in tx.values():
                M.obj[var] = -1.0
        gap = 0.5 if all(float(c).is_integer() for c in list(lay.values()) + list(least.get("ring") or [])) else 1e-6
        if P.solve.get("least_nodes") and least.get("fix") is None:     # issue 241: a node limit (benchmarks: a limit
            M.node_limit = P.solve["least_nodes"]                         # that does not depend on the machine's speed)
        if P.solve.get("least_gap") and least.get("fix") is None:   # 241: stop within it
            M.rel_gap = P.solve["least_gap"]
        no = unheld()
        if no:
            return None, no
        x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap, presolve=presolve, step=step)
        if getattr(M, "unit_rows", None) is not None:        # issue 246
            info["unit_rows"] = M.unit_rows
        if x is None:
            return None, info
        if B.tie_cands or B.diag_cands:
            strip = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)): [p, q] for p, q in B.tie_cands}
            info["ties"] = sorted(strip[e] if e[0] != "d" else [e[2], e[3]] for e, var in tx.items() if x[var] > 0.5)
        raw = {}
        for n, var in t.items():
            if x[var] > 0.5 and B.balls[n].kind == "low":
                raw[n] = {"site": None, "layer": pad}
        for (n, s, L), var in z.items():
            if x[var] > 0.5 and B.balls[n].kind == "low":
                raw[n] = {"site": list(s), "layer": L}
        moved_ = (fixed or {}).get("move") or set()          # issue 211 round 4: the plane balls it may move
        for (n, s), var in list(a.items()) + list(ap.items()):
            if n in moved_ and x[var] > 0.5:
                raw[n] = {"site": list(s), "layer": None}
        return raw, info
    if os.environ.get("FANOUT_SOLVE_DUMP"):                   # issue 245, a debugging aid: which variable is which ball's
        M.dump_labels = {"site": {var: [n, list(s_)] for (n, s_), var in list(a.items()) + list(y.items()) + list(ap.items()) + list(o.items())},
                         "pad": {var: n for n, var in t.items()},      # via site and layer, for replays
                         "via": {var: [n, list(s_), L] for (n, s_, L), var in z.items()}}
    no = unheld()
    if no:
        return None, no
    x, info = M.solve(limit, P.solve["seed"], P.solve["threads"], gap, presolve=presolve, step=step)
    info["out_weight"] = W
    if getattr(M, "unit_rows", None) is not None:            # issue 246
        info["unit_rows"] = M.unit_rows
    if x is None:
        return None, info
    if LI:                                                   # issue 251: each best-effort lane's state in this solution
        info["lanes_state"] = {gid: ("full" if x[f_] > 0.5 else "thin" if x[h_] > 0.5 else "released")
                               for gid, (f_, h_, r_) in sorted(LI.items())}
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
    for (n, s, L), var in zt.items():                        # issue 178: a wide = "unit" ball's track wide or not
        if raw.get(n, {}).get("layer") == L and raw[n]["site"] == list(s):
            raw[n]["wide"] = bool(x[var] < 0.5)
    for (lead, joiner, sl, sj, L), var in jn.items():        # ... and the joins
        if x[var] > 0.5:
            raw[joiner]["join"] = lead
            raw[joiner].pop("wide", None)
    if sfix is not None:                                     # issue 188: the small level's joins as it left them
        _small_joins(raw, sfix)
    if B.tie_cands or B.diag_cands:
        strip = {B.tie_strip((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r)): [p, q] for p, q in B.tie_cands}
        info["ties"] = sorted(strip[e] if e[0] != "d" else [e[2], e[3]] for e, var in tx.items() if x[var] > 0.5)
    if more is not None:                                     # issue 252: the more vias, [ball, site], each a via there
        info["more_vias"] = sorted([n, list(s)] for (n, s), var in list((getattr(M, "more_bones", None) or {}).items()) + list(tv.items())
                                   if x[var] > 0.5)
    if units:                                                # issue 160: the pairs that leave as one unit
        info["coupled"] = sorted([p, q] for p, q in soft + hard
                                 if sum(x[var] for U in units.values() for var in U["mm"].get((p, q), {}).values()) > 0.5)
    movers = sum(1 for n, r in raw.items() if r["layer"] or (B.balls[n].kind == "via" and r["site"]))
    info["out"] = movers
    if "bound" in info and lock is None:                     # no solution has more balls out than this
        slack = (corridor_bound(P, B, P.cost["corridor"]) if ph_room else 0.0) if capacity else cost_bound(P, B)
        slack -= VNEED_GAIN * W * sum(1 for n in vneed if n in B.balls and B.balls[n].kind in ("signal", "low"))   # issue 228
        info["bound_out"] = movers if info["status"] == 0 else int(math.floor((info["bound"] + slack) / W + 1e-6))
    return raw, info


ROUTE_END = None      # issue 196 follow-up: now() when [solve] route_time runs out (None: no limit); issue 245: the
ROUTE_P = [None]      # virtual clock with [solve] limit = "nodes" (ROUTE_P: route()'s P, for now())


def _route_limit(P):
    """One path solve's time limit: [solve] time, at most what route_time has left (at least 30 s)."""
    t = max(30.0, P.solve["time"])
    return t if ROUTE_END is None else min(t, max(30.0, ROUTE_END - now(P)))


def _route_spent():
    out = ROUTE_END is not None and now(ROUTE_P[0]) >= ROUTE_END
    if out:
        _trace("clock route_time: spent")
    return out


def route(P, B, raw, ties=(), coupled=(), light=frozenset(), free=False):
    """Vias and layers fixed: each layer's tracks as an integral least-cost flow. -> {layer: {flow: [[a, b, n]]}},
    {layer: {flow: [[node, n]]}} sinks, {ball: node} where each path starts, [balls that found no way], {ball: flow}
    and {ball: side} of the pairs that have a flow of their own, {layer: {P ball: unit}} the pairs that leave as one
    unit and [pairs] whose unit crossed another track or flipped when laid out, left as two tracks (issue 160).
    ties: the chosen ties [[ball, ball]], whose strips no pad-layer track passes (issue 153);
    coupled: the pairs the assignment left as units (kept as such far above the low-priority balls; the other pairs become
    units where that costs less than [cost] split).

    A pair leaves by one side. The flow of a class does not know pairs: the two tracks of one may part round a corner
    of the array. A pair found so (its two paths end on no common side) gets a flow of its own, two tracks that
    choose one side, and the layer is solved again, until no pair is split. A pair that leaves as a unit (issue 160)
    is one path of its class's pair flow from the node where its two tracks meet, each of which runs alone at most
    B.join steps to there.
    Issue 299: light: balls whose track is dropped before any other one's (_freeze: level 1's supply tracks, which
    are decided again after it); free: the frozen pairs' lone ways open (_pad_crossers' question). No track that
    moves crosses a frozen one (_sides, in the layer's model); one that does all the same closes that point to the
    movers and is said in the log."""
    w = dict(P.cost)
    if w["length"] <= 0:
        w["length"] = data.COST["length"]                    # a path needs a length cost to be a path
    from Tools.KiCadDesignTools.planning.fanout import product
    vias = {tuple(r["site"]) for r in raw.values() if r["site"]}
    if P.caps.get("more_vias") and getattr(B, "cap_fix", None):     # issue 252: the parts' more vias are vias here too
        vias |= {tuple(m_["site"]) for m_ in more_vias_of(B, raw)}
    vias |= {tuple(m_["site"]) for m_ in own_vias_of(B, raw)}      # issue 295: and the parts' own vias
    for n, r in raw.items():
        if r["site"]:
            B.balls[n]._site = tuple(r["site"])
    blocked = set()
    for p, q in ties:
        k = tie_key(B, p, q)
        if k[0] == "d":                                      # issue 167: a diagonal tie closes its site's four strips
            i, j = k[1]
            blocked |= {((i - 1, j), (i, j)), ((i, j), (i + 1, j)), ((i, j - 1), (i, j)), ((i, j), (i, j + 1))}
        else:
            blocked.add(k)
    B._lclosed = {"pad_nodes": set(), "pad": set(), "in": set()}      # issue 226: what the line sites' vias and bones close
    for n, r in sorted(raw.items()):                         # issue 211: a dog-bone to an empty position fills the
        if r["site"] and len(r["site"]) == 3 and tuple(r["site"]) in B.empty_sites:      # pad-layer strip it crosses
            blocked.add(data.empty_cross(B, n, tuple(r["site"])))
        if r["site"] and len(r["site"]) == 3 and tuple(r["site"]) in getattr(B, "mid_sites", {}):    # issue 226: and a
            e_, n_ = data.bone_fx(B, n, tuple(r["site"]))                # midpoint's bone, which closes a node too
            blocked.update(e_)
            B._lclosed["pad_nodes"].update(n_)
    for m in sorted(s_ for s_ in vias if s_ in (getattr(B, "line_fx", None) or {})):
        B._lclosed["pad"].update(B.line_fx[m]["pad_closed"])
        B._lclosed["in"].update(B.line_fx[m]["in_closed"])
    flows, sinks, start, lost, own, side_of, units, crossed = {}, {}, {}, [], {}, {}, {}, set()
    reasons = {}
    hard = {tuple(pq) for pq in coupled}
    # issue 178: the tracks the assignment left wide stay so above the low-priority balls (with low-priority balls the first
    # level's choice is not kept: their level counts every such track narrow, the paths then make it wide where that
    # costs less than [cost] thin, a low-priority ball weighing more); its joins' strips are closed, a joined ball has no path
    # of its own (its track is the lead's)
    lows_ = any(b.kind == "low" for b in B.balls.values())
    B._wide_hard = set() if lows_ else {n for n, r in raw.items() if r.get("wide")}
    B._jblock, B._jside = collections.defaultdict(set), collections.defaultdict(set)
    for n, r in raw.items():
        if r.get("join_kind") == "tie":                      # issue 252: tied on the pad layer, its strip closed there
            bl, bj = B.balls[r["join"]], B.balls[n]
            blocked.add(B.tie_strip((bl.c, bl.r), (bj.c, bj.r)))
        elif r.get("join"):
            B._jblock[r["layer"]].add(data.join_strip(raw[r["join"]]["site"], r["site"]))
            B._jside[r["join"]] |= set(join_side(B, tuple(raw[r["join"]]["site"]), tuple(r["site"])))
    route.wide = {}
    global ROUTE_END
    rt = P.solve.get("route_time")
    ROUTE_P[0] = P
    ROUTE_END = now(P) + float(rt) if rt else None          # issue 196 follow-up: the path step's budget
    route.cut = []                                           # ... and what it cut off
    route.stuck, route.jams = {}, {}                         # issue 220 (round 3): {layer: {node: limit / tracks}}
    B._nowide = set()                                        # issue 178: wide tracks that crossed another when laid out
    B._wblock = collections.defaultdict(set)                 # ... and the nodes where they crossed
    sfix = getattr(B, "_small", None)                        # issue 188: the small supplies' paths, as fixed
    fixed_path = {n: r for n, r in (sfix["balls"].items() if sfix else ()) if r.get("nodes") and raw.get(n, {}).get("layer") == r["layer"]}
    FZ = getattr(B, "_frozen", None)                         # issue 299: level 1's signals as laid: no movers, each its
    fzb = FZ["balls"] if FZ else {}                          # one path "frozen:<ball>", for the laying-out; in the
    for L in B.layers:                                       # layer's model the key FZ_KEY (_flows)
        movers = [n for n, r in raw.items() if r["layer"] == L and not r.get("join") and n not in fixed_path and n not in fzb]
        mine_s = sorted(n for n, r in fixed_path.items() if r["layer"] == L)
        ffl, fsk, fst, fown, fside, funits = {}, {}, {}, {}, {}, {}
        for n, r_ in sorted(fzb.items()):
            if r_["layer"] == L and r_["nodes"]:
                nd, k_ = r_["nodes"], "frozen:" + n
                ffl[k_], fsk[k_] = [[list(p), list(q), 1] for p, q in zip(nd, nd[1:])], [[list(nd[-1]), 1]]
                fst[n], fown[n] = list(nd[0]), k_
                if n in FZ["side"]:
                    fside[n] = FZ["side"][n]
        if ffl:
            funits = copy.deepcopy(FZ["units"].get(L, {}))
            flows[L], sinks[L] = dict(ffl), dict(fsk)
            start.update(fst), own.update(fown), side_of.update(fside)
            if funits:
                units[L] = dict(funits)
        with_fz = lambda fl, sk, st, mine, chosen, un: (dict(fl, **ffl), dict(sk, **fsk), dict(st, **fst), dict(mine, **fown),
                                                        dict(chosen, **fside), dict(un or {}, **funits))
        if mine_s:                                           # issue 188: each a flow of its own, its one path
            flows.setdefault(L, {}), sinks.setdefault(L, {})
            for n in mine_s:
                nd = [tuple(q) for q in fixed_path[n]["nodes"]]
                flows[L][small_name(n)] = [[list(p), list(q), 1] for p, q in zip(nd, nd[1:])]
                sinks[L][small_name(n)] = [[list(nd[-1]), 1]]
                start[n], own[n] = list(nd[0]), small_name(n)
        if not movers:
            continue
        pairs = [(p, q) for p, q in B.pairs if raw.get(p, {}).get("layer") == L and raw.get(q, {}).get("layer") == L
                 and not {p, q} & set(fzb)]
        apart, nounit, block, ban = [], set(), set(), set()
        # issue 220 (round 3): the cells the integer model was given (B._cell_lim, _solve_bga) hard from the start
        jam = dict((getattr(B, "_cell_lim", None) or {}).get(L, {}))
        jam_cost, jam_r, stuck, last_j = (JAM_HARD if jam else JAM_COST), 0, set(jam), {}
        n_w = sum(1 for n in movers if (B.balls[n].kind == "track" and B.balls[n].unit) or data.sig_unit(B.balls[n]))   # issue 178
                                                             # (279): rounds for crossings
        off = set(FZ["lone"].get(L, ())) if FZ and not free else set()     # issue 299: the points closed to the movers (_keep_out)
        n_off = len(off)
        for round_ in range(4 * len(pairs) + 4 + 2 * JAM_ROUNDS + 2 + 2 * n_w + (FZ_ROUNDS if ffl else 0)):
            if round_ and _route_spent():                    # issue 196 follow-up: the last layout stands
                route.cut.append({"layer": L, "what": "rounds", "after": round_})
                break
            fl, sk, st, gone, mine, chosen, un = _route_layer(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban,
                                                              jam=jam, jam_cost=jam_cost, off=off, light=light)
            if ffl and not free:                             # issue 299: laid out with the frozen tracks (as the product
                got, need, keep = product.layer_paths(B, L, *with_fz(fl, sk, st, mine, chosen, un), lambda n: raw[n]["layer"] == L)
                wt, room = product.wide_room(B, L, dict(mine, **fown), got, vias, B._jblock.get(L, set()))     # does), a mover that
                _, _, _, cross = product.embed(B, L, got, {n: B.balls[n]._site for n in got if raw[n]["site"]}, need=need, keep=keep,
                                               weight=wt, room=room)
                hit = {tuple(c["node"]) for c in cross if len(set(c["balls"]) & set(fzb)) == 1} - off
                if hit and len(off) - n_off < FZ_SHUT_MAX:   # crosses one although _sides holds every flow to its side:
                    off |= hit                               # the last resort, that point closed to the movers, again
                    _say("paths on %s: %s cross at %s, the point closed to the tracks that move (the sides' rows did not "
                         "hold it)" % (L, "; ".join(sorted({" / ".join(sorted(c["balls"])) for c in cross if tuple(c["node"]) in hit})),
                                       ", ".join(str(list(q)) for q in sorted(hit))))
                    continue
            if un:                                           # issue 160: a unit that, laid out, crosses or flips
                got, need, keep = product.layer_paths(B, L, *with_fz(fl, sk, st, mine, chosen, un), lambda n: raw[n]["layer"] == L)
                paths, lanes, _, cross = product.embed(B, L, got, {n: B.balls[n]._site for n in got if raw[n]["site"]},
                                                       need=need, keep=keep)
                bad = product.unit_faults(B, L, paths, lanes, un, cross)
                new = {(p, tuple(c["node"])) for p, why in bad.items() if why.startswith("crosses ")
                       for c in cross if set(c["balls"]) & set(un[p]["pair"])} - block
                turn = set()
                for p, why in bad.items():                   # issue 164: the strip of a U-turn barred to the unit
                    if why == "turns back":
                        pa = [tuple(q) for q in paths[un[p]["pair"][0]]]
                        i0 = pa.index(tuple(un[p]["meet"]))
                        d = [(y[0] - x[0], y[1] - x[1]) for x, y in zip(pa[i0:], pa[i0 + 1:])]
                        turn |= {(p, (min(pa[i0 + i + 1], pa[i0 + i + 2]), max(pa[i0 + i + 1], pa[i0 + i + 2])))
                                 for i in range(len(d) - 2) if d[i] == (-d[i + 2][0], -d[i + 2][1])}
                new |= turn - ban
                if new:                                      # issue 164: keep other tracks off where it crossed
                    block |= {x for x in new if len(x[1]) == 2 and not isinstance(x[1][0], tuple)}
                    ban |= {x for x in new if isinstance(x[1][0], tuple)}
                    continue
                if bad:
                    nounit |= {tuple(un[p]["pair"]) for p in bad}
                    for p, why in sorted(bad.items()):
                        near = set(un[p]["pair"]) | set(why.split()[1:])
                        FAULTS.append({"bga": B.ref, "layer": L, "pair": un[p]["pair"], "why": why,
                                       "paths": {n: paths.get(n) for n in sorted(near)},
                                       "at": [c["node"] for c in cross if set(c["balls"]) & set(un[p]["pair"])]})
                    continue
            # issue 164 (K115): a cell whose bends the geometry step cannot draw: fewer tracks through it, at a cost.
            # Issue 220 (round 3): a cell that still does not draw is tightened again (the tracks through it now less
            # one; before, it was dropped after its first row and the layer accepted with the jam: K276); after
            # JAM_ROUNDS such rounds, or when the solve paid the price rather than move, the price is JAM_HARD (above
            # every low-priority ball and kept unit, below a high-priority ball) and the cells are `stuck` (_solve_bga gives them to
            # the low-priority level as hard rows); still jammed after the hard rounds: route.jams
            got_j = cell_jams(P, B, L, raw, *with_fz(fl, sk, st, mine, chosen, un))
            tighter = {n: k for n, k in got_j.items() if k < jam.get(n, INF)}
            if tighter and jam_r < JAM_ROUNDS * (2 if jam_cost == JAM_HARD else 1):
                jam.update(tighter)
                jam_r += 1
                if jam_cost == JAM_HARD:
                    stuck |= set(tighter)
                continue
            if got_j and jam_cost < JAM_HARD:
                jam.update(tighter)
                jam_cost, jam_r = JAM_HARD, JAM_ROUNDS
                stuck |= set(got_j)
                continue
            last_j = got_j
            if any(str(v).startswith("wide:") for v in mine.values()):
                # issue 178: laid out, a wide track that crosses another (its flow knows nothing of the others' order and
                # a change of tails would overfill a strip) leaves narrow ("cross") and the layer is solved again
                got, need, keep = product.layer_paths(B, L, *with_fz(fl, sk, st, mine, chosen, un), lambda n: raw[n]["layer"] == L)
                wt, room = product.wide_room(B, L, dict(mine, **fown), got, vias, B._jblock.get(L, set()))
                _, _, _, cross = product.embed(B, L, got, {n: B.balls[n]._site for n in got if raw[n]["site"]}, need=need, keep=keep,
                                               weight=wt, room=room)
                hits = [c for c in cross if set(c["balls"]) & (set(wt or {}) - set(fown)) or    # (issue 299: a frozen wide
                        (set(c["balls"]) & set(wt or {}) and set(c["balls"]) - set(fown))]      # one with a mover)
                new_n = {tuple(c["node"]) for c in hits} - B._wblock[L]
                if new_n:                                    # first: no other track through that node with a wide one
                    B._wblock[L] |= new_n
                    continue
                bad_w = {n for c in hits for n in c["balls"] if n in (wt or {}) and n not in fown} - B._nowide
                if bad_w:                                    # then: those leave narrow
                    B._nowide |= bad_w
                    continue
            ends = {}
            for k in fl:
                if k.startswith("unit:"):                    # a unit's two tracks end together
                    continue
                flow = {(tuple(a), tuple(b2)): n for a, b2, n in fl[k]}
                snk = {tuple(n): m for n, m in sk[k]}
                starts = {n: tuple(q) for n, q in st.items() if (mine.get(n) == k if k in mine.values() else (n not in mine and str(B.balls[n].cls) == k))}
                for n, (path, _, _) in product._paths(B, L, k, flow, snk, starts).items():
                    ends[n] = [sd for sd in B.rim_sides(L, path[-1]) if sd in B.classes[B.balls[n].cls]["sides"]]
            split = [(p, q) for p, q in pairs if (p, q) not in apart and p in ends and q in ends and not set(ends[p]) & set(ends[q])]
            if not split:
                break
            apart += split
        if stuck:                                            # issue 220 (round 3)
            route.stuck[L] = {n: jam[n] for n in sorted(stuck) if n in jam}
        if last_j:
            route.jams[L] = {n: k + 1 for n, k in sorted(last_j.items())}
        flows[L], sinks[L] = dict(fl, **flows.get(L, {})), dict(sk, **sinks.get(L, {}))     # issue 188: and the small paths
        start.update(st), own.update(mine), side_of.update(chosen)
        if un:
            units[L] = dict(un, **funits)
        crossed.update(nounit)
        lost += gone
        made = {tuple(u["pair"]) for u in (un or {}).values()}
        free = ROUTE_INFO[-1].get("objective") if ROUTE_INFO else None
        for pq in pairs:                                     # issue 164: why each pair that is not a unit
            if pq not in made and pair_strict(B, *pq) and set(pq) <= set(gone) and pq not in nounit:
                # issue 222: a strict pair the paths left in: why not as a unit (as the others' split)
                if _route_spent():
                    reasons[pq[0]] = {"why": "budget", "delta": None}
                else:
                    reasons[pq[0]] = why_split(P, B, L, movers, vias, w, [a for a in apart if a != pq], blocked, hard, nounit - {pq},
                                               block, ban, pq, [g for g in gone if g not in pq], jam, off, light)
                    reasons[pq[0]].pop("obj", None)
                    reasons[pq[0]]["delta"] = None
                reasons[pq[0]]["lost"] = True
                continue
            if pq not in made and pair_ready(B, *pq) and not (set(pq) & set(gone)) and _route_spent():
                reasons[pq[0]] = {"why": "budget", "delta": None}            # issue 196 follow-up
                route.cut.append({"layer": L, "what": "why_split", "ball": pq[0]})
            elif pq not in made and pair_ready(B, *pq) and not (set(pq) & set(gone)):
                reasons[pq[0]] = why_split(P, B, L, movers, vias, w, [a for a in apart if a != pq], blocked, hard, nounit - {pq},
                                       block, ban, pq, gone, jam, off, light)
                reasons[pq[0]]["delta"] = None if free is None or reasons[pq[0]].get("obj") is None else round(free - reasons[pq[0]].pop("obj"), 3)
        for n in movers:                                     # issue 178: each wide = "unit" track wide, or why not
            b = B.balls[n]
            if data.sig_unit(b):                             # issue 279: a must signal out at its width, or left and why
                if n not in gone:
                    route.wide[n] = {"wide": str(mine.get(n, "")).startswith("wide:")}
                elif n in B._nowide:
                    route.wide[n] = {"wide": False, "why": "cross", "left": True}
                elif _route_spent():
                    route.wide[n] = {"wide": False, "why": "budget", "left": True}
                    route.cut.append({"layer": L, "what": "why_thin", "ball": n})
                else:
                    route.wide[n] = dict(why_thin(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, n, gone, jam, off, light),
                                         wide=False, left=True)
                continue
            if b.kind != "track" or not b.unit or n in gone:
                continue
            if str(mine.get(n, "")).startswith("wide:"):
                route.wide[n] = {"wide": True}
            elif n in B._nowide:
                route.wide[n] = {"wide": False, "why": "cross"}
            elif _route_spent():                             # issue 196 follow-up: not asked why
                route.wide[n] = {"wide": False, "why": "budget"}
                route.cut.append({"layer": L, "what": "why_thin", "ball": n})
            else:
                route.wide[n] = dict(why_thin(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, n, gone, jam, off, light), wide=False)
    route.why = reasons
    ROUTE_END = None
    return flows, sinks, start, sorted(lost), own, side_of, units, sorted(list(pq) for pq in crossed)


def why_thin(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, n, gone, jam=None, off=frozenset(), light=frozenset()):
    """Issue 178: why the wide = "unit" ball n leaves layer L narrow: the layer solved again with its track forced wide
    (the via sites and layers as they are). -> {"why": "room" (no wide way out with these vias), "ball" (it would cost
    the balls named, low-priority balls too: "balls"), "time" (the path model stopped at its time limit), "cell" (its wide
    way passes a cell the geometry step does not draw: cell_jams), "cost" (a wide way exists at no ball's expense; the
    costs chose the narrow one); "cross" (route: laid out, it crossed another track) comes from route itself}."""
    got = _route_layer(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, jam=jam, force_wide=n, off=off, light=light)
    if got is None:
        return {"why": "room"}
    more = sorted(set(got[0]) - set(gone))
    if more:
        return {"why": "ball", "balls": more}
    if got[1]["status"] == 1:
        return {"why": "time"}
    if got[1].get("jam_over", 0.0) > 0.5:
        return {"why": "cell"}
    return {"why": "cost"}


def why_split(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, pq, gone, jam=None, off=frozenset(), light=frozenset()):
    """Issue 164: why the pair pq leaves layer L as two tracks: the layer solved again with the pair forced to one unit
    (the via sites and layers as they are). -> {"why": "join" (no node within join that both reach), "room" (no way
    for the unit to the rule area's edge with these vias), "ball" (the unit would cost the balls named: "balls"),
    "time" (the path model stopped at its time limit), "far" (as a unit a track would run alone longer than [pairs]
    uncoupled: "alone" the estimates), "layout" (a way exists but laid out it still crosses or turns
    back)}."""
    got = _route_layer(P, B, L, movers, vias, w, apart, blocked, hard, nounit, block, ban, force=pq, jam=jam, off=off, light=light)
    if got == "join":
        return {"why": "join"}
    if got is None:
        return {"why": "room"}
    lost, info = got[0], got[1]
    res = lambda d: dict(d, obj=info.get("objective"))
    more = sorted(set(lost) - set(gone))
    if more:
        return res({"why": "ball", "balls": more})
    if info["status"] == 1:
        return res({"why": "time"})
    u = got[7].get(pq[0]) if got[7] else None
    if u:                                                    # the tracks alone longer than [pairs] uncoupled
        est = [round(lone_mm(B, L, n, None, [tuple(q) for q in u["ways"][n]]), 3) for n in pq]
        if max(est) > P.pairs["uncoupled"] + 1e-9:
            return res({"why": "far", "alone": est})
    return res({"why": "layout"})


def cell_jams(P, B, L, raw, fl, sk, st, mine, chosen, un):
    """Issue 164 (K115): layer L as the solver left it, drawn by the geometry step on its own (this layer's tracks, every
    via): the cells whose bends cannot be drawn. -> {node: the tracks through it less one (units count two)}. Issue 299:
    a cell only level 1's frozen tracks pass is none of them (no track can be taken out of it)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry, product
    here = lambda n: raw.get(n, {}).get("layer") == L
    got, need, keep = product.layer_paths(B, L, fl, sk, st, mine, chosen, un, here)
    if not got:
        return {}
    # "plan": False (issue 173): the lanes as the model counts them, not kept off the low-priority balls' planned vias (the
    # assignment's results stay as they were); "space_first": False (issue 175): the lanes without the wide ones, as
    # the model counts the strips (track + clearance), so that the cells judged here are the ones they were; "shift":
    # False (issue 177): no lane moved for a width; "pair_one": False (issue 181): the pairs' lanes and pitch as before
    # (a unit's at `wide` + pair_gap), so that the cells judged here are the ones they were and the assignment stays
    # "repair": False (issue 228 round 4): a cell the solver's lanes do not fit stays a jam here, whatever the geometry
    # step's local repair would make of the finished drawing (in the paths step it hid jams the final drawing kept, and
    # cost an hour of LPs)
    D = {"balls": {}, "crossings": [], "ties": [], "no_via": [], "plan": False, "space_first": False, "shift": False, "pair_one": False,
         "repair": False,
         "pairs": [{"pair": B.pair_base.get(u["pair"][0]), "balls": list(u["pair"]), "layer": L, "unit": True, "why": None} for u in un.values()]}
    ov_ = own_vias_of(B, raw)                                # issue 295: the parts' own vias stand there too
    if ov_:
        D["own_vias"] = ov_
    for n, b in B.balls.items():
        r = raw.get(n, {})
        path = got.get(n)
        side = None
        if path:
            side = need.get(n) or next((sd for sd in B.rim_sides(L, tuple(path[-1])) if sd in B.classes[b.cls]["sides"]), None)
        D["balls"][n] = {"net": b.net, "via": {"site": list(r["site"])} if r.get("site") else None,
                         "layer": L if path else None, "nodes": [list(q) for q in path] if path else None,
                         "exit": {"side": side} if path else None}
        if path and (str(mine.get(n, "")).startswith("wide:") or (str(mine.get(n, "")).startswith("frozen:") and data.sig_unit(b))):   # issue 178: its lanes at its width
            D["balls"][n]["wide"] = True
    def cells(D):
        """The points whose cells do not draw."""
        try:
            G = geometry.draw_bga(P, B, D)
        except data.FanError:
            return []
        ks = [re.search(r"cell \[(-?\d+), (-?\d+)\]", pr["text"]) for pr in G["problems"] if pr["kind"] == "cell" and pr["layer"] == L]
        return [(int(k.group(1)), int(k.group(2))) for k in ks if k]
    out, bad = {}, cells(D)
    in_unit = {tuple(q) for u in un.values() for b_ in u["pair"] for q in got.get(b_, ())}
    if in_unit & set(bad):                                   # issue 299: a cell with a pair unit in it is judged at the
        real = set(cells(dict(D, pair_one=True)))            # pair's own width too, as the geometry step draws it: the
        bad = [n for n in bad if n not in in_unit or n in real]      # RK3568 SoC's L6 (14, 24), AD14 / AC14 alone in it,
    for n in bad:                                            # 0.0019 mm short at 0.2216 pitch, fits at its class's 0.21
        fz_ = {nm for nm in got if str(mine.get(nm, "")).startswith("frozen:")}
        through = [nm for nm, path in got.items() if n in [tuple(q) for q in path]]
        if through and set(through) <= fz_:
            continue
        # issue 299: the frozen tracks there count too (as the rows count them, frozen_at), and stay: the limit never
        # below them
        stay = frozen_at(B, L, n) if fz_ else 0
        out[n] = max(sum(1 for nm in through if nm not in fz_) + stay - 1, stay)
    return out


def frozen_at(B, L, q):
    """Issue 299: the frozen tracks that arrive at the lattice point q of layer L (_flows' FZ_KEY: what runs into it and
    what starts there)."""
    f = ((getattr(B, "_frozen", None) or {}).get("flow") or {}).get(L) or {"use": {}, "start": {}}
    return f["start"].get(q, 0) + sum(k for (_, b), k in f["use"].items() if b == q)


def _cell_rows(M, B, L, f, src, wts, wkeys):
    """Issue 220 (round 3): the cells of layer L the paths could not draw (B._cell_lim {layer: {node: limit}}, set by
    _solve_bga from route.stuck) as hard rows of the integer model: the tracks arriving at that lattice point (each
    flow into it, a pair unit two, a wide unit its k, and what starts there) at most the limit. The cell capacity the
    strips do not carry (K276); without B._cell_lim nothing."""
    lim_ = (getattr(B, "_cell_lim", None) or {}).get(L)
    if not lim_:
        return
    wt = dict(wts)
    wt.update({k: float(k[2]) for k in wkeys})
    for nd, lim in sorted(lim_.items()):
        terms = []
        for k_, edges in f.items():
            k_w = float(wt.get(k_, 1.0))
            for (a_, b_), (f1, f2) in edges.items():
                if b_ == nd:
                    terms.append((f1, k_w))
                elif a_ == nd:
                    terms.append((f2, k_w))
            terms += [(var, k_w * kk) for var, kk in src.get((k_, nd), [])]
        if terms:
            M.con(terms, -INF, float(lim))


JAM_ROUNDS = 4          # issue 164: at most so many rounds of cells that do not draw, per layer
JAM_COST = 5000.0       # per track more through such a cell than it had less one: far below a ball, above a split
JAM_HARD = 6.0e5        # issue 220 (round 3): the same once the soft rounds have not cleared it: above a low-priority ball
                        # (1e6 / (1 + low-priority balls), < 5e5 with one) and a kept unit (0.5e6 / (1 + n) < 2.5e5 each),
                        # below a high-priority ball (1e6)


def _route_layer(P, B, L, movers, vias, w, apart, blocked=frozenset(), hard=frozenset(), nounit=frozenset(), block=frozenset(),
                 ban=frozenset(), force=None, jam=None, force_wide=None, jam_cost=JAM_COST, off=frozenset(), check=False,
                 light=frozenset()):
    """One layer of route(): the classes' flows, one flow for each pair of `apart`, which chooses its side, and
    (issue 160) per class a flow of pair units for the other pairs; `blocked`: pad-layer strips a chosen tie takes;
    `hard`: the pairs kept as units (above the low-priority balls); `nounit`: pairs that leave as two tracks (a unit of
    theirs crossed another track or did not stay side by side when laid out); `block` (issue 164): {(P ball, node)} a
    node no other track may pass when that pair leaves as a unit (it crossed one there when laid out); `ban`:
    {(P ball, (a, b))} a strip that pair's unit may not take (it turned back within one cell there); `force`: a pair
    that must leave as a unit (the check of why it did not, why_split): no meeting node -> "join", no solution -> None;
    `jam` {node: tracks}: a cell the geometry step could not draw (cell_jams), each track more through it costs JAM_COST.
    Issue 178: a [[track]] wide = "unit" ball leaves wide (its class's wide flow, wide_key: k tracks of every strip)
    or narrow at [cost] thin; one the assignment left wide (B._wide_hard) narrow only at the price of a kept pair unit
    (above every low-priority ball); the strips the assignment's joins fill (B._jblock) are closed; `force_wide`: a ball
    that must leave wide (why_thin; no solution -> None). Issue 279: a must signal (data.sig_unit) leaves by its wide
    flow or not at all (lost; B._nowide: no way). Issue 299: level 1's frozen tracks are the constant flow FZ_KEY; `off`:
    the points no mover arrives at (_keep_out: a frozen pair's lone way, a crossing with a frozen track); `check`: no
    solve, only check_held's finding on the model (or None); `light`: balls that weigh as low-priority ones do."""
    M = Lp(P, "route" if force is None and force_wide is None else "route.why")       # issue 245
    key_of = {}
    specs = {}
    for p, q in apart:
        k = "pair:%s:%s" % (p, q)
        key_of[p] = key_of[q] = k
        specs[k] = B.classes[B.balls[p].cls]
    classes = sorted({B.balls[n].cls for n in movers if n not in key_of}) + sorted(specs)
    src = collections.defaultdict(list)
    entry, slack = {}, {}
    on = set(movers)
    pl = [(p, q) for p, q in B.pairs if p in on and q in on and (p, q) not in apart and (p, q) not in nounit and pair_ready(B, p, q)]
    n_hard = sum(1 for pq in pl if pq in hard)
    unit_w = [n for n in movers if ((B.balls[n].kind == "track" and B.balls[n].unit) or data.sig_unit(B.balls[n]))
              and n not in getattr(B, "_nowide", ())]       # issue 178 (279: a must signal's unit too)
    hard_w = [n for n in unit_w if n in getattr(B, "_wide_hard", ())]
    wkeys = sorted({wide_key(B.balls[n]) for n in unit_w})
    jblock = getattr(B, "_jblock", {}).get(L, set())
    # a ball without a path costs 1e6; a low-priority ball (issue 156) less than that over all of them: never a high-priority ball
    # for any number of low-priority balls. Issue 160: a pair the assignment left as a unit is kept so above all the
    # low-priority balls (each such pair worth less than a ball over all of them); issue 178: so is a track it left wide
    keep = 0.5e6 / (1 + n_hard + len(hard_w))
    light_ = {n for n in movers if B.balls[n].kind == "low" or n in light}
    low_w = (keep if n_hard or hard_w else 1e6) / (1 + len(light_))
    nodes_of = {}
    sfix = getattr(B, "_small", None)                        # issue 188: the small supplies' nodes and join strips
    blk = sfix["nodes"].get(L, set()) if sfix else set()
    sstrips = sfix["strips"].get(L, set()) if sfix else set()
    for n in movers:
        b = B.balls[n]
        nodes_of[n] = [s for s in b.corners() if s not in vias] if L == B.pad_layer else B.feed(L, b._site)
        if blk:
            nodes_of[n] = [q for q in nodes_of[n] if q not in blk]
        if n in getattr(B, "_jside", {}):                     # issue 178: a joined lead leaves away from the join
            nodes_of[n] = [q for q in nodes_of[n] if q not in B._jside[n]]
    U = None
    if pl:
        lim = {pq: pair_limit(B, pq[0], L) for pq in pl} if B.pair_cls else P.pairs["uncoupled"]        # issue 222
        U = _pair_units(M, B, L, pl, {n: [(None, q, None) for q in nodes_of[n]] for pq in pl for n in pq},
                        {pq: keep if pq in hard else w["split"] for pq in pl}, B.join, vias if L == B.pad_layer else frozenset(),
                        lone=w["length"] * min(B.px, B.py), limit=lim, long={pq: w["split"] / 2 for pq in pl},
                        centres=None if L == B.pad_layer else {(s_[0], s_[1]) for s_ in vias if len(s_) == 3 and not s_[2]})   # issue 228
    if force is not None:
        if not U or force not in U["mm"]:
            return "join"
        M.con([(v, 1.0) for v in U["mm"][force].values()], 1.0, 1.0)
    wentry, came = {}, {}                                    # came: where each start comes from (_sides)
    for n in movers:
        b = B.balls[n]
        slack[n] = M.var(integer=True, gain=-(low_w if n in light_ else 1e6))
        row = [(slack[n], 1.0)]
        for q in nodes_of[n]:
            x = M.var(integer=True)
            entry[n, q] = x
            came[x] = product.start_angle(B, L, n, q)
            row.append((x, 1.0))
            src[key_of.get(n, b.cls), q].append((x, 1.0))
            if data.sig_unit(b):                             # issue 279: a must signal never leaves narrow
                M.ub[x] = 0.0
        if n in unit_w:                                      # issue 178: narrow at a cost, or wide
            for q in nodes_of[n]:
                M.gain(entry[n, q], -(keep if n in hard_w else w["thin"]))
                if force_wide == n:
                    M.ub[entry[n, q]] = 0.0
                xw = M.var(integer=True)
                wentry[n, q] = xw
                came[xw] = came[entry[n, q]]
                row.append((xw, 1.0))
                src[wide_key(b), q].append((xw, 1.0))
            if force_wide == n:
                M.ub[slack[n]] = 0.0
        if U:
            row += [(v, 1.0) for v, _ in U["ap"].get((n, None), [])]
        M.con(row, 1.0, 1.0)
    for pq in B.pairs if B.pair_cls else ():                 # issue 222: a class pair's two balls out together or not at
        if pq[0] in on and pq[1] in on:                      # all (r2: the paths kept L25 and lost M25, EDP_TX_AUX)
            M.con([(slack[pq[0]], 1.0), (slack[pq[1]], -1.0)], 0.0, 0.0)
    for pq in pl:                                            # issue 222: a strict pair leaves as one unit or stays in
        if pair_strict(B, *pq):
            M.con([(v, 1.0) for v in (U["mm"].get(pq, {}) if U else {}).values()] + [(slack[pq[0]], 1.0)], 1.0, 1.0)
    # issue 206: the lattice points of the vias on empty positions a track starts from (one track out, nothing through)
    # (issue 226: not a corridor midpoint's; issue 299: a frozen ball's too, its track starts there as a mover's does: the
    # RK3568 SoC's L6, D14, E14, found at the end of a whole run. A must signal of k tracks has no such site: the row below)
    ends_ = [getattr(B.balls[n], "_site", None) or () for n in movers] + \
        [r_["site"] or () for r_ in ((getattr(B, "_frozen", None) or {}).get("balls") or {}).values() if r_["layer"] == L]
    estart = {(s_[0], s_[1]) for s_ in ends_ if L != B.pad_layer and len(s_) == 3 and not s_[2]}

    lcl = getattr(B, "_lclosed", None) or {"pad_nodes": set(), "pad": set(), "in": set()}     # issue 226

    def cap(p, q):
        fl, width = B.flank(L, p, q)
        caps = B.caps(L, width)
        if L == B.pad_layer:
            if p in vias or q in vias or (p, q) in blocked:
                return 0, []
            if p in lcl["pad_nodes"] or q in lcl["pad_nodes"] or (p, q) in lcl["pad"]:     # issue 226: a midpoint's via
                return 0, []                                                              # or bone
            st = stand_at(B, L, (p, q), vias)
            c = caps[min(2, sum(1 for i, k in enumerate(fl) if k in B.at or ((k[0], k[1], 0) in vias and (k[0], k[1], 0) in B.empty_sites)
                                or st[i]))]
            near = [k for n in (p, q) for k in B.rim_out(n) if k in vias]       # issue 161: between outward vias
            return (min(c, out_caps(B, width)[len(near)]) if near else c), []
        if ((p[0], p[1], 0) in vias and p not in estart) or ((q[0], q[1], 0) in vias and q not in estart):   # issue 161: an
            return 0, []                                                      # outward via's node (206: its own track out)
        if cap_closed(B, L, p, q):                                            # issue 76: under a capacitor
            return 0, []
        if (p, q) in jblock:                                                 # issue 178: a join fills the strip
            return 0, []
        if blk and (p in blk or q in blk) or (p, q) in sstrips:               # issue 188: a small supply's
            return 0, []
        if (p, q) in lcl["in"]:                                               # issue 226: a corridor midpoint's via
            return 0, []
        return caps[flank_vias(B, L, (p, q), vias)], []                       # (and the midpoints beside the strip)
    n0 = len(M.lb)
    wspec, wwt = {k: B.classes[k[1]] for k in wkeys}, {k: k[2] for k in wkeys}      # issue 178: the wide flows
    if U:
        ukeys = sorted({k for k, _ in U["src"]})
        for key, terms in U["src"].items():
            src[key] += terms
        f, sk, _ = _flows(M, B, L, classes + ukeys + wkeys, src, cap, w, specs={**specs, **{k: B.classes[k[1]] for k in ukeys}, **wspec},
                          weight={**{k: unit_tracks(B, k) for k in ukeys}, **wwt}, use=U["use"], came=came, units=U)
    elif wkeys:
        ukeys = []
        f, sk, _ = _flows(M, B, L, classes + wkeys, src, cap, w, specs={**specs, **wspec}, weight=wwt, came=came)
    else:
        ukeys = []
        f, sk, _ = _flows(M, B, L, classes, src, cap, w, specs=specs, came=came)
    for i in range(n0, len(M.lb)):
        M.integ[i] = 1
    _keep_out(M, B, L, f, src, off, (U or {}).get("at"))
    tracks_of = lambda k_: float(unit_tracks(B, k_)) if k_ in ukeys else float(k_[2]) if k_ in wwt else 1.0
    for n_ in sorted(estart):                                # issue 206: one track at a via's empty position, its own
        terms = [(fv, tracks_of(k_)) for k_, edges in f.items() for (a_, b_), fs in edges.items() if n_ in (a_, b_) for fv in fs]
        if terms:
            M.con(terms, -INF, 1.0)
    jam_ex = []
    for n_, lim in sorted((jam or {}).items()):              # issue 164: fewer tracks through a cell that did not draw
        terms = []
        for k_, edges in f.items():
            wt = tracks_of(k_)
            for (a_, b_), (f1, f2) in edges.items():
                if b_ == n_:
                    terms.append((f1, wt))
                elif a_ == n_:
                    terms.append((f2, wt))
        terms += [(var, 1.0) for (n, q), var in entry.items() if q == n_]
        terms += [(var, float(B.balls[n].unit)) for (n, q), var in wentry.items() if q == n_]
        terms += src.get((FZ_KEY, n_), [])                   # issue 299: and a frozen track that starts there (cell_jams)
        if terms:
            ex = M.var(ub=INF, gain=-jam_cost)
            jam_ex.append(ex)
            M.con(terms + [(ex, -1.0)], -INF, float(lim))
    for x_ in sorted(getattr(B, "_wblock", {}).get(L, ()) if wkeys else ()):
        # issue 178: a node where a wide track crossed another when laid out: a wide track or the others, not both
        mine_w, other = [], []
        for k_, edges in f.items():
            for (a_, b_), (f1, f2) in edges.items():
                if x_ in (a_, b_):
                    (mine_w if k_ in wwt else other).extend([(f1, tracks_of(k_)), (f2, tracks_of(k_))])
        mine_w += [(var, 1.0) for (n, q), var in wentry.items() if q == x_]
        other += [(var, 1.0) for (n, q), var in entry.items() if q == x_]
        if mine_w and other:
            yw = M.var(integer=True)
            big = 100.0
            M.con(mine_w + [(yw, -big)], -INF, 0.0)
            M.con(other + [(yw, big)], -INF, big)
    for p_, e_ in sorted(ban):                               # issue 164: a strip where the unit turned back
        k_ = unit_key(B.balls[p_].cls, p_)
        if k_ in f and e_ in f[k_]:
            for var in f[k_][e_]:
                M.ub[var] = 0.0
    for p_, x_ in sorted(block):                             # issue 164: no other track through a node of the unit
        pq = next((pq for pq in pl if pq[0] == p_), None)
        if pq is None or not U or pq not in U["mm"]:
            continue
        mine_ = unit_key(B.balls[p_].cls, p_)
        terms = []
        for k_, edges in f.items():
            if k_ == mine_:
                continue
            wt = tracks_of(k_)
            for (a_, b_), (f1, f2) in edges.items():
                if x_ in (a_, b_):
                    terms += [(f1, wt), (f2, wt)]
        terms += [(var, 1.0) for (n, q), var in entry.items() if q == x_ and n not in pq]
        terms += [(var, float(B.balls[n].unit)) for (n, q), var in wentry.items() if q == x_]
        terms += [(v, 1.0) for (n, _k), ways in U["ap"].items() if n not in pq for v, path in ways if x_ in path]
        if terms:
            M.con(terms + [(var, 100.0) for var in U["mm"][pq].values()], -INF, 100.0)
    pick = {}
    for k, c in [(k, c) for k, c in specs.items() if k.startswith("pair:")]:     # the pair's two tracks end on one side
        pick[k] = {sd: M.var(integer=True) for sd in c["sides"]}
        M.con([(v, 1.0) for v in pick[k].values()], 1.0, 1.0)
        for n, var in sk[k].items():
            M.con([(var, 1.0)] + [(pick[k][sd], -2.0) for sd in B.rim_sides(L, n) if sd in pick[k]], -INF, 0.0)
    if check:
        return check_held(M, B, {})
    x, info = M.solve(_route_limit(P), P.solve["seed"], P.solve["threads"], 1e-6)
    ROUTE_INFO.append(dict(info, layer=L, pairs=len(pl)))            # issue 164: the path models' sizes and times
    if x is None:
        if force is not None or force_wide is not None:
            return None
        what = "the paths step on %s" % L                    # issue 299 (a mover may be lost, so only what is held)
        x, info = _second((x, dict(info, clash=check_held(M, B, {}))), lambda: M.solve(
            _route_limit(P), P.solve["seed"], P.solve["threads"], 1e-6, presolve=False), what)
        if x is None:
            _handed(B, None, info, what)
            raise RuntimeError("%s %s: the path model gave no result (%s)" % (B.ref, L, info["message"]))
    flows, sinks, start, lost = {}, {}, {}, []
    for k in classes + ukeys + wkeys:
        fl = []
        for (p, q), (f1, f2) in f[k].items():
            g = int(round(x[f1] - x[f2]))
            if g > 0:
                fl.append([list(p), list(q), g])
            elif g < 0:
                fl.append([list(q), list(p), -g])
        name = unit_name(k) if k in ukeys else wide_name(k) if k in wwt else str(k)
        flows[name] = fl
        sinks[name] = [[list(n), int(round(x[var]))] for n, var in sk[k].items() if x[var] > 0.5]
    for n in movers:
        if x[slack[n]] > 0.5:
            lost.append(n)
    for (n, q), var in entry.items():
        if x[var] > 0.5:
            start[n] = list(q)
    for (n, q), var in wentry.items():                       # issue 178: a wide track: its own flow, as a split pair's
        if x[var] > 0.5:
            start[n] = list(q)
            key_of[n] = wide_name(wide_key(B.balls[n]))
    chosen = {}
    for k, ys in pick.items():
        sd = next(sd for sd, v in ys.items() if x[v] > 0.5)
        for n in k.split(":")[1:]:
            chosen[n] = sd
    un = {}                                                  # issue 160: {P ball: {"pair", "meet", "ways": {ball: nodes}}}
    for (p, q), mms in (U["mm"].items() if U else ()):
        m = next((m for m, var in mms.items() if x[var] > 0.5), None)
        if m is None:
            continue
        ways = {}
        for n in (p, q):
            ways[n] = next([list(nd) for nd in path] for v, path in U["ap"][n, None] if x[v] > 0.5)
        un[p] = {"pair": [p, q], "meet": list(m), "flow": unit_name(unit_key(B.balls[p].cls, p)), "ways": ways}
    if force is not None or force_wide is not None:
        if force_wide is not None:                           # issue 178: tracks over what a jammed cell draws
            info["jam_over"] = round(sum(x[v] for v in jam_ex), 3)
        return lost, info, flows, sinks, start, {n: k for n, k in key_of.items() if n not in lost}, chosen, un
    return flows, sinks, start, lost, {n: k for n, k in key_of.items() if n not in lost}, chosen, un


# ---------------------------------------------------------------------------------------------------- one BGA
NECK_ROUNDS = 3       # issue 213: the guard's rounds at most
CELL_ROUNDS = 2       # issue 220 (round 3): the low-priority level and the paths again with the cells that did not draw
PATH_ROUNDS = 2       # issue 232 (K323): the default of [solve] path_rounds (data.SOLVE)


def _path_rounds(P, B, best, low_level, rec, coupled, nf, has_lows, kept=None):
    """Issue 232 (K323, K324): the low-priority level counts in strips and lets its class flows be fractional; the
    paths lay whole tracks and pair units, so an assignment the level counts out (r4: three low-priority pairs and a ground
    via south of MIPI_DSI_TX1_D1 on L6) can lose a pair or a low-priority ball in the paths ("as a unit, room") although
    another optimum of the same level keeps it. A low-priority ball the paths lost while the level had it out (K323)
    is banned in that choice (a strict pair: its two via sites together; else its site and layer: B._path_ban,
    _path_bans). The level and the paths are solved again, at most [solve] path_rounds times; a round is kept when it
    loses fewer high-priority balls in the paths, then leaves fewer strict pairs, then fewer low-priority balls, then fewer cells
    (else the best one stands and its paths are laid again). (K324's alternative, the level's flows made integral round
    the lost ball, [solve] path_fix = "window", did not help and went with issue 259; the record keeps its "windows"
    / "window_nodes" fields, empty.) best: _solve_bga's (raw, level2, ties, got, cell limits,
    score, stuck, jams). -> best, the rounds' record ([] when there was nothing to do)."""
    if not has_lows:
        return best, []
    n_rounds = int(P.solve.get("path_rounds", PATH_ROUNDS))
    mate = {x: (p, q) for p, q in B.pairs if pair_strict(B, p, q) for x in (p, q)}
    lows = [n for n, b in B.balls.items() if b.kind == "low"]

    def score(raw_, lost_):
        gone = set(lost_)
        out_ = lambda n: n not in gone and (raw_.get(n) or {}).get("layer")
        return (sum(1 for n in gone if B.balls[n].kind != "low"),
                sum(1 for pq in set(mate.values()) if not (out_(pq[0]) and out_(pq[1]))),
                sum(1 for n in lows if not out_(n)),
                sum(len(c) for c in route.jams.values()))
    rounds = []
    cur, best_sc = best, score(best[0], best[3][3])
    # issue 246: the parts as the best round left them (_parts_give changes rec["caps"] and B.cap_fix); a round that is
    # not kept gives them back (F1 kept the round before and still lost C56 to the round after)
    crec = rec.get("caps") if isinstance(rec, dict) else None
    parts_now = lambda: (None if not crec else (list(crec.get("chosen") or []), "given" in crec, copy.deepcopy(crec.get("given"))),
                         B.cap_fix)
    best_parts = parts_now()

    def parts_back(st):
        (c_, B.cap_fix) = st
        if c_ is not None:
            crec["chosen"] = list(c_[0])
            if c_[1]:
                crec["given"] = copy.deepcopy(c_[2])
            else:
                crec.pop("given", None)
    for pr in range(1, n_rounds + 1):
        raw_c, lost_c = cur[0], cur[3][3]
        lostp = [n for n in lost_c if B.balls[n].kind == "low" and (raw_c.get(n) or {}).get("layer")]
        new, seen, wins = [], set(), []
        site_of = lambda n: tuple(raw_c[n]["site"]) if raw_c[n].get("site") else None
        for n in lostp:
            if n in seen:
                continue
            p, q = mate.get(n, (None, None))
            m = q if n == p else p
            grp = [p, q] if m is not None and (raw_c.get(m) or {}).get("layer") == raw_c[n]["layer"] else [n]
            seen |= set(grp)
            if len(grp) == 2:
                new.append(("pair", p, site_of(p), q, site_of(q), raw_c[n]["layer"]))
            else:
                new.append(("ball", n, site_of(n), raw_c[n]["layer"]))
        new = [x for x in new if x not in B._path_ban]
        if not new and not wins:
            break
        if not rounds:
            rounds.append({"round": 0, "lost": sorted(lost_c), "score": list(best_sc)})
        B._path_ban += new
        for x in new:                                        # issue 232 (K325): off the pad layer = a via need (its
            if x[0] == "ball" and x[2] is None and x[3] == B.pad_layer:      # corners' plane vias may move, _need_room)
                B._via_need = set(getattr(B, "_via_need", None) or ()) | {x[1]}
        t_r = time.time()
        raw_n, level2_n = low_level()
        ties_n = level2_n.pop("ties") if "ties" in level2_n else rec.get("ties", [])
        gave = _parts_give(P, B, rec, kept, raw_n, level2_n, low_level,
                           [x[1] for x in new if x[0] == "ball" and x[2] is None and x[3] == B.pad_layer
                            and not (raw_n.get(x[1]) or {}).get("layer")])
        if gave.get("level"):                                # K325: a part gave way: its level
            raw_n, level2_n = gave.pop("level")
            ties_n = level2_n.pop("ties") if "ties" in level2_n else rec.get("ties", [])
        del FAULTS[nf:]
        got_n = route(P, B, raw_n, ties_n, coupled)
        sc = score(raw_n, got_n[3])
        row = {"round": pr, "banned": [list(x) for x in new], "windows": wins, "parts_gave": gave or None,
               "window_nodes": 0, "low_out": level2_n["out"],
               "level": {k: level2_n.get(k) for k in ("vars", "cons", "seconds", "status", "bound")},
               "lost": sorted(got_n[3]), "score": list(sc), "seconds": round(time.time() - t_r, 1)}
        rounds.append(row)
        _say("path round %d: %s (best %s)" % (pr, sc, best_sc))
        cur = (raw_n, level2_n, ties_n, got_n, best[4], sc, dict(route.stuck), dict(route.jams))
        if sc < best_sc:
            best, best_sc = cur, sc
            row["kept"] = True
            best_parts = parts_now()
        elif (gave or {}).get("removed"):                    # issue 246: not kept: the parts it took away back
            parts_back(best_parts)
            row["parts_back"] = True
    if rounds and best is not cur:                           # the best round stands: its paths laid again
        del FAULTS[nf:]
        best = best[:3] + (route(P, B, best[0], best[2], coupled),) + best[4:]
    return best, rounds


PARTS_GIVE = 3          # issue 232 (K325): the parts tried one by one for a ball the paths' rounds put off the pad layer


def _parts_give(P, B, rec, kept, raw, level2, low_level, balls):
    """Issue 232 (K325): low-priority balls rank above parts. A low-priority ball the paths lost on the pad layer (behind pair
    units, K288) is put off it by the path rounds (a ban and a via need); when the level then leaves it, the placed
    parts within 2.5 pitches of it are tried, cheapest and nearest first, at most PARTS_GIVE of them one at a time and
    then the nearest ones together: with that part (those parts) taken away, does the low-priority level (every
    low-priority ball free, the high-priority balls as they are, the ball's corners' plane vias free to move) get it out by a via with
    no fewer low-priority balls out than now? The first that frees it gives way (rec["caps"]: out of "chosen", into "given";
    B.cap_fix again). -> {ball: {"removed": [refs], "tried": n, "proof": "the level leaves it with all of [refs]
    removed" when none frees it}, "removed": [candidates], "level": (raw, level2) of the part's level when any gave
    way}."""
    C = getattr(B, "cap_cands", None)
    crec = rec.get("caps") if isinstance(rec, dict) else None
    out = {}
    if not balls or C is None or not crec or not crec.get("chosen") or kept is None:
        return out
    pitch = min(B.px, B.py)
    refs = cap_refs(C, crec["chosen"])
    removed = []
    n_out = level2.get("out", 0)
    for n in balls:
        chosen = [k for k in crec["chosen"] if k not in removed]
        b = B.balls[n]
        bx, by = B.xy(b.c, b.r)
        dist = lambda k: math.hypot(C.cands[k]["centre"][0] - bx, C.cands[k]["centre"][1] - by)
        near = sorted((k for k in chosen if dist(k) <= 2.5 * pitch + 1e-9), key=lambda k: (cap_weight(C, k), dist(k), k))
        if not near:
            out[n] = {"removed": [], "tried": 0, "proof": "no placed part within 2.5 pitches"}
            continue
        def frees(ks):
            keep_fix = B.cap_fix
            B.cap_fix = cap_fix(C, [k for k in chosen if k not in ks])
            try:
                raw2, lv2 = low_level()
            finally:
                B.cap_fix = keep_fix
            if (raw2.get(n) or {}).get("layer") and lv2.get("out", 0) > n_out:
                out["level"] = (raw2, lv2)
                return True
            return False
        got, tried = None, 0
        for k in near[:PARTS_GIVE]:
            tried += 1
            if frees({k}):
                got = [k]
                break
        if got is None and len(near) > 1:
            tried += 1
            if frees(set(near)):
                for i in range(2, len(near) + 1):            # the fewest nearest that free it together
                    tried += 1
                    if frees(set(near[:i])):
                        got = near[:i]
                        break
        if got is None:
            # the proof: with every placed part taken away the level still leaves it (then no part is to blame); else
            # a part beyond 2.5 pitches holds it (listed, not removed: the nearest ones did not free it)
            tried += 1
            far = frees(set(chosen))
            out.pop("level", None)
            out[n] = {"removed": [], "tried": tried,
                      "proof": ("the low-priority level leaves it with all of %s removed, and with every part removed"
                                % " ".join(refs.get(k, str(k)) for k in near)) if not far else None,
                      "far": ("out only with every part removed (none within 2.5 pitches frees it: %s)"
                              % " ".join(refs.get(k, str(k)) for k in near)) if far else None}
            continue
        removed += got
        out[n] = {"removed": [refs.get(k, str(k)) for k in got], "tried": tried}
        for k in got:
            crec.setdefault("given", {})[str(k)] = n
        crec["chosen"] = sorted(k for k in crec["chosen"] if k not in set(got))
        B.cap_fix = cap_fix(C, crec["chosen"])
        n_out = out["level"][1].get("out", n_out)
        _say("parts give way for %s: %s" % (n, out[n]["removed"]))
    if removed:
        out["removed"] = removed
    return out


def _pair_guard(P, B, raw, lost):
    """Issue 232 (K323): after the parts, no high-priority ball and no pair that the counts before the parts had out may be
    missing (high-priority balls and pairs > supplies > low-priority balls > parts). B._pre_parts (set by _caps_path): {"high", "low"}
    out before the parts. Missing any: the assign step stops (data.FanError, exit 2) unless [solve] unknown = "go",
    which returns them listed ({"high": [...], "pairs": [[p, q]]}, the product's check then fails); None when nothing
    is missing or the BGA has no parts."""
    pre = getattr(B, "_pre_parts", None)
    if not pre:
        return None
    gone = set(lost)
    out_ = lambda n: n not in gone and bool((raw.get(n) or {}).get("layer") or (B.balls[n].kind == "via" and (raw.get(n) or {}).get("site")))
    had = pre["high"] | pre["low"]
    high = sorted((n for n in pre["high"] if not out_(n)), key=lambda n: (B.balls[n].r, B.balls[n].c))
    pairs = [list(pq) for pq in B.pairs if pq[0] in had and pq[1] in had and not (out_(pq[0]) and out_(pq[1]))]
    if not high and not pairs:
        return None
    what = "; ".join(x for x in ("high-priority balls %s" % " ".join(high) if high else "",
                                 "pairs %s" % ", ".join("%s (%s / %s)" % (B.pair_base.get(p, p), p, q) for p, q in pairs) if pairs else "") if x)
    if P.solve.get("unknown", "stop") != "go":
        raise data.FanError("%s: the counts before the parts had out what the result now misses: %s (model._pair_guard, "
                            "K323: a high-priority ball or a pair is never lost to a part or to the paths; [solve] unknown = \"go\" "
                            "goes on, listed as a failure)" % (B.ref, what))
    _say("guard: missing %s ([solve] unknown = \"go\")" % what)
    return {"high": high, "pairs": pairs}


def solve_bga(P, B, share_mode, limit, capacity):
    """Issue 213, the neck guard: with a [[block]] that has `neck` the pinching pairs of via sites are kept apart in
    every model (_neck_pairs); after the solve each block's widest way out is judged with the vias as assigned
    (neck.judge, the rule area's via, no fill yet); where one is below its neck, the pinch (the own via's site and the
    other nets' via sites beside the narrowest step, or the site alone where only the block's edges pinch) joins
    B.neck_extra (the own site banned for its net, each pinching site for every other net) and the whole BGA is solved
    again, at most NECK_ROUNDS rounds; a round that loses a ball, a supply's via or a capacitor is not kept ("kept":
    false), the round before stands. out["neck_rounds"]: [{"round", "found": [{"net", "least", "site", "pinch"}],
    "seconds"}] (the last entry with found = [] when the guard ends clean); without a neck nothing of this runs and
    the product is as before."""
    from Tools.KiCadDesignTools.planning.fanout import neck
    B.neck_extra = []
    if not neck.has_neck(B):
        return _solve_bga(P, B, share_mode, limit, capacity)
    rounds, nf = [], len(FAULTS)
    best = None
    at = stages.loop(B)                                      # issue 310: a round the state read was saved in
    if at:
        B.neck_extra, rounds, best, nf = at["neck_extra"], at["rounds"], at["best"], at["nf"]
    worse = lambda o: (len(o["lost"]) + len(o["no_via"]) + (o["low"]["of"] - o["low"]["out"] if o.get("low") else 0),
                       len(o.get("caps", {}).get("not", [])))            # a required no-net ball counts as a ball
    while True:
        t0 = time.time()
        del FAULTS[nf:]
        stages.set_loop(neck_extra=B.neck_extra, rounds=rounds, best=best, nf=nf)
        out = _solve_bga(P, B, share_mode, limit, capacity)
        low = _neck_low(B, out["balls"])
        rounds.append({"round": len(rounds), "found": low, "seconds": round(time.time() - t0, 1)})
        if best is not None and worse(out) > worse(best[0]):
            # a round that loses a ball, a supply's via or a capacitor is not kept: the round before stands
            rounds[-1]["kept"] = False
            out = best[0]
            break
        best = (out, low)
        key = lambda net, s_, ts: (net, tuple(s_), tuple(tuple(t) for t in ts))
        had = {key(*e) for e in B.neck_extra}
        new = [x for x in low if key(x["net"], x["site"], x["pinch"]) not in had]
        if not new or len(rounds) > P.solve.get("neck_rounds", NECK_ROUNDS):     # round 0 is the solve itself
            break
        B.neck_extra += [(x["net"], tuple(x["site"]), [tuple(t) for t in x["pinch"]]) for x in new]
    out["neck_rounds"] = rounds
    return out


def _dump(B, what, **kw):
    """Issue 228, a debugging aid (off unless PCB_FANOUT_DUMP names a folder): the BGA and what the step is given,
    pickled to <folder>/<ref>_<what>.pkl, so that one step (the paths) can be run again without the solves before it."""
    d = os.environ.get("PCB_FANOUT_DUMP")
    if not d:
        return
    import pickle
    os.makedirs(d, exist_ok=True)
    try:
        Bc = copy.copy(B)                                    # what does not pickle (functions, solver objects) left out
        left = []
        for k, v in list(vars(Bc).items()):
            try:
                pickle.dumps(v)
            except Exception:
                delattr(Bc, k)
                left.append(k)
        kw2 = {}
        for k, v in kw.items():                              # (issue 232 neighbours: so is what the step is given, item by item)
            try:
                pickle.dumps(v)
                kw2[k] = v
            except Exception:
                left.append("kw:" + k)
        with open(os.path.join(d, "%s_%s.pkl" % (B.ref, what)), "wb") as f:
            pickle.dump(dict(kw2, B=Bc, left=left), f)
    except Exception as e:                                   # a debugging aid never stops the solve
        _say("dump %s: %s" % (what, e))
    if os.environ.get("PCB_FANOUT_DUMP_STOP") == what:       # ... unless asked to stop there
        raise SystemExit("stopped after the dump %s" % what)


def _neck_low(B, raw):
    """Issue 213: the blocks whose widest way out is below neck with the vias of raw (each a via of the rule area's
    size): [{"net", "least", "site": the own via's site, "pinch": the other nets' sites beside the narrowest step,
    "ball": the balls on that via ([]: a capacitor's own), "part": the pinching sites that are the ground via of a
    capacitor placed on that via (second round, A: listed)}]."""
    from Tools.KiCadDesignTools.planning.fanout import neck
    R = neck.keep_of(B)
    fixed = (getattr(B, "cap_fix", None) or {}).get("pairs", set())
    at = {}
    for n, r in sorted(raw.items()):
        if r.get("site"):
            at.setdefault(tuple(r["site"]), B.balls[n].net)
    vias = [(B.via_xy(s), net, R, ",".join(str(x) for x in s)) for s, net in sorted(at.items())]
    out = []
    # issue 204: judged by ball (a ball is low only when every via it reaches is)
    groups = neck.ball_groups(B, at, {n: tuple(r["site"]) for n, r in raw.items() if r.get("site")})
    for r in neck.judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, groups=groups):
        if not r.get("ball_below") or not r.get("ball_via"):     # the worst ball's best via and its narrowest step
            continue
        r = dict(r, via=r["ball_via"], between=r["ball_between"], least=r["ball_least"])
        site = [int(v) for v in r["via"].split(",")]
        pinch = [[int(v) for v in lab.split(",")] for lab in r["between"] if lab != "the block's edge"]
        rec = {"net": r["net"], "least": r["least"], "site": site, "pinch": pinch,
               "ball": sorted(n for n, x in raw.items() if x.get("site") and list(x["site"]) == site)}
        part = [t for t in pinch if (r["net"], tuple(site), tuple(t)) in fixed]
        if part:                                             # issue 213 (A): its own capacitor's ground via
            rec["part"] = [list(t) for t in part]
        out.append(rec)
    return out


def _tally(i0):
    """Issue 243: the solves since SOLVES[i0]: their number, those at their time limit, seconds, the largest model."""
    S = SOLVES[i0:]
    big = max(S, key=lambda s: (s["vars"], s["cons"])) if S else {"vars": 0, "cons": 0}
    return {"solves": len(S), "at_limit": sum(1 for s in S if s["status"] == 1),
            "solve_seconds": round(sum(s["seconds"] for s in S), 1), "largest": {"vars": big["vars"], "cons": big["cons"]}}


def _level_one(P, B, share_mode, limit, capacity):
    """Issue 243, level 1 (round 2): the high-priority balls as _high solves them (the count, then the solve for what is
    locked), the supply, ground and small-supply balls' vias with them as that model has them (mandatory as there), the
    low-priority balls pads; no part, no lane, no small level. Its power vias are decided again in level 2. -> (raw, its
    record); B as before but for what _high resets."""
    keep = {k: getattr(B, k, None) for k in ("cap_cands", "small_first", "_low_names")}
    B.cap_cands, B.small_first, B._low_names = None, False, []
    data.CLS_PREFIX[0] = "l1."                               # issue 245: level 1's solves are classes of their own
    try:
        raw, rec, _ = _high(P, B, share_mode, limit, capacity, level1=True)
    finally:
        data.CLS_PREFIX[0] = ""
        for k, v in keep.items():
            setattr(B, k, v)
    B.cap_fix, B._small = None, None
    return raw, rec


def _solve_bga(P, B, share_mode, limit, capacity):
    """One BGA. With low-priority balls (issue 156; issue 234: named by the data) in two levels: first the high-priority balls as if there
    were none (they are pads, nothing more: the same model, the same assignment as with unconnected = "skip"), then
    the low-priority balls alone with every high-priority ball's via site, layer and ties fixed (`low_batch`)."""
    B.cap_fix, B.cap_cands = None, None
    B._small = None                                               # issue 188: the small level's result
    B._cell_lim = {}                                              # issue 220 (round 3): set after the first paths
    B._least_log = []                                             # issue 241: every cost solve of low_batch
    B._via_need = set()                                           # issue 228: see _pad_crossers
    B._path_ban = []                                              # issue 232 (K323): see the path rounds below
    B._one_more = None                                            # issue 252 / 259: [caps] one_more's rows (_one_more)
    B._small_window = None                                        # issue 235: set by window.run_all
    B._pre_parts = None                                           # ... and the guard: set by _caps_path
    first = stages.first(B)                                       # issue 310: the first stage solved ("level1": all)
    B._frozen = None                                              # issue 299: level 1's pairs and must signals, laid (_freeze)
    B._fix1 = None                                                # issue 243: its other balls, for level 2
    B._laid = None                                                # issue 299: all of its signals as its paths laid them
    del CHECKS[:]
    CHECK_MOST[0] = 0.0
    lows = [b for b in B.balls.values() if b.kind == "low"]
    B._low_names = [b.name for b in lows]                # issue 188 "after_count": _high counts them in again
    B._lows = [b.name for b in lows]                    # issue 186: the back-off "path" counts them
    two = data.power_level(B)                                # issue 243: the three levels (issue 259: the only way)
    one = sorted((n for n, b in B.balls.items() if b.kind in data.MOVERS and b.kind != "low" and n not in two),
                 key=lambda n: (len(n), n))
    is_out = lambda r, n: bool((r.get(n) or {}).get("layer") or ((r.get(n) or {}).get("site") is not None
                                                                 and B.balls[n].kind in ("via", "plane")))
    read = lambda *names: stages.enter(P, B, lambda: _cap_cands(P, B), *names)       # issue 310: instead of solving
    if first == "level1":
        raw1, levels = _solve_level1(P, B, share_mode, limit, capacity, lows, one, two, is_out)
        if B.cap_parts:                                      # issue 76: the capacitors' candidates, once per BGA: round
            _cap_cands(P, B)                                 # level 1's frozen tracks (issue 299), and with the low-
                                                             # priority balls low again: their pinned sites count
        stages.save(P, B, "level1", raw1=raw1, levels=levels)
    elif first == "level2":
        raw1, levels = read("raw1", "levels")
    if first in ("level1", "level2"):
        raw, rec, kept = _solve_level2(P, B, share_mode, limit, capacity, lows, one, two, is_out, raw1, levels)
        stages.save(P, B, "level2", raw=raw, rec=rec, kept=kept, levels=levels)
    elif first == "level3":
        raw, rec, kept, levels = read("raw", "rec", "kept", "levels")
    if first == "paths":
        return _after_route(P, B, *_paths_args(limit, lows, read(*BEFORE_PATHS)), saved=True)
    if first in ("window", "product"):
        return _after_paths(P, B, limit, *read(*AFTER_PATHS), first=first)
    return _from_level3(P, B, limit, lows, raw, rec, kept, levels)


BEFORE_PATHS = ("raw", "ties", "coupled", "rec", "kept", "level2", "raw_high", "levels", "n0", "nf", "i4")


def _paths_args(limit, lows, step):
    """_after_route's arguments from a state after level 3 (issue 310: `step`, BEFORE_PATHS' values) and this run's own."""
    s = dict(zip(BEFORE_PATHS, step))
    return (s["raw"], s["ties"], s["coupled"], s["rec"], s["kept"], s["level2"], s["raw_high"], limit, lows, s["levels"],
            s["kept"]["passes"], s["n0"], s["nf"], s["i4"])


def _cap_cands(P, B):
    """The capacitors' candidates (issue 76), and what they are as built for the saved states (issue 310)."""
    t0 = time.time()
    with _round_laid(B):
        B.cap_cands = caps.build(P, B)
    B.cap_cands.locked_strips = caps.frozen_strips(B.cap_cands, B)      # (parts.hooks: the ones no release takes away)
    B.cap_cands.seconds = round(time.time() - t0, 1)
    stages.built(P, B)


def _solve_level1(P, B, share_mode, limit, capacity, lows, one, two, is_out):
    """_solve_bga's level 1 (a function of its own since issue 310). -> (its raw, the levels' record)."""
    for b in lows:
        b.kind = "nc"
    try:
        t1, i1 = time.time(), len(SOLVES)                    # issue 243: level 1, then level 2 with it fixed
        raw1, rec1 = _level_one(P, B, share_mode, limit, capacity)
        paths1 = _freeze(P, B, raw1, rec1, one)              # issue 299: what cannot trade places, laid and frozen
        fzb = (B._frozen or {"balls": ()})["balls"]
        # the others: the layer held, any of its sites; one level 1 left (only some of them get out) stays free: which of
        # them do is level 2's choice again, that knows what the supplies' vias cost (a supply track's is final: `place`)
        B._fix1 = {n: raw1.get(n) for n in one if n not in fzb and (is_out(raw1, n) or B.balls[n].kind == "track")}
        levels = {"1": dict({"balls": len(one), "out": sum(1 for n in one if is_out(raw1, n)),
                             "power": len(two), "power_out": sum(1 for n in two if is_out(raw1, n)),
                             "kept": rec1.get("kept"), **({"paths": paths1} if paths1 else {}), "seconds": round(time.time() - t1, 1)},
                            **_tally(i1))}
        # issue 259: level 1 stopped at its limit with balls of its own left: the run's status says so (product.py)
        B._level1_limit = (rec1.get("assign") or {}).get("status") == 1 and levels["1"]["out"] < levels["1"]["balls"]
        _say("level 1: %d / %d out, %.0f s" % (levels["1"]["out"], len(one), levels["1"]["seconds"]))
        return raw1, levels
    finally:
        for b in lows:
            b.kind = "low"


def _solve_level2(P, B, share_mode, limit, capacity, lows, one, two, is_out, raw1, levels):
    """_solve_bga's level 2, level 1's balls held (B._frozen, B._fix1). -> (raw, its record, kept); levels["2"] added."""
    for b in lows:
        b.kind = "nc"
    try:
        t2, i2 = time.time(), len(SOLVES)
        raw, rec, kept = _high(P, B, share_mode, limit, capacity)
        lost1 = sorted((n for n in one if is_out(raw1, n) and not is_out(raw, n)), key=lambda n: (len(n), n))
        if set(lost1) & set((B._frozen or {"balls": ()})["balls"]):      # (constants of every model: only no solution loses them)
            raise data.FanError("%s: level 2 found no solution in its time (%s), so not even level 1's frozen balls stand; a longer "
                                "[solve] time" % (B.ref, (rec.get("assign") or {}).get("message") or "no message"))
        levels["2"] = dict({"balls": len(two), "out": sum(1 for n in two if is_out(raw, n)),
                            "level1_out": sum(1 for n in one if is_out(raw, n)), "level1_lost": lost1,
                            "level1_moved": sorted((n for n in one if is_out(raw, n) and (raw1.get(n) or {}).get("site")
                                                    != (raw.get(n) or {}).get("site")), key=lambda n: (len(n), n)),
                            "kept": rec.get("kept"), "seconds": round(time.time() - t2, 1)}, **_tally(i2))
        R_ = getattr(B, "_lane_record", None)
        if P.solve.get("lanes") == "choose" and R_ is not None:      # issue 247: the best-effort lanes taken
            bg = [g for g in R_["groups"] if "choice" in g]
            levels["2"]["lanes"] = {"groups": len(bg), "laid": sum(1 for g in bg if g["choice"] is not None),
                                    "given_up": sorted(("+".join(g["balls"]) for g in bg if g["choice"] is not None and g.get("released")),
                                                       key=lambda x: (len(x), x)),
                                    "wide_mm": round(sum(g.get("wide_mm", 0.0) for g in bg if g["choice"] is not None and not g.get("released")), 3),
                                    "candidates": sum(g["candidates"] for g in bg)}
        _say("level 2: %d / %d out, level 1 %d out (%d lost), %.0f s" % (
            levels["2"]["out"], len(two), levels["2"]["level1_out"], len(lost1), levels["2"]["seconds"]))
    finally:
        B._fix1 = None                                       # (level 3 holds every high-priority ball by `fixed`)
        for b in lows:
            b.kind = "low"
    return raw, rec, kept


def _from_level3(P, B, limit, lows, raw, rec, kept, levels):
    """_solve_bga from level 3 on. -> its result."""
    passes = kept["passes"]
    level2 = None
    raw_high = raw

    low_level = lambda: _low_level(P, B, raw_high, rec, kept, limit)
    if lows:
        t3, i3 = time.time(), len(SOLVES)
        _dump(B, "low", raw_high=raw_high, rec=rec, kept=kept, limit=limit)   # issue 246: the level's inputs, for replays
        raw, level2 = low_level()
        levels["3"] = dict({"balls": level2["of"], "out": level2["out"], "seconds": round(time.time() - t3, 1)}, **_tally(i3))
        if P.solve.get("lanes") == "choose" and getattr(B, "_refill_ctx", None):     # issue 251: the refill once after it
            level2["refill"] = _refill3(P, B, raw, rec, kept, limit, level2.get("ties", rec.get("ties", [])))
            _refill_to_high(B, raw, raw_high)
    i4 = len(SOLVES)
    ties = rec.get("ties", [])
    if level2 is not None and "ties" in level2:              # issue 169: the ties as the low-priority level left them
        ties = level2.pop("ties")
    coupled = rec["assign"].get("coupled", [])
    n0, nf = len(ROUTE_INFO), len(FAULTS)
    _say("hand-over checks: %d, %.1f s in all, %.1f s the longest, at most %.1f visits a row (limit %d)" % (
        len(CHECKS), sum(CHECKS), max(CHECKS or [0.0]), CHECK_MOST[0], CHECK_VISITS))
    return _after_route(P, B, raw, ties, coupled, rec, kept, level2, raw_high, limit, lows, levels, passes, n0, nf, i4)


FZ_ROUNDS = 8           # issue 299: route's rounds more for a mover that, laid out, crosses a frozen track
FZ_SHUT_MAX = 40        # ... and the points closed so at most per layer
FROZEN_TRACK = "its pads over a frozen track"                      # issue 299: why caps.build leaves a candidate out
FROZEN_VIA = "a pad, stub or courtyard on a frozen via"
FROZEN_SITE = "its via site held or closed by a frozen track"


def _freeze(P, B, raw1, rec1, one):
    """Issue 299: level 1's high-priority signals (`one`) as it assigned them (its power vias with them) laid by the paths
    step (route) and embedded as the product lays them out; what cannot trade places with another track (`lockable`) is
    frozen for everything after it: the pairs laid as units and the must signals that got their way. The rest is laid only
    to be told: the single signals' tracks (and level 1's supply tracks) are laid again in the end, so here they give way
    before a pair does (route's `light`). B._frozen (None: nothing to freeze):
    "balls" {ball: {"site", "layer", "nodes", "k"}} (site None: on the pad layer; k: the tracks it takes in a strip, a must
    signal's unit more than one), "flow" {layer: {"use": {(a, b): tracks}, "start" / "end": {node: tracks}}} (_flows' key
    FZ_KEY), "load" {layer: {strip: tracks}} the same per strip and "who" its balls, "pad_nodes" the pad-layer nodes they
    pass, "lone" {layer: nodes} the pairs' lone ways (_keep_out), "vias" {site: net} their vias; for the placing model,
    which has no flows, "closed" the sites no other via may take (a frozen pad-layer track's nodes; on the other layers an
    empty position's or outward via's point a frozen track passes, a line site that closes a frozen strip; and "bend",
    below, which every model keeps), "units" {layer: {P ball: unit}} the pairs, "side" {ball: side} the pairs' sides.
    -> the record for levels["1"] ("paths"), None without a lockable ball."""
    can = lockable(B, one)
    if not can:
        return None
    raw = {n: dict(r) for n, r in raw1.items()}
    t0 = time.time()
    flows, sinks, start, lost, own, side_of, units, _ = route(P, B, raw, rec1.get("ties") or [], (rec1.get("assign") or {}).get("coupled") or [],
                                                              light=frozenset(set(raw) - can))
    vias_all = {tuple(r["site"]) for r in raw.values() if r.get("site")}
    laid, through, cross_all = {}, collections.defaultdict(set), []
    for L, per_cls in flows.items():
        here = lambda n, L=L: (raw.get(n) or {}).get("layer") == L and n not in lost
        got, need, keep = product.layer_paths(B, L, per_cls, sinks.get(L, {}), start, own, side_of, units.get(L, {}), here)
        wt, room = product.wide_room(B, L, own, got, vias_all, B._jblock.get(L, set()))
        paths, _, _, cross = product.embed(B, L, got, {n: tuple(raw[n]["site"]) for n in got if raw[n].get("site")},
                                           need=need, keep=keep, weight=wt, room=room)
        cross_all += [set(c["balls"]) for c in cross]
        for n, path in paths.items():
            laid[n] = [tuple(q) for q in path]
            for q in laid[n]:
                through[L, q].add(n)
    lock = {n for un in units.values() for u_ in un.values() for n in u_["pair"] if n in can} | {n for n in can if n in laid and data.sig_unit(B.balls[n])}
    lock -= {n for c in cross_all if c <= lock for n in c}   # (two of them cross: the paths' time ran out; they stay free)
    funits = {L: {p_: dict(u_, flow="frozen:" + p_) for p_, u_ in un.items() if set(u_["pair"]) <= lock} for L, un in units.items()}
    lock &= {n for un in funits.values() for u_ in un.values() for n in u_["pair"]} | {n for n in lock if data.sig_unit(B.balls[n])}
    balls = lambda ns: {n: {"site": tuple(raw[n]["site"]) if raw[n].get("site") is not None else None, "layer": raw[n]["layer"],
                            "nodes": laid[n], "k": int(B.balls[n].unit) if data.sig_unit(B.balls[n]) else 1} for n in ns}
    fb = balls(lock)
    name = lambda ns: ", ".join("%s (%s)" % (n, B.balls[n].net) for n in sorted(ns, key=lambda n: (len(n), n))) or "none"
    left = sorted(set(lost) & set(one))
    rec = {"units": sum(len(un) for un in funits.values()), "must": sum(1 for r in fb.values() if r["k"] > 1), "free": sorted(can - lock),
           "lost": left}
    _say("level 1's paths: %d pairs and %d must signals locked; lockable but not locked (split, crossing or without a way): %s; without a way "
         "beside them: %s" % (rec["units"], rec["must"], name(can - lock), name(left)))
    if fb:
        B._frozen = _frozen_of(B, fb, funits, side_of, vias_all)
        # the paths step's model of each layer with the frozen tracks alone, round the vias they were laid with: what does
        # not hold here cannot hold after level 3 either, hours later (the RK3568 SoC: found after 214 minutes, there after 38)
        for L in sorted(B._frozen["flow"]):
            clash = _route_layer(P, B, L, [], vias_all, dict(P.cost), [], check=True)
            if clash:
                _handed(B, clash, None, "the paths step's model of %s, with level 1's locked tracks alone," % L)
        bad = ["%s at %s on %s" % (name(through[L, q]), list(q), L) for L, qs in sorted(route.jams.items()) for q in sorted(qs) if through[L, q] <= lock]
        if bad:                                              # final: nothing after it can mend it
            _say("level 1's paths: cells of locked tracks alone that cannot be drawn: %s" % "; ".join(bad))
    # the single signals' tracks with them, for the first placing model with the parts alone (B._laid)
    B._laid = _frozen_of(B, balls([n for n in one if n in laid and B.balls[n].kind == "signal"]), funits, side_of, vias_all)
    return dict(rec, seconds=round(time.time() - t0, 1))


def _frozen_of(B, fb, funits, side_of, vias_all):
    """_freeze's record (B._frozen) of the balls fb ("balls") and pairs funits ("units"), laid round the vias vias_all."""
    key = lambda a, c: (min(a, c), max(a, c))
    load = collections.defaultdict(collections.Counter)
    who = collections.defaultdict(lambda: collections.defaultdict(list))
    flow = collections.defaultdict(lambda: {"use": collections.Counter(), "start": collections.Counter(), "end": collections.Counter()})
    nodes = collections.defaultdict(set)
    for n, r in fb.items():
        nodes[r["layer"]] |= set(r["nodes"])
        for a, c in zip(r["nodes"], r["nodes"][1:]):
            load[r["layer"]][key(a, c)] += r["k"]
            who[r["layer"]][key(a, c)].append(n)
            flow[r["layer"]]["use"][a, c] += r["k"]
        flow[r["layer"]]["start"][r["nodes"][0]] += r["k"]
        flow[r["layer"]]["end"][r["nodes"][-1]] += r["k"]
    # a pair laid as a unit takes its class's k tracks from where its two meet on (data.pair_k: more than two for a wide
    # pair), as the units' flows count it: what is over two runs along its P ball's track, from the meeting point to the rim
    for L, un in funits.items():
        for p_, u_ in un.items():
            over = int(unit_tracks(B, unit_key(B.balls[p_].cls, p_))) - 2
            nd = fb[p_]["nodes"]
            if over <= 0 or tuple(u_["meet"]) not in nd:
                continue
            nd = nd[nd.index(tuple(u_["meet"])):]
            flow[L]["start"][nd[0]] += over
            flow[L]["end"][nd[-1]] += over
            for a, c in zip(nd, nd[1:]):
                load[L][key(a, c)] += over
                flow[L]["use"][a, c] += over
    fv = {r["site"]: B.balls[n].net for n, r in fb.items() if r["site"] is not None}
    closed = set(nodes.get(B.pad_layer, ()))                 # a via closes its pad-layer node
    for L in B.layers:
        if L == B.pad_layer:
            continue
        for q in nodes.get(L, ()):
            if (q[0], q[1], 0) in B.empty_sites or (q[0], q[1], 0) in B.out_sites:     # a via there stands on that lattice point
                closed.add((q[0], q[1], 0))
    for m, fx in sorted((getattr(B, "line_fx", None) or {}).items()):     # a line site's via closes strips
        if set(map(tuple, fx.get("pad_closed", ()))) & set(load.get(B.pad_layer, {})) or \
                any(set(map(tuple, fx.get("in_closed", ()))) & set(load.get(L, {})) for L in B.layers if L != B.pad_layer):
            closed.add(m)
    # a lattice point of another layer where frozen tracks turn with another beside them: the bends there are drawn
    # round the vias at the point's four sites (geometry's cells); a via level 1 did not have there may leave them no
    # room (the RK3568 copy's DRAM B: F2 turning into DQS2's strip at L6 [9, 8], a ground via moved to (9, 8), the
    # geometry step's cell short by 0.034 mm), so those sites take only the vias level 1 laid the tracks with
    bend = set()
    for L in B.layers:
        if L == B.pad_layer:
            continue
        thru, turn = collections.Counter(), set()
        for n, r in fb.items():
            if r["layer"] != L:
                continue
            nd = r["nodes"]
            for q in set(nd):
                thru[q] += 1
            for a, b, c in zip(nd, nd[1:], nd[2:]):
                if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
                    turn.add(b)
        for q in turn:
            if thru[q] < 2:
                continue
            for s_ in ((q[0] + dx, q[1] + dy) for dx in (0, 1) for dy in (0, 1)):
                if s_ not in vias_all and s_ not in closed:
                    bend.add(s_)
    bend -= set(fv)
    lone = collections.defaultdict(set)
    for L, un in funits.items():
        for u_ in un.values():
            lone[L] |= {tuple(q) for way in u_["ways"].values() for q in way}
    return {"balls": fb, "flow": {L: {k: dict(c) for k, c in d.items()} for L, d in flow.items()},
                 "load": {L: dict(c) for L, c in load.items()}, "who": {L: dict(c) for L, c in who.items()},
                 "pad_nodes": set(nodes.get(B.pad_layer, ())), "lone": dict(lone), "vias": fv, "closed": (closed | bend) - set(fv),
                 "bend": bend, "units": funits, "side": {n: sd for n, sd in side_of.items() if n in fb}, "at": vias_all}


@contextlib.contextmanager
def _round_laid(B, C=None):
    """Issue 299: level 1's single signals as obstacles too, where its paths laid them (B._laid): the parts' candidates, the
    lanes and the first placing model with the parts, which has no flows and would put its vias into the ways of balls that
    leave on the pad layer. Every count has only the locked tracks: the single signals still move. C: the candidates."""
    L = getattr(B, "_laid", None)
    if not L:
        yield
        return
    keep = B._frozen, B._fix1
    B._frozen, B._fix1 = L, {n: r for n, r in (B._fix1 or {}).items() if n not in L["balls"]}
    try:
        if C is not None:
            C.frozen_strips = caps.frozen_strips(C, B)
        yield
    finally:
        B._frozen, B._fix1 = keep
        if C is not None:
            C.frozen_strips = caps.frozen_strips(C, B)


def _released(P, B, share, limit, t_cap, C, placed0, pinfo0, base, base_raw, banned, first, is_out, lanes0):
    """Issue 299: the first placing model again for the parts it left without a place (first: its placed, pinfo), single
    signals in the way of their candidates (C.frozen_by) no longer obstacles, as few as may do: the one that alone blocks
    the most of them, then all that alone block one, then all in the way of any (RELEASE_TRIES without a gain); the others
    still are. Kept when it places more parts and the count, with only the locked tracks, leaves no ball. lanes0: the
    lanes before the first (as choices). -> (placed, pinfo), [a record per try]."""
    recs, fzb, had, tries = [], set((B._frozen or {"balls": ()})["balls"]), frozenset(), 0
    while tries < RELEASE_TRIES:
        chosen = first[1].get("caps", []) if "objective" in first[1] else []
        n_of = collections.Counter(C.cands[k]["type"] for k in chosen)
        short = [t for t, T in enumerate(C.types) if n_of[t] < len(T["refs"])]
        ways = collections.Counter()                         # the single signals in the way of one candidate -> candidates
        for t in short:
            for s, n in C.frozen_by.get(t, {}).items():
                if not s & fzb and s - had:
                    ways[s - had] += n
        if not ways:
            break
        few = [s for s in ways if len(s) == min(map(len, ways))]
        done = {frozenset(r["free"]) for r in recs}
        free = next((s | had for s in (min(few, key=lambda s: (-ways[s], sorted(s))), frozenset().union(*few), frozenset().union(*ways))
                     if s | had not in done), None)
        if free is None:
            break
        first, rec = _release(P, B, share, limit, t_cap, C, placed0, pinfo0, base, base_raw, banned, first, is_out, lanes0, chosen, short, free)
        recs.append(rec)
        had, tries = (free, 0) if rec.get("kept") else (had, tries + 1)
    return first, recs


RELEASE_TRIES = 3


def _release(P, B, share, limit, t_cap, C, placed0, pinfo0, base, base_raw, banned, first, is_out, lanes0, chosen, short, free):
    """One step of _released: the single signals `free` no obstacles for the parts `short`. -> as _released, one record."""
    L, post = B._laid, _lane_snap(B)
    objs = {k: getattr(B, k, None) for k in ("_small", "_lane_record")}      # (others hold these two: changed in place)
    _lane_put(B, lanes0, objs)
    B._laid = _frozen_of(B, {n: r for n, r in L["balls"].items() if n not in free}, L["units"], L["side"], L["at"])
    try:
        with _round_laid(B, C):
            new = sum(caps.more_of(C, t) for t in short)
            banned |= set(_pinned_exits(B, C, base_raw))
            placed, pinfo = place(P, B, share, t_cap, C, banned, keep=(placed0, pinfo0), warm=[k for k in chosen if k not in banned])
    finally:
        B._laid = L
    got = pinfo.get("caps", []) if "objective" in pinfo else []
    rec = {"short": [C.types[t]["refs"][0] for t in short], "free": sorted(free, key=lambda n: (len(n), n)), "new": new,
           "placed": [len(chosen), len(got)]}
    if len(got) > len(chosen):
        B.cap_fix = cap_fix(C, got)
        raw, _ = assign(P, B, share, set(placed), limit, True, {"cover": set(pinfo["cover"]), "target": dict(pinfo["vias"])} if "cover" in pinfo else None)
        B.cap_fix = None
        rec["lost"] = sorted(n for n in base if not is_out(raw, n))
        rec["kept"] = raw is not None and not rec["lost"]
    _lane_put(B, _lane_snap(B) if rec.get("kept") else post, objs)
    _say("parts short, single signals released: %s" % rec)
    return ((placed, pinfo) if rec.get("kept") else first), rec


def _bones(B, *owned):
    """Issue 299: the dog-bones to a site of three numbers (an empty position, a corridor's line site), which cross a
    pad-layer strip (data.bone_fx), of variables {(ball, site[, layer]): var} -> {(ball, site): [var]}."""
    out = collections.defaultdict(list)
    for d in owned:
        for key, var in d.items():
            if len(key[1]) == 3 and (key[1] in B.empty_sites or key[1] in B.mid_sites or key[1] in B.line_sites):
                out[key[0], key[1]].append(var)
    return out


def _frozen_rows(M, B, site_terms, mine=frozenset(), ties=None, bones=None):
    """Issue 299: the frozen tracks as obstacles in the placing model (it has via sites and no flows; the main and the
    paths model hold them as pinned flows, _flows): every
    via variable at a closed site (B._frozen "closed") or at a frozen via's site (other than the frozen ball's own,
    `mine`) is off; on each layer but the pad layer, a strip a frozen track takes keeps its room: its two flanks (a side
    with a frozen via, or the corridor midpoints standing in for it, counted held) take at most k more vias, k the most
    with which its frozen tracks still fit (B.caps), one row per strip where k is below the free sides. On the pad layer: a tie (`ties`, _policy's x) and a dog-bone
    (`bones`, _bones) across a frozen track are off, and a strip a frozen track takes keeps its room beside the vias on
    empty positions and, where it leaves the field, between the outward vias (assign's top_cap and _outward). -> rows."""
    F = B._frozen
    M.group("room of the frozen tracks")
    rows = 0
    for s_ in sorted(set(F["closed"]) | set(F["vias"]), key=str):
        for var, _ in site_terms.get(s_, ()):
            if var not in mine:
                M.ub[var] = 0.0
    for L, ld in sorted(F["load"].items()):
        if L == B.pad_layer:
            continue
        for e, k in sorted(ld.items()):
            fl, width = B.flank(L, *e)
            cp = B.caps(L, width)
            st = data.stand_list(B, L, e) or [[], []]
            sides = [[tuple(fl[i])] + [tuple(m) for m in st[i]] for i in range(2)]
            held = [any(x in F["vias"] for x in sd) for sd in sides]
            h = sum(held)
            free = [sd for sd, hh in zip(sides, held) if not hh]
            kk = 0
            while kk < len(free) and k <= cp[min(2, h + kk + 1)]:
                kk += 1
            terms = [t_ for sd in free for x in sd for t_ in site_terms.get(x, ()) if t_[0] not in mine]
            if kk < len(free) and terms:
                M.con(terms, -INF, float(kk))
                rows += 1
    pad = B.pad_layer
    ld = F["load"].get(pad) or {}
    on = F["pad_nodes"]
    key = lambda e: (min(tuple(e[0]), tuple(e[1])), max(tuple(e[0]), tuple(e[1])))
    for e, var in (ties or {}).items():
        if (tuple(e[1]) in on) if e[0] == "d" else (key(e) in ld):
            M.ub[var] = 0.0
    for (n, s_), vs in sorted((bones or {}).items(), key=str):
        ed, nd = data.bone_fx(B, n, s_)
        if any(key(e) in ld for e in ed) or any(tuple(q) in on for q in nd):
            for var in vs:
                if var not in mine:
                    M.ub[var] = 0.0
    at = {s_: [(var, k) for var, k in site_terms.get(s_, ())] for e in ld for q in B.flank(pad, *e)[0] for s_ in [(q[0], q[1], 0)]
          if s_ in B.empty_sites}
    for e, k in sorted(ld.items()):
        fl, width = B.flank(pad, *e)
        cp = B.caps(pad, width)
        n_at = sum(1 for q in fl if q in B.at)
        st = data.stand_list(B, pad, e) or [[], []]
        less = float(cp[n_at] - cp[min(2, n_at + 1)])
        terms = [(var, c * less) for q in fl for var, c in at.get((q[0], q[1], 0), ())]
        terms += [(var, c * less) for sd in st for m in sd for var, c in site_terms.get(tuple(m), ())]
        if less > 0 and terms:
            M.con(terms, -INF, float(cp[n_at] - k))
            rows += 1
    for q in sorted(on):
        near = [s_ for s_ in B.rim_out(q) or () if site_terms.get(s_)]
        e = rim_edge(B, pad, q) if near else None
        k = ld.get(key(e), 0) if e is not None else 0
        if k:
            cp = out_caps(B, B.flank(pad, *e)[1])
            kk = 0
            while kk < len(near) and k <= cp[min(2, kk + 1)]:
                kk += 1
            if kk < len(near):
                M.con([t_ for s_ in near for t_ in site_terms[s_]], -INF, float(kk))
                rows += 1
    return rows


def frozen_hit(B, rec, layer):
    """Issue 299: why a part's candidate cannot stand beside the frozen tracks -> (why, the balls in its way), or None: its
    pads close a strip a frozen track takes on its layer; a frozen via of another net on a site it forbids (pad, stub, courtyard); its supply or
    ground via site holds a frozen via of another net or is closed (caps.build leaves such a candidate out before it
    prunes to cands_max)."""
    F = getattr(B, "_frozen", None)
    if not F:
        return None
    ld = F["who"].get(layer) or {}
    over = {n for a, b in rec.get("edges") or () for n in ld.get((min(tuple(a), tuple(b)), max(tuple(a), tuple(b))), ())}
    if over:
        return FROZEN_TRACK, over
    at = lambda *ss: {n for n, r in F["balls"].items() if r["site"] in ss}
    hit = [tuple(s_) for s_, allowed in (rec.get("forbid") or {}).items() if tuple(s_) in F["vias"] and F["vias"][tuple(s_)] not in allowed]
    if hit:
        return FROZEN_VIA, at(*hit)
    for side in ("rail", "gnd"):
        s_ = rec[side].get("site")
        if s_ is None:
            continue
        s_ = tuple(s_)
        if s_ in F["closed"] or (s_ in F["vias"] and F["vias"][s_] != rec[side].get("net")):
            return FROZEN_SITE, at(s_)
    return None


def _keep_out(M, B, L, f, src, nodes, lone=()):
    """Issue 299: no track that moves arrives at one of `nodes` of layer L: the lone way of a frozen pair (the rule
    _unit_nodes holds between the moving ones, K340), or a point where a mover, laid out, crossed a frozen track
    (route). f, src as _unit_nodes has them; lone: {node: [(var, 1.0)]} the moving pairs' lone ways (U["at"])."""
    if not nodes:
        return
    at = {n: list((lone or {}).get(n, [])) for n in nodes}
    for k, edges in f.items():
        if k == FZ_KEY:
            continue
        for (a, b), (f1, f2) in edges.items():
            if b in at:
                at[b].append((f1, 1.0))
            if a in at:
                at[a].append((f2, 1.0))
    for (k, n), terms in src.items():
        if n in at and k != FZ_KEY and k in f:
            at[n] += [(v, c) for v, c in terms if c > 0]
    for n, terms in sorted(at.items()):
        M.group("off a frozen pair's lone way or a crossing", (L, n))
        if terms:
            M.con(terms, -INF, 0.0)


def _refill_to_high(B, raw, raw_high):
    """Issue 252: the small supplies the refill after level 3 laid (their site, layer and joins in raw now) the same in
    the high-priority result a later level 3 starts from (the cells rounds' low_level): else that one puts the ball back
    on its old site while the plan keeps the refill's lane (J7: U22 at (22, 16) with its lane from (22, 17), the
    product's paths found no start angle). -> the balls changed."""
    out = []
    for n, r_ in raw.items():
        if n in B.balls and B.balls[n].small and r_ is not None and r_ != raw_high.get(n):
            raw_high[n] = dict(r_)
            out.append(n)
    return out


def _after_route(P, B, raw, ties, coupled, rec, kept, level2, raw_high, limit, lows, levels, passes, n0, nf, i4=None, saved=False):
    """_solve_bga from its paths on (split off at the dump "route", issue 252: a replay from that dump runs this same
    code): the paths, the cells rounds (level 3 again from raw_high), the path rounds, the small supplies' windows, the
    record. -> _solve_bga's result. saved (issue 310): it starts from a state after level 3."""
    if not saved:
        stages.save(P, B, "level3", **dict(zip(BEFORE_PATHS, (raw, ties, coupled, rec, kept, level2, raw_high, levels, n0, nf, i4))))
    low_level = lambda: _low_level(P, B, raw_high, rec, kept, limit)
    _dump(B, "route", raw=raw, ties=ties, coupled=coupled, rec=rec, kept=kept, level2=level2, raw_high=raw_high, limit=limit)
    got = route(P, B, raw, ties, coupled)
    # issue 220 (round 3): a cell the paths could not draw at the soft price (route.stuck) where the paths then dropped
    # a low-priority ball or still do not draw it (route.jams): its limit becomes a hard row of the integer model (_cell_rows,
    # B._cell_lim) and the low-priority level and the paths are solved again, at most CELL_ROUNDS times; a round is
    # kept when it has fewer cells left, then fewer high-priority balls lost, then more low-priority balls out (else the one before
    # stands and its paths are laid again)
    lim_at = lambda: {L: dict(c) for L, c in B._cell_lim.items()}
    score = lambda lv, g: (sum(len(c) for c in route.jams.values()),
                           sum(1 for n in g[3] if B.balls[n].kind != "low"),
                           -((lv["out"] if lv else 0) - sum(1 for n in g[3] if B.balls[n].kind == "low")))
    note = lambda r_: {L: [[list(n), k] for n, k in sorted(c.items())] for L, c in r_.items()}
    best = (raw, level2, ties, got, lim_at(), score(level2, got), dict(route.stuck), dict(route.jams))
    cells = [{"round": 0, "stuck": note(route.stuck), "jams": note(route.jams), "score": list(best[5])}]
    for cr in range(1, CELL_ROUNDS + 1):
        g_lost = [n for n in best[3][3] if B.balls[n].kind == "low"]
        if not lows or not best[6] or not (g_lost or best[7]):
            break
        for L, c in best[6].items():
            for n, k in c.items():
                B._cell_lim.setdefault(L, {})[n] = min(k, B._cell_lim.get(L, {}).get(n, INF))
        raw_c, level2_c = low_level()
        ties_c = level2_c.pop("ties") if "ties" in level2_c else rec.get("ties", [])
        del FAULTS[nf:]
        got_c = route(P, B, raw_c, ties_c, coupled)
        sc = score(level2_c, got_c)
        cells.append({"round": cr, "limits": note(B._cell_lim), "stuck": note(route.stuck), "jams": note(route.jams),
                      "score": list(sc), "low_out": level2_c["out"]})
        _say("cells round %d: %s (before %s)" % (cr, sc, best[5]))
        if sc < best[5]:
            best = (raw_c, level2_c, ties_c, got_c, lim_at(), sc, dict(route.stuck), dict(route.jams))
            cells[-1]["kept"] = True
            continue
        B._cell_lim = best[4]                                # the round before stands: its paths laid again
        del FAULTS[nf:]
        best = best[:3] + (route(P, B, best[0], best[2], coupled),) + best[4:]
        break
    best, path_rounds = _path_rounds(P, B, best, low_level, rec, coupled, nf, bool(lows), kept)
    raw, level2, ties, got = best[:4]
    step = (raw, ties, coupled, rec, kept, level2, levels, got, cells, path_rounds, n0, i4)
    stages.save(P, B, "paths", **dict(zip(AFTER_PATHS, step)))      # issue 310
    return _after_paths(P, B, limit, *step)


AFTER_PATHS = ("raw", "ties", "coupled", "rec", "kept", "level2", "levels", "got", "cells", "path_rounds", "n0", "i4")


def _after_paths(P, B, limit, raw, ties, coupled, rec, kept, level2, levels, got, cells, path_rounds, n0, i4, first="window"):
    """_after_route from the window step on (issue 310: what a state after the paths, or with first = "product" one after
    the windows, goes on with): the small supplies' windows, the record. -> _solve_bga's result."""
    passes = kept["passes"]
    windows = first != "product" and P.solve.get("small_window")
    if windows and getattr(B, "_small", None):               # issue 235: the small supplies' windows, last
        from Tools.KiCadDesignTools.planning.fanout import window      # (nothing after them solves the low-priority
        raw, got = window.run_all(P, B, raw, ties, coupled, rec, kept, level2, limit, got)     # level again)
    if first != "product":
        stages.save(P, B, "window", **dict(zip(AFTER_PATHS, (raw, ties, coupled, rec, kept, level2, levels, got, cells, path_rounds, n0, i4))))
    guard = _pair_guard(P, B, raw, got[3])                   # issue 232 (K323): fewer than before the parts: stop
    flows, sinks, start, lost, own, side_of, units, crossed = got
    for n in lost:
        raw[n]["layer"] = None
        if B.balls[n].kind in ("signal", "low"):
            raw[n]["site"] = None
    wide = getattr(route, "wide", {})                        # issue 178: wide or narrow as the paths left them
    for n, r in raw.items():
        if r.get("join") and r["join"] in lost:              # a joined ball whose lead got no path
            lost.append(n)
            r["layer"] = None
            r.pop("join")
        elif ((B.balls[n].kind == "track" and B.balls[n].unit) or data.sig_unit(B.balls[n])) and n in wide:
            r["wide"] = wide[n]["wide"]                      # (issue 279: a must signal's, "left" when it got no way)
            if not wide[n]["wide"]:
                r["thin"] = {k: v for k, v in wide[n].items() if k != "wide"}
        elif (B.balls[n].kind == "track" and B.balls[n].unit) or data.sig_unit(B.balls[n]):
            r.pop("wide", None)
    out = {"passes": passes, "used": passes.index(rec), "share": rec["share"], "no_via": rec["no_via"], "balls": raw,
           "flows": flows, "sinks": sinks, "start": start, "lost": lost, "own": own, "side": side_of,
           "status": rec["assign"]["status"], "message": rec["assign"]["message"], "route_info": ROUTE_INFO[n0:],
           "faults": [f for f in FAULTS if f["bga"] == B.ref]}
    if B.tie_cands or B.diag_cands:
        out["ties"] = ties
    if P.caps.get("more_vias") and getattr(B, "cap_fix", None):     # issue 252: the parts' vias no ball's own holds
        out["more_vias"] = more_vias_of(B, raw)
    if (getattr(B, "cap_fix", None) or {}).get("own"):      # issue 295: the parts' own vias (no ball's)
        out["own_vias"] = own_vias_of(B, raw)
    if B.pairs:                                              # issue 160
        out["units"], out["coupled"], out["crossed"] = units, coupled, crossed
        out["split_why"] = getattr(route, "why", {})          # issue 164
    if P.solve.get("route_time"):                            # issue 196 follow-up
        out["route_cut"] = list(getattr(route, "cut", []))
    if level2 is not None:
        out["low"] = level2
        if getattr(B, "_least_log", None):                   # issue 241
            out["low"] = dict(level2, least_log=list(B._least_log))
    if len(cells) > 1 or cells[0]["stuck"] or cells[0]["jams"]:     # issue 220 (round 3)
        out["cells"] = cells
    if path_rounds:                                          # issue 232 (K323)
        out["path_rounds"] = path_rounds
    if guard:
        out["guard"] = guard
    FZ_ = getattr(B, "_frozen", None)
    if FZ_:                                                  # issue 299: the product's check holds it to this
        out["frozen"] = {"balls": {n: {"site": list(r_["site"]) if r_["site"] is not None else None, "layer": r_["layer"],
                                       "nodes": [list(q) for q in r_["nodes"]], **({"k": r_["k"]} if r_["k"] > 1 else {})}
                                   for n, r_ in sorted(FZ_["balls"].items())},
                         "units": sorted(list(u_["pair"]) for us in FZ_["units"].values() for u_ in us.values())}
    if getattr(B, "_small_window", None):                    # issue 235
        out["small_window"] = B._small_window
    if levels is not None:                                   # issue 243: the three levels, then what came after them
        levels["after"] = _tally(i4)
        out["levels"] = levels
    if getattr(B, "_level1_limit", False):                   # issue 259 (raw only: product.py's solve.status)
        out["level1_limit"] = True
    if getattr(B, "cap_cands", None) is not None:            # issue 76
        out["caps"] = cap_result(P, B, B.cap_cands, rec.get("caps"), raw)
    if B.small_first:                                        # issue 188: the small level and what it fixed
        sfix = getattr(B, "_small", None) or {"balls": {}}
        out["small_first"] = {"level": rec.get("small"), "kept": rec.get("kept"),
                              "balls": {n: dict({"thin": r["thin"], "steps": len(r["nodes"]) - 1}, **({"wide": list(r["wide"])} if r.get("wide") is not None else {}))
                                        for n, r in sorted(sfix["balls"].items())
                                        if r.get("nodes") and raw.get(n, {}).get("layer")}}
    return out


LANE_RESTORE_COUNTS = 6  # issue 251: the counts the lanes' restore pass (and its exchanges) may take at most


def _lane_states(B, snap, spec, states, by=None):
    """Issue 251: the plan (fix, record) of snapshot `snap` (deep copies) with each best-effort group of spec at its state
    ("full": as in the snapshot, "thin": lanes.thin_out all the way, "released": lanes.release); the plan's free sites
    only lose those the changed groups alone kept (_free_less). by: {gid: balls} for the record. -> (fix, record)."""
    fix, R = copy.deepcopy(snap[0]), copy.deepcopy(snap[1])
    free0 = {tuple(s_) for s_ in fix["free"]}
    why = "the low-priority level's choice (issue 251)"
    gone = set()
    for gid, st in sorted(states.items()):
        if st == "thin":
            lanes.thin_out(fix, R, gid, None, LANE_REACH, (by or {}).get(gid, []), why)
            gone |= spec[gid]["beside"]
        elif st == "released":
            lanes.release(fix, R, gid, (by or {}).get(gid, []), why)
            gone |= spec[gid]["beside"] | spec[gid]["under"]
    fix["free"] = _free_less(free0, gone, {tuple(s_) for s_ in fix["free"]})
    R["free"] = sorted((list(s_) for s_ in fix["free"]), key=lambda s_: (len(s_), s_))
    return fix, R


def _states_now(B, spec):
    """Issue 251: each group of spec as the plan has it now: "released" (not planned), "thin" (no step at class width
    left), else "full"."""
    fix = B._small
    out = {}
    for gid, g in spec.items():
        r = fix["balls"].get(g["ball"])
        if r is None or fix["groups"].get(g["ball"]) != gid:
            out[gid] = "released"
        elif any(g["fix"].get("wide") or ()) and not any(r.get("wide") or ()):
            out[gid] = "thin"
        else:
            out[gid] = "full"
    return out


def _low_level_choose(P, B, raw_high, rec, kept, limit):
    """Issue 251 (lanes = "choose"): the low-priority level with the best-effort lanes as choices of its counts (low_batch,
    finish = False), a second batch as _low_more has it, then the restore pass: each lane the counts thinned or released,
    the most mm first, back at its next better state (full, then thin) with every other lane as it is, kept when a count
    with the last batch's freedom (its plane vias that may move), a hard row "at least the level's number out" and no
    objective (a question of feasibility, class low.restore; every plane via on a corner of a low-priority ball may move)
    has a solution; then, while one is still not full, one pass
    of exchanges (that lane full, one other single lane near the same balls released, kept when the mm rise at the same
    count); LANE_RESTORE_COUNTS counts at most. The solve with the costs (_low_tail) runs once, after it."""
    lows = [n for n, b in B.balls.items() if b.kind == "low"]
    n_of = lambda r_: sum(1 for n in lows if ((r_ or {}).get(n) or {}).get("layer"))
    snap = copy.deepcopy((B._small, B._lane_record))
    spec0, _ = lane_ind_spec(B, *copy.deepcopy(snap))
    _say("level 3: batch 1 starts (%d low-priority balls, limit %.0f s)" % (len(lows), limit))
    t_l3 = now(P)
    _, ctx = low_batch(P, B, raw_high, rec, kept, limit, finish=False)
    _say("level 3: batch 1 ends: %d out (%s), %.0f s" % (n_of(ctx["raw2"]), ((ctx["info"] or {}).get("floor") or {}).get("taken")
                                                          or (ctx["info"] or {}).get("message"), now(P) - t_l3))
    view = lambda c: (dict(raw_high, **{n: c["raw2"][n] for n in lows if ((c["raw2"] or {}).get(n) or {}).get("layer")}),
                      {"out": n_of(c["raw2"]), "of": len(lows), "room": {"move": dict(c["move"])}})
    more = _low_more(P, B, raw_high, *view(ctx))
    again = None
    if more:                                             # (issue 211 round 4: once more with the plane vias at the corners)
        snap1 = copy.deepcopy((B._small, B._lane_record))
        _say("level 3: batch 2 starts (%d plane vias at corners freed)" % len(more))
        _, ctx2 = low_batch(P, B, raw_high, rec, kept, limit, more, finish=False)
        _say("level 3: batch 2 ends: %d out" % n_of(ctx2["raw2"]))
        again = {"more": more, "out": [n_of(ctx["raw2"]), n_of(ctx2["raw2"])]}
        if n_of(ctx2["raw2"]) > n_of(ctx["raw2"]):
            ctx = ctx2
        else:
            B._small, B._lane_record = snap1
    target = n_of(ctx["raw2"])
    R_now, F_now = B._lane_record, B._small
    states = _states_now(B, spec0)
    by = {}
    for rc in R_now.get("low_choice", []):
        for c in rc.get("changes", []):
            gid = next((g for g, x in spec0.items() if x["ball"] == c["ball"]), None)
            if gid is not None:
                by[gid] = c["for"]
    rest = {"target": target, "before": {spec0[g]["ball"]: st for g, st in sorted(states.items()) if st != "full"},
            "tries": []}
    counts = [0]
    # the freedom of a second try for every low-priority ball (not only those left): each [[plane]] / plane ball whose via
    # stands on a corner of one may move (as _low_more gives it to the balls a first try left)
    at_ = {}
    for n, r in raw_high.items():
        if r and r.get("site") is not None and n in B.balls and B.balls[n].kind == "plane":
            at_.setdefault(tuple(r["site"]), n)
    corner = {at_[tuple(s_)] for p in lows for s_ in B.balls[p].corners() if tuple(s_) in at_}
    free_mv = set(ctx["fixed"].get("move") or ()) | corner
    fixed_t = dict(ctx["fixed"], low_floor=target, zero=True, move=free_mv)
    fixed_t.pop("lanes_only", None)
    raw_best = ctx["raw2"]
    t_pass = now(P)                                      # issue 252: RESTORE_TRY per try, RESTORE_PASS for the pass
    try_lim = min(float(limit), RESTORE_TRY)

    def fits(st_):
        """One count with the lanes at st_: (raw or None)."""
        _say("lanes' restore pass: asks %s" % {spec0[g]["ball"]: v for g, v in sorted(st_.items()) if v != states.get(g)})
        if now(P) - t_pass >= RESTORE_PASS:
            _say("lanes' restore pass: %.0f s used of %.0f, no more tries" % (now(P) - t_pass, RESTORE_PASS))
            counts[0] = LANE_RESTORE_COUNTS
            return (None, None), {"status": None, "seconds": 0.0, "skipped": "pass limit"}
        counts[0] += 1
        keep = B._small, B._lane_record
        B._small, B._lane_record = _lane_states(B, snap, spec0, st_, by)
        try:
            r_, i_ = assign(P, B, rec["share"], set(kept["placed"]), try_lim, True, kept["plan"], fixed_t, step="restore")
        finally:
            trial = B._small, B._lane_record
            B._small, B._lane_record = keep
        ok_ = r_ is not None and n_of(r_) >= target
        if r_ is None and (i_ or {}).get("status") != 2:
            _say("lanes' restore pass: a try stopped at its limit (%.0f s) without an answer: does not fit" % try_lim)
        return (r_, trial) if ok_ else (None, None), i_
    back = bool((ctx["info"] or {}).get("back"))             # issue 252 ([solve] lanes_back = "count"): by halves
    if back and target and ctx["raw2"] is not None:
        rest["mode"] = "back"
        t_back = now(P)

        mvable = set(free_mv)
        site_now = lambda r_, n: tuple(((r_ or {}).get(n) or (raw_high.get(n) or {})).get("site") or ())
        pitch_ = max(B.px, B.py)
        bxy = {n: B.xy(b.c, b.r) for n, b in B.balls.items()}
        lane_pts = {g: [bxy[spec0[g]["ball"]]] + [B.node_xy(L, q) for L, qs in spec0[g]["nodes"].items() for q in qs] for g in spec0}
        cheb = lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1]))

        def region(g, R):
            """the low-priority balls and movable plane vias within R pitches of lane g's ball and points"""
            reach = R * pitch_ + 1e-9
            near = lambda n: any(cheb(bxy[n], q) <= reach for q in lane_pts[g])
            return {n for n in lows if near(n)}, {n for n in mvable if near(n)}

        def local(gs, R):
            """lanes gs: their regions free, every other low-priority ball and movable plane via pinned at the present state"""
            cur = state[1]
            free_l, free_p = set(), set()
            for g in gs:
                l_, p_ = region(g, R)
                free_l |= l_
                free_p |= p_
            balls = dict(fixed_t["balls"])
            for n in lows:
                if n not in free_l:
                    balls[n] = cur.get(n) if (cur.get(n) or {}).get("layer") else None
            for n in mvable - free_p:
                balls[n] = dict(balls.get(n) or {}, site=list(site_now(cur, n)))
            return dict(fixed_t, balls=balls, move=free_p), free_l | free_p

        changed = {}                                     # ball -> the question number it last moved at

        def ask(st_, what, gs, R):
            if now(P) - t_back >= BACK_PASS:
                rest["tries"].append({"what": what, "skipped": "pass limit"})
                return False
            counts[0] += 1
            fx, free_ = local(gs, R)
            _say("lanes put back: asks %s, R %g (%d balls and plane vias free; %d held)" % (what, R, len(free_), target))
            keep = B._small, B._lane_record
            B._small, B._lane_record = _lane_states(B, snap, spec0, st_, by)
            try:
                r_, i_ = assign(P, B, rec["share"], set(kept["placed"]), try_lim, True, kept["plan"], fx, step="restore")
            finally:
                trial = B._small, B._lane_record
                B._small, B._lane_record = keep
            ok_ = r_ is not None and n_of(r_) >= target
            rest["tries"].append({"what": what, "R": R, "free": len(free_), "fits": ok_, "status": (i_ or {}).get("status"),
                                  "seconds": (i_ or {}).get("seconds"), "vars": (i_ or {}).get("vars"), "rows": (i_ or {}).get("cons")})
            _say("lanes put back: %s, R %g: %s (status %s, %s vars, %s rows, %s s)" % (
                what, R, "yes" if ok_ else "no", (i_ or {}).get("status"), (i_ or {}).get("vars"), (i_ or {}).get("cons"),
                (i_ or {}).get("seconds")))
            if ok_:                                      # every state that fits is kept: stopping is valid any time
                for n in free_:
                    a_, b_ = (state[1].get(n) or {}), (r_.get(n) or {})
                    if (a_.get("site"), a_.get("layer")) != (b_.get("site"), b_.get("layer")):
                        changed[n] = counts[0]
                state[0], state[1] = st_, r_
                B._small, B._lane_record = trial
            return ok_

        def single(g, tag, Rs, thin=True):
            """one lane: full, then thin (when released and thin), at each R of Rs"""
            for better in (("full", "thin") if thin and state[0][g] == "released" else ("full",)):
                st_ = dict(state[0])
                st_[g] = better
                what = "%s %s (%s)" % (spec0[g]["ball"], better, tag)
                if any(ask(st_, what, [g], R_) for R_ in Rs):
                    return True
            return False

        state = [states, raw_best]
        no_at = {}                                       # lane -> the question number of its last "no"
        out_ = lambda: sorted((g for g, st in state[0].items() if st != "full"), key=lambda g: (-spec0[g]["value"], g))
        # (1) every lane once, full at R3: lanes whose regions are apart (one pitch between) asked together, a no split
        groups = []
        for g in out_():
            for grp in groups:
                if len(grp) < BACK_GROUP and all(min(cheb(a, b) for a in lane_pts[g] for b in lane_pts[h])
                                                 > (2 * BACK_R[0] + 1) * pitch_ for h in grp):
                    grp.append(g)
                    break
            else:
                groups.append([g])
        for grp in groups:
            if len(grp) > 1:
                st_ = dict(state[0])
                for g in grp:
                    st_[g] = "full"
                if ask(st_, "+".join(spec0[g]["ball"] for g in grp) + " full (R3 round)", grp, BACK_R[0]):
                    continue
            for g in grp:
                if not single(g, "R3 round", [BACK_R[0]], thin=False):
                    no_at[g] = counts[0]
        # (2) those still out, longest first: full at the wider R, then thin at both
        for g in out_():
            st_ = dict(state[0])
            st_[g] = "full"
            if ask(st_, "%s full (wide round)" % spec0[g]["ball"], [g], BACK_R[1]):
                continue
            if state[0][g] == "released":
                st_[g] = "thin"
                what = "%s thin (wide round)" % spec0[g]["ball"]
                if ask(st_, what, [g], BACK_R[0]) or ask(st_, what, [g], BACK_R[1]):
                    continue
            no_at[g] = counts[0]
        # (3) a second look where something moved since the lane's no
        for g in out_():
            if any(changed.get(n, -1) > no_at.get(g, -1) for n in set().union(*region(g, BACK_R[1]))):
                single(g, "second look", list(BACK_R))
        states, raw_best = state
        rest["seconds"] = round(now(P) - t_back, 1)
    elif target and ctx["raw2"] is not None:
        for gid in sorted((g for g, st in states.items() if st != "full"), key=lambda g: (-spec0[g]["value"], g)):
            for better in (("full", "thin") if states[gid] == "released" else ("full",)):
                if counts[0] >= LANE_RESTORE_COUNTS:
                    break
                st_ = dict(states)
                st_[gid] = better
                (r_, trial), i_ = fits(st_)
                rest["tries"].append({"ball": spec0[gid]["ball"], "to": better, "fits": r_ is not None,
                                      "status": i_.get("status"), "seconds": i_.get("seconds")})
                if r_ is not None:
                    states, raw_best = st_, r_
                    B._small, B._lane_record = trial
                    break
        for gid in sorted((g for g, st in states.items() if st != "full"), key=lambda g: (-spec0[g]["value"], g)):
            near = set().union(*[{(B.balls[n].c, B.balls[n].r)} for n in by.get(gid, [])]) if by.get(gid) else set()
            pts = lambda g: set().union(*spec0[g]["nodes"].values())
            others = sorted((o for o, st in states.items() if st == "full" and o != gid and spec0[o]["value"] < spec0[gid]["value"]
                             and near and min(max(abs(q[0] - p[0]), abs(q[1] - p[1])) for q in pts(o) for p in near) <= LANE_NEAR),
                            key=lambda o: (spec0[o]["value"], o))
            for o in others:
                if counts[0] >= LANE_RESTORE_COUNTS:
                    break
                st_ = dict(states)
                st_[gid], st_[o] = "full", "released"
                (r_, trial), i_ = fits(st_)
                rest["tries"].append({"ball": spec0[gid]["ball"], "to": "full", "against": spec0[o]["ball"],
                                      "fits": r_ is not None, "status": i_.get("status"), "seconds": i_.get("seconds")})
                if r_ is not None:
                    by.setdefault(o, by.get(gid, []))
                    states, raw_best = st_, r_
                    B._small, B._lane_record = trial
                    break
    if rest["tries"]:                                    # the record of the choices survives the rebuilt plan
        B._lane_record["low_choice"] = list(R_now.get("low_choice", []))
    rest.update(after={spec0[g]["ball"]: st for g, st in sorted(states.items()) if st != "full"}, counts=counts[0],
                kept_mm=round(sum(spec0[g]["value"] for g, st in states.items() if st == "full"), 3))
    # issue 252: a kept try rebuilt the plan and its record (_lane_states: new objects); the level's record (rec
    # "small", the product's small_first level) and the refill after it hold the old ones: the new ones copied in
    # (J3: the product listed all 21 lanes released and missed the refill's V21, "leaves on L3, allowed L4")
    for old_, attr_ in ((R_now, "_lane_record"), (F_now, "_small")):
        new_ = getattr(B, attr_)
        if new_ is not old_ and old_ is not None:
            old_.clear()
            old_.update(new_)
            setattr(B, attr_, old_)
    B._lane_record.setdefault("low_restore", []).append(rest)
    _say("lanes restored after the low-priority level: %s" % rest)
    if raw_best is not ctx["raw2"]:                      # the last count that fitted: the low-priority balls where it has them
        ctx["raw2"] = raw_best                           # and the plane vias it moved (the solve with the costs may move
        mv_ = dict(ctx["move"])                          # them too)
        for n in sorted(free_mv - set(mv_)):
            mv_[n] = list(raw_high[n]["site"])
        ctx["move"] = mv_
        ctx["fixed"] = dict(ctx["fixed"], move=set(mv_))
    _say("level 3: the tail starts (the cost solve)")
    t_tl = now(P)
    raw, level2 = _low_tail(P, B, **ctx)
    _say("level 3: the tail ends: %s out, %.0f s" % (level2.get("out"), now(P) - t_tl))
    if again is not None:
        level2["again"] = again
    level2["restore"] = rest
    return raw, level2


def _low_level(P, B, raw_high, rec, kept, limit):
    """The low-priority level on raw_high (issue 156 and its later rounds; _solve_bga's low_level, a function of its own
    for the replays of issue 246). -> raw, level2."""
    fx_ = getattr(B, "_small", None)
    if P.solve.get("lanes") == "choose" and fx_ and fx_.get("free") is not None and getattr(B, "_lane_record", None) is not None:
        return _low_level_choose(P, B, raw_high, rec, kept, limit)          # issue 251
    raw, level2 = low_batch(P, B, raw_high, rec, kept, limit)
    more = _low_more(P, B, raw_high, raw, level2)
    if more:                                             # issue 211 round 4: once more with the plane vias at the
        raw2_, level2_ = low_batch(P, B, raw_high, rec, kept, limit, more)        # corners of those left free
        level2_["again"] = {"more": more, "out": [level2["out"], level2_["out"]]}
        if level2_["out"] > level2["out"]:
            raw, level2 = raw2_, level2_
        else:
            level2["again"] = level2_["again"]
    if getattr(B, "_small", None) and level2["out"] < level2["of"]:
        level2["small"] = _small_blockers(P, B, raw, rec, kept, limit)      # issue 188: which small supply holds them
    R_ = getattr(B, "_lane_record", None)
    if getattr(B, "_small", None) and R_ is not None and B._small.get("free") is not None:
        # issue 211 (round 2): a low-priority ball held back by best-effort lanes: those lanes run thin near it, the next
        # round release them; the high-priority balls stay as they are (a released ball keeps its via and layer)
        fix_, tried, gave = B._small, set(), []
        for rnd in range(LANE_LOW_ROUNDS):
            by = (level2.get("small") or {}).get("by") or {}
            if level2["out"] == level2["of"] or not by:
                break
            must_g = {g for m, g in fix_["groups"].items() if B.balls[m].must}
            n_ = 0
            for gh, holders in sorted(by.items(), key=lambda kv: (len(kv[0]), kv[0])):
                at = (B.balls[gh].c, B.balls[gh].r)
                for g in sorted({fix_["groups"][m] for m in holders if m in fix_["groups"]} - must_g):
                    if (gh, g) not in tried and lanes.thin_out(fix_, R_, g, at, LANE_REACH, [gh], "a low-priority ball held back"):
                        tried.add((gh, g))
                        n_ += 1
                    else:
                        n_ += len(lanes.release(fix_, R_, g, [gh], "a low-priority ball held back"))
            if not n_:
                break
            raw, level2 = low_batch(P, B, raw_high, rec, kept, limit)
            gave.append({"round": rnd, "out": level2["out"], "changed": n_})
            _say("low-priority balls round %d: %d / %d out after %d changes" % (rnd, level2["out"], level2["of"], n_))
            if level2["out"] < level2["of"]:
                level2["small"] = _small_blockers(P, B, raw, rec, kept, limit)
        if gave:
            level2["lanes_gave"] = gave
    return raw, level2


def _small_blockers(P, B, raw, rec, kept, limit):
    """Issue 188: the low-priority balls the small level's paths hold back: the low-priority count solved once more with the
    small supplies' nodes and join strips open to them and no via kept off their class width's strips (their own vias
    and layers as before); each one that gets out only so
    is listed with the small supplies whose paths pass within one lattice step of its via's corners on the layer it took
    (else the nearest such path). -> {"lost", "freed": [low ball], "by": {low ball: [small balls]}, "other": lost and not
    freed, "seconds", "status"}."""
    sfix = B._small
    lost = sorted((n for n, b in B.balls.items() if b.kind == "low" and not raw.get(n, {}).get("layer")),
                  key=lambda n: (B.balls[n].r, B.balls[n].c))
    fixed = {"balls": {n: raw.get(n) for n, b in B.balls.items() if b.kind != "low"}, "ties": rec.get("ties", []),
             "coupled": rec["assign"].get("coupled", [])}
    B._small = dict(sfix, nodes={}, strips={}, open=True)
    try:
        raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
    finally:
        B._small = sfix
    freed = [n for n in lost if raw2 is not None and (raw2.get(n) or {}).get("layer")]
    by = {}
    for n in freed:
        r = raw2[n]
        L = r["layer"]
        # where it stands: its ball's lattice point and, with a via, that via's corners (the small supplies' layers are
        # not the pad layer: a low-priority ball that now leaves on another layer was held by their points on theirs)
        near = {(B.balls[n].c, B.balls[n].r)} | (set(B.feed(L, tuple(r["site"]))) if r.get("site") and len(r["site"]) == 2 else set())
        dist = {}
        for m, s in sfix["balls"].items():
            if s.get("nodes"):
                dist[m] = min(max(abs(q[0] - p[0]), abs(q[1] - p[1])) for q in s["nodes"] for p in near)
        close = sorted(m for m, d in dist.items() if d <= 1)
        by[n] = close or sorted(dist, key=lambda m: (dist[m], m))[:1]
    return {"lost": lost, "freed": freed, "by": by, "other": [n for n in lost if n not in freed], "seconds": info["seconds"],
            "status": info["status"]}


CAP_WHY =("via", "ball", "room", "site")     # issue 76: the reasons a capacitor was not placed, the first that holds


def cap_json(C, k):
    """A candidate as the product records it (BGA-centre mm)."""
    r = C.cands[k]
    box = lambda b: {"centre": [round(b.c[0], 4), round(b.c[1], 4)], "u": [round(b.u[0], 6), round(b.u[1], 6)],
                     "v": [round(b.v[0], 6), round(b.v[1], 6)], "half": [round(b.hu, 4), round(b.hv, 4)], "rr": round(b.rr, 4)}
    out = {k_: r[k_] for k_ in ("theta", "pos", "centre", "width", "ring", "far", "dist", "stub", "cost", "guard")}
    out["court"] = [list(p) for p in r["court"]]
    for k_ in ("crt", "covers"):                             # issue 229: the courtyard itself, a pad over several vias
        if k_ in r:
            out[k_] = [list(p) for p in r[k_]]
    for k_ in ("moved", "move"):                             # issue 232: how far step 2 moved it
        if k_ in r:
            out[k_] = r[k_]
    for side in ("rail", "gnd"):
        out[side] = dict(r[side], box=box(r["boxes"][side]))
    return out


def cap_result(P, B, C, rec, raw):
    """Issue 76: what became of every capacitor. -> {"placed": [{"ref", "type", candidate (cap_json)}], "not": [{"ref",
    "why" (CAP_WHY or "time"), "text"}], "rounds", "baseline", "seconds", "candidates"}. The refs of a type take its
    chosen candidates cheapest first; a type's other refs are judged against the final assignment by its candidates:
    the one with the fewest reasons gives the first of CAP_WHY that holds ("via": its rail or ground via already has
    [caps] per_via pads; "ball": banned or taken away for a ball (named); "room": another capacitor's squares or a via
    of another net on a site it closes; "site": its rail or ground via is not there); no reason at all: "time" (the
    placing model stopped at its limit). A type without any candidate: "site" with what took its positions."""
    rec = rec or {"chosen": [], "given": {}, "ban_for": {}, "rounds": [], "baseline": None, "seconds": 0.0}
    chosen = list(rec["chosen"])
    if getattr(C, "two_step", None):                         # issue 232: the placed parts as settled (step 2)
        from Tools.KiCadDesignTools.planning.fanout import parts
        parts.realise(C, chosen)
    given = {int(k): n for k, n in rec["given"].items()}
    ban_for = {int(k): n for k, n in rec["ban_for"].items()}
    vias = {}
    for n, r in raw.items():
        if r.get("site"):
            vias[tuple(r["site"])] = B.balls[n].net
    own_at = {(tuple(m["site"]), m["net"]) for m in own_vias_of(B, raw)}     # issue 295: the parts' own vias
    for s, net in own_at:
        vias.setdefault(s, net)
    used = collections.Counter()
    cells = set()
    for k in chosen:
        r = C.cands[k]
        if r["rail"]["site"] is not None:
            used[tuple(r["rail"]["site"]), "rail"] += 1
        used[tuple(r["gnd"]["site"]), "ground"] += 1
        cells |= set(r["cells"])
    placed, nots = [], []
    prs = caps.pairs(C, P)                                   # issue 216
    clash = _ClashSet(C) if getattr(C, "lazy", False) else caps.conflicts(C)     # issue 229: judged exactly, pair by pair
    cand_ref, type_of = {}, {}                               # issue 186: chosen candidate -> ref; not placed ref -> type
    for t_i, T in enumerate(C.types):
        mine = sorted((k for k in chosen if C.cands[k]["type"] == t_i), key=lambda k: (C.cands[k]["cost"], k))
        gone = sorted((k for k in given if C.cands[k]["type"] == t_i), key=lambda k: (C.cands[k]["cost"], k))
        refs = list(T["refs"])
        for ref, k in zip(refs, mine):
            placed.append(dict(cap_json(C, k), ref=ref, type=t_i, rail_net=T["rail"], gnd_net=T["gnd"]))
            if (tuple(C.cands[k]["gnd"]["site"]), T["gnd"]) in own_at:     # issue 295: its ground via its own
                placed[-1]["gnd"]["own"] = True
            cand_ref[k] = ref
        type_of.update({ref: t_i for ref in refs[len(mine):]})
        rest = refs[len(mine):]
        for ref, k in zip(rest, gone):
            nots.append({"ref": ref, "why": "ball", "ball": given[k], "text": "given way to ball %s" % given[k]})
            if "tried" in rec:                               # issue 186: the other positions it tried first
                nots[-1]["tried"] = rec["tried"].get(str(k), 0)
                nots[-1]["text"] += " (%d other position%s tried)" % (nots[-1]["tried"], "" if nots[-1]["tried"] == 1 else "s")
        rest = rest[len(gone):]
        drop = (rec.get("dropped") or {}).get(str(t_i), [])  # issue 220: placed before, its positions banned for a ball
        for ref, X in zip(rest, drop):
            nots.append({"ref": ref, "why": "ball", "ball": X, "text": "its positions banned for ball %s (they closed its way out)" % X})
        rest = rest[len(drop):]
        if not rest:
            continue
        if not T["cands"]:
            for ref in rest:
                nots.append({"ref": ref, "why": "site", "text": C.none.get(ref, "no position")})
            continue
        best = None
        for k in T["cands"]:
            r = C.cands[k]
            rs, gs = tuple(r["rail"]["site"]) if r["rail"]["site"] is not None else None, tuple(r["gnd"]["site"])
            why = {}
            if k in ban_for:
                why["ball"] = "ball %s" % ban_for[k]
            if str(k) in rec.get("keep_exit", {}):         # issue 186: a pinned ball's exit on the capacitors' layer
                why = {"site": "it closes the exit of %s (pinned to %s)" % (rec["keep_exit"][str(k)], C.layer)}
                key = (len(why), CAP_WHY.index("site"), k)
                if best is None or key < best[0]:
                    best = (key, why)
                continue
            r_off = rs is not None and vias.get(rs) != T["rail"]
            if r_off or vias.get(gs) != T["gnd"]:
                why["site"] = "no via of %s at %s" % (T["rail"] if r_off else T["gnd"], list(rs if r_off else gs))
            if used[rs, "rail"] >= P.caps["per_via"]["rail"] or used[gs, "ground"] >= P.caps["per_via"]["ground"]:
                why["via"] = "the via at %s has [caps] per_via pads" % list(rs if used[rs, "rail"] >= P.caps["per_via"]["rail"] else gs)
            if (set(r["cells"]) & cells and (not prs or any(set(r["cells"]) & set(C.cands[j]["cells"]) and (min(j, k), max(j, k))
                                                            not in prs for j in chosen))) or \
                    any((min(j, k), max(j, k)) in clash and (min(j, k), max(j, k)) not in prs for j in chosen):   # issue 216: a pair's partner
                why["room"] = "another capacitor"                # (issue 229: or a clash without a common point)
            else:
                held = [q for q, allowed in r["forbid"].items() if q in vias and vias[q] not in allowed]
                if held:
                    why["room"] = "a via of %s at %s" % (vias[held[0]], list(held[0]))
            key = (len(why), min([CAP_WHY.index(w) for w in why] or [-1]), k)
            if best is None or key < best[0]:
                best = (key, why)
        why = best[1]
        if not why:
            w, text = "time", "a free position was left (the placing model stopped at its limit)"
        else:
            w = next(x for x in CAP_WHY if x in why)
            text = why[w]
        for ref in rest:
            d = {"ref": ref, "why": w, "text": text}
            if w == "ball":
                d["ball"] = text.split()[-1]
            nots.append(d)
    fz_why = (FROZEN_TRACK, FROZEN_VIA, FROZEN_SITE)          # issue 299: what they took of each part type
    if getattr(B, "_frozen", None) is not None and getattr(C, "why", None):
        by_ref = {r: t_i for t_i, T in enumerate(C.types) for r in T["refs"]}
        for d in nots:
            cw = C.why.get(by_ref.get(d["ref"])) or {}
            n_fz = {k: cw[k] for k in fz_why if cw.get(k)}
            if n_fz:
                by = collections.Counter()
                for ns_, n_ in ((getattr(C, "frozen_by", None) or {}).get(by_ref.get(d["ref"])) or {}).items():
                    by.update({x: n_ for x in ns_})
                d["frozen"] = n_fz
                d["frozen_by"] = dict(sorted(by.items(), key=lambda kv: (-kv[1], kv[0])))     # {ball: the positions it closes}
                d["text"] += " (positions left out for the frozen tracks: %s; in the way: %s)" % (
                    ", ".join("%s %d" % kv for kv in n_fz.items()), ", ".join("%s %d" % kv for kv in list(d["frozen_by"].items())[:6]) or "-")
    out = {"placed": placed, "not": nots, "rounds": rec["rounds"], "baseline": rec["baseline"], "seconds": rec.get("seconds", 0.0),
           "candidates": len(C.cands), "build_seconds": getattr(C, "seconds", 0.0), "banned": rec.get("banned", 0)}
    if getattr(B, "pad_blocks", None):                       # issue 196 follow-up: positions left out for a pad block
        from Tools.KiCadDesignTools.planning.fanout import caps as caps_
        out["near_block"] = sum(c[caps_.NEAR_BLOCK] for c in C.why.values())
    if "diagonal" in rec:                                    # issue 220
        out["diagonal"] = rec["diagonal"]
    if getattr(C, "two_step", None):                         # issue 232: step 1's counts per part, step 2's, the feedback
        out["two_step"] = _two_step_report(P, C, chosen, cand_ref)
    if getattr(C, "exact", False):                           # issue 229
        out["rail_shared"] = _rail_shared(P, C, chosen, cand_ref, vias, prs, clash, ban_for)
        out["clash"] = dict(getattr(C, "index_stats", None) or {}, lazy=getattr(C, "lazy_total", None), cap=getattr(C, "cap_stats", None))
        per = sorted(len(T["cands"]) for T in C.types for _ in T["refs"])    # the candidates per part
        vps = sorted(len({(tuple(C.cands[k]["rail"]["site"]) if C.cands[k]["rail"]["site"] is not None else None,
                           tuple(C.cands[k]["gnd"]["site"])) for k in T["cands"]}) for T in C.types for _ in T["refs"])
        out["cands_per_part"] = {"min": per[0], "median": per[len(per) // 2], "max": per[-1], "total": len(C.cands),
                                 "via_pairs_min": vps[0], "via_pairs_median": vps[len(vps) // 2], "via_pairs_max": vps[-1]} if per else {}
    if getattr(C, "yields", None):                           # issue 216: the yielding pad blocks cut back
        out["yield"] = caps.yield_report(C, chosen, [(B.via_xy(s), n) for s, n in sorted(vias.items())], C.keep)
        out["yield_pairs"] = dict(C.yield_pairs)             # issue 220 (B): the no-good pairs the placing model had
    if "bound" in rec:                                       # issue 186, [caps] solve = "count"
        out["bound"] = rec["bound"]
        _blockers(P, B, C, nots, type_of, chosen, cand_ref, ban_for, raw, rec.get("alone", {}))
    if rec.get("one_more") is not None:                      # issue 259: [caps] one_more's questions
        out["one_more"] = rec["one_more"]
    if rec.get("backoff") in ("path", "local"):              # issue 186, second round (issue 232: its real value)
        out["backoff"] = rec["backoff"]
        out["keep_exit"] = len(rec.get("keep_exit", {}))
        if "low" in rec:
            out["low"] = rec["low"]
        for d in nots:
            t_i = type_of.get(d["ref"])
            n = int(rec.get("tried_type", {}).get(str(t_i), 0)) if t_i is not None else 0
            d["tried"] = n
            if d["why"] == "ball":
                d["text"] += " (%d position%s of its type banned for balls)" % (n, "" if n == 1 else "s")
    return out


def _two_step_report(P, C, chosen, cand_ref):
    """Issue 232: per type step 1's counts (raw, after the Pareto pick, after grounds_max, kept) with their min / median /
    max over the parts; per placed part its sites, orientation, both reach distances (grid and final) and how far step 2
    moved it; the feedback (rows, sizes, parts taken out) and step 2's solves; the stubs drawn (median / max, supply and
    ground: the length outside the pad, and the pad edge to via edge distance)."""
    def mmm(v):
        v = sorted(v)
        return {"min": v[0], "median": v[len(v) // 2], "max": v[-1]} if v else {}
    per = {k: [] for k in ("raw", "pareto", "grounds", "kept")}
    if (C.two_step or {}).get("prune_by") == "combo":       # issue 252: the combinations and their representatives
        per.update(combos=[], reps=[])
    for t_i, T in enumerate(C.types):
        st = C.topo.get(t_i) or {"raw": 0, "pareto": 0, "grounds": 0, "kept": 0}
        for _ in T["refs"]:
            for k in per:
                per[k].append(st.get(k, 0))
    placed = []
    for k in sorted(chosen, key=lambda k: data._ref_key(cand_ref.get(k, "?"))):
        r = C.cands[k]
        g = r.get("_grid") or r
        placed.append({"ref": cand_ref.get(k, "?"), "rail": r["rail"]["site"], "gnd": r["gnd"]["site"], "theta": r["theta"],
                       "reach_grid": g.get("reach"), "reach": {x: r[x].get("reach") for x in ("rail", "gnd")},
                       "kinds": [r["rail"]["kind"], r["gnd"]["kind"]], "moved": r.get("moved", 0.0)})
    stubs = {x: sorted(r[x]["len"] for r in (C.cands[k] for k in chosen) if r[x]["kind"] == "stub") for x in ("rail", "gnd")}
    edge = {x: sorted(r[x].get("reach") or 0.0 for r in (C.cands[k] for k in chosen) if r[x]["kind"] == "stub") for x in ("rail", "gnd")}
    med = lambda v: (round(v[len(v) // 2], 3), round(v[-1], 3)) if v else None
    return {"per_part": {k: mmm(v) for k, v in per.items()}, "options": dict(C.two_step, nudge=C.nudge),
            "feedback": dict(getattr(C, "feedback", None) or {}), "settle": dict(getattr(C, "settle_stats", None) or {}),
            "placed": placed, "moved": sum(1 for p in placed if p["moved"] > 1e-6),
            "stub": {"rail": {"n": len(stubs["rail"]), "median_max": med(stubs["rail"]), "edge_median_max": med(edge["rail"])},
                     "gnd": {"n": len(stubs["gnd"]), "median_max": med(stubs["gnd"]), "edge_median_max": med(edge["gnd"])}},
            "notice": P.caps.get("_notice"), "cell_rows": getattr(C, "cell_rows", None)}


def _rail_shared(P, C, chosen, cand_ref, vias, prs, clash, ban_for):
    """Issue 229: each supply via that carries two parts (the last resort) with its reason: per part, how many of its
    type's candidates off that via are free with every other part and via as placed (its own vias there, no clash or
    common point with another part, per_via room, no other net's via on a site it closes). None free: "no other
    position"; some: the placing model's cost step (cap_share) found no better count without it, or ran out of time."""
    used = collections.Counter()
    for j in chosen:
        r = C.cands[j]
        if r["rail"]["site"] is not None:
            used[tuple(r["rail"]["site"]), "rail"] += 1
        used[tuple(r["gnd"]["site"]), "ground"] += 1
    at = collections.defaultdict(list)
    for j in chosen:
        if C.cands[j]["rail"]["site"] is not None:
            at[tuple(C.cands[j]["rail"]["site"])].append(j)
    out = []
    for s, ks in sorted(at.items()):
        if len(ks) < 2:
            continue
        rec = {"via": list(s), "refs": sorted(cand_ref.get(k, "?") for k in ks), "free": {}}
        for k in ks:
            T = C.types[C.cands[k]["type"]]
            others = [j for j in chosen if j != k]
            cells = set()
            for j in others:
                cells |= set(C.cands[j]["cells"])
            free = 0
            for q in T["cands"]:
                r = C.cands[q]
                rs = tuple(r["rail"]["site"]) if r["rail"]["site"] is not None else None
                gs = tuple(r["gnd"]["site"])
                if q in ban_for or rs == s:
                    continue
                if (rs is not None and vias.get(rs) != T["rail"] and not r.get("signal")) or vias.get(gs) != T["gnd"]:
                    continue
                if (rs is not None and used[rs, "rail"] >= P.caps["per_via_free"]["rail"]) or used[gs, "ground"] >= P.caps["per_via"]["ground"]:
                    continue
                if any(qq in vias and vias[qq] not in al for qq, al in r["forbid"].items()):
                    continue
                if any((set(r["cells"]) & set(C.cands[j]["cells"]) or (min(j, q), max(j, q)) in clash) and (min(j, q), max(j, q)) not in prs
                       for j in others):
                    continue
                free += 1
            rec["free"][cand_ref.get(k, "?")] = free
        rec["text"] = "no other position for %s" % " / ".join(r_ for r_, n in sorted(rec["free"].items()) if not n) \
            if any(not n for n in rec["free"].values()) else "free positions %s: kept by the count (cap_share in the cost step)" % rec["free"]
        out.append(rec)
    return out


def _blockers(P, B, C, nots, type_of, chosen, cand_ref, ban_for, raw, alone):
    """Issue 186: each part not placed (that has candidates): "alone" (how many of its type fit with no other capacitor,
    the supply vias as before: _alone) and "blockers": {"candidates" (its type's, not banned for a ball), "caps" (the
    placed parts whose courtyard, squares or full via meet one of them, most often first), "vias" (the vias of other
    nets on a site one of them closes, "net ball"), "no_via" (candidates whose own rail or ground via is elsewhere),
    "free" (candidates nothing meets)}."""
    vias, at = {}, collections.defaultdict(list)
    for n, r in raw.items():
        if r.get("site"):
            vias[tuple(r["site"])] = B.balls[n].net
            at[tuple(r["site"])].append(n)
    use = collections.defaultdict(list)
    for j in chosen:
        r = C.cands[j]
        if r["rail"]["site"] is not None:
            use[tuple(r["rail"]["site"]), "rail"].append(j)
        use[tuple(r["gnd"]["site"]), "ground"].append(j)
    by_cell = collections.defaultdict(list)
    for j in chosen:
        for c in C.cands[j]["cells"]:
            by_cell[c].append(j)
    prs = caps.pairs(C, P)                                   # issue 216
    clash = _ClashSet(C) if getattr(C, "lazy", False) else caps.conflicts(C)     # issue 229: judged exactly, pair by pair
    for d in nots:
        t_i = type_of.get(d["ref"])
        if t_i is None or not C.types[t_i]["cands"]:
            continue
        T = C.types[t_i]
        caps_n, via_n = collections.Counter(), collections.Counter()
        vp = {}                                              # issue 229: per via pair, what took it
        n_c = no_via = free = 0
        for k in T["cands"]:
            if k in ban_for:
                continue
            n_c += 1
            r = C.cands[k]
            rs, gs = tuple(r["rail"]["site"]) if r["rail"]["site"] is not None else None, tuple(r["gnd"]["site"])
            hit = set()
            box = r.get("court_box")
            for j in {j for c in r["cells"] for j in by_cell.get(c, ())}:
                if (min(j, k), max(j, k)) in prs:          # issue 216: may stand with it on one ground via
                    continue
                if box is None or C.cands[j].get("court_box") is None or box.meets(C.cands[j]["court_box"]) or set(r["cells"]) & set(C.cands[j]["cells"]):
                    hit.add(cand_ref.get(j, "?"))
            for j in chosen:                                 # issue 229: a clash without a common point
                if (min(j, k), max(j, k)) in clash and (min(j, k), max(j, k)) not in prs:
                    hit.add(cand_ref.get(j, "?"))
            for (s, role), lim in (((rs, "rail"), P.caps["per_via"]["rail"]), ((gs, "ground"), P.caps["per_via"]["ground"])):
                if len(use.get((s, role), [])) >= lim:
                    hit |= {cand_ref.get(j, "?") for j in use[s, role]}
            for j in chosen:                                 # a placed one's closed sites on this one's vias
                rj = C.cands[j]["forbid"]
                if (rs in rj and T["rail"] not in rj[rs]) or (gs in rj and T["gnd"] not in rj[gs]):
                    hit.add(cand_ref.get(j, "?"))
            vh = {"%s %s" % (vias[q], "+".join(at[q])) for q, allowed in r["forbid"].items() if q in vias and vias[q] not in allowed}
            own = bool((vias.get(rs) == T["rail"] or r.get("signal")) and vias.get(gs) == T["gnd"])
            no_via += not own
            caps_n.update(hit)
            via_n.update(vh)
            free += not hit and not vh and own
            e = vp.setdefault((rs, gs), {"rail": list(rs) if rs else None, "gnd": list(gs), "n": 0, "free": 0, "parts": set(),
                                         "vias": set(), "no_via": 0})
            e["n"] += 1
            e["free"] += not hit and not vh and own
            e["parts"] |= hit
            e["vias"] |= vh
            e["no_via"] += not own
        top = lambda c: [k for k, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]
        d["alone"] = alone.get(str(t_i))
        d["blockers"] = {"candidates": n_c, "caps": top(caps_n)[:8], "vias": top(via_n)[:8], "no_via": no_via, "free": free}
        if getattr(C, "exact", False):                       # issue 229: each via pair of its candidates and what took it
            d["via_pairs"] = [dict(e, parts=sorted(e["parts"]), vias=sorted(e["vias"]))
                              for _, e in sorted(vp.items(), key=lambda kv: (-kv[1]["free"], len(kv[1]["parts"]) + len(kv[1]["vias"]), str(kv[0])))]


LANE_THIN_PREF = 0.3    # issue 251: what a best-effort lane kept thin is worth in the count's tie-break (mm), against released
LANE_IND_TOP = 0.4      # ... the most all lanes' gains add up to in the low-priority count (one ball is 1: the count first)


def lane_ind_spec(B, fix, record):
    """Issue 251 (lanes = "choose"): the best-effort lanes the low-priority level may change, one entry per group of one
    ball (a group of two balls on one lane stays as it is, like the must lanes), and the plan without them (each
    released, as lanes.release gives it). -> ({group id: {"ball", "site", "layer", "nodes": {layer: points}, "strips":
    {layer: strips}, "under": sites, "beside": sites (beside its steps at class width), "steps": the fix entry (for the
    class-width steps' via rows), "value": its class-width mm times its entry's weight, "mm"}}, base fix)."""
    must_g = {g for m, g in fix["groups"].items() if B.balls[m].must}
    ffree = {tuple(s_) for s_ in fix["free"]}
    spec = {}
    for gid in sorted(set(fix["groups"].values()) - must_g):
        balls = sorted(n for n, k in fix["groups"].items() if k == gid)
        if len(balls) != 1 or fix["balls"][balls[0]].get("join") or not fix["balls"][balls[0]].get("nodes"):
            continue
        n = balls[0]
        r = fix["balls"][n]
        lns = [ln for gr in record["groups"] if n in gr["balls"] for ln in gr["lanes"] if ln["lead"] == n]
        if len(lns) != 1 or lns[0].get("joiner"):
            continue
        ln, L = lns[0], r["layer"]
        strips = {(tuple(p_), tuple(q_)) for p_, q_ in ln.get("pars", ())}
        beside = set()
        for w_, b_ in zip(ln["wide"], ln["beside"]):
            if w_:
                beside |= {tuple(s) for s in b_}
        wide_mm = ln["mm"] - ln["thin_mm"]
        spec[gid] = {"ball": n, "site": tuple(r["site"]), "layer": L, "nodes": {L: {tuple(q) for q in r["nodes"]}},
                     "strips": {L: strips}, "under": {tuple(s) for s in ln["under"]} & ffree, "beside": beside & ffree,
                     "fix": r, "value": round(wide_mm * getattr(B.balls[n], "lane_weight", 1.0), 4), "mm": round(ln["mm"], 4)}
    base = copy.deepcopy(fix)
    rec_c = copy.deepcopy(record)
    for gid in spec:
        lanes.release(base, rec_c, gid, [], "issue 251: the base of the lanes' choice")
    # the sites the plan keeps free stay as they are (the plan's set, not the record's): only those the released
    # groups alone kept go (a lane's under / beside sites that are not in the plan's set were never closed)
    base["free"] = _free_less(ffree, set().union(*[g["under"] | g["beside"] for g in spec.values()]) if spec else set(),
                              {tuple(s_) for s_ in base["free"]})
    return spec, base


def _free_less(old, gone, keep):
    """Issue 251: the plan's free sites `old` less the sites in `gone` that no lane left keeps (`keep`, as lanes._refree
    has them)."""
    return {s_ for s_ in old if s_ not in gone or s_ in keep}


def _lane_ind(M, ind):
    """Issue 251: the variables of the lanes' choice in model M: per group full (f), thin (h), released (r), one of
    them. ind: B._lane_ind ({"spec", "count": True for the count's small gains}). -> {gid: (f, h, r)}."""
    spec = ind["spec"]
    tot = sum(g["value"] + LANE_THIN_PREF for g in spec.values()) or 1.0
    k = LANE_IND_TOP / tot if ind.get("count") else 0.0
    out = {}
    for gid, g in sorted(spec.items()):
        f = M.var(integer=True, gain=k * g["value"])
        h = M.var(integer=True, gain=k * LANE_THIN_PREF)
        r = M.var(integer=True)
        M.con([(f, 1.0), (h, 1.0), (r, 1.0)], 1.0, 1.0)
        out[gid] = (f, h, r)
    return out


def _lane_ind_vias(M, B, spec, LI, v):
    """Issue 251: the via rows of each best-effort lane in the low-priority level's choice (as assign's rows for a fixed
    one, each only while the lane is kept): no outward via on its lattice points but its own (full or thin), none on
    the sites under it (full or thin) nor beside its class-width steps (full), none on a corridor midpoint on its
    points or by those sites, and its class-width steps' via limits (full)."""
    mids = getattr(B, "mid_sites", None) or ()
    near = collections.defaultdict(set)
    for p_, q_ in B.clash:
        near[p_].add(q_), near[q_].add(p_)
    for gid, g in sorted(spec.items()):
        f, h, r = LI[gid]
        L = g["layer"]
        kept = [(f, 1.0), (h, 1.0)]
        for q in sorted(g["nodes"][L]):
            s_ = (q[0], q[1], 0)
            if s_ in v and s_ != g["site"]:
                M.con([(v[s_], 1.0)] + kept, -INF, 1.0)
        for s_ in sorted(g["under"], key=str):
            if s_ in v:
                M.con([(v[s_], 1.0)] + kept, -INF, 1.0)
        for s_ in sorted(g["beside"] - g["under"], key=str):
            if s_ in v:
                M.con([(v[s_], 1.0), (f, 1.0)], -INF, 1.0)
        pts = set().union(*g["nodes"].values())
        for m_ in sorted(mids, key=str):
            if m_ not in v:
                continue
            if any(e in pts for e in data.mid_ends(m_)) or near[m_] & g["under"]:
                M.con([(v[m_], 1.0)] + kept, -INF, 1.0)
            elif near[m_] & g["beside"]:
                M.con([(v[m_], 1.0), (f, 1.0)], -INF, 1.0)
        r_ = g["fix"]
        if r_["thin"] is None:
            continue
        wid = B.balls[g["ball"]].width
        for p_, q_ in _wide_steps(r_):
            fl, width = B.flank(L, min(p_, q_), max(p_, q_))
            m, vq = max_vias(B, wid, width), [v[k] for k in fl if k in v]
            ext = data.ext_side(B, L, min(p_, q_), max(p_, q_), wid) if m == 0 else []
            if ext:
                ev = [v[s_] for s_, _ in ext if s_ in v]
                if len(ev) == len(ext):
                    M.con([(x_, 1.0) for x_ in ev] + [(f, 1.0)], -INF, float(len(ev)))
            elif m == 1 and len(vq) == 2:
                M.con([(x_, 1.0) for x_ in vq] + [(f, 1.0)], -INF, 2.0)
            elif m <= 0:
                for x_ in vq:
                    M.con([(x_, 1.0), (f, 1.0)], -INF, 1.0)


def _lanes_for(B, spec, gid, raw):
    """Issue 251: the low-priority balls a change of lane gid was for (the record): those out in raw whose via is on a site
    it kept free or whose via's lattice points (on that via's layer) touch its points; else the nearest one out within
    LANE_NEAR."""
    g = spec[gid]
    sites = g["under"] | g["beside"]
    pts = set().union(*g["nodes"].values())
    near = lambda q: any(max(abs(q[0] - p[0]), abs(q[1] - p[1])) <= 1 for p in pts)
    lows = [n for n, b in B.balls.items() if b.kind == "low" and (raw.get(n) or {}).get("layer")]
    by = []
    for n in lows:
        r = raw[n]
        s = tuple(r["site"]) if r.get("site") else None
        if s and r["layer"] != B.pad_layer and (s in sites or any(near(q) for q in B.feed(r["layer"], s))):
            by.append(n)
        elif near((B.balls[n].c, B.balls[n].r)):
            by.append(n)
    if not by:
        d = {n: min(max(abs(B.balls[n].c - p[0]), abs(B.balls[n].r - p[1])) for p in pts) for n in lows}
        by = [n for n in sorted(d, key=lambda n: (d[n], n)) if d[n] <= LANE_NEAR][:1]
    return sorted(by, key=lanes._key)


def _lanes_choose_low(P, B, spec, base, rec, kept, limit, fixed, raw2, info):
    """Issue 251 (lanes = "choose"): the low-priority count's choice of the best-effort lanes (B._lane_ind: who has to give
    way, the lanes' mm a tie-break below one ball) applied to the plan with lanes.thin_out / lanes.release, each change
    recorded with the balls it was for (_low_level's restore pass may take changes back). -> raw2, the record."""
    lows = [n for n, b in B.balls.items() if b.kind == "low"]
    n_out = sum(1 for n in lows if (raw2 or {}).get(n, {}).get("layer"))
    state = dict(info.get("lanes_state") or {})
    recd = {"groups": len(spec), "count": {"out": n_out, "state": dict(state)}, "taken": "count"}
    fix, R = B._small, B._lane_record
    free0 = {tuple(s_) for s_ in fix["free"]}
    changes = []
    for gid, st in sorted(state.items()):
        if st == "full":
            continue
        g = spec[gid]
        by = _lanes_for(B, spec, gid, raw2)
        why = "the low-priority level's choice (issue 251)"
        if st == "thin":
            lanes.thin_out(fix, R, gid, None, LANE_REACH, by, why)
        else:
            lanes.release(fix, R, gid, by, why)
        changes.append({"ball": g["ball"], "to": st, "for": by, "mm": g["value"]})
    if changes:                                          # (the plan's free sites as the model had them: _refree may add)
        gone = set().union(*[spec[gid]["beside"] | (spec[gid]["under"] if st == "released" else set())
                             for gid, st in state.items() if st != "full"])
        fix["free"] = _free_less(free0, gone, {tuple(s_) for s_ in fix["free"]})
        R["free"] = sorted((list(s_) for s_ in fix["free"]), key=lambda s_: (len(s_), s_))
    recd["changes"] = changes
    recd["kept_mm"] = round(sum(spec[g]["value"] for g, st in state.items() if st == "full"), 3)
    R.setdefault("low_choice", []).append(recd)
    _say("lanes in the low-priority level: %d out; %s" % (n_out, ", ".join("%s %s for %s" % (c["ball"], c["to"], "+".join(c["for"]) or "-")
                                                                          for c in changes) or "all kept"))
    return raw2, recd


def low_batch(P, B, raw, rec, kept, limit, more=(), finish=True):
    """Issue 156, the second level: every high-priority ball keeps the via site and layer (and every tie) the first level gave
    it, a ball it left stays left; its path may move in the strips. The low-priority balls take what is left, counted only
    (no cost of theirs, none of the high-priority balls' counts again): as many out as can be. -> raw with the low-priority balls
    added, {"of", "out", "bound" (no assignment of the low-priority balls gets more out: proven when out), "status",
    "message", "seconds", "vars", "cons"}."""
    lows = [n for n, b in B.balls.items() if b.kind == "low"]
    fixed = {"balls": {n: raw.get(n) for n, b in B.balls.items() if b.kind != "low"}, "ties": rec.get("ties", []),
             "coupled": rec["assign"].get("coupled", [])}       # issue 160: the units of the first level stay units
    move, starved = _low_room(P, B, raw, lows)           # issue 211 round 4 (small_first = "lanes" only)
    for n, s in _pair_room(B, raw).items():                  # issue 222: the plane vias at a low-priority pair's corners
        move.setdefault(n, s)
    for n, s in _need_room(B, raw).items():                  # issue 228: ... and at a via-need low-priority ball's corners
        move.setdefault(n, s)
    for n in more:                                           # ... and those at a low-priority ball the first try left
        move.setdefault(n, list(raw[n]["site"]))
    move = _plane_move(P, B, raw, move, level3=True)         # issue 252: [solve] plane_move = "all"
    if move:
        fixed["move"] = set(move)
    # issue 251 (lanes = "choose"): the best-effort lanes are choices of this count (full, thin, released)
    ind = None
    fix0 = getattr(B, "_small", None)
    if P.solve.get("lanes") == "choose" and fix0 and fix0.get("free") is not None and getattr(B, "_lane_record", None) is not None:
        spec_, base_ = lane_ind_spec(B, fix0, B._lane_record)
        if spec_:
            ind = (spec_, base_)
            B._small, B._lane_ind = base_, {"spec": spec_, "count": True}
    ref = getattr(B, "_count_ref", None)                     # issue 252: the back-off's last proven count on this same
    floor = None                                             # high-priority result and parts: batch 1 holds its number
    if (P.solve.get("lanes_back") == "count" and not more and ind is not None and getattr(B, "_lows", None)
            and not (ref is not None and ref.get("strict") and ref["placed"] == set(kept["placed"])
                     and ref["high"] == _high_key(B, raw))):
        # (lanes_back: the level's high-priority result is not the one the back-off counted on (the cost solve and
        # the paths move it): the strict count once more, on this one, its lanes released as there)
        _say("low-priority batch: the strict count on level 3's high-priority result (the back-off's was on another)")
        kinds = {n: B.balls[n].kind for n in B._lows}
        keep_s, keep_i, B._small, B._lane_ind = B._small, getattr(B, "_lane_ind", None), fix0, None
        t_c = now(P)
        try:
            _low_count(P, B, rec["share"], limit, set(kept["placed"]), kept["plan"], raw, rec.get("ties", []), stage="level 3")
        finally:
            B._small, B._lane_ind = keep_s, keep_i
            for n, k_ in kinds.items():
                B.balls[n].kind = k_
        ref = getattr(B, "_count_ref", None)
        _say("low-priority batch: that count: %s out (%.0f s)" % (None if ref is None else ref["out"], now(P) - t_c))
    if not more and ref is not None and ref["placed"] == set(kept["placed"]) and ref["high"] == _high_key(B, raw):
        floor = ref["out"]
        fixed.update(low_floor=floor, **({"lanes_only": True} if ind is not None else {}))
    back = (floor is not None and ind is not None and P.solve.get("lanes_back") == "count" and ref.get("strict")
            and _count_holds(P, B, raw, rec, kept, limit, fixed, ref, ind))
    _say("low-priority batch: %s" % ("lanes_back (the count's assignment, %d out)" % floor if back else
                                     "batch 1 with the count's %d held (%s)" % (floor, "lanes only" if ind is not None else "count")
                                     if floor is not None else "batch %s (no count to hold%s)" % (
                                         "2" if more else "1", "" if ref is None else ": other high-priority result or parts")))
    try:
        if back:                                             # issue 252: the count's own assignment, no solve here
            raw2, info = None, {"status": 1, "message": "count first", "seconds": 0.0, "vars": 0, "cons": 0}
        else:
            raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
        took = None
        if (not back and floor is not None and raw2 is None and info.get("status") == 2 and P.solve.get("plane_move") == "all"
                and getattr(B, "_plane_moved", None) is not None and not getattr(B, "_plane_full", False)):
            _say("low-priority level: the count's %d out not possible with its moved plane vias (%d): every plane via "
                 "free" % (floor, len(B._plane_moved)))          # (the narrow set, not the model: the full set first)
            B._plane_full = True
            move = _plane_move(P, B, raw, move, level3=True)
            fixed["move"] = set(move)
            raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
        if floor is not None and raw2 is None:
            fixed.pop("low_floor"), fixed.pop("lanes_only", None)
            if not back and info.get("status") == 2:         # proven: batch 1's model cannot have the count's number
                _say("low-priority level: batch 1 cannot get the count's %d out (infeasible); the count's model differs: "
                     "no unit rows (pre), no coupled units, every best-effort lane released; solved without the floor" % floor)
                raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
                took = "infeasible"
            elif not back and not (ref.get("strict") and sorted(map(sorted, ref.get("coupled") or [])) == sorted(map(sorted, fixed.get("coupled") or []))):
                _say("low-priority level: batch 1 found nothing with the count's %d held in %.0f s; the count's own "
                     "assignment is not taken (%s): solved without the floor" % (
                         floor, limit, "not a strict count" if not ref.get("strict") else "the count had other coupled units"))
                raw2, info = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
                took = "no floor"
            else:                                            # at its limit with nothing: the count's own assignment
                raw2 = dict(raw)
                raw2.update({n: dict(r_) for n, r_ in ref["raw"].items() if r_})
                info = dict(info, status=0, taken="count", **({"lanes_state": {gid: "released" for gid in ind[0]}} if ind else {}))
                for n_, s_ in sorted(ref["move"].items()):  # (the vias the count moved; the rest stay)
                    if tuple((ref["raw"].get(n_) or {}).get("site") or ()) != tuple((raw.get(n_) or {}).get("site") or ()):
                        move.setdefault(n_, s_)
                fixed["move"] = set(move)
                _say("low-priority level: %s: the count's own assignment taken (%d out, every best-effort lane released)" % (
                    "count first, the lanes put back after it" if back else
                    "batch 1 found nothing with the count's number held in %.0f s" % limit, floor))
                took = "count"
                info["back"] = bool(back)
        if raw2 is None and "low_floor" not in fixed:        # issue 299 (with the floor held it may be the floor)
            raw2, info = _second((raw2, info), lambda: assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"],
                                                              fixed, presolve=False), "level 3's model")
            if raw2 is None:
                _handed(B, None, info, "level 3's model")
        high = sum(1 for n, b in B.balls.items() if b.kind in data.MOVERS and b.kind != "low"
                   and (raw.get(n, {}).get("layer") or (b.kind == "via" and raw.get(n, {}).get("site"))))
        # issue 228 (round 4 follow-up): stopped at the time limit short of its bound (or with nothing): once more with
        # RETRY times the limit, kept when it gets more out or proves the count; either way the product says which
        n_out = lambda r_: sum(1 for n in lows if (r_ or {}).get(n, {}).get("layer"))
        gap_ = lambda r_, i_: None if "bound_out" not in i_ else max(0, min(len(lows), i_["bound_out"] - high) - n_out(r_))
        retry = None
        if floor is not None and raw2 is not None and took not in ("infeasible", "no floor"):     # (the floor holds: its number is in)
            info["floor"] = {"out": floor, "taken": took or "batch"}
        elif info["status"] != 0 and (raw2 is None or gap_(raw2, info) is None or gap_(raw2, info) > 0):
            raw3, info3 = assign(P, B, rec["share"], set(kept["placed"]), RETRY * limit, True, kept["plan"], fixed)
            retry = {"limit": round(RETRY * limit, 1), "first": {"out": n_out(raw2), "gap": gap_(raw2, info), "status": info["status"]},
                     "out": n_out(raw3), "gap": gap_(raw3, info3), "status": info3["status"], "seconds": info3["seconds"]}
            _say("low-priority level: stopped at %.0f s (%d out, gap %s), once more with %.0f s: %d out, %s" % (
                limit, retry["first"]["out"], retry["first"]["gap"], RETRY * limit, retry["out"],
                "optimal" if info3["status"] == 0 else "gap %s" % retry["gap"]))
            if raw3 is not None and (raw2 is None or n_out(raw3) > n_out(raw2) or (info3["status"] == 0 and n_out(raw3) >= n_out(raw2))):
                raw2, info = raw3, info3
        want_ = getattr(B, "_plane_count_out", None)          # issue 252: the narrow set short of the count's number: the
        if (P.solve.get("plane_move") == "all" and want_ is not None and getattr(B, "_plane_moved", None) is not None
                and not getattr(B, "_plane_full", False) and (raw2 is None or n_out(raw2) < want_)):    # full set
            _say("low-priority level: %s out with the back-off count's moved plane vias (%d), the count had %d: every "
                 "plane via free" % (None if raw2 is None else n_out(raw2), len(B._plane_moved), want_))
            B._plane_full = True
            move = _plane_move(P, B, raw, move, level3=True)
            fixed["move"] = set(move)
            raw4, info4 = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed)
            if raw4 is not None and (raw2 is None or n_out(raw4) >= n_out(raw2)):
                raw2, info = raw4, info4
    finally:
        if ind is not None:
            B._small, B._lane_ind = fix0, None
    lane_rec = None
    if ind is not None and raw2 is not None:             # issue 251: the count's choice applied to B._small
        raw2, lane_rec = _lanes_choose_low(P, B, ind[0], ind[1], rec, kept, limit, fixed, raw2, info)
    ctx = dict(raw=raw, rec=rec, kept=kept, limit=limit, lows=lows, fixed=fixed, move=move, starved=starved, raw2=raw2,
               info=info, retry=retry, high=high, lane_rec=lane_rec)
    return _low_tail(P, B, **ctx) if finish else (None, ctx)     # (issue 251: finish = False: the count only, for _low_level)


def _low_tail(P, B, raw, rec, kept, limit, lows, fixed, move, starved, raw2, info, retry, high, lane_rec):
    """low_batch after its count (raw2, info): the record, then the solve with the costs (least), the ties, the
    corridors' room (issue 251: split off, so that _low_level runs it once, after the lanes' restore pass)."""
    out = dict(raw)
    got = 0
    if raw2 is not None:
        for n in lows:
            if n in raw2 and raw2[n]["layer"]:
                out[n] = raw2[n]
                got += 1
        for n in sorted(move):                               # issue 211 round 4: where the moved vias went
            if n in raw2:
                out[n] = dict(raw[n], site=raw2[n]["site"])
    # issue 252: the bound only from the count question itself. batch 1's dual bound mixes the balls with the lanes'
    # and the via need's gains (and the via need's gain taken off for every such ball), so floor(bound / W) could read
    # below a count with more out (J2: "bound 252, proven" at the time limit, while the count proved 253): an optimal
    # batch proves its own number; else the last proven count on this high-priority result (its lanes released, its
    # move set the widest: no batch gets more out); else none
    ref = getattr(B, "_count_ref", None)
    bound = None
    if ref is not None and ref.get("strict") and ref["placed"] == set(kept["placed"]) and ref["high"] == _high_key(B, raw):
        bound = max(got, ref["out"])
    elif info.get("status") == 0 and not info.get("floor"):
        bound = got
    res = {"of": len(lows), "out": got, "bound": bound, "status": info["status"], "message": info["message"],
           "seconds": info["seconds"], "vars": info["vars"], "cons": info["cons"]}
    if retry is not None:                                    # issue 228 (round 4 follow-up)
        res["retry"] = retry
    if lane_rec is not None:                                 # issue 251
        res["lanes"] = {k: lane_rec[k] for k in ("count", "solve", "taken", "changes", "kept_mm") if k in lane_rec}
    if move or starved:                                      # issue 211 round 4
        res["room"] = {"move": {n: move[n] for n in sorted(move, key=lanes._key)}, "by_via": sorted(starved, key=lanes._key)}
    gain = P.cost["tie_gain"] > 0                            # issue 169: the ties are this level's too
    if gain:
        res["ties"] = info.get("ties", rec.get("ties", []))
    if P.cost["layer"] is not None or P.cost["ring"] is not None or gain:
        # issue 167: the count proven, the same number again with the fewest low-priority vias, then the fewest on the
        # layers [cost] layer weighs; at the time limit the counted assignment stays (and says so)
        tally = lambda r: {"vias": sum(1 for n in lows if r.get(n, {}).get("layer") and r[n].get("site")),
                           "layers": dict(sorted(collections.Counter(r[n]["layer"] for n in lows if r.get(n, {}).get("layer")).items())),
                           **({"rings": {str(k): v for k, v in sorted(collections.Counter(
                               B.ring(B.balls[n].c, B.balls[n].r) for n in lows if r.get(n, {}).get("layer") and r[n].get("site")).items())}}
                              if P.cost["ring"] is not None else {})}
        least = {"before": tally(out), "kept": "count"}
        after = P.solve["small_first"] in ("after_count", "guided")     # issue 188 (C): the layers' solve at the time limit too
        out0 = dict(out)                                     # (the count solution, for the objective's gain)
        largs = dict({"count": got, "layer": P.cost["layer"] or {}, "ring": P.cost["ring"]},
                     **({"dear_pad": sorted(starved)} if starved else {}))
        if raw2 is not None and (info["status"] == 0 or after):
            raw3, info3 = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed, least=largs)
            least.update(status="optimal" if info3["status"] == 0 else "time limit" if info3["status"] == 1 else info3["message"],
                         seconds=info3["seconds"])
            n3 = sum(1 for n in lows if n in (raw3 or {}))
            gapped = (info3["status"] == 0 and P.solve.get("least_gap") and "bound" in info3 and "objective" in info3
                      and (-info3["objective"]) - (-info3["bound"]) > 0.5)     # issue 241: stopped within least_gap, not proven
            take = raw3 is not None and (info3["status"] == 0 or after) and n3 >= got and not gapped
            if not take and raw3 is not None and info3["status"] in (0, 1):    # issue 241: the solution at the limit
                ok_, why_, chk = _least_check(P, B, rec, kept, fixed, raw3, lows, n3, limit)    # (or within the gap), once
                least["check"] = chk                                                         # the count's rules hold
                if gapped:
                    least["status"] = "within gap"
                if n3 < got:
                    least["discarded"] = "fewer low-priority balls out (%d < %d)" % (n3, got)
                elif ok_:
                    take = True
                    least["status"] += ", used"
                else:
                    least["discarded"] = why_
            if raw3 is None and info3["status"] == 1:          # issue 241: nothing found in its time: neighbourhoods of the
                raw3, nb = _least_windows(P, B, rec, kept, fixed, out0, raw2, move, lows, got, largs, limit)    # count solution
                least["windows"] = nb
                if raw3 is not None:
                    take, n3 = True, sum(1 for n in lows if n in raw3)
                    least["status"] = "time limit, windows from the count solution used"
                else:
                    least["discarded"] = "no solution in its time; no window improved on the count solution"
            if take:
                for n in lows:
                    if n in raw3:
                        out[n] = raw3[n]
                    else:
                        out.pop(n, None)
                least["kept"] = "least"
                if move:                                     # issue 211 round 4: the moved vias as this solve left them,
                    fixed = dict(fixed, balls=dict(fixed["balls"]), move=set())      # held in the ties' solve
                    for n in sorted(move):
                        if n in raw3:
                            out[n] = dict(raw[n], site=raw3[n]["site"])
                        fixed["balls"][n] = out[n]
                if gain:                                     # issue 169: then the ties those low-priority balls leave
                    raw4, info4 = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fixed,
                                         least={"count": got, "layer": P.cost["layer"] or {}, "ring": P.cost["ring"], "fix": raw3})
                    least["ties_status"] = "optimal" if info4["status"] == 0 else "time limit" if info4["status"] == 1 else info4["message"]
                    least["ties_seconds"] = info4["seconds"]
                    if raw4 is not None:
                        res["ties"] = info4.get("ties", res["ties"])
            least["objective"] = {"count": round(_least_value(B, out0, largs, lows), 3),     # issue 241: the objective, the
                                  "kept": round(_least_value(B, out, largs, lows), 3),       # count solution's and this one's
                                  "solver": None if "objective" not in info3 else round(-info3["objective"], 3),
                                  "bound": None if "bound" not in info3 else round(-info3["bound"], 3)}
            least["objective"]["gain"] = round(least["objective"]["count"] - least["objective"]["kept"], 3)
        else:
            least["status"] = "count not proven"
        least["after"] = tally(out)
        res["least"] = least
        B.__dict__.setdefault("_least_log", []).append(         # issue 241: every cost solve of this BGA
            {k: least[k] for k in ("status", "kept", "seconds", "discarded", "objective", "check", "windows") if k in least})
    if move:                                                 # where each moved via ended
        res["room"]["at"] = {n: [list(raw[n]["site"]), list(out[n]["site"])] for n in sorted(move, key=lanes._key)}
    if raw2 is not None:                                     # issue 226: the corridors' room among the low-priority balls
        out, res["corridor"] = _low_corridor(P, B, out, fixed, rec, kept, limit, lows)
    return out, res


ROOM_TIME = 120.0       # issue 226: seconds of the low-priority room solve at most
LEAST_CHECK = 120.0     # issue 241: seconds of the check of a cost solution taken at its time limit at most
LEAST_WINDOWS = 2       # issue 241: the field cut into LEAST_WINDOWS x LEAST_WINDOWS squares for the neighbourhood solves
LEAST_WIN_MIN = 60.0    # ... each one at least this many seconds of what is left of the budget (the budget: the solve's limit)


def _least_windows(P, B, rec, kept, fixed, out0, raw2, move, lows, got, largs, limit):
    """Issue 241: the cost solve found nothing in its time although the count solution of the same call is a point of its
    model (HiGHS through scipy takes no starting point). From that solution, square by square of the field: the cost
    solve again (the same rows, the same objective) with every low-priority ball outside the square pinned where the
    current solution has it (left where it is left) and each moved plane via outside it at its current site; kept when its
    objective (_least_value) is lower. Each solution is a solution of the whole model (only pins added), so the last one
    kept needs no check. Within `limit` seconds in all. -> (raw in the cost solve's form or None when nothing improved,
    record: per square its balls, status, seconds, value before / after, kept)."""
    cur = {n: (out0.get(n) if (out0.get(n) or {}).get("layer") else None) for n in lows}
    msite = {n: (raw2 or {}).get(n, {}).get("site") or out0[n]["site"] for n in sorted(move)}
    val = _least_value(B, {n: r for n, r in cur.items() if r}, largs, lows)
    t_end = now(P) + float(limit)                           # (issue 245: nominal seconds with [solve] limit = "nodes")
    cs = sorted({b.c for b in B.balls.values()})
    rs = sorted({b.r for b in B.balls.values()})
    cut = lambda vals, k: vals[min(len(vals) - 1, len(vals) * k // LEAST_WINDOWS)]
    wins = [(i, j) for j in range(LEAST_WINDOWS) for i in range(LEAST_WINDOWS)]
    inside = lambda n, i, j: (cut(cs, i) <= B.balls[n].c < (cut(cs, i + 1) if i + 1 < LEAST_WINDOWS else INF)
                              and cut(rs, j) <= B.balls[n].r < (cut(rs, j + 1) if j + 1 < LEAST_WINDOWS else INF))
    recs, improved = [], False
    for k, (i, j) in enumerate(wins):
        left = t_end - now(P)
        if left < 5.0:
            _trace("clock least windows: %.1f s left of %.0f at square %d" % (left, limit, k))
            break
        free = {n for n in lows if inside(n, i, j)}
        if not free:
            continue
        balls = dict(fixed["balls"])
        for n in lows:
            if n not in free:
                balls[n] = cur[n]
        mv = {n for n in msite if inside(n, i, j)}
        for n in msite:
            if n not in mv:
                balls[n] = dict(balls.get(n) or {}, site=msite[n])
        r, inf_ = assign(P, B, rec["share"], set(kept["placed"]), max(min(LEAST_WIN_MIN, left), left / (len(wins) - k)), True, kept["plan"],
                         dict(fixed, balls=balls, move=mv), least=largs, step="square")
        rec_ = {"window": [i, j], "balls": len(free), "status": inf_["status"], "seconds": inf_["seconds"], "before": round(val, 3)}
        if r is not None and sum(1 for n in lows if (r.get(n) or {}).get("layer")) >= got:
            new = {n: (r.get(n) if n in free else cur[n]) for n in lows}
            v2 = _least_value(B, {n: x for n, x in new.items() if x}, largs, lows)
            rec_["after"] = round(v2, 3)
            if v2 < val - 1e-9:
                cur, val, improved = new, v2, True
                for n in mv:
                    if n in r:
                        msite[n] = r[n]["site"]
                rec_["kept"] = True
        recs.append(rec_)
    if not improved:
        return None, recs
    raw3 = {n: x for n, x in cur.items() if x}
    for n, s in msite.items():
        raw3[n] = {"site": list(s), "layer": None}
    return raw3, recs


def _least_value(B, r, least, lows):
    """Issue 241: the low-priority cost solve's objective (assign's `least` branch) of an assignment r: per low-priority ball
    out by a via VW x its ring's weight + its layer's [cost] layer, on the pad layer that layer's cost (a `dear_pad`
    ball: dearer than any via), plus one per class pair whose vias are not in line (pair_line; the high-priority pairs
    too, as the model has them: the same in both solutions)."""
    lay, rings = least["layer"], [float(x) for x in (least.get("ring") or [])]
    per = max(list(lay.values()) + [0.0])
    VW = 1.0 + per * sum(1 for b in B.balls.values() if b.kind == "low")
    dear = set(least.get("dear_pad") or ())
    v = 0.0
    for n in lows:
        x = (r or {}).get(n) or {}
        if not x.get("layer"):
            continue
        if x.get("site") is None:
            v += VW * max([1.0] + rings) + per + 1.0 if n in dear else lay.get(x["layer"], 0.0)
        else:
            k = B.ring(B.balls[n].c, B.balls[n].r)
            v += VW * (rings[k - 1] if k <= len(rings) else 1.0) + lay.get(x["layer"], 0.0)
    for p, q in B.pairs if getattr(B, "pair_cls", None) else ():
        if p not in B.pair_cls:
            continue
        xp, xq = (r or {}).get(p) or {}, (r or {}).get(q) or {}
        if xp.get("site") is None or not xp.get("layer"):
            continue
        sp = tuple(xp["site"])
        good = [s_ for s_ in data.pair_adjacent(B, sp) if data.pair_line_ok(B, p, q, sp, s_)]
        if not (xq.get("site") is not None and xq.get("layer") == xp["layer"] and tuple(xq["site"]) in good):
            v += 1.0
    return v


def _least_check(P, B, rec, kept, fixed, raw3, lows, n3, limit):
    """Issue 241: a cost solution found at the time limit holds the count solution's rules: the low-priority count solved
    again with every low-priority ball pinned where raw3 has it (left where raw3 leaves it) and every moved plane via at
    raw3's site has a solution with the same number out. -> (ok, why not, record)."""
    balls = dict(fixed["balls"])
    for n in lows:
        balls[n] = raw3.get(n)
    for n in sorted(fixed.get("move") or ()):
        if n in raw3:
            balls[n] = dict(balls.get(n) or {}, site=raw3[n]["site"])
    r, i = assign(P, B, rec["share"], set(kept["placed"]), min(limit, LEAST_CHECK), True, kept["plan"],
                  dict(fixed, balls=balls, move=set()), step="check")
    n_ = sum(1 for n in lows if (r or {}).get(n, {}).get("layer"))
    chk = {"status": i["status"], "seconds": i["seconds"], "out": n_ if r is not None else None}
    if r is None:
        return False, "the check found no solution with it pinned (%s, %s s)" % (i["message"], i["seconds"]), chk
    if n_ != n3:
        return False, "the check with it pinned has %d out, not %d" % (n_, n3), chk
    return True, None, chk


def _low_corridor(P, B, out, fixed, rec, kept, limit, lows):
    """Issue 226: after the low-priority count (and its least solve), the low-priority balls that may take a via site of a
    corridor (its flank rows or its line) are solved again with every other ball as it stands, the count of all of them
    weighing far above the corridors' room (model._corridor_cost); kept only when no fewer low-priority balls get out and the
    room is no less. Without corridors or [cost] corridor: nothing. -> (out, record or None)."""
    if not (P.cost.get("corridor") and getattr(B, "corridor_sites", False) and getattr(B, "corridors", None)):
        return out, None
    zone = set()
    for k in B.corridors:
        zone |= set(k["flank"][0]) | set(k["flank"][1]) | set(k["centres"]) | set(k["mids"])
    free = sorted((n for n in lows if zone & {tuple(s) for s in B.balls[n].sites}), key=lanes._key)
    if not free:
        return out, None
    balls = dict(fixed["balls"])
    for n, b in B.balls.items():
        if n in free:
            continue
        if b.kind == "low" or n in (fixed.get("move") or ()):
            balls[n] = out.get(n)
    is_out = lambda r: sum(1 for n in lows if (r.get(n) or {}).get("layer"))
    room = lambda r: data.corridor_record(B, {tuple(v["site"]): 1 for v in r.values() if v and v.get("site")})[1]["room"]
    before, n0 = room(out), is_out(out)
    raw5, info5 = assign(P, B, rec["share"], set(kept["placed"]), min(limit, ROOM_TIME), True, kept["plan"],
                         dict(fixed, balls=balls, move=set(), room=True))
    got = dict(out)
    if raw5 is not None:
        for n in free:
            if n in raw5 and raw5[n]["layer"]:
                got[n] = raw5[n]
            else:
                got.pop(n, None)
    after, n1 = room(got), is_out(got)
    keep_ = raw5 is not None and n1 >= n0 and after >= before
    rec_ = {"free": len(free), "status": info5["status"], "seconds": info5["seconds"], "out": [n0, n1],
            "room": [before, after], "kept": keep_}
    return (got if keep_ else out), rec_


def _pair_room(B, raw):
    """Issue 222: the first level decides the high-priority balls with the low-priority balls as pads, and a ground or supply via on a
    corner of a low-priority pair's ball can take the one node where the pair's two tracks meet (the fixture: K6's ground via
    at the corner between J6 and K5; as two single tracks both still get out, as a unit not). Such [[plane]] / plane
    balls may move in the low-priority level to another site of their own (as _low_room's). -> {ball: its site}."""
    out = {}
    held = {}
    for n, r in raw.items():
        if r and r.get("site") is not None and n in B.balls and B.balls[n].kind == "plane":
            held.setdefault(tuple(r["site"]), n)
    for p, q in B.pairs:
        if p not in B.pair_cls or B.balls[p].kind != "low":       # (round 2: `late` low-priority pairs too)
            continue
        for n in (p, q):
            for s in B.balls[n].corners():
                if tuple(s) in held:
                    out.setdefault(held[tuple(s)], list(s))
    return out


def _need_room(B, raw):
    """Issue 228: a low-priority ball that must leave by a via (B._via_need) and whose corners hold the high-priority level's plane
    vias (RK3568: M24's two sites, one of them L24's ground via): those [[plane]] / plane balls may move to another site
    of their own in the low-priority counts and level, as _pair_room's. -> {ball: its site}."""
    need = [n for n in (getattr(B, "_via_need", None) or ()) if n in set(getattr(B, "_lows", ()) or ())
            or B.balls[n].kind == "low"]
    if not need:
        return {}
    held = {}
    for n, r in raw.items():
        if r and r.get("site") is not None and n in B.balls and B.balls[n].kind == "plane":
            held.setdefault(tuple(r["site"]), n)
    out = {}
    for n in need:
        for s_ in B.balls[n].corners():
            if tuple(s_) in held:
                out.setdefault(held[tuple(s_)], list(s_))
    return out


def _plane_move(P, B, raw, move, level3=False):
    """Issue 252, [solve] plane_move = "all": in the low-priority counts (the back-off's _low_count and the low-priority
    level's batches) every plane ball with a via may move it (to another of its sites, the parts' vias held by
    _fix_caps), not only those at a low-priority ball's or pair's corners: the back-off takes a part away only for a ball
    that stays in with that freedom, and level 3 has the same. -> move (a dict, extended; unchanged without the key)."""
    if P.solve.get("plane_move") != "all":
        return move
    move = dict(move)
    narrow = getattr(B, "_plane_moved", None)                # issue 252: level 3 first with the vias the back-off's last
    if level3 and narrow is None and PLANE_NEED_LIST:        # issue 263 (way a): no back-off list, no plane via moved
        return move
    if level3 and narrow is not None and not getattr(B, "_plane_full", False):    # count moved (low_batch falls back)
        for n in sorted(narrow):
            r = raw.get(n) or {}
            if r.get("site") is not None:
                move.setdefault(n, list(r["site"]))
        return move
    for n, b in sorted(B.balls.items()):
        r = raw.get(n) or {}
        if b.kind == "plane" and r.get("site") is not None:
            move.setdefault(n, list(r["site"]) if isinstance(move, dict) else tuple(r["site"]))
    return move


def _low_more(P, B, raw_high, raw, level2):
    """Issue 211 round 4, small_first = "lanes" only: the low-priority balls the low-priority level left; the [[plane]] /
    plane balls whose first-level via stands on a corner of one of them (and that it could not move yet) may move in a
    second try (r4_c: AB11's ground via at [10, 21], AA11 then without a way; in r3_a the same via stood at [10, 22]).
    -> sorted balls (none: no second try)."""
    fx = getattr(B, "_small", None)
    if P.solve["small_first"] != "lanes" or not fx or fx.get("free") is None or level2["out"] >= level2["of"]:
        return []
    at = {}
    for n, r in raw_high.items():
        if r and r.get("site") is not None and n in B.balls and B.balls[n].kind == "plane":
            at.setdefault(tuple(r["site"]), n)
    done = set(((level2.get("room") or {}).get("move") or {}))
    left = [n for n, b in B.balls.items() if b.kind == "low" and not (raw.get(n) or {}).get("layer")]
    out = {at[tuple(s)] for p in left for s in B.balls[p].corners() if tuple(s) in at} - done
    return sorted(out, key=lanes._key)


def _low_room(P, B, raw, lows):
    """Issue 211 round 4, small_first = "lanes" only (else nothing): the first level decides the high-priority balls with the
    low-priority balls as pads, and a ground or supply via that could stand at either of two sites at the same cost may take a
    low-priority ball's last way (RK3568, run r3_a: A1's via at [1, 1] instead of its outward site, B2 then left; Y23's at
    [22, 20] while the lanes keep Y22's two northern sites free, Y22 then 14.6 mm on L1). Which [[plane]] / plane balls
    the low-priority level may move to another site of their own (the rest of the first level held as before):
      - a ring-1 ball whose via stands on a corner of a low-priority ball of ring 1 or 2 inside the field (the official boards:
        ring 1's ground takes the outward site or none, 1 of 38 an inner corner);
      - a ball whose via stands on a site of a low-priority ball that needs a via (lanes.needs_via) and has none of its sites
        left (each holds another via or is kept free by the lanes).
    A low-priority ball that needs a via and has a site the lanes keep free among its own (`by_via`) has its leaving on the
    pad layer counted dearer than any via in the layers' solve: the freed row is a lane's room, not a way on L1 from
    the seventh ring (r4_a: Y22 7 steps on L1 along row W / Y).
    -> ({ball: its site in the first level}, {low-priority balls by a via})."""
    fx = getattr(B, "_small", None)
    if P.solve["small_first"] != "lanes" or not fx or fx.get("free") is None:
        return {}, set()
    freed = {tuple(s) for s in fx["free"]}
    held = {}
    for n, r in raw.items():
        if r and r.get("site") is not None:
            held.setdefault(tuple(r["site"]), n)
    for s, net in (getattr(B, "cap_fix", None) or {}).get("must", ()):
        held.setdefault(tuple(s), "%s (part)" % net)
    plane = lambda n: n in B.balls and B.balls[n].kind == "plane"
    move, starved = {}, set()
    for p in sorted(lows, key=lanes._key):
        b = B.balls[p]
        ring = B.ring(b.c, b.r)
        if ring <= 2:
            for s in b.corners():
                n = held.get(tuple(s))
                if plane(n) and B.ring(B.balls[n].c, B.balls[n].r) == 1 and len(s) == 2 and not B.is_edge(s):
                    move.setdefault(n, list(s))
        elif lanes.needs_via(B, b) and b.sites and any(tuple(s) in freed for s in b.sites):
            starved.add(p)                                   # beside a lane: by a via, not over the freed row on L1
            if all(tuple(s) in freed or tuple(s) in held for s in b.sites):
                for n in [held[tuple(s)] for s in b.sites if plane(held.get(tuple(s)))]:
                    move.setdefault(n, list(raw[n]["site"]))
    return move, starved


def want_free(B, fx, vias):
    """Issue 188 "guided": the via sites the small supplies' class-width tracks of fx (small_fix) want free: each strip of
    a path past its thin start whose sides would hold more vias than its width leaves room for (data.max_vias) wants its
    empty sides free (vias: the sites that held a via in that solve; the supply's own via never counts)."""
    F = {}
    for n, r in fx["balls"].items():
        if not r.get("nodes") or r["thin"] is None:
            continue
        f_ = SMALL_F_MUST if B.balls[n].must else 1.0        # third round: a must track's sites first
        nd = [tuple(q) for q in r["nodes"]]
        own = tuple(r["site"]) if r.get("site") else None
        for p_, q_ in zip(nd[r["thin"]:], nd[r["thin"] + 1:]):
            fl, width = B.flank(r["layer"], min(p_, q_), max(p_, q_))
            m = max_vias(B, B.balls[n].width, width)
            if m >= 2:
                continue
            if m <= 0:
                keep = [k for k in fl if k != own]
            elif sum(1 for k in fl if k in vias or k == own) == 1:   # one side taken: the other one must stay free
                keep = [k for k in fl if k not in vias and k != own]
            else:
                keep = []
            for k in keep:
                F[k] = max(F.get(k, 0.0), f_)
    return F


LANE_ROUNDS = 6               # issue 211: counts with groups released before the plan is dropped
LANE_NEAR = 4            # ... a best-effort group this near the lost ball is released before a required one


def _lane_holders(B, fix, R, fewer):
    """Issue 211: per [[plane]] net of , the group still planned whose lanes keep most of its balls' via sites
    free (a best-effort group before a must one). -> {group ids}."""
    pick = set()
    for net in sorted(fewer):
        sites = {s for b in B.balls.values() if b.net == net for s in b.sites}
        rank = []
        for g in R["groups"]:
            live = [n for n in g["balls"] if n in fix["balls"]]
            k = len({tuple(s) for ln in g["lanes"] for s in ln["free"]} & sites) if live else 0
            if k:
                rank.append((g["must"], -k, fix["groups"][live[0]]))
        if rank:
            pick.add(min(rank)[2])
    return pick


def _say(text):
    """A progress line of the lanes' steps (stderr; the products do not hold it; issue 301: and the progress file)."""
    print("[lanes %s] %s" % (time.strftime("%H:%M:%S"), text), file=sys.stderr, flush=True)
    progress.say(text)


LANE_REACH = 2           # a lane gives way: its steps within this many lattice steps of the ball run thin
LANE_GIVE = 3            # ... the groups tried per ball (thin first, then released, the nearest first)
LANE_GIVE_TIME = 120.0   # ... seconds of counts in all for the high-priority balls (each ball tried once)
LANE_LOW_ROUNDS = 3    # ... rounds of the low-priority level with lanes giving way
LANE_GIVE_HIGH = 600.0  # issue 249 (lanes = "choose"): nominal seconds of high-priority counts for lanes giving way, one by one
LANE_GIVE_LOW = 900.0  # issue 247 (lanes = "choose"): seconds of low-priority counts in the parts' back-off for lanes giving way


def _lane_groups_near(B, fix, at, reach):
    """The best-effort groups still planned with a lane within `reach` lattice steps of `at`, the nearest first."""
    must_g = {g for m, g in fix["groups"].items() if B.balls[m].must}
    dist = {}
    for m, r in fix["balls"].items():
        g = fix["groups"][m]
        if r.get("nodes") and g not in must_g:
            d = min(max(abs(q[0] - at[0]), abs(q[1] - at[1])) for q in r["nodes"])
            dist[g] = min(d, dist.get(g, 1e9))
    return sorted((g for g in dist if dist[g] <= reach), key=lambda g: (dist[g], g))


def _lanes_give(P, B, lost, test, why, budget=None, key="_lane_gave", at_once=False):
    """Issue 211 (round 2): a high-priority ball lost with the lanes (and the parts) in place: the best-effort lanes near it
    give way before a part does: their steps near the ball thin (the sites beside them free again), then the nearest
    groups released one by one; kept when `test(ball)` has it out again, else undone. -> the balls brought back."""
    fix, R = getattr(B, "_small", None), getattr(B, "_lane_record", None)
    if not fix or R is None or fix.get("free") is None:
        return []
    if P.solve.get("lanes") == "choose" and getattr(B, "_lane_layouts", None):     # issue 249: one by one
        return _lanes_yield(P, B, lost, test, why, budget, key)
    back = []
    st = B.__dict__.setdefault(key, {"tried": set(), "seconds": 0.0})
    for X in lost[:LANE_GIVE]:
        at = (B.balls[X].c, B.balls[X].r)
        near = _lane_groups_near(B, fix, at, LANE_NEAR)
        if not near or X in st["tried"] or st["seconds"] >= (LANE_GIVE_TIME if budget is None else budget):     # each ball
            if near and X not in st["tried"]:                                                                   # once, in time
                _trace("clock lanes give way: %.0f s spent, %s not tried" % (st["seconds"], X))
            continue
        st["tried"].add(X)
        t_x, w_x = now(P), time.time()                       # (issue 245: nominal seconds with [solve] limit = "nodes")
        saved = copy.deepcopy((fix, R))
        ok = bool(sum(lanes.thin_out(fix, R, g, at, LANE_REACH, [X], why) for g in near)) and test(X)
        if not ok and at_once:                               # issue 247: the low-priority count is dear: all of them at once
            for g in near[:LANE_GIVE]:
                lanes.release(fix, R, g, [X], why)
            ok = test(X)
        for g in near[:LANE_GIVE] if not ok and not at_once else ():
            lanes.release(fix, R, g, [X], why)
            if test(X):
                ok = True
                break
        if ok:
            back.append(X)
        else:
            for old, new in zip((fix, R), saved):
                old.clear()
                old.update(new)
        st["seconds"] += now(P) - t_x
        _say("lanes give way for %s: %s, %.0f s" % (X, "back" if ok else "no", time.time() - w_x))
    return back


LANE_TESTS = 6          # issue 249: the low-priority counts at most one lost ball may cost the lanes' giving way
LANE_TESTS_HIGH = 13    # ... the high-priority counts (a few seconds each) at most
LANE_ALTS_TRY = 1       # ... the other layouts of one group tried before it is given up
LANE_PAIRS = 3          # ... the groups (the first by the cheap order) whose pairs are tried


def _lane_order(B, fix, X, near):
    """Issue 249: the best-effort groups near ball X in the order they are tried: a group keeping one of X's via sites
    free (or with its via on one) first, then one whose lattice points pass the points X's sites feed, then the
    nearest."""
    b = B.balls[X]
    R = B._lane_record
    sites = {tuple(s_) for s_ in b.sites}
    feeds = {q for L in B.layers if L != B.pad_layer for s_ in b.sites for q in B.feed(L, s_)}
    score = {}
    for g in near:
        mine = [n for n, k in fix["groups"].items() if k == g]
        nodes = {tuple(q) for n in mine for q in (fix["balls"][n].get("nodes") or ())}
        vias = {tuple(fix["balls"][n]["site"]) for n in mine if fix["balls"][n].get("site")}
        free = set()
        for gr in R["groups"]:
            if set(gr["balls"]) & set(mine):
                for ln in gr["lanes"]:
                    free |= lanes._lane_free(ln)
        d = min([max(abs(q[0] - b.c), abs(q[1] - b.r)) for q in nodes] or [99])
        score[g] = (0 if sites & (vias | free) else 1 if nodes & feeds else 2, d, g)
    return sorted(near, key=lambda g: score[g])


def _lanes_yield(P, B, lost, test, why, budget, key):
    """Issue 249 (lanes = "choose"): a lost ball X with best-effort lanes near it. First every near group released at
    once (and, that not enough, every group within twice the reach): X still not out, lanes are not what holds it and
    nothing more is tried (full run follow-up: four low-priority balls spent six counts each on that answer). Out: each
    group alone in the cheap order (_lane_order): its steps near X thin, then another of its layouts that keeps clear of
    X's sites and points (LANE_ALTS_TRY), then released; none alone: two at a time (the first LANE_PAIRS); none of these:
    the release that brought it out stands (not counted again: the same state, the same answer). At most LANE_TESTS
    counts per ball, within the budget; kept when `test(X)` has it out, else undone. Each ball's trail in the record's
    "yield". -> the balls brought back."""
    fix, R = B._small, B._lane_record
    LL = B._lane_layouts
    back = []
    st = B.__dict__.setdefault(key, {"tried": set(), "seconds": 0.0})
    lim = LANE_GIVE_HIGH if budget is None else budget
    for X in lost[:LANE_GIVE]:
        b = B.balls[X]
        at = (b.c, b.r)
        near = _lane_groups_near(B, fix, at, LANE_NEAR)
        if not near or X in st["tried"] or st["seconds"] >= lim:
            if near and X not in st["tried"]:
                _trace("clock lanes give way: %.0f s spent, %s not tried" % (st["seconds"], X))
            continue
        st["tried"].add(X)
        t_x, w_x = now(P), time.time()
        order = _lane_order(B, fix, X, near)
        trail, n_ = [], [0]
        cap = LANE_TESTS_HIGH if key == "_lane_gave" else LANE_TESTS
        wide = _lane_groups_near(B, fix, at, 2 * LANE_NEAR)
        saved = copy.deepcopy((fix, R))
        lay_saved = {n: list(B.balls[n].layers) for n in B.balls if B.balls[n].small}

        def undo(to):
            for old, new in zip((fix, R), copy.deepcopy(to)):
                old.clear()
                old.update(new)

        def tried(what, gs):
            n_[0] += 1
            ok_ = test(X)
            trail.append({"try": what, "groups": ["+".join(sorted(n for n, k in saved[0]["groups"].items() if k == g)) for g in gs], "back": ok_})
            return ok_
        ok, how = False, None
        # full run follow-up (fix 1): the widest releases first, one count each; X not out with them: lanes do not hold it
        good = None                                          # (the state a release brought X out with, its name)
        for gs, what in [(order, "released all near")] + \
                ([(wide, "released all within %d" % (2 * LANE_NEAR))] if len(wide) > len(order) else []):
            for g in gs:
                lanes.release(fix, R, g, [X], why)
            hit = tried(what, gs)
            if hit:
                good = (copy.deepcopy((fix, R)), {n: list(B.balls[n].layers) for n in lay_saved}, what)
            undo(saved)
            if hit:
                break
        if good is not None and good[2] != "released all near":     # (only the wide one: nothing nearer alone can do)
            order = []
        sites = {tuple(s_) for s_ in b.sites}
        feeds = {q for L in B.layers if L != B.pad_layer for s_ in b.sites for q in B.feed(L, s_)}
        for g in order if good is not None else ():
            if ok or n_[0] >= cap or st["seconds"] + (now(P) - t_x) >= lim:
                break
            snap = copy.deepcopy((fix, R))
            if lanes.thin_out(fix, R, g, at, LANE_REACH, [X], why) and tried("thin", [g]):
                ok, how = True, "thin"
                break
            undo(snap)
            cur = {tuple(sorted(map(tuple, fix["balls"][n].get("nodes") or ()))) for n, k in fix["groups"].items() if k == g}
            others = collections.defaultdict(set)
            for n, k in fix["groups"].items():
                r_ = fix["balls"][n]
                if k != g and r_.get("nodes"):
                    others[r_["layer"]] |= {tuple(q) for q in r_["nodes"]}
            busy = {tuple(r_["site"]) for n, r_ in fix["balls"].items() if fix["groups"].get(n) != g and r_.get("site")}
            alts_ = []
            for a in (LL["best"].get(g) or []):
                if a.get("witness") or any(tuple(sorted(map(tuple, ns))) in cur for ns in a["nodes"].values()):
                    continue
                if set(a["free"]) & sites or {tuple(s_) for s_ in a["sites"].values()} & sites or \
                        any(set(map(tuple, ns)) & feeds for ns in a["nodes"].values()):
                    continue
                if any(set(map(tuple, ns)) & others[L] for L, ns in a["nodes"].items()) or set(a["free"]) & busy \
                        or {tuple(s_) for s_ in a["sites"].values()} & ({tuple(s_) for s_ in fix["free"]} | busy):
                    continue
                alts_.append(a)
            for a in alts_[:LANE_ALTS_TRY]:
                if n_[0] >= cap:
                    break
                lanes.swap_layout(B, LL["groups"], fix, R, g, a, [X], why)
                if tried("another layout", [g]):
                    ok, how = True, "another layout"
                    break
                undo(snap)
            if ok or n_[0] >= cap or len(order) == 1:       # (one group alone: its release is the one counted first)
                break
            lanes.release(fix, R, g, [X], why)
            if tried("released", [g]):
                ok, how = True, "released alone"
                break
            undo(snap)
        if not ok and good is not None and n_[0] < cap:
            for i, g in enumerate(order[:LANE_PAIRS]):
                for h in order[i + 1:LANE_PAIRS]:
                    if ok or n_[0] >= cap or len(order) == 2:     # (two near: both released is the one counted first)
                        break
                    snap = copy.deepcopy((fix, R))
                    lanes.release(fix, R, g, [X], why)
                    lanes.release(fix, R, h, [X], why)
                    if tried("released two", [g, h]):
                        ok, how = True, "released two"
                    else:
                        undo(snap)
        if not ok and good is not None:                      # nothing smaller did: the release counted first stands
            undo(good[0])
            for n, ls in good[1].items():
                B.balls[n].layers = list(ls)
            ok, how = True, good[2]
        if ok:
            back.append(X)
        else:
            undo(saved)
            for n, ls in lay_saved.items():
                B.balls[n].layers = ls
        R.setdefault("yield", []).append({"ball": X, "why": why, "back": ok, "how": how, "counts": n_[0], "trail": trail})
        st["seconds"] += now(P) - t_x
        _say("lanes give way for %s: %s (%s), %d counts, %.0f s" % (X, "back" if ok else "no", how, n_[0], time.time() - w_x))
    return back


def _low_soft(P, B, share, limit, placed, plan, raw_high, ties, raws=None, retry=True, near=None):
    """Issue 249: _low_count for the lanes' own tests (giving way, the refill): an unproven or empty count is an answer
    here (what it found), never a stop, and leaves no "unknown" mark on the product. Issue 299: so is a proven "no
    solution": these ask with other lanes than those the held balls were decided with."""
    keep_u, keep_f = P.solve.get("unknown", "stop"), getattr(B, "_low_unknown", False)
    keep_at = list(getattr(B, "_low_unknown_at", None) or [])
    P.solve["unknown"] = "go"
    try:
        return _low_count(P, B, share, limit, placed, plan, raw_high, ties, raws=raws, retry=retry, soft=True, near=near)
    finally:
        P.solve["unknown"] = keep_u
        B._low_unknown = keep_f
        B._low_unknown_at = keep_at


def _refill_cands(B):
    """Issue 249: the best-effort groups without a lane and their layouts that keep clear of the lanes in place (their
    vias, the sites they keep free, their lattice points). -> ({group id: [layout]}, {"groups", "with_room"})."""
    fix, LL = B._small, B._lane_layouts
    laid = set(fix["groups"].values())
    busy_v = {tuple(r["site"]) for r in fix["balls"].values() if r.get("site")}
    busy_f = {tuple(s_) for s_ in fix["free"]}
    nodes = {L: {tuple(q) for q in ns} for L, ns in fix["nodes"].items()}
    cand = {}
    for gid, alts in sorted(LL["best"].items()):
        if gid in laid:
            continue
        ok = []
        for a in alts:
            if a.get("witness"):                             # (round 2: a witness is no lane)
                continue
            vs = {tuple(s_) for s_ in a["sites"].values()}
            if vs & (busy_v | busy_f) or set(a["free"]) & busy_v or any(set(map(tuple, ns)) & nodes.get(L, set()) for L, ns in a["nodes"].items()):
                continue
            ok.append(a)
        if ok:
            cand[gid] = ok
    return cand, {"groups": len([g for g in LL["best"] if g not in laid]), "with_room": len(cand)}


def _refill3(P, B, raw, rec, kept, limit, ties):
    """Issue 251 (lanes = "choose"): the refill once after the low-priority level (level 3): the groups without a lane
    get their layouts once more (_refill_cands) in the placing model with every part as it stands held and no other part
    (quick = "refill", the lanes' value alone), the most worth first; each kept only when every ball stays where raw
    has it (all of them pinned, the new lane's balls on its via: assign with them fixed has a solution), else undone.
    raw gets the new lanes' balls (site, layer, joins). -> the record."""
    ctx, B._refill_ctx = B._refill_ctx, None
    C, chosen = getattr(B, "cap_cands", None), ctx["chosen"]
    fix, R, LL = B._small, B._lane_record, B._lane_layouts
    t0, v0 = time.time(), now(P)
    cand, out = _refill_cands(B)
    if not cand or C is None:
        return dict(out, laid=[])
    B.cap_fix = cap_fix(C, chosen)
    saved = copy.deepcopy((fix, R))
    lay_saved = {n: list(b.layers) for n, b in B.balls.items() if b.small}
    B._lane_alts = {"alts": {}, "bad": set(), "groups": LL["groups"], "fix": fix, "record": R, "base_fix": copy.deepcopy(fix),
                    "best": cand, "refill": True}
    ban = set(range(len(C.cands))) - set(chosen)
    _, pinfo = place(P, B, rec["share"], ctx["t_cap"], C, ban, keep=(ctx["placed0"], ctx["pinfo0"]), fix=list(chosen), quick="refill")
    B._lane_alts = None
    B._small, B._lane_record = fix, R
    for old, new in zip((fix, R), copy.deepcopy(saved)):
        old.clear()
        old.update(new)
    for n, ls in lay_saved.items():
        B.balls[n].layers = ls
    pick = pinfo.get("refill_pick") or {}
    out.update(chosen=["+".join(LL["groups"][g]["balls"]) for g in sorted(pick)], status=pinfo.get("status"))
    kept_g, tries = [], []
    for gid in sorted(pick, key=lambda g: (-cand[g][pick[g]]["value"], g)):
        snap = copy.deepcopy((fix, R))
        lays = {n: list(b.layers) for n, b in B.balls.items() if b.small}
        lanes.apply_choice(B, LL["groups"], fix, R, {gid: cand[gid]}, {gid: pick[gid]})
        mine = {n for n, k in fix["groups"].items() if k == gid}
        F = {n: raw.get(n) for n, b in B.balls.items() if n not in mine and b.kind in data.MOVERS + ("plane",)}
        r2, i2 = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"],
                        {"balls": F, "ties": ties or [], "coupled": rec["assign"].get("coupled", [])})
        fits = r2 is not None and all((r2.get(n) or {}).get("layer") or (r2.get(n) or {}).get("site") for n in mine)
        tries.append({"group": "+".join(LL["groups"][gid]["balls"]), "fits": fits, "status": (i2 or {}).get("status")})
        if fits:
            kept_g.append(gid)
            for n in sorted(mine):
                raw[n] = {"site": list(fix["balls"][n]["site"]), "layer": fix["balls"][n]["layer"]}
        else:
            for old, new in zip((fix, R), snap):
                old.clear()
                old.update(new)
            for n, ls in lays.items():
                B.balls[n].layers = ls
    _small_joins(raw, fix)
    out.update(laid=["+".join(LL["groups"][g]["balls"]) for g in kept_g], tries=tries,
               mm=round(sum(cand[g][pick[g]]["wide_mm"] for g in kept_g), 3),
               seconds=round(time.time() - t0, 1), nominal=round(now(P) - v0, 1))
    R.setdefault("refill", []).append(dict(out, after="level 3"))
    _say("refill after level 3: %s" % out)
    return out


def _refill(P, B, share, limit, t_cap, C, chosen, placed, plan, placed0, pinfo0, banned, want, lows, glim, is_out):
    """Issue 249: after the parts' back-off, the best-effort groups without a lane (never taken, or given up) get their
    layouts once more in what is left: the placing model with every part as it stands held (fix) and no other part
    (banned), the lanes in place (B._small as the base), each candidate that keeps clear of them; its lanes' value alone
    (class parts.lanes.refill, the low-priority balls' sites first). Kept when the high-priority count and the
    low-priority count lose no ball against the same counts before it, else undone. -> the record or None."""
    fix, R, LL = B._small, B._lane_record, B._lane_layouts
    cand, rec = _refill_cands(B)
    if not cand:
        return dict(rec, laid=[])
    B.cap_fix = cap_fix(C, chosen)
    raw0, c0 = assign(P, B, share, set(placed), limit, True, plan)
    if raw0 is None:
        return dict(rec, laid=[], why="no count before")
    hi0 = {n for n in want if is_out(raw0, n)}
    raws = {}
    lo0 = _low_soft(P, B, share, glim, placed, plan, raw0, (c0 or {}).get("ties", []), raws) if lows else set()
    low_raw = {n: r for n, r in (raws.get("raw") or {}).items() if n in set(lows) and r.get("layer")}
    saved = copy.deepcopy((fix, R))
    lay_saved = {n: list(b.layers) for n, b in B.balls.items() if b.small}
    B._lane_alts = {"alts": {}, "bad": set(), "groups": LL["groups"], "fix": fix, "record": R, "base_fix": copy.deepcopy(fix),
                    "best": cand, "refill": True}
    ban = set(range(len(C.cands))) - set(chosen)
    _, pinfo = place(P, B, share, t_cap, C, ban, keep=(placed0, pinfo0), fix=list(chosen), quick="refill")
    B._lane_alts = None
    pick = pinfo.get("refill_pick") or {}
    rec.update(chosen=["+".join(LL["groups"][g]["balls"]) for g in sorted(pick)], status=pinfo.get("status"))
    if not pick:
        return dict(rec, laid=[])
    # each refilled group kept only when everything else still stands as it was: every high-priority ball as raw0 has
    # it and every low-priority ball the low-priority count found where it found it (a count pinned there, deterministic;
    # an unproven count's own answer moves with any change), the most worth first
    for old, new in zip((fix, R), copy.deepcopy(saved)):
        old.clear()
        old.update(new)
    ties0 = (c0 or {}).get("ties", [])
    kept, tries = [], []
    for gid in sorted(pick, key=lambda g: (-cand[g][pick[g]]["value"], g)):
        snap = copy.deepcopy((fix, R))
        lanes.apply_choice(B, LL["groups"], fix, R, {gid: cand[gid]}, {gid: pick[gid]})
        lane_balls = {n for n, k in fix["groups"].items() if k in set(kept) | {gid}}
        fits = _still_fits(P, B, share, limit, placed, plan, raw0, low_raw, ties0, lane_balls, hi0, is_out, want, lows)
        tries.append({"group": "+".join(LL["groups"][gid]["balls"]), "fits": fits})
        if fits:
            kept.append(gid)
        else:
            for old, new in zip((fix, R), snap):
                old.clear()
                old.update(new)
    rec.update(laid=["+".join(LL["groups"][g]["balls"]) for g in kept], tries=tries, high=len(hi0),
               low=None if lo0 is None else len(lo0), kept=bool(kept))
    if not kept:
        for n, ls in lay_saved.items():
            B.balls[n].layers = ls
    else:
        R.setdefault("refill", []).append(dict(rec))
    _say("refill: %s" % rec)
    return rec


def _still_fits(P, B, share, limit, placed, plan, raw0, low_raw, ties, lane_balls, hi0, is_out, want, lows):
    """Issue 249: with the lanes as they stand now (B._small), every ball still out where it was: the signal and
    via-only balls where raw0 has them (but the lanes' balls in lane_balls), the low-priority balls where low_raw (what
    a count found) has them, pinned (deterministic), the ground and supply vias free to move. -> True / False."""
    lows = list(lows or ())
    F = {n: r for n, r in raw0.items() if n not in lane_balls and B.balls[n].kind != "low"}
    F.update(low_raw)                                        # (pinned: rows "out" without them found nothing within the
    move = {n for n, b in B.balls.items() if b.kind == "plane"}     # low-priority count's nodes on the RK3568 copy)
    for n in lows:
        B.balls[n].kind = "low"
    try:
        raw, info = assign(P, B, share, set(placed), limit, True, plan, {"balls": F, "ties": ties or [], "coupled": [], "pre": True,
                                                                          "move": move})
    finally:
        for n in lows:
            B.balls[n].kind = "nc"
    if raw is None:
        return False
    return all(is_out(raw, n) for n in hi0) and all((raw.get(n) or {}).get("layer") for n in low_raw)



def _best_without(P, B, count):
    """Issue 247 (a safety net, K341): the count with the best-effort lanes the placing model took has no solution: they
    are released one by one, the least worth first, until it has one (each named in the record's `released`). ->
    the count's raw and info (raw None when none is left to release)."""
    fix, R = getattr(B, "_small", None), getattr(B, "_lane_record", None)
    raw, info = None, {"status": 2}
    if not fix or R is None:
        return count()
    groups = sorted((g for g in R["groups"] if g.get("choice") is not None and not g.get("released") and g.get("lanes")),
                    key=lambda g: (g.get("value", 0.0), g["balls"]))
    for g in groups:
        gid = fix["groups"].get(g["balls"][0])
        if gid is None:
            continue
        lanes.release(fix, R, gid, [], "the count with it had no solution")
        _say("best-effort lane %s released: the count had no solution" % "+".join(g["balls"]))
        raw, info = count()
        if raw is not None:
            return raw, info
    return raw, info


def _lanes_first(P, B, share, limit, out):
    """Issue 211, [solve] small_first = "lanes": the small supplies' lanes laid by lanes.plan (no solve) before
    anything else, fixed like the small level's (B._small, with "free": the sites no via may take): the placing model
    (and with it the capacitors), the counts and the solve with the costs all take them as given. Checked once against
    the same without lanes: the supply vias placed and the high-priority balls counted with no lane (the base), then with the
    lanes; while that is short of the base (a supply ball without a via, a [[plane]] ball no longer reached, a ball that
    no longer gets out), the group whose lane lies nearest each ball lost is released (its balls are tracks like others
    again) and both run again, LANE_ROUNDS times; still short, or no count at all: the best-effort groups, then every
    group. -> the record, placed, pinfo, (the count's raw, its info)."""
    lows_ = sorted(getattr(B, "_low_names", ()) or ())
    plan_of = lambda pinfo: {"cover": set(pinfo["cover"]), "target": dict(pinfo["vias"])} if "cover" in pinfo else None
    score = lambda placed, pinfo: (len(placed), len(pinfo.get("cover", ())), sum((pinfo.get("vias") or {}).values()))
    placed0, pinfo0 = place(P, B, share, min(limit, 60.0))
    # the back-side parts placed once without lanes: the via sites that placement uses are dear to a lane (it goes round
    # them or passes them thin), a small supply's via where its part's stands
    C, demand, parts0 = getattr(B, "cap_cands", None), {}, None
    if C is not None and P.solve["lanes"] == "all":         # ("must": the few required lanes are laid without it)
        t_d = time.time()
        _, pinfo_d = place(P, B, share, data.cap_time(P, limit), C, set(), keep=(placed0, dict(pinfo0)))
        chosen_d = pinfo_d.get("caps", [])
        demand = {tuple(s_): net for s_, net in sorted(cap_fix(C, chosen_d)["must"], key=str)}
        parts0 = {"placed": len(chosen_d), "sites": len(demand), "seconds": round(time.time() - t_d, 1)}
    demand_c = {}                                            # issue 247, lanes = "choose": the same placement (its count alone)
    if C is not None and P.solve["lanes"] == "choose":       # prices the best-effort layouts' sites in one more search
        t_d = time.time()                                    # (the required lanes are planned as with "must")
        _, pinfo_d = place(P, B, share, data.cap_time(P, limit), C, set(), keep=(placed0, dict(pinfo0)), quick="packed")
        chosen_d = pinfo_d.get("caps", []) if "objective" in pinfo_d else []
        demand_c = {tuple(s_): net for s_, net in sorted(cap_fix(C, chosen_d)["must"], key=str)}
        parts0 = {"placed": len(chosen_d), "sites": len(demand_c), "seconds": round(time.time() - t_d, 1), "for": "choose"}
    _say("parts without lanes: %s" % parts0)
    res = lanes.plan(P, B, lows=lows_, demand=demand)
    _say("planned: %s" % {k: res["record"][k] for k in ("planned", "tracks", "share")})
    fix, R = res["fix"], res["record"]
    B._lane_record = R
    rec = {"status": 0, "message": "lanes", "seconds": R["seconds"], "vars": 0, "cons": 0, "lanes": R,
           "must": sum(1 for b in B.balls.values() if b.small and b.must)}
    if parts0:
        rec["parts"] = parts0
    raw0, c0 = assign(P, B, share, set(placed0), limit, True, plan_of(pinfo0))
    c0["out"] = out(raw0)
    rounds = []
    placed, pinfo, raw1, c1 = placed0, pinfo0, raw0, c0
    for k in range(LANE_ROUNDS + 3):
        if not fix["balls"]:
            B._small = None
            placed, pinfo, raw1, c1 = placed0, pinfo0, raw0, c0
            break
        B._small = fix
        placed, pinfo = place(P, B, share, min(limit, 60.0))
        raw1, c1 = assign(P, B, share, set(placed), limit, True, plan_of(pinfo))
        c1["out"] = out(raw1)
        gets = lambda raw_, n: bool((raw_ or {}).get(n, {}).get("layer") or ((raw_ or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
        short = sorted(set(n for n in (raw0 or {}) if gets(raw0, n) and not gets(raw1, n))      # (a via-only ball: its site)
                       | (set(placed0) - set(placed)) | (set(pinfo0.get("cover", ())) - set(pinfo.get("cover", ()))))
        v0, v1 = pinfo0.get("vias") or {}, pinfo.get("vias") or {}
        fewer = {net: v0[net] - v1.get(net, 0) for net in sorted(v0) if v1.get(net, 0) < v0[net]}
        rounds.append({"out": c1["out"], "supply": list(score(placed, pinfo)), "seconds": round(c1["seconds"] + pinfo["seconds"], 1),
                       "status": c1["status"], "short": short[:12], "vias": fewer, "lanes": len(fix["balls"])})
        if raw1 is not None and c1["out"] >= c0["out"] and all(x >= y for x, y in zip(score(placed, pinfo), score(placed0, pinfo0))):
            break
        groups = sorted(set(fix["groups"].values()))
        at_of = {}                                           # group -> the ball it gives way to
        if raw1 is not None and short and k < LANE_ROUNDS:
            pick = set()
            for n in short:                                  # the lane nearest the ball (its lattice point)
                b = B.balls[n]
                dist = {}
                for m, r in fix["balls"].items():
                    if r.get("nodes"):
                        d = min(max(abs(q[0] - b.c), abs(q[1] - b.r)) for q in r["nodes"])
                        dist[fix["groups"][m]] = min(d, dist.get(fix["groups"][m], 1e9))
                # a best-effort group within LANE_NEAR steps before a required one (the nearest lane may be a must
                # track's while a best-effort one beside it holds the ball just as well)
                must_g = lambda g: any(B.balls[m].must for m, gg in fix["groups"].items() if gg == g)
                if dist:
                    g_ = min(dist, key=lambda g: (must_g(g) and any(not must_g(h) and dist[h] <= LANE_NEAR for h in dist), dist[g], g))
                    pick.add(g_)
                    if not must_g(g_):
                        at_of.setdefault(g_, (b.c, b.r))
            why = "short of the count without lanes (%d < %d, supply %s < %s)" % (c1["out"], c0["out"], list(score(placed, pinfo)),
                                                                                    list(score(placed0, pinfo0)))
        elif raw1 is not None and fewer and k < LANE_ROUNDS and _lane_holders(B, fix, R, fewer):
            pick = _lane_holders(B, fix, R, fewer)           # a [[plane]] net with fewer vias: the group that keeps most
            why = "fewer vias of %s than without lanes" % ", ".join("%s (%d)" % kv for kv in sorted(fewer.items()))   # of its sites free
        else:                                                # nothing to go by: the best-effort groups, then all
            best = [g for g in groups if not any(B.balls[m].must for m, gg in fix["groups"].items() if gg == g)]
            pick, why = set(best or groups), "no count" if raw1 is None else "still short (%d < %d)" % (c1["out"], c0["out"])
        for g in sorted(pick):                               # thin near the ball first (round 2), released when that
            if g in at_of and lanes.thin_out(fix, R, g, at_of[g], LANE_REACH, short[:8], why):      # gave nothing
                continue
            lanes.release(fix, R, g, short[:8], why)
    live = [g for g in R["groups"] if not g.get("released")]
    rec["check"] = {"before": c0["out"], "after": c1["out"], "supply": [list(score(placed0, pinfo0)), list(score(placed, pinfo))],
                    "rounds": rounds, "seconds": round(sum(r["seconds"] for r in rounds) + c0["seconds"] + pinfo0["seconds"], 1),
                    "status": c1["status"], "short": rounds[-1]["short"] if rounds and B._small is not None else []}
    rec.update(kept=len(fix["balls"]) if B._small is not None else 0,
               thin=sum(1 for r in fix["balls"].values() if r.get("nodes") and r["thin"] is None),
               thin_mm=round(sum(ln["thin_mm"] for g in live for ln in g["lanes"]), 3),
               mm=round(sum(ln["mm"] for g in live for ln in g["lanes"]), 3), count=c0["out"])
    B._lane_alts = None
    C_ = getattr(B, "cap_cands", None)
    if B._small is not None and C_ is not None and getattr(C_, "exact", False) and res.get("planner") is not None:
        # issue 229: each group still planned with up to lanes.ALTS layouts; the placing model with the parts picks one
        t_a = time.time()
        alts, bad = lanes.alternatives(res["planner"], R)
        alts = {g: a for g, a in alts.items() if len(a) > 1}
        bad = {p for p in bad if p[0][0] in alts and p[1][0] in alts}
        if alts:
            B._lane_alts = {"alts": alts, "bad": bad, "groups": res["planner"].groups, "fix": fix, "record": R,
                            "base_fix": lanes.base_without(res["planner"], fix, R, sorted(alts))}
        rec["alternatives"] = {"groups": {str(g): len(a) for g, a in sorted(alts.items())}, "incompatible": len(bad),
                               "seconds": round(time.time() - t_a, 1)}
        _say("lane layouts: %s" % rec["alternatives"])
    if P.solve["lanes"] == "choose" and C_ is not None and res.get("planner") is not None:
        # issue 247: the best-effort groups' layouts for the placing model with the parts (none laid yet: each searched
        # on the required lanes alone); the plan stands even when no required lane is left in it (the choice needs it)
        if B._small is None:
            B._small = fix
        others = [lanes.Planner(P, B, lows=lows_, demand=demand_c)] if demand_c else []
        best, crec = lanes.choices(res["planner"], R, P.solve["lane_choices"], others, witnesses=True)
        crec["parts"] = parts0
        if best:
            if B._lane_alts is None:
                B._lane_alts = {"alts": {}, "bad": set(), "groups": res["planner"].groups, "fix": fix, "record": R,
                                "base_fix": lanes.base_without(res["planner"], fix, R, [])}
            B._lane_alts["best"] = best
            B._lane_alts["choose"] = crec
        rec["choose"] = crec
        _say("best-effort layouts: %d groups, %s layouts, %s s" % (len(best), sum(len(v) for v in best.values()), crec["seconds"]))
    return rec, placed, pinfo, (raw1, c1)


def _guided(P, B, share, placed, limit, plan, counted, lows_, out):
    """Issue 188, [solve] small_first = "guided" (third round). The low-priority balls never enter the small level:
    1. the small level alone (the low-priority balls out of it, as small_first = true) only to learn the sites its class-width
       tracks want free (want_free: F), nothing fixed;
    2. the high-priority balls and the low-priority balls counted together (the high-priority balls' count held): N; then, the count held at N,
       the fewest vias of any net at the sites of F (`fmin`);
    3. the small level again with the low-priority balls held where step 2 put them (their via sites and layers pinned:
       `hold`), so that their count holds by construction.
    The low-priority balls are of kind "low" during the call (the caller's). -> raw_s, info_s, the record, the
    low-priority balls' pins (None without a step-3 solution)."""
    steps = {}
    for g in lows_:
        B.balls[g].kind = "nc"
    try:
        raw1, info1 = assign(P, B, share, set(placed), limit, False, plan, small={"count": counted["out"]})
    finally:
        for g in lows_:
            B.balls[g].kind = "low"
    steps["ideal"] = {k: info1[k] for k in ("status", "seconds", "vars")}
    F = {}
    if raw1 is not None:
        fx = small_fix(B, raw1, info1)
        F = want_free(B, fx, {tuple(r["site"]) for r in raw1.values() if r.get("site")})
        steps["ideal"].update(thin=info1["small"]["thin"], thin_mm=info1["small"]["thin_mm"])
    steps["F"] = len(F)
    count_of = lambda r: sum(1 for n, x in (r or {}).items() if x["layer"] or (B.balls[n].kind == "via" and x["site"]))
    raw_t, info_t = assign(P, B, share, set(placed), limit, True, plan, floor={"high": counted["out"]})
    N = count_of(raw_t)
    steps["count"] = {"N": N, "low": sum(1 for g in lows_ if (raw_t or {}).get(g, {}).get("layer")), "status": info_t["status"],
                      "seconds": info_t["seconds"], "bound": info_t.get("bound_out")}
    base = raw_t
    if F and raw_t is not None:
        raw_f, info_f = assign(P, B, share, set(placed), limit, True, plan, floor={"high": counted["out"]}, fmin={"sites": F, "count": N})
        steps["fewest"] = {"status": info_f["status"], "seconds": info_f["seconds"]}
        if raw_f is not None and count_of(raw_f) >= N:
            base = raw_f
    in_f = sorted(n for n, x in (base or {}).items() if x.get("site") and tuple(x["site"]) in F)
    steps["in_F"] = {"before": sum(1 for n, x in (raw_t or {}).items() if x.get("site") and tuple(x["site"]) in F), "after": len(in_f),
                     "balls": in_f}
    if base is None:
        return None, info_t, {"status": info_t["status"], "message": "no count", "seconds": info_t["seconds"], "vars": info_t["vars"],
                              "cons": info_t["cons"], "guided": steps}, None
    pin = {g: base.get(g) for g in lows_}
    # the signal balls held too (the solve with the costs decides them again): only the small supplies and the supply
    # and ground vias move here (with every signal free HiGHS found no solution in 300 s on the RK3568 copy, K208)
    sig = {n: base.get(n) for n, b in B.balls.items() if b.kind in ("signal", "via")}
    raw_s, info_s = assign(P, B, share, set(placed), limit, False, plan, small={"count": counted["out"]}, hold=dict(pin, **sig))
    rec = {k: info_s[k] for k in ("status", "message", "seconds", "vars", "cons")}
    rec["guided"] = steps
    if raw_s is None:
        return None, info_s, rec, None
    B._small = small_fix(B, raw_s, info_s)
    rec.update({k: info_s["small"][k] for k in ("thin", "thin_mm", "mm", "count")}, out=out(raw_s), kept=len(B._small["balls"]),
               lows=sum(1 for g in lows_ if (raw_s.get(g) or {}).get("layer")))
    return raw_s, info_s, rec, pin


def _high(P, B, share_mode, limit, capacity, level1=False):
    """The high-priority balls (the solve as it was before issue 156). level1 (issue 299): no solve with the costs after the
    count, but assign's `lock`, and none without a signal ball. -> raw, the pass used, {"passes", "placed", "plan"}."""
    passes, extra = [], {}

    def one(share):
        B.cap_fix = None
        B._wayout = None                                     # issue 220: set by _caps
        B._small = None                                      # issue 188: set by the small level of this pass
        want = [b.name for b in B.balls.values() if b.kind in data.MOVERS]
        out = lambda r: sum(1 for n in want if (r or {}).get(n, {}).get("layer")
                            or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
        lane_rec = lane_count = None
        if B.small_first and P.solve["small_first"] == "lanes" and not capacity:
            with _round_laid(B) if C is not None else contextlib.nullcontext():      # (issue 299: as the parts' first placing)
                lane_rec, placed, pinfo, lane_count = _lanes_first(P, B, share, limit, out)      # issue 211
        else:
            placed, pinfo = place(P, B, share, min(limit, 60.0))
        plan = None
        if "cover" in pinfo:                                 # [[bga.<ref>.plane]] nets (issue 153)
            plan = {"cover": set(pinfo["cover"]), "target": dict(pinfo["vias"])}
        raw_c = counted = None
        caprec = None
        if C is not None:                                    # issue 76: the capacitors with the supply vias, then back
            placed, pinfo, plan, raw_c, counted, caprec = _caps(P, B, share, limit, C, placed, pinfo, plan, want)
        if caprec is not None:
            if capacity:
                raw_c = counted = None
            else:
                counted["out"] = out(raw_c)
        elif not capacity:
            # count first: how many balls get out at all. The objective with the costs is much harder to solve and may
            # stop at its time limit a ball short (docs/tools.md K63); then the counting solve's assignment is kept
            raw_c, counted = lane_count if lane_count is not None else assign(P, B, share, set(placed), limit, True, plan)
            what = "level %s's count" % ("1" if data.CLS_PREFIX[0] else "2")     # issue 299
            raw_c, counted = _second((raw_c, counted), lambda: assign(P, B, share, set(placed), limit, True, plan, presolve=False), what)
            if raw_c is None:
                _handed(B, None, counted, what)
            counted["out"] = out(raw_c)
        small_rec = raw_s = info_s = None
        lows_ = sorted(getattr(B, "_low_names", ()) or ())
        mode_ = P.solve["small_first"]
        after = mode_ in ("after_count", "guided") and bool(lows_) and counted is not None
        total, pin_ = None, None
        if after:                                            # issue 188 (A): the low-priority balls take part from here on
            for g in lows_:
                B.balls[g].kind = "low"
        try:
            if after and mode_ == "guided":                  # issue 188, third round
                raw_s, info_s, small_rec, pin_ = _guided(P, B, share, placed, limit, plan, counted, lows_, out)
            if after and mode_ != "guided":
                # issue 188 (A): the count of the high-priority balls and the low-priority balls together, nothing fixed (the high-priority
                # balls' own count held): the small level keeps it
                raw_t, info_t = assign(P, B, share, set(placed), limit, True, plan, floor={"high": counted["out"]})
                n_t = sum(1 for n, r in (raw_t or {}).items() if r["layer"] or (B.balls[n].kind == "via" and r["site"]))
                total = {"count": n_t, "low": sum(1 for g in lows_ if (raw_t or {}).get(g, {}).get("layer")),
                         "status": info_t["status"], "seconds": info_t["seconds"], "bound": info_t.get("bound_out")}
            if mode_ == "lanes":                             # issue 211: laid before everything (_lanes_first)
                small_rec = lane_rec
            if B.small_first and counted is not None and not (after and mode_ == "guided") and mode_ != "lanes":
                # issue 188: the small supplies' level: after the count, before the costs; what it decides stays (B._small)
                raw_s, info_s = assign(P, B, share, set(placed), limit, False, plan,
                                       small={"count": counted["out"], "total": total["count"] if total else None})
                small_rec = {k: info_s[k] for k in ("status", "message", "seconds", "vars", "cons")}
                if total:
                    small_rec["total"] = total
                if raw_s is not None:
                    B._small = small_fix(B, raw_s, info_s)
                    small_rec.update({k: info_s["small"][k] for k in ("thin", "thin_mm", "mm", "count")}, out=out(raw_s),
                                     kept=len(B._small["balls"]))
                    if after:                                # the low-priority balls where the small level put them, held
                        pin_ = {g: raw_s.get(g) for g in lows_}
                        small_rec["low"] = sum(1 for g in lows_ if (raw_s.get(g) or {}).get("layer"))
            if after and pin_ is None:                       # no small level: the solve with the costs as before
                for g in lows_:
                    B.balls[g].kind = "nc"
            if level1 and raw_c is not None:                 # issue 299
                raw, info = raw_c, counted
                got_ = {n for n in want if (raw_c.get(n) or {}).get("layer") or ((raw_c.get(n) or {}).get("site") and B.balls[n].kind == "via")}
                if any(B.balls[n].kind == "signal" for n in got_):
                    raw, info = assign(P, B, share, set(placed), limit, False, plan, lock=got_)
            else:
                what = "level %s's solve with the costs" % ("1" if data.CLS_PREFIX[0] else "2")
                raw, info = _second(assign(P, B, share, set(placed), limit, capacity, plan, hold=pin_), lambda: assign(
                    P, B, share, set(placed), limit, capacity, plan, hold=pin_, presolve=False), what)     # issue 299
                if raw is None:
                    _handed(B, None, info, what)
        finally:
            for g in lows_ if after else ():
                B.balls[g].kind = "nc"
        if after:                                            # the low-priority balls' own level decides them again
            raw = {n: r for n, r in raw.items() if n not in set(lows_)} if raw is not None else None
            raw_s = {n: r for n, r in raw_s.items() if n not in set(lows_)} if raw_s is not None else None
        kept = "count" if capacity or info is counted else "lock" if level1 else "cost"
        if raw_s is not None and counted["out"] > out(raw):
            # issue 188: the solve with the costs stopped short of the count with the small supplies fixed: the small
            # level's own assignment (it has the count)
            raw, info, kept = raw_s, info_s, "small"
        if counted is not None and counted["out"] > out(raw) and any(b.kind == "track" and b.unit for b in B.balls.values()):
            # issue 178 (K169): the solve with the wide tracks stopped short of the count (its time limit): the solve
            # with the costs again, every such track narrow (the paths still make them wide where room is left)
            raw_n, info_n = assign(P, B, share, set(placed), limit, capacity, plan, narrow=True)
            if out(raw_n) > out(raw):
                raw, info, kept = raw_n, info_n, "narrow"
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
        if B.tie_cands or B.diag_cands:
            rec["ties"] = info.get("ties", []) if reached else []
        if caprec is not None:                               # issue 76
            rec["caps"] = caprec
        if small_rec is not None:                            # issue 188
            rec["small"] = small_rec
        passes.append(rec)
        extra[id(rec)] = {"placed": placed, "plan": plan, "cap_fix": B.cap_fix, "small": getattr(B, "_small", None)}
        return raw, rec

    C = getattr(B, "cap_cands", None)                        # issue 76: caps.build's candidates, or None
    first = 1 if share_mode in ("never", "auto") else int(P.share["balls"])
    raw, rec = one(first)
    # [[bga.<ref>.plane]] nets take no second pass with sharing (issue 153): one only when there are other plane balls
    again = not B.planes or any(b.kind == "plane" and b.policy is None for b in B.balls.values())
    if share_mode == "auto" and (rec["no_via"] or rec["left"]) and again:
        raw2, rec2 = one(int(P.share["balls"]))
        if (len(rec2["no_via"]), rec2["left"]) < (len(rec["no_via"]), rec["left"]):
            raw, rec = raw2, rec2
    B.cap_fix = extra[id(rec)].pop("cap_fix")                # the pass used (the low-priority balls and the paths read it)
    B._small = extra[id(rec)].pop("small")                   # issue 188: so are its small supplies
    return raw, rec, dict(extra[id(rec)], passes=passes)


def _caps(P, B, share, limit, C, placed0, pinfo0, plan0, want):
    """Issue 76 / 186: the back-side capacitors placed with the supply vias, the signals after them. The count without
    capacitors (once); then the placing model (the count first, then the cost with the count held) and the "local"
    back-off (_caps_path; issue 220: _caps_diag with [caps] diagonal). (Issue 259: issue 76's one objective, [caps] solve =
    "one", and its "overlap" back-off, the "path" back-off went.) -> placed, pinfo, plan, the count's raw and info, the
    record for the product (JSON)."""
    t0 = now(P)                                              # issue 245: the back-off's budget ("nodes": nominal seconds)
    is_out = lambda r, n: bool((r or {}).get(n, {}).get("layer") or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
    B.cap_fix = None
    base_raw, base_info = _count_proven(P, B, share, placed0, limit, plan0, None, "the high-priority count before the parts")
    base = {n for n in want if is_out(base_raw, n)}
    B._wayout = wayout(B, base, base_raw, {})                # issue 220 (the "path" back-off adds the low-priority balls)
    if P.caps.get("diagonal") and any(r.get("diag") for r in C.cands):
        return _caps_diag(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t0)
    return _caps_path(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t0)


CULPRIT_LIST = 6        # issue 186, back-off "path": the placed capacitors tried as a lost ball's culprit
CULPRIT_TESTS = 24      # issue 186: counting solves at most per lost ball in the culprit search


def cap_refs(C, chosen):
    """The refs the chosen candidates stand for (cap_result's order: per type the cheapest first). -> {candidate: ref}."""
    out = {}
    for t_i, T in enumerate(C.types):
        mine = sorted((k for k in chosen if C.cands[k]["type"] == t_i), key=lambda k: (C.cands[k]["cost"], k))
        out.update(zip(mine, T["refs"]))
    return out


def _count_proven(P, B, share, placed, limit, plan, fixed=None, what="count", soft=False):
    """Issue 232 round 3: a count whose answer later steps hold (B._wayout's high-priority sites, the via need's sites): one that
    stopped at its time limit (not proven) is tried once more at RETRY x its limit and the better (more balls out) kept;
    the info gets "retry" with both. soft (issue 299): a question: no solution at all is its answer (None), no stop.
    -> raw, info (as assign)."""
    raw, info = assign(P, B, share, set(placed), limit, True, plan, fixed)
    if raw is not None and (info or {}).get("status") == 0:
        return raw, info
    if raw is None and (info or {}).get("status") == 2:      # issue 299
        if soft:
            _say("%s: no solution" % what)
            return None, info
        raw, info = _second((raw, info), lambda: assign(P, B, share, set(placed), limit, True, plan, fixed, presolve=False), what)
        if raw is None:
            _handed(B, None, info, what)
        if info.get("status") == 0:
            return raw, info
    n_out = lambda r_: sum(1 for x in (r_ or {}).values() if x and x.get("layer"))
    _say("%s: %s in %.0f s, once more with %.0f s" % (what, "nothing" if raw is None else "not proven", limit, RETRY * limit))
    raw2, info2 = assign(P, B, share, set(placed), RETRY * limit, True, plan, fixed)
    first = {"status": (info or {}).get("status"), "out": n_out(raw) if raw is not None else None, "limit": limit}
    if raw2 is not None and (raw is None or n_out(raw2) >= n_out(raw)):
        raw, info = raw2, info2
    if info is not None:
        info = dict(info, retry={"first": first, "limit": RETRY * limit})
    return raw, info


def _count_holds(P, B, raw, rec, kept, limit, fixed, ref, ind):
    """Issue 252 ([solve] lanes_back = "count"): does the count's own assignment hold in level 3's model? Its units
    (coupled) are the first level's, the count's none: with the same units it does; else one question with every
    low-priority ball and moved plane via where the count put it (the paths free), the lanes released (B._small is
    lane_ind_spec's base here) and its units: feasible -> True. Said in the trace either way."""
    same = sorted(map(sorted, ref.get("coupled") or [])) == sorted(map(sorted, fixed.get("coupled") or []))
    if same:
        return True
    _say("low-priority level: checks the count's assignment with level 3's %d coupled units" % len(fixed.get("coupled") or []))
    F = dict(fixed["balls"])
    for n, r_ in ref["raw"].items():
        if r_ is not None:
            F[n] = r_
    fx = dict(fixed, balls=F, move=set(), low_floor=ref["out"], zero=True)
    fx.pop("lanes_only", None)
    keep_ind, B._lane_ind = B._lane_ind, None
    t_ = now(P)
    try:
        r2, i2 = assign(P, B, rec["share"], set(kept["placed"]), limit, True, kept["plan"], fx, step="restore")
    finally:
        B._lane_ind = keep_ind
    ok = r2 is not None
    _say("low-priority level: the count's assignment with level 3's %d coupled units (the count had %d): %s (%s, %.0f s)" % (
        len(fixed.get("coupled") or []), len(ref.get("coupled") or []), "holds" if ok else "does not hold, batch 1 solves",
        (i2 or {}).get("status"), now(P) - t_))
    return ok


def _high_key(B, raw):
    """Issue 252: the high-priority result's via site and layer per ball (not low-priority): two counts on the same
    high-priority result have the same key."""
    lows = set(getattr(B, "_lows", ()) or ()) | {n for n, b in B.balls.items() if b.kind == "low"}
    return {n: (tuple((raw.get(n) or {}).get("site") or ()), (raw.get(n) or {}).get("layer")) for n in B.balls if n not in lows}


def _low_count(P, B, share, limit, placed, plan, raw_high, ties, sites=None, raws=None, stage="back-off", retry=True, soft=False, near=None):
    """_low_count1; issue 251 (lanes = "choose"): with every best-effort lane the low-priority level may release
    released (lane_ind_spec's base): level 2 counts a low-priority ball lost only when no lane holds it, so a part moves
    only for a ball that stays in without the lanes. stage: where it runs, for the record of an unproven count ("before":
    the count before the parts, "back-off": the parts' back-off and its tests)."""
    fix_ = getattr(B, "_small", None)
    if P.solve.get("lanes") == "choose" and fix_ and fix_.get("free") is not None and getattr(B, "_lane_record", None) is not None:
        spec_, base_ = lane_ind_spec(B, fix_, B._lane_record)
        if spec_:
            B._small = base_
            n_st = len(getattr(B, "_low_stats", None) or [])
            try:
                return _low_count1(P, B, share, limit, placed, plan, raw_high, ties, sites, raws, stage, retry, soft, near)
            finally:
                B._small = fix_
                st_ = getattr(B, "_low_stats", None) or []
                if len(st_) > n_st:                          # issue 252: the count asks with every best-effort lane
                    st_[-1]["lanes_released"] = len(spec_)   # released (balls before lanes): said, level 3 holds the rest
    return _low_count1(P, B, share, limit, placed, plan, raw_high, ties, sites, raws, stage, retry, soft, near)


def _low_count1(P, B, share, limit, placed, plan, raw_high, ties, sites=None, raws=None, stage="back-off", retry=True, soft=False, near=None):
    """Issue 186: the low-priority level (issue 156) on a counting solve's high-priority balls: every high-priority ball held as raw_high
    has it, the low-priority balls counted (B._lows, kind "nc" while the high-priority balls are solved). -> the low-priority balls out,
    None when the solve found nothing in its time (unknown, not all lost). Issue 299: no solution at all, proven, is not
    that: the assign step stops (_handed), but for `soft` (_low_soft). Issue 220: `sites` (a dict) gets each
    low-priority ball out by a via: its site. near (issue 299, _near_count): {ball: what it keeps}, the question is every
    low-priority ball out with the low-priority ones of those held, not how many. The plane vias stay as free as in the full count:
    with the far ones held too the RK3568 SoC's 63rd part had no answer in 363 s, with all of them free one in 214 s."""
    lows = list(getattr(B, "_lows", []))
    if not lows:
        return set()
    for n in lows:
        B.balls[n].kind = "low"
    try:
        # issue 246 (K340): "pre": no unit_nodes rows in the count before the parts: it feeds _pad_crossers, which gives
        # a ball the pad layer's units hold back a via need (and its corners' plane vias room) before the parts; counted
        # honestly it is left instead (RK3568: M24, 249 -> 248, no via need, the parts' path another one: 61 -> 55
        # parts). Issue 252: every other count (the back-off's, the tests') is strict, the unit rows as level 3 has
        # them: a count without them proved 253 where level 3 could not (J2, AA22)
        pre = stage == "before"
        fixed = {"balls": {n: raw_high.get(n) for n, b in B.balls.items() if b.kind != "low"}, "ties": ties or [], "coupled": [],
                 **({"pre": True} if pre else {})}
        mv = _need_room(B, raw_high)                         # issue 228
        if P.solve.get("lanes") == "choose":                 # issue 251: the low-priority level's own freedom (its
            mv = dict(mv)                                    # plane vias at a low-priority ball's or pair's corners), so
            for n, s_ in list(_low_room(P, B, raw_high, lows)[0].items()) + list(_pair_room(B, raw_high).items()):
                mv.setdefault(n, s_)                         # that a part moves only for a ball level 3 cannot get out
        # issue 252: [solve] plane_move = "all". Issue 263 (way a, PLANE_NEED_LIST): level 3's own strict count
        # (lanes_back, stage "level 3") is level 3, its assignment is taken there: without the back-off's list
        # (B._plane_moved) the key does nothing in it (no plane via freed beyond the corners below, no fewest-moved solve)
        key = P.solve.get("plane_move") == "all" and not (
            PLANE_NEED_LIST and stage == "level 3" and getattr(B, "_plane_moved", None) is None)
        if key:
            mv = _plane_move(P, B, raw_high, mv)
        if stage == "level 3":                               # issue 252 (lanes_back): level 3's own freedom too, the
            at_ = {}                                         # plane vias on any low-priority ball's corners (its second
            for n, r in raw_high.items():                    # batch, _low_more, and the restore pass have them)
                if r and r.get("site") is not None and n in B.balls and B.balls[n].kind == "plane":
                    at_.setdefault(tuple(r["site"]), n)
            mv = dict(mv)
            for p_ in lows:
                for s_ in B.balls[p_].corners():
                    if tuple(s_) in at_:
                        mv.setdefault(at_[tuple(s_)], list(raw_high[at_[tuple(s_)]]["site"]))
        if mv:
            fixed["move"] = set(mv)
        if near is not None:
            fixed["balls"].update({n: near[n] for n in lows if n in near})
            fixed.update(need=sorted(lows), zero=True)
        raw2, i2 = assign(P, B, share, set(placed), limit, True, plan, fixed)
        if raw2 is None and raw_high and (i2 or {}).get("status") == 2:
            if soft:
                return None
            what = "the low-priority count (stage \"%s\")" % stage
            raw2, i2 = _second((raw2, i2), lambda: assign(P, B, share, set(placed), limit, True, plan, fixed, presolve=False), what)
            if raw2 is None:
                _handed(B, None, i2, what)
        n_out = lambda r_: sum(1 for n in lows if ((r_ or {}).get(n) or {}).get("layer"))
        stat = {"limit": round(float(limit), 1), "status": (i2 or {}).get("status") if raw2 is not None else None,
                "seconds": (i2 or {}).get("seconds"), "out": n_out(raw2) if raw2 is not None else None}
        if retry and (raw2 is None or (i2 or {}).get("status") != 0):
            # issue 228 (round 4 follow-up): not dropped because the machine was busy; issue 232 round 3: a count that
            # stopped at its time limit is no answer either (r1 / r2: 53 of 249 at 90 s, optimal in 73-78 s on a quiet
            # machine; the low-priority watch and M24's via need were lost silently): once more, the better kept
            _say("low-priority count: %s in %.0f s, once more with %.0f s" % (
                "nothing" if raw2 is None else "stopped at %d (not proven)" % stat["out"], limit, RETRY * limit))
            raw3, i3 = assign(P, B, share, set(placed), RETRY * limit, True, plan, fixed)
            stat["retry"] = {"limit": round(float(RETRY * limit), 1), "status": (i3 or {}).get("status") if raw3 is not None else None,
                             "seconds": (i3 or {}).get("seconds"), "out": n_out(raw3) if raw3 is not None else None}
            if raw3 is not None and (raw2 is None or (i3 or {}).get("status") == 0 or n_out(raw3) >= n_out(raw2)):
                raw2, i2 = raw3, i3
        stat["proven"] = raw2 is not None and (i2 or {}).get("status") == 0
        if stat["proven"]:                                   # issue 252: level 3's batch 1 holds this number (a row) on the
            B._count_ref = {"out": n_out(raw2), "raw": {n: raw2.get(n) for n in set(lows) | set(mv or ())},   # same high result
                            "high": _high_key(B, raw_high), "placed": set(placed), "move": dict(mv or {}),
                            "strict": not pre, "coupled": [list(pq) for pq in fixed.get("coupled") or []]}
        if key and stat["proven"] and n_out(raw2) == len(lows):
            # issue 252: every low-priority ball out: the same count once more, the fewest plane vias moved (a short
            # solve, the best found kept); level 3 starts with that freedom (_plane_move, B._plane_moved).
            # Issue 275: not in level 3's own strict count (stage "level 3"): there (every plane via free, its corner
            # freedom, about 303000 variables on the RK3568 copy) its root never ended within the time safety (J8 2x,
            # J10, J12 2x: 361-376 s each, nothing found), so the count's own assignment was always the one used;
            # J10's level 3 replayed without it: the same count, list and lanes put back (8 questions), 390 s less.
            # The back-off's stays: it finds its answer in the root (1-4 vias for 84-150), and without it level 3's
            # questions get more plane vias free (J12: 107 -> 125) and ran slower (1044 -> 1293 s, first 6)
            raw_m, i_m = None, None
            if stage != "level 3":
                fixed_m = dict(fixed, low_floor=n_out(raw2), min_move=True)
                raw_m, i_m = assign(P, B, share, set(placed), min(float(limit), MOVE_TIME), True, plan, fixed_m)
            use_ = raw_m if raw_m is not None and n_out(raw_m) >= n_out(raw2) else raw2
            moved_ = lambda r_: {n for n in fixed.get("move", ()) if B.balls[n].kind == "plane" and (r_.get(n) or {}).get("site")
                                 and tuple(r_[n]["site"]) != tuple((raw_high.get(n) or {}).get("site") or ())}
            B._plane_moved = moved_(use_)
            if use_ is raw_m:                                # (the count's own assignment as level 3 may take it)
                B._count_ref["raw"] = {n: raw_m.get(n) for n in set(lows) | set(mv or ())}
            B._plane_count_out = n_out(raw2)
            stat["moved"] = {"count": len(moved_(raw2)), "fewest": len(B._plane_moved),
                             "status": (i_m or {}).get("status") if raw_m is not None else None,
                             "solved": i_m is not None}                 # issue 275: False in level 3 (not asked)
        B.__dict__.setdefault("_low_stats", []).append(stat)
    finally:
        for n in lows:
            B.balls[n].kind = "nc"
    if raw2 is not None and not stat["proven"]:              # issue 232 round 3: stopped short at both limits
        if P.solve.get("unknown", "stop") != "go":
            raise data.FanError("%s: the low-priority count (model._low_count, before the parts' placing: the "
                                "low-priority watch and the via need hang on it) stopped at its time limit in %.0f s and "
                                "in %.0f s without proving its count (%d out); a run on it is degraded, so the assign step "
                                "stops ([solve] unknown = \"go\" goes on, listed as a failure; or a longer [solve] time)" % (
                                    B.ref, limit, RETRY * limit, n_out(raw2)))
        B._low_unknown = True
        B.__dict__.setdefault("_low_unknown_at", []).append({"stage": stage, "out": n_out(raw2)})     # issue 251
        _say("low-priority count: not proven in %.0f s either: unknown ([solve] unknown = \"go\"), %d kept" % (RETRY * limit, n_out(raw2)))
    if raw2 is None:
        # the steps after it (the low-priority watch in the parts' placing, the via need of _pad_crossers) would go on
        # without it, silently worse (issue 228, rd2): stop, unless [solve] unknown = "go" (then said in the product
        # and failed by its check)
        if P.solve.get("unknown", "stop") != "go":
            raise data.FanError("%s: the low-priority count (model._low_count, before the parts' placing: the "
                                "low-priority watch and the via need hang on it) found no solution in %.0f s nor in "
                                "%.0f s; a run without it is degraded, so the assign step stops ([solve] unknown = \"go\" "
                                "goes on, listed as a failure; or a longer [solve] time)" % (B.ref, limit, RETRY * limit))
        B._low_unknown = True
        B.__dict__.setdefault("_low_unknown_at", []).append({"stage": stage, "out": None})          # issue 251
        _say("low-priority count: nothing in %.0f s either: unknown ([solve] unknown = \"go\")" % (RETRY * limit))
        return None
    if raws is not None:                                     # issue 228: the whole assignment, for _pad_crossers
        raws["raw"] = raw2
    if sites is not None:
        sites.update({n: tuple(raw2[n]["site"]) for n in lows if (raw2.get(n) or {}).get("layer") and raw2[n].get("site")})
    return {n for n in lows if (raw2.get(n) or {}).get("layer")}


def _pad_crossers(P, B, raw, ties):
    """Issue 228: the required balls (signal balls and low-priority balls) that leave on the pad layer in `raw` and that the
    pad layer's paths, the differential pairs laid as units, do not bring out, while without the pairs they do: their
    way out would cross a pair's unit (its lone or its coupled tracks; RK3568 M24 behind the eDP / USB3 pairs of the
    east side, K288). The official boards take such a ball down a via next to it and out on an inner layer. Issue 299:
    level 1's frozen tracks stand in both; "without the pairs" their pairs' lone ways are open too (route's `free`), as
    the count before the parts lets it; a ball behind a frozen track is none of these, that count has no way for it on
    the pad layer (_sides). Only with pairs or frozen tracks on the pad
    layer. -> sorted balls."""
    pad = B.pad_layer
    if not ((getattr(B, "_frozen", None) or {}).get("flow") or {}).get(pad) and not any(
            (raw.get(p) or {}).get("layer") == pad and (raw.get(q) or {}).get("layer") == pad for p, q in B.pairs):
        return []
    on = [n for n, r in raw.items() if r and r.get("layer") == pad and n in B.balls and
          (B.balls[n].kind == "signal" or n in set(getattr(B, "_lows", ())))]
    if not on:
        return []
    lows = list(getattr(B, "_lows", []))
    layers, pairs, nf = B.layers, B.pairs, len(FAULTS)
    full = {n: {"site": None, "layer": None} for n in B.balls}
    full.update({n: dict(r) for n, r in raw.items() if r})
    for n in lows:
        B.balls[n].kind = "low"
    try:
        B.layers = [pad]
        lost = set(route(P, B, full, ties, [])[3])
        if lost & set(on):
            B.pairs = []
            lost -= set(route(P, B, full, ties, [], free=True)[3])
    finally:
        B.layers, B.pairs = layers, pairs
        for n in lows:
            B.balls[n].kind = "nc"
        del FAULTS[nf:]
    return sorted(lost & set(on), key=lambda n: (B.balls[n].r, B.balls[n].c))


def _need_sites(P, B, share, limit, placed, plan, raw, ties, need):
    """Issue 228: the low-priority balls of `need` (the pad layer closed to them) counted alone, every other ball as `raw` (the
    low-priority count) has it, the plane vias on their corners free to move (_need_room). -> {ball: its via site}."""
    if not need:
        return {}
    lows = list(getattr(B, "_lows", []))
    for n in lows:
        B.balls[n].kind = "low"
    try:
        free = set(need)                                     # and the low-priority balls on their corners, with partners
        corners = {tuple(c) for n in need for c in B.balls[n].corners()}
        mate = {x: y for p_, q_ in B.pairs for x, y in ((p_, q_), (q_, p_))}
        for n, r in raw.items():
            if r and r.get("site") and tuple(r["site"]) in corners and B.balls[n].kind == "low":
                free |= {n} | ({mate[n]} if n in mate else set())
        fixed = {"balls": {n: (raw.get(n) or {"site": None, "layer": None}) for n in B.balls if n not in free},
                 "ties": ties or [], "coupled": []}
        mv = _need_room(B, raw)
        held = {tuple(r["site"]): n for n, r in raw.items() if r and r.get("site") and n in B.balls and B.balls[n].kind == "plane"}
        for n in sorted(free - set(need)):                   # the plane vias on a freed pair's corners too (_pair_room)
            for c in B.balls[n].corners():
                if tuple(c) in held:
                    mv.setdefault(held[tuple(c)], list(c))
        if mv:
            fixed["move"] = set(mv)
        # (issue 232 round 3; issue 299, soft: the others are held where the count before the parts put them, which has
        # not every row this model has: a frozen pair's lone way, K340)
        raw2, _ = _count_proven(P, B, share, placed, limit, plan, fixed, "via need's count", soft=True)
    finally:
        for n in lows:
            B.balls[n].kind = "nc"
    if raw2 is None:
        return {}
    lost = sorted(n for n in free - set(need) if (raw.get(n) or {}).get("layer") and not (raw2.get(n) or {}).get("layer"))
    if lost:                                                 # a ball (a pair) given for it: not taken (balls > one ball)
        _say("via need: %s would cost %s" % (need, lost))
        return {}
    return {n: tuple(raw2[n]["site"]) for n in free if (raw2.get(n) or {}).get("layer") and raw2[n].get("site")}


def wayout(B, base, base_raw, gsite):
    """Issue 220: the balls the placing model with the capacitors keeps a via site for: {"high": the high-priority balls out
    without capacitors whose way out starts at a via (signal and via-only balls), "low": the required low-priority balls
    the low-priority count without capacitors gave a via}."""
    high = sorted(n for n in base if B.balls[n].kind in ("signal", "via") and (base_raw.get(n) or {}).get("site"))
    return {"high": high, "low": sorted(gsite)}


def _pinned_exits(B, C, base_raw):
    """Issue 186, back-off "path" (5): a signal ball pinned to the capacitors' layer keeps the exit it had without
    capacitors: a candidate that closes that via site for its net, or closes every lattice edge at all four nodes the
    via feeds, or stands (signal = true) on another site of that ball, is left out from the start. -> {candidate: ball}."""
    L = C.layer
    inc = collections.defaultdict(list)
    for e in B.edges(L) if L in B.layers else []:
        inc[e[0]].append(e)
        inc[e[1]].append(e)
    out = {}
    for n in sorted(B.pins):
        b = B.balls[n]
        r = base_raw.get(n) or {}
        if b.kind != "signal" or not b.pin or b.pin.get("layer") != L or r.get("layer") != L or not r.get("site"):
            continue
        s = tuple(r["site"])
        feeds = [q for q in B.feed(L, s) if inc.get(q)]
        for k, c in enumerate(C.cands):
            if c.get("signal") and n in c["guard"] and tuple(c["rail"]["site"]) != s:
                out.setdefault(k, n)
                continue
            f = c["forbid"].get(s)
            if f is not None and b.net not in f:
                out.setdefault(k, n)
                continue
            closed = set(c["edges"])
            if feeds and all(all(e in closed for e in inc[q]) for q in feeds):
                out.setdefault(k, n)
    for n in sorted(B.pins):                                 # issue 211: a via-only ball pinned to a site keeps that site
        b = B.balls[n]                                       # (a part that closes it for its net is never right: with
        r = base_raw.get(n) or {}                            # the lanes' vias fixed two parts closed U19's, the search
        if b.kind != "via" or not b.pin or not b.pin.get("site") or not r.get("site"):     # for one found none, K249)
            continue
        s = tuple(r["site"])
        for k, c in enumerate(C.cands):
            f = c["forbid"].get(s)
            if f is not None and b.net not in f:
                out.setdefault(k, n)
    return out


def _usable(B, C, X, parts, on_layer):
    """Issue 220, the back-off's escalation: the via sites ball X can still use with the parts `parts` placed (none of
    them closes it for X's net, no via of another net must stand there; on the capacitors' layer one of the nodes the
    via feeds keeps an open lattice edge) and closes(j, site): candidate j closes that site for X (its forbid, or with
    the parts' edges every edge at every node the via feeds). -> (sites, closes)."""
    fx = cap_fix(C, parts)
    b = B.balls[X]
    net = b.net
    taken = {q for q, n_ in fx["must"] if n_ != net}
    inc = collections.defaultdict(list)
    if on_layer and C.layer in B.layers:
        for e in B.edges(C.layer):
            inc[e[0]].append(e)
            inc[e[1]].append(e)
    def shut(s, blocked):
        fs = [q for q in B.feed(C.layer, s) if inc.get(q)] if on_layer else []
        return bool(fs) and all(all(e in blocked for e in inc[q]) for q in fs)

    def off(al):
        return al is not None and (net is None or net not in al)
    usable = [s for s in b.sites if not off(fx["closed"].get(s)) and s not in taken and not shut(s, fx["blocked"])]

    def closes(j, s):
        c = C.cands[j]
        return off(c["forbid"].get(s)) or bool(shut(s, fx["blocked"] | set(c["edges"])))
    return usable, closes


def _culprit(P, B, share, limit, C, chosen, placed, plan, X, base_raw, low, ties, is_out):
    """Issue 186, back-off "path" (1): which placed capacitor keeps X out. The candidates: those that close X's via site
    of the count without capacitors for its net, then those that close lattice edges of that layer within a pitch of
    it, then the others within two pitches (nearest first), CULPRIT_LIST at most; each one taken away alone, the count
    (for a low-priority ball: the high-priority count and then the low-priority level) solved again; none brings X back: pairs, then
    up to [caps] culprits together. -> (the culprit candidates or [], the solves tried, the list)."""
    b = B.balls[X]
    r = base_raw.get(X) or {}
    s = tuple(r["site"]) if r.get("site") else None
    xy = B.via_xy(s) if s else B.xy(b.c, b.r)
    pitch = min(B.px, B.py)
    near = []
    for k in chosen:
        c = C.cands[k]
        d = math.hypot(c["centre"][0] - xy[0], c["centre"][1] - xy[1])
        if s is not None and s in c["forbid"] and b.net not in c["forbid"][s]:
            near.append((0, d, k))
        elif r.get("layer") == C.layer and any(min(math.hypot(B.xy(*q)[0] - xy[0], B.xy(*q)[1] - xy[1]) for q in e) <= pitch + 1e-9
                                              for e in c["edges"]):
            near.append((1, d, k))
        elif d <= 2 * pitch + 1e-9:
            near.append((2, d, k))
    cand = [k for _, _, k in sorted(near, key=lambda t: (cap_weight(C, t[2]), t))][:CULPRIT_LIST]   # issue 216: lightest first
    tests = 0
    t0 = now(P)                                              # (issue 245: nominal seconds with [solve] limit = "nodes")
    lim = min(limit, CULPRIT_LIMIT)
    for size in range(1, min(P.caps["culprits"], len(cand)) + 1):
        for combo in itertools.combinations(cand[:CULPRIT_LIST - (size - 1)], size):
            if tests >= CULPRIT_TESTS or now(P) - t0 >= CULPRIT_BUDGET:
                if tests < CULPRIT_TESTS:
                    _trace("clock culprits: %.0f s spent after %d tests" % (now(P) - t0, tests))
                B.cap_fix = cap_fix(C, chosen)
                return [], tests, cand
            tests += 1
            ch2 = [k for k in chosen if k not in combo]
            B.cap_fix = cap_fix(C, ch2)
            raw2, info2 = assign(P, B, share, set(placed), lim, True, plan)
            if low:
                back = X in (_low_count(P, B, share, lim, placed, plan, raw2 or {}, info2.get("ties", [])) or set())
            else:
                back = is_out(raw2, X)
            if back:
                B.cap_fix = cap_fix(C, chosen)
                return list(combo), tests, cand
    B.cap_fix = cap_fix(C, chosen)
    return [], tests, cand


BACKOFF_RADIUS = 2.5    # issue 232 neighbours: [caps] backoff_radius when not written, in ball pitches
STAY_GAIN = 0.02        # issue 232 neighbours: what a freed part earns in the count for staying where it stood (a tie-break) ...
STAY_TOTAL = 0.2        # ... all the freed parts together at most this (below a part)


def backoff_hold(P, B, C, others, X, culprit):
    """Issue 232 (neighbours): which of the placed parts `others` a back-off round's placing model holds: those farther than
    backoff_radius ball pitches from the lost ball X and from every culprit's centre, the nearer ones free to move (issue 259: holding
    them all, [caps] backoff_free = "none", went: K326). -> (held, free), both candidate lists in the order of `others`."""
    reach = P.caps.get("backoff_radius", BACKOFF_RADIUS) * min(B.px, B.py) + 1e-9
    b = B.balls[X]
    at = [B.xy(b.c, b.r)] + [tuple(C.cands[k]["centre"]) for k in culprit]
    near = lambda k: any(math.hypot(C.cands[k]["centre"][0] - x, C.cands[k]["centre"][1] - y) <= reach for x, y in at)
    return [k for k in others if not near(k)], [k for k in others if near(k)]


def _round_place(P, B, share, t_cap, C, banned, placed0, pinfo0, others, X, culprit):
    """Issue 232 (neighbours): a back-off round's placing model (min(t_cap, ROUND_TIME)) after the ban: the parts backoff_hold
    frees may move (each earns STAY_GAIN for staying, all together
    at most STAY_TOTAL: the count decides, the tie keeps them); a solve that is not proven or places fewer than the parts
    held is followed by the one with every other part held (as before), the better kept (parts first, then the
    candidates' cost). -> placed, pinfo, None (nothing freed: the solve as before) or {"free", "held", "placed",
    "status", "all_held" (when solved), "kept": "near" | "held" | None, "seconds"}."""
    lim = min(t_cap, ROUND_TIME)
    hold, free = backoff_hold(P, B, C, others, X, culprit)
    if not free:
        placed2, pinfo2 = place(P, B, share, lim, C, banned, keep=(placed0, pinfo0), fix=others, quick=True)
        return placed2, pinfo2, None
    t_ = time.time()
    C._stay = {k: min(STAY_GAIN, STAY_TOTAL / len(free)) for k in free}
    try:
        placed2, pinfo2 = place(P, B, share, lim, C, banned, keep=(placed0, pinfo0), fix=hold, quick=True)
    finally:
        C._stay = None
    got = lambda pi: list(pi.get("caps", [])) if "objective" in pi else None
    key = lambda ch: (-1, 0.0) if ch is None else (len(ch), -sum(C.cands[k]["cost"] for k in ch))
    n2 = got(pinfo2)
    rec = {"free": len(free), "held": len(hold), "placed": key(n2)[0], "status": pinfo2.get("status")}
    kept = "near" if n2 is not None else None
    if n2 is None or pinfo2.get("status") != 0 or len(n2) < len(others):
        placed1, pinfo1 = place(P, B, share, lim, C, banned, keep=(placed0, pinfo0), fix=others, quick=True)
        n1 = got(pinfo1)
        rec["all_held"] = key(n1)[0]
        if n1 is not None and key(n1) > key(n2):
            placed2, pinfo2, kept = placed1, pinfo1, "held"
    rec.update(kept=kept, seconds=round(time.time() - t_, 1))
    return placed2, pinfo2, rec


def _moved(C, before, after):
    """Issue 232 (neighbours): the parts a back-off round's placing model moved: per type the candidates of `before` it no longer
    has paired with the new ones nearest first. -> [[ref (after), from (x, y) or None, to (x, y) or None]]: from None a
    part placed anew (the banned one back), to None one no longer placed."""
    a_set, b_set = set(after), set(before)
    refs, refs_b = cap_refs(C, after), cap_refs(C, before)
    xy = lambda k: [round(C.cands[k]["centre"][0], 2), round(C.cands[k]["centre"][1], 2)]
    out = []
    for t_i in sorted({C.cands[k]["type"] for k in a_set ^ b_set}):
        gone = sorted(k for k in before if k not in a_set and C.cands[k]["type"] == t_i)
        new = sorted(k for k in after if k not in b_set and C.cands[k]["type"] == t_i)
        pairs = sorted((math.hypot(C.cands[g]["centre"][0] - C.cands[n]["centre"][0], C.cands[g]["centre"][1] - C.cands[n]["centre"][1]), g, n)
                       for g in gone for n in new)
        used_g, used_n = set(), set()
        for _, g, n in pairs:
            if g not in used_g and n not in used_n:
                used_g.add(g)
                used_n.add(n)
                out.append([refs.get(n), xy(g), xy(n)])
        out += [[refs.get(n), None, xy(n)] for n in new if n not in used_n]
        out += [[refs_b.get(g), xy(g), None] for g in gone if g not in used_g]
    return out


def _caps_diag(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t0):
    """Issue 220 (C), [caps] diagonal: the whole path (placing model, count, back-off) first with the straight turns
    only (the candidates [caps] diagonal added left out: C.straight), then again with every candidate, every part free,
    the straight result's parts the warm start. The second is kept only when after its whole path the high-priority balls out,
    the required low-priority balls out (counted on each one's high-priority balls) and the parts are each no fewer. -> as _caps_path,
    its record with "diagonal": {"kept": "straight" | "diagonal", "straight", "diagonal": {"high", "low",
    "parts", "seconds"}, "refs": the diagonal result's parts turned by 45 degrees}."""
    is_out = lambda r, n: bool((r or {}).get(n, {}).get("layer") or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
    glim = min(limit, LOW_TIME * data.cap_time(P, limit))
    runs = []
    for straight in (True, False):
        t_ = now(P)
        C.straight = straight
        warm = runs[0][0][5]["chosen"] if runs else ()
        if runs and getattr(C, "exact", False):              # issue 229: the turns only for the parts left unplaced
            n_t = collections.Counter(C.cands[k]["type"] for k in warm)
            C.diag_only = {t for t, T in enumerate(C.types) if n_t[t] < len(T["refs"])}
            if not C.diag_only:                              # every part placed straight: nothing to turn
                break
        res = _caps_path(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t_ if runs else t0, warm=warm)
        placed, pinfo, plan, raw_c, counted, rec = res
        B.cap_fix = cap_fix(C, rec["chosen"])
        g = _low_count(P, B, share, glim, placed, plan, raw_c or {}, (counted or {}).get("ties", [])) if getattr(B, "_lows", None) else set()
        n = {"high": sum(1 for x in want if is_out(raw_c, x)), "low": None if g is None else len(g),
             "parts": len(rec["chosen"]), "seconds": round(now(P) - t_, 1)}
        runs.append((res, n))
    C.straight = False
    if len(runs) == 1:                                       # issue 229: nothing left to turn
        runs.append(runs[0])
    (s_res, s_n), (d_res, d_n) = runs
    ph = lambda n: -1 if n["low"] is None else n["low"]
    better = d_n["high"] >= s_n["high"] and ph(d_n) >= ph(s_n) and d_n["parts"] >= s_n["parts"] and d_res is not s_res
    res = d_res if better else s_res
    refs = cap_refs(C, d_res[5]["chosen"])
    res[5]["diagonal"] = {"kept": "diagonal" if better else "straight", "straight": s_n, "diagonal": d_n,
                          "refs": sorted((refs[k] for k in d_res[5]["chosen"] if C.cands[k].get("diag")), key=data._ref_key)}
    res[5]["seconds"] = round(now(P) - t0, 1)
    B.cap_fix = cap_fix(C, res[5]["chosen"])
    _say("diagonal: kept %s (straight %s, diagonal %s)" % (res[5]["diagonal"]["kept"], s_n, d_n))
    return res


def _caps_path(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t0, warm=()):
    """Issue 186, the "local" back-off: each round takes the first ball that the count with the
    capacitors leaves (then, the high-priority balls all out, the first low-priority ball the low-priority level leaves), finds its
    culprit (_culprit), bans only that candidate (or those few) and solves the placing model again with every other
    placed capacitor held (a part whose candidates are all banned is not placed: "ball", the positions banned listed).
    The balls pinned to the capacitors' layer keep their exit from the start (_pinned_exits). Rounds up to [caps] rounds;
    still short after them: the nearest capacitor gives way, as before. -> as _caps."""
    is_out = lambda r, n: bool((r or {}).get(n, {}).get("layer") or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
    t_cap = data.cap_time(P, limit)
    base = {n for n in want if is_out(base_raw, n)}
    lows = list(getattr(B, "_lows", []))
    plan0 = {"cover": set(pinfo0["cover"]), "target": dict(pinfo0["vias"])} if "cover" in pinfo0 else None
    glim = min(limit, LOW_TIME * t_cap)                      # issue 186: the low-priority counts
    gsite, graw = {}, {}
    B._low_stats = []                                      # issue 232 round 3: the count before the parts gets the full
    gbase = _low_count(P, B, share, limit, placed0, plan0, base_raw, base_info.get("ties", []), gsite, graw, stage="before") if lows else set()
    gstat0 = (getattr(B, "_low_stats", None) or [None])[0]  # [solve] time (glim, 90 s, cut it short in r1 / r2)
    if gbase is None:                                        # no count of them in time: the low-priority balls are not watched
        lows, gbase = [], set()
    # issue 228: a required ball whose pad-layer way out would cross a pair's unit leaves by a via and an inner layer;
    # its via site is held in the placing model before the parts (pairs > balls > parts): the pad layer is closed to it
    # from here on (assign) and both counts are made again, so that its via site is one B._wayout keeps
    need = _pad_crossers(P, B, graw.get("raw") or base_raw, base_info.get("ties", []))
    via_need = None
    if need:
        B._via_need = set(need)
        if any(B.balls[n].kind == "signal" for n in need):  # a high-priority one: its count again
            base_raw, base_info = _count_proven(P, B, share, placed0, limit, plan0, None, "the high-priority count again")
            base = {n for n in want if is_out(base_raw, n)}
        got_ = _need_sites(P, B, share, glim, placed0, plan0, graw.get("raw") or base_raw, base_info.get("ties", []),
                           [n for n in need if n in set(lows)])
        for n in need:                                       # out by a via now, or not at all
            gsite.pop(n, None)
            if n in got_:
                gsite[n] = got_[n]
            elif n in gbase:
                gbase = gbase - {n}
        via_need = {"balls": need, "by_via": sorted((n for n in need if n in gsite or (base_raw.get(n) or {}).get("site")),
                                                    key=lambda n: (B.balls[n].r, B.balls[n].c))}
        _say("via need: %s" % via_need)
    B._wayout = wayout(B, base, base_raw, gsite)             # issue 220: the balls whose via site the placing model keeps
    B._pre_parts = {"high": set(base), "low": set(gbase)}  # issue 232 (K323): what the parts may not cost (_pair_guard)
    keep_exit = _pinned_exits(B, C, base_raw)
    banned = set(keep_exit)
    _dump(B, "place", share=share, t_cap=t_cap, banned=banned, placed0=placed0, pinfo0=pinfo0, warm=warm, base_raw=base_raw,
          want=list(want), base_info=base_info, limit=limit, lows=lows, gbase=gbase, gstat0=gstat0,
          via_need=via_need, keep_exit=keep_exit)
    lane_pre = _lane_snap(B) if P.caps.get("one_more") else None     # issue 252: the lanes as choices, for _one_more
    lanes0 = _lane_snap(B)
    first_ = lambda: place(P, B, share, t_cap, C, banned, keep=(placed0, pinfo0), warm=[k for k in warm if k not in banned])
    try:
        with _round_laid(B, C):                              # issue 299: round level 1's single signals too, then those
            got_ = first_()
    except data.FanError as e:                               # (they are no fixed thing: where a ball that must have a via
        if not getattr(B, "_laid", None):                    # finds none beside them, the locked tracks alone)
            raise
        _say("the first placing model round level 1's single signals: %s; without them" % e)
        _lane_put(B, lanes0, {k: getattr(B, k, None) for k in ("_small", "_lane_record")})
        got_ = first_()
    (placed, pinfo), released = _released(P, B, share, limit, t_cap, C, placed0, pinfo0, base, base_raw, banned, got_, is_out,
                                          lanes0) if getattr(B, "_laid", None) else (got_, None)      # in a short part's way released
    keep_exit = _pinned_exits(B, C, base_raw)
    pre_steps = pinfo.get("caps_steps")                       # issue 228: the first placing model's steps, for the record
    widened = []
    pre = {"count": pinfo.get("caps_bound"), "proven": bool(pinfo.get("caps_proven")), "placed": len(pinfo.get("caps", []))}
    if "objective" in pinfo and not P.caps["gap"]:
        placed, pinfo, widened = _widen(P, B, share, t_cap, C, placed0, pinfo0, placed, pinfo, banned)

    placed, pinfo, plan, chosen, held = _take(placed, pinfo, (placed0, dict(pinfo0), plan0, [], set()))
    if P.caps.get("one_more"):                               # issue 252: one more part while a type is short
        (placed, pinfo, plan, chosen, held), B._one_more = _one_more(
            P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, (placed, pinfo, plan, chosen, held), lane_pre)
    first = {k: pinfo[k] for k in ("status", "seconds", "vars", "cons", "caps_bound", "caps_proven") if k in pinfo}
    if released:
        first["released"] = released
    st = dict(want=list(want), base_raw=base_raw, base_info=base_info, t0=t0, base=base, lows=lows,
              gbase=gbase, gstat0=gstat0, via_need=via_need, keep_exit=keep_exit, placed=placed, pinfo=pinfo, plan=plan,
              chosen=chosen, held=held, first=first, pre=pre, pre_steps=pre_steps, widened=widened)
    _dump(B, "rounds", share=share, limit=limit, placed0=placed0, pinfo0=pinfo0, cands=len(C.cands), **st)     # replays
    return _caps_loop(P, B, share, limit, C, placed0, pinfo0, **st)


ONE_MORE_R = (4.0, 7.0, 10.0)   # issue 252, [caps] one_more: the radii (ball pitches) round the short types' candidates
ONE_MORE_ROUNDS = 3            # ... the questions per radius (a 64 that loses a ball: rows, then again)
ONE_MORE_TIME = 300.0           # ... each radius' question (nominal s; the placing model's t_cap, 90 s, found none on J5)


LANE_SNAP = ("_small", "_lane_record", "_lane_alts", "_lane_layouts", "_lane_choice")


def _lane_snap(B):
    """Issue 252: the lanes' plan, record, layouts and the small supplies' layers (deep copies, one memo)."""
    return copy.deepcopy(({k: getattr(B, k, None) for k in LANE_SNAP}, {n: list(b.layers) for n, b in B.balls.items() if b.small}))


def _lane_put(B, snap, keep=None):
    """Issue 252: snap's lanes on B (copies); keep (the plan and record objects others hold): their contents replaced
    in place and B pointing at them."""
    vals, lays = copy.deepcopy(snap)
    for k, v in vals.items():
        setattr(B, k, v)
    for n, ls in lays.items():
        B.balls[n].layers = list(ls)
    for attr_, old_ in (keep or {}).items():
        new_ = getattr(B, attr_)
        if old_ is not None and new_ is not None and new_ is not old_:
            old_.clear()
            old_.update(new_)
            setattr(B, attr_, old_)


def one_more_record(rows):
    """Issue 259: _one_more's rows (B._one_more) for the product's capacitors.one_more: {"radii": the radii asked (ball
    pitches, in order, each once), "rounds": the questions asked, "kept": how many were kept, "gained": the parts the kept
    questions gained (added less removed), "added": the refs they added, "asked": [{R, round, free (candidates free), parts (the answer's, None: no solution), status,
    kept, why ("kept", "no solution", "refused by step 2", "not proven", "left": balls it lost), added, removed, high_left, low_left,
    corner_gave (issue 299: the low-priority balls it held no corner for), count (issue 299: {how: "nearby" with R, the ball
    pitches, and free, the balls that could move, or "full"; r / nearby: the radii asked, seconds}), seconds}]}."""
    asked, radii, gained, added = [], [], 0, []
    for r in rows or ():
        if r["R"] not in radii:
            radii.append(r["R"])
        if r.get("parts") is None or "proven" not in r:
            why = "no solution" if "refused" not in r else "refused by step 2"
        elif not r["proven"]:
            why = "not proven"
        elif r.get("high_left") or r.get("low_left"):
            why = "left"
        else:
            why = "kept"
        a = {"R": r["R"], "round": r["round"], "free": r["free"], "parts": r.get("parts"), "status": r.get("status"),
             "kept": why == "kept", "why": why, "seconds": r.get("seconds")}
        for k in ("added", "removed", "high_left", "low_left", "corner_gave"):
            if k in r:
                a[k] = list(r[k])
        if "count" in r:
            a["count"] = r["count"]
        if why == "kept":
            gained += len(r.get("added") or ()) - len(r.get("removed") or ())
            added += list(r.get("added") or ())
        asked.append(a)
    return {"radii": radii, "rounds": len(asked), "kept": sum(1 for a in asked if a["kept"]), "gained": gained, "added": added, "asked": asked}


NEAR_R = (3.0, 5.0, 8.0)   # issue 299: the nearby count's radii (ball pitches) round what a one-more answer changed
NEAR_TIME = 60.0        # ... each of its solves (nominal s)


def _lane_sig(small):
    """Issue 299: what the lanes' plan lays, per ball: (via site, layer, its lattice points)."""
    return {n: (tuple(r.get("site") or ()), r.get("layer"), tuple(map(tuple, r.get("nodes") or ()))) for n, r in ((small or {}).get("balls") or {}).items()}


def _counted(B, chosen, placed, high, info, whole):
    """Issue 299: a count of the parts `chosen` that leaves no ball: what the nearby count holds on to (`raw`, every ball),
    and what the back-off would count again (_counted_same), with what level 3 reads of the count."""
    return {"chosen": set(chosen), "placed": placed, "lanes": _lane_sig(getattr(B, "_small", None)), "high": high, "info": info, "raw": whole,
            "level3": {k: copy.deepcopy(getattr(B, k, None)) for k in ("_count_ref", "_plane_moved", "_plane_count_out")}}


def _counted_same(B, chosen, placed):
    """Issue 299: B._counted when it is the count of these parts, vias and lanes (level 3's part of it put back), or None."""
    c = getattr(B, "_counted", None)
    if c is None or c["chosen"] != set(chosen) or c["placed"] != placed or c["lanes"] != _lane_sig(getattr(B, "_small", None)):
        return None
    for k, v in c["level3"].items():
        setattr(B, k, copy.deepcopy(v))
    return c


def _near_count(P, B, share, C, placed, plan, chosen, ref, want, lows):
    """Issue 299: does every ball get out with the parts `chosen`, when only those near what changed since ref (_counted) may
    move? Changed: the parts put, taken or moved with their vias, the lanes laid elsewhere. Every ball farther from all
    of it than r pitches (NEAR_R in turn) keeps ref's via site and layer. The same models and rows as the full count
    (the high-priority balls, then the low-priority balls, there with every plane via free: _low_count1), so an answer is proven; none says nothing: the full count asks.
    -> ({"raw", "info", "all", "r", "free"} or None, {"r": [asked], "seconds"})."""
    t0, pts, lanes = now(P), [], _lane_sig(getattr(B, "_small", None))
    for k in set(chosen) ^ ref["chosen"]:
        c = C.cands[k]
        pts.append(tuple(c["centre"]))
        pts += [tuple(C.site_xy[tuple(c[p]["site"])]) for p in ("rail", "gnd") if c[p]["site"] is not None and tuple(c[p]["site"]) in C.site_xy]
    for n in set(lanes) | set(ref["lanes"]):
        if lanes.get(n) != ref["lanes"].get(n):
            for s, L, nodes in filter(None, (lanes.get(n), ref["lanes"].get(n))):
                pts += [B.node_xy(L, q) for q in nodes] + ([B.via_xy(s)] if s else [])
    fix, small = B.cap_fix, getattr(B, "_small", None) or {}
    must, shut = dict(fix["must"]), {tuple(s) for s in small.get("free") or ()}
    far, low = {}, set(lows)                                 # ball -> its distance from the nearest change
    for n, x in ref["raw"].items():
        b = B.balls.get(n)
        if b is None or not x or n in lanes or n in small.get("on_lead", ()):
            continue                                         # (a lane's ball is the lanes' plan's)
        at = [B.xy(b.c, b.r)]
        if x.get("site"):
            s = tuple(x["site"])
            at.append(B.via_xy(s))
            if (s in fix["closed"] and b.net not in fix["closed"][s]) or must.get(s, b.net) != b.net or s in shut:
                continue
        far[n] = min((math.dist(p, q) for p in at for q in pts), default=INF)
    need = sorted(set(want) - set(small.get("on_lead", ())))
    out, rec = None, {"r": [], "seconds": 0.0}
    for r in NEAR_R:
        held = {n: ref["raw"][n] for n, d in far.items() if d > r * min(B.px, B.py)}
        free = len(ref["raw"]) - len(held)
        rec["r"].append(r)
        raw, info = assign(P, B, share, set(placed), NEAR_TIME, True, plan, {
            "balls": {n: x for n, x in held.items() if n not in low}, "ties": ref["info"].get("ties") or [], "coupled": [], "need": need, "zero": True})
        raws, what = {}, "a high-priority ball stays in"
        if raw is not None and all((raw.get(n) or {}).get("layer") or (raw.get(n) or {}).get("site") and B.balls[n].kind == "via" for n in need):
            got = _low_soft(P, B, share, NEAR_TIME, placed, plan, raw, info.get("ties", []), raws=raws, retry=False, near=held) if lows else low
            if got is not None and low <= got:
                out = {"raw": raw, "info": info, "all": dict(raw, **(raws.get("raw") or {})), "r": r, "free": free}
            what = "every ball out" if out else "a low-priority ball stays in"
        _say("one more: nearby count, R %g, %d of %d balls free: %s (%.0f s)" % (r, free, len(ref["raw"]), what, now(P) - t0))
        if out:
            break
    rec["seconds"] = round(now(P) - t0, 1)
    return out, rec


CORNER_GIVE = 1         # issue 299: a one-more question may leave this many low-priority balls without a held corner site


def _one_more(P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, state, lane_pre=None):
    """Issue 252, [caps] one_more: while a part type is short, the placing model once more with every part as placed
    pinned but those within ONE_MORE_R pitches of the short types' candidates (each radius in turn), one part more in
    all, no holds but the corner rows (place(one_more=); issue 299: CORNER_GIVE of them may give, the count says whether
    that ball gets out all the same; one it leaves holds its corner from then on), the step-2 rows lazily, then the lanes step; kept only when its
    count (issue 299: _near_count against the last state counted with every ball out, first the one given; where that
    finds nothing assign, then one strict low-priority count at the back-off's limit, no retry) is proven and leaves no ball,
    high- or low-priority, out; else that state stays (no count of the state before: a ball it leaves is the
    back-off's).
    The question has the lanes as choices again (lane_pre, the lanes before the first placing model: J5 had them
    fixed as that model laid them, and C92 had no room at any radius); a state not kept puts the lanes back as they were.
    Issue 299: the rows a refused answer leaves (ways, blocks, lanes) are guesses about that answer: they end with the state
    they were asked from; the corner rows after a kept state are the via sites of its own count. The last state's count
    stays on B._counted for the back-off.
    -> (state, record)."""
    placed, pinfo, plan, chosen, held = state
    keep_objs = {"_small": getattr(B, "_small", None), "_lane_record": getattr(B, "_lane_record", None)}
    post = _lane_snap(B) if lane_pre is not None else None
    is_out = lambda r, n: bool((r or {}).get(n, {}).get("layer") or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
    pitch = min(B.px, B.py)
    rec = []

    def judge(placed_, plan_, chosen_, row):
        """the count of a state: (high-priority balls left, low-priority balls left, proven, its raw), row["count"] how; one
        that leaves no ball is `new` (_counted)"""
        t_c, new[0] = now(P), None
        B.cap_fix = cap_fix(C, chosen_)
        if B._counted is not None:
            near_, asked = _near_count(P, B, share, C, placed_, plan_, chosen_, B._counted, want, lows)
            row["count"] = dict(asked, how="nearby", R=near_["r"], free=near_["free"]) if near_ else {"how": "full", "nearby": asked}
            if near_:
                new[0] = _counted(B, chosen_, placed_, near_["raw"], near_["info"], near_["all"])
                return [], [], True, near_["all"]
        else:
            row["count"] = {"how": "full"}
        try:
            got_ = full(placed_, plan_)
        finally:
            row["count"]["seconds"] = round(now(P) - t_c, 1)
        hl_, ll_, proven_, raw_c, cnt, whole = got_
        if proven_ and not hl_ and not ll_:
            new[0] = _counted(B, chosen_, placed_, raw_c, cnt, whole)
        return hl_, ll_, proven_, whole

    def full(placed_, plan_):
        raw_c, cnt = assign(P, B, share, set(placed_), limit, True, plan_)
        high_left = sorted(n for n in want if not is_out(raw_c, n))
        if not lows:
            return high_left, [], True, raw_c, cnt, raw_c
        n0 = len(getattr(B, "_low_stats", None) or [])
        raws_ = {}
        g = _low_soft(P, B, share, glim, placed_, plan_, raw_c, cnt.get("ties", []), raws=raws_, retry=False)
        st_ = (getattr(B, "_low_stats", None) or [])[n0:]
        proven = g is not None and bool(st_) and bool(st_[-1].get("proven"))
        return high_left, sorted(set(lows) - (g or set())), proven, raw_c, cnt, dict(raw_c or {}, **(raws_.get("raw") or {}))
    ref = lambda k: C.types[C.cands[k]["type"]]["refs"][0]

    def rows_for(X, chosen0, chosen1, raw_, lane_of):
        """issue 252: after a 64 that lost X: (1) X's own way (one of its sites free) unless the 64 had one free, (2) the
        changed parts that touch X's sites or the first two steps of its lane (else those within 2 pitches): not all"""
        bx = B.balls[X]
        site_free = []
        for s_ in bx.sites:
            closed = any((C.cands[k]["forbid"].get(tuple(s_)) is not None and bx.net not in C.cands[k]["forbid"][tuple(s_)])
                         for k in chosen1)
            taken = any(r and r.get("site") and tuple(r["site"]) == tuple(s_) and n != X and B.balls[n].net != bx.net
                        for n, r in (raw_ or {}).items() if n in B.balls)
            site_free.append(not closed and not taken)
        out = {"ball": X, "site_free": site_free}
        way = not any(site_free) and bool(bx.sites)
        changed = sorted(set(chosen1) - set(chosen0))
        lr = ((lane_of or {}).get("balls") or {}).get(X) or {}
        lane_e = set()
        if lr.get("nodes") and lr.get("layer") == C.layer:
            nd = [tuple(q) for q in lr["nodes"][:3]]
            lane_e = {(min(p_, q_), max(p_, q_)) for p_, q_ in zip(nd, nd[1:])}
        touch = [k for k in changed if any(C.cands[k]["forbid"].get(tuple(s_)) is not None for s_ in bx.sites)
                 or (lane_e and set(map(tuple, C.cands[k].get("edges") or ())) & lane_e)]
        if not touch:
            bxy = B.xy(bx.c, bx.r)
            touch = [k for k in changed if math.hypot(C.cands[k]["centre"][0] - bxy[0], C.cands[k]["centre"][1] - bxy[1]) <= 2 * pitch + 1e-9]
            out["widened"] = True
        lane = bool(bx.small) and not lr.get("nodes")             # its lane not laid in that answer
        out.update(way=way, lane=lane, block=[ref(k) for k in touch])
        return way, touch, lane, out
    new, B._counted = [None], None
    while True:
        ways, blocks, lanes_ = [], [], []
        n_t = collections.Counter(C.cands[k]["type"] for k in chosen)
        short = [t for t, T in enumerate(C.types) if n_t[t] < len(T["refs"]) and any(k not in banned for k in T["cands"])]
        if not short:
            break
        _say("one more: %d parts, short %s" % (len(chosen), ", ".join(C.types[t]["refs"][0] for t in short)))
        cen = [C.cands[k]["centre"] for t in short for k in C.types[t]["cands"] if k not in banned]
        if not rec:                                          # the state given: the back-off's first count, made here
            t_, row = now(P), {}
            hl, ll, proven, _ = judge(placed, plan, chosen, row)
            B._counted = new[0]
            _say("one more: the %d parts' own count: %s (%.0f s)" % (len(chosen), "every ball out" if B._counted else
                 "%s left%s: no nearby count" % (", ".join(hl + ll) or "none", "" if proven else ", not proven"), now(P) - t_))
        got = None
        for R in ONE_MORE_R:
            reach = R * pitch + 1e-9
            near = {k for k, c in enumerate(C.cands) if k not in banned and
                    min(math.hypot(c["centre"][0] - a, c["centre"][1] - b) for a, b in cen) <= reach}
            for rnd in range(ONE_MORE_ROUNDS):
                t_ = now(P)
                if lane_pre is not None:
                    _lane_put(B, lane_pre)
                _say("one more: R %g round %d, %d candidates free, %d parts, one more asked (%d way rows, %d block rows, lanes %s)" % (
                    R, rnd, len(near), len(chosen), len(ways), len(blocks), lanes_))
                pl, pi = place(P, B, share, ONE_MORE_TIME, C, banned, keep=(placed0, pinfo0),
                               one_more={"chosen": set(chosen), "near": near, "total": len(chosen) + 1, "ways": list(ways),
                                         "blocks": [list(b_) for b_ in blocks], "lanes": list(lanes_)})
                r_ = _take(pl, pi, None)
                row = {"R": R, "round": rnd, "free": len(near), "parts": None if r_ is None else len(r_[3]),
                       "status": pi.get("status"), "seconds": round(now(P) - t_, 1)}
                if r_ is None or len(r_[3]) <= len(chosen):
                    cut = (pi.get("lazy") or {}).get("fixed", 0)
                    if r_ is not None and cut:               # (found, but step 2 refused it to the end)
                        row["refused"] = len(r_[3]) + cut
                    _say("one more: R %g round %d: %s (%s, %.0f s)" % (R, rnd, "no solution" if "refused" not in row else
                         "found %d parts, step 2 refused them to the last round and %d taken out" % (row["refused"], cut), pi.get("status"), now(P) - t_))
                    rec.append(row)
                    if post is not None:
                        _lane_put(B, post, keep_objs)
                    break                                    # (the next radius)
                gave = pi.get("corner_gave") or []
                _say("one more: R %g round %d: %d parts in %.0f s%s; the count" % (R, rnd, len(r_[3]), now(P) - t_, ", no corner held for %s" % ", ".join(
                    "%s (%s)" % (n, B.balls[n].net) for n in gave) if gave else ""))
                hl, ll, proven, raw_ = judge(r_[0], r_[2], r_[3], row)
                lane_now = copy.deepcopy(getattr(B, "_small", None))     # (the answer's lanes, for the rows)
                row.update(high_left=hl, low_left=ll, proven=proven, corner_gave=gave, seconds=round(now(P) - t_, 1),
                           added=[ref(k) for k in sorted(set(r_[3]) - set(chosen))],
                           removed=[ref(k) for k in sorted(set(chosen) - set(r_[3]))])
                ok = proven and not hl and not ll
                if ok:
                    rec.append(row)
                    _say("one more: R %g round %d: kept, %d parts" % (R, rnd, len(r_[3])))
                    got, B._counted = r_, new[0]
                    if lows and getattr(B, "_wayout", None):
                        B._wayout = dict(B._wayout, low=sorted(n for n in lows if (B._counted["raw"].get(n) or {}).get("layer") and B._counted["raw"][n].get("site")))
                    if post is not None:                     # (the lanes as this question laid them, kept)
                        post = _lane_snap(B)
                        _lane_put(B, post, keep_objs)
                    break
                if post is not None:
                    _lane_put(B, post, keep_objs)
                if not proven:
                    rec.append(row)
                    _say("one more: R %g round %d: the count not proven: the next radius" % (R, rnd))
                    break
                added_rows = []
                n_rows = (len(ways), len(blocks), len(lanes_))
                for X in hl + ll:
                    way, touch, lane, why = rows_for(X, chosen, r_[3], raw_, lane_now)
                    if (way or X in gave) and X not in ways:
                        ways.append(X)
                    if lane and X not in lanes_:
                        lanes_.append(X)
                    if touch and tuple(sorted(touch)) not in {tuple(sorted(b_)) for b_ in blocks}:
                        blocks.append(sorted(touch))
                    added_rows.append(why)
                row["rows"] = added_rows
                rec.append(row)
                _say("one more: R %g round %d: left %s; rows %s" % (R, rnd, ", ".join(hl + ll), added_rows))
                if (len(ways), len(blocks), len(lanes_)) == n_rows:     # (nothing new to ask with: the next radius)
                    break
            if got is not None:
                break
        if got is None:
            break
        placed, pinfo, plan, chosen, held = got
    B.cap_fix = cap_fix(C, chosen)
    return (placed, pinfo, plan, chosen, held), rec


CONFLICT_BUDGET = 4.0    # issue 299: the search for the part that makes the count impossible, in [solve] cap_time units


def _conflict(P, parts, without, budget):
    """Issue 299: the first of `parts` with which taken away the count has a solution (without(k)), or None: none has, or
    the search spent its budget (nominal seconds, now(P); said in the log)."""
    t0 = now(P)
    for i, k in enumerate(parts):
        if now(P) - t0 >= budget:
            _say("the part that makes the count impossible: not found in %.0f s, %d of %d parts tried" % (budget, i, len(parts)))
            return None
        if without(k):
            return k
    return None


def _take(placed_, pinfo_, fallback):
    """A placing model's result as the back-off keeps it: (placed, pinfo less "caps" / "_held", plan, chosen, held),
    or `fallback` when it found no solution."""
    ch = pinfo_.pop("caps", [])
    hd = pinfo_.pop("_held", set())
    if "objective" not in pinfo_:
        return fallback
    pl = {"cover": set(pinfo_["cover"]), "target": dict(pinfo_["vias"])} if "cover" in pinfo_ else None
    return placed_, pinfo_, pl, ch, hd


def _lane_give_seconds(P, B):
    """Issue 249 (fix 1): with lanes = "choose" the seconds (nominal with limit = "nodes") the lanes' give-way counts have
    spent so far: they have their own budgets (LANE_GIVE_HIGH, LANE_GIVE_LOW) and the parts' back-off rounds leave them
    out of theirs (LOCAL_BUDGET; on a full run's dump four low-priority balls at about 225 s each used
    that up and no parts round ran). Otherwise 0 (as before)."""
    if P.solve.get("lanes") != "choose":
        return 0.0
    return sum(B.__dict__.get(k_, {}).get("seconds", 0.0) for k_ in ("_lane_gave", "_lane_gave_low"))


def _caps_loop(P, B, share, limit, C, placed0, pinfo0, want, base_raw, base_info, t0, base, lows, gbase, gstat0,
               via_need, keep_exit, placed, pinfo, plan, chosen, held, first, pre, pre_steps, widened):
    """_caps_path's back-off rounds, the parts that give way and the record, from the first placing model's result on
    (split off where the dump "rounds" stands, issue 232 neighbours: a replay starts here with C built again and the
    widened types widened again). -> as _caps_path."""
    is_out = lambda r, n: bool((r or {}).get(n, {}).get("layer") or ((r or {}).get(n, {}).get("site") and B.balls[n].kind == "via"))
    t_cap = data.cap_time(P, limit)
    glim = min(limit, LOW_TIME * t_cap)                      # issue 186: the low-priority counts
    take = _take
    banned, ban_for, given, rounds = set(keep_exit), {}, {}, []
    seen, blame = collections.Counter(), {}                  # (ball, type) culprits so far; ball -> the last culprit type
    seen_k = {}                                              # (ball, type) -> the last culprit candidate
    unresolved = set()                                       # low-priority balls whose culprit search found none
    dropped = {}                                             # issue 220: type -> the balls a part of it was banned for
    # issue 228: the "local" back-off's budget is its own rounds' time, from here: counted from t0 it included the first
    # placing model (240 s of 360 on the RK3568 copy, issue 226 r2), and a lost ball's part then gave way untried
    t_b = now(P)                                         # (issue 245: now(), t0 from _caps: nominal with "nodes")
    l_b = _lane_give_seconds(P, B)                           # issue 249 (fix 1)
    for rnd in range(P.caps["rounds"] + 1):
        B.cap_fix = cap_fix(C, chosen)
        same = _counted_same(B, chosen, placed)              # issue 299: the count _one_more made of just this
        raw_c, counted = (same["high"], dict(same["info"])) if same else assign(P, B, share, set(placed), limit, True, plan)
        raw_c, counted = _second((raw_c, counted), lambda: assign(P, B, share, set(placed), limit, True, plan, presolve=False),
                                 "the count with the parts")
        if raw_c is None and P.solve.get("lanes") == "choose":
            raw_c, counted = _best_without(P, B, lambda: assign(P, B, share, set(placed), limit, True, plan))
        if raw_c is None and (counted or {}).get("status") == 2 and chosen and rnd < P.caps["rounds"]:
            # issue 299: the count has no solution with the parts at all (proven, not its time limit): their settled
            # geometry (parts.realise), known only after the placing, closes a site another part's via needs (the RK3568
            # copy's DRAM B, two parts in a corner). The part whose removal alone makes the count solvable is banned and
            # the placing model solved again with every other part held
            def without(k):
                B.cap_fix = cap_fix(C, [j for j in chosen if j != k])
                return assign(P, B, share, set(placed), limit, True, plan)[0] is not None
            cul = _conflict(P, sorted(chosen, key=lambda k: (cap_weight(C, k), C.cands[k]["cost"], k)), without, CONFLICT_BUDGET * t_cap)
            B.cap_fix = cap_fix(C, chosen)
            if cul is not None:
                refs_ = cap_refs(C, chosen)
                banned.add(cul)
                others = [k for k in chosen if k != cul]
                placed2, pinfo2 = place(P, B, share, min(t_cap, ROUND_TIME), C, banned, keep=(placed0, pinfo0), fix=others, quick=True)
                placed, pinfo, plan, chosen, held = take(placed2, pinfo2, (placed, pinfo, plan, others, held))
                rounds.append({"round": rnd, "placed": len(chosen), "out": None, "of": len(base), "lost": [],
                               "conflict": refs_.get(cul, str(cul)), "after": len(chosen), "clash": counted.get("clash")})
                continue
        if raw_c is None:
            _handed(B, None, counted, "the count with the parts")
        got = {n for n in want if is_out(raw_c, n)}
        lost = sorted(base - got, key=lambda n: (B.balls[n].r, B.balls[n].c))
        gave_l = _lanes_give(P, B, lost, lambda X: is_out(assign(P, B, share, set(placed), limit, True, plan)[0], X),
                             "a high-priority ball lost with the parts placed") if lost else []
        if gave_l:                                           # issue 211: a best-effort lane gave way, not a part
            raw_c, counted = assign(P, B, share, set(placed), limit, True, plan)
            got = {n for n in want if is_out(raw_c, n)}
            lost = sorted(base - got, key=lambda n: (B.balls[n].r, B.balls[n].c))
        row = {"round": rnd, "placed": len(chosen), "out": len(got), "of": len(base), "lost": lost,
               "place": first if rnd == 0 else {}, "count": {k: counted[k] for k in ("status", "seconds")}}
        glost = []
        if not lost and lows:
            gout = set(lows) if same else _low_count(P, B, share, glim, placed, plan, raw_c, counted.get("ties", []))
            if gout is None:
                row["low"] = {"unknown": True}
            else:
                glost = sorted(gbase - gout, key=lambda n: (B.balls[n].r, B.balls[n].c))
                row["low"] = {"out": len(gout), "of": len(gbase), "lost": glost}
        if gave_l:
            row["lanes_gave"] = gave_l
        rounds.append(row)
        if getattr(B, "_lane_record", None) is not None:
            _say("parts round %s: %s" % (rnd, {k: row[k] for k in ("placed", "out", "of", "lost", "low") if k in row}))
        glost = [n for n in glost if n not in unresolved]    # a low-priority ball no part keeps out: left to its level
        # (issue 251: no lane gives way here for a low-priority ball: _low_count counted it with the best-effort lanes
        # released, and the low-priority level chooses them)
        X = lost[0] if lost else (glost[0] if glost else None)
        spent = now(P) - t_b - (_lane_give_seconds(P, B) - l_b)
        if X is None or rnd == P.caps["rounds"] or spent >= LOCAL_BUDGET * t_cap:
            if X is not None and rnd < P.caps["rounds"]:
                row["budget"] = True                         # out of time: the nearest parts give way below
                _trace("clock back-off: %.0f s spent at round %d" % (spent, rnd))
            break
        t_r = time.time()
        refs = cap_refs(C, chosen)
        culprit, tests, listed = _culprit(P, B, share, limit, C, chosen, placed, plan, X, base_raw, not lost, counted.get("ties", []), is_out)
        row.update(ball=X, tests=tests, listed=[refs.get(k) for k in listed])
        if not culprit and not lost:                         # a low-priority ball no part brings back (K179): noted only
            unresolved.add(X)
            row["unresolved"] = True
            continue
        if not culprit:                                      # none found: the nearest placed one
            if not listed:
                break
            culprit = listed[:1]
            row["nearest"] = True
        row.update(culprit=[refs.get(k) for k in culprit], banned=sorted(culprit))
        ban = set(culprit)
        r_ = base_raw.get(X) or {}
        rest = [k for k in chosen if k not in ban]
        usable, closes = _usable(B, C, X, rest, r_.get("layer") == C.layer)
        for k in culprit:                                    # the same type again for the same ball: every candidate of
            t_ = C.cands[k]["type"]                          # that type that closes every site X can still use (issue
            blame[X] = t_                                    # 220; K178 before: what the two culprits both closed)
            if seen[X, t_] and usable:
                for j in C.types[t_]["cands"]:
                    if j not in banned and all(closes(j, q) for q in usable):
                        ban.add(j)
                row["escalated"] = len(ban) - len(culprit)
            seen[X, t_] += 1
            seen_k[X, t_] = k
        banned |= ban
        for k in ban:
            ban_for.setdefault(k, X)
        others = [k for k in chosen if k not in ban]
        n_was = collections.Counter(C.cands[k]["type"] for k in chosen)
        placed2, pinfo2, near = _round_place(P, B, share, t_cap, C, banned, placed0, pinfo0, others, X, culprit)
        # ("local": one count with the others held, nothing more)
        placed, pinfo, plan, chosen, held = take(placed2, pinfo2, (placed, pinfo, plan, others, held))
        if near is not None:                                 # issue 232 neighbours: the parts near the ball were free to move
            row.update(near=near, moved=_moved(C, others, chosen) if near["kept"] else [])
        n_now = collections.Counter(C.cands[k]["type"] for k in chosen)
        for t_, n_ in sorted(n_was.items()):                 # issue 220: a part no longer placed because of the ban
            dropped.setdefault(t_, []).extend([X] * max(0, n_ - n_now[t_]))
        row["after"] = len(chosen)
        row["seconds"] = round(time.time() - t_r, 1)
    for which in ("high", "low"):                    # still short after the rounds: give way, nearest first
        while chosen:
            if _counted_same(B, chosen, placed):
                break
            B.cap_fix = cap_fix(C, chosen)
            raw_c, counted = assign(P, B, share, set(placed), limit, True, plan)
            lost = sorted(base - {n for n in want if is_out(raw_c, n)})
            if which == "low" and not lost and lows:   # only a low-priority ball a culprit was found for
                gout = _low_count(P, B, share, glim, placed, plan, raw_c, counted.get("ties", []))
                # (issue 232, K323: a pair's ball too, culprit found or not: a pair as a unit ranks above every part)
                in_pair = {n for pq in B.pairs if pair_strict(B, *pq) for n in pq}
                lost = [] if gout is None else sorted(n for n in gbase - gout if n in blame or n in in_pair)
            elif which == "low":
                lost = []
            if not lost:
                break
            if which == "high" and _lanes_give(P, B, lost, lambda X: is_out(assign(P, B, share, set(placed), limit, True, plan)[0], X),
                                               "a high-priority ball lost with the parts placed"):
                continue
            bx, by = B.xy(B.balls[lost[0]].c, B.balls[lost[0]].r)
            pool = [j for j in chosen if C.cands[j]["type"] == blame.get(lost[0])] or chosen     # its culprit's type first
            k = min(pool, key=lambda k: (cap_weight(C, k), math.hypot(C.cands[k]["centre"][0] - bx, C.cands[k]["centre"][1] - by), k))
            chosen = [j for j in chosen if j != k]
            given[k] = lost[0]
            rounds.append({"round": "give", "placed": len(chosen), "out": None, "of": len(base), "gave": lost[0]})
    if P.solve.get("lanes") == "choose" and getattr(B, "_lane_layouts", None):    # issue 251: the refill after level 3
        B._refill_ctx = {"limit": limit, "t_cap": t_cap, "chosen": list(chosen), "placed0": placed0, "pinfo0": pinfo0}
    B.cap_fix = cap_fix(C, chosen)
    same = _counted_same(B, chosen, placed)
    raw_c, counted = (same["high"], dict(same["info"])) if same else assign(P, B, share, set(placed), limit, True, plan)
    B._counted = None
    got = {n for n in want if is_out(raw_c, n)}
    for r_ in rounds:
        if r_["round"] == "give" or "conflict" in r_:        # (issue 299: a part's conflict round too)
            r_["out"] = len(got)
    by_type = collections.Counter(C.cands[k]["type"] for k in ban_for)
    rec = {"baseline": {"out": len(base), "status": base_info["status"], "seconds": base_info["seconds"]}, "rounds": rounds,
           "chosen": sorted(chosen), "given": {str(k): n for k, n in sorted(given.items())}, "banned": len(banned),
           "ban_for": {str(k): n for k, n in sorted(ban_for.items())}, "held": sorted([list(s), net] for s, net in held),
           "backoff": "local", "keep_exit": {str(k): n for k, n in sorted(keep_exit.items())},
           "dropped": {str(t): ns for t, ns in sorted(dropped.items()) if ns},
           "tried_type": {str(t): n for t, n in sorted(by_type.items())}}
    if lows:
        rec["low"] = {"baseline": len(gbase)}
        if gstat0 is not None:                               # issue 232 round 3: that count's status, seconds, retry
            rec["low"]["count"] = gstat0
    if getattr(B, "_low_unknown", False):                  # issue 228 (round 4 follow-up): [solve] unknown = "go"
        rec["low"] = {"unknown": True, "at": list(getattr(B, "_low_unknown_at", None) or [])}     # issue 251: where
    rec["bound"] = {"count": first.get("caps_bound", pre["count"]), "proven": bool(first.get("caps_proven")), "before_widening": pre}
    rec["tried"] = {}
    if getattr(B, "_one_more", None) is not None:           # issue 259: [caps] one_more's questions, for the product
        rec["one_more"] = one_more_record(B._one_more)
    rec["first_steps"] = pre_steps                           # issue 228 (the log only)
    if via_need is not None:
        rec["via_need"] = via_need
    rec["alone"] = _alone(P, B, share, t_cap, C, chosen, banned, placed0, pinfo0)
    rec["widened"] = widened
    if getattr(B, "_refill_rec", None) is not None:          # issue 249
        rec["refill"] = B._refill_rec
        B._refill_rec = None
    rec["seconds"] = round(now(P) - t0, 1)
    B.cap_fix = cap_fix(C, chosen)
    return placed, pinfo, plan, raw_c, counted, rec


WIDEN_PASSES = 2        # issue 186: passes of unpruning the types left short (and their neighbours)
WIDEN_MAX = 3           # issue 186: no further pass once the candidates are this many times what the build gave


def _widen(P, B, share, t_cap, C, placed0, pinfo0, placed, pinfo, banned=frozenset()):
    """Issue 186, [caps] solve = "count": the types the placing model left short get every candidate ([caps] prune
    no longer applies to them: caps.widen), with the other types of their rails; a second pass also the types of the
    placed capacitors whose squares meet a candidate of a short type. Each pass solves the placing model again from
    the last solution (warm) and keeps it when it places no fewer. -> placed, pinfo, [{"types", "new", "placed",
    "bound"}] per pass."""
    out = []
    done = set()
    n0 = len(C.cands)
    for p_ in range(WIDEN_PASSES):
        chosen = pinfo["caps"]
        n_of = collections.Counter(C.cands[k]["type"] for k in chosen)
        short = [t for t, T in enumerate(C.types) if T["cands"] and n_of[t] < len(T["refs"])]
        if not short:
            break
        todo = set(short)
        if p_:                                               # then their rails' other types and the placed ones in the way
            rails = {C.types[t]["rail"] for t in short}
            cells = {c for t in short for k in C.types[t]["cands"] for c in C.cands[k]["cells"]}
            todo |= {t for t, T in enumerate(C.types) if T["rail"] in rails}
            todo |= {C.cands[k]["type"] for k in chosen if cells & set(C.cands[k]["cells"])}
        todo = sorted(t for t in todo - done if C.types[t]["cands"])
        if not todo or len(C.cands) > WIDEN_MAX * n0:
            break
        done |= set(todo)
        t0 = time.time()
        new = sum(caps.widen(C, t) for t in todo)
        secs = round(time.time() - t0, 1)
        if os.environ.get("FANOUT_TRACE"):
            print("widen pass %d: types %s, %d new candidates in %.1f s (now %d)" % (p_, todo, new, secs, len(C.cands)),
                  file=sys.stderr, flush=True)
        if not new:
            out.append({"types": todo, "new": 0, "seconds": secs})
            break
        placed2, pinfo2 = place(P, B, share, t_cap, C, set(banned), keep=(placed0, pinfo0), warm=[k for k in chosen if k not in banned])
        got = len(pinfo2.get("caps", [])) if "objective" in pinfo2 else -1
        out.append({"types": todo, "new": new, "seconds": secs, "placed": got, "bound": pinfo2.get("caps_bound"),
                    "proven": pinfo2.get("caps_proven")})
        if got >= len(chosen):
            placed, pinfo = placed2, pinfo2
    return placed, pinfo, out


ALONE_BUDGET = 180.0    # issue 186: seconds of all the "alone" counts together
MOVE_TRIES = 3          # issue 186: the other positions a part tries before it gives way to a ball


def _alone(P, B, share, t_cap, C, chosen, banned, placed0, pinfo0):
    """Issue 186: each type with parts not placed, by itself: the placing model with only its candidates (the banned
    ones left out), the supply vias held as before (the count only, ALONE_BUDGET for all). -> {type index: how many of
    it fit with no other capacitor, None when not judged}."""
    out = {}
    t0 = now(P)                                              # (issue 245: nominal seconds with [solve] limit = "nodes")
    for t_i, T in enumerate(C.types):
        if not T["cands"] or sum(1 for k in chosen if C.cands[k]["type"] == t_i) >= len(T["refs"]):
            continue
        mine = set(T["cands"])
        ban = set(banned) | {k for k in range(len(C.cands)) if k not in mine}
        if now(P) - t0 > min(ALONE_BUDGET, t_cap):           # issue 186: out of time, not judged
            _trace("clock alone: %.0f s spent, type %d not judged" % (now(P) - t0, t_i))
            out[str(t_i)] = None
            continue
        _, pinfo = place(P, B, share, min(t_cap, WARM_TIME), C, ban, keep=(placed0, pinfo0), quick=True)
        out[str(t_i)] = len(pinfo.get("caps", [])) if "objective" in pinfo else None
    return out


def main(argv):
    if len(argv) < 1 or "--raw" not in argv:
        print(__doc__)
        return 2
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    P = data.load(argv[0], opt("--fan"))
    if opt("--time"):
        P.solve["time"] = float(opt("--time"))
    mode = opt("--share", P.share["mode"])
    only = opt("--bga").split(",") if opt("--bga") else None          # issue 291: the BGAs to solve (assign checked them)
    if opt("--progress"):                                    # issue 301: the progress file (this process only)
        progress.start(opt("--progress"))
    if opt("--stages"):                                      # issue 310: the state after each stage; --from: read some
        refs = [r for r in P.bgas if only is None or r in only]
        stages.start(sys.modules[__name__], opt("--stages"), stages.parse(opt("--from"), refs) if opt("--from") else {},
                     opt("--state", ""), (opt("--accept") or "").split(",") if opt("--accept") else (),
                     {"share": mode, "time": float(P.solve["time"]), "capacity": "--capacity" in argv})
    out = {}
    for ref, B in P.bgas.items():
        if only is not None and ref not in only:
            continue
        h0 = len(SAFETY_HITS)
        stages.begin(P, B)
        progress.bga(ref, stages.first(B))
        out[ref] = solve_bga(P, B, mode, float(P.solve["time"]), "--capacity" in argv)
        h0 = stages.ended(ref, out[ref], h0)
        if nodes_mode(P):                                    # issue 245: the solves the time safety stopped (none: the
            out[ref]["limit"] = {"mode": "nodes", "safety": SAFETY_HITS[h0:]}        # run repeats)
    with open(opt("--raw"), "w", encoding="utf-8") as f:
        json.dump({"capacity": "--capacity" in argv, "share_mode": mode, "time": P.solve["time"], "bga": out}, f)
    progress.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
