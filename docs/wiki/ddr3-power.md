# DDR3 的电源、VTT、VREF 和去耦

DDR3 接口供电一侧的资料事实和官方板实测：电压、SoC 和颗粒的去耦、电源和地的球的过孔与铜、VTT 岛、VREF 的产生、精度和去耦。VREF 线怎么走、端接电阻放哪、参考面在 [DDR3 走线](ddr3-routing.md)；球区扇出的几何、叠层、器件选型、板厂能力另页。整理于 2026-11-30；2026-12-03 补入 AIoT 参考原理图的去耦个数和 EVB1 颗粒侧的实测（用户发起，issue 97；对照原件核过）。其他电源路的去耦、官方板上电容的焊盘和位置见 [RK3568 的 SoC 去耦](rk3568-soc-decoupling.md)。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| HDG | Rockchip《RK3568 Hardware Design Guide》（英文） | V1.2，2022-01-26 | 页脚页码（PDF 页序 = 页脚 + 19） | 抽出的文字层；p.16、44 的图对过 80 dpi 页面图 |
| HS | Rockchip《RK3568 High Speed PCB Design Guide》（英文） | 文件名 V10，2021-04-12 | 页脚页码（= PDF 页序）；“建议 n”为该页的条目号 | 抽出的文字层 |
| CHK | Rockchip《RK3568 Schematic and PCB Review Checklist》（中文），工作表 `DRAM` | V1.0 | “序号”列的条目号 | 逐字 |
| LP4X 板 | Rockchip LPDDR4X 模板板文件 `RK3568_Template_LP4XD200P132SD6_43x28_1600MHz`（一颗 LPDDR4/4X，6 层） | V10，2021-02-01（文件名） | 板坐标 mm | KiCad 10.0.8 导入 Allegro `.brd` 后用脚本量 |
| EVB1 板 | Rockchip EVB1 板文件 `RK_EVB1_RK3568_DDR4P216SD6`（两颗 16 位 **DDR4**，6 层） | V10，2020-09-08（文件名） | 板坐标 mm | 同上；2026-12-03 起的数从导出的 JSON 重算（issue 97，脚本和 JSON 没有提交） |
| AIoT | Rockchip `RK3568_AIoT_REF_SCH_V10_20210204.pdf`（AIoT 参考原理图） | 文件名 V10；图框 V1.0，2021-02-04 | “第 n 页” = 图框 Sheet 号 = PDF 页序（共 69 页） | 值和位号读文字层，分组、DNP 对过页面图（130–400 dpi，2026-12-03） |
| EVB1 原理图 | 同一块 EVB1 的原理图 PDF | V1.0，2020-09-23（图框 2020-09-23） | PDF 页序（共 50 页） | 页面图（150 dpi），和 AIoT 第 28 页并排对过 |
| TN41-13 | Micron TN-41-13《DDR3 Point-to-Point Design Support》 | Rev. B 08/13（hackaday 转存） | 页脚页码 | 抽出的文字层 |
| SPRABI1 | TI SPRABI1D《DDR3 Design Requirements for KeyStone Devices》 | D 版，2022-07 | 章节号 | 抽出的文字层 |
| SPRAAV0A | TI SPRAAV0A《Understanding TI's PCB Routing Rule-Based DDR Timing Specification》 | A 版，2008-07 | 章节号 | 抽出的文字层 |
| SPRABN2A | TI SPRABN2A（AM335x 原理图检查表） | A 版，2019-12 | 章节号 | 抽出的文字层 |
| AN5122 | ST AN5122《STM32MP1 Series DDR memory routing guidelines》 | Rev 3，2019-02 | 章节号 | 抽出的文字层 |
| AN5097 | NXP AN5097《Hardware and Layout Design Considerations for DDR4 SDRAM Memory Interfaces》（DDR4） | Rev 1，2016-07 | 出处未写页码 | 抽出的文字层 |
| EMIF | Intel/Altera《External Memory Interface Handbook》Vol. 2（683385） | 网页版 current | 出处未写页码 | 网页摘要 |
| 笔记-布板要求 | `research/rk3568-ddr3-layout-requirements@0f8982f:docs/research/rk3568-ddr3-layout-requirements.md` | 2026-11-26 | 小节号 | 逐字 |
| 笔记-官方叠层 | `research/rockchip-official-stackup@d77e036:docs/research/rockchip-official-stackup.md`；脚本没有提交 | 2026-11-26 | 小节号 | 逐字 |
| 笔记-坑单 | `research/highspeed-pcb-pitfalls@81ec0cc:docs/research/highspeed-pcb-pitfalls.md` | 2026-11-26 | 条目号 | 逐字 |
| 笔记-fly-by | `research/ddr3-flyby-guides@3e68bc9:docs/research/ddr3-flyby-and-t-guides.md` | 2026-11-28 | 小节号 | 逐字 |

