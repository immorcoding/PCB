# KiCad 的规则和 DRC

KiCad 自定义规则（`.kicad_dru`）和 DRC 实际怎样表现：规则文件写错时、规则和网络类模式的匹配和优先、`length` / `skew` / `via_count` 在命令行 DRC 里怎么量、规则区条件和线宽切换、差分对的识别、约束和耦合的算法、交互式布线器的差分对和长度调整几何、pcbnew Python 能拿到什么。现成的第三方工具见 [现成的 KiCad 工具（差分对、等长、布线）](kicad-external-tools.md)；对内补偿放哪、凸起尺寸这类与厂商无关的说法见 [差分对](diff-pair.md)。整理于 2026-11-30。

本页的原文指 KiCad 自己的手册。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| 笔记-长度规则 | `research/kicad-length-rules@7fb2206:docs/research/kicad-length-rules.md`，夹具和报告在同一提交的 `docs/research/kicad-length-rules/`（`lentest/`、`areatest/`、`tuning/`） | 2026-11-16；KiCad 10.0.8，Windows 11 | 笔记小节 `§`、实验号（E01、b05、q03 等）；夹具文件写 `docs/research/kicad-length-rules/` 下的相对路径 | 实验：作者在自建夹具板上跑 `kicad-cli pcb drc` 和 pcbnew Python，报告原文入库；【源码】读 10.0.8 标签源码，没跑；【手册】读 docs.kicad.org 10.0 PCB Editor 手册 |
| 笔记-差分工具 | `research/diff-pair-tooling@ce31cbe:docs/research/diff-pair-tooling.md` | 2026-11-26；KiCad 10.0.8 | 笔记小节 `§`；笔记里给的源码文件和行号照抄 | 全篇没有运行 KiCad：读 10.0.8 标签源码、手册（带锚点）、本机 `pcbnew.py` |
| 笔记-差分DRC | `research/diff-pair-drc@269bf94:docs/research/diff-pair-drc/README.md`，报告在同一提交的 `results/` | 2026-11-26；KiCad 10.0.8，Windows 11 | 用例号（E1A、E2C 等）、规则套（rs1–rs5）、`results/summary.txt` | 两层夹具板，坐标为整数 nm，五套规则各跑一次 `kicad-cli pcb drc`，JSON 原文入库；同一套跑两遍，94 个报告值逐个相同 |
| #44 | GitHub issue immorcoding/PCB#44“实测 KiCad 的差分对 DRC：五个小板实验”的结果评论 | 2026-11-26，已关闭；KiCad 10.0.8 | 实验号 E1–E5 | 笔记-差分DRC 的摘要，同一批运行 |
| 规则说明 | `main@c089bc0:docs/design-rules.md` 的“已知陷阱”“验证记录（2026-11-12，KiCad 10.0.8）”两节 | 2026-11-12 起陆续记；KiCad 10.0.8 | 小节名 | 项目在测试板和实际板（四层板、H743 铜皮原型）上踩到的现象，没有附报告原文 |
| 规格档A | `main@f99f491:docs/rule-profiles/A-general.md` 的“已知陷阱（四层板上新踩的）” | 2026-11-12 记（最早见 `be4fab2` 的 `docs/design-rules.md`）；KiCad 10.0.8 | 列表名 | 逐字；记的是四层板 `steval_fcu001v2` 上踩到的现象 |
| #69 | GitHub issue immorcoding/PCB#69 的 PR #116；夹具和检查在 `main@e1bf77c:Tools/KiCadDesignTools/tests/len_rules/`（`6layer_pairs_die/`、`check.py`），记录在 `docs/tools.md` K61 | 2026-11-30；KiCad 10.0.8，Windows 11 | 条目号 K61 | 夹具板上跑命令行 DRC；只有这一块夹具板、一对线 |
| 笔记-6层 | `research/jlc-6layer-capability@33905cb:docs/research/jlc-6layer-capability.md` | 2026-11-15 | 小节 | 逐字 |

## 规则文件写错时

- 命令行 DRC 里，下面这些错会让**整个 `.kicad_dru` 被静默跳过**：括号缺一个、约束名拼错（`lenght`）、数值不带单位（`(max 52)`）、条件里用单个 `=`、规则行尾跟 `#` 注释。不报任何信息，DRC 照常出报告，退出码 0。 `笔记-长度规则 §3.2 b05 b06 b08 b09 b11` · 实测
- 约束名拼错（`clearence`）和行尾 `#` 注释让整个文件失效，项目在实际工程里也遇到过（2026-11-12）。 `规则说明 已知陷阱` · 实测
- 单独占一行的 `#` 注释不影响加载（b12 的规则文件第二行就是一行注释，文件照常加载）。 `笔记-长度规则 lentest/rules/b12_degree_unit_on_skew.kicad_dru、lentest/results/e10_broken_rules.txt` · 实测
- 下面这些错**文件照常加载，只是那条规则什么都匹配不到**，同样没有任何信息：网络类名拼错（`'SDRAMM'`）、网络名漏了开头的 `/`、函数名拼错（`hasNetclas()`）、属性名拼错（`NetClas`）。 `笔记-长度规则 §3.2 b01–b04` · 实测
- 规则区名拼错（`'bgaa'`）也是静默：规则不命中，所有线落回通用规则。 `笔记-长度规则 §6.2 q08` · 实测
- 单位前有空格（`(max 52 mm)`）照常生效，等同 `52mm`。 `笔记-长度规则 §3.2 b07` · 实测
- `track_angle` 的角度不带单位：`(min 135)` 生效，写 `135deg` 整个文件失效。 `规则说明 已知陷阱` · 实测
- `skew` 上写角度单位 `(max 2.5deg)`：文件照常加载，报告里的上限是 `3.000e-06 mm`，13 根网络被报。 `笔记-长度规则 lentest/results/b12_degree_unit_on_skew.rpt` · 实测
- `min_resolved_spokes` 直接写数字 `(constraint min_resolved_spokes 2)` 生效，写 `(min 2)` 整个文件失效。 `规则说明 已知陷阱` · 实测
- 手册说规则有错时 DRC 不能运行；笔记作者指出这是界面里的情形，命令行见上面几条。 `笔记-长度规则 §3.2` · 原文
- 解析器里 `within_diff_pairs` 只接受用在 `skew` 上，用在别的约束上报“within_diff_pairs option invalid for constraint type”（依据：`pcbnew/drc/drc_rule_parser.cpp`）。命令行里这个错是否同样整文件静默，没测。 `笔记-差分工具 §2.2` · 推断

