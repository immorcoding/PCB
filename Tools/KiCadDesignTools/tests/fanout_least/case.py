"""The solver half of the fanout_least benchmark (check.py): the fan-out worker (planning.fanout.model) with every
low-priority cost solve (`least`, not the ties' pass) that ends proven reported as ended at its time limit, its solution
kept: a time limit with a solution found, independent of the machine's speed. Run by assign.run in place of the worker:
    python -m Tools.KiCadDesignTools.tests.fanout_least.case <the worker's arguments>"""
import sys

from Tools.KiCadDesignTools.planning.fanout import data, model

_assign = model.assign


def assign(*a, **k):
    raw, info = _assign(*a, **k)
    lq = k.get("least")
    if lq is not None and lq.get("fix") is None and raw is not None and info.get("status") == 0:
        info = dict(info, status=1, message="time limit (benchmark)")
    return raw, info


model.assign = assign

if __name__ == "__main__":
    try:
        sys.exit(model.main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
