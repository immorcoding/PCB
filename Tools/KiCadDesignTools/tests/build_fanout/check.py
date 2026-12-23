"""Regression benchmark for the driver's fanout step (issue 276): the fan-out stage's seven sub-steps (dump, plan,
assign, geometry, draw, drc, check) as one step on a board without route groups.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.build_fanout.check [--quick]

Works in out/bench_build_fanout/ of the repository (git-ignored; board folders are imported as packages, so they must
be inside it), deleted afterwards unless a check fails. Two copies of templates/demo_board (build init --from), each
with this folder's fan.toml (U1 of the demo board, from the guide's dry run), board.toml without its [[route.group]]
tables and with [power] nets (the guide's supply nets +3V3, VCAP1, VCAP2), place.toml without the back-side parts the fan-out places (C3 C4 C5 C6 C10 C11); the template itself is
not changed.

  S  the command sequence (--dry-run, in-process build.main, on the copy with only its project files): every
     sub-step in order with its commands (bga_dump under KiCad's python; plan, assign, geometry under the solver's
     Python; boardtext unfill and strip fanout, planning.fanout.draw --check; kicad-cli pcb drc --refill-zones
     --save-board, make_project; planning.fanout.check); --only assign; --from geometry --upto drc; --upto plan; plan
     "not needed" without [[bga.<ref>.supply]]; wrong options exit 2 before anything; the route step refuses the
     board ([route] group) while fanout takes it. Issue 291: --bga U1 runs assign as asked for and passes --bga U1
     to it; --bga with a name fan.toml has no [bga] table for, with a range without assign, on another step: exit 2.
     Issue 310: --from level2 / U1:product runs from assign on and passes the stage, --state, --accept and the states'
     folder to it; an unknown stage, --state / --accept without one: exit 2.
  P  the pre-flight: no fan.toml; place.toml [rule_areas] with an in-area width the rule file does not have, and with
     an area the rule file has no rule for: exit 2, the project step named.
  O  the out-of-date logic on stand-in products (no solver, no KiCad): with every product newer than its inputs and
     a record of each run, all seven up to date and the recorded exit codes in the step's line; an input rewritten
     with the same content: still up to date; fan.toml changed: plan, assign, geometry, draw, check run, the dump does
     not; place.toml changed: the dump and the check run, the rest only when the dump's product changes ("up to date
     now"); the board changed by another hand: draw, drc and check run, the dump and the solve do not; a run broken
     off in draw: draw again; a record that did not run through, a missing product, --force; no state.json: the times
     alone; the step's own writes recorded for that sub-step and those before it, not after. Issue 291 (assign's
     command stood in for): a --bga assign records `bga` (solved, kept, the kept ones whose data it could not check)
     and the next plain run takes assign as up to date, saying so; one that does not run through and wrote nothing
     leaves the product and the record as they were.
     Issue 318: assign crashed (its own exit code), or exited with a verdict's code without writing its product: no later
     sub-step runs, the step says that no product was made and prints no numbers, the earlier product and its record
     stay as they were; a verdict with the product written lets them run as before.
  R  the real pass (KiCad, the solver: about 2-3 minutes; --quick leaves it out): project, sch, pcb-update, placement
     by their tools on the second copy, then `build <copy> fanout` (a child process): every sub-step ran with a
     verdict code, the products and the logs under out/fanout/ written (issue 301: assign.progress.log there, one run
     header, its solve lines; no fan_assign.live.log beside the products), one line per BGA and the DRC / check line last,
     the exit code the first failing sub-step's (summary.json), the fan-out check's `reserve` item without a
     failure (issue 278: the fill puts no other net's via on a site the plan reserved; before it 3 in the guide's dry
     run, 1 in K362's pass), length_out_of_range among the DRC's other types, not the hard ones (issue 280: the
     length rules judge lines not routed yet; before it 5 hard in K362's pass); run again: all seven up to date,
     no solve, the same exit; the board changed by another hand (zone fills dropped): draw and drc run, the dump,
     plan, assign and geometry not, the check only when the refilled board is not byte for byte the one it read
     last time; issue 291: `build <copy> fanout --bga U1` runs assign with --bga U1 (nothing to keep on a board with
     one BGA) and records it, the plain run after it has all seven up to date.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass.
"""
import contextlib, io, json, os, re, shutil, sys, time

