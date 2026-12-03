# DDR3 颗粒

RK3568 对 DDR3/DDR3L 的支持范围、官方支持列表的下落，以及笔记看过的 4 Gb x16 DDR3L 颗粒的组织、速度档、电压、封装和货源（日期见各条）。不讲走线、拓扑和模板（见 [DDR3 走线](ddr3-routing.md)），不讲去耦、VTT、VREF 和 VCC_DDR 铜皮（见 [DDR3 的电源、VTT、VREF 和去耦](ddr3-power.md)），不讲焊盘和扇出（见 [BGA 扇出](bga-fanout.md)）。整理于 2026-11-30。

## 资料

网页和论坛的位置写转录它的笔记和小节：`颗粒§3` 是笔记-颗粒 §3，`布板§7` 是笔记-布板要求 §7。

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| 笔记-颗粒 | `research/ddr3-part-selection@31b53e1:docs/research/ddr3-part-selection.md` | 2026-11-26 | 小节 | 逐字 |
| 笔记-布板要求 | `research/rk3568-ddr3-layout-requirements@0f8982f:docs/research/rk3568-ddr3-layout-requirements.md` | 2026-11-26 | 小节 | 逐字 |
| DS | Rockchip《RK3568 Datasheet》 | Rev 1.2，2021-06 | PDF 页 | 抽出的文字（`ds.txt`） |
| HDG | Rockchip《RK3568 Hardware Design Guide》EN | V1.2，2022-01-26 | 页脚页码 | 笔记读 PDF 和抽出的文字（`hdg_en.txt`） |
| CHK | Rockchip《RK3568 Schematic and PCB Review Checklist》CN，工作表 `DRAM` | V1.0 | 条目号 | 笔记读 |
| MT41K | Micron《4Gb: x4, x8, x16 DDR3L SDRAM》（4Gb_DDR3L.pdf），文档号 09005aef85af8fa8，217 页 | Rev. P 5/17 | PDF 页 | TI E2E 论坛托管的副本；Micron 官网对自动下载返回网页，没从官网取到 |
| NT5C | Nanya《DDR3(L)-4Gb E-Die NT5CB(C)512M8EQ / NT5CB(C)256M16ER》 | Version 2.8，2024-01 | PDF 页 | LCSC 托管的副本，没对 Nanya 官网 |
| jlcsearch | jlcsearch.tscircuit.com 的 components/list.json（LCSC/JLC 零件库的社区镜像） | 2026-11-26 取 | LCSC 编号 | 接口原文；没写币种，只能看相对大小 |
| LCSC 页 | lcsc.com 各型号的产品页 | 2026-11-26 读 | LCSC 编号 | 网页；价格和库存抓不到 |
| rkbin | github.com/rockchip-linux/rkbin 的 `bin/rk35` | v1.26 | 文件名 | 目录列表 |
| Radxa 论坛 | forum.radxa.com “Rock 3a RAM chips” 帖 | 笔记未记 | — | 论坛帖 |
| U-Boot 邮件 | lists.denx.de u-boot 邮件列表，RK3568 SDRAM 初始化补丁 | 2026-05 | — | 笔记写“间接” |

## RK3568 对 DDR3/DDR3L 的支持

- DDR 控制器支持 DDR3 / DDR3L / DDR4 / LPDDR2 / LPDDR3 / LPDDR4 / LPDDR4X，兼容 JEDEC；“Compatible with DDR3-2133/DDR3L-2133/LPDDR3-2133/DDR4-3200/LPDDR4-3200/LPDDR4X-3200”。`DS p.8`（1.2.5 节）· 原文
- 32 位数据宽度，2 个片选（2 rank）；DDR3/DDR3L/DDR4 总寻址最大 8 GB；DDR3/3L/4 支持 8 位 ECC。`DS p.8` `HDG p.12` · 原文
- 资料里直接写两颗 16 位 DDR3 的只有 HDG 电源一节的 DC/DC 选型那一句。`HDG p.44` · 原文
- 那一句的原话和 DDR3、DDR3L 的电压：见 [DDR3 的电源、VTT、VREF 和去耦](ddr3-power.md) 的电压和电源一节。
- 用 RK809-5 时，改 DDR 电压要同步改 BUCK3 的 FB3（引脚 27）分压；用分立 DC/DC 时同样要改。`HDG p.22` · 原文
- ECC：ECC 颗粒的 row/bank/col 必须与主颗粒一致，速率不低于主颗粒；不用 ECC 时 11 根 ECC 信号悬空。`HDG p.14` `HDG p.15` `CHK 8` `CHK 14` · 原文
- 模板的要求（HDG p.14）见 [DDR3 走线](ddr3-routing.md) 的数据线换位一节；DDR3 模板的下落见同页的未核对一节。
- 瑞芯微 rkbin 里 RK35 的 DDR 初始化二进制按频率分 920 / 1056 / 1332 / 1560 MHz（v1.26），没有发布说明。`rkbin 颗粒§1` · 原文
- 开源 U-Boot 的 RK3568 内存初始化目前只确认了 LPDDR4。`U-Boot 邮件 颗粒§1` · 他厂

