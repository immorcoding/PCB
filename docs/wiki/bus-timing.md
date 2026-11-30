# 并行总线的时序余量和等长容差

STM32H743 外接的几条并行总线（FMC 上的 SDR SDRAM、QUADSPI、SDMMC、LTDC、以太网 RMII）：两端数据手册的时序参数，由它们算出的走线延迟余量，以及厂商指南、从业者和实际板子对等长的说法（SDRAM 地址、命令线最多）。器件选型和封装在 [32 位 BGA 封装的 SDR SDRAM](sdram-32bit-bga.md) 和 [QSPI NOR Flash（WSON-8 / 8 × 6 mm）](qspi-nor-flash.md)；MCU 引脚、时钟和硅版本怎么分辨在 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)；ST 官方板用哪些器件在 [ST 的 H7 官方板](st-reference-boards.md)；DDR3 的等长在 [DDR3 走线](ddr3-routing.md)。整理于 2026-11-30。

本页的余量只算“数据手册 AC 表加 PCB 走线延迟”：没计入串联电阻、反射、串扰、过冲、同步开关噪声、时钟抖动、MCU 和器件封装内部的延迟差，两端 AC 表的测量电平和负载也不同；所以算出的上限是预算算到零的位置。min、max 一律取最坏组合。

本页的原文指 MCU（ST，含 ST 的 BSP 源码）、存储器、PHY、面板厂家的文档，以及 SD 规范。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| DS12110 | ST STM32H742xI/G、STM32H743xI/G 数据手册，357 页 | Rev 11，2026-01 | PDF 页码（= 印刷页码）、表号 | 文字层加渲染图核对；SDRAM 的 Table 70、72、169 和 p.145 后来又按渲染页重读（文字层 min/max 列串行） |
| RM0433 | ST RM0433 参考手册（STM32H742/743/753/750），3329 页 | Rev 9 | PDF 页码 | 只读了引到的几页的文字层 |
| AN4938 | ST AN4938《Getting started with STM32H74xI/G and STM32H75xI/G MCU hardware development》 | Rev 7 | 小节号、页码 | 文字层 |
| AN4661 | ST AN4661（STM32F76x/F77x 硬件开发入门） | Rev 5 | 小节号、页码 | 文字层 |
| AN4861 | ST AN4861《LCD-TFT display controller (LTDC) on STM32 MCUs》 | Rev 7 | 页码 | 文字层 |
| ISSI-B1 | ISSI IS42S32800J / IS45S32800J 数据手册 | Rev. B1，2021-12-01 | 页码 | 第三方镜像（cdn.components.ru），页眉是 ISSI |
| ISSI-C | 同上 | Rev. C，2025-02-25 | 页码 | 本机副本（`stm32h743_sdram/datasheet/42-45S32800J.pdf`），p.16 按渲染页读（文字层行列错位） |
| W25Q-D | Winbond W25Q128JV-DTR 规格书 | Rev D，2025-02-04 | 小节、PDF 页码（页脚 = PDF − 1） | winbond.com 下载 |
| SD 3.01 | SD Specifications Part 1 Physical Layer Specification | Version 3.01，2010-02-18 | 表号、PDF 页码（页脚 = PDF − 16） | 第三方副本（embdev.net 论坛附件），带 Confidential 和下载者水印；同版 Simplified 把总线时序留空，没用 |
| LAN8742A | SMSC / Microchip LAN8742A / LAN8742Ai 数据手册 | Rev 1.1，2013-05-21 | 小节、页码 | 第三方镜像（desy.de）；microchip.com 403 |
| RK043 | Rocktech RK043FN48H-CT672B 规格书 | v1.0，2015-03-09 | 小节、PDF 页码 | 第三方镜像（wiki.kewl.org）；时序图的采样沿没读清 |
| NHD | Newhaven NHD-7.0-800480AF-ASXP-T 规格书 | 版本未记 | PDF 页码（页脚 = PDF − 1） | newhavendisplay.com |
| MB1246 | ST MB1246（STM32H743I-EVAL / H753I-EVAL）原理图，18 页 | Rev E-03，2022-05-23 | 页码 | 文字层加低分辨率渲染图 |
| MB1381 | ST MB1381（STM32H750B-DK）原理图，22 页 | Rev B-04，2024-09-27 | 页码 | 渲染图读红字和红圈 |
| BSP-H743I | ST `stm32h743i-eval-bsp` 仓库：`stm32h743i_eval_sdram.c`、`stm32h743i_eval_qspi.c`、`stm32h743i_eval_lcd.c` | 读取于 2026-11-16 | 文件名、行号 | GitHub raw 文件原文 |
| NXP-HDUG | NXP MIMXRT105060HDUG（i.MX RT1050/1060 硬件开发指南） | Rev 4，2019-10 | 小节、页码 | 渲染页 |
| AN2717 | Microchip AN2717（SAMA5D2 动态存储器实现指南），在线版 | 读取于 2026-11-23 | 小节号 | 抓取后的页面摘要 |
| AN-302 | Renesas（IDT）AN-302《Connecting RC32355 SDRAM system》 | 2001 | — | PDF 文字层，只读了时钟一段 |
| Altium 文章 | Zachariah Peterson，“Using SDRAM vs. DDR RAM in your PCB design”，resources.altium.com | 2021-06-22 | — | 网页原文 |
| FEDEVEL-2015 | fedevel.com 论坛 “SDR SDRAM layout recommendations”，Robert Feranec 的回答 | 2015-09-10 | — | 网页原文 |
| FEDEVEL-2025 | courses.fedevel.com 论坛 “Need guidance and tips on routing SDRAM BGA”，everdrone 的帖子 | 2025-07-29 | — | 网页原文 |
| ST 社区-2021 | community.st.com “Best PCB design of FMC for STM32F746 and IS42S32400 SDRAM”，Vangelis Fortounas 的最佳答案（不是 ST 员工） | 2021-04-24 | — | 网页原文 |
| ST 社区-2025 | community.st.com “FMC to connect external SDRAM: do I need length or impedance…”，ST 技术版主 STOne-32 的回答 | 2025-03-08 | — | 网页原文 |
| EEVblog | eevblog.com 论坛 “SDRAM Layout for newbies” | — | 发帖人 | 网页原文 |
| Cadence 论坛 | community.cadence.com “How to route high speed SDRAM” 的一条回答 | — | — | 页面 403，只有搜索摘要 |
| TI E2E | e2e.ti.com “RM48 SDRAM layout considerations” 的 TI 工程师回答 | — | — | 页面 403，只有搜索摘要 |
| Scribd | Scribd 上无署名文档 “Sdram-Routing” | — | — | 搜索摘要；无署名、无出处 |
| ULX3S | `emard/ulx3s` 的 `ulx3s.kicad_pcb`（16 位 SDR SDRAM，TSOP-II 54，四层） | v3.1.7，commit `6a92cec` | 网络名 | 笔记作者用脚本 `netlen2.py` 只累加 `segment` 和 `arc` 的长度，不含过孔、焊盘短桩、封装内；脚本放在工作目录外，没有提交 |
| Antmicro | `antmicro/stm32h7-hdmi-board` 的 `.kicad_pcb`（STM32H7，32 位 SDRAM 经 SO-DIMM 插座） | rev 1.0.0，2026-04-01，KiCad 9.0，commit `bc07c51` | 网络名 | 同上；长度是 MCU 到插座，串阻两侧相加 |
| 面板摘要 | DWIN LN80480T070IA9098、AMPIRE AM-800480HTMQW-T00H、LM700 三种 800 × 480 面板规格的搜索结果摘要 | 2026-11-16 前 | — | 只见搜索摘要，没打开原文；笔记-时序 §5.1 转录 |
| 笔记-时序 | `research/bus-timing-budget@11da477:docs/research/bus-timing-budget.md` | 2026-11-16 | 小节号 | 逐字 |
| 笔记-SDRAM等长 | `research/sdram-addr-cmd-matching@c3cabc9:docs/research/sdram-addr-cmd-matching.md` | 2026-11-23 | 小节号 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号（U01 等） | 逐字 |

