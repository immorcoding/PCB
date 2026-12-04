import json, collections, sys
for b in ["ours", "lp4x", "evb1"]:
    r = json.load(open("data/%s_a.json" % b))
    B = r["balls"]
    print("==", b)
    by = collections.defaultdict(collections.Counter)
    for n, x in B.items():
        by[x["kind"]][(x["net"] if x["kind"] in ("gnd",) else ("" if not x["net"] else "net")), x["copper"]] += 1
    for k, c in by.items():
        print(" ", k, dict(c))
    # supply nets mapping
    m = collections.defaultdict(collections.Counter)
    for n, x in B.items():
        if x["kind"] in ("bigsup", "smallsup"):
            m[x["our_net"]][x["net"]] += 1
    print("  supply map", {k: dict(v) for k, v in sorted(m.items())})
    d = collections.Counter()
    for n, x in B.items():
        if x["kind"] == "ddr":
            d[x["net"][:6]] += 1
    print("  ddr nets prefix", dict(d))
