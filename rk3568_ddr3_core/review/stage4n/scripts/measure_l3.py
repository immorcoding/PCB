"""Step 4: measure L3 under U1 on the real fill (ours: data/<name>_n.json from dump.py + norm.py) and on the official
boards, the same way: area per net in the field (+-9.1), pieces (islands) per net touching the field and own vias in
the field not on the net's main piece, slivers narrower than 0.15 mm, and each supply's widest way out from every own
via to the field's edge with planning.fanout.neck's Field (half-pitch lattice, widest-bottleneck search) run on the
filled copper instead of a block.

python -I measure_l3.py <tools repo root> ours=data/p1_n.json [evb1] [lp4x] > out/measure_<x>.txt ; also writes JSON"""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage
from l3lib import *

REPO = sys.argv[1]
sys.path.insert(0, REPO)
from Tools.KiCadDesignTools.planning.fanout import neck

SLIVER = 0.15


class Bstub:
    """What neck.Field needs of a Bga: the 0.65 pitch, 28 x 28 balls, centre at (0, 0)."""
    px = py = P
    ncol = nrow = 28

    def xy(self, c, r):
        return (round((c - (self.ncol - 1) / 2) * self.px, 4), round((r - (self.nrow - 1) / 2) * self.py, 4))

    def site_xy(self, i, j):
        return (round((i - 0.5 - (self.ncol - 1) / 2) * self.px, 4), round((j - 0.5 - (self.nrow - 1) / 2) * self.py, 4))


class FillRegion:
    """neck.Region's interface on a raster of filled copper: clear(p) = distance to the copper's edge (negative
    outside), clear_seg = least clear along the segment (sampled every 0.005 mm)."""

    def __init__(self, net, mask):
        self.net, self.layer = net, "L3"
        self.din = ndimage.distance_transform_edt(mask) * G
        self.dout = ndimage.distance_transform_edt(~mask) * G
        self.mask = mask
        self.rect = (-EDGE, -EDGE, EDGE, EDGE)
        self.box = (-EDGE - 0.01, -EDGE - 0.01, EDGE + 0.01, EDGE + 0.01)
        self.pieces = []

    def _ij(self, x, y):
        return min(N - 1, max(0, int((y + WIN) / G))), min(N - 1, max(0, int((x + WIN) / G)))

    def clear(self, p):
        i, j = self._ij(*p)
        return self.din[i, j] - G / 2 if self.mask[i, j] else -self.dout[i, j]

    def clear_seg(self, p, q):
        L = math.dist(p, q)
        n = max(2, int(L / 0.005) + 1)
        xs = np.linspace(p[0], q[0], n)
        ys = np.linspace(p[1], q[1], n)
        ii = np.clip(((ys + WIN) / G).astype(int), 0, N - 1)
        jj = np.clip(((xs + WIN) / G).astype(int), 0, N - 1)
        m = self.mask[ii, jj]
        if not m.all():
            return 0.0
        return float(self.din[ii, jj].min()) - G / 2


def ways_out(net, mask, vias, rpad):
    """{via: (widest way out, where its narrowest step is)} for the net's vias in the field."""
    B = Bstub()
    R = FillRegion(net, mask)
    F = neck.Field(B, R, [], ())
    nw, ew = F.widths()
    best, nxt = F.widest(nw, ew)
    out = {}
    for pos in vias:
        top, start = 0.0, None
        reach = rpad + max(F.hx, F.hy) * 1.5 + 1e-9
        if R.clear(pos) > -rpad:
            for k, p in F.nodes.items():
                if k not in best or math.dist(p, pos) > reach:
                    continue
                w = min(best[k], 2 * max(R.clear_seg(pos, p), 0.0)) if math.dist(p, pos) > 1e-9 else best[k]
                if math.dist(p, pos) <= rpad + best[k] / 2:
                    w = best[k]
                if w > top:
                    top, start = w, k
        at = None
        if start is not None:                                # the narrowest step on the way
            k, low = start, None
            while nxt.get(k) is not None:
                q = nxt[k]
                e = 2 * ew.get((k, q), ew.get((q, k)))
                if low is None or e < low[0]:
                    low = (e, F.nodes[k], F.nodes[q])
                k = q
            if low:
                at = (round((low[1][0] + low[2][0]) / 2, 3), round((low[1][1] + low[2][1]) / 2, 3))
        out[tuple(pos)] = (round(min(top, neck.CAP), 3), at)
    return out