## 硅版本和测量条件

- DS12110 把电气特性分成 rev Y（第 6 章，p.101 起）和 rev V（第 7 章，p.205 起）两套，数字不同；本页的表把两套并列。`DS12110 p.101` `DS12110 p.205` · 原文
- 两套在本页有差别的数：SDRAM 写数据输出有效（Y 3 ns，V 1 ns）、SDMMC 输入建立（3、2.5 ns）和输出保持（2、3 ns）、RMII 的收发时间、QSPI 输出保持（0.5、0 ns）、LTDC 同步信号输出保持（0.5、0 ns）。`笔记-时序 §1.3` · 原文
- FMC、QUADSPI、SDMMC、LTDC 的时序在 OSPEEDRy[1:0] = 11（RMII 为 10）、I/O 补偿单元打开的条件下测得。`DS12110 p.145` `DS12110 p.164` `DS12110 p.196` `DS12110 p.248` `DS12110 p.295` `DS12110 p.308` `DS12110 p.312` · 原文

## 模型和换算

- SDRAM 控制器所有输出在 SDCLK 下降沿变化。`RM0433 p.863` · 原文
- QUADSPI 在 SDR 模式下只在 CLK 下降沿驱动 IO；接收时假定 Flash 也在下降沿发数据，SSHIFT = 0 时用下一个（上升）沿采样，SSHIFT = 1 时移到再下一个沿，即晚半个周期，用来补外部信号延迟。`RM0433 p.887` `RM0433 p.892` `RM0433 p.900` · 原文
- 读方向（器件发、MCU 收）的建立条件是 t_clk + t_dat ≤ T − 器件输出延迟 max − MCU tsu：限制的是时钟线和数据线延迟之和（下称往返和），不是两者之差。依据：器件在收到的时钟沿后才出数据，MCU 用自己的时钟沿采样 `笔记-时序 §1.2`。· 推断
- 读方向的保持在本页这些总线上总是满足：器件输出保持 min（SDRAM tOH 2.5 ns、QSPI tCLQX 1.5 ns、SD 卡 tOH 2.5 ns）都大于 MCU 的 th（0–1 ns）。依据：`ISSI-B1 p.16` `W25Q-D §9.6` `SD 3.01 表 6-6` 和各节 MCU 表。· 推断
- 写方向（MCU 在下降沿发、器件在下一个上升沿收，半周期路径），令 s = t_dat − t_clk：−(T/2 + th(out) − 器件 th) ≤ s ≤ T/2 − td(out) − 器件 tsu。依据：发出沿 `RM0433 p.863` `RM0433 p.887`；DS12110 的 SDRAM、QUADSPI 时序图也这样画。· 推断
- 本页的 mm 按 6.9 ps/mm（带状线）折算，括号里的微带按 5.8 ps/mm，微带的 mm 数多约 19%。两个值是笔记沿用的取法；用 t_pd = √εr / c 交叉检查：εr 4.1、4.4、4.6 时 6.75、7.00、7.15 ps/mm，L1 微带（εr 4.1，介质 0.0994 mm，线宽 0.156 mm，Hammerstad 有效介电常数 3.08，不含阻焊）5.85 ps/mm；εr 是嘉立创反推值，不是板料原值。`笔记-时序 §1.1` · 推断
- 50 Ω 带状线的单位电容 C′ = t_pd / Z0 ≈ 0.138 pF/mm（算：6.9 / 50）。`笔记-时序 §1.1` · 推断

## ST 官方板的等长标注和驱动设置

- MB1246 第 2 页（方块图）：FMC 一组红线（A[0..23]、D[0..31]、SDCLK、SDNE1、SDNRAS、SDNCAS、SDNWE）外画椭圆，标 “Same length”，旁注 “90MHz clock”；NBL0–3 和 SDCKE1 是蓝线，不在椭圆里；没有数值容差。`MB1246 p.2` · 官方板
- 同一页 QSPI 一组标 “Same length”（“133MHz clock”），SD 卡一组 “Same length”（“208MHz clock”），ULPI 一组 “Same length”（“60MHz clock”）；以太网一组没有标。`MB1246 p.2` · 官方板
- MB1246 全 18 页只有第 16 页（ST-LINK 的 USB）写成数值：“Matched Net Lengths [Tolerance = 0.2mm]” 和 “Impedance Constraint [Min = 85 Max = 95]”。`MB1246 p.16` · 官方板
- MB1246、MB1381 的 SDRAM 总线上的串联电阻、端接和同总线的其他器件，见 [ST 的 H7 官方板](st-reference-boards.md) 的 SDRAM 电路一节。
- MB1381 第 9 页（SDRAM）右上角红字 “Matched Net Lengths [Tolerance = 100mil]”，红圈 “i” 里写 SDRAM；红圈标在 SDRAM_A[0..11]、SDRAM_D[0..15] 两条总线和 SDNE1、SDCKE1、SDNCAS、SDNRAS、SDNWE、SDCLK 六根线上；BA0、BA1、NBL0、NBL1 旁没有；没写比较对象，没写推导。`MB1381 p.9` · 官方板
- 同样的 100 mil 注记还在第 5 页（以太网，MII + LAN8740Ai）、第 6 页（PoE，4 处）、第 10 页（eMMC）、第 11 页（QSPI，CS1、CS2、CLK、IO0–IO7 共 11 根）、第 12 页（LCD：R/G/B[0..7]、HSYNC、VSYNC、CLK，DE 和 DISP 没标）、第 17 页（ST-LINK）。`MB1381 p.5` `MB1381 p.6` `MB1381 p.10` `MB1381 p.11` `MB1381 p.12` `MB1381 p.17` · 官方板
- MB1381 第 11 页 QSPI 的 R65、R69、R30、R31 等是 33 Ω 串阻；第 12 页 LCD 的 RGB 线上没画串阻（MCU 一侧的第 3 页没看）。`MB1381 p.11` `MB1381 p.12` · 官方板
- MB1381 对 SDRAM、QSPI、LCD 用同一个 100 mil，没有按总线频率区分，是通用的经验值，不是每条总线各自推出来的。依据：`MB1381 p.9` `MB1381 p.11` `MB1381 p.12`。· 推断
- H743I-EVAL 的 SDRAM 驱动：CASLatency = 3，SDClockPeriod = FMC_SDRAM_CLOCK_PERIOD_2（SDCLK = fmc_ker_ck ÷ 2），ReadBurst = ENABLE，ReadPipeDelay = RPIPE_DELAY_0。`BSP-H743I stm32h743i_eval_sdram.c 第 210–214 行` · 原文
- H743I-EVAL 的 QSPI 驱动：STR 模式 ClockPrescaler = 1，注释 “max 108 MHz”（板上是 Micron Flash）；SampleShifting = HALFCYCLE。`BSP-H743I stm32h743i_eval_qspi.c 第 115–116、151 行` · 原文
- H743I-EVAL 的 LCD 驱动把 PCPolarity 设为 LTDC_PCPOLARITY_IPC（反相像素时钟）。`BSP-H743I stm32h743i_eval_lcd.c 第 504–507 行` · 原文

