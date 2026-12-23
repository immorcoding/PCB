"""The cases `line` and `clash` of tests/fanout_frozen, run in the solver's Python on the array's folder (argv[1]): the levels
with the real models, the must supply's the must supply's four corner sites closed when the pair is frozen. Prints one JSON line."""
import json, sys

from Tools.KiCadDesignTools.planning.fanout import data, model

BALL = "C4"


class Done(Exception):
    pass


def main():
    P = data.load(sys.argv[1])
    B = P.bgas["U1"]
    out = {"asks": []}
    freeze, count, assign = model._freeze, model._low_count1, model.assign
    first = []

    def freeze_(P_, B_, raw1, *a, **k):
        r = freeze(P_, B_, raw1, *a, **k)
        out["level1"] = list(raw1[BALL]["site"])
        # (its midpoints too: a lane's own via on one is closed by the lane itself, model.lane_mids; not this case's question)
        shut = {tuple(s) for s in B_.balls[BALL].sites if len(s) == 2 or s[2]} - {tuple(r_["site"]) for n, r_ in raw1.items() if n != BALL and r_.get("site")}
        for F in (B_._frozen, B_._laid):                     # (the placing model and the lanes read "closed", the models
            F["closed"] |= shut                              # with flows "bend")
            F["bend"] |= shut
        return r

    def assign_(P_, B_, share, placed, limit, capacity, plan=None, fixed=None, *a, **k):
        raw, info = assign(P_, B_, share, placed, limit, capacity, plan, fixed, *a, **k)
        if fixed is not None:
            out["asks"].append([round(float(limit), 1), info.get("status")])
        return raw, info

    def count_(P_, B_, share, limit, placed, plan, raw_high, *a, **k):
        if first:
            return count(P_, B_, share, limit, placed, plan, raw_high, *a, **k)
        first.append(1)
        out["level2"] = list(raw_high[BALL]["site"])
        try:
            out["low"] = len(count(P_, B_, share, limit, placed, plan, raw_high, *a, **k) or ())
        except data.FanError as e:
            out["error"] = str(e)
        out["of"], out["line"] = len(B_._lows), list(out["asks"])
        # clash: a ground ball's via held on a frozen via's site: no solution at any time limit
        ball, site = next((n, tuple(s)) for n, b in sorted(B_.balls.items()) if b.kind == "plane" and raw_high.get(n)
                          for s in b.sites if tuple(s) in B_._frozen["vias"])
        del out["asks"][:]
        try:
            count(P_, B_, share, limit, placed, plan, dict(raw_high, **{ball: dict(raw_high[ball], site=list(site))}), *a, **k)
        except data.FanError as e:
            out["clash"] = str(e)
        out["clash_asks"], out["clash_site"] = list(out["asks"]), "%s (%s) at %s" % (ball, B_.balls[ball].net, list(site))
        raise Done()
    model._freeze, model.assign, model._low_count1 = freeze_, assign_, count_
    try:
        model.solve_bga(P, B, P.share["mode"], float(P.solve["time"]), False)
    except Done:
        pass
    except data.FanError as e:
        out["stopped"] = str(e)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
