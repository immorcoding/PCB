# 演示板（STM32H743 + SDRAM 一个字节通道，六层）：设计文件

<!-- 设计文件的写法（issue 64 的更正评论第 2 条、issue 63 的决议）：节固定为下面八节，不加节；只写“是什么、取多少、
出处”，出处是决定票的链接、手册页码或表号；理由留在决定票，过程、停点和审查留在阶段票的评论里，工具的验证记录在
TOOLS.md，未核对项和风险在 OPEN.md；引脚表、摆位、等长分组这类数据文件只写要点并指过去；第 8 节的表必填，由
project.spec_check 拿它和数据文件互相核对；全文约 200 行以内。 -->

状态：**模板，待用户批准**（2026-11-24 起草）。

## 1. 范围

> **工具链的试验件，不是可以参考的设计，不打样。** 新板从这里取的是文件的结构和格式，器件位置、线束、铜皮形状全部重做；布局和走线的范例是 `stm32h743_sdram/`。

| 项 | 取值 | 出处 |
|---|---|---|
| 目的 | 只写数据文件，从起工程建到收尾；改工具后当整板基准跑（`regress --board demo`） | Tools/ 整理第 5 阶段的计划（分支 `tools-consolidation`） |
| 电路 | 不求能工作：SDRAM 只接一个字节通道、四根地址线和一根 BA；控制线（RAS、CAS、WE、CKE、片选）不接 | 同上 |
| 器件 | 和 H743 板同型号 | `stm32h743_sdram/DESIGN.md` 第 2 节 |
| 已知偏差 | 见 `OPEN.md`（去耦距离、BOOT0） | |

交付时逐条报的判据：

| 验证什么 | 判据 |
|---|---|
| 从模板起工程（RUL-1） | `board.toml` 的 `template = "C-bga-065"`；规则金丝雀 OK，规则基准板 0 项不符 |
| 0.65 mm BGA 的扇出和背面去耦 | U1 的 22 个信号球和全部电源地球引出；只用第 7 节的例外；背面去耦距离按第 8 节 |
| 一个字节通道的等长和地址窗口 | 第 8 节的组内差、地址窗口、过孔数；DRC 的长度和等长规则 0 条报错；线形过 `track_shape` |
| 铜皮 | L2 整层地；L5 一块 `+3V3`，其余铺地；L1 一块局部铜皮；铜皮类未连接 0 |
| 收尾 | 丝印标注、板名、三个光学定位点；带原理图一致性的 DRC 只剩逐类说明过的丝印项 |

## 2. 器件

### 2.1 主芯片

| 位号 | 器件 | 型号 | 封装 | KiCad 库 |
|---|---|---|---|---|
| U1 | MCU | ST STM32H743IIK6 | UFBGA176+25，10 × 10 mm，0.65 mm 球距 | 符号 `MCU_ST_STM32H7:STM32H743IIKx`；封装 `UFBGA-201_10x10mm_Layout15x15_P0.65mm` |
| U2 | SDRAM | ISSI IS42S32800J-6BLI | 90 球 TF-BGA，8 × 13 mm，0.8 mm 球距 | 符号沿用 H743 板自画的；封装 `BGA-90_8.0x13.0mm_Layout2x3x15_P0.8mm`，焊盘 0.33 mm（`board.toml` 的 `[[footprints.derived]]`） |

出处：`stm32h743_sdram/DESIGN.md` 第 2.1 节（0.33 mm 焊盘同那里，`OPEN.md` U4）。

### 2.2 其余器件

