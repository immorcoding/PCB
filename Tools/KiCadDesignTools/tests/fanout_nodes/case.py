"""The solver half of the fanout_nodes benchmark (check.py): the fan-out worker (planning.fanout.model) as it is, each
solve's class and which limit stopped it (model._limit_by: "nodes", "time" or none) appended to the file named by
FANOUT_NODES_LOG, one line per solve. Run by assign.run in place of the worker:
    python -m Tools.KiCadDesignTools.tests.fanout_nodes.case <the worker's arguments>"""
import os, sys

from Tools.KiCadDesignTools.planning.fanout import data, model

_by = model._limit_by


def _limit_by(res):
    by = _by(res)
    log = os.environ.get("FANOUT_NODES_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write("%s %s %s\n" % (by, res.status, res.nodes))
    return by


model._limit_by = _limit_by

if __name__ == "__main__":
    try:
        sys.exit(model.main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
