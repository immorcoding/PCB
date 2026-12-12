"""Issue 232, by hand (in the solver's Python: numpy, scipy): the pieces of parts.py that the synthetic boards of
check.py (`synthetic232`) do not reach. Prints one JSON line (check.py `parts232` compares it).

diag    case 1's geometry: an 0201 of the benchmark (pads 0.25 x 0.30 at +-0.275) at 45 degrees between two diagonal
        via sites 0.65 sqrt 2 = 0.9192 apart, its body centred between them (a node of the quarter-pitch grid: the sites
        are nodes and their middle is two steps from each). Each pad's centre stands (0.9192 - 0.55) / 2 = 0.1846 from its
        via's centre along the pad's axis, so its edge (0.125 from its centre) 0.0596 from it: the two pad edges to via
        centres together 0.9192 - 0.55 - 2 x 0.125 = 0.1192. The code's pad-on-via ("touch", caps.OVERLAP): the via's
        copper (r 0.15) over the pad's edge by at least 0.05, i.e. the via's centre within 0.10 of the edge: 0.0596 is,
        so both pads touch, no stub is drawn (total stub 0) and each pad's reach (pad edge to via edge) is 0.
stub    parts.stub_path: a via 0.30 beyond an 0201 pad's end on its axis: one straight piece from inside the pad; a via
        diagonal to the pad (0.4, 0.4 from its centre): one 45 degree piece from a point inside the pad; a via (0.5, 0.2)
        from its centre: one straight piece along x from the pad (its y 0.2 is outside the pad's 0.15: none) -> straight
        then 45 from the centre (two pieces, both at least the shortest segment 0.0555 = 0.555 x 0.1).
feed    case 4 by a hand-made placing model: part A has two candidates (a1 the cheaper, its ground stub north to its via;
        a2 south), part B one (b1, its VB stub west across a1's ground stub). Step 1's cells are left empty (what a
        clash step 1 does not see looks like); the count solves, the exact check finds a1 / b1's stubs crossing, one
        feedback round adds "a1 + b1 <= 1", the count again: a2 and b1, both placed, clean.
backoff r4's back-off loop (issue 232 round 3, K321): model.backoff_action gives a best-effort ball's culprit type a
        penalty the first time and the ban from the second; a required ball's culprits the ban at once; with [caps]
        best_effort = "ban" the ban at once (round 2's back-off).
neighbours  a back-off round after a ban (back-off neighbours, [caps] backoff_free): neighbours()'s docstring.
infeas  step 2's LP with no solution: three 0201 stacked 0.55 apart in y (courtyards 0.59 high, so each pair overlaps
        0.04), nudge 0.01: the elastic LP names them, the set found has no solution alone and none of its parts can go
        (two neighbours: two parts); with nudge 0.05 it settles (the middle one stays, each outer one moved 0.0415 =
        0.04 + CRT_MIN + parts.CRT_MARGIN 0.0005).
"""
import collections, json, math

from Tools.KiCadDesignTools.planning.fanout import caps, model, parts

VIA_R, CLR, KEEP, W = 0.15, 0.09, 0.275, 0.1


def pad(c, theta):
    u = (math.cos(math.radians(theta)), math.sin(math.radians(theta)))
    v = (-u[1], u[0])
    return caps.Box(c, u, v, 0.125, 0.15, 0.0625)


def part(name, centre, theta, rail, gnd, rnet="VA", gnet="GND", sites=None):
    """A candidate record as caps._make_two makes it (the fields step 2 reads), its stubs drawn at its position."""
    u = (math.cos(math.radians(theta)), math.sin(math.radians(theta)))
    rp = pad((centre[0] - 0.275 * u[0], centre[1] - 0.275 * u[1]), theta)
    gp = pad((centre[0] + 0.275 * u[0], centre[1] + 0.275 * u[1]), theta)
    r = {"theta": theta, "pos": list(centre), "centre": list(centre), "boxes": {"rail": rp, "gnd": gp}, "width": W,
         "crt_box": caps.Box(centre, u, (-u[1], u[0]), 0.545, 0.295), "cost": 1.0, "type": 0, "forbid": {}}
    r["court_box"] = caps._envelope(rp, gp)
    r["court"] = [tuple(q) for q in r["court_box"].corners()]
    for role, box, s, net in (("rail", rp, rail, rnet), ("gnd", gp, gnd, gnet)):
        kind, path = parts.stub_path(box, sites[s], VIA_R, caps.OVERLAP, caps.IN_MARGIN, 0.0555)
        r[role] = {"site": list(s), "net": net, "kind": kind, "path": [list(q) for q in path] if path else None,
                   "len": parts.outside_len(path, box)}
        r["forbid"][s] = frozenset({net})
    return r


