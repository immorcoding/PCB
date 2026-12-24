"""The hand-made states of tests/fanout_frozen (issue 299, the review of PR #306): one rule each between level 1's frozen
tracks (pairs, must signals) and a model after it, run in the solver's Python on tiny arrays. argv[1]: an empty folder. Prints one JSON line
{case: {"said": text, "bad": [what is wrong]}}; check.py's docstring says what each case asks."""
import collections, json, os, sys, types

from Tools.KiCadDesignTools.planning.fanout import data, lanes, model
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_width import check as width

HEAD = '[solve]\ntime = 10\n%s[bga.U1]\nlayers = %s\noutward = false\n'
PAIR = syn.BOARD + '[[pairs.group]]\nname = "d"\nbases = ["D"]\n'
LIMIT = 10.0


def low(*nets):
    return "[bga.U1.low]\nnets = [%s]\n" % ", ".join('"%s"' % n for n in nets)


def group(nets, layers, sides):
    return '[[group]]\nname = "all"\nbga = "U1"\nnets = %s\nlayers = %s\nsides = %s\n' % tuple(json.dumps(x) for x in (nets, layers, sides))


def load(root, name, rows, text, board=syn.BOARD, wide=False):
    d = width.folder(root, name, rows, text, board=board) if wide else syn.folder(root, name, rows, text, {}, board)
    P = data.load(d)
    B = P.bgas["U1"]
    B.cap_fix = B.cap_cands = B._small = B._frozen = B._fix1 = None
    B._cell_lim, B._via_need, B._path_ban = {}, set(), []
    B._lows = B._low_names = [b.name for b in B.balls.values() if b.kind == "low"]
    return P, B, {b.net: b.name for b in B.balls.values() if b.net}


def kinds(B, kind):
    for n in B._lows:
        B.balls[n].kind = kind


def frozen(B, balls, **kw):
    """A frozen record by hand: balls {ball: (site, layer, nodes)}."""
    F = {"balls": {}, "flow": {}, "load": {}, "who": {}, "pad_nodes": set(), "lone": {}, "vias": {}, "closed": set(), "bend": set(),
         "units": {}, "side": {}}
    for n, (site, L, nodes) in balls.items():
        F["balls"][n] = {"site": site, "layer": L, "nodes": nodes, "k": 1}
        if site is not None:
            F["vias"][site] = B.balls[n].net
        if nodes:
            f = F["flow"].setdefault(L, {"use": {}, "start": {}, "end": {}})
            f["start"][nodes[0]] = f["start"].get(nodes[0], 0) + 1
            f["end"][nodes[-1]] = f["end"].get(nodes[-1], 0) + 1
            for a, b in zip(nodes, nodes[1:]):
                f["use"][a, b] = f["use"].get((a, b), 0) + 1
                e = (min(a, b), max(a, b))
                F["load"].setdefault(L, {})[e] = F["load"].get(L, {}).get(e, 0) + 1
                F["who"].setdefault(L, {}).setdefault(e, []).append(n)
            if L == B.pad_layer:
                F["pad_nodes"] |= set(nodes)
    F.update(kw)
    return F


def freeze(P, B, one):
    """Level 1 as solved and frozen, the low-priority balls low again after it."""
    kinds(B, "nc")
    raw1, rec1 = model._level_one(P, B, "never", LIMIT, False)
    model._freeze(P, B, raw1, rec1, one)
    kinds(B, "low")
    return raw1


# ---------------------------------------------------------------------------------------------------- the cases
MUST_X = '[[bga.U1.width]]\nnets = ["X"]\nwidth = 0.254\nmust = true\n'


def must(root, bad):
    said = []
    for name, rows, want in (("one", "A Q1 Q2\nB X Q3\nC Q4 Q5\n", 4), ("two", "A Q1 Q2\nB X X\nC Q3 Q4\n", 2)):
        nets = [w for w in rows.split() if w.startswith("Q")]
        P, B, at = load(root, "must_" + name, rows, HEAD % ("", '["L4"]') + MUST_X +
                        group(["X", "Q*"], ["L4"], ["N"]) + low(*nets), wide=True)
        xs = [n for n, b in B.balls.items() if b.net == "X"]
        raw1 = freeze(P, B, xs)
        r, i = model.assign(P, B, 1, set(), LIMIT, True, None, {"balls": {n: raw1.get(n) for n in xs}, "ties": [], "coupled": []})
        out = None if r is None else sum(1 for n in B._lows if (r.get(n) or {}).get("layer"))
        said.append("%s X: %s of %d low-priority balls out" % (name, out, len(B._lows)))
        if out != want:
            bad.append("%s must signal(s): %s low-priority balls out (want %d), status %s" % (name, out, want, i.get("status")))
    return "; ".join(said)


def shut_in(root):
    """Q1 on the pad layer inside the lone way of a frozen pair, Q2 free."""
    P, B, at = load(root, "shut%d" % len(os.listdir(root)), "A - - - - -\nB - Q1 - Q2 -\nC - - - - -\nD D_P D_N - - -\n",
                    HEAD % ("", '["L1", "L4"]') + low("Q1", "Q2"), board=PAIR)
    p, n = B.pairs[0]
    pad = B.pad_layer
    B._frozen = frozen(B, {p: (None, pad, None), n: (None, pad, None)}, lone={pad: {tuple(c) for c in B.balls[at["Q1"]].corners()}})
    B._frozen["flow"][pad] = {"use": {}, "start": {}, "end": {}}
    return P, B, at, {x: {"site": None, "layer": pad} for x in (at["Q1"], at["Q2"], p, n)}


def crossers(root, bad):
    P, B, at, raw = shut_in(root)
    kinds(B, "nc")
    got = model._pad_crossers(P, B, raw, [])
    if got != [at["Q1"]]:
        bad.append("inside a frozen pair's lone way: %s (want %s)" % (got, [at["Q1"]]))
    # behind a frozen track from rim to rim (by hand), its own side beyond it: the count before the parts itself has no way
    # for it on the pad layer (the side rule; before it the count had one, and only the via need below found the ball)
    P, B, at = load(root, "behind", "A S1 - - - -\nB - - - - -\nC - - Q1 - -\nD - - - - -\n",
                    HEAD % ("", '["L1", "L4"]') + group(["Q1"], ["L1", "L4"], ["N"]) + low("Q1"))
    pad = B.pad_layer
    B._frozen = frozen(B, {at["S1"]: (None, pad, [(c, 1) for c in range(0, B.ncol + 1)])})
    s1, q1, on = at["S1"], at["Q1"], {"site": None, "layer": pad}
    count = lambda **held: model.assign(P, B, 1, set(), LIMIT, True, None, {"balls": {s1: on, **held}, "ties": [], "coupled": [], "pre": True})[0]
    r, r_free = count(**{q1: on}), count()
    if r is not None:
        bad.append("behind a frozen track: the count before the parts has %s out on the pad layer" % q1)
    if ((r_free or {}).get(q1) or {}).get("layer") != "L4":
        bad.append("behind a frozen track: %s by %s in the count before the parts (want L4)" % (q1, (r_free or {}).get(q1)))
    return "in a lone way %s, behind a track the count itself takes %s by a via" % (got, q1)


