"""What a rule condition of a .kicad_dru says, read from its structure, not from its text (issue 132).

    from Tools.KiCadDesignTools.rules import condition
    condition.objects("A.Layer == 'B.Cu'")                 -> {"A"}        (quoted strings are not object references)
    condition.area_scope("... && !A.intersectsArea('X')")  -> AreaScope(kind="out", ...)
    condition.requires("A.Type == 'Via' && ...", "A.Type", "Via") -> True
    condition.required_props("A.NetClass == 'DDR' && ...")  -> {"a.netclass"}
    condition.area_names("A.Type == 'Via' && (A.enclosedByArea('X') || A.enclosedByArea('Y'))") -> ["X", "Y"]
    condition.parse(cond)                                  -> the expression tree (ConditionError when it cannot)

area_scope(cond).kind:
  "none"     the condition names no rule area
  "in"       it holds only for an object inside a rule area it names: some area term must be true whatever the rest
             says (`A.intersectsArea('X') && !A.enclosedByArea('X')` is "in": it needs X touched). `touch`: an
             intersectsArea / insideArea term must be true; `enclosed`: an enclosedByArea term must be true
  "out"      it holds only for an object outside every area it names: each area term must be false
             (`!A.intersectsArea('X') && !A.intersectsArea('Y')`, `!(A.intersectsArea('X') || ...)`)
  "unclear"  neither, or not decidable from the structure (`A.intersectsArea('X') || A.NetClass == 'PWR'`, an area
             term inside a comparison, an unknown *Area function, && and || at one level without parentheses, a
             condition this parser does not read); `why` says which. The caller says so; it never picks a side.

The parser reads KiCad's condition language as far as the rule files of this workspace use it: strings in single
quotes, numbers with units, names A.Prop / B.Prop, calls A.func('arg', ...), ! - unary, * / + -, comparisons, && and ||,
parentheses. KiCad's own precedence of && against || is not assumed (not measured): a level that mixes them without
parentheses is kept as one opaque node, and anything decided below it is "unclear". `!` binds to the next term (a
call, a name or a parenthesis), as in C.
"""
import re
from collections import namedtuple

AREA_TOUCH = {"intersectsarea", "insidearea"}          # insideArea: deprecated, the same results (docs/wiki/kicad-rules-drc.md)
AREA_ENCLOSED = {"enclosedbyarea"}
AREA_KNOWN = AREA_TOUCH | AREA_ENCLOSED

_TOKEN = re.compile(r"\s*(?:(?P<str>'[^']*')|(?P<num>(?:\d+\.?\d*|\.\d+)(?:[A-Za-z]+)?)|(?P<id>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)"
                    r"|(?P<op>\|\||&&|==|!=|<=|>=|[<>!(),+\-*/]))")
_STRING = re.compile(r"'[^']*'")

AreaScope = namedtuple("AreaScope", "kind touch enclosed why")


class ConditionError(ValueError):
    pass


def strip_strings(cond):
    """The condition with every quoted string emptied ('B.Cu' -> '')."""
    return _STRING.sub("''", cond)


def objects(cond):
    """The objects the condition refers to ({"A"}, {"A", "B"}, ...): names A.x / B.x outside quoted strings."""
    return set(re.findall(r"(?<![\w.])([AB])\.", strip_strings(cond)))


# ------------------------------------------------------------------------------------------------------ parsing
def tokens(cond):
    out, i = [], 0
    while i < len(cond):
        m = _TOKEN.match(cond, i)
        if not m or m.end() == i:
            if cond[i:].strip() == "":
                break
            raise ConditionError("cannot read %r at %r" % (cond, cond[i:i + 20]))
        i = m.end()
        kind = m.lastgroup
        out.append((kind, m.group(kind)))
    return out


