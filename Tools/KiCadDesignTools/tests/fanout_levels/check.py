"""Regression benchmark for the three levels of the BGA fan-out (issue 243, stage 1 of issue 242; since issue 259 the
only way): level 1 the high-priority balls as the high-priority level solves them but without parts and lanes (only
the signals' via sites and layers kept), level 2 the power level (supply and ground vias again, the lanes, the
back-side parts) with the signals' layers held, each on any of its own sites (round 2's "site"), level 3 the
low-priority balls as before. Issue 299: level 1 complete (its paths laid) and frozen, mode "frozen": the signals keep
their sites, layers and tracks after it.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_levels.check

Synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 signal and the parts' side), four rows of six:
signals S1-S10, VA (power) and GND, VS a must small supply 0.2 on L4 (small_first = "lanes": the lanes' planner runs
in level 2 with level 1's vias taken), RZ a via-only ball with a 0201 to ground on it (R1: a part's rail on a signal
ball, level 2), one 0201 on VA (C1), low-priority balls Q1-Q6:
   data     data.power_level: the VA, GND, VS and RZ balls; the deleted keys levels and level1 (issue 259) and
            small_first = "must" refused (exit 2)
   levels   every ball out (high-priority, via-only, low-priority), both parts placed, the product check clean; the
            record's level 1 = the ten signals (the eight power-level balls solved with them), mode "frozen", none lost
            in level 2, level 3 the six low-priority balls
   (Before issue 259 the cases "two", "three" (level1 "pin") and "site" compared the levels with the two-level way.)
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = """
A S1 S2  S3  S4  S5  Q1
B S6 VA  GND S7  RZ  Q2
C S8 GND VA  VS  GND Q3
D S9 S10 Q4  GND Q5  Q6
"""
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VS"]')
PARTS = {"C1": ("0201", "VA", "GND"), "R1": ("0201", "RZ", "GND")}


def fan(solve=""):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\n%s[caps]\n'
            '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[bga.U1.via_only]]\nnets = ["RZ"]\n'
            '[[bga.U1.track]]\nnets = ["VS"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\n'
            '[bga.U1.low]\nnets = ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]\n'
            '[[bga.U1.cap]]\nrefs = ["C1", "R1"]\n') % solve


def counts(U):
    T, B = U["totals"], U["balls"]
    out = lambda n: bool(B[n]["layer"] or (B[n].get("kind") == "via" and B[n].get("via")))
    return {"out": T["out"], "high": sum(1 for n, b in B.items() if b.get("kind") in ("signal", "track", "via") and out(n)),
            "low": sum(1 for n, b in B.items() if b.get("kind") == "low" and out(n)),
            "parts": (U.get("capacitors") or {}).get("totals", {}).get("placed"),
            "pairs": T.get("pairs_unit"), "left": len(U["left"])}


def main():
    root = tempfile.mkdtemp(prefix="fanlev_")
    bad = []
    try:
        P = data.load(syn.folder(root, "d", ROWS, fan(), PARTS, board=BOARD))
        B = P.bgas["U1"]
        two = data.power_level(B)
        want = {n for n, b in B.balls.items() if b.net in ("VA", "GND", "VS", "RZ")}
        if two != want:
            bad.append("data: power_level %s, want %s" % (sorted(two), sorted(want)))
        for name, text in (("levels", fan('levels = "three"\n')), ("level1", fan('level1 = "site"\n')),
                           ("must", fan().replace('"lanes"', '"must"'))):
            try:
                data.load(syn.folder(root, "e_" + name, ROWS, text, PARTS, board=BOARD))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        d = syn.folder(root, "levels", ROWS, fan(), PARTS, board=BOARD)
        code, prod, problems = assign.run(d, quiet=True)
        if code != 0 or problems:
            bad.append("levels: exit %d %s" % (code, problems[:3]))
        U = prod["bga"]["U1"]
        got = counts(U)
        high = sum(1 for n, b in U["balls"].items() if b.get("kind") in ("signal", "track", "via"))
        if got["left"] or got["high"] != high or got["low"] != 6 or got["parts"] != 2:
            bad.append("levels: %s (high of %d, low of 6, parts of 2)" % (got, high))
        Lv = U.get("levels") or {}
        if (Lv.get("1") or {}).get("balls") != 10 or (Lv.get("1") or {}).get("power") != 8 or \
                (Lv.get("1") or {}).get("mode") != "frozen" or \
                (Lv.get("2") or {}).get("level1_lost") != [] or (Lv.get("3") or {}).get("balls") != 6:
            bad.append("levels: the record %s" % {kk: {x: v.get(x) for x in ("balls", "out", "power", "mode", "level1_lost")}
                                                  for kk, v in Lv.items()})
        if bad:
            print("FAIL fanout_levels: " + "; ".join(bad))
            return 1
        print("OK fanout_levels: power_level VA GND VS RZ; levels, level1 and small_first = \"must\" refused; %s; "
              "level 1 %d / %d out, level 2 %d / %d, level 3 %d / %d" % (
                  ", ".join("%s %s" % kv for kv in got.items()), Lv["1"]["out"], Lv["1"]["balls"],
                  Lv["2"]["out"], Lv["2"]["balls"], Lv["3"]["out"], Lv["3"]["balls"]))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
