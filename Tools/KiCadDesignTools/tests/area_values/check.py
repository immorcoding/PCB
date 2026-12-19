"""Regression benchmark for each rule area's own in-area values (issue 130): place.toml [rule_areas] width / via /
clearance, project.make_project's groups of rules, the reader (core.config rules(): area(name), area_at(x, y), the
scalars), the profile's rule cases and the fixture's table.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.area_values.check

Works in out/bench_area_values/ of the repository (git-ignored; board folders are imported as packages), deleted
afterwards unless a check fails. Fixture three_areas_6layer/: a profile-C board with three rule areas, AREA_A without
values (the template's: track exactly 0.09, via 0.30 / 0.15, clearance 0.09), AREA_B with track 0.09 to 0.1016,
AREA_C with track exactly 0.1016, via 0.40 / 0.20, clearance 0.127.

  A  Generation (pure Python): make_project writes three groups, rule by rule (bga_width, bga_width_g2, bga_width_g3,
     bga_width_inside ... bga_clearance_g3), each naming its own area, the template's values where an area gives
     none (AREA_B's via and clearance), the annular ring of AREA_C (0.40 - 0.20) / 2 = 0.1; the rest of the file the
     template's. With no area values (the same areas, keys taken out) the block is the one written before issue 130,
     byte for byte (the old algorithm below), and so is the demo board's rule file's block; areas that all give the
     template's values explicitly: the same bytes; areas that all give one other set: one group, the template's
     rule names, the other values.
  B  Reading: cfg.rules().area(name) for each area as place.toml says; w_area / clr_area / via_area raise ConfigError
     pointing to area(name); the same values written in place.toml but the rule file not written again (AREA_C's
     clearance changed): ConfigError naming make_project; a malformed width ([0.1016, 0.09]): ConfigError.
  C  busroute's per-area pieces: split_widths thins a track to each area's own width (0.09 in AREA_A, none in AREA_C
     where the in-area width 0.1016 is the class width), via_size takes the area's via, the clearance of
     busroute.checks the area's own.
  D  The rule fixture on the board (KiCad DRC, about a minute): 0 mismatches, every rule matched, no rule untriggered;
     the table of the ticket, cases t1 .. t7 in each area (three_areas_6layer/rules_cases.py), read back from the
     fixture's report and printed; area_at() on the fixture board's own rule areas.
  E  The board has a core block (board.toml [core], core/length_groups.json with one group, core_window; issue 147:
     the fixture crashed on such a board, its `with open(...) as f` rebinding the fixture f): D passes on it; the
     fixture's own length_groups.json is cfg.length_groups() (the block's group carried over) and its report has
     len_rules' line "core_window: 没有生成" (no rule: the group's reference net is on no fixture board).
  K  Issue 266, min_seg_k from one source: without a key the profile's 0.7 is what bga_dump writes (Profile.from_project)
     and what the rule file's bga_min_segment / bga_min_segment_wide hold for each area (0.7 x 0.09 / 0.09, 0.09 /
     0.1016, 0.1016 / 0.1016); with place.toml [rule_areas] min_seg_k = 1.0 and the project step, 1.0 in both; the key
     changed and the rule file not written again: ConfigError naming make_project; min_seg_k = 0 refused.
Prints `OK ...` (then the measured table) or `FAIL ...`; exit code 0 = pass.
"""
import contextlib, io, json, os, re, shutil, sys

from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.project import make_project
from Tools.KiCadDesignTools.routing.busroute import checks as br_checks, routes as br_routes
from Tools.KiCadDesignTools.routing.busroute.profile import AreaValues, Profile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = "three_areas_6layer"
SCRATCH = "out/bench_area_values"
AREAS = ["AREA_A", "AREA_B", "AREA_C"]
WANT = {"AREA_A": AreaValues(0.09, 0.09, 0.09, (0.3, 0.15)), "AREA_B": AreaValues(0.09, 0.1016, 0.09, (0.3, 0.15)),
        "AREA_C": AreaValues(0.1016, 0.1016, 0.127, (0.4, 0.2))}
