# 叠层：官方建议和公开设计

瑞芯微对 RK3568 的叠层建议（4 层、6 层）和两块官方参考板的层用法，ST 对 STM32H7 的叠层建议和 ST 官方板，以及公开的 BGA 加存储器板子的层数、层序和过孔。不讲 DDR 各组信号走哪层、参考面和换层过孔（见 [ddr3-routing.md](ddr3-routing.md)），不讲球区扇出和每圈球的出线统计（见 [bga-fanout.md](bga-fanout.md)），不讲嘉立创的叠层和阻抗数据（见 [fab-capability.md](fab-capability.md)）。整理于 2026-11-30。

## 资料

板文件和网页的位置写转录它的笔记和小节：`官方§2.1` 是笔记-官方叠层 §2.1，`开源§2.4` 是笔记-开源叠层 §2.4，`扇出§4.1` 是笔记-扇出 §4.1，`布板§4` 是笔记-布板要求 §4。

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| 笔记-官方叠层 | `research/rockchip-official-stackup@d77e036:docs/research/rockchip-official-stackup.md` | 2026-11-26 | 小节 | 逐字 |
| 笔记-开源叠层 | `research/bga-stackup-open-designs@db1597e:docs/research/bga-stackup-open-designs.md` | 2026-11-22 | 小节 | 逐字 |
| 笔记-扇出 | `research/bga-fanout-practice@ec5014b:docs/research/bga-fanout-practice.md` | 2026-11-15 | 小节 | 逐字 |
| 笔记-布板要求 | `research/rk3568-ddr3-layout-requirements@0f8982f:docs/research/rk3568-ddr3-layout-requirements.md` | 2026-11-26 | 小节 | 逐字 |
| HDG | Rockchip《RK3568 Hardware Design Guide》EN | V1.2，2022-01-26 | 页脚页码（PDF 页序 = 页脚 + 19） | 笔记读 PDF；图 3-1、3-2 的表看页面图（PDF 第 171 页） |
| CHK | Rockchip《RK3568 Schematic and PCB Review Checklist》CN，工作表 `DRAM` | V1.0 | 条目号 | 笔记-布板要求读 |
| LP4X 说明 | Rockchip LPDDR4X 模板附带的“核心板设计重点说明”（.doc） | 笔记未记 | 无页码 | 抽出的文字 |
| LP4X 板 | Rockchip 模板板文件 `RK3568_Template_LP4XD200P132SD6_43x28_1600MHz` 的 `.brd`（一颗 LPDDR4/4X） | 笔记未记 | 见上 | KiCad 10.0.8 只读导入 Allegro `.brd` 后统计；叠层厚度用 `strings` 从材料串间接读出，层序按对称推的 |
| EVB1 板 | Rockchip `RK_EVB1_RK3568_DDR4P216SD6_V10_20200908GXL.brd`（2 × 16 位 DDR4） | V10，2020-09-08（文件名） | 见上 | 同上 |
| AN4938 | ST AN4938（STM32H74xI/G、H75xI/G 硬件开发入门） | Rev 7 | 小节；`p.页/总页` | pdftotext 取文字 |
| UM2198 | ST UM2198（STM32H743I-EVAL 用户手册） | 笔记未记 | — | 全文检索 |
| MB1520 | ST STM32H735G-DK 主板 MB1520 制造文件（Gerber、钻孔、贴片坐标） | v2.1，C 版 | 见上 | 笔记从 Gerber 和钻孔文件量；没有网表 |
| Antmicro | github.com/antmicro/stm32h7-hdmi-board，`.kicad_pcb`（KiCad 9 格式） | HEAD，2026-11-22 取 | 见上 | 脚本统计每层走线、过孔、铜皮、电容所在面 |
| ButterStick | github.com/butterstick-fpga/butterstick-hardware，r1.0 `.kicad_pcb` | 同上 | 见上 | 同上 |
| Logicbone | github.com/oskirby/logicbone，`.kicad_pcb` 和 `gerbers/` | 同上 | 见上 | 同上；层数另由 Gerber 文件名数出 |
| OrangeCrab | github.com/orangecrab-fpga/orangecrab-hardware，r0.2.1 `.kicad_pcb`、README、r0.1 审查清单 | 同上 | 见上 | 同上 |
| ULX3S | github.com/emard/ulx3s，`.kicad_pcb`、README | 同上 | 见上 | 同上 |
| BBB | BeagleBone Black 旧版 SRM（仓库 `docs/OLD_BBB_SRM.pdf`）§9.1；`MFG/` 的 Gerber | 笔记未记 | 见上 | pdftotext；Allegro `.brd`（43 MB）没解析 |
| BBB 邮件 | beagleboard 邮件列表帖（groups.google.com/g/beagleboard/c/OUpHBFIA1uc） | 笔记未记 | 见上 | 读帖子原文 |
| NXP HDG | NXP《Hardware Development Guide for the MIMXRT1050/MIMXRT1060》第 7 章 | Rev.0，08/2018 | 小节 | 读 PDF 文字 |
| NXP 板页 | MCUXpresso SDK 25.03.00 的 evkbmimxrt1060 板页面 | 25.03.00 | 见上 | 网页 |
| Hackaday | hackaday.io/project/169173/log/173152-bga-fun（作者 Andy） | 2020-01-20 | 见上 | 读原文 |
| ST 论坛 H735 | community.st.com “stm32h735g-dk-stackup” 帖 | 笔记未记 | 见上 | 论坛帖 |
| ST 论坛 H7S78 | community.st.com “stm32h7s78-dk-actual-pcb-stackup” 帖 | 笔记未记 | 见上 | 论坛帖 |