def need(root, bad):
    P, B, at, raw = shut_in(root)
    kinds(B, "nc")
    P.solve["unknown"] = "go"
    try:
        got = model._need_sites(P, B, 1, LIMIT, set(), None, raw, [], [at["Q2"]])
    except data.FanError as e:
        bad.append("a question stopped the step: %s" % str(e)[:200])
        return ""
    if got != {}:
        bad.append("an answer although Q1 cannot be held: %s" % got)
    return "no solution, no stop"


def closed(root, bad):
    P, B, at = load(root, "closed", "A - - - -\nB - X - -\nC - - - -\n", HEAD % ("", '["L4"]') + MUST_X, wide=True)
    x = at["X"]
    raw1 = freeze(P, B, [x])
    site = B._frozen["balls"][x]["site"]
    B.cap_fix = {"must": set(), "closed": {site: frozenset({"GND"})}, "layer": "L6", "blocked": set(), "over": {}, "by": {site: ["C7"]}}
    said = []
    for name, fixed in (("level 2", None), ("level 3", {"balls": {x: raw1[x]}, "ties": [], "coupled": []})):
        r, i = model.assign(P, B, 1, set(), LIMIT, True, None, fixed)
        text = i.get("clash") or ""
        if r is not None or not all(w in text for w in (x, "C7", str(list(site)))):
            bad.append("%s: status %s, clash %r (want none, naming %s, C7 and %s)" % (name, i.get("status"), text, x, list(site)))
        said.append(text)
    return said[0]


def track(root, bad):
    P, B, at = load(root, "track", "A - - - -\nB - VT S1 -\nC - - - -\n", HEAD % ("", '["L4"]') + '[[bga.U1.track]]\nnets = ["VT"]\nlayers = ["L4"]\n')
    vt = at["VT"]
    B._fix1 = {vt: {"site": None, "layer": None}}
    placed, _ = model.place(P, B, 1, LIMIT)
    r, i = model.assign(P, B, 1, set(placed), LIMIT, True, None)
    if placed or r is None:
        bad.append("a ball level 1 left: placed %s, then the count: status %s, %s" % (placed, i.get("status"), i.get("clash")))
    return "a ball level 1 left stays left"


def only(B, L, edges):
    """Every strip of layer L shut but `edges`."""
    keep = {(min(e), max(e)) for e in edges}
    B.block_edges = dict(getattr(B, "block_edges", None) or {}, **{L: {e for e in B.edges(L) if (min(e), max(e)) not in keep}})


def light(root, bad):
    # the pair D and the single signal S1, one way out for two tracks; S1's way to it is the shorter one
    P, B, at = load(root, "light", "A - - - - - -\nB - S1 - D_P D_N -\nC - - - - - -\n", HEAD % ("", '["L4"]') + 'sides = ["N"]\n', board=PAIR)
    L, s1, p, n = "L4", at["S1"], at["D_P"], at["D_N"]
    raw = {s1: {"site": [2, 1], "layer": L}, p: {"site": [4, 1], "layer": L}, n: {"site": [5, 1], "layer": L}}
    only(B, L, [((1, 0), (1, -1)), ((1, 0), (2, 0)), ((2, 0), (3, 0)), ((3, 0), (4, 0))])
    B.in_caps = {k: [2, 2, 2] for k in B.in_caps}
    said, say = [], model._say
    model._say = said.append
    try:
        rec = model._freeze(P, B, raw, {"assign": {"coupled": [[p, n]]}}, [s1, p, n])
        fz = B._frozen
        B._frozen = None
        only(B, L, [])                                       # nothing open at all: said, with the balls' names
        none = model._freeze(P, B, raw, {}, [s1, p, n])
    finally:
        model._say = say
    if rec["units"] != 1 or rec["lost"] != [s1] or sorted(fz["balls"]) != sorted([p, n]):
        bad.append("one way for the pair or a single signal that is decided again: %s, frozen %s" % (rec, sorted((fz or {"balls": ()})["balls"])))
    if none["lost"] != sorted([s1, p, n]) or B._frozen is not None or not all("%s (%s)" % (at[w], w) in said[-1] for w in ("S1", "D_P", "D_N")):
        bad.append("nothing gets out: %s, frozen %s, said %r" % (none, B._frozen, said[-1:]))
    return "the pair has the one way, not S1"


def jam(root, bad):
    P, B, at = load(root, "jam", "A - - - -\nB - X - -\nC - - - -\n", HEAD % ("", '["L4"]') + MUST_X, wide=True)
    x, L = at["X"], "L4"
    freeze(P, B, [x])
    r_ = B._frozen["balls"][x]
    q = r_["nodes"][0]
    keep, got = model.check_held, {}

    def spy(M, B_, named):
        got["M"] = M
        return keep(M, B_, named)
    model.check_held = spy
    try:
        model._route_layer(P, B, L, [], {r_["site"]}, dict(P.cost), [], jam={q: 0}, check=True)
    finally:
        model.check_held = keep
    M = got["M"]
    price = {i for i, u in enumerate(M.ub) if u == model.INF and M.obj[i] >= model.JAM_COST}
    row = next((r for r, c in zip(M.rows, M.cols) if c in price), None)
    paths = None if row is None else sum(k * M.lb[c] for r, c, k in zip(M.rows, M.cols, M.vals) if r == row and c not in price)
    B._cell_lim = {L: {q: 0}}
    M2 = model.Lp(P, "count")
    src = collections.defaultdict(list)
    f, _, _ = model._flows(M2, B, L, [], src, lambda a, b: (3, []), dict(P.cost))
    n0 = len(M2.lo)
    model._cell_rows(M2, B, L, f, src, {}, [])
    count = sum(k * M2.lb[c] for r, c, k in zip(M2.rows, M2.cols, M2.vals) if r == n0)
    if paths != 2.0 or count != 2.0:
        bad.append("a frozen must signal of two tracks starts in the cell: the paths step counts %s, the count %s" % (paths, count))
    return "a frozen start counts its 2 tracks in both rows"


