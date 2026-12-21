# DQ order inversions on Rockchip's official RK3568 boards, measured like our fan-out tool

2026-12-20. Measurement only: no tool, board, wiki or shape file changed. Scripts in
`docs/research/scripts/rk3568-official-dq-order/`; board dumps and per-line results stayed in the scratch folder
(`temp/pcb-scratch/dq-order-work/`, not committed: they hold official-board coordinates). No coordinates in this note;
nothing here is meant to be copied into our board data. Numbers are measured by a subagent script; the main session
did not spot-check them.

## 1. Sources

| short | what | where |
|---|---|---|
| Release zip | Rockchip `RK3568_OfficialRelease.zip` (131 MB) | `integration-rk3568@51ec652:rk3568_minsys/refs/RK3568_OfficialRelease.zip` (blob 75795d2) |
| DDR3P416 | `02_DDR Template/RK3568_Template_DDR3P416DD6_44X41_1066MHz/..._V10_20210129GXL.brd`: RK3568 + 4 × DDR3 x16 (H5TC4G63AFR), 2 on top, 2 on the bottom directly under them (clamshell, 2 ranks), 6 layers | in the release zip |
| DDR3 ECC | `02_DDR Template/RK3568_Template_DDR3P416_ECCP216_DD6_51x60_1056MHz/..._V10_20210201.brd`: 4 × DDR3 x16 data + 2 × x16 ECC, all clamshell pairs, 6 layers | in the release zip |
| EVB1 | `RK_EVB1_RK3568_DDR4P216SD6_V10_20200908GXL.brd`: 2 × DDR4 x16, top side, 6 layers | `integration-rk3568@51ec652:rk3568_minsys/refs/evb1/` |
| DDR4 templates | `DDR4P216SD6` (2 × x16, 6 layers), `DDR4P216SD4` (2 × x16, 4 layers), `DDR4P416DD6` (4 × x16 clamshell), `DDR4P216_ECCP116_SD6` (2 × x16 + 1 × x16 ECC) | in the release zip |
| LP4X | `RK3568_Template_LP4XD200P132SD6_43x28_1600MHz_V10_20210201.brd`: one 200-ball LPDDR4/4X | in the release zip; also `integration-rk3568@51ec652:rk3568_minsys/refs/official/...` |
| EVB1 sch | EVB1 schematic PDF, page 11 (DDR PHY) and page 25 (DDR4 parts) | `integration-rk3568@51ec652:rk3568_minsys/refs/evb1/RK_EVB1_RK3568_DDR4P216SD6_V10_20200908.pdf`, text layer read with pypdf |
| pins | RK3568 ball table (per ball: PHY name, DDR4 / LPDDR4 / DDR3 / LPDDR3 names) | `integration-rk3568@51ec652:rk3568_minsys/refs/pins.json` |
| tool | `_orders`, `_clockwise`, `inversions` | `origin/integration/fanout-tools@297a76d:Tools/KiCadDesignTools/planning/fanout/product.py` |
| ours | version G fan-out product | `probe/rk3568-tools@2828f2e:rk3568_ddr3_core/core/fan_assign.json` (read in the `rk3568-tools` worktree) |

Also in the release zip, not measured: `RK3568_Template_LP3D178P132SD6` (LPDDR3) and the NVR demo board
`RK_NVR_DEMO_RK3568_DDR4P216SD4_V12_20201221YWQ_final.brd` (DDR4; KiCad's Allegro importer had not finished after
more than 20 minutes and was stopped).

The .brd files were read with KiCad 10.0.8's Allegro importer from pcbnew Python (`D:\KiCad\bin\python.exe`,
`dump_ddr.py`, in memory, nothing saved; no `kicad-cli`). The zip members were extracted with Python `zipfile`
from `git cat-file blob 75795d2`.

## 2. Method

