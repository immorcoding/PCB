"""U1's 18 small supplies drawn alone (stage 4o review, issue 99).

Reads the board file as text (no KiCad, no solver: not a heavy job) and fan.toml's [[bga.U1.track]] entries (which
nets are the small supplies), and draws:

  u1_small_supplies.png      all copper layers overlaid
  u1_small_supplies_L1.png   L1 (F.Cu) alone, and the same for L3 (In2.Cu), L4 (In3.Cu), L6 (B.Cu)

The small supplies' balls, vias, tracks (to scale) and the pads of every part on those nets in colour, one colour per
net; everything else light grey and thin. Seen from the top, X right, Y down, as KiCad shows it; coordinates in mm
from U1's centre (board (126.475, 126.475) on this board).

    E:/Anaconda/Anaconda3/python u1_small_supplies.py
"""
import math, os, re, sys, tomllib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Patch
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PCB = os.path.join(BOARD_DIR, "rk3568_ddr3_core.kicad_pcb")
FAN = os.path.join(BOARD_DIR, "core", "fan.toml")

LMAP = {"F.Cu": "L1", "In1.Cu": "L2", "In2.Cu": "L3", "In3.Cu": "L4", "In4.Cu": "L5", "B.Cu": "L6"}
LAYERS = ["L1", "L3", "L4", "L6"]
VIEW = 11.6                 # mm from U1's centre: the ball field (+-9.1 via sites), the rule area (+-10.5), the track ends (+-11)
THIN = 0.2                  # a track narrower than this is marked
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
PITCH = 0.65


# ------------------------------------------------------------------------------------------------ reading the board
def sexp(text):
    tok = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
    stack = [[]]
    for m in tok.finditer(text):
        t = m.group(0)
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[1:-1] if t.startswith('"') else t)
    return stack[0][0]


