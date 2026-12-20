"""Issue 161 in the geometry step (part of tests/fanout_geom/check.py, which runs it): the mesh pass, the track-to-track
preference and the width preference of a supply that leaves as a track, each on a small array with an assignment
written by hand (no solver, no board). Pitch 0.65, pads 0.30, the rule area BGA_MCU's values (track 0.09 .. 0.1016,
clearance 0.09, via 0.30 / 0.15, hole to copper 0.2; shortest segment 0.1); ball (c, r) is "<row letter><c + 1>", a
via site (i, j) the cell corner between columns i - 1, i and rows j - 1, j.

1. MESH (3 x 4): a ring of eight GND balls round the signal SX (C2), which leaves on L1 north from its north-west
   site (1, 2) through (1, 1) and between A1 and A2. GND under a [[plane]] entry with mesh = true; each GND ball's via
   by hand: B1 (0, 1), B2 (2, 1), B3 (3, 1), C1 (0, 3), C3 (3, 2), D1 (0, 4), D2 (1, 4), D3 (3, 4). The orthogonal
   ties of the ring: seven, B1-B2 left out (SX's track crosses its strip). The diagonal ones through an empty site:
   B2-C3 through (2, 2), C1-D2 through (1, 3), C3-D2 through (2, 3); B2-C1 through (1, 2) is left out (SX's track
   starts there), every other diagonal has a via or a signal ball on its way. One piece of eight balls. (A full
   3 x 3 of one net that a track crosses cannot stay one piece on one layer: the track cuts it; so the signal ball
   stands in the middle and its track leaves through the ring.)
2. SPACE (3 x 3, rows A: S1 . S3, B: S4 . S6, C: S7 S8 S9; B1 west, B3 east straight from their pads): S7 north from its site (1, 2), S8 from its site (2, 2) north
   and west through (2, 1), (1, 1); both leave between A1 and the empty A2: two tracks in a strip with a pad at one
   end. Room: 0.65 - 0.285 (pad 0.15 + 0.09 + half a track) - 0.09 (the open end) = 0.275 for the span between the
   two centres: [geometry] space 0.1016 fits (0.1916 apart), 0.2 does not (0.29): back to 0.18. Their track ends stand
   that far apart; without the key the product is the one before issue 161 (0.18, no "spacing").
3. WIDTH (5 x 3, rows A: S1 . . . S5, B: . . VT . ., C: S11 .. S15): VT (B3) a supply that leaves as a track on L4
   ([[track]] width 0.2) from its via at site (3, 1) west along the lattice row through (2, 1), (1, 1), then north
   through (1, 0). Alone on L4 it is 0.2 all the way; with S12 (C2) down a via at site (1, 2) and north beside it
   from (1, 1) (two tracks 0.18 apart in the strips after (1, 1)) it is 0.09 where S12 runs beside it, and since issue
   177 (one width change at most, narrow inside) 0.09 on the way west before too: 0.09 all the way (before, 0.2 on
   the way west). No finding either way.
"""
import collections, contextlib, json, os

from Tools.KiCadDesignTools.planning.fanout import data, geometry, product

P = 0.65
BOARD = """[board]
name = "prefs"
[layers]
roles = ["signal", "ground", "signal", "signal", "power", "signal"]
[power]
ground = "GND"
nets = ["VA"]
"""
FAN = 'geo = "geo.json"\n%s[bga.U1]\nbone = 0.254\ntie = 0.254\nstub = 0.3\n%s'
MESH = ["S1 S2 S3", "GND GND GND", "GND SX GND", "GND GND GND"]
SPACE = ["S1 . S3", "S4 . S6", "S7 S8 S9"]
PAIR = ["S1 . S3", "S4 . S6", "CK_P CK_N S9"]
WIDTH = ["S1 . . . S5", ". . VT . .", "S11 S12 S13 S14 S15"]


