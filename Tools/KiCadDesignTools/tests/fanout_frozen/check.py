"""Regression benchmark (issue 299, round 5): the models after level 1 hold the same rows beside the frozen signals.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_frozen.check

Judged from outside: data files in, fan_assign.json and the exit codes out (the synthetic arrays of tests/fanout_caps/syn.py,
the solves through core.heavy).
   line  (probe.py, in the solver's Python) a corridor (row D empty), three signals pinned to three of the four corner sites
         of the must supply VS (C4), the fourth closed when the signals are frozen: level 2 has only the corridor's line
         sites for it. Level 2 has no flow on the pad layer (every signal frozen); the low-priority count, whose balls
         have flows there, must accept what level 2 chose (it counted VS's one dog-bone twice, 3 + 3 > 3: infeasible in
         the presolve, and the tool called it "unknown", as on the RK3568 copy's U1, R9 at [8, 15, 0]).
   clash the same count with a ground ball held on a frozen signal's via site, a real contradiction: data.FanError at once (no
         second ask at a longer limit) naming the ball and the site.
   tie   a [[plane]] ground whose diagonal neighbours may be tied through the via site between them, signals of the inner
         ring that leave on the pad layer through such sites: no tie across a frozen pad-layer track (no model held it).

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

LINE = """
A S1 S2 Q1 S3 Q2 S4 S5 S6 S7
B Q3 S8 GND S30 S9 Q5 GND Q6 S10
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
C Q5 S8 GND S9 GND S10 Q6
D S11 GND S12 GND S13 GND S14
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
own_via = { GND = 7 }
per_via = 2
[[bga.U1.reserve]]
net = "VX"
rect = [-1.0, -1.0, 1.0, 1.0]
""" + LOW % ", ".join('"Q%d"' % i for i in range(1, 13))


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
        bad.append("line: the low-priority count %s of %s out, solves [limit, status, loose] %s, %s" % (
            got.get("low"), got.get("of"), got.get("line"), (got.get("error") or "no error")[:200]))
    text, asks = got.get("clash") or "", got.get("clash_asks") or []
    want = str(got.get("clash_site"))
    if "infeasible" not in text or want not in text or any(a[1] != 2 for a in asks[:1]) or any(not a[2] for a in asks[1:]):
        bad.append("clash: want an error naming %s after one count, got %r, solves %s" % (want, text[:300], asks))
    return "line: VS on %s, low-priority count %s of %s; clash: stopped at once, %s named" % (
        got.get("level2"), got.get("low"), got.get("of"), want), bad


def main():
    root = tempfile.mkdtemp(prefix="fanfrz_")
    try:
        said, bad = probe(syn.folder(root, "line", LINE, LINE_FAN, PARTS, board=BOARD))
        d = syn.folder(root, "tie", TIE, TIE_FAN, {}, board=BOARD)
        code, prod, problems = assign.run(d, quiet=True)
        U = ((prod or {}).get("bga") or {}).get("U1")
        if not U:
            bad.append("tie: exit %s, no product: %s" % (code, problems))
        else:
            low = [n for n, b in U["balls"].items() if b.get("kind") == "low"]
            out = sum(1 for n in low if U["balls"][n]["layer"])
            x, ties = across(d, U), len(U.get("ties") or ())
            pad = data.load(d).bgas["U1"].pad_layer
            inner = sum(1 for n, b in U["balls"].items() if b.get("kind") == "signal" and b["layer"] == pad and len(b.get("nodes") or ()) > 1)
            if code != 0 or problems or U["left"]:
                bad.append("tie: exit %s, left %s, %s" % (code, U["left"], problems[:3]))
            if x:
                bad.append("tie: ties across a frozen track [ball, ball, the track's ball] %s" % x)
            if not ties or not inner:
                bad.append("tie: %d ties, %d signals through the field: the case asks nothing" % (ties, inner))
            said += "; tie: %d ties, none across the %d signals' tracks through the field, low-priority %d of %d out" % (ties, inner, out, len(low))
        if bad:
            print("FAIL fanout_frozen: " + "; ".join(bad))
            return 1
        print("OK fanout_frozen: " + said)
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
