# STM32H743 的引脚功能（UFBGA176+25）

STM32H743IIK6 上每个功能在哪个球、有几个可选：32 位 SDRAM 的 FMC 引脚、QUADSPI、以太网 RMII、ULPI、SDMMC、LTDC、DCMI、CAN、串口、SAI、FMC 的 NOR/SRAM 一侧，几处固定的 IO 限制，外设之间的冲突，球在封装各圈各边的分布。H743、H750、H753 球图相同，L' 组（H7A3、H7B3 无 Q）的 FMC 位置也相同，见 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)，那页还有电源球、BOOT0、NRST、PDR_ON。ST 官方板实际用了哪些脚在 [ST 的 H7 官方板](st-reference-boards.md)。整理于 2026-11-30。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| DS12110 | ST DS12110，STM32H742xI/G、STM32H743xI/G 数据手册 | Rev 11，2026-01 | 页码；表号、注号 | 表 9 读文字层；表 10（复用功能）文字层是乱的，笔记渲染成图逐页看 |
| ES0392 | ST ES0392，H742/H743/H750/H753 勘误 | Rev 16，2026-10 | 小节、页码 | 抽出的文字层 |
| ST引脚库 | GitHub `STMicroelectronics/STM32_open_pin_data`，`mcu/STM32H743IIKx.xml` 和 `mcu/IP/GPIO-STM32H747_gpio_v1_0_Modes.xml`（CubeMX 6.18.0 的子集） | 提交 7d1f151，2026-06-29 | 文件名 | 笔记用脚本建库（`pindb.py`）；201 个球的球号与 KiCad 符号 `STM32H743IIKx` 0 处不一致；138 个 GPIO 球号与 DS12110 表 9 全部一致；PC14、PC15、PH0、PH1 在表 9 里拆行，没有用脚本比 |
| 笔记-H7选型 | `research/h7-ufbga176-mcu@80089b3:docs/research/h7-ufbga176-mcu.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-QSPI | `research/qspi-flash@a9c69ff:docs/research/qspi-flash.md` | 2026-11-16 | 小节号 | 逐字；QUADSPI 的 16 个备选脚对 DS12110 表 9、表 10 和 KiCad 符号都核过 |
| 笔记-引脚复用 | `research/h7-peripheral-pinmux@bf46454:docs/research/h7-peripheral-pinmux.md`；脚本在同分支 `docs/research/h7-peripheral-pinmux/` | 2026-11-16 | 小节号加脚本名 | 逐字；笔记里每个（引脚、信号）组合用 `check_ds.py` 对过表 9 的备选功能文字（301 组，0 个缺），AF 号对过表 10 的页面图 |
| 笔记-扇出 | `research/bga-fanout-practice@ec5014b:docs/research/bga-fanout-practice.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号；V 条目里的页码是 PDF 页码 | 逐字；§3 的 V01–V14 是对原文核过的条目 |

球号写法：端口:球，如 PD14:M14。“圈”按球号算：0 圈是最外一圈（A、R 两行和第 1、15 列），往里依次到 3 圈（D、M 两行和第 4、12 列）。“边”按顶视图，A 行在上、第 1 列在左，拐角的球算进它所属的第一条边。

## 32 位 SDRAM 的 FMC 引脚

- 32 位 SDRAM 用 57 个信号：D0–D31（32）、A0–A12（13）、BA0/BA1（2）、NBL0–NBL3（4）、SDCLK、SDNCAS、SDNRAS、SDNWE、SDCKE0、SDNE0（6）。占 140 个 GPIO 的约 41 %（算：57 ÷ 140）。`笔记-引脚复用 §1.1` `笔记-H7选型 §4` · 原文
- SDRAM 用的 FMC 引脚全是 AF12。`笔记-引脚复用 §10.1` `DS12110 表 10` · 原文
- 表 10 的 AF 号是把 p.89–99 渲染成图逐页看的（文字层是乱的，没法用脚本比），和 ST 引脚库互证。`笔记-引脚复用 §10.1` `笔记-未核对 S03` · 原文
- 每个信号的球（括号里是圈），出处 `DS12110 表 9、表 10` `笔记-引脚复用 §2.2` `笔记-H7选型 §4`，都是原文：