## 规则的匹配和优先

- 后面的规则优先：类规则在前、单根网络的例外在后时例外生效；两条对调后例外被盖掉。 `笔记-长度规则 §2.4 E09` · 实测
- 手册的说法：从最后一条规则往前判，命中即停。 `笔记-长度规则 §2.4` · 原文
- `length` 规则只和 `length` 规则竞争，`skew` 只和 `skew` 竞争：同一批网络上一条 `length`、一条 `skew` 同时生效，各报各的。 `笔记-长度规则 §2.4 E08` · 实测
- 条件写 `A.NetClass == 'X'`、`A.hasNetclass('X')`、`A.NetName == '/SDRAM_D*'`（带通配）三种，在命令行里结果相同。 `笔记-长度规则 §3.1 E02` · 实测
- 网络类的分配取自 `.kicad_pro` 的 `net_settings.netclass_patterns`，命令行里照常生效。 `笔记-长度规则 §3.1` · 实测
- 按名字模式分配网络类时，`+3V3` 自动进了模式所指的电源类。 `规则说明 验证记录` · 实测
- 网络类的名字模式只认 `*`：`*MOTOR?_N`、`*USB_D[+-]` 这类带 `?`、`[]` 的写法不报错，也不匹配，网络留在 Default 类；表现是电机线被 `signal_width` 报过宽、USB 的等长规则不触发。 `规格档A 已知陷阱` · 实测
- 模式 `VBAT*` 也把 `VBAT_SENSE` 归进了电源类，这根采样线按电源类的线宽下限检查。 `规格档A 已知陷阱` · 实测
- 条件里的属性名不区分大小写（`A.netclass` 也行）。 `笔记-长度规则 §3.1 b10` · 实测
- 网络名带层次前缀：顶层网络是 `/SDRAM_D0`，写 `'SDRAM_D*'` 匹配不到。 `笔记-长度规则 §3.1 b02` · 实测
- 一条 `length (max …)` 或 `via_count (max …)` 规则按网络类命中整类网络，逐网络判。 `笔记-长度规则 §0 1d、§2.3 E02` · 实测

## 长度和过孔数（`length`、`via_count`）