## 官方 DDR 支持列表

- 原文：“For the DDR support list, please refer to the document `Rockchip_Support_List_DDR`, which can be downloaded from Rockchip redmine platform”，网址 `https://redmine.rockchip.com.cn/projects/fae/documents`。`HDG p.25`（2.1.7.6）· 原文
- 有人把 ROCK 3A 的颗粒换成“列表上的型号”后，启动仍报 DDR 未知设备错误。`Radxa 论坛 颗粒§2` · 他厂

## 笔记看过的颗粒

下面是笔记-颗粒看过的型号，范围是 JEDEC x16、4 Gb、96 球、国内分销能买到；没有对照瑞芯微的支持列表。`颗粒§2`

### Micron MT41K256M16TW-107:P / -107 IT:P

- 4 Gb，256M × 16，DDR3L；寻址：行 A0–A14、列 A0–A9、8 个 bank。`MT41K p.2`（表 2）· 原文
- 速度等级 -107 为 DDR3L-1866；:P 为 0–95 ℃，IT:P 为 -40–95 ℃，同一份规格书（还有 AT:P）。`MT41K p.1` `颗粒§3` · 原文
- DDR3L 1.35 V 直流条件：VDD、VDDQ 1.283 / 1.35 / 1.45 V；注 6：1.5 V 下按 DDR3 规格工作；注 7：从 DDR3L 换到 DDR3 供电只能在复位期间换（图 51，p.138）；注 1：VDD 与 VDDQ 必须同电平才能保证 AC 时序。`MT41K p.48` · 原文
- TW 封装（图 13）：96 球，8 ±0.1 × 14 ±0.1 mm，球距 0.8 TYP，焊球 ⌀0.47（回流后），焊盘按 ⌀0.42 SMD 焊盘给出，高 1.1 ±0.1 mm；球阵范围横向 6.4、纵向 12（CTR）。`MT41K p.27` · 原文
- x16 的 96 球封装随芯片版本变：Rev E 9 × 14 mm，Rev N 7.5 × 13.5 mm，Rev P 8 × 14 mm；另两种 96 球封装 HA（图 11，9 × 14）、LY（图 12，7.5 × 13.5）。`MT41K p.1` `MT41K p.25` `MT41K p.26` · 原文
- x16 球图（俯视，图 7）在 p.17，球名说明（表 4）在 p.20–21；DDR3L-1600 / 1866 / 2133 速度档表在 p.79 / 80 / 81；AC 特性表 58（1066–1866）在 p.82–89，表 59（含 2133）在 p.92–101；tIS/tIH 降额在 p.103–104，tDS/tDH 在 p.109；热阻和输入输出电容在 p.29–31。`MT41K 颗粒§4` · 原文
- tDQSQ 200 / 150 / 125 / 100 ps（1066 / 1333 / 1600 / 1866）；tDQSS ±0.25 tCK；tDQSCK ±400 / 300 / 255 / 225 ps。`MT41K p.83` · 原文

### Nanya NT5CC256M16ER-EK

- 订货表：NT5CC 是 DDR3L，NT5CB 是 1.5 V DDR3。`NT5C p.2` · 原文
- 96 球 TFBGA，8.00 × 13.00 mm，球距 0.80 mm。`NT5C p.1` · 原文
- 96 球 x16 球图在 p.5；速度表在 p.134–136。`NT5C p.5` `NT5C p.134` · 原文
- DDR3L-1866，0–95 ℃（-EKI 为工业级）；DDR3L 1.35 V（−0.067 / +0.1 V），向下兼容 DDR3 1.5 V。`NT5C 颗粒§3` · 原文

### Samsung K4B4G1646E-BYMA

- DDR3L-1866，0–95 ℃；1.283–1.45 V；96 球，7.5 × 13.3 mm。`LCSC 页 C2940213` · 他厂

### SK hynix H5TC4G63EFR-RDA

- DDR3L-1866（RD 档）、1.35 V，都来自分销商；96 球，尺寸没核实。`LCSC 页 C41349555` · 他厂
- 有分销商称该型号已是难找料。`颗粒§3` · 他厂

### Alliance AS4C256M16D3LC-12BCN

- DDR3L；1.283–1.45 V；96 球，7.5 × 13.5 mm；933 MHz。`LCSC 页 C1012881` · 他厂

### 其他看到的型号

- Nanya NT5CB256M16ER-FL（LCSC C2841154）是 1.5 V 的 DDR3，不是 DDR3L。`NT5C p.2` `颗粒§3` · 原文
- F60C1A0004-M79R（LCSC C516350）：厂家不明，0–85 ℃，库存 126，单价 4.77。`jlcsearch C516350` · 他厂
- Micron 8 Gb 的 MT41K512M16 系列是单颗 8 Gb。`颗粒§3` · 他厂

### 球图和封装尺寸

