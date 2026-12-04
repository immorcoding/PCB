"""Regression benchmark of routing/busroute (PROC-15).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.busroute.check [--keep]

Builds a 40 x 30 mm six-layer board in a temp folder from the files in bga065_bga080_6layer/ (the case: a 0.65 mm
BGA to a 0.8 mm 90-ball BGA, six layers; frozen 2026-11-24 from a real board of that kind: the empty board with its
stackup (JLC06161H-3313E) as project.make_project writes it, its .kicad_pro, its .kicad_dru (profile C) without the
block len_rules.py generates from the real board's lengths, and its 90-ball footprint):
U1 = the stock UFBGA-201 0.65 mm footprint, U2 = the 90-ball 0.8 mm footprint (0.33 mm pads), one rule area round
each (BGA_MCU, BGA_SDRAM: package + 1 mm), ground pours on L2 and L5. Then routes the twelve nets of
bench_routes.py and expects:

  full build        no finding, DRC clean for the group, the rule canary OK, every net connected pad to pad
                    (pcbnew), the board file equal to the model, geometry length = DRC length within 0.002 mm,
                    the pinned length and via count of every net, the pinned lanes of the fan-out; a band row per
                    bundle (south, trunk, under, top; busroute.band_metrics, issue 88), the model's numbers equal to
                    the board file's and pinned (BANDS); top lies wholly in the rule area BGA_SDRAM: no sample, no
                    number
  again             a second build is byte-identical
  two groups        the ten bundle nets and the two hand nets built as separate groups on one board give
                    the same copper as the single build (a group build does not disturb other nets)
  negative cases    two lanes that must cross (ORDER), a pitch below the clearance (PitchError with the
                    missing 0.0286 mm), a via on a ball pad (VIAPAD), a channel used twice (CHANNEL)
  plane slots       (fast) no slot limit by default (RTE-5): the full build's metrics say limit None and no chain;
                    the via field in two rows 0.3 mm apart merges into one 1.9369 mm chain, reported, no finding;
                    the same with PROFILE slot_max 1.5 (slot_limit): a SLOT finding, exit 1
  obstacles         part X1 with two plated pads numbered SH and an F.Cu keep-out inside the footprint
                    (bench_obstacles.py): the fast check reports the track over the first SH pad and in the keep-out
  length verdict    metrics.length_check: a geometry-vs-DRC difference fails only nets with a length rule

Nets with three pads (bench_multipad.py; each on its own copy of the board with only that net):
  tee               TEE (U1.F15, U2.A1, U2.A3): an L1 trunk into a fork via, two L3 branches out of it to dog-bone vias
                    and down to the balls (three chains through Bus.keep): full build, connected, DRC clean, the fork
                    listed (NOTE), length 13.5542 by hand = geometry, geometry = DRC within 0.002
  daisy             DAISY (U1.F15, U2.A1, U2.B1): one chain through A1's centre: the same checks, length 8.0299 by hand
  must fail         a fork on the line without the via (CORNER, RTE-11), the branch missing (PATH: U2.A3 not reached), a
                    branch starting between two points of the trunk (PATH)
  origin            with a board.toml (origin [100, 100]) beside the routes file: no ORIGIN gives the tee's length; ORIGIN
                    (0, 0) against it stops the build (exit 2)
  limits by name    Profile.limit reads rules on net names (the bench's sdram_via_max FMC_D* 3, sdram_lane1 skew 1.27)
                    after class rules; a rule limiting FMC_D11 to 1 via: VIAS on FMC_D11 only, metrics over_limit [FMC_D11]

Mid-leg spans and mixed widths (issue 150; bench_midleg.py, its own board of single pads, midleg_board):
  full build        an outer lane joining inside a straight leg by JOIN where the lanes beside it step aside (widen),
                    an outer lane joining inside leg 0 from a pad and leaving inside leg 2 to a pad, a bundle of two
                    track widths (SDRAM 0.1016, PWR 0.3048) with gaps per leg and pair (0.24 between two signals, 0.34
                    beside the power net, 0.2 in the rule area): no finding, DRC clean, connected, geometry = DRC
                    lengths, the pinned lengths (two by hand), track_shape clean, every corner of the eight nets 45
                    degrees and no segment under 0.1 (read back from the board file)
  must fail         the JOIN meeting its lane 0.6 mm before its span starts; a span written backwards; a station past
                    the leg's end; an inner lane leaving across a present lane (names it); the JOIN without the widen
                    (PitchError 0.1286 missing); a 0.32 gap beside the power net (PitchError 0.0102 missing, only
                    that pair)

Length tuning (tune.py), on the same board with other balls on the nets (TUNE_PADS) and bench_tune.py:
  plain             the routes without TUNING: DRC reports the lane's skew (the bench's rule bench_lane1, 5 mm, which
                    wins over the project's sdram_lane1, 1.27 mm since 2026-11-24) -- the rule is live
  budget            --tuning-budget numbers of variant "short": targets, needs, RTE-2 capacities, the one short net
  tune              a 5-lane bundle (3 slots, two start on one line, a bump beside a lane 0.25 mm away), a hand-written route with a
                    double-sided free site, one whose site is short for amp 0.5 (amplitude raised): every group inside
                    its spread, DRC clean (skew included), geometry length = DRC length within 0.01 mm, no finding,
                    the arc checks (tangency, radius, pieces >= 0.1, equal heights, clr / area_gap / end) and
                    track_shape.py (arc joints, sharp, crowded) clean, the pinned lengths and blocks
  short             one more net whose site is far too short: drawn what fits (DRC clean, arc checks clean), the
                    only finding is TUNE "missing 9.145 mm", which equals target - its DRC-measured length
  humps             (fast) D10's site with humps=1: one hump of height amp although D10 needs less (overshoot, a NOTE),
                    no hard finding, D10 still inside the lane's window
  ref               a reference group (A0 A1 against the sum A3 + A2, as SDRAM address lines against the clock split
                    by its series resistor): the sum reaches its target over the sites of both pieces (DRC-measured),
                    A1 is aimed at the reached sum; built again with TUNE_OBSTACLES (a copy of the board with one more
                    track): A2's block moves past that track, which is not on the built board

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves the temp folder.
"""
import os, shutil, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "bga065_bga080_6layer")
SDRAM_FP = "BGA-90_8.0x13.0mm_Layout2x3x15_P0.8mm"
import pcbnew                                               # noqa: E402
from Tools.KiCadDesignTools.core import paths                     # noqa: E402
from Tools.KiCadDesignTools.rules import len_rules                # noqa: E402
from Tools.KiCadDesignTools.routing.busroute import job, Board    # noqa: E402

OX = OY = 100.0
MCU, RAM = (13.0, 12.0), (27.0, 15.9)
AREAS = {"BGA_MCU": (7.0, 6.0, 19.0, 18.0), "BGA_SDRAM": (22.0, 8.4, 32.0, 23.4)}
PADS = {"FMC_D0": ("N15", "J1"), "FMC_D1": ("N14", "J2"), "FMC_D2": ("P15", "K1"), "FMC_D3": ("P14", "K2"),
        "FMC_D4": ("R13", "M1"), "FMC_D5": ("R12", "M2"), "FMC_D6": ("L12", "F1"), "FMC_D7": ("M12", "F2"),
        "FMC_D8": ("L13", "G1"), "FMC_D9": ("M13", "G2"), "FMC_D10": ("H15", "A1"), "FMC_D11": ("G15", "B2")}
# net: (length mm by geometry, vias). Via heights on this stackup: L1-L4 1.3932, L1-L6 1.6504.
EXPECT = {'FMC_D0': (6.8506, 0), 'FMC_D1': (8.632, 0), 'FMC_D2': (6.9127, 0), 'FMC_D3': (8.6941, 0), 'FMC_D4': (9.7485, 0), 'FMC_D5': (11.3395, 0),
          'FMC_D6': (11.6699, 2), 'FMC_D7': (12.532, 2), 'FMC_D8': (10.8127, 2), 'FMC_D9': (11.6749, 2), 'FMC_D10': (6.9542, 0), 'FMC_D11': (10.5786, 2)}
