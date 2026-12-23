"""From the solver's raw result to the product of planning.fanout.assign, its own check and the report. Pure Python.

    build(P, raw)        -> the product (a dict; assign.py writes it as fan_assign.json)
    verify(P, product)   -> [problems]: the product recomputed against the problem, without the solver: every via at
                            a corner of its ball, outside the power channels, inside its block, one net per site and
                            no more balls on it than sharing allows; pinned items as pinned; every path from its ball
                            or via, step by step to a rim node of an allowed side; no strip over its capacity; no
                            pad-layer track over a via; pairs on one layer and out by one side; the lists and totals
                            as counted. Issue 153: per_via on the vias of a [[plane]] net, each of its balls with a
                            via or within reach over the chosen ties (else listed), the ties between orthogonal
                            neighbours of such a net, no pad-layer track through a tie's strip, no via of another net
                            at a tie's sides, the plane numbers, the soft channels' and reserved rectangles' lists
    report(P, product)   -> the text report (fan_assign.txt)

The product (coordinates in mm relative to the BGA centre, x to the east, y to the south, the part as placed):

    {"tool", "version", "share_mode", "capacity",
     "bga": {ref: {"pitch", "cols", "rows", "pad_layer", "layers", "rules", "caps", "centre" (local board mm; for a core block's fan.toml the block's coordinates, issue 71),
                   "solve": {"status", "share", "out", "bound_out", "passes",
                             "kept": "count" | "cost" (which of the two solves the assignment is from)},
                   "balls": {name: {"net", "kind", "pos", "ring", "group", "pin",
                                    "via": {"site", "corner", "pos"} | null,     # shared: the same site at two balls
                                    "layer": the layer it leaves on | null,
                                    "nodes": the graph nodes of its path (pad layer: via sites [i, j]; other layers:
                                             lattice points [c, r], -1 and cols / rows are the rim),
                                    "path": the same as points, "lanes": per step [m, n] = the m-th of the n
                                             tracks in that strip, all flows together (0 = the northern or western
                                             one; embed below),
                                    "exit": {"side", "pos"}}},     # pos: the model's estimate (the sink's node and
                                             the track's place among those ending there); the drawn track end is the
                                             geometry step's (fan_geom.json)
                   "vias": [{"site", "pos", "net", "balls", "role"}], "shared": [...], "left": [...], "no_via": [...],
                   "boundary": [...], "channels": [...], "pins": {...}, "totals": {...},
                   "crossings": [{"layer", "node", "pos", "balls"}]   tracks of two flows that cross and could not
                                    change tails (each flow leaves by a side the other may not use): listed, and the
                                    geometry step does not draw them,
                   "groups": {name: {"stubs": [{"ball", "net", "layer", "side", "pos"}] clockwise round the BGA,
                                     "order", "wanted", "inversions", "swaps": [{"ball", "net", "takes"}],
                                     "inversions_after"}}}}}

Issue 153, only for a BGA whose fan.toml uses any of it (else the product is as before, byte for byte): a ball's kind
may be "via" (via-only: out when it has its via, no layer) or "low" (issue 234: a low-priority ball, fan.toml
[bga.<ref>.low] or no net under unconnected = "low"; solved after the others; one without a net is never drawn); a ball of a [[bga.<ref>.plane]] net has "steps" (0: its own dog-bone; 1, 2: ties to one
with a dog-bone; null: neither, listed in no_via); a via's role may be "via" or "low"; a soft channel has
"mode": "avoid" and "used" (its sites with a via); and

    "planes": {net: {"balls", "need" (issue 267: the balls that must have a via of their own, own_via / ratio), "own"
                     (the balls that have one: the net's distinct vias with an assigned dog-bone), "short" (need - own
                     when positive: listed, exit 1), "how" ("all" | "count" | "ratio" | "none"), "vias" (all its vias,
                     the parts' more vias too), "ratio" (balls per via), "per_via_max" / "reach" (the entry), "boned",
                     "tied" [balls],
                     "none" [balls], "per_via": {"1": vias with one ball, ...},
                     "rings": [[ring, balls, boned, tied, vias]] (1 = outermost; a via in the ring of the outermost
                              ball on it)}},
    "ties": [{"balls", "net"}] the ties the assignment chose (the geometry step must draw them),
    "own_via" (issue 267, for every net of a [[plane]] or [[track]] entry): {net: {"kind" ("plane" | "track"), "how",
    "balls", "need", "have", "short", "entries", "lacking": [{"ball", "why" ("shares": its via is credited to "with";
    "tied": on ties to "with"; "none": no via, no tie; "left": a small supply not out), "via" (the nearest via its
    shortest way on the pad layer reaches: ties pad to pad, then a dog-bone or the half-diagonal to a more or fill via),
    "via_kind" ("own" | "more" | "fill"), "through" [balls passed], "mm"}]}}. A ball has a via of its own when it can
    be matched to a via that carries its assigned dog-bone and is credited to no other ball (each via credited to the
    first of its balls by row and column; two balls on one via count once; a part's more via and a fill via never
    count). Recomputed after the fill (fill.apply); the product check recounts it; short > 0 is exit 1,
    "reserves": [{"net", "rect", "sites", "vias"}] each reserved rectangle, its sites and those holding its net's via,
    "outlines" (issue 223, with a [[block]] of issue 196): [{"net", "layer", "pieces", "area", "holes", "closed"}] each
    net's blocks on a layer as polygons, one per connected piece (planning.fanout.outline; "closed" the corners bridged
    and the steps / notches closed), totals "block_pieces" {"<layer> <net>": pieces},
    "blocks_closed" (issue 196 follow-up, with a [[block]] of issue 196): {"edges": {layer: lattice edges no track may
    take, in or beside a block}, "open": [{"net", "layer", "pinned"}] the blocks left open for a ball pinned to their
    layer}, "limit" (issue 245, with [solve] limit = "nodes"): {"mode": "nodes", "safety": [{"class", "limit", "seconds",
    "nodes"}] the solves the time safety stopped (empty: the same data give the same product)}, "route_cut" (issue 196
    follow-up, with [solve] route_time): [{"layer", "what": "rounds" (the rounds that
    redo a layer stopped, "after" that many) | "why_thin" | "why_split" (not asked, "ball")}], "neck_rounds" (issue 213,
    with a block's neck): the guard's rounds, model.solve_bga, "cells" (issue 220 round 3): [{"round", "stuck": {layer:
    [[node, limit]]} cells the paths could not draw at the soft price, "jams": {layer: [[node, tracks]]} still not
    drawn, "score", "kept"}] (model._solve_bga), "frozen" (issue 299): level 1's signals as laid and frozen ({"balls": {ball:
    {"site", "layer", "nodes"}}, "units", "lost", "crossings" and "undrawn" (what its paths left wrong: [{"layer", "node",
    "balls"}], cells of its tracks alone the geometry step cannot draw)}; the check holds the product to it),
    "totals": {... "via", "via_out", "low", "low_out"}

Issue 76, only for a BGA with [[bga.<ref>.cap]] entries: "capacitors" (the key "caps" is the strip capacities):
{"layer", "side", "placed": [{"ref", "lib", "rail", "gnd", "pos" (the footprint's origin), "theta", "centre", "court",
"ring" (reaches into the outer [caps] signal_rings rings), "far", "dist" (rail pad to the nearest ball of its rail),
"stub" (mm), "width", "rail_pad" / "gnd_pad": {"num", "net", "box", "site", "via", "balls" (on that via), "kind" (in /
touch / stub), "path", "len"}}], "not": [{"ref", "why" (site / via / room / ball / time), "text", "ball", "frozen" and "frozen_by"
(issue 299: the candidates the frozen signals left out, by what and by ball)}], "rails"
(per rail: wanted, placed, dist_median, dist_max, in, touch, stub, in_rings), "totals", "rounds" (the back-off),
"baseline" (the count without capacitors), "candidates", "banned", "values" ([caps])}; the product check holds each
pad joined to its via, no other net's via too near a pad or stub or inside a courtyard, no other net's path on that
layer under a courtyard, no two courtyards overlapping (`caps: ...`); the report lists them per rail.

Issue 178, only for a BGA with a [[track]] wide = "unit" entry: each such ball has "wide" (true: its track counted and
routed wide; false: narrow, with "thin": {"why": room / ball / time / cost / count, "balls"}; null: no track) and, when
joined, "join" (the ball whose via its track goes to and whose track it leaves with; it has no path of its own);
"small": {"balls", "out", "wide", "thin": [{"ball", "net", "layer", "why", "balls"}], "joined": [[lead, joined ball]],
"layers": {layer: balls}, "power": {power layer: [balls]} (for the copper step), "k": {net: the narrow tracks' room}}; the
product check counts a wide track k times in its strips, holds a join to its candidates (neighbours of one net, vias one
pitch apart, the lead out on that layer) and no path through a join's strip; the report lists the narrow ones with
their reasons and the joins.

Issue 160, only for a BGA with pairs: "pairs": [{"pair", "balls" [P, N], "layer", "side", "unit" (leaves as one unit),
"meet" (the node where its two tracks meet) / "meet_pos", "alone" [steps of P, N alone], "uncoupled" [the model's
estimate of the lone lengths, mm], "pitch" (the two exits' centre distance), "between" [balls whose exits lie between
them], "why" (not a unit: "left", "group" (not one line group), "join" (no node within join of both), "cross" (a
unit of it crossed another track or flipped when laid out), "room" (no
strip room for the unit: [cost] split paid))}], totals "pairs_unit"; the product check holds a unit's two tracks on
one path from its meeting node, side by side in every strip after it, its exits a pitch apart, its lone steps within
join. The report lists every pair.

Issue 161, every BGA: "edge": {"vias": [{"site", "pos", "net", "balls", "why": [{"ball", "others": [{"site", "by"}]}]}]
the vias on the outermost row of via sites, each with its balls' other sites and what holds each ("via ...", "track
...", "tie ...", "near via ..." (an outward via too near), null: nothing), "slots" (ring 1's), "blocked" / "behind"
(the rim / inner sites of those slots with a via), "outward" (the vias on outward sites), "ring2_via" {"high",
"low"} (ring 2's balls that leave from a via)}; a via on an outward site has the site [c, r, 0] (the lattice
point beyond its ball) and the corner N, E, S or W. The report lists them; the product check holds the outward vias
in the strips (model.py).

Issue 167, only with the new keys: with [cost] plane_via each [[plane]] net of "planes" also has "pieces", "largest"
(its balls joined on the pad layer by the chosen ties and shared vias) and "diagonal" (its diagonal ties); a diagonal
tie of "ties" has "site" (the via site it passes; the product check holds that site free of vias and pad-layer tracks,
one diagonal per site). With [cost] layer "solve.low" has "least": {"before", "after" ({"vias", "layers"}),
"status", "seconds", "kept": "least" | "count"} (the second solve with the count fixed).

Issue 196, only with its keys: a channel of mode "one_side" has "net", "sides" {side: [sites]}, "held" {side: [sites
with another net's via]}, "free" (the side kept free) and "left_beside" (balls left, or supplies without a via, with a
corner on the free side; the report says they fail); the product check fails a one-sided channel with other nets'
vias (the fill's too) on both sides. With a [[block]] that has `neck`, "power": [{"net", "layer", "neck", "vias",
"least", "via", "at", "between", "below", "median", "outside", "values", "tracks"}] (planning.fanout.neck, after the
fill; since the issue 196 follow-up the other nets' tracks on the block's layer cut it as its vias do, "tracks" the
ones with copper in it).

Issue 156, only for a BGA with low-priority balls (solved in two levels, model.py): "solve" also has "high": {"out", "of",
"bound"} (the first level: the high-priority balls as with unconnected = "skip") and "low": {"out", "of", "bound" (no
placement of the low-priority balls with the high-priority balls as they are gets more out), "proven", "status", "seconds", "left"
[the low-priority balls not out]}; "out" and "bound_out" are then the sums of the two. The report gives the two levels
apart and lists the low-priority balls left on a line of their own.

Issue 188, only with [solve] small_first: each small supply has "small": {"width" (its class width), "fixed" (the small
level gave its path), "thin" (the model's steps before its class width; null: thin to the edge)} and, joined,
"join" with "join_kind" ("ball": on its lead's via, no path; "via": its track to the lead's via); "small_first":
small_first_record (the level's solve, joins, classes, layers, power layers, thin starts, the low-priority balls it holds
back and by whom); "solve.kept" may be "small" (the level's own assignment). The product check (verify_small) holds no
other path through a small supply's lattice point and, from where the model turned it to its class width, no strip
it crosses with more vias than that width leaves room for (data.max_vias); a join on one via to a common corner of two
neighbours of a join = "ball" entry. The report lists them.
"""
import collections, functools, heapq, math

from Tools.KiCadDesignTools.planning.fanout import data, lanes, outline


VERSION = 2
ANG = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))        # N NE E SE S SW W NW, clockwise
SIDE_ANG = {"N": 0, "E": 2, "S": 4, "W": 6, "NE": 1, "ES": 3, "SW": 5, "NW": 7}


# ---------------------------------------------------------------------------------------------------- paths
def start_angle(B, L, name, n):
    """The diagonal (1, 3, 5, 7 = NE SE SW NW) from which a ball's track comes into node n: from its pad (pad layer)
    or its via."""
    b = B.balls[name]
    if L == B.pad_layer:
        return {(n[0], n[1] - 1): 1, (n[0], n[1]): 3, (n[0] - 1, n[1]): 5, (n[0] - 1, n[1] - 1): 7}[(b.c, b.r)]
    a = via_angle(n, b._site)
    return 1 if a is None else a                             # issue 206: a via on the node itself (nothing else passes it)


def via_angle(n, site):
    """The direction from which a track comes into the lattice point n of a layer that is not the pad layer from a via at
    `site`: a diagonal; a corridor midpoint beside the node (issue 226): that side (the corridor's strip there holds
    nothing else); None: the via stands on the point (issue 206)."""
    if len(site) == 3:
        return mid_angle(n, site) if site[2] else None
    return {(n[0] + 1, n[1]): 1, (n[0] + 1, n[1] + 1): 3, (n[0], n[1] + 1): 5, (n[0], n[1]): 7}[tuple(site)]


def mid_angle(n, site):
    """Issue 226: the direction (0 N, 2 E, 4 S, 6 W) from the lattice point n to the corridor midpoint `site` beside it."""
    x, y = data.mid_pos(site)
    return 2 if x > n[0] else 6 if x < n[0] else 4 if y > n[1] else 0


def _paths(B, L, cls, flow, sinks, starts, angles=None):
    """One layer, one flow class: the integral flow cut into one path per ball, no two crossing.

    flow: {(a, b): n} directed; sinks: {node: n}; starts: {ball: node}; angles (issue 160, a pair unit's flow):
    {name: the direction 0 .. 7 its start comes from} instead of the ball's pad or via. -> {ball: (nodes, lanes,
    sink slot)}."""
    here = collections.defaultdict(dict)                     # node -> {angle: ball}
    for name, n in starts.items():
        here[n][angles[name] if angles else start_angle(B, L, name, n)] = name
    nodes = set(here) | set(sinks)
    for a, b2 in flow:
        nodes |= {a, b2}
    match = {}
    for n in nodes:
        items = []                                           # clockwise round the node: ("in" | "out", key)
        for ang, (dx, dy) in enumerate(ANG):
            if ang % 2:
                if ang in here[n]:
                    items.append(("in", ("src", here[n][ang])))
            else:
                if ang in here[n]:                           # a unit that starts where a track comes in (issue 160)
                    items.append(("in", ("src", here[n][ang])))
                nb = (n[0] + dx, n[1] + dy)
                asc = ang in (0, 2)                          # lane 0 is the northern / western track of a strip
                if (n, nb) in flow:
                    k = flow[n, nb]
                    items += [("out", ("edge", n, nb, m)) for m in (range(k) if asc else range(k - 1, -1, -1))]
                if (nb, n) in flow:
                    k = flow[nb, n]
                    items += [("in", ("edge", nb, n, m)) for m in (range(k) if asc else range(k - 1, -1, -1))]
            if n in sinks and SIDE_ANG.get(_side_key(B, L, n)) == ang:
                items += [("out", ("sink", n, m)) for m in range(sinks[n])]
        stack = []
        for kind, key in items:
            if stack and stack[-1][0] != kind:
                k2, key2 = stack.pop()
                match[key if kind == "in" else key2] = key2 if kind == "in" else key
            else:
                stack.append((kind, key))
        if stack:
            raise ValueError("%s %s: flow not balanced at node %s" % (B.ref, L, n))
    out = {}
    for name, n in starts.items():
        key, path, lanes = ("src", name), [n], []
        while True:
            nxt = match[key]
            if nxt[0] == "sink":
                out[name] = (path, lanes, nxt[2])
                break
            _, a, b2, m = nxt
            path.append(b2)
            lanes.append([m, flow[a, b2]])
            key = nxt
            if len(path) > 4 * (B.ncol + B.nrow + 4) ** 2:
                raise ValueError("%s %s: a path of ball %s does not end" % (B.ref, L, name))
    return out


def crossing(a_in, a_out, b_in, b_out):
    """Two tracks through one node, each by the directions it comes from and leaves to (0 .. 7 = N NE E SE S SW W
    NW): do they cross? Tracks that share a direction (the same strip) are not judged here."""
    if len({a_in, a_out, b_in, b_out}) < 4:
        return False
    inside = lambda x: 0 < (x - a_in) % 8 < (a_out - a_in) % 8
    return inside(b_in) != inside(b_out)


def _cw(a, b):
    return (b - a) % 8


def trace(B, L, name, nodes, site):
    """A path as [(node, came, to)]: the direction (0 .. 7 = N NE E SE S SW W NW) it comes from and leaves to at each
    of its nodes. It comes from its ball (pad layer) or its via (`site`, the other layers) on a diagonal and leaves
    its last node, a rim node, outwards."""
    step = {(0, -1): 0, (1, 0): 2, (0, 1): 4, (-1, 0): 6}
    b = B.balls[name]
    n = nodes[0]
    if L == B.pad_layer:
        came = {(n[0], n[1] - 1): 1, (n[0], n[1]): 3, (n[0] - 1, n[1]): 5, (n[0] - 1, n[1] - 1): 7}[(b.c, b.r)]
    elif len(site) == 3 and site[2]:                         # issue 226: from a corridor midpoint, through that side
        came = mid_angle(n, tuple(site))
    elif len(site) == 3:                                     # issue 206: from a via on its first point, straight
        came = None
    else:
        came = {(n[0] + 1, n[1]): 1, (n[0] + 1, n[1] + 1): 3, (n[0], n[1] + 1): 5, (n[0], n[1]): 7}[tuple(site)]
    out = []
    for i, n in enumerate(nodes):
        to = step[nodes[i + 1][0] - n[0], nodes[i + 1][1] - n[1]] if i + 1 < len(nodes) else SIDE_ANG[_side_key(B, L, n)]
        out.append((n, (to + 4) % 8 if came is None else came, to))
        came = (to + 4) % 8
    return out


def _runs(tp, tq):
    """The maximal runs of nodes two paths share. -> [(ia, ib, ja, jb)]: P's indices ia <= ib and Q's indices at those
    two nodes (ja > jb: Q runs the other way)."""
    iq = {n: j for j, (n, _, _) in enumerate(tq)}
    out, i = [], 0
    while i < len(tp):
        if tp[i][0] not in iq:
            i += 1
            continue
        ia, d = i, 0
        while i + 1 < len(tp) and tp[i + 1][0] in iq and iq[tp[i + 1][0]] - iq[tp[i][0]] in ((d,) if d else (1, -1)):
            d = iq[tp[i + 1][0]] - iq[tp[i][0]]
            i += 1
        out.append((ia, i, iq[tp[ia][0]], iq[tp[i][0]]))
        i += 1
    return out


def relation(tp, tq, run):
    """Two paths along one run they share. -> (crossing, right): do they cross there; is P on the right of Q, seen
    along P's way (None when the run does not say: they meet at one node and part again)."""
    ia, ib, ja, jb = run
    a, f = tp[ia][1], tp[ib][2]                              # P: where it comes from at the run's start, goes to at its end
    if ia == ib:                                             # one node
        b, g = tq[ja][1], tq[ja][2]
        if f == g:                                           # both leave by the sink here
            return False, _cw(f, a) < _cw(f, b)
        if len({a, f, b, g}) < 4:
            return False, None
        return crossing(a, f, b, g), None
    b, g = (tq[ja][1], tq[jb][2]) if ja < jb else (tq[ja][2], tq[jb][1])     # Q's far ends at P's start and end
    c, e = tp[ia][2], tp[ib][1]                              # along the run: forward at its start, back at its end
    start_right = None if a == b else _cw(c, a) < _cw(c, b)
    end_left = None if f == g else _cw(e, f) < _cw(e, g)
    if start_right is None and end_left is None:
        return False, None
    if start_right is None:
        return False, not end_left
    if end_left is None:
        return False, start_right
    return start_right == end_left, start_right


def _meeting(T, names):
    """The pairs of paths that share a node, each once, in the order of `names`."""
    index = {n: i for i, n in enumerate(names)}
    at = collections.defaultdict(list)
    for n in names:
        for q, _, _ in T[n]:
            at[q].append(n)
    pairs = set()
    for here in at.values():
        for i, p in enumerate(here):
            for r in here[i + 1:]:
                pairs.add((p, r))
    return sorted(pairs, key=lambda pr: (index[pr[0]], index[pr[1]]))