NAMES = [r + s for r in ("bga_width", "bga_width_inside", "bga_via", "bga_clearance", "bga_min_segment", "bga_min_segment_wide") for s in ("", "_g2", "_g3")]
# the ticket's table: case -> (AREA_A, AREA_B, AREA_C); "ok" passes, else the rule that must report it
TABLE = [("t1", "线宽 0.09", ("ok", "ok", "bga_width_inside_g3")),
         ("t2", "线宽 0.1016", ("bga_width_inside", "ok", "ok")),
         ("t3", "线宽 0.11", ("bga_width_inside", "bga_width_inside_g2", "bga_width_inside_g3")),
         ("t4", "过孔 0.30 / 0.15", ("ok", "ok", "bga_via_g3")),
         ("t5", "过孔 0.40 / 0.20", ("ok", "ok", "ok")),
         ("t6", "两条线间距 0.10", ("ok", "ok", "bga_clearance_g3")),
         ("t7", "两条线间距 0.13", ("ok", "ok", "ok"))]


def old_block(tpl, areas):
    """The rule-area block as make_project wrote it before issue 130 (kept here to prove the bytes did not change)."""
    m = make_project.AREA_BLOCK.search(tpl)
    lines = [l for l in m.group(0).rstrip("\n").split("\n") if not l.startswith("#:")]
    head, body, end = lines[0], "\n".join(lines[1:-1]), lines[-1]
    body = make_project.AREA_SLOT.sub(lambda s: "(%s)" % " || ".join("%s.%s('%s')" % (s.group(1), s.group(2), a) for a in areas), body)
    return "%s\n# Rule areas (place.toml [rule_areas]): %s\n%s\n%s\n" % (head, ", ".join(areas), body, end)


def set_areas(d, text):
    """place.toml's areas list replaced by `text` (the lines between `areas = [` and `]`)."""
    p = os.path.join(d, "place.toml")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"(?ms)^areas = \[\n.*?^\]\n", "areas = [\n%s]\n" % text, s, count=1)
    open(p, "w", encoding="utf-8", newline="\n").write(s)


def make(d):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        code = make_project.main([d])
    return code, buf.getvalue()


def block_of(d):
    cfg = config.load(d)
    return make_project.AREA_BLOCK.search(open(cfg.dru, encoding="utf-8").read()).group(0)


