# 差分对

不跟着某个接口走的差分对通则：对内偏差补在哪、补成什么形状、谁不许补，以及差分对的层、出 BGA、换层过孔和回流地过孔。DDR3 的 DQS、CLK 的要求和官方板实测在 [DDR3 走线](ddr3-routing.md) 的差分对（DQS、CLK）一节；KiCad 怎样识别差分对、DRC 怎样算、走线器的几何另页。整理于 2026-11-30。

本页没有标准类资料，所有资料都算他厂。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| SPRACP4A | TI《Jacinto 7 High-Speed Interface Layout Guidelines》SPRACP4A，网页版 | A 版 | 章节号 | 逐字（网页） |
| SPRAAR7 | TI SPRAAR7J《High-Speed Interface Layout Guidelines》（USB3、PCIe 等） | J 版，2023-02 | 章节号、图号 | 抽出的文字层 |
| SNLA426 | TI SNLA426（DS320PR1601 的布局指南），网页版 | 版本未写 | 章节号 | 第 17 节逐字（网页）；“起点处补偿”那节网页摘要 |
| DS250DF230 | TI DS250DF230 数据手册，网页版 | 版本未写 | 章节号、条目号 | 逐字（网页） |
| AN5122 | ST AN5122《STM32MP1 Series DDR memory routing guidelines》 | Rev 3，2019-02 | 章节号 | 抽出的文字层 |
| AN5097 | NXP AN5097《Hardware and Layout Design Considerations for DDR4 SDRAM Memory Interfaces》 | Rev 1，2016-07 | 出处未写页码 | 抽出的文字层 |
| AN958 | Intel/Altera AN 958《Board Design Guidelines》，网页版（683073） | current | 章节号 | 逐字（网页） |
| Agilex7 | Intel Agilex 7 PCB 指南 “PCB Traces” 网页（683864） | current | 网页 | 网页摘要（原页重定向，没取到） |
| Agilex5 | Intel Agilex 5 PCB 指南 | 版本未写 | 出处未写页码 | 网页摘要 |
| Altium | Altium Designer 文档 “Length Tuning” 网页 | current | 网页 | 逐字（网页） |
| Cadence 博客 | Cadence PCB 博客 “2025 Differential Pair Length Matching Guidelines” | 2025 | 网页 | 网页摘要（正文没取到） |
| Cadence 电子书 | Cadence 电子书（书名笔记没写） | 版本未写 | 出处未写页码 | 网页摘要 |
| Copperhead | copperhead.sh “diffpair-meanders” 仿真文章 | 版本未写 | 网页 | 逐字（网页） |
| AtlasPCB | AtlasPCB 博客 “PCB impedance matching differential pairs” | 版本未写 | 网页 | 网页摘要；数字是否出自这一篇没有核对 |
| Microchip | Microchip 高速布局网页 | 版本未写 | 出处未写页码 | 网页摘要 |
| IEEE EMC | IEEE EMC 学会通讯 Winter 2011 “Design Tips” | 2011 | 网页 | 网页摘要 |
| 笔记-差分工具 | `research/diff-pair-tooling@ce31cbe:docs/research/diff-pair-tooling.md` | 2026-11-26 | 小节号 | 逐字 |
| 笔记-坑单 | `research/highspeed-pcb-pitfalls@81ec0cc:docs/research/highspeed-pcb-pitfalls.md` | 2026-11-26 | 条目号 | 逐字 |
| 笔记-通用 | `research/bga-ddr-fanout-general-practice@7914b9f:docs/research/bga-ddr-fanout-general-practice.md` | 2026-12-04 | 小节号 | 逐字 |
| Mentor | Mentor Graphics（Charles Pfeil）《BGA Breakout Challenges》，IPC APEX 2007 | 2007 | 节名 | 笔记-通用读 PDF 文字层 |
| JLC 博客 | 嘉立创博客《Effective Escape Routing Strategies for High-Density BGA Success》 | 无日期 | 节名 | 网页文字（笔记-通用） |

