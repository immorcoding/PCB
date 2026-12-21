"""Decoupling loops: for each DRAM capacitor (and the SoC's VCC_DDR capacitors), the copper from its supply pad to a
via to the supply ball it serves, and from its ground pad to a via to a ground ball (or "plane" where that via reaches
no ball of its net within 1.0 mm of copper; "pour" where the pad has neither track nor via). Writes a table per
picture (`<picture>_loops.txt`) and draws `<picture>_loops.png` (scratch only: official geometry).
Helpers (frames, copper graph) are taken from pairs_caps.py, run up to its part 1.
Usage: python -I loops.py <dump_full.json> <pins.json> <ddr3|ddr4> <pc_*.json> <label> <memtype> <outdir> <groups A+B,C>"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
dump_path, pins_path, memt_arg, pc_path, LABEL, MEMT, OUTD, GROUPS_ARG = sys.argv[1:9]
src = open(os.path.join(HERE, "pairs_caps.py"), encoding="utf-8").read()
src = src[:src.index("# ------------------------------------------------------------------ part 1")]
sys.argv = ["pairs_caps.py", dump_path, pins_path, memt_arg, os.devnull]
exec(compile(src, "pairs_caps.py", "exec"))          # defines dump, F, soc, mems, Graph, graph, inside, pad_dist, ...

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle
import numpy as np

pc = json.load(open(pc_path, encoding="utf-8"))
GROUPS = [g.split("+") for g in GROUPS_ARG.split(",")]
os.makedirs(OUTD, exist_ok=True)
GNDF = lambda n: bool(re.fullmatch(r"GND|VSS|DGND|TVSS", n or ""))
SUPN = lambda n: bool(re.match(r"(VCC|VDD|VPP|VREF)", n or ""))
fpd = {f["ref"]: f for f in dump["footprints"]}


def vclass(f):
    v = (f["value"] or "").lower().replace(" ", "")
    m = re.match(r"([\d.]+)(p|n|u)f?", v)
    if not m:
        return v or "?"
    x = float(m.group(1)) * {"p": 1e-6, "n": 1e-3, "u": 1.0}[m.group(2)]
    return "%gnF" % (x * 1e3) if x < 1 else "%guF" % x


def strip_test(ref):
    cols = F[ref]["cols"]
    gaps = [(a, b) for a, b in zip(cols, cols[1:]) if b - a > 1]
    if not gaps:
        return lambda q: False
    a, b = gaps[0]
    y0, y1 = F[ref]["box"][1], F[ref]["box"][3]

    def t(q):
        c, r = F[ref]["inv"](q)
        return a + 0.5 <= c <= b - 0.5 and y0 <= r <= y1
    return t


def side_of(f, p, targets):
    """pad -> via, then via -> ball of `targets` (refs) on the same net; returns a record with polylines."""
    net = p["net"]
    G = graph([net])
    rec = {"net": net, "pad_via": None, "pad_via_len": None, "via": None, "ball": None, "via_ball_len": None,
           "poly1": [], "poly2": []}
    srcn = G.pad(f["ref"], p["n"])
    D = G.dists(srcn, 5.0)
    vias = sorted((d, i) for i, d in D.items() if G.nodes[i][3] == "via")
    if not vias:
        rec["pad_via"] = "pour"
        return rec
    d, vi = vias[0]
    vxy = G.nodes[vi][1:3]
    path, _ = G.path(srcn, [vi])
    rec["poly1"] = [(G.nodes[i][0], G.nodes[i][1:3]) for i in path]
    if in_pad(p, vxy):
        rec["pad_via"], rec["pad_via_len"] = "via in pad", 0.0
    elif pad_dist(p, vxy) <= 0.21:
        rec["pad_via"], rec["pad_via_len"] = "pad touching via", 0.0
    else:
        rec["pad_via"], rec["pad_via_len"] = "track", round(d, 3)
    rec["via"] = list(vxy)
    # via -> ball: every layer node of that via, copper ≤ 1.0 mm, to a ball pad of the target parts
    vn = [i for i, nd in enumerate(G.nodes) if nd[3] == "via" and math.dist(nd[1:3], vxy) < 1e-3]
    D2 = G.dists(vn, 1.0)
    balls = [(D2[n], k) for k, n in G.pad_node.items() if k[0] in targets and n in D2 and D2[n] <= 1.0]
    if not balls:
        rec["ball"] = "plane"
        return rec
    dd, k = min(balls)
    path2, _ = G.path(vn, [G.pad_node[k]])
    rec["poly2"] = [(G.nodes[i][0], G.nodes[i][1:3]) for i in path2]
    rec["ball"], rec["via_ball_len"] = "%s %s" % (k[0], k[1]), round(dd, 3)
    return rec


def loops_for(caprefs, targets, strip=lambda q: False):
    out = []
    for n, ref in enumerate(caprefs, 1):
        f = fpd[ref]
        sp = next(p for p in f["pads"] if SUPN(p["net"]))
        gp = next(p for p in f["pads"] if GNDF(p["net"]))
        s, g = side_of(f, sp, targets), side_of(f, gp, targets)
        for r in (s, g):
            r["in_strip"] = bool(r["via"]) and strip(r["via"])
        tot = None
        if s["via_ball_len"] is not None and g["via_ball_len"] is not None:
            tot = round(s["pad_via_len"] + s["via_ball_len"] + g["pad_via_len"] + g["via_ball_len"], 3)
        out.append({"idx": n, "ref": ref, "value": f["value"], "side": f["layer"], "sup": s, "gnd": g, "loop": tot,
                    "pads": f["pads"]})
    return out


def fmt_side(r):
    a = r["pad_via"] + ("" if r["pad_via"] in ("pour", "via in pad", "pad touching via") else " %.2f mm" % r["pad_via_len"])
    if r["pad_via"] == "pour":
        return a
    b = "plane" + (" (via in middle columns)" if r["in_strip"] else "") if r["ball"] == "plane" else \
        "ball %s, %.2f mm" % (r["ball"], r["via_ball_len"])
    return "%s -> %s" % (a, b)


def write_table(fn, title, L):
    with open(fn, "w", encoding="utf-8") as w:
        w.write(title + "\n")
        w.write("Copper lengths along tracks on the pad's / ball's layer; the via barrel is not counted.\n\n")
        w.write("%-4s %-8s %-7s %-4s | %-58s | %-58s | loop mm\n" % ("#", "ref", "value", "side", "supply pad", "ground pad"))
        for r in L:
            w.write("%-4d %-8s %-7s %-4s | %-58s | %-58s | %s\n" % (r["idx"], r["ref"], r["value"], "top" if r["side"] == "TOP" else "bot",
                                                                   fmt_side(r["sup"]), fmt_side(r["gnd"]),
                                                                   "%.2f" % r["loop"] if r["loop"] is not None else "-"))


def summary(L):
    def cnt(k):
        rs = [r[k] for r in L]
        return {"ball": sum(1 for x in rs if x["ball"] not in (None, "plane")), "plane": sum(1 for x in rs if x["ball"] == "plane"),
                "plane_in_strip": sum(1 for x in rs if x["ball"] == "plane" and x["in_strip"]), "pour": sum(1 for x in rs if x["pad_via"] == "pour")}
    lp = [r["loop"] for r in L if r["loop"] is not None]
    return {"n": len(L), "supply": cnt("sup"), "ground": cnt("gnd"),
            "loop": (min(lp), sorted(lp)[len(lp) // 2], max(lp), len(lp)) if lp else None}


# ------------------------------------------------------------------ drawing
LCOL = {"TOP": "#d62728", "L4-S1": "#2ca02c", "BOTTOM": "#1f77b4"}


def frame_to(ref):
    fr = F[ref]
    cs = fr["cols"]
    x0, y0, x1, y1 = fr["box"]
    cc, rc = (x0 + x1) / 2, (y0 + y1) / 2
    px, py = fr["pitch"]
    half = ((x1 - x0) * px / 2, (y1 - y0) * py / 2)
    to = lambda q: ((fr["inv"](q)[0] - cc) * px, (fr["inv"](q)[1] - rc) * py)
    gaps = [(a, b) for a, b in zip(cs, cs[1:]) if b - a > 1]
    mid = ((gaps[0][0] + 0.5 - cc) * px, (gaps[0][1] - 0.5 - cc) * px) if gaps else None
    return to, half, mid


def panel(ax, to, lim, half, mid, parts, L, which, title):
    (x0, x1), (y0, y1) = lim
    inn = lambda q: x0 - 1 <= q[0] <= x1 + 1 and y0 - 1 <= q[1] <= y1 + 1
    if mid:
        ax.add_patch(Rectangle((mid[0], y0), mid[1] - mid[0], y1 - y0, color="#fff3b0", zorder=0))
    if half:
        ax.add_patch(Rectangle((-half[0], -half[1]), 2 * half[0], 2 * half[1], fill=False, ec="k", lw=0.8, ls="-.", zorder=1))
    for f in parts:
        for p in f["pads"]:
            q = to(p["at"])
            if inn(q):
                n = p["net"] or ""
                ec = "#2e7d32" if GNDF(n) else "#c62828" if SUPN(n) else "#bbbbbb"
                ax.add_patch(plt.Circle(q, (p["size"] or [0.3])[0] / 2, fill=False, lw=0.7, ec=ec, alpha=0.8,
                                        ls="-" if f["layer"] == "TOP" else ":", zorder=2))
    for t in dump["tracks"]:
        if re.match(r"DDR", t["net"] or "") and re.search(r"DQS|CLK", t["net"]):
            a, b = to(t["s"]), to(t["e"])
            if inn(a) or inn(b):
                ax.plot([a[0], b[0]], [a[1], b[1]], color=LCOL.get(t["layer"], "k"), lw=1.2, alpha=0.3, zorder=2.5)
    for v in dump["vias"]:
        q = to(v["at"])
        if inn(q):
            n = v["net"]
            col = "#2e7d32" if GNDF(n) else "#c62828" if SUPN(n) else "#1565c0"
            ax.add_patch(plt.Circle(q, v["w"] / 2, color=col, alpha=0.25, zorder=3))
    for r in L:
        if which and r["side"] != which:
            continue
        top = r["side"] == "TOP"
        x = vclass(fpd[r["ref"]])
        col = "#ff7f0e" if x == "100nF" else "#9467bd" if x.endswith("uF") and float(x[:-2]) >= 4 else "#8c8c8c"
        cs = []
        for p in r["pads"]:
            poly = [to(q) for q in pad_poly(p)]
            ax.add_patch(Polygon(poly, closed=True, fc=col if top else "none", ec=col, lw=1.2, hatch=None if top else "////",
                                 ls="-" if top else "--", zorder=4))
            cs.append(to(p["at"]))
        c = ((cs[0][0] + cs[1][0]) / 2, (cs[0][1] + cs[1][1]) / 2)
        ax.text(c[0], c[1], "%d\n%s" % (r["idx"], x), fontsize=6.5, ha="center", va="center", zorder=8, clip_on=True,
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.7))
        for key, lc in (("sup", "#e6007e"), ("gnd", "#00a651")):
            s = r[key]
            for poly, ls in ((s["poly1"], "-"), (s["poly2"], "-")):
                if len(poly) > 1:
                    xs = [to(q)[0] for _, q in poly]
                    ys = [to(q)[1] for _, q in poly]
                    ax.plot(xs, ys, color=lc, lw=3.0, ls=ls, solid_capstyle="round", zorder=6, alpha=0.9)
            if s["via"]:
                q = to(s["via"])
                ax.add_patch(plt.Circle(q, 0.2, fill=False, ec=lc, lw=2, zorder=7))
                if s["ball"] == "plane":
                    ax.plot([q[0]], [q[1]], marker="X", ms=11, color=lc, mec="k", mew=0.8, zorder=9)
            if s["pad_via"] == "pour":
                p = next(pp for pp in r["pads"] if pp["net"] == s["net"])
                q = to(p["at"])
                ax.text(q[0], q[1] + 0.35, "pour", fontsize=7, color=lc, ha="center", va="top", fontweight="bold", zorder=9, clip_on=True)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=10)
    ax.plot([x0 + 0.5, x0 + 1.5], [y1 - 0.6, y1 - 0.6], color="k", lw=3)
    ax.text(x0 + 1.0, y1 - 0.75, "1 mm", ha="center", va="bottom", fontsize=8)


LEG = [Line2D([], [], color="#e6007e", lw=3, label="supply side: pad → via → ball"),
       Line2D([], [], color="#00a651", lw=3, label="ground side: pad → via → ball"),
       Line2D([], [], marker="X", ls="", ms=10, color="#777", mec="k", label="via reaches no ball ≤ 1 mm: to plane"),
       Line2D([], [], marker="o", ls="", mfc="none", mec="#777", ms=10, label="the via used (ring)"),
       Rectangle((0, 0), 1, 1, fc="#ff7f0e", ec="#ff7f0e", label="100 nF (top) / hatched = bottom"),
       Rectangle((0, 0), 1, 1, fc="#9467bd", ec="#9467bd", label="≥ 4.7 µF (top) / hatched = bottom"),
       Rectangle((0, 0), 1, 1, fc="#8c8c8c", ec="#8c8c8c", label="other (1 µF, 1 nF)"),
       Line2D([], [], marker="o", ls="", mfc="none", mec="#2e7d32", label="GND ball"),
       Line2D([], [], marker="o", ls="", mfc="none", mec="#c62828", label="supply ball"),
       Line2D([], [], color="#888", lw=1.2, alpha=0.4, label="DQS / CK tracks (faint; L1 red, L4 green, L6 blue)"),
       Rectangle((0, 0), 1, 1, fc="#fff3b0", ec="none", label="empty middle columns")]
results = {}
for g in GROUPS:
    parts = [fpd[r] for r in g]
    ref = next((f for f in parts if f["layer"] == "TOP"), parts[0])
    caprefs = [c["ref"] for c in pc["caps"] if c["mem"] in g]
    L = loops_for(caprefs, set(g), strip_test(ref["ref"]))
    to, half, mid = frame_to(ref["ref"])
    lim = ((-half[0] - 4, half[0] + 4), (-half[1] - 4, half[1] + 4))
    sides = ", ".join("%s on %s" % (f["ref"], "top" if f["layer"] == "TOP" else "bottom (mirrored)") for f in parts)
    base = os.path.join(OUTD, "%s_%s" % (re.sub(r"\W+", "_", LABEL), "_".join(g)))
    has_top = any(r["side"] == "TOP" for r in L)
    has_bot = any(r["side"] == "BOTTOM" for r in L)
    panels = [w for w, h in (("TOP", has_top), ("BOTTOM", has_bot)) if h] or [None]
    fig, axs = plt.subplots(1, len(panels), figsize=(12 * len(panels) + 4, 13), dpi=100, squeeze=False)
    for ax, w in zip(axs[0], panels):
        panel(ax, to, lim, half, mid, parts, L, w, "%s capacitors" % ({"TOP": "top-side", "BOTTOM": "bottom-side"}.get(w, "all")))
    fig.suptitle("%s (%s): decoupling loops at DRAM %s; field + 4 mm, drawn in %s's frame (top view)" % (LABEL, MEMT, sides, ref["ref"]),
                 fontsize=12)
    fig.legend(handles=LEG, loc="center right", fontsize=9, frameon=False)
    fig.subplots_adjust(left=0.04, right=0.80 if len(panels) == 2 else 0.70, top=0.93, bottom=0.05, wspace=0.08)
    fig.savefig(base + "_loops.png")
    plt.close(fig)
    write_table(base + "_loops.txt", "%s (%s), DRAM %s" % (LABEL, MEMT, sides), L)
    results["+".join(g)] = summary(L)
    print(base + "_loops.png", results["+".join(g)])
# SoC VCC_DDR capacitors
caprefs = [c["ref"] for c in pc["soc"]["vcc_ddr_caps"]]
L = loops_for(caprefs, {soc["ref"]})
to, half, mid = frame_to(soc["ref"])
qs = [to(p["at"]) for p in fpd[soc["ref"]]["pads"] if p["net"] == "VCC_DDR"] + [to(p["at"]) for r in L for p in r["pads"]]
lim = ((min(q[0] for q in qs) - 1.5, max(q[0] for q in qs) + 1.5), (min(q[1] for q in qs) - 1.5, max(q[1] for q in qs) + 1.5))
fig, axs = plt.subplots(1, 1, figsize=(16, 12), dpi=100, squeeze=False)
panel(axs[0][0], to, lim, None, None, [fpd[soc["ref"]]], L, None, "SoC %s VCC_DDR capacitors (all on the back side), SoC frame, A1 top-left" % soc["ref"])
fig.suptitle("%s (%s): SoC VCC_DDR decoupling loops" % (LABEL, MEMT), fontsize=12)
fig.legend(handles=LEG, loc="center right", fontsize=9, frameon=False)
fig.subplots_adjust(left=0.04, right=0.72, top=0.93, bottom=0.05)
base = os.path.join(OUTD, "%s_SoC_VCC_DDR" % re.sub(r"\W+", "_", LABEL))
fig.savefig(base + "_loops.png")
plt.close(fig)
write_table(base + "_loops.txt", "%s (%s), SoC %s VCC_DDR capacitors" % (LABEL, MEMT, soc["ref"]), L)
results["SoC"] = summary(L)
print(base + "_loops.png", results["SoC"])
json.dump(results, open(os.path.join(OUTD, "%s_loops_summary.json" % re.sub(r"\W+", "_", LABEL)), "w"), indent=1)
