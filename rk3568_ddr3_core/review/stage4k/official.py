# how the official boards keep their L3 supply blocks connected: vias beside the empty rows / columns, and the widest way out
import json, sys, collections, numpy as np
from scipy import ndimage as ndi
from matplotlib.path import Path
D = sys.argv[1]; P = 0.65; F = 9.1
BIG = ("VCC_DDR", "VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU")
def cls(n):
    u = (n or "").upper()
    return "gnd" if u.startswith("GND") else "big" if n in BIG else "small" if any(k in u for k in ("VDD", "VCC", "AVDD")) else "sig"
CH = []
for nm, y in (("K", -2.925), ("N", -0.975), ("T", 0.975), ("W", 2.925)):
    CH += [(nm + " west", "h", y, -7.8, -4.55), (nm + " east", "h", y, 4.55, 7.8)]
for nm, x in (("10", -2.925), ("13", -0.975), ("16", 0.975), ("19", 2.925)):
    CH += [("col " + nm + " north", "v", x, -7.8, -4.55), ("col " + nm + " south", "v", x, 4.55, 7.8)]
def load(name):
    if name == "ours":
        A = json.load(open(sys.argv[2]))["bga"]["U1"]["balls"]
        return [(b["via"]["pos"], b["net"] if b["kind"] != "placeholder" else "placeholder", 0.15, 0.075) for b in A.values() if b.get("via")], None
    d = json.load(open(D + "/" + name + ".json"))
    return [(v["at"], v["net"], v["w"]/2, v["drill"]/2) for v in d["vias"] if abs(v["at"][0]) <= F+0.7 and abs(v["at"][1]) <= F+0.7], d
S = 0.025; N = int(round(2*F/S)); ax = (np.arange(N)+0.5)*S-F; X, Y = np.meshgrid(ax, ax); PTS = np.column_stack([X.ravel(), Y.ravel()])
for name in ("evb1_n", "lp4x_n", "ours"):
    vias, d = load(name)
    print("==", name, ": vias in the field", sum(abs(v[0][0]) <= F and abs(v[0][1]) <= F for v in vias))
    tot = collections.Counter(); line = []
    for nm, o, c, a, b in CH:
        k = collections.Counter()
        for (x, y), n, r, h in vias:
            u, w = (x, y) if o == "h" else (y, x)
            if a <= u <= b and abs(w-c) < 0.45: k["placeholder" if n == "placeholder" else cls(n)] += 1
        tot.update(k); line.append("%s %d" % (nm, sum(k.values())))
    print("  vias on the two site rows beside each empty row / column (10 sites each): " + "; ".join(line))
    print("  all 16 together:", dict(tot), "of 160 sites")
    if d is None: continue
    for net in BIG:
        m = np.zeros((N, N), bool)
        for z in d["zones"]:
            if z["net"] != net or "L3" not in z["layers"]: continue
            for o in z["outline"]:
                m |= Path(o["outline"]).contains_points(PTS).reshape(N, N)
        if not m.any(): print("  %-10s no L3 zone" % net); continue
        own = []; fo = 0
        for (x, y), n, r, h in vias:
            if abs(x) > F or abs(y) > F: continue
            i, j = int((y+F)/S), int((x+F)/S)
            if n == net: own.append((i, j)); continue
            fo += bool(m[i, j]); m &= (X-x)**2+(Y-y)**2 > max(r+0.1, h+0.2)**2
        edge = np.zeros((N, N), bool); edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
        res = []
        for w in (0.10, 0.20, 0.30, 0.40, 0.60, 0.80, 1.00, 1.30, 1.60, 2.00):
            r = int(round(w/2/S)); e = ndi.binary_erosion(m, iterations=r, border_value=1)
            lab, _ = ndi.label(e); out = set(np.unique(lab[edge & e])) - {0}
            res.append("%.1f:%d" % (w, sum(bool(set(np.unique(lab[max(0, i-r-10):i+r+11, max(0, j-r-10):j+r+11])) & out) for i, j in own)))
        print("  %-10s L3 outline in the field %.0f mm2, foreign vias inside %d, own vias %d; joined to the field edge by copper at least w wide: %s" % (net, m.sum()*S*S, fo, len(own), " ".join(res)))