## 电压和电源

- DDR3 模式下 DDRPHY_VDDQ、DDRPHY_VDDQL 各 1.5 V；DDR3L 各 1.35 V。`HDG p.22` · 原文
- 两颗 16 位 DDR3/3L 用 1 A 的 DC/DC 即可，原话 “a single LPDDR3 or … or two 16bit DDR3/3L or two 16bit DDR4, 1A DC/DC can be selected”；多于两颗建议 2 A 以上。`HDG p.44` · 原文
- SoC 和 SDRAM 用同一路 1.5 V，容差 ±5%。`SPRABI1 §8.1` · 他厂

## SoC 侧的去耦

- RK3568 的 DDR 电源（DDRPHY_VDDQ、DDRPHY_VDDQL）在图 2-50 里有 5 颗电容：100 nF 两颗（0201）、4.7 µF 两颗（0402）、10 µF 一颗（0603）。`HDG p.44` · 原文
- AIoT 参考原理图第 12 页（“Default DDR4” 的框）：DDRPHY_VDDQ 的 8 个球（H9、H11、H12、H14、H15、J9、L9、M9）和 DDRPHY_VDDQL 的 6 个球（J11、J12、J14、K10、L10、M10）共 14 个球接 VCC_DDR，上面画的去耦就是这 5 颗：C1100、C1101 各 100 nF 0201，C1102、C1103 各 4.7 µF 0402，C1104 10 µF 0603；页上备注 “Caps should be placed under the U1000 package”。容值和 HDG p.44 图 2-50 相同。`AIoT 第 12 页` `HDG p.44` · 原文
- 这 5 颗放在 RK3568 背面，使电源纹波在 60 mV 内；不要删减参考原理图的去耦电容。`HDG p.44` `CHK 11` · 原文
- 靠近 VCC_DDR 球的去耦电容必须放在对应电源球的背面，GND 焊盘尽量靠近芯片中央的 GND 球；其余去耦电容也尽量靠近 RK3568。`HDG p.173` `HDG p.174` · 原文
- 电源去耦电容务必放在对应电源脚背面，参照 DDR 模板放置。`HDG p.178` `CHK 71` · 原文
- 去耦电容的 GND 过孔数与电源过孔数相同。`HDG p.172` · 原文
- 每颗电容的电源焊盘、GND 焊盘各一个过孔。`HS p.26`（建议 6） · 原文
- LP4X 板在 SoC 外形（±12.5 mm 方块）内有 76 颗电容，68 颗在 BOTTOM（100 nF 48、4.7 µF 11、22 µF 4、10 µF 2、1 µF 2、1 nF 1）。`笔记-官方叠层 §2.4` · 官方板
- EVB1 在同一区域有 60 颗，全在 BOTTOM（100 nF 44、4.7 µF 6、10 µF 5、1 µF 4、1 nF 1）。`笔记-官方叠层 §2.4` · 官方板
- 两块板的电容中心离最近的 SoC 球中心常常只有 0.02–0.1 mm；SoC 6 mm 内的电容 LP4X 板 88 颗里 74 颗、EVB1 66 颗里 64 颗在 BOTTOM。`笔记-官方叠层 §2.4` · 官方板

## 颗粒侧的去耦

- 各 DRAM 的去耦电容和其他器件不得随意删减，直接参照参考设计。`HDG p.12` `CHK 12` · 原文
- 颗粒侧电容的电源焊盘、GND 焊盘各一个过孔。`HS p.24–26`（建议 3 至 6） · 原文
- 颗粒自己的电源焊盘、GND 焊盘的过孔：见 [BGA 扇出](bga-fanout.md) 的电源球和地球的过孔一节。
- DRAM 片上有电容，不必每个电源脚配一颗；每侧四颗，一颗在球阵上四分之一处居中、一颗在下四分之一处居中；离器件尽量近，过孔放在电容靠器件的一侧。`TN41-13 p.8–10` · 原文
- 核心电源用 0.1 µF 或 1.0 µF：电源在同一块板上且别处电容多时用 0.1 µF，复杂或电源在别的板上用 1.0 µF。`TN41-13 p.8–10` · 原文
- IO 侧要的是短路径和足够多的过孔；VSS/VSSQ、VDD/VDDQ 用单独过孔是好习惯但不是硬性；过孔到球的线越宽越好；电容处可以多孔。`TN41-13 p.8–10` · 原文
- LP4X 板颗粒区 61 颗电容，58 颗在 BOTTOM；EVB1 两颗 DDR4 附近 46 颗，39 颗在 BOTTOM。`笔记-官方叠层 §2.4` · 官方板