# gap variation, width consistency, area ratio of the bundles south, trunk, under, top (busroute.band_metrics, issue 88)
BANDS = [(0.318, 0.318, 1.425), (1.722, 0.386, 1.298), (0.367, 0.792, 1.356), (None, None, None)]
LANES = """fan-out of U1: 10 leads drawn, 0 refused
  side E on L1, left to right going out (4): FMC_D0[N15 straight]  FMC_D1[N14 channel]  FMC_D2[P15 straight]  FMC_D3[P14 channel]
  side E on L4, left to right going out (4): FMC_D6[L12 via]  FMC_D7[M12 via]  FMC_D8[L13 via]  FMC_D9[M13 via]
  side S on L1, left to right going out (2): FMC_D4[R13 straight]  FMC_D5[R12 straight]
fan-out of U2: 6 leads drawn, 0 refused
  side W on L1, left to right going out (6): FMC_D5[M2 channel]  FMC_D4[M1 straight]  FMC_D3[K2 channel]  FMC_D2[K1 straight]  FMC_D1[J2 channel]  FMC_D0[J1 straight]
via field: 2 rows, step 0.70, via 0.3 / 0.15, ground vias [(22.3, 13.85), (23.0, 13.85), (22.3, 15.95), (23.0, 15.95)]"""
# The tuning benchmark: other balls on the nets (bench_tune.py).
TUNE_PADS = {"FMC_D8": ("R13", "R1"), "FMC_D9": ("R12", "P1"), "FMC_D10": ("R11", "R2"), "FMC_D11": ("R10", "P2"), "FMC_D12": ("R9", "R3"),
             "FMC_A0": ("A9", "A9"), "FMC_A1": ("A10", "A8"), "FMC_A2": ("A11", "A7"), "FMC_A3": ("A12", "A3")}
# net: (natural length, length with serpentines) by geometry, variant "short" (A3 is tuned only there).
# Targets: lane1 26.62 - 4.2 + 0.3 = 22.72, hand 30.1284 - 2 + 0.3 = 28.4284. D11 / D12 run 0.65 mm nearer D10 on the east
# leg than before 2026-11-22 (D11 0.25 below D10: the lane-neighbour case of tune.py), hence shorter.
TUNE_LEN = {'FMC_A0': (30.1284, 30.1284), 'FMC_A1': (26.2784, 28.4284), 'FMC_A2': (22.4284, 28.4284), 'FMC_A3': (16.1784, 19.2834),
            'FMC_D8': (17.7971, 22.72), 'FMC_D9': (21.1031, 22.72), 'FMC_D10': (22.4778, 22.72), 'FMC_D11': (25.2454, 25.2454),
            'FMC_D12': (26.62, 26.62)}
# (net, kind, side, humps, height, pitch) of every block drawn in variant "short", in drawing order (neediest net first).
# A3: 2 humps (its site holds no more), 0.905 high (0.910 comes closer than 0.19 to A2): adds 3.105 of 12.250.
# A2: 8 humps at 0.504 would add its 6.000, the site holds 5: raised to (6 / 5 + 0.2575) / 2 = 0.7288.
# D8: 6 x (2 x 0.539 - 0.858 x 0.3) = 4.923. A1 both-sided, pitch 0.5: 3 humps would be 0.5014 high, an illegal
# 0.0014 mm leg, so 2 humps of 0.6985. D10 needs 0.242, below one hump of 2r: a bump of radius 0.15, drawn although D11
# runs 0.25 mm below D10 there (0.148 edge to edge < clr): the bump comes no closer to D11 than D10's straight.
TUNE_BLOCKS = [('FMC_A3', 'single', 'L', 2, 0.905, 0.3), ('FMC_A2', 'single', 'L', 5, 0.7288, 0.3), ('FMC_D8', 'single', 'L', 6, 0.539, 0.3),
               ('FMC_A1', 'both', 'both', 2, 0.6985, 0.5), ('FMC_D9', 'single', 'L', 2, 0.533, 0.3), ('FMC_D10', 'bump', 'L', 0, 0.2451, 0.3)]
# --tuning-budget of variant "short": group -> (target, {net: (need, [(humps, cap at amp, cap at amp_max) per site])})
TUNE_BUDGET = {'lane1': (22.72, {'FMC_D8': (4.9229, [(6, 4.4549, 22.4549)]), 'FMC_D9': (1.6169, [(2, 1.485, 7.485)]),
                                 'FMC_D10': (0.2422, [(1, 0.7425, 3.7425)]), 'FMC_D11': (0.0, []), 'FMC_D12': (0.0, [])}),
               'hand': (28.4284, {'FMC_A0': (0.0, []), 'FMC_A1': (2.15, [(3, 2.1416, 11.1416)]), 'FMC_A2': (6.0, [(5, 3.7124, 18.7124)]),
                                  'FMC_A3': (12.25, [(2, 1.485, 7.485)])})}
# variant "ref": (net, humps, height, block start x) of the A-net blocks without / with the obstacle board; the obstacle
# is a GND track on L1 from OBST[0] to OBST[1] (0.1 wide), 0.7 mm north of A2's site
OBST = ((21.8, 3.2), (22.6, 3.2))
TUNE_REF = {'ref': [('FMC_A3', 2, 0.905, 18.3), ('FMC_A2', 1, 0.7371, 21.7), ('FMC_A1', 1, 0.6896, 16.7)],
            'ref+obstacle': [('FMC_A3', 2, 0.905, 18.3), ('FMC_A2', 1, 0.7371, 22.75), ('FMC_A1', 1, 0.6896, 16.7)]}
# The tuning bench's skew rule (tuning()): the project's sdram_lane1 (1.27 mm since 2026-11-24, 20 mm before) is not
# what this bench tunes to, so the bench carries its own 5 mm rule over the same five nets to prove that tuning meets a live skew rule.
BENCH_LANE_RULE = ('(rule "bench_lane1"\n  (condition "A.NetName == \'FMC_D8\' || A.NetName == \'FMC_D9\' || A.NetName == \'FMC_D10\''
                   ' || A.NetName == \'FMC_D11\' || A.NetName == \'FMC_D12\'")\n  (constraint skew (max 5mm)))\n\n')
# DRC item types that say nothing about the routes on this synthetic board.
IGNORE = {"lib_footprint_issues": "the two footprints are loaded from library folders, the board has no fp-lib-table",
          "lib_footprint_mismatch": "the BGA pads get solder-mask margin 0 as on the real board, which differs from the library",
          "silk_over_copper": "reference text of the footprints is where the generator put it",
          "silk_overlap": "same", "silk_edge_clearance": "same",
          "isolated_copper": "the two ground pours have no pad of their net on this board (2 items, with and without the stitching vias)",
          "skew_out_of_range": "the project's byte-lane skew rules (sdram_lane0-3, added after this benchmark) see the bench nets FMC_D0-D7; matching is not benchmarked here"}


