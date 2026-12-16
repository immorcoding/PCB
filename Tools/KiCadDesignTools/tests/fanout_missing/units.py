"""Issue 250, by hand (in the solver's Python: numpy, scipy): model._repair, the placing model's step (R), on hand-built
placing models (one variable per candidate, a row per type "at most its parts", a row per clashing pair). Prints one
JSON line (check.py compares it).

insert  types A and B, one part each; A stands on a1, B's only candidate b1 clashes with a1, A's other candidate a2 is
        free: repair = "insert" moves A to a2 and puts B in (a1 is within REPAIR_RADIUS of b1: freed)
swap    types A, B, D, one part each, on a line: b1 (x 0), a1 (1), a2 (6), d1 (7), d2 (20); a1 clashes with b1, a2 with
        d1; A on a1, D on d1, B short. B's neighbourhood frees A only (D is 7 mm from b1, held): no insert. "insert":
        stays at 2. "swap": B in, A out (the same count), then A's neighbourhood frees B and D: A to a2, D to d2, all
        three; the record names the swap and the insert, no (state, type, neighbourhood, kind) solved twice
order   types A, B, D as `swap` but a second short type E whose candidate e1 is free: both B and E short at the start;
        repair puts E in (an insert) and then B (a swap, then the insert), four parts
rows    model._add_rows / _drop_rows: the rows added after the temporary ones (the lazy rows of a solve) stay, the
        temporary ones go, the matrix the same as without them
"""
import collections, json, types

import numpy as np

from Tools.KiCadDesignTools.planning.fanout import model


def build(spec, clashes, placed):
    """spec: {type: [(name, x)]} (one part per type), clashes: [(name, name)], placed: [names] -> M, C, cv, keys, x0"""
    C = types.SimpleNamespace(types=[], cands=[])
    M = model.Lp()
    cv, ix = {}, {}
    for t, (tn, cs) in enumerate(sorted(spec.items())):
        T = {"refs": [tn], "cands": []}
        for name, x in cs:
            k = len(C.cands)
            C.cands.append({"type": t, "centre": (float(x), 0.0), "cost": float(len(T["cands"]))})
            T["cands"].append(k)
            cv[k] = M.var(integer=True)
            ix[name] = k
        C.types.append(T)
        M.con([(cv[k], 1.0) for k in T["cands"]], -model.INF, 1.0)
    for a, b in clashes:
        M.con([(cv[ix[a]], 1.0), (cv[ix[b]], 1.0)], -model.INF, 1.0)
    keys = sorted(cv)
    x0 = [0.0] * len(M.lb)
    for n in placed:
        x0[cv[ix[n]]] = 1.0
    for k in keys:
        M.obj[cv[k]] = -1.0
    return M, C, cv, keys, x0, ix


def run(mode, spec, clashes, placed):
    P = types.SimpleNamespace(solve={"seed": 1, "threads": 1}, caps={"repair": mode})
    M, C, cv, keys, x0, ix = build(spec, clashes, placed)
    wk = {k: 1.0 for k in keys}
    v_of = lambda x: sum(1 for k in keys if x[cv[k]] > 0.5)
    steps = []
    best, rec = model._repair(M, P, C, cv, keys, (x0, {}), wk, [], 10.0, steps, 0.5, v_of)
    name = {k: n for n, k in ix.items()}
    got = sorted(name[k] for k in keys if best[0][cv[k]] > 0.5)
    labels = [s["step"] for s in steps]
    return {"placed": got, "inserted": rec["inserted"], "swaps": rec["swaps"], "solves": rec["solves"],
            "twice": len(labels) - len(set(labels)), "short": rec["short"]}


def rows(bad):
    M = model.Lp()
    a, b, c = M.var(), M.var(), M.var()
    M.con([(a, 1.0), (b, 1.0)], -1.0, 1.0)
    want = (list(M.rows), list(M.cols), list(M.vals), list(M.lo), list(M.hi))
    r0 = model._add_rows(M, [([(a, 1.0), (c, 1.0)], 1.0), ([(b, 1.0)], 0.5)])
    M.con([(c, 1.0), (b, 2.0)], 0.0, 3.0)                    # a lazy row of the solve
    model._drop_rows(M, r0, 2)
    got = (M.rows, M.cols, M.vals, M.lo, M.hi)
    ok = got == (want[0] + [1, 1], want[1] + [2, 1], want[2] + [1.0, 2.0], want[3] + [0.0], want[4] + [3.0])
    if not ok:
        bad.append("rows: %s (want the first row and the lazy one)" % (got,))
    return ok


def main():
    bad = []
    out = {}
    one = {"A": [("a1", 1), ("a2", 6)], "B": [("b1", 0)]}
    r = run("insert", one, [("a1", "b1")], ["a1"])
    if r["placed"] != ["a2", "b1"]:
        bad.append("insert: placed %s (want a2, b1)" % r["placed"])
    out["insert"] = r
    three = {"A": [("a1", 1), ("a2", 6)], "B": [("b1", 0)], "D": [("d1", 7), ("d2", 20)]}
    cl = [("a1", "b1"), ("a2", "d1")]
    r_i = run("insert", three, cl, ["a1", "d1"])
    r_s = run("swap", three, cl, ["a1", "d1"])
    if r_i["placed"] != ["a1", "d1"]:
        bad.append("swap: with insert alone placed %s (want a1, d1: no insert)" % r_i["placed"])
    if r_s["placed"] != ["a2", "b1", "d2"] or not r_s["swaps"] or r_s["twice"]:
        bad.append("swap: placed %s, swaps %s, solved twice %d (want a2, b1, d2 after a swap, none twice)" % (
            r_s["placed"], r_s["swaps"], r_s["twice"]))
    out["swap"] = {"insert": r_i, "swap": r_s}
    four = dict(three, E=[("e1", 40)])
    r = run("swap", four, cl, ["a1", "d1"])
    if r["placed"] != ["a2", "b1", "d2", "e1"]:
        bad.append("order: placed %s (want a2, b1, d2, e1)" % r["placed"])
    out["order"] = r
    out["rows"] = rows(bad)
    out["bad"] = bad
    print(json.dumps(out))


if __name__ == "__main__":
    main()