from Tools.KiCadDesignTools import build
from Tools.KiCadDesignTools.core import boardtext, config, heavy, paths

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = "out/bench_build_fanout"
CAPS = ("C3", "C4", "C5", "C6", "C10", "C11")       # fan.toml [[bga.U1.cap]]: placed by the fan-out, not by place.toml
SUBS = build.FAN_SUBS


def drive(*argv):
    """build.main in this process -> (exit code, printed text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            code = build.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, buf.getvalue()


def copy_board(name):
    """A copy of the demo board with the benchmark's fan-out data -> its folder (absolute) and its path from the
    repository root."""
    rel = SCRATCH + "/" + name
    d = os.path.join(paths.REPO, SCRATCH, name)
    shutil.rmtree(d, ignore_errors=True)
    code, out = drive("init", name, "--from", "templates/demo_board", "--parent", SCRATCH)
    assert code == 0, out
    bt = os.path.join(d, "board.toml")
    s = open(bt, encoding="utf-8").read()
    s = re.sub(r"^\[\[route\.group\]\]\n(?:(?!\[).*\n)*", "", s, flags=re.M)        # every [[route.group]] table
    assert "[[route.group]]" not in s
    # the fan-out's supply nets (the guide's dry run, GUIDE-data 3): every supply net on U1's power balls
    s, k = re.subn(r'^(\[power\]\nground = .*\n)', r'\1nets = ["+3V3", "VCAP1", "VCAP2"]\n', s, flags=re.M)
    assert k == 1
    open(bt, "w", encoding="utf-8", newline="\n").write(s)
    pt = os.path.join(d, "place.toml")
    s = open(pt, encoding="utf-8").read()
    for ref in CAPS:
        s, k = re.subn(r"^(%s = .*)$" % ref, r"# fan-out places it: \1", s, flags=re.M)
        assert k == 1, ref
    open(pt, "w", encoding="utf-8", newline="\n").write(s)
    shutil.copyfile(os.path.join(HERE, "fan.toml"), os.path.join(d, "fan.toml"))
    r = heavy.kicad_py(build.PROJECT, rel, stdout=heavy.PIPE, stderr=heavy.STDOUT)
    assert r.returncode == 0, heavy.decode(r.stdout)
    return d, rel


def says(out):
    """{sub-step: "runs" | "up to date" | "up to date now" | "not needed" | "not run"} from a run's == lines."""
    got = {}
    for l in out.splitlines():
        m = re.match(r"== (\w+): (runs|up to date now|up to date|not needed|not run)\b", l)
        if m and m.group(1) in SUBS:
            got[m.group(1)] = m.group(2)
    return got


def order(out, marks):
    """True when every mark is found in `out`, in this order."""
    at = 0
    for m in marks:
        k = out.find(m, at)
        if k < 0:
            return False
        at = k + len(m)
    return True


