"""The solver half of the fanout_prune benchmark (check.py), run with the solver python through core.heavy:
model.dominated on a small integer program built with model.Lp, solved with and without the dominated options.
Three balls, each one option at most, all three out; the resources are rows (a site: at most one; a strip: at
most two tracks; a lane indicator, as a later model may add one: an option that takes it sets it, it costs 0.5):
    ball a: a1 (cost 1, site s1, the lane), a2 (cost 2, sites s1 and s2: dominated by a1), a3 (cost 1.2, site s1:
            dearer than a1 but without the lane, so kept; it is the optimum's, 1.2 < 1 + 0.5)
    ball b: b1 (cost 1, site s2), b2 (cost 1, site s2: equal to b1, the later one dropped)
    ball c: c1 (cost 3, site s1), c2 (cost 1, strip e1)
Prints one JSON line: {"without": {"objective", "vars", "status"}, "with": {...}, "dropped": [option names]}; the
optimum 3.2 (a3, b1, c2) both ways, a2 and b2 dropped."""
import json, sys

import numpy as np
from scipy.sparse import coo_matrix

from Tools.KiCadDesignTools.planning.fanout import model


def build():
    M = model.Lp()
    names = ["a1", "a2", "a3", "b1", "b2", "c1", "c2"]
    cost = {"a1": 1, "a2": 2, "a3": 1.2, "b1": 1, "b2": 1, "c1": 3, "c2": 1}
    v = {n: M.var(integer=True) for n in names}
    lane = M.var()                                           # a continuous indicator, as a later model may add
    for n in names:
        M.obj[v[n]] = float(cost[n])
    M.obj[lane] = 0.5
    for ball in ("a", "b", "c"):
        M.con([(v[n], 1.0) for n in names if n[0] == ball], -model.INF, 1.0)
    M.con([(v["a1"], 1.0), (v["a2"], 1.0), (v["a3"], 1.0), (v["c1"], 1.0)], -model.INF, 1.0)      # site s1
    M.con([(v["a2"], 1.0), (v["b1"], 1.0), (v["b2"], 1.0)], -model.INF, 1.0)                     # site s2
    M.con([(v["c2"], 1.0)], -model.INF, 2.0)                                                     # strip e1
    M.con([(v["a1"], 1.0), (lane, -1.0)], -model.INF, 0.0)                                      # the lane indicator
    M.con([(v[n], 1.0) for n in names], 3.0, model.INF)                                          # the count
    return M, names, v


def main():
    out = {}
    for key, dom in (("without", False), ("with", True)):
        M, names, v = build()
        M.dominated = dom
        x, info = M.solve(10, 1, 1, 1e-6)
        out[key] = {"objective": None if x is None else round(float(np.dot(M.obj, x)), 6),
                    "vars": info.get("vars_solved", info["vars"]), "status": info["status"]}
    M, names, v = build()
    a = coo_matrix((M.vals, (M.rows, M.cols)), shape=(len(M.lo), len(M.lb))).tocsr()
    drop, st = model.dominated(a, np.array(M.obj), np.array(M.lo), np.array(M.hi), np.array(M.integ), np.array(M.lb), np.array(M.ub))
    col = {v[n]: n for n in names}
    out["dropped"] = sorted(col.get(int(j), str(int(j))) for j in drop)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
