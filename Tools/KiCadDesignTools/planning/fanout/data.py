"""The fan-out problem as data: a board folder's `fan.toml`, `board.toml` and the geometry (bga_dump's geo.json) read
into one `Problem`, checked. Pure Python (no pcbnew, no numpy): the solver worker, the product check and the report
all start from here.

fan.toml (every key; a `[bga.<ref>]` table per BGA to fan out, everything else optional):

    geo = "out/plan/geo.json"        # planning.bga_dump's output, relative to the board folder (the default); the
                                     # tool reads `pads` (ref, num, net, pos, r, layers) and `rules` (area_values
                                     # {area: {w, w_max, clr, via}} with `areas`: a BGA takes the values of the area
                                     # that holds its balls; else the one set w_area, clr_area, via_area; and
                                     # hole_clr): a hand-made file with those keys does as well.
                                     # The geometry step also reads `areas` ({name: {"rect": [x0, y0, x1, y1]}}, the
                                     # board's rule areas) and `rules` extend, min_seg
    [solve]
    seed = 1                         # the solver's random seed; threads: at most core.heavy's four cores. Both reach
    threads = 4                      # HiGHS 1.2 through scipy 1.13 but change nothing (issue 245: the same nodes and
                                     # answer with seed 0 / 1 / 2 / 3 / 99, threads 1 / 4; K338: scipy passes them on,
                                     # HiGHS 1.2 there honours only time_limit, node_limit, mip_rel_gap, presolve, disp)
    time = 300                       # seconds per solve (one BGA, one pass); at the limit the best found is written
    prove = "count"                  # "count": stop once no more balls can get out (the same data then give the same
                                     # product on any machine); "all": go on until the costs are minimal too
    cap_time = 120                   # (issue 186) seconds of the back-side capacitors' placing model, each of its
                                     # solves (absent: 120, at most `time`)
    route_time = 300                 # (issue 196 follow-up) seconds of the path step (one BGA, all its layers) in all: each
                                     # of its solves at most what is left (at least 30 s while some is left); once it is
                                     # spent the rounds that redo a layer (cells, wide crossings, split pairs) stop at the
                                     # last result and the "why not wide / why split" solves are skipped ("why":
                                     # "budget"), all listed in the product (`route_cut`). Absent: no limit (as before)
    lanes = "must"                   # (issue 211) with small_first = "lanes": which groups the planner lays: "must" the
                                     # required ones only (the others are tracks like any other, widened at the end as
                                     # without lanes), "all" every small supply (trial only: K244-K248), "choose"
                                     # (issue 247, with a [[cap]] part: the required ones laid as
                                     # with "must"; each best-effort group gets layouts of its own (lanes.choices: on
                                     # every layer of its entry, each via corner, a way that avoids the parts' sites
                                     # too) and the placing model with the parts takes one of them or none: the parts'
                                     # weighted count first, then the class-width length, then the costs; what it
                                     # takes is fixed as a required lane is, and gives way to a lost ball before a part;
                                     # issue 251: a low-priority ball only in the low-priority level, whose count
                                     # keeps each best-effort lane full, thin or released, then gives back what it can)
    lane_choices = 12                # (issue 247, with lanes = "choose") the layouts per best-effort group at most
    join_tie = false                 # (issue 252, with small_first = "lanes") two joined balls of a small supply (an
                                     # entry with join, orthogonal neighbours) may each keep a via of their own, tied on
                                     # the pad layer by a short track (the official boards' V17 + V18, U20 + U21), the
                                     # lane leaving from one of them: one more layout of the group beside its joins; the
                                     # second via is a via like any other (its site's cost), worth it where a back-side
                                     # part stands on it (or the lane gets longer). Absent / false: as before
    engine = "highspy"               # (issue 252) the placing model's count (class parts.count, also with limit = "nodes",
                                     # where scipy's is not solved) by the highspy package (HiGHS 1.16+), stopped at
                                     # engine_nodes (highs.HIGHSPY_NODES, about 15 minutes on the RK3568 copy) so two runs
                                     # give the same answer; run in this Python when it has highspy, else in the one
                                     # PCB_HIGHSPY_PY names (the worker keeps its scipy). Absent / "scipy": as before
    engine_nodes = 2000              # (issue 252, with engine = "highspy") that solve's node limit
    plane_move = "all"               # (issue 252) the low-priority counts (the parts' back-off, _low_count) and the
                                     # low-priority level's batches let every plane via move (to another of its sites;
                                     # the parts' vias stay), not only those at a low-priority ball's or pair's corners:
                                     # a part is taken away only for a ball that stays in with that freedom. Level 3
                                     # starts with the plane vias that count moved (the fewest, a second solve with
                                     # the count held; issue 275: not in level 3's own strict count, whose list is
                                     # the vias it moved) and takes every plane via free only when it falls short of the
                                     # count's number (said in the trace). Issue 263: a via the key frees takes no
                                     # site the high-priority level's pair units keep free (model._unit_ban); without
                                     # the back-off's list level 3 moves none (model.PLANE_NEED_LIST). Absent: as before
    lanes_back = "count"             # (issue 252, lanes = "choose") level 3 starts from the low-priority count's own
                                     # assignment (every ball it gets out, every best-effort lane released; the
                                     # back-off's strict count when the high-priority result and parts are the same,
                                     # else one on level 3's own) and puts the lanes back by yes / no questions with
                                     # that number held, each local (what lies within 3, then 5 pitches of the lane
                                     # free, the rest pinned): every lane once full (lanes far apart together), then
                                     # those still out wider and thin, then a second look where something moved;
                                     # each at its node cap (an unknown a no), all within a nominal budget. Absent:
                                     # batch 1 solves the lanes as choices of its count (the floor row held)
    neck_rounds = 3                 # (issue 204 part two) the neck guard's solves after the first at most (issue 213)
    small_window = "C"               # (issue 235 / 258) after the paths' rounds, the best-effort small supplies re-solved
                                     # window by window for the longest 0.2 corridors (planning.fanout.window), nothing
                                     # fixed inside a window (pairs, must lanes, via-only balls, tracks passing through,
                                     # parts' vias at their pose; step 7), a line not laid keeps nothing, the window's
                                     # paths as solved and the field outside frozen (step 8), a line on every layer of its
                                     # [[track]] entry (prefer: the assignment's); issue 258's lines: no two window tracks
                                     # cross at one lattice point, a box grown round a track that leaves it and comes
                                     # back, a laid lane laid again never shorter, another best-effort line released as it
                                     # is at a length cost, a window kept only when the field's thin length (below 0.2)
                                     # does not rise (equal: more share at 0.2; issue 288), every line not laid tried
                                     # again alone, with the lines holding it, then with a thin start, within
                                     # small_window_budget; the lines still not
                                     # laid listed (small_window.unlaid), the thin stretches (small_window.thin); the
                                     # geometry step's thin stretch runs on to the end of its straight. Absent / false: no
                                     # windows (a board that wants no widening step). (Issue 259: the variants "A" / "B",
                                     # the "relay" and small_window_hold / _thin / _frozen / _lines went.)
    small_window_budget = 900        # (issue 272, with small_window) the nominal seconds all the windows share (the first
                                     # pass and the lines tried again): the solves' nominal seconds (the virtual clock with
                                     # limit = "nodes", else the wall clock) plus window.MEASURE_S per measure; the window
                                     # under way when it runs out finishes. Absent: window.WINDOW_BUDGET (900, as before)
    unknown = "stop"                 # (issue 228) a solve the later steps hang on (the low-priority count before the
                                     # parts) that finds nothing in its time and in model.RETRY times it: "stop" the
                                     # assign step (exit 2, naming the solve), or "go" on without it (the product's
                                     # capacitors.low {"unknown": true}, a failure of its check)
    least_gap = 0.001                # (issue 241) the low-priority cost solve (below) stops once its relative gap
                                     # is below this (HiGHS mip_rel_gap; absent: 0, as before); a solution so stopped is
                                     # "within gap, used" after the same check as one at the time limit
    limit = "nodes"                  # (issue 245) "nodes": the same data and code give the same product on every run, on
                                     # a busy machine too: every solve stops on HiGHS's node limit instead of the wall
                                     # clock: its class's rate (node_rate) times the seconds it had (time, cap_time and
                                     # the model's own limits, as with "seconds"); the time limit is then NODE_SAFETY (6)
                                     # times those seconds, at least NODE_SAFETY_MIN (300), a safety only (a solve it
                                     # stops is listed in the product's `limit.safety`: that run may not repeat). Every
                                     # budget that counted the wall clock (the parts' neighbourhoods, cost windows and
                                     # back-off, the culprit search, the lanes giving way, the "alone" counts, the paths'
                                     # route_time, the low-priority cost squares, the lazy rows' rounds) counts nominal
                                     # seconds: per solve its seconds when it stopped at its node limit, else what such
                                     # a solve of its class took on the RK3568 copy (NODE_SECS) or its share of its
                                     # seconds by nodes, the more. The worker runs with PYTHONHASHSEED 0 unless set.
                                     # Absent / "seconds": the wall clock, as before (byte for byte)
    node_rate = { "parts.lns" = 30 } # (issue 245, with limit = "nodes") nodes per second of a solve class's limit instead of
                                     # data.NODE_RATE's (measured on the RK3568 copy); a class not listed takes its
                                     # parent's (the name before the last dot), else "other"; 0: the class is not solved
                                     # (as if it found nothing). Classes: NODE_RATE's keys
    least_nodes = 50                 # (issue 241, benchmarks) that cost solve stops after this many branch-and-bound
                                     # nodes too (HiGHS node_limit; a limit independent of the machine's speed). Absent: none
    plan = "file"                   # (issue 204 part two) the BGAs' [[block]] / [[reserve]] from fan_plan.toml beside
                                     # this file (planning.fanout.plan writes it from the [[supply]] entries); a
                                     # [[block]] or [[reserve]] written here as well is refused. Absent: as before
    small_first = false              # (issue 188) true: the [[track]] entries with width are the small supplies' level:
                                     # after the counting solve (and the capacitors) the small supplies alone are decided
                                     # (model.py: at least the count's high-priority balls out; most tracks at their class width,
                                     # then the shortest thin starts, then the shortest tracks; each lattice point theirs or
                                     # the others'), and their vias, layers, paths and widths stay through the solve with
                                     # the costs, the low-priority levels and the paths. Absent / false: as before.
                                     # "after_count" (issue 188, second round): the low-priority balls count
                                     # as much as the high-priority balls: first the count of the high-priority balls and the low-priority balls
                                     # together (nothing fixed, the high-priority balls' own count held) gives N; the small level
                                     # keeps both counts (the low-priority balls free to move, counted only) and takes what
                                     # width is left; the solve with the costs holds the low-priority balls where the small
                                     # level put them; the low-priority balls' own level decides them again, and its layer
                                     # solve ([cost] layer) runs at its time limit too.
                                     # "guided" (third round): the low-priority balls never enter the small level: the small
                                     # level alone first (only to learn the via sites its class width wants free, a must
                                     # track's weighing more), then the count of high-priority balls and low-priority balls (N) and, N
                                     # held, the fewest vias at those sites; then the small level again with the
                                     # low-priority balls and the signal balls held where that left them (model.py _guided)
                                     # "must" (fourth round): the count of the high-priority balls and low-priority balls together
                                     # (N), then a level of the must = true supplies alone (the other balls that need a
                                     # via keep a corner site in it), fixed; the high-priority balls counted again with that fix;
                                     # the other small supplies are best effort, routed as tracks. Fifth round: the
                                     # geometry step widens every small supply's pieces below its class width after
                                     # everything is drawn, as far as the copper beside them allows (geometry.widen_small)
                                     # "lanes" (issue 211): no small level is solved: lanes.py lays every small supply's
                                     # via site, layer and way out group by group (must first, the wider class first)
                                     # before the solves, keeps the via sites its class width needs free and checks by a
                                     # matching that every other ball keeps a site; the solves take that as fixed (a
                                     # group whose lane costs a high-priority ball its way out is released: a track like others);
                                     # the geometry step widens as with "must"
                                     # Always so since issue 259 (the keys of the other ways are refused, data.GONE):
                                     # the three levels (issue 243): 1. the high-priority balls as the high-priority
                                     # level solves them, the supply, ground and small-supply vias with them, no
                                     # back-side part and no lane; of it only the signal balls' via sites and layers
                                     # are kept; 2. the power level (lanes, the supply and ground vias again, the parts
                                     # and their back-off) with each level-1 ball's layer held and any of its own via
                                     # sites (model.LEVEL1_MOVE per ball on another site in the solves with the costs);
                                     # 3. the low-priority balls. Level 2's balls: data.power_level. (small_first = "must"
                                     # is refused, data.GONE.) The product's `levels`: per level balls, out, seconds, solves.
                                     # The low-priority cost solve (`least`: the count fixed, the fewest low-priority
                                     # vias, then [cost] ring / layer) at its time limit with a solution: used once the
                                     # low-priority count with every low-priority ball (and moved plane via) pinned
                                     # there has the same number out (else discarded, the product says why); with none,
                                     # solved again square by square from the count solution (model._least_windows);
                                     # no later call skipped; the product's solve.low.least_log lists each (issue 241).
                                     # The levels' models (not the low-priority count before the parts) know the paths'
                                     # rule for a pair unit's lone way (model._unit_nodes; issue 246, K340).
                                     # A block's neck (issue 204 / 213): a via of the net and another net's via that alone
                                     # pinch its way out below neck never stand together, in every model; judged by ball
                                     # (a supply ball has its way out when any via it reaches on the pad layer has one:
                                     # neck.ball_groups; a pinching pair is not kept apart where every ball that may use
                                     # the site has another corner site shared with a ball of its net); the guard after
                                     # the solve per ball; the products give both counts. The paths' rounds ban a lost
                                     # low-priority ball's choice (K323).
    [share]                          # two balls of one plane net on one via
    mode = "auto"                    # "never" | "auto" (only after a pass without sharing left something) | "always"
    balls = 2                        # balls per via
    max = 4                          # at most this many shared vias per BGA (absent: no cap)
    [cost]                           # what the objective weighs after the number of balls out (defaults in COST)
    share = 50.0                     # per shared via; for the nets of a [[bga.<ref>.plane]] entry: per ball more
                                     # than one on a via
    via = 5.0                        # per signal ball that takes a via
    target = 0.5                     # per mm between a stub and its group's target
    length = 0.1                     # per mm of path inside the ball field
    tied = 20.0                      # per ball of a [[bga.<ref>.plane]] net without a dog-bone of its own (issue 153)
    channel = 10.0                   # per via site of a soft power channel (mode = "avoid") that holds a via
    split = 200.0                    # per differential pair that leaves as two single tracks instead of one unit
                                     # (issue 160): far below a ball out, above every other cost
    pair_line = 20.0                 # (issue 222, with board.toml [[pairs.class]]) per pair whose two vias are not in
                                     # line at right angles to the side nearest its balls (a preference, not a rule)
    edge_site = 300.0                # (issue 161) per via on the outermost row of via sites (outside ring 1, any
                                     # net): on by default; above every other cost, far below a ball out, so that
                                     # this row holds a via only where a ball would not get out without it (the
                                     # report lists each one and what holds the ball's other sites)
    plane_via = 30.0                 # (issue 167) per via of a [[bga.<ref>.plane]] net; written (0 too) the ties of such
                                     # a net with reach may also be diagonal, through the empty via site between the two
                                     # balls (one diagonal per site; it closes the site's pad-layer node). Above `tied`
                                     # the vias go down to the entry's ratio and the rest hang on ties. Absent: neither
    layer = { L4 = 1 }               # (issue 167) the low-priority second solve: with their count proven, the same
                                     # count with the fewest low-priority vias, then the fewest low-priority balls on the layers
                                     # named (cost each); {} = the vias alone. Absent: no second solve. The high-priority balls
                                     # never change; at the time limit the counted assignment stays (the product says so)
    tie_gain = 0.05                  # (issue 169) every tie of a [[plane]] net with reach earns this (0: as before): a tie
                                     # no longer has to feed a ball, so the solver keeps the strips and the diagonal
                                     # sites between balls of one net free where nothing else needs them. Keep it below
                                     # what a signal pays to give way: [cost] via (5) over the ties one track can take
                                     # (about two per step it runs on the pad layer), and near [cost] length x pitch
                                     # (0.065 at 0.65 mm) if no track may take a longer way for it
    ring = [10, 10]                  # (issue 169) the low-priority second solve: a low-priority via of ring k weighs
                                     # ring[k - 1] (rings not listed: 1); written alone it starts that solve too
    thin = 150.0                     # (issue 178) per ball of a [[track]] wide = "unit" entry that leaves as a narrow
                                     # track: below split and a capacitor, above every other cost
    lane_site = 0.0                  # (issue 202; issue 211) the lanes planner's weight of each via site a lane keeps free
                                     # (lanes.Planner, plan.Planner: 1 when absent or 0), times the balls that still use
                                     # it (issue 259: the must level it was written for went)
    corridor = 1.0                   # (issue 226, with corridor_sites) per track of room a corridor position loses
                                     # (corridor_room: 3 for a via in one row of sites beside it or on its line, 6 for both
                                     # flank rows at 0.65 mm) per layer other than the pad layer: in the main model, the
                                     # placing model's cost with the capacitors and the low-priority count (far below
                                     # one low-priority ball there); below a ball, a part and a low-priority ball out, above the
                                     # tie-breakers. 0: the vias as before, the corridors reported
    ring_out = 0.0                   # (issue 211 round 4) a ground or supply ball of ring 1 with an outward via site:
                                     # each via of it at an inner corner of the field (not on the outermost row) costs
                                     # this in the first level, so that of two sites the same in everything else it
                                     # takes the outward one (the official boards: 1 of 38 ring-1 ground balls at an
                                     # inner corner) and leaves ring 2 its way out; keep it below every other cost (a
                                     # tie-break); 0: as before
    cap_own = 20.0                   # (issue 295, read only with a [[cap]] entry's ground = "own") per via of a part's
                                     # own (its ground pad's, no ball's) in the placing model: below a part (cap) and a
                                     # split pair; the main model takes a ball's via there when one can stand there
                                     # (a tie-break). Absent from the costs (and the fingerprint) unless written
    [geometry]                      # (issue 161) the geometry step's preferences
    space = 0.1016                   # track to track (centre distance less the width) where a strip or a cell has the
                                     # room; the rule area's clearance only where it has not. Absent: the clearance
                                     # everywhere (as before); a BGA whose rule area's clearance is this or more: no
                                     # effect. Issue 167: a cell that does not fit with it (or holds a segment below the
                                     # shortest) gives it up with the strips at its sides, else the layer does: any value
                                     # draws what the layer draws without it, or better
    lane_shift = 0.005               # (issue 177) a strip whose track at `wide` (or a [[track]] width) misses a pad or
                                     # via at one end by at most this much moves its lanes that much the other way where
                                     # that side has the room (absent: 0.005; 0: never). Only with `wide` or a [[track]]
                                     # width: a BGA without them is drawn as before
                                     # (issue 252, the user 2026-12-17; issue 259: always so, [geometry] fill went) the
                                     # [[plane]] entries' fill after every line is drawn and widened (nothing drawn yields
                                     # to a filled via), a site judged on the drawn copper only (pad, hole and joins the
                                     # rule clearances to everything on every layer; pads and stubs of the parts, not their
                                     # courtyards; no strip room, no plan-only or [[reserve]] margins); never the outermost
                                     # row, never outside the net's block or below a neck; the fan-out check's `fill` item
                                     # without the courtyard; the supplies' neck item after the widening too
    [reference.U1]                   # (issue 161) a reference board's numbers for the same part, compared in the
                                     # fan-out check's report (listed, never failed); each a number or a list (one per
                                     # reference board); the tool carries no reference board's numbers
    boards = ["LP4X", "EVB1"]        # names, in the order of the lists
    edge_vias = [0, 1]               # vias on the outermost row of via sites
    ring1_blocked = [0, 0]           # ring-1 slots (pad-layer strips between two ring-1 positions) with a via in front
    track_gap = [0.102, 0.102]       # least distance between a signal track and another net's track, same layer
    tol = 0.2                        # a number differs much when it lies more than tol (relative) outside the
                                     # references' range, and (counts) by more than 2
    rings = {"1": [87, 88]}          # signal balls straight from the pad on the pad layer, per ring
    [reference.U1.planes.GND]        # per plane net: vias of its balls, pieces of its balls on the pad layer, the
    vias = [179, 188]                # largest piece's balls; issue 179: the share of its pad-layer copper in the ball
    pieces = [14, 15]                # field on the 45 degree lines through the ball centres, the orthogonal ball-to-
    largest = [194, 193]             # ball ties, the length of its tracks thinner than `tie` (mm)
    on_lattice = [0.82, 0.83]
    ortho = [2, 2]
    thin_mm = [58.8, 48.9]
    block_centres = [14, 14]         # (issue 187) the centres of 2 x 2 blocks of the net's balls that hold a via of it
    [pairs]                          # (issue 160) how a differential pair leaves as one unit; which nets are pairs
                                     # is board.toml's [[pairs.group]] alone (any other key here is refused)
    join = 1.0                       # mm: each of the two tracks runs alone from its pad (or via) at most this far,
                                     # in lattice steps (join / pitch, at least one), to the point where they meet;
                                     # from there to the rule area's edge the pair is one track of width 2
    uncoupled = 1.0                  # mm: the fan-out check fails a pair one of whose tracks runs alone longer than
                                     # this; the assignment charges half a split for each way it estimates longer
    caps = { placed = [66, 61], in_pad = [15, 11], touch = [57, 54], stub = [53, 50] }
                                     # (issue 76) the back-side capacitors placed, and their pads joined to the via
                                     # inside the pad / touching it / by a stub; compared in the reports only
    small = { in_field = [0.9, 0.8], exit = [0.45, 0.4] }
                                     # (issue 178) the small supplies of wide = "unit" entries: the share of their length
                                     # inside the ball field at width or wider, and the exit width (median); compared in
                                     # the fan-out check's report only. Issue 188, the small level's: share = [0.87, 0.87]
                                     # the share of their length inside the field at 0.2 or wider, edge04 = [29, 30] the
                                     # tracks at least 0.4 wide where they cross the field's edge
    [caps]                           # (issue 76) the back-side capacitors of every [[bga.<ref>.cap]] entry (all optional;
                                     # without a [[cap]] entry nothing of it is read and the products stay as they were)
    stub_max = 1.0                   # mm: a pad's stub to its via on the capacitors' layer at most this long (outside the pad)
    stub_width = 0.254               # the stub's width; where it does not keep the clearance to the other pad, the rule
                                     # area's narrowest track (the report counts those)
    in_pad = true                    # a via's centre may lie in the pad (only where the via's copper fits in the pad)
    angles = [0, 45, 90, 135]        # the capacitors' turns tried (each also + 180: both polarities). Issue 186, per
                                     # package: angles = { default = [0, 90], "0201" = [0, 45, 90, 135] }: a key names
                                     # the footprints (the name after the library's ':') that hold it as a word
                                     # ("0201": RK_0201, C_0201_0603Metric; not the latter's "0603") or, with * ? [,
                                     # that match it; the others take default (absent: [0, 45, 90, 135]); a footprint
                                     # two keys name is refused
    per_via = { rail = 1, ground = 2 }   # capacitor pads on one via at most
    signal_rings = 4                 # the outermost rings whose back layer is the signals': a candidate reaching into them
                                     # pays [cost] cap_ring
    rounds = 3                       # rounds of moving the capacitors when the signals lose balls by them
    prune = { pair = 2, rail = 6, ground = 2 }   # (issue 186) the candidates kept (the cheapest that pass) per pair of
                                     # rail and ground via site, per rail via site, and the ground ways per position;
                                     # 0 keeps all (more candidates, a longer build and solve)
    # (issue 186; issue 259: always so, [caps] solve and backoff went) the placing model: the most capacitors first (its
    # bound in the product: no choice of the candidates places more; proven or at the time limit), a neighbourhood
    # search round the types left short, then their cost with that count held; the types left short get the candidates
    # `prune` rail cut off (once); a part tries other positions before it gives way to a ball; each part not placed is
    # judged alone (how many of its type fit with no other capacitor) and its blockers listed (the placed parts, the other
    # nets' vias). The "local" back-off: one lost ball a round (high-priority balls first, then the required low-priority
    # balls counted on the high-priority count), its culprit found (the placed parts that close its via site, then its
    # layer's edges near it, then the others within two pitches; each taken away alone and the count solved again, then
    # pairs, up to `culprits` together) and banned, the parts placed again with one count (the others held; the parts near
    # the lost ball and its culprits free to move, backoff_radius), all of it within 8 x [solve] cap_time, a low-priority
    # count 2 x cap_time; a ball pinned to the capacitors' layer keeps the via site and an open lattice edge it had without
    # capacitors from the start; a best-effort small supply's culprits banned at once like any other's
    culprits = 3                     # (issue 186, the back-off) the most placed parts taken away together
    per_via_free = { rail = 1, ground = 2 }   # (issue 186) pads a via takes before [cost] cap_share is paid for each
                                     # one more (per_via stays the hard limit; absent: per_via, nothing paid)
    gap = 0.15                       # (issue 186, third round) mm between the pads of two back-side parts: the body is
                                     # the pads' envelope (not the courtyard) in the placing model, the product's own
                                     # check, the geometry step and the fan-out check; the pruning keeps the stub
                                     # positions beside the in-pad and touching ones; the product gives the pads'
                                     # centre-to-via median and 90 % (totals.pad_via, [reference] caps pad_via).
                                     # Absent: courtyards, as before. The parts' courtyards still overlap in KiCad's DRC.
                                     # Issue 216, per package: gap = { default = 0.15, "0603" = 0.18 } (keys as in
                                     # angles; a pair of parts stands the larger of their two gaps apart)
    weight = { "0603" = 2 }          # (issue 216) the placing model's count per package (keys as in angles, `default`;
                                     # absent: 1 each): the weighted count is maximised, the back-off gives up the
                                     # lightest part first; the product's counts stay plain
    pair = true                      # (issue 216; needs gap and per_via ground >= 2) two parts may share one ground via,
                                     # the official boards' way: their ground pads and ground stubs meet there (one net),
                                     # every other piece of copper and the bodies the pair's gap apart, judged exactly
                                     # for each two candidates on one ground site (caps.pairs); the placing model lets
                                     # such two share the squares they both cover. Absent (false): as before
    diagonal = { angles = [45, 135], packages = ["0201", "0402"] }   # (issue 220) the
                                     # turns added for these packages (keys as in angles; an 0603 is never diagonal):
                                     # the parts solved first with the straight turns only (as without it), then again
                                     # with every candidate, all parts free, the straight result the warm start; the
                                     # second is kept only when after the whole path (back-off included) the high-priority
                                     # balls out, the required low-priority balls out and the parts are each no fewer (the
                                     # product's capacitors.diagonal: which was kept, both counts, the parts at 45
                                     # degrees). Absent: as before
    clear = 5.2                    # (issue 186, third round) mm, Chebyshev from the BGA centre: no signal or
                                     # low-priority ball inside leaves on the capacitors' layer (a via through it as
                                     # before); a [[pin]] to that layer wins and is listed. Absent: as before
    rings = "cost"                   # (issue 186) "cost": a candidate in the outer signal_rings rings pays [cost]
                                     # cap_ring (as issue 76); "ban": no such candidate
    part_gap = 0.28                  # (issue 229) mm, the parts apart exactly: no two courtyards (the footprints' own)
                                     # overlap or touch (KiCad's DRC: caps.CRT_MIN), no two pads nearer than this, a stub
                                     # the clearance from another net's pads and stubs (it may run under another body),
                                     # two stubs into one via at least caps.SHARE_ANGLE apart (caps.reindex: the bodies
                                     # as clique rows at the corners where two boxes meet, the other clashes pair by
                                     # pair). A candidate is a supply via x a ground via x a pose (on / over the edge /
                                     # beside on a stub); 45 degrees only with both pads on their vias. Vias are shared
                                     # by per_via (no pairs). With it: gap defaults to it, stub_max to 0.4 (or a table
                                     # stub_max = { rail = 0.8, ground = 1.3 }), stub_width to the pad's narrow side (at
                                     # most 0.254), an 0603 pad may stand over two or four via sites of its net
                                     # ("covers"); two parts on one supply via (per_via rail 2, per_via_free rail 1 and
                                     # [cost] cap_share: the last resort) are listed (rail_shared) with their reasons; the
                                     # fan-out check's item `courtyard`. Absent: as before
    far = { "0201" = 3, "0402" = 2, "0603" = 1 }   # (issue 229) [cost] cap_far times this per package (keys as in
                                     # angles): the smallest package nearest its ball. Absent: 1 each
                                     # (issue 229) a part with no pad on ground whose other pad is on a plane net of the
                                     # BGA returns there (C25: DDR_VREFOUT - VCC_DDR; its "ground" pad on that net)
                                     # issue 232, with part_gap: the parts in two steps (parts.py) instead of issue 229's
                                     # poses: a candidate is a supply site x a ground site x a turn x a body centre on the
                                     # quarter-pitch grid; then the chosen ones nudged by an LP and judged exactly
    reach_supply = 0.8               # (issue 232) mm, the supply pad's edge to its via's copper at most (0: on it);
                                     # stub_max is read as this (a table { rail, ground } as both), with a notice
    reach_ground = 1.3               # (issue 232) mm, the same for the ground pad
    nudge = 0.08125                  # (issue 232) mm, how far step 2 may move a part from its grid place (the cells use
                                     # the courtyard shrunk by it); default half the grid's step
    cands_max = 60                   # (issues 229 / 232) candidates kept per part, round-robin over its supply sites
    grounds_max = 6                  # (issue 232) ground sites kept per supply site (the cheapest)
    rounds_max = 8                   # (issue 232) feedback rounds of one solve (step 2's sets that cannot stand together)
    weights = { supply = 2, ground = 1, diag = 1.5, diag_off = 6 }   # (issue 232) step 1's cost: [cost] cap_stub per mm of supply /
                                     # ground reach times these, and diag [cost] units per part at 45 degrees
    diagonal_sites = true            # (issue 232) 45 / 135 degrees (never an 0603): true wherever both pads reach their
                                     # vias (round 3; at weights.diag a part), false none (the only way to keep every part
                                     # straight with part_gap: angles' 45 / 135 apply without it; issue 259: round 2's
                                     # "diagonal" went)
    order = "size"                   # (issue 232 round 3) on a rail with several packages the larger takes the via, the
                                     # 0201s the stubs, a core rail's 0603 the edge of its ball field (issue 259: "far",
                                     # issue 229's order, went); issue 252: a table
                                     # { "0201" = 4, "0402" = 2, "0603" = 1 } gives the supply reach's weight per package
                                     # ("size" is { "0201" = 1, "0402" = 2, "0603" = 4 }): the dearest stands nearest its
                                     # via, so where parts compete for one via the small ones take it and the large ones
                                     # move (the count is the same: none is dropped for it); the rest as "size"
    prune_by = "combo"               # (issue 252) the same rule for every type: each (supply site, ground site,
                                     # orientation) first keeps its cheapest position (round-robin over the supply site
                                     # and orientation pairs; no grounds_max, no sectors), then the rest by cost, up to
                                     # per_part times the type's parts. Absent: cands_max / grounds_max as before
    per_part = 60                    # (issue 252, with prune_by) the candidates kept per part of a type
    more_vias = true                 # (issue 252, more vias) a part may stand on a via beyond the balls' own: every net a
                                     # [[cap]] part has a pad on may have more vias at corner sites of its balls, each
                                     # joined to such a ball by the half-diagonal (a [[plane]] ball's more dog-bones,
                                     # inside its block as its own via), each only where a placed part's pad uses it;
                                     # none on a net of a pair or a [[group]] (named on stderr when a part is on one) (the
                                     # placing model; the main model keeps the parts' vias so; model.more_vias_of names
                                     # them, product "more_vias", the geometry draws each half-diagonal as a dog-bone of
                                     # its ball); a more via is never a via of a ball's own (issue 267: own_via counts
                                     # it for no one, and more_vias no longer changes any entry's own_via; the report
                                     # shows the vias beside [reference] planes vias; `fill` puts vias back last, at
                                     # the balls without a via of their own first). Absent / false: as before
    large = { from = "4.7u", reach = 1.5 }   # (issue 252, with more_vias) a part of this capacitance and up (its
                                     # footprint's value, planning.bga_dump) is a type of its own; on a net with more vias its
                                     # supply pad may stand up to `reach` mm from a more via of its net (candidates past
                                     # the normal reach, only on a more via). Absent: none
    corner_rows = true               # (issue 252) every low-priority ball the count before the parts gave a via keeps
                                     # one of its corner sites in the placing model (a part's via of another net takes
                                     # not all of them), hard, per ball; one that may leave on the pad layer from the
                                     # outermost ring, or by a tie, is exempt. Absent / false: as before (the balls' via
                                     # sites only as gains, the holds, a total)
    one_more = true                  # (issue 252) after the placing model, before the back-off: while a type is short,
                                     # the placing model again with the parts as placed pinned but those within 4, 7, 10
                                     # pitches of the short types' candidates, one part more in all, the corner rows on,
                                     # the step-2 rows lazily, then the lanes step and the strict low-priority count;
                                     # kept only when no ball is lost, else the state before stays. Absent / false: none
    crt_margin = 0.0005              # (issue 232) mm, step 2 keeps two courtyards CRT_MIN and this apart
    spacing = "body"                 # (issue 232 round 3, the user 2026-12-11) two parts apart by their bodies: each keeps
                                     # body + body_gap / 2 (the length along its pads) free of the others (cells, step 2,
                                     # the exact check, the product); "courtyard": by the footprints' courtyards (round 2)
    backoff_radius = 2.5             # (issue 232 neighbours) ball pitches round the lost ball and each culprit's centre: the
                                     # placed parts within it free to move in a back-off round (the solve with all of them
                                     # held as well when this one is not proven or places fewer, the better kept)
    body_gap = 0.30                  # (issue 232 round 3) mm between two bodies (official boards 0.30; JLCPCB's table 0.15 /
                                     # 0.18 for 0201-0402 / 0603 pairs, its guide 0.3); pads still part_gap apart
    body = { "0201" = [0.6, 0.3], "0402" = [1.0, 0.5], "0603" = [1.6, 0.8] }   # (issue 232 round 3) mm, length x width
                                     # (keys as in angles; a package not named keeps its courtyard)
    [cost]                           # (issue 76, read only with a [[cap]] entry)
    cap = 250.0                     # what one capacitor placed earns: far below a ball out (or a supply via), above split
    cap_ring = 20.0                  # per capacitor reaching into the outer signal_rings rings
    cap_stub = 5.0                   # per mm of stub
    cap_far = 5.0                    # per mm from the capacitor's centre to the nearest ball of its rail (of `balls`)
    cap_diag = 0.0                   # (issue 186) per capacitor turned by 45 degrees
    cap_share = 0.0                  # (issue 186) per capacitor pad on a via beyond [caps] per_via_free
    joined = 0.0                     # (issue 229) the lanes (small_first = "lanes"): two balls of a [[track]] join on one
                                     # via cost this much more than a via each (each via may then carry its own part);
                                     # one via each is taken when its lanes are no thinner and cost no more than the
                                     # joined lane plus this (lanes.py, the group's `join_price`). 0: joined first
    [bga.U1]
    layers = ["L1", "L4", "L6"]      # allowed layers (default: every signal layer of board.toml)
    sides = ["N", "W"]               # allowed exit sides (default: all four); N is the board's -y
    via = "through"                  # the only kind implemented (blind / buried: the interface is open)
    via_at = "corner"                # (issue 259, reserved) where a ball's via stands: "corner" (absent: a via site at a
                                     # corner of the ball, joined by a dog-bone; the only way) or "pad" (the via in the
                                     # ball's pad, plated over, POFV): refused, not supported yet. Not [caps] in_pad (that
                                     # is the back-side parts' vias in their pads)
                                     # The in-area values (track width, clearance, via) are the BGA's rule area's:
                                     # place.toml [rule_areas] (width = [min, max], via, clearance) through the rule
                                     # file (issue 130); the keys `width`, `clearance`, `via_size` of earlier versions
                                     # are refused with a pointer there. The narrowest width of the area is the track
                                     # of the narrow places and of the capacity count.
    wide = 0.1016                    # the geometry step's values (issue 75; the assignment does not read them).
                                     # wide: the width a track takes wherever the room allows it (clear of pads, vias
                                     # and other tracks at this width); within the area's width range [min, max] (an
                                     # error outside it). Absent: every track is the area's narrowest width
    bone = 0.254                     # width of the dog-bone (pad to via) of a ground or supply ball (absent: the narrowest)
                                     # bone and tie: not below the area's narrowest width (an error)
    tie = 0.254                      # width of the ties between orthogonally adjacent balls of one plane net on the
                                     # pad layer; a tie that would come closer than the clearance to other copper is
                                     # left out and listed (a tie the assignment chose, below, is a failure instead).
                                     # Absent: no ties (and no [[bga.<ref>.plane]] with reach >= 1)
    stub = 0.3                       # how far a track end stands outside the rule area (absent: the rule values'
                                     # `extend`, where busroute changes to the net class width)
    outward = true                   # (issue 161) a ground or supply ball of ring 1 may also take a via straight out,
                                     # one pitch beyond its pad (a site of its own outside the field: it takes none of
                                     # the field's sites and closes none of ring 1's slots on the pad layer; on the
                                     # other layers it closes the lattice point it stands on); offered only inside the
                                     # BGA's rule area, at least the via's radius plus the clearance from its edge
    empty_sites = true               # (issue 206) a position of the field without a ball is a via site (c, r, 0) for
                                     # the plane and via-only balls straight beside it (a straight dog-bone, one via
                                     # there at most; the via a pad there on the pad layer, its lattice point closed on
                                     # the others); a must track's strip that wants no via at its sides (0.4 at 0.65
                                     # mm) may keep only the side beside two empty positions free, the other side's
                                     # via then 1.5 pitches from them (ext_side; their strip takes nothing else).
                                     # Absent / false: as before
    corridor_sites = true            # (issue 226, default true) the corridors of the footprint (find_corridors: every
                                     # straight run of at least corridor_len empty positions with a ball on both sides
                                     # of each) have via sites on their line: each empty position's centre (c, r, 0), as
                                     # empty_sites, for the balls straight beside it, and the midpoint between two of them
                                     # ((c, r, 1) along a row, (c, r, 2) along a column), fed by a diagonal dog-bone
                                     # (0.727 mm at 0.65 mm) from its four diagonal neighbours: plane, via-only, signal,
                                     # low-priority ball and track balls (not a wide = "unit" one), a pair's balls too (its two
                                     # vias on two line sites of one kind one pitch apart: pair_adjacent). Not on a power
                                     # channel, nor nearer than a pitch to a site reserved for another net (a supply's way
                                     # out, planning.fanout.plan) nor its via in another net's reserved rectangle. A
                                     # midpoint's via clashes with what is too near (B.clash), closes the strip it stands
                                     # in on both graphs and stands at the flank of the strips beside it (line_effects);
                                     # its dog-bone fills the pad-layer strip it crosses and closes the site it passes
                                     # (bone_fx). The room a corridor position loses on the layers other than the pad layer
                                     # (corridor_room) costs [cost] corridor per track and layer. false: the corridors are
                                     # only reported (the products and the fan-out check's item `corridors`)
    corridor_len = 3                 # (issue 226) the fewest empty positions of a corridor
    pair_gap = 0.15                 # (issue 161) the gap of a differential pair's two tracks inside the rule area:
                                     # the pair's pitch is its width (pair_width, else track_min, else the narrowest;
                                     # issue 181: never `wide`) plus this, where the strips have the room (geometry
                                     # step), and what the check holds the two ends to. Absent: track + clearance
    track_min = 0.1016               # (issue 171) a single track's width in the narrow places is not below this (and
                                     # the capacity count takes it as the track): within the area's width range, not
                                     # above `wide`. Absent: the area's narrowest (as before). Pairs keep pair_width;
                                     # dog-bones and ties of supplies and ground, and links, keep the area's narrowest
    pair_width = 0.0965              # (issue 167) a pair's two tracks at this width (issue 181: a unit's and a split
                                     # pair's, from the pad or via to the track end, one width; absent: track_min,
                                     # else the narrowest; `wide` never applies to a pair); the pitch is then
                                     # pair_width + pair_gap (else + the clearance). Not held to the rule area's
                                     # width range: below its narrowest the rule file must allow it (the report says so)
    unused = ["M4", "P1"]            # balls without a net that are left out altogether: no via, no path, no track end,
                                     # not a low-priority ball (with unconnected = "low" too), not counted as out or left;
                                     # no check asks anything of them (kind "nc"). A listed ball with a net is refused
    unconnected = "skip"             # the balls without a net: "skip" (none of the model's business) or "low" (issue
                                     # 153; issue 234 renamed "plan" to "low"): each is a low-priority ball (below) of a
                                     # net of its own (named by the ball), counted among the balls out and in the
                                     # strips' capacity; the product records its layer, via site and path; nothing of it
                                     # is drawn (Ball.plan_only), and the fan-out check only holds the board's copper
                                     # against its plan
    [bga.U1.low]                     # (issue 234) the low-priority balls: solved after the others (issue 156: the
    nets = ["CIF_*", "XIN24M"]       # high-priority balls first, exactly as if these were not there, then these alone,
    netclasses = ["SLOW_IO"]         # counted, with every high-priority ball's via site and layer fixed), drawn and
    balls = ["A3"]                   # checked as signals. Every ball not named here is high priority (the default).
                                     # nets: net names or fnmatch patterns; netclasses: the board's net classes (the
                                     # KiCad project's netclass_patterns); balls: ball names. Only signal balls are
                                     # taken (not plane, track or via-only ones); an entry that finds no signal ball,
                                     # a name of no ball or of a ball of another kind and a class the project lacks are
                                     # refused (exit 2). The balls without a net are low priority by unconnected = "low"
    [[bga.U1.channel]]              # a power channel: an empty row or column; no via on either side of it (hard):
    from = "K3"                      # the via sites at the four corners of every position from .. to are closed, so
    to = "K7"                        # the balls beside it put their vias on the far side (positions by name, empty
                                     # ones too; a supply ball on the channel itself is refused)
    mode = "closed"                  # (issue 153) "closed" as above, or "avoid": the sites stay open, each one that
                                     # holds a via costs [cost] channel, and the report lists them; or (issue 196)
                                     # "one_side" with net: of the two rows of via sites beside it (N / S of a row,
                                     # W / E of a column) one holds no via of another net (high-priority balls, low-priority balls,
                                     # plane balls, [[track]] supplies, the fill; the net's own do not count), the
                                     # other may; the solver picks which (hard). Refused when both sides hold a ball
                                     # of another net that needs a via and has no site but there (planning.fanout.neck).
                                     # The product's channel record: "free" (the side kept free), "held" (the sites of
                                     # each side with another net's via), "left_beside" (balls left with a corner on
                                     # the free side); the fill keeps off the free side
    net = "VDD_CPU"                  # (issue 196, one_side only) the supply the channel is for
    [[bga.U1.plane]]                 # (issue 153) the vias of plane nets, per net: the first entry whose patterns
    nets = ["GND"]                   # match a plane ball's net holds for it; the plane balls of no entry keep one
                                     # via each ([share] as before)
    own_via = 140                    # (issue 267) per net, at least this many of its balls on this BGA have a via of
                                     # their own: a ball has a via of its own when it can be matched to a via that
                                     # carries its assigned dog-bone and is credited to no other ball (two balls on one
                                     # via count once: the number is the net's distinct vias with an assigned dog-bone;
                                     # a part's more via and a fill via never count). A whole number (the same for each
                                     # net of the entry, at most its balls), a table { GND = 140, ... } (every net of
                                     # the entry named, no other), "all" (every ball, also with [caps] more_vias) or 0
                                     # (no floor, said so in the report). The count is the recommended
                                     # form: write the number the source asks for and the source beside it (HDG p.175
                                     # "at least one via per 1.5 balls": 209 / 1.5 = 139.3 -> 140). Issue 280: own_via
                                     # or ratio must be written; an entry with neither is refused (exit 2; no default:
                                     # the message names each net with its balls and what may be written). Without a
                                     # vendor number, judge one from the ball array and the net (balls, free via sites,
                                     # how dense the net is), its reason in a comment, listed for the user's review
    ratio = 1.25                     # (issue 267) instead of own_via: balls / ratio of each net, accepted only where
                                     # that is a whole number for every net of the entry (never rounded: the message
                                     # names each net, its balls, the value and the counts to write). Per net in the
                                     # models (data.need_vias): the placing model weighs each such via up to the number
                                     # (below a ball's cover), the main model holds what the placing model reached; the
                                     # product, the assignment's exit code (1) and the fan-out check (own_via) judge the
                                     # full number and list every ball without a via of its own (why, and its way on the
                                     # pad layer to the nearest via: product "own_via")
    per_via = 4                      # at most this many balls' dog-bones on one via (default 1); [share] does not
                                     # apply to these nets. One number for three things (issue 267: not split): the
                                     # model's dog-bones per via, the lattice's half-diagonals from a ball to a
                                     # neighbour's via (geometry) and the check's per_via fault. own_via counts a via
                                     # once whatever per_via allows, so "all" means a via per ball while per_via = 4
                                     # still lets the lattice join the neighbours' vias
    reach = 1                        # a ball without a dog-bone of its own is joined on the pad layer by ties
                                     # (orthogonal neighbours of its net, pad to pad) to one with a dog-bone within
                                     # this many steps: 0 = every ball its own dog-bone (default), 1 or 2 (more is
                                     # refused); a chosen tie takes the pad-layer strip between the two balls and
                                     # keeps vias of other nets off the two via sites at its sides, and needs `tie`
    mesh = true                      # (issue 161) after the assignment, the geometry step joins every two neighbours
                                     # of the net on the pad layer that it still can: orthogonal ties, and diagonal
                                     # ones through an empty via site (HDG p.172, p.175: the "井" pattern); nothing
                                     # assigned moves. The products and reports give each such net's pieces on the
                                     # pad layer. Needs `tie` (their width)
                                     # (issue 179) mesh = "lattice" instead: the official boards' 45 degree diamond
                                     # lattice (geometry.py, issue 179): half-diagonals from the net's balls and the
                                     # positions without a ball to the corner sites that are empty or hold a via of the
                                     # net, where clear (`tie`, then `thin`, then the narrowest); no orthogonal ball-to-
                                     # ball tie (the assignment's ties of these nets diagonal only: with reach, [cost]
                                     # plane_via is needed); no loose end; crossings at empty sites and positions.
                                     # Issue 264: a ball's dog-bone to its via on an empty position or a corridor
                                     # midpoint bends at a corner site of the ball (the lattice joins its nodes only)
    thin = [0.127, 0.1016]           # (issue 179, mesh = "lattice") the widths tried in turn where `tie` is not clear, then
                                     # the rule area's narrowest; [] or absent: the narrowest alone; false: nothing
                                     # thinner than `tie` for these nets (the big supplies)
    link = true                      # (issue 169, needs mesh) then links join the net's pieces through the positions
                                     # without a ball and the empty via sites (the official boards' way, K129): 45
                                     # degree and straight pieces, turns of 45 at most, no branch, clear of all other
                                     # copper and of the low-priority balls' planned paths; `tie` wide, else the track.
                                     # With mesh = "lattice" (issue 179): straight 0 / 90 degree thin lines along a row
                                     # of via sites or a column of empty positions (one 45 degree bend at most) join
                                     # what the lattice left apart from the net's largest piece; issue 264: a straight
                                     # run drawn as two 45 degree pieces through nodes where that is clear (rare)
    fill = true                      # (issue 187) after everything else is decided (the high-priority balls, both low-priority ball
                                     # levels, the capacitors, the small supplies, the paths), the empty via sites of
                                     # these nets take a via wherever it fits (planning.fanout.fill: geometric, no
                                     # solve): true = every one that can, N = up to N vias of each such net on this
                                     # BGA, false (default) = none (the products as before). A site qualifies when on
                                     # no layer another net's copper (tracks, track ends, joins, pads, vias) comes
                                     # nearer than the clearance and the hole to copper, no strip beside it on another
                                     # layer is left with less room than its tracks, it is no low-priority ball's planned
                                     # site, path node or strip room, no back-side part's courtyard holds it (except on
                                     # a pad of its own net), it is not on the outermost row of via sites and not
                                     # beside a power channel (issue 196: on the free side of a one_side channel), it
                                     # takes no supply's via below its block's neck, no [[reserve]] of another net
                                     # holds it (issue 278), and the net's copper reaches it (mesh = "lattice": the
                                     # half-diagonals to the net's balls and to the lattice's positions as the lattice
                                     # draws them; else a dog-bone to one neighbouring ball of the net). Order: the
                                     # centres of 2 x 2 blocks of the net's balls, then more of its balls at the four
                                     # corners, then nearer the field's centre. The vias are listed apart (product
                                     # `fill`, geometry role "fill"); ratio and per_via never count them as faults
    [[bga.U1.reserve]]              # (issue 153) room for a back-side pad: a via site whose via (the rule area's
    net = "VDD_GPU"                  # diameter plus its clearance) meets the rectangle holds a via of this net or none
    rect = [x0, y0, x1, y1]          # BGA-centre mm; the report says whether each rectangle got a via of its net
    [[bga.U1.cap]]                   # (issue 76) back-side capacitors placed by the fan-out with the supply and ground
    refs = ["C37", "C4*"]            # vias (model.py `place`), the signals after them: parts of the board (fnmatch); each
                                     # two pads, one on ground (board.toml [power] ground), the other its rail (a supply,
                                     # [[track]] or via-only ball of this BGA: a capacitor on a signal ball's net is listed
                                     # as not placed, `site`); footprint, pads and courtyard from geo.json `parts`
                                     # (planning.bga_dump). Not on the board, no ground pad, no footprint: refused naming it
    balls = ["H12", "G11"]           # optional: these capacitors guard one of these balls each (its own via)
    within = 1.0                     # optional: the rail pad's stub to that via at most this long (default stub_max)
    signal = true                    # (issue 186) optional: parts whose rail is a signal net (a reference voltage) stand
                                     # on the via of one of its signal balls; that ball then leaves by that via or is
                                     # left (the back-off moves the part). Absent: such a part is not placed (`site`)
    ground = "own"                   # (issue 295) optional ("ball", the default: as before): the ground pad may also take
                                     # a via of its own at any free via site of the lattice inside the field's box (rows
                                     # and columns without balls too; in / touch / stub as before, within reach_ground
                                     # or stub_max): a through via to the plane that no ball's dog-bone joins, counted
                                     # for the part (not for a ball: own_via floors, per_via, the fill), closing its site
                                     # on every layer as any via; [cost] cap_own per such via. The rail pad stays on a
                                     # rail ball's via. Refused for a part with no pad on ground (a return pad, issue 229)
                                     # The place step leaves these parts to the fan-out (a position in place.toml for
                                     # one of them is refused); the route step's draw places them (planning.fanout.draw)
    [[bga.U1.supply]]                # (issue 204 part two) a big supply planning.fanout.plan lays out before the fan-out:
    net = "VDD_CPU"                  # its balls' net (a plane net)
    exit = ["N", "E"]                # the sides its copper leaves the field by (the layout: where its regulator is)
    neck = 0.6                       # optional (0.6): its way out at least this wide, by ball
    gap = 0.2                        # optional (0.2): territory to territory on the power layer. The assignment does
                                     # not read these entries (it reads the plan's blocks and reserved sites)
    [[bga.U1.via_only]]              # (issue 153) signal balls that only need a via (no track end): each takes a via
    nets = ["DDR_RZQ"]               # of its own and counts as out; the geometry step draws its dog-bone alone
    [[bga.U1.block]]                 # the copper block of a plane net: its balls' vias stay inside (BGA-centre mm)
    net = "VDD_CPU"
    poly = [[x, y], ...]             # or rect = [x0, y0, x1, y1]
    margin = 0.1                     # via centre to the block's edge; a ball with no site inside is listed
                                     # ("boundary") and may use any open site
    rects = [[x0, y0, x1, y1], ...]  # (issue 196) several rectangles (with rect and poly: their union); a net's entries
                                     # on one layer are one block (planning.fanout.neck)
    outline = [[x, y], ...]          # (issue 223) one piece of a block: its outline, edges at 0 / 90 degrees (what
    holes = [[[x, y], ...], ...]     # planning.fanout.plan writes, one entry per piece); optional: its holes. A net's
                                     # shapes on one layer, whatever their keys, are merged into one polygon per
                                     # connected piece (planning.fanout.outline: a corner where two parts meet bridged,
                                     # a step or notch below the zone's minimum width closed, each listed in the
                                     # product's "outlines"); the draw step writes one zone per piece
    layer = "L3"                     # (issue 196) the block's layer (default: board.toml's one layer of role power;
                                     # with none or several it must be written)
    gap = 0.2                        # (issue 196) mm between this block and another net's block of the layer where
                                     # they share an edge: each keeps half (of the larger gap of the two) off it
    neck = 0.6                       # (issue 196) mm: every via of the net reaches the field's edge (the rectangle
                                     # through the outermost row of via sites) through the block with copper at least
                                     # this wide, the other nets' vias holed out (pad + clearance or hole + hole to
                                     # copper, the larger, the rule area's values). The assignment lists it ("power"),
                                     # the geometry step's self-check and the fan-out check fail it (`neck`), the fill
                                     # does not take it below (neck.py). A block entry with none of rects, layer, gap,
                                     # neck is as before
                                     # (issue 196 follow-up) a block of rects / layer / gap / neck is closed to every
                                     # other net's track on its layer: the lattice edges in it or nearer than a track's
                                     # room, and the ends beyond the field's edge in it (`_block_edges`); a ball of
                                     # another net pinned to that layer with a via site within two pitches of the block
                                     # gets one way out through it opened (issue 213; the pin wins, the product lists
                                     # it, "blocks_closed"). `neck` counts the other nets' tracks on the layer as
                                     # cut-outs too (half the track plus the clearance), and the check items `neck`
                                     # fail a block with one in it. Issue 213: `neck` binds the solve: every pair of a
                                     # via site of the net and another net's that alone pinches that via below `neck`
                                     # is kept apart in the models (neck.pinches), and after the solve a guard bans what
                                     # still pinches and solves again, at most 3 rounds (model.solve_bga, product
                                     # "neck_rounds")
                                     # (issue 213) a capacitor's own stub keeps the clearance from another net's pad
                                     # block as its pads do
                                     # (issue 196 part 2) a block whose layer is the back-side capacitors' layer is a pad
                                     # block: no neck and no hold on the net's via sites; the net's [[cap]] parts may
                                     # stand with their supply pad on it (the whole pad at least `margin` inside, no via
                                     # of their own, no per_via; the ground pad as before), at least `vias` vias of the
                                     # net inside it (default 1), no other net's track on that layer through it; the
                                     # draw step makes it a zone of the net (named fanout-pad:<net>, not filled); since
                                     # the follow-up no pad of another net nearer to it than the clearance (such
                                     # positions are left out, counted as "near_block")
    vias = 1                         # (issue 196 part 2, pad blocks only) the net's vias inside the block at least
    yield = true                     # (issue 216, pad blocks only) the block is a pour claim, not an exclusion: another
                                     # net's capacitor pad or stub may stand in or beside it when the block, cut back
                                     # round them by the clearance (as a zone fill does), stays one piece of at least
                                     # caps.YIELD_WIDTH (0.35, the official boards' narrowest L6 supply zone) between
                                     # its net's via sites (each candidate alone, caps.py); after the solve the whole cut
                                     # back (all placed parts, other nets' vias) is judged again with the net's vias and
                                     # its parts' pads on it (product "pad_blocks" "yield": area, after, width, joined,
                                     # cuts; the geometry step's finding pad_block when not joined); the draw step keeps
                                     # the pour out of the cuts (rule areas fanout-pad:cut:<net>)
    [[bga.U1.track]]                # supplies that leave as tracks: a via per ball (but a join = "ball") and a track on
    nets = ["VCCIO*"]                # that layer, counted in the layer's strips like a signal's
    layers = ["L4"]                  # issue 178, with wide = "unit": a layer of board.toml role "power" may be named too
                                     # (["L4", "L3"]): on it only the nets of this entry have tracks (no other ball's
                                     # flow is built there); the reports list what runs on it (for the copper step).
                                     # Without wide = "unit" such a layer is left out, as before
    width = 0.2                      # (issue 161) the geometry step draws the track this wide wherever it is clear of
                                     # other copper, else the rule area's track; the assignment counts it as one track
    wide = "unit"                    # (issue 178; needs width) the assignment counts the track as wide: in every strip it
                                     # takes k = ceil((width + space) / (track + clearance)) narrow tracks' room (space:
                                     # [geometry] space, else the clearance; track: track_min, else the area's narrowest),
                                     # one integral flow per k as a pair unit takes 2, so it does not pass between two
                                     # vias that hold one narrow track. A ball whose wide track does not get out leaves as
                                     # a narrow one, at [cost] thin, its reason listed (room, ball, time). The geometry
                                     # step lays the lanes at width. Absent: as before (one narrow track counted, wide
                                     # where clear)
    exit_width = 0.45                # (issue 178, needs wide = "unit") from where the track passes the outermost row of
                                     # via sites to its end it is this wide, else 0.05 less at a time down to width
                                     # (a second width change of such a track, the only one allowed)
    join = true                      # (issue 178, needs wide = "unit") two balls of one net that are neighbours (straight
                                     # or diagonal) may join: a track between their vias one pitch apart on the layer they
                                     # leave on, one wide track out from there; each keeps its own via
                                     # Issue 188, with [solve] small_first and width (the small supplies' level; wide =
                                     # "unit" is then refused, the other keys need it):
    balls = ["M20", "V17"]           # the entry's balls by name, beside or instead of nets: a ball named here takes this
                                     # entry before any entry whose nets match it (a ball named twice is refused)
                                     # width: the class width, from the via outward (the official boards: 0.2; 0.3 the
                                     # high-current 0.9 V PHY balls and two balls on one track; 0.4 PMU_VDD_LOGIC)
    thin = [0.18, 0.15, 0.13]        # the thin start's widths tried in turn, the widest that is clear from the via to where
                                     # the track turns to its class width (then the rule area's narrowest); default this
                                     # list, less what lies below the area's narrowest
    settle = 0.3                     # mm past the last place where the class width is not clear: from there the class
                                     # width (once, never narrower again)
    exit_from = 3                    # pitches inside the ball field's edge from which exit_width may start: the first
                                     # point there from which the rest is clear at exit_width (else 0.05 less, down to
                                     # above width); the second and last width change
    beside = 0.1                     # two small supplies across one empty via site run this far apart (edge to edge; at
                                     # least the clearance, which is also their gap to the other tracks)
    must = true                      # (third round) the class width is required: the small level weighs such a track
                                     # thin at the field's edge SMALL_MUST times, "guided" keeps vias off its free sides
                                     # first, and the product lists every such track not at its width with the vias that
                                     # hold it. Absent: as wide as it gets
                                     # join = "ball": two neighbours of the net with a corner in common on one via there
                                     # (both dog-bones, one track; the official V17 + V18); "via" (= true): the joiner's
                                     # track to the lead's via one pitch away (neighbours, or across one empty position:
                                     # R9 / U9), one track from there; false: none
                                     # exit_width as issue 178's, without wide = "unit"
    own_via = { VCC_3V3 = 1 }        # (issue 267, any [[track]] entry) as a [[plane]] entry's own_via / ratio, per net
                                     # over this entry's balls (a net in several entries: their numbers summed); default
                                     # "all". A join = "ball" pair on one via counts once (the via is credited to one
                                     # ball, the other "shares" it); join = "via" / true: each ball its own via. An entry
                                     # whose join = "ball" pairs exist must write it (refused otherwise, naming the
                                     # pairs and the number with every join taken). Not a row of the models (every
                                     # small supply out has a via; a ball left stays a failure as before): the product,
                                     # the assignment's exit code and the fan-out check judge it
    prefer = "L4"                    # (issue 235 step 8, a best-effort entry: not must) the layer (or a list of layers) the
                                     # assignment uses, of its layers: the planner, the counts, the solves with the costs,
                                     # the parts' placing, the back-off rounds and the paths see only these (the same
                                     # model as an entry with layers = prefer); the small supplies' windows (small_window
                                     # = "C") lay it on any of its layers, off prefer at window.MOVE. Absent: its layers
                                     # everywhere. (A cost for the other layers instead, tried first, could not reach the
                                     # parts' placing model and lost parts there: K332)
    weight = 1.0                     # (issue 247, a best-effort entry, with [solve] lanes = "choose") what each mm of its
                                     # lanes at class width weighs in the placing model (absent: 1)
    [[bga.U1.width]]                 # (issue 279) a width of its own for signal and low-priority balls inside the rule
    nets = ["HSE_*"]                 # area (every other signal lead is `wide`, narrowed to track_min): nets (patterns)
    balls = ["G1"]                   # and / or balls (names; a ball named here takes this entry before any entry whose
                                     # nets match it, else the first whose nets match). Not a pair's ball (pairs keep
                                     # pair_width), not a plane, [[track]] or via-only ball (refused)
    width = 0.254                    # mm. Outside the rule area's signal width range only when the rule file lets the
                                     # net's class have it there: the last track_width rule whose condition holds for a
                                     # track of the net wholly inside the area (profile.track_width_rule) must allow it;
                                     # refused naming that rule (or the range, without a rule file). The product and the
                                     # geometry record the rule that allows it
    must = true                      # true: the width required. The ball's track is a unit of k narrow tracks in every
                                     # strip it crosses, in every solve (k = ceil((width + space) / (track + clearance)),
                                     # as [[track]] wide = "unit"; no narrow way out): it leaves at its width or it is
                                     # left (product `widths`, with the reason); the geometry lays its lanes at the
                                     # width. Absent / false (best effort): the model as before (one narrow track); the
                                     # geometry draws the lead at width wherever it is clear and narrows it as a wide
                                     # lead elsewhere, the lead's length at width and below listed (fan_geom `widths`).
                                     # The ball's dog-bone, when it has a via, at the width where clear in both modes.
                                     # Via sizes per net: not supported (the rule area's via)
    [[group]]                       # a line group; a ball belongs to the first group that names its net
    name = "byte0"
    bga = "U1"
    nets = ["DDR_DQ[0-7]", "DDR_DM0"]   # fnmatch patterns
    layers = ["L1"]
    sides = ["W"]                    # a group with sides or a target is a flow of its own: its tracks end on those
    target = [-12.0, -3.0]           # sides; BGA-centre mm: its stubs are pulled towards the target (no hard order)
    order = ["DDR_DQ0", ...]         # the far end's order, clockwise round this BGA (or peer = "U2": that BGA's stubs
                                     # of the same nets, read counter-clockwise): the report counts the inversions
    swap = ["DDR_DQ[0-7]"]           # nets that may swap among themselves (the report's swap table)
    [[pin]]                          # a pinned item: the only human intervention
    bga = "U1"
    balls = ["C3"]                   # or nets = [patterns], with rings = [1, 2] as a filter (1 = outermost)
    layer = "L6"                     # leaves on this layer (the pad layer: straight from the pad, no via)
    site = "NE"                      # the via at this corner of the ball (NE, NW, SE, SW)
                                     # a pin narrows the ball's choices; a pinned ball that cannot get out that way is
                                     # listed as left, never moved to another layer or site

board.toml: `[layers] roles` (signal layers), `[power] ground` and `[power] nets` (names or patterns of the supply
nets; a ball on one of them, or on ground, is a plane ball unless a `track` entry of fan.toml names its net), and
`[[pairs.group]]` (`bases`: patterns of pair base names, the nets <base>_P / <base>_N): the board's one declaration of
its differential pairs, which rules.len_rules and the fan-out check read too. A pair counts for a BGA when each of
its two nets is on exactly one signal ball of it: the two leave on one layer (the assignment), by one side (judged by
the geometry step and the check); since issue 160 as one unit where they can (fan.toml [pairs], model.py). fan.toml
declares no pairs (`[[bga.<ref>.pair]]` and any `[pairs]` key but join and uncoupled, as issue 74 had them,
are refused with a pointer to board.toml).

Issue 222, every differential pair (board.toml; without these keys everything is as before, byte for byte):

    [pairs]
    detect = true                    # every two nets on one BGA (high- or low-priority signal balls, one ball each)
                                     # that are complements by name form a pair: <x>_P / <x>_N, last letter P / N
                                     # (KiCad's rule), <x>DP / <x>DM, <x>P_IN / <x>N_IN; the pair's name is the P net
                                     # less its marker (DDR_CK, HDMI_TX_CLK, USB2_HOST2_D, PCIE30_REFCLK_IN). A net with
                                     # two complements, a pair of a high- and a low-priority ball: refused
    [[pairs.pair]]                   # a pair the names do not tell (also without detect)
    p = "LVDS_A+"
    n = "LVDS_A-"
    name = "LVDS_A"                  # optional (default: p)
    [[pairs.not]]                    # pairs left out of the detection
    nets = ["*REFCLK*"]              # patterns on either net or the pair's name
    [[pairs.class]]                  # with detect (or any class) every pair of a BGA needs one: the first whose match
    name = "hdmi"                    # finds its name or one of its nets; a pair of none is an error that names it
    match = ["HDMI_TX_*"]
    netclass = "HDMI"                # the width / gap from board.toml [netclasses] <netclass> diff_pair ->
                                     # [project.diff_pairs] (the board's own rules); or width = 0.1, gap = 0.15 (mm);
                                     # or neither: the BGA's fan.toml pair_width / pair_gap (as before issue 222).
                                     # A net class without a diff_pair is refused: the board has no width / gap for it
    layers = ["L1", "L6"]            # default: the signal layers with a ground layer and no power layer beside them
                                     # (board.toml [layers] roles), within the BGA's layers
    uncoupled_l1 = 0.95              # mm: the longest uncoupled length from the ball centre, leaving on the ball layer
    uncoupled_via = 3.8              # ... and through vias (the fan-out check and the product fail more)
    late = false                     # true: same layer and edge still required, the coupling not (reference clocks, AUX)

A pair of a class: its two balls leave on one layer of the class (no other), by one side; through vias on two
orthogonally adjacent via sites (each its own ball's corner; in line at right angles to the side nearest the balls
preferred, [cost] pair_line); a unit takes `k` narrow tracks of a strip, the pair's room (2 width + gap) in narrow
tracks: 2 where the pair fits beside one via, else rounded up (pair_k; 2 for a class without numbers of its own);
a unit never passes between two vias on adjacent sites; a single track of the pair that must is drawn there at the
narrowest width, that stretch alone, its length reported (geometry). A `late` pair's vias are adjacent like any
other pair's (late frees only the coupling distance; round 3 freed them too: K279).
Low-priority pairs (issue 188 D)
leave as units or not at all in the low-priority level (a strict unit); issue 228: `late` ones too, and they are
judged as units like any other (one unit, the ends a pitch apart, nothing between); only their alone length is free.
A track from a via on an empty position's centre may run one step more alone (pair_steps).
"""
import collections, fnmatch, itertools, json, math, os, re, tomllib