class _C:
    pass


def hand_c(recs, sites, nudge=0.08):
    C = _C()
    C.cands = recs
    C.site_xy = sites
    C.via_r, C.clr, C.keep, C.part_gap = VIA_R, CLR, KEEP, 0.28
    C.two_step = {"reach_supply": 0.8, "reach_ground": 1.3, "rounds_max": 8}
    C.nudge = nudge
    C.crt_margin = parts.CRT_MARGIN
    C.min_piece = lambda w: 0.555 * w
    C.types = [{"refs": ["A", "B"], "weight": 1.0}]
    return C


def main():
    out = {}
    # diag
    sv, sg = (0.0, 0.0), (0.65, 0.65)
    mid = (0.325, 0.325)
    u = (1 / math.sqrt(2), 1 / math.sqrt(2))
    rp = pad((mid[0] - 0.275 * u[0], mid[1] - 0.275 * u[1]), 45)
    gp = pad((mid[0] + 0.275 * u[0], mid[1] + 0.275 * u[1]), 45)
    kr, pr = parts.stub_path(rp, sv, VIA_R, caps.OVERLAP, caps.IN_MARGIN, 0.0555)
    kg, pg = parts.stub_path(gp, sg, VIA_R, caps.OVERLAP, caps.IN_MARGIN, 0.0555)
    edge = rp.dist(sv) + gp.dist(sg)
    out["diag"] = {"kinds": [kr, kg], "edge_to_centre": round(edge, 4), "reach": [round(parts.box_reach(rp, sv, VIA_R), 4),
                   round(parts.box_reach(gp, sg, VIA_R), 4)], "stub": round(parts.outside_len(pr, rp) + parts.outside_len(pg, gp), 4)}
    # stub
    p0 = pad((0.0, 0.0), 0)
    st = {}
    for name, via in (("axis", (0.425, 0.0)), ("diag", (0.4, 0.4)), ("bent", (0.5, 0.2))):
        k, path = parts.stub_path(p0, via, VIA_R, caps.OVERLAP, caps.IN_MARGIN, 0.0555)
        segs = list(zip(path, path[1:]))
        ang = sorted({round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180, 3) for a, b in segs})
        st[name] = {"kind": k, "pieces": len(segs), "angles": ang, "start_in": p0.inside(path[0], 1e-6),
                    "shortest_ok": min(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs) >= 0.0555 - 1e-9}
    out["stub"] = st
    # feed: A (a1 ground via north, a2 south), B (its VB stub west across a1's ground stub)
    sites = {(0, 0): (-0.475, 0.0), (0, 1): (0.275, 1.0), (0, 2): (0.275, -1.0), (1, 0): (-0.1, 0.6), (1, 1): (1.475, 0.6)}
    a1 = part("a1", (0.0, 0.0), 0, (0, 0), (0, 1), sites=sites)
    a2 = part("a2", (0.0, 0.0), 0, (0, 0), (0, 2), sites=sites)
    b1 = part("b1", (1.0, 0.6), 0, (1, 0), (1, 1), rnet="VB", sites=sites)
    a1["cost"], a2["cost"], b1["cost"] = 1.0, 2.0, 1.0
    C = hand_c([a1, a2, b1], sites)
    M = model.Lp()
    cv = {k: M.var(integer=True, gain=250.0 - C.cands[k]["cost"]) for k in range(3)}
    M.con([(cv[0], 1.0), (cv[1], 1.0)], -model.INF, 1.0)    # part A: one of its two
    parts.hooks(M, C, cv)
    x, info = M.solve(10, 1, 1, 0.5, hard=False)
    ch = sorted(k for k in cv if x[cv[k]] > 0.5)
    left = parts.settle(C, ch)
    out["feed"] = {"chosen": [["a1", "a2", "b1"][k] for k in ch], "rounds": M.lazy_stats["rounds"],
                   "rows": M.lazy_stats["rows"], "clean": not left["bad"], "first_bad": parts.settle(C, [0, 2])["why"][:1]}
    # infeas: three stacked 0.55 apart
    sites = {(0, j): (-0.475, 0.55 * j) for j in range(3)}
    sites.update({(1, j): (0.475, 0.55 * j) for j in range(3)})
    recs = [part("p%d" % j, (0.0, 0.55 * j), 0, (0, j), (1, j), sites=sites) for j in range(3)]
    inf = {}
    for nud in (0.01, 0.05):
        C = hand_c([dict(r) for r in recs], sites, nudge=nud)
        res = parts.settle(C, [0, 1, 2])
        inf[str(nud)] = {"bad": res["bad"], "moved": sorted(round(math.hypot(*d), 4) for d in res["moves"].values())}
    out["infeas"] = inf
    # backoff: model.backoff_action on r4's loop (the same part type blocking the same best-effort ball round after
    # round): a penalty the first time, the ban from the second; a required ball banned at once; best_effort = "ban"
    import collections, types
    seen = collections.Counter()
    be = types.SimpleNamespace(kind="track", small=True, must=False)
    req = types.SimpleNamespace(kind="signal", small=False, must=False)
    P_ = types.SimpleNamespace(caps={})
    acts = []
    for _ in range(3):
        a = model.backoff_action(P_, be, True, [("V21", 7)], seen)
        acts.append(a)
        seen["V21", 7] += 1
    out["backoff"] = {"loop": acts, "required": model.backoff_action(P_, req, True, [("X", 1)], collections.Counter()),
                      "ban_mode": model.backoff_action(types.SimpleNamespace(caps={"best_effort": "ban"}), be, True, [("Y", 1)],
                                                       collections.Counter())}
    out["neighbours"] = neighbours()
    out["pair_exact"] = pair_exact()
    print(json.dumps(out, sort_keys=True))


