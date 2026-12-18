"""BGA fan-out, the geometry step's local repair (issue 228 round 4). Pure Python (KiCad's python runs the geometry).

Where the drawn copper breaks a rule (a segment shorter than min_seg_k x its width, a clearance, a hole to copper, a
pair unit's gap), the tracks around that place keep their topology (the cells and strips they pass, their order, the
side of every via and pad) and each one's sequence of directions; only where its lines lie changes. A line of a track
(one or more collinear pieces) has one free number, its offset along its normal (a horizontal line its y, a vertical
one its x, a 45 degree one its intercept); a vertex is where two consecutive lines meet. Every rule is then linear in
those offsets, as long as each pair of nearby copper keeps the side it is on now:

  length      a piece's length along its direction >= its shortest segment (and > 0: no piece turns over)
  parallel    two parallel pieces of different nets that overlap along their direction: the offset difference >=
              their half widths + the clearance (a pair unit's two coupled pieces: = its pitch)
  corner      a vertex of one track whose foot falls inside a piece of another: its distance to that piece's line >=
              the half widths + clearance; else vertex against vertex along one direction (a conservative bound: the
              line between the two now, a supporting half-plane; tried second, the octilinear direction that
              separates them most now)
  vias, pads  the same against fixed points (via: its pad + clearance and its hole + hole to copper; pad layer pads)
  moves       every offset within +- MOVE_MAX of where it is

The repair minimises the total move (sum of |offset changes|, an L1 objective) over the tracks in a window round the
finding, everything else fixed (a small LP: _lp, a two-phase simplex, Bland's rule against cycling; rows far from
tight now (slack above 2 clearances) are left out first; only when a solution fails the check, the rows within 20
clearances too; bounded: at most PIVOTS pivots, no LP of more than MAX_ROWS rows after duplicates, so that the step
stays seconds). A result counts when the copper in and round the window, measured as the self-check measures it, has
fewer findings, none on a moved piece and nothing new. Only when no LP has a solution at all, the direction sequences
are varied without changing the topology (_variants: a straight piece out of the via before a track's first 45 degree
piece), then the LP again. What no candidate fixes stays as drawn and is reported. The geometry's callers can switch it
off (D["repair"] False: model.cell_jams judges the cells as the solver left them).
Nothing runs where nothing was found: a drawing without findings is byte for byte what it was.
"""
import collections, math, os, sys

SQ2 = math.sqrt(2.0)
MOVE_MAX = 0.15          # mm: the most a line may move
WINDOW = 1.5             # pitches round the finding: the tracks whose lines may move
PIVOTS = 400             # the most simplex pivots per LP (beyond: no solution; bounded, deterministic)
MAX_ROWS = 300           # an LP with more rows (after duplicates) is not tried: reported as it is
EPS = 1e-9