from Tools.KiCadDesignTools.core import config

SIDES = ("N", "E", "S", "W")
CORNERS = {"NW": (0, 0), "NE": (1, 0), "SW": (0, 1), "SE": (1, 1)}
JEDEC = "ABCDEFGHJKLMNPRTUVWY"
COST = {"share": 50.0, "via": 5.0, "target": 0.5, "length": 0.1, "tied": 20.0, "channel": 10.0, "split": 200.0, "edge_site": 300.0,
        "plane_via": None, "layer": None,          # issue 167: absent (None) = the model as before
        "tie_gain": 0.0, "ring": None,   # issue 169: 0 / None = the model as before
        "cap": 250.0, "cap_ring": 20.0, "cap_stub": 5.0, "cap_far": 5.0,   # issue 76: read only with a [[cap]] entry
        "thin": 150.0,                   # issue 178: read only with a [[track]] wide = "unit" entry
        "cap_share": 0.0,                # issue 186: per capacitor pad on a via beyond [caps] per_via_free
        "cap_diag": 0.0,                 # issue 186: per capacitor turned by 45 degrees (0: as before)
        "pair_line": 20.0,               # issue 222: read only with board.toml [[pairs.class]] (a pair's two vias not in line
                                         # at right angles to the side nearest its balls)
        "corridor": 1.0,                 # issue 226: per track of room a corridor position loses, per layer other than the
                                         # pad layer (corridor_room; only where the BGA has corridors)
        "joined": 0.0,                   # issue 229: what two balls of a [[track]] join on one via cost in the lanes more
                                         # than one via each (0: joined first, as before)
        "lane_site": 0.0, "ring_out": 0.0,    # issue 202 (lane_site); issue 211 round 4 (ring_out): per via site a must track needs free, times its candidates
        "power_site": 0.0}               # issue 299: level 1 (the high-priority signals, frozen after it), only on a BGA with
                                         # back-side parts: per signal via on a site a supply or ground ball could take,
                                         # times those balls (keep it below a via, 5). Default 0 (off), measured on the
                                         # RK3568 DRAM copy: at 2 the signal vias on such sites went 16-19 -> 10 per DRAM but
                                         # no part more stood (9 / 9 either way), and level 1 got worse: U2's DQS1 split
                                         # by level 1's own paths (data as is, and with ground = "own"), 4 crossings in
                                         # U2's level-1 layout with the [[plane]] variant (K373)
