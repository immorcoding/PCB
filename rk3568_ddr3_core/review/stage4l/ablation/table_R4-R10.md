# Ablation 2 (R7-R12), worktree tools/204-core-plan @ 8a75d72, copy of t204's board, data from t204/var/r1.toml

Variants: `var/*.toml` built by `mkvar.py` from t204's `r1.toml`. Switch lines (`r1.toml` line numbers):
lanes = `[solve] small_first = "lanes"` (l.32; `lanes = "must"` is the default, not written); `[cost] ring_out = 0.5` (l.35);
`[solve] neck_by = "ball"` (l.25); `[caps] angles = { default = [0, 90], "0201"/"0402" = [0, 45, 90, 135] }` (l.383);
`per_via = { rail = 1, ground = 2 }` (l.387); `pair = true` (l.388); `weight = { "0603" = 2 }` (l.389);
`yield = true` in the five L6 `[[bga.U1.block]]` (l.555/562/569/576/583); `first = true` (absent; r2.toml adds it in [caps]).
R4 = angles [0, 90], ground per_via 1, no pair / weight / yield / first; gap table kept.

R9 = t204 `r1` (content-identical data; run at fb37653, whose only later code change 4747122 is a no-op without `first`): reused.
R10 = t204 `r2b` (r2.toml, run after 4747122; `r2c` is its repeat, same numbers): reused.
R11, R12: NOT RUN (see end).

| run | real out | pairs | req. placeholders | parts / 63 | 0603 / 5 | unplaced | placing model -> after back-off (pre-lanes) | gave way for (culprits) | placing model | levels | GND vias U1 | gnd vias 1 / 2 parts | 45 deg | ways out per via (DDR/CPU/GPU/LOGIC/NPU) | per ball | must at class width | U1 self-check | assign min (caps / lanes / ph.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R4 | 119/119 | 5 | 253/253 | 52 | 3 (no C37, C42) | C36 C37 C42 C61 C63 C65 C75 C91 C99 C100 R8 | 54 -> 52 | M15: C36; U19: C64 | time limit, bound 63 | count/cost/placeholders/route all optimal | 178 | 52 / 0 (per_via 1) | 0 | .75/.75/.614/.75/.75 | .75 x5 | 100 % | 0 | 16.1 + geom 0.4 (5.6 / 0.3 / 0.1) |
| R7 | 119/119 | 5 | 253/253 | 55 | 5 | C29 C65 C75 C92 C95 C100 C102 R8 | 57 -> 55 | M15: C28; U19: C65 | time limit, bound 63 | all optimal | 178 | 55 / 0 | 0 | .600/.75/.614/.369/.474 | .75 x5 | 100 % | 1 (VCC_DDR pad block cut) | 17.8 + 0.4 (6.8 / 0.3 / 0.3) |
| R8 | 119/119 | 5 | 253/253 | 56 | 4 (no C42) | C42 C65 C91 C95 C100 C102 R3 | 56 -> 56 | U19: C65 (no part lost) | time limit, bound 63 | all optimal | 178 | 48 / 4 | 0 | .600/.75/.369/.75/.75 | .75 x5 | 100 % | 1 (VCC_DDR pad block cut) | 20.9 + 0.5 (9.2 / 0.3 / 0.2) |
| R9 (t204 r1) | 119/119 | 5 | 252/253 (AA11) | 54 | 4 (no C30) | C30 C64 C65 C75 C92 C95 C101 C102 R8 | 56 -> 54 | M15: C30; U19: C94; then gave 1 to U19 | time limit, bound 63 | all optimal | 178 | 42 / 6 | 23 | .600/.75/.614/.369/.75 | .75 x5 | 100 % | 0 | 18.4 (5.3 / 0.2 / 0.2) |
| R10 (t204 r2b) | 119/119 | 5 | 251/253 (C5, AA20) | 54 | 4 (no C42) | C29 C36 C42 C65 C92 C95 C101 C102 R8 | (60) 58 -> 54 | M15: C29, C36; then gave 2 to U19 | time limit, bound 63 | placeholders level time limit (bound 251), rest optimal | 178 | 42 / 6 | 23 | .474/.75/.369/.369/.75 | .75 x5 | 100 % | 1 (VCC_DDR pad block cut) | 18.3 (parts-first 4.4, caps 5.2 / 0.2 / 3.0) |
| R11 | not run | | | | | | | | | | | | | | | | | |
| R12 | not run | | | | | | | | | | | | | | | | | |

Products per run in `abl2/<run>/` (assign.out, fan_assign.json/.log/.txt, fan_geom.json/.txt, geom.out); numbers by `acc.py` (t204's) into `<run>.log`
and `ext.py` (levels, rounds, phase seconds).

Not readable from the products / caveats:
- No separate "after lanes" part count when `first` is off: lanes run before the one placing model, so placing model = after lanes.
  Only R10 has a pre-lanes count (60).
- The placing model's own optimum: the product gives only caps_bound 63 (the trivial bound) and proven = false; no tighter bound.
- Per-phase minutes: only the U1 phases the log times (lanes, parts-first, caps incl. back-off, placeholders, cost, route); the rest
  of the assign wall time is U2/U3 and set-up.
- U2's cost solve sat near its 180 s limit in t204 (160 s, optimal) and hit it in R4, R7, R8 (machine shared with abl1's runs): R7's
  U2 answer then had 10 geometry findings (L6 clearance DDR_VREFOUT/DQ8, DQS1 pair gap 0.079). Timing-dependent answers (U2 and the
  time-limited caps placing model) may differ between runs of the same data under different load.
- R11 / R12: the background runner was killed by Claude Code (system low on memory) while R11 was in its assign step; not restarted
  per the harness's instruction. R11's data (`var/R11.toml`) uses `small_first = "must"`, not removal: with no small_first the
  `[[track]]` entries' `must` / `width` keys are refused (data.py 1738-1740). R12's data doubles only `[solve] cap_time` 45 -> 90
  (back-off budget 8 x cap_time and placeholder counts 2 x cap_time follow it; WARM_TIME / LNS_TIME are code constants, not exposed;
  `[solve] time` = 180 left alone since it limits the main solves too).
