# DDR3 走线

DDR3 接口走线的资料事实和官方板实测：拓扑和分支、端接与附属器件的位置、阻抗、线距、包地、DQS 和 CLK 差分对、等长、封装内引线、参考面和过孔、数据线换位。不跟着 DDR3 走的差分对通则（对内补偿放哪、什么形状）在[差分对](diff-pair.md)；电源、VTT、VREF 的产生和去耦在 [DDR3 的电源、VTT、VREF 和去耦](ddr3-power.md)；器件选型、整套叠层、扇出另页（颗粒一头的扇出在 [96 球 DDR 颗粒的扇出](dram-96ball-fanout.md)）。整理于 2026-11-30；2026-12-04 补入 EVB1 地址 T 型和颗粒到 SoC 总线的实测，以及 TI、NXP、Microchip、AMD、嘉立创对拓扑、字节组、换位、回流过孔、残桩的说法。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| HDG | Rockchip《RK3568 Hardware Design Guide》（英文） | V1.2，2022-01-26 | 页脚页码（PDF 页序 = 页脚 + 19） | 抽出的文字层；p.16、18、19、44、179–181 对过页面图 |
| HS | Rockchip《RK3568 High Speed PCB Design Guide》（英文） | 文件名 V10，2021-04-12 | 页脚页码（= PDF 页序） | 抽出的文字层；p.32–34、36 对过页面图 |
| CHK | Rockchip《RK3568 Schematic and PCB Review Checklist》（中文），工作表 `DRAM` | V1.0 | “序号”列的条目号 | 逐字 |
| PKG | Rockchip `RK3568_Package_PinLength`（xlsx，逐球封装内引线长度，mil） | V1.0，2020-09-17，Draft | 逐球表 | 逐字 |
| LP4X 说明 | Rockchip LPDDR4X 模板附带的“核心板设计重点说明”（.doc） | 随模板发布，版本未写 | 条目号 | 抽出的文字层 |
| LP4X 板 | Rockchip LPDDR4X 模板板文件 `RK3568_Template_LP4XD200P132SD6_43x28_1600MHz`（一颗 LPDDR4/4X，6 层） | V10，2021-02-01（文件名） | 板坐标 mm | KiCad 10.0.8 导入 Allegro `.brd` 后用脚本量 |
| EVB1 板 | Rockchip EVB1 板文件 `RK_EVB1_RK3568_DDR4P216SD6`（两颗 16 位 **DDR4**，T 型，6 层） | V10，2020-09-08（文件名） | 板坐标 mm，y 向下为正 | 同上 |
| EVB1 原理图 | 同一块 EVB1 的原理图 PDF | V1.0，2020-09-23 | PDF 页序（共 50 页） | 抽出的文字层 |
| AIoT | Rockchip `RK3568_AIoT_REF_SCH_V10_20210204.pdf`（AIoT 参考原理图） | 文件名 V10；图框 V1.0，2021-02-04 | “第 n 页” = 图框 Sheet 号 = PDF 页序（共 69 页） | 第 26 页的值读文字层，对过 260 dpi 页面图（2026-12-03） |
| rkbin | Rockchip 仓库 `rockchip-linux/rkbin` 的 `tools/ddrbin_param.txt`、`ddrbin_tool_user_guide.txt` | 2026-11-27 读取 | 文件名 | 网页摘要 |
| TN41-13 | Micron TN-41-13《DDR3 Point-to-Point Design Support》 | Rev. B 08/13（hackaday 转存） | 页脚页码 | 抽出的文字层 |
| MT41K | Micron 4Gb DDR3L 数据手册（MT41K256M16 等） | Rev. P 5/17 | 文档页码 | 抽出的文字层 |
| SPRABI1 | TI SPRABI1D《DDR3 Design Requirements for KeyStone Devices》 | D 版，2022-07 | 章节号、表号 | 抽出的文字层 |
| AM335x | TI SPRS717L（AM335x 数据手册） | L 版，2020-03 | 章节号、表号 | 抽出的文字层；表列对位把握中等 |
| AN5122 | ST AN5122《STM32MP1 Series DDR memory routing guidelines》 | Rev 3，2019-02 | 章节号 | 抽出的文字层（2026-11-26）；11-28 没能再打开 |
| IMX6 | NXP IMX6DQ6SDLHDG《i.MX 6 硬件开发指南》 | Rev. 3，2018-06 | 章节号 | 抽出的文字层；图没读 |
| EMIF | Intel/Altera《External Memory Interface Handbook》Vol. 2（683385） | 网页版 current | 章节号 | 网页摘要 |
| UG583 | AMD UG583《UltraScale Architecture PCB Design》 | v1.29，2025-12-23 | 网页小节名 | 网页摘要 |
| 笔记-布板要求 | `research/rk3568-ddr3-layout-requirements@0f8982f:docs/research/rk3568-ddr3-layout-requirements.md` | 2026-11-26 | 小节号 | 逐字 |
| 笔记-fly-by | `research/ddr3-flyby-guides@3e68bc9:docs/research/ddr3-flyby-and-t-guides.md` | 2026-11-28 | 小节号 | 逐字 |
| 笔记-包地 | `research/ddr-guard-reference-boards@a3e61ba:docs/research/ddr-guard-reference-boards.md`；脚本在同分支 `docs/research/ddr-guard-reference-boards/` | 2026-11-26 | 小节号加脚本名 | 逐字 |
| 笔记-官方叠层 | `research/rockchip-official-stackup@d77e036:docs/research/rockchip-official-stackup.md`；脚本没有提交 | 2026-11-26 | 小节号 | 逐字 |
| 笔记-换位 | `research/rk3568-ddr3-dq-swap-rules@af839a8:docs/research/rk3568-ddr3-dq-swap-rules.md` | 2026-11-27 | 小节号 | 逐字 |
| 笔记-坑单 | `research/highspeed-pcb-pitfalls@81ec0cc:docs/research/highspeed-pcb-pitfalls.md` | 2026-11-26 | 条目号 | 逐字 |
| #37 | GitHub issue #37（差分对原型票），评论“第二到四轮” | 2026-11-27 | 评论小标题 | 逐字；票里的板上数字是子任务从 `.brd` 量的，临时数据没有提交，主会话没有抽查 |
| 笔记-颗粒实测 | `research/rk3568-official-fanout-measured@41fbc7c:docs/research/rk3568-evb1-dram-fanout-and-bus.md`；脚本在同分支 `docs/research/scripts/rk3568-evb1-dram-fanout-and-bus/` | 2026-12-04 | 发现表条号（如 5.3）；节号 | 逐字（只收 EVB1 的数）；数是子任务用脚本从导出的 JSON 量的，主会话没有抽查；编页时核了几个数，见未核对 |
| 笔记-官方线序 | `research/rk3568-official-dq-order@0303e93:docs/research/rk3568-official-dq-order.md`；脚本在同分支 `docs/research/scripts/rk3568-official-dq-order/` | 2026-12-20 | 节号 | 逐字；数字是子任务的脚本从官方 `.brd` 量的，主会话没有抽查 |
| 笔记-通用 | `research/bga-ddr-fanout-general-practice@7914b9f:docs/research/bga-ddr-fanout-general-practice.md` | 2026-12-04 | 小节号 | 逐字 |
| SPRACU1A | TI SPRACU1A《AM64x/AM243x DDR Board Design and Layout Guidelines》（主体 DDR4，另有 LPDDR4 一章） | A 版，2021-06 | PDF 页、章节号 | 笔记-通用读 PDF 文字层 |
| AN5097 | NXP AN5097《Hardware and Layout Design Considerations for DDR4 SDRAM Memory Interfaces》 | Rev. 1，2016-07 | PDF 页 | 笔记-通用读 PDF 文字层 |
| Microchip | Microchip 在线文档：PolarFire 的 6.1.1（DDR3）、7.4.2.3（LPDDR4）；SAM9X75 的 4.1（位和字节交换） | 页面未写版本 | 小节号 | 网页文字（笔记-通用） |
| UG863 | AMD UG863《Versal PCB Design》的 “Required Memory Routing Guidelines for All Interfaces”、“Physical Design Rules for DDR4 Signals” | 页面未写版本 | 网页小节名 | **网页摘要**（WebFetch 的小模型按提问摘出，引文没和原文逐字核对） |
| Olney | Barry Olney，Design007 专栏《Beyond Design: DDR3/4 Fly-by vs. T-topology Routing》 | 2016-06 | — | **网页摘要**，只读到开头 |
| JLC 博客 | 嘉立创博客《Effective Escape Routing Strategies for High-Density BGA Success》《DDR5 PCB Layout Guidelines》 | 无日期 | 文章名 | 网页文字（笔记-通用）；板厂文章，没引文献 |