TRACK_KEYS = ("nets", "layers", "width", "wide", "exit_width", "join",      # a [[bga.<ref>.track]] entry (issue 178: the last three)
              "balls", "thin", "settle", "exit_from", "beside", "must",        # issue 188
              "prefer",                                                          # issue 235 step 8
              "weight",                                                          # issue 247
              "own_via", "ratio")                                                # issue 267
EXIT_STEP = 0.05      # issue 178: mm, exit_width falls back by this much at a time down to width
REF_SMALL = ("in_field", "exit", "share", "edge04")    # issue 178: [reference.<ref>] small = {...} (issue 188: the last two)
# issue 228 round 4 (user, 2026-12-11): a track's shortest segment is MIN_SEG_K x its width (the rule values'
# min_seg_k, routing.busroute.profile; this where a geometry file predates the key). Issue 266: the profile's default
# (0.7), not a number of its own: a board's own is its place.toml [rule_areas] min_seg_k, which bga_dump writes
from Tools.KiCadDesignTools.routing.busroute.profile import Profile as _Profile
MIN_SEG_K = _Profile.min_seg_k
SMALL = {"thin": [0.18, 0.15, 0.13], "settle": 0.3, "exit_from": 3.0, "beside": 0.1}   # issue 188: a [[track]] entry's defaults
                                    # with small_first (the official boards'; thin below the area's narrowest and beside below
                                    # its clearance are left out / raised to it when not written)
SHARE_CLASSES = (0.12, 0.2, 0.3, 0.5)     # issue 188: the small supplies' width classes (< 0.12, 0.12-0.2, ..., > 0.5)
CAP_COST = ("cap", "cap_ring", "cap_stub", "cap_far", "cap_diag")
CAP_OWN = 20.0        # issue 295: [cost] cap_own's default (a key of its own: not in COST, so that a fan.toml without it
                      # loads the same P.cost, and the same fingerprint, as before)


def cap_own(P):
    """Issue 295: [cost] cap_own, per via of a part's own (its ground pad's) in the placing model."""
    return float(P.cost.get("cap_own", CAP_OWN))
# fan.toml [caps] (issue 76): the back-side capacitors' defaults for every [[bga.<ref>.cap]] entry
CAPS = {"stub_max": 1.0, "stub_width": 0.254, "in_pad": True, "angles": [0, 45, 90, 135], "per_via": {"rail": 1, "ground": 2},
        "signal_rings": 4, "rounds": 3,
        # issue 186: the candidates kept per (rail site, ground site), per rail site and the ground ways per position
        # (0: all), and the placing model's objective ("one": capacitors less their cost, as issue 76; "count": the most
        # capacitors first, then their cost); the product's [caps] values carry these two only when written
        "prune": {"pair": 2, "rail": 6, "ground": 2},
        # issue 186, second round: the "local" back-off's most candidates banned together (issue 259: [caps] solve and
        # backoff went: the count first, then the cost; the "local" back-off)
        "culprits": 3,
        # issue 186: the pads a via takes before [cost] cap_share is paid per pad more (default: per_via, nothing paid)
        "per_via_free": None,
        "rings": "cost",             # issue 186: "cost" ([cost] cap_ring) or "ban": no candidate reaches the signal rings
        # issue 186, third round: the pad-copper gap between two back-side parts instead of their courtyards (mm, None:
        # courtyards), and the centre square (Chebyshev mm from the BGA centre) whose signal balls leave on no layer
        # of the capacitors
        "gap": None, "clear": None,
        # issue 216: two parts may share one ground via (their ground copper meets there, the rest gap apart)
        "pair": False,
        "weight": None,             # issue 216: the count's weight per package ({ "0603" = 2 }; absent: 1 each)
        "diagonal": None,           # issue 220: { angles = [45, 135], packages = ["0201", "0402"] } solved with the straight
        # issue 229: the parts apart exactly (their courtyards never overlap, pads at least part_gap apart; caps.py
        # `clashes`), with it stub_max 0.4 and the stub as wide as the pad's narrow side (at most 0.254) when not written
        "part_gap": None,
        "far": None,                # issue 229: [cost] cap_far per package ({ "0201" = 3, "0402" = 2, "0603" = 1 })
        "cands_max": None,          # issue 229 / 232: with part_gap the candidates kept per part (None: parts.CANDS_MAX)
        # issue 232 (with part_gap, parts.py): the pads' reach to their vias, step 2's nudge (None: half the grid's step),
        # the ground sites kept per supply site, the feedback rounds, the weights of step 1's cost
        "reach_supply": None, "reach_ground": None, "nudge": None, "grounds_max": None, "rounds_max": None, "weights": None,
        "diagonal_sites": True,     # issue 232: true 45 / 135 degrees wherever both pads reach (round 3), false none
        "order": "size",            # issue 232 round 3: "size" the larger package on the via; issue 252: a table
        "crt_margin": 0.0005,       # issue 232: mm, two courtyards CRT_MIN and this apart in step 2 (parts.CRT_MARGIN)
        "spacing": "body",          # issue 232 round 3: "body" (body + body_gap / 2 the keep-out), "courtyard" (the footprint's)
        "body_gap": 0.30,           # issue 232 round 3: mm, two parts' bodies at least this far apart
        "backoff_radius": 2.5,      # issue 232 neighbours: ball pitches (model.BACKOFF_RADIUS)
        "prune_by": None,           # issue 252: "combo" every (supply site, ground site, orientation) first, then by cost
        "per_part": None,           # issue 252: with prune_by = "combo" the candidates kept per part of a type (parts.PER_PART)
        "more_vias": False,         # issue 252 (more vias): a part's via beyond the balls' own (a half-diagonal to a ball)
        "large": None,              # issue 252 (more vias): { from = "4.7u", reach = 1.5 } the large parts' supply reach
        "corner_rows": False,       # issue 252: a low-priority ball's corner kept, per ball (model.place)
        "one_more": False,          # issue 252: the "one more" question before the back-off (model._one_more)
        "body": None}               # issue 232 round 3: { "0201" = [0.6, 0.3], ... } the bodies (default caps.BODY)     # issue 232: 45 / 135 degrees for two diagonal sites (never an 0603); false: none
CAPS_186 = ("prune", "culprits", "per_via_free", "rings", "gap", "clear", "pair", "weight",
            "diagonal", "part_gap", "far", "cands_max", "reach_supply", "reach_ground", "nudge", "grounds_max", "rounds_max",
            "weights", "diagonal_sites", "order", "crt_margin", "spacing", "body_gap", "body",
            "backoff_radius", "prune_by", "per_part", "more_vias", "large", "corner_rows", "one_more")     # (and 216's, 204's, 220's, 229's, 232's)
PART_STUB_MAX = 0.4   # issue 229: [caps] stub_max with part_gap when not written (mm; the official boards' stubs ~0.24)
PART_STUB_W = 0.254   # issue 229: the widest stub with part_gap when stub_width is not written (else the pad's narrow side)
CAP_TIME = 120.0      # issue 76 / 186: the capacitors' placing model's seconds without [solve] cap_time (at most [solve] time)
GEOMETRY = {"space": None, "lane_shift": 0.005}     # fan.toml [geometry] (issue 161; lane_shift issue 177; issue 259:
                                                    # fill went, "last" always)
REFERENCE = ("boards", "edge_vias", "ring1_blocked", "track_gap", "tol", "rings", "planes", "caps", "small")   # fan.toml [reference.<ref>]
REF_CAPS = ("placed", "in_pad", "touch", "stub", "pad_via")    # issue 76: [reference.<ref>] caps = {...}, compared in the report only
REF_PLANE = ("vias", "pieces", "largest", "on_lattice", "ortho", "thin_mm", "block_centres")     # issue 179: three; 187: block_centres
OUT = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}     # issue 161: an outward via site's direction from its ball
PAIRS = {"join": 1.0, "uncoupled": 1.0}     # fan.toml [pairs] (issue 160)
PAIR_CLASS = {"name": None, "match": None, "width": None, "gap": None, "netclass": None, "layers": None,
              "uncoupled_l1": 0.95, "uncoupled_via": 3.8, "late": False}      # board.toml [[pairs.class]] (issue 222)
PAIR_KEYS = ("group", "detect", "pair", "not", "class")                       # board.toml [pairs] (issue 222)
PAIR_TOL = 1.05       # a pair's two track ends at most this many times its pitch (track + clearance) apart (issue 160)
BEND_TOL = 1.1        # two tracks count as together within this many pitches: at a 45 degree bend of two parallel
                      # tracks a corner of one stands pitch / cos(22.5) = 1.082 pitches from the other (issue 160)
SOLVE = {"seed": 1, "threads": 4, "time": 300.0, "prove": "count", "cap_time": None,     # issue 186: cap_time
         "small_first": False,                                                          # issue 188
         "route_time": None,                                                            # issue 196 follow-up
         "lanes": "must",                                                               # issue 211
         "lane_choices": 12,                                                            # issue 247 (lanes = "choose")
         "plan": None,                                                                  # issue 204 part two
         "neck_rounds": 3,                                                              # issue 204 part two (model.NECK_ROUNDS)
         "least_nodes": None, "least_gap": None,                                       # issue 241
         "unknown": "stop",                                                             # issue 228 (round 4 follow-up)
         "path_rounds": 2,                                                              # issue 232 (K323)
         "join_tie": False,                                                             # issue 252
         "engine": "scipy", "engine_nodes": None,                                       # issue 252 (more vias)
         "plane_move": None,                                                            # issue 252 (back-off)
         "lanes_back": None,                                                            # issue 252 (level 3)
         "small_window": False,                                                         # issue 235 / 258 (off or "C")
         "small_window_budget": None,                                                   # issue 272 (window.WINDOW_BUDGET)
         "limit": "seconds", "node_rate": None}                                         # issue 245
# Issue 259: the keys of an old way, deleted with it: the present way each names (a fan.toml that writes one: exit 2)
# Issue 259: the one table of the deleted keys and values, each with the present way and its issue or K-item. A key is
# (table, key) or (table, key, value); the tables: "solve", "caps", "geometry", "cost" (fan.toml's tables), "bga" (a
# [bga.<ref>] table, its keys and sub-tables), "group" (a [[group]] entry). data.load refuses a fan.toml that writes any
# of them (exit 2) and names each with its present way (gone()).
GONE = {
    # [solve] (issue 259 batch 1a)
    ("solve", "levels"): "the three levels are the only way (issue 243)",
    ("solve", "level1"): "level 2 holds a level-1 ball's layer and lets it take any of its sites (\"site\"; issue 243)",
    ("solve", "unit_nodes"): "the levels' models always know a pair unit's lone way (\"hard\"; issue 246, K340)",
    ("solve", "least_at_limit"): "the low-priority cost solve's solution at its limit is used once checked (\"use\"; "
                                 "issue 241)",
    ("solve", "neck_by"): "a block's neck is judged by ball (\"ball\"; issue 204)",
    ("solve", "pinch"): "a pinching pair of vias is kept apart in every model (\"hard\"; issue 213)",
    ("solve", "path_fix"): "a ball the paths lost is banned in that choice (\"ban\"; issue 232, K324)",
    ("solve", "path_window"): "it belonged to path_fix = \"window\" (issue 232, K324)",
    ("solve", "small_first", "must"): "the must level turns the signal balls into pads or via-only balls, so the three "
                                      "levels' level 1 would not stand (use \"lanes\"; issue 243)",
    # [solve] the windows (batch 2; [solve] small_window stays: off or "C")
    ("solve", "small_window", "A"): "the windows' variant \"C\" (issue 235 step 7; A / B lost against it)",
    ("solve", "small_window", "B"): "the windows' variant \"C\" (issue 235 step 7; A / B lost against it)",
    ("solve", "small_window_hold"): "with small_window = \"C\" a line a window does not lay keeps nothing (false; issue "
                                    "235)",
    ("solve", "small_window_thin"): "a window lays a line at 0.2 from its via but in issue 258's retries (false; issue "
                                    "235)",
    ("solve", "small_window_frozen"): "a window's own paths, the field outside frozen (true; the relay went; issue 235 "
                                      "step 8)",
    ("solve", "small_window_lines"): "issue 258's lines rules come with small_window = \"C\" (true)",
    ("solve", "small_window_layers"): "small_window_layers is gone: a best-effort small supply's [[bga.<ref>.track]] lists "
                                      "every layer it may use (layers) and the one(s) the assignment uses (prefer); the "
                                      "windows use them all (issue 235 step 8)",
    # [caps] (batch 3; CLEANUP-259.md section 12)
    ("caps", "solve"): "the placing model counts first, then the cost with the count held (\"count\"; issue 186)",
    ("caps", "backoff"): "the \"local\" back-off: a lost ball's culprit banned, the parts placed again with one count "
                         "(K196)",
    ("caps", "first"): "the lanes and the parts are choices of one model (lanes = \"choose\", issue 247; issue 204: "
                       "54 against 55)",
    ("caps", "ground_sectors"): "per supply site a ground site in each 45 degree sector first (K319)",
    ("caps", "best_effort"): "a best-effort small supply's culprits are banned at once (\"ban\"; K321, K322)",
    ("caps", "backoff_free"): "the placed parts near the lost ball and its culprits may move in a back-off round "
                              "(\"near\"; K326)",
    ("caps", "order", "far"): "\"size\" or a table per package (issue 232 round 3: issue 229's order lost, K319)",
    ("caps", "diagonal_sites", "diagonal"): "true (45 degrees wherever both pads reach) or false (none) (issue 232 round "
                                            "3: 45 degrees only between two diagonal sites lost, K319)",
    # [geometry] (batch 4)
    ("geometry", "fill"): "the [[plane]] fill after the widening, judged on the drawn copper (\"last\"; issue 252, "
                          "K349)",
    # [cost] (batch 5)
    ("cost", "small_tight"): "it weighed the must level's best-effort small supplies, gone with small_first = \"must\" "
                             "(it made them zig-zag: K210)",
    # [bga.<ref>] and [[group]] (before issue 259; their texts moved here)
    ("bga", "width"): "the in-area values are the rule area's, given in place.toml [rule_areas] (width = [min, max], via = "
                      "[diameter, drill], clearance) and written into the rule file by make_project (issue 130)",
    ("bga", "clearance"): "the in-area values are the rule area's, given in place.toml [rule_areas] (issue 130)",
    ("bga", "via_size"): "the in-area values are the rule area's, given in place.toml [rule_areas] (issue 130)",
    ("bga", "pair"): "the pairs are declared in board.toml [[pairs.group]] (bases: the nets <base>_P / <base>_N), not in "
                     "fan.toml (issue 75)",
    ("bga", "unconnected", "plan"): "unconnected = \"low\" (issue 234 renamed \"plan\" to \"low\")",
    ("group", "spare"): "the low-priority balls are named by [bga.<ref>.low] nets (issue 234)",
}


def gone(fan):
    """Issue 259: the GONE entries a fan.toml (its parsed dict) writes. -> ["<where> <key>[ = value]: <present way>"]."""
    scopes = {t: [fan.get(t)] for t in ("solve", "caps", "geometry", "cost")}
    scopes["bga"] = [(ref, v) for ref, v in sorted((fan.get("bga") or {}).items()) if isinstance(v, dict)]
    scopes["group"] = [(g.get("name"), g) for g in (fan.get("group") or []) if isinstance(g, dict)]
    out = []
    for k, why in GONE.items():
        for item in scopes.get(k[0], []):
            name, d = item if k[0] in ("bga", "group") else (None, item)
            if not isinstance(d, dict) or k[1] not in d or (len(k) == 3 and d[k[1]] != k[2]):
                continue
            if k == ("bga", "width") and isinstance(d["width"], list) and d["width"] and all(isinstance(x, dict) for x in d["width"]):
                continue                                     # issue 279: [[bga.<ref>.width]], a signal net's own width
            where = {"bga": "[bga.%s]" % name, "group": "[[group]] %s" % name}.get(k[0], "[%s]" % k[0])
            out.append("%s %s%s: %s" % (where, k[1], " = %s" % json.dumps(k[2]) if len(k) == 3 else "", why))
    return sorted(out)


SHARE = {"mode": "auto", "balls": 2, "max": None}
PLANE = {"per_via": 1, "reach": 0}     # a [[bga.<ref>.plane]] entry's defaults (issue 153; issue 280: own_via / ratio none)
OWN_ALL = "all"       # issue 267: every ball of the net with a via of its own ([[track]]'s default; issue 280: [[plane]] writes it)
REACH_MAX = 2
MOVERS = ("signal", "track", "via", "low")   # the kinds of ball that count as out or left
_NAME = re.compile(r"^([A-Za-z]+)(\d+)$")


class FanError(ValueError):
    """Data the tool cannot work with (fan.toml, board.toml, the geometry)."""


def jedec(k):
    """Row letters of index k: A .. Y without I O Q S X Z, then AA, AB ..."""
    n = len(JEDEC)
    return JEDEC[k] if k < n else JEDEC[k // n - 1] + JEDEC[k % n]


def strip_cap(width, w, s, halves):
    """Tracks of width w, spacing s through a strip `width` wide between two obstacle positions; `halves` holds, for
    each obstacle that is there (0, 1 or 2), its half-width with its clearance to a track's edge. An open side shares
    the spacing with the next strip."""
    free = width - sum(halves)
    k = 0
    while (k + 1) * w + k * s + (2 - len(halves)) * s / 2 <= free + 1e-9:
        k += 1
    return k


def strip_caps(pitch, w, s, half):
    """strip_cap of a strip one pitch wide with 0, 1, 2 equal obstacles at its sides."""
    return [strip_cap(pitch, w, s, [half] * n) for n in (0, 1, 2)]


class Ball:
    def __init__(self, name, c, r, net):
        self.name, self.c, self.r, self.net = name, c, r, net
        self.kind = "nc"            # plane | signal | track | nc; since issue 153 also via (a signal ball of
                                    # [[bga.<ref>.via_only]]) and (issue 234) low: a low-priority signal
                                    # ball ([bga.<ref>.low], or no net under unconnected = "low": then plan_only)
        self.policy = None          # a plane ball: the index of its [[bga.<ref>.plane]] entry, or None
        self.group = None           # line group name
        self.cls = 0                # flow class index
        self.layers = []            # layers it may leave on (signal, track)
        self.sites = []             # via sites it may use, [(i, j)]
        self.pin = None             # {"layer": .., "site": ..} as written
        self.boundary = False       # a plane ball with no site inside its own block (listed; any open site)
        self.width = None           # a supply that leaves as a track: its [[track]] entry's width (issue 161)
        self.unit = None            # issue 178, a [[track]] wide = "unit" ball: the narrow tracks' room its track takes
        self.exit_w = None          # ... its entry's exit_width, join, and the entry's index
        self.join = False
        self.entry = None
        self.entry_k = None         # issue 267, a [[track]] ball: its entry's index (any entry; `entry` only some)
        self.small = False         # issue 188, a [[track]] ball with width under [solve] small_first: the small supplies'
        self.thin = None            # level; its thin start widths (widest first, the area's narrowest last), settle,
        self.settle = None          # exit_from (pitches), beside (mm); join is then "ball", "via" or False
        self.exit_from = None
        self.beside = None
        self.must = False           # issue 188, third round: a small supply whose class width is required
        self.prefer = None          # issue 235 step 8: its entry's prefer (the layers the assignment uses: self.layers)
        self.win_layers = None      # ... and every layer of the entry (the small supplies' windows, window.py)
        self.lane_weight = 1.0      # issue 247: its entry's weight (lanes = "choose")
        self.width_must = False     # issue 279, a signal or low-priority ball of a [[bga.<ref>.width]] entry (width is
        self.width_rule = None      # then its own width; with must, unit its k narrow tracks: sig_unit): must, and the
                                    # rule of the rule file that lets it be wider than the area's signal width (or None)
        self.plan_only = False      # issue 234: a ball without a net under unconnected = "low": planned (layer, via site,
                                    # path), never drawn; the geometry step and the check hold the copper against its
                                    # plan. A low-priority ball with a net (kind "low", not plan_only) is drawn and
                                    # checked as a signal

    def corners(self):
        return [(self.c + di, self.r + dj) for di, dj in CORNERS.values()]

    def may_more(self, site):
        """Issue 252 / 268, [caps] more_vias: may this ball carry a more via (a part's via joined to it on the pad layer
        by the half-diagonal) at `site`? Every kind with a net that is drawn (not nc, low or plan_only; a via-only ball
        too: two parts may need two corner sites of one ball), the site one of its corners and one it may use. The one
        rule of the placing and main models (model._more_track), the product (model.more_vias_of) and its check."""
        return self.kind not in ("nc", "low") and not self.plan_only and tuple(site) in self.corners() and tuple(site) in self.sites

    def corner_name(self, site):
        """NE, NW, SE, SW; an outward site (issue 161): the side it lies on, N, E, S or W; (issue 226) a corridor's
        midpoint site: "m" and the way to it (mSE: south-east of the ball, half a pitch east)."""
        if len(site) == 3 and site[2]:
            x, y = mid_pos(site)
            return "m" + ("N" if y < self.r else "S" if y > self.r else "") + ("W" if x < self.c else "E" if x > self.c else "")
        if len(site) == 3:
            return next(k for k, (dx, dy) in OUT.items() if (self.c + dx, self.r + dy) == tuple(site[:2]))
        return next(k for k, (di, dj) in CORNERS.items() if (self.c + di, self.r + dj) == tuple(site))


class Bga:
    """One ball array on its lattice. Columns c = 0 .. ncol-1 along +x, rows r = 0 .. nrow-1 along +y (board axes, the
    part as placed). A via site (i, j) is the cell centre between columns i-1, i and rows j-1, j (i = 0 .. ncol,
    j = 0 .. nrow); on the pad layer tracks run from site to site, on the other layers from lattice point to lattice
    point, (c, r) = -1 .. ncol, -1 .. nrow, the outermost ones being the rim (out of the ball field)."""

    def xy(self, c, r):
        """A lattice point (ball position) relative to the BGA centre, mm."""
        return (round((c - (self.ncol - 1) / 2) * self.px, 4), round((r - (self.nrow - 1) / 2) * self.py, 4))

    def site_xy(self, i, j):
        return (round((i - 0.5 - (self.ncol - 1) / 2) * self.px, 4), round((j - 0.5 - (self.nrow - 1) / 2) * self.py, 4))

    def via_xy(self, s):
        """A via site's position: a site (i, j) of the field, or (issue 161) an outward site (c, r, 0), the lattice
        point (c, r) one pitch beyond a ring-1 ball; (issue 226) a corridor's midpoint site (c, r, 1) / (c, r, 2), half
        a pitch east / south of the empty position (c, r)."""
        if len(s) == 3 and s[2]:
            return self.xy(*mid_pos(s))
        return self.xy(s[0], s[1]) if len(s) == 3 else self.site_xy(s[0], s[1])

    def is_edge(self, s):
        """Issue 161: a via site on the outermost row (outside ring 1)."""
        return len(s) == 2 and (s[0] in (0, self.ncol) or s[1] in (0, self.nrow))

    def slots(self):
        """Issue 161: ring 1's slots, the pad-layer strips between two neighbouring positions of ring 1, as (the site
        inside, the site in front on the rim), north, east, south, west."""
        n, e, s, w = ([((i, 1), (i, 0)) for i in range(1, self.ncol)], [((self.ncol - 1, j), (self.ncol, j)) for j in range(1, self.nrow)],
                      [((i, self.nrow - 1), (i, self.nrow)) for i in range(1, self.ncol)], [((1, j), (0, j)) for j in range(1, self.nrow)])
        return n + e + s + w

    def rim_out(self, n):
        """Issue 161: the outward sites beside a pad-layer rim node (a track that leaves by it passes between them)."""
        i, j = n
        if j == 0 and 0 < i < self.ncol:
            return [(i - 1, -1, 0), (i, -1, 0)]
        if j == self.nrow and 0 < i < self.ncol:
            return [(i - 1, self.nrow, 0), (i, self.nrow, 0)]
        if i == 0 and 0 < j < self.nrow:
            return [(-1, j - 1, 0), (-1, j, 0)]
        if i == self.ncol and 0 < j < self.nrow:
            return [(self.ncol, j - 1, 0), (self.ncol, j, 0)]
        return []

    def node_xy(self, layer, n):
        return self.site_xy(*n) if layer == self.pad_layer else self.xy(*n)

    def ring(self, c, r):
        return min(c, r, self.ncol - 1 - c, self.nrow - 1 - r) + 1

    # ---- the two graphs
    def nodes(self, layer):
        if layer == self.pad_layer:
            return [(i, j) for i in range(self.ncol + 1) for j in range(self.nrow + 1)]
        return [(c, r) for c in range(-1, self.ncol + 1) for r in range(-1, self.nrow + 1)]

    def rim_sides(self, layer, n):
        """The sides a node lies outside of ("" for a node inside the field); a corner node has two."""
        lo, hx, hy = (0, self.ncol, self.nrow) if layer == self.pad_layer else (-1, self.ncol, self.nrow)
        return "".join(s for s, hit in (("N", n[1] == lo), ("E", n[0] == hx), ("S", n[1] == hy), ("W", n[0] == lo)) if hit)

    def edges(self, layer):
        """[(a, b)] with b = a + (1, 0) or (0, 1); no edge between two rim nodes (a rim node is the end of a path)."""
        out = []
        ns = set(self.nodes(layer))
        for a in sorted(ns):
            for d in ((1, 0), (0, 1)):
                b = (a[0] + d[0], a[1] + d[1])
                if b in ns and not (self.rim_sides(layer, a) and self.rim_sides(layer, b)):
                    out.append((a, b))
        return out

    def flank(self, layer, a, b):
        """The two obstacle positions at the sides of the strip the edge a-b crosses: ball positions on the pad layer,
        via sites on the others; and the strip's width."""
        if layer == self.pad_layer:
            if b[0] != a[0]:
                return [(a[0], a[1] - 1), (a[0], a[1])], self.py
            return [(a[0] - 1, a[1]), (a[0], a[1])], self.px
        if b[0] != a[0]:
            return [(a[0] + 1, a[1]), (a[0] + 1, a[1] + 1)], self.py
        return [(a[0], a[1] + 1), (a[0] + 1, a[1] + 1)], self.px

    def caps(self, layer, width):
        table = self.top_caps if layer == self.pad_layer else self.in_caps
        return table["x" if abs(width - self.px) < 1e-9 else "y"]

    def feed(self, layer, site):
        """The nodes a via at `site` can start from on a layer that is not the pad layer (issue 206: a via on an empty
        position, (c, r, 0), its own lattice point; issue 226: a corridor's midpoint site, the two empty positions
        beside it on the corridor's line)."""
        if len(site) == 3 and site[2]:
            return list(mid_ends(site))
        if len(site) == 3:
            return [(site[0], site[1])]
        i, j = site
        return [(i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j)]

    def tie_strip(self, p, q):
        """The pad-layer edge a tie between the orthogonally adjacent ball positions p and q crosses (issue 153): the
        strip between the two balls; its two ends are the via sites at the tie's sides."""
        (c, r), (c2, r2) = sorted([tuple(p), tuple(q)])
        return ((c + 1, r), (c + 1, r + 1)) if r == r2 else ((c, r + 1), (c + 1, r + 1))

    def diag_site(self, p, q):
        """Issue 167: the via site a diagonal tie between the ball positions p and q passes (None: not diagonal
        neighbours)."""
        if abs(p[0] - q[0]) != 1 or abs(p[1] - q[1]) != 1:
            return None
        return (max(p[0], q[0]), max(p[1], q[1]))

    def pos(self, name):
        """A position name ("K7", with or without a ball) -> (c, r)."""
        k = _NAME.match(name)
        if not k or k.group(1).upper() not in self.letters or int(k.group(2)) not in self.numbers:
            raise FanError("%s: no position %s on this array" % (self.ref, name))
        a, b = self.letters[k.group(1).upper()], self.numbers[int(k.group(2))]
        return (b, a) if self.letters_are_rows else (a, b)


class Problem:
    pass


def power_level(B):
    """Issue 243 (the three levels): the high-priority balls of level 2 (the power level), from the data: the
    balls of the [[plane]] nets and the ground (kind "plane"), the balls of a [[track]] entry with width, and the balls an
    in-field part's rail pad connects to (its entry's `balls`, else every ball of its rail net; a part that returns on a
    plane net (ret) its return net's balls too), a signal or via-only ball among them as well (DDR_VREFOUT, DDR_RZQ,
    HDMI_TX_REXT ...). A low-priority ball stays in level 3. -> {ball}."""
    nets, named = set(), set()
    for p in getattr(B, "cap_parts", None) or ():
        if p.get("balls"):
            named |= set(p["balls"])
        else:
            nets.add(p["rail"])
        if p.get("ret"):
            nets.add(p["gnd"])
    return {n for n, b in B.balls.items() if b.kind in MOVERS + ("plane",) and b.kind != "low"
            and (b.kind == "plane" or (b.kind == "track" and b.width is not None) or n in named or (b.net and b.net in nets))}


def need_vias(B):
    """{net: (balls of the net on this BGA, the number of them that must have a via of their own)} for the nets of the
    [[bga.<ref>.plane]] entries (issue 267: own_via / ratio, per net; B.floors). A ball has a via of its own when it can
    be matched to a via that carries its assigned dog-bone and is credited to no other ball: the number counted per net
    is the number of distinct vias of the net's assigned dog-bones (a part's more via and a fill via never count)."""
    return {net: (f["balls"], f["need"]) for net, f in sorted((getattr(B, "floors", None) or {}).items()) if f["kind"] == "plane"}


# ---------------------------------------------------------------------------------------------------- issue 267
OWN_TEXT = ("a ball has a via of its own when it can be matched to a via that carries its assigned dog-bone and is "
            "credited to no other ball (two balls on one via count once; a part's more via and a fill via never count)")


def _short_ratio(x):
    """A ratio written with at most 4 decimals that equals x exactly, else None."""
    r = round(x, 4)
    return r if abs(r - x) < 1e-9 else None


def floor_of(label, spec, counts):
    """Issue 267: one entry's requirement per net. label: "<file> [[bga.U1.plane]] entry <k> (nets = [...])"; spec: the
    entry as written (own_via, ratio); counts: {net: the entry's balls of that net on this BGA}. -> {net: (need, how)},
    how "all" | "count" | "ratio" | "none". Refused (FanError, per net) when a value gives no whole number of balls."""
    own, ratio = spec.get("own_via"), spec.get("ratio")
    if own is not None and ratio is not None:
        raise FanError("%s: own_via and ratio: write one of the two (own_via, a count, is the clearer)" % label)
    out = {}
    if ratio is not None:
        if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or ratio < 1.0:
            raise FanError("%s: ratio = %r: balls per ball with a via of its own, a number >= 1 (no floor: own_via = 0)" % (label, ratio))
        bad = []
        for net, k in sorted(counts.items()):
            x = k / float(ratio)
            if abs(x - round(x)) > 1e-9:
                lo, hi = int(math.floor(x)), int(math.ceil(x))
                alt = ["ratio = %g gives %d" % (_short_ratio(k / float(n)), n) for n in (lo, hi) if n > 0 and _short_ratio(k / float(n)) is not None]
                bad.append((net, k, x, lo, hi, alt))
            else:
                out[net] = (int(round(x)), "ratio")
        if bad:
            lines = ["  %s, %d balls: %d / %g = %.3f, not a whole number; write %d or %d%s" % (
                net, k, k, ratio, x, lo, hi, " (or %s)" % ", ".join(alt) if alt else "") for net, k, x, lo, hi, alt in bad]
            table = ", ".join("%s = %s" % (net, out[net][0] if net in out else "%d|%d" % (b[3], b[4]))
                              for net in sorted(counts) for b in [next((y for y in bad if y[0] == net), None)])
            raise FanError("%s: ratio = %g asks each net for balls / ratio balls with a via of their own; for %d of its nets "
                           "that is not a whole number, and the tool does not round it (issue 267):\n%s\n"
                           "Write the counts instead, one per net: own_via = { %s } (pick one of each a|b; %s)" % (
                               label, ratio, len(bad), "\n".join(lines), table, OWN_TEXT))
        return out
    own = OWN_ALL if own is None else own
    vals = own if isinstance(own, dict) else {net: own for net in counts}
    if isinstance(own, dict):
        miss = sorted(set(counts) - set(own))
        if miss:
            raise FanError("%s: own_via names %s; the entry also holds %s: give each net of the entry a count, \"all\" or 0" % (
                label, ", ".join(sorted(own)) or "no net", ", ".join("%s (%d balls)" % (n, counts[n]) for n in miss)))
        extra = sorted(set(own) - set(counts))
        if extra:
            raise FanError("%s: own_via names %s, which no ball of this entry carries (its nets here: %s)" % (
                label, ", ".join(extra), ", ".join("%s (%d balls)" % (n, counts[n]) for n in sorted(counts)) or "none"))
    for net, k in sorted(counts.items()):
        v = vals[net]
        if v == OWN_ALL:
            out[net] = (k, "all")
        elif isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= k:
            out[net] = (v, "none" if v == 0 else "count")
        elif isinstance(v, int) and not isinstance(v, bool) and v > k:
            raise FanError("%s: own_via = %d for %s: it has %d balls here (at most %d, or \"all\")" % (label, v, net, k, k))
        else:
            raise FanError("%s: own_via = %r%s: a whole number of balls (0 = no floor, \"all\" = every ball), or a table "
                           "{ NET = n }; for a share of the balls write ratio (balls per ball with a via of its own; %s)" % (
                               label, v, " for %s" % net if isinstance(own, dict) else "", OWN_TEXT))
    return out


def own_missing(label, ref, counts):
    """Issue 280: the message for a [[plane]] entry that writes neither own_via nor ratio (refused: one via per ball is no
    silent default). counts: {net: the entry's balls of that net on this BGA}. The message is the filler's guide."""
    nets = ", ".join("%s (%d balls)" % (n, counts[n]) for n in sorted(counts)) or "none (no plane ball of %s matches its nets)" % ref
    return ("%s writes neither own_via nor ratio: how many balls of each net must have a via of their own is not "
            "implied (issue 280; \"all\" is no longer the default). Its nets on %s: %s.\n"
            "Write one of: own_via = n (a count, the same for each net of the entry, at most its balls); "
            "own_via = { %s } (a count per net, every net of the entry named); own_via = \"all\" (every ball a via of its "
            "own); own_via = 0 (no floor, the report says so); or ratio = r (balls / r per net, only where that is a "
            "whole number for every net).\n"
            "Which number: the vendor's where it gives one (the source beside it in a comment); else one judged from "
            "the ball array and the net (how many balls, how many free via sites, how dense the net is), its reason in "
            "a comment, listed for the user's review. (%s)" % (
                label, ref, nets, ", ".join("%s = n" % n for n in sorted(counts)) or "NET = n", OWN_TEXT))


def _floors(B, spec, fan):
    """Issue 267: B.floors {net: {"kind": "plane" | "track", "balls", "need", "how", "entries": [index]}} for every net of
    a [[plane]] entry and of a [[track]] entry; a track net in several entries sums its entries' requirements (each for
    its own balls). A [[track]] entry whose join = "ball" pairs may put two balls on one via must state its count.
    Issue 280: a [[plane]] entry that writes neither own_via nor ratio is refused (own_missing); a [[track]] entry keeps
    the default "all". fan: the fan.toml's file name (for the messages)."""
    B.floors = {}
    for kind, entries in (("plane", spec.get("plane", [])), ("track", spec.get("track", []))):
        for k, e in enumerate(entries):
            if kind == "plane":
                mine = [b for b in B.balls.values() if b.kind == "plane" and b.policy == k]
            else:
                mine = [b for b in B.balls.values() if b.kind == "track" and b.entry_k == k]
            counts = collections.Counter(b.net for b in mine)
            label = "%s [[bga.%s.%s]] entry %d (%s)" % (fan, B.ref, kind, k + 1, "nets = %s" % json.dumps(e.get("nets")) if e.get("nets")
                                                         else "balls = %s" % json.dumps(e.get("balls")))
            if kind == "plane" and "own_via" not in e and "ratio" not in e:
                raise FanError(own_missing(label, B.ref, dict(counts)))       # issue 280: no number unless written
            got = floor_of(label, e, dict(counts))
            if kind == "track":
                pairs = [(p, q) for p, q, _ in B.ball_joins if B.balls[p].entry_k == k]
                if pairs and "own_via" not in e and "ratio" not in e:
                    nets = collections.Counter(B.balls[p].net for p, _ in {(p, q) for p, q in pairs})
                    raise FanError("%s: join = \"ball\" may put two of its balls on one via (%s), and two balls on one via "
                                   "count as one via of their own (issue 267: %s); the default own_via = \"all\" could then never "
                                   "hold. Write the count this entry asks for, per net: own_via = { %s } with every join "
                                   "taken (or more, up to the balls; or drop join = \"ball\" for a via per ball)" % (
                                       label, ", ".join("%s + %s" % pq for pq in sorted(set(pairs))), OWN_TEXT,
                                       ", ".join("%s = %d" % (n, counts[n] - _max_joins(B, pairs, n)) for n in sorted(counts))))
            for net, (need, how) in got.items():
                f = B.floors.setdefault(net, {"kind": kind, "balls": 0, "need": 0, "how": [], "entries": []})
                f["balls"] += counts[net]
                f["need"] += need
                f["how"].append(how)
                f["entries"].append(k + 1)
    for f in B.floors.values():
        hs = set(f["how"])
        f["how"] = hs.pop() if len(hs) == 1 else "count"


def _max_joins(B, pairs, net):
    """The most join = "ball" pairs of the net that can be taken together (no ball in two): a small matching by hand."""
    ps = sorted({(p, q) for p, q in pairs if B.balls[p].net == net})
    best = 0
    for m in range(1, len(ps) + 1):
        for combo in itertools.combinations(ps, m):
            used = [n for pq in combo for n in pq]
            if len(used) == len(set(used)):
                best = m
                break
    return best


def farads(v):
    """Issue 252: a capacitance as a footprint's value or a data key writes it ("4.7uF", "4u7", "100nF", "10 uF", a
    number in farads) -> farads, or None when it is no capacitance."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    if not isinstance(v, str):
        return None
    k = re.match(r"\s*(\d+(?:\.\d+)?)\s*([pnuµm])(\d*)\s*F?\b", v, re.I)
    if not k:
        return None
    scale = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3}[k.group(2).lower()]
    x = float(k.group(1) + ("." + k.group(3) if k.group(3) else ""))
    return x * scale


# ---------------------------------------------------------------------------------------------------- pairs (issue 160)
def walks(B, L, start, J, banned=frozenset()):
    """The lattice paths of at most J steps from `start` on layer L, each step towards its end (a monotone path; the
    0-step path first): along the layer's edges, through no rim node but the last, through no node of `banned`.
    -> [tuple of nodes]."""
    nodes, edges = set(B.nodes(L)), set(B.edges(L))
    if start in banned or start not in nodes:
        return []
    out = [(start,)]
    if B.rim_sides(L, start):
        return out
    for dx in range(-J, J + 1):
        for dy in range(-J, J + 1):
            k = abs(dx) + abs(dy)
            if not 0 < k <= J:
                continue
            steps = [(1 if dx > 0 else -1, 0)] * abs(dx) + [(0, 1 if dy > 0 else -1)] * abs(dy)
            for order in sorted(set(itertools.permutations(steps))):
                path, ok = [start], True
                for d in order:
                    a = path[-1]
                    b = (a[0] + d[0], a[1] + d[1])
                    if (min(a, b), max(a, b)) not in edges or b in banned or B.rim_sides(L, a):
                        ok = False
                        break
                    path.append(b)
                if ok:
                    out.append(tuple(path))
    return out


LOW_KEYS = ("nets", "netclasses", "balls")      # issue 234: [bga.<ref>.low]


def _low(P, B, spec, where):
    """Issue 234: [bga.<ref>.low] -> its signal balls become kind "low" (solved after the high-priority ones, drawn as
    signals). nets: net names or fnmatch patterns; netclasses: the board's net classes (the KiCad project's
    netclass_patterns: a net is in a class when one of its patterns matches); balls: ball names (signal balls only).
    Only signal balls are taken (not plane, track or via-only ones); an entry that finds none, a name of no ball and a
    class the project does not have are refused."""
    if spec is None:
        return
    lw = "%s [bga.%s.low]" % (os.path.basename(P.fan_path), B.ref)
    if not isinstance(spec, dict) or not spec or set(spec) - set(LOW_KEYS):
        raise FanError("%s: takes %s (lists), not %s" % (lw, " / ".join(LOW_KEYS), sorted(spec) if isinstance(spec, dict) else repr(spec)))
    for k, v in spec.items():
        if not isinstance(v, list) or not v or not all(isinstance(x, str) and x for x in v):
            raise FanError("%s: %s = %r (a list of names)" % (lw, k, v))
    sig = {n: b for n, b in B.balls.items() if b.kind == "signal"}
    hit, none = set(), []
    for pat in spec.get("nets", []):
        m = {n for n, b in sig.items() if fnmatch.fnmatchcase(b.net, pat)}
        hit |= m
        if not m:
            none.append("nets %s" % pat)
    if spec.get("netclasses"):
        try:
            ns = json.load(open(P.pro, encoding="utf-8")).get("net_settings", {})
        except (OSError, ValueError) as e:
            raise FanError("%s: netclasses: the board's KiCad project %s cannot be read (%s)" % (lw, P.pro, e))
        names = {c.get("name") for c in ns.get("classes", [])}
        for c in spec["netclasses"]:
            if c not in names:
                raise FanError("%s: netclasses: %s is no net class of %s" % (lw, c, os.path.basename(P.pro)))
            pats = [x["pattern"] for x in ns.get("netclass_patterns") or [] if x.get("netclass") == c]
            m = {n for n, b in sig.items() if any(fnmatch.fnmatchcase(b.net, x) for x in pats)}
            hit |= m
            if not m:
                none.append("netclasses %s" % c)
    for n in spec.get("balls", []):
        if n not in B.balls:
            raise FanError("%s: balls: %s is no ball of %s" % (lw, n, B.ref))
        if n not in sig:
            raise FanError("%s: balls: %s is a %s ball, not a signal ball" % (lw, n, B.balls[n].kind))
        hit.add(n)
    if none:
        raise FanError("%s: finds no signal ball: %s" % (lw, ", ".join(none)))
    for n in hit:
        B.balls[n].kind = "low"


def pair_ready(B, p, q):
    """Can the pair (p, q) leave as one unit at all: two signal balls of one flow class (issue 222: or two low-priority balls,
    a low-priority pair)."""
    bp, bq = B.balls[p], B.balls[q]
    return bp.kind == bq.kind and bp.kind in ("signal", "low") and bp.cls == bq.cls


def pair_strict(B, p, q):
    """Issue 222: a low-priority pair of a class: in the low-priority level and the paths it leaves as one unit or
    not at all (issue 228: `late` ones too; late frees only the coupling distance)."""
    c = B.pair_cls.get(p) if hasattr(B, "pair_cls") else None
    return c is not None and B.balls[p].kind == "low" and B.balls[q].kind == "low"


def pair_limit(B, p, L):
    """Issue 222: how far a track of the pair at P ball p may run alone on layer L by the model's estimate (from its
    pad, or from its via: less the dog-bone), None for a `late` class or no class (fan.toml [pairs] uncoupled)."""
    c = B.pair_cls.get(p) if hasattr(B, "pair_cls") else None
    if c is None or c["late"]:
        return None
    if L == B.pad_layer:
        return c["uncoupled_l1"]
    return c["uncoupled_via"] - 0.5 * math.hypot(B.px, B.py)


def pair_sides(B, p, q):
    """Issue 222: the sides nearest a pair's two balls, among the sides its flow class may leave by."""
    allowed = B.classes[B.balls[p].cls]["sides"] or list(SIDES)
    d = {}
    for n in (p, q):
        b = B.balls[n]
        for sd, v in (("N", b.r), ("S", B.nrow - 1 - b.r), ("W", b.c), ("E", B.ncol - 1 - b.c)):
            if sd in allowed:
                d[sd] = min(d.get(sd, v), v)
    m = min(d.values()) if d else 0
    return sorted(sd for sd, v in d.items() if v == m)


