# 稳压器和外设器件

稳压器、输入保护和外设器件（以太网 PHY、SD 电平转换、CAN、LCD 面板和背光、摄像头、音频 codec、异步 SRAM）的规格书事实：输入范围、电流、频率、封装、外置件、供电轨、上电顺序、在产状态、KiCad 自带库里有没有。STM32H7 自己的电源脚和上电要求在 [STM32H7 的 UFBGA176+25](stm32h7-ufbga176.md)；ST 官方板上这些器件怎么接在 [ST 的 H7 官方板](st-reference-boards.md)；SDRAM 在 [32 位 BGA 封装的 SDR SDRAM](sdram-32bit-bga.md)，QSPI Flash 在 [QSPI NOR Flash（WSON-8 / 8 × 6 mm）](qspi-nor-flash.md)。整理于 2026-11-30。

## 资料

两份笔记大多只记规格书的小节或表号，有的什么位置都没记；本页的位置写转录它的笔记和小节，笔记给了规格书位置的写在条目里。笔记-引脚复用 §6 的器件参数多是子代理读规格书后的转述，笔记作者抽查过 DP83825I 的绝对最大值表和 “integrated LDO” 一句、TPS61169 的封装和 VIN、TLV320AIC3104 的 DVDD、WM8994 有 AVDD2 和 CPVDD 脚，其余没有逐条回查。

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| 笔记-电源 | `research/power-budget@4aa9477:docs/research/power-budget.md` | 2026-11-16 | 小节号 | 逐字；笔记里 [读] 为规格书原文，[估] 为估算 |
| 笔记-引脚复用 | `research/h7-peripheral-pinmux@bf46454:docs/research/h7-peripheral-pinmux.md` | 2026-11-16 | 小节号；规格书页码是 PDF 页序 | 逐字 |
| 笔记-未核对 | `research/unverified-items@7decb71:docs/research/unverified-items.md` | 2026-11-16 | 条目号；V 条目里的页码是 PDF 页码 | 逐字；§3 的 V01–V14 是对规格书核过的条目，订货表渲染成图读 |
| Vishay SMBJ | Vishay SMBJ5.0A–SMBJ188A 规格书（vishay.com/docs/88392/smbj.pdf） | Rev 09-Jan-2024 | PDF 页码 | 笔记-未核对 V06 转录 |
| TI规格书 | TI 官网数据手册 `ti.com/lit/ds/symlink/<料号>.pdf`：LMR51420、TPS54202、LMR33620、TPS62933、TPS62A02、TPS563201、TPS62130A、TPS7A20、LP5907、TLV755P、TPS61169（SNVSA40B）、TPS61165（SLVS790E）、LM74700-Q1（SNOSD17G）、TPS2663（SLVSE94G）、TPS25947、TLV320AIC3104（SLAS510G，2021-02）、TCAN1042H（SLLSES7D）、TCAN33x（SLLSEQ7F）、ISO1042（SLLSF09F）、SN6505A/B（SLLSEP9I）、DP83825I（SNLS638C）、DP83826（SNLS647I）、TXS0206A（SCES833B）、TXS02612（SCES682C） | 2026-11-16 下载 | 见上 | pdftotext；表格的列在文字层里有错位，笔记里注明了的写在条目里 |
| TI产品页 | `ti.com/product/<料号>` | 2026-11-16 读 | — | WebFetch；只取在产状态 |
| LT3465页 | ADI LT3465 产品页 | 2026-11-16 读 | — | 网页 |
| LAN8742A | SMSC LAN8742A 数据手册（DESY 站转存；Microchip 官网 403） | Rev 1.1，2013-05-21 | 小节、表号、图号 | 抽出的文字层；第三方镜像 |
| MCP2562FD | Microchip MCP2562FD 数据手册 | Rev A，2014 | PDF 页序 | 抽出的文字层 |
| RK043 | Rocktech RK043FN48H-CT672B 规格书（wiki.kewl.org 转存） | V1.0，2015-03-09 | 小节、页 | 抽出的文字层；非官网镜像 |
| AT043 | Innolux AT043TN24 V.7 规格书 A043-24-TT-71（NXP 社区转存） | Version 02，2018-04-12 | 小节、页 | 抽出的文字层；时序图没解读 |
| 摄像头规格书 | onsemi MT9V034（官网，Rev 9，2026-07）；OV5640（acmesystems.it 转存，v2.03，2011）；OV2640（Espressif 托管，v2.2 Preliminary，2007）；onsemi AR0130CS；AR0144 只有 EVB 手册 | 见左 | PDF 页序 | 子代理转述 |
| codec规格书 | Cirrus WM8994（Rev 4.6）；Cirrus CS43L22（页页带 “Confidential Draft 3/4/10” 水印）；NXP SGTL5000（规格书加产品页） | 见左 | PDF 页序 | 子代理转述 |
| SRAM规格书 | ISSI IS61WV102416BLL（Rev G，2014，第三方镜像）、IS61WV25616BLL（Rev H，2012，第三方镜像）；Infineon CY62157EV30（官网，Rev *S） | 见左 | — | 子代理转述 |
| 搜索摘要 | 搜索结果摘要和论坛帖（KSZ8081RNA、IP4856、ST6G3244ME、USB3320C 封装、Toradex 通知等） | 2026-11-16 | — | 只见摘要，没打开原页 |
| KiCad库 | KiCad 10.0.8 自带 `symbols\*.kicad_sym`、`footprints\*.pretty` | 10.0.8 | 符号名、封装名 | 笔记用 Python 解析符号的 Footprint 属性，再查封装文件存在 |

