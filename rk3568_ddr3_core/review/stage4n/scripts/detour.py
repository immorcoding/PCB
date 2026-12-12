"""Stage 4n: signal nets of U1 whose copper inside the field is much longer than the ball's distance to the field
edge it leaves by (detours), per board. python -I scripts/detour.py C E"""
import collections, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clib2 import *
for b in sys.argv[1:]:
    d = load(b)
    cls = d["cls"]
    byn = collections.defaultdict(list)
    for t in d["tracks"]:
        if t["net"] and cls(t["net"]) in ("sig", "pair"):
            byn[t["net"]].append(t)
    rows = []
    for n, bl in d["balls"].items():
        net = bl["net"]
        if net not in byn or net.startswith("DDR_") or sum(1 for x in d["balls"].values() if x["net"] == net) > 1:
            continue
        ts = byn[net]
        L = sum(clip_len(t["s"], t["e"]) for t in ts)
        ex = [t["e"] if inf(t["s"]) else t["s"] for t in ts if inf(t["s"]) != inf(t["e"])]
        if not ex:
            continue
        s = side(ex[0])
        x, y = bl["at"]
        dist = {"E": EDGE - x, "W": EDGE + x, "S": EDGE - y, "N": EDGE + y}[s]
        layers = sorted({t["layer"] for t in ts})
        rows.append((L - dist, L, dist, n, net, s, layers, [round(c, 2) for c in bl["at"]], [round(c, 2) for c in ex[0]]))
    rows.sort(reverse=True)
    print("==", b, "nets", len(rows), "extra > 2 mm:", sum(r[0] > 2 for r in rows), "extra > 3 mm:", sum(r[0] > 3 for r in rows))
    for r in rows[:12]:
        print("  +%.1f mm (in field %.1f, straight %.1f) %s %s exit %s %s ball %s -> %s" % r)
