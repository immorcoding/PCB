import json, collections
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def corner(x):
    d = [bb for bb in x.get("bones", []) if bb["in_field"] and bb["len"] <= 0.55]
    if d:
        return d[0]["corner"]
    e = x.get("exit")
    if e and e["first_via"] and e["first_via"]["bone_len"] <= 0.55:
        return e["first_via"]["corner"]
    return None
for a, b in (("lp4x", "evb1"), ("ours", "lp4x"), ("ours", "evb1")):
    c = collections.defaultdict(collections.Counter)
    for n in R[a]["balls"]:
        xa, xb = R[a]["balls"][n], R[b]["balls"][n]
        ca, cb = corner(xa), corner(xb)
        if ca is None or cb is None:
            c[xa["kind"]]["one has none"] += 1
            continue
        c[xa["kind"]]["same" if ca == cb else "diff"] += 1
    print(a, "vs", b, {k: dict(v) for k, v in c.items()})
# same-site: official site sets
for a, b in (("lp4x", "evb1"), ("ours", "lp4x"), ("ours", "evb1")):
    sa = {(tuple(v["site"]), v["plane"]) for v in R[a]["vias"] if v["site"]}
    sb = {(tuple(v["site"]), v["plane"]) for v in R[b]["vias"] if v["site"]}
    print(a, b, "sites with via: %d / %d, common %d" % (len(sa), len(sb), len({s for s, p in sa} & {s for s, p in sb})))
# layer agreement for signal exits between lp4x and evb1 per ball
c = collections.Counter()
for n in R["lp4x"]["balls"]:
    ea, eb = R["lp4x"]["balls"][n].get("exit"), R["evb1"]["balls"][n].get("exit")
    if ea and eb:
        c[(ea["layer"] == eb["layer"], ea["side"] == eb["side"])] += 1
print("lp4x vs evb1 signal exits (same layer, same side):", dict(c))