## 12 V（7–24 V）转 5 V 的降压

下表都是原文，出处 `笔记-电源 §2a`；状态来自 `TI产品页`。

| 项 | LMR51420 | TPS54202 | LMR33620 |
|---|---|---|---|
| 状态 | Active | Active；页面提示新版 TPS542021（4.5–30 V，2 A） | Active；页面列出 LMR43620 等 |
| 输入 | 4.5–36 V，绝对最大 38 V | 4.5–28 V，绝对最大 30 V | 3.8–36 V，绝对最大 38 V |
| 输出电流 | 2 A | 2 A | 2 A |
| 开关频率 | 500 kHz 或 1.1 MHz 固定；PFM 或强制 PWM（后缀带 F） | 500 kHz 固定，带展频，Eco-mode | 400 kHz、1.4 MHz、2.1 MHz（A、B、C 变体） |
| 封装 | SOT-23-THN（DDC）6 脚，0.95 mm | SOT-23-THN（DDC）6 脚，0.95 mm | HSOIC-8（DDA）1.27 mm 带散热焊盘；VQFN-HR 12 脚 2 × 3 mm，0.5 mm（RNX） |
| 外置件 | 电感、自举电容、反馈电阻；同步整流，不需要外置续流管 | 同左 | 同左 |
| 布局示例 | §9.4.2 | §7.4.2 | §10.2 |

- 规格书写明 LMR51420 与 TPS54202、TPS54302 引脚兼容。`笔记-电源 §2a` · 原文
- LMR51420 的订货后缀：X = 500 kHz，Y = 1.1 MHz；带 F 的是强制 PWM（XFDDCR、YFDDCR），不带的是 PFM（XDDCR、YDDCR）。四个都是 Active Production，SOT-23-THIN（DDC）6 脚。`笔记-未核对 V04`（SLUSEF6C p.3 器件对照表，渲染成图读；p.26 订货附录） · 原文
- TPS54202 规格书的设计示例算出的最小电感是 13.7 µH。`笔记-电源 §2a` · 原文
- TPS62933：3.8–30 V，3 A，绝对最大 32 V，SOT583-8（0.5 mm 脚距），Active。`笔记-电源 §2a` · 原文

## 5 V 转 3.3 V 的降压

下表都是原文，出处 `笔记-电源 §2b`；状态来自 `TI产品页`。

| 项 | TPS62A02 | TPS563201 | TPS62130A |
|---|---|---|---|
| 状态 | Active；页面列出 TPS62A02A（强制 PWM）、TPS62A01（1 A） | Active；页面提示新版 TPS563203（4.2–17 V，3 A，SOT563，引脚不同） | Active；页面提示新版 TPS62903（引脚不同） |
| 输入 | 2.5–5.5 V，绝对最大 6.5 V | 4.5–17 V，绝对最大 19 V | 3–17 V |
| 输出电流 | 2 A；高端峰值限流 2.7–3.4 A | 3 A | 3 A |
| 开关频率 | 2.4 MHz（PWM），轻载 PSM | 580 kHz，D-CAP2；TPS563201 脉冲跳跃，TPS563208 连续模式 | 2.5 MHz，DCS-Control |
| 封装 | SOT-23-THN（DDC）6 脚 0.95 mm；另有 SOT-563（DRL）0.5 mm | SOT-23-THN（DDC）6 脚 0.95 mm | VQFN-16（RGT）3 × 3 mm，0.5 mm，带散热焊盘 |
| 外置件 | 电感（标称有效电感 1.0 µH）；输出电容最小 10 µF，示例 22 µF；同步整流 | 电感；同步整流 | 电感；同步整流 |
| 软启动 | 内部约 1 ms（EN 拉高到 VFB = 0.56 V） | 1.0 ms | 软启动脚可编程 |
| 布局示例 | §8.4.2 | §7.4.2 | §11.2 |

- TPS62A02PDDCR：订货附录写 SOT-23-THIN（DDC）6 脚，Active Production；引脚 1 EN、2 GND、3 SW、4 VIN、5 PG、6 FB；VIN、EN、PG 绝对最大 6.5 V。`笔记-未核对 V05`（TPS62A02 p.21、p.3、p.4） · 原文

## 低噪声 LDO

下表都是原文，出处 `笔记-电源 §2d`；状态来自 `TI产品页`。