def kids(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def kid(node, key):
    r = kids(node, key)
    return r[0] if r else None


def load_board(path):
    root = sexp(open(path, encoding="utf-8").read())
    fps = kids(root, "footprint")
    ref_of = lambda f: next(p[2] for p in kids(f, "property") if p[1] == "Reference")
    u1 = next(f for f in fps if ref_of(f) == "U1")
    cx, cy = float(kid(u1, "at")[1]), float(kid(u1, "at")[2])
    rel = lambda x, y: (float(x) - cx, float(y) - cy)
    segs = []
    for s in kids(root, "segment"):
        a, b = kid(s, "start"), kid(s, "end")
        segs.append({"a": rel(a[1], a[2]), "b": rel(b[1], b[2]), "w": float(kid(s, "width")[1]),
                     "layer": LMAP[kid(s, "layer")[1]], "net": kid(s, "net")[1]})
    vias = []
    for v in kids(root, "via"):
        a = kid(v, "at")
        vias.append({"p": rel(a[1], a[2]), "size": float(kid(v, "size")[1]), "drill": float(kid(v, "drill")[1]),
                     "net": kid(v, "net")[1]})
    pads = []
    for f in fps:
        ref = ref_of(f)
        fa = kid(f, "at")
        fx, fy = float(fa[1]), float(fa[2])
        rot = math.radians(float(fa[3]) if len(fa) > 3 else 0.0)
        for p in kids(f, "pad"):
            pa = kid(p, "at")
            px, py = float(pa[1]), float(pa[2])
            ang = float(pa[3]) if len(pa) > 3 else 0.0           # a pad's angle in the file is absolute
            # KiCad: a positive angle turns counter-clockwise on the screen (Y down)
            X = fx + px * math.cos(rot) + py * math.sin(rot)
            Y = fy - px * math.sin(rot) + py * math.cos(rot)
            lays = kid(p, "layers")[1:]
            cu = list(LMAP.values()) if "*.Cu" in lays else [LMAP[l] for l in lays if l in LMAP]
            net = kid(p, "net")
            sz = kid(p, "size")
            pads.append({"ref": ref, "num": p[1], "shape": p[3], "p": rel(X, Y), "size": (float(sz[1]), float(sz[2])),
                         "ang": ang, "net": net[1] if net else "", "layers": cu})
    return {"segs": segs, "vias": vias, "pads": pads, "centre": (cx, cy)}


def small_nets(fan_path, pads):
    """The nets of fan.toml's [[bga.U1.track]] entries (by net name, or by ball name through U1's pads)."""
    spec = tomllib.load(open(fan_path, "rb"))
    net_of_ball = {p["num"]: p["net"] for p in pads if p["ref"] == "U1"}
    nets = set()
    for t in spec["bga"]["U1"].get("track", []):
        nets |= set(t.get("nets", []))
        nets |= {net_of_ball[b] for b in t.get("balls", [])}
    return sorted(nets)


# ------------------------------------------------------------------------------------------------ drawing helpers
def seg_poly(a, b, w, n=10):
    """A track segment as a polygon with round ends (to scale)."""
    (x1, y1), (x2, y2) = a, b
    d = math.hypot(x2 - x1, y2 - y1)
    ang = math.atan2(y2 - y1, x2 - x1) if d > 1e-12 else 0.0
    r = w / 2.0
    pts = []
    for k in range(n + 1):                                  # the arc round b
        t = ang - math.pi / 2 + math.pi * k / n
        pts.append((x2 + r * math.cos(t), y2 + r * math.sin(t)))
    for k in range(n + 1):                                  # the arc round a
        t = ang + math.pi / 2 + math.pi * k / n
        pts.append((x1 + r * math.cos(t), y1 + r * math.sin(t)))
    return pts


def pad_poly(p):
    w, h = p["size"]
    a = math.radians(p["ang"])
    out = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        out.append((p["p"][0] + dx * math.cos(a) + dy * math.sin(a), p["p"][1] - dx * math.sin(a) + dy * math.cos(a)))
    return out


def chains(segs):
    """Segments of one net and layer joined end to end -> lists of segments."""
    left = list(segs)
    out = []
    key = lambda p: (round(p[0], 4), round(p[1], 4))
    while left:
        ch = [left.pop()]
        ends = {key(ch[0]["a"]), key(ch[0]["b"])}
        grew = True
        while grew:
            grew = False
            for s in list(left):
                if key(s["a"]) in ends or key(s["b"]) in ends:
                    ch.append(s)
                    ends |= {key(s["a"]), key(s["b"])}
                    left.remove(s)
                    grew = True
        out.append(ch)
    return out


STYLE = {   # layer -> how a small supply's track is filled
    "L1": dict(fill=True, hatch="....", alpha=0.55, ls="-"),
    "L3": dict(fill=True, hatch="////", alpha=0.45, ls="-"),
    "L4": dict(fill=True, hatch=None, alpha=0.85, ls="-"),
    "L6": dict(fill=False, hatch=None, alpha=1.0, ls="--"),
}
GREY = "#c4c4c4"


def inview(p, m=0.5):
    return abs(p[0]) <= VIEW + m and abs(p[1]) <= VIEW + m


def draw(B, nets, layers, path, title):
    cols = plt.get_cmap("tab20").colors
    palette = [c for i, c in enumerate(cols) if i not in (14, 15)]     # (no greys)
    palette += [(0.55, 0.35, 0.0), (0.0, 0.35, 0.35)]
    col = {n: palette[k % len(palette)] for k, n in enumerate(nets)}
    small = set(nets)
    fig, ax = plt.subplots(figsize=(17, 13.2))
    ax.set_facecolor("white")

    # ---- the rest in grey: tracks thin (not to scale), vias, U1's balls, other parts' pads
    for s in B["segs"]:
        if s["net"] in small or s["layer"] not in layers or not (inview(s["a"]) or inview(s["b"])):
            continue
        ax.plot([s["a"][0], s["b"][0]], [s["a"][1], s["b"][1]], color=GREY, lw=0.45, zorder=1, solid_capstyle="round")
    for v in B["vias"]:
        if v["net"] in small or not inview(v["p"]):
            continue
        ax.add_patch(Circle(v["p"], v["size"] / 2, fill=False, ec=GREY, lw=0.5, zorder=1))
    for p in B["pads"]:
        if p["net"] in small or not inview(p["p"]) or not (set(p["layers"]) & set(layers)):
            continue
        if p["ref"] == "U1":
            ax.add_patch(Circle(p["p"], p["size"][0] / 2, fill=False, ec=GREY, lw=0.5, zorder=1))
        else:
            ax.add_patch(Polygon(pad_poly(p), closed=True, fill=False, ec=GREY, lw=0.5, zorder=1))

    # ---- the small supplies
    thin_drawn = False
    for net in nets:
        c = col[net]
        segs = [s for s in B["segs"] if s["net"] == net and s["layer"] in layers and (inview(s["a"]) or inview(s["b"]))]
        for s in segs:
            st = STYLE.get(s["layer"], STYLE["L4"])
            ax.add_patch(Polygon(seg_poly(s["a"], s["b"], s["w"]), closed=True,
                                 fc=(c[0], c[1], c[2], st["alpha"]) if st["fill"] else "none",
                                 ec=c, lw=0.6, ls=st["ls"], hatch=st["hatch"], zorder=3))
            if s["w"] < THIN - 1e-9:                          # a thin stretch: a black dotted centre line on it
                ax.plot([s["a"][0], s["b"][0]], [s["a"][1], s["b"][1]], color="black", lw=0.7, ls=(0, (1.2, 1.2)), zorder=4)
                thin_drawn = True
        # a layer tag on each chain of the net (at its longest segment)
        for L in sorted({s["layer"] for s in segs}):
            for ch in chains([s for s in segs if s["layer"] == L]):
                tot = sum(math.dist(s["a"], s["b"]) for s in ch)
                if tot < 0.5 and L == "L1":
                    continue                                  # (dog-bones: the ball and the via tell their layer)
                s = max(ch, key=lambda s: math.dist(s["a"], s["b"]))
                mx, my = (s["a"][0] + s["b"][0]) / 2, (s["a"][1] + s["b"][1]) / 2
                if not inview((mx, my), 0):
                    continue
                ax.text(mx, my, L, fontsize=5.5, color="black", ha="center", va="center", zorder=6,
                        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=c, lw=0.6, alpha=0.9))
        for v in B["vias"]:
            if v["net"] == net and inview(v["p"]):
                ax.add_patch(Circle(v["p"], v["size"] / 2, fc=c, ec="black", lw=0.4, zorder=5))
                ax.add_patch(Circle(v["p"], v["drill"] / 2, fc="white", ec="none", zorder=5))
        for p in B["pads"]:
            if p["net"] != net or not inview(p["p"]) or not (set(p["layers"]) & set(layers)):
                continue
            if p["ref"] == "U1":
                ax.add_patch(Circle(p["p"], p["size"][0] / 2, fc=c, ec="black", lw=0.6, zorder=5))
                ax.text(p["p"][0], p["p"][1] - 0.22, p["num"], fontsize=5, ha="center", va="bottom", color="black", zorder=7)
            else:
                ax.add_patch(Polygon(pad_poly(p), closed=True, fc=(c[0], c[1], c[2], 0.35), ec=c, lw=0.8, zorder=4))
                # the part's other pad (ground) outlined in the net's colour, the reference beside it
                for q in B["pads"]:
                    if q["ref"] == p["ref"] and q["num"] != p["num"] and q["net"] not in small:
                        ax.add_patch(Polygon(pad_poly(q), closed=True, fill=False, ec=c, lw=0.6, ls=":", zorder=4))
                ax.text(p["p"][0], p["p"][1] + 0.2, p["ref"], fontsize=4.5, ha="center", va="top", color=c, zorder=7)

    # ---- frame: the ball field, the rule area, row letters and column numbers
    f = 14 * PITCH
    ax.add_patch(plt.Rectangle((-f, -f), 2 * f, 2 * f, fill=False, ec="#888888", lw=0.6, ls=":", zorder=0))
    ax.add_patch(plt.Rectangle((-10.5, -10.5), 21, 21, fill=False, ec="#888888", lw=0.6, ls="--", zorder=0))
    for k, r in enumerate(ROWS):
        y = (k - 13.5) * PITCH
        ax.text(-VIEW + 0.15, y, r, fontsize=6, ha="left", va="center", color="#666666")
        ax.text(VIEW - 0.15, y, r, fontsize=6, ha="right", va="center", color="#666666")
    for c_ in range(28):
        x = (c_ - 13.5) * PITCH
        ax.text(x, -VIEW + 0.15, str(c_ + 1), fontsize=6, ha="center", va="top", color="#666666")
        ax.text(x, VIEW - 0.15, str(c_ + 1), fontsize=6, ha="center", va="bottom", color="#666666")
    ax.set_xlim(-VIEW, VIEW)
    ax.set_ylim(VIEW, -VIEW)                                  # Y down, as KiCad
    ax.set_aspect("equal")
    ax.set_xticks([x * 1.0 for x in range(-11, 12)])
    ax.set_yticks([y * 1.0 for y in range(-11, 12)])
    ax.tick_params(labelsize=7)
    ax.grid(True, color="#eeeeee", lw=0.4, zorder=-1)
    ax.set_xlabel("x (mm from U1's centre; board x = 126.475 + x)", fontsize=8)
    ax.set_ylabel("y (mm from U1's centre, down; board y = 126.475 + y)", fontsize=8)
    ax.set_title(title, fontsize=10)

    # ---- legends: the nets (with their balls), the layers, the marks
    balls_of = {}
    for p in B["pads"]:
        if p["ref"] == "U1" and p["net"] in small:
            balls_of.setdefault(p["net"], []).append(p["num"])
    key = lambda n: (re.sub(r"\d+", "", n), int(re.sub(r"\D", "", n) or 0))
    h1 = [Patch(fc=col[n], ec="black", lw=0.4, label="%s  (%s)" % (n, " ".join(sorted(balls_of.get(n, []), key=key)))) for n in nets]
    leg1 = ax.legend(handles=h1, loc="upper left", bbox_to_anchor=(1.005, 1.0), fontsize=7, title="small supply (U1 balls)",
                     title_fontsize=8, frameon=True)
    ax.add_artist(leg1)
    h2 = []
    for L in layers:
        st = STYLE.get(L)
        if st is None:
            continue
        h2.append(Patch(fc=(0.3, 0.3, 0.3, st["alpha"]) if st["fill"] else "none", ec="#333333", hatch=st["hatch"], ls=st["ls"],
                        label={"L1": "L1 F.Cu (dog-bones)", "L3": "L3 In2.Cu (power)", "L4": "L4 In3.Cu", "L6": "L6 B.Cu (caps' stubs)"}[L]))
    h2 += [Line2D([0], [0], color="black", lw=0.8, ls=(0, (1.2, 1.2)), label="track narrower than %.2f mm (centre line)" % THIN),
           Line2D([0], [0], marker="o", color="none", mfc="#999999", mec="black", label="U1 ball (L1) / via of a small supply"),
           Patch(fc="#dddddd", ec="#888888", label="cap pad on the supply (filled), its GND pad (dotted)"),
           Line2D([0], [0], color=GREY, lw=1.0, label="other nets: tracks (not to scale), vias, pads")]
    ax.legend(handles=h2, loc="lower left", bbox_to_anchor=(1.005, 0.0), fontsize=7, title="layers and marks", title_fontsize=8)
    fig.subplots_adjust(left=0.05, right=0.74, top=0.965, bottom=0.04)
    fig.savefig(path, dpi=170, bbox_inches="tight", pad_inches=0.15, metadata={"Software": None})
    plt.close(fig)
    return thin_drawn