- 命令行 DRC 报 `length`：每根网络一个总长 = 走线 + 过孔穿过的层间高度 + 焊盘的 pad-to-die；整根网络的所有分支都加进去。 `笔记-长度规则 §2.1 E01` · 实测
- 直线和圆弧都按几何算，和解析值一致到报告的 4 位小数（圆弧试了 30°、90°、225°、340°、5°，半径 0.25–100 mm）。 `笔记-长度规则 §2.1 E01` · 实测
- 过孔只算信号实际用到的两层之间的高度：同样的通孔，走 F→In1 每个 0.1426，F→In2 每个 0.5578，F→In4 每个 1.2882，F→B 每个 1.4308（该夹具的叠层故意取互不相同的介质厚度）。 `笔记-长度规则 §2.1 E01` · 实测
- 高度的算法在 `BOARD_STACKUP::GetLayerDistance`：F.Cu、B.Cu 和中间的内层铜按整层厚度，作为端点的内层铜只算一半；按夹具叠层核对 F→In1 = 0.035 + 0.1 + 0.0152/2 = 0.1426，和实测一致。 `笔记-长度规则 §2.1` · 推断
- 板文件里没有叠层块时，KiCad 用自己生成的默认叠层（`BuildDefaultStackupList`），过孔高度和真实叠层不同：夹具上每根网络差 0.07–0.37 mm。 `笔记-长度规则 §2.2 E04` · 实测
- `use_height_for_length_calcs` 关掉后过孔长度为 0，pad-to-die 仍计入。 `笔记-长度规则 §2.2 E04` · 实测
- 同一开关关掉后 `via_count` 规则一根都不报（开着时正确报出），没有任何提示。源码里过孔数只在开关开着时累计。 `笔记-长度规则 §2.2 E05` · 实测
- pad-to-die 计入 `length`：两端焊盘填 3.0 和 1.5 的网络多出 4.5；单端填 `die_length` 1.0 的网络长 11.0000。 `笔记-长度规则 §2.1 E01；笔记-差分DRC E3A` · 实测
- 走线端点在焊盘中心时，焊盘内那段照算（直线网络正好 50.0000）。 `笔记-长度规则 §2.1 E01` · 实测
- 焊盘里有折线时，盘内那段按“焊盘中心到出盘点的直线”折算：(0,0)→(0.25,−0.25)→(0.5,0)→(10,0) 几何 10.2071，0.6 mm 焊盘里 DRC 量 10.1434；同样的折线、拐点在 0.3 mm 焊盘外时量 10.2071。 `笔记-差分DRC E3B E3C` · 实测
- DRC 调用长度计算时 `OptimiseVias`、`MergeTracks`、`OptimiseTracesInPads` 全开、`InferViaInPad` 关（依据：`pcbnew/length_delay_calculation/length_delay_calculation.cpp` 的 `CalculateLengthDetails`）。 `笔记-差分工具 §3.2` · 推断
- 走线端点落在过孔盘内时，从盘边（线与盘的交点）算起，盘内部分不计（依据：`OptimiseTraceInVia`、`clipLineToVia`）。这条和下面“还没核对”里的读数对不上。 `笔记-差分工具 §3.2` · 推断
- 整网带一根 5 mm 悬空短桩时总长 55.0000；用 `A.fromTo('J1-16','J2-16')` 只量焊盘到焊盘的路径，得 50.0000。 `笔记-长度规则 §2.1 E10e` · 实测
- `fromTo` 取路径上的走线、过孔、焊盘（含过孔高度）。跨串联电阻写一个 `fromTo` 什么都不命中；电阻两侧分开写才分别得到两段长度。DRC 逐网络量，不跨电阻。 `笔记-长度规则 §2.4 E10` · 实测
- 手册的串阻例子也是两侧分开写 `fromTo`。 `笔记-长度规则 §2.4` · 原文
- 手册：长度调整工具算长度时把路径优化成焊盘间最短，Net Inspector 只是简单求和；Net Inspector 的“Via Length”是每个过孔的整板高度。 `笔记-差分工具 §3.2（手册 #length_tuning_pitfalls_and_tips、#net-inspector）` · 原文
- 手册：pad-to-die 在焊盘属性里设，写进板文件的 `(die_length …)`；KiCad 10 另有 `(die_delay …)`；它会被长度调整工具和 Net Inspector 加到走线长度上；规则里有属性 `A.Pad_To_Die_Length`。 `笔记-差分工具 §3.3` · 原文
- `length` 和 `skew` 可以写时间单位 `ps`，同一约束里不能混用长度和时间；写时间单位时比较的是延迟，需要板设置里有每层传播延迟的调整配置（tuning profile）。 `笔记-差分工具 §2.2（手册 #setting_target_delay）` · 原文

## `skew`（不带 `within_diff_pairs`）

- 一条规则命中的所有网络是一组，基准是组内最长的那根；每根的 skew = 自己 − 最长，`abs(skew) > max` 报错。报告里带“网络目标长度 …（网络名 …）”指出基准。 `笔记-长度规则 §2.3 E03` · 实测
- 例：组 {SDCLK 50.828、D0 50.000、D2 53.425}，`skew (max 2.5mm)` 报 SDCLK（−2.596）和 D0（−3.425），不报 D2。 `笔记-长度规则 §2.3 E06` · 实测
- 基准不能指定；`min` 不用在基准本身上；`opt` 是 skew 调整工具的目标，缺省取 `min`，再缺省为 0（依据：`pcbnew/drc/drc_test_provider_matched_length.cpp`、`drc_rule_parser.cpp`）。 `笔记-长度规则 §2.3；笔记-差分工具 §2.2` · 推断
- 一条 `length (min …)(opt …)(max …)` 规则对它命中的每根网络用同一个窗口：组内越界的网络被报，窗口内的不报。 `笔记-长度规则 §2.3 E07c` · 实测
- `length` 的 `opt` 是界面里长度调整工具的默认目标长度。 `笔记-长度规则 §2.3` · 原文

## 规则区条件和线宽切换

夹具：规则区 `bga` 为 x 0..20、y 0..20 的矩形，板级最小线宽 0.1016，线宽 0.09 / 0.1016 / 0.05 的直线和圆弧，区内、区外、跨边、在边上换宽各几根。