def embed(B, L, paths, sites, swap=True, need=None, keep=(), weight=None, room=None):
    """Every path of one layer, all flows together, laid out without crossings.

    paths: {ball: [nodes]}; sites: {ball: via site} (the layers other than the pad layer). The paths of one flow never
    cross (_paths); those of two flows may. Two paths that cross change tails behind the crossing when each flow may
    leave by the side the other one took (swap=True; a ball of `need`, {ball: side}, only keeps that side: the two of
    a pair leave by one side; a ball of `keep`, a track of a pair unit (issue 160), keeps its tail: it never parts
    from the other one); what cannot be undone that way is returned as crossings. The
    order of the tracks in every strip and at every sink then follows from where two paths part.
    -> (paths, lanes {ball: [[m, n] per step]} = the m-th of the n tracks in that strip, 0 the northern or western
    one; slots {ball: [m, n]} at its sink, 0 the left one seen going out; crossings [{"layer", "node", "pos", "balls"}]).
    Issue 178: weight {ball: tracks it takes in a strip} (a wide track: k), room(a, b): a strip's room in tracks; a
    change of tails that involves such a ball is taken only where every strip of the two new paths keeps its room."""
    paths = {n: [tuple(q) for q in p] for n, p in paths.items()}
    weight = weight or {}
    load = collections.Counter()
    if weight:
        for n, p in paths.items():
            for a, b in zip(p, p[1:]):
                load[min(a, b), max(a, b)] += weight.get(n, 1)

    def fits(p, r, new_p, new_r):
        if not weight or (p not in weight and r not in weight):
            return True
        after = collections.Counter(load)
        for n, old, new in ((p, paths[p], new_p), (r, paths[r], new_r)):
            for a, b in zip(old, old[1:]):
                after[min(a, b), max(a, b)] -= weight.get(n, 1)
            for a, b in zip(new, new[1:]):
                after[min(a, b), max(a, b)] += weight.get(n, 1)
        return all(after[e] <= room(*e) for e in {(min(a, b), max(a, b)) for new in (new_p, new_r) for a, b in zip(new, new[1:])})
    names = sorted(paths, key=lambda n: (B.balls[n].r, B.balls[n].c))
    for n in names:
        if len(set(paths[n])) != len(paths[n]):
            raise ValueError("%s %s: the path of ball %s passes a node twice" % (B.ref, L, n))
    T = {n: trace(B, L, n, paths[n], sites.get(n)) for n in names}
    need = need or {}
    allowed = lambda n, new: ((need[n] in B.rim_sides(L, new[-1]) if n in need else
                               _exit_side(B, L, new[-1], B.classes[B.balls[n].cls]["sides"]) is not None)
                              and len(set(new)) == len(new) and n not in keep)
    limit = 4 * len(names) + 16
    while swap and limit > 0:
        limit -= 1
        done = False
        for p, r in _meeting(T, names):
            for ia, ib, ja, jb in _runs(T[p], T[r]):
                if not relation(T[p], T[r], (ia, ib, ja, jb))[0]:
                    continue
                if ja <= jb:                                  # the same way: each goes on along the other's tail
                    new_p, new_r = paths[p][:ib + 1] + paths[r][jb + 1:], paths[r][:jb + 1] + paths[p][ib + 1:]
                else:                                         # opposite ways: each turns off where the other came in
                    new_p, new_r = paths[p][:ia + 1] + paths[r][ja + 1:], paths[r][:jb + 1] + paths[p][ib + 1:]
                if allowed(p, new_p) and allowed(r, new_r) and fits(p, r, new_p, new_r):
                    if weight:
                        for n, old, new in ((p, paths[p], new_p), (r, paths[r], new_r)):
                            for a, b in zip(old, old[1:]):
                                load[min(a, b), max(a, b)] -= weight.get(n, 1)
                            for a, b in zip(new, new[1:]):
                                load[min(a, b), max(a, b)] += weight.get(n, 1)
                    paths[p], paths[r] = new_p, new_r
                    T[p], T[r] = trace(B, L, p, new_p, sites.get(p)), trace(B, L, r, new_r, sites.get(r))
                    done = True
                    break
            if done:
                break
        if not done:
            break
    # what still crosses; who lies higher (to the south or east; at a sink: to the right going out) where two share
    higher, crossings = {}, []
    for p, r in _meeting(T, names):
        for run in _runs(T[p], T[r]):
            cross, side = relation(T[p], T[r], run)
            ia, ib, ja, jb = run
            if cross:
                q = T[p][ia][0]
                crossings.append({"layer": L, "node": list(q), "pos": list(B.node_xy(L, q)), "balls": sorted([p, r])})
                continue
            if side is None:
                continue
            for i in range(ia, ib):
                a, b = paths[p][i], paths[p][i + 1]
                key = frozenset((a, b))
                asc = b[0] > a[0] or b[1] < a[1]             # going east or north the right-hand track is the higher one
                higher[p, r, key], higher[r, p, key] = side == asc, side != asc
            if ib == len(T[p]) - 1 and jb == len(T[r]) - 1 and ja <= jb:
                higher[p, r, paths[p][-1]], higher[r, p, paths[p][-1]] = side, not side
    index = {n: i for i, n in enumerate(names)}

    def ordered(here, key):
        def cmp(p, r):
            if (p, r, key) in higher:
                return 1 if higher[p, r, key] else -1
            return (index[p] > index[r]) - (index[p] < index[r])       # two that cross: by name, they are listed
        return sorted(here, key=functools.cmp_to_key(cmp))

    through, ends = collections.defaultdict(list), collections.defaultdict(list)
    for n in names:
        for i in range(len(paths[n]) - 1):
            through[frozenset((paths[n][i], paths[n][i + 1]))].append(n)
        ends[paths[n][-1]].append(n)
    lanes = {n: [None] * (len(paths[n]) - 1) for n in names}
    for key, here in through.items():
        for m, n in enumerate(ordered(here, key)):
            i = next(i for i in range(len(paths[n]) - 1) if frozenset((paths[n][i], paths[n][i + 1])) == key)
            lanes[n][i] = [m, len(here)]
    slots = {}
    for q, here in ends.items():
        for m, n in enumerate(ordered(here, q)):
            slots[n] = [m, len(here)]
    return {n: [list(q) for q in paths[n]] for n in names}, lanes, slots, crossings


def wide_room(B, L, own, names, vias, closed=()):
    """Issue 178: embed()'s weight and room for layer L: {ball: k} of the balls whose track is a wide flow's ("wide:" in
    own; issue 299: or a frozen must signal's), and a strip's room in narrow tracks with the vias at `vias` (a join's strip, `closed`, none). -> (weight, room)
    or (None, None) when no ball of `names` is wide."""
    weight = {n: B.balls[n].unit for n in names if str(own.get(n, "")).startswith("wide:")
              or (str(own.get(n, "")).startswith("frozen:") and data.sig_unit(B.balls[n]))}
    if not weight:
        return None, None

    def room(a, b):
        if L == B.pad_layer:                                 # issue 279: a must signal's unit on the pad layer: the
            if a in vias or b in vias or (a, b) in closed:   # strip between two ball positions, its pads (as verify)
                return 0
            fl, width = B.flank(L, a, b)
            st_ = data.stand_at(B, L, (a, b), vias)
            return B.caps(L, width)[min(2, sum(1 for i, q in enumerate(fl) if q in B.at or st_[i]))]
        if (a, b) in closed or (a[0], a[1], 0) in vias or (b[0], b[1], 0) in vias:
            return 0
        fl, width = B.flank(L, a, b)
        return B.caps(L, width)[sum(1 for k in fl if k in vias)]
    return weight, room


def _side_key(B, L, n):
    s = B.rim_sides(L, n)
    return s if s in SIDE_ANG else s[::-1]


def _exit_side(B, L, n, allowed):
    return next((s for s in B.rim_sides(L, n) if s in allowed), None)


# ---------------------------------------------------------------------------------------------------- pairs (issue 160)
def unloop(nodes):
    """A path without a node twice: a pair's track that goes back along the way it came to the meeting node (a unit
    leaving the way one of its tracks arrived) is cut short there."""
    out = []
    for n in nodes:
        if n in out:
            out = out[:out.index(n) + 1]
        else:
            out.append(n)
    return out


def unit_angle(B, L, name, way):
    """Where a pair unit's start lies for cutting its flow into paths: the direction its first track comes into the
    meeting node from (over the last strip of its way, or from its pad or via)."""
    if len(way) > 1:
        m, prev = way[-1], way[-2]
        return ANG.index((prev[0] - m[0], prev[1] - m[1]))
    return start_angle(B, L, name, way[-1])


def pair_records(B, balls, units, vias, crossed=(), split_why=None):
    """The product's pairs (issue 160): per pair its layer, side, whether it leaves as one unit, where its two tracks
    meet and how many steps each runs alone, the model's estimate of the lone lengths (pad or via to the first node,
    then a pitch per step), the two exits' centre distance and the tracks whose exits lie between, and why a pair is
    not a unit ("left", "group", "join", "room", "cross": a unit of it crossed another track or did not stay side by
    side when laid out, so the paths left it as two tracks)."""
    unit_of = {n: u for us in units.values() for u in us.values() for n in u["pair"]}
    recs = []
    for p, q in B.pairs:
        dp, dq = balls[p], balls[q]
        L = dp["layer"] if dp["layer"] == dq["layer"] else None
        rec = {"pair": B.pair_base[p], "balls": [p, q], "layer": L, "side": None, "unit": p in unit_of, "meet": None,
               "meet_pos": None, "alone": None, "uncoupled": None, "pitch": None, "between": [], "why": None}
        cls = (getattr(B, "pair_cls", None) or {}).get(p)
        if cls is not None:                                  # issue 222: its class, its via sites, its rules
            rec.update({"class": cls["name"], "late": cls["late"], "strict": data.pair_strict(B, p, q),
                        "vias": [dp["via"]["site"] if dp.get("via") else None, dq["via"]["site"] if dq.get("via") else None],
                        "fail": []})
        if dp["exit"] and dq["exit"]:
            ep, eq = dp["exit"], dq["exit"]
            rec["side"] = ep["side"] if ep["side"] == eq["side"] else None
            rec["pitch"] = round(math.hypot(ep["pos"][0] - eq["pos"][0], ep["pos"][1] - eq["pos"][1]), 4)
            if rec["side"] and L:
                ax = 0 if ep["side"] in "NS" else 1
                lo, hi = sorted([ep["pos"][ax], eq["pos"][ax]])
                rec["between"] = sorted(n for n, d in balls.items() if n not in (p, q) and d["layer"] == L and d["exit"]
                                        and d["exit"]["side"] == ep["side"] and lo + 1e-6 < d["exit"]["pos"][ax] < hi - 1e-6)
        if rec["unit"]:
            u = unit_of[p]
            rec["meet"], rec["meet_pos"] = list(u["meet"]), list(B.node_xy(L, tuple(u["meet"])))
            rec["alone"] = [len(u["ways"][n]) - 1 for n in (p, q)]
            est = []
            for n in (p, q):
                b, a = B.balls[n], tuple(u["ways"][n][0])
                x0 = B.xy(b.c, b.r) if L == B.pad_layer else B.via_xy(tuple(balls[n]["via"]["site"]))
                x1 = B.node_xy(L, a)
                est.append(round(math.hypot(x1[0] - x0[0], x1[1] - x0[1]) + (len(u["ways"][n]) - 1) * min(B.px, B.py), 4))
            rec["uncoupled"] = est
        elif not (dp["layer"] and dq["layer"]):
            rec["why"] = "left"
            if split_why is not None and split_why.get(p, {}).get("lost"):      # issue 222: a strict pair the paths left in
                rec["lost_why"] = split_why[p]["why"]
                if split_why[p].get("balls"):
                    rec["for"] = split_why[p]["balls"]
        elif not data.pair_ready(B, p, q):
            rec["why"] = "group"
        elif split_why is not None and p in split_why:       # issue 164: the path model forced to the unit says why
            rec["why"] = split_why[p]["why"]
            if split_why[p].get("balls"):
                rec["for"] = split_why[p]["balls"]
        elif [p, q] in crossed:
            rec["why"] = "cross"
        else:
            ends = []
            for n in (p, q):
                d = balls[n]
                starts = [s for s in B.balls[n].corners() if s not in vias] if L == B.pad_layer else B.feed(L, tuple(d["via"]["site"]))
                J_ = data.pair_steps(B, L, d["via"]["site"] if L != B.pad_layer and d.get("via") else None, B.join, bool(cls and cls["late"]))    # issue 228
                ends.append({w_[-1] for s in starts for w_ in data.walks(B, L, s, J_, vias if L == B.pad_layer else frozenset())})
            rec["why"] = "room" if ends[0] & ends[1] else "join"
        if cls is not None:                                  # issue 222: what fails the pair
            v0, v1 = rec["vias"]
            if not (dp["layer"] and dq["layer"]):
                if dp["layer"] or dq["layer"]:
                    rec["fail"].append("one ball out, the other left")
                elif B.balls[p].kind != "low":
                    rec["fail"].append("left")
                elif rec.get("lost_why"):
                    rec["fail"].append("left: as a unit %s" % rec["lost_why"])
            elif L is None:
                rec["fail"].append("split by layer")
            elif rec["side"] is None:
                rec["fail"].append("split by side")
            if L is not None and L not in cls["layers"]:
                rec["fail"].append("layer %s not of class %s" % (L, cls["name"]))
            if v0 and v1 and tuple(v1) not in data.pair_adjacent(B, tuple(v0)):     # (issue 226: on a corridor's line too)
                rec["fail"].append("vias not on adjacent sites")
            if L is not None and not rec["unit"]:            # (issue 228: a `late` pair too)
                rec["fail"].append("not one unit: %s" % (rec["why"] or "?"))
            if rec["between"]:
                rec["fail"].append("between its ends: %s" % ", ".join(rec["between"]))
            if rec["unit"] and not cls["late"]:
                lim = data.pair_limit(B, p, L)
                u_ = unit_of[p]
                # the last step into the node the partner starts from runs beside the partner (model._pair_units)
                est_ = [e_ - (min(B.px, B.py) if len(u_["ways"][n]) > 1 and len(u_["ways"][m_]) == 1 else 0.0)
                        for e_, n, m_ in zip(rec["uncoupled"], (p, q), (q, p))]
                if lim is not None and max(est_) > lim + 1e-6:
                    rec["fail"].append("estimated alone %.3f mm over %.3f" % (max(est_), lim))
            if v0 and v1:
                rec["in_line"] = _in_line(B, p, q, v0, v1)
        recs.append(rec)
    return recs


def _in_line(B, p, q, v0, v1):
    """Issue 222: the pair's two via sites in line at right angles to a side nearest its balls (model.pair_line_ok)."""
    return data.pair_line_ok(B, p, q, tuple(v0), tuple(v1))


WHY = {"left": "没出去", "group": "两根不在同一线组", "join": "join 步内没有两根都到得了的会合点（几何上不可能）",
       "room": "这些过孔位下没有成对出到规则区边的路（几何上不可能）", "cross": "成对排出来会和别的线交叉或两根换边，拆开出",
       "ball": "成对出就有别的球出不来", "time": "路径求解到时间上限", "layout": "成对的路有，排出来仍交叉或掉头（缺陷）",
       "far": "会合点都要单独走超过 [pairs] uncoupled（几何上不可能）", "budget": "路径一步的时间（route_time）用完，没问"}


PAIR_MOVED_NAMES = 6    # issue 263: a split pair's sentence names at most this many of level 3's moved plane vias


def pair_moved(B, recs, at):
    """Issue 263: a pair split for a reason the text calls geometric ("room", "join", "far") while level 3 moved plane
    vias (`at`: level 3's room record {ball: [from, to]}) is not shown as impossible: the record gets "moved" (the
    moved vias nearest the pair first, [ball, from, to], at most PAIR_MOVED_NAMES) and "moved_count" (all of them);
    whether the pair would come out with them on their first sites is not asked."""
    mv = [(n, a, b) for n, (a, b) in sorted((at or {}).items()) if list(a) != list(b)]
    if not mv:
        return recs
    for r in recs:
        if r.get("unit") or r.get("why") not in ("room", "join", "far"):
            continue
        cs = [tuple(s) for n in r["balls"] for s in B.balls[n].corners()]
        near = lambda s: min(max(abs(s[0] - c[0]), abs(s[1] - c[1])) for c in cs)
        order = sorted(mv, key=lambda m: (min(near(m[1]), near(m[2])), len(m[0]), m[0]))
        r["moved"] = [[n, list(a), list(b)] for n, a, b in order[:PAIR_MOVED_NAMES]]
        r["moved_count"] = len(mv)
    return recs


def pair_split_text(r):
    """The report's words for a split pair (WHY), issue 263: with level 3's moved plane vias named instead of "几何上
    不可能" (pair_moved)."""
    w = WHY[r["why"]]
    if r.get("moved"):
        w = w.split("（")[0] + "（第 3 级挪了 %d 个平面过孔，近的：%s；过孔留在原位时是否可能没有问）" % (
            r["moved_count"], "、".join("%s %s→%s" % (n, a, b) for n, a, b in r["moved"]))
    return "拆开出：" + w + ("（%s）" % "、".join(r["for"]) if r.get("for") else "")


THIN_WHY = {"room": "这些过孔位下没有宽线出到规则区边的路", "ball": "走宽线就有别的球（含低优先级球）出不来", "time": "路径求解到时间上限",
            "cost": "宽线的路有，代价选了细线", "count": "分配用的是计数解（没有宽线）",
            "cell": "宽线要过的格子几何步画不开", "cross": "宽线排出来会和别的线交叉",       # issue 178
            "budget": "路径一步的时间（route_time）用完，没问"}                                # issue 196 follow-up


def layer_paths(B, L, per_cls, sinks_L, start, own, chosen, units_L, here):
    """One layer of the solver's result as one path per ball: each flow cut into its paths (a pair unit's flow into
    one path per unit, its two tracks each its way to the meeting node, then that path). here(ball): the ball leaves
    on L. -> (paths {ball: [nodes]}, need {ball: side} the pairs' one side, keep: the balls of the units)."""
    got = {}
    for k, fl in per_cls.items():
        flow = {(tuple(a), tuple(b2)): n for a, b2, n in fl}
        sinks = {tuple(n): m for n, m in sinks_L[k]}
        if k.startswith("unit:"):                            # issue 160: the pairs that leave as one unit
            un = {p: u for p, u in units_L.items() if u["flow"] == k}
            angles = {p: unit_angle(B, L, p, [tuple(q) for q in u["ways"][p]]) for p, u in un.items()}
            for p, (path, _, _) in _paths(B, L, k, flow, sinks, {p: tuple(u["meet"]) for p, u in un.items()}, angles).items():
                for name in un[p]["pair"]:
                    got[name] = unloop([tuple(q) for q in un[p]["ways"][name]] + [tuple(q) for q in path[1:]])
            continue
        starts = {name: tuple(n) for name, n in start.items() if here(name) and   # issue 178: "wide:", a wide track's flow
                  (own.get(name) == k if k.startswith(("pair:", "wide:", "small:", "tight:", "frozen:")) else    # issue 188: a small supply's path
                   (name not in own and B.balls[name].cls == int(k)))}
        for name, (path, _, _) in _paths(B, L, k, flow, sinks, starts).items():
            got[name] = path
    ok = lambda n: [sd for sd in B.rim_sides(L, tuple(got[n][-1])) if sd in B.classes[B.balls[n].cls]["sides"]]
    need = {}                                                 # a pair leaves by one side, and keeps it
    for p, q in B.pairs:
        if p in got and q in got:
            common = [chosen[p]] if p in chosen else [sd for sd in ok(p) if sd in ok(q)]
            if common:
                need[p] = need[q] = common[0]
    # issue 299: a frozen track (level 1's, own flow "frozen:<ball>") keeps its tail too
    return got, need, {n for u in units_L.values() for n in u["pair"]} | {n for n in got if str(own.get(n, "")).startswith("frozen:")}


def unit_faults(B, L, paths, lanes, units_L, crossings):
    """Issue 160: the units of one layer whose two tracks, as laid out, are not side by side in the same order on
    every strip after their meeting node, cross another track, or turn back within one cell (a U-turn: no room for
    the inner and the outer track of a pair at the fine pitches). -> {P ball of such a unit: what is wrong} (issue 164:
    "crosses <ball>", "parts", "turns back", "apart" (not side by side), "sides" (they change sides))."""
    bad = {}
    crossed = collections.defaultdict(set)
    for c in crossings:
        crossed[c["balls"][0]].add(c["balls"][1]), crossed[c["balls"][1]].add(c["balls"][0])
    for p, u in units_L.items():
        a, b = u["pair"]
        if a in crossed or b in crossed or a not in paths or b not in paths:
            bad[p] = "crosses " + " ".join(sorted((crossed[a] | crossed[b]) - {a, b}))
            continue
        na, nb = [tuple(x) for x in paths[a]], [tuple(x) for x in paths[b]]
        m = tuple(u["meet"])
        if m not in na or m not in nb or na[na.index(m):] != nb[nb.index(m):]:
            bad[p] = "parts"
            continue
        ia, ib = na.index(m), nb.index(m)
        d = [(y[0] - x[0], y[1] - x[1]) for x, y in zip(na[ia:], na[ia + 1:])]
        if any(d[i] == (-d[i + 2][0], -d[i + 2][1]) for i in range(len(d) - 2)):
            bad[p] = "turns back"                             # a U-turn within one cell: two tracks cannot be drawn so
            continue
        sides = set()
        for i in range(len(na) - 1 - ia):
            la, lb = lanes[a][ia + i], lanes[b][ib + i]
            s0, s1 = na[ia + i], na[ia + i + 1]
            asc = s1[0] > s0[0] or s1[1] < s0[1]
            if abs(la[0] - lb[0]) != 1:
                sides.add(None)
            sides.add((la[0] > lb[0]) == asc)
        if len(sides) > 1:
            bad[p] = "apart" if None in sides else "sides"
    return bad


# ---------------------------------------------------------------------------------------------------- the product
def build(P, raw, kept=None):
    """kept (issue 291, assign --bga): {ref: its entry of the existing product} for the BGAs not solved this time (not
    in raw): taken as they are, but for their groups' order records, which _orders derives again from the product as it
    now stands (a `peer` group reads the other BGA's stubs)."""
    prod = {"tool": "planning.fanout.assign", "version": VERSION, "share_mode": raw["share_mode"], "capacity": raw["capacity"],
            "bga": {}}
    for ref, B in P.bgas.items():
        if ref in raw["bga"]:
            prod["bga"][ref] = _build_bga(P, B, raw["bga"][ref])
        else:
            import json
            prod["bga"][ref] = json.loads(json.dumps(kept[ref]))
    _orders(P, prod)
    return prod


