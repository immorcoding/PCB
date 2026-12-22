"""Regression benchmark (issue 311): a solve of the assignment that is given exactly what an earlier one of the same process
was given takes that one's answer (the RK3568 SoC asked its low-priority count three times over, 13 minutes each).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_same.check

A knapsack of three in the solver's Python (probe.py, through core.heavy), the calls of the solver counted:
   again       the same model twice: one call, the same answer, though the first caller wrote into its solution; both
               are in the solves' record.
   other       another bound, limit or seed: solved.
   infeasible  proven infeasible: one call for two.
   stopped     stopped by its limit: solved again.
   clock       [solve] limit = "nodes": both charge the virtual clock the same (the later budgets stay as they were).
   store       past data.SAME_BYTES the oldest goes."""
import json, subprocess, sys

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign


def main():
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_same.probe"], cwd=paths.REPO,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = heavy.decode(r.stdout or b"")
    try:
        got = json.loads([l for l in text.splitlines() if l.startswith("{")][-1])
    except (IndexError, ValueError):
        print("FAIL fanout_same: no result (exit %s):\n%s" % (r.returncode, text[-2000:]))
        return 1
    bad = []
    a, b = got["again"]["first"], got["again"]["second"]
    if a["solver"] != 1 or b["solver"] != 0 or dict(a, solver=0) != b or a["x"] != [1, 0, 1] or a["objective"] != 8.0 or got["again"]["recorded"] != 2:
        bad.append("again %r" % got["again"])
    if got["other"] != {"room": 1, "limit": 1, "seed": 1}:
        bad.append("other %r" % got["other"])
    if [q["solver"] for q in got["infeasible"]] != [1, 0] or [q["status"] for q in got["infeasible"]] != [2, 2]:
        bad.append("infeasible %r" % got["infeasible"])
    if got["stopped"] != 2:
        bad.append("stopped %r" % got["stopped"])
    if got["clock"][0] <= 0 or got["clock"][0] != got["clock"][1]:
        bad.append("clock %r" % got["clock"])
    if got["store"] != {"left": 2, "oldest": 1}:
        bad.append("store %r" % got["store"])
    if bad:
        print("FAIL fanout_same: " + "; ".join(bad))
        return 1
    print("OK fanout_same: the same model twice solved once (same answer, both recorded), also proven infeasible; another "
          "bound, limit or seed solved; stopped by a limit solved again; the virtual clock as before; the store within its size")
    return 0


if __name__ == "__main__":
    sys.exit(main())