## 拓扑

- 数据线（DQ、DM、DQS）点对点：SoC → 封装 → 出线段 → L1 → SDRAM，没有分支。`HS p.32` · 原文
- CSn、CKE、ODT、CLK 和地址命令：SoC → 封装 → 出线段 → L1 → 分支点 → L2a、L2b 各到一颗 SDRAM；图里没有端接电阻，分支点画成小圆圈，没标是过孔还是线上分叉。`HS p.33` `HS p.34` `HDG p.179–181` · 原文
- “For DDR3/DDR3L 4 16bit 2CS, DQ uses T topology (one drive two), CA uses double T topology (one drive four).” `HDG p.18` · 原文
- DDR3/DDR3L + ECC（六颗 16 位，2CS）：DQ 用 T（一驱二），CA 用 fly-by（一驱六）。`HDG p.18` `HDG p.19` `HS p.36` `HS p.37` · 原文
- DDR4 两颗 16 位 1CS：DQ 点对点，CA 用 T（一驱二）。`HDG p.19` · 原文
- 两颗 16 位单片选的 DDR3 对应点对点数据拓扑加 T 型 CA 拓扑。依据：四颗配置每个 DQ 驱两个 rank `HDG p.18`，两颗单片选时每个 DQ 只到一颗，与点对点数据图一致 `HS p.32`。· 推断
- T 型分支 L2a、L2b 各 “Less than 600mil, make sure the traces are as short as possible”，两支之差 ≤ 20 mil；三份文件数值相同。`HS p.33` `HS p.34` `HDG p.179–181` `CHK 43` · 原文
- 平衡 T 型的两支尽量短、尽量相等。`HS p.28` · 原文
- fly-by（ECC）的链：主干 M → 各颗支线 BI → 末端 T3 → R1 接 VTT；“BI1 trace length shall be kept as short as possible”；各段长度、颗粒间距没给数。`HS p.30` `HS p.36` · 原文
- 清单把 fly-by 绑在 DDR3 + ECC 上；另一条：“DDR3 采用Fly-by拓扑：请直接套用Rockchip提供的DDR参考模板。” `CHK 14` `CHK 44` · 原文
- DDR4 的 T 型要在分支点串电阻：“the series resistor must be placed at the branch point to improve the quality of the clock signal”；DDR3 的对应条目（`HDG p.18` `CHK 13` `CHK 43`）没有这句。`HDG p.19` `CHK 15` · 原文
- EVB1 的 CLK 分叉过孔在 (128.93, −77.88)，落在两颗 DRAM 之间的走廊里，离 A 的球区边约 6.0 mm、离 B 约 5.5 mm（算：分叉过孔坐标减球区边坐标；B 的球区边由 A 对称推出）。`笔记-包地 §0` `笔记-fly-by §5.3` · 官方板
- EVB1 的 CLK：SoC 到分叉过孔 8.4–8.8 mm 在 TOP，之后 L4 上 10.8–11.7 mm，到 DRAM 前 1.9–3.9 mm 回 TOP。`笔记-包地 §0` · 官方板
- EVB1 分叉后的分支段合计约 13–16 mm（约 500–610 mil）（算：L4 段与回 TOP 段两个范围的端点相加，不是逐网络量值）。`笔记-fly-by §5.3` · 官方板
- EVB1 原理图：每个分支起点一颗 0 Ω（CLKP、CLKN、CKE、CS0n、ODT0 各 A、B 一颗，共 10 颗）；干线 CLK 上 49.9 Ω 两颗加 100 pF；其余地址线没有这类电阻。`EVB1 原理图 p.25` · 官方板
- EVB1 的地址命令量下来是平衡 T：每根地址网络只接 SoC 和两颗颗粒三个点，没有接 VTT 的电阻；分叉点都在两颗颗粒之间（SoC 封装坐标约 (−25…−12, −27…−14) mm，坐标定义见 [96 球 DDR 颗粒的扇出](dram-96ball-fanout.md) 的朝向一节）；两条分支都在 L4，各长 10.2–12.4 mm，同一网络两支之差 ≤ 0.31 mm。`笔记-颗粒实测 二` `笔记-颗粒实测 7.4` · 官方板
- EVB1 两颗颗粒的地址区隔着一条 11.9 mm 宽的走廊面对面；地址主干走 L1 或 L6，分支走 L4。`笔记-颗粒实测 7.4` `笔记-颗粒实测 5.1` · 官方板
- EVB1 的 CK、CKE、CS0N、ODT0 在分叉处每支各串一颗 0 Ω；CK 的 R3302、R3303 一颗在顶面、一颗在底面，叠在同一个坐标上。`笔记-颗粒实测 二` · 官方板
- 点对点 DDR3 “do not have to be implemented using a fly-by architecture”；树形 “minimal timing skew concerns”，CA “likely do not require termination”；fly-by 时钟与数据之间偏斜大、要端接。`TN41-13 p.4` · 原文
- 点对点里即使用了 fly-by，“generally better to hard code the skews rather than use the write-leveling feature”。`TN41-13 p.4` · 原文
- 写均衡只在同面四颗以上、时钟菊花链时才有用；时钟链四颗时每颗相差 150–200 ps。`TN41-13 p.9 或 p.13`（页码待对，见“未核对”） · 原文
- 表 8（DDR3-1333 仿真，一个控制器带两至四颗）：树形加 VTT 抖动 5 ps、余量 140 mV；树形不串阻 28 ps、510 mV；树形串阻 33 ps、560 mV；fly-by 5 ps、100 mV；仿真值不是推荐，要自己仿真。`TN41-13 p.16–20` · 原文
- 树形同一网络的各分支匹配到 1 mm 内，并说选 1 mm 是任意的。`TN41-13 p.10` · 原文
- DDR2 用平衡 T，DDR3 改 fly-by；T 的多段支线带来不等的偏斜；fly-by 各颗延迟不同，靠读写均衡补。`SPRABI1 §3.1` · 他厂
- “TI does not recommend the use of DDR3 without leveling”。`SPRABI1 §6.2.2` · 他厂
- fly-by 支线：地址/命令/控制 < 80 mil，支线之间 ±10 mil；时钟支线 < 40 mil。`SPRABI1 表 6-2` `SPRABI1 表 6-3` `SPRABI1 表 6-6` · 他厂
- T 型 “Termination resistors not required … limited to 4 DDR chips”；fly-by “Bus termination resistors are required”；T 型要 “balanced routing”，避免多次换层，不跨分割参考面。`IMX6 §3.6.2` `IMX6 §3.6.3` `IMX6 §3.6.4` · 他厂
- 两颗 16 位 DDR3 用 fly-by；单颗点对点是成本优化方案。`AN5122 §2.1` `AN5122 §3.1` `AN5122 §3.2` · 他厂
- 两颗 x8 组成 16 位时用 A1/A2/A3 链加末端 Vtt，不是 T；“Source termination (series resistor at driver) is specifically not allowed.” `AM335x §7.7.2.3`（表 7-68 脚注 13） · 他厂
- 双 fly-by（中途分叉）多一个不连续点，两分支要等长，分叉前主干要长于分支；第一颗到最后一颗飞行时间差 < 0.69 tCK。`EMIF §2.6.5.1` · 他厂
- DDR3 章节只有 fly-by，T 分支只出现在 QDR II+ 章节。`UG583`（出处未写页码） · 他厂
- DDR3 不用平衡 T 的说法：“The general concept of a balanced line topology is not used in DDR3 implementations in favor of fly-by topology”。`SPRABI1 §3.1`（笔记-通用读作 p.3） · 他厂
- DDR4 要求 fly-by，“Balanced-T routing, previously used for DDR2 layouts, is not supported”；每颗颗粒处有一小段支线，要短、长度相近。`SPRACU1A p.13 §2.13` · 他厂
- LPDDR4 的分支尽量短，分支等长信号更好；主干和分支一般同阻抗。`Microchip 7.4.2.3` · 他厂
- T 型难布，四颗背靠背的双 T 尤其难；分支长度等数字没读到。`Olney` · 他厂
- 单 rank 时所有 SDRAM 和 SoC 一起放顶面。`SPRABI1 §6.3.1.3`（p.16） · 他厂
- DDR4 的颗粒全放同一面，最好和处理器同面。`SPRACU1A p.13 §2.13` · 他厂

