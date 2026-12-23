"""Issue 235 (`[solve] small_window = "C"`, off by default; issue 259: its variants and keys went): the best-effort small supplies' 0.2 corridors, window by window,
solved again together with the balls around them on the state the paths' rounds left (parts placed), then the paths
laid again (model._solve_bga calls run_all after _path_rounds, before the pair guard).

  windows windows(): per side the best-effort small supplies (kind "track", not a fixed lane) that leave by it, joined
          when their balls touch (8-neighbourhood) or their present paths share a strip; sides with more lines first,
          then larger clusters. A window (box_of): the cluster's lattice points' box, one point more each way, to that
          side's rim, two pitches more on both flanks.
  free    the window's lines (via site among their 2-tuple sites, layer among theirs, path); the low-priority balls
          with their via in the window (also one on an empty position), not in a pair (step 7, "C": nothing fixed inside a
          window: pairs, must lanes, via-only balls, tracks passing through, parts' vias at their pose); the paths (not the sites) of
          the other balls whose track starts in the window, pairs aside.
  fixed   everything else as raw has it, and every other path as laid (its tracks take their strips and points).
  a line  laid: its lattice points its own (as the lanes', which the paths step and the product want of a fixed small
          supply), at 0.2 from its via to the rim (a thin start left a 0.071 mm jog in the geometry step),
          a 0.2 step only with a free flank (data.max_vias) and taking two tracks of its strip; or released: a track
          like any other (a line not laid keeps nothing). The state as it is (every line
          released) is always a solution (the current-state check, `current=True`, names a row it would break).
  rows    a via site holds one via, and one ball but a join on one via as raw has it (issue 240, _one_ball_rows);
          the sites the must lanes keep free and their class-width strips, the parts' closed sites, a placed part's via stays (its ball keeps it), no new via in another net's pad block, B.clash,
          the neck pinches (model._neck_pairs), a fixed tie's sites off other nets, a pad-layer site a fixed pad-layer
          track passes; strips: the tracks of the via count (model._in_cap, corridor stand-ins)
          less the fixed ones; every free ball out (hard).
  gain    G_02 per mm at 0.2 less LEN per mm of a line (G_02 < LEN: no detour or cycle pays by the gain alone), BEND
          per turn, LOW_LEN per mm of a low-priority flow, MOVE per via moved.
  kept    run_all lays the paths again with the window's result and measures both states with the geometry step on
          that BGA (measure(); the record as _solve_bga writes it, the parts' more vias with it since issue 272):
          kept by keep_why (issue 288: the field's thin length below 0.2 does not rise, equal in it the share at 0.2
          rises), no ball, pair or low-priority ball lost, the findings do not grow and none
          stands where none of its kind stood before (NEW_FINDING), no undrawn track is added, the must lanes' share
          at class width does not fall; else B._small and the state are as before. B._small_window: the record (the
          product's `small_window`).
  frozen  step 8: no whole-field re-lay. The window's flows
          are integral and used as solved inside its box (frozen_got); outside it every path stays as it was: a ball
          the window laid again loses its old path (as the flows' own decomposition gives it, _dec_balls: K330), its
          way up to the box comes back (its entry kept) and an old way out of the box comes back where the window's
          solution leaves by that point. Rows of this mode: the pair rule (a kept pair's lone
          stretches and meeting point, a re-laid pair's start point are the pair's, issue 164 `block`), the order at a
          point a fixed track passes (_order_rows; two window tracks of different flows crossing at one point, and one
          that changes sides along a fixed track between two points, are left to the keep rule), and the cells inside
          the box whose bends do not fit (model.cell_jams, new against the state before) tightened and the window
          solved again, CELL_ROUNDS at most. (The variants "A" / "B" and the "relay", the whole field laid again after each
          window, went with issue 259.)
  lines   issue 258: no two window tracks of different flows
          cross at one lattice point (_cross_rows; two released lines of one net may); a window's box grown round
          every track that leaves it and comes back (grow_box, GROW points a side at most), a stretch still outside kept
          as it was (its way out and back pinned: solve's gaps, frozen_got); a laid lane laid again never shorter; a
          best-effort line of the field that is not a window line is released as it is (its own flow at REL_LEN per mm,
          its via and layer kept); a window kept by keep_why (above; issue 258's rule, the field's 0.2 rising by more
          than the thin stretches grow, its guards per line and the held re-solve, went with issue 288); every
          line not laid tried again (forced laid) alone in a widened box, then with the lines that hold it (blockers(),
          retry_trial()), then the same with a thin start (RETRY_THIN) when no try at 0.2 all the way had a solution;
          a retry whose inputs are a refused one's (trial_key) takes its verdict unsolved (issue 288);
          [solve] small_window_budget (issue 272; WINDOW_BUDGET without it) nominal seconds for all windows; the lines
          still not laid listed with what blocks them (small_window.unlaid), the thin stretches per line (small_window.thin).
"""
import collections, copy, json, math, sys, time

from Tools.KiCadDesignTools.planning.fanout import data, progress

G_02 = 0.5          # per mm of a small supply at 0.2 in the window: below LEN, so that no detour or cycle earns
                    # anything by the 0.2 gain alone (at 2.0 the first run's lines took cycles and detours to collect it)
LEN = 1.0           # per mm of a small supply's path (lanes.LENGTH)
BEND = 1.0          # per turn of a small supply's path (lanes.BEND)
LOW_LEN = 0.05       # per mm of a low-priority ball's flow
MOVE = 0.05         # per via that leaves its site
BIG = 8.0
EXCLUSIVE = True    # a laid line's lattice points are its own (the lanes' rule, as the paths step and the product want
                    # a fixed small supply); a line may instead be released: then it is a track like any other
SIDE_RULE = False   # no change of the via's side along a straight run of 0.2 steps: off, the trial window's Y21 changes
                    # side twice and the geometry step draws it clean (on, nothing in that window was laid)
NEW_FINDING = 1.0   # mm: a finding of the same kind within this of one the state before had is that one, moved
CELL_ROUNDS = 4     # step 8 (frozen): at most so many rounds of cells inside the window that do not draw (the paths
                    # step's JAM_ROUNDS per layer, issue 164; a round is a window solve, 1-4 s, and the window's layers drawn)
WIDTH = 0.2         # the decided width in the field (issue 235: no classes, 0.2 everywhere inside)
INF = float("inf")
# issue 258 ([solve] small_window_lines = true, with "C" frozen): see lines_doc below
GROW = 3            # lattice points a window's box may grow on each side to hold a track that leaves it and comes back
WINDOW_BUDGET = 900.0   # nominal seconds for all the windows (the first pass and the lines tried again): the solves'
                        # nominal seconds (the virtual clock with limit = "nodes", else the wall clock) and MEASURE_S;
                        # issue 272: [solve] small_window_budget, this without it (budget())
MEASURE_S = 25.0    # nominal seconds per trial's geometry measure and cell check (about what one takes on RK3568)
RETRY_THIN = True   # a line tried again also with a thin start from its via (after the tries at 0.2 all the way);
                    # a line whose thin stretch grows is kept only when its own 0.2 length grows too
REL_LEN = 0.25      # per mm of a best-effort line the window releases as it is (not a window line): below the 0.2's
                    # value (G_02), above the tie-breaks (MOVE, LOW_LEN), so that it takes no detour for the others
THIN_TOL = 0.01     # issue 288, keep_why: mm the field's thin length (below 0.2) may differ and still count as equal
OBSTACLE = 100.0    # blockers(): the price of passing one obstacle (above any detour inside a field)


def _side_of(prod_ball):
    return ((prod_ball or {}).get("exit") or {}).get("side")


def best_effort(B, balls):
    """The best-effort small supplies of the product's balls that have a path of their own: {ball: side}."""
    out = {}
    for n, d in balls.items():
        if d.get("kind") != "track" or not d.get("layer") or not d.get("nodes") or d.get("join"):
            continue
        if (d.get("small") or {}).get("fixed"):
            continue
        out[n] = _side_of(d)
    return out


def pick(B, balls, adj=1, side=None, which=0):
    """The window (see the module doc). balls: the baseline product's balls of this BGA. -> {"side", "balls", "box":
    [c0, c1, r0, r1] (lattice points of the inner layers), "count": {side: lines}, "clusters": [[balls]]}."""
    be = best_effort(B, balls)
    count = collections.Counter(s for s in be.values() if s)
    if side is None:
        side = sorted(count, key=lambda s: (-count[s], s))[0]
    mine = sorted(n for n, s in be.items() if s == side)
    pos = {n: (B.balls[n].c, B.balls[n].r) for n in mine}
    left, clusters = set(mine), []
    while left:
        n0 = min(left)
        grp, todo = {n0}, [n0]
        left.discard(n0)
        while todo:
            p = pos[todo.pop()]
            for m in sorted(left):
                if max(abs(pos[m][0] - p[0]), abs(pos[m][1] - p[1])) <= adj:
                    left.discard(m)
                    grp.add(m)
                    todo.append(m)
        clusters.append(sorted(grp))
    thin = lambda g: sum(len(balls[n]["nodes"]) for n in g)
    clusters.sort(key=lambda g: (-len(g), -thin(g), g))
    grp = clusters[which]
    return {"side": side, "balls": grp, "box": box_of(B, grp, side), "count": dict(count), "clusters": clusters}


def box_of(B, grp, side):
    """The window of a cluster leaving by `side`: its balls' lattice points' box, one point more each way (the corner
    sites' feed points), to that side's rim, 2 pitches more on both flanks."""
    pos = {n: (B.balls[n].c, B.balls[n].r) for n in grp}
    cs, rs = [pos[n][0] for n in grp], [pos[n][1] for n in grp]
    c0, c1, r0, r1 = min(cs) - 1, max(cs) + 1, min(rs) - 1, max(rs) + 1      # the corner sites' feed points
    if side == "E":
        c1 = B.ncol
    elif side == "W":
        c0 = -1
    elif side == "N":
        r0 = -1
    else:
        r1 = B.nrow
    if side in "EW":
        r0, r1 = max(0, r0 - 2), min(B.nrow - 1, r1 + 2)
    else:
        c0, c1 = max(0, c0 - 2), min(B.ncol - 1, c1 + 2)
    return [c0, c1, r0, r1]


def windows(B, balls, adj=1):
    """Every window of the field (issue 235 step 3): per side the best-effort small supplies that leave by it, joined
    when their balls touch (8-neighbourhood, adj) or their paths share a strip (they compete for its room); the
    sides with more lines first, then the larger clusters. -> [{"side", "balls", "box"}]."""
    be = best_effort(B, balls)
    paths = _paths(B, balls)
    strips = {n: {(paths[n][0], _edge(p_, q_)) for p_, q_ in zip(paths[n][1], paths[n][1][1:])} for n in be if n in paths}
    count = collections.Counter(s for s in be.values() if s)
    out = []
    for side in sorted(count, key=lambda s: (-count[s], s)):
        mine = sorted(n for n, s in be.items() if s == side)
        pos = {n: (B.balls[n].c, B.balls[n].r) for n in mine}
        left = set(mine)
        while left:
            n0 = min(left, key=lambda n: (len(n), n))
            grp, todo = {n0}, [n0]
            left.discard(n0)
            while todo:
                m0 = todo.pop()
                for m in sorted(left):
                    if max(abs(pos[m][0] - pos[m0][0]), abs(pos[m][1] - pos[m0][1])) <= adj or strips.get(m, set()) & strips.get(m0, set()):
                        left.discard(m)
                        grp.add(m)
                        todo.append(m)
            out.append({"side": side, "balls": sorted(grp, key=lambda n: (len(n), n))})
    out.sort(key=lambda w: (-count[w["side"]], w["side"], -len(w["balls"]), w["balls"]))
    for w in out:
        w["box"] = box_of(B, w["balls"], w["side"])
    return out


def _edge(p, q):
    return (min(p, q), max(p, q))


def _segments(nd, inbox):
    """Issue 258: [(i0, i1)] the runs of consecutive points of path nd inside the box (more than one: the path leaves
    the box and comes back)."""
    out, i = [], 0
    while i < len(nd):
        if not inbox(nd[i]):
            i += 1
            continue
        j = i
        while j + 1 < len(nd) and inbox(nd[j + 1]):
            j += 1
        out.append((i, j))
        i = j + 1
    return out


def grow_box(B, balls, box, grow=GROW):
    """Issue 258: the window's box grown to hold every stretch by which a track (not a laid lane, not on the pad layer)
    leaves it and comes back, each side GROW lattice points at most beyond the box given; the stretches that would need
    more stay outside (the window keeps them as they are: solve's gaps). -> (box, {ball: stretches left outside})."""
    c0, c1, r0, r1 = box
    lim = (box[0] - grow, box[1] + grow, box[2] - grow, box[3] + grow)
    sfix = getattr(B, "_small", None) or {"balls": {}}
    paths = {n: nd for n, (L, nd) in sorted(_paths(B, balls).items())
             if L != B.pad_layer and not (sfix["balls"].get(n) or {}).get("nodes")}
    for _ in range(2 * grow + 2):
        inbox = lambda q: c0 <= q[0] <= c1 and r0 <= q[1] <= r1
        grew = False
        for n, nd in paths.items():
            sg = _segments(nd, inbox)
            for (a_, b_), (a2, b2) in zip(sg, sg[1:]):
                st = nd[b_ + 1:a2]
                n0 = (min([c0] + [q[0] for q in st]), max([c1] + [q[0] for q in st]),
                      min([r0] + [q[1] for q in st]), max([r1] + [q[1] for q in st]))
                if n0 != (c0, c1, r0, r1) and n0[0] >= lim[0] and n0[1] <= lim[1] and n0[2] >= lim[2] and n0[3] <= lim[3]:
                    c0, c1, r0, r1 = n0
                    grew = True
        if not grew:
            break
    c0, c1, r0, r1 = max(c0, -1), min(c1, B.ncol), max(r0, -1), min(r1, B.nrow)
    inbox = lambda q: c0 <= q[0] <= c1 and r0 <= q[1] <= r1
    left = {n: len(_segments(nd, inbox)) - 1 for n, nd in paths.items() if len(_segments(nd, inbox)) > 1}
    return [c0, c1, r0, r1], left


def _paths(B, balls):
    """{ball: (layer, [nodes as tuples])} of the product's paths."""
    out = {}
    for n, d in balls.items():
        if d.get("layer") and d.get("nodes"):
            out[n] = (d["layer"], [tuple(q) for q in d["nodes"]])
    return out



def excl_points(B, L, nodes, lines_on):
    """The points where a small supply's line is the only one (the window's 'excl' rows): every point inside; issue 252
    (with small_window_lines) the rim points too, as model.assign keeps a lane's points (B._small "nodes") and the
    product's check reads them (J1: A21 started at J21's rim point after a window released J21 as it was)."""
    return [q for q in nodes if lines_on or not B.rim_sides(L, q)]


def released_own(lines_on, n, rel_only):
    """Issue 252: a best-effort lane a window released as it was (rel_only) keeps its points its own (its flow counts
    among the small supplies' arrivals, not the others'), with small_window_lines."""
    return bool(lines_on and n in rel_only)

