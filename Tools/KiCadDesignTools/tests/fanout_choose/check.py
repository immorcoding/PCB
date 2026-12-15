"""Regression benchmark for issue 247 (stage 2 of issue 242, `[solve] lanes = "choose"`): the best-effort small
supplies' lanes chosen in level 2's placing model with the back-side parts (lanes.choices, model.place / _place_lanes,
lanes.apply_choice) and giving way to a lost ball before a part.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_choose.check

Synthetic arrays (tests/fanout_caps/syn.py, pitch 0.65; L1 the pads, L4 signal and the parts' side, the back), every
case with levels = "three", small_first = "lanes", one required small supply VS (0.2 on L4) and best-effort ones W1, W2
(0.2 on L4); each case solved with lanes = "choose" and without the key:
   data     lanes = "choose" without levels = "three" refused, lane_choices = 0 refused, weight on a required entry
            refused (exit 2)
   room     W1 and W2 each with a row of their own: both laid (a layout taken, at class width all the way), every part
            placed, every ball out, as many parts as without the key; without the key no group has a choice
   compete  W1's every layout needs the sites or the L4 edges of the only places the parts C1, C2 can stand: the parts
            are placed (as many as without the key), W1 not (choice none), W2 laid
   yield    W1's lane takes the lattice points the low-priority ball Q1 needs: the lane gives way (released for Q1),
            Q1 out, the part placed as without the key
Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import assign, data
from Tools.KiCadDesignTools.tests.fanout_caps import syn

CASES = {
    "room": ("""
A S1 S2  S3  S4  S5  S6
B S7 VA  GND VA  GND W1
C S8 GND VS  GND VA  S9
D S10 W2 S11 S12 S13 S14
""", {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND")}, ["W1", "W2"], []),
    "compete": ("""
A S1 S2  S3  S4  S5  S6  S7
B S8 GND VA  W1  GND VA  S9
C S10 VA GND VS  VA  GND S11
D S12 S13 S14 S15 S16 S17 S18
""", {"C1": ("0201", "VA", "GND"), "C2": ("0201", "VA", "GND"), "C3": ("0201", "VA", "GND"), "C4": ("0201", "VA", "GND")},
        ["W1"], []),
    "yield": ("""