### 不一致

- DDR3 的地址命令：两颗、四颗 DDR3 用 T 或双 T `HDG p.18` `HS p.33` `HS p.34` · DDR3 不用平衡 T，用 fly-by `SPRABI1 §3.1`（TI 讲自己的 KeyStone，但句子写的是 DDR3 一般做法）
- DDR4 两颗的 CA：用 T `HDG p.19`，EVB1（DDR4）实测平衡 T `笔记-颗粒实测 二` · DDR4 不支持平衡 T `SPRACU1A p.13 §2.13`（TI 讲自己的 AM64x）

## 端接和附属器件的位置

- CLK 的 RC：CLKP、CLKN 各串 49.9 Ω 1%，汇到一颗 100 pF 接地；图 3-41 把它画成分支点上的第三条支路；正文 “RC circuit is placed at the branch point”。`HDG p.18` `HDG p.179` · 原文
- AIoT 参考原理图第 26 页（DDR3 4 × 16 bit）的 CLK 端接：DDR3_CLKP、DDR3_CLKN 各串 R3105、R3107（49.9 Ω 1 % 0402），汇到 C3104（100 pF C0G 50 V 0402）接地；框里写 “For better EMI. Place close to CLKP/N signal terminal.”。`AIoT 第 26 页` · 原文
- “CLKP/N之间的RC电路必须在分支点上”；加 RC “可改善信号质量和降低EMI”。`CHK 43` `CHK 13` · 原文
- 两颗 T 型配置没有 VTT 端接（T 型图里没有）。`HS p.33` `HS p.34` `HDG p.18` · 原文
- fly-by（ECC）的时钟、控制、地址：“add 39ohm resistor to the VTT power at the end”；R1 “recommend 39ohm or 43ohm”。`HDG p.19` `HS p.30` · 原文
- fly-by（ECC）时 CLKP/N 之间在 RK3568 端预留 2 pF，尽量靠近 RK3568；T 型配置没有这一条。`HDG p.19` `HDG p.183` `CHK 14` · 原文
- VREF 线与其他信号 ≥ 3 倍线宽，尽量包地，线宽 ≥ 15 mil。`HDG p.178` `CHK 70` · 原文
- DRAM 的 RESET 脚预留 1 nF（防 ESD），靠近管脚。`HDG p.17` `HDG p.178` `CHK 21` `CHK 73` · 原文
- fly-by 末端 39–42 Ω 接 VTT（首选 39 Ω 1%），放在最后一颗之后，到电阻的线 ≤ 500 mil；时钟每路 39 Ω 串 0.1 µF 接 VDDQ。`SPRABI1 §6.2.1` · 他厂
- “External terminations may not be required — the only way to determine … is to perform complete simulations”。`SPRABI1 §6.2.1` · 他厂
- 到 VREF 脚的线宽 ≥ 30 mil、越短越好，离别的网络 ≥ 15 mil；全走顶层，用地隔离。`SPRABI1 §6.3.1.8` · 他厂
- fly-by 地址/命令末端 56 Ω 接 VTT（Ω 符号在文本抽取里丢了，按上下文读），差分时钟用一颗 100 Ω 跨接；单颗点对点不端接，33 Ω 串阻放在 SoC 一侧。`AN5122 §3.1` `AN5122 §3.2` · 他厂
- ZQ 电阻的线尽量短、远离干扰源。`AN5122 §3.3` · 他厂
- 点对点可用串阻代替 VTT，串阻加驱动阻抗 “slightly less than the trace impedance”；DDR3 数据线靠 ODT，或把串阻放在传输线中间。`TN41-13`（出处未写页码） · 原文
- VREF 的产生、VREF 脚的 1 nF 去耦、精度和 VTT 岛：见 [DDR3 的电源、VTT、VREF 和去耦](ddr3-power.md)。

### 不一致

- CLK 的 RC 放哪：图 2-19、3-42 的红框注释 “Place close to CLKP/N signal terminal” `HDG p.18` `HDG p.179` · 正文和清单写在分支点 `HDG p.179` `CHK 43`

## 阻抗

- DDR3 T 型的数据、控制、命令：单端 50 Ω ±10%，差分 100 Ω ±10%。`HS p.32–34` `HDG p.179–181` `CHK 24` · 原文
- T 型主干和支线阻抗相同；fly-by（ECC）的控制线 M 段 43 Ω ±10%、其余段 50 Ω，命令/地址 M 段 50 Ω。`HS p.36` `HS p.37` `HDG p.183` `HDG p.184` · 原文
- 两块官方板 TOP/BOTTOM 数据线宽 3.5、3.8、4 mil，4 mil 占多数；DQS、CLK 3.8 mil；SoC 球区出线段 3.5 mil；EVB1 L4 上的地址线 4 mil。`笔记-官方叠层 §2.3` · 官方板
- DQ 总线 40 Ω 附近、驱动 34 或 40 Ω 时余量最大，45、50、60 Ω 也可。`TN41-13 p.15–16` · 原文
- DQS 差分线与 DQ 同宽时，差分阻抗略小于两倍单端，造成上升时间差和偏移；做细到差分等于两倍单端则没有偏移。`TN41-13 p.15–16` · 原文
- 单端 50 Ω ±5%，差分 100 Ω ±5%。`SPRABI1`（出处未写页码） · 他厂
- 单端 55 Ω ±10%，差分 100 Ω ±10%。`AN5122 §5.3` · 他厂

## 线距

- 字节内 DQ 与 DQ、DQ 与 DM ≥ 2 倍线宽。`HDG p.179` `HS p.32` · 原文
- 字节组之间 ≥ 2 倍线宽（表 21 的 “Byte-to-byte spacing” 是间距，不是长度）。`HS p.32` · 原文
- 地址命令之间 ≥ 2 倍线宽。`HS p.33` `HS p.34` `HDG p.180` `HDG p.181` · 原文
- 同层走线与 GND 铺铜保持 3 倍线宽；这条针对高速差分，没有专指 DDR。`HS p.9` · 原文
- 两块官方板上一对 DQ 两根之间边到边 0.254 mm（10 mil，2.5 倍线宽）；DQS、CLK 对内 0.152 mm（6 mil）。`笔记-包地 §1 summary.py` · 官方板
- EVB1 颗粒到 SoC 的总线（两个球区框外 ≥ 0.5 mm 的线，每 0.25 mm 取一点）：同组线之间边到边中位 0.254 mm（2.5 倍线宽），10% 分位 0.15–0.25，最小 0.152（1.5 倍）；到任何别的铜中位 0.11–0.23，主要是隔一倍线宽的包地线。球区外 DDR 线宽 0.1016 mm。`笔记-颗粒实测 5.4` `笔记-颗粒实测 二` `笔记-颗粒实测 五` · 官方板
- 各家的线距写法（都是他厂）：

