"""Regression benchmark for project/make_project.py: the stackup table from the stackup file, the pairs' net classes.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.make_project.check

  - The JLC06161H-3313E stackup (data/stackups/) gives the board's stackup table byte for byte as before: the block
    of tests/track_shape/6layer_empty/empty.kicad_pcb, which make_project wrote (loss tangent 0.02, mask 0, ENIG).
  - The same rows with another loss tangent, mask loss tangent and copper finish: those values in the table.
  - A stackup file without loss_tangent: the table stops and names the key (the stackup still loads: the impedance
    tool's own stackup files need no board table).
  - A board folder in a temp folder (template C-bga-065, whose pair classes have diff_pair_via_gap 0.25) with two
    [project.diff_pairs] (width / gap / via_gap 0.104 / 0.15 / 0.20 and 0.11 / 0.13 / 0.33) and a class on each
    (diff_pair = ...): the .kicad_pro's classes carry the pair's width as track and pair width, its gap and its via_gap
    (diff_pair_via_gap 0.20 and 0.33, not the template's 0.25; issue 132), and the pair list holds both.
Pure text, no KiCad run. Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import json, os, re, shutil, sys, tempfile, tomllib

from Tools.KiCadDesignTools.core import config, paths, stackup
from Tools.KiCadDesignTools.project import make_project

HERE = os.path.dirname(os.path.abspath(__file__))
PAIRS_TOML = """[board]
name = "pairs"
template = "C-bga-065"
[layers]
roles = ["signal", "ground", "power", "signal", "ground", "signal"]
[project.diff_pairs]
outer = { width = 0.104, gap = 0.15, via_gap = 0.2 }
inner = { width = 0.11, gap = 0.13, via_gap = 0.33 }
[netclasses]
PAIR_OUTER = { diff_pair = "outer", priority = 10 }
PAIR_INNER = { diff_pair = "inner", priority = 11, clearance = 0.127 }
"""
WANT_CLASSES = {"PAIR_OUTER": {"track_width": 0.104, "diff_pair_width": 0.104, "diff_pair_gap": 0.15, "diff_pair_via_gap": 0.2},
                "PAIR_INNER": {"track_width": 0.11, "diff_pair_width": 0.11, "diff_pair_gap": 0.13, "diff_pair_via_gap": 0.33}}


def pairs_check(fails):
    """The pairs' net classes in the .kicad_pro of a board folder in a temp folder."""
    tmp = tempfile.mkdtemp(prefix="make_project_")
    try:
        open(os.path.join(tmp, "board.toml"), "w", encoding="utf-8").write(PAIRS_TOML)
        cfg = config.load(tmp)
        make_project.make_pro(cfg, cfg.pro)
        d = json.load(open(cfg.pro, encoding="utf-8"))
        cls = {c["name"]: c for c in d["net_settings"]["classes"]}
        for name, want in WANT_CLASSES.items():
            got = {k: cls.get(name, {}).get(k) for k in want}
            if got != want:
                fails.append("class %s: %r, expected %r" % (name, got, want))
        dims = d["board"]["design_settings"]["diff_pair_dimensions"]
        want = [{"gap": 0.0, "via_gap": 0.0, "width": 0.0}, {"gap": 0.15, "via_gap": 0.2, "width": 0.104},
                {"gap": 0.13, "via_gap": 0.33, "width": 0.11}]
        if dims != want:
            fails.append("diff_pair_dimensions %r, expected %r" % (dims, want))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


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
    pairs_check(fails)
    if fails:
        print("FAIL make_project: " + "\n".join(fails))
        return 1
    print("OK make_project: the stackup table from the stackup file (JLC06161H-3313E as before; other loss tangents and "
          "finish written; a missing key named); pair classes with the pairs' width, gap and via gap (issue 132)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
