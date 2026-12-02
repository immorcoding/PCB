# QSPI NOR Flash（WSON-8 / 8 × 6 mm）

3 V、128 Mbit、单颗四线（Quad SPI）NOR Flash 的 WSON-8 封装型号：Micron、Winbond、Macronix 三家的器件事实、订货号规则、状态、8 × 6 和 6 × 5 两种 WSON-8 的尺寸和焊盘兼容、规格书里的设计要求、KiCad 库里有什么；ISSI 只有摘要。Flash 的 AC 时序和由它算出的余量在[并行总线的时序余量和等长容差](bus-timing.md)；ST 官方板用哪一颗 Flash、MCU 的 QUADSPI 引脚在 [ST 的 H7 官方板](st-reference-boards.md) 和 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)。整理于 2026-11-30。

本页的原文指 Flash 厂家（Micron、Winbond、Macronix、ISSI）自己的文档和网页。页码一律是 PDF 页码。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| MT25QL | Micron MT25QL128ABA 规格书，93 页 | Rev. K 04/19 | PDF 页码（页脚页码比它小 0–1） | 第三方镜像（LCSC，`atta.szlcsc.com`），页眉是 Micron；不是官网下载，未必最新；订货号、引脚、两种 W-PDFN 封装图、VCC、时钟读过原文 |
| W25Q-D | Winbond W25Q128JV-DTR 规格书（文件名 `RevD 12232024`） | Rev D，2025-02-04 | PDF 页码（页脚 = PDF − 1） | winbond.com 下载；封装图看了图 |
| W25Q-I | Winbond W25Q128JV 规格书 | Rev I，2021-08-23 | PDF 页码 | winbond.com 下载 |
| MX25 | Macronix MX25L12833F 规格书，91 页 | Rev 1.1，2026-09-01 | PDF 页码 | mxic.com.tw 下载；图都看了 |
| 零件页 | Micron、Winbond、Macronix 官网零件页（MT25QL128ABA1EW7-0SIT、W25Q128JV、MX25L12833F） | 2026-11-16 读取 | 页面名 | 静态页能下载，状态和规格是 JS 加载，没读到；Micron 页背后的数据接口没取 |
| PCN36228 | Micron PCN 36228（停产通知） | 2026-01-30 | — | 打不开（mouser.com 超时，digikey 路径 404），只有搜索摘要 |
| ISSI 网页 | issi.com 的 IS25LP128F 规格书 | — | — | 有反爬，没有绕过，没读到 |
| 经销商 | DigiKey、Microchip USA、Avaq 等经销商页面；一份非 ISSI 官方的 IS25LP128F 规格书 PDF（标 Rev.A7 2022-02-20） | 2026-11-16 | 页面名 | 搜索摘要 |
| KiCad 库 | KiCad 10.0.8 本机库：`symbols/Memory_Flash.kicad_sym`、`footprints/Package_SON.pretty`、`footprints/Package_DFN_QFN.pretty` | 10.0.8 | 符号名、封装名 | 内联 Python 解析库文件 |
| 笔记-QSPI | `research/qspi-flash@a9c69ff:docs/research/qspi-flash.md` | 2026-11-16 | 小节号 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号（U01、V13 等） | 逐字；§3 的 V01–V14 是对原文核过的条目 |

## 三家器件对比

三家都按 8 × 6 mm 的订货号列，都是原文：

| 项 | Micron MT25QL128ABA1EW9-0SIT | Winbond W25Q128JVEIQ | Macronix MX25L12833FZ2I-10G |
|---|---|---|---|
| 容量 | 128 Mbit `MT25QL p.2` | 128 Mbit `W25Q-D`（出处未写页码） | 128 Mbit `MX25 p.4` |
| 封装 | W-PDFN-8 8 × 6（Micron 又叫 MLP8），代码 W9 `MT25QL p.2` `MT25QL p.21` | WSON-8 8 × 6，封装代码 E `W25Q-I p.75–76` `W25Q-D p.97` | 8-land WSON 8 × 6，后缀 Z2 `MX25 p.84–85` `MX25 p.89` |
| 电压 | 2.7–3.6 V `MT25QL p.81 表 39` | 2.7–3.6 V `W25Q-D p.86 表 9.2` | 2.7–3.6 V 单电源 `MX25 p.4` |
| 最高时钟 | STR 133 MHz（所有命令），DTR 90 MHz `MT25QL p.1` `MT25QL p.85 表 44` | 133 MHz（3.0–3.6 V），104 MHz（2.7–3.0 V）；DTR 66 MHz（3.0–3.6 V）、52 MHz（2.7–3.0 V）；03h 读命令 50 MHz `W25Q-D p.86 表 9.2` `W25Q-D p.91 表 9.6` | 封面写所有协议最高 133 MHz `MX25 p.4`；Quad IO 读的分档见下面 Macronix 一节 |
| JEDEC ID | 厂商 20h，型号 BAh（3 V），容量 18h `笔记-QSPI §2` | IQ：EF 40 18；IM：EF 70 18 `W25Q-I p.22` | 笔记没读 |
| 散热焊盘（EP） | 3.4 × 4.3 mm，内部接 VSS `MT25QL p.12–13` `MT25QL p.21` | 3.40 × 4.30 mm，不接内部信号 `W25Q-D p.97` | 4.70 × 4.60 mm `MX25 p.89` |
| 温度 | `IT` = −40 到 +85 °C `MT25QL p.2` | `I` = −40 到 +85 °C `W25Q-I p.75–76` | `I` = −40 到 +85 °C `MX25 p.84–85` |
| 6 × 5 的同款 | MT25QL128ABA1EW7-0SIT `MT25QL p.2` | W25Q128JVPIQ `W25Q-I p.75–76` | MX25L12833FZNI-10G `MX25 p.84–85` |

