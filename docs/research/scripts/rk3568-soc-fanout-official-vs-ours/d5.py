import json, collections, statistics as st, math
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]
for b, r in R.items():
    S = [v for v in r["vias"] if not v["plane"]]
    pts = [tuple(v["at"]) for v in S]
    nn = []
    for i, p in enumerate(pts):
        nn.append(min(math.dist(p, q) for j, q in enumerate(pts) if j != i))
    allp = [tuple(v["at"]) for v in r["vias"]]
    nna = [min(math.dist(p, q) for q in allp if q != p) for p in pts]
    c = collections.Counter(round(x, 2) for x in nn)
    print("== %s signal vias in field %d: nearest signal via %s; nearest any via %s" % (b, len(S), dict(sorted(c.most_common(6))), dict(sorted(collections.Counter(round(x, 2) for x in nna).most_common(5)))))
    print("   share of signal vias with another signal via at 0.65: %.0f%%, at <=0.92: %.0f%%; below 0.7 mm: %d" % (
        100 * sum(1 for x in nn if x < 0.66) / len(nn), 100 * sum(1 for x in nn if x < 0.93) / len(nn), sum(1 for x in nn if x < 0.7)))
# with placeholders: our planned signal vias
sv = [tuple(v["pos"]) for v in A["vias"] if v["role"] not in ("plane",) and not (v.get("net") and A["balls"][v["balls"][0]]["kind"] in ("plane", "track"))]
nn = [min(math.dist(p, q) for q in sv if q != p) for p in sv]
c = collections.Counter(round(x, 2) for x in nn)
print("== ours plan incl. placeholders: signal vias %d nearest %s; at 0.65: %.0f%%" % (len(sv), dict(sorted(c.most_common(6))), 100 * sum(1 for x in nn if x < 0.66) / len(nn)))
# via rows per side: count signal vias per site-row parallel to the side, depth from the edge
def side_profile(sites):
    prof = collections.defaultdict(collections.Counter)
    for (i, j) in sites:
        depth = min(i, j, 28 - i, 28 - j)
        side = "N" if j == depth else "S" if 28 - j == depth else "W" if i == depth else "E"
        prof[side][depth] += 1
    return prof
for b, r in R.items():
    S = [tuple(v["site"]) for v in r["vias"] if not v["plane"] and v["site"]]
    P = [tuple(v["site"]) for v in r["vias"] if v["plane"] and v["site"]]
    ps, pp = side_profile(S), side_profile(P)
    print("== %s signal vias per site row by depth (0 = field edge):" % b)
    for side in "NWSE":
        print("   %s sig %s | plane %s" % (side, " ".join("%d:%d" % (d, ps[side][d]) for d in range(0, 11)), " ".join("%d:%d" % (d, pp[side][d]) for d in range(0, 11))))
S = [tuple(v["site"]) for v in A["vias"] if v["role"] in ("signal", "placeholder", "via")]
ps = side_profile(S)
print("== ours plan incl placeholders, signal-like vias per depth:")
for side in "NWSE":
    print("   %s %s" % (side, " ".join("%d:%d" % (d, ps[side][d]) for d in range(0, 11))))
print(collections.Counter(v["role"] for v in A["vias"]))
