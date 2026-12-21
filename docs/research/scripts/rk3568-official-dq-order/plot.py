"""Pictures of the DRAM fields and the SoC's DDR corner (scratch only: official geometry).
Drawn in the package frame of the reference part (top view; mm from the field centre, columns to the right, rows down).
Usage: python -I plot.py <dump_full.json> <pc_*.json> <board label> <memory type> <outdir> <groups: A+B,C,...>"""
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
import numpy as np

dump = json.load(open(sys.argv[1], encoding="utf-8"))
pc = json.load(open(sys.argv[2], encoding="utf-8"))
LABEL, MEMT, OUTD = sys.argv[3], sys.argv[4], sys.argv[5]
GROUPS = [g.split("+") for g in sys.argv[6].split(",")]
os.makedirs(OUTD, exist_ok=True)
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
LCOL = {"TOP": ("#d62728", "L1"), "L4-S1": ("#2ca02c", "L4"), "BOTTOM": ("#1f77b4", "L6"), "L2-GND1": ("#8c564b", "L2"),
        "L3-POWER": ("#e377c2", "L3"), "L5-GND2": ("#7f7f7f", "L5")}
fps = {f["ref"]: f for f in dump["footprints"]}
soc = next(f for f in dump["footprints"] if len(f["pads"]) >= 630)
GND = lambda n: bool(re.fullmatch(r"GND|VSS|DGND|TVSS", n or ""))
SUPN = lambda n: bool(re.match(r"(VCC|VDD|VPP|VREF)", n or ""))
PAIRNET = set()
for r in pc["pairs"]:
    for l, a, b in r["segs"]:
        pass
pairnets = set()
for f in dump["footprints"]:
    for p in f["pads"]:
        if re.search(r"DQS|CLK", p["net"] or "") and re.match(r"DDR", p["net"] or ""):
            pairnets.add(p["net"])


def ball_rc(name):
    m = re.fullmatch(r"([A-Z]+)(\d+)", name or "")
    if not m or m.group(1) not in ROWS:
        return None
    return ROWS.index(m.group(1)), int(m.group(2)) - 1


def frame(f):
    src, dst = [], []
    for p in f["pads"]:
        rc = ball_rc(p["n"])
        if rc:
            src.append((rc[1], rc[0]))
            dst.append(tuple(p["at"]))
    A = np.array([[c, r, 1.0] for c, r in src])
    M, *_ = np.linalg.lstsq(A, np.array(dst), rcond=None)
    L, t = M[:2].T, M[2]
    Li = np.linalg.inv(L)
    px, py = float(np.hypot(*L[:, 0])), float(np.hypot(*L[:, 1]))
    cs, rs = [c for c, r in src], [r for c, r in src]
    cc, rc_ = (min(cs) + max(cs)) / 2, (min(rs) + max(rs)) / 2

    def to(q):
        c, r = Li @ (np.array(q, float) - t)
        return ((c - cc) * px, (r - rc_) * py)
    half = ((max(cs) - min(cs) + 1) * px / 2, (max(rs) - min(rs) + 1) * py / 2)
    return to, half, (px, py), sorted(set(cs)), cc


def vclass(v):
    v = (v or "").lower().replace(" ", "")
    m = re.match(r"([\d.]+)(p|n|u)", v)
    if not m:
        return None
    x = float(m.group(1)) * {"p": 1e-6, "n": 1e-3, "u": 1.0}[m.group(2)]
    return x


def pad_poly(p):
    w, h = (p["size"] or [0.3, 0.3])
    a = math.radians(-p.get("rot", 0.0))
    c, s = math.cos(a), math.sin(a)
    return [(p["at"][0] + c * x - s * y, p["at"][1] + s * x + c * y) for x, y in
            ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]


