"""Side-by-side pictures, official LP4X (or EVB1) left, ours right, same scale, our SoC frame (north up).
Usage: python -I plot.py"""
import json, math, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle, Polygon
from matplotlib.collections import PatchCollection, LineCollection

FA = "E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core/core/fan_assign.json"
A = json.load(open(FA, encoding="utf-8"))["bga"]["U1"]
D = {b: json.load(open("data/%s_n.json" % b, encoding="utf-8")) for b in ("lp4x", "evb1", "ours")}
AN = {b: json.load(open("data/%s_a.json" % b)) for b in ("lp4x", "evb1", "ours")}
KC = {"gnd": "#2e8b57", "bigsup": "#d1495b", "smallsup": "#edae49", "ddr": "#00798c", "other": "#8d99ae", "other_sig": "#8d99ae"}
OUT = "img/"


def kind_of_net(b, net):
    k = AN[b]["netkind"].get(net)
    return k


def colour_net(b, net):
    k = kind_of_net(b, net)
    if k in ("gnd",) or net in ("GND", "TVSS"):
        return KC["gnd"]
    if k == "bigsup":
        return KC["bigsup"]
    if k == "smallsup":
        return KC["smallsup"]
    if k == "ddr":
        return KC["ddr"]
    return "#3d405b"


def draw(ax, b, layer, box, show_balls=True, plan=False, l3=False, bones_only=False):
    d = D[b]
    x0, y0, x1, y1 = box
    inb = lambda p, m=0.5: x0 - m <= p[0] <= x1 + m and y0 - m <= p[1] <= y1 + m
    ax.add_patch(Rectangle((-9.1, -9.1), 18.2, 18.2, fill=False, ls="--", lw=0.6, ec="#999999"))
    if l3:
        try:
            z = np.load("data/%s_l3.npz" % b)
            cols = {"VDD_CPU": "#e76f51", "VDD_LOGIC": "#f4a261", "VDD_GPU": "#2a9d8f", "VDD_NPU": "#8ab17d",
                    "VCC_DDR": "#9b5de5", "GND": "#cccccc"}
            for k in z.files:
                m = z[k]
                c = cols.get(k, "#adb5bd")
                rgba = np.zeros(m.shape + (4,))
                rgba[m] = matplotlib.colors.to_rgba(c, 0.55)
                ax.imshow(rgba, extent=(-9.6, 9.6 + 0.02, 9.6 + 0.02, -9.6), origin="upper", interpolation="nearest", zorder=0)
        except FileNotFoundError:
            pass
    if show_balls:
        pats, fcs = [], []
        for n, bl in d["balls"].items():
            if not inb(bl["at"]):
                continue
            k = AN[b]["balls"][n]["kind"]
            pats.append(Circle(bl["at"], 0.15))
            fcs.append(KC.get(k, "#8d99ae") if (bl["net"] or b != "ours") else "#ffffff")
        pc = PatchCollection(pats, facecolor=fcs, edgecolor="#555555", lw=0.2, alpha=0.35 if layer != "L1" else 0.8, zorder=2)
        ax.add_collection(pc)
    segs, cols, lws = [], [], []
    for t in d["tracks"]:
        if t["layer"] != layer or not (inb(t["s"]) or inb(t["e"])):
            continue
        if bones_only and kind_of_net(b, t["net"]) not in ("gnd", "bigsup", "smallsup") and t["net"] not in ("GND", "TVSS"):
            continue
        segs.append([t["s"], t["e"]])
        cols.append(colour_net(b, t["net"]))
        lws.append(t["w"])
    if segs:
        # linewidth in points: data mm -> points
        fig = ax.figure
        ppm = (ax.get_window_extent().width / (x1 - x0)) * 72 / fig.dpi
        ax.add_collection(LineCollection(segs, colors=cols, linewidths=[w * ppm for w in lws], capstyle="round", zorder=3))
    pats, fcs = [], []
    for v in d["vias"]:
        if not inb(v["at"]):
            continue
        pats.append(Circle(v["at"], v["w"] / 2))
        fcs.append(colour_net(b, v["net"]))
    ax.add_collection(PatchCollection(pats, facecolor=fcs, edgecolor="black", lw=0.25, zorder=4))
    pats = [Circle(v["at"], v["drill"] / 2) for v in d["vias"] if inb(v["at"])]
    ax.add_collection(PatchCollection(pats, facecolor="white", edgecolor="none", zorder=5))
    if plan and b == "ours":
        pats = []
        for v in A["vias"]:
            if v["role"] == "placeholder" and inb(v["pos"]):
                pats.append(Circle(v["pos"], 0.15))
        ax.add_collection(PatchCollection(pats, facecolor="none", edgecolor="#6c757d", lw=0.5, ls=(0, (2, 1)), zorder=4))
        for ch in A["channels"]:
            ss = ch["sites"]
            xs = [(s[0] - 14) * 0.65 for s in ss]
            ys = [(s[1] - 14) * 0.65 for s in ss]
            ax.add_patch(Rectangle((min(xs), min(ys)), max(xs) - min(xs), max(ys) - min(ys), fill=False, ec="#0077b6", lw=0.6, ls=":", zorder=6))
            for s in ch.get("used", []):
                ax.add_patch(Rectangle(((s[0] - 14) * 0.65 - 0.2, (s[1] - 14) * 0.65 - 0.2), 0.4, 0.4, fill=False, ec="#0077b6", lw=0.8, zorder=6))
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=6)
    ax.grid(False)