def pair_line_ok(B, p, q, sp, sq):
    """Issue 222: two adjacent via sites of a pair in line at right angles to a side nearest its balls."""
    sides = pair_sides(B, p, q)
    if sp[0] == sq[0]:                                       # one above the other: at right angles to N / S
        return bool({"N", "S"} & set(sides))
    return bool({"E", "W"} & set(sides))


def unit_tracks(B, key):
    """Issue 222: the narrow tracks a unit flow key takes in a strip: its class's k (pair_k), else 2."""
    if len(key) == 3 and key[2] in getattr(B, "pair_cls", {}):
        return B.pair_cls[key[2]]["k"]
    return 2


# ---------------------------------------------------------------------------------------------------- geometry
def _lattice(ref, pads):
    xs = sorted({round(p["pos"][0], 4) for p in pads})
    ys = sorted({round(p["pos"][1], 4) for p in pads})

    def pitch(v):
        d = [b - a for a, b in zip(v, v[1:])]
        if not d:
            raise FanError("%s: the balls lie on one line" % ref)
        return round(min(d), 4)
    px, py = pitch(xs), pitch(ys)
    at = {}
    for p in pads:
        c, r = (p["pos"][0] - xs[0]) / px, (p["pos"][1] - ys[0]) / py
        if abs(c - round(c)) > 1e-3 or abs(r - round(r)) > 1e-3:
            raise FanError("%s: ball %s is not on an orthogonal lattice of %.4f x %.4f mm (a turned or staggered array: not "
                           "implemented)" % (ref, p["num"], px, py))
        if (round(c), round(r)) in at:
            raise FanError("%s: balls %s and %s on one position" % (ref, at[round(c), round(r)], p["num"]))
        at[round(c), round(r)] = p["num"]
    if len(at) > 4 and len({(c + r) % 2 for c, r in at}) == 1:
        raise FanError("%s: a staggered ball array (every other position of a %.4f mm lattice): not implemented" % (ref, px))
    return px, py, xs[0], ys[0], at


def _labels(bga, at):
    """Position names for the whole lattice, also where no ball is: letters along one axis, numbers along the other,
    read from the balls and continued in JEDEC's order."""
    name = {v: k for k, v in at.items()}
    split = {}
    for n in name:
        k = _NAME.match(n)
        if not k:
            raise FanError("%s: ball name %s is not letters + digits" % (bga.ref, n))
        split[n] = (k.group(1).upper(), int(k.group(2)))
    for rows in (True, False):
        la, nu = {}, {}
        ok = True
        for n, (c, r) in name.items():
            a, b = (r, c) if rows else (c, r)
            if la.setdefault(split[n][0], a) != a or nu.setdefault(split[n][1], b) != b:
                ok = False
                break
        if ok:
            break
    else:
        raise FanError("%s: the ball names do not follow rows and columns" % bga.ref)
    na, nb = (bga.nrow, bga.ncol) if rows else (bga.ncol, bga.nrow)
    seq = [jedec(k) for k in range(na)]
    for cand in (seq, seq[::-1]):
        if all(cand[a] == l for l, a in la.items()):
            la = {l: a for a, l in enumerate(cand)}
            break
    for sign, off in ((1, 1), (-1, nb)):
        if all(n == sign * b + off for n, b in nu.items()):
            nu = {sign * b + off: b for b in range(nb)}
            break
    bga.letters, bga.numbers, bga.letters_are_rows = la, nu, rows
    inv_l, inv_n = {a: l for l, a in la.items()}, {b: n for n, b in nu.items()}

    def label(c, r):
        a, b = (r, c) if rows else (c, r)
        return "%s%s" % (inv_l.get(a, "?"), inv_n.get(b, "?"))
    bga.label = label


def _inside(poly, p, margin):
    """p inside the polygon and at least `margin` from its edge."""
    x, y = p
    hit = False
    dmin = 1e9
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
        dmin = min(dmin, math.hypot(x - x1 - t * dx, y - y1 - t * dy))
    return hit and dmin >= margin - 1e-9


def _match(pats, net):
    return any(fnmatch.fnmatchcase(net or "", p) for p in pats)


def pair_bases(decls, nets, where="board.toml"):
    """The pair bases of board.toml [[pairs.group]] among `nets` (<base>_P and <base>_N both there), sorted. A pattern
    that finds one net of a pair without the other is refused, as rules.len_rules refuses it (KiCad would skip the
    pair without a word)."""
    found = set()
    for d in decls:
        for pat in d.get("bases", []):
            p = {n[:-2] for n in nets if n.endswith("_P") and fnmatch.fnmatchcase(n[:-2], pat)}
            q = {n[:-2] for n in nets if n.endswith("_N") and fnmatch.fnmatchcase(n[:-2], pat)}
            lone = sorted([b + "_P" for b in p - q] + [b + "_N" for b in q - p])
            if lone:
                raise FanError("%s [[pairs.group]] %s: %s finds %s without the other net of the pair" % (
                    where, d.get("name", "?"), pat, ", ".join(lone)))
            found |= p
    return sorted(found)


PAIR_RULES = (("P_IN", "N_IN"), ("DP", "DM"), ("P", "N"))      # issue 222: the name complements, the P side first


def pair_name(p, mark):
    """Issue 222: a detected pair's name: the P net less its marker (DDR_CK_P -> DDR_CK, HDMI_TX_CLKP -> HDMI_TX_CLK,
    USB2_HOST2_DP -> USB2_HOST2_D, PCIE30_REFCLKP_IN -> PCIE30_REFCLK_IN)."""
    if mark == "P_IN":
        return p[:-4] + "_IN"
    if mark == "DP":
        return p[:-1]
    return p[:-2] if p.endswith("_P") else p[:-1]


def detect_pairs(nets, where="board.toml [pairs] detect"):
    """Issue 222: the pairs among `nets` by name: [(P net, N net, name)], sorted by name. A net with two complements
    among them is refused (which one is its partner the names do not tell)."""
    nets = set(n for n in nets if n)
    found = {}
    for net in sorted(nets):
        for mp, mn in PAIR_RULES:
            if net.endswith(mp) and net[:-len(mp)] + mn in nets:
                found.setdefault(net, []).append((net[:-len(mp)] + mn, mp))
    used = collections.Counter(n for p, cands in found.items() for n, _ in cands[:1])
    out = []
    for p, cands in sorted(found.items()):
        partners = sorted({n for n, _ in cands})
        if len(partners) > 1:
            raise FanError("%s: %s has two complements by name, %s: write the pair with [[pairs.pair]] and leave the "
                           "other out with [[pairs.not]]" % (where, p, " and ".join(partners)))
        n, mark = cands[0]
        if n in found:                                        # (a net is a P and an N: "XP" / "XN" with "XNP"? refuse)
            raise FanError("%s: %s is the complement of %s and has complements of its own" % (where, n, p))
        if used[n] > 1:
            raise FanError("%s: %s is the complement of %s" % (where, n, " and ".join(sorted(q for q, c in found.items() if c[0][0] == n))))
        out.append((p, n, pair_name(p, mark)))
    return sorted(out, key=lambda t: t[2])


def _layer_default(cfg):
    """Issue 222: a pair class's default layers: the signal layers with a ground layer beside them and no power layer
    beside them (board.toml [layers] roles)."""
    L = list(cfg.layers)
    out = []
    for k, l in enumerate(L):
        if l.role != "signal":
            continue
        near = [L[j].role for j in (k - 1, k + 1) if 0 <= j < len(L)]
        if "ground" in near and "power" not in near:
            out.append(l.L)
    return out


def _pair_cfg(cfg, P):
    """Issue 222: board.toml [pairs] detect / [[pairs.pair]] / [[pairs.not]] / [[pairs.class]] read and checked.
    -> {"on": any of them written, "detect", "pairs": [(p, n, name)], "not": [patterns], "classes": [class]}."""
    t = cfg.get("pairs", {}) or {}
    where = "%s [pairs]" % cfg.toml
    if not isinstance(t, dict) or set(t) - set(PAIR_KEYS):
        raise FanError("%s: unknown key(s) %s (%s)" % (where, sorted(set(t) - set(PAIR_KEYS)) if isinstance(t, dict) else t, ", ".join(PAIR_KEYS)))
    det = t.get("detect", False)
    if not isinstance(det, bool):
        raise FanError("%s: detect = %r (true or false)" % (where, det))
    out = {"detect": det, "pairs": [], "not": [], "classes": []}
    for k, e in enumerate(t.get("pair", [])):
        if not isinstance(e, dict) or set(e) - {"p", "n", "name"} or not isinstance(e.get("p"), str) or not isinstance(e.get("n"), str):
            raise FanError("%s: [[pairs.pair]] %d: p = \"<net>\", n = \"<net>\" (, name)" % (cfg.toml, k + 1))
        out["pairs"].append((e["p"], e["n"], str(e.get("name", e["p"]))))
    for k, e in enumerate(t.get("not", [])):
        if not isinstance(e, dict) or set(e) != {"nets"} or not isinstance(e["nets"], list) or not all(isinstance(x, str) for x in e["nets"]):
            raise FanError("%s: [[pairs.not]] %d: nets = [patterns]" % (cfg.toml, k + 1))
        out["not"] += e["nets"]
    dl = _layer_default(cfg)
    netclasses, dps = cfg.get("netclasses", {}) or {}, cfg.get("project.diff_pairs", {}) or {}
    for k, e in enumerate(t.get("class", [])):
        cw = "%s [[pairs.class]] %d" % (cfg.toml, k + 1)
        if not isinstance(e, dict) or set(e) - set(PAIR_CLASS):
            raise FanError("%s: unknown key(s) %s (%s)" % (cw, sorted(set(e) - set(PAIR_CLASS)) if isinstance(e, dict) else e, ", ".join(PAIR_CLASS)))
        c = dict(PAIR_CLASS, **e)
        cw = "%s [[pairs.class]] %s" % (cfg.toml, c["name"] or k + 1)
        if not isinstance(c["name"], str) or not c["name"]:
            raise FanError("%s: name is missing" % cw)
        if not isinstance(c["match"], list) or not c["match"] or not all(isinstance(x, str) for x in c["match"]):
            raise FanError("%s: match = [patterns] (on the pair's name or either net)" % cw)
        if c["netclass"] is not None:
            if c["width"] is not None or c["gap"] is not None:
                raise FanError("%s: netclass or width / gap, not both" % cw)
            nc = netclasses.get(c["netclass"])
            if not isinstance(nc, dict):
                raise FanError("%s: netclass %s is not in board.toml [netclasses]" % (cw, c["netclass"]))
            dp = nc.get("diff_pair")
            if not dp or not isinstance(dps.get(dp), dict) or "width" not in dps[dp] or "gap" not in dps[dp]:
                raise FanError("%s: net class %s has no differential width / gap of its own (board.toml [netclasses] %s "
                               "diff_pair -> [project.diff_pairs]): a board fact for the user, not a number to invent"
                               % (cw, c["netclass"], c["netclass"]))
            c["width"], c["gap"] = float(dps[dp]["width"]), float(dps[dp]["gap"])
        c["own"] = c["width"] is not None or c["gap"] is not None
        if c["own"] and (c["width"] is None or c["gap"] is None):
            raise FanError("%s: width and gap both, or netclass, or neither (the BGA's pair_width / pair_gap)" % cw)
        for key in ("width", "gap", "uncoupled_l1", "uncoupled_via"):
            v = c[key]
            if key in ("width", "gap") and not c["own"]:
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                raise FanError("%s: %s = %r (mm > 0%s)" % (cw, key, v, "; or netclass = \"<net class>\"" if key in ("width", "gap") else ""))
            c[key] = float(v)
        if not isinstance(c["late"], bool):
            raise FanError("%s: late = %r (true or false)" % (cw, c["late"]))
        if c["layers"] is None:
            c["layers"] = list(dl)
        elif not isinstance(c["layers"], list) or [L for L in c["layers"] if L not in P.signal_layers] or not c["layers"]:
            raise FanError("%s: layers = %r (signal layers of board.toml: %s)" % (cw, c["layers"], " ".join(P.signal_layers)))
        c["layers"] = [L for L in P.signal_layers if L in c["layers"]]
        if not c["layers"]:
            raise FanError("%s: no layer (board.toml [layers] roles give no signal layer with ground and no power beside "
                           "it): name the layers" % cw)
        out["classes"].append(c)
    out["on"] = bool(det or out["pairs"] or out["classes"])
    return out


def _bga_pairs(P, B):
    """Issue 222: the pairs of one BGA with board.toml's [pairs] keys: [(P ball, N ball, name)] of the [[pairs.group]]
    bases, the detected ones and the [[pairs.pair]] ones whose two nets each lie on one high- or low-priority signal ball of it,
    less [[pairs.not]]; each with its class (B.pair_cls). Refused: a pair of a high- and a low-priority ball, a ball in two pairs,
    a pair of no class, a class whose layers the pair's balls do not have."""
    C = P.pair_cfg
    by_net = {}
    for b in B.balls.values():
        if b.kind in ("signal", "low") and b.net:
            by_net.setdefault(b.net, []).append(b.name)
    nets = {n for n, bs in by_net.items() if len(bs) == 1}
    cands = [(base + "_P", base + "_N", base) for base in P.pair_bases]
    if C["detect"]:
        cands += detect_pairs(nets, "%s [pairs] detect (%s)" % (P.cfg_toml, B.ref))
    cands += list(C["pairs"])
    seen, out, bad, at = {}, [], [], {}
    for p, n, name in cands:
        if p not in nets or n not in nets or (p, n) in seen:
            continue
        if any(_match(C["not"], x) for x in (p, n, name)):
            continue
        seen[p, n] = name
        bp, bn = by_net[p][0], by_net[n][0]
        for x in (bp, bn):
            if x in at:
                raise FanError("%s %s: ball %s (%s) is in two pairs, %s and %s" % (P.cfg_toml, B.ref, x, B.balls[x].net, at[x], name))
            at[x] = name
        if B.balls[bp].kind != B.balls[bn].kind:
            raise FanError("%s %s: pair %s: %s is a %s ball, %s a %s one (fan.toml [bga.<ref>.low]): a pair is both or neither"
                           % (P.cfg_toml, B.ref, name, p, B.balls[bp].kind, n, B.balls[bn].kind))
        cls = next((c for c in C["classes"] if any(_match(c["match"], x) for x in (name, p, n))), None)
        if cls is None:
            bad.append("%s (%s / %s)" % (name, p, n))
            continue
        out.append((bp, bn, name, cls))
    if bad:
        raise FanError("%s [[pairs.class]]: %d pair(s) of %s in no class (a pair is never a single line): %s" % (
            P.cfg_toml, len(bad), B.ref, ", ".join(bad)))
    return sorted(out, key=lambda t: t[2])


def pair_k(B, cls):
    """Issue 222: the narrow tracks (B.track, clearance) a unit of class `cls` takes in a strip. 2 when the pair
    (2 width + gap) fits in a strip beside one via (one pitch less the via's keep, its pad + clearance or its hole + hole
    to copper, the larger, less half a clearance on the open side: 0.33 mm on the RK3568 U1): with a via at both sides a
    strip holds one narrow track, so a unit never passes between two vias on adjacent sites, and beside one via only
    where it fits (round 3, the official boards' practice). Wider: the fewest k whose room (k track + (k - 1)
    clearance) holds it (then only a strip without vias). A class without numbers of its own (the BGA's pair_width /
    pair_gap) keeps 2, as before issue 222."""
    if not cls.get("own", True):
        return 2
    R, s = B.rules, B.rules["clearance"]
    room = 2 * cls["width"] + cls["gap"]
    keep = max(R["via"] / 2 + s, R["hole"] / 2 + R["hole_clearance"])
    if room <= min(B.px, B.py) - keep - s / 2.0 + 1e-9:
        return 2
    return max(3, int(math.ceil((room + s) / (B.track + s) - 1e-6)))


def pair_squeeze(B, cls):
    """Issue 222: a single track of the class's width does not fit between two vias one pitch apart (each keeps its
    pad + clearance or its hole + hole to copper, the larger): RK3568, 0.104 needs 0.654 mm between two 0.30 / 0.15
    vias with hole to copper 0.2. Round 2 kept such tracks out of those strips (placeholders 242 / 253); round 3 lets
    them through and the geometry step draws that stretch alone at the narrowest width (the official boards' 0.0889
    between transition vias), reporting its length: no longer used by the model."""
    R = B.rules
    keep = max(R["via"] / 2 + R["clearance"], R["hole"] / 2 + R["hole_clearance"])
    return 2 * keep + cls["width"] > min(B.px, B.py) + 1e-9


def rule_area(areas, pts, names=None):
    """The rule area of a BGA: the named area (one of `names` when given) whose rectangle holds every ball centre,
    the smallest when several. areas: {name: (x0, y0, x1, y1)}. -> (name, rect) or None."""
    hit = []
    for name, (x0, y0, x1, y1) in areas.items():
        if names is not None and name not in names:
            continue
        if all(x0 - 1e-4 <= x <= x1 + 1e-4 and y0 - 1e-4 <= y <= y1 + 1e-4 for x, y in pts):
            hit.append(((x1 - x0) * (y1 - y0), name))
    if not hit:
        return None
    name = min(hit)[1]
    return name, tuple(areas[name])


def _need(d, key, where):
    if key not in d:
        raise FanError("%s: %s is missing" % (where, key))
    return d[key]


