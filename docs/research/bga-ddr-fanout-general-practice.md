# BGA 扇出与 DDR 布线的通用做法：资料调研笔记

调研日期 2026-12-04，分支 `research/bga-ddr-fanout-general-practice`。只记资料说了什么，附出处和原文引句，不做设计判断。wiki 没有改动；已有内容（`docs/wiki/bga-fanout.md`、`docs/wiki/ddr3-routing.md`、`docs/wiki/diff-pair.md`）不重抄，只在“与 wiki 的对照”一节注明核对结果。

## 读法和页码

- **PDF 文本**：下载后用 `pdftotext -layout` 抽文字层，通读或按关键词检索。PDF 页码 = 抽取文本中换页符之前的页数，抽查时与页脚页码一致（例如 S08 的物理第 16 页页脚即 16）。
- **HTML**：`curl` 取回页面后去标签转为文本。页面没有页码的，写章节名。
- **【摘要】**：经 WebFetch 的小模型按提问摘出的句子，引文未与原文逐字核对。
- **【搜索摘要】**：只有 WebSearch 结果里的摘要文字，没有打开原文。只作线索，不计为事实，见文末“线索”。
- **未取到**：访问失败（403、404、重定向、TLS 错误），只列出，不计事实。
- **性质**：原文 = 芯片厂、存储器厂、AMD 的文档；板厂 = 制板厂的文章或资料；他厂 = 库厂、EDA 厂、学会论文、博客、专栏；转存 = 非原站的副本。

## 资料表

| 简称 | 文档 | 编号、版本、日期 | 性质 | 读法 | URL |
|---|---|---|---|---|---|
| S01 | TI《WiLink 8Q 0.65-mm Pitch Flip Chip Ball Grid Array Package Reference Guide》 | SLDA021B，March 2014，Revised February 2020 | 原文（TI 封装指南；FCBGA，不是存储器） | PDF 文本，全文 | https://www.ti.com/lit/an/slda021b/slda021b.pdf |
| S02 | PCB Libraries《METRIC BGA ROUTING》（6 页表格） | 页内 © 2004，日期 12/14/2003 | 他厂（库厂） | PDF 文本，全文（版面错乱，按表头读） | https://physics.umd.edu/hep/HTR/sandwichRev2/Rev2Files/TP_MetricBGARouting.pdf （大学网站上的副本） |
| S03 | PCB Libraries（Tom Hausherr）《Solving the Metric Pitch BGA & Micro BGA Dilemma》，IPC 演示稿 | IPC E14&S03-04；文内无日期 | 他厂（库厂） | PDF 文本，读大部 | https://www.ipc.org/system/files/technical_resource/E14%26S03-04.pdf |
| S04 | Mentor Graphics（Charles Pfeil）《BGA Breakout Challenges》 | IPC APEX 2007，IPC E10&S05_01 | 他厂（EDA 厂） | PDF 文本，读大部 | https://www.electronics.org/system/files/technical_resource/E10%26S05_01.pdf |
| S05 | JLCPCB 博客《Effective Escape Routing Strategies for High-Density BGA Success》 | 无日期 | 板厂（博客） | HTML，检索并通读相关段 | https://jlcpcb.com/blog/effective-escape-routing-strategies |
| S06 | JLCPCB 博客《DDR5 PCB Layout Guidelines》 | 无日期 | 板厂（博客） | HTML，检索 | https://jlcpcb.com/blog/ddr5-pcb-layout-guidelines |
| S07 | Micron TN-41-13《DDR3 Point-to-Point Design Support》 | Rev. B 08/13 | 原文（Micron），此为转存副本 | PDF 文本，检索并通读相关段 | https://cdn.hackaday.io/files/19354828041536/tn4113_ddr3_point_to_point_design.pdf |
| S08 | TI SPRABI1D《DDR3 Design Requirements for KeyStone Devices》 | SPRABI1D，JANUARY 2018，REVISED JULY 2022 | 原文（TI，KeyStone DDR3） | PDF 文本，检索并通读相关段 | https://www.ti.com/lit/pdf/sprabi1 |
| S09 | TI SPRACU1A《AM64x\AM243x DDR Board Design and Layout Guidelines》 | SPRACU1A，OCTOBER 2020，REVISED JUNE 2021 | 原文（TI；主体为 DDR4，另有 LPDDR4 一章） | PDF 文本，检索并通读相关段 | https://www.ti.com/lit/pdf/spracu1 |
| S10 | TI SPRAAR7J《High-Speed Interface Layout Guidelines》 | SPRAAR7J，NOVEMBER 2018，REVISED FEBRUARY 2023 | 原文（TI；USB、PCIe 等高速串行，非 DDR） | PDF 文本，检索 | https://www.ti.com/lit/pdf/spraar7 |
| S11 | NXP AN5097《Hardware and Layout Design Considerations for DDR4 SDRAM Memory Interfaces》 | Rev. 1，07/2016 | 原文（NXP，DDR4） | PDF 文本，检索并通读相关段 | https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/imx-processors/188384/1/AN5097.pdf |
| S12 | Microchip 在线文档（PolarFire 系列）：6.1.1 DDR3 Layout Guidelines；6.3.1.1 和 7.3.2 DDR4 Routing Topology；7.4.2.3 LPDDR4 Routing Recommendation | 页面未写版本，URL 为 en-US-11 | 原文（Microchip） | HTML | 6.1.1：https://onlinedocs.microchip.com/oxy/GUID-FF8061A7-7A15-470F-A6F5-E733C24D85F0-en-US-11/GUID-6CBFBA18-4DCE-4C0E-9B3B-BB4997456842.html ；7.3.2：同前缀 …/GUID-7C99E372-B39B-43BA-B96D-51C626137EBF.html ；6.3.1.1：…/GUID-8CEF5690-8BF1-4108-A701-000631B97530.html ；7.4.2.3：…/GUID-60BBCE35-70E5-4ADF-A681-1085C7D83DF6.html |
| S13 | Microchip 在线文档（SAM9X75）：4.1 Bit and Byte Swapping；3.4.2 Implementation Example for DDR3 | 页面未写版本，URL 为 en-US-2 | 原文（Microchip） | HTML | 4.1：https://onlinedocs.microchip.com/oxy/GUID-8614E0F2-FF39-49AC-BB53-2AAE155D93DA-en-US-2/GUID-A3A36B25-6C87-41F3-AD10-653D767B8C8E.html ；3.4.2：…/GUID-798533D5-3E1A-48BF-A1A8-F9CCEDA898F7.html |
| S14 | Microchip 在线文档 2.10.2 Routing（DDR3 信号分组表） | 产品页未写 | 原文（Microchip） | HTML | https://onlinedocs.microchip.com/oxy/GUID-2952C8AA-A592-489E-8058-3FD06065EDDB-en-US-7/GUID-1BE19E68-1DD7-4B37-BDEB-2B05761B8E32.html |
| S15 | AMD UG863（Versal PCB 设计）：Required Memory Routing Guidelines for All Interfaces；Physical Design Rules for DDR4 Signals | 版本页面未写 | 原文（AMD） | 【摘要】WebFetch | https://docs.amd.com/r/en-US/ug863-versal-pcb-design/Required-Memory-Routing-Guidelines-for-All-Interfaces ；…/Physical-Design-Rules-for-DDR4-Signals |
| S16 | AMD UG1099（BGA Device Design Rules）：Layer Count Estimation and Optimization | 版本未写 | 原文（AMD） | 【摘要】WebFetch | https://docs.amd.com/r/en-US/ug1099-bga-device-design-rules/Layer-Count-Estimation-and-Optimization |
| S17 | Barry Olney，Design007《Beyond Design: DDR3/4 Fly-by vs. T-topology Routing》 | 2016-06（搜索摘要给出） | 他厂（专栏） | 【摘要】WebFetch，只读到开头 | https://iconnect007.com//article/97949/beyond-design-ddr34-flyby-vs-ttopology-routing/97952/design |