## SDR SDRAM

### MCU 一侧的参数

都是原文。rev Y 读 / 写在 `DS12110 p.161 表 70`、`DS12110 p.163 表 72`，rev V 在 `DS12110 p.267 表 167`、`DS12110 p.268 表 169`：

| 参数 | rev Y | rev V |
|---|---|---|
| SDCLK 最高 | 见 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md) 的 FMC、SDRAM 和 QUADSPI 的时钟一节 | 同 |
| SDCLK 周期 tw(SDCLK) | 2·Tfmc_ker_ck − 1 … 2·Tfmc_ker_ck + 0.5 ns | 同 |
| 读：数据建立 tsu / 保持 th | min 3 / min 0 ns | 同 |
| 读：地址有效 td | max 1.5 ns | 同 |
| 读：片选 td / th；SDNRAS td / th；SDNCAS td / th | 1.5 / 0.5；1 / 0.5；0.5 / 0 ns | 同 |
| 写：数据输出有效 td(SDCLKL_Data) | max 3 ns | max 1 ns |
| 写：数据输出保持 th | min 0 ns | 同 |
| 写：地址有效 td | max 1.5 ns | 同 |
| 写：SDNWE、片选 td / th | 1.5 / 0.5 ns | 同 |
| 写：SDNRAS、SDNCAS td / th | 1 / 0.5 ns（第二个 SDNCAS 行误印成 td，按 hold 读） | 同 |

- 时序值标 “Guaranteed by characterization results”。`DS12110 p.160` `DS12110 p.266` · 原文
- 表里没有地址保持、NBL（DQM）和 CKE 的时序，虽然波形图画了 th(SDCLKL_AddC) 和 td(SDCLKL_NBL)。`DS12110 p.161 表 70` `DS12110 p.163 表 72` `DS12110 p.268 表 169` · 原文
- SDCLK 只能是 fmc_ker_ck 的 2 或 3 分频。`RM0433 p.873` · 原文

### SDRAM 一侧的参数（IS42S32800J -6 档）

都是原文：

| 参数 | 值 | 出处 |
|---|---|---|
| tAC3 / tAC2（CLK 到输出，max） | 5.4 / 6.5 ns | `ISSI-B1 p.16`，p.1 同值 |
| tOH3 / tOH2（输出保持，min） | 2.5 / 2.5 ns | `ISSI-B1 p.16` |
| tDS / tDH（数据输入建立 / 保持） | 1.5 / 1.0 ns | `ISSI-B1 p.16` `ISSI-C p.16` |
| tAS / tAH（地址） | 1.5 / 1.0 ns | `ISSI-B1 p.16` `ISSI-C p.16` |
| tCMS / tCMH（CS、RAS、CAS、WE、DQM） | 1.5 / 1.0 ns | `ISSI-B1 p.16` `ISSI-C p.16` |
| tCKS / tCKH（CKE） | 1.5 / 1.0 ns | `ISSI-B1 p.16` `ISSI-C p.16` |
| tCH / tCL（时钟高、低宽度） | 2.5 / 2.5 ns | `ISSI-B1 p.16` |
| tLZ / tHZ3 / tHZ2 | 0 / 2.5–5.4 / 2.5–6.5 ns | `ISSI-B1 p.16` |

- tDS、tDH、tAS、tAH、tCMS、tCMH、tCKS、tCKH 在 -6、-7、-75E 三档相同。`ISSI-C p.16` · 原文
- -7 档的 tAC3、tOH、tDS 等与 -6 档相同，只有 tCK3 是 7 ns；各档的最高频率和 CL 见 [32 位 BGA 封装的 SDR SDRAM](sdram-32bit-bga.md)。`ISSI-B1 p.16` · 原文
- 输入时间在边沿 tT = 1 ns 下测，边沿更慢要加 (tT/2 − 0.5) ns；参考电平 1.4 V。`ISSI-B1 p.16 注 2、3` · 原文
- AC 测试条件：输出负载 50 Ω 串 50 pF 到 1.4 V；输入 0 到 3.0 V，边沿 1 ns。`ISSI-B1 p.18` · 原文
- 引脚电容：CLK 2.0–4.0 pF，其他输入 1.5–4.0 pF，DQ 4.0–6.0 pF。`ISSI-B1 p.14` · 原文

### 读方向：往返和

都是原文（算：T − tAC − tsu，tsu = 3 ns `DS12110 p.161 表 70`，tAC `ISSI-B1 p.16`）：

| SDCLK | CL | 往返和上限 | 带状线（微带） |
|---|---|---|---|
| 100 MHz | 3 | 1600 ps | 232 mm（276） |
| 100 MHz | 2 | 500 ps | 72 mm（86） |
| 80 MHz（fmc_ker_ck 240 MHz ÷ 3） | 3 | 4100 ps | 594 mm（707） |
| 80 MHz | 2 | 3000 ps | 435 mm（517） |
| 66.7 MHz（200 MHz ÷ 3） | 3 | 6600 ps | 957 mm（1138） |
| 66.7 MHz | 2 | 5500 ps | 797 mm（948） |