**Definition** (the tool's `_orders`): per byte group, the SoC-end points read clockwise round the SoC field centre,
cut at the widest angular gap; the memory-end points read clockwise round the memory field centre and reversed;
inversions = pairs of lines whose order differs between the two lists. DQS P and N count as two lines (11 lines a
byte), as in the tool; "DQS 1" columns drop the N line (10 lines).

**Byte group** = the SoC balls whose DDR3 name is `DDR3_DQ(8k..8k+7)`, `DDR3_DMk`, `DDR3_DQSk{P,N}` (`pins`), so
"byte k" means the same SoC balls on every board (for DDR4 / LPDDR4 boards the net names are the SoC's DDR4 /
LPDDR4 names of those balls). ECC = the `DDR3_ECC_*` balls.

**Where I had to deviate from the tool:**
1. *Points.* The tool takes each stub's end on the rim of its fan-out model (pad layer: half a pitch outside the
   outermost balls; inner layers: one pitch outside). A routed board has no stubs, so `measure.py` takes the shortest
   copper path of the net (tracks, T-joins, vias, pads; `measure.py` `Graph`) from the SoC pad to the memory pad and
   uses the point where it first leaves the SoC field box and where it last enters the memory field box. Field box =
   ball-centre box + half a pitch, in the package's own frame (affine fit of ball names to pad positions, residual
   ≤ 0.0002 mm on every part). Rerunning with the boxes grown by another half pitch ("at 1 pitch" columns) changes
   the counts by 0–2.
2. *Frame.* Both ends in board coordinates seen from the top (the tool uses the package frame, which is the same for
   a part on the top side; for a part on the bottom the top view is the one that tests planarity).
3. *Clamshell.* Each data net reaches two memories (top and bottom); counted per memory, so the tables have one row
   per (byte, memory).

**Nominal (no swap)** = the same ball positions with each memory ball taking the SoC net whose name has the same bit
index within the byte (DDR3: `DDR3_DQ(8k+i)` ↔ `DQLi` / `DQUi`; DDR4: `DDR4_DQLi_A` ↔ `DQLi`), the byte → lane
assignment kept as built. "Tool's swap" = the tool's own swap (`_orders`: the DQ nets, in the places they hold,
sorted by their rank at the far end; DM, DQS not moved) applied to the same positions; it leaves zero DQ–DQ
inversions, so it is the floor for DQ-only swapping.

**Memory ballouts.** DDR3 x16: E3 F7 F2 F8 H3 H8 G2 H7 = DQL0–7, E7 DML, F3 / G3 DQSL / DQSL#; D7 C3 C8 C2 A7 A2 B8 A3
= DQU0–7, D3 DMU, C7 / B7 DQSU / DQSU#. Checked against our U2 / U3 nets in `ours` (they follow the part symbol);
not checked against the H5TC4G63AFR datasheet. DDR4 x16 (G2 F7 H3 H7 H2 H8 J3 J7 = DQL0–7, E7 DML, G3 / F3 DQSL P / N;
A3 B8 C3 C7 C2 C8 D3 D7 = DQU0–7, E2 DMU, B7 / A7 DQSU P / N): checked against the symbol pin list on `EVB1 sch` p.25.
LPDDR4 200-ball: no checked ballout, so no swap / nominal figures for LP4X.

**How a remaining inversion is resolved**: the two paths are projected to the top view and every crossing point is
listed with the layers each line is on there and whether it lies in the SoC field, between the fields, or in the
memory field (`crossings_of`).

**Cross-check against the 2026-12-04 study** (`research/rk3568-official-fanout-measured@41fbc7c`,
`rk3568-evb1-dram-fanout-and-bus.md` 4.1, EVB1 = 0, 2, 10, 5): rerunning `measure.py` on EVB1 with that study's
frames (SoC box 21 × 21 mm, memory box 10 × 16 mm: `GROW = 1.4,1.4,1.6`) gives exactly 0, 2, 10, 5. With the tool's
rim (this note) EVB1 is 1, 6, 12, 6.

Commands (scratch folder; `<kicad python>` = `D:\KiCad\bin\python.exe`):

