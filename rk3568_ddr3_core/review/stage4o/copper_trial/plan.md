# Copper trial, step 1: the plan of U1's L3 supply copper (version F products)

Text first (PWR-7); the sketch is `trial.sketch` (written by `scripts/plan_l3.py`, data `plan_data.json`, this file by
`scripts/plan_md.py`). **Scratch only**: the board folder's `copper.sketch`, `core/*` and board are not changed; the
zones go on the copy `E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/`.

Frame: sketch mm = board mm − origin (100, 100) (the board's local frame, as the review pictures); U1 at board (126.475, 126.475) =
local (26.475, 26.475), rotation 0; block mm (the products' frame) = local − (26.475, 26.475). Ball region = the rule area `BGA_SOC`
(read from the board: a 4-point polygon, block mm [-10.5, -10.5, 10.5, 10.5], local (15.975, 15.975)–(36.975, 36.975)).

## Where the shapes come from, and every change to them

1. **The product holds no polygon.** `fan_assign.json` `bga.U1.outlines` gives per (net, layer) only `area`, `pieces`,
   `holes`, `closed`. The L3 polygons are rebuilt from the plan file the solver read (`core/fan_plan.toml`, the L3
   `[[bga.U1.block]]` `rects`), with the tool's own union (`planning.fanout.outline.pieces`, other nets' rects as
   obstacles, exactly as `planning.fanout.neck` calls it). The rebuilt areas equal the product's to 4 decimals
   (table below): the shapes are the product's. Every L3 territory is a union of axis-parallel rectangles; the union
   needed no closing (`closed` = [] in the product and in the rebuild); 1 piece each, no holes.
2. **Clipping to the ball region: nothing to clip.** Every rect lies within ±10.4 of U1's centre, inside `BGA_SOC` (±10.5).
3. **The territories touch each other** (VCC_DDR | VDD_CPU along x = 0, etc.). The product's meaning: `gap = 0.2` on
   every L3 block, and the planner's `Region` keeps *half the gap* off an edge shared with another net
   (`planning/fanout/neck.py` `Region`). Pass 1 pulls each territory back by 0.1 mm (square dilation of the other
   nets' territories: edges stay at 0 / 90°).
4. **Pass 2, corners (smallest change beyond the product).** At a T junction or corner the half offsets leave less
   than the gap (√2 × 0.1 = 0.141 at a corner; `cu_sketch check` refused the pass-1 sketch with 3 `[gap]` errors at
   (23.825, 25.875), (29.450, 24.475), (26.525, 28.475)). There the later net (order VCC_DDR, VDD_CPU, VDD_LOGIC,
   VDD_GPU, VDD_NPU) gives up the cells within the gap (Chebyshev, so ≥ 0.2 Euclidean) of the earlier nets. Cut:

   | Net | Square cut (local mm) | mm² | Because of |
   |---|---|---|---|
   | VDD_LOGIC | (23.875, 25.925)–(23.975, 26.025) | 0.01 | VCC_DDR |
   | VDD_GPU | (23.675, 27.125)–(23.775, 27.225) | 0.01 | VDD_LOGIC |
   | VDD_GPU | (26.375, 28.525)–(26.475, 28.625) | 0.01 | VDD_LOGIC |
   | VDD_NPU | (29.5, 24.525)–(29.6, 24.625) | 0.01 | VDD_CPU |

5. **Sketch parameters that differ from the tool's defaults or from the profile** (each a change, listed):
   - `gap 0.2`: the planner's block gap. **Profile C and `DESIGN.md` 本板取值 say 0.5 mm between L3 blocks (PWR-8).** With
     0.5 each territory would lose 0.25 mm along every shared edge, i.e. most of a 0.325 mm half-pitch step, and the
     planner's necks (`power[].least` 0.75 mm, its `neck` 0.6) were computed with 0.2. Kept the product's 0.2; the
     conflict is a finding (README).
   - `minedge 0.1` (default 0.2): pass 1 on the planner's 0.325 mm rect steps leaves edges of 0.100 and 0.125 mm
     (`cu_sketch check` gave 6 `[short-edge]` errors with the default). Not smoothing them: that would change the shape.
   - `area BGA_SOC minwidth=0.1 layers=L3`: `DESIGN.md` 本板取值 "L3 在 SoC 规则区内的最小铜宽 0.10 mm". The zones are
     written with minimum width 0.1.
   - `plane_clearance`: left at the default 0.127. The rule file's 0.09 clearance in `BGA_SOC` (`bga_clearance`)
     excludes zones (`A.Type != 'Zone'`), so the fill keeps the PWR net class's 0.127 from other nets' vias whatever
     the zone says. **Expected consequence** (to be measured after the fill): between two other-net 0.30 mm vias
     0.65 mm apart the L3 copper is 0.65 − 2 × (0.15 + 0.127) = 0.096 mm, below the zone's 0.10 minimum width: those
     passages fill empty. The planner's neck model used 0.09 / hole clearance 0.2 (0.10 mm left).
6. **No L3 track of any net touches any of the five polygons** (the L3 fan-out leads of the small supplies run
   outside the territories), so no piece is cut by a track. Other nets' **vias** inside the polygons get the
   zone clearance (counted per polygon below).

## Areas

| Net | Product `outlines` area mm² | Rebuilt union mm² | After pass 1 | Trial polygon (after pass 2) | Pieces | Planner's least neck (`power[].least`, mm) |
|---|---|---|---|---|---|---|
| VCC_DDR | 95.3794 | 95.3794 | 93.9494 | 93.9494 | 1 | 0.75 |
| VDD_CPU | 86.0844 | 86.0844 | 84.0144 | 84.0144 | 1 | 0.7192 |
| VDD_LOGIC | 28.8356 | 28.8356 | 26.2256 | 26.2156 | 1 | 0.7192 |
| VDD_GPU | 25.7725 | 25.7725 | 25.1125 | 25.0925 | 1 | 0.7192 |
| VDD_NPU | 11.9356 | 11.9356 | 10.2556 | 10.2456 | 1 | 0.65 |

## Per polygon: what it must join, what lies inside

### `vcc_ddr_L3` — VCC_DDR on L3, 93.9494 mm², 18 vertices

Outline (local mm): 17.375,16.075  26.375,16.075  26.375,21.375  27.025,21.375  27.025,22.475  26.375,22.475  26.375,23.45  26.05,23.45  26.05,23.775  25.6,23.775  25.6,23.45  24.1,23.45  24.1,25.075  23.775,25.075  23.775,25.825  16.075,25.825  16.075,17.375  17.375,17.375

- **The net's vias it must join: 12 inside, 0 of the net's vias in `BGA_SOC` outside it.**
  - (24.525, 22.575) 0.3 mm, plane — balls H11 H12 J12
  - (23.875, 24.525) 0.3 mm, plane — balls M10
  - (23.225, 23.225) 0.3 mm, fill (no ball: fill / part via)
  - (25.175, 22.575) 0.3 mm, fill (no ball: fill / part via)
  - (23.55, 22.9) 0.3 mm, plane — balls K10
  - (24.525, 23.225) 0.3 mm, fill (no ball: fill / part via)
  - (23.55, 21.925) 0.3 mm, plane — balls H9
  - (25.825, 23.225) 0.3 mm, plane — balls J14
  - (25.825, 22.575) 0.3 mm, plane — balls H14
  - (26.475, 21.925) 0.3 mm, fill (no ball: fill / part via)
  - (22.575, 24.525) 0.3 mm, plane — balls M9
  - (23.875, 23.225) 0.3 mm, fill (no ball: fill / part via)
- **The net's balls (14): through their own via inside 9** (H11 H12 H14 H9 J12 J14 K10 M10 M9); **through L1 fan-out tracks to a via inside 5** (H15 J11 J9 L10 L9); **none 0**.
- **Other nets' vias inside: 74** (they get the zone clearance): GND 42, DDR3_A15 1, DDR_A0 1, DDR_A1 1, DDR_A10 1, DDR_A12 1, DDR_A2 1, DDR_A3 1, DDR_BA0 1, DDR_BA1 1, DDR_BA2 1, DDR_CASN 1, DDR_CS0N 1, DDR_DM0 1, DDR_DM1 1, DDR_DM2 1, DDR_DQ10 1, DDR_DQ11 1, DDR_DQ13 1, DDR_DQ14 1, DDR_DQ15 1, DDR_DQ18 1, DDR_DQ19 1, DDR_DQ23 1, DDR_DQ7 1, DDR_ODT0 1, DDR_RASN 1, DDR_RESETN 1, DDR_RZQ 1, DDR_VREFOUT 1, DDR_WEN 1, VCCA_1V8 1, VCC_3V3 1.
- Other nets' vias outside whose pad crosses the edge: 7 (GND 6, VDDA_0V9 1).
- L3 tracks touching it: other nets 0, own 0.

### `vdd_cpu_L3` — VDD_CPU on L3, 84.0144 mm², 32 vertices

Outline (local mm): 26.575,16.075  35.575,16.075  35.575,17.375  36.875,17.375  36.875,24.425  32,24.425  32,24.2  30.375,24.2  30.375,23.875  29.725,23.875  29.725,24.2  29.4,24.2  29.4,24.425  28.325,24.425  28.325,25.075  27.225,25.075  27.225,24.75  26.7,24.75  26.7,25.075  26.575,25.075  26.575,24.75  26.25,24.75  26.25,24.425  25.925,24.425  25.925,23.975  26.25,23.975  26.25,23.65  26.575,23.65  26.575,22.675  27.225,22.675  27.225,21.175  26.575,21.175

- **The net's vias it must join: 9 inside, 0 of the net's vias in `BGA_SOC` outside it.**
  - (27.125, 23.225) 0.3 mm, fill (no ball: fill / part via)
  - (27.45, 22.575) 0.3 mm, plane — balls J15
  - (28.425, 23.225) 0.3 mm, plane — balls K17 K18
  - (27.775, 23.225) 0.3 mm, fill (no ball: fill / part via)
  - (27.125, 23.875) 0.3 mm, fill (no ball: fill / part via)
  - (27.125, 24.525) 0.3 mm, fill (no ball: fill / part via)
  - (27.775, 23.875) 0.3 mm, plane — balls L16 L17
  - (26.475, 23.875) 0.3 mm, plane — balls L15
  - (28.425, 23.875) 0.3 mm, fill (no ball: fill / part via)
- **The net's balls (10): through their own via inside 6** (J15 K17 K18 L15 L16 L17); **through L1 fan-out tracks to a via inside 4** (K15 K16 L18 M17); **none 0**.
- **Other nets' vias inside: 64** (they get the zone clearance): GND 22, DDR_DM3 1, DDR_DQ21 1, DDR_DQ22 1, DDR_DQ30 1, EDP_TX_AUXP 1, EMMC_D1 1, EMMC_D3 1, EMMC_D5 1, EMMC_D6 1, EMMC_RSTN 1, FSPI_CS0N 1, FSPI_D0 1, FSPI_D1 1, I2C3_SCL_M0 1, I2C3_SDA_M0 1, I2S1_LRCK_RX_M0 1, I2S1_SDO1_M0 1, I2S1_SDO2_M0 1, I2S2_LRCK_RX_M0 1, I2S2_LRCK_TX_M0 1, I2S2_MCLK_M0 1, I2S2_SCLK_RX_M0 1, I2S2_SCLK_TX_M0 1, I2S2_SDI_M0 1, I2S2_SDO_M0 1, SARADC_VIN1 1, SARADC_VIN5 1, SARADC_VIN6 1, SARADC_VIN7 1, SDMMC0_D0 1, SDMMC0_D1 1, SDMMC0_D2 1, SDMMC0_D3 1, SDMMC1_DET 1, SDMMC1_PWREN 1, USB3_OTG0_ID 1, VCCA_1V8 1, VCCIO4 1, VCCIO_ACODEC 1, VCCIO_FLASH 1, VCCIO_SD 1, VCC_1V8 1.
- Other nets' vias outside whose pad crosses the edge: 14 (GND 10, EDP_TX_AUXN 1, USB3_OTG0_VBUSDET 1, VCC_3V3 1, VDD_CPU_COM 1).
- L3 tracks touching it: other nets 0, own 0.

### `vdd_logic_L3` — VDD_LOGIC on L3, 26.2156 mm², 34 vertices

Outline (local mm): 24.3,23.65  25.4,23.65  25.4,23.975  25.725,23.975  25.725,24.625  26.05,24.625  26.05,24.95  26.375,24.95  26.375,25.275  26.9,25.275  26.9,24.95  27.025,24.95  27.025,25.275  28.325,25.275  28.325,26.575  31.125,26.575  31.125,25.925  36.875,25.925  36.875,27.775  28.425,27.775  28.425,28.1  27.45,28.1  27.45,28.425  26.575,28.425  26.575,26.375  25.075,26.375  25.075,27.675  23.975,27.675  23.975,27.025  23.875,27.025  23.875,26.025  23.975,26.025  23.975,25.275  24.3,25.275

- **The net's vias it must join: 7 inside, 0 of the net's vias in `BGA_SOC` outside it.**
  - (27.775, 26.475) 0.3 mm, plane — balls P16
  - (24.525, 27.125) 0.3 mm, plane — balls R12 T12
  - (25.175, 25.825) 0.3 mm, plane — balls N13
  - (27.125, 25.825) 0.3 mm, plane — balls N16 P16
  - (25.175, 23.875) 0.3 mm, plane — balls L12
  - (27.125, 27.125) 0.3 mm, plane — balls R16 T16
  - (24.525, 24.525) 0.3 mm, plane — balls L12
- **The net's balls (10): through their own via inside 8** (L12 N13 N16 P16 R12 R16 T12 T16); **through L1 fan-out tracks to a via inside 2** (M12 P13); **none 0**.
- **Other nets' vias inside: 22** (they get the zone clearance): GND 13, VCCA_1V8 2, VDDA_0V9 2, MULTI_PHY0_REFCLKN 1, MULTI_PHY0_REFCLKP 1, MULTI_PHY1_REFCLKN 1, MULTI_PHY1_REFCLKP 1, PCIE30_RESREF 1.
- Other nets' vias outside whose pad crosses the edge: 24 (GND 15, VDDA_0V9 3, USB_AVDD_1V8 2, USB3_HOST1_DM 1, USB3_HOST1_DP 1, USB_AVDD_0V9 1, VDD_CPU_COM 1).
- L3 tracks touching it: other nets 0, own 0.

### `vdd_gpu_L3` — VDD_GPU on L3, 25.0925 mm², 16 vertices

Outline (local mm): 25.275,26.575  26.375,26.575  26.375,28.625  26.475,28.625  26.475,28.75  25.5,28.75  25.5,30.7  25.825,30.7  25.825,36.875  23.225,36.875  23.225,27.125  23.675,27.125  23.675,27.225  23.775,27.225  23.775,27.875  25.275,27.875

- **The net's vias it must join: 4 inside, 0 of the net's vias in `BGA_SOC` outside it.**
  - (25.825, 27.775) 0.3 mm, plane — balls U13
  - (24.525, 28.425) 0.3 mm, plane — balls U11
  - (25.825, 27.125) 0.3 mm, plane — balls R13 T13
  - (25.825, 28.425) 0.3 mm, plane — balls U13
- **The net's balls (5): through their own via inside 4** (R13 T13 U11 U13); **through L1 fan-out tracks to a via inside 1** (U12); **none 0**.
- **Other nets' vias inside: 27** (they get the zone clearance): GND 16, VCC_3V3 3, MIPI_CSI_RX_D2N 1, MIPI_CSI_RX_D2P 1, MIPI_CSI_RX_D3N 1, MIPI_CSI_RX_D3P 1, MIPI_DSI_TX1_D2N 1, MIPI_DSI_TX1_D2P 1, MIPI_DSI_TX1_D3N 1, MIPI_DSI_TX1_D3P 1.
- Other nets' vias outside whose pad crosses the edge: 6 (GND 6).
- L3 tracks touching it: other nets 0, own 0.

### `vdd_npu_L3` — VDD_NPU on L3, 10.2456 mm², 12 vertices

Outline (local mm): 29.6,24.525  29.725,24.525  29.725,24.85  32,24.85  32,24.625  36.875,24.625  36.875,25.725  30.925,25.725  30.925,26.375  28.525,26.375  28.525,24.625  29.6,24.625

- **The net's vias it must join: 4 inside, 0 of the net's vias in `BGA_SOC` outside it.**
  - (29.075, 25.825) 0.3 mm, plane — balls P18 P19
  - (29.725, 25.175) 0.3 mm, fill (no ball: fill / part via)
  - (29.725, 25.825) 0.3 mm, fill (no ball: fill / part via)
  - (29.075, 25.175) 0.3 mm, plane — balls M19 N19
- **The net's balls (5): through their own via inside 4** (M19 N19 P18 P19); **through L1 fan-out tracks to a via inside 1** (P20); **none 0**.
- **Other nets' vias inside: 1** (they get the zone clearance): GND 1.
- Other nets' vias outside whose pad crosses the edge: 16 (GND 6, USB_AVDD_1V8 2, VDDA_0V9 2, EDP_TX_AUXN 1, USB3_HOST1_DM 1, USB3_HOST1_DP 1, USB3_OTG0_VBUSDET 1, USB_AVDD_0V9 1, VCC_3V3 1).
- L3 tracks touching it: other nets 0, own 0.

## U2 / U3 (the DDR3 chips)

- U2: the product has no `outlines` (keys: outlines absent); `core/fan_plan.toml` has no `[[bga.U2.block]]`. Supply nets of its balls (ground left out; the VREF nets are fanned out as signals): DDR_VREFCA (signal, 1 balls), DDR_VREFOUT (signal, 1 balls), VCC_DDR (plane, 18 balls). **Not planned by the solver; nothing drawn.**
- U3: the product has no `outlines` (keys: outlines absent); `core/fan_plan.toml` has no `[[bga.U3.block]]`. Supply nets of its balls (ground left out; the VREF nets are fanned out as signals): DDR_VREFCA (signal, 1 balls), DDR_VREFOUT (signal, 1 balls), VCC_DDR (plane, 18 balls). **Not planned by the solver; nothing drawn.**
