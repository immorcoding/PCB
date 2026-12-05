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
   from (1, 1) (two tracks 0.18 apart in the strips after (1, 1)) it is 0.09 where S12 runs beside it and 0.2 on the
   way west before. No finding either way.
"""
import json, os

from Tools.KiCadDesignTools.planning.fanout import geometry, product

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


def folder(root, name, rows, top="", bga="", balls=None, board=BOARD, pairs=()):
    d = os.path.join(root, name)
    os.makedirs(d)
    cells = [r.split() for r in rows]
    ncol, nrow = len(cells[0]), len(cells)
    pads = [{"ref": "U1", "num": "%s%d" % ("ABCD"[r], c + 1), "net": net, "layers": ["L1"], "r": 0.15,
             "pos": [round(20 + (c - (ncol - 1) / 2) * P, 4), round(20 + (r - (nrow - 1) / 2) * P, 4)]}
            for r, row in enumerate(cells) for c, net in enumerate(row) if net != "."]
    hx, hy = ((ncol - 1) / 2 + 2) * P, ((nrow - 1) / 2 + 2) * P
    geo = {"pads": pads, "rules": {"area_values": {"BGA_MCU": {"w": 0.09, "w_max": 0.1016, "clr": 0.09, "via": [0.30, 0.15]}},
                                   "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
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
    d = folder(root, "mesh", MESH, bga='[[bga.U1.plane]]\nnets = ["GND"]\nmesh = true\n', balls=balls)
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
    d = folder(root, "mesh_via", MESH, bga='[[bga.U1.plane]]\nnets = ["GND"]\nmesh = true\nper_via = 4\n', balls=balls)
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
                              ("beside", {"C2": lead("L4", [[1, 1], [1, 0], [1, -1]], "N", [1, 2])}, [0.09, 0.2])):
        d = folder(root, "width_" + name, WIDTH, bga=track, balls=dict(base, **extra))
        code, prod, _ = geometry.run(d, quiet=True)
        G = prod["bga"]["U1"]
        w = sorted({x for t in G["tracks"] if t["role"] == "lead" and t["ball"] == "B3" for x in t["w"]})
        need("width %s" % name, (code, G["problems"], w), (0, [], want))
        said.append("width %s: %s" % (name, "/".join("%g" % x for x in w)))
    return "issue 161: " + "; ".join(said) + "; " + issue167(root, bad) + "; " + issue169(root, bad)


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
SPACE69_ENDS = {"none": 0.18, "0.1016": 0.1916, "0.11": 0.2, "0.12": 0.21, "0.127": 0.217, "0.15": 0.18, "0.2": 0.18}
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
                       bga='[[bga.U1.plane]]\nnets = ["GND"]\nmesh = true\n%s' % ("link = true\n" if link else ""), balls=balls)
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
    d = folder(root, "diag68", DIAG68, bga='[[bga.U1.plane]]\nnets = ["GND"]\nmesh = true\n',
               balls={"A3": lead("L1", [[2, 0]], "N"), "B3": lead("L1", [[3, 1]], "E")})
    code, prod, _ = geometry.run(d, quiet=True)
    G = prod["bga"]["U1"]
    diag = sorted(t["ball"] for t in G["tracks"] if t["role"] == "tie" and t["pts"][0][0] != t["pts"][-1][0] and t["pts"][0][1] != t["pts"][-1][1])
    need("one diagonal per site (#68)", (code, G["problems"], diag, G["mesh"]["GND"]),
         (0, [], ["A1-B2"], {"balls": 4, "pieces": 1, "largest": 4, "diagonals": 1, "ties": 5, "to_via": 0, "apart": {}}))
    said.append("#68: one diagonal through the middle site of a 2 x 2 GND block (%s)" % ", ".join(diag))
    return "issue 167: " + "; ".join(said)
