"""BGA fan-out, the vias filled in last (issue 187): after the assignment has decided everything (the high-priority balls,
the low-priority levels, the back-side capacitors, the small supplies, every path), the empty via sites of a [[bga.<ref>.plane]]
entry with `fill` take a via of its net wherever one fits. Geometric and deterministic: no solve, and nothing decided
before moves. A fan.toml without `fill` gives the products as before.

    python -m Tools.KiCadDesignTools.planning.fanout.fill <board dir> [--fan FILE] [--assign FILE] [--out DIR]

    The assignment step (planning.fanout.assign) runs the fill at its end; this command does the fill alone again on an
    existing fan_assign.json (after a change of `fill` only, without solving again) and writes fan_assign.json / .txt
    as the assignment step would (fan_assign.log is left as it is).

How a site is judged (the copper as the geometry step draws the assignment: the same function, geometry.draw_bga, in
the assignment step with `pick`, so the two never disagree). Candidates: every via site of the field without a via
(any net) with at least one ball of the net at its four corners. Each is judged, first failing reason named:
  edge         the outermost row of via sites (the assignment's edge_site rule; data.Bga.is_edge)
  channel      a site beside a power channel (closed or "avoid": the sites kept for the supply copper, #52); issue
               196: a site of the free side of a one-sided channel (the product's "free"; the other side may be filled)
  part         a rectangle [[reserve]]d for another net's back-side pad; a back-side capacitor's courtyard holding the
               site (unless the site lies on a pad of the capacitor of the via's own net, its ground pad); a capacitor's
               pad or stub of another net nearer than the clearance (the via's pad) or the hole to copper (its hole)
  block        a [[block]] of the net that does not hold the site
  plan_only    a plan-only ball's planned via site or pad-layer path node, its planned via or pad-layer path (a track of
               the narrow width on its centre line) nearer than the rules, a strip beside the site on another layer
               whose tracks and plan-only balls would no longer fit (the fan-out check's `plan_only` count)
  track        another net's copper on any layer nearer than the clearance (the via's pad) or the hole to copper (its
               hole): tracks, track ends, joins, ties, the lattice, pads, vias; a strip beside the site on another
               signal layer whose tracks would no longer fit with the via (the fan-out check's `capacity` count:
               data.strip_cap with the BGA's track and clearance beside the vias on the strip's two sites); and a site
               the net's copper cannot reach (no half-diagonal or dog-bone of the net clear)
  neck         (issue 196, a [[block]] with `neck`) the via would take a supply's via below its block's neck, and below
               what it had (planning.fanout.neck: every via so far, the plan-only balls' planned ones, each filled one)
Order (where `fill = N` stops at N vias of the net on the BGA): the centres of 2 x 2 blocks of the net's balls first,
then by the number of the net's balls at the four corners (more first), then nearer the field's centre, then by row
and column. Each via taken is copper for the next ones. Issue 252 ([caps] more_vias, the product's "more_vias"): the
sites at the corners of more of the net's balls without a via of their own first, then as above.
How it is joined (on the pad layer): mesh = "lattice": the four half-diagonals from the site to its corner positions
that lead to a ball of the net or to a position the net's lattice already reaches, each at the lattice's widths in turn
(`tie`, `thin`, the narrowest) where clear; one that is already drawn (the lattice through an empty site) is kept and
cut at the via (its two pieces end on the via). Other nets: one dog-bone (`bone`, else the narrowest) to the first
neighbouring ball of the net (NW, NE, SW, SE) that is clear.

Products: fan_assign.json "fill" (only for a BGA with a `fill` entry): {"vias": [{"site", "pos", "net", "balls" (the
net's balls joined to it directly), "new" (tracks drawn for it)}], "nets": {net: {"target" ("all" or N), "before" /
"after" (the net's vias on the BGA), "added", "candidates", "blocks" (2 x 2 blocks of the net's balls), "blocks_before",
"blocks_after" (those with a via of the net at the centre), "not": {reason: count}, "untried" (left when N was
reached)}}, "not": [{"site", "net", "why", "text"}], "seconds"}; the geometry step draws them (via role "fill", tracks
role "fill", named "<ball>-#f<k>") and holds each against the copper again (finding `fill`); the fan-out check's item
`fill` holds them on the board. ratio and per_via (product, fan-out check) never count a fill via as a fault.
"""
import collections, json, math, os, sys, time

