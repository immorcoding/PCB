"""Issue 247, by hand (in the solver's Python: numpy, scipy): the pieces of lanes = "choose" the synthetic array of
check.py does not pin down. Prints one JSON line (check.py compares it).

compete the placing model's step (C) on a hand-built model (model._place_lanes): two parts P1, P2, W1's only layout
        meets P1 (a row "at most one"), W2's meets nothing: the parts' count held, W1 none, W2 laid; with P1 not wanted
        (its weight 0) W1 and W2 laid
layer   model._lane_parts on a hand-built candidate: a layout on the parts' layer through an edge the part closes gets a
        row with it; one through another edge, or on another layer, none
yield2  issue 249, model._lanes_give with lanes = "choose" and the layouts kept (one by one): two best-effort lanes W1
        (nearer) and W2 near the lost ball Q1, Q1 back only without W2: W1 thinned, then released, each undone; W2
        thinned, then released: W2 alone given up, W1 kept, the trail in the record's "yield"
yield   model._lanes_give with a hand-built plan: a best-effort lane near a lost ball, the ball back only with the lane
        gone: thinned first (not enough), then released (at_once), the ball named; the required lane kept
"""
import collections, json, types

from Tools.KiCadDesignTools.planning.fanout import model


def compete(bad):
    P = types.SimpleNamespace(solve={"seed": 1, "threads": 1})
    out = {}
    for case, w1 in (("parts", 1.0), ("no P1", 0.0)):
        M = model.Lp()
        p1, p2 = M.var(integer=True), M.var(integer=True)
        y1, y2 = M.var(integer=True), M.var(integer=True)
        M.con([(p1, 1.0), (y1, 1.0)], -model.INF, 1.0)       # W1's layout meets P1
        M.lane_val = [(y1, 3.0), (y2, 2.0)]
        M.lane_groups = {1: [(y1, 3.0)], 2: [(y2, 2.0)]}
        M.lane_conf = {y1: {"parts": {"P1"}, "near": set(), "lanes": set()}, y2: {"parts": set(), "near": set(), "lanes": set()}}
        cv, keys = {"P1": p1, "P2": p2}, ["P1", "P2"]
        count = [(p1, w1), (p2, 1.0)]
        x0 = [1.0, 1.0, 0.0, 0.0] if w1 else [0.0, 1.0, 0.0, 0.0]
        best, rec = model._place_lanes(M, P, None, cv, keys, count, [], (x0, {}), 10.0, [])
        out[case] = [int(round(v)) for v in best[0]]
    if out["parts"] != [1, 1, 0, 1]:
        bad.append("compete: parts first %s (want P1, P2 placed, W1 none, W2 laid)" % out["parts"])
    if out["no P1"][2:] != [1, 1]:
        bad.append("compete: P1 not wanted %s (want W1 and W2 laid)" % out["no P1"])
    return out


def layer(bad):
    M = model.Lp()
    c = M.var(integer=True)
    ys = {k: M.var(integer=True) for k in ("through", "beside", "other layer")}
    e = ((2, 2), (3, 2))
    C = types.SimpleNamespace(layer="L4", cands=[{"centre": (0.0, 0.0), "edges": [e]}], _edge_ctx=({}, 0.65, 0.2, 0.2))
    B = types.SimpleNamespace(track=0.09, balls={"W1": types.SimpleNamespace(width=0.09)},
                              xy=lambda c_, r_: (c_ * 0.65, r_ * 0.65))
    items = {("through",): {"sites": {"W1": (2, 2)}, "edges": {"L4": {e, ((3, 2), (4, 2))}}},
             ("beside",): {"sites": {"W1": (2, 2)}, "edges": {"L4": {((2, 3), (3, 3))}}},
             ("other layer",): {"sites": {"W1": (2, 2)}, "edges": {"L3": {e}}}}
    n_ = model._lane_parts(M, B, C, {0: c}, items, {k: ys[k[0]] for k in items})
    rows = [(M.rows[i], M.cols[i]) for i in range(len(M.rows))]
    with_c = {col for r, col in rows if any(r2 == r and c2 == c for r2, c2 in rows)} - {c}
    if n_ != 1 or with_c != {ys["through"]}:
        bad.append("layer: %d rows, with the part %s" % (n_, sorted(k for k, v in ys.items() if v in with_c)))
    return n_


