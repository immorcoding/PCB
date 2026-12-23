"""BGA fan-out, the assignment step (spec #64 C, issue 74): which layer each ball leaves on, its via site and the
channels it passes, solved on the ball lattice from the package geometry and the nets alone. No board is needed
beyond what `planning.bga_dump` wrote (or a hand-made geometry file), so it runs before placement to judge the
layer count; the geometry step (planning.fanout.geometry: vias, dog-bones, tracks) draws what it decided.

    python -m Tools.KiCadDesignTools.planning.fanout.assign <board dir> [--fan FILE] [--out DIR] [--time S]
                                                            [--share never|auto|always] [--capacity] [--bga U2,U3]
                                                            [--progress FILE] [--stages DIR]
                                                            [--from STAGE [--state resumed] [--accept B._x,B._y]]

    --fan FILE     another data file than <board dir>/fan.toml (or the core block's core/fan.toml, issue 71)
    --out DIR      where the product goes (default: the board folder; for the core block's fan.toml its folder)
    --time S       seconds per solve instead of fan.toml [solve] time
    --share MODE   instead of fan.toml [share] mode
    --capacity     count only: the objective is the number of balls out (the survey's question "how many get out")
    --bga REFS     (issue 291) solve only these BGAs (comma-separated); every other BGA's entry is taken from the existing
                   product in the output folder unchanged (its fan_assign.log record too), but for its groups' order
                   records (below)
    --progress FILE  (issue 301) the progress file the worker appends to while it runs (default: fan_assign.live.log in
                   the output folder; `-`: none)
    --stages DIR   (issue 310) where the worker saves each BGA's state after each stage (default: <board dir>/out/fanout/
                   stages, with --out DIR: DIR/stages; `-`: none)
    --from STAGE   (issue 310) start again from a saved state: the first stage solved, level1 (a whole run), level2, level3,
                   paths, window or product (only the product made again), for every BGA solved; or U1:level3,U2:level2 (the
                   others whole). The stages before it are read, everything after runs with the code and data as they are
    --state resumed  read the states a resumed run saved (<stages>/resumed/), not the whole run's
    --accept NAMES   an attribute the code sets at the start and the state does not know (the refusal names it: B._x):
                   take the start value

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
in .gitignore). Issue 301: fan_assign.live.log (or --progress FILE; the build entry's fanout step passes
out/fanout/assign.progress.log) is written while the worker runs: a run header (start time, the run's options, the
worker's command), then the worker's lines as they happen, time-stamped and flushed one by one (progress.py: a BGA's
start and end, the levels, every progress line, one line per solve), then the worker's end and the products written.
Appended, never truncated: a crash or a kill leaves what was written. Not a product, read by no check, in .gitignore;
the products and the other logs are the same with it or without it.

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

Issue 291, --bga: each BGA's solve reads only its own data (model.main solves them one by one, nothing of one BGA
reaches another's solve, nor its fill or neck record); the one thing of a BGA's entry that reads another BGA is the
order record of a [[group]] with `peer` (product._orders: `wanted`, `inversions`, `swaps`, `inversions_after` from the
peer's stubs), derived again for every BGA from the product as it then stands; nothing downstream reads those (the
geometry draws each BGA from its own entry), the report prints them. Every BGA's entry records "fingerprint": the
sha256 of what its solve read (data.fingerprint: fan.toml's settings and the BGA's own tables, its part of the
geometry, board.toml, the project's netclasses, fan_plan.toml, as data.load gave them, and the run's share mode, time
and --capacity). --bga refuses (exit 2) when there is no existing product, it has no entry for a BGA to be kept, its
share mode / --capacity differ from this run's, or a kept BGA's fingerprint differs from the one its data give now
(it says which: solve it too, or run without --bga); a kept entry without a fingerprint (a product from before issue
291) is kept with a line saying its data are not checked. The product check then runs on the whole product as always.

Issue 310, --from (stages.py): refused (exit 2) without that stage's saved state, with a damaged one, or when a ball, a
site, a layer, the pitch or a rule value changed since; every other change is listed. A BGA solved so records "resumed"
({"from", "saved", "version", "differs", "accepted", "chain"}): its product is for trials, the fan-out check fails it.

Exit code: 0 every signal ball out and every supply ball with a via (or within reach over ties); 1 something is left
(a ball, a supply ball without a via, a [[plane]] or [[track]] net with fewer balls with a via of their own than its
own_via / ratio asks, judged against the full number, issue 267; the product is written); 2 data the tool
cannot work with; 3 the product failed its own check (a defect of the tool); 4 it crashed, the worker or this process: no
product made, an existing one is an earlier run's (issue 318; python's own code for that is 1, taken for a result).
"""
import json, os, shutil, subprocess, sys, tempfile, traceback
import time as _clock                                        # (run() has a parameter `time`)

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import data, fill, neck, product, stages
from Tools.KiCadDesignTools.planning.fanout import progress as live_log