| 信号 | 端口:球（圈） |
|---|---|
| D0–D7 | PD14:M14(1)　PD15:L14(1)　PD0:B12(1)　PD1:C12(2)　PE7:R8(0)　PE8:P8(1)　PE9:P9(1)　PE10:R9(0) |
| D8–D15 | PE11:P10(1)　PE12:R10(0)　PE13:N11(2)　PE14:P11(1)　PE15:R11(0)　PD8:P15(0)　PD9:P14(1)　PD10:N15(0) |
| D16–D23 | PH8:M12(3)　PH9:M13(2)　PH10:L13(2)　PH11:L12(3)　PH12:K12(3)　PH13:E12(3)　PH14:E13(2)　PH15:D13(2) |
| D24–D31 | PI0:E14(1)　PI1:D14(1)　PI2:C14(1)　PI3:C13(2)　PI6:C3(2)　PI7:C2(1)　PI9:D3(2)　PI10:E3(2) |
| A0–A6 | PF0:E2(1)　PF1:H3(2)　PF2:H2(1)　PF3:J2(1)　PF4:J3(2)　PF5:K3(2)　PF12:P6(1) |
| A7–A12 | PF13:N6(2)　PF14:R7(0)　PF15:P7(1)　PG0:N7(2)　PG1:M7(3)　PG2:L15(0) |
| BA0、BA1 | PG4:K14(1)　PG5:K13(2) |
| NBL0–NBL3 | PE0:A4(0)　PE1:A3(0)　PI4:D4(3)　PI5:C4(2) |
| SDCLK、SDNCAS、SDNRAS | PG8:H14(1)　PG15:B7(1)　PF11:R6(0) |
| SDCKE0（三选一） | PH2:F4(3)　PC5:P5(1)　PC3_C:M5 |
| SDNE0（三选一） | PH3:G4(3)　PC4:N5(2)　PC2_C:M4 |
| SDNWE（三选一） | PH5:J4(3)　PC0:M2(1)　PA7:R3(0) |
| SDCKE1、SDNE1（第二个 bank） | PB5:A6 或 PH7:N12　/　PB6:B6 或 PH6:M11 |

- 在这个封装上，除 SDCKE、SDNE、SDNWE 外，每个 SDRAM 信号只有一个引脚。`笔记-H7选型 §4` · 原文
- D24–D31 和 NBL2/NBL3 这 10 个球集中在顶视图的上边：左侧 C2、C3、C4、D3、D4、E3，右侧 C13、C14、D14、E14；D0–D23 分散在四边。`笔记-H7选型 §10` · 原文
- SDRAM 的 57 个球：0 圈 11、1 圈 20、2 圈 17、3 圈 9，内两圈共 26 个；按边是下 18、右 18、左 12、上 9（SDCKE0、SDNE0、SDNWE 按 PH2、PH3、PH5 计；拐角按上面的约定归边）。`笔记-引脚复用 §2.2` · 原文（算：脚本按球号数）
- 另一种数法，只数 53 个固定引脚（SDNWE、SDNE0、SDCKE0 有可选脚，不计）：环 0 / 1 / 2 / 3 各 10 / 20 / 17 / 6；按边（上视图，A 行在上、1 列在左）下 16、右 17、左 9、上 6，另 5 个在角上单列。`笔记-扇出 §2.3` · 原文（算：引脚功能表的 AF12 落到球阵）
- H750、H753、H742 和 H7A3、H7B3 无 Q 的 FMC 信号与上表在相同的球（脚本逐信号比）。`笔记-H7选型 §4` · 原文

## FMC 的 NOR/SRAM 一侧

- 异步 SRAM 在 SDRAM 之外新增的 FMC 脚：A13 = PG3、A16 = PD11、A17 = PD12、A18 = PD13、A19 = PE3、NOE = PD4、NWE = PD5、NE3 = PG10，NE4 = PG12；都是 AF12。`笔记-引脚复用 §9` · 原文
- PE2 = FMC_A23，PG6 = FMC_NE3。`笔记-QSPI §7` `DS12110 表 10` · 原文
- 新增脚数：256K × 16 为 6 根（A13、A16、A17、NOE、NWE、NE），512K × 16 为 7 根（加 A18），1M × 16 为 8 根（加 A19）。`笔记-引脚复用 §6.7` · 推断

## QUADSPI

- Bank1 每个信号的可选脚（球，AF），出处 `DS12110 表 9、表 10 p.89–97` `笔记-QSPI §7`，都是原文：

| 信号 | 可选脚 |
|---|---|
| CLK | PF10（L1，AF9）、PB2（M6，AF9） |
| BK1_NCS | PG6（J15，AF10）、PB6（B6，AF10）、PB10（R12，AF9） |
| BK1_IO0 | PF8（L3，AF10）、PD11（N14，AF9）、PC9（F14，AF9） |
| BK1_IO1 | PF9（L2，AF10）、PD12（N13，AF9）、PC10（B14，AF9） |
| BK1_IO2 | PF7（K1，AF9）、PE2（A2，AF9） |
| BK1_IO3 | PF6（K2，AF9）、PD13（M15，AF9）、PA1（N2，AF9） |