def solve(P, B, raw, ties, balls, win, limit=300.0, diag=True, elastic=False, current=False, chosen=None, force=(),
          cell_lim=None, units0=None, keep_lanes=(), thin=None):
    """The window's model (module doc). raw: the state before the paths; ties: the chosen ties; balls: the baseline
    product's balls (their paths); win: pick()'s. -> (raw2 or None, {ball: B._small entry}, info)."""
    from Tools.KiCadDesignTools.planning.fanout import model
    t_build = time.time()
    c0, c1, r0, r1 = win["box"]
    inbox = lambda q: c0 <= q[0] <= c1 and r0 <= q[1] <= r1
    pad = B.pad_layer
    sfix = getattr(B, "_small", None) or {"balls": {}, "nodes": {}, "strips": {}, "free": set()}
    paths = _paths(B, balls)
    cfx = getattr(B, "cap_fix", None) or {"must": set(), "closed": {}, "layer": None, "blocked": set()}
    vsite = {(i, j) for i in range(B.ncol + 1) for j in range(B.nrow + 1) if all(inbox(q) for q in B.feed(B.layers[-1], (i, j)))}
    at = collections.defaultdict(list)                       # site -> the balls with a via there
    for n, r in raw.items():
        if r.get("site"):
            at[tuple(r["site"])].append(n)
    in_pair = {n for pq in B.pairs for n in pq}
    fzb = set((getattr(B, "_frozen", None) or {}).get("balls") or ())     # issue 299: level 1's signals stay as laid
    small_set = list(win["balls"])
    free_low = sorted(n for n, b in B.balls.items() if b.kind == "low" and (raw.get(n) or {}).get("site")
                     and (tuple(raw[n]["site"]) in vsite or _empty_in(B, raw[n]["site"], inbox))
                     and raw[n].get("layer") not in (None, pad) and n not in in_pair and n not in fzb)
    free_pl = []
    # issue 259: the one way left of issue 235 / 258 (the variants "A" / "B", the relay and [solve] small_window_* went):
    full = True                                              # step 7 ("C"): nothing fixed inside the window
    hold_ok = False                                          # a line not laid keeps nothing
    frozen = True                                            # step 8: the window's paths used as solved (integral)
    lines_on = True                                          # issue 258
    thin_ok = False                                          # a laid line starts at 0.2 (but in issue 258's retries)
    if thin is not None:                                     # issue 258: a line tried again with a thin start
        thin_ok = thin
    # step 8: a window's line on every layer of its [[track]] entry (with prefer the assignment had only those)
    lay_of = lambda n: ([L for L in B.balls[n].win_layers if L in B.layers]
                        if n in win["balls"] and getattr(B.balls[n], "win_layers", None) else list(B.balls[n].layers))
    pairs_free, via_free, must_free, hi_free, must_lead, cap_alt = [], [], [], [], set(), {}
    C_ = getattr(B, "cap_cands", None)
    must_fix = {(tuple(k[0]), k[1]) for k in cfx["must"]}   # the parts' vias that stay (all, but in "C" those of parts
    if full:                                                 # with another candidate at their pose)
        if C_ is not None and chosen:
            same = lambda c, r: (c["type"] == r["type"] and c["theta"] == r["theta"] and abs(c["centre"][0] - r["centre"][0]) < 1e-6
                                 and abs(c["centre"][1] - r["centre"][1]) < 1e-6)
            for k in chosen:
                r = C_.cands[k]
                ss_ = [tuple(r["gnd"]["site"])] + ([tuple(r["rail"]["site"])] if r["rail"]["site"] is not None else [])
                if any(s_ in vsite for s_ in ss_):
                    alts = [j for j, c in enumerate(C_.cands) if same(c, r)]
                    if len(alts) > 1:
                        cap_alt[k] = alts
            must_fix = set()
            for k in chosen:
                if k in cap_alt:
                    continue
                r, T_ = C_.cands[k], C_.types[C_.cands[k]["type"]]
                must_fix.add((tuple(r["gnd"]["site"]), T_["gnd"]))
                if r["rail"]["site"] is not None:
                    must_fix.add((tuple(r["rail"]["site"]), T_["rail"]))
        free_pl = sorted(n for n, b in B.balls.items() if b.kind == "plane" and (raw.get(n) or {}).get("site")
                         and tuple(raw[n]["site"]) in vsite and len(at[tuple(raw[n]["site"])]) == 1)
        hi_free = sorted(n for n, b in B.balls.items() if b.kind == "signal" and (raw.get(n) or {}).get("site")
                         and tuple(raw[n]["site"]) in vsite and raw[n].get("layer") not in (None, pad) and n not in in_pair
                         and n not in fzb)
        free_low = sorted(set(free_low) | set(hi_free))
        for p_, q_ in B.pairs:
            rp, rq = raw.get(p_) or {}, raw.get(q_) or {}
            if not (rp.get("site") and rq.get("site")) or rp.get("layer") in (None, pad) or rp.get("layer") != rq.get("layer") \
                    or {p_, q_} & fzb:
                continue
            if tuple(rp["site"]) in vsite and tuple(rq["site"]) in vsite and p_ in paths and q_ in paths:
                pairs_free.append((p_, q_))
        via_free = sorted(n for n, b in B.balls.items() if b.kind == "via" and (raw.get(n) or {}).get("site")
                          and tuple(raw[n]["site"]) in vsite and n not in fzb)
        joined_to = {r_.get("join") for r_ in sfix["balls"].values() if r_.get("join")}
        for n, r_ in sorted(sfix["balls"].items()):
            if not r_.get("nodes") or r_.get("join") or r_.get("layer") in (None, pad) or not r_.get("site"):
                continue
            if P.solve.get("lanes") == "choose" and B.balls[n].must:
                continue                                     # issue 249: with lanes = "choose" the must lanes stay; a
                                                             # best-effort lane level 2 took is laid again like one
            if tuple(r_["site"]) in vsite and all(inbox(tuple(q)) for q in r_["nodes"]):
                must_free.append(n)
                if n in joined_to:
                    must_lead.add(n)
    pair_of = {n: pq for pq in pairs_free for n in pq}
    free = set(small_set) | set(free_low) | set(free_pl) | set(pair_of) | set(via_free) | set(must_free)
    # the other balls whose track starts in the window (via site fixed, not a pair, not a must lane): their paths are
    # free there (a class flow, as the low-priority balls'); a fixed path would hold its lattice points against the lanes
    start_in = lambda n: n in paths and paths[n][0] != pad and inbox(paths[n][1][0])
    path_free = sorted(n for n, b in B.balls.items() if n not in free and n not in in_pair and n not in fzb and start_in(n)
                       and (raw.get(n) or {}).get("site") and not (sfix["balls"].get(n) or {}).get("nodes")
                       and b.kind in ("signal", "low", "track", "via"))
    rel_only = set()
    if lines_on:                                             # issue 258: a best-effort line of the field that is not a
        rel_only = {n for n in path_free if B.balls[n].kind == "track" and not B.balls[n].must}   # window line: a line
        path_free = [n for n in path_free if n not in rel_only]   # released as it is (its own flow, REL_LEN per mm, its
        small_set += sorted(rel_only)                             # via and layer as they are; never laid here)
        free |= rel_only
        lay0 = lay_of
        lay_of = lambda n: [paths[n][0]] if n in rel_only else lay0(n)
    pass_set = []                                          # step 7: tracks from outside: their part inside laid again,
    for n, (L, nd) in sorted(paths.items()) if full else ():  # their entry kept
        if L == pad or n in free or n in path_free or n in in_pair or n in fzb or (sfix["balls"].get(n) or {}).get("nodes"):
            continue
        idx = [i for i, q in enumerate(nd) if inbox(q)]
        if idx and idx[0] > 0 and (lines_on or idx == list(range(idx[0], idx[-1] + 1))):
            pass_set.append((n, L, idx[0], idx[-1]))         # (issue 258: also one that leaves and comes back: its gaps)
    pass_names = {n for n, _, _, _ in pass_set}
    # issue 258: a relaid class track whose old path leaves the box and comes back: each stretch outside (a gap) is kept
    # as it was, the track leaves by its old point there (a sink of its class) and comes back where it did (a pinned
    # source); its last way out as before
    segs = {}
    if lines_on:
        for n in sorted(set(free_low) | set(path_free) | pass_names):
            if n in paths and paths[n][0] != pad:
                segs[n] = _segments(paths[n][1], inbox)
    fixed_via = {s: [n for n in ns if n not in free] for s, ns in at.items()}
    fixed_via = {s: ns for s, ns in fixed_via.items() if ns}
    # the pad-layer sites the fixed pad-layer tracks pass (a via there would close them)
    l1_nodes = {q for n, (L, nd) in paths.items() if L == pad and n not in free for q in nd}
    tie_off, diag_off = collections.defaultdict(set), set()  # site -> nets it may hold (a fixed tie beside it)
    for p, q in ties:
        k = model.tie_key(B, p, q)
        if k[0] == "d":
            diag_off.add(tuple(k[1]))
        elif B.tie_keep:
            for s in k:
                tie_off[tuple(s)].add(B.balls[p].net)
    FZ = getattr(B, "_frozen", None) or {"bend": (), "lone": {}}     # issue 299: no via more beside a bend of level 1's
    banned = set(tuple(s) for s in (sfix.get("free") or ())) | set(model.lane_mids(B, sfix)) | set(FZ["bend"])     # tracks
    pblocks = sorted((getattr(B, "pad_blocks", None) or {}).items())
    must_v = {(tuple(k[0]), k[1]) for k in cfx["must"]}

    def allowed(n, s, cur):
        b = B.balls[n]
        if s == cur:
            return True
        if len(s) != 2 or s not in vsite or s in l1_nodes or s in fixed_via or s in banned or s in diag_off:
            return False
        if B.is_edge(s) or s in B.avoid:
            return False
        if s in cfx["closed"] and (b.net is None or b.net not in cfx["closed"][s]):
            return False
        if s in tie_off and b.net not in tie_off[s]:
            return False
        for net_, pb in pblocks:                             # another net's pad block (issue 196 part 2): a via there
            if net_ != b.net and pb["region"].contains(B.via_xy(s), pb["margin"]):     # cuts it (full run: VDD_LOGIC)
                return False
        return True
    M = model.Lp(P, "window")                                # issue 245: the solve class
    tag, tags = ["balls"], []                                # a debugging aid: each row's block (diagnose())
    _con = M.con

    def con(terms, lo, hi):
        _con(terms, lo, hi)
        tags.append(tag[0])
    M.con = con
    slack = {}

    def lose(n):
        """elastic (a debugging aid): a ball may stay in at a price far above everything else; the solution names it."""
        if not elastic:
            return []
        slack[n] = M.var(gain=-1e4)
        return [(slack[n], 1.0)]
    pin = lambda: M.var(lb=1.0, ub=1.0)
    site_terms, u = collections.defaultdict(list), {}
    term_net = {}                                            # (site, var) -> the net of that via (one via per site;
                                                             # the balls on it: _one_ball_rows, issue 240)
    more_at = {}                                             # issue 252 ([caps] more_vias): a part's via no ball's own
    if P.caps.get("more_vias") and getattr(B, "cap_fix", None):     # holds stays where it is, as a fixed via
        for m_ in model.more_vias_of(B, raw):
            s_ = tuple(m_["site"])
            if s_ not in fixed_via:
                more_at[s_] = m_["net"]
    for m_ in model.own_vias_of(B, raw):                     # issue 295: a part's own via stays too, as a fixed via
        if tuple(m_["site"]) not in fixed_via:
            more_at[tuple(m_["site"])] = m_["net"]
    for s, net in sorted(more_at.items()):
        u[s, net] = pin()
        site_terms[s].append((u[s, net], 1.0))
        term_net[s, u[s, net]] = net
    for s, ns in sorted(fixed_via.items(), key=lambda kv: (len(kv[0]), kv[0])):
        for net in sorted({B.balls[n].net for n in ns}, key=str):
            u[s, net] = pin()
            site_terms[s].append((u[s, net], 1.0))
            term_net[s, u[s, net]] = net
    z, a = {}, {}                                            # (ball, site, layer) / (ball, site) -> var
    cur = {n: tuple(raw[n]["site"]) for n in free}
    cands = {}
    for n in small_set + free_low:
        b = B.balls[n]
        ss = [s for s in b.sites if allowed(n, tuple(s), cur[n])]
        if (cur[n], b.net) in must_fix or n in rel_only:     # a placed part's via (full run: H22, C72 / C74's VCCA_1V8)
            ss = [cur[n]]
        lay = [L for L in lay_of(n) if L != pad]
        pf_ = getattr(b, "prefer", None) if n in small_set and n not in rel_only else None  # step 8: off its prefer, MOVE (a tie-break, far
        cands[n] = ss                                                  # below the 0.2 a layer change can give)
        row = []
        for s in ss:
            for L in lay:
                z[n, s, L] = M.var(integer=True, gain=-(MOVE if s != cur[n] else 0.0) - (MOVE if pf_ and L not in pf_ else 0.0))
                row.append((z[n, s, L], 1.0))
                site_terms[s].append((z[n, s, L], 1.0))
                term_net[s, z[n, s, L]] = b.net
        M.con(row + lose(n), 1.0, 1.0)                       # out, as now (hard)
    netterms = collections.defaultdict(list)                # (site, net) -> the free variables of a via of net there
    for (n, s, L), var in z.items():
        netterms[s, B.balls[n].net].append(var)
    km, o_, kpair, uv = {}, {}, {}, {}
    for n in must_free:                                      # step 7: a must lane kept (km) or laid again at its width
        b, r_ = B.balls[n], sfix["balls"][n]
        L = r_["layer"]
        ss = [cur[n]] if (n in must_lead or (cur[n], b.net) in must_fix) else [tuple(s) for s in b.sites if allowed(n, tuple(s), cur[n])]
        cands[n] = ss
        row = []
        for s in ss:
            z[n, s, L] = M.var(integer=True, gain=-(MOVE if s != cur[n] else 0.0))
            row.append((z[n, s, L], 1.0))
            site_terms[s].append((z[n, s, L], 1.0))
            term_net[s, z[n, s, L]] = b.net
            netterms[s, b.net].append(z[n, s, L])
        M.con(row, 1.0, 1.0)
        nd_ = [tuple(q) for q in r_["nodes"]]                # kept, it costs its own length (as laid again would)
        km[n] = M.var(integer=True, gain=-LEN * B.px * (len(nd_) - 1))
        M.con([(km[n], 1.0), (z[n, cur[n], L], -1.0)], -INF, 0.0)
    for n in via_free:                                       # step 7: a via-only ball's via
        b = B.balls[n]
        ss = [tuple(s) for s in b.sites if allowed(n, tuple(s), cur[n])]
        cands[n] = ss
        row = []
        for s in ss:
            o_[n, s] = M.var(integer=True, gain=-(MOVE if s != cur[n] else 0.0))
            row.append((o_[n, s], 1.0))
            site_terms[s].append((o_[n, s], 1.0))
            term_net[s, o_[n, s]] = b.net
            netterms[s, b.net].append(o_[n, s])
        M.con(row + lose(n), 1.0, 1.0)
    for pq in pairs_free:                                    # step 7: a pair kept (kp) or laid again as one unit from a
        p_, q_ = pq                                          # lattice point both its vias feed
        L0 = raw[p_]["layer"]
        ln_in = sum(1 for n in pq for a_, b_ in zip(paths[n][1], paths[n][1][1:]) if inbox(a_) and inbox(b_))
        kpair[pq] = M.var(integer=True, gain=-LOW_LEN * B.px * ln_in)       # kept, its own length in the window
        site_terms[cur[p_]].append((kpair[pq], 1.0)), site_terms[cur[q_]].append((kpair[pq], 1.0))
        term_net[cur[p_], kpair[pq]], term_net[cur[q_], kpair[pq]] = B.balls[p_].net, B.balls[q_].net
        row = [(kpair[pq], 1.0)]
        sp_ = [tuple(s_) for s_ in B.balls[p_].sites if allowed(p_, tuple(s_), cur[p_]) and len(s_) == 2]
        sq_ = [tuple(s_) for s_ in B.balls[q_].sites if allowed(q_, tuple(s_), cur[q_]) and len(s_) == 2]
        for L in [L_ for L_ in B.balls[p_].layers if L_ != pad and L_ in B.balls[q_].layers]:
            for a1 in sp_:
                adj_ = set(data.pair_adjacent(B, a1)) if p_ in getattr(B, "pair_cls", {}) else None   # a class pair's vias on adjacent
                for a2 in sq_:                                                        # sites (model: issue 226)
                    if a1 == a2 or (adj_ is not None and a2 not in adj_):
                        continue
                    for f in sorted(set(B.feed(L, a1)) & set(B.feed(L, a2))):
                        if inbox(f):
                            var = uv[pq, a1, a2, f, L] = M.var(integer=True, gain=-MOVE * ((a1 != cur[p_]) + (a2 != cur[q_])))
                            row.append((var, 1.0))
                            site_terms[a1].append((var, 1.0)), site_terms[a2].append((var, 1.0))
                            term_net[a1, var], term_net[a2, var] = B.balls[p_].net, B.balls[q_].net
        M.con(row + lose(p_), 1.0, 1.0)
    by_net = collections.defaultdict(list)
    for n in free_pl:
        b = B.balls[n]
        ss = [tuple(s) for s in b.sites if allowed(n, tuple(s), cur[n])]
        if (cur[n], b.net) in must_fix:
            ss = [cur[n]]
        cands[n] = ss
        row = []
        for s in ss:
            a[n, s] = M.var(integer=True, gain=-(MOVE if s != cur[n] else 0.0))
            row.append((a[n, s], 1.0))
            by_net[s, b.net].append((a[n, s], 1.0))
        M.con(row + lose(n), 1.0, 1.0)                       # its dog-bone, as now
    for (s, net), terms in sorted(by_net.items(), key=lambda kv: (len(kv[0][0]), kv[0][0], str(kv[0][1]))):
        if more_at.get(s) == net:                            # issue 252: a more via there already (pinned): a dog-bone
            continue                                         # of the net's ball may join it
        u[s, net] = M.var(integer=True)
        M.con([(u[s, net], 1.0)] + [(v_, -1.0) for v_, _ in terms], 0.0, 0.0)
        site_terms[s].append((u[s, net], 1.0))
        term_net[s, u[s, net]] = net
        netterms[s, net].append(u[s, net])
    tag[0] = 'one_ball'
    one_rows = _one_ball_rows(M, B, raw, cur, z, o_, uv, kpair)
    tag[0] = 'balls'
    cvar, alt_blocked = {}, set()                            # step 7: a part at its pose, its pads on another candidate's
    fixed_net = {(s, B.balls[n].net) for s, ns in fixed_via.items() for n in ns}      # vias
    users = collections.Counter()
    for k in (chosen or ()) if cap_alt else ():
        if k not in cap_alt:
            r, T_ = C_.cands[k], C_.types[C_.cands[k]["type"]]
            users[tuple(r["gnd"]["site"]), T_["gnd"], "ground"] += 1
            if r["rail"]["site"] is not None:
                users[tuple(r["rail"]["site"]), T_["rail"], "rail"] += 1
    per_use = collections.defaultdict(list)
    for k, alts in sorted(cap_alt.items()):
        row = []
        for j in alts:
            cj = cvar[k, j] = M.var(integer=True, gain=-(MOVE if j != k else 0.0))
            row.append((cj, 1.0))
            c, T_ = C_.cands[j], C_.types[C_.cands[j]["type"]]
            alt_blocked |= set(c.get("edges") or ())
            for role, key, net in (("rail", "rail", T_["rail"]), ("gnd", "ground", T_["gnd"])):
                if c[role]["site"] is None:
                    continue
                s_ = tuple(c[role]["site"])
                per_use[s_, net, key].append((cj, 1.0))
                if (s_, net) in fixed_net:
                    continue
                tt = netterms.get((s_, net), [])
                if not tt:
                    M.ub[cj] = 0.0
                else:
                    M.con([(cj, 1.0)] + [(t_, -1.0) for t_ in tt], -INF, 0.0)
            for q, nets in (c.get("forbid") or {}).items():
                q = tuple(q)
                other = [(t_, 1.0) for (s2, net2), ts in netterms.items() if s2 == q and net2 not in nets for t_ in ts]
                if any(s2 == q and net2 not in nets for s2, net2 in fixed_net):
                    M.ub[cj] = 0.0
                elif other:
                    M.con([(cj, 1.0)] + other, -INF, 1.0)
        M.con(row, 1.0, 1.0)
    for (s_, net, key), terms in per_use.items():
        M.con(terms, -INF, float(P.caps["per_via"][key]) - users[s_, net, key])
    v = {}
    for s in sorted(vsite | set(site_terms), key=lambda s: (len(s), s)):
        terms = site_terms.get(s, [])
        if any(M.lb[x_] != M.ub[x_] for x_, _ in terms):
            # v[s]: a via here, 0 / 1 (issue 235 step 8: the flank rows and the strips count vias, not balls). A net
            # with two terms here (a joined ball's lead free beside its fixed partner, V17 / V18) has one indicator
            # (y >= each term, y <= their sum); one net per site (v <= 1)
            per = collections.defaultdict(list)
            for x_, k in terms:
                per[term_net.get((s, x_))].append((x_, k))
            row = []
            for net_, tt in per.items():
                if len(tt) == 1:
                    row.append(tt[0])
                    continue
                y_ = M.var(integer=True)
                tag[0] = 'site_net'
                for x_, k in tt:
                    M.con([(x_, k), (y_, -1.0)], -INF, 0.0)
                M.con([(y_, 1.0)] + [(x_, -k) for x_, k in tt], -INF, 0.0)
                tag[0] = 'balls'
                row.append((y_, 1.0))
            v[s] = M.var()
            M.con([(v[s], 1.0)] + [(x_, -k) for x_, k in row], 0.0, 0.0)
        elif terms:
            v[s] = terms[0][0] if len(terms) == 1 else pin()
    tag[0] = 'clash'
    for p_, q_ in B.clash:                                   # an outward via and a via too near it
        if p_ in v and q_ in v and (M.lb[v[p_]] != M.ub[v[p_]] or M.lb[v[q_]] != M.ub[v[q_]]):
            M.con([(v[p_], 1.0), (v[q_], 1.0)], -INF, 1.0)
    tag[0] = 'neck'
    model._neck_pairs(M, B, site_terms, u, u, z, a)           # issue 213 (the fixed rows that do not hold: dropped below)
    if getattr(B, "one_side", None):
        model._one_side(M, B, site_terms, u, z, a)
    tag[0] = 'must_steps'
    for n_, r_ in sorted(sfix["balls"].items()):             # the must lanes' class-width strips (as assign keeps them)
        if not r_.get("nodes") or r_.get("thin") is None or n_ in must_free:
            continue
        for p_, q_ in model._wide_steps(r_):
            fl, width = B.flank(r_["layer"], min(p_, q_), max(p_, q_))
            m_ = data.max_vias(B, B.balls[n_].width, width)
            vq = [v[k] for k in fl if k in v]
            if not any(M.lb[x_] != M.ub[x_] for x_ in vq):
                continue
            ext = data.ext_side(B, r_["layer"], min(p_, q_), max(p_, q_), B.balls[n_].width) if m_ == 0 else []
            if ext:
                ev = [v[s_] for s_, _ in ext if s_ in v]
                if len(ev) == len(ext):
                    M.con([(x_, 1.0) for x_ in ev], -INF, float(len(ev) - 1))
            elif m_ == 1 and len(vq) == 2:
                M.con([(x_, 1.0) for x_ in vq], -INF, 1.0)
            elif m_ <= 0:
                for x_ in vq:
                    M.ub[x_] = 0.0
    tag[0] = 'flows'
    # ---- the flows of the window's layers
    lays = sorted({L for n in small_set + free_low for L in lay_of(n) if L != pad} | {paths[n][0] for n in path_free}
                  | {L for n in pair_of for L in B.balls[n].layers if L != pad} | {sfix["balls"][n]["layer"] for n in must_free}
                  | {L for _, L, _, _ in pass_set}           # issue 299: a layer with frozen tracks alone in the box: its
                  | {L for n, (L, nd) in paths.items() if n in fzb and L != pad and any(inbox(q) for q in nd)})     # strips
    freed_nodes = collections.defaultdict(set)
    for n in must_free:
        freed_nodes[sfix["balls"][n]["layer"]] |= {tuple(q) for q in sfix["balls"][n]["nodes"]}
    pf_set = set(path_free)
    lays_fz = {L for n, (L, _) in paths.items() if n in fzb}
    fuse, fnodes = collections.defaultdict(collections.Counter), collections.defaultdict(set)
    fthrough = collections.defaultdict(collections.Counter)
    for n, (L, nd) in paths.items():
        if n in free or n in pf_set or n in pass_names or L == pad:
            continue
        for q in nd:
            if inbox(q):
                fnodes[L].add(q)
                fthrough[L][q] += n not in fzb
        for p_, q_ in zip(nd, nd[1:]):
            if inbox(p_) and inbox(q_):
                fuse[L][_edge(p_, q_)] += n not in fzb
    for L, ld in (FZ.get("load") or {}).items():             # issue 299: the frozen tracks as every model counts them (a
        for (p_, q_), k_ in ld.items() if L != pad else ():  # must signal its k, a wide pair its class's)
            if inbox(p_) and inbox(q_):
                fuse[L][_edge(p_, q_)] += k_
        for q in list(fnodes[L]):
            fthrough[L][q] += model.frozen_at(B, L, q)
    vias_all = set(at)
    lcl_in = set()
    for m_ in sorted(s_ for s_ in vias_all if s_ in (getattr(B, "line_fx", None) or {})):
        lcl_in |= set(B.line_fx[m_]["in_closed"])
    shut_nodes = {(s[0], s[1]) for s in fixed_via if len(s) == 3 and s in B.empty_sites}     # an empty position's via
    # a via on an empty position closes its lattice point on every inner layer but to its own track (route's estart):
    # for a ball whose such via may stay or go, per layer the tracks arriving there (sources counted) <= 1 on the
    # layer it leaves on, 0 on the others, any number once it has gone
    estart = {}
    for n in path_free + free_low:
        s3 = tuple(raw[n]["site"])
        if len(s3) == 3 and s3 in B.empty_sites:
            estart[s3[0], s3[1]] = (n, s3)
    shut_nodes -= set(estart)
    out_closed = collections.defaultdict(set)
    for k in B.out_sites:
        if k in fixed_via:
            for L in lays:
                e = model.rim_edge(B, L, (k[0], k[1]))
                if e is not None:
                    out_closed[L].add(e)
    jblock = getattr(B, "_jblock", None) or {}
    f_s, f_w = {}, {}                                        # (ball, layer) -> {edge: (f1, f2)}: laid, thin / at 0.2
    f_o = {}                                                 # (ball, layer) -> {edge: (f1, f2)}: released (any track)
    src_o, sink_o, keep_v, src_w = {}, {}, {}, {}
    f_p = {}                                                 # (class, layer) -> {edge: (f1, f2)}
    f_m, f_u, src_m, pin_src = {}, {}, {}, {}
    blocked_pair, usink = [], {}                # step 7: must lanes, pair units, their starts
    gvar, bends, sinks_s, src_s, src_p, sink_p, ws_v = {}, {}, {}, {}, {}, {}, {}
    rows_of = collections.defaultdict(list)                  # (layer, edge) -> free track terms
    arrive_s, arrive_o = collections.defaultdict(list), collections.defaultdict(list)
    bal = collections.defaultdict(list)
    gap_pin = []                                             # issue 258: (flow, layer, point, var, angle, +1 in / -1 out)
    info = {"lays": lays, "one_ball": one_rows}
    if more_at:                                              # issue 252: the more vias held
        info["more_pins"] = sorted(more_at)
    for L in lays:
        blk = (set(map(tuple, sfix["nodes"].get(L, ()))) if sfix.get("nodes") else set()) - freed_nodes[L]
        sst = set(sfix["strips"].get(L, ())) if sfix.get("strips") else set()
        shut = set((getattr(B, "block_edges", None) or {}).get(L, ()))
        edges = [e for e in B.edges(L) if inbox(e[0]) and inbox(e[1])]
        nodes = sorted({q for e in edges for q in e})
        ok = {}
        for e in edges:
            p_, q_ = e
            closed = (p_ in shut_nodes or q_ in shut_nodes or model.cap_closed(B, L, p_, q_) or e in jblock.get(L, ())
                      or (L == cfx.get("layer") and e in alt_blocked)
                      or p_ in blk or q_ in blk or e in sst or e in lcl_in or e in shut or e in out_closed[L])
            ok[e] = not closed
        smalls = [n for n in small_set if L in lay_of(n)]
        phcls = sorted({B.balls[n].cls for n in free_low if L in B.balls[n].layers} | {B.balls[n].cls for n in path_free if paths[n][0] == L}
                       | {B.balls[n].cls for n, LL, _, _ in pass_set if LL == L})
        musts = [n for n in must_free if sfix["balls"][n]["layer"] == L]
        upairs = [pq for pq in pairs_free if L in B.balls[pq[0]].layers and L in B.balls[pq[1]].layers]
        ln = lambda e: math.hypot((e[1][0] - e[0][0]) * B.px, (e[1][1] - e[0][1]) * B.py)
        for n in smalls:                                     # laid: thin from its via, then 0.2 to the rim (once, as
            f_s[n, L], f_w[n, L] = {}, {}                    # the lanes' thin start; a thin step between two wide runs
            if n in rel_only:                                # gave the geometry step pieces below its minimum)
                continue                                     # (issue 258: a line released as it is: never laid here)
            for e in edges:
                if ok[e]:
                    f1 = M.var(integer=True, gain=-LEN * ln(e), ub=1.0 if thin_ok else 0.0)
                    f2 = M.var(integer=True, gain=-LEN * ln(e), ub=1.0 if thin_ok else 0.0)
                    f_s[n, L][e] = (f1, f2)
                    rows_of[L, e] += [(f1, 1.0), (f2, 1.0)]
                    bal[("s", n), L, e[0]] += [(f1, -1.0), (f2, 1.0)]
                    bal[("s", n), L, e[1]] += [(f1, 1.0), (f2, -1.0)]
                    arrive_s[L, e[1]].append((f1, 1.0)), arrive_s[L, e[0]].append((f2, 1.0))
                    if data.max_vias(B, WIDTH, B.flank(L, *e)[1]) >= 0:      # at 0.2 the track takes two tracks of
                        w1 = M.var(integer=True, gain=(G_02 - LEN) * ln(e))  # the strip (k = 2, as issue 178's wide
                        w2 = M.var(integer=True, gain=(G_02 - LEN) * ln(e))  # units at 0.65 mm)
                        f_w[n, L][e] = (w1, w2)
                        rows_of[L, e] += [(w1, 2.0), (w2, 2.0)]
                        bal[("w", n), L, e[0]] += [(w1, -1.0), (w2, 1.0)]
                        bal[("w", n), L, e[1]] += [(w1, 1.0), (w2, -1.0)]
                        arrive_s[L, e[1]].append((w1, 1.0)), arrive_s[L, e[0]].append((w2, 1.0))
            for q in nodes:                                  # thin turns to 0.2 at a point inside, never back
                if not B.rim_sides(L, q):
                    cv = M.var(integer=True)
                    bal[("s", n), L, q].append((cv, -1.0)), bal[("w", n), L, q].append((cv, 1.0))
        for n in smalls:                                     # released: a track like any other (its own flow, so that
            f_o[n, L] = {}                                   # the count holds per ball)
            for e in edges:
                if ok[e]:
                    k_len = REL_LEN if n in rel_only else LEN
                    f1, f2 = M.var(gain=-k_len * ln(e), integer=frozen), M.var(gain=-k_len * ln(e), integer=frozen)
                    f_o[n, L][e] = (f1, f2)
                    rows_of[L, e] += [(f1, 1.0), (f2, 1.0)]
                    bal[("o", n), L, e[0]] += [(f1, -1.0), (f2, 1.0)]
                    bal[("o", n), L, e[1]] += [(f1, 1.0), (f2, -1.0)]
                    own_ = arrive_s if released_own(lines_on, n, rel_only) else arrive_o     # (a released lane's points its own)
                    own_[L, e[1]].append((f1, 1.0)), own_[L, e[0]].append((f2, 1.0))
        for n in musts:                                      # step 7: a must lane laid again at its own width all the way
            wd = B.balls[n].width
            ku = float(math.ceil((wd + B.rules["clearance"]) / (B.track + B.rules["clearance"]) - 1e-9))
            f_m[n] = {}
            for e in edges:
                if ok[e] and data.max_vias(B, wd, B.flank(L, *e)[1]) >= 0:
                    w1, w2 = M.var(integer=True, gain=-LEN * ln(e)), M.var(integer=True, gain=-LEN * ln(e))
                    f_m[n][e] = (w1, w2)
                    rows_of[L, e] += [(w1, ku), (w2, ku)]
                    bal[("m", n), L, e[0]] += [(w1, -1.0), (w2, 1.0)]
                    bal[("m", n), L, e[1]] += [(w1, 1.0), (w2, -1.0)]
                    arrive_s[L, e[1]].append((w1, 1.0)), arrive_s[L, e[0]].append((w2, 1.0))
            r_ = sfix["balls"][n]                            # kept: its points its own, its steps' free sides kept
            nd_ = [tuple(q) for q in r_["nodes"]]
            for q in nd_:
                if not B.rim_sides(L, q):
                    arrive_s[L, q].append((km[n], 1.0))
            for p_, q_ in model._wide_steps(r_) if r_.get("thin") is not None else ():
                # kept, the rows its fixed lane has (must_steps above: an extension side, one flank of two, none)
                fl_, width_ = B.flank(L, min(p_, q_), max(p_, q_))
                m_ = data.max_vias(B, wd, width_)
                vq = [v[k] for k in fl_ if k in v]
                ext = data.ext_side(B, L, min(p_, q_), max(p_, q_), wd) if m_ == 0 else []
                if not any(M.lb[x_] != M.ub[x_] for x_ in vq + [v[s_] for s_, _ in ext if s_ in v]):
                    continue                                 # (vias that cannot move: the state as it is)
                if ext:
                    ev = [v[s_] for s_, _ in ext if s_ in v]
                    if len(ev) == len(ext):
                        M.con([(x_, 1.0) for x_ in ev] + [(km[n], 1.0)], -INF, float(len(ev)))
                elif m_ == 1 and len(vq) == 2:
                    M.con([(x_, 1.0) for x_ in vq] + [(km[n], 1.0)], -INF, 2.0)
                elif m_ <= 0:
                    for x_ in vq:
                        M.con([(x_, 1.0), (km[n], 1.0)], -INF, 1.0)
        for pq in upairs:                                    # step 7: a pair's unit (two tracks of every strip)
            f_u[pq, L] = {}
            for e in edges:
                if ok[e]:
                    u1, u2 = M.var(integer=True, gain=-2 * LOW_LEN * ln(e)), M.var(integer=True, gain=-2 * LOW_LEN * ln(e))
                    f_u[pq, L][e] = (u1, u2)
                    rows_of[L, e] += [(u1, 2.0), (u2, 2.0)]
                    bal[("u", pq), L, e[0]] += [(u1, -1.0), (u2, 1.0)]
                    bal[("u", pq), L, e[1]] += [(u1, 1.0), (u2, -1.0)]
                    arrive_o[L, e[1]].append((u1, 2.0)), arrive_o[L, e[0]].append((u2, 2.0))
        for pq in pairs_free:                                # a kept pair: its two paths as they are, in its strips
            if raw[pq[0]]["layer"] != L:
                continue
            cnt_e, cnt_n = collections.Counter(), collections.Counter()
            for n in pq:
                nd_ = paths[n][1]
                for q in nd_:
                    if inbox(q):
                        cnt_n[q] += 1
                for p_, q_ in zip(nd_, nd_[1:]):
                    if inbox(p_) and inbox(q_):
                        cnt_e[_edge(p_, q_)] += 1
            for e, c_ in cnt_e.items():
                rows_of[L, e].append((kpair[pq], float(c_)))
            for q, c_ in cnt_n.items():
                arrive_o[L, q].append((kpair[pq], float(c_)))
            na, nb = paths[pq[0]][1], paths[pq[1]][1]        # the paths step's pair rule: a unit's lone stretches and
            ou_ = (units0 or {}).get(L, {}).get(pq[0])       # meeting point are the pair's (issue 164 `block`; a pair
            meet = tuple(ou_["meet"]) if ou_ else None        # that is not a unit has neither)
            if meet is not None and meet in na and meet in nb:
                own_ = set(na[:na.index(meet) + 1]) | set(nb[:nb.index(meet) + 1])
                # a point another track passes now stays shared (the paths step drew it so); no new track there
                busy = {q for m_, (L2, nd2) in paths.items() if L2 == L and m_ not in pq for q in nd2}
                blocked_pair.append((pq, L, sorted(q for q in own_ if inbox(q) and q not in busy)))
        for k in phcls:
            f_p[k, L] = {}
            for e in edges:
                if ok[e]:
                    cap0 = float(B.caps(L, B.flank(L, *e)[1])[0])
                    f1, f2 = M.var(ub=cap0, gain=-LOW_LEN * ln(e), integer=frozen), M.var(ub=cap0, gain=-LOW_LEN * ln(e), integer=frozen)
                    f_p[k, L][e] = (f1, f2)
                    rows_of[L, e] += [(f1, 1.0), (f2, 1.0)]
                    bal[("p", k), L, e[0]] += [(f1, -1.0), (f2, 1.0)]
                    bal[("p", k), L, e[1]] += [(f1, 1.0), (f2, -1.0)]
                    arrive_o[L, e[1]].append((f1, 1.0)), arrive_o[L, e[0]].append((f2, 1.0))
        tag[0] = 'strips'
        # the strips: free tracks + fixed tracks <= the capacity with the vias at their sides
        extra = []
        for e in edges:
            terms = rows_of.get((L, e), [])
            if not terms and not (e in fuse[L] and L in lays_fz):     # (issue 299: a strip of frozen tracks alone counts too:
                continue                                     # the vias beside it move)
            fl, width = B.flank(L, *e)
            caps = B.caps(L, width)
            vq = model.flank_vias(B, L, e, v)
            c0_, pieces = model._in_cap(B, caps, vq)
            fx = float(fuse[L].get(e, 0))
            if pieces is None:                               # convex: the product of the two sides
                both = M.var()
                M.con([(both, 1.0)] + [(x_, -1.0) for x_, _ in vq[0]], -INF, 0.0)
                M.con([(both, 1.0)] + [(x_, -1.0) for x_, _ in vq[1]], -INF, 0.0)
                M.con([(both, 1.0)] + [(x_, -1.0) for x_, _ in vq[0] + vq[1]], -1.0, INF)
                pc = [(x_, float(caps[0] - caps[1])) for side in vq for x_, _ in side] + [(both, -float(caps[0] - 2 * caps[1] + caps[2]))]
                M.con(terms + pc, -INF, c0_ - fx)
                continue
            M.con(terms + [(x_, k_) for x_, k_ in pieces[0] if x_ is not None], -INF, c0_ - fx)
            if len(pieces) > 1:
                rhs = caps[1] + (caps[1] - caps[2])
                M.con(terms + [(x_, k_) for x_, k_ in pieces[1] if x_ is not None], -INF, float(rhs) - fx)
        tag[0] = 'sources'
        # the sources: a free ball's track starts at a feed point of its via on the layer it leaves on
        for n in smalls + [m for m in free_low if L in B.balls[m].layers]:
            kind = ("s", n) if n in small_set else ("p", B.balls[n].cls)
            for s in cands[n]:
                if (n, s, L) not in z:
                    continue
                row = []
                for q in B.feed(L, s):
                    if not inbox(q) or q in blk or q in shut_nodes:
                        continue
                    x_ = M.var(integer=n in small_set or frozen,
                               ub=1.0 if ((thin_ok and n not in rel_only) or n not in small_set) else 0.0)
                    if n in small_set:
                        src_s[n, s, L, q] = x_
                        keep_v.setdefault(n, []).append((x_, 1.0))
                        if f_w.get((n, L)):                  # laid at 0.2 from its via on
                            xw = src_w[n, s, L, q] = M.var(integer=True)
                            keep_v[n].append((xw, 1.0))
                            row.append((xw, 1.0))
                            bal[("w", n), L, q].append((xw, 1.0))
                            arrive_s[L, q].append((xw, 1.0))
                        xo = src_o[n, s, L, q] = M.var(integer=frozen)
                        row.append((xo, 1.0))
                        bal[("o", n), L, q].append((xo, 1.0))
                        (arrive_s if released_own(lines_on, n, rel_only) else arrive_o)[L, q].append((xo, 1.0))
                    else:
                        src_p[n, s, L, q] = x_
                    row.append((x_, 1.0))
                    bal[kind, L, q].append((x_, 1.0))
                    (arrive_s if n in small_set else arrive_o)[L, q].append((x_, 1.0))
                M.con(row + [(z[n, s, L], -1.0)], 0.0, 0.0)
        for n in musts:
            r_ = sfix["balls"][n]
            for s in cands[n]:
                row = []
                for q in B.feed(L, s):
                    if not inbox(q) or q in blk or q in shut_nodes:
                        continue
                    x_ = src_m[n, s, q] = M.var(integer=True)
                    row.append((x_, 1.0))
                    bal[("m", n), L, q].append((x_, 1.0))
                    arrive_s[L, q].append((x_, 1.0))
                M.con(row + [(z[n, s, L], -1.0)] + ([(km[n], 1.0)] if s == cur[n] else []), 0.0, 0.0)
        for (pq, a1, a2, f, LL), var in uv.items():
            if LL == L:
                bal[("u", pq), L, f].append((var, 1.0))
                arrive_o[L, f].append((var, 2.0))
        for n, LL, i0, i1 in pass_set:                       # step 7: a track from outside enters where it does
            if LL == L:
                x_ = pin_src[n] = M.var(lb=1.0, ub=1.0)
                q = paths[n][1][i0]
                bal[("p", B.balls[n].cls), L, q].append((x_, 1.0))
                arrive_o[L, q].append((x_, 1.0))
        tag[0] = 'src_pathfree'
        for n in path_free:
            if paths[n][0] != L:
                continue
            row = []
            for q in B.feed(L, tuple(raw[n]["site"])):
                if not inbox(q) or q in blk or q in shut_nodes:
                    continue
                x_ = M.var(integer=frozen)
                src_p[n, tuple(raw[n]["site"]), L, q] = x_
                row.append((x_, 1.0))
                bal[("p", B.balls[n].cls), L, q].append((x_, 1.0))
                arrive_o[L, q].append((x_, 1.0))
            M.con(row + lose(n), 1.0, 1.0)                   # out, as now (its site and layer as they are)
        tag[0] = 'estart'
        for q, (n, s3) in sorted(estart.items()):
            terms = arrive_o.get((L, q), []) + arrive_s.get((L, q), [])
            if not terms:
                continue
            if n in pf_set:                                  # it stays
                M.con(terms, -INF, 1.0 if paths[n][0] == L else 0.0)
            else:
                here = [(z[n, s3, L], -1.0)] if (n, s3, L) in z else []
                stay = [(z[k], BIG) for k in z if k[0] == n and k[1] == s3]
                M.con(terms + here + stay, -INF, BIG)
        tag[0] = 'sinks'
        # the sinks: a rim point of a side the class may leave by (in the window: its own side), and for a low-priority ball
        # whose baseline path left the window elsewhere, the point where it did
        for n in smalls:
            sides = B.classes[B.balls[n].cls]["sides"]
            for q in nodes:
                rs = B.rim_sides(L, q)
                if rs and any(s_ in sides for s_ in rs):
                    sk = M.var(integer=True)
                    sinks_s[n, L, q] = sk
                    bal[("s", n), L, q].append((sk, -1.0))
                    skw = M.var(integer=True)
                    bal[("w", n), L, q].append((skw, -1.0))
                    so = sink_o[n, L, q] = M.var(integer=frozen)
                    bal[("o", n), L, q].append((so, -1.0))
            if n in paths and paths[n][0] == L and not (lines_on and len(_segments(paths[n][1], inbox)) > 1):
                nd = paths[n][1]                             # released, it may leave the window where it does now
                for p_, q_ in zip(nd, nd[1:]):               # (issue 258: not by a way that comes back)
                    if inbox(p_) and not inbox(q_):
                        so = sink_o[n, L, p_] = M.var(integer=frozen)
                        bal[("o", n), L, p_].append((so, -1.0))
                        break
        for n in musts:
            sides = B.classes[B.balls[n].cls]["sides"]
            for q in nodes:
                rs = B.rim_sides(L, q)
                if rs and any(s_ in sides for s_ in rs):
                    bal[("m", n), L, q].append((M.var(integer=True), -1.0))
        for pq in upairs:
            sides = B.classes[B.balls[pq[0]].cls]["sides"]
            for q in nodes:
                rs = B.rim_sides(L, q)
                if rs and any(s_ in sides for s_ in rs):
                    us_ = usink[pq, L, q] = M.var(integer=True)
                    bal[("u", pq), L, q].append((us_, -1.0))
            nd_ = paths[pq[0]][1]
            for i_, (p_, q_) in enumerate(zip(nd_, nd_[1:])):
                if inbox(p_) and not inbox(q_) and raw[pq[0]]["layer"] == L:
                    # step 8 (frozen): the unit goes on by the old one's way out only where that was the unit's own way
                    ou_ = (units0 or {}).get(L, {}).get(pq[0])
                    back_ = lines_on and any(inbox(q2) for q2 in nd_[i_ + 1:])     # (issue 258: a way that comes back)
                    if not back_ and (not frozen or (ou_ and tuple(ou_["meet"]) in nd_[:i_ + 1])):
                        us_ = usink[pq, L, p_] = M.var(integer=True)
                        bal[("u", pq), L, p_].append((us_, -1.0))
                    break
        bnd = collections.Counter()
        for n, LL, i0, i1 in pass_set:
            q = paths[n][1][i1]
            if LL == L and not B.rim_sides(L, q):
                bnd[B.balls[n].cls, q] += 1
        for m, sg in sorted(segs.items()):                   # issue 258: the gaps (each its way out and back)
            nd = paths[m][1]
            if paths[m][0] != L:
                continue
            for (a_, b_), (a2, b2) in zip(sg, sg[1:]):      # leaves at nd[b_], comes back at nd[a2] (both pinned)
                k_ = ("p", B.balls[m].cls)
                xo_, xi_ = M.var(lb=1.0, ub=1.0), M.var(lb=1.0, ub=1.0)
                gap_pin.append((k_, L, nd[b_], xo_, _ang(nd[b_], nd[b_ + 1]), -1))
                gap_pin.append((k_, L, nd[a2], xi_, _ang(nd[a2], nd[a2 - 1]), 1))
                bal[k_, L, nd[b_]].append((xo_, -1.0))
                bal[k_, L, nd[a2]].append((xi_, 1.0))
                arrive_o[L, nd[a2]].append((xi_, 1.0))
            if m not in pass_names and sg and sg[-1][1] + 1 < len(nd):
                bnd[B.balls[m].cls, nd[sg[-1][1]]] += 1      # its last way out
        for m in free_low + path_free:
            if m in segs:
                continue
            if m in paths and paths[m][0] == L:
                nd = paths[m][1]
                for p_, q_ in zip(nd, nd[1:]):
                    if inbox(p_) and not inbox(q_):
                        bnd[B.balls[m].cls, p_] += 1
                        break
        for k in phcls:
            sides = B.classes[k]["sides"]
            for q in nodes:
                rs = B.rim_sides(L, q)
                ub = INF if (rs and any(s_ in sides for s_ in rs)) else float(bnd.get((k, q), 0))
                if ub > 0:
                    sk = M.var(ub=ub, integer=frozen)
                    sink_p[k, L, q] = sk
                    bal[("p", k), L, q].append((sk, -1.0))
        tag[0] = 'excl'
        # a small supply's point is its own: no other track and no fixed track there
        if (smalls or musts) and EXCLUSIVE:
            for q in excl_points(B, L, nodes, lines_on):
                ws = ws_v[L, q] = M.var(integer=True, ub=0.0 if (q in fnodes[L] or q in blk) else 1.0)
                if arrive_s.get((L, q)):
                    M.con(arrive_s[L, q] + [(ws, -1.0)], -INF, 0.0)
                if arrive_o.get((L, q)):
                    M.con(arrive_o[L, q] + [(ws, BIG)], -INF, BIG)
        tag[0] = 'turns_g'
        # turns and the steps at 0.2
        for n in smalls:
            fe, fw = f_s[n, L], f_w[n, L]
            use = lambda e: [(fe[e][0], 1.0), (fe[e][1], 1.0)] + ([(fw[e][0], 1.0), (fw[e][1], 1.0)] if e in fw else [])
            for q in nodes:
                if B.rim_sides(L, q):
                    continue
                hs = [_edge(q, (q[0] + d, q[1])) for d in (-1, 1)]
                vs = [_edge(q, (q[0], q[1] + d)) for d in (-1, 1)]
                hs, vs = [e for e in hs if e in fe], [e for e in vs if e in fe]
                if hs and vs:
                    bv = M.var(gain=-BEND)
                    bends[n, L, q] = bv
                    for eh in hs:
                        for ev in vs:
                            M.con(use(eh) + use(ev) + [(bv, -1.0)], -INF, 1.0)
            for e in fw:
                fl, width = B.flank(L, *e)
                m_ = data.max_vias(B, WIDTH, width)
                g = [(fw[e][0], 1.0), (fw[e][1], 1.0)]               # (the step at 0.2, either way)
                gvar[n, L, e] = fw[e]
                sides_ = model.flank_vias(B, L, e, v)
                if m_ == 2 or not sides_:
                    continue
                if m_ == 1:                                  # one flank free (a flank without a site is free)
                    if len(sides_) == 2:
                        M.con(g + [(x_, 1.0) for side in sides_ for x_, _ in side], -INF, 2.0)
                else:
                    ext = data.ext_side(B, L, e[0], e[1], WIDTH)
                    if ext:
                        ev = [v[s_] for s_, _ in ext if s_ in v]
                        if len(ev) == len(ext):
                            M.con(g + [(x_, 1.0) for x_ in ev], -INF, float(len(ev)))
                    else:
                        for side in sides_:
                            M.con(g + [(x_, 1.0) for x_, _ in side], -INF, 1.0)
        for n in musts:                                      # a must lane's steps at its width: the vias beside them
            wd = B.balls[n].width
            for e, (w1, w2) in f_m.get(n, {}).items():
                m_ = data.max_vias(B, wd, B.flank(L, *e)[1])
                sd_ = model.flank_vias(B, L, e, v)
                g = [(w1, 1.0), (w2, 1.0)]
                if m_ == 2 or not sd_:
                    continue
                if m_ == 1:
                    if len(sd_) == 2:
                        M.con(g + [(x_, 1.0) for side in sd_ for x_, _ in side], -INF, 2.0)
                else:
                    ext = data.ext_side(B, L, e[0], e[1], wd)
                    ev = [v[s_] for s_, _ in ext if s_ in v]
                    if ext and len(ev) == len(ext):
                        M.con(g + [(x_, 1.0) for x_ in ev], -INF, float(len(ev)))
                    elif not ext:
                        for side in sd_:
                            M.con(g + [(x_, 1.0) for x_, _ in side], -INF, 1.0)
    if lines_on:                                             # issue 258: a laid lane laid again is never shorter (its
        tag[0] = 'lane_len'                                  # length at its width in the window; a cycle that pads it
        for n in must_free:                                  # out is caught after the solve: keep_lanes)
            nd_ = [tuple(q) for q in sfix["balls"][n]["nodes"]]
            old_ = sum(math.hypot((b_[0] - a_[0]) * B.px, (b_[1] - a_[1]) * B.py) for a_, b_ in zip(nd_, nd_[1:]))
            terms = [(w_, math.hypot((e[1][0] - e[0][0]) * B.px, (e[1][1] - e[0][1]) * B.py))
                     for e, ww in f_m.get(n, {}).items() for w_ in ww]
            M.con(terms + [(km[n], old_)], old_ - 1e-6, INF)
            if n in keep_lanes:
                M.lb[km[n]] = 1.0
    tag[0] = 'hold'
    # a line not laid keeps what it has (issue 235 step 2): its via site and layer, its path in the window, and no new
    # via beside that path where there is none now (so that the geometry step can widen it as before)
    vias_now = set(at)
    for n in small_set if hold_ok else ():
        if n not in paths:
            continue
        Lb, nd = paths[n]
        kp = keep_v.get(n, [])
        if (n, cur[n], Lb) in z:
            M.con([(z[n, cur[n], Lb], 1.0)] + kp, 1.0, INF)
        fo = f_o.get((n, Lb), {})
        for p_, q_ in zip(nd, nd[1:]):
            if not (inbox(p_) and inbox(q_)):
                break
            e = _edge(p_, q_)
            if e in fo:
                M.con([(fo[e][0] if p_ == e[0] else fo[e][1], 1.0)] + kp, 1.0, INF)
            for s_ in B.flank(Lb, *e)[0]:
                if s_ not in vias_now and s_ in v and M.lb[v[s_]] != M.ub[v[s_]]:
                    M.con([(v[s_], 1.0)] + [(x_, -k) for x_, k in kp], -INF, 0.0)
    tag[0] = 'runs'
    # along a straight run of 0.2 steps no via on one side and then on the other (the lanes' SWITCH): the geometry step
    # stands a 0.2 lane off a via by 0.05 mm, and a change of side within a run is a jog shorter than its minimum piece
    # (a step with both sides free keeps the run's side: trial window, Y21)
    for (n, L), fw in (f_w.items() if SIDE_RULE else ()):
        for e1 in fw:
            for e2 in fw:
                (a1, b1), (a2, b2) = e1, e2
                if not (b1 == a2 and (b2[0] - a2[0], b2[1] - a2[1]) == (b1[0] - a1[0], b1[1] - a1[1])):
                    continue                                 # e2 continues e1 straight on
                s1, s2 = _sides(B, L, e1, v), _sides(B, L, e2, v)
                both = [(fw[e1][0], 1.0), (fw[e1][1], 1.0), (fw[e2][0], 1.0), (fw[e2][1], 1.0)]
                for k in (0, 1):                             # a via on one side, then one on the other: no
                    d = s1[k] + s2[1 - k]
                    if s1[k] and s2[1 - k] and (any(M.lb[x_] != M.ub[x_] for x_, _ in d) or sum(c * M.lb[x_] for x_, c in d) >= 2):
                        M.con(d + both, -INF, 3.0)
    tag[0] = 'pairblock'                                     # (the window-1 refusal, layer trial: a track through a kept
    for pq, L, own_ in blocked_pair:                         # pair's meeting point crossed its lone track)
        for q in own_:
            others = [(c, k) for c, k in arrive_o.get((L, q), []) + arrive_s.get((L, q), []) if c != kpair[pq]]
            if others:
                M.con(others + [(kpair[pq], BIG)], -INF, BIG)
    tag[0] = 'frozen_lone'                                   # issue 299: no track that moves arrives on a frozen pair's
    for L in lays:                                           # lone way (model._keep_out, as every other model has it)
        for q in sorted(map(tuple, FZ["lone"].get(L, ()))):
            terms = arrive_o.get((L, q), []) + arrive_s.get((L, q), [])
            if inbox(q) and terms:
                M.con(terms, -INF, 0.0)
    tag[0] = 'pairblock'
    for (pq, a1, a2, f, L), var in uv.items():               # a pair laid again: its starting point is its own
        others = [(c, k) for c, k in arrive_o.get((L, f), []) + arrive_s.get((L, f), []) if c != var]
        if others:
            M.con(others + [(var, BIG)], -INF, BIG)
    if frozen:
        tag[0] = 'order'
        inc_ = _order_rows(M, B, raw, paths, inbox, lays, free, pf_set, pass_names, pass_set, f_p, f_o, f_u, src_p, src_o,
                           pin_src, sink_p, sink_o, usink, uv, kpair, pairs_free, info, gap_pin=gap_pin)
        if lines_on:                                         # issue 258: no two window tracks cross at one point
            tag[0] = 'cross'
            info["cross_rows"] = _cross_rows(M, B, inc_)
    for (L, q), lim in sorted((cell_lim or {}).items()):     # step 8: a cell whose bends did not fit (model.cell_jams)
        terms = arrive_o.get((L, q), []) + arrive_s.get((L, q), [])
        if terms:
            M.con(terms, -INF, float(lim) - fthrough[L].get(q, 0))
    tag[0] = 'force'
    for n in force:                                          # a debugging aid: these lines laid
        M.con(keep_v.get(n, []), 1.0, INF)
    tag[0] = 'balance'
    for key, terms in bal.items():
        M.con(terms, 0.0, 0.0)
    # rows whose variables are all fixed and that do not hold (pinches the state had already, say): dropped
    import numpy as np
    lb, ub = np.array(M.lb), np.array(M.ub)
    rows, cols, vals = np.array(M.rows, dtype=int), np.array(M.cols, dtype=int), np.array(M.vals)
    fixed_c = lb[cols] == ub[cols]
    nrow = len(M.lo)
    allfix = np.ones(nrow, dtype=bool)
    np.logical_and.at(allfix, rows, fixed_c)
    val = np.zeros(nrow)
    np.add.at(val, rows, vals * lb[cols])
    lo, hi = np.array(M.lo), np.array(M.hi)
    bad = allfix & ((val < lo - 1e-9) | (val > hi + 1e-9))
    for i in np.nonzero(bad)[0]:
        M.lo[i], M.hi[i] = -INF, INF
    info.update(dropped=int(bad.sum()), box=list(win["box"]), side=win["side"], balls=small_set,
                free={"small": len(small_set), "low": len(free_low), "plane": len(free_pl), "paths_only": len(path_free)},
                free_names={"low": free_low, "plane": free_pl, "paths_only": path_free},
                vars=len(M.lb), cons=len(M.lo), integers=int(sum(M.integ)), build_s=round(time.time() - t_build, 1),
                sites=len(vsite))
    tag[0] = 'solve'
    if current:                                              # the state as it is, put back: which rows does it break
        # (current: True, or {ball: (layer, nodes)} paths evaluated instead of the state's: the benchmark's pair case)
        pcur = paths if current is True else dict(paths, **{n: (L_, [tuple(q) for q in nd_]) for n, (L_, nd_) in current.items()})
        info["current"] = _current(M, tags, B, raw, pcur, inbox, small_set, free_low, path_free, z, a, u, v, f_o, f_p,
                                   src_o, src_p, sink_o, sink_p, ws_v, bends, cur,
                                   extra={"km": km, "kp": kpair, "o": o_, "cvar": cvar, "pass": pass_set, "pin": pin_src})
        return None, {}, info
    x, si = M.solve(limit, P.solve["seed"], P.solve["threads"], 1e-6)
    info.update(status=si["status"], message=si["message"], seconds=si["seconds"], objective=si.get("objective"), bound=si.get("bound"))
    if elastic and x is not None:
        info["lost"] = sorted(n for n, var in slack.items() if x[var] > 0.5)
        return None, {}, info
    if x is None:
        if diag:
            info["diagnose"] = diagnose(M, tags, P)
        return None, {}, info
    raw2 = {n: dict(r) for n, r in raw.items()}
    for (n, s, L), var in z.items():
        if x[var] > 0.5:
            raw2[n] = dict(raw2[n], site=list(s), layer=L)
    for (n, s), var in list(a.items()) + list(o_.items()):
        if x[var] > 0.5:
            raw2[n] = dict(raw2[n], site=list(s))
    kept_pairs = []
    for pq in pairs_free:
        if x[kpair[pq]] > 0.5:
            kept_pairs.append(pq)
            continue
        for (pq2, a1, a2, f, L), var in uv.items():
            if pq2 == pq and x[var] > 0.5:
                raw2[pq[0]] = dict(raw2[pq[0]], site=list(a1), layer=L)
                raw2[pq[1]] = dict(raw2[pq[1]], site=list(a2), layer=L)
    entries = {}
    for n in must_free:                                      # a must lane laid again
        if x[km[n]] > 0.5:
            continue
        L, s = raw2[n]["layer"], tuple(raw2[n]["site"])
        step = collections.defaultdict(list)
        for (p_, q_), (w1, w2) in f_m.get(n, {}).items():
            if x[w1] > 0.5:
                step[p_].append(q_)
            if x[w2] > 0.5:
                step[q_].append(p_)
        st = next((q for q in B.feed(L, s) if (n, s, q) in src_m and x[src_m[n, s, q]] > 0.5), None)
        nd, seen = [st], {st}
        while st is not None and not B.rim_sides(L, nd[-1]):
            nxt = next((m for m in step.get(nd[-1], []) if m not in seen), None)
            if nxt is None:
                break
            nd.append(nxt)
            seen.add(nxt)
        entries[n] = {"site": list(s), "layer": L, "nodes": [list(q) for q in nd], "thin": 0, "wide": [True] * (len(nd) - 1),
                      "ok": bool(nd and nd[0] is not None and B.rim_sides(L, nd[-1])), "must": True}
        if lines_on and (not entries[n]["ok"] or len(nd) < len(sfix["balls"][n]["nodes"])):
            info.setdefault("short_lanes", []).append(n)     # issue 258: shorter (or broken by a cycle): kept next time
    info["caps_changed"] = {k: j for (k, j), var in cvar.items() if x[var] > 0.5 and j != k}
    info["step7"] = {"pairs": len(pairs_free), "pairs_kept": len(kept_pairs), "must": len(must_free),
                     "must_kept": sum(1 for n in must_free if x[km[n]] > 0.5), "via_only": len(via_free), "high": len(hi_free),
                     "pass_through": len(pass_set), "parts_free": len(cap_alt), "parts_changed": len(info["caps_changed"])}
    info["released"] = sorted(n for n in small_set if sum(x[v_] for v_, _ in keep_v.get(n, [])) < 0.5)
    for n in small_set if True else ():
        if n in info["released"]:
            continue
        L = raw2[n]["layer"]
        s = tuple(raw2[n]["site"])
        fe, fw = f_s[n, L], f_w[n, L]
        step, wide_at = collections.defaultdict(list), set()
        for d_, isw in ((fe, False), (fw, True)):
            for (p_, q_), (f1, f2) in d_.items():
                if x[f1] > 0.5:
                    step[p_].append(q_)
                if x[f2] > 0.5:
                    step[q_].append(p_)
                if isw and (x[f1] > 0.5 or x[f2] > 0.5):
                    wide_at.add((p_, q_))
        st = next((q for q in B.feed(L, s) if any(x[d_[n, s, L, q]] > 0.5 for d_ in (src_s, src_w) if (n, s, L, q) in d_)), None)
        nd, seen = [st], {st}
        while st is not None and not B.rim_sides(L, nd[-1]):
            nxt = next((m for m in step.get(nd[-1], []) if m not in seen), None)
            if nxt is None:
                break
            nd.append(nxt)
            seen.add(nxt)
        info.setdefault("cycles", {})[n] = sum(1 for d_ in (fe, fw) for (p_, q_), (f1, f2) in d_.items() for f in (f1, f2) if x[f] > 0.5) - (len(nd) - 1)
        wide = [_edge(p_, q_) in wide_at for p_, q_ in zip(nd, nd[1:])]
        thin = next((i for i, w_ in enumerate(wide) if w_), len(wide))
        entries[n] = {"site": list(s), "layer": L, "nodes": [list(q) for q in nd], "thin": thin, "wide": wide,
                      "ok": bool(nd and B.rim_sides(L, nd[-1]))}
    moved = {k: sorted(n for n in names if tuple(raw2[n]["site"]) != cur[n] or raw2[n].get("layer") != raw[n].get("layer"))
             for k, names in (("small", small_set), ("low", [n for n in free_low if n not in hi_free]), ("high", hi_free),
                              ("plane", free_pl), ("pair", sorted(pair_of)), ("via", via_free), ("must", must_free))}
    vias_before = {tuple(raw[n]["site"]) for n in raw if raw[n].get("site")}
    vias_after = {tuple(raw2[n]["site"]) for n in raw2 if raw2[n].get("site")}
    info.update(moved=moved, freed_sites=sorted(vias_before - vias_after), new_sites=sorted(vias_after - vias_before),
                turns={n: sum(1 for (m, L, q), bv in bends.items() if m == n and x[bv] > 0.5) for n in small_set},
                at02_model_mm={n: round(sum(B.px for (m, L, e), g in gvar.items() if m == n and x[g[0]] + x[g[1]] > 0.5), 3) for n in small_set})
    if full:                                                 # step 8: the window's paths as solved (frozen_got; in both
        net = lambda ed: {(tuple(a_), tuple(b_)) if g > 0 else (tuple(b_), tuple(a_)): abs(g)
                          for (a_, b_), (f1, f2) in ed.items() for g in [int(round(x[f1] - x[f2]))] if g}
        released = set(info["released"])
        cls_flow, ends, starts = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), {}
        for (k, L), ed in f_p.items():
            cls_flow[L, str(k)].update(net(ed))
        for (n, L), ed in f_o.items():
            if n in released:
                cls_flow[L, str(B.balls[n].cls)].update(net(ed))
        for (k, L, q), var in sink_p.items():
            if x[var] > 0.5:
                ends[L, str(k)][q] += int(round(x[var]))
        for (n, L, q), var in sink_o.items():
            if n in released and x[var] > 0.5:
                ends[L, str(B.balls[n].cls)][q] += int(round(x[var]))
        for (n, s_, L, q), var in list(src_p.items()) + [(k_, v_) for k_, v_ in src_o.items() if k_[0] in released]:
            if x[var] > 0.5:
                starts[n] = (L, q)
        units_out = {}                                       # modes for the benchmark's check)
        for (pq, a1, a2, f, L), var in uv.items():
            if x[var] > 0.5:
                units_out[pq] = {"layer": L, "meet": f, "flow": net(f_u.get((pq, L), {})),
                                 "ends": [q for (pq2, L2, q), us_ in usink.items() if pq2 == pq and L2 == L and x[us_] > 0.5]}
        info["frozen_out"] = {"cls": cls_flow, "ends": ends, "starts": starts, "units": units_out,
                              "relaid": sorted(set(free_low) | released | set(path_free) | pass_names),
                              "pass": {n: (L, i0, i1) for n, L, i0, i1 in pass_set}, "box": list(win["box"])}
        if lines_on:                                         # issue 258: the relaid class tracks' runs inside the box
            info["frozen_out"]["segs"] = {n: sg for n, sg in segs.items()}
    return raw2, entries, info


