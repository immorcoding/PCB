"""bga_plan dump: the one part of the BGA planners that needs pcbnew (through busroute's Board snapshot).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.planning.bga_dump <board dir> [board] [--out geo.json]

Writes geo.json: every pad (ball) of the two BGAs, every other pad, via, track, zone outline, rule area and
keep-out of the board, the stack heights and the rule values of the profile (with `extend`, the distance beyond a
rule area where busroute changes to the net class width: the fan-out's track ends without fan.toml `stub`, issue
153). Coordinates are local mm
(board-file mm - the origin of board.toml [board]). The planners and the checker read only this file.
Defaults: the board folder's own board, <board dir>/out/plan/geo.json.
Issue 76: also `parts`, per footprint its side, position, turn and courtyard and (at most PART_PADS pads) its pads in the
footprint's own frame: the fan-out's back-side capacitors (planning.fanout.data, caps.py).
"""
import json, os, sys

from Tools.KiCadDesignTools.core import config


def r4(v):
    return round(float(v), 4)


def default_out(cfg):
    return os.path.join(cfg.dir, "out", "plan", "geo.json")


def dump(board_path, out_path, origin):
    from Tools.KiCadDesignTools.routing.busroute.board import Board
    from Tools.KiCadDesignTools.routing.busroute.profile import Profile
    ORIGIN = tuple(origin)
    b = Board(board_path, ORIGIN)
    pr = Profile.from_project(board_path)
    pads = []
    for p in b.all_pads():
        pads.append({"ref": p.ref, "num": p.num, "net": p.net, "pos": [r4(p.pos[0]), r4(p.pos[1])],
                     "layers": sorted(p.layers) if p.layers else None, "smd": bool(p.smd), "hole": r4(p.hole),
                     "shape": p.shape, "r": r4(p.r), "box": [r4(v) for v in p.box],
                     "poly": [[r4(x), r4(y)] for x, y in p.poly] if p.poly else None})
    geo = {"board": os.path.abspath(board_path).replace("\\", "/"), "origin": list(ORIGIN),
           "fp": {r: {"pos": [r4(f["pos"][0]), r4(f["pos"][1])], "rot": f["rot"], "lib": f["lib"]} for r, f in b.fp.items()},
           "pads": pads,
           "vias": [[n, [r4(p[0]), r4(p[1])], r4(d), r4(h)] for n, p, d, h in b.vias],
           "tracks": [[n, l, [r4(a[0]), r4(a[1])], [r4(c[0]), r4(c[1])], r4(w)] for n, l, a, c, w, _arc in b.tracks],
           "zones": [{"net": z["net"], "name": z["name"], "layers": z["layers"], "poly": [[r4(x), r4(y)] for x, y in z["poly"]]} for z in b.zones],
           "areas": {n: {"rect": [r4(v) for v in a["rect"]], "layers": a["layers"]} for n, a in b.areas.items()},
           "keepouts": [{"name": k["name"], "layers": k["layers"], "tracks": bool(k["tracks"]), "vias": bool(k["vias"]),
                         "poly": [[r4(x), r4(y)] for x, y in k["poly"]]} for k in b.keepouts],
           "edges": [[[r4(a[0]), r4(a[1])], [r4(c[0]), r4(c[1])]] for a, c in b.edges],
           "stack": b.stack, "layers": b.layers,
           "rules": {k: getattr(pr, k) for k in sorted(vars(pr)) if isinstance(getattr(pr, k), (int, float, str, list, tuple, dict))
                     and k not in ("floor", "area_values", "rects", "origin", "pcb")},
           "classes": {}}
    # in-area values per rule area (issue 130); the one set w_area / clr_area / via_area only when the areas agree
    geo["rules"].update(pr.geo_rules())
    # where busroute changes to the net class width beyond a rule area: the fan-out's geometry step stands its track
    # ends that far out when fan.toml gives no `stub` (issue 153; a class attribute, so not among vars(pr) above)
    geo["rules"]["extend"] = pr.extend
    geo["rules"]["min_seg_k"] = pr.min_seg_k               # issue 228 round 4: the shortest segment, k x the width
    nets = sorted(n for n in b.nets if n)
    geo["classes"] = {n: pr.net_class(n) for n in nets}
    geo["width"] = {n: pr.width(n) for n in nets}
    geo["parts"] = parts(board_path, ORIGIN)              # issue 76
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    json.dump(geo, open(out_path, "w", encoding="utf-8"), indent=0, default=str)
    print("wrote %s: %d pads, %d vias, %d tracks, %d zones" % (out_path, len(pads), len(geo["vias"]), len(geo["tracks"]), len(geo["zones"])))