def make_board(tmp, pads=None, extra=None):
    """The benchmark board in `tmp`; `pads` = {net: (U1 ball, U2 ball)} (default PADS); `extra` = {net: [(ref, ball)]}
    more pads of those nets (nets with three pads and more)."""
    pads = pads or PADS
    pcb = os.path.join(tmp, "bench.kicad_pcb")
    shutil.copyfile(os.path.join(FIXTURE, "six_layer.kicad_pcb"), pcb)   # empty six-layer board with the real stackup
    b = pcbnew.LoadBoard(pcb)
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    nets = {}

    def net(name):
        if name not in nets:
            nets[name] = pcbnew.NETINFO_ITEM(b, name); b.Add(nets[name])
        return nets[name]
    for a, c in (((0, 0), (40, 0)), ((40, 0), (40, 30)), ((40, 30), (0, 30)), ((0, 30), (0, 0))):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    for name, (x0, y0, x1, y1) in AREAS.items():           # rule areas as placement.place draws them
        z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name); z.SetLayerSet(pcbnew.LSET.AllCuMask())
        for f in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
            getattr(z, f)(False)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ch.Append(mm(OX + x), mm(OY + y))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    libs = {"U1": (os.path.join(paths.KICAD_FP, "Package_BGA.pretty"), "UFBGA-201_10x10mm_Layout15x15_P0.65mm", MCU),
            "U2": (os.path.join(FIXTURE, "bench.pretty"), SDRAM_FP + "_Pad0.33mm", RAM)}
    for ref, (lib, name, xy) in libs.items():
        fp = pcbnew.FootprintLoad(lib, name)
        fp.SetReference(ref); fp.SetPosition(V(*xy)); b.Add(fp)
        by = {p.GetNumber(): p for p in fp.Pads()}
        for p in fp.Pads():
            p.SetLocalSolderMaskMargin(0)
        for n, balls in pads.items():
            by[balls[0 if ref == "U1" else 1]].SetNet(net(n))
        for n, more in (extra or {}).items():
            for r, ball in more:
                if r == ref:
                    by[ball].SetNet(net(n))
    for layer in (pcbnew.In1_Cu, pcbnew.In4_Cu):            # ground planes; filled by the DRC run
        z = pcbnew.ZONE(b); z.SetZoneName("GND_%d" % layer); z.SetLayer(layer); z.SetNet(net("GND"))
        z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((0.5, 0.5), (39.5, 0.5), (39.5, 29.5), (0.5, 29.5)):
            ch.Append(mm(OX + x), mm(OY + y))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    pcbnew.SaveBoard(pcb, b)
    shutil.copyfile(os.path.join(FIXTURE, "bench.kicad_pro"), os.path.join(tmp, "bench.kicad_pro"))   # after SaveBoard (it writes a default one)
    shutil.copyfile(os.path.join(FIXTURE, "bench.kicad_dru"), os.path.join(tmp, "bench.kicad_dru"))
    shutil.copy(os.path.join(HERE, "bench_routes.py"), os.path.join(tmp, "bench_routes.py"))
    return pcb


# bga065_bga080_6layer/bench.kicad_dru: the project's rule file, hand-written rules only: the block rules/len_rules.py
# generates at its end holds windows measured on the real board (sdram_addr_window: FMC_A* within 20 mm of the real
# SDCLK, ...), which the bench nets of the same names would fall outside of; it is emptied, as rules.fixture does (K57).


def obst_board(src, dst):
    """A copy of the benchmark board with part X1 (bench_obstacles.py): two plated pads numbered SH at (19.0, 12.4)
    and (19.0, 15.0), and an F.Cu keep-out "contact" (tracks and vias) at x 20.2-20.8, y 10.6-11.4 inside it."""
    b = pcbnew.LoadBoard(src)
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))
    fp = pcbnew.FOOTPRINT(b); fp.SetReference("X1"); fp.SetPosition(V(19.0, 13.5))
    for y in (12.4, 15.0):
        p = pcbnew.PAD(fp); p.SetNumber("SH"); p.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.VECTOR2I(mm(1.0), mm(1.0))); p.SetDrillSize(pcbnew.VECTOR2I(mm(0.6), mm(0.6)))
        p.SetLayerSet(pcbnew.PAD.PTHMask()); p.SetPosition(V(19.0, y)); fp.Add(p)
    z = pcbnew.ZONE(fp); z.SetIsRuleArea(True); z.SetZoneName("contact")
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((20.2, 10.6), (20.8, 10.6), (20.8, 11.4), (20.2, 11.4)):
        ch.Append(mm(OX + x), mm(OY + y))
    ch.SetClosed(True); z.Outline().AddOutline(ch); fp.Add(z); b.Add(fp)
    pcbnew.SaveBoard(dst, b)
    shutil.copyfile(os.path.join(FIXTURE, "bench.kicad_pro"), os.path.splitext(dst)[0] + ".kicad_pro")   # SaveBoard wrote a default one


def run(folder, variant, out=None, fast=False, pictures=False):
    os.environ["BUSROUTE_BENCH"] = variant
    log = []
    m, code = job.run(os.path.join(folder, "bench_routes.py"), fast=fast, out=out, pictures=pictures, log=log.append)
    return m, code, "\n".join(log)


def copper(pcb):
    b = Board(pcb, (OX, OY))
    return sorted((t[:5] for t in b.tracks), key=repr), sorted(b.vias, key=repr)


