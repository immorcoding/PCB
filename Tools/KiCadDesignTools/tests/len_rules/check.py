"""Regression benchmark of the length convention (core/netlength) and of rules/len_rules (PROC-15; spec #64 E, J).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.len_rules.check [--keep]

Builds a 30 x 20 mm six-layer board in a temp folder (6layer_pairs_die/: the empty board with the JLC06161H-3313E
stackup, a board.toml with one differential-pair declaration, a length_groups.json with the new fields and a rule file
with an empty generated block). U1 is the SoC side (pads with pad-to-die lengths), U2 the memory side (0.4 mm square
pads, none); local mm, L1 / L3 / L6 = F.Cu / In2.Cu / B.Cu, vias 0.45 / 0.2:

  DQS0_P  U1.1 (3, 5) circle 0.3, die 1.20: bends inside both pads, L1 -> L3 -> L1 through a via pair 0.6 apart
  DQS0_N  U1.2 (3, 5.65) circle 0.3, die 0.60: the same, parallel to P at a gap of 0.15 on L1 and L3
  D0      U1.3 (3, 7) square 0.6, die 0.50: (3, 7) -> (3.25, 6.75) -> (3.5, 7) -> (25, 7) on L1 (#44 E3B):
          0.3606 + 0.2828 + 21.5 + 0.5 = 22.6434
  D1      U1.4 (3, 8): L1 3, via, L3 4 + a half circle r 0.5 + 4, via, L1 10: 22.5708 + 2 x 0.2572 = 23.0852
  D2      U1.5 (3, 9): L1 (3, 9) -> (9.9, 9) -> (10.05, 9.1), ending off-centre in the via at (10, 9): from the via
          centre to where the line leaves its circle (9.775, 9): 7.0; L3 10, via, L1 5: 22.0 + 2 x 0.2572 = 22.5144
  CK_P    U1.6 (3, 12), die 0.30: straight on L1, 22.30;  CK_N  U1.7 (3, 12.65), die 0.25: 22.25

Expected:
  lengths   every net: the convention as Board.net_length (the whole net, as len_rules measures), routes.lengths (the
            routed pieces) and planning.measure (the traced path) agree with KiCad DRC to 0.0001 mm (the report's
            last digit); D0, D1, D2, CK_P, CK_N also with the hand values above
  len_rules exit 0; dq_window = the average of DQS0_P and DQS0_N (DRC's numbers) +-1.0 with its limit and source
            in the comment; d2_window (old fields only) = CK_P +-1; addr_path (by_path) writes no rule; ddr_skew is
            `skew (max 0.1500mm) (within_diff_pairs)` over the four pair nets; ddr_gap is one `diff_pair_gap (min
            0.1500mm)` (the least of L1 0.15 / L3 0.2: KiCad applies no layer-bound gap rule, docs/tools.md K61), no max
  DRC       with the generated block: length_out_of_range on D0 only (22.64 below 23.89 - 1; D1 23.09 inside);
            skew_out_of_range on DQS0 only (P - N = 0.6 + a little geometry > 0.15; CK 0.05 within); no gap violation
            (DQS0 at 0.15, CK at 0.548: no upper limit). With L1's gap raised to 0.16 the rule reports DQS0 on F.Cu and
            on In2.Cu, CK not
  --check   0 on the current block
  issue 158 a pair DQS1 with a 3 mm L1 stub from each U1 pad and nothing more, and a group dq1_window against it: no
            rule, "# dq1_window: no rule yet (DQS1_P has unconnected ends, DQS1_N has unconnected ends)", the routed
            groups' windows as before; once as it is (the DRC report lists DQS1 among fewer than 499 unconnected items)
            and once with a part U3 of 627 unjoined AGND pads (626 unconnected items; the report lists them by net and
            stops at 499, AGND's net code and name come first, so DQS1 is not in it: K24; the case checks both before
            it runs len_rules)
  must fail (exit 2, rule file untouched, the message names the cause):
            a lone DQS1_P on the board (the declaration's pattern finds one net of a pair: KiCad would skip it
            silently); a group with both ref and ref_pair; branch without by_path; an unknown key in a group

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves the temp folder.
"""
import json, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "6layer_pairs_die")
import pcbnew                                                                   # noqa: E402
from Tools.KiCadDesignTools.core import config, heavy                           # noqa: E402
from Tools.KiCadDesignTools.routing.busroute.board import Board, write          # noqa: E402
from Tools.KiCadDesignTools.routing.busroute.routes import lengths              # noqa: E402
from Tools.KiCadDesignTools.planning import measure                             # noqa: E402
from Tools.KiCadDesignTools.rules import drc_probe                              # noqa: E402

