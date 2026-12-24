"""Issue 232: back-side parts under a BGA in two steps, like the tracks (topology, then geometry).

Step 1, topology (`enumerate_type`, called by caps.build for each type when [caps] part_gap is written): a candidate is
(supply via site, ground via site, orientation, body centre on the occupancy grid of a quarter pitch). It is valid when,
with the body there, the supply pad is within reach_supply of its site and the ground pad within reach_ground of its
site: the Euclidean distance from the pad to the via's copper (pad edge to via edge, 0 when the via overlaps the pad;
`reach`). No stub is generated or boxed for the choice. Orientations 0 / 90 (+ 180: both polarities); 45 / 135 only for
two sites diagonal to each other (never an 0603). Pruned in three steps (enumerated with numpy over the grid offsets):
(1) per (supply site, ground site, orientation) the non-dominated centres, at most two: the supply pad on / nearest its
via, and the ground pad on / nearest its via; (2) per supply site the `grounds_max` cheapest ground sites; (3) per part
round-robin over the supply sites (each site's cheapest first) up to `cands_max`. The record a candidate becomes is
caps._judge's, at the grid position; its `cells` are the occupancy grid's squares its courtyard shrunk by `nudge` meets,
and a stub's thin corridor from the pad to its via (the last via_r + clearance before the via left out: stubs of one
net into one shared via may meet there). The placing model allows one part per square (cell rows).

Step 2, geometry (`settle`): for the chosen parts, orientations fixed, each centre free within +-nudge; per cluster an
LP (scipy linprog, in-process): each pad within reach of its via (octagonal norm), courtyards apart (CRT_MIN, along the
face axis that separates them best at the grid positions), pads part_gap apart, a stub's points the stub's half width
outside another part's courtyard (a shared via's own end left out) and the clearance plus the width from another net's
stub, pads keep from every via site a via of another net may stand on, a courtyard round no such site. Objective: least
move, then least stub length (supply weighted), then parts of one orientation in one row aligned. The stubs are then
drawn from the final coordinates (`stub_path`: one straight or 45 degree piece from a point inside the pad where there is
one, else straight + 45 from its centre) and everything is judged exactly (`exact`).

Feedback (`hooks`, model.Lp.solve's lazy rows): an LP with no solution is solved again with slack on every row; the
parts with slack name a set that is then made a valid one (grown through its neighbours until it has no solution by
itself, then cut down while it still has none) and becomes one row "not all of these together"; an exact clash is a row
for its two parts (or for one part alone). At most [caps] rounds_max rounds per solve; what is left is taken out (the
lightest first). `realise` applies a settled geometry to the records the main model and the product read.
"""
import collections, math, re

from Tools.KiCadDesignTools.planning.fanout import data

EPS = 1e-9
REACH_SUPPLY = 0.8      # mm, default [caps] reach_supply: the official boards' supply stubs (pad edge to via edge) up to 0.8
REACH_GROUND = 1.3      # mm, default [caps] reach_ground: their ground stubs up to 1.3 (tmp/l6gnd)
CANDS_MAX = 60          # default [caps] cands_max: candidates kept per part (round-robin over its supply sites)
GROUNDS_MAX = 6         # default [caps] grounds_max: ground sites kept per supply site (the cheapest)
PER_PART = 60           # issue 252, default [caps] per_part: with prune_by = "combo" a type keeps this many per part it has
ROUNDS_MAX = 8          # default [caps] rounds_max: feedback rounds per solve
WEIGHTS = {"supply": 2.0, "ground": 1.0, "diag": 1.5, "diag_off": 6.0}   # [caps] weights: per mm of pad-to-via distance ([cost] cap_stub
                                                        # units) and, diag, [cost] units per part at 45 degrees
MOVE_W, STUB_W, ALIGN_W = 1.0, 1e-3, 1e-5               # step 2's objective: move, then stub length, then alignment
SIZE_STUB = {"0201": 1.0, "0402": 2.0, "0603": 4.0}    # round 3, [caps] order = "size": the supply reach's weight per package
EXACT_KINDS = ("over a frozen track", "courtyards", "pads", "stub through", "stubs of two nets", "stubs into one via", "site-to-site", "nearer site",
               "nearer its other pad", "beyond its reach", "shorter")     # the exact check's findings, for the counts
CRT_MARGIN = 5e-4       # mm, two courtyards at least CRT_MIN and this apart in step 2 (the board check reads them after
                        # rounding to 0.1 um and KiCad's nm: 0.0010 found where step 2 had 0.0011, issue 232 r1)
MARGIN = 1e-4           # mm, every separation row of step 2 keeps this much more than its rule (rounding to 0.1 um)


# ---------------------------------------------------------------------------------------------------- small geometry
def box_reach(box, p, via_r):
    """The distance from a pad (Box) to a via's copper at p: pad edge to via edge, 0 when they overlap."""
    return max(0.0, box.dist(p) - via_r)


def stub_path(box, via, via_r, overlap, in_margin, min_piece):
    """The connection of a pad (Box) to its via at `via`: ("in", None) the via's centre in the pad; ("touch", None) the
    via's copper over a straight part of the pad's edge by `overlap`; else ("stub", path): one straight or 45 degree
    piece from the point inside the pad nearest its centre from which the via lies in one of the 8 directions, else from
    the pad's centre straight then 45 (or 45 then straight; the order whose pieces are all at least min_piece, else the
    one whose shortest is longest). Points rounded to 0.1 um, a 45 degree piece exactly 45 degrees."""
    if box.inside(via, -in_margin):
        return "in", None
    if box.dist(via) <= via_r - overlap + EPS and box.touch_ok(via):
        return "touch", None
    best = None
    c = box.c
    for d in ((1, 0), (0, 1), (1, 1), (1, -1)):
        n = math.hypot(*d)
        u = (d[0] / n, d[1] / n)
        # the line through the via along u: points via + t u; the part inside the pad (shrunk by 1 um)
        lo, hi = -1e9, 1e9
        ok = True
        for ax, h in ((box.u, box.hu), (box.v, box.hv)):
            h = h - 0.001
            a0 = (via[0] - c[0]) * ax[0] + (via[1] - c[1]) * ax[1]
            du = u[0] * ax[0] + u[1] * ax[1]
            if abs(du) < 1e-12:
                if abs(a0) > h:
                    ok = False
                    break
                continue
            t1, t2 = (-h - a0) / du, (h - a0) / du
            lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
        if not ok or lo > hi:
            continue
        t0 = (c[0] - via[0]) * u[0] + (c[1] - via[1]) * u[1]    # the point of the line nearest the centre, clipped
        t = min(max(t0, lo), hi)
        p = (via[0] + t * u[0], via[1] + t * u[1])
        dc = math.hypot(p[0] - c[0], p[1] - c[1])
        if best is None or dc < best[0] - 1e-9:
            best = (dc, p, d)
    straight = None
    if best is not None:
        _, p, d = best
        if d[0] and d[1]:                                    # exactly 45 degrees on the 0.1 um grid
            q = round(abs(p[0] - via[0]), 4)
            p = (round(via[0] + math.copysign(q, p[0] - via[0]), 4), round(via[1] + math.copysign(q, p[1] - via[1]), 4))
        elif d[0]:
            p = (round(p[0], 4), round(via[1], 4))
        else:
            p = (round(via[0], 4), round(p[1], 4))
        v = (round(via[0], 4), round(via[1], 4))
        straight = [p, v]
        if math.hypot(p[0] - v[0], p[1] - v[1]) >= min_piece - 1e-9:
            return "stub", straight
    v = (round(via[0], 4), round(via[1], 4))
    short = lambda path: min(math.hypot(q[0] - p_[0], q[1] - p_[1]) for p_, q in zip(path, path[1:]))

    def bent(a):
        """straight then 45, and 45 then straight, from a"""
        dx, dy = v[0] - a[0], v[1] - a[1]
        m = round(min(abs(dx), abs(dy)), 4)
        sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        if abs(dx) > abs(dy):
            first = (round(a[0] + sx * (abs(dx) - m), 4), a[1])
        else:
            first = (a[0], round(a[1] + sy * (abs(dy) - m), 4))
        second = (round(a[0] + sx * m, 4), round(a[1] + sy * m, 4))
        return [o for o in ([a, first, v], [a, second, v]) if all(math.hypot(q[0] - p_[0], q[1] - p_[1]) > 1e-6 for p_, q in zip(o, o[1:]))]
    # from the centre first; where a piece comes out shorter than min_piece, from other points inside the pad (a 7 x 7
    # raster, 1 um inside its edge), the one nearest the centre whose pieces are all long enough
    best_ = None
    for i in range(7):
        for j in range(7):
            fu, fv = (i - 3) / 3.0, (j - 3) / 3.0
            lu, lv = fu * (box.hu - 0.001), fv * (box.hv - 0.001)
            a = (round(c[0] + lu * box.u[0] + lv * box.v[0], 4), round(c[1] + lu * box.u[1] + lv * box.v[1], 4))
            for o in bent(a):
                key = (short(o) < min_piece - 1e-9, round(math.hypot(lu, lv), 6), -short(o))
                if best_ is None or key < best_[0]:
                    best_ = (key, o)
    if best_ is None:
        return "stub", straight or [(round(c[0], 4), round(c[1], 4)), v]
    if straight is not None and best_[0][0]:
        return "stub", straight                              # nothing better: the straight piece (narrowed later)
    return "stub", best_[1]


