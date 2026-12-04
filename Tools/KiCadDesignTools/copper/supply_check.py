"""Core-area supply check (spec #64 D, issue 78): for each supply ball of the checked parts, how many independent ways
its copper has to the board edge and how wide they are at the narrowest place: through the plane layer, the back-side
pours, the top-layer ties, any copper of its net on any layer, joined by vias. Reads the board as filled.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.copper.supply_check <board dir> [board] [--json F] [--txt F]
                                                                     [--grid G] [--wide W] [--dump F]

<board>: the board file (default the board folder's own), read as saved: its zone fills are KiCad's, so run it on a
board refilled by kicad-cli (`pcb drc --refill-zones --save-board`; the route step of the build does, and runs this
check after it when board.toml has [supply_check]). A board without fills reads its zones as empty.

Data (board.toml):
  [supply_check] refs    the parts whose supply balls are checked (["U1", "U2", "U3"])
  [supply_check] nets    the nets checked: names or fnmatch patterns (the rails that should reach the edge; small
                         rails that end in a pour inside the board are left out, they reach no edge)
  [layers] roles, [board] origin; the copper-to-edge clearance from the board's design settings (its project file).
A ball = a pad of one of the refs on one of the nets. A pattern that matches no ball's net, a ref not on the board,
a missing key: exit 2, nothing measured.

What is measured (copper.supply_flow, a worker in a Python with numpy and scipy, `PCB_SOLVER_PY` or `python` on
PATH, started through core.heavy.run): the net's copper on every layer as KiCad has it (zone fills, tracks, arcs,
pads, via pads), on a grid of --grid mm (default 0.0125); vias join the layers they have copper on. From the ball's
pad to the board edge (the copper within the copper-to-edge clearance + the widest minimum width of the net's zones,
whose fill ends are rounded by that much, + two cells of the outline), the maximum flow
on that raster = the narrowest cross-section, all layers and all parallel ways together; the minimum cut next to the
ball, in pieces: per layer each run of copper the cut goes through, and each via it goes through (counted as wide as
its hole's circumference). Reported per ball:
  路 (paths)       the number of pieces: the independent ways out at the narrowest place (0: no copper way to the
                   edge at all; the ball's copper is cut off)
  合计 (width)     the cut's total width, mm
  最窄 (narrowest) the narrowest piece, mm; each piece with its layer and place (local mm)
Two conventions are ours (issue 78, accepted 2026-12-04), not KiCad's or a vendor's: a ball's ways out are the pieces
of the minimum cut from its pad to the edge (so its dog-bone is usually the cut), and a via counts as a track as wide
as its hole's circumference (pi x hole).
Per net, before the balls, the same figures for the rail's balls together (decision #52, "每路的球有几条独立的路接到
板边"): one flow from all its checked balls' pads at once (整路), and one where each ball's own vias (those its
dog-bone reaches from the pad, before another ball's pad) and the dog-bones cannot be cut (狗骨不算切口): its cut lies in
the plane and pour copper, so a neck of L3 between via rows shows with its layer, place and width. Balls without an own
via are named there.
Copper at least --wide mm across (default 2.0) that reaches the edge is taken as the edge: a cut narrower than that
is exact (to one grid cell per piece), a wider one is reported ">= wide" (the flow then stays in the narrow copper:
ball fields, necks, rims; the whole plane would be too large a raster).
The failure lines are not decided (issue 78): everything is listed, the exit code is 0 whatever the numbers; per
net the balls with no way out are named first. Exit 2: data the check cannot use (above), 3: the worker failed.
The --json file holds every ball and piece; --dump writes the copper the worker was given (for a look by hand).
"""
import argparse, fnmatch, json, math, os, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import config, heavy, paths

WORKER = "Tools.KiCadDesignTools.copper.supply_flow"
GRID = 0.0125            # mm: the raster (the tool's accuracy, not a board value)
WIDE = 2.0               # mm: copper this wide that reaches the edge counts as the edge (the report's ceiling)
MAXERR = 0.001           # mm: arcs and round pads as polygons


