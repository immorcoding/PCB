"""The cases of tests/fanout_same, run in the solver's Python (model.py needs scipy). Prints one JSON line: the results."""
import json, types

import numpy as np

from Tools.KiCadDesignTools.planning.fanout import data, model

real, calls = model._milp, []


def counted(*a, **k):
    calls.append(1)
    return real(*a, **k)


model._milp = counted
INF = float("inf")


def knapsack(room=10.0, limit="seconds"):
    """max 5a + 4b + 3c, 6a + 5b + 4c <= room."""
    P = types.SimpleNamespace(solve={"limit": limit, "node_rate": None})
    M = model.Lp(P)
    v = [M.var(integer=True, gain=g) for g in (5.0, 4.0, 3.0)]
    M.con(list(zip(v, (6.0, 5.0, 4.0))), -INF, room)
    return M


def run(M, limit=5.0, seed=1):
    n = len(calls)
    x, info = M.solve(limit, seed, 1, 0.0, hard=False)
    return {"x": None if x is None else [round(float(q)) for q in x], "status": info["status"], "solver": len(calls) - n,
            "objective": info.get("objective"), "nodes": M.last_nodes, "bound": M.last_bound}, x


out = {}
a, xa = run(knapsack())
xa[:] = 7.0                                                  # a caller writing into its solution
b, _ = run(knapsack())
out["again"] = {"first": a, "second": b, "recorded": len(model.SOLVES)}
out["other"] = {"room": run(knapsack(6.0))[0]["solver"], "limit": run(knapsack(), limit=6.0)[0]["solver"],
                "seed": run(knapsack(), seed=2)[0]["solver"]}
M = knapsack()
M.con([(0, 1.0)], 2.0, INF)                                  # a >= 2, a binary: no solution
i1 = run(M)[0]
M = knapsack()
M.con([(0, 1.0)], 2.0, INF)
out["infeasible"] = [i1, run(M)[0]]
# a solve its limit stopped is solved again
stopped = types.SimpleNamespace(n=0)


def limited(*args, **k):
    stopped.n += 1
    return (np.zeros(3), 0.0, -9.0, 1, "Time limit reached", 0)


model._milp = limited
for _ in range(2):
    knapsack(8.0).solve(5.0, 1, 1, 0.0, hard=False)
out["stopped"] = stopped.n
model._milp = counted
# the virtual clock ([solve] limit = "nodes") goes on as if it had been solved
clock = []
for _ in range(2):
    t = data.VCLOCK[0]
    run(knapsack(9.0, "nodes"))
    clock.append(round(data.VCLOCK[0] - t, 6))
out["clock"] = clock
# the store keeps to its size
data.SAME_BYTES = 50.0                                       # two solutions of three numbers
for r in (11.0, 12.0, 13.0):
    run(knapsack(r))
out["store"] = {"left": len(data.SAME_SOLVES), "oldest": run(knapsack(11.0))[0]["solver"]}
print(json.dumps(out))