def generation(d, tpl, fails):
    want = lambda ok, text: ok or fails.append(text)
    code, out = make(d)
    want(code == 0 and "in-area values by group" in out, "A make_project: exit %s\n%s" % (code, out))
    cfg = config.load(d)
    text = open(cfg.dru, encoding="utf-8").read()
    blk = make_project.AREA_BLOCK.search(text).group(0)
    from Tools.KiCadDesignTools.rules import drc_probe
    rules = drc_probe.parse_rules(blk)
    want([r[0] for r in rules] == NAMES, "A rule names in the block: %r" % [r[0] for r in rules])
    for name, cond, _ in rules:
        k = {"": 0, "_g2": 1, "_g3": 2}[re.search(r"(_g\d)?$", name).group(0)]
        named = re.findall(r"Area\('([^']+)'\)", cond)
        want(named == [AREAS[k]], "A %s names %r, expected [%r]" % (name, named, AREAS[k]))
    want("(constraint annular_width (min 0.1mm))" in blk and blk.count("(constraint annular_width (min 0.075mm))") == 2,
         "A annular rings: AREA_C 0.1, the others the template's 0.075")
    outside = make_project.AREA_BLOCK.sub("", text)
    want(outside == make_project.AREA_BLOCK.sub("", tpl), "A the rule file outside the block is not the template's")
    # no area values: the block of before issue 130, byte for byte
    keep = open(os.path.join(d, "place.toml"), encoding="utf-8").read()
    for label, lines in (("no values", "".join('    { name = "%s" },\n' % a for a in AREAS)),
                         ("the template's values given", "".join(
                             '    { name = "%s", width = [0.09, 0.09], via = [0.30, 0.15], clearance = 0.09 },\n' % a for a in AREAS))):
        set_areas(d, lines)
        make(d)
        want(block_of(d) == old_block(tpl, AREAS), "A %s: the block differs from the one before issue 130" % label)
    set_areas(d, "".join('    { name = "%s", width = [0.1016, 0.1016], clearance = 0.127 },\n' % a for a in AREAS))
    make(d)
    b1 = block_of(d)
    want([r[0] for r in drc_probe.parse_rules(b1)] == ["bga_width", "bga_width_inside", "bga_via", "bga_clearance", "bga_min_segment",
                                                        "bga_min_segment_wide"]     # issue 228 round 4: the shortest segment
         and "(min 0.1016mm) (opt 0.1016mm) (max 0.1016mm)" in b1 and "(constraint clearance (min 0.127mm))" in b1,
         "A one group of other values: %s" % b1)
    open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(keep)
    make(d)
    # the demo board's rule file: its block is what make_project writes for it now
    demo = config.load(os.path.join(paths.REPO, "templates", "demo_board"))
    dt = open(demo.dru, encoding="utf-8").read()
    want(make_project.area_block(tpl, demo.rule_areas(), make_project.area_groups(demo, tpl)) ==
         make_project.AREA_BLOCK.search(dt).group(0), "A the demo board's rule-area block would change")


def reading(d, fails):
    want = lambda ok, text: ok or fails.append(text)
    cfg = config.load(d)
    pr = cfg.rules()
    for a in AREAS:
        want(pr.area(a) == WANT[a], "B area(%s) = %r, expected %r" % (a, pr.area(a), WANT[a]))
    for k in ("w_area", "clr_area", "via_area"):
        try:
            v = getattr(pr, k)
            want(False, "B %s read as %r with three different areas" % (k, v))
        except config.ConfigError as e:
            want("area(name)" in str(e), "B %s: %s" % (k, e))
    want(pr.uniform() is None, "B uniform() with three different areas")
    keep = open(os.path.join(d, "place.toml"), encoding="utf-8").read()
    try:
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(keep.replace("clearance = 0.127", "clearance = 0.15"))
        try:
            config.load(d).rules()
            want(False, "B a rule file older than place.toml read without a word")
        except config.ConfigError as e:
            want("make_project" in str(e) and "AREA_C" in str(e), "B stale rule file: %s" % e)
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(keep.replace("[0.09, 0.1016]", "[0.1016, 0.09]"))
        try:
            config.load(d).rules()
            want(False, "B width = [0.1016, 0.09] accepted")
        except config.ConfigError as e:
            want("AREA_B" in str(e) and "min <= max" in str(e), "B malformed width: %s" % e)
    finally:
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(keep)
    return pr