def unit_cell(root, bad):
    from Tools.KiCadDesignTools.planning.fanout import geometry
    P, B, at = load(root, "unit_cell", "A - - - - -\nB - D_P D_N - -\nC - - - - S1\nD - - - - -\n", HEAD % ("", '["L4"]') + 'sides = ["N"]\n',
                    board=PAIR)
    p, n, s1, L = at["D_P"], at["D_N"], at["S1"], "L4"
    raw = {p: {"site": [1, 1], "layer": L}, n: {"site": [3, 1], "layer": L}, s1: {"site": [4, 2], "layer": L}}
    got = model.route(P, B, raw)
    un, args = got[6].get(L), (P, B, L, raw, got[0][L], got[1][L], got[2], got[4], got[5])
    if got[3] or not un:
        bad.append("lost %s, units %s: the case asks nothing" % (got[3], un))
        return ""
    of_unit, of_s1 = tuple(un[p]["meet"]), tuple(got[2][s1])
    keep, own = geometry.draw_bga, {}

    def draw(P_, B_, D):                                     # both cells short at the wide pitch; at the pairs' own width: `own`
        cells = own["cells"] if D.get("pair_one", True) else [of_unit, of_s1]
        return {"problems": [{"kind": "cell", "layer": L, "text": "%s cell [%d, %d]: the bends do not fit" % (L, *q)} for q in cells]}
    geometry.draw_bga = draw
    try:
        for cells, want in (([], {of_s1}), ([of_unit], {of_s1, of_unit})):
            own["cells"] = cells
            jams = set(model.cell_jams(*args, un))
            if jams != want:
                bad.append("cells that do not draw at the pairs' own width %s: judged %s, want %s" % (cells, sorted(jams), sorted(want)))
    finally:
        geometry.draw_bga = keep
    return "a pair unit's cell counts only when it does not draw at the pair's own width"


def strips(root, bad):
    said = []
    for kind, more in (("via", ""), ("tie", "join_tie = true\n")):
        P, B, at = load(root, "strips_" + kind, "A - - - - -\nB VA - - - -\nC VA - - - -\nD - - S1 - -\n",
                        HEAD % ('small_first = "lanes"\n' + more, '["L1", "L4"]') +
                        '[[bga.U1.track]]\nballs = ["B1", "C1"]\nlayers = ["L4"]\nwidth = 0.2\nmust = true\njoin = "via"\n')
        free = lanes.Planner(P, B)
        if kind == "tie":
            free.tie_mode = "only"
        g = next(g for g in free.groups if len(g["balls"]) == 2)
        opts = [o for o in free._options(free.fresh(), g) if o["kind"] == kind]
        if not opts:
            bad.append("%s: no such join without a frozen track, the case asks nothing" % kind)
            continue
        e = tuple(map(tuple, opts[0]["strip"] if kind == "via" else opts[0]["tie"]))
        L = opts[0]["layer"] if kind == "via" else B.pad_layer
        B._frozen = frozen(B, {at["S1"]: (None, None, None)}, load={L: {(min(e), max(e)): 1}})
        pl = lanes.Planner(P, B)
        if kind == "tie":
            pl.tie_mode = "only"
        hit = [o for o in pl._options(pl.fresh(), g) if o["kind"] == kind and o["layer"] == opts[0]["layer"]
               and tuple(map(tuple, o["strip"] if kind == "via" else o["tie"])) == e]
        if hit:
            bad.append("%s: %d joins offered through a frozen track's strip %s" % (kind, len(hit), e))
        said.append("%s: %d ways of the join before, none through the frozen strip" % (kind, len(opts)))
    return "; ".join(said)


def conflict(root, bad):
    """_caps_loop with every solve replaced: a count that found nothing in its time starts no search."""
    names = ("assign", "cap_fix", "cap_refs", "_alone", "now")
    keep = {k: getattr(model, k) for k in names}
    calls, clock = [], [0.0]

    def run(status):
        del calls[:]
        clock[0] = 0.0
        chosen = list(range(30))

        def assign(*a, **k):
            calls.append(1)
            clock[0] += 60.0
            return None, {"status": status, "message": "test", "seconds": 60.0}
        P = types.SimpleNamespace(caps={"rounds": 1}, solve={"cap_time": 60, "lanes": "must", "time": 60}, share={"mode": "never"})
        B = types.SimpleNamespace(ref="U1", cap_fix=None, pairs=[], balls={}, _small=None, _lane_record=None)
        C = types.SimpleNamespace(cands=[{"type": 0, "cost": 0.0, "centre": (0.0, 0.0)} for _ in chosen], types=[{"weight": 1.0, "cands": chosen}])
        model.assign, model.cap_fix, model.cap_refs = assign, (lambda C_, ch: {}), (lambda C_, ch: {})
        model._alone, model.now = (lambda *a: {}), (lambda P_: clock[0])
        try:
            model._caps_loop(P, B, 1, 60.0, C, {}, {}, [], {}, {"out": 0, "status": 0, "seconds": 0.0}, 0.0, set(), [], set(), None, None, {},
                             {}, {}, None, chosen, set(), {}, {"count": None, "proven": False}, None, [])
        except data.FanError:
            pass
        finally:
            for k, v in keep.items():
                setattr(model, k, v)
        return len(calls)
    at_limit, proven = run(1), run(2)
    if at_limit > 5:
        bad.append("a count at its time limit started a search of %d counts" % at_limit)
    if proven > 10:
        bad.append("the search over 30 parts asked %d counts of 60 s, past any budget" % proven)
    return "at the time limit %d counts, no solution %d (budget)" % (at_limit, proven)


def second(root, bad):
    P, B, at = load(root, "second", "A - - - -\nB - S1 - -\nC - - - -\n", HEAD % ("", '["L4"]'))
    keep, asked = model._milp, []

    def wrong(obj, a, lo, hi, integ, lb, ub, options):       # a presolve that calls every model infeasible (K285)
        asked.append(options.get("presolve", True))
        if options.get("presolve", True):
            return None, None, None, 2, "The problem is infeasible. (test)", 0
        return keep(obj, a, lo, hi, integ, lb, ub, options)
    model._milp = wrong
    data.SAME_SOLVES.clear()                                 # (issue 311: not another case's answer)
    try:
        r, i = model._count_proven(P, B, 1, set(), LIMIT, None, None, "the count")
    except data.FanError as e:
        r, i = None, {"message": str(e)[:160]}
    finally:
        model._milp = keep
        data.SAME_SOLVES.clear()
    if not (r or {}).get(at["S1"], {}).get("layer") or asked != [True, False]:
        bad.append("a wrong \"infeasible\" of the presolve: %s, %s, presolve asked %s" % (r, (i or {}).get("message"), asked))
    return "a wrong \"infeasible\" is asked again without presolve and its solution used"


