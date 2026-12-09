# R13 = R8 + computed plan (2026-12-09), next to R8

Tools: worktree of `tools/204-power-plan` @ 3addedf (PR #219, contains #218). Board copy: the same base as R8
(`tmp/abl2/rk3568_ddr3_core`, copied whole to `tmp/abl3/`). Run alone on the machine (no other heavy job, lock free
before the start), same steps as abl2's `run.sh`: `planning.fanout.assign <copy> --fan var/R13.toml --out R13`
(solver worker through `core.heavy`), then `planning.fanout.geometry`, then `acc.py` / `ext.py` (abl2's).

Data `R13_fan.toml` (made by `R13_mk.py` from `R8_fan.toml`). Lines that differ from R8:
- `[solve]` gains `plan = "file"` (blocks and reserved sites from `fan_plan.toml` beside the fan file);
- the 40 `[[bga.U1.reserve]]` tables, the 5 L3 `[[bga.U1.block]]` and the 5 L6 `[[bga.U1.block]]` (with their
  `yield = true`) removed, with their three heading comments;
- five `[[bga.U1.supply]]` added (exits as the PR #219 copy run r3): VCC_DDR W/N, VDD_CPU N/E, VDD_NPU E,
  VDD_LOGIC E, VDD_GPU S.
Everything else is R8's: lanes, `neck_by = "ball"`, `ring_out = 0.5`, `[caps]` pair / weight / gap table / ground
per_via 2, angles [0, 90] (no 45°), no `first`, `time` 180, `cap_time` 45, `route_time` 300, `neck_rounds` not written
(default 3, as R8's code constant). Yield: the plan's L6 pad blocks carry `yield = true` themselves.

Plan: `planning.fanout.plan <copy> --fan var/R13.toml`, exit 0, 4.2 s; `R13_fan_plan.toml/.txt/.png` are byte-identical
to `fan_plan.*` beside this file (26 corridors, 93 sites kept free).

| run | real out | pairs | req. placeholders | parts / 63 | 0603 / 5 | unplaced | placing model -> after back-off | gave way for | levels | GND vias U1 | gnd vias 1 / 2 parts | 45 deg | ways out per via (DDR/CPU/GPU/LOGIC/NPU) | per ball | must at class width | small supplies >= 0.2 mm (geometry report, field) | U1 self-check | closest pair with an 0603 | assign min (caps / lanes / ph.) + geometry | U1 / U2 / U3 solve s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R8 | 119/119 | 5 | 253/253 | 56 | 4 (no C42) | C42 C65 C91 C95 C100 C102 R3 | 56 -> 56 | U19: C65 (no part lost) | all optimal (place 2 s) | 178 | 48 / 4 | 0 | .600/.75/.369/.75/.75 | .75 x5 | 100 % | 32.1 % of 212.0 mm | 1 (VCC_DDR pad block cut) | C37-C99 0.209 | 20.9 (9.2 / 0.3 / 0.2) + 0.5 | 41.4 / 185.8 (time limit) / 53.0 |
| **R13** | **119/119** | **5** | **252/253 (Y22: blocked by V19's must lane)** | **60** | **5** | **C92 C100 C102** | **60 -> 60** | **none** | **place level at its time limit (175 s), rest optimal** | **178** | **54 / 3** | **0** | **.75/.719/.719/.75/.65** | **.75/.75/.75/.75/.65** | **100 %** | **31.3 % of 208.4 mm** | **1 (VDD_LOGIC pad block cut: joined False)** | **C45-C46 0.200** | **22.6 (8.6 / 0.05 / 0.2) + 0.1** | **191.1 / 148.2 / 28.7** |

- Wall time R13: assign 1354 s + geometry 6 s = 22.7 min (R8: 1253 + 27 s = 21.3 min, run while the machine was shared).
- Exit codes: assign 1 (one placeholder not out), geometry 1 (the one U1 finding); R8: 0 / 1.
- Pad blocks after giving way to parts (mm², before -> after, joined, width): R13 VCC_DDR 7.61 -> 5.74 yes 0.35,
  VDD_CPU 5.07 -> 4.37 yes 0.76, VDD_GPU 2.54 -> 2.20 yes 0.65, VDD_LOGIC 5.49 -> 4.67 **no**, VDD_NPU 2.54 -> 2.23 yes 1.25.
  R8: VCC_DDR 5.55 -> 4.78 **no**, CPU 4.40 -> 3.78 yes, GPU 1.28 -> 0.91 yes, LOGIC 4.80 -> 3.81 yes, NPU 2.13 -> 1.89 yes.
- Unplaced R13: C92 (via: the via at [17, 18] already has its per_via parts), C100 and C102 (room: C94 (3.40, 1.95),
  C98 (3.40, 1.30), C99 (4.55, 1.80) around VDDA0V9_PMU V21 / USB_AVDD_0V9 P22).
- Y22 (placeholder): the report says it gets out when the small supplies' nodes are opened: blocked by V19 (must lane).
- VDD_NPU per ball 0.65 (≥ 0.6, the plan's own figure 0.65); all others 0.75.
- Products: `tmp/abl3/R13/` (assign.out, fan_assign.json/.log/.txt, fan_geom.json/.txt, geom.out); `R13_acc.log` here.
