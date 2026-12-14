"""The solver half of the fanout_window benchmark (check.py): run in the solver Python (scipy) through core.heavy.
    python -m Tools.KiCadDesignTools.tests.fanout_window.case <board dir>
Prints one JSON line: per variant the window model's record on the hand-made state (check.py's doc)."""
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
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant="C", limit=60.0, diag=False)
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
    _, _, cur = window.solve(P, B, raw, [], dict(balls, C1=good), win, variant="C", limit=60.0, diag=False,
                             current={"C1": ("L4", bad["nodes"])}, units0=units0)
    raw2, entries, info = window.solve(P, B, raw, [], dict(balls, C1=good), win, variant="C", limit=60.0, diag=False, units0=units0)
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
    _, _, cur = window.solve(P, B, raw, [], balls, win, variant="C", limit=60.0, diag=False, current=True)
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant="C", limit=60.0, diag=False)
    return {"status": info.get("status"), "solved": raw2 is not None, "laid": sorted(entries),
            "current_by_tag": cur["current"]["by_tag"], "must": (info.get("step7") or {}).get("must"),
            "at02": (info.get("at02_model_mm") or {}).get("B1")}


def layers(P, B):
    """Issue 235 step 8: VA's entry lists L4 and L3, prefer L4 (the assignment's layer); variant "A" on the hand-made
    state: row B has vias on both flanks, row C is S1's on L4, so the window lays VA at 0.2 along row C on L3."""
    B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
    B.cap_fix = None
    raw, balls = state(B)
    win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant="A", limit=60.0, diag=False)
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
    _, _, cur = window.solve(P, B, raw, [], balls, win, variant="C", limit=60.0, diag=False, current=True)
    B.balls["B1"].sites, B.balls["B2"].sites = [(1, 2), (1, 1)], [(1, 2)]     # B2 has that site only, B1 one more
    raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant="C", limit=60.0, diag=False)
    return {"current_by_tag": cur["current"]["by_tag"], "status": info.get("status"), "solved": raw2 is not None,
            "laid": sorted(entries), "rows": info.get("one_ball"), "sites": {n: (raw2 or {}).get(n, {}).get("site") for n in ("B1", "B2")}}


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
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
    for variant in ("B", "A"):
        B._small = {"balls": {}, "nodes": collections.defaultdict(set), "strips": collections.defaultdict(set), "free": set()}
        B.cap_fix = None
        raw, balls = state(B)
        win = {"side": "E", "balls": ["B1"], "box": [-1, B.ncol, 1, 3]}       # rows B to D: F1 / F2 enter from below
        _, _, cur = window.solve(P, B, raw, [], balls, win, variant=variant, limit=60.0, diag=False, current=True)
        raw2, entries, info = window.solve(P, B, raw, [], balls, win, variant=variant, limit=60.0, diag=False)
        e = entries.get("B1") or {}
        out[variant] = {"current_broken": cur["current"]["n_broken"], "status": info.get("status"), "laid": sorted(entries),
                        "released": info.get("released"), "moved": info.get("moved"), "wide": e.get("wide"),
                        "nodes": e.get("nodes"), "at02": (info.get("at02_model_mm") or {}).get("B1"), "vars": info.get("vars"),
                        "new_sites": info.get("new_sites"), "same": raw2 == raw if raw2 is not None else None}
    out["frozen"] = frozen(P, B)
    print(json.dumps(window.jsonable(out)))


if __name__ == "__main__":
    main()