def _one_ball_rows(M, B, raw, cur, z, o_, uv, kpair):
    """Issue 240: a via holds one ball but on a join to one via (join = "ball": the joiner on its lead's via, as raw has
    it; the window makes no join). The site rows count a via per net (one indicator per net: a joined ball's lead free
    beside its fixed partner, V17 / V18), so without these rows two free balls of one net could end on one site (full
    run, Y14 / Y15 of MIPI_AVDD_1V8 on (14, 20), [share] never). A free ball meets a fixed one only on its own site
    (allowed() refuses another's), so the rows are per two free balls of one net that may both take a site. The plane
    balls' dog-bones are not here: one per site and net (u), and [share] (plane nets only) does not apply in the window."""
    on = collections.defaultdict(lambda: collections.defaultdict(list))     # (site, net) -> ball -> its terms there
    for (n, s, L), var in z.items():
        on[s, B.balls[n].net][n].append(var)
    for (n, s), var in o_.items():
        on[s, B.balls[n].net][n].append(var)
    for (pq, a1, a2, f, L), var in uv.items():
        on[a1, B.balls[pq[0]].net][pq[0]].append(var)
        on[a2, B.balls[pq[1]].net][pq[1]].append(var)
    for (p_, q_), var in kpair.items():
        on[cur[p_], B.balls[p_].net][p_].append(var)
        on[cur[q_], B.balls[q_].net][q_].append(var)

    def joined(m, n, s):
        for lead, j in ((m, n), (n, m)):
            r = raw.get(j) or {}
            if r.get("join") == lead and r.get("join_kind") == "ball" and r.get("site") and tuple(r["site"]) == s:
                return True
        return False
    rows = 0
    for (s, net), per in sorted(on.items(), key=lambda kv: (len(kv[0][0]), kv[0][0], str(kv[0][1]))):
        if net is None or len(per) < 2:
            continue
        names = sorted(per)
        for i, m in enumerate(names):
            for n in names[i + 1:]:
                if not joined(m, n, s):
                    M.con([(x_, 1.0) for x_ in per[m] + per[n]], -INF, 1.0)
                    rows += 1
    return rows