```
<kicad python> -I dump_ddr.py <board.brd> data/<b>.json
python -I measure.py data/<b>.json data/pins.json ddr3|ddr4|lp4 data/<b>_res.json [grow_soc,grow_mem_x,grow_mem_y]
python -I report.py <label> data/<b>_res.json data/<b>_res1p.json      # the tables below
python -I ours.py <fan_assign.json>                                      # our board, recounted by kind
```

## 3. DDR3 boards (same swap rules as ours: DQ swap inside a byte and whole-byte swap allowed, HDG p.14)

Layers: L1 = TOP, L4 = inner signal layer (S1), L6 = BOTTOM. "Vias per line" counts layer changes along the line's
path from SoC pad to memory pad. Remaining pairs by kind: DQ–DQ could have been removed by DQ swaps; pairs with DM
or DQS cannot (DM, DQS are not swapped on any official board).

### 3.1 DDR3P416 (4 × x16 clamshell)

| byte | memory (side) | lane | layers (lines) | vias per line (lines) | DQ swapped | inv. as built (DQS 2 / 1) | at 1 pitch | inv. no swap (DQS 2 / 1) | tool's swap, same balls | remaining pairs by kind | layers where they cross |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | U3100 (top) | DQL | L1 (9), L1-L4-L1 (2) | 0 (9), 2 (2) | 7 | 4 / 4 | 4 | 26 / 22 | 4 | DQ-DM 4 | L4/L1 4 |
| 0 | U3102 (bottom) | DQL | L1-L6 (9), L1-L4-L6 (2) | 1 (9), 2 (2) | 8 | 4 / 4 | 4 | 26 / 22 | 4 | DQ-DM 4 | L4/L1 4 |
| 1 | U3100 (top) | DQU | L1-L6-L1 (9), L1-L4-L1 (2) | 2 (11) | 6 | 3 / 2 | 3 | 28 / 23 | 2 | DQ-DM 1, DQ-DQ 1, DQS P-N 1 | L6/L1 2, L4/L1 1 |
| 1 | U3102 (bottom) | DQU | L1-L6 (9), L1-L4-L6 (2) | 1 (9), 2 (2) | 7 | 3 / 2 | 3 | 24 / 19 | 2 | DQ-DM 1, DQ-DQ 1, DQS P-N 1 | L6/L1 2, L4/L1 1 |
| 2 | U3101 (top) | DQU | L1-L6-L1 (8), L1-L4-L1 (3) | 2 (11) | 8 | 9 / 5 | 8 | 27 / 21 | 8 | DM-DQS 2, DQ-DM 1, DQ-DQ 1, DQ-DQS 4, DQS P-N 1 | L6/L1 6, L4/L1 3 |
| 2 | U3103 (bottom) | DQU | L1-L6 (8), L1-L4-L6 (3) | 1 (8), 2 (3) | 5 | 9 / 5 | 8 | 27 / 21 | 8 | same as above | L6/L1 6, L4/L1 3 |
| 3 | U3101 (top) | DQL | L1 (9), L1-L4-L1 (2) | 0 (9), 2 (2) | 6 | 3 / 3 | 4 | 27 / 23 | 2 | DQ-DM 2, DQ-DQ 1 | L4/L1 3 |
| 3 | U3103 (bottom) | DQL | L1-L6 (9), L1-L4-L6 (2) | 1 (9), 2 (2) | 7 | 3 / 3 | 4 | 23 / 19 | 2 | DQ-DM 2, DQ-DQ 1 | L4/L1 3, L6/L4 1 |

Mapping as built (SoC bit i of the byte → memory DQ):

- byte 0 → U3100 0>L0 1>L2 2>L4 3>L6 4>L5 5>L7 6>L1 7>L3; → U3102 0>L1 1>L3 2>L7 3>L5 4>L6 5>L4 6>L0 7>L2
- byte 1 → U3100 0>U4 1>U6 2>U0 3>U2 4>U1 5>U5 6>U3 7>U7; → U3102 0>U7 1>U5 2>U1 3>U3 4>U0 5>U6 6>U2 7>U4
- byte 2 → U3101 0>U2 1>U0 2>U4 3>U6 4>U7 5>U3 6>U5 7>U1; → U3103 0>U3 1>U1 2>U7 3>U5 4>U4 5>U2 6>U6 7>U0
- byte 3 → U3101 0>L0 1>L2 2>L4 3>L6 4>L7 5>L5 6>L3 7>L1; → U3103 0>L1 1>L3 2>L7 3>L5 4>L4 5>L6 6>L2 7>L0

