# L3 under U1: planned blocks / poured zones / EVB1 / LP4X

Pours 1-2 below first, then pour 3 (the final proposal).

Trial on a copy (`board/`, version A = tag `stage4-verA`, board file identical to `cmp_v2/verA/`). Nothing in the repo
or the board worktree was changed. BGA-centre mm, x east, y south; "field" = |x|, |y| <= 9.1.

- Zones: `zones_proposed.toml` (source, comments give each extent's rule) -> `zones_proposed.sketch` (cu_sketch format,
  `scripts/gen_sketch.py`) -> `cu_sketch check` (0 errors, 0 warnings) -> `cu_sketch apply` -> `cu_sketch measure --refill`
  (KiCad fill, through core/heavy) -> `scripts/dump.py` + `norm.py` -> `scripts/measure_l3.py`.
- Pour 1 = the first proposal (`out/zones_pour1.*`, board `poured1.kicad_pcb`); pour 2 = after the improvement pass
  (`out/zones_pour2.*`, board `poured2.kicad_pcb`, data `data/p2_n.json`); pour 3 (final) further down.
- Sketch parameters: gap 0.2, plane_clearance 0.09 (the BGA_SOC rule-area clearance; repo default 0.127 would leave
  0.096 between two foreign 0.3 vias at 0.65 pitch, under the 0.10 minimum), minwidth 0.2 with `area BGA_SOC minwidth=0.1 layers=L3`.

## Table