OX = OY = 100.0
CU = {"L%d" % (i + 1): n for i, n in enumerate(["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"])}
W = 0.1016
VIA = (0.45, 0.2)
TOL = 0.00015                       # DRC reports 4 decimals
HAND = {"D0": 22.6434, "D1": 23.0852, "D2": 22.5144, "CK_P": 22.30, "CK_N": 22.25}
# U1 pads: number, position, net, shape ("c" circle 0.3 / "r" square 0.6), die mm; U2 pads: square 0.4, no die
U1 = [("1", (3, 5), "DQS0_P", "c", 1.20), ("2", (3, 5.65), "DQS0_N", "c", 0.60), ("3", (3, 7), "D0", "r", 0.50),
      ("4", (3, 8), "D1", "c", 0.0), ("5", (3, 9), "D2", "c", 0.0), ("6", (3, 12), "CK_P", "c", 0.30), ("7", (3, 12.65), "CK_N", "c", 0.25)]
U2 = [("1", (25, 5), "DQS0_P"), ("2", (25, 5.65), "DQS0_N"), ("3", (25, 7), "D0"), ("4", (25, 8), "D1"), ("5", (25, 9), "D2"),
      ("6", (25, 12), "CK_P"), ("7", (25, 12.65), "CK_N")]
# routes as busroute pieces (local mm); D1's half circle is an arc on L3 between its pieces
ROUTES = {
    "DQS0_P": [("L1", [(3, 5), (3.06, 4.95), (7.826, 4.95), (8, 4.776)]), ("via", (8, 4.776)),
               ("L3", [(8, 4.776), (8.174, 4.95), (19.826, 4.95), (20, 4.776)]), ("via", (20, 4.776)),
               ("L1", [(20, 4.776), (20.174, 4.95), (24.94, 4.95), (25, 5)])],
    "DQS0_N": [("L1", [(3, 5.65), (3.06, 5.6), (3.4584, 5.2016), (7.8256, 5.2016), (8, 5.376)]), ("via", (8, 5.376)),
               ("L3", [(8, 5.376), (8.1744, 5.2016), (19.8256, 5.2016), (20, 5.376)]), ("via", (20, 5.376)),
               ("L1", [(20, 5.376), (20.1744, 5.2016), (24.5, 5.2016), (24.94, 5.6416), (25, 5.65)])],
    "D0": [("L1", [(3, 7), (3.25, 6.75), (3.5, 7), (25, 7)])],
    "D2": [("L1", [(3, 9), (9.9, 9), (10.05, 9.1)]), ("via", (10, 9)), ("L3", [(10, 9), (20, 9)]), ("via", (20, 9)),
           ("L1", [(20, 9), (25, 9)])],
    "CK_P": [("L1", [(3, 12), (25, 12)])],
    "CK_N": [("L1", [(3, 12.65), (25, 12.65)])],
}
D1 = [("L1", [(3, 8), (6, 8)]), ("via", (6, 8)), ("L3", [(6, 8), (10, 8)]), ("arc", "L3", (10, 8), (10.5, 7.5), (11, 8)),
      ("L3", [(11, 8), (15, 8)]), ("via", (15, 8)), ("L1", [(15, 8), (25, 8)])]
NETS = [p[2] for p in U1]
# issue 158: a pair with only its stubs drawn, and a part of unjoined AGND pads (57 x 11 at 0.5 mm, y 14.5 .. 19.5)
DQS1_U1 = [("8", (3, 2), "DQS1_P", "c", 0.0), ("9", (3, 2.65), "DQS1_N", "c", 0.0)]
DQS1_U2 = [("8", (25, 2), "DQS1_P"), ("9", (25, 2.65), "DQS1_N")]
GRID_PADS = 627
DQ1 = {"rule": "dq1_window", "members": "A.NetName == 'D2'", "ref_pair": "DQS1", "lo": -1.0, "hi": 1.0}


