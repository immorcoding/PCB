"""Regression benchmark for issue 310: the assign worker's state after each stage (planning.fanout.stages) and a run that
starts again from one (`assign --from`).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_stages.check

"The same product" is fan_assign.json byte for byte but for the wall-clock fields (tests/fanout_nodes.strip) and, of the
resumed one, "resumed". The solves run in the system Python (scipy) through core.heavy, one at a time, [solve] limit =
"nodes" (they repeat); everything in a temp folder.

  room     tests/fanout_choose's array (required and best-effort lanes, two back-side parts, supplies, a low-priority ball)
           with the windows: a whole run saves level1, level2, level3, paths, window (none refused) and gives the product a run
           with --stages - gives; --from level2, level3, paths, window, product each give the whole run's product; what they
           save goes to stages/resumed/, the whole run's files stay as they were; --state resumed reads there and the
           product's chain says so; the progress file names the stage read.
  guard    tests/fanout_neck's guard array, the neck guard made to solve the BGA twice (case.py `neck`): the states are the second round's, with
           the first one's result in them: the same product from every stage.
  late     (case.py) level 1 leaves an attribute and a module global nobody lists, with a ball in it: a later stage finds
           both as they were from every stage. odd: an object that is no plain data: no state saved, named (B._odd), the
           product the same. drop: B._small taken out of a level 2 state: the run from it is not the whole run (what an
           attribute the state lacked would do is seen by the comparison above).
  stop     (case.py) the paths step stops with an error: exit 2, no product, the states of level1, level2, level3 there and
           whole; --from paths with that step in order gives the whole run's product.
  kinds    every kind of container written and read: type, content, an OrderedDict's order and move_to_end (the parts'
           settled positions are kept in one).
  sets     sets grown, shrunk and joined at random, written and read: the same iteration order, also after more is added.
  change   a later stage's key ([caps] rounds) changed: level2 goes through, listed old -> new in the product. [caps]
           stub_max (other candidates for the parts): from level3 refused, from level2 it goes through. A ball's net, the
           ball map, a pin, the via and --capacity changed: refused, named, before anything is solved.
  file     no state, a cut one, one with a changed byte, one of another format: refused. A state without a step's variable
           (`kept`): refused, named. An attribute the start code sets and the state does not know: refused by name;
           --accept takes it, listed in the product.
  record   (issue 318) a state whose record lacks a key the present code gives it and reads (B._pre_parts "low", the step's rec
           "no_via"), as another version would have written it: refused before the worker starts, each key named. One that
           is only asked for with .get goes on, listed. What the code says of the records' keys fits the states it writes.
  crash    (case.py) an exception in the worker: assign's exit code is its own (4), no product, the existing one untouched.
  options  --from with an unknown stage or a BGA not solved, --state / --accept without --from: exit 2 (FanError).

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import collections, contextlib, io, json, os, random, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data, stages
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_choose import check as choose
from Tools.KiCadDesignTools.tests.fanout_neck import check as necks
from Tools.KiCadDesignTools.tests.fanout_nodes.check import strip

CASE = "Tools.KiCadDesignTools.tests.fanout_stages.case"
FAN = choose.fan('lanes = "choose"\nlanes_back = "count"\nsmall_window = "C"\nlimit = "nodes"\n') + '[bga.U1.low]\nnets = ["LX"]\n'
READ = ("level2", "level3", "paths", "window", "product")


def text(o):
    """fan_assign.json without the times and without U1's "resumed"."""
    t = open(os.path.join(o, "fan_assign.json"), encoding="utf-8").read()
    return strip(re.sub(r'\n   "resumed": .*', "", t))


def run(d, o, what=None, **kw):
    """assign.run into o (what: case.py's) -> (exit code or the refusal's text, U1's product entry, the printed lines)."""
    worker = assign.WORKER
    buf = io.StringIO()
    if what is not None:
        assign.WORKER, os.environ["FANOUT_STAGES_CASE"] = CASE, what
    try:
        with contextlib.redirect_stdout(buf):
            code, prod, problems = assign.run(d, out=o, **kw)
        return code if not problems else problems, prod["bga"]["U1"], buf.getvalue()
    except data.FanError as e:
        return str(e), None, buf.getvalue()
    finally:
        assign.WORKER = worker
        os.environ.pop("FANOUT_STAGES_CASE", None)


