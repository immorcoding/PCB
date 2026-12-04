"""Draw copper.sketch as pictures, one per layer that has drawn regions (for review; not a check); without a copper
sketch, one placement picture.

    python -m Tools.KiCadDesignTools.views.sketch_view <board dir> <out dir>

Any Python >= 3.11 with matplotlib (no pcbnew). Shows the board outline, the package bodies with their rule areas and
the mounting holes (from place.toml: [outline], [rule_areas], [holes]; with a core block its core/place.toml too) and
every drawn region of the copper sketch ([copper] sketch) with its net name; `whole` regions are named in the title
only. A part placed beside another with gap_from = "balls" stands where the placement step puts it: its ball field
read from the footprint file the board file names (placement.ball_field, issue 141: only then is the board file
needed; an error, never the body, when a footprint or its pads cannot be found).

A board without a copper sketch yet (no [copper] sketch, or a sketch with no drawn region on any layer: the layout
stage before the copper sketch, issue 147) gets one picture place.png instead: the outline, the rule areas and holes
as above and every part of place.toml at its position (its body from [bodies] when it has one, else a dot; back-side
parts dashed), labelled with its reference. What is drawn is decided by pictures(cfg) before matplotlib is imported.
"""
import os, re, sys

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.placement import ball_field
from Tools.KiCadDesignTools.placement.place import Plan


def read_sketch(path):
    regions, cur = [], None
    for raw in open(path, encoding="utf-8"):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        w = line.split()
        if w[0] == "region":
            cur = {"name": w[1], "net": w[2], "layer": w[3], "whole": "whole" in w[4:], "pts": []}
            regions.append(cur)
        elif cur is not None and re.match(r"^-?[\d.]+,", w[0]):
            cur["pts"] += [tuple(float(v) for v in p.split(",")) for p in w]
    return regions


def sketch_plan(cfg):
    """place.toml resolved as the picture draws it (no block plan): parts beside another by their ball fields read
    from the footprint files (ball_field.file_field), as placement.place puts them."""
    return Plan(cfg, fan=False, field=ball_field.file_field(cfg))


def parts(plan):
    """Every placed part but the holes, as the placement picture draws it: [(ref, (x, y), rot, back side, body (w, h)
    at its rotation or None)], place.toml order."""
    out = []
    for ref, (x, y, rot, *side) in plan.place.items():
        if ref in plan.holes:
            continue
        body = plan.size(ref, rot) if ref in plan.bodies and rot % 90 == 0 else None
        out.append((ref, (x, y), rot, bool(side) and side[0] == "B", body))
    return out


def pictures(cfg):
    """(plan, regions, [picture]) without matplotlib: a picture is {"file", "layer", "title", "parts"}. With drawn
    regions in the copper sketch one picture per layer that has some (copper_<layer>.png, as before issue 147); else
    one placement picture place.png with every part (layer None)."""
    path = cfg.get("copper.sketch")
    if path is not None and not os.path.isfile(cfg.path(path)):
        raise config.ConfigError("%s: [copper] sketch = %r: no file %s" % (cfg.toml, path, cfg.path(path)))
    regions = read_sketch(cfg.path(path)) if path is not None else []
    plan = sketch_plan(cfg)
    layers = sorted({r["layer"] for r in regions if not r["whole"]})
    if layers:
        pics = []
        for layer in layers:
            whole = [r["net"] for r in regions if r["layer"] == layer and r["whole"]]
            pics.append({"file": "copper_%s.png" % layer, "layer": layer, "parts": None,
                         "title": "%s: drawn regions; the rest of the layer is %s" % (layer, ", ".join(whole) or "empty")})
        return plan, regions, pics
    why = "no [copper] sketch" if path is None else "no drawn region in %s" % path
    return plan, regions, [{"file": "place.png", "layer": None, "parts": parts(plan),
                            "title": "placement (%s): outline, parts (back side orange), rule areas" % why}]