**未取到（不计为事实）**

- Intel AN 520《DDR3 SDRAM Memory Interface Termination and Layout Guidelines》：community.intel.com 的 PDF 链接返回 404；altera.com、intel.com 镜像返回 403。
- Intel AN 958《Board Design Guidelines》（683073）：HTML 页 403；WebFetch 返回 301 指向 corpredirect 的 404 页。
- Intel AN 672、AN 766，以及 Stratix 10 的 “using the correct number of power/ground vias”（683132）：curl 为 403，WebFetch 为重定向。AN 875 与 Agilex 7 的页面只见搜索结果，未尝试取回。
- Intel EMIF Handbook Vol. 2（683385）各页：重定向。wiki 已有其摘要。
- NXP P5020 的 DDR3 布线指南（community.nxp.com/docs/DOC-1265）：curl 与 WebFetch 均为 403。
- Micron TN-40-40（DDR4 点对点）：msu.edu 副本 404，micron.com 路径 404。TN-46-14 只见 Scribd 副本的搜索摘要。
- AMD UG583：docs.amd.com 的 /v/u/ 路径和 docs.xilinx.com 返回 JS 门户页；KHUB 内容端点 TLS 握手失败；大学镜像 403。
- IPC-7095E（BGA 设计与装配，付费标准）：只取到 IPC 免费目录 PDF，正文未取。
- Freescale AN3940：搜索未出现。

---

## 一、0.65 mm 与 0.8 mm 球距的扇出（通孔）

### 1.1 过孔放在球间，狗骨头的尺寸

- 狗骨头的定义：每个焊盘接到位于四个球之间的一个过孔，形似狗骨头；原文 “Each BGA pad is connected to a via located in the space between four balls in a pattern that resembles a dog's bone.”，并说它 “is reliable up to 1.27 mm pitch, as low as 0.5 mm pitch”。`S05` 章节 Dogbone, Via-in-Pad（HTML）
- 0.65 mm 标准阵列：第一排 “has traces going straight out from the BGA footprint”，第二排 “easily routed in between the balls of the first row”。`S01` p.6 §2.2.1
- 第三排要过孔：“On a full ball or standard BGA array, the via needs to be placed in between four balls, next to the balls on the third row.” `S01` p.6 §2.2.1
- 18/10 的过孔放不下：“it is not possible to fit an 18-mil diameter via in between the four balls at 0.65-mm pitch.” `S01` p.6 §2.2.1
- 16/8 过孔的条件：“The 16/8 vias sizes offer the lowest cost solution, but are only practical if…”，表注写 “For a full BGA array, it is not possible to use them.” `S01` p.6 §2.2.1 和表 2 注 (1)
- 16/8 的成本和 HDI 的成本：16/8 “typically adds about 20%-25% to the PCB cost relative to 0.8-mm pitch”；HDI 微孔 “usually at 2× the PCB cost of 0.8-mm pitch”，用 12–14 mil 孔盘、6–7 mil 孔。`S01` p.6 §2.2.1
- 0.65 mm 的线宽：“will allow standard and economical 0.1-mm (4 mil) trace size with 0.1-mm (4 mil) clearance between features (NSMD design only).” `S01` p.6
- 0.65 mm 焊盘：球径 0.4，阻焊开窗 0.45，NSMD 焊盘 0.35，钢网厚 0.10–0.125，钢网开口 0.35。`S01` p.5 表 1
- 0.8 mm 狗骨头的一组参数（S03 幻灯片 “0.8mm PITCH BGA”，单位 mm，括号内为原稿的 mil）：球径 0.5，焊盘 0.4；过孔盘 0.45、孔 0.2、反焊盘 0.65；线宽 0.125、线距 0.125、线到过孔 0.1；布线格 0.05，过孔格 0.2。`S03` 幻灯片 0.8mm PITCH BGA
- 0.8 mm 的球间距离：“There may be only about 0.4 mm clearance between two adjacent 0.8 mm pitch pads to accommodate a via pad, a trace, and the necessary clearance on both sides.” `S05`（与 wiki 的 0.8 mm 几何推算一致，见对照一节）
- 2003 年库厂表（S02 p.1–2）：0.8 mm FBGA，焊盘 0.4，线宽 0.1 或 0.125。表头字段为 “BGA VIA Name” 和 “Route VIA Name”，取值分别为 VIA45-20-70，以及 VIA70-35-100 或 VIA65-30-90。表中只给名称，没有写出这些名称的尺寸含义。`S02` p.1–2
- 1 mm 节距的设计规则（S04，文中一组示例）：单端 “width .13mm … clearance .13mm”；差分 “width .1mm … clearance .15mm … pair to pair clearance .3mm”；球焊盘 “Ball pad .6mm”。`S04` 节 Stackup and Via Models 之后的规则列表

### 1.2 通孔的两种放法；通孔与盘中孔