def draw(ax, to, lim, ref_parts, title, mid=None, ball_parts=()):
    (x0, x1), (y0, y1) = lim
    inn = lambda q: x0 - 1 <= q[0] <= x1 + 1 and y0 - 1 <= q[1] <= y1 + 1
    if mid:
        ax.add_patch(Rectangle((mid[0], y0), mid[1] - mid[0], y1 - y0, color="#fff3b0", zorder=0))
        ax.text((mid[0] + mid[1]) / 2, y0 + 0.3, "empty middle columns", ha="center", va="top", fontsize=8, color="#806000", clip_on=True)
    # balls
    for f in ball_parts:
        for p in f["pads"]:
            q = to(p["at"])
            if not inn(q):
                continue
            isp = (p["net"] or "") in pairnets
            ax.add_patch(plt.Circle(q, p["size"][0] / 2 if p["size"] else 0.15, fill=isp, lw=0.6,
                                    ec="#e6a700" if isp else ("#bbbbbb" if f["layer"] == "TOP" else "#cfcfef"),
                                    fc="#ffd75e" if isp else "none", ls="-" if f["layer"] == "TOP" else ":", zorder=2))
            if isp and f is ball_parts[0]:
                ax.text(q[0], q[1] - 0.28, re.sub(r"^DDR\d?_", "", p["net"]), fontsize=6, ha="center", va="bottom", zorder=6, clip_on=True)
    # DDR tracks faint, pair tracks bold
    for t in dump["tracks"]:
        if not re.match(r"DDR", t["net"] or ""):
            continue
        a, b = to(t["s"]), to(t["e"])
        if not (inn(a) or inn(b)):
            continue
        col = LCOL.get(t["layer"], ("k", t["layer"]))[0]
        if t["net"] in pairnets:
            ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=2.2, solid_capstyle="round", zorder=4)
        else:
            ax.plot([a[0], b[0]], [a[1], b[1]], color=col, lw=0.8, alpha=0.3, zorder=3)
    # vias
    for v in dump["vias"]:
        q = to(v["at"])
        if not inn(q):
            continue
        n = v["net"]
        col = "#2e7d32" if GND(n) else "#c62828" if SUPN(n) else ("#6a1b9a" if n in pairnets else "#1565c0")
        ax.add_patch(plt.Circle(q, v["w"] / 2, color=col, alpha=0.85, zorder=5))
    # two-pad parts with a ground pad (decoupling), plus series / termination parts faint
    for f in dump["footprints"]:
        if len(f["pads"]) != 2:
            continue
        qs = [to(p["at"]) for p in f["pads"]]
        if not any(inn(q) for q in qs):
            continue
        cap = any(GND(p["net"]) for p in f["pads"]) and any(SUPN(p["net"]) for p in f["pads"]) and vclass(f["value"])
        x = vclass(f["value"]) if cap else None
        if cap and x is not None and 0.05 <= x <= 0.2:
            col, tag = "#ff7f0e", "100n"
        elif cap and x is not None and x >= 4:
            col, tag = "#9467bd", "%gu" % x
        elif cap:
            col, tag = "#8c8c8c", f["value"]
        else:
            col, tag = "#cccccc", None
        for p in f["pads"]:
            poly = [to(q) for q in pad_poly(p)]
            top = f["layer"] == "TOP"
            ax.add_patch(Polygon(poly, closed=True, fc=col if top else "none", ec=col, lw=1.2,
                                 hatch=None if top else "////", ls="-" if top else "--", alpha=0.9, zorder=3.5))
        if tag:
            c = ((qs[0][0] + qs[1][0]) / 2, (qs[0][1] + qs[1][1]) / 2)
            ax.text(c[0], c[1], tag, fontsize=6.5, ha="center", va="center", color="k", zorder=7, clip_on=True,
                    bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.6))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=11)
    ax.set_xlabel("mm (package frame, top view)")
    # scale bar
    sx, sy = x0 + 0.5, y1 - 0.6
    ax.plot([sx, sx + 1], [sy, sy], color="k", lw=3)
    ax.text(sx + 0.5, sy - 0.15, "1 mm", ha="center", va="bottom", fontsize=8)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=LCOL[k][0], lw=2.2, label="pair track %s" % LCOL[k][1]) for k in ("TOP", "L4-S1", "BOTTOM")]
    h += [Line2D([], [], color="#888", lw=0.8, alpha=0.5, label="other DDR tracks (faint, same colours)")]
    h += [Line2D([], [], marker="o", ls="", color=c, label=l) for c, l in
          (("#2e7d32", "via GND"), ("#c62828", "via supply"), ("#6a1b9a", "via DQS / CK"), ("#1565c0", "via other signal"))]
    h += [Rectangle((0, 0), 1, 1, fc="#ff7f0e", ec="#ff7f0e", label="100 nF class, top side"),
          Rectangle((0, 0), 1, 1, fc="none", ec="#ff7f0e", hatch="////", ls="--", label="100 nF class, bottom side"),
          Rectangle((0, 0), 1, 1, fc="#9467bd", ec="#9467bd", label="≥ 4.7 µF class (top) / hatched = bottom"),
          Rectangle((0, 0), 1, 1, fc="#8c8c8c", ec="#8c8c8c", label="other caps (1 µF, 1 nF)"),
          Line2D([], [], marker="o", ls="", mfc="#ffd75e", mec="#e6a700", label="DQS / CK balls"),
          Line2D([], [], marker="o", ls="", mfc="none", mec="#bbbbbb", label="balls (top part solid, bottom part dotted)")]
    ax.legend(handles=h, loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=8, frameon=False)