## 瑞芯微的叠层通则

- 芯片相邻的层是地层，给器件层做参考；所有信号层尽量靠近地层；尽量避免两个信号层直接相邻；主电源尽量靠近相关地；采用对称结构（介质层厚度和类型、铜厚、图形分布都对称）。`HDG p.151` · 原文
- 层相邻走线时，加大相邻层间距可以减少层间串扰。`HDG p.151` · 原文
- “6-layer PCB design is recommended for RK3568”；所给叠层只是示例，换别的叠层要按板厂规格重新算阻抗。`HDG p.151` · 原文
- 选的叠层必须能同时实现板上所有阻抗要求（内层外层、单端差分）。`HDG p.151` · 原文
- 叠层要调到 DDR 差分 100 Ω、单端 50 Ω（±10%）。`CHK 24` · 原文

## 瑞芯微 6 层

- 层序 TOP / GND / POWER / SIGNAL / GND / BOTTOM；第 177 页写成“L3 和 L4 距离较远的结构”。`HDG p.151` `HDG p.177` `CHK 24` · 原文
- 参考关系：L1 参考 L2，L6 参考 L5，L4 的高速线以 L3 和 L5 为参考，视层的情况；铜厚推荐 1 oz。`HDG p.151` · 原文
- 图 3-1 的表另有公差列（±10%）；文字说按板厚调整 Core 厚度。`HDG p.152` · 原文

图 3-1（1.6 mm 板厚），单位 µm（`HDG p.152` · 原文）：

| 层 | 用途 | 成品铜厚 | 其下介质 | 介质厚度 | Dk |
|---|---|---|---|---|---|
| S/M | 阻焊 | 18 | | | 3.8 |
| L1 | TOP | 35 | PP 1080 | 80 | 4.2 |
| L2 | GND | 30 | PP 2116 | 102 | 4.2 |
| L3 | POWER | 30 | Core | 1008 | 4.2 |
| L4 | SIGNAL | 30 | PP 2116 | 102 | 4.2 |
| L5 | GND | 30 | PP 1080 | 80 | 4.2 |
| L6 | BOTTOM | 35 | | | |
| 合计 | | | | 1598 | |

## 瑞芯微 4 层

- 层序 TOP / GND / POWER / BOTTOM；L1 参考 L2，L4 参考 L3；铜厚推荐 1 oz。`HDG p.152` `CHK 24` · 原文
- 图 3-2（1.6 mm）：四层铜厚都是 30 µm；L1–L2 PP 1080 80 µm，L2–L3 Core 1265 µm，L3–L4 PP 1080 82 µm，总 1583 µm。`HDG p.152` · 原文
- 4 层板时底层信号以电源层（VCC_DDR 平面）为参考。`HDG p.175` · 原文
- 4 层板上 DDR 的走法（G-S-S-G、借电源层）见 [ddr3-routing.md](ddr3-routing.md)。

## 瑞芯微官方参考板

