import json, collections, statistics as st
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
for b, r in R.items():
    print("==", b)
    for L, rows in sorted(r["clearance"].items()):
        v = sorted(x[0] for x in rows)
        if not v:
            continue
        pct = lambda p: v[min(len(v) - 1, int(p * len(v)))]
        lt = collections.Counter(x[1] for x in rows if x[0] < 0.1)
        print("  %s segs %d: min %.3f p5 %.3f p25 %.3f med %.3f; <0.090: %d, <0.100: %d (by obstacle %s)" % (
            L, len(v), v[0], pct(.05), pct(.25), st.median(v), sum(1 for x in v if x < 0.0895), sum(1 for x in v if x < 0.0995), dict(lt)))
    # tracks per channel between two vias on L4/L6
    for L in ("L4", "L6"):
        c = collections.defaultdict(collections.Counter)
        for g in r["site_gaps"]:
            ring = min(min(g["a"]), min(g["b"]), 28 - max(g["a"]), 28 - max(g["b"]))
            c[g["occ"]][g[L]] += 1
        print("  %s tracks crossing site-to-site gaps (by #vias at the two ends): %s" % (L, {k: dict(sorted(v.items())) for k, v in sorted(c.items())}))
    c = collections.Counter(g["n"] for g in r["ball_gaps"])
    print("  L1 tracks crossing ball-to-ball gaps:", dict(sorted(c.items())))
