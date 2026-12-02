# ST 的 H7 官方板

ST 的 STM32H7 评估板和 Discovery 板：有哪些板、原理图 PDF 的版本、哪个电路在哪块板的哪一页、各板的 MCU、SDRAM 和 QSPI Flash、几处外设电路的接法、ST 对这些设计文件的使用条款。MCU 本身的要求（AN4938）和球图在 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)；引脚可选项在 [STM32H743 的引脚功能（UFBGA176+25）](stm32h743-pins.md)；SDRAM 颗粒在 [32 位 BGA 封装的 SDR SDRAM](sdram-32bit-bga.md)；QSPI Flash 颗粒在 [QSPI NOR Flash（WSON-8 / 8 × 6 mm）](qspi-nor-flash.md)；外设器件的规格在[稳压器和外设器件](power-and-peripheral-parts.md)。整理于 2026-11-30。

## 资料

原理图是 Altium 导出的 PDF，文字层里网络名和位号重复、打散。笔记-ST原理图的做法是数值以渲染出的页面图为准，再用文字层核对型号和数值有没有出现；位号接到哪个引脚只能从图上读。

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| MB1246 | STM32H743I-EVAL2 原理图 `mb1246-h743-e03_schematic.pdf`（18 页） | 第 1 页：Revision E-03，2022-05-23 | PDF 页序 | 文字层加页面图 |
| MB1246-H753 | STM32H753I-EVAL 原理图 `mb1246-h753-e03_schematic.pdf`（18 页） | 同上 | PDF 页序 | 文字层；第 3、4、5 页与 MB1246 逐行比对 |
| MB1520 | STM32H735G-DK 原理图 `mb1520-h735i-c03-schematic.pdf`（19 页） | 第 1 页：Revision C-03，2024-12-19 | PDF 页序 | 文字层加页面图 |
| MB1520 制造文件 | STM32H735G-DK 主板 MB1520 的制造文件 `mb1520_manufacturing.zip`（Gerber、钻孔、贴片坐标） | v2.1，C 版；贴片坐标文件是 C02 | 文件名 | 笔记-扇出 §3.2 转录 |
| MB1381 | STM32H750B-DK 原理图 `mb1381-h750xb-b04.pdf`（19 页） | 第 1 页：Revision B-04，2024-09-27 | PDF 页序 | 文字层加页面图 |
| MB1332 | STM32H7B3I-DK 原理图 `mb1332-h7b3i-c03-schematic.pdf`（17 页） | 第 1 页：Revision C-03，2023-12-11 | PDF 页序 | 文字层加页面图 |
| MB1737 | NUCLEO-H7S3L8 原理图 `mb1737-h7s3l8-b02-schematic.pdf`（11 页） | 第 1 页：Revision B-02，2023-09-07 | PDF 页序 | 文字层加页面图 |
| MB1248 | STM32H747I-DISCO 原理图 `mb1248-h747i-d04-schematic.pdf` | Rev D-04，2024-04-03 | PDF 页序 | 第 5 页读过；其余只看文字层，位号对应有乱码 |
| MB1364 | NUCLEO-H743ZI 原理图 `mb1364-h743zi-c01_schematic.pdf` | C-01 | — | 只看文字层里的料号 |
| UM2198 | ST UM2198，STM32H743I/H753I-EVAL 用户手册 | Rev 5 | 页码；表号 | 抽出的文字层；表 68（p.71–75）渲染成图读，p.73 没看 |
| UM2488 | ST UM2488，STM32H745I-DISCO、STM32H750B-DK 用户手册 | Rev 10 | 页码；表号 | 抽出的文字层 |
| UM2679 | ST UM2679，STM32H735G-DK 用户手册 | 笔记没记版本 | 小节 | 抽出的文字层；文件超过 WebFetch 的 10 MB，后来没再取到 |
| UM2411 | ST UM2411，STM32H747I-DISCO 用户手册 | 笔记没记版本 | 小节 | 抽出的文字层 |
| UM1907 | ST UM1907，STM32F746G-DISCO 用户手册 | Rev 8 | 小节；表号 | 抽出的文字层；子任务取得 |
| AN4938 | ST AN4938，STM32H74x/H75x 硬件入门 | Rev 7，2024-10 | 印刷页码；图号、表号 | 笔记-ST原理图读文字层，图 18 看过页面图 |
| DS13312 | ST DS13312，STM32H735xG 数据手册 | Rev 4，2023-11 | 页码 | 抽出的文字层 |
| OPLA | ST《Open Platform License Agreement》（st.com/opla 重定向到 `open_platform_license_agreement.pdf`，3 页） | 元数据标题 “Open Reference Material License Agreement v5”；页脚 Aug 2016（p.1）、September 2016（p.2–3） | 条款名 | 逐字 |
| ST板页 | st.com 上各评估板的产品页 | 2026-11-15 读 | 板名 | 网页；版本号和日期来自抓取摘要，没在 PDF 里再核 |
| BSP | ST 官方 GitHub 上 H743I-EVAL、H750B-DK、H745I-DISCO、H735G-DK 的 BSP 头文件 | 2026-11-16 读 | 文件名 | WebFetch 摘要（小模型提取），不是逐行读 |
| ST社区文章 | community.st.com：“Memories compatible with QUADSPI, OCTOSPI, HSPI, and XSPI interfaces” | 2026-11-16 读 | — | WebFetch 摘要 |
| 笔记-ST原理图 | `research/st-reference-schematics@5d6364f:docs/research/st-reference-schematics.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-H7选型 | `research/h7-ufbga176-mcu@80089b3:docs/research/h7-ufbga176-mcu.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-32位SDRAM | `research/sdram-32bit-bga@f9ba446:docs/research/sdram-32bit-bga.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-QSPI | `research/qspi-flash@a9c69ff:docs/research/qspi-flash.md` | 2026-11-16 | 小节号 | 逐字 |
| 笔记-引脚复用 | `research/h7-peripheral-pinmux@bf46454:docs/research/h7-peripheral-pinmux.md` | 2026-11-16 | 小节号 | 逐字 |
| 笔记-扇出 | `research/bga-fanout-practice@ec5014b:docs/research/bga-fanout-practice.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-时序 | `research/bus-timing-budget@11da477:docs/research/bus-timing-budget.md` | 2026-11-16 | 小节号 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号；V 条目里的页码是 PDF 页码 | 逐字；§3 的 V01–V14 是对原文核过的条目 |