CRASH = 4                              # issue 318: the exit code of a crash (build.FAN_CRASH the same)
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
LIVE = "fan_assign.live.log"           # issue 301: written while the worker runs (progress.py; .gitignore)


def fingerprints(P, share=None, time=None, capacity=False):
    """Issue 291: {ref: data.fingerprint} of a problem just loaded, with the run's options as run() takes them."""
    run_ = {"share": share or P.share["mode"], "time": float(time if time is not None else P.solve["time"]),
            "capacity": bool(capacity)}
    return {ref: data.fingerprint(P, B, run_) for ref, B in P.bgas.items()}


def changed(board_dir, fan=None, out=None):
    """Issue 291: {ref: "same" | "changed" | "not recorded" | "not in the product"}: each BGA's data now against the
    fingerprint its entry of the existing product records (a plain run's options); {} without a product."""
    P = data.load(board_dir, fan)
    try:
        old = json.load(open(os.path.join(out or P.home, "fan_assign.json"), encoding="utf-8")).get("bga") or {}
    except (OSError, ValueError):
        return {}
    fps = fingerprints(P)
    return {r: "not in the product" if r not in old else "not recorded" if old[r].get("fingerprint") is None
            else "same" if old[r]["fingerprint"] == fps[r] else "changed" for r in P.bgas}