# ---------------------------------------------------------------------------------------------------- S, P
def sequence(rel, d, want):
    code, out = drive(rel, "fanout", "--dry-run")
    want(code == 0 and says(out) == {s: "runs" for s in SUBS}, "S fresh: exit %s, %s\n%s" % (code, says(out), out[-1500:]))
    want(order(out, ["== dump: runs", "planning.bga_dump", "--out", "== plan: runs", "-m Tools.KiCadDesignTools.planning.fanout.plan",
                     "== assign: runs", "planning.fanout.assign", "== geometry: runs", "planning.fanout.geometry",
                     "== draw: runs", "core.boardtext", "unfill", "core.boardtext", "strip", "fanout",
                     "planning.fanout.draw", "--check", "== drc: runs", "pcb drc --refill-zones --save-board",
                     "project.make_project", "== check: runs", "planning.fanout.check", "fanout step:"]),
         "S fresh: the commands not in order\n%s" % out[-2500:])
    lines = out.splitlines()
    dump = next((l for l in lines if "planning.bga_dump" in l), "")
    plan = next((l for l in lines if "planning.fanout.plan" in l and not l.startswith("==")), "")
    want(dump.startswith(build._q(paths.KICAD_PY)) and not plan.startswith(build._q(paths.KICAD_PY)),
         "S the Pythons: dump %r, plan %r" % (dump[:120], plan[:120]))
    code, out = drive(rel, "fanout", "--dry-run", "--only", "assign")
    want(code == 0 and says(out) == {"assign": "runs"} and "planning.fanout.assign" in out and "bga_dump" not in out
         and "asked for (--only)" in out, "S --only assign: exit %s\n%s" % (code, out[-1200:]))
    code, out = drive(rel, "fanout", "--dry-run", "--from", "geometry", "--upto", "drc")
    want(code == 0 and says(out) == {"geometry": "runs", "draw": "runs", "drc": "runs"} and "fanout.check" not in out
         and "fanout.assign" not in out, "S --from geometry --upto drc: exit %s\n%s" % (code, out[-1200:]))
    code, out = drive(rel, "fanout", "--dry-run", "--upto", "plan")
    want(code == 0 and says(out) == {"dump": "runs", "plan": "runs"}, "S --upto plan: exit %s\n%s" % (code, out[-800:]))
    for args, bit in ((("--only", "nosuch"), "no such sub-step"), (("--only", "assign", "--from", "plan"), "--only names"),
                      (("--from", "check", "--upto", "dump"), "comes after")):
        code, out = drive(rel, "fanout", "--dry-run", *args)
        want(code == 2 and bit in out and "== " not in out, "S %s: exit %s\n%s" % (" ".join(args), code, out[-600:]))
    code, out = drive(rel, "layout", "--dry-run", "--only", "assign")
    want(code == 2 and "belong to the fanout step" in out, "S --only on layout: exit %s\n%s" % (code, out[-400:]))
    # issue 291: --bga asks for assign and is passed on; a name without a [bga] table, a range without assign, another step
    code, out = drive(rel, "fanout", "--dry-run", "--bga", "U1")
    want(code == 0 and says(out) == {s: "runs" for s in SUBS} and "== assign: runs (asked for (--bga U1))" in out
         and re.search(r"planning\.fanout\.assign\S*\s+\S+\s+--bga U1", out), "S --bga U1: exit %s\n%s" % (code, out[-1500:]))
    for args, bit in ((("fanout", "--bga", "U9"), "no [bga.<ref>] table for U9"),
                      (("fanout", "--bga", "U1", "--from", "geometry"), "--bga belongs to the assign sub-step"),
                      (("layout", "--bga", "U1"), "belong to the fanout step")):
        code, out = drive(rel, args[0], "--dry-run", *args[1:])
        want(code == 2 and bit in out and "== " not in out, "S %s: exit %s\n%s" % (" ".join(args), code, out[-600:]))
    # issue 310: --from with a stage of the solve: assign from there, the sub-steps after it as asked for
    code, out = drive(rel, "fanout", "--dry-run", "--bga", "U1", "--from", "level2", "--accept", "B._x")
    want(code == 0 and says(out) == {s: "runs" for s in SUBS[2:]} and "== assign: runs (asked for (--bga U1 --from level2))" in out
         and re.search(r"planning\.fanout\.assign\S*\s+\S+\s+--bga U1 --from level2 --accept B\._x --stages \S+/out/fanout/stages ", out),
         "S --from level2: exit %s\n%s" % (code, out[-1500:]))
    code, out = drive(rel, "fanout", "--dry-run", "--from", "U1:product", "--state", "resumed", "--upto", "assign")
    want(code == 0 and says(out) == {"assign": "runs"} and "--from U1:product --state resumed --stages" in out,
         "S --from U1:product: exit %s\n%s" % (code, out[-1200:]))
    for args, bit in ((("--from", "level9"), "no such sub-step (dump"), (("--from", "geometry", "--state", "resumed"), "belong to the fanout"),
                      (("--accept", "B._x"), "belong to the fanout")):
        code, out = drive(rel, "fanout", "--dry-run", *args)
        want(code == 2 and bit in out and "== " not in out, "S %s: exit %s\n%s" % (" ".join(args), code, out[-600:]))
    code, out = drive(rel, "route", "--dry-run")
    want(code == 2 and "step route: missing" in out and "[route] group" in out, "S route: exit %s\n%s" % (code, out[-400:]))
    # without a big supply the plan is not needed
    fan = os.path.join(d, "fan.toml")
    keep = open(fan, encoding="utf-8").read()
    open(fan, "w", encoding="utf-8").write(re.sub(r"^\[\[bga\.U1\.supply\]\]\n(?:(?!\[).*\n)*", "", keep, flags=re.M))
    code, out = drive(rel, "fanout", "--dry-run")
    want(code == 0 and says(out).get("plan") == "not needed" and "fanout.plan" not in out.replace("== plan", ""),
         "S no supply: exit %s\n%s" % (code, out[-1200:]))
    open(fan, "w", encoding="utf-8").write(keep)


