"""(c) OR-tools CP-SAT 9.15 on the MPS file: 4 workers, random_seed 1, absolute gap 0.5, relative 0, 1800 s.
The model's coefficients, sides, bounds and objective are all whole numbers (checked here; refused otherwise), so no
scaling: the only change is that the continuous variables (flows, whole-number bounds) become integer variables (CP-SAT
has no continuous ones); run_scipy.py allint checks that this keeps the optimum. Each solution recorded by callback
(wall time, objective, bound); CP-SAT's log to <result>.log. venv python:
    python run_cpsat.py <model.mps> <result.json>"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from common import say
import numpy as np
from scipy.sparse import csc_matrix
from ortools.sat.python import cp_model
import mps_io

mps, outp = sys.argv[1], sys.argv[2]
model = os.path.splitext(os.path.basename(mps))[0]
res = {"solver": "cp-sat", "model": model}
say("read", mps)
r = mps_io.read(mps)
res["read_s"] = common.now()
whole = lambda a: bool(np.all(a[np.isfinite(a)] == np.round(a[np.isfinite(a)])))
chk = {k: whole(np.asarray(r[k], float)) for k in ("c", "lo", "hi", "lb", "ub")}
chk["A"] = bool(np.all(r["cols"][2] == np.round(r["cols"][2])))
res["whole_numbers"] = chk
if not all(chk.values()):
    common.dump(outp, res)
    sys.exit("not whole numbers: %s" % chk)
res["continuous_made_integer"] = int(np.sum(r["integ"] == 0))
A = csc_matrix((r["cols"][2], r["cols"][1], r["cols"][0]), shape=r["shape"]).tocsr()
m, n = r["shape"]
BIG = 10 ** 9
M = cp_model.CpModel()
X = []
for j in range(n):
    lb, ub = r["lb"][j], r["ub"][j]
    lb = int(lb) if np.isfinite(lb) else -BIG
    ub = int(ub) if np.isfinite(ub) else BIG
    X.append(M.new_bool_var("x%d" % j) if (lb, ub) == (0, 1) else M.new_int_var(lb, ub, "x%d" % j))
for i in range(m):
    a, b = A.indptr[i], A.indptr[i + 1]
    expr = cp_model.LinearExpr.weighted_sum([X[k] for k in A.indices[a:b]], [int(v) for v in A.data[a:b]])
    lo, hi = r["lo"][i], r["hi"][i]
    if np.isfinite(lo) and np.isfinite(hi):
        M.add_linear_constraint(expr, int(lo), int(hi))
    elif np.isfinite(lo):
        M.add(expr >= int(lo))
    else:
        M.add(expr <= int(hi))
nz = np.nonzero(r["c"])[0]
M.minimize(cp_model.LinearExpr.weighted_sum([X[j] for j in nz], [int(r["c"][j]) for j in nz]))
res["build_s"] = common.now()
S = cp_model.CpSolver()
p = S.parameters
p.num_workers = 4
p.random_seed = 1
p.max_time_in_seconds = float(os.environ.get("CPSAT_LIMIT", "1800"))
p.absolute_gap_limit = 0.5
p.relative_gap_limit = 0.0
p.log_search_progress = True
p.log_to_stdout = False
logf = open(outp + ".log", "w")
S.log_callback = lambda s: (logf.write(s + "\n"), logf.flush())
res["options"] = {"num_workers": 4, "random_seed": 1, "max_time_in_seconds": p.max_time_in_seconds, "absolute_gap_limit": 0.5, "relative_gap_limit": 0}
curve = []


class CB(cp_model.CpSolverSolutionCallback):
    def on_solution_callback(self):
        curve.append({"t": round(self.wall_time, 2), "obj": float(self.objective_value), "bound": float(self.best_objective_bound)})


say("solve starts")
t = time.time()
st = S.solve(M, CB())
res["solve_s"] = round(time.time() - t, 2)
say("solve ends", S.status_name(st))
res.update({"status": S.status_name(st), "fun": float(S.objective_value) if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None,
            "bound": float(S.best_objective_bound), "branches": int(S.num_branches), "conflicts": int(S.num_conflicts),
            "wall": float(S.wall_time)})
res["out"] = common.out_of(model, res["fun"])
res["curve"] = [dict(q, out=common.out_of(model, q["obj"])) for q in curve]
res.update(common.peak_mb())
res["total_s"] = common.now()
logf.close()
common.dump(outp, res)
say("RESULT", {k: v for k, v in res.items() if k != "curve"})