| 项 | TPS7A20 | LP5907 | TLV755P |
|---|---|---|---|
| 状态 | Active | Active；规格书首页写更新的产品见 TPS7A20 | Active |
| 输入 | 1.6–6.0 V | 2.2–5.5 V | 1.45–5.5 V |
| 输出电流 | 300 mA | 250 mA | 500 mA |
| 噪声 | 7 µVrms（10 Hz–100 kHz，300 mA，无旁路电容） | 见下面“不一致” | 71.5 µVrms（ti.com 页面） |
| PSRR | 95 dB @ 1 kHz | 82 dB @ 1 kHz | 没读 |
| 压差 | 300 mA 时最大 140 mV（3.3 V 输出）；DBV 封装 145 mV | 250 mA 时典型 120 mV、最大 200 mV（DSBGA 条件） | 没读 |
| 封装 | SOT-23-5（DBV）0.95 mm；另有 X2SON-4（0.4 mm）和 DSBGA | SOT-23-5（DBV）0.95 mm；另有 X2SON、DSBGA | SOT-23-5（DBV）0.95 mm；WSON-6（DRV）0.65 mm；X2SON |
| 外置件 | 输入、输出各 1 µF 陶瓷，不需要旁路电容 | 输入、输出各 1 µF | — |
| 布局示例 | §7.4.2 | §7.4.2 | 有（含 DBV） |

- 定电压订货号：TPS7A2033PDBVR（3.3 V）、TPS7A2018PDBVR（1.8 V），“P” 为带输出放电的版本；LP5907MFX-3.3/NOPB、LP5907MFX-1.8/NOPB；TLV75518PDBVR（1.8 V）。`笔记-电源 §2d` · 原文
- TPS7A2033PDBVR、TPS7A2018PDBVR 在订货附录里是 SOT-23（DBV）5 脚，Active Production；附录渲染成图读（文字层会把这几行错配成别的封装）。`笔记-未核对 V05`（TPS7A20 p.45、p.42） · 原文
- SOT-23-5（DBV）的结到环境热阻：TPS7A20 187.1 ℃/W，LP5907 193.4 ℃/W；热信息表在文字层里有错位，按各自第一行的 DBV 列读。`笔记-电源 §2d` · 原文
- LP5907、TPS7A20 的启动时间在数百 µs 量级，短于 TPS62A02 约 1 ms 的软启动。`笔记-电源 §3` · 推断

## 背光 LED 的升压恒流驱动

下表都是原文，出处 `笔记-电源 §2e` `笔记-引脚复用 §6.5`；TI 的状态来自 `TI产品页`，LT3465 来自 `LT3465页`。

| 项 | TPS61169 | TPS61165 | LT3465（ADI） |
|---|---|---|---|
| 状态 | Active；页面提示新版 TPS923610、TPS923611（引脚不同） | Active；页面提示新版 TPS923611（30 V，1.8 A） | 页面显示 PRODUCTION，没写是否推荐新设计 |
| 输入 | 2.7–5.5 V | 3–18 V | 2.7–16 V |
| 输出、开路保护 | LED 串最高 38 V；OVP 36 / 37.5 / 39 V；内部开关 40 V | 38 V 开路 LED 保护 | 最大输出 30 V |
| 开关频率 | 1.2 MHz（0.75–1.5） | 1.2 MHz | 1.2 MHz（LT3465A 为 2.4 MHz） |
| 限流 | 1.2 / 1.8 / 2.4 A；Rds(on) 典型 0.35 Ω | 0.96–1.2 A | 没读 |
| 设电流 | FB 204 mV（188–220）；ILED = VFB / Rset（§7.3） | FB 200 mV；Rset = 200 mV / I | 没读 |
| 调光 | CTRL 脚 PWM，推荐 5–100 kHz，占空比 1–100 %，CTRL 低 > 2.5 ms 关断；不对 LED 电流斩波，无音频噪声 | CTRL 脚 PWM（推荐 6.5–100 kHz）或 EasyScale 单线数字 | 没读 |
| 封装 | SC70-5（DCK），0.65 mm，2.0 × 1.25 mm | SOT-23-6（DBV）0.95 mm，2.90 × 1.60 mm；WSON-6（DRV）2 × 2 mm，0.65 mm | TSOT-23-6 |
| 外置件 | 电感（推荐 4.7–10 µH）、肖特基二极管（耐压须超过 OVP）、输出电容 1–10 µF；内部补偿 | 电感、肖特基、COMP 电容（外部补偿） | 电感、肖特基 |
| 布局示例 | §7.5.2 | §11.2 | 没读 |

- TPS61169DCKR：订货附录写 SC70（DCK）5 脚，Active Production；封装图 DCK0005A 的脚距 0.65 mm。`笔记-未核对 V05`（TPS61169 p.18、p.21） · 原文

## 输入保护