def yield_(bad):
    def ln(lead, nodes, under):
        return {"lead": lead, "joiner": None, "layer": "L4", "site": [1, 1], "nodes": nodes, "wide": [True] * (len(nodes) - 1),
                "beside": [[] for _ in nodes[1:]], "under": under, "mm": 0.65 * (len(nodes) - 1), "thin": 0, "thin_mm": 0.0,
                "free": under, "pars": []}
    fix = {"balls": {"W1": {"site": [1, 1], "layer": "L4", "nodes": [[1, 1], [2, 1], [3, 1]], "thin": 0, "wide": [True, True]},
                     "VS": {"site": [1, 3], "layer": "L4", "nodes": [[1, 3], [2, 3], [3, 3]], "thin": 0, "wide": [True, True]}},
           "on_lead": set(), "nodes": collections.defaultdict(set, {"L4": {(1, 1), (2, 1), (3, 1), (1, 3), (2, 3), (3, 3)}}),
           "strips": collections.defaultdict(set), "free": {(2, 1), (2, 3)}, "groups": {"W1": 1, "VS": 0}}
    R = {"groups": [{"balls": ["VS"], "must": True, "lanes": [ln("VS", [[1, 3], [2, 3], [3, 3]], [[2, 3]])]},
                    {"balls": ["W1"], "must": False, "lanes": [ln("W1", [[1, 1], [2, 1], [3, 1]], [[2, 1]])], "choice": 0}],
         "released": []}
    B = types.SimpleNamespace(balls={"W1": types.SimpleNamespace(must=False, c=1, r=1), "VS": types.SimpleNamespace(must=True, c=1, r=3),
                                     "Q1": types.SimpleNamespace(must=False, c=2, r=2)}, _small=fix, _lane_record=R)
    tests = []

    def test(X):
        tests.append(("W1" in fix["balls"], list(fix["balls"]["W1"]["wide"]) if "W1" in fix["balls"] else None))
        return "W1" not in fix["balls"]
    P = types.SimpleNamespace(solve={"lanes": "choose"})
    back = model._lanes_give(P, B, ["Q1"], test, "a low-priority ball lost", budget=60.0, key="_t", at_once=True)
    if back != ["Q1"] or "W1" in fix["balls"] or "VS" not in fix["balls"] or [r["balls"] for r in R["released"]] != [["W1"]] \
            or len(tests) != 2 or tests[0][0] is not True:
        bad.append("yield: back %s, tests %s, released %s, VS kept %s" % (back, tests, R["released"], "VS" in fix["balls"]))
    return tests


def yield2(bad):
    def ln(lead, nodes, under):
        return {"lead": lead, "joiner": None, "layer": "L4", "site": [nodes[0][0], nodes[0][1]], "nodes": nodes,
                "wide": [True] * (len(nodes) - 1), "beside": [[] for _ in nodes[1:]], "under": under,
                "mm": 0.65 * (len(nodes) - 1), "thin": 0, "thin_mm": 0.0, "free": under, "pars": []}
    l1, l2 = [[2, 1], [3, 1], [4, 1]], [[2, 3], [3, 3], [4, 3]]
    fix = {"balls": {"W1": {"site": [2, 1], "layer": "L4", "nodes": l1, "thin": 0, "wide": [True, True]},
                     "W2": {"site": [2, 3], "layer": "L4", "nodes": l2, "thin": 0, "wide": [True, True]}},
           "on_lead": set(), "nodes": collections.defaultdict(set, {"L4": {tuple(q) for q in l1 + l2}}),
           "strips": collections.defaultdict(set), "free": {(3, 1), (3, 3)}, "groups": {"W1": 1, "W2": 2}}
    R = {"groups": [{"balls": ["W1"], "must": False, "lanes": [ln("W1", l1, [[3, 1]])], "choice": 0},
                    {"balls": ["W2"], "must": False, "lanes": [ln("W2", l2, [[3, 3]])], "choice": 0}], "released": []}
    bl = lambda c, r, must=False, small=True: types.SimpleNamespace(must=must, c=c, r=r, small=small, sites=[(c, r)], layers=["L4"])
    B = types.SimpleNamespace(balls={"W1": bl(2, 1), "W2": bl(2, 3), "Q1": bl(2, 2, small=False)}, _small=fix, _lane_record=R,
                              layers=["L1", "L4"], pad_layer="L1", feed=lambda L, s_: [(s_[0], s_[1])],
                              _lane_layouts={"best": {}, "groups": {1: {"balls": ["W1"], "width": 0.2}, 2: {"balls": ["W2"], "width": 0.2}}})
    P = types.SimpleNamespace(solve={"lanes": "choose"})
    back = model._lanes_give(P, B, ["Q1"], lambda X: "W2" not in fix["balls"], "a low-priority ball lost",
                             budget=600.0, key="_t2", at_once=True)
    y = (R.get("yield") or [{}])[0]
    if back != ["Q1"] or "W1" not in fix["balls"] or "W2" in fix["balls"] or y.get("how") != "released alone" \
            or [r["balls"] for r in R["released"]] != [["W2"]]:
        bad.append("yield2: back %s, W1 kept %s, released %s, yield %s" % (back, "W1" in fix["balls"], R["released"], y))
    return {"how": y.get("how"), "counts": y.get("counts"), "trail": [(t["try"], t["groups"], t["back"]) for t in y.get("trail", [])]}


