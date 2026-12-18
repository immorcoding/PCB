"""The "one more" half of the fanout_choose benchmark (check.py), issue 252 [caps] one_more with lanes = "choose": run in
the solver Python on the room board with one_more = true, the model patched from here: the placing's result one part
short (one placed part taken out before _one_more); the question must see the best-effort lanes as choices again
(B._lane_alts set while it is asked: J5 had them fixed as the first placing laid them, and the short part found no
room at any radius), and place the part again.
Prints one JSON line: {"before", "after", "lanes_as_choices"}.
    python -m Tools.KiCadDesignTools.tests.fanout_choose.one_more <board dir>"""
import json, sys

from Tools.KiCadDesignTools.planning.fanout import data, model


def main():
    d = sys.argv[1]
    box = {"choices": []}
    o_om, o_loop, o_place = model._one_more, model._caps_loop, model.place

    def om(P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, state, lane_pre=None):
        placed, pinfo, plan, chosen, held = state
        chosen = list(chosen)[:-1]
        B.cap_fix = model.cap_fix(C, chosen)
        box["before"] = len(chosen)
        return o_om(P, B, share, limit, t_cap, C, placed0, pinfo0, banned, want, lows, glim, (placed, pinfo, plan, chosen, held), lane_pre)

    def place(P, B, *a, **k):
        if k.get("one_more") is not None:
            box["choices"].append(getattr(B, "_lane_alts", None) is not None)
        return o_place(P, B, *a, **k)

    def loop(P, B, share, limit, C, placed0, pinfo0, **st):
        box["after"] = len(st["chosen"])
        return o_loop(P, B, share, limit, C, placed0, pinfo0, **st)
    model._one_more, model._caps_loop, model.place = om, loop, place
    try:
        P = data.load(d)
        P.caps["one_more"] = True
        for ref, B in P.bgas.items():
            model.solve_bga(P, B, P.share["mode"], float(P.solve["time"]), False)
    finally:
        model._one_more, model._caps_loop, model.place = o_om, o_loop, o_place
    print(json.dumps({"before": box.get("before"), "after": box.get("after"), "lanes_as_choices": box["choices"]}))


if __name__ == "__main__":
    main()