## 板子和 MCU

- 下表是各板的 MCU 和封装，各格都是官方板（原理图第 1 页或标题栏），出处 `笔记-ST原理图 §2`：

| 板 | 主板号 | MCU | 封装 |
|---|---|---|---|
| STM32H743I-EVAL2 | MB1246 H743-E03 | STM32H743XIH6 | TFBGA240+25 |
| STM32H753I-EVAL | MB1246 H753-E03 | STM32H753XIH6 | TFBGA240+25 |
| STM32H735G-DK | MB1520 C-03 | STM32H735IGK6 | UFBGA176+25 |
| STM32H750B-DK | MB1381 B-04 | STM32H750XBH6 | TFBGA240+25 |
| STM32H7B3I-DK | MB1332 C-03 | STM32H7B3LIH6Q | TFBGA225（第 3 页标题） |
| NUCLEO-H7S3L8 | MB1737 B-02 | STM32H7S3L8（H7R/S 系列） | — |

- 产品页上的 MCU 和状态：STM32H753I-EVAL Active；STM32H743I-EVAL（STM32H743XIH6）Obsolete，页面推荐换成 H753I-EVAL；STM32H750B-DK Obsolete；STM32H745I-DISCO（STM32H745XIH6，TFBGA240+25）Active；STM32H7B3I-EVAL（STM32H7B3LIH6Q，TFBGA225，8M × 32 位 SDRAM）Active；STM32H735G-DK 的状态没取到。`ST板页` `笔记-H7选型 §7` · 原文
- 产品页上的版本：MB1246 v1.0（2022-09-13）、MB1520 v1.0（2025-01-15）、MB1381 v1.0（2024-11-04）。`ST板页` `笔记-ST原理图 §2` · 原文
- UM2198 说最初的 STM32H743I-EVAL、H753I-EVAL 已经停产，MB1246 RevE 对应现行的 EVAL2；第 79 页的版本表里有 H743-E03、H753-E03。`UM2198 p.79` `笔记-ST原理图 §2` · 原文
- MB1246 的 H743 与 H753 两个变体，第 3、4、5 页的文字层逐行比对只差 “Variant” 一行，网络和器件相同。`MB1246 第 3–5 页` `MB1246-H753 第 3–5 页` · 官方板
- 核对过的六块板（H753I-EVAL、H743I-EVAL、H735G-DK、H750B-DK、H745I-DISCO、H7B3I-EVAL）里，用 UFBGA176+25 的只有 H735G-DK；没有一块用这个封装的 H743、H750、H753、H745、H7A3、H7B3。`笔记-H7选型 §7` · 原文
- AN4938 的参考原理图（图 18）参照的芯片是 STM32H753XI、TFBGA240+25，见 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md) 的 AN4938 一节。