A S1 S2  S3  S4  S5  S6
B S7 GND VA  W1  Q1  S8
C S9 VA  GND VS  GND S10
D S11 S12 Q2 S13 S14 S15
""", {"C1": ("0201", "VA", "GND")}, ["W1"], ["Q1", "Q2"]),
}


def fan(solve, ws, qs, refs, weight=""):
    return ('[solve]\ntime = 60\nsmall_first = "lanes"\nlevels = "three"\n%s[caps]\nsolve = "count"\n'
            '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[bga.U1.track]]\nnets = ["VS"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\n%s'
            '[[bga.U1.track]]\nnets = %s\nlayers = ["L4"]\nwidth = 0.2\n'
            '%s[[bga.U1.cap]]\nrefs = %s\n') % (solve, weight, json.dumps(ws),
                                                 ('[bga.U1.low]\nnets = %s\n' % json.dumps(qs)) if qs else "", json.dumps(refs))


def board(ws):
    return syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = %s' % json.dumps(["VA", "VB", "VS"] + ws))


def summary(prod):
    U = prod["bga"]["U1"]
    lv = (U.get("small_first") or {}).get("level") or {}
    R = lv.get("lanes") or {}
    groups = {"+".join(g["balls"]): g for g in R.get("groups", [])}
    return {"out": U["totals"]["out"], "left": list(U["left"]), "parts": (U.get("capacitors") or {}).get("totals", {}).get("placed"),
            "groups": groups, "released": R.get("released", []), "low": U["totals"].get("low_out")}


def main():
    root = tempfile.mkdtemp(prefix="fanchoose_")
    bad, notes = [], []
    try:
        rows, parts, ws, qs = CASES["room"]
        for name, solve, w in (("no three", 'lanes = "choose"\n', ""), ("choices 0", 'lanes = "choose"\nlane_choices = 0\n', ""),
                               ("weight on must", 'lanes = "choose"\n', "weight = 2.0\n")):
            text = fan(solve, ws, qs, sorted(parts), w)
            if name == "no three":
                text = text.replace('levels = "three"\n', "")
            try:
                data.load(syn.folder(root, "e_" + name.replace(" ", "_"), rows, text, parts, board=board(ws)))
                bad.append("data: %s accepted" % name)
            except data.FanError:
                pass
        got = {}
        for case, (rows, parts, ws, qs) in CASES.items():
            for mode, solve in (("absent", ""), ("choose", 'lanes = "choose"\n')):
                d = syn.folder(root, "%s_%s" % (case, mode), rows, fan(solve, ws, qs, sorted(parts)), parts, board=board(ws))
                code, prod, problems = assign.run(d, quiet=True)
                if code != 0 or problems:
                    bad.append("%s %s: exit %d %s" % (case, mode, code, problems[:3]))
                got[case, mode] = summary(prod)
        ch = lambda case, g: (got[case, "choose"]["groups"].get(g) or {}).get("choice")
        wide = lambda case, g: all(all(ln["wide"]) for ln in (got[case, "choose"]["groups"].get(g) or {}).get("lanes", [])) \
            and bool((got[case, "choose"]["groups"].get(g) or {}).get("lanes"))
        # room
        r0, r1 = got["room", "absent"], got["room", "choose"]
        if any("choice" in g for g in r0["groups"].values()):
            bad.append("room absent: a group with a choice")
        if not (ch("room", "B6") is not None and ch("room", "D2") is not None and wide("room", "B6") and wide("room", "D2")):
            bad.append("room: W1 / W2 not both laid at class width (%s)" % {g: (x.get("choice"), [ln["wide"] for ln in x["lanes"]])
                                                                             for g, x in r1["groups"].items()})
        if r1["parts"] != r0["parts"] or r1["left"] or r1["out"] != r0["out"]:
            bad.append("room: parts %s / out %s / left %s, without the key %s / %s" % (r1["parts"], r1["out"], r1["left"], r0["parts"], r0["out"]))
        # compete
        c0, c1 = got["compete", "absent"], got["compete", "choose"]
        if c1["parts"] != c0["parts"] or c1["out"] != c0["out"]:
            bad.append("compete: parts %s / out %s, without the key %s / %s" % (c1["parts"], c1["out"], c0["parts"], c0["out"]))
        if ch("compete", "B4") is not None:
            bad.append("compete: W1 laid (%s)" % c1["groups"].get("B4"))
        # yield
        y0, y1 = got["yield", "absent"], got["yield", "choose"]
        if y1["parts"] != y0["parts"] or y1["out"] != y0["out"] or y1["left"]:
            bad.append("yield: parts %s / out %s / left %s, without the key %s / %s" % (y1["parts"], y1["out"], y1["left"], y0["parts"], y0["out"]))
        gy = y1["groups"].get("B4") or {}
        if gy.get("choice") is None or not gy.get("released"):
            bad.append("yield: W1 not laid and given way (%s, released %s)" % (gy.get("choice"), y1["released"]))
        if bad:
            print("FAIL fanout_choose: " + "; ".join(bad))
            return 1
        print("OK fanout_choose: data refused (no three, lane_choices 0, weight on must); room: W1, W2 laid at 0.2 all the way, "
              "parts %s as without the key; compete: parts %s as without the key, W1 none, the parts' places kept; yield: W1 laid, "
              "given way for %s, out %s as without the key" % (r1["parts"], c1["parts"], ", ".join(x["balls"][0] if False else "+".join(x["by"]) for x in y1["released"]), y1["out"]))
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
