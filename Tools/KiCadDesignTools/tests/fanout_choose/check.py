"""Regression benchmark for issue 247 (stage 2 of issue 242, `[solve] lanes = "choose"`): the best-effort small
supplies' lanes chosen in level 2's placing model with the back-side parts (lanes.choices, model.place /
_place_lanes / _lane_parts, lanes.apply_choice) and giving way to a lost ball before a part (model._lanes_give).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_choose.check

   data     lanes = "choose" without levels = "three" refused, lane_choices = 0 refused, weight on a required entry
            refused (exit 2)
   room     a synthetic array (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 signal and the parts' side): VS a
            required small supply, W1 and W2 best-effort ones (0.2 on L4) inside the field, two 0201 parts on VA:
            with lanes = "choose" both laid (a layout taken, at class width all the way), both parts placed, every ball
            out, the product check clean; without the key no group has a choice
   back     issue 252, [solve] lanes_back = "count": a low-priority ball LX beside W1 ([bga.U1.low]): level 3 from
            the count's own assignment, the lanes put back with its number held: the same balls out and lanes laid as
            batch 1 (the key absent), the record's mode "back", its first question a lane full (a local one); with
            plane_move = "all" too exit 0 (the parts' row for a required lane: C1 stood on VS's lane before); the
            product's record lists no lane released (every one came back: the rebuilt record, not the old one)
   refill_high issue 252 (J7): the refill after level 3 laid U22's lane from (22, 17) while raw_high kept (22, 16);
            the cells rounds' level 3 put it back there and the product found no start angle: model._refill_to_high
            carries the refilled small supplies' sites into raw_high (others unchanged)
   one_more issue 252, [caps] one_more (one_more.py, patched from the test side): the placing one part short, the
            question asked with the best-effort lanes as choices again (J5: fixed as the first placing laid them, the
            short part had no room), the part placed again (1 -> 2)
   units.py (the solver's Python, through core.heavy):
   compete  the placing model's step (C) on a hand-built model (model._place_lanes): two parts, W1's only layout
            meets part P1 (a row "at most one"), W2's meets nothing: the parts' count held, W1 none, W2 laid; with
            P1 not wanted (its weight 0) W1 laid too
   layer    model._lane_parts on a hand-built candidate: a layout on the parts' layer through an edge the part closes
            gets a row with it, one on another layer or through another edge none
   yield2   issue 249 (lanes = "choose", the layouts kept): two lanes near the lost ball, only the farther one in its way:
            each tried alone in turn (thin, then released, undone when the ball stays out), only that one given up
            (fix 1: every near group released at once is counted first)
   yield3   issue 249 fix 1: a lost ball no lane holds: the near groups released at once, then those within twice the
            reach, two counts, nothing more tried, nothing released
   budget   issue 249 fix 1: model._lane_give_seconds (left out of the parts' back-off budget) with lanes = "choose" only
   choice   issue 251: the low-priority count's lanes' choice (model._lane_ind) on a hand-built model: a lane that blocks
            a low-priority pair released, one that blocks a ball only where it is at class width kept thin, the third full;
            the count first
   states   issue 251: model._lane_states / _states_now on a hand-built plan of two lanes (one released, one thin): the
            plan's free sites lose only what those lanes alone kept, a site the plan keeps for no lane stays
   handover issue 251 (4a): window.frozen_got refuses a relaid track's old way out of the box that comes back into it
            (through the window's new line); one that stays outside is taken
   yieldmodel._lanes_give with a hand-built plan: a best-effort lane near a lost ball, the ball back only with the
            lane gone: thinned first (not enough), then released (`at_once`), the ball named; a required lane never
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = """
A S1  S2  S3  S4  S5  S6  S7
B S8  VA  GND VA  GND VA  S9
C S10 GND VS  W1  GND VA  S11
D S12 VA  GND W2  GND GND S13
E S14 S15 S16 S17 S18 S19 S20
"""
ROWS_BACK = """
A S1  S2  S3  S4  S5  S6  S7
B S8  VA  GND VA  GND VA  S9
C S10 GND VS  W1  LX  VA  S11
D S12 VA  GND W2  GND GND S13
E S14 S15 S16 S17 S18 S19 S20
"""
PARTS = {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}
WS = ["W1", "W2"]
BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = %s' % json.dumps(["VA", "VB", "VS"] + WS))


def fan(solve, weight=""):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\nlevels = "three"\n%s[caps]\nsolve = "count"\n'
            '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[bga.U1.track]]\nnets = ["VS"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\n%s'
            '[[bga.U1.track]]\nnets = %s\nlayers = ["L4"]\nwidth = 0.2\n'
            '[[bga.U1.cap]]\nrefs = %s\n') % (solve, weight, json.dumps(WS), json.dumps(sorted(PARTS)))


def room(root, bad):
    for name, solve, w in (("no three", 'lanes = "choose"\n', ""), ("choices 0", 'lanes = "choose"\nlane_choices = 0\n', ""),
                           ("weight on must", 'lanes = "choose"\n', "weight = 2.0\n")):
        text = fan(solve, w)
        if name == "no three":
            text = text.replace('levels = "three"\n', "")
        try:
            data.load(syn.folder(root, "e_" + name.replace(" ", "_"), ROWS, text, PARTS, board=BOARD))
            bad.append("data: %s accepted" % name)
        except data.FanError:
            pass
    got = {}
    for mode, solve in (("absent", ""), ("choose", 'lanes = "choose"\n')):
        d = syn.folder(root, mode, ROWS, fan(solve), PARTS, board=BOARD)
        code, prod, problems = assign.run(d, quiet=True)
        U = prod["bga"]["U1"]
        R = ((U.get("small_first") or {}).get("level") or {}).get("lanes") or {}
        got[mode] = {"code": code, "problems": problems, "out": U["totals"]["out"], "left": list(U["left"]),
                     "parts": (U.get("capacitors") or {}).get("totals", {}).get("placed"),
                     "groups": {"+".join(g["balls"]): g for g in R.get("groups", [])}}
    a, c = got["absent"], got["choose"]
    if any("choice" in g for g in a["groups"].values()):
        bad.append("room absent: a group with a choice")
    if c["code"] != 0 or c["problems"]:
        bad.append("room choose: exit %d %s" % (c["code"], c["problems"][:3]))
    laid = {g: x for g, x in c["groups"].items() if x.get("choice") is not None}
    if set(laid) != {"C4", "D4"} or not all(all(ln["wide"]) for x in laid.values() for ln in x["lanes"]):
        bad.append("room: laid %s" % {g: (x.get("choice"), [ln["wide"] for ln in x["lanes"]]) for g, x in c["groups"].items()})
    if c["parts"] != 2 or c["left"] or c["out"] != a["out"]:
        bad.append("room: parts %s, out %s, left %s (without the key out %s)" % (c["parts"], c["out"], c["left"], a["out"]))
    return {g: x["lanes"][0]["layer"] + " " + ",".join(map(str, x["lanes"][0]["site"])) for g, x in laid.items()}


def back(root, bad):
    """issue 252, [solve] lanes_back = "count": a low-priority ball LX (C5, [bga.U1.low]) beside W1: level 3 from the
    count's own assignment, the lanes put back with its number held; the same balls out as batch 1 (the key absent), the
    lanes laid as there, the record's mode "back" and its first question a lane full."""
    got = {}
    for mode, solve in (("batch", 'lanes = "choose"\n'), ("back", 'lanes = "choose"\nlanes_back = "count"\n'),
                        ("plane", 'lanes = "choose"\nlanes_back = "count"\nplane_move = "all"\n')):
        text = fan(solve) + '[bga.U1.low]\nnets = ["LX"]\n'
        d = syn.folder(root, "back_" + mode, ROWS_BACK, text, PARTS, board=BOARD)
        code, prod, problems = assign.run(d, quiet=True)
        U = prod["bga"]["U1"]
        R = ((U.get("small_first") or {}).get("level") or {}).get("lanes") or {}
        rs = (R.get("low_restore") or [{}])[-1]
        got[mode] = {"code": code, "problems": problems[:3], "out": U["totals"]["out"], "left": sorted(U["left"]),
                     "low": (U.get("solve") or {}).get("low", {}).get("out"),
                     "laid": sorted("+".join(g["balls"]) for g in R.get("groups", []) if g.get("choice") is not None
                                    and all(all(ln["wide"]) for ln in g["lanes"])),
                     "mode": rs.get("mode"), "first": ((rs.get("tries") or [{}])[0]).get("what"),
                     "released": sorted("+".join(r_["balls"]) for r_ in R.get("released") or [])}
    a, b = got["batch"], got["back"]
    if b["code"] != 0 or (b["out"], b["left"], b["low"], b["laid"]) != (a["out"], a["left"], a["low"], a["laid"]):
        bad.append("back: %s against batch 1 %s" % (b, a))
    if b["low"] != 1 or b["mode"] != "back" or " full" not in str(b["first"] or ""):
        bad.append("back: low %s, mode %s, first question %s" % (b["low"], b["mode"], b["first"]))
    if b["released"] or got["plane"]["released"]:            # (issue 252: the record the product holds is the plan's
        bad.append("back: released in the record %s / %s, every lane put back" % (b["released"], got["plane"]["released"]))
    c = got["plane"]                                         # (issue 252: with plane_move the parts stood on VS's
    if c["code"] != 0 or c["problems"] or c["low"] != 1:     # required lane before the row for required lanes)
        bad.append("back with plane_move: exit %s %s, low %s" % (c["code"], c["problems"], c["low"]))
    return got