| 来源 | 写法 | 口径 |
|---|---|---|
| Intel | DQ/DQS/DM、地址命令 ≥ 3H，时钟 ≥ 5H；“recommendations, not hard requirements” `EMIF §2.6.4` | 边到边，H 为到最近回流面的距离 |
| TI | ≥ 5W，含蛇形；4W 可用但不适合 1066 MT/s 以上；别的信号不进 DDR3 走线通道 `SPRABI1 §6.3.1.3` | 中心距 |
| ST | ≥ 3S；BGA 下面不适用，冲突段尽量短；避免 S-1S `AN5122 §5.1` | 边到边，S 为线到参考面的距离 |

### 不一致

- DQ/DM 与 DQS：≥ 3 倍线宽 `HDG p.179` · 建议 ≥ 3 倍、至少 2 倍 `HS p.32`
- CLK 与其他所有线：≥ 3 倍线宽 `HDG p.180` · 建议 ≥ 3 倍、至少 2 倍 `HS p.32`

## 包地

- 表层走线时 DQS 全程包地；DQ/DM 走 G-S-S-G，S-S ≥ 2 倍线宽，G-S 1 倍线宽；地线每 200 mil 内有地过孔。`HDG p.179` `CHK 41` · 原文
- 表层 CLK 全程包地，地线每 200 mil 内有地过孔。`HDG p.180` `CHK 45` · 原文
- 4 层板：CSn/CKE/ODT 和其他地址命令在底层走 G-S-S-G。`HDG p.180` `HDG p.181` · 原文
- LPDDR4X 模板：“DDR数据线和地址线每两根信号包地，地线及其铜皮到信号线的距离为 0.1MM”。`LP4X 说明 6` · 原文
- 两块官方板的包地是 TOP 层的 GND 走线；TOP 的 GND 铺铜在包地线外侧，不在两根信号之间。`笔记-包地 §1 guard.py` · 官方板
- 包地线到信号边到边中位：EVB1 0.102 mm（4 mil，1 倍线宽），95 分位 0.36；LP4X 板 0.118。`笔记-包地 §1 summary.py` · 官方板
- 包地线宽 0.102 mm 的样点 EVB1 约 65%、LP4X 板约 50%；0.406 mm 约 28%、38%。`笔记-包地 §1 summary.py` · 官方板
- 两根地线之间：DQ 两根，DQS 一对，DM 一根；相邻两对 DQ 共用中间那根地线。`笔记-包地 §1 xsec.py` · 官方板
- EVB1 一个字节组 11 根线在 TOP 上分三条走廊（偶数位 DQ、奇数位 DQ、DM 加 DQS），走廊相隔 3–4 mm、中间有别的线；x = 126.0 处含包地的宽 1.65、2.31、1.16 mm。`笔记-包地 §1 size.py` `笔记-包地 §6 size.py` · 官方板
- 包地线上的地过孔 0.4/0.2 mm；沿线间距 EVB1 TOP 中位 2.45 mm、最大 9.45 mm，52 个里 9 个超过 200 mil；LP4X 板中位 1.32 mm、最大 6.16 mm，106 个里 4 个超过。`笔记-包地 §2 vias.py` · 官方板
- EVB1 低字节球区外每个样点到最近 GND 过孔都不超过 2.54 mm（100 mil）。`笔记-包地 §2 vias.py` · 官方板
- EVB1 偶数位走廊：上沿包地线 5 个地过孔，下沿 3 个，中间共用的那根只在起点一个，之后 9.45 mm 没有。`笔记-包地 §2 vias.py` · 官方板
- 中间共用的包地线靠两头和外侧地线的过孔接地，不是每根包地线自己打孔。依据：EVB1 偶数位走廊的地过孔坐标 `笔记-包地 §2 vias.py`。· 推断
- 包地从 SoC 一侧第一次出现（连续 ≥ 0.5 mm）离 SoC 球区外壳中位 +0.85 mm（−0.65 至 +2.47）；最后一次离 DRAM 球区中位 +0.66 mm（−3.29 至 +1.70）；LP4X 板为 0.03、0.91 mm。`笔记-包地 §3 startstop.py` · 官方板
- 中途没有包地的最长一段：EVB1 19 根里 17 根 ≤ 1.9 mm，最长 4.10、4.15 mm；LP4X 板最长 4.20 mm。`笔记-包地 §3 startstop.py` · 官方板
- EVB1 低字节球区外 311.6 mm 中，两侧 0.30 mm 内都没有地 15 处共 21.9 mm（7%），只有一侧有地 13 处共 12.8 mm；LP4X 板两侧都没有 19 处共 26.8 mm。`笔记-包地 §7 contradictions.py` · 官方板
- EVB1 低字节 DM 球区外：两侧有地 39.9%，单侧 35.0%，两侧都没有 25.1%。`笔记-包地 §7 contradictions.py` · 官方板
- LP4X 板 DQS1P_A 那处蛇形旁的包地线不跟着绕，仍是直线；这一段线到包地 0.20–0.35 mm，其余地方 0.10 mm。`笔记-包地 §4 serp.py` · 官方板
- 两块官方板的对内补偿凸起处包地线不跟着绕，凸起处地线离信号 0.19–0.20 mm。`#37` · 官方板
- EVB1 颗粒一头：L1、L6 上 0.25–0.41 mm 宽的地线伸进颗粒框的空白边带，带缝合过孔。`笔记-颗粒实测 7.2` · 官方板

### 不一致

两条都是 DDR3 的文字对 DDR4 / LPDDR4X 的板子。

- 包地线上的过孔：每 200 mil 内一个 `HDG p.179` `CHK 41` · EVB1 沿线 9 处超过 200 mil，最大 372 mil，但每个样点 100 mil 内都有地过孔 `笔记-包地 §2 vias.py`
- DQS、CLK 全程包地 `HDG p.179` `HDG p.180` · EVB1 DQS 对 8.2%、CLK 对约 30% 的长度有一侧不是地也不是伙伴线 `笔记-包地 §5 analyze_lane.py`

## 差分对（DQS、CLK）

对内补偿放哪、什么形状、谁不许补这类通则在[差分对](diff-pair.md)。

- DQS_P 对 DQS_N < 12 mil。`HS p.32` `HDG p.179` `CHK 38` · 原文
- CLK_P 对 CLK_N < 12 mil。`HS p.32` `HDG p.180` `CHK 39` · 原文
- 封装内 P、N 长度差：DQS 字节 0 约 9.8 mil、字节 1 约 6.4、字节 2 约 13.4、字节 3 约 3.4；CLK 约 8.6（CLKP 322.4、CLKN 313.8）（算：PKG 中 P − N）。`PKG` · 原文
- 字节 2 的 DQS 对在封装里已差 13.4 mil，超过 12 mil，要在板上反向补偿；CLK 的 12 mil 里封装已占 8.6。依据：长度要含封装 `HS p.6`，窗口 `HS p.32`，封装差 `PKG`。· 推断
- 官方板 11 对（EVB1、LP4X 板）全部在 TOP 出球：外圈球的线从盘心斜出、偏心 0.05–0.08 mm 后直出；内圈球的线沿轴线 0.19–0.21 mm 后 45° 拐进通道中心（偏 0.30–0.32 mm）直出。`#37` · 官方板
- 内圈球的线走的通道另一侧总是地球；线边到外圈球焊盘 0.102–0.121 mm，到地球 0.127–0.152 mm。`#37` · 官方板
- 官方板差分对中心距 0.249 mm、间隙 0.152、线宽 0.0965；11 对里 7 对在离外圈球中心 0.01–0.26 mm 处开始并行，其余 4 对 0.40–0.95 mm（出球口先放了补偿凸起）。`#37` · 官方板
- 官方板的对内补偿是梯形小凸起：高 0.152 mm、顶 0.279、45° 斜边、周期 0.864，每个补 0.126 mm；EVB1 另有一处高 0.210；位置有紧贴出球口的，也有在包地直线段上的，TOP 和 BOTTOM 都有。`#37` · 官方板
- LP4X 板 DQS1P_A（只在 P 线上）一处梯形蛇形：3 个凸起，高 0.152 mm，周期 0.86 mm，整段 2.3 mm；凸起背向伙伴线，对内间距从 0.152 变 0.305 mm。`笔记-包地 §4 serp.py` · 官方板
- 剩余对内差（板上加封装内）：LP4X 板六对 −0.12 至 +0.10 mm；EVB1 五对 −0.41、+0.71、+1.26、+0.11、+0.60 mm，没有补平，DQSU_A 的凸起还加在长的那根上。`#37` · 官方板
- 同一对的换层过孔 0.4/0.2 mm，P、N 中心距 0.552 mm（一例 0.508），颗粒端 0.65；最近的地过孔 SoC 端 0.51–0.75 mm、颗粒端 0.65–1.69 mm。`#37` · 官方板
- 整对一起绕：只有 LP4X 板 CLK_B 一处，一个高 0.15 mm 的梯形，不是连续蛇形。`#37` · 官方板
- EVB1 低字节 DQS 对（TOP，球区外 40.4 mm）两侧都是地或伙伴线的样点占 91.8%。`笔记-包地 §5 analyze_lane.py` · 官方板
- EVB1 CLK 对（SoC 到分叉过孔，TOP，球区外 18.2 mm）：一侧伙伴一侧地 70.1%，一侧空 23.6%，分叉处三根并排 6.3%。`笔记-包地 §5 analyze_lane.py` · 官方板
- LP4X 板 DQS 两侧地或伙伴 86.0%，CLK 87.8%。`笔记-包地 §5 analyze_lane.py` · 官方板
- 各家对 DQS、CK 对内的要求（都是他厂）：