def pair_exact():
    """Issue 232 (ground share, [caps] pair_exact): caps.pairs in the two-step model. One GND via g at (0, 0); 0201 a
    at (-0.55, 0) (0 degrees: rail pad west at -0.825 on its via (-1, 0), ground pad at -0.275 into g) and b mirrored at
    (0.55, 0) (180 degrees, rail via (1, 0)): courtyards (0.545 half long) 0.01 apart (>= CRT_MIN), every pad of two
    nets far apart, the two ground pads on g (one net: exempt), the stubs into g from opposite sides: legal. Their
    step-1 cells meet (cell 2, the pads grown by part_gap / 2 round g), and each has a stub direction's virtual cell.
    c at (0.45, 0), 180 degrees: its courtyard over a's (illegal). With pair_exact: (a, b) offered, (a, c) / (b, c) not;
    without: nothing (issue 229, per_via alone)."""
    import types
    sites = {(0, 0): (-1.0, 0.0), (1, 0): (0.0, 0.0), (2, 0): (1.0, 0.0), (3, 0): (0.9, 0.0)}
    recs = [part("a", (-0.55, 0.0), 0, (0, 0), (1, 0), sites=sites), part("b", (0.55, 0.0), 180, (2, 0), (1, 0), sites=sites),
            part("c", (0.45, 0.0), 180, (3, 0), (1, 0), sites=sites)]
    for r, cells in zip(recs, ([1, 2, 10 ** 9 + 1], [2, 3, 10 ** 9 + 2], [2, 4, 10 ** 9 + 3])):
        r["cells"], r["gap"], r["part_gap"] = cells, 0.0, 0.3
    res = {}
    for name, flag in (("on", True), ("off", False)):
        C = hand_c([dict(r) for r in recs], sites)
        C.exact = True
        C.types = [{"refs": ["A", "B", "C"], "weight": 1.0}]
        P = types.SimpleNamespace(caps={"pair": True, "pair_exact": flag, "per_via": {"rail": 2, "ground": 3}})
        res[name] = sorted(list(p) for p in caps.pairs(C, P))
    a, b = recs[0], recs[1]
    res["sep"] = round(caps.box_sep(a["crt_box"], b["crt_box"]), 4)
    res["kinds"] = [a["gnd"]["kind"], b["gnd"]["kind"]]
    return res