def is_out(kind, d):
    """A ball counts as out: it leaves on a layer, or (a via-only ball, issue 153) it has its via."""
    return bool(d.get("layer")) or (kind == "via" and bool(d.get("via")))


def extras(B):
    """Does the BGA use anything of issue 153 (plane nets' entries, soft channels, reserved rectangles, via-only balls,
    low-priority balls)? Only then the product carries the keys that go with them (without, it is as before)."""
    return bool(B.planes or B.avoid or B.reserves or any(b.kind in ("via", "low") for b in B.balls.values()))


def steps_of(B, vias, ties):
    """{ball: the ties from it to a ball of its net with a dog-bone of its own (0: its own; None: none)} for the balls
    of [[bga.<ref>.plane]] nets. vias: {ball: site or None}; ties: [[ball, ball]]."""
    pol = [n for n, b in B.balls.items() if b.kind == "plane" and b.policy is not None]
    nb = collections.defaultdict(list)
    for p, q in ties:
        nb[p].append(q), nb[q].append(p)
    steps = {n: (0 if vias.get(n) else None) for n in pol}
    todo = [n for n in pol if steps[n] == 0]
    while todo:
        nxt = []
        for n in todo:
            for m in nb[n]:
                if m in steps and steps[m] is None:
                    steps[m] = steps[n] + 1
                    nxt.append(m)
        todo = nxt
    return steps


def plane_stats(B, balls, vias, ties):
    """The [[bga.<ref>.plane]] nets of the product (issue 153): per net its balls, the vias asked for and had, the balls
    with a dog-bone of their own and those on ties, the balls per via, and the same per ring (1 = outermost; a via
    counts in the ring of the outermost ball on it)."""
    steps = steps_of(B, {n: d["via"] for n, d in balls.items()}, ties)
    out = {}
    for net, (n_balls, want) in data.need_vias(B).items():
        own = len({tuple(balls[n]["via"]["site"]) for n in balls if B.balls[n].net == net and B.balls[n].kind == "plane"
                   and balls[n]["via"]})                     # issue 267: the vias with an assigned dog-bone, each once
        mine = sorted((n for n in steps if B.balls[n].net == net), key=lambda n: (B.balls[n].r, B.balls[n].c))
        pl = B.planes[B.balls[mine[0]].policy]
        on = [v for v in vias if v["net"] == net]
        dist = collections.Counter(len(v["balls"]) for v in on)
        rings = collections.defaultdict(lambda: [0, 0, 0, 0])
        for n in mine:
            k = B.ring(B.balls[n].c, B.balls[n].r)
            rings[k][0] += 1
            rings[k][1 if steps[n] == 0 else 2] += 1 if steps[n] is not None else 0
        for v in on:
            rings[min(B.ring(B.balls[n].c, B.balls[n].r) for n in v["balls"])][3] += 1
        out[net] = {"balls": n_balls, "need": want, "own": own, "short": max(0, want - own), "how": B.floors[net]["how"],
                    "vias": len(on), "ratio": round(n_balls / len(on), 3) if on else None, "reach": pl["reach"],
                    "per_via_max": pl["per_via"],
                    "boned": sum(1 for n in mine if steps[n] == 0), "tied": [n for n in mine if steps[n]],
                    "none": [n for n in mine if steps[n] is None],
                    "per_via": {str(k): dist[k] for k in sorted(dist)},
                    "rings": [[k] + rings[k] for k in sorted(rings)]}
        if B.pieces:                                         # issue 167: its balls' pieces on the pad layer as assigned
            parent = {n: n for n in mine}

            def find(n):
                while parent[n] != n:
                    parent[n] = parent[parent[n]]
                    n = parent[n]
                return n
            for p, q in ties:
                if p in parent and q in parent:
                    parent[find(p)] = find(q)
            for v in on:
                for q in v["balls"][1:]:
                    if q in parent and v["balls"][0] in parent:
                        parent[find(v["balls"][0])] = find(q)
            sizes = collections.Counter(find(n) for n in mine)
            out[net].update(pieces=len(sizes), largest=max(sizes.values()) if sizes else 0,
                            diagonal=sum(1 for p, q in ties if p in parent and B.diag_site((B.balls[p].c, B.balls[p].r), (B.balls[q].c, B.balls[q].r))))
    return out, steps


def own_via_record(B, balls, ties, more_vias=(), fill_vias=()):
    """Issue 267: per net of a [[plane]] or [[track]] entry, the balls with a via of their own against its requirement
    (data.B.floors). A ball has a via of its own when it can be matched to a via that carries its assigned dog-bone and
    is credited to no other ball: each assigned via (the balls' "via" sites; a part's more via and a fill via never) is
    credited to the first of its balls by row and column; the others on it "share" that ball's via. Every ball without
    one is listed with why ("shares" X's via, "tied" to X, "none": no via and no tie, "left": a small supply not out)
    and its shortest way on the pad layer to a via of its net (the assignment's ties, pad centre to pad centre; then a
    ball's dog-bone to its via, or the half-diagonal to a part's more via or a fill via joined to it): the via, its
    kind, the balls passed and the length. -> {net: {"kind", "how", "balls", "need", "have", "short", "lacking"}}."""
    out = {}
    floors = getattr(B, "floors", None) or {}
    if not floors:
        return out
    bxy = lambda n: B.xy(B.balls[n].c, B.balls[n].r)
    nb = collections.defaultdict(list)
    for p, q in ties:
        L = math.hypot(*(a - b for a, b in zip(bxy(p), bxy(q))))
        nb[p].append((q, L)), nb[q].append((p, L))
    vias_at = collections.defaultdict(list)                  # ball -> [(via key, pos, kind)]
    for n, d in balls.items():
        if d["via"] and B.balls[n].kind in ("plane", "track"):
            vias_at[n].append((("own", tuple(d["via"]["site"])), tuple(B.via_xy(tuple(d["via"]["site"]))), "own"))
    for m in more_vias or ():
        vias_at[m["ball"]].append((("more", tuple(m["site"])), tuple(B.via_xy(tuple(m["site"]))), "more"))
    for v in fill_vias or ():
        for n in v.get("balls", ()):
            vias_at[n].append((("fill", tuple(v["site"])), tuple(B.via_xy(tuple(v["site"]))), "fill"))
    key = lambda n: (B.balls[n].r, B.balls[n].c)

    def way(n):
        """Dijkstra from ball n over the ties and the joins to vias: (via pos, kind, [balls passed], mm) or None."""
        dist, prev, done = {("b", n): 0.0}, {}, set()
        heap = [(0.0, ("b", n))]
        while heap:
            dd, x = heapq.heappop(heap)
            if x in done:
                continue
            done.add(x)
            if x[0] == "v":
                path, y = [], prev.get(x)
                while y is not None and y != ("b", n):
                    path.append(y[1])
                    y = prev.get(y)
                return [round(v_, 4) for v_ in x[2]], x[3], path[::-1], round(dd, 4)
            for q, L in nb.get(x[1], ()):
                y = ("b", q)
                if dd + L < dist.get(y, 1e18) - 1e-12:
                    dist[y], prev[y] = dd + L, x
                    heapq.heappush(heap, (dd + L, y))
            bp = bxy(x[1])
            for k_, pos, kind in vias_at.get(x[1], ()):
                y = ("v", k_, pos, kind)
                L = math.hypot(bp[0] - pos[0], bp[1] - pos[1])
                if dd + L < dist.get(y, 1e18) - 1e-12:
                    dist[y], prev[y] = dd + L, x
                    heapq.heappush(heap, (dd + L, y))
        return None
    for net, f in sorted(floors.items()):
        mine = sorted((n for n, b in B.balls.items() if b.net == net and b.kind == f["kind"]), key=key)
        credited = {}
        for n in mine:
            if balls[n]["via"]:
                credited.setdefault(tuple(balls[n]["via"]["site"]), n)
        lacking = []
        for n in mine:
            s = tuple(balls[n]["via"]["site"]) if balls[n]["via"] else None
            if s is not None and credited[s] == n:
                continue
            w = way(n)
            if s is not None:
                why, other = "shares", credited[s]
            elif f["kind"] == "track":
                why, other = "left", None
            else:                                            # on ties to a ball with an assigned via (breadth first:
                other, seen, todo = None, {n}, [(q, q) for q, _ in sorted(nb.get(n, ()))]     # the first step's ball)
                while todo and other is None:
                    nxt = []
                    for q, first in todo:
                        if q in seen:
                            continue
                        seen.add(q)
                        if balls[q]["via"]:
                            other = first
                            break
                        nxt += [(r_, first) for r_, _ in sorted(nb.get(q, ()))]
                    todo = nxt
                why = "tied" if other else "none"
            lacking.append({"ball": n, "why": why, "with": other, "via": w[0] if w else None, "via_kind": w[1] if w else None,
                            "through": w[2] if w else [], "mm": w[3] if w else None})
        have = len(credited)
        out[net] = {"kind": f["kind"], "how": f["how"], "balls": f["balls"], "need": f["need"], "have": have,
                    "short": max(0, f["need"] - have), "entries": list(f["entries"]), "lacking": lacking}
    return out


def _diag_of(B, t):
    """Issue 167: {"site": the via site a diagonal tie passes} or {} (an orthogonal one: the product as before)."""
    s = B.diag_site((B.balls[t[0]].c, B.balls[t[0]].r), (B.balls[t[1]].c, B.balls[t[1]].r))
    return {"site": list(s)} if s is not None else {}


def edge_record(B, balls, by_site, ties):
    """Issue 161: the outermost row of via sites and ring 1's slots. Each via on that row with, for each ball on it,
    its other sites and what holds each (a via, a pad-layer track, a tie beside it, an outward via too near, or
    nothing); ring 1's slots with a via in front (on the rim) or behind (the site inside); the outward vias; the balls
    of ring 2 that leave from a via (high- and low-priority)."""
    track_at = collections.defaultdict(list)
    for n, d in balls.items():
        if d["layer"] == B.pad_layer and d["nodes"]:
            for q in d["nodes"]:
                track_at[tuple(q)].append(n)
    tie_at, dg_at = collections.defaultdict(list), collections.defaultdict(list)
    for p, q in ties:
        bp, bq = B.balls[p], B.balls[q]
        s = B.diag_site((bp.c, bp.r), (bq.c, bq.r))
        if s is not None:                                    # issue 167: a diagonal tie takes the site it passes
            dg_at[s].append("%s-%s" % (p, q))
            continue
        for x in B.tie_strip((bp.c, bp.r), (bq.c, bq.r)) if B.tie_keep else ():
            tie_at[x].append("%s-%s" % (p, q))
    clash = collections.defaultdict(list)
    for a, b in B.clash:
        clash[a].append(b), clash[b].append(a)

    def holder(s, me):
        if s in by_site:
            return "via " + "+".join(by_site[s])
        if track_at.get(s):
            return "track " + "+".join(sorted(track_at[s]))
        if dg_at.get(s):                                     # issue 167: a diagonal tie through the site
            return "tie " + "+".join(dg_at[s])
        if tie_at.get(s) and B.balls[me].net not in {B.balls[t.split("-")[0]].net for t in tie_at[s]}:
            return "tie " + "+".join(tie_at[s])
        near = [o for o in clash.get(s, []) if o in by_site]
        if near:
            return "near via " + "+".join(n for o in near for n in by_site[o])
        return None
    vias = []
    for s in sorted(x for x in by_site if B.is_edge(x)):
        why = []
        for n in sorted(by_site[s]):
            others = [x for x in B.balls[n].sites if x != s and not B.is_edge(x)]
            why.append({"ball": n, "others": [{"site": list(x), "by": holder(x, n)} for x in others]})
        vias.append({"site": list(s), "pos": list(B.via_xy(s)), "net": B.balls[by_site[s][0]].net, "balls": sorted(by_site[s]), "why": why})
    slots = B.slots()
    ring2 = collections.Counter(B.balls[n].kind for n, d in balls.items() if d["ring"] == 2 and d["via"] and B.balls[n].kind in ("signal", "low"))
    return {"vias": vias, "slots": len(slots), "blocked": [list(r) for _, r in slots if r in by_site],
            "behind": [list(i) for i, _ in slots if i in by_site],
            "outward": [{"site": list(s), "net": B.balls[by_site[s][0]].net, "balls": sorted(by_site[s])} for s in sorted(by_site) if len(s) == 3],
            "ring2_via": {"high": ring2.get("signal", 0), "low": ring2.get("low", 0)}}


def _build_bga(P, B, R):
    step = B.track + B.rules["clearance"]                    # issue 171: track_min, else the narrowest
    balls, by_site = {}, collections.defaultdict(list)
    for name, b in B.balls.items():
        r = R["balls"].get(name, {})
        d = {"net": b.net, "kind": b.kind, "pos": list(B.xy(b.c, b.r)), "ring": B.ring(b.c, b.r), "group": b.group, "pin": b.pin,
             "via": None, "layer": r.get("layer"), "nodes": None, "path": None, "lanes": None, "exit": None}
        if r.get("site"):
            s = tuple(r["site"])
            d["via"] = {"site": list(s), "corner": b.corner_name(s), "pos": list(B.via_xy(s))}
            if s in B.empty_sites:                           # issue 206: on an empty ball position
                d["via"]["empty"] = True
            if s in getattr(B, "mid_sites", {}):             # issue 226: between two empty positions of a corridor
                d["via"]["mid"] = True
            by_site[s].append(name)
            b._site = s
        if b.kind == "track" and b.unit:                     # issue 178: wide or not (and why), joined to which ball
            d["wide"] = r.get("wide")
            if r.get("thin"):
                d["thin"] = r["thin"]
            if r.get("join"):
                d["join"] = r["join"]
        if b.width is not None and b.kind in ("signal", "low"):     # issue 279: a width of its own ([[width]])
            d["width"] = {"width": b.width, "must": b.width_must}
            if b.width_rule:
                d["width"]["rule"] = b.width_rule
            if data.sig_unit(b):                             # a unit of k tracks: out at its width, or left and why
                d["wide"] = True if r.get("layer") else None
                d["width"]["k"] = b.unit
                if not r.get("layer"):
                    d["width"]["left"] = {k: v for k, v in (r.get("thin") or {"why": "assign"}).items() if k != "left"}
        if b.small:                                          # issue 188: its class width, the model's thin start, its join
            fx = (R.get("small_first") or {}).get("balls", {}).get(name)
            d["small"] = {"width": b.width, "fixed": fx is not None, "thin": fx["thin"] if fx else None}
            if fx and fx.get("wide") is not None:            # issue 211: the lanes' steps at class width
                d["small"]["wide"] = list(fx["wide"])
            if r.get("join"):
                d["join"], d["join_kind"] = r["join"], r.get("join_kind", "via")
        balls[name] = d
    # one path per ball: each flow cut into its paths, then all the flows of a layer laid out together
    crossings = []
    own, chosen = R.get("own", {}), R.get("side", {})        # the pairs that have a flow of their own, and its side
    units = R.get("units", {})
    for L, per_cls in R["flows"].items():
        got, need, keep = layer_paths(B, L, per_cls, R["sinks"][L], R["start"], own, chosen, units.get(L, {}),
                                      lambda n: balls[n]["layer"] == L)
        # issue 178: a wide track changes tails only where its strips keep their room (as the paths model's own layout)
        wt, room = wide_room(B, L, own, got, {tuple(r["site"]) for r in R["balls"].values() if r.get("site")},
                             {data.join_strip(R["balls"][r["join"]]["site"], r["site"]) for r in R["balls"].values()
                              if r.get("join") and r.get("layer") == L and r.get("join_kind") != "tie"})
        paths, lanes, slots, cross = embed(B, L, got, {n: balls[n]["via"]["site"] for n in got if balls[n]["via"]}, need=need, keep=keep,
                                           weight=wt, room=room)
        crossings += cross
        for name, path in paths.items():
            d = balls[name]
            end = tuple(path[-1])
            side = need.get(name) or _exit_side(B, L, end, B.classes[B.balls[name].cls]["sides"])
            x, y = B.node_xy(L, end)
            off = (slots[name][0] - (slots[name][1] - 1) / 2) * step
            if side in ("N", "S"):
                x += off if side == "N" else -off
            else:
                y += off if side == "E" else -off
            d["nodes"] = path
            d["path"] = [list(B.node_xy(L, tuple(n))) for n in path]
            d["lanes"] = lanes[name]
            d["exit"] = {"side": side, "pos": [round(x, 4), round(y, 4)]}
    for m in R.get("more_vias") or ():                       # issue 252: a part's via joined to a ball by a half-diagonal
        by_site[tuple(m["site"])].append(m["ball"])
    vias = []
    for s in sorted(by_site):
        names = sorted(by_site[s])
        kinds = {B.balls[n].kind for n in names}
        vias.append({"site": list(s), "pos": list(B.via_xy(s)), "net": B.balls[names[0]].net, "balls": names,
                     "role": "plane" if kinds == {"plane"} else "track" if kinds == {"track"} else
                     "via" if kinds == {"via"} else "low" if kinds == {"low"} else "signal"})
    movers = [n for n, b in B.balls.items() if b.kind in data.MOVERS]
    left = sorted((n for n in movers if not is_out(B.balls[n].kind, balls[n])), key=lambda n: (B.balls[n].r, B.balls[n].c))
    more = extras(B)
    ties = [list(t) for t in R.get("ties", [])]
    planes, steps = plane_stats(B, balls, vias, ties) if B.planes else ({}, {})
    for n, k in steps.items():
        balls[n]["steps"] = k
    no_via = sorted(n for n, b in B.balls.items() if b.kind in ("plane", "track") and not balls[n]["via"] and not steps.get(n))
    used = R["passes"][R["used"]]
    by_layer = collections.Counter(balls[n]["layer"] for n in movers if balls[n]["layer"])
    pins = {n: {"pin": B.balls[n].pin, "out": is_out(B.balls[n].kind, balls[n]) or B.balls[n].kind == "plane"} for n in B.pins}
    totals = {"balls": len(B.balls), "signal": sum(b.kind == "signal" for b in B.balls.values()),
              "plane": sum(b.kind == "plane" for b in B.balls.values()), "track": sum(b.kind == "track" for b in B.balls.values()),
              "nc": sum(b.kind == "nc" for b in B.balls.values()), "out": len(movers) - len(left), "left": len(left),
              "by_layer": {L: by_layer.get(L, 0) for L in B.layers}, "vias": len(vias),
              "shared": sum(len(v["balls"]) > 1 for v in vias), "pairs": len(B.pairs)}
    if B.empty_sites:                                        # issue 206: the vias on empty ball positions
        totals["empty_vias"] = sum(1 for s in by_site if s in B.empty_sites)
    if getattr(B, "corridors", None):                        # issue 226: the corridors, their via rows and room
        high_at = {s: B.balls[ns[0]].net for s, ns in by_site.items() if any(B.balls[n].kind != "low" for n in ns)}
        recs, tot = data.corridor_record(B, high_at)
        recs_p, tot_p = data.corridor_record(B, {s: B.balls[ns[0]].net for s, ns in by_site.items()})
        for r_, rp in zip(recs, recs_p):
            r_["plan"] = {"rows": rp["rows"], "vias": rp["vias"], "room_sum": rp["room_sum"]}
        totals["corridors"] = dict(tot, plan={k: tot_p[k] for k in ("vias", "room", "two_rows", "line_vias")},
                                   sites=bool(getattr(B, "corridor_sites", False)), mid_vias=sum(1 for s in by_site if s in B.mid_sites))
    channels = []
    for c in B.channels:
        rec = {"from": c["from"], "to": c["to"], "sites": [list(s) for s in c["sites"]], "balls": c["balls"]}
        if c.get("mode") == "avoid":                         # a soft channel (issue 153): the sites that got a via
            rec.update(mode="avoid", used=[list(s) for s in c["sites"] if s in by_site and s not in B.closed])
        elif c.get("mode") == "one_side":                    # issue 196: the side kept free, what was left beside it
            from Tools.KiCadDesignTools.planning.fanout import neck
            rec.update(neck.channel_record(B, c, {s_: B.balls[ns[0]].net for s_, ns in by_site.items()}, left + no_via))
        channels.append(rec)
    # issue 259: the status of the first level that ended at its limit with balls of its own left (level 1 before level
    # 2's, whose model holds level 1's result: a cut-off level 1 leaves level 2 a trivial, "optimal" model); else level 2's
    S = {"status": "time limit" if R.get("level1_limit") else "optimal" if R["status"] == 0 else "time limit" if R["status"] == 1 else R["message"],
         "share": used["share"], "out": len(movers) - len(left),
         "bound_out": min(len(movers), used["assign"]["bound_out"]) if "bound_out" in used["assign"] else None,
         "kept": used.get("kept"),
         "passes": [{"share": p["share"], "left": p["left"], "no_via": len(p["no_via"]),
                     "status": p["assign"]["status"], "vars": p["assign"]["vars"], "cons": p["assign"]["cons"],
                     "kept": p.get("kept"),
                     "count": {"out": p["count"]["out"], "status": p["count"]["status"]} if p.get("count") else None}
                    for p in R["passes"]]}
    if R.get("low"):                                # issue 156: the high-priority balls first, then the low-priority balls
        L2 = R["low"]
        lows = [n for n, b in B.balls.items() if b.kind == "low"]
        highs = [n for n in movers if B.balls[n].kind != "low"]
        r_out = sum(1 for n in highs if is_out(B.balls[n].kind, balls[n]))
        g_left = [n for n in left if B.balls[n].kind == "low"]
        r_bound = S["bound_out"] if S["bound_out"] is None else min(len(highs), S["bound_out"])
        S["high"] = {"out": r_out, "of": len(highs), "bound": r_bound}
        S["low"] = {"out": len(lows) - len(g_left), "of": len(lows), "bound": L2["bound"],
                             "proven": L2["bound"] is not None and L2["bound"] <= len(lows) - len(g_left),
                             "status": "optimal" if L2["status"] == 0 else "time limit" if L2["status"] == 1 else L2["message"],
                             "seconds": L2["seconds"], "left": g_left}
        if L2["bound"] is not None and L2["status"] != 0:    # issue 228 (round 4 follow-up): stopped short of its bound
            S["low"]["gap"] = max(0, L2["bound"] - S["low"]["out"])
        if "retry" in L2:
            S["low"]["retry"] = L2["retry"]
        if "least" in L2:                                    # issue 167: the second solve with the count fixed
            S["low"]["least"] = L2["least"]
        if L2.get("least_log"):                              # issue 241: every cost solve of the BGA
            S["low"]["least_log"] = L2["least_log"]
        if "room" in L2:                                     # issue 211 round 4: vias the low-priority level may move
            S["low"]["room"] = L2["room"]
        if L2.get("corridor"):                               # issue 226: the corridors' room among the low-priority balls
            S["low"]["corridor"] = L2["corridor"]
        S["bound_out"] = None if r_bound is None or L2["bound"] is None else r_bound + L2["bound"]
    D = {"edge": edge_record(B, balls, by_site, ties)}           # issue 161
    if getattr(B, "corridors", None):                        # issue 226
        D["corridors"] = recs
    if B.pairs:                                              # issue 160
        D["pairs"] = pair_records(B, balls, units, set(by_site), [list(pq) for pq in R.get("crossed", [])], R.get("split_why"))
        pair_moved(B, D["pairs"], ((R.get("low") or {}).get("room") or {}).get("at"))     # issue 263
        totals["pairs_unit"] = sum(1 for r in D["pairs"] if r["unit"])
        if getattr(B, "pair_cls", None):                     # issue 222: per class and what fails
            pr_ = D["pairs"]
            totals["pairs_detail"] = {"classes": dict(sorted(collections.Counter(r.get("class") for r in pr_).items())),
                                      "fail": sum(1 for r in pr_ if r.get("fail")),
                                      "split": sum(1 for r in pr_ if any(f.startswith("split") for f in r.get("fail", []))),
                                      "left": sum(1 for r in pr_ if r["why"] == "left"),
                                      "by_layer": dict(sorted(collections.Counter(r["layer"] for r in pr_ if r["layer"]).items())),
                                      "in_line": sum(1 for r in pr_ if r.get("in_line")),
                                      "via_pairs": sum(1 for r in pr_ if r.get("vias") and r["vias"][0] and r["vias"][1])}
    if "route_cut" in R:                                     # issue 196 follow-up: what [solve] route_time cut off
        D["route_cut"] = R["route_cut"]
    if "limit" in R:                                         # issue 245: [solve] limit = "nodes", the time safety's hits
        D["limit"] = R["limit"]
    if "neck_rounds" in R:                                   # issue 213: the neck guard's rounds
        D["neck_rounds"] = R["neck_rounds"]
    if "cells" in R:                                         # issue 220 (round 3): the cells the paths could not draw
        D["cells"] = R["cells"]
    for k in ("path_rounds", "guard", "small_window", "levels", "frozen"):     # issue 232 (K323): the paths' rounds, the guard's
        if k in R:                                                   # list; 235; 243 ([solve] levels = "three")
            D[k] = R[k]
    if more:
        for kind in ("via", "low"):
            k = [n for n, b in B.balls.items() if b.kind == kind]
            totals[kind] = len(k)
            totals[kind + "_out"] = sum(1 for n in k if is_out(kind, balls[n]))
        D["planes"] = planes
        D["ties"] = [dict({"balls": t, "net": B.balls[t[0]].net}, **_diag_of(B, t)) for t in ties]
        D["reserves"] = [{"net": r["net"], "rect": r["rect"], "sites": [list(s) for s in r["sites"]],
                          "vias": [list(s) for s in r["sites"] if s in by_site and B.balls[by_site[s][0]].net == r["net"]]}
                         for r in B.reserves]
    if getattr(B, "block_outlines", None):                       # issue 223: each block one polygon per piece
        D["outlines"] = outlines_record(B)
        totals["block_pieces"] = {"%s %s" % (k[1], k[0]): len(v["pieces"])
                                  for k, v in sorted(B.block_outlines.items(), key=lambda kv: (kv[0][1], kv[0][0]))}
    if getattr(B, "block_edges", None) or getattr(B, "block_open", None):    # issue 196 follow-up
        D["blocks_closed"] = {"edges": {L: len(e) for L, e in sorted(B.block_edges.items())},
                              "open": [{"net": k[0], "layer": k[1], "pinned": v} for k, v in sorted(B.block_open.items())]}
    if "more_vias" in R:                                          # issue 252: [caps] more_vias
        D["more_vias"] = [dict(m) for m in R["more_vias"]]
    if getattr(B, "floors", None):                                # issue 267: per net, the balls with a via of their own
        D["own_via"] = own_via_record(B, balls, ties, D.get("more_vias") or ())
    if B.cap_parts:                                               # issue 76: the back-side capacitors
        D["capacitors"] = cap_records(P, B, R.get("caps") or {}, balls, by_site)
    if "own_vias" in R:                                           # issue 295: the parts' own ground vias (no ball's;
        on_ = collections.defaultdict(list)                       # not in "vias", totals.vias, own_via, planes)
        for r in (D.get("capacitors") or {}).get("placed", []):
            if r["gnd_pad"].get("own"):
                on_[tuple(r["gnd_pad"]["site"])].append(r["ref"])
        D["own_vias"] = [{"site": list(m["site"]), "pos": list(B.via_xy(tuple(m["site"]))), "net": m["net"],
                          "refs": sorted(on_.get(tuple(m["site"]), []), key=data._ref_key)} for m in R["own_vias"]]
        totals["own_vias"] = len(D["own_vias"])
    if any(b.kind == "track" and b.unit for b in B.balls.values()):   # issue 178: the wide = "unit" tracks
        D["small"] = small_record(B, balls)
    if getattr(B, "width_entries", None):                    # issue 279: the [[width]] entries
        D["widths"] = widths_record(B, balls)
    if B.small_first:                                        # issue 188: the small supplies' level
        D["small_first"] = small_first_record(B, balls, R.get("small_first") or {}, R.get("low"))
    return dict(D, **{
        "pitch": [B.px, B.py], "cols": B.ncol, "rows": B.nrow, "pad_layer": B.pad_layer, "layers": B.layers, "sides": B.sides,
        "centre": list(B.data_centre), "rules": B.rules, "caps": {"pad_layer": B.top_caps, "other": B.in_caps},
        "solve": S,
        "balls": balls, "vias": vias,
        "shared": [v for v in vias if len(v["balls"]) > 1],
        "left": left, "no_via": no_via, "lost": R["lost"], "crossings": crossings,
        "boundary": sorted(n for n, b in B.balls.items() if b.boundary),
        "channels": channels, "pins": pins, "groups": {}, "totals": totals})


