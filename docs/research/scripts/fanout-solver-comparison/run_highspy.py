"""(b) highspy (HiGHS 1.16.1) on the MPS file, the tool's options where they exist: threads 4, random_seed 1,
presolve on, mip_rel_gap 0, mip_abs_gap 0.5, time_limit 1800. Every improving solution recorded by callback (time,
objective, bound); HiGHS's log to <result>.log. venv python:
    python run_highspy.py <model.mps> <result.json>"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from common import say
import highspy

mps, outp = sys.argv[1], sys.argv[2]
model = os.path.splitext(os.path.basename(mps))[0]
res = {"solver": "highspy", "model": model}
h = highspy.Highs()
res["version"] = h.version() if hasattr(h, "version") else None
opts = {"threads": 4, "random_seed": 1, "presolve": "on", "mip_rel_gap": 0.0, "mip_abs_gap": 0.5, "time_limit": 1800.0,
        "output_flag": True, "log_to_console": False, "log_file": outp + ".log"}
for k, v in opts.items():
    h.setOptionValue(k, v)
res["options"] = opts
say("read", mps)
h.readModel(mps)
res["read_s"] = common.now()
res["build_s"] = res["read_s"]
curve = []
t_solve = [None]


def improving(e):
    try:
        d = e.data_out
        curve.append({"t": round(time.time() - t_solve[0], 2), "obj": float(d.objective_function_value),
                      "bound": float(getattr(d, "mip_dual_bound", float("nan"))), "nodes": int(getattr(d, "mip_node_count", -1))})
    except Exception as ex:                                  # the log has them too
        curve.append({"t": round(time.time() - t_solve[0], 2), "error": str(ex)})


try:
    h.cbMipImprovingSolution.subscribe(improving)
    res["callback"] = True
except Exception as ex:
    res["callback"] = "none: %s" % ex
say("solve starts")
t_solve[0] = time.time()
st = h.run()
res["solve_s"] = round(time.time() - t_solve[0], 2)
say("solve ends", st)
info = h.getInfo()
res.update({"status": str(h.getModelStatus()), "run_status": str(st), "fun": float(info.objective_function_value)
            if info.primal_solution_status else None, "bound": float(info.mip_dual_bound), "nodes": int(info.mip_node_count),
            "gap": float(info.mip_gap)})
res["out"] = common.out_of(model, res["fun"])
res["curve"] = [dict(p, out=common.out_of(model, p.get("obj"))) for p in curve]
res.update(common.peak_mb())
res["total_s"] = common.now()
common.dump(outp, res)
say("RESULT", {k: v for k, v in res.items() if k != "curve"})