# ---------------------------------------------------------------------------------------------------- loading
def load(board_dir, fan_path=None, geo=None, use_plan=True):
    """The problem of a board folder. geo: the geometry as a dict with the keys described above (the board check
    reads them from the board itself) instead of the file fan.toml `geo` names. use_plan (issue 204): False for the
    planner itself (planning.fanout.plan), which writes the fan_plan.toml that [solve] plan = "file" reads."""
    try:
        cfg = config.load(board_dir)
    except config.ConfigError as e:
        raise FanError(str(e))
    try:
        fan_path = fan_path or cfg.data_path("fan.toml") or os.path.join(cfg.dir, "fan.toml")
        blk = cfg.core
        P = Problem()
        # a core block's fan-out (issue 71): its products go next to its fan.toml and record each BGA's centre in the
        # block's coordinates (the same bytes on every board the block stands on); a BGA of the block is recorded so
        # from a fan.toml outside core/ too (a trial file, issue 156)
        P.home = blk.dir if blk and blk.holds(fan_path) else cfg.dir
        P.frame = cfg.frame(fan_path)
        P.part_frame = lambda ref, _p=fan_path: cfg.part_frame(ref, _p)
    except config.ConfigError as e:
        raise FanError(str(e))
    try:
        with open(fan_path, "rb") as f:
            fan = tomllib.load(f)
    except FileNotFoundError:
        raise FanError("no %s" % fan_path)
    except tomllib.TOMLDecodeError as e:
        raise FanError("%s: %s" % (fan_path, e))
    P.dir, P.fan_path, P.fan = cfg.dir, fan_path, fan
    P.ground = cfg.get("power.ground")
    if not P.ground:
        raise FanError("%s: power.ground is missing" % cfg.toml)
    P.power = list(cfg.get("power.nets", []))
    P.signal_layers = cfg.signal_layers()
    P.all_layers = [l.L for l in cfg.layers]
    P.power_layers = [l.L for l in cfg.layers if l.role == "power"]     # issue 178: a [[track]] wide = "unit" entry's own
    P.solve = dict(SOLVE, **fan.get("solve", {}))
    P.share = dict(SHARE, **fan.get("share", {}))
    P.cost = dict(COST, **fan.get("cost", {}))
    gone_ = gone(fan)                                        # issue 259: the one table of deleted keys and values
    if gone_:
        raise FanError("%s: key(s) or value(s) of an old way, gone (issue 259; take them out): %s" % (fan_path, "; ".join(gone_)))
    for name, d, known in (("solve", P.solve, SOLVE), ("share", P.share, SHARE), ("cost", P.cost, dict(COST, cap_own=CAP_OWN))):
        bad = sorted(set(d) - set(known))
        if bad:
            raise FanError("%s: [%s] unknown key(s) %s" % (fan_path, name, bad))
    if "cap_own" in P.cost:                                  # issue 295
        co_ = P.cost["cap_own"]
        if isinstance(co_, bool) or not isinstance(co_, (int, float)):
            raise FanError("%s: [cost] cap_own = %r (a number; below 0 an own via is preferred to a ball's)" % (fan_path, co_))
        P.cost["cap_own"] = float(co_)
    # issue 167: [cost] plane_via (a number >= 0: the plane nets' ties may also run diagonally, each via of a
    # [[plane]] net costs it) and [cost] layer ({layer: cost >= 0}, the low-priority second solve)
    if P.cost["plane_via"] is not None:
        if isinstance(P.cost["plane_via"], bool) or not isinstance(P.cost["plane_via"], (int, float)) or P.cost["plane_via"] < 0:
            raise FanError("%s: [cost] plane_via = %r (a number >= 0)" % (fan_path, P.cost["plane_via"]))
        P.cost["plane_via"] = float(P.cost["plane_via"])
    if P.cost["layer"] is not None:
        lay = P.cost["layer"]
        if not isinstance(lay, dict) or any(L not in P.signal_layers for L in lay) or \
                any(isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in lay.values()):
            raise FanError("%s: [cost] layer = %r ({signal layer = cost >= 0}, signal layers %s)" % (fan_path, lay, " ".join(P.signal_layers)))
        P.cost["layer"] = {L: float(v) for L, v in lay.items()}
    # issue 169: [cost] tie_gain (a number >= 0), ring ([weight >= 0 per ring, the first ring first])
    for k in ("tie_gain",):
        if isinstance(P.cost[k], bool) or not isinstance(P.cost[k], (int, float)) or P.cost[k] < 0:
            raise FanError("%s: [cost] %s = %r (a number >= 0)" % (fan_path, k, P.cost[k]))
        P.cost[k] = float(P.cost[k])
    if P.cost["ring"] is not None:
        rg = P.cost["ring"]
        if not isinstance(rg, list) or not rg or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in rg):
            raise FanError("%s: [cost] ring = %r (a list of weights >= 0, ring 1 first)" % (fan_path, rg))
        P.cost["ring"] = [float(v) for v in rg]
    if P.solve["prove"] not in ("count", "all"):
        raise FanError("%s: solve.prove is %r (count or all)" % (fan_path, P.solve["prove"]))
    if P.share["mode"] not in ("never", "auto", "always"):
        raise FanError("%s: share.mode is %r (never, auto or always)" % (fan_path, P.share["mode"]))
    if int(P.share["balls"]) < 2:
        raise FanError("%s: share.balls is %r (2 or more; share.mode = \"never\" switches sharing off)" % (fan_path, P.share["balls"]))
    P.solve["threads"] = max(1, min(4, int(P.solve["threads"])))
    ct = P.solve["cap_time"]                                 # issue 186
    if ct is not None and (isinstance(ct, bool) or not isinstance(ct, (int, float)) or ct <= 0):
        raise FanError("%s: [solve] cap_time = %r (seconds > 0)" % (fan_path, ct))
    if P.solve["lanes"] not in ("must", "all", "choose"):   # issue 211; issue 247: "choose"
        raise FanError("%s: [solve] lanes = %r (\"must\", \"all\" or \"choose\")" % (fan_path, P.solve["lanes"]))
    if P.solve["lanes"] == "choose" and P.solve["small_first"] != "lanes":
        raise FanError("%s: [solve] lanes = \"choose\" belongs to small_first = \"lanes\"" % fan_path)
    lc_ = P.solve["lane_choices"]                            # issue 247
    if isinstance(lc_, bool) or not isinstance(lc_, int) or lc_ < 1:
        raise FanError("%s: [solve] lane_choices = %r (a whole number >= 1)" % (fan_path, lc_))
    lg_ = P.solve["least_gap"]                               # issue 241
    if lg_ is not None and (isinstance(lg_, bool) or not isinstance(lg_, (int, float)) or not 0 < lg_ < 1):
        raise FanError("%s: [solve] least_gap = %r (a number between 0 and 1)" % (fan_path, lg_))
    ln_ = P.solve["least_nodes"]                             # issue 241
    if ln_ is not None and (isinstance(ln_, bool) or not isinstance(ln_, int) or ln_ < 1):
        raise FanError("%s: [solve] least_nodes = %r (a whole number >= 1)" % (fan_path, ln_))
    nr_ = P.solve["neck_rounds"]                             # issue 204 part two
    if isinstance(nr_, bool) or not isinstance(nr_, int) or nr_ < 0:
        raise FanError("%s: [solve] neck_rounds = %r (an integer >= 0: the neck guard's solves after the first)" % (fan_path, nr_))
    if P.solve["plan"] not in (None, "file"):                # issue 204 part two
        raise FanError("%s: [solve] plan = %r (\"file\": fan_plan.toml beside this file, planning.fanout.plan)" % (fan_path, P.solve["plan"]))
    if P.solve["unknown"] not in ("stop", "go"):            # issue 228 (round 4 follow-up)
        raise FanError("%s: [solve] unknown = %r (\"stop\" or \"go\")" % (fan_path, P.solve["unknown"]))
    if not isinstance(P.solve["join_tie"], bool):            # issue 252
        raise FanError("%s: [solve] join_tie = %r (true: two joined balls may each keep a via, tied on the pad layer; "
                       "absent / false: as before)" % (fan_path, P.solve["join_tie"]))
    if P.solve["join_tie"] and P.solve["small_first"] != "lanes":
        raise FanError("%s: [solve] join_tie belongs to small_first = \"lanes\" (the lanes' joins)" % fan_path)
    for k_, lo_ in (("path_rounds", 0),):
        if not isinstance(P.solve[k_], int) or isinstance(P.solve[k_], bool) or P.solve[k_] < lo_:
            raise FanError("%s: [solve] %s = %r (a whole number >= %d)" % (fan_path, k_, P.solve[k_], lo_))
    if P.solve["small_window"] not in (False, "C"):          # issue 235 ("C" step 7, issue 258's lines with it)
        raise FanError("%s: [solve] small_window = %r (\"C\", or false / absent: no windows)" % (fan_path, P.solve["small_window"]))
    wb_ = P.solve["small_window_budget"]                     # issue 272
    if wb_ is not None and (isinstance(wb_, bool) or not isinstance(wb_, (int, float)) or wb_ <= 0):
        raise FanError("%s: [solve] small_window_budget = %r (nominal seconds > 0 for all the windows; absent: %g)"
                       % (fan_path, wb_, 900.0))
    if P.solve["engine"] not in ("scipy", "highspy"):          # issue 252 (more vias)
        raise FanError("%s: [solve] engine = %r (\"scipy\": scipy's HiGHS, or \"highspy\": the highspy package for the "
                       "placing model's count)" % (fan_path, P.solve["engine"]))
    if P.solve["plane_move"] not in (None, "all"):            # issue 252 (back-off)
        raise FanError("%s: [solve] plane_move = %r (\"all\": every plane via may move in the low-priority counts and "
                       "level; absent: as before)" % (fan_path, P.solve["plane_move"]))
    if P.solve["lanes_back"] not in (None, "count"):          # issue 252 (level 3)
        raise FanError("%s: [solve] lanes_back = %r (\"count\": level 3 from the count's assignment, the lanes put back "
                       "by yes / no questions; absent: as before)" % (fan_path, P.solve["lanes_back"]))
    en_ = P.solve["engine_nodes"]
    if en_ is not None and (isinstance(en_, bool) or not isinstance(en_, int) or en_ < 1 or P.solve["engine"] != "highspy"):
        raise FanError("%s: [solve] engine_nodes = %r (an integer >= 1, with engine = \"highspy\")" % (fan_path, en_))
    if P.solve["limit"] not in ("seconds", "nodes"):          # issue 245
        raise FanError("%s: [solve] limit = %r (\"seconds\" or \"nodes\")" % (fan_path, P.solve["limit"]))
    nr2 = P.solve["node_rate"]
    if nr2 is not None and (not isinstance(nr2, dict) or P.solve["limit"] != "nodes" or any(
            k not in NODE_RATE or isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for k, v in nr2.items())):
        raise FanError("%s: [solve] node_rate = %r ({class = nodes per second of its limit >= 0}, with limit = \"nodes\"; "
                       "classes %s)" % (fan_path, nr2, " ".join(sorted(NODE_RATE))))
    rt = P.solve["route_time"]                               # issue 196 follow-up
    if rt is not None and (isinstance(rt, bool) or not isinstance(rt, (int, float)) or rt <= 0):
        raise FanError("%s: [solve] route_time = %r (seconds > 0)" % (fan_path, rt))
    if P.solve["small_first"] not in (True, False, "after_count", "guided", "must", "lanes"):      # issue 188, 211
        raise FanError("%s: [solve] small_first = %r (true, false, \"after_count\", \"guided\" or \"lanes\")" % (fan_path, P.solve["small_first"]))
    ls_ = P.cost["lane_site"]                                # issue 202
    if isinstance(ls_, bool) or not isinstance(ls_, (int, float)) or ls_ < 0:
        raise FanError("%s: [cost] lane_site = %r (a number >= 0)" % (fan_path, ls_))
    P.cost["lane_site"] = float(ls_)
    ro_ = P.cost["ring_out"]                                 # issue 211 round 4
    if isinstance(ro_, bool) or not isinstance(ro_, (int, float)) or ro_ < 0:
        raise FanError("%s: [cost] ring_out = %r (a number >= 0)" % (fan_path, ro_))
    P.cost["ring_out"] = float(ro_)
    co_ = P.cost["corridor"]                                 # issue 226
    if isinstance(co_, bool) or not isinstance(co_, (int, float)) or co_ < 0:
        raise FanError("%s: [cost] corridor = %r (a number >= 0)" % (fan_path, co_))
    P.cost["corridor"] = float(co_)
    bad = sorted(set(fan.get("pairs", {})) - set(PAIRS)) if isinstance(fan.get("pairs", {}), dict) else ["?"]
    if bad:
        raise FanError("%s: [pairs] %s: the pairs are declared in board.toml [[pairs.group]] (bases), not in fan.toml; "
                       "[pairs] takes join and uncoupled (issue 160)" % (fan_path, ", ".join(bad)))
    P.pairs = {k: float(v) for k, v in dict(PAIRS, **fan.get("pairs", {})).items()}
    if any(v <= 0 for v in P.pairs.values()):
        raise FanError("%s: [pairs] %s: every value > 0" % (fan_path, P.pairs))
    geo_ = fan.get("geometry", {})
    if not isinstance(geo_, dict) or set(geo_) - set(GEOMETRY):
        raise FanError("%s: [geometry] takes %s (issue 161)" % (fan_path, ", ".join(GEOMETRY)))
    P.geometry = dict(GEOMETRY, **geo_)
    if P.geometry["space"] is not None:
        P.geometry["space"] = float(P.geometry["space"])
        if P.geometry["space"] <= 0:
            raise FanError("%s: [geometry] space = %g (> 0)" % (fan_path, P.geometry["space"]))
    P.geometry["lane_shift"] = float(P.geometry["lane_shift"])
    if not 0 <= P.geometry["lane_shift"] <= 0.05:
        raise FanError("%s: [geometry] lane_shift = %g (0 .. 0.05 mm, issue 177)" % (fan_path, P.geometry["lane_shift"]))
    P.reference = _reference(fan_path, fan.get("reference", {}))
    P.pair_decls = list(cfg.get("pairs.group", []))
    for d in P.pair_decls:
        if not isinstance(d.get("bases"), list) or not all(isinstance(b, str) for b in d["bases"]):
            raise FanError("%s: [[pairs.group]] %s: bases must list the pairs' base names (patterns)" % (cfg.toml, d.get("name", "?")))
    if geo is None:
        geo_path = cfg.path(fan.get("geo", os.path.join("out", "plan", "geo.json")))
        try:
            geo = json.load(open(geo_path, encoding="utf-8"))
        except FileNotFoundError:
            raise FanError("no geometry %s (planning.bga_dump writes it; fan.toml `geo` names another file)" % geo_path)
    else:
        geo_path = geo.get("board", "<board>")
    P.geo_path = geo_path
    P.areas = {n: tuple(float(v) for v in a["rect"]) for n, a in (geo.get("areas") or {}).items() if a.get("rect")}
    P.geo_rules = dict(geo.get("rules", {}))
    P.pair_bases = pair_bases(P.pair_decls, {p.get("net") for p in geo.get("pads", []) if p.get("net")}, cfg.toml)
    P.cfg_toml = cfg.toml
    P.pro = cfg.pro                                          # issue 234: [bga.<ref>.low] netclasses (its netclass_patterns)
    P.pcb, P.dru = cfg.pcb, cfg.dru                          # issue 279: [[bga.<ref>.width]] (the rule file's widths)
    P.pair_cfg = _pair_cfg(cfg, P)                           # issue 222: detection, explicit pairs, classes
    if not fan.get("bga"):
        raise FanError("%s: no [bga.<ref>] table" % fan_path)
    P.caps = _caps_table(fan_path, fan.get("caps", {}))      # issue 76
    P.bgas = {}
    plan_doc = _plan_file(P) if P.solve["plan"] == "file" and use_plan else None      # issue 204 part two
    for ref, spec in fan["bga"].items():
        if plan_doc is not None:
            spec = _with_plan(P, ref, spec, plan_doc)
        P.bgas[ref] = _bga(P, ref, spec, geo, fan)
    _cap_parts(P, geo)                                       # issue 76: the parts of the [[bga.<ref>.cap]] entries
    for g in fan.get("group", []):
        if _need(g, "bga", "%s: a [[group]]" % fan_path) not in P.bgas:
            raise FanError("%s: group %s names BGA %s, which has no [bga.%s] table" % (fan_path, g.get("name"), g["bga"], g["bga"]))
    for p in fan.get("pin", []):
        if _need(p, "bga", "%s: a [[pin]]" % fan_path) not in P.bgas:
            raise FanError("%s: a [[pin]] names BGA %s, which has no [bga.%s] table" % (fan_path, p["bga"], p["bga"]))
    for ref in P.reference:
        if ref not in P.bgas:
            raise FanError("%s: [reference.%s] names a BGA without a [bga.%s] table" % (fan_path, ref, ref))
    return P


def _plan_file(P):
    """Issue 204 part two: fan_plan.toml beside the fan.toml (planning.fanout.plan writes it)."""
    path = os.path.join(os.path.dirname(os.path.abspath(P.fan_path)), "fan_plan.toml")
    try:
        with open(path, "rb") as f:
            doc = tomllib.load(f)
    except FileNotFoundError:
        raise FanError("%s: [solve] plan = \"file\" but there is no %s (python -m Tools.KiCadDesignTools.planning.fanout.plan "
                       "writes it)" % (P.fan_path, path))
    except tomllib.TOMLDecodeError as e:
        raise FanError("%s: %s" % (path, e))
    P.plan_path = path
    return doc


def _with_plan(P, ref, spec, doc):
    """Issue 204 part two: the BGA's [[block]] / [[reserve]] from fan_plan.toml; written by hand as well: refused."""
    pb = (doc.get("bga") or {}).get(ref) or {}
    if set(pb) - {"block", "reserve"}:
        raise FanError("%s: [bga.%s] holds %s (block and reserve only)" % (P.plan_path, ref, sorted(set(pb) - {"block", "reserve"})))
    both = sorted(k for k in ("block", "reserve") if k in spec and pb.get(k))
    if both:
        raise FanError("%s [bga.%s]: [[%s]] written by hand and in %s ([solve] plan = \"file\"): one or the other" % (
            os.path.basename(P.fan_path), ref, "]] / [[".join(both), os.path.basename(P.plan_path)))
    return dict(spec, **{k: pb[k] for k in ("block", "reserve") if pb.get(k)})


def _reference(fan_path, ref):
    """fan.toml [reference.<ref>] (issue 161): a reference board's numbers of the same part, each a number or a list
    (one per reference board). -> {ref: {key: [numbers] ...}}."""
    if not isinstance(ref, dict):
        raise FanError("%s: [reference] takes one table per BGA, [reference.<ref>]" % fan_path)
    nums = lambda v: [float(x) for x in (v if isinstance(v, list) else [v])]
    out = {}
    for name, t in ref.items():
        where = "%s [reference.%s]" % (fan_path, name)
        if not isinstance(t, dict) or set(t) - set(REFERENCE):
            raise FanError("%s: takes %s" % (where, ", ".join(REFERENCE)))
        try:
            d = {"boards": [str(b) for b in t.get("boards", [])], "tol": float(t.get("tol", 0.2))}
            for k in ("edge_vias", "ring1_blocked", "track_gap"):
                if k in t:
                    d[k] = nums(t[k])
            d["rings"] = {str(k): nums(v) for k, v in t.get("rings", {}).items()}
            d["planes"] = {}
            for net, p in t.get("planes", {}).items():
                if not isinstance(p, dict) or set(p) - set(REF_PLANE):
                    raise FanError("%s: planes.%s takes %s" % (where, net, ", ".join(REF_PLANE)))
                d["planes"][net] = {k: nums(v) for k, v in p.items()}
            if "caps" in t:                                  # issue 76: placed, in_pad, touch, stub
                if not isinstance(t["caps"], dict) or set(t["caps"]) - set(REF_CAPS):
                    raise FanError("%s: caps takes %s" % (where, ", ".join(REF_CAPS)))
                d["caps"] = {k: nums(v) for k, v in t["caps"].items()}
            if "small" in t:                                 # issue 178: in_field, exit
                if not isinstance(t["small"], dict) or set(t["small"]) - set(REF_SMALL):
                    raise FanError("%s: small takes %s" % (where, ", ".join(REF_SMALL)))
                d["small"] = {k: nums(v) for k, v in t["small"].items()}
        except (TypeError, ValueError) as e:
            raise FanError("%s: %s" % (where, e))
        out[name] = d
    return out


