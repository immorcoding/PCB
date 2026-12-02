"""Regression benchmark for rules/impedance.py.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.impedance.check

Exit 0 = pass. Prints one OK / FAIL line first (Tools.KiCadDesignTools.regress shows it), then
one line per check. Checks A-D take the stackup JLC06161H-3313E alone (no layer purposes: each
signal layer's references are its neighbouring copper layers, as on the fab's calculator):
  A  mask-free rectangular microstrip against the Hammerstad-Jensen closed form
  B  the widths published in docs/research/jlc-6layer-capability.md section 6
     (branch research/jlc-6layer-capability), which came from an unsaved solver
  C  values of this solver pinned on 2026-11-20, so a change to the model or the
     grid shows up; update them only together with a reason
  D  the answer does not move when the grid is refined or the box is enlarged
E-G take layer purposes from a fixture board.toml (folders named by case):
  E  6layer_sgpsgs (signal / ground / power / signal / ground / signal): the planes found
     above and below each signal layer, and L1 / L4 / L6 equal to the calculator-convention
     values of C (issue 33: the same cross-sections); 6layer_sgssps: the far plane of an
     inner signal layer lies beyond the other signal layer
  F  propagation delay per layer (ps/mm): a stripline in one dielectric (4layer_homogeneous)
     is sqrt(Er) / c exactly, a mask-free microstrip matches Hammerstad-Jensen's eeff;
     the validation order's delays pinned on 2026-11-30
  G  the command line: the per-layer table, and the cases that must fail (exit 2): an inner
     signal layer without a plane on one side, roles that do not match the stackup, a plane
     layer asked for
"""
import contextlib
import io
import math
import os
import sys
import time

from Tools.KiCadDesignTools.core import stackup
from Tools.KiCadDesignTools.rules import impedance as imp

HERE = os.path.dirname(os.path.abspath(__file__))
HJ_TOL = 0.015          # relative
NOTE_TOL = 0.004        # mm on width
PIN_TOL = 0.05          # ohm
CONV_TOL = 0.003        # relative
H_TOL = 1e-6            # mm on a reference height
DELAY_PIN_TOL = 0.005   # ps/mm
PS_PER_MM_VACUUM = 1e3 / 299.792458

fails, lines = [], []


def check(label, got, want, tol, unit, relative=False):
    err = abs(got - want) / want if relative else abs(got - want)
    ok = err <= tol
    shown = "%.2f %%" % (100 * (got - want) / want) if relative else "%+.4f %s" % (got - want, unit)
    lines.append("%s  %-46s got %8.4f  want %8.4f %s  diff %s" % ("ok  " if ok else "FAIL", label, got, want, unit, shown))
    if not ok:
        fails.append(label)


def truth(label, ok, detail=""):
    lines.append("%s  %-46s %s" % ("ok  " if ok else "FAIL", label, detail))
    if not ok:
        fails.append(label)