def _ang(q, r):
    """The direction 0 .. 7 (product.ANG) from lattice point q to its neighbour r."""
    from Tools.KiCadDesignTools.planning.fanout import product
    return product.ANG.index((r[0] - q[0], r[1] - q[1]))


def _via_ang(B, q, s):
    """The diagonal from which a track from the via at site s comes into lattice point q (product.start_angle)."""
    from Tools.KiCadDesignTools.planning.fanout import product
    s = tuple(s)
    if len(s) == 3 and s[2]:
        return product.mid_angle(q, s)
    if len(s) == 3:
        return 1
    return {(q[0] + 1, q[1]): 1, (q[0] + 1, q[1] + 1): 3, (q[0], q[1] + 1): 5, (q[0], q[1]): 7}.get(s)


def _order_rows(M, B, raw, paths, inbox, lays, free, pf_set, pass_names, pass_set, f_p, f_o, f_u, src_p, src_o, pin_src,
                sink_p, sink_o, usink, uv, kpair, pairs_free, info, gap_pin=()):
    """Step 8 (frozen mode): the order at a lattice point a fixed track passes. The fixed track (its way in and out of
    the point: a neighbour, its via, its rim side) parts the eight directions round the point into two halves; a
    window track (each flow of its own: a class, a released line, a pair unit) that comes in from one half leaves by
    that half or along the fixed track's own two directions (it then takes the lane on that side), never by the other
    half (it would cross the fixed track there, and the path step's cut into tracks would give it another way).
    Rows per flow: in(H1) <= out(H1) + out(along), out(H1) <= in(H1) + in(along), the same for H2. A kept pair's
    tracks part a point so only while the pair is kept. Not covered (left to the keep rule): two window tracks of
    different flows crossing each other at one point, and a window track that runs along a fixed one and changes
    its side between two points."""
    from Tools.KiCadDesignTools.planning.fanout import product
    side_ang = lambda L, q: product.SIDE_ANG.get(product._side_key(B, L, q))
    exit_ang = {}                                            # (layer, point) -> the old way out of the box there
    for n, (L, nd) in paths.items():
        for p_, q_ in zip(nd, nd[1:]):
            if inbox(p_) and not inbox(q_):
                exit_ang.setdefault((L, p_), _ang(p_, q_))
    inc = collections.defaultdict(lambda: collections.defaultdict(list))    # (L, q) -> flow -> [(var, angle, +1 in / -1 out)]

    def edges(fam, key_of):
        for kk, ed in fam.items():
            c, L = key_of(kk)
            for (a_, b_), (f1, f2) in ed.items():
                inc[L, a_][c] += [(f1, _ang(a_, b_), -1), (f2, _ang(a_, b_), 1)]
                inc[L, b_][c] += [(f1, _ang(b_, a_), 1), (f2, _ang(b_, a_), -1)]
    edges(f_p, lambda kk: (("p", kk[0]), kk[1]))
    edges(f_o, lambda kk: (("o", kk[0]), kk[1]))
    edges(f_u, lambda kk: (("u", kk[0]), kk[1]))
    for (n, s_, L, q), var in src_p.items():
        a_ = _via_ang(B, q, s_)
        if a_ is not None:
            inc[L, q][("p", B.balls[n].cls)].append((var, a_, 1))
    for (n, s_, L, q), var in src_o.items():
        a_ = _via_ang(B, q, s_)
        if a_ is not None:
            inc[L, q][("o", n)].append((var, a_, 1))
    for n, L, i0, i1 in pass_set:
        if n in pin_src:
            nd = paths[n][1]
            inc[L, nd[i0]][("p", B.balls[n].cls)].append((pin_src[n], _ang(nd[i0], nd[i0 - 1]), 1))
    for fam, key_of in ((sink_p, lambda kk: ("p", kk[0])), (sink_o, lambda kk: ("o", kk[0])), (usink, lambda kk: ("u", kk[0]))):
        for kk, var in fam.items():
            L, q = kk[1], kk[2]
            a_ = side_ang(L, q) if B.rim_sides(L, q) else exit_ang.get((L, q))
            if a_ is not None:
                inc[L, q][key_of(kk)].append((var, a_, -1))
    for k_, L, q, var, a_, d_ in gap_pin:                    # issue 258: a gap's way out and back
        inc[L, q][k_].append((var, a_, d_))
    splits = collections.defaultdict(list)                  # (L, q) -> [(in angle, out angle, var of the pair kept or None)]

    def split(n, L, nd, cond):
        site = (raw.get(n) or {}).get("site")
        for i, q in enumerate(nd):
            if not inbox(q):
                continue
            a_ = _ang(q, nd[i - 1]) if i else (_via_ang(B, q, site) if site else None)
            b_ = _ang(q, nd[i + 1]) if i + 1 < len(nd) else (side_ang(L, q) if B.rim_sides(L, q) else None)
            if a_ is not None and b_ is not None and a_ != b_:
                splits[L, q].append((a_, b_, cond))
    for n, (L, nd) in paths.items():
        if n in free or n in pf_set or n in pass_names or L not in lays:
            continue
        split(n, L, nd, None)
    for pq in pairs_free:
        for n in pq:
            split(n, paths[n][0], paths[n][1], kpair[pq])
    for (pq, a1, a2, f, L), var in uv.items():               # a unit laid again does not start where a fixed track passes
        if any(c_ is None for _, _, c_ in splits.get((L, f), ())):
            M.ub[var] = 0.0
    BIG_ = 50.0
    rows = 0
    for (L, q), sp in splits.items():
        for c, terms in inc.get((L, q), {}).items():
            for a_, b_, cond in sp:
                h1 = {(a_ + k) % 8 for k in range(1, (b_ - a_) % 8)}
                h2 = {(b_ + k) % 8 for k in range(1, (a_ - b_) % 8)}
                if not any(an in h1 | h2 for _, an, _ in terms):
                    continue
                along = [(v_, an, d) for v_, an, d in terms if an in (a_, b_)]
                for h in (h1, h2):
                    hin = [(v_, 1.0) for v_, an, d in terms if an in h and d > 0]
                    hout = [(v_, 1.0) for v_, an, d in terms if an in h and d < 0]
                    ain = [(v_, -1.0) for v_, an, d in along if d > 0]
                    aout = [(v_, -1.0) for v_, an, d in along if d < 0]
                    neg = lambda t: [(v_, -k) for v_, k in t]
                    for row in (hin + neg(hout) + aout, hout + neg(hin) + ain):
                        if not any(k > 0 for _, k in row):
                            continue
                        if cond is None:
                            M.con(row, -INF, 0.0)
                        else:
                            M.con(row + [(cond, BIG_)], -INF, BIG_)
                        rows += 1
    info["order_rows"] = rows
    return inc