- 两块板都是 6 铜层。层名：LP4X 板 TOP / GND1 / POWER / S1 / GND2 / BOTTOM；EVB1 板 TOP / L2-GND1 / L3-POWER / L4-S1 / L5-GND2 / BOTTOM。`LP4X 板 官方§2.1` `EVB1 板 官方§2.1` · 官方板
- 叠层厚度（间接读出）：外层铜 35 µm，L1–L2 介质 82 µm，内层铜 17 µm，L2–L3 介质 112 µm，L3–L4 芯板 1090 µm，L4–L5 112 µm，L5–L6 82 µm；EVB1 的材料串是同一组数值。`LP4X 板 官方§2.1` `EVB1 板 官方§2.1` · 官方板
- 材料串原值：FR-4 厚 8.2042e-5、1.12014e-4、1.089914e-3 m；铜 1.7018e-5 m（0.5 oz 成品）和 3.5052e-5 m（1 oz 成品）。`LP4X 板 官方§2.1` · 官方板
- 两块板都没有盲孔、埋孔、微孔：所有过孔都是 TOP 到 BOTTOM 的通孔，LP4X 1443 个、EVB1 7364 个。`LP4X 板 官方§2.1` `EVB1 板 官方§2.1` · 官方板
- LP4X 模板：6 层，DDR 器件单面贴，其他器件双面贴，面积 43 × 28 mm，仿真稳定 1600 MHz。`LP4X 说明` · 原文
- EVB1 板外框包围盒 200 × 180 mm 量级（含边框图形，仅作量级）；SoC 封装叫 `RK3568-Socket`，带 6 个插座固定用的大焊盘。`EVB1 板 官方§2.1` `EVB1 板 官方§2.5` · 官方板
- 两块板的结构和图 3-1 同型：外层到参考面约 80 µm，L3 与 L4 之间隔约 1 mm 的芯板。`LP4X 板 官方§2.1` `HDG p.152` · 推断
- DDR 各组在两块板上走哪几层，见 [ddr3-routing.md](ddr3-routing.md)；SoC 球按圈的出线层统计，见 [bga-fanout.md](bga-fanout.md)。

### 不一致

- 铜厚推荐 1 oz，图 3-1 内层 30 µm `HDG p.151` `HDG p.152` · 两块官方板内层铜 17 µm（0.5 oz 成品；间接读出）`LP4X 板 官方§2.1` `EVB1 板 官方§2.1`

## ST：STM32H7 的叠层建议和官方板

- 原文：“The minimum configuration that can be used is a four- or six-layer stack-up. An eight-layer boards may be required for very dense PCBs that have multiple SDRAM/SRAM/NOR/LCD components.” `AN4938 §9.1` · 原文
- 6 层示例：Top 高速信号 + GND / Inner1 GND / Inner2 电源 / Inner3 低速信号 / Inner4 GND / Bottom 高速信号 + GND。`AN4938 §9.1`（图 20，p.38/46）· 原文
- UM2198 全文没有 layer、PCB、stack 字样。`UM2198 开源§2.9` · 原文
- MB1520（STM32H735G-DK 主板）：6 层（GTL、G1–G4、GBL）；通孔 0.2 mm 1099 个（盘 0.45）；激光盲孔 0.1 mm，顶层→L2 217 个、L5→底层 53 个（盲孔盘 0.25）。`MB1520 扇出§4.1` · 官方板
- MB1520 的 BGA 球阵下：L1、L2、L4、L6 有走线，L3、L5 在阵列内没有任何走线。`MB1520 扇出§4.1` · 官方板
- 论坛上有人从 H735G-DK 的 Altium 文件读出 Cu1 42 µm / 100 µm 芯板 / Cu2 / 100 µm 半固化片 / Cu3 / 946 µm 芯板 / Cu4 / 100 µm 半固化片 / … / Cu6，缺 Cu5。被采纳的回答（社区用户，不是 ST）：“forget about their specific board stack”，“I really like 6-layer boards, with 2 GND-planes, 1 underneath top and bottom each”。`ST 论坛 H735 开源§2.9` · 他厂
- H7S78-DK：ST 员工说叠层和阻抗表在 MB1736 制造文件 `MB1736D_Gerber.PDF` 的 Drill Drawing 页；帖子说 Altium 工程里的叠层没配置。`ST 论坛 H7S78 开源§2.9` · 他厂

## 公开设计

### 8 层

