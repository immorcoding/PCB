"""Regression benchmark for solves that stop on a node limit (issue 245, [solve] limit = "nodes"): the same data and
code give the same product, run after run, whatever the machine's speed; absent the wall clock as before.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_nodes.check

The worker is tests/fanout_nodes/case.py (planning.fanout.model, each solve's stopping limit logged). Synthetic array
(tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4): fanout_least's 13 x 13 (ground on every fourth diagonal, every
other ball a low-priority signal, [cost] layer = { L4 = 1 }, ring = [10, 10], least_at_limit = "use"):
   absent    [solve] limit not written
   seconds   limit = "seconds": fan_assign.json byte for byte the product of absent (the seconds aside)
   nodes 1/2 limit = "nodes", node_rate = { other = RATE } (a few nodes a solve, so that solves stop on it): run twice,
             fan_assign.json and fan_assign.txt the same bytes (the seconds aside), at least one solve stopped by its
             node limit, none by the time safety (the product's limit.safety empty), the same solves stopping alike
   rate 0    node_rate = { least = 0 }: the cost solve not solved (node limit 0), the counted assignment's squares as
             with a cost solve that found nothing
   data      limit = "minutes", node_rate without limit = "nodes", node_rate of an unknown class, a negative rate:
             refused; data.node_rate: a step takes its class's rate, an unknown class "other"'s
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

N = 13
RATE = 0.05                          # nodes per second of a solve's limit (time = 60: three nodes a solve)
LETTERS = "ABCDEFGHJKLMNPRTUVWY"
ROWS = "\n" + "\n".join(LETTERS[r] + " " + " ".join("GND" if (r + c) % 4 == 0 else "S%d_%d" % (r, c) for c in range(N))
                        for r in range(N)) + "\n"


def fan(solve=""):
    return ('[solve]\ntime = 60\nleast_at_limit = "use"\n%s[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*"]\n[bga.U1.low]\nnets = ["S*"]\n'
            '[cost]\nlayer = { L4 = 1 }\nring = [10, 10]\n') % solve


def strip(text):
    return re.sub(r'"(seconds|s|build_s|pair_seconds)": [0-9.]+', "", re.sub(r"[0-9.]+ s\b", "", text))


def main():
    root = tempfile.mkdtemp(prefix="fannodes_")
    worker = assign.WORKER
    bad, got, U, texts, logs = [], {}, {}, {}, {}
    try:
        assign.WORKER = "Tools.KiCadDesignTools.tests.fanout_nodes.case"
        nodes = 'limit = "nodes"\nnode_rate = { other = %s }\n' % RATE
        for name, solve in (("absent", ""), ("seconds", 'limit = "seconds"\n'), ("nodes1", nodes), ("nodes2", nodes),
                            ("rate0", 'limit = "nodes"\nnode_rate = { least = 0 }\n')):
            log = os.path.join(root, name + ".log")
            os.environ["FANOUT_NODES_LOG"] = log
            d = syn.folder(root, name, ROWS, fan(solve), {})
            code, prod, problems = assign.run(d, quiet=True)
            if code != 0 or problems:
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
        if logs["nodes1"] != logs["nodes2"]:
            bad.append("nodes: the solves stopped differently (%d / %d solves)" % (len(logs["nodes1"]), len(logs["nodes2"])))
        by = lambda name, what: sum(1 for l in logs[name] if l.startswith(what + " "))
        if by("nodes1", "nodes") < 1 or by("nodes1", "time") or (U["nodes1"].get("limit") or {}).get("safety") != []:
            bad.append("nodes: %d solves stopped by their node limit (want >= 1), %d by time (want 0), limit %s" % (
                by("nodes1", "nodes"), by("nodes1", "time"), U["nodes1"].get("limit")))
        got["nodes"] = "%d solves, %d stopped by their node limit, 0 by time; two runs the same bytes" % (
            len([l for l in logs["nodes1"] if l]), by("nodes1", "nodes"))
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
                data.node_rate(P, "nothing.such"))
        want = (data.NODE_RATE["parts.lns"], 7.0, data.NODE_RATE["least.square"], 3.0)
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
    print("OK fanout_nodes: seconds = absent; nodes: %s; rate 0: %s; data %s" % (got["nodes"], got["rate0"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