## 各板的 SDRAM 和 QSPI Flash

- MB1246（H743I/H753I-EVAL）：U15 IS42S32800J-6BLI，8M × 32 位，D0–D31 全接，FMC_NBL0–NBL3 全接，用 SDNE1、SDCKE1。`MB1246 第 5 页` · 官方板
- UM2198 的版本表：“IS42S32800G-6BLI replaced by IS42S32800J-6BLI”，不影响固件；手册说 8M × 32 位 SDRAM 接在 FMC 的 SDRAM bank1。`UM2198 p.79` `笔记-32位SDRAM §4` · 原文
- MB1248（H747I-DISCO）：U7 原理图上写 IS42S32800G-6BLI，下面另写 IS42S32160D-6BLI；D0–D31 全接；符号上 H3 画成 A12。UM2411 写 “U7 8M x 32bit SDRAM … SDRAM Bank1”。`MB1248 第 5 页` `UM2411 §6.8` `笔记-32位SDRAM §4` · 官方板
- MB1381（H750B-DK）：U7 IS42S32400J-6BL，只接 D0–D15 和 NBL0/NBL1。`MB1381 第 9 页` · 官方板
- IS42S32400J 是 128 Mbit、4M × 32：从型号和产品页的 “128-Mbit SDRAM” 得出，没对 ISSI 规格书。`笔记-ST原理图 §5.2` · 推断
- MB1332（H7B3I-DK）：U14 IS42S16800F-6BLI，8M × 16。`MB1332 第 5 页` · 官方板
- MB1520（H735G-DK）：没有 SDRAM，第 10 页是 HyperRAM（产品页：128 Mbit；BSP 里是 S70KL1281）；Flash 是 Macronix MX25LM51245G，512 Mbit Octo-SPI。`MB1520 第 10 页` `ST板页` `BSP` · 原文
- STM32F746G-DISCO（MB1191）：SDRAM 原来是 Micron MT48LC4M32B2B5，后换成 ISSI IS42S32400F-6BL；只用低 16 位，原话 “Only the lowest 16-bit data is used (64-Mbit accessible)”。`UM1907 §6.13` `UM1907 表 15` · 原文
- H743I/H753I-EVAL 的 QSPI Flash：UM2198 写 1 Gbit twin Quad-SPI NOR 或两颗 512 Mbit，没写订货号；ST 社区文章给的是 Micron MT25QL512ABB8ESF-0SIT（两颗）或 MT25TL01GHBB8ESF-0SIT（一颗 1 Gbit）；BSP 里 `#include mt25tl01g.h`。`UM2198 p.19` `ST社区文章` `BSP` · 原文
- H745I-DISCO、H750B-DK：默认两颗 512 Mbit（U1、U2），也可贴一颗 1 Gbit（U1）；BSP 注释 `/* MT25TL01G Micron memory */`。`UM2488 p.15`（表 6） `BSP` · 原文
- 这几块 H7 板的 QSPI 都是两个 bank 并行（BK1 + BK2 共用 CLK、NCS），没有一块是单颗 QSPI、WSON-8。`笔记-QSPI §5` · 原文
- 料号里的 “ESF” 按 MT25Q 的命名规则是 SO16 300 mil。`笔记-QSPI §5` · 推断
- ST 社区文章说表里是 ST 官方板上用过的存储器的例子，不是测试或认证清单；F746G-DISCO 一行列了 Micron MT25QL128ABA1EW9-0SIT（8 × 6 W-PDFN），同一行还有 Winbond W25Q128JVEIQ；表里没有 Macronix MX25L128 和 ISSI 的行。`ST社区文章` · 原文
- BSP 里的 QUADSPI 引脚：H743I-EVAL 的 Bank1 CLK = PB2、NCS = PG6、IO0 = PF8、IO1 = PF9、IO2 = PF7、IO3 = PF6；H750B-DK 和 H745I-DISCO 的 Bank1 CLK = PF10、NCS = PG6、IO0 = PD11、IO1 = PF9、IO2 = PF7、IO3 = PF6，Bank2 IO0 = PH2、IO1 = PH3、IO2 = PG9、IO3 = PG14。`BSP` `笔记-QSPI §5` · 原文