def files(folder):
    return {f: open(os.path.join(folder, f), "rb").read() for f in sorted(os.listdir(folder)) if f.endswith(".gz")}


def each(name, d, root, want, folder, bad, what=None, frm=READ):
    """--from every stage on unchanged data -> the outputs' folders; each the product `want`."""
    for st in frm:
        o = os.path.join(root, "%s_%s" % (name, st))
        code, U, out = run(d, o, what, start=st, stages_dir=folder)
        if U is None:
            bad.append("%s --from %s: %s" % (name, st, code))
            continue
        if text(o) != want:
            a, b = next((x, y) for x, y in zip(want.splitlines() + [""], text(o).splitlines() + [""]) if x != y)
            k = next((i for i, (p, q) in enumerate(zip(a, b)) if p != q), 0)
            bad.append("%s --from %s: another product than the whole run's: ...%s | ...%s" % (name, st, a[max(0, k - 60):k + 60], b[max(0, k - 60):k + 60]))
        r = U.get("resumed") or {}
        if (r.get("from"), r.get("differs"), r.get("chain")) != (st, [], []):
            bad.append("%s --from %s: resumed %s" % (name, st, r))
        if "not saved" in out:
            bad.append("%s --from %s: %s" % (name, st, out))


def whole(name, d, root, bad, what=None):
    """A whole run -> (its folder, its product's text, U1's entry, the states' folder)."""
    o = os.path.join(root, name)
    code, U, out = run(d, o, what)
    folder = os.path.join(o, "stages")
    if U is None or "resumed" in U or "not saved" in out:
        bad.append("%s: %s, %s" % (name, code, out[-500:]))
    if sorted(files(folder)) != ["U1.%s.json.gz" % s for s in stages.STAGES]:
        bad.append("%s: states %s" % (name, sorted(files(folder))))
    return o, text(o), U, folder


def room(root, bad):
    d = syn.folder(root, "room_d", choose.ROWS_BACK, FAN, choose.PARTS, board=choose.BOARD)
    o, want, U, folder = whole("room", d, root, bad)
    if not U.get("capacitors") or not U.get("small_first") or not U.get("levels", {}).get("3") or not U.get("small_window"):
        bad.append("room: the array has no parts, lanes, low-priority level or windows any more")
    off = os.path.join(root, "room_off")
    run(d, off, stages_dir="-")
    if text(off) != want or os.path.exists(os.path.join(off, "stages")):
        bad.append("room: --stages - gives another product or a folder")
    loose = [stages.load(stages.path_of(folder, "U1", s))[0]["sets"] for s in stages.STAGES]
    if any(b for _, b in loose):
        bad.append("room: sets that will not iterate as they did when read back: %s" % loose)
    before = files(folder)
    each("room", d, root, want, folder, bad)
    if files(folder) != before:
        bad.append("room: a resumed run changed the whole run's states")
    if sorted(files(os.path.join(folder, stages.RESUMED))) != ["U1.%s.json.gz" % s for s in stages.STAGES[1:]]:
        bad.append("room: resumed states %s" % sorted(files(os.path.join(folder, stages.RESUMED))))
    o = os.path.join(root, "room_again")
    code, U, out = run(d, o, start="U1:product", stages_dir=folder, state="resumed")
    if U is None or text(o) != want or len(U["resumed"]["chain"]) != 1 or U["resumed"].get("state") != "resumed":
        bad.append("room --state resumed: %s %s" % (code, U and U["resumed"]))
    live = open(os.path.join(root, "room_level3", assign.LIVE), encoding="utf-8").read()
    if "U1: the stages before level3 read (state after level2 of " not in live or "(U1 #1) L3 " not in live:
        bad.append("room: the progress file does not say what was read")
    return d, o, want, folder, {k: len(v) for k, v in before.items()}


