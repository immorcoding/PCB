"""Shared helpers: L3 copper of a normalised dump (BGA-centre mm, x east, y south) as rasters.
Official boards: cmp_final/data/{evb1,lp4x}_n.json; ours: l3pour/data/*_n.json (same dump.py / norm.py)."""
import collections, json, math, os
import numpy as np
from skimage.draw import polygon as skpoly

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..")
FINAL = os.path.join(BASE, "..", "cmp_final", "data")
P = 0.65
EDGE = 9.1
WIN = 12.0
G = 0.01
BIG = ["VCC_DDR", "VDD_CPU", "VDD_GPU", "VDD_LOGIC", "VDD_NPU"]
FILES = {"evb1": os.path.join(FINAL, "evb1_n.json"), "lp4x": os.path.join(FINAL, "lp4x_n.json")}
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()

N = int(round(2 * WIN / G))
AX = -WIN + G / 2 + np.arange(N) * G          # pixel centres


def to_px(pts):
    a = np.asarray(pts, float)
    return (a[:, 1] + WIN) / G - 0.5, (a[:, 0] + WIN) / G - 0.5     # row (y), col (x)


def ring_mask(ring):
    """Even-odd scanline fill of one ring (pixel centres), vectorised."""
    m = np.zeros((N, N), bool)
    a = np.asarray(ring, float)
    if len(a) < 3:
        return m
    b = np.roll(a, -1, axis=0)
    y0, y1 = a[:, 1], b[:, 1]
    x0, x1 = a[:, 0], b[:, 0]
    lo, hi = np.minimum(y0, y1), np.maximum(y0, y1)
    # rows whose centre yc satisfies lo <= yc < hi
    r0 = np.ceil((lo + WIN) / G - 0.5).astype(int)
    r1 = np.ceil((hi + WIN) / G - 0.5).astype(int)          # exclusive
    r0 = np.clip(r0, 0, N)
    r1 = np.clip(r1, 0, N)
    cnt = np.maximum(r1 - r0, 0)
    keep = cnt > 0
    if not keep.any():
        return m
    idx = np.repeat(np.nonzero(keep)[0], cnt[keep])
    off = np.arange(cnt[keep].sum()) - np.repeat(np.cumsum(cnt[keep]) - cnt[keep], cnt[keep])
    rows = r0[idx] + off
    yc = -WIN + (rows + 0.5) * G
    t = (yc - y0[idx]) / (y1[idx] - y0[idx])
    xc = x0[idx] + t * (x1[idx] - x0[idx])
    col = np.ceil((xc + WIN) / G - 0.5).astype(int)          # first pixel centre right of the crossing
    col = np.clip(col, 0, N)
    order = np.lexsort((col, rows))
    rows, col = rows[order], col[order]
    acc = np.zeros((N, N + 1), np.int32)
    np.add.at(acc, (rows, col), 1)
    m = (np.cumsum(acc, axis=1)[:, :N] % 2).astype(bool)
    return m


def polys_mask(polys):
    """[{outline, holes}] (fractured or not) -> mask, even-odd per polygon."""
    m = np.zeros((N, N), bool)
    for p in polys:
        k = ring_mask(p["outline"])
        for h in p.get("holes", []):
            k ^= ring_mask(h)
        m |= k
    return m


def field_mask(e=EDGE):
    X, Y = np.meshgrid(AX, AX)
    return (np.abs(X) <= e) & (np.abs(Y) <= e)


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return d


def l3(d, layer="L3"):
    """{net: fill mask}, {net: [outline polys]} of the zones with copper on the layer."""
    fill, outl = collections.defaultdict(lambda: np.zeros((N, N), bool)), collections.defaultdict(list)
    for z in d["zones"]:
        if layer not in z["filled"] and layer not in z["layers"]:
            continue
        fp = z["filled"].get(layer, [])
        if fp:
            fill[z["net"]] = fill[z["net"]] | polys_mask(fp)
        outl[z["net"]].extend(z["outline"])
    return dict(fill), dict(outl)


def ball_name(r, c):
    return "%s%d" % (ROWS[r], c + 1)


def ball_xy(r, c):
    return ((c - 13.5) * P, (r - 13.5) * P)


def at(mask, x, y):
    j = int((x + WIN) / G)
    i = int((y + WIN) / G)
    if 0 <= i < N and 0 <= j < N:
        return bool(mask[i, j])
    return False