def preflight(rel, d, want):
    fan = os.path.join(d, "fan.toml")
    os.replace(fan, fan + ".off")
    code, out = drive(rel, "fanout", "--dry-run")
    want(code == 2 and "step fanout: missing the file fan.toml" in out and "== " not in out, "P no fan.toml: exit %s\n%s"
         % (code, out[-600:]))
    os.replace(fan + ".off", fan)
    pt = os.path.join(d, "place.toml")
    keep = open(pt, encoding="utf-8").read()
    for new, bit in (('{ name = "BGA_MCU", ref = "U1", width = [0.1, 0.1],', "BGA_MCU"),
                     ('{ name = "BGA_EXTRA", ref = "J2" },\n    { name = "BGA_MCU", ref = "U1",', "BGA_EXTRA")):
        s = keep.replace('{ name = "BGA_MCU", ref = "U1",', new, 1)
        assert s != keep
        open(pt, "w", encoding="utf-8", newline="\n").write(s)
        code, out = drive(rel, "fanout", "--dry-run")
        want(code == 2 and "step fanout: missing a rule file in step with place.toml [rule_areas]" in out and bit in out
             and "project step" in out, "P %s: exit %s\n%s" % (bit, code, out[-800:]))
    open(pt, "w", encoding="utf-8", newline="\n").write(keep)


# ---------------------------------------------------------------------------------------------------- O
def stage(rel):
    cfg = config.load(rel)
    b = build.Build(cfg, os.path.join(cfg.dir, "out"), dry=True)
    return build.FanStage(b)


def stand_ins(rel, codes):
    """Stand-in products in sub-step order, each newer than its inputs, and a state.json recording each run."""
    fs = stage(rel)
    os.makedirs(fs.O, exist_ok=True)
    for p, body in ((fs.geo, "{}"), (fs.plan_toml, "# plan\n"), (fs.assign, "{}"), (fs.geom, "{}"),
                    (fs.O + "/drc.json", '{"violations": [], "unconnected_items": []}'),
                    (fs.O + "/fanout_check.json", '{"failures": 0, "bga": {}}')):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(body)
    t0 = time.time() - 1000
    for f in set(f for fl in fs.inputs.values() for f in fl) - set(p for pl in fs.products.values() for p in pl):
        if os.path.isfile(f):
            os.utime(f, (t0, t0))
    st = {"subs": {}, "writing": None}
    for k, s in enumerate(SUBS):
        t = t0 + 10 * (k + 1)
        for p in fs.products[s]:
            os.utime(p, (t, t))
        st["subs"][s] = {"at": t - 5, "done": True, "exit": codes.get(s, 0), "seconds": 1.0,
                         "inputs": {fs.rel(f): build.file_sha(f) for f in fs.inputs[s] if os.path.isfile(f)}}
    json.dump(st, open(fs.state_path(), "w", encoding="utf-8"))
    return fs, st


def dry(rel, *args):
    code, out = drive(rel, "fanout", "--dry-run", *args)
    return code, says(out), out


