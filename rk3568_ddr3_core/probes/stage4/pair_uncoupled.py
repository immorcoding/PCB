"""Stage 4 (OPEN.md #34): the uncoupled length of each DQS / CK pair inside the fan-out, predicted from the product
(core/fan_geom.json): per segment of P, the part whose perpendicular neighbour on N (same layer, parallel within
1e-3 rad) lies within the pair's pitch + 0.02 mm; uncoupled = length - coupled, per BGA end (pad to track end).
An estimate of the fan-out's share only (the routed part between the ends comes at stage 6, busroute.pair_check).

    python rk3568_ddr3_core/probes/stage4/pair_uncoupled.py
"""
import json, math, os

BOARD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
G = json.load(open(os.path.join(BOARD, "core", "fan_geom.json"), encoding="utf-8"))["bga"]
PAIRS = ["DDR_DQS0", "DDR_DQS1", "DDR_DQS2", "DDR_DQS3", "DDR_CK"]


def segs(D, net):
    out = []
    for t in D["tracks"]:
        if t["net"] == net and t["role"] == "lead":
            for a, b, w in zip(t["pts"], t["pts"][1:], t["w"]):
                out.append((t["layer"], a, b, w))
    return out


def coupled(s, others, reach):
    L, a, b, w = s
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    if ln == 0:
        return 0.0
    ux, uy = dx / ln, dy / ln
    n = 40
    hit = 0
    for k in range(n):
        t = (k + 0.5) / n
        px, py = a[0] + dx * t, a[1] + dy * t
        for L2, c, d, w2 in others:
            if L2 != L:
                continue
            ex, ey = d[0] - c[0], d[1] - c[1]
            l2 = math.hypot(ex, ey)
            if l2 == 0 or abs(ux * ey / l2 - uy * ex / l2) > 1e-3:
                continue
            u = ((px - c[0]) * ex + (py - c[1]) * ey) / l2 ** 2
            if not 0 <= u <= 1:
                continue
            if math.hypot(px - c[0] - u * ex, py - c[1] - u * ey) <= reach:
                hit += 1
                break
    return ln * hit / n


rows = []
for ref, D in G.items():
    for base in PAIRS:
        P, N = segs(D, base + "_P"), segs(D, base + "_N")
        if not P or not N:
            continue
        tot = sum(math.dist(a, b) for _, a, b, _ in P)
        totn = sum(math.dist(a, b) for _, a, b, _ in N)
        reach = 0.65 + 0.02
        cp = sum(coupled(s, N, reach) for s in P)
        rows.append((ref, base, tot, totn, cp, max(tot, totn) - cp))
for r in rows:
    print("%s %-9s P %.3f N %.3f coupled %.3f uncoupled %.3f mm" % r)
worst = {}
for ref, base, tot, totn, cp, unc in rows:
    worst[base] = worst.get(base, 0.0) + unc
print("per pair, both ends of the fan-out: " + ", ".join("%s %.3f" % kv for kv in worst.items()))
m = max(worst.values())
print("largest %.3f mm; + 10 %% = %.3f mm (the fan-out's share only)" % (m, m * 1.1))