def main(cfg, out):
    plan, regions, pics = pictures(cfg)             # everything the board's data decides, before matplotlib
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle
    os.makedirs(out, exist_ok=True)
    W, H = plan.width, plan.height
    hole_r = cfg.datafile("place.toml")["holes"]["r"] if plan.holes else None    # place.toml [holes] r: drawn radius
    bodies = [(a["label"], a["centre"], a["size"], a["margin"]) for a in plan.areas]
    in_area = {a["ref"] for a in plan.areas}
    colours = {}
    palette = plt.get_cmap("tab20")
    for pic in pics:
        layer = pic["layer"]
        fig, ax = plt.subplots(figsize=(12, 12 * H / W))
        ax.add_patch(Rectangle((0, 0), W, H, fill=False, lw=1.5))
        for name, (cx, cy), (bw, bh), m in bodies:
            ax.add_patch(Rectangle((cx - bw / 2, cy - bh / 2), bw, bh, fill=False, lw=1, ls="-", ec="0.3"))
            ax.add_patch(Rectangle((cx - bw / 2 - m, cy - bh / 2 - m), bw + 2 * m, bh + 2 * m, fill=False, lw=0.6, ls="--", ec="0.5"))
            ax.text(cx, cy, name, ha="center", va="center", fontsize=8, color="0.3")
        for hx, hy in (plan.place[ref][:2] for ref in plan.holes):
            ax.add_patch(plt.Circle((hx, hy), hole_r, fill=False, ec="0.3"))
        for ref, (x, y), rot, back, body in pic["parts"] or []:
            col = "tab:orange" if back else "tab:blue"
            if ref in in_area:                      # body and label drawn with its rule area: the reference below
                ax.text(x, y + 1.2, ref, ha="center", va="center", fontsize=7, color=col)
                continue
            if body:
                bw, bh = body
                ax.add_patch(Rectangle((x - bw / 2, y - bh / 2), bw, bh, fill=False, lw=0.8, ls="--" if back else "-", ec=col))
                ax.text(x, y, ref, ha="center", va="center", fontsize=6.5, color=col)
            else:                                   # a dot, the reference beside it
                ax.plot([x], [y], marker="o", ms=3, mfc="none" if back else col, mec=col)
                ax.text(x + 0.35, y, ref, ha="left", va="center", fontsize=6.5, color=col)
        for r in regions:
            if r["layer"] != layer or r["whole"]:
                continue
            col = colours.setdefault(r["net"], palette(len(colours) % 20))
            ax.add_patch(Polygon(r["pts"], closed=True, fc=col, ec="k", lw=0.6, alpha=0.55))
            xs, ys = [p[0] for p in r["pts"]], [p[1] for p in r["pts"]]
            small = (max(xs) - min(xs)) < 8
            if small:
                ax.text((min(xs) + max(xs)) / 2, min(ys) - 0.4, r["net"], ha="center", va="bottom", fontsize=6.5)
            else:                       # inside the first corner: the middle of an L-shaped block can lie outside it
                ax.text(xs[0] + 1.0, ys[0] + 1.6, r["net"], ha="left", va="center", fontsize=8)
        ax.set_title(pic["title"])
        ax.set_xlim(-2, W + 2); ax.set_ylim(H + 2, -2); ax.set_aspect("equal"); ax.grid(True, lw=0.3, alpha=0.5)
        ax.set_xticks(range(0, int(W) + 1, 5)); ax.set_yticks(range(0, int(H) + 1, 5))
        fig.savefig(os.path.join(out, pic["file"]), dpi=90, bbox_inches="tight")
        plt.close(fig)
        print(os.path.join(out, pic["file"]))


if __name__ == "__main__":
    try:
        main(config.load(sys.argv[1]), sys.argv[2])
    except config.ConfigError as e:
        sys.exit("sketch_view: %s" % e)