## 哪个电路在哪一页

- MB1246：第 2 页顶层图能看到 FMC_NBL0–NBL3；第 3 页 MCU I/O（HSE、LSE、NRST、BOOT0、PDR_ON，FMC 的串联电阻）；第 4 页电源（VDD 去耦、VDDA、VREF+、VBAT、VDD33USB、VCAP，SMPS/LDO 模式表和阻焊桥）；第 5 页 “SRAM & FLASH & SDRAM”；第 9、10 页 USB OTG（笔记没读）。`笔记-ST原理图 §4` `笔记-ST原理图 §6` `笔记-H7选型 §7` · 官方板
- MB1520：第 3 页 MCU IOs，第 4 页 MCU POWER（H735 的 SMPS、VDDLDO、三个 VCAP），第 7 页 USB，第 10 页 HyperRAM，第 15 页 TAG，第 17 页 STDC14 和它的 ESD。`笔记-ST原理图 §2` `笔记-ST原理图 §6` · 官方板
- MB1381：第 3 页 MCU（SDRAM 串联电阻），第 9 页 SDRAM。MB1332：第 5 页 SDRAM。MB1248：第 5 页 SDRAM。MB1737：第 8 页主控侧 USB-C，第 10 页左上角 ST-LINK 的 USB-C。`笔记-ST原理图 §5` `笔记-ST原理图 §6` `笔记-32位SDRAM §4` · 官方板

## MCU 周边电路