from Tools.KiCadDesignTools.planning.fanout import data

WHY = {"edge": "外排", "channel": "电源通道旁", "part": "器件", "block": "铜皮块外", "plan_only": "只规划的球", "track": "线",
       "neck": "电源块通路"}
ORDER = ("edge", "channel", "part", "block", "plan_only", "track", "neck")
CHANNELS = True       # the sites beside a power channel stay empty (a trial switches it off to measure what they cost)


def wanted(B):
    """{net: True | N} of the BGA's [[plane]] entries with `fill` (nets of plane balls only)."""
    out = {}
    for b in B.balls.values():
        if b.kind == "plane" and b.policy is not None and B.planes[b.policy].get("fill"):
            out[b.net] = B.planes[b.policy]["fill"]
    return dict(sorted(out.items(), key=lambda kv: (next(b.policy for b in B.balls.values() if b.kind == "plane" and b.net == kv[0]), kv[0])))


def corner_balls(B, s):
    """The ball names at the four corners of via site s (NW, NE, SW, SE; None where no ball)."""
    i, j = s
    return [B.at.get(q) for q in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j))]


def blocks(B, net):
    """The via sites at the centre of a 2 x 2 block of the net's plane balls."""
    return [(i, j) for i in range(1, B.ncol) for j in range(1, B.nrow)
            if all(n is not None and B.balls[n].kind == "plane" and B.balls[n].net == net for n in corner_balls(B, (i, j)))]


