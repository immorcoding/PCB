# 32 位 BGA 封装的 SDR SDRAM

3.3 V、32 位数据宽度、90 球 BGA 封装的 SDR SDRAM：各家共用的球图、封装尺寸、各家型号（组织、速度档、电压、温度、状态、IBIS）、KiCad 库里有什么。AC 时序参数和由它算出的余量在[并行总线的时序余量和等长容差](bus-timing.md)；ST 官方板用的是哪一颗在 [ST 官方参考板](st-reference-boards.md)；MCU 一侧 FMC 的引脚在 [STM32H7 UFBGA176+25](stm32h7-ufbga176.md)。整理于 2026-11-30。

可信度在本页的意思：**原文** = 颗粒厂（Micron、ISSI、Alliance、Winbond）自己的文档和网页；**他厂** = 经销商页面和 KiCad 库（库的内容是库作者写的，用脚本读本机库文件，读法见资料表）。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| MT48-128 | Micron 128 Mb x32 SDR SDRAM 数据手册（MT48LC4M32B2，文档号 09005aef80872800） | Rev. V 03/16 | 图号、页码（p.1 选项和速度，p.10 球图，p.13 封装图） | 第三方镜像（datasheet.chipsmall.com），页眉是 Micron；球图从渲染图目视转录 |
| MT48-256 | Micron 256 Mb x32 SDR SDRAM 数据手册（MT48LC8M32B2） | Rev. B 10/04 | 页码（p.5 球图） | 第三方镜像（datasheet.sic-components.com）；球图目视比对，没有脚本比对 |
| Micron 网页 | micron.com 的 obsolete part detail 页（MT48LC4M32B2B5-6A-L 等）和 SDRAM 有源目录页 | 2026-11-15 读取 | 页面名 | B5-6A-L 页只读到页面标题和面包屑，规格和文档区是 JS 渲染，没加载出来；F5-6A-L、MT48LC8M32B2TG-7-IT-F 只在搜索结果里见到标题；有源目录页打开时表格是空的 |
| IS42S32800J | ISSI IS42S32800J / IS45S32800J 数据手册，60 页 | Rev. C，2025-02-25 | 页码（p.4 球图，p.58 订货表，p.59 封装图） | 本机缓存副本，来源 URL 没有记录，页眉是 ISSI；官方地址 issi.com 有反爬，没有从官网取到；球图文字层用脚本解析后逐球比对；封装图小字表分辨率有限 |
| IS42S32400F | ISSI IS42S32400F 数据手册，60 页 | 2024-06 | 页码（p.4 球图） | 同上 |
| ISSI 网页 | issi.com 的 SDR SDRAM 产品页、IBIS 文件 `42s16160j-83200j-32800j_b.ibs`、`42s16320f-86400f-32160f_b.ibs` | 2026-11-15 | 页面名、文件名 | 只见到搜索摘要，页面和文件都没打开 |
| AS4C8M32SA | Alliance Memory AS4C8M32SA 数据手册 | Rev 1.0，2016-11 | 图号（Figure 1） | Alliance 官网 PDF；文字层脚本解析 |
| AS4C4M32S | Alliance Memory AS4C4M32S（TFBGA）数据手册，文件头标 Advanced | Rev 3.0，2014-05 | 图号（Figure 1） | 同上 |
| AS4C16M32SB | Alliance Memory AS4C16M32SB 数据手册 | Rev 1.0，2023-02 | 图号（Figure 1） | 同上 |
| Alliance 网页 | alliancememory.com 的 Synchronous DRAMs 目录页、EOL 页、LPSDR 页、各型号页；IBIS 文件 `AS4C8M32SA-6BIN_Ibis_I.ibs`、AS4C4M32S-6BIN 的 IBIS | 2026-11-15 读取 | 页面名、文件名 | 网页原文；IBIS 下载后只读了文件头；EOL 页上的 PCN 内容没读 |
| W9812G2KB | Winbond W9812G2KB 数据手册，43 页 | Rev A01，2017-02-23 | 小节、页码 | Winbond 官网 PDF；文字层乱序，球图目视比对 |
| Winbond 手册 | Winbond《2026 Customized Memory Solution》产品手册 | 2026 | 手册页码（= PDF 页码 − 4） | Winbond 官网 PDF |
| KiCad 库 | KiCad 10.0.8 本机库：`symbols/Memory_RAM.kicad_sym`、`footprints/Package_BGA.pretty/BGA-90_8.0x13.0mm_Layout2x3x15_P0.8mm.kicad_mod` | 10.0.8 | 文件名 | 脚本解析库文件；符号目录按关键字搜索 |
| 笔记-32位SDRAM | `research/sdram-32bit-bga@f9ba446:docs/research/sdram-32bit-bga.md` | 2026-11-15 | 小节号 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号（U01 等） | 逐字 |

