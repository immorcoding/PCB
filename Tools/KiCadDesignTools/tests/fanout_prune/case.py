"""The worker of the fanout_prune benchmark's "once" case (check.py): tests/fanout_least/case.py (its FANOUT_LEAST_CASE
modes) with the low-priority level run twice on the same inputs, the second result kept: a later call of the same BGA
(as the cells and path rounds make on a board), so that [solve] least_full = "once" has a call to skip. Run by
assign.run in place of the worker:
    python -m Tools.KiCadDesignTools.tests.fanout_prune.case <the worker's arguments>"""
import sys

from Tools.KiCadDesignTools.planning.fanout import data, model
from Tools.KiCadDesignTools.tests.fanout_least import case  # noqa: F401  (patches model.assign)

_low_batch = model.low_batch


def low_batch(*a, **k):
    _low_batch(*a, **k)
    return _low_batch(*a, **k)


model.low_batch = low_batch

if __name__ == "__main__":
    try:
        sys.exit(model.main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
