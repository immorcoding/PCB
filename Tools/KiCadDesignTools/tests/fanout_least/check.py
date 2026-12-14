"""Regression benchmark for the low-priority level's cost solve at its time limit (issue 241, [solve] least_at_limit):
`least` (the count fixed: the fewest low-priority vias, then [cost] ring / layer) used when it ends at its time limit
with a solution that the low-priority count, with every low-priority ball pinned there, accepts with the same number out;
no later call skipped after such a time limit; the product's solve.low.least_log.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_least.check

The worker is tests/fanout_least/case.py: planning.fanout.model with every cost solve that ends proven reported as
ended at its time limit (its solution kept), so that the time limit does not depend on the machine's speed. Synthetic
array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4): 13 x 13, ground on every fourth diagonal, every other ball
a low-priority signal (the RK3568 core board's case: no high-priority signal), [cost] layer = { L4 = 1 }, ring = [10, 10]:
   absent   the cost solve "time limit", the counted assignment kept, the later calls skipped (as before issue 241)
   discard  written: fan_assign.json byte for byte the product of absent (the times aside)
   use      every cost solve run (none skipped), each "time limit, used" with its check's count the same; the counts
            (balls out, low-priority balls out) those of absent; fewer low-priority vias (the objective's gain > 0)
   none     use, the whole cost solves without a solution at the time limit (case.py "none"): the count solution solved
            again square by square (model._least_windows), "time limit, windows from the count solution used" with a
            gain > 0 for the first, the counts those of absent
   gap      use with least_gap = 0.001, the whole cost solves stopped within the gap (case.py "gap": proven, the bound
            10 below): "within gap, used" after the check, the counts those of absent
   data     least_at_limit = "keep", least_nodes = 0, least_gap = 0.001 without "use", least_gap = 2: refused
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

N = 13
LETTERS = "ABCDEFGHJKLMNPRTUVWY"
ROWS = "\n" + "\n".join(LETTERS[r] + " " + " ".join("GND" if (r + c) % 4 == 0 else "S%d_%d" % (r, c) for c in range(N))
                        for r in range(N)) + "\n"


def fan(solve=""):
    return ('[solve]\ntime = 60\n%s[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*"]\n[bga.U1.low]\nnets = ["S*"]\n'
            '[cost]\nlayer = { L4 = 1 }\nring = [10, 10]\n') % solve


def main():
    root = tempfile.mkdtemp(prefix="fanleast_")
    worker = assign.WORKER
    bad, got, U, texts = [], {}, {}, {}
    try:
        assign.WORKER = "Tools.KiCadDesignTools.tests.fanout_least.case"
        for name, solve, mode in (("absent", "", "limit"), ("discard", 'least_at_limit = "discard"\n', "limit"),
                                  ("use", 'least_at_limit = "use"\n', "limit"), ("none", 'least_at_limit = "use"\n', "none"),
                                  ("gap", 'least_at_limit = "use"\nleast_gap = 0.001\n', "gap")):
            os.environ["FANOUT_LEAST_CASE"] = mode
            d = syn.folder(root, name, ROWS, fan(solve), {})
            code, prod, problems = assign.run(d, quiet=True)
            if code != 0 or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            U[name] = prod["bga"]["U1"]
            texts[name] = re.sub(r'"seconds": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
        if texts["discard"] != texts["absent"]:
            bad.append("discard: fan_assign.json differs from absent")
        la, lu = U["absent"]["solve"]["low"], U["use"]["solve"]["low"]
        if la["least"].get("kept") != "count" or not str(la["least"].get("status", "")).startswith(("time limit", "skipped")):
            bad.append("absent: least %s (want the counted assignment kept)" % la["least"])
        log = lu.get("least_log") or []
        if len(log) < 2 or any(str(g.get("status", "")).startswith("skipped") for g in log) \
                or any(g.get("status") != "time limit, used" or g.get("kept") != "least" for g in log) \
                or any((g.get("objective") or {}).get("gain", 0) <= 0 for g in log[:1]):
            bad.append("use: least_log %s" % log)
        ca = (U["absent"]["totals"]["out"], U["absent"]["totals"].get("low_out"))
        cu = (U["use"]["totals"]["out"], U["use"]["totals"].get("low_out"))
        va = sum(1 for b in U["absent"]["balls"].values() if b["kind"] == "low" and b.get("via") and b.get("layer"))
        vu = sum(1 for b in U["use"]["balls"].values() if b["kind"] == "low" and b.get("via") and b.get("layer"))
        if cu != ca or vu >= va:
            bad.append("use: out / low out %s (absent %s), low-priority vias %d (absent %d)" % (cu, ca, vu, va))
        for name, want in (("none", "time limit, windows from the count solution used"), ("gap", "within gap, used")):
            lg = U[name]["solve"]["low"].get("least_log") or []
            cn = (U[name]["totals"]["out"], U[name]["totals"].get("low_out"))
            if not lg or lg[0].get("status") != want or (lg[0].get("objective") or {}).get("gain", 0) <= 0 or cn != ca \
                    or any(str(g.get("status", "")).startswith("skipped") for g in lg):
                bad.append("%s: least_log %s, counts %s (absent %s)" % (name, lg, cn, ca))
            got[name] = "%s (gain %s)" % (lg[0].get("status") if lg else None, (lg[0].get("objective") or {}).get("gain") if lg else None)
        got["use"] = "%d cost solves, all used at the limit (gain %s), out %d, low %d, low-priority vias %d -> %d" % (
            len(log), [(g.get("objective") or {}).get("gain") for g in log], cu[0], cu[1], va, vu)
        refused = 0
        for name, solve in (("keep", 'least_at_limit = "keep"\n'), ("nodes 0", "least_nodes = 0\n"),
                            ("gap without use", "least_gap = 0.001\n"), ("gap 2", 'least_at_limit = "use"\nleast_gap = 2\n')):
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, fan(solve), {}))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                refused += 1
        got["data"] = "%d refused" % refused
    finally:
        assign.WORKER = worker
        os.environ.pop("FANOUT_LEAST_CASE", None)
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_least: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_least: absent: the counted assignment kept, later calls skipped; discard = absent; use: %s; none: %s; "
          "gap: %s; data %s" % (got["use"], got["none"], got["gap"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
