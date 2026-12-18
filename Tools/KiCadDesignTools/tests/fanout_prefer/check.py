"""Regression benchmark for a best-effort small supply's preferred layer (issue 235 step 8, [[bga.<ref>.track]] prefer):
the assignment (planner, counts, solves with the costs, parts' placing, back-off, paths) uses only the entry's prefer
layer(s), the same model as an entry with layers = prefer; the small supplies' windows use all its layers
(tests/fanout_window, case layers).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_prefer.check

Synthetic array (tests/fanout_caps/syn.py, pitch 0.65; layers L1 the pads, L3 power, L4 signal): seven columns, five
rows, balls without a net but VS (C1, a best-effort small supply 0.2 leaving east) and VB (C5):
   data             layers = ["L4", "L3"], prefer = "L4": the ball's layers [L4] (the assignment's), win_layers
                    [L3, L4]; prefer = ["L4", "L3"] (a list): both; prefer = "L6" (not among its layers): exit 2;
                    [solve] small_window_layers (the form it replaces): exit 2
   prefer L4        VS on L4, the product the same as with layers = ["L4", "L3"] written as ... prefer: and the
                    same as the one-layer entry layers = ["L4"] with L3 still among the BGA's layers (a must entry
                    lists it, as on the RK3568)
   prefer L3        VS on L3
   L3 closed        prefer L3, VB's block on L3 over the east half of the field: VS left (the assignment does not
                    try L4: prefer is a rule, not a cost; L4 is the capacitors' layer here, where a block is a pad
                    block)
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = "\nA - - - - - - -\nB - - - - - - -\nC VS - - - VB - -\nD - - - - - - -\nE VM - - - - - -\n"
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VS", "VM"]')
BLOCK = '[[bga.U1.block]]\nnet = "VB"\nlayer = "L3"\nrect = [0.2, -1.7, 2.4, 1.7]\nmargin = 0.05\nvias = 1\n'
MUST = '[[bga.U1.track]]\nnets = ["VM"]\nmust = true\nlayers = ["L4", "L3"]\nwidth = 0.2\n'   # L3 among the BGA's layers


def fan(layers, prefer, block=False, solve=""):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\n%s[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n%s%s'
            '[[bga.U1.track]]\nnets = ["VS"]\nlayers = %s\nwidth = 0.2\n%s'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VS", "VM"]\nsides = ["E"]\n') % (
        solve, BLOCK if block else "", MUST, layers, ("prefer = %s\n" % prefer) if prefer else "")


def main():
    root = tempfile.mkdtemp(prefix="fanpref_")
    bad, got = [], {}
    try:
        P = data.load(syn.folder(root, "d1", ROWS, fan('["L4", "L3"]', '"L4"'), {}, board=BOARD))
        b = P.bgas["U1"].balls["C1"]
        if b.layers != ["L4"] or b.win_layers != ["L3", "L4"]:
            bad.append("data: layers %s, win_layers %s" % (b.layers, b.win_layers))
        b2 = data.load(syn.folder(root, "d2", ROWS, fan('["L4", "L3"]', '["L4", "L3"]'), {}, board=BOARD)).bgas["U1"].balls["C1"]
        if b2.layers != ["L3", "L4"]:
            bad.append("data: prefer as a list, layers %s" % b2.layers)
        for name, text in (("prefer L6", fan('["L4", "L3"]', '"L6"')),
                           ("small_window_layers", fan('["L4"]', None, solve='small_window_layers = ["L4", "L3"]\n'))):
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, text, {}, board=BOARD))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        prods = {}
        for name, layers, prefer, block, want in (("prefer L4", '["L4", "L3"]', '"L4"', False, "L4"),
                                                  ("one layer", '["L4"]', None, False, "L4"),
                                                  ("prefer L3", '["L4", "L3"]', '"L3"', False, "L3"),
                                                  ("L3 closed", '["L4", "L3"]', '"L3"', True, None)):
            d = syn.folder(root, name.replace(" ", "_"), ROWS, fan(layers, prefer, block), {}, board=BOARD)
            code, prod, problems = assign.run(d, quiet=True)
            U = prod["bga"]["U1"]
            got[name] = U["balls"]["C1"]["layer"]
            prods[name] = (U["balls"], U["totals"])
            if want and (U["balls"]["C1"]["layer"] != want or problems):
                bad.append("%s: VS on %s (want %s), exit %d %s" % (name, got[name], want, code, problems[:2]))
            if not want and U["balls"]["C1"]["layer"]:
                bad.append("%s: VS on %s (want left: the assignment keeps to prefer)" % (name, got[name]))
        if prods["prefer L4"] != prods["one layer"]:
            bad.append("prefer L4: the product differs from the one-layer entry's")
        if bad:
            print("FAIL fanout_prefer: " + "; ".join(bad))
            return 1
        print("OK fanout_prefer: data (layers [L4], win_layers [L3, L4]; a list; prefer off its layers and small_window_layers "
              "refused), " + ", ".join("%s: VS on %s" % (k, v or "-") for k, v in got.items()) +
              "; prefer L4 gives the one-layer entry's product")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