def wide_pair(root, bad):
    board = PAIR + '[[pairs.class]]\nname = "w"\nmatch = ["D_*"]\nlayers = ["L4"]\nwidth = 0.15\ngap = 0.15\n'
    P, B, at = load(root, "wide_pair", "A - - - - - -\nB - - - - - -\nC - - D_P D_N - -\nD - - - - - -\n", HEAD % ("", '["L4"]'), board=board)
    p, n = B.pairs[0]
    k = model.unit_tracks(B, model.unit_key(B.balls[p].cls, p))
    freeze(P, B, [p, n])
    most = max((B._frozen["load"].get("L4") or {0: 0}).values())
    if k < 3 or not B._frozen["units"]:
        bad.append("k %s, units %s: the case asks nothing" % (k, B._frozen["units"]))
    if most != k:
        bad.append("a pair of %s tracks a strip is frozen as %s" % (k, most))
    return "a pair of %d tracks a strip stays %d" % (k, most)


BESIDE = "A - - - - - - -\nB - - - - - - -\nC - - GND - GND - %s\nD - - - LX D_P D_N -\nE - - GND - GND - -\nF - - - - - - -\n"


def beside(root, bad):
    """plane_move = "all" beside a frozen pair (D, north on L4 along column 5): LX (D4, the pad layer alone) comes out only
    when C5's ground via leaves its corner for (5, 2), a flank of the pair's strip. room: the strip's other flank is empty
    and holds the pair beside one via; full: C7's ground via stands on it; no rows: full without the frozen tracks in
    the counts (the control). The back-off's count and level 3's batch, then the paths and the drawing."""
    from Tools.KiCadDesignTools.planning.fanout import product, window
    said, keep = {}, (model.PLANE_NEED_LIST, model.assign)
    for name, other, rows in (("room", "-", True), ("full", "GND", True), ("no rows", "GND", False)):
        P, B, _ = load(root, "beside_" + name.replace(" ", "_"), BESIDE % other, HEAD % ('plane_move = "all"\nunknown = "go"\n', '["L1", "L4"]') +
                       group(["D_P", "D_N"], ["L4"], ["N"]) + low("LX"), board=PAIR)
        p, n = B.pairs[0]
        lx = B._lows[0]
        sites = {"C3": [(3, 3)], "C5": [(4, 3), (5, 2)], "E3": [(3, 4)], "E5": [(4, 4)], **({"C7": [(6, 2)]} if other == "GND" else {})}
        B.balls[lx].layers = [B.pad_layer]
        for g, ss in sites.items():
            B.balls[g].sites = ss
        B.balls[p].sites, B.balls[n].sites = [(5, 3)], [(6, 3)]
        kinds(B, "nc")
        raw1, rec1 = model._level_one(P, B, "never", LIMIT, False)
        model._freeze(P, B, raw1, rec1, [p, n])
        fz = B._frozen
        if fz["balls"][p]["nodes"] != [(5, 2), (5, 1), (5, 0), (5, -1)] or not fz["units"]:
            bad.append("%s: the pair is laid elsewhere (%s), the case asks nothing" % (name, fz["balls"][p]))
            continue
        raw = {g: {"site": list(ss[0]), "layer": None} for g, ss in sites.items()}
        raw.update({x: {"site": list(fz["balls"][x]["site"]), "layer": "L4"} for x in (p, n)})
        rec = {"share": 1, "ties": [], "no_via": [], "left": 0, "place": {"status": 0, "seconds": 0.0, "vars": 0, "cons": 0},
               "assign": {"coupled": [], "status": 0, "message": "", "seconds": 0.0, "vars": 0, "cons": 0}}
        kept = {"placed": set(sites), "plan": None, "passes": [rec]}

        def without(P_, B_, *a, **k):
            B_._frozen = dict(fz, flow={}, lone={}, bend=set())
            try:
                return keep[1](P_, B_, *a, **k)
            finally:
                B_._frozen = fz
        model.PLANE_NEED_LIST = False
        model.assign = keep[1] if rows else without
        try:
            count = model._low_count(P, B, 1, LIMIT, set(sites), None, raw, [], retry=False)
            B._plane_moved, B._count_ref, B._plane_count_out = None, None, None
            kinds(B, "low")
            _, ctx = model.low_batch(P, B, raw, rec, kept, LIMIT, finish=False)
        finally:
            model.PLANE_NEED_LIST, model.assign = keep
        raw2 = {x: dict(r) for x, r in (ctx["raw2"] or {}).items()}
        got = {"count": sorted(count or []), "level 3": bool((raw2.get(lx) or {}).get("layer")), "C5": (raw2.get("C5") or {}).get("site")}
        try:
            laid = model.route(P, B, raw2, [], [])
            R = window.record(P, B, raw2, laid, [], [], rec, kept, None)
            D = product._build_bga(P, B, window.jsonable(R))
            P2 = data.load(P.dir, P.fan_path)
            m = window.measure(P2, "U1", R)
            got.update(unit=[r["unit"] for r in D["pairs"]], problems=[t for _, t, _ in m["problems"]] + D["crossings"], lost=m["lost"])
        except data.FanError as e:
            got["paths"] = str(e)[:200]
        said[name] = got
    r, f, w = (said.get(k) or {} for k in ("room", "full", "no rows"))
    if r.get("count") != ["D4"] or not r.get("level 3") or r.get("C5") != [5, 2] or r.get("unit") != [True] or r.get("problems") or r.get("lost"):
        bad.append("room: LX out by C5's via beside the pair, the pair a unit, clean: %s" % r)
    if f.get("count") or f.get("level 3") or f.get("C5") != [4, 3] or f.get("unit") != [True] or f.get("problems"):
        bad.append("full: C5's via stays and LX in, the pair a unit, clean: %s" % f)
    if not w.get("level 3") or w.get("C5") != [5, 2] or not (w.get("problems") or w.get("paths")):
        bad.append("no rows: the via takes the pair's room and the drawing shows it, else (full) shows nothing: %s" % w)
    return "C5's via beside the pair where it has room (LX out, clean), not where the strip is full (LX in); without the " \
           "frozen tracks in the counts it goes there: %s" % ((w.get("problems") or [w.get("paths")])[0])