### 颗粒侧的去耦：AIoT 参考原理图的个数（DDR3）

- 第 26 页（DDR3 4 × 16 bit，96 球）画了 4 组 VCC_DDR 去耦：C3109–C3117、C3118–C3126、C3131–C3139、C3140–C3148；每组 2 颗 10 µF 0603（X5R 6.3 V）加 7 颗 100 nF 0402（X5R 10 V），共 9 颗；4 组 36 颗。`AIoT 第 26 页` · 原文
- 每颗颗粒（16 位 96 球）有 18 个电源球：VDDQ 9 个（A1、A8、C1、C9、D2、E9、F1、H2、H9）、VDD 9 个（B2、D9、G7、K2、K8、N1、N9、R1、R9），所以每颗 9 颗电容对 18 个球，不是每球一颗。`AIoT 第 26 页` · 原文（球数按符号上的引脚；算：每颗 9 颗电容对 9 + 9 个球）
- 页上没有写哪一组属于哪一颗颗粒，也没有这几组的“under / close to”备注；只有 VREFOUT 的 1 nF（C3149、C3150）旁写了 “Close to SOC”。`AIoT 第 26 页` · 原文
- 每颗颗粒的 RESET 脚各有一颗 1 nF 0402（C3100–C3103），四颗都标了 DNP（预留不贴）。`AIoT 第 26 页` · 原文
- 官方文档里没有一份给出“每球一颗电容”的规则或指明哪几个球共用一颗：见 [RK3568 的 SoC 去耦](rk3568-soc-decoupling.md) 的未核对一节。

### 颗粒侧的去耦：DDR4 的参考（不是 DDR3）

- AIoT 第 28 页（DDR4 2 × 16 bit，文件名 `33.DRAM-DDR4_2x16bit_96P`；第 12 页把 DDR4 标为 Default）：两颗 DDR4 共 30 颗 VCC_DDR 去耦电容——第一排 C3307–C3321：C3307、C3308、C3309 各 10 µF 0603，C3310 1 µF 0402，C3311–C3321 共 11 颗 100 nF 0402；第二排 C3331–C3345：C3331 1 µF 0402，C3332–C3345 共 14 颗 100 nF 0402；合计 3 × 10 µF、2 × 1 µF、25 × 100 nF。另有 6 颗在 VCC25_DDR（C3323、C3324 各 4.7 µF，C3325–C3328 各 100 nF，都是 0402）。`AIoT 第 28 页` · 原文
- 这 30 颗里 C3334、C3340 标了 DNP（图上写在电容下面）；C3307、C3310、C3331、C3334、C3340 另被画在黑色虚线框里，页上没有解释虚线框。`AIoT 第 28 页` · 原文
- EVB1 原理图第 25 页和 AIoT 第 28 页是同一张图，电容位号、容值、封装、DNP 和虚线框都相同；区别：EVB1 的 VCC25_DDR 路径上多一颗 R3324（0.05 Ω 1 % 0603），两颗颗粒的符号下写了型号 K4A8G165WB-BCWE（512M × 16，3200 Mbps）。`EVB1 原理图 第 25 页` `AIoT 第 28 页` · 原文
- 所以 DDR4 参考每颗 15 颗（30 ÷ 2）VCC_DDR 去耦，DDR3 参考每颗 9 颗；不能把一个当另一个用。`AIoT 第 26、28 页` · 原文（算：30 ÷ 2）

### 颗粒侧的去耦：EVB1 板上的摆法（DDR4）

下面的数 2026-12-03 从 EVB1 导出的 JSON 重算：电容中心到颗粒球阵外框（96 个球焊盘中心的外框）的距离。

