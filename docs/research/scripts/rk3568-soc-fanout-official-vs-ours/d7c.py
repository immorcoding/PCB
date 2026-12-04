"""L3 under the package: antipad size on the official boards, per-net neck widths (from each in-field via of the net
to the window border, through the net's own fill), and a net-agnostic permeability of the via field (copper that
everything but the antipads could be) for the official boards and ours (real vias, and with the placeholders' planned
vias). Usage: python -I d7c.py"""
import json, collections, statistics as st
import numpy as np
from scipy import ndimage
RES, H = 0.02, 9.6
xs = np.arange(-H, H + 1e-9, RES)
N = len(xs)
X, Y = np.meshgrid(xs, xs)
FIELD = (np.abs(X) <= 9.1) & (np.abs(Y) <= 9.1)
border = np.zeros((N, N), bool)
border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]


def px(p):
    return int(round((p[1] + H) / RES)), int(round((p[0] + H) / RES))


def neck(mask, pts, ts=np.arange(0.01, 0.40, 0.01)):
    """per point: the widest copper (2 t) that still links the point's neighbourhood (0.3 mm) to the border"""
    dt = ndimage.distance_transform_edt(mask) * RES
    best = [0.0] * len(pts)
    for t in ts:
        m = dt >= t
        lab, n = ndimage.label(m)
        ok = set(np.unique(lab[border & m])) - {0}
        if not ok:
            break
        for k, p in enumerate(pts):
            i, j = px(p)
            r = int(0.3 / RES)
            sub = lab[max(0, i - r):i + r + 1, max(0, j - r):j + r + 1]
            if any(v in ok for v in np.unique(sub) if v):
                best[k] = 2 * t
    return best


def reach(mask):
    dt = ndimage.distance_transform_edt(mask) * RES
    out = {}
    for w in (0.1, 0.2, 0.3, 0.5):
        m = dt >= w / 2
        lab, n = ndimage.label(m)
        ok = list(set(np.unique(lab[border & m])) - {0})
        core = np.isin(lab, ok)
        grown = ndimage.binary_dilation(core, iterations=int(w / 2 / RES)) & mask
        # deepest point reached inside the field, in rings (1 = outermost ball ring)
        dep = np.maximum(np.abs(X), np.abs(Y))
        g = grown & FIELD
        deepest = float(dep[g].min()) if g.any() else None
        out[w] = (round(float(g.sum() / FIELD.sum()), 3), round(deepest, 2) if deepest is not None else None)
    return out


def agnostic(vias, r_anti):
    m = np.ones((N, N), bool)
    rr = int(np.ceil(r_anti / RES)) + 1
    for (x, y) in vias:
        i, j = px((x, y))
        sl = (slice(max(0, i - rr), i + rr + 1), slice(max(0, j - rr), j + rr + 1))
        m[sl] &= ((X[sl] - x) ** 2 + (Y[sl] - y) ** 2) > r_anti ** 2
    return m


res = {}
for b in ("lp4x", "evb1"):
    z = np.load("data/%s_l3.npz" % b)
    d = json.load(open("data/%s_n.json" % b, encoding="utf-8"))
    vias = [v for v in d["vias"] if abs(v["at"][0]) <= 9.6 and abs(v["at"][1]) <= 9.6]
    copper = np.zeros((N, N), bool)
    for k in z.files:
        copper |= z[k]
    dvoid = ndimage.distance_transform_edt(~copper) * RES
    # antipad: distance from a via centre to the nearest L3 copper of another net, for vias whose own net has no L3 fill
    ap = []
    for v in vias:
        if abs(v["at"][0]) > 9.1 or abs(v["at"][1]) > 9.1:
            continue
        i, j = px(v["at"])
        own = z[v["net"].replace("/", "_")][i, j] if v["net"].replace("/", "_") in z.files else False
        if not own:
            ap.append(round(float(dvoid[i, j]), 3))
    apc = collections.Counter(ap)
    print("== %s: other-net via centre to the nearest L3 copper: %s (n %d)" % (b, sorted(apc.most_common(6)), len(ap)))
    r_anti = st.median(ap)
    for k in z.files:
        m = z[k]
        lab, n = ndimage.label(m)
        inf = set(np.unique(lab[FIELD & m])) - {0}
        pts = [v["at"] for v in vias if v["net"].replace("/", "_") == k and abs(v["at"][0]) <= 9.1 and abs(v["at"][1]) <= 9.1]
        nk = neck(m, pts) if pts else []
        print("   %-16s field share %.3f; islands touching the field %d; in-field vias %d; neck width to the border: min %.2f med %.2f; vias with no path %d" % (
            k, (m & FIELD).sum() / FIELD.sum(), len(inf), len(pts), min(nk) if nk else -1, st.median(nk) if nk else -1, sum(1 for x in nk if x == 0)))
    ag = agnostic([v["at"] for v in vias], r_anti)
    print("   net-agnostic (every via an antipad r %.3f): reach by copper width {w: (field share, deepest |x|or|y|)} %s" % (r_anti, reach(ag)))
    res[b] = r_anti
# ours
d = json.load(open("data/ours_n.json", encoding="utf-8"))
real = [tuple(v["at"]) for v in d["vias"]]
planv = real + [tuple(v["pos"]) for v in A["vias"] if v["role"] == "placeholder"]
for r_anti, lab in ((0.275, "our rule (0.15 hole + 0.2 hole-to-copper)"), (0.24, "0.30 pad + 0.09")):
    print("== ours, antipad r %.3f (%s):" % (r_anti, lab))
    print("   real vias (%d): %s" % (len(real), reach(agnostic(real, r_anti))))
    print("   with placeholders (%d): %s" % (len(planv), reach(agnostic(planv, r_anti))))