def _bga(P, ref, spec, geo, fan):
    where = "%s [bga.%s]" % (os.path.basename(P.fan_path), ref)
    known = {"layers", "sides", "via", "via_at", "width", "clearance", "via_size", "wide", "bone", "tie", "stub", "channel", "block", "track",
             "plane", "reserve", "via_only", "unconnected", "outward", "pair_gap", "pair_width", "track_min", "cap", "unused", "empty_sites",
             "supply", "corridor_sites", "corridor_len", "low"}
    if set(spec) - known:
        raise FanError("%s: unknown key(s) %s" % (where, sorted(set(spec) - known)))
    pads = [p for p in geo.get("pads", []) if p.get("ref") == ref]
    if not pads:
        raise FanError("%s: the geometry has no pad of %s" % (where, ref))
    via_at = spec.get("via_at", "corner")                     # issue 259: reserved (via-in-pad not supported yet)
    if via_at == "pad":
        raise FanError("%s: via_at = \"pad\" (the via in the ball's pad, no dog-bone; plated over, POFV) is not supported "
                       "yet (issue 259); not [caps] in_pad, the back-side parts' vias" % where)
    if via_at != "corner":
        raise FanError("%s: via_at = %r (\"corner\": a via site at a corner of the ball; \"pad\" is reserved)" % (where, via_at))
    if spec.get("via", "through") != "through":
        raise FanError("%s: via = %r: only through vias are implemented" % (where, spec["via"]))
    B = Bga()
    B.ref = ref
    B.via_at = via_at
    B.px, B.py, x0, y0, at = _lattice(ref, pads)
    B.ncol, B.nrow = max(c for c, _ in at) + 1, max(r for _, r in at) + 1
    B.centre = (round(x0 + (B.ncol - 1) / 2 * B.px, 4), round(y0 + (B.nrow - 1) / 2 * B.py, 4))      # in the geometry's frame
    # ... and as the products record it: in the block's coordinates for a part of the core block or a fan.toml of
    # core/ (issues 71, 156), else in the geometry's
    try:
        fr = P.part_frame(ref)
    except config.ConfigError as e:
        raise FanError(str(e))
    B.data_centre = (round(B.centre[0] - fr[0], 4), round(B.centre[1] - fr[1], 4))
    _labels(B, at)
    pl = {tuple(p.get("layers") or ["L1"]) for p in pads}
    if len(pl) != 1 or len(next(iter(pl))) != 1:
        raise FanError("%s: the balls are not on one copper layer (%s)" % (where, sorted(pl)))
    B.pad_layer = next(iter(pl))[0]
    B.layers = [L for L in P.signal_layers if L in spec.get("layers", P.signal_layers)]
    bad = [L for L in spec.get("layers", []) if L not in P.signal_layers]
    if bad:
        raise FanError("%s: layers %s are not signal layers of board.toml (%s)" % (where, bad, " ".join(P.signal_layers)))
    B.sides = [s for s in SIDES if s in spec.get("sides", SIDES)]
    if not B.sides or set(spec.get("sides", [])) - set(SIDES):
        raise FanError("%s: sides %s (some of N, E, S, W)" % (where, spec.get("sides")))
    # rule values: those of the BGA's rule area (issue 130), and the strip capacities they give
    rv = geo.get("rules", {})
    centres = [tuple(p["pos"]) for p in pads]
    per = rv.get("area_values") or {}
    hit = rule_area(P.areas, centres, set(per)) if per else None
    try:
        if hit is not None:
            av = per[hit[0]]
            w, w_max, s, (via, hole) = float(av["w"]), float(av["w_max"]), float(av["clr"]), (float(v) for v in av["via"])
        else:
            if per and len({json.dumps(v, sort_keys=True) for v in per.values()}) > 1:
                raise FanError("%s: no rule area of the geometry holds the balls of %s and the rule areas' in-area values "
                               "differ (%s): place the part in its rule area first" % (where, ref, ", ".join(sorted(per))))
            w, s = float(rv["w_area"]), float(rv["clr_area"])
            via, hole = (float(v) for v in rv["via_area"])
            w_max = w
        h2c = float(rv["hole_clr"])
    except KeyError as e:
        raise FanError("%s: the geometry's rule values have no %s" % (where, e))
    pad = min(2 * p["r"] if p.get("r") else min(p["box"][2] - p["box"][0], p["box"][3] - p["box"][1]) for p in pads)
    B.rules = {"track": w, "track_max": w_max, "clearance": s, "via": via, "hole": hole, "hole_clearance": h2c,
               "pad": round(pad, 4), "area": hit[0] if hit else None}
    # the geometry step's values (None: not given): within the rule area's range (issue 130)
    B.draw = {k: (float(spec[k]) if k in spec else None) for k in ("wide", "bone", "tie", "stub")}
    for k, v in B.draw.items():
        if v is None:
            continue
        if v <= 0:
            raise FanError("%s: %s = %g (> 0)" % (where, k, v))
        if k == "wide" and not (w - 1e-9 <= v <= w_max + 1e-9):
            raise FanError("%s: wide = %g: a signal track's width inside rule area %s is %g to %g (place.toml "
                           "[rule_areas] width)" % (where, v, hit[0] if hit else "(the one set)", w, w_max))
        if k in ("bone", "tie") and v < w - 1e-9:
            raise FanError("%s: %s = %g: below the narrowest track of rule area %s, %g (place.toml [rule_areas] "
                           "width)" % (where, k, v, hit[0] if hit else "(the one set)", w))
    # issue 171 (#72): the single tracks' width in the narrow places (and the track of the capacity count), not below
    # this; within the rule area's width range and not above `wide`. Absent: the area's narrowest (as before). A pair
    # unit's tracks keep pair_width; supply and ground dog-bones, ties and links keep the area's narrowest as theirs.
    B.track = w
    if "track_min" in spec:
        tm = float(spec["track_min"])
        if not (w - 1e-9 <= tm <= w_max + 1e-9):
            raise FanError("%s: track_min = %g: a signal track's width inside rule area %s is %g to %g (place.toml "
                           "[rule_areas] width)" % (where, tm, hit[0] if hit else "(the one set)", w, w_max))
        if B.draw["wide"] is not None and B.draw["wide"] < tm - 1e-9:
            raise FanError("%s: wide = %g is below track_min = %g" % (where, B.draw["wide"], tm))
        B.track = tm
        B.rules["track_min"] = tm
    # issue 161: the pair's pitch inside the rule area (its track + fan.toml pair_gap; else track + clearance) and the
    # geometry step's track-to-track preference ([geometry] space)
    if "pair_gap" in spec and float(spec["pair_gap"]) <= 0:
        raise FanError("%s: pair_gap = %g (> 0)" % (where, float(spec["pair_gap"])))
    B.draw["pair_gap"] = float(spec["pair_gap"]) if "pair_gap" in spec else None
    # issue 181: a pair keeps one width inside the rule area (pair_width, else the track; never `wide`), so its pitch
    # is that width + pair_gap; before, `wide` + pair_gap (kept as pair_pitch_wide for model.cell_jams, which draws
    # the assignment's layers as before so that the assignment does not change)
    B.pair_pitch = round(B.track + B.draw["pair_gap"], 4) if B.draw["pair_gap"] else round(B.track + s, 4)
    B.pair_pitch_wide = round((B.draw["wide"] or B.track) + B.draw["pair_gap"], 4) if B.draw["pair_gap"] else B.pair_pitch
    # issue 167: the width of a pair unit's two tracks where they run together (geometry step); the pitch is then this
    # width + pair_gap (else + the clearance). Not held to the rule area's width range: below its narrowest the rule
    # file must allow the pairs' width (the geometry report says so)
    B.draw["pair_width"] = float(spec["pair_width"]) if "pair_width" in spec else None
    if B.draw["pair_width"] is not None:
        if B.draw["pair_width"] <= 0:
            raise FanError("%s: pair_width = %g (> 0)" % (where, B.draw["pair_width"]))
        B.pair_pitch = B.pair_pitch_wide = round(B.draw["pair_width"] + (B.draw["pair_gap"] or s), 4)
    B.space = P.geometry["space"]
    B.lane_shift = P.geometry["lane_shift"]                  # issue 177
    if B.space is not None and B.space <= s + 1e-9:
        B.space = None                                       # the rule area's clearance is that already: nothing to prefer
    # issue 161: the BGA's rule area relative to its centre (the geometry step's choice: the smallest named area that
    # holds every ball), for the outward via sites
    ra = rule_area(P.areas, centres)
    B.area_name = ra[0] if ra else None                      # issue 279 (the [[width]] entries' rule check)
    B.area_rect = None if ra is None else (ra[1][0] - B.centre[0], ra[1][1] - B.centre[1], ra[1][2] - B.centre[0], ra[1][3] - B.centre[1])
    keep = max(via / 2 + s, hole / 2 + h2c)
    B.top_caps = {"x": strip_caps(B.px, B.track, s, pad / 2 + s), "y": strip_caps(B.py, B.track, s, pad / 2 + s)}
    B.in_caps = {"x": strip_caps(B.px, B.track, s, keep), "y": strip_caps(B.py, B.track, s, keep)}
    # balls and their kinds
    tracks = spec.get("track", [])
    _track_entries(P, B, tracks, where)                      # issue 178: wide = "unit", exit_width, join; power layers
    B.unconnected = spec.get("unconnected", "skip")
    if B.unconnected not in ("skip", "low"):
        raise FanError("%s: unconnected = %r (skip or low)" % (where, B.unconnected))
    via_only = spec.get("via_only", [])
    for v in via_only:
        if set(v) - {"nets"} or not isinstance(v.get("nets"), list):
            raise FanError("%s: a [[bga.%s.via_only]] takes nets = [patterns] alone (%s)" % (where, ref, sorted(v)))
    B.balls, B.at = {}, {}
    # KiCad names the net of a pin that connects to nothing "unconnected-(<ref>-<pin>-Pad<num>)": a ball without a net
    net_of = {p["num"]: None if (p.get("net") or "").startswith("unconnected-") else p.get("net") or None for p in pads}
    named = [n for t in tracks if isinstance(t, dict) for n in t.get("balls", [])]
    miss = sorted({n for n in named if n not in net_of or net_of[n] is None})
    if miss or len(named) != len(set(named)):                # issue 188: [[track]] balls
        raise FanError("%s: a [[bga.%s.track]] names %s" % (where, ref, "balls with no net or no ball: %s" % ", ".join(miss) if miss else
                                                             "a ball twice: %s" % ", ".join(sorted({n for n in named if named.count(n) > 1}))))
    # balls left out altogether (user 2026-12-08): no net, no via, no path; never a low-priority ball
    unused = spec.get("unused", [])
    if not isinstance(unused, list) or not all(isinstance(n, str) for n in unused):
        raise FanError("%s: unused = %r (a list of ball names)" % (where, unused))
    bad = sorted(n for n in unused if n not in net_of)
    if bad:
        raise FanError("%s: unused names %s, no ball of %s" % (where, ", ".join(bad), ref))
    wired = sorted("%s (%s)" % (n, net_of[n]) for n in unused if net_of[n] is not None)
    if wired:
        raise FanError("%s: unused names balls that carry a net: %s" % (where, ", ".join(wired)))
    B.unused = sorted(set(unused), key=lambda n: (len(n), n))
    for (c, r), name in sorted(at.items()):
        b = Ball(name, c, r, net_of[name])
        B.balls[name], B.at[c, r] = b, name
        if b.net is None:
            if B.unconnected == "low" and name not in unused:    # a net of its own: a low-priority ball that draws nothing
                b.kind, b.layers, b.plan_only = "low", list(B.sig_layers), True
            continue
        # issue 188: the first entry that names the ball in `balls`, else the first whose nets match its net
        k_tr = next((k for k, t in enumerate(tracks) if name in t.get("balls", [])), None)
        if k_tr is None:
            k_tr = next((k for k, t in enumerate(tracks) if _match(t.get("nets", []), b.net)), None)
        tr = tracks[k_tr] if k_tr is not None else None
        if tr is not None:
            b.kind, b.entry_k = "track", k_tr
            if "width" in tr:
                b.width = float(tr["width"])
                if b.width <= 0:
                    raise FanError("%s: track %s: width = %g (> 0)" % (where, tr.get("nets"), b.width))
            e = B.track_entries[k_tr]                        # issue 178: a power layer only for a wide = "unit" entry
            b.layers = [L for L in (B.layers if e["unit"] or e["small"] else B.sig_layers) if L in tr.get("layers", []) and L != B.pad_layer]
            if not b.layers:
                raise FanError("%s: track %s: no allowed layer other than the pad layer in %s" % (where, tr.get("nets"), tr.get("layers")))
            if e["unit"]:
                b.unit, b.exit_w, b.join, b.entry = e["k"], e["exit_width"], e["join"], k_tr
            if e["small"]:                                   # issue 188: the small supplies' level
                b.small, b.exit_w, b.join, b.entry = True, e["exit_width"], e["join"], k_tr
                b.thin, b.settle, b.exit_from, b.beside = list(e["thin"]), e["settle"], e["exit_from"], e["beside"]
                b.must = e["must"]
                b.lane_weight = e.get("lane_weight", 1.0)    # issue 247
                if e.get("prefer"):                          # issue 235 step 8: the assignment on the preferred layer(s)
                    b.win_layers = list(b.layers)            # only, the small supplies' windows on all its layers
                    b.layers = [L for L in b.layers if L in e["prefer"]]
                    b.prefer = [L for L in e["prefer"] if L in b.win_layers]
                    if not b.layers:
                        raise FanError("%s: track %s: prefer %s names no layer it may leave on" % (where, tr.get("nets"), e["prefer"]))
        elif b.net == P.ground or _match(P.power, b.net):
            b.kind = "plane"
        elif any(_match(v["nets"], b.net) for v in via_only):
            b.kind = "via"                                  # a via of its own, no track end (issue 153)
        else:
            b.kind, b.layers = "signal", list(B.sig_layers)
    for v in via_only:
        hit = [b for b in B.balls.values() if b.net and _match(v["nets"], b.net)]
        other = sorted("%s (%s)" % (b.name, b.kind) for b in hit if b.kind != "via")
        if other:
            raise FanError("%s: via_only %s names balls that are not signal balls: %s" % (where, v["nets"], ", ".join(other)))
    # plane nets' vias per net (issue 153): the first entry that names a plane ball's net holds for it
    B.planes = []
    for k, pl in enumerate(spec.get("plane", [])):
        bad = set(pl) - {"nets", "own_via", "ratio", "per_via", "reach", "mesh", "link", "thin", "fill"}
        if bad or not isinstance(pl.get("nets"), list):
            raise FanError("%s: a [[bga.%s.plane]] takes nets = [patterns], own_via, ratio, per_via, reach, mesh, link, thin, fill (%s)" % (
                where, ref, sorted(set(pl))))
        d = dict(PLANE, **{x: pl[x] for x in ("per_via", "reach") if x in pl})
        d["per_via"], d["reach"] = int(d["per_via"]), int(d["reach"])
        if d["per_via"] < 1 or d["reach"] < 0:
            raise FanError("%s: plane %s: per_via %d (>= 1), reach %d (>= 0)" % (where, pl["nets"], d["per_via"], d["reach"]))
        d["own_via"], d["ratio"] = pl.get("own_via"), pl.get("ratio")     # issue 267: per net in B.floors (_floors)
        if d["reach"] > REACH_MAX:
            raise FanError("%s: plane %s: reach = %d is not supported (at most %d)" % (where, pl["nets"], d["reach"], REACH_MAX))
        mesh = pl.get("mesh", False)
        if not isinstance(mesh, bool) and mesh != "lattice":   # issue 179: "lattice", the official boards' 45 degree lattice
            raise FanError("%s: plane %s: mesh = %r (true, false or \"lattice\")" % (where, pl["nets"], mesh))
        d["nets"], d["index"], d["mesh"] = list(pl["nets"]), k, mesh
        if d["mesh"] and spec.get("tie") is None:
            raise FanError("%s: plane %s: mesh = %s joins balls on the pad layer: `tie` (their width) is missing" % (
                where, pl["nets"], "\"lattice\"" if mesh == "lattice" else "true"))
        d["link"] = bool(pl.get("link", False))              # issue 169: links through empty positions and sites
        if d["link"] and not d["mesh"]:
            raise FanError("%s: plane %s: link = true is part of the mesh pass: mesh = true is missing" % (where, pl["nets"]))
        # issue 179: the lattice's ties are diagonal only, which the model offers with [cost] plane_via alone
        if mesh == "lattice" and d["reach"] and P.cost["plane_via"] is None:
            raise FanError("%s: plane %s: mesh = \"lattice\" with reach = %d ties balls diagonally only (no orthogonal tie, "
                           "issue 179), and the model offers diagonal ties with [cost] plane_via alone (issue 167): write "
                           "[cost] plane_via (0 too)" % (where, pl["nets"], d["reach"]))
        # issue 179: thin = [widths] tried in turn where `tie` is not clear (then the rule area's narrowest); [] = only
        # the narrowest; false = no thinner track than `tie` for these nets
        thin = pl.get("thin", [])
        if "thin" in pl and mesh != "lattice":
            raise FanError("%s: plane %s: thin is the lattice's (mesh = \"lattice\")" % (where, pl["nets"]))
        if thin is False:
            d["thin"] = False
        elif isinstance(thin, list) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in thin):
            d["thin"] = [float(v) for v in thin]
            low = [v for v in d["thin"] if v < w - 1e-9 or v <= 0]
            if low:
                raise FanError("%s: plane %s: thin %s: below the narrowest track of rule area %s, %g" % (
                    where, pl["nets"], low, hit[0] if hit else "(the one set)", w))
        else:
            raise FanError("%s: plane %s: thin = %r (a list of widths, or false)" % (where, pl["nets"], thin))
        # issue 187: the vias filled in after everything else (planning.fanout.fill): true = every empty site that
        # can take one, N = up to N vias of each such net on this BGA, false (default) = none
        fill = pl.get("fill", False)
        if not (isinstance(fill, bool) or (isinstance(fill, int) and fill >= 1)):
            raise FanError("%s: plane %s: fill = %r (true, false or a number of vias >= 1)" % (where, pl["nets"], fill))
        d["fill"] = fill
        B.planes.append(d)
    for b in B.balls.values():
        if b.kind == "plane":
            b.policy = next((d["index"] for d in B.planes if _match(d["nets"], b.net)), None)
    if any(d["reach"] for d in B.planes) and spec.get("tie") is None:
        raise FanError("%s: a [[bga.%s.plane]] with reach >= 1 joins balls by ties: `tie` (their width) is missing" % (where, ref))
    # power channels
    B.closed, B.channels, B.avoid, B.one_side = set(), [], set(), []
    for ch in spec.get("channel", []):
        a, e = B.pos(_need(ch, "from", where + " channel")), B.pos(_need(ch, "to", where + " channel"))
        if a[0] != e[0] and a[1] != e[1]:
            raise FanError("%s: channel %s-%s is neither a row nor a column" % (where, ch["from"], ch["to"]))
        mode = ch.get("mode", "closed")
        if mode not in ("closed", "avoid", "one_side"):
            raise FanError("%s: channel %s-%s: mode %r (closed, avoid or one_side)" % (where, ch["from"], ch["to"], mode))
        cells = [(c, r) for c in range(min(a[0], e[0]), max(a[0], e[0]) + 1) for r in range(min(a[1], e[1]), max(a[1], e[1]) + 1)]
        sites = sorted({(c + di, r + dj) for c, r in cells for di, dj in CORNERS.values()})
        rec = {"from": ch["from"], "to": ch["to"], "cells": cells, "sites": sites, "balls": sorted(B.at[q] for q in cells if q in B.at)}
        if mode == "one_side":                              # issue 196: one side of its two rows of sites (neck.py)
            from Tools.KiCadDesignTools.planning.fanout import neck
            rec.update(neck.one_side(B, ch, cells, sites, where))
            B.one_side.append(rec)
        elif mode == "avoid":                                 # soft (issue 153): open, at a cost per site with a via
            B.avoid |= set(sites)
            rec["mode"] = "avoid"
        else:
            B.closed |= set(sites)
        B.channels.append(rec)
    B.avoid -= B.closed
    # room for back-side pads (issue 153): a site whose via meets the rectangle holds a via of that net or none
    B.reserves, B.reserved = [], {}
    rad = via / 2 + s
    for rv_ in spec.get("reserve", []):
        if set(rv_) - {"net", "rect"} or "net" not in rv_ or len(rv_.get("rect", [])) != 4:
            raise FanError("%s: a [[bga.%s.reserve]] takes net and rect = [x0, y0, x1, y1] (%s)" % (where, ref, sorted(rv_)))
        x0_, y0_, x1_, y1_ = (float(v) for v in rv_["rect"])
        x0_, x1_, y0_, y1_ = min(x0_, x1_), max(x0_, x1_), min(y0_, y1_), max(y0_, y1_)
        hit = []
        for i in range(B.ncol + 1):
            for j in range(B.nrow + 1):
                px_, py_ = B.site_xy(i, j)
                dx, dy = max(x0_ - px_, 0.0, px_ - x1_), max(y0_ - py_, 0.0, py_ - y1_)
                if math.hypot(dx, dy) < rad - 1e-9:
                    hit.append((i, j))
                    B.reserved.setdefault((i, j), set()).add(rv_["net"])
        B.reserves.append({"net": rv_["net"], "rect": [x0_, y0_, x1_, y1_], "sites": hit})
    # blocks of the plane nets (issue 196: several shapes, layer, gap, neck; neck.py)
    from Tools.KiCadDesignTools.planning.fanout import neck
    B.blocks, B.regions, B.necks = neck.blocks(P, B, spec.get("block", []), where)
    # line groups -> flow classes (a group with sides or a target of its own is a flow of its own)
    B.groups, B.classes = [], [{"name": "", "sides": list(B.sides), "target": None}]
    for g in fan.get("group", []):
        if g.get("bga") != ref:
            continue
        gw = "%s group %s" % (os.path.basename(P.fan_path), g.get("name"))
        bad = set(g) - {"name", "bga", "nets", "layers", "sides", "target", "order", "peer", "swap"}
        if bad:
            raise FanError("%s: unknown key(s) %s" % (gw, sorted(bad)))
        _need(g, "name", gw), _need(g, "nets", gw)
        if set(g.get("sides", [])) - set(SIDES) or [L for L in g.get("layers", []) if L not in P.signal_layers]:
            raise FanError("%s: sides %s / layers %s" % (gw, g.get("sides"), g.get("layers")))
        gd = {"name": g["name"], "nets": list(g["nets"]), "layers": g.get("layers"), "order": g.get("order"),
              "peer": g.get("peer"), "swap": list(g.get("swap", [])), "cls": 0}
        if "sides" in g or "target" in g:
            gd["cls"] = len(B.classes)
            B.classes.append({"name": g["name"], "sides": [s for s in SIDES if s in g.get("sides", B.sides)],
                              "target": tuple(g["target"]) if "target" in g else None})
        B.groups.append(gd)
    for b in B.balls.values():
        if b.kind not in ("signal", "track"):
            continue
        g = next((g for g in B.groups if _match(g["nets"], b.net)), None)
        if g is not None:
            b.group, b.cls = g["name"], g["cls"]
            if g["layers"] is not None and b.kind == "signal":
                b.layers = [L for L in b.layers if L in g["layers"]]
    _low(P, B, spec.get("low"), where)                       # issue 234: the low-priority balls (solved second, drawn)
    # via sites: the four corners, without the channels and the sites reserved for another net; a plane ball inside
    # its block
    outward = spec.get("outward", True)
    if not isinstance(outward, bool):
        raise FanError("%s: outward = %r (true or false)" % (where, outward))
    B.out_sites = {}                                         # issue 161: outward site -> its ball
    # issue 206: an empty ball position of the field (no ball of any kind there) as a via site (c, r, 0) for the balls
    # straight beside it that need a via (one pitch, a straight dog-bone; one via at most): plane and via-only balls,
    # and (second round) signals, low-priority balls and track balls, whose track then starts at that point (not a pair's
    # ball, not a wide = "unit" one: taken off below)
    es_ = spec.get("empty_sites", False)
    if not isinstance(es_, bool):
        raise FanError("%s: empty_sites = %r (true or false)" % (where, es_))
    B.empty_sites = {}                                       # (c, r, 0) -> the balls that may use it
    if es_:
        for c_ in range(B.ncol):
            for r_ in range(B.nrow):
                if (c_, r_) in B.at:
                    continue
                who = sorted(B.at[(c_ + dx, r_ + dy)] for dx, dy in OUT.values() if (c_ + dx, r_ + dy) in B.at and
                             B.balls[B.at[(c_ + dx, r_ + dy)]].kind in ("plane", "via", "signal", "low", "track"))
                if who:
                    B.empty_sites[(c_, r_, 0)] = who
    # issue 226: the corridors (straight runs of at least corridor_len empty positions with balls on both sides, from the
    # footprint) and, with corridor_sites (default true), the via sites on their line: each empty position's centre (as
    # empty_sites, for the balls straight beside it) and the midpoint between two of them (for its four diagonal
    # neighbours, a 0.727 mm dog-bone at 0.65 mm); a pair's balls may take them (two of one kind one pitch apart)
    cs_ = spec.get("corridor_sites", True)
    if not isinstance(cs_, bool):
        raise FanError("%s: corridor_sites = %r (true or false)" % (where, cs_))
    cl_ = spec.get("corridor_len", CORRIDOR_LEN)
    if isinstance(cl_, bool) or not isinstance(cl_, int) or cl_ < 2:
        raise FanError("%s: corridor_len = %r (an integer >= 2: the fewest empty positions of a corridor)" % (where, cl_))
    B.corridor_sites, B.corridor_len = cs_, cl_
    B.corridors = find_corridors(B, cl_)
    B.line_sites, B.mid_sites = set(), {}
    if cs_:
        kind_ok = lambda q: q in B.at and B.balls[B.at[q]].kind in LINE_KINDS
        for k_ in B.corridors:
            for c_, r_ in k_["cells"]:
                who = sorted({B.at[(c_ + dx, r_ + dy)] for dx, dy in OUT.values() if kind_ok((c_ + dx, r_ + dy))} |
                             set(B.empty_sites.get((c_, r_, 0), [])))
                if who:
                    B.empty_sites[(c_, r_, 0)] = who
                    B.line_sites.add((c_, r_, 0))
            for m_ in k_["mids"]:
                (p1, p2) = mid_ends(m_)
                diag = [(p1[0], p1[1] - 1), (p2[0], p2[1] - 1), (p1[0], p1[1] + 1), (p2[0], p2[1] + 1)] if m_[2] == 1 else \
                       [(p1[0] - 1, p1[1]), (p2[0] - 1, p2[1]), (p1[0] + 1, p1[1]), (p2[0] + 1, p2[1])]
                who = sorted({B.at[q] for q in diag if kind_ok(q)})
                if who:
                    B.mid_sites[m_] = who
                    B.line_sites.add(m_)
    ch_cells = {q for ch in B.channels for q in ch["cells"]}
    pitch_ = min(B.px, B.py)

    def line_ok(b, k):
        """Issue 226: a line site for ball b: not on a power channel; not nearer than a pitch to a via site reserved for
        another net, nor its via in another net's reserved rectangle (planning.fanout.plan keeps a supply's way out
        along such sites assuming vias on the field's sites alone, K271)."""
        if k not in B.line_sites:
            return True
        if any(q in ch_cells for q in ((k[0], k[1]),) + (mid_ends(k) if k[2] else ())):
            return False
        x, y = B.via_xy(k)
        for t, nets in B.reserved.items():
            if nets != {b.net}:
                tx_, ty_ = B.site_xy(*t)
                if math.hypot(tx_ - x, ty_ - y) < pitch_ - 1e-9:
                    return False
        return not any(r_["net"] != b.net and math.hypot(max(r_["rect"][0] - x, 0.0, x - r_["rect"][2]),
                                                          max(r_["rect"][1] - y, 0.0, y - r_["rect"][3])) < rad - 1e-9 for r_ in B.reserves)
    e_of = {}
    for k_, who in sorted(B.empty_sites.items()) + sorted(B.mid_sites.items()):
        for n_ in who:
            e_of.setdefault(n_, []).append(k_)
    for b in B.balls.values():
        if b.kind == "nc":
            continue
        b.sites = [s for s in b.corners() if s not in B.closed and B.reserved.get(s, {b.net}) == {b.net}] + \
                  [k_ for k_ in e_of.get(b.name, []) if line_ok(b, k_)]
        if b.kind == "plane" and outward and B.area_rect is not None and B.ring(b.c, b.r) == 1:
            for side, (dx, dy) in OUT.items():
                q = (b.c + dx, b.r + dy)
                if 0 <= q[0] < B.ncol and 0 <= q[1] < B.nrow:
                    continue                                 # not outward on this side
                x, y = B.xy(*q)
                x0, y0, x1, y1 = B.area_rect
                if min(x - x0, x1 - x, y - y0, y1 - y) < via / 2 + s - 1e-9:
                    continue                                 # outside the rule area or too near its edge
                if any(r_["net"] != b.net and math.hypot(max(r_["rect"][0] - x, 0.0, x - r_["rect"][2]),
                                                          max(r_["rect"][1] - y, 0.0, y - r_["rect"][3])) < rad - 1e-9 for r_ in B.reserves):
                    continue                                 # in a rectangle reserved for another net
                key = (q[0], q[1], 0)
                b.sites.append(key)
                B.out_sites[key] = b.name
        if b.kind == "plane":
            bl = [k for k in B.blocks if k["net"] == b.net]
            if bl and b.sites:
                ins = [s for s in b.sites if any(neck.in_block(k, B.via_xy(s)) for k in bl)]
                if ins:
                    b.sites = ins
                else:
                    b.boundary = True
    # issue 161: an outward site and a via site (or another outward site) too near for both to hold a via (via to
    # via: its copper and the clearance, or its hole and the hole to copper)
    need = max(via + s, via / 2 + hole / 2 + h2c)
    B.clash = []
    outs = sorted(set(B.out_sites) | set(B.empty_sites) | set(B.mid_sites))      # issue 206: the empty positions' sites
                                                             # too; issue 226: the corridors' midpoints
    for k, o in enumerate(outs):
        ox, oy = B.via_xy(o)
        near = [(i, j) for i in range(o[0] - 1, o[0] + 3) for j in range(o[1] - 1, o[1] + 3) if 0 <= i <= B.ncol and 0 <= j <= B.nrow]
        for q in near + outs[k + 1:]:
            qx, qy = B.via_xy(q)
            if math.hypot(qx - ox, qy - oy) < need - 1e-9:
                B.clash.append((o, q))
    # pinned items
    B.pins = []
    for pin in fan.get("pin", []):
        if pin.get("bga") != ref:
            continue
        pw = "%s pin %s" % (os.path.basename(P.fan_path), pin.get("balls") or pin.get("nets"))
        bad = set(pin) - {"bga", "balls", "nets", "rings", "layer", "site"}
        if bad:
            raise FanError("%s: unknown key(s) %s" % (pw, sorted(bad)))
        if "layer" not in pin and "site" not in pin:
            raise FanError("%s: neither layer nor site" % pw)
        if "site" in pin and pin["site"] not in CORNERS:
            raise FanError("%s: site %r (NE, NW, SE or SW)" % (pw, pin["site"]))
        if "layer" in pin and pin["layer"] not in P.signal_layers:
            raise FanError("%s: layer %s is not a signal layer" % (pw, pin["layer"]))
        if "balls" in pin:
            miss = [n for n in pin["balls"] if n not in B.balls]
            if miss:
                raise FanError("%s: no ball %s on %s" % (pw, miss, ref))
            hit = [B.balls[n] for n in pin["balls"]]
        else:
            hit = [b for b in B.balls.values() if b.net and _match(_need(pin, "nets", pw), b.net)]
        if "rings" in pin:
            hit = [b for b in hit if B.ring(b.c, b.r) in pin["rings"]]
        if not hit:
            raise FanError("%s: names no ball of %s" % (pw, ref))
        for b in hit:
            if b.pin is not None:
                raise FanError("%s: ball %s is pinned twice" % (pw, b.name))
            b.pin = {k: pin[k] for k in ("layer", "site") if k in pin}
            if "layer" in pin:
                if b.kind in ("plane", "via"):
                    raise FanError("%s: ball %s (%s) is a %s ball: only its site can be pinned" % (
                        pw, b.name, b.net, "plane" if b.kind == "plane" else "via-only"))
                if pin["layer"] not in b.layers:
                    raise FanError("%s: ball %s may not leave on %s (its layers: %s)" % (pw, b.name, pin["layer"], " ".join(b.layers)))
                b.layers = [pin["layer"]]
            if "site" in pin:
                di, dj = CORNERS[pin["site"]]
                s = (b.c + di, b.r + dj)
                if s in B.closed:
                    raise FanError("%s: ball %s: site %s lies in a power channel" % (pw, b.name, pin["site"]))
                if B.reserved.get(s, {b.net}) != {b.net}:
                    raise FanError("%s: ball %s: site %s is reserved for %s" % (pw, b.name, pin["site"], " ".join(sorted(B.reserved[s]))))
                b.sites = [s]
                if b.kind in ("signal", "low"):
                    b.layers = [L for L in b.layers if L != B.pad_layer]       # a pinned via: it does not leave from the pad
                    if not b.layers:
                        raise FanError("%s: ball %s: a via site but only the pad layer to leave on" % (pw, b.name))
            B.pins.append(b.name)
    if B.one_side:                                           # issue 196: a one-sided channel needed on both sides
        neck.must(B, where)
    # what cannot work at all (a ball of a [[plane]] net without a site may be tied to a neighbour, or is listed)
    for b in B.balls.values():
        on_ch = b.kind in ("plane", "track") and all(s in B.closed for s in b.corners()) and \
            not [s for s in b.sites if s not in B.line_sites]          # (issue 226: whatever corridor sites it has)
        if b.kind in ("plane", "track") and (not b.sites or on_ch) and not (b.kind == "plane" and b.policy is not None):
            raise FanError("%s: ball %s (%s) has no via site left (it lies on a power channel%s)" % (
                where, b.name, b.net, " or in a reserved rectangle" if B.reserves else ""))
        if b.kind in ("signal", "low") and not b.sites:
            b.layers = [L for L in b.layers if L == B.pad_layer]
    # the ties the assignment may choose (issue 153): orthogonal neighbours of one plane net under an entry with reach
    tw = B.draw["tie"] or 0.0
    B.tie_cands = []
    for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        b = B.balls[name]
        if b.kind != "plane" or b.policy is None or not B.planes[b.policy]["reach"]:
            continue
        if B.planes[b.policy]["mesh"] == "lattice":         # issue 179: no orthogonal ball-to-ball tie (R5)
            continue
        for q in ((c + 1, r), (c, r + 1)):
            o = B.balls.get(B.at.get(q))
            if o is not None and o.kind == "plane" and o.net == b.net:
                B.tie_cands.append((name, o.name))
    # a chosen tie keeps vias of other nets off the two sites at its sides when it would come too near them
    B.tie_keep = min(B.px, B.py) / 2 < keep + tw / 2 - 1e-9
    # issue 167: with [cost] plane_via, diagonal neighbours of such a net too, through the via site between them (that
    # site then holds no via and no pad-layer track: one diagonal there at most); none where the tie would come nearer
    # than the clearance to the other two pads of the cell. A chosen diagonal keeps vias of other nets off the other
    # corners of its two balls when it would come too near them (diag_keep; at 0.65 / 0.8 mm it does not)
    B.diag = P.cost["plane_via"] is not None
    B.pieces = B.diag or P.cost["tie_gain"] > 0               # issue 169: the product gives the pieces too
    B.diag_cands = []
    half_d = math.hypot(B.px, B.py) / 2
    B.diag_keep = half_d < keep + tw / 2 - 1e-9
    if B.diag and half_d >= B.rules["pad"] / 2 + B.rules["clearance"] + tw / 2 - 1e-9:
        for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            b = B.balls[name]
            if b.kind != "plane" or b.policy is None or not B.planes[b.policy]["reach"]:
                continue
            for dc, site in ((1, (c + 1, r + 1)), (-1, (c, r + 1))):
                o = B.balls.get(B.at.get((c + dc, r + 1)))
                if o is not None and o.kind == "plane" and o.net == b.net:
                    B.diag_cands.append((name, o.name, site))
    # issue 186, third round, [caps] clear: inside that Chebyshev distance of the centre no signal or low-priority ball
    # leaves on the capacitors' layer (a [[pin]] to that layer wins and is listed)
    B.clear_off, B.clear_pinned = [], []
    if P.caps["clear"] is not None and spec.get("cap"):
        cl = P.all_layers[-1] if B.pad_layer == P.all_layers[0] else P.all_layers[0]
        for name in sorted(B.balls, key=_ref_key):
            b = B.balls[name]
            x, y = B.xy(b.c, b.r)
            if b.kind not in ("signal", "low") or cl not in b.layers or max(abs(x), abs(y)) > P.caps["clear"] + 1e-9:
                continue
            if b.pin and b.pin.get("layer") == cl:
                B.clear_pinned.append(name)
                continue
            b.layers = [L for L in b.layers if L != cl]
            B.clear_off.append(name)
    _block_edges(B)                                          # issue 196 follow-up: no other net's track in a block
    # pairs: the bases of board.toml [[pairs.group]] with each of their two nets on one signal ball of this BGA
    B.pairs, B.pair_base = [], {}
    by_net = {}
    for b in B.balls.values():
        if b.kind == "signal":
            by_net.setdefault(b.net, []).append(b.name)
    B.pair_cls = {}                                          # issue 222: P ball -> its class (board.toml [[pairs.class]])
    if P.pair_cfg["on"]:
        for p_, n_, name_, cls_ in _bga_pairs(P, B):
            B.pairs.append((p_, n_))
            B.pair_base[p_] = B.pair_base[n_] = name_
            if cls_ is not None:
                c_ = dict(cls_, layers=[L for L in cls_["layers"] if L in B.layers])
                if not c_["own"]:                            # the BGA's pair_width / pair_gap (as before)
                    c_["width"] = B.draw["pair_width"] or B.track
                    c_["gap"] = B.draw["pair_gap"] or B.rules["clearance"]
                B.pair_cls[p_] = dict(c_, k=pair_k(B, c_), pitch=round(c_["width"] + c_["gap"], 4))
    for base in P.pair_bases if not P.pair_cfg["on"] else ():
        p, n = by_net.get(base + "_P"), by_net.get(base + "_N")
        if p and n and len(p) == 1 and len(n) == 1:
            B.pairs.append((p[0], n[0]))
            B.pair_base[p[0]] = B.pair_base[n[0]] = base
    _widths(P, B, spec.get("width", []), where)              # issue 279: a signal net's own width (after the pairs)
    no_w = {n for n, b in B.balls.items() if (b.kind == "track" and b.unit) or sig_unit(b)}
    no_e = {n for pq in B.pairs for n in pq} | no_w
    for D_ in (B.empty_sites, B.mid_sites):                  # issue 206: no empty position for a pair or a wide unit;
        for k_ in sorted(D_):                                # issue 226: a corridor's line site for a pair too
            bad_ = (no_w if k_ in B.line_sites else no_e) & set(D_[k_])
            if bad_:
                for n_ in bad_:
                    B.balls[n_].sites = [s for s in B.balls[n_].sites if s != k_]
                D_[k_] = [n_ for n_ in D_[k_] if n_ not in bad_]
                if not D_[k_]:
                    del D_[k_]
                    B.line_sites.discard(k_)
    for a, b2 in B.pairs:
        ba, bb = B.balls[a], B.balls[b2]
        common = [L for L in ba.layers if L in bb.layers]         # a pair leaves on one layer
        if a in B.pair_cls:                                       # issue 222: only a layer of its class
            common = [L for L in common if L in B.pair_cls[a]["layers"]]
            if not common:
                raise FanError("%s: pair %s (%s, %s): its balls may leave on %s, its class %s on %s: no layer in common" % (
                    where, B.pair_base[a], a, b2, " ".join(L for L in ba.layers if L in bb.layers) or "no layer",
                    B.pair_cls[a]["name"], " ".join(B.pair_cls[a]["layers"])))
        ba.layers, bb.layers = list(common), list(common)
    # issue 160: how many lattice steps each track of a pair may run alone before the two meet (at least one)
    B.join = max(1, int(math.floor(P.pairs["join"] / min(B.px, B.py) + 1e-9)))
    # issue 76: the back-side capacitors' entries (their parts are read from the geometry by _cap_parts, after every BGA)
    B.cap_entries, B.cap_parts, B.cap_fixed = [], [], []
    for k, ce in enumerate(spec.get("cap", [])):
        cw = "%s cap %d" % (where, k + 1)
        if not isinstance(ce, dict) or set(ce) - {"refs", "balls", "within", "signal", "ground"} or not isinstance(ce.get("refs"), list) or not ce["refs"]:
            raise FanError("%s: a [[bga.%s.cap]] takes refs = [patterns], balls = [ball names], within, signal, ground (%s)" % (
                cw, ref, sorted(ce) if isinstance(ce, dict) else ce))
        if not isinstance(ce.get("signal", False), bool):
            raise FanError("%s: signal = %r (true or false)" % (cw, ce["signal"]))
        if ce.get("ground", "ball") not in ("ball", "own"):  # issue 295
            raise FanError("%s: ground = %r (\"ball\": on a ground ball's via, the default; \"own\": a via of its own too)" % (
                cw, ce["ground"]))
        balls = ce.get("balls")
        if balls is not None:
            if not isinstance(balls, list) or not balls or any(n not in B.balls for n in balls):
                raise FanError("%s: balls = %r: names of balls of %s" % (cw, balls, ref))
        within = ce.get("within")
        if within is not None and (isinstance(within, bool) or not isinstance(within, (int, float)) or within <= 0):
            raise FanError("%s: within = %r (mm > 0)" % (cw, within))
        B.cap_entries.append({"refs": [str(p) for p in ce["refs"]], "balls": list(balls) if balls else None,
                              "within": float(within) if within is not None else P.caps["stub_max"],
                              "signal": bool(ce.get("signal", False))})                # issue 186
        if ce.get("ground") == "own":                        # issue 295 (only when written: the fingerprint as before)
            B.cap_entries[-1]["ground"] = "own"
    # the copper layer of the side opposite the balls: the back-side capacitors' pads and stubs
    B.cap_layer = P.all_layers[-1] if B.pad_layer == P.all_layers[0] else P.all_layers[0]
    B.join_cands = join_cands(B)                             # issue 178
    B.small_first = any(b.small for b in B.balls.values())   # issue 188: the small supplies' level
    B.ext_empty = P.solve["small_first"] == "lanes"         # issue 211 (ext_side)
    B.ball_joins = ball_joins(B)
    B.tie_joins = tie_joins(B) if P.solve.get("join_tie") else []     # issue 252
    _floors(B, spec, os.path.basename(P.fan_path))           # issue 267: per net, the balls with a via of their own
    B.supplies = _supplies(B, spec.get("supply", []), where)    # issue 204 part two (planning.fanout.plan)
    line_effects(B)                                          # issue 226: the midpoint sites in the strips
    return B


SUPPLY = {"neck": 0.6, "gap": 0.2}     # issue 204 part two: a [[bga.<ref>.supply]] entry's defaults


def _supplies(B, entries, where):
    """[[bga.<ref>.supply]] net, exit (["N", "E", "S", "W"]), neck, gap: the big supplies planning.fanout.plan lays out.
    The assignment does not read them."""
    out, seen = [], set()
    plane_nets = {b.net for b in B.balls.values() if b.kind == "plane"}
    for e in entries:
        if not isinstance(e, dict) or set(e) - {"net", "exit", "neck", "gap"} or "net" not in e or "exit" not in e:
            raise FanError("%s: a [[supply]] takes net, exit, neck, gap (%r)" % (where, e))
        net, ex = e["net"], e["exit"]
        if net not in plane_nets:
            raise FanError("%s: supply %s: no ball of a plane net %s (a supply's balls are ground or supply balls)" % (where, net, net))
        if net in seen:
            raise FanError("%s: supply %s named twice" % (where, net))
        if not isinstance(ex, list) or not ex or any(x not in ("N", "E", "S", "W") for x in ex):
            raise FanError("%s: supply %s: exit = %r (sides N, E, S, W)" % (where, net, ex))
        d = dict(SUPPLY, net=net, exit=list(ex))
        for k in ("neck", "gap"):
            if k in e:
                if isinstance(e[k], bool) or not isinstance(e[k], (int, float)) or e[k] <= 0:
                    raise FanError("%s: supply %s: %s = %r (mm > 0)" % (where, net, k, e[k]))
                d[k] = float(e[k])
        seen.add(net)
        out.append(d)
    return out


def join_strip(s1, s2):
    """Issue 178: the lattice edge (of a layer other than the pad layer) whose strip the track between the vias at the
    neighbouring sites s1, s2 (one pitch apart, straight) fills: the edge between the two lattice points beside it."""
    (i, j), (i2, j2) = sorted([tuple(s1), tuple(s2)])
    return ((i, j - 1), (i, j)) if j == j2 else ((i - 1, j), (i, j))


def join_side(B, sl, sj):
    """Issue 178: the two lattice points by the lead's via site sl on the side of the joiner's site sj: the lead's
    track may not start there (the join track and the lead's first piece would meet at 45 degrees on the via, which
    DRC's corner rule reports: K68)."""
    d = (sj[0] - sl[0], sj[1] - sl[1])
    return [q for q in B.feed(None, sl) if (q[0] - sl[0] + 0.5) * d[0] + (q[1] - sl[1] + 0.5) * d[1] > 0]


def join_cands(B):
    """Issue 178: the joins a [[track]] wide = "unit" entry with join = true allows: two balls of one net, neighbours
    (straight or diagonal), each with a via site of its own one pitch straight from one of the other's (both inside
    the field). -> [(ball, ball, site, site)] (the first ball the one above or left)."""
    out = []
    for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        b = B.balls[name]
        if b.kind != "track" or b.join not in (True, "via"):        # issue 188: a small supply's join = "via" too
            continue
        near = [(c + 1, r), (c - 1, r + 1), (c, r + 1), (c + 1, r + 1)]
        if b.small:                                          # issue 188: also across one empty position (RK3568 R9 / U9)
            near += [q for q, m in (((c + 2, r), (c + 1, r)), ((c, r + 2), (c, r + 1))) if m not in B.at]
        for q in near:
            o = B.balls.get(B.at.get(q))
            if o is None or o.kind != "track" or o.net != b.net or o.join not in (True, "via"):
                continue
            for s1 in b.sites:
                for s2 in o.sites:
                    if len(s1) == 2 and len(s2) == 2 and abs(s1[0] - s2[0]) + abs(s1[1] - s2[1]) == 1:
                        out.append((name, o.name, tuple(s1), tuple(s2)))
    return out


WIDTH_KEYS = ("nets", "balls", "width", "must")       # issue 279: a [[bga.<ref>.width]] entry


def sig_unit(b):
    """Issue 279: a signal or low-priority ball whose own width is required (a [[width]] entry with must): its track is
    a unit of b.unit narrow tracks in every strip, in every solve, or the ball stays in."""
    return bool(b.width_must and b.unit and b.kind in ("signal", "low"))


def _widths(P, B, entries, where):
    """Issue 279: the [[bga.<ref>.width]] entries: a width of its own for signal and low-priority balls (nets: patterns,
    balls: names; a ball named in `balls` takes that entry before any entry whose nets match it, else the first whose
    nets match). Without must: b.width, the geometry's wish (drawn at it where clear, narrowed like a wide lead where
    not); with must: also b.width_must and b.unit = k = ceil((width + space) / (track + clearance)) (space: [geometry]
    space, else the clearance; track: track_min, else the area's narrowest), as [[track]] wide = "unit" counts a small
    supply. A width outside the rule area's signal width range only when the rule file lets the net's class have it
    there (profile.track_width_rule; the rule named when it refuses, b.width_rule when it allows). Not for a pair's
    balls (pairs keep pair_width), nor for plane, track or via-only balls. B.width_entries: per entry its balls."""
    B.width_entries = []
    if not entries:
        return
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        raise FanError("%s: [[bga.%s.width]] is a list of tables (nets / balls, width, must)" % (where, B.ref))
    in_pair = {n for pq in B.pairs for n in pq}
    s = B.rules["clearance"]
    sp = B.space if B.space else s
    w_lo, w_hi = B.rules["track"], B.rules["track_max"]
    area = B.rules.get("area") or B.area_name            # the area of the in-area values, else the smallest round the balls
    prof, rules_ok = [None], {}

    def profile_():
        if prof[0] is None:
            from Tools.KiCadDesignTools.routing.busroute import profile
            if not os.path.isfile(P.dru):
                prof[0] = False
            else:
                try:
                    prof[0] = profile.Profile.from_project(P.pcb)
                except (ValueError, OSError) as e:
                    raise FanError("%s: [[bga.%s.width]]: the rule file %s cannot be read (%s)" % (where, B.ref, os.path.basename(P.dru), e))
        return prof[0]

    def allowed(net, width, ew):
        """None when `width` may be drawn for `net` inside the area, else the reason; and the rule that allows it."""
        pr = profile_()
        if pr is False:
            if w_lo - 1e-9 <= width <= w_hi + 1e-9:
                return None, None
            return ("outside the rule area's signal width %g to %g, and there is no rule file (%s) to let it be" % (
                w_lo, w_hi, os.path.basename(P.dru))), None
        try:
            rule, lo, hi = pr.track_width_rule(net, area)
        except ValueError as e:
            raise FanError("%s: %s" % (ew, e))
        cls = pr.net_class(net)
        if rule is None:
            if w_lo - 1e-9 <= width <= w_hi + 1e-9:
                return None, None
            return "no rule of %s sets a track width for net class %s inside rule area %s, and %g is outside the area's " \
                   "signal width %g to %g" % (os.path.basename(P.dru), cls, area, width, w_lo, w_hi), None
        if (lo is not None and width < lo - 1e-9) or (hi is not None and width > hi + 1e-9):
            return "rule %r of %s holds a track of net class %s inside rule area %s to %s .. %s" % (
                rule, os.path.basename(P.dru), cls, area, "%g" % lo if lo is not None else "-", "%g" % hi if hi is not None else "-"), None
        return None, (None if w_lo - 1e-9 <= width <= w_hi + 1e-9 else rule)

    sig = {n for n, b in B.balls.items() if b.kind in ("signal", "low") and not b.plan_only}
    named, of = {}, {}
    parsed = []
    for k, e in enumerate(entries):
        ew = "%s: [[bga.%s.width]] %s" % (where, B.ref, e.get("nets") or e.get("balls") or k + 1)
        bad = sorted(set(e) - set(WIDTH_KEYS))
        if bad:
            raise FanError("%s: unknown key(s) %s (it takes %s)" % (ew, bad, ", ".join(WIDTH_KEYS)))
        for key in ("nets", "balls"):
            if key in e and (not isinstance(e[key], list) or not e[key] or not all(isinstance(x, str) and x for x in e[key])):
                raise FanError("%s: %s = %r (a list of %s)" % (ew, key, e[key], "patterns" if key == "nets" else "ball names"))
        if not e.get("nets") and not e.get("balls"):
            raise FanError("%s: neither nets nor balls" % ew)
        wd = e.get("width")
        if isinstance(wd, bool) or not isinstance(wd, (int, float)) or wd <= 0:
            raise FanError("%s: width = %r (mm > 0)" % (ew, wd))
        must = e.get("must", False)
        if not isinstance(must, bool):
            raise FanError("%s: must = %r (true: the width required, the track counted as a unit; absent / false: as "
                           "wide as it gets)" % (ew, must))
        for n in e.get("balls", []):
            if n not in B.balls:
                raise FanError("%s: balls: %s is no ball of %s" % (ew, n, B.ref))
            if n not in sig:
                raise FanError("%s: balls: %s is a %s ball, not a signal or low-priority ball" % (ew, n, B.balls[n].kind))
            if n in named:
                raise FanError("%s: ball %s is named twice" % (ew, n))
            named[n] = k
        for pat in e.get("nets", []):
            if not any(fnmatch.fnmatchcase(B.balls[n].net or "", pat) for n in sig):
                raise FanError("%s: nets %s finds no signal or low-priority ball of %s" % (ew, pat, B.ref))
        parsed.append((float(wd), must, ew))
    for n in sorted(sig, key=_ref_key):
        b = B.balls[n]
        k = named.get(n)
        if k is None:
            k = next((i for i, e in enumerate(entries) if _match(e.get("nets", []), b.net)), None)
        if k is None:
            continue
        wd, must, ew = parsed[k]
        if n in in_pair:
            raise FanError("%s: ball %s (%s) is a ball of pair %s: a pair keeps pair_width (or its class's width)" % (
                ew, n, b.net, B.pair_base.get(n)))
        if (b.net, wd) not in rules_ok:
            rules_ok[b.net, wd] = allowed(b.net, wd, ew)
        why, rule = rules_ok[b.net, wd]
        if why:
            raise FanError("%s: width = %g for %s (ball %s): %s" % (ew, wd, b.net, n, why))
        b.width, b.width_rule, b.width_must = wd, rule, must
        if must:
            b.unit = max(1, int(math.ceil((wd + sp) / (B.track + s) - 1e-9)))
        of.setdefault(k, []).append(n)
    for k, (wd, must, ew) in enumerate(parsed):
        mine = of.get(k, [])
        B.width_entries.append({"nets": list(entries[k].get("nets", [])), "balls": mine, "width": wd, "must": must,
                                "k": B.balls[mine[0]].unit if must and mine else None,
                                "rule": sorted({B.balls[n].width_rule for n in mine if B.balls[n].width_rule})})