# ---------------------------------------------------------------------------------------------------- the LP
def _lp(c, rows, nvar):
    """min c.x subject to rows [(coefs {j: a}, op, b)] (op ">=" or "=="), x >= 0. Two-phase simplex, Bland's rule.
    -> x (list) or None (infeasible)."""
    m = len(rows)
    # standard form: a.x - s = b (>=) or a.x = b, b >= 0 (a row times -1 where b < 0; its slack then + s)
    T = []
    nslack = sum(1 for r in rows if r[1] == ">=")
    need_art = [i for i, r in enumerate(rows) if not (r[1] == ">=" and r[2] <= 0)]    # a row that holds at x = 0 starts
    art_of = {i: k for k, i in enumerate(need_art)}                                    # with its slack in the basis
    ncol = nvar + nslack + len(need_art)                     # x, slacks, artificials
    basis = []
    k_s = nvar
    for i, (co, op, b) in enumerate(rows):
        row = [0.0] * (ncol + 1)
        for j, a in co.items():
            row[j] += a
        ks = None
        if op == ">=":
            row[k_s] = -1.0
            ks = k_s
            k_s += 1
        row[-1] = b
        if b < 0 or (b == 0 and i not in art_of):
            row = [-v for v in row]
        if i in art_of:
            row[nvar + nslack + art_of[i]] = 1.0
            basis.append(nvar + nslack + art_of[i])
        else:
            basis.append(ks)
        T.append(row)

    def pivot(r, q):
        piv = T[r][q]
        T[r] = [v / piv for v in T[r]]
        for i in range(len(T)):
            if i != r and abs(T[i][q]) > EPS:
                f = T[i][q]
                Ti, Tr = T[i], T[r]
                T[i] = [a - f * b for a, b in zip(Ti, Tr)]
        basis[r] = q

    def run(cost, allowed):
        # the reduced costs as a row of their own, pivoted with the others; the most negative enters (Bland's rule,
        # the first negative, after a run of degenerate pivots, so that it cannot cycle)
        d = list(cost)
        for i, bi in enumerate(basis):
            if cost[bi]:
                d = [a - cost[bi] * b for a, b in zip(d, T[i])]
        degenerate = 0
        for _it in range(PIVOTS):
            inb = set(basis)
            cand = [j for j in range(ncol) if allowed[j] and j not in inb and d[j] < -1e-9]
            if not cand:
                return True
            q = cand[0] if degenerate > 50 else min(cand, key=lambda j: (d[j], j))
            r, best = None, None
            for i in range(len(T)):
                if T[i][q] > 1e-9:
                    ratio = T[i][-1] / T[i][q]
                    if best is None or ratio < best - 1e-12 or (abs(ratio - best) <= 1e-12 and basis[i] < basis[r]):
                        r, best = i, ratio
            if r is None:
                return False                                 # unbounded
            degenerate = degenerate + 1 if best <= 1e-12 else 0
            pivot(r, q)
            f = d[q]
            d = [a - f * b for a, b in zip(d, T[r])]
        return False

    art = set(range(nvar + nslack, ncol))
    cost1 = [1.0 if j in art else 0.0 for j in range(ncol)] + [0.0]
    run(cost1, [True] * ncol)
    if sum(T[i][-1] for i, bi in enumerate(basis) if bi in art) > 1e-6:
        return None
    for i, bi in enumerate(basis):                           # drive the artificials out of the basis
        if bi in art:
            q = next((j for j in range(nvar + nslack) if abs(T[i][j]) > 1e-9), None)
            if q is not None:
                pivot(i, q)
    cost2 = list(c) + [0.0] * (ncol - nvar) + [0.0]
    if not run(cost2, [j not in art for j in range(ncol)]):
        return None
    x = [0.0] * nvar
    for i, bi in enumerate(basis):
        if bi < nvar:
            x[bi] = T[i][-1]
    return x


# ---------------------------------------------------------------------------------------------------- distances
def _pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _seg_seg(a, b, c, d):
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)
    if orient(a, b, c) != orient(a, b, d) and orient(c, d, a) != orient(c, d, b):
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def _dir(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    return ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))