def centre(root, bad):
    P, B, at = load(root, "centre", "A - - - - -\nB D_P D_N - - -\nC . . . . .\nD - - - - -\n", HEAD % ("", '["L4"]'), board=PAIR)
    p, n = at["D_P"], at["D_N"]
    pick = sorted(s for s in B.empty_sites if s[1] == 2 and not s[2])[:2]
    if len(pick) != 2 or not all(q in B.nodes("L4") for q in [s[:2] for s in pick]):
        bad.append("no two empty positions below the pair (%s): the case asks nothing" % sorted(B.empty_sites))
        return ""
    B._frozen = frozen(B, {b: (s, "L4", [(s[0], y) for y in range(2, -2, -1)]) for b, s in zip((p, n), pick)})
    clash = model._route_layer(P, B, "L4", [], set(pick), dict(P.cost), [], check=True)
    if clash:
        bad.append("a frozen track may not start on its own via's position: %s" % clash)
    return "a frozen pair starts at %s" % pick


def creep(root, bad):
    B = types.SimpleNamespace(balls={}, cap_fix=None, _frozen=None)
    M = model.Lp()
    a, b = M.var(), M.var()
    M.con([(a, 1.0), (b, -1.0)], -model.INF, -2e-6)          # a <= b - 2e-6, b <= a: bounds that creep, 500000 steps
    M.con([(b, 1.0), (a, -1.0)], -model.INF, 0.0)
    if not getattr(model, "CHECK_VISITS", None):
        bad.append("no limit on the row visits")
        return ""
    if model.check_held(M, B, {}) is not None:
        bad.append("a finding past the limit")
    return "bounds that creep: given up after %d visits a row" % model.CHECK_VISITS


def nothing(root, bad):
    said = []
    for name, rows, lock, want in (("no signal", "A GND GND Q1\nB GND Q2 GND\nC Q3 GND GND\n", False, 2),
                                   ("single signals", "A GND S1 Q1\nB GND Q2 S2\nC Q3 GND GND\n", True, 3)):
        P, B, at = load(root, "nothing_" + name[0], rows, HEAD % ("", '["L1", "L4"]') + low("Q1", "Q2", "Q3"))
        seen, keep = [], model.Lp.solve

        def spy(self, *a, **k):
            seen.append(self.cls)
            return keep(self, *a, **k)
        model.Lp.solve = spy
        try:
            out = model.solve_bga(P, B, "never", LIMIT, False)
        finally:
            model.Lp.solve = keep
        if "frozen" in out or ("l1.lock" in seen) != lock or "l1.count" not in seen or B._frozen is not None or out["low"]["out"] != want:
            bad.append("%s in level 1: frozen %s, solves %s, low-priority out %d (want %d)" % (name, "frozen" in out, seen, out["low"]["out"], want))
        said.append("%s: %d of %d low-priority out" % (name, out["low"]["out"], out["low"]["of"]))
    return "nothing to lock, nothing frozen (%s)" % "; ".join(said)


def tails(root, bad):
    """Two single tracks planned across each other, S1 (west) to the east exit, S2 (east) to the west one."""
    from Tools.KiCadDesignTools.planning.fanout import product
    P, B, at = load(root, "tails", "A - - - - -\nB - S1 - S2 -\nC - - - - -\n", HEAD % ("", '["L4"]') + 'sides = ["N"]\n')
    s1, s2, L = at["S1"], at["S2"], "L4"
    at_ = lambda p: [tuple(q) for q in p]
    paths = {s1: [(1, 1), (2, 1), (2, 0), (3, 0), (3, -1)], s2: [(3, 1), (2, 1), (2, 0), (1, 0), (1, -1)]}
    sites = {s1: (1, 1), s2: (4, 1)}
    strips = lambda ps: collections.Counter((min(a, b), max(a, b)) for p in ps.values() for a, b in zip(at_(p), at_(p)[1:]))
    got, _, _, cross = product.embed(B, L, paths, sites)
    held = product.embed(B, L, paths, sites, keep={s1, s2})[3]
    if cross or strips(got) != strips(paths) or [tuple(got[n][-1]) for n in (s1, s2)] != [(1, -1), (3, -1)]:
        bad.append("two single tracks that cross: %s, crossings %s" % (got, cross))
    if not held:
        bad.append("the same two, neither free to trade its tail, do not cross: the case asks nothing")
    return "two singles trade tails, the strips hold as many tracks as before; two that may not still cross"


def moves(root, bad):
    """The array of tests/fanout_caps localgone (VA C2, SX C3, GND C4 in a row, one 0201 VA - GND over it) with one site
    more for SX: (2, 2), which the part needs, and (2, 3), kept for SX. Level 1 left SX's via at (2, 2) (by hand). Without a
    pair, then with the pair D (A1 / A2) locked: there the first placing model has SX as an obstacle, places none, and
    SX, in the part's way, is released."""
    from Tools.KiCadDesignTools.tests.fanout_caps import check as caps
    res = "".join(caps.reserve(net, caps.site_xy(i, j, 5, 5)) for net, i, j in (("VB", 3, 2), ("SX", 2, 3), ("VB", 3, 3)))
    for pair in (False, True):
        rows = caps.FIVE % "-"
        d = syn.folder(root, "moves%d" % pair, rows.replace("A -  -  -", "A D_P D_N -") if pair else rows,
                       caps.fan(caps_="[caps]\nstub_max = 0.3\nsignal_rings = 1\n", bga='layers = ["L4"]\n' + res),
                       {"C1": ("0201", "VA", "GND")}, board=PAIR)
        P = data.load(d)
        B, keep = P.bgas["U1"], model._level_one

        def first(*a, **k):
            raw, rec = keep(*a, **k)
            raw["C3"] = {"site": [2, 2], "layer": "L4"}
            return raw, rec
        model._level_one = first
        try:
            out = model.solve_bga(P, B, P.share["mode"], LIMIT, False)
        finally:
            model._level_one = keep
        n, sx, moved = len(out["caps"]["placed"]), out["balls"]["C3"], out["levels"]["2"].get("level1_moved")
        if n != 1 or sx.get("site") != [2, 3] or sx.get("layer") != "L4" or "C3" not in (moved or ()):
            bad.append("a single signal's via on the site a part needs%s: %d part, SX %s, moved %s" % (" (a pair locked)" if pair else "", n, sx, moved))
        rel = ((out["caps"]["rounds"][0]["place"] or {}).get("released") or [{}])[0]
        if pair and (rel.get("free") != ["C3"] or rel.get("placed") != [0, 1] or not rel.get("kept") or sorted(out["frozen"]["balls"]) != ["A1", "A2"]):
            bad.append("released %s, frozen %s: want C3 alone, 0 -> 1 part, kept; A1 and A2 frozen" % (rel, sorted(out.get("frozen", {}).get("balls", ()))))
    return "SX's via from (2, 2) to %s, the part stands; with a pair locked SX alone is released for it" % sx.get("site")


