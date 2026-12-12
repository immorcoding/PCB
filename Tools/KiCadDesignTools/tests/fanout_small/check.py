"""Regression benchmark for the small supplies' level of the BGA fan-out (issue 188): data.py ([solve] small_first;
[[bga.<ref>.track]] balls, width as the class width, thin, settle, exit_from, exit_width, join = "ball" | "via", beside),
model.py (the small level after the count: its flows, its nodes alone, the class width only through strips with room,
fixed for the later solves; the low-priority balls it holds back), product.py (fan_assign.json balls' "small" / "join_kind",
"small_first", its own check), geometry.py (the thin start, the class width `settle` past the last tight place, the exit
widening within exit_from of the field's edge, two small supplies `beside` apart, "practice.small_first").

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
   low      VS at A1, VT at B1, a ball without a net at A2 (unconnected = "low"), only L4 to leave on: without
            small_first all leave (the low-priority ball 1 / 1); with it VS and VT take the two rows of lattice points, the low-priority ball
            is held back, listed with VS as what holds it.
   after    (second round, A) three rows, VS at A1, VT at B1, a low-priority ball at A2, small_first = "after_count": the count
            with the low-priority ball is 3; the small level keeps it (VS, VT on two rows of lattice points, A2 the third),
            the low-priority ball 1 / 1, both small supplies at class width.
   must     (fourth round) VS must = true at A1, VT best effort at B1, small_first = "must": VS alone in its level and
            fixed at 0.2, VT not fixed, both out (the count with VS fixed still 2), VT as wide as the geometry step gets it
            (fifth round: widen_small takes it to 0.2 where clear).
   tight    (fourth round) VS best effort whose straight way crosses a strip between two vias (column 3 pinned): with
            [cost] small_tight = 200 it goes one step round (strips between two vias on its way 1 -> 0).
   low_net  (D) a signal ball SP1 of [bga.U1.low] (it has a net): kind "low" in the assignment (its own level),
            drawn by the geometry step as a lead.
   plain    the row case without small_first: no "small_first" in the products.
   widen    (fifth round) geometry.widen_small alone on segments laid by hand: a segment with another net's via
            beside it 0.15 by the via (0.2 does not fit there), 0.2 beyond it; two tracks of two nets 0.285 apart: the one
            taken first 0.2, the other 0.18 beside it, and the other way round in the other order, the gap kept.
   lane     (issue 202) two must supplies 0.4 wide on L3 and L4 beside rows of signals: without [cost] lane_site both run
            straight between the sites the signals want, with lane_site = 1 both a little longer along a row of no-net
            balls (nobody's sites), on top of each other; lane_site = 0 the same product as no key.
   empty    (issue 206) a row of empty ball positions beside a 0.4 must supply whose way passes a supply's vias on one
            side and the ground's wanted sites on the other: with empty_sites the ground puts its vias on the empty
            positions and the supply runs 0.4 beside them; empty_sites = false the same product as no key.
   refused  thin without small_first, join = "x", wide = "unit" with small_first, a ball named twice: exit 2.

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
    """entries: [(selector line, keys)]."""
    text = "[solve]\ntime = 60\n%s[bga.U1]\nlayers = %s\n" % ("small_first = true\n" if first else "", layers)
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
    # low: the low-priority ball held back by the small supply's row
    rows1 = "\nA VS - GND GND GND GND\nB VT GND GND GND GND GND\n"
    text = lambda first: fan([('nets = ["VS", "VT"]', KEYS if first else "width = 0.2\n")], first=first, layers='["L4"]', group=("VS", "VT")).replace(
        "[bga.U1]\n", "[bga.U1]\nunconnected = \"low\"\nsides = [\"E\"]\n")     # the low-priority ball east too
    D0, _, _ = run(root, "low0", rows1, text(False), bad)
    D1, _, _ = run(root, "low1", rows1, text(True), bad)
    g0, g1 = D0["solve"]["low"]["out"], D1["solve"]["low"]["out"]
    hold = (D1.get("small_first") or {}).get("low") or {}
    if g0 != 1 or g1 != 0 or hold.get("freed") != ["A2"] or "A1" not in hold.get("by", {}).get("A2", []):
        bad.append("low: low-priority balls %s without, %s with small_first; held %s" % (g0, g1, hold))
    got["low"] = "low-priority ball %d -> %d, A2 held by %s" % (g0, g1, "、".join(hold.get("by", {}).get("A2", [])) or "-")
    # after_count (A): three rows, the small level must keep the low-priority ball's count: VS and VT take two rows, A2 the third
    rows3 = "\nA VS - GND GND GND GND\nB VT GND GND GND GND GND\nC GND GND GND GND GND GND\n"
    text3 = fan([('nets = ["VS", "VT"]', KEYS)], layers='["L4"]', group=("VS", "VT")).replace(
        "small_first = true\n", "small_first = \"after_count\"\n").replace("[bga.U1]\n", "[bga.U1]\nunconnected = \"low\"\nsides = [\"E\"]\n")
    D, G, _ = run(root, "after", rows3, text3, bad)
    lv = (D.get("small_first") or {}).get("level") or {}
    tot = lv.get("total") or {}
    ga = D["solve"]["low"]["out"]
    at_cls = (pf(G).get("all") or {}).get("at_class")
    if ga != 1 or tot.get("count") != 3 or lv.get("low") != 1 or at_cls != 2 or D["solve"]["high"]["out"] != 2:
        bad.append("after_count: low-priority balls %s, count with them %s, the small level's low-priority balls %s, at class width %s" % (
            ga, tot, lv.get("low"), at_cls))
    got["after"] = "count 3 (2 high + 1 low-priority ball) kept, low-priority ball %d / 1, %s small supplies at class width" % (ga, at_cls)
    # guided (third round): the same three rows, the low-priority ball kept off the sites the class width wants free
    D, G, _ = run(root, "guided", rows3, text3.replace("small_first = \"after_count\"", "small_first = \"guided\""), bad)
    lv = (D.get("small_first") or {}).get("level") or {}
    gd = lv.get("guided") or {}
    gg = D["solve"]["low"]["out"]
    at_g = (pf(G).get("all") or {}).get("at_class")
    if gg != 1 or (gd.get("count") or {}).get("N") != 3 or not gd.get("F") or (gd.get("in_F") or {}).get("after") != 0 or at_g != 2:
        bad.append("guided: low-priority balls %s, steps %s, at class width %s" % (gg, gd, at_g))
    got["guided"] = "N 3, F %s sites, vias in F %s -> %s, low-priority ball %d / 1, %s at class width" % (
        gd.get("F"), (gd.get("in_F") or {}).get("before"), (gd.get("in_F") or {}).get("after"), gg, at_g)
    # must (fourth round): VS must = true alone in its level and fixed, VT best effort widened by the geometry step
    textm = fan([('nets = ["VS"]', KEYS + "must = true\n"), ('nets = ["VT"]', KEYS)], group=("VS", "VT"), more=ROWPINS).replace(
        "small_first = true\n", "small_first = \"must\"\n")
    D, G, _ = run(root, "must", TWO % ("VS", "VT"), textm, bad)
    sa, sb = D["balls"]["A1"].get("small") or {}, D["balls"]["B1"].get("small") or {}
    lv = (D.get("small_first") or {}).get("level") or {}
    wa, wb = runs((lead(G, "A1") or {}).get("w", [])), runs((lead(G, "B1") or {}).get("w", []))
    if not sa.get("fixed") or sb.get("fixed") or lv.get("must") != 1 or 0.2 not in wa or 0.2 not in wb or (lv.get("count") or {}).get("after") != 2 or (D["small_first"].get("must") or {}).get("short"):
        bad.append("must: VS fixed %s, VT fixed %s, level %s, widths %s / %s" % (sa.get("fixed"), sb.get("fixed"), lv, wa, wb))
    got["must"] = "VS must (fixed, %s), VT best effort (%s)" % (fmt(wa), fmt(wb))
    # small_tight (fourth round): a best-effort supply whose straight way passes between two vias goes round
    # (column 3's three strips: two between two vias, the one on row C one step round)
    tight_pins = pin("B1", "NE") + pin("A3", "NE") + pin("B3", "NE") + pin("C3", "NE") + pin("B4", "NE") + pin("C4", "SE")
    twos = []
    for st in (0, 200):
        textt = fan([('nets = ["VS"]', KEYS)], more=tight_pins).replace("small_first = true\n", "small_first = \"must\"\n")
        textt += "[cost]\nsmall_tight = %d\n" % st
        D, G, _ = run(root, "tight%d" % st, THREE % "VS", textt, bad)
        vias = {tuple(v["site"]) for v in D["vias"]}
        nd = [tuple(q) for q in D["balls"]["B1"]["nodes"] or []]
        two = 0
        for a_, c_ in zip(nd, nd[1:]):
            a_, c_ = min(a_, c_), max(a_, c_)
            fl = [(a_[0] + 1, a_[1]), (a_[0] + 1, a_[1] + 1)] if c_[0] != a_[0] else [(a_[0], a_[1] + 1), (a_[0] + 1, a_[1] + 1)]
            two += all(q in vias for q in fl)
        twos.append(two)
    if twos[1] != 0 or twos[0] < 1:
        bad.append("small_tight: strips between two vias on VS's way %s (0 / 200)" % twos)
    got["tight"] = "strips between two vias on the way %d -> %d" % tuple(twos)
    # low_net (D): a signal ball of [bga.U1.low] (with a net): planned as a low-priority ball, drawn as a signal
    textd = fan([('nets = ["VS"]', KEYS)], group=("VS",)) + '[[group]]\nname = "sp"\nbga = "U1"\nnets = ["SP*"]\nsides = ["E"]\n[bga.U1.low]\nnets = ["SP*"]\n'
    D, G, _ = run(root, "low_net", "\nA VS SP1 GND GND GND GND GND\nB GND GND GND GND GND GND GND\n", textd.replace(
        "[bga.U1]\n", "[bga.U1]\nunconnected = \"low\"\n"), bad)
    sp = D["balls"]["A2"]
    ls = lead(G, "A2")
    if sp["kind"] != "low" or D["solve"]["low"]["out"] != 1 or not ls or "A2" in G["left"]:
        bad.append("low_net: kind %s, low-priority balls %s, drawn %s, left %s" % (sp["kind"], D["solve"].get("low"), bool(ls), G["left"]))
    got["low_net"] = "SP1 planned as a low-priority ball (%s), drawn on %s" % (sp["kind"], ls and ls["layer"])
    # plain: no small_first, no new keys
    D, G, _ = run(root, "plain", TWO % ("VS", "VT"), fan([('nets = ["VS", "VT"]', "width = 0.2\n")], first=False, group=("VS", "VT")), bad)
    if "small_first" in D or "small" in D["balls"]["A1"] or "small_first" in (G.get("practice") or {}):
        bad.append("plain: new keys in the products")
    # refused
    n_ref = 0
    for name, text_ in (("thin_alone", fan([('nets = ["VS"]', "width = 0.2\nthin = [0.13]\n")], first=False)),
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
    got["lane"] = lane(root, bad)
    got["empty"] = empty(root, bad)
    return got


def lane(root, bad):
    """Issue 202: two must supplies 0.4 wide (no via beside them at 0.65 mm) on two layers, VA at B1 on L3, VB at C1 on
    L4, east; the rest of rows B and C signals (leaving on L1, their corners their candidates), rows A, D and E balls
    without a net (not planned: nobody's). Without [cost] lane_site both run straight along row C (the shortest), between
    the site rows the signals want; with it both go down to row E, a little longer, the sites beside them nobody's, the
    two on top of each other (the sites past their starts shared). lane_site = 0 gives the same product as no key (times aside)."""
    rows = ("\nA - - - - - - - -\nB VA S1 S2 S3 S4 S5 S6 S7\nC VB T1 T2 T3 T4 T5 T6 T7\nD - - - - - - - -\n"
            "E - - - - - - - -\n")
    ent = lambda net, L: '[[bga.U1.track]]\nnets = ["%s"]\nlayers = ["%s"]\nwidth = 0.4\nexit_width = 0.45\nmust = true\n' % (net, L)
    base = ('[solve]\ntime = 60\nsmall_first = "must"\n[bga.U1]\nlayers = ["L1", "L4"]\n' + ent("VA", "L3") + ent("VB", "L4") +
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "VB"]\nsides = ["E"]\n'
            '[[group]]\nname = "sig"\nbga = "U1"\nnets = ["S*", "T*"]\nsides = ["N", "E", "S"]\nlayers = ["L1"]\n')
    got, prods = {}, {}
    for name, cost in (("lane_none", ""), ("lane_0", "[cost]\nlane_site = 0\n"), ("lane_1", "[cost]\nlane_site = 1\n")):
        d = syn.folder(root, name, rows, base + cost, {})
        code, prod, problems = assign.run(d, quiet=True)
        if problems:
            bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
        prods[name] = re.sub(r'"seconds": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
        U = prod["bga"]["U1"]
        ys = [round((U["balls"][b].get("path") or [[0, None]])[-1][1], 3) for b in ("B1", "C1")]     # the row each ends on
        lv = (U.get("small_first") or {}).get("level") or {}
        got[name] = (ys, U["balls"]["B1"].get("layer"), U["balls"]["C1"].get("layer"), lv.get("lane"), lv.get("mm"))
    if prods["lane_none"] != prods["lane_0"]:
        bad.append("lane: lane_site = 0 differs from no key")
    y0, _, _, _, mm0 = got["lane_0"]
    y1, la, lb, rec, mm1 = got["lane_1"]
    tr = (rec or {}).get("tracks") or {}
    ss = [{tuple(s) for s in t["sites"]} for t in tr.values()]
    same = len(ss) == 2 and len(ss[0] & ss[1]) >= min(len(ss[0]), len(ss[1])) - 2      # on top of each other past their starts
    if not rec or (la, lb) != ("L3", "L4") or y0[0] != y0[1] or y1[0] != y1[1] or y1[0] <= y0[0] or not same or not mm1 > mm0:
        bad.append("lane: rows %s without, %s with lane_site (layers %s / %s, %s -> %s mm); record %s" % (y0, y1, la, lb, mm0, mm1, rec))
    return "both on y %g (%s mm) -> both on y %g (%s mm), %d sites held (the two share all but their starts), cost %s" % (
        y0[0], mm0, y1[0], mm1, (rec or {}).get("held", 0), (rec or {}).get("cost"))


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
    base = ('[solve]\ntime = 60\nsmall_first = "must"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\ncorridor_sites = false\n%s'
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
    print("OK fanout_small: row %s; thin %s; exit %s; join %s; balls %s; low %s; after_count %s; guided %s; must %s; small_tight %s; low_net %s; refused %d; widen %s; lane_site %s; empty_sites %s" % (
        got["row"], got["thin"], got["exit"], got["join"], got["balls"], got["low"], got["after"], got["guided"], got["must"], got["tight"], got["low_net"], got["refused"],
        got["widen"], got["lane"], got["empty"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