# ---------------------------------------------------------------------------------------------------- the faults
def faults(segs, env, K, box=None):
    """The rule breaks among segs (Seg of one layer) and against env (vias [(pos, net)], pads [(pos, r, net)]) with a
    piece in box (x0, y0, x1, y1), or everywhere: [(kind, pos, (ids of the pieces involved))]. Kinds as the
    self-check's: short (K["shortest"](seg)), clearance (tracks, a via's pad, a pad), hole, pair_gap (K["pairs"]:
    {ball: (partner, centre pitch, gap)}, pieces of role "lead")."""
    s, out = K["s"], []
    inb = (lambda p: True) if box is None else (lambda p: box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3])
    mine = [x for x in segs if inb(x.a) or inb(x.b)]
    grid = collections.defaultdict(list)
    cell = K["cell"]
    key = lambda p: (int(p[0] // cell), int(p[1] // cell))

    def keys(a, b):
        return {(i, j) for i in range(min(key(a)[0], key(b)[0]), max(key(a)[0], key(b)[0]) + 1)
                for j in range(min(key(a)[1], key(b)[1]), max(key(a)[1], key(b)[1]) + 1)}
    for x in segs:
        for k in keys(x.a, x.b):
            grid[k].append(x)
    seen = set()
    for x in mine:
        if math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) < K["shortest"](x) - 0.5:
            out.append(("short", x.a, (id(x),)))
        near = {}
        for k in keys(x.a, x.b):
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for y in grid.get((k[0] + i, k[1] + j), ()):
                        near[id(y)] = y
        for y in near.values():
            if y.net == x.net or (id(y), id(x)) in seen:
                continue
            seen.add((id(x), id(y)))
            if _seg_seg(x.a, x.b, y.a, y.b) - x.w / 2.0 - y.w / 2.0 < s - 0.5:
                out.append(("clearance", x.a, (id(x), id(y))))
        lo_x, hi_x = min(x.a[0], x.b[0]) - cell, max(x.a[0], x.b[0]) + cell
        lo_y, hi_y = min(x.a[1], x.b[1]) - cell, max(x.a[1], x.b[1]) + cell
        for pos, net in env["vias"]:
            if net == x.net or not (lo_x <= pos[0] <= hi_x and lo_y <= pos[1] <= hi_y):
                continue
            d = _pt_seg(pos, x.a, x.b) - x.w / 2.0
            if d - K["rvia"] < s - 0.5:
                out.append(("clearance", pos, (id(x),)))
            elif d - K["rhole"] < K["h2c"] - 0.5:
                out.append(("hole", pos, (id(x),)))
        for pos, r, net in env["pads"]:
            if net != x.net and lo_x <= pos[0] <= hi_x and lo_y <= pos[1] <= hi_y and _pt_seg(pos, x.a, x.b) - r - x.w / 2.0 < s - 0.5:
                out.append(("clearance", pos, (id(x),)))
    pairs = K.get("pairs") or {}
    done = set()
    for x in mine:
        if x.role != "lead" or x.ball not in pairs or x.ball in done:
            continue
        q, lp, gp = pairs[x.ball][:3]
        pw = pairs[x.ball][3] if len(pairs[x.ball]) > 3 else None
        done |= {x.ball, q}
        ids = {}
        ta, tb = [], []
        for y in segs:
            if y.role == "lead" and y.ball in (x.ball, q):
                (ta if y.ball == x.ball else tb).append((y.a, y.b, y.w))
                ids[(y.a, y.b, y.w)] = id(y)
        for perp, sa, sb in K["coupled"](ta, tb, lp + K["w"] + s):
            g = perp - (sa[2] + sb[2]) / 2.0
            if pw and (sa[2] < pw or sb[2] < pw) and g >= gp - K["tol"]:
                continue                                     # a narrowed stretch of a class pair (as the self-check)
            if (g < gp - K["tol"] or (g > gp + K["tol"] and perp <= K["bend_tol"] * lp)) and (inb(sa[0]) or inb(sa[1])):
                out.append(("pair_gap", sa[0], (ids[sa], ids[sb])))
    return out


# ---------------------------------------------------------------------------------------------------- the model
class _Expr:
    """An affine point or number: const + sum of coef * offset over the lines' offsets (var index -> coef)."""
    __slots__ = ("c", "k")

    def __init__(self, c, k=None):
        self.c, self.k = c, dict(k or {})


def _chain(segs, ball, layer):
    """A track's lead pieces in order (each one's end the next one's start), else None."""
    ps = [x for x in segs if x.role == "lead" and x.ball == ball and x.layer == layer]
    if not ps:
        return None
    if any(p.b != q.a for p, q in zip(ps, ps[1:])):        # (an exit's piece is appended at the end of segs:
        ends = {p.a for p in ps}                             # follow the ends from the piece nothing leads into)
        nxt = {p.a: p for p in ps}
        first = [p for p in ps if p.a not in {q.b for q in ps}]
        if len(first) != 1 or len(nxt) != len(ps):
            return None
        out, p = [], first[0]
        while p is not None and len(out) <= len(ps):
            out.append(p)
            p = nxt.get(p.b) if p.b in ends else None
        if len(out) != len(ps):
            return None
        ps = out
    return ps


def _lines(ps):
    """The pieces grouped into lines: [{"d": direction, "pieces": [...]}] (a line: collinear consecutive pieces)."""
    out = []
    for p in ps:
        d = _dir(p.a, p.b)
        if out and (d == out[-1]["d"] or d == (0, 0)):
            out[-1]["pieces"].append(p)
        else:
            out.append({"d": d, "pieces": [p]})
    return out


def _model(tracks, var_of):
    """Each track's pieces as (piece, start expr, end expr) with the lines' offsets as variables. tracks: {ball:
    lines}; var_of: {(ball, line index): var}. A vertex is where two consecutive lines meet, a cut between two pieces
    of one line moves with the line, the track's first and last points stay."""
    out = {}
    for ball, lines in tracks.items():
        rows = []
        for li, ln in enumerate(lines):
            d = ln["d"]
            n = (-d[1], d[0])
            nn = float(n[0] * n[0] + n[1] * n[1])
            v = var_of.get((ball, li))

            def vertex(lj):
                """Lines lj and lj + 1 meet."""
                A, Bl = lines[lj], lines[lj + 1]
                n1 = (-A["d"][1], A["d"][0])
                n2 = (-Bl["d"][1], Bl["d"][0])
                det = float(n1[0] * n2[1] - n1[1] * n2[0])
                p0 = A["pieces"][-1].b
                k = {}
                v1, v2 = var_of.get((ball, lj)), var_of.get((ball, lj + 1))
                if v1 is not None:
                    k[v1] = (n2[1] / det, -n2[0] / det)
                if v2 is not None:
                    k[v2] = (-n1[1] / det, n1[0] / det)
                return _Expr(p0, k)
            start = vertex(li - 1) if li > 0 else _Expr(ln["pieces"][0].a)
            end = vertex(li) if li < len(lines) - 1 else _Expr(ln["pieces"][-1].b)
            shift = {v: (n[0] / nn, n[1] / nn)} if v is not None else {}
            pts = [start] + [_Expr(p.b, shift) for p in ln["pieces"][:-1]] + [end]
            for p, a, b in zip(ln["pieces"], pts, pts[1:]):
                rows.append((p, a, b, d))
        out[ball] = rows
    return out


def _lin(u, P, Q=None):
    """u . (P - Q) as (const, {var: coef}) (P, Q: _Expr points or fixed tuples)."""
    def e(X):
        return X if isinstance(X, _Expr) else _Expr(X)
    P = e(P)
    c = u[0] * P.c[0] + u[1] * P.c[1]
    k = {v: u[0] * a[0] + u[1] * a[1] for v, a in P.k.items()}
    if Q is not None:
        Q = e(Q)
        c -= u[0] * Q.c[0] + u[1] * Q.c[1]
        for v, a in Q.k.items():
            k[v] = k.get(v, 0.0) - (u[0] * a[0] + u[1] * a[1])
    return c, k


OCT = [(1, 0), (0, 1), (-1, 0), (0, -1), (1 / SQ2, 1 / SQ2), (-1 / SQ2, 1 / SQ2), (1 / SQ2, -1 / SQ2), (-1 / SQ2, -1 / SQ2)]


def _rows(model, others, env, K, near, mode="exact"):
    """The LP's rows [(const, {var: coef}, op, need)]: value = const + coefs . offsets op need. near: a row is taken
    when its slack now is below this (grid units)."""
    s = K["s"]
    out = []
    pieces = [(ball, p, a, b, d) for ball, rs in model.items() for p, a, b, d in rs]
    moving = lambda a, b: bool(a.k or b.k)
    for ball, p, a, b, d in pieces:                          # length
        if moving(a, b):
            u = (d[0] / math.hypot(*d), d[1] / math.hypot(*d))
            c, k = _lin(u, b, a)
            out.append((c, k, ">=", K["shortest"](p) + 1))
    fixed = [(None, q, _Expr(q.a), _Expr(q.b), _dir(q.a, q.b)) for q in others]
    allp = pieces + fixed

    def pt_rows(P, A, Bp, d, X, need):
        """Point X (expr or tuple) against piece A-Bp of direction d."""
        X = X if isinstance(X, _Expr) else _Expr(X)
        ax, ay, bx, by = A.c[0], A.c[1], Bp.c[0], Bp.c[1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        t = -1.0 if l2 == 0 else ((X.c[0] - ax) * dx + (X.c[1] - ay) * dy) / l2
        if 0.0 < t < 1.0:
            ln_ = math.sqrt(l2)
            nu = (-dy / ln_, dx / ln_)
            sg = 1.0 if nu[0] * (X.c[0] - ax) + nu[1] * (X.c[1] - ay) >= 0 else -1.0
            nu = (sg * nu[0], sg * nu[1])
            c, k = _lin(nu, X, A)
            if c - need < near:
                out.append((c, k, ">=", need))
        else:
            for E in (A, Bp):                                # exact: along the line between the two now (a
                ex, ey = X.c[0] - E.c[0], X.c[1] - E.c[1]    # supporting half-plane); else the octilinear direction
                dd = math.hypot(ex, ey)                      # that separates them most now
                best = (ex / dd, ey / dd) if dd and mode == "exact" else \
                    max(OCT, key=lambda u: u[0] * ex + u[1] * ey)
                c, k = _lin(best, X, E)
                if c - need < near:
                    out.append((c, k, ">=", need))
    seen = set()
    for i, (bp, P, A, Bp, dP) in enumerate(pieces):
        for j, (bq, Q, C, D, dQ) in enumerate(allp):
            if Q is P or Q.net == P.net or (j < len(pieces) and (j, i) in seen):
                continue
            seen.add((i, j))
            if max(min(A.c[0], Bp.c[0]), min(C.c[0], D.c[0])) - min(max(A.c[0], Bp.c[0]), max(C.c[0], D.c[0])) > K["pitch"] or \
                    max(min(A.c[1], Bp.c[1]), min(C.c[1], D.c[1])) - min(max(A.c[1], Bp.c[1]), max(C.c[1], D.c[1])) > K["pitch"]:
                continue                                     # boxes farther apart than a pitch
            need = (P.w + Q.w) / 2.0 + s + 1
            pr = (K.get("pairs") or {}).get(P.ball)
            if pr and pr[0] == Q.ball and Q.role == "lead" and dP != (0, 0) and dQ != (0, 0) and \
                    dP[0] * dQ[1] - dP[1] * dQ[0] == 0:
                ln_ = math.hypot(*dP)
                nu = (-dP[1] / ln_, dP[0] / ln_)
                c, k = _lin(nu, C, A)
                sg = 1.0 if c >= 0 else -1.0
                c, k = sg * c, {v: sg * a for v, a in k.items()}
                lp = pr[1]
                ux = (dP[0] / ln_, dP[1] / ln_)
                t0 = sorted((_lin(ux, C, A)[0], _lin(ux, D, A)[0]))
                L_ = _lin(ux, Bp, A)[0]
                if min(L_, t0[1]) - max(0.0, t0[0]) > 0.5 and abs(c) <= K["bend_tol"] * lp:
                    out.append((c, k, ">=", lp - K["tol"] / 2.0))
                    out.append((-c, {v: -a for v, a in k.items()}, ">=", -(lp + K["tol"] / 2.0)))
                    continue
            for X in (C, D):
                pt_rows(P, A, Bp, dP, X, need)
            for X in (A, Bp):
                pt_rows(Q, C, D, dQ, X, need)
    for bp, P, A, Bp, dP in pieces:
        if not (A.k or Bp.k):
            continue
        for pos, net in env["vias"]:
            if net != P.net and min(A.c[0], Bp.c[0]) - K["pitch"] <= pos[0] <= max(A.c[0], Bp.c[0]) + K["pitch"] and \
                    min(A.c[1], Bp.c[1]) - K["pitch"] <= pos[1] <= max(A.c[1], Bp.c[1]) + K["pitch"]:
                pt_rows(P, A, Bp, dP, pos, max(K["rvia"] + s, K["rhole"] + K["h2c"]) + P.w / 2.0 + 1)
        for pos, r, net in env["pads"]:
            if net != P.net and min(A.c[0], Bp.c[0]) - K["pitch"] <= pos[0] <= max(A.c[0], Bp.c[0]) + K["pitch"] and \
                    min(A.c[1], Bp.c[1]) - K["pitch"] <= pos[1] <= max(A.c[1], Bp.c[1]) + K["pitch"]:
                pt_rows(P, A, Bp, dP, pos, r + s + P.w / 2.0 + 1)
    return out


def _solve(tracks, var_of, others, env, K, near, mode="exact"):
    """One LP over the movable lines -> {ball: [(piece, new a, new b)]} or None."""
    model = _model(tracks, var_of)
    rows = _rows(model, others, env, K, near, mode)
    nv = len(var_of)
    norm = {}
    for (ball, li), v in var_of.items():
        d = tracks[ball][li]["d"]
        norm[v] = math.hypot(-d[1], d[0])
    cost = []
    for v in range(nv):
        cost += [1.0 / norm[v], 1.0 / norm[v]]
    lp_rows, seen = [], set()
    for c, k, op, need in rows:
        co = {}
        for v, a in k.items():
            if abs(a) > 1e-12:
                co[2 * v] = co.get(2 * v, 0.0) + a
                co[2 * v + 1] = co.get(2 * v + 1, 0.0) - a
        if not co:
            continue                                         # between fixed copper: not the LP's
        key = (op, round(need - c, 1), tuple(sorted((j, round(a, 6)) for j, a in co.items())))
        if key in seen:                                      # the same row twice (a vertex of two pieces)
            continue
        seen.add(key)
        lp_rows.append((co, op, need - c))
    if os.environ.get("FANOUT_REPAIR_TRACE"):
        print("    LP rows", len(lp_rows), "vars", nv, file=sys.stderr, flush=True)
    if len(lp_rows) > MAX_ROWS:
        return None                                          # too big for a local repair: reported as it is
    mv = K["move_max"]
    for v in range(nv):
        lp_rows.append(({2 * v: -1.0}, ">=", -mv * norm[v]))
        lp_rows.append(({2 * v + 1: -1.0}, ">=", -mv * norm[v]))
    x = _lp(cost, lp_rows, 2 * nv)
    if x is None:
        return None
    delta = [x[2 * v] - x[2 * v + 1] for v in range(nv)]
    val = lambda E: (int(round(E.c[0] + sum(delta[v] * a[0] for v, a in E.k.items()))),
                     int(round(E.c[1] + sum(delta[v] * a[1] for v, a in E.k.items()))))
    return {ball: [(p, val(a), val(b)) for p, a, b, d in rs] for ball, rs in model.items()}


def _jogs(tracks, K):
    """Issue 252: a track's line shorter than its shortest segment between two parallel lines (a jog of a few um: the
    strips put the track a little off its line before; J2 USB3_HOST1_D on L6, 0.0052 mm, its pair 0.0037 off pitch):
    the variant without it (_straighten), its two lines one. -> [("jog", ball, line index)]."""
    out = []
    for ball, lines in sorted(tracks.items()):
        for li in range(1, len(lines) - 1):
            if lines[li - 1]["d"] != lines[li + 1]["d"]:
                continue
            ln = sum(math.hypot(p.b[0] - p.a[0], p.b[1] - p.a[1]) for p in lines[li]["pieces"])
            if all(ln < K["shortest"](p) for p in lines[li]["pieces"]):
                out += [("jog", ball, li, "before"), ("jog", ball, li, "after"), ("jog", ball, li, "thin")]
    return out


def _meet(P, d, q, e):
    """Where the line through P along d meets the line through q along e (grid units), else None."""
    den = d[0] * e[1] - d[1] * e[0]
    if den == 0:
        return None
    t = ((q[0] - P[0]) * e[1] - (q[1] - P[1]) * e[0]) / float(den)
    return (int(round(P[0] + d[0] * t)), int(round(P[1] + d[1] * t)))


def _straighten(tracks, ball, li, Seg, onto, thin=None):
    """tracks[ball] without its line li (a short jog between two parallel lines), the two lines one: `onto` "before"
    moves line li + 1 onto line li - 1, "after" line li - 1 onto line li + 1 (new pieces; the vertex with the line
    beyond the moved one recomputed, that line's piece starting or ending there). The track's first and last points
    stay. thin (with "before"): the moved line's pieces at that width where they are wider (the jog was there to keep
    a clearance the narrow width keeps too). -> (ids of the replaced pieces, (the first replaced piece, the new pieces in
    order)) or None."""
    lines = tracks[ball]
    A, J, C = lines[li - 1], lines[li], lines[li + 1]
    d = A["d"]
    n = (-d[1], d[0])
    nn = float(n[0] * n[0] + n[1] * n[1])
    base = A["pieces"][0].a if onto == "before" else C["pieces"][0].a
    off = lambda p: ((p[0] - base[0]) * n[0] + (p[1] - base[1]) * n[1]) / nn
    proj = lambda p: (int(round(p[0] - n[0] * off(p))), int(round(p[1] - n[1] * off(p))))
    cp = lambda p, a, b: Seg(p.net, p.layer, a, b, p.w, p.role, p.ball)
    olds, lead, tail = [], [], []
    if onto == "before":
        newA = [cp(p, p.a, p.b) for p in A["pieces"]]
        newC = [cp(p, proj(p.a), proj(p.b)) for p in C["pieces"]]
        if thin is not None:
            for q in newC:
                q.w = min(q.w, thin)
        newA[-1] = cp(A["pieces"][-1], A["pieces"][-1].a, newC[0].a)
        if li + 2 >= len(lines):
            return None                                      # (the last point stays: a jog before it is left)
        D_ = lines[li + 2]
        X = _meet(newC[-1].a, d, D_["pieces"][0].b, D_["d"])
        if X is None:
            return None
        newC[-1] = cp(newC[-1], newC[-1].a, X)
        tail = [cp(D_["pieces"][0], X, D_["pieces"][0].b)]
        lines[li - 1:li + 3] = [{"d": d, "pieces": newA + newC}, {"d": D_["d"], "pieces": tail + list(D_["pieces"][1:])}]
        olds = list(A["pieces"]) + list(J["pieces"]) + list(C["pieces"]) + [D_["pieces"][0]]
    else:
        if li - 2 < 0:
            return None                                      # (the first point stays)
        Z = lines[li - 2]
        newC = [cp(p, p.a, p.b) for p in C["pieces"]]
        newA = [cp(p, proj(p.a), proj(p.b)) for p in A["pieces"]]
        X = _meet(newA[0].b, d, Z["pieces"][-1].a, Z["d"])
        if X is None:
            return None
        newA[0] = cp(A["pieces"][0], X, newA[0].b)
        newA[-1] = cp(A["pieces"][-1], newA[-1].a, newC[0].a)
        lead = [cp(Z["pieces"][-1], Z["pieces"][-1].a, X)]
        lines[li - 2:li + 2] = [{"d": Z["d"], "pieces": list(Z["pieces"][:-1]) + lead}, {"d": d, "pieces": newA + newC}]
        olds = [Z["pieces"][-1]] + list(A["pieces"]) + list(J["pieces"]) + list(C["pieces"])
    news = lead + newA + newC + tail
    if any(q.a == q.b for q in news) or any(_dir(q.a, q.b) != (d[0], d[1]) for q in newA + newC):
        return None
    return {id(p) for p in olds}, (olds[0], news)


def _variants(tracks):
    """Issue 228 round 4, the direction sequences tried when the LP has no solution (the topology unchanged): per
    track that starts with a 45 degree line, a straight piece out of its start first (each of the two straight
    directions beside that 45 degree one), the 45 degree line then free to move. -> [(ball, axis direction)]."""
    out = []
    for ball, lines in sorted(tracks.items()):
        d = lines[0]["d"]
        if d[0] and d[1] and len(lines) > 2:
            out += [(ball, (d[0], 0)), (ball, (0, d[1]))]
    return out


def repair(segs, env, K, Seg):
    """Repair the findings of `faults` layer by layer (module docstring). segs: every piece drawn (Seg, changed in
    place: moved pieces replaced, a straight piece of a variant inserted); env: {layer: {"vias", "pads"}}; K: the rule
    values (s, rvia, rhole, h2c, w, cell, pitch, shortest(seg), pairs {layer: {ball: (partner, centre pitch, gap)}},
    coupled, tol, bend_tol, move_max, window). -> [{"layer", "kind", "pos", "fixed", "balls", "variant"}]."""
    log = []
    for L in sorted({x.layer for x in segs}):
        KL = dict(K, pairs=(K.get("pairs") or {}).get(L, {}))
        lay = lambda: [x for x in segs if x.layer == L]
        todo = [f for f in faults(lay(), env.get(L, {"vias": [], "pads": []}), KL) if f[0] in ("short", "clearance", "hole", "pair_gap")]
        done_at = []
        for kind, pos, ids in todo:
            if any(abs(pos[0] - q[0]) <= K["window"] / 2 and abs(pos[1] - q[1]) <= K["window"] / 2 for q in done_at):
                continue
            rec = _fix(segs, L, pos, env.get(L, {"vias": [], "pads": []}), KL, Seg)
            rec.update(layer=L, kind=kind, pos=pos)
            log.append(rec)
            done_at.append(pos)
    return log


def _fix(segs, L, pos, env, K, Seg):
    W = K["window"]
    box = (pos[0] - W, pos[1] - W, pos[0] + W, pos[1] + W)
    big = (box[0] - K["pitch"], box[1] - K["pitch"], box[2] + K["pitch"], box[3] + K["pitch"])
    inb = lambda p, bx=box: bx[0] <= p[0] <= bx[2] and bx[1] <= p[1] <= bx[3]
    lay = [x for x in segs if x.layer == L]
    before = faults(lay, env, K, big)
    if not before:
        return {"fixed": True, "balls": [], "variant": None, "note": "fixed by an earlier repair"}
    balls = sorted({x.ball for x in lay if x.role == "lead" and (inb(x.a) or inb(x.b))})
    chains = {b: _chain(segs, b, L) for b in balls}
    ok_ = lambda ls: all(l["d"] != (0, 0) for l in ls) and all(
        p["d"][0] * q["d"][1] - p["d"][1] * q["d"][0] for p, q in zip(ls, ls[1:]))     # (a turn back: not modelled)
    chains = {b: c for b, c in chains.items() if c and ok_(_lines(c))}
    mine = {id(p) for c in chains.values() for p in c}
    others = [x for x in lay if id(x) not in mine and (inb(x.a, big) or inb(x.b, big))]
    ids_before = {i for f in before for i in f[2]}
    solvable = False
    t0_ = {b: _lines(c) for b, c in chains.items()}
    for variant in [None] + _variants(t0_) + _jogs(t0_, K):
        if variant is not None and solvable and variant[0] != "jog":
            continue                                         # the variants only where no LP had a solution (a jog's
                                                             # always: the jog itself is what no LP can mend)
        if os.environ.get("FANOUT_REPAIR_TRACE"):
            print("repair variant", variant, file=sys.stderr, flush=True)
        tracks = {b: _lines(c) for b, c in chains.items()}
        extra = None
        merged = None
        if variant and variant[0] == "jog":                  # issue 252: a short jog out, the two lines one
            merged = _straighten(tracks, variant[1], variant[2], Seg, "before" if variant[3] == "thin" else variant[3],
                                 K["w"] if variant[3] == "thin" else None)
            if merged is None:
                continue
        elif variant:
            b0, ax = variant
            p0 = tracks[b0][0]["pieces"][0]
            extra = Seg(p0.net, p0.layer, p0.a, p0.a, p0.w, p0.role, p0.ball)
            tracks[b0].insert(0, {"d": ax, "pieces": [extra]})
        var_of = {}
        for b, lines in tracks.items():
            for li in range(1, len(lines) - 1):
                if any(inb(p.a) or inb(p.b) for p in lines[li]["pieces"]):
                    var_of[(b, li)] = len(var_of)
        if not var_of:
            continue
        tries = [(2 * K["s"], "exact"), (2 * K["s"], "oct")]
        while tries:
            near, mode = tries.pop(0)
            got = _solve(tracks, var_of, others, env, K, near, mode)
            if os.environ.get("FANOUT_REPAIR_TRACE") and merged is not None:
                print("  jog LP", near, mode, "none" if got is None else "solution", file=sys.stderr, flush=True)
            if got is None:
                continue                                     # (more rows cannot help an LP without a solution)
            solvable = True
            if near == 2 * K["s"]:
                tries.insert(0, (20 * K["s"], mode))          # if this one fails the check: the rows a little farther too
            new, swap = [], {}
            for b, rs in got.items():
                for p, a, bb in rs:
                    q = Seg(p.net, p.layer, a, bb, p.w, p.role, p.ball)
                    swap[id(p)] = q
                    new.append(q)
            if any(q.a == q.b for q in new if q.role == "lead"):
                continue
            if merged is not None:                           # (the jog's track: its new pieces in place of the old)
                gone_, order_ = merged
                trial = []
                for x in lay:
                    if id(x) == id(order_[0]):
                        trial += [swap.get(id(q), q) for q in order_[1]]
                    elif id(x) not in gone_:
                        trial.append(swap.get(id(x), x))
                after = faults(trial, env, K, big)
                moved_ids = {id(q) for q in new}
                if os.environ.get("FANOUT_REPAIR_TRACE"):
                    print("  jog after", [(f[0], f[1]) for f in after], "before", [(f[0], f[1]) for f in before], file=sys.stderr, flush=True)
                if len(after) < len(before) and not any(set(f[2]) & moved_ids for f in after) and \
                        not ({i for f in after for i in f[2]} - ids_before):
                    out_ = []
                    for x in segs:
                        if id(x) == id(order_[0]):
                            out_ += [swap.get(id(q), q) for q in order_[1]]
                        elif id(x) not in gone_:
                            out_.append(swap.get(id(x), x))
                    segs[:] = out_
                    return {"fixed": not after, "balls": sorted(b for b, rs in got.items()
                                                                 if any((p.a, p.b) != (a, bb) for p, a, bb in rs)),
                            "variant": ["jog", variant[1], variant[3]]}
                continue
            trial = [swap.get(id(x), x) for x in lay] + ([swap[id(extra)]] if extra is not None else [])
            after = faults(trial, env, K, big)
            moved_ids = {id(q) for q in new}
            if len(after) < len(before) and not any(set(f[2]) & moved_ids for f in after) and \
                    not ({i for f in after for i in f[2]} - ids_before):
                for i, x in enumerate(segs):
                    if id(x) in swap:
                        segs[i] = swap[id(x)]
                if extra is not None:
                    first = next(i for i, x in enumerate(segs) if x is swap[id(tracks[variant[0]][1]["pieces"][0])])
                    segs.insert(first, swap[id(extra)])
                return {"fixed": not after, "balls": sorted(b for b, rs in got.items()
                                                             if any((p.a, p.b) != (a, bb) for p, a, bb in rs)),
                        "variant": list(variant) if variant else None}
    return {"fixed": False, "balls": balls, "variant": None}
