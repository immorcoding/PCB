"""Draw the three back-side pad pairs under U1 (stage 4o review, pad_pairs).

Reads rk3568_ddr3_core.kicad_pcb as text (no KiCad, not a heavy job) and draws
  overview.png          B.Cu under U1: pads, vias, B.Cu tracks, references, the three places ringed
  pair1..3.png          3 x 3 mm close-ups: pad outlines, B.Mask openings, via, the gap dimensioned
View convention for all four: seen from the top THROUGH the board (not mirrored),
X right / Y down in board millimetres, the same as KiCad's default view and its X/Y readout.

Run: E:/Anaconda/Anaconda3/python draw_pad_pairs.py   (from any directory)
Prints the computed numbers (gaps, mask web) that README.md quotes.
"""
import math
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Ellipse

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, "..", "..", "..", "rk3568_ddr3_core.kicad_pcb"))

PLACES = [  # (refA, padA, refB, padB, net, via xy given in the brief)
    ("C58", "2", "C59", "2", "GND", (127.45, 130.375)),
    ("C94", "1", "C95", "1", "VDDA0V9_PMU", (129.725, 129.075)),
    ("C98", "1", "C102", "1", "VDDA_0V9", (131.025, 127.775)),
]


# ---------------------------------------------------------------- s-expression
def tokenize(text):
    for m in re.finditer(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text):
        t = m.group(0)
        yield t


