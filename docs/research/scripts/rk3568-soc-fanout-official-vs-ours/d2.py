import json, collections, statistics as st
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def q(v):
    return "min %.3f med %.3f max %.3f" % (min(v), st.median(v), max(v)) if v else "-"
for b, r in R.items():
    print("==", b)
    B = r["balls"]
    for kinds, lab in ((("gnd",), "gnd"), (("bigsup",), "bigsup"), (("smallsup",), "smallsup")):
        cor = collections.Counter(); outw = collections.Counter(); ln = []; ctr = []; ws = collections.Counter(); nb = collections.Counter()
        nv = 0; nball = 0; noown = 0
        for n, x in B.items():
            if x["kind"] not in kinds:
                continue
            nball += 1
            bo = [bb for bb in x.get("bones", []) if bb["in_field"]]
            if not bo:
                noown += 1
            nb[len(x.get("bones", []))] += 1
            for bb in bo[:1]:
                cor[bb["corner"]] += 1; outw[bb["outward"]] += 1; ln.append(bb["len"]); ctr.append(bb["ctr"]); ws[tuple(bb["w"])] += 1
        print(" %-8s balls %d, no in-field bone %d; first bone corner %s; outward(+2 away,-2 toward) %s; bone len %s; ctr %s; widths %s; bones/ball %s" % (
            lab, nball, noown, dict(cor), dict(sorted(outw.items())), q(ln), q(ctr), dict(ws.most_common(4)), dict(sorted(nb.items()))))
    # signal first vias
    cor = collections.Counter(); outw = collections.Counter(); ln = []; ctr = []; ws = collections.Counter()
    for n, x in B.items():
        e = x.get("exit")
        if e and e["first_via"]:
            fv = e["first_via"]
            cor[fv["corner"]] += 1; outw[fv["outward"]] += 1; ln.append(fv["bone_len"]); ctr.append(fv["ctr"]); ws[tuple(fv["bone_w"])] += 1
    print(" signal   vias %d corner %s outward %s bone len %s ctr %s widths %s" % (sum(cor.values()), dict(cor), dict(sorted(outw.items())), q(ln), q(ctr), dict(ws.most_common(5))))
    # vias: balls served
    V = r["vias"]
    c = collections.Counter(); cs = collections.Counter()
    for v in V:
        if v["plane"]:
            c[(v["net"] == "GND", len(v["balls"]))] += 1
        else:
            cs[len(v["balls"])] += 1
    print(" plane vias by (is GND, balls served):", dict(sorted(c.items())), " signal vias by balls served", dict(cs))
    print(" via sizes", dict(collections.Counter((v["w"], v["drill"]) for v in V)))
