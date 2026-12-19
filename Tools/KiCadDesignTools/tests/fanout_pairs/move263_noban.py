"""Issue 263: move263.py's worker with the constraint off (model._unit_banned never bans): what the case shows without it."""
import sys

from Tools.KiCadDesignTools.tests.fanout_pairs.move263 import run

if __name__ == "__main__":
    sys.exit(run(ban=False))