- 通孔只有两种放法：“there really is only two options … Either place the vias in the center between the ball pads or put the via in the pad (which increases the fabrication costs because the via must be filled and the ball pad smoothed prior to assembly).” `S04` 节 Fanout Via Patterns，“Thru-vias”。⚠ 原文写 “pin-pitch is .1mm”，上下文是 1 mm，此处按上下文理解，原文笔误，待对原文。
- 节距与层数：“At 1mm pin-pitch it is still feasible to use laminated PCB technology with thru-vias and/or blind and buried vias.” 以及 “Once the BGA packages have more than 2000 pins and a pin-pitch of .8mm, HDI will be required.” `S04` 节 The Tipping Point
- 普通机械过孔与最小节距：“A standard mechanical via (0.2 mm minimum drill at JLCPCB) is able to reach a minimum of 0.8 mm pitch.” `S05`
- 按节距的板厂建议表（S05 表 “Routing Optimization for Different Pitch Sizes and Densities”）：0.8 mm 为 Dogbone，“Mechanical or microvia”，3.5–4 mil，“Moderate, 4-6 layers”；0.65 mm 为 “Dogbone + ordered routing”，“Microvia preferred”，3.5 mil，“Moderate to high”；1.0 mm 为 Dogbone，“Mechanical through-hole”，4–5 mil，“Low, 2-4 layers”。`S05` 表。这是板厂的经验表，无来源文献。
- 盘中孔的可靠性：“Via-in-Pad (through-hole via, capped on bottom of the board) for BGA Lands cause voids in the BGA solder joints, which may impact reliability.” 同一页写：“for the standard 25 - 35 mm package body with 0.75 mm balls, there is no reliability risk from voids. Accelerated aging tests have been performed and the failure rate was statistically equivalent to standard dog bone designs.” `S03` 幻灯片 VIA-IN-PAD AND IMPACT ON RELIABILITY
- 盘中孔的填孔盖铜（Type VII）：“This technique is used for Via-in-pad technology for 0.8mm, 0.075mm, 0.65mm and 0.5mm BGA pitch devices.” 原文如此，0.075 mm 疑为笔误，待对原文。`S03` 幻灯片 FILLED AND CAPPED VIA
- 0.65 mm 盘中孔的尺寸（S03 幻灯片 0.65mm PITCH BGA，Via-in-Pad）：球 0.4，焊盘 0.425，孔 0.2，反焊盘 0.575，线宽 0.075，线距 0.075，过孔格 0.65。同一文件另一页：孔 0.15，反焊盘 0.5，线宽 0.1。`S03`

### 1.3 层数与行数

- 第 1、2 排在顶层，之后每排加一层，原文：“The first 2 rows will route on the top layer. The second 2 rows will route on the second layer. An additional PCB layer will be required for every row in past the first 2.” `S01` p.7 §2.2.2.1
- 行数与信号层的对应表（`S01` p.7）：“Rows_in” 指 “the maximum number of rows in (from the outside of the BGA array) the centermost signal is located”。2 → 1 层；3 → 2 层；4 → 2 层；5 → 3 层；6 → 4 层；7 → 5 层（均为信号层，另加电源地层）。
- 对称叠层：“because PCBs are manufactured with layer symmetry about the centerline, a 6 layer PCB would be specified.” `S01` p.7
- 以引脚数计的层数表（S16 表 1，【摘要】）：196 针 / 0.5 mm，通道 52，单线层数 2，双线层数 1；400 针 / 0.8 mm，通道 76，单线层数 3，双线层数 2；900 针 / 1.0 mm，通道 116，单线层数 5，双线层数 2；1024 针 / 0.92 mm，通道 124，单线层数 5，双线层数 2。 `S16` 表 1【摘要】。它以引脚数为基础，与 S01 以行数为基础的表不是同一口径。
- 板厂的粗略说法：“a rough guide is that only a couple of ball rows escape per signal layer.” `S05` FAQ

### 1.4 外两排走顶层、不打过孔

- 板厂：“the outermost row(s) of a BGA can very often be routed on the top layer with no via whatsoever … Try to avoid using inner-row vias except for the nets that require a layer change.” `S05` 节 Routing Optimization
- TI 的第一、二排在顶层的描述见 1.1，`S01` p.6。

### 1.5 过孔之间的通道（“via channel”、“routing channels”）

- TI 在修订记录中删去了一整节。修订记录 “Changes from A Revision (August 2015) to B Revision” 列出 “Removed ‘Routing of 0.6hmm pitch Via Channel BGA Arrays Section’”（p.6 页码），并删去 “When designing with Via Channel ArrayTM technology, escape routing can be accomplished with a 4-layer PCB design and standard 20/10 PTH vias.” 之后的一段，原文包括 “By depopulating balls from a full array in strategic locations, the Via ChannelTM approach allocates space within the component footprint to allow complete signal routing with standard size traces and vias.”。`S01` p.23 修订记录。修订记录列的是从 A 版（2015 年 8 月）到 B 版的改动；本文档标注为 Revised February 2020。修订记录没有说明删除原因。
- 布局时的通道：“When you place the parts, place the part pins evenly in-between your Via Display Grid to optimize the via fanout lengths and maximize your available routing channels.” `S03` 幻灯片 PLACEMENT & VIA FANOUT
- 幻灯片 MAXIMIZE ROUTING CHANNELS 的顺序：先定干线（“Buss Routes and Main Arteries”），再定不拐弯的走线（“Trace Routes that don't have to bend”），最后在两侧放过孔（“Via Sites”）。`S03`
- 对齐过孔的效果：“If you align the 1-3 fanout vias in a pattern as shown in Figure 5, additional routing space is created compared to just having a matrix of vias on 1mm spacing.” `S04` 节 Micro-vias
- 通道的定义【摘要】：“Routing channels are the number of available routing paths out of the BGA area (the number of BGA pins on one side minus one, times four sides)”；“Routes per channel is either one or two, depending on whether one or two signals are routed between BGA pads.” `S16`【摘要】
- 没有找到 “通道内不打过孔以保证平面连续” 的明确规则（在 S01–S05、S16 中未出现）。

### 1.6 球区内的线宽收缩（neck-down）

- 原文：“Depending on the fanout and routing method used, it may be necessary to compromise these design rules inside the BGA. For example, to enable routing from the fanout vias to the perimeter of the device, it may be necessary to for the single-ended routes to have a .1mm width and clearance. The consequence of this compromise is that you will have a small impedance discontinuity when the trace changes to .13mm”（1 mm 节距示例；原文 “it may be necessary to for” 有字面错误）。`S04` 节 Design Rules 之后
- 0.8 mm 的参考线宽：0.125 mm 线、0.125 mm 线距（S03）；0.1 mm 线宽的板厂下限（S05 FAQ：0.8 mm 通常 “3.5-4 mil trace and space”）。
- 收缩段的长度上限：没找到。

### 1.7 不一致

- 0.8 mm 能否用机械过孔：S05 说标准机械过孔能到 0.8 mm 节距；S04 说 0.8 mm 且 2000 针以上才需要 HDI。两者条件不同（S04 的条件是针数），不是直接冲突。
- 0.65 mm 的过孔形式：S01 认为 18/10 不行，16/8 只在部分设计可行；S05 表写 “Microvia preferred”；S03 给出的 0.65 mm 是盘中孔（孔 0.2 或 0.15）。三者针对的过孔形式不同。
- 每排的层数：S01 的行数表和 S16 的引脚数表口径不同，数字不能直接对照。

