"""The own-pad half of the fanout_blocks benchmark (check.py), issue 252: a yielding pad block's own part (standing on
it, no via of its own) keeps its own pad joined to the block's vias, in the placing side's checks as the geometry's
yield report has it (caps._own_pad in _yield_cut and YieldBlock.joined; J5's VDD_NPU C46: its GND pad's cut cut its
own pad off, the placing model passed it, the geometry failed it). Run in the solver Python on part 2's one-rectangle
folder (VA block [-1.2, -0.55, -0.1, 0.55], its via at (-0.65, 0)):
  single  an own 0201 whose rail pad stands in the block's corner (-1.12, 0.47) and whose GND pad (-0.85, 0.2) walls
          that corner off: the vias alone stay joined (the old check passes it), with its own pad not (_yield_cut: VA)
  free    the same rail pad with no cut: joined
  pair    two other-net pads, (-1.15, -0.5) and (-0.6, 0.15), whose bites meet: each alone leaves the own pad joined,
          together not (the vias still joined): YieldBlock.joined with the own pad refuses the pair
Prints one JSON line.
    python -m Tools.KiCadDesignTools.tests.fanout_blocks.own_pad <board dir>"""
import json, sys

from Tools.KiCadDesignTools.planning.fanout import caps, data


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
    C = caps.build(P, B)
    yb = C.yields["VA"]
    Box = caps.Box
    own_b = Box((-1.12, 0.47), (1, 0), (0, 1), 0.075, 0.07)
    pad = lambda x, y: Box((x, y), (1, 0), (0, 1), 0.15, 0.125)
    rec = {"block": True, "rail": {"net": "VA", "path": None, "site": None}, "gnd": {"net": "GND", "path": None, "site": None},
           "boxes": {"rail": own_b, "gnd": pad(-0.85, 0.2)}, "width": 0.1}
    out = {"single": {"vias": yb.judge(caps._shapes(rec, "VA"))[0], "own": yb.judge(caps._shapes(rec, "VA"), caps._own_pad(C, rec, "VA"))[0],
                      "yield_cut": caps._yield_cut(C, rec)},
           "free": yb.judge([], [own_b])[0]}
    a, b = [("box", pad(-1.15, -0.5))], [("box", pad(-0.6, 0.15))]
    ga, gb = yb.gone(a), yb.gone(b)
    out["pair"] = {"alone": [yb.judge(a, [own_b])[0], yb.judge(b, [own_b])[0]], "meet": bool((ga[1] & gb[0]).any()),
                   "vias": yb.joined(ga[0] | gb[0]), "own": yb.joined(ga[0] | gb[0], [own_b])}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