def yield3(bad):
    """Issue 249 fix 1: a lost ball no lane holds (the count never has it out): every near group released at once, then
    every one within twice the reach, two counts, nothing more tried, nothing released; a third group farther than that
    never touched."""
    def ln(lead, nodes):
        return {"lead": lead, "joiner": None, "layer": "L4", "site": list(nodes[0]), "nodes": nodes,
                "wide": [True] * (len(nodes) - 1), "beside": [[] for _ in nodes[1:]], "under": [], "mm": 0.65 * (len(nodes) - 1),
                "thin": 0, "thin_mm": 0.0, "free": [], "pars": []}
    ls = {"W1": [[2, 1], [3, 1]], "W2": [[2, 6], [3, 6]], "W3": [[2, 9], [3, 9]], "W4": [[2, 30], [3, 30]]}
    fix = {"balls": {n: {"site": l_[0], "layer": "L4", "nodes": l_, "thin": 0, "wide": [True]} for n, l_ in ls.items()},
           "on_lead": set(), "nodes": collections.defaultdict(set, {"L4": {tuple(q) for l_ in ls.values() for q in l_}}),
           "strips": collections.defaultdict(set), "free": set(), "groups": {"W1": 1, "W2": 2, "W3": 3, "W4": 4}}
    R = {"groups": [{"balls": [n], "must": False, "lanes": [ln(n, l_)], "choice": 0} for n, l_ in ls.items()], "released": []}
    bl = lambda c, r, small=True: types.SimpleNamespace(must=False, c=c, r=r, small=small, sites=[(c, r)], layers=["L4"])
    B = types.SimpleNamespace(balls={"W1": bl(2, 1), "W2": bl(2, 6), "W3": bl(2, 9), "W4": bl(2, 30), "Q1": bl(2, 2, small=False)},
                              _small=fix, _lane_record=R, layers=["L1", "L4"], pad_layer="L1", feed=lambda L, s_: [(s_[0], s_[1])],
                              _lane_layouts={"best": {}, "groups": {k: {"balls": [n], "width": 0.2} for n, k in fix["groups"].items()}})
    P = types.SimpleNamespace(solve={"lanes": "choose"})
    seen = []
    back = model._lanes_give(P, B, ["Q1"], lambda X: (seen.append(sorted(fix["balls"])), False)[1], "a low-priority ball lost",
                             budget=600.0, key="_t3", at_once=True)
    y = (R.get("yield") or [{}])[0]
    if back or sorted(fix["balls"]) != ["W1", "W2", "W3", "W4"] or R["released"] or y.get("counts") != 2 \
            or [t["try"] for t in y.get("trail", [])] != ["released all near", "released all within 8"] or seen != [["W3", "W4"], ["W4"]]:
        bad.append("yield3: back %s, kept %s, released %s, counted with %s, yield %s" % (back, sorted(fix["balls"]), R["released"], seen, y))
    return {"counts": y.get("counts"), "trail": [(t["try"], t["groups"], t["back"]) for t in y.get("trail", [])]}