PART_PADS = 4         # issue 76: the pads of parts with at most this many go into `parts` (a capacitor has two)


def parts(board_path, origin):
    """Issue 76: per footprint {"lib", "side" (F / B), "pos" (local mm), "rot", "value" (issue 252), "courtyard": [[x, y]] in the footprint's
    own frame (top side, rotation 0; None without one), and for a part of at most PART_PADS pads "pads": [{"num",
    "net", "pos" (own frame), "size", "angle" (the pad's own turn in that frame), "shape", "rr" (corner radius)}]}.
    The board is read again and each footprint turned to the top side at rotation 0 in memory (nothing is saved):
    pcbnew gives the own frame no other way. planning.fanout.data.part_xy puts a point of that frame back on the
    board (docs/tools.md K154)."""
    import pcbnew
    from pcbnew import ToMM
    b = pcbnew.LoadBoard(os.path.abspath(board_path))
    out = {}
    for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        ref = f.GetReference()
        back = f.GetLayer() == pcbnew.B_Cu
        c0 = f.GetPosition()
        rec = {"lib": f.GetFPID().GetUniStringLibId(), "side": "B" if back else "F",
               "pos": [r4(ToMM(c0.x) - origin[0]), r4(ToMM(c0.y) - origin[1])], "rot": r4(f.GetOrientationDegrees()),
               "value": f.GetValue()}                        # issue 252: [caps] large reads a capacitor's value
        if back:
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetOrientationDegrees(0)
        c = f.GetPosition()
        f.BuildCourtyardCaches()
        cy = f.GetCourtyard(pcbnew.F_CrtYd)
        rec["courtyard"] = None
        if cy.OutlineCount():
            o = cy.Outline(0)
            rec["courtyard"] = [[r4(ToMM(o.CPoint(i).x - c.x)), r4(ToMM(o.CPoint(i).y - c.y))] for i in range(o.PointCount())]
        pads = list(f.Pads())
        if len(pads) <= PART_PADS:
            rec["pads"] = []
            for p in pads:
                lay = p.GetLayerSet().CuStack()
                l0 = lay[0] if len(lay) else pcbnew.F_Cu
                shape = {pcbnew.PAD_SHAPE_RECT: "rect", pcbnew.PAD_SHAPE_ROUNDRECT: "roundrect",
                         pcbnew.PAD_SHAPE_CIRCLE: "circle", pcbnew.PAD_SHAPE_OVAL: "oval"}.get(p.GetShape(l0), "other")
                rr = 0.0
                if shape == "roundrect":
                    rr = ToMM(p.GetRoundRectCornerRadius(l0))
                elif shape in ("circle", "oval"):
                    rr = min(ToMM(p.GetSizeX()), ToMM(p.GetSizeY())) / 2
                rec["pads"].append({"num": p.GetNumber(), "net": p.GetNetname(),
                                    "pos": [r4(ToMM(p.GetPosition().x - c.x)), r4(ToMM(p.GetPosition().y - c.y))],
                                    "size": [r4(ToMM(p.GetSizeX())), r4(ToMM(p.GetSizeY()))],
                                    "angle": r4(p.GetOrientationDegrees()), "shape": shape, "rr": r4(rr)})
        out[ref] = rec
    return out


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    cfg = config.load(argv[0])
    a = argv[1:]
    board = a[0] if a and not a[0].startswith("--") else cfg.pcb
    out = a[a.index("--out") + 1] if "--out" in a else default_out(cfg)
    dump(board, out, cfg.origin)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
