"""The solver half of the fanout_stages benchmark (check.py): the fan-out worker (planning.fanout.model) with one thing added
to level 1, named by FANOUT_STAGES_CASE (absent: the worker as it is):
    late   level 1 leaves B._late (plain data and a ball of the BGA) and a module global of its own (model.LATE); the step
           after the paths refuses to go on without them as they were: an attribute no list in the code names
    odd    level 1 leaves B._odd, an object that is no plain data: the states are not saved, the solve goes on
    neck   the neck guard finds a pinch at VA's via after the first round, whatever the assignment: a second round
    stop   the paths step stops with an error, as a defect in it would: what was saved before stays
    crash  level 1 fails with an exception that is no refusal (issue 318)
    start  the start code sets B._start0 (a state saved without it does not know it)
Run by assign.run in place of the worker:
    python -m Tools.KiCadDesignTools.tests.fanout_stages.case <the worker's arguments>"""
import os, sys

from Tools.KiCadDesignTools.planning.fanout import data, model, stages

WHAT = os.environ.get("FANOUT_STAGES_CASE", "")
_one, _after, _first, _low = model._solve_level1, model._after_paths, stages.first, model._neck_low
model.LATE = []


def one(P, B, *a):
    if WHAT == "crash":
        raise KeyError("a defect (fanout_stages)")
    got = _one(P, B, *a)
    if WHAT == "late":
        n = sorted(B.balls)[0]
        B._late = {"sites": {(1, 2), (3, 4)}, "ball": B.balls[n], "name": n, "inf": float("inf")}
        model.LATE.append(n)
    if WHAT == "odd":
        B._odd = {"x": [object()]}
    return got


def after(P, B, *a, **k):
    if WHAT == "late":
        v = getattr(B, "_late", None)
        if not v or v["ball"] is not B.balls[v["name"]] or v["sites"] != {(1, 2), (3, 4)} or v["inf"] != float("inf") or model.LATE != [v["name"]]:
            raise data.FanError("B._late is not as level 1 left it: %r, LATE %r" % (v, model.LATE))
    return _after(P, B, *a, **k)


def low(B, raw):
    if WHAT == "neck" and not B.neck_extra:
        n = min(n for n, b in B.balls.items() if b.net == "VA" and raw[n].get("site"))
        return [{"net": "VA", "least": 0.0, "site": list(raw[n]["site"]), "pinch": [], "ball": [n]}]
    return _low(B, raw)


def rounds(*a, **k):
    raise data.FanError("the paths step stopped (fanout_stages)")


def first(B):
    if WHAT == "start":
        B._start0 = None                                     # (stages.first is asked within the start code)
    return _first(B)


model._solve_level1, model._after_paths, stages.first, model._neck_low = one, after, first, low
if WHAT == "stop":                                           # (model._after_route alone calls it)
    model._path_rounds = rounds

if __name__ == "__main__":
    try:
        sys.exit(model.main(sys.argv[1:]))
    except data.FanError as e:
        print("fan.toml: %s" % e, file=sys.stderr)
        sys.exit(2)