def outside_len(path, box):
    """The length of a stub outside its pad."""
    if not path:
        return 0.0
    tot = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))
    return max(0.0, tot - sum(box.inside_len(a, b) for a, b in zip(path, path[1:])))


def cut_path(path, end, cut):
    """The stub's points with its last `cut` before `end` (its via) left out (None when nothing is left)."""
    if not path or len(path) < 2:
        return None
    out = [tuple(path[0])]
    for a, b in zip(path, path[1:]):
        da, db = math.hypot(a[0] - end[0], a[1] - end[1]), math.hypot(b[0] - end[0], b[1] - end[1])
        if da <= cut + EPS:
            break
        if db < cut:
            t = (da - cut) / max(da - db, EPS)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            break
        out.append(tuple(b))
    return out if len(out) > 1 else None


# ---------------------------------------------------------------------------------------------------- step 1
def options(P):
    """The [caps] values of issue 232 with their defaults: reach_supply, reach_ground, nudge (None: half the grid's step),
    cands_max, grounds_max, rounds_max, weights."""
    cp = P.caps
    w = dict(WEIGHTS, **(cp.get("weights") or {}))
    more = {"prune_by": cp["prune_by"], "per_part": cp.get("per_part") or PER_PART} if cp.get("prune_by") else {}   # issue 252
    return {**more, "reach_supply": cp.get("reach_supply") if cp.get("reach_supply") is not None else REACH_SUPPLY,
            "reach_ground": cp.get("reach_ground") if cp.get("reach_ground") is not None else REACH_GROUND,
            "nudge": cp.get("nudge"), "cands_max": cp.get("cands_max") or CANDS_MAX,
            "grounds_max": cp.get("grounds_max") or GROUNDS_MAX, "rounds_max": cp.get("rounds_max") or ROUNDS_MAX, "weights": w,
            "diagonal_sites": cp.get("diagonal_sites") is not False, "_pareto": cp.get("_pareto", 2),
            # issue 259: the round-2 ways went (round 3 always: the ground sites per 45 degree sector, 45 degrees wherever
            # both pads reach); the two fields stay constant in the product's capacitors.two_step.options
            "ground_sectors": True, "diag_any": True}


def _vreach(cx, cy, box0, s, via_r):
    """numpy: the pad box0 (at the footprint's origin 0) moved to the origins (cx, cy) arrays: its box distance to the
    point s (raw, without via_r) and whether s is inside (by in_margin later)."""
    import numpy as np
    dx = s[0] - (cx + box0.c[0])
    dy = s[1] - (cy + box0.c[1])
    lu = dx * box0.u[0] + dy * box0.u[1]
    lv = dx * box0.v[0] + dy * box0.v[1]
    eu = np.maximum(np.abs(lu) - box0.hu, 0.0)
    ev = np.maximum(np.abs(lv) - box0.hv, 0.0)
    return np.hypot(eu, ev), lu, lv


def enumerate_type(ctx):
    """Step 1 for one type. ctx: dict with B, G (the quarter-pitch Grid), via_r, keep, shapes {theta: (rp0, gp0,
    court0)}, diag (the turns at 45 degrees), rail_sites [site] (no pad block), blk (the rail's pad block or None),
    gsites {site}, site_xy, sites_near, R_s, R_g, in_pad, opts, cost(rp, gp, ds, dg, diag) -> float, in_margin.
    -> (ordered [(cost, theta, org, S, S2, ds, dg)] in the round-robin order), stats {raw, pareto, grounds}."""
    import numpy as np
    B, G, via_r, keep = ctx["B"], ctx["G"], ctx["via_r"], ctx["keep"]
    site_xy, gsites = ctx["site_xy"], ctx["gsites"]
    R_s, R_g = ctx["R_s"], ctx["R_g"]
    c = G.c
    raw = 0
    picked = []                                              # (S, S2, theta, ox, oy, ds, dg)
    gnd_list = sorted(gsites)
    gxy = {g: site_xy[g] for g in gnd_list if g in site_xy}

    def pick(S, S2, theta, ox, oy, ds, dg, tie1, tie2):
        """at most two of these (numpy arrays of the valid origins): (ds, dg, tie) first and (dg, ds, tie) first"""
        out = set()
        for keys in ((tie1, dg, ds), (tie2, ds, dg)):        # np.lexsort sorts by the last key first
            i = int(np.lexsort(keys)[0])
            out.add(i)
        k_more = ctx["opts"].get("_pareto", 2) - 2           # (trials only: more points of the front, evenly spread)
        if k_more > 0 and len(ds) > 2:
            o = np.lexsort((tie1, dg, ds))
            front, best_g = [], np.inf
            for i in o:
                if dg[i] < best_g - 1e-9:
                    front.append(int(i))
                    best_g = dg[i]
            for q in range(1, k_more + 1):
                if len(front) > 2:
                    out.add(front[int(round(q * (len(front) - 1) / (k_more + 1)))])
        for i in sorted(out):
            picked.append((S, S2, theta, round(float(ox[i]), 4), round(float(oy[i]), 4), float(ds[i]), float(dg[i])))

    for theta in sorted(ctx["shapes"]):
        rp0, gp0, _ = ctx["shapes"][theta]
        span = lambda b, R: max(abs(b.u[0]) * b.hu + abs(b.v[0]) * b.hv, abs(b.u[1]) * b.hu + abs(b.v[1]) * b.hv) + R + via_r
        ext = span(rp0, R_s)
        n = int(math.ceil(ext / c)) + 1
        off = np.arange(-n, n + 1)
        OX, OY = np.meshgrid(off, off)
        OX, OY = OX.ravel(), OY.ravel()
        gext = math.hypot(gp0.c[0] - rp0.c[0], gp0.c[1] - rp0.c[1]) + ext + span(gp0, R_g) + c
        for S in ctx["rail_sites"]:
            s = site_xy[S]
            i0 = round((s[0] - rp0.c[0] - G.x0) / c)
            j0 = round((s[1] - rp0.c[1] - G.y0) / c)
            ox = G.x0 + (i0 + OX) * c
            oy = G.y0 + (j0 + OY) * c
            dr, lu, lv = _vreach(ox, oy, rp0, s, via_r)
            ds = np.maximum(dr - via_r, 0.0)
            ok = ds <= R_s + 1e-9
            if ctx.get("R_min") is not None:                 # issue 252: [caps] large, only beyond the normal reach
                ok &= ds > ctx["R_min"] + 1e-9
            # the supply via's centre in its pad only with [caps] in_pad and where its copper fits in the pad (as
            # in_pad has it); else the via touches the pad's edge or stands off on a stub
            inside = (np.abs(lu) <= rp0.hu - ctx["in_margin"]) & (np.abs(lv) <= rp0.hv - ctx["in_margin"])
            if not ctx["in_pad"] or via_r > min(rp0.hu, rp0.hv) + 1e-9:
                ok &= ~inside
            dgs, _, _ = _vreach(ox, oy, gp0, s, via_r)       # its own via clear of the other pad
            ok &= dgs >= keep - 1e-9
            if not ok.any():
                continue
            ox, oy, ds, dr = ox[ok], oy[ok], ds[ok], dr[ok]
            cen_s = dr                                       # tie: the pad centred on its via
            for S2 in ctx["sites_near"](s[0] - gext, s[1] - gext, s[0] + gext, s[1] + gext):
                if S2 not in gxy or S2 == S:
                    continue
                g = gxy[S2]
                dgr, glu, glv = _vreach(ox, oy, gp0, g, via_r)
                dg = np.maximum(dgr - via_r, 0.0)
                okg = dg <= R_g + 1e-9
                if not ctx["in_pad"]:                        # the ground via's centre in its pad: the official boards' sense
                    okg &= ~((np.abs(glu) <= gp0.hu - ctx["in_margin"]) & (np.abs(glv) <= gp0.hv - ctx["in_margin"]))
                drg, _, _ = _vreach(ox, oy, rp0, g, via_r)   # the ground via clear of the supply pad
                okg &= drg >= keep - 1e-9
                m = int(okg.sum())
                if not m:
                    continue
                raw += m
                cen = np.hypot(ox + rp0.c[0] - s[0], oy + rp0.c[1] - s[1]) + np.hypot(ox + gp0.c[0] - g[0], oy + gp0.c[1] - g[1])
                pick(S, S2, theta, ox[okg], oy[okg], ds[okg], dg[okg], cen[okg] - 1e-3 * ctx["cover"](S, theta, ox[okg], oy[okg]),
                     cen[okg])
    blk = ctx.get("blk")
    if blk is not None:                                      # issue 196 part 2: the supply pad on its pad block
        reg, mg = blk["region"], blk["margin"]
        x0, y0, x1, y1 = reg.box
        for theta in sorted(ctx["shapes"]):
            rp0, gp0, _ = ctx["shapes"][theta]
            if theta % 90:
                continue
            i0, i1 = int(math.floor((x0 - rp0.c[0] - G.x0) / c)), int(math.ceil((x1 - rp0.c[0] - G.x0) / c))
            j0, j1 = int(math.floor((y0 - rp0.c[1] - G.y0) / c)), int(math.ceil((y1 - rp0.c[1] - G.y0) / c))
            org = []
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    o = (G.x0 + i * c, G.y0 + j * c)
                    if all(reg.contains(q, mg) for q in rp0.moved(o).corners()):
                        org.append(o)
            if not org:
                continue
            ox = np.array([o[0] for o in org])
            oy = np.array([o[1] for o in org])
            gext = math.hypot(gp0.c[0], gp0.c[1]) + max(gp0.hu, gp0.hv) + R_g + via_r + c
            for S2 in ctx["sites_near"](x0 - gext, y0 - gext, x1 + gext, y1 + gext):
                if S2 not in gxy:
                    continue
                g = gxy[S2]
                dgr, _, _ = _vreach(ox, oy, gp0, g, via_r)
                dg = np.maximum(dgr - via_r, 0.0)
                drg, _, _ = _vreach(ox, oy, rp0, g, via_r)
                okg = (dg <= R_g + 1e-9) & (drg >= keep - 1e-9)
                m = int(okg.sum())
                if not m:
                    continue
                raw += m
                zero = np.zeros(m)
                cen = np.hypot(ox[okg] + gp0.c[0] - g[0], oy[okg] + gp0.c[1] - g[1])
                pick(BLK, S2, theta, ox[okg], oy[okg], zero, dg[okg], cen, cen)
    # the cost of each picked one; (2) per supply site the grounds_max cheapest ground sites; (3) round-robin
    rows = []
    for S, S2, theta, x, y, ds, dg in picked:
        rows.append((ctx["cost"](theta, (x, y), ds, dg, S, S2), theta, (x, y), S, S2, ds, dg))
    if ctx["opts"].get("prune_by") == "combo":               # issue 252: every combination first, then by cost
        out, st, ctx["_combo"] = combo_order(rows, raw)
        return out, st
    by_s = collections.defaultdict(list)
    for r in rows:
        by_s[r[3]].append(r)
    gm = ctx["opts"]["grounds_max"]
    kept = {}
    for S, rs in by_s.items():
        best = {}
        for r in rs:
            best[r[4]] = min(best.get(r[4], 1e18), r[0])
        order_g = sorted(best, key=lambda g: (best[g], g))
        keep_g = set()
        if S in site_xy:                                     # issue 232 round 3: per direction sector (8)
            s = site_xy[S]                                   # round the supply site its cheapest ground site first
            seen = set()
            for g in order_g:
                q = site_xy[g]
                sec = int(round(math.degrees(math.atan2(q[1] - s[1], q[0] - s[0])) / 45.0)) % 8
                if sec not in seen:
                    seen.add(sec)
                    keep_g.add(g)
        for g in order_g:                                    # then by cost up to grounds_max
            if len(keep_g) >= gm:
                break
            keep_g.add(g)
        kept[S] = sorted((r for r in rs if r[4] in keep_g), key=lambda r: (r[0], r[5] + r[6], r[1], r[2]))
    order = sorted(kept, key=lambda S: (kept[S][0][0], str(S)))
    out = []
    i = 0
    while True:
        got = False
        for S in order:
            if i < len(kept[S]):
                out.append(kept[S][i])
                got = True
        if not got:
            break
        i += 1
    return out, {"raw": raw, "pareto": len(rows), "grounds": len(out)}