def stay(root, bad):
    """Two parts of tests/fanout_caps/dram299 that stand together only once step 2 has moved them apart (their places on
    the grid are nearer than part_gap): placed together, then a type's candidates made once more (a release)."""
    from Tools.KiCadDesignTools.planning.fanout import caps, parts
    from Tools.KiCadDesignTools.tests.fanout_caps import check
    P = data.load(check.DRAM)
    B = P.bgas["U1"]
    B.cap_fix = B._small = B._frozen = B._fix1 = B._laid = None
    B._cell_lim, B._via_need, B._path_ban, B._lows, B._low_names = {}, set(), [], [], []
    C = B.cap_cands = caps.build(P, B)
    keep = model.place(P, B, 1, LIMIT)
    ask = lambda ks: len(model.place(P, B, 1, LIMIT, C, set(), keep=keep, fix=ks, quick=True)[1].get("caps", ()))
    cells = [set(r["cells"]) for r in C.cands]
    near = lambda j, k: max(abs(a - b) for a, b in zip(C.cands[j]["centre"], C.cands[k]["centre"])) < 1.5
    pair = next(([j, k] for j in range(len(C.cands)) for k in range(j + 1, len(C.cands)) if near(j, k) and not cells[j] & cells[k]
                 and parts.exact(C, {j: (0.0, 0.0), k: (0.0, 0.0)}, {}) and not parts.settle(C, [j, k], {})["bad"] and ask([j, k])), None)
    if pair is None:
        bad.append("no two parts that only step 2 moves apart: the case asks nothing")
        return ""
    n0 = ask(pair)
    caps.more_of(C, C.cands[pair[0]]["type"])
    n1 = ask(pair)
    if n1 < n0:
        bad.append("two parts that stood no longer may once more candidates are there: %d parts beside them before, %d after" % (n0, n1))
    return "two parts that stand after step 2 stay so with more candidates (%d parts, %d)" % (n0, n1)


def corner(root, bad):
    """The array of `moves` with SX a low-priority ball and (2, 2), the site the part needs, its one via site; the count
    before the parts had SX's via there, so the one-more question holds it. SX on L1 or L4, then on L4 only."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    from Tools.KiCadDesignTools.tests.fanout_caps import check
    said, keep = [], model._say
    res = "".join(check.reserve("VB", check.site_xy(i, j, 5, 5)) for i, j in ((3, 2), (2, 3), (3, 3)))
    for name, layers, want in (("L1 too", '["L1", "L4"]', 1), ("L4 only", '["L4"]', 0)):
        d = syn.folder(root, "corner%d" % want, check.FIVE % "-", check.fan(caps_="[caps]\nstub_max = 0.3\nsignal_rings = 1\n",
                       bga="layers = %s\n" % layers + res) + low("SX"), {"C1": ("0201", "VA", "GND")})
        P = data.load(d)
        B, log = P.bgas["U1"], []
        B.cap_fix = B._small = B._frozen = B._fix1 = B._laid = B._lane_record = None
        B._cell_lim, B._via_need, B._path_ban, B._low_stats, B._lows, B._low_names = {}, set(), [], [], ["C3"], ["C3"]
        C = B.cap_cands = caps.build(P, B)
        B.balls["C3"].kind = "nc"
        placed0, pinfo0 = model.place(P, B, 1, LIMIT)
        B._wayout = {"high": [], "low": ["C3"]}
        model._say = log.append
        try:
            state, rec = model._one_more(P, B, 1, LIMIT, LIMIT, C, placed0, pinfo0, set(), [], ["C3"], LIMIT, (placed0, pinfo0, None, [], set()))
        finally:
            model._say = keep
        gave, ways = [r.get("corner_gave") for r in rec], [r for r in log if "1 way rows" in r]
        if len(state[3]) != want or gave[:1] != [["C3"]] or not any("no corner held for C3 (SX)" in t for t in log):
            bad.append("%s: %d parts (want %d), gave %s, record %s" % (name, len(state[3]), want, gave, rec))
        if not want and (rec[0].get("low_left") != ["C3"] or not ways or len(rec) < 2 or rec[1].get("parts") is not None):
            bad.append("%s: left %s, then %s: want SX left, then its corner hard and no solution" % (name, rec[0].get("low_left"), rec[1:2]))
        said.append("%s: %d part%s" % (name, len(state[3]), "" if want else ", SX's corner hard from the second question on"))
    return "SX without a held corner: " + "; ".join(said)


def bridge(root, bad):
    """Pairs of parts of tests/fanout_caps/dram299 that step 2 moves apart; beside the ground pad of the one that moves a
    strip of a yielding pad block of its own supply, by hand: 0.35 and half the move wide with the part on its grid place, half
    the move too narrow with the free move, a via of the net at either end."""
    from Tools.KiCadDesignTools.planning.fanout import caps, parts
    from Tools.KiCadDesignTools.tests.fanout_caps import check
    P = data.load(check.DRAM)
    B = P.bgas["U1"]
    B._frozen = B._fix1 = B._laid = None
    C = caps.build(P, B)
    ends = {(90, 90): None, (91, 91): None}
    seen = collections.Counter()
    near = lambda j, k: max(abs(a - b) for a, b in zip(C.cands[j]["centre"], C.cands[k]["centre"])) < 1.5

    def settle(ks, vias):
        for x in ("_settled", "_clean"):
            C.__dict__.pop(x, None)
        return parts.settle(C, ks, vias)
    cells = [set(r["cells"]) for r in C.cands]
    for j in range(len(C.cands)):
        for k in range(len(C.cands)):
            if j == k or not near(j, k) or cells[j] & cells[k] or seen["held"] >= 3 and seen["refused"] >= 3 or sum(seen.values()) >= 40:
                continue
            C.yields, C._ysite = {}, {}
            free = settle([j, k], {})
            d = free["moves"].get(j, (0.0, 0.0))
            n = max(map(abs, d))
            if free["bad"] or n < 0.06 or min(map(abs, d)) > 1e-3:
                continue
            r, net = C.cands[j], C.cands[j]["rail"]["net"]
            pad, ax = r["boxes"]["gnd"], 0 if abs(d[0]) > abs(d[1]) else 1
            s = 1.0 if d[ax] > 0 else -1.0
            half = max(abs(q[ax] - pad.c[ax]) for q in pad.corners())
            put = lambda a, b: (a, b) if ax == 0 else (b, a)     # (along the move, across it)
            c0, c1 = pad.c[ax], pad.c[1 - ax]
            edge = c0 + s * (half + C.clr + caps.YIELD_WIDTH + n / 2)
            poly = [put(c0 - s * 0.1, c1 - 1.5), put(edge, c1 - 1.5), put(edge, c1 + 1.5), put(c0 - s * 0.1, c1 + 1.5)]
            for q, e in zip(ends, (-1.3, 1.3)):
                C.site_xy[q] = put(edge - s * 0.25, c1 + e)
            yb = caps.YieldBlock(net, {"polys": [poly]}, [C.site_xy[q] for q in ends], C.via_r, C.clr)
            C.yields, C._ysite = {net: yb}, {net: {}}
            whole = lambda mv: yb.judge([x for i in (j, k) for x in caps._shapes(dict(C.cands[i], **parts.geometry(C, i, mv.get(i, (0.0, 0.0)))), net)],
                                        (), [C.site_xy[q] for q in ends])[0]
            if not whole({}) or whole(free["moves"]):        # (the other part cuts it too, or the raster does not show it)
                continue
            got = settle([j, k], {q: net for q in ends})
            what = "refused" if got["bad"] else "held" if whole(got["moves"]) else "parted"
            seen[what] += 1
            if what == "parted" and seen[what] == 1:
                bad.append("parts %d, %d: moved by %s, the block of %s no longer one piece at %.2f, and step 2 says clean" % (
                    j, k, [round(x, 3) for x in got["moves"][j]], net, caps.YIELD_WIDTH))
    if not seen["held"] or not seen["refused"]:
        bad.append("want a pair that fits with the part held and one that does not: %s" % dict(seen))
    return "a part whose free move would part its supply's pad block: %s" % dict(seen)


def dram_parts():
    """tests/fanout_caps/dram299 ready for the placing model with its parts -> (P, B, C, the placing without them)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    from Tools.KiCadDesignTools.tests.fanout_caps import check
    P = data.load(check.DRAM)
    B = P.bgas["U1"]
    B.cap_fix = B._small = B._frozen = B._fix1 = B._laid = None
    B._cell_lim, B._via_need, B._path_ban, B._lows, B._low_names = {}, set(), [], [], []
    C = B.cap_cands = caps.build(P, B)
    return P, B, C, model.place(P, B, 1, LIMIT)