class SupplyError(Exception):
    pass


def solver_python():
    """A Python with numpy and scipy for the worker (as planning.fanout.assign)."""
    env = os.environ.get("PCB_SOLVER_PY")
    if env:
        return env
    try:
        import scipy.sparse.csgraph  # noqa: F401
        return sys.executable
    except Exception:
        pass
    import shutil
    for name in ("python", "python3"):
        p = shutil.which(name)
        if p and os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(sys.executable)):
            return p
    raise SupplyError("no Python with scipy for the worker (set PCB_SOLVER_PY)")


# ---------------------------------------------------------------------------------------------------- the board
def dump(cfg, board_path, grid, wide):
    """The checked nets' copper in local mm (the worker's input):
    {"grid", "wide", "edge_band", "edge_clearance", "zone_min_width", "outline": [ring], "refs", "patterns",
     "nets": {net: {"polys": [{"layer", "rings"}], "segs": [{"layer", "a", "b", "w"}], "discs": [{"layer", "c", "r"}],
                    "vias": [{"pos", "drill", "span": [L], "r": {L: pad radius where it has a pad}}],
                    "balls": [{"ref", "name", "layer", "pos", "poly"}]}}}"""
    import pcbnew
    refs = cfg.get("supply_check.refs")
    pats = cfg.get("supply_check.nets")
    for k, v in (("refs", refs), ("nets", pats)):
        if not v or not isinstance(v, list):
            raise SupplyError("%s: supply_check.%s is missing (a list: %s)" % (
                cfg.toml, k, "the parts whose supply balls are checked" if k == "refs" else "the nets checked, names or patterns"))
    ox, oy = cfg.origin
    mm = pcbnew.ToMM
    P = lambda v: [round(mm(v.x) - ox, 6), round(mm(v.y) - oy, 6)]
    b = pcbnew.LoadBoard(board_path)
    byid = {l.id: l.L for l in cfg.layers}
    idof = {l.L: l.id for l in cfg.layers}
    maxerr = pcbnew.FromMM(MAXERR)

    def rings(ps):
        ps = pcbnew.SHAPE_POLY_SET(ps)
        ps.Simplify()
        out = []
        for i in range(ps.OutlineCount()):
            for ch in [ps.Outline(i)] + [ps.Hole(i, h) for h in range(ps.HoleCount(i))]:
                out.append([P(ch.CPoint(k)) for k in range(ch.PointCount())])
        return out

    def shape(item, lid):
        ps = pcbnew.SHAPE_POLY_SET()
        item.TransformShapeToPolygon(ps, lid, 0, maxerr, pcbnew.ERROR_INSIDE)
        return rings(ps)

    balls, missing = [], []
    for ref in refs:
        fp = b.FindFootprintByReference(ref)
        if fp is None:
            missing.append(ref)
            continue
        for p in fp.Pads():
            n = p.GetNetname()
            if not n or not any(fnmatch.fnmatchcase(n, q) for q in pats):
                continue
            lids = [lid for lid in byid if p.IsOnLayer(lid)]
            if not lids:
                continue
            poly = shape(p, lids[0])
            balls.append({"ref": ref, "name": p.GetNumber(), "net": n, "layer": byid[lids[0]], "pos": P(p.GetPosition()),
                          "poly": poly[0] if poly else [], "pad": p})
    if missing:
        raise SupplyError("supply_check.refs: %s not on the board %s" % (", ".join(missing), os.path.basename(board_path)))
    nets = sorted({x["net"] for x in balls})
    idle = [q for q in pats if not any(fnmatch.fnmatchcase(n, q) for n in nets)]
    if idle:
        raise SupplyError("supply_check.nets: %s match no ball of %s" % (", ".join(idle), ", ".join(refs)))
    N = {n: {"polys": [], "segs": [], "discs": [], "vias": [], "balls": []} for n in nets}
    ball_pads = {id(x["pad"]) for x in balls}
    for x in balls:
        N[x["net"]]["balls"].append({k: x[k] for k in ("ref", "name", "layer", "pos", "poly")})
    minw = 0.0                                                   # the widest minimum width of their zones
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() not in N:
            continue
        minw = max(minw, mm(z.GetMinThickness()))
        for lid in byid:
            if z.IsOnLayer(lid):
                R = rings(z.GetFilledPolysList(lid))
                if R:
                    N[z.GetNetname()]["polys"].append({"layer": byid[lid], "rings": R})
    for t in b.GetTracks():
        n = t.GetNetname()
        if n not in N:
            continue
        cls = t.GetClass()
        if cls == "PCB_VIA":
            v = pcbnew.Cast_to_PCB_VIA(t) if hasattr(pcbnew, "Cast_to_PCB_VIA") else t
            top, bot = v.TopLayer(), v.BottomLayer()
            order = [l.id for l in cfg.layers]
            lo, hi = sorted((order.index(top), order.index(bot)))
            span = [byid[order[k]] for k in range(lo, hi + 1)]
            r = {}
            for L in span:
                lid = idof[L]
                if v.FlashLayer(lid):
                    r[L] = round(mm(v.GetWidth(lid)) / 2, 6)
                    N[n]["discs"].append({"layer": L, "c": P(v.GetPosition()), "r": r[L]})
            N[n]["vias"].append({"pos": P(v.GetPosition()), "drill": round(mm(v.GetDrillValue()), 6), "span": span, "r": r})
        elif cls == "PCB_ARC":
            lid = t.GetLayer()
            if lid in byid:
                for ring in shape(t, lid):
                    N[n]["polys"].append({"layer": byid[lid], "rings": [ring]})
        else:
            lid = t.GetLayer()
            if lid in byid:
                N[n]["segs"].append({"layer": byid[lid], "a": P(t.GetStart()), "b": P(t.GetEnd()), "w": round(mm(t.GetWidth()), 6)})
    for fp in b.GetFootprints():
        for p in fp.Pads():
            n = p.GetNetname()
            if n not in N or id(p) in ball_pads:
                continue
            on = [lid for lid in byid if p.IsOnLayer(lid) and p.FlashLayer(lid)]
            for lid in on:
                R = shape(p, lid)
                if R:
                    N[n]["polys"].append({"layer": byid[lid], "rings": R})
            if p.HasHole() and len(on) > 1:                    # a plated hole joins its layers as a via does
                N[n]["vias"].append({"pos": P(p.GetPosition()), "drill": round(mm(min(p.GetDrillSize().x, p.GetDrillSize().y)), 6),
                                     "span": [byid[l] for l in on], "r": {byid[l]: 0.0 for l in on}})
    for n in N.values():
        own_vias(n)
    ol = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(ol, True)
    outline = [[P(ol.Outline(i).CPoint(k)) for k in range(ol.Outline(i).PointCount())] for i in range(ol.OutlineCount())]
    if not outline:
        raise SupplyError("%s: no board outline (Edge.Cuts)" % os.path.basename(board_path))
    edge = round(mm(b.GetDesignSettings().m_CopperEdgeClearance), 6)
    return {"board": board_path.replace("\\", "/"), "grid": grid, "wide": wide, "edge_clearance": edge,
            "zone_min_width": round(minw, 6), "edge_band": round(edge + minw + 2 * grid, 6), "outline": outline,
            "refs": list(refs), "patterns": list(pats), "nets": N}


