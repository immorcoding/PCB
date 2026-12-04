import json, collections
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
rows = collections.defaultdict(dict)
for b, r in R.items():
    B = r["balls"]
    per = collections.defaultdict(lambda: [0, 0, 0, 0, set(), 0])   # balls, own direct bone, vias(served), shared-direct, viaset, ties
    for n, x in B.items():
        if x["kind"] not in ("gnd", "bigsup", "smallsup"):
            continue
        k = x["our_net"] if x["kind"] != "smallsup" else "small(18)"
        p = per[k]
        p[0] += 1
        d = [bb for bb in x.get("bones", []) if bb["in_field"] and bb["len"] <= 0.55]
        if d:
            p[1] += 1
        if x.get("ties"):
            p[5] += 1
    # vias by our net of balls served; vias serving nothing counted by net name
    for v in r["vias"]:
        if not v["plane"]:
            continue
        if v["balls"]:
            n0 = v["balls"][0]
            x = B[n0]
            k = x["our_net"] if x["kind"] != "smallsup" else "small(18)"
        else:
            k = "GND" if v["net"] == "GND" else "(unserved %s)" % v["net"]
        per[k][2] += 1
    for k, p in per.items():
        rows[k][b] = "%d/%d/%d/%d" % (p[0], p[2], p[1], p[5])
print("net: balls / field vias / balls with own direct bone (<=0.55) / balls with an L1 tie")
for k in sorted(rows):
    print("%-22s %s" % (k, "  ".join("%s %s" % (b, rows[k].get(b, "-")) for b in R)))
