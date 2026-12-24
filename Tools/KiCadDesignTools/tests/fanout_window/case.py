"""The solver half of the fanout_window benchmark (check.py): run in the solver Python (scipy) through core.heavy.
    python -m Tools.KiCadDesignTools.tests.fanout_window.case <board dir>
Prints one JSON line: the window model's record on the hand-made state (check.py's doc)."""
import collections, json, sys

from Tools.KiCadDesignTools.planning.fanout import data, window


def state(B):
    """The hand-made state (check.py's doc): GND at A_k on site (k, 1) and at C_k on site (k, 2) (VA's two flanks), VA
    (B1) on site (0, 2) on L4 with its path along row B to the east rim; the signals F1 / F2 on sites (1, 6) / (2, 6),
    their tracks up from row F and east along the lattice rows 2 and 3 (the lattice points of rows C and D)."""
    raw = {}
    for n, b in B.balls.items():
        if b.kind == "plane":
            k = b.c + 1
            raw[n] = {"site": [k, 1] if b.r == 0 else [k, 2], "layer": None}
    raw["B1"] = {"site": [0, 2], "layer": "L4"}
    raw["F1"] = {"site": [1, 6], "layer": "L4"}
    raw["F2"] = {"site": [2, 6], "layer": "L4"}
    E = B.ncol
    balls = {"B1": {"kind": "track", "layer": "L4", "nodes": [[c, 1] for c in range(0, E + 1)], "small": {"fixed": False},
                    "exit": {"side": "E"}},
             "F1": {"kind": "signal", "layer": "L4", "nodes": [[0, 5], [0, 4], [0, 3], [0, 2]] + [[c, 2] for c in range(1, E + 1)],
                    "exit": {"side": "E"}},
             "F2": {"kind": "signal", "layer": "L4", "nodes": [[1, 5], [1, 4]] + [[c, 3] for c in range(1, E + 1)],
                    "exit": {"side": "E"}}}
    return raw, balls


def got_of(B, balls):
    """A paths step's result (model.route's layout) of the hand-made paths: one flow per class, each path to its end."""
    flows, sinks, start = {}, {}, {}
    for n, d in balls.items():
        k, L, nd = str(B.balls[n].cls), d["layer"], [tuple(q) for q in d["nodes"]]
        fl = flows.setdefault(L, {}).setdefault(k, collections.Counter())
        for a, b in zip(nd, nd[1:]):
            fl[a, b] += 1
        sinks.setdefault(L, {}).setdefault(k, collections.Counter())[nd[-1]] += 1
        start[n] = list(nd[0])
    flows = {L: {k: [[list(a), list(b), c] for (a, b), c in sorted(fl.items())] for k, fl in per.items()} for L, per in flows.items()}
    sinks = {L: {k: [[list(q), c] for q, c in sorted(sk.items())] for k, sk in per.items()} for L, per in sinks.items()}
    return flows, sinks, start, [], {}, {}, {}, []


def frozen(P, B):
    """Step 8: variant "C", the window's paths as solved (frozen_got) on the hand-made state; per ball its path
    after the hand-over (product.layer_paths) and before."""
    from Tools.KiCadDesignTools.planning.fanout import product
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls = state(B)
    win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
    res = {"status": info.get("status"), "laid": sorted(entries), "order_rows": info.get("order_rows"),
           "pass": sorted((info.get("frozen_out") or {}).get("pass", {}))}
    if raw2 is None:
        return res
    try:
        got = window.frozen_got(B, got_of(B, balls), balls, info["frozen_out"], entries)
    except ValueError as ex:
        return dict(res, error=str(ex))
    flows, sinks, start, lost, own, side, units, crossed = got
    for n, e in entries.items():
        raw2[n]["layer"] = e["layer"]
    for n, r in raw2.items():
        if r.get("site"):
            B.balls[n]._site = tuple(r["site"])
    L = "L4"
    paths, _, _ = product.layer_paths(B, L, flows.get(L, {}), sinks.get(L, {}), start, own, side, units.get(L, {}),
                                      lambda n: raw2.get(n, {}).get("layer") == L)
    res.update(after={n: [list(q) for q in p_] for n, p_ in paths.items()}, before={n: d["nodes"] for n, d in balls.items()},
               entry={n: e["nodes"] for n, e in entries.items()})
    return res


