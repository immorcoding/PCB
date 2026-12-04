import json, collections, math, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, "scripts")
from graph import site_of
RES = 0.02
H = 9.6
xs = np.arange(-H, H + 1e-9, RES)
X, Y = np.meshgrid(xs, xs)
N = len(xs)
def poly_mask(pts):
    im = Image.new("1", (N, N), 0)
    ImageDraw.Draw(im).polygon([((x + H) / RES, (y + H) / RES) for x, y in pts], fill=1)
    return np.array(im, dtype=bool)
def mask_of(polys):
    m = np.zeros(X.shape, bool)
    for o in polys:
        mm = poly_mask(o["outline"])
        for h in o["holes"]:
            mm &= ~poly_mask(h)
        m ^= mm
    return m
out = {}
for b in ["lp4x", "evb1"]:
    d = json.load(open("data/%s_n.json" % b, encoding="utf-8"))
    masks = {}
    for z in d["zones"]:
        for L, polys in z["filled"].items():
            if L != "L3":
                continue
            m = mask_of(polys)
            if m.any():
                masks.setdefault(z["net"], np.zeros(X.shape, bool))
                masks[z["net"]] |= m
    field = (np.abs(X) <= 9.1) & (np.abs(Y) <= 9.1)
    print("==", b, "L3 fills over the field (share of field area):", {k: round(float((m & field).sum() / field.sum()), 3) for k, m in masks.items()})
    # antipads: other-net vias whose centre lies in a net's fill
    vias = [v for v in d["vias"] if abs(v["at"][0]) <= 9.6 and abs(v["at"][1]) <= 9.6]
    for net, m in masks.items():
        inside_other = 0; inside_same = 0; dist_edge = []
        for v in vias:
            i = int(round((v["at"][1] + H) / RES)); j = int(round((v["at"][0] + H) / RES))
            if 0 <= i < m.shape[0] and 0 <= j < m.shape[1] and m[i, j]:
                if v["net"] == net:
                    inside_same += 1
                else:
                    inside_other += 1
        print("   %s: other-net via centres inside the fill %d, same-net %d" % (net, inside_other, inside_same))
    np.savez_compressed("data/%s_l3.npz" % b, **{k.replace("/", "_"): v for k, v in masks.items()})
