"""Issue 299: move263.py's worker with level 1's frozen tracks taken out of the low-priority models (model.assign with
`fixed`): the control that shows what holds the pairs since the constraint of issue 263 is gone."""
import sys

from Tools.KiCadDesignTools.planning.fanout import model
from Tools.KiCadDesignTools.tests.fanout_pairs.move263 import run

if __name__ == "__main__":
    solve = model.assign

    def without(P, B, share, placed, limit, capacity, plan=None, fixed=None, *a, **k):
        keep = B._frozen
        if fixed is not None and keep:
            B._frozen = dict(keep, flow={}, lone={}, bend=set())
        try:
            return solve(P, B, share, placed, limit, capacity, plan, fixed, *a, **k)
        finally:
            B._frozen = keep
    model.assign = without
    sys.exit(run())