- PI、PJ、PK 端口没有 QUADSPI 功能；ST 引脚库里没有 OCTOSPI 信号。`DS12110 p.98–100` `笔记-引脚复用 §10.1` · 原文
- 没有一个 Bank1 备选脚是 SDRAM 的固定脚：PA1、PB2、PB10、PF6–PF10 的 AF12 是空；PC9、PC10 的 AF12 是 SDMMC1；PD11 = FMC_A16、PD12 = FMC_A17、PD13 = FMC_A18、PE2 = FMC_A23、PG6 = FMC_NE3；PB6 = FMC_SDNE1（SDRAM 第 2 个 bank 的片选）。`笔记-QSPI §7` · 原文
- SDRAM 的 SDCKE0、SDNE0、SDNWE 的备选脚都不在 Bank1 备选里。`笔记-QSPI §7` · 原文
- Bank2：BK2_IO0–IO3 在 PE7–PE10（是 SDRAM 的 D4–D7）或 PH2、PH3、PG9、PG14；BK2_NCS 在 PC11。`笔记-QSPI §7` · 原文
- PF6–PF10 是 K1、K2、L1、L2、L3 五个相邻的球，紧挨 SDRAM 的 A3–A5（J2、J3、K3）；NCS 的三个备选 J15、B6、R12 都离这一簇远，最近的是 B6。`笔记-QSPI §7` · 原文

## 以太网 RMII

- 9 根线都是 AF11：REF_CLK = PA1:N2(1)、CRS_DV = PA7:R3(0)、RXD0 = PC4:N5(2)、RXD1 = PC5:P5(1)、TX_EN = PG11:B9(1)、TXD0 = PG13:A8(0)、TXD1 = PG12:B8(1) 或 PG14、MDC = PC1:M3(2)、MDIO = PA2:P2(1)。`笔记-引脚复用 §2.4` `DS12110 表 9、表 10` · 原文
- TX 一侧另有 PG14、PB11–PB13 可选；RX 一侧、MDC、MDIO、REF_CLK 没有其他脚。`笔记-引脚复用 §0` · 原文
- TX 三根在上边相邻的 A8、B8、B9，RX 一侧在下边，MDC 和 REF_CLK 在左边。`笔记-引脚复用 §2.4` · 原文
- PA7、PC4、PC5 是 CRS_DV、RXD0、RXD1 的唯一脚，也是 SDNWE、SDNE0、SDCKE0 的备选脚。`笔记-引脚复用 §2.2` · 原文
- 只有 PC2_C、PC3_C（没有普通 PC2、PC3）的封装上，以太网 MII 不能用，要用 RMII。`ES0392 §2.2.27 p.17` · 原文

## USB 高速 ULPI

- 12 根都是 AF10：CK = PA5:P4、D0 = PA3:R2、D1 = PB0:R5、D2 = PB1:R4、D3 = PB10:R12、D4 = PB11:R13、D5 = PB12:P12、D6 = PB13:P13、D7 = PB5:A6、DIR = PI11:E4、NXT = PH4:H4、STP = PC0:M2。`笔记-引脚复用 §4.1` · 原文
- 另外的选择只有 DIR 可用 PC2_C（M4）、NXT 可用 PC3_C（M5）；PC0 是 ULPI_STP 的唯一脚。`笔记-引脚复用 §4.1` `笔记-引脚复用 §2.2` · 原文

## SDMMC

- SDMMC1（AF12）：CK = PC12:A12、CMD = PD2:D12、D0 = PC8:G14、D1 = PC9:F14、D2 = PC10:B14、D3 = PC11:B13。`笔记-引脚复用 §3.1` · 原文
- SDMMC1 的电平转换器控制脚：CKIN = PB8:A5（AF7）、CDIR = PB9:B4（AF7）、D0DIR = PC6:H15（AF8）、D123DIR = PC7:G15（AF8）。`笔记-引脚复用 §5.1` · 原文
- SDMMC2（4 位）：CK = PD6:B11 或 PC1、CMD = PD7:A11 或 PA0、D0 = PB14:R14、D1 = PB15:R15、D2 = PB3:A10（AF9）、D3 = PB4:A9（AF9）；8 位再加 D4 = PB8、D5 = PB9、D6 = PC6、D7 = PC7。`笔记-引脚复用 §9` · 原文
- SDMMC2 没有 CKIN、CDIR、DxDIR 引脚。`笔记-引脚复用 §9` · 原文

## LTDC 和 DCMI

