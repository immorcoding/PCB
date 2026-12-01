"""Regression benchmark for project/make_project.py's stackup table: every number from the stackup file.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.make_project.check

  - The JLC06161H-3313E stackup (data/stackups/) gives the board's stackup table byte for byte as before: the block
    of tests/track_shape/6layer_empty/empty.kicad_pcb, which make_project wrote (loss tangent 0.02, mask 0, ENIG).
  - The same rows with another loss tangent, mask loss tangent and copper finish: those values in the table.
  - A stackup file without loss_tangent: the table stops and names the key (the stackup still loads: the impedance
    tool's own stackup files need no board table).
Pure text, no KiCad run. Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import os, re, sys, tomllib

from Tools.KiCadDesignTools.core import paths, stackup
from Tools.KiCadDesignTools.project import make_project

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    fails = []
    ref = open(os.path.join(HERE, "..", "track_shape", "6layer_empty", "empty.kicad_pcb"), encoding="utf-8").read()
    want = re.search(r"\t\t\(stackup\n.*?\n\t\t\)\n", ref, re.S).group(0)
    got = make_project.stackup_text(stackup.load("JLC06161H-3313E"))
    if got != want:
        fails.append("JLC06161H-3313E: the table differs from the fixture's\n%s\n---\n%s" % (got, want))
    data = tomllib.load(open(os.path.join(paths.DATA, "stackups", "JLC06161H-3313E.toml"), "rb"))
    data.update(loss_tangent=0.035, mask_loss_tangent=0.025, copper_finish="HAL lead-free")
    got = make_project.stackup_text(stackup.from_data("other", data))
    n_di = got.count("(loss_tangent 0.035)")
    if n_di != 7 or got.count("(loss_tangent 0.025)") != 2 or '(copper_finish "HAL lead-free")' not in got:
        fails.append("other values: %d dielectric sublayers at 0.035 (7 expected), mask and finish:\n%s" % (n_di, got))
    del data["loss_tangent"]
    try:
        make_project.stackup_text(stackup.from_data("bad", data, "bad.toml"))
        fails.append("no loss_tangent: no error")
    except stackup.StackupError as e:
        if "loss_tangent" not in str(e):
            fails.append("no loss_tangent: the message does not name it: %s" % e)
    if fails:
        print("FAIL make_project: " + "\n".join(fails))
        return 1
    print("OK make_project: the stackup table from the stackup file (JLC06161H-3313E as before; other loss tangents and "
          "finish written; a missing key named)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