Area = filled copper in the field, mm² (official and poured: fill polygons; planned: `review/stage4l/counts.md`, block
union / less other nets' vias r 0.35 and L3 tracks). Way out = for each own via in the field, the widest strip to the
field edge; least / median over the supply's vias (planned: `fan_geom.json` power[], from counts.md).

| Supply | Planned (blocks / less vias) | Poured 1 | **Poured 2** | EVB1 | LP4X | Way out planned least / median | **Way out poured 2** least / median (via) | EVB1 | LP4X |
|---|---|---|---|---|---|---|---|---|---|
| VCC_DDR | 70.2 / 45.3 | 66.6 | **66.6** | 56.3 | 59.7 | 0.600 / 0.75 | **0.430** / 0.730 ((0.65, -3.90)) | 0.750 / 0.750 (12 of 15 vias on L3 copper) | 0.386 / 0.750 |
| VDD_CPU | 58.8 / 33.6 | 42.8 | **42.8** | 39.9 | 39.8 | 0.750 / 0.75 | **0.730** / 0.730 | 0.750 / 0.750 | 0.750 / 0.750 |
| VDD_GPU | 26.4 / 16.0 | 53.6 | **53.6** | 39.1 | 38.8 | 0.614 / 0.75 | **0.470** / 0.730 ((-0.65, 0.65)) | 0.750 / 0.750 | 0.372 / 0.372 (4 of 5 on copper) |
| VDD_LOGIC | 24.5 / 16.5 | 18.7 | **20.6** | 30.5 | 29.6 | 0.750 / 0.75 | **0.730** / 0.730 | 0.750 / 0.750 | 0.750 / 0.750 |
| VDD_NPU | 10.7 / 8.1 | 10.4 | **10.4** | 19.5 | 18.6 | 0.750 / 0.75 | **0.730** / 0.730 | 0.750 / 0.750 | 0.750 / 0.750 |
| GND | — | 38.9 | **37.5** | 27.0 (+ PCIE30_AVDD_0V9 6.0) | 39.2 | | | | |

Way out, how neck.py was applied to filled copper: `planning.fanout.neck.Field` (half-pitch lattice, widest-bottleneck
search to the lattice's outer ring at ±9.1, a step's width = twice the least distance from it to an obstacle) was run
with a stand-in region whose `clear` / `clear_seg` read a distance transform of the net's KiCad fill (0.01 mm raster):
the fill already has every foreign via's antipad and every track cut out, so no holes were passed; own vias are joined
to the nearest lattice nodes by the same rule as `via_value` (the short join limited by the fill). The lattice tops out
at 0.73-0.75 in a via field, so 0.73 / 0.75 mean "as wide as the field allows"; ours read 0.73 where the officials read
0.75 because our antipad is r 0.24 round a 0.3 via, theirs r 0.258 round a 0.4 via (0.01 raster). Same script on all
three boards (`out/measure_p2.txt`, `out/measure_p1_evb1_lp4x.txt`).

| | Poured 1 | **Poured 2** | EVB1 | LP4X |
|---|---|---|---|---|
| Pieces per big supply touching the field | 1 each | **1 each** | 1 each | 1 each |
| Big-supply ball vias on an island (not the main piece) | 0 | **0** | 0 (3 VCC_DDR vias on no L3 copper: fed by L3 tracks) | 0 (1 VDD_GPU via on no L3 copper) |
| GND pieces in the field (areas mm²) | 6 (36.4, 0.64, 0.61, 0.54, ...) | **4 (35.8, 0.64, 0.61, 0.41)** | 3 (20.4, 6.4, 0.27) | 4 (23.7, 7.9, 6.3, 1.3) |
| GND vias on GND islands (every island has its own) | 8 | **5** | 8 | 9+ |
| Slivers < 0.15 mm (count / mm²): VCC_DDR | 83 / 1.11 | **83 / 1.11** | 120 / 1.21 | 89 / 0.93 |
| VDD_CPU | 83 / 1.24 | **83 / 1.24** | 66 / 0.69 | 66 / 0.68 |
| VDD_GPU | 108 / 1.61 | **108 / 1.61** | 60 / 0.64 | 54 / 0.53 |
| VDD_LOGIC | 24 / 0.51 | **38 / 0.47** | 32 / 0.40 | 40 / 0.39 |
| VDD_NPU | 14 / 0.25 | **14 / 0.25** | 46 / 0.48 | 47 / 0.57 |
| GND | 32 / 0.42 | **32 / 0.42** | 37 / 0.40 | 47 / 0.48 |
| Least gap between fills of different nets on L3 | 0.200 | **0.200** (LOGIC / GND) | 0.205 | 0.205 |
| Edges off 0/45/90 (cu_sketch measure) | 0 | **0** | | |

Slivers = copper an opening with a 0.15 mm disk removes, pieces >= 0.002 mm² and >= 0.1 mm long, field + 0.2. Most are
the 0.17 mm teeth between two foreign antipads where a zone edge runs along a row of foreign vias (all three boards).

DRC on pour 2 (`out/drc2.json`, kicad-cli through core/heavy; `out/drc2_l3.txt`): violations with an L3 item:
`track_dangling` 2, `unconnected_items` 2 (the VDDA0V9_IMAGE and VCCA1V8_IMAGE L3 track ends at ±11, not yet joined
to their capacitors: stage-4 state, not the pour). `clearance` 0, `shorting_items` 0, `isolated_copper` 0,
`starved_thermal` 0. Whole board: unconnected 292, track_dangling 199, silk_overlap 181, silk_over_copper 160,
via_dangling 131, courtyards_overlap 22, solder_mask_bridge 14, skew_out_of_range 4. cu_sketch measure: copper-class
unconnected 138 (GND 76, VCC_DDR 53, the other four 2-3 each), the same in both pours; not looked into (VCC_DDR and GND
are not poured under the DDR parts on L3 yet).

Block coverage (R1, `scripts/gen_sketch.py`): each zone holds its block rectangles except where two nets' blocks overlap
or sit within 0.2; outside those, losses at 45-degree steps and centred boundaries: VDD_CPU 0.20 mm² (x 0.9-2.0,
y -1.72..-1.55, boundary on row M), VDD_LOGIC 0.30 mm² (x 2.5-4.0, y 0.26-0.60, corridor round the empty site
(3.25, 0.65) given to VDD_NPU's band), VDD_NPU 0.19 mm² (x 3.2-4.3, y -1.69..-1.53, row M), VDD_GPU 0.10, VCC_DDR 0.02.

## Pour 3 (coordinator's second pass; final `zones_proposed.*`, board `poured3.kicad_pcb`, data `data/p3_n.json`)

Changes: (1) unclaimed bands that border two supplies go to the one with less poured copper per own ball: the west
band to VDD_LOGIC (VCC_DDR keeps a bump round its via (-2.6, -1.3) and its way out west along y < -1.4), both strips
beside VDD_NPU to VDD_NPU; (2) no edge along a row of foreign vias: every boundary now runs on a via-site line (its
vias sit in the 0.2 gap, the next row 0.55 inside) or, only where two supplies' own vias are neighbours, on the ball
line between them with own vias only on both neighbouring rows (`scripts/teeth.py`: flagged edges pour 2: 16, pour 3: 0;
`out/teeth_pour*.txt`). Zones end at +-10.4 (last via-site line inside the rule area). cu_sketch check 0 / 0.

| Supply (own balls) | Pour 2 area | **Pour 3 area** | per own ball | EVB1 | LP4X | Pour 3 way out least / median (via) |
|---|---|---|---|---|---|---|
| VCC_DDR (14) | 66.6 | **57.2** | 4.1 | 56.3 | 59.7 | 0.430 / 0.73 ((0.65, -3.90), unchanged) |
| VDD_CPU (10) | 42.8 | **41.6** | 4.2 | 39.9 | 39.8 | 0.730 / 0.73 |
| VDD_GPU (5) | 53.6 | **51.4** | 10.3 | 39.1 | 38.8 | 0.470 / 0.73 ((-0.65, 0.65), unchanged) |
| VDD_LOGIC (10) | 20.6 | **31.6** | 3.2 | 30.5 | 29.6 | 0.641 / 0.73 ((-1.95, 0.65): past the corner of DDR's bump) |
| VDD_NPU (5) | 10.4 | **12.9** | 2.6 | 19.5 | 18.6 | 0.730 / 0.73 |
| GND | 37.5 | **38.6** | | 27.0 | 39.2 | |

Pieces: every supply 1, 0 ball vias on islands; GND 4 (37.0 + 0.64 + 0.61 + 0.41, the three small ones between the
MIPI / IMAGE L3 tracks, 5 GND vias). DRC with an L3 item: track_dangling 2, unconnected 2 (the same two small-supply
track ends), clearance / shorting / isolated_copper / starved_thermal 0 (`out/drc3_l3.txt`). Gap 0.200. Block
coverage is no longer kept where the new rules move a boundary (CPU 2.9 mm² along x 1.1-1.4 and the strip y -2.0..-1.9
now NPU; GPU 2.5 mm² along x -0.1..0.2; LOGIC 2.1 mm² of its corridor under NPU now NPU's band).

Slivers < 0.15 mm, split into edge teeth (centre within 0.35 mm of the zone outline) / interior necks (between two
neighbouring foreign antipads, a property of the via field, not of the outline) (`out/edge_slivers.txt`):

| | VCC_DDR | VDD_CPU | VDD_GPU | VDD_LOGIC | VDD_NPU | sum teeth |
|---|---|---|---|---|---|---|
| Pour 2 | 12 / 71 | 10 / 73 | 12 / 96 | 22 / 16 | 8 / 6 | 64 |
| **Pour 3** | **6 / 57** | **7 / 66** | **9 / 87** | **18 / 20** | **9 / 7** | **49** |
| EVB1 | 9 / 111 | 10 / 56 | 13 / 47 | 7 / 25 | 16 / 30 | 55 |
| LP4X | 22 / 67 | 12 / 54 | 13 / 41 | 12 / 28 | 19 / 28 | 78 |

The remaining "teeth" are the bumps between two gap vias' antipads where the boundary runs on a via line (no
narrow fingers left); LOGIC's 18 are along its long boundaries (west band, east strip).

## The two narrow spots (`out/spots.txt`, `scripts/spots.py`; vias reached from the ball through L1 copper)

- VCC_DDR via (0.65, -3.90) is ball **H15**'s own dog-bone via; H15 is also tied on L1 to the DDR via (0, -4.55)
  (way out 0.73). EVB1: H15 has its own via at the same spot (0.65, -3.90), but L3 VCC_DDR copper does not reach it (fed by
  an L3 VCC_DDR track and the L1 tie to H14's via (-0.65, -3.90), way 0.75). LP4X: H15 has no via there; it is tied on
  L1 to (0, -4.55), further inside DDR territory (way 0.75).
- VDD_GPU via (-0.65, 0.65) is ball **R13**'s own via (T13 also touches it; both are tied on L1 to the GPU vias
  (-0.65, 1.30) / (-1.30, 1.30), way 0.73). EVB1: same via, inside its GPU copper, way 0.75, with the same VDD_LOGIC neighbour via
  (-1.30, 0.65); EVB1's LOGIC / GPU boundary runs at 45 degrees there, so the via's lane is not bounded by an edge
  half a pitch away. LP4X: same via but not on L3 copper; R13 lives on
  the L1 tie to (-1.30, 1.30) / (-0.65, 1.30).
- So the official answer is neither "accept 0.4" nor "no via": the ball keeps its own via (3 of 4 cases) but is not
  counted on to reach the plane through it; the ball's supply path is the L1 tie to a neighbour's via deeper in its own
  territory (LP4X DDR drops the via). On our board both balls already have such a tie with a 0.73 way out; the 0.43 /
  0.47 numbers are the via's own lane, not the ball's.

## The 138 copper-class unconnected (DRC on pour 2, identical on pour 3)

None is an own big-supply via the fill misses. By kind: 74 are pads of parts parked off the board (the 19 `close`
capacitors and the DDR parts' capacitors, GND / VCC_DDR / the big supplies' pairs at y 29.6 or -32.5); 32 are VCC_DDR
L1 tracks round the DDR parts (no VCC_DDR on L3 there yet); 20 are GND L1 mesh pieces in the field (L2 / L5 are not
poured yet, so GND vias join nothing); 2 GND L6 capacitor pads in the field (C73, C89); the rest single
part-to-track pairs. Examples (BGA-centre mm): GND C1.2-C2.2 (-25.1, 29.5); VCC_DDR track-track (-22.7, -10.5) /
(-22.7, -12.1); GND mesh (-8.8, -8.8) / (-7.5, -8.8); GND C73.2 (5.1, -4.3) to track (4.2, -4.2); VDD_GPU C42.1
(-27.2, -32.5) to track (-1.0, 0.3).

## Official practices (EVB1, LP4X; `official.txt`)

1. Territory, not islands: each big supply's L3 copper is one piece that runs from its few balls near the centre straight
   to the field edge and on toward the PMIC: VCC_DDR the north-west quarter, VDD_CPU the north-east, VDD_NPU the east
   middle band, VDD_LOGIC the west middle band, VDD_GPU the south-west; outlines run 15-50 mm off the field.
2. Covers far more than its balls: of the ball positions a supply covers, 3-6 % are its own (VCC_DDR 11 of 182, VDD_CPU 6
   of 118, VDD_GPU 3 of 120, VDD_LOGIC 9 of 86, VDD_NPU 4 of 64); the rest are GND, signal and small-supply balls whose
   vias are cut out by the fill (antipad r 0.258 round 0.4/0.2 vias, 0.058 off the pad).
3. Gaps: zone outlines of two supplies 0.15-0.26 apart at the least, 0.26-0.6 typical; fills >= 0.205 apart, 0.4-0.76
   typical. Boundaries are 0/45/90 polylines with 45-degree steps.
4. Small-supply tracks on L3 (0.2-0.9 mm, e.g. HDMI/MIPI/PCIE AVDD): no big-supply outline covers them; they lie inside
   the whole-board GND zone (lowest priority) and the supply outline stops short of them; the fill keeps 0.1-0.2 from
   the track edge. Big supplies also use thin own L3 tracks (0.089-0.10) in the gaps between zones to reach a ball that
   sits in another zone (VCC_DDR, VDD_LOGIC, VDD_GPU, VDD_NPU, VDD_CPU_COM).
5. What no supply needs is GND: the south-east quarter (no big-supply ball, between the small-supply tracks) is GND from
   the whole-board zone (EVB1 27 mm² plus a small local PCIE30_AVDD_0V9 zone, LP4X 39 mm²), cut by the small-supply
   tracks into 3-4 pieces, each with its own GND vias.
