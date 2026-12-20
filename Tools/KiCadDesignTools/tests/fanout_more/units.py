"""The solver half of the fanout_more benchmark (check.py), issue 252 [solve] plane_move: run in the solver Python.
    python -m Tools.KiCadDesignTools.tests.fanout_more.units <board dir>
A 5 x 5 array, GND all round a low-priority ball LX (C3) that may leave on L1 only; the high-priority result (by
hand) puts the GND vias on the eight lattice points round LX's four corners, none of them a corner of LX: no plane via
is in the count's present move set. Prints one JSON line: LX out of the low-priority count without the key and with
plane_move = "all"; issue 263: way b (no list, every plane via free) with the sites the free moves took marked as a
pair unit's way (assign info unit_keep): no plane via moves onto one of them."""
import json, sys

from Tools.KiCadDesignTools.planning.fanout import data, model

SITES = {"A1": [0, 0], "A2": [1, 0], "A3": [3, 0], "A4": [4, 0], "A5": [5, 0], "B1": [0, 1], "B2": [1, 1], "B3": [2, 1],
         "B4": [3, 1], "B5": [5, 1], "C1": [0, 2], "C2": [1, 2], "C4": [4, 2], "C5": [5, 2], "D1": [0, 3], "D2": [1, 3],
         "D3": [2, 4], "D4": [4, 3], "D5": [5, 3], "E1": [0, 5], "E2": [1, 5], "E3": [2, 5], "E4": [3, 4], "E5": [5, 5]}


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
    raw = {n: {"site": SITES[n], "layer": None} for n in SITES}
    lows = [n for n, b in B.balls.items() if b.kind == "low"]
    B._lows = lows
    for n in lows:
        B.balls[n].kind = "nc"
    out = {}
    for key in (None, "all"):
        P.solve["plane_move"] = key
        got = model._low_count(P, B, 1, 60.0, set(SITES), None, raw, [])
        out["all" if key else "off"] = sorted(got or [])
    # issue 252, the narrow set: the all-out count's fewest moved plane vias, level 3's batch with them, and its fall-back
    out["moved"] = sorted(getattr(B, "_plane_moved", None) or [])
    out["moved_stat"] = (B._low_stats[-1] or {}).get("moved")
    rec = {"share": 1, "ties": [], "assign": {"coupled": []}}
    kept = {"placed": set(SITES), "plan": None}
    for name, narrow in (("narrow", None), ("fallback", set())):
        if narrow is not None:
            B._plane_moved = narrow
        B._plane_full = False
        for n in lows:
            B.balls[n].kind = "low"
        try:
            _, ctx = model.low_batch(P, B, raw, rec, kept, 60.0, finish=False)
        finally:
            for n in lows:
                B.balls[n].kind = "nc"
        out[name] = {"out": sorted(n for n in lows if ((ctx["raw2"] or {}).get(n) or {}).get("layer")),
                     "full": bool(B._plane_full), "move": len(ctx["fixed"].get("move") or ())}
    # issue 252, batch 1 holds the count's number: a row (low_floor) on the same high-priority result; and when batch 1
    # stops at its limit with nothing, the count's own assignment is taken
    B._plane_moved, B._plane_full = set(out["moved"]), False
    o_assign = model.assign

    def stuck(*a, **k):                                      # batch 1 at a tiny limit: nothing found, not proven
        fx = a[7] if len(a) > 7 else k.get("fixed")
        if fx is not None and fx.get("low_floor") is not None and not fx.get("min_move") and not fx.get("zero"):
            return None, {"status": 1, "message": "time limit (test)", "seconds": 0.0}
        return o_assign(*a, **k)
    for name, patch in (("floor", None), ("stuck", stuck)):
        for n in lows:
            B.balls[n].kind = "low"
        model.assign = patch or o_assign
        try:
            _, ctx = model.low_batch(P, B, raw, rec, kept, 60.0, finish=False)
        finally:
            model.assign = o_assign
            for n in lows:
                B.balls[n].kind = "nc"
        out[name] = {"out": sorted(n for n in lows if ((ctx["raw2"] or {}).get(n) or {}).get("layer")),
                     "floor": (ctx["info"] or {}).get("floor"), "taken": (ctx["info"] or {}).get("taken")}
    # issue 263, the constraint: way b (model.PLANE_NEED_LIST False: no list, every plane via free), no count to hold.
    # "free": LX out by moving GND vias; "ban": the same with the empty sites those moves took marked as a pair unit's
    # way (as the high-priority level's assign info unit_keep has them): no plane via moves onto one of them
    model.PLANE_NEED_LIST = False
    B._plane_moved, B._plane_full, B._count_ref, B._plane_count_out = None, False, None, None
    held = {tuple(s) for s in SITES.values()}
    for name in ("free", "ban"):
        rec_ = dict(rec, assign=dict(rec["assign"]))
        if name == "ban":
            rec_["assign"]["unit_keep"] = {"sites": [[s, "P"] for s in out["free"]["banned"]], "pad_edges": [], "pad_nodes": []}
        for n in lows:
            B.balls[n].kind = "low"
        try:
            _, ctx = model.low_batch(P, B, raw, rec_, kept, 60.0, finish=False)
        finally:
            for n in lows:
                B.balls[n].kind = "nc"
        r2 = ctx["raw2"] or {}
        to = {n: r2[n]["site"] for n in SITES if (r2.get(n) or {}).get("site") and r2[n]["site"] != SITES[n]}
        out[name] = {"out": sorted(n for n in lows if (r2.get(n) or {}).get("layer")), "to": to,
                     "banned": sorted({tuple(s) for s in to.values()} - held), "ban": sorted((ctx["fixed"].get("unit_ban") or {}).get("sites", {}))}
    # issue 270, the exemption: B3's GND via put on LX's corner (2, 2), its other sites marked as a pair unit's way. In
    # level 3's strict count (stage "level 3") B3 is exempt from the ban and the record's coupled units are held hard;
    # in a back-off count (stage "back-off") it is banned as before. No solve: the count's model is caught at assign
    rawc = {n: dict(r) for n, r in raw.items()}
    rawc["B3"]["site"] = [2, 2]
    keep = {"sites": [[list(s), "P"] for s in B.balls["B3"].sites if tuple(s) != (2, 2)], "pad_edges": [], "pad_nodes": []}
    for n in lows:
        B.balls[n].kind = "low"
    out["exempt"] = {}
    for mode in (True, False):
        b_ = model._unit_ban(P, B, keep, rawc, {"B3", "B2"}, corner_free=mode)
        out["exempt"]["level 3" if mode else "back-off"] = {"exempt": sorted(b_["exempt"]), "banned": sorted(b_["balls"])}
    for n in lows:
        B.balls[n].kind = "nc"
    B._unit_keep, B._unit_coupled, B._plane_moved = keep, [["X1", "X2"]], set()
    o_assign, unk, seen = model.assign, P.solve.get("unknown", "stop"), {}

    def catch(*a, **k):                                      # the count's model as built, not solved
        fx = a[7] if len(a) > 7 else k.get("fixed")
        seen.setdefault("fixed", fx)
        return None, {"status": 1, "message": "caught (test)", "seconds": 0.0}
    P.solve["unknown"] = "go"
    for stage in ("level 3", "back-off"):
        seen.clear()
        model.assign = catch
        try:
            model._low_count(P, B, 1, 60.0, set(SITES), None, rawc, [], stage=stage, retry=False)
        finally:
            model.assign = o_assign
        fx = seen.get("fixed") or {}
        ub = fx.get("unit_ban") or {}
        out["exempt"][stage + " count"] = {"exempt": sorted(ub.get("exempt") or []), "B3 banned": "B3" in (ub.get("balls") or ()),
                                           "coupled": fx.get("coupled"), "B3 free": "B3" in (fx.get("move") or ())}
    P.solve["unknown"] = unk
    B._unit_keep, B._unit_coupled = None, []
    model.PLANE_NEED_LIST = True
    # issue 275: the all-out count's fewest-moved solve is the back-off's only: level 3's own strict count (stage
    # "level 3", a back-off list there) asks none and keeps its own moved vias as the list
    P.solve["plane_move"] = "all"
    asked = {}

    def count_mm(*a, **k):
        fx = a[7] if len(a) > 7 else k.get("fixed")
        if fx is not None and fx.get("min_move"):
            asked[stage_] += 1
        return o_assign(*a, **k)
    for stage_ in ("level 3", "back-off"):
        asked[stage_] = 0
        B._plane_moved, B._plane_full, B._low_stats = set(out["moved"]), False, []
        model.assign = count_mm
        try:
            got = model._low_count(P, B, 1, 60.0, set(SITES), None, raw, [], stage=stage_)
        finally:
            model.assign = o_assign
        st_ = (B._low_stats or [{}])[-1].get("moved") or {}
        out.setdefault("min_move", {})[stage_] = {"asked": asked[stage_], "out": sorted(got or []), "solved": st_.get("solved"),
                                                  "list": len(B._plane_moved or ()), "count": st_.get("count")}
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