for g in GROUPS:
    parts = [fps[r] for r in g]
    ref = next((f for f in parts if f["layer"] == "TOP"), parts[0])
    to, half, pitch, cols, cc = frame(ref)
    gaps = [(a, b) for a, b in zip(cols, cols[1:]) if b - a > 1]
    mid = ((gaps[0][0] + 0.5 - cc) * pitch[0], (gaps[0][1] - 0.5 - cc) * pitch[0]) if gaps else None
    lim = ((-half[0] - 4, half[0] + 4), (-half[1] - 4, half[1] + 4))
    sides = ", ".join("%s on %s" % (f["ref"], "top" if f["layer"] == "TOP" else "bottom (mirrored)") for f in parts)
    fig, ax = plt.subplots(figsize=(16, 11), dpi=100)
    draw(ax, to, lim, parts, "%s (%s): DRAM %s; field + 4 mm; drawn in %s's frame" % (LABEL, MEMT, sides, ref["ref"]), mid,
         ball_parts=[ref] + [f for f in parts if f is not ref])
    # field outline
    ax.add_patch(Rectangle((-half[0], -half[1]), 2 * half[0], 2 * half[1], fill=False, ec="k", lw=0.8, ls="-.", zorder=1))
    fig.subplots_adjust(left=0.05, right=0.76, top=0.95, bottom=0.06)
    fn = os.path.join(OUTD, "%s_%s.png" % (re.sub(r"\W+", "_", LABEL), "_".join(g)))
    fig.savefig(fn)
    plt.close(fig)
    print(fn)
# SoC DDR corner: box of the SoC balls on DDR nets, + 2 mm inside / 4 mm outside the field
to, half, pitch, cols, cc = frame(soc)
qs = [to(p["at"]) for p in soc["pads"] if re.match(r"DDR", p["net"] or "") and ball_rc(p["n"])]
xs, ys = [q[0] for q in qs], [q[1] for q in qs]
lim = ((max(min(xs) - 1.0, -half[0] - 4), min(max(xs) + 1.0, half[0] + 4)), (max(min(ys) - 1.0, -half[1] - 4), min(max(ys) + 1.0, half[1] + 4)))
lim = ((min(lim[0][0], -half[0] - 4) if min(xs) < -half[0] + 3 else lim[0][0], lim[0][1]),
       (min(lim[1][0], -half[1] - 4) if min(ys) < -half[1] + 3 else lim[1][0], lim[1][1]))
fig, ax = plt.subplots(figsize=(16, 13), dpi=100)
draw(ax, to, lim, [soc], "%s (%s): SoC %s DDR corner (SoC on top; back-side parts hatched); SoC frame, A1 top-left" % (LABEL, MEMT, soc["ref"]),
     None, ball_parts=[soc])
ax.add_patch(Rectangle((-half[0], -half[1]), 2 * half[0], 2 * half[1], fill=False, ec="k", lw=0.8, ls="-.", zorder=1))
fig.subplots_adjust(left=0.05, right=0.76, top=0.95, bottom=0.06)
fn = os.path.join(OUTD, "%s_SoC_DDR_corner.png" % re.sub(r"\W+", "_", LABEL))
fig.savefig(fn)
plt.close(fig)
print(fn)