def _cross_rows(M, B, inc):
    """Issue 258: no two window tracks of different flows cross at one lattice point. Per point (not on the rim) and
    flow an indicator per direction it uses there (y >= its terms there / their bound); per two flows (not one net:
    two released lines of one net may meet) and two chords of theirs whose four directions interleave round the point:
    the four indicators <= 3. A flow with three or more directions at a point (two tracks of one class) is held to a
    parting that no chord of the other crosses, which may refuse a state the paths step could draw; the state as it
    was is then no solution of the window and the window is not kept. -> the rows added."""
    import itertools
    net_of = lambda c: B.balls[c[1]].net if c[0] == "o" else None
    rows = 0
    for (L, q), per in sorted(inc.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if B.rim_sides(L, q):
            continue
        ang = {}
        for c, terms in per.items():
            by = collections.defaultdict(list)
            for v_, an, d in terms:
                if M.ub[v_] > 0:
                    by[an].append(v_)
            if len(by) >= 2:
                ang[c] = by
        if len(ang) < 2:
            continue
        y = {}

        def ind(c, an):
            if (c, an) not in y:
                vs = ang[c][an]
                if len(vs) == 1 and M.lb[vs[0]] >= 1.0:
                    y[c, an] = vs[0]                       # a pinned term (a gap's end, an entry): itself
                else:
                    y[c, an] = M.var(integer=True)
                    U = sum(min(M.ub[v_], 8.0) for v_ in vs)
                    M.con([(v_, 1.0) for v_ in vs] + [(y[c, an], -U)], -INF, 0.0)
            return y[c, an]
        flows = sorted(ang, key=str)
        for c1, c2 in itertools.combinations(flows, 2):
            n1, n2 = net_of(c1), net_of(c2)
            if n1 is not None and n1 == n2:
                continue
            ch1 = list(itertools.combinations(sorted(ang[c1]), 2))
            ch2 = list(itertools.combinations(sorted(ang[c2]), 2))
            for a, b in ch1:
                for a2, b2 in ch2:
                    if len({a, b, a2, b2}) < 4 or (a < a2 < b) == (a < b2 < b):
                        continue
                    M.con([(ind(c1, a), 1.0), (ind(c1, b), 1.0), (ind(c2, a2), 1.0), (ind(c2, b2), 1.0)], -INF, 3.0)
                    rows += 1
    return rows


def frozen_got(B, prev_got, prev_balls, out, entries):
    """Step 8: the paths of the state after a window: the window's own solution inside its box, everything outside as
    it was (no whole-field re-lay). Each ball the window laid again loses its old path; the parts outside the box
    come back: a track from outside its way up to where it enters (its entry kept), and an old way out of the box
    wherever the window's solution leaves by that point (else the way is gone with the old path). prev_got: the state's
    paths (model.route's result or an earlier frozen one); prev_balls: that state's product balls (their paths); out:
    solve()'s info["frozen_out"]; entries: the lines laid (B._small entries). -> a result as model.route's; raises
    ValueError where the parts do not fit together (a flow left negative)."""
    from Tools.KiCadDesignTools.planning.fanout import model
    c0, c1, r0, r1 = out["box"]
    inbox = lambda q: c0 <= q[0] <= c1 and r0 <= q[1] <= r1
    flows0, sinks0, start0, lost0, own0, side0, units0, crossed0 = prev_got
    F = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    S = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for L, per in flows0.items():
        for k, fl in per.items():
            for a, b, n in fl:
                F[L][k][(tuple(a), tuple(b))] += n
    for L, per in sinks0.items():
        for k, sl in per.items():
            for q, n in sl:
                S[L][k][tuple(q)] += n
    start, own = dict(start0), dict(own0)
    units = {L: dict(u) for L, u in (units0 or {}).items()}
    unit_of = {n: (L, p) for L, u in units.items() for p, r in u.items() for n in r["pair"]}
    node = lambda n: [tuple(q) for q in ((prev_balls.get(n) or {}).get("nodes") or ())]
    tails = collections.defaultdict(list)                    # (layer, key, point) -> [nodes of an old way out from there]
    who = collections.defaultdict(list)                      # (layer, key, edge) -> the balls taken out over it (errors)
    unit_done = set()

    def add(L, k, nd, sign, n=None):
        for p_, q_ in zip(nd, nd[1:]):
            F[L][k][(p_, q_)] += sign
            if sign < 0:
                who[L, k, (p_, q_)].append(n)
        if nd and B.rim_sides(L, nd[-1]):
            S[L][k][nd[-1]] += sign

    def take_out(n):
        """n's old path out of its flow; its old way out of the box kept aside (a unit's: the unit's)."""
        d = prev_balls.get(n) or {}
        L, nd = d.get("layer"), node(n)
        if not L or not nd or n in unit_done:                # (its partner took their unit out already)
            return None
        if n in unit_of:
            L_, p = unit_of.pop(n)
            u = units[L_].pop(p, None)
            if u is None:                                    # its partner took the unit out already
                return None
            for m in u["pair"]:
                unit_of.pop(m, None), start.pop(m, None), own.pop(m, None)
                unit_done.add(m)
            i0 = nd.index(tuple(u["meet"]))
            add(L_, u["flow"], nd[i0:], -1, n)
            for i in range(i0, len(nd) - 1):
                if inbox(nd[i]) and not inbox(nd[i + 1]):
                    tails[L_, ("unit", p), nd[i]].append(nd[i:])
                    break
            return u
        k = own.pop(n, None) or str(B.balls[n].cls)
        start.pop(n, None)
        add(L, k, nd, -1, n)
        return k
    entry_in = {}
    for n in out["relaid"]:                                  # class tracks laid again in the window
        k0 = take_out(n)
        if k0 is None:
            continue
        L, nd = prev_balls[n]["layer"], node(n)
        kc = str(B.balls[n].cls)
        sg = (out.get("segs") or {}).get(n)
        if sg is not None:                                   # issue 258: every gap kept as it was (the window leaves
            if n in out["pass"]:                             # by its start and comes back at its end, both pinned),
                add(L, kc, nd[:sg[0][0] + 1], +1)            # the way up to the box and the last way out as below
                start[n] = list(nd[0])
                entry_in[n] = nd[sg[0][0]]
            for (a_, b_), (a2, b2) in zip(sg, sg[1:]):
                add(L, kc, nd[b_:a2 + 1], +1)
            if sg and sg[-1][1] + 1 < len(nd):
                tails[L, kc, nd[sg[-1][1]]].append(nd[sg[-1][1]:])
            continue
        if n in out["pass"]:
            _, i0, i1 = out["pass"][n]
            add(L, kc, nd[:i0 + 1], +1)                      # its way up to the box: kept, it enters where it did
            start[n] = list(nd[0])
            entry_in[n] = nd[i0]
            if i1 + 1 < len(nd) and not any(inbox(q) for q in nd[i1 + 1:]):     # (issue 251, as below)
                tails[L, kc, nd[i1]].append(nd[i1:])
        else:
            for i in range(len(nd) - 1):
                if inbox(nd[i]) and not inbox(nd[i + 1]):
                    if not any(inbox(q) for q in nd[i + 1:]):    # issue 251: a way out that comes back into the box
                        tails[L, kc, nd[i]].append(nd[i:])      # is no way out (its inside part is the window's)
                    break
    for n in entries:                                        # the lines laid
        take_out(n)
    for pq in out["units"]:
        for n in pq:
            take_out(n)
    for (L, k), ed in out["cls"].items():                    # the window's class flows
        for e, n in ed.items():
            F[L][k][e] += n
    for (L, k), sk in out["ends"].items():
        for q, n in sk.items():
            if B.rim_sides(L, q):
                S[L][k][q] += n
            else:                                            # it leaves the box by an old way out
                got_ = tails.get((L, k, q), [])
                if len(got_) < n:
                    raise ValueError("%s %s: %d tracks leave the box at %s, %d old ways there" % (L, k, n, q, len(got_)))
                for t in got_[:n]:
                    add(L, k, t, +1)
    for n, (L, q) in out["starts"].items():
        start[n] = list(q)
    for n, e in entries.items():
        nm = model.small_name(n)
        nd = [tuple(q) for q in e["nodes"]]
        add(e["layer"], nm, nd, +1)
        start[n], own[n] = list(nd[0]), nm
    for pq, u in out["units"].items():                       # a pair laid again as one unit
        p_, q_ = pq
        L = u["layer"]
        nm = model.unit_name(model.unit_key(B.balls[p_].cls, p_))
        F[L][nm].update(u["flow"])
        for q in u["ends"]:
            if B.rim_sides(L, q):
                S[L][nm][q] += 1
            else:
                got_ = tails.get((L, ("unit", p_), q), [])
                if not got_:
                    raise ValueError("%s %s: the unit leaves the box at %s without its old way" % (L, nm, q))
                add(L, nm, got_[0], +1)
        units.setdefault(L, {})[p_] = {"pair": [p_, q_], "meet": list(u["meet"]), "flow": nm,
                                       "ways": {p_: [list(u["meet"])], q_: [list(u["meet"])]}}
    flows, sinks = {}, {}
    for L in set(F) | set(S):
        for k in set(F[L]) | set(S[L]):
            neg = [(e, n) for e, n in F[L][k].items() if n < 0]
            if neg or any(n < 0 for n in S[L][k].values()):
                e = neg[0][0] if neg else None
                raise ValueError("%s %s: the frozen paths take out more than the state had (%s, by %s; ends %s)" % (
                    L, k, e, who.get((L, k, e)), [q for q, n in S[L][k].items() if n < 0][:3]))
            fl = [[list(a), list(b), n] for (a, b), n in sorted(F[L][k].items()) if n > 0]
            sl = [[list(q), n] for q, n in sorted(S[L][k].items()) if n > 0]
            if fl or sl:
                flows.setdefault(L, {})[k] = fl
                sinks.setdefault(L, {})[k] = sl
    units = {L: u for L, u in units.items() if u}
    for n, e in sorted(entries.items()):                     # issue 251: a laid line's points are its own: no other
        L, nm = e["layer"], model.small_name(n)              # flow (another line of its net either) passes one
        mine = {tuple(q) for q in e["nodes"] if not B.rim_sides(L, tuple(q))}
        for k, fl in (flows.get(L) or {}).items():
            if k != nm and any(tuple(a) in mine or tuple(b) in mine for a, b, _ in fl):
                raise ValueError("%s %s: the line of %s shares its lattice points with flow %s" % (L, nm, n, k))
    return flows, sinks, start, list(lost0), own, dict(side0), units, list(crossed0)


def _current(M, tags, B, raw, paths, inbox, small_set, free_low, path_free, z, a, u, v, f_s, f_p, src_s, src_p,
             sinks_s, sink_p, ws_v, bends, cur, extra=None):
    """A debugging aid (issue 235): every free variable at the value the state has (sites, layers, the baseline paths
    inside the window), the rows it breaks -> {"broken": [{"tag", "lhs", "lo", "hi", "vars": [names]}], "path":
    [what of a path the model cannot hold]}."""
    import numpy as np
    x = np.array(M.lb, dtype=float)
    name = {}
    for k, var in z.items():
        name[var] = "z%s" % (k,)
        x[var] = 1.0 if (k[1] == cur[k[0]] and k[2] == raw[k[0]]["layer"]) else 0.0
    for k, var in a.items():
        name[var] = "a%s" % (k,)
        x[var] = 1.0 if k[1] == cur[k[0]] else 0.0
    for k, var in u.items():
        name.setdefault(var, "u%s" % (k,))
    ex = extra or {}
    for d_, lab in (("km", "keep_lane"), ("kp", "keep_pair")):
        for k, var in (ex.get(d_) or {}).items():
            name[var] = "%s%s" % (lab, k)
            x[var] = 1.0
    for (n, s), var in (ex.get("o") or {}).items():
        name[var] = "o%s" % ((n, s),)
        x[var] = 1.0 if s == cur[n] else 0.0
    for (k, j), var in (ex.get("cvar") or {}).items():
        name[var] = "part%s" % ((k, j),)
        x[var] = 1.0 if j == k else 0.0
    for k, d in list(f_s.items()) + list(f_p.items()):
        for e, (f1, f2) in d.items():
            name[f1], name[f2] = "f%s%s>" % (k, e), "f%s%s<" % (k, e)
    for d, lab in ((src_s, "src"), (src_p, "src"), (sinks_s, "sink"), (sink_p, "sink"), (ws_v, "ws"), (bends, "bend")):
        for k, var in d.items():
            name[var] = "%s%s" % (lab, k)
    notes = []
    for n, L, i0, i1 in ex.get("pass") or ():              # step 7: a track from outside, from its entry
        nd = paths[n][1]
        key = (B.balls[n].cls, L)
        fe = f_p.get(key, {})
        last = nd[i0]
        for p_, q_ in zip(nd[i0:i1 + 1], nd[i0 + 1:i1 + 1]):
            e = (min(p_, q_), max(p_, q_))
            if e not in fe:
                notes.append("%s: step %s-%s on %s is closed to it in the model" % (n, p_, q_, L))
                break
            x[fe[e][0] if p_ == e[0] else fe[e][1]] += 1.0
            last = q_
        sk = sink_p.get((B.balls[n].cls, L, last))
        if sk is None:
            notes.append("%s: its path leaves the window at %s on %s where it has no end" % (n, last, L))
        else:
            x[sk] += 1.0
    for n in list(small_set) + list(free_low) + list(path_free):
        if n not in paths:
            notes.append("%s: no baseline path" % n)
            continue
        L, nd = paths[n]
        key = (n, L) if n in small_set else (B.balls[n].cls, L)
        fe = (f_s if n in small_set else f_p).get(key, {})
        q0 = nd[0]
        sv = (src_s if n in small_set else src_p).get((n, cur.get(n, tuple(raw[n]["site"])), L, q0))
        if sv is None:
            notes.append("%s: no source at %s on %s" % (n, q0, L))
        else:
            x[sv] += 1.0
        last = q0
        for p_, q_ in zip(nd, nd[1:]):
            if not inbox(q_):
                break
            e = (min(p_, q_), max(p_, q_))
            if e not in fe:
                notes.append("%s: step %s-%s on %s is closed to it in the model" % (n, p_, q_, L))
                break
            x[fe[e][0] if p_ == e[0] else fe[e][1]] += 1.0
            last = q_
        sk = sinks_s.get((n, L, last)) if n in small_set else sink_p.get((B.balls[n].cls, L, last))
        if sk is None:
            notes.append("%s: its path leaves the window at %s on %s where it has no end" % (n, last, L))
        else:
            x[sk] += 1.0
    for var in set(v.values()):                              # v = what puts a via there (its row), u likewise
        pass
    rows = collections.defaultdict(list)
    for r_, c_, k_ in zip(M.rows, M.cols, M.vals):
        rows[r_].append((c_, k_))
    # the derived variables (v, u, bends) from their rows: v - sum = const, u - sum a = 0; bends at least each row;
    # a net's via indicator at a site at least each of its terms (step 8)
    for _ in range(2):
        for i, terms in rows.items():
            if tags[i] == "site_net" and M.hi[i] == 0.0 and len(terms) == 2 and terms[1][1] == -1.0:
                x[terms[1][0]] = max(x[terms[1][0]], terms[0][1] * x[terms[0][0]])
        for i, terms in rows.items():
            if tags[i] in ("balls",) and M.lo[i] == M.hi[i] and len(terms) > 1:
                head, k0 = terms[0]
                if M.lb[head] != M.ub[head] and head not in name or (name.get(head, "").startswith("u")):
                    rest = sum(k * x[c] for c, k in terms[1:])
                    x[head] = (M.lo[i] - rest) / k0
    for i, terms in rows.items():                            # a small supply's point: ws at least what arrives there
        if tags[i] == "excl" and M.hi[i] == 0.0:
            wv = [c for c, k in terms if k == -1.0 and name.get(c, "").startswith("ws")]
            if wv:
                x[wv[0]] = max(x[wv[0]], min(1.0, sum(k * x[c] for c, k in terms if c != wv[0])))
    for i, terms in rows.items():
        if tags[i] == "turns_g":
            bv = [c for c, k in terms if k == -1.0 and name.get(c, "").startswith("bend")]
            if bv:
                lhs = sum(k * x[c] for c, k in terms if c != bv[0])
                x[bv[0]] = max(x[bv[0]], lhs - M.hi[i])
    broken = []
    for i, terms in rows.items():
        lhs = sum(k * x[c] for c, k in terms)
        if lhs < M.lo[i] - 1e-6 or lhs > M.hi[i] + 1e-6:
            broken.append({"tag": tags[i], "lhs": round(lhs, 3), "lo": M.lo[i], "hi": M.hi[i],
                           "vars": [name.get(c, "#%d=%g" % (c, x[c])) for c, k in terms if x[c] or c in name][:12]})
    return {"broken": broken[:60], "n_broken": len(broken), "by_tag": dict(collections.Counter(b["tag"] for b in broken)), "path": notes}


def _empty_in(B, site, inbox):
    """A via on an empty ball position whose lattice point is in the window."""
    s = tuple(site)
    return len(s) == 3 and not s[2] and s in B.empty_sites and inbox((s[0], s[1]))


def model_at02(B, raw, entries_or_paths):
    """The model's own estimate of the length at 0.2 of given paths with the vias of raw: {ball: mm}."""
    vias = {tuple(r["site"]) for r in raw.values() if r.get("site")}
    out = {}
    for n, (L, nd) in entries_or_paths.items():
        mm = 0.0
        for p_, q_ in zip(nd, nd[1:]):
            e = _edge(p_, q_)
            fl, width = B.flank(L, *e)
            if data.flank_count(B, L, e, vias) <= data.max_vias(B, WIDTH, width):
                mm += B.px
        out[n] = round(mm, 3)
    return out


def apply(B, raw2, entries):
    """The window's new vias and layers. With EXCLUSIVE also its lines into B._small as fixed small supplies (their
    nodes closed to every other track); without, the paths step lays them like any track and the geometry step widens
    them where the copper beside them leaves room (small_first "lanes": widen_small)."""
    sfix = B._small
    if not EXCLUSIVE:
        return raw2
    for n, r in sorted(entries.items()):
        if not r["ok"]:
            continue
        old = sfix["balls"].get(n)
        if r.get("must") and old and old.get("nodes"):       # step 7: a must lane moved: its old points free again
            sfix["nodes"][old["layer"]] -= {tuple(q) for q in old["nodes"]}
        sfix["balls"][n] = dict(old or {}, site=r["site"], layer=r["layer"], nodes=r["nodes"], thin=r["thin"], wide=r["wide"])
        sfix["nodes"][r["layer"]] |= {tuple(q) for q in r["nodes"]}
    return raw2


def lay(P, B, raw, ties, coupled, rec, kept, level2):
    """The paths of raw (one model.route) and _solve_bga's record of them, without its cell / path rounds (a replay
    lays both sides of the trial so). raw is changed as _solve_bga changes it (the balls the paths lost)."""
    from Tools.KiCadDesignTools.planning.fanout import model
    n0, nf = len(model.ROUTE_INFO), len(model.FAULTS)
    got = model.route(P, B, raw, ties, coupled)
    return record(P, B, raw, got, ties, coupled, rec, kept, level2, n0, nf)


def record(P, B, raw, got, ties, coupled, rec, kept, level2, n0=0, nf=0):
    """_solve_bga's record of laid paths `got` of raw (raw is changed: the balls the paths lost)."""
    from Tools.KiCadDesignTools.planning.fanout import model
    flows, sinks, start, lost, own, side_of, units, crossed = got
    lost = list(lost)
    for n in lost:
        raw[n]["layer"] = None
        if B.balls[n].kind in ("signal", "low"):
            raw[n]["site"] = None
    wide = getattr(model.route, "wide", {})
    for n, r in raw.items():
        if r.get("join") and r["join"] in lost:
            lost.append(n)
            r["layer"] = None
            r.pop("join")
        elif B.balls[n].kind == "track" and B.balls[n].unit and n in wide:
            r["wide"] = wide[n]["wide"]
            if not wide[n]["wide"]:
                r["thin"] = {k: v for k, v in wide[n].items() if k != "wide"}
        elif B.balls[n].kind == "track" and B.balls[n].unit:
            r.pop("wide", None)
    passes = kept["passes"]
    out = {"passes": passes, "used": passes.index(rec), "share": rec["share"], "no_via": rec["no_via"], "balls": raw,
           "flows": flows, "sinks": sinks, "start": start, "lost": lost, "own": own, "side": side_of,
           "status": rec["assign"]["status"], "message": rec["assign"]["message"], "route_info": model.ROUTE_INFO[n0:],
           "faults": [f for f in model.FAULTS[nf:] if f["bga"] == B.ref]}
    if B.tie_cands or B.diag_cands:
        out["ties"] = ties
    if (getattr(P, "caps", None) or {}).get("more_vias") and getattr(B, "cap_fix", None):
        out["more_vias"] = model.more_vias_of(B, raw)        # issue 272: the parts' more vias as _solve_bga gives them
        # (the geometry draws them beside the lines; without them J12's windows were judged on 4.5 mm less thin)
    if (getattr(B, "cap_fix", None) or {}).get("own"):      # issue 295: the parts' own vias too
        out["own_vias"] = model.own_vias_of(B, raw)
    if B.pairs:
        out["units"], out["coupled"], out["crossed"] = units, coupled, crossed
        out["split_why"] = getattr(model.route, "why", {})
    if P.solve.get("route_time"):
        out["route_cut"] = list(getattr(model.route, "cut", []))
    if level2 is not None:
        out["low"] = level2
    if getattr(B, "cap_cands", None) is not None:
        out["caps"] = model.cap_result(P, B, B.cap_cands, rec.get("caps"), raw)
    if B.small_first:
        sfix = getattr(B, "_small", None) or {"balls": {}}
        out["small_first"] = {"level": rec.get("small"), "kept": rec.get("kept"),
                              "balls": {n: dict({"thin": r["thin"], "steps": len(r["nodes"]) - 1}, **({"wide": list(r["wide"])} if r.get("wide") is not None else {}))
                                        for n, r in sorted(sfix["balls"].items())
                                        if r.get("nodes") and raw.get(n, {}).get("layer") and not r.get("window")}}
    return out


def jsonable(o):
    return json.loads(json.dumps(o, default=lambda x: sorted(x) if isinstance(x, (set, frozenset)) else str(x)))


def measure(P2, ref, R, caps=None):
    """The geometry step on one BGA's record R (the product's part of it, then planning.fanout.geometry.draw_bga, on a
    BGA freshly read: P2): {"at02": {small supply: mm in the field at 0.2 or wider}, "field": {ball: mm}, "findings",
    "not_drawn", "out", "pairs", "low_out", "lost"}. caps: the product's "capacitors" to use (a replay without the
    parts' candidates)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry, product
    B2 = P2.bgas[ref]
    D = product._build_bga(P2, B2, jsonable(R))
    if caps is not None:
        D["capacitors"] = caps
    G = geometry.draw_bga(P2, B2, D)
    S = ((G.get("practice") or {}).get("small_first") or {}).get("balls", {})
    at02 = {n: round(sum(v for w_, v in (r.get("widths") or {}).items() if float(w_) >= 0.199), 3) for n, r in S.items()}
    thin = {n: {w_: round(v, 3) for w_, v in sorted((r.get("widths") or {}).items()) if float(w_) < 0.199 and v > 1e-6}
            for n, r in S.items()}                           # issue 258: the stretches below 0.2 per line
    T = D["totals"]
    must = [n for n, b in B2.balls.items() if b.kind == "track" and b.must]
    tot_m = sum(sum((S.get(n) or {}).get("widths", {}).values()) for n in must)
    ok_m = sum(v for n in must for w_, v in ((S.get(n) or {}).get("widths") or {}).items() if float(w_) >= B2.balls[n].width - 1e-6)
    hp = {"mm": 0.0, "turns": 0, "layers": collections.Counter()}
    for n, d in D["balls"].items():
        if B2.balls[n].kind == "signal" and d.get("path"):
            pts = d["path"]
            hp["mm"] += sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
            nd = d.get("nodes") or []
            dd = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(nd, nd[1:])]
            hp["turns"] += sum(1 for i in range(1, len(dd)) if dd[i] != dd[i - 1])
            hp["layers"][d["layer"]] += 1
    hp = {"mm": round(hp["mm"], 2), "turns": hp["turns"], "layers": dict(hp["layers"])}
    return {"at02": at02, "thin": thin, "must_share": round(ok_m / tot_m, 4) if tot_m else 1.0, "hp": hp, "field": {n: r.get("field_mm", 0.0) for n, r in S.items()}, "findings": len(G.get("problems", [])),
            "not_drawn": len(G.get("not_drawn", [])), "problems": [(p["kind"], p["text"], p.get("pos")) for p in G.get("problems", [])],
            "out": T["out"], "pairs": T.get("pairs"), "low_out": T.get("low_out"),
            "lost": sorted(R.get("lost", []))}


def line_thin(m, n):
    """Line n's length below 0.2 in the field (mm) by measure m (its "thin": the geometry's stretches below 0.2)."""
    return sum(((m.get("thin") or {}).get(n) or {}).values())


def field_thin(m):
    """Issue 288: the small supplies' length below 0.2 in the field (mm), all lines, by measure m."""
    return sum(sum(t.values()) for t in (m.get("thin") or {}).values())