| 来源 | 对内 | 备注 |
|---|---|---|
| TI | ±1 mil `SPRABI1 §6.3.1.6` `SPRABI1 §6.3.1.7` | 表里写 “Skew between DQS pairs”，对内还是对间没说清 |
| AMD | 2 ps = 12 mil（按 169.5 ps/in）`UG583 DDR3 SDRAM Routing Constraints` | |
| Intel | P 对 N ±2 ps，对与对 ±5 ps `EMIF`（出处未写页码） | |

- 字节组的数据线和 DQS 走同一层。`UG583 General Memory Routing Guidelines 第 9 条` · 他厂
- DQS 对点对点，按差分对走，板上不端接，任何残桩都不允许；本字节组的 DQ、DM 沿同一条路走，以便和 DQS 对等长。`SPRACU1A p.16 §2.14` · 他厂
- EVB1 颗粒一头 DQS、CK 对的出球、并行距离和一对过孔的间距，见 [96 球 DDR 颗粒的扇出](dram-96ball-fanout.md) 的差分对一节。
- EVB1 的 CK 分支在颗粒框边有整对的蛇形（U3301 那一支，离框 0–2.9 mm）；DQSU_P（U3300）上有对内补偿的小凸起。`笔记-颗粒实测 5.6` · 官方板

## 等长

- DQ 对本字节 DQS 不用严格等长，建议 < 600 mil，DQ 尽量短；DM 对 DQS 同样 < 600 mil。`HS p.32` `HDG p.179` `CHK 36` `CHK 37` · 原文
- DQS 对 CLK < 1500 mil，没写哪根该长。`HS p.32` `HDG p.179` `HDG p.180` `CHK 40` · 原文
- CSn、CKE、ODT 对 CLK < 30 mil。`HS p.33` `HDG p.180` `CHK 42` · 原文
- 其他地址命令对 CLK < 600 mil（HS 写作 L1 段）。`HS p.34` `HDG p.181` `CHK 42` · 原文
- fly-by（ECC）：CSn/CKE/ODT 对 CLK < 60 mil，其他地址命令 < 600 mil，CLK 对内 < 12 mil，CLK 对 DQS < 1500 mil。`HS p.36` `HS p.37` `HDG p.182–184` · 原文
- “Compensate the PCB delay through software”。`HDG p.12` · 原文
- EVB1 同一字节组 TOP 长度从 12.3 mm（DQL0_A）到 22.7 mm（DQL7_A），靠走廊绕路拉长。`笔记-包地 §4` · 官方板
- EVB1 每组板上长度（平面长度，颗粒焊盘到 SoC 焊盘）：U3300 低字节 12.6–23.0 mm、高字节 12.4–23.7；U3301 低字节 20.0–26.8、高字节 11.1–19.1。加上 SoC 封装内引线（PKG，Draft 表），同组仍差 5.4–10.2 mm；DQ 对本组 DQS 的平均差 −2.5 至 +8.9 mm。`笔记-颗粒实测 5.5` · 官方板
- EVB1 的数据线上没有蛇形。`笔记-颗粒实测 5.6` · 官方板
- 字节组之间不要求、也不推荐等长，只在字节内等长。`SPRACU1A p.19 §2.16` · 他厂
- 跨所有字节组的等长也重要，要满足 JEDEC 的 tDQSS。`AN5097 p.11` · 他厂
- 数据位周期的 1%（±0.5%），数值是任意取的，有不确定因素时取更紧的。`TN41-13 p.10` · 原文
- 按字节组（DQ[7:0]、DM、DQS 对）分组，地址命令控制和时钟另成一组。`SPRABI1 表 6-1` `AN5122 §6.1` `AN5122 §6.2` · 他厂
- 两颗 16 位 fly-by：不对所有字节用同一个等长，每颗的两个字节各自一起配；两颗的字节组之间差 ≤ 1300 mil，地址命令、CK 两颗之间同样 ≤ 1300 mil。`AN5122 §6.1` `AN5122 §6.3` · 他厂
- 写均衡能纠正的命令延迟减数据延迟，上限 2500 ps，不随速率变。`SPRABI1 §6.3.1.9` · 他厂
- 不推荐 serpentine（会引起正交传播，信号完整性变差），优先用 switchback 图形（图没读到）。`AN5122 §5.2` · 他厂
- 各家的等长数（都是他厂；AMD、Intel 是网页摘要）：

| 项目 | TI | ST | AMD | Intel |
|---|---|---|---|---|
| 字节组内 DQ/DM 对 DQS | ±10 mil `SPRABI1 表 6-4` | ±40 mil `AN5122 §6.1` | ±10 ps ≈ ±58 mil `UG583 DDR3 SDRAM Routing Constraints` | ±10 ps，封装球量到封装球；不要指望 FPGA 纠正超过 20 ps `EMIF`（出处未写页码） |
| 地址命令对时钟 | 每颗分段 ±20 mil，支线之间 ±10 mil `SPRABI1 表 6-2` `SPRABI1 表 6-3` | 比 CK 短 0–40 mil `AN5122 §6.3` | ±8 ps ≈ ±47 mil `UG583 DDR3 SDRAM Routing Constraints` | ±20 ps `EMIF`（出处未写页码） |
| DQS 与 CK 的方向 | — | DQS 比 CK 短 0–590 mil，CK 最长 `AN5122 §6.1` | — | 每颗 CK − DQS > 0（写均衡需要）`EMIF`（出处未写页码） |
| 总长 | — | CK ≤ 4.72 in `AN5122 §6.3` | 地址命令控制 6.15 in（1 个负载）至 12.15 in（9 个负载），数据 7.0 in `UG583 DDR3 SDRAM Routing Constraints` | 到第一颗：地址命令控制时钟 7 in，DQ/DQS 5 in `EMIF`（出处未写页码） |
| 蛇形 | 线距 5W 含蛇形 `SPRABI1 §6.3.1.3` | 不推荐 serpentine `AN5122 §5.2` | — | — |

### 不一致

- 字节组之间要不要等长（都是 DDR4）：不要求也不推荐 `SPRACU1A p.19 §2.16` · 也重要，要满足 tDQSS `AN5097 p.11`

## 封装内引线和长度的计法