def refusals(P, B, C, keep, refuse, **kw):
    """The placing model, step 2 (parts.settle) refusing also what refuse(parts, vias) names -> (the parts placed, the solution's
    vias, the steps solved)."""
    from Tools.KiCadDesignTools.planning.fanout import parts
    real, solve, steps = parts.settle, model.Lp._solve1, []

    def settle(C_, chosen, vias=None):
        r = real(C_, chosen, vias)
        bad_ = [] if r["bad"] else refuse(set(chosen), vias or {})
        return dict(r, bad=bad_, why=["no geometry (test)"], proof=True) if bad_ else r

    def spy(self, limit, seed, threads, gap, hard=None, presolve=True, step=None):
        steps.append(step)
        return solve(self, limit, seed, threads, gap, hard, presolve, step)
    parts.settle, model.Lp._solve1 = settle, spy
    try:
        _, info = model.place(P, B, 1, LIMIT, C, set(), keep=keep, quick=True, **kw)
    finally:
        parts.settle, model.Lp._solve1 = real, solve
    return list(info.get("caps") or []), info.get("_held") or set(), steps


def nearby(root, bad):
    """Two parts of the placing model's answer that step 2 refuses together: the answer mended round them, no second solve of the
    whole model."""
    P, B, C, keep = dram_parts()
    first, _, _ = refusals(P, B, C, keep, lambda ks, vs: [])
    cen = lambda k: C.cands[k]["centre"]
    a, b = min(((j, k) for j in first for k in first if j < k), key=lambda q: abs(cen(q[0])[0] - cen(q[1])[0]) + abs(cen(q[0])[1] - cen(q[1])[1]))
    got, _, steps = refusals(P, B, C, keep, lambda ks, vs: [[a, b]] if {a, b} <= ks else [])
    if len(got) != len(first) or {a, b} <= set(got) or steps.count("quick") != 1 or "repair" not in steps:
        bad.append("two parts refused: %d parts of %d, both still there %s, solves %s (want one of the whole model)" % (
            len(got), len(first), {a, b} <= set(got), steps))
    return "%d of %d parts after a refusal, solves %s" % (len(got), len(first), "+".join(map(str, steps)))


def by_via(root, bad):
    """A part step 2 refuses only while a certain via stands: the row names the via, the part stands once the via is elsewhere. And
    a row kept for later questions that needs a single signal's strip goes when that strip is free."""
    from Tools.KiCadDesignTools.planning.fanout import parts
    P, B, C, keep = dram_parts()
    first, held, _ = refusals(P, B, C, keep, lambda ks, vs: [])
    said = tried = 0
    for k in first[:4]:
        r = C.cands[k]
        near = sorted((max(abs(C.site_xy[s][0] - r["centre"][0]), abs(C.site_xy[s][1] - r["centre"][1])), s, n) for s, n in held
                      if s in C.site_xy and tuple(s) not in (tuple(r["rail"]["site"] or ()), tuple(r["gnd"]["site"])))
        for _, s, n in near[:3]:
            tried += 1
            C.__dict__.pop("_refused", None)
            got, at, _ = refusals(P, B, C, keep, lambda ks, vs: [[k]] if k in ks and vs.get(s) == n else [], fix=[k])
            if k in got and (s, n) not in at and len(got) == len(first):
                said += 1
    if said < tried or not tried:
        bad.append("a part refused for a via beside it: with every part placed and the via elsewhere in %d of %d trials" % (said, tried))
    # the kept row
    C.__dict__.pop("_refused", None)
    k = first[0]
    pad = C.cands[k]["boxes"]["gnd"]
    C.frozen_strips, C.locked_strips = [(((0, 0), (0, 1)), (pad.c[0], pad.c[1] - 1.0), (pad.c[0], pad.c[1] + 1.0))], []
    con = []
    M = lambda: types.SimpleNamespace(con=lambda terms, lo, hi: con.append(terms), lb=[0.0], ub=[1.0], via_at={})
    m = M()
    parts.hooks(m, C, {k: 0}, (), {})
    rows, count = m.lazy([1.0]), []
    for strips in (C.frozen_strips, []):
        C.frozen_strips = strips
        del con[:]
        parts.hooks(M(), C, {k: 0}, (), {})
        count.append(len(con))
    if len(rows) != 1 or count != [1, 0]:
        bad.append("a refusal for a single signal's strip: %d rows, then with the strip and without it %s kept rows (want 1, then 1 and 0)" % (len(rows), count))
    return "a part refused beside a via stands in %d of %d trials once the via is elsewhere; a kept row that needs a released strip goes" % (said, tried)


