"""The solver half of the fanout_least benchmark (check.py): the fan-out worker (planning.fanout.model) with every
low-priority cost solve (`least`, not the ties' pass) that ends proven reported as ended at its time limit, its solution
kept: a time limit with a solution found, independent of the machine's speed. Run by assign.run in place of the worker:
    python -m Tools.KiCadDesignTools.tests.fanout_least.case <the worker's arguments>
FANOUT_LEAST_CASE (set by check.py) picks what a whole cost solve (no low-priority ball pinned: not a window of
model._least_windows) reports: "limit" (default) its solution at the time limit; "none" no solution at the time limit;
"gap" its solution proven but its bound 10 below (stopped within [solve] least_gap)."""
import os, sys

from Tools.KiCadDesignTools.planning.fanout import data, model

_assign = model.assign


def assign(*a, **k):
    raw, info = _assign(*a, **k)
    lq = k.get("least")
    fixed = a[7] if len(a) > 7 else k.get("fixed")
    B = a[1]
    whole = not any(B.balls[n].kind == "low" for n in ((fixed or {}).get("balls") or {}))
    if lq is not None and lq.get("fix") is None and whole and raw is not None and info.get("status") == 0:
        mode = os.environ.get("FANOUT_LEAST_CASE", "limit")
        if mode == "none":
            return None, dict(info, status=1, message="time limit (benchmark)")
        if mode == "gap":
            return raw, dict(info, bound=info["objective"] + 10.0)
        info = dict(info, status=1, message="time limit (benchmark)")
    return raw, info


model.assign = assign

if __name__ == "__main__":
    try:
        sys.exit(model.main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