- LM74700-Q1 理想二极管控制器（外置 N-MOSFET）：输入 3.2–65 V，反向耐压 −65 V，压降 20 mV，SOT-23-6（DBV）或 SOT-23-8；没有过压保护；规格书订货表写 Active。`笔记-电源 §2f` · 原文
- TPS2663x eFuse：4.5–60 V，绝对最大 67 V，6 A，31 mΩ；可配外置 N-FET 做反接保护；固定过压钳位 35 V / 39 V 的变体是 TPS26633 / TPS26635，可调过压切断是 TPS26630 / TPS26631；VQFN-24 4 × 4 mm 0.5 mm（RGE）或 HTSSOP-20（PWP）。`笔记-电源 §2f` · 原文
- TPS25947：输入 2.7–23 V，绝对最大 28 V。`笔记-电源 §2f` · 原文
- Vishay SMBJ 系列 TVS：SMBJ18A 的 VWM 18 V、VBR 20.0–22.1 V、IPP 20.5 A、最大钳位 VC 29.2 V；SMBJ24A 的 VWM 24 V、IPP 15.4 A、VC 38.9 V。`Vishay SMBJ p.2` `笔记-未核对 V06` · 原文

## KiCad 自带库

下面都是读 KiCad 10.0.8 库文件得到的，档为他厂。

- 有符号：`Regulator_Switching:TPS54202DDC`、`LMR33620ADDA/BDDA/CDDA`、`TPS62933`、`TPS62A02PDDC`、`TPS62A02DRL`、`TPS563201`、`TPS563208`、`TPS62130A`；`Regulator_Linear:TPS7A20xxxDBV`（1 IN、2 GND、3 EN、4 NC、5 OUT）、`LP5907MFX-3.3`、`LP5907MFX-1.8`、`TLV75518PDBV`；`Driver_LED:TPS61165DBV`（1 VIN、2 CTRL、3 SW、4 GND、5 COMP、6 FB）、`TPS61165DRV`、`LT3465`、`LT3465A`；`Power_Management:LM74700`（1 VCAP、2 GND、3 EN、4 CATHODE、5 GATE、6 ANODE）；`TPS26630RGE`、`TPS26631PWP`。`笔记-电源 §2` · 他厂
- 没有 `LMR51420` 的符号；`Regulator_Switching:LMR51430`（3 A，同封装）的引脚是 1 GND、2 SW、3 VIN、4 FB、5 EN、6 CB。没有 TPS61169 的符号，封装 `SOT-353_SC-70-5` 在。`笔记-电源 §2a` `笔记-电源 §2e` · 他厂
- 外设器件：没有 TLV320AIC3104（`Audio.kicad_sym` 里只有 TLV320AIC3100）、TCAN1042、IS42S32800J 的符号；有 LAN8742A、MCP2562、TPS62A02、TPS7A20、TPS61165 的符号。封装都在，含 `Texas_RHB0032E_VQFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm`、`SOIC-8_3.9x4.9mm_P1.27mm`、`RJ45_Wuerth_7499010211A_Horizontal`、`Hirose_FH12-40S-0.5SH_1x40-1MP_P0.50mm_Horizontal`、`microSD_HC_Hirose_DM3AT-SF-PEJM5`、`Jack_3.5mm_CUI_SJ-3523-SMT_Horizontal`。`笔记-未核对 V14` · 他厂
- LMR51420 规格书的引脚表（表 6-1）也是 1 GND、2 SW、3 VIN、4 FB、5 EN、6 CB。`笔记-未核对 V04`（SLUSEF6C p.3） · 原文
- `TPS62A02PDDC` 的引脚 1 EN、2 GND、3 SW、4 VIN、5 PG、6 FB，与规格书 DDC 引脚表一致；`TPS61165DBV` 与规格书 DBV 引脚表一致。`笔记-电源 §2b` `笔记-电源 §2e` · 他厂
- 封装：`Package_TO_SOT_SMD:SOT-23-6`、`SOT-23-5`、`SOT-563`、`SOT-583-8`；`Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias`；`Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm_ThermalVias`；`Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm`。都在。`笔记-电源 §2` · 他厂

## 以太网 PHY