def outdated(rel, d, want):
    fs, st = stand_ins(rel, {"assign": 1, "check": 1})
    code, got, out = dry(rel)
    want(got == {s: "up to date" for s in SUBS} and "exit 1 (assign, the first sub-step that failed)" in out,
         "O all up to date: %s\n%s" % (got, out[-1500:]))
    # an input rewritten with the same bytes
    now = time.time()
    os.utime(fs.fan, (now, now))
    code, got, out = dry(rel)
    want(got == {s: "up to date" for s in SUBS} and "fan.toml newer but with the content it read" in out,
         "O fan.toml touched: %s\n%s" % (got, out[-1500:]))
    # fan.toml changed
    keep = open(fs.fan, encoding="utf-8").read()
    open(fs.fan, "a", encoding="utf-8").write("# changed\n")
    code, got, out = dry(rel)
    want(got == {"dump": "up to date", "plan": "runs", "assign": "runs", "geometry": "runs", "draw": "runs",
                 "drc": "up to date now", "check": "runs"}, "O fan.toml changed: %s\n%s" % (got, out[-1500:]))
    open(fs.fan, "w", encoding="utf-8").write(keep)
    t = os.path.getmtime(fs.geo) - 1
    os.utime(fs.fan, (t, t))
    # place.toml changed (a layout change): the dump runs; the later ones only when what the dump writes changes
    pt = fs.cfg.path("place.toml")
    keep = open(pt, encoding="utf-8").read()
    open(pt, "a", encoding="utf-8").write("# changed\n")
    code, got, out = dry(rel)
    want(got == {"dump": "runs", "plan": "up to date now", "assign": "up to date now", "geometry": "up to date now",
                 "draw": "up to date now", "drc": "up to date now", "check": "runs"},
         "O place.toml changed: %s\n%s" % (got, out[-1500:]))
    open(pt, "w", encoding="utf-8").write(keep)
    os.utime(pt, (t, t))
    # the board changed by another hand
    pcb = fs.cfg.pcb
    board = open(pcb, "rb").read()
    open(pcb, "ab").write(b"\n")
    code, got, out = dry(rel)
    want(got == {"dump": "up to date", "plan": "up to date", "assign": "up to date", "geometry": "up to date",
                 "draw": "runs", "drc": "runs", "check": "runs"}, "O board changed: %s\n%s" % (got, out[-1500:]))
    # a run broken off while draw wrote the board: the change is the step's own
    st2 = json.load(open(fs.state_path(), encoding="utf-8"))
    st2["writing"] = "draw"
    json.dump(st2, open(fs.state_path(), "w", encoding="utf-8"))
    code, got, out = dry(rel)
    want(got == {"dump": "up to date", "plan": "up to date", "assign": "up to date", "geometry": "up to date",
                 "draw": "runs", "drc": "runs", "check": "runs"} and "broken off in draw" in out,
         "O broken off in draw: %s\n%s" % (got, out[-1500:]))
    open(pcb, "wb").write(board)
    json.dump(st, open(fs.state_path(), "w", encoding="utf-8"))
    t = os.path.getmtime(fs.geo) - 1
    os.utime(pcb, (t, t))
    code, got, _ = dry(rel)
    want(got == {s: "up to date" for s in SUBS}, "O restored: %s" % got)
    # a record that did not run through; a missing product; --force
    st3 = json.loads(json.dumps(st))
    st3["subs"]["assign"].update(done=False, exit=2)
    json.dump(st3, open(fs.state_path(), "w", encoding="utf-8"))
    code, got, out = dry(rel)
    want(got.get("assign") == "runs" and "did not run through (exit 2)" in out and got.get("geometry") == "up to date now",
         "O assign exit 2: %s\n%s" % (got, out[-1200:]))
    json.dump(st, open(fs.state_path(), "w", encoding="utf-8"))
    os.replace(fs.geom, fs.geom + ".off")
    code, got, out = dry(rel)
    want(got.get("geometry") == "runs" and "no fan_geom.json" in out and got.get("assign") == "up to date",
         "O no fan_geom.json: %s\n%s" % (got, out[-1200:]))
    os.replace(fs.geom + ".off", fs.geom)
    code, got, out = dry(rel, "--force")
    want(got == {s: "runs" for s in SUBS} and "asked for (--force)" in out, "O --force: %s" % got)
    # no state.json: the times alone (draw, without a product of its own, runs)
    os.replace(fs.state_path(), fs.state_path() + ".off")
    code, got, out = dry(rel)
    want(got == {"dump": "up to date", "plan": "up to date", "assign": "up to date", "geometry": "up to date",
                 "draw": "runs", "drc": "up to date now", "check": "up to date now"} and "no record of its exit code" in out,
         "O no state.json: %s\n%s" % (got, out[-1500:]))
    os.replace(fs.state_path() + ".off", fs.state_path())
    # the step's own writes: recorded for that sub-step and the ones before it, not after
    s4 = json.loads(json.dumps(st))
    pro = fs.cfg.pro
    project = open(pro, "rb").read()
    open(pcb, "ab").write(b"\n")
    open(pro, "ab").write(b"\n")
    fs.note_own(s4, "drc")
    h, hp = build.file_sha(pcb), build.file_sha(pro)
    key, kp = fs.rel(pcb), fs.rel(pro)
    want(all(s4["subs"][s]["inputs"].get(key) == h for s in ("draw", "drc"))
         and all(s4["subs"][s]["inputs"].get(kp) == hp for s in ("dump", "assign", "geometry", "drc"))
         and s4["subs"]["check"]["inputs"].get(key) != h and s4["subs"]["check"]["inputs"].get(kp) != hp,
         "O own writes: %s" % {s: (s4["subs"][s]["inputs"].get(key, "-")[:8], s4["subs"][s]["inputs"].get(kp, "-")[:8])
                               for s in SUBS})
    open(pcb, "wb").write(board)
    open(pro, "wb").write(project)
    for p in [fs.geo, fs.plan_toml, fs.assign, fs.geom]:
        os.remove(p)
    shutil.rmtree(fs.O)