def budget(bad):
    """Issue 249 fix 1: the parts' back-off rounds leave the lanes' give-way seconds out of their budget with lanes =
    "choose" (model._lane_give_seconds), not otherwise."""
    B = types.SimpleNamespace(_lane_gave={"seconds": 30.0}, _lane_gave_low={"seconds": 450.0})
    got = {m: model._lane_give_seconds(types.SimpleNamespace(solve={"lanes": m}), B) for m in ("choose", "must")}
    got["choose, nothing given"] = model._lane_give_seconds(types.SimpleNamespace(solve={"lanes": "choose"}), types.SimpleNamespace())
    if got != {"choose": 480.0, "must": 0.0, "choose, nothing given": 0.0}:
        bad.append("budget: %s" % got)
    return got


def choice(bad):
    """Issue 251: the low-priority count's lanes' choice (model._lane_ind) on a hand-built model: lane A (5.2 mm) blocks a
    low-priority pair unless released, lane B (4.0 mm) blocks ball Q unless thin or released, lane C (3.0 mm) blocks
    nothing: the count first (3 out), then A released, B only thin, C full."""
    P = types.SimpleNamespace(solve={"seed": 1, "threads": 1})
    M = model.Lp(P)
    spec = {1: {"value": 5.2}, 2: {"value": 4.0}, 3: {"value": 3.0}}
    LI = model._lane_ind(M, {"spec": spec, "count": True})
    p = M.var(integer=True, gain=2.0)                        # the pair, one unit of two balls
    q = M.var(integer=True, gain=1.0)
    M.con([(p, 1.0), (LI[1][2], -1.0)], -model.INF, 0.0)     # the pair only with A released
    M.con([(q, 1.0), (LI[2][1], -1.0), (LI[2][2], -1.0)], -model.INF, 0.0)     # Q with B thin or released
    x, info = M.solve(10.0, 1, 1, 0.01)
    st = {g: ("full" if x[f] > 0.5 else "thin" if x[h] > 0.5 else "released") for g, (f, h, r) in LI.items()}
    out = {"out": int(round(2 * x[p] + x[q])), "state": st}
    if out != {"out": 3, "state": {1: "released", 2: "thin", 3: "full"}}:
        bad.append("choice: %s" % out)
    return out


def states(bad):
    """Issue 251: model._lane_states (the plan with each lane at a state, the plan's free sites only less what the changed
    lanes alone kept) and model._states_now on a hand-built plan of two best-effort lanes."""
    def ln(lead, nodes, under, beside):
        return {"lead": lead, "joiner": None, "layer": "L4", "site": list(nodes[0]), "nodes": nodes, "wide": [True] * (len(nodes) - 1),
                "beside": beside, "under": under, "mm": 0.65 * (len(nodes) - 1), "thin": 0, "thin_mm": 0.0, "free": under, "pars": []}
    l1, l2 = [[2, 1], [3, 1], [4, 1]], [[2, 3], [3, 3], [4, 3]]
    fix = {"balls": {"W1": {"site": [2, 1], "layer": "L4", "nodes": l1, "thin": 0, "wide": [True, True]},
                     "W2": {"site": [2, 3], "layer": "L4", "nodes": l2, "thin": 0, "wide": [True, True]}},
           "on_lead": set(), "nodes": collections.defaultdict(set, {"L4": {tuple(q) for q in l1 + l2}}),
           "strips": collections.defaultdict(set), "groups": {"W1": 1, "W2": 2},
           "free": {(3, 0), (3, 1), (3, 2), (3, 3), (3, 4), (9, 9)}}          # (9, 9): kept by the plan, no lane's
    R = {"groups": [{"balls": ["W1"], "must": False, "choice": 0, "lanes": [ln("W1", l1, [[3, 1]], [[[3, 0], [3, 2]], []])]},
                    {"balls": ["W2"], "must": False, "choice": 0, "lanes": [ln("W2", l2, [[3, 3]], [[[3, 2], [3, 4]], []])]}],
         "released": []}
    bl = lambda c, r: types.SimpleNamespace(must=False, c=c, r=r, small=True, sites=[(c, r)], layers=["L4"], lane_weight=1.0)
    B = types.SimpleNamespace(balls={"W1": bl(2, 1), "W2": bl(2, 3)}, _small=fix, _lane_record=R)
    spec, base = model.lane_ind_spec(B, fix, R)
    f1, R1 = model._lane_states(B, (fix, R), spec, {1: "released", 2: "thin"})
    B._small = f1
    got = {"spec": sorted(g["ball"] for g in spec.values()), "base_free": sorted(base["free"]),
           "free": sorted(f1["free"]), "now": model._states_now(B, spec)}
    want = {"spec": ["W1", "W2"], "base_free": [(9, 9)], "free": [(3, 3), (9, 9)],
            "now": {1: "released", 2: "thin"}}
    if got != want:
        bad.append("states: %s (want %s)" % (got, want))
    return {k: (v if k != "now" else {str(g): s for g, s in v.items()}) for k, v in got.items()}