## 订货号和各颗的要点

### Micron MT25QL128ABA

- 订货号 `MT 25Q L 128 A BA 1 E W9 - 0 S IT`：`L` = 2.7–3.6 V，`128` = 128 Mbit，`A` = 1 个 die / 1 个 S#，`BA` = 第 2 代 Rev A，`1` = 第 7 脚是 HOLD#（`3` = RESET#，`8` = 两者都有，8 脚封装没有 `8`），`E` = 64 KB 扇区，`W9` = 8 脚 W-PDFN 8 × 6，`0` = 标准安全，`S` = 标准，`IT` = −40 到 +85 °C。`MT25QL p.2` · 原文
- 引脚：1 S#、2 DQ1、3 W#/DQ2、4 VSS、5 DQ0、6 C、7 DQ3/HOLD#、8 VCC。`MT25QL p.12–13` · 原文

### Winbond W25Q128JV

- 订货号 `W25Q128JV` + `E`（WSON-8 8 × 6）+ `I`（−40 到 +85 °C）+ `Q`；`Q` = QE 位在状态寄存器 2 里固定为 1，与 FV 系列向后兼容；`M` = QE = 0（可编程），用新的器件 ID，对应 2025 年的 Rev D（W25Q128JV-DTR）。`W25Q-I p.75–76` · 原文
- QE = 1 时第 3、7 脚是 IO2、IO3，/HOLD 功能关闭。`W25Q-I p.17` · 原文
- 引脚：1 /CS、2 DO(IO1)、3 /WP(IO2)、4 GND、5 DI(IO0)、6 CLK、7 /HOLD 或 /RESET(IO3)、8 VCC。`W25Q-D p.7` · 原文
- `IQ` 只出现在 2021 年的 Rev I 订货表里；2025 年 Rev D 的订货表只列 `IM` / `JM`，§11.1 的订货表列有 `W25Q128JVEIM`，表上写具体供货请联系 Winbond。`W25Q-I p.75–76` `W25Q-D §11.1` `笔记-未核对 U11` · 原文
- Rev D §11.1 的有效料号表里，WSON-8 8 × 6（E）只列 `W25Q128JVEJM`、`W25Q128JVEIM`，没有 `…IQ`。`W25Q-D p.102`（页脚 101） `笔记-未核对 V13` · 原文

### Macronix MX25L12833F

- 订货号 `MX 25 L 12833F Z2 I 10 G`：`L` = 3 V，`Z2` = 8 脚 WSON 8 × 6，`ZN` = 8 脚 WSON 6 × 5，`I` = −40 到 +85 °C，`10` = 104 MHz 速度级，`G` = 无卤；同一页的组合还有 `M2`（8 脚 SOP）和 `M`（16 脚 SOP）；订货表页眉写最新的产品选择请联系 Macronix 销售。`MX25 p.84–85` · 原文
- 引脚：1 CS#、2 SO/SIO1、3 WP#/SIO2、4 GND、5 SI/SIO0、6 SCLK、7 RESET#/SIO3、8 VCC；第 7 脚在非 Quad 模式下是 RESET#（不是 HOLD#），没外接时有内部上拉。`MX25 p.6` · 原文
- AC 表里 Quad 读最大 84 MHz 是默认 dummy 周期下的值。`MX25 p.77 表 18` · 原文
- Quad IO 快读的 dummy 周期和频率：6 个 84 MHz（默认），8 个 104 MHz，10 个 120 MHz；VCC 3.0–3.6 V 时 10 个可到 133 MHz。`MX25 p.5 表 1` · 原文

### ISSI IS25LP128F-JKLE

- 只有经销商摘要：8-WSON（6 × 5）、2.3–3.6 V、Active；最高时钟 133 MHz 和 166 MHz 各页不一致。`经销商` · 他厂

