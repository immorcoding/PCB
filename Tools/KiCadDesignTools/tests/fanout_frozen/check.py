"""Regression benchmark (issue 299): the models after level 1 hold its frozen pairs and must signals by the same rows, and
the single signals stay free to move.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_frozen.check

Judged from outside: data files in, fan_assign.json and the exit codes out (the synthetic arrays of tests/fanout_caps/syn.py,
the solves through core.heavy).
   line  (probe.py, in the solver's Python) a corridor (row D empty), the pair D and a signal pinned to three of the four
         corner sites of the must supply VS (C4), the fourth closed when the pair is frozen: level 2 has only the
         corridor's line sites for it, and the low-priority count must accept what level 2 chose (with the frozen tracks
         out of the model level 2 had no pad-layer row, the count had: the RK3568 copy's U1, R9 at [8, 15, 0]).
   clash the same count with a ground ball held on a frozen via's site, a real contradiction: the check before the
         solve (model.check_held) stops the step, naming the row group, the site, both numbers and the ball.
   wide  a must signal X at its own width (k = 2 narrow tracks, [[bga.U1.width]]) frozen on L4 among low-priority balls that
         leave the same way: X counts as two tracks in every strip it takes (the product check counts them).
   the hand-made states of cases.py (after the review of PR #306), each a rule two models did not hold alike, a question
         that stopped the step, or something left unsaid:
         must      one must signal X (k = 2), then two, frozen in a narrow array: X takes k tracks once in a count (it was
                   counted twice: 2 low-priority balls out, not 4; with two X no solution at all)
         crossers  model._pad_crossers finds a ball inside a frozen pair's lone way; one behind a frozen track is no longer
                   its business: the count before the parts takes it down a via by itself (the side rule)
         need      model._need_sites on a state its stricter model cannot hold: no answer, no stop
         closed    a part closes a frozen must signal's via site: the count says so in levels 2 and 3, naming ball, part and site
         track     a [[track]] ball level 1 left without a via gets none from the placing model either
         light     one way out for two tracks, a pair and a single signal nearer to it: the pair has it and is
                   locked; what level 1's paths leave without a way is said by name
         jam       a frozen must signal that starts in a jammed cell counts its two tracks there in the paths step as in the counts
         unit_cell a cell with a pair unit in it that draws at the pair's own width is no jam, though it does not at the wide
                   one; one that draws at neither is, and so is a single track's (the RK3568 SoC's L6 (14, 24))
         strips    no small supply's join ("via", "tie") through a frozen track's strip
         conflict  the back-off's search for the part that makes the count impossible: only on "no solution", in its budget
         second    an "infeasible" of the presolve that is wrong (K285): asked again without presolve, its solution used
         wide_pair a pair whose class takes three tracks in a strip takes three when frozen (it was two)
         beside    plane_move = "all", a low-priority ball that comes out only when a ground via moves beside a frozen pair:
                   it does where the pair keeps its room (the pair a unit, the drawing clean; the back-off's count said no,
                   issue 263's ban), it does not where the strip is full; with the frozen tracks taken out of the counts
                   the via takes the pair's room there and the drawing has clearance faults (the control)
         centre    a frozen pair with its vias on the centres of two empty positions of a corridor: the paths step's model lets
                   its own tracks start there (it knew only the balls it moves: a whole run of the RK3568 SoC stopped at
                   its end)
         creep     check_held gives up on bounds that creep
         nothing   no signal in level 1: its count alone, nothing frozen; single signals only: its second solve too
                   (level 2 holds their layers), nothing frozen, every low-priority ball out
         tails     two single tracks planned across each other trade tails and come out; two that may not still cross
         moves     a single signal whose via level 1 left on the site a back-side part needs: level 2 moves it to another of
                   its sites and the part stands; with a locked pair in the array too, where the first placing model holds
                   the signal as an obstacle and then releases it for the part
         stay      two parts that only step 2 moves apart, then more candidates for a type (a release): they may still stand
                   (the rows of the exact model were written then, and the RK3568 SoC's 62 placed parts had no solution)
         corner    a part whose one place takes the held corner site of a low-priority ball: the one-more question lets it go,
                   the ball leaves on the pad layer, the part stays; where the ball has no other way the count leaves it,
                   its corner is hard from the next question on and the parts are as before
         bridge    a part that step 2 would move so that its supply's yielding pad block has a bridge under 0.35: it stays on
                   its grid place and the other part gives way, or step 2 says the two do not fit (the RK3568 SoC's C52,
                   0.329)
         nearby    two parts of the placing model's answer refused by step 2: mended round them, the whole model solved once
         by_via    a part refused only while a certain via stands: it stands once that via is elsewhere (the row forbade the
                   part for good); a refusal kept for later questions that needs a single signal's strip goes with the strip
         near_count, near_nothing, gives_again, rows_end    one more part, twice, in two arrays 6 rows apart, each part over the
                   one via site of a low-priority ball that may leave on the pad layer too: the full counts cut off, the nearby count
                   keeps both, the far ball held; the nearby count finds nothing, the full count keeps both; each part's
                   question has a corner to give; the rows a refused answer left are gone once another one is kept
   sides (sides.py) no track that moves changes sides of a frozen one, in the counts, the levels and the paths alike: five
         arrays with a single signal or a pair west of a locked pair and its way out east of it: round the pair's start,
         down a via, or, with neither, left in by the count itself; the locked pair a unit in all.
   tie   a [[plane]] ground whose diagonal neighbours may be tied through the via site between them, a pair of the inner
         ring that leaves on the pad layer through such sites: no tie across a frozen pad-layer track (no model held it).

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_frozen.sides import sides
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_width import check as width

LINE = """
A S1 S2 Q1 S3 Q2 S4 S5 S6 S7
B Q3 S8 GND D_P D_N Q5 GND Q6 S10
C S11 GND S31 VS S32 GND Q9 Q10 S12
D S13 . . . . . . . S14
E S15 Q11 GND Q12 GND Q13 Q14 GND S16
F Q15 S17 Q16 S18 Q17 S19 Q18 S20 Q19
G S21 S22 S23 S24 S25 S26 S27 S28 S29
"""
BOARD = """
[board]
name = "synfrozen"
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[power]
ground = "GND"
nets = ["VS"]
"""
PAIR = '[[pairs.group]]\nname = "d"\nbases = ["D"]\n'
LOW = '[bga.U1.low]\nnets = [%s]\n'
PINS = "".join('[[pin]]\nbga = "U1"\nballs = ["%s"]\nsite = "%s"\nlayer = "L6"\n' % x
               for x in (("B4", "SW"), ("B5", "SW"), ("C3", "SE"))) 
LINE_FAN = """[solve]
time = 60
small_first = "lanes"
[caps]
[bga.U1]
layers = ["L1", "L4", "L6"]
outward = false
[[bga.U1.track]]
nets = ["VS"]
must = true
layers = ["L4"]
width = 0.2
""" + PINS + LOW % ", ".join('"Q%d"' % i for i in range(1, 20) if i not in (4, 7, 8)) + '[[bga.U1.cap]]\nrefs = ["C1"]\n'
PARTS = {"C1": ("0201", "VS", "GND")}                        # (a back-side part: the low-priority count runs before it)
TIE = """
A Q1 S1 Q2 S2 Q3 S3 Q4
B S4 GND S5 GND S6 GND S7
C Q5 D_P GND S9 GND S10 Q6
D S11 D_N S12 GND S13 GND S14
E Q7 S15 GND S16 GND S17 Q8
F S18 GND S19 GND S20 GND S21
G Q9 S22 Q10 S23 Q11 S24 Q12
"""
TIE_FAN = """[solve]
time = 60
[cost]
plane_via = 3
[bga.U1]
layers = ["L1", "L4"]
outward = false
tie = 0.2
[[bga.U1.plane]]
nets = ["GND"]
reach = 2
own_via = { GND = 6 }
per_via = 2
[[bga.U1.reserve]]
net = "VX"
rect = [-1.0, -1.0, 1.0, 1.0]
[[group]]
name = "d"
bga = "U1"
nets = ["D_*"]
layers = ["L1"]
sides = ["W"]
""" + LOW % ", ".join('"Q%d"' % i for i in range(1, 13))


WIDE = """
A Q1 Q2 Q3 Q4 Q5
B Q6 Q7 Q8 Q9 Q10
C Q11 Q12 X Q13 Q14
D Q15 Q16 Q17 Q18 Q19
"""
WIDE_FAN = """[solve]
time = 60
[bga.U1]
layers = ["L4"]
outward = false
[[bga.U1.width]]
nets = ["X"]
width = 0.254
must = true
[[group]]
name = "all"
bga = "U1"
nets = ["X", "Q*"]
layers = ["L4"]
sides = ["N"]
""" + LOW % ", ".join('"Q%d"' % i for i in range(1, 20))


def across(d, U):
    """The ties of a product across a pad-layer track of it -> [[ball, ball, track's ball]]."""
    B = data.load(d).bgas["U1"]
    at, strip = {}, {}
    for n, b in U["balls"].items():
        nd = [tuple(q) for q in b.get("nodes") or ()] if b.get("layer") == B.pad_layer else []
        at.update((q, n) for q in nd)
        strip.update(((min(a, c), max(a, c)), n) for a, c in zip(nd, nd[1:]))
    bad = []
    for t in U.get("ties") or ():
        p, q = (B.balls[x] for x in t["balls"])
        s = B.diag_site((p.c, p.r), (q.c, q.r))
        hit = at.get(tuple(s)) if s is not None else strip.get(tuple(sorted(map(tuple, B.tie_strip((p.c, p.r), (q.c, q.r))))))
        if hit:
            bad.append([p.name, q.name, hit])
    return bad


def probe(d):
    """The cases line and clash (probe.py) -> (what they gave, problems)."""
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_frozen.probe", d], cwd=paths.REPO,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = heavy.decode(r.stdout or b"")
    try:
        got = json.loads([l for l in text.splitlines() if l.startswith("{")][-1])
    except (IndexError, ValueError):
        return "", ["line: no result (exit %s): %s" % (r.returncode, text[-800:])]
    bad = []
    if len(got.get("level2") or ()) != 3:
        bad.append("line: level 2 has VS on %s, not on a line site: the case asks nothing (%s)" % (got.get("level2"), got.get("stopped")))
    if got.get("error") or got.get("low") != got.get("of") or [a[1] for a in got.get("line") or [[0, None]]] != [0]:
        bad.append("line: the low-priority count %s of %s out, solves [limit, status] %s, %s" % (
            got.get("low"), got.get("of"), got.get("line"), (got.get("error") or "no error")[:200]))
    text, asks = got.get("clash") or "", got.get("clash_asks") or []
    want = str(got.get("clash_site"))
    if "one via a site at %s: at least 1, at most 0 allowed" % want.split(" at ")[-1] not in text or want not in text or len(asks) != 1:
        bad.append("clash: want one ask and an error naming the site (its vias less the one it holds: 1 > 0) and %s, got %r, asks %s" % (want, text[:400], asks))
    return "line: VS on %s, low-priority count %s of %s; clash: stopped at once, %s named" % (
        got.get("level2"), got.get("low"), got.get("of"), want), bad


def cases(root):
    """cases.py -> (what its cases say, the problems, each with its case's name)."""
    d = os.path.join(root, "cases")
    os.makedirs(d)
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_frozen.cases", d], cwd=paths.REPO,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    text = heavy.decode(r.stdout or b"")
    try:
        got = json.loads([l for l in text.splitlines() if l.startswith("{")][-1])
    except (IndexError, ValueError):
        return "", ["cases: no result (exit %s): %s" % (r.returncode, text[-800:])]
    return "; ".join("%s: %s" % (k, v["said"]) for k, v in got.items()), ["%s: %s" % (k, b) for k, v in got.items() for b in v["bad"]]


def main():
    root = tempfile.mkdtemp(prefix="fanfrz_")
    try:
        more, worse = cases(root)
        said, bad = probe(syn.folder(root, "line", LINE, LINE_FAN, PARTS, board=BOARD + PAIR))
        d = syn.folder(root, "tie", TIE, TIE_FAN, {}, board=BOARD + PAIR, pitch=0.8)
        code, prod, problems = assign.run(d, quiet=True)
        U = ((prod or {}).get("bga") or {}).get("U1")
        if not U:
            bad.append("tie: exit %s, no product: %s" % (code, problems))
        else:
            low = [n for n, b in U["balls"].items() if b.get("kind") == "low"]
            out = sum(1 for n in low if U["balls"][n]["layer"])
            x, ties = across(d, U), len(U.get("ties") or ())
            pad = data.load(d).bgas["U1"].pad_layer
            inner = sum(1 for n in (U.get("frozen") or {}).get("balls", ()) if U["balls"][n]["layer"] == pad)
            if code != 0 or problems or U["left"]:
                bad.append("tie: exit %s, left %s, %s" % (code, U["left"], problems[:3]))
            if x:
                bad.append("tie: ties across a frozen track [ball, ball, the track's ball] %s" % x)
            if not ties or inner != 2:
                bad.append("tie: %d ties, %d frozen tracks through the field: the case asks nothing" % (ties, inner))
            said += "; tie: %d ties, none across the pair's %d tracks through the field, low-priority %d of %d out" % (ties, inner, out, len(low))
        d = width.folder(root, "wide", WIDE, WIDE_FAN, board=BOARD.replace("synfrozen", "syncaps"))
        code, prod, problems = assign.run(d, quiet=True)
        U = prod["bga"]["U1"]
        x, fz = U["balls"]["C3"], U["frozen"]["balls"].get("C3") or {}
        with_x = sum(1 for n, b in U["balls"].items() if n != "C3" and b.get("layer") == "L4" and
                     {tuple(sorted(map(tuple, e))) for e in zip(b["nodes"], b["nodes"][1:])} &
                     {tuple(sorted(map(tuple, e))) for e in zip(x.get("nodes") or (), (x.get("nodes") or ())[1:])})
        if problems or x.get("layer") != "L4" or not x.get("wide") or fz.get("k") != 2 or len(x["nodes"]) < 3:
            bad.append("wide: exit %s %s, X on %s, wide %s, k %s, points %s" % (code, problems[:3], x.get("layer"), x.get("wide"), fz.get("k"), x.get("nodes")))
        said += "; wide: X two tracks over %d points, %d other balls in its strips, %d of %d balls out" % (
            len(x.get("nodes") or ()), with_x, U["totals"]["out"], U["totals"]["out"] + U["totals"]["left"])
        s_said, s_bad = sides(root)
        said, bad = "; ".join((said, s_said, more)), bad + s_bad + worse
        if bad:
            print("FAIL fanout_frozen: " + "; ".join(bad))
            return 1
        print("OK fanout_frozen: " + said)
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