def neighbours():
    """Issue 232 (back-off neighbours, stage-4 version E's C59 / C95): a back-off round's placing model after a ban
    (model._round_place, model.backoff_hold, model._moved) with a hand-made placing model in place of model.place
    (the parts' count of _place_count, quick as the "local" back-off has it). Ball X at (0, 0), pitch 0.65; part A
    was at a1 (0.3, 0), its culprit, now banned; its other candidates a2 (1.0, 0), which clashes with part B at b1
    (1.3, 0), and in the tie case a3 (-1.0, 0), which clashes with nothing; B's other candidate b2 (2.6, 0); part D at d1
    (5, 0), far. "none" (every other part held, as before): A has no position (2 parts). "near" at 2.5 pitches (1.625
    mm: B is 1.3 from X, 1.0 from a1; D is held): A at a2, B moved to b2 (3 parts). "near" at 1 pitch: nobody near,
    the solve as before (2 parts, no record). Tie: with a3 there A goes there and B stays (STAY_GAIN), nothing moved."""
    import types
    P = types.SimpleNamespace(caps={}, solve={"seed": 1, "threads": 1})
    B = types.SimpleNamespace(px=0.65, py=0.65, balls={"X": types.SimpleNamespace(c=0, r=0)}, xy=lambda c, r: (0.65 * c, 0.65 * r))

    def run(cands, clash, chosen, culprit, mode, radius):
        C = _C()
        C.cands = [{"centre": list(xy), "type": t, "cost": 1.0} for t, xy in cands]
        C.types = [{"refs": [r], "cands": [k for k, (t, _) in enumerate(cands) if t == i], "weight": 1.0} for i, r in enumerate("ABD")]
        P.caps = {"backoff_free": mode, "backoff_radius": radius}

        def place(P_, B_, share, limit, C_, banned, keep=None, warm=(), fix=(), quick=False):
            M = model.Lp()
            cv = {k: M.var(integer=True) for k in range(len(C_.cands)) if k not in banned}
            for T in C_.types:
                M.con([(cv[k], 1.0) for k in T["cands"] if k in cv], -model.INF, float(len(T["refs"])))
            for j, k in clash:
                if j in cv and k in cv:
                    M.con([(cv[j], 1.0), (cv[k], 1.0)], -model.INF, 1.0)
            x, info = model._place_count(M, P_, cv, limit, fix=fix, C=C_, quick=quick)
            info["caps"] = sorted(k for k in cv if x is not None and x[cv[k]] > 0.5)
            info["_held"] = set()
            return {}, info
        old = model.place
        model.place = place
        try:
            others = [k for k in chosen if k not in culprit]
            _, info, rec = model._round_place(P, B, 1, 10.0, C, set(culprit), {}, {}, others, "X", culprit, True)
        finally:
            model.place = old
        ch = info["caps"]
        return {"placed": len(ch), "near": None if rec is None else {k: rec[k] for k in ("free", "held", "placed", "kept")},
                "moved": model._moved(C, others, ch)}
    base = [(0, (0.3, 0.0)), (0, (1.0, 0.0)), (1, (1.3, 0.0)), (1, (2.6, 0.0)), (2, (5.0, 0.0))]   # a1 a2 b1 b2 d1
    clash = [(1, 2)]                                         # a2 + b1
    res = {name: run(base, clash, [0, 2, 4], [0], mode, rad) for name, mode, rad in
           (("none", "none", 2.5), ("near", "near", 2.5), ("near1", "near", 1.0))}
    res["tie"] = run(base + [(0, (-1.0, 0.0))], clash, [0, 2, 4], [0], "near", 2.5)
    return res


if __name__ == "__main__":
    main()