def tuning(tmp, want):
    """The length-tuning cases (see the module text). Returns the seconds they took."""
    t0 = time.time()
    tt = os.path.join(tmp, "tune")
    os.makedirs(tt)
    make_board(tt, TUNE_PADS)
    # the bench's own 5 mm skew rule over the five lane nets, after the project's rules so that it wins over
    # sdram_lane1 (1.27 mm since 2026-11-24; the bench tunes to its own 5 mm): the plain build must
    # report it, the tuned one (spread 4.2) must not
    dru_path = os.path.join(tt, "bench.kicad_dru")
    dru = open(dru_path, encoding="utf-8").read()
    i = len_rules.begin_index(dru)                       # the fixture's block still has the scripts/ marker
    open(dru_path, "w", encoding="utf-8", newline="\n").write(dru[:i] + BENCH_LANE_RULE + dru[i:])
    shutil.copy(os.path.join(HERE, "bench_tune.py"), os.path.join(tt, "bench_tune.py"))
    rt = os.path.join(tt, "bench_tune.py")
    quiet = lambda *a: None

    def build(variant, out):
        os.environ["BUSROUTE_BENCH"] = variant
        return job.run(rt, out=os.path.join(tt, out), pictures=False, log=quiet)

    m, code = build("plain", "out_plain")                  # control: the rule file's skew rule sees the natural spread
    want("skew_out_of_range" in m.get("connectivity", {}).get("drc_by_type_board", {}),
         "plain: DRC does not report the lane's skew before tuning: %r" % (m.get("connectivity", {}).get("drc_by_type_board"),))

    os.environ["BUSROUTE_BENCH"] = "short"
    tb = time.time()
    b, code = job.budget(rt, log=quiet)
    budget_s = time.time() - tb
    got = {g: (t["target"], {r["net"]: (r["need"], [(x["humps"], x["cap_amp"], x["cap_amp_max"]) for x in r["sites"]]) for r in t["rows"]})
           for g, t in b.get("groups", {}).items()}
    want(code == 1 and [x["net"] for x in b["short"]] == ["FMC_A3"], "budget: exit %d, short %r" % (code, b.get("short")))
    want(got == TUNE_BUDGET, "budget changed:\nTUNE_BUDGET = %r" % (got,))
    want(budget_s < 10, "budget took %.1f s" % budget_s)
    os.environ["BUSROUTE_BENCH"] = "nokeep"                 # a TUNING without "keep": refused, no fallback (issue 79)
    b, code = job.budget(rt, log=quiet)
    want(code == 2 and "keep missing" in b.get("error", ""), "nokeep: exit %d, %r" % (code, b.get("error")))

    for variant in ("tune", "short"):
        m, code = build(variant, "out_" + variant)
        if "error" in m:
            want(False, "%s: could not be built: %s" % (variant, m["error"]))
            continue
        hard = [f for f in m["findings"] if f["hard"]]
        c, tu, L = m["connectivity"], m["tuning"], m["length"]
        other = {k: v for k, v in c["drc_by_type_board"].items() if k not in IGNORE}
        want(not other and c["drc_unconnected_board"] == 0 and c["pcbnew"]["fully_connected"] == 9,
             "%s: DRC %r, unconnected %d, connected %r" % (variant, other, c["drc_unconnected_board"], c["pcbnew"]))
        want(m["written"]["matches_model"], "%s: the board file does not hold the model's copper (arcs included)" % variant)
        d = L["max_abs_geometry_minus_drc"]
        want(d is not None and d <= 0.01 and not L["not_measured_by_drc"], "%s: geometry against DRC lengths: max %r" % (variant, d))
        g = tu["geometry"]
        want(not [f for f in m["findings"] if f["kind"] == "ARC"] and g["max_joint_deg"] <= 0.01 and g["max_radius_error"] <= 1e-4
             and g["shortest_piece"] >= 0.1 and g["max_height_spread"] <= 1e-4 and g["min_clr"] >= 0.19 and g["min_area_gap"] >= 0.127
             and g["min_end"] >= 0.35, "%s: arc geometry %r" % (variant, g))
        ts = m["shape"]["track_shape"]
        want(all(ts[k] == 0 for k in ("off-grid", "staircase", "sharp", "crowded", "tiny", "arc-joint")) and ts["arcs"] == g["arcs"],
             "%s: track_shape %r" % (variant, {k: ts.get(k) for k in ("off-grid", "staircase", "sharp", "crowded", "tiny", "arc-joint", "arcs")}))
        if variant == "tune":
            want(code == 0 and m["ok"] and not hard, "tune: exit %d, %r" % (code, [f["text"] for f in hard]))
            want(all(gr["inside"] == gr["total"] for gr in tu["groups"].values()) and not tu["missing"],
                 "tune: groups %r" % ({k: (v["inside"], v["total"], v["missing"]) for k, v in tu["groups"].items()},))
        else:
            gl = {n: (tu["natural"][n], v["length"]) for n, v in L["nets"].items()}
            want(gl == TUNE_LEN, "short: lengths changed:\nTUNE_LEN = %r" % (gl,))
            bl = [(x["net"], x["kind"], x["side"], x["humps"], x["amp"], x["pitch"]) for x in tu["blocks"]]
            want(bl == TUNE_BLOCKS, "short: blocks changed:\nTUNE_BLOCKS = %r" % (bl,))
            want(code == 1 and len(hard) == 1 and hard[0]["kind"] == "TUNE" and "FMC_A3: missing 9.145 mm" in hard[0]["text"],
                 "short: exit %d, hard findings %r" % (code, [f["text"] for f in hard]))
            hand = tu["groups"]["hand"]
            miss = hand["target"] - L["drc"]["FMC_A3"]
            want(abs(miss - tu["missing"]["FMC_A3"]) <= 0.001 and hand["inside"] == 3 and hand["total"] == 4,
                 "short: missing %r against target - DRC length %.4f" % (tu["missing"], miss))

    # humps=n (tune.py): a site that must hold exactly n humps; D10 needs 0.2422, one hump at amp adds 0.7425
    os.environ["BUSROUTE_BENCH"] = "humps"
    m, code = job.run(rt, fast=True, log=quiet)
    if "error" in m:
        want(False, "humps: could not be built: %s" % m["error"])
    else:
        tu = m["tuning"]
        bl = [(x["net"], x["kind"], x["side"], x["humps"], x["amp"]) for x in tu["blocks"] if x["net"] == "FMC_D10"]
        note = [f["text"] for f in m["findings"] if f["kind"] == "NOTE" and "humps=1" in f["text"]]
        d10 = tu["groups"]["lane1"]["nets"]["FMC_D10"]
        want(code == 0 and bl == [("FMC_D10", "single", "L", 1, 0.5)] and len(note) == 1 and "0.500 more than the need 0.242" in note[0]
             and abs(d10["length"] - 23.2203) < 1e-3 and d10["to_window"] > 0,
             "humps: exit %d, D10 blocks %r, notes %r, D10 %r" % (code, bl, note, d10))
    # a reference group (the reference summed over two nets, lengthened first; then the members) and an obstacle
    # board (TUNE_OBSTACLES): built without and with the obstacle, which moves A2's block
    od = os.path.join(tt, "obst")
    os.makedirs(od)
    ob = pcbnew.LoadBoard(os.path.join(tt, "bench.kicad_pcb"))
    tr = pcbnew.PCB_TRACK(ob)
    tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(OX + OBST[0][0]), pcbnew.FromMM(OY + OBST[0][1])))
    tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(OX + OBST[1][0]), pcbnew.FromMM(OY + OBST[1][1])))
    tr.SetWidth(pcbnew.FromMM(0.1)); tr.SetLayer(pcbnew.F_Cu); tr.SetNet(ob.FindNet("GND")); ob.Add(tr)
    pcbnew.SaveBoard(os.path.join(od, "obst.kicad_pcb"), ob)
    got = {}
    for key, obst in (("ref", None), ("ref+obstacle", os.path.join(od, "obst.kicad_pcb"))):
        if obst:
            os.environ["BENCH_TUNE_OBSTACLES"] = obst
        else:
            os.environ.pop("BENCH_TUNE_OBSTACLES", None)
        m, code = build("ref", "out_" + key.replace("+", "_"))
        os.environ.pop("BENCH_TUNE_OBSTACLES", None)
        if "error" in m:
            want(False, "%s: could not be built: %s" % (key, m["error"]))
            continue
        hard = [f for f in m["findings"] if f["hard"]]
        c, tu, L = m["connectivity"], m["tuning"], m["length"]
        other = {k: v for k, v in c["drc_by_type_board"].items() if k not in IGNORE}
        want(code == 0 and m["ok"] and not hard and not other, "%s: exit %d, hard %r, DRC %r" % (key, code, [f["text"] for f in hard], other))
        g = tu["groups"]["hand"]
        ref_drc = L["drc"]["FMC_A3"] + L["drc"]["FMC_A2"]
        want(g.get("kind") == "ref" and abs(g["ref_natural"] - 38.6068) < 1e-3 and abs(g["ref_target"] - 42.9284) < 1e-3
             and abs(g["ref_length"] - g["ref_target"]) <= 1e-3 and abs(ref_drc - g["ref_length"]) <= 0.01
             and g["inside"] == g["total"] == 2 and abs(L["drc"]["FMC_A1"] - (g["ref_length"] - 16 + 0.3)) <= 0.01
             and abs(L["drc"]["FMC_A0"] - 30.1284) <= 0.01 and not tu["missing"],
             "%s: reference group %r, DRC A3 + A2 %.4f, A1 %.4f" % (key, {k: g.get(k) for k in ("ref_natural", "ref_target", "ref_length", "inside", "total", "missing")},
                                                               ref_drc, L["drc"]["FMC_A1"]))
        gm = tu["geometry"]
        want(gm["min_clr"] >= 0.19 and gm["max_height_spread"] <= 1e-4 and gm["max_joint_deg"] <= 0.01, "%s: arc geometry %r" % (key, gm))
        got[key] = [(x["net"], x["humps"], x["amp"], x["from"][0]) for x in tu["blocks"] if x["net"].startswith("FMC_A")]
    want(got == TUNE_REF, "ref: blocks changed:\nTUNE_REF = %r" % (got,))
    a2 = {k: [x for x in v if x[0] == "FMC_A2"] for k, v in got.items()}
    want(a2.get("ref") and a2.get("ref+obstacle") and a2["ref"][0][3] < OBST[0][0] and a2["ref+obstacle"][0][3] > OBST[1][0],
         "ref: the obstacle track did not move A2's block: %r" % (a2,))
    return time.time() - t0, budget_s