def thin_table(B, nets):
    """Per net and layer, the mm of track narrower than THIN inside the view (printed)."""
    out = []
    for net in nets:
        for L in LAYERS:
            mm = sum(math.dist(s["a"], s["b"]) for s in B["segs"] if s["net"] == net and s["layer"] == L
                     and s["w"] < THIN - 1e-9 and (inview(s["a"], 0) or inview(s["b"], 0)))
            if mm > 1e-6:
                out.append((net, L, round(mm, 3)))
    return out


def main():
    B = load_board(PCB)
    nets = small_nets(FAN, B["pads"])
    print("U1 centre (board mm): %.3f, %.3f; small supplies: %d" % (B["centre"][0], B["centre"][1], len(nets)))
    head = "U1 small supplies (%d nets of fan.toml [[bga.U1.track]]), %s — seen from the top, X right, Y down (as KiCad)"
    draw(B, nets, LAYERS, os.path.join(HERE, "u1_small_supplies.png"), head % (len(nets), "L1 + L3 + L4 + L6 overlaid"))
    for L in LAYERS:
        draw(B, nets, [L], os.path.join(HERE, "u1_small_supplies_%s.png" % L), head % (len(nets), "%s only" % L))
    print("tracks narrower than %.2f mm inside the view (net, layer, mm):" % THIN)
    for row in thin_table(B, nets):
        print("  %-16s %s %7.3f" % row)


if __name__ == "__main__":
    main()
