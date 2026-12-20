"""Regression benchmark for the big supplies' plan before the fan-out (issue 204, part two): planning.fanout.plan (the
piles, the corridors over the via sites with lanes.py's matching guard, the territories on the power layer, the pad
blocks, the check by ball) and data.py's [[supply]] / [solve] plan = "file".

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_plan.check

Judged from outside: data files in, fan_plan.toml / .txt and the exit code out; no solver. Synthetic arrays of
tests/fanout_caps/syn.py (pitch 0.65, via 0.30 / 0.15, clearance 0.09, hole to copper 0.2: a row of sites kept free
gives 0.75 between the vias beside it), ground everywhere else:
   two      9 x 9, VA (two balls) west of the centre, VB (two balls) east of it, their balls interleaved on the middle
            rows; VA leaves west, VB east: one corridor each, each by ball at least the neck (0.6), every ball with a
            corner inside its territory, the territories apart.
   blocked  VB a full column of balls east of VA, VA's exit east: no corridor, listed, exit code 1.
   guard    VA in the middle leaving east, a signal ball S1 east of it whose southern sites are reserved for ground:
            the straight way along S1's northern sites would leave it without a site; the matching refuses it, the
            corridor keeps one of S1's sites.
   line     issue 261 step 0: an empty row E (an issue 226 corridor: line sites for the balls beside it), VA leaving
            east, signals in rows F and G whose southern sites are closed: the way along row F's northern sites leaves
            S5-S7 only their line sites on row E, which the loaded plan closes (data.line_ok); the guard takes those
            line sites with the corridor and refuses that way (8a7fce1 laid it and left T5 without a site); read back,
            the matching finds every ball a site.
   release  issue 261: a 2 x 2 pile leaving west, 7 reserved sites: taken one at a time, the corridor's three field
            sites leave 0.1 (0.65 - 2 x 0.275), its start corner 0.3692 (0.65 sqrt 2 - 0.55), three own corners keep
            0.75 (2 x 0.65 - 0.55); in the reserve order (3,4) and (4,4) are released, (4,3) keeps 0.75 alone but not
            with them (kept); fan_plan.toml has the other 5 and a comment, fan_plan.txt the line.
   same     the first case in a second folder: fan_plan.toml and fan_plan.txt byte for byte the same.
   file     the first case's fan_plan.toml read by the assignment's data ([solve] plan = "file"): the blocks and the
            reserved sites are there; written by hand as well, refused.

Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass.
"""
import os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, lanes, plan
from Tools.KiCadDesignTools.tests.fanout_caps import syn


def grid(n, put):
    rows = []
    for r in range(n):
        cells = [put.get((c, r), "GND") for c in range(n)]
        rows.append("%s %s" % ("ABCDEFGHJKLM"[r], " ".join(cells)))
    return "\n" + "\n".join(rows) + "\n"


def sup(net, ex):
    return '[[bga.U1.supply]]\nnet = "%s"\nexit = [%s]\n' % (net, ", ".join('"%s"' % x for x in ex))


HEAD = "[bga.U1]\nlayers = [\"L1\", \"L4\"]\noutward = false\n"
TWO = grid(9, {(3, 3): "VA", (3, 4): "VA", (4, 4): "VB", (5, 4): "VB", (4, 5): "VA"})
TWO_FAN = HEAD + sup("VA", ["W"]) + sup("VB", ["E"])
BLOCK = grid(9, {**{(6, r): "VB" for r in range(9)}, (3, 4): "VA"})
BLOCK_FAN = HEAD + sup("VA", ["E"]) + sup("VB", ["N"])
GUARD = grid(9, {(3, 4): "VA", (5, 4): "S1"})
GUARD_FAN = ("[cost]\nlane_site = 0.01\n" + HEAD + sup("VA", ["E"]) +
             '[[bga.U1.reserve]]\nnet = "GND"\nrect = [%g, %g, %g, %g]\n' % (0.325, 0.325, 0.975, 0.325))   # S1's southern sites
# issue 261 step 0: row E empty (a corridor of issue 226: line sites for the balls beside it), VA at F3 leaving east,
# signals S5-S7 in row F and T5-T7 in row G, their southern sites closed (row H empty there, a closed [[channel]])
LINE = grid(9, {**{(c, 4): "." for c in range(9)}, (2, 5): "VA", **{(c, 5): "S%d" % c for c in (5, 6, 7)},
                **{(c, 6): "T%d" % c for c in (5, 6, 7)}, **{(c, 7): "." for c in (5, 6, 7)}})