def field_share(m):
    """Issue 288: the share of the small supplies' field length at 0.2 or wider, by measure m."""
    f = sum((m.get("field") or {}).values())
    return sum(m["at02"].values()) / f if f > 0 else 0.0


def keep_why(m1, m2, new_f=()):
    """The keep rule (issue 288; issue 258's rule before, with its guards per line and the held re-solve): why a
    window's result (measure m2) is not kept against the state as it stands (m1); None: kept. The small supplies' thin
    length in the field (field_thin: every line's stretches below 0.2, measured with the parts' more vias) does not
    rise (THIN_TOL); a result equal in it is kept only with a larger share at 0.2 or wider (field_share); the length at
    0.2 itself is no condition (a shorter way lowers it and the thin length together). Then no ball, pair or
    low-priority ball lost, no geometry finding more or new (new_f: those of m2 with none of their kind within
    NEW_FINDING in m1), no more not drawn, the must lanes' share at class width not lower."""
    t1, t2 = field_thin(m1), field_thin(m2)
    s1, s2 = field_share(m1), field_share(m2)
    if t2 > t1 + THIN_TOL:
        return "the field's thin length rose (%.2f -> %.2f mm)" % (t1, t2)
    if t2 >= t1 - THIN_TOL and s2 <= s1 + 1e-6:
        return "the field's thin length did not fall (%.2f -> %.2f mm) nor its share at 0.2 rise (%.4f -> %.4f)" % (
            t1, t2, s1, s2)
    if len(m2["lost"]) > len(m1["lost"]) or (m2["pairs"] or 0) < (m1["pairs"] or 0) or (m2["low_out"] or 0) < (m1["low_out"] or 0):
        return "a ball or pair lost (lost %s -> %s, pairs %s -> %s)" % (m1["lost"], m2["lost"], m1["pairs"], m2["pairs"])
    if new_f or m2["findings"] > m1["findings"] or m2["not_drawn"] > m1["not_drawn"]:     # more, or one of a kind where
        # the state before had none of it (the paths laid again move the old ones' numbers and track pairs)
        return "geometry findings grew (%d -> %d, %d new, not drawn %d -> %d)" % (
            m1["findings"], m2["findings"], len(new_f), m1["not_drawn"], m2["not_drawn"])
    if m2.get("must_share", 1.0) < m1.get("must_share", 1.0) - 1e-6:     # step 7: the must lanes at class width
        return "must lanes' share at class width dropped (%.3f -> %.3f)" % (m1.get("must_share"), m2.get("must_share"))
    return None