两者的多数信号有 2–4 个可选脚；下面是笔记里核过的一组可用脚，不是全部备选。`笔记-引脚复用 §0`

- LTDC RGB565（20 脚）：R3 = PB0:R5（AF9）、R4 = PA5:P4、R5 = PA9:E15、R6 = PB1:R4（AF9）、R7 = PG6:J15、G2 = PA6:P3、G3 = PG10:B10（AF9）、G4 = PB10:R12、G5 = PB11:R13、G6 = PC7:G15、G7 = PD3:D11、B3 = PA8:F15（AF13）、B4 = PA10:D15（AF12）、B5 = PA3:R2、B6 = PB8:A5、B7 = PB9:B4、CLK = PG7:J14、DE = PF10:L1、HSYNC = PC6:H15、VSYNC = PA4:N4；没注 AF 的是 AF14。`笔记-引脚复用 §3.1` · 原文
- LCD_DE 在这个封装上只有 PF10 和 PE13 两个脚，PE13 是 SDRAM 的 D10。`笔记-引脚复用 §2.5` · 原文
- RGB888 在 RGB565 上加：R0 = PG13、R1 = PA2（唯一）、R2 = PA1 或 PC10、G0 = PB1 或 PE5、G1 = PE6、B0 = PE4 或 PG14、B1 = PG12 或 PA10、B2 = PA3。`笔记-引脚复用 §9` · 原文
- DCMI 支持 8、10、12、14 位并行加 HSYNC、VSYNC、PIXCLK；PIXCLK 由传感器送给 MCU。`笔记-引脚复用 §6.5` · 原文
- DCMI 12 位（15 脚，都是 AF13）：D0 = PC6:H15、D1 = PC7:G15、D2 = PG10:B10、D3 = PC9:F14、D4 = PE4:B1、D5 = PD3:D11、D6 = PB8:A5、D7 = PE6:B3、D8 = PC10:B14、D9 = PC12:A12、D10 = PD6:B11、D11 = PD2:D12、HSYNC = PA4:N4、PIXCLK = PA6:P3、VSYNC = PB7:B5。`笔记-引脚复用 §4.1` · 原文

## CAN、串口、SAI 和其他

- FDCAN1：RX = PA11:C15、TX = PA12:B15，AF9；PA11、PA12 的 I/O 类型是 FT_u（FT 即 5 V 容忍）。`笔记-引脚复用 §3.1` `DS12110 表 8、表 9` · 原文
- FDCAN2：PB12/PB13 或 PB5/PB6，AF9。USB OTG FS（片内 PHY）：PA11/PA12，AF10。`笔记-引脚复用 §9` · 原文
- USART1：TX/RX = PB14:R14 / PB15:R15（AF4），或 PA9:E15 / PA10:D15（AF7）。`笔记-引脚复用 §3.1` `笔记-引脚复用 §4.1` · 原文
- SAI1（AF6）：MCLK_A = PE2:A2 或 PG7:J14、SD_B = PE3:A1、FS_A = PE4:B1、SCK_A = PE5:B2、SD_A = PE6:B3。`笔记-引脚复用 §9` · 原文
- I2C4：PD12（AF4）、PB7 或 PB9（AF6）。`笔记-引脚复用 §3.1` `笔记-引脚复用 §4.1` · 原文
- PB5（球 A6）的备选功能里有 TIM3_CH2；PB3 在表 9 里写作 PB3(JTDO/TRACESWO)，球 A10。`笔记-引脚复用 §3.1` `DS12110 p.86`（表 9） `笔记-未核对 V12` · 原文
- SWDIO/SWCLK = PA13:A15 / PA14:A14；HSE = PH0:G1 / PH1:H1；LSE = PC14:E1 / PC15:F1。这几个球在表 9 里拆成多行，是对着表 9 手工核的；HSE、LSE 的四个球都在第 1 列，即 0 圈。`笔记-引脚复用 §2.3` `笔记-未核对 V07` `笔记-未核对 V08` · 原文
- PB3、PB4、PA15 复位后是 JTAG 功能（JTDO、NJTRST、JTDI）。`笔记-引脚复用 §9` `笔记-引脚复用 §10.2` · 原文

## IO 的限制

