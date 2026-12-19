"""BGA fan-out, the assignment step (spec #64 C, issue 74): which layer each ball leaves on, its via site and the
channels it passes, solved on the ball lattice from the package geometry and the nets alone. No board is needed
beyond what `planning.bga_dump` wrote (or a hand-made geometry file), so it runs before placement to judge the
layer count; the geometry step (planning.fanout.geometry: vias, dog-bones, tracks) draws what it decided.

    python -m Tools.KiCadDesignTools.planning.fanout.assign <board dir> [--fan FILE] [--out DIR] [--time S]
                                                            [--share never|auto|always] [--capacity]

    --fan FILE     another data file than <board dir>/fan.toml (or the core block's core/fan.toml, issue 71)
    --out DIR      where the product goes (default: the board folder; for the core block's fan.toml its folder)
    --time S       seconds per solve instead of fan.toml [solve] time
    --share MODE   instead of fan.toml [share] mode
    --capacity     count only: the objective is the number of balls out (the survey's question "how many get out")

Any Python >= 3.11 starts it; the solve itself runs in a Python with numpy and scipy (scipy.optimize.milp, HiGHS):
`PCB_SOLVER_PY`, else this interpreter when it has scipy, else `python` on PATH. That one process goes through
core.heavy.run: the machine-wide lock, below-normal priority, four cores; fixed seed, at most four solver threads, a
time limit per solve (fan.toml [solve]). At the time limit the best assignment found is written all the same and the
balls that did not get out are listed.

Data: <board dir>/fan.toml (format: data.py), board.toml (`[layers] roles`, `[power] ground`, `[power] nets`,
`[[pairs.group]]`: the differential pairs, declared there alone), the rule values from the geometry's dump of the rule
files.

Each BGA is solved for the count first (how many balls get out), then with the costs (few vias, stubs near their
targets, short paths); when the solve with the costs ends at its time limit with fewer balls out, the counting
solve's assignment is kept and the product says so (`solve.kept`). A pair leaves on one layer and by one side: a pair
whose two paths would part round a corner of the array is given a flow of its own (model.py route). Tracks of two
line groups that cross change tails where both groups may leave by the other's side; what is left is listed
(`crossings`) and not drawn by the geometry step. Product: fan_assign.json (format: product.py; coordinates
relative to the BGA centre) and the report fan_assign.txt, both to be committed and never edited by hand: a human
intervention is a `[[pin]]` in fan.toml and a re-run. fan_assign.log (times, solver messages) is not for commit, nor
is fan_assign.progress.log (issue 259: the worker's progress lines as it printed them, written on success and on failure;
in .gitignore).

Since issue 153 the plane nets may follow Rockchip's guide instead of one via per ball (`[[bga.<ref>.plane]]`:
ratio, balls per via, ties within reach), a power channel may be soft (`mode = "avoid"`), sites may be reserved for
a back-side pad's net (`[[bga.<ref>.reserve]]`), signal balls may only need a via (`[[bga.<ref>.via_only]]`), and the
balls without a net may be planned like signals (`unconnected = "plan"`); data.py has the format, model.py the
model, product.py what the product then carries. A fan.toml without those keys gives the same products as before.
Low-priority balls are a second level since issue 156: the high-priority balls are solved as without them, then the low-priority balls
alone with the high-priority balls' via sites and layers fixed; the product and the report give the two apart.
Since issue 160 a differential pair leaves as one unit where it can (its two tracks meet within fan.toml [pairs]
join, then side by side to the rule area's edge; one that does not costs [cost] split, never a ball): model.py has
the model, product.py the product's `pairs`; a BGA without pairs gives the same bytes as before.
Since issue 161 a ground or supply ball of ring 1 may take an outward via site (one pitch beyond its pad, inside the
rule area) and every via on the outermost row of via sites costs [cost] edge_site (on by default): the report lists
each such via with what holds its ball's other sites, and ring 1's slots with a via before or behind them.

Since issue 76 the back-side capacitors of [[bga.<ref>.cap]] are placed with the supply and ground vias (model.py,
caps.py), the signals after them, moved back when the signals lose balls by them; the product's "capacitors" lists
each one's place or why not (product.py). A capacitor not placed does not change the exit code.

Since issue 187 a [[plane]] entry with `fill` has its empty via sites filled last, after everything above is decided
(planning.fanout.fill: geometric, no solve; the product's "fill"); without the key nothing changes.
Issue 196: a [[block]] with `neck` gives the product "power", each supply's widest way out through its block after
the fill (planning.fanout.neck; listed here, judged by the geometry step and the fan-out check); a channel with mode =
"one_side" keeps one of its two rows of sites free of other nets' vias (the solver picks which; record "free").

Exit code: 0 every signal ball out and every supply ball with a via (or within reach over ties); 1 something is left
(a ball, a supply ball without a via, a [[plane]] or [[track]] net with fewer balls with a via of their own than its
own_via / ratio asks, judged against the full number, issue 267; the product is written); 2 data the tool
cannot work with; 3 the product failed its own check (a defect of the tool).
"""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import data, fill, neck, product