## 共用球图

- 3.3 V、32 位、BGA 的 SDR SDRAM 用同一张球图：90 球，8 × 13 mm，球距 0.8 mm；每行 6 球，在第 1、2、3 列和第 7、8、9 列，第 4–6 列没有球；共 15 行 A–R，跳过 I、O、Q。`MT48-128 图 3` `IS42S32800J p.4` `AS4C8M32SA 图 1` · 原文
- 以 Micron 128 Mb 的球图为基准，ISSI IS42S32800J、IS42S32400F 和 Alliance AS4C8M32SA、AS4C4M32S、AS4C16M32SB 的球图用脚本逐球比对：除 AS4C16M32SB 的 H3 外全部一致。`笔记-32位SDRAM §2` `笔记-32位SDRAM §3.2` `笔记-32位SDRAM §3.3` · 原文
- Micron 256 Mb（MT48LC8M32B2）和 Winbond W9812G2KB 的球图与上述目视一致，没有脚本比对（Winbond 文字层乱序）。`MT48-256 p.5` `W9812G2KB`（出处未写页码） · 原文
- H3：128 Mb、256 Mb 上是 NC，512 Mb（AS4C16M32SB）上是 A12；其余球不变。`AS4C16M32SB 图 1` `笔记-32位SDRAM §2` · 原文
- ISSI 512 Mb（IS42S32160F）的 H3 也是 A12：没读到它的数据手册。依据：同容量的 AS4C16M32SB 球图 `AS4C16M32SB 图 1`，以及 ST 一块官方板的符号把 H3 画成 A12（见 [ST 官方参考板](st-reference-boards.md)）。· 推断
- K2 在 Micron 128 Mb 球图上标 NU，说明是 “No connect: These pins should be left unconnected”；ISSI、Alliance、Winbond 标 NC。`MT48-128 图 3` `笔记-32位SDRAM §2` · 原文
- 中间带 F–K 行是地址、命令和时钟（以及四个 DQM）：`MT48-128 图 3` `笔记-32位SDRAM §2` · 原文
  - F 行：F2 DQM3、F3 A3、F7 A2、F8 DQM2（F1 VSS、F9 VDD）
  - G 行：G1 A4、G2 A5、G3 A6、G7 A10、G8 A0、G9 A1
  - H 行：H1 A7、H2 A8、H3 NC（512 Mb 为 A12）、H7 NC、H8 BA1、H9 A11
  - J 行：J1 CLK、J2 CKE、J3 A9、J7 BA0、J8 CS#、J9 RAS#
  - K 行：K1 DQM1、K2 NC、K3 NC、K7 CAS#、K8 WE#、K9 DQM0
- 四个字节各占一个角：DQ0–7 在右下（L–R 行，7–9 列），DQ8–15 在左下（L–R 行，1–3 列），DQ16–23 在右上（A–E 行，7–9 列），DQ24–31 在左上（A–E 行，1–3 列）；逐球位置见笔记-32位SDRAM §2 的表。`MT48-128 图 3` `笔记-32位SDRAM §2` · 原文
- 电源球：VDD A7、F9、L7、R7；VSS A3、F1、L3、R3；VDDQ B2、B7、C9、D9、E1、L1、M9、N9、P2、P7；VSSQ B3、B8、C1、D1、E9、L9、M1、N1、P3、P8。`MT48-128 图 3` `笔记-32位SDRAM §2` · 原文
- 球数：DQ 32、DQM 4、A0–A11 12、BA 2、CLK/CKE/CS#/RAS#/CAS#/WE# 6、VDD 4、VSS 4、VDDQ 10、VSSQ 10、NC 6（E3、E7、H3、H7、K2、K3），合计 90。`笔记-32位SDRAM §2` · 原文

