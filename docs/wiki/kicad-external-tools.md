# 现成的 KiCad 工具（差分对、等长、布线）

KiCad 之外的开源工具和插件在差分对、等长、布线上做什么、不做什么，许可证和最近动静，按两篇调研笔记各自的日期读到的样子记。KiCad 自带的调整器和 DRC 见 [KiCad 的规则和 DRC](kicad-rules-drc.md)。两篇笔记都没有运行这些工具，下面全是读文档和代码得到的。整理于 2026-11-30。

本页的原文指工具作者自己的 README、文档和仓库的许可证字段。读得多深写在每条的位置里（如“只读 README”“搜索摘要”）。

## 资料

| 简称 | 文档 | 版本、日期 | 位置口径 | 读法 |
|---|---|---|---|---|
| 笔记-长度规则 | `research/kicad-length-rules@7fb2206:docs/research/kicad-length-rules.md` | 2026-11-16；对照的 KiCad 是 10.0.8 | 笔记小节 `§`（工具表在 §5，规则区线宽在 §6.1） | GitHub 搜索（`meander`、`length matching`、`serpentine`、`tuning pattern`）加读 README 和源码；第三方代码下载到仓库外，没有提交、没有执行。许可证取自 GitHub 的 SPDX 字段，只有本机 KiCadRoutingTools 读了 LICENSE 文件头、PabloSoage 仓库读了 README 的自述 |
| 笔记-差分工具 | `research/diff-pair-tooling@ce31cbe:docs/research/diff-pair-tooling.md` | 2026-11-26；对照的 KiCad 是 10.0.8 | 笔记小节 `§`（工具在 §6） | 读文档、函数清单和部分源码，没有运行；Freerouting 和 mithro 的仓库读网页；gist 只看了搜索摘要 |

## KiCadRoutingTools（drandyhaas）

