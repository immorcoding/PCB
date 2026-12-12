| Row | EVB1 | LP4X | C (stage4-verC) | E (stage4-verE) |
|---|---|---|---|---|
| Real balls out | — | — | 119 / 119 | 119 / 119 |
| Pairs out as a unit (of the pairs the tool knows) | — | — | 5 (of 5; classes DDR CK, DQS0-3 only) | 48 (of 48; classes {'ddr3': 5, 'dp100': 24, 'dp100_late': 5, 'dp85': 6, 'dp90': 8}) |
| Placeholders out | — | — | 252 / 253 | 253 / 253 |
| Pairs by net name, non-DDR: split by layer or edge (board) | 0 of 39 | not measured (exits not on tracks) | 20 of 43 | 0 of 43 |
| Back-side parts placed / wanted (by package, in field) | 64 in field (0201 46, 0402 13, 0603 5) | 69 in field (0201 47, 0402 17, 0603 5) | 60 / 63 (0201 44, 0402 11, 0603 5) | 59 / 64 (0201 44, 0402 10, 0603 5) |
| Body overlaps / courtyard (body + 0.15) overlaps / pad overlaps | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 7 / 0 | 0 / 0 / 0 |
| Pad-to-pad gap to the nearest other part, mm (min / 10th pct / median) | 0.282 / 0.309 / 0.356 | 0.276 / 0.306 / 0.365 | 0.200 / 0.209 / 0.350 | 0.105 / 0.300 / 0.316 |
| Pad-to-pad gap, other-net pads only, mm (min / 10th pct / median) | 0.282 / 0.311 / 0.375 | 0.282 / 0.311 / 0.369 | 0.209 / 0.225 / 0.350 | 0.300 / 0.301 / 0.358 |
| Body-to-body gap, mm (min / 10th pct / median) | 0.306 / 0.346 / 0.417 | 0.301 / 0.336 / 0.422 | 0.234 / 0.250 / 0.350 | 0.303 / 0.350 / 0.450 |
| Parts at 45 deg | 7 | 7 | 0 | 4 |
| GND vias serving 1 / 2 / 3+ parts | 59 / 10 / 1 | 51 / 15 / 2 | 55 / 3 / 0 | 63 / 1 / 0 |
| Supply vias serving 1 / 2 / 3+ parts | 71 / 2 / 0 | 77 / 3 / 0 | 63 / 1 / 0 | 60 / 3 / 0 |
| GND pads: on via / on stub; stub length mm | 34 on via / 27 on stub / 3 other; stub median 0.54, max 2.01 | 35 on via / 30 on stub / 2 by pour; stub median 0.64, max 2.01 | 49 on via / 11 on stub; stub median 0.53, max 0.74 | 47 on via / 11 on stub; stub median 0.51, max 0.72 |
| Supply pads: on via / on stub; stub length mm | 33 on via / 21 on stub / 4 by pour; stub median 0.46, max 0.88 | 38 on via / 23 on stub / 3 by pour; stub median 0.46, max 1.22 | 53 on via / 1 on stub; stub median 0.53, max 0.53 | 52 on via / 1 on stub / 1 by pour; stub median 0.58, max 0.58 |
| Must small supplies (M20 R20 R21 U20 U21 V17 V18 V19), non-L1 in field | class width 98.5 % / >= 0.2 100.0 % of 41.0 mm | class width 91.6 % / >= 0.2 100.0 % of 38.9 mm | class width 100.0 % / >= 0.2 100.0 % of 31.0 mm | class width 97.2 % / >= 0.2 98.5 % of 31.6 mm |
| Small supplies >= 0.2 mm share (per-net method, chk_small) | 86.5 % | 85.5 % | 31.1 % | 36.2 % |
| L3 way out per supply, per ball (per via), mm | not comparable | not comparable | DDR 0.75 (0.75) / CPU 0.75 (0.7192) / GPU 0.75 (0.7192) / LOGIC 0.75 (0.75) / NPU 0.65 (0.65) | DDR 0.75 (0.75) / CPU 0.75 (0.7192) / GPU 0.75 (0.7192) / LOGIC 0.75 (0.75) / NPU 0.65 (0.65) |
| L3 copper per supply in field, mm2 (DDR / CPU / GPU / LOGIC / NPU) | 56.2 / 39.8 / 39.1 / 30.4 / 19.5 (poured) | 59.6 / 39.8 / 38.7 / 29.6 / 18.5 (poured) | 45.0 / 38.5 / 13.4 / 17.9 / 7.6 (plan blocks clear of other nets) | 45.1 / 38.6 / 14.6 / 17.2 / 6.8 (plan blocks clear of other nets) |
| L3 poured on a copy (stage4l zones_proposed, drawn for A): copper per supply in field mm2, DDR / CPU / GPU / LOGIC / NPU / GND | 56.3 / 39.9 / 39.1 / 30.5 / 19.5 / 27.0 | 59.7 / 39.8 / 38.8 / 29.6 / 18.6 / 39.2 | 55.7 / 41.6 / 51.8 / 31.4 / 12.7 / 36.3 (stage4m) | 55.3 / 41.2 / 52.5 / 30.2 / 12.4 / 37.9 |
| L3 poured on a copy: own vias not on own copper (DDR / CPU / GPU / LOGIC / NPU); GND pieces | 0; 1 | 0; 1 | 0 / 1 / 0 / 1 / 0; GND 5 (stage4m) | 2 / 2 / 0 / 1 / 0; GND 2 |
| L3 poured on a copy: least way out per supply (via), mm | 0.75 all | 0.386 DDR, 0.372 GPU, else 0.75 | 0.730 / 0.358 / 0.470 / 0.090 / 0.730 (stage4m) | 0.730 / 0.110 (0.65, -2.6) / 0.470 / 0.090 (-1.95, 0) / 0.730 |
| Signal track width in field (share of length, top 4) | 0.1016: 50 %; 0.0889: 33 %; 0.0965: 15 %; 0.3048: 1 % (of 478 mm) | 0.1016: 55 %; 0.0889: 29 %; 0.0965: 14 %; 0.1194: 1 % (of 462 mm) | 0.1016: 57 %; 0.09: 41 %; 0.0965: 1 % (of 395 mm) | 0.09: 49 %; 0.1016: 47 %; 0.1074: 2 %; 0.1234: 1 % (of 391 mm) |
| Supply track width in field (share of length, top 4) | 0.254: 34 %; 0.1999: 28 %; 0.0889: 12 %; 0.3048: 6 % (of 333 mm) | 0.254: 51 %; 0.1999: 15 %; 0.4064: 7 %; 0.0889: 7 % (of 296 mm) | 0.09: 44 %; 0.254: 35 %; 0.2: 8 %; 0.3: 8 % (of 264 mm) | 0.09: 41 %; 0.254: 36 %; 0.2: 10 %; 0.3: 6 % (of 264 mm) |
| Shortest segment in field, signals (mm) | min 0.000, p10 0.000, median 0.317; < 0.09: 362, < 0.1: 375 of 1241 | min 0.000, p10 0.000, median 0.428; < 0.09: 202, < 0.1: 216 of 1062 | min 0.100, p10 0.143, median 0.460; < 0.09: 0, < 0.1: 0 of 907 | min 0.090, p10 0.144, median 0.460; < 0.09: 0, < 0.1: 49 of 907 |
| Shortest segment in field, supplies (mm) | min 0.000, p10 0.000, median 0.350; < 0.09: 238, < 0.1: 241 of 743 | min 0.000, p10 0.000, median 0.425; < 0.09: 160, < 0.1: 163 of 628 | min 0.100, p10 0.145, median 0.460; < 0.09: 0, < 0.1: 0 of 455 | min 0.090, p10 0.213, median 0.460; < 0.09: 0, < 0.1: 3 of 445 |
| Shortest segment in field, GND (mm) | min 0.000, p10 0.000, median 0.348; < 0.09: 661, < 0.1: 664 of 1751 | min 0.000, p10 0.000, median 0.458; < 0.09: 457, < 0.1: 464 of 1594 | min 0.125, p10 0.460, median 0.460; < 0.09: 0, < 0.1: 0 of 708 | min 0.229, p10 0.460, median 0.460; < 0.09: 0, < 0.1: 0 of 749 |
| GND vias in field | 188 | 179 | 163 | 161 |
| Signal track ends by layer (L1 / L3 / L4 / L6) | — | — | 173 / 5 / 90 / 95 | 167 / 3 / 91 / 103 |
| DRC courtyards_overlap | — | — | 22 | 0 |
| DRC isolated_copper | — | — | 1 | 0 |
| DRC silk_over_copper | — | — | 166 | 162 |
| DRC silk_overlap | — | — | 199 | 199 |
| DRC skew_out_of_range | — | — | 3 | 5 |
| DRC solder_mask_bridge | — | — | 9 | 0 |
| DRC track_angle | — | — | 2 | 0 |
| DRC track_dangling | — | — | 199 | 199 |
| DRC unconnected | — | — | 325 | 325 |
| DRC via_dangling | — | — | 199 | 199 |
| DRC zones_intersect | — | — | 108 | 0 |
| Geometry self-check U1 (kinds) | — | — | 1 {'pad_block': 1} | 1 {'pad_block': 1} |
| Fan-out check U1 (first line) | — | — | 结论：不成立，1 处; findings: no_exit 1 处 | 结论：不成立，1 处; findings: pad_block 1 处 |
| Run times | — | — | assign 1348 s + geometry 6 s | assign 2269 s + geometry 8 s, draw 13 s, drc 7 s, check 68 s |