def pair_state(B):
    """The pair case (check.py's doc): X_P (B1) on site (1, 2), X_N (B3) on site (3, 2), a unit whose tracks meet at
    (3, 1) and go east along row B; S1 (C1) on site (1, 3), its track along `row` (bad: through X_N's lone stretch)."""
    raw = {"B1": {"site": [1, 2], "layer": "L4"}, "B3": {"site": [3, 2], "layer": "L4"}, "C1": {"site": [1, 3], "layer": "L4"}}
    E = B.ncol
    balls = {"B1": {"kind": "signal", "layer": "L4", "nodes": [[c, 1] for c in range(1, E + 1)], "exit": {"side": "E"}},
             "B3": {"kind": "signal", "layer": "L4", "nodes": [[2, 2], [3, 2]] + [[c, 1] for c in range(3, E + 1)], "exit": {"side": "E"}}}
    good = {"kind": "signal", "layer": "L4", "nodes": [[c, 3] for c in range(1, E + 1)], "exit": {"side": "E"}}
    bad = {"kind": "signal", "layer": "L4", "nodes": [[1, 2], [2, 2], [2, 3]] + [[c, 3] for c in range(3, E + 1)], "exit": {"side": "E"}}
    return raw, balls, good, bad


def pairs(P, B):
    """Issue 235 step 8: the paths step's pair rule in the window model (variant "C"): a kept pair's lone stretches and
    meeting point, a pair laid again its start point, are the pair's (no new track there). -> the model built on the
    good state, S1's bad path evaluated in it (which rows it breaks), and the solution (the window tracks at the
    pair's points)."""
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls, good, bad = pair_state(B)
    win = {"side": "E", "balls": [], "box": [-1, B.ncol, 1, 3]}
    units0 = {"L4": {"B1": {"pair": ["B1", "B3"], "meet": [3, 1], "flow": "unit:0:B1", "ways": {"B1": [[1, 1], [2, 1], [3, 1]],
                                                                                            "B3": [[2, 2], [3, 2], [3, 1]]}}}}
    _, _, cur = window.solve(P, B, raw, [], dict(balls, C1=good), win, limit=60.0, diag=False,
                             current={"C1": ("L4", bad["nodes"])}, units0=units0)
    raw2, entries, info = window.solve(P, B, raw, [], dict(balls, C1=good), win, limit=60.0, diag=False, units0=units0)
    st = info.get("step7") or {}
    fo = info.get("frozen_out") or {}
    own = {(1, 1), (2, 1), (3, 1), (2, 2), (3, 2)}
    used = collections.Counter()
    for (L, k), ed in (fo.get("cls") or {}).items():
        for (a, b), c in ed.items():
            used[b] += c
    for n, (L, q) in (fo.get("starts") or {}).items():
        used[q] += 1
    units = fo.get("units") or {}
    at = sorted([list(q), c] for q, c in used.items() if c and (q in own if not units else any(q == u["meet"] for u in units.values())))
    return {"pairs_free": B.pairs, "current_by_tag": cur["current"]["by_tag"], "status": info.get("status"),
            "pairs_kept": st.get("pairs_kept"), "units": {"%s/%s" % pq: u["meet"] for pq, u in units.items()},
            "other_tracks_at_pair_points": at}


def shared(P, B):
    """Issue 235 step 8: two balls on one via beside a 0.2 step (check.py's doc): VM's must lane (C1, its lead, and C2
    joined to it) on site (1, 2), the south flank of VA's first step; the lead free in the window (variant "C"), its
    partner's via fixed. -> the model's status (before: no solution, the site counted two vias) and what was laid."""
    E = B.ncol
    lane = [[1, 2], [1, 3]] + [[c, 3] for c in range(2, E + 1)]
    B._small = {"balls": {"C1": {"site": [1, 2], "layer": "L4", "nodes": lane, "thin": 0, "wide": [True] * (len(lane) - 1),
                                 "ok": True, "must": True},
                          "C2": {"site": [1, 2], "layer": "L4", "join": "C1", "nodes": None}},
                "nodes": collections.defaultdict(set, {"L4": {tuple(q) for q in lane}}), "strips": collections.defaultdict(set),
                "free": set()}
    B.cap_fix = None
    raw = {"B1": {"site": [0, 2], "layer": "L4"}, "C1": {"site": [1, 2], "layer": "L4"},
           "C2": {"site": [1, 2], "layer": "L4", "join": "C1"}}
    balls = {"B1": {"kind": "track", "layer": "L4", "nodes": [[c, 1] for c in range(0, E + 1)], "small": {"fixed": False},
                    "exit": {"side": "E"}},
             "C1": {"kind": "track", "layer": "L4", "nodes": lane, "exit": {"side": "E"}}}
    win = {"side": "E", "balls": ["B1"], "box": [-1, E, 1, 3]}
    _, _, cur = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False, current=True)
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
    return {"status": info.get("status"), "solved": raw2 is not None, "laid": sorted(entries),
            "current_by_tag": cur["current"]["by_tag"], "must": (info.get("step7") or {}).get("must"),
            "at02": (info.get("at02_model_mm") or {}).get("B1")}