- MB1246 的 HSE：X1 NX3225HA-25MHz-EXS00A-CH00343，C8、C9 各 3.9 pF，OSC_IN、OSC_OUT 各串 0 Ω（R15、R16）。`MB1246 第 3 页` · 官方板
- AN4938 图 18 的 HSE 也是 25 MHz、3.9 pF，没有串阻。`AN4938 图 18 p.36` `笔记-ST原理图 §6` · 原文
- MB1520 和 MB1381 的 HSE 是 3.3 V 有源晶振加 51 Ω，不是晶体加电容。`笔记-ST原理图 §6` · 官方板
- MB1246 的 LSE：X2 NX3215SA-32.768KHZ-EXS00A-MU00525，C10、C11 各 1.5 pF，串 0 Ω（R17、R18）。MB1520（C48、C45 1.5 pF，R62、R54 0 Ω）、MB1381（C62、C70 1.5 pF，R93、R98 0 Ω）也是 1.5 pF。`MB1246 第 3 页` `MB1520 第 3 页` `MB1381 第 3 页` · 官方板
- AN4938 图 18 的 LSE 也是 1.5 pF。`AN4938 图 18 p.36` · 原文
- NRST：MB1246 按键 B1（TD-0341）、100 nF 到地（C94）、ESDALC6V1-1U2（D19）；MB1520 是 C32 100 nF（注 “Capacitor close to MCU”）、U31 ESDA7P60-1U1M、按键 B1。`MB1246 第 3 页` `MB1520 第 3 页` · 官方板
- BOOT0：MB1246 R3 10 k 下拉，拨动开关 SW1 可接 3V3；MB1520 R149 10 k 下拉加滑动开关 SW1；MB1381 R143 10 k 下拉（R144 不贴）。`MB1246 第 3 页` `MB1520 第 3 页` `MB1381 第 3 页` · 官方板
- AN4938 图 18：NRST 是 C7 100 nF 加按键 B1；BOOT0 是 R5 10 k 加开关 SW1；PDR_ON 是 R6 10 k 上拉，R7 不贴。`AN4938 图 18 p.36` · 原文
- PDR_ON：MB1246 R247 10 k 上拉到 3V3（R249 不贴）；MB1520 R63 10 k 上拉（R64 不贴）。`MB1246 第 3 页` `MB1520 第 3 页` · 官方板
- VDD 去耦：MB1246 的 MCU 有 20 个 VDD 球，配 20 个 100 nF 加一个 4.7 µF。`MB1246 第 4 页` · 官方板
- VCAP：MB1246 的 MCU 有三个 VCAP 球，布 C18、C22、C30 三个 2.2 µF；旁边 4.7 µF 的 C15、C28 位置图上带红叉。`MB1246 第 4 页` · 官方板
- C15、C28 应是 SMPS 模式才贴；没有逐个确认。`笔记-ST原理图 §4` · 推断
- VDDA、VREF+：MB1246 是 VDD_MCU 经 R2（0 Ω）到 VDDA，VDDA 经 R216（0 Ω）到 VREF+；VDDA 上 C107 1 µF 加 C109 100 nF，VREF+ 上 C106 1 µF 加 C110 100 nF。MB1520 是 VDD_MCU 经磁珠 L5（FCM1608KF-601T03）到 VDDA，R139（0 Ω）到 VREF+；VDDA 上 C123 1 µF 加 C122 100 nF，VREF+ 上 C120 10 µF 加 C121 100 nF。`MB1246 第 4 页` `MB1520 第 4 页` · 官方板
- VBAT：MB1246 用三脚排针 JP11 在 +3V3 和 BT1（CR1220 座）之间选。`MB1246 第 4 页` · 官方板
- VDD33USB：MB1246 是 SB22 闭合到 VDD_MCU，加 C29 1 µF X5R 0603；MB1246 里 VDD50USB 经 SB19 连到 VDD_MCU。`MB1246 第 4 页` · 官方板

## SDRAM 电路

- MB1246 第 5 页：DQM0–DQM3 接 FMC_NBL0–NBL3；地址 A0–A11 接总线 A0–A11；BA0 接 A14、BA1 接 A15（网络名）；SDNWE = PH5、SDNCAS = PG15、SDNRAS = PF11、SDNE1 = PH6、SDCKE1 = PH7（中间串 R282，0 Ω）、SDCLK = PG8。`MB1246 第 5 页` · 官方板
- MB1246 的 SDRAM 去耦：电源 3V3，标 “Place close SDRAM”，14 个 100 nF（C142–C145、C149–C152、C156–C161），一一对应 10 个 VDDQ 加 4 个 VDD 球，没有大电容。`MB1246 第 5 页` · 官方板
- MB1246 的 SDRAM 一侧没有串联电阻（唯一的 R282 是 SDCKE1 上的 0 Ω），也没有端接。`MB1246 第 5 页` · 官方板
- MB1246 第 3 页：多数 FMC 脚与总线之间有 33 Ω 串阻（例：PG8 一路 R268，PF0 一路 R224，PH2、PH3 一路 R228、R235）；NBL0–NBL3（PE0、PE1、PI4、PI5）直连，没有串阻。没有逐根枚举。`MB1246 第 3 页` · 官方板
- MB1246 的总线 D[0..31]、A[0..23] 上同时挂着 SRAM（U16）和 NOR（U12）。`MB1246 第 5 页` · 官方板
- MB1248 第 5 页与 MB1246 第 5 页的 SDRAM 部分网络名一致：SDNWE、SDNCAS、SDNRAS、SDNE1、SDCKE1、SDCLK、FMC_NBL0–3、D[0..31]。`MB1248 第 5 页` `笔记-32位SDRAM §4` · 官方板
- MB1381：DQ16–DQ31 每根经 10 kΩ 接地，DQM2、DQM3 经 10 kΩ 接地；第 3 页上数据、地址、BA、NBL、SDNWE、SDNRAS、SDNCAS、SDNE1、SDCKE1 和 SDCLK（R80）都有 33 Ω 串阻；14 个 100 nF。`MB1381 第 3 页` `MB1381 第 9 页` `笔记-32位SDRAM §4` · 官方板
- MB1246、MB1381 原理图上的等长标注，以及 ST BSP 里 SDRAM 的驱动设置，见 [并行总线的时序余量和等长容差](bus-timing.md) 的 ST 官方板的等长标注和驱动设置一节。
- MB1332：D0–D15、A0–A11，BA 接 A14、A15，SDCKE1 = PH7（串 R67，0 Ω），SDNE1 = PH6，SDCLK = PG8；7 个 100 nF 加 1 个 4.7 µF（C14）。`MB1332 第 5 页` · 官方板
- F746G-DISCO 的 DQ16–DQ31 经 10 kΩ 下拉。`UM1907 §6.13` `笔记-32位SDRAM §4` · 原文

