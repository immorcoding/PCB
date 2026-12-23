"""Issue 310: the assign worker's state at the end of each stage, and a run that starts again from one.

    build <board> fanout --bga U1 --from level2        assign <board dir> --bga U1 --from level2 [--accept B._x] [--state resumed]

Stages, in order: level1, level2, level3, paths (with the cells and path rounds: up to the window step), window. Each
is saved at its end to <dir>/<ref>.<stage>.json.gz (dir: the board's out/fanout/stages/; assign --out DIR: DIR/stages/;
--stages DIR, "-": none). --from names the first stage solved again, the ones before it are read: level2 reads level1,
level3 reads level2, paths reads level3, window reads paths, product reads window (only the product is made again). A run made that way
saves its later stages to <dir>/resumed/, never over a whole run's; --state resumed reads from there.

What is stored: a difference, no list kept by hand. `begin` takes a digest of every attribute of the BGA (B), of its
balls, of the problem (P) and of every data global and function attribute of the fan-out's modules (the virtual clock,
SOLVES, FAULTS, route.wide ...) as loaded, `built` of the parts' candidates (B.cap_cands: C) as built. `save` stores
what has another digest now, with the step's own variables. An attribute added to B by any step is in it by itself.
    plain data   None, bool, int, float, str, list, tuple, dict, OrderedDict, defaultdict, Counter, set, frozenset, deque,
                 numpy arrays and numbers, caps.Box by its fields. Two references to one list stay one list.
    paths        an object of the program (a ball, a candidate, a region) is stored as the way to it from B, P or C and
                 looked up in the data as they are now; a plain list or dict of the loaded data that a stored value
                 refers to as well (by its value and its path: the current one when it is equal, else the value)
    left out     CACHES: module data that change no result
    refused      anything else, named by its path: the stage is not saved, the solve goes on, the run says so (RUN["bad"])
What is read (`enter`): the data are loaded and the start code of the solve has run, then the difference is put on top;
the candidates are built by the code and the data as they are now, after what does not depend on them. So everything
after the start is the current code on the current data.
The records' shape (`lacking`, issue 318): a state written by another version may hold a record (a dict) without a key the
present code gives it. `shapes` reads from the source of the fan-out's modules which keys that are: of each attribute
(B._x, a ball's, the candidates') whose every value is a dict written out with its keys, or None, the keys all of them
have; of the step's variables the ones in MADE. A key the code asks for by ["key"] refuses, before the worker starts; one
it only asks for with .get is listed. Not compared: records inside records, records built key by key, tuples.

`differences` compares what the state was made from (every key of the problem and of the BGA's data, the run's options, the
fan-out's source files) with what is there now: HARD keys refuse, the others are listed; so does a record without a key
that is read (above). `enter` refuses as well: a step's
variable the code asks for and the state lacks; an attribute the start code sets and the state's code did not know
(--accept NAME takes the start code's value for it: B._x); from level3 on other candidates than the state's.

File: gzip, two lines: the header (JSON: format, ref, stage, saved, commit, code {file: sha}, run, data {key: value or
#hash}, attrs, cands, chain, body {sha, bytes}) and the body (JSON: Writer.doc). Written beside it and renamed.
"""
import ast, collections, ctypes, gzip, hashlib, importlib, io, json, math, os, pickle, subprocess, sys, time, types

from Tools.KiCadDesignTools.core import paths
from Tools.KiCadDesignTools.planning.fanout import data, progress

FORMAT = 1
STAGES = ("level1", "level2", "level3", "paths", "window")
FROM = STAGES + ("product",)                                 # what --from takes: the first one solved again
READS = {"level2": "level1", "level3": "level2", "paths": "level3", "window": "paths", "product": "window"}
RESUMED = "resumed"                                          # the sub-folder of the states a resumed run saves
PACKAGE = "Tools.KiCadDesignTools.planning.fanout"
MODULES = ("data", "caps", "lanes", "parts", "neck", "fill", "outline", "highs", "product", "geometry", "repair", "window", "model")
SKIP = ("stages", "progress")                                # modules without a state of a solve
CACHES = ("SAME_SOLVES",)                                    # module data that only save time (issue 311: the answers of solves
                                                             # already made, up to 256 MB): not stored, a run from a state
                                                             # starts with none and gets the same answers
MADE = {"rec": ("model", "_high")}                          # a step's variable that is a record: the function whose dict it is
LONG = 120                                                   # characters of a value kept in the header (else its hash)

# the worker's run: dir, from {ref: stage}, state ("" | RESUMED), accept, run options, main (the worker's module), base
# digests per BGA, the loop of the neck guard, bad [saves refused], read {ref: the record for the product}
RUN = {}


class StageError(data.FanError):
    pass


class Unknown(TypeError):
    """A value that is no plain data; its path is added on the way out."""


# ------------------------------------------------------------------------------------------------ the run's options
def parse(text, refs):
    """--from: "level2" (every BGA solved) or "U1:level2,U2:window" (the others whole) -> {ref: stage}, level1 left out."""
    out = {}
    items = [x.strip() for x in text.split(",") if x.strip()]
    for it in items:
        ref, _, st = it.rpartition(":")
        if st not in FROM:
            raise StageError("--from %s: no such stage (%s)" % (text, ", ".join(FROM)))
        if ref and ref not in refs:
            raise StageError("--from %s: %s is not solved in this run (%s)" % (text, ref, ", ".join(refs)))
        if not ref and len(items) > 1:
            raise StageError("--from %s: one stage, or REF:stage for each BGA" % text)
        for r in [ref] if ref else refs:
            out[r] = st
    if not items:
        raise StageError("--from needs a stage (%s)" % ", ".join(FROM))
    return {r: s for r, s in out.items() if s != "level1"}