- 100 MHz 下按保证值，时钟线加最长数据线的总延迟 CL2 只容得下 500 ps（约 72 mm），CL3 容得下 1600 ps（约 232 mm）；超过约 72 mm 的总长只有 CL3 成立（算：10 − 6.5 − 3；10 − 5.4 − 3）。`DS12110 p.161 表 70` `ISSI-B1 p.16` · 原文
- 时钟线和最长数据线都做到 AN4938 的上限 120 mm 时，往返和 240 mm ≈ 1656 ps（按 6.9 ps/mm），比 100 MHz CL3 的 1600 ps 多 56 ps；tAC 是在 50 pF 下测的。依据：`AN4938 §9.4.2` `ISSI-B1 p.16` `ISSI-B1 p.18` 和模型一节的换算。· 推断

### 写方向：数据线对时钟线

都是原文（算：上限 T/2 − td − 器件建立，下限 −(T/2 + th − 器件保持)；输入 `DS12110 p.163 表 72` `DS12110 p.268 表 169` `ISSI-B1 p.16`）。100 MHz，T/2 = 5 ns：

| 信号 | 上限 s ≤ | 下限 s ≥ |
|---|---|---|
| 数据，rev Y | +500 ps（5 − 3 − 1.5），72 mm（86） | −4000 ps（−(5 + 0 − 1.0)），−580 mm |
| 数据，rev V | +2500 ps（5 − 1 − 1.5），362 mm（431） | −4000 ps |
| 地址、SDNWE、SDNE | +2000 ps（5 − 1.5 − 1.5），290 mm（345） | 地址 −4000 ps：th 表里没有，按 0 算，这一格是推断；SDNWE、SDNE −4500 ps（−(5 + 0.5 − 1.0)） |
| SDNRAS、SDNCAS | +2500 ps（5 − 1 − 1.5），362 mm | −4500 ps |

- 80 MHz（T/2 = 6.25 ns）：数据上限 rev Y +1750 ps（254 mm）、rev V +3750 ps（543 mm），地址 +3250 ps（471 mm），数据下限 −5250 ps。66.7 MHz（T/2 = 7.5 ns）：数据上限 rev Y +3000 ps（435 mm）、rev V +5000 ps（725 mm），地址 +4500 ps，数据下限 −6500 ps。（算：同上） `DS12110 p.163 表 72` `ISSI-B1 p.16` · 原文
- 100 MHz 下数据对时钟的窗口总宽 rev Y 4.5 ns（652 mm），rev V 6.5 ns（942 mm）（算：上限 − 下限）。`DS12110 p.163 表 72` `DS12110 p.268 表 169` `ISSI-B1 p.16` · 原文

### 地址和命令线

- SDCLK 周期取下限 9 ns（fmc_ker_ck = 200 MHz 时 2 × 5 − 1）时，地址窗口的建立一侧少 500 ps，为 +1500 ps（217 mm）（算：4.5 − 1.5 − 1.5）。`DS12110 p.163 表 72` `ISSI-C p.16` · 原文
- 同样条件下保持一侧为 −3500 ps（−(4.5 + 0 − 1.0)），其中地址保持按 0 算（DS12110 表里没有这个值）。依据：`DS12110 p.163 表 72` `ISSI-C p.16` `笔记-SDRAM等长 §1.3`。· 推断
- 再假设 SDRAM 输入边沿 2 ns（按 ISSI 注 2 加 0.5 ns），两项叠加后地址窗口 +1000 ps（145 mm）/ −3000 ps（−435 mm）；2 ns 边沿是假设，没有 IBIS。依据：`ISSI-C p.16 注 2` `DS12110 p.163 表 72` `笔记-SDRAM等长 §1.3`。· 推断
- MCU 端时钟串 33 Ω 时，SDRAM 处时钟约晚 0.2 ns：33 Ω × (CLK 引脚 2–4 pF + 12.9 mm × 0.138 pF/mm)，建立方向上限加这么多、保持方向下限收紧这么多；阻值是假设，粗估。依据：`ISSI-B1 p.14` `笔记-SDRAM等长 §1.3`。· 推断
- CKE 在 DS12110 里没有 td，按地址算是 +2000 ps；保持方向未知。`DS12110 p.163 表 72` `笔记-SDRAM等长 §1.3` · 推断
- 每根地址、命令线各自对 SDCLK 采样：SDRAM 只有每根对 CLK 的 tAS / tAH（tCMS / tCMH、tCKS / tCKH），没有地址线之间的时序要求；组内差只通过“每根都在窗口里”起作用。依据：`ISSI-C p.16`。· 推断
- 地址窗口总宽名义 6.0 ns、最坏降额后 4.0 ns，两根地址线之间最多可差 4.0–6.0 ns（580–870 mm）。依据：上面几条和 `笔记-SDRAM等长 §1.5`。· 推断

### RPIPE 和读采样

- FMC_SDCRx 的 RPIPE[1:0]：“These bits define the delay, in fmc_ker_ck clock cycles, for reading data after CAS latency. 00: No fmc_ker_ck clock cycle delay; 01: One; 10: Two; 11: reserved.” `RM0433 p.873` · 原文
- 读 FIFO 存放 CAS 延迟和 RPIPE 延迟期间提前读出的数据，条数 = CAS Latency + 1 + (RPIPE DIV2)。`RM0433 p.865` · 原文
- RM0433 里 RPIPE 只出现在 SDRAM 一章（p.865、866、873、Figure 121 标题）和修订历史，没有一处把它和 PCB 走线延迟联系起来；DS12110 全文没有 RPIPE。`笔记-时序 §2.4` · 原文
- 若 RPIPE 把采样点后推 Δ（÷2 时一个 fmc_ker_ck = T/2 = 5 ns），建立余量多 Δ，保持要求变成往返和 ≥ Δ − tOH + th = 2.5 ns（约 360 mm），所以 RPIPE 只对往返延迟 ≥ 2.5 ns 的长线有意义；这依赖 “RPIPE 移动采样点” 的假设，RM0433 没写。依据：`RM0433 p.873` `ISSI-B1 p.16`。· 推断

### SDCLK 的负载

- 3.3 V 时单线走线电容 ≤ 20 pF，总负载 ≤ 30 pF；1.8 V 时 15 / 20 pF。`AN4938 §9.4.2 p.41` · 原文
- 按 C′ = 0.138 pF/mm，减去 SDRAM CLK 引脚 4 pF，时钟线最长约 116 mm（算：(20 − 4) / 0.138），粗估。依据：`AN4938 §9.4.2` `ISSI-B1 p.14`。· 推断

### ST 的走线要求