## 外设电路

- MB1737 第 10 页的 USB-C（ST-LINK 一侧）：CN5 USB_C_12401826E412A；CC1、CC2 各经 5.1 kΩ 到地（R93、R90）；VBUS 上 U20 ESDA25P35-1U1M；D+、D− 经 U21 ECMF2-40A100N6（共模滤波加 ESD）；CC 另经 100 kΩ 加 10 nF（R92/C44、R89/C43）接到 ST-LINK 芯片的 ADC 脚。`MB1737 第 10 页` · 官方板
- MB1737 第 8 页：双角色 USB-C，TCPP03（U8）加两颗 STL40DN3LLH5 做 UCPD 供电路径，CC 线上 560 pF，C8 2.2 µF。`MB1737 第 8 页` · 官方板
- MB1520 第 7 页的 USB 是 Micro-AB（47590-0001）加 USBLC6-4SC6 加 VBUS 开关 STMPS2151STR；MB1246 也是 Micro-AB（UM2198：“3 USB interfaces with Micro-AB connector”）。`MB1520 第 7 页` `UM2198 特性页` · 官方板
- MB1520 第 15 页 TAG：CN21 只有封装、不贴，注 “Only footprint with Cable: TC2050-IDC-NL”；脚位 1 = 3V3、2 = JTMS（PA13）、3 = GND、4 = JTCK（PA14）、5 = GND、6 = JTDO/TRACESWO（PB3）、7 = 空（键位）、8 = JTDI（PA15）、9 = NJTRST（PB4）、10 = NRST；每根线串 22 Ω（R152、R153、R147、R148、R150、R151）；页内注 “Place this connector close to STDC, they will share the same ESD components”。`MB1520 第 15 页` · 官方板
- MB1520 第 17 页：STDC14 接口上 U16、U18 ESDALC6V1W5，U34 ESDALC6V1-1U2（JTDI）；STDC14 的 SWD 线串 22 Ω。`MB1520 第 17 页` · 官方板
- 文字层里出现的料号：MB1246 有 LAN8742A-CZ-TR、USB3320C-EZK、IP4856CX25/C、WM8994、MCP2562FD、IS61WV102416BLL-10MLI-TR、IS42S32800J-6BLI、STMPS2151STR、LD3985M33R、LD1117S18TR；MB1248 有 LAN8742A-CZ-TR、USB3320C-EZK、WM8994ECS、STMPS2151STR；MB1364 有 LAN8742A-CZ-TR。`笔记-引脚复用 §10.1` · 官方板
- MB1248 有 8 位 DCMI 摄像头接口，文字层里看到 PIXCLK = PA6、HSYNC = PA4、VSYNC = PB7；位号对应有乱码。`笔记-引脚复用 §10.1` · 官方板
- ST 板上 LAN8742A 的接法：VDD1A、VDD2A、VDDIO 接 3.3 V；VDDCR 只接 470 pF 加 1 µF；25 MHz 晶振；nINT/REFCLKO 脚输出 50 MHz 给 PA1；RXER 脚经 10 kΩ 下拉、不接 MCU。`笔记-引脚复用 §6.1` `笔记-引脚复用 §2.4` · 官方板
- ST 板上 USB3320C 的接法：VDD3.3 接 3.3 V；VDDIO 经 P-MOSFET 接 3.3 V；两个 VDD1.8 脚（28、30）并在一起接 +1V8 网络（LD1117S18TR 产生，同时给音频等用）；24 MHz 晶振，REFSEL[2:0] 全拉到 VDDIO；PHY 的 CLKOUT（60 MHz）经 33 Ω 送 PA5。`笔记-引脚复用 §6.2` · 官方板
- MB1246 上 IP4856CX25 的方向控制脚 DIR_CMD、DIR_0、DIR_1_3 和 CLK_FB 接 H743 的 CDIR、D0DIR、D123DIR、CKIN；VCCA、VSUPPLY 接 3.3 V。`笔记-引脚复用 §6.3` · 官方板
- EVAL 上卡侧 VDD 是单独的 2.9 V。`笔记-引脚复用 §6.3` · 推断
- UM2198 表 68（RevE）里 H743I-EVAL 的引脚：RMII 用 PA1、PA2、PA7、PC1、PC4、PC5、PG11、PG12、PG13；SDIO1 十根，含 PB8 = SDIO_1_CKIN、PB9 = SDIO_1_CDIR、PC6 = D0DIR、PC7 = D123DIR；ULPI 十二根与 [STM32H743 的引脚功能（UFBGA176+25）](stm32h743-pins.md) 的 ULPI 一节相同；FDCAN1 PA11/PA12；USART1 PB14/PB15；QSPI_CLK PB2；MCO1 PA8；CAN 的 STB 用 PD3；SD 卡检测经 IO 扩展器。`UM2198 p.71–75`（表 68） `笔记-引脚复用 §10.1` `笔记-引脚复用 §5.1` · 原文
- F746G-DISCO、H735G-DK 用的 4.3 寸面板是 Rocktech RK043FN48H-CT672B。UM1907 Rev 8 表 15：换成 Kunjian HT043C，再换 GJX043A6-40DY，再换 GJX043A8-40DY；UM2488 Rev 10 表 19：换成 Rocktech RK043FN88H-CT661C；每次都写对固件有影响。`UM1907 表 15` `UM2488 表 19` `笔记-引脚复用 §6.5` · 原文

