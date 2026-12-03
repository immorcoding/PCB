"""Regression benchmark for project/spec_check.py.

    python -m Tools.KiCadDesignTools.tests.spec_check.check        (any Python >= 3.11; no KiCad)

Exit 0 = pass. Prints one OK / FAIL line first (Tools.KiCadDesignTools.regress shows it), then one line per case.
Each case copies profile_c_6layer/ (a board folder: board.toml, DESIGN.md with a complete table "本板取值", the data files it names,
its own copy of the profile table) into a temp folder outside the repository, changes one thing and runs spec_check:
  A  complete table, every data source agrees -> exit 0, 14 sources compared
  B  one row's value empty -> exit 1;  C  one row missing -> exit 1;  J  the via-count item not split -> exit 1
  D  DESIGN.md contradicts the rule file;  E  the copper sketch contradicts DESIGN.md;  F  the layer roles differ;
     I  a source key that does not exist -> exit 1 each
  G  B with [board] spec_table = false -> exit 0 with warnings;  H  a data file not written yet -> exit 0, noted
  K  a row 不适用 -> exit 0
  M  the design file still under its old name SPEC.md -> exit 2, the rename named (issue 95)
  P  pending cells (issue 131): three of them, "待定：阶段 3" (蛇形起始摆幅, a row with a data source), "待定：阶段 4 / 6"
     (a row the profile does not have) and one without a stage (蛇形块两头的直线, only a gate's name):
     P0 no --stage -> exit 1, the stageless one named, the other two listed;  without the stageless one:
     P1 no --stage -> exit 0, 2 listed;  P2 --stage 2 -> exit 0, 2 listed, "齐全，2 格待定";
     P3 --stage 3 -> exit 1, only the stage-3 cell named;  P4 --stage 4 -> the same;  P6 --stage 6 -> exit 1, both named;
     PB a bare "待定" -> exit 1 (no stage);  PX --stage x -> exit 2
  L  the real profile C parses; templates/demo_board/DESIGN.md is complete against it (exit 0), and the template
     carries the split files OPEN.md and TOOLS.md, not SPEC.md / unverified.md (what build init copies)
Nothing is written into the repository.
"""
import contextlib, io, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.core import paths
from Tools.KiCadDesignTools.project import spec_check

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "profile_c_6layer")
results = []


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = spec_check.main(argv)
    return code, buf.getvalue()


def case(label, change=None, want_code=0, want=(), not_want=(), args=()):
    tmp = tempfile.mkdtemp(prefix="spec_check_")
    try:
        d = os.path.join(tmp, "board")
        shutil.copytree(FIX, d, ignore=shutil.ignore_patterns("__pycache__"))
        if change:
            change(d)
        code, out = run([d, "--profile", os.path.join(d, "profile.md")] + list(args))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [w for w in want if not re.search(w, out)] + ["(unwanted) " + w for w in not_want if re.search(w, out)]
    ok = code == want_code and not bad
    results.append((ok, "%s  exit %d (want %d)%s" % (label, code, want_code, "; missing: " + " | ".join(bad) if bad else "")))
    if not ok:
        results.append((False, "    " + out.replace("\n", "\n    ")))
    return out


def edit(name, old, new, count=1):
    def f(d):
        p = os.path.join(d, name)
        s = open(p, encoding="utf-8").read()
        assert old in s, (name, old)
        open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, new, count))
    return f


def both(*fs):
    def f(d):
        for g in fs:
            g(d)
    return f


out = case("A complete", want=[r"结论：齐全，和数据文件一致"], not_want=[r"FAIL"])
n = len(re.findall(r"，一致", out))
results.append((n == 14, "A  sources compared and agreeing: %d (want 14)" % n))

empty_amp = edit("DESIGN.md", "| 蛇形起始摆幅 | 0.5 mm |", "| 蛇形起始摆幅 |  |")
case("B empty value", empty_amp, 1, [r"FAIL  空：蛇形起始摆幅"])
case("C missing row", edit("DESIGN.md", "| 电源层块间的缝 | 0.5 mm | `copper.sketch:gap` | |\n", ""), 1, [r"FAIL  缺：电源层块间的缝"])
case("D DESIGN.md contradicts the rule file", edit("DESIGN.md", "不超过 1.27 mm（50 mil）", "不超过 1.0 mm"), 1,
     [r"FAIL  不一致：数据线组内等长：字节通道 0 .*kicad_dru:bench_lane0\.skew\.max 是 1\.27"])
case("E data contradicts DESIGN.md", edit("copper.sketch", "gap 0.5", "gap 0.6"), 1, [r"FAIL  不一致：电源层块间的缝.*copper\.sketch:gap 是 0\.6"])
case("F layer roles differ", edit("board.toml", '"signal", "power", "signal"]', '"signal", "ground", "signal"]'), 1,
     [r"FAIL  不一致：信号层数.*board\.toml:layers\.roles"])
case("I source key missing", edit("length_groups.json", '"bench_window"', '"other_window"'), 1,
     [r"FAIL  读不了：地址命令对时钟 .*no element with rule=bench_window"])