- 参考面 GND 或 PWR（PWR 要加 10 nF 缝合电容）；阻抗 50 Ω ± 10%；走线 < 120 mm，超过要端接。`AN4938 §9.4.2 p.41` · 原文
- 等长：数据组内 ±10 mm；“Match the clock traces to the data/address group traces within ±10 mm”；“Match the clock traces to each signal trace in the address and command groups to within ±10 mm (with maximum of <= 20 mm)”。`AN4938 §9.4.2 p.41` · 原文
- 数据线与地址 / 控制线尽量放不同层，原话带 “if possible”，同层要隔 5 mm（`笔记-未核对 §7`）；SDCLK 放内层，离其他信号 ≥ 3 倍线宽，过孔尽量少，“Avoid using serpentine routing”。`AN4938 §9.4.2 p.41` · 原文
- F7 的 AN4661 有逐字相同的四条（数据 ±10 mm，时钟对数据 / 地址 ±10 mm，时钟对每根地址 / 命令 ±10 mm、最大 ≤ 20 mm）。`AN4661 §8.4.3 p.46` · 原文
- ±10 mm（约 69 ps）是 100 MHz rev Y 写数据线单边上限 +500 ps 的 14%、窗口总宽 4.5 ns 的 3%（算：69 / 500，69 / 4500）；AN4938 没写推导，它是把没算的串扰、抖动、封装差等打包的经验值。依据：`AN4938 §9.4.2` 和上面的写方向表。· 推断

### 别家指南

都是他厂：

| 来源 | 写法 | 相对什么 | 适用 |
|---|---|---|---|
| NXP（i.MX RT1050/1060，SEMC，最高 166 MHz） | “Ideally, route all signals at the same length as the EVK board … (±50 mils)”；数据 + DM 一组、地址 + 控制一组，分走顶层和底层 `NXP-HDUG §7.4 p.18` | 没写比较对象；±50 mil = ±1.27 mm | SDR SDRAM |
| Microchip（SAMA5D2） | “The length difference between any address/control signal and CK/CKn should not exceed 400 mils”；字节通道内 50 mil，通道之间 0.5 in，数据对 CK 500 mil，CK / CKn 之间 20 mil `AN2717 §3` | 地址 / 控制对时钟（400 mil = 10.2 mm） | DDR 系（页里有 DQS、差分 CK），不是 SDR |
| Renesas（IDT，RC32355） | 时钟线的额外长度 “adds skew at approximately 185 ps per inch” `AN-302` | 时钟线（有时钟缓冲器） | 50–75 MHz SDRAM |

- DDR3 的地址命令对时钟要求（TI、Intel、AMD、ST）见 [DDR3 走线](ddr3-routing.md) 的等长一节。

### 从业者的说法

都是他厂。

- SDRAM 等长 “Yes (very generous, ~400-500 mils tolerance in some products)”；因为边沿慢，“the length matching requirements are much easier”；没写对什么。`Altium 文章` · 他厂
- 被问是否按时钟算最短最长走线：“I do not have any SDRAM length matching requirements”；主张串联端接加仿真，“passing that simulation is usually enough to feel confident about the layout”。`FEDEVEL-2015` · 他厂
- F746 + IS42S32400：“I wouldn't worry about the exact length matching, since Data-Address Setup and Hold times for this memory allow not so tight skew”；重点是 “traces as short as possible”；估 66 ps/cm。`ST 社区-2021` · 他厂
- ST 技术版主：“Particular attention to Clock signal impedance matching with receiver ( Memory)”，“all data should be with same length Matching”；没提地址。`ST 社区-2025` · 他厂
- 尽量短、不打过孔（stmdude）；“It's not the frequency of the signal, it's its rise time that matters for signal integrity”（Bassman59）；没有数字。`EEVblog` · 他厂
- “No length-matching is required, since it's a synchronous system, not a source-synchronous DDR. Length matching comes from timing analysis.”（搜索摘要） `Cadence 论坛` · 他厂
- TI 工程师说 RM48 的 SDRAM 不用操心等长，把走线缩短（搜索摘要）。`TI E2E` · 他厂
- “DQ signals ±10 mm, Address bus ±10 mm, control ±10 mm, clock to SDRAM ±5 mm”，6 ps/mm（无署名）。`Scribd` · 他厂
- STM32H7 SDRAM BGA 的帖子转述 ST 应用笔记：“the address command and control lines should stay within a 20mm margin of each other”，对时钟 “a 10mm margin”；发帖人说 “there's no way to keep the margin below 10mm with such a short clock line”。`FEDEVEL-2025` · 他厂
- 有数字的来源（ST、NXP、Microchip、Altium）落在对时钟 ±1.3 到 ±12.7 mm，且都带 “generous / ideally” 一类措辞；没有任何来源给出 SDR SDRAM 地址 / 命令组内部的等长数。依据：本节和上两节的出处。· 推断

### 实际板子

- ULX3S（16 位 SDR，没有蛇形痕迹，工作频率没核）：地址 + 命令 20 根 22.15 mm（nWE）到 32.87 mm（A3），组内差 10.7 mm；SDRAM_CLK 24.32 mm，相对地址 / 命令 −2.2 到 +8.6 mm；D0–D15 16.55–22.90 mm，差 6.4 mm；DQM0 / DQM1 22.33 / 22.44 mm。`ULX3S` · 他厂
- Antmicro STM32H7 HDMI 板（到 SO-DIMM 插座，每根 MCU 侧一颗串阻）：地址 + BA 15 根 97.7–99.9 mm（差 2.2 mm）；命令 / 控制 7 根 98.2–99.9 mm（差 1.7 mm）；SDCLK 87.2 mm，比地址 / 命令短 10.5–12.7 mm；D0–D31 106.9–125.6 mm（差 18.7 mm）；NBL0–3 116.0–119.7 mm。`Antmicro` · 他厂
- Antmicro 板调的是地址 / 命令组内等长（±1.1 mm 内），没有把时钟对齐到它们；ULX3S 是走得短自然差得少，看不出按某个数调过。依据：`ULX3S` `Antmicro` 的长度。· 推断

### 不一致

- 地址 / 命令线的 20 mm：对时钟 ±10 mm、“with maximum of <= 20 mm” `AN4938 §9.4.2` · 转述成地址命令控制线彼此之间 20 mm、对时钟 10 mm `FEDEVEL-2025`

## QSPI

### 参数

MCU 一侧，SDR 模式，2.7–3.6 V，CL = 20 pF（都是原文）：

| 参数 | rev V `DS12110 p.270 表 171` | rev Y `DS12110 p.164 表 74` |
|---|---|---|
| 时钟频率 | 133 MHz | 133 MHz |
| 数据输入建立 ts(IN) / 保持 th(IN) | min 2 / min 1 ns | 同 |
| 数据输出有效 tv(OUT) | typ 1，max 2 ns | typ 1.5，max 2 ns |
| 数据输出保持 th(OUT) | min 0 ns | min 0.5 ns |

