# BGA fan-out: the check on the board (`planning.fanout.check`)

什么时候读这页：the route step's `fanout_check.txt` / `.json` reports failures, or you want to know what the fan-out
check judges and what it only lists.

    planning.fanout.check <board dir> [board] [--fan FILE] [--assign FILE] [--json F] [--txt F]          (KiCad's python)

Spec #64 C, issue 73. Reads the board, independent of the solver; each `[bga.<ref>]` of `fan.toml` inside its rule area
(the named rule area, one the rule file names, that holds every ball). The route step runs it when the board folder
has a `fan.toml` (`<out>/route/fanout_check.txt`, `.json`; `compare_runs` marks more failures or fewer balls out as
worse). Every failure is listed with ball names and local positions.

Exit: 0 the fan-out holds; 1 failures; 2 data it cannot use (no `fan.toml`, no rule area round a BGA, a
`[[pairs.group]]` pattern that finds one net of a pair).

Inputs: `fan.toml [bga.<ref>]` (and its `[[track]]`), `board.toml [power] ground` / `nets`, the board's named rule
areas and the rule files (`cfg.rules()`: the BGA's own area's track, clearance and via, hole to copper),
`board.toml [[pairs.group]]`; with plan-only balls the assignment's product (`--assign`).

## Failures

| Item | Fails when |
|---|---|
| `no_exit` | a signal ball (or a supply that leaves as tracks) has no track end outside the rule area |
| `no_via` | a plane ball's own copper (pad, tracks, up to the first via or pad of its net) reaches no via; a `[[plane]]` ball may reach one over ties within its entry's `reach` (else the steps it needs are named). A pad's own copper ends at the next pad of its net, also where a tie meets that pad's dog-bone inside it (K69), and at a via where two tracks meet on it |
| `pair` | a declared pair leaves on different layers or by different sides; on one layer its two track ends are more than 1.05 pitches apart (pitch: the rule area's track + clearance, or the BGA's `pair_gap` + track), with another net's track or via between them, a track alone longer than `[pairs] uncoupled`, or the assignment left it as two tracks (with its reason) |
| `capacity` | a strip of the ball field has more tracks than room (pad layer: between neighbouring ball positions; other signal layers: between neighbouring via sites; room by `fanout/data.py strip_cap` with the rule's track (or `track_min`) and clearance beside the pads and the vias really there; the back-side parts' stubs left out) |
| `hole_track` | a via of the rule area whose hole is closer to another net's track than the hole-to-copper |
| `exception` | a KiCad group `fanout_shared_via*` in the rule area that is not exactly the dog-bones of one shared via (it would hide a real corner from `corner_shared_via`); a `fanout_lattice*` group holding anything but pad-layer tracks of a lattice net with every end on a lattice node. The place given is one track's end; KiCad's order inside a group is not fixed (K153) |
| `corner` | two tracks of a plane net in the rule area, one layer, cross or meet at 90 degrees or less outside every pad and via of their net (the lattice's nodes left out) |
| `ratio`, `per_via`, `via_only`, `reserve` | a `[[plane]]` net's vias below ceil(balls / ratio); more balls on one via than `per_via` (a filled via never counts; a pad touching two vias of its net counts at one, K275); a via-only ball without its own via; another net's via meeting a reserved rectangle |
| `plan_only` | (`unconnected = "low"`, with `--assign`) a via on a plan-only ball's site or under its pad-layer path; a strip whose tracks and plan-only balls exceed its room (a step north or west counted on the strip it crosses, K104) |
| `plan` | a planned via nearer than the clearance or hole-to-copper to a track or via; a planned path (as a narrow track on its centre line) nearer than the clearance to a plane net's track or a via off the via sites |
| `steps` | a ball's track (pad or own via to the rule area's edge, chained, no branch) changes width more than once; a `wide = "unit"` track with `exit_width` may change twice when the second is wider and outside the via field; with `small_first` a small supply's track per its thin start, class width and exit widening; a declared pair's track on any change |
| `lattice` | (a `mesh = "lattice"` net) an orthogonal ball-to-ball track, a loose end |
| `caps` | a back-side part's pad not joined to its via, something of another net under its courtyard or too near a pad, courtyards overlapping |
| `courtyard` | back-side parts' courtyards (issue 229) |
| `fill` | a filled via missing, too near, on a plan-only ball, in a courtyard, or `stale` leftovers |
| `neck` | a supply via's widest way out through its block below the block's `neck` ([power.md](power.md)) |
| `pad_block` | a pad block in more pieces than the net needs (K273) |

## Listed, never failed

- Tracks per layer, vias in the rule area, shared vias with their positions (and those whose dog-bones are not
  grouped), vias off the via sites, full strips.
- Per pair: class, layer, side, via sites, uncoupled lengths, where the pitch is reached, what lies between, nearest
  ground via (`pair_ends[]`, widths per track).
- Vias on the outermost row of via sites, ring 1's slots with a via in front, signal balls per ring straight from the
  pad, each plane net's vias and pieces on the pad layer (`practice.planes.<net>`: `on_lattice`, `ortho`, `thin_mm`),
  the least signal-track gap and the share at the clearance.
- With `[geometry] space`: per layer the share of the signal tracks' length below space, all and inside the ball field
  (`practice.space.layers`).
- Width changes per layer and kind (`practice.steps`), pairs with a change (`practice.pairs_stepped`).
- Small supplies (`practice.small`): per net the share of its field length below its width, the exit widths, the
  assignment's narrow ones; `practice.small_first`.
- Back-side parts (`practice.caps`); corridors (`corridors`, counted from the copper).
- With `fan.toml [reference.<ref>]` a reference board's numbers beside them (`boards`, `edge_vias`, `ring1_blocked`,
  `track_gap`, `rings`, `planes.<net>`, `caps`, `small`, `tol`), the far ones marked. The tool carries none.

`compare_runs` directions for these: [../metrics.md](../metrics.md).

Rules RTE-13, LAY-2, PWR-5. Benchmarks `tests/fanout_check`, `tests/shared_via_angle`, `tests/fanout_geom`,
`tests/fanout_caps`. Pitfalls K64, K68, K73, K104, K105 (two parallel tracks at a 45 degree corner: 1.082 x the gap),
K107, K122, K132, K136, K139, K141, K144, K145, K148, K153, K158, K168, K178, K273, K275, K281.