def _in_poly(p, poly, eps=1e-4):
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
        if math.hypot(x - x1 - t * dx, y - y1 - t * dy) <= eps:
            return True
    return hit


def own_vias(n, touch=1e-3):
    """Each ball's own vias (ball["own"]: indices into n["vias"]): a via in its pad, or one its tracks reach from the
    pad on the pad's layer, track to track end to end, before they reach another ball's pad (a tie ends there)."""
    for b in n["balls"]:
        others = [o["poly"] for o in n["balls"] if o is not b and o["layer"] == b["layer"]]

        def via_at(p):
            return [k for k, v in enumerate(n["vias"]) if b["layer"] in v["span"]
                    and math.hypot(p[0] - v["pos"][0], p[1] - v["pos"][1]) <= max(v["r"].get(b["layer"], 0.0), v["drill"] / 2) + touch]
        own = set(k for k, v in enumerate(n["vias"]) if b["layer"] in v["span"] and _in_poly(v["pos"], b["poly"]))
        segs = [s for s in n["segs"] if s["layer"] == b["layer"]]
        todo = [(s, e) for s in segs for e in (0, 1) if _in_poly((s["a"], s["b"])[e], b["poly"])]
        seen = set()
        while todo:
            s, e = todo.pop()
            if id(s) in seen:
                continue
            seen.add(id(s))
            far = (s["a"], s["b"])[1 - e]
            hit = via_at(far)
            if hit:
                own.update(hit)
                continue
            if any(_in_poly(far, o) for o in others):
                continue
            for t in segs:
                if id(t) in seen:
                    continue
                for k in (0, 1):
                    q = (t["a"], t["b"])[k]
                    if math.hypot(q[0] - far[0], q[1] - far[1]) <= touch:
                        todo.append((t, k))
        b["own"] = sorted(own)