### 1.8 没找到（第 1 题）

- 狗骨头方向按象限、背离中心的排法：只有 S05 的定义句，没有象限规则。
- 球区内收缩段的长度上限：没找到。
- 通道与平面连续、中心十字区的过孔排法：没找到（S01 修订删去的 Via Channel 段是唯一相关内容）。
- 搜索：BGA escape routing dog bone via channel 0.8 mm pitch application note pdf；BGA fanout 0.65 mm pitch through via between balls number of traces layers application note；IPC-7095（付费，只取到目录）。

---

## 二、球区下的电源球和地球：过孔、共用、平面、背面去耦

### 2.1 每球的过孔数

- 处理器侧（S09 表 1-3，p.4，“High-Speed Bypass Capacitors” 同表）：“Number of connection vias for each device power/ground ball … 1 Vias”，球到过孔的线长两个数 35 和 70 mil。
- DDR 器件侧（S09 表 1-3，p.4）：“Number of connection vias for each DDR device power/ground ball … 1 Vias”，线长两个数 35 和 60 mil。文本层中两个数的列位（MIN、TYP、MAX）未能对应，按文本读出。
- DDR3 颗粒：“It is good practice, but not an absolute requirement, to use separate vias for VSS and VSSQ as well as for VDD and VDDQ.” `S07` p.9 “Power Vias and Sharing”
- 同一段：“Where a via connects to a VSS ball on one side of the card and a VSSQ ball on the other side of the card, the actual path being shared is minimized.” `S07` p.9
- 过孔的数量与路径：“Providing good, low inductance paths provides the best margin. Therefore, separate vias where possible and provide as wide of a trace from the via to the DRAM ball as the design permits.” `S07` p.9
- 多过孔在去耦电容处：“Where there is concern and sufficient room, multiple vias are a possibility. This is generally applied at the decoupling cap to make a low impedance connection to the planes.” `S07` p.10
- 电源球的过孔直接下平面：“Power and ground balls should come out with as little inductance as possible (via dropping directly to planes or wide traces).” `S05`
- AMD 对 FPGA 的经验：“The other 40% are power and ground signals that are most often routed directly down to their own dedicated planes by vias.” `S16`【摘要】

### 2.2 去耦电容与过孔的位置、共用

- 颗粒周围的电容：“placing four capacitors around the device on each side of the package. Place one of the capacitors centered in the upper quarter of the ball grid and one in the lower quarter of the ball grid”；“Place these capacitors as close to the device as practical with the vias located to the device side of the capacitor.” `S07` p.8–9
- 处理器侧的 HS 电容：每个电容 “Number of connection vias … 2 Vias”；电容到过孔的线长两个数 35 和 100 mil。`S09` 表 1-3 第 10、11 行，p.4
- 颗粒侧的 HS 电容：到颗粒的距离 “150 Mils”；每颗颗粒 “12 Devices”（注 6：Per DDR device）。`S09` 表 1-3 第 7、8 行，p.4
- 异面共用：“An additional HS bypass capacitor can share the connection vias only if it is mounted on the opposite side of the board. No sharing of vias is permitted on the same side of the board.” `S09` p.5 注 (7)
- 同面共用颗粒：“An HS bypass capacitor may share a via with a DDR device mounted on the same side of the PCB. A wide trace should be used for the connection, and the length from the capacitor pad to the DDR device pad should be less than 150 mils.” `S09` p.5 注 (8)
- 处理器下方的电容：“Three of these capacitors should be located underneath the processor, among the cluster of VDDS_DDR balls.” `S09` p.5 注 (4)
- 距离越近越好：“Closer/shorter is preferable.” `S09` p.4 注 (2)
- 回流电容：见第七节。`S09` p.5 §1.4.3

### 2.3 平面上的过孔：反焊盘、平面割裂、过孔间耦合

- 反焊盘的留空：三组（线宽 0.1、0.125、0.15 mm）的过孔各有反焊盘 0.7、0.8、0.75 mm，每组都写 “Anti-pad … - Avoid Trace / Anti-pad Overlap”。节距没有写。`S03` 幻灯片 OPTIMAL VIA PADSTACKS
- 反焊盘造成回流断点：“Beware of reference plane voids caused by via antipads, as these also cause discontinuities in the return current path.” `S09` p.3 注 (2)
- 割裂的平面：“no splits are allowed under any DDR3 routes” `S08` p.16 §6.3.1.3；“No traces should cross reference plane cuts within the DDR routing region.” `S09` p.3 注 (2)
- 过孔之间的串扰：“Via-to-via coupling can be a significant part of PCB-level crosstalk. GND shielding vias may need to be inserted between adjacent signal vias.” `S09` p.2

### 2.4 不一致和差异

- 共用过孔：S07 说 VSS/VSSQ 分开 “good practice, not absolute”，并描述 VSS 与 VSSQ 共用的最小化方式；S09 给出同面共用 150 mil 的上限和异面共用的规则。两者针对的器件和标准不同（S07 为 DDR3 颗粒的一般建议，S09 为 AM64x 的 DDR4 设计指南）。
- 盘中孔的可靠性：S03 同一页先说 “may impact reliability”，后说 “no reliability risk from voids”，后者仅限于 “0.75 mm balls” 和 “25 - 35 mm package body”。是同一来源的限定，不是两份资料的矛盾。

### 2.5 没找到（第 2 题）

- 0.65 mm 或 0.8 mm 球阵下每球的过孔数（存储器或 SoC 的球阵）：只有 S09 的 “1 via per ball”（DDR4 AM64x 处理器和颗粒侧），没有按球距分的数字。
- 不同电源球之间共用过孔的规则：没找到（S07 只写了 VSS/VSSQ，S09 只写了去耦电容侧的共用）。
- 平面颈缩（plane neck）、铜皮 “井字” 连接、同网络球在顶层的连接：没找到。
- Intel “Using the correct number of power and ground vias”（683132）：重定向，未取到。IPC-7095E：正文未取。
- 搜索：BGA power and ground balls via per ball plane antipad decoupling capacitor backside via application note。结果只有专利（如 US 7,323,787、US 6,404,649），未作为事实收录。

---

## 三、DDR3 与 DDR4 的 96 球、78 球 FBGA（0.8 mm）扇出

### 3.1 结果

- 没找到 Micron、ISSI、Winbond、Samsung 对 96 球或 78 球 FBGA 的球位扇出（哪些行走顶层、过孔在哪、字节组从哪一侧进入）的一手说明。
- 搜索的记录见 3.4。

