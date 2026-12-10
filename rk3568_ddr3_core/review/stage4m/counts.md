# Stage 4m counts: EVB1 / LP4X / A / C / D (U1 = RK3568, 636 balls)

- **A** = stage4l board (tag `stage4-verA`, hand blocks, tools of main `e3bd99d`); numbers from `../stage4l/counts.md` and its correction note, re-counted with the same scripts.
- **C** = before issue 220: `R13_fan.toml` + computed plan (`fan_plan.*`), tools `3addedf` (PR #219). Tag `stage4-verC`, board branch head.
- **D** = after issue 220 round 1: same data, tools `26c2ec1` (PR #221). Tag `stage4-verD`, side branch `probe/rk3568-tools-verD-try`.
- **EVB1, LP4X** = official boards (`cmp_final/data/*_n.json`); LP4X only for numbers.
- BGA-centre mm, x east, y south; "field" = |x|, |y| <= 9.1. Board numbers from `scripts/count2.py` (dump of each committed board), solver numbers from `core/fan_assign.*` / `fan_geom.*` (`logs_C/`, `logs_D/`). One run per version.

| Row | EVB1 | LP4X | A | C | D |
|---|---|---|---|---|---|
| Real balls out | — | — | 119 / 119 | 119 / 119 | 119 / 119 |
| Pairs out as a unit | — | — | 5 | 5 | 5 |
| Placeholders out | — | — | 253 / 253 | 252 / 253 (Y22 SDMMC0_DET left, at (4.875, 3.575); fan-out check `no_exit` 1) | 253 / 253 |
| L3 way out per supply, per ball (per via) — VCC_DDR / VDD_CPU / VDD_GPU / VDD_LOGIC / VDD_NPU | not comparable | not comparable | per ball not computed by A's tools; per via 0.600 / 0.75 / 0.614 / 0.75 / 0.75 | 0.75 / 0.75 / 0.75 / 0.75 / 0.65 (per via 0.75 / 0.719 / 0.719 / 0.75 / 0.65) | 0.75 / 0.75 / 0.75 / 0.75 / 0.65 (per via 0.75 / 0.719 / 0.719 / 0.719 / 0.65) |
| Must tracks: share at class width (8 must balls, non-L1, in field) | 100 % (≥ 0.2) | 100 % (≥ 0.2) | 0 % at class width (all start 0.09); ≥ 0.2: 25.2 % | 100 %; least per ball M20 R20 R21 U20 U21 V17 0.3, V19 0.4; ≥ 0.2: 100 % of 31.0 mm | 100 %; same widths; ≥ 0.2: 100 % of 31.0 mm |
| Back-side parts placed (by package) | 64 in field (68 within ±10.1) | 69 (71) | 56 / 63: 0201 40, 0402 12, 0603 4 | 60 / 63: 0201 44, 0402 11, 0603 5 | 60 / 63: 0201 45, 0402 10, 0603 5 |
| Unplaced, with the tool's reason | — | — | C42 C61 C63 C75 C100 C102 `via` (the via has `[caps] per_via` pads); C65 `site` (no GND via at [18, 20]) | C92 `via` (via [17, 18] full); C100, C102 `room` (another capacitor; next to C94 / C98 / C99 at (3.4–4.55, 1.3–1.95)) | C92 `via`; C101, C102 `room` (same place) |
| Parts placed → after back-off | — | — | 57 → 56 | 60 → 60 (one back-off round on M25, gave nothing) | 60 → 60 (no back-off round) |
| GND vias of U1 (total) / in field | — / 188 | — / 179 | 178 / 170 | 178 / 163 | 178 / 163 |
| GND vias serving 1 / 2 / 3+ parts (board, `count2.py`) | 63 / 15 / 1 | 54 / 18 / 2 | 60 / 0 / 0 | 54 / 4 / 0 (solver's own count 54 / 3) | 58 / 3 / 0 (solver 56 / 2) |
| Small supplies ≥ 0.2 mm share, per-net method (`chk_small.py`; nets ≤ 6 balls, non-L1, clipped to ±9.1, without the VDD_GPU / VDD_NPU / VDD_CPU_COM 0.1 feedback lines) | 86.4 % of 245.6 mm (35 nets) | 85.4 % of 230.6 mm | 42.7 % of 238.7 mm | **31.1 %** of 215.8 mm | 36.1 % of 214.4 mm |
| Small supplies: lines reaching the field edge at ≥ 0.4 (geometry report) | — | — | — | 16 of 38 | 24 of 38 |
| L3 copper per supply in field, mm² (step 3: `stage4l/l3pour/zones_proposed` poured on a copy) — VCC_DDR / CPU / GPU / LOGIC / NPU / GND | 56.3 / 39.9 / 39.1 / 30.5 / 19.5 / 27.0 | 59.7 / 39.8 / 38.8 / 29.6 / 18.6 / 39.2 | 57.2 / 41.6 / 51.4 / 31.6 / 12.9 / 38.6 (pour 3) | 55.7 / 41.6 / 51.8 / 31.4 / 12.7 / 36.3 | 56.6 / 41.9 / 52.2 / 31.2 / 12.8 / 39.7 |
| L3 poured: pieces; own vias not on own copper | 1 each | 1 each | 1 each; 0 | 1 each, GND 5 (35.2 + 0.65 + …; 6 GND vias on GND islands); CPU 1, LOGIC 1 | 1 each, GND 1; VCC_DDR 2, CPU 1, LOGIC 1 |
| L3 poured: least way out per supply (via) | 0.75 all | 0.386 DDR, 0.372 GPU, else 0.75 | 0.430 / 0.73 / 0.470 / 0.641 / 0.73 | 0.730 / **0.358** (0.65, −3.25) / 0.470 (−0.65, 0.65) / **0.090** (−1.95, 0) / 0.730 | **0.358** (−3.9, −3.25) / **0.344** (0.65, −3.25) / 0.470 / **0.090** (−1.95, 0) / 0.730 |
| L3 poured: DRC items on L3 | — | — | clearance / shorting / isolated 0; dangling 2, unconnected 2 | clearance / shorting 0; dangling 1, unconnected 2 | clearance / shorting 0; dangling 2, unconnected 1 |
| Geometry self-check U1 / U2 / U3 | — | — | 0 / 0 / 0 | 1 / 0 / 0 (`pad_block`: VDD_LOGIC L6 pad block no longer joins, (−2.275, −2.275)) | **12** / 0 / 0 (`cell` L6 [16, 2] 1, `clearance` 10, `pad_block` 1) |
| Fan-out check (board) U1 | — | — | holds | 1: `no_exit` Y22 | 2: `capacity` L6 site 16,3–17,3 (3 tracks for 2), `caps` C40.1 + C41.1 on one rail via |
| DRC (whole board) | — | — | 779: courtyards_overlap 22, solder_mask_bridge 14, skew 4, track_dangling 199, via_dangling 199, silk_over_copper 160, silk_overlap 181; clearance / shorting 0; unconnected 330 | 908: courtyards_overlap 22, solder_mask_bridge 9, skew 3, track_dangling 199, via_dangling 199, silk_over_copper 166, silk_overlap 199, **zones_intersect 108**, isolated_copper 1, track_angle 2; clearance / shorting 0; unconnected 325 | 921: **clearance 5, shorting_items 3**, courtyards_overlap 23, solder_mask_bridge 10, skew 3, dangling 199 / 199, silk_over_copper 168, silk_overlap 199, zones_intersect 108, isolated_copper 2, track_angle 2; unconnected 325 |
| Signal track ends by layer, U1 (L1 / L3 / L4 / L6) | — | — | 169 / 4 / 52 / 142 (assign) | 173 / 5 / 90 / 95 | 181 / 3 / 45 / 135 |
| L6 pad-block zones | — | — | 12 | 55 | 55 |
| Solve wall time (assign + geometry) | — | — | not recorded as one number (U2 alone 272.6 s) | 1348 s + 6 s = 22.6 min (caps 527 s) | 788 s + 6 s = 13.2 min (caps 261 s) |

## Notes

- Copy-run expectations (brief): C 119 / 5 / 252 / 60 / 100 % / 1 finding — the board run matches exactly. D 119 / 5 / 253 / 60 / 100 % / back-off 0 — matches, and this run is the one that shows the L6 jam at cell [16, 2] (12 findings), as one of the two copy runs did.
- D is worse than C by the brief's rule (more than 3 U1 self-check findings; DRC shorts). The board branch stays at C; D is on `probe/rk3568-tools-verD-try`.
- `zones_intersect` 108 (C and D): the plan's L6 pad blocks are drawn as 55 rectangles; overlapping rectangles of the same net (VCC_DDR 38, VDD_CPU 29, VDD_LOGIC 20, VDD_NPU 11, VDD_GPU 10). Same net, so no short; DRC noise A did not have (12 zones).
- L3 pour (step 3) uses the zones drawn for A (`stage4l/l3pour/zones_proposed.toml`); C and D have the plan's vias, so some own vias now sit on zone edges. The 0.090 / 0.34–0.36 ways out are that misfit (narrowest steps at (−2.438, −0.325) LOGIC, (0.487, −3.087) / (2.438, −3.413) CPU, (−4.062, −3.738) DDR in D), not a property of the plan itself. A zone set drawn for the plan would be needed for a fair L3 number.
- Small-supply share uses the corrected per-net method of `../stage4l/counts.md` (not the old classifier row). Per-net lines: `raw/chk_small.txt`.
- The "pairs" row counts the pairs the assignment took out as one unit (CK, DQS0–3 of U1).
</content>
</invoke>