- 球阵外框外 2.8 mm 内，VCC_DDR 上的去耦：U3300 16 颗（14 × 100 nF 0402、1 × 1 µF、1 × 10 µF 0603）；U3301 14 颗（11 × 100 nF、2 × 10 µF、1 × 1 µF）。VCC25_DDR（VPP）上的：U3300 1 颗（C3326，另一颗 C3325 距外框 2.82 mm）、U3301 2 颗（C3328、C3327）。两颗合计 100 nF 25 颗、10 µF 3 颗、1 µF 2 颗，和原理图相符。`EVB1 板` `EVB1 原理图 第 25 页` · 官方板（实测 2026-12-03，issue 97）
- 100 nF 0402：U3300 的 14 颗里 7 颗在球阵外框内，其余 7 颗在外框外 0.01–1.15 mm（C3316 只差 0.01 mm）；U3301 的 11 颗里 6 颗在外框内，其余 5 颗在外框外 0.01–1.50 mm（C3341 0.01 mm）。电容焊盘中心到最近的过孔 0.33–0.99 mm，没有一个过孔落在这些电容的焊盘里。`EVB1 板` · 官方板（实测 2026-12-03，issue 97）
- 10 µF 0603：C3309（U3300）横着放在球阵最外一列球（球 H9 所在的那一列）上，VCC_DDR 焊盘中心离球 H9 中心 0.26 mm，GND 焊盘在球阵外框外约 1.15 mm；焊盘里没有过孔。U3301 的 C3307、C3308 也在外框外（0.37、0.95 mm），焊盘里没有过孔。`EVB1 板` · 官方板（实测 2026-12-03，issue 97）

## 他厂的去耦做法

- 大电容 10–100 µF 不必近；高频电容必须尽量靠近电源球；少而位置最优好过多而位置差。`AN5122 §5.7` `AN5122 §5.8` · 他厂
- 4 层板上的电流环面积：顶层电容走直接电源线，0.1 × D（D = 5 mm 时约 0.5 mm²）；背面电容在球正下方，1.5 × D（D = 1 mm 时约 1.5 mm²）；顶层 15 mm 外的电容与背面球正下方的电容效率相当。`AN5122 §5.7` `AN5122 §5.8` · 他厂
- VDD_DDR 面到稳压器、SoC 和每颗存储器的连接要用多个过孔。`AN5122 §6.5.1` · 他厂
- 用许多个小电容并联，封装越小电感越小；去耦过孔做大（只要不切断平面）；多留电容焊位，事后加焊位几乎不可能。`SPRAAV0A §5.4` · 他厂
- 去耦电容的线尽量宽、支线尽量短；SoC、SDRAM 和去耦电容共用同一个地参考。`SPRABI1 §6.3.1.3` · 他厂
- 每个 VDDQ 脚一颗 0.1 µF 加一颗 0.01 µF。`EMIF`（出处未写页码） · 他厂

## 电源和地的球、过孔和铜

- 电源球和地球每球几个过孔、顶层的“井”字连线、球区中央的地铺铜、电源过孔规格（文字里只给了 0.5 × 0.3 mm）和官方板的过孔计数：见 [BGA 扇出](bga-fanout.md) 的瑞芯微 RK3568 的扇出要求一节和电源球和地球的过孔一节。
- VCC_DDR 铺铜宽度：CPU 区域不小于 120 mil，外围不小于 200 mil。`HDG p.175` · 原文
- VCC_DDR 铺铜要足够宽，不被过孔过度分割。`CHK 69` · 原文
- DC/DC 输出处 VCC_DDR 6 个过孔。`HS p.25`（建议 5） · 原文
- VCC_DDR 平面保持完整、平面内不走线：见 [DDR3 走线](ddr3-routing.md) 的参考面、换层和过孔一节；4 层板底层以 VCC_DDR 平面为参考：见 [叠层：官方建议和公开设计](stackup.md) 的瑞芯微 4 层一节。

## VTT

- 瑞芯微的配置里哪种有 VTT 端接、阻值和位置：见 [DDR3 走线](ddr3-routing.md) 的端接和附属器件的位置一节。
- 单颗 x16 的点对点 DDR3 不需要 VTT 端接；用两颗 x8 的可以考虑端接稳压器。`SPRABN2A §2.6.2` · 他厂
- VTT 稳压器靠近 SDRAM 的 VTT 脚；VTT 岛放在元件面信号层。`SPRABI1 §6.3.1.8` · 他厂
- VTT 噪声不能超过 ±2% 或 1.5 mV。`SPRABI1 §8.1.2` · 他厂
- VTT 当电源处理；VDD_DDR 整面占着 L3，VTT 在底层做成岛；VTT 稳压器靠近 RTT 电阻；岛周围留间距。`AN5122 §6.5.2` · 他厂
- 岛放在存储通道末端，岛的线约 150 mil 宽。这是 DDR4 文档。`AN5097`（出处未写页码） · 他厂
- 各家的 VTT 去耦（都是他厂）：