def partial_record(rel, want):
    """Issue 291: what state.json records of a --bga assign (the sub-step's command stood in for: no solver)."""
    fs, st = stand_ins(rel, {})
    cfg = config.load(rel)
    f2 = build.FanStage(build.Build(cfg, os.path.join(cfg.dir, "out"), bga="U1"))

    def wrote():
        open(fs.assign, "w", encoding="utf-8").write("{ }\n")
        f2._said = ["--bga: solving U1; keeping none from the existing product",
                    "  U7: kept from the existing product, its data not checked (its entry has no fingerprint)"]
        return 0
    f2.sub_assign = wrote
    with contextlib.redirect_stdout(io.StringIO()):
        r = f2.do(f2.load_state(), "assign")
    rec = json.load(open(fs.state_path(), encoding="utf-8"))["subs"]["assign"]
    want(r["done"] and rec.get("done") and rec.get("bga") == {"solved": ["U1"], "kept": [], "unchecked": ["U7"]},
         "O --bga record: %s, %s" % (r, rec.get("bga")))
    code, got, out = dry(rel)
    want(got.get("assign") == "up to date" and "its last run solved U1 and kept none (--bga)" in out
         and got.get("geometry") == "runs", "O after --bga: %s\n%s" % (got, out[-1200:]))
    f2.b.resume = ("level2", None, None)                      # issue 310: a run from a saved stage: recorded, said
    with contextlib.redirect_stdout(io.StringIO()):
        f2.do(f2.load_state(), "assign")
    f2.b.resume = None
    code, got, out = dry(rel)
    rec = json.load(open(fs.state_path(), encoding="utf-8"))["subs"]["assign"]
    want(rec.get("from") == "level2" and got.get("assign") == "up to date" and "a trial from a saved stage (--from level2)" in out,
         "O --from record: %s %s\n%s" % (rec.get("from"), got, out[-1200:]))
    # a --bga assign that does not run through (refused, nothing written): the product and its record as they were
    before, prod = json.dumps(rec, sort_keys=True), open(fs.assign, "rb").read()
    f2.sub_assign = lambda: 2
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = f2.do(f2.load_state(), "assign")
    rec2 = json.load(open(fs.state_path(), encoding="utf-8"))["subs"]["assign"]
    want(not r["done"] and json.dumps(rec2, sort_keys=True) == before and open(fs.assign, "rb").read() == prod
         and "its record as they were" in buf.getvalue(), "O --bga refused: %s, record kept %s\n%s" % (
             r, json.dumps(rec2, sort_keys=True) == before, buf.getvalue()[-600:]))
    for p in [fs.geo, fs.plan_toml, fs.assign, fs.geom]:
        os.remove(p)
    shutil.rmtree(fs.O)


def crashed(rel, want):
    """Issue 318: what follows assign's exit codes (every child stood in for: no solver, no KiCad)."""
    from Tools.KiCadDesignTools.planning.fanout import assign
    want(getattr(build, "FAN_CRASH", 0) == getattr(assign, "CRASH", 1) and assign.CRASH not in build.FAN_VERDICT["assign"],
         "O crash: the driver's and assign's exit code for a crash")
    for name, rc, writes in (("crash", 4, False), ("exit 1, nothing written", 1, False), ("exit 0, nothing written", 0, False),
                             ("exit 1, written", 1, True), ("crash after writing", 4, True)):
        fs, st = stand_ins(rel, {"assign": 1})
        open(fs.assign, "w", encoding="utf-8").write('{"bga": {"U1": {"totals": {"out": 7, "left": 0}}}}')
        prod, before = open(fs.assign, "rb").read(), json.dumps(st["subs"]["assign"], sort_keys=True)
        cfg, ran = config.load(rel), []
        f2 = build.FanStage(build.Build(cfg, os.path.join(cfg.dir, "out"), start="assign"))

        def child(argv, **kw):
            sub = next((s for s in ("assign", "geometry") if "Tools.KiCadDesignTools.planning.fanout." + s in argv), argv[2])
            ran.append(sub)
            if sub == "assign" and writes:
                open(fs.assign, "w", encoding="utf-8").write('{"bga": {}}')
            return (rc if sub == "assign" else 2), b"what it said"
        f2.r.run, buf = child, io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = f2.run()
        out, rec = buf.getvalue(), json.dumps(json.load(open(fs.state_path(), encoding="utf-8"))["subs"]["assign"], sort_keys=True)
        if writes and rc == 4:
            want(ran == ["assign"] and code == 4 and "earlier run's" not in out and "not to be used" in out and '"done": false' in rec,
                 "O %s: ran %s, exit %s\n%s" % (name, ran, code, out[-1200:]))
        elif writes:
            want(ran == ["assign", "geometry"] and code == 1 and "no product" not in out and rec != before,
                 "O %s: ran %s, exit %s\n%s" % (name, ran, code, out[-1200:]))
        else:
            want(ran == ["assign"] and code == 4 and says(out) == dict({"assign": "runs"}, **{s: "not run" for s in SUBS[3:]})
                 and "assign crashed (exit 4): no product made" in out and "balls 7 / 7" not in out
                 and open(fs.assign, "rb").read() == prod and rec == before,
                 "O %s: ran %s, exit %s, record kept %s\n%s" % (name, ran, code, rec == before, out[-1200:]))
        for p in [fs.geo, fs.plan_toml, fs.assign, fs.geom]:
            os.remove(p)
        shutil.rmtree(fs.O)


