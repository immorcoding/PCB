# net copper of the draft blocks on L3 against the present via field (placeholders' vias included)
import json, sys, numpy as np
from scipy import ndimage as ndi
A = json.load(open(sys.argv[1]))["bga"]["U1"]["balls"]
exec(open(sys.argv[2]).read().split("fig, axs")[0].split("B = json.load")[0].replace('import matplotlib; matplotlib.use("Agg")', "").replace("import matplotlib.pyplot as plt", "").replace("from matplotlib.patches import Rectangle", ""))
src = open(sys.argv[2]).read()
ns = {}; exec("CORE" + src.split("\nCORE", 1)[1].split("\nfig, axs")[0], ns); CORE, EXIT = ns["CORE"], ns["EXIT"]
S = 0.025; F = 9.1; N = int(round(2*F/S)); ax = (np.arange(N)+0.5)*S-F; X, Y = np.meshgrid(ax, ax)
vias = [(b["via"]["pos"], b["net"], b["kind"]) for b in A.values() if b.get("via")]
print("vias in the product:", len(vias), {k: sum(1 for v in vias if v[2] == k) for k in sorted({v[2] for v in vias})})
ANTI = float(sys.argv[3]) if len(sys.argv) > 3 else 0.275
WANT = {"VCC_DDR": 3.05, "VDD_CPU": 2.29, "VDD_LOGIC": 1.52, "VDD_GPU": 1.27, "VDD_NPU": 1.27}
for net in CORE:
    m = np.zeros((N, N), bool)
    for x0, y0, x1, y1 in CORE[net] + EXIT[net]:
        m |= (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
    area0 = m.sum()*S*S
    own = []; foreign = 0
    for (x, y), n, k in vias:
        if abs(x) > F or abs(y) > F: continue
        i, j = int((y+F)/S), int((x+F)/S)
        if n == net: own.append((i, j, m[i, j])); continue
        if m[i, j]: foreign += 1
        m &= (X-x)**2+(Y-y)**2 > ANTI**2
    edge = np.zeros((N, N), bool); edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    res = []
    for w in (0.10, 0.15, 0.20, 0.30, 0.40, 0.60, 0.80, 1.00, 1.30):
        r = int(round(w/2/S)); e = ndi.binary_erosion(m, iterations=r, border_value=1) if r else m
        lab, _ = ndi.label(e); out = set(np.unique(lab[edge & e])) - {0}
        okv = 0
        for i, j, inside in own:          # an own via is joined when eroded copper touching the edge comes within its ring + w/2
            win = lab[max(0, i-r-8):i+r+9, max(0, j-r-8):j+r+9]
            okv += bool(set(np.unique(win)) & out)
        # widest single route: does any edge-connected eroded copper reach the core at all
        res.append((w, okv))
    inside = sum(1 for o in own if o[2])
    print("%-10s area %.1f mm2 (copper left %.1f); own vias %d (%d inside the block); foreign vias inside %d; own vias joined to the field edge by copper at least w wide: %s; DESIGN asks %.2f near the field" % (
        net, area0, m.sum()*S*S, len(own), inside, foreign, "  ".join("%.2f:%d" % x for x in res), WANT[net]))
    # total copper on straight cuts across the exits
    for x0, y0, x1, y1 in EXIT[net]:
        sub = m[int(round((y0+F)/S)):int(round((y1+F)/S)), int(round((x0+F)/S)):int(round((x1+F)/S))]
        tx = sub.sum(axis=1)*S; ty = sub.sum(axis=0)*S
        print('     exit %s: copper on every east-west line min %.2f median %.2f (of %.2f); on every north-south line min %.2f median %.2f (of %.2f)' % ((x0, y0, x1, y1), tx.min(), np.median(tx), x1-x0, ty.min(), np.median(ty), y1-y0))