- Antmicro STM32H7 HDMI 板（STM32H747XIH6，TFBGA 0.8 mm；SDRAM 在板外 SODIMM 上）：8 层，F.Cu 信号 / In1 GND / In2 信号（+GND 铜皮）/ In3 GND / In4 电源铜皮 / In5 信号（+铜皮）/ In6 GND / B.Cu 信号，信号层 4 个。`Antmicro 开源§2.1` · 他厂
- Antmicro：In4 放 +5V、+3V3、DVDD、AVDD 等电源铜皮，只有 5 条走线；In2 走线约 5260 mm、In5 约 4500 mm；SODIMM 网络在 F 639 / B 3437 / In5 1841 mm，不走 In2。`Antmicro 开源§2.1` · 他厂
- Antmicro：全通孔，0.45/0.2 mm 1308 个、0.35/0.2 mm 382 个、0.6/0.2 mm 13 个，无盲埋孔；MCU 焊盘范围内 26 个电容在 B.Cu。`Antmicro 开源§2.1` · 他厂
- ButterStick r1.0（ECP5-85 caBGA381 0.8 mm，2 × MT41K64M16 DDR3L 96 球）：8 层，F 信号 / In1 GND / In2 信号 / In3 电源 / In4 电源 / In5 信号 / In6 GND / B 信号，信号层 4 个；In3 切成 7 块电源，In4 切成 6 块电源加一块 GND；板文件 stackup 写了介质厚度。`ButterStick 开源§2.2` · 他厂
- ButterStick：走线条数 F 5223、In2 5461、In5 4186、B 4350、In3 180、In4 87；两片 DDR3L 的网络都分布在 F、In2、In5、B 四层（U11：F 296 / In2 518 / In5 615 / B 375 mm）。`ButterStick 开源§2.2` · 他厂
- ButterStick：全通孔，0.45/0.2 mm 629 个、0.4/0.2 mm 534 个；FPGA 范围内 39 个电容在 B.Cu。`ButterStick 开源§2.2` · 他厂
- Logicbone（ECP5UM-85 caBGA381 0.8 mm，2 × DDR3 78 球 0.8 mm）：8 层，F.Cu / Gnd1 / Sig1 / Pwr1 / Gnd2 / Sig2 / Gnd3 / B.Cu，信号层 4 个；Pwr1 一层放全部电源铜皮（VCORE、VDDR、VTT、1V8、3V3 等）。`Logicbone 开源§2.3` · 他厂
- Logicbone：两片 DDR3 的网络约 F 250–270 / Sig1 380–410 / Sig2 430–455 / B 247 mm，Pwr1 147 mm；全通孔 0.5/0.2 mm 658 个；BGA 范围内 43 个电容在 B.Cu。`Logicbone 开源§2.3` · 他厂

### 6 层

- OrangeCrab r0.2.1（ECP5 csfBGA285 0.5 mm，1 × MT41K64M16 DDR3L 96 球 0.8 mm）：6 层，F.Cu 信号 / In1 GND / In2 信号 / In3 电源铜皮加少量走线 / In4 GND / B.Cu 信号；In3 上有十来块电源铜皮（3.3V、1.1V、2.5V、1.35V、RAM_VDD、RAM_VDDQ、VREF 等）。`OrangeCrab 开源§2.4` · 他厂
- OrangeCrab：走线条数 F 2595、B 2021、In2 2391、In3 258、In1 10、In4 5；DDR3L 的网络 F 230 / In2 400 / B 212 / In3 40 mm。`OrangeCrab 开源§2.4` · 他厂
- OrangeCrab：全通孔，0.3/0.15 mm 273 个、0.28/0.15 mm 168 个；作者在审查清单里写 “No ViP available. Larger tracks used to help reduce inductance” 和 “0.15mm vias are un-avoidable. Design has been Checked by manufacturer”；FPGA 范围内 27 个电容在 B.Cu。`OrangeCrab 开源§2.4` · 他厂
- OrangeCrab 是 Feather 外形，用户 IO 约 20 个。`OrangeCrab 开源§2.4` · 他厂
- BeagleBone Black（AM3358 + DDR3 x16）：SRM 写层数 6、板厚 0.062 in。`BBB 开源§2.6` · 他厂
- BBB 设计者 Gerald Coley：“The six layer design was dictated by needing enough layers to make all the connections.” 同帖提问者把叠层写成 signal-gnd-signal-signal-vcc-signal，这是提问者自己的描述；Coley 说叠层在 CircuitCo 的 PCB 文件包的 PDF 里。`BBB 邮件 开源§2.6` · 他厂

### 4 层