- `A.intersectsArea('bga')`：线的任何部分碰到区就算区内，跨边的线算区内。 `笔记-长度规则 §6.2 q02 q03` · 实测
- 在区边上换宽的线：从边上开始、区外那一段的圆头伸进区里半个线宽，也被 `intersectsArea` 命中；换宽点在边外 1 mm 和边外 0.06 mm 的不命中。 `笔记-长度规则 §6.2 q03 a7–a9` · 实测
- `insideArea` 和 `intersectsArea` 结果完全一致；手册标它已弃用。 `笔记-长度规则 §6.2 q04` · 实测
- `A.enclosedByArea('bga')`：只有整条线（含线宽）都在区内才命中；跨边的、端点正好在边上的都不命中，落回通用规则。 `笔记-长度规则 §6.2 q05` · 实测
- 区名支持通配（`'bg*'`），结果同不带通配。 `笔记-长度规则 §6.2 q07` · 实测
- 条件 `A.Type == 'Track'` 同时命中直线和圆弧；规则区条件也命中圆弧。 `笔记-长度规则 §6.2 q01 q02` · 实测
- `track_width` 逐段判：每段按自己匹配到的规则比较线宽，相邻两段宽度不同本身不是违规。 `笔记-长度规则 §6.2` · 实测
- 三条规则（`!enclosedByArea && intersectsArea` 下限 0.09；`enclosedByArea` 正好 0.09；通用 0.1016）同时写时，只报区内的 0.1016 线、区外的 0.09 线和 0.05 的线，跨边和在边上换宽的段都通过。 `笔记-长度规则 §6.2 q06、areatest/results/q_summary.txt` · 实测
- 规则区函数按规则区或铜皮的名字取区。 `笔记-长度规则 §6.1` · 原文
- 手册的“BGA neckdown”例子用 `A.intersectsCourtyard('U3')` 加 `track_width (min …)(opt …)`；`track_width` 的 `opt` 被交互布线器当作该网络的默认线宽。 `笔记-长度规则 §6.1` · 原文
- `intersectsArea()` 对铺铜区按整块判断：间距规则只写 `A.intersectsArea('BGA_…')` 时，一块铺铜只要盖到规则区，整块都按区内的间距填充（H743 铜皮原型上量到 0.092 mm，铺铜区自己设的是 0.20 mm；RK3568 板上同样）。 `规则说明 已知陷阱` · 实测

## 角度和其他检查

- `track_angle` 的阈值按整数度比较：`(min 134.9)` 等同 135。部分精确的 45° 拐弯被量成 134.9999° 并报错，常见于起点在旋转 45° 的焊盘上的走线。 `规则说明 已知陷阱` · 实测
- `track_angle` 也报 90° 的 T 型分叉。 `规则说明 已知陷阱` · 实测
- 每处角度违规报两次（两段走线各一次）。 `规则说明 已知陷阱` · 实测
- `track_angle` 只比较相邻两段：两个 45° 拐点之间夹一段 0.05 mm 的线时，每个拐点都是 135°，不报，看上去是直角（四层板 `MOTOR3`）。 `规则说明 已知陷阱` · 实测
- 在测试板上，自定义规则对 90° 拐角、电源类线过细、信号线过粗、过孔孔径过小都报出，45° 拐弯不误报。 `规则说明 验证记录` · 实测
- 写了焊盘连接方式规则时，铺铜后插件焊盘是辐条、贴片焊盘四周全铜；去掉规则文件，贴片焊盘变回 KiCad 默认的辐条连接。 `规则说明 验证记录` · 实测
- 0.5 mm 间距的 LGA，阻焊扩展 0.05 mm 时焊盘之间的阻焊只剩 0.05 mm，低于 0.08 mm 的下限，每个焊盘对报一条 `solder_mask_bridge`。 `规格档A 已知陷阱` · 实测
- 封装打开“允许阻焊桥”（`fp.SetAllowSolderMaskBridges(True)`）后，每个这样的封装多报一条 `lib_footprint_mismatch`。 `规格档A 已知陷阱` · 实测
- 封装自带的禁布区比外框大时，两个封装外框不重叠也报 `items_not_allowed`：`RF_Module:ST_SPBTLE` 带一个 12 × 12 mm、四层的禁布区。 `规格档A 已知陷阱` · 实测

## KiCad 怎样认差分对

- 手册：差分对是有共同基名、一个正后缀一个负后缀的两根网络，后缀是 `+`/`-` 或 `P`/`N`，两种不能混用（`USB+` 和 `USB_N` 不成对）。 `笔记-差分工具 §2.1（手册 #routing-differential-pairs）` · 原文
- 判断规则：从网络名末尾往前跳过数字和下划线，遇到的第一个别的字符必须是 `+`、`-`、`N`、`P`（只认大写）；互补网络名是把这个字符换成相反的，后面的数字和下划线原样保留（`DQS_P0` 配 `DQS_N0`）；板上必须真有互补网络（依据：`pcbnew/board.cpp` 的 `BOARD::MatchDpSuffix`，`pcbnew/drc/drc_engine.cpp` 的 `MatchDpSuffix`、`IsNetADiffPair`）。 `笔记-差分工具 §2.1` · 推断
- 由上面的规则，`_p/_n`（小写）、`_t/_c`、`DP/DM`（`USB_DP` 的互补被算成 `USB_DN`）、`DPLUS/DMINUS` 都不成对。 `笔记-差分工具 §2.1` · 推断
- `A.inDiffPair('x')`：对象在差分对里且基名匹配 `x`，支持 `*`、`?` 通配，参数带层次前缀；互补网络不存在时恒为假。`AB.isCoupledDiffPair()`：A、B 是同一对里相反极性的两根。 `笔记-差分工具 §2.2` · 原文
- `A.inDiffPair('/E4B')` 命中 `/E4B_P`、`/E4B_N` 这一对。 `笔记-差分DRC E4B` · 实测

## 差分对的约束

- 手册列的约束：`diff_pair_gap`（`min` `opt` `max`，检查平行段上的间隙，不测扇出这类非平行段，`opt` 给交互布线器放新对用、不触发错误）；`diff_pair_uncoupled`（只有 `max`，不平行或超出 `diff_pair_gap` 范围都算非耦合）；`skew` 加选项 `within_diff_pairs`（对每一对分别检验）；`length`。 `笔记-差分工具 §2.2（手册 #custom_rule_syntax）` · 原文
- 手册里放宽差分对外间距的示例规则：

  ```
  (rule "Differential pair clearance"
      (condition "A.inDiffPair('*') && !AB.isCoupledDiffPair()")
      (constraint clearance (min 1.5mm)))
  ```

  `笔记-差分工具 §2.2` · 原文