def _crosses(p, q, a, b):
    """check.crosses: segment p-q crosses the gate a-b inside it (half-open on the segment's side)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    sp = dx * (p[1] - a[1]) - dy * (p[0] - a[0])
    sq = dx * (q[1] - a[1]) - dy * (q[0] - a[0])
    sp = 0.0 if abs(sp) < 1e-9 else sp
    sq = 0.0 if abs(sq) < 1e-9 else sq
    if not ((sp < 0 <= sq) or (sq < 0 <= sp)):
        return False
    t = sp / (sp - sq)
    x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
    u = ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)
    return 1e-6 < u < 1 - 1e-6


# ---------------------------------------------------------------------------------------------------- the overlay
def overlay(K):
    """Issue 187, inside geometry.draw_bga after the mesh passes and before the self-check. K: a namespace of the
    step's state (B, D, pick, segs, via_at, via_list, via_balls, pads, plan_via, plan_lines, respect, clear, planned,
    copper, problem, the rule values in grid units, ball_xy, site_xy, lattice_nets, mesh). With K.pick (the assignment
    step) the candidates are judged in order and taken; else the assignment's D["fill"] is drawn again, each via judged
    as it was (one that no longer fits is a finding `fill`, not drawn). Appends to segs, via_at, via_list, via_balls.
    -> (the geometry product's "fill", the assignment's record or None)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry as g_
    B, D = K.B, K.D
    want = wanted(B)
    if K.pick:
        if not want:
            return None, None
    elif not D.get("fill"):
        return None, None
    G = g_.G
    gi, mm, Seg, Index, box = g_.gi, g_.mm, g_.Seg, g_.Index, g_._box
    pt_seg, seg_seg = g_._pt_seg, g_._seg_seg
    s_, rvia, rhole, h2c, rpad, w, wn = K.s, K.rvia, K.rhole, K.h2c, K.rpad, K.w, K.wn
    drawn = getattr(K, "drawn", False)                       # issue 252, [geometry] fill = "last": the drawn copper only
    planned_ = (lambda *a_: None) if drawn else K.planned
    pad_layer = B.pad_layer
    keep_mm = max(rvia + s_, rhole + h2c) / G
    vpos = lambda q: K.site_xy(*q)
    pol = {}
    for b in B.balls.values():
        if b.kind == "plane" and b.policy is not None:
            pol.setdefault(b.net, B.planes[b.policy])

    def widths(net):
        """The lattice's widths for the net (geometry._lattice), or a dog-bone's."""
        if net in K.lattice_nets:
            th = pol[net].get("thin", [])
            ws = [K.tie] + ([] if th is False else sorted({gi(v) for v in th if gi(v) < K.tie}, reverse=True) + ([wn] if wn < K.tie else []))
            return list(dict.fromkeys(ws))
        return list(dict.fromkeys([K.bone, wn]))
    # the plan-only balls' plan: planned via sites, pad-layer path nodes, strips on the other layers
    ph_sites = {q for q in K.plan_via}
    ph_nodes = set()
    ph_use = collections.Counter()
    for name, d in D["balls"].items():
        if not B.balls[name].plan_only or not d.get("layer") or not d.get("nodes"):
            continue
        nodes = [tuple(q) for q in d["nodes"]]
        if d["layer"] == pad_layer:
            ph_nodes |= set(nodes)
        else:
            for a, b in zip(nodes, nodes[1:]):
                ph_use[d["layer"], tuple(sorted(B.flank(d["layer"], min(a, b), max(a, b))[0]))] += 1
    ph_lines = [(a, b, gname) for L, gname, pts in K.plan_lines if L == pad_layer for a, b in zip(pts, pts[1:])]
    caps_placed = (D.get("capacitors") or {}).get("placed", [])
    other_layers = [L for L in K.signal_layers if L != pad_layer]
    by_layer = collections.defaultdict(list)                 # the drawn tracks of the other signal layers (strip counts)
    for x in K.segs:
        if x.layer in other_layers:
            by_layer[x.layer].append(x)
    ix = K.copper()                                          # every seg, pad, via and planned via as drawn so far
    if drawn:                                                # issue 252: the drawn copper only, no planned via
        class _Drawn:
            def __init__(self, ix_):
                self.ix_ = ix_

            def near(self, bx):
                return [o for o in self.ix_.near(bx) if o[0] != "plan_only"]

            def add(self, item, bx):
                self.ix_.add(item, bx)
        ix = _Drawn(ix)
    # issue 196: the free side of each one-sided channel, and the supplies' widest ways out (neck.Guard)
    from Tools.KiCadDesignTools.planning.fanout import neck as neck_
    shut = neck_.closed_sites(B, D)
    guard, keep_n = None, neck_.keep_of(B)
    if neck_.has_neck(B):
        held_ = [((v["pos"][0] / G, v["pos"][1] / G), v["net"], keep_n, "%s %s" % (v["net"], list(q))) for q, v in sorted(K.via_at.items())]
        held_ += [((pos[0] / G, pos[1] / G), None, keep_n, "plan-only ball %s" % g) for q, (pos, g) in sorted(K.plan_via.items()) if q not in K.via_at]
        guard = neck_.Guard(B, B.regions, B.necks, held_, B.rules["via"] / 2, tracks=neck_.seg_tracks(B, K.segs, G))
    reach = rvia + s_ + h2c + max([x.w for x in K.segs] + [w]) + max(rpad, rvia)
    from Tools.KiCadDesignTools.planning.fanout import caps, product

    def strips(q, net):
        """The strips beside site q on the other signal layers that a via there leaves too narrow. -> (why, text) or None."""
        i, j = q
        for L in other_layers:
            for q2 in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
                if not (0 <= q2[0] <= B.ncol and 0 <= q2[1] <= B.nrow):
                    continue
                a, b = vpos(q), vpos(q2)
                used = sum(1 for x in by_layer[L] if _crosses(x.a, x.b, a, b))
                gate = tuple(sorted((q, q2)))
                k_ph = ph_use.get((L, gate), 0)
                if not used and not k_ph and q2 not in ph_sites:
                    continue
                ln = math.hypot(b[0] - a[0], b[1] - a[1]) / G
                halves = [keep_mm for e in (q2,) if e in K.via_at]
                room0 = data.strip_cap(ln, B.track, B.rules["clearance"], halves)
                room1 = data.strip_cap(ln, B.track, B.rules["clearance"], halves + [keep_mm])
                if used > room1 and room1 < room0:
                    return "track", "%s: the strip %s-%s holds %d tracks, room for %d with the via" % (L, list(q), list(q2), used, room1)
                if k_ph or q2 in ph_sites:
                    planned = [keep_mm for e in (q2,) if e in ph_sites and e not in K.via_at]
                    r0 = data.strip_cap(ln, B.track, B.rules["clearance"], halves + planned)
                    r1 = data.strip_cap(ln, B.track, B.rules["clearance"], halves + planned + [keep_mm])
                    if used + k_ph > r1 and r1 < r0:
                        return "plan_only", "%s: the strip %s-%s holds %d tracks and %d plan-only balls, room for %d with the via" % (
                            L, list(q), list(q2), used, k_ph, r1)
        return None

    def placed_ok(q, net, p):
        """The via of `net` at site q (position p, grid units) against everything but its joins. -> (why, text) or None."""
        if B.is_edge(q):
            return "edge", "the outermost row of via sites"
        if CHANNELS and (q in B.closed or q in B.avoid):
            return "channel", "beside a power channel"
        if q in shut:                                        # issue 196
            return "channel", "the free side of the one-sided channel %s" % shut[q]
        if B.reserved.get(q, {net}) != {net} and not drawn:
            return "part", "reserved for a back-side pad of %s" % "/".join(sorted(B.reserved[q]))
        bl = [k for k in B.blocks if k["net"] == net]
        if bl and not any(neck_.in_block(k, (p[0] / G, p[1] / G)) for k in bl):
            return "block", "outside the net's [[block]]"
        # the plan-only balls (not with fill = "last": the drawn copper only)
        if drawn:
            pass
        elif q in ph_sites:
            return "plan_only", "the planned via site of plan-only ball %s" % K.plan_via[q][1]
        if q in ph_nodes and not drawn:
            return "plan_only", "a node of a plan-only ball's planned pad-layer path"
        if K.respect and not drawn:
            for q2, (pos, gname) in K.plan_via.items():
                if q2 in K.via_at:
                    continue
                d = math.hypot(pos[0] - p[0], pos[1] - p[1])
                if d - 2 * rvia < s_ - 0.5 or d - rvia - rhole < h2c - 0.5:
                    return "plan_only", "the planned via of plan-only ball %s" % gname
            for a, b, gname in ph_lines:
                if pt_seg(p, a, b) - w / 2.0 - rvia < s_ - 0.5:
                    return "plan_only", "the planned way of plan-only ball %s" % gname
        # the back-side capacitors
        pm = (p[0] / G, p[1] / G)
        for r in caps_placed:
            own =[k for k in ("rail_pad", "gnd_pad") if r[k]["net"] == net and product.cap_box(r[k]["box"]).inside(pm)]
            if caps.in_poly(pm, [tuple(c) for c in r["court"]]) and not own and not drawn:
                return "part", "inside the courtyard of %s" % r["ref"]
            for k in ("rail_pad", "gnd_pad"):
                pd = r[k]
                if pd["net"] == net:
                    continue
                dist = product.cap_box(pd["box"]).dist(pm)
                if dist - rvia / G < B.rules["clearance"] - 1e-6 or dist - rhole / G < h2c / G - 1e-6:
                    return "part", "%.4f mm from pad %s (%s) of %s" % (dist - rvia / G, pd["num"], pd["net"], r["ref"])
                path = [tuple(c) for c in (pd.get("path") or [])]
                for a, b in zip(path, path[1:]):
                    dd = caps.seg_pt(pm, a, b) - r["width"] / 2
                    if dd - rvia / G < B.rules["clearance"] - 1e-6 or dd - rhole / G < h2c / G - 1e-6:
                        return "part", "%.4f mm from the stub of %s (%s)" % (dd - rvia / G, r["ref"], pd["net"])
        # the copper drawn, every layer (a via goes through all)
        for o in ix.near(box(p, p, reach)):
            if o[0] == "seg":
                x = o[1]
                if x.net == net:
                    continue
                dist = pt_seg(p, x.a, x.b) - x.w / 2.0
                if dist - rvia < s_ - 0.5 or dist - rhole < h2c - 0.5:
                    return "track", "%.4f mm from the %s %s of %s (%s)" % ((dist - rvia) / G, x.layer, x.role, x.net, x.ball)
            elif o[0] == "pad":
                if o[3] == net:
                    continue
                dist = math.hypot(o[1][0] - p[0], o[1][1] - p[1]) - o[2]
                if dist - rvia < s_ - 0.5:
                    return "track", "%.4f mm from the pad of %s (%s)" % ((dist - rvia) / G, o[4], o[3])
            elif o[0] == "via":
                dist = math.hypot(o[1][0] - p[0], o[1][1] - p[1])
                if o[2] != net and (dist - 2 * rvia < s_ - 0.5 or dist - rvia - rhole < h2c - 0.5):
                    return "track", "%.4f mm from the via of %s" % ((dist - 2 * rvia) / G, o[2])
                if dist - 2 * rhole < h2c - 0.5:
                    return "track", "%.4f mm from the hole of a via of %s" % ((dist - 2 * rhole) / G, o[2])
        return None if drawn else strips(q, net)

    def through(net, p):
        """The net's pad-layer segments that pass through p (not ending there) and those that end there."""
        on, ends = [], []
        for o in ix.near(box(p, p, 2)):
            if o[0] != "seg":
                continue
            x = o[1]
            if x.net != net or x.layer != pad_layer:
                continue
            if x.a == p or x.b == p:
                ends.append(x)
            elif pt_seg(p, x.a, x.b) <= 1:
                on.append(x)
        return on, ends

    def covered(net, a, b):
        """A segment a-b of the net already drawn (a drawn segment of the net on the pad layer holds both points)."""
        for o in ix.near(box(a, b, 2)):
            if o[0] == "seg" and o[1].net == net and o[1].layer == pad_layer and pt_seg(a, o[1].a, o[1].b) <= 1 and pt_seg(b, o[1].a, o[1].b) <= 1:
                return True
        return False

    def crosses_own(net, sg):
        """sg meets a segment of its net on the pad layer elsewhere than at its two ends (the ball or lattice position,
        the via): a corner the lattice does not have. -> True."""
        far = lambda e, q: math.hypot(e[0] - q[0], e[1] - q[1]) > 1
        for o in ix.near(box(sg.a, sg.b, 2)):
            if o[0] != "seg":
                continue
            x = o[1]
            if x.net != net or x.layer != pad_layer or seg_seg(sg.a, sg.b, x.a, x.b) > 1:
                continue
            at_end = pt_seg(sg.a, x.a, x.b) <= 1 or pt_seg(sg.b, x.a, x.b) <= 1
            inner = any(pt_seg(e, sg.a, sg.b) <= 1 and far(e, sg.a) and far(e, sg.b) for e in (x.a, x.b))
            if not at_end or inner:
                return True
        return False

    def joins(q, net, p, k0):
        """The tracks that join the via at q to the net: [(ball or "", Seg)] new, [balls] already joined; or (why, text)."""
        corners = [(q[0] - 1, q[1] - 1), (q[0], q[1] - 1), (q[0] - 1, q[1]), (q[0], q[1])]
        on, ends = through(net, p)
        have = []
        for c in corners:
            if not (0 <= c[0] < B.ncol and 0 <= c[1] < B.nrow):
                continue
            n = B.at.get(c)
            if n is not None and B.balls[n].net == net and covered(net, K.ball_xy(*c), p):
                have.append(n)
        new, why = [], None
        lattice = net in K.lattice_nets
        k = k0
        for c in corners:
            if not (0 <= c[0] < B.ncol and 0 <= c[1] < B.nrow):
                continue
            n = B.at.get(c)
            cp = K.ball_xy(*c)
            if n is not None:
                if B.balls[n].net != net or B.balls[n].kind != "plane" or n in have:
                    continue
            else:
                if not lattice:
                    continue
                o2, e2 = through(net, cp)                    # a position the net's lattice already reaches
                if not o2 and not e2:
                    continue
                if covered(net, cp, p):
                    continue
            for W in widths(net):
                sg = Seg(net, pad_layer, cp, p, W, "fill", "%s-#f%d" % (n or "", k))
                bad = K.clear(sg, W, ix, net) or planned_(sg, W)
                if bad is None and crosses_own(net, sg):
                    bad = "the net's own copper crossing it"
                if bad is None:
                    new.append((n, sg))
                    k += 1
                    break
                why = why or bad
            if new and not lattice:
                break                                        # one dog-bone for the other nets
        if not new and not have and not on and not ends:
            if why and "plan-only" in why:
                return "plan_only", "no join of %s is clear (%s)" % (net, why)
            return "track", "no join of %s is clear%s" % (net, " (%s)" % why if why else "")
        return new, have, on

    def take(q, net, p, new, on):
        v = {"pos": p, "net": net, "balls": [], "role": "fill"}
        K.via_at[q] = v
        K.via_list.append((p, net))
        K.via_balls[p] = []
        ix.add(("via", p, net), box(p, p))
        for x in on:                                         # a track of the net through the site: cut at the via
            k = K.segs.index(x)
            x1 = Seg(x.net, x.layer, x.a, p, x.w, x.role, x.ball)
            x2 = Seg(x.net, x.layer, p, x.b, x.w, x.role, x.ball)
            K.segs[k:k + 1] = [x1, x2]
            ix.add(("seg", x1), box(x1.a, x1.b))
            ix.add(("seg", x2), box(x2.a, x2.b))
            x.layer = None                                   # the old one is gone (Index has no removal)
        for _, sg in new:
            K.segs.append(sg)
            ix.add(("seg", sg), box(sg.a, sg.b))
        return v

    def judge_take(q, net, k0):
        p = vpos(q)
        bad = placed_ok(q, net, p)
        if not bad and guard is not None:                    # issue 196: no supply's via below its neck
            bad = guard.judge((p[0] / G, p[1] / G), net, keep_n)
        if bad:
            return bad
        got = joins(q, net, p, k0)
        if isinstance(got[0], str):
            return got
        new, have, on = got
        v = take(q, net, p, new, on)
        if guard is not None:
            guard.take((p[0] / G, p[1] / G), net, keep_n, "%s fill %s" % (net, list(q)))
        balls = sorted(set(have) | {n for n, _ in new if n}, key=lambda n: (B.balls[n].r, B.balls[n].c))
        v["fill"] = balls
        return {"site": list(q), "pos": [mm(p[0]), mm(p[1])], "net": net, "balls": balls, "new": len(new)}, len(new)

    # ---- the vias
    nets = list(want) if K.pick else sorted({v["net"] for v in D["fill"]["vias"]})
    before = {net: sum(1 for v in K.via_at.values() if v["net"] == net) for net in nets}
    blk = {net: blocks(B, net) for net in nets}
    blocks_before = {net: sum(1 for q in blk[net] if q in K.via_at and K.via_at[q]["net"] == net) for net in nets}
    vias, nots = [], []
    stats = {}
    k_name = [0]
    if K.pick:
        cx, cy = 0.0, 0.0
        for net in nets:
            cands = []
            for i in range(B.ncol + 1):
                for j in range(B.nrow + 1):
                    q = (i, j)
                    if q in K.via_at:
                        continue
                    mine = sum(1 for n in corner_balls(B, q) if n is not None and B.balls[n].kind == "plane" and B.balls[n].net == net)
                    if not mine:
                        continue
                    p = vpos(q)
                    bare = 0                                 # issue 252 ([caps] more_vias): the balls without a via of
                    if "more_vias" in D:                     # their own first
                        bare = -sum(1 for n in corner_balls(B, q) if n is not None and B.balls[n].kind == "plane"
                                    and B.balls[n].net == net and not (D["balls"][n].get("via")))
                        cands.append((bare, (0 if mine == 4 else 1), -mine, round(math.hypot(p[0] - cx, p[1] - cy)), j, i))
                    else:
                        cands.append(((0 if mine == 4 else 1), -mine, round(math.hypot(p[0] - cx, p[1] - cy)), j, i))
            cands.sort()
            target = want[net]
            room = None if target is True else max(0, int(target) - before[net])
            got, why_n, untried = 0, collections.Counter(), 0
            for c in cands:
                q = (c[-1], c[-2])
                if room is not None and got >= room:
                    untried += 1
                    continue
                if q in K.via_at:                            # taken by a net before this one
                    continue
                r = judge_take(q, net, k_name[0])
                if isinstance(r[0], str):
                    why_n[r[0]] += 1
                    nots.append({"site": list(q), "net": net, "why": r[0], "text": r[1]})
                    continue
                rec, n_new = r
                k_name[0] += n_new
                vias.append(rec)
                got += 1
            stats[net] = {"target": "all" if target is True else int(target), "candidates": len(cands), "added": got,
                          "not": {k: why_n[k] for k in ORDER if why_n[k]}, "untried": untried}
    else:
        for v in D["fill"]["vias"]:
            q = tuple(v["site"])
            r = judge_take(q, v["net"], k_name[0]) if q not in K.via_at else ("track", "the site holds a via already")
            if isinstance(r[0], str):
                K.problem("fill", "the fill via of %s at %s does not fit: %s" % (v["net"], list(q), r[1]), None, vpos(q), [])
                continue
            k_name[0] += r[1]
            vias.append(r[0])
        for net in nets:
            stats[net] = {"added": sum(1 for v in vias if v["net"] == net)}
    for net in nets:
        stats[net].update(before=before[net], after=before[net] + stats[net]["added"], blocks=len(blk[net]),
                          blocks_before=blocks_before[net],
                          blocks_after=sum(1 for q in blk[net] if q in K.via_at and K.via_at[q]["net"] == net))
    # the lattice's numbers again where vias were added (pieces, largest, the share on the lattice)
    for net in nets:
        if net in K.lattice_nets and net in K.mesh and stats[net]["added"]:
            items = [(x.a, x.b, x.w) for x in K.segs if x.net == net and x.layer == pad_layer]
            st = g_.plane_stats(B, net, items, K.tie, K.h, [v["pos"] for v in K.via_at.values() if v["net"] == net], rpad)
            K.mesh[net].update(st)
            K.mesh[net]["fill"] = stats[net]["added"]
    geo = {"vias": len(vias), "nets": {net: {k: stats[net][k] for k in ("added", "before", "after", "blocks", "blocks_before", "blocks_after")}
                                       for net in nets}}
    rec = {"vias": vias, "nets": stats, "not": nots} if K.pick else None
    return geo, rec


