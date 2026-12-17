"""Issue 252, [solve] engine = "highspy": a solve of the placing model's count (class parts.count) by the highspy
package (HiGHS 1.16 and later) instead of scipy's HiGHS, stopped by a node limit only (HIGHSPY_NODES, [solve]
engine_nodes), so that two runs give the same answer; its time limit (HIGHSPY_SAFETY) is a safety, as with
[solve] limit = "nodes".

The solve runs in a child process of a Python that has highspy (and numpy): this interpreter when it imports
highspy, else the one PCB_HIGHSPY_PY names; neither: a FanError that says so. The model goes over in an .npz file
(the same arrays as scipy's milp), the answer comes back the same way.

    <python with highspy> -m Tools.KiCadDesignTools.planning.fanout.highs <model.npz> <answer.npz>
"""
import os, subprocess, sys, tempfile, time

import numpy as np

HIGHSPY_NODES = 2000      # nodes of a parts.count solve: about 15 minutes of HiGHS 1.16 on the RK3568 copy's placing
                          # model (issue 252: 1952 nodes in 900 s, 4 threads); [solve] engine_nodes overrides it
HIGHSPY_SECONDS = 900.0   # its nominal seconds (the virtual clock with [solve] limit = "nodes")
HIGHSPY_SAFETY = 3600.0   # seconds: the time limit, a safety only (a solve it stops is listed: the run may not repeat)
GRACE = 30.0              # seconds past the safety before the child is killed
RESOLVE_SHARE = 0.25      # a lazy round (the parts' clashes found in a solution, added as rows): from that solution less
RESOLVE_ROUNDS = 4        # them, this share of the nodes; at most this many rounds (then model's lazy_fix as before)


def python():
    """The interpreter that runs the solve: this one when it has highspy, else PCB_HIGHSPY_PY."""
    try:
        import highspy  # noqa: F401
        return sys.executable
    except ImportError:
        pass
    env = os.environ.get("PCB_HIGHSPY_PY")
    if env and os.path.isfile(env):
        return env
    from Tools.KiCadDesignTools.planning.fanout import data
    raise data.FanError("[solve] engine = \"highspy\": this Python has no highspy package and PCB_HIGHSPY_PY names no "
                        "Python that has it (pip install highspy into a Python with numpy, then set PCB_HIGHSPY_PY)")


def run(obj, a, lo, hi, integ, lb, ub, options, nodes, start=None):
    """One solve. a: a scipy sparse matrix; options as scipy's milp takes them (time_limit, mip_rel_gap, mip_abs_gap,
    random_seed, threads, presolve). -> (x, fun, dual bound, status, message, nodes) as model._milp returns them
    (status 0 optimal, 1 a limit, 2 infeasible, 4 other). start: a solution to start from (or None)."""
    py = python()
    a = a.tocsc()
    with tempfile.TemporaryDirectory(prefix="pcb_highs_") as d:
        src, dst = os.path.join(d, "model.npz"), os.path.join(d, "answer.npz")
        np.savez(src, obj=np.asarray(obj, float), start=a.indptr, index=a.indices, value=a.data, shape=np.array(a.shape),
                 lo=np.asarray(lo, float), hi=np.asarray(hi, float), integ=np.asarray(integ, int), lb=np.asarray(lb, float),
                 ub=np.asarray(ub, float), nodes=int(nodes), time_limit=float(options.get("time_limit", HIGHSPY_SAFETY)),
                 rel_gap=float(options.get("mip_rel_gap", 0.0)), abs_gap=float(options.get("mip_abs_gap", 0.0)),
                 seed=int(options.get("random_seed", 0)), threads=int(options.get("threads", 1)),
                 presolve=bool(options.get("presolve", True)),
                 x0=np.zeros(0) if start is None else np.asarray(start, float))
        try:
            r = subprocess.run([py, "-m", "Tools.KiCadDesignTools.planning.fanout.highs", src, dst], cwd=_repo(),
                               capture_output=True, text=True, timeout=float(options.get("time_limit", HIGHSPY_SAFETY)) + GRACE)
        except subprocess.TimeoutExpired:
            return None, None, None, 1, "time limit (killed)", None
        if r.returncode != 0 or not os.path.isfile(dst):
            from Tools.KiCadDesignTools.planning.fanout import data
            raise data.FanError("[solve] engine = \"highspy\": the solve in %s failed (exit %d): %s" % (
                py, r.returncode, (r.stderr or r.stdout).strip()[-600:]))
        with np.load(dst) as z:
            x = np.array(z["x"]) if z["has_x"] else None
            return (x, float(z["fun"]) if z["has_x"] else None, float(z["dual"]) if np.isfinite(z["dual"]) else None,
                    int(z["status"]), str(z["message"]), int(z["nodes"]))


def _repo():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))


def _solve_file(src, dst):
    import highspy
    z = dict(np.load(src))
    n, m = int(z["shape"][1]), int(z["shape"][0])
    inf = highspy.kHighsInf
    fix = lambda v: np.where(np.isfinite(v), v, np.where(v > 0, inf, -inf))
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = n, m
    lp.col_cost_ = np.asarray(z["obj"], float)
    lp.col_lower_, lp.col_upper_ = fix(z["lb"]), fix(z["ub"])
    lp.row_lower_, lp.row_upper_ = fix(z["lo"]), fix(z["hi"])
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = np.asarray(z["start"], np.int32)
    lp.a_matrix_.index_ = np.asarray(z["index"], np.int32)
    lp.a_matrix_.value_ = np.asarray(z["value"], float)
    lp.integrality_ = [highspy.HighsVarType.kInteger if k else highspy.HighsVarType.kContinuous for k in z["integ"]]
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", float(z["time_limit"]))
    h.setOptionValue("mip_max_nodes", int(z["nodes"]))
    h.setOptionValue("mip_rel_gap", float(z["rel_gap"]))
    h.setOptionValue("mip_abs_gap", float(z["abs_gap"]))
    h.setOptionValue("random_seed", int(z["seed"]))
    h.setOptionValue("threads", int(z["threads"]))
    if not bool(z["presolve"]):
        h.setOptionValue("presolve", "off")
    h.passModel(lp)
    if len(z["x0"]):                                      # a feasible point to start from (the lazy rows' rounds)
        sol = highspy.HighsSolution()
        sol.col_value = [float(v) for v in z["x0"]]
        sol.value_valid = True
        h.setSolution(sol)
    t = time.time()
    h.run()
    st = h.getModelStatus()
    info = h.getInfo()
    S = highspy.HighsModelStatus
    has_x = info.primal_solution_status == 2
    x = np.asarray(h.getSolution().col_value, float) if has_x else np.zeros(0)
    if st == S.kOptimal:
        status, msg = 0, "Optimal"
    elif st == S.kInfeasible:
        status, msg = 2, "Infeasible"
    elif st == S.kTimeLimit:
        status, msg = 1, "Time limit reached"
    elif st in (S.kSolutionLimit, S.kIterationLimit):
        status, msg = 1, "Node limit reached"
    else:
        status, msg = 4, h.modelStatusToString(st)
    np.savez(dst, x=x, has_x=has_x, fun=float(info.objective_function_value) if has_x else np.nan,
             dual=float(info.mip_dual_bound), status=status, message=msg, nodes=int(info.mip_node_count),
             seconds=time.time() - t)


if __name__ == "__main__":
    _solve_file(sys.argv[1], sys.argv[2])