def _track_entries(P, B, tracks, where):
    """Issue 178: the [[bga.<ref>.track]] entries checked. B.track_entries: per entry {"unit": wide = "unit", "k" (the
    narrow tracks' room its track takes in a strip: ceil((width + space) / (track + clearance)); space: [geometry] space,
    else the clearance), "width", "exit_width", "join", "layers"}; B.sig_layers: the BGA's signal layers (signal and
    low-priority balls take these); B.layers: those and the power layers a wide = "unit" entry names, in the stack's
    order (without such an entry B.layers is B.sig_layers, as before)."""
    B.sig_layers = list(B.layers)
    B.track_entries, power = [], []
    s = B.rules["clearance"]
    first = P.solve["small_first"]                            # issue 188
    for k, t in enumerate(tracks):
        tw = "%s: track %s" % (where, (t.get("nets") or t.get("balls")) if isinstance(t, dict) else t)
        if not isinstance(t, dict) or set(t) - set(TRACK_KEYS):
            raise FanError("%s: a [[bga.%s.track]] takes %s (%s)" % (where, B.ref, ", ".join(TRACK_KEYS), sorted(t) if isinstance(t, dict) else t))
        e = {"unit": False, "k": None, "width": None, "exit_width": None, "join": False, "layers": list(t.get("layers", [])),
             "small": False, "prefer": None}
        if "prefer" in t:                                     # issue 235 step 8: the layer(s) the assignment uses
            pf = [t["prefer"]] if isinstance(t["prefer"], str) else t["prefer"]
            if not isinstance(pf, list) or not pf or not all(isinstance(L, str) and L in e["layers"] for L in pf):
                raise FanError("%s: prefer = %r (one of its layers %s, or a list of them)" % (tw, t["prefer"], e["layers"]))
            if not (first and "width" in t) or t.get("must"):
                raise FanError("%s: prefer belongs to a best-effort small supply's entry (width under [solve] small_first, "
                               "not must)" % tw)
            e["prefer"] = list(pf)
        for key in ("nets", "balls"):                         # issue 188: balls = [names] beside or instead of nets
            if key in t and (not isinstance(t[key], list) or not all(isinstance(x, str) for x in t[key])):
                raise FanError("%s: %s = %r (a list of %s)" % (tw, key, t[key], "patterns" if key == "nets" else "ball names"))
        if not t.get("nets") and not t.get("balls"):
            raise FanError("%s: neither nets nor balls" % tw)
        wide = t.get("wide")
        if wide is not None and wide != "unit":
            raise FanError("%s: wide = %r (\"unit\", or leave it out)" % (tw, wide))
        if first and "width" in t:                            # issue 188: the small supplies' level
            if wide is not None:
                raise FanError("%s: wide = \"unit\" is issue 178's way; [solve] small_first takes such an entry into the small "
                               "supplies' level instead: leave one of the two out" % tw)
            _small_entry(P, B, t, e, tw)
            power += [L for L in e["layers"] if L in P.power_layers and L not in power]
            B.track_entries.append(e)
            continue
        new = [x for x in ("thin", "settle", "exit_from", "beside", "must") if x in t]
        if new:
            raise FanError("%s: %s belong to the small supplies' level: [solve] small_first = true and width (issue 188)" % (tw, ", ".join(new)))
        if wide is None and ("exit_width" in t or "join" in t):
            raise FanError("%s: exit_width and join are wide = \"unit\"'s (issue 178) or, with width, [solve] small_first's (issue 188)" % tw)
        if wide == "unit":
            if "width" not in t:
                raise FanError("%s: wide = \"unit\" needs width (the track's width inside the field)" % tw)
            width = float(t["width"])
            if width <= 0:
                raise FanError("%s: width = %g (> 0)" % (tw, width))
            sp = B.space if B.space else s
            e.update(unit=True, width=width, k=max(1, int(math.ceil((width + sp) / (B.track + s) - 1e-9))))
            if "exit_width" in t:
                xw = t["exit_width"]
                if isinstance(xw, bool) or not isinstance(xw, (int, float)) or xw < width - 1e-9:
                    raise FanError("%s: exit_width = %r (mm, not below width %g)" % (tw, xw, width))
                e["exit_width"] = float(xw)
            if not isinstance(t.get("join", False), bool):
                raise FanError("%s: join = %r (true or false)" % (tw, t["join"]))
            e["join"] = bool(t.get("join", False))
            power += [L for L in e["layers"] if L in P.power_layers and L not in power]
        B.track_entries.append(e)
    if power:
        B.layers = [L for L in P.all_layers if L in B.sig_layers or L in power]


def _small_entry(P, B, t, e, tw):
    """Issue 188: a [[track]] entry with width under [solve] small_first, checked into e: "small", "width" (the class
    width from the via outward), "thin" (the thin start's widths, widest first, ending with the rule area's narrowest),
    "settle" (mm past the last tight place before the class width), "exit_width" (or None), "exit_from" (pitches from the
    field's edge), "join" ("ball", "via" or False), "beside" (two small supplies side by side, centre distance less the
    widths; not below the clearance)."""
    num = lambda v: not isinstance(v, bool) and isinstance(v, (int, float))
    width = t["width"]
    narrow = B.rules["track"]
    if not num(width) or width < narrow - 1e-9:
        raise FanError("%s: width = %r (mm, not below the rule area's narrowest track %g)" % (tw, width, narrow))
    width = float(width)
    thin = t.get("thin", [v for v in SMALL["thin"] if narrow - 1e-9 <= v <= width + 1e-9])
    if not isinstance(thin, list) or not all(num(v) for v in thin) or any(v < narrow - 1e-9 or v > width + 1e-9 for v in thin):
        raise FanError("%s: thin = %r (widths from %g, the rule area's narrowest, to width %g)" % (tw, thin, narrow, width))
    thin = sorted({round(float(v), 4) for v in thin if v < width - 1e-9} | {round(narrow, 4)}, reverse=True)
    settle, frm = t.get("settle", SMALL["settle"]), t.get("exit_from", SMALL["exit_from"])
    if not num(settle) or settle < 0:
        raise FanError("%s: settle = %r (mm >= 0)" % (tw, settle))
    if not num(frm) or frm < 0:
        raise FanError("%s: exit_from = %r (pitches >= 0)" % (tw, frm))
    xw = t.get("exit_width")
    if xw is not None and (not num(xw) or xw < width - 1e-9):
        raise FanError("%s: exit_width = %r (mm, not below width %g)" % (tw, xw, width))
    join = t.get("join", False)
    if join is True:
        join = "via"
    if join not in (False, "ball", "via"):
        raise FanError("%s: join = %r (\"ball\": two neighbours on one via, \"via\": a track to the other's via, true = "
                       "\"via\", or false)" % (tw, join))
    s = B.rules["clearance"]
    beside = t.get("beside", max(SMALL["beside"], s))
    if not num(beside) or beside < s - 1e-9:
        raise FanError("%s: beside = %r (mm, not below the rule area's clearance %g)" % (tw, beside, s))
    must = t.get("must", False)
    if not isinstance(must, bool):
        raise FanError("%s: must = %r (true: the class width required; absent / false: as wide as it gets)" % (tw, must))
    lw = t.get("weight", 1.0)                                # issue 247: [solve] lanes = "choose"
    if isinstance(lw, bool) or not isinstance(lw, (int, float)) or lw < 0 or ("weight" in t and must):
        raise FanError("%s: weight = %r (a number >= 0, on a best-effort entry: not must)" % (tw, lw))
    e.update(small=True, width=width, thin=thin, settle=float(settle), exit_from=float(frm),
             exit_width=float(xw) if xw is not None else None, join=join, beside=float(beside), must=must,
             lane_weight=float(lw))


def max_vias(B, width, strip):
    """Issue 188: the most vias at the sides of a strip `strip` mm wide (other layers than the pad layer) with which a
    track `width` wide still has its room there: the strip less what each via keeps from a track's edge (its copper and
    the clearance, or its hole and the hole to copper), half the clearance on an open side. -> 2, 1, 0 or -1 (never)."""
    R = B.rules
    keep, s = max(R["via"] / 2 + R["clearance"], R["hole"] / 2 + R["hole_clearance"]), R["clearance"]
    for n in (2, 1, 0):
        if strip - n * keep - (2 - n) * s / 2 >= width - 1e-9:
            return n
    return -1


def ext_side(B, layer, a, b, width):
    """Issue 206: a strip (a, b) of an inner layer beside a row (column) of empty ball positions: when the two
    positions beyond one of its flank sites hold no ball (empty_sites on), a track `width` wide fits between the other
    flank's via and a via at those empty positions (1.5 pitches: the strip and half a pitch more, less what each via
    keeps from a track's edge) with that flank site free. -> [(the flank site that must stay free, the strip between
    the two empty positions)] (none, one or two)."""
    if (not B.empty_sites and not getattr(B, "ext_empty", False)) or layer == B.pad_layer:
        return []                                            # (issue 211: the lanes use the room beside empty positions
    R = B.rules                                              # without empty_sites too: no via can stand there at all)
    keep = max(R["via"] / 2 + R["clearance"], R["hole"] / 2 + R["hole_clearance"])
    fl, w_ = B.flank(layer, a, b)
    if 1.5 * w_ - 2 * keep < width - 1e-9:
        return []
    if b[0] != a[0]:                                         # east-west: the sites above and below
        sides = [(fl[0], (a[0], a[1] - 1), (a[0] + 1, a[1] - 1)), (fl[1], (a[0], a[1] + 1), (a[0] + 1, a[1] + 1))]
    else:                                                    # north-south: the sites left and right
        sides = [(fl[0], (a[0] - 1, a[1]), (a[0] - 1, a[1] + 1)), (fl[1], (a[0] + 1, a[1]), (a[0] + 1, a[1] + 1))]
    out = []
    for s_, p, q in sides:
        if all(0 <= x[0] < B.ncol and 0 <= x[1] < B.nrow and x not in B.at for x in (p, q)):
            out.append((s_, (min(p, q), max(p, q))))
    return out


def empty_cross(B, name, s):
    """Issue 206: the pad-layer strip a straight dog-bone from ball `name` to the empty position s = (c, r, 0) beside it
    crosses (the side the two positions' cells share), as (lower, higher)."""
    b = B.balls[name]
    dc, dr = s[0] - b.c, s[1] - b.r
    if dc:
        i = b.c + 1 if dc > 0 else b.c
        return ((i, b.r), (i, b.r + 1))
    j = b.r + 1 if dr > 0 else b.r
    return ((b.c, j), (b.c + 1, j))


# ---------------------------------------------------------------------------------------------------- corridors (issue 226)
CORRIDOR_LEN = 3          # [bga.<ref>] corridor_len: the fewest empty positions of a corridor
INNER = "\0inner"         # a layer name that is not the pad layer (the lattice graph of the other layers)
LINE_KINDS = ("plane", "via", "signal", "low", "track")      # the balls that may take a corridor's line site


def mid_pos(s):
    """Issue 226: a midpoint site's lattice coordinates: (c, r, 1) half a pitch east of the position (c, r), (c, r, 2)
    half a pitch south of it."""
    return (s[0] + 0.5, s[1]) if s[2] == 1 else (s[0], s[1] + 0.5)


def mid_ends(s):
    """Issue 226: the two empty positions a midpoint site lies between, (c, r) first."""
    return ((s[0], s[1]), (s[0] + 1, s[1])) if s[2] == 1 else ((s[0], s[1]), (s[0], s[1] + 1))


def find_corridors(B, min_len):
    """Issue 226: the ball field's corridors, from the footprint alone: each straight run (a row or a column) of at least
    `min_len` empty positions every one of which has a ball on both sides across the run. -> [corridor] (corridor_of)."""
    out = []
    for d in ("row", "col"):
        n_line, n_along = (B.nrow, B.ncol) if d == "row" else (B.ncol, B.nrow)
        for ln in range(n_line):
            run = []
            for k in range(n_along + 1):
                c, r = (k, ln) if d == "row" else (ln, k)
                ok = k < n_along and (c, r) not in B.at and all(
                    q in B.at for q in (((c, r - 1), (c, r + 1)) if d == "row" else ((c - 1, r), (c + 1, r))))
                if ok:
                    run.append((c, r))
                    continue
                if len(run) >= min_len:
                    out.append(corridor_of(B, d, run))
                run = []
    return out


def corridor_of(B, d, cells):
    """Issue 226: one corridor: {"name" (its first and last position), "dir" ("row" | "col"), "cells", "flank" (the two
    rows of via sites beside it: north / west first), "centres" (the empty positions' sites (c, r, 0)), "mids" (the
    midpoints between two of them, (c, r, 1) along a row, (c, r, 2) along a column), "pos": per position {"cell",
    "sides": [its two flank sites on each side], "line": its centre and the midpoints beside it}}."""
    (c0, r0), (c1, r1) = cells[0], cells[-1]
    if d == "row":
        flank = [[(i, r0) for i in range(c0, c1 + 2)], [(i, r0 + 1) for i in range(c0, c1 + 2)]]
        mids = [(c, r0, 1) for c in range(c0, c1)]
    else:
        flank = [[(c0, j) for j in range(r0, r1 + 2)], [(c0 + 1, j) for j in range(r0, r1 + 2)]]
        mids = [(c0, r, 2) for r in range(r0, r1)]
    pos = []
    for k, (c, r) in enumerate(cells):
        if d == "row":
            sides = [[(c, r), (c + 1, r)], [(c, r + 1), (c + 1, r + 1)]]
            line = [(c, r, 0)] + ([(c - 1, r, 1)] if k else []) + ([(c, r, 1)] if k < len(cells) - 1 else [])
        else:
            sides = [[(c, r), (c, r + 1)], [(c + 1, r), (c + 1, r + 1)]]
            line = [(c, r, 0)] + ([(c, r - 1, 2)] if k else []) + ([(c, r, 2)] if k < len(cells) - 1 else [])
        pos.append({"cell": (c, r), "sides": sides, "line": line})
    return {"name": "%s-%s" % (B.label(c0, r0), B.label(c1, r1)), "dir": d, "cells": list(cells), "flank": flank,
            "centres": [(c, r, 0) for c, r in cells], "mids": mids, "pos": pos}


def via_keep(B):
    """What a via keeps from a track's edge: its pad and the clearance, or its hole and the hole to copper."""
    R = B.rules
    return max(R["via"] / 2 + R["clearance"], R["hole"] / 2 + R["hole_clearance"])


def corridor_room(B, d, n, l, s):
    """Issue 226: the tracks (B.track, the clearance) that fit straight along a corridor of direction d through one
    position on a layer other than the pad layer, between the centre lines of the two ball rows beside it (open
    ends: the balls are not on that layer): with a via in the row of sites on one side (n), on the line (l), in the
    row on the other side (s); each piece between them by strip_cap, each via keeping via_keep. On the RK3568 U1
    (0.65 mm, 0.09 / 0.09, via 0.30 / 0.15, hole to copper 0.2): 7 with none, 4 with one row (either side or the line),
    1 with both side rows, 2 with a side row and the line, 0 with all three."""
    p = B.py if d == "row" else B.px
    keep = via_keep(B)
    pts = [(-p, None)] + ([(-p / 2, keep)] if n else []) + ([(0.0, keep)] if l else []) + ([(p / 2, keep)] if s else []) + [(p, None)]
    return sum(strip_cap(b - a, B.track, B.rules["clearance"], [k for k in (ka, kb) if k is not None])
               for (a, ka), (b, kb) in zip(pts, pts[1:]))


def room_terms(B, d):
    """Issue 226: corridor_room's loss (the room with no via less the room) as a sum over the subsets T of {n, l, s}
    (n, l, s the indexes 0, 1, 2) of c_T times "every via kind of T is there" (Moebius inversion of the loss table):
    -> {T (a sorted tuple): c_T}, the zero ones left out. RK3568 U1: n, l, s 3 each, (n, l) and (l, s) -1."""
    full = corridor_room(B, d, 0, 0, 0)
    loss = {}
    for T in itertools.chain.from_iterable(itertools.combinations(range(3), k) for k in range(4)):
        loss[T] = full - corridor_room(B, d, *(int(i in T) for i in range(3)))
    out = {}
    for T in loss:
        if not T:
            continue
        c = sum((-1) ** (len(T) - len(U)) * loss[U] for k in range(len(T) + 1) for U in itertools.combinations(T, k))
        if c:
            out[T] = c
    return out


def _bbox_dist(p, pts):
    x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
    y0, y1 = min(q[1] for q in pts), max(q[1] for q in pts)
    dx, dy = max(x0 - p[0], 0.0, p[0] - x1), max(y0 - p[1], 0.0, p[1] - y1)
    return math.hypot(dx, dy), (x0 < p[0] < x1 and y0 < p[1] < y1)


def line_effects(B):
    """Issue 226: what a via on a corridor's midpoint site does to the strips of both graphs, from the rules. Its via
    stands in the strip of the edge between the two empty positions it lies between (the other layers) and of the
    pad-layer edge between those two positions: those edges are closed; any other strip whose room (across: between its
    two flank obstacles; along: between its two nodes) the via comes nearer to than a track's centre keeps from it
    (via_keep + half the track) counts it as an obstacle at its nearer flank (a strip across the corridor beside it:
    its flank site there clashes with it and holds no via of its own; on the pad layer the empty position beside it
    stands as a pad would). -> B.line_fx {site: {"in_closed", "pad_closed": [edges], "in_stand", "pad_stand": [(edge,
    flank index)]}}; B.stand {kind ("in" | "pad"): {edge: [[sites], [sites]]}} the same by edge."""
    B.line_fx, B.stand = {}, {"in": collections.defaultdict(lambda: [[], []]), "pad": collections.defaultdict(lambda: [[], []])}
    if not getattr(B, "mid_sites", None):
        return
    keep = via_keep(B) + B.track / 2
    for kind, L in (("in", INNER), ("pad", B.pad_layer)):
        edges = set(B.edges(L))
        pos = B.site_xy if kind == "pad" else B.xy
        fpos = B.xy if kind == "pad" else B.site_xy
        for m in sorted(B.mid_sites):
            M_ = B.via_xy(m)
            (a, b) = mid_ends(m)
            if kind == "in":
                closed = (a, b)
            else:                                            # the pad-layer edge between the two positions
                closed = ((b[0], b[1]), (b[0], b[1] + 1)) if m[2] == 1 else ((b[0], b[1]), (b[0] + 1, b[1]))
            fx = B.line_fx.setdefault(m, {"in_closed": [], "pad_closed": [], "in_stand": [], "pad_stand": []})
            mx, my = mid_pos(m)
            for i in range(int(math.floor(mx)) - 2, int(math.floor(mx)) + 4):
                for j in range(int(math.floor(my)) - 2, int(math.floor(my)) + 4):
                    for e in (((i, j), (i + 1, j)), ((i, j), (i, j + 1))):
                        if e not in edges:
                            continue
                        fl, _ = B.flank(L, *e)
                        F = [fpos(*q) for q in fl]
                        dist, inside = _bbox_dist(M_, [pos(*e[0]), pos(*e[1])] + F)
                        if e == closed or inside:
                            fx[kind + "_closed"].append(e)
                        elif dist < keep - 1e-9:
                            d0, d1 = (math.hypot(M_[0] - f[0], M_[1] - f[1]) for f in F)
                            for k in ((0,) if d0 < d1 - 1e-9 else (1,) if d1 < d0 - 1e-9 else (0, 1)):
                                fx[kind + "_stand"].append((e, k))
                                B.stand[kind][e][k].append(m)


def stand_list(B, L, e):
    """Issue 226: the corridor midpoint sites that stand in for each flank of strip e of layer L ([[sites], [sites]]) or
    None."""
    st = (getattr(B, "stand", None) or {}).get("pad" if L == B.pad_layer else "in", {})
    return st.get(e) if st else None


def stand_at(B, L, e, have):
    """Issue 226: per flank of strip e, does a corridor midpoint's via (have: a set of sites) stand in for it."""
    st = stand_list(B, L, e)
    return [bool(st and any(m in have for m in st[i])) for i in range(2)]


def flank_count(B, L, e, have):
    """Issue 226: how many flanks of strip e of a layer other than the pad layer hold a via (have: a set of sites): its
    flank site, or a corridor midpoint that stands in for it."""
    fl, _ = B.flank(L, *e)
    st = stand_at(B, L, e, have)
    return sum(1 for i, k in enumerate(fl) if k in have or st[i])


def _seg_x(a, b, c, d):
    """The parameters (t on a-b, u on c-d) where two segments meet, or None (parallel or apart)."""
    rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
    u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den
    return (t, u) if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9 else None


def bone_width(B, b):
    """The dog-bone's width of ball b: `bone` for a supply or ground ball (else the area's narrowest), the track else."""
    if b.kind in ("plane", "track"):
        return B.draw["bone"] or B.rules["track"]
    return B.track


def bone_fx(B, name, s):
    """Issue 226: the pad-layer edges a dog-bone from ball `name` to the line site s crosses (no other track passes
    them) and the pad-layer nodes it passes nearer than a track's centre keeps from it (closed): a midpoint's 0.727 mm
    diagonal bone crosses the strip between its ball and the empty position beside it and passes 0.145 mm from the
    flank site there. -> (edges, nodes). A centre site: data.empty_cross alone (as issue 206)."""
    if not s[2]:
        return [empty_cross(B, name, s)], []
    cache = B.__dict__.setdefault("_bone_fx", {})
    if (name, s) in cache:
        return cache[name, s]
    b = B.balls[name]
    A, Z = B.xy(b.c, b.r), B.via_xy(s)
    near = bone_width(B, b) / 2 + B.rules["clearance"] + B.track / 2
    edges, nodes = [], []
    for e in B.edges(B.pad_layer):
        pa, pb = B.site_xy(*e[0]), B.site_xy(*e[1])
        if max(pa[0], pb[0]) < min(A[0], Z[0]) - B.px or min(pa[0], pb[0]) > max(A[0], Z[0]) + B.px or \
                max(pa[1], pb[1]) < min(A[1], Z[1]) - B.py or min(pa[1], pb[1]) > max(A[1], Z[1]) + B.py:
            continue
        hit = _seg_x(A, Z, pa, pb)
        if hit is not None and hit[0] < 1 - 1e-6:
            edges.append(e)
    for i in range(min(b.c, int(s[0])) - 1, max(b.c, int(s[0])) + 3):
        for j in range(min(b.r, int(s[1])) - 1, max(b.r, int(s[1])) + 3):
            if not (0 <= i <= B.ncol and 0 <= j <= B.nrow):
                continue
            q = B.site_xy(i, j)
            dx, dy = Z[0] - A[0], Z[1] - A[1]
            t = max(0.0, min(1.0, ((q[0] - A[0]) * dx + (q[1] - A[1]) * dy) / (dx * dx + dy * dy)))
            if math.hypot(q[0] - A[0] - t * dx, q[1] - A[1] - t * dy) < near - 1e-9:
                nodes.append((i, j))
    cache[name, s] = (sorted(edges), sorted(nodes))
    return cache[name, s]


