"""Differential pairs on a board: the checks and the metric table, one row per pair (spec #64 E; issues #36, #44, #81).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.routing.busroute.pair_check <board dir> [board]
                                 [--routes FILE] [--no-drc] [--json F] [--txt F]

board: a copy of the board (default: the board folder's own). It reads the board, never a generator's state. Exit 1
when a "失败" item fails, 2 when the data cannot be read (a pattern of [[pairs.group]] finds one net of a pair, a
TUNING pair key missing ...), 0 otherwise.

The data (no value is built in):
  board.toml [[pairs.group]]  which pairs (`bases`, nets <base>_P / <base>_N), the intra-pair working target `skew`
                              and electrical `limit`, the nominal gap of the parallel runs per layer `gap` {L: mm},
                              the uncoupled-length budget `uncoupled` (mm, optional: without it the column is only
                              reported, spec #64 E "量出之前只报告"); rules.len_rules reads the same table
  board.toml [length] start_refs   the part a line is traced from (the SoC side), else the net's first pad
  board.toml [power] ground   the ground net (nearest ground via, ground guard)
  routes file TUNING["pair"]  the pair geometry limits (spec #64 E: "参数在走线文件的 TUNING"): ear_max (the ear
                              height cap, mm), ear_legs (least edge-to-edge distance between ear legs, in track
                              widths: 3 = 3W), amp_max (pair-serpentine amplitude cap, mm), via_pitch [lo, hi] (the
                              two vias of a pair, centre to centre, mm), gnd_via (nearest ground via of a pair via,
                              mm: listed beyond it), guard (ground copper within this distance of a line's outer edge
                              counts as its guard, mm). --routes names the file; without it, the routes files of
                              [[route.group]] that hold TUNING["pair"] (all of them equal)
  the rule file (.kicad_dru)  which rule KiCad applies to each line (below)

One row per pair. 失败 (exit 1):
  skew        |L(P) - L(N)| over the pair's `skew` (lengths: core.netlength over the whole net, what DRC measures:
              pad-to-die, vias by the layers joined, folds in pads)
  vias        P and N with a different via count;   layers  a different layer order (traced from the start pad)
  uncoupled   the predicted uncoupled length over `uncoupled`;   uncoupled-drc  prediction and DRC differ > 0.001 mm
  gap         a parallel run whose gap differs from the layer's nominal by more than 0.0005 mm (KiCad's DRC epsilon),
              outside the allowances: an ear's segments, segments inside a rule area (the ball exit), segments that
              end in a via of the pair (the via fan); only each segment's nearest coupled partner is judged
  parallel    a P and an N segment on one layer meant to run side by side (projections overlap, under 0.01 rad apart,
              within twice the nominal centre distance) whose directions differ by more than 1e-5 rad (issue #44:
              KiCad couples up to about 1e-4)
  ear-inward / ear-longer / ear-height / ear-legs   an ear (a bump of one line, between two collinear straights of
              it, without a concentric partner arc) towards the partner; on the line that is the longer one without
              its ears; higher than ear_max; legs closer than ear_legs x W, edge to edge, in one ear or between two
              neighbouring ears
  meander-amp a pair serpentine (bumps whose arcs have concentric partner arcs) above amp_max
  via-pitch   a P via whose nearest N via is outside via_pitch
  rule        the rule file: the `skew` rule KiCad applies to P is not the one it applies to N (or none, or without
              within_diff_pairs: KiCad then skips the pair without a word, #44 E4); with a nominal gap: the
              diff_pair_gap rule of P's tracks is not N's (or none)
  path        a line that cannot be traced pad to pad (not a two-pad net: the fork of #84 is not judged yet)
只列出: the DRC lengths, the nearest ground via of each pair via (over gnd_via marked), the guard missing per side,
the length inside rule areas (the narrowed exit) and its widths, how far from the ball each line starts to run in
parallel, the ears' count, heights, line, span and how far they reach out of the rule area.

The uncoupled length is predicted by KiCad 10.0.8's own algorithm (pcbnew/drc/drc_test_provider_diff_pair_coupling
.cpp, read at tag 10.0.8 for issue 81; #44 measured the rest): uncoupled = max(track length of N, of P) - the coupled
length, track length = the drawn length of every segment and arc (no vias, no pad-to-die, no fold, each item truncated
to 1 nm; an arc about KiCad's own snapped centre, docs/tools.md K65); coupled = for every P segment and every N
segment on one layer that are parallel (their infinite lines do
not meet inside the 32-bit nm range: about 1e-4 rad for a pair 0.25 mm apart) and whose projections overlap, the
overlap measured on N; for every P arc and N arc that are concentric (centres closer than P's width, radii within
50 %), N's arc over the common angle. A coupled piece does not count when the line between the two pieces (at P's
start end; between the arc mid-points) touches other copper on the layer: anything but the two parents, a track, arc
or via that touches one of the four piece ends (for arcs: any track, arc or via of the two nets), a pad that a parent
leaves. No gap window: the probe rule carries diff_pair_uncoupled only, as len_rules writes the gap rule apart.
The DRC side: one kicad-cli DRC on a copy (rules.drc_probe) with probe rules only: `length` (max 0.0001) over the pair
nets, then one `length` probe per skew rule of the board's rule file (the last matching rule wins, as for skew: the
rule a line reports under is the skew rule KiCad applies to it), `track_width` (min 99) the same way for the
diff_pair_gap rules, and `diff_pair_uncoupled` (max 0.0001) over the pair nets.
"""
import argparse, json, math, os, re, sys

from Tools.KiCadDesignTools.routing.busroute.geom import pt_seg, seg_dist, in_poly

NM = 1e6
INT_MAX = 2147483647
GAP_TOL = 0.0005             # mm: KiCad's DRC epsilon (advanced config m_DRCEpsilon)
DRC_TOL = 0.001              # mm: prediction against DRC (spec #64 E)
PAR_TIGHT = 1e-5             # rad: P / N segments meant to be parallel (spec #64 E, #44 E1)
PAR_MEANT = 0.01             # rad: below this two facing segments are meant to be parallel
PAIR_LIMITS = ("ear_max", "ear_legs", "amp_max", "via_pitch", "gnd_via", "guard")
EPS = 1e-4                   # mm: limits compared with this margin (numbers of the 1 nm grid and of sampled arcs)
STEP = 0.002                 # mm: arc sampling for the ear / meander geometry
GUARD_STEP = 0.05            # mm: sampling of the guard


class PairDataError(ValueError):
    """The data cannot be read (a pattern finds one net of a pair, a limit missing)."""


