"""Regression benchmark for a best-effort small supply's preferred layer (issue 235 step 8, [[bga.<ref>.track]] prefer):
the assignment (planning.fanout.assign) prices a track off its entry's preferred layer above every other cost and below
one ball out (model.weights), so it leaves that layer only where the layer does not work.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_prefer.check

Synthetic array (tests/fanout_caps/syn.py, pitch 0.65; layers L1 the pads, L3 power, L4 signal): seven columns, five
rows, balls without a net but VS (C1, a best-effort small supply 0.2 on L4 + L3 leaving east) and VB (C5):
   prefer L4        VS on L4
   prefer L3        VS on L3 (the same data, the other preference: the key decides, not the solver's choice)
   L3 closed        prefer L3, VB's block on L3 over the east half of the field (another net's block closes its
                    strips to VS; L4 is the capacitors' layer here, where a block is a pad block): VS on L4, out all
                    the same
   no preference    VS out (either layer; today's behaviour)
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = "\nA - - - - - - -\nB - - - - - - -\nC VS - - - VB - -\nD - - - - - - -\nE - - - - - - -\n"
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VS"]')
BLOCK = '[[bga.U1.block]]\nnet = "VB"\nlayer = "L3"\nrect = [0.2, -1.7, 2.4, 1.7]\nmargin = 0.05\nvias = 1\n'


def fan(prefer, block=False):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n%s'
            '[[bga.U1.track]]\nnets = ["VS"]\nlayers = ["L4", "L3"]\nwidth = 0.2\n%s'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VS"]\nsides = ["E"]\n') % (BLOCK if block else "",
                                                                                 'prefer = "%s"\n' % prefer if prefer else "")


def main():
    root = tempfile.mkdtemp(prefix="fanpref_")
    bad, got = [], {}
    try:
        for name, prefer, block, want in (("prefer L4", "L4", False, "L4"), ("prefer L3", "L3", False, "L3"),
                                          ("L3 closed", "L3", True, "L4"), ("no preference", None, False, None)):
            d = syn.folder(root, name.replace(" ", "_"), ROWS, fan(prefer, block), {}, board=BOARD)
            code, prod, problems = assign.run(d, quiet=True)
            b = prod["bga"]["U1"]["balls"]["C1"]
            got[name] = b["layer"]
            if problems or not b["layer"] or (want and b["layer"] != want):
                bad.append("%s: VS on %s (want %s), assign exit %d %s" % (name, b["layer"], want or "any", code, problems[:2]))
        if bad:
            print("FAIL fanout_prefer: " + "; ".join(bad))
            return 1
        print("OK fanout_prefer: " + ", ".join("%s: VS on %s" % kv for kv in got.items()))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
