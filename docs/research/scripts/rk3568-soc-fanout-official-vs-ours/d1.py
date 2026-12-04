import json, collections, sys
FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]["balls"]
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def cls(x):
    e = x.get("exit")
    if not x["copper"]:
        return "nocu"
    if e is None:
        return "in"
    return "%s/%dv" % (e["layer"], e["vias"])
print("ring | board: exits by layer (L1 direct / via counts) for signal balls (all non-plane kinds)")
for ring in range(1, 15):
    row = []
    for b in R:
        c = collections.Counter()
        for n, x in R[b]["balls"].items():
            if x["ring"] != ring or x["kind"] in ("gnd", "bigsup", "smallsup"):
                continue
            c[cls(x)] += 1
        row.append("%s %s" % (b, dict(sorted(c.items()))))
    # our plan incl. placeholders
    c = collections.Counter()
    for n, a in A.items():
        if a["ring"] == ring and a["kind"] in ("signal", "placeholder", "via"):
            c[(a["layer"] or "via") + ("+v" if a["via"] else "")] += 1
    row.append("plan %s" % dict(sorted(c.items())))
    print(ring, " | ".join(row))
print()
print("exit side by ring (signal, exited)")
for b in R:
    c = collections.defaultdict(collections.Counter)
    for n, x in R[b]["balls"].items():
        if x.get("exit"):
            c[x["ring"]][x["exit"]["side"]] += 1
    print(b, {k: dict(v) for k, v in sorted(c.items())})