- DDR 模式最高 100 MHz，ts 2.5、th 1 ns，tv(OUT) max 6 ns（DHHC = 0）。`DS12110 p.271 表 172` · 原文
- W25Q128JV：tCLQV（CLK 低到输出有效）max 6 ns，tCLQX（输出保持）min 1.5 ns，tDVCH（数据输入建立）min 1 ns，tCHDX（数据输入保持）min 2 ns；时钟上限见 [QSPI NOR Flash（WSON-8 / 8 × 6 mm）](qspi-nor-flash.md)。`W25Q-D §9.6 p.91` · 原文
- W25Q128JV 的 AC 测量负载 30 pF。`W25Q-D §9.5 p.90` · 原文

### 余量

- SSHIFT = 0：读往返和 ≤ T/2 − tCLQV − ts(IN) = T/2 − 8 ns，往返和取 0 也要 T ≥ 16 ns，即只在 ≤ 62.5 MHz 成立（算）。`RM0433 p.887` `W25Q-D §9.6` `DS12110 p.270 表 171` · 原文
- SSHIFT = 1 的读往返和上限和写方向窗口（都是原文，算：读 T − 6 − 2；写上限 T/2 − 2 − 1，下限 −(T/2 + th(OUT) − 2)）：

| 时钟 | 读往返和上限 | 写上限 s ≤ | 写下限 s ≥（V / Y） |
|---|---|---|---|
| 133 MHz（T = 7.519 ns） | −481 ps，不成立 | +759 ps，110 mm（131） | −1759 / −2259 ps，−255 / −327 mm |
| 104 MHz（9.615 ns） | 1615 ps，234 mm（279） | +1808 ps，262 mm | −2808 / −3308 ps |
| 100 MHz（10 ns） | 2000 ps，290 mm（345） | +2000 ps，290 mm | −3000 / −3500 ps，−435 / −507 mm |
| 80 MHz（12.5 ns） | 4500 ps，652 mm（776） | +3250 ps，471 mm | −4250 / −4750 ps |
| 66.7 MHz（15 ns） | 7000 ps，1014 mm（1207） | — | — |

- 133 MHz 按数据手册保证值算不通：Flash 的 tCLQV max 6 ns 加 MCU 的 ts(IN) min 2 ns 已经超过一个周期 7.52 ns，走线长度为 0 也差 481 ps（算：7.519 − 6 − 2）。`W25Q-D §9.6 p.91` `DS12110 p.270 表 171` · 原文
- 保证值只说明 133 MHz “不能保证”，不是 “一定不通”：tCLQV 是 30 pF 下的最大值，轻负载下实际值通常更小，没有一手数据。依据：`W25Q-D §9.5`。· 推断
- 读保持：往返和 + tCLQX − th(IN) = 往返和 + 0.5 ns，总满足（算：1.5 − 1）。`W25Q-D §9.6` `DS12110 p.270 表 171` · 原文
- 时钟线和数据线都做到 120 mm 时往返和约 1656 ps（按 6.9 ps/mm）：100 MHz 下成立（上限 2000 ps），133 MHz 下不成立。依据：`AN4938 §9.4.2` 和上表。· 推断

### ST 的走线要求

- QUADSPI：数据组内 ±10 mm，走线 < 120 mm，时钟不要蛇形，数据不要分在多层，时钟离其他信号 3 倍线宽；没写时钟对数据的差。`AN4938 §9.4.3 p.42` · 原文

## SDMMC

### 参数

MCU 一侧，HS 模式（f_PP ≥ 50 MHz），CL = 30 pF（都是原文）：

| 参数 | rev V `DS12110 p.308–309 表 199` | rev Y `DS12110 p.196 表 100` |
|---|---|---|
| f_PP 最大 | 133 MHz | 125 MHz |
| 输入建立 tISU / 保持 tIH | min 2.5 / min 0.5 ns | min 3 / min 0.5 ns |
| 输出有效 tOV | typ 3.5，max 5 ns | typ 3.5，max 5 ns |
| 输出保持 tOH | min 3 ns | min 2 ns |
| 输入有效窗口 tIDW | min 3 ns | min 3 ns |

- SD 默认模式（25 MHz，rev V）：tISUD 2.5、tIHD 0.5、tOVD max 2、tOHD min 0 ns。`DS12110 p.309` · 原文
- HS 模式下 MCU 输出在 CK 上升沿后 tOV 变化，保持到下一个上升沿后 tOH；输入以 CK 上升沿取 tISU、tIH。`DS12110 p.310 图 107` · 原文
- 卡侧（高速模式）：f_PP 0–50 MHz；tWL、tWH ≥ 7 ns；CMD、DAT 输入 tISU ≥ 6 ns、tIH ≥ 2 ns（C_CARD ≤ 10 pF）；输出 tODLY ≤ 14 ns（CL ≤ 40 pF）、tOH ≥ 2.5 ns（CL ≤ 15 pF）；每线总电容 ≤ 40 pF（1 张卡）。`SD 3.01 表 6-6 p.170–171` · 原文
- 表下脚注：为满足严格的时序，主机只应驱动一张卡。`SD 3.01 表 6-6 注 1` · 原文

### 余量（HS 50 MHz，T = 20 ns）

- 读往返和上限 3500 ps（rev V，507 mm）、3000 ps（rev Y，435 mm）（算：20 − 14 − tISU）；读保持总满足（算：往返和 + 2.5 − 0.5）。`SD 3.01 表 6-6` `DS12110 p.308 表 199` `DS12110 p.196 表 100` · 原文
- 写上限：数据线可以比时钟线长 +9000 ps（1304 mm）（算：20 − 5 − 6）。`DS12110 p.308 表 199` `SD 3.01 表 6-6` · 原文
- 写下限：rev V −1000 ps（−145 mm），rev Y 0 ps（算：卡 tIH − MCU tOH = 2 − 3；2 − 2）。即 rev Y 上数据线延迟不能比时钟线短，CK 不能比 D0–D3、CMD 长；rev V 允许 CK 比它们长 145 mm。这是单边的方向要求，不是对称容差。`DS12110 p.308 表 199` `DS12110 p.196 表 100` `SD 3.01 表 6-6` · 原文
- 实际余量比 0 大，因为 min 取的是最坏角；没有典型值可用。依据：`DS12110 p.196 表 100`。· 推断

### ST 的走线要求