case("J via-count item not split", edit("DESIGN.md", "| 过孔数上限：哪些线 | D0–D7、DM0、CK | — | |\n", ""), 1, [r"FAIL  缺：过孔数上限 要分成"])
case("G spec_table = false", both(empty_amp, edit("board.toml", 'template = "C-bga-065"', 'template = "C-bga-065"\nspec_table = false')), 0,
     [r"warn  空：蛇形起始摆幅", r"只警告"], [r"FAIL"])
case("H routes file not written yet", lambda d: os.remove(os.path.join(d, "routes_bus.py")), 0,
     [r"数据源 routes_bus\.py:TUNING\.amp：routes_bus\.py 还没有，没比", r"结论：齐全"])
case("K 不适用", edit("DESIGN.md", "| 平面上过孔避让连成的槽 | 不设长度上限，只报数 |", "| 平面上过孔避让连成的槽 | 不适用 |"), 0, [r"      平面上过孔避让连成的槽：不适用"])

case("M old name SPEC.md", lambda d: os.rename(os.path.join(d, "DESIGN.md"), os.path.join(d, "SPEC.md")), 2,
     [r"no DESIGN\.md in .*SPEC\.md.*rename"])

# P: pending cells (issue 131)
pend3 = edit("DESIGN.md", "| 蛇形起始摆幅 | 0.5 mm |", "| 蛇形起始摆幅 | 待定：阶段 3（等长的规范化关口） |")
pend46 = edit("DESIGN.md", "| 平面上过孔避让连成的槽 | 不设长度上限，只报数 | — | |\n",
              "| 平面上过孔避让连成的槽 | 不设长度上限，只报数 | — | |\n| 本板附加：DQS 对 CK | 待定：阶段 4 / 6；按颗粒分别比 | — | |\n")
pend_none = edit("DESIGN.md", "| 蛇形块两头的直线 | 0.7 mm |", "| 蛇形块两头的直线 | 待定：等长的规范化关口 |")
two = both(pend3, pend46)
LIST3 = r"      蛇形起始摆幅 → 阶段 3\n"
LIST46 = r"      本板附加：DQS 对 CK → 阶段 4 / 6\n"
DUE3 = r"FAIL  到期仍待定：蛇形起始摆幅 等阶段 3"
DUE46 = r"FAIL  到期仍待定：本板附加：DQS 对 CK 等阶段 4 / 6"
case("P0 three pending, no --stage", both(two, pend_none), 1,
     [r"FAIL  待定没写阶段：蛇形块两头的直线", LIST3, LIST46, r"待定 2 格", r"结论：1 处不合格.*另有 2 格待定"], [r"FAIL  到期"])
case("P1 two pending, no --stage", two, 0, [LIST3, LIST46, r"待定 2 格（.*没给 --stage", r"结论：齐全，2 格待定，和数据文件一致"],
     [r"FAIL", r"routes_bus\.py:TUNING\.amp"])
case("P2 --stage 2", two, 0, [LIST3, LIST46, r"按阶段 2 做完来查", r"结论：齐全，2 格待定"], [r"FAIL"], args=["--stage", "2"])
case("P3 --stage 3", two, 1, [DUE3, LIST46, r"结论：1 处不合格.*另有 1 格待定"], [DUE46, LIST3], args=["--stage", "3"])
case("P4 --stage 4", two, 1, [DUE3, LIST46, r"结论：1 处不合格"], [DUE46], args=["--stage", "4"])
case("P6 --stage 6", two, 1, [DUE3, DUE46, r"结论：2 处不合格（exit 1）\n"],[r"待定 \d 格"], args=["--stage", "6"])
case("PB bare 待定", edit("DESIGN.md", "| 蛇形起始摆幅 | 0.5 mm |", "| 蛇形起始摆幅 | 待定 |"), 1, [r"FAIL  待定没写阶段：蛇形起始摆幅"])
case("PX --stage x", two, 2, [r"--stage x: the stage is an integer"], args=["--stage", "x"])

real = os.path.join(paths.REPO, "docs", "rule-profiles", "C-bga-065.md")
items = spec_check.profile_items(real)
results.append(("信号层数" in items and "过孔数上限" in items and len(items) >= 12, "L  real profile C: %d items" % len(items)))
code, out = run([os.path.join(paths.REPO, "templates", "demo_board"), "--profile", real])
results.append((code == 0 and "结论：齐全" in out, "L  templates/demo_board/DESIGN.md against the real profile: exit %d" % code))
tpl = os.path.join(paths.REPO, "templates", "demo_board")
has = sorted(n for n in ("DESIGN.md", "OPEN.md", "TOOLS.md", "SPEC.md", "unverified.md") if os.path.isfile(os.path.join(tpl, n)))
results.append((has == ["DESIGN.md", "OPEN.md", "TOOLS.md"], "L  templates/demo_board has %s (want DESIGN.md, OPEN.md, TOOLS.md)" % ", ".join(has)))

fails = [r for r in results if not r[0]]
print("%s spec_check: %d checks, %d failed" % ("OK" if not fails else "FAIL", sum(1 for r in results if not r[1].startswith("    ")), len(fails)))
for ok, line in results:
    print(("ok    " if ok else "FAIL  ") + line if not line.startswith("    ") else line)
sys.exit(1 if fails else 0)
