"""Regression benchmark for the back-side capacitors of the BGA fan-out (issue 76): planning/fanout/caps.py (the
candidates), model.py `place` (chosen with the supply vias) and `_caps` (fixed for the signals, the back-off),
product.py (fan_assign.json "capacitors", its own check), geometry.py (the stubs, finding `caps`).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_caps.check [--full] [--store]

Judged from outside: data files in, fan_assign.json / fan_geom.json and the exit codes out. The solves run in the
system Python (scipy) through core.heavy, one at a time; nothing is written into the repository (without --store).

1. Synthetic arrays (syn.py: pitch 0.65, pads 0.30, rules 0.09 / 0.09, via 0.30 / 0.15, hole to copper 0.2; the
   capacitors on L4, the back), each case by hand:
   base     A S1 S2 S3 S4 / B S5 VA GND S6 / C S7 S8 S9 S10: one 0201 between VA and GND (orthogonal neighbours) is
            placed with no stub (both pads touch their vias: a 0201's pad is smaller than the 0.30 via, so no via in
            pad), every signal out, the product check and the geometry step clean.
   pinned   VA's only open site (its other three reserved for VB) is the one signal ball S2 is pinned to: the
            capacitor has no candidate, `site`, and the text names S2.
   per_via  two 0201 on VA, which has one ball and so one via ([caps] per_via rail = 1): one placed, the other `via`.
   tight    the same two on a block of two VA and two GND balls (B2 C2 / B3 C3): both placed, their courtyards apart.
   diag     angles = [45]: placed at 45 or 225 degrees.
   ball     5 x 5, row C: VA SX GND; SX (pinned to L4) has one via site left (the others reserved for VB), the site
            every VA - GND capacitor of the row needs (VA's (2,2) to GND's (4,2) is 1.3 mm: a 0201 with a 0.3 stub).
            With a second ground ball G2 at B1 the capacitor can stand west of VA instead (in ring 1: [caps]
            signal_rings = 1 makes it dearer, so the row is tried first): SX out, the capacitor west of VA from the
            start (ballok); without G2 the capacitor is not placed, `site` naming C3, the pinned ball whose exit it
            would close (ballgone; issue 259: `room` naming SX's via under the one objective and "overlap"). Both: SX out,
            as many balls out as without capacitors, no round of the back-off (issue 220: the placing model keeps
            SX's site; before, the capacitor was placed on it and moved back).
   refused  a capacitor whose pads are on VA and VB (no ground): exit 2 naming it; a pattern that finds no part: exit 2.
   Issue 186 ([caps] solve = "count"; --only186 runs these alone):
   pkg      angles = { default = [0, 90], "0201" = [45] }: the 0201 at 45 / 225, the 0402 orthogonal (block of 2 + 2).
   diag0/1  VA and GND diagonal neighbours: at 45 degrees with no stub; with [cost] cap_diag = 100 orthogonal (a stub).
   sig      a 0201 between the signal ball SIG and GND with signal = true: placed on SIG's via, SIG out by that via,
            the geometry step clean; nosig: the same without signal = true: not placed, `site`, SIG out.
   bound    two on one VA via: one placed, the bound 1 proven, the other alone 1 and blocked by the placed one.
   limit    40 parts on an 8 x 8 checkerboard of VA and GND, [solve] cap_time = 0.05: the bound reported, not proven,
            at least what was placed, blockers for every part not placed.
   Issue 216 (--only216 runs these alone): pair / nopair / pair0603 / diag216 (synthetic216's docstring).
   Issue 295 (--only295 runs these alone): own0 / own295 / ownbad (synthetic295's docstring): a DRAM-like array, six
   0402 parts with two ground balls in reach: 2 placed without [[cap]] ground = "own", 6 with it (own vias in the empty
   columns), the pair a unit and every ball out both times.
   Issue 220 (--only220 runs these alone): wayout (synthetic220's docstring): a via-only ball with two sites and a
   signal ball pinned to an inner layer keep a via site in the placing model; the back-off removes no part; with
   [caps] diagonal (wayout45) no fewer parts.
   yield220.py (B): a yielding strip bitten from north and south at one x: each bite alone leaves its vias joined, the
   two together cut it (a no-good pair); two bites that do not meet are not judged together.
   Issue 299 (--only299 runs it alone): dram299/, a DRAM-like BGA with nine back-side parts (issue 294's dram294, whose
   joint solve split two pairs); with level 1 laid and frozen: every pair a unit, every ball out, nine of nine parts
   (dram299's docstring); lowpin / lowpingone, a part beside a low-priority ball with a pinned via site (lowpin's).
2. The RK3568 SoC with the 57 back-side capacitors of the core board (rk3568/: the board copy's geometry cut to U1 and
   the capacitors, its board.toml and the core's fan.toml (U1 only) with one [[bga.U1.cap]] entry): the stored product
   expect.json passes the product check against the problem and holds the numbers stored beside it (numbers.json:
   capacitors placed of wanted, pads in / touch / stub, in the outer rings, balls out, balls out without capacitors;
   never fewer out than without); --full solves it again (a few minutes), --full --store rewrites both.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import collections, json, math, os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, caps, data, geometry, product
from Tools.KiCadDesignTools.tests.fanout_caps import syn

HERE = os.path.dirname(os.path.abspath(__file__))
RK = os.path.join(HERE, "rk3568")
SMALL = """
A S1 S2 S3 S4
B S5 VA GND S6
C S7 S8 S9 S10
"""
BLOCK = """
A S1 S2  S3  S4
B S5 VA  GND S6
C S7 VA  GND S8
D S9 S10 S11 S12
"""
FIVE = """
A -  -  -   -   -
B %s -  -   -   -
C -  VA SX  GND -
D -  -  -   -   -
E -  -  -   -   -
"""


DIAG = """
A S1 S2  S3  S4
B S5 VA  S6  S7
C S8 S9  GND S10
D S11 S12 S13 S14
"""
SHARE = """
A S1 S2  S3  S4
B S5 VA  GND S6
C S7 GND S8  S9
"""
SIG = """
A S1 S2  S3  S4
B S5 SIG GND S6
C S7 S8  S9  S10
"""


def fan(entry='refs = ["C1"]', caps_="", bga="", cost="", solve=""):
    return "[solve]\ntime = 60\n%s%s%s[bga.U1]\n%s\n[[bga.U1.cap]]\n%s\n" % (solve, cost, caps_, bga, entry)


def reserve(net, B_xy):
    """A [[bga.U1.reserve]] of `net` round one via site (BGA-centre mm)."""
    x, y = B_xy
    return '[[bga.U1.reserve]]\nnet = "%s"\nrect = [%.4f, %.4f, %.4f, %.4f]\n' % (net, x - 0.01, y - 0.01, x + 0.01, y + 0.01)


def site_xy(i, j, nc, nr):
    return ((i - 0.5 - (nc - 1) / 2) * syn.PITCH, (j - 0.5 - (nr - 1) / 2) * syn.PITCH)


def run(root, name, rows, fan_text, parts, bad, code_want=(0,)):
    d = syn.folder(root, name, rows, fan_text, parts)
    try:
        code, prod, problems = assign.run(d, quiet=True)
    except data.FanError as e:
        return d, 2, None, str(e)
    if code not in code_want:
        bad.append("%s: assign exit %d (%s)" % (name, code, problems))
    if problems:
        bad.append("%s: product check %s" % (name, problems))
    return d, code, prod, None


def synthetic(root, bad):
    got = {}
    # base: placed, no stub, clean
    d, code, prod, _ = run(root, "base", SMALL, fan(), {"C1": ("0201", "VA", "GND")}, bad)
    K = prod["bga"]["U1"]["capacitors"]
    if K["totals"]["placed"] != 1 or K["totals"]["stub"] or K["placed"][0]["stub"]:
        bad.append("base: placed %d, stubs %d (want 1, 0)" % (K["totals"]["placed"], K["totals"]["stub"]))
    gc, gp, _ = geometry.run(d, quiet=True)
    if gc != 0 or gp["bga"]["U1"]["problems"]:
        bad.append("base: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"]))
    got["base"] = "%s/%s" % (K["placed"][0]["rail_pad"]["kind"], K["placed"][0]["gnd_pad"]["kind"])
    # pinned: VA's only open site is S2's pinned site
    res = "".join(reserve("VB", site_xy(i, j, 4, 3)) for i, j in ((1, 1), (1, 2), (2, 2)))
    pin = '\n[[pin]]\nbga = "U1"\nballs = ["A2"]\nsite = "SE"\nlayer = "L4"\n'
    d, code, prod, _ = run(root, "pinned", SMALL, fan(bga=res) + pin, {"C1": ("0201", "VA", "GND")}, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    n = K["not"][0] if K["not"] else {}
    if K["totals"]["placed"] or n.get("why") != "site" or "A2" not in n.get("text", ""):
        bad.append("pinned: %s (want not placed, site, naming A2)" % K["not"])
    got["pinned"] = n.get("text")
    # per_via: two on one VA via
    d, code, prod, _ = run(root, "per_via", SMALL, fan('refs = ["C1", "C2"]'), {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad)
    K = prod["bga"]["U1"]["capacitors"]
    if K["totals"]["placed"] != 1 or [r["why"] for r in K["not"]] != ["via"]:
        bad.append("per_via: placed %d, not %s (want 1, via)" % (K["totals"]["placed"], K["not"]))
    # tight: two VA and two GND balls in a block, both placed, apart
    d, code, prod, _ = run(root, "tight", BLOCK, fan('refs = ["C1", "C2"]'),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad)
    K = prod["bga"]["U1"]["capacitors"]
    if K["totals"]["placed"] != 2:
        bad.append("tight: placed %d (want 2): %s" % (K["totals"]["placed"], K["not"]))
    else:
        a, b = (caps.rect_of([tuple(p) for p in r["court"]]) for r in K["placed"])
        if a.meets(b):
            bad.append("tight: the two courtyards overlap")
        got["tight"] = "%s %s" % (K["placed"][0]["rail_pad"]["site"], K["placed"][1]["rail_pad"]["site"])
    # diag: 45 degrees only
    d, code, prod, _ = run(root, "diag", SMALL, fan(caps_="[caps]\nangles = [45]\n"), {"C1": ("0201", "VA", "GND")}, bad)
    K = prod["bga"]["U1"]["capacitors"]
    if K["totals"]["placed"] != 1 or K["placed"][0]["theta"] % 180 != 45:
        bad.append("diag: %s" % [(r["ref"], r["theta"]) for r in K["placed"]])
    else:
        got["diag"] = K["placed"][0]["theta"]
        gc, gp, _ = geometry.run(d, quiet=True)
        if gc != 0:
            bad.append("diag: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"]))
    # ball: SX's only site is the one every row capacitor needs
    res = "".join(reserve("VB", site_xy(i, j, 5, 5)) for i, j in ((3, 2), (2, 3), (3, 3)))
    pin = '\n[[pin]]\nbga = "U1"\nballs = ["C3"]\nlayer = "L4"\n'
    cp = "[caps]\nstub_max = 0.3\nsignal_rings = 1\n"
    for name, g2, want in (("ballok", "GND", "placed"), ("ballgone", "-", "ball")):
        d, code, prod, _ = run(root, name, FIVE % g2, fan(caps_=cp, bga=res) + pin, {"C1": ("0201", "VA", "GND")}, bad)
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        sx_out = bool(D["balls"]["C3"]["layer"])
        base = K["baseline"]["out"]
        if not sx_out or D["totals"]["out"] < base:
            bad.append("%s: SX out %s, %d out (without capacitors %d)" % (name, sx_out, D["totals"]["out"], base))
        if want == "placed" and (K["totals"]["placed"] != 1 or len(K["rounds"]) != 1):
            bad.append("%s: placed %d after %d rounds (want 1 in the first round, issue 220)" % (name, K["totals"]["placed"], len(K["rounds"])))
        if want == "ball" and (K["totals"]["placed"] or not K["not"] or K["not"][0]["why"] != "site" or "C3" not in (K["not"][0].get("frozen_by") or {})
                               or len(K["rounds"]) != 1):
            # (issue 259: under issue 76's one objective and "overlap" back-off the reason was `room` naming SX's via; the
            # "local" back-off keeps the pinned ball's exit from the start (_pinned_exits), so `site` naming C3, as localpingone)
            bad.append("%s: %s (want not placed, site naming C3, one round)" % (name, K["not"]))
        got[name] = "%d rounds, %s" % (len(K["rounds"]), K["not"][0]["why"] if K["not"] else "placed %s" % K["placed"][0]["rail_pad"]["site"])
    # refused
    for name, parts, entry, word in (("noground", {"C1": ("0201", "VA", "VB")}, 'refs = ["C1"]', "C1"),
                                     ("missing", {"C1": ("0201", "VA", "GND")}, 'refs = ["C7*"]', "C7*")):
        d = syn.folder(root, name, SMALL, fan(entry), parts)
        try:
            data.load(d)
            bad.append("%s: not refused" % name)
        except data.FanError as e:
            if word not in str(e):
                bad.append("%s: refused without naming %s: %s" % (name, word, e))
    # issue 259: every entry of data.GONE (the one table of deleted keys and values) refused, naming the key and issue 259;
    # [bga.<ref>] via_at = "pad" refused as not supported yet, "corner" taken
    toml_v = lambda v: json.dumps(v) if isinstance(v, str) else "true"
    n_gone = 0
    for i, k in enumerate(sorted(data.GONE, key=str)):
        line = "%s = %s" % (k[1], toml_v(k[2]) if len(k) == 3 else "true")
        if k[0] in ("solve", "caps", "geometry", "cost"):
            text = fan(caps_="[%s]\n%s\n" % (k[0], line)) if k[0] != "solve" else fan(solve=line + "\n")
        elif k == ("bga", "pair"):
            text = fan() + '[[bga.U1.pair]]\nballs = ["B2"]\n'
        elif k[0] == "bga":
            text = fan(bga=line + "\n")
        else:
            text = fan() + '[[group]]\nname = "g"\nbga = "U1"\nnets = ["VA"]\n%s\n' % line
        d = syn.folder(root, "gone%d" % i, SMALL, text, {"C1": ("0201", "VA", "GND")})
        try:
            data.load(d)
            bad.append("gone: %s not refused" % (k,))
        except data.FanError as e:
            if "issue 259" not in str(e) or k[1] not in str(e):
                bad.append("gone: %s refused without naming it and issue 259: %s" % (k, e))
        n_gone += 1
    for i, (v, ok) in enumerate((("pad", False), ("corner", True))):
        d = syn.folder(root, "via_at%d" % i, SMALL, fan(bga='via_at = "%s"\n' % v), {"C1": ("0201", "VA", "GND")})
        try:
            data.load(d)
            if not ok:
                bad.append("via_at = pad accepted")
        except data.FanError as e:
            if ok or "not supported yet (issue 259)" not in str(e):
                bad.append("via_at = %s: %s" % (v, e))
    got["gone"] = n_gone
    return got


def synthetic186(root, bad):
    """Issue 186: the turns per package, [cost] cap_diag, signal = true, the placing model's bound (solve = "count")."""
    got = {}
    count = '[caps]\n'
    # pkg: a 0201 only at 45 degrees, the 0402 by the default (orthogonal)
    cp = count + 'angles = { default = [0, 90], "0201" = [45] }\n'
    d, code, prod, _ = run(root, "pkg", BLOCK, fan('refs = ["C1", "C2"]', caps_=cp),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0402", "VA", "GND")}, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    th = {r["ref"]: r["theta"] for r in K["placed"]}
    if th.get("C1", 0) % 180 != 45 or "C2" not in th or th["C2"] % 90:
        bad.append("pkg: turns %s (want C1 at 45 / 225, C2 at 0 / 90 / 180 / 270); not %s" % (th, K["not"]))
    got["pkg"] = " ".join("%s %d" % kv for kv in sorted(th.items()))
    # cap_diag: VA and GND diagonal neighbours; a 45 degree part touches both vias, an orthogonal one needs stubs
    for name, cost, want in (("diag0", "", 45), ("diag1", "[cost]\ncap_diag = 100\n", 0)):
        d, code, prod, _ = run(root, name, DIAG, fan(caps_=count, cost=cost), {"C1": ("0201", "VA", "GND")}, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        if K["totals"]["placed"] != 1 or K["placed"][0]["theta"] % 90 != want % 90:
            bad.append("%s: %s (want placed at %s degrees mod 90)" % (name, [(r["ref"], r["theta"]) for r in K["placed"]] or K["not"], want))
        else:
            got[name] = "%d (stub %.2f)" % (K["placed"][0]["theta"], K["placed"][0]["stub"])
    # signal: a capacitor between a signal ball and ground stands on the signal's via with signal = true
    for name, entry, want in (("sig", 'refs = ["C1"]\nsignal = true', "placed"), ("nosig", 'refs = ["C1"]', "site")):
        d, code, prod, _ = run(root, name, SIG, fan(entry, caps_=count), {"C1": ("0201", "SIG", "GND")}, bad, (0, 1))
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        sig = D["balls"]["B2"]
        if want == "placed":
            if K["totals"]["placed"] != 1 or not sig["layer"] or not sig.get("via") or sig["via"]["site"] != K["placed"][0]["rail_pad"]["site"]:
                bad.append("sig: placed %d, SIG %s (want placed on SIG's via, SIG out)" % (K["totals"]["placed"], sig))
            else:
                gc, gp, _ = geometry.run(d, quiet=True)
                if gc != 0 or gp["bga"]["U1"]["problems"]:
                    bad.append("sig: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
                got[name] = "on %s via %s, SIG on %s" % (K["placed"][0]["rail_pad"]["kind"], sig["via"]["site"], sig["layer"])
        elif K["totals"]["placed"] or [r["why"] for r in K["not"]] != ["site"] or not sig["layer"]:
            bad.append("nosig: %s, SIG %s (want not placed, site; SIG out)" % (K["not"], sig["layer"]))
        else:
            got[name] = K["not"][0]["why"]
    # bound: two on one VA via (per_via rail = 1): one placed, the bound 1 proven, the other blocked by the first
    d, code, prod, _ = run(root, "bound", SMALL, fan('refs = ["C1", "C2"]', caps_=count),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad)
    K = prod["bga"]["U1"]["capacitors"]
    n = K["not"][0] if K["not"] else {}
    b = K.get("bound") or {}
    placed = [r["ref"] for r in K["placed"]]
    if K["totals"]["placed"] != 1 or b.get("count") != 1 or not b.get("proven") or n.get("alone") != 1 \
            or (n.get("blockers") or {}).get("caps") != placed:
        bad.append("bound: placed %s, bound %s, not %s (want 1, 1 proven, the other alone 1, blocked by the placed one)" % (placed, b, n))
    got["bound"] = "%s / proven %s, %s blocked by %s" % (b.get("count"), b.get("proven"), n.get("ref"), (n.get("blockers") or {}).get("caps"))
    # limit: many parts on a checkerboard of VA and GND, [solve] cap_time far too short to prove the count: the bound is
    # reported (at least what was placed), not proven, and every part not placed has its blockers
    rows = "\n".join(" ".join(["ABCDEFGHJK"[r]] +[("VA" if (r + c) % 2 else "GND") if 0 < r < 9 and 0 < c < 9 else "S%d" % (r * 10 + c)
                                               for c in range(10)]) for r in range(10))
    parts = {"C%d" % i: ("0201", "VA", "GND") for i in range(1, 41)}
    d, code, prod, _ = run(root, "limit", rows, fan('refs = ["C*"]', caps_=count, solve="cap_time = 0.05\n"), parts, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    b = K.get("bound") or {}
    if b.get("count") is None or b["count"] < K["totals"]["placed"] or b.get("proven") \
            or any("blockers" not in r for r in K["not"]) or not K["not"]:
        bad.append("limit: placed %d, bound %s, not %d (want a bound not proven, at least the placed, blockers for each)" % (
            K["totals"]["placed"], b, len(K["not"])))
    got["limit"] = "%d placed of 40, bound %s (not proven)" % (K["totals"]["placed"], b.get("count"))
    return got


def synthetic186c(root, bad):
    """Issue 186, third round: [caps] gap (pad copper gap instead of courtyards: both parts placed closer than their
    courtyards allow, the pads at least gap apart, pad centre to via reported), [caps] clear (no signal leaves on the
    capacitors' layer L4 in the centre square; a [[pin]] to L4 wins and is listed)."""
    got = {}
    cp = '[caps]\ngap = 0.15\nstub_max = 0.75\nangles = [0, 90]\nper_via = { rail = 1, ground = 1 }\n'
    d, code, prod, _ = run(root, "gap", BLOCK, fan('refs = ["C1", "C2"]', caps_=cp),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    if K["totals"]["placed"] != 2 or not K["totals"].get("pad_via"):
        bad.append("gap: placed %d, pad_via %s (want 2, reported)" % (K["totals"]["placed"], K["totals"].get("pad_via")))
    else:
        a, b = ([caps.Box(p["box"]["centre"], p["box"]["u"], p["box"]["v"], *p["box"]["half"]) for p in (r["rail_pad"], r["gnd_pad"])]
                for r in K["placed"])
        dmin = min(x.seg_dist(q0, q1) for x in a for y in b for q0, q1 in zip(y.corners(), y.corners()[1:] + y.corners()[:1]))
        if dmin < 0.15 - 1e-6:
            bad.append("gap: pads %.3f apart (gap 0.15)" % dmin)
        gc, gp, _ = geometry.run(d, quiet=True)
        if gc != 0 or gp["bga"]["U1"]["problems"]:
            bad.append("gap: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
        got["gap"] = "pads %.3f apart, pad to via %s" % (dmin, K["totals"]["pad_via"])
    cl = '[caps]\nclear = 5.0\n'
    for name, pin in (("clear", ""), ("clearpin", '\n[[pin]]\nbga = "U1"\nballs = ["A2"]\nlayer = "L4"\n')):
        d, code, prod, _ = run(root, name, SMALL, fan(caps_=cl) + pin, {"C1": ("0201", "VA", "GND")}, bad, (0, 1))
        D = prod["bga"]["U1"]
        c_ = D["capacitors"].get("clear") or {}
        on4 = sorted(n for n, r in D["balls"].items() if r.get("layer") == "L4" and r.get("kind") == "signal")
        want = ["A2"] if pin else []
        if on4 != want or not c_.get("off") or c_.get("pinned", []) != want or D["totals"]["left"]:
            bad.append("%s: on L4 %s, clear %s, left %d (want %s on L4, the rest off, none left)" % (name, on4, c_, D["totals"]["left"], want))
        got[name] = "%d off L4, pinned %s" % (len(c_.get("off", [])), c_.get("pinned"))
    return got


PADMAP = """
A S1  S2  S3  S4  S5  S6
B S7  VA  VA  GND S8  S9
C S10 VA  VA  GND S11 S12
D S13 S14 S15 S16 S17 S18
"""


def synthetic196(root, bad):
    """Issue 196 part 2: a pad block of VA on L4 (the capacitors' layer) round the four VA balls, its east edge at x =
    -0.25: two 0201 stand with their VA pad on it (no VA via of their own), at least one VA via inside it, no signal
    track through it (the signals leave on L4 only), the product's and the geometry step's checks clean. Issue 196
    follow-up ("padnear"): the same block with its east edge at x = -0.1, 0.1 from the GND vias' column (x = 0): a
    0201's GND pad on or touching such a via comes nearer to the block than the clearance (0.09), so no position with
    the VA pad on the block is left (`near_block` counts them) and the two stand on VA vias instead; no pad of GND
    within the clearance of the block."""
    got = {}
    cp = '[caps]\ngap = 0.15\nangles = [0, 90]\nper_via = { rail = 1, ground = 1 }\n'
    for name, x1 in (("padblock", -0.25), ("padnear", -0.1)):
        blk = ('layers = ["L4"]\n[[bga.U1.block]]\nnet = "VA"\nlayer = "L4"\nrect = [-1.2, -0.55, %g, 0.55]\nmargin = 0.05\n'
               'vias = 1\n') % x1
        d, code, prod, _ = run(root, name, PADMAP, fan('refs = ["C1", "C2"]', caps_=cp, bga=blk),
                               {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad, (0, 1))
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        on = [r["ref"] for r in K["placed"] if r["rail_pad"]["kind"] == "block"]
        inside = [v for v in D["vias"] if v["net"] == "VA" and -1.2 < v["pos"][0] < x1 and -0.55 < v["pos"][1] < 0.55]
        left = D["totals"]["left"]
        near = [r["ref"] for r in K["placed"] for k in ("rail_pad", "gnd_pad") if r[k]["net"] == "GND" and
                caps.poly_dist(product.cap_box(r[k]["box"]).corners(), [(-1.2, -0.55), (x1, -0.55), (x1, 0.55), (-1.2, 0.55)]) < 0.09 - 1e-6]
        if name == "padblock" and (K["totals"]["placed"] != 2 or not on or not inside or left or near):
            bad.append("padblock: placed %d, on the block %s, VA vias inside %d, left %d, GND pads near %s (want 2, some, >= 1, 0, none)" % (
                K["totals"]["placed"], on, len(inside), left, near))
        if name == "padnear" and (K["totals"]["placed"] != 2 or on or near or not K.get("near_block") or left):
            bad.append("padnear: placed %d, on the block %s, GND pads near %s, near_block %s, left %d (want 2, none, none, > 0, 0)" % (
                K["totals"]["placed"], on, near, K.get("near_block"), left))
        gc, gp, _ = geometry.run(d, quiet=True)
        probs = gp["bga"]["U1"]["problems"]
        if gc != 0 or probs:
            bad.append("%s: geometry exit %d %s" % (name, gc, probs[:3]))
        got[name] = "%d placed, %s on the block, %d VA via(s) inside, %s position(s) near another net's block" % (
            K["totals"]["placed"], " ".join(on) or "none", len(inside), K.get("near_block"))
    return got


ROW216 = """
A S1 S2  S3  S4  S5
B S6 VA  GND VB  S7
C S8 S9  S10 S11 S12
"""


def synthetic216(root, bad):
    """Issue 216: [caps] pair. ROW216: one GND ball between VA and VB, so one ground via; a 0201 on VA and one on VB
    both placed on that via with pair = true (the official boards' way), one alone without it (`room`); the product's
    and the geometry step's checks clean, the report's ground vias by parts. pair0603: the same with an 0603 on VA and
    gap = { default = 0.15, "0603" = 0.18 }: both placed, their pads at least 0.18 apart. diag216: a 0201 at 45
    degrees (angles per package, gap table, pair) between diagonal neighbours, placed and the geometry step clean."""
    got = {}
    cp = '[caps]\ngap = 0.15\nangles = [0, 90]\nper_via = { rail = 1, ground = 2 }\n'
    two = {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VB", "GND")}
    table = cp.replace("gap = 0.15", 'gap = { default = 0.15, "0603" = 0.18 }')
    for name, rows, cpx, parts, want in (
            ("pair", ROW216, cp + "pair = true\n", two, 2), ("nopair", ROW216, cp, two, 1),
            ("pair0603", ROW216, table + "pair = true\n", {"C1": ("0603", "VA", "GND"), "C2": ("0201", "VB", "GND")}, 2),
            ("diag216", DIAG, table.replace("angles = [0, 90]", 'angles = { default = [0, 90], "0201" = [45] }') + "pair = true\n",
             {"C1": ("0201", "VA", "GND")}, 1)):
        d, code, prod, _ = run(root, name, rows, fan('refs = ["C*"]', caps_=cpx), parts, bad, (0, 1))
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        T = K["totals"]
        sites = {tuple(r["gnd_pad"]["site"]) for r in K["placed"]}
        if T["placed"] != want or D["totals"]["left"]:
            bad.append("%s: placed %d, left %d (want %d, 0): %s" % (name, T["placed"], D["totals"]["left"], want, K["not"]))
            continue
        if name in ("pair", "pair0603") and (len(sites) != 1 or T.get("ground_vias") != {"2": 1} or T.get("shared") != [["C1", "C2"]]):
            bad.append("%s: ground sites %s, ground_vias %s, shared %s (want one via, both parts)" % (name, sites, T.get("ground_vias"), T.get("shared")))
        if name == "nopair" and ("ground_vias" in T or [r["why"] for r in K["not"]] != ["room"]):
            bad.append("nopair: %s, totals %s (want one not placed, room, no ground_vias)" % (K["not"], sorted(T)))
        if name == "diag216" and K["placed"][0]["theta"] % 180 != 45:
            bad.append("diag216: turned %s (want 45 / 225)" % K["placed"][0]["theta"])
        if name == "pair0603":
            a, b = ([product.cap_box(r[k]["box"]) for k in ("rail_pad", "gnd_pad")] for r in K["placed"])
            dmin = min(caps.poly_dist(x.corners(), y.corners()) for x in a for y in b)
            if dmin < 0.18 - 1e-6:
                bad.append("pair0603: pads %.3f apart (an 0603: 0.18)" % dmin)
            got["pair0603_gap"] = "%.3f" % dmin
        gc, gp, _ = geometry.run(d, quiet=True)
        if gc != 0 or gp["bga"]["U1"]["problems"]:
            bad.append("%s: geometry exit %d %s" % (name, gc, gp["bga"]["U1"]["problems"][:3]))
        got[name] = "%d placed%s" % (T["placed"], ", %s on %s (%s / %s)" % (
            "+".join(T["shared"][0]), list(sites)[0], K["placed"][0]["gnd_pad"]["kind"], K["placed"][1]["gnd_pad"]["kind"])
            if T.get("shared") else " at %d" % K["placed"][0]["theta"] if name == "diag216" else "")
    try:                                                     # the data: pair needs gap and two pads per ground via
        data.load(syn.folder(root, "pairbad", ROW216, fan('refs = ["C*"]', caps_="[caps]\npair = true\n"), two))
        bad.append("pairbad: pair without gap not refused")
    except data.FanError as e:
        if "pair" not in str(e):
            bad.append("pairbad: refused without naming pair: %s" % e)
    if data.gap_of({"default": 0.15, "0603": 0.18}, "syn:RK_0603") != 0.18 or data.gap_of({"default": 0.15, "0603": 0.18}, "x:C_0201_0603Metric") != 0.15:
        bad.append("gap_of: the per-package gap does not follow the angles table's naming")
    got["share_angle"] = share_angles(bad)
    return got


def share_angles(bad):
    """Issue 228, by hand: two ground stubs into one shared via (caps._share_ok) come in at caps.SHARE_ANGLE or more to
    each other: along one line (0, overlapping) and at 45 degrees refused, 180 taken (the bodies far apart); issue 229:
    90 refused too (DRC's corner_angle 134: four such in the issue-228 run), 135 taken."""
    def cand(centre, gpath, rail_site):
        c = caps.Box(centre, (1.0, 0.0), (0.0, 1.0), 0.3, 0.15)
        return {"rail": {"site": rail_site, "net": "VA", "path": None}, "gnd": {"site": (0, 0), "net": "GND", "path": gpath},
                "forbid": {}, "gap": 0.15, "width": 0.254, "court_box": c,
                "boxes": {"rail": caps.Box((centre[0] - 0.2, centre[1]), (1.0, 0.0), (0.0, 1.0), 0.1, 0.15),
                          "gnd": caps.Box((centre[0] + 0.2, centre[1]), (1.0, 0.0), (0.0, 1.0), 0.1, 0.15)}}
    a = cand((0.0, -3.0), [(0.0, -1.5), (0.0, 0.0)], (1, 1))
    out = {}
    for deg, path, centre, want in ((0, [(0.0, -0.5), (0.0, 0.0)], (3.0, -3.0), False),
                                    (45, [(0.5, -0.5), (0.0, 0.0)], (3.0, -3.0), False),
                                    (90, [(0.5, 0.0), (0.0, 0.0)], (3.0, 0.0), False),
                                    (135, [(0.5, 0.5), (0.0, 0.0)], (3.0, 3.0), True),
                                    (180, [(0.0, 1.5), (0.0, 0.0)], (0.0, 3.0), True)):
        got_ = caps._share_ok(a, cand(centre, path, (2, 2)))
        out[deg] = got_
        if got_ != want:
            bad.append("share angle %d: %s (want %s)" % (deg, got_, want))
    return " ".join("%d %s" % (k, "ok" if v else "no") for k, v in sorted(out.items()))


RAIL229 = """
A S1 GND S2  S3
B S4 VA  GND S5
C S6 GND S7  S8
"""
STUB229 = """
A S1 S2 S3 S4 S5  S6
B S7 VA S8 S9 GND S10
C S11 S12 S13 S14 S15 S16
"""
MULTI229 = """
A S1 S2 S3  S4  S5
B S6 VA VA  GND S7
C S8 VA VA  GND S9
D S10 S11 S12 S13 S14
"""
RET229 = """
A S1 S2  S3  S4
B S5 SIG VB  S6
C S7 S8  S9  S10
"""


def synthetic229(root, bad):
    """Issue 229 ([caps] part_gap = 0.28, the exact parts model; --only229 runs these alone):
    gap229    BLOCK (two VA, two GND) with two 0201: both placed, their courtyards (the footprint's, 0.145 round the pads
              here) at least caps.CRT_MIN apart, so their pads at least 0.29 apart (> part_gap); the product's own check
              and the geometry step clean.
    rail229   RAIL229: one VA ball (one via), three GND balls round it; two 0201 on VA with per_via rail 2 (per_via_free
              1, [cost] cap_share 100): both placed on VA's one via (on stubs, they cannot both touch it 0.29 apart),
              listed in totals.rail_shared, their two stubs at least caps.SHARE_ANGLE apart; with per_via rail 1 one
              placed, the other `via`.
    stub229   STUB229: VA (B2) and GND (B5) three pitches apart, nothing else of either net: their nearest via sites
              1.3 apart, an 0201's pads 0.8 end to end, so the pads' edges to the two vias' centres add up to 0.5 (a
              touching pad's edge stands 0.1 from its via's centre): placed, its stubs together (outside the pads) 0.4 -
              0.5 long; issue 232: stub_max is the reach (pad edge to via edge: 0.5 - 2 x 0.15 = 0.2 together needed),
              each within reach_supply 0.8 / reach_ground 1.3; with stub_max = { rail = 0.05, ground = 0.05 } not placed.
    multi229  MULTI229 (a 2 x 2 VA block): an 0603's candidates include pads over two and four VA via sites (by hand: an
              0603 pad 0.8 x 0.9 holds centres 0.65 apart, parts229.py `cover`); placed.
    ret229    RET229: a part between the signal ball SIG (signal = true) and VB (a plane net), no pad on ground: read with
              its return on VB ("ret"), placed on SIG's via and a VB via."""
    got = {}
    cp = '[caps]\npart_gap = 0.28\nangles = [0, 90]\npair = true\n'
    two = {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}

    def apart(K):
        """the least courtyard separation and pad gap of the placed parts"""
        cs = [(product.cap_box_of(r["crt"]), [product.cap_box(r[k]["box"]) for k in ("rail_pad", "gnd_pad")]) for r in K["placed"]]
        seps = [caps.box_sep(a[0], b[0]) for i, a in enumerate(cs) for b in cs[i + 1:]]
        gaps = [caps.box_dist(x, y) for i, a in enumerate(cs) for b in cs[i + 1:] for x in a[1] for y in b[1]]
        return (min(seps) if seps else None), (min(gaps) if gaps else None)
    d, code, prod, _ = run(root, "gap229", BLOCK, fan('refs = ["C1", "C2"]', caps_=cp + 'per_via = { rail = 1, ground = 2 }\n'), two, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    sep, gp_ = apart(K)
    if K["totals"]["placed"] != 2 or sep is None or sep < caps.CRT_MIN - 1e-9 or gp_ < 0.29 - 1e-6 or K["totals"].get("courtyards_overlap"):
        bad.append("gap229: placed %d, courtyards %s apart, pads %s (want 2, >= %g, >= 0.29, 0 overlaps)" % (K["totals"]["placed"], sep, gp_, caps.CRT_MIN))
    gc, gp, _ = geometry.run(d, quiet=True)
    if gc != 0 or gp["bga"]["U1"]["problems"]:
        bad.append("gap229: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
    got["gap229"] = "2 placed, courtyards %.3f apart, pads %.3f" % (sep or -1, gp_ or -1)
    # issue 232: two parts on one supply via need supply stubs; the 15 cheapest per site (cands_max 60 over four
    # sites) all touch, so this case keeps 120
    share = 'per_via = { rail = 2, ground = 2 }\nper_via_free = { rail = 1, ground = 2 }\ncands_max = 120\n'
    for name, pv, want in (("rail229", share, 2), ("rail229one", 'per_via = { rail = 1, ground = 2 }\n', 1)):
        d, code, prod, _ = run(root, name, RAIL229, fan('refs = ["C1", "C2"]', caps_=cp + pv, cost="[cost]\ncap_share = 100.0\n"),
                               two, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        T = K["totals"]
        if T["placed"] != want:
            bad.append("%s: placed %d (want %d): %s" % (name, T["placed"], want, K["not"]))
            continue
        if want == 2:
            sep, gp_ = apart(K)
            st = [r["rail_pad"]["path"] for r in K["placed"]]
            ang = None
            if all(st):
                va = [(p[-2][0] - p[-1][0], p[-2][1] - p[-1][1]) for p in st]
                ang = math.degrees(math.acos(max(-1.0, min(1.0, (va[0][0] * va[1][0] + va[0][1] * va[1][1]) / math.hypot(*va[0]) / math.hypot(*va[1])))))
            if T.get("rail_shared") != [["C1", "C2"]] or sep < caps.CRT_MIN - 1e-9 or (ang is not None and ang < caps.SHARE_ANGLE - 1e-6):
                bad.append("rail229: rail_shared %s, courtyards %.3f apart, stubs at %s degrees (want [C1, C2], >= %g, >= %g)" % (
                    T.get("rail_shared"), sep, ang, caps.CRT_MIN, caps.SHARE_ANGLE))
            gc, gp, _ = geometry.run(d, quiet=True)
            if gc != 0 or gp["bga"]["U1"]["problems"]:
                bad.append("rail229: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
            got["rail229"] = "both on one VA via (%s / %s, stubs at %s degrees), courtyards %.3f apart" % (
                K["placed"][0]["rail_pad"]["kind"], K["placed"][1]["rail_pad"]["kind"], "%.0f" % ang if ang is not None else "-", sep)
        elif [r["why"] for r in K["not"]] not in (["via"], ["site"]):    # its own via full, or no other VA via
            bad.append("rail229one: not %s (want via or site)" % K["not"])
    one = {"C1": ("0201", "VA", "GND")}
    for name, extra, want in (("stub229", "", 1), ("stub229short", "stub_max = { rail = 0.05, ground = 0.05 }\n", 0)):
        d, code, prod, _ = run(root, name, STUB229, fan(caps_=cp + extra), one, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        if K["totals"]["placed"] != want:
            bad.append("%s: placed %d (want %d): %s" % (name, K["totals"]["placed"], want, K["not"]))
            continue
        if want:
            r = K["placed"][0]
            outs = [r[k]["len"] for k in ("rail_pad", "gnd_pad") if r[k]["kind"] == "stub"]
            rch = [r[k].get("reach", 0.0) for k in ("rail_pad", "gnd_pad")]
            if not outs or rch[0] > 0.8 + 1e-6 or rch[1] > 1.3 + 1e-6 or not 0.4 - 1e-6 <= sum(outs) <= 0.5 + 1e-6:
                bad.append("stub229: %s / %s stubs %s, reach %s (want reach <= 0.8 / 1.3, stubs together 0.4 - 0.5)" % (
                    r["rail_pad"]["kind"], r["gnd_pad"]["kind"], outs, rch))
            gc, gp, _ = geometry.run(d, quiet=True)
            if gc != 0 or gp["bga"]["U1"]["problems"]:
                bad.append("stub229: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
            got["stub229"] = "%s %s / %s %s" % (r["rail_pad"]["kind"], r["rail_pad"]["len"], r["gnd_pad"]["kind"], r["gnd_pad"]["len"])
    d, code, prod, _ = run(root, "multi229", MULTI229, fan(caps_=cp), {"C1": ("0603", "VA", "GND")}, bad, (0, 1))
    P_ = data.load(d)
    C_ = caps.build(P_, P_.bgas["U1"])
    cov = sorted({len(r["covers"]) for r in C_.cands if r.get("covers")})
    K = prod["bga"]["U1"]["capacitors"]
    if cov[-1:] != [4] or 2 not in cov or K["totals"]["placed"] != 1:
        bad.append("multi229: candidates over %s VA sites, placed %d (want 2 and 4, 1)" % (cov, K["totals"]["placed"]))
    got["multi229"] = "candidates over %s sites; placed %s %s" % (cov, K["placed"][0]["rail_pad"]["kind"] if K["placed"] else "-",
                                                                   len(K["placed"][0].get("covers") or []) if K["placed"] else "-")
    d, code, prod, _ = run(root, "ret229", RET229, fan('refs = ["C1"]\nsignal = true', caps_=cp), {"C1": ("0201", "SIG", "VB")}, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    r = K["placed"][0] if K["placed"] else {}
    if K["totals"]["placed"] != 1 or not r.get("ret") or r["gnd_pad"]["net"] != "VB":
        bad.append("ret229: placed %d, ret %s, return net %s (want 1, true, VB)" % (K["totals"]["placed"], r.get("ret"), r.get("gnd_pad", {}).get("net")))
    got["ret229"] = "placed on %s / %s" % (r.get("rail_pad", {}).get("site"), r.get("gnd_pad", {}).get("site"))
    return got


DIAG232 = """
A S1 S2  S3  S4
B S5 VA  S6  S7
C S8 S9  GND S10
D S11 S12 S13 S14
"""
SHARE232 = """
A S1 S2 S3  S4 S5
B S6 VA GND VA S7
C S8 S9 S10 S11 S12
"""
ROW232 = """
A - -  - -   -
B - VA - GND -
C - VA - GND -
D - VA - GND -
E - -  - -   -
"""


def synthetic232(root, bad):
    """Issue 232 ([caps] part_gap: the parts in two steps, parts.py; --only232 runs these alone). The hand cases:
    diag232   (case 1) DIAG232, VB reserved on every VA / GND corner but VA's NW (1,1) and the shared (2,2): VA takes
              (1,1), GND (2,2), diagonal neighbours 0.9192 apart; one 0201 is placed at 45 degrees with both pads
              touching their vias (parts232.py `diag` has the numbers: pad edges to via centres 0.1192 together, under
              via_r - OVERLAP each, so no stub, reach 0 / 0), no feedback row, not moved; geometry clean.
    share232  (case 2) SHARE232, VB reserved so that VA B2 has (1,2), GND (2,2), VA B4 (3,2) in one row 0.65 apart: two
              0201 on the two VA vias share the one GND via (per_via ground 3): both placed, the GND via under two
              parts, courtyards at least CRT_MIN apart, product and geometry clean.
    row232    (case 3) ROW232 (VA and GND in ring 2: no outward sites) with VB on their outer corners: VA vias at (2, j),
              GND at (3, j), j = 1..4; three parts of a
              footprint like the 0201 with a courtyard 0.67 high (0.02 more than the 0.65 pitch: stacked on the grid
              they overlap 0.02), reach 0.2 / 0.2, no 45 degrees: all three placed, at most two moved, each by less
              than the nudge, only in y (step 2 keeps their x); with nudge = 0 two placed, the third not.
    corner232 (case 5) STUB229 (VA B2, GND B5 three pitches apart), reach 0.3 / 0.3: only VA's east corners reach a GND
              via (1.3 apart; the west ones 1.95), so the part is placed with VA's via on column 2; the same board
              without the part is solved too and its VA site reported (the placing model moves it when that one is west).
    room232   (case 6) as `pinned`: VA's only open site is the site the signal ball A2 is pinned to: not placed, `site`,
              the text naming A2 (its via fixed there)."""
    got = {}
    cp = '[caps]\npart_gap = 0.28\nangles = [0, 90]\nper_via = { rail = 1, ground = 3 }\n'
    one = {"C1": ("0201", "VA", "GND")}

    def res(nc, nr, net, sites):
        return "".join(reserve(net, site_xy(i, j, nc, nr)) for i, j in sites)

    def clean(name, d):
        gc, gp, _ = geometry.run(d, quiet=True)
        if gc != 0 or gp["bga"]["U1"]["problems"]:
            bad.append("%s: geometry exit %d %s" % (name, gc, gp["bga"]["U1"]["problems"][:3]))
    # case 1
    d, code, prod, _ = run(root, "diag232", DIAG232, fan(caps_=cp, bga=res(4, 4, "VB", ((2, 1), (1, 2), (3, 2), (2, 3), (3, 3)))), one, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    r = K["placed"][0] if K["placed"] else {}
    fb = (K.get("two_step") or {}).get("feedback") or {}
    if K["totals"]["placed"] != 1 or r["theta"] % 90 == 0 or [r["rail_pad"]["kind"], r["gnd_pad"]["kind"]] != ["touch", "touch"] \
            or r["stub"] or fb.get("rows") or r.get("moved"):
        bad.append("diag232: placed %d, theta %s, kinds %s, stub %s, feedback %s, moved %s (want 1, 45, touch / touch, 0, none, 0)" % (
            K["totals"]["placed"], r.get("theta"), [r.get("rail_pad", {}).get("kind"), r.get("gnd_pad", {}).get("kind")], r.get("stub"), fb,
            r.get("moved")))
    else:
        clean("diag232", d)
    got["diag232"] = "theta %s, %s / %s, stub %s" % (r.get("theta"), r.get("rail_pad", {}).get("kind"), r.get("gnd_pad", {}).get("kind"), r.get("stub"))
    # case 2
    two = {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}
    d, code, prod, _ = run(root, "share232", SHARE232, fan('refs = ["C1", "C2"]', caps_=cp,
                                                           bga=res(5, 3, "VB", ((1, 1), (2, 1), (3, 1), (4, 1), (4, 2)))), two, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    gs = collections.Counter(tuple(r["gnd_pad"]["site"]) for r in K["placed"])
    cs = [product.cap_box_of(r["crt"]) for r in K["placed"]]
    sep = caps.box_sep(cs[0], cs[1]) if len(cs) == 2 else None
    if K["totals"]["placed"] != 2 or max(gs.values()) != 2 or sep < caps.CRT_MIN - 1e-9:
        bad.append("share232: placed %d, ground vias %s, courtyards %s apart (want 2, one under 2, >= %g)" % (K["totals"]["placed"], dict(gs), sep, caps.CRT_MIN))
    else:
        clean("share232", d)
    got["share232"] = "%d placed on ground via %s, courtyards %.3f apart" % (K["totals"]["placed"], sorted(gs), sep if sep is not None else -1)
    # case 3
    syn.FOOT["0201t"] = dict(syn.FOOT["0201"], court=(0.545, 0.335))
    three = {"C%d" % k: ("0201t", "VA", "GND") for k in (1, 2, 3)}
    side = [(1, j) for j in range(1, 5)] + [(4, j) for j in range(1, 5)]
    cp3 = cp + "reach_supply = 0.2\nreach_ground = 0.2\ndiagonal_sites = false\n"
    for name, extra, want in (("row232", "", 3), ("row232n0", "nudge = 0.0\n", 2)):
        d, code, prod, _ = run(root, name, ROW232, fan('refs = ["C1", "C2", "C3"]', caps_=cp3 + extra, bga=res(5, 5, "VB", side)), three, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        mv = [r.get("moved", 0.0) for r in K["placed"]]
        xs = {r.get("move", [0.0, 0.0])[0] for r in K["placed"]}
        nud = (K.get("two_step") or {}).get("options", {}).get("nudge")
        if K["totals"]["placed"] != want or sum(1 for m in mv if m > 1e-6) > 2 or (mv and max(mv) >= (nud or 0) + 1e-9 and want == 3) \
                or (want == 3 and xs != {0.0}):
            bad.append("%s: placed %d, moved %s (nudge %s), x moves %s (want %d, at most two moved, each < nudge, none in x)" % (
                name, K["totals"]["placed"], mv, nud, sorted(xs), want))
        elif want == 3:
            clean(name, d)
        got[name] = "%d placed, moved %s" % (K["totals"]["placed"], sorted(round(m, 4) for m in mv))
    syn.FOOT.pop("0201t", None)
    # case 5
    cp5 = cp + "reach_supply = 0.3\nreach_ground = 0.3\n"
    d0, code0, prod0, _ = run(root, "corner232base", STUB229, "[solve]\ntime = 60\n[bga.U1]\n", {}, bad, (0, 1))
    base_site = (prod0["bga"]["U1"]["balls"].get("B2") or {}).get("via", {}) or {}
    d, code, prod, _ = run(root, "corner232", STUB229, fan(caps_=cp5), one, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    r = K["placed"][0] if K["placed"] else {}
    if K["totals"]["placed"] != 1 or r["rail_pad"]["site"][0] != 2:
        bad.append("corner232: placed %d, VA site %s (want 1, column 2)" % (K["totals"]["placed"], r.get("rail_pad", {}).get("site")))
    got["corner232"] = "VA via without the part %s, with it %s" % (base_site.get("site"), r.get("rail_pad", {}).get("site"))
    # case 6
    res6 = "".join(reserve("VB", site_xy(i, j, 4, 3)) for i, j in ((1, 1), (1, 2), (2, 2)))
    pin = '\n[[pin]]\nbga = "U1"\nballs = ["A2"]\nsite = "SE"\nlayer = "L4"\n'
    d, code, prod, _ = run(root, "room232", SMALL, fan(caps_=cp, bga=res6) + pin, one, bad, (0, 1))
    K = prod["bga"]["U1"]["capacitors"]
    n = K["not"][0] if K["not"] else {}
    if K["totals"]["placed"] or n.get("why") != "site" or "A2" not in n.get("text", ""):
        bad.append("room232: %s (want not placed, site, naming A2)" % K["not"])
    got["room232"] = n.get("text")
    return got


MAP295 = """
A GND  S1  S2  .  .  .  S3  S4  S37
B S5   S6  VA  .  .  .  VA  S7  S8
C S9   S10 S11 .  .  .  S12 S13 S14
D DQ_P DQ_N VA .  .  .  VA  S15 S16
E S17  S18 S19 .  .  .  S20 S21 S22
F S23  S24 VA  .  .  .  VA  S25 S26
G S27  S28 S29 .  .  .  S30 S31 S32
H S38  S33 S34 .  .  .  S35 S36 GND
"""
BOARD295 = syn.BOARD + '[[pairs.group]]\nname = "dqs"\nbases = ["DQ"]\nskew = 0.1\n'


def synthetic295(root, bad):
    """Issue 295 ([[cap]] ground = "own"; --only295 runs these alone). MAP295, DRAM-like at 0.8 mm: two blocks of three
    columns with three empty columns between, six VA balls on the blocks' inner columns, ground only at the corners A1
    and H9, the pair DQ (D1 / D2) pinned to L4, the parts' layer; the blocks' inner corner sites (columns 3 and 6 of the
    lattice) reserved for VB, so a VA via stands on its ball's outer corners; six 0402 VA - GND, part_gap 0.28, reach
    0.3 / 0.3, per_via ground 2.
    own0      without the key: 2 of 6 placed (the two that reach A1 / H9), 4 not (the pair's ball D2 in the way: issue
              299), 40 / 40 out, DQ a unit.
    own295    ground = "own": 6 of 6 placed, at least one ground pad on a via of its own in the empty columns (lattice
              columns 4, 5), each own via under a part and no ball's, 40 / 40 out, DQ a unit; product check and geometry
              clean, the geometry drawing every own via (role "part").
    ownbad    ground = "plane": refused naming ground."""
    got = {}
    res = "".join(reserve("VB", ((i - 4.5) * 0.8, (j - 4) * 0.8)) for i in (3, 6) for j in range(9))
    cp = '[caps]\npart_gap = 0.28\nangles = [0, 90]\nper_via = { rail = 1, ground = 2 }\nreach_supply = 0.3\nreach_ground = 0.3\n'
    pin = '\n[[pin]]\nbga = "U1"\nnets = ["DQ_?"]\nlayer = "L4"\n'
    six = {"C%d" % k: ("0402", "VA", "GND") for k in range(1, 7)}
    for name, key, want in (("own0", "", 2), ("own295", 'ground = "own"', 6)):
        d = syn.folder(root, name, MAP295, fan('refs = ["C*"]\n' + key, caps_=cp, bga=res) + pin, six, board=BOARD295, pitch=0.8)
        code, prod, problems = assign.run(d, quiet=True)
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        ov = D.get("own_vias") or []
        unit = [p["unit"] for p in D["pairs"]]
        mid = [v["site"] for v in ov if v["site"][0] in (4, 5)]
        if problems:
            bad.append("%s: product check %s" % (name, problems[:3]))
        if K["totals"]["placed"] != want or D["totals"]["left"] or unit != [True] or (key and not mid) or (not key and ov) \
                or (not key and any("D2" not in (r.get("frozen_by") or {}) for r in K["not"])):
            bad.append("%s: placed %d (want %d), not %s, left %d, pair unit %s, own vias %s (in the empty columns %s)" % (
                name, K["totals"]["placed"], want, [(r["ref"], r["why"]) for r in K["not"]], D["totals"]["left"], unit,
                [v["site"] for v in ov], mid))
        if key:
            if any(not v["refs"] for v in ov) or K["totals"].get("own_ground") != sum(len(v["refs"]) for v in ov):
                bad.append("%s: own vias %s, ground pads on them %s" % (name, ov, K["totals"].get("own_ground")))
            gc, gp, _ = geometry.run(d, quiet=True)
            parts_v = sorted(v["site"] for v in gp["bga"]["U1"]["vias"] if v["role"] == "part")
            if gc != 0 or gp["bga"]["U1"]["problems"] or parts_v != sorted(v["site"] for v in ov):
                bad.append("%s: geometry exit %d %s, own vias drawn %s" % (name, gc, gp["bga"]["U1"]["problems"][:3], parts_v))
        got[name] = "%d / 6 placed, %d / %d out, DQ %s, own vias %d (%d in the empty columns)" % (
            K["totals"]["placed"], D["totals"]["out"], D["totals"]["out"] + D["totals"]["left"], "unit" if unit == [True] else "split",
            len(ov), len(mid))
    d = syn.folder(root, "ownbad", MAP295, fan('refs = ["C*"]\nground = "plane"', caps_=cp, bga=res) + pin, six, board=BOARD295, pitch=0.8)
    try:
        data.load(d)
        bad.append("ownbad: not refused")
    except data.FanError as e:
        if "ground" not in str(e):
            bad.append("ownbad: refused without naming ground: %s" % e)
    return got


def parts232(bad):
    """Issue 232: parts232.py (case 1's numbers, the stubs, case 4's feedback, an LP with no solution)."""
    import subprocess
    from Tools.KiCadDesignTools.core import paths
    r = subprocess.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_caps.parts232"], cwd=paths.REPO,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        y = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        bad.append("parts232: no result (exit %s) %s" % (r.returncode, (r.stdout + r.stderr)[-400:]))
        return None
    if y["diag"] != {"kinds": ["touch", "touch"], "edge_to_centre": 0.1192, "reach": [0.0, 0.0], "stub": 0.0}:
        bad.append("parts232 diag: %s (want touch / touch, 0.1192, reach 0 / 0, stub 0)" % y["diag"])
    want_st = {"axis": (1, [0.0]), "diag": (1, [45.0]), "bent": (2, [0.0, 45.0])}
    for k, (n, ang) in want_st.items():
        s = y["stub"][k]
        if s["kind"] != "stub" or s["pieces"] != n or s["angles"] != ang or not s["start_in"] or not s["shortest_ok"]:
            bad.append("parts232 stub %s: %s (want %d piece(s) at %s, from inside the pad, none short)" % (k, s, n, ang))
    f = y["feed"]
    if f["chosen"] != ["a2", "b1"] or f["rounds"] != 1 or not f["clean"]:
        bad.append("parts232 feed: %s (want a2 + b1 after one round, clean)" % f)
    inf = y["infeas"]
    if inf["0.01"]["bad"] != [[1, 2]] or inf["0.05"]["bad"] or inf["0.05"]["moved"] != [0.0, 0.0415, 0.0415]:
        bad.append("parts232 infeas: %s (want [[1, 2]] at 0.01; clean at 0.05, moved 0 / 0.0415 / 0.0415)" % inf)
    nb = y.get("neighbours") or {}                           # back-off neighbours: the banned part back only when B may move
    want_nb = {"near": {"placed": 3, "near": {"free": 1, "held": 1, "placed": 3, "kept": "near"},
                        "moved": [["A", None, [1.0, 0.0]], ["B", [1.3, 0.0], [2.6, 0.0]]]},
               "near1": {"placed": 2, "near": None, "moved": []},
               "tie": {"placed": 3, "near": {"free": 1, "held": 1, "placed": 3, "kept": "near"}, "moved": [["A", None, [-1.0, 0.0]]]}}
    if nb != want_nb:
        bad.append("parts232 neighbours: %s (want %s)" % (nb, want_nb))
    return "case 1 %s / %s, edges to via centres %s, stub %s; feedback %s after %d round; no LP solution: %s; back-off neighbours " \
           "near %s / near at 1 pitch %s / tie %s parts" % (
        y["diag"]["kinds"][0], y["diag"]["kinds"][1], y["diag"]["edge_to_centre"], y["diag"]["stub"], "+".join(f["chosen"]), f["rounds"],
        inf["0.01"]["bad"], *[nb.get(k, {}).get("placed") for k in ("near", "near1", "tie")])


def parts229(bad):
    """Issue 229: parts229.py (the exact model and the pieces by hand; in the solver's Python: numpy)."""
    import subprocess
    from Tools.KiCadDesignTools.core import paths
    r = subprocess.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_caps.parts229"], cwd=paths.REPO,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        y = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        bad.append("parts229: no result (exit %s) %s" % (r.returncode, (r.stdout + r.stderr)[-400:]))
        return None
    want_clash = {"y0.27": True, "y0.29": True, "y0.2905": True, "y0.292": False, "y0.40": False, "x0.30": False,
                  "stub0.05": True, "stub0.12": False, "angle90": True, "angle180": False}
    got_clash = y["clash"]
    if got_clash != want_clash or y["rows"] != want_clash:
        bad.append("parts229 clash: %s, rows %s (want %s for both)" % (y["clash"], y["rows"], want_clash))
    if y["cover"] != {"0603": [True, True], "0402": [False, False]}:
        bad.append("parts229 cover: %s (want 0603 two and four, 0402 none)" % y["cover"])
    if y["pieces"] != {"pieces": 2, "need": 4, "joined": True, "cut": False}:
        bad.append("parts229 pieces: %s (want 2 pieces, 4 vias, joined, one piece cut: not)" % y["pieces"])
    return "clash %s (the rows the same); cover %s; two pieces joined, one cut found" % (
        " ".join("%s %s" % (k, "yes" if v else "no") for k, v in sorted(got_clash.items())), y["cover"])


def synthetic216b(root, bad):
    """Issue 216, second part. weight: SMALL (one VA ball, so one VA via, per_via rail 1) with an 0603 and two 0201 on
    VA: one part fits; with [caps] weight = { "0603" = 2 } it is the 0603, the report's count plain (1). yield: PADMAP's
    block with its east edge 0.1 from the GND vias' column (padnear), yield = true: the parts may stand with their VA
    pad on the block and their GND pad cutting into it (without yield no position on the block is left, padnear); the
    block cut back is one piece joining its VA vias and pads at caps.YIELD_WIDTH, the product's and the geometry
    step's checks clean, its cuts reported."""
    got = {}
    cp = '[caps]\ngap = 0.15\nangles = [0, 90]\nper_via = { rail = 1, ground = 1 }\n'
    parts = {"C1": ("0603", "VA", "GND"), "C2": ("0201", "VA", "GND"), "C3": ("0201", "VA", "GND")}
    for name, extra in (("weight0", ""), ("weight", 'weight = { "0603" = 2 }\n')):
        d, code, prod, _ = run(root, name, SMALL, fan('refs = ["C*"]', caps_=cp + extra), parts, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        refs = [r["ref"] for r in K["placed"]]
        if name == "weight" and (refs != ["C1"] or K["totals"]["placed"] != 1):
            bad.append("weight: placed %s (want the 0603 C1 alone, the count 1)" % refs)
        got[name] = " ".join(refs)
    blk = ('layers = ["L4"]\n[[bga.U1.block]]\nnet = "VA"\nlayer = "L4"\nrect = [-1.2, -0.55, -0.1, 0.55]\nmargin = 0.05\nvias = 1\n'
           'yield = true\n')
    d, code, prod, _ = run(root, "yield", PADMAP, fan('refs = ["C1", "C2"]', caps_=cp, bga=blk),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad, (0, 1))
    D = prod["bga"]["U1"]
    K = D["capacitors"]
    on = [r["ref"] for r in K["placed"] if r["rail_pad"]["kind"] == "block"]
    y = next((pb.get("yield") for pb in K.get("pad_blocks", []) if pb["net"] == "VA"), None)
    if K["totals"]["placed"] != 2 or not on or D["totals"]["left"] or not y or not y["joined"] or y["after"] >= y["area"] or not y["cuts"]:
        bad.append("yield: placed %d, on the block %s, left %d, yield %s (want 2, some, 0, joined and cut back)" % (
            K["totals"]["placed"], on, D["totals"]["left"], {k: v for k, v in (y or {}).items() if k != "cuts"}))
    gc, gp, _ = geometry.run(d, quiet=True)
    if gc != 0 or gp["bga"]["U1"]["problems"]:
        bad.append("yield: geometry exit %d %s" % (gc, gp["bga"]["U1"]["problems"][:3]))
    got["yield"] = "%d placed, %s on the block, %.2f -> %.2f mm2, %d cuts, joined at %.2f (%.2f wanted)" % (
        K["totals"]["placed"], " ".join(on) or "none", y["area"], y["after"], len(y["cuts"]), y["width"], y["need"]) if y else "-"
    try:
        data.load(syn.folder(root, "yieldbad", SMALL, fan(caps_=cp, bga='[[bga.U1.block]]\nnet = "VA"\nrect = [-1, -1, 1, 1]\nyield = true\n'),
                             {"C1": ("0201", "VA", "GND")}))
        bad.append("yieldbad: yield on a block that is no pad block not refused")
    except data.FanError as e:
        if "yield" not in str(e):
            bad.append("yieldbad: refused without naming yield: %s" % e)
    return got


def synthetic186b(root, bad):
    """Issue 186, second round: the back-off ("local") on the `ball` arrays (FIVE): SX's one open via site is the one
    the row capacitor needs. Issue 220: the placing model keeps SX's site from the start, so no culprit round: the part
    stands west (local1, a ground ball west) or is not placed, `room` naming SX's via (localgone); before issue 220 one
    culprit was banned and every candidate before it gave way. SX pinned to L4, the capacitors' layer:
    its exit is kept from the start (localpin / localpingone, no round). Issue 299: SX's track and via are frozen before
    the parts' candidates are made, so in all three the candidates on them are never made: `site`, SX's ball C3 among
    those in the way ("frozen_by"), and _pinned_exits ("keep_exit") finds none left to take out. (Issue 259: the "path" back-off went, with its
    cases path1 / pathgone, the same as local1 / localgone; pathpin / pathpingone run on "local" as localpin /
    localpingone.)"""
    got = {}
    res = "".join(reserve("VB", site_xy(i, j, 5, 5)) for i, j in ((3, 2), (2, 3), (3, 3)))
    cp = '[caps]\nstub_max = 0.3\nsignal_rings = 1\nrounds = 12\n'
    pin_site = ""                                            # SX not pinned: [bga.U1] layers = ["L4"] sends it down
    pin_layer = '\n[[pin]]\nbga = "U1"\nballs = ["C3"]\nlayer = "L4"\n'
    local = '[caps]\nstub_max = 0.3\nsignal_rings = 1\n'
    for name, g2, pin, cpx in (("localpin", "GND", pin_layer, cp), ("localpingone", "-", pin_layer, cp),
                               ("local1", "GND", pin_site, local), ("localgone", "-", pin_site, local)):
        bga = ('layers = ["L4"]\n' if not pin else "") + res
        d, code, prod, _ = run(root, name, FIVE % g2, fan(caps_=cpx, bga=bga) + pin, {"C1": ("0201", "VA", "GND")}, bad, (0, 1))
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        sx_out = bool(D["balls"]["C3"]["layer"])
        culprits = [r for r in K["rounds"] if r.get("culprit")]
        n = K["not"][0] if K["not"] else {}
        if not sx_out or D["totals"]["out"] < K["baseline"]["out"]:
            bad.append("%s: SX out %s, %d out (without capacitors %d)" % (name, sx_out, D["totals"]["out"], K["baseline"]["out"]))
        if name == "local1" and (K["totals"]["placed"] != 1 or culprits):
            bad.append("%s: placed %d, rounds %s (want placed, no culprit round)" % (name, K["totals"]["placed"], K["rounds"]))
        if name == "localgone" and (K["totals"]["placed"] or n.get("why") != "site" or "C3" not in (n.get("frozen_by") or {}) or culprits):
            bad.append("%s: %s, rounds %s (want not placed, site, C3 in the way, no culprit round)" % (name, K["not"], K["rounds"]))
        if name == "localpin" and (K["totals"]["placed"] != 1 or culprits):
            bad.append("localpin: placed %d, culprit rounds %d (want placed, no round)" % (K["totals"]["placed"], len(culprits)))
        if name == "localpingone" and (K["totals"]["placed"] or n.get("why") != "site" or "C3" not in (n.get("frozen_by") or {})):
            bad.append("localpingone: %s (want site naming C3)" % K["not"])
        got[name] = ("culprit %s, %d tests" % (culprits[0]["culprit"], culprits[0]["tests"]) if culprits else "no round") + \
            (", not placed: %s %s" % (n.get("why"), n.get("text")) if n else ", placed")
    # cap_share: per_via rail = 2 with one free and [cost] cap_share: two parts on two VA vias where two are there (BLOCK)
    cp = '[caps]\nstub_max = 1.5\nper_via = { rail = 2, ground = 2 }\nper_via_free = { rail = 1, ground = 2 }\n'
    for name, rows, want in (("noshare", BLOCK, 2),):        # a case where two must share: not found on a small array (two
                                                             # 0201 on one via overlap or close each other's sites)
        d, code, prod, _ = run(root, name, rows, fan('refs = ["C1", "C2"]', caps_=cp, cost="[cost]\ncap_share = 100\n"),
                               {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad, (0, 1))
        K = prod["bga"]["U1"]["capacitors"]
        sites = {tuple(r["rail_pad"]["site"]) for r in K["placed"]}
        if K["totals"]["placed"] != 2 or len(sites) != want:
            bad.append("%s: placed %d on %d rail vias (want 2 on %d)" % (name, K["totals"]["placed"], len(sites), want))
        got[name] = "2 on %d rail via(s)" % len(sites)
    return got


ROW220 = """
A -  -   -   -   -   -
B -  VA  -   GND -   -
C -  VA  SX  GND -   -
D -  VA  VO  GND -   -
E -  -   -   -   -   -
"""
BOARD220 = syn.BOARD.replace('roles = ["signal", "ground", "power", "signal"]', 'roles = ["signal", "signal", "ground", "signal"]')


def synthetic220(root, bad, diag=False):
    """Issue 220 (--only220 runs these alone): ROW220, three 0201 on VA - GND (L4, the back); SX (C3) pinned to L2, an
    inner layer, so it leaves by a via (four sites); VO (D3) via-only with two sites left ((2, 3), (3, 3); the other two
    reserved for VB), both of them SX's too. The count without parts gives both a via. Before issue 220 the placing
    model put all three parts down, two of them on the sites of SX and VO, and the back-off took two away (3 -> 1, gave
    way to D3 and C3); now the placing model keeps a site for each: both out, the parts placed are what is left after
    the back-off (it removes none: one round, no culprit), never fewer balls out than without parts. wayout45 (diag):
    the same with [caps] diagonal for the 0201: no fewer parts than without, the record says which result was kept;
    diagonal for an 0603 or a turn on the axes refused."""
    got = {}
    res = "".join(reserve("VB", site_xy(i, j, 6, 5)) for i, j in ((2, 4), (3, 4)))
    pin = '\n[[pin]]\nbga = "U1"\nballs = ["C3"]\nlayer = "L2"\n'
    parts = {"C%d" % i: ("0201", "VA", "GND") for i in range(1, 4)}
    cp = '[caps]\ngap = 0.15\nstub_max = 0.5\nangles = [0, 90]\nper_via = { rail = 1, ground = 2 }\n'
    bga = 'layers = ["L1", "L2", "L4"]\n' + res + '[[bga.U1.via_only]]\nnets = ["VO"]\n'
    cases = [("wayout", cp)]
    if diag:
        cases.append(("wayout45", cp + 'diagonal = { angles = [45, 135], packages = ["0201"] }\n'))
    for name, cpx in cases:
        d = syn.folder(root, name, ROW220, fan('refs = ["C*"]', caps_=cpx, bga=bga) + pin, parts, board=BOARD220)
        code, prod, problems = assign.run(d, quiet=True)
        if problems:
            bad.append("%s: product check %s" % (name, problems))
        D = prod["bga"]["U1"]
        K = D["capacitors"]
        out = {n: bool(D["balls"][n]["layer"] or (D["balls"][n].get("via") and D["balls"][n].get("kind") == "via")) for n in ("C3", "D3")}
        r0 = K["rounds"][0]
        culprits = [r for r in K["rounds"] if r.get("culprit") or r.get("round") == "give"]
        if not all(out.values()) or D["totals"]["out"] < K["baseline"]["out"] or r0["placed"] != K["totals"]["placed"] or culprits:
            bad.append("%s: SX / VO out %s, %d out (without parts %d), placing model %d -> %d after the back-off, rounds %s (want both "
                       "out, the back-off removing none)" % (name, out, D["totals"]["out"], K["baseline"]["out"], r0["placed"],
                                                           K["totals"]["placed"], K["rounds"]))
        got[name] = {"placed": r0["placed"], "after": K["totals"]["placed"], "out": D["totals"]["out"], "of": K["baseline"]["out"],
                     "diag": K.get("diagonal")}
    if diag and "wayout45" in got and got["wayout45"]["after"] < got["wayout"]["after"]:
        bad.append("wayout45: %d parts with diagonal, %d without (want no fewer)" % (got["wayout45"]["after"], got["wayout"]["after"]))
    if diag and got.get("wayout45", {}).get("diag") is None:
        bad.append("wayout45: no capacitors.diagonal record")
    for name, val in (("diag0603", '{ angles = [45, 135], packages = ["0603"] }'), ("diag90", '{ angles = [90], packages = ["0201"] }')):
        try:                                                 # the data: an 0603 is never diagonal; a turn on the axes refused
            data.load(syn.folder(root, name, ROW220, fan('refs = ["C*"]', caps_=cp + "diagonal = %s\n" % val, bga=bga) + pin, parts,
                                 board=BOARD220))
            bad.append("%s: [caps] diagonal = %s not refused" % (name, val))
        except data.FanError as e:
            if "diagonal" not in str(e):
                bad.append("%s: refused without naming diagonal: %s" % (name, e))
    return got


TOUCH220 = """
A S1 GND S2  S3  S4
B S5 VA  GND S6  S7
C S8 S9  S10 S11 S12
"""


def synthetic220b(root, bad):
    """Issue 220, round 3 (--only220): TOUCH220, VA (B2) with one via site left, its NE corner s0 (the other three
    reserved for VB); a pad block of VA on L4 from 0.1 west to 0.35 east of s0 and 0.3 north and south of it (margin
    0.05), so a 0201's VA pad on the block always overlaps the via at s0; two 0201 VA - GND, [caps] per_via rail = 1.
    Such a pad is on that via (the fan-out check counts a pad whose copper overlaps a via as on it), so every block
    candidate lists s0 among its rail `touch` sites (caps._touch) and the placing model counts it there (version D:
    C40 on the VDD_GPU block over C41's rail via, two pads on one via). The product: at most one VA pad on the VA via
    (own via or copper overlapping). On this small array the old placing model did not put two parts there either
    (their pads would come nearer than [caps] gap): the candidates' lists are the part that fails without round 3."""
    res = "".join(reserve("VB", site_xy(i, j, 5, 3)) for i, j in ((1, 1), (1, 2), (2, 2)))
    x0, y0 = site_xy(2, 1, 5, 3)
    blk = ('[[bga.U1.block]]\nnet = "VA"\nlayer = "L4"\nrect = [%.4f, %.4f, %.4f, %.4f]\nmargin = 0.05\n'
           'vias = 1\n') % (x0 - 0.1, y0 - 0.3, x0 + 0.35, y0 + 0.3)
    cp = '[caps]\ngap = 0.15\nangles = [0, 90]\nper_via = { rail = 1, ground = 1 }\n'
    d, code, prod, _ = run(root, "touch", TOUCH220, fan('refs = ["C1", "C2"]', caps_=cp, bga='layers = ["L1", "L4"]\n' + res + blk),
                           {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, bad, (0, 1))
    if prod is None:
        bad.append("touch: no product (exit %s)" % code)
        return {"touch": None}
    P_ = data.load(d)
    C_ = caps.build(P_, P_.bgas["U1"])
    blk_c = [r for r in C_.cands if r["rail"]["site"] is None]
    miss = [r["pos"] for r in blk_c if (2, 1) not in [tuple(q) for q in (r.get("touch") or {}).get("rail", [])]]
    if not blk_c or miss:
        bad.append("touch: %d block candidates, without s0 among their touch sites %s (want some, none)" % (len(blk_c), miss))
    D = prod["bga"]["U1"]
    K = D["capacitors"]
    vias = [v for v in D["vias"] if v["net"] == "VA"]
    on = {}
    for v in vias:
        on[tuple(v["site"])] = [r["ref"] for r in K["placed"] if (r["rail_pad"].get("site") and tuple(r["rail_pad"]["site"]) == tuple(v["site"]))
                                or product.cap_box(r["rail_pad"]["box"]).dist(tuple(v["pos"])) < 0.15 - 1e-6]
    worst = max([len(x) for x in on.values()] or [0])
    if worst > 1 or not K["placed"]:
        bad.append("touch: VA pads per VA via %s, placed %s (want at most 1 per via, some placed)" % (
            on, [(r["ref"], r["rail_pad"]["kind"]) for r in K["placed"]]))
    return {"touch": "%d block candidates touching s0's via; %d placed (%s), VA pads on the VA via %d" % (
        len(blk_c), K["totals"]["placed"], " ".join("%s %s" % (r["ref"], r["rail_pad"]["kind"]) for r in K["placed"]), worst)}


def jam220(bad):
    """Issue 220, round 3: jam220.py (the path step's cell rounds by hand; in the solver's Python through core.heavy)."""
    import subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = None
    for _ in range(40):
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_caps.jam220"], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(30)
    said = heavy.decode(r.stdout or b"")
    try:
        y = json.loads(said.strip().splitlines()[-1])
    except Exception:
        bad.append("jam220: no result (exit %s) %s" % (r.returncode, said[-400:]))
        return None
    j, h = y["jam"], y["hard"]
    if j["through"][:1] != [3] or len(j["through"]) < 3 or j["through"][1] <= 0 or j["final"] != 0 or j["lost"] or j["jams"]:
        bad.append("jam220 jam: %s (want 3 tracks through X first, still > 0 after its first row, 0 at the end, none lost, "
                   "no cell left)" % j)
    if h["lost"] or not h["jams"] or not h["stuck"]:
        bad.append("jam220 hard: %s (want the ball kept, the cell listed stuck and left)" % h)
    return "jam: tracks through X per solve %s; hard: kept, left %s" % (j["through"], h["jams"])


def yield220(bad):
    """Issue 220 (B): yield220.py (the joint yield check by hand; in the solver's Python: numpy, scipy)."""
    import subprocess
    from Tools.KiCadDesignTools.core import paths
    r = subprocess.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_caps.yield220"], cwd=paths.REPO,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        y = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        bad.append("yield220: no result (exit %s) %s" % (r.returncode, (r.stdout + r.stderr)[-400:]))
        return None
    want = {"need": 2, "alone": {"n": True, "s": True, "far": True}, "meet_ns": True, "together_ns": False, "meet_nfar": False,
            "together_nfar": True, "judge_ns": False}
    if y != want:
        bad.append("yield220: %s (want %s)" % (y, want))
    return "north + south bites: each alone joined, together cut (%s); apart: not offered, joined" % ("a pair" if not y["together_ns"] else "?")


DRAM = os.path.join(HERE, "dram299")


def lowpin(root, bad):
    """Issues 299 / 310: the `ball` array with SX (C3) a low-priority ball pinned to via site (2, 2) (its NW corner), one
    0201 between VA and GND, 18 candidates of which 6 take or close that site.
      lowpin      a second ground ball at B1: the part stands west of VA, SX out by (2, 2), one round. The candidates
                  have to be made with the low-priority balls low: made while they are pads for level 1, the pinned site
                  counted for nothing, all 18 were there, the same two vias were taken by a pose that closes (2, 2), and
                  SX was left (exit 1).
      lowpingone  without it: not placed, `site`, naming C3; SX out."""
    res = "".join(reserve("VB", site_xy(i, j, 5, 5)) for i, j in ((3, 2), (2, 3), (3, 3)))
    pin = '\n[bga.U1.low]\nnets = ["SX"]\n[[pin]]\nbga = "U1"\nballs = ["C3"]\nsite = "NW"\nlayer = "L4"\n'
    out = []
    for name, g2 in (("lowpin", "GND"), ("lowpingone", "-")):
        d, code, prod, _ = run(root, name, FIVE % g2, fan(caps_="[caps]\nstub_max = 0.3\nsignal_rings = 1\n", bga=res) + pin,
                               {"C1": ("0201", "VA", "GND")}, bad)
        D = prod["bga"]["U1"]
        K, sx = D["capacitors"], D["balls"]["C3"]
        n = K["not"][0] if K["not"] else {}
        if not sx["layer"] or list((sx["via"] or {}).get("site") or ()) != [2, 2]:
            bad.append("%s: SX %s by %s (want out by its pinned site (2, 2))" % (name, sx["layer"], sx["via"]))
        if name == "lowpin" and (K["totals"]["placed"] != 1 or len(K["rounds"]) != 1):
            bad.append("lowpin: %d placed after %d rounds (want 1 in the first)" % (K["totals"]["placed"], len(K["rounds"])))
        if name == "lowpingone" and (K["totals"]["placed"] or n.get("why") != "site" or "C3" not in n.get("text", "")):
            bad.append("lowpingone: %s (want not placed, site, naming C3)" % K["not"])
        out.append("%s %s, SX %s" % (name, n.get("why") or "placed", sx["layer"]))
    return "; ".join(out)


def dram299(root, bad):
    """Issue 299 (the high-priority signals solved and laid first, frozen; the parts and the supply / ground vias in
    what is left) on dram299/ (a DRAM-like BGA: 0.8 mm, 9 x 16 with three empty middle columns, supply and ground
    interleaved, no low-priority balls, no [[plane]] entry, nine back-side parts on L6; board.toml says where it comes
    from; issue 294's dram294, whose joint solve split two of its three pairs): level 1 laid with its three pairs as
    units and nothing lost (the record's levels.1.paths), every pair a unit in the product, every ball out, all nine
    parts placed, no cell the paths could not draw, the product check clean, exit 0."""
    d = os.path.join(root, "dram299")
    shutil.copytree(DRAM, d)
    code, prod, problems = assign.run(d, quiet=True)
    D = prod["bga"]["U1"]
    K = D["capacitors"]
    p1 = ((D.get("levels") or {}).get("1") or {}).get("paths") or {}
    if code != 0 or problems:
        bad.append("dram299: assign exit %d, product check %s" % (code, problems[:5]))
    split = [r["pair"] for r in D["pairs"] if not r["unit"]]
    if split or D["lost"] or D["totals"]["left"] or D["no_via"] or D.get("cells"):
        bad.append("dram299: pairs split %s, lost %s, left %d, no via %s, cells %s" % (split, D["lost"], D["totals"]["left"], D["no_via"], D.get("cells")))
    if p1.get("units") != 3 or p1.get("lost") or p1.get("crossings"):
        bad.append("dram299: level 1's paths %s (want 3 units, nothing lost or crossed)" % p1)
    if len(K["placed"]) != 9:
        bad.append("dram299: %d of 9 parts placed (%s)" % (len(K["placed"]), [(r["ref"], r["why"], r["text"]) for r in K["not"]]))
    return "level 1 %s units, %d / 3 pairs units, %d / 9 parts, vias %d" % (
        p1.get("units"), sum(1 for r in D["pairs"] if r["unit"]), len(K["placed"]), D["totals"]["vias"])


def rk3568(bad, full, store):
    """The stored product against the problem; --full: solved again."""
    P = data.load(RK)
    path = os.path.join(RK, "expect.json")
    if full:
        tmp = tempfile.mkdtemp(prefix="fanout_caps_rk_")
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
    D = prod["bga"]["U1"]
    K = D["capacitors"]
    T = K["totals"]
    npath = os.path.join(RK, "numbers.json")
    want = json.load(open(npath, encoding="utf-8")) if os.path.isfile(npath) else {}
    mine ={"placed": T["placed"], "wanted": T["wanted"], "in": T["in"], "touch": T["touch"], "stub": T["stub"],
            "in_rings": T["in_rings"], "out": D["solve"].get("high", {}).get("out", D["totals"]["out"]), "baseline": K["baseline"]["out"]}
    if mine["out"] < mine["baseline"]:
        bad.append("rk3568: %d balls out, %d without capacitors" % (mine["out"], mine["baseline"]))
    if not full or not store:
        if not want:
            bad.append("rk3568: no stored numbers (numbers.json: --full --store)")
        for k, v in want.items():
            if mine.get(k) != v:
                bad.append("rk3568: %s %s, stored %s" % (k, mine.get(k), v))
    if store:
        json.dump(mine, open(os.path.join(RK, "numbers.json"), "w", encoding="utf-8"), indent=1)
    return mine


def main(argv):
    full = "--full" in argv or os.environ.get("FANOUT_FULL") == "1"
    store = "--store" in argv
    bad = []
    root = tempfile.mkdtemp(prefix="fanout_caps_")
    if "--only299" in argv:                                  # issue 299's case alone
        try:
            got = "%s; %s" % (dram299(root, bad), lowpin(root, bad))
        finally:
            shutil.rmtree(root, ignore_errors=True)
        print("%s fanout_caps (issue 299 alone): %s" % ("FAIL" if bad else "OK", got))
        for b in bad:
            print("  " + b)
        return 1 if bad else 0
    if "--only232" in argv:                                  # issue 232's cases alone
        try:
            got = synthetic232(root, bad)
            got["parts232"] = parts232(bad)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        print("%s fanout_caps (issue 232 alone): %s" % ("FAIL" if bad else "OK", "; ".join("%s %s" % kv for kv in sorted(got.items()))))
        for b in bad:
            print("  " + b)
        return 1 if bad else 0
    if "--only295" in argv:                                  # issue 295's cases alone
        try:
            got = synthetic295(root, bad)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        print("%s fanout_caps (issue 295 alone): %s" % ("FAIL" if bad else "OK", "; ".join("%s %s" % kv for kv in sorted(got.items()))))
        for b in bad:
            print("  " + b)
        return 1 if bad else 0
    if "--only229" in argv:                                  # issue 229's cases alone
        try:
            got = synthetic229(root, bad)
            got["parts229"] = parts229(bad)
            got["share_angle"] = share_angles(bad)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        print("%s fanout_caps (issue 229 alone): %s" % ("FAIL" if bad else "OK", "; ".join("%s %s" % kv for kv in sorted(got.items()))))
        for b in bad:
            print("  " + b)
        return 1 if bad else 0
    try:
        got229 = synthetic229(root, bad)                     # issue 229
        got229["parts229"] = parts229(bad)
        got229.update(synthetic232(root, bad))               # issue 232 (part_gap: the two steps)
        got229["parts232"] = parts232(bad)
        got295 = synthetic295(root, bad)                     # issue 295 (ground = "own")
        got220 = synthetic220(root, bad, diag=True)
        y220 = yield220(bad)
        t220 = synthetic220b(root, bad)                      # issue 220, round 3
        j220 = jam220(bad)
        y220 = "%s; %s; cells %s" % (y220, t220["touch"], j220)
        if "--only220" in argv:                              # issue 220's cases alone
            print("%s fanout_caps (issue 220 alone): %s; yield %s" % ("FAIL" if bad else "OK", got220, y220))
            for b in bad:
                print("  " + b)
            return 1 if bad else 0
        if "--only216" in argv:                              # issue 216's cases alone
            got = synthetic216(root, bad)
            got.update(synthetic216b(root, bad))
            argv = list(argv) + ["--pad", "--third"]
        else:
            got = {} if ("--only186" in argv or "--pad" in argv) else synthetic(root, bad)
            got.update(synthetic196(root, bad))
        if "--pad" in argv:
            pass
        elif "--path" not in argv:
            got.update(synthetic186(root, bad))
        if "--third" not in argv:
            got.update(synthetic186b(root, bad))
        if "--pad" not in argv:
            got.update(synthetic186c(root, bad))
            got.update(synthetic216(root, bad))
            got.update(synthetic216b(root, bad))
            got["dram299"] = "%s; %s" % (dram299(root, bad), lowpin(root, bad))      # issue 299
    finally:
        shutil.rmtree(root, ignore_errors=True)
    rk = rk3568(bad, full, store) if os.path.isdir(RK) else None
    if bad:
        print("FAIL fanout_caps: %d problems" % len(bad))
        for b in bad:
            print("  " + b)
        return 1
    print("OK fanout_caps: base %s; pinned (%s); per_via; tight %s; diag %s; ball: %s / %s; refused 2 (+ %s gone and via_at pad, issue 259); issue 186: pkg %s, "
          "cap_diag %s / %s, signal %s / %s, bound %s, limit %s; back-off: pinned (%s), "
          "pinned gone (%s), one culprit (%s), all banned (%s); cap_share %s / %s; gap (%s), clear (%s), "
          "clear with a pin (%s); pad block (%s), near another net's block (%s); issue 216: pair %s, without pair %s, with an 0603 %s "
          "(pads %s apart), 45 degrees %s, weight %s (without %s), yield %s; issue 220: %s, joint yield check %s; issues 229 / 232: %s; issue 295: %s; "
          "issue 299: %s; rk3568 %s" % (
        got.get("base"), got.get("pinned"), got.get("tight"), got.get("diag"), got.get("ballok"), got.get("ballgone"), got.get("gone"),
        got.get("pkg"), got.get("diag0"), got.get("diag1"), got.get("sig"), got.get("nosig"), got.get("bound"), got.get("limit"),
        got.get("localpin"), got.get("localpingone"), got.get("local1"), got.get("localgone"), "-", got.get("noshare"), got.get("gap"), got.get("clear"), got.get("clearpin"), got.get("padblock"), got.get("padnear"),
        got.get("pair"), got.get("nopair"), got.get("pair0603"), got.get("pair0603_gap"), got.get("diag216"),
        got.get("weight"), got.get("weight0"), got.get("yield"),
        "; ".join("%s placing %d -> %d after the back-off, %d / %d out%s" % (k, v["placed"], v["after"], v["out"], v["of"],
                  ", diagonal kept %s (%s)" % (v["diag"]["kept"], " ".join(v["diag"]["refs"]) or "none") if v.get("diag") else "")
                  for k, v in sorted(got220.items())), y220, "; ".join("%s %s" % kv for kv in sorted(got229.items())),
        "; ".join("%s %s" % kv for kv in sorted(got295.items())), got.get("dram299"),
        "%d / %d placed (in %d, touch %d, stub %d), %d in the outer rings, %d / %d balls out" % (
            rk["placed"], rk["wanted"], rk["in"], rk["touch"], rk["stub"], rk["in_rings"], rk["out"], rk["baseline"]) if rk else "-"))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