def cli(*argv):
    """(exit code, stdout, stderr) of the command line."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = imp.main(list(argv))
        except SystemExit as e:                 # argparse errors
            code = e.code
    return code, out.getvalue(), err.getvalue()


def board(case):
    return os.path.join(HERE, case)


t0 = time.time()
S = imp.Stack.load("JLC06161H-3313E")           # the stackup alone: the calculator's convention

# A: closed form. h = 0.0994, Er 4.1, t = 1.6 mil, no mask, rectangular trace.
for w in (0.10, 0.17, 0.25):
    ref = imp.hammerstad_jensen(w, 0.0994, 4.1, 1.6 * imp.MIL)[0]
    check("A microstrip w=%.2f vs Hammerstad-Jensen" % w, S.z0("L1", w, mask="none", etch=0.0), ref, HJ_TOL, "ohm", True)

# B: the research note. L1 gaps are the grid-aligned ones the note really used.
check("B 50 ohm width L1", S.width_for_z0("L1", 50), 0.156, NOTE_TOL, "mm")
check("B 50 ohm width L4", S.width_for_z0("L4", 50), 0.125, NOTE_TOL, "mm")
for gap, w in ((0.0994, 0.110), (0.1243, 0.128), (0.1491, 0.141), (0.1988, 0.157)):
    check("B 90 ohm diff width L1 gap %.4f" % gap, S.width_for_zdiff("L1", 90, gap), w, NOTE_TOL, "mm")
for gap, w in ((0.10, 0.091), (0.125, 0.104), (0.15, 0.113), (0.20, 0.125)):
    check("B 90 ohm diff width L4 gap %.3f" % gap, S.width_for_zdiff("L4", 90, gap), w, NOTE_TOL, "mm")

# C: pinned values of this solver (default grid, intl mask set, 1.6 / 0.6 mil copper).
check("C Z0    L1 w=0.157", S.z0("L1", 0.157), 50.034, PIN_TOL, "ohm")
check("C Zdiff L1 w=0.11 gap=0.15", S.zdiff("L1", 0.11, 0.15), 99.56, PIN_TOL, "ohm")
check("C Z0    L4 w=0.127", S.z0("L4", 0.127), 49.962, PIN_TOL, "ohm")
check("C Z0    L3 w=0.127 (same build as L4, 2026-11-23)", S.z0("L3", 0.127), 49.962, PIN_TOL, "ohm")
check("C Zdiff L4 w=0.09 gap=0.15", S.zdiff("L4", 0.09, 0.15), 99.346, PIN_TOL, "ohm")
check("C Zdiff L1 w=0.11 gap=0.15, 0.035 copper", S.zdiff("L1", 0.11, 0.15, copper=0.035), 101.38, PIN_TOL, "ohm")
check("C Zdiff L1 w=0.11 gap=0.15, domestic mask", S.zdiff("L1", 0.11, 0.15, mask="domestic"), 98.41, PIN_TOL, "ohm")

# D: convergence. Default grid against a grid twice as fine and a box twice as large.
for label, f in (("Z0 L1 w=0.157", lambda **k: S.z0("L1", 0.157, **k)),
                 ("Zdiff L1 0.11/0.15", lambda **k: S.zdiff("L1", 0.11, 0.15, **k)),
                 ("Zdiff L4 0.09/0.15", lambda **k: S.zdiff("L4", 0.09, 0.15, **k))):
    base = f()
    check("D %s, grid twice as fine" % label, base, f(res=imp.RES / 2), CONV_TOL, "ohm", True)
    check("D %s, box twice as large" % label, base, f(box=imp.BOX * 2), CONV_TOL, "ohm", True)

# E: layer purposes from board.toml. Heights summed by hand from the stackup rows (dielectric and any copper between).
V = imp.Stack.for_board(board("6layer_sgpsgs"))
truth("E sgpsgs signal layers", V.signal_layers() == ["L1", "L4", "L6"], str(V.signal_layers()))
for L, want in (("L1", (None, ("L2", 0.0994))),
                ("L4", (("L3", 1.1208), ("L5", 0.1))),
                ("L6", (("L5", 0.0994), None))):
    got = V.references(L)
    ok = all((g is None and w is None) or (g and w and g[0] == w[0] and abs(g[1] - w[1]) < H_TOL)
             for g, w in zip(got, want))
    truth("E sgpsgs %s planes above / below" % L, ok, "got %s  want %s" % (got, want))
check("E sgpsgs Z0    L1 w=0.157 (= C)", V.z0("L1", 0.157), 50.034, PIN_TOL, "ohm")
check("E sgpsgs Z0    L6 w=0.157 (= C, mirror of L1)", V.z0("L6", 0.157), 50.034, PIN_TOL, "ohm")
check("E sgpsgs Z0    L4 w=0.127 (= C)", V.z0("L4", 0.127), 49.962, PIN_TOL, "ohm")
check("E sgpsgs Zdiff L4 w=0.09 gap=0.15 (= C)", V.zdiff("L4", 0.09, 0.15), 99.346, PIN_TOL, "ohm")
H = imp.Stack.for_board(board("6layer_sgssps"))
for L, want in (("L3", (("L2", 0.1), ("L5", 1.236))),
                ("L4", (("L2", 1.236), ("L5", 0.1)))):
    got = H.references(L)
    ok = all(g[0] == w[0] and abs(g[1] - w[1]) < H_TOL for g, w in zip(got, want))
    truth("E sgssps %s planes above / below" % L, ok, "got %s  want %s" % (got, want))
z_far = H.z0("L3", 0.127)
truth("E sgssps L3 far plane farther: Z0 above C's 49.962", z_far > 49.962 + PIN_TOL, "%.3f ohm" % z_far)

# F: propagation delay, ps/mm.
U = imp.Stack(stackup.load_file(os.path.join(HERE, "4layer_homogeneous", "stackup.toml")),
              ["signal", "ground", "signal", "ground"])
er = 4.4
check("F homogeneous stripline L3 delay = sqrt(Er)/c", U.delay("L3", 0.15), PS_PER_MM_VACUUM * math.sqrt(er), 1e-4,
      "ps/mm", True)
for w in (0.17, 0.35):
    z_hj, ee_hj = imp.hammerstad_jensen(w, 0.2, er, 0.035)
    check("F mask-free microstrip L1 w=%.2f Z0 vs H-J" % w, U.z0("L1", w), z_hj, HJ_TOL, "ohm", True)
    check("F mask-free microstrip L1 w=%.2f delay vs H-J" % w, U.delay("L1", w), PS_PER_MM_VACUUM * math.sqrt(ee_hj),
          0.01, "ps/mm", True)
d1, d4, d6 = V.delay("L1", 0.15), V.delay("L4", 0.134), V.delay("L6", 0.15)
truth("F sgpsgs outer faster than inner", d1 < d4 and abs(d1 - d6) < 1e-9, "L1 %.3f L4 %.3f L6 %.3f" % (d1, d4, d6))
truth("F sgpsgs L4 between sqrt(4.4)/c and sqrt(4.6)/c",
      PS_PER_MM_VACUUM * math.sqrt(4.4) < d4 < PS_PER_MM_VACUUM * math.sqrt(4.6), "%.4f ps/mm" % d4)
# pinned 2026-11-30 (this solver, default grid, intl mask set), at the calculator's 50 ohm widths (issue 46)
check("F sgpsgs delay L1 w=0.15 (pinned)", d1, 6.0276, DELAY_PIN_TOL, "ps/mm")
check("F sgpsgs delay L4 w=0.134 (pinned)", d4, 7.1045, DELAY_PIN_TOL, "ps/mm")

# G: the command line.
code, out, err = cli("layers", "--board", board("6layer_sgpsgs"), "--target", "50")
rows = [l.split()[0] for l in out.splitlines() if "ps/mm" in l and l[:1] == "L"]
truth("G layers --board sgpsgs: exit 0, a row per signal layer", code == 0 and rows == ["L1", "L4", "L6"],
      "exit %s rows %s %s" % (code, rows, err.strip()))
code, out, err = cli("layers", "--board", board("6layer_no_plane_above_inner"), "--width", "0.1")
truth("G must fail: inner signal layer without a plane above", code == 2 and "L2" in err, "exit %s: %s" % (code, err.strip()))
code, out, err = cli("layers", "--board", board("4roles_on_6layer_stackup"), "--width", "0.1")
truth("G must fail: 4 roles on a 6-layer stackup", code == 2 and "4" in err and "6" in err, "exit %s: %s" % (code, err.strip()))
code, out, err = cli("z0", "--board", board("6layer_sgpsgs"), "--layer", "L3", "--width", "0.1")
truth("G must fail: z0 on the plane layer L3", code == 2 and "L3" in err, "exit %s: %s" % (code, err.strip()))
code, out, err = cli("z0", "--stackup", "JLC06161H-3313E", "--layer", "L4", "--width", "0.127")
truth("G z0 --stackup L4 prints Z0 and delay", code == 0 and "49.96" in out and "ps/mm" in out, out.strip().replace("\n", " | "))

dt = time.time() - t0
if fails:
    print("FAIL impedance: %d of %d checks failed in %.1f s: %s" % (len(fails), len(lines), dt, "; ".join(fails)))
else:
    print("OK impedance: %d checks passed in %.1f s" % (len(lines), dt))
print("\n".join(lines))
sys.exit(1 if fails else 0)