| 位号 | 用途 | 取值 | 封装 |
|---|---|---|---|
| R1 | SDCLK 串阻，靠 U1 | 22 Ω | 0402 |
| Y1、C1、C2 | HSE 晶振和负载电容 | 25 MHz，晶振同 H743 板 Y201 | 3225 / 0402 |
| C3–C8 | BGA 背面去耦：U1 下 4 颗，U2 下 2 颗 | 100 nF | 0402 |
| C9 | `+3V3` 入口 | 4.7 µF | 0805 |
| C10、C11 | VCAP1（F13）、VCAP2（M10），U1 背面，焊盘压在 VCAP 球的过孔上 | 2.2 µF，ESR < 100 mΩ（DS12110 表 15），同 H743 板 C218、C219 | 0402 |
| TP1 | NRST 测试点 | `TestPoint:TestPoint_Pad_D1.0mm` | — |
| J1 | `+3V3` 供电排针 | 2 脚 2.54 mm | 1 × 2 通孔 |
| J2 | 调试串口 | 4 脚 2.54 mm | 1 × 4 通孔 |
| FID1–FID3 | 光学定位点 | `Fiducial:Fiducial_1mm_Mask2mm` | — |

没有稳压器、复位电路和别的外设。MCU 的接法：VDD、VDD33USB、VBAT、PDR_ON、VDDA、VREF+ 接 `+3V3`；VSS、VSSA、VREF- 接地；BOOT0 直接接地（`OPEN.md` U6）；NRST 只引到 TP1；片内 LDO，VCAP1、VCAP2 各接一颗 2.2 µF 到地，两球不互连；其余 IO 球标不连接。出处：DS12110；`stm32h743_sdram/DESIGN.md` 第 2 节（VCAP 两球不互连：用户 2026-11-21）。

### 2.3 引脚分配和换位

逐脚在 `pins.csv`（球号沿用 `stm32h743_sdram/pins.csv`，FMC 的复用固定）：

| `pins.csv` 的 group | 脚数 | 信号 |
|---|---|---|
| `SDRAM_DATA` | 9 | FMC_D0–D7、FMC_NBL0 |
| `SDRAM_ADDR` | 5 | FMC_A0–A3、FMC_BA0 |
| `SDRAM_CLK` | 1 | FMC_SDCLK，经 R1 后叫 FMC_SDCLK_R |
| `HSE` | 2 | G1 / H1 |
| `UART` | 2 | USART1 TX（R14）、RX（R15） |
| `AUX` | 3 | BOOT0（接地）、NRST（TP1）、PDR_ON（VDD） |

换位只在 SDRAM 一侧、字节内，表在 `swap.csv`。

### 2.4 连接器

| 位号 | 脚序 | 丝印 |
|---|---|---|
| J1 | 1 脚 `+3V3`（方焊盘）、2 脚 `GND` | `+3V3`、`GND` |
| J2 | 从左到右 GND、TX、RX、3V3；3V3 只作转接器的电平参考 | 按板子一侧标 `TX`、`RX`；1 脚方焊盘加丝印三角 |

位号放装配层；板名和日期印在下边。出处：`stm32h743_sdram/DESIGN.md` 第 10 节的接法。

## 3. 叠层和层用途

嘉立创 JLC06161H-3313E，板厚 1.6 mm（叠层真值在 `Tools/KiCadDesignTools/data/stackups/`）。层序同 H743 板（规格档 C 的起点）。

| 层 | 用途 | 参考面 |
|---|---|---|
| L1 | 信号：BGA 外两圈出线、晶振、全部器件；空处铺地 | L2 地 |
| L2 | 整层地，不走线、不切开 | — |
| L3 | 信号：SDRAM 八根数据线 | L2 地 |
| L4 | 信号：地址线、时钟的 SDRAM 一侧（R1 之后） | L5 电源 |
| L5 | 电源层：一块 `+3V3`，其余铺地 | — |
| L6 | 信号：背面去耦；空处铺地 | L5 |

双面贴：背面只放 BGA 下的 0402 去耦和 VCAP 电容。

## 4. 网络分类和电源铜皮

电源树：J1 `+3V3`（外部供电）→ C9 → `+3V3`（L5 的块）→ U1 的 VDD、U2 的 VDD / VDDQ。只有一条轨；`+3V3` 的测试点就是 J1 的脚。