# ---------------------------------------------------------------------------------------------------- R
def tool(*argv):
    r = heavy.kicad_py(*argv, stdout=heavy.PIPE, stderr=heavy.STDOUT)
    return r.returncode, heavy.decode(r.stdout or b"")


def real(want, times):
    d, rel = copy_board("fan_real")
    cfg = config.load(rel)
    sch = os.path.join(d, "out", "sch")
    t = time.time()
    for argv in (("Tools.KiCadDesignTools.schematic.build", rel, sch),
                 (build.NET2PCB, os.path.join(sch, cfg.name + ".net"), cfg.pcb), (build.PROJECT, rel),
                 (build.PLACE, rel)):
        code, out = tool(*argv)
        if code != 0:
            want(False, "R %s: exit %s\n%s" % (argv[0], code, out[-800:]))
            return
    times["prep"] = time.time() - t
    O = os.path.join(d, "out", "fanout")

    def fan(label):
        t = time.time()
        code, out = tool("Tools.KiCadDesignTools.build", rel, "fanout")
        times[label] = time.time() - t
        return code, out, json.load(open(os.path.join(O, "summary.json"), encoding="utf-8")) if os.path.isfile(
            os.path.join(O, "summary.json")) else {}

    code, out, S = fan("first")
    subs = S.get("subs", {})
    want(set(subs) == set(SUBS) and all(subs[s].get("ran") and subs[s]["exit"] in build.FAN_VERDICT[s] for s in SUBS),
         "R first: sub-steps %s\n%s" % ({s: (x.get("ran"), x.get("exit")) for s, x in subs.items()}, out[-2500:]))
    first = next(((s, subs[s]["exit"]) for s in SUBS if subs.get(s, {}).get("exit")), None)
    want(code == S.get("exit") == (first[1] if first else 0), "R first: exit %s, summary %s, first failing %s" % (
        code, S.get("exit"), first))
    for f in ("dump.log", "plan.log", "assign.log", "geometry.log", "draw.log", "drc.json", "fanout_check.txt",
              "fanout_check.json", "summary.json", "state.json"):
        want(os.path.isfile(os.path.join(O, f)), "R first: no out/fanout/%s" % f)
    for f in ("fan_plan.toml", "fan_assign.json", "fan_assign.progress.log", "fan_geom.json"):
        want(os.path.isfile(os.path.join(d, f)), "R first: no %s beside fan.toml" % f)
    pl = os.path.join(O, build.FAN_PROGRESS)                 # issue 301: assign's lines while its worker ran, there
    pt = open(pl, encoding="utf-8").read() if os.path.isfile(pl) else ""     # and not beside the products
    want(pt.count("== run starts") == 1 and "U1 starts" in pt and re.search(r"\n\S+ \S+ solve 1 \(U1 #1\) ", pt)
         and "== run ends" in pt and not os.path.exists(os.path.join(d, "fan_assign.live.log")),
         "R first: out/fanout/%s %s" % (build.FAN_PROGRESS, pt[-600:] or "missing"))
    tail = out.strip().splitlines()[-2:]
    want(len(tail) == 2 and tail[0].startswith("U1: balls ") and " back-side parts " in tail[0] and " own_via " in tail[0]
         and tail[1].startswith("DRC: hard types ") and "fan-out check: " in tail[1], "R first: last lines %s" % tail)
    want("U1" in S.get("bga", {}), "R first: summary.json has no U1")
    kinds = (S.get("check") or {}).get("kinds") or {}
    want(not kinds.get("reserve"), "R first: the fan-out check's reserve item fails %s time(s) (issue 278), check %s" % (
        kinds.get("reserve"), kinds))
    drc = S.get("drc") or {}
    want("length_out_of_range" not in (drc.get("hard") or {}), "R first: length_out_of_range a hard DRC type (issue 280): %s" % drc)
    times["numbers"] = {"subs": {s: subs[s].get("seconds") for s in SUBS}, "exit": code, "tail": tail}
    code2, out2, S2 = fan("second")
    got = says(out2)
    want(got == {s: "up to date" for s in SUBS} and code2 == code and not any(x.get("ran") for x in S2.get("subs", {}).values()),
         "R second: exit %s, %s\n%s" % (code2, got, out2[-1500:]))
    with contextlib.redirect_stdout(io.StringIO()):
        boardtext.unfill(cfg.pcb)                   # another hand: the zone fills dropped
    code3, out3, S3 = fan("third")
    got = says(out3)
    # the check runs again unless the refill gave back the board byte for byte as the check read it last time
    rec = json.load(open(os.path.join(O, "state.json"), encoding="utf-8"))["subs"]["check"]["inputs"]
    same = rec.get(os.path.basename(cfg.pcb)) == build.file_sha(cfg.pcb)
    times["same_board"] = same
    want(got == {"dump": "up to date", "plan": "up to date", "assign": "up to date", "geometry": "up to date",
                 "draw": "runs", "drc": "runs", "check": "up to date" if same else "runs"} and code3 == code,
         "R board changed: exit %s, %s\n%s" % (code3, got, out3[-1500:]))
    # issue 291: --bga U1 (the board's one BGA: nothing kept) through the driver to assign; the next plain run takes it
    t = time.time()
    code4, out4 = tool("Tools.KiCadDesignTools.build", rel, "fanout", "--bga", "U1")
    times["bga"] = time.time() - t
    got = says(out4)
    rec = json.load(open(os.path.join(O, "state.json"), encoding="utf-8"))["subs"]["assign"]
    want(got.get("assign") == "runs" and "asked for (--bga U1)" in out4 and "--bga: solving U1; keeping none" in out4
         and rec.get("bga") == {"solved": ["U1"], "kept": [], "unchecked": []} and rec.get("done"),
         "R --bga U1: exit %s, %s, record %s\n%s" % (code4, got, rec.get("bga"), out4[-1500:]))
    code5, out5, _ = fan("fifth")
    got = says(out5)
    want(got == {s: "up to date" for s in SUBS} and "its last run solved U1 and kept none (--bga)" in out5,
         "R after --bga: exit %s, %s\n%s" % (code5, got, out5[-1500:]))