### 3.2 与分层、分组、字节组位置有关的一手说明

- DDR3 的最少层数和分层：“It is recommended that a DDR3 implementation make use of a minimum of four routing layers: two for address/command/control signals and two for data-group signals. Data-group routing should be on layers close to the bottom of the board to minimize stubs.” `S08` p.16 §6.3.1.2
- 颗粒放在顶面：“It is strongly recommended that all SDRAMs are mounted on the top side of the PCB alongside the SoC for single rank designs.” `S08` p.16 §6.3.1.3
- DDR4 的颗粒放在同一面：“TI recommends that all SDRAMs be implemented on the same side of the board, preferably on the same side of the board as the processor.” `S09` p.13 §2.13
- 地址命令在一层：“It is recommended to have all the signals being routed in one signal layer to control the skew within the signal groups.” `S12` 6.1.1（PolarFire DDR3）
- 信号分组（DDR3）：数据为 DQ[0:7]、DQ[8:15]、DQ[16:23]、DQ[24:31] 及 DQS[0:3]、DM[0:3]；地址命令为 A[0:15]、BA[0:2]、RAS#、CAS#、WE#；控制为 CS#、CKE、ODT；时钟为 CK、CK#。`S14` Table 2-2（产品未写）
- 字节组换层的目的（DDR4）：“To facilitate fan-out of the DDR4 data lanes (if needed), alternate adjacent data lanes onto different critical layers”。`S11` p.4。表格的一行写 “Alternate the byte lanes on different critical layers … Facilitates ease of break-out from the controller perspective and keeps the signals within the byte group together.” `S11` p.12
- 字节顺序不是要求：“NOTE: The byte ordering below is not a requirement; byte lanes can be routed in the order that best fits the customer design.” `S11` p.4
- 四层的 DDR3 例（实验性）：“Note that the following design, which aims at minimizing the area covered by the SDRAM interface implementation and at keeping the layer stack to a minimum of 4 layers, does not fully comply with the recommendations set forth in Good Practices and must be considered as experimental.” 同例中 “the SDRAM signals routed on the bottom layer use the VDDIOM power plane as reference.” `S13` 3.4.2

### 3.3 不一致

- S08 和 S09 说的是 “组内同层”；S11 说的是 “组间换层以便出线”。两份文件描述的层面不同，不互相冲突。

### 3.4 没找到（第 3 题）

- 96 球和 78 球 DDR3 的逐球扇出、过孔位置、字节组从哪一侧进入球区：没找到。
- 搜索（均未找到 96 球的球位或扇出图）：Micron DDR3 FBGA 96-ball PCB layout guidelines technical note（结果为 TN-41-13 的转存，以及 Scribd 上的点对点 TN-46-14 副本，只见摘要）；DDR3 SDRAM 96-ball x16 PCB layout guide vias top layer escape ISSI Winbond Samsung application note fly-by byte lanes（无）；Micron TN-40-40 DDR4 design guide pdf fly-by FBGA routing（副本 404，内容为点对点）；DDR3 x16 96-ball FBGA breakout fanout vias between ball columns routing layers memory board layout tutorial（只有一般文章）。
- Freescale AN3940（DDR3 布线）：搜索未找到。

---

## 四、差分对（DQS、CK）在球区内的出线

### 4.1 出球后的对称和距离

- 对称与出球距离：“These deviations must be as short as possible and package break-out must occur within 0.25 inches of the package.” `S10` p.10 §3.3
- 出球后的线宽：“Maintain constant trace width after the SoC BGA escape to avoid impedance mismatches in the transmission lines.” `S10` p.9
- 出球后的对间距：“Maximize differential pair-to-pair spacing when possible.” `S10` p.9
- 出球后的串扰距离：“To avoid crosstalk, ensure that each differential pair is not routed within 30 mils of another differential pair after package escape and before connector termination.” `S10` p.10 §3.4（此为多高速接口之间的串扰要求）
- 1 mm 节距的差分规则：单对线宽 0.1 mm、线距 0.15 mm、对间 0.3 mm（S04，见 1.1）。“Routing the pairs as 100 ohm transmission lines, with similar length, appropriate compliment spacing, and sufficient clearance from other differential pairs to minimize crosstalk.” `S04` 节 Signal Integrity
- 球阵的过孔排列会破坏对称：“the use of aligned or staggered micro-vias and buried-vias tend to warp the nice symmetry that is often provided at the ball pad level” `S04` 节 Fanout Via Patterns
- 两种排法的层数：“this method forces the number of signal layers to be 6 instead of 4 because the fanout vias need to be staggered as opposed to aligned.” `S04` 节 Signal Integrity（为加大不同差分对埋孔之间的间距而采用的错开排列）
- 两根成员走相邻、对称的过孔：“Consider routing both legs of a differential pair through adjacent and symmetric vias to maintain coupling.” `S05`；不对称过孔造成的偏差：“Skew induced by the asymmetric placement of vias on a differential pair.” `S05` 的 pitfalls 段

### 4.2 DDR 内存侧的 DQS 对

- 处理器到颗粒的 DQS 对（DDR4）：“DQSP and DQSN lines are point-to-point signals routed as a differential pair.” “This is implemented as a point-to-point routed differential pair without any board terminations. There are no stubs allowed on these nets of any kind.” `S09` p.16 §2.14
- DQ 和 DM 随 DQS 走同一路径：“The DQ and DM nets are routed along the same path as the DQSP and DQSN pair for that byte lane, so that they can be length matched to the DQS pair.” `S09` p.16
- DQS 对内与组内：“All data strobe pairs must be length-matched with ±1 mils of each other.” “All nets within a single data group must be length-matched with ±10 mils.” `S08` p.19 §6.3.1.6（DDR3，原文单位写 mils）

### 4.3 不一致

- 无（本节涉及的各家说法之间没有直接的数值冲突）。

### 4.4 没找到（第 4 题）

- DQS、CK 在球区内的未耦合长度（以数值表示）：没找到。S10 只有 “as short as possible” 和 0.25 in 的出球距离（0.25 in 的数值与 wiki 已有的 SPRAAR7 §3.3 一致）。
- 球区内是否允许别的网络走在差分对的两半之间：没找到。
- 两根差分端子不相邻时如何进入球区：没找到。S04 只说这种排列会破坏对称，没有给做法。
- 球区内线宽和间距收缩的长度上限：没找到。
- 对内补偿放在哪里（DDR）：wiki 的 diff-pair 页已有。本次未重复核对。
- 线索（只见搜索摘要，未打开原文，不计为事实）：Intel AN 672 “BGA channel breakout”（阻抗与线距的关系）；Intel AN 766 “conventional jog-out routings with skew”（差分对 neck-down 加回拐）。