## 状态

- 三家零件页的状态都是 JS 加载，静态页里没有；Macronix 零件页上有一个 “End of Life (EOL)” 标签，指什么没读出来。`零件页` · 原文
- 搜索摘要：PCN 36228（2026-01-30，停产 “60s NOR”）列了 MT25QL256ABA1EW7-0SIT、MT25QL512ABB8ESF-0SIT 和几颗 MT25QU01G，最后下单日 2026-08-31，最后发货日 2027-09-01；MT25QL128ABA 在不在名单里没读到。`PCN36228` · 原文
- Micron 已停产零件目录里有 `MT25QL128ABA1EW7-MSIT`（后缀 `-M`，不是 `-0`），来自搜索摘要。`笔记-QSPI §4.1` · 原文
- 经销商页面把 MT25QL128ABA1EW9-0SIT 显示为 Active。`经销商` · 他厂
- DigiKey 有的页面把 Macronix 的前代 MX25L12835FZNI-10G 标成不推荐新设计。`经销商` · 他厂
- 搜索摘要提到 Farnell 上有 Rev E（2024-07）的 ABB（Rev B die）版 MT25QL 规格书，没打开。`笔记-QSPI §4.1` · 他厂

## WSON-8 的尺寸和焊盘兼容

三家都是 8 个外围焊盘加一个中间的 EP。尺寸来自规格书封装图（mm，括号里是 min–max），都是原文：

| 封装 | 厂商 | 本体 D × E | 引脚宽 b | 引脚长 L | EP（沿 D × 沿 E） |
|---|---|---|---|---|---|
| 6 × 5 | Micron W7 `MT25QL p.20` | 6 ± 0.1 × 5 ± 0.1 | 0.4 ± 0.05 | 0.6 ± 0.05 | 3.0 ± 0.1 × 3.0 ± 0.1 |
| 6 × 5 | Winbond P `W25Q-D p.96` | 6.00 × 5.00 | 0.40（0.35–0.48） | 0.60（0.55–0.65） | 3.40 × 4.30 |
| 6 × 5 | Macronix ZN `MX25 p.88` | 6.00 × 5.00 | 0.40（0.35–0.48） | 0.60（0.55–0.65） | 3.40 × 4.00 |
| 8 × 6 | Micron W9 `MT25QL p.21` | 8 ± 0.1 × 6 ± 0.1 | 0.4 ± 0.05 | 0.5 ± 0.05 | 3.4 ± 0.1 × 4.3 ± 0.1 |
| 8 × 6 | Winbond E `W25Q-D p.97` | 8.00 × 6.00 | 0.40（0.35–0.48） | 0.50（0.45–0.55） | 3.40 × 4.30 |
| 8 × 6 | Macronix Z2 `MX25 p.89` | 8.00 × 6.00 | 0.40（0.35–0.48） | 0.50（0.45–0.55） | 4.70 × 4.60 |

- 三家 8 个引脚的定义逐脚相同：1 CS、2 IO1、3 IO2、4 GND、5 IO0、6 CLK、7 IO3、8 VCC；引脚间距 1.27 mm，同侧首尾两脚中心距 3.81 mm。`MT25QL p.12–13` `W25Q-D p.7` `MX25 p.6` · 原文
- 8 × 6 和 6 × 5 是两种封装，外形和引脚长不同。`MT25QL p.20–21` `W25Q-D p.96–97` `MX25 p.88–89` · 原文
- 本体面积 8 × 6 为 48 mm²，6 × 5 为 30 mm²（算：D × E）。`MT25QL p.20–21` · 原文
- 同一尺寸内三家的外围焊盘在公差内重合，只有 EP 不同。依据：上表的 b、L、间距。· 推断
- EP 不接内部信号，所以一个封装装得下三家：8 × 6 里 Micron 与 Winbond 的 EP 完全相同，Macronix 的大。依据：上表和下面三条 EP 的说法。· 推断

## 规格书里的设计要求

- Micron EP 内部连 VSS，可以悬空或接 VSS，不能接别的电压或信号。`MT25QL p.12–13` · 原文
- Winbond EP 不接内部信号，悬空或接 GND，避免在焊盘下放过孔。`W25Q-D p.96–97` · 原文
- Macronix EP 悬空或接 GND，不要接别的电压或信号，避免在焊盘下放过孔或走线。`MX25 p.88–89` · 原文
- Micron：用单线或双线命令时，DQ3 必须由主机驱动为高，或在 PCB 上外加上拉，防止 HOLD# 或 RESET# 悬空。`MT25QL p.12` · 原文

## KiCad 库

