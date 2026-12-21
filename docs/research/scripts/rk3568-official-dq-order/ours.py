"""Our board (fan_assign.json of the fan-out tool): the byte groups' inversions as the tool reports them, recounted
with the same function, split by kind of pair; also with DQS counted as one line (N dropped), and after the tool's
proposed swaps. Usage: python -I ours.py <fan_assign.json>"""
import json
import sys
from collections import defaultdict

d = json.load(open(sys.argv[1], encoding="utf-8"))


def kind(n):
    return "DQS_" + n[-1] if "DQS" in n else ("DM" if "DM" in n else "DQ")


def pairs(seq, wanted):
    rank = {n: i for i, n in enumerate(wanted)}
    s = [n for n in seq if n in rank]
    return [(s[i], s[j]) for i in range(len(s)) for j in range(i + 1, len(s)) if rank[s[i]] > rank[s[j]]]


def comp(ps):
    c = defaultdict(int)
    for a, b in ps:
        ka, kb = kind(a), kind(b)
        if {ka, kb} == {"DQS_P", "DQS_N"}:
            c["DQS P-N"] += 1
        elif ka == kb == "DQ":
            c["DQ-DQ"] += 1
        elif "DQ" in (ka, kb):
            c["DQ-" + ("DM" if "DM" in (ka, kb) else "DQS")] += 1
        else:
            c["DM-DQS"] += 1
    return dict(c)


one = lambda seq: [n for n in seq if kind(n) != "DQS_N"]
for g, r in d["bga"]["U1"]["groups"].items():
    if not r.get("wanted"):
        continue
    after = list(r["order"])
    sw = {s["ball"]: s for s in r["swaps"]}
    pos = {st["ball"]: i for i, st in enumerate(r["stubs"])}
    for b, s in sw.items():
        after[pos[b]] = s["takes"]
    p0, p1 = pairs(r["order"], r["wanted"]), pairs(after, r["wanted"])
    print(g, "inv", len(p0), "(tool says %s)" % r["inversions"], "DQS one", len(pairs(one(r["order"]), one(r["wanted"]))),
          comp(p0), "| after swaps", len(p1), "(tool says %s)" % r["inversions_after"], "DQS one",
          len(pairs(one(after), one(r["wanted"]))), comp(p1), "| swapped DQ", len(r["swaps"]),
          "| layers", sorted({st["layer"] for st in r["stubs"]}))