- 许可证 MIT（`LICENSE`，作者 Andy Haas，`https://github.com/drandyhaas/KiCadRoutingTools`）。 `笔记-差分工具 §6.1；笔记-长度规则 §5` · 原文
- 笔记读的是本机副本 0.24.0；两篇笔记都没记仓库的最近提交日期。文档里有大量带 issue 号的修补（#1218、#1303、#1583、#1622 等）。 `笔记-差分工具 §6.1` · 原文
- README 说每次改动都在“真实开源板子语料”上做 A/B（比 DRC 违规和未连接数），约 770 个测试文件。 `笔记-差分工具 §6.1` · 原文
- 命令行工具，脱离 KiCad 界面运行。 `笔记-长度规则 §5` · 原文
- 单端长度匹配：`route.py --length-match-group` 在布线后给短的网络加“trombone”蛇形；DDR 自动分组；算过孔桶长度和 pad-to-die；读 `.kicad_dru` 的长度窗口；`check_drc.py` 独立核对长度规则。 `笔记-长度规则 §5（docs/length-matching.md）` · 原文
- 单端蛇形的拐角是 45° 切角的矩形凸起，不是圆弧（`docs/length-matching.md`，`length_matching.py` 里的 `chamfer`）。 `笔记-长度规则 §5` · 原文
- 长度匹配是布线步骤的一部分，不是给已布好的线加蛇形的独立工具：文档说已布好的成员要加 `--force-reroute` 重走。 `笔记-长度规则 §5` · 原文
- 电源网络在细间距焊盘处自动缩线宽（不是按规则区）。 `笔记-长度规则 §6.1` · 原文
- 差分对识别的写法比 KiCad 多：`_P/_N`、`_t/_c`、`DP/DM/DN`、`+/-` 等（`docs/differential-pairs.md` “Identifying Differential Pairs”）；这只对它自己有效。 `笔记-差分工具 §2.1、§6.1` · 原文
- 差分对布线（`py_router/diff_pair_routing.py` 约 6600 行）：先在 (x, y, θ) 位姿空间用带 Dubins 启发的 A* 走一条中线，再按角平分线偏移出 P/N（`create_parallel_path_from_float`，拐角处按 `2/长度` 缩放保持垂直间距）；出焊盘用“后退位置”（setback）阶梯和 9 个角度试出清空位置。依据：`py_router/diff_pair_routing.py` 的 `create_parallel_path_from_float`（笔记没写行号） `笔记-差分工具 §6.1`。· 推断
- 还支持：裸焊盘端点、多点对（3 个以上端点，链式腿，`diff_pair_multipoint.py`）、耦合中段加单端腿的混合、短对退化为单端、极性交换（默认关）。依据：`diff_pair_multipoint.py` 等源码文件和 `docs/differential-pairs.md`，笔记没分开哪条出自文档（笔记没写行号） `笔记-差分工具 §6.1`。· 推断
- 成对换层：过孔放在中线两侧，偏移 = max(间隙, 过孔中心距/2, 线到对侧过孔所需间距 − 间隙)（`_pair_via_offset`）；过孔前后各要一段 ±45° 内的共线进出（“共线过孔约束”）；换层代价加倍。依据：`_pair_via_offset`（笔记没写行号） `笔记-差分工具 §6.1`。· 推断
- 回流地过孔：默认在每对信号过孔旁放 GND 过孔，沿线方向偏 过孔直径 + 间距，垂直方向偏 对内间距 + 线宽/2 + 间距 + 过孔直径/2，前后两侧各试一个（`_gnd_via_offsets`、`_create_gnd_vias`）；放不下就不放并报告；`--no-gnd-vias` 关闭。依据：`_gnd_via_offsets`、`_create_gnd_vias`（笔记没写行号） `笔记-差分工具 §6.1`。· 推断
- 差分对的长度匹配（`length_matching.py` 约 5200 行）：对和对之间在中线上做凸起、再由中线重新生成 P/N；组内凸起 `generate_centerline_meander`，倒角取 P/N 半间距的 1.5 倍（`--diff-chamfer-extra`，大于 1 防止 P/N 在拐角交叉）。依据：`length_matching.py` 的 `generate_centerline_meander`（笔记没写行号） `笔记-差分工具 §6.1`。· 推断
- 对内偏差：`--diff-pair-intra-match` 往较短一根上加小凸起（最小幅 0.1 mm，凸起要避让对侧线）；偏差按 KiCad 的口径（pad-to-die、过孔层间高度、焊盘内截断）在铺好的铜上算，出来后用 `net_queries.diff_pair_skew` 复核，超容差再补一次（`regrade_intra_pair_reports`、`rematch_intra_pairs_on_shipped_copper`）；一对的长度取较长腿（`member_pad_to_die`、`pair_leg_metric`）。依据：上面这些函数（笔记没写行号） `笔记-差分工具 §6.1、§8.3`。· 推断
- 执行顺序是先组间、后对内，因为组间重新生成两根线会抹掉对内凸起（`docs/differential-pairs.md` “Execution order”）。 `笔记-差分工具 §8.2` · 原文
- 另有时间匹配、AC 耦合（串联隔直电容两侧的两对按总长配）、DDR 字节组自动分组（`auto_group_ddr4_nets`）。 `笔记-差分工具 §6.1` · 原文
- 它的 issue #1622 是清理步骤改动了已匹配的长度。 `笔记-差分工具 §8.3` · 原文

## 其他读过的工具

- **`PabloSoage/kicad-pcb-routing-tools`**（2026-11，面向 KiCad 10）：README 自述 GPL-3.0-or-later。 `笔记-长度规则 §5` · 原文
  - `layout/meander.py` 给一段直线加矩形凸起，纯文本改板文件（不 import pcbnew），用 shapely 做间距检查；命令行可跑。 `笔记-长度规则 §5` · 原文
  - `pns_drive` 把 KiCad 自己的 PNS 布线器链接进一个小程序，由脚本驱动，命令里有 `tune single|dp|skew X1 Y1 X2 Y2 LAYER TARGET`；`size 0 0` 表示按规则取宽。圆弧还是切角取决于 `MEANDER_SETTINGS`，README 没说默认值。 `笔记-长度规则 §5、§6.1（README、pns_drive.cpp 的命令列表）` · 原文
  - `pns_drive` 要自己从 KiCad 10.0.8 源码树构建；README 给的是 Linux / apptainer 容器流程，没有 Windows 构建说明。 `笔记-长度规则 §5` · 原文
