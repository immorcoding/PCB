"""The cases of tests/fanout_same, run in the solver's Python (model.py needs scipy). Prints one JSON line: the results."""
import contextlib, glob, importlib.util, io, json, os, pickle, re, shutil, sys, tempfile, types

import numpy as np

from Tools.KiCadDesignTools.planning.fanout import data, highs, model, progress

INF = float("inf")
BASE = dict(gain=(5.0, 4.0, 3.0), rows=(((0, 6.0), (1, 5.0)), ((2, 4.0),)), lo=(-INF, -INF), hi=(10.0, 10.0),
            integer=(True, True, True), lb=(0.0, 0.0, 0.0), ub=(1.0, 1.0, 1.0))
# each differs from BASE in one thing the solver is given (of the matrix: the values, the columns, the rows' ends)
OTHER = {"value": dict(rows=(((0, 6.0), (1, 7.0)), ((2, 4.0),))),
         "column": dict(rows=(((0, 6.0), (2, 5.0)), ((2, 4.0),))),
         "row": dict(rows=(((0, 6.0),), ((1, 5.0), (2, 4.0)))),
         "objective": dict(gain=(5.0, 4.0, 2.0)), "row_lo": dict(lo=(1.0, -INF)), "row_hi": dict(hi=(10.0, 3.0)),
         "integer": dict(integer=(True, False, True)), "lb": dict(lb=(0.0, 1.0, 0.0)), "ub": dict(ub=(1.0, 0.0, 1.0)),
         "limit": dict(limit=6.0), "seed": dict(seed=2), "abs_gap": dict(abs_gap=0.5), "rel_gap": dict(rel_gap=0.01),
         "presolve": dict(presolve=False), "node_limit": dict(node_limit=50)}


def lp(mode="seconds", rate=None, mod=model, **solve):
    return mod.Lp(types.SimpleNamespace(solve=dict({"limit": mode, "node_rate": rate}, **solve)))


def knapsack(room=10.0, limit="seconds", rate=None, mod=model, **solve):
    """max 5a + 4b + 3c, 6a + 5b + 4c <= room."""
    M = lp(limit, rate, mod, **solve)
    v = [M.var(integer=True, gain=g) for g in (5.0, 4.0, 3.0)]
    M.con(list(zip(v, (6.0, 5.0, 4.0))), -INF, room)
    return M


def small(limit=5.0, seed=1, abs_gap=0.0, rel_gap=None, presolve=True, node_limit=None, **change):
    """BASE with a change, solved."""
    q = dict(BASE, **change)
    M = lp()
    for g, i, l, u in zip(q["gain"], q["integer"], q["lb"], q["ub"]):
        M.var(l, u, i, g)
    for terms, l, h in zip(q["rows"], q["lo"], q["hi"]):
        M.con(terms, l, h)
    M.rel_gap, M.node_limit = rel_gap, node_limit
    return M.solve(limit, seed, 1, abs_gap, hard=False, presolve=presolve)


