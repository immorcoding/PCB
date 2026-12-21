"""Regression benchmark for issue 291: the assignment step solves only the BGAs named (`assign --bga`), every other
BGA's entry taken from the existing product unchanged.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_keep.check

The board: tests/fanout's 8 x 8 array U1 and the far end U2 north of it (its `peer` case: U1's line group "byte" reads
its wanted order from U2's stubs), both solved in seconds. The solves run in the system Python (scipy) through
core.heavy, one at a time; everything in a temp folder. "Equal to a whole run" is judged on the BGA's text in
fan_assign.json with the wall-clock fields "seconds" / "solve_seconds" left out (two whole runs differ in those alone,
tests/fanout); "byte-identical" is the BGA's text as it is.

  print    a whole run: each BGA's entry records a fingerprint (sha256, 64 hex digits); assign.changed says "same" for both.
  U1       U1's data changed ([[pin]] C3 to L4, H1's via SE): --bga U1. U2's text byte-identical to before; U1's equal to
           what a whole run on the changed data gives (and U2's too).
  U2       U2's data changed ([bga.U2] sides S, W): assign.changed says U1 same, U2 changed; --bga U1 refused (U2's
           data differ, named); --bga U2: U1's text byte-identical to before, U2's equal to a whole run's, U2's stubs
           moved (its first data ball leaves by W).
  peer     U2's ball map changed (D2 and D3 trade balls in U2's row): --bga U2. U1's entry equal to before but for its
           group "byte"'s order record (`wanted`, `inversions`, `swaps`, `inversions_after`: product._orders reads U2's
           stubs), which is derived again and equals a whole run's; the line saying so printed.
  refuse   exit 2 (FanError) with the reason: no product; a name with no [bga] table; a product without U2's entry;
           a product solved with another share mode.
  old      a kept entry without a fingerprint (a product from before issue 291): kept, the line "its data not checked"
           printed, its text byte-identical.

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import contextlib, io, json, os, re, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout import check as base


def block(d, ref):
    """BGA `ref`'s text in d/fan_assign.json (product.dumps: one block per BGA)."""
    t = open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read()
    m = re.search(r'^  "%s": \{\n.*?^  \}' % re.escape(ref), t, re.M | re.S)
    return m.group(0) if m else None


def timeless(t):
    return re.sub(r'"(seconds|solve_seconds)": [0-9.]+', "", t or "")