## 补不补、补在哪

- “When matching the intra-pair skew of the high-speed signals, add serpentine routing to match the lengths as close to the mismatched ends as possible” `SPRACP4A §2.3` · 他厂
- 对内补偿用蛇形，尽量靠近失配的一端。`SPRAAR7 §2.3`（图 2-5） · 他厂
- 不匹配要在它出现的差分线段的起点处补偿。`SNLA426`（出处未写页码） · 他厂
- 小标题 “intrapair deskew close to the skew-happening location”；从发送端开始、在接收端结束，偏差一出现就补。`Agilex7` · 他厂
- 紧耦合的对在引脚处补偿；松耦合的对用分开再回来的形状。`AN958 §5.1.5.3` · 他厂
- 补在较短一根上，最好放在长度开始分叉的拐角处或附近。`Cadence 博客` · 他厂
- 对内用 “Within Differential Pair Length” 约束，只调较短那根；静态相位匹配可以加在较短那根的任意位置，动态相位匹配通常沿较短那根多点添加；自动对内调整用锯齿（Sawtooth）样式，以减少对阻抗平衡的扰动。`Altium` · 他厂
- 放在偏差源之后。`AtlasPCB` · 他厂
- “Intra-pair length equalization is not allowed”；对内间距保持不变；对的长度取 P、N 的平均。原文没有说原因。这是 DDR 的布线指南。`AN5122 §5.2` · 他厂
- U 形弯的 16 Gb/s 差分对，openEMS 仿真 140 次：等长补偿只去掉弯产生的偏差的 44–75%；补在弯处比补在发送端好（61% 对 53%）；把整对绕出去完全不能减小对内偏差。只有一种线宽和间距，作者说结论不是普适的。`Copperhead` · 他厂
- 几家指南的共同点是补在较短一根、靠近不等长的来源（出焊盘的扇出、弯、过孔），不拖到链路尾部。依据：`SPRACP4A §2.3` `SPRAAR7 §2.3` `Agilex7` `Cadence 博客` `Altium`；归纳见 `笔记-差分工具 §7.1`。· 推断

### 不一致

- 补不补：补，靠近失配端 `SPRACP4A §2.3` `SPRAAR7 §2.3` · 对内不许补 `AN5122 §5.2`
- 补在哪：靠近失配处 `SPRACP4A §2.3` `SPRAAR7 §2.3` `Agilex7` · 静态相位匹配可加在较短那根任意位置 `Altium`

## 补偿的形状和尺寸

- 蛇形长度至少 3 × W 或 3 × RPH，取大者；蛇形会把紧耦合变成松耦合；可加宽线补阻抗。`SNLA426 §17` · 他厂
- 另一节写蛇形应避免。`SNLA426`（出处未写页码） · 他厂
- 蛇形用 45° 弯；高速时两线不要在任何地方互相平行。`AN958 §5.1.5.3` · 他厂
- 蛇形长度小于 100 mil，用 45° 弯或圆弧。`Agilex5` · 他厂
- 蛇形段之间间距 ≥ 4 × 线宽（防自串扰），幅度 ≥ 2 × 线宽。`AtlasPCB` · 他厂
- 少而宽的凸起比多个小凸起好（每个凸起的效率 0.74 对 0.44）；凸起之间的间距压到最小间距规则会损失 16–24 个百分点。`Copperhead` · 他厂
- 自动对内调整用锯齿样式。`Altium` · 他厂
- 官方 DDR 参考板上的凸起形状和尺寸：见 [DDR3 走线](ddr3-routing.md) 的差分对（DQS、CLK）一节。

## 对内偏差的容差

- 对内偏差 < 5 mil。`Microchip` · 他厂
- DDR 的 DQS、CK 各家数值：见 [DDR3 走线](ddr3-routing.md) 的差分对（DQS、CLK）一节。

## 层、线宽和出 BGA