---

## 五、两颗 DRAM 的 T 型地址命令拓扑（无 VTT）

### 5.1 拓扑的一手说法

- DDR2 与 DDR3 的区别：“In a traditional DDR2 design, a balanced T style topology is typically recommended (if not required) for address and control lines (depending on the number of SDRAMs used).” `S08` p.3 §3.1.1
- DDR3 不用平衡 T：“The general concept of a balanced line topology is not used in DDR3 implementations in favor of fly-by topology, which better accommodates the higher-performance SDRAMs.” `S08` p.3 §3.1.1
- 平衡 T 的代价：“The down side to the use of a balanced T line topology for DDR2 designs is that it may introduce a varying amount of additional skew because of the inclusion of multiple stubs and stub lengths for each individual net.” `S08` p.3 §3.1.1
- DDR4 不支持平衡 T：“Fly-by routing is required for DDR4 layouts. Balanced-T routing, previously used for DDR2 layouts, is not supported.” `S09` p.13 §2.13
- DDR4 的支线形式：“a small stub trace exists on each net at each SDRAM. These stubs must be short and approximately the same length to manage the reflections.” `S09` p.13
- 树形的支线匹配（DDR3，点对点设计文档）：“For the address, the design will likely use a tree topology with branching. Making the branches uneven causes some signal integrity issues. For this reason, make all related branches match to within 1mm within each net. Different nets may have different branch lengths as long as they are matched within a branch. This is somewhat arbitrary” `S07` p.10 “Trace Length Matching”（“1mm” 原文如此）
- 数据线的端接：“Data group nets are routed point-to-point and do not have VTT terminations.” `S08` p.19 §6.3.1.6（DDR3）
- LPDDR4 的支线建议：“Try to make branches short. Equal branch length gives better signal integrity performance.” `S12` 7.4.2.3（LPDDR4，不是 DDR3）
- 同一段：“Typically, the trunk and the branches are the same impedance.” `S12` 7.4.2.3
- 双 T 的难度（S17，【摘要】，只读到开头）：“T-topology can be challenging to route, particularly double T-topology with four back-to-back SDRAMs”。未读到分支长度等数字，也没有说明是单晶粒还是双晶粒封装。

### 5.2 数字的对照（每格标出处）

| 来源 | 拓扑 | 分支点 | 分支长度或匹配 | 支线或残桩 | 读法 |
|---|---|---|---|---|---|
| S08 p.3；p.18（地址命令、控制）；p.20（时钟） | DDR3 fly-by；DDR2 平衡 T | 未给 | 未给 | fly-by 地址命令和控制支线 < 80 mil，时钟支线 < 40 mil（与 wiki 一致） | PDF 文本 |
| S09 p.13, p.18 | DDR4 fly-by；平衡 T 不支持 | 未给 | 表 2-6 “Vias per trace 3”，“Via count difference 1” | “stubs … short and approximately the same length” | PDF 文本 |
| S07 p.10 | 树形分支（点对点设计文档） | 未给 | 分支在一个网内匹配到 1 mm | 未给；文本中没有 “stub” | PDF 文本（转存） |
| S12 7.4.2.3 | LPDDR4 分支 | 未给 | “Equal branch length”，无数字 | 未给 | HTML |
| S17 | 双 T，四颗背靠背 | — | — | — | 【摘要】，只读到开头 |
| wiki：Rockchip HS p.33–34（见 ddr3-routing.md） | 两颗 DDR3，T 型 | 未给 | 每支 “Less than 600mil”，两支差 ≤ 20 mil | — | wiki 已有，本次未重读 |
| wiki：NXP i.MX6 §3.6.2（见 ddr3-routing.md） | T 型 | 未给 | — | “limited to 4 DDR chips” | wiki 已有，本次未重读 |

### 5.3 没找到（第 5 题）

- 两颗 DDR3、无 VTT 的 T 型分支点（在过孔上还是在线上）：没找到。
- DDR3 的 T 型支线长度上限、残桩上限：没找到。TI 的 80 mil 是 fly-by 的数字，不是 T 型的。
- TI E2E 论坛的说明（80 mil 只针对 fly-by）是论坛内容，不计为事实，只作线索。
- 搜索：DDR3 T topology two DRAM branch point length no VTT termination application note；DDR3 double-T topology branch length stub limit two DRAM dual-die design guideline mil；AN 520 DDR3 SDRAM memory interface termination and layout guidelines Altera pdf T topology（AN 520 的 PDF 链接 404；搜索摘要称该文档以 DIMM 的 fly-by 与 ODT 为主）。

---

## 六、字节组内的布线：一层、过孔数、换位、长度范围

### 6.1 各家的规则（每格标出处）