- 间隙是边到边：中心距 0.25、线宽 0.1 的一对，向内凸 0.02 的段报“实际 0.1300 mm”。 `笔记-差分DRC E2B` · 实测
- 网络类里设差分对线宽和间隙会生成隐含规则：线宽规则的条件是 `A.hasExactNetclass(..) && A.inDiffPair('*')`；间隙规则 `diff_pair_gap` 的 `min` 取板最小间距、`opt` 取网络类的差分对间隙、没有 `max`；差分对间隙比普通间距小时，另加一条只对 `AB.isCoupledDiffPair()` 生效的间距规则（依据：`pcbnew/drc/drc_engine.cpp` 约 310–360 行）。 `笔记-差分工具 §2.2` · 推断
- 手册同样说网络类单独设置不会产生“间隙超上限”的报错。 `笔记-差分工具 §2.2（手册 #drc）` · 原文
- `skew (within_diff_pairs)`：每对单独判，基准是对内较长的一根。同一条规则命中三对时分别报 −1.0000、−0.1434、−0.2071。 `笔记-差分DRC E3、results/summary.txt rs5` · 实测
- `skew (within_diff_pairs)` 的条件只命中一对里的一根时，静默跳过（P 10、N 11，没有任何报告）；板上没有互补网络的孤 `_P` 网络也一样。对照组报 −1.0000。 `笔记-差分DRC E4；#44` · 实测
- 不加 `within_diff_pairs` 时，命中的所有网络是一组（见上一节）。 `笔记-长度规则 §2.3 E03` · 实测

## 耦合和非耦合（`diff_pair_gap`、`diff_pair_uncoupled`）

夹具：线宽 0.1、中心距 0.25（间隙 0.15）；规则套 rs1 = 间隙窗口 0.14–0.2 + 非耦合 `max 0.0001mm`，rs2 = 只有间隙下限 + 同样的非耦合，rs3 = 只有间隙窗口，rs4 = 间隙窗口 + 非耦合 `max 50mm`。

### 什么算平行

- ~~两段的方向向量叉积按 1 nm 整数算必须恰为 0 才算平行；端点差 1 nm 整段就算非耦合（依据：`drc_test_provider_diff_pair_coupling.cpp` 约 295–392 行调用的 `SEG::intersects`）。~~ 已被取代（2026-11-26，笔记-差分DRC E1 实测：1 nm 的偏差全部算耦合，门槛是约 1e-4 rad 的角度）。 `笔记-差分工具 §0 第 3 条、§3.4` · 推断
- 1 nm 偏差的几种写法（各端分别取整、末端故意偏 1 nm，水平和 45° 都试）全部算耦合。 `笔记-差分DRC E1B–E1D` · 实测
- 平行的门槛是角度，约 1e-4 rad（0.006°），和段长无关：

  | 组 | 段长 | 仍耦合的最大偏差 | 开始非耦合 |
  |---|---|---|---|
  | 水平 | 10 mm | 1000 nm（1.0e-4 rad） | 3000 nm（3e-4 rad） |
  | 水平 | 1 mm | 100 nm（1.0e-4 rad） | 300 nm（3e-4 rad） |
  | 45° | 7.07 mm | x 偏 300 nm（垂直分量 3.0e-5 rad） | x 偏 1000 nm（1.0e-4 rad） |

  正好 1e-4 时一例耦合一例不耦合。 `笔记-差分DRC E1T E1U E1V` · 实测
- 每个 45° 弯损失 S·tan 22.5° 的耦合长度：两个 45° 弯的一对非耦合 0.2071（算：S = 0.25 时每个弯 0.1036）。 `笔记-差分DRC E1G E1H` · 实测
- 不同层上碰巧平行的两段不配对。 `笔记-差分DRC E5` · 实测
- 源码里的其余条件：两段层集有交集；P 段在 N 段所在直线上的投影与 N 段有重叠（重叠为 0 不算），取重叠部分作耦合段；圆弧对还要求圆心距小于线宽、半径差比 ≤ 0.5、重叠角 > 0.001°（依据：`drc_test_provider_diff_pair_coupling.cpp` 约 108–205、295–487 行）。 `笔记-差分工具 §3.4` · 推断

### 圆弧

- 圆弧只和同心圆弧配对：90° 转弯用同心圆弧 r 1.125 / 0.875 时耦合，耦合长度按内弧算，非耦合 = 外弧 − 内弧 = θ·S = 0.3927。 `笔记-差分DRC E2F` · 实测
- 圆弧和直线不配对：P 用圆弧、N 用两段 45° 倒角转弯，整段弧都算非耦合（1.7671）。 `笔记-差分DRC E2G` · 实测

### 两线之间的铜

- 源码读法：两个耦合段的最近点连线上用铜 R 树查有没有别的铜（排除自身、与耦合段端点相连的走线和过孔、从焊盘出线的那一根），没有才算耦合（依据：`extractDiffPairCoupledItems`）。 `笔记-差分工具 §3.4` · 推断
- 实测只在**重叠段的起点**查一条横线：宽对（间隙 0.75）中间 x = 5、靠近两端不压线 x = 0.3 / 9.7、正好在终点 x = 10 的 GND 过孔都不挡；圆心在起点 x = 0 的 GND 过孔让整段 10 mm 不算耦合（rs2）。 `笔记-差分DRC E5C–E5H` · 实测

