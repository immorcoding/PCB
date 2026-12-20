"""Regression benchmark for the driver's `init` (the skeleton templates/skeleton and --from), the driver's pre-flight
(what a step lacks, NEEDS) and the profile-C template's rule areas and class nets taken from the board's data
(project.make_project's rule-area block, rules.fixture, templates/C-bga-065/rules_cases.py; issue 119).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.init.check [--full]

Works in out/bench_init/ of the repository (git-ignored; board folders are imported as packages, so they must be
inside it), deleted afterwards unless a check fails.

  A  `init fresh_board` (the default, the skeleton): the skeleton's files, the same set as the demo board's data
     files less its routes files and its rule file (structure kept); none of the demo board's references, nets, rule
     areas or chip names in any file; place.toml without parts, copper.sketch without a region, length_groups.json
     and the CSV files without rows; every key the pre-flight can name (build.need_keys of every step) has a line,
     commented or not, under its table in the data file it belongs to.
  B  the skeleton as written: every step (--dry-run, in-process build.main) exits 2 naming [layers] roles, no
     exception.
  C  the scheme filled in ([board] profile / template / stackup / lib, [layers] roles, by text edits): with --dry-run
     project, rules, pcb-update, checks exit 0; sch, layout, copper, route, finish, publish exit 2 with "step <name>:
     missing" and one of their keys; all exits 2 and runs none; checks without --dry-run exits 2 (no board file).
  D  make_project (KiCad's python): the board's rule file from templates/C-bga-065 with no area rule (a comment
     instead) and the len_rules markers; the template's rule file and rule cases name no board.
  E  three rule areas FINE_A, FINE_B, FINE_C added to place.toml and a rule of the board's own written above the
     area block: make_project rewrites only the block (bga_width / bga_clearance / bga_min_segment / _wide name each area with intersectsArea,
     bga_width_inside / bga_via with enclosedByArea; the board's rule and every byte outside the block kept); a second
     run writes nothing; the board's rule taken out again before F.
  F  rules.fixture on that board (KiCad DRC, about a minute): 0 mismatches; the third area's cases w12.3, w13.3,
     v06.3 placed; the shared-via exception's cases k03 ... k07 (issue 128) placed and as expected; the class-net cases (w07 ... w10) by their own nets (PWR_W07 ...), not a board's.
     --full also: the fixture on the board without rule areas (no area case; the crystal cases outside), 0 mismatches.
  G  `init --from templates/demo_board`: the demo board's data files, its name replaced, pins.csv byte for byte.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. About 2 minutes (--full: 3).
"""
import contextlib, csv, io, json, os, re, shutil, sys, tomllib

from Tools.KiCadDesignTools import build
from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.project import make_project

SCRATCH = "out/bench_init"
NAME = "fresh_board"
DEMO = os.path.join(paths.REPO, "templates", "demo_board")
SKEL = os.path.join(paths.REPO, "templates", "skeleton")
TPL = os.path.join(paths.TEMPLATES, "C-bga-065")
STEPS = [s for s in build.STEPS if s not in ("compare", "init")]
AREAS = ["FINE_A", "FINE_B", "FINE_C"]
SCHEME = [(r'^# profile = .*$', 'profile = "C"'), (r'^# template = .*$', 'template = "C-bga-065"'),
          (r'^# lib = .*$', 'lib = "fresh"'), (r'^# stackup = .*$', 'stackup = "JLC06161H-3313E"'),
          (r'^# roles = .*$', 'roles = ["signal", "ground", "signal", "signal", "power", "signal"]')]
# a key of each step that must be named when the scheme alone is filled in
NAMED = {"sch": "[schematic] pages", "layout": "[layout] decap_limit", "copper": "[copper] sketch",
         "route": "[route] group", "finish": "silk.toml [sizes]", "publish": "[publish] work", "fanout": "fan.toml"}


def files(d):
    out = set()
    for root, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", "out")]
        out |= {os.path.relpath(os.path.join(root, n), d).replace("\\", "/") for n in names}
    return out