- ULX3S（ECP5-85 caBGA381 0.8 mm，16 位 SDRAM 为 TSOP）：4 层，每层之间介质 0.48 mm；In1 放电源铜皮并有 197 条走线，In2 放 GND 铜皮并走了 848 条 GPIO/WiFi 线，B.Cu 铺 GND；SDRAM 网络 F.Cu 840 mm、B.Cu 93 mm，内层无。`ULX3S 开源§2.5` · 他厂
- ULX3S：通孔 0.419/0.2 mm 488 个；FPGA 范围内 11 个电容在 B.Cu。`ULX3S 开源§2.5` · 他厂
- NXP RT1050/1060：原文 “The recommended stackup is four layers”；EVK 为 L1 元件面 / L2 GND / L3 电源 / L4 焊接面。`NXP HDG 7.1` · 原文
- NXP：原文 “Because the RT1050-EVK is a 4-layer board design, both routing groups refer to the GND plane”；SDRAM 数据组走顶层（参考第 2 层），地址控制组走底层（参考第 3 层）。`NXP HDG 7.3` · 原文
- NXP：小电容和大电容放 CPU 底面；BGA 区过孔 14/8 mil、线宽 4 mil、线距 3.79 mil，其余区域过孔 18/8 mil、线 5/7 mil；EVK 板页写 “4-layer through-hole USB-powered PCB”。`NXP HDG 7.2` `NXP 板页 开源§2.7` · 原文
- Hackaday “Open STM32 Minimal Display Board”（ST TFBGA216 + MT48LC4M32B VFBGA-90，没有做出来）：作者说用标准规则能在 4 层上把 TFBGA216 完全扇出；“ends up being 57 total connections between the two devices”；“once you start to try to route out an SDRAM chip with a standard pinout ... the idea of using a BGA starts to fall apart”；最后放弃 BGA。目标 4 层，6 层也可以但贵；OSH Park 规则是 5 mil 线宽线距、18 mil 过孔。`Hackaday 开源§2.8` · 他厂

### 归总

- 有板文件或厂商文档的设计里，4 个信号层的（Antmicro、ButterStick、Logicbone）都是 8 层；3 个或更少信号层的是 OrangeCrab（6 层）、ULX3S、NXP EVK（4 层），存储总线都是 16 位。`开源§3` · 推断
- 这些设计里没有两个纯信号层相邻；OrangeCrab 的 In2 与 In3 相邻，但 In3 以电源铜皮为主。`开源§2` · 他厂
- 这些设计都把电源铜皮放在内层，没有一个只靠外层铜皮和走线供电。`开源§3` · 他厂
- 五块 KiCad 板全部是通孔，没有盲埋孔、微孔或盘中孔；BGA 范围内的电容全在 B.Cu（11 / 26 / 27 / 39 / 43 个）。`开源§3` · 他厂

## 未核对

### 资料里没有（已搜过）

- 瑞芯微的 8 层叠层建议：HDG、HS、CHK 里都没有。`官方§1.4` `布板§4`
- 瑞芯微按组（数据、地址、时钟）分层的规定：只有“TOP、Signal、Bottom 层都可以”一句。`官方§1.4`
- 4 层的 DDR 层分配、线宽线距，HDG 里没有更多内容。`官方§1.3`
- Antmicro、ULX3S、Logicbone、ButterStick、OrangeCrab 的制造厂；OrangeCrab 作者说叠层待厂家确认。`开源§1` `开源§4`
- ST 评估板的层数：UM2198 没有；设计包要登录或同意许可，没取。`开源§2.9` `开源§4`
- Arduino Portenta H7 只公开原理图；OpenMV Cam H7 Plus 的 PCB 文件要发邮件索取；Daisy Seed 没找到 PCB 文件。`开源§4`

### 还没核对

- 官方板的叠层厚度：不是从 KiCad 对象读的，是 `strings` 取材料串，层序按对称推，没有逐字节解码。`官方§0.1` `官方§6`
- BBB 的层序 signal-gnd-signal-signal-vcc-signal 只来自论坛提问者；Allegro `.brd` 没解析，6 个 Gerber 的绘制数看不出哪层是平面；CircuitCo 的叠层 PDF 没找到；Rev C.1 SRM 的 SparkFun 镜像返回 403。`开源§2.6` `开源§4`
- H735G-DK 的叠层只有论坛二手，且引用的是 Altium 文件；MB1520 的 Gerber 是 6 层，和论坛的 Cu1–Cu6 是否同一叠层没对。`开源§1` `扇出§4.1`
- NXP HDG 7.3 一面说两组都参考 GND 平面，一面说地址控制组参考第 3 层（电源层）：笔记的转述是否准确，没回原文。`开源§2.7`
- NXP RT1050 的 MAPBGA 196 球距 0.8 mm 来自数据手册信息，笔记没核实；EVKB 用户手册 2.7 节“PCB information”没读。`开源§1` `开源§4`
- Olimex OLinuXino 的 Eagle `.brd` 没解析；MNT Reform、PocketBeagle、Antmicro 其他板没查。`开源§4`
- 线索（非一手，没深读）：FEDEVEL 论坛 2025-07 的 STM32H7 + 0.8 mm SDRAM 帖（提问者想用 6 层 3 个走线层或 8 层，回复没给层数建议）；Phil's Lab #78 页面只写 “6-Layer”。`开源§2.10`