- 限定了层的 `diff_pair_gap` 规则在命令行 DRC 里一条也不报：同一对线在 F.Cu 和 In2.Cu 上间隙都是 0.15，规则 `(constraint diff_pair_gap (min 0.2mm))` 不限层时两层都报；加上 `(layer "In2.Cu")`、`(layer "L3_SIG")`（层的用户名）、`(layer inner)`，或在条件里写 `A.Layer == 'In2.Cu'`，都是 0 条。同样的 `(layer "In2.Cu")` 写在 `track_width` 规则上照常生效。 `#69 K61` · 实测

### 补偿凸起（凸起都在 P 上，基线 10 mm）

- 矩形竖腿向外凸起（高 0.3、顶 0.6）：顶边不算耦合，有没有间隙上限非耦合都是 1.2000，也不报间隙。挡住顶边的是 P 自己在凸起起点处的基线（同上一条“只查起点”）。 `笔记-差分DRC E2A` · 实测
- 梯形（45° 腿）和圆角（r 0.1 四分之一圆弧、腿 0.1、直顶 0.6）向外凸起：顶边与 N 平行，算耦合，间隙 0.45。有间隙上限时报 `diff_pair_gap_out_of_range`，顶边计入非耦合（1.4485 / 1.4283）；只有下限时顶边算耦合（0.8485 / 0.8283）。 `笔记-差分DRC E2C E2D` · 实测
- 向内凸起（高 0.02）：顶边耦合，间隙变成 0.13，低于下限 0.14 报错。 `笔记-差分DRC E2B` · 实测
- 半圆向外凸起（r 0.3）：不报间隙，整段弧长计入非耦合（0.9425）。 `笔记-差分DRC E2E` · 实测

### 非耦合长度和报告

- ~~同时写了 `diff_pair_uncoupled` 时，只有非耦合长度已经超限才逐段报 `diff_pair_gap_out_of_range`；预算没超就不报间隙越界（依据：`drc_test_provider_diff_pair_coupling.cpp` 的 `Run`，约 491–772 行）。~~ 已被取代（2026-11-26，笔记-差分DRC：rs3 没有非耦合规则、rs4 预算 50 mm 没超，都报同样的 8 条间隙越界）。 `笔记-差分工具 §3.4` · 推断
- 间隙越界总是报，不受非耦合预算影响。 `笔记-差分DRC rs3 rs4` · 实测
- 非耦合也超限时，每条间隙越界在报告里出现两次（rs1 共 16 条 = 2 × 8）。 `笔记-差分DRC rs1、results/summary.txt` · 实测
- 间隙越界的耦合段计入非耦合：同一梯形凸起有上限时 1.4485，只有下限时 0.8485。 `笔记-差分DRC E2C` · 实测
- 过孔不计入非耦合的总长；成对换层时 45° 张开的段不平行，全算非耦合（两段张开线 2 × 0.3182 = 0.6364）。 `笔记-差分DRC E5A` · 实测
- 非耦合长度 = max(P 总长, N 总长) − Σ耦合长度；这里的总长只数走线和圆弧，不含过孔、不含 pad-to-die，并排除属于 KiCad 调整图形（`tuning_pattern`）的走线；间隙上下限比较带容差 `DRCEpsilon`，默认 0.0005 mm（依据：`drc_test_provider_diff_pair_coupling.cpp` 的 `Run`、`isInTuningPattern`；`common/advanced_config.cpp` 第 247 行）。 `笔记-差分工具 §3.4` · 推断
- 间隙检查不要求两线宽度相同、不要求间隙恒定、不管是否同一网络类，只看每对耦合段（依据同上）。 `笔记-差分工具 §3.4、§3.5` · 推断
- 按“同层、平行、投影重叠、间隙在窗口内，加重叠段起点横线上没有别的铜”算出的非耦合长度，在全部用例上和 DRC 一致到 0.0001 mm。 `笔记-差分DRC 对工具的直接含义 2；#44` · 实测
- 同一板跑两遍，94 个报告值逐个相同；报告顺序和引用的线段不同，因为 pcbnew 每次给对象新的 uuid。 `笔记-差分DRC 怎么跑的` · 实测

## 交互式布线器：差分对和长度调整

### 差分对走线

- 手册：耦合段间距取 `diff_pair_gap` 的 `opt` 或网络类的差分对间隙；起点或终点两线距离和设定间隙不同时，布线器生成一小段扇出以缩短非耦合长度；换层时放两个相邻过孔，在遵守铜和孔间距的前提下尽量靠近。 `笔记-差分工具 §4.1（手册 #routing-differential-pairs）` · 原文
- PNS 自己的耦合判据：`ApproxParallel(…, 2)`、间隙在窗口内、投影重叠（依据：`pns_diff_pair.cpp` 约 869–900 行）。 `笔记-差分工具 §4.1` · 推断
- 出焊盘的“网关”（`DP_GATEWAYS`）：对一对焊盘或过孔枚举若干耦合间隙的锚点对（中点出线、直线交点型、直线对角线混合型等，各有优先级；焊盘距离大于 3 倍间隙时中点出线优先），每个网关带两条在 45° 格里从焊盘锚点画到网关锚点的入线；继续已有的对时，加“锚点斜 22.5° 外扩 间隙·sin 22.5°”的网关（依据：`BuildGeneric`、`BuildFromPrimitivePair`、`buildDpContinuation`）。 `笔记-差分工具 §4.1` · 推断
- 起始点比间隙窄时允许 4 倍间隙的过渡窗口（依据：`DIFF_PAIR::BuildInitial`，`transitionRadius = 4 * configuredGap`）。 `笔记-差分工具 §4.1` · 推断
- 过孔对的间隙取 max(板最小间距, 规则的 via_gap)，网络类里有“差分对过孔间隙”；没有放回流地过孔的功能（依据：`pns_kicad_iface.cpp` 约 1224–1283 行）。 `笔记-差分工具 §4.1` · 推断