def parse(cond):
    """The expression tree of a condition: tuples
    ("and", [x...]), ("or", [x...]), ("mixed", [x...], [ops]) (&& and || at one level), ("not", x), ("neg", x),
    ("cmp", op, a, b), ("arith", op, a, b), ("call", obj, func, [args]), ("ref", obj, prop), ("str", s), ("num", text).
    ConditionError when it cannot."""
    toks = tokens(cond)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def take(want=None):
        t = peek()
        if t[0] is None or (want is not None and t[1] != want):
            raise ConditionError("%r: expected %s at token %d" % (cond, want or "more", pos[0]))
        pos[0] += 1
        return t

    def logic():
        items, ops = [cmp()], []
        while peek()[1] in ("&&", "||"):
            ops.append(take()[1])
            items.append(cmp())
        if not ops:
            return items[0]
        if len(set(ops)) > 1:
            return ("mixed", items, ops)
        return ("and" if ops[0] == "&&" else "or", items)

    def cmp():
        a = arith(0)
        if peek()[1] in ("==", "!=", "<", ">", "<=", ">="):
            op = take()[1]
            return ("cmp", op, a, arith(0))
        return a

    def arith(level):
        ops = (("+", "-"), ("*", "/"))[level]
        a = unary() if level else arith(1)
        while peek()[1] in ops:
            op = take()[1]
            a = ("arith", op, a, unary() if level else arith(1))
        return a

    def unary():
        if peek()[1] == "!":
            take()
            return ("not", unary())
        if peek()[1] == "-":
            take()
            return ("neg", unary())
        return atom()

    def atom():
        kind, v = take()
        if v == "(" and kind == "op":
            x = logic()
            take(")")
            return x
        if kind == "str":
            return ("str", v[1:-1])
        if kind == "num":
            return ("num", v)
        if kind == "id":
            obj, _, rest = v.partition(".")
            if peek()[1] == "(":
                take("(")
                args = []
                if peek()[1] != ")":
                    args.append(logic())
                    while peek()[1] == ",":
                        take(",")
                        args.append(logic())
                take(")")
                return ("call", obj if rest else "", rest or obj, args)
            return ("ref", obj if rest else "", rest or obj)
        raise ConditionError("%r: unexpected %r" % (cond, v))

    tree = logic()
    if pos[0] != len(toks):
        raise ConditionError("%r: unread text from token %d (%r)" % (cond, pos[0], toks[pos[0]][1]))
    return tree


# ------------------------------------------------------------------------------------------------------ meaning
def _is_area(node):
    return node[0] == "call" and node[2].lower().endswith("area")


def _key(node):
    return (node[1], node[2].lower(), tuple(repr(a) for a in node[3]))


def _area_calls(node, opaque=False, out=None):
    """[(call node, opaque)]: every area call, opaque when it sits where its truth does not decide the condition's
    (inside a comparison, arithmetic, a call's arguments or an && / || level without parentheses)."""
    out = [] if out is None else out
    t = node[0]
    if t == "call":
        if _is_area(node):
            out.append((node, opaque))
        for a in node[3]:
            _area_calls(a, True, out)
    elif t in ("and", "or"):
        for x in node[1]:
            _area_calls(x, opaque, out)
    elif t == "mixed":
        for x in node[1]:
            _area_calls(x, True, out)
    elif t == "not":
        _area_calls(node[1], opaque, out)
    elif t == "neg":
        _area_calls(node[1], True, out)
    elif t in ("cmp", "arith"):
        _area_calls(node[2], True, out)
        _area_calls(node[3], True, out)
    return out


def _implies_true(node, neg, funcs):
    """True when the condition (node true, or false if neg) can only hold with an area call of `funcs` true."""
    t = node[0]
    if t == "call":
        return not neg and _is_area(node) and node[2].lower() in funcs
    if t == "not":
        return _implies_true(node[1], not neg, funcs)
    if t in ("and", "or"):
        any_ = (t == "and") != neg                    # and: one child is enough; or: every child (De Morgan when neg)
        res = [_implies_true(x, neg, funcs) for x in node[1]]
        return any(res) if any_ else all(res)
    return False


def _forced_false(node, neg):
    """The area calls (keys) that must be false for the condition to hold."""
    t = node[0]
    if t == "call":
        return {_key(node)} if neg and _is_area(node) else set()
    if t == "not":
        return _forced_false(node[1], not neg)
    if t in ("and", "or"):
        sets = [_forced_false(x, neg) for x in node[1]]
        return set.union(*sets) if (t == "and") != neg else set.intersection(*sets)
    return set()


def area_scope(cond):
    """AreaScope(kind "none" | "in" | "out" | "unclear", touch, enclosed, why) of a rule condition (module text)."""
    if not cond or not cond.strip():
        return AreaScope("none", False, False, "")
    try:
        tree = parse(cond)
    except ConditionError as e:
        if re.search(r"Area\s*\(", strip_strings(cond), re.I):
            return AreaScope("unclear", False, False, "not parsed (%s)" % e)
        return AreaScope("none", False, False, "")
    calls = _area_calls(tree)
    if not calls:
        return AreaScope("none", False, False, "")
    unknown = sorted({c[2] for c, _ in calls if c[2].lower() not in AREA_KNOWN})
    if unknown:
        return AreaScope("unclear", False, False, "unknown area function %s" % ", ".join(unknown))
    if any(op for _, op in calls):
        return AreaScope("unclear", False, False, "an area term inside a comparison, an argument or a level that mixes && "
                                                  "and || without parentheses")
    if _implies_true(tree, False, AREA_KNOWN):
        return AreaScope("in", _implies_true(tree, False, AREA_TOUCH), _implies_true(tree, False, AREA_ENCLOSED), "")
    if _forced_false(tree, False) >= {_key(c) for c, _ in calls}:
        return AreaScope("out", False, False, "")
    return AreaScope("unclear", False, False, "it requires neither being in a rule area it names nor being outside "
                                              "every one of them")