def pair_adjacent(B, s):
    """Issue 222 / 226: the via sites a pair's other via may take beside site s: a field site's four orthogonal
    neighbours; a corridor's line site the next line site of its kind one pitch along the line (two centres, or two
    midpoints, 0.65 mm apart at 0.65 mm: EVB1's PCIE20_REFCLK)."""
    if len(s) == 2:
        return [(s[0] + d0, s[1] + d1) for d0, d1 in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    line = getattr(B, "line_sites", ())
    if s not in line:
        return []
    steps = ((1, 0), (-1, 0), (0, 1), (0, -1)) if not s[2] else (((1, 0), (-1, 0)) if s[2] == 1 else ((0, 1), (0, -1)))
    return [q for q in ((s[0] + d0, s[1] + d1, s[2]) for d0, d1 in steps) if q in line]


def pair_steps(B, L, s, J, late=True):
    """Issue 228: the steps a pair's track may run alone from a via at site s on layer L (not the pad layer): [pairs]
    join's J, one more from an empty position's centre. A field site's track starts at one of its four corner lattice
    points (half a diagonal from the via), so two adjacent field sites share two of them; a centre's via stands on its
    own lattice point, the only one it starts from, and two adjacent centres share none: one track needs a step more to
    reach a node beside the other (the official board's PCIE20_REFCLK on the W line). Only for a `late` pair (late:
    its class's; its alone length is free): on the RK3568 copy a dp100 pair (MIPI_DSI_TX1_D3) on two centres of
    column 13 was drawn with bends that do not fit and 0.03 mm into another pair's track (K286)."""
    if s is None or L == B.pad_layer or not late:
        return J
    s = tuple(s)
    return J + 1 if len(s) == 3 and not s[2] and s in getattr(B, "empty_sites", ()) else J


def corridor_record(B, vias, ports=None):
    """Issue 226: the corridors with the vias of an assignment ({site: net}): per corridor its via rows (side, line,
    other side: the vias in each), the vias, the room by corridor_room per position (the other layers, vias alone) and
    its sum; and the totals. ports: unused."""
    out, tot = [], {"corridors": len(getattr(B, "corridors", ())), "vias": 0, "room": 0, "two_rows": 0, "line_vias": 0}
    for k in getattr(B, "corridors", ()):
        sides = [[s for s in k["flank"][0] if s in vias], [s for s in k["flank"][1] if s in vias]]
        line = [s for s in k["centres"] + k["mids"] if s in vias]
        per = []
        for p in k["pos"]:
            n_ = any(s in vias for s in p["sides"][0])
            s_ = any(s in vias for s in p["sides"][1])
            l_ = any(s in vias for s in p["line"])
            per.append(corridor_room(B, k["dir"], n_, l_, s_))
        rows = sum(1 for x in (sides[0], line, sides[1]) if x)
        rec = {"name": k["name"], "dir": k["dir"], "positions": len(k["cells"]), "rows": rows,
               "vias": {"side0": len(sides[0]), "line": len(line), "side1": len(sides[1])},
               "line_sites": [list(s) for s in line], "room": per, "room_sum": sum(per)}
        out.append(rec)
        tot["vias"] += len(sides[0]) + len(line) + len(sides[1])
        tot["line_vias"] += len(line)
        tot["room"] += sum(per)
        tot["two_rows"] += int(bool(sides[0]) and bool(sides[1]))
    return out, tot


def ball_joins(B):
    """Issue 188: the joins on one via a small supplies' entry with join = "ball" allows: two balls of one net, both of
    such entries, neighbours (straight or diagonal) with a corner site in common. -> [(lead, joiner, site)] (the lead
    the one above or left; each common site once)."""
    out = []
    for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        b = B.balls[name]
        if b.kind != "track" or not b.small or b.join != "ball":
            continue
        for q in ((c + 1, r), (c - 1, r + 1), (c, r + 1), (c + 1, r + 1)):
            o = B.balls.get(B.at.get(q))
            if o is None or o.kind != "track" or not o.small or o.net != b.net or o.join != "ball":
                continue
            for s in b.sites:
                if len(s) == 2 and s in o.sites:
                    out.append((name, o.name, tuple(s)))
    return out


def tie_joins(B):
    """Issue 252, [solve] join_tie: the two balls of one small supply that its entry joins (join = "ball" or "via") and
    that are orthogonal neighbours may each keep a via of their own, tied on the pad layer by a track from pad to pad
    (the official boards' V17 + V18, U20 + U21, R20 + R21: two vias, both on the two balls' copper on the top layer, one
    track out on an inner layer). Diagonal neighbours are left out (their tie would pass the via site they share: a
    join on one via there is the "ball" join). -> [(ball, ball, strip, sides)]: the first ball the one above or left,
    the pad-layer strip the tie crosses (B.tie_strip) and its two ends, the via sites at the tie's sides (no via of
    another net there: their copper comes nearer the tie than the clearance at the official pitches)."""
    out = []
    for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        b = B.balls[name]
        if b.kind != "track" or not b.small or b.join not in ("ball", "via"):
            continue
        for q in ((c + 1, r), (c, r + 1)):
            o = B.balls.get(B.at.get(q))
            if o is None or o.kind != "track" or not o.small or o.net != b.net or o.join not in ("ball", "via"):
                continue
            e = B.tie_strip((c, r), q)
            out.append((name, o.name, e, tuple(e)))
    return out


def _block_edges(B):
    """Issue 196 follow-up: B.block_edges {layer: {(a, b)}}, the lattice edges of each block's layer that lie in the
    block or nearer to its edge than a track's room (half the track, the clearance and the lane a track may stand off
    its edge's line, as caps.py closes the capacitors' layer for a pad block): no track of another net there (the
    block's own net leaves by its plane). A ball of another net pinned to that layer whose via sites lie within two
    pitches of a block gets one way out through it (issue 213; was: the whole block left open): the fewest closed edges
    from the nodes its sites feed to the field's edge (then the fewest edges) are opened, its rim end too; the pin wins,
    listed in B.block_open {(net, layer): [balls]}. B.block_rims {layer: {rim nodes}}: the ends beyond the field's edge that lie in a block or
    as near to it, no track ends there (a via at the field's edge feeds such a node straight, without an edge)."""
    B.block_edges, B.block_open, B.block_rims = {}, {}, {}
    if not getattr(B, "regions", None):
        return
    clr, tr = B.rules["clearance"], B.track
    pitch = min(B.px, B.py)
    keep = clr + tr / 2 + max(0.0, pitch / 2 - tr / 2 - clr / 2)
    for (net, L), reg in sorted(B.regions.items()):
        x0, y0, x1, y1 = reg.box
        m = 2 * pitch
        pinned = sorted((n for n, b in B.balls.items() if b.net != net and b.pin and b.pin.get("layer") == L
                         and any(x0 - m <= B.via_xy(s)[0] <= x1 + m and y0 - m <= B.via_xy(s)[1] <= y1 + m for s in b.corners())),
                        key=_ref_key)
        pos = B.site_xy if L == B.pad_layer else B.xy
        got = B.block_edges.setdefault(L, set())
        for a, b in B.edges(L):
            pa, pb = pos(*a), pos(*b)
            if max(pa[0], pb[0]) < x0 - keep - pitch or min(pa[0], pb[0]) > x1 + keep + pitch \
                    or max(pa[1], pb[1]) < y0 - keep - pitch or min(pa[1], pb[1]) > y1 + keep + pitch:
                continue
            if reg._in(pa, 0.0) or reg._in(pb, 0.0) or reg.clear_seg(pa, pb) < keep - 1e-9:
                got.add((a, b))
        rims = B.block_rims.setdefault(L, set())
        for n in B.nodes(L):
            if B.rim_sides(L, n):
                p = pos(*n)
                if reg._in(p, 0.0) or -reg.clear(p) < keep - 1e-9:
                    rims.add(n)
        if pinned:                                           # issue 213: one way for each pinned ball
            B.block_open[net, L] = pinned
            for n in pinned:
                _open_way(B, L, B.balls[n], got, rims)


def _open_way(B, L, b, closed, rims):
    """Issue 213: from the nodes b's via sites feed on layer L to the nearest rim node, the way with the fewest closed
    edges (then the fewest edges; 0-1 weights as 1000 / 1); its closed edges and rim end are opened (removed from
    closed / rims)."""
    import heapq
    adj = collections.defaultdict(list)
    for a, c in B.edges(L):
        adj[a].append((c, (a, c)))
        adj[c].append((a, (a, c)))
    start = {q for s in b.sites for q in (B.feed(L, s) if L != B.pad_layer else [s])}
    dist, prev, heap = {}, {}, []
    for q in sorted(start):
        dist[q] = 0
        heapq.heappush(heap, (0, q))
    end = None
    while heap:
        d, q = heapq.heappop(heap)
        if d > dist.get(q, 1e18):
            continue
        if B.rim_sides(L, q) and q not in start:
            end = q
            break
        for r, e in adj[q]:
            nd = d + (1000 if e in closed else 1)
            if nd < dist.get(r, 1e18):
                dist[r], prev[r] = nd, (q, e)
                heapq.heappush(heap, (nd, r))
    q = end
    while q is not None and q in prev:
        closed.discard(prev[q][1])
        q = prev[q][0]
    if end is not None:
        rims.discard(end)


def join_in_block(B, s1, s2, L, net, w):
    """Issue 213 (K221): a join between the vias at s1 and s2 on layer L (half its width w plus the clearance each side)
    reaches into another net's block on that layer; such a join is not offered (model.py)."""
    a, b = B.via_xy(s1), B.via_xy(s2)
    keep = w / 2 + B.rules["clearance"]
    for (bnet, lay), reg in (getattr(B, "regions", None) or {}).items():
        if lay == L and bnet != net and (reg._in(a, 0.0) or reg._in(b, 0.0) or reg.clear_seg(a, b) < keep - 1e-9):
            return True
    return False


def _caps_table(fan_path, t):
    """fan.toml [caps] (issue 76) with its defaults, checked."""
    if not isinstance(t, dict) or set(t) - set(CAPS):
        raise FanError("%s: [caps] takes %s" % (fan_path, ", ".join(CAPS)))
    d = dict(CAPS, **t)
    num = lambda v: not isinstance(v, bool) and isinstance(v, (int, float))
    if isinstance(d["stub_max"], dict):                      # issue 229: { rail = 0.8, ground = 1.3 }, each its own
        sm = d["stub_max"]
        if set(sm) != {"rail", "ground"} or not all(num(v) and v > 0 for v in sm.values()):
            raise FanError("%s: [caps] stub_max = %r (mm > 0, or { rail = mm, ground = mm })" % (fan_path, sm))
        d["stub_max"], d["_stub_ground"] = float(sm["rail"]), float(sm["ground"])
    for k in ("stub_max", "stub_width"):
        if not num(d[k]) or d[k] <= 0:
            raise FanError("%s: [caps] %s = %r (mm > 0)" % (fan_path, k, d[k]))
        d[k] = float(d[k])
    if not isinstance(d["in_pad"], bool):
        raise FanError("%s: [caps] in_pad = %r (true or false)" % (fan_path, d["in_pad"]))
    angle_list = lambda v: isinstance(v, list) and v and all(num(a) and not a % 45 for a in v)
    if isinstance(d["angles"], dict):                        # issue 186: per package, { default = [..], "0201" = [..] }
        if not d["angles"] or any(not isinstance(k, str) or not k or not angle_list(v) for k, v in d["angles"].items()):
            raise FanError("%s: [caps] angles = %r (a list of multiples of 45 degrees, or { default = [..], \"<package>\" = [..] })" % (
                fan_path, d["angles"]))
        d["angles"] = {k: sorted({int(a) % 180 for a in v}) for k, v in d["angles"].items()}
    else:
        if not angle_list(d["angles"]):
            raise FanError("%s: [caps] angles = %r (multiples of 45 degrees)" % (fan_path, d["angles"]))
        d["angles"] = sorted({int(a) % 180 for a in d["angles"]})
    pv = d["per_via"]
    if not isinstance(pv, dict) or set(pv) - {"rail", "ground"} or any(not isinstance(v, int) or isinstance(v, bool) or v < 1 for v in pv.values()):
        raise FanError("%s: [caps] per_via = %r ({ rail = n, ground = n }, n >= 1)" % (fan_path, pv))
    d["per_via"] = dict(CAPS["per_via"], **pv)
    pf = d["per_via_free"]                                   # issue 186
    if pf is None:
        d["per_via_free"] = dict(d["per_via"])
    elif not isinstance(pf, dict) or set(pf) - {"rail", "ground"} or any(
            not isinstance(v, int) or isinstance(v, bool) or v < 1 or v > d["per_via"][k] for k, v in pf.items()):
        raise FanError("%s: [caps] per_via_free = %r ({ rail = n, ground = n }, 1 <= n <= per_via)" % (fan_path, pf))
    else:
        d["per_via_free"] = dict(d["per_via"], **pf)
    for k in ("signal_rings", "rounds"):
        if not isinstance(d[k], int) or isinstance(d[k], bool) or d[k] < 0:
            raise FanError("%s: [caps] %s = %r (an integer >= 0)" % (fan_path, k, d[k]))
    pr = d["prune"]                                          # issue 186
    if not isinstance(pr, dict) or set(pr) - set(CAPS["prune"]) or any(not isinstance(v, int) or isinstance(v, bool) or v < 0 for v in pr.values()):
        raise FanError("%s: [caps] prune = %r ({ pair = n, rail = n, ground = n }, n >= 0, 0 = keep all)" % (fan_path, pr))
    d["prune"] = dict(CAPS["prune"], **pr)
    mm_ok = lambda v: not isinstance(v, bool) and isinstance(v, (int, float)) and v > 0
    if isinstance(d["gap"], dict):                           # issue 216: per package, { default = 0.15, "0603" = 0.18 }
        if "default" not in d["gap"] or any(not isinstance(k, str) or not k or not mm_ok(v) for k, v in d["gap"].items()):
            raise FanError("%s: [caps] gap = %r (mm > 0, or { default = mm, \"<package>\" = mm })" % (fan_path, d["gap"]))
        d["gap"] = {k: float(v) for k, v in d["gap"].items()}
    for k in ("gap", "clear"):                               # issue 186, third round
        if k == "gap" and isinstance(d[k], dict):
            continue
        if d[k] is not None and not mm_ok(d[k]):
            raise FanError("%s: [caps] %s = %r (mm > 0)" % (fan_path, k, d[k]))
        if d[k] is not None:
            d[k] = float(d[k])
    wt = d["weight"]                                         # issue 216
    if wt is not None and (not isinstance(wt, dict) or not wt or any(not isinstance(k, str) or not k or not mm_ok(v) for k, v in wt.items())):
        raise FanError("%s: [caps] weight = %r ({ \"<package>\" = n > 0, default = n }; keys as in angles)" % (fan_path, wt))
    if wt is not None:
        d["weight"] = {k: float(v) for k, v in wt.items()}
    dg = d["diagonal"]                                       # issue 220
    if dg is not None:
        if not isinstance(dg, dict) or set(dg) != {"angles", "packages"} or not angle_list(dg["angles"]) \
                or any(int(a) % 90 == 0 for a in dg["angles"]) or not isinstance(dg["packages"], list) or not dg["packages"] \
                or any(not isinstance(k, str) or not k for k in dg["packages"]):
            raise FanError("%s: [caps] diagonal = %r ({ angles = [45, 135], packages = [\"0201\", \"0402\"] }: turns of 45 "
                           "degrees not on the axes, footprint keys as in angles)" % (fan_path, dg))
        if any(pkg_keys({k: 1}, "x:RK_0603") or k == "0603" for k in dg["packages"]):
            raise FanError("%s: [caps] diagonal: packages %r name an 0603 (an 0603 is never turned by 45 degrees)" % (
                fan_path, dg["packages"]))
        d["diagonal"] = {"angles": sorted({int(a) % 180 for a in dg["angles"]}), "packages": list(dg["packages"])}
    if d["part_gap"] is not None:                            # issue 229
        if not mm_ok(d["part_gap"]):
            raise FanError("%s: [caps] part_gap = %r (mm > 0)" % (fan_path, d["part_gap"]))
        d["part_gap"] = float(d["part_gap"])
        if d["gap"] is None:                                 # the pads' envelope as the body (issue 186's third round)
            d["gap"] = d["part_gap"]
        # issue 232: the pads' reach (pad edge to via edge) instead of the stub enumeration; stub_max an alias of
        # reach_supply (a table { rail, ground } of both), with a notice
        for k in ("reach_supply", "reach_ground", "nudge"):
            if d[k] is not None and (not num(d[k]) or d[k] < 0 or (k != "nudge" and d[k] == 0)):
                raise FanError("%s: [caps] %s = %r (mm %s)" % (fan_path, k, d[k], ">= 0" if k == "nudge" else "> 0"))
            if d[k] is not None:
                d[k] = float(d[k])
        if "stub_max" in t:
            if d["reach_supply"] is None:
                d["reach_supply"] = d["stub_max"]
            if d["reach_ground"] is None and d.get("_stub_ground"):
                d["reach_ground"] = d["_stub_ground"]
            d["_notice"] = "[caps] stub_max is read as reach_supply%s with part_gap (issue 232)" % (
                " / reach_ground" if d.get("_stub_ground") else "")
        if d["reach_supply"] is None:
            d["reach_supply"] = 0.8
        if d["reach_ground"] is None:
            d["reach_ground"] = 1.3
        d["stub_max"], d["_stub_ground"] = d["reach_supply"], d["reach_ground"]     # (`within`'s default)
        d["_stub_pad"] = "stub_width" not in t                # the pad's narrow side, at most stub_width
        if d["_stub_pad"]:
            d["stub_width"] = PART_STUB_W
    for k in ("grounds_max", "rounds_max"):                   # issue 232
        if d[k] is not None and (not isinstance(d[k], int) or isinstance(d[k], bool) or d[k] < 1):
            raise FanError("%s: [caps] %s = %r (an integer >= 1)" % (fan_path, k, d[k]))
    if not isinstance(d["diagonal_sites"], bool):            # issue 232
        raise FanError("%s: [caps] diagonal_sites = %r (true or false)" % (fan_path, d["diagonal_sites"]))
    if isinstance(d["order"], dict):                         # issue 252: the supply reach's weight per package
        if not d["order"] or any(not isinstance(k, str) or not k or not mm_ok(v) for k, v in d["order"].items()):
            raise FanError("%s: [caps] order = %r ({ \"<package>\" = weight > 0 }: the supply reach's weight per package, "
                           "the dearest nearest its via; keys as in angles)" % (fan_path, d["order"]))
        d["order"] = {k: float(v) for k, v in d["order"].items()}
    elif d["order"] != "size":                               # issue 232 round 3
        raise FanError("%s: [caps] order = %r (\"size\" or a table per package)" % (fan_path, d["order"]))
    if not num(d["crt_margin"]) or d["crt_margin"] < 0:
        raise FanError("%s: [caps] crt_margin = %r (mm >= 0)" % (fan_path, d["crt_margin"]))
    if not num(d["backoff_radius"]) or d["backoff_radius"] <= 0:
        raise FanError("%s: [caps] backoff_radius = %r (ball pitches > 0)" % (fan_path, d["backoff_radius"]))
    if d["spacing"] not in ("body", "courtyard"):             # issue 232 round 3
        raise FanError("%s: [caps] spacing = %r (\"body\" or \"courtyard\")" % (fan_path, d["spacing"]))
    if not num(d["body_gap"]) or d["body_gap"] < 0:
        raise FanError("%s: [caps] body_gap = %r (mm >= 0)" % (fan_path, d["body_gap"]))
    d["body_gap"] = float(d["body_gap"])
    if d["body"] is not None:
        if not isinstance(d["body"], dict) or not d["body"] or any(not isinstance(k, str) or not isinstance(v, list) or len(v) != 2
                                                                   or not all(num(x) and x > 0 for x in v) for k, v in d["body"].items()):
            raise FanError("%s: [caps] body = %r ({ \"<package>\" = [length, width] } mm, keys as in angles)" % (fan_path, d["body"]))
        d["body"] = {k: (float(v[0]), float(v[1])) for k, v in d["body"].items()}
    wts = d["weights"]
    if wts is not None and (not isinstance(wts, dict) or set(wts) - {"supply", "ground", "diag", "diag_off"} or not all(num(v) and v >= 0 for v in wts.values())):
        raise FanError("%s: [caps] weights = %r ({ supply = n, ground = n, diag = n, diag_off = n }, n >= 0)" % (fan_path, wts))
    if d["prune_by"] not in (None, "combo"):                 # issue 252
        raise FanError("%s: [caps] prune_by = %r (\"combo\": every supply site x ground site x orientation first, or "
                       "absent)" % (fan_path, d["prune_by"]))
    if d["per_part"] is not None and (not isinstance(d["per_part"], int) or isinstance(d["per_part"], bool) or d["per_part"] < 1
                                      or d["prune_by"] != "combo"):
        raise FanError("%s: [caps] per_part = %r (an integer >= 1, with prune_by = \"combo\")" % (fan_path, d["per_part"]))
    for k_ in ("corner_rows", "one_more"):                   # issue 252
        if not isinstance(d[k_], bool):
            raise FanError("%s: [caps] %s = %r (true or false)" % (fan_path, k_, d[k_]))
    if not isinstance(d["more_vias"], bool):                 # issue 252 (more vias)
        raise FanError("%s: [caps] more_vias = %r (true or false)" % (fan_path, d["more_vias"]))
    if d["large"] is not None:
        lg = d["large"]
        if not isinstance(lg, dict) or set(lg) != {"from", "reach"} or not num(lg["reach"]) or lg["reach"] <= 0 or \
                farads(lg["from"]) is None or not d["more_vias"]:
            raise FanError("%s: [caps] large = %r ({ from = \"4.7u\", reach = mm > 0 }, with more_vias)" % (fan_path, lg))
        d["large"] = {"from": farads(lg["from"]), "reach": float(lg["reach"])}
    if d["cands_max"] is not None and (not isinstance(d["cands_max"], int) or isinstance(d["cands_max"], bool) or d["cands_max"] < 1):
        raise FanError("%s: [caps] cands_max = %r (an integer >= 1)" % (fan_path, d["cands_max"]))
    if d["far"] is not None:                                 # issue 229
        if not isinstance(d["far"], dict) or not d["far"] or any(not isinstance(k, str) or not k or not mm_ok(v) for k, v in d["far"].items()):
            raise FanError("%s: [caps] far = %r ({ \"<package>\" = n > 0, default = n }; keys as in angles)" % (fan_path, d["far"]))
        d["far"] = {k: float(v) for k, v in d["far"].items()}
    if not isinstance(d["pair"], bool):                      # issue 216
        raise FanError("%s: [caps] pair = %r (true or false)" % (fan_path, d["pair"]))
    if d["pair"] and (d["gap"] is None or d["per_via"]["ground"] < 2):
        raise FanError("%s: [caps] pair = true needs gap (the pads' copper apart) and per_via ground >= 2 (two pads on one "
                       "ground via)" % fan_path)
    if d["rings"] not in ("cost", "ban"):
        raise FanError("%s: [caps] rings = %r (\"cost\" or \"ban\")" % (fan_path, d["rings"]))
    if not isinstance(d["culprits"], int) or isinstance(d["culprits"], bool) or d["culprits"] < 1:
        raise FanError("%s: [caps] culprits = %r (an integer >= 1)" % (fan_path, d["culprits"]))
    d["_written"] = sorted(t)
    return d


def caps_values(P):
    """Issue 76 / 186: the product's [caps] values: the issue-76 keys always, the issue-186 ones only when written (a
    fan.toml without them gives the same bytes as before)."""
    return {k: v for k, v in P.caps.items() if not k.startswith("_") and (k not in CAPS_186 or k in P.caps["_written"])}


# Issue 245, [solve] limit = "nodes": per solve class (model.Lp's cls, ".step" for a step of it) the nodes per second of
# its time limit: a solve stops after round(rate x limit) branch-and-bound nodes (HiGHS node_limit; at least 1, rate 0:
# not solved). Calibrated on the RK3568 copy (issue 245: the seconds run S0, full_T with least_at_limit = "use", then
# one correction from the first nodes run N1): the nodes a class reached at its time limit over that limit (parts.lns
# 407 / 1109 / 5726 nodes at 30 s, the median; least.square 135 at 142 s, 451 at 114 s; window 810 nodes in 185 s);
# 0 for a class whose root (HiGHS counts no node there and does not stop in it at a node limit) can outlast every
# safety: parts.count (root 268 s of its 90), parts.cost (more than 322 s) and least (the whole cost solve: root 300 s
# to more than 2160 s, N1) end without a solution, as they mostly did at their seconds (least: then the squares); a
# class that ended before its limit (most end in the root at node 1) the rate it branched at (cost 504 nodes in 42 s;
# room 30 in 53 s, N1), else that of the like model (the placing model's steps as parts.lns, the counts and the paths
# as cost, the low-priority models as least.square); low 0.5 (its 60 s solves stopped in the root with a solution, the
# others end at node 1). Round 3 (issue 243's three levels): level 1's solves are classes of their own ("l1." and the
# class, data.CLS_PREFIX); l1.cost 0: its model (56636 variables) spends about 415 s in the root on the RK3568 copy
# (first solution at 348 s, first node at about 415 s; 73 nodes 682 s, proven at node 314 in 1592 s) against its 360 s,
# so no node limit stops it near its seconds; with the seconds its solution at the limit was not kept (the count
# stood, TB2), as now. A rate scaled by the model's size was tried (round 3, run N7) and dropped: it did not stop the
# root either, and no other class showed the problem (each class's models are of one size or branch alike)
NODE_RATE = {"place": 37.0, "parts": 37.0, "parts.supply": 37.0, "parts.packed": 37.0, "parts.count": 0.0,
             "parts.warm": 37.0, "parts.lns": 37.0, "parts.cost": 0.0, "parts.window": 37.0, "parts.quick": 37.0,
             "count": 12.0, "cost": 12.0, "low": 0.5, "low.check": 0.5, "room": 0.6, "least": 0.0,
             "least.square": 1.0, "least.ties": 1.0, "small": 12.0, "guided": 12.0, "route": 12.0,
             "route.why": 12.0, "window": 4.4, "window.diagnose": 4.4, "other": 12.0,
             "parts.lanes": 37.0, "parts.lanes.whole": 0.0, "parts.lanes.refill": 37.0,     # issue 249 (lanes = "choose")
             "l1.cost": 12.0}
# issue 299: "l1.cost" is no longer 0 (not solved): level 1 is now the high-priority signals' complete solve, frozen
# for everything after it, so its solve with the costs (the units, the vias' costs) is the one that counts; it has
# the "cost" rate, listed so that [solve] node_rate may set it (the RK3568 copy's U1: root about 415 s, proven at node 314 in 1592 s, within the 6 x 360 s safety)
VCLOCK = [0.0]        # issue 245 (model._VT): the virtual clock, one per worker process
SAFETY_HITS = []      # ... the solves the time safety stopped (model.main lists them per BGA)
SOLVE_DUMPS = [0]     # ... FANOUT_SOLVE_DUMP's counter
NODE_SAFETY = 6.0     # issue 245: with limit = "nodes" the time limit is this many times the seconds a solve had (a safety),
NODE_SAFETY_MIN = 300.0   # ... and at least this many seconds (HiGHS's root does not stop at a node limit: K339)
# Issue 245: per solve class the mean seconds of its solves that ended before their limit on the RK3568 copy (the
# calibration run S0): what such a solve costs on the virtual clock (model.Lp._charge); not data (only the budgets read
# it). least: none ended early there
NODE_SECS = {"place": 0.6, "parts": 1.7, "parts.supply": 0.6, "parts.packed": 0.6, "parts.lns": 1.7, "parts.quick": 0.8,
             "parts.window": 6.6, "count": 2.9, "cost": 24.3, "low": 66.3, "low.check": 28.6, "room": 38.8, "least": 360.0,
             "least.square": 20.0, "least.ties": 11.9, "small": 2.9, "guided": 2.9, "route": 1.1, "route.why": 0.6,
             "window": 19.9, "other": 1.0, "parts.lanes": 16.9, "parts.lanes.refill": 1.7}     # parts.lanes: G3, issue 249 (60 solves, 1014 s)


def node_secs(cls):
    """Issue 245: NODE_SECS of a class, else its parent's, else "other"'s (a level-1 class as its class)."""
    k = cls[3:] if cls.startswith("l1.") else cls
    while k not in NODE_SECS and "." in k:
        k = k.rsplit(".", 1)[0]
    return float(NODE_SECS.get(k, NODE_SECS["other"]))


CLS_PREFIX = [""]     # issue 245 round 3: "l1." while issue 243's level 1 solves (model._level_one): its own classes


def node_rate(P, cls):
    """Issue 245: the nodes per second of a solve class: [solve] node_rate's, else NODE_RATE's; a class not listed takes
    its parent's (the name before the last dot), else "other"; a level-1 class ("l1.") not listed is its class's without
    the prefix."""
    over = P.solve.get("node_rate") or {}
    if cls.startswith("l1.") and cls not in over and cls not in NODE_RATE:
        cls = cls[3:]
    k = cls
    while True:
        if k in over:
            return float(over[k])
        if k in NODE_RATE:
            return float(NODE_RATE[k])
        if "." not in k:
            return float(over.get("other", NODE_RATE["other"]))
        k = k.rsplit(".", 1)[0]


def cap_time(P, limit):
    """Issue 186: the seconds of the capacitors' placing model: [solve] cap_time, else CAP_TIME at most `limit`."""
    return float(P.solve["cap_time"]) if P.solve["cap_time"] is not None else min(limit, CAP_TIME)


def cap_angles(P, lib):
    """Issue 186: the turns tried for a footprint (data.py [caps] angles): the list, or with a table the entry whose key
    names the footprint (the name after the library's ':'): a key with * ? [ is a pattern of the name (fnmatch), any
    other key a word of it (between characters that are not letters or digits: "0201" names RK_0201 and
    C_0201_0603Metric, not the latter's "0603"); none: `default`, else [caps]'s own default. Two keys naming one
    footprint: FanError."""
    a = P.caps["angles"]
    if not isinstance(a, dict):
        return a
    hit = pkg_keys(a, lib)
    if len(hit) > 1:
        raise FanError("%s: [caps] angles: footprint %s is named by %s (one key per footprint)" % (P.fan_path, lib, " and ".join(sorted(hit))))
    if hit:
        return a[hit[0]]
    return a.get("default", CAPS["angles"])


def cap_diag(P, lib):
    """Issue 220: the turns [caps] diagonal adds for a footprint (those its angles do not have already): none without
    diagonal, for a footprint none of its packages names, or for an 0603 (never diagonal)."""
    dg = P.caps.get("diagonal")
    if not dg or not pkg_keys({k: 1 for k in dg["packages"]}, lib) or pkg_keys({"0603": 1}, lib):
        return []
    have = set(cap_angles(P, lib))
    return [a for a in dg["angles"] if a not in have]


def pkg_keys(table, lib):
    """Issue 186 / 216: the keys of a per-package table ([caps] angles, gap) that name the footprint `lib` (cap_angles)."""
    name = str(lib or "").split(":")[-1]
    hit = []
    for k in table:
        if k == "default":
            continue
        if any(ch in k for ch in "*?["):
            ok = fnmatch.fnmatchcase(name, k)
        else:
            ok = re.search(r"(?<![0-9A-Za-z])%s(?![0-9A-Za-z])" % re.escape(k), name) is not None
        if ok:
            hit.append(k)
    return hit


def gap_of(gap, lib):
    """Issue 216: a footprint's [caps] gap (mm; None without gap): the number, or the table's entry that names it (the
    largest of several), else its default. Two parts stand the larger of their two gaps apart."""
    if not isinstance(gap, dict):
        return gap
    hit = pkg_keys(gap, lib)
    return max(gap[k] for k in hit) if hit else gap["default"]


def far_of(P, lib):
    """Issue 229: a footprint's factor on [cost] cap_far ([caps] far, keys as in angles; 1 without it): the smallest
    package nearest its ball (order by package, never by value)."""
    ft = P.caps.get("far")
    if not ft:
        return 1.0
    hit = pkg_keys(ft, lib)
    return max(ft[k] for k in hit) if hit else ft.get("default", 1.0)


def weight_of(P, lib):
    """Issue 216: a footprint's weight in the placing model's count ([caps] weight; 1 without it): the entry that names
    it (the largest of several), else `default`, else 1."""
    wt = P.caps.get("weight")
    if not wt:
        return 1.0
    hit = pkg_keys(wt, lib)
    return max(wt[k] for k in hit) if hit else wt.get("default", 1.0)


def gap_min(gap):
    """Issue 216: the smallest gap of [caps] gap (the number itself; None without gap)."""
    return min(gap.values()) if isinstance(gap, dict) else gap


def _cap_parts(P, geo):
    """Issue 76: the parts each [[bga.<ref>.cap]] entry names, from the geometry's `parts` (planning.bga_dump): per
    part its footprint, its two pads (one on ground, the other its supply: the rail) in the footprint's own frame (top
    side, rotation 0) and its courtyard. B.cap_parts: one record per part, in entry order then by reference. A pattern that
    finds no part, a part named twice, a part that is not two pads with one on ground, a footprint without pads or
    courtyard in the geometry: FanError naming the part. Issue 229: a part with no pad on ground whose one pad is on a
    plane net of the BGA (C25: DDR_VREFOUT - VCC_DDR) returns there: that pad takes the ground pad's part ("ret": true,
    the "gnd" net that plane net). Also B.cap_fixed: the courtyards of the other parts on the
    capacitors' side (BGA-centre mm), which no capacitor may meet."""
    if not any(B.cap_entries for B in P.bgas.values()):
        return
    parts = geo.get("parts")
    if not isinstance(parts, dict):
        raise FanError("%s: no `parts` in the geometry (planning.bga_dump writes them since issue 76): run it again" % P.geo_path)
    named = {}
    for ref_b, B in P.bgas.items():
        for k, ce in enumerate(B.cap_entries):
            for pat in ce["refs"]:
                hit = sorted((r for r in parts if fnmatch.fnmatchcase(r, pat)), key=_ref_key)
                if not hit:
                    raise FanError("%s [bga.%s] cap %d: refs %s: no such part on the board" % (os.path.basename(P.fan_path), ref_b, k + 1, pat))
                for r in hit:
                    if r in named and named[r] != (ref_b, k):
                        raise FanError("%s: part %s is named by two [[cap]] entries (%s cap %d, %s cap %d)" % (
                            os.path.basename(P.fan_path), r, named[r][0], named[r][1] + 1, ref_b, k + 1))
                    named[r] = (ref_b, k)
    for ref_b, B in P.bgas.items():
        side = "B" if B.pad_layer == P.all_layers[0] else "F"
        nets = {b.net for b in B.balls.values() if b.net}
        for r, (rb, k) in sorted(named.items(), key=lambda kv: (kv[1][1], _ref_key(kv[0]))):
            if rb != ref_b:
                continue
            p = parts[r]
            pads = [q for q in (p.get("pads") or []) if q.get("net")]
            if len(p.get("pads") or []) != 2 or len(pads) != 2:
                raise FanError("%s: capacitor %s: two pads with a net each needed (the geometry has %d, %d with a net)" % (
                    P.fan_path, r, len(p.get("pads") or []), len(pads)))
            if not p.get("courtyard") or len(p["courtyard"]) < 3:
                raise FanError("%s: capacitor %s: its footprint %s has no courtyard in the geometry" % (P.fan_path, r, p.get("lib")))
            g = [q for q in pads if q["net"] == P.ground]
            ret = False
            if not g:                                        # issue 229: no pad on ground (C25: DDR_VREFOUT - VCC_DDR):
                planes = {b.net for b in B.balls.values() if b.kind == "plane" and b.net}     # the pad on a plane net of
                g = [q for q in pads if q["net"] in planes]  # the BGA returns there (it takes the ground pad's part)
                ret = len(g) == 1
                g = g if ret else []
            if len(g) != 1:
                raise FanError("%s: capacitor %s: %s (one pad on ground %s, the other on its supply)" % (
                    P.fan_path, r, "neither pad is on ground (%s, %s)" % (pads[0]["net"], pads[1]["net"]) if not g
                    else "both pads are on ground", P.ground))
            rail = next(q for q in pads if q is not g[0])
            for q in (rail, g[0]):
                if q["net"] not in nets:
                    raise FanError("%s: capacitor %s: no ball of %s carries %s" % (P.fan_path, r, ref_b, q["net"]))
            pad = lambda q: {"num": str(q["num"]), "net": q["net"], "pos": [float(v) for v in q["pos"]],
                             "size": [float(v) for v in q["size"]], "angle": float(q.get("angle", 0.0)),
                             "rr": float(q.get("rr", 0.0))}
            ce = B.cap_entries[k]
            B.cap_parts.append({"ref": r, "entry": k, "lib": p.get("lib"), "rail": rail["net"], "gnd": g[0]["net"],
                           "pads": {"rail": pad(rail), "gnd": pad(g[0])}, "court": [[float(x), float(y)] for x, y in p["courtyard"]],
                           "balls": ce["balls"], "within": ce["within"], "was": {"side": p.get("side"), "pos": p.get("pos"), "rot": p.get("rot")}})
            if ce["signal"]:                                 # issue 186: may stand on its net's signal balls' vias
                B.cap_parts[-1]["signal"] = True
            if ret:                                          # issue 229: its return pad on a plane net, not ground
                B.cap_parts[-1]["ret"] = True
            if ce.get("ground") == "own":                    # issue 295: its ground pad may take a via of its own
                if ret:
                    raise FanError("%s: capacitor %s: ground = \"own\" needs a pad on ground %s (its pads: %s, %s)" % (
                        P.fan_path, r, P.ground, pads[0]["net"], pads[1]["net"]))
                B.cap_parts[-1]["own"] = True
            if P.caps.get("large"):                          # issue 252 (more vias): its capacitance, when written
                B.cap_parts[-1]["large"] = (farads(p.get("value")) or 0.0) >= P.caps["large"]["from"] * (1 - 1e-9)
            cap_angles(P, p.get("lib"))                      # issue 186: two [caps] angles keys naming it: refused here
        B.cap_exact = bool(B.cap_parts) and P.caps.get("part_gap") is not None     # issue 229: the check's `courtyard`
        # the other parts on that side whose courtyard comes near the ball field: fixed, no capacitor may meet them
        B.cap_fixed = []
        if B.cap_parts:
            span = (B.ncol / 2 + 3) * B.px, (B.nrow / 2 + 3) * B.py
            for r, p in sorted(parts.items(), key=lambda kv: _ref_key(kv[0])):
                if r in named or r == ref_b or p.get("side") != side or not p.get("courtyard"):
                    continue
                pts = [part_xy(q, p["pos"], p["rot"], side == "B") for q in p["courtyard"]]
                pts = [(x - B.centre[0], y - B.centre[1]) for x, y in pts]
                if any(abs(x) <= span[0] for x, _ in pts) and any(abs(y) <= span[1] for _, y in pts):
                    B.cap_fixed.append({"ref": r, "poly": [[round(x, 4), round(y, 4)] for x, y in pts]})


def part_xy(local, pos, rot, back):
    """Issue 76: a point of a footprint's own frame (top side, rotation 0) on the board: KiCad turns by `rot` degrees
    counter-clockwise as seen from the top (y down: x' = x cos + y sin, y' = -x sin + y cos) and, on the back, mirrors
    the footprint's y first (a footprint flipped left-right shows the orientation 180 - its old one; measured on
    KiCad 10.0.8, docs/tools.md K154)."""
    x, y = local[0], (-local[1] if back else local[1])
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return (pos[0] + x * c + y * s, pos[1] - x * s + y * c)


def cap_patterns(cfg):
    """Issue 76: the refs patterns of every [[bga.<ref>.cap]] entry of the board's fan.toml (or its core block's), for
    the place step (those parts are the fan-out's to place). [] without fan.toml or entries."""
    try:
        path = cfg.data_path("fan.toml")
    except config.ConfigError:
        return []
    if not path:
        return []
    try:
        with open(path, "rb") as f:
            fan = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return []
    return [str(p) for spec in (fan.get("bga") or {}).values() if isinstance(spec, dict)
            for ce in spec.get("cap", []) if isinstance(ce, dict) for p in ce.get("refs", [])]


def part_local(p, pos, rot, back):
    """Issue 76: the inverse of part_xy: a board point in the footprint's own frame."""
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    dx, dy = p[0] - pos[0], p[1] - pos[1]
    x, y = dx * c - dy * s, dx * s + dy * c
    return (x, -y if back else y)


def _ref_key(r):
    """C9 before C10."""
    k = re.match(r"^(\D*)(\d*)(.*)$", r)
    return (k.group(1), int(k.group(2)) if k.group(2) else -1, k.group(3))


# ---------------------------------------------------------------------------------------------------- issue 291
# What a BGA's solve reads, as one hash (the product's "fingerprint"): the problem's settings (P without its BGAs, the
# raw fan.toml, the [reference] tables only the check reads, and the paths of its files) and the BGA's own data (B),
# as data.load gave them before any solve, and the run's own options. A kept BGA (assign --bga) is taken from the
# existing product only when its fingerprint there equals the one of the data as they stand now.
FP_SKIP = ("bgas", "fan", "reference")


def _is_code(v):
    import functools, types
    return isinstance(v, (types.FunctionType, types.MethodType, types.BuiltinFunctionType, functools.partial))


def _canon(v, seen):
    """A value as JSON data in one order: dicts by key, sets sorted, objects by their attributes (no functions)."""
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else repr(v)
    if _is_code(v):
        return None
    if id(v) in seen:
        return "<cycle>"
    seen.add(id(v))
    try:
        if isinstance(v, dict):
            items = [(_canon(k, seen), _canon(x, seen)) for k, x in v.items()]
            if all(isinstance(k, str) for k, _ in items):
                return {k: x for k, x in sorted(items, key=lambda kx: kx[0])}
            return ["<map>"] + sorted(([k, x] for k, x in items), key=lambda kx: json.dumps(kx[0], sort_keys=True))
        if isinstance(v, (list, tuple)):
            return [_canon(x, seen) for x in v]
        if isinstance(v, (set, frozenset)):
            return ["<set>"] + sorted((_canon(x, seen) for x in v), key=lambda x: json.dumps(x, sort_keys=True))
        if hasattr(v, "__dict__"):
            return dict({"<class>": type(v).__name__},
                        **{k: _canon(x, seen) for k, x in sorted(vars(v).items()) if not _is_code(x)})
        return repr(v)
    finally:
        seen.discard(id(v))


def _top(o, skip=()):
    """An object's attributes for the fingerprint: not the skipped ones, no function, no absolute path (the same data in
    another folder give the same fingerprint)."""
    return {k: x for k, x in vars(o).items() if k not in skip and not _is_code(x)
            and not (isinstance(x, str) and os.path.isabs(x))}


def fingerprint(P, B, run=None):
    """Issue 291: sha256 of what the solve of BGA `B` reads (the problem's settings, the BGA's data, `run`: the run's
    options that reach the solve). Call it on a problem just loaded (a solve adds attributes of its own to B)."""
    import hashlib
    doc = {"problem": _canon(_top(P, FP_SKIP), set()), "bga": _canon(_top(B), set()), "run": _canon(run or {}, set())}
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()