def combo_order(rows, raw):
    """Issue 252, [caps] prune_by = "combo" (the same rule for every type): the picked rows (cost, theta, org, S, S2, ds,
    dg) ordered so that every (supply site, ground site, orientation) has its cheapest row before any combination has a
    second one: the representatives first, round-robin over the (supply site, orientation) pairs (each pair's own by
    cost, the pairs by their cheapest), then every other row by cost. No ground site is left out here (no grounds_max,
    no sectors); the caller cuts at [caps] per_part times the type's parts, the representatives first (a representative
    its judge refuses gives way to its combination's next row there: `by_combo`).
    -> (ordered rows, stats {raw, pareto, grounds, combos}, by_combo {(S, S2, theta): its rows by cost})."""
    key = lambda r: (r[0], r[5] + r[6], r[1], r[2], str(r[3]), str(r[4]))
    by_c = collections.defaultdict(list)
    for r in rows:
        by_c[r[3], r[4], r[1]].append(r)
    reps, rest = [], []
    for c in by_c:
        rs = by_c[c] = sorted(by_c[c], key=key)
        reps.append(rs[0])
        rest += rs[1:]
    by_st = collections.defaultdict(list)
    for r in reps:
        by_st[r[3], r[1]].append(r)
    for k in by_st:
        by_st[k].sort(key=key)
    order = sorted(by_st, key=lambda k: (key(by_st[k][0]), str(k)))
    out, i = [], 0
    while True:
        got = False
        for k in order:
            if i < len(by_st[k]):
                out.append(by_st[k][i])
                got = True
        if not got:
            break
        i += 1
    out += sorted(rest, key=key)
    return out, {"raw": raw, "pareto": len(rows), "grounds": len(rows), "combos": len(reps)}, dict(by_c)


BLK = (-99, -99)        # caps.BLK: the "rail site" of a part whose supply pad stands on its pad block


def cells_of(G, crt_box, paths, nudge, cut, half=0.002, extra=()):
    """Step 1's squares of a candidate: those its courtyard (keep-out box) shrunk by nudge meets, those each box of
    `extra` (round 3: its pads grown by part_gap / 2) shrunk by nudge meets, and each stub's corridor (its copper, half
    width `half`, outside the last `cut` before its via): [(path, via)] -> sorted list, None when it leaves the grid."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    out = set()
    for bx in [crt_box] + list(extra):
        b = caps.Box(bx.c, bx.u, bx.v, max(bx.hu - nudge, 0.01), max(bx.hv - nudge, 0.01))
        cells = G.poly_cells(b.corners(), b)
        if cells is None:
            return None
        out |= set(cells)
    for path, via in paths:
        pts = cut_path(path, via, cut)
        if not pts:
            continue
        for a, q in zip(pts, pts[1:]):
            sc = G.seg_cells(a, q, half)
            if sc is None:
                return None
            out |= set(sc)
    return sorted(out)


# ---------------------------------------------------------------------------------------------------- step 2
class Part:
    """One chosen candidate in step 2: its grid geometry and what moves with it."""
    __slots__ = ("k", "rec", "boxes", "crt", "env", "vias", "nets", "paths", "width", "stay")


def _part(C, k):
    from Tools.KiCadDesignTools.planning.fanout import caps
    r = C.cands[k].get("_grid") or C.cands[k]
    p = Part()
    p.k, p.rec, p.stay = k, r, False
    p.boxes = r["boxes"]
    p.crt = r["crt_box"]
    p.env = r.get("court_box") or caps._envelope(r["boxes"]["rail"], r["boxes"]["gnd"])
    p.width = r["width"]
    p.nets = {"rail": r["rail"]["net"], "gnd": r["gnd"]["net"]}
    p.vias = {role: (tuple(C.site_xy[tuple(r[role]["site"])]) if r[role]["site"] is not None and tuple(r[role]["site"]) in C.site_xy
                     else None) for role in ("rail", "gnd")}
    p.paths = {role: [tuple(q) for q in r[role]["path"]] if r[role]["path"] else None for role in ("rail", "gnd")}
    return p


def _dirs(*boxes, diag=True):
    """Unit directions: the axes of the boxes (both signs) and, with diag, their diagonals."""
    out = []
    for b in boxes:
        for a in (b.u, b.v):
            out += [a, (-a[0], -a[1])]
            if diag:
                for s in (1, -1):
                    d = (a[0] + s * (-a[1]), a[1] + s * a[0])
                    n = math.hypot(*d)
                    out += [(d[0] / n, d[1] / n), (-d[0] / n, -d[1] / n)]
    uniq = []
    for d in out:
        if not any(abs(d[0] - e[0]) < 1e-9 and abs(d[1] - e[1]) < 1e-9 for e in uniq):
            uniq.append(d)
    return uniq


def _apart_rows(A, B_, dirs, need):
    """Rows keeping two point sets apart along the direction that separates them best at d = 0. A, B_: [(point,
    mover)] (mover a part index or None). -> (sep0 along it, [(terms {mover: (cx, cy)}, lo)]): sum of terms . d >= lo."""
    best = None
    for n in dirs:
        s = min(n[0] * b[0] + n[1] * b[1] for b, _ in B_) - max(n[0] * a[0] + n[1] * a[1] for a, _ in A)
        if best is None or s > best[0] + 1e-12:
            best = (s, n)
    s0, n = best
    rows = []
    for a, ma in A:
        for b, mb in B_:
            gap = (n[0] * b[0] + n[1] * b[1]) - (n[0] * a[0] + n[1] * a[1])
            terms = collections.defaultdict(lambda: [0.0, 0.0])
            if mb is not None:
                terms[mb][0] += n[0]
                terms[mb][1] += n[1]
            if ma is not None:
                terms[ma][0] -= n[0]
                terms[ma][1] -= n[1]
            terms = {m: tuple(v) for m, v in terms.items() if abs(v[0]) > 1e-12 or abs(v[1]) > 1e-12}
            rows.append((terms, need - gap))
    return s0, rows


def _near_dir(A, B_):
    """The direction from the convex set A to B_ (point, segment or box corners in ring order) along their nearest points: [n]
    ([] when they meet)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    best = None
    for X, Y, s in ((A, B_, 1.0), (B_, A, -1.0)):
        es = list(zip(Y, Y[1:] + Y[:1])) if len(Y) > 2 else [(Y[0], Y[-1])]
        for p in X:
            for a, b in es:
                L2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
                t = 0.0 if L2 < EPS else max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / L2))
                d = (s * (a[0] + t * (b[0] - a[0]) - p[0]), s * (a[1] + t * (b[1] - a[1]) - p[1]))
                h = math.hypot(*d)
                if best is None or h < best[0]:
                    best = (h, d)
    return [(best[1][0] / best[0], best[1][1] / best[0])] if best[0] > 1e-6 else []


