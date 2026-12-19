"""The solver half of the fanout_more benchmark (check.py), issue 252 [solve] plane_move: run in the solver Python.
    python -m Tools.KiCadDesignTools.tests.fanout_more.units <board dir>
A 5 x 5 array, GND all round a low-priority ball LX (C3) that may leave on L1 only; the high-priority result (by
hand) puts the GND vias on the eight lattice points round LX's four corners, none of them a corner of LX: no plane via
is in the count's present move set. Prints one JSON line: LX out of the low-priority count without the key and with
plane_move = "all"; level 3's batch (low_batch) with the count's list, with no list (issue 263: no via moves, LX in),
with a list that falls short (issue 263: every plane via free with the fewest moved, the floor's fall-back and the
short one's), batch 1 with the count's number held and stuck at its limit."""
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
    # issue 263: "none": no list (no back-off): level 3 moves no plane via, LX stays in; "fallback": a list that is not
    # enough (empty) with the count's number held (low_floor): every plane via free with the fewest moved; "short": the
    # same without the floor (no count on this result), batch 1 short of the count's number: the second fall-back
    ref0, cnt0 = B._count_ref, B._plane_count_out
    for name, narrow in (("narrow", "count"), ("none", None), ("fallback", set()), ("short", set())):
        B._plane_moved = set(out["moved"]) if narrow == "count" else narrow
        B._plane_full = False
        B._count_ref, B._plane_count_out = (None, 1) if name == "short" else (ref0, cnt0)
        for n in lows:
            B.balls[n].kind = "low"
        i0, t0 = len(model.SOLVES), sum(s["seconds"] for s in model.SOLVES)
        try:
            _, ctx = model.low_batch(P, B, raw, rec, kept, 60.0, finish=False)
        finally:
            for n in lows:
                B.balls[n].kind = "nc"
        r2 = ctx["raw2"] or {}
        out[name] = {"out": sorted(n for n in lows if (r2.get(n) or {}).get("layer")),
                     "full": bool(B._plane_full), "move": len(ctx["fixed"].get("move") or ()),
                     "moved": sorted(n for n in SITES if (r2.get(n) or {}).get("site") and r2[n]["site"] != SITES[n]),
                     "fewest": (ctx["info"] or {}).get("plane_fewest"), "list": sorted(B._plane_moved or []),
                     "solves": len(model.SOLVES) - i0, "seconds": round(sum(s["seconds"] for s in model.SOLVES) - t0, 1)}
    B._count_ref, B._plane_count_out = ref0, cnt0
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
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