## 使用条款

- 读过的 6 份原理图 PDF（MB1246 两个变体、MB1332、MB1381、MB1520、MB1737）第 1 页都印着 OPEN PLATFORM LICENSE AGREEMENT，写 “The complete Open Platform License Agreement can be found on www.st.com/opla”、“The use of the Reference Material automatically implies the acceptance of the Agreement terms and conditions”。`笔记-ST原理图 §7.1` · 原文
- LICENSE 条款：“ST grants You the right to use, modify, copy and distribute the Reference Material for the purpose of evaluating, testing, and developing application boards based on ST products.” `OPLA` LICENSE · 原文
- RESTRICTIONS 条款：除另有允许外，Reference Material 不得出售、出租或另行分发；未经 ST 书面许可，不得用 ST 的名称、标志或商标为由 Reference Material 派生的产品背书或宣传。`OPLA` RESTRICTIONS · 原文
- OWNERSHIP：所有权仍归 ST，用户同意防止未经授权的复制。NO WARRANTY：按 “AS IS” 提供。LIMITATION OF LIABILITIES：ST 的责任上限是购买价。TERMINATION：违约时 ST 可终止，用户须销毁或归还全部副本。适用瑞士法，日内瓦法院管辖。`OPLA` · 原文
- 产品页（STM32H735G-DK、STM32H743I-EVAL、STM32H750B-DK、NUCLEO-H7S3L8）只有站点使用条款和销售条款的链接，没有单独的设计文件许可证。`ST板页` `笔记-ST原理图 §7.1` · 原文
- MB1520 等的产品页还提供 Altium 工程 ZIP（如 `mb1520_bdp.zip`、`mb1737-bdp.zip`）。`ST板页` `笔记-ST原理图 §7.1` · 原文
- AN4938、UM2198 末尾只有通用声明 “No license, express or implied, to any intellectual property right is granted by ST herein”，没有提 OPLA。`笔记-ST原理图 §7.2` · 原文