def outlines_record(B):
    """Issue 223: per (net, layer) of the [[block]] entries of issue 196, its pieces (planning.fanout.outline): [{"net",
    "layer", "pieces", "area" (mm2, the union), "holes", "closed" (the closings: kind, at, area, way)}]."""
    from Tools.KiCadDesignTools.planning.fanout import outline
    return [{"net": k[0], "layer": k[1], "pieces": len(v["pieces"]), "area": round(sum(outline.area(pc) for pc in v["pieces"]), 4),
             "holes": sum(len(pc["holes"]) for pc in v["pieces"]), "closed": v["notes"]}
            for k, v in sorted(B.block_outlines.items(), key=lambda kv: (kv[0][1], kv[0][0]))]


def widths_record(B, balls):
    """Issue 279: per [[bga.<ref>.width]] entry {"nets", "width", "must", "k" (must: the narrow tracks its unit takes),
    "rule" (the rule file's rules that let it be wider than the area's signal width), "balls", "out", "left": [{"ball",
    "net", "why" (must: "assign": the assignment found no room for the unit with the others out; from the paths:
    "room", "ball" + "balls", "time", "cell", "cross", "budget"), ...}]}."""
    out = []
    for e in B.width_entries:
        mine = e["balls"]
        left = [n for n in mine if not balls[n]["layer"]]
        out.append({"nets": e["nets"], "width": e["width"], "must": e["must"], "k": e["k"], "rule": e["rule"], "balls": mine,
                    "out": [n for n in mine if balls[n]["layer"]],
                    "left": [dict({"ball": n, "net": B.balls[n].net}, **(balls[n]["width"].get("left") or {"why": "assign"} if e["must"] else {}))
                             for n in left]})
    return out


def small_record(B, balls):
    """Issue 178: the [[track]] wide = "unit" balls: {"balls", "out", "wide", "thin": [{"ball", "net", "layer", "why",
    "balls" (for "ball")}], "joined": [[lead, joined ball]], "layers": {layer: balls}, "power": {layer: [balls]} (on a
    power layer: the copper step keeps clear of them), "k": {net: the narrow tracks' room it takes}}."""
    mine = [n for n, b in B.balls.items() if b.kind == "track" and b.unit]
    key = lambda n: (B.balls[n].r, B.balls[n].c)
    out = [n for n in mine if balls[n]["layer"]]
    rec = {"balls": len(mine), "out": len(out), "wide": sum(1 for n in out if balls[n].get("wide")),
           "thin": [dict({"ball": n, "net": B.balls[n].net, "layer": balls[n]["layer"]}, **(balls[n].get("thin") or {"why": "count"}))
                    for n in sorted(out, key=key) if not balls[n].get("join") and not balls[n].get("wide")],
           "joined": [[balls[n]["join"], n] for n in sorted(out, key=key) if balls[n].get("join")],
           "layers": dict(sorted(collections.Counter(balls[n]["layer"] for n in out).items())),
           "k": {B.balls[n].net: B.balls[n].unit for n in sorted(mine, key=lambda n: B.balls[n].net)}}
    power = [L for L in B.layers if L not in B.sig_layers]
    if power:
        rec["power"] = {L: sorted((n for n in out if balls[n]["layer"] == L), key=key) for L in power}
    return rec


def small_first_record(B, balls, S, lows=None):
    """Issue 188: the small supplies' level. {"level": the solve (status, seconds, vars, cons, count: the high-priority balls it
    had to keep out, out, thin: tracks it left thin to the field's edge, thin_mm, mm), "kept": which solve the
    assignment is from, "balls", "out", "fixed" (paths the later solves kept), "joined": [[lead, joined ball, "ball" |
    "via"]], "classes": {width: balls}, "layers": {layer: balls}, "power": {power layer: [balls]}, "thin": [{"ball",
    "steps"}] the model's thin starts (steps before the class width; null: thin to the edge), "low": {"lost",
    "freed", "by", "other"} (model.py _small_blockers: the low-priority balls that get out only with the small supplies'
    paths opened, and whose paths hold them)}."""
    mine = sorted((n for n, b in B.balls.items() if b.kind == "track" and b.small), key=lambda n: (B.balls[n].r, B.balls[n].c))
    out = [n for n in mine if balls[n]["layer"]]
    rec = {"level": S.get("level"), "kept": S.get("kept"), "balls": len(mine), "out": len(out),
           "fixed": sum(1 for n in mine if balls[n]["small"]["fixed"]),
           "joined": [[balls[n]["join"], n, balls[n]["join_kind"]] for n in out if balls[n].get("join")],
           "classes": {"%g" % w: k for w, k in sorted(collections.Counter(B.balls[n].width for n in mine).items())},
           "layers": dict(sorted(collections.Counter(balls[n]["layer"] for n in out).items())),
           "thin": [{"ball": n, "steps": balls[n]["small"]["thin"]} for n in out if balls[n]["small"]["fixed"] and balls[n]["small"]["thin"] != 0]}
    power = [L for L in B.layers if L not in B.sig_layers]
    if power:
        rec["power"] = {L: [n for n in out if balls[n]["layer"] == L] for L in power}
    # the vias that hold each thin start (the other balls' vias at the sides of the strips it crosses thin)
    at = collections.defaultdict(list)
    for n, d in balls.items():
        if d["via"]:
            at[tuple(d["via"]["site"])].append(n)
    for t in rec["thin"]:
        d = balls[t["ball"]]
        nd = [tuple(q) for q in d["nodes"] or []]
        k = len(nd) - 1 if t["steps"] is None else t["steps"]
        held = set()
        for a, c in zip(nd[:k + 1], nd[1:k + 1]):
            fl, _ = B.flank(d["layer"], min(a, c), max(a, c))
            held |= {m for s in fl for m in at.get(s, []) if B.balls[m].net != B.balls[t["ball"]].net}
        t["held_by"] = sorted(held, key=lambda m: (B.balls[m].r, B.balls[m].c))
    must = [n for n in mine if B.balls[n].must]              # third round: the tracks whose class width is required
    if must:
        laid = bool((S.get("level") or {}).get("lanes"))     # issue 211: a planned lane that starts thin is short too
        rec["must"] = {"balls": must, "short": [t for t in rec["thin"] if (t["steps"] is None or laid) and B.balls[t["ball"]].must]
                       + [{"ball": n, "steps": None, "held_by": [], "why": "no fixed path"} for n in must
                          if balls[n]["layer"] and not balls[n].get("join") and not balls[n]["small"]["fixed"]]}
    if lows and lows.get("small"):
        rec["low"] = {k: lows["small"][k] for k in ("lost", "freed", "by", "other")}
    return rec


