"""Regression benchmark (issue 311): a solve of the assignment that is given exactly what an earlier one of the same process
was given takes that one's answer (the RK3568 SoC asked its low-priority count three times over, 13 minutes each).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_same.check

A knapsack of three in the solver's Python (probe.py, through core.heavy), the calls of the solver counted:
   again       the same model twice: one call, the same answer, though the first caller wrote into its solution; both
               are in the solves' record.
   other       a small model, then one thing of it changed at a time: a matrix value, column or row, the objective, a row's or
               a variable's bound, integrality, the limits, the gaps, the seed, presolve: each solved.
   infeasible  proven infeasible: one call for two.
   child       a solve in a child process: one for two, the same answer.
   stopped     stopped by its limit: solved again.
   clock       [solve] limit = "nodes": both charge the virtual clock the same (the later budgets stay as they were).
   past        engine = "highspy" and a class with rate 0 neither take nor leave an answer.
   store       past data.SAME_BYTES the oldest goes; one alone stays.
   lines       model.py loaded twice, as the worker has it: "the same as solve N" names the progress file's line N.
   marks       the FANOUT_TRACE line and the FANOUT_SOLVE_DUMP file say whose answer it is."""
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
    if got["base"] != [1, 0] or len(got["other"]) != 15 or set(got["other"].values()) != {1}:
        bad.append("base %r, not solved with another %s" % (got["base"], ", ".join(k for k, n in got["other"].items() if n != 1) or "-"))
    if [q["solver"] for q in got["infeasible"]] != [1, 0] or [q["status"] for q in got["infeasible"]] != [2, 2]:
        bad.append("infeasible %r" % got["infeasible"])
    a, b = got["child"]
    if a["solver"] != 1 or a["x"] != [1, 0, 0] or dict(a, solver=0) != b:
        bad.append("child %r" % got["child"])
    if got["stopped"] != 2:
        bad.append("stopped %r" % got["stopped"])
    if got["clock"][0] <= 0 or got["clock"][0] != got["clock"][1]:
        bad.append("clock %r" % got["clock"])
    if got["past"] != {"highspy": 2, "rate0": [[1, 0, None]] * 2, "kept": 0}:
        bad.append("past %r" % got["past"])
    if got["store"] != {"left": 2, "again": [0, 0, 1], "alone": [1, 0, 1]}:
        bad.append("store %r" % got["store"])
    if got["lines"] != [[6, 5], [8, 7], [9, 2]]:
        bad.append("lines %r" % got["lines"])
    if got["marks"] != {"dump": [None, 0], "trace": [False, True]}:
        bad.append("marks %r" % got["marks"])
    if bad:
        print("FAIL fanout_same: " + "; ".join(bad))
        return 1
    print("OK fanout_same: the same model twice solved once (same answer, both recorded), also proven infeasible or in a child "
          "process; each of %d single changes solved; stopped by a limit solved again; highspy and rate 0 past the store; the "
          "virtual clock as before; the store within its size, oldest out; the solve named is the right line" % len(got["other"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