- x16 96 球：9 列（1–3、7–9 有球，4–6 空）× 16 行（A–T，没有 I、O、Q、S）。`MT41K p.17` · 原文
- ~~Micron 和 Nanya 的 A–T 行球名逐位一致，例如 A 行都是 VDDQ、DQU5/DQ13、DQU7/DQ15、DQU4/DQ12、VDDQ、VSS。`MT41K p.17` `NT5C p.5` · 原文~~ 已被取代（2026-12-03）：Micron 规格书 p.17（图 7，x16 俯视）打印的 A 行球名是 VDDQ、DQ13、DQ15（第 1–3 列）和 DQ12、VDDQ、VSS（第 7–9 列），没有 “DQU5/DQ13” 这种写法；整份 Micron 规格书（217 页）的文字层里也找不到 “DQU” 这个词，上半字节的选通和屏蔽叫 UDQS、UDQS#、UDM。“DQU” 命名只是笔记的转写，Nanya p.5 上怎么写这次没有再看（本地没有 Nanya 规格书）。`MT41K p.17` · 原文
- Micron 的 x16 球图（p.17）：9 列（1–3、7–9 有球）× 16 行（A–T，没有 I、O、Q、S），A 行从左到右 VDDQ、DQ13、DQ15、（4–6 列空）、DQ12、VDDQ、VSS。Nanya 的球名是否与它逐位一致：待对 Nanya 规格书。`MT41K p.17` · 原文
- Micron 和 Nanya 的 96 球封装球距都是 0.8 mm、球阵范围相同，只有本体尺寸不同：Micron TW 8 × 14，Micron LY 7.5 × 13.5，Micron HA 9 × 14，Nanya 8 × 13 mm。`MT41K p.1` `MT41K p.25–27` `NT5C p.1`（算：对照各家尺寸）· 原文
- Alliance AS4C256M16D3LC 的本体是 7.5 × 13.5 mm，与 Micron LY 相同。`LCSC 页 C1012881` · 他厂

### 库存和单价（2026-11-26）

jlcsearch 没写币种，只能比相对大小；单价是 1 件起 → 大量档。（`jlcsearch` · 他厂）

| 型号 | LCSC | 库存 | 单价 |
|---|---|---|---|
| Micron MT41K256M16TW-107:P | C253882 | 1186 | 22.71 → 17.57（100 件起） |
| Micron MT41K256M16TW-107 IT:P | C367428 | 1796 | 21.42 → 20.34（30 件起） |
| Nanya NT5CC256M16ER-EK | C428584 | 61 | 25.67 → 20.34 |
| Samsung K4B4G1646E-BYMA | C2940213 | 1909 | 16.46 → 12.49 |
| SK hynix H5TC4G63EFR-RDA | C41349555 | 1000 | 9.67 → 7.59 |
| Alliance AS4C256M16D3LC-12BCN | C1012881 | 页面未显示 | 页面未显示 |

## 未核对

### 资料里没有（已搜过）

- 官方支持列表 `Rockchip_Support_List_DDR` 的内容：`redmine.rock-chips.com/documents/50` 只返回登录页；网上搜不到公开副本；留档分支里也没有。`颗粒§2`
- 官方的 DDR3 颗粒组合列表（型号、容量、速率组合）：HDG、HS、CHK、DS 里都没有。`布板§7`
- RK3568 上 DDR3/DDR3L 实际量产的最高速率：DS 只写兼容 DDR3-2133，rkbin 没有发布说明。`颗粒§1`
- 长鑫、紫光、Winbond、ISSI、Zentel 等的 16 位 4 Gb DDR3L 型号和货源：本轮没查到可靠的，不等于不存在。`颗粒§3`
- Samsung 的一手规格书（官网链接取不到）、SK hynix 的官方规格书（没找到）、Alliance 的规格书（官网链接下载到的是网页）。`颗粒§3`

### 还没核对

- 上面这些型号是否在瑞芯微支持列表上：全部没核对。`颗粒§2`
- Alliance AS4C256M16D3LC-12BCN 的频率：笔记-颗粒另记 800 MHz，写“别处”，没记出处。`颗粒§3`
- Nanya 的 96 球球名是否和 Micron 一致：Nanya 规格书 p.5 待核（2026-12-03 没有这份文件）。`颗粒§3`
- Samsung、Hynix、Alliance 的球图是否和 Micron、Nanya 一致（笔记按 JEDEC 惯例推它们一致）。`颗粒§3`
- LCSC 实时价格、库存和币种：官网页面抓不到。`颗粒§6`
- MT41K 的页码对的是 Rev. P 5/17 的托管副本；官网最新版的页码可能不同。Nanya 规格书没对官网版本。`颗粒§4` `颗粒§3`
- 页码口径：笔记-颗粒说它引用的 PDF 页和各文档页脚页码一致；笔记-布板要求和笔记-官方叠层说 HDG 的 PDF 页序 = 页脚页码 + 19。两份笔记引用的 HDG 页码（p.14、p.22、p.44）相同，本页按页脚页码写，没回原文核对。`颗粒 开头约定` `布板 资料表`
- 列表以外的颗粒能否启动：只有 Radxa 论坛的一个帖子，说明 DDR 初始化二进制和颗粒之间可能有绑定。`颗粒§2` `颗粒§5`