def make_board(tmp, lone=False, stubs=False, grid=False):
    """The fixture board in tmp (bench.kicad_pcb plus the fixture's data files); lone: also a net DQS1_P (one track)
    without its DQS1_N; stubs: also a pair DQS1 (U1.8 / U1.9 to U2.8 / U2.9) with a 3 mm L1 stub from each U1 pad
    and nothing more (issue 158); grid: also a part U3 of GRID_PADS AGND pads, none joined (GRID_PADS - 1 unconnected
    items, more than the 499 kicad-cli's DRC report lists, K24)."""
    pcb = os.path.join(tmp, "bench.kicad_pcb")
    shutil.copyfile(os.path.join(FIXTURE, "six_layer.kicad_pcb"), pcb)
    b = pcbnew.LoadBoard(pcb)
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    nets = {}

    def net(name):
        if name not in nets:
            nets[name] = pcbnew.NETINFO_ITEM(b, name); b.Add(nets[name])
        return nets[name]
    for a, c in (((0, 0), (30, 0)), ((30, 0), (30, 20)), ((30, 20), (0, 20)), ((0, 20), (0, 0))):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    parts = [("U1", U1 + (DQS1_U1 if stubs else [])), ("U2", [p + ("q", 0.0) for p in U2 + (DQS1_U2 if stubs else [])])]
    if grid:
        # first, and a name first in the alphabet: its net code and name before DQS1's (the report lists by net)
        parts.insert(0, ("C1", [(str(k + 1), (1 + 0.5 * (k % 57), 14.5 + 0.5 * (k // 57)), "AGND", "g", 0.0) for k in range(GRID_PADS)]))
    for ref, pads in parts:
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(ref); fp.SetPosition(V(*pads[0][1]))
        for num, xy, n, shape, die in pads:
            p = pcbnew.PAD(fp); p.SetNumber(num); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetLayerSet(pcbnew.PAD.SMDMask())
            kind, size = {"c": (pcbnew.PAD_SHAPE_CIRCLE, 0.3), "r": (pcbnew.PAD_SHAPE_RECT, 0.6), "q": (pcbnew.PAD_SHAPE_RECT, 0.4),
                          "g": (pcbnew.PAD_SHAPE_CIRCLE, 0.2)}[shape]
            p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, kind); p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.VECTOR2I(mm(size), mm(size)))
            p.SetPosition(V(*xy)); p.SetNet(net(n))
            if die:
                p.SetPadToDieLength(mm(die))
            fp.Add(p)
        b.Add(fp)
    extra = ["DQS1_P"] if lone else []
    for n in NETS + extra:
        net(n)
    pcbnew.SaveBoard(pcb, b)
    segs, vias, arcs = [], [], []
    routes = dict(ROUTES, D1=D1)
    if lone:
        routes["DQS1_P"] = [("L1", [(3, 16), (25, 16)])]
    if stubs:
        routes.update({n: [("L1", [xy, (xy[0] + 3, xy[1])])] for _, xy, n, _, _ in DQS1_U1})
    for n, pieces in routes.items():
        for pc in pieces:
            if pc[0] == "via":
                vias.append((n, (float(pc[1][0]), float(pc[1][1]))) + VIA + (True,))
            elif pc[0] == "arc":
                arcs.append((n, pc[1], pc[2], pc[3], pc[4], W))
            else:
                segs += [(n, pc[0], (float(a[0]), float(a[1])), (float(c[0]), float(c[1])), W) for a, c in zip(pc[1], pc[1][1:])]
    write(pcb, pcb, "bench", segs, vias, list(routes), (OX, OY), CU, arcs=arcs)
    if grid:
        # KiCad saves the footprints sorted by uuid (random) and numbers the nets in the order it reads their pads; the
        # DRC report lists the unconnected items by net code. C1 moved to be the first footprint of the file: AGND's
        # items are listed first.
        text = open(pcb, encoding="utf-8").read()
        first = text.index('\n\t(footprint ') + 1
        a = text.rindex('\n\t(footprint ', 0, text.index('(property "Reference" "C1"')) + 1
        e = text.index('\n\t(', a) + 1
        if a != first:
            text = text[:first] + text[a:e] + text[first:a] + text[e:]
        open(pcb, "w", encoding="utf-8", newline="\n").write(text)
    for f in ("board.toml", "length_groups.json", "bench.kicad_pro", "bench.kicad_dru"):    # the project after SaveBoard
        shutil.copyfile(os.path.join(FIXTURE, f), os.path.join(tmp, f))
    return pcb


def len_rules(pcb, *args):
    r = heavy.kicad_py("Tools.KiCadDesignTools.rules.len_rules", pcb, *args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def block(pcb):
    text = open(os.path.splitext(pcb)[0] + ".kicad_dru", encoding="utf-8").read()
    return text[text.index("# >>> generated"):]


def rule(text, name):
    m = re.search(r'\(rule "%s"\n((?:  .*\n?)*)' % re.escape(name), text)
    return m.group(1) if m else None


def nums(s):
    return [float(x) for x in re.findall(r"(-?\d+\.\d+)mm", s)]


def main(argv):
    keep = "--keep" in argv
    tmp = tempfile.mkdtemp(prefix="len_rules_")
    fails = []
    F = fails.append
    try:
        pcb = make_board(tmp)
        cfg = config.load(tmp)
        board = Board(pcb, cfg.origin)
        # ---- lengths: the convention against DRC
        drc = drc_probe.measure_lengths(pcb, {n: "A.NetName == '%s'" % n for n in NETS})
        drc = {n: drc[n].get(n) for n in NETS}
        whole = {n: board.net_length(n)["length"] for n in NETS}
        bv = [(v[0], v[1], v[2], v[3], True) for v in board.vias]
        routed = lengths(board, {n: [pc if pc[0] != "via" else ("via", pc[1], None) for pc in p] for n, p in ROUTES.items()}, bv)
        traced = measure.measure(cfg, board, NETS)
        for n in NETS:
            if drc[n] is None:
                F("DRC measured no length for %s" % n)
                continue
            for what, got in (("net_length", whole[n]), ("routes.lengths", routed.get(n, {}).get("length")),
                              ("planning.measure", traced[n]["len"])):
                if got is None and what == "routes.lengths" and n == "D1":
                    continue                                    # D1 has an arc: not a busroute piece
                tol = TOL if what != "planning.measure" else 0.0006   # measure keeps 3 decimals
                if got is None or abs(got - drc[n]) > tol:
                    F("%s %s = %s, DRC %.4f" % (what, n, got, drc[n]))
            if n in HAND and abs(drc[n] - HAND[n]) > TOL:
                F("DRC %s = %.4f, by hand %.4f" % (n, drc[n], HAND[n]))
        # ---- len_rules
        code, out = len_rules(pcb)
        text = block(pcb)
        if code != 0:
            F("len_rules exit %d: %s" % (code, out))
        avg = (drc["DQS0_P"] + drc["DQS0_N"]) / 2
        dq = rule(text, "dq_window")
        want = [avg - 1.0, avg, avg + 1.0]
        if not dq or "length" not in dq or len(nums(dq)) != 3 or any(abs(a - b) > TOL for a, b in zip(nums(dq), want)):
            F("dq_window: %r, want length window %r" % (dq, [round(x, 4) for x in want]))
        if "limit +-15.24 mm" not in text or "bench: DQ against the average of its DQS pair (#35)" not in text:
            F("dq_window: limit or source missing from the block:\n%s" % text)
        d2 = rule(text, "d2_window")
        want = [drc["CK_P"] - 1, drc["CK_P"], drc["CK_P"] + 1]
        if not d2 or any(abs(a - b) > TOL for a, b in zip(nums(d2), want)) or len(nums(d2)) != 3:
            F("d2_window: %r, want %r" % (d2, want))
        if rule(text, "addr_path") is not None or "addr_path" not in text:
            F("addr_path (by_path): a rule written or no comment line:\n%s" % text)
        sk = rule(text, "ddr_skew")
        if not sk or "(constraint skew (max 0.1500mm) (within_diff_pairs))" not in sk or \
                sorted(re.findall(r"A\.NetName == '([^']+)'", sk)) != ["CK_N", "CK_P", "DQS0_N", "DQS0_P"]:
            F("ddr_skew: %r" % sk)
        gr = rule(text, "ddr_gap")
        if not gr or "(constraint diff_pair_gap (min 0.1500mm))" not in gr or "(layer" in gr:
            F("ddr_gap (one rule, the least of L1 0.15 / L3 0.2): %r" % gr)
        if re.search(r"diff_pair_gap[^\n]*max", text):
            F("a gap rule with an upper limit:\n%s" % text)
        # ---- DRC judges the generated rules
        rep = drc_probe.run_drc(pcb)
        by = lambda t: sorted({drc_probe.net_of(v["items"][0]) for v in rep["violations"] if v["type"] == t})
        if by("length_out_of_range") != ["D0"]:
            F("length windows: out of range %r, want D0" % by("length_out_of_range"))
        if not by("skew_out_of_range") or any(not n.startswith("DQS0_") for n in by("skew_out_of_range")):
            F("intra-pair skew: violations on %r, want DQS0 only" % by("skew_out_of_range"))
        if by("diff_pair_gap_out_of_range"):
            F("gap rule (min 0.15, no max; DQS0 at 0.15, CK at 0.548): violations on %r" % by("diff_pair_gap_out_of_range"))
        code, out = len_rules(pcb, "--check")
        if code != 0:
            F("--check on the current block: exit %d %s" % (code, out))
        # the gap rule is live: with L1's gap at 0.16 DQS0's runs at 0.15 are reported on both layers, CK's 0.548 not
        bt = os.path.join(tmp, "board.toml")
        toml = open(bt, encoding="utf-8").read()
        open(bt, "w", encoding="utf-8").write(toml.replace("L1 = 0.15", "L1 = 0.16"))
        code, out = len_rules(pcb)
        rep = drc_probe.run_drc(pcb)
        gaps = [v for v in rep["violations"] if v["type"] == "diff_pair_gap_out_of_range"]
        where = sorted({(drc_probe.net_of(v["items"][0])[:5], v["items"][0]["description"].split("(")[-1].split(")")[0]) for v in gaps})
        if code != 0 or [w[0] for w in where] != ["DQS0_"] * len(where) or len({w[1] for w in where}) != 2:
            F("gap rule at 0.16: exit %d, violations %r (want DQS0 on two layers)" % (code, where))
        shutil.copyfile(os.path.join(FIXTURE, "board.toml"), bt)
        # ---- issue 158: a reference pair with stubs only gets no window, with the DRC report's unconnected list under
        # its cap and over it (where DQS1 is not in the list: the case the old reading of the report got wrong)
        lg = json.load(open(os.path.join(FIXTURE, "length_groups.json"), encoding="utf-8"))
        for name, grid in (("below the cap", False), ("over the cap", True)):
            t3 = os.path.join(tmp, "open_grid" if grid else "open")
            os.makedirs(t3)
            p3 = make_board(t3, stubs=True, grid=grid)
            json.dump(dict(lg, groups=lg["groups"] + [DQ1]), open(os.path.join(t3, "length_groups.json"), "w", encoding="utf-8"))
            listed = [u for u in drc_probe.run_drc(p3).get("unconnected_items", [])]
            in_list = {drc_probe.net_of(it) for u in listed for it in u["items"]} & {"DQS1_P", "DQS1_N"}
            if (len(listed) == 499, bool(in_list)) != ((True, False) if grid else (False, True)):
                F("fixture %s: the DRC report lists %d unconnected items, DQS1 among them: %s (want %s)"
                  % (name, len(listed), sorted(in_list), "499, not DQS1" if grid else "< 499, DQS1"))
            code, out = len_rules(p3)
            text = block(p3)
            want = "# dq1_window: no rule yet (DQS1_P has unconnected ends, DQS1_N has unconnected ends)"
            if code != 0 or rule(text, "dq1_window") is not None or want not in text or "dq1_window: 没有生成" not in out:
                F("%s: exit %d, dq1_window %r (want no rule and the reason listed)\n%s" % (name, code, rule(text, "dq1_window"), out))
            if not rule(text, "dq_window") or not rule(text, "d2_window"):
                F("%s: the routed groups lost their windows:\n%s" % (name, text))
        # ---- must fail
        cases = []
        t2 = os.path.join(tmp, "lone")
        os.makedirs(t2)
        p2 = make_board(t2, lone=True)
        cases.append(("a lone DQS1_P", p2, None, "DQS1_P"))
        lg = json.load(open(os.path.join(FIXTURE, "length_groups.json"), encoding="utf-8"))
        g0 = lg["groups"][0]
        for name, change, word in (("ref and ref_pair", dict(g0, ref=["CK_P"]), "ref_pair"),
                                   ("branch without by_path", dict(g0, branch={"max": 1, "diff": 0.1}), "branch"),
                                   ("an unknown key", dict(g0, refpair="DQS0"), "refpair")):
            cases.append((name, pcb, dict(lg, groups=[change] + lg["groups"][1:]), word))
        for name, p, groups, word in cases:
            dru = os.path.splitext(p)[0] + ".kicad_dru"
            if groups is not None:
                json.dump(groups, open(os.path.join(os.path.dirname(p), "length_groups.json"), "w", encoding="utf-8"))
            before = open(dru, encoding="utf-8").read()
            code, out = len_rules(p)
            if code != 2 or word not in out or open(dru, encoding="utf-8").read() != before:
                F("must fail, %s: exit %d (want 2), message %r" % (name, code, out.strip()[-300:]))
    finally:
        if fails:
            print("FAIL len_rules (%d); temp dir kept: %s" % (len(fails), tmp))
            print("\n".join("  " + f for f in fails))
        else:
            if not keep:
                shutil.rmtree(tmp, ignore_errors=True)
            print("OK len_rules: 7 nets = DRC to 0.0001 (pad-to-die, folds in pads and a via, via heights, an arc); "
                  "pair-average window, by-path group skipped, intra-pair skew and gap rules (no max) as DRC judges; "
                  "a stub-only reference pair gets no window below and over the DRC report's 499 cap; 4 must-fail cases")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