- LAN8742A 的电源脚：VDDIO 是 1.8–3.3 V 的可变 I/O 电源，上电后与磁性电源一样须在标称值 ±10 % 内；VDD1A（模拟，通道 1）3.0–3.6 V；VDD2A（模拟，通道 2，同时给内部 1.2 V 稳压器供电）3.0–3.6 V。`LAN8742A 表 2.7` `LAN8742A §5.2` · 原文
- 单电源接法（图 3.23）：VDD1A 经铁氧体磁珠加 CBYPASS 供电；磁性中心抽头 2.25–3.6 V，单电源时与 VDD1A、VDD2A 同接 3.3 V，双电源时可 2.5–3.3 V（图 3.24）。`LAN8742A §5.2` `LAN8742A 图 3.23、3.24` · 原文
- VDDCR 是内部 1.2 V 稳压器的输出（默认开，REGOFF 悬空或接地），要 1 µF 并 470 pF 到地；图 3.20–3.24 里其他去耦只写 CBYPASS，没给数值。`LAN8742A 表 2.7` `LAN8742A 图 3.21` · 原文
- 外供 1.2 V 时，REGOFF 脚（与 LED1 共用）经上拉接 VDD2A，且 VDDIO 达到标称的 80 % 以后（3.3 V 时 2.64 V）才可给 VDDCR 加压。`LAN8742A §3.7.3` · 原文
- 上电：VDDIO、VDD1A、VDD2A 和磁性电源可以任意顺序上电，只要都在 tpon（最大 50 ms）内到工作电平；掉电各路在 tpoff（最大 500 ms）内降到 0；只有关掉内部稳压器时，VDDIO 须与 VDDCR 同时或晚于它。`LAN8742A §5.6.2`（表 5.10） · 原文
- 上电后必须硬件复位：全部电源到位后 nRST 再保持至少 25 ms（tpurstd）；低脉宽 ≥ 100 µs（trstia）；配置脚在释放前 ≥ 200 ns 建立（tcss）、释放后保持 ≥ 1 ns（tcsh）；nRST 释放必须单调。`LAN8742A §5.6.3`（表 5.11） · 原文
- 电流（含磁性，只有典型值）：REF_CLK 输出模式、稳压器开时，100BASE-TX 有流量 102 mA，10BASE-T 有流量 139 mA，复位态 31 mA；REF_CLK 输入模式 92 / 129 mA。`LAN8742A 表 5.5` `LAN8742A 表 5.3` `笔记-电源 §1.1` · 原文
- TI DP83825I：WQFN-24（RMQ）3.0 × 3.0 mm，焊盘间距 0.4 / 0.5 mm 混合（读封装图）；VDDA3V3 3.0–3.6 V；VDDIO 3.0–3.6 V 或 1.62–1.98 V；内部 LDO，不需要外部核心电源；VDDIO 要先于 VDDA3V3 上电；25 MHz 晶振，Leader 模式从 pin 2 输出 50 MHz 给 MAC；只有 RMII；Active（2026-01）。`笔记-引脚复用 §6.1`（p.3–5、8、18、92、96） · 原文
- DP83825I 的 VDDIO 在 1.8 V 档的绝对最大值是 2.1 V。`笔记-引脚复用 §10.1` · 原文
- TI DP83826E/I：VQFN-32（RHB）5 × 5 mm；供电同 DP83825I；MII 和 RMII；Active。`笔记-引脚复用 §6.1`（p.106） · 原文

## SD 卡电平转换

- TI TXS02612RTW：QFN-24 4 × 4 mm，0.5 mm（p.20）；VCCA、VCCB0、VCCB1 各 1.1–3.6 V，没有内置 LDO；SDIO 端口扩展器（一个主机口接两个 SD 口），时钟 ≤ 60 MHz；没有 STM32 的方向控制接口；Active（p.17）。`笔记-引脚复用 §6.3` · 原文
- TI TXS0206A：20 球 DSBGA，1.96 × 1.56 mm，0.4 mm（p.1）；VCCA、VCCB 各 1.1–3.6 V；没有 LDO、没有方向脚（自动方向，只有 EN）；到不了 SDR50、SDR104；Active（p.25）。`笔记-引脚复用 §6.3` · 原文
- NXP/Nexperia IP4856CX25/C：25 球 WLCSP，球距 0.4 mm；论坛说已 NRND 或停产。`笔记-引脚复用 §6.3` `搜索摘要` · 他厂
- ST ST6G3244ME：25 球 Flip Chip，0.4 mm；主机侧 1.62–1.98 V，卡侧 3.0–5.0 V；官网产品页已经没有。`笔记-引脚复用 §6.3` `搜索摘要` · 他厂

## CAN 收发器

- Microchip MCP2562FD：SOIC-8（1.27 mm）、3 × 3 DFN-8（0.65 mm）、PDIP-8；VDD（pin 3）4.5–5.5 V，VIO（pin 5）1.8–5.5 V；STBY（pin 8）悬空即待机，须由 GPIO 拉低。`MCP2562FD p.1、9、19、25` `笔记-引脚复用 §6.4` · 原文
- TI TCAN1042：SOIC-8（D）1.27 mm，VSON-8（DRB）3 × 3 mm；VCC 4.5–5.5 V；V 款的 VIO 3–5.5 V；全系列没有 3.3 V 单电源款；H、G、V 后缀的区别见规格书 p.1。`笔记-引脚复用 §6.4`（p.1、8） · 原文
- TCAN1042HGVDR（SLLSES7D）：订货附录写 SOIC（D）8 脚，Active Production；D 封装 V 款引脚 1 TXD、2 GND、3 VCC、4 RXD、5 VIO、6 CANL、7 CANH、8 STB（高电平待机）；TXD、STB 的内部上拉接到 VIO；VIO 3–5.5 V，VCC 4.5–5.5 V；SOIC 本体 4.90 × 3.91 mm。引脚与 MCP2562 逐位相同（MCP2562：1 TXD、2 VSS、3 VDD、4 RXD、5 VIO、6 CANL、7 CANH、8 STBY）。`笔记-未核对 V02`（p.33、p.5、p.21、p.29、p.1） · 原文
- TCAN1042 非 V 款的 RXD 高电平驱动到 VCC（约 5 V）。`笔记-引脚复用 §6.4`（p.21） · 原文
- TCAN1042 的电流：VIO 正常模式典型 90 µA、最大 300 µA；显性（60 Ω）典型 40 mA、最大 70 mA，隐性 1.5 / 2.5 mA；平均功耗 52 mW（500 kbps、25 % 显性），最坏平均 124 mW（5.5 V、1 Mbps、50 % 显性、50 Ω）。`笔记-电源 §1.1`（表 7.7） `笔记-电源 §1.4`（表 7.6、7.7） · 原文
- TI TCAN332/TCAN337：SOIC-8（1.27 mm）、SOT-23-8（DCN，0.65 mm，读封装图）；VCC 3.0–3.6 V，单 3.3 V；非 G 款 1 Mbps，G 款 5 Mbps；总线故障保护 ±14 V；Active。`笔记-引脚复用 §6.4`（p.5、33–35） · 原文
- TI ISO1042（隔离）：SOIC-8 宽体 DWV 或 SOIC-16 DW，1.27 mm；VCC1 1.71–1.89 V 或 2.25–5.5 V，VCC2 4.5–5.5 V；VCC2 显性电流最大 73.4 mA；隔离 5000 VRMS；5 Mbps FD；没有模式脚；Active。`笔记-引脚复用 §6.4`（p.5、9、36） · 原文
- TI SN6505B（隔离电源的推挽驱动）：SOT-23-6，0.95 mm；VCC 2.25–5.5 V；开关电流 1 A；参考电路是 3.3 V 输入、变压器 1:2.2、两颗 MBR0520L、TPS76350 稳到 5 V、100 mA；Active。`笔记-引脚复用 §6.4`（p.4、22、36） · 原文

