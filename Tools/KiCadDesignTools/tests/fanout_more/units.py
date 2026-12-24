"""The solver half of the fanout_more benchmark (check.py), issue 252 [solve] plane_move: run in the solver Python.
    python -m Tools.KiCadDesignTools.tests.fanout_more.units <board dir>
A 5 x 5 array, GND all round a low-priority ball LX (C3) that may leave on L1 only; the high-priority result (by
hand) puts the GND vias on the eight lattice points round LX's four corners, none of them a corner of LX: no plane via
is in the count's present move set. Prints one JSON line: LX out of the low-priority count without the key and with
plane_move = "all", level 3's batches with the count's list, and who asks the fewest-moved solve."""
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
