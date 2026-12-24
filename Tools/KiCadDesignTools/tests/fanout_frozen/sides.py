"""The cases of issue 299's side rule (model._sides: no track that moves changes sides of a frozen one), run by check.py;
data files in, fan_assign.json and the exit codes out. The pair D (C2 / C3, 0.8 pitch, where a unit fits between two pads)
is locked after level 1: from (2, 2) straight north through (2, 1) to the rim at (2, 0). Q (B1) stands west of it, exits
north only, the two west of the pair shut by ground vias at (0, 0) and (1, 0); its group's target pulls it east, straight
across the pair (the strip counts alone have room for that). The other balls without a net are pads, nothing more.
    round   Q, low priority, on L1 only: round the start of the pair, below C2 and C3, and out east of it
    high    the same with Q a high-priority signal, level 1's own (it is not locked, its track is laid again in the end)
    via     ground vias at (2, 3) and (2, 4) shut the way round; Q on L1 or L4: down a via and out
    in      the same, Q on L1 only: no way out, and level 3's count itself says so (no round of the paths)
    pair    round with the pair LP (C1 / D1) in Q's place: out as a unit
In all of them D is a unit where level 1 laid it, nothing crosses and the geometry step has no finding."""
from Tools.KiCadDesignTools.planning.fanout import assign, geometry
from Tools.KiCadDesignTools.tests.fanout_caps import syn
from Tools.KiCadDesignTools.tests.fanout_caps.check import reserve

ROWS = "\nA GND GND -  -  -\nB %s -   -   -  -\nC %s D_P D_N -  -\nD %s %s -  -\nE - - - - -\n"
BOARD = syn.BOARD + '[pairs]\ndetect = true\n[[pairs.class]]\nname = "p"\nmatch = ["LP*", "D_*"]\nwidth = 0.09\ngap = 0.09\n'
PITCH = 0.8


def fan(who, layers, low, taken):
    """who: the net pattern that wants across, on `layers`; taken: via sites kept for another net."""
    xy = lambda i, j: ((i - 2.5) * PITCH, (j - 2.5) * PITCH)
    group = lambda k, n, ls, i: ('[[group]]\nname = "g%d"\nbga = "U1"\nnets = ["%s"]\nlayers = %s\nsides = ["N"]\n'
                                 'target = [%.4f, -10]\n') % (k, n, ls, xy(i, 0)[0])
    return ('[solve]\ntime = 60\n[cost]\nlayer = { L4 = 1 }\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\nsides = ["N"]\n' +
            "".join(reserve("VB", xy(i, j)) for i, j in taken) + ('[bga.U1.low]\nnets = ["%s"]\n' % who if low else "") +
            group(0, "D_*", '["L1"]', 2) + group(1, who, layers, 4))


def sides(root):
    """-> (what the cases say, the problems)."""
    said, bad = [], []
    one, two = '["L1"]', '["L1", "L4"]'
    west = [(0, 1), (1, 1), (2, 0), (2, 1)]                  # A1's ground via at (0, 0), A2's at (1, 0)
    south = [(1, 3), (1, 4), (3, 3), (3, 4)]                 # D2's at (2, 3), D3's at (2, 4)
    shut = {(0, 0), (1, 0)}
    cases = {"round": (("Q", "-", "-", "- -"), "Q", one, True, west), "high": (("Q", "-", "-", "- -"), "Q", one, False, west),
             "via": (("Q", "-", "-", "GND GND"), "Q", two, True, west + south), "in": (("Q", "-", "-", "GND GND"), "Q", one, True, west + south),
             "pair": (("-", "LP_P", "LP_N", "- -"), "LP_*", one, True, west)}
    for name, (cells, who, layers, low, taken) in cases.items():
        d = syn.folder(root, "sides_" + name, ROWS % cells, fan(who, layers, low, taken), {}, board=BOARD, pitch=PITCH)
        code, prod, problems = assign.run(d, quiet=True, stages_dir="-")
        gc, gp, _ = geometry.run(d, quiet=True)
        U, drawn = prod["bga"]["U1"], [p["text"] for p in gp["bga"]["U1"]["problems"]]
        run = [[list(q) for q in U["balls"][n]["nodes"] or ()] for n in ("C2", "C3")]
        vias = {tuple(b["via"]["site"]) for b in U["balls"].values() if b.get("net") == "GND" and b.get("via")}
        mine = [n for n, b in U["balls"].items() if (b.get("net") or "").startswith(who.rstrip("*"))]
        unit = {r["pair"]: r["unit"] for r in U.get("pairs") or ()}
        rounds, want = U.get("path_rounds") or [], mine if name == "in" else []
        if any(r[-3:] != [[2, 2], [2, 1], [2, 0]] for r in run) or sorted(U.get("frozen", {}).get("balls", {})) != ["C2", "C3"] \
                or vias != shut | ({(2, 3), (2, 4)} if len(taken) > 4 else set()):
            bad.append("sides %s: D on %s, frozen %s, ground vias %s: the case asks nothing" % (name, run, U.get("frozen"), sorted(vias)))
        if U["left"] != want or rounds or problems or drawn or U["crossings"] or not all(unit.values()):
            bad.append("sides %s: left %s (want %s), level 3 %s, path rounds %s, product check %s, geometry %s, crossings %s, units %s" % (
                name, U["left"], want, {k: ((U.get("levels") or {}).get("3") or {}).get(k) for k in ("balls", "out")},
                [(r["round"], r["lost"]) for r in rounds], problems[:2], drawn[:2], U["crossings"], unit))
        if name == "in" and U["levels"]["3"]["out"]:
            bad.append("sides in: level 3's count has it out")
        lay = {U["balls"][n]["layer"] for n in mine}
        if lay != ({"L4"} if name == "via" else {None} if name == "in" else {"L1"}):
            bad.append("sides %s: %s on %s" % (name, mine, lay))
        said.append("%s %s" % (name, " / ".join(str(x) for x in sorted(lay, key=str))))
    return "sides: " + ", ".join(said), bad