## LCD 面板

- Rocktech RK043FN48H-CT672B（4.3 寸 480 × 272）：40 脚 FPC；逻辑 VDD 3.0 / 3.3 / 3.6 V；背光 VF 15.0 / 16.0 / 17.0 V，IF 典型 40 mA（没有最小、最大值），640 mW；24 位 RGB（RGB888 引脚）加 DCLK、HSYNC、VSYNC、DE、DISP；电容触摸 FT5336，I2C 加 INT、RESET。`RK043 §3.2` `笔记-引脚复用 §6.5`（p.4、6、11） · 原文
- RK043FN48H 的面板功耗写 T.B.D，触摸 IC 电流没给；规格书没有上电时序要求。`RK043 §3.1` `笔记-电源 §4.3` · 原文
- Innolux AT043TN24 V.7：背光 VL 25.2 / 27.9 / 31.5 V，IL 18 / 20 / 22 mA，典型 0.558 W；单颗 LED 绝对最大 IF 25 mA，反向 1.2 V；IVDD 典型 17 mA @ 3.3 V（没有最大值）。`AT043 §3.3` `AT043 p.6` · 原文
- AT043TN24 的上下电时序图 T1–T6：T1 0–10 ms，T2 0–100 ms，T3 ≤ 200 ms，T4 ≥ 160 ms，T5 ≥ 160 ms，T6 ≥ 1 ms；各 T 对应哪个事件没解读。`AT043 p.7` · 原文
- AT043TN24 的 V.1 背光是 19.8 V / 40 mA。`笔记-电源 §6` 第 8 条 `搜索摘要` · 他厂
- 两块面板的 40 脚：1–31、34、36 相同（1 背光阴极，2 背光阳极，3 GND，4 VDD，5–28 RGB，29 GND，30 CLK，31 DISP）；32/33 在 RK 上是 HSYNC/VSYNC，在 Innolux 上是 NC（DE 模式）；35 在 RK 是 GND，在 Innolux 是 NC；37–40 在 RK 是 RESET/INT/SCL/SDA（电容触摸），在 Innolux 是 X1/Y1/X2/Y2（四线电阻触摸）。`笔记-电源 §0` · 原文
- ST 官方板上这块屏换过的型号见 [ST 的 H7 官方板](st-reference-boards.md)。

## 摄像头传感器

- OmniVision OV5640（5 MP）：71 球 CSP，0.5 mm；AVDD 2.6 / 2.8 / 3.0 V，DVDD 1.425 / 1.5 / 1.575 V（有片内稳压器），DOVDD 1.71 / 1.8 / 3.0 V；XVCLK 6–27 MHz；DVP 10 位并行。`笔记-引脚复用 §6.5`（p.3、91、166、171） · 原文
- OV5640 已 EOL：Toradex 2019 年的通知（模块商的说法）。`笔记-引脚复用 §6.5` · 他厂
- OmniVision OV2640：38 脚 CSP2；AVDD 2.5 / 2.8 / 3.0 V，DVDD 1.24 / 1.3 / 1.36 V（片内稳压器，要 AVDD ≥ 2.65 V），DOVDD 1.71 / 2.8 / 3.3 V；8 / 10 位。`笔记-引脚复用 §6.5`（p.1、6、10） · 原文
- onsemi MT9V034（752 × 480 全局快门）：48 脚 CLCC 11.43 × 11.43 mm；VDD、VAA、VAAPIX 全部 3.3 V ± 0.3 V；SYSCLK 13–27 MHz；并行 10 位；订货型号大多标 DISCONTINUED 或 Last Shipments，没有 Active。`笔记-引脚复用 §6.5`（p.2、4、5） · 原文
- onsemi AR0130CS（1.2 MP 卷帘快门）：PLCC48 11.43 mm 或 iLCC48 10 mm；VDD 1.7 / 1.8 / 1.95 V（外供，没有片内稳压器），VDD_IO 1.8 或 2.8 V，VAA、VAA_PIX、VDD_PLL 2.5 / 2.8 / 3.1 V；12 位并行；多数型号 Obsolete。`笔记-引脚复用 §6.5`（p.32） · 原文
- onsemi AR0144（1.2 MP 全局快门）：ODCSP-69 或 IBGA-63；EVB 手册的标称值 VDDIO 1.8 或 2.8 V、VDD 1.2 V、VAA 2.8 V；型号多为 Lifetime、Last Shipments 或 Obsolete。`笔记-引脚复用 §6.5` · 原文