def midleg_board(tmp):
    """The board of bench_midleg.py in `tmp`: the empty six-layer board, outline 40 x 30, ground pours on L2 and L5, the
    rule area AREA, one round 0.5 mm L1 pad per PADS entry (footprint TPn, pad 1)."""
    from Tools.KiCadDesignTools.tests.busroute import bench_midleg as bm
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
    for a, c in (((0, 0), (40, 0)), ((40, 0), (40, 30)), ((40, 30), (0, 30)), ((0, 30), (0, 0))):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(*a)); s.SetEnd(V(*c))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1)); b.Add(s)
    name, (x0, y0, x1, y1) = bm.AREA
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name); z.SetLayerSet(pcbnew.LSET.AllCuMask())
    for f in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowZoneFills", "SetDoNotAllowFootprints"):
        getattr(z, f)(False)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        ch.Append(mm(OX + x), mm(OY + y))
    ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    for ref, (n, x, y) in bm.PADS.items():
        fp = pcbnew.FOOTPRINT(b); fp.SetReference(ref); fp.SetPosition(V(x, y))
        p = pcbnew.PAD(fp); p.SetNumber("1"); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        p.SetShape(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.PAD_SHAPE_CIRCLE)
        p.SetSize(pcbnew.PADSTACK.ALL_LAYERS, pcbnew.VECTOR2I(mm(0.5), mm(0.5)))
        p.SetLayerSet(pcbnew.PAD.SMDMask()); p.SetPosition(V(x, y)); p.SetNet(net(n)); fp.Add(p); b.Add(fp)
    for layer in (pcbnew.In1_Cu, pcbnew.In4_Cu):
        z = pcbnew.ZONE(b); z.SetZoneName("GND_%d" % layer); z.SetLayer(layer); z.SetNet(net("GND"))
        z.SetLocalClearance(mm(0.2)); z.SetMinThickness(mm(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((0.5, 0.5), (39.5, 0.5), (39.5, 29.5), (0.5, 29.5)):
            ch.Append(mm(OX + x), mm(OY + y))
        ch.SetClosed(True); z.Outline().AddOutline(ch); b.Add(z)
    pcbnew.SaveBoard(pcb, b)
    for ext in (".kicad_pro", ".kicad_dru"):
        shutil.copyfile(os.path.join(FIXTURE, "bench" + ext), os.path.join(tmp, "bench" + ext))
    shutil.copy(os.path.join(HERE, "bench_midleg.py"), os.path.join(tmp, "bench_midleg.py"))
    return pcb


def corners(pcb, nets):
    """{net: (corners that are not 45 degrees [(deg, (x, y))], segments shorter than min_seg [(mm, (x, y))], corners)} of the
    nets' L1 tracks on a built board: the tracks chained end to end (collinear pieces of two widths merged)."""
    import math
    b = Board(pcb, (OX, OY))
    out = {}
    for n in nets:
        segs = [(tuple(round(v, 4) for v in a), tuple(round(v, 4) for v in c)) for t in b.tracks if t[0] == n and t[1] == "L1" for a, c in [(t[2], t[3])]]
        deg = {}
        for a, c in segs:
            deg[a] = deg.get(a, 0) + 1; deg[c] = deg.get(c, 0) + 1
        p = min(q for q, k in deg.items() if k == 1)
        chain, left = [p], list(segs)
        while left:
            s = next(s for s in left if p in s)
            left.remove(s); p = s[1] if s[0] == p else s[0]; chain.append(p)
        pts = [chain[0]]
        for q in chain[1:]:                                 # merge collinear pieces
            if len(pts) > 1 and abs((pts[-1][0] - pts[-2][0]) * (q[1] - pts[-1][1]) - (pts[-1][1] - pts[-2][1]) * (q[0] - pts[-1][0])) < 1e-6:
                pts[-1] = q
            else:
                pts.append(q)
        bad, short = [], []
        for a, c, d in zip(pts, pts[1:], pts[2:]):
            ang = math.degrees(math.atan2(d[1] - c[1], d[0] - c[0]) - math.atan2(c[1] - a[1], c[0] - a[0])) % 360
            ang = min(ang, 360 - ang)
            if abs(ang - 45) > 0.01:
                bad.append((round(ang, 2), c))
        for a, c in zip(pts, pts[1:]):
            if math.dist(a, c) < 0.1 - 1e-6:
                short.append((round(math.dist(a, c), 4), a))
        out[n] = (bad, short, len(pts) - 2)
    return out


# Mid-leg spans (bench_midleg.py): the nets and their lengths (geometry, pinned), the must-fail variants with their text.
# By hand: D0 = 4 (TP1 east) + 5.4 sqrt2 (south-east to its lane at (22.4, 9.9)) + 11.2 + 0.9 sqrt2 (up to TP4) = 24.1095;
# D3 = 2 + sqrt2 (TP7 onto its lane at (10, 12.6)) + 4.2486 + 2 sqrt2 (leg 1 at x + y = 26.8486) + 5.3026 + 0.2 sqrt2 (its widen
# jog from x 21.5512: 0.2 + 0.6 (sqrt2 - 1) + 2 units before 22.0) + 4.2488 + sqrt2 + 2 (off its lane at (26, 10.8) to TP8) = 23.7397
MID_NETS = ["FMC_D0", "FMC_D1", "FMC_D2", "FMC_D3", "FMC_D4", "FMC_D5", "VDD_X", "FMC_D6"]
MID_LEN = {'FMC_D0': 24.1095, 'FMC_D1': 31.5355, 'FMC_D2': 31.7841, 'FMC_D3': 23.7397, 'FMC_D4': 33.9054, 'FMC_D5': 33.3255, 'VDD_X': 32.8284,
           'FMC_D6': 33.3503}
MID_FAIL = {"early": "join: FMC_D0 meets its lane in main on leg 2 at station 6.4000, 0.6000 mm before its span starts (station 7.0000)",
            "reversed": "main: span of FMC_D0 runs backwards",
            "beyond": "main: span of FMC_D3: station 20 on leg 2 is outside the leg (0 .. 16.0000 mm)",
            "cross": "main: FMC_D2 leaves inside a leg across the present lane FMC_D3 on L1",
            "nowiden": "PITCH main leg 2 (E): lanes FMC_D0 | FMC_D1 are 0.1000 mm centre to centre, 0.2286 needed",
            "mix_pitch": "PITCH mix leg 0 (E): lanes FMC_D5 | VDD_X are 0.3200 mm centre to centre, 0.3302 needed (track 0.2032 + clearance 0.127 "
                         "outside the rule areas): 0.0102 mm missing"}


def mid_leg(tmp, want):
    """The mid-leg spans and the mixed widths (bench_midleg.py; see the module text). -> seconds."""
    t0 = time.time()
    d = os.path.join(tmp, "midleg")
    os.makedirs(d)
    pcb = midleg_board(d)
    rf = os.path.join(d, "bench_midleg.py")
    log = []
    os.environ["BUSROUTE_BENCH"] = "ok"
    m, code = job.run(rf, out=os.path.join(d, "out"), pictures=False, log=log.append)
    if "error" in m:
        want(False, "midleg: could not be built: %s" % m["error"])
        return time.time() - t0
    hard = [f for f in m["findings"] if f["hard"]]
    c, L = m["connectivity"], m["length"]
    other = {k: v for k, v in c["drc_by_type_board"].items() if k not in IGNORE and k != "missing_courtyard"}   # TP*: made without one
    want(code == 0 and m["ok"] and not hard, "midleg: exit %d, hard findings %r" % (code, [f["text"] for f in hard]))
    want(not other and c["drc_unconnected_board"] == 0 and c["pcbnew"]["fully_connected"] == len(MID_NETS) and m["written"]["matches_model"],
         "midleg: DRC %r, unconnected %d, connected %r" % (other, c["drc_unconnected_board"], c["pcbnew"]))
    dd = L["max_abs_geometry_minus_drc"]
    want(dd is not None and dd <= 0.002, "midleg: geometry against DRC lengths: max %r" % dd)
    got = {n: v["length"] for n, v in L["nets"].items()}
    want(got == MID_LEN, "midleg: lengths changed:\nMID_LEN = %r" % (got,))
    ts = m["shape"]["track_shape"]
    want(all(ts[k] == 0 for k in ("off-grid", "staircase", "sharp", "tiny")), "midleg: track_shape %r" % (ts,))
    cs = corners(os.path.join(d, "out", "bench.kicad_pcb"), MID_NETS)
    want(all(not b and not s for b, s, _ in cs.values()) and cs["FMC_D3"][2] == 8, "midleg: corners other than 45 degrees or short segments %r "
         "(FMC_D3: 8 corners, two at each end and at each leg corner, two in its jog)" % ({n: v for n, v in cs.items() if v[0] or v[1] or n == "FMC_D3"},))
    for v, text in MID_FAIL.items():
        os.environ["BUSROUTE_BENCH"] = v
        lv = []
        mv, cv = job.run(rf, fast=True, log=lv.append)
        e = (mv.get("error") or "") + "\n".join(lv)
        want(cv == 2 and text in e and (v not in ("nowiden", "mix_pitch") or mv.get("error_type") == "PitchError"),
             "midleg %s: exit %d, %r" % (v, cv, e[-800:]))
        if v == "mix_pitch":                                # the signal pair beside it at 0.24 (< 0.3302) is not reported
            want("FMC_D4 | FMC_D5" not in e and "VDD_X | FMC_D6" not in e, "midleg mix_pitch: other pairs reported %r" % e[-800:])
    return time.time() - t0


# Nets with three pads (bench_multipad.py): net -> (pads (U1 ball, U2 ball), the third pad, length by hand (mm)).
MULTI = {"TEE": (("F15", "A1"), ("U2", "A3"), 13.5542), "DAISY": (("F15", "A1"), ("U2", "B1"), 8.0299)}
BOARD_TOML = ('[board]\nname = "bench"\norigin = [100.0, 100.0]\n\n[layers]\nroles = ["signal", "ground", "signal", "signal", "power", "signal"]\n\n'
              '[copper]\nsketch = "copper.sketch"\n')
SKETCH = "planes L2 L5\nplane_clearance 0.15\n"      # the plane clearance a via field's antipads are reckoned with
# A per-net via limit by net name (the bench's own rule, after the project's: it wins): FMC_D11 has 2 vias.
VIA_RULE = '\n(rule "bench_via_d11"\n  (condition "A.NetName == \'FMC_D11\'")\n  (constraint via_count (max 1)))\n'


def multi_pad(tmp, want):
    """Nets with three pads, the origin from board.toml, limits by net name (see the module text). -> seconds."""
    t0 = time.time()
    quiet = lambda *a: None
    for net, (balls, third, length) in MULTI.items():
        d = os.path.join(tmp, "mp_" + net.lower())
        os.makedirs(d)
        make_board(d, {net: balls}, {net: [third]})
        shutil.copy(os.path.join(HERE, "bench_multipad.py"), os.path.join(d, "bench_multipad.py"))
        rf = os.path.join(d, "bench_multipad.py")
        variant = "tee" if net == "TEE" else "daisy"
        os.environ["BUSROUTE_BENCH"] = variant
        m, code = job.run(rf, out=os.path.join(d, "out"), pictures=False, log=quiet)
        if "error" in m:
            want(False, "%s: could not be built: %s" % (variant, m["error"]))
            continue
        hard = [f for f in m["findings"] if f["hard"]]
        c, L = m["connectivity"], m["length"]
        other = {k: v for k, v in c["drc_by_type_board"].items() if k not in IGNORE}
        want(code == 0 and m["ok"] and not hard, "%s: exit %d, hard findings %r" % (variant, code, [f["text"] for f in hard]))
        if net == "TEE":                                    # the fork at the via: listed (RTE-11 declared exception)
            notes = [f["text"] for f in m["findings"] if f["kind"] == "NOTE" and "fork" in f["text"]]
            want(len(notes) == 1 and "3 tracks fork at the via at (24.6000, 9.0000) (1 on L1, 2 on L3)" in notes[0],
                 "tee: fork notes %r" % (notes,))
        want(not other and c["drc_unconnected_board"] == 0 and c["pcbnew"]["fully_connected"] == 1 and m["written"]["matches_model"],
             "%s: DRC %r, unconnected %d, connected %r" % (variant, other, c["drc_unconnected_board"], c["pcbnew"]))
        got, drc = L["nets"].get(net, {}).get("length"), L["drc"].get(net)
        want(got is not None and abs(got - length) <= 1e-4, "%s: length %r, by hand %.4f" % (variant, got, length))
        want(drc is not None and got is not None and abs(got - drc) <= 0.002, "%s: geometry %r against DRC %r" % (variant, got, drc))
        if net != "TEE":
            continue
        tee_len = got
        for v, kind, needle in (("tee_track", "CORNER", "3 tracks fork on L1 at (23.3000, 9.8000) on the line"),
                                ("tee_open", "PATH", "U2.A3"), ("tee_mid", "PATH", "between two of its points")):
            os.environ["BUSROUTE_BENCH"] = v
            mv, cv = job.run(rf, fast=True, log=quiet)
            pf = [f["text"] for f in mv.get("findings", []) if f["kind"] == kind and f["hard"]]
            want(cv == 1 and any(needle in t for t in pf), "%s: exit %d, %s findings %r" % (v, cv, kind, pf))
        want(m["profile"]["plane_clr"] == 0.2, "tee: plane_clr without a copper sketch %r" % m["profile"].get("plane_clr"))
        open(os.path.join(d, "board.toml"), "w", encoding="utf-8").write(BOARD_TOML)
        open(os.path.join(d, "copper.sketch"), "w", encoding="utf-8").write(SKETCH)
        os.environ["BUSROUTE_BENCH"] = "tee_toml"
        mv, cv = job.run(rf, fast=True, log=quiet)
        want(cv == 0 and mv.get("length", {}).get("nets", {}).get("TEE", {}).get("length") == tee_len,
             "tee_toml (origin from board.toml): exit %d, %r" % (cv, mv.get("error") or mv.get("length", {}).get("nets")))
        want(mv.get("profile", {}).get("plane_clr") == 0.15, "tee_toml: plane_clr from the copper sketch %r" % mv.get("profile", {}).get("plane_clr"))
        os.environ["BUSROUTE_BENCH"] = "tee_clash"
        mv, cv = job.run(rf, fast=True, log=quiet)
        want(cv == 2 and "board.toml" in (mv.get("error") or ""), "tee_clash (ORIGIN against board.toml): exit %d, %r" % (cv, mv.get("error")))
    # limits by net name: the bench's rule file limits FMC_D* to 3 vias and each byte lane's skew by NetName conditions
    pcb = os.path.join(tmp, "bench.kicad_pcb")
    from Tools.KiCadDesignTools.routing.busroute import Profile
    pr = Profile.from_project(pcb)
    lim = (pr.limit("FMC_D3", "via_max"), pr.limit("FMC_D9", "skew_max"), pr.limit("FMC_D3", "length_max"), pr.limit("TEE", "via_max"))
    want(lim == (3, 1.27, 60.0, None), "profile limits by net name: %r" % (lim,))
    d = os.path.join(tmp, "via_d11")
    os.makedirs(d)
    for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru"):
        shutil.copy(os.path.splitext(pcb)[0] + ext, os.path.join(d, "bench" + ext))
    open(os.path.join(d, "bench.kicad_dru"), "a", encoding="utf-8", newline="\n").write(VIA_RULE)
    shutil.copy(os.path.join(HERE, "bench_routes.py"), os.path.join(d, "bench_routes.py"))
    os.environ["BUSROUTE_BENCH"] = "hand"
    mv, cv = job.run(os.path.join(d, "bench_routes.py"), fast=True, log=quiet)
    vf = [f["net"] for f in mv.get("findings", []) if f["kind"] == "VIAS"]
    want(cv == 1 and vf == ["FMC_D11"] and mv.get("vias", {}).get("over_limit") == ["FMC_D11"],
         "via limit by net: exit %d, VIAS %r, over_limit %r" % (cv, vf, mv.get("vias", {}).get("over_limit")))
    return time.time() - t0


def main(argv):
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="busroute_")
    fails, times = [], {}

    def want(ok, text):
        if not ok:
            fails.append(text)
    try:
        # LEN_MAX as a dict (per-net caps, the class limit for the others; stop 7 c9)
        from Tools.KiCadDesignTools.routing.busroute.checks import length_findings

        class _P:
            def limit(self, n, key):
                return 30.0
        lf = length_findings(_P(), {"A": {"length": 40.0}, "B": {"length": 40.0}, "C": {"length": 20.0}}, {"len_max": {"A": 100.0}})
        want([f["net"] for f in lf] == ["B"], "LEN_MAX dict: %r" % (lf,))
        lf = length_findings(_P(), {"A": {"length": 40.0}}, {"len_max": 50.0})
        want(lf == [], "LEN_MAX number: %r" % (lf,))
        pcb = make_board(tmp)
        o1, o2, oa, ob = (os.path.join(tmp, d) for d in ("out1", "out2", "outA", "outB"))
        m, code, log = run(tmp, "ok", o1, pictures=True)
        if "error" in m:
            want(False, "the benchmark routes could not be built: " + m["error"])
            raise StopIteration
        hard = [f for f in m["findings"] if f["hard"]]
        want(not hard, "geometry findings: " + "; ".join("%s %s" % (f["kind"], f["text"]) for f in hard))
        c = m["connectivity"]
        left = {k: v for k, v in c["drc_by_type_group"].items() if k not in IGNORE}
        want(not left, "DRC items on the group: %r %r" % (left, [i for i in c["drc_group_items"] if i["type"] in left][:6]))
        want(c["drc_unconnected_group"] == 0 and c["pcbnew"]["fully_connected"] == 12, "connectivity: %r, DRC unconnected %d" % (c["pcbnew"], c["drc_unconnected_group"]))
        other = {k: v for k, v in c["drc_by_type_board"].items() if k not in IGNORE}
        want(not other and c["drc_unconnected_board"] == 0, "DRC items on the board: %r, unconnected %d" % (other, c["drc_unconnected_board"]))
        want(m["rules"]["canary"] and m["rules"]["canary"]["ok"], "rule canary: %r" % (m["rules"],))
        want(m["written"]["matches_model"], "the board file does not hold the copper the model has")
        d = m["length"]["max_abs_geometry_minus_drc"]
        want(d is not None and d <= 0.002 and not m["length"]["not_measured_by_drc"], "geometry against DRC lengths: max %r, unmeasured %r" % (d, m["length"]["not_measured_by_drc"]))
        got = {n: (v["length"], v["vias"]) for n, v in m["length"]["nets"].items()}
        want(got == EXPECT, "lengths / vias changed:\nEXPECT = %r" % (got,))
        lanes = "\n".join(n for n in m["notes"])
        want(lanes == LANES, "fan-out lanes / via field changed:\nLANES = %r" % (lanes,))
        ts = m["shape"]["track_shape"]
        want(all(ts[k] == 0 for k in ("off-grid", "staircase", "sharp", "tiny")), "track_shape: %r" % ({k: ts[k] for k in ("off-grid", "staircase", "sharp", "crowded", "tiny")},))
        want(m["vias"]["stitching"] == 4 and m["vias"]["max"] == 2 and not m["vias"]["over_limit"], "vias: %r" % (m["vias"],))
        want(m.get("slots") == {"limit": None, "chains": []} and m["profile"]["slot_max"] is None, "slots: %r, profile slot_max %r" % (
            m.get("slots"), m["profile"].get("slot_max")))
        want(code == 0 and m["ok"], "the full build did not pass (exit %d)" % code)
        from Tools.KiCadDesignTools.routing.busroute import band_metrics          # issue 88: a row per bundle and layer
        bands = [(b["band"], b["layer"]) for b in m.get("bands", [])]
        tri = lambda r: (r["gap_variation"], r["width_consistency"], r["area_ratio"])
        on_file = [tri(band_metrics.band_metrics(m["written"]["file"], b["layer"], b["nets"])) for b in m.get("bands", [])]
        want(bands == [("south", "L1"), ("trunk", "L1"), ("under", "L4"), ("top", "L1")]
             and [tri(r) for r in m["bands"]] == BANDS == on_file and m["bands"][3]["gap"]["samples"] == 0,
             "band rows: %r; from the model %r, from the board file %r, expected %r" % (bands, [tri(r) for r in m.get("bands", [])], on_file, BANDS))
        want(len(m.get("pictures", [])) == 4 and all(os.path.getsize(os.path.join(o1, p)) > 20000 for p in m["pictures"]), "pictures: %r" % (m.get("pictures"),))

        m2, code2, _ = run(tmp, "ok", o2)
        same = open(os.path.join(o1, "bench.kicad_pcb"), "rb").read() == open(os.path.join(o2, "bench.kicad_pcb"), "rb").read()
        want(same and code2 == 0 and m2["length"]["nets"] == m["length"]["nets"], "a second build is not identical")

        ma, codea, _ = run(tmp, "main10", oa)              # the bundle nets alone, then the hand nets onto that board
        shutil.copy(os.path.join(HERE, "bench_routes.py"), os.path.join(oa, "bench_routes.py"))
        mb, codeb, _ = run(oa, "hand", ob)
        want(codea == 0 and codeb == 0, "group builds: exit %d and %d" % (codea, codeb))
        want(copper(os.path.join(ob, "bench.kicad_pcb")) == copper(os.path.join(o1, "bench.kicad_pcb")), "two group builds do not give the copper of the single build")
        want(mb.get("connectivity", {}).get("drc_by_type_board", {}).keys() <= IGNORE.keys() and mb["connectivity"]["drc_unconnected_board"] == 0,
             "DRC after the two group builds: %r" % (mb.get("connectivity", {}).get("drc_by_type_board"),))

        # a shared group (SHARED, chains, piece width): GND ties on the single build's board, built twice in place
        os_ = os.path.join(tmp, "outS")
        os.makedirs(os_)
        for ext in (".kicad_pcb", ".kicad_pro", ".kicad_dru", ".busroute.json"):
            shutil.copy(os.path.join(o1, "bench" + ext), os.path.join(os_, "bench" + ext))
        shutil.copy(os.path.join(HERE, "bench_ties.py"), os.path.join(os_, "bench_ties.py"))
        spcb = os.path.join(os_, "bench.kicad_pcb")
        before = copper(spcb)
        r1 = job.run(os.path.join(os_, "bench_ties.py"), write_board=True, out=os.path.join(tmp, "outS_m"), pictures=False, log=lambda *a: None)
        b1 = open(spcb, "rb").read()
        r2 = job.run(os.path.join(os_, "bench_ties.py"), write_board=True, out=os.path.join(tmp, "outS_m"), pictures=False, log=lambda *a: None)
        b2 = open(spcb, "rb").read()
        after = copper(spcb)
        gv = lambda c: sorted(v for v in c[1] if v[0] == "GND")
        new_t = sorted(set(after[0]) - set(before[0]))
        want(r1[1] == 0 and r2[1] == 0, "shared group: exit %d / %d, %r" % (r1[1], r2[1], [f["text"] for f in r1[0].get("findings", []) if f.get("hard")][:4]))
        want(b1 == b2, "shared group: a second build in place changed the board")
        want(set(before[0]) <= set(after[0]) and set(gv(before)) <= set(gv(after)) and len(gv(after)) == len(gv(before)) + 2,
             "shared group: the main group's copper or its ground vias did not stay (GND vias %d -> %d)" % (len(gv(before)), len(gv(after))))
        want(sorted(t[4] for t in new_t if t[1] == "L1") == [0.25, 0.3048] and len(new_t) == 5, "shared group: new tracks %r" % (new_t,))
        want([t[4] for t in new_t if t[1] == "L6" and t[2][1] < 8.0] == [0.2], "shared group: the piece inside BGA_MCU is not 0.2 wide (area_free_classes) %r" % (new_t,))
        want(r1[0].get("shape", {}).get("track_shape", {}).get("off-grid") == 0, "shared group: track_shape off-grid %r" % (r1[0].get("shape", {}).get("track_shape"),))

        neg = {}
        for v in ("order", "pitch", "viapad", "channel"):
            mv, cv, lv = run(tmp, v, fast=True)
            neg[v] = (mv, cv, lv)
        mv, cv, lv = neg["order"]
        kinds = {f["kind"] for f in mv.get("findings", []) if f["hard"]}
        want(cv == 1 and "ORDER" in kinds and "CROSS" in kinds and "lane FMC_D2 is left of lane FMC_D1 in the bundle but its terminal" in lv, "negative case order: exit %d\n%s" % (cv, lv[-1500:]))
        mv, cv, lv = neg["pitch"]
        want(cv == 2 and mv.get("error_type") == "PitchError" and "PITCH trunk leg 1 (SE): lanes FMC_D0 | FMC_D1 are 0.2000 mm centre to centre, 0.2286 needed" in lv
             and "0.0286 mm missing" in lv, "negative case pitch: exit %d\n%s" % (cv, lv[-1500:]))
        mv, cv, lv = neg["viapad"]
        want(cv == 1 and any(f["kind"] == "VIAPAD" and "is on pad U2.B1" in f["text"] for f in mv.get("findings", [])), "negative case viapad: exit %d\n%s" % (cv, lv[-1500:]))
        chain = [{"bundle": "under", "leg": 2, "vias": 4, "from": "FMC_D6", "to": "FMC_D9", "length": 1.9369}]
        mv, cv, lv = run(tmp, "slot", fast=True)
        want(cv == 0 and mv.get("slots") == {"limit": None, "chains": chain} and not any(f["kind"] == "SLOT" for f in mv.get("findings", []))
             and "[槽] 换层过孔阵的避让连成的槽 1 条，最长 1.94 mm" in lv, "plane slots without a limit: exit %d, slots %r\n%s" % (cv, mv.get("slots"), lv[-800:]))
        mv, cv, lv = run(tmp, "slot_limit", fast=True)
        want(cv == 1 and mv.get("slots") == {"limit": 1.5, "chains": chain}
             and [f["kind"] for f in mv.get("findings", []) if f["hard"]] == ["SLOT"] and "merge into a slot 1.94 mm long" in lv,
             "plane slots with PROFILE slot_max 1.5: exit %d, slots %r\n%s" % (cv, mv.get("slots"), lv[-800:]))
        mv, cv, lv = neg["channel"]
        want(cv == 2 and any(f["kind"] == "CHANNEL" and "U1.P14" in f["text"] and "already carries FMC_D1 (N14)" in f["text"] for f in mv.get("findings", [])),
             "negative case channel: exit %d\n%s" % (cv, lv[-1500:]))

        # obstacles of the fast check: a second pad with the same number (shield tabs) and a keep-out inside a footprint
        oo = os.path.join(tmp, "outO")
        os.makedirs(oo)
        for ext in (".kicad_pro", ".kicad_dru"):
            shutil.copy(os.path.join(tmp, "bench" + ext), os.path.join(oo, "bench" + ext))
        obst_board(pcb, os.path.join(oo, "bench.kicad_pcb"))
        shutil.copy(os.path.join(HERE, "bench_obstacles.py"), os.path.join(oo, "bench_obstacles.py"))
        lo = []
        mo, co = job.run(os.path.join(oo, "bench_obstacles.py"), fast=True, log=lo.append)
        fo_ = [f for f in mo.get("findings", []) if f["hard"]]
        want(co == 1 and any(f["kind"] in ("GAP", "HOLE") and "pad X1.SH" in f["text"] and f["at"] and abs(f["at"][1] - 12.4) < 0.6 for f in fo_)
             and any(f["kind"] == "KEEPOUT" and "X1:contact" in f["text"] for f in fo_),
             "obstacles: exit %d, findings %r" % (co, [f["text"] for f in fo_]))
        # the length verdict: only nets with a length rule decide; the others are notes
        from Tools.KiCadDesignTools.routing.busroute import metrics as bm
        lcv = bm.length_check({"FMC_D0": 0.001, "CANH": 1.65, "VDDCR": -0.033}, {"FMC_D0"})
        lcf = bm.length_check({"FMC_D0": 0.01, "CANH": 0.0}, {"FMC_D0"})
        want(lcv["ok"] and list(lcv["notes"]) == ["CANH", "VDDCR"] and not lcf["ok"] and lcf["max_ruled"] == 0.01,
             "length verdict: %r / %r" % (lcv, lcf))

        # fan-out options: a per-ball inner layer ("@L6") and routes drawn before as obstacles (keep)
        from Tools.KiCadDesignTools.routing.busroute import Fanout, Profile
        bb = Board(pcb, (OX, OY))
        fo = Fanout(bb, Profile.from_project(pcb), "U1")
        r1 = fo.escape({"L12": "E:via@L6", "M12": "E:via"}, inner="L4")
        l12, m12 = r1.leads.get("L12"), r1.leads.get("M12")
        want(l12 is not None and m12 is not None and l12.layer == "L6" and m12.layer == "L4" and l12.pieces[-1][0] == "L6",
             "fan-out @layer: %s" % r1.text())
        if l12 is not None:
            r2 = fo.escape({"L12": "E:via@L6"}, inner="L4", keep={"FMC_D10": [("via", l12.via)]})
            l2 = r2.leads.get("L12")
            want((l2 is None and "L12" in r2.refused) or (l2 is not None and l2.via != l12.via),
                 "fan-out keep: the via of another net at %r did not move the dog-bone (%s)" % (l12.via, r2.text()))

        # plane layers (type power in the layer table: L2 ground, L5 power since 2026-11-23) take no tracks; L3 is a
        # routing layer like L4
        from Tools.KiCadDesignTools.routing.busroute.routes import resolve
        from Tools.KiCadDesignTools.routing.busroute.geom import RouteError
        pr = Profile.from_project(pcb)
        want(bb.planes == {"L2", "L5"}, "plane layers of the bench board: %r" % (bb.planes,))
        try:
            resolve(bb, pr, {"FMC_D10": [("L5", [(5.0, 30.0), (6.0, 30.0)])]}, open_ok=True)
            want(False, "a track on the plane layer L5 was accepted")
        except RouteError as e:
            want("plane layer" in str(e), "a track on L5: %s" % e)
        try:
            resolve(bb, pr, {"FMC_D10": [("L3", [(5.0, 30.0), (6.0, 30.0)])]}, open_ok=True)
        except RouteError as e:
            want(False, "a track on the routing layer L3 was refused: %s" % e)

        times["multi"] = multi_pad(tmp, want)
        times["midleg"] = mid_leg(tmp, want)
        times["tune"], times["budget"] = tuning(tmp, want)
    except StopIteration:
        pass
    finally:
        keep = "--keep" in argv or fails
        if fails:
            print("FAIL busroute (%d); temp dir kept: %s" % (len(fails), tmp))
            print("\n".join("  " + f for f in fails))
        else:
            print("OK busroute: 12 nets (ring 0-3 fan-out, bundle with corner and per-leg gaps, join, via field), DRC clean, "
                  "geometry = DRC lengths, 2 builds identical, 2 groups = 1 build, 4 negative cases, plane slots (no limit; PROFILE limit), obstacles (shield tab, footprint keep-out), "
                  "length verdict, fan-out @layer and keep, a shared group of ties, 3-pad nets (tee at a via, daisy chain, 3 must-fail; origin from board.toml; limits by net name) %.0f s; " % times.get("multi", 0) +
                  "mid-leg spans (JOIN with widen, pad in / out, mixed widths per pair, 6 must-fail) %.0f s; " % times.get("midleg", 0) +
                  "tuning (bundle slots, bump, free site both-sided, raised amp, missing, humps=n, summed reference group, obstacle board, budget %.1f s) %.0f s; %.0f s%s" % (
                      times.get("budget", 0), times.get("tune", 0), time.time() - t0, "; kept " + tmp if keep else ""))
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
