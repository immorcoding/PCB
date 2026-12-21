"""(a) scipy.optimize.milp (HiGHS as scipy 1.13.1 carries it) as model.Lp._solve1 / _milp call it: the same options
(mip_rel_gap 0, mip_abs_gap 0.5, random_seed 1, threads 4, presolve on), time_limit 1800 instead of the run's and no
node_limit (so that it can prove). In-process (the tool runs it in a spawned child; the same call). HiGHS's log
(disp) goes to this process's stdout. Anaconda python:
    python run_scipy.py <model.mps> <result.json> [allint]
allint: every variable integer (the CP-SAT model's integrality, to check its optimum)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from common import say
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix
import mps_io

mps, outp = sys.argv[1], sys.argv[2]
allint = len(sys.argv) > 3 and sys.argv[3] == "allint"
model = os.path.splitext(os.path.basename(mps))[0]
res = {"solver": "scipy-highs", "model": model, "allint": allint}
say("read", mps)
r = mps_io.read(mps)
res["read_s"] = common.now()
A = csc_matrix((r["cols"][2], r["cols"][1], r["cols"][0]), shape=r["shape"]).tocsr()
integ = np.ones_like(r["integ"]) if allint else r["integ"]
res["build_s"] = common.now()
opts = {"time_limit": 1800.0, "disp": True, "mip_rel_gap": 0.0, "mip_abs_gap": 0.5, "random_seed": 1, "threads": 4}
res["options"] = opts
say("solve starts", opts)
t = time.time()
s = milp(r["c"], constraints=LinearConstraint(A, r["lo"], r["hi"]), integrality=integ, bounds=Bounds(r["lb"], r["ub"]), options=opts)
res["solve_s"] = round(time.time() - t, 2)
say("solve ends")
res.update({"status": int(s.status), "message": str(s.message), "fun": None if s.fun is None else float(s.fun),
            "bound": None if getattr(s, "mip_dual_bound", None) is None else float(s.mip_dual_bound),
            "nodes": getattr(s, "mip_node_count", None), "gap": getattr(s, "mip_gap", None)})
res["out"] = common.out_of(model, res["fun"])
if s.x is not None:
    xc = s.x[r["integ"] == 0]
    res["cont_fractional"] = int(np.sum(np.abs(xc - np.round(xc)) > 1e-6))
res.update(common.peak_mb())
res["total_s"] = common.now()
common.dump(outp, res)
say("RESULT", res)