def folder(root, name, rows, top="", bga="", balls=None, board=BOARD, pairs=(), P=P, pad=0.30, w_max=0.1016, min_seg_k=1.0):
    d = os.path.join(root, name)
    os.makedirs(d)
    cells = [r.split() for r in rows]
    ncol, nrow = len(cells[0]), len(cells)
    # "~": a ball without a net (KiCad's name for an unconnected pin; a plan-only ball under unconnected = "low", issue 173)
    pads = [{"ref": "U1", "num": "%s%d" % ("ABCDEFGHJK"[r], c + 1), "layers": ["L1"], "r": round(pad / 2, 4),
             "net": "unconnected-(U1-x-Pad%s%d)" % ("ABCDEFGHJK"[r], c + 1) if net == "~" else net,
             "pos": [round(20 + (c - (ncol - 1) / 2) * P, 4), round(20 + (r - (nrow - 1) / 2) * P, 4)]}
            for r, row in enumerate(cells) for c, net in enumerate(row) if net != "."]
    hx, hy = ((ncol - 1) / 2 + 2) * P, ((nrow - 1) / 2 + 2) * P
    geo = {"pads": pads, "rules": {"area_values": {"BGA_MCU": {"w": 0.09, "w_max": w_max, "clr": 0.09, "via": [0.30, 0.15]}},
                                   "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1,
                                   # issue 266: the cases here were worked out at min_seg_k 1.0 (issue 228's); written
                                   # so that the profile's default (0.7 since issue 266) does not move them; None: the default
                                   **({"min_seg_k": min_seg_k} if min_seg_k is not None else {})},
           "areas": {"BGA_MCU": {"rect": [round(20 - hx, 4), round(20 - hy, 4), round(20 + hx, 4), round(20 + hy, 4)]}}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(board)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(FAN % (top, bga))
    B = {p["num"]: {"via": None, "layer": None, "nodes": None, "exit": None} for p in pads}
    for n, d_ in (balls or {}).items():
        B[n].update(d_)
    json.dump({"tool": "planning.fanout.assign", "version": product.VERSION,
               "bga": {"U1": {"balls": B, "no_via": [], "crossings": [], "pairs": list(pairs)}}}, open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    return d


def lead(layer, nodes, side, site=None):
    return {"layer": layer, "nodes": nodes, "exit": {"side": side}, "via": {"site": site} if site else None}


def run(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 161 %s: %r, by hand %r" % (what, got, want))

    # 1. the mesh pass
    balls = {"A1": lead("L1", [[0, 0]], "N"), "A2": lead("L1", [[1, 0]], "N"), "A3": lead("L1", [[2, 0]], "N"),
             "C2": lead("L1", [[1, 2], [1, 1], [1, 0]], "N")}
    for n, s in (("B1", (0, 1)), ("B2", (2, 1)), ("B3", (3, 1)), ("C1", (0, 3)), ("C3", (3, 2)), ("D1", (0, 4)), ("D2", (1, 4)), ("D3", (3, 4))):
        balls[n] = {"via": {"site": list(s)}}
    d = folder(root, "mesh", MESH, bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\n', balls=balls)
    code, prod, _ = geometry.run(d, quiet=True)
    G = prod["bga"]["U1"]
    ties = sorted(t["ball"] for t in G["tracks"] if t["role"] == "tie")
    need("mesh", (code, G["problems"], ties, [x["balls"] for x in G["ties"]["skipped"]], G["mesh"]),
         (0, [], sorted(["B2-B3", "B3-C3", "C3-D3", "D2-D3", "D1-D2", "C1-D1", "B1-C1", "B2-C3", "C1-D2", "C3-D2"]), [["B1", "B2"]],
          {"GND": {"balls": 8, "pieces": 1, "largest": 8, "diagonals": 3, "ties": 10, "to_via": 0, "apart": {}}}))
    said.append("mesh: %d ties (%d diagonal), %d piece of %d" % (G["mesh"]["GND"]["ties"], G["mesh"]["GND"]["diagonals"],
                                                                G["mesh"]["GND"]["pieces"], G["mesh"]["GND"]["largest"]))
    # issue 164: with per_via 4 a ball also joins a via of its net at one of its own corners: B3 the vias of B2 (2, 1)
    # and of C3 (3, 2), D1 those of C1 (0, 3) and of D2 (1, 4) (each an orthogonal neighbour's, so the via's two
    # dog-bones meet at 90 degrees and are grouped as a shared via's, planning.fanout.draw); no via has its diagonal
    # neighbour's ball of GND beside it (the vias' opposite corners hold SX, a signal, or nothing)
    d = folder(root, "mesh_via", MESH, bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\nper_via = 4\n', balls=balls)
    code, prod, _ = geometry.run(d, quiet=True)
    G = prod["bga"]["U1"]
    need("mesh to vias", (code, G["problems"], G["mesh"]["GND"], sorted((tuple(v["site"]), tuple(v["mesh"])) for v in G["vias"] if v.get("mesh"))),
         (0, [], {"balls": 8, "pieces": 1, "largest": 8, "diagonals": 3, "ties": 10, "to_via": 4, "apart": {}},
          [((0, 3), ("D1",)), ((1, 4), ("D1",)), ((2, 1), ("B3",)), ((3, 2), ("B3",))]))
    said.append("mesh with per_via 4: %d dog-bones to a neighbour's via" % G["mesh"]["GND"]["to_via"])
    # 2. the track-to-track preference
    balls = {"A1": lead("L1", [[0, 0]], "N"), "A3": lead("L1", [[2, 0]], "N"), "C1": lead("L1", [[1, 2], [1, 1], [1, 0]], "N"),
             "C2": lead("L1", [[2, 2], [2, 1], [1, 1], [1, 0]], "N"), "C3": lead("L1", [[2, 3]], "S"),
             "B1": lead("L1", [[0, 1]], "W"), "B3": lead("L1", [[3, 1]], "E")}
    for name, top, gap in (("none", "", 0.18), ("fits", "[geometry]\nspace = 0.1016\n", 0.1916), ("back", "[geometry]\nspace = 0.2\n", 0.18)):
        d = folder(root, "space_" + name, SPACE, top=top, balls=balls)
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        S = G["stubs"]
        got = round(abs(S["C1"]["pos"][0] - S["C2"]["pos"][0]), 4)
        sp = G.get("spacing")
        need("space %s" % name, (code, G["problems"], got, None if sp is None else sp["space"]),
             (0, [], gap, None if not top else float(top.split("= ")[1])))
        said.append("space %s: ends %.4f apart%s" % (name, got, ", at the clearance %.0f %%" % (100 * sp["at_min"]) if sp else ""))
    # 2b. a pair unit's pitch: SPACE's two tracks as the pair CK (C1 / C2), one unit on L1; without pair_gap track +
    # clearance (0.18), with pair_gap 0.15 the narrowest track + 0.15 = 0.24, which the strip has room for (0.275)
    unit = [{"pair": "CK", "balls": ["C1", "C2"], "layer": "L1", "unit": True, "why": None}]
    for name, extra, gap in (("none", "", 0.18), ("gap", "pair_gap = 0.15\n", 0.24)):
        d = folder(root, "pair_" + name, PAIR, bga=extra, balls=balls, pairs=unit,
                   board=BOARD + '[[pairs.group]]\nname = "ck"\nbases = ["CK"]\nskew = 0.1\n')
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        need("pair %s" % name, (code, G["problems"], G["pairs"][0]["gap"], G["pairs"][0]["unit"]), (0, [], gap, True))
        said.append("pair pitch %s: %.4f" % (name, G["pairs"][0]["gap"]))
    # 3. the width of a supply that leaves as a track
    track = '[[bga.U1.track]]\nnets = ["VT"]\nlayers = ["L4"]\nwidth = 0.2\n'
    base = {"A1": lead("L1", [[0, 0]], "N"), "A5": lead("L1", [[4, 0]], "N"), "C1": lead("L1", [[0, 3]], "S"),
            "C3": lead("L1", [[2, 3]], "S"), "C4": lead("L1", [[3, 3]], "S"), "C5": lead("L1", [[4, 3]], "S"),
            "B3": lead("L4", [[2, 1], [1, 1], [1, 0], [1, -1]], "N", [3, 1])}
    for name, extra, want in (("alone", {"C2": lead("L1", [[1, 3]], "S")}, [0.2]),
                              ("beside", {"C2": lead("L4", [[1, 1], [1, 0], [1, -1]], "N", [1, 2])}, [0.09])):
        d = folder(root, "width_" + name, WIDTH, bga=track, balls=dict(base, **extra))
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        w = sorted({x for t in G["tracks"] if t["role"] == "lead" and t["ball"] == "B3" for x in t["w"]})
        need("width %s" % name, (code, G["problems"], w), (0, [], want))
        said.append("width %s: %s" % (name, "/".join("%g" % x for x in w)))
    return "issue 161: " + "; ".join(said) + "; " + issue167(root, bad) + "; " + issue169(root, bad) + "; " + issue171(root, bad) + \
        "; " + issue173(root, bad) + "; " + issue175(root, bad) + "; " + issue177(root, bad) +         "; " + issue181(root, bad) + \
        "; " + issue236(root, bad)


# Issue 236 (the RK3568 core board's L6 round D17-F18 in issue 235's whole run, `win235/runs/full_off`, cut down to its
# columns 16-18, rows A-F; the assignment's nodes and sites as there, shifted): five leads north on L6 from their vias,
# DQ30 (D2) and SDA (D3) from sites (2, 3) / (3, 3), DM3 (E2), SCL (E3), SCLK (F3) from (2, 4), (3, 4), (3, 5); GND
# vias at B1 (0, 1) and C3 (2, 2); `wide` 0.1016, space 0.1016, the rule area's widest 0.1234. The bends of cell [1, 2]
# (D2, E2, E3) and [1, 3] (E2, E3, F3) do not fit (short by 0.058 / 0.047 mm) with or without the lane shift; the local
# repair makes them clean (E2 0.0165 west, D2's bend 0.07 north). Issue 177's shift moved the strips of column 1 by
# 0.1 um west, so that D2 clears the via at (2, 2) at 0.1016; the width step then widened D2 from 0.09 mm after its bend
# (inside cell [1, 2]), the narrow piece there exactly the shortest segment: the repair could no longer move that bend,
# 15 findings (2 cell, 13 clearance), as on the board. Now no strip at the sides of a cell that does not fit before any
# move moves (geometry.LANES_TIGHT; before: off), the other strips as before
F236 = [". . .", "GND . .", ". . GND", ". DQ30 SDA", ". DM3 SCL", ". . SCLK"]
F236_BALLS = {"B1": {"via": {"site": [0, 1]}}, "C3": {"via": {"site": [2, 2]}},
              "D2": lead("L6", [[1, 2], [1, 1], [1, 0], [1, -1]], "N", [2, 3]),
              "D3": lead("L6", [[2, 2], [2, 1], [2, 0], [1, 0], [1, -1]], "N", [3, 3]),
              "E2": lead("L6", [[1, 3], [1, 2], [0, 2], [0, 1], [0, 0], [0, -1]], "N", [2, 4]),
              "E3": lead("L6", [[2, 3], [1, 3], [1, 2], [1, 1], [1, 0], [1, -1]], "N", [3, 4]),
              "F3": lead("L6", [[2, 4], [1, 4], [1, 3], [0, 3], [0, 2], [0, 1], [0, 0], [0, -1]], "N", [3, 5])}


def issue236(root, bad):
    got = {}
    for way, flags in (("177", {"LANES_TIGHT": False}), ("off", {"LANES": False}), ("now", {})):
        d = folder(root, "shift236_" + way, F236, top="[geometry]\nspace = 0.1016\n", bga="wide = 0.1016\n", balls=F236_BALLS,
                   w_max=0.1234)
        was = {k: getattr(geometry, k) for k in flags}          # (not _Switch: the repair stays on, it is what fails)
        try:
            for k, v in flags.items():
                setattr(geometry, k, v)
            code, prod, _ = geometry.run(d, quiet=True)
        finally:
            for k, v in was.items():
                setattr(geometry, k, v)
        G = prod["bga"]["U1"]
        t = next(t for t in G["tracks"] if t["ball"] == "D2" and t["role"] == "lead")
        cut = [t["pts"][k + 1] for k in range(len(t["w"]) - 1) if t["w"][k] != t["w"][k + 1]]
        got[way] = (code, sorted(collections.Counter(p["kind"] for p in G["problems"]).items()), G["lanes"]["strips"], cut)
    # D2 0.1016 from 0.09 mm after its bend, inside cell [1, 2] (centre (0, 0)), with the shift as issue 177 had it;
    # from 0.0082 mm beyond the cell's north side without the shift and now
    want = {"177": (1, [("cell", 2), ("clearance", 13)], 12, [[-0.0009, -0.1809]]), "off": (0, [], 0, [[-0.0008, -0.3332]]),
            "now": (0, [], 7, [[-0.0008, -0.3332]])}
    if got != want:
        bad.append("issue 236: (exit, findings by kind, strips moved, D2's width change) %r, by hand %r" % (got, want))
    return "issue 236: findings %d with the shift as issue 177 had it (%d strips moved), %d without it, %d now (%d strips)" % (
        sum(n for _, n in got["177"][1]), got["177"][2], sum(n for _, n in got["off"][1]), sum(n for _, n in got["now"][1]), got["now"][2])


# Issue 177 (the RK3568 SoC's "beads": 0.1 mm narrow at every via passed, wide again in between): a track's width
# changes once at most, and a lane that just misses its width moves. Pitch 0.65, pads 0.30, the rule area's values as
# above; each case drawn the way before (geometry.NECK and LANES off), with the one change alone (LANES off) and now.
#  rows: SX (D2) leaves on L4 from its via at site (2, 4) north along column 1 through the strips of rows A to C, each
#        with a GND via at its west end (A1, B1, C1 at sites (1, 1), (1, 2), (1, 3)), nothing at the east end; `wide`
#        0.103 (the area's widest 0.103 here): the lane in the strip's middle, 0.325 from the via's centre, where 0.103
#        needs 0.275 + 0.0515 + 0.0001 = 0.3266: 1.6 um short at each of the three. Before 0.09 for 0.1 mm at each via,
#        6 changes; one change alone: 0.09 from the via up to past row A's via, 0.103 from there (1); now the four
#        strips SX runs straight through move 1.6 um east together (lane_shift 0.005): 0.103 all the way (0)
#  both: the same with GND vias at both ends of the three strips (A3, B3, C3 at (2, 1), (2, 2), (2, 3)), `wide`
#        0.1016: 0.9 um short on both sides, no room to move: before 6 changes, now 1 (narrow inside, wide outside)
#  track: the WIDTH array with C3 a GND ball whose via stands at site (2, 2), 0.325 below VT's way west ([[track]]
#        width 0.2): before 0.2, 0.09 past the via, 0.2 again (2 changes); now 0.09 from VT's via up to past it, 0.2
#        from there (1, the cut inside a segment: five pieces)
#  pair: PAIR171 (the unit CK, pair_gap 0.15) with `wide` 0.1016 and pads 0.34: where the two leave north between A1
#        and the empty A2, C3 (next to A1) is 0.3084 from A1's centre and 0.1016 needs 0.17 + 0.09 + 0.0508 + 0.0001 =
#        0.3109. Before C3 alone is 0.09 there (2 changes, C4 none; its gap to C4 0.1558: one `pair_gap` finding); now
#        both are 0.09 from their pads up to the same place (y -0.6895, the two change points one pitch apart across),
#        0.1016 from there: 1 change each. Narrow at the pitch of the wide tracks, the pair's gap is 0.1616 there: six
#        `pair_gap` findings now (one before) -- a pair unit narrows only where it must, and the finding says so.
#        Issue 181 (a pair keeps one width): those two ways drawn with geometry.PAIR_ONE off (each now also a `steps`
#        finding per track that changes); now both 0.09 from pad to track end at 0.09 + 0.15 = 0.24, no finding
F177_ROWS = {"rows": (["GND . .", "GND . .", "GND . .", ". SX ."], {"A1": (1, 1), "B1": (1, 2), "C1": (1, 3)}, 0.103),
             "both": (["GND . GND", "GND . GND", "GND . GND", ". SX ."],
                      {"A1": (1, 1), "B1": (1, 2), "C1": (1, 3), "A3": (2, 1), "B3": (2, 2), "C3": (2, 3)}, 0.1016)}


def issue177(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 177 %s: %r, by hand %r" % (what, got, want))

    def draw(name, way, **kw):
        d = folder(root, name, **kw)
        with old_way() if way == "before" else _lanes_off() if way == "neck" else contextlib.nullcontext():
            code, prod, _ = geometry.run(d, quiet=True)
        return code, prod["bga"]["U1"]
    ch = lambda w: sum(1 for x, y in zip(w, w[1:]) if x != y)
    lead_of = lambda G, b: next(t for t in G["tracks"] if t["ball"] == b and t["role"] == "lead")
    want = {"rows": {"before": (6, [0.103, 0.09, 0.103, 0.09, 0.103, 0.09, 0.103]), "neck": (1, [0.09, 0.09, 0.103]),
                     "now": (0, [0.103, 0.103])},
            "both": {"before": (6, [0.1016, 0.09, 0.1016, 0.09, 0.1016, 0.09, 0.1016]), "neck": (1, [0.09, 0.09, 0.1016]),
                     "now": (1, [0.09, 0.09, 0.1016])}}
    lanes = {"rows": {"strips": 4, "tracks": 4, "max": 0.0016, "shift": 0.005}, "both": {"strips": 0, "tracks": 0, "max": 0.0, "shift": 0.005}}
    for case, (rows, vias, wide) in F177_ROWS.items():
        balls = {n: {"via": {"site": list(s)}} for n, s in vias.items()}
        balls["D2"] = lead("L4", [[1, 3], [1, 2], [1, 1], [1, 0], [1, -1]], "N", [2, 4])
        got = {}
        for way in ("before", "neck", "now"):
            code, G = draw("f177_%s_%s" % (case, way), way, rows=rows, bga="wide = %g\n" % wide, balls=balls, w_max=wide)
            w = lead_of(G, "D2")["w"]
            got[way] = (ch(w), w)
            need("%s %s: exit, findings, product steps" % (case, way), (code, G["problems"], G["steps"]["L4"]["signal"]["changes"]),
                 (0, [], want[case][way][0]))
            if way == "now":
                need("%s lanes" % case, G["lanes"], lanes[case])
        need("%s widths" % case, got, want[case])
        said.append("%s: %d -> %d changes (%d with the one change alone)%s" % (
            case, got["before"][0], got["now"][0], got["neck"][0], ", %d strips moved %g" % (lanes[case]["strips"], lanes[case]["max"]) if lanes[case]["strips"] else ""))
    track = '[[bga.U1.track]]\nnets = ["VT"]\nlayers = ["L4"]\nwidth = 0.2\n'
    balls = {"A1": lead("L1", [[0, 0]], "N"), "A5": lead("L1", [[4, 0]], "N"), "C1": lead("L1", [[0, 3]], "S"),
             "C2": lead("L1", [[1, 3]], "S"), "C4": lead("L1", [[3, 3]], "S"), "C5": lead("L1", [[4, 3]], "S"),
             "B3": lead("L4", [[2, 1], [1, 1], [1, 0], [1, -1]], "N", [3, 1]), "C3": {"via": {"site": [2, 2]}}}
    got = {}
    for way in ("before", "now"):
        code, G = draw("track177_" + way, way, rows=["S1 . . . S5", ". . VT . .", "S11 S12 GND S14 S15"], bga=track, balls=balls)
        got[way] = (code, G["problems"], lead_of(G, "B3")["w"], G["steps"]["L4"]["track"]["changes"])
    need("track", got, {"before": (0, [], [0.2, 0.09, 0.09, 0.2], 2), "now": (0, [], [0.09, 0.09, 0.09, 0.2, 0.2], 1)})
    said.append("[[track]]: %s -> %s" % ("/".join("%g" % x for x in got["before"][2]), "/".join("%g" % x for x in got["now"][2])))
    unit = [{"pair": "CK", "balls": ["C3", "C4"], "layer": "L1", "unit": True, "why": None}]
    board = BOARD + '[[pairs.group]]\nname = "ck"\nbases = ["CK"]\nskew = 0.1\n'
    got = {}
    # issue 181: "before" and "177" with a pair's width as issue 177 drew it (geometry.PAIR_ONE off); "now" one width
    for way, sw in (("before", old_way(PAIR_ONE=False)), ("177", _Switch(PAIR_ONE=False)), ("now", contextlib.nullcontext())):
        d = folder(root, "pair177_" + way, rows=PAIR171, bga="pair_gap = 0.15\nwide = 0.1016\n", balls=PAIR171_BALLS, pairs=unit,
                   board=board, pad=0.34)
        with sw:
            code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        at = []
        for b in ("C3", "C4"):
            t = lead_of(G, b)
            at.append([t["pts"][k + 1] for k in range(len(t["w"]) - 1) if t["w"][k] != t["w"][k + 1]])
        got[way] = (code, sorted(p["kind"] for p in G["problems"]), [ch(lead_of(G, b)["w"]) for b in ("C3", "C4")], at,
                    G["pairs"][0]["widths"], G["pairs"][0]["gap"])
    need("pair", got, {
        "before": (1, ["pair_gap", "steps"], [2, 0], [[[-0.6666, -0.3796], [-0.6666, -0.695]], []], [[0.1016, 0.09, 0.1016], [0.1016]], 0.2516),
        "177": (1, ["pair_gap"] * 6 + ["steps"] * 2, [1, 1], [[[-0.6666, -0.6895]], [[-0.415, -0.6895]]], [[0.09, 0.1016], [0.09, 0.1016]], 0.2516),
        "now": (0, [], [0, 0], [[], []], [[0.09], [0.09]], 0.24)})
    said.append("pair: changes C3 / C4 %s -> %s (issue 177, both at y %g) -> %s (issue 181: %g all the way, pitch %g, no finding)" % (
        got["before"][2], got["177"][2], got["177"][3][0][0][1], got["now"][2], got["now"][4][0][0], got["now"][5]))
    return "issue 177: " + "; ".join(said)


# Issue 181: a differential pair keeps one width inside the rule area (pair_width, else the narrow width; `wide`
# never), at that width + pair_gap apart. Pitch 0.9 (pads 0.30, the rule area's values as above: via 0.30 / 0.15, hole
# to copper 0.2, so a track's edge keeps 0.275 from a via's centre), rows A to C each a GND via at both ends of the
# strip between columns 1 and 3 (sites (1, j) and (2, j)), A2 a ball without a net (only so that the array's pitch is
# 0.9 both ways): the unit CK (D1 from its site (1, 4), D3 from (2, 4)) leaves on L4 north along column 2 through the
# three strips, pair_gap 0.15, `wide` 0.1016. Room in such a strip for the two centres: 0.9 - 2 x (0.275 + 0.045) =
# 0.26 at 0.09, 0.2484 at 0.1016. Issue 177 drew it (geometry.PAIR_ONE off) at the pitch 0.1016 + 0.15 = 0.2516: 0.09
# between the vias (gap 0.1616 there: a `pair_gap` finding), 0.1016 from past row A (one change each, now a `steps`
# finding of the pair); with pair_width 0.0965 it was 0.1016 on the first 45 degree piece and 0.0965 from the first
# strip on. Now: 0.09 all the way at 0.24 (gap 0.15, no finding), and with pair_width 0.0965 that width all the way
# at 0.2465 (the strip's room for 0.0965: 0.9 - 2 x (0.275 + 0.04825) = 0.2535)
F181 = ["GND ~ GND", "GND . GND", "GND . GND", "CK_P . CK_N"]
F181_VIAS = {"A1": (1, 1), "B1": (1, 2), "C1": (1, 3), "A3": (2, 1), "B3": (2, 2), "C3": (2, 3)}
F181_UNIT = [{"pair": "CK", "balls": ["D1", "D3"], "layer": "L4", "unit": True, "why": None}]
F181_BOARD = BOARD + '[[pairs.group]]\nname = "ck"\nbases = ["CK"]\nskew = 0.1\n'


def f181_balls():
    balls = {n: {"via": {"site": list(s)}} for n, s in F181_VIAS.items()}
    way = [[1, 3], [1, 2], [1, 1], [1, 0], [1, -1]]
    balls["D1"], balls["D3"] = lead("L4", way, "N", [1, 4]), lead("L4", way, "N", [2, 4])
    return balls


def issue181(root, bad):
    said = []
    got = {}
    for name, extra in (("narrow", ""), ("pair_width", "pair_width = 0.0965\n")):
        for way, sw in (("177", _Switch(PAIR_ONE=False)), ("now", contextlib.nullcontext())):
            d = folder(root, "pair181_%s_%s" % (name, way), F181, bga="pair_gap = 0.15\nwide = 0.1016\n" + extra, balls=f181_balls(),
                       pairs=F181_UNIT, board=F181_BOARD, P=0.9)
            with sw:
                code, prod, _ = geometry.run(d, quiet=True)
            G = prod["bga"]["U1"]
            got[name, way] = (code, sorted(p["kind"] for p in G["problems"]), G["pairs"][0]["widths"], G["pairs"][0]["gap"],
                              G["pairs"][0]["unit"], G["steps"]["L4"]["pair"]["changes"], G["totals"]["pairs_stepped"])
    want = {("narrow", "177"): (1, ["pair_gap", "steps", "steps"], [[0.09, 0.1016], [0.09, 0.1016]], 0.2516, True, 2, 1),
            ("narrow", "now"): (0, [], [[0.09], [0.09]], 0.24, True, 0, 0),
            ("pair_width", "177"): (1, ["steps", "steps"], [[0.1016, 0.0965], [0.1016, 0.0965]], 0.2465, True, 2, 1),
            ("pair_width", "now"): (0, [], [[0.0965], [0.0965]], 0.2465, True, 0, 0)}
    if got != want:
        bad.append("issue 181: (exit, findings, widths, ends apart, unit, L4 pair changes, pairs stepped) %r, by hand %r" % (got, want))
    for name in ("narrow", "pair_width"):
        said.append("%s: %s -> %s (pitch %g -> %g, findings %d -> %d)" % (
            name, "/".join("%g" % x for x in got[name, "177"][2][0]), "/".join("%g" % x for x in got[name, "now"][2][0]),
            got[name, "177"][3], got[name, "now"][3], len(got[name, "177"][1]), len(got[name, "now"][1])))
    return "issue 181: " + "; ".join(said)


def _lanes_off():
    """Issue 177: the one width change, no lane moved."""
    return _Switch(LANES=False)


class _Switch:
    """A context: geometry's module switches set as given, back after."""

    def __init__(self, **flags):
        # issue 228 round 4: a way of before is drawn without the local repair too (it would mend what it shows)
        self.flags = dict(flags, REPAIR=False) if any(v is False for v in flags.values()) else flags

    def __enter__(self):
        self.was = {k: getattr(geometry, k) for k in self.flags}
        for k, v in self.flags.items():
            setattr(geometry, k, v)

    def __exit__(self, *a):
        for k, v in self.was.items():
            setattr(geometry, k, v)


# Issue 175 (#79 of the RK3568 core board cut down): [geometry] space before `wide`. Pitch 0.8, pads 0.32 (the rule
# area's values as above, `wide` 0.1016, space 0.1016): C1 (S7) and C2 (S8) leave on L1 from the site (1, 2) north
# through the strip between the GND pads B1 and B2, then between A1 and the empty A2. Room for the span of two tracks
# between B1 and B2: 0.8 - 2 x (0.16 + 0.09 + 0.045) = 0.21: track + space (0.1916) fits, wide + space (0.2032 and
# 0.0058 more at each end for the wider edge tracks: 0.2148) does not; between A1 and A2 0.415, which wide + space
# fits. Before (geometry.SPACE_FIRST off) the lanes stand track + space apart in both strips and the width step makes
# both 0.1016 wherever that keeps the clearance: 0.1016 wide, gap 0.09 all the way (below space 57.9 %). Now: 0.09
# wide, gap 0.1016 between B1 and B2 (the width keeps space from the other lead), 0.1016 wide and 0.1016 apart from
# the strip between A1 and A2 to the track ends (0.2032); nothing below space, the narrow pieces end in the cell
# after the tight strip (2.04 inside the area's edge: the field's edge is 1.2 mm inside it)
F175 = ["S1 . S3", "GND GND GND", "S7 S8 GND"]
F175_BALLS = {"A1": lead("L1", [[0, 0]], "N"), "A3": lead("L1", [[2, 0]], "N"),
              "C1": lead("L1", [[1, 2], [1, 1], [1, 0]], "N"), "C2": lead("L1", [[1, 2], [1, 1], [1, 0]], "N")}


def old_way(**flags):
    """A context: geometry's module switches set as given and, issue 177, the width step's way before it (each segment
    wide wherever clear, no lane moved), as the "before" of the cases of issues 173 and 175 was drawn."""
    return _Switch(**dict(flags, NECK=False, LANES=False))


def issue175(root, bad):
    said = []
    got = {}
    for name, first in (("before", False), ("now", True)):
        with old_way(SPACE_FIRST=False) if not first else contextlib.nullcontext():
            d = folder(root, "f175_" + name, F175, top="[geometry]\nspace = 0.1016\n", bga="wide = 0.1016\n", balls=F175_BALLS, P=0.8, pad=0.32)
            code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        tr = {t["ball"]: t for t in G["tracks"] if t["role"] == "lead" and t["ball"] in ("C1", "C2")}
        # the two tracks where both run north through the strip between B1 and B2 (y 0.4 .. -0.4 is the row B line)
        mid = lambda q: next((w for (a, b), w in zip(zip(tr[q]["pts"], tr[q]["pts"][1:]), tr[q]["w"]) if a[0] == b[0] and min(a[1], b[1]) < 0.3 < max(a[1], b[1])), None)
        x_at = lambda q: next(a[0] for a, b in zip(tr[q]["pts"], tr[q]["pts"][1:]) if a[0] == b[0] and min(a[1], b[1]) < 0.3 < max(a[1], b[1]))
        sp, nw = G["spacing"], G["narrow"]["L1"]
        got[name] = (code, G["problems"], mid("C1"), mid("C2"), round(abs(x_at("C2") - x_at("C1")) - mid("C1") / 2 - mid("C2") / 2, 4),
                     tr["C1"]["w"][-1], tr["C2"]["w"][-1], round(abs(G["stubs"]["C2"]["pos"][0] - G["stubs"]["C1"]["pos"][0]), 4),
                     sp["below_space"], sp["layers"]["L1"]["below_space_field"], nw["share"], nw["end_to_edge"])
    need = lambda what, g, w: bad.append("issue 175 %s: %r, by hand %r" % (what, g, w)) if g != w else None
    need("before", got["before"], (0, [], 0.1016, 0.1016, 0.09, 0.1016, 0.1016, 0.1916, 0.5793, 0.6721, 0.0, None))
    # issue 177: the two narrow from their site to the end of the tight strip, then wide once (0.1752 before it)
    need("now", got["now"], (0, [], 0.09, 0.09, 0.1016, 0.1016, 0.1016, 0.2032, 0.0, 0.0, 0.2345, 2.0428))
    said.append("between two pads: %g wide / gap %g before, %g / %g now; after it %g wide, ends %g apart; below space %.1f %% -> %.1f %%" % (
        got["before"][2], got["before"][4], got["now"][2], got["now"][4], got["now"][5], got["now"][7], 100 * got["before"][8], 100 * got["now"][8]))
    return "issue 175: " + "; ".join(said)


# Issue 173 (each case drawn with geometry.PLAN off, the way before, and on; "~" a ball without a net, a plan-only ball
# under unconnected = "low", its plan written here; nothing of it is drawn):
#  1. the mesh pass (MESH173, GND under mesh = true): A1 / B2 GND diagonal through site (1, 1), A2 the plan-only ball.
#     via:  A2 planned with a via at (1, 1): before, the diagonal A1-B2 runs over it (its pad -0.277, its hole -0.202
#           from the tie: the self-check's new `plan` lists it twice, the via and the planned dog-bone, exit 1); now it
#           is not drawn (GND 2 pieces, apart "plan_only"), exit 0
#     path: A2 planned on L1 south through (1, 1), (1, 2): the same diagonal across its way (-0.172 from a 0.09 track on
#           its centre line), now left out
#     ortho (ORTHO173, A1 A2 GND, B1 the plan-only ball): B1 planned on L1 north through (1, 1), (1, 0), across the strip
#           A1-A2: before the orthogonal tie A1-A2 lies across it (-0.172), now it is left out
#  2. widths and lanes on L4 (the WIDTH array of issue 161, VT's [[track]] width 0.2):
#     width: C3 the plan-only ball, its via planned at (2, 2), 0.325 from VT's way west along row 1: before VT is 0.2 there
#           (its pad 0.075, its hole 0.15 from the edge: `plan`); now 0.09 beside it (0.205 to the hole), 0.2 before and
#           after: [0.2, 0.09, 0.09, 0.2]
#     lanes: A2 the plan-only ball, its via planned at (2, 1), the east end of the strip VT and S12 (C2) take north from
#           (1, 1): before the two lanes stand in the strip's middle (VT 0.235 from the planned via: at 0.2 its pad
#           0.075 away; at 0.09 still 0.04, its hole 0.115: the narrow width alone is not enough); now the lanes keep
#           off it as off a real via (VT at -0.65, 0.325 from it), no finding
#  3. narrow only where needed (NARROW173, `wide` 0.1016, [geometry] space 0.1016: lanes at 0.09 + 0.1016 = 0.1916 =
#     wide + clearance): VT (a signal here, L4) passes west between the GND vias of A2 (2, 1) and C3 (2, 2) (0.09 only)
#     and north beside S12 (C2) past A2's via. Before (geometry.WIDE_GAP = 1, 0.1 um beyond wide + clearance) both
#     stay 0.09 to their track ends (L4 narrow 82.7 %, the narrow ends 0.3 outside the area); now VT is 0.1016 again
#     once past the via (narrow 17.7 %, its narrow end 1.4287 inside the area's edge) and S12 0.1016 all the way;
#     since issue 175 the two lanes north of the via stand wide + space apart (0.2032) and VT's jog out of the via's
#     strip is shorter: narrow 17.6 %, the end 1.4368 inside (the widths as before); "before" is drawn with
#     geometry.SPACE_FIRST off too
MESH173 = ["GND ~", "S1 GND"]
ORTHO173 = ["GND GND", "~ S1"]
WIDTH173 = {"width": ["S1 . . . S5", ". . VT . .", "S11 S12 ~ S14 S15"], "lanes": ["S1 ~ . . S5", ". . VT . .", "S11 S12 S13 S14 S15"]}
NARROW173 = ["S1 GND . . S5", ". . VT . .", "S11 S12 GND S14 S15"]


def issue173(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 173 %s: %r, by hand %r" % (what, got, want))
    planned = lambda **k: dict({"via": None, "layer": None, "nodes": None, "exit": None}, **k)
    plane = 'unconnected = "low"\n[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\n'

    def draw(name, rows, bga, balls, plan=True, top=""):
        d = folder(root, name, rows, top=top, bga=bga, balls=balls)
        with old_way(PLAN=False) if not plan else contextlib.nullcontext():
            code, prod, _ = geometry.run(d, quiet=True)
        return code, prod["bga"]["U1"]
    for name, rows, balls, plans in (
            ("via", MESH173, {"B1": lead("L1", [[0, 1]], "W"), "A2": planned(via={"site": [1, 1]})}, 2),
            ("path", MESH173, {"B1": lead("L1", [[0, 1]], "W"), "A2": planned(layer="L1", nodes=[[1, 1], [1, 2]], exit={"side": "S"})}, 1),
            ("ortho", ORTHO173, {"B2": lead("L1", [[2, 1]], "E"), "B1": planned(layer="L1", nodes=[[1, 1], [1, 0]], exit={"side": "N"})}, 1)):
        got = {}
        for plan in (False, True):
            code, G = draw("mesh173_%s_%d" % (name, plan), rows, plane, balls, plan)
            got[plan] = (code, [p["kind"] for p in G["problems"]], sorted(t["ball"] for t in G["tracks"] if t["role"] == "tie"),
                         G["mesh"]["GND"]["pieces"], G["mesh"]["GND"]["apart"])
        tie = "A1-A2" if name == "ortho" else "A1-B2"
        need("mesh %s before" % name, got[False], (1, ["plan"] * plans, [tie], 1, {}))
        need("mesh %s now" % name, got[True], (0, [], [], 2, {"plan_only": 1}))
        said.append("mesh %s: the %s tie over the plan before (%d plan finding(s)), left out now" % (name, tie, plans))
    track = 'unconnected = "low"\n[[bga.U1.track]]\nnets = ["VT"]\nlayers = ["L4"]\nwidth = 0.2\n'
    base = {"A1": lead("L1", [[0, 0]], "N"), "A5": lead("L1", [[4, 0]], "N"), "C1": lead("L1", [[0, 3]], "S"),
            "C4": lead("L1", [[3, 3]], "S"), "C5": lead("L1", [[4, 3]], "S"),
            "B3": lead("L4", [[2, 1], [1, 1], [1, 0], [1, -1]], "N", [3, 1])}
    cases = {"width": dict(base, C2=lead("L1", [[1, 3]], "S"), C3=planned(via={"site": [2, 2]})),
             "lanes": dict(base, C3=lead("L1", [[2, 3]], "S"), C2=lead("L4", [[1, 1], [1, 0], [1, -1]], "N", [1, 2]), A2=planned(via={"site": [2, 1]}))}
    # issue 177 (now): narrow from the via up to past the plan, the [[track]] width once from there (width: the cut in
    # the middle of a segment, five pieces); lanes: narrow beside S12 to the end, so narrow all the way
    want = {"width": ((1, ["plan"], [0.2, 0.2, 0.2, 0.2]), (0, [], [0.09, 0.09, 0.09, 0.2, 0.2])),
            "lanes": ((1, ["plan"], [0.2, 0.2, 0.09, 0.09]), (0, [], [0.09, 0.09, 0.09, 0.09, 0.09, 0.09]))}
    for name, balls in cases.items():
        got = []
        for plan in (False, True):
            code, G = draw("width173_%s_%d" % (name, plan), WIDTH173[name], track, balls, plan)
            got.append((code, [p["kind"] for p in G["problems"]], next(t["w"] for t in G["tracks"] if t["ball"] == "B3" and t["role"] == "lead")))
        need("%s before / now" % name, tuple(got), want[name])
        said.append("%s: VT %s before (a plan finding), %s now" % (name, "/".join("%g" % x for x in got[0][2]), "/".join("%g" % x for x in got[1][2])))
    balls = dict({k: v for k, v in base.items()}, C2=lead("L4", [[1, 1], [1, 0], [1, -1]], "N", [1, 2]), A2={"via": {"site": [2, 1]}},
                 C3={"via": {"site": [2, 2]}})
    got = []
    for gap in (1, 0):
        with old_way(WIDE_GAP=1, SPACE_FIRST=False) if gap else contextlib.nullcontext():      # issue 175 (177): "before" is before it too
            code, G = draw("narrow173_%d" % gap, NARROW173, "wide = 0.1016\n", balls, top="[geometry]\nspace = 0.1016\n")
        n4 = G["narrow"]["L4"]
        got.append((code, G["problems"], n4["share"], n4["end_to_edge"],
                    [next(t["w"] for t in G["tracks"] if t["ball"] == q and t["role"] == "lead") for q in ("B3", "C2")]))
    need("narrow before / now", tuple(got), ((0, [], 0.8271, -0.3, [[0.1016, 0.09, 0.09, 0.09, 0.09, 0.09], [0.1016, 0.1016, 0.09, 0.09, 0.09]]),
                                            (0, [], 0.2002, 1.7531, [[0.09, 0.09, 0.09, 0.1016, 0.1016, 0.1016], [0.1016, 0.1016, 0.1016, 0.1016]])))
    said.append("narrow: L4 %.1f %% narrow to %g (outside the area) before, %.1f %% ending %g inside the edge now" % (
        100 * got[0][2], got[0][3], 100 * got[1][2], got[1][3]))
    return "issue 173: " + "; ".join(said)


# Issue 171, #71 of the RK3568 core board cut down: the pair CK (C3 / C4) leaves on L1 west along the row line between
# rows B and C (sites (2, 2) -> (1, 2)), turns north in the cell of site (1, 2) (no pad at its corners), shifts its
# lanes in the cell of (1, 1) and leaves north between A1 and the empty A2. C3 starts at its north-west site (2, 2), C4
# at (3, 2) and runs west through (2, 2): from (2, 2) on the two share every strip, so the two 45 degree pieces of
# each cell lie in one run. pair_gap 0.15: pitch 0.09 + 0.15 = 0.24 in the strips. Before issue 171 the cells put the
# two pieces at track + clearance (0.18 + 1 um: gap 0.091 on the three 45 degree couples, 0.15 on the straight ones);
# with that way switched on again (geometry.MATES = False) the self-check lists the three (`pair_gap`). Now every
# couple within 1.1 pitches is at 0.15 (0.1501: the 45 degree intercept rounded up on the 0.1 um grid, 0.06 um); the
# 0.235 is the two first pieces 0.325 apart, before they meet (not checked: farther than 1.1 pitches).
PAIR171 = ["S1 . . .", ". . . S2", ". . CK_P CK_N"]
PAIR171_BALLS = {"A1": {"layer": "L1", "nodes": [[0, 0]], "exit": {"side": "N"}, "via": None},
                 "B4": {"layer": "L1", "nodes": [[4, 1]], "exit": {"side": "E"}, "via": None},
                 "C3": {"layer": "L1", "nodes": [[2, 2], [1, 2], [1, 1], [1, 0]], "exit": {"side": "N"}, "via": None},
                 "C4": {"layer": "L1", "nodes": [[3, 2], [2, 2], [1, 2], [1, 1], [1, 0]], "exit": {"side": "N"}, "via": None}}
# #72 cut down: the 5 x 3 array of WIDTH with S12 (C2) beside the supply VT on L4 (the two 0.18 apart: 0.09 there
# under `wide` 0.1016) and VT a signal here; track_min 0.1016 keeps both at 0.1016 all the way, the lanes then 0.1916
# apart (track_min + clearance); the capacity count's strips with track_min; a track_min outside the area's range is
# refused
TM171 = ["S1 . . . S5", ". . VT . .", "S11 S12 S13 S14 S15"]


def gaps171(G, p, n):
    """Every pair of parallel lead segments of balls p and n that overlap: (gap, 45 degrees or not), rounded."""
    segs = lambda q: [(a, b, w) for t in G["tracks"] if t["ball"] == q and t["role"] == "lead" for (a, b), w in zip(zip(t["pts"], t["pts"][1:]), t["w"])]
    out = []
    for perp, sa, sb in geometry.pair_coupled(segs(p), segs(n), 1.0, tol=1e-6):
        out.append((round(perp - (sa[2] + sb[2]) / 2, 4), sa[0][0] != sa[1][0] and sa[0][1] != sa[1][1]))
    return sorted(set(out))


def issue171(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 171 %s: %r, by hand %r" % (what, got, want))
    unit = [{"pair": "CK", "balls": ["C3", "C4"], "layer": "L1", "unit": True, "why": None}]
    board = BOARD + '[[pairs.group]]\nname = "ck"\nbases = ["CK"]\nskew = 0.1\n'
    got = {}
    for name, mates in (("before", False), ("after", True)):
        d = folder(root, "pair171_" + name, PAIR171, bga="pair_gap = 0.15\n", balls=PAIR171_BALLS, pairs=unit, board=board)
        geometry.MATES = geometry.REPAIR = mates            # (issue 228: the before without the repair)
        try:
            code, prod, _ = geometry.run(d, quiet=True)
        finally:
            geometry.MATES = geometry.REPAIR = True
        G = prod["bga"]["U1"]
        got[name] = (code, sorted((p["kind"], tuple(p["balls"])) for p in G["problems"]), gaps171(G, "C3", "C4"), G["pairs"][0]["gap"])
    need("pair before (the cell's old way)", got["before"], (1, [("pair_gap", ("C3", "C4"))] * 3, [(0.091, True), (0.15, False)], 0.24))
    need("pair after", got["after"], (0, [], [(0.15, False), (0.1501, True), (0.235, False)], 0.24))
    said.append("#71: the pair's 45 degree pieces at gap %.4f before (%d pair_gap findings), %.4f now" % (
        got["before"][2][0][0], len(got["before"][1]), got["after"][2][1][0]))
    # #72: track_min
    base = {"A1": lead("L1", [[0, 0]], "N"), "A5": lead("L1", [[4, 0]], "N"), "C1": lead("L1", [[0, 3]], "S"),
            "C3": lead("L1", [[2, 3]], "S"), "C4": lead("L1", [[3, 3]], "S"), "C5": lead("L1", [[4, 3]], "S"),
            "B3": lead("L4", [[2, 1], [1, 1], [1, 0], [1, -1]], "N", [3, 1]), "C2": lead("L4", [[1, 1], [1, 0], [1, -1]], "N", [1, 2])}
    got = {}
    for name, extra in (("none", ""), ("tm", "track_min = 0.1016\n")):
        d = folder(root, "tm171_" + name, TM171, bga="wide = 0.1016\n" + extra, balls=base)
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        w = sorted({x for t in G["tracks"] if t["role"] == "lead" and t["ball"] in ("B3", "C2") for x in t["w"]})
        ends = round(abs(G["stubs"]["B3"]["pos"][0] - G["stubs"]["C2"]["pos"][0]), 4)
        got[name] = (code, G["problems"], w, ends, G["values"].get("track_min"))
    need("track_min absent", got["none"], (0, [], [0.09], 0.18, None))      # issue 177: narrow to the end (beside each other)
    need("track_min 0.1016", got["tm"], (0, [], [0.1016], 0.1916, 0.1016))
    caps = {}
    for name, extra in (("none", ""), ("tm", "track_min = 0.1016\n")):
        B = data.load(folder(root, "tm171_caps_" + name, TM171, bga=extra, balls=base)).bgas["U1"]
        caps[name] = (B.top_caps["x"], B.in_caps["x"], B.rules.get("track_min"), B.pair_pitch)
    # between two vias (0.65 - 2 * 0.275 = 0.1) one track of 0.09 fits, none of 0.1016; a pair's pitch without
    # pair_gap is the lanes' (track_min + clearance)
    need("capacity", caps, {"none": ([3, 2, 1], [3, 2, 1], None, 0.18), "tm": ([3, 2, 1], [3, 2, 0], 0.1016, 0.1916)})
    try:
        data.load(folder(root, "tm171_bad", TM171, bga="track_min = 0.2\n", balls=base))
        need("track_min 0.2 refused", None, "FanError")
    except data.FanError as e:
        need("track_min 0.2 refused", "is 0.09 to 0.1016" in str(e), True)
    said.append("#72: track_min absent widths %s, ends %.4f apart; 0.1016: widths %s, ends %.4f; strip capacities pad layer %s, "
                "between vias %s (absent %s)" % (
                    "/".join("%g" % x for x in got["none"][2]), got["none"][3], "/".join("%g" % x for x in got["tm"][2]), got["tm"][3],
                    caps["tm"][0], caps["tm"][1], caps["none"][1]))
    # #70 on the board: a link from a ball to another ball's via is a dog-bone to it for the fan-out check (per_via).
    # GND A1 (via at site (0, 0), outside) and B2 (via at (1, 1), the corner the two share), everything else VA: the
    # mesh pass leaves A1 - B2 apart (per_via 1), and before issue 171 the links joined A1's pad to B2's via in one 45
    # degree step (1 piece; the check on the board: 2 balls on B2's via); now that link is not drawn: 2 pieces, apart
    # "per_via"
    d = folder(root, "pervia171", ["GND VA VA", "VA GND VA", "VA VA VA"], bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\nlink = true\n',
               balls={"A1": {"via": {"site": [0, 0]}}, "B2": {"via": {"site": [1, 1]}}})
    code, prod, _ = geometry.run(d, quiet=True)
    m = prod["bga"]["U1"]["mesh"]["GND"]
    need("link within per_via", (code, prod["bga"]["U1"]["problems"], m["pieces"], m["links"], m["apart"]), (0, [], 2, 0, {"per_via": 1}))
    said.append("#70: no link from a ball to another's via beyond per_via (%d pieces, %d links)" % (m["pieces"], m["links"]))
    return "issue 171: " + "; ".join(said)


# Issue 167, #69 of the RK3568 core board (U1 L4 cell [25, 11] at [geometry] space 0.127, cut down): TM (B1) leaves its
# via at site (0, 1) east along lattice row 1, TR (C2) its via at site (2, 3) north through (1, 2) and turns east into
# the same row at the lattice point (1, 1), whose cell has GND vias at its two northern corners (sites (1, 1), (2, 1):
# A2's and A3's); the strip east of it holds the two tracks. Before issue 167 the strips put them at space where they
# had the room and the cell then could not fit TR's bend: 0.12 short by 0.0041, 0.127 by 0.0091, 0.15 by 0.0218 and a
# 0.0071 segment, 0.2 a 0.0495 segment (none without space or up to 0.11).
SPACE69 = ["GND GND GND GND", "TM GND GND GND", "GND TR GND GND"]
SPACE69_TRACK = '[[bga.U1.track]]\nnets = ["TM", "TR"]\nlayers = ["L4"]\nwidth = 0.2\n'
# Now the cell gives the preference up with the strips at its sides (here the one east of it), the strips beyond keep
# it: the two track ends' distance (east side) is track + space up to 0.127; at 0.15 and 0.2 the strips round the cell
# are not enough and the layer is drawn without the preference (track + clearance, 0.18)
# (issue 175: with `wide` 0.1016 a strip beyond takes wide + space where it has the room: at 0.1016 and 0.11 the ends
# stand 0.2032 and 0.2116 apart now, 0.1916 and 0.2 before; at 0.12 and 0.127 the room is too small, track + space)
# issue 228 round 4: with the shortest segment min_seg_k x 0.09 (not 0.1) the cells take the wide try at 0.12 and 0.127
# too: wide + space at the ends (0.2216, 0.2286; before 0.21, 0.217, narrow + space)
SPACE69_ENDS = {"none": 0.18, "0.1016": 0.2032, "0.11": 0.2116, "0.12": 0.2216, "0.127": 0.2286, "0.15": 0.18, "0.2": 0.18}
# #68: a 2 x 2 block of GND under mesh = true, no via in the middle site: one diagonal through it, never two
DIAG68 = ["GND GND S1", "GND GND S2"]


# Issue 169: the mesh pass's links (link = true), the official boards' way across a row of other nets (K129).
#   STRAP: rows of GND, VA, GND (3 x 3, no VA via); A1's via at site (1, 1), C1's at (1, 2): rows A and C are two
#          pieces; the link runs from via to via between B1 and B2 (two VA pads 0.35 apart: at the tie's 0.254 it
#          would come 0.048 from them, at the track's 0.09 0.13): one piece, a link 0.09 wide
#   EMPTY: rows of GND, VA . VA, GND, no via: A2 down through the empty position B2 to C2, one straight link at the
#          tie's 0.254 (0.65 from the VA pads beside it)
LINK_ROWS = {"strap": ["GND GND GND", "VA VA VA", "GND GND GND"], "empty": ["GND GND GND", "VA . VA", "GND GND GND"]}
LINK_VIAS = {"strap": {"A1": (1, 1), "C1": (1, 2)}, "empty": {}}
LINK_WANT = {"strap": (2, 1, 1, [0.09]), "empty": (2, 1, 1, [0.254])}


def issue169(root, bad):
    said = []
    for name, rows in LINK_ROWS.items():
        balls = {n: {"via": {"site": list(s)}} for n, s in LINK_VIAS[name].items()}
        got = []
        for link in (False, True):
            d = folder(root, "link169_%s_%d" % (name, link), rows,
                       bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\n%s' % ("link = true\n" if link else ""), balls=balls)
            code, prod, _ = geometry.run(d, quiet=True)
            G = prod["bga"]["U1"]
            got.append((code, G["problems"], G["mesh"]["GND"]["pieces"], G["mesh"]["GND"].get("links"),
                        sorted({x for t in G["tracks"] if t["role"] == "link" for x in t["w"]})))
        want = LINK_WANT[name]
        if got[0][:3] != (0, [], want[0]) or got[1] != (0, [], want[1], want[2], want[3]):
            bad.append("issue 169 link %s: without %r, with %r; by hand %r" % (name, got[0], got[1], want))
        said.append("%s: %d pieces -> %d (%s link at %s)" % (name, got[0][2], got[1][2], got[1][3], "/".join("%g" % x for x in got[1][4])))
    return "issue 169 links: " + "; ".join(said)


def issue167(root, bad):
    said = []

    def need(what, got, want):
        if got != want:
            bad.append("issue 167 %s: %r, by hand %r" % (what, got, want))
    board = BOARD.replace('nets = ["VA"]', 'nets = ["VA", "TM", "TR"]')
    balls = {"A2": {"via": {"site": [1, 1]}}, "A3": {"via": {"site": [2, 1]}},
             "B1": lead("L4", [[0, 1], [1, 1], [2, 1], [3, 1], [4, 1]], "E", [0, 1]),
             "C2": lead("L4", [[1, 2], [1, 1], [2, 1], [3, 1], [4, 1]], "E", [2, 3])}
    got = {}
    for sp, want in SPACE69_ENDS.items():
        top = "" if sp == "none" else "[geometry]\nspace = %s\n" % sp
        d = folder(root, "space69_" + sp, SPACE69, top=top, bga="wide = 0.1016\n" + SPACE69_TRACK, balls=balls, board=board)
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        got[sp] = round(abs(G["stubs"]["B1"]["pos"][1] - G["stubs"]["C2"]["pos"][1]), 4)
        need("space %s (#69)" % sp, (code, [p["text"] for p in G["problems"]], got[sp]), (0, [], want))
    said.append("#69: no finding at any space, the ends %s" % ", ".join("%s %.4f" % kv for kv in got.items()))
    d = folder(root, "diag68", DIAG68, bga='[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nmesh = true\n',
               balls={"A3": lead("L1", [[2, 0]], "N"), "B3": lead("L1", [[3, 1]], "E")})
    code, prod, _ = geometry.run(d, quiet=True)
    G = prod["bga"]["U1"]
    diag = sorted(t["ball"] for t in G["tracks"] if t["role"] == "tie" and t["pts"][0][0] != t["pts"][-1][0] and t["pts"][0][1] != t["pts"][-1][1])
    need("one diagonal per site (#68)", (code, G["problems"], diag, G["mesh"]["GND"]),
         (0, [], ["A1-B2"], {"balls": 4, "pieces": 1, "largest": 4, "diagonals": 1, "ties": 5, "to_via": 0, "apart": {}}))
    said.append("#68: one diagonal through the middle site of a 2 x 2 GND block (%s)" % ", ".join(diag))
    return "issue 167: " + "; ".join(said)