def demo_tokens():
    """The demo board's own names: its references, nets, rule areas, chips."""
    place = tomllib.load(open(os.path.join(DEMO, "place.toml"), "rb"))
    toks = set(place["parts"]) | {a["name"] for a in place["rule_areas"]["areas"]} | \
           {a["no_pour"] for a in place["rule_areas"]["areas"]}
    toks |= {r["signal"] for r in csv.DictReader(open(os.path.join(DEMO, "pins.csv"), encoding="utf-8")) if r["signal"]}
    toks |= {r["net"] for r in csv.DictReader(open(os.path.join(DEMO, "swap.csv"), encoding="utf-8"))}
    board = tomllib.load(open(os.path.join(DEMO, "board.toml"), "rb"))
    toks |= set(board["finish"]["fiducials"]["top"]) | {"+3V3", "STM32", "H743", "SDRAM", "FMC_", "HSE_", "VCAP"}
    return toks


def keys_of(text):
    """{(table, key)} of a TOML file's lines, commented ones too: '[a.b]', '[[a.b]]', 'key =' under them."""
    out, table = set(), ""
    for l in text.splitlines():
        s = re.sub(r"^#\s?", "", l.strip())
        m = re.match(r"^\[\[?([\w.]+)\]\]?", s)
        if m:
            table = m.group(1)
            out.add(tuple(table.rsplit(".", 1)) if "." in table else ("", table))
            continue
        m = re.match(r"^([\w<>-]+)\s*=", s)
        if m:
            out.add((table, m.group(1)))
    return out


def documented(d, key):
    """A NEEDS key has a line in the data file it belongs to (commented or not)."""
    f, k = key.partition(":")[::2] if ":" in key else ("board.toml", key)
    if not k:
        return os.path.isfile(os.path.join(d, f))
    have = keys_of(open(os.path.join(d, f), encoding="utf-8").read())
    parts = k.split(".")
    return any((".".join(parts[:i]), parts[i]) in have for i in range(len(parts)))