def two_corners(root, name, lose=None):
    """The array of `corner` twice, 6 rows apart (VA, SX, GND and VC, SY, GND in a row, one 0201 each), both parts still to
    place: _one_more from the state without a part. Each part needs the one via site of the low-priority ball under it, which may leave on
    the pad layer too. lose(questions asked, fixed) -> what the count gives instead of its answer: "cut" (stopped at its limit) or
    "low" (SX and SY left), or None. -> (the parts it ends with, its record, the questions' rows, the balls the counts held)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    from Tools.KiCadDesignTools.tests.fanout_caps import check
    rows = "\n" + "".join("%s %s\n" % (r, {"C": "-  VA SX  GND -", "J": "-  VC SY  GND -"}.get(r, "-  -  -  -  -")) for r in "ABCDEFGHJKL")
    res = "".join(check.reserve("VB", check.site_xy(i, j + d, 5, 11)) for i, j in ((3, 2), (2, 3), (3, 3)) for d in (0, 6))
    d = syn.folder(root, name, rows, check.fan('refs = ["C1"]\n[[bga.U1.cap]]\nrefs = ["C2"]', caps_="[caps]\nstub_max = 0.3\nsignal_rings = 1\n",
                   bga='layers = ["L1", "L4"]\n' + res) + low("SX", "SY"), {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VC", "GND")})
    P = data.load(d)
    B, asked, held, lows = P.bgas["U1"], [], [], ["C3", "J3"]
    B.cap_fix = B._small = B._frozen = B._fix1 = B._laid = B._lane_record = None
    B._cell_lim, B._via_need, B._path_ban, B._low_stats, B._lows, B._low_names = {}, set(), [], [], lows, lows
    C = B.cap_cands = caps.build(P, B)
    for n in lows:
        B.balls[n].kind = "nc"
    placed0, pinfo0 = model.place(P, B, 1, LIMIT)
    B._wayout = {"high": [], "low": lows}
    place, assign = model.place, model.assign

    def place_(*a, **k):
        if k.get("one_more"):
            asked.append({q: list(k["one_more"].get(q) or ()) for q in ("ways", "blocks", "lanes")})
        return place(*a, **k)

    def assign_(P_, B_, share, placed, limit, capacity, plan=None, fixed=None, *a, **k):
        how = lose and asked and lose(len(asked), fixed or {})
        if how == "cut":
            return None, {"status": 1}
        r, i = assign(P_, B_, share, placed, limit, capacity, plan, fixed, *a, **k)
        if asked and (fixed or {}).get("need"):
            held.append(sum(1 for n in fixed["balls"] if n in lows))
        return (dict(r, **{n: {"site": None, "layer": None} for n in lows}) if how == "low" and r else r), i
    model.place, model.assign = place_, assign_
    try:
        state, rec = model._one_more(P, B, 1, LIMIT, LIMIT, C, placed0, pinfo0, set(), [], lows, LIMIT, (placed0, pinfo0, None, [], set()))
    finally:
        model.place, model.assign = place, assign
    return len(state[3]), rec, asked, held


def near_count(root, bad):
    """The full count of every one-more answer is cut off at its limit: the nearby count keeps both parts, the other
    array's low-priority ball held while the second one is asked."""
    n, rec, _, held = two_corners(root, "near_count", lambda q, fixed: None if fixed.get("need") else "cut")
    how = [(r.get("count") or {}).get("how") for r in rec if r.get("proven")]
    if n != 2 or how != ["nearby"] * 2 or 1 not in held:
        bad.append("%d parts, counts %s, low-priority balls held %s (want 2, nearby twice, one held)" % (n, how, held))
    return "every full count cut off: %d parts by %s" % (n, how)


def near_nothing(root, bad):
    """The nearby count finds nothing at any radius: the full count decides, and keeps both parts."""
    n, rec, _, _ = two_corners(root, "near_nothing", lambda q, fixed: "cut" if fixed.get("need") else None)
    how = [((r.get("count") or {}).get("how"), ((r.get("count") or {}).get("nearby") or {}).get("r")) for r in rec if r.get("proven")]
    if n != 2 or how != [("full", list(model.NEAR_R))] * 2:
        bad.append("%d parts, counts %s (want 2, both by the full count after every radius)" % (n, how))
    return "no nearby count finds anything: %d parts by the full count" % n


def gives_again(root, bad):
    """One corner may give per question: the first part takes one ball's, which leaves without a via in the count that keeps it;
    the second part takes the other ball's."""
    n, rec, _, _ = two_corners(root, "gives_again")
    gave = [r.get("corner_gave") for r in rec]
    if n != 2 or sorted(sum((g or [] for g in gave), [])) != ["C3", "J3"]:
        bad.append("%d parts, corners given %s (want 2, C3's and J3's, one each)" % (n, gave))
    return "%d parts, corners given %s" % (n, gave)


def rows_end(root, bad):
    """The first answer's count leaves both low-priority balls (by hand): rows for them. The second answer is kept: the question
    after it has none of those rows, and the first part's place is free again."""
    n, rec, asked, _ = two_corners(root, "rows_end", lambda q, fixed: "low" if q == 1 else None)
    size = [sum(map(len, a.values())) for a in asked]
    k = next((i for i, r in enumerate(rec) if r.get("proven") and not r.get("low_left")), None)
    if n != 2 or k != 1 or not size[1] or size[2:3] != [0]:
        bad.append("%d parts, kept first at question %s, rows per question %s (want 2, the second, rows in the second only)" % (n, k, size))
    return "rows per question %s, %d parts" % (size, n)


CASES = (must, crossers, need, closed, track, light, jam, unit_cell, strips, conflict, second, wide_pair, beside, centre, creep, nothing, tails, moves, stay, corner, bridge, nearby, by_via, near_count, near_nothing, gives_again, rows_end)


def main():
    model.HARD_MIN = 1e9                                     # (tiny models: solved in this process)
    out = {}
    for f in CASES:
        bad, said = [], ""
        try:
            said = f(sys.argv[1], bad)
        except Exception as e:
            bad.append("%s: %s" % (type(e).__name__, str(e)[:300]))
        out[f.__name__] = {"said": said, "bad": bad}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
