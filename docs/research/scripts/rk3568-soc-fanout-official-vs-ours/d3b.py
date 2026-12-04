import json, collections
FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]
plan = {tuple(v["site"]): v["role"] for v in A["vias"]}
AN = {b: json.load(open("data/%s_a.json" % b)) for b in ("lp4x", "evb1", "ours")}
# depth-0 sites strictly between two ring-1 balls (not the 4 corners): i in 1..27 on N/S, j in 1..27 on W/E
edge = [(i, 0) for i in range(1, 28)] + [(i, 28) for i in range(1, 28)] + [(0, j) for j in range(1, 28)] + [(28, j) for j in range(1, 28)]
for b in AN:
    s = {tuple(v["site"]) for v in AN[b]["vias"] if v["site"]}
    print(b, "edge sites in front of a ring-1 gap holding a via:", sum(1 for e in edge if e in s), "of", len(edge))
print("ours plan:", collections.Counter(plan[e] for e in edge if e in plan))
dep1 = [(i, j) for i in range(1, 28) for j in range(1, 28) if min(i, j, 28 - i, 28 - j) == 1]
for b in AN:
    s = {tuple(v["site"]): v["plane"] for v in AN[b]["vias"] if v["site"]}
    print(b, "depth-1 sites with via (plane/signal):", collections.Counter(s[e] for e in dep1 if e in s))
print("ours plan depth-1:", collections.Counter(plan[e] for e in dep1 if e in plan))
# ring-2 placeholders that took a via
r2 = [n for n, b in A["balls"].items() if b["ring"] == 2 and b["kind"] == "placeholder"]
print("ring-2 placeholders", len(r2), "with via", sum(1 for n in r2 if A["balls"][n]["via"]), "ring-1 placeholders with via", sum(1 for n, b in A["balls"].items() if b["ring"] == 1 and b["kind"] == "placeholder" and b["via"]))