### 长度调整

- 手册：调整工具只支持点对点网络，遇到分支停在分支处；差分对长度调整只能用在耦合段，非耦合段只能用单根线调整；同一根线上可以放多个调整图形。 `笔记-差分工具 §3.5；笔记-长度规则 §0 3b` · 原文
- `MEANDER_SETTINGS` 的缺省值（依据：`pns_meander.cpp` 构造函数、`board_design_settings.cpp/h`）： `笔记-差分工具 §4.2` · 推断

  | 参数 | 缺省 | 说明 |
  |---|---|---|
  | 最小幅 | 0.2 mm | 圆角样式下还要 ≥ \|基线偏移\| + 线宽 |
  | 最大幅 | 1.0 mm | 从最大幅往下按 0.05 mm 试，取装得下的最大幅 |
  | 间距 | 单根和对内偏差 0.6 mm，成对长度 1.0 mm | 实际取 max(线宽 + 间隙, 设定)；成对时再加 2·\|基线偏移\| |
  | 圆角百分比 | 80 | 半径 = 间距 × 百分比 / 2，夹在 \|偏移\| + 线宽/2 和 min((幅 + \|偏移\|)/2, 间距/2) 之间 |
  | 样式 | 圆角（`MEANDER_STYLE_ROUND`，90° 圆弧），可选 45° 倒角（`MEANDER_STYLE_CHAMFER`） | |
  | 单侧、初始侧 | 两侧交替 | |
  | 长度容差 | 0.1 mm | 目标取自 `length`/`skew` 规则的 `opt`（缺省取 `min`） |

- 凸起形状（`MEANDER_TYPE`）：单侧 `_|^|_`、起头 `_|^|`、收尾 `|^|_`、转折 `|^|`。 `笔记-差分工具 §4.2` · 推断
- 三种工具（依据：`pns_meander*.cpp`、`pns_dp_meander_placer.cpp`、`pns_meander_skew_placer.cpp`）： `笔记-差分工具 §4.2、§3.3` · 推断
  - 单根线长度调整（`MEANDER_PLACER`）：把用户点的那段切成前、调、后三段，按光标位置生成凸起，到目标长度为止。
  - 差分对长度调整（`DP_MEANDER_PLACER`）：对耦合段的中线生成双线凸起，两根线是同心的圆弧或倒角，基线偏移 = (间隙 + 线宽)/2，最小圆角半径 = |偏移| + 线宽/2；长度按 max(P 总长 + pad-to-die, N 总长 + pad-to-die)。
  - 差分对偏差调整（`MEANDER_SKEW_PLACER`）：只往用户点的那一根上加凸起，目标 = 另一根长度（含 pad-to-die）+ 目标偏差。
  - 三种都由用户选位置，没有自动选位置的逻辑。
- KiCad 10.0.8 的 QA 样板板上，一个调整图形由线段和圆弧组成（全板 25 段线 + 24 段弧，其中 47 个是该图形的成员），`(rounded yes)`、`(corner_radius_percent 100)`。 `笔记-长度规则 §4.3` · 实测
- 调整图形在板文件里是顶层的 `(generated (type tuning_pattern) …)` 块，带 `base_line`、`corner_radius_percent`、`initial_side`、`max_amplitude`、`min_amplitude`、`min_spacing`、`rounded`、`single_sided`、`target_length(_min/_max)`、`target_skew(_min/_max)`、`target_delay`、`tuning_mode`、`override_custom_rules` 等字段，`members` 引用已有线段和弧的 uuid，块本身不含几何（10.0.8 重新保存的结果）。 `笔记-长度规则 §4.4` · 实测
- 7.99 时代样板的写法（`(id …)` 不加引号、`last_tuning` 字符串）10.0.8 也读。 `笔记-长度规则 §4.4` · 实测
- 脚本把这个块拼进板文件（members 指向 29 段已有的线和弧）：`pcbnew.LoadBoard` 读得进，`SaveBoard` 存回、`kicad-cli pcb upgrade` 之后块和 29 个成员都保留，DRC 量的长度和违规总数不变。 `笔记-长度规则 §4.4.1、tuning/results.txt` · 实测
- 同一块的类型名写成 `bogus_pattern` 时，`pcbnew.LoadBoard` 整块板读不进（返回 None）。 `笔记-长度规则 §4.4.1` · 实测
- 重新生成调整图形（`PCB_TUNING_PATTERN::Update()`、Edit → Update All Tuning Patterns）需要界面里的 `GENERATOR_TOOL` 和 PNS 布线器（依据：`pcbnew/generators/pcb_tuning_pattern.cpp`）。 `笔记-长度规则 §4.4.1；笔记-差分工具 §4.2` · 推断

