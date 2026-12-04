import json, collections, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, "scripts")
from graph import Board
RES, H = 0.02, 9.6
N = int(round(2 * H / RES)) + 1
xs = np.arange(-H, H + 1e-9, RES); X, Y = np.meshgrid(xs, xs)
FIELD = (np.abs(X) <= 9.1) & (np.abs(Y) <= 9.1)
def pm(pts):
    im = Image.new("1", (N, N), 0)
    ImageDraw.Draw(im).polygon([((x + H) / RES, (y + H) / RES) for x, y in pts], fill=1)
    return np.array(im, bool)
for b in ("lp4x", "evb1", "ours"):
    d = json.load(open("data/%s_n.json" % b, encoding="utf-8"))
    a = json.load(open("data/%s_a.json" % b))
    sh = {}
    for z in d["zones"]:
        for L, polys in z["filled"].items():
            if L in ("L1", "L6", "L4"):
                m = np.zeros((N, N), bool)
                for o in polys:
                    m ^= pm(o["outline"])
                s = (m & FIELD).sum() / FIELD.sum()
                if s > 0.001:
                    sh["%s %s" % (L, z["net"])] = round(float(s), 3)
    print("==", b, "outer / L4 fills inside the field (share):", sh)
    # small supplies: layers and widths of their tracks inside the field
    small = {n for n, x in a["balls"].items() if x["kind"] == "smallsup"}
    nets = {a["balls"][n]["net"] for n in small}
    c = collections.Counter()
    for t in d["tracks"]:
        if t["net"] in nets and max(abs(t["s"][0]), abs(t["s"][1]), abs(t["e"][0]), abs(t["e"][1])) <= 9.1:
            c["%s %.3f" % (t["layer"], t["w"])] += ((t["s"][0] - t["e"][0]) ** 2 + (t["s"][1] - t["e"][1]) ** 2) ** .5
    print("   small-supply track length in field by layer/width:", {k: round(v, 1) for k, v in c.most_common(8)})
    # big supplies tracks (besides L1 bones/ties)
    big = {a["balls"][n]["net"] for n, x in a["balls"].items() if x["kind"] == "bigsup"}
    c = collections.Counter()
    for t in d["tracks"]:
        if t["net"] in big and max(abs(t["s"][0]), abs(t["s"][1]), abs(t["e"][0]), abs(t["e"][1])) <= 9.1:
            c["%s %.3f" % (t["layer"], t["w"])] += ((t["s"][0] - t["e"][0]) ** 2 + (t["s"][1] - t["e"][1]) ** 2) ** .5
    print("   big-supply track length in field:", {k: round(v, 1) for k, v in c.most_common(8)})
    m15 = a["balls"]["M15"]
    print("   M15", m15["net"], (m15.get("exit") or {}).get("layer"), (m15.get("exit") or {}).get("side"), (m15.get("exit") or {}).get("width_len"))
