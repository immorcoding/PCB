import json, collections, sys
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
for b, r in R.items():
    print("==", b)
    B = r["balls"]
    for ring in (1, 2, 3):
        c = collections.Counter()
        ex = []
        for n, x in B.items():
            if x["ring"] != ring or x["kind"] != "gnd":
                continue
            own = [bb for bb in x.get("bones", []) if bb["in_field"]]
            outv = [bb for bb in x.get("bones", []) if not bb["in_field"]]
            t = x.get("ties", [])
            key = ("via_in" if own else "") + ("+via_out" if outv else "") + ("+tie%d" % len(t) if t else "")
            c[key or "none"] += 1
            if ring == 1:
                ex.append((n, key, [(bb["corner"], bb["ctr"], bb["len"]) for bb in x.get("bones", [])][:3], [tt["to"] for tt in t]))
        print(" ring", ring, "gnd:", dict(c))
        if ring == 1:
            for e in ex:
                print("   ", e)
    # gaps on L1 between ring-1 neighbours: tracks crossing
    c = collections.Counter()
    c2 = collections.Counter()
    for g in r["ball_gaps"]:
        if g["rings"] == [1, 1]:
            c[g["n"]] += 1
        if g["rings"] == [2, 2]:
            c2[g["n"]] += 1
    print(" ring-1 gaps by tracks crossing", dict(c), " ring-2 gaps", dict(c2))