def layers(P, B):
    """Issue 235 step 8: VA's entry lists L4 and L3, prefer L4 (the assignment's layer); "C" (issue 259; before, variant "A") on the hand-made
    state: row B has vias on both flanks, row C is S1's on L4, so the window lays VA at 0.2 along row C on L3."""
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls = state(B)
    win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
    e = entries.get("B1") or {}
    return {"assignment": B.balls["B1"].layers, "window": B.balls["B1"].win_layers, "status": info.get("status"),
            "laid": sorted(entries), "layer": e.get("layer"), "wide": e.get("wide"), "nodes": e.get("nodes")}


def one_ball(P, B):
    """Issue 240: two balls of one net, best-effort small supplies without a join (VA at B1 and B2), both on their common
    corner site (1, 2), B1's track along row C, B2's along row B (check.py's doc). -> which rows that state breaks in the
    window model and, with B2 held to that site and B1 to it or (1, 1), where the solution puts the two vias."""
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    E = B.ncol
    raw = {"B1": {"site": [1, 2], "layer": "L4"}, "B2": {"site": [1, 2], "layer": "L4"}}
    balls = {"B1": {"kind": "track", "layer": "L4", "nodes": [[c, 2] for c in range(1, E + 1)], "small": {"fixed": False},
                    "exit": {"side": "E"}},
             "B2": {"kind": "track", "layer": "L4", "nodes": [[c, 1] for c in range(1, E + 1)], "small": {"fixed": False},
                    "exit": {"side": "E"}}}
    win = {"side": "E", "balls": ["B1", "B2"], "box": [-1, E, 0, 3]}
    _, _, cur = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False, current=True)
    B.balls["B1"].sites, B.balls["B2"].sites = [(1, 2), (1, 1)], [(1, 2)]     # B2 has that site only, B1 one more
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
    return {"current_by_tag": cur["current"]["by_tag"], "status": info.get("status"), "solved": raw2 is not None,
            "laid": sorted(entries), "rows": info.get("one_ball"), "sites": {n: (raw2 or {}).get(n, {}).get("site") for n in ("B1", "B2")}}


def cross(P, B):
    """Issue 258: the crossing rows (window._cross_rows) on a model of four flow variables at one lattice point of the
    main array: two flows each through the point in two directions, all four worth 1. -> per case the rows added and
    the objective: crossing (W-E against N-S, two classes) one flow only; apart (W-N against E-S) both; one net (two
    released lines of GND, W-E against N-S) both."""
    from Tools.KiCadDesignTools.planning.fanout import model
    out = {}
    for name, fa, fb, ka, kb in (("cross", (6, 2), (0, 4), ("p", "x"), ("p", "y")),
                                 ("apart", (6, 0), (2, 4), ("p", "x"), ("p", "y")),
                                 ("one net", (6, 2), (0, 4), ("o", "A1"), ("o", "A2"))):
        M = model.Lp(P, "window")
        a1, a2, b1, b2 = (M.var(integer=True, gain=1.0) for _ in range(4))
        M.con([(a1, 1.0), (a2, -1.0)], 0.0, 0.0)
        M.con([(b1, 1.0), (b2, -1.0)], 0.0, 0.0)
        inc = {("L4", (3, 2)): {ka: [(a1, fa[0], 1), (a2, fa[1], -1)], kb: [(b1, fb[0], 1), (b2, fb[1], -1)]}}
        rows = window._cross_rows(M, B, inc)
        x, si = M.solve(30.0, 1, 1, 1e-6)
        out[name] = {"rows": rows, "objective": round(si.get("objective") or 0.0, 3)}
    return out