def one_more(root, bad):
    """issue 252, [caps] one_more with lanes = "choose" (one_more.py in the solver's Python, patched from there): the room
    board's placing one part short; the question sees the lanes as choices and places the part again."""
    import subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    d = syn.folder(root, "one_more", ROWS, fan('lanes = "choose"\n').replace('[caps]\n', '[caps]\none_more = true\n'), PARTS, board=BOARD)
    r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_choose.one_more", d], cwd=paths.REPO,
                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    txt = heavy.decode(r.stdout or b"")
    try:
        y = json.loads(txt.strip().splitlines()[-1])
    except Exception:
        bad.append("one more: no result %s" % txt[-600:])
        return None
    if y.get("before") != 1 or y.get("after") != 2 or not y.get("lanes_as_choices") or not all(y["lanes_as_choices"]):
        bad.append("one more: %s" % y)
    return y


def units(bad):
    """units.py in the solver's Python through core.heavy (compete, layer, yield)."""
    import subprocess
    from Tools.KiCadDesignTools.core import heavy, paths
    r = None
    for _ in range(40):
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_choose.units"], cwd=paths.REPO,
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
    root = tempfile.mkdtemp(prefix="fanchoose_")
    bad = []
    try:
        laid = room(root, bad)
        bk = back(root, bad)
        om = one_more(root, bad)
        y = units(bad)
        if bad:
            print("FAIL fanout_choose: " + "; ".join(bad))
            return 1
        print("OK fanout_choose: data refused (no three, lane_choices 0, weight on must); room: W1, W2 laid at 0.2 all the way "
              "(%s), both parts, every ball out, no choice without the key; compete: parts held, W1 none, W2 laid (%s), P1 not "
              "wanted: both laid; layer: %d row (the part and the layout through its edge); yield: thinned (not back), then "
              "released, Q1 back, the required lane kept (%d counts); yield2 (issue 249, one by one): %s; yield3 (no lane holds "
              "it): %d counts; budget: %s; choice (issue 251): %s; states: %s; handover: %s; lanes_back (issue 252): %s; one more: %s" % (", ".join("%s %s" % kv for kv in sorted(laid.items())),
                                              y["compete"]["parts"], y["layer"], len(y["yield"]),
                                              ", ".join("%s %s %s" % (t[0], "+".join(t[1]), "back" if t[2] else "no") for t in y["yield2"]["trail"]),
                                              y["yield3"]["counts"], y["budget"], y["choice"]["state"], y["states"]["now"],
                                              {k: v[:7] for k, v in y["handover"].items()},
                                              {m: (x["low"], x["laid"], x["mode"], x["first"]) for m, x in bk.items()}, om))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
