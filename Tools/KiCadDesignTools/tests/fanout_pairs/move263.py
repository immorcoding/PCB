"""Issue 263, the solver worker of fanout_pairs' move263 case (check.py swaps assign.WORKER to it): model.main with
model.PLANE_NEED_LIST = False (way b: every plane via free in level 3 without the back-off's list), the constraint
(_unit_ban) as it is; move263_noban.py the same with the constraint off, to show what it holds."""
import sys

from Tools.KiCadDesignTools.planning.fanout import data, model


def run(ban=True):
    model.PLANE_NEED_LIST = False
    if not ban:
        model._unit_banned = lambda *a: False
    try:
        return model.main(sys.argv[1:])
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(run())