def cap_records(P, B, C, balls, by_site):
    """Issue 76: the product's "capacitors" of one BGA from the worker's result (model.cap_result): "layer", "side",
    "placed" (each with its footprint, position (the footprint's origin, BGA-centre mm), turn, courtyard, and per pad
    its box, site, via position, the ball(s) on that via, the way (in, touch, stub) and the stub's points), "not" (ref,
    why: site / via / room / ball / time, text), "rails" (per rail: wanted, placed, ball-to-capacitor distances, ways,
    in the signal rings) and "totals"."""
    spec = {c["ref"]: c for c in B.cap_parts}
    placed = []
    for r in sorted(C.get("placed", []), key=lambda r: data._ref_key(r["ref"])):
        c = spec[r["ref"]]
        rec = {"ref": r["ref"], "lib": c["lib"], "rail": c["rail"], "gnd": c["gnd"], "pos": r["pos"], "theta": r["theta"],
               "centre": r["centre"], "court": r["court"], "ring": r["ring"], "far": r["far"], "dist": r["dist"], "stub": r["stub"],
               "width": r["width"]}
        for k in ("crt", "covers", "moved", "move"):         # issue 229; issue 232 (moved, move)
            if k in r:
                rec[k] = r[k]
        if c.get("ret"):                                     # issue 229: its return pad on a plane net, not ground
            rec["ret"] = True
        for side, key in (("rail", "rail"), ("gnd", "gnd")):
            p = r[side]
            s = tuple(p["site"]) if p["site"] is not None else None      # issue 196 part 2: None on a pad block
            rec[key + "_pad"] = {"num": c["pads"][side]["num"], "net": p["net"], "box": p["box"], "site": list(s) if s else None,
                                 "via": list(B.via_xy(s)) if s else None, "balls": sorted(by_site.get(s, [])) if s else [],
                                 "kind": p["kind"], "path": p["path"], "len": p["len"]}
            if "reach" in p:                                 # issue 232: pad edge to via edge
                rec[key + "_pad"]["reach"] = p["reach"]
            if p.get("own"):                                 # issue 295: on a via of the part's own (no ball's)
                rec[key + "_pad"]["own"] = True
        placed.append(rec)
    nots = sorted(C.get("not", []), key=lambda r: data._ref_key(r["ref"]))
    rails = {}
    for c in B.cap_parts:
        d = rails.setdefault(c["rail"], {"wanted": 0, "placed": 0, "dist": [], "in": 0, "touch": 0, "stub": 0, "in_rings": 0})
        if (getattr(B, "pad_blocks", None) or {}).get(c["rail"]):
            d.setdefault("block", 0)                         # issue 196 part 2
        d["wanted"] += 1
    for r in placed:
        d = rails[r["rail"]]
        d["placed"] += 1
        d["dist"].append(r["dist"])
        for k in ("rail_pad", "gnd_pad"):
            d[r[k]["kind"]] = d.get(r[k]["kind"], 0) + 1
        d["in_rings"] += bool(r["ring"])
    for d in rails.values():
        ds = sorted(d.pop("dist"))
        d["dist_median"] = round(ds[len(ds) // 2] if len(ds) % 2 else (ds[len(ds) // 2 - 1] + ds[len(ds) // 2]) / 2, 3) if ds else None
        d["dist_max"] = round(max(ds), 3) if ds else None
    kinds = collections.Counter(r[k]["kind"] for r in placed for k in ("rail_pad", "gnd_pad"))
    totals = {"wanted": len(B.cap_parts), "placed": len(placed), "in_rings": sum(1 for r in placed if r["ring"]),
              "in": kinds.get("in", 0), "touch": kinds.get("touch", 0), "stub": kinds.get("stub", 0),
              "narrow_stubs": sum(1 for r in placed if r["width"] < (min([P.caps["stub_width"]] + list(spec[r["ref"]]["pads"]["rail"]["size"]))
                                                                     if P.caps.get("_stub_pad") else P.caps["stub_width"]) - 1e-9),
              "not": dict(sorted(collections.Counter(r["why"] for r in nots).items()))}
    if any(c.get("own") for c in B.cap_parts):              # issue 295: ground pads on a via of their own
        totals["own_ground"] = sum(1 for r in placed if r["gnd_pad"].get("own"))
    out = {"layer": B.cap_layer, "side": "B" if B.cap_layer != "L1" else "F", "placed": placed, "not": nots,
           "rails": dict(sorted(rails.items())), "totals": totals, "rounds": C.get("rounds", []), "baseline": C.get("baseline"),
           "candidates": C.get("candidates", 0), "banned": C.get("banned", 0), "values": data.caps_values(P)}
    if "near_block" in C:                                    # issue 196 follow-up
        out["near_block"] = C["near_block"]
    if "bound" in C:                                         # issue 186: [caps] solve = "count"
        out["bound"] = C["bound"]
    if P.caps["gap"]:                                        # issue 186, third round: pad centre to its via centre
        pv = sorted(math.hypot(r[k]["box"]["centre"][0] - r[k]["via"][0], r[k]["box"]["centre"][1] - r[k]["via"][1])
                    for r in placed for k in ("rail_pad", "gnd_pad") if r[k]["via"])
        totals["pad_via"] = [round(pv[len(pv) // 2], 3), round(pv[min(len(pv) - 1, int(0.9 * len(pv)))], 3)] if pv else None
    if P.caps["pair"]:                                       # issue 216: ground vias by the parts' pads on them
        on = collections.Counter(tuple(r["gnd_pad"]["site"]) for r in placed if r["gnd_pad"]["site"])
        totals["ground_vias"] = {str(n): m for n, m in sorted(collections.Counter(on.values()).items())}
        totals["shared"] = sorted(sorted((r["ref"] for r in placed if r["gnd_pad"]["site"] and tuple(r["gnd_pad"]["site"]) == s),
                                         key=data._ref_key) for s, n in on.items() if n > 1)
    if P.caps.get("part_gap") is not None:                   # issue 229: two parts on one rail via (the last resort),
        on_r = collections.Counter(tuple(r["rail_pad"]["site"]) for r in placed if r["rail_pad"]["site"])     # each listed
        totals["rail_shared"] = sorted(sorted((r["ref"] for r in placed if r["rail_pad"]["site"] and tuple(r["rail_pad"]["site"]) == s),
                                              key=data._ref_key) for s, n in on_r.items() if n > 1)
        totals["on_stub"] = sum(1 for r in placed if r["rail_pad"]["kind"] in ("stub", "block") and r["gnd_pad"]["kind"] == "stub")
        totals["covers"] = sum(1 for r in placed if r.get("covers"))
        cs = [(r["ref"], cap_box_of(r["crt"])) for r in placed if r.get("crt")]
        totals["courtyards_overlap"] = sum(1 for i, (ra, a) in enumerate(cs) for rb, b in cs[i + 1:]
                                           if caps_mod().box_sep(a, b) < caps_mod().CRT_MIN - 1e-9)
        # issue 259: pad_gap_min over the pad pairs part_gap applies to; two pads of one net on one via site (a shared
        # via, parts.py's exemption) apart in shared_pad_gap_min (reporting only)
        bx = [[(r[k], cap_box(r[k]["box"])) for k in ("rail_pad", "gnd_pad")] for r in placed]
        gaps, shared_gaps = [], []
        for i, pa in enumerate(bx):
            for pb in bx[i + 1:]:
                if math.hypot(pa[0][1].c[0] - pb[0][1].c[0], pa[0][1].c[1] - pb[0][1].c[1]) >= 4.0:
                    continue
                for x, X in pa:
                    for y, Y in pb:
                        one = x.get("net") == y.get("net") and x.get("site") is not None and x.get("site") == y.get("site")
                        (shared_gaps if one else gaps).append(caps_mod().box_dist(X, Y))
        totals["pad_gap_min"] = round(min(gaps), 4) if gaps else None
        totals["shared_pad_gap_min"] = round(min(shared_gaps), 4) if shared_gaps else None
    if getattr(B, "pad_blocks", None):                       # issue 196 part 2: the pad blocks (drawn as zones)
        totals["block"] = kinds.get("block", 0)
        out["pad_blocks"] = [{"net": net, "layer": pb["layer"], "pieces": [outline.as_json(pc) for pc in pb["pieces"]],     # issue 223
                              "area": round(sum(outline.area(pc) for pc in pb["pieces"]), 4),
                              "margin": pb["margin"], "vias": pb["vias"],
                              "pads": sorted(r["ref"] for r in placed if r["rail"] == net and r["rail_pad"]["kind"] == "block"),
                              **({"yield": dict(C["yield"][net], clearance=B.rules["clearance"])} if net in (C.get("yield") or {}) else {})}
                             for net, pb in sorted(B.pad_blocks.items())]
    if P.caps["clear"] is not None:                          # issue 186, third round
        out["clear"] = {"mm": P.caps["clear"], "off": list(B.clear_off), "pinned": list(B.clear_pinned)}
    for k in ("yield_pairs", "diagonal", "rail_shared", "clash", "cands_per_part", "two_step"):     # issue 220: the joint yield check, [caps] diagonal;
                                                                      # issue 229: the shared supply vias, the clashes
        if k in C:
            out[k] = C[k]
    for k in ("backoff", "keep_exit", "low", "one_more"):       # issue 186, second round: the back-off; issue 259: one_more
        if k in C:
            out[k] = C[k]
        totals["angles"] = dict(sorted(collections.Counter("%s %s" % (str(r["lib"]).split(":")[-1], "diag" if r["theta"] % 90 else "ortho")
                                                           for r in placed).items()))
    return out


def cap_box(d):
    """A pad's box of the product as a caps.Box."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    return caps.Box(d["centre"], d["u"], d["v"], d["half"][0], d["half"][1], d.get("rr", 0.0))


def caps_mod():
    from Tools.KiCadDesignTools.planning.fanout import caps
    return caps


def cap_box_of(crt):
    """Issue 229: a placed part's courtyard (four corners) as a caps.Box."""
    caps = caps_mod()
    b = caps.rect_of([tuple(p) for p in crt])
    if b is None:                                            # corners rounded to 0.1 um (45 degrees): from the edges
        p = [tuple(q) for q in crt]
        e1, e2 = (p[1][0] - p[0][0], p[1][1] - p[0][1]), (p[3][0] - p[0][0], p[3][1] - p[0][1])
        l1, l2 = math.hypot(*e1), math.hypot(*e2)
        b = caps.Box(((p[0][0] + p[2][0]) / 2, (p[0][1] + p[2][1]) / 2), (e1[0] / l1, e1[1] / l1), (e2[0] / l2, e2[1] / l2), l1 / 2, l2 / 2)
    return b


def verify_caps(B, D, say):
    """Issue 76, the product's own check of its capacitors: each pad joined to a via of its net at its site (the via's
    centre in the pad, its copper over the pad's edge, or a stub from inside the pad to the via's centre); no via of
    another net nearer a pad or stub than the rule area's clearance (hole to copper), none inside a courtyard but of
    the capacitor's two nets (the low-priority balls' vias counted); no two courtyards overlapping; no other net's
    path on the capacitors' layer through a courtyard; issue 196 follow-up: no pad nearer than the clearance to another
    net's pad block."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    K = D.get("capacitors")
    if not K:
        return
    R = B.rules
    via_r = R["via"] / 2
    keep = max(via_r + R["clearance"], R["hole"] / 2 + R["hole_clearance"])
    all_vias = list(D["vias"]) + [dict(v, balls=[]) for v in D.get("own_vias") or ()]     # issue 295: the parts' own too
    vias = [(tuple(v["pos"]), v["net"]) for v in all_vias]
    own_at = {tuple(v["site"]) for v in D.get("own_vias") or ()}
    ball_at = {tuple(v["site"]) for v in D["vias"]}
    own_nets = {c["gnd"] for c in B.cap_parts if c.get("own")}
    for v in D.get("own_vias") or ():                        # issue 295: a part's own via: ground, under a part, alone
        s = tuple(v["site"])
        if not v["refs"] or s in ball_at or v["net"] not in own_nets or len(s) != 2 or not (0 < s[0] < B.ncol and 0 < s[1] < B.nrow):
            say("caps: own via %s at %s: %s" % (v["net"], list(s), "no part's ground pad on it" if not v["refs"] else
                                                  "a ball's via there too" if s in ball_at else "not a lattice site inside the field's box"
                                                  if v["net"] in own_nets else "not the parts' ground net"))
    for r in K["placed"]:
        court = [tuple(p) for p in r["court"]]
        hit = caps.near_block(B, {k: cap_box(r[k]["box"]) for k in ("rail_pad", "gnd_pad")},
                              {k: r[k]["net"] for k in ("rail_pad", "gnd_pad")}, R["clearance"],
                              [(k, [tuple(q) for q in r[k]["path"]], r["width"]) for k in ("rail_pad", "gnd_pad") if r[k].get("path")])
        if hit is not None:                                  # issue 196 follow-up
            say("caps: %s pad %s (%s): %.3f mm from the pad block of %s (clearance %g)" % (
                r["ref"], r[hit[0]]["num"], r[hit[0]]["net"], hit[2], hit[1], R["clearance"]))
        for k in ("rail_pad", "gnd_pad"):
            p = r[k]
            box = cap_box(p["box"])
            if p["kind"] == "block":                         # issue 196 part 2: on its pad block, no via of its own
                pb = (getattr(B, "pad_blocks", None) or {}).get(p["net"])
                if pb is None or not all(pb["region"].contains(q, pb["margin"]) for q in box.corners()):
                    say("caps: %s pad %s: not inside the pad block of %s" % (r["ref"], p["num"], p["net"]))
                for pos, net in vias:
                    if net != p["net"] and box.dist(pos) < keep - 1e-6:
                        say("caps: %s pad %s: a via of %s %.3f from it (at least %.3f)" % (r["ref"], p["num"], net, box.dist(pos), keep))
                continue
            at = next((v for v in all_vias if v["site"] == p["site"]), None)
            if at is None or at["net"] != p["net"]:
                say("caps: %s pad %s: no via of %s at %s" % (r["ref"], p["num"], p["net"], p["site"]))
                continue
            if bool(p.get("own")) != (tuple(p["site"]) in own_at):     # issue 295: own <=> on a part's own via
                say("caps: %s pad %s: %s at %s" % (r["ref"], p["num"], "said on a via of its own, not one" if p.get("own")
                                                   else "on a part's own via, not said so", p["site"]))
            if tuple(p["site"]) in own_at and not any(c["ref"] == r["ref"] and c.get("own") for c in B.cap_parts):
                say("caps: %s pad %s: on a part's own via at %s without ground = \"own\"" % (r["ref"], p["num"], p["site"]))
            q = tuple(at["pos"])
            ok = {"in": lambda: box.inside(q, 1e-6), "touch": lambda: box.dist(q) < via_r - 1e-9,
                  "stub": lambda: bool(p["path"]) and box.inside(tuple(p["path"][0]), 1e-6) and
                  math.hypot(p["path"][-1][0] - q[0], p["path"][-1][1] - q[1]) < 1e-3}[p["kind"]]()
            if not ok:
                say("caps: %s pad %s: not joined to its via at %s (%s)" % (r["ref"], p["num"], p["site"], p["kind"]))
            for pos, net in vias:
                if net == p["net"]:
                    continue
                if box.dist(pos) < keep - 1e-6:
                    say("caps: %s pad %s: a via of %s %.3f from it (at least %.3f)" % (r["ref"], p["num"], net, box.dist(pos), keep))
                if p["path"] and any(caps.seg_pt(pos, a, b) < keep + r["width"] / 2 - 1e-6 for a, b in zip(p["path"], p["path"][1:])):
                    say("caps: %s pad %s: a via of %s too near its stub" % (r["ref"], p["num"], net))
        for pos, net in vias:
            if net not in (r["rail"], r["gnd"]) and caps.in_poly(pos, court):
                say("caps: %s: a via of %s inside its courtyard" % (r["ref"], net))
        for n, d in D["balls"].items():
            if d.get("layer") == K["layer"] and d.get("path") and B.balls[n].net not in (r["rail"], r["gnd"]):
                pts = ([d["via"]["pos"]] if d.get("via") else []) + d["path"]
                if any(caps.poly_seg(court, tuple(a), tuple(b)) <= 0.0 for a, b in zip(pts, pts[1:])):
                    say("caps: %s: ball %s's path on %s runs under it" % (r["ref"], n, K["layer"]))
            if B.balls[n].kind == "low" and d.get("via") and caps.in_poly(tuple(d["via"]["pos"]), court):
                say("caps: %s: low-priority ball %s's via inside its courtyard" % (r["ref"], n))
    gap = (K.get("values") or {}).get("gap")
    if gap:                                                  # issue 186, third round: the pads of two parts gap apart
        boxes = [(r["ref"], [cap_box(r[k]["box"]) for k in ("rail_pad", "gnd_pad")]) for r in K["placed"]]
        own = {r["ref"]: data.gap_of(gap, r["lib"]) for r in K["placed"]}      # issue 216: per package
        for i, (ra, pa) in enumerate(boxes):
            for rb, pb in boxes[i + 1:]:
                if math.hypot(pa[0].c[0] - pb[0].c[0], pa[0].c[1] - pb[0].c[1]) > 4.0:
                    continue
                d = min(x.seg_dist(q0, q1) for x in pa for y in pb for q0, q1 in zip(y.corners(), y.corners()[1:] + y.corners()[:1]))
                g = max(own[ra], own[rb])
                if d < g - 1e-6:
                    say("caps: the pads of %s and %s %.3f apart (gap %.3f)" % (ra, rb, d, g))
    pg = (K.get("values") or {}).get("part_gap")
    if pg:                                                   # issue 229: the courtyards apart, the pads part_gap apart
        cs = [(r, cap_box_of(r["crt"])) for r in K["placed"] if r.get("crt")]
        for i, (ra, a) in enumerate(cs):
            for rb, b in cs[i + 1:]:
                if math.hypot(a.c[0] - b.c[0], a.c[1] - b.c[1]) > 4.0:
                    continue
                if caps.box_sep(a, b) < caps.CRT_MIN - 1e-9:
                    say("caps: the courtyards of %s and %s overlap (%.3f mm)" % (ra["ref"], rb["ref"], caps.box_sep(a, b)))
                for ka in ("rail_pad", "gnd_pad"):
                    for kb in ("rail_pad", "gnd_pad"):
                        pa_, pb_ = ra[ka], rb[kb]
                        if pa_["net"] == pb_["net"] and pa_["site"] and pa_["site"] == pb_["site"]:
                            continue                         # two pads on one shared via
                        d = caps.box_dist(cap_box(pa_["box"]), cap_box(pb_["box"]))
                        if d < pg - 1e-6:
                            say("caps: the pads of %s and %s %.3f apart (part_gap %.3f)" % (ra["ref"], rb["ref"], d, pg))
    rects = [(r["ref"], [tuple(p) for p in r["court"]]) for r in K["placed"]]
    for i, (ra, pa) in enumerate(rects):
        ba = caps.rect_of(pa)
        for rb, pb in rects[i + 1:]:
            bb = caps.rect_of(pb)
            if ba is not None and bb is not None:
                hit = ba.meets(bb)
            else:
                hit = any(caps.in_poly(p, pb) for p in pa) or any(caps.in_poly(p, pa) for p in pb)
            if hit:
                say("caps: the courtyards of %s and %s overlap" % (ra, rb))


def dumps(prod):
    """The product as JSON text: one ball, one via per line (a diff of two runs reads ball by ball)."""
    import json
    j = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)
    o = ["{"]
    for k in sorted(k for k in prod if k != "bga"):
        o.append(' %s: %s,' % (j(k), j(prod[k])))
    o.append(' "bga": {')
    refs = sorted(prod["bga"])
    for ref in refs:
        D = prod["bga"][ref]
        o.append('  %s: {' % j(ref))
        keys = sorted(D)
        for k in keys:
            end = "" if k == keys[-1] else ","
            if k == "balls":
                o.append('   "balls": {\n' + ",\n".join('    %s: %s' % (j(n), j(D[k][n])) for n in D[k]) + "\n   }" + end)
            elif k in ("vias", "shared", "pairs") and D[k]:
                o.append('   %s: [\n' % j(k) + ",\n".join("    " + j(v) for v in D[k]) + "\n   ]" + end)
            elif k == "capacitors":                          # issue 76: one capacitor per line
                K = D[k]
                parts = []
                for kk in sorted(K):
                    if kk in ("placed", "not") and K[kk]:
                        parts.append('    %s: [\n' % j(kk) + ",\n".join("     " + j(v) for v in K[kk]) + "\n    ]")
                    else:
                        parts.append('    %s: %s' % (j(kk), j(K[kk])))
                o.append('   "capacitors": {\n' + ",\n".join(parts) + "\n   }" + end)
            elif k == "fill":                                # issue 187: one via, one site not filled per line
                F = D[k]
                parts = []
                for kk in sorted(F):
                    if kk in ("vias", "not") and F[kk]:
                        parts.append('    %s: [\n' % j(kk) + ",\n".join("     " + j(v) for v in F[kk]) + "\n    ]")
                    else:
                        parts.append('    %s: %s' % (j(kk), j(F[kk])))
                o.append('   "fill": {\n' + ",\n".join(parts) + "\n   }" + end)
            elif k == "groups" and D[k]:
                o.append('   "groups": {\n' + ",\n".join('    %s: %s' % (j(n), j(g)) for n, g in D[k].items()) + "\n   }" + end)
            else:
                o.append('   %s: %s%s' % (j(k), j(D[k]), end))
        o.append("  }" + ("" if ref == refs[-1] else ","))
    o.append(" }")
    o.append("}")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------------------------------------------- stub order
def _clockwise(stubs):
    """[(name, net, pos)] round the BGA centre clockwise (north, east, south, west), cut at the widest gap."""
    if not stubs:
        return []
    key = sorted(stubs, key=lambda s: (math.atan2(s[2][0], -s[2][1]) % (2 * math.pi), s[0]))
    ang = [math.atan2(s[2][0], -s[2][1]) % (2 * math.pi) for s in key]
    gaps = [((ang[(i + 1) % len(ang)] - ang[i]) % (2 * math.pi) or (2 * math.pi if len(ang) == 1 else 0.0), i) for i in range(len(ang))]
    cut = max(gaps, key=lambda g: (g[0], -g[1]))[1] + 1
    return key[cut:] + key[:cut]


def inversions(seq, wanted):
    """Pairs of `seq` (nets) that stand the other way round in `wanted`; nets not in both are left out."""
    rank = {n: i for i, n in enumerate(wanted)}
    r = [rank[n] for n in seq if n in rank]
    return sum(1 for i in range(len(r)) for j in range(i + 1, len(r)) if r[i] > r[j])


def _orders(P, prod):
    for ref, B in P.bgas.items():
        D = prod["bga"][ref]
        for g in B.groups:
            mem = [(n, d["net"], d["exit"]["pos"]) for n, d in D["balls"].items() if d["group"] == g["name"] and d["exit"]]
            seq = _clockwise(mem)
            rec = {"stubs": [{"ball": n, "net": net, "layer": D["balls"][n]["layer"], "side": D["balls"][n]["exit"]["side"],
                              "pos": pos} for n, net, pos in seq],
                   "order": [net for _, net, _ in seq], "wanted": None, "inversions": None, "swaps": [], "inversions_after": None}
            wanted = None
            if g["order"]:
                wanted = list(g["order"])
            elif g["peer"]:
                if g["peer"] not in P.bgas:
                    raise data.FanError("group %s: peer %s has no [bga] table" % (g["name"], g["peer"]))
                nets = {net for _, net, _ in mem}
                far = [(n, d["net"], d["exit"]["pos"]) for n, d in prod["bga"][g["peer"]]["balls"].items()
                       if d["net"] in nets and d["exit"]]
                wanted = [net for _, net, _ in _clockwise(far)][::-1]       # the far end read counter-clockwise
            if wanted is not None:
                rec["wanted"] = wanted
                rec["inversions"] = inversions(rec["order"], wanted)
                rank = {n: i for i, n in enumerate(wanted)}
                movable = [i for i, net in enumerate(rec["order"]) if net in rank and data._match(g["swap"], net)]
                new = list(rec["order"])
                for i, net in zip(movable, sorted((rec["order"][i] for i in movable), key=rank.get)):
                    new[i] = net
                rec["swaps"] = [{"ball": seq[i][0], "net": rec["order"][i], "takes": new[i]} for i in movable if new[i] != rec["order"][i]]
                rec["inversions_after"] = inversions(new, wanted)
            D["groups"][g["name"]] = rec


# ---------------------------------------------------------------------------------------------------- the check
def verify_frozen(B, D, say):
    """Issue 299: level 1's signals, laid and frozen ("frozen"), are in the product as level 1 laid them: each one level 1
    got out keeps its via site, its layer and its track's points, and each pair level 1 laid as a unit is one."""
    F = D.get("frozen")
    if not F:
        return
    unit = {tuple(r["balls"]) for r in D.get("pairs", []) if r.get("unit")}
    for n, r in sorted(F["balls"].items()):
        d = D["balls"].get(n) or {}
        if not r.get("layer"):
            continue
        site = (d.get("via") or {}).get("site")
        if d.get("layer") != r["layer"] or (list(site) if site is not None else None) != r.get("site") or \
                (r.get("nodes") is not None and [list(q) for q in d.get("nodes") or []] != r["nodes"]):
            say("level 1's ball %s is not where level 1 laid it (frozen: %s %s; now %s %s)" % (n, r["layer"], r.get("site"), d.get("layer"), site))
    for pq in F.get("units", []):
        if tuple(pq) not in unit and tuple(reversed(pq)) not in unit:
            say("level 1's pair %s / %s is no longer one unit" % tuple(pq))


def verify(P, prod):
    bad = []
    for ref, B in P.bgas.items():
        D = prod["bga"].get(ref)
        if D is None:
            bad.append("%s: not in the product" % ref)
            continue
        say = lambda msg: bad.append("%s: %s" % (ref, msg))
        if set(D["balls"]) != set(B.balls):
            say("the balls differ from the geometry")
            continue
        share = D["solve"]["share"]
        # issue 228 (round 4 follow-up): a solve the later steps hung on that gave no answer, or the low-priority level
        # stopped at its time limit short of its bound (after its retry): listed, not passed silently
        lu_ = ((D.get("capacitors") or {}).get("low") or {})
        if lu_.get("unknown"):
            at_ = lu_.get("at")
            if at_ is None:
                say("the low-priority count before the parts found nothing in its time ([solve] unknown = \"go\"): the "
                    "low-priority watch and the via need were left out")
            for x in at_ or ():                              # issue 251: where it ran, and what it gave
                what = "found nothing in its time" if x.get("out") is None else "stopped at %d out without proving it" % x["out"]
                if x.get("stage") == "before":
                    say("the low-priority count before the parts %s ([solve] unknown = \"go\"): %s" % (
                        what, "the low-priority watch and the via need were left out" if x.get("out") is None else
                        "its answer was taken as it stands"))
                else:
                    say("a low-priority count in the parts' back-off %s ([solve] unknown = \"go\"): its answer was "
                        "taken as it stands" % what)
        Ph_ = (D["solve"].get("low") or {})
        if Ph_.get("status") not in (None, "optimal") and not Ph_.get("proven"):
            say("the low-priority level stopped at its time limit: %s / %s out, bound %s (gap %s)%s" % (
                Ph_.get("out"), Ph_.get("of"), Ph_.get("bound"), Ph_.get("gap"),
                ", retried %s s" % Ph_["retry"]["limit"] if Ph_.get("retry") else ""))
        if B.cap_parts:                                           # issue 76
            verify_caps(B, D, say)
        verify_frozen(B, D, say)                                  # issue 299
        ties = [t["balls"] for t in D.get("ties", [])]
        steps = steps_of(B, {n: d["via"] for n, d in D["balls"].items()}, ties) if B.planes else {}
        policy = lambda n: B.planes[B.balls[n].policy] if B.balls[n].kind == "plane" and B.balls[n].policy is not None else None
        at_site = collections.defaultdict(list)
        # issue 240: the lines of a kept small-supply window (laid at 0.2 or released) were laid again on every layer of
        # their entry (Ball.win_layers); every other line, the assignment's, on its prefer layers (Ball.layers)
        relaid = {n for w in (D.get("small_window") or {}).get("windows", []) if w.get("kept") for n in w.get("lines") or []}
        # issue 247: a best-effort lane the placing model took (lanes = "choose") on any layer of its entry
        relaid |= {n for g in ((((D.get("small_first") or {}).get("level") or {}).get("lanes") or {}).get("groups") or [])
                   if g.get("choice") is not None for n in g["balls"]}
        for n, d in D["balls"].items():
            b = B.balls[n]
            if d["via"]:
                s = tuple(d["via"]["site"])
                at_site[s].append(n)
                if s not in b.corners() and B.out_sites.get(s) != n and n not in B.empty_sites.get(s, ()) and \
                        n not in (getattr(B, "mid_sites", None) or {}).get(s, ()):        # issue 226: a corridor midpoint
                    say("ball %s: via site %s is not at one of its corners (nor its outward site)" % (n, s))
                if s in B.closed:
                    say("ball %s: via at %s inside a power channel" % (n, s))
                if s not in b.sites:
                    say("ball %s: via at %s, allowed %s (block, pin, channel or reserved rectangle)" % (n, s, b.sites))
            if b.kind == "nc" and (d["via"] or d["layer"]):
                say("ball %s has no net but a via or a layer" % n)
            if b.kind in ("plane", "track") and not d["via"] and not steps.get(n) and n not in D["no_via"]:
                say("supply ball %s has no via and is not listed" % n)
            if steps.get(n) and steps[n] > policy(n)["reach"]:
                say("plane ball %s: %d ties to a ball with a via of its own, reach %d" % (n, steps[n], policy(n)["reach"]))
            if b.kind in ("plane", "via") and d["layer"]:
                say("%s ball %s leaves on a layer" % (b.kind, n))
            if d["layer"]:
                allowed = list(b.layers)                     # issue 235 step 8: a window may lay a small supply with
                if b.win_layers and n in relaid:             # prefer on all its layers (issue 240: laid or released)
                    allowed += [L for L in b.win_layers if L not in allowed]
                if d["layer"] not in allowed:
                    say("ball %s leaves on %s, allowed %s" % (n, d["layer"], allowed))
                if (d["layer"] == B.pad_layer) != (d["via"] is None):
                    say("ball %s: layer %s %s a via" % (n, d["layer"], "with" if d["via"] else "without"))
                if d.get("join_kind") == "ball":             # issue 188: on its lead's via, a neighbour of its net
                    lead = D["balls"].get(d["join"]) or {}
                    if not (d["via"] and lead.get("via") and lead["via"]["site"] == d["via"]["site"] and lead.get("layer") == d["layer"]
                            and lead.get("nodes") and (d["join"], n, tuple(d["via"]["site"])) in set(B.ball_joins)):
                        say("ball %s: joined to %s on one via, not a join it may take (neighbours of one net, join = \"ball\", "
                            "their common corner, the lead out on the same layer)" % (n, d["join"]))
                elif d.get("join_kind") == "tie":            # issue 252: a via of its own, tied to its lead on the pad layer
                    lead = D["balls"].get(d["join"]) or {}
                    if not (d["via"] and lead.get("via") and lead["via"]["site"] != d["via"]["site"] and lead.get("layer") == d["layer"]
                            and lead.get("nodes") and frozenset((d["join"], n)) in {frozenset(t[:2]) for t in getattr(B, "tie_joins", ())}):
                        say("ball %s: tied to %s, not a tie join it may take (orthogonal neighbours of one net joined by "
                            "their entry, a via each, the lead out on the same layer)" % (n, d["join"]))
                    elif lead.get("join"):
                        say("ball %s: tied to %s, which is joined itself" % (n, d["join"]))
                elif d.get("join"):                          # issue 178: its track is its lead's, from the lead's via
                    lead = D["balls"].get(d["join"]) or {}
                    if not (b.join and d["via"] and lead.get("via") and lead.get("layer") == d["layer"] and lead.get("nodes")
                            and (d["join"], tuple(lead["via"]["site"]), tuple(d["via"]["site"])) in
                            {(p_, s1, s2) for p_, q_, s1, s2 in B.join_cands if q_ == n} |
                            {(q_, s2, s1) for p_, q_, s1, s2 in B.join_cands if p_ == n}):
                        say("ball %s: joined to %s, not a join it may take (neighbours of one net, vias one pitch apart, "
                            "the lead out on the same layer)" % (n, d["join"]))
                    elif lead.get("join"):
                        say("ball %s: joined to %s, which is joined itself" % (n, d["join"]))
                else:
                    bad += ["%s: %s" % (ref, m) for m in _check_path(B, n, b, d)]
            elif b.kind in ("signal", "low") and d["via"]:
                say("ball %s is left but has a via" % n)
        stray = set()                                        # issue 268: a more via of a ball the BGA does not have
        for m in D.get("more_vias") or ():                   # issue 252: a more via, joined to its ball by the half-diagonal
            n, s = m["ball"], tuple(m["site"])
            b = B.balls.get(n)
            if b is None or b.net != m["net"] or not b.may_more(s):     # issue 268: the models' rule (Ball.may_more)
                say("more via %s at %s: not a corner site its ball %s may use" % (m["net"], list(s), n))
            elif (D["balls"][n].get("via") or {}).get("site") == list(s) or s in B.closed:
                say("more via %s at %s: the site of its ball's own via or a power channel" % (m["net"], list(s)))
            if b is None:                                    # (issue 268: every listed more via counted, a finding too,
                stray.add(s)                                 # so that it is not a second "totals" finding)
            else:
                at_site[s].append(n)
        for s, names in at_site.items():
            nets = {B.balls[n].net for n in names}
            if len(nets) > 1:
                say("site %s holds vias of %s" % (s, sorted(nets)))
            pl = policy(names[0])
            if pl is not None:
                if len(names) > pl["per_via"]:
                    say("site %s: %d balls of %s on one via, per_via %d" % (s, len(names), B.balls[names[0]].net, pl["per_via"]))
            elif len(names) == 2 and any(D["balls"][n].get("join_kind") == "ball" for n in names):
                pass                                         # issue 188: a join on one via (checked with the ball)
            elif len(names) > 1 and (any(B.balls[n].kind != "plane" for n in names) or len(names) > share):
                say("site %s is shared by %s (%d ball(s) per via allowed, plane balls only)" % (s, names, share))
        shared = sorted(tuple(v["site"]) for v in D["shared"])
        if shared != sorted(s for s, names in at_site.items() if len(names) > 1):
            say("the list of shared vias does not match the vias")
        capped = [s for s in shared if policy(at_site[s][0]) is None and not any(D["balls"][n].get("join_kind") == "ball" for n in at_site[s])]
        if P.share["max"] is not None and len(capped) > P.share["max"]:
            say("%d shared vias, share.max is %s" % (len(capped), P.share["max"]))
        # issue 153: the ties, the plane nets' numbers, the soft channels, the reserved rectangles
        tie_strips = set()
        diag_sites = collections.Counter()
        pad_nodes = {tuple(q) for n, d in D["balls"].items() if d["layer"] == B.pad_layer for q in d["nodes"] or []}
        for p, q in ties:
            bp, bq = B.balls.get(p), B.balls.get(q)
            ds = B.diag_site((bp.c, bp.r), (bq.c, bq.r)) if bp is not None and bq is not None and B.diag else None
            if ds is not None:                               # issue 167: a diagonal tie through an empty via site
                if bp.net != bq.net or policy(p) is None or not policy(p)["reach"]:
                    say("tie %s-%s: not two diagonal neighbours of a plane net with reach" % (p, q))
                    continue
                diag_sites[ds] += 1
                if ds in at_site:
                    say("diagonal tie %s-%s: a via at %s, the site it passes" % (p, q, list(ds)))
                if ds in pad_nodes:
                    say("diagonal tie %s-%s: a %s track through %s, the site it passes" % (p, q, B.pad_layer, list(ds)))
                for s in (sorted({c for b_ in (bp, bq) for c in b_.corners()} - {ds}) if B.diag_keep else ()):
                    if s in at_site and B.balls[at_site[s][0]].net != bp.net:
                        say("diagonal tie %s-%s: a via of %s at %s beside it" % (p, q, B.balls[at_site[s][0]].net, list(s)))
                continue
            if bp is None or bq is None or abs(bp.c - bq.c) + abs(bp.r - bq.r) != 1 or bp.net != bq.net or policy(p) is None \
                    or not policy(p)["reach"]:
                say("tie %s-%s: not two orthogonal neighbours of a plane net with reach" % (p, q))
                continue
            e = B.tie_strip((bp.c, bp.r), (bq.c, bq.r))
            tie_strips.add(e)
            for s in e if B.tie_keep else ():
                if s in at_site and B.balls[at_site[s][0]].net != bp.net:
                    say("tie %s-%s: a via of %s at %s beside it" % (p, q, B.balls[at_site[s][0]].net, list(s)))
        for n, d in sorted(D["balls"].items()):             # issue 252: a tie join's strip and the sites at its sides
            if d.get("join_kind") != "tie" or d["join"] not in B.balls:
                continue
            bp, bq = B.balls[d["join"]], B.balls[n]
            e = B.tie_strip((bp.c, bp.r), (bq.c, bq.r))
            tie_strips.add(e)
            for s in e:
                if s in at_site and B.balls[at_site[s][0]].net != bp.net:
                    say("tie join %s-%s: a via of %s at %s beside it" % (d["join"], n, B.balls[at_site[s][0]].net, list(s)))
        for s, k in sorted(diag_sites.items()):
            if k > 1:
                say("site %s: %d diagonal ties through it (one at most)" % (list(s), k))
        if B.planes:
            planes, _ = plane_stats(B, D["balls"], D["vias"], ties)
            if planes != D.get("planes"):
                say("the plane nets' numbers do not match the vias and ties")
        if getattr(B, "floors", None):                       # issue 267: recounted from the balls' vias, ties, fill
            if own_via_record(B, D["balls"], ties, D.get("more_vias") or (), (D.get("fill") or {}).get("vias") or ()) != D.get("own_via"):
                say("the balls with a via of their own (own_via) do not match the vias, ties and fill")
        for c, rec in zip(B.channels, D.get("channels", [])):
            if c.get("mode") == "avoid" and sorted(rec.get("used", [])) != sorted(list(s) for s in c["sites"] if s in at_site):
                say("soft channel %s-%s: the list of its sites with a via does not match the vias" % (c["from"], c["to"]))
            if c.get("mode") == "one_side":                  # issue 196: one side free of other nets' vias, the fill too
                from Tools.KiCadDesignTools.planning.fanout import neck
                at_net = {s: B.balls[ns[0]].net for s, ns in at_site.items()}
                at_net.update({tuple(v["site"]): v["net"] for v in (D.get("fill") or {}).get("vias", [])})
                held = neck.foreign(c, at_net)
                if all(held.values()):
                    say("one-sided channel %s-%s (%s): vias of other nets on both sides (%s)" % (
                        c["from"], c["to"], c["net"], "; ".join("%s %s" % (k, v) for k, v in held.items())))
        for r, rec in zip(B.reserves, D.get("reserves", [])):
            if sorted(rec["vias"]) != sorted(list(s) for s in r["sites"] if s in at_site and B.balls[at_site[s][0]].net == r["net"]):
                say("reserved rectangle of %s: its list of vias does not match the vias" % r["net"])
        # strips: tracks through each against its capacity; no pad-layer track over a via
        vias = set(at_site)
        e_start = {(d["layer"], tuple(d["via"]["site"][:2])) for d in D["balls"].values()     # issue 206 (226: not a
                   if d["layer"] and d["via"] and len(d["via"]["site"]) == 3 and not d["via"]["site"][2]     # midpoint)
                   and d["layer"] != B.pad_layer}
        lcl = {"pad": set(), "in": set(), "pad_nodes": set()}     # issue 226: the corridor midpoints' vias and bones
        for s in vias:
            for k_ in ("pad", "in"):
                lcl[k_].update((getattr(B, "line_fx", None) or {}).get(s, {}).get(k_ + "_closed", ()))
        for n, d in D["balls"].items():
            if d["via"] and tuple(d["via"]["site"]) in (getattr(B, "mid_sites", None) or {}):
                e_, n_ = data.bone_fx(B, n, tuple(d["via"]["site"]))
                lcl["pad"].update(e_)
                lcl["pad_nodes"].update(n_)
        use = collections.Counter()
        filled = {(d["layer"],) + data.join_strip(D["balls"][d["join"]]["via"]["site"], d["via"]["site"])
                  for d in D["balls"].values() if d.get("join") and d["via"] and (D["balls"].get(d["join"]) or {}).get("via")
                  and d.get("join_kind") not in ("ball", "tie")}
        for n, d in D["balls"].items():
            if d["layer"] and d["nodes"]:
                L = d["layer"]
                for a, b2 in zip(d["nodes"], d["nodes"][1:]):   # issue 178: a wide track takes k tracks' room
                    use[L, min(tuple(a), tuple(b2)), max(tuple(a), tuple(b2))] += B.balls[n].unit if d.get("wide") else 1
                if L == B.pad_layer:
                    for q in d["nodes"]:
                        if tuple(q) in vias:
                            say("ball %s: its %s track runs over the via at %s" % (n, L, q))
        for p_, q_ in B.clash:                               # issue 161: an outward via and a via too near it
            if p_ in at_site and q_ in at_site:
                say("vias at %s and %s: too near each other" % (list(p_), list(q_)))
        for (L, a, b2), k in sorted(use.items()):
            fl, width = B.flank(L, a, b2)
            if L == B.pad_layer:                             # (issue 226: with the corridor midpoints' stand-ins)
                st_ = data.stand_at(B, L, (a, b2), vias)
                cap = B.caps(L, width)[min(2, sum(1 for i, q in enumerate(fl) if q in B.at or st_[i]))]
            else:
                cap = B.caps(L, width)[data.flank_count(B, L, (a, b2), vias)]
            if (a, b2) in lcl["pad" if L == B.pad_layer else "in"] or (L == B.pad_layer and (a in lcl["pad_nodes"] or b2 in lcl["pad_nodes"])):
                cap = 0                                      # issue 226: closed by a midpoint's via or bone
            if L == B.pad_layer:                             # issue 161: a track that leaves between outward vias
                near = [x for n_ in (a, b2) for x in B.rim_out(n_) if x in vias]
                if near:
                    cap = min(cap, B.in_caps["x" if abs(width - B.px) < 1e-9 else "y"][len(near)])
            elif ((a[0], a[1], 0) in vias and (L, a) not in e_start) or ((b2[0], b2[1], 0) in vias and (L, b2) not in e_start):
                cap = 0                                      # issue 161: the node an outward via stands on
            elif (L, a) in e_start or (L, b2) in e_start:
                cap = 1                                      # issue 206: its own track out of a via on an empty position
            if L == B.pad_layer and (a, b2) in tie_strips:
                say("%s strip %s-%s: %d track(s) through the strip of a tie" % (L, a, b2, k))
            elif (L, a, b2) in filled:                       # issue 178: the track between two joined vias
                say("%s strip %s-%s: %d track(s) through the strip of a join" % (L, a, b2, k))
            elif k > cap:
                say("%s strip %s-%s: %d tracks, room for %d" % (L, a, b2, k, cap))
        for n, d in sorted(D["balls"].items()):              # issue 279: a must signal out is a unit of its k tracks
            if data.sig_unit(B.balls[n]) and d["layer"] and d.get("wide") is not True:
                say("ball %s (%s): its width %g is required (must) but its track is not a unit" % (n, B.balls[n].net, B.balls[n].width))
        if B.small_first:                                    # issue 188: a small supply's nodes are its own, its strips
            for m in verify_small(B, D, vias):              # after the thin start leave its class width its room
                say(m)
        for p, q in B.pairs:
            if D["balls"][p]["layer"] != D["balls"][q]["layer"]:
                say("pair %s / %s: layers %s / %s" % (p, q, D["balls"][p]["layer"], D["balls"][q]["layer"]))
            elif D["balls"][p]["exit"] and D["balls"][q]["exit"] and D["balls"][p]["exit"]["side"] != D["balls"][q]["exit"]["side"]:
                say("pair %s / %s: sides %s / %s" % (p, q, D["balls"][p]["exit"]["side"], D["balls"][q]["exit"]["side"]))
        step = B.track + B.rules["clearance"]                # issue 171: track_min, else the narrowest
        for r in D.get("pairs", []):                         # issue 160: a unit's two tracks side by side to the end
            p, q = r["balls"]
            dp, dq = D["balls"][p], D["balls"][q]
            if not r["unit"]:
                continue
            np_, nq = [tuple(x) for x in dp["nodes"] or []], [tuple(x) for x in dq["nodes"] or []]
            m = tuple(r["meet"])
            if dp["layer"] != dq["layer"] or m not in np_ or m not in nq:
                say("pair %s: a unit whose tracks do not both reach its meeting node %s" % (r["pair"], list(m)))
                continue
            ip, iq = np_.index(m), nq.index(m)
            if np_[ip:] != nq[iq:]:
                say("pair %s: its two tracks part after they meet at %s" % (r["pair"], list(m)))
                continue
            jp, jq = (data.pair_steps(B, dp["layer"], d_["via"]["site"] if d_.get("via") else None, B.join,
                                         bool(((getattr(B, "pair_cls", None) or {}).get(p) or {}).get("late"))) for d_ in (dp, dq))
            if ip > jp or iq > jq:                           # (issue 228: a step more from a line centre's via)
                say("pair %s: %d / %d steps alone, join allows %d / %d" % (r["pair"], ip, iq, jp, jq))
            vn = {(tuple(d_["via"]["site"])[0], tuple(d_["via"]["site"])[1]) for d_ in D["balls"].values()
                  if dp["layer"] != B.pad_layer and d_.get("via") and len(d_["via"]["site"]) == 3 and not d_["via"]["site"][2]}
            if any(x in vn for x in np_[1:ip + 1] + nq[1:iq + 1]):
                say("pair %s: a track runs alone through another via's lattice point" % r["pair"])
            if dp.get("lanes") is not None and dq.get("lanes") is not None:
                order = set()
                for i in range(len(np_) - 1 - ip):
                    a, c = dp["lanes"][ip + i], dq["lanes"][iq + i]
                    s0, s1 = np_[ip + i], np_[ip + i + 1]
                    order.add((a[0] > c[0]) == (s1[0] > s0[0] or s1[1] < s0[1]))
                    if abs(a[0] - c[0]) != 1:
                        say("pair %s: not side by side in the strip %s-%s (lanes %d, %d of %d)" % (
                            r["pair"], list(np_[ip + i]), list(np_[ip + i + 1]), a[0], c[0], a[1]))
                        break
                if len(order) > 1:
                    say("pair %s: its two tracks change sides after they meet" % r["pair"])
            if dp["exit"] and dq["exit"] and abs(r["pitch"] - step) > 1e-3:
                say("pair %s: its two exits %.4f apart, the pitch is %.4f" % (r["pair"], r["pitch"], step))
        movers = [n for n, b in B.balls.items() if b.kind in data.MOVERS]
        left = sorted(n for n in movers if not is_out(B.balls[n].kind, D["balls"][n]))
        if sorted(D["left"]) != left:
            say("the list of balls left does not match the balls")
        T = D["totals"]
        if T["out"] != len(movers) - len(left) or T["left"] != len(left) or T["vias"] != len(vias | stray) or T["shared"] != len(shared):
            say("the totals do not match the balls")
        for kind in ("via", "low"):
            if kind in T and (T[kind], T[kind + "_out"]) != (sum(1 for b in B.balls.values() if b.kind == kind),
                                                            sum(1 for n, b in B.balls.items() if b.kind == kind and is_out(kind, D["balls"][n]))):
                say("the %s totals do not match the balls" % kind)
        if any(sum(1 for n in movers if D["balls"][n]["layer"] == L) != k for L, k in T["by_layer"].items()):
            say("the per-layer totals do not match the balls")
        if D.get("fill"):                                    # issue 187: the vias filled in last
            from Tools.KiCadDesignTools.planning.fanout import fill
            want = fill.wanted(B)
            taken = {tuple(v["site"]) for v in D["vias"]}
            seen = collections.Counter()
            for v in D["fill"]["vias"]:
                q = tuple(v["site"])
                if v["net"] not in want:
                    say("fill via at %s: %s has no [[plane]] entry with fill" % (list(q), v["net"]))
                if q in taken or seen[q] or B.is_edge(q) or q in B.closed or q in B.avoid:
                    say("fill via at %s: the site holds a via already, is on the outermost row or beside a channel" % list(q))
                if not any(n is not None and B.balls[n].net == v["net"] for n in fill.corner_balls(B, q)):
                    say("fill via at %s: no ball of %s at its corners" % (list(q), v["net"]))
                seen[q] += 1
            for net, s in D["fill"]["nets"].items():
                if s["added"] != sum(1 for v in D["fill"]["vias"] if v["net"] == net) or \
                        (s["target"] != "all" and s["after"] > max(s["target"], s["before"])):
                    say("fill %s: the counts do not match the vias (or exceed fill = %s)" % (net, s["target"]))
    return bad


def verify_small(B, D, vias):
    """Issue 188: the small supplies the small level fixed: no other path through a node of theirs (on that layer), and
    from where the model turned it to its class width every strip it crosses with no more vias at its sides than that
    width allows (data.max_vias). -> [problems]."""
    out = []
    at = collections.defaultdict(list)
    for n, d in D["balls"].items():
        if d["layer"] and d["layer"] != B.pad_layer and d["nodes"]:
            for q in d["nodes"]:
                at[d["layer"], tuple(q)].append(n)
    for n, d in sorted(D["balls"].items()):
        sm = d.get("small")
        if not sm or not sm["fixed"] or not d["layer"] or not d["nodes"] or d.get("join"):
            continue
        L, nodes = d["layer"], [tuple(q) for q in d["nodes"]]
        for q in nodes:
            other = sorted(set(at[L, q]) - {n})
            if other:
                out.append("small supply %s: %s pass its node %s on %s" % (n, ", ".join(other), list(q), L))
        if sm["thin"] is None:
            continue
        steps_ = list(zip(nodes, nodes[1:]))
        for a, c in ([e for e, w_ in zip(steps_, sm["wide"]) if w_] if sm.get("wide") is not None else steps_[sm["thin"]:]):
            fl, width = B.flank(L, min(a, c), max(a, c))
            k, most = sum(1 for s in fl if s in vias), data.max_vias(B, sm["width"], width)
            if k > most and most == 0 and any(s_ not in vias for s_, _ in data.ext_side(B, L, min(a, c), max(a, c), sm["width"])):
                continue                                     # issue 206: beside empty positions, that side free
            if k > most:
                out.append("small supply %s: at %g through %s-%s on %s between %d vias (its width has room beside %d)" % (
                    n, sm["width"], list(a), list(c), L, k, most))
    return out


def _check_path(B, n, b, d):
    L, nodes = d["layer"], [tuple(q) for q in d["nodes"] or []]
    if not nodes:
        return ["ball %s leaves on %s without a path" % (n, L)]
    valid = set(B.nodes(L))
    first = b.corners() if L == B.pad_layer else B.feed(L, tuple(d["via"]["site"])) if d["via"] else []
    out = []
    if nodes[0] not in first:
        out.append("ball %s: its path starts at %s, not beside the ball or its via" % (n, nodes[0]))
    for a, c in zip(nodes, nodes[1:]):
        if abs(a[0] - c[0]) + abs(a[1] - c[1]) != 1 or c not in valid:
            out.append("ball %s: step %s-%s is not a strip" % (n, a, c))
        if B.rim_sides(L, a):
            out.append("ball %s: its path goes on after the rim node %s" % (n, a))
    side = _exit_side(B, L, nodes[-1], B.classes[b.cls]["sides"])
    if side is None:
        out.append("ball %s: its path ends at %s, not on a side it may leave by (%s)" % (n, nodes[-1], " ".join(B.classes[b.cls]["sides"])))
    elif not d["exit"] or d["exit"]["side"] not in B.rim_sides(L, nodes[-1]) or d["exit"]["side"] not in B.classes[b.cls]["sides"]:
        out.append("ball %s: exit %s, its path ends on side %s" % (n, d["exit"], B.rim_sides(L, nodes[-1])))
    return out


# ---------------------------------------------------------------------------------------------------- the report
OWN_TEXT_CN = "有自己过孔的球：球能配到一个带着它被分配的狗骨、且不记给别的球的过孔（两球同孔只算一个；器件的多出孔和补的孔都不算）"
WHY_CN = {"shares": "与 %s 同孔", "tied": "连线接到 %s", "none": "没有过孔也没有连线", "left": "没出去（没有过孔）"}
KIND_CN = {"own": "过孔", "more": "器件的多出孔", "fill": "补的孔"}


def own_rule(how, need, balls):
    """Issue 267: the requirement in words (one sentence everywhere)."""
    if how == "none":
        return "不设下限（own_via = 0）"
    if how == "all":
        return "要求每个球都有自己的过孔（%d 个）" % balls
    return "要求至少 %d 个球有自己的过孔（%s）" % (need, "own_via" if how == "count" else "ratio")


def _report_own(w, D):
    """Issue 267: per net of a [[plane]] or [[track]] entry the requirement, the balls with a via of their own, and each
    ball without one: why, the via its shortest pad-layer way reaches, the balls passed, the length."""
    O = D.get("own_via")
    if not O:
        return
    w(OWN_TEXT_CN + "：")
    for net, s in O.items():
        w("  %s %s（%s）：%d 个球里 %d 个有%s" % (
            "平面网络" if s["kind"] == "plane" else "小电源", net, own_rule(s["how"], s["need"], s["balls"]), s["balls"], s["have"],
            "，差 %d，不满足" % s["short"] if s["short"] else "，满足" if s["how"] != "none" else ""))
        for x in s["lacking"]:
            w("    %s：%s；%s" % (x["ball"], WHY_CN[x["why"]] % x["with"] if "%s" in WHY_CN[x["why"]] else WHY_CN[x["why"]],
                               "最近的%s (%.3f, %.3f)，焊盘层 %.3f mm%s" % (
                                   KIND_CN[x["via_kind"]], x["via"][0], x["via"][1], x["mm"],
                                   "，经过 " + " ".join(x["through"]) if x["through"] else "") if x["via"] else "焊盘层上到不了过孔"))


def _report_more(w, P, B, D):
    """The lines of issue 153 (only for a BGA that uses any of it)."""
    T = D["totals"]
    if T.get("via"):
        miss = [n for n, d in D["balls"].items() if d["kind"] == "via" and not d["via"]]
        w("只要过孔的球（via_only）：%d 个，有过孔 %d 个%s" % (T["via"], T["via_out"], "；没有：" + "，".join(miss) if miss else ""))
    if T.get("low"):
        w("低优先级球引出 %d / %d（第二批解，按信号球占层、过孔位和通道；没有网络的只规划，几何步和画板不画）：%s" % (
            T["low_out"], T["low"], "，".join("%s %s" % (n, d["layer"] or "没出去") for n, d in D["balls"].items()
                                                            if d["kind"] == "low")))
    for net, s in D.get("planes", {}).items():
        w("平面网络 %s（%s；一孔至多 %d 球的狗骨，“井”字连线至多 %d 步）：球 %d，有自己过孔的球 %d%s；过孔 %d，比例 %s 球 / 孔" % (
            net, own_rule(s["how"], s["need"], s["balls"]), s["per_via_max"], s["reach"], s["balls"], s["own"],
            "（差 %d，不满足）" % s["short"] if s["short"] else "", s["vias"], s["ratio"]))
        w("  有自己狗骨的球 %d，靠连线的球 %d%s%s" % (s["boned"], len(s["tied"]), "：" + "，".join(
            "%s（%d 步）" % (n, D["balls"][n]["steps"]) for n in s["tied"]) if s["tied"] else "",
            "；既没狗骨也没连线 %d：%s" % (len(s["none"]), "，".join(s["none"])) if s["none"] else ""))
        w("  每孔接的球数：" + "，".join("%s 球 %d 孔" % kv for kv in s["per_via"].items()))
        if "pieces" in s:                                    # issue 167
            w("  焊盘层（分配步的连线和共用过孔）：%d 块，最大一块 %d 球；斜连线 %d 条（[cost] plane_via %g）" % (
                s["pieces"], s["largest"], s["diagonal"], P.cost["plane_via"] or 0.0))
        w("  按圈（第 1 圈最外；过孔算在它所接最外的球那一圈）：" + "；".join(
            "第 %d 圈 球 %d、狗骨 %d、连线 %d、过孔 %d" % tuple(r) for r in s["rings"]))
        if "more_vias" in D:                                 # issue 252: the vias, the parts' more vias among them, the
            mv = sum(1 for m in D["more_vias"] if m["net"] == net)      # fill and the official boards' (issue 267: no
            fl = ((D.get("fill") or {}).get("nets") or {}).get(net)    # handbook ratio here: the requirement is the data's)
            ref_ = (((P.reference.get(B.ref) or {}).get("planes") or {}).get(net) or {}).get("vias")
            w("  过孔数：分配 %d（其中器件用的多出孔 %d，不算自己的过孔）%s%s" % (
                s["vias"], mv, "，补孔后 %d（补的孔不算自己的过孔）" % fl["after"] if fl else "",
                "；官方板 %s" % " / ".join(str(v) for v in ref_) if ref_ else ""))
    if "levels" in D:                                        # issue 243
        Lv = D["levels"]
        big = lambda x: "%d 次求解（%d 次撞时限），最大模型 %d 变量 / %d 约束" % (
            x["solves"], x["at_limit"], x["largest"]["vars"], x["largest"]["cons"])
        w("三级求解（[solve] levels = \"three\"）：")
        if "1" in Lv:
            w("  第 1 级 高优先级信号（布好后冻结）：%d 球，引出 %d（同解的电源级球 %d，有过孔或引出 %d，不保留）；%.0f s，%s" % (
                Lv["1"]["balls"], Lv["1"]["out"], Lv["1"].get("power", 0), Lv["1"].get("power_out", 0),
                Lv["1"]["seconds"], big(Lv["1"])))
        if "2" in Lv:
            w("  第 2 级 电源（含带器件的球）：%d 球，有过孔或引出 %d；第 1 级的球之后仍引出 %d%s；%.0f s，%s" % (
                Lv["2"]["balls"], Lv["2"]["out"], Lv["2"]["level1_out"],
                "（少了 %s）" % " ".join(Lv["2"]["level1_lost"]) if Lv["2"]["level1_lost"] else "",
                Lv["2"]["seconds"], big(Lv["2"])))
        if "3" in Lv:
            w("  第 3 级 低优先级：%d 球，引出 %d；%.0f s，%s" % (Lv["3"]["balls"], Lv["3"]["out"], Lv["3"]["seconds"], big(Lv["3"])))
        if "after" in Lv:
            w("  之后（路径、轮次、窗口）：%s" % big(Lv["after"]))
    if "neck_rounds" in D:                                   # issue 213
        w("电源块最窄通路的守卫（neck）：%s" % "；".join(
            "第 %d 轮 %s s：%s" % (r["round"], r["seconds"], "，".join("%s %s 处 %.3f（夹住它的 %s）" % (
                f["net"], f["site"], f["least"], " ".join(str(t) for t in f["pinch"]) or "只有块边") for f in r["found"]) or "都够")
            for r in D["neck_rounds"]))
    if "frozen" in D:                                        # issue 299
        F = D["frozen"]
        cells = lambda cs: "；".join("%s %s 处 %s" % (c["layer"], c["node"], " × ".join(c["balls"])) for c in cs) or "无"
        w("第 1 级（高优先级信号）布好后冻结：%d 球，成对走的 %d 对，路径丢的 %s，布线交叉 %s，只有冻结线而画不开的格 %s；之后的各步不再动它们" % (
            len(F["balls"]), len(F["units"]), " ".join(F["lost"]) or "无", cells(F["crossings"]), cells(F["undrawn"])))
    if "cells" in D:                                         # issue 220 (round 3)
        w("路径一步画不开的格（几何一步判；软价收不回的升成硬价，再交给低优先级球一级当硬约束重解）：%s" % "；".join(
            "第 %d 轮%s：卡住 %s，仍画不开 %s，得分 %s" % (r["round"], "（采用）" if r.get("kept") else "",
                                                     r["stuck"] or "无", r["jams"] or "无", r["score"]) for r in D["cells"]))
    if "limit" in D:                                         # issue 245
        w("求解按节点数截止（[solve] limit = \"nodes\"）；被时间保险截止的求解：%s" % ("；".join(
            "%s（时限 %s s，用了 %s s，%s 个节点）" % (h["class"], h["limit"], h["seconds"], h["nodes"]) for h in D["limit"]["safety"])
            or "无（同样的数据再跑一次结果相同）"))
    if "route_cut" in D:                                     # issue 196 follow-up
        w("路径一步的时间（[solve] route_time）用完后省掉的：%s" % ("，".join(
            "%s %s%s" % (c["layer"], {"rounds": "重解的轮次（第 %s 轮起）" % c.get("after"), "why_thin": "问为什么没走宽",
                                       "why_split": "问差分对为什么拆开"}[c["what"]], " " + c["ball"] if c.get("ball") else "")
            for c in D["route_cut"]) or "无"))
    if D.get("ties"):
        w("选中的“井”字连线（几何步必须画出，占住两球之间焊盘层的缝）%d 条：%s" % (len(D["ties"]), "，".join(
            "%s-%s%s" % (t["balls"][0], t["balls"][1], "（斜，经 %s）" % t["site"] if "site" in t else "") for t in D["ties"])))
    for o in D.get("outlines", []):                          # issue 223
        w("铜皮块 %s %s：%d 块，面积 %.2f mm²%s%s" % (o["layer"], o["net"], o["pieces"], o["area"],
                                              "，洞 %d 个" % o["holes"] if o["holes"] else "",
                                              "；收口 %s" % "，".join(_note(n) for n in o["closed"]) if o["closed"] else ""))
    if D.get("blocks_closed"):                               # issue 196 follow-up
        Q = D["blocks_closed"]
        w("铜皮块里不许走别的网络的线：关掉的格边 %s%s" % ("，".join("%s %d 条" % kv for kv in Q["edges"].items()) or "无",
                                           "；因钉住的球留着没关的块：" + "，".join("%s %s（%s）" % (o["net"], o["layer"], " ".join(o["pinned"]))
                                                                  for o in Q["open"]) if Q["open"] else ""))
    for r in D.get("reserves", []):
        w("给背面焊盘留的过孔位 %s %s：%d 个位，%s" % (r["net"], r["rect"], len(r["sites"]),
                                         "有本网络的过孔 %s" % " ".join(str(s) for s in r["vias"]) if r["vias"] else "没有本网络的过孔"))


def _note(n):
    from Tools.KiCadDesignTools.planning.fanout import plan
    return plan.note_text(n)


CAP_WHY = {"site": "够不到本路或地的过孔位", "via": "过孔已满 per_via", "room": "和别的电容、器件或别的网络的过孔碰",
           "ball": "让给球", "time": "摆位模型到时限"}
CAP_WAY = {"in": "孔在焊盘内", "touch": "搭接", "stub": "短线", "block": "在垫块上"}


def _cap_round(r):
    """A round of the capacitors' back-off as the report names it."""
    if r["round"] == "give":
        return "撤一颗（让给 %s%s）" % (r["gave"], "，先试过别的位置 %d 个" % r["tried"] if "tried" in r else "")
    if r["round"] == "move":                                 # issue 186
        return "挪一颗（为 %s，试到第 %d 个位置）" % (r["for"], r["tried"])
    if "conflict" in r:                                      # issue 299: the count had no solution with the parts
        return "第 %d 轮（器件放好后计数无解：%s 换位置）" % (r["round"], r["conflict"])
    if "ball" in r:                                          # issue 186, backoff = "path"
        return "第 %d 轮（%s 出不去：%s %s，禁候选位 %s，试 %d 次，重摆后 %s 颗）" % (
            r["round"], r["ball"], "最近的" if r.get("nearest") else "罪魁", " ".join(str(x) for x in r.get("culprit", [])),
            " ".join(str(x) for x in r.get("banned", [])), r.get("tests", 0), r.get("after"))
    if r.get("low"):
        return "第 %d 轮（低优先级球 %d / %d）" % (r["round"], r["low"]["out"], r["low"]["of"])
    return "第 %d 轮" % r["round"]


def _report_caps(w, P, B, D):
    """Issue 76: the back-side capacitors, per rail, and each one not placed with its reason."""
    K = D["capacitors"]
    T = K["totals"]
    w("背面电容（%s 面，%s 层）：清单 %d 颗，摆上 %d 颗；焊盘接过孔 孔在焊盘内 %d、搭接 %d、短线 %d；进到最外 %d 圈的 %d 颗；"
      "候选位 %d 个%s" % (K["side"], K["layer"], T["wanted"], T["placed"], T["in"], T["touch"], T["stub"], P.caps["signal_rings"],
                       T["in_rings"], K["candidates"], "；短线退到最窄线宽的 %d 颗" % T["narrow_stubs"] if T["narrow_stubs"] else ""))
    if K.get("one_more"):                                     # issue 259: [caps] one_more's questions
        Q = K["one_more"]
        w("  再摆一颗（[caps] one_more）：问了 %d 次（半径 %s 球距），保留 %d 次%s" % (
            Q["rounds"], " / ".join("%g" % r for r in Q["radii"]), Q["kept"],
            "，多摆 %d 颗（加 %s）" % (Q["gained"], " ".join(Q["added"])) if Q["kept"] else ""))
        why_ = {"kept": "保留", "no solution": "无解", "not proven": "计数未证明", "left": "丢球"}
        for a in Q["asked"]:
            w("    R %g 第 %d 轮：%s%s%s" % (a["R"], a["round"], why_.get(a["why"], a["why"]),
                                      "（%s）" % " ".join((a.get("high_left") or []) + (a.get("low_left") or [])) if a["why"] == "left" else "",
                                      "，加 %s" % " ".join(a["added"]) if a.get("added") else ""))
    if "near_block" in K:                                    # issue 196 follow-up
        w("  焊盘离别的网络的垫块不到间距、不要的位置 %d 个" % K["near_block"])
    if K.get("baseline"):
        w("  不带电容的计数解出得去 %d 个；各轮：%s" % (K["baseline"]["out"], "；".join(
            "%s 摆 %d、出 %d%s" % (_cap_round(r), r["placed"], r["out"],
                                "、少出 %s" % " ".join(r["lost"]) if r.get("lost") else "") for r in K["rounds"])))
    if T.get("pad_via"):                                     # issue 186, third round
        ref = (P.reference.get(B.ref, {}).get("caps") or {}).get("pad_via")
        w("  焊盘心到孔心 中位 %.3f、九成位 %.3f%s" % (T["pad_via"][0], T["pad_via"][1], "（参考 %s）" % ref if ref else ""))
    for pb in K.get("pad_blocks", []):                       # issue 216: a yielding block cut back round other nets' parts
        y = pb.get("yield")
        if y:
            w("  垫块 %s 让位：面积 %.2f → %.2f mm²，切口 %d 处，%s" % (
                pb["net"], y["area"], y["after"], len(y["cuts"]), "块上没有本网络的过孔和焊盘" if y["width"] is None else
                "本网络的过孔和焊盘%s连成一块（最窄可到 %.2f，要 %.2f）" % ("" if y["joined"] else "没有", y["width"], y["need"])))
    if "own_ground" in T:                                    # issue 295: ground pads on a via of their own
        ov = D.get("own_vias") or []
        mid = sum(1 for v in ov if not any((v["site"][0] - dc, v["site"][1] - dr) in B.at for dc in (0, 1) for dr in (0, 1)))
        w("  地焊盘接自己的过孔（ground = \"own\"，不算球的过孔）%d 个焊盘，自己的地孔 %d 个（其中四角都没有球的 %d 个）：%s" % (
            T["own_ground"], len(ov), mid, "，".join("%s %s" % (v["site"], "+".join(v["refs"])) for v in ov) or "无"))
    if "ground_vias" in T:                                   # issue 216
        w("  地孔按接的器件数：%s；两颗共用一个地孔的：%s" % ("，".join("%s 颗的 %d 个" % kv for kv in T["ground_vias"].items()) or "无",
                                                 "，".join("+".join(p) for p in T["shared"]) or "无"))
    if "courtyards_overlap" in T:                            # issue 229
        w("  外框重叠 %d 处；两颗焊盘最近 %s mm（共用一个本网络孔位的两焊盘不算，它们最近 %s mm）；两焊盘都走短线（不碰过孔）的 %d 颗；"
          "0603 焊盘盖住多个本网络孔位的 %d 颗" % (T["courtyards_overlap"], T.get("pad_gap_min"), T.get("shared_pad_gap_min"),
                                            T.get("on_stub", 0), T.get("covers", 0)))
        for s in K.get("rail_shared", []):
            w("  一个电源孔两颗（最后手段）：%s 于 %s：%s" % ("+".join(s["refs"]), s["via"], s["text"]))
        if K.get("clash"):
            w("  间距模型：%s" % ", ".join("%s %s" % kv for kv in sorted(K["clash"].items())))
    if K.get("clear"):
        cl = K["clear"]
        w("  中心 ±%g mm 内不在 %s 层出线的球 %d 个%s" % (cl["mm"], K["layer"], len(cl["off"]),
                                                    "；钉在该层、照钉子的：%s" % " ".join(cl["pinned"]) if cl["pinned"] else ""))
    w("  按电源路：清单 | 摆上 | 电容到球距离 中位 / 最大 | 孔在焊盘内 / 搭接 / 短线 | 进外圈")
    for net, d in K["rails"].items():
        w("    %-16s %2d | %2d | %s / %s | %d / %d / %d | %d" % (net, d["wanted"], d["placed"], d["dist_median"], d["dist_max"],
                                                            d["in"], d["touch"], d["stub"], d["in_rings"]))
    if K.get("bound"):                                       # issue 186
        b = K["bound"]
        w("  摆位模型（先求个数）：上界 %s 颗%s；朝向 %s" % (b["count"], "，已证明" if b["proven"] else "，未证明（到时限）",
                                                "，".join("%s %d" % kv for kv in T.get("angles", {}).items())))
    for r in K["not"]:
        w("  没摆上 %s：%s（%s）" % (r["ref"], CAP_WHY.get(r["why"], r["why"]), r["text"]))
        if "blockers" in r:                                  # issue 186
            k = r["blockers"]
            w("    单独摆：%s；候选位 %d 个，空着的 %d 个，自己的过孔不在的 %d 个；挡住的电容 %s；挡住的过孔 %s" % (
                "这一型最多 %s 颗" % r["alone"] if r.get("alone") is not None else "没解出", k["candidates"], k["free"], k["no_via"],
                " ".join(k["caps"]) or "无", "，".join(k["vias"]) or "无"))
    for r in K["placed"]:
        w("  %s %s：(%.4f, %.4f) 转 %d°；电源 %s %s %s，地 %s %s %s；到球 %.3f%s" % (
            r["ref"], r["rail"], r["centre"][0], r["centre"][1], r["theta"], r["rail_pad"]["site"], CAP_WAY[r["rail_pad"]["kind"]],
            "+".join(r["rail_pad"]["balls"]), r["gnd_pad"]["site"], CAP_WAY[r["gnd_pad"]["kind"]],
            "自己的孔" if r["gnd_pad"].get("own") else "+".join(r["gnd_pad"]["balls"]),
            r["dist"], "，进外圈" if r["ring"] else ""))


def report(P, prod, problems=()):
    o = []
    w = o.append
    w("BGA 扇出：分配步（planning.fanout.assign）")
    w("数据 %s；几何 %s；共用过孔 %s%s" % (P.fan_path.replace("\\", "/").split("/")[-1], P.geo_path.replace("\\", "/").split("/")[-1],
                                  prod["share_mode"], "；只算容量（目标只有出得去的球数）" if prod["capacity"] else ""))
    for ref, B in P.bgas.items():
        D = prod["bga"][ref]
        T, S = D["totals"], D["solve"]
        w("")
        w("== %s：%d × %d 位，球距 %g × %g，%d 个球（信号 %d，平面 %d，走线的电源 %d，无网络 %d），差分对 %d 对" % (
            ref, B.ncol, B.nrow, B.px, B.py, T["balls"], T["signal"], T["plane"], T["track"], T["nc"], T["pairs"]))
        if D.get("resumed"):                                 # issue 310
            from Tools.KiCadDesignTools.planning.fanout import stages
            w("从存下的阶段续跑的结果（只供试验，正式结果要整趟跑）：%s" % "; ".join(stages.lines(D["resumed"])[:1]))
            for x in stages.lines(D["resumed"])[1:]:
                w("  " + x)
        r = D["rules"]
        w("规则值（%s）：线 %g%s，间距 %g，过孔 %g / %g，孔到铜 %g，焊盘 %g" % (
            "规则区 %s 的" % r["area"] if r.get("area") else "各规则区相同的一套", r["track"],
            ("（最宽 %g）" % r["track_max"] if r.get("track_max", r["track"]) != r["track"] else "") +
            ("；单根线窄处和通道容量按 track_min %g" % r["track_min"] if "track_min" in r else ""),     # issue 171
            r["clearance"], r["via"], r["hole"], r["hole_clearance"], r["pad"]))
        w("通道容量（两侧 0 / 1 / 2 个障碍）：焊盘层 %s 焊盘之间 %s，其余层过孔之间 %s" % (
            B.pad_layer, D["caps"]["pad_layer"]["x"], D["caps"]["other"]["x"]))
        if T.get("corridors"):                               # issue 226
            Tc = T["corridors"]
            w("空球走廊 %d 条（%s）：高优先级球的过孔 %d 个（线上 %d，中点 %d），两侧都有过孔的 %d 条，直走余量（其余层每层、每位置求和）%d；"
              "连低优先级球的计划：过孔 %d，两侧都有 %d 条，余量 %d" % (
                  Tc["corridors"], "线上可打孔" if Tc["sites"] else "corridor_sites = false，只列出", Tc["vias"], Tc["line_vias"],
                  Tc["mid_vias"], Tc["two_rows"], Tc["room"], Tc["plan"]["vias"], Tc["plan"]["two_rows"], Tc["plan"]["room"]))
            for c in D.get("corridors", []):
                w("  %-10s 过孔 一侧 %d / 线上 %d / 另一侧 %d（含低优先级球 %d / %d / %d），余量 %d（含低优先级球 %d）" % (
                    c["name"], c["vias"]["side0"], c["vias"]["line"], c["vias"]["side1"], c["plan"]["vias"]["side0"],
                    c["plan"]["vias"]["line"], c["plan"]["vias"]["side1"], c["room_sum"], c["plan"]["room_sum"]))
        stat = lambda st: {"optimal": "到停止条件", "time limit": "到时限"}.get(st, st)
        if "high" in S:                                      # issue 156: two levels, the high-priority balls first
            Rr, Ph = S["high"], S["low"]
            w("求解（两级）：第一级高优先级球 %s；出得去 %d / %d%s；过孔 %d 个（含低优先级球的），共用 %d 处（每孔至多 %d 球）" % (
                stat(S["status"]), Rr["out"], Rr["of"], "（上界 %s）" % Rr["bound"] if Rr["bound"] is not None else "", T["vias"],
                T["shared"], S["share"]))
            w("  第二级低优先级球（高优先级球的过孔位、层和连线固定，路径可在缝里重排；只数个数，不计代价）：%s，%.1f s；出得去 %d / %d，"
              "上界 %s%s" % (stat(Ph["status"]), Ph["seconds"], Ph["out"], Ph["of"], Ph["bound"] if Ph["bound"] is not None else "无",
                            "（已证到上界）" if Ph["proven"] else "（未证到上界）"))
            Lq = Ph.get("least")
            if Lq:                                           # issue 167
                fmt = lambda t: "过孔 %d，各层 %s%s" % (t["vias"], "，".join("%s %d" % kv for kv in t["layers"].items()) or "无",
                                                     "，打孔的按圈 %s" % ("，".join("第 %s 圈 %d" % kv for kv in t["rings"].items()) or "无")
                                                     if "rings" in t else "")
                w("  个数固定后再解一遍（先少打孔%s，再按 [cost] layer %s 少用贵的层）：%s%s；之前 %s，之后 %s%s" % (
                    "（每孔按圈加权 [cost] ring %s）" % P.cost["ring"] if P.cost["ring"] is not None else "",
                    " ".join("%s=%g" % kv for kv in sorted((P.cost["layer"] or {}).items())) or "（空）", Lq.get("status", "-"),
                    "，%.1f s" % Lq["seconds"] if "seconds" in Lq else "", fmt(Lq["before"]), fmt(Lq["after"]),
                    "" if Lq["kept"] == "least" else "（保留只数个数的解）"))
            for k_, Lg in enumerate(Ph.get("least_log") or []):   # issue 241: every cost solve, in order
                ob = Lg.get("objective") or {}
                w("    代价求解 %d：%s%s；用的是%s；目标值 数量解 %s → 采用的 %s（改善 %s，求解器 %s，下界 %s）%s" % (
                    k_ + 1, {"optimal": "证明最优", "time limit, used": "撞时限、采用", "within gap, used": "进到间隙内、采用",
                              "time limit, windows from the count solution used": "撞时限没解，从数量解分块再解、采用"}.get(Lg.get("status"), Lg.get("status")),
                    "，%.1f s" % Lg["seconds"] if "seconds" in Lg else "",
                    "代价解" if Lg.get("kept") == "least" else "数量解", ob.get("count", "-"), ob.get("kept", "-"), ob.get("gain", "-"),
                    ob.get("solver", "-"), ob.get("bound", "-"), "；丢弃：" + Lg["discarded"] if Lg.get("discarded") else ""))
            Rm = Ph.get("room")
            if Rm:                                           # issue 211 round 4
                w("  第二级可挪的地 / 电源过孔（挡着低优先级球的出路或最后的孔位）%d 个，挪了的：%s；贴着通道、只按打孔出的低优先级球：%s" % (
                    len(Rm["move"]), "，".join("%s %s→%s" % (n, a, b) for n, (a, b) in (Rm.get("at") or {}).items() if a != b) or "无",
                    "、".join(Rm["by_via"]) or "无"))
        else:
            w("求解：%s；出得去 %d / %d%s；过孔 %d 个，共用 %d 处（每孔至多 %d 球）" % (
                stat(S["status"]), T["out"], T["out"] + T["left"],
                "（上界 %s）" % S["bound_out"] if S["bound_out"] is not None else "", T["vias"], T["shared"], S["share"]))
        cnt = next((p["count"] for p in S["passes"] if p["share"] == S["share"] and p.get("count")), None)
        if cnt:
            w("  先数个数：出得去 %d 个（%s）；带代价的一遍%s" % (
                cnt["out"], "已证到上界" if cnt["status"] == 0 else "到时限，未证明",
                "没达到这个数，保留数个数那一遍的分配" if S.get("kept") == "count" else "也达到，用它的分配"))
        if len(S["passes"]) > 1:
            w("  先后两遍：" + "；".join("每孔 %d 球时剩 %d 个球、%d 个电源球没孔" % (p["share"], p["left"], p["no_via"]) for p in S["passes"]))
        w("各层出线：" + "，".join("%s %d" % (L, k) for L, k in T["by_layer"].items()))
        E = D.get("edge")
        if E is not None:                                    # issue 161
            w("球区最外一排过孔位（第 1 圈外）上的过孔 %d 个（每个代价 [cost] edge_site %g，只在不打就有球出不来时打）%s" % (
                len(E["vias"]), P.cost["edge_site"], "：" if E["vias"] else ""))
            for v in E["vias"]:
                w("  %s %s（%s）：%s" % (v["net"], " + ".join(v["balls"]), v["site"], "；".join(
                    "%s 别的孔位 %s" % (x["ball"], "，".join("%s %s" % (o["site"], o["by"] or "空着") for o in x["others"]) or "没有")
                    for x in v["why"])))
            w("第 1 圈的缝 %d 条：正前方（球区边上）有过孔 %d 条，后方（第 1、2 圈之间的孔位）有过孔 %d 条；向外的过孔 %d 个；"
              "第 2 圈打孔出的球：高优先级 %d、低优先级 %d" % (E["slots"], len(E["blocked"]), len(E["behind"]), len(E["outward"]),
                                             E["ring2_via"]["high"], E["ring2_via"]["low"]))
        rings = collections.defaultdict(collections.Counter)
        for n, d in D["balls"].items():
            if d["kind"] in ("signal", "track"):
                rings[d["ring"]][d["layer"] or "left"] += 1
        w("按圈（第 1 圈最外）：")
        for k in sorted(rings):
            w("  第 %d 圈：%s%s" % (k, "，".join("%s %d" % (L, rings[k][L]) for L in B.layers if rings[k][L]),
                                 "；没出去 %d" % rings[k]["left"] if rings[k]["left"] else ""))
        high_left = [n for n in D["left"] if D["balls"][n]["kind"] != "low"] if "high" in S else D["left"]
        w("没出去的球（%d）：%s" % (len(high_left), "，".join("%s %s（第 %d 圈%s）" % (
            n, D["balls"][n]["net"], D["balls"][n]["ring"], "，钉住 %s" % D["balls"][n]["pin"] if D["balls"][n]["pin"] else "")
            for n in high_left) or "无"))
        if "high" in S:
            w("没出去的低优先级球（%d）：%s" % (len(S["low"]["left"]), "，".join(S["low"]["left"]) or "无"))
        if D["no_via"]:
            w("没有过孔的电源或地球（%d）：%s" % (len(D["no_via"]), "，".join("%s %s" % (n, D["balls"][n]["net"]) for n in D["no_via"])))
        if D["lost"]:
            w("分到了层但画不出路径的球（%d）：%s" % (len(D["lost"]), "，".join(D["lost"])))
        if D["crossings"]:
            w("不同线组的线在同一层交叉、换尾也解不开（%d 处，几何步不画，要用钉住项、出口边或目标位置解开）：%s" % (len(D["crossings"]), "，".join(
                "%s %s 处 %s × %s" % (c["layer"], c["node"], c["balls"][0], c["balls"][1]) for c in D["crossings"])))
        w("共用过孔（%d 处，逐处）：%s" % (len(D["shared"]), "" if D["shared"] else "无"))
        for v in D["shared"]:
            w("  %s：%s 共用位 %s（%.4f, %.4f）" % (v["net"], " + ".join(v["balls"]), v["site"], v["pos"][0], v["pos"][1]))
        hard = [c for c in D["channels"] if not c.get("mode")]
        if hard:
            w("电源通道（两侧过孔背离通道，硬约束）：" + "；".join("%s–%s 关掉 %d 个过孔位" % (c["from"], c["to"], len(c["sites"])) for c in hard))
        for c in D["channels"]:
            if c.get("mode") == "avoid":
                w("软通道 %s–%s（过孔尽量不落在两侧，每用一个位代价 %g）：%d 个位里用了 %d 个%s" % (
                    c["from"], c["to"], P.cost["channel"], len(c["sites"]), len(c["used"]),
                    "：" + " ".join(str(s) for s in c["used"]) if c["used"] else ""))
            elif c.get("mode") == "one_side":                # issue 196
                w("单侧通道 %s–%s（%s）：空 %s 侧（%s）%s" % (
                    c["from"], c["to"], c["net"], c["free"] or "无", "，".join("%s 侧 %d 个位有别的网络的过孔" % (k, len(v)) for k, v in c["held"].items()),
                    "；空侧旁没出去的球（判失败）：" + "，".join(c["left_beside"]) if c["left_beside"] else "；空侧旁没有没出去的球"))
        _report_more(w, P, B, D)
        if D.get("fill"):                                    # issue 187
            from Tools.KiCadDesignTools.planning.fanout import fill
            fill.report(w, D)
        _report_own(w, D)                                    # issue 267 (after the fill: its vias in the ways)
        if D.get("power"):                                   # issue 196: the supplies' widest way out
            from Tools.KiCadDesignTools.planning.fanout import neck
            neck.report(w, D["power"])
        if D.get("capacitors"):                              # issue 76
            _report_caps(w, P, B, D)
        for e in D.get("widths") or ():                      # issue 279
            w("自定线宽（[[width]] %s）：%g%s，%d 球，出去 %d%s%s" % (
                " ".join(e["nets"]) or "balls", e["width"], "，必须（按 %d 根细线的位置算）" % e["k"] if e["must"] else "，尽量（几何步能宽就宽）",
                len(e["balls"]), len(e["out"]), "；规则文件放行：%s" % "、".join(e["rule"]) if e["rule"] else "",
                "；没出去：" + "，".join("%s %s（%s%s）" % (x["ball"], x["net"], THIN_WHY.get(x.get("why"), x.get("why", "-")) if x.get("why") != "assign" else
                                                     "分配没给它按宽度的位置", "：" + "、".join(x["balls"]) if x.get("balls") else "") for x in e["left"])
                if e["left"] else ""))
        if D.get("small"):                                   # issue 178
            Q = D["small"]
            w("宽线出的小电源（[[track]] wide = \"unit\"）：%d 球，出去 %d，宽线 %d，并线 %d，按细线出 %d（每个付 [cost] thin %g）；"
              "各层 %s；占的细线位 %s" % (Q["balls"], Q["out"], Q["wide"], len(Q["joined"]), len(Q["thin"]), P.cost["thin"],
                                     "，".join("%s %d" % kv for kv in Q["layers"].items()) or "-",
                                     "，".join("%s %d" % kv for kv in sorted(Q["k"].items()))))
            for t in Q["thin"]:
                w("  细线出：%s %s %s：%s%s" % (t["ball"], t["net"], t["layer"], THIN_WHY.get(t["why"], t["why"]),
                                           "（%s）" % "、".join(t["balls"]) if t.get("balls") else ""))
            if Q["joined"]:
                w("  并线（后者的过孔在走线层连到前者的过孔，一起出去）：" + "，".join("%s ← %s" % tuple(j) for j in Q["joined"]))
            for L, names in (Q.get("power") or {}).items():
                w("  电源层 %s 上的线（铜皮那一步要避让）：%s" % (L, "，".join("%s %s" % (n, D["balls"][n]["net"]) for n in names) or "无"))
        if D.get("small_window"):                            # issue 235: the small supplies' windows
            Q = D["small_window"]
            w("小电源窗口（[solve] small_window = %s，路径%s）：%d 个窗口，保留 %d 个；球区内 0.2 及以上 %.2f -> %.2f mm（几何一步量的）；%.1f s" % (
                Q["variant"], {"frozen": "用窗口的解、窗口外冻结", "relay": "全片重铺"}.get(Q.get("paths"), "全片重铺"),
                len(Q["windows"]), sum(1 for r in Q["windows"] if r.get("kept")), Q["at02_field"][0], Q["at02_field"][1],
                Q["seconds"]))
            for r in Q["windows"]:
                w("  窗口 %d（%s 边，格 %s）：%s；按走廊铺 %s，放回 %s；0.2 %s -> %s mm；挪动过孔 %s；%s变量 %s，%s s；%s" % (
                    r["window"], r["side"], r["box"], "、".join(r["lines"]) or "-", "、".join(r.get("laid") or []) or "-",
                    "、".join(r.get("released") or []) or "-", r.get("at02_before", "-"), r.get("at02_after", "-"),
                    "，".join("%s %s" % (k, "、".join(v)) for k, v in (r.get("moved") or {}).items() if v) or "无",
                    "格子轮次 %d，" % len(r["cell_rounds"]) if r.get("cell_rounds") else "", r.get("vars", "-"), r.get("seconds", "-"),
                    "保留" if r.get("kept") else "不保留：%s" % r.get("why")) +
                  ("（换框再试：%s）" % r["retry"] if r.get("retry") else ""))
            for r in Q.get("skipped") or ():                 # issue 288: a retry the same as a refused one
                w("  再试 %s（%s）：与窗口 %d 相同（输入一样），不再解：%s" % ("、".join(r["lines"]), r["retry"], r["same_as"], r.get("why")))
            if Q.get("thin"):                                # issue 258 (small_window_lines): the thin stretches
                for n, t in sorted(Q["thin"][1].items()):
                    w("  %s 细段（窗口后）：%s" % (n, "，".join("%s mm 宽 %s mm" % (v, k) for k, v in sorted(t.items()))))
            for n, u in sorted((Q.get("unlaid") or {}).items()):     # issue 258: the lines still not laid
                w("  没铺上的线 %s（%s）：0.2 及以上 %s / %s mm；挡它的：%s" % (
                    n, u.get("layer") or "无路", u["at02"], u["field"], "，".join(u["blockers"]) or "没找到（另有原因）"))
        if D.get("small_first"):                             # issue 188
            Q = D["small_first"]
            lv = Q.get("level") or {}
            w("小电源一级（[solve] small_first）：%d 球，出去 %d，路径定下 %d；按档宽 %s；求解 %s，%s s（%s 个变量），实球不少于 %s，"
              "到球区边仍细的 %s 条，细起始段 %s mm，小电源线长 %s mm；分配用的是%s" % (
                  Q["balls"], Q["out"], Q["fixed"], "，".join("%s × %d" % kv for kv in Q["classes"].items()),
                  "最优" if lv.get("status") == 0 else "到时限" if lv.get("status") == 1 else lv.get("message", "-"),
                  lv.get("seconds", "-"), lv.get("vars", "-"), lv.get("count", "-"), lv.get("thin", "-"), lv.get("thin_mm", "-"),
                  lv.get("mm", "-"), {"cost": "带代价的解", "small": "小电源一级自己的解（带代价的解没够数）", "count": "计数解"}.get(Q.get("kept"), Q.get("kept"))))
            if lv.get("total"):                              # "after_count": N and what is short of it, said aloud
                T_ = lv["total"]
                ph = (D["solve"].get("low") or {})
                n_ph = T_["count"] - (D["solve"].get("high") or {}).get("out", 0)
                w("  after_count：高优先级球和低优先级球一起的个数 N = %d（其中低优先级球 %d；%s，%s s）；小电源一级里留下低优先级球 %s；"
                  "最后低优先级球出去 %s / %s%s" % (
                      T_["count"], T_["low"], "已证明" if T_["status"] == 0 else "到时限，界 %s" % T_.get("bound"), T_["seconds"],
                      lv.get("low", "-（这一级没有解）"), ph.get("out"), ph.get("of"),
                      "，比 N 少 %d 个：%s" % (n_ph - ph["out"], "、".join(ph.get("left") or [])) if ph.get("out") is not None and ph["out"] < n_ph else ""))
            if Q["joined"]:
                w("  并线：" + "，".join("%s ← %s（%s）" % (a, b_, "同一过孔" if k == "ball" else "线到前者的过孔") for a, b_, k in Q["joined"]))
            if Q["thin"]:
                w("  模型里细起始段（到档宽前的步数；挡它的过孔）：" + "，".join("%s %s（%s）" % (
                    t["ball"], t["steps"] if t["steps"] is not None else "到边都细", "、".join(t.get("held_by") or []) or "-") for t in Q["thin"]))
            if Q.get("must"):                                # third round: a must track not at its class width fails
                w("  必保（must）%d 球：%s" % (len(Q["must"]["balls"]), "全部到本级线宽" if not Q["must"]["short"] else "没到本级线宽的：" + "，".join(
                    "%s（%s）" % (t["ball"], "挡它的过孔 " + "、".join(t["held_by"]) if t.get("held_by") else t.get("why", "-"))
                    for t in Q["must"]["short"])))
            for line_ in lanes.lines(lv["lanes"]) if lv.get("lanes") else ():      # issue 211
                w("  " + line_)
            if lv.get("check"):                              # issue 211: the lanes against the same without them
                ck = lv["check"]
                w("    和不带通道比：出得去的高优先级球 %s → %s；电源球有过孔 / [[plane]] 球够得着 / [[plane]] 过孔数 %s → %s；核对 %d 轮，%s s" % (
                    ck["before"], ck["after"], " / ".join(str(x) for x in ck["supply"][0]), " / ".join(str(x) for x in ck["supply"][1]),
                    len(ck["rounds"]), ck["seconds"]))
            if lv.get("lane"):                               # issue 202: the sites the must tracks hold free
                LN = lv["lane"]
                w("  孔位代价（[cost] lane_site = %g）：要空着的孔位 %d 个，代价 %g；" % (LN["coef"], LN["held"], LN["cost"]) + "，".join(
                    "%s %s 朝 %s 空 %d 个（%s）" % (n, t["layer"], t["side"] or "-", len(t["sites"]), " ".join("(%d,%d)" % tuple(s) for s in t["sites"]) or "-")
                    for n, t in LN["tracks"].items()))
            G_ = lv.get("guided")
            if G_:
                w("  guided：理想线位 %s s（细 %s 条），要空着的孔位 F %d 个；一起数 N = %s（%s s）；F 里的过孔 %s → %s（%s s）%s" % (
                    G_["ideal"]["seconds"], G_["ideal"].get("thin", "-"), G_["F"], G_["count"]["N"], G_["count"]["seconds"],
                    G_["in_F"]["before"], G_["in_F"]["after"], (G_.get("fewest") or {}).get("seconds", "-"),
                    "：" + "、".join(G_["in_F"]["balls"]) if G_["in_F"]["balls"] else ""))
            for L, names in (Q.get("power") or {}).items():
                w("  电源层 %s 上的线（铜皮那一步要避让）：%s" % (L, "，".join("%s %s" % (n, D["balls"][n]["net"]) for n in names) or "无"))
            G_ = Q.get("low")
            if G_:
                w("  低优先级球少出 %d 个；放开小电源的节点后能出的 %d 个：%s；其余 %s" % (
                    len(G_["lost"]), len(G_["freed"]), "，".join("%s（被 %s 挡）" % (n, "、".join(G_["by"][n]) or "?") for n in G_["freed"]) or "无",
                    "、".join(G_["other"]) or "无"))
        if D.get("pairs"):                                   # issue 160
            pr = D["pairs"]
            w("差分对 %d 对：成对出（一条宽 2 的路）%d 对，拆开出 %d 对；每根单独走至多 %d 步（join %g mm）后会合" % (
                len(pr), sum(1 for r in pr if r["unit"]), sum(1 for r in pr if not r["unit"]), B.join, P.pairs["join"]))
            for r in pr:
                w("  %s（%s / %s）：%s %s 边，%s；线头中心距 %s%s" % (
                    r["pair"], r["balls"][0], r["balls"][1], r["layer"] or "-", r["side"] or "-",
                    "会合点 %s，单独走 %d / %d 步，未并行约 %.2f / %.2f mm（估计）" % (r["meet"], r["alone"][0], r["alone"][1], *r["uncoupled"])
                    if r["unit"] else pair_split_text(r),
                    "%.4f" % r["pitch"] if r["pitch"] is not None else "-",
                    "，中间夹着 " + "、".join(r["between"]) if r["between"] else ""))
                if "class" in r:                             # issue 222
                    w("    类 %s%s，过孔位 %s%s%s" % (r["class"], "（late）" if r["late"] else "", " / ".join(str(v) for v in r["vias"]),
                                                 "" if r.get("in_line") is None else "，%s" % ("与出口边垂直排" if r["in_line"] else "不与出口边垂直排"),
                                                 "；不通过：" + "；".join(r["fail"]) if r["fail"] else ""))
        if D["boundary"]:
            w("自己的铜皮块里没有过孔位的电源球（贴着块的边界，放开到任意位）：" + "，".join(D["boundary"]))
        if D["pins"]:
            w("钉住项（%d 个球）：%s" % (len(D["pins"]), "，".join("%s %s%s" % (
                n, " ".join("%s=%s" % kv for kv in sorted(p["pin"].items())), "" if p["out"] else "（没出去）") for n, p in sorted(D["pins"].items()))))
        for name, g in D["groups"].items():
            w("线组 %s：线头 %d 个，顺时针顺序：%s" % (name, len(g["stubs"]), " ".join(
                "%s(%s@%s%s)" % (s["net"], s["ball"], s["layer"], s["side"]) for s in g["stubs"]) or "无"))
            if g["wanted"] is not None:
                w("  对端顺序：%s；颠倒 %d 对" % (" ".join(g["wanted"]), g["inversions"]))
                if g["swaps"]:
                    w("  换位建议：" + "，".join("%s 处的 %s 改接 %s" % (s["ball"], s["net"], s["takes"]) for s in g["swaps"])
                      + "；换后颠倒 %d 对" % g["inversions_after"])
                else:
                    w("  换位建议：无%s" % ("（没有声明可换位的网络）" if g["inversions"] else ""))
    w("")
    if problems:
        w("产物自查：%d 处不符" % len(problems))
        for p in problems:
            w("  " + p)
    else:
        w("产物自查：通过（过孔位、通道、容量、路径、钉住项、差分对、清单和合计）")
    w("模型的口径：只按格点上的通道计数；不查线序、等长、差分对并行%s；同一线组的线互不交叉，不同线组（各自有出口边或目标）" % (
        "；背面电容按候选位和小方格摆（issue 76）" if any(B.cap_parts for B in P.bgas.values()) else "、背面电容"))
    w("之间交叉的两根在交叉点之后互换去路（双方的出口边都允许时），换不了的列出、几何步不画。板子上的结论由扇出检查读板子给。")
    return "\n".join(o) + "\n"