# ----------------------------------------------------------------------------------------------- the data
def limits_from(routes_file):
    """TUNING["pair"] of one routes file (loaded as a plain module), checked; PairDataError otherwise."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pair_check_routes", routes_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tu = getattr(mod, "TUNING", None)
    if not isinstance(tu, dict) or "pair" not in tu:
        raise PairDataError("%s: no TUNING[\"pair\"] (%s)" % (routes_file, ", ".join(PAIR_LIMITS)))
    return check_limits(tu["pair"], routes_file)


def check_limits(d, where="TUNING pair"):
    if not isinstance(d, dict):
        raise PairDataError("%s: TUNING[\"pair\"] is a dict (%s)" % (where, ", ".join(PAIR_LIMITS)))
    bad = sorted(set(d) - set(PAIR_LIMITS))
    miss = sorted(set(PAIR_LIMITS) - set(d))
    if bad or miss:
        raise PairDataError("%s: TUNING[\"pair\"]%s%s" % (where, " unknown " + ", ".join(bad) if bad else "",
                                                         " missing " + ", ".join(miss) if miss else ""))
    vp = d["via_pitch"]
    if not (isinstance(vp, (list, tuple)) and len(vp) == 2 and vp[0] <= vp[1]):
        raise PairDataError("%s: TUNING[\"pair\"] via_pitch is [lo, hi] mm" % where)
    for k in PAIR_LIMITS:
        if k != "via_pitch" and not (isinstance(d[k], (int, float)) and d[k] > 0):
            raise PairDataError("%s: TUNING[\"pair\"] %s must be a number > 0" % (where, k))
    return dict(d, via_pitch=(float(vp[0]), float(vp[1])))


def board_limits(cfg):
    """TUNING["pair"] from the routes files of [[route.group]] that hold one (they must agree)."""
    found = {}
    for g in cfg.groups:
        try:
            found[g["file"]] = limits_from(cfg.path(g["file"]))
        except PairDataError:
            continue
    vals = {json.dumps(v, sort_keys=True) for v in found.values()}
    if not vals:
        raise PairDataError("no routes file of [[route.group]] holds TUNING[\"pair\"] (%s); or give --routes" % ", ".join(PAIR_LIMITS))
    if len(vals) > 1:
        raise PairDataError("the routes files disagree on TUNING[\"pair\"]: %s" % ", ".join(sorted(found)))
    return next(iter(found.values()))


def declared_pairs(cfg, board):
    """[(declaration, base, P net, N net)] of board.toml [[pairs.group]] found on the board (len_rules' reading)."""
    from Tools.KiCadDesignTools.rules import len_rules
    decls = cfg.get("pairs.group", [])
    try:
        len_rules.check_pairs(decls, board.layers)
        out = []
        for d in decls:
            for b in len_rules.find_pairs(d, board.nets):
                out.append((d, b, b + "_P", b + "_N"))
    except len_rules.DataError as e:
        raise PairDataError(str(e))
    return out


# ----------------------------------------------------------------------------------------------- elements
class El:
    """A track segment or arc of the board (local mm). kind "seg" | "arc"; arcs: centre c, radius r, angular start s
    and extent e (> 0, counter-clockwise in the board's x / y)."""
    __slots__ = ("kind", "net", "layer", "a", "m", "b", "w", "c", "r", "s", "e", "id", "kl")

    def length(self):
        """mm; an arc as KiCad measures it (core.netlength.kicad_arc_length)."""
        return math.dist(self.a, self.b) if self.kind == "seg" else self.kl

    def points(self, step=STEP):
        if self.kind == "seg":
            n = max(1, int(math.dist(self.a, self.b) / step))
            return [(self.a[0] + (self.b[0] - self.a[0]) * i / n, self.a[1] + (self.b[1] - self.a[1]) * i / n) for i in range(n + 1)]
        return arc_points(self.a, self.m, self.b, step)


def arc_circle(a, m, b):
    """(centre, radius, start angle, signed sweep) of the arc a -> m -> b."""
    ax, ay, bx, by, cx, cy = a[0], a[1], m[0], m[1], b[0], b[1]
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    t0, t1, t2 = (math.atan2(p[1] - uy, p[0] - ux) for p in (a, m, b))
    s02 = (t2 - t0) % (2 * math.pi)
    sweep = s02 if (t1 - t0) % (2 * math.pi) <= s02 else s02 - 2 * math.pi
    return (ux, uy), r, t0, sweep


def arc_points(a, m, b, step=STEP):
    c, r, t0, sw = arc_circle(a, m, b)
    n = max(2, int(abs(sw) * r / step))
    return [a] + [(c[0] + r * math.cos(t0 + sw * i / n), c[1] + r * math.sin(t0 + sw * i / n)) for i in range(1, n)] + [b]


def elements(board, net):
    """The net's segments and arcs as El (local mm). An arc's centre, radius and length are KiCad's (its centre on the
    board file's nm grid as CalcArcCenter snaps it, core.netlength.kicad_arc_centre)."""
    from Tools.KiCadDesignTools.core import netlength
    org = _nm(board.origin)
    absnm = lambda p: (_nm(p)[0] + org[0], _nm(p)[1] + org[1])
    out = []
    for i, (n, lay, a, b, w, is_arc) in enumerate(board.tracks):
        if n == net and not is_arc:
            e = El(); e.kind, e.net, e.layer, e.a, e.b, e.w, e.m = "seg", n, lay, a, b, w, None
            e.id = ("seg", lay, a, b); out.append(e)
    for (n, lay, s, m, en, w) in board.arc_items:
        if n == net:
            e = El(); e.kind, e.net, e.layer, e.a, e.m, e.b, e.w = "arc", n, lay, s, m, en, w
            S, M, Ee = absnm(s), absnm(m), absnm(en)
            kc = netlength.kicad_arc_centre(S, M, Ee)
            c = ((kc[0] - org[0]) / NM, (kc[1] - org[1]) / NM)
            r = math.dist(c, s)
            t0 = math.atan2(s[1] - c[1], s[0] - c[0])
            _, _, _, sw = arc_circle(s, m, en)
            sw = math.copysign(abs(netlength.kicad_arc_length(S, M, Ee)) / NM / r, sw)
            e.c, e.r, e.kl = c, r, netlength.kicad_arc_length(S, M, Ee) / NM
            e.s, e.e = (t0, sw) if sw > 0 else (t0 + sw, -sw)
            e.id = ("arc", lay, s, m, en); out.append(e)
    return out


def _nm(p):
    return (int(round(p[0] * NM)), int(round(p[1] * NM)))


# ----------------------------------------------------------------------------------------------- KiCad's coupling
def _parallel(sp, sn, origin):
    """KiCad's !SEG::Intersect(other, false, true): the infinite lines do not meet, or meet outside the 32-bit range
    (board coordinates in nm)."""
    A, B = _nm((sp.a[0] + origin[0], sp.a[1] + origin[1])), _nm((sp.b[0] + origin[0], sp.b[1] + origin[1]))
    C, D = _nm((sn.a[0] + origin[0], sn.a[1] + origin[1])), _nm((sn.b[0] + origin[0], sn.b[1] + origin[1]))
    e = (B[0] - A[0], B[1] - A[1])
    f = (D[0] - C[0], D[1] - C[1])
    ac = (C[0] - A[0], C[1] - A[1])
    d = f[0] * e[1] - f[1] * e[0]
    if d == 0:
        return True
    q = e[0] * ac[1] - e[1] * ac[0]
    x, y = C[0] + q * f[0] / d, C[1] + q * f[1] / d
    return abs(x) > INT_MAX or abs(y) > INT_MAX


def _project(p, a, b):
    """The point of the infinite line a-b nearest to p."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / (vx * vx + vy * vy)
    return (a[0] + t * vx, a[1] + t * vy)


def _common_projection(sp, sn):
    """commonParallelProjection: (P clip a, P clip b, N clip a, N clip b) or None."""
    A, B = sp.a, sp.b
    dp = (B[0] - A[0], B[1] - A[1])
    L2 = dp[0] ** 2 + dp[1] ** 2
    T = lambda q: (q[0] - A[0]) * dp[0] + (q[1] - A[1]) * dp[1]
    ta, tb = 0.0, L2
    pa, pb = sorted((T(sn.a), T(sn.b)))
    if tb <= pa + 1e-12 or ta >= pb - 1e-12:
        return None
    tv = sorted((ta, tb, pa, pb))
    P0 = (A[0] + dp[0] * tv[1] / L2, A[1] + dp[1] * tv[1] / L2)
    P1 = (A[0] + dp[0] * tv[2] / L2, A[1] + dp[1] * tv[2] / L2)
    return P0, P1, _project(P0, sn.a, sn.b), _project(P1, sn.a, sn.b)


def _nearest(P0, P1, N0, N1):
    """SEG::NearestPoints of the two clipped pieces: (point on P, point on N, distance); the first of the four
    end-to-segment candidates wins a tie (for a parallel pair: P's start end)."""
    best = None
    for p, q in ((P0, pt_seg(P0, N0, N1)[1]), (P1, pt_seg(P1, N0, N1)[1]), (pt_seg(N0, P0, P1)[1], N0), (pt_seg(N1, P0, P1)[1], N1)):
        d = math.dist(p, q)
        if best is None or d < best[2] - 1e-9:
            best = (p, q, d)
    return best


def _arc_hit(p, el, tol):
    """p within tol of the arc's centre line."""
    d = abs(math.dist(p, el.c) - el.r)
    if d > tol:
        return False
    t = (math.atan2(p[1] - el.c[1], p[0] - el.c[0]) - el.s) % (2 * math.pi)
    return t <= el.e + 1e-9 or min(math.dist(p, el.a), math.dist(p, el.b)) <= tol


def _arc_dist(a, b, el):
    pts = el.points(0.005)
    return min(seg_dist(a, b, p, q)[0] for p, q in zip(pts, pts[1:]))


class Copper:
    """The copper of a board on its layers, for "is there copper between two coupled pieces" (DRC_RTREE)."""

    def __init__(self, board):
        self.board = board
        self.tracks = []                     # El of every net
        nets = {t[0] for t in board.tracks} | {a[0] for a in board.arc_items}
        for n in nets:
            self.tracks += elements(board, n)
        self.vias = [(n, p, d / 2) for n, p, d, _ in board.vias]
        self.pads = board.all_pads()
        fills = {}
        for f in getattr(board, "fills", []):
            fills.setdefault((f["net"], f["name"], f["layer"]), []).append(f["pts"])
        self.fills = fills

    def blocked(self, a, b, layer, skip_el, skip_vias, skip_pads):
        """True when segment a-b touches copper on `layer` other than what the skip tests leave out."""
        x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        for e in self.tracks:
            if e.layer != layer or skip_el(e):
                continue
            ex = [e.a, e.b] + ([e.c] if e.kind == "arc" else [])
            R = (e.r if e.kind == "arc" else 0) + e.w
            if min(p[0] for p in ex) - R > x1 or max(p[0] for p in ex) + R < x0 or min(p[1] for p in ex) - R > y1 or max(p[1] for p in ex) + R < y0:
                continue
            d = seg_dist(a, b, e.a, e.b)[0] if e.kind == "seg" else _arc_dist(a, b, e)
            if d < e.w / 2 - 1e-7:
                return True
        for v in self.vias:
            if skip_vias(v):
                continue
            if pt_seg(v[1], a, b)[0] < v[2] - 1e-7:
                return True
        for p in self.pads:
            if p.layers is not None and layer not in p.layers:
                continue
            if p.pos[0] - p.r > x1 + 1 or p.pos[0] + p.r < x0 - 1 or p.pos[1] - p.r > y1 + 1 or p.pos[1] + p.r < y0 - 1:
                continue
            if skip_pads(p):
                continue
            if pad_hit_seg(p, a, b):
                return True
        for (net, name, lay), rings in self.fills.items():
            if lay != layer:
                continue
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                if sum(in_poly(q, r) for r in rings) % 2:
                    return True
        return False


def pad_hit(p, q):
    """Point q inside pad p (PAD::HitTest with accuracy 0)."""
    if p.shape == "circle":
        return math.dist(q, p.pos) <= p.r + 1e-9
    return in_poly(q, p.poly)


def pad_hit_seg(p, a, b):
    if p.shape == "circle":
        return pt_seg(p.pos, a, b)[0] < p.r - 1e-7
    if in_poly(a, p.poly) or in_poly(b, p.poly):
        return True
    poly = p.poly
    return any(seg_dist(a, b, poly[i], poly[(i + 1) % len(poly)])[0] < 1e-9 for i in range(len(poly)))


def _exits(p, el):
    return pad_hit(p, el.a) != pad_hit(p, el.b)


def coupled_pieces(board, copper, PE, NE):
    """KiCad's coupled pieces of a pair (module text): [{"p", "n" (El), "len" (mm, on N), "gap" (mm), "pc" (P clip
    a, b), "nc" (N clip a, b), "arc": bool}] for the pieces nothing lies between."""
    out = []
    ps = [e for e in PE if e.kind == "seg"]
    ns = [e for e in NE if e.kind == "seg"]
    for sp in ps:
        for sn in ns:
            if sp.layer != sn.layer:
                continue
            if math.dist(sp.a, sp.b) * NM <= 1.5 or math.dist(sn.a, sn.b) * NM <= 1.5:
                continue
            if not _parallel(sp, sn, board.origin):
                continue
            cp = _common_projection(sp, sn)
            if cp is None:
                continue
            P0, P1, N0, N1 = cp
            pp, nn, dist = _nearest(P0, P1, N0, N1)
            ends = (P0, P1, N0, N1)

            def skip_el(e, sp=sp, sn=sn, ends=ends):
                if e.id == sp.id or e.id == sn.id:
                    return True
                tol = e.w / 2
                if e.kind == "seg":
                    return any(pt_seg(q, e.a, e.b)[0] <= tol + 1e-9 for q in ends)
                return any(_arc_hit(q, e, tol) for q in ends)
            skip_v = lambda v, ends=ends: any(math.dist(q, v[1]) <= v[2] + 1e-9 for q in ends)
            skip_p = lambda p, sp=sp, sn=sn: _exits(p, sp) or _exits(p, sn)
            if copper.blocked(nn, pp, sp.layer, skip_el, skip_v, skip_p):
                continue
            out.append({"p": sp, "n": sn, "len": round(math.dist(N0, N1) * NM) / NM, "gap": dist - (sp.w + sn.w) / 2,
                        "pc": (P0, P1), "nc": (N0, N1), "arc": False})
    pa = [e for e in PE if e.kind == "arc"]
    na = [e for e in NE if e.kind == "arc"]
    nets = {e.net for e in PE + NE}
    for sp in pa:
        for sn in na:
            if sp.layer != sn.layer or math.dist(sp.c, sn.c) >= sp.w:
                continue
            if abs(sp.r - sn.r) / max(sp.r, sn.r) > 0.5:
                continue
            rel = (sn.s - sp.s) % (2 * math.pi)
            if rel > math.pi:
                rel -= 2 * math.pi                  # N starts a little before P
            lo, hi = max(0.0, rel), min(sp.e, rel + sn.e)
            if hi - lo <= math.radians(0.001):
                continue
            mid = sp.s + (lo + hi) / 2
            mp = (sp.c[0] + sp.r * math.cos(mid), sp.c[1] + sp.r * math.sin(mid))
            mn = (sn.c[0] + sn.r * math.cos(mid), sn.c[1] + sn.r * math.sin(mid))
            skip_el = lambda e: e.net in nets
            skip_v = lambda v: v[0] in nets
            skip_p = lambda p, sp=sp, sn=sn: _exits(p, sp) or _exits(p, sn)
            if copper.blocked(mn, mp, sp.layer, skip_el, skip_v, skip_p):
                continue
            out.append({"p": sp, "n": sn, "len": sn.r * (hi - lo), "gap": abs(sp.r - sn.r) - (sp.w + sn.w) / 2,
                        "pc": None, "nc": None, "arc": True, "ang": (sp.s + lo, sp.s + hi)})
    return out


def uncoupled(PE, NE, coupled):
    """max(track length of P, of N) - the coupled length (mm), the track lengths as KiCad sums them (each item's
    length truncated to 1 nm)."""
    tl = lambda E: sum(int(e.length() * NM) for e in E) / NM
    tp, tn = tl(PE), tl(NE)
    c = sum(x["len"] for x in coupled)
    return max(tp, tn) - c, tp, tn, c


# ----------------------------------------------------------------------------------------------- shapes of a line
def oriented(trace_path):
    """The traced path as runs of elements between vias: [[{"el": El-like dict, "a", "b" (oriented), "len"}]]."""
    runs, cur = [], []
    for it in trace_path:
        if it[0] == "via":
            if cur:
                runs.append(cur)
            cur = []
            continue
        d = it[1]
        a, b = (d["b"], d["a"]) if it[2] else (d["a"], d["b"])
        if it[0] == "seg":
            pts = [a, b]
        else:
            pts = arc_points(d["a"], d["m"], d["b"])
            if it[2]:
                pts = pts[::-1]
        cur.append({"kind": it[0], "a": a, "b": b, "w": d["w"], "layer": d["layer"], "pts": pts, "len": it[3],
                    "raw": d})
    if cur:
        runs.append(cur)
    return runs


def _unit(a, b):
    L = math.dist(a, b)
    return ((b[0] - a[0]) / L, (b[1] - a[1]) / L) if L else (0.0, 0.0)


def _collinear(s, t):
    if s["layer"] != t["layer"]:
        return False
    u, v = _unit(s["a"], s["b"]), _unit(t["a"], t["b"])
    if abs(u[0] * v[1] - u[1] * v[0]) > 1e-6 or u[0] * v[0] + u[1] * v[1] <= 0:
        return False
    return abs((t["a"][0] - s["a"][0]) * u[1] - (t["a"][1] - s["a"][1]) * u[0]) < 1e-5


def bumps(run):
    """Bumps of a run: stretches between two collinear straights of the line that leave the line to one side, split
    where they touch it again. [{"els": [...], "base": (a, u), "h", "side", "u0", "u1", "length", "gain", "legs",
    "w", "cand"}]."""
    out = []
    segs = [i for i, e in enumerate(run) if e["kind"] == "seg"]
    # the straights of the run grouped by the line they lie on; a stretch is measured from the line of its two ends
    # and may not hold a straight of a line the run follows longer (that is the valley between two ears' tops)
    carrier, total = {}, []
    for i in segs:
        k = next((c for c, j in enumerate(total) if _collinear(run[total[c][0]], run[i])), None)
        if k is None:
            total.append([i]); k = len(total) - 1
        else:
            total[k].append(i)
        carrier[i] = k
    along = {k: sum(run[i]["len"] for i in v) for k, v in enumerate(total)}
    for k, j in enumerate(segs):
        i = next((i for i in reversed(segs[:k]) if _collinear(run[i], run[j])), None)
        if i is None or j - i < 2:
            continue
        mid = run[i + 1:j]
        if not any(e["kind"] == "arc" for e in mid):
            continue
        if any(carrier[x] != carrier[i] and along[carrier[x]] > along[carrier[i]] for x in range(i + 1, j) if x in carrier):
            continue
        a, u = run[i]["a"], _unit(run[i]["a"], run[i]["b"])
        sd = lambda p: (p[0] - a[0]) * u[1] - (p[1] - a[1]) * u[0]       # signed distance (right of the direction)
        pts = [p for e in mid for p in e["pts"]]
        ds = [sd(p) for p in pts]
        if max(ds) > 1e-6 and min(ds) < -1e-6:
            continue                                                     # crosses its own line: not a bump
        # split where an element ends back on the line
        groups, cur = [], []
        for e in mid:
            cur.append(e)
            if abs(sd(e["b"])) < 1e-6 and e is not mid[-1]:
                groups.append(cur); cur = []
        groups.append(cur)
        for g in groups:
            gp = [p for e in g for p in e["pts"]]
            gd = [sd(p) for p in gp]
            h = max(abs(x) for x in gd)
            if h < 1e-4:
                continue
            side = 1 if max(gd) > -min(gd) else -1
            st = lambda p: (p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]
            u0, u1 = st(g[0]["a"]), st(g[-1]["b"])
            L = sum(e["len"] for e in g)
            # legs: where the line crosses half height, going out and coming back
            half, up, down = h / 2, None, None
            for (p, dp), (q, dq) in zip(zip(gp, gd), zip(gp[1:], gd[1:])):
                if (abs(dp) - half) * (abs(dq) - half) <= 0 and abs(dq) != abs(dp):
                    t = (half - abs(dp)) / (abs(dq) - abs(dp))
                    x = st(p) + t * (st(q) - st(p))
                    if up is None:
                        up = x
                    down = x
            out.append({"els": g, "a": a, "u": u, "h": h, "side": side, "u0": u0, "u1": u1, "length": L,
                        "gain": L - abs(u1 - u0), "legs": (up, down), "w": max(e["w"] for e in g), "cand": (i, j),
                        "layer": run[i]["layer"]})
    return out


def _side_of(p, a, u):
    return 1 if (p[0] - a[0]) * u[1] - (p[1] - a[1]) * u[0] > 0 else -1


def nearest_on(els, p, layer):
    best = None
    for e in els:
        if e.layer != layer:
            continue
        if e.kind == "seg":
            d, q = pt_seg(p, e.a, e.b)
        else:
            pts = e.points(0.01)
            d, q = min((pt_seg(p, x, y) for x, y in zip(pts, pts[1:])), key=lambda z: z[0])
        if best is None or d < best[0]:
            best = (d, q)
    return best


def in_areas(p, areas):
    return any(R[0] <= p[0] <= R[2] and R[1] <= p[1] <= R[3] for R in areas.values())


# ----------------------------------------------------------------------------------------------- the DRC side
def board_rules(dru_text):
    """[(name, condition or None, body)] of the rule file in order (comments dropped)."""
    from Tools.KiCadDesignTools.rules import drc_probe
    out = []
    for m in re.finditer(r'\(rule\s+"([^"]+)"(.*?)(?=\n\(rule\s|\Z)', drc_probe.strip_comments(dru_text), re.S):
        c = re.search(r'\(condition\s+"([^"]*)"\)', m.group(2))
        out.append((m.group(1), c.group(1) if c else None, m.group(2)))
    return out


def probe_text(nets, rules):
    """The probe rule file (module text); -> (text, {probe name: board rule name})."""
    cond = " || ".join("A.NetName == '%s'" % n for n in nets)
    names = {}
    out = ["(version 1)"]

    def rule(name, c, constraint):
        out.append('(rule "%s"\n%s  (constraint %s))' % (name, '  (condition "%s")\n' % c if c else "", constraint))
    rule("pc_len_all", cond, "length (max 0.0001mm)")
    for i, (n, c, body) in enumerate(r for r in rules if re.search(r"\(constraint\s+skew\b", r[2])):
        names["pc_sk_%d" % i] = n
        rule("pc_sk_%d" % i, c, "length (max 0.0001mm)")
    rule("pc_gap_all", cond, "track_width (min 99mm)")
    for i, (n, c, body) in enumerate(r for r in rules if re.search(r"\(constraint\s+diff_pair_gap\b", r[2])):
        names["pc_gp_%d" % i] = n
        rule("pc_gp_%d" % i, c, "track_width (min 99mm)")
    rule("pc_unc", cond, "diff_pair_uncoupled (max 0.0001mm)")
    return "\n".join(out) + "\n", names


def drc_side(board_path, pairs):
    """One probe DRC (module text): {"length": {net: mm}, "skew_rule": {net: board rule or None}, "gap_rules": {net:
    set}, "uncoupled": {base: mm}, "within": {board rule: bool}}."""
    from Tools.KiCadDesignTools.rules import drc_probe
    dru = os.path.splitext(board_path)[0] + ".kicad_dru"
    rules = board_rules(open(dru, encoding="utf-8").read()) if os.path.isfile(dru) else []
    nets = [n for _, _, P, N in pairs for n in (P, N)]
    text, names = probe_text(nets, rules)
    rep = drc_probe.run_drc(board_path, text)
    res = {"length": {}, "skew_rule": {}, "gap_rules": {}, "uncoupled": {}, "within": {},
           "rules": [r[0] for r in rules]}
    for n, c, body in rules:
        res["within"][n] = bool(re.search(r"\(constraint\s+skew\b[^()]*(?:\([^()]*\)[^()]*)*\(within_diff_pairs\)", body))
    mine = set(nets)
    for v in rep["violations"]:
        r = drc_probe.rule_of(v)
        if not r or not v["items"]:
            continue
        net = drc_probe.net_of(v["items"][0])
        if v["type"] == "length_out_of_range" and net in mine and (r == "pc_len_all" or r.startswith("pc_sk_")):
            res["length"][net] = drc_probe.numbers(v)[-1]
            res["skew_rule"][net] = names.get(r)
        elif v["type"] == "track_width" and (r == "pc_gap_all" or r.startswith("pc_gp_")):
            for it in v["items"]:
                n2 = drc_probe.net_of(it)
                if n2 in mine:
                    res["gap_rules"].setdefault(n2, set()).add(names.get(r))
        elif v["type"] == "diff_pair_uncoupled_length_too_long" and r == "pc_unc":
            base = re.sub(r"_[PN]$", "", net or "")
            res["uncoupled"][base] = drc_probe.numbers(v)[-1]
    for _, base, P, N in pairs:
        res["uncoupled"].setdefault(base, 0.0)              # no report: at most 0.0001 mm
    return res


# ----------------------------------------------------------------------------------------------- one pair
def check_pair(cfg, board, copper, decl, base, P, N, lim, start_refs, ground, areas, drc=None):
    """The row of one pair (module text): a dict with "fail" [(kind, text)] and "list" [text]."""
    from Tools.KiCadDesignTools.planning import measure
    row = {"base": base, "group": decl["name"], "P": P, "N": N, "fail": [], "list": []}
    fail = lambda k, t: row["fail"].append((k, t))
    PE, NE = elements(board, P), elements(board, N)
    E = {P: PE, N: NE}
    layers = cfg.signal_layers()
    # ---- lengths and skew
    L = {n: board.net_length(n)["length"] for n in (P, N)}
    row["len"] = {n: round(L[n], 4) for n in (P, N)}
    row["skew"] = round(L[P] - L[N], 4)
    row["skew_target"], row["skew_limit"] = decl["skew"], decl.get("limit")
    if abs(L[P] - L[N]) > decl["skew"] + 1e-9:
        fail("skew", "对内差 %.4f mm 超工作目标 %g" % (L[P] - L[N], decl["skew"]))
    # ---- path: vias and layer order
    tr = {}
    for n in (P, N):
        pads = board.net_pads(n)
        if len(pads) != 2:
            fail("path", "%s 有 %d 个焊盘：只判两焊盘的网络（分叉的对见 #84）" % (n, len(pads)))
            return row
        tr[n] = measure.trace(board, n, start_refs, layers, board.via_height)
        if not tr[n]["ok"]:
            fail("path", "%s 从 %s 追不到另一端（剩 %d 段）" % (n, tr[n]["start"].name, tr[n]["unused"]))
    if row["fail"] and row["fail"][-1][0] == "path":
        return row
    order = {}
    for n in (P, N):
        seq = []
        for it in tr[n]["path"]:
            lay = it[1]["layer"] if it[0] != "via" else None
            if lay and (not seq or seq[-1] != lay):
                seq.append(lay)
        order[n] = seq
    row["vias"] = {n: tr[n]["vias"] for n in (P, N)}
    row["layers"] = {n: order[n] for n in (P, N)}
    if tr[P]["vias"] != tr[N]["vias"]:
        fail("vias", "过孔数 P %d / N %d 不同" % (tr[P]["vias"], tr[N]["vias"]))
    if order[P] != order[N]:
        fail("layers", "层序 P %s / N %s 不同" % ("-".join(order[P]), "-".join(order[N])))
    # ---- coupling, uncoupled length
    cp = coupled_pieces(board, copper, PE, NE)
    unc, tp, tn, cl = uncoupled(PE, NE, cp)
    row["uncoupled"] = {"predicted": round(unc, 4), "track_P": round(tp, 4), "track_N": round(tn, 4), "coupled": round(cl, 4),
                        "budget": decl.get("uncoupled")}
    if decl.get("uncoupled") is not None and unc > decl["uncoupled"] + 1e-9:
        fail("uncoupled", "非耦合长度 %.4f 超预算 %g" % (unc, decl["uncoupled"]))
    # ---- shapes of each line: ears and pair serpentines
    runs = {n: oriented(tr[n]["path"]) for n in (P, N)}
    shapes = {n: [b for r in runs[n] for b in bumps(r)] for n in (P, N)}
    ears, serps = {P: [], N: []}, {P: [], N: []}
    for n, o in ((P, N), (N, P)):
        oarcs = [e for e in E[o] if e.kind == "arc"]
        for b in shapes[n]:
            conc = False
            for e in b["els"]:
                if e["kind"] == "arc":
                    c, r, _, _ = arc_circle(e["raw"]["a"], e["raw"]["m"], e["raw"]["b"])
                    if any(x.layer == e["layer"] and math.dist(x.c, c) < e["w"] for x in oarcs):
                        conc = True
            (serps if conc else ears)[n].append(b)
    ear_keys = {(e["layer"], tuple(e["raw"]["a"]), tuple(e["raw"]["b"])) for n in (P, N) for b in ears[n] for e in b["els"]}
    gains = {n: sum(b["gain"] for b in ears[n]) for n in (P, N)}
    natural = {n: L[n] - gains[n] for n in (P, N)}
    row["ears"] = {}
    for n, o in ((P, N), (N, P)):
        if not ears[n]:
            continue
        es = ears[n]
        hs = [round(b["h"], 3) for b in es]
        first, last = es[0], es[-1]
        a0 = (first["a"][0] + first["u"][0] * first["u0"], first["a"][1] + first["u"][1] * first["u0"])
        a1 = (last["a"][0] + last["u"][0] * last["u1"], last["a"][1] + last["u"][1] * last["u1"])
        span = math.dist(a0, a1)
        k = max(1, int(span / 0.01))
        out_len = sum(span / k for i in range(k) if not in_areas((a0[0] + (a1[0] - a0[0]) * (i + 0.5) / k, a0[1] + (a1[1] - a0[1]) * (i + 0.5) / k), areas))
        row["ears"][n] = {"count": len(es), "heights": hs, "span": round(span, 3), "outside": round(out_len, 3),
                          "gain": round(gains[n], 4)}
        for b in es:
            mid = (b["a"][0] + b["u"][0] * (b["u0"] + b["u1"]) / 2, b["a"][1] + b["u"][1] * (b["u0"] + b["u1"]) / 2)
            near = nearest_on(E[o], mid, b["layer"])
            if near and _side_of(near[1], b["a"], b["u"]) == b["side"]:
                fail("ear-inward", "%s 的耳朵（%.3f, %.3f）朝向 %s（向内）" % (n, mid[0], mid[1], o))
            if b["h"] > lim["ear_max"] + EPS:
                fail("ear-height", "%s 的耳朵（%.3f, %.3f）高 %.3f 超上限 %g" % (n, mid[0], mid[1], b["h"], lim["ear_max"]))
            up, down = b["legs"]
            if up is not None and down - up - b["w"] < lim["ear_legs"] * b["w"] - EPS:
                fail("ear-legs", "%s 的耳朵（%.3f, %.3f）两腿边到边 %.3f < %g W" % (n, mid[0], mid[1], down - up - b["w"], lim["ear_legs"]))
        for b, c in zip(es, es[1:]):
            same = b["layer"] == c["layer"] and abs((c["a"][0] - b["a"][0]) * b["u"][1] - (c["a"][1] - b["a"][1]) * b["u"][0]) < 1e-5
            if same and None not in b["legs"] + c["legs"]:
                shift = (c["a"][0] - b["a"][0]) * b["u"][0] + (c["a"][1] - b["a"][1]) * b["u"][1]   # c's stations in b's frame
                gap = shift + c["legs"][0] - b["legs"][1] - b["w"]
                if gap < lim["ear_legs"] * b["w"] - EPS:
                    fail("ear-legs", "%s 相邻两个耳朵的腿边到边 %.3f < %g W" % (n, gap, lim["ear_legs"]))
        if natural[n] > natural[o] + EPS:
            fail("ear-longer", "耳朵在 %s 上，它去掉耳朵后比 %s 长 %.4f（应在短的那根）" % (n, o, natural[n] - natural[o]))
    # pair serpentines: blocks of touching bumps (one candidate stretch), P's and N's heights averaged
    row["serpentines"] = []
    bN = _blocks(serps[N])
    for k, bP in enumerate(_blocks(serps[P])):
        hP = max(b["h"] for b in bP)
        amp = (hP + max(b["h"] for b in bN[k])) / 2 if k < len(bN) else hP
        row["serpentines"].append({"bends": len(bP), "amp": round(amp, 3)})
        if amp > lim["amp_max"] + EPS:
            fail("meander-amp", "整对蛇形摆幅 %.3f 超上限 %g" % (amp, lim["amp_max"]))
    # ---- gap of the parallel runs (each segment's nearest coupled partner), allowances
    vias = {n: [v for v in board.vias if v[0] == n] for n in (P, N)}
    in_via = lambda e: any(math.dist(q, v[1]) <= v[2] / 2 + 1e-9 for q in (e.a, e.b) for n in (P, N) for v in vias[n])
    nearest = {}
    for x in cp:
        for side in ("p", "n"):
            k = id(x[side])
            if k not in nearest or x["gap"] < nearest[k]["gap"]:
                nearest[k] = x
    judged = {id(x): x for x in nearest.values()}.values()
    gaps, allowed = {}, 0
    for x in judged:
        lay = x["p"].layer
        nominal = (decl.get("gap") or {}).get(lay)
        key = lambda e: (e.layer, tuple(e.a), tuple(e.b))
        why = None
        if key(x["p"]) in ear_keys or key(x["n"]) in ear_keys:
            why = "ear"
        elif any(in_areas(((e.a[0] + e.b[0]) / 2, (e.a[1] + e.b[1]) / 2), areas) for e in (x["p"], x["n"])):
            why = "area"
        elif in_via(x["p"]) or in_via(x["n"]):
            why = "via"
        if why:
            allowed += 1
            continue
        gaps.setdefault(lay, []).append(x["gap"])
        if nominal is None:
            fail("gap", "%s 上的并行段没有标称间隙（[[pairs.group]] %s gap 没写这一层）" % (lay, decl["name"]))
        elif abs(x["gap"] - nominal) > GAP_TOL:
            q = x["pc"][0] if x["pc"] else x["p"].a
            fail("gap", "%s 并行段间隙 %.4f 偏离标称 %g（%.3f, %.3f）" % (lay, x["gap"], nominal, q[0], q[1]))
    row["gap"] = {L_: [round(min(v), 4), round(max(v), 4)] for L_, v in sorted(gaps.items())}
    row["gap_allowed"] = allowed
    # ---- P / N parallel where they are meant to be
    nominal_cc = max((decl.get("gap") or {}).values(), default=0.2) + 0.2
    for sp in [e for e in PE if e.kind == "seg"]:
        for sn in [e for e in NE if e.kind == "seg" and e.layer == sp.layer]:
            up, un = _unit(sp.a, sp.b), _unit(sn.a, sn.b)
            ang = abs(math.asin(max(-1.0, min(1.0, up[0] * un[1] - up[1] * un[0]))))
            if not (PAR_TIGHT < ang < PAR_MEANT) or math.dist(sp.a, sp.b) < 0.01 or math.dist(sn.a, sn.b) < 0.01:
                continue
            if _common_projection(sp, sn) is None or seg_dist(sp.a, sp.b, sn.a, sn.b)[0] > 2 * nominal_cc:
                continue
            fail("parallel", "%s 段 (%.3f, %.3f)-(%.3f, %.3f) 和 N 的方向差 %.1e rad" % (sp.layer, sp.a[0], sp.a[1], sp.b[0], sp.b[1], ang))
    # ---- vias of the pair
    row["via_pitch"], row["gnd_via"] = [], []
    gv = [v for v in board.vias if v[0] == ground]
    for v in vias[P]:
        if vias[N]:
            d = min(math.dist(v[1], w[1]) for w in vias[N])
            row["via_pitch"].append(round(d, 4))
            lo, hi = lim["via_pitch"]
            if d < lo - EPS or d > hi + EPS:
                fail("via-pitch", "过孔对 (%.3f, %.3f) 中心距 %.3f 不在 %g–%g" % (v[1][0], v[1][1], d, lo, hi))
    for n in (P, N):
        for v in vias[n]:
            d = min((math.dist(v[1], g[1]) for g in gv), default=None)
            row["gnd_via"].append(None if d is None else round(d, 4))
            if d is None or d > lim["gnd_via"] + EPS:
                row["list"].append("%s 过孔 (%.3f, %.3f) 最近的地过孔 %s（上限 %g）" % (n, v[1][0], v[1][1], "没有" if d is None else "%.3f" % d, lim["gnd_via"]))
    # ---- listed: inside rule areas, start of parallel running, guard
    row["area"], row["start"], row["guard"] = {}, {}, {}
    clipped = {}
    for x in nearest.values():
        if x["arc"]:
            continue
        clipped.setdefault(x["p"].id, []).append(x["pc"])
        clipped.setdefault(x["n"].id, []).append(x["nc"])
    for n, o in ((P, N), (N, P)):
        inside, ws = 0.0, set()
        for e in E[n]:
            pts = e.points(0.01)
            for p, q in zip(pts, pts[1:]):
                if in_areas(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2), areas):
                    inside += math.dist(p, q); ws.add(round(e.w, 4))
        row["area"][n] = {"length": round(inside, 3), "widths": sorted(ws)}
        acc, start = 0.0, None
        for r in runs[n]:
            for e in r:
                key = ("seg", e["layer"], tuple(e["raw"]["a"]), tuple(e["raw"]["b"]))
                hits = clipped.get(key) if e["kind"] == "seg" else None
                if hits:
                    start = acc + min(math.dist(e["a"], h[0]) if math.dist(e["a"], h[0]) < math.dist(e["a"], h[1]) else math.dist(e["a"], h[1]) for h in hits)
                    break
                acc += e["len"]
            if start is not None:
                break
        row["start"][n] = None if start is None else round(start, 3)
        row["guard"][n] = round(guard_missing(board, copper, E[n], E[o], ground, lim["guard"], areas), 2)
    # ---- the DRC side
    if drc is not None:
        row["drc_len"] = {n: drc["length"].get(n) for n in (P, N)}
        d = drc["uncoupled"].get(base)
        row["uncoupled"]["drc"] = d
        if d is None or abs(d - unc) > DRC_TOL:
            fail("uncoupled-drc", "非耦合长度预测 %.4f，DRC %s" % (unc, "没有数" if d is None else "%.4f" % d))
        sk = {n: drc["skew_rule"].get(n) for n in (P, N)}
        row["rules"] = {"skew": sk}
        if sk[P] is None or sk[N] is None or sk[P] != sk[N]:
            fail("rule", "对内偏差规则只命中一根或没有：P %s / N %s（KiCad 会静默跳过这一对）" % (sk[P] or "无", sk[N] or "无"))
        elif not drc["within"].get(sk[P]):
            fail("rule", "命中这一对的 skew 规则 %s 没有 within_diff_pairs" % sk[P])
        if decl.get("gap"):
            gr = {n: drc["gap_rules"].get(n, set()) for n in (P, N)}
            row["rules"]["gap"] = {n: sorted(x or "无" for x in gr[n]) for n in (P, N)}
            if None in gr[P] | gr[N] or gr[P] != gr[N] or not gr[P]:
                fail("rule", "间隙规则不是同一条命中两根：P %s / N %s" % (row["rules"]["gap"][P], row["rules"]["gap"][N]))
    return row


def _blocks(bs):
    out = []
    for b in bs:
        if out and out[-1][-1]["cand"] == b["cand"]:
            out[-1].append(b)
        else:
            out.append([b])
    return out


def guard_missing(board, copper, own, other, ground, guard, areas):
    """Length of the line outside rule areas whose outer side (away from the partner) has no ground copper within
    `guard` of its edge: ground tracks, vias, pads and saved fills of the ground zones on the layer."""
    g_tracks = [e for e in copper.tracks if e.net == ground]
    g_vias = [v for v in copper.vias if v[0] == ground]
    g_pads = [p for p in copper.pads if p.net == ground]
    g_fills = {k: r for k, r in copper.fills.items() if k[0] == ground}
    missing = 0.0
    for e in own:
        pts = e.points(GUARD_STEP)
        for p, q in zip(pts, pts[1:]):
            m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
            if in_areas(m, areas):
                continue
            near = nearest_on(other, m, e.layer)
            if near is None:
                continue
            u = _unit(p, q)
            nrm = (u[1], -u[0])
            if (near[1][0] - m[0]) * nrm[0] + (near[1][1] - m[1]) * nrm[1] > 0:
                nrm = (-nrm[0], -nrm[1])
            hit = False
            for k in range(1, 11):
                t = e.w / 2 + guard * k / 10
                s = (m[0] + nrm[0] * t, m[1] + nrm[1] * t)
                if any(t2.layer == e.layer and (pt_seg(s, t2.a, t2.b)[0] if t2.kind == "seg" else abs(math.dist(s, t2.c) - t2.r)) <= t2.w / 2 for t2 in g_tracks) \
                        or any(math.dist(s, v[1]) <= v[2] for v in g_vias) \
                        or any((p2.layers is None or e.layer in p2.layers) and pad_hit(p2, s) for p2 in g_pads) \
                        or any(lay == e.layer and sum(in_poly(s, r) for r in rings) % 2 for (net, name, lay), rings in g_fills.items()):
                    hit = True
                    break
            if not hit:
                missing += math.dist(p, q)
    return missing


# ----------------------------------------------------------------------------------------------- the table
def run(cfg, board_path, limits=None, drc=True):
    """{"pairs": [rows], "fail": n} of every declared pair on the board; PairDataError when the data cannot be read."""
    from Tools.KiCadDesignTools.routing.busroute.board import Board
    board = Board(board_path, cfg.origin, fills=True)
    pairs = declared_pairs(cfg, board)
    if not pairs:
        return {"pairs": [], "fail": 0}
    lim = limits if limits is not None else board_limits(cfg)
    ground = cfg.need("power.ground")
    start_refs = list(cfg.get("length.start_refs", []))
    areas = {n: a["rect"] for n, a in board.areas.items()}
    copper = Copper(board)
    dr = drc_side(board_path, pairs) if drc else None
    rows = [check_pair(cfg, board, copper, d, b, P, N, lim, start_refs, ground, areas, dr) for d, b, P, N in pairs]
    return {"pairs": rows, "fail": sum(len(r["fail"]) for r in rows), "limits": dict(lim, via_pitch=list(lim["via_pitch"])),
            "drc": drc}


def table(res):
    """The section's lines (Chinese, PROC-4: 失败 and 只列出 apart)."""
    A = []
    if not res["pairs"]:
        return ["[差分对] 板上没有 [[pairs.group]] 声明的差分对"]
    A.append("[差分对] 每对一行（长度按 core.netlength，含 pad-to-die 和过孔，和 DRC 同口径；非耦合按 KiCad 的算法预测%s）" % (
        "，再和 DRC 对" if res.get("drc") else "，没跑 DRC"))
    A.append("       %-8s %-4s %9s %9s %8s %5s %-10s %22s %-16s %-26s %s" % (
        "对", "组", "P 长", "N 长", "对内差", "过孔", "层序", "非耦合 预测 / DRC / 预算", "并行段间隙", "耳朵（根，个 × 高）", "整对蛇形"))
    for r in res["pairs"]:
        if "len" not in r or "vias" not in r:
            A.append("       %-8s %s" % (r["base"], "；".join(t for _, t in r["fail"])))
            continue
        u = r["uncoupled"]
        ear = "；".join("%s %d × %s" % (n[-1], e["count"], "/".join("%.3f" % h for h in sorted(set(e["heights"])))) for n, e in r["ears"].items()) or "无"
        A.append("       %-8s %-4s %9.4f %9.4f %+8.4f %2d/%-2d %-10s %22s %-16s %-26s %s" % (
            r["base"], r["group"], r["len"][r["P"]], r["len"][r["N"]], r["skew"], r["vias"][r["P"]], r["vias"][r["N"]],
            "-".join(r["layers"][r["P"]]) + ("" if r["layers"][r["P"]] == r["layers"][r["N"]] else "≠"),
            "%.4f / %s / %s" % (u["predicted"], "—" if u.get("drc") is None else "%.4f" % u["drc"], "未定" if u["budget"] is None else "%g" % u["budget"]),
            " ".join("%s %.4f–%.4f" % (L_, g[0], g[1]) for L_, g in r["gap"].items()) or "—",
            ear, " ".join("%d 弯 × %.3f" % (s["bends"], s["amp"]) for s in r["serpentines"]) or "无"))
    A.append("       失败：")
    nf = 0
    for r in res["pairs"]:
        for k, t in r["fail"]:
            A.append("         ! %-8s %-13s %s" % (r["base"], k, t)); nf += 1
    if not nf:
        A.append("         无")
    A.append("       只列出：")
    for r in res["pairs"]:
        if "len" not in r or "vias" not in r:
            continue
        P, N = r["P"], r["N"]
        bits = []
        if r.get("drc_len"):
            bits.append("DRC 长 %s / %s" % tuple("—" if r["drc_len"][n] is None else "%.4f" % r["drc_len"][n] for n in (P, N)))
        bits.append("规则区内 P %.3f / N %.3f mm（线宽 %s）" % (r["area"][P]["length"], r["area"][N]["length"],
                                                        "/".join("%g" % w for w in sorted(set(r["area"][P]["widths"]) | set(r["area"][N]["widths"]))) or "—"))
        bits.append("离球 %s / %s mm 开始并行" % tuple("—" if r["start"][n] is None else "%.3f" % r["start"][n] for n in (P, N)))
        for n, e in r["ears"].items():
            bits.append("耳朵在 %s：占 %.3f mm，伸出规则区 %.3f" % (n, e["span"], e["outside"]))
        if r["via_pitch"]:
            bits.append("过孔对中心距 %s" % " ".join("%.3f" % d for d in r["via_pitch"]))
        if r["gnd_via"]:
            bits.append("最近地过孔 %s" % " ".join("—" if d is None else "%.3f" % d for d in r["gnd_via"]))
        bits.append("包地缺失 P %.2f / N %.2f mm" % (r["guard"][P], r["guard"][N]))
        bits.append("放行的并行段 %d" % r["gap_allowed"])
        A.append("         %-8s %s" % (r["base"], "；".join(bits)))
        for t in r["list"]:
            A.append("         %-8s %s" % ("", t))
    A.append("       差分对结论：%s" % ("通过" if not res["fail"] else "不通过（%d 项）" % res["fail"]))
    return A


def to_json(res):
    def clean(r):
        r = dict(r)
        r["fail"] = [{"kind": k, "text": t} for k, t in r["fail"]]
        return r
    return {"pairs": [clean(r) for r in res["pairs"]], "fail": res["fail"], "limits": res.get("limits")}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board_dir")
    ap.add_argument("board", nargs="?")
    ap.add_argument("--routes")
    ap.add_argument("--no-drc", action="store_true")
    ap.add_argument("--json")
    ap.add_argument("--txt")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from Tools.KiCadDesignTools.core import config
    cfg = config.load(a.board_dir)
    try:
        lim = limits_from(cfg.path(a.routes)) if a.routes else None
        res = run(cfg, a.board or cfg.pcb, lim, drc=not a.no_drc)
    except PairDataError as e:
        print("FAIL: %s" % e)
        return 2
    lines = table(res)
    print("\n".join(lines))
    if a.json:
        json.dump(to_json(res), open(a.json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.txt:
        open(a.txt, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return 1 if res["fail"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