def _piece_rows(A, B_, dirs, need):
    """_apart_rows piece by piece: A and B_ stubs (points along the path) or single points; a bent stub's pieces each have
    their own direction (one line cannot separate the inside of a bend)."""
    cut = lambda Q: [Q[i:i + 2] for i in range(len(Q) - 1)] if len(Q) > 1 else [Q]
    rows = []
    for a in cut(A):
        for b in cut(B_):
            rows += _apart_rows(a, b, dirs + _near_dir([q for q, _ in a], [q for q, _ in b]), need)[1]
    return 0.0, rows


def _piece_box(A, box, dirs, need):
    """A stub's pieces against a box (its corner points)."""
    rows = []
    for i in range(len(A) - 1):
        a = A[i:i + 2]
        rows += _apart_rows(a, box, dirs + _near_dir([q for q, _ in a], [q for q, _ in box]), need)[1]
    return 0.0, rows


def _box_pts(b, m):
    return [(q, m) for q in b.corners()]


def _reach_rows(box, via, R, m):
    """A pad within R of its via's centre (box distance), octagonal norm: |lu| <= hu + R, |lv| <= hv + R, |lu| + |lv| <=
    hu + hv + sqrt(2) R, with l the via in the pad's frame (moving with part m: l = l0 - d . axis). -> rows as
    _apart_rows ((terms, lo): terms . d >= lo)."""
    l0u = (via[0] - box.c[0]) * box.u[0] + (via[1] - box.c[1]) * box.u[1]
    l0v = (via[0] - box.c[0]) * box.v[0] + (via[1] - box.c[1]) * box.v[1]
    rows = []
    # s * (l0u - d.u) <= hu + R  ->  s * d.u >= s * l0u - hu - R
    for s in (1, -1):
        rows.append(({m: (s * box.u[0], s * box.u[1])}, s * l0u - box.hu - R))
        rows.append(({m: (s * box.v[0], s * box.v[1])}, s * l0v - box.hv - R))
    for su in (1, -1):
        for sv in (1, -1):
            cx = su * box.u[0] + sv * box.v[0]
            cy = su * box.u[1] + sv * box.v[1]
            rows.append(({m: (cx, cy)}, su * l0u + sv * l0v - box.hu - box.hv - math.sqrt(2.0) * R))
    return rows


def _site_near(C, p, r):
    """The via sites within r of p (C.site_xy, a bucket index built once)."""
    idx = getattr(C, "_sidx", None)
    if idx is None:
        idx = collections.defaultdict(list)
        for s, (x, y) in C.site_xy.items():
            idx[int(math.floor(x)), int(math.floor(y))].append(s)
        C._sidx = idx
    out = []
    for i in range(int(math.floor(p[0] - r)), int(math.floor(p[0] + r)) + 1):
        for j in range(int(math.floor(p[1] - r)), int(math.floor(p[1] + r)) + 1):
            for s in idx.get((i, j), ()):
                q = C.site_xy[s]
                if math.hypot(q[0] - p[0], q[1] - p[1]) <= r:
                    out.append(s)
    return out


def _open_to(C, p, q, nets, vias):
    """Site q may hold (vias given: holds) a via of a net not in `nets` as part p sees it (its grid forbid)."""
    if vias is not None:
        return q in vias and vias[q] not in nets
    al = p.rec["forbid"].get(q)
    return al is None or bool(set(al) - set(nets))


def _model(C, parts, nudge, opts, vias=None):
    """The rows of step 2 for parts (list of Part, index = mover); vias {site: net}: the vias of the placing model's
    solution the pads, stubs and bodies keep clear of (None: every site the grid forbid leaves open to another net).
    -> rows [(terms, lo, kind, members)], the neighbour graph {i: set}."""
    R_s, R_g = opts["reach_supply"], opts["reach_ground"]
    via_r, clr, keep = C.via_r, C.clr, C.keep
    g = C.part_gap
    cut = via_r + clr
    rows = []
    nb = collections.defaultdict(set)
    for i, p in enumerate(parts):                            # one part: reach, the via sites of other nets
        for role, R in (("rail", p.rec.get("reach_max", R_s)), ("gnd", R_g)):     # (issue 252: a large part's own)
            v = p.vias[role]
            if v is None:
                continue
            for t, lo in _reach_rows(p.boxes[role], v, R + via_r, i):
                rows.append((t, lo, "reach", (i,)))
        fb = p.rec["forbid"]
        allnets = {p.nets["rail"], p.nets["gnd"]}
        for role in ("rail", "gnd"):
            box, net = p.boxes[role], p.nets[role]
            reach = max(box.hu, box.hv) * 1.5 + keep + 2 * nudge + 0.05
            for q in _site_near(C, box.c, reach):
                if not _open_to(C, p, q, {net}, vias):
                    continue
                xy = C.site_xy[q]
                if box.dist(xy) > keep + 2 * nudge + 0.05:
                    continue
                s0, rr = _apart_rows(_box_pts(box, i), [(xy, None)], _dirs(box) + _near_dir(box.corners(), [xy]), keep + MARGIN)
                rows += [(t, lo, "site", (i,)) for t, lo in rr]
        for role in ("rail", "gnd"):                         # a stub the keep and its half width from another net's
            pth = p.paths[role]                              # via of the solution (vias given; else realise closes them)
            if not pth or vias is None:
                continue
            mv = [(q, None if k == len(pth) - 1 else i) for k, q in enumerate(pth)]
            xs, ys = [q[0] for q in pth], [q[1] for q in pth]
            c_ = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
            for q in _site_near(C, c_, _plen(pth) + keep + p.width + 2 * nudge):
                if not _open_to(C, p, q, {p.nets[role]}, vias):
                    continue
                xy = C.site_xy[q]
                if min(_seg_pt(xy, pth[u], pth[u + 1]) for u in range(len(pth) - 1)) > keep + p.width / 2 + 2 * nudge + 0.05:
                    continue
                s0, rr = _piece_rows(mv, [(xy, None)], _seg_normals(pth) + _dirs(p.boxes[role]), keep + p.width / 2 + MARGIN)
                rows += [(t, lo, "site", (i,)) for t, lo in rr]
        cb = p.env                                           # the body (caps: court, the pads' envelope) round no site
        for q in _site_near(C, cb.c, max(cb.hu, cb.hv) * 1.5 + 2 * nudge):     # a via of a third net may stand on
            if not _open_to(C, p, q, allnets, vias):
                continue
            xy = C.site_xy[q]
            if cb.dist(xy) > 2 * nudge + 0.02:
                continue
            s0, rr = _apart_rows(_box_pts(cb, i), [(xy, None)], _dirs(cb, diag=False), MARGIN)
            rows += [(t, lo, "site", (i,)) for t, lo in rr]
        strips = getattr(C, "frozen_strips", None) or ()     # issue 299: clear of the strips the frozen tracks take, as
        track_keep, body_keep = C._edge_ctx[2:] if strips else (0.0, 0.0)      # caps._edges judges them (the grid place is:
        for _e, a, b in strips:
            if cb.seg_dist(a, b) > track_keep + body_keep + 4 * nudge + _plen(p.paths["rail"] or ()) + _plen(p.paths["gnd"] or ()):
                continue                                     # frozen_hit)
            line, side = [(a, None), (b, None)], _seg_normals([a, b])
            for pts, box, need in [(_box_pts(p.boxes[r_], i), p.boxes[r_], track_keep) for r_ in ("rail", "gnd")] + \
                    [(_box_pts(cb, i), cb, body_keep)]:
                if box.seg_dist(a, b) <= need + 2 * nudge + 0.05:
                    rows += [(t, lo, "frozen", (i,)) for t, lo in _apart_rows(pts, line, _dirs(box) + side + _near_dir([q for q, _ in pts], [a, b]), need + MARGIN)[1]]
            for r_ in ("rail", "gnd"):
                pth = p.paths[r_]
                if pth and min(_seg_seg(u, w, a, b) for u, w in zip(pth, pth[1:])) <= track_keep + p.width / 2 + 2 * nudge + 0.05:
                    mv = [(q, None if k == len(pth) - 1 else i) for k, q in enumerate(pth)]
                    rows += [(t, lo, "frozen", (i,)) for t, lo in
                             _piece_rows(mv, line, _seg_normals(pth) + side, track_keep + p.width / 2 + MARGIN)[1]]
    reach_pp = 2 * nudge + max(g, CRT_MIN()) + 0.5
    for i, a in enumerate(parts):
        for j in range(i + 1, len(parts)):
            b = parts[j]
            if abs(a.crt.c[0] - b.crt.c[0]) > 4.0 or abs(a.crt.c[1] - b.crt.c[1]) > 4.0:
                continue
            close = a.crt.dist(b.crt.c) < max(b.crt.hu, b.crt.hv) * 1.5 + reach_pp or \
                b.crt.dist(a.crt.c) < max(a.crt.hu, a.crt.hv) * 1.5 + reach_pp
            stubby = False
            for x, y in ((a, b), (b, a)):
                for role in ("rail", "gnd"):
                    pth = x.paths[role]
                    if pth and min(y.crt.seg_dist(pth[q], pth[q + 1]) for q in range(len(pth) - 1)) < 2 * nudge + x.width + 0.3:
                        stubby = True
            if not close and not stubby:
                continue
            nb[i].add(j)
            nb[j].add(i)
            # courtyards: along their face axes (box_sep's), CRT_MIN apart
            s0, rr = _apart_rows(_box_pts(a.crt, i), _box_pts(b.crt, j), _dirs(a.crt, b.crt, diag=False), CRT_MIN() + C.crt_margin)
            rows += [(t, lo, "court", (i, j)) for t, lo in rr]
            for ra in ("rail", "gnd"):                       # pads part_gap apart (two on one shared via: not)
                for rb in ("rail", "gnd"):
                    if a.nets[ra] == b.nets[rb] and a.vias[ra] is not None and a.vias[ra] == b.vias[rb]:
                        continue
                    pa, pb = a.boxes[ra], b.boxes[rb]
                    if pa.dist(pb.c) > g + 2 * nudge + max(pb.hu, pb.hv) * 1.5 + 0.1:
                        continue
                    s0, rr = _apart_rows(_box_pts(pa, i), _box_pts(pb, j), _dirs(pa, pb) + _near_dir(pa.corners(), pb.corners()), g + MARGIN)
                    rows += [(t, lo, "pad", (i, j)) for t, lo in rr]
            for (x, xi), (y, yi) in (((a, i), (b, j)), ((b, j), (a, i))):     # a stub outside the other's courtyard
                for role in ("rail", "gnd"):
                    pth = x.paths[role]
                    if not pth:
                        continue
                    v = x.vias[role]
                    shared = any(y.vias[r2] == v and y.nets[r2] == x.nets[role] for r2 in ("rail", "gnd"))
                    pts = cut_path(pth, v, cut) if shared else pth
                    if not pts:
                        continue
                    if min(y.crt.seg_dist(pts[q], pts[q + 1]) for q in range(len(pts) - 1)) > 2 * nudge + x.width + 0.2:
                        continue
                    # the via end (or the cut point near it) stays; the rest moves with its part
                    mv = [(q, None if k == len(pts) - 1 else xi) for k, q in enumerate(pts)]
                    s0, rr = _piece_box(mv, _box_pts(y.crt, yi), _dirs(y.crt) + _seg_normals(pts), x.width / 2 + MARGIN)
                    rows += [(t, lo, "stub", (xi, yi)) for t, lo in rr]
            for ra in ("rail", "gnd"):                       # stubs of two nets: the clearance plus the widths
                for rb in ("rail", "gnd"):
                    p1, p2 = a.paths[ra], b.paths[rb]
                    if not p1 or not p2 or a.nets[ra] == b.nets[rb]:
                        continue
                    if min(_seg_seg(p1[u], p1[u + 1], p2[w], p2[w + 1]) for u in range(len(p1) - 1)
                           for w in range(len(p2) - 1)) > 2 * nudge + clr + a.width + b.width:
                        continue
                    mv1 = [(q, None if k == len(p1) - 1 else i) for k, q in enumerate(p1)]
                    mv2 = [(q, None if k == len(p2) - 1 else j) for k, q in enumerate(p2)]
                    s0, rr = _piece_rows(mv1, mv2, _seg_normals(p1) + _seg_normals(p2) + _dirs(a.crt),
                                         clr + (a.width + b.width) / 2 + MARGIN)
                    rows += [(t, lo, "stubs", (i, j)) for t, lo in rr]
    return rows, nb