# ---------------------------------------------------------------------------------------------------- the step
def apply(P, prod):
    """The assignment step's last step: every BGA with a `fill` entry drawn as the geometry step will draw it, the
    fill picked there; its record into prod["bga"][ref]["fill"]. A BGA without one: nothing (the product as before)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry
    for ref, B in P.bgas.items():
        if not wanted(B):
            continue
        t0 = time.time()
        D = json.loads(json.dumps(prod["bga"][ref]))         # as the geometry step reads it from fan_assign.json
        D.pop("fill", None)
        got = geometry.draw_bga(P, B, D, pick=True)
        rec = got["fill_pick"]
        rec["seconds"] = round(time.time() - t0, 1)
        prod["bga"][ref]["fill"] = rec
    return prod


def report(w, D):
    """The report's lines of one BGA's fill (product.report)."""
    F = D.get("fill")
    if not F:
        return
    for net, s in F["nets"].items():
        w("补的过孔（fill，%s）%s：补了 %d 个（%s 的过孔 %d → %d）；2 × 2 块中心有孔 %d → %d / %d 块；候选位 %d 个，没补上的%s%s；%.1f s" % (
            "全补" if s["target"] == "all" else "补到 %d 个" % s["target"], net, s["added"], net, s["before"], s["after"],
            s["blocks_before"], s["blocks_after"], s["blocks"], s["candidates"],
            "：" + "，".join("%s %d" % (WHY[k], v) for k, v in s["not"].items()) if s["not"] else "：无",
            "；到 %d 个停，余下 %d 个位没试" % (s["target"], s["untried"]) if s["untried"] else "", F.get("seconds", 0.0)))


def main(argv):
    import argparse
    from Tools.KiCadDesignTools.planning.fanout import product
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board_dir")
    ap.add_argument("--fan")
    ap.add_argument("--assign")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    try:
        P = data.load(a.board_dir, a.fan)
        path = a.assign or os.path.join(P.home, "fan_assign.json")
        try:
            prod = json.load(open(path, encoding="utf-8"))
        except FileNotFoundError:
            raise data.FanError("no assignment %s (planning.fanout.assign writes it)" % path)
        if prod.get("tool") != "planning.fanout.assign":
            raise data.FanError("%s is not a product of planning.fanout.assign" % path)
        for D in prod["bga"].values():
            D.pop("fill", None)
        apply(P, prod)
        from Tools.KiCadDesignTools.planning.fanout import neck
        neck.apply(P, prod)                                  # issue 196: the widest ways out after the fill
    except data.FanError as e:
        print("fan.toml: %s" % e)
        return 2
    problems = product.verify(P, prod)
    out = a.out or P.home
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "fan_assign.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(product.dumps(prod))
    with open(os.path.join(out, "fan_assign.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(product.report(P, prod, problems))
    for ref, D in prod["bga"].items():
        report(lambda line: print("%s: %s" % (ref, line)), D)
    for p in problems:
        print("  CHECK " + p)
    print("wrote %s (.json, .txt)" % os.path.join(out, "fan_assign").replace("\\", "/"))
    return 3 if problems else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
