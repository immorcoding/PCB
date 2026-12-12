"""Stage 4n pictures: official EVB1 | C (stage4m board head, tag stage4-verC) | E (this run, tag stage4-verE) (BGA-centre
mm, x east, y south, north up), same scale; stage4m pics2.py with the columns changed, plus 08 (analog small-supply
cluster on L6, official | E, part references) and 09 (south edge where the MIPI pairs leave, L1 and L6).
Run: python -I scripts/pics3.py [01 .. 09]"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Circle, Polygon, Rectangle, Patch
from matplotlib.lines import Line2D
from clib2 import *

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
OUT = BASE
NAMES = {"A": "A（stage4l）", "C": "C：上一版（stage4-verC，工具 3addedf）", "E": "E：本次（stage4-verE，工具 8b807a9）", "evb1": "官方 EVB1"}
LZH = {"L1": "L1 顶层（焊盘层）", "L3": "L3 内层电源", "L4": "L4 内层信号", "L6": "L6 底层", "L3+L4": "L3（斜线）+ L4（实心）", "all": "小电源线，全部层"}
NETC = {"VCC_DDR": "#d62728", "VDD_CPU": "#ff7f0e", "VDD_GPU": "#9467bd", "VDD_LOGIC": "#8c564b", "VDD_NPU": "#e377c2"}
WBIN = [(0.0, 0.2, "#d62728", "< 0.2 mm"), (0.2, 0.3, "#f0a30a", "0.2 – 0.3 mm"), (0.3, 9.0, "#1f5fd4", "≥ 0.3 mm")]
B = {}


def board(b):
    if b not in B:
        B[b] = load(b)
    return B[b]


SMALLC = {}                                   # 08: one colour per small-supply net (same in both columns)
PAL = ["#1f77b4", "#ff7f0e", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22", "#393b79",
       "#ad494a", "#843c39", "#7b4173", "#aec7e8", "#ffbb78", "#ff9896", "#c5b0d5", "#c49c94", "#f7b6d2", "#9edae5",
       "#dbdb8d", "#5254a3", "#e7ba52", "#bd9e39", "#d6616b", "#a55194", "#ce6dbd", "#de9ed6", "#6b6ecf", "#000000"]   # no greens (GND)


def col(d, net, pernet):
    if net in SMALLC:
        return SMALLC[net]
    if pernet and net in NETC:
        return NETC[net]
    return COL[d["cls"](net)]


def seg_poly(a, b, r):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1e-9
    nx, ny = -dy / L * r, dx / L * r
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def wcol(w):
    for lo, hi, c, _ in WBIN:
        if lo - 1e-6 <= w < hi - 1e-6:
            return c
    return WBIN[-1][2]


def draw(ax, b, layer, box, labels=False, parts=False, pernet=False, lfont=4.2, mode=None, wlabels=None):
    d = board(b)
    cls = d["cls"]
    x0, y0, x1, y1 = box
    m = 0.6
    inb = lambda p: x0 - m <= p[0] <= x1 + m and y0 - m <= p[1] <= y1 + m
    rgba = lambda net, a: matplotlib.colors.to_rgba(col(d, net, pernet), a)
    layers = ["L3", "L4"] if layer == "L3+L4" else [layer]
    if mode != "width":
        for L in layers:
            for z in d["zones"]:
                ps = z["filled"].get(L, [])
                dashed = False
                if not ps and b in ("A", "C", "E") and L in z["layers"]:
                    ps = [{"outline": o["outline"], "holes": []} for o in z["outline"]]
                    dashed = True
                for p in ps:
                    xs = [q[0] for q in p["outline"]]
                    ys = [q[1] for q in p["outline"]]
                    if not (min(xs) < x1 and max(xs) > x0 and min(ys) < y1 and max(ys) > y0):
                        continue
                    ax.add_patch(Polygon(p["outline"], closed=True, fc=rgba(z["net"], 0.12 if dashed else 0.22),
                                         ec=rgba(z["net"], 0.8 if dashed else 0.6), lw=0.6 if dashed else 0.4,
                                         ls="--" if dashed else "-", zorder=1))
                    for h in p["holes"]:
                        ax.add_patch(Polygon(h, closed=True, fc="white", ec="none", zorder=1.1))
            for bk in blocks(b):
                if bk.get("layer", "L3") != L or L == "L6":
                    continue
                c = NETC.get(bk["net"], "#d62728")
                g = 0.02
                gx = np.arange(-10.6, 10.6, g)
                X, Y = np.meshgrid(gx, gx)
                M = np.zeros(X.shape, bool)
                for r in bk["rects"]:
                    M |= (X >= r[0]) & (X <= r[2]) & (Y >= r[1]) & (Y <= r[3])
                ax.contourf(X, Y, M.astype(float), levels=[0.5, 1.5], colors=[matplotlib.colors.to_rgba(c, 0.25)], zorder=1)
                ax.contour(X, Y, M.astype(float), levels=[0.5], colors=[c], linewidths=0.6, zorder=1.05)
    ax.add_patch(Rectangle((-EDGE, -EDGE), 2 * EDGE, 2 * EDGE, fill=False, ls="--", lw=0.6, ec="#777777", zorder=1.2))
    if layer == "L1" and mode != "width":
        pats, cols = [], []
        for n, bl in d["balls"].items():
            if inb(bl["at"]):
                pats.append(Circle(bl["at"], (bl["size"][0] if bl.get("size") else 0.3) / 2))
                cols.append(rgba(bl["net"], 0.95))
        ax.add_collection(PatchCollection(pats, facecolors=cols, edgecolors="none", zorder=4))
    else:
        ax.add_collection(PatchCollection([Circle(bl["at"], 0.15) for bl in d["balls"].values() if inb(bl["at"])],
                                          facecolors="none", edgecolors="#bbbbbb", lw=0.3, zorder=1.5))
    for L in (["L1", "L3", "L4", "L6"] if mode == "width" else layers):
        pats, cols = [], []
        for t in d["tracks"]:
            if t["layer"] != L or not t["net"] or not (inb(t["s"]) or inb(t["e"])):
                continue
            if mode == "width":
                if cls(t["net"]) != "small":
                    continue
                c = matplotlib.colors.to_rgba(wcol(t["w"]), 0.9)
            else:
                c = rgba(t["net"], 0.6 if (layer == "L3+L4" and L == "L3") else 0.85)
            r = t["w"] / 2
            for p in (Polygon(seg_poly(t["s"], t["e"], r)), Circle(t["s"], r), Circle(t["e"], r)):
                pats.append(p)
                cols.append(c)
        hatch = "////" if (layer == "L3+L4" and L == "L3") else None
        pc = PatchCollection(pats, facecolors=cols, edgecolors="white" if hatch else "none", lw=0, zorder=3 if L != "L3" else 2.8)
        if hatch:
            pc.set_hatch(hatch)
        ax.add_collection(pc)
    if parts:
        pats, cols, outl = [], [], []
        for f in d["parts"]:
            if f["layer"] != layer or not inb(f["at"]):
                continue
            outl.append(Polygon(part_outline(d, f), closed=True))
            for p in f["pads"]:
                pats.append(Polygon(pad_rect(d, p), closed=True))
                cols.append(rgba(p["net"], 0.95))
        ax.add_collection(PatchCollection(pats, facecolors=cols, edgecolors="#222222", lw=0.25, zorder=5))
        ax.add_collection(PatchCollection(outl, facecolors="none", edgecolors="#ffa500", lw=0.9, zorder=5.5))
    vs = [v for v in d["vias"] if inb(v["at"])]
    va = 0.35 if mode == "width" else 0.95
    ax.add_collection(PatchCollection([Circle(v["at"], v["w"] / 2) for v in vs],
                                      facecolors=[(matplotlib.colors.to_rgba("#999999", va) if mode == "width" else rgba(v["net"], va)) for v in vs],
                                      edgecolors="#333333", lw=0.2, zorder=6))
    ax.add_collection(PatchCollection([Circle(v["at"], v["drill"] / 2) for v in vs], facecolors="white", edgecolors="none", zorder=6.1))
    if labels:
        for n, bl in d["balls"].items():
            if x0 <= bl["at"][0] <= x1 and y0 <= bl["at"][1] <= y1:
                ax.text(bl["at"][0], bl["at"][1] - 0.21, n, fontsize=lfont, ha="center", va="center",
                        color="#b00000" if n in MUST else "#000000", fontweight="bold" if n in MUST else "normal", zorder=7)
        if parts:
            for f in d["parts"]:
                if f["layer"] == layer and x0 <= f["at"][0] <= x1 and y0 <= f["at"][1] <= y1:
                    ax.text(f["at"][0], f["at"][1], f["ref"], fontsize=4.5, ha="center", va="center", color="#7a3d00",
                            zorder=8, fontweight="bold")
    if wlabels:
        nets = {d["balls"][n]["net"] for n in wlabels}
        for t in d["tracks"]:
            if t["net"] in nets and t["layer"] in layers and (x0 <= t["s"][0] <= x1 or x0 <= t["e"][0] <= x1):
                Ls = math.dist(t["s"], t["e"])
                if Ls < 0.12:
                    continue
                mx, my = (t["s"][0] + t["e"][0]) / 2, (t["s"][1] + t["e"][1]) / 2
                if not (x0 <= mx <= x1 and y0 <= my <= y1):
                    continue
                ax.text(mx, my, "%s %.3g" % (t["layer"][1], t["w"]), fontsize=5.2, ha="center", va="center", color="#000000",
                        zorder=9, bbox=dict(boxstyle="round,pad=0.08", fc="#ffff99" if t["layer"] == "L4" else "#ccffff",
                                            ec="none", alpha=0.85))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=7)
    ax.grid(True, lw=0.2, color="#dddddd", zorder=0)


def legend(fig, parts=False, pernet=False, y=0.012, mode=None, extra=None):
    if mode == "width":
        h = [Patch(color=c, label=l) for _, _, c, l in WBIN] + [Patch(color="#999999", label="过孔（所有网络，淡）")]
    else:
        h = [Patch(color=COL[k], label=CLS_ZH[k]) for k in ("gnd", "big", "small", "sig", "pair", "none")]
        if pernet:
            h = [Patch(color=COL[k], label=CLS_ZH[k]) for k in ("gnd", "small", "sig", "pair")] + \
                [Patch(color=c, label=n) for n, c in NETC.items()]
        if parts:
            h.append(Line2D([], [], color="#ffa500", lw=1.5, label="器件外框（焊盘外接矩形）"))
    if extra:
        h = [Patch(color=COL["gnd"], label=CLS_ZH["gnd"])] + extra + [Line2D([], [], color="#ffa500", lw=1.5, label="器件外框（焊盘外接矩形）")]
    fig.legend(handles=h, loc="lower center", ncol=min(len(h), 9), fontsize=8, frameon=False, bbox_to_anchor=(0.5, y))


def figure(fname, title, layer, box, px_w=3600, dpi=150, note="", bs=("evb1", "C", "E"), extra=None, bottom=1.05, **kw):
    w_in = px_w / dpi
    pw = (w_in - 0.4) / len(bs)
    ph = pw * (box[3] - box[1]) / (box[2] - box[0])
    h_in = ph + 0.45 + bottom
    fig, axs = plt.subplots(1, len(bs), figsize=(w_in, h_in), dpi=dpi, squeeze=False)
    fig.subplots_adjust(left=0.02, right=0.995, top=1 - 0.6 / h_in, bottom=0.8 / h_in, wspace=0.07)
    for j, b in enumerate(bs):
        draw(axs[0][j], b, layer, box, **kw)
        axs[0][j].set_title("%s  %s" % (NAMES[b], LZH[layer]), fontsize=11)
    fig.suptitle(title, fontsize=13, y=1 - 0.14 / h_in)
    legend(fig, parts=kw.get("parts"), pernet=kw.get("pernet"), y=0.33 / h_in, mode=kw.get("mode"), extra=extra)
    fig.text(0.5, 0.07 / h_in, "坐标 = BGA 中心 mm（x 向东，y 向南，北在上；官方板按球名对到同一框架）；铜按真实尺寸；过孔白点为钻孔；"
             "虚线框 = 球区边（±9.1）。C、E 的 L3 是 fan_plan.toml [[block]] 矩形并集（规划，未铺铜）；L6 电源块是填充后的铺铜。%s" % note,
             ha="center", fontsize=8)
    fig.savefig(os.path.join(OUT, fname), dpi=dpi)
    plt.close(fig)
    print("wrote", fname, "%dx%d px" % (round(w_in * dpi), round(h_in * dpi)), flush=True)


def figure_rows(fname, title, layers, box, px_w=3600, dpi=150, note="", bs=("evb1", "C", "E"), **kw):
    """one row per layer, one column per board"""
    w_in = px_w / dpi
    pw = (w_in - 0.4) / len(bs)
    ph = pw * (box[3] - box[1]) / (box[2] - box[0])
    h_in = len(layers) * (ph + 0.35) + 0.45 + 1.05
    fig, axs = plt.subplots(len(layers), len(bs), figsize=(w_in, h_in), dpi=dpi, squeeze=False)
    fig.subplots_adjust(left=0.02, right=0.995, top=1 - 0.6 / h_in, bottom=0.8 / h_in, wspace=0.07, hspace=0.12)
    for i, L in enumerate(layers):
        for j, b in enumerate(bs):
            draw(axs[i][j], b, L, box, **kw)
            axs[i][j].set_title("%s  %s" % (NAMES[b], LZH[L]), fontsize=11)
    fig.suptitle(title, fontsize=13, y=1 - 0.14 / h_in)
    legend(fig, parts=kw.get("parts"), pernet=kw.get("pernet"), y=0.33 / h_in)
    fig.text(0.5, 0.07 / h_in, "坐标 = BGA 中心 mm（x 向东，y 向南，北在上）；铜按真实尺寸；过孔白点为钻孔；虚线 = 球区边（±9.1）。%s" % note,
             ha="center", fontsize=8)
    fig.savefig(os.path.join(OUT, fname), dpi=dpi)
    plt.close(fig)
    print("wrote", fname, "%dx%d px" % (round(w_in * dpi), round(h_in * dpi)), flush=True)


bx = lambda cx, cy, h: (cx - h, cy - h, cx + h, cy + h)
ANALOG = (0.6, -0.7, 5.8, 4.7)
SOUTH = (-4.6, 4.6, 3.6, 10.6)
FIELD = bx(0, 0, 10.6)
CENTRE = bx(0, 0, 4.5)
EAST = (0.9, -2.6, 10.3, 10.3)

if __name__ == "__main__":
    want = sys.argv[1:] or ["01", "02", "03", "04", "05", "06", "07", "08", "09"]
    if "01" in want:
        figure("01_L1_field.png", "RK3568 球区整体，L1 焊盘层", "L1", FIELD)
    if "02" in want:
        figure("02_L3_power.png", "球区 L3：大电源块 / 官方铺铜，L3 上的小电源线和过孔", "L3", FIELD, pernet=True)
    if "03" in want:
        figure("03_L4.png", "球区 L4：小电源和信号", "L4", FIELD)
    if "04" in want:
        figure("04_L6_parts.png", "球区 L6 背面：器件、过孔、走线、L6 电源块", "L6", FIELD, parts=True, pernet=True)
    if "05" in want:
        figure("05_centre_zoom_L6.png", "球区中心 9 × 9 mm，L6 背面：器件焊盘和过孔", "L6", CENTRE, parts=True, labels=True,
               pernet=True)
    if "06" in want:
        figure("06_east_must_L3_L4.png", "必保球 M20 R20 R21 U20 U21 V17 V18 V19 一带到东、南边：L3（斜线）和 L4（实心）叠画，"
               "标签 = 层 + 线宽 mm（黄 L4，青 L3）", "L3+L4", EAST, labels=True, pernet=True, lfont=6, wlabels=MUST,
               px_w=4200)
    if "07" in want:
        figure("07_small_supply_width.png", "球区内全部小电源线（L1 L3 L4 L6 合画）按线宽着色", "all", FIELD, mode="width",
               note="只画小电源网络的线。")
    if "08" in want:
        nets = []
        for b in ("evb1", "E"):
            d = board(b)
            for n, bl in sorted(d["balls"].items()):
                x, y = bl["at"]
                if ANALOG[0] <= x <= ANALOG[2] and ANALOG[1] <= y <= ANALOG[3] and d["cls"](bl["net"]) == "small" and bl["net"] not in nets:
                    nets.append(bl["net"])
        SMALLC.update({n: PAL[k % len(PAL)] for k, n in enumerate(sorted(nets))})
        figure("08_analog_cluster_L6.png", "模拟小电源一带（V17–Y21、R20–U21）L6 背面：器件位号、过孔、走线；小电源按网络着色",
               "L6", ANALOG, bs=("evb1", "E"), parts=True, labels=True, lfont=6, px_w=3600, bottom=1.5,
               extra=[Patch(color=c, label=n) for n, c in SMALLC.items()],
               note="官方位号是 EVB1 的（C1xxx），E 的是本板的。")
        SMALLC.clear()
    if "09" in want:
        figure_rows("09_south_mipi_L1_L6.png", "南边 MIPI 差分对出球区一带：L1（上）和 L6（下）；品红 = 差分对", ["L1", "L6"], SOUTH,
                    labels=True, lfont=5, px_w=4200)