## 音频 codec

- TI TLV320AIC3104：VQFN-32（RHB）5 × 5 mm；AVDD（脚 25，DAC）2.7–3.6 V，标称 3.3 V；DRVDD（脚 18，ADC 和输出驱动）、DRVDD（脚 24，输出驱动）2.7–3.6 V；DVDD（脚 32，数字内核）1.525–1.95 V，标称 1.8 V；IOVDD（脚 7）1.1–3.6 V；Active（产品页和规格书订货附录一致）。`笔记-电源 §4.2`（表 7-1、8.3） `笔记-引脚复用 §6.6`（p.95） `笔记-未核对 V01` `笔记-未核对 V03` · 原文
- AIC3104 的 I2C 地址 0011000（0x18）；散热焊盘接 DRVSS。`笔记-未核对 V03`（SLAS510G p.45、p.5、p.92） · 原文
- AIC3104 典型电路（图 11-1）：AVDD、DRVDD、DVDD、IOVDD 各 0.1 µF 加 1 µF，AVDD 上另有 10 µF；图上写成 0.1 mF、1 mF，按量级读作 µF。`笔记-电源 §4.2` · 原文
- AIC3104 上电：规格书说器件对上电顺序极为宽容，最稳妥的顺序是先 IOVDD，再 AVDD 和 DRVDD（t1 最小 0），最后 DVDD（t2：AVDD 到 DVDD 0–5 ms；t3：IOVDD 到 DVDD 最小 0）；RESET 保持低直到所有电源稳定；模拟电源任何时候都不得低于 DVDD。`笔记-电源 §4.2`（§12，图 12-1，表 12-1，p.91） `笔记-未核对 V03` · 原文
- AIC3104 上电后必须硬件复位：RESET 脚拉低至少 10 ns；建议在 RESET 脚和 DVSS 之间加至少 1 nF 的电容。`笔记-未核对 V03`（SLAS510G p.22，§10.3.1） · 原文
- AIC3104 的电流（表 8.5，只有典型值）：立体声 DAC 到单端耳机、无信号时 IDRVDD + IAVDD 6.7 mA，DVDD 2.3 mA；立体声 ADC 录音 48 ksps 时 4.31 mA，DVDD 2.45 mA；PLL 开另加 1.4 mA，DVDD 另加 0.9 mA；没有单独的 IOVDD 电流。`笔记-电源 §1.2` `笔记-电源 §1.3` · 原文
- AIC3104 输出：每路最大输出功率 16 Ω 时 30 mW、32 Ω 时 15 mW；耳机最小负载 16 Ω，线路输出最小负载 10 kΩ。`笔记-电源 §1.2`（§8.5、§10.3.7、表 8.3） · 原文
- Cirrus WM8994（ST H743I-EVAL、H747I-DISCO 用 WM8994ECS）：72 球 W-CSP 4.5 × 4.0 mm，0.5 mm；AVDD2、CPVDD、LDO2VDD 必须外供 1.71–2.0 V（合计约 2–3 mA）；AVDD1、DBVDD、SPKVDD 可用 3.3 V；内部 LDO 可产生 AVDD1 和 DCVDD；cirrus.com 标 Active。`笔记-引脚复用 §6.6`（p.1、12、31、361） · 原文
- NXP SGTL5000：QFN-20 3 × 3 mm（只有 I2C）、QFN-32 5 × 5 mm；VDDA、VDDIO 1.62–3.6 V；VDDD 新设计要外供 1.1–2.0 V（推荐 1.2 V）；NXP 页标 Active。`笔记-引脚复用 §6.6`（p.6、14） · 原文
- Cirrus CS43L22 / CS42L51：QFN-40（6 × 6 mm，0.5 mm）/ QFN-32；VA、VD、+VHP 最大 2.63 V，3.3 V 不能直供（约 8 mA）；官网标 Discontinued。`笔记-引脚复用 §6.6`（p.10、19） · 原文

## 异步 SRAM

