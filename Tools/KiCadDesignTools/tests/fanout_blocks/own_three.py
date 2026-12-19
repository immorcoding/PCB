"""The own-pad rows of issue 268 (part of the fanout_blocks benchmark, check.py; needs numpy and scipy: run in the
solver's Python). Run J9 (RK3568, VDD_NPU's yielding pad block on L6, x 2.275 .. 3.575, y -1.625 .. 0.325, its five
via sites inside as the board has them) failed the geometry's yield report at 0.28 < 0.35: C46's ground pad (0603,
centre (2.925, -0.9876)) and C101's VDDA_0V9 pad and via (0402, centre (3.2501, 0.4875)) leave a neck between them
with C45's own pad (0201 on the block, its pad at (2.55, 0)) behind it. Each of the two passes alone, the two together
pass on the vias (caps._yield_pairs before issue 268: no row), C45 bites nothing. The candidates as J9's product has
them (pads, stubs, own vias), judged by caps._yield_pairs on a stand-in of the parts' record:
  j9       the three at J9's positions: one row, over C46, C101 and C45 (a triple), no row of two
  later    the same with C45 appended after the two cutters were judged (the pair's neck kept, C._yneck): the same row
  j8       C46 at J8's position (centre (2.1125, -1.3), its ground pad off the block, its stub to the via): no row
  report   the block cut by all three as yield_report judges it (YieldBlock.judge with C45's pad): not joined at J9's
           positions, joined at J8's
Prints one JSON line.
    python -m Tools.KiCadDesignTools.tests.fanout_blocks.own_three"""
import json, types

from Tools.KiCadDesignTools.planning.fanout import caps

NET = "VDD_NPU"
CLR, VIA_R = 0.09, 0.15
KEEP = max(VIA_R + CLR, 0.15 / 2 + 0.2)          # a via's centre to another net's copper (hole 0.15, hole clearance 0.2)
BLOCK = [(2.275, -1.625), (3.575, -1.625), (3.575, 0.325), (2.275, 0.325)]
SITES = [(2.6, -1.3), (2.6, -0.65), (3.25, -1.3), (3.575, -0.975), (3.25, -0.65)]     # VDD_NPU's via sites in it
XY = {(17, 12): (1.95, -1.3), (17, 14): (1.95, 0.0), (18, 12): (2.6, -1.3), (19, 14): (3.25, 0.0), (19, 16): (3.25, 1.3),
      (20, 13): (3.9, -0.65)}
X, Y = (1.0, 0.0), (0.0, 1.0)


def box(c, half, rr, u=(-1.0, 0.0), v=(0.0, 1.0)):
    return caps.Box(c, u, v, half[0], half[1], rr)


def rec(rail, rbox, rsite, gbox, gsite, gpath=None, block=False):
    return {"rail": {"net": rail, "site": rsite, "path": None}, "gnd": {"net": "GND", "site": gsite, "path": gpath},
            "boxes": {"rail": rbox, "gnd": gbox}, "width": 0.254, "block": block, "cells": [], "forbid": {}}


C46_J9 = rec(NET, box((3.625, -0.9876), (0.4, 0.45), 0.2), (20, 13), box((2.225, -0.9876), (0.4, 0.45), 0.2), (17, 12))
C46_J8 = rec(NET, box((2.8125, -1.3), (0.4, 0.45), 0.2), (18, 12), box((1.4125, -1.3), (0.4, 0.45), 0.2), (17, 12),
             gpath=[(1.4125, -1.3), (1.95, -1.3)])
C101 = rec("VDDA_0V9", box((3.2501, 0.0375), (0.275, 0.275), 0.1375, Y, X), (19, 14),
           box((3.2501, 0.9375), (0.275, 0.275), 0.1375, Y, X), (19, 16))
C45 = rec(NET, box((2.55, 0.0), (0.125, 0.15), 0.0625), None, box((2.0, 0.0), (0.125, 0.15), 0.0625), (17, 14), block=True)


def judge(cands, split=None):
    """caps._yield_pairs over `cands` (all at once, or the first `split` first and the rest appended) -> its rows by
    name and its counters."""
    yb = caps.YieldBlock(NET, {"polys": [BLOCK]}, SITES, VIA_R, CLR)
    C = types.SimpleNamespace(yields={NET: yb}, _ygone={NET: {}}, _ysite={NET: {}}, _yown={}, _yneck={}, nogood=set(),
                              yield_pairs={"pairs": 0, "sites": 0, "seconds": 0.0}, cands=[], site_xy=XY)
    names = [n for n, _ in cands]
    for i, (n, r) in enumerate(cands):
        C.cands.append(dict(r))
        if split is not None and i + 1 == split:
            caps._yield_pairs(C, 0, KEEP)
    caps._yield_pairs(C, split or 0, KEEP)
    return yb, sorted([names[k] for k in ks] for ks in C.nogood), {k: v for k, v in C.yield_pairs.items() if k != "seconds"}


def report(yb, recs):
    """the block cut by the candidates' other-net copper and own vias, its own pads joined (yield_report's judgement)"""
    shapes = [s for r in recs for s in caps._shapes(r, NET) + [("disc", XY[tuple(r[k]["site"])], KEEP - CLR) for k in ("rail", "gnd")
                                                               if r[k]["site"] is not None and r[k]["net"] != NET]]
    own = [b for r in recs for b in caps._own_pad(None, r, NET)]
    return yb.judge([s for s in shapes if yb.near([s], yb.clr).any()], own, SITES)[0]


def main():
    out = {}
    yb, rows, cnt = judge([("C46", C46_J9), ("C101", C101), ("C45", C45)])
    out["j9"] = {"rows": rows, "counts": cnt, "alone": {n: yb.judge(caps._shapes(r, NET), caps._own_pad(None, r, NET))[0]
                                                         for n, r in (("C46", C46_J9), ("C101", C101))}}
    out["later"] = judge([("C46", C46_J9), ("C101", C101), ("C45", C45)], split=2)[1]
    out["j8"] = judge([("C46", C46_J8), ("C101", C101), ("C45", C45)])[1]
    out["report"] = {"j9": report(yb, [C46_J9, C101, C45]), "j8": report(yb, [C46_J8, C101, C45])}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