def partial(P, out, names, fps, mode, capacity):
    """Issue 291: the BGAs to keep from the existing product in `out`, checked. -> (the refs to solve, {ref: kept
    entry}, {ref: its fan_assign.log record}, [notes]); FanError when they cannot be kept."""
    names = [x.strip() for x in names.split(",") if x.strip()] if isinstance(names, str) else list(names)
    bad = [x for x in names if x not in P.bgas]
    if not names or bad:
        raise data.FanError("--bga %s: no [bga.<ref>] table for %s in %s (its BGAs: %s)" % (
            ",".join(names), ", ".join(bad) or "(none named)", os.path.basename(P.fan_path), ", ".join(P.bgas)))
    keep = [r for r in P.bgas if r not in names]
    path = os.path.join(out, "fan_assign.json")
    try:
        old = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        raise data.FanError("--bga: no existing product %s to take %s from: run without --bga" % (path, ", ".join(keep)))
    except ValueError as e:
        raise data.FanError("--bga: the existing product %s cannot be read (%s): run without --bga" % (path, e))
    if old.get("tool") != "planning.fanout.assign" or old.get("version") != product.VERSION:
        raise data.FanError("--bga: %s is not a product of this assign (tool %s, version %s; this one writes version %s): "
                            "run without --bga" % (path, old.get("tool"), old.get("version"), product.VERSION))
    if old.get("share_mode") != mode or bool(old.get("capacity")) != bool(capacity):
        raise data.FanError("--bga: the existing product was solved with share mode %s%s, this run %s%s: the kept BGAs "
                            "would not match; run without --bga" % (old.get("share_mode"), ", --capacity" if old.get("capacity") else "",
                                                                   mode, ", --capacity" if capacity else ""))
    gone = [r for r in keep if r not in (old.get("bga") or {})]
    if gone:
        raise data.FanError("--bga: the existing product %s has no entry for %s: solve %s too (--bga %s) or run without "
                            "--bga" % (path, ", ".join(gone), "it" if len(gone) == 1 else "them", ",".join(names + gone)))
    changed = [r for r in keep if old["bga"][r].get("fingerprint") not in (None, fps[r])]
    if changed:
        raise data.FanError("--bga: the data of %s differ from what %s kept result was solved with (its fingerprint in %s "
                            "is not the one its data give now): solve %s too (--bga %s) or run without --bga" % (
                                ", ".join(changed), "its" if len(changed) == 1 else "their", os.path.basename(path),
                                "it" if len(changed) == 1 else "them", ",".join(names + changed)))
    notes = ["%s: kept from the existing product, its data not checked (its entry has no fingerprint: solved before issue "
             "291); the product check below still holds it against the data" % r
             for r in keep if old["bga"][r].get("fingerprint") is None]
    logs = {}
    try:
        logs = json.load(open(os.path.join(out, "fan_assign.log"), encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return ([r for r in P.bgas if r in names], {r: old["bga"][r] for r in keep},
            {r: logs.get(r) if isinstance(logs, dict) and r in logs else {"kept": "no record in the existing fan_assign.log"}
             for r in keep}, notes)


def run(board_dir, fan=None, out=None, time=None, share=None, capacity=False, quiet=False, bga=None, progress=None,
        stages_dir=None, start=None, state="", accept=()):
    """-> (exit code, product or None, problems). Writes fan_assign.json / .txt / .log into `out` (and
    fan_assign.progress.log, also when the worker fails). bga (issue 291): the BGAs to solve ("U2,U3" or a list), the
    others kept from the existing product in `out` (partial above). progress (issue 301): the file the worker appends
    to while it runs (None: <out>/fan_assign.live.log; "" or "-": none). stages_dir, start, state, accept (issue 310):
    --stages, --from, --state, --accept (a list or "B._x,B._y")."""
    P = data.load(board_dir, fan)
    if not quiet:                                            # issue 222: the pairs found, with their classes
        for ref, B in P.bgas.items():
            if B.pair_cls:
                print("%s: %d differential pairs: %s" % (ref, len(B.pairs), ", ".join(
                    "%s %s/%s (%s)" % (B.pair_base[p], p, q, B.pair_cls[p]["name"]) for p, q in B.pairs)))
    folder = stages_dir if stages_dir is not None else os.path.join(out, "stages") if out else os.path.join(P.dir, "out", "fanout", "stages")
    folder = None if folder in ("", "-") else os.path.abspath(folder)      # issue 310
    accept = [x.strip() for x in accept.split(",") if x.strip()] if isinstance(accept, str) else list(accept)
    if (state or accept) and not start:
        raise data.FanError("--state / --accept belong to --from")
    if state not in ("", stages.RESUMED):
        raise data.FanError("--state %s: resumed, or leave it out (the states of the whole run)" % state)
    out = out or P.home
    os.makedirs(out, exist_ok=True)
    limit = float(time if time is not None else P.solve["time"])
    mode = share or P.share["mode"]
    fps = fingerprints(P, share, time, capacity)    # issue 291: before any solve (a solve adds attributes to the data)
    solve, kept, kept_log, notes = list(P.bgas), {}, {}, []
    if bga is not None:
        solve, kept, kept_log, notes = partial(P, out, bga, fps, mode, capacity)
        if not quiet:
            print("--bga: solving %s; keeping %s from the existing product" % (", ".join(solve), ", ".join(kept) or "none"))
            for n in notes:
                print("  " + n)
    frm = {}
    if start:                                                # issue 310: the states held against the data before anything runs
        if folder is None:
            raise data.FanError("--from needs the saved states (--stages -)")
        frm = stages.parse(start, solve)
        shas = stages.code_shas()
        for ref, st in frm.items():
            head, say = stages.check(folder, state, ref, st, P, P.bgas[ref], {"share": mode, "time": limit, "capacity": bool(capacity)}, shas)
            if not quiet:
                print("--from: %s starts at %s, the stages before it read: saved %s by %s%s" % (
                    ref, st, head["saved"], head.get("commit") or "no commit", ", a resumed run's" if head["chain"] else ""))
                for x in say or ["nothing"]:
                    print("  changed since: " + x)
    S = [P.bgas[r] for r in solve]
    passes = 1 if mode != "auto" else 2
    fd, raw_path = tempfile.mkstemp(suffix=".json", prefix="fan_raw_")
    os.close(fd)
    argv = [solver_python(), "-m", WORKER, os.path.abspath(P.dir), "--fan", os.path.abspath(P.fan_path), "--raw", raw_path]
    argv += ["--time", str(limit)] if time is not None else []
    argv += ["--share", share] if share else []
    argv += ["--capacity"] if capacity else []
    argv += ["--bga", ",".join(solve)] if kept else []
    argv += ["--stages", folder] if folder else []
    argv += ["--from", ",".join("%s:%s" % kv for kv in frm.items())] if frm else []
    argv += ["--state", state] if frm and state else []
    argv += ["--accept", ",".join(accept)] if frm and accept else []
    live = os.path.join(out, LIVE) if progress is None else None if progress in ("", "-") else os.path.abspath(progress)
    if live:                                                 # issue 301: the header, then the worker's lines
        argv += ["--progress", live]
        os.makedirs(os.path.dirname(live), exist_ok=True)
        live_log.header(live, ["assign %s: fan %s, out %s, time %s, share %s%s%s" % (
            os.path.abspath(P.dir), os.path.abspath(P.fan_path), os.path.abspath(out), limit, mode,
            ", --capacity" if capacity else "", ", --bga %s (keeping %s)" % (",".join(solve), ",".join(kept)) if kept else ""),
            "worker: " + subprocess.list2cmdline(argv), "the worker waits for a core/heavy slot first"])
    t_run = _clock.time()
    # issue 245, [solve] limit = "nodes": the same data give the same product: the worker's string hashing fixed too (set
    # iteration order), its hang guard stretched by the solves' time safety (it only ends a worker that hangs)
    nodes = P.solve.get("limit") == "nodes"
    env = {"PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED", "0")} if nodes else None
    stretch = data.NODE_SAFETY if nodes else 1.0
    try:
        # the worker's own time limits end it; this timeout only catches a worker that hangs
        r = heavy.run(argv, cwd=paths.REPO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                      timeout=stretch * (len(S) * passes * (1 if capacity else 2) * (limit + 60.0)      # issue 291: the BGAs
                      + 2 * max(30.0, limit) * len(S) * 3 + 120.0                                      # solved this time
                      + (limit + 60.0) * (1 + (P.cost["layer"] is not None or P.cost["ring"] is not None or P.cost["tie_gain"] > 0) + (P.cost["tie_gain"] > 0))     # issue 167: the low-priority second solve
                      * sum(1 for B in S if any(b.kind == "low" for b in B.balls.values()))
                      # issue 241: every low-priority level's cost solve runs (and its check)
                      + 8 * (limit + 60.0 + 120.0)
                      * sum(1 for B in S if any(b.kind == "low" for b in B.balls.values()))))
        said = heavy.decode(r.stdout or b"")
        if live:
            live_log.note(live, "worker ended: exit %s%s, %.0f s since the run started" % (
                r.returncode, ", timed out" if r.timed_out else "", _clock.time() - t_run))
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
    prod = product.build(P, raw, kept)  # issue 291: the kept BGAs' entries as they were, their order records derived again
    for ref in solve:
        prod["bga"][ref]["fingerprint"] = fps[ref]
        if "resumed" in raw["bga"][ref]:                     # issue 310
            prod["bga"][ref]["resumed"] = raw["bga"][ref]["resumed"]
    again = []
    for ref, D in kept.items():         # issue 291: a peer group's order record that the re-solved BGA changed
        for g, rec in prod["bga"][ref].get("groups", {}).items():
            if rec != (D.get("groups") or {}).get(g):
                again.append("%s: group %s: its order record derived again from the stubs as they now stand (peer): "
                             "inversions %s -> %s, swaps %d -> %d" % (ref, g, ((D.get("groups") or {}).get(g) or {}).get("inversions"),
                                                                     rec.get("inversions"), len(((D.get("groups") or {}).get(g) or {}).get("swaps") or []),
                                                                     len(rec.get("swaps") or [])))
    fill.apply(P, prod, set(solve))     # issue 187: the vias filled in last (only with a [[plane]] fill entry)
    neck.apply(P, prod, set(solve))     # issue 196: the supplies' widest way out (only with a block's neck)
    problems = product.verify(P, prod)
    text = product.report(P, prod, problems)
    with open(os.path.join(out, "fan_assign.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(product.dumps(prod))
    with open(os.path.join(out, "fan_assign.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    with open(os.path.join(out, "fan_assign.log"), "w", encoding="utf-8", newline="\n") as f:
        log = {ref: dict({"passes": R["passes"], "used": R["used"], "route": R.get("route_info", []), "faults": R.get("faults", []), "split_why": R.get("split_why", {})},
                         **({"low": R["low"]} if "low" in R else {}))
               for ref, R in raw["bga"].items()}
        log.update(kept_log)            # issue 291: a kept BGA's record as it was
        json.dump({ref: log[ref] for ref in P.bgas if ref in log}, f, indent=1)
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
                       for p in raw["bga"][ref]["passes"]) + raw["bga"][ref].get("low", {}).get("seconds", 0.0) if ref in raw["bga"] else None
            print("%s: %d / %d out (%s), vias %d, shared %d, no via %d; solve %s, %s" % (
                ref, T["out"], T["out"] + T["left"], ", ".join("%s %d" % kv for kv in T["by_layer"].items()), T["vias"],
                T["shared"], len(D["no_via"]), D["solve"]["status"], "%.1f s" % secs if secs is not None else
                "kept from the existing product (--bga)"))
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
        for ref in solve:               # issue 310: states not saved (the product is what it is)
            for x in raw["bga"][ref].get("unsaved", []):
                print("  NOTE " + x)
        for ref, D in prod["bga"].items():
            if D.get("resumed"):
                print("  %s: resumed product (for trials): %s" % (ref, stages.lines(D["resumed"])[0]))
        for n in again:                 # issue 291: the kept BGAs' peer records derived again
            print("  " + n)
        for p in problems:
            print("  CHECK " + p)
        print("wrote %s (.json, .txt, .log)" % os.path.join(out, "fan_assign").replace("\\", "/"))
    if live:
        live_log.note(live, "== run ends: products written, exit %d" % code)
    return code, prod, problems


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    try:
        code, _, _ = run(argv[0], fan=opt("--fan"), out=opt("--out"), time=float(opt("--time")) if opt("--time") else None,
                         share=opt("--share"), capacity="--capacity" in argv, bga=opt("--bga"), progress=opt("--progress"),
                         stages_dir=opt("--stages"), start=opt("--from"), state=opt("--state") or "", accept=opt("--accept") or ())
    except data.FanError as e:
        print("fan.toml: %s" % e)
        return 2
    except Exception:                                        # issue 318: the worker failed (run's RuntimeError), a defect here
        traceback.print_exc()
        sys.stderr.flush()
        print("assign crashed: no product of this run (exit %d)" % CRASH)
        return CRASH
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