- ISSI IS61WV102416BLL（1M × 16，H743I-EVAL 用 -10MLI-TR）：读到的 Rev G 是 48 球 mini BGA 9 × 11 mm、0.75 mm，或 48 脚 TSOP Type I、0.5 mm；单 VDD 2.4–3.6 V，没有 VDDQ；A0–A19，单个 CE、OE、WE、LB、UB。新版 IS61/64WV102416FBLL 才有 6 × 8 mm BGA 和 54 脚 TSOP II。`笔记-引脚复用 §6.7` · 原文
- ISSI IS61WV25616BLL（4 Mb）：44 脚 TSOP II 0.8 mm；48 球 BGA 6 × 8 mm、0.75 mm；单 VDD 2.4–3.6 V；A0–A17。`笔记-引脚复用 §6.7` · 原文
- Infineon CY62157EV30（8 Mb，512K × 16）：44 脚 TSOP II 0.8 mm、48 球 VFBGA 6 × 8 mm 0.75 mm、48 脚 TSOP I；VCC 2.2–3.6 V（典型 3.0 V）；A0–A18；45 ns；官网标 “active and preferred”，至少供货到 2033 年。`笔记-引脚复用 §6.7` · 原文

### 不一致

- LP5907 的噪声：首页写 < 6.5 µVrms（条件笔记没记） `笔记-电源 §2d` · 电气表里 IOUT = 1 mA 时典型 10 µVrms `笔记-电源 §2d`
- MCP2562FD 的数据速率：p.1 写到 8 Mbps `MCP2562FD p.1` · p.3 只保证到 5 Mbps `MCP2562FD p.3`
- TLV320AIC3104 的 RθJA，同一份规格书里：绝对最大额定值表写 44 °C/W `笔记-未核对 V03`（SLAS510G p.7）· 表 8.4 写 31.9 °C/W `笔记-未核对 V03`（SLAS510G p.8）

## 未核对

### 资料里没有（已搜过）

- LAN8742A 的 CBYPASS 数值：图 3.20–3.24 没给。`笔记-电源 §4.1`
- RK043FN48H 的 FPC 脚距在规格书文字里没有；“RGB565 只接高位”的接法规格书里没找到。`笔记-引脚复用 §6.5` `笔记-未核对 U16`
- TLV320AIC3104 的 IOVDD 单独电流、LAN8742A 的最大电流：规格书没给。`笔记-电源 §1.1`

### 还没核对

- TPS61165 的 OVP：笔记-电源 §2e 写 37–38 V，笔记-引脚复用 §6.5 写 37 / 38 / 39 V。待对原文。
- TPS563201 的 UVLO，TLV755P 的 PSRR 和压差，LT3465 的设电流、调光、补偿：没读。`笔记-电源 §6` 第 11 条
- 各规格书的“推荐布局图”只确认有这一节，没审内容；各 DC-DC 的纹波、效率、热没算。`笔记-电源 §6` 第 13、14 条 `笔记-未核对 U09`
- KiCad 库的符号和封装只核了存在和引脚号，没核焊盘尺寸，也没逐个看引脚电气类型。`笔记-电源 §6` 第 17 条 `笔记-未核对 U06`
- LAN8742A 官方现行规格书（Microchip DS00002400）没读到，用的是 2013 年的 SMSC 镜像；VDD 各脚范围、strap 脚、REFCLKO 模式的时序、QFN-24 的脚距（记忆是 0.5 mm）和推荐焊盘、在产状态都没对现行版。`笔记-未核对 U01` `笔记-引脚复用 §6.1`
- USB3320C 的规格书没拿到：VDD1.8 是 PHY 内部稳压器的输出还是要外供、封装（搜索转述 QFN-32 5 × 5 mm）、REFSEL 频率表、生命周期。`笔记-引脚复用 §6.2` `笔记-引脚复用 §10.2` 第 11 条
- KSZ8081RNA 的参数（QFN-24 4 × 4 mm，单 3.3 V，VDDIO 1.8 / 2.5 / 3.3 V，内部 1.2 V）全是搜索转述。`笔记-引脚复用 §6.1`
- IP4856 的规格书、封装尺寸、生命周期没拿到；ST6G3244ME 全部是搜索转述，论坛对生命周期说法矛盾。`笔记-引脚复用 §10.2` 第 12 条
- MCP2562FD 只读到 2014 年的 Rev A；TCAN1042 非 Q1 基础款能不能订没查到。`笔记-引脚复用 §10.2` 第 11、13 条
- 面板规格书都是非官网镜像：采样沿和时序图没读清；Innolux 只读了 V.7（版本之间背光差很大）；FPC 脚距 0.8 mm 只有外形图一处依据。`笔记-未核对 U16`
- OV5640、OV2640 不是官网版本，官网状态没查；AR0144 的完整规格书没拿到；WM8994 的 DBVDD 写法来自后继型号的记忆。`笔记-引脚复用 §10.2` 第 15、16 条
- ISSI 的两份 SRAM 规格书是第三方镜像，生命周期没查；IS61/64WV102416FBLL 与 BLL 是否引脚兼容没核。`笔记-引脚复用 §10.2` 第 14 条
- LM74700-Q1 只看了规格书订货表，没看产品页。`笔记-电源 §6` 第 12 条