Pairs still inverted (top chips; the bottom chips have the same pairs):

- byte 0: DM0 × DQ4, DQ5, DQ6, DQ7: DM0 runs on L4 under the four DQs on L1 (crossing between the fields; DQ5 also in
  the SoC field).
- byte 1: DQ9 × DQ11 (L1 / L6, between), DM1 × DQ8 (L4 / L1), DQS1 P × N (pair twisted, L6 / L1, between the fields
  and in the memory field).
- byte 2: the DQS2 pair × DQ18, DQ19, DM2, its own P × N; DQ20 × DQ18, DM2. All L1 against L6 or L4, between the fields
  (some also in the memory field).
- byte 3: DM3 × DQ30, DQ31 (DM3 on L4), DQ26 × DQ27 (L4 / L1).

Whole bytes: no byte moved to another chip; bytes 0, 1 → chip pair U3100 / U3102 lanes L, U; bytes 2, 3 → U3101 / U3103
lanes **U, L** (byte 2 on the upper lane, byte 3 on the lower one; the same on EVB1 and the DDR3 ECC template).

### 3.2 DDR3 ECC template (4 × x16 + 2 × x16 ECC, clamshell)

| byte | memory (side) | lane | layers (lines) | vias per line (lines) | DQ swapped | inv. as built (DQS 2 / 1) | at 1 pitch | inv. no swap (DQS 2 / 1) | tool's swap, same balls | remaining pairs by kind | layers where they cross |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | U3200 (top) | DQL | L1 (7), L1-L6-L1 (2), L1-L4-L1 (2) | 0 (7), 2 (4) | 6 | 3 / 2 | 4 | 31 / 26 | 3 | DM-DQS 1, DQ-DQS 1, DQS P-N 1 | L6/L1 1, L4/L1 2 |
| 0 | U3202 (bottom) | DQL | L1-L6 (8), L1-L4-L6 (2), L1-L6-L1-L6 (1) | 1 (8), 2 (2), 3 (1) | 7 | 3 / 2 | 4 | 27 / 22 | 3 | same | L6/L4 2, L6/L1 1, L4/L1 2 |
| 1 | U3200 (top) | DQU | L1-L4-L1 (8), L1-L6-L1 (3) | 2 (11) | 5 | 12 / 8 | 13 | 28 / 22 | 8 | DM-DQS 2, DQ-DM 2, DQ-DQ 4, DQ-DQS 3, DQS P-N 1 | L6/L4 11, L6/L1 2, L4/L1 1 |
| 1 | U3202 (bottom) | DQU | L1-L4-L6 (8), L1-L6 (3) | 1 (3), 2 (8) | 8 | 12 / 8 | 13 | 24 / 18 | 8 | same | L6/L4 11, L4/L1 1 |
| 2 | U3201 (top) | DQU | L1-L4-L1 (11) | 2 (11) | 8 | 8 / 5 | 8 | 24 / 19 | 6 | DQ-DM 1, DQ-DQ 2, DQ-DQS 4, DQS P-N 1 | L4/L1 8 |
| 2 | U3203 (bottom) | DQU | L1-L4-L6 (11) | 2 (11) | 5 | 8 / 5 | 8 | 24 / 19 | 6 | same | L4/L1 8 |
| 3 | U3201 (top) | DQL | L1-L4-L1 (11) | 2 (11) | 6 | 3 / 3 | 3 | 31 / 27 | 0 | DQ-DQ 3 | L4/L1 3 |
| 3 | U3203 (bottom) | DQL | L1-L4-L6 (11) | 2 (11) | 7 | 3 / 3 | 3 | 25 / 21 | 0 | DQ-DQ 3 | L4/L1 3 |
| ECC | U3204 (top) | DQL | L1-L6-L1 (5), L1-L4-L1 (4), L1 (2) | 0 (2), 2 (9) | 7 | 13 / 12 | 11 | 26 / 21 | 5 | DM-DQS 2, DQ-DM 2, DQ-DQ 8, DQ-DQS 1 | L6/L4 10, L6/L1 1, L4/L1 2 |
| ECC | U3205 (bottom) | DQL | L1-L6 (7), L1-L4-L6 (4) | 1 (7), 2 (4) | 6 | 13 / 12 | 11 | 26 / 23 | 5 | same | L6/L4 10, L6/L1 3, L4/L1 2 |

