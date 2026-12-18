"""Regression benchmark for the small supplies' wide tracks of the BGA fan-out (issue 178): data.py ([[bga.<ref>.track]]
wide = "unit", exit_width, join; [cost] thin; a power layer in an entry's layers), model.py (the wide flows, the joins,
the narrow way out and why), product.py (fan_assign.json balls' "wide" / "thin" / "join", "small", its own check),
geometry.py (the lanes and bends at the width, the exit widening, the join tracks, "practice.small").

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_wide.check [--full] [--store]

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy, one at a time; nothing is written into the repository (without --store).

1. Synthetic arrays (tests/fanout_caps/syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15, hole to
   copper 0.2; signal L1 (the balls) and L4, power L3), each case by hand. Two rows of seven, VS (a small supply, width
   0.2, k = 2) at A1, ground elsewhere, leaving east (a [[group]] with sides E):
   open     ground vias pinned at sites (3, 0) and (3, 1): the row of lattice points r = 0 has vias on both sides at
            column 3 (room for one narrow track), the row r = 1 on one side: VS leaves wide along r = 1, no strip of
            its way between two vias, at 0.2 all the way in the field, exit 0.45 (nothing near it outside).
   blocked  a third ground via pinned at (3, 2): every way east passes between two vias: VS leaves narrow, listed
            "room"; its track narrow up to where it is clear, 0.2 after, the exit 0.45: two width changes.
   budget   (issue 196 follow-up) the same with [solve] route_time = 0.001: the path step's time is spent at once, A1's
            "why narrow" solve is skipped ("budget") and listed in the product's route_cut.
   exit     VS at A1 and VT at B1 (exit_width 0.6): the two wide tracks leave side by side one pitch apart; the first
            (A1) gets 0.6, the second only 0.5 (0.6 and 0.55 not clear of the first's exit).
   join     VS at A1 and B1 (join = true): B1's via joined to A1's (a track one pitch long between the two vias), one
            wide track out; the joined ball counts as out.
   power    layers = ["L4", "L3"] and two signal balls pinned to L4 that pass column 3 too (L4's room there: 1 + 2):
            VS leaves wide on L3, the signals on L4; nothing but VS on L3; "small" lists L3 for the copper step.
   plain    the open case without the new keys: no "small", no "practice" (the products as before).
   refused  wide = "x", exit_width without wide = "unit", exit_width below width: exit 2.
2. The RK3568 SoC (rk3568/: the issue 76 fixture's geometry and board.toml, the core's fan.toml cut to U1 with the 18
   small supplies as wide = "unit" entries and pair_width 0.0965): the stored product expect.json passes the product
   check and the geometry step draws it with no finding; the numbers stored beside it (numbers.json: high-priority balls out,
   pair units, low-priority balls out, small supplies wide / narrow / joined, on L3, the share of their length in the field
   at 0.2 or wider, the exit median) hold, and the high-priority balls out and the pair units are not below those of the same
   U1 data without the new keys (`before` in numbers.json: the core board copy's U1 solved by origin/main, 115 / 115 and
   5; its low-priority balls, 268, are listed, not held: K162); the official boards' numbers are fan.toml [reference.U1]
   small (listed beside ours). --full solves it again (a few minutes), --full --store rewrites both.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import json, os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, geometry, product
from Tools.KiCadDesignTools.tests.fanout_caps import syn

HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, "rk3568")
ROWS = """
A %s GND GND GND GND GND GND
B %s GND GND GND GND GND GND
"""


def pin(ball, site=None, layer=None):
    return '[[pin]]\nbga = "U1"\nballs = ["%s"]\n%s%s' % (ball, 'site = "%s"\n' % site if site else "", 'layer = "%s"\n' % layer if layer else "")


def fan(nets=("VS",), keys='wide = "unit"\nexit_width = 0.45\n', layers='["L4"]', more="", signals=()):
    text = "[solve]\ntime = 60\n[bga.U1]\nlayers = [\"L1\", \"L4\"]\n"
    for n in nets:
        text += '[[bga.U1.track]]\nnets = ["%s"]\nlayers = %s\nwidth = 0.2\n%s' % (n, layers, keys)
    text += '[[group]]\nname = "s"\nbga = "U1"\nnets = [%s]\nsides = ["E"]\n' % ", ".join('"%s"' % n for n in list(nets) + list(signals))
    return text + more


PINS = pin("A4", "NW") + pin("B4", "NW")


def run(root, name, rows, text, bad, code_want=(0,)):
    d = syn.folder(root, name, rows, text, {})
    code, prod, problems = assign.run(d, quiet=True)
    if code not in code_want or problems:
        bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
    gc, gp, _ = geometry.run(d, quiet=True)
    G = gp["bga"]["U1"]
    if gc != 0 or G["problems"]:
        bad.append("%s: geometry exit %d %s" % (name, gc, [p["text"] for p in G["problems"]][:3]))
    return prod["bga"]["U1"], G


def lead(G, ball):
    t = [t for t in G["tracks"] if t["role"] == "lead" and t["ball"] == ball]
    return t[0] if t else None


def runs(ws):
    out = []
    for x in ws:
        if not out or out[-1] != x:
            out.append(x)
    return out


def between_two(D, ball):
    """The strips of the ball's path that have a via on both sides."""
    vias = {tuple(v["site"]) for v in D["vias"]}
    nodes = [tuple(q) for q in D["balls"][ball]["nodes"]]
    out = []
    for a, b in zip(nodes, nodes[1:]):
        a, b = min(a, b), max(a, b)
        fl = [(a[0] + 1, a[1]), (a[0] + 1, a[1] + 1)] if b[0] != a[0] else [(a[0], a[1] + 1), (a[0] + 1, a[1] + 1)]
        if all(s in vias for s in fl):
            out.append([list(a), list(b)])
    return out