## 封装尺寸

各家的封装图（都是原文）：

| 厂家 | 名称 | 本体 | 厚度 | 球径 | 推荐 PCB 焊盘 |
|---|---|---|---|---|---|
| Micron | 90 球 VFBGA | 8 × 13 mm，球阵 6.40 × 11.20 mm `MT48-128 图 5` | ≤ 1.00 mm `MT48-128 图 5` | 0.45 mm（回流前 0.42，对应 0.40 的 SMD 球焊盘）`MT48-128 图 5` | 0.33 ± 0.025 mm，相邻焊盘间空隙 0.47 mm（算：0.8 − 0.33）`MT48-128 图 5` |
| ISSI | 90 球 TF-BGA，参考 JEDEC MO-207 | 8.00 × 13.00 mm `IS42S32800J p.59` | ≤ 1.20 mm `IS42S32800J p.59` | 0.40 / 0.45 / 0.50（最小 / 标称 / 最大）`IS42S32800J p.59` | 没给 `IS42S32800J p.59` |
| Alliance | 90 球 FBGA / TFBGA | 8 × 13 mm `AS4C8M32SA`（出处未写页码） | ≤ 1.2 mm `AS4C8M32SA`（出处未写页码） | — | 没给 |
| Winbond | TFBGA 90 | 8 × 13 mm `W9812G2KB`（出处未写页码） | — | — | 没给 |

## 各家型号

各型号的事实（都是原文；状态一列见各家小节的说明）：

| 型号 | 容量、组织 | 速度档 | 电压 | 封装 | 温度 | 状态 |
|---|---|---|---|---|---|---|
| Micron MT48LC4M32B2（B5 = 90 球 VFBGA 无铅，F5 = 含铅；P、TG 为 86 脚 TSOP II） | 128 Mb，4M × 32 | -6A/-6 167 MHz，-7 143 MHz `MT48-128 p.1` | 3.3 V ± 0.3 V，LVTTL `MT48-128 p.1` | 90 球 VFBGA 8 × 13 | 有 -IT、-AIT 变体，范围笔记没记 | 列在 “SDRAM obsolete / Obsolete part catalogs” `Micron 网页` |
| Micron MT48LC8M32B2（B5/F5） | 256 Mb，8M × 32 | PC100 `MT48-256`（出处未写页码） | 3.3 V ± 0.3 V | 90 球 FBGA 8 × 13 | — | 只见到 TSOP 变体 TG-7-IT-F 在 obsolete 目录；B5/F5 没看到 `Micron 网页` |
| Micron MT48LC2M32B2（B5） | 64 Mb | — | — | 90 球 | — | obsolete 目录有 B5-6A-J 等（搜索摘要）`Micron 网页` |
| ISSI IS42S32800J（-6BL、-6BLI、-7BL、-7BLI、-75EBLI；车规 IS45S32800J-…BLA1/A2） | 256 Mb，8M × 32 | -6 166 MHz（CL3），-7 143 MHz（CL3），-75E 133 MHz（CL2）；CL2 时 -6/-7 为 100 MHz `IS42S32800J p.58` | 3.3 V（3.0–3.6 V），LVTTL | 90 球 TF-BGA 8 × 13 | 见下 | 产品页 Prod，带 Long-Term Support（搜索摘要）`ISSI 网页` |
| ISSI IS42S32400F（-6BL、-6BLI、-7BL、-7BLI）、IS42S32400J | 128 Mb，4M × 32 | -6 166、-7 143、-75E 133 MHz `IS42S32400F`（出处未写页码） | 3.3 V | 同上 | 同上 | F 的数据手册 2024-06；J 的数据手册没找到 |
| ISSI IS42S32160F（-6BL、-6BLI、-7BLI） | 512 Mb，16M × 32 | 166 / 143 / 133 MHz | — | 90 球 TF-BGA | — | 产品页 Prod（搜索摘要）`ISSI 网页` |
| Alliance AS4C8M32SA（-6BIN、-7BIN、-7BCN） | 256 Mb，8M × 32 | 166 / 143 MHz `AS4C8M32SA` | 3.3 V ± 0.3 V，LVTTL | 90 球 TFBGA 8 × 13 × 1.2 | 目录页列商业级和工业级 `笔记-未核对 U10` | 在 Synchronous DRAMs 目录，不在 EOL 页 `Alliance 网页` |
| Alliance AS4C4M32S（-6BIN、-7BCN） | 128 Mb，4M × 32 | 166 / 143 MHz `AS4C4M32S` | 3.3 V | 90 球 TFBGA 8 × 13 × 1.2 | — | 同上；它的 86 脚 TSOP 变体已 EOL（PCN-31072015）`Alliance 网页` |
| Alliance AS4C16M32SB（-6BCN、-6BIN） | 512 Mb，16M × 32 | 只有 166 MHz，只支持 CL3 `AS4C16M32SB` | 3.3 V | 90 球 FBGA 8 × 13 × 1.2 | — | 同上 `Alliance 网页` |
| Winbond W9812G2KB（-6、-6I） | 128 Mb，4M × 32（双芯片） | 166 MHz（CL3）`W9812G2KB` | 3.3 V ± 0.3 V | TFBGA 90，8 × 13 | -6 为 0 到 70 °C，-6I 为 −40 到 85 °C `W9812G2KB` | 2026 产品手册 Mass Production 一栏打勾 `Winbond 手册 p.36–37` |
| Winbond W9864G2JB（-6、-7、-6I、-7I） | 64 Mb | 166 / 143 MHz | — | TFBGA 90，8 × 13 | — | 同一张表里 Mass Production 一栏是 `*`，手册没有解释 `*` `Winbond 手册 p.36–37` |