### 不一致

- H735G-DK 的封装：ST 产品页和 UM2679 §1（Features）写 UFBGA176+25 `ST板页` `UM2679 §1` · 同一份 UM2679 的 §6.1 写 TFBGA176+25 `UM2679 §6.1` · MCU 规格书和订货码（K = UFBGA 0.65 mm）都是 UFBGA176+25，封装代码 A0E7，没有 TFBGA176 `DS13312 p.276`（见 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)）
- TFBGA240+25 的 VCAP 电容：AN4938 表 8（参考设计的必需元件）是 2 个 2.2 µF `AN4938 p.35`，图 18 里三个 VCAP 球接同一个节点、节点上两颗 2.2 µF（C4、C5）`AN4938 图 18 p.36` `笔记-未核对 V09` · MB1246 布了 C18、C22、C30 三个 2.2 µF `MB1246 第 4 页`
- MB1520 的 MCU：原理图写 STM32H735IGK6 `MB1520 第 1 页` `笔记-ST原理图 §2` · 制造文件（C02 的贴片坐标）里 U6 写作 STM32H725IGK6U `MB1520 制造文件` `笔记-扇出 §3.2`

## 未核对

### 资料里没有（已搜过）

- OPLA 没有明说量产出售由此派生的板子，也没有明说公开发布自己重画的原理图算不算 “distribute the Reference Material”。`笔记-ST原理图 §7.2` `笔记-未核对 U17`
- UM2198、UM2488 都没写 QSPI Flash 的订货号。`笔记-QSPI §1`

### 还没核对

- 原理图里位号接到哪个引脚、哪个网络是从渲染图读的，文字层只核对了型号和数值。`笔记-ST原理图 §10` 第 12 条 `笔记-未核对 U07`
- 产品页的版本号和日期来自抓取摘要，没在 PDF 里再核。`笔记-ST原理图 §2`
- Altium 工程 ZIP 里有没有另外的许可证文件，没下载。`笔记-ST原理图 §10` 第 8 条 `笔记-未核对 U17`
- 官方板清单没穷举：只核了上面六块；H747I-EVAL、H757I-EVAL 的 SDRAM 没查。`笔记-未核对 U25` `笔记-32位SDRAM §4`
- STM32H745I-DISCO 与 H750B-DK 共用 MB1381：只是搜索摘要里 UM2488 的说法。`笔记-32位SDRAM §4`
- EVAL2 的板号与 MB1246 E-03 的关系。`笔记-32位SDRAM §4`
- UM1907 表 15 里 SDRAM 换件那一条在合并单元格里，属于哪一行修订不确定（在 F746NGH6-E01 附近）。`笔记-32位SDRAM §4`
- H743I-EVAL 现行贴的是两颗 512 Mbit 还是一颗 1 Gbit；BSP 和 ST 社区文章读的是 WebFetch 摘要。`笔记-QSPI §5`
- MB1246 第 3 页的 33 Ω 串阻没有逐根枚举，不能说所有 FMC 脚都有。`笔记-ST原理图 §5.1`
- MB1246 第 3 页直连、没有串阻的 NBL：笔记-ST原理图 §5.1 写 NBL0–NBL3（PE0、PE1、PI4、PI5），笔记-时序 §2.5 写 NBL0、NBL1。两份都是读低分辨率页面图。待对板文件。
- SDRAM、LAN8742A、USB3320C、IP4856 的料号只取自原理图，没对各自的规格书（见[稳压器和外设器件](power-and-peripheral-parts.md)）。`笔记-ST原理图 §10` 第 4 条
- UM2198 p.73 的 QSPI 引脚没看。`笔记-引脚复用 §10.2` 第 5 条
- MB1246 的 USB OTG HS/FS、RS232、ST-LINK 等页没读。`笔记-ST原理图 §10` 第 11 条
