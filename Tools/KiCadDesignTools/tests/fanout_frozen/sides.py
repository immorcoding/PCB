"""The cases of issue 299's side rule (model._sides: no track that moves changes sides of a frozen one), run by check.py;
data files in, fan_assign.json and the exit codes out. S (B2) is the high-priority signal; exits north only; row A and the
balls without a net are pads, nothing more. S's track, frozen after level 1, runs from its pad through (2, 1) to the rim at
(2, 0), between A2 and A3 (pulled there by its group's target). A ground via at (1, 2) shuts the way up between B1 and B2, so
the exit between A1 and A2 is free but can only be reached across S's track. All four gave another result before the rule
(0de0acc3: in brackets).
    count  LA, LB (C2, C3) on L1 only: one can leave, between A3 and A4; the count of level 3 says 1 (it said 2)
    via    LB on L1 or L4: both out, no path round (LA left, after a round that could not help it: it has L1 alone)
    end    LA alone, a ground via at (3, 2) too: from below the end of S's track through (2, 1) to its right and out between
           A3 and A4 (no other way); its target pulls it across S to the exit on the left. LA out (left: the point (2, 1) was closed)
    pair   the same with the pair LP_P / LP_N (C2, C3) at 0.8 pitch, where a unit fits between two pads: out as a unit
           (both left)
In all of them nothing crosses and the geometry step has no finding."""
import os

from Tools.KiCadDesignTools.planning.fanout import assign, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_caps.check import reserve

ROWS = "\nA -   -  -  -\nB -   S  -  -\nC GND %s %s %s\nD -   -  -  -\n"
PAIRS = '[pairs]\ndetect = true\n[[pairs.class]]\nname = "p"\nmatch = ["LP*"]\nwidth = 0.09\ngap = 0.09\n'


def fan(low, groups, taken, pitch):
    """low: the low-priority nets; groups: [(net pattern, layers, the column its target is at)]; taken: via sites kept for another net."""
    xy = lambda i, j: ((i - 2) * pitch, (j - 2) * pitch)
    group = lambda k, n, ls, i: ('[[group]]\nname = "g%d"\nbga = "U1"\nnets = ["%s"]\nlayers = %s\nsides = ["N"]\n'
                                 'target = [%.4f, -10]\n') % (k, n, ls, xy(i, 0)[0])
    return ('[solve]\ntime = 60\n[cost]\nlayer = { L4 = 1 }\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\nsides = ["N"]\n' +
            "".join(reserve("VB", xy(i, j)) for i, j in taken) + '[bga.U1.low]\nnets = [%s]\n' % ", ".join('"%s"' % n for n in low) +
            "".join(group(k, *g) for k, g in enumerate([("S", '["L1"]', 2)] + groups)))


def run(root, name, rows, text, pitch=syn.PITCH, board=syn.BOARD):
    d = syn.folder(root, name, rows, text, {}, board=board, pitch=pitch)
    code, prod, problems = assign.run(d, quiet=True, stages_dir="-")
    gc, gp, _ = geometry.run(d, quiet=True)
    return code, prod["bga"]["U1"], problems, [p["text"] for p in gp["bga"]["U1"]["problems"]]


def sides(root):
    """-> (what the cases say, the problems)."""
    said, bad = [], []
    west = [(1, 3), (0, 2), (0, 3)]                          # C1's ground via at (1, 2)
    east = [(3, 3), (4, 2), (4, 3)]                          # C4's at (3, 2)
    one = '["L1"]'
    cases = {"count": (ROWS % ("LA", "LB", "-"), ["LA", "LB"], [("LA", one, 3), ("LB", one, 3)], west),
             "via": (ROWS % ("LA", "LB", "-"), ["LA", "LB"], [("LA", one, 3), ("LB", '["L1", "L4"]', 3)], west),
             "end": (ROWS % ("LA", "-", "GND"), ["LA"], [("LA", one, 0)], west + east),
             "pair": (ROWS % ("LP_P", "LP_N", "GND"), ["LP_*"], [("LP_*", one, 0)], west + east)}
    for name, (rows, low, groups, taken) in cases.items():
        pitch = 0.8 if name == "pair" else syn.PITCH
        code, U, problems, drawn = run(root, "sides_" + name, rows, fan(low, groups, taken, pitch), pitch, syn.BOARD + (PAIRS if name == "pair" else ""))
        S, vias = U["balls"]["B2"], sorted(tuple(b["via"]["site"]) for b in U["balls"].values() if b.get("net") == "GND" and b.get("via"))
        lv, rounds = (U.get("levels") or {}).get("3") or {}, U.get("path_rounds") or []
        want = {"count": 1, "via": 0, "end": 0, "pair": 0}[name]
        if [list(q) for q in S["nodes"] or ()] != [[2, 1], [2, 0]] or vias != ([(1, 2), (3, 2)] if len(taken) > 3 else [(1, 2)]):
            bad.append("sides %s: S on %s, ground vias %s: the case asks nothing" % (name, S["nodes"], vias))
        if len(U["left"]) != want or lv.get("out") != lv.get("balls", 0) - want or rounds or problems or drawn or U["crossings"]:
            bad.append("sides %s: left %s (want %d), level 3's count %s of %s, path rounds %s, product check %s, geometry %s, crossings %s" % (
                name, U["left"], want, lv.get("out"), lv.get("balls"), [(r["round"], r["lost"]) for r in rounds], problems[:2], drawn[:2], U["crossings"]))
        if name == "pair" and [p["unit"] for p in U.get("pairs") or ()] != [True]:
            bad.append("sides pair: %s" % [(p["pair"], p["unit"], p.get("why")) for p in U.get("pairs") or ()])
        said.append("%s %d of %d out" % (name, lv.get("out", 0), lv.get("balls", 0)))
    return "sides: " + ", ".join(said), bad