### Micron

- MT48LC4M32B2 的各变体（B5-6A-L、F5-6A-L、P-6A-L、B5-6A-IT-L、B5-6A-AIT-L 等）在 micron.com 的 `/products/obsolete/obsolete-sdram/part-catalog/part-detail/` 路径下，页面标题 “Obsolete part detail”，面包屑 “SDRAM obsolete > Obsolete part catalogs”。`Micron 网页` · 原文
- Micron 没有在产的 x32 SDR BGA：查到的 x32 BGA 型号都在 obsolete 目录里；有源目录页打开时是空表，不是看到的清单。依据：`Micron 网页`。· 推断

### ISSI

- 订货后缀：`-6` = 166 MHz，`-7` = 143 MHz，`-75E` = 133 MHz；`B` = 90 球 BGA，`L` = 无铅（SnAgCu 球）；`I` = 工业级 −40 到 +85 °C，不带 `I` = 商业级 0 到 +70 °C；`A1` = 车规 −40 到 +85 °C，`A2` = 车规 −40 到 +105 °C。`IS42S32800J p.58` · 原文
- IS42S32800J 刷新 4096 次 / 64 ms。`笔记-32位SDRAM §3.2` · 原文
- 官网有 BGA 的 IBIS 文件 `42s16160j-83200j-32800j_b.ibs`（IS42S32800J）和 `42s16320f-86400f-32160f_b.ibs`（IS42S32160F），文件没打开。`ISSI 网页` · 原文

### Alliance Memory

- Alliance 的产品页不写生命周期状态；“有源”的意思只是型号列在 Synchronous DRAMs 目录里、不在 EOL 页上。依据：`Alliance 网页`。· 推断
- 型号名容易混：AS4C4M32S 是 90 球 TFBGA，AS4C4M32SA 是 TSOP；AS4C8M32S 是 TSOP，AS4C8M32SA 才是 90 球 TFBGA。`Alliance 网页`（Synchronous DRAMs 目录） · 原文
- EOL 页列有 AS4C8M32S-7BCN / -6BIN（TFBGA）的 PCN，文件名 “…AS4C8M32S-6BIN-7BCN-to-AS4C8M32SA-6_7BIN-6_7BCN-with-comparisons.pdf”。`Alliance 网页`（EOL 页） · 原文
- AS4C8M32MSB、AS4C16M32MSA 是 1.7–1.95 V 的移动版 SDR。`Alliance 网页`（LPSDR 页） · 原文
- AS4C16M32SB 刷新 8192 次 / 64 ms。`AS4C16M32SB`（出处未写页码） · 原文
- IBIS：AS4C8M32SA-6BIN 有，文件头 IBIS 5.0、`[Source] Alliance Memory,Inc.`、2017-02-23；-7BCN 也有，-7BIN 没有。AS4C4M32S-6BIN 有（文件头 2016-06-28），-7BCN 有链接。AS4C16M32SB 页面标了 IBIS 链接，目标地址没取到。`Alliance 网页` · 原文

