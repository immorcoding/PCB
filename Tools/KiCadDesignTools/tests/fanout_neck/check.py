"""Regression benchmark for issue 196: the supplies' copper blocks under a BGA (planning/fanout/neck.py), the
one-sided power channel (data.py, model.py, product.py), the widest way out as the geometry step's self-check item and
the fan-out check's item `neck`, and the fill (fill.py) that keeps to both.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_neck.check

Self-contained: small arrays written to a temp folder; pitch 0.65, pads 0.30, the rule area's values track 0.09,
clearance 0.09, via 0.30 / 0.15, hole to copper 0.2, so a hole round another net's via is max(0.15 + 0.09, 0.075 + 0.2)
= 0.275 (from the rule values, not written in the tool). Ball (c, r) is "<row letter><c + 1>", a via site (i, j) the
cell corner between columns i - 1, i and rows j - 1, j; the field's edge is the rectangle through the outermost row of
via sites. Nothing is written into the repository.

1. WIDTHS (8 x 7 array, all GND but VA at C6; VA's via at site (6, 3); its block the whole field; GND vias by hand,
   neck.judge):
     both    GND vias on every site of rows j = 2 and 5 (i = 1 .. 7): VA's via sits in a channel whose two rows of
             sites (j = 3, 4) are empty: 3 pitches between the vias, 1.95 - 2 x 0.275 = 1.3 + 0.65 - 0.55 = 1.40
     one     rows j = 2 and 4: one row of sites empty, 1.3 - 0.55 = 0.75
     ring    the eight sites round VA's via: out between two vias one pitch apart, 0.65 - 0.55 = 0.10
     gap     no via; VA's block two rectangles (one strip 1.3 high along row j = 3 from beyond the west edge to i = 7,
             cut in two at i = 4: the cut is no edge), VB's block above it and VC's below, each sharing an edge with
             it, gap 0.2: VA keeps 0.1 off each, 1.3 - 0.2 = 1.10
2. ONE_SIDE refused: row D (8 x 7, D2-D7) one_side for VA with a GND ball above it pinned to its SE site and one below
   pinned to its NE site (both on the channel's sides, plane balls of no [[plane]] entry: each needs its via there):
   data refused (exit 2) naming the channel and both balls.
3. ONE_SIDE solved (tests/fanout's 8 x 8 with row D one_side for VA instead of closed, row G closed): the product
   check passes (no channel with other nets' vias on both sides), 18 / 18 out, no shared via (VA's balls take their
   own row of sites south of the channel), the S side free (only VA's vias there), and the record lists no ball left
   beside it.
4. FILL (6 x 6, GND but VA at C3 with its via at (2, 2); VA's block a strip 1.3 high along site row 2 from beyond the
   west edge to i = 3, neck 0.6; row D2-D5 one_side for VA, the assignment's free side S; GND [[plane]] fill = true):
   (1, 2) between VA's via and the edge is not filled (`neck`: VA would keep 0.65 - 0.275 = 0.375 beside it); the S
   side (j = 4) not (`channel`); (1, 1) and (1, 3) on the strip's two edges are filled (VA keeps 1.3 - 2 x 0.275 =
   0.75 between them); the geometry step draws it with no finding and gives VA 0.75.
5. CHECK (tests/fanout_check's 5 x 5 board, VA's two vias at (4, 2) and (4, 4); VA's block two strips 0.65 high
   round them from x = 0.65 to beyond the east edge, `rects`): each via 0.65 (the strip), so neck 0.6 passes and neck
   0.7 fails the item `neck` with both vias listed (least 0.65).
6. TRACKS (issue 196 follow-up; WIDTHS' "one", VA's strip between the GND rows j = 2 and 4, on the board's power
   layer L5): a track of S1 (0.09, so a strip of 0.045 + 0.09 = 0.135 each side) along site row j = 3 + 0.2 mm from
   beyond the west edge to beyond the east one, on L5: the lattice line through VA's via (row 3) keeps 0.2 - 0.135 =
   0.065 to it, so VA's way out is 2 x 0.065 = 0.13 (the strip south of the track is 0.65 - 0.275 + 0.065 = 0.44 wide,
   but the lattice counts it on row 3's line, neck.py's docstring), and the record lists the track; the same track on
   L3 changes nothing (0.75, no track listed).
7. CLOSED (issue 196 follow-up, the model; 6 x 6, VB at C1 a [[track]] supply that may leave on L3 only, VA's block on
   L3 a band 1.6 high round row C from beyond the west edge to x = 0.5; GND along row A and column 6): every lattice edge of L3 in the band or nearer than a
   track's room to it is closed (data.py `_block_edges`), so VB has no way out (left, the product lists the closed
   edges); with VB pinned to L3 the block is left open (`open`: VA L3, pinned VB) and VB leaves west through it.
8. CHECK with a track (5.'s board, VA's block on L3, neck 0.6): a 0.09 track of S7 on L3 along the top edge of VA's
   first strip (y = 0, x 1.3 .. 3.0): its copper is in the block, the strip's lattice line (y = -0.325) keeps 0.325 -
   0.135 = 0.19 to it, so 0.38; the item `neck` fails (least 0.38) and names the track.
9. GUARD (issue 213; 6 x 6 with GND at A1 A6 B1 B2 C1 C2 F1 F6 and VA at C3, each GND ball a via of its own (no
   [[plane]] entry); VA's block a strip 1.3 high along site row 2 from beyond the west edge to i = 3, margin 0.3 (so
   VA's via is on the strip's middle row): the pinch pairs (neck.pinches) hold VA's site (2, 2) with a via at (1, 2)
   (0.65 - 0.275 = 0.375 each side of it); solved without `neck` a GND via lands at (2, 3) beside VA's via and its way
   out is 0.369 (judged afterwards with neck 0.6); solved with `neck = 0.6` at least 0.6, no ball left or without a
   via, and the guard's record (`neck_rounds`) ends clean.
10. BY BALL (issue 204; since issue 259 the only way, the key neck_by gone): byball's docstring (0.369 own, 0.75 per ball; 0.10 apart).
And without the new keys nothing changes: the other fan-out benchmarks' expected numbers (tests/fanout,
fanout_geom, fanout_fill, fanout_check, fanout_caps, fanout_wide) are the ones before issue 196.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import json, os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, fill, geometry, neck, product

P_ = 0.65
BOARD = """[board]
name = "neck"
[layers]
roles = ["signal", "ground", "signal", "signal", "power", "signal"]
[power]
ground = "GND"
nets = ["VA", "VB", "VC"]
"""
FAN = 'geo = "geo.json"\n[bga.U1]\nbone = 0.254\ntie = 0.254\nstub = 0.3\n%s'
ROWS = "ABCDEFGH"


def folder(root, name, rows, bga="", balls=None, channels=None):
    """A folder with a hand-written assignment (as tests/fanout_geom/prefs.py, more rows)."""
    d = os.path.join(root, name)
    os.makedirs(d)
    cells = [r.split() for r in rows]
    ncol, nrow = len(cells[0]), len(cells)
    pads = [{"ref": "U1", "num": "%s%d" % (ROWS[r], c + 1), "layers": ["L1"], "r": 0.15, "net": net,
             "pos": [round(20 + (c - (ncol - 1) / 2) * P_, 4), round(20 + (r - (nrow - 1) / 2) * P_, 4)]}
            for r, row in enumerate(cells) for c, net in enumerate(row) if net != "."]
    hx, hy = ((ncol - 1) / 2 + 2) * P_, ((nrow - 1) / 2 + 2) * P_
    geo = {"pads": pads, "rules": {"area_values": {"BGA_MCU": {"w": 0.09, "w_max": 0.1016, "clr": 0.09, "via": [0.30, 0.15]}},
                                   "hole_clr": 0.2, "extend": 0.3, "min_seg": 0.1},
           "areas": {"BGA_MCU": {"rect": [round(20 - hx, 4), round(20 - hy, 4), round(20 + hx, 4), round(20 + hy, 4)]}}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(FAN % bga)
    B = {p["num"]: {"via": None, "layer": None, "nodes": None, "exit": None} for p in pads}
    for n, d_ in (balls or {}).items():
        B[n].update(d_)
    D = {"balls": B, "no_via": [], "crossings": [], "pairs": []}
    if channels is not None:
        D["channels"] = channels
    json.dump({"tool": "planning.fanout.assign", "version": product.VERSION, "bga": {"U1": D}},
              open(os.path.join(d, "fan_assign.json"), "w", encoding="utf-8"))
    return d


def widths(root, bad, said):
    grid = ["GND " * 8] * 7
    grid = [r.split() for r in grid]
    grid[2][5] = "VA"
    rows = [" ".join(r) for r in grid]
    whole = '[[bga.U1.block]]\nnet = "VA"\nrect = [-9, -9, 9, 9]\nneck = 0.6\n'
    d = folder(root, "widths", rows, bga=whole)
    P = data.load(d)
    B = P.bgas["U1"]
    R = neck.keep_of(B)
    va = [(B.site_xy(6, 3), "VA", R, "VA C6")]
    g = lambda sites: [(B.site_xy(*s), "GND", R, "GND %s" % list(s)) for s in sites]
    got = {}
    for name, sites in (("both", [(i, j) for i in range(1, 8) for j in (2, 5)]),
                        ("one", [(i, j) for i in range(1, 8) for j in (2, 4)]),
                        ("ring", [(6 + di, 3 + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj])):
        r = neck.judge(B, B.regions, B.necks, va + g(sites), B.rules["via"] / 2)[0]
        got[name] = r["least"]
    if (got["both"], got["one"], got["ring"]) != (1.4, 0.75, 0.1):
        bad.append("widths both / one / ring: %r, by hand 1.40 / 0.75 / 0.10" % got)
    # the gap: VA's strip (rows j = 2 .. 4 of sites, 1.3 high) in two pieces, VB above, VC below, gap 0.2
    y2, y4 = B.site_xy(0, 2)[1], B.site_xy(0, 4)[1]
    xc, x7 = B.site_xy(4, 0)[0], B.site_xy(7, 0)[0]
    blocks = ('[[bga.U1.block]]\nnet = "VA"\nrects = [[-9, %g, %g, %g], [%g, %g, %g, %g]]\ngap = 0.2\nneck = 0.6\n'
              '[[bga.U1.block]]\nnet = "VB"\nrect = [-9, -9, 9, %g]\ngap = 0.2\n'
              '[[bga.U1.block]]\nnet = "VC"\nrect = [-9, %g, 9, 9]\ngap = 0.2\n') % (y2, xc, y4, xc, y2, x7, y4, y2, y4)
    d = folder(root, "gap", rows, bga=blocks)
    P = data.load(d)
    B = P.bgas["U1"]
    r = [x for x in neck.judge(B, B.regions, B.necks, va, B.rules["via"] / 2) if x["net"] == "VA"][0]
    got["gap"] = r["least"]
    if r["least"] != 1.1:
        bad.append("gap: %r, by hand 1.10 (%r)" % (r["least"], r))
    said.append("widths %.2f / %.2f / %.2f, gap %.2f" % (got["both"], got["one"], got["ring"], got["gap"]))


def tracks(root, bad, said):
    """6. TRACKS."""
    grid = [r.split() for r in ["GND " * 8] * 7]
    grid[2][5] = "VA"
    d = folder(root, "tracks", [" ".join(r) for r in grid], bga='[[bga.U1.block]]\nnet = "VA"\nrect = [-9, -9, 9, 9]\nneck = 0.6\n')
    B = data.load(d).bgas["U1"]
    R = neck.keep_of(B)
    vias = [(B.site_xy(6, 3), "VA", R, "VA C6")] + [(B.site_xy(i, j), "GND", R, "GND") for i in range(1, 8) for j in (2, 4)]
    y = B.site_xy(0, 3)[1] + 0.2
    got = []
    for L in ("L5", "L3"):
        t = [neck.track((-9.0, y), (9.0, y), "S1", L, 0.09, B.rules["clearance"], "track of S1")]
        r = neck.judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, tracks=t)[0]
        got.append((r["least"], r["tracks"]))
    if got != [(0.13, ["track of S1"]), (0.75, [])]:
        bad.append("tracks: %r, by hand [(0.13, [track of S1]), (0.75, [])]" % got)
    said.append("tracks: on L5 %.2f, on L3 %.2f" % (got[0][0], got[1][0]))


def closed(root, bad, said):
    """7. CLOSED."""
    from Tools.KiCadDesignTools.planning.fanout import assign
    grid = [r.split() for r in [". " * 6] * 6]
    grid[2][0] = "VB"
    for r, c in [(0, c) for c in range(6)] + [(r, 5) for r in range(6)]:
        grid[r][c] = "GND"
    rows = [" ".join(r) for r in grid]
    probe = folder(root, "closed_probe", rows)
    B = data.load(probe).bgas["U1"]
    yc = B.xy(B.balls["C1"].c, B.balls["C1"].r)[1]
    base = ('[[bga.U1.track]]\nnets = ["VB"]\nlayers = ["L3"]\n'
            '[[bga.U1.block]]\nnet = "VA"\nlayer = "L3"\nrect = [-9, %g, 0.5, %g]\n') % (yc - 0.8, yc + 0.8)
    got = []
    for name, pin in (("closed", ""), ("closed_pin", '[[pin]]\nbga = "U1"\nballs = ["C1"]\nlayer = "L3"\n')):
        d = folder(root, name, rows, bga=base)
        with open(os.path.join(d, "fan.toml"), "a", encoding="utf-8") as f:
            f.write(pin)
        code, prod, _ = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        Q = D.get("blocks_closed") or {}
        vb = D["balls"]["C1"]
        got.append((vb["layer"], (vb.get("exit") or {}).get("side"), Q.get("edges", {}).get("L3", 0) > 0,
                    [(o["net"], o["layer"], o["pinned"]) for o in Q.get("open", [])]))
    if got[0][:3] != (None, None, True) or got[0][3] or got[1][:2] != ("L3", "W") or got[1][3] != [("VA", "L3", ["C1"])]:
        bad.append("closed: %r, by hand [(None, None, True, []), (L3, W, False, [(VA, L3, [C1])])]" % got)
    said.append("closed: VB left in the band, pinned out %s through it" % got[1][1])


def refused(root, bad, said):
    grid = [r.split() for r in ["GND " * 8] * 7]
    for c in range(8):
        grid[3][c] = "."
    grid[2][1] = "VA"
    rows = [" ".join(r) for r in grid]
    fan = ('[[bga.U1.channel]]\nfrom = "D2"\nto = "D7"\nmode = "one_side"\nnet = "VA"\n'
           '[[pin]]\nbga = "U1"\nballs = ["C4"]\nsite = "SE"\n[[pin]]\nbga = "U1"\nballs = ["E5"]\nsite = "NE"\n')
    d = folder(root, "refused", rows, bga=fan)
    try:
        data.load(d)
        bad.append("one_side with balls that need both sides was accepted")
    except data.FanError as e:
        t = str(e)
        if not all(k in t for k in ("D2-D7", "one_side", "N side C4", "S side E5")):
            bad.append("one_side refused, but the text does not name the channel and both balls: %s" % t)
    said.append("one_side needed on both sides refused")


def solved(root, bad, said):
    from Tools.KiCadDesignTools.planning.fanout import assign
    from Tools.KiCadDesignTools.tests.fanout import check as fan_bench
    ch = ('[[bga.U1.channel]]\nfrom = "D1"\nto = "D8"\nmode = "one_side"\nnet = "VA"\n'
          '[[bga.U1.channel]]\nfrom = "G1"\nto = "G8"\n')
    code, prod, problems = assign.run(fan_bench.folder(root, "one_side", channels=ch), quiet=True)
    D = prod["bga"]["U1"]
    c = D["channels"][0]
    T = D["totals"]
    got = (code, problems, T["out"], T["left"], T["shared"], c["mode"], c["net"], c["free"], c["held"]["S"], c["left_beside"])
    if got != (0, [], 18, 0, 0, "one_side", "VA", "S", [], []):
        bad.append("one_side solved: %r, by hand (0, [], 18, 0, 0, one_side, VA, S, [], [])" % (got,))
    said.append("one_side solved: free %s, %d out, shared %d" % (c["free"], T["out"], T["shared"]))


def filled(root, bad, said):
    grid = [r.split() for r in ["GND " * 6] * 6]
    grid[2][2] = "VA"
    rows = [" ".join(r) for r in grid]
    probe = folder(root, "fill_probe", rows)
    B = data.load(probe).bgas["U1"]
    y1, y3, x3 = B.site_xy(0, 1)[1], B.site_xy(0, 3)[1], B.site_xy(3, 0)[0]
    fan = ('[[bga.U1.plane]]\nnets = ["GND"]\nown_via = "all"\nfill = true\n'
           '[[bga.U1.block]]\nnet = "VA"\nrect = [-9, %g, %g, %g]\nneck = 0.6\n'
           '[[bga.U1.channel]]\nfrom = "D2"\nto = "D5"\nmode = "one_side"\nnet = "VA"\n') % (y1, x3, y3)
    chans = [{"from": "D2", "to": "D5", "mode": "one_side", "net": "VA", "free": "S"}]
    d = folder(root, "fill", rows, bga=fan, balls={"C3": {"via": {"site": [2, 2]}}}, channels=chans)
    path = os.path.join(d, "fan_assign.json")
    A = json.load(open(path, encoding="utf-8"))
    P = data.load(d)
    fill.apply(P, A)
    neck.apply(P, A)
    json.dump(A, open(path, "w", encoding="utf-8"))
    F = A["bga"]["U1"]["fill"]
    why = {tuple(x["site"]): x["why"] for x in F["not"]}
    sites = {tuple(v["site"]) for v in F["vias"]}
    S = [(i, 4) for i in range(1, 6)]
    got = (why.get((1, 2)), sorted({why.get(q) for q in S}, key=str), (1, 1) in sites, (1, 3) in sites, A["bga"]["U1"]["power"][0]["least"])
    if got != ("neck", ["channel"], True, True, 0.75):
        bad.append("fill: %r, by hand (neck, [channel], True, True, 0.75)" % (got,))
    code, prod, _ = geometry.run(d, quiet=True, write=False)
    G = prod["bga"]["U1"]
    if (code, G["problems"], G["power"][0]["least"]) != (0, [], 0.75):
        bad.append("fill: geometry %r, by hand (0, [], 0.75)" % ((code, G["problems"], G["power"][0]["least"]),))
    said.append("fill: (1, 2) neck, S side channel, VA 0.75")


def guard(root, bad, said):
    """9. GUARD."""
    from Tools.KiCadDesignTools.planning.fanout import assign
    rows = ["GND . . . . GND", "GND GND . . . .", "GND GND VA . . .", ". . . . . .", ". . . . . .", "GND . . . . GND"]
    probe = folder(root, "guard_probe", rows)
    B = data.load(probe).bgas["U1"]
    y1, y3, x3 = B.site_xy(0, 1)[1], B.site_xy(0, 3)[1], B.site_xy(3, 0)[0]
    blk = '[[bga.U1.block]]\nnet = "VA"\nrect = [-9, %g, %g, %g]\ngap = 0.0\nmargin = 0.3\n' % (y1, x3, y3)   # gap: a block of issue 196
    got = {}
    for name, nk in (("guard_off", ""), ("guard_on", "neck = 0.6\n")):
        d = folder(root, name, rows, bga=blk + nk)
        code, prod, _ = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        P = data.load(d)
        B = P.bgas["U1"]
        R = neck.keep_of(B)
        vias = [(tuple(v["pos"]), v["net"], R, v["net"]) for v in D["vias"]]
        r = neck.judge(B, B.regions, {k: 0.6 for k in B.regions if k[0] == "VA"}, vias, B.rules["via"] / 2)[0]
        got[name] = (r["least"], len(D.get("no_via", [])) + len(D.get("left", [])), [len(x["found"]) for x in D.get("neck_rounds", [])])
        if name == "guard_on":
            pairs = neck.pinches(B)
    if not (got["guard_off"][0] < 0.6 and got["guard_on"][0] >= 0.6 and got["guard_on"][1] == 0 and got["guard_on"][2][-1:] == [0]
            and (1, 2) in pairs.get(("VA", (2, 2)), [])):
        bad.append("guard: %r, pair (2, 2) / (1, 2) %s; by hand: off below 0.6, on >= 0.6 with no supply ball without a via, "
                   "the last round clean" % (got, (1, 2) in pairs.get(("VA", (2, 2)), [])))
    said.append("guard: without neck %.3f, with neck %.3f, rounds %s" % (got["guard_off"][0], got["guard_on"][0], got["guard_on"][2]))


def byball(root, bad, said):
    """10. BY BALL (issue 204; always since issue 259): 8 x 7, GND everywhere but VA at B6 and C6 (a [[plane]] entry
    with mesh = "lattice"); VA's block the whole field. C6's via at (6, 3) between the GND rows j = 2 and 4 (0.75 as
    WIDTHS' "one"); B6's via at (6, 1) with GND vias at (5, 0) (6, 0) (7, 0) (5, 1) (7, 1). In "joined" site (5, 2),
    a corner B6 and C6 share, is empty: B6's own via leaves only diagonally through it, between the GND vias at (5, 1)
    and (6, 2): 0.919 - 0.55 = 0.369, and the lattice joins B6 to C6's via, 0.75 per ball. In "apart" (5, 2) holds a
    GND via too: B6's via is ringed, 0.65 - 0.55 = 0.10, and it reaches no other via (per ball 0.10)."""
    grid = [r.split() for r in ["GND " * 8] * 7]
    grid[1][5] = grid[2][5] = "VA"
    rows = [" ".join(r) for r in grid]
    fan = ('[[bga.U1.plane]]\nnets = ["VA"]\nown_via = "all"\nmesh = "lattice"\n'
           '[[bga.U1.block]]\nnet = "VA"\nrect = [-9, -9, 9, 9]\nneck = 0.6\n')
    d = folder(root, "byball", rows)
    open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write('geo = "geo.json"\n' + fan + '[bga.U1]\nbone = 0.254\ntie = 0.254\nstub = 0.3\n')
    P = data.load(d)
    B = P.bgas["U1"]
    R = neck.keep_of(B)
    got = {}
    for name, free in (("joined", [(5, 2)]), ("apart", [])):
        gnd = [(i, j) for i in range(1, 8) for j in (2, 4) if (i, j) not in free] + [(5, 1), (7, 1), (5, 0), (6, 0), (7, 0)]
        site_net = {s: "GND" for s in gnd}
        site_net.update({(6, 3): "VA", (6, 1): "VA"})
        vias = [(B.site_xy(*s), n, R, "%s %s" % (n, list(s))) for s, n in sorted(site_net.items())]
        groups = neck.ball_groups(B, site_net, {"B6": (6, 1), "C6": (6, 3)})
        r = [x for x in neck.judge(B, B.regions, B.necks, vias, B.rules["via"] / 2, groups=groups) if x["net"] == "VA"][0]
        got[name] = (len(groups["VA"]["B6"]), r["values"]["VA [6, 1]"], r["ball_values"]["B6"], r["ball_values"]["C6"])
    j, a = got["joined"], got["apart"]
    if not (j[0] == 2 and j[2] == j[3] >= 0.75 - 1e-9 and j[1] < j[2] and a[0] == 1 and a[2] == a[1]):
        bad.append("by ball: joined %r, apart %r (want: B6 reaches 2 vias and counts C6's, its own narrower; apart only its own)" % (j, a))
    said.append("by ball: B6 own %.3f, per ball %.3f through C6's via; apart %.3f" % (j[1], j[2], a[2]))


def board(root, bad, said):
    from Tools.KiCadDesignTools.tests.fanout_check import check as cb
    import contextlib, io
    from Tools.KiCadDesignTools.planning.fanout import check
    got = []
    for nk in (0.6, 0.7):
        fan = ('[bga.U1]\n[[bga.U1.block]]\nnet = "VA"\nrects = [[0.65, -0.65, 3.0, 0.0], [0.65, 0.65, 3.0, 1.3]]\nneck = %g\n' % nk)
        d = cb.write(os.path.join(root, "board%g" % nk), cb.design(), fan=fan)
        with contextlib.redirect_stdout(io.StringIO()):
            res = check.run(d)
        R = res["bga"]["U1"] if "bga" in res else res[1]["bga"]["U1"]
        f = R["fail"].get("neck")
        got.append((R["power"][0]["least"], R["power"][0]["vias"], len(f), f[0]["below"] if f else 0))
    if got != [(0.65, 2, 0, 0), (0.65, 2, 1, 2)]:
        bad.append("check: %r, by hand [(0.65, 2, 0, 0), (0.65, 2, 1, 2)]" % got)
    # 8. the same board, VA's block on L3, with a track of S7 on L3 along the strip's top edge (issue 196 follow-up)
    fan = '[bga.U1]\n[[bga.U1.block]]\nnet = "VA"\nlayer = "L3"\nrects = [[0.65, -0.65, 3.0, 0.0], [0.65, 0.65, 3.0, 1.3]]\nneck = 0.6\n'
    dd = cb.design()
    dd = dict(dd, tracks=dd["tracks"] + [("S7", "L3", [(1.3, 0.0), (3.0, 0.0)])])
    d = cb.write(os.path.join(root, "board_track"), dd, fan=fan)
    with contextlib.redirect_stdout(io.StringIO()):
        res = check.run(d)
    R = res["bga"]["U1"] if "bga" in res else res[1]["bga"]["U1"]
    f = R["fail"].get("neck")
    t8 = (R["power"][0]["least"], len(f), [x for x in (f[0]["tracks"] if f else []) if "S7" in x] != [])
    if t8 != (0.38, 1, True):
        bad.append("check with a track: %r, by hand (0.38, 1, True)" % (t8,))
    said.append("check: 0.65, neck 0.6 passes, 0.7 fails; with a track in the block %.2f, fails" % t8[0])


def main():
    tmp = tempfile.mkdtemp(prefix="fanout_neck_")
    bad, said = [], []
    try:
        for step in (widths, tracks, closed, refused, filled, board, solved, guard, byball):
            try:
                step(tmp, bad, said)
            except Exception as e:                           # a step that breaks is a finding, the others still run
                import traceback
                bad.append("%s: %s\n%s" % (step.__name__, e, traceback.format_exc()))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        print("FAIL fanout_neck: %d finding(s)" % len(bad))
        print("\n".join(bad))
        return 1
    print("OK fanout_neck: " + "; ".join(said))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