def main():
    real, real_hard, calls = model._milp, model._milp_hard, []

    def counted(*a, **k):
        calls.append(1)
        return real(*a, **k)

    def counted_hard(*a, **k):
        calls.append(1)
        return real_hard(*a, **k)

    model._milp, model._milp_hard = counted, counted_hard

    def ran(f):
        n = len(calls)
        f()
        return len(calls) - n

    def run(M, hard=False):
        n = len(calls)
        x, info = M.solve(5.0, 1, 1, 0.0, hard=hard)
        return {"x": None if x is None else [round(float(q)) for q in x], "status": info["status"], "solver": len(calls) - n,
                "objective": info.get("objective"), "nodes": M.last_nodes, "bound": M.last_bound}, x

    out = {}
    a, xa = run(knapsack())
    xa[:] = 7.0                                              # a caller writing into its solution
    b, _ = run(knapsack())
    out["again"] = {"first": a, "second": b, "recorded": len(model.SOLVES)}
    out["base"] = [ran(small), ran(small)]
    out["other"] = {k: ran(lambda: small(**c)) for k, c in OTHER.items()}
    out["infeasible"] = []
    for _ in range(2):
        M = knapsack()
        M.con([(0, 1.0)], 2.0, INF)                          # a >= 2, a binary: no solution
        out["infeasible"].append(run(M)[0])
    out["child"] = [run(knapsack(7.0), hard=True)[0] for _ in range(2)]      # the solve in a child process
    # a solve its limit stopped is solved again
    stopped = []

    def limited(*args, **k):
        stopped.append(1)
        return (np.zeros(3), 0.0, -9.0, 1, "Time limit reached", 0)

    model._milp = limited
    for _ in range(2):
        run(knapsack(8.0))
    out["stopped"] = len(stopped)
    model._milp = counted
    # the virtual clock ([solve] limit = "nodes") goes on as if it had been solved
    out["clock"] = []
    for _ in range(2):
        t = data.VCLOCK[0]
        run(knapsack(9.0, "nodes"))
        out["clock"].append(round(data.VCLOCK[0] - t, 6))
    # past the store: engine = "highspy" (its run stood in for here) and a class not solved (rate 0)
    n, eng = len(data.SAME_SOLVES), []

    def engine(*args):
        eng.append(1)
        return real(*args[:8])

    kept, highs.run = highs.run, engine
    for _ in range(2):
        M = knapsack(14.0, engine_nodes=50)
        M.engine = "highspy"
        run(M)
    highs.run = kept
    none = [run(knapsack(14.0, "nodes", {"other": 0.0}))[0] for _ in range(2)]
    out["past"] = {"highspy": len(eng), "rate0": [[q["status"], q["solver"], q["x"]] for q in none], "kept": len(data.SAME_SOLVES) - n}
    # the store keeps to its size, the oldest out first; one alone stays
    size, data.SAME_BYTES = data.SAME_BYTES, 50.0            # two solutions of three numbers
    for r in (11.0, 12.0, 13.0):
        run(knapsack(r))
    left = len(data.SAME_SOLVES)
    out["store"] = {"left": left, "again": [run(knapsack(r))[0]["solver"] for r in (12.0, 13.0, 11.0)]}
    data.SAME_BYTES = 10.0
    out["store"]["alone"] = [run(knapsack(15.0))[0]["solver"] for _ in range(2)] + [len(data.SAME_SOLVES)]
    data.SAME_BYTES = size
    d = tempfile.mkdtemp(prefix="fanout_same_")
    try:
        out["lines"] = lines(os.path.join(d, "progress.txt"))
        out["marks"] = marks(os.path.join(d, "dump"))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print(json.dumps(out))


def lines(path):
    """model.py loaded twice, as the worker has it (__main__, and window.py's import). -> per progress line of a taken
    answer which line it is and which one it names (1 = the first)."""
    spec = importlib.util.spec_from_file_location("fanout_same_model", model.__file__)
    twin = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(twin)
    data.SAME_SOLVES.clear()
    progress.start(path)
    #            1          2          3          4           5            6 = 5        7           8 = 7        9 = 2
    for mod, r in ((twin, 6), (twin, 7), (twin, 8), (model, 9), (model, 10), (model, 10), (twin, 11), (twin, 11), (model, 7)):
        knapsack(float(r), mod=mod).solve(5.0, 1, 1, 0.0, hard=False)
    progress.close()
    with open(path, encoding="utf-8") as f:
        got = re.findall(r"^\S+ \S+ solve (\d+) (?:.*the same as solve (\d+), not solved again)?", f.read(), re.M)
    at = {n: i + 1 for i, (n, _) in enumerate(got)}
    return [[at[n], at.get(s)] for n, s in got if s]


def marks(folder):
    """The FANOUT_TRACE line and the FANOUT_SOLVE_DUMP file of a taken answer say whose it is."""
    first = progress.STATE["solves"] + 1
    os.environ.update(FANOUT_TRACE="1", FANOUT_SOLVE_DUMP=folder, FANOUT_SOLVE_DUMP_CLASS="other")
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            for _ in range(2):
                knapsack(12.5).solve(5.0, 1, 1, 0.0, hard=False)
    finally:
        for k in ("FANOUT_TRACE", "FANOUT_SOLVE_DUMP", "FANOUT_SOLVE_DUMP_CLASS"):
            del os.environ[k]
    dumps = []
    for p in sorted(glob.glob(os.path.join(folder, "*.pkl"))):
        with open(p, "rb") as f:
            dumps.append(pickle.load(f)["same"])
    trace = [l for l in err.getvalue().splitlines() if l.startswith("solve ")]
    return {"dump": [None if s is None else s - first for s in dumps],
            "trace": [("'same': %d" % first) in l for l in trace]}


if __name__ == "__main__":                                   # (the child process of a solve imports this file again)
    main()