- 参考面 GND 或 PWR；50 Ω ± 10%；保持数据与时钟的长度相等；数据与时钟的最大偏差应小于 250 ps @ 10 mm；走线 < 120 mm，超过要端接；走线电容 ≤ 20 pF（3.3 V）、≤ 15 pF（1.8 V）；走线电感 < 16 nH；CMD 和数据线加推荐的上拉；数据线之间、数据与 CK、CK 与 CMD 的不一致 < 10 mm；数据线之间过孔数量相同。`AN4938 §9.4.1 p.40` · 原文

### 不一致

- 同一节里：数据与时钟的最大偏差 “< 250 ps @ 10 mm” `AN4938 §9.4.1` · 数据与 CK 的不一致 < 10 mm，10 mm 只约 69 ps（按 6.9 ps/mm） `AN4938 §9.4.1`

## LTDC

### 参数

- MCU 一侧（CL = 30 pF，24 位像素）：LTDC 时钟最高 150 MHz（2.7–3.6 V，20 pF）、133 MHz（2.7–3.6 V）、90 MHz（1.62–3.6 V）；数据输出有效 tv(DATA) max 0.5 ns（2.7–3.6 V；rev V 在 1.62–3.6 V 时 5 ns）；数据输出保持 th(DATA) min 0；HSYNC / VSYNC / DE 输出有效 max 0.5 ns，输出保持 rev V 0、rev Y 0.5 ns；时钟占空比 45–55%。`DS12110 p.295 表 190` `DS12110 p.185 表 92` · 原文
- 像素时钟低于 40 MHz（SVGA）时简单的 3.3 V 信号就够；减小负载和线长可到 83 MHz；LTDC 的 GPIO 建议设最高速度 OSPEEDRy = 11。`AN4861 p.47` · 原文
- 数据由显示器在 LCD_CLK 的上升沿或下降沿读取。`AN4861 §4.1 表 5` · 原文
- AN4861 没有走线长度要求，让去看 AN4661、AN4488（F7、F4 的）。`AN4861 p.47` · 原文
- LTDC_GCR 的 PCPOL 描述只有 “active low / high”。`RM0433 p.1217 附近` · 原文

面板一侧（都是原文）：

| 面板 | 像素时钟（min / typ / max） | 数据建立 / 保持 | 出处 |
|---|---|---|---|
| Rocktech RK043FN48H-CT672B（480 × 272，驱动 OTA5180A） | 5 / 9 / 12 MHz | Tdsu ≥ 12 ns，Tdhd ≥ 12 ns（DE、HSYNC、VSYNC 也是 12 ns） | `RK043 §7.1 p.12` `RK043 §7.3.1 p.13` |
| Newhaven NHD-7.0-800480AF-ASXP-T（800 × 480，ST7277） | 23 / 25 / 27 MHz | Tdsu ≥ 10 ns，Tdhd ≥ 10 ns；引脚表写 DCLK “Falling Edge” | `NHD p.9` `NHD p.5` |

- RK043FN48H 的规格书说详细时序见 OTA5180A 规格书。`RK043 §7.3.1` · 原文

### 余量

MCU 在一个沿变化、面板在对侧沿采样（半周期）时，s = t_dat − t_clk 的窗口：上限 T/2 − tv(DATA) − Tdsu，下限 −(T/2 + th(DATA) − Tdhd)。前四行原文（算，输入 `DS12110 p.295 表 190` 和面板表）；最后一行用的 8 ns 是 `面板摘要` 里的他厂值，这一行推断：

| 面板和像素时钟 | 上限 | 下限 |
|---|---|---|
| 480 × 272，12 MHz，12 ns | +29.2 ns（4227 mm） | −29.7 ns（−4300 mm） |
| 480 × 272，9 MHz，12 ns | +43.1 ns | −43.6 ns |
| 800 × 480，40 MHz，10 ns | +2.0 ns（290 mm，微带 345） | −2.5 ns（−362 mm，微带 −431） |
| 800 × 480，33.3 MHz，10 ns | +4.5 ns（654 mm） | −5.0 ns（−727 mm） |
| 800 × 480，40 MHz，8 ns | +4.0 ns（580 mm） | −4.5 ns（−652 mm） |

- 若 MCU 和面板在同一个沿动作（不是半周期路径），保持方向 th(DATA) = 0 对面板 Tdhd 10–12 ns，要数据线多出 10–12 ns 的延迟（约 1.5–1.7 m 线），做不到；所以像素时钟极性要让 MCU 的变化沿和面板的采样沿相反。依据：`DS12110 p.295 表 190` `RK043 §7.3.1` `NHD p.9`。· 推断
- 30 pF 的测试负载约合 217 mm 线（算：30 / 0.138），还要减去面板和 FPC 的输入电容（没有数据）。依据：`DS12110 p.295`。· 推断
- 其他 800 × 480 面板只见到搜索摘要：DWIN LN80480T070IA9098 33.3 MHz typ、8 ns；AMPIRE AM-800480HTMQW-T00H 28–40 MHz、8 ns；LM700 33.26 MHz、6 ns。`面板摘要` `笔记-时序 §5.1` · 他厂

## RMII

### 参数

- MCU 一侧（OSPEEDRy = 10，CL = 20 pF；都是原文）：

| 参数 | rev V `DS12110 p.313 表 204` | rev Y `DS12110 p.201 表 105` |
|---|---|---|
| 接收数据建立 tsu(RXD) / 保持 tih(RXD) | min 2 / min 2 ns | min 2 / min 3 ns |
| 载波侦听建立 / 保持 tsu / tih(CRS) | min 1.5 / 1.5 ns | min 2.5 / 2 ns |
| 发送使能有效 td(TXEN)（min / typ / max） | 7 / 8 / 9.5 ns | 4 / 4.5 / 7 ns |
| 发送数据有效 td(TXD)（min / typ / max） | 8 / 9 / 11 ns | 7 / 7.5 / 11.5 ns |

- TX 输出在 REF_CLK 上升沿后 td 变化；RX 输入以 REF_CLK 上升沿为准取建立、保持。`DS12110 图 112` `DS12110 图 60` · 原文
- PHY 一侧（系统负载 10–25 pF；都是原文）：

| 参数 | REF_CLK Out 模式（nINTSEL 拉低，25 MHz 晶振，PHY 出 50 MHz）`LAN8742A §5.6.4 p.123 表 5.12` | REF_CLK In 模式（外部 50 MHz 进 CLKIN）`LAN8742A p.125 表 5.13、5.14` |
|---|---|---|
| RXD / CRS_DV 输出有效 toval（相对上升沿） | max 7.0 ns | max 15.0 ns |
| RXD / CRS_DV 输出变为无效 toinvld | min 3.0 ns | min 3.0 ns |
| TXD / TXEN 建立 tsu / 保持 tihold | min 7.5 / 2.0 ns | min 4.0 / 1.5 ns |
| 时钟 | 周期 20 ns，高低各 40–60% | 50 MHz ±50 ppm，占空比 40–60%，抖动 150 ps p-p |