| 项目 | DDR3（S08） | DDR4（S09） | DDR4（S11） | DDR3（S12） | DDR4（S15，【摘要】） |
|---|---|---|---|---|---|
| 同字节组在一层 | “All nets in a single byte-lane group should be routed on the same layer …” p.19 | “TI recommends routing all nets within a single data routing group on one layer …” p.16 | “Route all signals within a given byte lane on the same critical layer with the same via count.” p.4 | 地址命令在一层（6.1.1 节） | “Do not route data/strobe signals for a data byte on more than one internal signal layer.” |
| 过孔数 | “All nets in each data group must have same number of vias - maximum of two. The number per signal within each byte group must match.” p.19 | “the exact same number of vias and the same via barrel length” p.16 | “with the same via count” p.4 | — | “Data and strobe signals: 2”；“(2 × # of devices) + 2”（CAC 与时钟） |
| 长度匹配的范围 | DQS 对内 ±1 mil；组内 ±10 mil；跨组未写 p.19 | “It is not required nor recommended to match the lengths across all byte lanes. Length matching is only required within each byte.” p.19 §2.16 | “Length matching across all bytes lanes is also important and must meet the tDQSS parameter as specified by JEDEC.” p.11 | — | — |
| 位交换 | “Data bits within a byte-lane can be swapped to simplify routing.” p.19；“Address lines cannot be swapped to simplify routing.” p.18 | 组内允许，但 prime bit（DQ0、DQ8）不交换，DM 和 DQS 不交换；地址命令不交换。p.20 §2.17 | 只允许 nibble 内交换；跨 nibble 和跨字节组不允许。p.5；p.7 注 | “DQ bit swapping within a byte lane is supported on the PCB …” 6.1.1 | 无 |
| 中间过孔 | “There can not be any mid-point vias in the design on any data group net.” p.16 | — | — | — | — |
| 参考面 | “All data-group nets must route adjacent to a solid ground plane.” p.19；DDR3 走线区不得割平面 p.16 | — | — | — | — |

说明：S09 的 DDR4 一章和 LPDDR4 一章（§3.15，p.28）规则不同。LPDDR4 的原文：“Byte swapping across channels or within a channel is not allowed. Similarly, data bit swapping across byte lanes or within a byte is also not allowed.”（p.28）

### 6.2 整字节互换（DDR2、DDR3）

- “DDR3 and DDR2 memories support bit swapping, a technique the designer can use to interchange data lines with one another, provided that they correspond to the same byte lane (for example, any bits inside the D[0..7] lane).” `S13` 4.1
- “Byte swapping is another technique that can be used on DDR3 and DDR2 memories. It allows the designer to swap the data lanes with one another, also for the purpose of optimizing the layout.” `S13` 4.1
- “Remember to also swap the DQMx and DQSx signals corresponding to the swapped byte lanes, as illustrated below.” `S13` 4.1

### 6.3 DDR4 的 prime bit 规则

- “Data bit swapping is allowed to simplify routing as long as the bits swapped are within the same byte group. This is only possible when not using CRC. However, the prime bit, the lowest numbered bit in each byte, must be connected to the corresponding bit on the SDRAM without swapping. That is bit 0 and bit 8. Also, the DM and DQS bits must not be swapped.” `S09` p.20 §2.17.1
- “Bit swapping of the address or control bits is not allowed, as this breaks functionality.” `S09` p.20 §2.17.2

### 6.4 不一致

- 长度匹配范围：S11 说跨字节组的长度匹配 “is also important and must meet the tDQSS parameter”；S09 说跨字节组匹配 “not required nor recommended”。两者都针对 DDR4。
- 位交换范围：S11 只允许 nibble 内交换，S09（DDR4）允许整个字节内交换（但 prime bit 固定）。S08（DDR3）和 S12（DDR3）写的是 “within a byte lane”，没有 nibble 限制。
- 整字节互换：S13（DDR3、DDR2）允许，并要求同时换 DQS 和 DQM；S09 的 LPDDR4 一章不允许。两者针对的存储器不同。
- wiki 已有的另一组对比（Rockchip HDG p.14 与 CHK 6 对 DDR3 整字节互换的说法）见对照一节，本次未重核。

### 6.5 没找到（第 6 题）

- DDR3 整字节互换（字节组之间互换）的一手说明：除 S13 外没有找到；wiki 中 Rockchip 与 CHK 的说法见上方对照（本次未重核）。
- 位交换的上限次数（一个字节内最多换几位）：没找到。

---

## 七、换层过孔旁的回流地过孔

### 7.1 数字的对照（每格标出处）

| 来源 | 性质 | 距离或数量 | 原文 |
|---|---|---|---|
| S15 UG863 “Required Memory Routing Guidelines for All Interfaces” | 原文（AMD），【摘要】 | 每个换层过孔需有一个地过孔，在 50 mil 半径内 | “Any signal layer switching via needs to have one ground via within a 50 mil radius.” |
| S15 同节 | 同上，【摘要】 | 换层时缝合过孔，在信号过孔 50 mil 半径内 | “A stitching via is required within a 50 mil radius of a signal via when switching layers” |
| S15 同节 | 同上，【摘要】 | 走线到地过孔在 50 mil 半径内 | “Ensure that all PCB traces are within a 50 mil radius from a ground via to ensure impedance continuity through the PCB.” |
| S09 p.5 §1.4.3（TI DDR4） | 原文 | 每个换层过孔最多一颗回流旁路电容 | “Use as many of these return current bypass capacitors as possible - up to one per signal via.” |
| S09 p.3 注 (1) | 原文 | 回流过孔靠近换层处，无距离数字 | “Return signal vias need to be near layer transitions.” |
| S09 p.15 | 原文 | 每次参考面切换都要有缝合过孔或电容 | “This must occur at every reference plane transition.” |
| S12 7.4.2.3（Microchip，LPDDR4） | 原文 | 换层处的地过孔靠近信号过孔，无数字 | “For net layer transitions, Microchip recommends routing ground vias next to signal vias for good shielding and to maintain constant impedance.” |
| S05（JLCPCB，板厂博客） | 板厂 | 靠近信号过孔，无数字 | “Place return-path vias (ground stitching vias) near signal vias …” |
| S06（JLCPCB DDR5 博客） | 板厂 | 约 20–30 mil，“a common starting point” | “within about 20-30 mil is a common starting point” |
| S10 p.8（TI，高速串行） | 原文（非 DDR） | 缝合过孔对称放置在 200 mil 之内（wiki 已有） | 见 wiki diff-pair 页 |
| 【搜索摘要】Intel Agilex 7 M-Series EMIF “ground plane and return path” | 他厂/Intel，未打开 | 缝合过孔 80 mil | 线索，未核对 |

### 7.2 不一致

- 50 mil（S15，AMD Versal 的规则）、20–30 mil（S06，板厂的起点值）、80 mil（Intel 的搜索摘要）、200 mil（TI 高速串行的缝合过孔，S10）、1–2 mm（Cadence 电子书，见 wiki diff-pair 页）。来源和器件不同，数字不可直接对照。
- wiki 与本次结果的出处问题：wiki 在 `docs/wiki/ddr3-routing.md` 的参考面一节写 “Any signal layer switching via needs to have one ground via within a 50 mil perimeter range” 并标为 “UG583 General Memory Routing Guidelines 第 11 条”，措辞为 “perimeter range”。本次通过 WebFetch 读到的 S15 同条措辞为 “radius”，且出处是 UG863 而不是 UG583。UG583 的原文没有取到，因此无法判定 wiki 的出处是否有误；记为待对原文。

### 7.3 没找到（第 7 题）

- DDR3 的回流过孔距离：没找到。
- 搜索：ground via next to signal layer change via distance mil high speed memory guideline（结果为 UG863 与板厂文章）；AMD UG583 PDF（未取到）。

---

## 八、DDR3 速率下，标准通孔板的过孔残桩

### 8.1 数字和说法

- DDR3 不要求背钻：“Vias can be blind, buried, or HDI microvia for improved SI but are not required for standard data rates. Similarly, back drilling vias is not required for standard data rates but can be used to eliminate via stubs.” `S08` p.16 §6.3.1.3
- 数据组靠底层以减少残桩：“Data-group routing should be on layers close to the bottom of the board to minimize stubs.” `S08` p.16 §6.3.1.2
- DDR4 的说法（不给数字）：“Via stubs affect signal integrity. Via back-drilling may be required in some instances to improve signal integrity.” `S09` p.2
- 残桩和信号的关系（高速差分，非 DDR）：“TI recommends keeping via stubs to less than 15 mils. Longer stubs must be back-drilled.” `S10` p.11 §3.6；“When via transitions result in stubs longer than 15 mils, back-drill the resulting stubs …” `S10` p.11 §3.7
- 板厂：“Keep via stub length short by escaping on high-speed nets to top layers, or back-drilling on thick stackups.” `S05`；“Back-drill unavoidable vias to remove unused stub, or use blind/buried microvias on simpler boards.” `S06`
- 地址命令 fly-by 的支线（不是过孔）：< 80 mil，时钟支线 < 40 mil（S08 表，wiki 已有）。

### 8.2 没找到（第 8 题）

- DDR3 1066 级（533 MHz 时钟，1066 MT/s）标准通孔板的残桩数值上限：没找到。
- 搜索：DDR3 via stub length limit 1066 MHz back drill guideline PCB layout（结果为 TI 高速串行的 15 mil、Altium 文档、TI SNLA426 的摘要，均非 DDR3 数字）。
- 线索（只见搜索摘要，未打开原文，不计为事实）：Altium 的 “Max Via Stub Length” 文档（残桩 10 mil 的 DRC 建议）；TI SNLA426（串行 retimer，FR4 残桩约 51 mil，非 DDR）；TI E2E 论坛（80 mil 只针对 fly-by，建议用盲埋孔）。

---

## 与 wiki 的对照（本次核对结果）

- SPRABI1 §3.1（DDR2 平衡 T，DDR3 改 fly-by）：与 wiki 一致，S08 p.3。
- SPRABI1 §6.3.1.2、§6.3.1.3（数据组靠底层，背钻在标准速率下不要求）：与 wiki 一致，S08 p.16。
- SPRABI1 §6.3.1.6（DQS 对内 ±1 mil，组内 ±10 mil）：与 wiki 一致，S08 p.19。
- TN-41-13 p.10（树形分支匹配到 1 mm，且 “somewhat arbitrary”）：与 wiki 一致，S07 p.10。
- SPRAAR7（wiki 写作 SPRAAR7 §3.3 和 §3.6–3.7）：与 SPRAAR7J p.10–11 的原文一致；wiki 写的 “0.25 in” 与 S10 p.10 一致。
- UG583 的 50 mil 规则：wiki 的出处为 UG583，本次在 UG863 中读到同一条规则，措辞为 “radius”，UG583 原文未核对。见 7.2。

## 没找到 / 没核对（汇总）

**资料里没有（已搜过）**

- 96 球与 78 球 DDR3 的扇出图和球位排法（第 3 题）。已搜：Micron、ISSI、Winbond、Samsung 相关查询，无结果。
- DDR3 两颗、无 VTT 的 T 型分支点位置与长度上限（第 5 题）。已搜：三条 T 型相关查询（见 5.3）。
- DQS、CK 在球区内的未耦合长度，球区内的 neck-down 长度上限（第 4 题）。
- DDR3 的回流过孔距离（第 7 题）、DDR3 的过孔残桩上限（第 8 题）。
- 球区下平面颈缩、井字连接、同网络球顶层连接（第 2 题）。
- IPC-7095E 的 via-in-pad 正文（付费；只有目录）。
- Freescale AN3940（搜索未出现）。

**还没核对**

- S15、S16、S17 为 WebFetch 摘要，引文未逐字核对。使用时以原文为准：UG863 的 Table 1（DDR4 过孔数表）、UG1099 的表 1（层数表）、S17 的 “double T-topology” 一句。
- S04 “.1mm” 的节距笔误（上下文为 1 mm，待对原文）。
- S03 “0.075mm” 出现在填孔盖铜一页，疑为 0.75 mm 的笔误，待对原文。
- S09 表 1-3 的 MIN、TYP、MAX 列位在文本层中未能对应，两个数的归属待对 PDF 原图。
- S07 的 “78/96-ball” 表行在文本层中列位错乱，归属待对原图。
- UG583 原文未取到，wiki 中 “UG583 第 11 条” 的 50 mil 出处待对（见 7.2）。
- S09 的 DDR4 与 LPDDR4 两章的位交换规则不同，本笔记按章节分开记录，没有合并。
- Micron TN-41-13 为转存副本（wiki 同用此副本）；micron.com 上的当前版本未核对。
- Microchip 各页的产品归属：6.1.1、6.3.1.1、7.3.2、7.4.2.3 同属 PolarFire 文档（URL 前缀 GUID-FF8061A7 相同）；4.1、3.4.2 属 SAM9X75；2.10.2 页面未写产品。

## 线索（搜索摘要，未打开原文，不计为事实）

- Intel AN 672（BGA channel breakout）、AN 766（jog-out with skew）、AN 875（E-tile PCB via design，“via coupling length below 40 mil” 的摘要）、AN 958 的 via discontinuity 页。
- Intel Agilex 7 M-Series EMIF 的 ground plane 与 return path 页（80 mil 缝合过孔的摘要）。
- Altium “High Speed - Max Via Stub Length”（10 mil 残桩的 DRC 摘要）。
- TI SNLA426（retimer，51 mil 残桩摘要，非 DDR）。
- TI E2E 论坛（DDR3 fly-by 的 80 mil 与盲埋孔建议，论坛内容）。

## 搜索记录（WebSearch，均为通用主题词，未包含项目名、个人名或邮箱）

1. BGA escape routing dog bone via channel 0.8 mm pitch application note pdf
2. BGA fanout 0.65 mm pitch through via between balls number of traces layers application note
3. Micron DDR3 FBGA 96-ball PCB layout guidelines technical note
4. DDR3 T topology two DRAM branch point length no VTT termination application note
5. DDR3 byte lane routing vias per net same layer pin swap DQ within byte design guide
6. BGA power and ground balls via per ball plane antipad decoupling capacitor backside via application note
7. differential pair BGA breakout uncoupled length neck down pair gap application note pdf
8. DDR3 via stub length limit 1066 MHz back drill guideline PCB layout
9. ground via next to signal layer change via distance mil high speed memory guideline
10. Freescale AN3940 DDR3 layout guidelines pdf
11. UG583 UltraScale architecture PCB design pdf general memory routing guidelines ground via 50 mil
12. Micron TN-40-40 DDR4 design guide pdf fly-by FBGA routing
13. AN 520 DDR3 SDRAM memory interface termination and layout guidelines Altera pdf T topology
14. DDR3 SDRAM 96-ball x16 PCB layout guide vias top layer escape ISSI Winbond Samsung application note fly-by byte lanes
15. DDR3 double-T topology branch length stub limit two DRAM dual-die design guideline mil
16. DDR3 x16 96-ball FBGA breakout fanout vias between ball columns routing layers memory board layout tutorial
17. IPC-7095 BGA design via in pad fanout guideline free pdf
18. Intel AN 958 board design guidelines pdf via stub ground via signal via distance
