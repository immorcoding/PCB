# Version F: the SoC's supply nets (U1), one row each

Every number from the products: `scripts/supply_table.py core/fan_assign.json core/fan_geom.json board.toml`
(`supply_table.csv` the same). U1 only (VCC_DDR's DRAM side not counted). Columns:

- **补孔前 / 补孔后过孔**: `fan_assign.json` `fill.nets` (only the [[plane]] nets are filled); the small supplies:
  their vias in `fan_geom.json` (no fill). "器件多出的孔" = `more_vias` (issue 252: a part's via beyond the ball's
  own), included in the counts.
- **画出的铜**: tracks of the net in `fan_geom.json` by role, mm (lead = track end out of the field, bone =
  dog-bone, tie / lattice / mesh / link = L1 joins of plane balls, fill = a fill via's join, cap = a back-side part's
  stub, join = two balls on one track), plus the L6 pad blocks (zones the draw step writes).
- **只规划、没画的**: the L3 territory of a large supply (`fan_assign.json` `outlines`; no copper is drawn on L3,
  the pour is stage 5). Ground: L2 / L5 and the outer pours, not in the products. Small supplies: the copper past the
  track end (stage 5), not in the products.
- **≥ 0.2 占比**: share of the net's drawn track length at ≥ 0.2 mm, all roles and leads only (leads to the track
  end, inside and outside the field; the 94.0 % of `counts.md` is the geometry report's field-only figure for all
  41 small-supply balls together).
- **附近剩下的孔位**: the fill's candidate sites not filled, by reason (`fill.nets[net].not`: edge = outermost row,
  part = a back-side part, track = a track, block = outside the net's block, neck = below a block's neck) and
  `untried`; the products give no free-site count for the small supplies (无数据).