def ended(ref, out, h0):
    """A BGA's solve ended: what the product says of it (raw: "resumed", "unsaved"). -> where its entries of
    data.SAFETY_HITS start (h0; for a resumed one where they started in the run its state is from)."""
    if not RUN:
        return h0
    if ref in RUN["read"]:
        out["resumed"] = RUN["read"][ref]
        h0 = RUN["hits"]
    if RUN["bad"]:
        out["unsaved"], RUN["bad"] = RUN["bad"], []
    return h0


def path_of(folder, ref, stage, state=""):
    return os.path.join(folder, *([RESUMED] if state else []), "%s.%s.json.gz" % (ref, stage))


def code_shas():
    here = os.path.dirname(os.path.abspath(__file__))
    out = {}
    for n in sorted(os.listdir(here)):
        if n.endswith(".py"):
            with open(os.path.join(here, n), "rb") as f:
                out[n] = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()[:12]
    return out


def commit():
    try:
        r = subprocess.run(["git", "rev-parse", "--short=10", "HEAD"], cwd=paths.REPO, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=20)
        return r.stdout.decode("ascii", "replace").strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


# ------------------------------------------------------------------------------------------------ the data compared
# a change of one of these makes the saved sites, layers and flows wrong: refused. (The balls' names: a ball more or less)
HARD_BGA = ("px", "py", "ncol", "nrow", "pad_layer", "cap_layer", "layers", "sig_layers", "closed", "out_sites", "empty_sites",
            "mid_sites", "rules")
HARD_BALL = ("c", "r", "net", "kind", "sites", "layers", "pin")


def describe(P, B, run):
    """{key: value (JSON text, a long one as #hash)} of what a solve of B reads (data.fingerprint's parts, key by key)."""
    out = {}

    def put(key, v, deep):
        if isinstance(v, dict) and v and deep:
            for k in v:
                put("%s.%s" % (key, k), v[k], deep - 1)
            return
        t = json.dumps(v, sort_keys=True, ensure_ascii=False)
        out[key] = t if len(t) <= LONG else "#" + hashlib.sha256(t.encode("utf-8")).hexdigest()[:16]
    prob = data._canon(data._top(P, data.FP_SKIP), set())
    prob.get("solve", {}).pop("time", None)                  # (run.time)
    for k, v in prob.items():
        put(k, v, 1)
    for k, v in data._canon(data._top(B), set()).items():
        put("bga." + k, v, 2 if k == "balls" else 1)
    for k, v in run.items():
        put("run." + k, v, 0)
    return out


def hard(key):
    p = key.split(".")
    if p[0] == "run":
        return p[1] == "capacity"
    if p[0] != "bga":
        return False
    if p[1] == "balls":
        return p[-1] in HARD_BALL
    return p[1] in HARD_BGA


def differences(head, now, shas):
    """-> ([what refuses], [what is only said]): the header's data and code against the present ones."""
    old = head["data"]
    no, say = [], []
    names = lambda d: {k[len("bga.balls."):].rsplit(".", 1)[0] for k in d if k.startswith("bga.balls.")}
    was, is_ = names(old), names(now)
    for text, gone in (("gone", was - is_), ("new", is_ - was)):
        if gone:
            no.append("ball%s %s: %s" % ("s" if len(gone) > 1 else "", text, " ".join(sorted(gone, key=lambda n: (len(n), n))[:20])))
    for k in sorted(set(old) | set(now)):
        if k.startswith("bga.balls.") and k[len("bga.balls."):].rsplit(".", 1)[0] not in was & is_:
            continue
        a, b = old.get(k, "absent"), now.get(k, "absent")
        if a != b:
            (no if hard(k) else say).append("%s: %s -> %s" % (k, a, b))
    files = sorted(f for f in set(head["code"]) | set(shas) if head["code"].get(f) != shas.get(f))
    if files:
        say.append("code (saved by %s): %s" % (head.get("commit") or "no commit", " ".join(files)))
    return no, say


# ------------------------------------------------------------------------------------------------ the records' shape
_shapes = None                                               # (once per process)


