"""The "one more" half of the fanout_more benchmark (check.py), issue 252 [caps] one_more: run in the solver Python on
the plane case's folder with one_more = true, the model's functions patched from here (no switch in the model):
  drop  the placing's result one part short (one placed part taken out before _one_more): the local question places
        it again
  lose  as drop, and every count after a question (its assign) leaves a high-priority ball out: the state before
        stays
  lose_once  only the first question's counts leave it out: the rows for that ball (its way, the parts that touch it) and the
        question again, the second answer kept
Prints one JSON line: {mode: the parts _caps_loop starts from, ...}.
    python -m Tools.KiCadDesignTools.tests.fanout_more.one_more <board dir>"""
import json, sys

from Tools.KiCadDesignTools.planning.fanout import data, model


def main():
    d = sys.argv[1]
    out = {}
    o_om, o_loop, o_assign, o_place = model._one_more, model._caps_loop, model.assign, model.place
    for mode in ("drop", "lose", "lose_once"):
        box = {"inside": False, "asked": 0}

        def om(P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, state, lane_pre=None):
            placed, pinfo, plan, chosen, held = state
            chosen = list(chosen)[:-1]                       # one part out: a type short
            B.cap_fix = model.cap_fix(C, chosen)
            box.update(inside=True, before=len(chosen))
            try:
                return o_om(P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, (placed, pinfo, plan, chosen, held),
                            lane_pre)
            finally:
                box["inside"] = False

        def place(*a, **k):
            box["asked"] += bool(k.get("one_more"))
            return o_place(*a, **k)

        def assign(*a, **k):
            r, i = o_assign(*a, **k)
            if box["inside"] and r is not None and (mode == "lose" and box["asked"] or mode == "lose_once" and box["asked"] == 1):
                n = sorted(x for x, v in r.items() if v and v.get("layer"))[0]     # (the counts after the extra part: one
                r = dict(r, **{n: {"site": None, "layer": None}})                  # ball less, nearby and full)
            return r, i

        def loop(P, B, share, limit, C, placed0, pinfo0, **st):
            box["after"] = len(st["chosen"])
            box["rec"] = [{k: r.get(k) for k in ("R", "round", "parts", "high_left", "rows")} for r in (getattr(B, "_one_more", None) or [])]
            box["record"] = model.one_more_record(getattr(B, "_one_more", None))     # issue 259: the product's form
            return o_loop(P, B, share, limit, C, placed0, pinfo0, **st)
        model._one_more, model._caps_loop, model.assign, model.place = om, loop, assign, place
        try:
            P = data.load(d)
            P.caps["one_more"] = True
            for ref, B in P.bgas.items():
                model.solve_bga(P, B, P.share["mode"], float(P.solve["time"]), False)
        finally:
            model._one_more, model._caps_loop, model.assign, model.place = o_om, o_loop, o_assign, o_place
        rc = box.get("record") or {}
        out[mode] = {"before": box.get("before"), "after": box.get("after"), "tries": len(box.get("rec") or []),
                     "record": {"rounds": rc.get("rounds"), "kept": rc.get("kept"), "gained": rc.get("gained"),
                                "why": [a["why"] for a in rc.get("asked") or []]}}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