- “Trace length should include package length and via length.” `HS p.6` · 原文
- PKG 逐球给封装内引线长度（mil），约 293 个球，状态 Draft。`PKG` · 原文
- DDR3 相关球的封装内长度（mil）：DQ 字节 0 184–304、字节 1 85–256、字节 2 155–278、字节 3 194–285；CS0n 223.6、CKE 312.8、ODT0 181.1、CS1n 316.4、ODT1 344.4；其余地址类 139–311。`PKG` · 原文
- CSn/CKE/ODT 对 CLK 的 30 mil 窗口里，封装长度最多差约 140 mil（ODT0 对 CLKP），不计封装长度就做不到；DQ 对 DQS 的 600 mil 窗口受影响小。依据：`HS p.6` `HS p.33` `PKG`。· 推断
- 匹配的线过孔数尽量相同；一个过孔最多按 20 ps 计。`TN41-13 p.12` · 原文
- 外层传播延迟比内层约小 10%。`TN41-13 p.10 或 p.11`（页码待对，见“未核对”） · 原文
- “All length-matching is based on an equivalent stripline length”，长线应走带状线。`SPRABI1 §6.3.1.3` · 他厂
- 长度计 “substrate length + via length + board track length”。`AN5122`（出处未写页码） · 他厂
- 800 MHz 以上计封装内长度。`EMIF`（出处未写页码） · 他厂
- 取封装延迟的中值；169.5 ps/in 基于它自己的叠层。`UG583`（出处未写页码） · 他厂

## 参考面、换层和过孔

- DDR 走线的参考层应是完整地平面，避免连续过孔切断回流。`HDG p.177` `CHK 63` · 原文
- 不得跨不同平面；VCC_DDR 平面保持完整，平面内不走线；避免缝隙。`HDG p.177` `HDG p.178` `HS p.26` `CHK 65` `CHK 66` · 原文
- 优化换层过孔的位置和间距，不要大面积破坏电源层、地层铺铜，被分割的要手工连接。`CHK 65` · 原文
- 6 层和 4 层各层的参考关系（含 4 层板底层以 VCC_DDR 平面为参考）：见 [叠层：官方建议和公开设计](stackup.md) 的瑞芯微 6 层、瑞芯微 4 层两节。
- DDR 信号尽量放 TOP、Signal、Bottom 层，使信号回流阻抗最小；没有按数据、地址、时钟分层的规定。`HDG p.177` · 原文
- 3200 Mbps 下尽量不换层；必须换层时，DQ 并排的换层过孔 ≤ 2 个，每个信号的换层过孔 ≤ 2 个。`HDG p.178` `CHK 67` · 原文
- 参考面从地换到电源（或反过来）时，每 3–4 个信号过孔加一颗 100 nF 缝合电容。`HDG p.178` `HS p.26` `CHK 67` · 原文
- 过孔残桩超过 12 mil 要仿真评估。`HS p.10` · 原文
- 4 层板信号换层处，沿线加 GND 线和 GND 过孔。`HS p.27` · 原文
- 过孔本身的几何（走线离过孔焊盘 6 mil、LPDDR4X 模板的换层过孔间距 ≥ 0.7 mm 和 0.2/0.4 mm 规格、两块官方板全是通孔、过孔尺寸、信号过孔之间的距离和对应的不一致）：见 [BGA 扇出](bga-fanout.md) 的瑞芯微 RK3568 的扇出要求一节和官方板：过孔和焊盘一节。
- EVB1 数据线（DQ、DQS、DM）只用 TOP 和 BOTTOM；地址、命令、时钟借 L4 约 18–20 mm，换层过孔 3–4 个；CLK 过孔 1–2 个。`笔记-官方叠层 §2.2` · 官方板
- LP4X 板的 DDR 信号只用 TOP 和 BOTTOM，L4 上为 0。`笔记-官方叠层 §2.2` · 官方板
- 两块板数据线最多 2 个过孔，是从 SoC 球下到 BOTTOM、再到颗粒球上来，不是中途换层。`笔记-官方叠层 §2.2` · 官方板
- 信号过孔到最近 GND 过孔：LP4X 板中位 0.65 mm、90 分位 0.94、最大 1.95；EVB1 中位 0.71、90 分位 2.13。`笔记-官方叠层 §2.3` · 官方板
- 只算字节组的信号过孔：EVB1 52 个，最近 GND 过孔中位 0.66 mm（0.51–1.69），30 mil 内 40 个；LP4X 板 48 个，中位 0.65，30 mil 内 41 个。`笔记-包地 §2 vias.py` · 官方板
- “no splits are allowed under any DDR3 routes”；IO 电源面在 DDR3 走线区外可以开缝。`SPRABI1 §6.3.1.3` · 他厂
- IO 电源面可做地址/命令/控制的参考面，条件是电容分布在整个面上；数据线必须 “adjacent to a solid ground plane”。`SPRABI1 §6.3.1.2` `SPRABI1 §6.3.1.6` · 他厂
- 数据线每根最多两个过孔，同字节组过孔数相同、走同一层；数据组不许有中点过孔；同一路径同一段的过孔数相同。`SPRABI1 §6.3.1.3` `SPRABI1 §6.3.1.6` · 他厂
- 数据组走靠近板底的层以缩短残桩；盲埋孔、背钻在标准速率下不要求。`SPRABI1 §6.3.1.2` `SPRABI1 §6.3.1.3` · 他厂
- “Any signal layer switching via needs to have one ground via within a 50 mil perimeter range.” `UG583 General Memory Routing Guidelines 第 11 条` · 他厂
- 4 层板信号从顶层换到底层时，过孔旁放 100 nF 接 L2 GND 与 L3 VDD_DDR，“absolutely necessary”；放不下时一组过孔共用一颗。`AN5122 §5.6` · 他厂
- 4 层板底层地址/控制线以 L3 的 VDD_DDR 整面为参考，该面要盖住底层所有 DDR 线。`AN5122 §5.5` `AN5122 §6.5.1` · 他厂
- “If anything is overlooked, it will be the current return path”；二维板级仿真假设理想回流，要靠目检。`TN41-13 p.10` · 原文
- EVB1 颗粒到 SoC 每根网络的过孔：数据 0 或 2 个，地址 2–3 个，CK 2 个（另有 0 Ω）。`笔记-颗粒实测 5.2` · 官方板
- EVB1 数据线的层：留在 L1 的那组 11 根里 9 根全程 L1，DM、DQ1 走 L1→L6→L1；打孔下 L6 的那组在颗粒上 L1 狗骨头→L6→L1，第二个过孔在 SoC 自己的扇出里（6–7 根），或在两颗芯片之间（4–5 根，离颗粒框 1.2–4.9 mm、离 SoC 框 0.6–4.0 mm）。`笔记-颗粒实测 5.1` · 官方板
- EVB1 中途过孔的排法：DQS 对的两个孔相距 0.55 mm，同组其余的孔彼此 ≥ 1.29 mm；每个孔离最近的地过孔 0.51–0.69 mm；没有成排的过孔阵，一根一个、错开放。`笔记-颗粒实测 5.3` · 官方板
- DDR3 至少用四层布线层：两层给地址命令控制，两层给数据组。`SPRABI1 §6.3.1.2`（p.16） · 他厂
- DDR3 的地址命令全放在一层信号层，以控制组内偏斜。`Microchip 6.1.1` · 他厂
- 同一数据组全走一层，过孔数相同、过孔筒长相同。`SPRACU1A p.16` · 他厂
- 同一字节组走同一关键层、过孔数相同；相邻字节组可以交替放在不同的关键层，便于从控制器出线；字节组的顺序不是要求。`AN5097 p.4` `AN5097 p.12` · 他厂
- 一个字节的数据、选通不要走在超过一层内层上；过孔数：数据和选通 2 个，地址命令控制和时钟 (2 × 颗粒数) + 2 个。`UG863`（笔记没分开记是两个小节里的哪一个） · 他厂
- 过孔之间的耦合可能是板级串扰的主要部分，相邻信号过孔之间可能要插地过孔；过孔反焊盘在参考面上留下的空洞也会打断回流；DDR 走线区内不许有线跨参考面的割缝。`SPRACU1A p.2` `SPRACU1A p.3` · 他厂
- 回流过孔要靠近换层处；每次参考面切换都要有缝合过孔或电容；回流旁路电容尽量多，最多每个信号过孔一颗。`SPRACU1A p.3` `SPRACU1A p.15` `SPRACU1A p.5 §1.4.3` · 他厂
- 每个换层过孔 50 mil 半径内要有一个地过孔；所有走线离地过孔都在 50 mil 半径内。`UG863 Required Memory Routing Guidelines for All Interfaces` · 他厂
- LPDDR4 换层时在信号过孔旁边放地过孔，没给距离。`Microchip 7.4.2.3` · 他厂
- 回流（缝合）过孔放在信号过孔附近；约 20–30 mil 内是常见的起点值。`JLC 博客`（两篇） · 原文
- DDR4：过孔残桩影响信号完整性，有时可能要背钻。`SPRACU1A p.2` · 他厂
- 残桩短的办法：高速线从靠顶的层出，厚板上背钻；或背钻，简单的板用盲埋微孔。`JLC 博客`（两篇） · 原文

