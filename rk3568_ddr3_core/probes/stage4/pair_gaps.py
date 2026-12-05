"""Edge gap between the two tracks of each differential pair in core/fan_geom.json (or argv[1]; run from the repository root): every pair of
parallel P / N lead segments that overlap along their direction, gap = perpendicular centre distance - (wP + wN) / 2.
Lists the gaps below 0.15 (ddr3_pair_gap) with the segment direction. Pure Python."""
import json, math, sys
path = sys.argv[1] if len(sys.argv) > 1 else "rk3568_ddr3_core/core/fan_geom.json"
G = json.load(open(path, encoding="utf-8"))["bga"]
def segs(D, net):
    for t in D["tracks"]:
        if t["net"] == net and t["role"] == "lead":
            for a, b, w in zip(t["pts"], t["pts"][1:], t["w"]):
                yield t["layer"], a, b, w
for ref, D in G.items():
    for base in ("DDR_DQS0", "DDR_DQS1", "DDR_DQS2", "DDR_DQS3", "DDR_CK"):
        P, N = list(segs(D, base + "_P")), list(segs(D, base + "_N"))
        if not P:
            continue
        low = []
        for L, a, b, w in P:
            dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
            if ln == 0: continue
            ux, uy = dx / ln, dy / ln
            for L2, c, d, w2 in N:
                ex, ey = d[0] - c[0], d[1] - c[1]; l2 = math.hypot(ex, ey)
                if L2 != L or l2 == 0 or abs(ux * ey / l2 - uy * ex / l2) > 1e-6: continue
                t0 = sorted([((c[0]-a[0])*ux + (c[1]-a[1])*uy), ((d[0]-a[0])*ux + (d[1]-a[1])*uy)])
                ov = min(ln, t0[1]) - max(0, t0[0])
                if ov <= 1e-6: continue
                perp = abs((c[0]-a[0])*uy - (c[1]-a[1])*ux)
                gap = perp - (w + w2) / 2
                if gap < 0.15 - 1e-4:
                    ang = round(math.degrees(math.atan2(uy, ux))) % 180
                    low.append((round(gap, 4), ang, round(ov, 4), a, b, c, d))
        print("%s %s: %d parallel overlaps with gap < 0.15%s" % (ref, base, len(low), "".join(
            "\n    gap %.4f at %d deg, overlap %.4f: P %s-%s / N %s-%s" % x for x in sorted(low))))