def slivers(mask, F):
    """Copper narrower than SLIVER: what an opening with a disk of SLIVER/2 removes, pieces >= 0.002 mm2 and >= 0.1 mm
    long, in the field (+0.2)."""
    r = int(round(SLIVER / 2 / G))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disk = xx * xx + yy * yy <= r * r
    opened = ndimage.binary_opening(mask, structure=disk)
    gone = mask & ~opened & F
    lab, n = ndimage.label(gone, structure=np.ones((3, 3)))
    res = []
    for k, sl in enumerate(ndimage.find_objects(lab), 1):
        part = lab[sl] == k
        a = part.sum() * G * G
        ext = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) * G
        if a >= 0.002 and ext >= 0.1:
            res.append((round(a, 4), round(ext, 2), round(AX[(sl[1].start + sl[1].stop) // 2], 2), round(AX[(sl[0].start + sl[0].stop) // 2], 2)))
    return sorted(res, reverse=True)


def run(name, path):
    d = load(path)
    fill, _ = l3(d)
    F = field_mask()
    F2 = field_mask(EDGE + 0.2)
    R = {"name": name, "nets": {}}
    for net in BIG + ["GND"] + sorted(n for n in fill if n not in BIG and n != "GND"):
        m = fill.get(net)
        if m is None or not (m & F).any():
            continue
        a = (m & F).sum() * G * G
        lab, n = ndimage.label(m, structure=np.ones((3, 3)))
        ids = [k for k in np.unique(lab[F & m]) if k]
        areas = {k: (lab == k)[F].sum() * G * G for k in ids}
        main = max(areas, key=areas.get)
        own = [tuple(v["at"]) for v in d["vias"] if v["net"] == net and max(abs(v["at"][0]), abs(v["at"][1])) <= EDGE]
        off, bare = [], []
        for p in own:
            i, j = int((p[1] + WIN) / G), int((p[0] + WIN) / G)
            if lab[i, j] == 0:
                bare.append(p)                               # not on this net's L3 copper at all (another zone, a track)
            elif lab[i, j] != main:
                off.append(p)
        rec = {"area": round(a, 1), "pieces": len(ids), "piece_areas": sorted([round(v, 2) for v in areas.values()], reverse=True),
               "vias": len(own), "vias_off_main": off, "vias_no_l3_copper": len(bare),
               "vias_on_copper": len(own) - len(bare)}
        sl = slivers(m, F2)
        rec["slivers"] = len(sl)
        rec["sliver_area"] = round(sum(s[0] for s in sl), 3)
        rec["sliver_list"] = sl[:12]
        if net in BIG and own:
            rpad = max(v["w"] for v in d["vias"] if v["net"] == net) / 2
            wo = ways_out(net, m, [p for p in own if p not in bare], rpad)
            vals = sorted((w, p, at) for p, (w, at) in wo.items())
            rec["way_least"] = vals[0][0]
            rec["way_least_via"] = vals[0][1]
            rec["way_least_at"] = vals[0][2]
            rec["way_median"] = sorted(w for w, _, _ in vals)[len(vals) // 2]
            rec["way_values"] = {"%.3f,%.3f" % p: w for w, p, _ in vals}
        R["nets"][net] = rec
    return R


if __name__ == "__main__":
    out = []
    for arg in sys.argv[2:]:
        if "=" in arg:
            nm, p = arg.split("=", 1)
            p = os.path.join(BASE, p)
        else:
            nm, p = arg, FILES[arg]
        r = run(nm, p)
        out.append(r)
        print("==", nm)
        for net, rec in r["nets"].items():
            print("  %-16s area %6.1f  pieces %d %s  vias %d (on own L3 copper %d) on an island %s  slivers %d (%.3f mm2) %s" % (
                net, rec["area"], rec["pieces"], rec["piece_areas"][:4], rec["vias"], rec["vias_on_copper"], rec["vias_off_main"], rec["slivers"],
                rec["sliver_area"], rec["sliver_list"][:5]))
            if "way_least" in rec:
                print("  %-16s way out: least %.3f at via %s (narrowest step at %s), median %.3f" % (
                    "", rec["way_least"], rec["way_least_via"], rec["way_least_at"], rec["way_median"]))
    tag = "_".join(r["name"] for r in out)
    json.dump(out, open(os.path.join(BASE, "out", "measure_%s.json" % tag), "w"), indent=1)