### 不一致

- 换层缝合地过孔离信号过孔：25 mil `HS p.23` `CHK 67` · 30 mil `HDG p.177` `HDG p.178` · < 30 mil `HS p.8`
- 离参考面边缘：> 40 mil `HDG p.177` `CHK 64` · ≥ 12 mil `HS p.28` · 对高速差分 40 mil `HS p.11`
- 换层地过孔：25 mil 内要有 `HS p.23` · EVB1 字节组信号过孔 52 个里 12 个、LP4X 板 48 个里 7 个 30 mil 内没有 `笔记-包地 §2 vias.py`

## 数据线换位

- “For DDR3/DDR3L: Support the entire group swap between Byte; support DQ swap within Byte; The CA sequence cannot be swapped and must be allocated according to the schematic design.” `HDG p.14` · 原文
- DDR3 + ECC：ECC 字节固定，不能和别的字节互换；其余字节可整组换、字节内可换。`HDG p.14` · 原文
- 16 位总宽的模板，以及 16/32 位兼容的模板，“must use the template provided by RK, and no difference is allowed”。`HDG p.14` · 原文
- CA 顺序全部不支持调整。`CHK 7` · 原文
- 表 2-5：PHY 的 DQ0–DQ31 与 DDR3_DQ0–DQ31 顺序对应，是参考分配；同表 DDR4、LPDDR3 列的位序是打乱的（文本抽取列位错位，DDR3 一列按位名顺序读）。`HDG p.12` `HDG p.13` · 原文
- 四片 DDR4 共用数据线的注：“DM/DQS does not support exchange, branches must be equal in length strictly”；不在 DDR3 小节里。`HDG p.186` · 原文
- 整组字节互换指 DQ0–7、DM、DQS 一起搬，否则 DM、DQS 对不上字节；原文没有逐字写。依据：`HDG p.14`。· 推断
- HDG p.186 那句指 DM/DQS 不能与 DQ 或跨字节互换，不是对 DDR3 整组换位的禁令。依据：它在 DDR4 分支等长的段落里 `HDG p.186`，DDR3 小节没有这句 `HDG p.179–181`。· 推断
- x16 写均衡的 prime DQ 是低字节 DQ0、高字节 DQ8，其余 DQ 驱动低；“Two prime DQ on a x16 enable each byte lane to be leveled independently.” `MT41K p.130` `MT41K p.131` · 原文
- MPR 读出可以只用 prime DQ（x16 为 DQ0、DQ8）其余驱动低，也可以全部 DQ 输出。`MT41K p.152` · 原文
- 字节内任意换位在 DRAM 侧安全：读写走同一条换位，DRAM 只在写均衡和 MPR 时区分 DQ0/DQ8；SoC 侧是否受影响取决于 PHY。依据：`MT41K p.130` `MT41K p.152` `HDG p.14`。· 推断
- `ddrbin_param.txt` 有 `ddr3_bytes_map`（“The bytes remap in PHY”），没有 DDR3 的位级映射键；用户指南说换位值必须和硬件设计一致。`rkbin`（文件名，无页码） · 原文
- 地址线不能交换，同字节组内数据位可交换。`SPRABI1`（出处未写页码） · 他厂
- 四个字节可互换，字节内的位可互换。`AN5122`（出处未写页码） · 他厂
- DDR3、DDR2 支持同一字节组内的位交换，也支持字节组整组互换；换字节组时对应的 DQM、DQS 要一起换。`Microchip 4.1`（SAM9X75） · 他厂
- PCB 上支持 DDR3 字节内的 DQ 位交换。`Microchip 6.1.1`（PolarFire） · 他厂
- DDR4：不用 CRC 时同一字节组内可以位交换，但每个字节最低位（DQ0、DQ8）不交换，DM、DQS 不交换；地址、控制不交换。`SPRACU1A p.20 §2.17` · 他厂
- LPDDR4：通道之间、通道之内都不许字节交换，字节之间、字节之内都不许位交换。`SPRACU1A p.28 §3.15` · 他厂
- DDR4 只许在 nibble（4 位）内交换，跨 nibble、跨字节组都不许。`AN5097 p.5` `AN5097 p.7` · 他厂
- EVB1 没有做 DQ 对调，直接用 SoC 的 DDR4 球名；两颗颗粒的低字节、高字节分别接 SoC 上按 DDR3 命名的 DQ0–7、DQ8–15（颗粒 A）和 DQ24–31、DQ16–23（颗粒 B）那些球。`笔记-颗粒实测 二` · 官方板
- EVB1（DDR4，不是 DDR3）每组的线序颠倒数，2026-12-04 的量法（SoC 一端取 21 × 21 mm 的框、颗粒一端取 10 × 16 mm 的框，比球区宽）：0、2、10、5；剩下的交叉靠总线中途打孔换层。`笔记-颗粒实测 4.1` `笔记-颗粒实测 4.2` · 官方板。这组数和扇出工具报的颠倒数不是一个口径（工具在球区边上取点），不能直接比；同一口径的数见下面“官方 DDR3 模板的线序”。`笔记-官方线序 §2`

### 官方 DDR3 模板的线序（2026-12-20 实测）

口径：扇出工具的颠倒数（`product.py` 的 `_orders`）。一个字节组 11 根线（DQ × 8、DM、DQS 两根），两头都在球区边上取点，数两头次序相反的对数；同层不交叉的一束线是 0。“不换位”指同样的球位、SoC 的 DQn 接颗粒同字节的 DQn。量的是官方包里的两块 DDR3 模板（都是 ×16 颗粒正反对贴），正面颗粒的数；背面颗粒成品的数相同。`笔记-官方线序 §2`

| 模板 | 字节 | 不换位 | 换了几根 DQ（正面 / 背面颗粒） | 成品 | 只换 DQ 能到的最低数 |
|---|---|---|---|---|---|
| DDR3P416DD6（4 × ×16） | 0 | 26 | 7 / 8 | 4 | 4 |
| | 1 | 28 | 6 / 7 | 3 | 2 |
| | 2 | 27 | 8 / 5 | 9 | 8 |
| | 3 | 27 | 6 / 7 | 3 | 2 |
| DDR3P416_ECCP216（4 × ×16 加 ECC） | 0 | 31 | 6 | 3 | 3 |
| | 1 | 28 | 5 | 12 | 8 |
| | 2 | 24 | 8 | 8 | 6 |
| | 3 | 31 | 6 | 3 | 0 |
| | ECC | 26 | 7 | 13 | 5 |