def handover(bad):
    """Issue 251 (4a): window.frozen_got: a track the window lays again whose old way out of the box comes back into it
    (and through the window's new line) is no old way out: the hand-over refuses (ValueError); with the same old way
    staying outside, it is taken."""
    from Tools.KiCadDesignTools.planning.fanout import window
    rim = lambda L, q: ["E"] if q[0] == 10 else []
    B = types.SimpleNamespace(balls={"T": types.SimpleNamespace(cls=0), "W": types.SimpleNamespace(cls=0)}, rim_sides=rim)
    res = {}
    for case, old in (("comes back", [(3, 1), (2, 1), (2, 2), (2, 3), (3, 3), (4, 3), (5, 3), (6, 3), (7, 3), (8, 3), (9, 3), (10, 3)]),
                      ("stays out", [(3, 1), (2, 1), (2, 0), (1, 0)])):
        fl = [[list(a), list(b), 1] for a, b in zip(old, old[1:])]
        sk = [[list(old[-1]), 1]] if rim("L4", old[-1]) else []
        prev = ({"L4": {"0": fl}}, {"L4": {"0": sk}}, {"T": list(old[0])}, [], {}, {}, {}, [])
        out = {"box": [3, 10, 0, 5], "relaid": ["T"], "pass": {}, "cls": {}, "ends": {("L4", "0"): {(3, 1): 1}}, "starts": {},
               "units": {}}
        entries = {"W": {"layer": "L4", "nodes": [[5, 4], [5, 3], [6, 3], [7, 3], [8, 3], [9, 3], [10, 3]]}} if case == "comes back" else {}
        try:
            window.frozen_got(B, prev, {"T": {"layer": "L4", "nodes": [list(q) for q in old]}}, out, entries)
            res[case] = "taken"
        except ValueError as ex:
            res[case] = "refused: " + str(ex)[:60]
    if not res["comes back"].startswith("refused") or res["stays out"] != "taken":
        bad.append("handover: %s" % res)
    return res


def refill_high(bad):
    """issue 252 (J7): the refill after level 3 laid a small supply's lane (raw: its lane's site); a later level 3 (the
    cells rounds) starts from raw_high: model._refill_to_high carries the refilled site over, a high-priority ball's
    entry and an unchanged one stay."""
    ball = lambda small: types.SimpleNamespace(small=small)
    B = types.SimpleNamespace(balls={"U22": ball(True), "V21": ball(True), "S1": ball(False)})
    raw_high = {"U22": {"site": [22, 16], "layer": "L4"}, "V21": {"site": [21, 17], "layer": "L4"}, "S1": {"site": [1, 1], "layer": "L6"}}
    raw = {"U22": {"site": [22, 17], "layer": "L4"}, "V21": {"site": [21, 17], "layer": "L4"}, "S1": {"site": [2, 2], "layer": "L6"}}
    got = model._refill_to_high(B, raw, raw_high)
    if got != ["U22"] or raw_high["U22"] != {"site": [22, 17], "layer": "L4"} or raw_high["S1"]["site"] != [1, 1]:
        bad.append("refill_high: %s %s" % (got, raw_high))
    return got


def main():
    bad = []
    out = {"compete": compete(bad), "layer": layer(bad), "yield": [list(t) if isinstance(t, tuple) else t for t in yield_(bad)],
           "yield2": yield2(bad), "yield3": yield3(bad), "budget": budget(bad), "choice": choice(bad), "states": states(bad),
           "handover": handover(bad), "refill_high": refill_high(bad), "bad": bad}
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