def budget(P):
    """Issue 272: the nominal seconds all the windows share: [solve] small_window_budget, WINDOW_BUDGET without it."""
    b = (getattr(P, "solve", None) or {}).get("small_window_budget")
    return float(b) if b is not None else WINDOW_BUDGET


def run_all(P, B, raw, ties, coupled, rec, kept, level2, limit, got, P2=None, caps=None, log=None):
    """[solve] small_window (issue 235): every window of the field (windows()), one after another, each on the state the
    ones before left. Per window: the model (solve(), variant [solve] small_window), its lines laid (apply), the paths
    laid again (model.route) and both states measured by the geometry step (measure()); the window's result is kept
    by keep_why (issue 288: the field's thin length does not rise, equal in it the share at 0.2 rises; nothing lost, no
    finding more); else B._small and the state are as before it. got: the paths of raw as laid.
    -> (raw, got) of the last state kept; B._small_window: [per window its record].
    Issue 258 ([solve] small_window_lines = true, with "C" frozen): each box grown round the tracks that leave it and
    come back (grow_box); then every line not laid tried again (most missing first, by name): alone in its own box,
    then with the lines that hold it (blockers(): a line a kept window laid is a line of that window again, a lane stays
    a lane and is laid again never shorter), within budget(P) nominal seconds, until a round keeps nothing; the lines still not
    laid listed with what is in their way (B._small_window["unlaid"])."""
    from Tools.KiCadDesignTools.planning.fanout import model, product
    if P2 is None:
        P2 = data.load(P.dir, P.fan_path)
    variant, frozen, lines_on = "C", True, True              # issue 259: the one way left (the record keeps "variant")
    say =log or (lambda t: (print(t, file=sys.stderr, flush=True), progress.say("window: " + t)))    # issue 301
    model._dump(B, "window", raw=raw, got=got, ties=ties, coupled=coupled, rec=rec, kept=kept, level2=level2,   # the state
                route_attr={k: getattr(model.route, k, None) for k in ("wide", "why", "stuck", "jams", "cut")})  # before (debugging)
    t_all = time.time()
    vt0, nmeas = model.now(P), [0]
    spent = lambda: (model.now(P) - vt0 + MEASURE_S * nmeas[0]) if model.nodes_mode(P) else time.time() - t_all
    spent.budget = budget(P)                                 # issue 272: [solve] small_window_budget
    R = jsonable(record(P, B, copy.deepcopy(raw), got, ties, coupled, rec, kept, level2))
    cur = {"raw": raw, "got": got, "R": R, "m": measure(P2, B.ref, R, caps)}
    first = cur["m"]
    recs = []
    wlaid = set()                                            # issue 258: the lines a kept window laid (not the lanes)

    def attempt(i, w, lines=None, unlay=(), kind=None, thin=None, force=()):
        nonlocal cur
        t0 = time.time()
        balls = product._build_bga(P2, P2.bgas[B.ref], cur["R"])["balls"]
        if lines is None:
            laid = {n for n, r in B._small["balls"].items() if r.get("nodes")}
            w = dict(w, balls=[n for n in w["balls"] if n not in laid and best_effort(B, {n: balls.get(n, {})})])
        else:                                                # issue 258: a line tried again, with its holders
            w = dict(w, balls=list(lines))
        r_ = {"window": i, "side": w["side"], "box": w["box"], "lines": w["balls"]}
        if kind:
            r_["retry"] = kind
        if not w["balls"]:
            recs.append(dict(r_, kept=False, why="no line left"))
            return recs[-1]
        ch_ = list((rec.get("caps") or {}).get("chosen") or [])
        cell_lim, rounds_ = {}, []
        if frozen:                                           # step 8: the paths as the flows give them (the product's
            balls = _dec_balls(B, cur["raw"], cur["got"])    # embed swaps tails of crossing tracks between flows)
        pre = None
        if unlay:                                            # issue 258: lines a kept window laid, lines here again
            pre = copy.deepcopy({k: B._small[k] for k in ("balls", "nodes")})
            for n in unlay:
                e_ = B._small["balls"].pop(n, None)
                if e_ and e_.get("nodes"):
                    B._small["nodes"][e_["layer"]] -= {tuple(q) for q in e_["nodes"]}
        if lines_on:                                         # issue 258: the box round the tracks that come back
            box0 = list(w["box"])
            w["box"], left_ = grow_box(B, balls, w["box"])
            r_["box"] = w["box"]
            if w["box"] != box0:
                r_["box0"] = box0
            if left_:
                r_["gaps_kept"] = sorted(left_)

        def back_out():
            if pre is not None:
                B._small["balls"], B._small["nodes"] = pre["balls"], pre["nodes"]
        raw2, entries, info = solve(P, B, cur["raw"], ties, balls, w, limit=min(300.0, limit), diag=False,
                                    chosen=ch_, units0=cur["got"][6], thin=thin, force=force)
        if lines_on and raw2 is not None and info.get("short_lanes"):    # issue 258: a lane laid shorter: kept
            r_["lanes_held"] = sorted(info["short_lanes"])
            raw2, entries, info = solve(P, B, cur["raw"], ties, balls, w, limit=min(300.0, limit),
                                        diag=False, chosen=ch_, units0=cur["got"][6], keep_lanes=r_["lanes_held"], thin=thin, force=force)
        r_.update({k: info.get(k) for k in ("free", "vars", "cons", "integers", "status", "seconds", "released", "moved",
                                            "freed_sites", "new_sites", "turns", "at02_model_mm", "step7", "caps_changed",
                                            "order_rows")})
        if lines_on:
            r_["cross_rows"] = info.get("cross_rows")
        changed = raw2 is not None and (entries or info.get("caps_changed") or any(info.get("moved", {}).get(k) for k in ("pair", "must", "high")))
        if raw2 is None:                                     # which rows the state as it is breaks (a debugging aid)
            _, _, ci = solve(P, B, cur["raw"], ties, balls, w, limit=60.0, diag=False, chosen=ch_,
                             units0=cur["got"][6], current=True)
            r_["current_broken"] = (ci.get("current") or {}).get("by_tag")
        if raw2 is None or not changed:
            back_out()
            recs.append(dict(r_, kept=False, why="no solution" if raw2 is None else "no line laid", s=round(time.time() - t0, 1)))
            say("window %d %s %s: %s" % (i, w["side"], w["balls"], recs[-1]["why"]))
            return recs[-1]
        r_["laid"] = sorted(entries)
        r_["kept_free"] = sorted({tuple(q) for e in entries.values() for q in _free_flanks(B, e, raw2)})
        save = copy.deepcopy({k: B._small[k] for k in ("balls", "nodes")})
        if pre is not None:
            save = pre
        save_caps = (list(ch_), getattr(B, "cap_fix", None))
        if info.get("caps_changed"):                         # step 7: the parts on their new candidates
            new_ch = [info["caps_changed"].get(k, k) for k in ch_]
            rec["caps"]["chosen"] = new_ch
            B.cap_fix = model.cap_fix(B.cap_cands, new_ch)
        apply(B, raw2, entries)
        n0, nf = len(model.ROUTE_INFO), len(model.FAULTS)
        if frozen:                                           # step 8: inside the window its own solution, outside frozen
            got2, why0 = None, None
            jams0 = None
            for round_ in range(CELL_ROUNDS + 1):
                try:
                    got2 = frozen_got(B, cur["got"], balls, info["frozen_out"], entries)
                except ValueError as ex:
                    got2, why0 = None, "hand-over: %s" % ex
                    break
                if jams0 is None:                            # the cells that did not draw before the window
                    jams0 = _jams(P, B, cur["raw"], cur["got"], info["lays"], w["box"])
                jams = _jams(P, B, raw2, got2, info["lays"], w["box"])
                new = {k: v for k, v in jams.items() if v < jams0.get(k, INF) and v < cell_lim.get(k, INF)}
                rounds_.append({"round": round_, "cells": sorted([L, list(q), v] for (L, q), v in new.items())})
                if not new or round_ == CELL_ROUNDS:
                    break
                cell_lim.update(new)                         # the window again with those cells tightened
                B._small["balls"], B._small["nodes"] = copy.deepcopy(save["balls"]), copy.deepcopy(save["nodes"])
                if pre is not None:                          # (issue 258: the unlaid lines stay unlaid for the solve)
                    for n in unlay:
                        e_ = B._small["balls"].pop(n, None)
                        if e_ and e_.get("nodes"):
                            B._small["nodes"][e_["layer"]] -= {tuple(q) for q in e_["nodes"]}
                if info.get("caps_changed"):
                    rec["caps"]["chosen"], B.cap_fix = list(save_caps[0]), save_caps[1]
                raw2, entries, info = solve(P, B, cur["raw"], ties, balls, w, limit=min(300.0, limit),
                                            diag=False, chosen=ch_, units0=cur["got"][6], cell_lim=cell_lim, thin=thin, force=force,
                                            **({"keep_lanes": r_["lanes_held"]} if r_.get("lanes_held") else {}))
                if raw2 is None:
                    why0 = "no solution with the cells tightened"
                    break
                if info.get("caps_changed"):
                    new_ch = [info["caps_changed"].get(k, k) for k in ch_]
                    rec["caps"]["chosen"] = new_ch
                    B.cap_fix = model.cap_fix(B.cap_cands, new_ch)
                entries = entries or {}
                apply(B, raw2, entries)
            r_["cell_rounds"] = rounds_
            if why0 or got2 is None:
                B._small["balls"], B._small["nodes"] = save["balls"], save["nodes"]
                if info.get("caps_changed") or (rec.get("caps") or {}).get("chosen", save_caps[0]) != save_caps[0]:
                    rec["caps"]["chosen"], B.cap_fix = save_caps[0], save_caps[1]
                recs.append(dict(r_, kept=False, why=why0 or "hand-over failed", s=round(time.time() - t0, 1)))
                say("window %d %s %s: %s" % (i, w["side"], w["balls"], recs[-1]["why"]))
                return recs[-1]
            r_["laid"] = sorted(entries)
        R2 = jsonable(record(P, B, copy.deepcopy(raw2), got2, ties, coupled, rec, kept, level2))
        m2 = measure(P2, B.ref, R2, caps)
        nmeas[0] += 1
        m1 = cur["m"]
        before, after = sum(m1["at02"].get(n, 0.0) for n in w["balls"]), sum(m2["at02"].get(n, 0.0) for n in w["balls"])
        worse = sorted(n for n in m2["at02"] if m2["at02"][n] < m1["at02"].get(n, 0.0) - 0.3)
        f1_, f2_ = sum(m1["at02"].values()), sum(m2["at02"].values())
        near = lambda p_, q_: p_[0] == q_[0] and (p_[2] is None or q_[2] is None or
                                                  math.hypot(p_[2][0] - q_[2][0], p_[2][1] - q_[2][1]) <= NEW_FINDING)
        new_f = [p_ for p_ in m2["problems"] if not any(near(p_, q_) for q_ in m1["problems"])]
        why = keep_why(m1, m2, new_f)                        # issue 288: the field's thin length decides
        r_["thin_grew"] = {n: [round(line_thin(m1, n), 3), round(line_thin(m2, n), 3)] for n in m2["at02"]
                           if line_thin(m2, n) > line_thin(m1, n) + 0.05}
        if why and why.startswith("geometry"):
            r_["new_findings"] = new_f[:10]
        r_.update(at02_before=round(before, 3), at02_after=round(after, 3), worse=worse,
                  field_at02=[round(f1_, 3), round(f2_, 3)], worse_mm={n: [m1["at02"].get(n, 0.0), m2["at02"][n]] for n in worse},
                  field_thin=[round(field_thin(m1), 3), round(field_thin(m2), 3)],
                  share=[round(field_share(m1), 4), round(field_share(m2), 4)],
                  per_line={n: [m1["at02"].get(n, 0.0), m2["at02"].get(n, 0.0)] for n in w["balls"]},
                  findings=[m1["findings"], m2["findings"]], s=round(time.time() - t0, 1))
        del model.ROUTE_INFO[n0:], model.FAULTS[nf:]
        kinds = lambda m: dict(collections.Counter(p_[0] for p_ in m["problems"]))
        r_.update(hp=[m1.get("hp"), m2.get("hp")], must_share=[m1.get("must_share"), m2.get("must_share")],
                  findings_kinds=[kinds(m1), kinds(m2)])
        if why:
            B._small["balls"], B._small["nodes"] = save["balls"], save["nodes"]
            if info.get("caps_changed") or (rec.get("caps") or {}).get("chosen", save_caps[0]) != save_caps[0]:
                rec["caps"]["chosen"], B.cap_fix = save_caps[0], save_caps[1]
            r_.update(kept=False, why=why)
        else:
            cur = {"raw": raw2, "got": got2, "R": R2, "m": m2}
            r_.update(kept=True, why=None)
            wlaid.difference_update(unlay)
            wlaid.update(n for n, e in entries.items() if not e.get("must"))
        recs.append(r_)
        say("window %d %s %s: laid %s, 0.2 %.2f -> %.2f mm, field thin %.2f -> %.2f mm, kept %s %s (%.1f s)" % (
            i, w["side"], w["balls"], r_.get("laid"), before, after, r_["field_thin"][0], r_["field_thin"][1], r_["kept"],
            why or "", r_["s"]))
        return r_
    balls0 = product._build_bga(P2, P2.bgas[B.ref], R)["balls"]
    for i, w in enumerate(windows(B, balls0)):
        if lines_on and spent() > spent.budget:             # issue 258: the budget for all windows
            recs.append({"window": i, "side": w["side"], "box": w["box"], "lines": w["balls"], "kept": False,
                         "why": "budget (%.0f of %.0f nominal s)" % (spent(), spent.budget)})
            continue
        attempt(i, w)
    unlaid = {}
    if lines_on:
        skipped = []
        _retry(P, B, P2, attempt, cur_of=lambda: cur, recs=recs, wlaid=wlaid, spent=spent, say=say, skipped=skipped)
        bl_ = product._build_bga(P2, P2.bgas[B.ref], cur["R"])["balls"]
        dec = _dec_balls(B, cur["raw"], cur["got"])
        refs = part_refs(B, rec, cur["R"])
        for n in sorted(best_effort(B, bl_)):
            if (B._small["balls"].get(n) or {}).get("nodes"):
                continue
            bk = blockers(B, cur["raw"], dec, n, _side_of(bl_.get(n)), refs)
            unlaid[n] = {"at02": cur["m"]["at02"].get(n, 0.0), "field": cur["m"]["field"].get(n, 0.0), "layer": bk["layer"],
                         "blockers": bk["obstacles"][:8], "thin": (cur["m"].get("thin") or {}).get(n) or {}}
            say("line %s not laid (%.2f of %.2f mm at 0.2): %s" % (n, unlaid[n]["at02"], unlaid[n]["field"],
                                                                  ", ".join(unlaid[n]["blockers"]) or "no way to its rim"))
    total = lambda m: sum(m["at02"].values())
    B._small_window = jsonable({"variant": variant, "paths": "frozen" if frozen else "relay", "windows": recs, "seconds": round(time.time() - t_all, 1),
                                "findings": [first["findings"], cur["m"]["findings"]], "findings_start": first["problems"][:30],
                                "at02_field": [round(total(first), 3), round(total(cur["m"]), 3)],
                                "field_mm": [round(sum(first["field"].values()), 3), round(sum(cur["m"]["field"].values()), 3)]})
    if lines_on:                                             # issue 258: per line its stretches below 0.2 (mm per
        thin_ = lambda m: {n: t for n, t in sorted((m.get("thin") or {}).items()) if t}      # width), before and after
        B._small_window.update(jsonable({"unlaid": unlaid, "nominal_s": round(spent(), 1), "budget_s": spent.budget,
                                         "skipped": skipped,
                                         "thin": [thin_(first), thin_(cur["m"])]}))
    for n, r in cur["raw"].items():                          # step 8: the last state kept is the result as it stands
        if r.get("site"):
            B.balls[n]._site = tuple(r["site"])
    return cur["raw"], cur["got"]