def seg_k(d, fails):
    """Issue 266: the shortest-segment factor from one source. Without a key, the profile's 0.7: what bga_dump writes
    into geo.json (rules.min_seg_k = Profile.from_project(board).min_seg_k) and the rule file's bga_min_segment /
    bga_min_segment_wide of each area (k x its narrowest / widest width, as Profile reads them back) agree; with
    place.toml [rule_areas] min_seg_k = 1.0 and the project step again, both 1.0; the key changed and the rule file not
    written again: ConfigError naming make_project; min_seg_k = 0: refused."""
    want = lambda ok, text: ok or fails.append(text)
    said = []
    keep = open(os.path.join(d, "place.toml"), encoding="utf-8").read()
    try:
        for key, k in ((None, 0.7), (1.0, 1.0)):
            text = keep if key is None else keep.replace("[rule_areas]\n", "[rule_areas]\nmin_seg_k = %s\n" % key, 1)
            open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(text)
            make(d)
            cfg = config.load(d)
            pr = Profile.from_project(cfg.pcb)                  # bga_dump's
            cfg.rules()                                         # (the rule file written for this key: no ConfigError)
            segs = {a: pr.area_seg.get(a) for a in AREAS}
            ok = abs(pr.min_seg_k - k) < 1e-9 and all(
                abs(segs[a]["seg"] - round(k * WANT[a].w, 6)) < 1e-9 and abs(segs[a]["seg_wide"] - round(k * WANT[a].w_max, 6)) < 1e-9 for a in AREAS)
            want(ok, "K min_seg_k %s: geo %s, the rule file %r" % (key, pr.min_seg_k, segs))
            said.append("%g: %s" % (k, ", ".join("%s %g / %g" % (a, segs[a]["seg"], segs[a]["seg_wide"]) for a in AREAS)))
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(
            keep.replace("[rule_areas]\n", "[rule_areas]\nmin_seg_k = 0.8\n", 1))
        try:
            config.load(d).rules()
            want(False, "K min_seg_k changed, the rule file not written again: read without a word")
        except config.ConfigError as e:
            want("make_project" in str(e) and "min_seg_k" in str(e), "K stale shortest segment: %s" % e)
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(
            keep.replace("[rule_areas]\n", "[rule_areas]\nmin_seg_k = 0\n", 1))
        try:
            config.load(d).min_seg_k()
            want(False, "K min_seg_k = 0 accepted")
        except config.ConfigError as e:
            want("above 0" in str(e), "K min_seg_k = 0: %s" % e)
    finally:
        open(os.path.join(d, "place.toml"), "w", encoding="utf-8", newline="\n").write(keep)
        make(d)
    return "; ".join(said)


def busroute(pr, fails):
    want = lambda ok, text: ok or fails.append(text)
    areas = {"AREA_A": (10, 10, 22, 22), "AREA_C": (30, 10, 40, 25)}
    # a track from inside AREA_A out and on into AREA_C, class width 0.1016: thin in A (and `extend` beyond it), in C
    # the in-area width is the class width, nothing to thin
    w_in = br_routes.area_widths(pr, areas)
    got = br_routes.split_widths([(15.0, 16.0), (35.0, 16.0)], areas, w_in, 0.1016, 0.3, 0.1)
    want([(a[0], c[0], w) for a, c, w in got] == [(15.0, 22.3, 0.09), (22.3, 35.0, 0.1016)], "C split_widths %r" % got)
    want(br_routes.via_size(pr, areas, "X", (15.0, 15.0)) == (0.3, 0.15) and br_routes.via_size(pr, areas, "X", (35.0, 15.0)) == (0.4, 0.2),
         "C via_size per area")
    want(br_checks.area_clr(pr, ["AREA_A"]) == 0.09 and br_checks.area_clr(pr, ["AREA_C"]) == 0.127
         and br_checks.area_clr(pr, ["AREA_A", "AREA_C"]) == 0.127, "C busroute clearance per area")


