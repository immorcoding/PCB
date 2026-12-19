"""Regression benchmark for the low-priority level's cost solve at its time limit (issue 241; since issue 259 always, the
key least_at_limit gone): `least` (the count fixed: the fewest low-priority vias, then [cost] ring / layer) used when it
ends at its time limit with a solution that the low-priority count, with every low-priority ball pinned there, accepts
with the same number out; no later call skipped after such a time limit; the product's solve.low.least_log.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_least.check

The worker is tests/fanout_least/case.py: planning.fanout.model with every cost solve that ends proven reported as
ended at its time limit (its solution kept), so that the time limit does not depend on the machine's speed. Synthetic
array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4): 13 x 13, ground on every fourth diagonal, every other ball
a low-priority signal (the RK3568 core board's case: no high-priority signal), [cost] layer = { L4 = 1 }, ring = [10, 10]:
   use      every cost solve run (none skipped), each "time limit, used" with its check's count the same; the
            low-priority balls out those of the counted assignment (least.before); fewer low-priority vias than it (the
            objective's gain > 0)
   none     the whole cost solves without a solution at the time limit (case.py "none"): the count solution solved
            again square by square (model._least_windows), "time limit, windows from the count solution used" with a
            gain > 0 for the first, the low-priority balls out those of the counted assignment
   gap      least_gap = 0.001, the whole cost solves stopped within the gap (case.py "gap": proven, the bound 10 below):
            "within gap, used" after the check, the low-priority balls out those of the counted assignment
   data     least_at_limit (gone, issue 259), least_nodes = 0, least_gap = 2: refused
(Before issue 259 the cases "absent" and "discard" checked the counted assignment kept and the later calls skipped,
the way least_at_limit = "discard" had it.)
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import os, shutil, sys, tempfile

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
    bad, got, U = [], {}, {}
    try:
        assign.WORKER = "Tools.KiCadDesignTools.tests.fanout_least.case"
        for name, solve, mode in (("use", "", "limit"), ("none", "", "none"), ("gap", "least_gap = 0.001\n", "gap")):
            os.environ["FANOUT_LEAST_CASE"] = mode
            d = syn.folder(root, name, ROWS, fan(solve), {})
            code, prod, problems = assign.run(d, quiet=True)
            if code != 0 or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            U[name] = prod["bga"]["U1"]
        lows = lambda u: sum(1 for b in u["balls"].values() if b["kind"] == "low" and b.get("layer"))
        counted = lambda u: sum(((u["solve"]["low"].get("least") or {}).get("before") or {}).get("layers", {}).values())
        lu = U["use"]["solve"]["low"]
        log = lu.get("least_log") or []
        if len(log) < 2 or any(str(g.get("status", "")).startswith("skipped") for g in log) \
                or any(g.get("status") != "time limit, used" or g.get("kept") != "least" for g in log) \
                or any((g.get("objective") or {}).get("gain", 0) <= 0 for g in log[:1]):
            bad.append("use: least_log %s" % log)
        before_v = ((lu.get("least") or {}).get("before") or {}).get("vias")
        vu = sum(1 for b in U["use"]["balls"].values() if b["kind"] == "low" and b.get("via") and b.get("layer"))
        if lows(U["use"]) != counted(U["use"]) or before_v is None or vu >= before_v:
            bad.append("use: low out %d (counted %d), low-priority vias %d (counted %s)" % (lows(U["use"]), counted(U["use"]), vu, before_v))
        for name, want in (("none", "time limit, windows from the count solution used"), ("gap", "within gap, used")):
            lg = U[name]["solve"]["low"].get("least_log") or []
            if not lg or lg[0].get("status") != want or (lg[0].get("objective") or {}).get("gain", 0) <= 0 \
                    or lows(U[name]) != counted(U[name]) or any(str(g.get("status", "")).startswith("skipped") for g in lg):
                bad.append("%s: least_log %s, low out %d (counted %d)" % (name, lg, lows(U[name]), counted(U[name])))
            got[name] = "%s (gain %s)" % (lg[0].get("status") if lg else None, (lg[0].get("objective") or {}).get("gain") if lg else None)
        got["use"] = "%d cost solves, all used at the limit (gain %s), out %d, low %d, low-priority vias %s -> %d" % (
            len(log), [(g.get("objective") or {}).get("gain") for g in log], U["use"]["totals"]["out"], lows(U["use"]), before_v, vu)
        refused = 0
        for name, solve in (("least_at_limit", 'least_at_limit = "use"\n'), ("nodes 0", "least_nodes = 0\n"),
                            ("gap 2", "least_gap = 2\n")):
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
    print("OK fanout_least: use: %s; none: %s; "
          "gap: %s; data %s" % (got["use"], got["none"], got["gap"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