def parse(text):
    stack = [[]]
    for t in tokenize(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            e = stack.pop()
            stack[-1].append(e)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    return stack[0][0]


def kids(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def kid(node, name):
    k = kids(node, name)
    return k[0] if k else None


def fnum(x):
    return float(x)


# ---------------------------------------------------------------- geometry
def rot(x, y, deg):
    """KiCad rotation (degrees, Y down): point rotated as the footprint is."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def load():
    root = parse(open(BOARD, encoding="utf-8").read())
    setup = kid(root, "setup")
    mask_clr = fnum(kid(setup, "pad_to_mask_clearance")[1])
    mask_web = fnum(kid(setup, "solder_mask_min_width")[1])
    tent = kid(setup, "tenting")
    tented_back = tent is not None and kid(tent, "back") is not None and kid(tent, "back")[1] == "yes"
    pads, fps = [], []
    for fp in kids(root, "footprint"):
        layer = kid(fp, "layer")[1]
        at = kid(fp, "at")
        fx, fy = fnum(at[1]), fnum(at[2])
        frot = fnum(at[3]) if len(at) > 3 else 0.0
        ref = next((p[2] for p in kids(fp, "property") if p[1] == "Reference"), "?")
        fp_margin = kid(fp, "solder_mask_margin")
        fp_margin = fnum(fp_margin[1]) if fp_margin else None
        crt = []
        for r in kids(fp, "fp_rect"):
            if kid(r, "layer")[1].endswith("CrtYd"):
                s, e = kid(r, "start"), kid(r, "end")
                pts = [(fnum(s[1]), fnum(s[2])), (fnum(e[1]), fnum(s[2])),
                       (fnum(e[1]), fnum(e[2])), (fnum(s[1]), fnum(e[2]))]
                crt.append([(fx + rot(x, y, frot)[0], fy + rot(x, y, frot)[1]) for x, y in pts])
        fps.append(dict(ref=ref, layer=layer, x=fx, y=fy, rot=frot, crt=crt))
        for p in kids(fp, "pad"):
            pat = kid(p, "at")
            px, py = fnum(pat[1]), fnum(pat[2])
            prot = fnum(pat[3]) if len(pat) > 3 else 0.0  # absolute in the file (includes the footprint's)
            dx, dy = rot(px, py, frot)
            size = kid(p, "size")
            layers = kid(p, "layers")[1:]
            net = kid(p, "net")
            rr = kid(p, "roundrect_rratio")
            m = kid(p, "solder_mask_margin")
            margin = fnum(m[1]) if m else (fp_margin if fp_margin is not None else mask_clr)
            pads.append(dict(ref=ref, num=p[1], shape=p[3], x=fx + dx, y=fy + dy, rot=prot,
                             w=fnum(size[1]), h=fnum(size[2]), layers=layers,
                             net=net[1] if net else "", rr=fnum(rr[1]) if rr else 0.0,
                             margin=margin, fp_layer=layer))
    vias = []
    for v in kids(root, "via"):
        at = kid(v, "at")
        vias.append(dict(x=fnum(at[1]), y=fnum(at[2]), size=fnum(kid(v, "size")[1]),
                         drill=fnum(kid(v, "drill")[1]), net=kid(v, "net")[1] if kid(v, "net") else ""))
    tracks = []
    for t in kids(root, "segment"):
        if kid(t, "layer")[1] == "B.Cu":
            s, e = kid(t, "start"), kid(t, "end")
            tracks.append(((fnum(s[1]), fnum(s[2])), (fnum(e[1]), fnum(e[2])), fnum(kid(t, "width")[1])))
    return dict(mask_clr=mask_clr, mask_web=mask_web, tented_back=tented_back,
                pads=pads, fps=fps, vias=vias, tracks=tracks)


def pad_box(p, grow=0.0):
    """Axis-aligned extent of the pad (pads here sit at 0/90/180/270)."""
    w, h = p["w"] + 2 * grow, p["h"] + 2 * grow
    if round(p["rot"]) % 180 == 90:
        w, h = h, w
    return p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2


def add_pad(ax, p, grow=0.0, **kw):
    x0, y0, x1, y1 = pad_box(p, grow)
    w, h = x1 - x0, y1 - y0
    if p["shape"] == "circle":
        ax.add_patch(Circle((p["x"], p["y"]), w / 2, **kw))
        return
    if p["shape"] == "oval":
        ax.add_patch(Ellipse((p["x"], p["y"]), w, h, **kw))
        return
    r = p["rr"] * min(p["w"], p["h"]) + grow if p["shape"] == "roundrect" else 0.0
    r = max(0.0, min(r, w / 2, h / 2))
    ax.add_patch(FancyBboxPatch((x0 + r, y0 + r), w - 2 * r, h - 2 * r,
                                boxstyle=f"round,pad={r}", **kw))


def find_pad(d, ref, num):
    return next(p for p in d["pads"] if p["ref"] == ref and p["num"] == num)


def gap_between(a, b):
    ax0, ay0, ax1, ay1 = pad_box(a)
    bx0, by0, bx1, by1 = pad_box(b)
    gx = max(bx0 - ax1, ax0 - bx1, 0.0)
    gy = max(by0 - ay1, ay0 - by1, 0.0)
    return gx, gy


CONV = "Seen from the top, through the board (NOT mirrored): X right, Y down, as KiCad's default view"


# ---------------------------------------------------------------- overview
def overview(d, out):
    u1 = next(f for f in d["fps"] if f["ref"] == "U1")
    xs = [p["x"] for p in d["pads"] if p["ref"] == "U1"]
    ys = [p["y"] for p in d["pads"] if p["ref"] == "U1"]
    m = 1.2
    X0, X1, Y0, Y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    inside = lambda x, y, e=0.0: X0 - e <= x <= X1 + e and Y0 - e <= y <= Y1 + e
    fig, ax = plt.subplots(figsize=(15, 15 * (Y1 - Y0) / (X1 - X0) + 0.8), dpi=170)
    ax.set_facecolor("#101418")
    # U1 ball field (on F.Cu) faint for orientation
    for p in d["pads"]:
        if p["ref"] == "U1":
            add_pad(ax, p, facecolor="none", edgecolor="#3a4450", lw=0.4)
    for (s, e, w) in d["tracks"]:
        if inside(*s, 1) or inside(*e, 1):
            ax.plot([s[0], e[0]], [s[1], e[1]], color="#2f6fb0", lw=max(w * 18, 0.4),
                    solid_capstyle="round", alpha=0.75, zorder=2)
    for p in d["pads"]:
        if "B.Cu" in p["layers"] and p["ref"] != "U1" and inside(p["x"], p["y"], 0.5):
            add_pad(ax, p, facecolor="#4f9de8", edgecolor="none", zorder=3)
    for v in d["vias"]:
        if inside(v["x"], v["y"], 0.5):
            ax.add_patch(Circle((v["x"], v["y"]), v["size"] / 2, facecolor="#c8b060", edgecolor="none", zorder=4))
            ax.add_patch(Circle((v["x"], v["y"]), v["drill"] / 2, facecolor="#101418", edgecolor="none", zorder=5))
    hot = {r for pl in PLACES for r in (pl[0], pl[2])}
    for f in d["fps"]:
        if f["layer"] == "B.Cu" and inside(f["x"], f["y"], 0.3):
            big = f["ref"] in hot
            ax.text(f["x"], f["y"], f["ref"], ha="center", va="center",
                    fontsize=6.5 if big else 4.6, color="#ffffff" if big else "#e8e8e8",
                    fontweight="bold" if big else "normal", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.1", fc="#c0392b" if big else "#00000088", ec="none")
                    if big else None)
    for i, (ra, na, rb, nb, net, _) in enumerate(PLACES, 1):
        a, b = find_pad(d, ra, na), find_pad(d, rb, nb)
        cx, cy = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        ax.add_patch(Circle((cx, cy), 0.62, facecolor="none", edgecolor="#ff3030", lw=2.5, zorder=8))
        ax.text(cx - 0.8, cy - 0.8, str(i), color="#ff3030", fontsize=18, fontweight="bold",
                ha="center", va="center", zorder=9,
                bbox=dict(boxstyle="circle,pad=0.15", fc="white", ec="#ff3030", lw=2))
        ax.text(cx + 0.85, cy + 0.95, f"{ra} / {rb}\n{net}", color="#ffff60", fontsize=10,
                fontweight="bold", ha="left", va="top", zorder=9,
                bbox=dict(boxstyle="round,pad=0.2", fc="#000000cc", ec="#ff3030"))
    ax.set_xlim(X0, X1)
    ax.set_ylim(Y1, Y0)
    ax.set_aspect("equal")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.grid(color="#ffffff", alpha=0.08, lw=0.5)
    ax.set_title("rk3568_ddr3_core — back side (B.Cu) under U1: the three shared-via pad pairs\n"
                 + CONV + ".\nBlue: B.Cu pads and tracks; gold: vias; grey outlines: U1 balls (F.Cu, for orientation only); "
                 "zone fills not drawn.", fontsize=10)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


# ---------------------------------------------------------------- close-ups
def closeup(d, i, place, out):
    ra, na, rb, nb, net, vxy = place
    a, b = find_pad(d, ra, na), find_pad(d, rb, nb)
    gx, gy = gap_between(a, b)
    vertical = gy > gx
    k = "y" if vertical else "x"
    if a[k] > b[k]:  # a = the pad with the smaller coordinate along the gap
        a, b = b, a
    via = min(d["vias"], key=lambda v: math.hypot(v["x"] - vxy[0], v["y"] - vxy[1]))
    cx, cy = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
    H = 1.5
    fig, ax = plt.subplots(figsize=(10, 10.6), dpi=120)
    ax.set_facecolor("#f4f4f0")
    inside = lambda x, y, e=0.3: abs(x - cx) <= H + e and abs(y - cy) <= H + e
    for (s, e, w) in d["tracks"]:
        if inside(*s, 1) or inside(*e, 1):
            ax.plot([s[0], e[0]], [s[1], e[1]], color="#9fc3e8", lw=w * 220, solid_capstyle="round", zorder=1)
    # every B.Cu pad nearby: mask opening (green dashed) + copper
    near = [p for p in d["pads"] if "B.Cu" in p["layers"] and inside(p["x"], p["y"], 0.6)]
    for p in near:
        if "B.Mask" in p["layers"]:
            add_pad(ax, p, grow=p["margin"], facecolor="#2ecc7130", edgecolor="#138a43",
                    lw=1.6, ls=(0, (4, 2)), zorder=2)
    for p in near:
        hot = p is a or p is b
        add_pad(ax, p, facecolor="#d4a017" if hot else "#c9c9c9",
                edgecolor="#5a3d00" if hot else "#777777", lw=1.4, zorder=3)
        if not hot:
            ax.text(p["x"], p["y"], f"{p['ref']}.{p['num']}", ha="center", va="center", fontsize=6.5,
                    color="black", zorder=7, clip_on=True)
    for v in d["vias"]:
        if inside(v["x"], v["y"], 0.5):
            me = v is via
            ax.add_patch(Circle((v["x"], v["y"]), v["size"] / 2, facecolor="#b0b8c0" if not me else "#7f8c8d",
                                edgecolor="black", lw=1.2 if me else 0.6, zorder=4))
            ax.add_patch(Circle((v["x"], v["y"]), v["drill"] / 2, facecolor="white", edgecolor="black",
                                lw=0.6, zorder=5))
    # gap dimension (pad edge to pad edge, along the axis the pads face each other on).
    # Work in (u = along the gap, v = across) and map back, so one code path draws both orientations.
    ma, mb = a["margin"], b["margin"]
    A, B = pad_box(a), pad_box(b)
    if vertical:
        P = lambda u, v: (v, u)           # u = Y, v = X
        a_lo, a_hi, b_lo, b_hi = A[1], A[3], B[1], B[3]
        v_lo, v_hi = min(A[0], B[0]), max(A[2], B[2])
    else:
        P = lambda u, v: (u, v)           # u = X, v = Y
        a_lo, a_hi, b_lo, b_hi = A[0], A[2], B[0], B[2]
        v_lo, v_hi = min(A[1], B[1]), max(A[3], B[3])
    gap = b_lo - a_hi
    vd = v_hi + 0.42
    for uu in (a_hi, b_lo):
        ax.plot(*zip(P(uu, v_hi + 0.02), P(uu, vd + 0.08)), color="#c0392b", lw=1.0, zorder=8)
    ax.annotate("", xy=P(a_hi, vd), xytext=P(b_lo, vd),
                arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1.6, shrinkA=0, shrinkB=0), zorder=8)
    tx, ty = P((a_hi + b_lo) / 2, vd + 0.1)
    ax.text(tx, ty, f"pad gap {gap:.3f} mm", ha="left" if vertical else "center",
            va="center" if vertical else "top",
            fontsize=12, fontweight="bold", color="#c0392b", zorder=9,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#c0392b"))
    # mask openings: web (or overlap) between the two openings
    web = gap - ma - mb
    vm = v_lo - max(ma, mb) - (0.12 if vertical else 0.30)
    for uu in (a_hi + ma, b_lo - mb):
        ax.plot(*zip(P(uu, v_lo - max(ma, mb) - 0.02), P(uu, vm - 0.06)), color="#138a43", lw=1.0, zorder=8)
    word = "mask openings\nOVERLAP by" if web < 0 else "mask web"
    tx, ty = P((a_hi + b_lo) / 2, vm - 0.08)
    ax.text(tx, ty, f"{word} {abs(web):.4f} mm\n= {gap:.3f} − 2 × {ma:.4f}\n(mask clearance)",
            ha="right" if vertical else "center", va="center" if vertical else "bottom",
            fontsize=10, color="#0b5d2c", fontweight="bold", zorder=9,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#138a43"))
    # the two pads' labels, outside the pads with a leader (the via covers their middle)
    for p, uc, sgn in ((a, (a_lo + a_hi) / 2, -1), (b, (b_lo + b_hi) / 2, 1)):
        ax.annotate(f"{p['ref']} pad {p['num']}\n{p['net']}", xy=(p["x"], p["y"]),
                    xytext=P(uc + sgn * 0.55, v_hi + 0.95), ha="center", va="center",
                    fontsize=11, fontweight="bold", zorder=9,
                    arrowprops=dict(arrowstyle="->", color="#5a3d00", lw=1.2),
                    bbox=dict(boxstyle="round,pad=0.25", fc="#fff4cc", ec="#5a3d00"))
    # via label, placed in the corner away from both dimension labels
    lx, ly = (cx + 0.35, cy - 1.3) if vertical else (cx + 0.15, cy - 1.3)
    if vertical:
        lx, ly = cx - 1.4, cy + 1.05
    ax.annotate(f"shared via ({via['x']:.3f}, {via['y']:.3f})\nØ{via['size']:.2f} / drill {via['drill']:.2f}, "
                f"net {via['net']}\n(tented: mask covers it)",
                xy=(via["x"], via["y"]), xytext=(lx, ly), fontsize=9, zorder=9,
                arrowprops=dict(arrowstyle="->", color="black", lw=1.0),
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="black"))
    ax.set_xlim(cx - H, cx + H)
    ax.set_ylim(cy + H, cy - H)
    ax.set_aspect("equal")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")
    ax.grid(color="black", alpha=0.08, lw=0.5)
    ax.set_title(f"Place {i}: {a['ref']} pad {a['num']} + {b['ref']} pad {b['num']}, net {net}, B.Cu (back side)\n"
                 + CONV + "\nGold: the two pads (B.Cu); green dashed: B.Mask openings (pad + "
                 f"{ma:.4f} mm pad_to_mask_clearance)\ngrey: other B.Cu pads; dark grey: the shared via; "
                 "light grey: other vias; light blue: B.Cu tracks; zone fills not drawn",
                 fontsize=9.5)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return gap, web, via


def main():
    d = load()
    print(f"board {BOARD}")
    print(f"pad_to_mask_clearance {d['mask_clr']}  solder_mask_min_width {d['mask_web']}  vias tented on back: {d['tented_back']}")
    overview(d, os.path.join(HERE, "overview.png"))
    for i, pl in enumerate(PLACES, 1):
        a, b = find_pad(d, pl[0], pl[1]), find_pad(d, pl[2], pl[3])
        for p in (a, b):
            assert p["net"] == pl[4], (p["ref"], p["net"])
            print(f"  {p['ref']} pad {p['num']} at ({p['x']:.4f}, {p['y']:.4f}) size {p['w']}x{p['h']} rot {p['rot']} "
                  f"{p['shape']} rr {p['rr']} mask margin {p['margin']} net {p['net']}")
        gap, web, via = closeup(d, i, pl, os.path.join(HERE, f"pair{i}.png"))
        gx, gy = gap_between(a, b)
        # via ring vs. each pad's copper: distance from via centre to the pad box (0 = centre inside the pad)
        def dist(p):
            x0, y0, x1, y1 = pad_box(p)
            return math.hypot(max(x0 - via["x"], 0, via["x"] - x1), max(y0 - via["y"], 0, via["y"] - y1))
        print(f"place {i}: gap x {gx:.4f} y {gy:.4f} (drawn {gap:.4f}); mask openings web {web:.4f}; "
              f"via ({via['x']}, {via['y']}) size {via['size']} drill {via['drill']} net {via['net']}; "
              f"via centre to pad copper {dist(a):.4f} / {dist(b):.4f} (via radius {via['size'] / 2})")


if __name__ == "__main__":
    main()
