"""Regression benchmark for the small supplies' windows of the BGA fan-out (issue 235, planning.fanout.window): the
window model on a hand-made state, one best-effort small supply whose strips have vias on both sides.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_window.check

Synthetic array (tests/fanout_caps/syn.py: pitch 0.65, via 0.30 / 0.15, hole to copper 0.2: a 0.2 track passes a strip
between two via sites only with one of them free): seven columns, rows A (GND x 6, then an empty
position), B (VA at B1, empty positions east of it), C (GND x 6, empty), D and E (balls without a net), F (signals
S1, S2); VA a best-effort [[track]] 0.2 on L4 leaving east. The
hand-made state: A_k's via at its south-east corner (k, 1), C_k's at its north-east corner (k, 2), so that every
strip of VA's row has a via on both sides; VA on its south-west corner site (0, 2), its path along row B to the east
rim; S1 / S2 on the field's bottom edge, their tracks up and east along the lattice rows of C and D (they start below
the window, rows B to D, so their paths there stay as they are and VA has no other row). The model solved in the
solver Python (case.py, through core.heavy):
   current  every free variable at the state's value breaks no row (variants B and A)
   B        the plane vias in the window free: C's vias move to their southern corners (row 3, not the field's edge),
            A's stay (their other corners are edge sites), VA is laid at 0.2 from its via to the rim (every step)
   A        the plane vias fixed: no step of VA can be at 0.2, nothing is laid, the state stays as it is (the case
            where the window's result is not kept)
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = ("\nA GND GND GND GND GND GND .\nB VA . . . . . .\nC GND GND GND GND GND GND .\nD - - - - - - -\nE - - - - - - -\n"
        "F S1 S2 - - - - -\n")
FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "B"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
       '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
       '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "S1", "S2"]\nsides = ["E"]\n')


def main():
    root = tempfile.mkdtemp(prefix="fanwin_")
    bad = []
    try:
        d = syn.folder(root, "w", ROWS, FAN, {})
        for _ in range(60):
            r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_window.case", d], cwd=paths.REPO,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
            if r.returncode != heavy.BUSY:
                break
            heavy.rest(10)
        said = heavy.decode(r.stdout or b"")
        if r.returncode != 0:
            print("FAIL fanout_window: the case exited %s\n%s" % (r.returncode, said))
            return 1
        out = json.loads([l for l in said.splitlines() if l.startswith("{")][-1])
        B, A = out["B"], out["A"]
        for v in ("B", "A"):
            if out[v]["current_broken"]:
                bad.append("current %s: the state breaks %d rows" % (v, out[v]["current_broken"]))
        moved_c = [n for n in (B["moved"] or {}).get("plane", []) if n.startswith("C")]
        if B["laid"] != ["B1"] or not B["wide"] or not all(B["wide"]) or not moved_c or any(n.startswith("A") for n in B["moved"]["plane"]):
            bad.append("B: laid %s, wide %s, plane vias moved %s" % (B["laid"], B["wide"], (B["moved"] or {}).get("plane")))
        if any(s_[1] in (0, 4) for s_ in B["new_sites"] or []):
            bad.append("B: a new via on the field's edge %s" % B["new_sites"])
        if A["laid"] or (A["moved"] or {}).get("plane") or A["same"] is not True:
            bad.append("A: laid %s, moved %s, state the same %s" % (A["laid"], A["moved"], A["same"]))
        if bad:
            print("FAIL fanout_window: " + "; ".join(bad))
            print(json.dumps(out, indent=1))
            return 1
        print("OK fanout_window: current state breaks no row (B, A); B: VA laid at 0.2 on all %d steps (%.2f mm), %d plane vias "
              "moved off its southern flank (%s); A: nothing laid, the state unchanged; model %d variables" % (
                  len(B["wide"]), B["at02"], len(B["moved"]["plane"]), ", ".join(B["moved"]["plane"]), B["vars"]))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