def fixture(d, out, fails):
    want = lambda ok, text: ok or fails.append(text)
    r = heavy.kicad_py("Tools.KiCadDesignTools.rules.fixture", d, out, encoding="utf-8", errors="replace")
    path = os.path.join(out, "rules_fixture.txt")
    text = open(path, encoding="utf-8").read() if os.path.isfile(path) else r.stdout + r.stderr
    first = text.splitlines()[0] if text else ""
    want(r.returncode == 0 and re.search(r"，0 项不符$", first), "D fixture: exit %d\n%s" % (r.returncode, "\n".join(
        l for l in text.splitlines() if l.startswith(("规则基准板", "FAIL")))))
    want("没有被任何用例触发过的规则：无" in text, "D rules no case triggered: %s" % next(
        (l for l in text.splitlines() if l.startswith("没有被任何用例触发过的规则")), "(line missing)"))
    m = re.search(r"基准板上每条规则都匹配到对象：(\d+) 条规则，空匹配 (\d+) 条", text)
    want(m and m.group(2) == "0", "D dru_match on the fixture board: %s" % (m.group(0) if m else "(line missing)"))
    # the table, read back from the report: "<ok|FAIL> t1.A 规则区 AREA_A 内线宽 0.09：<violations>"
    rows, bad = [], 0
    for cid, what, exp in TABLE:
        cells = []
        for a, e in zip(AREAS, exp):
            line = next((l for l in text.splitlines() if re.match(r"^(ok|FAIL) +%s\.%s " % (cid, a[-1]), l)), None)
            if line is None:
                cells.append("missing"); bad += 1
                continue
            got = line.split("：", 1)[1].split("  <--")[0]
            rule = re.findall(r"（([^）]+)）", got)
            cell = "过" if got == "无违规" else "报 " + "、".join(sorted(set(rule)))
            ok = line.startswith("ok") and ((e == "ok") == (got == "无违规")) and (e == "ok" or set(rule) == {e})
            bad += not ok
            cells.append(cell + ("" if ok else " <-- 预期 %s" % ("过" if e == "ok" else "报 " + e)))
        rows.append("%s %-14s | %s" % (cid, what, " | ".join(cells)))
    want(not bad, "D table: %d cells not as expected" % bad)
    # E: the core block's length group carried into the fixture
    lg = os.path.join(out, "length_groups.json")
    got = json.load(open(lg, encoding="utf-8")) if os.path.isfile(lg) else None
    want(got is not None and got == config.load(d).length_groups() and [g["rule"] for g in got.get("groups", [])] == ["core_window"],
         "E the fixture's length_groups.json: %r, expected the board's with the core block's group core_window" % (got,))
    want("core_window: 没有生成" in text, "E len_rules' line of the core block's group missing in the fixture's report")
    m = re.search(r"规则基准板：(\d+) 个用例", first)
    return rows, int(m.group(1)) if m else None, text


def where(out, fails):
    want = lambda ok, text: ok or fails.append(text)
    pr = Profile.from_project(os.path.join(out, "fixture.kicad_pcb"))
    got = [pr.area_at(*p) for p in ((12, 12), (35, 15), (90, 8), (50, 50), (22.0, 15.0))]
    want(got == ["AREA_A", "AREA_B", "AREA_C", None, "AREA_A"], "D area_at on the fixture board: %r" % got)


def main():
    fails = []
    parent = os.path.join(paths.REPO, *SCRATCH.split("/"))
    shutil.rmtree(parent, ignore_errors=True)
    d = os.path.join(parent, FIXTURE)
    shutil.copytree(os.path.join(HERE, FIXTURE), d, ignore=shutil.ignore_patterns("__pycache__"))
    tpl = open(os.path.join(paths.TEMPLATES, "C-bga-065", "C-bga-065.kicad_dru"), encoding="utf-8").read()
    rows, n, ks = [], None, ""
    try:
        generation(d, tpl, fails)
        pr = reading(d, fails)
        ks = seg_k(d, fails)
        busroute(pr, fails)
        out = os.path.join(d, "out", "rules")
        rows, n, _ = fixture(d, out, fails)
        where(out, fails)
    except Exception as e:                       # noqa: reported as a failure with its type
        import traceback
        fails.append("exception %s: %s\n%s" % (type(e).__name__, e, traceback.format_exc()))
    head = "%s area_values: three rule areas in three groups (%s), %s fixture cases on a board with a core block; min_seg_k " \
           "(geo = the rule file's shortest segments) %s" % (
        "FAIL" if fails else "OK", "; ".join("%s %g-%g / %g / %g %g" % (a, v.w, v.w_max, v.clr, *v.via) for a, v in WANT.items()), n, ks)
    print(head)
    print("  case                  | AREA_A | AREA_B | AREA_C")
    for r in rows:
        print("  " + r)
    for f in fails:
        print("  " + f)
    if not fails:
        shutil.rmtree(parent, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