def CRT_MIN():
    from Tools.KiCadDesignTools.planning.fanout import caps
    return caps.CRT_MIN


def _seg_normals(path):
    out = []
    for a, b in zip(path, path[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L > EPS:
            n = (-(b[1] - a[1]) / L, (b[0] - a[0]) / L)
            out += [n, (-n[0], -n[1])]
    return out


def _seg_pt(p, a, b):
    from Tools.KiCadDesignTools.planning.fanout import caps
    return caps.seg_pt(p, a, b)


def _seg_seg(a, b, c, d):
    from Tools.KiCadDesignTools.planning.fanout import caps
    return caps.seg_seg(a, b, c, d)


def _solve(parts, rows, members, nudge, elastic=False, align=()):
    """The LP of step 2 for the parts `members` (indices) with the rows that only involve them. -> (status, {i: (dx,
    dy)}, {row index: slack}) (status 0: solved)."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    mem = sorted(members)
    col = {i: n for n, i in enumerate(mem)}
    nv = 4 * len(mem)                                        # dx, dy, |dx|, |dy| per part
    use = [r for r in range(len(rows)) if all(m in col for m in rows[r][3])]
    ns = len(use) if elastic else 0
    na = len(align)
    nvar = nv + ns + na
    c = np.zeros(nvar)
    for n in range(len(mem)):
        c[4 * n + 2] = c[4 * n + 3] = MOVE_W
    # least stub length: each pad toward its via (the via's direction at the grid position) -- a small pull
    for n, i in enumerate(mem):
        p = parts[i]
        for role, w in (("rail", 2.0), ("gnd", 1.0)):
            v = p.vias[role]
            if v is None:
                continue
            dx, dy = v[0] - p.boxes[role].c[0], v[1] - p.boxes[role].c[1]
            L = math.hypot(dx, dy)
            if L > 1e-9:
                c[4 * n] -= STUB_W * w * dx / L
                c[4 * n + 1] -= STUB_W * w * dy / L
    if elastic:
        c[:] = 0.0
        c[nv:nv + ns] = 1.0
    R, Cc, V, ub = [], [], [], []
    m = 0
    for q, r in enumerate(use):                              # terms . d >= lo  ->  -terms . d (- slack) <= -lo
        terms, lo = rows[r][0], rows[r][1]
        for i, (tx, ty) in terms.items():
            R += [m, m]
            Cc += [4 * col[i], 4 * col[i] + 1]
            V += [-tx, -ty]
        if elastic:
            R.append(m)
            Cc.append(nv + q)
            V.append(-1.0)
        ub.append(-lo)
        m += 1
    for n in range(len(mem)):                                # |dx| >= +-dx
        for k in (0, 1):
            for s in (1.0, -1.0):
                R += [m, m]
                Cc += [4 * n + k, 4 * n + 2 + k]
                V += [s, -1.0]
                ub.append(0.0)
                m += 1
    for q, (i, j, k) in enumerate(align):                    # parts of one orientation in one row: |d_i - d_j| (axis k)
        if i not in col or j not in col:
            continue
        for s in (1.0, -1.0):
            R += [m, m, m]
            Cc += [4 * col[i] + k, 4 * col[j] + k, nv + ns + q]
            V += [s, -s, -1.0]
            ub.append(0.0)
            m += 1
        if not elastic:
            c[nv + ns + q] = ALIGN_W
    A = coo_matrix((V, (R, Cc)), shape=(m, nvar)).tocsr() if m else None
    bounds = []
    for n in range(len(mem)):
        fixed = parts[mem[n]].vias["rail"] is None and parts[mem[n]].rec["rail"]["site"] is None     # on its pad block:
        lim = 0.0 if fixed or parts[mem[n]].stay else nudge  # stays (its pad's place in the block was judged at the grid;
                                                             # issue 299, stay: moved, it parted a block)
        bounds += [(-lim, lim), (-lim, lim), (0, None), (0, None)]
    bounds += [(0, None)] * ns + [(0, None)] * na
    res = linprog(c, A_ub=A, b_ub=np.array(ub) if m else None, bounds=bounds, method="highs")
    if res.status != 0 or res.x is None:
        return res.status or 2, {}, {}
    d = {i: (float(res.x[4 * col[i]]), float(res.x[4 * col[i] + 1])) for i in mem}
    slack = {use[q]: float(res.x[nv + q]) for q in range(ns)} if elastic else {}
    return 0, d, slack


def _clusters(n, nb):
    seen, out = set(), []
    for i in range(n):
        if i in seen:
            continue
        comp, todo = [], [i]
        seen.add(i)
        while todo:
            x = todo.pop()
            comp.append(x)
            for y in nb.get(x, ()):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        out.append(sorted(comp))
    return out


def _infeasible_set(parts, rows, comp, named, nb, nudge):
    """A set of parts with no solution by itself, from `named` (the elastic LP's): grown through the neighbours until
    it has none, then cut down while it still has none (a deletion filter)."""
    S = set(named) or set(comp)
    feas = lambda s: _solve(parts, rows, s, nudge)[0] == 0
    while feas(S):
        more = {y for x in S for y in nb.get(x, ()) if y in comp} - S
        if not more:
            return None
        S |= more
    for x in sorted(S, key=lambda x: (x in named, x)):     # the deletion filter, the grown ones first
        if len(S) > 1 and not feas(S - {x}):
            S.discard(x)
    return sorted(S)


def _lay(C, ks, parts, rows, nb, nudge, align):
    """The LPs of step 2, one per cluster. -> ({candidate: its move}, the sets with no solution, why, the LPs solved)."""
    moves, bad, why, nlp = {}, [], [], 0
    for comp in _clusters(len(parts), nb):
        st, d, _ = _solve(parts, rows, comp, nudge, align=align)
        nlp += 1
        if st == 0:
            for i in comp:
                moves[ks[i]] = d[i]
            continue
        st2, _, slack = _solve(parts, rows, comp, nudge, elastic=True)
        nlp += 1
        named = sorted({m for r, s in slack.items() if s > 1e-7 for m in rows[r][3]}) if st2 == 0 else list(comp)
        S = _infeasible_set(parts, rows, set(comp), named, nb, nudge) or list(comp)
        bad.append(sorted(ks[i] for i in S))
        kinds = collections.Counter(rows[r][2] for r, s in slack.items() if s > 1e-7 and set(rows[r][3]) <= set(S))
        why.append("no geometry for %s together (rows with slack: %s)" % ("+".join(str(ks[i]) for i in S),
                                                                          ", ".join("%s %d" % kv for kv in sorted(kinds.items()))))
        C.__dict__.setdefault("settle_kinds", collections.Counter()).update({"lp " + k: 1 for k in kinds})
        for i in comp:                                       # the rest of the cluster as it stood (for the exact check)
            moves[ks[i]] = (0.0, 0.0)
    return moves, bad, why, nlp


def _parting(C, ks, parts, moves, near):
    """Issue 299: a yielding pad block that is one piece with every part on its grid place (as the placing model judged them)
    and no longer with the moves (caps.block_judge, the geometry step's measure): -> (the parts to hold on their grid
    place: the one that alone mends it, else all that cut it and moved; whether the block parts without the other nets'
    vias too), ([], False) when no move parts one. near None (no solution's vias): judged on the block's own sites."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    at = lambda i, d: dict(parts[i].rec, **geometry(C, ks[i], d))
    now = {i: at(i, moves[ks[i]]) for i in range(len(ks))} if getattr(C, "yields", None) else {}
    for net, yb in sorted((getattr(C, "yields", None) or {}).items()):
        vias = [(C.site_xy[q], n) for q, n in near.items() if q in C.site_xy] if near is not None else [(p, net) for p in yb.need]
        cuts = [i for i in now if caps._shapes(now[i], net) and yb.gone(caps._shapes(now[i], net)) is not None]
        moved = [i for i in cuts if math.hypot(*moves[ks[i]]) > EPS]
        whole = lambda back, vs=vias: caps.block_judge(C, net, [at(i, (0.0, 0.0)) if i in back else r for i, r in now.items()], vs, C.keep)[0]
        if not moved or whole(()) or not whole(moved):
            continue
        hard = not whole((), [v for v in vias if v[1] == net])
        one = next((i for i in moved if whole((i,))), None)
        return ([one] if one is not None else moved), hard
    return [], False


def _read(C, ks, vias):
    """The vias of `vias` ({site: net}) step 2 looks at for the parts ks: those within reach of one of them, and those at a
    yielding pad block (issue 299)."""
    near = {}
    for k in ks:
        r = C.cands[k].get("_grid") or C.cands[k]
        for q in _site_near(C, tuple(r["centre"]), 2.5):
            if q in vias:
                near[q] = vias[q]
    near.update({q: n for q, n in vias.items() for net, yb in (getattr(C, "yields", None) or {}).items() if q in C._ysite[net] or
                 (n == net and q in C.site_xy and yb.piece(C.site_xy[q]))})
    return near


def _strips(C):
    """The frozen tracks' strips step 2 keeps the parts clear of now (issue 299: more of them in the first placing)."""
    return frozenset(e[0] for e in getattr(C, "frozen_strips", None) or ())


def settle(C, chosen, vias=None):
    """Step 2 for the chosen candidates with the solution's vias {site: net} (None: every site open to another net;
    cached by both). -> {"moves": {k: (dx, dy)}, "bad": [[k, ...]] (sets that may not stand together; one member: not
    at all), "status", "clusters", "lp", "why": [text], "proof": every set of `bad` is one the LP has no geometry for (no part
    held for a pad block, no finding of the exact check on the one geometry it chose): then no more parts or vias mend
    it, for they only add rows}. A clean result is also kept by the set alone (C._clean): a
    subset of a clean set takes its positions (realise; the back-off's give-way)."""
    ks = sorted(chosen)
    near = _read(C, ks, vias) if vias is not None else None
    key = (frozenset(ks), frozenset(near.items()) if near is not None else None, _strips(C))
    cache = C.__dict__.setdefault("_settled", collections.OrderedDict())
    if key in cache:
        cache.move_to_end(key)
        return cache[key]
    opts = C.two_step
    nudge = C.nudge
    parts = [_part(C, k) for k in ks]
    rows, nb = _model(C, parts, nudge, opts, near)
    align = []
    for i, a in enumerate(parts):
        for j in sorted(nb.get(i, ())):
            if j > i and a.rec["theta"] % 180 == parts[j].rec["theta"] % 180:
                for k_ in (0, 1):
                    if abs(a.crt.c[k_] - parts[j].crt.c[k_]) < 1e-6:
                        align.append((i, j, k_))
    free, hard, nlp = None, False, 0
    while True:                                              # issue 299: again with the parts held that parted a block
        moves, bad, why, n_ = _lay(C, ks, parts, rows, nb, nudge, align)
        nlp += n_
        if bad and free is not None and not hard:            # held, they do not fit, and it is other nets' vias of this
            moves, bad, why = free, [], []                   # solution that part it, not the parts: as they lay
            break
        held, hard = ([], False) if bad else _parting(C, ks, parts, moves, near)
        if not held:
            break
        free = moves
        for i in held:
            parts[i].stay = True
        C.__dict__.setdefault("settle_kinds", collections.Counter())["held for a pad block"] += len(held)
    proof = bool(bad) and not any(p.stay for p in parts)
    if not bad:
        for b_ in exact(C, {k: moves[k] for k in ks}, near):
            bad.append(b_[0])
            why.append(b_[1])
            cat = next((w for w in EXACT_KINDS if w in b_[1]), "other")
            C.__dict__.setdefault("settle_kinds", collections.Counter())["exact " + cat] += 1
    out = {"moves": moves, "bad": bad, "status": "clean" if not bad else "bad", "clusters": len(_clusters(len(parts), nb)), "lp": nlp,
           "why": why, "vias": near, "proof": bool(bad) and proof}
    cache[key] = out
    while len(cache) > 400:
        cache.popitem(last=False)
    if not bad:
        clean = C.__dict__.setdefault("_clean", collections.OrderedDict())
        clean[frozenset(ks)] = out
        clean.move_to_end(frozenset(ks))
        while len(clean) > 200:
            clean.popitem(last=False)
    st_ = C.__dict__.setdefault("settle_stats", collections.Counter())
    st_["settles"] += 1
    st_["lp"] += nlp
    st_["bad"] += len(bad)
    return out


# ---------------------------------------------------------------------------------------------------- final geometry
def geometry(C, k, d):
    """Candidate k moved by d (its grid record untouched): {pos, centre, boxes, crt_box, crt, court, court_box, rail /
    gnd: {centre, kind, path, len, reach}, stub, moved} with the stubs drawn from the final coordinates."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    r = C.cands[k].get("_grid") or C.cands[k]
    mv = lambda b: b.moved(d)
    boxes = {role: mv(r["boxes"][role]) for role in ("rail", "gnd")}
    out = {"pos": [round(r["pos"][0] + d[0], 4), round(r["pos"][1] + d[1], 4)],
           "centre": [round(r["centre"][0] + d[0], 4), round(r["centre"][1] + d[1], 4)], "boxes": boxes,
           "crt_box": mv(r["crt_box"]), "moved": round(math.hypot(*d), 4), "move": [round(d[0], 4), round(d[1], 4)]}
    out["crt"] = [tuple(caps._r4(q)) for q in out["crt_box"].corners()]
    out["court"] = [(round(q[0] + d[0], 4), round(q[1] + d[1], 4)) for q in r["court"]]
    out["court_box"] = caps.rect_of(out["court"]) or caps._envelope(boxes["rail"], boxes["gnd"])
    tot = 0.0
    width = r["width"]
    for role in ("rail", "gnd"):
        s = r[role]["site"]
        pr = dict(r[role], centre=list(caps._r4(boxes[role].c)))
        if s is None:                                         # on its pad block
            pr.update(path=None, len=0.0, reach=0.0)
        else:
            v = C.site_xy[tuple(s)]
            kind, path = stub_path(boxes[role], v, C.via_r, caps.OVERLAP, caps.IN_MARGIN, C.min_piece(r["width"]))
            if path:                                         # a piece shorter than min_seg_k x the width: the stub as
                sh = min(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))     # narrow as its pieces
                if sh < C.min_piece(width) - 1e-9:           # allow (the geometry step's way), not under the area's narrowest
                    width = max(getattr(C, "track_min", 0.0), round(math.floor(sh / C.min_piece(1.0) * 1e4) / 1e4, 4))
            ln = outside_len(path, boxes[role]) if path else 0.0
            pr.update(kind=kind, path=[list(q) for q in path] if path else None, len=round(ln, 4),
                      reach=round(box_reach(boxes[role], v, C.via_r), 4))
            tot += ln
        out[role] = pr
    out["stub"] = round(tot, 4)
    out["width"] = width
    return out


def exact(C, moves, vias=None):
    """The exact check of a settled geometry (moves {k: d}): [(members, text)] for every rule broken: courtyards less
    than CRT_MIN apart, pads nearer than part_gap (two on one shared via of their net: not), a stub through another part's
    courtyard (its last via_r + clearance into a via the other part's pad of its net shares: not), two stubs of
    different nets nearer than the clearance, two stubs into one via less than SHARE_ANGLE apart, two parts' site-to-site
    lines crossing; one part alone: its stub nearer another net's possible via (a site its forbid leaves open) than the
    keep, or nearer its own other pad than the clearance, a pad beyond its reach (octagonal norm, step 2's), a stub piece
    shorter than the shortest segment."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    opts = C.two_step
    G = {k: geometry(C, k, d) for k, d in moves.items()}
    out = []
    ks = sorted(G)
    keep, clr, via_r = C.keep, C.clr, C.via_r
    cut = via_r + clr
    site = lambda k, role: (tuple(C.cands[k][role]["site"]) if C.cands[k][role]["site"] is not None else None)
    net = lambda k, role: C.cands[k][role]["net"]
    strips = {e[0] for e in getattr(C, "frozen_strips", None) or ()}
    for k in ks:
        g = G[k]
        r = C.cands[k].get("_grid") or C.cands[k]
        if strips:                                           # issue 299
            over = strips & set(caps._edges(dict(r, **g), *C._edge_ctx))
            if over:
                out.append(([k], "%d: over a frozen track in the strips %s" % (k, sorted(over))))
        for role in ("rail", "gnd"):
            pth = g[role]["path"]
            other = "gnd" if role == "rail" else "rail"
            if pth:
                if any(math.hypot(b[0] - a[0], b[1] - a[1]) < C.min_piece(g["width"]) - 1e-6 for a, b in zip(pth, pth[1:])):
                    out.append(([k], "%d: a %s stub piece shorter than the shortest segment" % (k, role)))
                if min(g["boxes"][other].seg_dist(tuple(a), tuple(b)) for a, b in zip(pth, pth[1:])) < g["width"] / 2 + clr - 1e-6:
                    out.append(([k], "%d: its %s stub nearer its other pad than the clearance" % (k, role)))
                for q in _site_near(C, tuple(pth[0]), _plen(pth) + keep + g["width"]):
                    if vias is not None:
                        if not (q in vias and vias[q] != net(k, role)):
                            continue
                    elif not (r["forbid"].get(q) is None or set(r["forbid"][q]) - {net(k, role)}):
                        continue
                    xy = C.site_xy[q]
                    if any(caps.seg_pt(xy, tuple(a), tuple(b)) < keep + g["width"] / 2 - 1e-6 for a, b in zip(pth, pth[1:])):
                        out.append(([k], "%d: its %s stub nearer site %s than a via's keep" % (k, role, list(q))))
                        break
            R = C.cands[k].get("reach_max", opts["reach_supply"]) if role == "rail" else opts["reach_ground"]
            s = site(k, role)
            if s is not None:
                v = C.site_xy[s]
                lu, lv = g["boxes"][role].local(v)
                eu, ev = max(abs(lu) - g["boxes"][role].hu, 0.0), max(abs(lv) - g["boxes"][role].hv, 0.0)
                if max(eu, ev, (eu + ev) / math.sqrt(2.0)) > R + via_r + 1e-6:
                    out.append(([k], "%d: its %s pad beyond its reach" % (k, role)))
    for i, j in ((a, b) for n, a in enumerate(ks) for b in ks[n + 1:]):
        A, B_ = G[i], G[j]
        if abs(A["centre"][0] - B_["centre"][0]) > 4.0 or abs(A["centre"][1] - B_["centre"][1]) > 4.0:
            continue
        if caps.box_sep(A["crt_box"], B_["crt_box"]) < caps.CRT_MIN + C.crt_margin - 1e-4:     # (0.1 um, the nm grid)
            out.append(([i, j], "%d / %d: courtyards %.4f apart" % (i, j, caps.box_sep(A["crt_box"], B_["crt_box"]))))
            continue
        for ra in ("rail", "gnd"):
            for rb in ("rail", "gnd"):
                if net(i, ra) == net(j, rb) and site(i, ra) is not None and site(i, ra) == site(j, rb):
                    continue
                dd = caps.box_dist(A["boxes"][ra], B_["boxes"][rb])
                if dd < C.part_gap - 1e-6:
                    out.append(([i, j], "%d / %d: pads %.4f apart" % (i, j, dd)))
        for (x, X), (y, Y) in (((i, A), (j, B_)), ((j, B_), (i, A))):
            for role in ("rail", "gnd"):
                pth = X[role]["path"]
                if not pth:
                    continue
                s = site(x, role)
                v = C.site_xy[s]
                shared = any(site(y, r2) == s and net(y, r2) == net(x, role) for r2 in ("rail", "gnd"))
                pts = cut_path([tuple(q) for q in pth], v, cut) if shared else [tuple(q) for q in pth]
                if pts and min(Y["crt_box"].seg_dist(a, b) for a, b in zip(pts, pts[1:])) < X["width"] / 2 - 1e-6:
                    out.append(([x, y], "%d's %s stub through %d's courtyard" % (x, role, y)))
                for r2 in ("rail", "gnd"):
                    q2 = Y[r2]["path"]
                    if not q2 or x > y:
                        continue
                    if net(y, r2) != net(x, role):
                        dd = min(caps.seg_seg(tuple(a), tuple(b), tuple(c_), tuple(e)) for a, b in zip(pth, pth[1:]) for c_, e in zip(q2, q2[1:]))
                        if dd < clr + (X["width"] + Y["width"]) / 2 - 1e-6:
                            out.append(([x, y], "%d / %d: stubs of two nets %.4f apart" % (x, y, dd)))
                    elif site(y, r2) == s:                    # into one via: at least SHARE_ANGLE apart
                        va = (pth[-2][0] - pth[-1][0], pth[-2][1] - pth[-1][1])
                        vb = (q2[-2][0] - q2[-1][0], q2[-2][1] - q2[-1][1])
                        cosv = (va[0] * vb[0] + va[1] * vb[1]) / max(math.hypot(*va) * math.hypot(*vb), EPS)
                        if cosv > math.cos(math.radians(caps.SHARE_ANGLE)) + 1e-6:
                            out.append(([x, y], "%d / %d: stubs into one via %.0f degrees apart" % (x, y, math.degrees(math.acos(max(-1, min(1, cosv)))))))
        la = _line(C, i)
        lb = _line(C, j)
        if la and lb and _cross(la, lb):
            out.append(([i, j], "%d / %d: site-to-site lines cross" % (i, j)))
    seen, uniq = set(), []
    for m, t in out:
        key = tuple(sorted(m))
        if key not in seen:
            seen.add(key)
            uniq.append((sorted(m), t))
    return uniq


def _plen(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))


def _line(C, k):
    r = C.cands[k]
    a, b = r["rail"]["site"], r["gnd"]["site"]
    if a is None or b is None or tuple(a) not in C.site_xy:
        return None
    return C.site_xy[tuple(a)], C.site_xy[tuple(b)]


def _cross(l1, l2):
    """Two segments cross properly (not at an end, not along one line)."""
    (a, b), (c, d) = l1, l2
    cr = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
    return d1 * d2 < -1e-12 and d3 * d4 < -1e-12


def realise(C, chosen):
    """The chosen candidates' records with their settled geometry (C.cands[k] changed; its grid record kept as "_grid"
    and put back for every candidate realised before that is not chosen now). edges and touch recomputed from the
    final coordinates; forbid stays the grid one (step 2 keeps the pads and the courtyard clear of every site it leaves
    open to other nets)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    for k in list(getattr(C, "_real", ())):
        if k not in chosen and C.cands[k].get("_grid") is not None:
            C.cands[k] = C.cands[k]["_grid"]
    C._real = set()
    if not chosen:
        return {"moves": {}, "bad": []}
    key = frozenset(chosen)
    clean = getattr(C, "_clean", None) or {}
    res = clean.get(key)
    if res is None:                                          # a clean superset's positions hold for its subsets
        res = next((r_ for s_, r_ in reversed(list(clean.items())) if key <= s_), None)
    if res is None:
        res = settle(C, chosen)                              # (every site open to another net kept clear)
    for k in chosen:
        g0 = C.cands[k].get("_grid") or C.cands[k]
        d = res["moves"].get(k, (0.0, 0.0))
        g = geometry(C, k, d)
        rec = dict(g0)
        rec.update(g)
        rec["_grid"] = g0
        rec["forbid"] = final_forbid(C, rec, g0["forbid"])
        ek = C._edge_ctx
        rec["edges"] = caps._edges(rec, *ek)
        T = C.types[g0["type"]]
        tch = caps._touch(rec, T, C.site_xy, C.via_r)
        rec.pop("touch", None)
        if tch:
            rec["touch"] = tch
        C.cands[k] = rec
        C._real.add(k)
    return res


def final_forbid(C, rec, grid):
    """The sites a part closes at its final place (as caps._judge has it: within the keep of a pad its net's only,
    within the keep and half the width of a stub its net's only, inside the body one of its two nets), joined with
    its grid forbid (both kept: the placing model chose the vias with the grid one; step 2 kept the solution's vias of
    other nets clear, so what this adds is closed to the later solves)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    out = {q: frozenset(al) for q, al in grid.items()}
    keep, w = C.keep, rec["width"]
    nets = {"rail": rec["rail"]["net"], "gnd": rec["gnd"]["net"]}
    court = [tuple(q) for q in rec["court"]]
    for q in _site_near(C, tuple(rec["centre"]), 2.6):
        xy = C.site_xy[q]
        al = None
        for role in ("rail", "gnd"):
            if rec["boxes"][role].dist(xy) < keep - 1e-9:
                al = {nets[role]} if al is None else al & {nets[role]}
            pth = rec[role]["path"]
            if pth and any(caps.seg_pt(xy, tuple(a), tuple(b)) < keep + w / 2 - 1e-9 for a, b in zip(pth, pth[1:])):
                al = {nets[role]} if al is None else al & {nets[role]}
        if caps.in_poly(xy, court):
            al = set(nets.values()) if al is None else al & set(nets.values())
        if al is not None:
            out[q] = frozenset(al) & out[q] if q in out else frozenset(al)
    return out


SETS_MAX = 8            # issue 309: looks for further refused sets in one solution


def blame(C, grp, vias, chosen=()):
    """Issue 309: what a refused set of one solution (its parts `chosen`, its vias {site: net}) is refused for: -> (parts, vias)
    that do not stand together, and would without any one of them. A set judged clean by itself was refused for its
    neighbours' moves: they are added, the nearest first, until it is refused again (all of the solution, when never). Then
    the vias near the parts and the added parts are left out where the rest is refused without them (halves, quarters, one
    by one, the farthest first)."""
    cen = lambda k: tuple((C.cands[k].get("_grid") or C.cands[k])["centre"])
    own = [cen(k) for k in grp]
    far = lambda p: min(math.hypot(p[0] - c[0], p[1] - c[1]) for c in own)
    bad = lambda ks, vs: bool(settle(C, ks, vs)["bad"])
    ks, vs = list(grp), _read(C, set(grp) | set(chosen), vias)      # (all the step looked at: the whole set is refused with it)
    if not bad(ks, vs):
        more = sorted((k for k in chosen if k not in grp), key=lambda k: (far(cen(k)), k))
        n = 1
        while n <= len(more) and not bad(list(grp) + more[:n], vs):
            n = len(more) if n < len(more) < 2 * n else 2 * n
        ks = list(grp) + more[:n]
        if not bad(ks, vs):
            return sorted(ks), vs

    def least(items, test):
        """the items without which test(rest) is no longer refused"""
        keep, n = list(items), max(1, len(items) // 2)
        while keep:
            i = 0
            while i < len(keep):
                less = keep[:i] + keep[i + n:]
                if test(less):
                    keep = less
                else:
                    i += n
            if n == 1:
                break
            n = max(1, n // 2)
        return keep
    add = sorted((k for k in ks if k not in grp), key=lambda k: (-far(cen(k)), k))
    add = least(add, lambda q: bad(sorted(set(grp) | set(q)), vs))
    ks = sorted(set(grp) | set(add))
    vs = _read(C, ks, vs)
    at = least(sorted(vs, key=lambda q: (-far(C.site_xy[q]), str(q))), lambda q: bad(ks, {x: vs[x] for x in q}))
    return ks, {q: vs[q] for q in at}


def _texts(C, why):
    """settle's reasons with the parts' names for the candidates' numbers."""
    def ref(m):
        k = int(m.group(0))
        return C.types[C.cands[k]["type"]]["refs"][0] if k < len(C.cands) else m.group(0)
    return "; ".join(re.sub(r"(?<![\d.\[(,-])\b\d+\b(?=( / \d|\+|:|'s| together))|(?<= / )\d+(?=:)|(?<=\+)\d+\b", ref, t) for t in why[:2])


def hooks(M, C, cv, forced=(), held=None):
    """M.lazy / M.lazy_fix for the placing model (model.Lp.solve): the chosen parts settled (step 2); each set that may
    not stand together a row; still bad after the rounds, the lightest of a bad set (not a forced one) taken out.
    Issue 309: a row names the parts and the vias that refuse each other (blame). The candidates keep a row (C._refused) for
    every later model of them only when it holds whatever else changes (issue 299): the LP has no geometry for just these
    parts and vias (settle's "proof"; more parts and vias only add rows to it), and it names the frozen tracks' strips it
    needs where the locked pairs' alone (C.locked_strips) do not do: such a row is left out once one of them is released.
    Step 2 reads nothing else of a question, no lane, corner or radius. A set refused by the exact check or for a pad
    block hangs on the one geometry the LP chose: a row of this question alone. M.lazy_hold: the
    bounds that keep a refused solution but round the sets refused last (Lp._repair)."""
    from Tools.KiCadDesignTools.planning.fanout import model
    by_k = dict(cv)
    log = C.__dict__.setdefault("feedback", collections.Counter())
    kept = C.__dict__.setdefault("_refused", [])             # [[parts], {site: net}, the strips]
    one = getattr(M, "via_at", None) or {}                   # (site, net) -> a plane net's own variable "a via here"
    last = []                                                # the sets the last call of rows() refused

    def at_vias(by, x=None):
        """the terms "this via stands there" of each via of `by`, never above one a via: the plane net's variable (several
        balls hang on one via), else the balls' own (one via a site); with a solution x a variable that is on in it.
        None: no variable for one of them (that via cannot stand)"""
        out = []
        for q, n in sorted(by.items(), key=str):
            u, vs = one.get((q, n)), (held or {}).get((q, n), ())
            if x is not None and u is not None and x[u] < 0.5:
                vs = [v for v in vs if x[v] > 0.5][:1]
            elif u is not None:
                vs = [u]
            if not vs:
                return None
            out += [(v, 1.0) for v in vs]
        return out

    def row(grp, by, x=None):
        at = at_vias(by, x)
        return None if at is None else ([(by_k[k], 1.0) for k in grp] + at, float(len(grp) + len(by) - 1))
    now_ = _strips(C)
    for grp, by, on in kept:                                 # what earlier models of these candidates found
        r_ = row(grp, by) if all(k in by_k for k in grp) and (held is not None or not by) and on <= now_ else None
        if r_ is not None:
            M.con(r_[0], -model.INF, r_[1])
            log["kept"] += 1

    name = lambda k: "%s at (%.2f, %.2f)" % ((C.types[C.cands[k]["type"]]["refs"][0],) + tuple(C.cands[k]["centre"]))

    def needs(grp, by):
        """the frozen strips a proven refusal needs: none beyond the locked pairs', or all there are now"""
        all_, locked = C.__dict__.get("frozen_strips"), C.__dict__.get("locked_strips")
        if locked is None or len(locked) == len(all_ or ()):
            return frozenset()
        C.frozen_strips = locked
        try:
            r_ = settle(C, grp, by)
        finally:
            C.frozen_strips = all_
        return frozenset() if r_["proof"] else _strips(C)

    def vias_of(x):
        """the solution's vias {site: net} (held: {(site, net): [vars]}, model._place_caps)"""
        if held is None:
            return None
        return {s: net for (s, net), vs in held.items() if net is not None and any(x[v] > 0.5 for v in vs)}

    def rows(x):
        """the bad sets of the solution, each a row "not all of these together" ([(var, 1)], len - 1): all of them, the
        lightest of each set found left out for the next look (at most SETS_MAX looks)"""
        ch = [k for k, v in cv.items() if x[v] > 0.5]
        vias = vias_of(x)
        out, seen, todo = [], set(), ch
        for _ in range(SETS_MAX):
            res = settle(C, todo, vias)
            if not out:
                del last[:]
            cut = set()
            for grp0 in res["bad"]:
                if not all(k in by_k for k in grp0):
                    continue
                grp, by = blame(C, grp0, vias, todo) if vias is not None else (sorted(grp0), {})
                cut.add(min(grp0, key=lambda k: (model.cap_weight(C, k), -C.cands[k]["cost"], k)))
                key = (tuple(grp), tuple(sorted(by.items(), key=str)))
                r_ = row(grp, by, x) if key not in seen and all(k in by_k for k in grp) else None
                if r_ is None:
                    continue
                seen.add(key)
                out.append(r_)
                last.append(set(grp))
                res1 = settle(C, grp, by if vias is not None else None)
                on = needs(grp, by) if res1["proof"] and vias is not None else None      # (no vias: stricter than any solution)
                if on is not None and [list(grp), by, on] not in kept:
                    kept.append([list(grp), by, on])
                model._say("step 2 refuses %s%s: %s (%s)" % (
                    " + ".join(name(k) for k in grp), " with the vias %s" % ", ".join("%s at %s" % (n, list(q)) for q, n in sorted(by.items(), key=str))
                    if by else "", _texts(C, (res1 if res1["bad"] else res)["why"]), "kept" if on is not None else "this question only"))
                if by:
                    log["with vias"] += 1
                log["rows"] += 1
                log["size %d" % min(len(grp), 4)] += 1
            if not cut:
                break
            todo = [k for k in todo if k not in cut]
        return out

    def hold(x, near):
        """{var: (lb, ub)}: the parts of the solution as they stand but those of the sets refused last and those within
        `near` mm of one of them; the types of these free, no other type's candidates."""
        ch = [k for k, v in cv.items() if x[v] > 0.5]
        cen = lambda k: C.cands[k]["centre"]
        core = [cen(k) for s_ in last for k in s_]
        free = {k for k in ch if any(k in s_ for s_ in last) or any(math.hypot(cen(k)[0] - c[0], cen(k)[1] - c[1]) <= near for c in core)}
        ts = {C.cands[k]["type"] for k in free}
        out = {}
        for k, v in cv.items():
            if x[v] > 0.5:
                if k not in free:
                    out[v] = (1.0, M.ub[v])
            elif C.cands[k]["type"] not in ts and M.lb[v] < 0.5:
                out[v] = (M.lb[v], 0.0)
        return out

    def fix(x):
        import numpy as np
        x = np.array(x, dtype=float)
        n_ = 0
        while True:
            ch = [k for k, v in cv.items() if x[v] > 0.5]
            res = settle(C, ch, vias_of(x))
            if not res["bad"]:
                return x, n_
            grp = res["bad"][0]
            free = [k for k in grp if k not in forced] or list(grp)
            drop = min(free, key=lambda k: (model.cap_weight(C, k), -C.cands[k]["cost"], k))
            x[cv[drop]] = 0.0
            n_ += 1
            log["dropped"] += 1
    M.lazy, M.lazy_fix, M.lazy_hold = rows, fix, hold
    M.lazy_rounds = C.two_step["rounds_max"]