def run(d, **kw):
    """assign.run, its printed lines kept -> (code, product, problems, text) or (FanError text, None, None, text)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code, prod, problems = assign.run(d, **kw)
        except data.FanError as e:
            return str(e), None, None, buf.getvalue()
    return code, prod, problems, buf.getvalue()


def whole(root, d, name):
    """A whole run on a copy of d's data -> the copy's folder."""
    w = os.path.join(root, name)
    shutil.copytree(d, w)
    for f in ("fan_assign.json", "fan_assign.txt", "fan_assign.log", "fan_assign.progress.log"):
        if os.path.exists(os.path.join(w, f)):
            os.remove(os.path.join(w, f))
    code, _, problems, _ = run(w, quiet=True)
    assert code == 0 and not problems, (name, code, problems)
    return w


def edit(path, old, new):
    s = open(path, encoding="utf-8").read()
    assert s.count(old) == 1, (path, old)
    open(path, "w", encoding="utf-8").write(s.replace(old, new))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    root = tempfile.mkdtemp(prefix="fankeep_")
    bad, say = [], {}
    want = lambda ok, msg: ok or bad.append(msg)
    try:
        # print: a whole run of both
        d = base.folder(root, "base", far=True)
        code, A, problems, _ = run(d, quiet=True)
        want(code == 0 and not problems, "print: whole run exit %s, %s" % (code, problems))
        fp = {r: A["bga"][r].get("fingerprint") for r in ("U1", "U2")}
        want(all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in fp.values()) and fp["U1"] != fp["U2"],
             "print: fingerprints %s" % fp)
        want(assign.changed(d) == {"U1": "same", "U2": "same"}, "print: changed %s" % assign.changed(d))
        before = {r: block(d, r) for r in ("U1", "U2")}

        # U1: U1's data changed, U1 alone solved, U2 kept
        d1 = os.path.join(root, "u1")
        shutil.copytree(d, d1)
        open(os.path.join(d1, "fan.toml"), "a", encoding="utf-8").write(base.PINS)
        want(assign.changed(d1) == {"U1": "changed", "U2": "same"}, "U1: changed %s" % assign.changed(d1))
        code, P1, problems, said = run(d1, bga="U1")
        w1 = whole(root, d1, "u1_whole")
        want(code == 0 and not problems and "keeping U2 from the existing product" in said, "U1: exit %s, %s\n%s" % (code, problems, said[-800:]))
        want(block(d1, "U2") == before["U2"], "U1: U2's text is not byte-identical to before")
        want(timeless(block(d1, "U1")) == timeless(block(w1, "U1")) and timeless(block(d1, "U2")) == timeless(block(w1, "U2")),
             "U1: not equal to a whole run (U1 %s, U2 %s)" % (timeless(block(d1, "U1")) == timeless(block(w1, "U1")),
                                                            timeless(block(d1, "U2")) == timeless(block(w1, "U2"))))
        want(timeless(block(d1, "U1")) != timeless(before["U1"]), "U1: the changed data gave the same U1 (the case proves nothing)")
        say["U1"] = "C3 %s" % P1["bga"]["U1"]["balls"]["C3"]["layer"] if P1 else "-"

        # U2: U2's data changed, U2 alone solved, U1 kept
        d2 = os.path.join(root, "u2")
        shutil.copytree(d, d2)
        edit(os.path.join(d2, "fan.toml"), '[bga.U2]\nsides = ["S"]\n', '[bga.U2]\nsides = ["S", "W"]\n')
        want(assign.changed(d2) == {"U1": "same", "U2": "changed"}, "U2: changed %s" % assign.changed(d2))
        code, _, _, said = run(d2, bga="U1", quiet=True)
        want(isinstance(code, str) and "the data of U2 differ" in code and "--bga U1,U2" in code, "U2: --bga U1 not refused: %s" % code)
        want(block(d2, "U1") == before["U1"] and block(d2, "U2") == before["U2"], "U2: the refusal changed the product")
        code, P2, problems, said = run(d2, bga="U2")
        w2 = whole(root, d2, "u2_whole")
        want(code == 0 and not problems, "U2: exit %s, %s\n%s" % (code, problems, said[-800:]))
        want(block(d2, "U1") == before["U1"], "U2: U1's text is not byte-identical to before")
        want(timeless(block(d2, "U2")) == timeless(block(w2, "U2")) and timeless(block(d2, "U1")) == timeless(block(w2, "U1")),
             "U2: not equal to a whole run")
        side = P2["bga"]["U2"]["balls"]["B1"]["exit"]["side"] if P2 else None
        want(side == "W" and timeless(block(d2, "U2")) != timeless(before["U2"]), "U2: U2's B1 leaves by %s (W expected)" % side)
        want(assign.changed(d2) == {"U1": "same", "U2": "same"}, "U2: after it, changed %s" % assign.changed(d2))
        say["U2"] = "B1 by %s" % side

        # peer: U2's ball map changed: U1's group order record derived again, the rest of U1 as it was
        d3 = os.path.join(root, "peer")
        shutil.copytree(d, d3)
        geo = json.load(open(os.path.join(d3, "geo.json"), encoding="utf-8"))
        nets = {p["num"]: p for p in geo["pads"] if p["ref"] == "U2"}
        nets["B3"]["net"], nets["B4"]["net"] = nets["B4"]["net"], nets["B3"]["net"]      # D2 <-> D3
        json.dump(geo, open(os.path.join(d3, "geo.json"), "w", encoding="utf-8"))
        want(assign.changed(d3) == {"U1": "same", "U2": "changed"}, "peer: changed %s" % assign.changed(d3))
        code, P3, problems, said = run(d3, bga="U2")
        w3 = whole(root, d3, "peer_whole")
        want(code == 0 and not problems and "group byte: its order record derived again" in said,
             "peer: exit %s, %s\n%s" % (code, problems, said[-800:]))
        old1, new1 = json.loads(before["U1"].split(":", 1)[1].rstrip(",")), json.loads(block(d3, "U1").split(":", 1)[1])
        g0, g1 = old1["groups"].pop("byte"), new1["groups"].pop("byte")
        want(old1 == new1, "peer: U1 differs from before beyond its byte group's order record")
        want(g0["stubs"] == g1["stubs"] and g0["order"] == g1["order"] and g0["wanted"] != g1["wanted"],
             "peer: byte group: stubs same %s, order same %s, wanted %s -> %s" % (
                 g0["stubs"] == g1["stubs"], g0["order"] == g1["order"], g0["wanted"], g1["wanted"]))
        want(timeless(block(d3, "U1")) == timeless(block(w3, "U1")) and timeless(block(d3, "U2")) == timeless(block(w3, "U2")),
             "peer: not equal to a whole run")
        say["peer"] = "inversions %s -> %s" % (g0["inversions"], g1["inversions"])

        # refuse
        d4 = os.path.join(root, "refuse")
        shutil.copytree(d, d4)
        for what, kw, prep, bit in (
                ("no product", {"bga": "U2"}, lambda: os.remove(os.path.join(d4, "fan_assign.json")), "no existing product"),
                ("no such BGA", {"bga": "U9"}, None, "no [bga.<ref>] table for U9"),
                ("no entry", {"bga": "U1"}, lambda: drop(d4, "U2"), "has no entry for U2"),
                ("share mode", {"bga": "U2", "share": "never"}, None, "share mode")):
            shutil.copy(os.path.join(d, "fan_assign.json"), os.path.join(d4, "fan_assign.json"))
            if prep:
                prep()
            code, _, _, _ = run(d4, quiet=True, **kw)
            want(isinstance(code, str) and bit in code, "refuse %s: %s" % (what, code))

        # old: a kept entry without a fingerprint
        d5 = os.path.join(root, "old")
        shutil.copytree(d2, d5)
        prod = json.load(open(os.path.join(d5, "fan_assign.json"), encoding="utf-8"))
        del prod["bga"]["U1"]["fingerprint"]
        from Tools.KiCadDesignTools.planning.fanout import product
        open(os.path.join(d5, "fan_assign.json"), "w", encoding="utf-8", newline="\n").write(product.dumps(prod))
        kept = block(d5, "U1")
        code, _, problems, said = run(d5, bga="U2")
        want(code == 0 and not problems and "U1: kept from the existing product, its data not checked" in said
             and block(d5, "U1") == kept, "old: exit %s, %s\n%s" % (code, problems, said[-800:]))
        want(assign.changed(d5) == {"U1": "not recorded", "U2": "same"}, "old: changed %s" % assign.changed(d5))
    except Exception as e:
        import traceback
        bad.append("crashed: %r\n%s" % (e, traceback.format_exc()))
    if bad:
        print("FAIL fanout_keep (%d): %s" % (len(bad), "\n".join(bad)))
        print("kept %s" % root)
        return 1
    shutil.rmtree(root, ignore_errors=True)
    print("OK fanout_keep: kept BGA byte-identical, re-solved one equal to a whole run (U1: %s; U2: %s); peer order "
          "record derived again (%s); 5 refusals; a product without fingerprints kept with a note" % (
              say.get("U1"), say.get("U2"), say.get("peer")))
    return 0


def drop(d, ref):
    from Tools.KiCadDesignTools.planning.fanout import product
    p = os.path.join(d, "fan_assign.json")
    prod = json.load(open(p, encoding="utf-8"))
    del prod["bga"][ref]
    open(p, "w", encoding="utf-8", newline="\n").write(product.dumps(prod))


if __name__ == "__main__":
    sys.exit(main())