def _literal(v):
    """The string keys an expression's value has for certain: a dict display, dict(...) with keywords or of one; {}: None
    (no record); None: not known. "x if c else y": what both have."""
    if isinstance(v, ast.Constant) and v.value is None:
        return {}
    if isinstance(v, ast.Dict):
        return {k.value for k in v.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
    if isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "dict":
        return {k.arg for k in v.keywords if k.arg} | set((_literal(v.args[0]) if v.args else None) or ())
    if isinstance(v, ast.IfExp):
        a, b = _literal(v.body), _literal(v.orelse)
        return b if a == {} else a if b == {} else None if a is None or b is None else a & b
    return None


def shapes():
    """-> ({attribute: keys}, {step's variable: keys}, {the keys read by ["key"] anywhere}) of the present code (`lacking`)."""
    global _shapes
    if _shapes is not None:
        return _shapes
    given, step, read, popped = {}, {}, set(), set()

    def give(d, name, value):
        got = _literal(value)
        if type(got) is dict:                                # None: no record to compare then
            return
        d[name] = None if got is None or d.get(name, got) is None else d.get(name, got) & got

    def targets(t, value):
        if isinstance(t, (ast.Tuple, ast.List)):
            same = isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(t.elts)
            for i, x in enumerate(t.elts):
                yield from targets(x, value.elts[i] if same else ast.Name("?"))
        else:
            yield t, value
    here = os.path.dirname(os.path.abspath(__file__))
    for m in MODULES:
        with open(os.path.join(here, m + ".py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign):
                for t, v in (x for t in n.targets for x in targets(t, n.value)):
                    if isinstance(t, ast.Attribute):
                        give(given, t.attr, v)
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For)) and isinstance(n.target, ast.Attribute):
                given[n.target.attr] = None
            elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
                if isinstance(n.ctx, ast.Load):
                    read.add(n.slice.value)
                elif isinstance(n.ctx, ast.Del):
                    popped.add(n.slice.value)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "pop" and n.args \
                    and isinstance(n.args[0], ast.Constant):
                popped.add(n.args[0].value)                  # (a key taken out again may be missing by right)
            elif isinstance(n, ast.FunctionDef):
                for name, at in MADE.items():
                    if at == (m, n.name):
                        for x in ast.walk(n):
                            if isinstance(x, ast.Assign) and _literal(x.value):
                                for t in x.targets:
                                    if isinstance(t, ast.Name) and t.id == name:
                                        give(step, name, x.value)
    clean = lambda d: {k: v - popped for k, v in d.items() if v and v - popped}
    _shapes = clean(given), clean(step), read
    return _shapes


def lacking(doc):
    """The records of a state against the present code -> ([name["key"] missing that the code reads], [... only asks for
    with .get], {the records compared})."""
    given, step, read = shapes()
    nodes, R = doc["nodes"], doc["roots"]
    no, say, seen = [], [], set()

    def keys(v):
        if not isinstance(v, list) or len(v) != 1:
            return None
        n = nodes[v[0]]
        if n[0] == "@":
            return keys(n[2])
        return {k for k in n[2 if n[0] == "D" else 1::2] if isinstance(k, str)} if n[0] in ("d", "O", "C", "D") else None

    def look(at, name, v, want):
        got = keys(v) if want else None
        if got is None:
            return
        seen.add(at + name)
        for k in sorted(want - got):
            (no if k in read else say).append('%s%s["%s"]' % (at, name, k))
    for at, d in [("B.", R["B"]), ("P.", R["P"]), ("the candidates' ", (R["C"] or {}).get("attrs", {}))] + [
            ("B.balls[%s]." % n, d) for n, d in R["balls"].items()]:
        for k, v in d.items():
            look(at, k, v, given.get(k))
    for k, v in R["step"].items():
        look("", k, v, step.get(k))
    return no, say, seen


def shape(frm, ref, head, doc):
    """`lacking` for a run of `ref` from stage `frm` -> [what is only said]; StageError when a key that is read is missing."""
    no, say, _ = lacking(doc)
    if no:
        raise StageError("--from %s: the state of %s after %s (saved %s by %s) was written by code whose records lack what the "
                         "present code reads from them: %s. Solve it from an earlier stage's state or from level 1" % (
                             frm, ref, head["stage"], head["saved"], head.get("commit") or "no commit", ", ".join(no)))
    return ["the state's %s: not there, the code asks for it with a default" % x for x in say]


# ------------------------------------------------------------------------------------------------ digests
class _Token:
    __slots__ = ("text",)

    def __init__(self, text):
        self.text = text


def _roots(P, B):
    """{id: token} of the objects whose attributes are compared one by one: in another attribute they are only named."""
    out = {id(P): "P", id(B): "B"}
    for n, b in B.balls.items():
        out[id(b)] = "ball " + n
    for r, b in P.bgas.items():
        out.setdefault(id(b), "BGA " + r)
    C = getattr(B, "cap_cands", None)
    if C is not None:
        out[id(C)] = "C"
    return out


class _Digester(pickle.Pickler):
    """The pickle of a value as its digest (never read back): the same object unchanged gives the same bytes."""

    def __init__(self, f, roots):
        super().__init__(f, protocol=5)
        self.roots = roots

    def reducer_override(self, o):
        if o is str:                                         # (what stands for the others below)
            return NotImplemented
        if id(o) in self.roots:
            return str, (self.roots[id(o)],)
        if isinstance(o, (types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.ModuleType, type)):
            return str, ("<%s %s>" % (type(o).__name__, getattr(o, "__qualname__", getattr(o, "__name__", "?"))),)
        return NotImplemented


def _digest(v, roots):
    if v is None or type(v) in (bool, int, float, str):
        return (type(v).__name__, v) if v == v else ("nan",)
    f = io.BytesIO()
    try:
        _Digester(f, roots).dump(v)
    except Exception:
        return None                                          # never equal: stored, or refused by name when it cannot be
    return hashlib.blake2b(f.getbuffer(), digest_size=16).digest()


def _same(a, b):
    return a is not None and a == b


def _is_data(v):
    return not isinstance(v, (types.FunctionType, types.BuiltinFunctionType, types.MethodType, types.ModuleType, type)) \
        and not callable(v)


def _modules():
    """{name: module}: the fan-out's modules as loaded ("model": the worker's own, __main__ when it runs as one;
    "model (import)": the second copy window.py imports then)."""
    out = {}
    main = RUN.get("main")
    if main is not None:
        out["model"] = main
    for full, m in list(sys.modules.items()):
        if m is None or not full.startswith(PACKAGE + "."):
            continue
        n = full[len(PACKAGE) + 1:]
        if "." in n or n in SKIP or m is main:
            continue
        out["model (import)" if n == "model" and main is not None else n] = m
    return out


def _globals_of(m):
    """{name: value} of a module's data, {function name: its attributes}."""
    g, f = {}, {}
    for k, v in vars(m).items():
        if k.startswith("__") or k in CACHES:
            continue
        if isinstance(v, types.FunctionType):
            if v.__module__ == m.__name__:
                f[k] = vars(v)
        elif _is_data(v):
            g[k] = v
    return g, f


def begin(P, B):
    """A BGA's solve starts (the data as loaded): the digests everything is compared with later, and the data's keys."""
    if not RUN:
        return
    for n in MODULES:
        importlib.import_module(PACKAGE + "." + n)
    roots = _roots(P, B)
    if "modules" not in RUN:                                 # (once: the modules as they are before the first BGA)
        RUN["modules"] = {n: ({k: _digest(v, roots) for k, v in g.items()}, {k: {a: _digest(x, roots) for a, x in d.items()} for k, d in f.items()})
                          for n, m in _modules().items() for g, f in [_globals_of(m)]}
    RUN["base"] = {"ref": B.ref, "B": {k: _digest(v, roots) for k, v in vars(B).items() if k != "cap_cands"},
                   "P": {k: _digest(v, roots) for k, v in vars(P).items() if k != "bgas"},
                   "balls": {n: {k: _digest(v, roots) for k, v in vars(b).items()} for n, b in B.balls.items()}, "C": None}
    RUN["data"] = describe(P, B, RUN["run"])
    RUN["loop"] = None
    RUN["doc"] = RUN["head"] = None
    RUN["hits"] = len(data.SAFETY_HITS)
    st = RUN["from"].get(B.ref)
    if st:
        head, RUN["doc"] = load(path_of(RUN["dir"], B.ref, READS[st], RUN["state"]))
        RUN["head"] = head


def built(P, B):
    """The parts' candidates as built, before a step changes them (model._solve_bga; again in each round of the neck
    guard)."""
    if not RUN or not RUN.get("base"):
        return
    C = getattr(B, "cap_cands", None)
    if C is None:
        RUN["base"]["C"] = None
        return
    roots = _roots(P, B)
    RUN["base"]["C"] = {"attrs": {k: _digest(v, roots) for k, v in vars(C).items() if k != "cands"},
                        "cands": [_digest(r, roots) for r in C.cands], "sig": signature(C)}


def signature(C):
    """The candidates' identity (which part, where, on which vias), in order: chosen parts are indices into them."""
    h = hashlib.sha256()
    for r in C.cands:
        T = C.types[r["type"]]
        h.update(repr((T["refs"], T["rail"], T["gnd"], T["lib"], r["theta"], tuple(r["centre"]),
                       [(r[k]["site"] and tuple(r[k]["site"]), r[k]["net"], r[k]["path"] and [tuple(q) for q in r[k]["path"]])
                        for k in ("rail", "gnd")])).encode("utf-8"))
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ plain data
# A set's iteration order is its table's: where the hashes put the items, who came first where two meet, how large the
# table had grown, which places a removed item left. Steps iterate sets, so a set read back gets the same table: its plan
# is the table's size and the items in an order that puts each into its place again, ("g", place) for a left one.
_FAR = 1 << 40                                               # (an int whose hash is the place, no real item)


class _Stop(Exception):
    pass


class _Halt:
    """Equal in hash to a set's first item: comparing the two ends set.update after it has made room."""

    def __init__(self, h):
        self.h = h

    def __hash__(self):
        return self.h

    def __eq__(self, other):
        raise _Stop()


def _table(s):
    """CPython's table of a set -> (mask, {place: (item,) | None (left by a removed one)}); None when it is not laid out
    as known (then the order alone is kept)."""
    if sys.implementation.name != "cpython":
        return None
    read = lambda at, n: list((ctypes.c_ssize_t * n).from_address(at))
    fill, used, mask, at = read(id(s) + object.__basicsize__, 4)
    if used != len(s) or mask & (mask + 1) or not 7 <= mask < 1 << 24 or not used <= fill <= mask:
        return None
    raw, it, out = read(at, 2 * (mask + 1)), iter(s), {}
    for i in range(mask + 1):
        k, h = raw[2 * i], raw[2 * i + 1]
        if k and h == -1:
            out[i] = None
        elif k:
            x = next(it, None)
            if id(x) != k or hash(x) != h:
                return None
            out[i] = (x,)
    return (mask, out) if len(out) == fill else None


def _set_plan(s):
    """-> (table size, [(True, item) | (False, place)] in the order to put them in), or None."""
    t = _table(s)
    if t is None:
        return None
    mask, at = t
    order, done = [], set()

    def put(i):
        if i in done:
            return True
        done.add(i)
        if at[i] is None:
            order.append((False, i))
            return True
        h = hash(at[i][0])
        p, j = h & ((1 << 64) - 1), h & mask                 # set_add_entry's way: nine beside, then a jump
        while True:
            for q in range(j, j + (9 if j + 9 <= mask else 0) + 1):
                if q == i:
                    order.append((True, at[i][0]))
                    return True
                if q not in at or not put(q):                # what it was turned away from comes first
                    return False
            p >>= 5
            j = (j * 5 + 1 + p) & mask
    return (mask + 1, order) if all(put(i) for i in at) else None


def _set_make(size, seq):
    vals = [x if real else x + size * _FAR for real, x in seq]
    s = set(vals[:1])
    if size > 8 and vals:
        try:
            h = hash(vals[0])
            s.update(dict.fromkeys([_Halt(h)] + [i for i in range(5 * _FAR, 5 * _FAR + max(size // 4, 5) - 1) if i != h]))
        except _Stop:
            pass
    for x in vals[1:]:
        s.add(x)
    for (real, _), x in zip(seq, vals):
        if not real:
            s.discard(x)
    return s


FACTORY = {"list": list, "set": set, "int": int, "float": float, "dict": dict}


def _values():
    """The program's classes stored as values: {name: (class, fields)}."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    return {"caps.Box": (caps.Box, caps.Box.__slots__)}


class Writer:
    """Values as a table of nodes. A scalar stands for itself (["f", "inf"]: not finite); [i] is node i. Nodes: ["l" |
    "t" | "q", item ...] (list, tuple, deque), ["s", table size, item | ["g", place] ...] (set: _set_plan), ["z", 0 | 1,
    item ...] (frozenset), ["d" | "O" | "C", key, value ...] (dict,
    OrderedDict, Counter), ["D", factory, key, value ...], ["n", dtype, value], ["a", dtype, shape, values], ["V", class,
    field ...], ["@", path, value | null] (an object of the data, a path from B, P or C; value: a plain one's own)."""

    def __init__(self, known):
        self.nodes, self.seen, self.known, self.hold = [], {}, known, []
        self.values = {c: (n, f) for n, (c, f) in _values().items()}
        self.sets = self.loose = 0

    def add(self, v, where):
        if v is None or type(v) in (bool, int, str):
            return v
        if type(v) is float:
            return v if math.isfinite(v) else ["f", repr(v)]
        i = self.seen.get(id(v))
        if i is not None:
            return [i]
        try:
            return [self._node(v)]
        except Unknown as e:
            raise Unknown("%s%s" % (where, e)) from None

    def _node(self, v):
        i = len(self.nodes)
        node = []
        self.nodes.append(node)
        self.seen[id(v)] = i
        self.hold.append(v)                                  # (its id stays its own while the table is made)
        t = type(v)
        at = self.known.get(id(v))
        if at is not None:
            node += ["@", self._path(at), None]
            if t in (list, dict, set, collections.OrderedDict, collections.defaultdict, collections.Counter, collections.deque):
                j = len(self.nodes)
                self.nodes.append([])
                self._fill(self.nodes[j], v, t)
                node[2] = [j]
            return i
        self._fill(node, v, t)
        return i

    def _path(self, at):
        root, steps = at
        out = [root]
        for kind, k in steps:
            out += [kind, k if kind == "." else self.add(k, "")]
        return out

    def _fill(self, node, v, t):
        import numpy as np
        if t in (list, tuple, collections.deque):
            node.append({list: "l", tuple: "t"}.get(t, "q"))
            for k, x in enumerate(v):
                node.append(self.add(x, "[%d]" % k))
        elif t in (set, frozenset):
            self.sets += 1
            plan, how = _set_plan(v), 0
            if t is set:
                got = _set_make(*plan) if plan else set(v)
                how = plan[0] if plan else 0
            else:                                            # (made at once: from a list or from a dict's keys)
                plan = plan and (0, [x for x in plan[1] if x[0]])
                items = [x for _, x in plan[1]] if plan else list(v)
                got = frozenset(items)
                if list(got) != list(v):
                    got, how = frozenset(dict.fromkeys(items)), 1
            self.loose += list(got) != list(v)               # (another order when read: counted in the header)
            node += ["s" if t is set else "z", how]
            for real, x in plan[1] if plan else [(True, x) for x in v]:
                node.append(self.add(x, "{%s}" % (x,) if type(x) in (str, int) else "{..}") if real else ["g", x])
        elif t in (dict, collections.OrderedDict, collections.Counter, collections.defaultdict):
            if t is collections.defaultdict:
                n = getattr(v.default_factory, "__name__", None)
                if FACTORY.get(n) is not v.default_factory:
                    if v.default_factory is collections.Counter:
                        n = "Counter"
                    else:
                        raise Unknown(": a defaultdict of %r" % (v.default_factory,))
                node += ["D", n]
            else:
                node.append({dict: "d", collections.OrderedDict: "O"}.get(t, "C"))
            for k, x in v.items():
                node += [self.add(k, "(key)"), self.add(x, "[%r]" % (k,) if type(k) in (str, int, tuple) else "[..]")]
        elif isinstance(v, np.generic) and v.dtype.kind in "biufU":
            node += ["n", v.dtype.str, repr(v.item()) if v.dtype.kind == "f" else v.item()]
        elif t is np.ndarray and v.dtype.kind in "biuf":
            node += ["a", v.dtype.str, list(v.shape), v.tobytes().hex()]
        elif t in self.values:
            n, fields = self.values[t]
            node += ["V", n]
            for f in fields:
                node += [f, self.add(getattr(v, f), "." + f)]
        else:
            raise Unknown(": %s.%s, no plain data" % (t.__module__, t.__name__))


class Reader:
    def __init__(self, nodes, root):
        self.nodes, self.root, self.got, self.values = nodes, root, {}, _values()

    def get(self, v):
        if not isinstance(v, list):
            return v
        if len(v) == 2:
            return float(v[1])
        i = v[0]
        if i not in self.got:
            self._make(i)
        return self.got[i]

    def _make(self, i):
        import numpy as np
        n = self.nodes[i]
        t, rest = n[0], n[1:]
        if t == "l":
            o = self.got[i] = []
            o.extend(self.get(x) for x in rest)
        elif t == "t":
            self.got[i] = tuple([self.get(x) for x in rest])
        elif t == "z":
            items = [self.get(x) for x in rest[1:]]
            self.got[i] = frozenset(dict.fromkeys(items) if rest[0] else items)
        elif t == "s":
            gap = lambda x: isinstance(x, list) and x[0] == "g"
            self.got[i] = _set_make(rest[0], [(False, x[1]) if gap(x) else (True, self.get(x)) for x in rest[1:]])
        elif t == "q":
            o = self.got[i] = collections.deque()
            o.extend(self.get(x) for x in rest)
        elif t in "dOCD":
            if t == "D":
                f, rest = rest[0], rest[1:]
                o = collections.defaultdict(collections.Counter if f == "Counter" else FACTORY[f])
            else:
                o = {"d": dict, "O": collections.OrderedDict, "C": collections.Counter}[t]()
            self.got[i] = o
            for k, x in zip(rest[::2], rest[1::2]):
                o[self.get(k)] = self.get(x)                 # (an OrderedDict keeps its order itself: never past it)
        elif t == "n":
            self.got[i] = np.dtype(rest[0]).type(float(rest[1]) if rest[0][1] == "f" else rest[1])
        elif t == "a":
            self.got[i] = np.frombuffer(bytes.fromhex(rest[2]), dtype=np.dtype(rest[0])).reshape(rest[1]).copy()
        elif t == "V":
            cls, fields = self.values.get(rest[0], (None, ()))
            f = dict(zip(rest[1::2], rest[2::2]))
            if cls is None or set(f) != set(fields):
                raise StageError("the saved %s has the fields %s, the code's %s" % (rest[0], " ".join(sorted(f)), " ".join(sorted(fields)) or "is gone"))
            o = self.got[i] = cls.__new__(cls)
            for k, x in f.items():
                setattr(o, k, self.get(x))
        elif t == "@":
            try:
                o = self.root(rest[0][0])
                for kind, k in zip(rest[0][1::2], rest[0][2::2]):
                    o = getattr(o, k) if kind == "." else o[self.get(k)]
            except (AttributeError, KeyError, IndexError, TypeError):
                if rest[1] is None:
                    raise StageError("the saved state refers to %s, which the data have no more" % self._name(rest[0])) from None
                o = None
            if rest[1] is not None:                          # a plain one: the current object only when it is the same
                own = self.get(rest[1])
                if type(o) is not type(own) or o != own:
                    o = own
            self.got[i] = o
        else:
            raise StageError("a node of kind %r" % (t,))

    def _name(self, p):
        return p[0] + "".join("." + k if kind == "." else "[%s]" % (self.get(k),) for kind, k in zip(p[1::2], p[2::2]))


def _uses(nodes, v, root, memo):
    """Does the stored value v refer to an object under `root` ("C")?"""
    if not isinstance(v, list) or len(v) != 1:
        return False
    todo, seen = [v[0]], set()
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        if memo.get(i):
            return True
        n = nodes[i]
        if n[0] == "@":
            if n[1][0] == root:
                memo[i] = True
                return True
            todo += [x[0] for x in n[1][2::2] if isinstance(x, list) and len(x) == 1]
            if n[2]:
                todo.append(n[2][0])
        elif n[0] not in "na":
            todo += [x[0] for x in n[1:] if isinstance(x, list) and len(x) == 1]
    for i in seen:
        memo[i] = False
    return False


def _index(known, v, root, steps):
    """Every list, dict, set and object of the program under v into known {id: (root, steps)}."""
    todo = [(v, steps)]
    while todo:
        v, st = todo.pop()
        t = type(v)
        if v is None or t in (bool, int, float, str) or id(v) in known or not _is_data(v):
            continue
        if t is tuple:
            pass                                             # (a value of its own; what it holds is indexed)
        elif t is frozenset or t.__module__ == "numpy":
            continue
        else:
            known[id(v)] = (root, st)
        if t in (list, tuple, collections.deque):
            todo += [(x, st + (("[", k),)) for k, x in enumerate(v)]
        elif isinstance(v, dict):
            todo += [(x, st + (("[", k),)) for k, x in v.items()]
        elif t is not set:
            names = [s for c in t.__mro__ for s in getattr(c, "__slots__", ())] + list(getattr(v, "__dict__", ()))
            todo += [(getattr(v, k), st + ((".", k),)) for k in names if hasattr(v, k)]


# ------------------------------------------------------------------------------------------------ save
def _changed(P, B):
    """What has another digest than at the start, and where the unchanged objects are -> (the difference with live
    values, known {id: path})."""
    base, roots = RUN["base"], _roots(P, B)
    known = {id(P): ("P", ()), id(B): ("B", ())}
    for n, b in B.balls.items():
        known[id(b)] = ("B", ((".", "balls"), ("[", n)))
    C = getattr(B, "cap_cands", None)
    if C is not None:
        known[id(C)] = ("C", ())
    out = {"B": {}, "B_gone": [], "P": {}, "balls": {}, "modules": {}, "C": None}
    keep = []

    def part(d, was, root, steps):
        diff = {}
        for k, v in d.items():
            if _same(was.get(k), _digest(v, roots)):
                keep.append((v, root, steps + ((".", k),)))
            else:
                diff[k] = v
        return diff
    out["B"] = part({k: v for k, v in vars(B).items() if k != "cap_cands"}, base["B"], "B", ())
    out["B_gone"] = sorted(set(base["B"]) - set(vars(B)))
    out["P"] = part({k: v for k, v in vars(P).items() if k != "bgas"}, base["P"], "P", ())
    for n, b in B.balls.items():
        d = part(vars(b), base["balls"][n], "B", ((".", "balls"), ("[", n)))
        if d:
            out["balls"][n] = d
    if C is not None:
        bc = base["C"]
        attrs = part({k: v for k, v in vars(C).items() if k != "cands"}, bc["attrs"], "C", ())
        n0 = len(bc["cands"])
        cands = {}
        for k, r in enumerate(C.cands):
            if k < n0 and _same(bc["cands"][k], _digest(r, roots)):
                keep.append((r, "C", ((".", "cands"), ("[", k))))
            else:
                cands[k] = r
        out["C"] = {"attrs": attrs, "cands": cands, "n": len(C.cands), "built": n0}
    for n, m in _modules().items():
        if n not in RUN["modules"]:
            raise Unknown("module %s: loaded after the start (add it to stages.MODULES)" % n)
        g0, f0 = RUN["modules"][n]
        g, f = _globals_of(m)
        dg = {k: v for k, v in g.items() if not _same(g0.get(k), _digest(v, roots))}
        df = {k: {a: x for a, x in d.items() if not _same(f0.get(k, {}).get(a), _digest(x, roots))} for k, d in f.items()}
        df = {k: d for k, d in df.items() if d}
        if dg or df:
            out["modules"][n] = {"g": dg, "f": df}
    for v, root, steps in keep:
        _index(known, v, root, steps)
    return out, known


def save(P, B, stage, **step):
    """The state at the end of `stage`: the difference and the step's own variables. Never stops the solve."""
    if not RUN or not RUN.get("dir") or not RUN.get("base"):
        return
    t0 = time.time()
    try:
        diff, known = _changed(P, B)
        w = Writer(known)
        roots = {"step": {k: w.add(v, "the step's %s" % k) for k, v in step.items()}}
        roots["loop"] = {k: w.add(v, "the neck guard's %s" % k) for k, v in (RUN["loop"] or {}).items()}
        roots["B"] = {k: w.add(v, "B." + k) for k, v in diff["B"].items()}
        roots["B_gone"] = diff["B_gone"]
        roots["P"] = {k: w.add(v, "P." + k) for k, v in diff["P"].items()}
        roots["balls"] = {n: {k: w.add(v, "B.balls[%s].%s" % (n, k)) for k, v in d.items()} for n, d in diff["balls"].items()}
        roots["modules"] = {n: {"g": {k: w.add(v, "%s.%s" % (n, k)) for k, v in d["g"].items()},
                                "f": {k: {a: w.add(v, "%s.%s.%s" % (n, k, a)) for a, v in x.items()} for k, x in d["f"].items()}}
                            for n, d in diff["modules"].items()}
        C = diff["C"]
        roots["C"] = None if C is None else {
            "attrs": {k: w.add(v, "the candidates' %s" % k) for k, v in C["attrs"].items()},
            "cands": {str(k): w.add(v, "candidate %d" % k) for k, v in C["cands"].items()}, "n": C["n"], "built": C["built"]}
        body = json.dumps({"roots": roots, "nodes": w.nodes}, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        head = {"format": FORMAT, "tool": "planning.fanout.stages", "ref": B.ref, "stage": stage, "saved": progress.stamp(),
                "commit": RUN["commit"], "code": RUN["code"], "run": RUN["run"], "data": RUN["data"], "attrs": sorted(vars(B)),
                "cands": RUN["base"]["C"]["sig"] if RUN["base"]["C"] else None, "sets": [w.sets, w.loose],
                "hits": RUN["hits"],
                "chain": RUN["read"][B.ref]["chain"] + [_link(RUN["read"][B.ref])] if B.ref in RUN["read"] else [],
                "body": {"sha": hashlib.sha256(body).hexdigest(), "bytes": len(body)}}
        path = path_of(RUN["dir"], B.ref, stage, RESUMED if B.ref in RUN["read"] else "")
        write(path, head, body)
        progress.line("%s: state after %s saved: %s, %.2f MB (%.1f MB plain), %.1f s" % (
            B.ref, stage, path.replace("\\", "/"), os.path.getsize(path) / 1e6, len(body) / 1e6, time.time() - t0))
    except Exception as e:                                   # the solve is worth more than its state
        text = "%s: the state after %s was not saved: %s" % (B.ref, stage, e if isinstance(e, Unknown) else "%s: %s" % (type(e).__name__, e))
        RUN["bad"].append(text)
        progress.line(text)


def write(path, head, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=5, mtime=0) as f:
            f.write(json.dumps(head, ensure_ascii=True).encode("ascii") + b"\n" + body + b"\n")
        raw.flush()
        os.fsync(raw.fileno())
    os.replace(tmp, path)                                    # the one before stays until this one is whole


def load(path, parse=True):
    """-> (header, the body's document; parse = False: None); StageError when it is not whole."""
    try:
        with gzip.open(path, "rb") as f:
            head, _, body = f.read().partition(b"\n")
        head = json.loads(head)
        body = body.rstrip(b"\n")
        if head.get("tool") != "planning.fanout.stages" or head.get("format") != FORMAT:
            raise StageError("%s: format %s of %s, this code reads format %s of planning.fanout.stages" % (
                path, head.get("format"), head.get("tool"), FORMAT))
        if len(body) != head["body"]["bytes"] or hashlib.sha256(body).hexdigest() != head["body"]["sha"]:
            raise StageError("%s: damaged (its content is not the one its header names)" % path)
        return head, json.loads(body) if parse else None
    except FileNotFoundError:
        raise StageError("no saved state %s: that stage has not been solved here since issue 310, or not to its end" % path) from None
    except StageError:
        raise
    except (OSError, EOFError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise StageError("%s: damaged or cut off (%s)" % (path, e)) from None
    except Exception as e:                                   # zlib.error
        raise StageError("%s: damaged (%s)" % (path, e)) from None


# ------------------------------------------------------------------------------------------------ read
def _link(r):
    """One earlier resumed run in a state's chain."""
    return {k: r[k] for k in ("from", "saved", "version", "differs", "accepted") if r.get(k)}


def check(folder, state, ref, frm, P, B, run, shas=None):
    """The state a run of `ref` from stage `frm` reads, held against the present data -> (header, [differences]);
    StageError when it cannot be used. B as data.load gave it."""
    path = path_of(folder, ref, READS[frm], state)
    head, doc = load(path)
    if head["ref"] != ref or head["stage"] != READS[frm]:
        raise StageError("%s holds %s of %s" % (path, head["stage"], head["ref"]))
    no, say = differences(head, describe(P, B, run), shas or code_shas())
    if no:
        raise StageError("--from %s: the state of %s after %s (saved %s) does not fit the data any more: %s%s. Solve it from "
                         "level 1" % (frm, ref, READS[frm], head["saved"], "; ".join(no[:12]), "; and %d more" % (len(no) - 12) if len(no) > 12 else ""))
    return head, say + shape(frm, ref, head, doc)


def start(main, folder, frm=None, state="", accept=(), run=None):
    """The worker: where the states go and what is read (model.main)."""
    RUN.clear()
    RUN.update(dir=folder, state=state, accept=list(accept), run=dict(run or {}), main=main, bad=[], read={}, commit=commit(),
               code=code_shas(), base=None, loop=None, doc=None, head=None)
    RUN["from"] = dict(frm or {})


def first(B):
    """The first stage this run solves for B."""
    return RUN["from"].get(B.ref, "level1") if RUN and RUN.get("doc") else "level1"


def loop(B):
    """The neck guard's variables as the state has them ({}: none, or a whole run)."""
    if first(B) == "level1":
        return {}
    r = Reader(RUN["doc"]["nodes"], {"B": B}.__getitem__)
    return {k: r.get(v) for k, v in RUN["doc"]["roots"]["loop"].items()}


def set_loop(**kw):
    if RUN:
        RUN["loop"] = kw


def enter(P, B, build, *names):
    """Put the state read back onto B, P, the candidates (build(): makes B.cap_cands) and the modules, once the start
    code has run -> the step's variables `names`."""
    head, doc = RUN["head"], RUN["doc"]
    frm = RUN["from"][B.ref]
    R, nodes = doc["roots"], doc["nodes"]
    lack = [n for n in names if n not in R["step"]]
    if lack:
        raise StageError("the state of %s after %s lacks what the code reads from it: %s" % (B.ref, head["stage"], ", ".join(lack)))
    new = sorted(k for k in set(vars(B)) - set(RUN["base"]["B"]) - {"cap_cands"} - set(head["attrs"]))
    open_ = [k for k in new if "B." + k not in RUN["accept"]]
    if open_:
        raise StageError("the state of %s after %s (saved by %s) knows no %s, which the code now sets at the start: whether an "
                         "earlier stage would have changed it is not known. --accept %s takes the start value (or give it its "
                         "start value in the stage that uses it)" % (B.ref, head["stage"], head.get("commit") or "no commit",
                                                                     ", ".join("B." + k for k in open_), ",".join("B." + k for k in new)))
    no, say = differences(head, RUN["data"], RUN["code"])
    if no:
        raise StageError("--from %s: %s: %s" % (frm, B.ref, "; ".join(no[:12])))
    say += shape(frm, B.ref, head, doc)
    mods = _modules()
    state = {"built": False}

    def root(name):
        if name == "C":
            cands()
            return B.cap_cands
        return {"B": B, "P": P}[name]

    def cands():
        """The candidates by the present code and data, held against the ones the state's indices mean."""
        if state["built"]:
            return
        state["built"] = True
        build()
        sig = RUN["base"]["C"]["sig"] if RUN["base"]["C"] else None
        if sig != head["cands"]:
            raise StageError("--from %s: the parts' candidates of %s are not the ones of the state (saved %s), whose parts are "
                             "indices into them: --from level2 places the parts again. Changed: %s" % (
                                 frm, B.ref, head["saved"], "; ".join(s for s in say if s.startswith(("caps.", "bga.cap", "code"))) or "nothing listed"))
    r = Reader(nodes, root)
    memo = {}
    later = []
    for k, v in R["B"].items():                              # first what the candidates may be built round
        if _uses(nodes, v, "C", memo):
            later.append((k, v))
        else:
            setattr(B, k, r.get(v))
    for k in R["B_gone"]:
        B.__dict__.pop(k, None)
    for k, v in R["P"].items():
        setattr(P, k, r.get(v))
    for n, d in R["balls"].items():
        for k, v in d.items():
            setattr(B.balls[n], k, r.get(v))
    C = R["C"]
    if C is not None and (C["attrs"] or C["cands"] or any(n[0] == "@" and n[1][0] == "C" for n in nodes)):
        cands()
        if B.cap_cands is None:
            raise StageError("--from %s: %s has no parts any more" % (frm, B.ref))
        L = B.cap_cands.cands
        L.extend([None] * (C["n"] - len(L)))
        for k, v in C["cands"].items():
            L[int(k)] = r.get(v)
        for k, v in C["attrs"].items():
            setattr(B.cap_cands, k, r.get(v))
    elif B.cap_parts:                                        # nothing of them in the state: as built now
        build()
    for k, v in later:
        setattr(B, k, r.get(v))
    lost = []
    for n, d in R["modules"].items():
        m = mods.get(n)
        if m is None and n == "model (import)":              # (a worker that is not __main__ has one copy)
            continue
        for k, v in d["g"].items():
            if m is None or k not in vars(m):
                lost.append("%s.%s" % (n, k))
                continue
            _put(m, k, r.get(v))
        for f, at in d["f"].items():
            if m is None or not isinstance(vars(m).get(f), types.FunctionType):
                lost.append("%s.%s()" % (n, f))
                continue
            for k, v in at.items():
                setattr(vars(m)[f], k, r.get(v))
    idle = [a for a in RUN["accept"] if a not in ["B." + k for k in new]]
    if idle:
        say.append("--accept %s: not needed, the state lacks no such name" % ", ".join(idle))
    if lost:
        say.append("the state's %s: the code has no such name any more, not used" % ", ".join(lost))
    out = [r.get(R["step"][n]) for n in names]
    RUN["read"][B.ref] = {"from": frm, "saved": head["saved"], "version": head.get("commit") or "no commit", "differs": say,
                          "chain": head["chain"], **({"accepted": ["B." + k for k in new]} if new else {}),
                          **({"state": RUN["state"]} if RUN["state"] else {})}
    RUN["hits"] = head["hits"]
    RUN["doc"] = None                                        # (a later round of the neck guard is solved whole)
    text = "%s: the stages before %s read (state after %s of %s, by %s)%s" % (
        B.ref, frm, head["stage"], head["saved"], head.get("commit") or "no commit", "" if not say else "; changed since: %d" % len(say))
    print("  " + text, file=sys.stderr, flush=True)
    progress.line(text)
    for s in say:
        progress.line("    changed: " + s)
    progress.STATE["level"] = {"level2": "2", "level3": "3"}.get(frm, "2+")
    return out


def _put(m, k, v):
    """A module's data: a list or dict in place (other modules hold the same object), else the name."""
    old = vars(m)[k]
    if type(old) is type(v) and isinstance(v, list):
        old[:] = v
    elif type(old) is type(v) and isinstance(v, (dict, set)):
        old.clear()
        old.update(v)
    else:
        setattr(m, k, v)


def lines(r):
    """The product's record of a resumed BGA in words (assign's output, the report): [text]."""
    out = ["from %s, the stages before it read from the state of %s (by %s%s)" % (
        r["from"], r["saved"], r["version"], ", itself of a resumed run" if r.get("chain") else "")]
    if r.get("accepted"):
        out.append("not in the state, taken at their start value (--accept): " + ", ".join(r["accepted"]))
    out += ["changed since: " + s for s in r["differs"]] or ["nothing changed since"]
    return out