- LAN8742A 的规格书注明 REFCLKO 输出模式不属于 RMII 规范。`笔记-未核对 U01` · 原文

### 余量（T = 20 ns）

- A 方案，REF_CLK 由 PHY 输出给 MCU：TX 的 REF_CLK 线加 TXD 线 ≤ 1000 ps（rev Y，145 mm）、1500 ps（rev V，217 mm）（算：20 − 11.5 − 7.5；20 − 11 − 7.5）；TXEN 余量更大；TX 保持满足（td min 7 ns 对 tihold 2 ns）。`DS12110 p.201 表 105` `DS12110 p.313 表 204` `LAN8742A p.123 表 5.12` · 原文
- A 方案 RX：RXD 线 − REF_CLK 线 ≤ +11000 ps（算：20 − 7 − 2），≥ 0 ps（rev Y，算：3 − 3.0）、≥ −1000 ps（rev V，算：2 − 3.0）。即 rev Y 上 REF_CLK 线不能比 RXD、CRS_DV 线长；这是单边的方向要求，不是对称容差。`DS12110 p.201 表 105` `DS12110 p.313 表 204` `LAN8742A p.123 表 5.12` · 原文
- B 方案，外部 50 MHz 同时给 MCU 和 PHY：TX 的 (TXD 线 + MCU 时钟线) − PHY 时钟线 ≤ 4500 ps（rev Y，652 mm）、5000 ps（rev V，725 mm），≥ −5500 ps（Y）、−6500 ps（V）（算：20 − 11.5 − 4.0；20 − 11 − 4.0；1.5 − 7；1.5 − 8）。`DS12110 p.201 表 105` `LAN8742A p.125 表 5.14` · 原文
- B 方案 RX：(PHY 时钟线 − MCU 时钟线) + RXD 线在 0 到 +3000 ps（rev Y）、−1000 到 +3000 ps（rev V）之间，约 0–435 mm（算：20 − 15 − 2；3 − 3.0；2 − 3.0）。`DS12110 p.201 表 105` `LAN8742A p.125 表 5.13` · 原文
- TXD0、TXD1、TX_EN 之间和 RXD0、RXD1、CRS_DV 之间的错位：窗口都在 145–652 mm 量级，TX 只有最长那根的建立受限。依据：上面四条。· 推断

## 未核对

### 资料里没有（已搜过）

- DS12110 的 SDRAM 表没有地址保持、NBL（DQM）、CKE 的时序。
- RM0433 没写 RPIPE 移动的是采样点还是采样之后再流水；DS12110 没有 RPIPE。
- DS12110 没说它的 SDRAM 时序是否含 MCU 侧的串阻。
- ST 的 ±10 mm（AN4938、AN4661）和 MB1381 的 100 mil 都没写推导；MB1381 的 100 mil 没写比较对象。
- 专门写 SDR SDRAM 布线的厂商笔记：Micron（数据手册脚注提到 TN-48-05，内容没取到；TN-46-14 按 Microchip 页面说是 DDR 系）、ISSI、Alliance、Infineon / Cypress、Lattice、TI 都没找到；Phil's Lab、Rick Hartley、Eric Bogatin、Sierra Circuits 对 SDR 地址线没有搜到论述。
- SDR SDRAM 地址 / 命令组内部的等长数：没有任何来源给出。
- AN4938 没有 RMII 一节；QUADSPI 一节没写时钟对数据的差。
- AN4861 没有走线长度要求。
- W25Q128JV 只给 tCLQV 的最大值（30 pF），没有典型值。
- MCU 和存储器封装内部的走线延迟：没有一手数据。
- i.MX RT + SDR SDRAM 的 KiCad 板、第三块合适的开源板：没找到。

### 还没核对

- 芯片是 rev Y 还是 rev V：本页两套都列，较差的是最坏情形。`笔记-未核对 U13`
- ISSI 的 tAC、tOH、tCH、tLZ / tHZ、引脚电容和测试条件只读了 Rev. B1 镜像；Rev. C 只重读了 p.16 的 tDS / tDH / tAS / tAH / tCMS / tCMH / tCKS / tCKH，与 B1 一致。待对原文。`笔记-未核对 U04`
- RPIPE 的机理：`笔记-时序 §2.4` 说 RM0433 只在 SDRAM 一章提到、没写机理；`笔记-未核对 U14` 把 RPIPE 的机理列为 RM0433 没读的内容。待对原文。
- DS12110 rev V 的 SDRAM 读表（表 167）只读了文字层，没按渲染页重读。
- IBIS 都没用上（ISSI 打不开，Flash 找不到，MCU 的没下载）；SDRAM 在轻负载下的实际 tAC；SDRAM 输入边沿多慢。`笔记-未核对 U23`
- MCU 侧 33 Ω 串阻对读建立余量的影响：只有粗估（约 0.3 ns，33 Ω × 约 10 pF）。`笔记-时序 §1.4`
- QUADSPI 的 DDR 模式、nCS（tSLCH、tCHSL、tCHSH、tSHCH 都是 3 ns）和 /HOLD 时序没有算。
- SD 规范只读了 3.01（2010）的论坛副本，新版高速模式的数值没对。`笔记-未核对 U15`
- RK043FN48H 时序图的采样沿没读清，OTA5180A 规格书没取到；面板规格书都是镜像。`笔记-未核对 U16`
- LAN8742A 只读了 2013 年 Rev 1.1 的镜像，官网现行版没读到。`笔记-未核对 U01`
- RMII 联盟规格书的时序数没读。
- ps/mm 换算用的 εr 是嘉立创反推值，mm 数有约 ±4% 的不确定。`笔记-未核对 U18`
- MB1246 第 2 页的 “90MHz clock” 和 BSP 里 SDCLK 配置的关系。`笔记-未核对 U07`
- 写方向的地址保持：DS12110 的表里没有。笔记-时序 §2.1 用命令信号的保持 0.5 ns 代替，地址下限算成 −4500 ps（它的写方向表）；笔记-SDRAM等长 §1.3 按 0 算，得 −4000 ps。本页按 0 写。待对原文。
- MB1381 红圈 “i” 背后的 Altium 规则本体（没有 AD 工程），100 mil 是组内两两还是对时钟。
- NXP 的 ±50 mil 相对什么。
- Cadence 论坛、TI E2E、Scribd 只有搜索摘要或无署名；Intel 的 DDR2 例子（“+250 mils (+5 mm) or ±50 ps”）只见搜索摘要，没收。
- ULX3S 的 SDRAM 时钟频率、Antmicro 板的 SDRAM 型号；两块板的长度不含过孔和焊盘短桩，脚本没有提交。