- **`leZfromFr/kicad-python-scripts` 的 `length-matching`**：MIT；演示脚本，用 pcbnew Python 画“线段 + `PCB_ARC`”的圆角蛇形，用二分法求环高度使两根线等长；不是通用工具。只读 README。 `笔记-长度规则 §5` · 原文
- **`parisxmas/fastroute`**（Freerouting 的 Rust 移植）：GPL-3.0；自动布线器，`--tune` 在布线后用蛇形匹配长度，读 `.kicad_dru` 的长度和 skew 规则；README 没说蛇形拐角是圆弧还是切角。命令行。只读 README。 `笔记-长度规则 §5` · 原文
- **`mithro/kicad-length-matching-checks`**：BSD-3-Clause，2016 年的仓库；两个检查脚本（`length_match.py`、`diff_pair.py`），只检查不生成，网络类名加 `_LM` 后缀来标要等长的网络；README 没提 pad-to-die 和过孔。 `笔记-长度规则 §5（搜索摘要）；笔记-差分工具 §6.3（网页）` · 原文
- **`esden/KiBus`**：无许可证；总线长度匹配监视，加一份愿望清单（含“串阻两侧网络合并”）；README 写着 WIP，已迁到 Codeberg。 `笔记-长度规则 §5` · 原文
- **`MitjaNemec/Kicad_action_plugins` 里的 `length_stats`**：仓库里没有许可证文件；界面插件，统计选中网络的长度。只看了仓库目录列表。 `笔记-长度规则 §5` · 原文
- **`AleksaBjelogrlic/kicad_delay_tuner`**：MIT；用 IPC API 取长度，按延迟算等效长度，把规则值写给 KiCad 的调整器用；要 KiCad 界面开着、API 开着。只读 README。 `笔记-长度规则 §5` · 原文
- **`qfreiman/flytools`**：GPL-3.0；延迟计算和电子表格；笔记标“部分”能脱离界面。只读 README。 `笔记-长度规则 §5` · 原文
- **`tiandahuang/kicad-serpentine`**：无许可证；界面插件，给柔性板生成蛇形走线（不是等长用），拐角是圆弧。只读 README。 `笔记-长度规则 §5` · 原文
- **Freerouting**：GPL-3.0；README 没提差分对和等长，只有按网络类“忽略指定网络类”的选项。 `笔记-差分工具 §6.2（https://github.com/freerouting/freerouting）` · 原文
  - 议题 #358 “Differential pair routing”：2024-10-17 维护者回复没有时间做、欢迎社区提 PR；2025-02-21 被机器人按过期关闭，没有实现。 `笔记-差分工具 §6.2` · 原文
- KiCad 自带的调整器（`pcbnew/router/pns_meander*.cpp`）：GPL-3.0-or-later，只在界面里用。 `笔记-长度规则 §5` · 原文

## 只见到线索的

- KiCad 论坛上有一个“Length Matching Plugin”，约四年前的 beta。 `笔记-长度规则 §5` · 他厂
- KiCad GitLab 上的 #18118、#18979 是对 KiCad 本体的需求单，笔记只看到摘要。 `笔记-长度规则 §5` · 他厂
- 一个求“长度总和”的 Python gist：按搜索摘要，忽略几何和多端网络。 `笔记-差分工具 §6.3` · 他厂

## 对照表（按笔记日期）