def more(P, B):
    """Issue 252: a part's more via (B.cap_fix "must" GND at (3, 1), VA's northern flank, A3's own via taken off it:
    model.more_vias_of) in the hand-made state's window ("C"; before issue 259 variant B): with [caps]
    more_vias the window holds it, so VA laid at 0.2 through the strip it flanks needs the southern flank (3, 2) empty;
    without the key the site is empty to the window and (3, 2) may keep its via. Issue 272: the record the windows
    measure (window.record) has the more via with the key, none without. -> per case VA's steps, the vias at
    (3, 1) / (3, 2) in the solution, the pins and the record's more vias."""
    out = {}
    for key in (False, True):
        P.caps["more_vias"] = key
        B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
        raw, balls = state(B)
        gone = next(n for n, r in raw.items() if r.get("site") == [3, 1])
        raw[gone] = {"site": None, "layer": None}
        B.cap_fix = {"must": {((3, 1), "GND")}, "closed": {}, "layer": None, "blocked": set()}
        win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}
        raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
        e = entries.get("B1") or {}
        rec = {"share": {}, "no_via": [], "assign": {"status": 0, "message": ""}}     # issue 272: what the windows judge
        R = window.record(P, B, {n: dict(r) for n, r in raw.items()}, got_of(B, balls), [], [], rec, {"passes": [rec]}, None)
        out["on" if key else "off"] = {"status": info.get("status"), "wide": e.get("wide"), "nodes": e.get("nodes"),
                                        "record_more": [[list(m_["site"]), m_["net"]] for m_ in R.get("more_vias") or []],
                                        "more": [list(s) for s in sorted(info.get("more_pins") or [])],
                                        "north": any(r_.get("site") == [3, 1] for r_ in (raw2 or {}).values()),
                                        "south": any(r_.get("site") == [3, 2] for r_ in (raw2 or {}).values())}
    P.caps["more_vias"] = False
    B.cap_fix = None
    return out


def rim(P, B):
    """Issue 252 (J1: A21 at J21's rim point): with small_window_lines a lane's rim point is among the points no other
    ball may use in a window (window.excl_points), and a lane the window released as it was keeps its points
    (window.released_own); without the key neither (as before). -> both for a row of the field and its rim point."""
    L = "L4"
    nodes = [(c, 1) for c in range(B.ncol - 2, B.ncol + 1)]
    out = {}
    for key in (False, True):
        pts = window.excl_points(B, L, nodes, key)
        out["on" if key else "off"] = {"rim_in": (B.ncol, 1) in pts, "inside_in": (B.ncol - 1, 1) in pts,
                                       "released_own": window.released_own(key, "B1", {"B1"})}
    return out


def frozen_signals(P, B):
    """Issue 299 (the review of PR #306): level 1's frozen signals in the window model, on the hand-made state with a third
    signal layer: the window moves ground vias to lay VA. bend: the sites it moved them to marked as beside a frozen
    bend (B._frozen "bend"), solved again: none of them taken. layer: S1 frozen on L3, where nothing of the window runs,
    in one strip a moved via narrowed, as many tracks (k) as the strip held before: solved again, the strip keeps its room.
    -> per case what the first solve moved and what is left wrong in the second."""
    from Tools.KiCadDesignTools.planning.fanout import data as data_
    B.cap_fix = None

    def solve(fz, more=None):
        B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
        B._frozen = fz
        raw, balls = state(B)
        if more:
            raw["F1"], balls["F1"] = more
        raw2, _, info = window.solve(P, B, raw, [], balls, {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}, limit=60.0, diag=False)
        sites = lambda r: {tuple(x["site"]) for x in (r or {}).values() if x.get("site")}
        return sites(raw), sites(raw2), info.get("status")
    rec = lambda **kw: dict({"balls": {}, "bend": set(), "lone": {}}, **kw)
    old, new, st = solve(None)
    out = {"status": st, "moved": sorted(new - old)}
    _, got, st = solve(rec(bend=new - old))
    out["bend"] = {"status": st, "taken": sorted(got & (new - old))}
    pick = None
    for e in B.edges("L3"):
        cp = B.caps("L3", B.flank("L3", *e)[1])
        n0, n1 = (data_.flank_count(B, "L3", e, s) for s in (old, new))
        if cp[n1] < cp[n0] and all(1 <= q[1] <= 3 for q in e):
            pick = pick or (e, cp, int(cp[n0]))
    if pick:
        e, cp, k = pick
        track = ({"site": [1, 6], "layer": "L3"}, {"kind": "signal", "layer": "L3", "nodes": [list(q) for q in e], "exit": None})
        _, got, st = solve(rec(balls={"F1": {"site": (1, 6), "layer": "L3", "nodes": list(e), "k": k}}, load={"L3": {e: k}}), track)
        out["layer"] = {"status": st, "strip": e, "tracks": k, "room": int(cp[data_.flank_count(B, "L3", e, got)])}
    B._frozen = None
    return out


LR_PATH = [[1, 2], [2, 2], [2, 3], [2, 4], [3, 4], [4, 4], [4, 3], [4, 2], [5, 2], [6, 2], [7, 2]]