def _forced_eq(node, neg):
    """{(object.prop lower case, value lower case)} equalities that must hold for the condition to hold."""
    t = node[0]
    if t == "cmp" and ((node[1] == "==" and not neg) or (node[1] == "!=" and neg)):
        a, b = node[2], node[3]
        if a[0] == "str":
            a, b = b, a
        if a[0] == "ref" and b[0] == "str":
            return {(("%s.%s" % (a[1], a[2])).lower(), b[1].lower())}
        return set()
    if t == "not":
        return _forced_eq(node[1], not neg)
    if t in ("and", "or"):
        sets = [_forced_eq(x, neg) for x in node[1]]
        return set.union(*sets) if (t == "and") != neg else set.intersection(*sets)
    return set()


def requires(cond, prop, value):
    """True when the condition holds only with `prop == 'value'` (e.g. "A.Type", "Via"; names and values compared
    without regard to case); False also when the condition cannot be parsed."""
    try:
        tree = parse(cond or "")
    except ConditionError:
        return False
    return (prop.lower(), value.lower()) in _forced_eq(tree, False) if cond and cond.strip() else False


def required_props(cond):
    """The properties (object.prop, lower case) that the condition holds only with one given value of
    (`A.NetClass == 'DDR' && ...` -> {"a.netclass"}); set() also when it cannot be parsed."""
    try:
        tree = parse(cond or "")
    except ConditionError:
        return set()
    return {p for p, _ in _forced_eq(tree, False)} if cond and cond.strip() else set()


def evaluate(cond, props, areas, classes=()):
    """Issue 279: the truth of a condition for one object, three-valued: True, False or None (cannot tell from what is
    known). props: {"a.type": "track", "a.netclass": "XTAL", "a.netname": "HSE_IN", ...} (object.prop, lower case;
    values compared without regard to case, a string on the right of == / != may hold the wildcards * and ?, as
    profile.py reads KiCad's net names); areas: {area name: (enclosed, touches)} for the object (an area not named:
    neither); classes: the net classes of A.hasNetclass('X'). A property not in props, B.*, numbers, comparisons
    other than == / != and a level that mixes && and || without parentheses are not known (None). An empty condition
    holds; one that does not parse is None."""
    import fnmatch
    if not cond or not cond.strip():
        return True
    try:
        tree = parse(cond)
    except ConditionError:
        return None
    low = {k.lower(): (v.lower() if isinstance(v, str) else v) for k, v in props.items()}
    cls = {c.lower() for c in classes}
    ar = {n.lower(): v for n, v in areas.items()}

    def ev(node):
        t = node[0]
        if t in ("and", "or"):
            vals = [ev(x) for x in node[1]]
            stop = t == "or"                                  # or: one True decides; and: one False
            if any(v is stop for v in vals):
                return stop
            return None if any(v is None for v in vals) else (not stop)
        if t == "not":
            v = ev(node[1])
            return None if v is None else not v
        if t == "cmp" and node[1] in ("==", "!="):
            a, b = node[2], node[3]
            if a[0] == "str":
                a, b = b, a
            if a[0] != "ref" or b[0] != "str":
                return None
            key = ("%s.%s" % (a[1], a[2])).lower()
            if key not in low or low[key] is None:
                return None
            eq = fnmatch.fnmatchcase(low[key], b[1].lower())
            return eq if node[1] == "==" else not eq
        if t == "call" and node[1].upper() == "A" and node[3] and node[3][0][0] == "str":
            f, arg = node[2].lower(), node[3][0][1].lower()
            if f in AREA_ENCLOSED:
                return bool(ar.get(arg, (False, False))[0])
            if f in AREA_TOUCH:
                return bool(ar.get(arg, (False, False))[1])
            if f == "hasnetclass":
                return arg in cls
        return None
    return ev(tree)


def area_names(cond):
    """The rule areas the condition names: the first argument of each area call (`A.enclosedByArea('X')` -> "X"),
    quoted strings only, in order, each once (issue 130: the reader groups in-area values by these names). [] when
    the condition names none or cannot be parsed."""
    try:
        tree = parse(cond or "")
    except ConditionError:
        return []
    out = []
    for call, _ in _area_calls(tree):
        if call[3] and call[3][0][0] == "str" and call[3][0][1] not in out:
            out.append(call[3][0][1])
    return out