- P、N 不要分到两层。这是 DDR4 文档。`AN5097`（出处未写页码） · 他厂
- 出 BGA 后保持线宽不变。`SPRAAR7 §3.2` · 他厂
- 差分对尽量走顶层或底层、旁边有地层；不建议高速差分走带状线。`SPRAAR7 §3.2` · 他厂
- 差分对出 BGA 在离封装 0.25 in（6.35 mm）内完成，偏离对称的段尽量短。`SPRAAR7 §3.3` · 他厂
- 出封装后、到连接器之前，一对差分线离别的差分对不要近于 30 mil（多种高速接口之间的串扰要求）；有条件时尽量拉开对与对的间距。`SPRAAR7 §3.4` `SPRAAR7`（拉开对间距那句笔记-通用读作 p.9） · 他厂
- 1 mm 球距的差分规则例：线宽 0.1、对内 0.15、对间 0.3 mm。对齐或错开排的微孔、埋孔会破坏球焊盘处原有的对称；为加大不同差分对埋孔之间的距离把扇出过孔错开排，信号层从 4 层变成 6 层。`Mentor 节 Stackup and Via Models` `Mentor 节 Fanout Via Patterns` `Mentor 节 Signal Integrity` · 他厂
- 一对的两根走相邻、对称的过孔以保持耦合；过孔放得不对称会造成对内偏差。`JLC 博客` · 他厂
- 弯角 > 135°；图上标了 1.5 × 和 5 × 线宽，含义从文本里读不出来。`SPRAAR7 §3.11` · 他厂
- 两条线下面的玻纤和树脂比例不同会产生对内偏差；办法有把图形旋转 10°–35°、走之字形、选 1080 / 2116 这类更密的玻纤布。TI 的例子是 USB3 速率。`SPRAAR7 §2.1` · 他厂

## 换层过孔和回流地过孔

- 每根成员的过孔数相同，尽量等间距。`SPRAAR7 §3.9` · 他厂
- 高速信号的过孔反焊盘越大越好，30 mil（0.76 mm）有明显好处。`SPRAAR7 §3.8` · 他厂
- 过孔残桩 < 15 mil，更长的要背钻。`SPRAAR7 §3.6` `SPRAAR7 §3.7` · 他厂
- 信号全程保持同一个 GND 参考；换不了就把两层 GND 用过孔连起来，缝合过孔对称放，离信号换层过孔中心 ≤ 200 mil，越近越好。`SPRAAR7 §2.4`（图 2-11） · 他厂
- “If vias are used for the high-speed signals, the ground via must be implemented adjacent to the signal via. For differential pair, the typical via configuration is ground-signal-signal-ground.” 没有距离数字。`DS250DF230 §11.1 第 7 条` · 他厂
- 回流地过孔在 1–2 mm 以内，差分对换层尤其要紧。`Cadence 电子书` · 他厂
- 把参考地过孔从不对称位置移到对称位置，共模转换降了 40 dB 以上；只有一个例子。`IEEE EMC` · 他厂
- 官方 DDR 参考板的过孔对间距和旁边的地过孔：见 [DDR3 走线](ddr3-routing.md) 的差分对（DQS、CLK）一节。

## 未核对

### 资料里没有（已搜过）

- 权威、统一、带尺寸数字的对内补偿标准。
- “凸起长度不超过线宽若干倍、高度不超过间距若干倍”这类比例的一手出处。
- P、N 两个换层过孔放在同一层对上、换层前后走线对称：笔记作者认为是常识，没找到带数字的一手出处。
- 回流地过孔距离的可靠一手数字。
- 玻纤效应在 DDR3 速率下要不要紧。

### 还没核对

- SNLA426 的 “RPH” 是什么。
- SNLA426 “起点处补偿”、Agilex 7、Agilex 5、Cadence 博客和电子书、AtlasPCB、Microchip、IEEE EMC 的原文：只看到搜索摘要。
- 笔记-差分工具 §7.3 里“TI 某文档：200 mil 以内”没写是哪份文档，本页没收；可能就是 SPRAAR7 §2.4。
- AN5122 §5.2 为什么不许对内补：原文没写，笔记作者也没有解读。