def synthetic(root, bad):
    got = {}
    # open: wide along the row with vias on one side only
    D, G = run(root, "open", ROWS % ("VS", "GND"), fan(more=PINS), bad)
    b = D["balls"]["A1"]
    t = lead(G, "A1")
    sm = (G.get("practice") or {}).get("small", {}).get("all", {})
    if b.get("wide") is not True or between_two(D, "A1") or not t or sm.get("at_width") != 1.0 or t["w"][-1] != 0.45:
        bad.append("open: wide %s, between two vias %s, widths %s, at width %s" % (b.get("wide"), between_two(D, "A1"), t and t["w"], sm.get("at_width")))
    got["open"] = "wide, %s, exit %s" % (" -> ".join("%g" % x for x in runs(t["w"])) if t else "-", t and t["w"][-1])
    # blocked: every way east between two vias: narrow, room
    D, G = run(root, "blocked", ROWS % ("VS", "GND"), fan(more=PINS + pin("B3", "SE")), bad)
    b = D["balls"]["A1"]
    t = lead(G, "A1")
    thin = D["small"]["thin"]
    if b.get("wide") is not False or [x["why"] for x in thin] != ["room"] or not t or len(runs(t["w"])) != 3 or t["w"][-1] != 0.45:
        bad.append("blocked: wide %s, thin %s, widths %s" % (b.get("wide"), thin, t and t["w"]))
    got["blocked"] = "narrow (%s), %s" % (thin[0]["why"] if thin else "-", " -> ".join("%g" % x for x in runs(t["w"])) if t else "-")
    # budget (issue 196 follow-up, K218): the same with [solve] route_time spent at once: the layer's first layout stands,
    # A1's "why narrow" solve is skipped ("budget") and the product lists it in route_cut
    D, G = run(root, "budget", ROWS % ("VS", "GND"), fan(more=PINS + pin("B3", "SE")).replace("time = 60\n", "time = 60\nroute_time = 0.001\n"), bad)
    thin = D["small"]["thin"]
    cut = [(c["what"], c.get("ball")) for c in D.get("route_cut", [])]
    if D["balls"]["A1"].get("wide") is not False or [x["why"] for x in thin] != ["budget"] or ("why_thin", "A1") not in cut:
        bad.append("budget: wide %s, thin %s, route_cut %s" % (D["balls"]["A1"].get("wide"), thin, cut))
    got["budget"] = "narrow (%s), cut %s" % (thin[0]["why"] if thin else "-", cut)
    # exit: two wide tracks side by side, the second's exit narrower
    D, G = run(root, "exit", ROWS % ("VS", "VT"), fan(nets=("VS", "VT"), keys='wide = "unit"\nexit_width = 0.6\n'), bad)
    ta, tb = lead(G, "A1"), lead(G, "B1")
    ex = [ta and ta["w"][-1], tb and tb["w"][-1]]
    if not (D["balls"]["A1"].get("wide") and D["balls"]["B1"].get("wide")) or ex != [0.6, 0.5]:
        bad.append("exit: wide %s / %s, exits %s (want 0.6, 0.5)" % (D["balls"]["A1"].get("wide"), D["balls"]["B1"].get("wide"), ex))
    got["exit"] = "%s / %s" % tuple(ex)
    # join: two neighbours of one net, one track out
    D, G = run(root, "join", ROWS % ("VS", "VS"), fan(keys='wide = "unit"\nexit_width = 0.45\njoin = true\n').replace(
        "time = 60\n", "time = 60\nprove = \"all\"\n"), bad)       # the costs solved out (a join saves one track's length)
    j = D["small"]["joined"]
    jt = [t for t in G["tracks"] if t["role"] == "join"]
    if len(j) != 1 or len(jt) != 1 or G["left"] or D["left"] or G["practice"]["small"]["all"]["joined"] != 1:
        bad.append("join: joined %s, join tracks %d, left %s / %s" % (j, len(jt), D["left"], G["left"]))
    got["join"] = "%s <- %s" % tuple(j[0]) if j else "-"
    # power: L4's room at column 3 taken by two signals, VS wide on L3 alone
    D, G = run(root, "power", "\nA VS GND GND GND GND GND GND\nB S1 S2 GND GND GND GND GND\n",
               fan(layers='["L4", "L3"]', signals=("S1", "S2"), more=PINS + pin("B1", layer="L4") + pin("B2", layer="L4")), bad)
    on3 = sorted(n for n, x in D["balls"].items() if x["layer"] == "L3")
    if on3 != ["A1"] or not D["balls"]["A1"].get("wide") or D["small"].get("power") != {"L3": ["A1"]} or \
            any(x["layer"] != "L4" for n, x in D["balls"].items() if x["kind"] == "signal"):
        bad.append("power: on L3 %s, wide %s, small.power %s, signals %s" % (on3, D["balls"]["A1"].get("wide"), D["small"].get("power"),
                                                                            {n: x["layer"] for n, x in D["balls"].items() if x["kind"] == "signal"}))
    got["power"] = "VS on %s %s, signals on %s" % (D["balls"]["A1"]["layer"], "wide" if D["balls"]["A1"].get("wide") else "narrow",
                                                   "/".join(sorted({x["layer"] or "-" for x in D["balls"].values() if x["kind"] == "signal"})))
    # plain: the open case without the new keys
    D, G = run(root, "plain", ROWS % ("VS", "GND"), fan(keys="", more=PINS), bad)
    if "small" in D or "wide" in D["balls"]["A1"] or "practice" in G:
        bad.append("plain: new keys in the products (%s)" % [k for k in ("small",) if k in D])
    # refused
    for name, keys in (("badwide", 'wide = "x"\n'), ("noexit", 'exit_width = 0.45\n'), ("lowexit", 'wide = "unit"\nexit_width = 0.1\n')):
        d = syn.folder(root, name, ROWS % ("VS", "GND"), fan(keys=keys), {})
        try:
            data.load(d)
            bad.append("%s: not refused" % name)
        except data.FanError:
            pass
    got["refused"] = 3
    return got