LINE_FAN = ("[cost]\nlane_site = 0.01\n" + HEAD + sup("VA", ["E"]) + '[[bga.U1.channel]]\nfrom = "H6"\nto = "H8"\n')
# issue 261: a 2 x 2 pile leaving west (keep 0.275 = hole 0.075 + 0.2: a free row 2 x 0.65 - 0.55 = 0.75, a via in it
# leaves 0.65 - 0.55 = 0.1, a diagonal neighbour 0.65 sqrt 2 - 0.55 = 0.3692)
PILE = grid(9, {(c, r): "VA" for c in (3, 4) for r in (3, 4)})
PILE_FAN = HEAD + sup("VA", ["W"])


def run(root, name, rows, fan):
    d = syn.folder(root, name, rows, fan, {})
    code, plans = plan.run(d, png=False, quiet=True)
    txt = open(os.path.join(d, "fan_plan.toml"), encoding="utf-8").read() + open(os.path.join(d, "fan_plan.txt"), encoding="utf-8").read()
    return d, code, plans.get("U1"), txt


def main(argv):
    bad, got = [], {}
    root = tempfile.mkdtemp(prefix="fanout_plan_")
    try:
        # two
        d, code, R, t1 = run(root, "two", TWO, TWO_FAN)
        B = R["_B"]
        nets = {c["net"] for c in R["corridors"] if not c.get("spur")}
        ck = R["checks"]
        cells = {}
        for net, cs in R["territory"].items():
            for q in cs:
                cells.setdefault(q, []).append(net)
        over = [q for q, ns in cells.items() if len(ns) > 1]
        sides = {c["net"]: c["side"] for c in R["corridors"] if not c.get("spur")}
        if code != 0 or nets != {"VA", "VB"} or over or any(ck[n]["outside"] for n in ck) \
                or any((ck[n]["ball_least"] or 0) < 0.6 - 1e-9 for n in ck) or sides != {"VA": "W", "VB": "E"} or R["short"]:
            bad.append("two: exit %d, corridors %s, sides %s, overlap %s, checks %s, short %s" % (code, sorted(nets), sides, over[:4], ck, R["short"]))
        else:
            got["two"] = "VA west, VB east, by ball %s / %s, %d sites kept free, territories %d / %d cells apart" % (
                ck["VA"]["ball_least"], ck["VB"]["ball_least"], len(R["reserve"]), len(R["territory"]["VA"]), len(R["territory"]["VB"]))
        # same
        _, _, _, t2 = run(root, "same", TWO, TWO_FAN)
        if t1 != t2:
            bad.append("same: fan_plan.toml / .txt differ between two runs of the same data")
        # file: the assignment's data read it
        fan_text = open(os.path.join(d, "fan.toml"), encoding="utf-8").read()
        open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(fan_text.replace("[bga.U1]", '[solve]\nplan = "file"\n[bga.U1]', 1))
        P2 = data.load(d)
        B2 = P2.bgas["U1"]
        if sorted(net for net, _ in B2.regions) != ["VA", "VB"] or len(B2.reserves) != len(R["reserve"]) or sorted(B2.pad_blocks) not in (["VA"], ["VA", "VB"], ["VB"], []):
            bad.append("file: regions %s, reserves %d (plan %d), pad blocks %s" % (sorted(B2.regions), len(B2.reserves), len(R["reserve"]), sorted(B2.pad_blocks)))
        open(os.path.join(d, "fan.toml"), "a", encoding="utf-8").write('[[bga.U1.reserve]]\nnet = "VA"\nrect = [0, 0, 0, 0]\n')
        try:
            data.load(d)
            bad.append("file: a hand-written [[reserve]] beside fan_plan.toml was not refused")
        except data.FanError as e:
            got["file"] = "read back (%d blocks, %d reserved sites), a hand-written reserve beside it refused" % (len(B2.blocks), len(B2.reserves))
        # blocked
        _, code, R, _ = run(root, "blocked", BLOCK, BLOCK_FAN)
        if code != 1 or not any(s["net"] == "VA" for s in R["short"]) or any(c["net"] == "VA" for c in R["corridors"]):
            bad.append("blocked: exit %d, short %s, corridors %s" % (code, R["short"], [(c["net"], c["side"]) for c in R["corridors"]]))
        else:
            got["blocked"] = "VA east through VB's column: no corridor, listed (%s), exit 1" % next(s["why"] for s in R["short"] if s["net"] == "VA")
        # guard
        _, code, R, _ = run(root, "guard", GUARD, GUARD_FAN)
        B = R["_B"]
        va = [c for c in R["corridors"] if c["net"] == "VA" and not c.get("spur")]
        s1 = set(next(b for b in B.balls.values() if b.net == "S1").corners())
        if code != 0 or not va or not va[0]["held"] or not (s1 - set(va[0]["all"]) - set(B.reserved)) or va[0]["side"] != "E":
            bad.append("guard: exit %d, corridor %s, S1 sites %s" % (code, [(c["nodes"], c["held"]) for c in va], sorted(s1)))
        else:
            got["guard"] = "the straight way refused %d time(s) (%s without a site), the corridor by row %s, S1 keeps %s" % (
                len(va[0]["held"]), va[0]["held"][0].get("ball"), sorted({q[1] for q in va[0]["nodes"]}),
                " ".join("%d,%d" % s for s in sorted(s1 - set(va[0]["all"]) - set(B.reserved))))
        # line (issue 261 step 0): the straight way along row F's northern sites (5..8, 5) leaves S5-S7 with their line
        # sites on row E alone, which the loaded plan closes (data.line_ok: within a pitch of VA's reserved sites): the
        # guard takes them with the corridor and refuses it; read back, every ball keeps a site
        d, code, R, _ = run(root, "line", LINE, LINE_FAN)
        va = [c for c in R["corridors"] if c["net"] == "VA" and not c.get("spur")]
        north = {(c, 5) for c in (5, 6, 7, 8)}
        fan_text = open(os.path.join(d, "fan.toml"), encoding="utf-8").read()
        open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(fan_text.replace("[bga.U1]", '[solve]\nplan = "file"\n[bga.U1]', 1))
        B3 = data.load(d).bgas["U1"]
        G3 = lanes.Guard(B3, set(), lows=[n for n, b in B3.balls.items() if b.kind == "low"])
        if code != 0 or not va or not va[0]["held"] or north & set(va[0]["all"]) or G3.unmatched \
                or not any(set(map(tuple, h["sites"])) & north for h in va[0]["held"]):
            bad.append("line: exit %d, corridor %s, held %s, unmatched with the plan %s" % (
                code, [c["nodes"] for c in va], [h for c in va for h in c["held"]], G3.unmatched))
        else:
            got["line"] = "row F's northern way refused (%s without a site), the corridor by site rows %s, read back no ball short" % (
                va[0]["held"][0]["ball"], sorted({q[1] for q in va[0]["nodes"]}))
        # release (issue 261): 7 reserved; the corridor's three field sites (0..2, 3) taken leave 0.1, its start corner
        # (3, 3) 0.3692: kept; (3, 4) and (4, 4) taken keep 0.75: released; (4, 3) keeps 0.75 alone but not with them
        d, code, R, txt = run(root, "release", PILE, PILE_FAN)
        rel = R["release"]
        width = {tuple(x["site"]): x["width"] for x in rel["single"]}
        want = {(0, 3): 0.1, (1, 3): 0.1, (2, 3): 0.1, (3, 3): 0.3692, (3, 4): 0.75, (4, 3): 0.75, (4, 4): 0.75}
        toml = open(os.path.join(d, "fan_plan.toml"), encoding="utf-8").read()
        if code != 0 or len(rel["single"]) != 7 or any(abs((width.get(s) or 0) - w) > 1e-4 for s, w in want.items()) \
                or rel["released"] != [((3, 4), "VA"), ((4, 4), "VA")] or rel["single_only"] != [((4, 3), "VA")] \
                or sorted(s for s, _ in R["reserve"]) != [(0, 3), (1, 3), (2, 3), (3, 3), (4, 3)] \
                or rel["base"] != {"VA": 0.75} or rel["after"] != {"VA": 0.75} or "(-0.975, -0.325) (-0.325, -0.325)" not in toml \
                or "rect = [-0.975, -0.325" in toml or "放开的预留孔位 2 个" not in txt:
            bad.append("release: exit %d, widths %s, released %s, singly only %s, reserve %s, base %s after %s" % (
                code, width, rel["released"], rel["single_only"], R["reserve"], rel["base"], rel["after"]))
        else:
            got["release"] = "7 reserved, alone 0.1 x 3 / 0.3692 / 0.75 x 3, released 3,4 4,4, 4,3 alone only, by ball 0.75 -> 0.75"
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_plan: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_plan: two %s; same data twice the same bytes; file %s; blocked %s; guard %s; line %s; release %s" % (
        got["two"], got["file"], got["blocked"], got["guard"], got["line"], got["release"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