| 工具 | 许可证 | 做什么 | 蛇形拐角 | 脱离界面 | 笔记里的最近动静 |
|---|---|---|---|---|---|
| KiCadRoutingTools | MIT `笔记-差分工具 §6.1` | 布线器，含差分对、单端和差分对的等长、回流地过孔 `笔记-差分工具 §6.1` | 单端 45° 切角 `笔记-长度规则 §5`；差分对见“还没核对” | 是 `笔记-长度规则 §5` | 本机 0.24.0，issue 编号到 #1622 `笔记-差分工具 §6.1` |
| PabloSoage/kicad-pcb-routing-tools | GPL-3.0-or-later `笔记-长度规则 §5` | 矩形凸起脚本；脚本驱动 KiCad 的 PNS | `meander.py` 矩形；`pns_drive` 取决于设置 `笔记-长度规则 §5` | 是（`pns_drive` 要自己构建）`笔记-长度规则 §5` | 2026-11 `笔记-长度规则 §5` |
| leZfromFr length-matching | MIT `笔记-长度规则 §5` | 圆角蛇形演示 | 圆弧 `笔记-长度规则 §5` | 是（pcbnew Python）`笔记-长度规则 §5` | 笔记没记 |
| parisxmas/fastroute | GPL-3.0 `笔记-长度规则 §5` | 自动布线 + `--tune` | README 没说 `笔记-长度规则 §5` | 是 `笔记-长度规则 §5` | 笔记没记 |
| mithro/kicad-length-matching-checks | BSD-3-Clause `笔记-长度规则 §5` | 只检查 | — | pcbnew Python `笔记-长度规则 §5` | 2016 年 `笔记-长度规则 §5` |
| esden/KiBus | 无 `笔记-长度规则 §5` | 长度监视 | — | — | WIP，已迁 Codeberg `笔记-长度规则 §5` |
| MitjaNemec length_stats | 无许可证文件 `笔记-长度规则 §5` | 长度统计 | — | 否（界面插件）`笔记-长度规则 §5` | 笔记没记 |
| AleksaBjelogrlic/kicad_delay_tuner | MIT `笔记-长度规则 §5` | 延迟换算成规则值 | — | 否 `笔记-长度规则 §5` | 笔记没记 |
| qfreiman/flytools | GPL-3.0 `笔记-长度规则 §5` | 延迟计算、电子表格 | — | 部分 `笔记-长度规则 §5` | 笔记没记 |
| tiandahuang/kicad-serpentine | 无 `笔记-长度规则 §5` | 柔性板蛇形 | 圆弧 `笔记-长度规则 §5` | 否（界面插件）`笔记-长度规则 §5` | 笔记没记 |
| Freerouting | GPL-3.0 `笔记-差分工具 §6.2` | 自动布线，无差分对 | — | — | 差分对议题 2025-02-21 关闭 `笔记-差分工具 §6.2` |

## 未核对

### 资料里没有（已搜过）

- 笔记-长度规则的搜索没找到能在命令行里把圆弧蛇形加到已布好的线上的开源工具，也没找到“用 DRC 当量具生成长度表”的现成做法（2026-11-16）。 `笔记-长度规则 §0 第 4 条、§5`
- 没找到脚本里按规则区自动换线宽的开源做法。 `笔记-长度规则 §6.1`
- `OneKiwiTech/kicad-length-matching` 在 GitHub 上查不到（404）。 `笔记-长度规则 §5`
- 笔记-差分工具的搜索除了 §6 列的，没查到别的开源 KiCad 差分对布线或蛇形生成库；笔记自己注明这是“没查到”，不是“没有”（2026-11-26）。 `笔记-差分工具 §6.3`

### 还没核对

- KiCadRoutingTools 的凸起形状，两篇笔记读法不同：笔记-长度规则 §5 读成 45° 切角的矩形凸起、不是圆弧（单端，`docs/length-matching.md`）；笔记-差分工具 §6.1 写差分对的组间凸起是“梯形/圆角凸起”、组内用倒角。是否有圆角选项、单端和差分对是否不同，没对过原文。
- 笔记-差分工具 §6.3 说除已列的之外没查到别的开源 KiCad 差分对或蛇形生成库，而早十天的笔记-长度规则 §5 列了 `pns_drive`（含 `tune dp|skew`）、`meander.py`、`leZfromFr` 的圆角蛇形和 `kicad-serpentine`。两次搜索的范围不同，没有合并核对。
- `pns_drive` 的蛇形默认拐角样式、`fastroute` 的蛇形拐角，README 没写，没运行。
- 许可证：除本机 KiCadRoutingTools（读了 LICENSE 文件头）和 PabloSoage（README 自述）外，都取自 GitHub 的 SPDX 字段，没读 LICENSE 全文。
- KiCadRoutingTools 的实际输出质量（尤其差分对）没有运行核对，只读了文档和函数清单。
- 除 PabloSoage（2026-11）、mithro（2016）、KiBus（WIP，已迁 Codeberg）、Freerouting 的差分对议题外，其余工具的最近提交日期笔记没有记。
- `kicad-python`（kipy）能否装进 KiCad 自带的 Python、能否连上，没试（`笔记-长度规则 §4.2`），所以依赖 IPC API 的 `kicad_delay_tuner` 也没试。
