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
   current  every free variable at the state's value breaks no row (variants B and A)
   B        the plane vias in the window free: C's vias move to their southern corners (row 3, not the field's edge),
            A's stay (their other corners are edge sites), VA is laid at 0.2 from its via to the rim (every step)
   A        the plane vias fixed: no step of VA can be at 0.2, nothing is laid, the state stays as it is (the case
            where the window's result is not kept)
   frozen   (step 8) variant "C", the window's paths as solved and everything outside as it was (frozen_got): VA laid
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
   layers   the assignment has VA on L4 only, the window all its layers; variant "A" (plane vias fixed): row B has vias
            on both flanks, row C is S1's on L4, so the window lays VA at 0.2 along row C on L3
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
Prints one line, `OK ...` or `FAIL ...` (details follow a FAIL); exit code 0 = pass."""
import json, os, shutil, subprocess, sys, tempfile

from Tools.KiCadDesignTools.core import heavy, paths
from Tools.KiCadDesignTools.planning.fanout import assign
from Tools.KiCadDesignTools.tests.fanout_caps import syn

ROWS = ("\nA GND GND GND GND GND GND .\nB VA . . . . . .\nC GND GND GND GND GND GND .\nD - - - - - - -\nE - - - - - - -\n"
        "F S1 S2 - - - - -\n")
FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "B"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
       '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
       '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "S1", "S2"]\nsides = ["E"]\n')
LAYERS_FAN = FAN.replace('small_window = "B"', 'small_window = "C"').replace(
    '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\n', '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4", "L3"]\nprefer = "L4"\n')
PAIR_ROWS = "\nA - - - - - - -\nB X_P - X_N - - - -\nC S1 - - - - - -\nD - - - - - - -\nE - - - - - - -\n"
PAIR_FAN = ('[solve]\ntime = 60\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
            '[[group]]\nname = "s"\nbga = "U1"\nnets = ["X_P", "X_N", "S1"]\nsides = ["E"]\n')
PAIR_BOARD = syn.BOARD + '[[pairs.group]]\nname = "x"\nbases = ["X"]\n'
SHARED_ROWS = "\nA - - - - - - -\nB VA . . . . . .\nC VM VM - - - - -\nD - - - - - - -\nE - - - - - - -\n"
SHARED_FAN = ('[solve]\ntime = 60\nsmall_first = "lanes"\nsmall_window = "C"\n[bga.U1]\nlayers = ["L1", "L4"]\noutward = false\n'
              '[[bga.U1.track]]\nnets = ["VM"]\nmust = true\nlayers = ["L4"]\nwidth = 0.2\njoin = "ball"\n'
              '[[bga.U1.track]]\nnets = ["VA"]\nlayers = ["L4"]\nwidth = 0.2\n'
              '[[group]]\nname = "s"\nbga = "U1"\nnets = ["VA", "VM"]\nsides = ["E"]\n')
SHARED_BOARD = syn.BOARD.replace('nets = ["VA", "VB"]', 'nets = ["VA", "VB", "VM"]')
ONE_ROWS = "\nA - - - - - - -\nB VA VA - - - - -\nC - - - - - - -\nD - - - - - - -\nE - - - - - - -\n"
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
        pl = product_layers(root)
        B, A = out["B"], out["A"]
        for v in ("B", "A"):
            if out[v]["current_broken"]:
                bad.append("current %s: the state breaks %d rows" % (v, out[v]["current_broken"]))
        moved_c = [n for n in (B["moved"] or {}).get("plane", []) if n.startswith("C")]
        if B["laid"] != ["B1"] or not B["wide"] or not all(B["wide"]) or not moved_c or any(n.startswith("A") for n in B["moved"]["plane"]):
            bad.append("B: laid %s, wide %s, plane vias moved %s" % (B["laid"], B["wide"], (B["moved"] or {}).get("plane")))
        if any(s_[1] in (0, 4) for s_ in B["new_sites"] or []):
            bad.append("B: a new via on the field's edge %s" % B["new_sites"])
        if A["laid"] or (A["moved"] or {}).get("plane") or A["same"] is not True:
            bad.append("A: laid %s, moved %s, state the same %s" % (A["laid"], A["moved"], A["same"]))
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
        if lc["assignment"] != ["L4"] or lc["window"] != ["L3", "L4"] or lc["laid"] != ["B1"] or lc["layer"] != "L3" or not all(lc["wide"] or [False]):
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
            return 1
        print("OK fanout_window: current state breaks no row (B, A); B: VA laid at 0.2 on all %d steps (%.2f mm), %d plane vias "
              "moved off its southern flank (%s); A: nothing laid, the state unchanged; model %d variables; frozen: VA as the "
              "window laid it, S1 / S2 unchanged up to the window (%d order rows); pairs: the bad state breaks %d pairblock "
              "rows, the solution keeps the pair's points (%s)" % (
                  len(B["wide"]), B["at02"], len(B["moved"]["plane"]), ", ".join(B["moved"]["plane"]), B["vars"],
                  F.get("order_rows") or 0, pc["current_by_tag"]["pairblock"],
                  "kept" if pc["pairs_kept"] else "laid again from %s" % list(pc["units"].values())) +
              "; shared: two balls on one via beside VA's 0.2 step, the window solves (laid %s, VA %.2f mm at 0.2)" % (
                  ", ".join(sc["laid"]) or "-", sc["at02"] or 0.0) +
              "; layers: assignment L4, window L3 + L4, VA laid at 0.2 on L3 (%d steps)" % len(lc["wide"]) +
              "; one ball: two VA balls on one via break %d one_ball rows, the solution puts them on %s / %s" % (
                  oc["current_by_tag"]["one_ball"], oc["sites"]["B1"], oc["sites"]["B2"]) +
              "; product layers: a kept window's released line on L3 passes, not kept / no window: %s" % pl["no window"][0])
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