- 符号：`Memory_Flash:W25Q128JVE`（Footprint 字段 8 × 6）、`W25Q128JVP`（6 × 5）、`W25Q128JVS`（SOIC-8），都继承 `W25Q32JVZP`；引脚 1 ~CS、2 DO/IO1、3 ~WP/IO2、4 GND、5 DI/IO0、6 CLK、7 ~HOLD/~RESET/IO3、8 VCC、9 EP（passive）；符号里的规格书链接是 2018 年的 Rev C。`KiCad 库` `笔记-未核对 V14` · 他厂
- 没有 3 V 的 MT25QL 符号。`Memory_Flash:MT25QUxxxxxx1xW7` 的描述写 1.8V，引脚编号和名字与 3 V 款相同（1 ~S、2 DQ1、3 ~W/DQ2、4 VSS、5 DQ0、6 C、7 ~RESET/DQ3、8 VCC、9 PAD），Footprint 字段 `Package_DFN_QFN:W-PDFN-8-1EP_6x5mm_P1.27mm_EP3x3mm`，引脚 3、7 的类型是 `input`。`KiCad 库` · 他厂
- 没有 128 Mbit 的 Macronix 符号；`Memory_Flash:MX25L3233FZN`（32 Mbit、3 V、WSON 6 × 5、EP 3.4 × 4）引脚相同，但第 7 脚叫 `~HOLD/SIO3`；另有 `MX25R3235FZN…`（低压款）。`KiCad 库` · 他厂
- ISSI：没有可用的 3 V 符号，`IS25WP256D-xM` 是 1.8 V、SOIC-16。`KiCad 库` · 他厂
- 封装（都在库里）：`KiCad 库` · 他厂

| 封装 | 说明 |
|---|---|
| `Package_SON:WSON-8-1EP_8x6mm_P1.27mm_EP3.4x4.3mm` | 描述引用 GigaDevice 规格书；EP 与 Micron W9、Winbond E 的封装图相同；外围焊盘 0.65 × 0.5 mm，中心在 x = ±3.75、y = ±1.905 mm |
| `Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm` | 来自 Winbond 规格书；外围焊盘 0.75 × 0.5 mm，x = ±2.7 |
| `Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4mm`、`Package_DFN_QFN:WDFN-8-1EP_6x5mm_P1.27mm_EP3.4x4mm` | 前者来自 Microchip 的图；EP 与 Macronix ZN 相同 |
| `Package_DFN_QFN:W-PDFN-8-1EP_6x5mm_P1.27mm_EP3x3mm` | Micron W7 的封装图；外围焊盘 1.05 × 0.4 mm，x = ±2.85 |

- 没有带 Micron 前缀的 8 × 6 封装。`KiCad 库` · 他厂
- 8 × 6 封装上引脚落在 x = 3.5–4.0 mm，外围焊盘（3.425–4.075 mm）里外各多 0.075 mm。依据：`KiCad 库` 的焊盘坐标和 `W25Q-D p.97` `MT25QL p.21` 的 L = 0.5、本体 8 mm。· 推断
- 6 × 5 的 Winbond 版和 Micron 版外围焊盘在 x = 2.325–3.075 mm 重合。依据：`KiCad 库` 两个封装的焊盘坐标。· 推断
- Macronix 8 × 6 的 EP（4.7 × 4.6）比库封装的 EP 焊盘（3.4 × 4.3）大；按 IPC 重算焊盘没做过。`MX25 p.89` `KiCad 库` · 原文

## 未核对

### 资料里没有（已搜过）

- 三家的 IBIS 模型：规格书不提，网上没搜到，官网资源页读不到。
- Micron 官网当前版的 MT25QL128ABA 规格书：KiCad 引用的 URL 404，新地址没找到。
- ISSI IS25LP128F 的规格书：issi.com 反爬，没有原文。

### 还没核对

- MT25QL128ABA1EW9-0SIT、W25Q128JVEIQ / EIM、MX25L12833FZ2I-10G 在各自官网上的状态（零件页 JS 渲染）；PCN 36228 原文。`笔记-未核对 U11` `笔记-未核对 U12`
- `W25Q128JVEIQ` 的实际供货状态：Rev D 的有效料号表不列它（见上面 Winbond 一节），厂家和分销的状态没查。
- Macronix 零件页 “End of Life (EOL)” 标签的含义。`笔记-未核对 U12`
- Micron 规格书只读到 2019 年 Rev K 的镜像。`笔记-未核对 U12`
- Macronix 的 JEDEC ID：笔记没读。
- 不同厂家同一封装的 PCB 焊盘按 IPC 重算：没做，兼容结论来自封装图尺寸比对。
- KiCad 库里的焊盘只核对了名字和坐标，没对厂家图纸核焊盘尺寸。`笔记-未核对 U06`
- ISSI IS25LP128F 的全部事实（只有经销商摘要）。