def main(argv):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    quick = "--quick" in argv
    fails, times = [], {}
    want = lambda ok, msg: ok or fails.append(msg)
    T0 = time.time()
    try:
        d, rel = copy_board("fan_dry")
        sequence(rel, d, want)
        preflight(rel, d, want)
        outdated(rel, d, want)
        partial_record(rel, want)
        crashed(rel, want)
        times["dry"] = time.time() - T0
        if not quick:
            real(want, times)
    except Exception as e:
        import traceback
        fails.append("crashed: %r\n%s" % (e, traceback.format_exc()))
    took = time.time() - T0
    if fails:
        print("FAIL build_fanout (%d): %s" % (len(fails), "\n".join(fails)))
        print("kept %s" % os.path.join(paths.REPO, SCRATCH))
        return 1
    shutil.rmtree(os.path.join(paths.REPO, SCRATCH), ignore_errors=True)
    n = times.get("numbers", {})
    print("OK build_fanout: sequence, pre-flight and out-of-date cases%s; %.0f s%s" % (
        "" if quick else "; real pass %.0f s (prep %.0f s), again %.0f s, after another hand %.0f s, exit %s, "
        "sub-steps %s; the check after the refill: %s; --bga U1 %.0f s; %s" % (times["first"], times["prep"], times["second"], times["third"], n.get("exit"),
                             n.get("subs"), "same board, up to date" if times.get("same_board") else "ran", times.get("bga", 0), " | ".join(n.get("tail", []))), took, " (--quick)" if quick else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