- **Not the planner's plain output**: `core/fan_plan.toml` (the L3 blocks and reserved sites behind the "只规划"
  column) has 14 reserved sites removed by hand (`OPEN.md` #84, issue 261).

| 网络 | 球的种类（产物 kind） | 球 | 补孔前过孔 | 补孔后过孔 | 其中器件多出的孔（more_vias） | 画出的线 mm | 画出的铜（按角色，mm） | 只规划、没画的 | 最窄画出线宽 | ≥ 0.2 的长度占比（全部画线） | ≥ 0.2 占比（只算线头） | 上面的背面件 | 附近剩下的孔位 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GND | plane 209 | 209 | 136 | 181 | 16 | 378.0 | lattice 205.4；bone 86.1；tie 46.9；mesh 23.4；cap 7.8；link 5.7；fill 2.8 | 地：L2 / L5 整层和外层铺地（阶段 5），扇出产物里没有 | 0.09 | 97.1 % | —（没有线头） | 63：C26 C28 C29 C30 C33 C34 C35 C36 C37 C40 C41 C42 C45 C46 C49 C50 C51 C52 C53 C54 C55 C56 C57 C58 C59 C60 C61 C62 C63 C64 C65 C66 C67 C70 C72 C73 C74 C75 C79 C80 C82 C83 C84 C85 C86 C87 C88 C89 C90 C91 C92 C94 C95 C98 C99 C100 C101 C102 C104 C105 R3 R8 R9 | 补孔未用的候选 276（edge 36、neck 6、part 25、track 209）；未试 0 |
| VCC_DDR | plane 14 | 14 | 7 | 12 | 0 | 34.2 | lattice 22.5；tie 4.6；bone 4.6；mesh 1.8；cap 0.7；L6 垫块 1 块 7.60 mm² | L3 分区 1 块 95.38 mm² | 0.1234 | 98.0 % | —（没有线头） | 6：C25 C49 C50 C51 C52 C53 | 补孔未用的候选 18（block 4、part 5、track 9）；未试 0 |
| VDD_CPU | plane 10 | 10 | 4 | 9 | 0 | 18.7 | lattice 9.7；tie 4.6；bone 3.0；mesh 1.4；L6 垫块 1 块 5.07 mm² | L3 分区 1 块 86.08 mm² | 0.254 | 100.0 % | —（没有线头） | 3：C28 C29 C30 | 补孔未用的候选 7（block 5、part 2）；未试 0 |
| VDD_LOGIC | plane 10 | 10 | 7 | 7 | 2 | 11.9 | bone 4.6；lattice 3.7；tie 1.8；mesh 1.4；cap 0.4；L6 垫块 2 块 5.82 mm² | L3 分区 1 块 28.84 mm² | 0.254 | 100.0 % | —（没有线头） | 5：C33 C34 C35 C36 C37 | 补孔未用的候选 11（block 4、part 5、track 2）；未试 0 |
| VDD_GPU | plane 5 | 5 | 4 | 4 | 1 | 7.8 | lattice 3.2；bone 2.3；tie 0.9；mesh 0.9；cap 0.5；L6 垫块 1 块 2.53 mm² | L3 分区 1 块 25.77 mm² | 0.254 | 100.0 % | —（没有线头） | 3：C40 C41 C42 | 补孔未用的候选 7（block 5、part 1、track 1）；未试 0 |
| VDD_NPU | plane 5 | 5 | 2 | 4 | 0 | 5.5 | lattice 2.3；bone 1.8；tie 0.9；mesh 0.5；L6 垫块 1 块 2.54 mm² | L3 分区 1 块 11.94 mm² | 0.254 | 100.0 % | —（没有线头） | 2：C45 C46 | 补孔未用的候选 3（block 3）；未试 0 |
| MIPI_AVDD_0V9 | track 3 | 3 | 3 | 3 | 0 | 27.3 | lead 25.5；bone 1.4；cap 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.09 | 91.5 % | 90.9 % | 3：C54 C55 C56 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| MIPI_AVDD_1V8 | track 3 | 3 | 3 | 3 | 0 | 24.7 | lead 23.3；bone 1.4 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.14 | 99.4 % | 99.4 % | 3：C57 C58 C59 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| USB_AVDD_0V9 | track 2 | 2 | 3 | 3 | 1 | 15.3 | lead 14.0；bone 1.4 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 2：C60 C61 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| USB_AVDD_1V8 | track 2 | 2 | 3 | 3 | 1 | 15.2 | lead 13.8；bone 1.4 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 2：C62 C63 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCC3V3_PMU | track 2 | 2 | 2 | 2 | 0 | 18.1 | lead 17.0；bone 0.9；cap 0.3 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.09 | 72.4 % | 70.5 % | 2：C64 C65 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCA1V8_IMAGE | track 2 | 2 | 2 | 2 | 0 | 19.3 | lead 18.4；bone 0.9 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.09 | 85.5 % | 84.7 % | 2：C66 C67 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCA1V8_PMU | track 1 | 1 | 1 | 1 | 0 | 7.0 | lead 6.6；bone 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C70 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCA_1V8 | track 4 | 4 | 5 | 5 | 1 | 31.0 | lead 28.2；bone 2.3；cap 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.09 | 90.6 % | 89.7 % | 4：C72 C73 C74 C75 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCIO4 | track 1 | 1 | 1 | 1 | 0 | 9.9 | lead 9.2；bone 0.5；cap 0.3 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C79 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCIO6 | track 2 | 2 | 2 | 2 | 0 | 8.8 | lead 7.2；bone 0.9；join 0.7 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.25 | 100.0 % | 100.0 % | 1：C80 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCIO_ACODEC | track 1 | 1 | 1 | 1 | 0 | 7.4 | lead 7.0；bone 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C82 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCIO_FLASH | track 1 | 1 | 1 | 1 | 0 | 8.2 | lead 7.8；bone 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C83 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCCIO_SD | track 1 | 1 | 1 | 1 | 0 | 8.0 | lead 7.1；cap 0.5；bone 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C84 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCC_1V8 | track 1 | 1 | 1 | 1 | 0 | 7.0 | lead 6.6；bone 0.5 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 1：C85 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VCC_3V3 | track 5 | 5 | 5 | 5 | 0 | 44.9 | lead 42.6；bone 2.3 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 4：C86 C87 C88 C89 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VDDA0V9_IMAGE | track 3 | 3 | 3 | 3 | 1 | 18.7 | lead 16.8；bone 1.8 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.254 | 100.0 % | 100.0 % | 3：C90 C91 C92 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VDDA0V9_PMU | track 2 | 2 | 2 | 2 | 0 | 16.1 | lead 15.2；bone 0.9 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.18 | 97.2 % | 97.0 % | 2：C94 C95 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
| VDDA_0V9 | track 5 | 5 | 5 | 5 | 0 | 34.1 | lead 30.2；bone 2.3；join 1.3；cap 0.2 | 线头以外的小铜皮（阶段 5），扇出产物里没有 | 0.2 | 100.0 % | 100.0 % | 5：C98 C99 C100 C101 C102 | 无数据（产物只对 [[plane]] 网络补孔、列候选） |
