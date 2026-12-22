"""Regression benchmark (issue 299, round 5): the models after level 1 hold the same rows beside the frozen signals.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_frozen.check

Judged from outside: data files in, fan_assign.json and the exit codes out (the synthetic arrays of tests/fanout_caps/syn.py,
the solves through core.heavy).
   line  a corridor (row D empty), the site rows beside it and beyond row C reserved for a net without balls, so the must
         supply VS (C4) has only the corridor's line sites; high-priority signals, ground, low-priority balls. Level 2 has
         no flow on the pad layer (every signal frozen) and gives VS a line site; the low-priority count, whose balls
         have flows there, must accept it (it counted VS's one dog-bone twice, 3 + 3 > 3: infeasible in the presolve, and
         the assign step said "unknown", as on the RK3568 copy's U1, R9 at [8, 15, 0]).
   tie   a [[plane]] ground whose diagonal neighbours may be tied through the via site between them, signals of the inner
         ring that leave on the pad layer through such sites: no tie across a frozen pad-layer track (no model held it).

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import os, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

LINE = """
A S1 S2 Q1 S3 Q2 S4 S5 S6 S7
B Q3 GND S8 Q4 S9 Q5 GND Q6 S10
C S11 Q7 GND VS Q8 GND Q9 Q10 S12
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
LINE_FAN = """[solve]
time = 60
small_first = "lanes"
[bga.U1]
layers = ["L1", "L4", "L6"]
outward = false
[[bga.U1.track]]
nets = ["VS"]
must = true
layers = ["L4"]
width = 0.2
[[bga.U1.reserve]]
net = "VX"
rect = [-0.7, -0.975, 0.0, -0.975]
[[bga.U1.reserve]]
net = "VX"
rect = [-0.7, -1.625, 0.0, -1.625]
""" + LOW % ", ".join('"Q%d"' % i for i in range(1, 20))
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
[[bga.U1.plane]]
nets = ["GND"]
reach = 1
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


def main():
    root = tempfile.mkdtemp(prefix="fanfrz_")
    bad, said = [], []
    try:
        for name, rows, fan in (("line", LINE, LINE_FAN), ("tie", TIE, TIE_FAN)):
            d = syn.folder(root, name, rows, fan, {}, board=BOARD)
            try:
                code, prod, problems = assign.run(d, quiet=True)
            except Exception as e:                           # (the solver process stopped: assign.run says why)
                bad.append("%s: %s" % (name, str(e)[-400:]))
                continue
            U = ((prod or {}).get("bga") or {}).get("U1")
            if not U:
                bad.append("%s: exit %s, no product: %s" % (name, code, problems))
                continue
            low = [n for n, b in U["balls"].items() if b.get("kind") == "low"]
            out = sum(1 for n in low if U["balls"][n]["layer"])
            if code != 0 or problems:
                bad.append("%s: exit %s %s" % (name, code, problems[:3]))
            x = across(d, U)
            if x:
                bad.append("%s: ties across a frozen track %s" % (name, x))
            if name == "line":
                s = (U["balls"]["C4"].get("via") or {}).get("site") or []
                if len(s) != 3:
                    bad.append("line: VS (C4) on %s, not on a line site: the case asks nothing" % s)
                said.append("line: VS on %s, low-priority %d of %d out" % (s, out, len(low)))
            else:
                pad = data.load(d).bgas["U1"].pad_layer
                inner = sum(1 for n, b in U["balls"].items() if b.get("kind") == "signal" and b["layer"] == pad and len(b.get("nodes") or ()) > 1)
                if not U.get("ties") or not inner:
                    bad.append("tie: %d ties, %d signals through the field: the case asks nothing" % (len(U.get("ties") or ()), inner))
                said.append("tie: %d ties, none across the %d frozen pad-layer tracks through the field, low-priority %d of %d out" % (
                    len(U.get("ties") or ()), inner, out, len(low)))
        if bad:
            print("FAIL fanout_frozen: " + "; ".join(bad))
            return 1
        print("OK fanout_frozen: " + "; ".join(said))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