- 此封装上没有 PC2、PC3 的普通球，只有 PC2_C（M4）、PC3_C（M5）。`DS12110 表 9 注 3、4` · 原文
- `Pxy_C` 脚在模拟开关闭合时，拉灌电流限制为 1 mA。`ES0392 §2.2.26 p.17` · 原文
- PC13、PC14、PC15、PI8 属备份域供电，输出电压特性单列一张表，按 3 mA 标定（IIO = ±3 mA）。`DS12110 p.140`（表 52） `笔记-未核对 V11` · 原文
- 这四个脚的频率限制 2 MHz：表 53 注 2，“The frequency of the GPIOs that can be supplied in VBAT mode (PC13, PC14, PC15 and PI8) is limited to 2 MHz”。`DS12110 p.142`（表 53 注 2，rev Y） `DS12110 p.246`（rev V） `笔记-未核对 V11` · 原文
- ES0392 里与 FMC、LTDC、DCMI、SDMMC、OTG_HS 有关的其余条目都是软件层面的，没有一条要求改引脚。`笔记-引脚复用 §10.1` · 原文

## 外设之间的冲突

32 位 SDRAM 的 57 个脚、QUADSPI 6 个脚（IO0–IO3 在 PF8、PF9、PF7、PF6，NCS 在 PB6，CLK 在 PF10 或 PB2）、SWD、HSE、LSE、USART1 都占住之后，脚本（`conflicts.py`）给出的不兼容组合；原因是该信号在此封装上只剩一个脚。

- LTDC RGB565 和 ULPI：PA3 是 ULPI_D0 和 LCD_B5 的唯一脚，PB0 是 ULPI_D1 和 LCD_R3 的唯一脚。`笔记-引脚复用 §9.1 conflicts.py` · 推断
- LTDC RGB565 和 DCMI：PA6（LCD_G2 与 DCMI_PIXCLK）、PA4（LCD_VSYNC 与 DCMI_HSYNC）。`笔记-引脚复用 §9.1 conflicts.py` · 推断
- LTDC RGB565 和 SDMMC1 的转换器控制脚：PB8（CKIN 与 LCD_B6）、PB9（CDIR 与 LCD_B7）、PC6（D0DIR 与 LCD_HSYNC）。`笔记-引脚复用 §9.1 conflicts.py` · 推断
- LTDC RGB888 和以太网：PA2（ETH_MDIO 与 LCD_R1）。`笔记-引脚复用 §9.1 conflicts.py` · 推断
- ULPI 和 FDCAN2：PB12、PB13（FDCAN2）与 ULPI_D5、D6。`笔记-引脚复用 §9.1 conflicts.py` · 推断
- 其余两两组合（以太网、SDMMC1、SDMMC2、ULPI、LTDC、DCMI、SAI1、FDCAN1）都有解。`笔记-引脚复用 §9.1 solve.py` · 推断
- SAI1 的 PE4、PE6 是上面那组 DCMI 脚的 D4、D7；USB OTG FS 的 PA11/PA12 与上面 FDCAN1 用的脚相同。`笔记-引脚复用 §9` · 原文
- 有以太网 RMII 时，SDCKE0、SDNE0 只剩 PH2、PH3 和 `_C` 脚；有 ULPI 时，SDNWE 只剩 PH5 和 PA7（PA7 又是 RMII 的 CRS_DV）。`笔记-引脚复用 §2.2` · 推断

## 球在封装上的分布

- 140 个 GPIO 球按圈：0 圈 50、1 圈 46、2 圈 26、3 圈 18，内两圈共 44；按边：下 41、左 29、右 32、上 38。`笔记-引脚复用 §8.1` · 原文（算：脚本按球号数）
- 左边第 4 列 E4、F4、G4、H4、J4 五个 3 圈球依次是 PI11、PH2、PH3、PH4、PH5。`笔记-引脚复用 §8.2` · 原文
- FMC 占了 PH、PI 口，LTDC 的可用脚分散在四条边。`笔记-引脚复用 §8.2` · 推断

## 未核对

### 还没核对

- SDRAM 引脚的两种数法：笔记-扇出 §2.3 说 SDNWE、SDNE0、SDCKE0 各有两个可选脚，笔记-引脚复用和上面的表是三个；57 个减去这三个是 54，不是 53，那 53 个固定引脚具体是哪些，笔记-扇出没列出。待对原文。
- 外挂 SRAM、SAI、SDMMC2、eMMC、RGB888 的引脚只用脚本检查了“能不能排下”，没有逐脚列表对 DS12110 表 9 的成员。`笔记-引脚复用 §10.2` 第 8 条
- FMC 的 NOR/PSRAM 与 SDRAM 共总线时的时序限制，NBL、NE 与 SRAM 的 LB、UB、CE 的对应：没读 RM0433。`笔记-引脚复用 §10.2` 第 9 条
- LTDC 像素时钟的 IO 速度档、IO 速度档（OSPEEDR）和补偿单元：没读 RM0433。`笔记-引脚复用 §10.2` 第 10 条 `笔记-未核对 U14`
