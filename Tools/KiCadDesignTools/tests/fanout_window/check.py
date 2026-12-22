"""Regression benchmark for the small supplies' windows of the BGA fan-out (issue 235, planning.fanout.window): the
window model on a hand-made state, one best-effort small supply whose strips have vias on both sides.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.fanout_window.check

Synthetic array (tests/fanout_caps/syn.py: pitch 0.65, via 0.30 / 0.15, hole to copper 0.2: a 0.2 track passes a strip
between two via sites only with one of them free): seven columns, rows A (GND x 6, then an empty
position), B (VA at B1, empty positions east of it), C (GND x 6, empty), D and E (balls without a net), F (signals
S1, S2); VA a best-effort [[track]] 0.2 on L4 leaving east. The
hand-made state: A_k's via at its south-east corner (k, 1), C_k's at its north-east corner (k, 2), so that every
strip of VA's row has a via on both sides; VA on its south-west corner site (0, 2), its path along row B to the east
rim; S1 / S2 on the field's bottom edge, their tracks up and east along the lattice rows of C and D (they start below
the window, rows B to D, so their paths there stay as they are and VA has no other row). The model solved in the
solver Python (case.py, through core.heavy):
   (issue 259: the variants "B" / "A" went, with their cases: current (the state breaks no row in B / A; under "C"
   this state breaks 18 `cross` rows of issue 258's lines), B (the plane vias in the window free), A (fixed))
   frozen   (step 8) the window's paths as solved and everything outside as it was (frozen_got): VA laid
            and its path after the hand-over the window's own; S1 / S2 keep their way up to the window and enter
            where they did (their part inside laid again, a flow of their class), each ball still has a path
Pair case (issue 235 step 8, the paths step's pair rule in the window model): the same array's columns, rows A (no
net), B (X_P at B1, X_N at B3: a [[pairs.group]] pair), C (S1 at C1), D and E (no net); X_P's track from its via
(1, 2) east along row B, X_N's from (3, 2) up to row B at (3, 1), where the two meet (a unit); S1's along row D. Variant "C":
   current  the model built on the state, S1's track through X_N's lone stretch evaluated in it breaks the window
            model's `pairblock` rows (before step 8 it broke none: the model let a new track through a kept unit's
            lone stretch or meeting point, which the paths step then could not lay; the RK3568 layer trial's
            window 1; a point another track passes already stays shared)
   solve    no other track of the window at the kept pair's lone stretches and meeting point (or at the start point
            of the pair laid again)
Shared via case (issue 235 step 8): rows A, D, E no net, B (VA at B1 as above), C (VM at C1 and C2, a must [[track]]
0.2 on L4 with join = "ball"); the hand-made state: VA on site (0, 2) along row B, VM's lane from site (1, 2) (both
balls on that one via, the south flank of VA's first step) down to row D and east. Variant "C":
   shared   the window (rows B to D) solves: the site holds one via of VM, not two (before step 8 the site variable
            summed the balls on it, VM's free lead and its partner's fixed via made 2 against a 0 / 1 variable, and the
            window had no solution: RK3568 full run, V17 / V18, window 4)
Layers case (issue 235 step 8, [[track]] prefer): the main array, VA's entry layers = ["L4", "L3"], prefer = "L4":
   layers   the assignment has VA on L4 only, the window all its layers; VA laid at 0.2 on one
            of them (before issue 259, variant "A" with the plane vias fixed forced L3; "C" moves them and keeps L4)
One-ball case (issue 240): rows B (VA at B1 and B2, a best-effort [[track]] 0.2 on L4 without a join, [share] never),
A, C to E no net; the hand-made state: both VA balls on their common corner site (1, 2), B1's track along row C, B2's
along row B. Variant "C":
   state    it breaks the window model's `one_ball` rows (before: none; the site rows count one via per net, so two
            balls of one net on one site passed: RK3568 full run, Y14 / Y15 on (14, 20), the product check failed)
   solve    B2 held to (1, 2), B1 to (1, 2) or (1, 1): B1 on (1, 1), B2 on (1, 2) (before: both on (1, 2))
Product-layers case (issue 240, the product check): tests/fanout_prefer's array and entry (VS at C1, layers = ["L4",
"L3"], prefer = "L4"), the assignment's product with VS moved to L3 and not a fixed small supply (a line a window
released, not laid): with a kept window that lists it the check accepts L3 (before: "leaves on L3, allowed ['L4']",
RK3568 full runs, W19, W14, P9); in a window not kept, or with no window, it does not
Issue 258 (its lines rule since issue 259 always with small_window = "C"):
   cross         window._cross_rows on four flow variables at one point: two classes W-E against N-S keep one flow
                 (one row), W-N against E-S both (no row), two released lines of one net (GND) both
   blockers      VA's way to the east rim on the main hand-made state: clear along lattice row 0 (8 pitches; the
                 window's rows 1 to 3 have no room), with a lane on row 0 the way along row 2 past S1's track ("ball
                 F1"), without the tracks 7 pitches clear; retry_trial: a lane laid before the windows only widens the
                 box, a lane a window laid is a line again (unlaid first), a holder not laid a line with its own box
   leave_return  rows A, C to E no net, B (S1 at B1, a signal leaving east), its path along lattice row 2, down to
                 row 4 for columns 2 to 4 and back, the box rows 1 to 3: grow_box grows it to row 4 (GROW = 0: the
                 stretch stays outside); in the box as given the stretch is kept as it was and the hand-over balances,
                 in the grown box S1 is laid again inside it (issue 259: the case with the rule off, where the
                 hand-over failed as the RK3568 R3 window at (20, 13), went with small_window_lines)
   frozen_signals  (issue 299) level 1's frozen signals: no via moves to a site beside a frozen bend, and a strip on a
                 layer where only a frozen track runs keeps that track's room (before, the window knew neither)
   jog           (geometry step) tests/fanout_small's three rows, VS at B1 leaving east thin between two vias and then
                 beside one via, min_seg_k 1.0: without windows the width change on the straight leaves a 0.0709 mm 45
                 degree jog (`short`, even narrow); with small_window = "C" the thin stretch runs on to the end of the
                 straight (no finding)
Issue 272 / 288:
   keep rule     window.keep_why (issue 288: the field-thin rule) on hand-made measures: a window whose way is shorter
                 and less thin (the field's length at 0.2 falls, its thin length falls) is kept (issue 258's rule
                 refused it), as is the thin length equal with more 0.2; more thin (also with more 0.2), the thin length
                 equal without more 0.2, a ball lost, a finding of a new kind or a lower must share is refused
   trial key     window.trial_key (issue 288, a refused retry not solved again) on a hand-made state: the same
                 inputs and a via moved outside the box give the same key; a via or a path moved inside the box, the
                 thin start, a laid lane moved or a part's via added there give another
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = ("\nA GND GND GND GND GND GND .\nB VA . . . . . .\nC GND GND GND GND GND GND .\nD - - - - - - -\nE - - - - - - -\n"
        "F S1 S2 - - - - -\n")
FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
       '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
       '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "S1", "S2"]\nsides = ["E"]\n')
LAYERS_FAN = FAN.replace(
    '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\n', '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4", "L3"]\nprefer = "L4"\n')
PAIR_ROWS = "\nA - - - - - - -\nB X_P - X_N - - - -\nC S1 - - - - - -\nD - - - - - - -\nE - - - - - - -\n"
PAIR_FAN = ('[solve]\ntime = 60\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["X_P", "X_N", "S1"]\nsides = ["E"]\n')
PAIR_BOARD = syn.BOARD + '[[pairs.group]]\nname = "x"\nbases = ["X"]\n'
SHARED_ROWS = "\nA - - - - - - -\nB VA . . . . . .\nC VM VM - - - - -\nD - - - - - - -\nE - - - - - - -\n"
SHARED_FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
              '[[bga.U1.track]]\nnets = ["VM"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\njoin = "ball"\nown_via = 1\n'
              '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
              '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "VM"]\nsides = ["E"]\n')
SHARED_BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VM"]')
L3_BOARD = syn.BOARD.replace('roles = ["signal", "ground", "power", "signal"]', 'roles = ["signal", "ground", "signal", "signal"]')
LR_ROWS = "\nA - - - - - - -\nB S1 - - - - - -\nC - - - - - - -\nD - - - - - - -\nE - - - - - - -\n"
LR_FAN = ('[solve]\ntime = 60\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
          '[[group]]\nname = "s"\nbga = "U1"\nnets = ["S1"]\nsides = ["E"]\n')
ONE_ROWS ="\nA - - - - - - -\nB VA VA - - - - -\nC - - - - - - -\nD - - - - - - -\nE - - - - - - -\n"
ONE_FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "C"\n[share]\nmode = "never"\n'
           '[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
           '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
           '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA"]\nsides = ["E"]\n')


def product_layers(root):
    """Issue 240, the product check on a window's line (tests/fanout_prefer's array and entry, layers = ["L4", "L3"],
    prefer = "L4"): the assignment's product with VS (C1) moved to L3 as a kept window would leave a line it released
    (not laid, so not a fixed small supply) -> {case: the check's "leaves on" findings}."""
    import copy
    from Tools.KiCadDesignTools.planning.fanout import data, product
    from Tools.KiCadDesignTools.tests.fanout_prefer import check as pref
    d = syn.folder(root, "c", pref.ROWS, pref.fan('["L4", "L3"]', '"L4"'), {}, board=pref.BOARD)
    code, prod, problems = assign.run(d, quiet=True)
    P = data.load(d)
    out = {"assign": [code, problems]}
    for name, kept in (("kept window", True), ("window not kept", False), ("no window", None)):
        pr = copy.deepcopy(prod)
        U = pr["bga"]["U1"]
        U["balls"]["C1"]["layer"] = "L3"
        U["balls"]["C1"]["small"]["fixed"] = False
        if kept is not None:
            U["small_window"] = {"variant": "C", "windows": [{"window": 0, "side": "E", "lines": ["C1"], "kept": kept}]}
        out[name] = [p for p in product.verify(P, pr) if "leaves on" in p]
    return out


def keep_rule():
    """Issue 288: window.keep_why (the field-thin rule) on hand-made measures (no array, no solver). The state: W19 4.10
    of 9.0 mm at 0.2, 4.9 mm thin; U22 and X at 0.2 all the way. "shorter": W19's way shorter (4.3 mm in the field,
    3.31 at 0.2, 1.0 thin): the field's 0.2 falls (24.10 -> 23.31 mm), its thin length falls (4.9 -> 1.0): kept.
    "thicker": W19 more 0.2 (5.0) and more thin (5.5); "equal up": the thin length as it was, W19 0.4 mm more 0.2;
    "equal": nothing changes; "lost", "finding", "must": the shorter way with a ball lost, a finding of a new kind,
    the must lanes' share lower. -> {case: why or None}."""
    from Tools.KiCadDesignTools.planning.fanout import window as w_
    m1 = {"at02": {"W19": 4.10, "U22": 6.0, "X": 14.0}, "field": {"W19": 9.0, "U22": 6.0, "X": 14.0},
          "thin": {"W19": {"0.09": 4.9}, "U22": {}, "X": {}}, "lost": [], "pairs": 5, "low_out": 10, "findings": 1,
          "not_drawn": 0, "problems": [["short", "a segment", [1.0, 1.0]]], "must_share": 1.0}

    def m(at02=None, field=None, thin=None, **kw):
        m2 = json.loads(json.dumps(m1))
        m2["at02"].update(at02 or {})
        m2["field"].update(field or {})
        m2["thin"].update({n: {"0.09": v} for n, v in (thin or {}).items()})
        m2.update(kw)
        return m2
    short = dict(at02={"W19": 3.31}, field={"W19": 4.3}, thin={"W19": 1.0})
    cases = {"shorter": (m(**short), []), "thicker": (m(at02={"W19": 5.0}, thin={"W19": 5.5}), []),
             "equal up": (m(at02={"W19": 4.5}, field={"W19": 9.4}), []), "equal": (m(), []),
             "lost": (m(lost=["V12"], **short), []),
             "finding": (m(findings=2, problems=m1["problems"] + [["cross", "two tracks", [3.0, 3.0]]], **short),
                         [["cross", "two tracks", [3.0, 3.0]]]),
             "must": (m(must_share=0.98, **short), [])}
    return {k: w_.keep_why(m1, m2, new_f) for k, (m2, new_f) in cases.items()}


def trial_key():
    """Issue 288: window.trial_key on a hand-made state (no array, no solver): box [2, 7, 0, 3] of a 7 x 5 field, a
    line VA leaving east along row 1, a via of S1 at (3, 2) inside, one of S2 at (0, 4) outside, a laid lane VL along
    row 3, a part's via (5, 1). -> {case: the key equals the base's}."""
    import copy, types
    from Tools.KiCadDesignTools.planning.fanout import window as w_
    B = types.SimpleNamespace(ncol=7, nrow=5, pad_layer="L1",
                              _small={"balls": {"VL": {"layer": "L4", "nodes": [[c, 3] for c in range(2, 8)]}}, "nodes": {}},
                              cap_fix={"must": {((5, 1), "GND")}, "closed": {}, "blocked": set()})
    raw = {"VA": {"site": [2, 1], "layer": "L4"}, "S1": {"site": [3, 2], "layer": "L4"}, "S2": {"site": [0, 4], "layer": "L4"}}
    dec = {"VA": {"layer": "L4", "nodes": [[c, 1] for c in range(2, 8)]},
           "S1": {"layer": "L4", "nodes": [[3, 2], [4, 2], [5, 2], [6, 2], [7, 2]]},
           "S2": {"layer": "L4", "nodes": [[0, 4], [0, 5]]}}
    base = dict(B=B, raw=raw, dec=dec, lines=["VA"], box=[2, 7, 0, 3], thin=False, force=("VA",), unlay=[])
    key = lambda **kw: w_.trial_key(**dict(copy.deepcopy(base), **kw))
    k0 = key()
    out = {"same": key() == k0}
    r_ = copy.deepcopy(raw)
    r_["S2"]["site"] = [0, 5]
    out["via outside moved"] = key(raw=r_) == k0
    r_ = copy.deepcopy(raw)
    r_["S1"]["site"] = [4, 2]
    out["via inside moved"] = key(raw=r_) == k0
    d_ = copy.deepcopy(dec)
    d_["S1"]["nodes"] = [[3, 2], [3, 3], [4, 3], [5, 2], [6, 2], [7, 2]]
    out["path inside changed"] = key(dec=d_) == k0
    out["thin"] = key(thin=True) == k0
    B2 = copy.deepcopy(B)
    B2._small["balls"]["VL"]["nodes"] = [[c, 4] for c in range(2, 8)]
    out["lane moved"] = key(B=B2) == k0
    B3 = copy.deepcopy(B)
    B3.cap_fix["must"].add(((4, 1), "VCC"))
    out["part via added"] = key(B=B3) == k0
    return out


def short_straights():
    """Issue 252: geometry._short_straights on a hand-made path (no array, no solver): VS leaves north then runs east
    along row 0 (bend at (1, 0), a straight of three steps, bend at (4, 0) going south) with one `short` finding on the
    straight (a 0.2 piece then a 0.09 piece offset by 0.05 mm: the 45 degree jog of 0.0709 mm); the same path without
    a finding; a `short` finding on a ball that is no small supply. -> {case: the steps returned, sorted}."""
    import types
    from Tools.KiCadDesignTools.planning.fanout import geometry as g_
    node_xy = lambda L, q: (q[0] * 0.65, q[1] * 0.65)
    B = types.SimpleNamespace(balls={"VS": types.SimpleNamespace(small=True), "SX": types.SimpleNamespace(small=False)},
                              node_xy=node_xy)
    path = [[1, 2], [1, 1], [1, 0], [2, 0], [3, 0], [4, 0], [4, 1]]
    D = {"balls": {"VS": {"layer": "L4", "nodes": path}, "SX": {"layer": "L4", "nodes": path}}}
    jog = {"kind": "short", "layer": "L4", "pos": [2.6 * 0.65, 0.05], "balls": ["VS"], "text": "a segment of 0.0709 mm"}
    out = {}
    for name, probs in (("jog", [jog]), ("no finding", []), ("not small", [dict(jog, balls=["SX"])])):
        got = g_._short_straights(B, D, {"problems": probs})
        out[name] = sorted([list(e[0]), list(e[1])] for n, e in got)
    return out


def jog(root, back=False):
    """Issue 258 follow-up: tests/fanout_small's array of three rows, VS (a best-effort small supply, 0.2, exit 0.45) at
    B1 on its NE site, every ground via pinned so that VS's straight way east along row B passes first between two vias
    (thin) and then beside one via on the north (0.2 there stands off the via), min_seg_k 1.0 (RK3568's). The geometry
    step on the assignment: key off, the width change on the straight leaves a 45 degree jog of 0.0709 mm, short even
    narrow; [solve] small_window_lines on, the thin stretch runs on to the end of the straight (no jog, no finding).
    -> {"off" / "on": (exit, problems, the lead's widths)}."""
    from Tools.KiCadDesignTools.planning.fanout import geometry
    from Tools.KiCadDesignTools.tests.fanout_small import check as sc
    # back (issue 252, J1's W19): the two vias come later on the straight (C5 on its NE site, C2 on its SW one), so that the
    # way runs beside one via first (0.2) and then between two (thin): the jog is behind the thin step
    south = {2: "SW", 5: "NE"} if back else {2: "NE"}
    pins = sc.pin("B1", "NE") + "".join(sc.pin("A%d" % k, "NE") for k in range(1, 7)) + \
        "".join(sc.pin("B%d" % k, "NE") for k in range(2, 7)) + sc.pin("C1", "SW") + \
        "".join(sc.pin("C%d" % k, south.get(k, "SW")) for k in range(2, 7))
    d = syn.folder(root, "jog_back" if back else "jog", sc.THREE % "VS", sc.fan([('nets = ["VS"]', sc.KEYS)], more=pins), {})
    gp_ = os.path.join(d, "geo.json")
    g_ = json.load(open(gp_, encoding="utf-8"))
    g_["rules"]["min_seg_k"] = 1.0
    json.dump(g_, open(gp_, "w", encoding="utf-8"))
    code, prod, problems = assign.run(d, quiet=True)
    out = {"assign": [code, problems[:3], (prod["bga"]["U1"]["balls"]["B1"].get("small") or {}).get("thin")]}
    for name in ("off", "on"):
        if name == "on":
            t = open(os.path.join(d, "fan.toml"), encoding="utf-8").read()
            open(os.path.join(d, "fan.toml"), "w", encoding="utf-8").write(
                t.replace("[solve]\n", '[solve]\nsmall_window = "C"\n', 1))
        gc, gp, _ = geometry.run(d, quiet=True)
        G = gp["bga"]["U1"]
        tr = [t for t in G["tracks"] if t["role"] == "lead" and t["ball"] == "B1"]
        out[name] = [gc, [p["text"] for p in G["problems"]], tr[0]["w"] if tr else None, G.get("thin_back")]
    return out


def solve_case(d, *args):
    """case.py in the solver Python through core.heavy -> (exit code, its JSON line or None, what it said)."""
    for _ in range(60):
        r = heavy.run([assign.solver_python(), "-m", "Tools.KiCadDesignTools.tests.fanout_window.case", d] + list(args), cwd=paths.REPO,
                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(10)
    said = heavy.decode(r.stdout or b"")
    js = [l for l in said.splitlines() if l.startswith("{")]
    return r.returncode, (json.loads(js[-1]) if js else None), said


def main():
    root = tempfile.mkdtemp(prefix="fanwin_")
    bad = []
    try:
        d = syn.folder(root, "w", ROWS, FAN, {})
        code, out, said = solve_case(d)
        if code != 0 or out is None:
            print("FAIL fanout_window: the case exited %s\n%s" % (code, said))
            return 1
        d2 = syn.folder(root, "p", PAIR_ROWS, PAIR_FAN, {}, board=PAIR_BOARD)
        code, pc, said = solve_case(d2, "pairs")
        if code != 0 or pc is None:
            print("FAIL fanout_window: the pair case exited %s\n%s" % (code, said))
            return 1
        d4 = syn.folder(root, "l", ROWS, LAYERS_FAN, {})
        code, lc, said = solve_case(d4, "layers")
        if code != 0 or lc is None:
            print("FAIL fanout_window: the layers case exited %s\n%s" % (code, said))
            return 1
        d3 = syn.folder(root, "s", SHARED_ROWS, SHARED_FAN, {}, board=SHARED_BOARD)
        code, sc, said = solve_case(d3, "shared")
        if code != 0 or sc is None:
            print("FAIL fanout_window: the shared via case exited %s\n%s" % (code, said))
            return 1
        d5 = syn.folder(root, "o", ONE_ROWS, ONE_FAN, {})
        code, oc, said = solve_case(d5, "one_ball")
        if code != 0 or oc is None:
            print("FAIL fanout_window: the one-ball case exited %s\n%s" % (code, said))
            return 1
        new = {}                                             # issue 258
        for name, dd in (("cross", d), ("retry", d), ("leave_return", syn.folder(root, "lr", LR_ROWS, LR_FAN, {})), ("more", d), ("rim", d),
                         ("frozen_signals", syn.folder(root, "f", ROWS, FAN.replace('layers = ["L1", "L4"]\noutward', 'layers = ["L1", "L3", "L4"]\noutward', 1), {}, board=L3_BOARD))):
            code, new[name], said = solve_case(dd, name)
            if code != 0 or new[name] is None:
                print("FAIL fanout_window: the %s case exited %s\n%s" % (name, code, said))
                return 1
        cr, rt, lr, mo = new["cross"], new["retry"], new["leave_return"], new["more"]
        rm = new["rim"]
        fz = new["frozen_signals"]                           # issue 299
        if not fz["moved"] or fz["status"] != 0 or fz["bend"]["status"] != 0 or fz["bend"]["taken"] or not fz.get("layer") \
                or fz["layer"]["status"] != 0 or fz["layer"]["tracks"] > fz["layer"]["room"]:
            bad.append("frozen signals: %s" % fz)
        if rm != {"off": {"rim_in": False, "inside_in": True, "released_own": False},
                  "on": {"rim_in": True, "inside_in": True, "released_own": True}}:
            bad.append("rim: %s" % rm)
        on_, off_ = mo["on"], mo["off"]                      # with the key the more via at (3, 1) is held (a pin), without
        if (off_["more"] or on_["more"] != [[3, 1]] or on_["status"] != 0 or off_["status"] != 0     # it no pin; VA laid at
                or on_.get("record_more") != [[[3, 1], "GND"]] or off_.get("record_more")      # (issue 272: the record)
                or not all(on_["wide"] or [False]) or not all(off_["wide"] or [False])):    # 0.2 either way (issue 259:
            bad.append("more: %s" % mo)                       # under "C" VA takes row 2: the flank (3, 2) of variant B is gone)
        if (cr["cross"] != {"rows": 1, "objective": 2.0} or cr["apart"] != {"rows": 0, "objective": 4.0}
                or cr["one net"] != {"rows": 0, "objective": 4.0}):
            bad.append("cross: %s" % cr)
        if (rt["with"]["obstacles"] != [] or rt["with"]["pitches"] != 8 or rt["alone"]["pitches"] != 7
                or rt["lane0"]["obstacles"] != ["ball F1"]):
            bad.append("blockers: with tracks %s, alone %s, lane on row 0 %s" % (rt["with"], rt["alone"], rt["lane0"]))
        if (rt["lane"] != [["B1"], [], [-1, 7, 0, 5]] or rt["window_laid"] != [["B1", "F1"], ["F1"], [-1, 7, 0, 5]]
                or rt["line"] != [["B1", "F2"], [], [-1, 7, 0, 5]] or rt["wide"] != [["B1"], [], [-1, 7, -1, 6]]):
            bad.append("retry_trial: lane %s, window-laid %s, line %s, widened %s" % (rt["lane"], rt["window_laid"], rt["line"],
                                                                                    rt["wide"]))
        stretch = [[2, 3], [2, 4], [3, 4], [4, 4], [4, 3]]
        kp = lr["kept"].get("path") or []
        if (lr["box"] != [-1, 7, 1, 4] or lr["left"] or lr["box0"] != [-1, 7, 1, 3] or lr["left0"] != {"B1": 1}
                or lr["kept"].get("error")
                or not any(kp[i:i + 5] == stretch for i in range(len(kp))) or lr["grown"].get("error")
                or not lr["grown"].get("path")):
            bad.append("leave and return: %s" % lr)
        jg = jog(root)
        jb = jog(root, back=True)                            # issue 252: a no-jog control (the thin start covers it):
        if jb["on"][0] != 0 or jb["on"][1] or jb["on"][3] or jg["on"][3]:     # no finding, nothing drawn again
            bad.append("jog control: %s; forward on: %s" % (jb, jg["on"]))
        kr = keep_rule()                                     # issue 288
        starts = {"thicker": "the field's thin length rose", "equal": "the field's thin length did not fall",
                  "lost": "a ball or pair lost", "finding": "geometry findings grew", "must": "must lanes' share"}
        if (kr["shorter"] is not None or kr["equal up"] is not None
                or any(not (kr[k] or "").startswith(v) for k, v in starts.items())):
            bad.append("keep rule: %s" % kr)
        tk = trial_key()                                     # issue 288
        if tk != {"same": True, "via outside moved": True, "via inside moved": False, "path inside changed": False,
                  "thin": False, "lane moved": False, "part via added": False}:
            bad.append("trial key: %s" % tk)
        ss = short_straights()
        if ss !={"jog": [[[1, 0], [2, 0]], [[2, 0], [3, 0]], [[3, 0], [4, 0]]], "no finding": [], "not small": []}:
            bad.append("short straights: %s" % ss)
        if (jg["assign"][0] != 0 or jg["assign"][2] != 1 or not any("0.0709 mm" in p for p in jg["off"][1])
                or jg["on"][0] != 0 or jg["on"][1] or 0.2 in (jg["on"][2] or [0.2])):
            bad.append("jog: %s" % jg)
        pl = product_layers(root)
        F = out["frozen"]
        if F.get("error") or F.get("laid") != ["B1"]:
            bad.append("frozen: laid %s, %s" % (F.get("laid"), F.get("error") or F.get("status")))
        else:
            if F["after"].get("B1") != F["entry"]["B1"]:
                bad.append("frozen: VA after the hand-over %s, the window's %s" % (F["after"].get("B1"), F["entry"]["B1"]))
            for n in ("F1", "F2"):
                a_, b_ = F["after"].get(n) or [], F["before"][n]
                k = next(i for i, q in enumerate(b_) if 1 <= q[1] <= 3)      # where it enters the window
                if a_[:k + 1] != b_[:k + 1]:
                    bad.append("frozen: %s outside the window %s, before %s" % (n, a_[:k + 1], b_[:k + 1]))
        if pc["pairs_free"] != [["B1", "B3"]] or not (pc["current_by_tag"] or {}).get("pairblock"):
            bad.append("pairs: pairs %s, the bad state breaks %s (no pairblock row)" % (pc["pairs_free"], pc["current_by_tag"]))
        if pc["status"] is None or pc["other_tracks_at_pair_points"]:
            bad.append("pairs: status %s, other tracks at the pair's points %s" % (pc["status"], pc["other_tracks_at_pair_points"]))
        if lc["assignment"] != ["L4"] or lc["window"] != ["L3", "L4"] or lc["laid"] != ["B1"] or lc["layer"] not in ("L3", "L4") or not all(lc["wide"] or [False]):
            bad.append("layers: assignment %s, window %s, laid %s on %s, wide %s" % (lc["assignment"], lc["window"], lc["laid"], lc["layer"], lc["wide"]))
        if not sc["solved"] or sc["must"] != 1 or sc["current_by_tag"]:
            bad.append("shared: solved %s (status %s), must lanes free %s, the state breaks %s" % (
                sc["solved"], sc["status"], sc["must"], sc["current_by_tag"]))
        if (not oc["solved"] or not (oc["current_by_tag"] or {}).get("one_ball") or oc["sites"]["B1"] != [1, 1]
                or oc["sites"]["B2"] != [1, 2]):
            bad.append("one ball: solved %s (status %s), the shared state breaks %s, sites %s" % (
                oc["solved"], oc["status"], oc["current_by_tag"], oc["sites"]))
        if pl["assign"][0] != 0 or pl["kept window"] or not pl["window not kept"] or not pl["no window"]:
            bad.append("product layers: assign %s, findings kept window %s, window not kept %s, no window %s" % (
                pl["assign"], pl["kept window"], pl["window not kept"], pl["no window"]))
        if bad:
            print("FAIL fanout_window: " + "; ".join(bad))
            print(json.dumps(out, indent=1))
            print(json.dumps(pc, indent=1))
            print(json.dumps(sc, indent=1))
            print(json.dumps(lc, indent=1))
            print(json.dumps(oc, indent=1))
            print(json.dumps(pl, indent=1))
            print(json.dumps(new, indent=1))
            return 1
        print("OK fanout_window: frozen: VA as the window laid it, S1 / S2 unchanged up to the window (%d order rows); "
              "pairs: the bad state breaks %d pairblock rows, the solution keeps the pair's points (%s)" % (
                  F.get("order_rows") or 0, pc["current_by_tag"]["pairblock"],
                  "kept" if pc["pairs_kept"] else "laid again from %s" % list(pc["units"].values())) +
              "; shared: two balls on one via beside VA's 0.2 step, the window solves (laid %s, VA %.2f mm at 0.2)" % (
                  ", ".join(sc["laid"]) or "-", sc["at02"] or 0.0) +
              "; layers: assignment L4, window L3 + L4, VA laid at 0.2 on %s (%d steps)" % (lc["layer"], len(lc["wide"])) +
              "; one ball: two VA balls on one via break %d one_ball rows, the solution puts them on %s / %s" % (
                  oc["current_by_tag"]["one_ball"], oc["sites"]["B1"], oc["sites"]["B2"]) +
              "; product layers: a kept window's released line on L3 passes, not kept / no window: %s" % pl["no window"][0] +
              "; frozen signals (issue 299): vias moved to %s, none of them when beside a frozen bend; a strip of %d frozen "
              "tracks alone on L3 keeps room for %d" % (fz["moved"], fz["layer"]["tracks"], fz["layer"]["room"]) +
              "; cross: one of two crossing flows, both apart or of one net; blockers: VA's way %d pitches clear, %s "
              "with a lane on row 0; leave and return: box grown to %s, kept outside the stretch stays" % (
                  rt["with"]["pitches"], rt["lane0"]["obstacles"], lr["box"]) +
              "; jog: key off %s, on the thin stretch runs on (%s)" % (jg["off"][1][0], " -> ".join("%g" % x for x in jg["on"][2])) +
              "; rim (issue 252): a lane's rim point its own and a released lane's points its own with the key, neither without" +
              "; jog control (issue 252: the thin start covers it): key off %s, on no finding, nothing drawn again" % (
                  (jb["off"][1] or ["no finding"])[0]) +
              "; short straights: a short jog on (2.6, 0) gives the straight (1, 0)-(4, 0), none without a finding or off a small supply" +
              "; more (issue 252): a part's more via at (3, 1) held as a pin with the key, none without; VA at 0.2 either way"
              " (issue 272: the windows' record has it with the key)" +
              "; keep rule (issue 288, keep_why): a shorter, less thin way kept though the field's 0.2 falls, the thin "
              "length equal with more 0.2 kept; more thin, equal without more 0.2, a ball lost, a new finding, a lower must "
              "share refused" +
              "; trial key (issue 288): equal for the same state and a via moved outside the box, not for a via or path "
              "inside, the thin start, a lane or a part's via")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
