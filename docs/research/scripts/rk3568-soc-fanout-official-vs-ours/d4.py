import json, collections, statistics as st
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def q(v, f="%.2f"):
    if not v:
        return "-"
    v = sorted(v)
    pct = lambda p: v[min(len(v) - 1, int(p * len(v)))]
    return ("n %d min " + f + " p25 " + f + " med " + f + " p75 " + f + " max " + f) % (len(v), v[0], pct(.25), st.median(v), pct(.75), v[-1])
ours_ddr = {n for n, x in R["ours"]["balls"].items() if x.get("exit")}
for sel, lab in ((None, "all signal exits"), (ours_ddr, "the 73 balls ours exits (DDR + M15)")):
    print("####", lab)
    for b, r in R.items():
        E = [(n, x) for n, x in r["balls"].items() if x.get("exit") and (sel is None or n in sel)]
        print("==", b, len(E))
        for grp in ("L1/0v", "via"):
            G = [(n, x) for n, x in E if (x["exit"]["vias"] == 0) == (grp == "L1/0v")]
            if not G:
                continue
            det = [x["exit"]["detour"] for n, x in G if x["exit"]["detour"]]
            lens = [x["exit"]["len"] for n, x in G]
            bends = collections.Counter(x["exit"]["bends"] for n, x in G)
            nl = [x["exit"]["narrow_len"] for n, x in G]
            nfrac = [x["exit"]["narrow_len"] / x["exit"]["len"] for n, x in G if x["exit"]["len"] > 0]
            nf = [x["exit"]["narrow_from"] for n, x in G if x["exit"]["narrow_from"] is not None]
            nt = [x["exit"]["len"] - x["exit"]["narrow_to"] for n, x in G if x["exit"]["narrow_to"] is not None]
            hasn = sum(1 for n, x in G if x["exit"]["narrow_len"] > 0.001)
            print("  %s: %d paths; len %s" % (grp, len(G), q(lens)))
            print("     detour %s" % q(det, "%.3f"))
            print("     bends %s" % dict(sorted(bends.items())))
            print("     with narrow piece %d; narrow len %s; narrow frac %s" % (hasn, q([v for v in nl if v > 0.001]), q([v for v in nfrac if v > 0.001])))
            print("     narrow starts at (from ball) %s; ends before exit by %s" % (q(nf), q(nt)))
        wl = collections.Counter()
        for n, x in E:
            for k, v in x["exit"]["width_len"].items():
                wl[k] += v
        print("  width x layer length on exit paths:", {k: round(v, 1) for k, v in wl.most_common(10)})
print()
for b, r in R.items():
    print(b, "inventory inside field (layer class width: mm):", {k: v for k, v in list(r["track_inventory"].items())[:14]})
