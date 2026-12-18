"""Regression benchmark for the small supplies of the BGA fan-out (issue 188's entries; since issue 259 laid by the lanes,
issue 211): data.py ([[bga.<ref>.track]] balls, width as the class width, thin, settle, exit_from, exit_width, join =
"ball" | "via", beside), product.py (fan_assign.json balls' "small" / "join_kind", "small_first", its own check),
geometry.py (the thin start, the class width `settle` past the last tight place, the exit widening within exit_from of
the field's edge, two small supplies `beside` apart, "practice.small_first").

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_small.check

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy, one at a time; nothing is written into the repository.

Synthetic arrays (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15, hole to copper
0.2; signal L1 (the balls) and L4), each case by hand, every small supply leaving east (a [[group]] with sides E):
   row      VS at A1 and VT at B1 (width 0.2, beside 0.1), ground elsewhere: the two run east side by side across the
            empty site row between rows A and B (the ground vias pinned to the outer site rows), 0.3 centre to centre
            (0.2 + 0.1) on their straight run, at 0.2 from the via (no thin start) to their ends (beside each other to
            the end there is no room for exit_width).
   thin     VS at B1 of three rows, its via pinned NE, the ground vias of B2 and C2 pinned so that both ways from its via
            pass between two vias (room for one narrow track): VS leaves thin (the widest `thin` width that fits there,
            0.09), turns to 0.2 within a pitch and a half, then 0.45: widths thin -> 0.2 -> 0.45, each wider than the last.
   exit     VS alone at A1 (the row case's pins): 0.2 -> 0.45, the widening starting within exit_from pitches of the
            field's edge: within 3 with the default, within 1 with exit_from = 1 (not further in than with 3).
   join     VS at A1 and B1, join = "ball": one via at a corner of both, both dog-bones on it, one track; B1 counts out.
   balls    an entry with balls = ["A1"] width 0.3 before one with nets = ["VS"] width 0.2: A1 runs 0.3, B1 0.2.
   low_net  (D) a signal ball SP1 of [bga.U1.low] (it has a net): kind "low" in the assignment (its own level),
            drawn by the geometry step as a lead.
   widen    (fifth round) geometry.widen_small alone on segments laid by hand: a segment with another net's via
            beside it 0.15 by the via (0.2 does not fit there), 0.2 beyond it; two tracks of two nets 0.285 apart: the one
            taken first 0.2, the other 0.18 beside it, and the other way round in the other order, the gap kept.
   empty    (issue 206) a row of empty ball positions beside a 0.4 required supply (since issue 259 a lane; before, the
            must level) whose way passes a supply's vias on one side and the ground's wanted sites on the other: with
            empty_sites the ground puts its vias on the empty positions and the supply runs 0.4 beside them;
            empty_sites = false the same product as no key.
   refused  thin without width, join = "x", wide = "unit" (gone), a ball named twice: exit 2.
(Issue 259 deleted the cases of the small level of issue 188 that no other way has: low (the level holding a
low-priority ball back), after (small_first = "after_count"), guided, must, tight ([cost] small_tight), plain (no
small_first) and lane ([cost] lane_site in the must level).)

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn

TWO = """
A %s GND GND GND GND GND GND
B %s GND GND GND GND GND GND
"""
THREE = """
A GND GND GND GND GND GND
B %s GND GND GND GND GND
C GND GND GND GND GND GND
"""


def pin(ball, site=None, layer=None):
    return '[[pin]]\nbga = "U1"\nballs = ["%s"]\n%s%s' % (ball, 'site = "%s"\n' % site if site else "", 'layer = "%s"\n' % layer if layer else "")


def fan(entries, first=True, layers='["L1", "L4"]', more="", group=("VS",)):
    """entries: [(selector line, keys)]. (first: kept for the callers; since issue 259 an entry with width is a small
    supply laid by the lanes, [solve] small_first is gone.)"""
    text = "[solve]\ntime = 60\n[bga.U1]\nlayers = %s\n" % layers
    for sel, keys in entries:
        text += '[[bga.U1.track]]\n%s\nlayers = ["L4"]\n%s' % (sel, keys)
    text += '[[group]]\nname = "s"\nbga = "U1"\nnets = [%s]\nsides = ["E"]\n' % ", ".join('"%s"' % n for n in group)
    return text + more


KEYS = "width = 0.2\nexit_width = 0.45\n"
# the ground vias of rows A and B on the outer site rows: the site row between A and B stays empty
ROWPINS = "".join(pin("A%d" % k, "NE") + pin("B%d" % k, "SE") for k in range(2, 8))


def run(root, name, rows, text, bad):
    d = syn.folder(root, name, rows, text, {})
    code, prod, problems = assign.run(d, quiet=True)
    if problems:
        bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
    gc, gp, _ = geometry.run(d, quiet=True)
    G = gp["bga"]["U1"]
    if gc != 0 or G["problems"]:
        bad.append("%s: geometry exit %d %s" % (name, gc, [p["text"] for p in G["problems"]][:3]))
    return prod["bga"]["U1"], G, code


def lead(G, ball):
    t = [t for t in G["tracks"] if t["role"] == "lead" and t["ball"] == ball]
    return t[0] if t else None


def runs(ws):
    out = []
    for x in ws:
        if not out or out[-1] != x:
            out.append(x)
    return out


def fmt(ws):
    return " -> ".join("%g" % x for x in runs(ws)) if ws else "-"


def side_by_side(ta, tb, want, tol=0.002):
    """The length (mm) over which a straight east-west piece of ta runs parallel to one of tb at `want` centre to centre."""
    got = 0.0
    for (a1, b1) in zip(ta["pts"], ta["pts"][1:]):
        if abs(a1[1] - b1[1]) > 1e-6:
            continue
        for (a2, b2) in zip(tb["pts"], tb["pts"][1:]):
            if abs(a2[1] - b2[1]) > 1e-6 or abs(abs(a1[1] - a2[1]) - want) > tol:
                continue
            lo, hi = max(min(a1[0], b1[0]), min(a2[0], b2[0])), min(max(a1[0], b1[0]), max(a2[0], b2[0]))
            got += max(0.0, hi - lo)
    return got


def synthetic(root, bad):
    got = {}
    pf = lambda G: (G.get("practice") or {}).get("small_first") or {}
    # row: two small supplies side by side across the empty site row
    D, G, _ = run(root, "row", TWO % ("VS", "VT"), fan([('nets = ["VS", "VT"]', KEYS + "beside = 0.1\n")], group=("VS", "VT"), more=ROWPINS), bad)
    ta, tb = lead(G, "A1"), lead(G, "B1")
    par = side_by_side(ta, tb, 0.3) if ta and tb else 0.0
    S = pf(G).get("balls", {})
    # (side by side to their ends there is no room for exit_width beside the other: they stay 0.2)
    if not ta or not tb or par < 1.0 or runs(ta["w"]) != [0.2] or runs(tb["w"]) != [0.2] \
            or pf(G).get("all", {}).get("at_class") != 2 or D["small_first"]["fixed"] != 2:
        bad.append("row: widths %s / %s, side by side at 0.3 %.2f mm, at class %s, fixed %s" % (
            ta and ta["w"], tb and tb["w"], par, pf(G).get("all", {}).get("at_class"), D.get("small_first", {}).get("fixed")))
    got["row"] = "%s / %s, beside 0.1 over %.2f mm" % (fmt(ta and ta["w"]), fmt(tb and tb["w"]), par)
    # exit: one small supply alone, exit_from 3, then 1
    D, G, _ = run(root, "exit3", TWO % ("VS", "GND"), fan([('nets = ["VS"]', KEYS)], more=ROWPINS), bad)
    t3 = lead(G, "A1")
    exit3 = (pf(G).get("balls", {}).get("A1") or {}).get("exit", {}).get("inside")
    # thin: both ways from the via between two vias
    D, G, _ = run(root, "thin", THREE % "VS", fan([('nets = ["VS"]', KEYS)], more=pin("B1", "NE") + pin("A2", "NE") + pin("B2", "NE") +
                                                  pin("C2", "NE") + pin("C3", "SW")), bad)
    t = lead(G, "B1")
    r_ = runs(t["w"]) if t else []
    b = pf(G).get("balls", {}).get("B1") or {}
    if len(r_) != 3 or not (r_[0] < r_[1] < r_[2]) or r_[1] != 0.2 or r_[2] != 0.45 or not b.get("thin", {}).get("mm") or b["thin"]["mm"] > 1.5:
        bad.append("thin: widths %s, thin start %s" % (t and t["w"], b.get("thin")))
    got["thin"] = "%s (thin %s mm)" % (fmt(t and t["w"]), b.get("thin", {}).get("mm"))
    # exit: exit_from = 1 starts the widening within a pitch of the edge
    D, G, _ = run(root, "exit1", TWO % ("VS", "GND"), fan([('nets = ["VS"]', KEYS + "exit_from = 1\n")], more=ROWPINS), bad)
    t1 = lead(G, "A1")
    e1 = (pf(G).get("balls", {}).get("A1") or {}).get("exit", {}).get("inside")
    if e1 is None or e1 > 1.0 + 1e-6 or exit3 is None or exit3 > 3.0 + 1e-6 or exit3 < e1 - 1e-6 or not t3 or runs(t3["w"]) != [0.2, 0.45] \
            or not t1 or runs(t1["w"]) != [0.2, 0.45]:
        bad.append("exit: widening %s pitches inside with exit_from 1, %s with 3; widths %s / %s" % (e1, exit3, t1 and t1["w"], t3 and t3["w"]))
    got["exit"] = "0.2 -> 0.45 from %s / %s pitches inside (exit_from 3 / 1)" % (exit3, e1)
    # join on one via
    D, G, _ = run(root, "join", TWO % ("VS", "VS"), fan([('nets = ["VS"]', KEYS + 'join = "ball"\n')]), bad)
    j = D["small_first"]["joined"]
    via = [v for v in G["vias"] if v["net"] == "VS"]
    bones = [t for t in G["tracks"] if t["role"] == "bone" and t["net"] == "VS"]
    if j != [["A1", "B1", "ball"]] or len(via) != 1 or len(bones) != 2 or D["left"] or G["left"]:
        bad.append("join: joined %s, VS vias %d, bones %d, left %s / %s" % (j, len(via), len(bones), D["left"], G["left"]))
    got["join"] = "%s <- %s on one via" % tuple(j[0][:2]) if j else "-"
    # balls before nets
    D, G, _ = run(root, "balls", TWO % ("VS", "VS"), fan([('balls = ["A1"]', "width = 0.3\nexit_width = 0.45\n"), ('nets = ["VS"]', KEYS)]), bad)
    ca, cb = D["balls"]["A1"].get("small", {}).get("width"), D["balls"]["B1"].get("small", {}).get("width")
    wa = runs((lead(G, "A1") or {}).get("w", []))
    if (ca, cb) != (0.3, 0.2) or 0.3 not in wa:
        bad.append("balls: classes %s / %s, A1 widths %s" % (ca, cb, wa))
    got["balls"] = "A1 %s, B1 %s" % (ca, cb)
    # low_net (D): a signal ball of [bga.U1.low] (with a net): planned as a low-priority ball, drawn as a signal
    textd = fan([('nets = ["VS"]', KEYS)], group=("VS",)) + '[[group]]\nname = "sp"\nbga = "U1"\nnets = ["SP*"]\nsides = ["E"]\n[bga.U1.low]\nnets = ["SP*"]\n'
    D, G, _ = run(root, "low_net", "\nA VS SP1 GND GND GND GND GND\nB GND GND GND GND GND GND GND\n", textd.replace(
        "[bga.U1]\n", "[bga.U1]\nunconnected = \"low\"\n"), bad)
    sp = D["balls"]["A2"]
    ls = lead(G, "A2")
    if sp["kind"] != "low" or D["solve"]["low"]["out"] != 1 or not ls or "A2" in G["left"]:
        bad.append("low_net: kind %s, low-priority balls %s, drawn %s, left %s" % (sp["kind"], D["solve"].get("low"), bool(ls), G["left"]))
    got["low_net"] = "SP1 planned as a low-priority ball (%s), drawn on %s" % (sp["kind"], ls and ls["layer"])
    # refused
    n_ref = 0
    for name, text_ in (("thin_alone", fan([('nets = ["VS"]', "thin = [0.13]\n")])),
                        ("badjoin", fan([('nets = ["VS"]', KEYS + 'join = "x"\n')])),
                        ("unit", fan([('nets = ["VS"]', KEYS + 'wide = "unit"\n')])),
                        ("twice", fan([('balls = ["A1"]', KEYS), ('balls = ["A1"]', KEYS)]))):
        d = syn.folder(root, name, TWO % ("VS", "GND"), text_, {})
        try:
            data.load(d)
            bad.append("%s: not refused" % name)
        except data.FanError:
            n_ref += 1
    got["refused"] = n_ref
    got["widen"] = widen(bad)
    got["empty"] = empty(root, bad)
    return got


def widen(bad):
    """Fifth round: geometry.widen_small on segments laid by hand (mm -> grid), clearance 0.09, via 0.30 / hole 0.15,
    hole to copper 0.2, steps 0.13 / 0.15 / 0.18 / 0.2, pieces at least 0.3 mm."""
    g = geometry.gi
    steps = sorted(g(t) for t in (0.13, 0.15, 0.18, 0.2))
    K = dict(s=g(0.09), rvia=g(0.15), rhole=g(0.075), h2c=g(0.2), min_len=g(0.3), cell=g(1.3), gap=lambda p, q: g(0.09))
    seg = lambda net, y, ball, x0=0.0, x1=3.0: geometry.Seg(net, "L4", (g(x0), g(y)), (g(x1), g(y)), g(0.09), "lead", ball)
    ws = lambda segs, ball: [(geometry.mm(x.w), round(geometry.mm(x.b[0] - x.a[0]), 3)) for x in segs if x.ball == ball]
    # one segment, a via of another net 0.36 off its centre line at 0.2 along it (its hole the nearer rule: 0.275 from
    # the centre line plus half the width): 0.2 and 0.18 do not fit beside it, 0.15 does; the piece by the via 0.15
    # (the short pieces beside it take that width), the rest 0.2
    out, rec = geometry.widen_small([("A1", steps)], [seg("VS", 0.0, "A1")], [((g(0.2), g(0.36)), "GND")], [], "L1", K)
    a = ws(out, "A1")
    if [w for w, _ in a] != [0.15, 0.2] or not (0.3 <= a[0][1] <= 0.4) or abs(sum(l for _, l in a) - 3.0) > 1e-6:
        bad.append("widen (via): pieces %s" % a)
    # two tracks of two nets 0.285 apart: the one taken first gets 0.2, the other 0.18 beside it (0.2 would need 0.29);
    # in the other order the other way round
    both = []
    for order in (("A1", "B1"), ("B1", "A1")):
        out, rec = geometry.widen_small([(n, steps) for n in order], [seg("VS", 0.0, "A1"), seg("VT", 0.285, "B1")], [], [], "L1", K)
        wa, wb = ws(out, "A1"), ws(out, "B1")
        gap = geometry._seg_seg(out[0].a, out[0].b, out[-1].a, out[-1].b) - out[0].w / 2.0 - out[-1].w / 2.0
        both.append((wa[0][0], wb[0][0]))
        if len(wa) != 1 or len(wb) != 1 or gap < g(0.09):
            bad.append("widen (neighbour, %s first): %s / %s, gap %.4f" % (order[0], wa, wb, geometry.mm(gap)))
    if both != [(0.2, 0.18), (0.18, 0.2)]:
        bad.append("widen (neighbour): widths %s (A1 first, B1 first)" % both)
    return "by a via %s; neighbours %g / %g, %g / %g" % (" -> ".join("%g x %.2f" % x for x in a), both[0][0], both[0][1], both[1][0], both[1][1])


def empty(root, bad):
    """Issue 206: rows A (VB, a supply pinned to its south-west corners: the site row between A and B full), B (VA, a
    must supply 0.4 wide at B1, then ground), C without balls, D ground. VA's way east along row B passes between the
    site row A / B (VB's vias) and the one B / C, which row B's ground wants. Without empty_sites row B's ground takes the
    B / C sites (outward = false) and VA stays thin most of the way; with it the ground beside row C puts its vias on the empty positions, VA runs
    0.4 along row B with the B / C sites free (off VB's vias towards row C), every ball out, the geometry clean.
    empty_sites = false gives the same product as no key (times aside)."""
    rows = "\nA VB VB VB VB VB VB VB VB\nB VA GND GND GND GND GND GND GND\nC . . . . . . . .\nD GND GND GND GND GND GND GND GND\n"
    pins = "".join(pin("A%d" % k, "SW") for k in range(1, 9))
    # (issue 226: row C is a corridor, whose line sites are on by default; this case is issue 206's empty_sites alone)
    base = ('[solve]\ntime = 60\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\ncorridor_sites = false\n%s'
            '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.4\nexit_width = 0.45\nmust = true\n'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n' + pins)
    got, prods = {}, {}
    for name, key in (("empty_none", ""), ("empty_0", "empty_sites = false\n"), ("empty_1", "empty_sites = true\n")):
        d = syn.folder(root, name, rows, base % key, {})
        code, prod, problems = assign.run(d, quiet=True)
        if problems:
            bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
        prods[name] = re.sub(r'"seconds": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
        U = prod["bga"]["U1"]
        ev = sorted(n for n, r in U["balls"].items() if (r.get("via") or {}).get("empty"))
        short = (U["balls"]["B1"].get("small") or {}).get("thin")       # steps thin before 0.4 (None: thin to the edge)
        gp = None
        if name == "empty_1":
            gc, G_, _ = geometry.run(d, quiet=True)
            gp = G_["bga"]["U1"]
        got[name] = (ev, short, U["left"], gp)
    if prods["empty_none"] != prods["empty_0"]:
        bad.append("empty: empty_sites = false differs from no key")
    ev0, short0, _, _ = got["empty_0"]
    ev1, short1, left1, G = got["empty_1"]
    lead_ = lead(G, "B1") if G else None
    if ev0 or (short0 is not None and short0 <= 1) or short1 is None or short1 > 1 or len(ev1) < 2 or left1 or not G or G["problems"]             or not lead_ or 0.4 not in lead_["w"]:
        bad.append("empty: vias on empty positions %s / %s, VA thin steps %s / %s, left %s, geometry %s, VA widths %s" % (
            ev0, ev1, short0, short1, left1, G and [p_["text"] for p_ in G["problems"]][:3], lead_ and lead_["w"]))
    return "VA thin %s steps without, %s with empty_sites (%s), %d vias on empty positions (%s)" % (
        "all" if short0 is None else short0, short1, fmt(lead_ and lead_["w"]), len(ev1), " ".join(ev1))


def main(argv):
    bad = []
    root = tempfile.mkdtemp(prefix="fanout_small_")
    try:
        got = synthetic(root, bad)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_small: %d problems" % len(bad))
        for b in bad:
            print("  " + b)
        return 1
    print("OK fanout_small: row %s; thin %s; exit %s; join %s; balls %s; low_net %s; refused %d; widen %s; empty_sites %s" % (
        got["row"], got["thin"], got["exit"], got["join"], got["balls"], got["low_net"], got["refused"], got["widen"], got["empty"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