| 网络 | 类别 | 画法 |
|---|---|---|
| `GND` | 铜皮类 | L2 整层；L5 除 `+3V3` 块以外铺地；L1、L6 空处铺地，BGA 规则区内不铺；地不走线，焊盘旁打过孔 |
| `+3V3` | 铜皮类 | L5 一块，盖住 U1、U2 和它们的背面去耦；J1 到 L5 的过孔之间是 L1 上一块局部铜皮 |
| `VCAP1`、`VCAP2` | 走线类，短而宽（PWR 网络类） | 球到过孔的狗骨线，电容焊盘压在过孔上，没有平面 |
| `HSE_IN`、`HSE_OUT` | 走线类（XTAL 网络类） | 第 6 节 |
| 其余 | 走线类 | |

铜皮外形在 `copper.sketch`（PWR-3、PWR-7；不跑自动分割，PWR-4），块间缝和最小铜宽见第 8 节。

## 5. 摆位和板框

坐标在 `place.toml`。

| 项 | 取值 | 出处 |
|---|---|---|
| 板框 | 40 × 30 mm，横放，R1 圆角；不放安装孔 | 演示板起草（2026-11-24） |
| U1 | 不转（A1 在左上），中心 (14, 14) | 方向同 `stm32h743_sdram/DESIGN.md` 第 8.1 节 |
| U2 | U1 东边，中心 (29, 16)，转 180°，比 U1 低 2 mm，封装间距 6 mm | 东边同 H743 板第 8.1 节；转向和高差：建板 H4b（2026-11-24） |
| Y1、C1、C2 | 紧挨 U1 西边的 G1 / H1 | 演示板起草 |
| R1 | 靠 U1 东边，转 90° | 演示板起草 |
| J1 | 左边 | 演示板起草 |
| J2 | 下边，U1 东南角下面 | 建板 H4b |
| FID1–FID3 | 顶面三个角（FID3 左下），禁布圈边离板边 ≥ 3.35 mm | 嘉立创；FID3 的角：建板 H4b |
| 板名和日期 | 下边，U2 下面 | 建板 H4b |

## 6. 等长分组

规则在 `demo_board.kicad_dru`（字节通道 `sdram_lane0`、过孔数 `sdram_via_max`、每根长度 `sdram_len_max`），地址窗口在 `length_groups.json`（`sdram_addr_window`）；容差的数值在第 8 节。

| 总线 | 分组和基准 | 最大长度 | 蛇形 | 层 |
|---|---|---|---|---|
| SDRAM 数据（FMC_D0–D7 + FMC_NBL0，9 根） | 一个字节通道，组内互相比 | 每根 30 mm | 画 | D0–D7 球旁下 L3、到 SDRAM 球旁上 L1，每根 2 个过孔；NBL0 全程 L1 |
| SDRAM 地址（FMC_A0–A3、FMC_BA0，5 根） | 每根对时钟（FMC_SDCLK + FMC_SDCLK_R 相加） | 每根 30 mm | 不画 | A0–A3 在 U1 西边下 L4；BA0 全程 L1 |
| 时钟（FMC_SDCLK、FMC_SDCLK_R） | 地址组的基准 | 每根 30 mm | 不画 | MCU 一侧 L1 到 R1，R1 旁下 L4 |
| 调试串口 | 不做等长 | — | 不画 | |
| 晶振（HSE_IN、HSE_OUT） | 不做等长 | 球到晶振焊盘每根 7 mm | 不画 | 0.254 mm（XTAL 网络类，U1 的规则区内也是），只走 L1，不打过孔，下面 L2 完整 |

长度口径：焊盘到焊盘的走线长度，加过孔实际穿过的层间高度。出处：`stm32h743_sdram/DESIGN.md` 第 9 节；RTE-5、RTE-7、RTE-14。

## 7. 规则例外

规格档 C（`docs/rule-profiles/C-bga-065.md`）；规则文件从 `templates/C-bga-065/C-bga-065.kicad_dru` 起，加第 6 节的线组规则。例外沿用 H743 板批准过的（用户 2026-11-16），本板待用户再批（RUL-5）：

