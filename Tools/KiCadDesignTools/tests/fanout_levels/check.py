"""Regression benchmark for the three levels of the BGA fan-out (issue 243, stage 1 of issue 242: [solve] levels =
"three"): level 1 the high-priority balls as today's high-priority level solves them but without parts and lanes (only
the signals' via sites and layers kept), level 2 the power level (supply and ground vias again, the lanes, the
back-side parts) with the signals held ([solve] level1 = "pin": site and layer; "site": layer, any of its sites),
level 3 the low-priority balls as before.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_levels.check

Synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 signal and the parts' side), four rows of six:
signals S1-S10, VA (power) and GND, VS a must small supply 0.2 on L4 (small_first = "lanes": the lanes' planner runs
in level 2 with level 1's vias taken), RZ a via-only ball with a 0201 to ground on it (R1: a part's rail on a signal
ball, level 2), one 0201 on VA (C1), low-priority balls Q1-Q6:
   data     data.power_level: the VA, GND, VS and RZ balls; levels = "four", level1 = "move" and "three" with
            small_first = "must" refused (exit 2)
   two      levels = "two" written: the product the one without the key (its seconds aside), no `levels` record
   three    (level1 "pin") and site (level1 "site"): as many balls out per kind (high-priority, via-only,
            low-priority), parts placed, pairs as without the key; the record's level 1 = the ten signals (the eight
            power-level balls solved with them), its mode, none lost in level 2, level 3 the six low-priority balls;
            the product check clean
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, sys, tempfile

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
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\n%s[caps]\nsolve = "count"\n'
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


def timeless(x):
    """The product without its seconds (they differ between two runs of the same model)."""
    if isinstance(x, dict):
        return {k: timeless(v) for k, v in x.items() if k != "seconds"}
    if isinstance(x, list):
        return [timeless(v) for v in x]
    return x


def main():
    root = tempfile.mkdtemp(prefix="fanlev_")
    bad, got = [], {}
    try:
        P = data.load(syn.folder(root, "d", ROWS, fan(), PARTS, board=BOARD))
        B = P.bgas["U1"]
        two = data.power_level(B)
        want = {n for n, b in B.balls.items() if b.net in ("VA", "GND", "VS", "RZ")}
        if two != want:
            bad.append("data: power_level %s, want %s" % (sorted(two), sorted(want)))
        for name, text in (("four", fan('levels = "four"\n')), ("level1", fan('levels = "three"\nlevel1 = "move"\n')), ("must", fan('levels = "three"\n').replace('"lanes"', '"must"'))):
            try:
                data.load(syn.folder(root, "e_" + name, ROWS, text, PARTS, board=BOARD))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        prods = {}
        for name, solve in (("absent", ""), ("two", 'levels = "two"\n'), ("three", 'levels = "three"\n'),
                            ("site", 'levels = "three"\nlevel1 = "site"\n')):
            d = syn.folder(root, name, ROWS, fan(solve), PARTS, board=BOARD)
            code, prod, problems = assign.run(d, quiet=True)
            prods[name] = prod
            if code != 0 or problems:
                bad.append("%s: exit %d %s" % (name, code, problems[:3]))
            got[name] = counts(prod["bga"]["U1"])
        if json.dumps(timeless(prods["two"]), sort_keys=True) != json.dumps(timeless(prods["absent"]), sort_keys=True):
            bad.append("two: the product differs from the one without the key (the seconds aside)")
        if "levels" in prods["absent"]["bga"]["U1"]:
            bad.append("absent: a levels record")
        for k in ("three", "site"):
            if got[k] != got["absent"]:
                bad.append("%s: %s, without the key %s" % (k, got[k], got["absent"]))
        for k in ("three", "site"):
            Lv = prods[k]["bga"]["U1"].get("levels") or {}
            if (Lv.get("1") or {}).get("balls") != 10 or (Lv.get("1") or {}).get("power") != 8 or \
                    (Lv.get("1") or {}).get("mode") != ("site" if k == "site" else "pin") or \
                    (Lv.get("2") or {}).get("level1_lost") != [] or (Lv.get("3") or {}).get("balls") != 6:
                bad.append("%s: the levels record %s" % (k, {kk: {x: v.get(x) for x in ("balls", "out", "power", "mode", "level1_lost")}
                                                          for kk, v in Lv.items()}))
        Lv = prods["three"]["bga"]["U1"]["levels"]
        if bad:
            print("FAIL fanout_levels: " + "; ".join(bad))
            return 1
        print("OK fanout_levels: power_level VA GND VS RZ; levels = \"four\", level1 = \"move\" and three with must refused; \"two\" as absent "
              "(seconds aside); three and site as absent (%s); level 1 %d / %d out, level 2 %d / %d, level 3 %d / %d" % (
                  ", ".join("%s %s" % kv for kv in got["three"].items()), Lv["1"]["out"], Lv["1"]["balls"],
                  Lv["2"]["out"], Lv["2"]["balls"], Lv["3"]["out"], Lv["3"]["balls"]))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
