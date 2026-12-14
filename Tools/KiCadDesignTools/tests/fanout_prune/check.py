"""Regression benchmark for the pruning of the low-priority level's cost solve (issue 244, [solve] least_dominated,
least_free, least_free_balls, least_full).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_prune.check

The array and the data of tests/fanout_least (13 x 13, pitch 0.65, L1 the pads and L4, ground on every fourth diagonal,
every other ball a low-priority signal, [cost] layer = { L4 = 1 }, ring = [10, 10]), least_at_limit = "use":
   defaults  least_dominated = false, least_free = "squares", least_full = "always" written: fan_assign.json byte for
             byte the product without them (the times aside)
   unit      tests/fanout_prune/unit.py (model.dominated on a small program, the solver python): the same optimum with
             and without, two options dropped, the dearer option without a lane indicator the cheaper one takes kept
   dominated the plain worker with and without least_dominated: every cost solve proven in both, the same objective, the
             same counts; the record's size (built / solved). On this array, as on the RK3568 board (K338), no option of
             the flow model is dominated (each is tied by an equality to its own site's via and its layer's track
             sources), so the size is the same: the unit case above is where options are dropped
   squares / cost  the worker of tests/fanout_least reporting every whole cost solve without a solution ("none"): the
             count solution improved in squares (issue 241) and in free sets by cost (model._least_free); the free
             sets end no worse than the squares, the counts as without
   both      least_free = "both": the squares, then free sets on what they left: no worse than the squares alone
   squares3  least_squares = 3: nine squares, the counts as without
   once      cost with least_full = "once", the low-priority level run twice (tests/fanout_prune/case.py): the first call's whole solve runs (none found), every later call skips it
             ("full solve skipped, free sets from the count solution used")
   data      least_free = "rings", least_full = "never", least_free_balls = 0, least_free_balls with "squares",
             least_free = "cost" without least_at_limit = "use", least_dominated = 1, least_squares = 1, least_squares with "cost",
             least_squares without "use": refused
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import json, os, re, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_least.check import ROWS, fan

CASE = "Tools.KiCadDesignTools.tests.fanout_least.case"
TWICE = "Tools.KiCadDesignTools.tests.fanout_prune.case"     # the same, the low-priority level run twice
USE = 'least_at_limit = "use"\n'


def main():
    root = tempfile.mkdtemp(prefix="fanprune_")
    worker = assign.WORKER
    bad, got, U, texts = [], {}, {}, {}
    try:
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_prune.unit"], cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        said = heavy.decode(r.stdout or b"")
        try:
            un = json.loads(said.strip().splitlines()[-1])
        except Exception:
            un = None
        if r.returncode != 0 or not un or un["without"]["objective"] != 3.2 or un["with"]["objective"] != 3.2 \
                or un["dropped"] != ["a2", "b2"] or un["with"]["vars"] >= un["without"]["vars"]:
            bad.append("unit: exit %s %s" % (r.returncode, said[-600:]))
        else:
            got["unit"] = "optimum 3.2 both, %d -> %d variables, dropped %s" % (un["without"]["vars"], un["with"]["vars"], un["dropped"])
        for name, solve, w, mode in (
                ("use", USE, worker, None),
                ("defaults", USE + 'least_dominated = false\nleast_free = "squares"\nleast_full = "always"\n', worker, None),
                ("dominated", USE + "least_dominated = true\n", worker, None),
                ("squares", USE, CASE, "none"),
                ("cost", USE + 'least_free = "cost"\n', CASE, "none"),
                ("both", USE + 'least_free = "both"\n', CASE, "none"),
                ("squares3", USE + "least_squares = 3\n", CASE, "none"),
                ("once", USE + 'least_free = "cost"\nleast_full = "once"\n', TWICE, "none")):
            assign.WORKER = w
            if mode:
                os.environ["FANOUT_LEAST_CASE"] = mode
            else:
                os.environ.pop("FANOUT_LEAST_CASE", None)
            d = syn.folder(root, name, ROWS, fan(solve), {})
            code, prod, problems = assign.run(d, quiet=True)
            if code != 0 or problems:
                bad.append("%s: assign exit %d %s" % (name, code, problems[:3]))
            U[name] = prod["bga"]["U1"]
            texts[name] = re.sub(r'"(seconds|ties_seconds)": [0-9.]+', "", open(os.path.join(d, "fan_assign.json"), encoding="utf-8").read())
        if texts["defaults"] != texts["use"]:
            bad.append("defaults: fan_assign.json differs from the product without the keys")
        counts = lambda u: (u["totals"]["out"], u["totals"].get("low_out"))
        log = lambda name: U[name]["solve"]["low"].get("least_log") or []
        lu, ld = log("use"), log("dominated")
        if not lu or len(lu) != len(ld) or any(not str(g.get("status", "")).startswith("optimal") for g in lu + ld) \
                or [(g.get("objective") or {}).get("solver") for g in lu] != [(g.get("objective") or {}).get("solver") for g in ld] \
                or counts(U["use"]) != counts(U["dominated"]):
            bad.append("dominated: least_log %s, without %s; counts %s / %s" % (ld, lu, counts(U["dominated"]), counts(U["use"])))
        sz = [g.get("size") or {} for g in ld]
        if not sz or any(not s.get("vars_solved") or s["vars_solved"] > s["vars"] for s in sz):
            bad.append("dominated: sizes %s (want the size built and solved recorded)" % sz)
        got["dominated"] = "objective %s both, variables %s" % ([(g.get("objective") or {}).get("solver") for g in ld],
                                                               ["%d -> %d" % (s.get("vars", 0), s.get("vars_solved", 0)) for s in sz])
        ls, lc = log("squares"), log("cost")
        ks = (ls[0].get("objective") or {}).get("kept") if ls else None
        kc = (lc[0].get("objective") or {}).get("kept") if lc else None
        if not ls or not lc or ls[0].get("status") != "time limit, windows from the count solution used" \
                or lc[0].get("status") != "time limit, free sets from the count solution used" or kc is None or ks is None \
                or kc > ks + 1e-6 or (lc[0].get("objective") or {}).get("gain", 0) <= 0 \
                or counts(U["cost"]) != counts(U["squares"]) or counts(U["cost"]) != counts(U["use"]):
            bad.append("squares / cost: %s / %s, counts %s / %s / %s" % (ls[:1], lc[:1], counts(U["squares"]), counts(U["cost"]),
                                                                          counts(U["use"])))
        got["cost"] = "count %s -> squares %s, free sets %s (%d rounds)" % (
            (ls[0].get("objective") or {}).get("count") if ls else None, ks, kc, len(lc[0].get("free") or []) if lc else 0)
        lb_, l3 = log("both"), log("squares3")
        kb = (lb_[0].get("objective") or {}).get("kept") if lb_ else None
        if not lb_ or lb_[0].get("status") != "time limit, squares and free sets from the count solution used" or kb is None \
                or ks is None or kb > ks + 1e-6 or len(lb_[0].get("windows") or []) != 4 or counts(U["both"]) != counts(U["use"]):
            bad.append("both: %s (squares %s)" % (lb_[:1], ks))
        if not l3 or l3[0].get("status") != "time limit, windows from the count solution used" \
                or len(l3[0].get("windows") or []) != 9 or counts(U["squares3"]) != counts(U["use"]):
            bad.append("squares3: %s" % l3[:1])
        got["both"] = "both %s, 3 x 3 squares %s" % (kb, (l3[0].get("objective") or {}).get("kept") if l3 else None)
        lo_ = log("once")
        if len(lo_) < 2 or lo_[0].get("status") != "time limit, free sets from the count solution used" \
                or any(g.get("status") != "full solve skipped, free sets from the count solution used" for g in lo_[1:]) \
                or counts(U["once"]) != counts(U["use"]):
            bad.append("once: least_log %s" % [g.get("status") for g in lo_])
        got["once"] = "%d calls, %d skipped" % (len(lo_), sum(1 for g in lo_ if str(g.get("status", "")).startswith("full solve skipped")))
        refused = 0
        for name, solve in (("rings", USE + 'least_free = "rings"\n'), ("never", USE + 'least_full = "never"\n'),
                            ("balls 0", USE + 'least_free = "cost"\nleast_free_balls = 0\n'),
                            ("balls squares", USE + "least_free_balls = 10\n"), ("cost without use", 'least_free = "cost"\n'),
                            ("dominated 1", "least_dominated = 1\n"), ("squares 1", USE + "least_squares = 1\n"),
                            ("squares with cost", USE + 'least_free = "cost"\nleast_squares = 3\n'),
                            ("squares without use", "least_squares = 3\n")):
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, fan(solve), {}))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                refused += 1
        got["data"] = "%d refused" % refused
    finally:
        assign.WORKER = worker
        os.environ.pop("FANOUT_LEAST_CASE", None)
        shutil.rmtree(root, ignore_errors=True)
    if bad:
        print("FAIL fanout_prune: %d problems" % len(bad))
        for b_ in bad:
            print("  " + b_)
        return 1
    print("OK fanout_prune: unit: %s; defaults = without the keys; dominated: %s; %s; %s; once: %s; data %s" % (
        got["unit"], got["dominated"], got["cost"], got["both"], got["once"], got["data"]))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
