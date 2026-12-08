# core power map, draft 1: BGA-centre mm, x east, y south (rects: x0, y0, x1, y1)
import json, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
B = json.load(open(sys.argv[1]))["balls"]
COL = {"VCC_DDR": "#d62728", "VDD_CPU": "#1f77b4", "VDD_LOGIC": "#2ca02c", "VDD_GPU": "#9467bd", "VDD_NPU": "#ff7f0e"}
CORE = {
 "VCC_DDR":   [(-3.9, -4.55, 0.65, -3.9), (-3.9, -3.9, 0.0, -3.25), (-3.9, -3.25, -2.6, -1.3)],
 "VDD_CPU":   [(0.0, -3.9, 2.6, -1.95), (1.3, -1.95, 1.95, -1.3)],
 "VDD_NPU":   [(2.6, -1.95, 3.9, 0.0), (1.95, -0.65, 2.6, 0.0)],
 "VDD_LOGIC": [(-1.95, -2.6, -1.3, 1.3), (-1.3, -1.3, 1.3, 0.0), (0.65, 0.0, 1.3, 1.3)],
 "VDD_GPU":   [(-1.3, 0.0, -0.65, 1.3), (-2.6, 1.3, -0.65, 1.95)],
}
EXIT = {
 "VCC_DDR":   [(-9.1, -9.1, 0.65, -4.55), (-9.1, -4.55, -3.9, -1.3)],
 "VDD_CPU":   [(0.65, -9.1, 9.1, -3.9), (2.6, -3.9, 9.1, -1.95)],
 "VDD_NPU":   [(3.9, -1.95, 9.1, 0.0)],
 "VDD_LOGIC": [(1.3, 0.0, 9.1, 1.3), (-0.3, 1.3, 9.1, 9.1)],
 "VDD_GPU":   [(-3.9, 1.95, -0.65, 9.1)],
}
fig, axs = plt.subplots(1, 2, figsize=(20, 10))
for ax, title, sets in ((axs[0], "L3: five blocks, core + way out (rest: GND)", (CORE, EXIT)), (axs[1], "L6 (back): patches under the core, capacitors sit on them", (CORE,))):
    for S in sets:
        for n, rs in S.items():
            for x0, y0, x1, y1 in rs:
                ax.add_patch(Rectangle((x0, y0), x1-x0, y1-y0, fc=COL[n], ec=COL[n], alpha=0.28 if S is CORE else 0.13, lw=1))
    for k, b in B.items():
        n = b.get("net") or ""; x, y = b["at"]
        if n in COL: ax.plot(x, y, "o", ms=7, color=COL[n])
        elif n == "GND": ax.plot(x, y, "o", ms=3, color="#888888")
        elif any(t in n.upper() for t in ("VDD", "VCC", "AVDD")): ax.plot(x, y, "s", ms=4, color="#222222")
        else: ax.plot(x, y, "o", ms=3, mfc="none", color="#bbbbbb")
        if n in COL: ax.annotate(k, (x, y), fontsize=5, ha="center", va="bottom", xytext=(0, 4), textcoords="offset points")
    for n, c in COL.items(): ax.plot([], [], "o", color=c, label=n)
    ax.plot([], [], "o", ms=3, color="#888888", label="GND"); ax.plot([], [], "s", ms=4, color="#222222", label="small supply")
    ax.set_xlim(-9.4, 9.4); ax.set_ylim(9.4, -9.4); ax.set_aspect("equal"); ax.set_title(title); ax.legend(loc="lower left", fontsize=7); ax.grid(alpha=0.2)
fig.tight_layout(); fig.savefig(sys.argv[2], dpi=110)