def pair(fname, title, layer, box, left="lp4x", **kw):
    w = 16 if (box[2] - box[0]) > 12 else 14
    fig, axs = plt.subplots(1, 2, figsize=(w, w / 2 + 0.6), dpi=160)
    for ax in axs:
        ax.set_xlim(box[0], box[2])
        ax.set_ylim(box[3], box[1])
        ax.set_aspect("equal")
        ax.set_title("x", fontsize=9)
        ax.tick_params(labelsize=6)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.canvas.draw()
    for ax, b in zip(axs, (left, "ours")):
        draw(ax, b, layer, box, **kw)
        ax.set_title({"lp4x": "官方 LP4X", "evb1": "官方 EVB1", "ours": "本板 (rk3568_ddr3_core)"}[b] + "  " + title, fontsize=9)
    fig.text(0.5, 0.01, "坐标：SoC 中心为原点，x 向东、y 向南（北在上），单位 mm；虚线框为球区边（±9.1）。"
             "颜色：绿 地，红 五路大电源，黄 小电源，青 DDR 信号，深灰 其他信号；过孔白点为钻孔。"
             + ("右图灰色虚圈为占位球的计划过孔（未画），蓝点线框为 16 段软电源通道，蓝实框为通道旁用掉的过孔位。" if kw.get("plan") else ""),
             ha="center", fontsize=7)
    fig.savefig(OUT + fname)
    plt.close(fig)
    print("wrote", fname)


plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
FULL = (-10.0, -10.0, 10.0, 10.0)
NW = (-9.8, -9.8, -2.0, -2.0)
for L, nm in (("L1", "L1 顶层"), ("L4", "L4 内层信号"), ("L6", "L6 底层")):
    pair("full_%s.png" % L, nm, L, FULL, plan=True)
    pair("nw_%s.png" % L, nm + "（西北 DDR 角）", L, NW, plan=True)
    pair("nw_%s_evb1.png" % L, nm + "（西北 DDR 角）", L, NW, left="evb1", plan=True)
pair("vias_bones.png", "过孔和狗骨（L1 上只画电源和地的连线）", "L1", FULL, plan=True, bones_only=True)
pair("l3_power.png", "L3 电源层（官方：铺铜按网络着色；本板：阶段 5 还没有铜，只有过孔）", "L3", FULL, plan=True, l3=True, show_balls=False)