### Winbond

- W9812G2KB 是双芯片封装：“Dual-Die-Package (DDP), two pieces of 64M bits chip sealed in one package”；两颗 4M × 16 的 64 Mb 芯片，一颗接 DQ0–15，一颗接 DQ16–31，地址和命令线并联；IDD、输出摆率、球电容和单颗不同。`W9812G2KB`（出处未写页码） · 原文
- Winbond 2026 产品手册的 SDRAM 表里，256 Mb 只有 x16 的 W9825G6，没有 x32 的 256 Mb。`Winbond 手册 p.36–37` · 原文

## KiCad 库

- 符号库没有 32 位 SDR SDRAM：按 IS42S32、MT48LC4M32、MT48LC8M32、AS4C4M32、AS4C8M32、AS4C16M32、W9812G2、W9825G2 搜整个符号目录，没有结果。`KiCad 库` · 他厂
- 库里的 SDR SDRAM 符号都是 16 位或 8 位：MT48LC16M16A2、MT48LC32M8A2、MT48LC64M4A2、AS4C4M16SA、IS42S16400J、W9812G6KH；32 位宽的只有 LPDDR4/4X（BGA-200）。`KiCad 库` · 他厂
- 封装 `Package_BGA:BGA-90_8.0x13.0mm_Layout2x3x15_P0.8mm` 存在，描述写 “BGA-90, http://www.issi.com/WW/pdf/42-45S32800J.pdf”。`KiCad 库` · 他厂
- 该封装 90 个圆形焊盘，名称为 A–R（跳过 I、O、Q）× {1, 2, 3, 7, 8, 9}；x 坐标 ±1.6、±2.4、±3.2，15 个不同的 y，A1 在 (−3.2, −5.6)；焊盘直径 0.4 mm，相邻焊盘间空隙 0.40 mm（算：0.8 − 0.4）。`KiCad 库` · 他厂
- 球阵 6.4 × 11.2 mm，与 Micron 封装图的球阵一致。`KiCad 库` `MT48-128 图 5` · 他厂

## 未核对

### 资料里没有（已搜过）

- ISSI、Alliance、Winbond 的数据手册都没给推荐 PCB 焊盘；只有 Micron 给了 0.33 mm。
- Micron SDR x32 的 IBIS：没找到。Winbond W9812G2KB 的 IBIS：没找到。
- Micron 官网上 x32 SDR 的在产清单：有源目录页打开是空表；MT48LC4M32B2 的停产日期和替代型号：obsolete 页的规格区没加载出来。
- ISSI IS42S32400J 的数据手册：没找到（ISSI 文件里只有 F）。
- W9812G2KB Rev A01 之后的新版：没找到。

### 还没核对

- ISSI 的数据手册副本来源 URL 没有记录，不是从 issi.com 取的；90 球球名表还没逐球对 ISSI 官网原文，KiCad 里也没有符号可对。`笔记-未核对 U04`
- ISSI 产品页的 Prod、Long-Term Support 只来自搜索摘要；IS42S32800J-6BLI 在 issi.com 上的状态待对原文。`笔记-未核对 U10`
- ISSI IS42S32800J 的 IBIS 文件内容（打不开）；Alliance AS4C16M32SB 的 IBIS（没取到地址）。
- ISSI IS42S32160F 的数据手册和球图没取到，它的 H3 = A12 是推断。`笔记-未核对 U04`
- ISSI 封装图的球径是从封装图小字表读的，分辨率有限。
- Micron 数据手册读的是镜像（128 Mb Rev. V 03/16，256 Mb Rev. B 10/04），官网当前版本没读到。
- Winbond W9825G2JB（256 Mb x32）在经销商页面上标停产，不是一手来源（他厂）；W9864G2JB 的 `*` 含义。
- Alliance AS4C8M32SA 的商业级、工业级各对应哪个后缀，目录页没列带 -6BIN 后缀的完整料号。`笔记-未核对 U10`
- Alliance EOL 页上那份 PCN 的内容没读。