| 例外 | 取值 |
|---|---|
| 区内线宽和间距 | 0.09 / 0.09 mm；区外 0.1016 / 0.127 mm |
| 区内过孔 | 0.30 / 0.15 mm；区外 0.45 / 0.2 mm 起 |
| 规则区 | `BGA_MCU`、`BGA_SDRAM`：封装外形每边外扩 1 mm，所有层 |
| 盘中孔 | 只允许区内背面去耦电容的焊盘压住球间位的过孔；球焊盘上不打孔 |
| BGA 焊盘阻焊扩展 | 0 |

## 8. 本板取值

规格档“布局和走线的取值”表的每一项，用不到的写“不适用”，不能空着；一项分几组时拆成“项目：组名”几行。“数据源”是工具读的那份数据（格式见 `Tools/KiCadDesignTools/project/spec_check.py`），哪一边为准见 `templates/C-bga-065/README.md`。

| 项目 | 本板取值 | 数据源 | 出处 |
|---|---|---|---|
| 信号层数 | 4 个信号层：信号 / 地 / 信号 / 信号 / 电源 / 信号 | `board.toml:layers.roles` | PROC-8；第 3 节 |
| 小去耦到电源球的距离上限 | 2.5 mm | `board.toml:layout.decap_limit` | LAY-2 |
| BGA 背面去耦的封装 | 0402 | — | LAY-5 |
| 蛇形腿中心距：数据 | 0.3 mm（3H），半径取一半 | `routes_sdram.py:TUNING.pitch.default` | RTE-7 |
| 蛇形腿中心距：时钟 | 0.5 mm（5H），半径取一半 | `routes_sdram.py:TUNING.pitch.FMC_SDCLK` | RTE-7 |
| 蛇形起始摆幅 | 0.5 mm | `routes_sdram.py:TUNING.amp` | RTE-7 |
| 蛇形块两头的直线 | 0.7 mm | `routes_sdram.py:TUNING.keep` | RTE-2 |
| 数据线组内等长：字节通道 0 | FMC_D0–D7 + FMC_NBL0 共 9 根，组内最长减最短不超过 1.27 mm（50 mil） | `kicad_dru:sdram_lane0.skew.max` | RTE-14；规则 `sdram_lane0` |
| 地址命令对时钟 | FMC_A0–A3、FMC_BA0 每根对时钟（FMC_SDCLK + FMC_SDCLK_R，串阻两侧相加）±10 mm | `length_groups.json:groups[rule=sdram_addr_window].lo`；`length_groups.json:groups[rule=sdram_addr_window].hi`；`routes_sdram.py:TUNING.groups.addr.hi` | RTE-14；不画蛇形 |
| 过孔数上限：哪些线 | FMC_D0–D7、FMC_NBL0、FMC_SDCLK、FMC_SDCLK_R | — | RTE-5；规则 `sdram_via_max` 的条件 |
| 过孔数上限：个数 | 每根 3 个 | `kicad_dru:sdram_via_max.via_count.max`；`routes_sdram.py:VIA_LIMIT` | RTE-5 |
| 电源层块间的缝 | 0.5 mm（L5 的 `+3V3` 块到 L5 的地） | `copper.sketch:gap` | PWR-8 |
| 外层铺铜最小铜宽 | 0.3 mm（L1、L6 的铺地）；局部铜皮 0.2 mm | `copper.sketch:L1_GND.minwidth`；`copper.sketch:minwidth` | PWR-5 |
| 平面上过孔避让连成的槽 | 不设长度上限，只报数 | — | RTE-5；用户 2026-11-23 |
| 铺地里不带焊盘的小片，面积阈值 | 2.0 mm²；带地焊盘且有过孔的小片保留 | `board.toml:finish.pour.island_min` | FIN-4、PWR-5；沿用 H743 板的值 |
| 算作大电容的封装门槛（旁边要留一个过孔的位置） | 0805 | `board.toml:layout.big_cap_min` | LAY-4 |