def rk_numbers(prod, gp):
    D = prod["bga"]["U1"]
    S = D["solve"]
    A = gp["bga"]["U1"]["practice"]["small"]["all"]
    return {"high": S["high"]["out"], "of": S["high"]["of"], "pairs_unit": D["totals"].get("pairs_unit"),
            "low": S["low"]["out"], "small_wide": D["small"]["wide"], "small_thin": len(D["small"]["thin"]),
            "small_joined": len(D["small"]["joined"]), "small_L3": D["small"]["layers"].get("L3", 0), "at_width": A["at_width"],
            "exit_median": A["exit_median"], "geometry_findings": len(gp["bga"]["U1"]["problems"])}


def rk3568(bad, full, store):
    """The stored product against the problem and drawn; --full: solved again."""
    P = data.load(RK)
    path = os.path.join(RK, "expect.json")
    if full:
        tmp = tempfile.mkdtemp(prefix="fanout_wide_rk_")
        try:
            code, prod, problems = assign.run(RK, out=tmp, quiet=True)
            if store:
                shutil.copy(os.path.join(tmp, "fan_assign.json"), path)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    else:
        prod = json.load(open(path, encoding="utf-8"))
        problems = product.verify(P, prod)
    if problems:
        bad.append("rk3568: product check %s" % problems[:5])
    gp = geometry.build(P, prod)
    mine = rk_numbers(prod, gp)
    npath = os.path.join(RK, "numbers.json")
    want = json.load(open(npath, encoding="utf-8")) if os.path.isfile(npath) else {}
    before = want.get("before") or {}
    for k in ("high", "pairs_unit"):
        if before and (mine[k] or 0) < before.get(k, 0):     # (low-priority balls: listed beside, K162)
            bad.append("rk3568: %s %s, without the new keys %s" % (k, mine[k], before[k]))
    if mine["geometry_findings"]:
        bad.append("rk3568: geometry findings %s" % [p["text"] for p in gp["bga"]["U1"]["problems"]][:5])
    if not full or not store:
        if not want:
            bad.append("rk3568: no stored numbers (numbers.json: --full --store)")
        for k, v in want.items():
            if k != "before" and mine.get(k) != v:
                bad.append("rk3568: %s %s, stored %s" % (k, mine.get(k), v))
    if store:
        json.dump(dict(mine, before=before), open(npath, "w", encoding="utf-8"), indent=1)
    ref = P.reference.get("U1", {}).get("small", {})
    mine["ref"] = "%s / %s" % (ref.get("in_field"), ref.get("exit"))
    return mine


def main(argv):
    full = "--full" in argv or os.environ.get("FANOUT_FULL") == "1"
    store = "--store" in argv
    bad = []
    root = tempfile.mkdtemp(prefix="fanout_wide_")
    try:
        got = synthetic(root, bad)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    rk = rk3568(bad, full, store) if os.path.isdir(RK) else None
    if bad:
        print("FAIL fanout_wide: %d problems" % len(bad))
        for b in bad:
            print("  " + b)
        return 1
    print("OK fanout_wide: open %s; blocked %s; budget %s; exit %s; join %s; power %s; refused %d; rk3568 %s" % (
        got.get("open"), got.get("blocked"), got.get("budget"), got.get("exit"), got.get("join"), got.get("power"), got.get("refused", 0),
        "high-priority %d / %d, pair units %s, low-priority %d; small wide %d, narrow %d, joined %d, on L3 %d; at width %.1f%% "
        "(official %s), exit median %s" % (rk["high"], rk["of"], rk["pairs_unit"], rk["low"], rk["small_wide"], rk["small_thin"],
                                           rk["small_joined"], rk["small_L3"], 100 * rk["at_width"], rk["ref"].split(" / ")[0], rk["exit_median"])
        if rk else "-"))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
