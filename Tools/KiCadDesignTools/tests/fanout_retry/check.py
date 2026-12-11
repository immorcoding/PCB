"""Regression benchmark (issue 228, round 4 follow-up): a solve the later steps of the assignment hang on is not
dropped because of the wall clock (rd2: the placeholders' count before the parts found nothing in 180 s on a busy
machine, and the run went on without the placeholders' watch and the via need, losing M24, L23, a pair and a part).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_retry.check

The cases run in the solver's Python (probe.py, through core.heavy) with model.assign replaced by a stand-in that
answers by call, so that "nothing in its time" is forced (a limit of 0.01 s):
   retry  the placeholders' count (model._ghost_count): nothing at 0.01 s, the retry at model.RETRY x (0.04 s) finds it.
   stop   nothing at either: data.FanError naming model._ghost_count (the assign step stops, exit 2).
   go     the same with [solve] unknown = "go": None, the BGA marked (_ghost_unknown; the product's
          capacitors.placeholders {"unknown": true}, a failure of product.verify).
   limited (issue 232 round 3) the count stopped at 0.01 s with 1 of 2 out, not proven (r1 / r2: 53 of 249): once more
          at 0.04 s, 2 out and proven kept.
   limited_stop  stopped unproven at both limits: data.FanError naming model._ghost_count.
   level  the placeholders' level (model.placeholders) stopped at 0.01 s with 1 of 2 out, bound 2: once more at 0.04 s,
          2 out and optimal kept; the record has "retry" with both answers."""
import json, subprocess, sys

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign


def main():
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_retry.probe"], cwd=paths.REPO,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = heavy.decode(r.stdout or b"")
    bad = []
    try:
        got = json.loads([l for l in text.splitlines() if l.startswith("{")][-1])
    except (IndexError, ValueError):
        print("FAIL fanout_retry: no result (exit %s):\n%s" % (r.returncode, text[-2000:]))
        return 1
    if got["retry"] != {"got": ["G1"], "limits": [0.01, 0.04]}:
        bad.append("retry %r" % got["retry"])
    if not got["stop"] or got["stop"]["limits"] != [0.01, 0.04] or not got["stop"]["named"]:
        bad.append("stop %r" % got["stop"])
    if got["go"] != {"got": None, "unknown": True, "limits": [0.01, 0.04]}:
        bad.append("go %r" % got["go"])
    if got["limited"] != {"got": ["G1", "G2"], "limits": [0.01, 0.04], "proven": True}:
        bad.append("limited %r" % got["limited"])
    if not got["limited_stop"] or got["limited_stop"]["limits"] != [0.01, 0.04] or not got["limited_stop"]["named"]:
        bad.append("limited_stop %r" % got["limited_stop"])
    lv = got["level"]
    if lv["out"] != 2 or lv["status"] != 0 or lv["limits"] != [0.01, 0.04] or not lv["retry"] or lv["retry"]["first"] != {"out": 1, "gap": 1, "status": 1}:
        bad.append("level %r" % lv)
    if bad:
        print("FAIL fanout_retry: " + "; ".join(bad))
        return 1
    print("OK fanout_retry: the placeholders' count retried at 4 x (found; issue 232: also one stopped unproven, 1 -> 2 out, proven; stopped loudly when unproven twice), stopped loudly (named) or marked unknown "
          "([solve] unknown = \"go\"); the placeholders' level stopped with a gap retried, 1 -> 2 out, optimal")
    return 0


if __name__ == "__main__":
    sys.exit(main())