# ---------------------------------------------------------------------------------------------------- the flows
def measure(D):
    """The worker on the dump -> its result."""
    fd, src = tempfile.mkstemp(suffix=".json", prefix="supply_dump_")
    os.close(fd)
    dst = src[:-5] + "_out.json"
    try:
        with open(src, "w", encoding="utf-8") as f:
            json.dump(D, f)
        r = heavy.run([solver_python(), "-m", WORKER, src, dst], cwd=paths.REPO, outputs=[dst], timeout=3600)
        if r.returncode != 0 or r.missing:
            raise RuntimeError("the flow worker failed (exit %s%s):\n%s" % (
                r.returncode, ", timed out" if r.timed_out else "", heavy.decode((r.stdout or b"") + (r.stderr or b""))[-3000:]))
        return json.load(open(dst, encoding="utf-8"))
    finally:
        for p in (src, dst):
            if os.path.exists(p):
                os.remove(p)


def summary(balls, wide):
    fed = [x for x in balls if x["at_edge"] or x["paths"]]
    inner = [x for x in balls if not x["at_edge"] and x["paths"]]
    return {"balls": len(balls), "fed": len(fed), "unfed": [x["ref"] + "." + x["ball"] for x in balls if not x["at_edge"] and not x["paths"]],
            "at_edge": sum(1 for x in balls if x["at_edge"]),
            "min_paths": min((x["paths"] for x in inner), default=None),
            "min_narrowest": min((x["narrowest"] for x in inner), default=None),
            "min_width": min((x["width"] for x in inner), default=None),
            "one_path": sum(1 for x in inner if x["paths"] == 1)}


def run(board_dir, board_path=None, grid=GRID, wide=WIDE, dump_to=None):
    cfg = config.load(board_dir)
    board_path = board_path or cfg.pcb
    if not os.path.isfile(board_path):
        raise SupplyError("no board file %s" % board_path)
    D = dump(cfg, board_path, grid, wide)
    if dump_to:
        with open(dump_to, "w", encoding="utf-8", newline="\n") as f:
            json.dump(D, f)
    W = measure(D)
    res = {"tool": "copper.supply_check", "board": D["board"], "refs": D["refs"], "patterns": D["patterns"], "grid": grid,
           "wide": wide, "edge_clearance": D["edge_clearance"], "zone_min_width": D["zone_min_width"],
           "edge_band": D["edge_band"], "nets": {}}
    for n, R in W["nets"].items():
        res["nets"][n] = dict(summary(R["balls"], wide), vias=R["vias"], cells=R["cells"], edge_cells=R["edge_cells"],
                              rail=R["rail"], plane=R["plane"], ball=R["balls"])
    res["unfed"] = sum(len(x["unfed"]) for x in res["nets"].values())
    return res


