import json, collections, statistics as st
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
for b, r in R.items():
    print("==", b)
    for L, rows in sorted(r["clearance"].items()):
        for k in ("t", "v", "b"):
            v = sorted(x[4][k] for x in rows if k in x[4] and x[4][k] < 1.0)
            if not v:
                continue
            pct = lambda p: v[min(len(v) - 1, int(p * len(v)))]
            print("  %s to %s: segs %d min %.3f p10 %.3f med %.3f; share <=0.0905: %.0f%%" % (L, k, len(v), v[0], pct(.1), st.median(v), 100 * sum(1 for x in v if x <= 0.0905) / len(v)))
        # DDR-only track-to-track
        v = sorted(x[4]["t"] for x in rows if "t" in x[4] and x[4]["t"] < 1.0 and ("DDR" in x[5]))
        if v:
            print("   %s DDR track-to-track: n %d min %.3f med %.3f share<=0.0905 %.0f%% share<0.2 %.0f%%" % (L, len(v), v[0], st.median(v), 100 * sum(1 for x in v if x <= 0.0905) / len(v), 100 * sum(1 for x in v if x < 0.2) / len(v)))