def widen(B, box, side, g=GROW):
    """Issue 258: a box g lattice points deeper into the field (away from its rim side) and wider on both flanks."""
    c0, c1, r0, r1 = box
    if side == "E":
        c0 -= g
    elif side == "W":
        c1 += g
    elif side == "N":
        r1 += g
    else:
        r0 -= g
    if side in ("E", "W"):
        r0, r1 = r0 - g, r1 + g
    else:
        c0, c1 = c0 - g, c1 + g
    return [max(-1, c0), min(B.ncol, c1), max(-1, r0), min(B.nrow, r1)]


def retry_trial(B, n, side, holders, wlaid, sides, g=GROW):
    """Issue 258: the window that tries line n again: alone (holders empty) its own box (box_of, widened by g: the
    first pass's box is the narrow one); with holders the
    box holds theirs too: a holder a kept window laid (wlaid) is a line of the window again (to be unlaid first) with
    its lane's points in the box, a lane laid before the windows stays a lane (laid again never shorter) with its
    points in the box, a holder not laid is a line of the window with its own box (sides: {holder: its side}).
    -> (lines, unlay, box)."""
    lines, unlay, box = [n], [], widen(B, box_of(B, [n], side), side, g)

    def add(c0, c1, r0, r1):
        box[:] = [min(box[0], c0), max(box[1], c1), min(box[2], r0), max(box[3], r1)]
    for h in holders:
        lane = (B._small["balls"].get(h) or {}).get("nodes")
        if lane:
            add(min(q[0] for q in lane), max(q[0] for q in lane), min(q[1] for q in lane), max(q[1] for q in lane))
            if h not in wlaid:                               # a lane: laid again in the box, never shorter
                continue
            unlay.append(h)
        hs = sides.get(h) or side
        add(*box_of(B, [h], hs if hs in ("N", "E", "S", "W") else side))
        lines.append(h)
    box[:] = [max(box[0], -1), min(box[1], B.ncol), max(box[2], -1), min(box[3], B.nrow)]
    return lines, unlay, box


def _norm(x):
    """A value made hashable and orderable for trial_key (lists and tuples to tuples, sets and dicts sorted by repr)."""
    if isinstance(x, (list, tuple)):
        return tuple(_norm(v) for v in x)
    if isinstance(x, (set, frozenset)):
        return tuple(sorted((_norm(v) for v in x), key=repr))
    if isinstance(x, dict):
        return tuple(sorted(((_norm(k), _norm(v)) for k, v in x.items()), key=repr))
    return x


def trial_key(B, raw, dec, lines, box, thin, force, unlay):
    """Issue 288: a retry's inputs, as the window's solve reads them: its lines, its box grown as attempt() grows it
    (grow_box on the paths dec), the thin start, the lines forced, the lines unlaid first, and the state inside the box:
    the vias (ball, site, layer, join) whose site touches it, every path's points in it (dec: the flows' paths), the
    laid lanes' points in it (B._small), the chosen parts' vias, closed sites and blocked edges there (B.cap_fix).
    Two retries with one key are the same solve on the same state: a refused one need not run again. -> a hashable."""
    gbox, _ = grow_box(B, dec, list(box))
    c0, c1, r0, r1 = gbox
    inp = lambda q: c0 <= q[0] <= c1 and r0 <= q[1] <= r1
    ins = lambda s_: c0 - 1 <= s_[0] <= c1 + 1 and r0 - 1 <= s_[1] <= r1 + 1
    vias = [(n, r["site"], r.get("layer"), r.get("join")) for n, r in raw.items() if r.get("site") and ins(r["site"])]
    paths = [(n, d.get("layer"), [q for q in d.get("nodes") or [] if inp(q)]) for n, d in dec.items()
             if any(inp(q) for q in d.get("nodes") or [])]
    lanes = [(n, e.get("layer"), [q for q in e["nodes"] if inp(q)]) for n, e in ((B._small or {}).get("balls") or {}).items()
             if e.get("nodes") and any(inp(q) for q in e["nodes"])]
    cf = getattr(B, "cap_fix", None) or {}
    parts = ([m_ for m_ in cf.get("must", ()) if ins(m_[0])], {q: v for q, v in (cf.get("closed") or {}).items() if ins(q)},
             [e for e in cf.get("blocked", ()) if any(inp(q) for q in e if isinstance(q, (list, tuple)))])
    return _norm((lines, gbox, bool(thin), force, sorted(unlay), set(_norm(vias)), set(_norm(paths)), set(_norm(lanes)),
                  parts))


def _retry(P, B, P2, attempt, cur_of, recs, wlaid, spent, say, skipped=None):
    """Issue 258: every line not laid tried again (run_all's doc), rounds while one keeps something. Issue 288: a retry
    whose inputs (trial_key) are those of one refused before takes its verdict without a solve (its "fits" too: no thin
    start after a try at 0.2 all the way that had a solution); skipped: [the retries so taken]."""
    from Tools.KiCadDesignTools.planning.fanout import product
    refused = {}                                             # trial_key -> the refused retry's record
    for round_ in range(4):
        kept_any = False
        cur = cur_of()
        bl_ = product._build_bga(P2, P2.bgas[B.ref], cur["R"])["balls"]
        miss = lambda n: cur["m"]["field"].get(n, 0.0) - cur["m"]["at02"].get(n, 0.0)
        todo = sorted((n for n in best_effort(B, bl_) if not (B._small["balls"].get(n) or {}).get("nodes")
                       and miss(n) > 0.3 and _side_of(bl_.get(n))), key=lambda n: (-round(miss(n), 3), n))
        for n in todo:
            if (B._small["balls"].get(n) or {}).get("nodes"):
                continue                                     # (laid by a retry of another line meanwhile)
            fits = False                                     # a try at 0.2 all the way had a solution: no thin start
            for kind in ("alone", "holders") + (("alone thin", "holders thin") if RETRY_THIN else ()):
                if kind.endswith("thin") and fits:
                    break
                if spent() > spent.budget:
                    say("windows: budget spent (%.0f of %.0f nominal s)" % (spent(), spent.budget))
                    return
                cur = cur_of()
                bl_ = product._build_bga(P2, P2.bgas[B.ref], cur["R"])["balls"]
                side = _side_of(bl_.get(n))
                if not side or n not in best_effort(B, {n: bl_.get(n) or {}}):
                    break
                hs = []
                if kind.startswith("holders"):
                    bk = blockers(B, cur["raw"], _dec_balls(B, cur["raw"], cur["got"]), n, side)
                    hs = [h for h in bk["holders"] if h != n]
                    if not hs:
                        continue
                lines, unlay, box = retry_trial(B, n, side, hs, wlaid, {h: _side_of(bl_.get(h)) for h in hs})
                key = trial_key(B, cur["raw"], _dec_balls(B, cur["raw"], cur["got"]), lines, box, kind.endswith("thin"),
                                (n,), unlay)
                if key in refused:                           # issue 288: the same solve on the same state
                    r0_ = refused[key]
                    fits = fits or r0_.get("why") not in ("no solution", "no line left")
                    if skipped is not None:
                        skipped.append({"lines": lines, "retry": kind, "same_as": r0_["window"], "why": r0_.get("why")})
                    say("retry %s %s: as window %d (%s), not solved again" % (kind, lines, r0_["window"], r0_.get("why")))
                    continue
                r_ = attempt(len(recs), {"side": side, "box": box}, lines=lines, unlay=unlay, kind=kind,
                             thin=True if kind.endswith("thin") else None, force=(n,))     # (the line tried is laid)
                fits = fits or r_.get("why") not in ("no solution", "no line left")
                if r_.get("kept"):
                    kept_any = True
                    break
                refused[key] = r_
        if not kept_any:
            return


def part_refs(B, rec, R):
    """Issue 258: {chosen candidate: its ref} by the record's placed parts (same centre); a candidate not found: "part"."""
    C_ = getattr(B, "cap_cands", None)
    placed = ((R or {}).get("caps") or {}).get("placed") or []
    out = {}
    for k in ((rec or {}).get("caps") or {}).get("chosen") or ():
        c = C_.cands[k]["centre"] if C_ is not None else None
        out[k] = next((p_["ref"] for p_ in placed if c is not None and p_.get("centre") is not None
                       and abs(p_["centre"][0] - c[0]) < 1e-6 and abs(p_["centre"][1] - c[1]) < 1e-6), "part")
    return out


def blockers(B, raw, balls, n, side, refs=None):
    """Issue 258: what keeps line n from a 0.2 track to its rim, on the state as it stands. The cheapest way on each
    layer of its window layers from the feed points of its via to a rim point of `side` (its class's sides when None):
    a step costs its length in pitches, and OBSTACLE more for each thing in the way: another track at a point it
    enters (ball), a lane's point (must lane / lane), a via beside a step that leaves no room for 0.2 (via, named by
    its ball and the part that keeps it), a part's body over the step (part), a step closed otherwise (closed).
    -> {"layer", "obstacles": [names in the way's order, each once], "holders": [the best-effort small lines among
    them], "pitches"} (layer None: no way at all)."""
    import heapq
    from Tools.KiCadDesignTools.planning.fanout import model
    refs = refs or {}
    sfix = getattr(B, "_small", None) or {"balls": {}}
    cfx = getattr(B, "cap_fix", None) or {"must": set(), "layer": None, "blocked": set()}
    C_ = getattr(B, "cap_cands", None)
    pad = B.pad_layer
    via_at = collections.defaultdict(list)
    for m, r in raw.items():
        if r.get("site"):
            via_at[tuple(r["site"])].append(m)
    have = set(via_at)
    must_part = collections.defaultdict(list)                # (site, net) a placed part needs -> its refs
    for k, ref in sorted(refs.items(), key=lambda kv: kv[0]):
        if C_ is None:
            break
        c, T = C_.cands[k], C_.types[C_.cands[k]["type"]]
        must_part[tuple(c["gnd"]["site"]), T["gnd"]].append(ref)
        if c["rail"]["site"] is not None:
            must_part[tuple(c["rail"]["site"]), T["rail"]].append(ref)
    body = {}
    for k, ref in sorted(refs.items(), key=lambda kv: kv[0]):
        for e in (C_.cands[k].get("edges") or ()) if C_ is not None else ():
            body.setdefault(tuple(map(tuple, e)), ref)
    b = B.balls[n]
    sides = side or "".join(B.classes[b.cls]["sides"])
    lays = [L for L in (getattr(b, "win_layers", None) or b.layers) if L in B.layers and L != pad]
    site = tuple(raw[n]["site"]) if (raw.get(n) or {}).get("site") else None
    best = None
    for L in lays:
        on = collections.defaultdict(list)                   # point -> the things there
        for m, r_ in sorted(sfix["balls"].items()):
            if m != n and r_.get("nodes") and r_.get("layer") == L:
                for q in r_["nodes"]:
                    on[tuple(q)].append(("must lane " if B.balls[m].must else "lane ") + m)
        for m, d in sorted(balls.items()):
            if m != n and d.get("layer") == L and not (sfix["balls"].get(m) or {}).get("nodes"):
                for q in d.get("nodes") or ():
                    on[tuple(q)].append("ball " + m)
        shut = set((getattr(B, "block_edges", None) or {}).get(L, ())) | set((getattr(B, "_jblock", None) or {}).get(L, ()))
        shut |= set(map(tuple, (sfix.get("strips") or {}).get(L, ())))      # as the window model closes them
        for s_ in sorted(s_ for s_ in via_at if s_ in (getattr(B, "line_fx", None) or {})):
            shut |= set(B.line_fx[s_]["in_closed"])
        for k_ in getattr(B, "out_sites", ()) or ():
            e_ = model.rim_edge(B, L, (k_[0], k_[1])) if k_ in via_at else None
            if e_ is not None:
                shut.add(e_)
        shut_n = {(s_[0], s_[1]) for s_ in via_at if len(s_) == 3 and s_ in B.empty_sites and n not in via_at[s_]}

        def step(p_, q_):
            e = _edge(p_, q_)
            obs = []
            if cfx.get("layer") == L and e in cfx.get("blocked", ()):
                obs.append("part " + body.get(e, "body"))
            elif e in shut or q_ in shut_n:
                obs.append("closed")
            if not B.rim_sides(L, q_):
                obs += [t for t in on.get(q_, ()) if t not in obs]
                fl, width = B.flank(L, *e)
                if data.flank_count(B, L, e, have) > data.max_vias(B, WIDTH, width):
                    for s_ in fl:
                        for m in via_at.get(s_, ()):
                            nm = "own via" if m == n else "via " + m
                            ps = must_part.get((s_, B.balls[m].net))
                            obs.append(nm + (" (part %s)" % "/".join(ps) if ps else ""))
            return obs
        adj = collections.defaultdict(list)
        for p_, q_ in B.edges(L):
            adj[p_].append(q_), adj[q_].append(p_)
        dist, prev, heap = {}, {}, []
        for q in (B.feed(L, site) if site else ()):
            dist[q] = 0.0
            heapq.heappush(heap, (0.0, q))
        end = None
        while heap:
            d0, p_ = heapq.heappop(heap)
            if d0 > dist.get(p_, INF):
                continue
            rs = B.rim_sides(L, p_)
            if rs:
                if any(s_ in sides for s_ in rs):
                    end = p_
                    break
                continue
            for q_ in sorted(adj[p_]):
                d1 = d0 + 1.0 + OBSTACLE * len(step(p_, q_))
                if d1 < dist.get(q_, INF) - 1e-9:
                    dist[q_], prev[q_] = d1, p_
                    heapq.heappush(heap, (d1, q_))
        if end is None:
            continue
        way = [end]
        while way[-1] in prev:
            way.append(prev[way[-1]])
        way.reverse()
        obs = []
        for p_, q_ in zip(way, way[1:]):
            obs += [t for t in step(p_, q_) if t not in obs]
        cand = (dist[end], L)
        if best is None or cand < best[0]:
            best = (cand, {"layer": L, "obstacles": obs, "pitches": len(way) - 1})
    if best is None:
        return {"layer": None, "obstacles": [], "holders": [], "pitches": None}
    out = best[1]
    out["holders"] = sorted({t.split(" ")[-1] for t in out["obstacles"] if t.startswith(("lane ", "ball "))
                             and B.balls[t.split(" ")[-1]].kind == "track" and not B.balls[t.split(" ")[-1]].must})
    return out


def _dec_balls(B, raw, got):
    """Step 8: {ball: {"layer", "nodes"}} of a paths result as its flows give them (product.layer_paths, before the
    product's embed, which swaps the tails of two crossing tracks of different flows): the paths the frozen hand-over
    takes out and puts back."""
    from Tools.KiCadDesignTools.planning.fanout import product
    flows, sinks, start, lost, own, side, units, crossed = got
    for n, r in raw.items():
        if r.get("site"):
            B.balls[n]._site = tuple(r["site"])
    out = {}
    for L in flows:
        here = lambda n, L=L: (raw.get(n) or {}).get("layer") == L
        paths, _, _ = product.layer_paths(B, L, flows[L], sinks.get(L, {}), start, own, side, (units or {}).get(L, {}), here)
        for n, nd in paths.items():
            out[n] = {"layer": L, "nodes": [list(q) for q in nd]}
    return out


def _jams(P, B, raw, got, lays, box):
    """Step 8: the cells inside the box whose bends the geometry step cannot draw (model.cell_jams on each of the
    window's layers, the state as it stands) -> {(layer, point): the tracks through it less one}."""
    from Tools.KiCadDesignTools.planning.fanout import model
    c0, c1, r0, r1 = box
    flows, sinks, start, lost, own, side, units, crossed = got
    for n, r in raw.items():                                 # the vias as this state has them (product.start_angle)
        if r.get("site"):
            B.balls[n]._site = tuple(r["site"])
    out = {}
    for L in lays:
        if L not in flows:
            continue
        for q, v_ in model.cell_jams(P, B, L, raw, flows[L], sinks.get(L, {}), start, own, side, (units or {}).get(L, {})).items():
            if c0 <= q[0] <= c1 and r0 <= q[1] <= r1:
                out[L, tuple(q)] = v_
    return out


def _sides(B, L, e, v):
    """The vias at the two sides of strip e of layer L as two lists of (var, 1.0) (its flank site and the corridor
    midpoints that stand in for it), in the order of B.flank."""
    fl, _ = B.flank(L, *e)
    st = data.stand_list(B, L, e)
    return [([(v[k], 1.0)] if k in v else []) + ([(v[m], 1.0) for m in st[i] if m in v] if st else []) for i, k in enumerate(fl)]


def _free_flanks(B, e, raw):
    """The free flank sites of a laid line's 0.2 steps."""
    vias = {tuple(r["site"]) for r in raw.values() if r.get("site")}
    nd = [tuple(q) for q in e["nodes"]]
    out = set()
    for (p_, q_), w_ in zip(zip(nd, nd[1:]), e["wide"]):
        if w_:
            out |= {s for s in B.flank(e["layer"], *_edge(p_, q_))[0] if s not in vias}
    return out


def diagnose(M, tags, P, limit=30.0):
    """A debugging aid for an infeasible window model: solved again without each block of rows in turn ->
    {block: status}."""
    import copy as _copy
    out = {}
    for t in sorted(set(tags)):
        M2 = _copy.copy(M)
        M2.lo, M2.hi = list(M.lo), list(M.hi)
        for i, tt in enumerate(tags):
            if tt == t:
                M2.lo[i], M2.hi[i] = -INF, INF
        x, si = M2.solve(limit, P.solve["seed"], P.solve["threads"], 1e-6, step="diagnose")
        out[t] = si["status"]
    return out
