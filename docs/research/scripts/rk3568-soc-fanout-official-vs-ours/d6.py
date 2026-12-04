import json, collections, statistics as st, math, re, sys
sys.path.insert(0, "scripts")
from graph import seg_pt, ball_rc
R = {b: json.load(open("data/%s_a.json" % b)) for b in ["ours", "lp4x", "evb1"]}
def pairs(B):
    nets = {}
    for n, x in B.items():
        if x.get("exit") and x["net"]:
            nets[x["net"]] = n
    out = []
    for net, n in nets.items():
        for i, ch in enumerate(net):
            if ch == "P":
                other = net[:i] + "N" + net[i + 1:]
                if other in nets and other != net:
                    out.append((net[:i] + "*" + net[i + 1:], n, nets[other], net, other))
    return out
def samples(pieces, layer=None, step=0.01):
    pts = []
    for L, a, b, w in pieces:
        ln = math.dist(a, b)
        k = max(1, int(ln / step))
        for i in range(k):
            t = (i + 0.5) / k
            pts.append((L, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), ln / k, math.atan2(b[1] - a[1], b[0] - a[0])))
    return pts
def coupled(pa, pb, dmax):
    """length of pa whose nearest same-layer, near-parallel piece of pb is within dmax (centre to centre); and c-c spacings"""
    cl = 0.0; tot = 0.0; ccs = []
    for L, p, dl, ang in samples(pa):
        tot += dl
        best = None
        for L2, a, b, w in pb:
            if L2 != L:
                continue
            ang2 = math.atan2(b[1] - a[1], b[0] - a[0])
            dang = abs((ang - ang2 + math.pi / 2) % math.pi - math.pi / 2)
            if dang > math.radians(10):
                continue
            dd = seg_pt(p, a, b)[0]
            if best is None or dd < best:
                best = dd
        if best is not None and best <= dmax:
            cl += dl
            ccs.append(best)
    return cl, tot, ccs
DMAX = 0.40
for b, r in R.items():
    B = r["balls"]
    P = pairs(B)
    print("== %s: %d pairs with both balls exiting" % (b, len(P)))
    rows = []
    for base, np_, nn_, netp, netn in sorted(P):
        ep, en = B[np_]["exit"], B[nn_]["exit"]
        (r1, c1), (r2, c2) = ball_rc(np_), ball_rc(nn_)
        adj = max(abs(r1 - r2), abs(c1 - c2)) == 1
        cp, tp, ccp = coupled(ep["pieces"], en["pieces"], DMAX)
        cn, tn, ccn = coupled(en["pieces"], ep["pieces"], DMAX)
        unc = max(tp - cp, tn - cn)
        rows.append((base, np_, nn_, ep["layer"], en["layer"], ep["side"], en["side"], adj, round(tp, 2), round(tn, 2), round(unc, 2),
                     round(st.median(ccp + ccn), 3) if ccp + ccn else None, ep["vias"], en["vias"], round(math.dist(ep["at"], en["at"]), 3)))
    ddr = [x for x in rows if "DQS" in x[0] or "CK" in x[0] or "CLK" in x[0] and "DDR" in x[0]]
    for x in rows:
        if re.search(r"DQS|CK|CLK", x[0]) and re.search(r"DDR", x[0]):
            print("   %-22s %s/%s L %s/%s side %s/%s adj %s len %.2f/%.2f uncoupled %.2f cc %s vias %d/%d ends %.3f" % x)
    same = sum(1 for x in rows if x[3] == x[4] and x[5] == x[6])
    unc = [x[10] for x in rows]
    cc = [x[11] for x in rows if x[11]]
    print("   all pairs: same layer+side %d/%d; balls adjacent %d; uncoupled med %.2f max %.2f; cc med %.3f; ends apart med %.3f" % (
        same, len(rows), sum(1 for x in rows if x[7]), st.median(unc), max(unc), st.median(cc), st.median([x[14] for x in rows])))