- 两块模板都只在字节内换 DQ，DM、DQS 没有换过，也没有字节换到别的颗粒上。`笔记-官方线序` · 官方板
- 成品上剩下的每一对颠倒都是两根线走不同的层错开的（L1 对 L4、L1 对 L6、L4 对 L6），没有同层的。DDR3P416DD6 的字节 0、3 是 DQ 走 L1、DM 单独下 L4。`笔记-官方线序` · 官方板
- 模板没有把 SoC 的 DQ0 / DQ8 留在颗粒的 DQ0 / DQ8（写均衡的 prime DQ）上。`笔记-官方线序` · 官方板；由此说瑞芯微的 PHY 不依赖这两位 · 推断
- EVB1 原理图第 11 页的注：“Except DDR3, other DQ sequences can not be swap”。`笔记-官方线序`（EVB1 原理图 p.11） · 原文
- DDR4、LPDDR3、LPDDR4 的换位规则本项目没有调研（没有打算做这几种板）：上面“数据线换位”里他厂的 DDR4、LPDDR4 条目和这一句只是顺带收的，要做时重新查，不拿这里的话当依据。

### 不一致

- DDR3 字节组整组互换：允许 `HDG p.14` · “DDR3支持重新调整顺序，但是只限Byte内” `CHK 6`
- DDR4 位交换的范围（都是他厂对 DDR4）：整个字节内（最低位、DM、DQS 除外）`SPRACU1A p.20 §2.17` · 只限 nibble 内 `AN5097 p.5`

## 未核对

### 资料里没有（已搜过）

- 两颗 16 位单片选的 DDR3：HDG、HS、CHK 没有单独条目。
- 瑞芯微的 DDR3 参考板（成品板）：没找到。DDR3 模板有：官方包 `RK3568_OfficialRelease.zip` 里有两块（DDR3P416DD6、DDR3P416_ECCP216，都是 4 颗 ×16 正反对贴），之前写“官方包只有 LPDDR4X 模板”是只解压了一部分；两颗 ×16 单面的 DDR3 模板没有。`笔记-官方线序 §1`（2026-12-20 更正）
- T 型主干 L1 的长度上限、分叉点位置、分叉用过孔还是线上分叉、主干和支线走哪层：瑞芯微文件没写。通用资料里两颗 DDR3、无 VTT 的 T 型分叉点和支线、残桩长度上限也没找到（TI 的 80 mil 是 fly-by 的数）；搜过 “DDR3 T topology two DRAM branch point length no VTT termination application note”、“DDR3 double-T topology branch length stub limit two DRAM”；Intel AN 520 的 PDF 是 404。`通用§5.3`
- RK3568 对 DDR3 的写均衡：HDG、数据手册、HS 里搜 “leveling” 没有结果。
- 字节组之间的等长、DDR3 的最大总长、CLK 与 DQS 哪根该长：瑞芯微没写。
- 封装内长度怎么计入（按 mil 还是换算成延时、用什么介电常数）：瑞芯微没写。
- HDG、HS 的“倍线宽”没写是中心距还是边到边。
- 蛇形段的包地：瑞芯微文字没写。
- 盘中孔、盲埋孔、HDI 和信号过孔的规格：见 [BGA 扇出](bga-fanout.md) 的未核对一节。
- DDR3 换层处回流地过孔的距离：通用资料没找到 DDR3 的数（找到的 50 mil 是 AMD 的，20–30 mil 是板厂的起点值）；搜过 “ground via next to signal layer change via distance mil high speed memory guideline”。`通用§7.3`
- DDR3（1066 MT/s 级）标准通孔板的过孔残桩上限：没找到；搜过 “DDR3 via stub length limit 1066 MHz back drill guideline PCB layout”，结果是高速串行的 15 mil 等，不是 DDR3。`通用§8.2`
- 一个字节内最多换几位：没找到。DDR3 整字节互换的一手说明，除 Microchip 外没找到。`通用§6.5`
- 没取到：Intel AN 520、AN 958、EMIF 各页（404、403 或重定向），NXP P5020 的 DDR3 布线指南（403），Micron TN-40-40（404），AMD UG583（门户页、TLS 失败）。`通用 资料表`

### 还没核对

- 信号过孔到最近 GND 过孔那组统计的范围：笔记总述里说 EVB1 因外设多只统计了 DDR 相关网络，没写是否也适用于这组过孔统计，待对脚本。`笔记-官方叠层 §6`
- EVB1 有没有对内补偿凸起：`笔记-包地 §4` 说 EVB1 的 DQ、DM、DQS、CLK 上没有蛇形（梯形候选判为整束 45° 阶梯拐弯）；`#37` 说 EVB1 有凸起（一处高 0.210，DQSU_A 的加在长的那根上）。2026-12-04 补：`笔记-颗粒实测 5.6` 也量到 DQSU_P（U3300）上有小凸起，CK 的 U3301 分支有整对蛇形，和 `#37` 一致；三份都是子任务量的，仍待对板文件。
- `#37` 的官方板数字是子任务量的，临时数据没有提交，主会话没有抽查。
- Micron 写均衡那句的页码：`笔记-fly-by §2` 写 p.9，`笔记-坑单 H-07` 写 p.13。待对原文。
- Micron 外层快约 10% 的页码：`笔记-坑单 H-06` 写 p.11，`笔记-fly-by §2` 写 p.10。待对原文。
- Micron 的 1% 在 800 MHz 下换成长度：`笔记-坑单 H-06` 写 ±0.5 mm，`笔记-fly-by §2` 写约 ±1 mm。待对原文。
- EVB1 分叉处的过孔排法、间距、旁边的回流地过孔：没量。2026-12-04 补：分叉点的位置（两颗颗粒之间）、分支的层和长度已量（见拓扑一节，`笔记-颗粒实测 二`），过孔排法和回流地过孔仍没量。
- RK3568 的 PHY 是否做写均衡，rkbin 里有没有拓扑或均衡的配置项；写均衡和 MPR 训练时 PHY 看哪一位；RK3568 的 DDR3 是否支持 `ddr3_bytes_map`、取值怎么编：没拿到 TRM 和 rkbin 的原文。
- HDG 图 2-19、3-42 的 “signal terminal” 指分支点还是 SoC 端。
- SPRABI1 的 ±1 mil 是对内还是对间。
- CLK 的 RC 值是 100 dpi 页面图读数；EVB1 原理图的 0 Ω 只从 PDF 文本读出，位置没有对页面图。
- 官方板按网络名用正则归类，可能漏掉个别网络。
- 过孔残桩：HS p.10 要求残桩超过 12 mil 时仿真评估；本页的资料都没有给出 DDR3 过孔残桩的仿真结果。
- JEDEC JESD79-3 原文没拿到；TN41-13 是转存，没有对照 micron.com。
- “UG583 第 11 条” 那句 50 mil：本页按 UG583 记，措辞 “perimeter range”；笔记-通用经网页摘要在 UG863 里读到同一条规则，措辞 “radius”。UG583 原文没取到，出处和措辞待对原文。`通用§7.2`
- UG863、Olney 是网页摘要，引文没逐字核对。`通用 没找到 / 没核对`
- 笔记-颗粒实测的数是子任务量的，主会话没有抽查。编页时对着笔记的导出数据（没有提交）核了：地址分支 10.21–12.37 mm、两支最大差 0.31 mm（A5）；U3300 两组长度 12.56–22.96、12.38–23.74 mm；颠倒数 0、2、5、10 和四个字节组的对应。都和笔记相符。导出数据里 RESETN 的两支在 L1、各约 13.8–13.9 mm，笔记“分支都在 L4、10.2–12.4 mm”没把它算进去。
- 数据线的中途过孔：`笔记-官方叠层 §2.2` 说两块板数据线的过孔是从 SoC 球下到 BOTTOM、再到颗粒球上来，不是中途换层；`笔记-颗粒实测 5.1` 说 EVB1 打孔下 L6 那组有 4–5 根的第二个过孔在两颗芯片之间，留在 L1 那组的 DM、DQ1 走 L1→L6→L1。待对板文件。
- EVB1 CK 分支末端的整对蛇形是为了两支等长：笔记按两支差 ≤ 0.31 mm 推的。`笔记-颗粒实测 五`
- EVB1 加封装长度的同组差用的是 PKG 的 Draft 表。`笔记-颗粒实测 五`