# ---------------------------------------------------------------------------------------------------- report
def _w(x, wide, capped=False):
    return ("≥ %g" % wide) if capped else "%.3f" % x


def _flow(x, wide):
    """One flow's line: its cut in pieces."""
    if x["at_edge"]:
        return "焊盘就在板边"
    if not x["paths"]:
        return "没有路到板边"
    return "路 %d，合计 %s，最窄 %.3f：%s" % (x["paths"], _w(x["width"], wide, x["capped"]), x["narrowest"],
                                       "；".join("%s %.3f（%.3f, %.3f）" % (p["layer"], p["width"], p["at"][0], p["at"][1])
                                                for p in x["pieces"]))


def report(res):
    o = []
    w = o.append
    wide = res["wide"]
    w("核心区供电检查（copper.supply_check，读填充后的板子）：%s" % os.path.basename(res["board"]))
    w("器件 %s；网络 %s；栅格 %g mm，宽于 %g mm 且接到板边的铜算作板边；板边带 %g mm（铜到板边 %g + 铺铜最小宽度 %g + 两格）" % (
        " ".join(res["refs"]), " ".join(res["nets"]), res["grid"], wide, res["edge_band"], res["edge_clearance"],
        res["zone_min_width"]))
    w("每个网络先两行整路（全部球一起；再把狗骨和本球过孔当作不可切），然后每个球一行：到板边最窄处的切口，“路”= 切口分成几段"
      "（每层一段铜，或一个过孔，按孔周长算宽），合计和最窄的宽度（mm），每段的层和位置。")
    w("失败线未定（issue 78）：下面全部只列出。")
    for n, S in res["nets"].items():
        w("")
        w("== %s：%d 个球，接到板边 %d，没接上 %d%s；只有一条路的 %d；路最少 %s，最窄 %s mm，合计最少 %s mm" % (
            n, S["balls"], S["fed"], len(S["unfed"]), "（%s）" % " ".join(S["unfed"]) if S["unfed"] else "", S["one_path"],
            S["min_paths"] if S["min_paths"] is not None else "-",
            "%.3f" % S["min_narrowest"] if S["min_narrowest"] is not None else "-",
            "%.3f" % S["min_width"] if S["min_width"] is not None else "-"))
        for key, label in (("rail", "整路（全部球的焊盘一起）"), ("plane", "整路，狗骨和本球过孔不算切口（只量平面和铺铜）")):
            x = S[key]
            note = ""
            if key == "plane":
                note = "；本球过孔 %d 个%s" % (x["own_vias"], "，没有本球过孔的球：" + " ".join(x["no_own_via"]) if x["no_own_via"] else "")
            w("  " + label + "：" + _flow(x, wide) + note)
        for x in sorted(S["ball"], key=lambda x: (x["paths"] is not None and x["paths"] != 0, x["paths"] or 0,
                                                  x["width"] or 0, x["ref"], x["ball"])):
            w("  %s %s（%.3f, %.3f）：%s" % (x["ref"], x["ball"], x["pos"][0], x["pos"][1], _flow(x, wide)))
    w("")
    w("合计：%d 个球没有路到板边" % res["unfed"] if res["unfed"] else "合计：每个球都有路到板边")
    return "\n".join(o) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board_dir")
    ap.add_argument("board", nargs="?")
    ap.add_argument("--json")
    ap.add_argument("--txt")
    ap.add_argument("--grid", type=float, default=GRID)
    ap.add_argument("--wide", type=float, default=WIDE)
    ap.add_argument("--dump")
    a = ap.parse_args(argv)
    try:
        res = run(a.board_dir, a.board, a.grid, a.wide, a.dump)
    except (SupplyError, config.ConfigError) as e:
        print("supply check: %s" % e)
        return 2
    except RuntimeError as e:
        print("supply check: %s" % e)
        return 3
    text = report(res)
    print(text, end="")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    if a.txt:
        with open(a.txt, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
