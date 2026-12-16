"""Regression benchmark for issue 250 (`[caps] repair`): the back-side parts' types left short after the placing model's
count, repaired in neighbourhoods round their own candidates (model._repair: insert, equal-count swaps), and with
"widen" longer candidate lists for them and their competitors (model._first_place, caps.widen with `wide`).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_missing.check

   data     repair = "more" refused, repair without solve = "count" refused, "widen" without part_gap refused; absent:
            not among the product's [caps] values (data.caps_values)
   array    a synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 the parts' side): fanout_nodes'
            6 x 6 checkerboard of VA and GND with 20 0201 ([caps] solve = "count", cap_time 5), and the same with
            part_gap 0.28 (the two steps): absent, "swap" and (part_gap) "widen": exit 0 / 1 as absent, no fewer parts
            than absent, the capacitors' record "repair" (its mode; with widen the first count's and the settled
            model's) only with the key
   units.py (the solver's Python, through core.heavy; hand-built placing models):
   insert   B's only candidate clashes with A's: A moved to its other candidate, B in
   swap     B in only if A gives way and A then moves where D stands, D farther than the neighbourhood: "insert" alone
            stays short; "swap" puts B in for A (the same count), then A in (D moved), all three, nothing solved twice
   order    two types short (one goes straight in, one needs the swap): both in
   rows     the temporary rows go, the lazy rows added after them stay
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

CHECKER = "\n".join(" ".join(["ABCDEFGH"[r]] + [("VA" if (r + c) % 2 else "GND") if 0 < r < 7 and 0 < c < 7 else "S%d" % (r * 10 + c)
                                                for c in range(8)]) for r in range(8))
PARTS = {"C%d" % i: ("0201", "VA", "GND") for i in range(1, 21)}


def fan(caps_=""):
    return ('[solve]\ntime = 60\ncap_time = 5\n[caps]\nsolve = "count"\n%s[bga.U1]\n\n[[bga.U1.cap]]\nrefs = ["C*"]\n') % caps_


def refused(root, bad):
    n = 0
    for name, cp in (("more", 'repair = "more"\n'), ("one", 'repair = "swap"\n'), ("widen", 'repair = "widen"\n')):
        text = fan(cp)
        if name == "one":
            text = text.replace('solve = "count"\n', "")
        try:
            data.load(syn.folder(root, "e_" + name, CHECKER, text, PARTS))
            bad.append("data: %s accepted" % name)
        except data.FanError:
            n += 1
    P = data.load(syn.folder(root, "e_absent", CHECKER, fan(), PARTS))
    if "repair" in data.caps_values(P):
        bad.append("data: repair among the product's [caps] values without the key")
    return n


def array(root, bad):
    got = {}
    gap = 'part_gap = 0.28\nangles = [0, 90]\nper_via = { rail = 1, ground = 3 }\n'
    for name, cp in (("absent", ""), ("swap", 'repair = "swap"\n'), ("gap", gap), ("gap swap", gap + 'repair = "swap"\n'),
                     ("gap widen", gap + 'repair = "widen"\n')):
        d = syn.folder(root, name.replace(" ", "_"), CHECKER, fan(cp), PARTS)
        code, prod, problems = assign.run(d, quiet=True)
        K = prod["bga"]["U1"].get("capacitors") or {}
        got[name] = {"code": code, "problems": problems[:3], "placed": K.get("totals", {}).get("placed"), "repair": K.get("repair")}
    for name, base in (("swap", "absent"), ("gap swap", "gap"), ("gap widen", "gap")):
        g, b = got[name], got[base]
        if g["code"] != b["code"] or g["problems"] or (g["placed"] or 0) < (b["placed"] or 0):
            bad.append("array %s: exit %d (%s %d), placed %s (%s %s) %s" % (name, g["code"], base, b["code"], g["placed"], base, b["placed"], g["problems"]))
        r = g["repair"] or {}
        want = ("count", "settled") if name.endswith("widen") else ("mode",)
        if not all(k in r for k in want):
            bad.append("array %s: the record's repair %s (want %s)" % (name, sorted(r), want))
    for name in ("absent", "gap"):
        if got[name]["repair"] is not None:
            bad.append("array %s: a repair record without the key" % name)
    return {k: v["placed"] for k, v in got.items()}


def units(bad):
    """units.py in the solver's Python through core.heavy."""
    import subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = None
    for _ in range(40):
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_missing.units"], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(30)
    said = heavy.decode(r.stdout or b"")
    try:
        y = json.loads(said.strip().splitlines()[-1])
    except Exception:
        bad.append("units: no result (exit %s) %s" % (r.returncode, said[-400:]))
        return None
    bad += y["bad"]
    return y


def main():
    root = tempfile.mkdtemp(prefix="fanmissing_")
    bad = []
    try:
        n = refused(root, bad)
        placed = array(root, bad)
        y = units(bad)
        if bad:
            print("FAIL fanout_missing: " + "; ".join(bad))
            return 1
        print("OK fanout_missing: data %d refused, absent not in the product; array placed %s; insert %s; swap: insert alone %s, "
              "swap %s (%d solves); order %s; rows kept" % (
                  n, ", ".join("%s %s" % kv for kv in sorted(placed.items())), "+".join(y["insert"]["placed"]),
                  "+".join(y["swap"]["insert"]["placed"]), "+".join(y["swap"]["swap"]["placed"]), y["swap"]["swap"]["solves"],
                  "+".join(y["order"]["placed"])))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