def leave_return(P, B):
    """Issue 258: a track whose path leaves the window and comes back (check.py's doc: S1 at B1 on site (1, 2), its
    path along lattice row 2, down to row 4 for columns 2 to 4 and back, east to the rim; the box rows 1 to 3).
    -> grow_box with GROW and with 0; per mode (key off, key on in the box as given, key on in the grown box) the
    hand-over's error or S1's path after it."""
    from Tools.KiCadDesignTools.planning.fanout import product
    box = [-1, B.ncol, 1, 3]
    raw = {"B1": {"site": [1, 2], "layer": "L4"}}
    balls = {"B1": {"kind": "signal", "layer": "L4", "nodes": LR_PATH, "exit": {"side": "E"}}}
    g3, left3 = window.grow_box(B, balls, box)
    g0, left0 = window.grow_box(B, balls, box, grow=0)
    out = {"box": g3, "left": left3, "box0": g0, "left0": left0}
    for name, bx in (("kept", box), ("grown", g3)):         # (issue 259: the lines rule always; "off" went)
        B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
        B.cap_fix = None
        win = {"side": "E", "balls": [], "box": bx}
        raw2, entries, info = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False)
        res = {"status": info.get("status"), "segs": (info.get("frozen_out") or {}).get("segs")}
        if raw2 is not None:
            try:
                flows, sinks, start, lost, own, side, units, crossed = window.frozen_got(B, got_of(B, balls), balls,
                                                                                        info["frozen_out"], entries)
                for n, r in raw2.items():
                    B.balls[n]._site = tuple(r["site"])
                paths, _, _ = product.layer_paths(B, "L4", flows.get("L4", {}), sinks.get("L4", {}), start, own, side, {},
                                                  lambda n: raw2.get(n, {}).get("layer") == "L4")
                res["path"] = [list(q) for q in paths.get("B1", [])]
            except ValueError as ex:
                res["error"] = str(ex)
        out[name] = res
    return out


def retry(P, B):
    """Issue 258: blockers() of VA (B1) on the main hand-made state (with S1 / S2's tracks, and without them) and
    retry_trial()'s windows: S1 as a lane laid before the windows (a lane in the box), as a lane a window laid (a line
    of the window again, unlaid first), S2 as a line not laid (a line with its own box)."""
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls = state(B)
    with_ = window.blockers(B, raw, balls, "B1", "E")
    alone = window.blockers(B, raw, {"B1": balls["B1"]}, "B1", "E")
    B._small["balls"]["F2"] = {"layer": "L4", "nodes": [[c, 0] for c in range(0, B.ncol + 1)]}
    lane0 = window.blockers(B, raw, balls, "B1", "E")
    B._small["balls"] = {"F1": {"layer": "L4", "nodes": [[3, 5], [4, 5], [5, 5]]}}
    lane = window.retry_trial(B, "B1", "E", ["F1"], set(), {}, g=0)
    wl = window.retry_trial(B, "B1", "E", ["F1"], {"F1"}, {"F1": "E"}, g=0)
    line = window.retry_trial(B, "B1", "E", ["F2"], set(), {"F2": "E"}, g=0)
    wide = window.retry_trial(B, "B1", "E", [], set(), {})
    return {"with": with_, "alone": alone, "lane0": lane0, "lane": lane, "window_laid": wl, "line": line, "wide": wide}


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
    if len(sys.argv) > 2 and sys.argv[2] in ("cross", "retry", "leave_return", "more", "rim", "frozen_signals"):
        print(json.dumps(window.jsonable({"cross": cross, "retry": retry, "leave_return": leave_return, "more": more,
                                          "rim": rim, "frozen_signals": frozen_signals}[sys.argv[2]](P, B))))
        return
    if len(sys.argv) > 2 and sys.argv[2] == "one_ball":
        print(json.dumps(window.jsonable(one_ball(P, B))))
        return
    if len(sys.argv) > 2 and sys.argv[2] == "layers":
        print(json.dumps(window.jsonable(layers(P, B))))
        return
    if len(sys.argv) > 2 and sys.argv[2] == "shared":
        print(json.dumps(window.jsonable(shared(P, B))))
        return
    if len(sys.argv) > 2 and sys.argv[2] == "pairs":
        print(json.dumps(window.jsonable(pairs(P, B))))
        return
    out = {}
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls = state(B)
    win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}           # rows B to D: F1 / F2 enter from below
    _, _, cur = window.solve(P, B, raw, [], balls, win, limit=60.0, diag=False, current=True)
    out["current"] = {"n_broken": cur["current"]["n_broken"], "by_tag": cur["current"]["by_tag"]}      # (issue 259: "C")
    out["frozen"] = frozen(P, B)
    print(json.dumps(window.jsonable(out)))


if __name__ == "__main__":
    main()