def guard(root, bad):
    """fanout_neck's 9. GUARD, its block with neck."""
    rows = ["GND . . . . GND", "GND GND . . . .", "GND GND VA . . .", ". . . . . .", ". . . . . .", "GND . . . . GND"]
    B = data.load(necks.folder(root, "guard_probe", rows)).bgas["U1"]
    y1, y3, x3 = B.site_xy(0, 1)[1], B.site_xy(0, 3)[1], B.site_xy(3, 0)[0]
    d = necks.folder(root, "guard_d", rows, bga='[[bga.U1.block]]\nnet = "VA"\nrect = [-9, %g, %g, %g]\ngap = 0.0\nmargin = 0.3\n'
                                                'neck = 0.6\n[solve]\nlimit = "nodes"\n' % (y1, x3, y3))
    o, want, U, folder = whole("guard", d, root, bad, "neck")
    if len(U.get("neck_rounds") or []) < 2:
        bad.append("guard: %d round(s), the case needs two" % len(U.get("neck_rounds") or []))
    each("guard", d, root, want, folder, bad, "neck")
    return len(U.get("neck_rounds") or [])


def rewrite(folder, stage, to, change):
    """A copy of the states' folder with one state changed (its header's sums made good) -> the copy."""
    shutil.copytree(folder, to)
    p = stages.path_of(to, "U1", stage)
    head, doc = stages.load(p)
    change(head, doc)
    body = json.dumps(doc).encode("ascii")
    head["body"] = {"sha": stages.hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    stages.write(p, head, body)
    return to


def hidden(root, d, want, folder, bad):
    """-> the product's text and the states of a whole run by case.py with nothing added (it is not __main__, so the
    product's count of the solves after level 3 differs from the worker's)."""
    _, plain, _, pf = whole("plain", d, root, bad, "")
    o, w, U, f = whole("late", d, root, bad, "late")
    each("late", d, root, w, f, bad, "late", ("level2", "window"))
    o = os.path.join(root, "odd")
    code, U, out = run(d, o, "odd")
    if "after level1 was not saved: B._odd['x'][0]: builtins.object, no plain data" not in out or text(o) != plain or files_or_none(o):
        bad.append("odd: %s, %s" % (code, out[-600:]))
    o = os.path.join(root, "stop")
    code, U, out = run(d, o, "stop")
    if U is not None or "the paths step stopped" not in str(code) or os.path.exists(os.path.join(o, "fan_assign.json")) or \
            sorted(files_or_none(o)) != ["U1.level%d.json.gz" % k for k in (1, 2, 3)]:
        bad.append("stop: %s, states %s" % (code, sorted(files_or_none(o))))
    else:
        each("stop", d, root, plain, os.path.join(o, "stages"), bad, "", ("paths",))
    g = rewrite(folder, "level2", os.path.join(root, "s_drop"), lambda h, doc: doc["roots"]["B"].pop("_small"))
    o = os.path.join(root, "drop")
    code, U, out = "", None, ""
    try:
        code, U, out = run(d, o, start="level3", stages_dir=g)
    except RuntimeError:                                     # the worker stopped without it: seen as well
        pass
    if U is not None and text(o) == want:
        bad.append("drop: without B._small level 3 gives the whole run's product")
    return plain, pf


def sets():
    """Sets made in every way (grown, shrunk, joined, large) and read back: the same order, also after more is added."""
    rnd, n = random.Random(1), 0
    for k in range(400):
        pool = [rnd.choice(((rnd.randrange(30), rnd.randrange(30)), "B%d" % rnd.randrange(300), rnd.randrange(-9, 300)))
                for _ in range(rnd.choice((1, 3, 6, 15, 50, 300)))]
        s = set(pool) if k % 2 else set(pool[:9]) | set(dict.fromkeys(pool))
        for x in pool[:len(pool) * (k % 5) // 5]:
            s.discard(x)
        w = stages.Writer({})
        g = stages.Reader(json.loads(json.dumps(w.nodes if w.add(s, "") else 0)), None).get([0])
        for x in range(1000, 1000 + k % 7):
            s.add(x), g.add(x)
        n += list(g) != list(s) or w.loose
    return n


def kinds():
    """Every kind of container written and read back: the same type and content, and usable as before (an OrderedDict's
    order and move_to_end, a defaultdict's factory, a Counter's zero, one list held twice still one)."""
    od = collections.OrderedDict([((3, "b"), [1]), ("a", {2: None}), (frozenset({1, 2}), 1.5)])
    dd, one = collections.defaultdict(list, {"x": [1]}), [1, 2]
    v = {"od": od, "dd": dd, "c": collections.Counter("abca"), "dq": collections.deque([1, (2,)]), "twice": [one, one],
         "f": [float("inf"), -0.0, 1, 1.0, True, None], "t": ((), (1, (2, 3)))}
    w = stages.Writer({})
    g = stages.Reader(json.loads(json.dumps(w.nodes if w.add(v, "") else 0)), None).get([0])
    bad = [k for k in v if type(g[k]) is not type(v[k]) or repr(g[k]) != repr(v[k])]
    try:
        g["od"].move_to_end((3, "b"))
        if list(g["od"]) != ["a", frozenset({1, 2}), (3, "b")] or g["od"].popitem(last=False) != ("a", {2: None}):
            bad.append("od order")
    except KeyError as e:
        bad.append("od move_to_end %s" % e)
    if g["dd"]["new"] != [] or g["c"]["z"] != 0 or g["twice"][0] is not g["twice"][1]:
        bad.append("dd / c / twice")
    return bad


def files_or_none(o):
    f = os.path.join(o, "stages")
    return files(f) if os.path.isdir(f) else {}


def changed(root, d, folder, bad):
    def variant(name, old=None, new=None, geo=None):
        """A copy of the board with fan.toml's text old -> new, or geo.json changed by geo(it)."""
        v = os.path.join(root, "c_" + name)
        shutil.copytree(d, v)
        p = os.path.join(v, "geo.json" if geo else "fan.toml")
        t = open(p, encoding="utf-8").read()
        if geo:
            g = json.loads(t)
            geo(g)
            t = json.dumps(g)
        else:
            assert old in t, (name, old)
            t = t.replace(old, new, 1)
        open(p, "w", encoding="utf-8").write(t)
        return v
    n = 0
    v = variant("rounds", "[caps]\n", "[caps]\nrounds = 2\n")
    code, U, out = run(v, os.path.join(root, "o_rounds"), start="level2", stages_dir=folder)
    if U is None or not [x for x in U["resumed"]["differs"] if re.fullmatch(r"caps\.rounds: \d+ -> 2", x)] or "changed since: caps.rounds" not in out:
        bad.append("rounds: %s %s" % (code, U and U["resumed"]))
    v = variant("stub", "[caps]\n", "[caps]\nstub_max = 0.4\n")
    code, U, out = run(v, os.path.join(root, "o_stub3"), start="level3", stages_dir=folder)
    if U is not None or "candidates of U1 are not the ones of the state" not in str(code) or "caps.stub_max: 1.0 -> 0.4" not in str(code):
        bad.append("stub_max --from level3: %s" % (code,))
    code, U, out = run(v, os.path.join(root, "o_stub2"), start="level2", stages_dir=folder)
    if U is None:
        bad.append("stub_max --from level2: %s" % code)
    ball = lambda g: next(p for p in g["pads"] if p["num"] == "E7")
    for name, v, kw, said in (
            ("net", variant("net", geo=lambda g: ball(g).update(net="S20b")), {}, r'bga\.balls\.E7\.net: "S20" -> "S20b"'),
            ("ball", variant("ball", geo=lambda g: g["pads"].remove(ball(g))), {}, r"ball gone: E7"),
            ("pin", variant("pin", "[caps]\n", '[[pin]]\nbga = "U1"\nballs = ["A2"]\nlayer = "L4"\n[caps]\n'), {}, r"bga\.balls\.A2\.(layers|pin)"),
            ("via", variant("via", geo=lambda g: g["rules"].update(via_area=[0.30, 0.16])), {}, r"bga\.rules\.hole: 0\.15 -> 0\.16"),
            ("capacity", d, {"capacity": True}, r"run\.capacity: false -> true")):
        for st in ("level2", "product"):
            code, U, out = run(v, os.path.join(root, "o_no"), start=st, stages_dir=folder, **kw)
            if U is not None or "does not fit the data any more" not in str(code) or not re.search(said, str(code)):
                bad.append("%s --from %s: %s" % (name, st, code))
            n += 1
    return n


def broken(root, d, plain, pf, folder, bad):
    empty = os.path.join(root, "s_none")
    os.makedirs(empty)
    p = lambda f: stages.path_of(f, "U1", "level2")

    def bytes_of(name, change):
        f = os.path.join(root, "s_" + name)
        shutil.copytree(folder, f)
        b = bytearray(open(p(f), "rb").read())
        open(p(f), "wb").write(change(b))
        return f

    def flip(b):
        b[len(b) // 2] ^= 0x55
        return b
    cases = [("none", empty, "no saved state"), ("cut", bytes_of("cut", lambda b: b[:len(b) // 2]), "damaged"),
             ("flip", bytes_of("flip", flip), "damaged"), ("zero", bytes_of("zero", lambda b: b""), "damaged"),
             ("format", rewrite(folder, "level2", os.path.join(root, "s_format"), lambda h, doc: h.update(format=0)), "format 0"),
             ("kept", rewrite(folder, "level2", os.path.join(root, "s_kept"), lambda h, doc: doc["roots"]["step"].pop("kept")),
              "lacks what the code reads from it: kept")]
    f = os.path.join(root, "s_sum")                          # whole as a gzip file, the body not the header's
    shutil.copytree(folder, f)
    head, doc = stages.load(p(f))
    doc["nodes"] = doc["nodes"][:-1]
    stages.write(p(f), head, json.dumps(doc).encode("ascii"))
    cases.append(("sum", f, "damaged"))
    for name, f, said in cases:
        code, U, out = run(d, os.path.join(root, "o_file"), start="level3", stages_dir=f)
        if U is not None or said not in str(code):
            bad.append("file %s: %s" % (name, code))
    code, U, out = run(d, os.path.join(root, "o_start"), "start", start="window", stages_dir=pf)
    if U is not None or "knows no B._start0" not in str(code) or "--accept B._start0" not in str(code):
        bad.append("start: %s" % (code,))
    o = os.path.join(root, "o_accept")
    code, U, out = run(d, o, "start", start="window", stages_dir=pf, accept="B._start0")
    if U is None or U["resumed"].get("accepted") != ["B._start0"] or text(o) != plain:
        bad.append("accept: %s %s" % (code, U and U["resumed"]))
    records(root, d, folder, bad)
    for kw, said in (({"start": "level9"}, "no such stage"), ({"start": "U2:level2"}, "U2 is not solved"), ({"state": "resumed"}, "belong to --from"),
                     ({"accept": "B._x"}, "belong to --from"), ({"start": "level2", "stages_dir": "-"}, "needs the saved states")):
        code, U, out = run(d, os.path.join(root, "o_opt"), **kw)
        if U is not None or said not in str(code):
            bad.append("options %s: %s" % (kw, code))
    return len(cases)


def records(root, d, folder, bad):
    def drop(*what):
        def change(head, doc):
            for part, name, key in what:
                n = doc["nodes"][doc["roots"][part][name][0]]
                k = n.index(key, 1)
                del n[k:k + 2]
        return change
    gone = (("B", "_pre_parts", "low"), ("step", "rec", "no_via"))
    o = os.path.join(root, "o_record")
    try:
        code, U, out = run(d, o, start="paths", stages_dir=rewrite(folder, "level3", os.path.join(root, "s_record"), drop(*gone)))
    except RuntimeError as e:
        code, U = "found by the worker only: " + str(e).strip().splitlines()[-1], None
    if U is not None or 'B._pre_parts["low"]' not in str(code) or 'rec["no_via"]' not in str(code) or os.path.exists(os.path.join(o, assign.LIVE)):
        bad.append("record: %s, the worker started: %s" % (code, os.path.exists(os.path.join(o, assign.LIVE))))
    # the same key when the code only asks for it with .get: listed, not refused
    look = stages.shapes()
    stages._shapes = look[:2] + (look[2] - {"low"},)
    try:
        head, say = stages.check(rewrite(folder, "level3", os.path.join(root, "s_get"), drop(gone[0])), "", "U1", "paths",
                                 *(lambda P: (P, P.bgas["U1"]))(data.load(d)), stages.load(stages.path_of(folder, "U1", "level3"))[0]["run"])
        if len(say) != 1 or 'B._pre_parts["low"]' not in say[0]:
            bad.append("record asked for with .get: %s" % say)
    except data.FanError as e:
        bad.append("record asked for with .get: refused: %s" % e)
    finally:
        stages._shapes = look
    # not empty: what is compared in the states of a whole run, and nothing missing there
    seen = {}
    for st in stages.STAGES:
        got = stages.lacking(stages.load(stages.path_of(folder, "U1", st))[1])
        seen[st] = got[2]
        if got[0] or got[1]:
            bad.append("records of the state after %s: said to lack %s" % (st, got[:2]))
    if not all({"B._pre_parts", "rec"} <= set(seen[st]) for st in stages.STAGES[1:]):
        bad.append("records compared: %s" % seen)


def crash(root, d, bad):
    o = os.path.join(root, "crash")
    os.makedirs(o)
    p = os.path.join(o, "fan_assign.json")
    open(p, "w").write("an earlier product")
    worker, buf = assign.WORKER, io.StringIO()
    assign.WORKER, os.environ["FANOUT_STAGES_CASE"] = CASE, "crash"
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            code = assign.main([d, "--out", o])
    except Exception as e:                                   # (python's own exit code for it: 1)
        code = "1, by %s" % type(e).__name__
    finally:
        assign.WORKER = worker
        os.environ.pop("FANOUT_STAGES_CASE", None)
    if code != getattr(assign, "CRASH", None) or code in (0, 1, 2, 3) or open(p).read() != "an earlier product" or "a defect (fanout_stages)" not in buf.getvalue() \
            or "no product" not in buf.getvalue():
        bad.append("crash: exit %s, %s" % (code, buf.getvalue()[-400:]))


def main():
    root = tempfile.mkdtemp(prefix="fanout_stages_")
    bad = []
    sizes, rounds, no, files_ = {}, 0, 0, 0
    try:
        if kinds():
            bad.append("containers read back otherwise: %s" % kinds())
        if sets():
            bad.append("sets: %d of 400 iterate in another order when read back" % sets())
        d, _, want, folder, sizes = room(root, bad)
        if not bad:
            rounds = guard(root, bad)
            plain, pf = hidden(root, d, want, folder, bad)
            no = changed(root, d, folder, bad)
            files_ = broken(root, d, plain, pf, folder, bad)
            crash(root, d, bad)
    finally:
        if not bad:
            shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_stages (kept %s): %s" % (root, "; ".join(bad)))
        return 1
    print("OK fanout_stages: --from level2, level3, paths, window, product the whole run's product (lanes, parts, low-priority ball, windows; "
          "the neck guard's round %d); an attribute nobody lists kept, an object refused by name; a run stopped in the paths step went on; %d changed data and %d broken "
          "files refused, a record without a key refused by name before the solve, a crash exit %d; states %s KB" % (rounds, no, files_, assign.CRASH, " / ".join("%.0f" % (v / 1000) for v in sizes.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
