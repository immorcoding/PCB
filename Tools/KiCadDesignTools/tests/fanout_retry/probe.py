"""The cases of tests/fanout_retry, run in the solver's Python (model.py needs scipy): model.assign replaced by a stand-in
that answers by the limit it is given, so that "nothing in its time" is forced without a real solve. Prints one JSON
line: the results."""
import json, types

from Tools.KiCadDesignTools.planning.fanout import data, model

calls = []


def stand_in(answers):
    """model.assign as a stand-in: the i-th call gets answers[i] ((raw, info) or None for nothing)."""
    def assign(P, B, share, placed, limit, capacity, plan=None, fixed=None, **kw):
        if fixed is not None and fixed.get("min_move"):     # issue 252 / 259: the all-out count's fewest moved plane vias
            return None, {"status": 1, "message": "time limit", "seconds": limit, "vars": 1, "cons": 1}   # (not this test's)
        calls.append(round(limit, 3))
        a = answers[len(calls) - 1]
        if a is None:
            return None, {"status": 1, "message": "time limit", "seconds": limit, "vars": 1, "cons": 1}
        return a
    return assign


def board(kinds):
    B = types.SimpleNamespace(ref="U9", balls={n: types.SimpleNamespace(kind=k, r=0, c=i) for i, (n, k) in enumerate(kinds.items())},
                              pairs=[], pair_cls={})      # (issue 259: the low-priority count's own freedom, _pair_room, always)
    B._lows = [n for n, k in kinds.items() if k == "nc"]
    return B


out = {}
model._need_room = lambda B, raw: {}
# 1. the low-priority count: nothing at the limit, the retry (4 x) finds it
calls.clear()
model.assign = stand_in([None, ({"G1": {"layer": "L1", "site": [1, 1]}}, {"status": 0})])
P = types.SimpleNamespace(solve={"unknown": "stop"})
B = board({"G1": "nc"})
out["retry"] = {"got": sorted(model._low_count(P, B, 2, 0.01, [], None, {}, [])), "limits": list(calls)}
# 2. nothing at the limit nor at 4 x: the assign step stops, naming the solve
calls.clear()
model.assign = stand_in([None, None])
try:
    model._low_count(P, board({"G1": "nc"}), 2, 0.01, [], None, {}, [])
    out["stop"] = None
except data.FanError as e:
    out["stop"] = {"limits": list(calls), "named": "_low_count" in str(e), "text": str(e)[:120]}
# 3. the same with [solve] unknown = "go": None, said on the BGA
calls.clear()
model.assign = stand_in([None, None])
B = board({"G1": "nc"})
r = model._low_count(types.SimpleNamespace(solve={"unknown": "go"}), B, 2, 0.01, [], None, {}, [])
out["go"] = {"got": r, "unknown": getattr(B, "_low_unknown", False), "limits": list(calls)}
# 5. issue 232 round 3: the count stopped at its limit with a poor answer (not proven): once more, the better kept
calls.clear()
lim1 = ({"G1": {"layer": "L1", "site": [1, 1]}, "G2": {"layer": None}}, {"status": 1, "seconds": 0.01})
lim2 = ({"G1": {"layer": "L1", "site": [1, 1]}, "G2": {"layer": "L4", "site": [2, 2]}}, {"status": 0, "seconds": 0.02})
model.assign = stand_in([lim1, lim2])
P = types.SimpleNamespace(solve={"unknown": "stop"})
B = board({"G1": "nc", "G2": "nc"})
got5 = model._low_count(P, B, 2, 0.01, [], None, {}, [])
out["limited"] = {"got": sorted(got5), "limits": list(calls), "proven": B._low_stats[-1]["proven"]}
# 6. stopped at both limits without proof: the assign step stops, naming the solve
calls.clear()
model.assign = stand_in([lim1, lim1])
try:
    model._low_count(P, board({"G1": "nc", "G2": "nc"}), 2, 0.01, [], None, {}, [])
    out["limited_stop"] = None
except data.FanError as e:
    out["limited_stop"] = {"limits": list(calls), "named": "_low_count" in str(e) and "without proving" in str(e)}
# 4. the low-priority level stopped at its limit with a gap: once more, the better answer kept and recorded
calls.clear()
model._low_room = lambda P, B, raw, lows: ({}, [])
model._pair_room = lambda B, raw: {}
first = ({"G1": {"layer": "L1", "site": [1, 1]}, "G2": {"layer": None}}, {"status": 1, "message": "time limit", "seconds": 0.01,
                                                                          "vars": 1, "cons": 1, "bound_out": 2})
second = ({"G1": {"layer": "L1", "site": [1, 1]}, "G2": {"layer": "L4", "site": [2, 2]}}, {"status": 0, "message": "optimal",
                                                                                          "seconds": 0.04, "vars": 1, "cons": 1, "bound_out": 2})
model.assign = stand_in([first, second])
B = board({"G1": "low", "G2": "low"})
P = types.SimpleNamespace(solve={"unknown": "stop"}, cost={"tie_gain": 0, "layer": None, "ring": None})
raw, lev = model.low_batch(P, B, {}, {"ties": [], "assign": {"coupled": []}, "share": 2}, {"placed": [], "plan": None}, 0.01)
out["level"] = {"out": lev["out"], "status": lev["status"], "retry": lev.get("retry"), "limits": list(calls)}
print(json.dumps(out))
