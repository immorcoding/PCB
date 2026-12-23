"""Regression benchmark for solves that stop on a node limit (issue 245, [solve] limit = "nodes"): the same data and
code give the same product, run after run, whatever the machine's speed; absent the wall clock as before.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_nodes.check

The worker is tests/fanout_nodes/case.py (planning.fanout.model, each solve's stopping limit logged). Synthetic array
(tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4): fanout_least's 13 x 13 (ground on every fourth diagonal, every
other ball a low-priority signal, [cost] layer = { L4 = 1 }, ring = [10, 10]):
   absent    [solve] limit not written
   seconds   limit = "seconds": fan_assign.json byte for byte the product of absent (the seconds aside)
   nodes 1/2 limit = "nodes", node_rate = { other = RATE }: run twice, fan_assign.json and fan_assign.txt the same
             bytes (the seconds aside), none stopped by the time safety (the product's limit.safety empty), the same
             solves stopping alike (these models end in the root)
   parts 1/2 as fanout_caps' "limit", smaller: 20 0201 on a 6 x 6 checkerboard of VA and GND ([caps] solve = "count",
             cap_time = 5), limit = "nodes" with every placing class at PART_RATE: run twice, the same bytes, at least
             one solve stopped by its node limit, none by the time safety
   rate 0    node_rate = { least = 0 }: the cost solve not solved (node limit 0), the counted assignment's squares as
             with a cost solve that found nothing
   data      limit = "minutes", node_rate without limit = "nodes", node_rate of an unknown class, a negative rate:
             refused; data.node_rate: a step takes its class's rate, an unknown class "other"'s, a level-1 class
             ("l1.") its own (l1.cost 12: solved since issue 299) or its class's
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

N = 13
RATE = 0.05                          # nodes per second of a solve's limit (time = 60: three nodes a solve)
PART_RATE = 1.0                      # ... of the placing model's classes in "parts" (cap_time 5: 5 nodes)
PART_CLASSES = ("parts", "parts.supply", "parts.packed", "parts.count", "parts.warm", "parts.lns", "parts.cost",
                "parts.window", "parts.quick", "place")
CHECKER = "\n".join(" ".join(["ABCDEFGH"[r]] + [("VA" if (r + c) % 2 else "GND") if 0 < r < 7 and 0 < c < 7 else "S%d" % (r * 10 + c)
                                                for c in range(8)]) for r in range(8))
LETTERS = "ABCDEFGHJKLMNPRTUVWY"
ROWS = "\n" + "\n".join(LETTERS[r] + " " + " ".join("GND" if (r + c) % 4 == 0 else "S%d_%d" % (r, c) for c in range(N))
                        for r in range(N)) + "\n"


def fan(solve=""):
    return ('[solve]\ntime = 60\n%s[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*"]\n[bga.U1.low]\nnets = ["S*"]\n'
            '[cost]\nlayer = { L4 = 1 }\nring = [10, 10]\n') % solve


def strip(text):
    """The run-twice comparison: only the wall-clock fields ("seconds", "s", "build_s", "pair_seconds" and, issue 259, the
    `levels` record's "solve_seconds") and the report's "<n> s" are stripped; every other byte must be the same."""
    return re.sub(r'"(seconds|s|build_s|pair_seconds|solve_seconds)": [0-9.]+', "", re.sub(r"[0-9.]+ s\b", "", text))


def main():
    root = tempfile.mkdtemp(prefix="fannodes_")
    worker = assign.WORKER
    bad, got, U, texts, logs = [], {}, {}, {}, {}
    try:
        assign.WORKER = "Tools.KiCadDesignTools.tests.fanout_nodes.case"
        nodes = 'limit = "nodes"\nnode_rate = { other = %s }\n' % RATE
        prate = 'limit = "nodes"\nnode_rate = { %s, other = %s }\n' % (", ".join('"%s" = %s' % (c, PART_RATE) for c in PART_CLASSES), RATE)
        pfan = ('[solve]\ntime = 60\ncap_time = 5\n%s[caps]\n[bga.U1]\n\n[[bga.U1.cap]]\nrefs = ["C*"]\n') % prate
        cparts = {"C%d" % i: ("0201", "VA", "GND") for i in range(1, 21)}
        for name, solve in (("absent", ""), ("seconds", 'limit = "seconds"\n'), ("nodes1", nodes), ("nodes2", nodes),
                            ("rate0", 'limit = "nodes"\nnode_rate = { least = 0 }\n'), ("parts1", None), ("parts2", None)):
            log = os.path.join(root, name + ".log")
            os.environ["FANOUT_NODES_LOG"] = log
            d = syn.folder(root, name, ROWS, fan(solve), {}) if solve is not None else syn.folder(root, name, CHECKER, pfan, cparts)
            code, prod, problems = assign.run(d, quiet=True)
            if code not in ((0,) if solve is not None else (0, 1)) or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            U[name] = prod["bga"]["U1"]
            texts[name] = [strip(open(os.path.join(d, f), encoding="utf-8").read()) for f in ("fan_assign.json", "fan_assign.txt")]
            logs[name] = open(log, encoding="utf-8").read().split("\n") if os.path.isfile(log) else []
        if texts["seconds"][0] != texts["absent"][0]:
            bad.append("seconds: fan_assign.json differs from absent")
        if "limit" in U["absent"] or "limit" in U["seconds"]:
            bad.append("absent / seconds: the product has \"limit\"")
        for k, f in enumerate(("fan_assign.json", "fan_assign.txt")):
            if texts["nodes1"][k] != texts["nodes2"][k]:
                bad.append("nodes: %s differs between the two runs" % f)
        by = lambda name, what: sum(1 for l in logs[name] if l.startswith(what + " "))
        for a_, b_, need in (("nodes1", "nodes2", 0), ("parts1", "parts2", 1)):
            if a_.startswith("parts"):
                for k, f in enumerate(("fan_assign.json", "fan_assign.txt")):
                    if texts[a_][k] != texts[b_][k]:
                        bad.append("parts: %s differs between the two runs" % f)
            if logs[a_] != logs[b_]:
                bad.append("%s: the solves stopped differently (%d / %d solves)" % (a_[:-1], len(logs[a_]), len(logs[b_])))
            if by(a_, "nodes") < need or by(a_, "time") or (U[a_].get("limit") or {}).get("safety") != []:
                bad.append("%s: %d solves stopped by their node limit (want >= %d), %d by time (want 0), limit %s" % (
                    a_[:-1], by(a_, "nodes"), need, by(a_, "time"), U[a_].get("limit")))
            got[a_[:-1]] = "%d solves, %d stopped by their node limit, 0 by time; two runs the same bytes" % (
                len([l for l in logs[a_] if l]), by(a_, "nodes"))
        lg = (U["rate0"]["solve"]["low"].get("least_log") or [{}])[0]
        if lg.get("status") != "time limit, windows from the count solution used" or (U["rate0"]["totals"]["out"], U["rate0"]["totals"].get("low_out")) \
                != (U["absent"]["totals"]["out"], U["absent"]["totals"].get("low_out")):
            bad.append("rate 0: least %s, counts %s (absent %s)" % (lg, (U["rate0"]["totals"]["out"], U["rate0"]["totals"].get("low_out")),
                                                                    (U["absent"]["totals"]["out"], U["absent"]["totals"].get("low_out"))))
        got["rate0"] = "%s (gain %s)" % (lg.get("status"), (lg.get("objective") or {}).get("gain"))
        refused = 0
        for name, solve in (("minutes", 'limit = "minutes"\n'), ("rate without nodes", "node_rate = { other = 1 }\n"),
                            ("unknown class", 'limit = "nodes"\nnode_rate = { lns = 1 }\n'),
                            ("negative", 'limit = "nodes"\nnode_rate = { other = -1 }\n')):
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, fan(solve), {}))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                refused += 1
        P = data.load(syn.folder(root, "lookup", ROWS, fan('limit = "nodes"\nnode_rate = { parts = 7, other = 3 }\n'), {}))
        look = (data.node_rate(P, "parts.lns"), data.node_rate(P, "parts"), data.node_rate(P, "least.square"),
                data.node_rate(P, "nothing.such"), data.node_rate(P, "l1.cost"), data.node_rate(P, "l1.count"))
        want = (data.NODE_RATE["parts.lns"], 7.0, data.NODE_RATE["least.square"], 3.0, 12.0, data.NODE_RATE["count"])
        if look != want:
            bad.append("data.node_rate: %s, want %s" % (look, want))
        got["data"] = "%d refused, lookups %s" % (refused, look)
    finally:
        assign.WORKER = worker
        os.environ.pop("FANOUT_NODES_LOG", None)
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_nodes: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_nodes: seconds = absent; nodes: %s; parts: %s; rate 0: %s; data %s" % (got["nodes"], got["parts"], got["rate0"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