WORKER = "Tools.KiCadDesignTools.planning.fanout.model"


def solver_python():
    """A Python with numpy and scipy for the solver worker."""
    env = os.environ.get("PCB_SOLVER_PY")
    if env:
        return env
    try:
        import scipy.optimize  # noqa: F401
        return sys.executable
    except Exception:
        pass
    for name in ("python", "python3"):
        p = shutil.which(name)
        if p and os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(sys.executable)):
            return p
    raise data.FanError("no Python with scipy for the solver (set PCB_SOLVER_PY)")


PROGRESS = "fan_assign.progress.log"   # issue 259: the worker's merged stdout / stderr (times, solver lines; .gitignore)


def run(board_dir, fan=None, out=None, time=None, share=None, capacity=False, quiet=False):
    """-> (exit code, product or None, problems). Writes fan_assign.json / .txt / .log into `out` (and
    fan_assign.progress.log, also when the worker fails)."""
    P = data.load(board_dir, fan)
    if not quiet:                                            # issue 222: the pairs found, with their classes
        for ref, B in P.bgas.items():
            if B.pair_cls:
                print("%s: %d differential pairs: %s" % (ref, len(B.pairs), ", ".join(
                    "%s %s/%s (%s)" % (B.pair_base[p], p, q, B.pair_cls[p]["name"]) for p, q in B.pairs)))
    out = out or P.home
    os.makedirs(out, exist_ok=True)
    limit = float(time if time is not None else P.solve["time"])
    passes = 1 if (share or P.share["mode"]) != "auto" else 2
    fd, raw_path = tempfile.mkstemp(suffix=".json", prefix="fan_raw_")
    os.close(fd)
    argv = [solver_python(), "-m", WORKER, os.path.abspath(P.dir), "--fan", os.path.abspath(P.fan_path), "--raw", raw_path]
    argv += ["--time", str(limit)] if time is not None else []
    argv += ["--share", share] if share else []
    argv += ["--capacity"] if capacity else []
    # issue 245, [solve] limit = "nodes": the same data give the same product: the worker's string hashing fixed too (set
    # iteration order), its hang guard stretched by the solves' time safety (it only ends a worker that hangs)
    nodes = P.solve.get("limit") == "nodes"
    env = {"PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "0")} if nodes else None
    stretch = data.NODE_SAFETY if nodes else 1.0
    try:
        # the worker's own time limits end it; this timeout only catches a worker that hangs
        r = heavy.run(argv, cwd=paths.REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                      timeout=stretch * (len(P.bgas) * passes * (1 if capacity else 2) * (limit + 60.0)
                      + 2 * max(30.0, limit) * len(P.bgas) * 3 + 120.0
                      + (limit + 60.0) * (1 + (P.cost["layer"] is not None or P.cost["ring"] is not None or P.cost["tie_gain"] > 0) + (P.cost["tie_gain"] > 0))     # issue 167: the low-priority second solve
                      * sum(1 for B in P.bgas.values() if any(b.kind == "low" for b in B.balls.values()))
                      # issue 241: every low-priority level's cost solve runs (and its check)
                      + 8 * (limit + 60.0 + 120.0)
                      * sum(1 for B in P.bgas.values() if any(b.kind == "low" for b in B.balls.values()))))
        said = heavy.decode(r.stdout or b"")
        with open(os.path.join(out, PROGRESS), "w", encoding="utf-8", newline="\n") as f:     # issue 259: the progress
            f.write(said.replace("\r\n", "\n"))           # lines kept, on success and on failure (not for commit)
        if r.returncode != 0:
            if r.returncode == 2:
                raise data.FanError(said.strip().replace("fan.toml: ", "", 1))
            raise RuntimeError("the solver worker failed (exit %s%s):\n%s" % (r.returncode, ", timed out" if r.timed_out else "", said))
        raw = json.load(open(raw_path, encoding="utf-8"))
    finally:
        if os.path.exists(raw_path):
            os.remove(raw_path)
    prod = product.build(P, raw)
    fill.apply(P, prod)                 # issue 187: the vias filled in last (only with a [[plane]] fill entry)
    neck.apply(P, prod)                 # issue 196: the supplies' widest way out (only with a block's neck)
    problems = product.verify(P, prod)
    text = product.report(P, prod, problems)
    with open(os.path.join(out, "fan_assign.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(product.dumps(prod))
    with open(os.path.join(out, "fan_assign.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    with open(os.path.join(out, "fan_assign.log"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({ref: dict({"passes": R["passes"], "used": R["used"], "route": R.get("route_info", []), "faults": R.get("faults", []), "split_why": R.get("split_why", {})},
                             **({"low": R["low"]} if "low" in R else {}))
                   for ref, R in raw["bga"].items()}, f, indent=1)
        f.write("\n")
    left = sum(len(D["left"]) + len(D["no_via"]) + sum(s["short"] for s in D.get("own_via", {}).values())     # issue 267
               + len(((D.get("small_first") or {}).get("must") or {}).get("short", []))      # issue 188: a must track not at width
               for D in prod["bga"].values())
    pfail = sum(1 for D in prod["bga"].values() for r in D.get("pairs", []) if r.get("fail"))    # issue 222
    code = 3 if problems else 1 if left or pfail else 0
    if not quiet:
        for ref, D in prod["bga"].items():
            T = D["totals"]
            secs = sum(p["assign"]["seconds"] + p["place"]["seconds"] + (p["count"] or {}).get("seconds", 0.0)
                       for p in raw["bga"][ref]["passes"]) + raw["bga"][ref].get("low", {}).get("seconds", 0.0)
            print("%s: %d / %d out (%s), vias %d, shared %d, no via %d; solve %s, %.1f s" % (
                ref, T["out"], T["out"] + T["left"], ", ".join("%s %d" % kv for kv in T["by_layer"].items()), T["vias"],
                T["shared"], len(D["no_via"]), D["solve"]["status"], secs))
            if "high" in D["solve"]:                         # issue 156: the two levels
                Rr, Ph = D["solve"]["high"], D["solve"]["low"]
                print("  high-priority balls %d / %d (bound %s); low-priority balls %d / %d (bound %s, %s; %s, %.1f s)" % (
                    Rr["out"], Rr["of"], Rr["bound"], Ph["out"], Ph["of"], Ph["bound"], "proven" if Ph["proven"] else "not proven",
                    Ph["status"], Ph["seconds"]))
            for net, s in D.get("planes", {}).items():
                print("  %s: %d balls, %d with a via of their own (at least %d%s), %d vias, %d with a dog-bone, %d on ties" % (
                    net, s["balls"], s["own"], s["need"], ", %d short" % s["short"] if s["short"] else "", s["vias"], s["boned"], len(s["tied"])))
            for net, s in D.get("own_via", {}).items():      # issue 267: the small supplies too
                if s["kind"] == "track" and s["short"]:
                    print("  %s: %d balls, %d with a via of their own, at least %d: %d short (%s)" % (
                        net, s["balls"], s["have"], s["need"], s["short"], ", ".join("%s %s%s" % (
                            x["ball"], x["why"], " " + x["with"] if x["with"] else "") for x in s["lacking"])))
            for net, s in (D.get("fill") or {}).get("nets", {}).items():      # issue 187
                print("  fill %s: %d vias added (%d -> %d), 2 x 2 block centres with a via %d -> %d of %d; not filled %s" % (
                    net, s["added"], s["before"], s["after"], s["blocks_before"], s["blocks_after"], s["blocks"],
                    ", ".join("%s %d" % kv for kv in s["not"].items()) or "none"))
            for r in D.get("pairs", []):                     # issue 222: a pair that fails, and why
                if r.get("fail"):
                    print("  pair %s (%s / %s, %s): %s" % (r["pair"], r["balls"][0], r["balls"][1], r["class"], "; ".join(r["fail"])))
            if D["left"]:
                print("  left: " + " ".join(D["left"][:30]) + (" ... (%d, all in the report)" % len(D["left"]) if len(D["left"]) > 30 else ""))
        for p in problems:
            print("  CHECK " + p)
        print("wrote %s (.json, .txt, .log)" % os.path.join(out, "fan_assign").replace("\\", "/"))
    return code, prod, problems


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    try:
        code, _, _ = run(argv[0], fan=opt("--fan"), out=opt("--out"), time=float(opt("--time")) if opt("--time") else None,
                         share=opt("--share"), capacity="--capacity" in argv)
    except data.FanError as e:
        print("fan.toml: %s" % e)
        return 2
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