| 来源 | VTT 脚或端接电阻旁 | 岛上的大电容 |
|---|---|---|
| TI | 每个 VTT 脚至少一颗 0.1 µF `SPRABI1 §6.3.1.8` | 至少一颗 10–22 µF 低 ESR 陶瓷 `SPRABI1 §6.3.1.8` |
| ST | 每两颗 RTT 电阻一颗高频电容 `AN5122 §6.5.2` | — |
| NXP（DDR4） | 每 4 颗电阻至少一颗低 ESL 或两颗普通电容 `AN5097`（出处未写页码） | 岛两端各一颗 4.7 µF 和一颗 47–220 µF `AN5097`（出处未写页码） |
| Intel | VTT 每隔一个脚一颗 0.1 µF `EMIF`（出处未写页码） | — |

## VREF

- SoC 的 DDR_VREFOUT（球 P8）可输出给 DRAM 做 VREFDQ；DDR3/DDR3L 默认 0.75 V / 0.675 V，可通过寄存器调整。`HDG p.16` `CHK 9` · 原文
- VREFCA 用两颗 1 kΩ 1% 从 VCC_DDR 分压。`HDG p.16`（图 2-15） · 原文
- 图 2-15 里 VREF_DDR_CA、VREF_DDR_DQ 两个网络各带 4 颗 1 nF；DDRPHY_VREFOUT 靠近 SoC 处对电源、对地各 1 nF。`HDG p.16` · 原文
- DDRPHY_VREFOUT 对电源、对地的电容不能删减。`CHK 10` · 原文
- 所有 DRAM 的 VREF 脚都要有 1 nF 去耦，容量不能随便改；电容靠近 DRAM 脚。`HDG p.17` `CHK 20` `HDG p.178` `CHK 72` · 原文
- VREF 线的线宽、间距、包地：见 [DDR3 走线](ddr3-routing.md) 的端接和附属器件的位置一节。
- JEDEC 要求 VREF 为 VDD/2 ±1%，1.5 V 时 0.7425–0.7575 V（TI 转引 JESD79-3C p.129）；分压电阻要优于 1%。`SPRABI1 §4.7.4` · 他厂
- VREFCA 和 VREFDQ 都从 VDD/2 来，噪声峰峰不能超过 ±2% 或 1.5 mV。`SPRABI1 §8.1.1` · 他厂
- 没有 VTT 时，VREF 用 10 kΩ 1% 分压。`SPRABN2A §2.6.2` · 他厂
- 各家的 VREF 产生和去耦（都是他厂）：

| 来源 | 产生 | 去耦 |
|---|---|---|
| TI | — | 在 SDRAM 处去耦，不在源头；每个 VREF 脚 0.01 µF 加 0.1 µF（0402 或更小），源头一颗 0.1 µF `SPRABI1 §6.3.1.8` |
| ST | 每颗器件各自 2 kΩ ±1% 分压，或外部芯片出一路共用 `AN5122 §3.4` | 每颗本地 100 nF，尽量靠近对应的球 `AN5122 §3.4` |
| NXP（DDR4） | 分压两颗电阻同值、1% `AN5097`（出处未写页码） | 源头和每个目的脚各 0.1 µF `AN5097`（出处未写页码） |

## 未核对

### 资料里没有（已搜过）

- ~~颗粒侧去耦电容的数量和容值：瑞芯微资料里没有；在 RK 的 DDR3 参考原理图里，本地没有这份图。~~ 已被取代（2026-12-03）：AIoT 参考原理图第 26 页给了 DDR3 的个数和容值（见颗粒侧的去耦：AIoT 参考原理图的个数一节）；原写法错在没有这份图可看，不是资料里没有。

### 还没核对

- HDG p.16 图 2-15 的元件值和位置是 80 dpi 页面图读数，要对原图。p.44 图 2-50 的值已和 AIoT 第 12 页对过（2026-12-03，相同）。
- HDG p.63 的峰值电流表在抽出的文本里错位，DDRPHY_VDDQ 那一行没有读。
- SPRABI1 §8.1.1、§8.1.2 的 “1.5 mV” 是不是 15 mV：0.75 V 的 2% 是 15 mV（算：0.75 V × 2%），原文一句里两个数对不上，没有确认。
- JEDEC JESD79-3 原文没拿到，±1% 只来自 TI 的转引。
- EMIF 摘要里写的是 “0.1F”，按上下文应为 µF。
- 官方板的电容按位置和面统计，属于哪个电源网络没有逐个分。