## pcbnew Python、kicad-cli 和 IPC 接口

- `board.Generators()` 返回元组，元素是不透明的 `SwigPyObject`（只有 acquire/append/disown/next/own），没有 `PCB_GENERATOR`、`PCB_TUNING_PATTERN` 的 Python 类。 `笔记-长度规则 §4.1、tuning/results.txt` · 实测
- 设计设置里有 `m_SingleTrackMeanderSettings`、`m_DiffPairMeanderSettings`、`m_SkewMeanderSettings`，`m_SingleTrackMeanderSettings` 取得到但没有可访问的属性。 `笔记-长度规则 tuning/results.txt` · 实测
- `board.GetLengthCalculation()` 也是不透明对象；逐段的 `track.GetLength()` 只含几何，不含过孔和 pad-to-die。 `笔记-长度规则 §4.1` · 实测
- `kicad-cli pcb` 的子命令只有 `drc`、`export`、`import`、`render`、`upgrade`，没有重生成调整图形。 `笔记-长度规则 §4.1` · 实测
- 脚本用 `PCB_TRACK` 和 `PCB_ARC` 画的圆弧蛇形是普通走线，DRC 的长度精确计入（两根蛇形网络 52.8540、57.7124 和解析值一致）。 `笔记-长度规则 §2.1 E01、§4.3` · 实测
- `BOARD.DpCoupledNet(net)` 返回互补网络或 `None`；`BOARD.MatchDpSuffix`、`DRC_ENGINE.IsNetADiffPair` 没有导出（依据：本机 `pcbnew.py`）。 `笔记-差分工具 §5` · 推断
- `NETCLASS.GetDiffPairWidth/Gap/ViaGap`（及 `*Opt`、`Set*`）、`BOARD_DESIGN_SETTINGS.m_UseHeightForLengthCalcs`、`PAD.GetPadToDieLength/SetPadToDieLength`、`GetPadToDieDelay/SetPadToDieDelay` 都在（依据：本机 `pcbnew.py`，焊盘几个在第 15455–15469 行）。 `笔记-差分工具 §3.3、§5` · 推断
- IPC 接口：10.0.8 的 `board_types.proto` 有 Track、Arc、Via、Zone、Group 等，没有 generator / tuning pattern 类型；`editor_commands.proto` 有 `RunAction { string action }`，注释写“TOOL_ACTIONs are specifically *not* an API”；调整相关的动作名有 `pcbnew.LengthTuner.TuneSingleTrack`、`pcbnew.Generator.regenerateAllTuning`、`pcbnew.Generator.regenerateAll`；前提是界面开着、板子在 PCB 编辑器里、启用了 KiCad API（依据：`board_types.proto`、`editor_commands.proto`、`pcb_actions.cpp`）。 `笔记-长度规则 §4.2` · 推断

## 未核对

### 资料里没有（已搜过）

- KiCad 手册和源码里都没有 `_t/_c` 后缀的差分对识别。 `笔记-差分工具 §2.1`
- 手册里 pad-to-die 属性所在的锚点，笔记没有记下。 `笔记-差分工具 §3.3`

### 还没核对

- 过孔盘内走线的口径：笔记-差分工具 §3.2 的源码读法说端点落在过孔盘内时盘内部分不计；笔记-长度规则 E01 的 D3–D6 走线终点就在过孔中心（过孔外径 0.45，见 `lentest/make_board.py`），读数却是完整的 50.0000 加过孔高度。两篇笔记的读法对不上，没有专门实验。
- `skew` 上写 `deg` 时，2.5 为什么变成 `3.000e-06 mm`，笔记没有解释（`笔记-长度规则 lentest/results/b12_degree_unit_on_skew.rpt`）。
- “两线之间的铜”在两根线方向相反时查哪一端，没测（`笔记-差分DRC E5`）。
- 交互布线器（界面或无界面）会不会在规则区里自动换成 `track_width` 的 `opt` 线宽，没测（`笔记-长度规则 §6.1`）。
- 脚本写进板文件的 `tuning_pattern` 块在界面里能否被选中、拖拽编辑，能否“更新全部调整图形”重生成，没测（`笔记-长度规则 §4.4.1`）。
- IPC 调用一次都没执行；本机 `api.enable_server` 为 false，`kicad-python` 没装（`笔记-长度规则 §4.2`）。
- `(die_delay)` 在长度域的 DRC 里有没有影响：源码读法是 `PadToDieDelay` 只进时间域（`笔记-差分工具 §8.4`）。
- 时间域（`ps`）的 `length` / `skew` 和调整配置文件，没有在命令行里跑过（`笔记-差分工具 §2.2`）。
- 交互布线器的差分对行为（网关、过孔对、调整器缺省值）全部来自源码和手册，没有在界面里跑过（`笔记-差分工具 §4`）。
- 命令行里 `within_diff_pairs` 用在别的约束上，是整文件静默跳过还是别的表现，没测（`笔记-差分工具 §2.2`）。
- KiCad 能不能给过孔去掉没有连接的内层焊盘、选项叫什么：笔记只提出了这个问题，没有核对（`笔记-6层 §9`）。板厂允许内层过孔不带盘的那条，见 [板厂工艺能力](fab-capability.md) 的 BGA 焊盘和阻焊一节。