Mappings (top chips): byte 0 0>L0 1>L2 2>L4 3>L6 4>L7 5>L5 6>L3 7>L1; byte 1 0>U4 1>U6 2>U2 3>U0 4>U1 5>U5 6>U3 7>U7;
byte 2 0>U2 1>U0 2>U4 3>U6 4>U7 5>U3 6>U5 7>U1; byte 3 0>L0 1>L2 2>L4 3>L6 4>L7 5>L5 6>L3 7>L1; ECC 0>L4 1>L1 2>L7
3>L2 4>L0 5>L6 6>L3 7>L5. Bytes 2 and 3 have the same in-byte mapping as on DDR3P416 (byte 0 differs in 4 bits,
byte 1 in 2). In byte 1 and the ECC byte the remaining DQ–DQ pairs (4 and 8) run on L4 against L6 between the fields: the
board did not sort those DQs and crosses them by layer instead.

### 3.3 Summary, DDR3 boards against ours

| board | byte | inv. no swap | inv. as built | tool's swap on same balls | DQ swapped (of 8) | DQS 1: built |
|---|---|---|---|---|---|---|
| DDR3P416 (top / bottom chip) | 0 / 1 / 2 / 3 | 26 / 28 / 27 / 27 · 26 / 24 / 27 / 23 | 4 / 3 / 9 / 3 (both chips) | 4 / 2 / 8 / 2 | 7 / 6 / 8 / 6 · 8 / 7 / 5 / 7 | 4 / 2 / 5 / 3 |
| DDR3 ECC (top / bottom) | 0 / 1 / 2 / 3 / ECC | 31 / 28 / 24 / 31 / 26 · 27 / 24 / 24 / 25 / 26 | 3 / 12 / 8 / 3 / 13 (both) | 3 / 8 / 6 / 0 / 5 | 6 / 5 / 8 / 6 / 7 · 7 / 8 / 5 / 7 / 6 | 2 / 8 / 5 / 3 / 12 |
| ours, version G (stubs only, not routed) | 0 / 1 / 2 / 3 | 35 / 25 / 34 / 30 | — (tool's proposal:) 4 / 13 / 5 / 3 | 4 / 13 / 5 / 3 | 8 / 7 / 7 / 6 | 2 / 8 / 3 / 1 |

Ours by kind (`ours.py`, `ours`): before swaps byte 0 DQ-DQ 21, DQ-DQS 10, DQ-DM 3, DQS P-N 1; byte 1 DQ-DQ 12, DQ-DQS 10,
DQ-DM 3; byte 2 DQ-DQ 19, DQ-DQS 10, DQ-DM 4, DQS P-N 1; byte 3 DQ-DQ 15, DQ-DQS 10, DQ-DM 4, DQS P-N 1. After the
proposed swaps: byte 0 DQ-DQS 2, DQ-DM 1, P-N 1; byte 1 DQ-DQS 10, DQ-DM 3; byte 2 DQ-DQS 2, DQ-DM 2, P-N 1; byte 3
DQ-DQS 2, P-N 1. Our stubs are at the fan-out rim on L1 / L6; there is no bus yet, so no vias-per-line figure.

Readings (inferences from the tables):

- Without swaps the official DDR3 geometry gives 23–31 inversions a byte, the same range as ours (25–35).
- Rockchip swaps 5–8 of 8 DQ per byte per chip. The result is at or near the tool's floor: equal to it in 2 of 9
  bytes (byte 0 on both templates), 1–4 above it in 6 (bytes 1–3 of both), 8 above it in the ECC byte. So Rockchip did
  not always sort the DQs fully; the leftover DQ–DQ pairs are crossed on another layer.
- What is left after swapping is mostly lines that cannot be swapped: DM and DQS. On DDR3P416 byte 0 all 4 are DM0
  against DQ, and DM0 is one of the two lines that run on L4. Our byte 1 is the same kind (13 = 10 DQ–DQS + 3 DQ–DM)
  but larger: in our byte 1 the DQS pair and DM end up in the wrong place relative to the DQs, which a DQ swap cannot
  change.
- Every remaining pair crosses where the two lines are on different layers (L4 or L6 against L1), mostly between the
  two fields; no official DDR3 pair is resolved without a layer difference (no "no projected crossing" case on DDR3).
- In clamshell, one SoC-side swap serves both chips: top and bottom chip give the same inversions for every byte
  (the bottom chip's mapping is the mirror of the top's).
- Rockchip does not keep the write-levelling prime DQ on DQ0 / DQ8: SoC byte 1 bit 0 lands on DQU4 (DDR3P416 top),
  DQU7 (bottom); byte 0 bit 0 lands on DQL1 on the bottom chips. Inference: the RK PHY does not rely on the DRAM's prime DQ.

## 4. Other memory types (kept apart: different swap rules)

Rockchip's own rule for these, on `EVB1 sch` p.11 next to the SoC's DDR ball names: "Note: Except DDR3, other DQ
sequences can not be swap" and "Note: Sequences can not be swap". So for DDR4 / LPDDR4 the "as built" equals the
SoC's own per-type names, and "tool's swap" is not an allowed option there; it is shown only as a geometric floor.

### 4.1 DDR4

| board | byte → memory, lane | layers (lines) | DQ swapped vs SoC's DDR4 names | inv. as built (DQS 2 / 1) | at 1 pitch | tool's swap (not allowed) | remaining pairs by kind |
|---|---|---|---|---|---|---|---|
| EVB1 | 0 → U3300 DQL | L1 (9), L1-L6-L1 (2) | 0 | 1 / 1 | 1 | 1 | DM-DQS 1 |
| EVB1 | 1 → U3300 DQU | L1-L6-L1 (11) | 0 | 6 / 4 | 8 | 3 | DQ-DQ 3, DQ-DQS 2, DM-DQS 1 |
| EVB1 | 2 → U3301 DQU | L1-L6-L1 (11) | 0 | 12 / 8 | 12 | 9 | DQ-DQS 6, DQ-DQ 3, DM-DQS 2, DQ-DM 1 |
| EVB1 | 3 → U3301 DQL | L1 (9), L1-L6-L1 (2) | 0 | 6 / 4 | 6 | 6 | DM-DQS 2, DQ-DM 2, DQ-DQS 2 |
| DDR4P216SD6 template | 0 / 1 / 2 / 3 | as EVB1 | 0 | 1 / 6 / 12 / 2 (byte 3: 10 lines, DML_B's copper is not connected to the SoC ball in the import) | 1 / 8 / 12 / 2 | 1 / 3 / 9 / 2 | as EVB1 |
| DDR4P216SD4 template (4 layers) | 0 / 1 / 2 / 3 | as EVB1 | 0 | 1 / 6 / 12 / 6 | 1 / 8 / 12 / 6 | 1 / 3 / 9 / 6 | as EVB1 |
| DDR4P416DD6 (clamshell), top chips | 0 / 1 / 2 / 3 | L1 and L1-L4-L1 / L1-L6-L1 | 0 | 5 / 7 / 13 / 5 (DQS 1: 3 / 4 / 9 / 5) | 4 / 9 / 12 / 5 | 4 / 4 / 8 / 3 | DQ-DQ 1 / 3 / 5 / 2, rest DM, DQS |
| DDR4P416DD6, bottom chips | 0 / 1 / 2 / 3 | L1-L6, L1-L4-L6 | 8 each (pairwise 0↔1, 2↔3, 4↔5, 6↔7) | 5 / 7 / 13 / 5 (same as top) | | | no swap would give 49 / 49 / 47 / 43 |
| DDR4 ECC template | 0 / 1 / 2 / 3 / ECC | L1, L1-L4-L1, L1-L6-L1 | 0 | 1 / 10 / 9 / 4 / 6 | 0 / 12 / 9 / 4 / 6 | 0 / 8 / 6 / 2 / 6 | 2 pairs in byte 3 have no projected crossing |

- EVB1 and the DDR4P216SD6 / SD4 templates give the same counts byte for byte: EVB1's DDR area is the template's.
- The DDR4 clamshell bottom chips swap every DQ pairwise against the SoC's DDR4 names, although the schematic note says
  DDR4 sequences cannot be swapped. Inference: this is the mirrored second rank's fixed pairing, not a free swap.

### 4.2 LPDDR4X (LP4X template, one 200-ball part)

| byte (SoC LPDDR4 names) | layers (lines) | vias per line | inv. as built (DQS 2 / 1) | at 1 pitch | remaining pairs by kind |
|---|---|---|---|---|---|
| 0 (DQ0–7_A) | L1 (7), L1-L6-L1 (4) | 0 (7), 2 (4) | 4 / 2 | 2 | DQ-DQS 3, DM-DQS 1 |
| 1 (DQ8–15_A) | L1-L6-L1 (8), L1 (3) | 2 (8), 0 (3) | 6 / 5 | 6 | DQ-DQ 4, DM-DQS 2 |
| 2 (DQ0–7_B) | L1-L6-L1 (8), L1 (3) | 2 (8), 0 (3) | 14 / 11 | 14 | DQ-DQ 8, DQ-DQS 5, DQ-DM 1 |
| 3 (DQ8–15_B) | L1 (7), L1-L6-L1 (4) | 0 (7), 2 (4) | 14 / 11 | 13 | DQ-DQ 4, DQ-DQS 4, DQ-DM 4, DM-DQS 2 |

No swap or nominal figures (no checked 200-ball ballout). All remaining pairs cross L1 against L6 between the fields,
except one pair in byte 2 with no projected crossing.

## 5. What could not be measured

- NVR demo board (DDR4): import did not finish; stopped. LPDDR3 template: not run (not DDR3, no checked ballout).
- LP4X: swaps and "no swap" counts (ballout not checked).
- DDR4P216SD6 template byte 3: one line (DML_B) not traced.
- The DDR3 ballout was checked against our own symbol's nets, not against the template's DRAM datasheet or schematic
  (the templates have only OrCAD `.DSN` files, not read).
- Whether an inverted pair's crossing is a deliberate layer change or just two lines that are on different layers
  anyway is not separated: the tables give the layers at the crossing.

## 6. Against the wiki (main@858bfe6)

- `docs/wiki/ddr3-routing.md`, 未核对: "瑞芯微的 DDR3 模板或 DDR3 参考板：…本地和网上都没找到；官方包只有 LPDDR4X 模板."
  Contradicted: the release zip committed on `integration-rk3568` holds two DDR3 templates (DDR3P416DD6, DDR3P416_ECCP216),
  four DDR4 templates, an LPDDR3 template and the NVR demo board besides the LP4X template; only part of the zip was
  unpacked into `refs/official/`. The same claim is in `research/rk3568-ddr3-layout-requirements` §8.
- `docs/wiki/ddr3-routing.md`, 数据线换位: "EVB1 每组的线序颠倒数 … 0、2、10、5". Reproduced exactly with that study's
  frames; with the fan-out tool's definition (field rim) EVB1 is 1, 6, 12, 6. The 12-04 comparison "换位以后一致" set
  EVB1 (wide frames) against our tool's counts (rim); like for like the official counts are somewhat higher.
- Not in the wiki: Rockchip's own note that only DDR3 allows DQ swapping (`EVB1 sch` p.11); the official DDR3 templates'
  measured swap tables and the fact that DM and DQS are never swapped there; bytes 2 / 3 going to the upper / lower lane
  of the second chip on every official DDR3 and DDR4 board.