def drive(*argv):
    """build.main in this process -> (exit code, output, the exception if one escaped)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code, exc = build.main(list(argv)), None
        except BaseException as e:               # noqa: a crash is what B and C look for
            code, exc = None, e
    return code, buf.getvalue(), exc


def edit(path, subs):
    s = open(path, encoding="utf-8").read()
    for a, b in subs:
        s, n = re.subn(a, b, s, count=1, flags=re.M)
        assert n == 1, (path, a)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


def area_block(text):
    m = make_project.AREA_BLOCK.search(text)
    return (text[:m.start()], m.group(0), text[m.end():]) if m else (text, "", "")


def fixture(board, out):
    r = heavy.kicad_py("Tools.KiCadDesignTools.rules.fixture", board, out, encoding="utf-8", errors="replace")
    text = open(os.path.join(out, "rules_fixture.txt"), encoding="utf-8").read() if os.path.isfile(
        os.path.join(out, "rules_fixture.txt")) else r.stdout + r.stderr
    return r.returncode, text


def main(full=False):
    fails = []
    want = lambda ok, text: ok or fails.append(text)
    parent = os.path.join(paths.REPO, *SCRATCH.split("/"))
    shutil.rmtree(parent, ignore_errors=True)
    d = os.path.join(parent, NAME)
    rel = SCRATCH + "/" + NAME
    try:
        # ---- A: the skeleton as init writes it
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = build.init(NAME, parent=SCRATCH)
        want(code == 0, "A init: exit %s\n%s" % (code, buf.getvalue()))
        got = files(d)
        want(got == files(SKEL), "A files %s, the skeleton has %s" % (sorted(got), sorted(files(SKEL))))
        structure = {f.replace("demo_board", NAME) for f in files(DEMO) if not re.match(r"routes_.*\.py$|.*\.kicad_dru$", f)}
        want(got == structure, "A not the demo board's structure: only here %s, only there %s"
             % (sorted(got - structure), sorted(structure - got)))
        toks = demo_tokens()
        for f in sorted(got):
            text = open(os.path.join(d, f), encoding="utf-8").read()
            hit = sorted(t for t in toks if re.search(r"(?<![\w+])%s(?![\w])" % re.escape(t), text)
                         or (t.endswith("_") and t in text))
            want(not hit, "A %s holds the demo board's %s" % (f, hit))
        place = tomllib.load(open(os.path.join(d, "place.toml"), "rb"))
        want(not place.get("parts") and not place.get("rule_areas", {}).get("areas"), "A place.toml has parts or areas")
        want(not re.search(r"^region\s", open(os.path.join(d, "copper.sketch"), encoding="utf-8").read(), re.M),
             "A copper.sketch has a region")
        lg = json.load(open(os.path.join(d, "length_groups.json"), encoding="utf-8"))
        want(lg["groups"] == lg["fixed"] == lg["sums"] == [], "A length_groups.json not empty")
        for c in ("pins.csv", "swap.csv"):
            want(len(open(os.path.join(d, c), encoding="utf-8").read().splitlines()) == 1, "A %s has rows" % c)
        keys = sorted({k for s in STEPS for k in build.need_keys(s)})
        undoc = [k for k in keys if not documented(d, k)]
        want(not undoc, "A keys the pre-flight names without a line in the data files: %s" % undoc)

        # ---- B: every step on the skeleton as written
        for s in STEPS:
            code, out, exc = drive(rel, s, "--dry-run")
            want(exc is None and code == 2 and "layers.roles" in out, "B %s: exit %s, %r\n%s" % (s, code, exc, out[-400:]))

        # ---- C: the scheme filled in
        edit(os.path.join(d, "board.toml"), SCHEME)
        for s in STEPS:
            code, out, exc = drive(rel, s, "--dry-run")
            if exc is not None or "Traceback" in out:
                want(False, "C %s crashed: %r\n%s" % (s, exc, out[-600:]))
            elif s in ("project", "rules", "pcb-update", "checks"):
                want(code == 0, "C %s: exit %s\n%s" % (s, code, out[-600:]))
            elif s == "all":
                want(code == 2 and "nothing run" in out and "step sch: missing" in out and "# dry run" not in out,
                     "C all: exit %s\n%s" % (code, out[-600:]))
            else:
                want(code == 2 and ("step %s: missing" % s) in out and NAMED[s] in out, "C %s: exit %s\n%s" % (s, code, out[-600:]))
        code, out, exc = drive(rel, "checks")
        want(exc is None and code == 2 and "no %s.kicad_pcb yet" % NAME in out, "C checks without a board: exit %s %r\n%s"
             % (code, exc, out[-400:]))

        # ---- D: the project files; the template names no board
        r = heavy.kicad_py("Tools.KiCadDesignTools.project.make_project", rel, encoding="utf-8", errors="replace")
        dru_path = os.path.join(d, NAME + ".kicad_dru")
        want(r.returncode == 0 and "no rule areas" in r.stdout, "D make_project: exit %d\n%s%s" % (r.returncode, r.stdout, r.stderr))
        dru = open(dru_path, encoding="utf-8").read() if os.path.isfile(dru_path) else ""
        head, block, tail = area_block(dru)
        want(block and "Area(" not in dru and "No rule areas" in block, "D rule file without areas:\n%s" % block)
        want("# >>> generated by Tools.KiCadDesignTools.rules.len_rules" in tail and tail.rstrip().endswith("# <<< generated"),
             "D no len_rules markers at the end of the rule file")
        for f in ("C-bga-065.kicad_dru", "rules_cases.py", "README.md", os.path.join("meta", "info.html")):
            hit = [t for t in ("BGA_MCU", "BGA_SDRAM", "HSE_", "FMC_", "+3V3") if t in open(os.path.join(TPL, f), encoding="utf-8").read()]
            want(not hit, "D templates/C-bga-065/%s names %s" % (f, hit))

        # ---- E: rule areas from place.toml; the board's own text kept
        own = '(rule "own_width"\n  (condition "A.Type == \'Track\' && A.NetClass == \'Default\'")\n  (constraint track_width (min 0.1016mm)))\n\n'
        dru = head + own + block + tail
        open(dru_path, "w", encoding="utf-8", newline="\n").write(dru)
        edit(os.path.join(d, "place.toml"), [(r"^\[rule_areas\]$", "[rule_areas]\nmargin = 1.0\nareas = [%s]" % ", ".join(
            '{ name = "%s", ref = "Q%d" }' % (a, i + 1) for i, a in enumerate(AREAS)))])
        r = heavy.kicad_py("Tools.KiCadDesignTools.project.make_project", rel, encoding="utf-8", errors="replace")
        new = open(dru_path, encoding="utf-8").read()
        h2, b2, t2 = area_block(new)
        want(r.returncode == 0 and "rewrote the rule-area block" in r.stdout, "E make_project: exit %d\n%s%s" % (r.returncode, r.stdout, r.stderr))
        want(h2 == head + own and t2 == tail, "E text outside the block changed")
        for a in AREAS:
            n_int, n_enc = b2.count("A.intersectsArea('%s')" % a), b2.count("A.enclosedByArea('%s')" % a)
            want(n_int == 4 and n_enc == 2, "E area %s: %d intersectsArea, %d enclosedByArea (4 and 2 expected)" % (a, n_int, n_enc))
        want(b2.count("(rule ") == 6, "E %d rules in the block (6 expected)" % b2.count("(rule "))
        r = heavy.kicad_py("Tools.KiCadDesignTools.project.make_project", rel, encoding="utf-8", errors="replace")
        want(open(dru_path, encoding="utf-8").read() == new and "rewrote" not in r.stdout, "E second run wrote the block again")
        open(dru_path, "w", encoding="utf-8", newline="\n").write(h2[:-len(own)] + b2 + t2)   # the fixture tests the profile's rules

        # ---- F: the rule fixture with these areas (and, --full, without)
        code, text = fixture(rel, os.path.join(d, "out", "fixture3"))
        first = text.splitlines()[0] if text else ""
        want(code == 0 and "0 项不符" in first, "F fixture, three areas: exit %s\n%s" % (code, "\n".join(
            l for l in text.splitlines() if l.startswith(("规则基准板", "FAIL", "规则区"))) or text[-800:]))
        for cid in ("w12.3", "w13.3", "v06.3", "w12 ", "v06 ", "k03 ", "k04 ", "k05 ", "k06 ", "k07 "):
            want(("ok   %s" % cid) in text, "F case %s not placed or not ok" % cid.strip())
        want("规则区（place.toml [rule_areas]）：%s" % "、".join(AREAS) in text, "F the fixture's rule areas line")
        nets = set(re.findall(r"\b(PWR_W0[78]|XTAL_W(?:09|10))\b", open(os.path.join(d, "out", "fixture3", "fixture.kicad_pcb"),
                                                                         encoding="utf-8").read()))
        want(nets == {"PWR_W07", "PWR_W08", "XTAL_W09", "XTAL_W10"}, "F class nets on the fixture board: %s" % sorted(nets))
        if full:
            edit(os.path.join(d, "place.toml"), [(r"^areas = \[.*\]$", "areas = []")])
            heavy.kicad_py("Tools.KiCadDesignTools.project.make_project", rel)
            code, text = fixture(rel, os.path.join(d, "out", "fixture0"))
            want(code == 0 and "0 项不符" in text.splitlines()[0] and "ok   w10 " in text and "ok   w04" not in text,
                 "F fixture, no area: exit %s\n%s" % (code, "\n".join(l for l in text.splitlines() if l.startswith(("规则基准板", "FAIL")))))

        # ---- G: --from the demo board
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = build.init("demo_copy", src="templates/demo_board", parent=SCRATCH)
        dc = os.path.join(parent, "demo_copy")
        want(code == 0, "G init --from: exit %s\n%s" % (code, buf.getvalue()))
        want(files(dc) == {f.replace("demo_board", "demo_copy") for f in files(DEMO) if not build_output(f)},
             "G files %s" % sorted(files(dc) ^ {f.replace("demo_board", "demo_copy") for f in files(DEMO)}))
        want(tomllib.load(open(os.path.join(dc, "board.toml"), "rb"))["board"]["name"] == "demo_copy", "G name not replaced")
        want(open(os.path.join(dc, "pins.csv"), "rb").read() == open(os.path.join(DEMO, "pins.csv"), "rb").read(),
             "G pins.csv changed")
    finally:
        if fails:
            print("FAIL init (%d); scratch kept: %s" % (len(fails), parent))
            print("\n".join("  " + f for f in fails))
        else:
            shutil.rmtree(parent, ignore_errors=True)
            print("OK init: the skeleton (structure of the demo board, no demo name, %d pre-flight keys documented), every "
                  "step on it names what it lacks, rule areas from place.toml into the rule file and the fixture (%s)%s, "
                  "--from the demo board" % (len(keys), ", ".join(AREAS), "; no area too" if full else ""))
    return 1 if fails else 0


def build_output(f):
    """A file of the demo folder that a build wrote (git-ignored), not a data file."""
    import fnmatch
    return any(fnmatch.fnmatch(p, g) for p in f.split("/") for g in build.GENERATED)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(full="--full" in sys.argv[1:] or os.environ.get("INIT_FULL") == "1"))
