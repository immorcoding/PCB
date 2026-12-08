# 规则与原理图

工程怎么起、设计规则怎么确认生效、原理图怎样算做完。规则的数值、和 AD 的对照、板厂覆盖值在 [design-rules.md](../design-rules.md)；命令和工具的坑在 [tools.md](../tools.md)。

Next id: RUL-14

## Pillars

- DRC 报告干净不等于规则在工作；规则生效要单独证明。
- 连接关系以导出的网表为准，不以图为准。
- 规则跟着事实走：厂商指南、板厂能力和实测推翻了哪条，就改哪条（PROC-16）。

## design-rules

工程级规则的建立、覆盖和例外。

### Rules

- **RUL-1** · provisional · 新工程从所选规格档的模板起（A 档是 `templates/common/` 加板厂覆盖，C 档是 `templates/C-bga-065/`）；规则值只写在 `docs/design-rules.md`、`docs/rule-profiles/` 和工程的规则文件里，工具从工程的规则文件读，不在代码里留副本；`DESIGN.md` 里列出同一个数时由 `spec_check` 对着数据文件查。 _Why:_ 模板保留 AD `common.RUL` 的原值，板厂和层数的差异放在工程里才看得出改了什么。
- **RUL-11** · provisional · 方案阶段选定规格档（`docs/rule-profiles/`）；没有合适的就先新建一档交用户批准，不从低一档的数值改起。 _Why:_ 给四层板加的过孔下限 0.45 mm 被带到下一块板上，把用户原本够用的 0.8 mm BGA 规则挤过了临界点；六层废弃板的规则是边做边叠出来的。
- **RUL-12** · provisional · 用到 BGA 或更密封装的板子，规则阶段先按球距列计算表（焊盘间过线、球间过孔、孔到焊盘、过孔间过线、孔到线），和板厂下限对照得出需要的例外；例外在布局开始前定完。 _Why:_ 六层废弃板上规则区、小过孔、区内线宽都是走线中途加的。
- **RUL-2** · provisional · 新建工程或改动 `.kicad_dru` 之后跑金丝雀（`Tools/KiCadDesignTools/rules/dru_canary.py`），输出 `OK` 才算完成；另外检查每条规则至少匹配到一个对象，空匹配的规则数进指标表；板上还没有对象时在基准板上证明（每条规则一个违规用例和一个合规用例）。改了规则文件之后跑一次工具回归。 _Why:_ 规则文件写错一处整份静默失效，名字拼错则那条规则匹配不到任何东西、金丝雀也抓不到；H743 板上新加的等长规则弄坏了工具的基准，隔了一轮才发现。 _Source:_ [KiCad 的规则和 DRC](../wiki/kicad-rules-drc.md) 的规则文件写错时一节、[调研票](https://github.com/immorcoding/PCB/issues/14)
- **RUL-3** · provisional · 布局前按板厂的叠层数据算差分阻抗，为每种接口建网络类并填线宽和间距。算出的线宽由用户在板厂的阻抗计算器上核一遍，没核的记入板子的 `OPEN.md`。 _Why:_ 模板里故意没填；阻抗取决于叠层；板厂的计算器是浏览器渲染的，agent 驱动不了。
- **RUL-4** · provisional · 改了 `.kicad_pro`（网络类、规则）之后，在用户下次关闭 KiCad 之后重新读回核对。 _Why:_ KiCad 关闭工程时用内存里的旧设置覆盖文件，丢过一次 USB2 网络类。
- **RUL-5** · provisional · 规则的例外（盘中孔、更小的过孔、扩大规则区）先问用户，批准后写进规则文件并注明日期和原因。 _Why:_ 六层废弃板上把 BGA 规则区向外扩 4 mm 是自己定的，超出了用户批准的范围。

### Signals

- 2026-11-20 · RUL-2 · 起作用：基准板第一次跑有 27 项不符，根因是 pcbnew 的 `SaveBoard` 把工程文件写回了默认值，网络类全丢；金丝雀是绿的。只看金丝雀发现不了，按网络类写的规则要靠“匹配到对象”和基准板才看得出失效。
- 2026-11-20 · RUL-3 · 起作用：100 Ω 差分按叠层算了（L1 上 0.11 / 0.15 mm），建了 `ETH100` 网络类；用户当天在嘉立创计算器上核了 50 Ω 和 90 Ω（脚本和计算器在 L1 差 2–5%，在 L4 差 6%，方向相反），100 Ω 还没核。
- 2026-11-20 · RUL-5 · 相关：把“小过孔只在区内”写成 `enclosedByArea`（压边的过孔按区外值查），比原型的 `intersectsArea` 严，是按已批准的例外收紧，没有新增例外。以太网差分对的对内等长上限（1.27 mm）方案里没有，写进规则文件时标了“未确认”，在停点 1 上问用户。
- 2026-11-20 · RUL-5 · 相关：PHY 的散热焊盘按规格书要打过孔阵列，超出已批准的盘中孔范围，没有自己加，列给用户定（U41）。
- 2026-11-24 · cite · RUL-1 · 起作用：规格档 C 有了自己的模板 `templates/C-bga-065/`（工程文件带 C 档的板级下限、线宽表、过孔表和 Default / PWR / XTAL 三个网络类；规则文件是 H743 规则文件里不分板的 15 条；六层空板带 JLC06161H-3313E 叠层）；H743 的 `board.toml` 改成 `template = "C-bga-065"`，删掉搬进模板的数，重新生成的工程文件、派生封装、fp-lib-table 逐字节不变。前两条“碍事”信号（11-16、11-20）可以关掉。`docs/rule-profiles/C-bga-065.md` 开头原来写的“没有模板文件，工程文件由 `stm32h743_sdram/make_project.py` ……生成”已在 H2（`2fd40c4`）改掉：现在写明 2026-11-24 起本档有自己的模板 `templates/C-bga-065/`，新板写 `[board] template = "C-bga-065"`（R3 更正本行，不用再定）。
- 2026-11-24 · friction · RUL-12 · 球距计算表没有工具，规格档 C 里的三张表是手算的；下一档（0.5 mm 球距）要重算时，可以写一个从焊盘直径和规则值出余量表的小脚本（输入：球距、焊盘、区内线宽 / 间距 / 过孔、孔到铜）。是否值得做请主会话定。
- 2026-11-24 · cite · RUL-1 · R2：工具代码里的规则数值副本（规则区内外的线宽 / 间距 / 过孔、孔到铜、孔到孔、插件孔间距、平面铺铜间距和最小宽度）去掉了，`escape_check`、`bga_power`、`power_ties`、`bga_grid` / `bga_fan`、`tune_sites` 从板子的 `.kicad_pro` / `.kicad_dru`（`cfg.rules()`）和 `copper.sketch` 读。规则区外不按网络时取最窄的网络类。没建 `templates/C-bga-065/profile.toml`：这些数已经在模板生成的工程文件和规则文件里，再写一份就违反“别处不重复”。
- 2026-11-24 · cite · RUL-2 · R3：规格档 C 的 15 条规则（和 Default 类间距）的基准用例搬进模板 `templates/C-bga-065/rules_cases.py`，板目录的 `rules_cases.py` 只写本板规则的用例（`widths`、`cases` 两个钩子，`WHAT` 可改写某个用例的说明）；两块板的 `rules_fixture.txt` 前后逐字节相同（H743 92 例、演示板 59 例，0 项不符）。
- 2026-12-01 · friction · RUL-2 · [issue 119](https://github.com/immorcoding/PCB/issues/119)：规格档模板的规则文件原先没有 `len_rules` 的标记，从模板起的新板跑规则这一步会让夹具崩；已补，并且现在有基准（`init`）覆盖“从模板起的板”。
- 2026-12-02 · cite · RUL-2 · [issue 96](https://github.com/immorcoding/PCB/issues/96)：空板上由规则基准板自己的匹配检查证明每条规则都命中（59 个用例，16 条规则，空匹配 0）；实板的 `dru_match` 到阶段 2 之前只能是退出码 2。
- 2026-11-26 · cite · RUL-3 · 起作用：[#33](https://github.com/immorcoding/PCB/issues/33) 按叠层算了 RK3568 验证板的 50 Ω 和 100 Ω 线宽作起点，计算器核对另开了用户的任务票 [#46](https://github.com/immorcoding/PCB/issues/46)。摩擦：`impedance.py` 把叠层和 H743 的层用途写死在代码里，换层序要改代码；已定改成读叠层文件和 `board.toml` 的层用途。
- 2026-11-26 · cite · RUL-3 · 起作用：用户在计算器上核了 RK3568 验证板的线宽（[#46](https://github.com/immorcoding/PCB/issues/46)）。单端 50 Ω 和工具差 1% 以内，外层差分 100 Ω 工具偏宽 5%（0.109 对 0.104）。摩擦：计算器不接受小于 0.1 mm 的线宽输入，0.09 mm 收窄段只能外推；L4 差分改取间距 0.20 使线宽 ≥ 0.1 mm。板厂工艺参数页的网址和数值记进了 `docs/design-rules.md`。
- 2026-11-26 · cite · RUL-12 · 起作用：RK3568 验证板按真实焊盘 0.30 列了球距计算表，瑞芯微的值和规格档 C 的值并排（[重定规则值票](https://github.com/immorcoding/PCB/issues/48)）。规格档 C 里“芯片厂的 0.4 / 0.2 过孔不能用”是按没核过的焊盘 0.35 算的，重算后不成立；做不出的只有“线穿过两个 0.2 孔之间”。教训：计算表的焊盘直径要先有出处再算。表仍是手算的（2026-11-24 那条“没有工具”的摩擦再出现一次）。
- 2026-11-26 · cite · RUL-5 · 起作用：区内两种过孔、区内线宽 0.09–0.1016、颗粒规则区、规则区外扩 1 mm 等例外在布局前一次问完，用户当天同意（[重定规则值票](https://github.com/immorcoding/PCB/issues/48)）。
- 2026-12-02 · cite · RUL-5 · [issue 96](https://github.com/immorcoding/PCB/issues/96)：#48 的例外（区外过孔 0.4 / 0.2、DDR 线到别的网络过孔盘 0.15）带日期和出处写进了板子的规则文件，分区的那几项除外。
- 2026-11-26 · cite · RUL-12 · 起作用：RK3568 BGA-636 的球距计算表由脚本出（`rk3568_ddr3_core/probes/survey/ring_capacity.py`，规格档 C 和嘉立创下限各一张），接上 11-24 那条“没有工具”的摩擦；脚本是探针，转不转正待定。（注：2026-11-27 已定不转正，重写成新扇出工具的分配步，见 `process.tooling.md` 的 PROC-15 信号。）
- 2026-12-02 · friction · RUL-12 · [issue 75](https://github.com/immorcoding/PCB/issues/75)：间距表里没有“一个格子里一条引线加一个拐弯”这一行，通道计数因此乐观 0.005 mm（K70）；RK3568 每种情形有 21 到 32 条引线让位，没有失败的。
- 2026-11-26 · friction · RUL-1 · 模板 C 的网络类匹配 `*/-*` 把 12 个带 `/-/` 的 RK 引脚全名分进了 PWR 类；正式起板用短网络名。
- 2026-11-30 · cite · RUL-1 · [issue 72](https://github.com/immorcoding/PCB/issues/72)：`escape_check` 的板边带宽不再是代码里的 0.3，改成规则文件的铜到板边间距加半个区外线宽（规格档 C 下是 0.3048）；基准的数没变。
- 2026-12-01 · friction · RUL-1 · [issue 74](https://github.com/immorcoding/PCB/issues/74)：规则读取每块板只给一套区内值，`fan.toml` 只好按 BGA 覆盖 `width`、`clearance`、`via_size`，成了规则数值的第二份；和 [issue 79](https://github.com/immorcoding/PCB/issues/79) 留下的“每个规则区各自的取值”是同一个缺口。
- 2026-12-01 · friction · RUL-1 · [issue 73](https://github.com/immorcoding/PCB/issues/73)：差分对有两处声明：分配步读 `fan.toml [pairs] suffix` 和 `[[bga.<ref>.pair]]`，检查只读 `board.toml [[pairs.group]]`。并到 `[[pairs.group]]` 的事交给了 [issue 75](https://github.com/immorcoding/PCB/issues/75)。
- 2026-12-01 · cite · RUL-1 · [issue 119](https://github.com/immorcoding/PCB/issues/119)：规则区的名字只有一个出处 `place.toml [rule_areas]`（票上写的是 `board.toml`，那样会成第二份）；模板 C 的四条规则区规则放在规则文件的一对标记之间，由 `make_project` 按名字生成，标记外归板子自己，和 `len_rules` 的做法相同。
- 2026-12-01 · friction · RUL-1 · [issue 119](https://github.com/immorcoding/PCB/issues/119)：`board.toml` 的 `[copper] skip_areas`、`[tune_sites] area_prefix`、`[finish.teardrops] skip_boxes` 仍各自重复规则区的信息，这次没动。
- 2026-12-02 · friction · RUL-1 · [issue 75](https://github.com/immorcoding/PCB/issues/75)：`fan.toml [bga.<ref>]` 的 `wide`、`bone`、`tie` 是规则区内的线宽，放在规则文件之外，规则文件的线宽范围还得容得下它们；和 issue 74、79 的“每个规则区各自的取值”是同一件事。
- 2026-12-02 · friction · RUL-1 · [issue 96](https://github.com/immorcoding/PCB/issues/96)：没有每个规则区各自的取值，#48 的分区值进不了规则文件；第一次挡住阶段（阶段 4），已开 issue 130。
- 2026-12-03 · cite · RUL-1、RUL-2 · [issue 132](https://github.com/immorcoding/PCB/issues/132)：读规则文件改成解析条件（`rules/condition.py`），不再按文字猜：RK3568 规则文件的区内间距读回 0.09（原来把区外的 `ddr3_via_clearance` 读成 0.15）；`dru_match` 保留 `'B.Cu'` 的层条件；`via_gap` 写进网络类。
- 2026-12-03 · friction · RUL-1 · [issue 132](https://github.com/immorcoding/PCB/issues/132)：分不清区内区外的条件现在直接拒读（点名规则）。板子规则文件的写法：区内 `(A.f('X') || ..)`，区外 `!A.f('X') && ..`，`&&` 和 `||` 混用一律加括号（KiCad 里两者的优先级没测）。
- 2026-12-03 · cite · RUL-1、RUL-5 · [issue 130](https://github.com/immorcoding/PCB/issues/130)：区内取值可以按规则区给（`place.toml [rule_areas]` 每个区的 `width`、`via`、`clearance`，不写用规格档的值），`make_project` 按取值分组生成规则（`_g2`、`_g3`），`fan.toml` 里重复的键去掉了；12-01、12-02 三条“每个区各自的取值”的碍事信号由此解决。RK3568 试生成：SoC 区 0.09–0.1016，两个 DDR3 区 0.1016、0.4 / 0.2、0.127，0.1016 的线在三个区都不报。
- 2026-12-03 · friction · RUL-2 · [issue 130](https://github.com/immorcoding/PCB/issues/130)：规格档的规则用例在每个规则区里占了固定的几行位置，板子自己的区内用例要避开（占用的行写在规格档用例的说明里）；冻结的 H743 工具在各区取值不同的板子上直接报错不跑。
- 2026-11-30 · cite · RUL-3 · 阻抗工具改成读叠层文件和层用途后和嘉立创计算器对比（[issue 68](https://github.com/immorcoding/PCB/issues/68)）：外层线宽偏宽 4–5 %、内层偏窄 4–5 %，和 2026-11-20 那次方向相同；没有调模型，以计算器为准。

## schematic

原理图的完成标准和约定。

### Rules

- **RUL-6** · provisional · 原理图的完成标准：ERC 干净，导出的网表逐网络核对过；大芯片的引脚对照官方引脚表用脚本比。 _Why:_ 图上看着连了不等于网表里连了。
- **RUL-7** · provisional · 排针和连接器的引脚分配对照布局草图定。脚序由对方器件定死的连接器（如面板排线座），在引脚分配阶段就一起算。 _Why:_ 双层板的两排电源脚放在了对角，+5V 绕板一圈；H7 测试板的 LTDC 怎么摆都有 70–110 个飞线交叉，根子在引脚分配。 _Source:_ [连接器票](https://github.com/immorcoding/PCB/issues/17)
- **RUL-9** · exploring · 原理图的完成标准里还包括：跑 kicad-happy 的 `kicad` skill 做原理图审查（电源树、稳压电路、网络追踪），发现逐条甄别真伪后再报给用户。 _Why:_ 六层废弃板上一次都没用过它，引脚核对是自己写脚本做的；它原来只排在收尾阶段。
- **RUL-10** · exploring · 方案和原理图阶段，器件的引脚和电气参数对着规格书 PDF 核对，核对不了的才记入板子的 `OPEN.md`：用 `pdftotext` 加渲染图读，结论带页码。KiCad 库的描述不当依据。 _Why:_ 手工读规格书慢，也容易漏；未核对项越少，交付时用户要查的越少；H7 测试板的方案阶段六次都没用上这个 skill（没有工程可挂缓存，它也不管下载），库对 Omron XF2M 的描述和规格书不符；`datasheets` skill 八次都没用上（子任务里调不了），从规则里去掉。
- **RUL-13** · provisional · 芯片外围阻容（去耦、储能、端接、VREF 分压）的个数、容值、组合和封装先照厂商参考原理图取，每项在 `DESIGN.md` 写出处（页码和位号）；参考设计没有的才自己定，并标明是自己定的。没翻过参考原理图，不写“资料没给”。厂商写明“不得删减”的不删减。 _Why:_ RK3568 核心块板阶段 2 先按“每球一颗、全 100 nF”分了去耦，而官方原理图是几个球共用、大中小容值搭配（CPU 路 100 nF + 4.7 µF + 22 µF），就在手边没有翻；用户 2026-12-03：“你分配电容的时候没有参考官方的典型设计或者 typical layout 之类的吗”。 _Source:_ [阶段 2 票](https://github.com/immorcoding/PCB/issues/97)，[RK3568 的 SoC 去耦](../wiki/rk3568-soc-decoupling.md)
- **RUL-8** · provisional · 写进原理图的文字不带没转义的换行；符号坐标落在 1.27 mm 网格上。 _Why:_ 带换行的文字会让同一页后面的标签全部连不上；不在网格上每个端点报一条 `endpoint_off_grid`。

### Signals

- 2026-11-20 · RUL-6 · 起作用：原理图每一页画的时候记下“哪个引脚该在哪个网络”，导出网表后逐网络比（190 个网络、801 个引脚，0 处不符），MCU 的 140 个球对 `pins.csv`、SDRAM 的四个字节通道对 `swap.csv` 也由脚本比。公共函数里两脚件方向的错（二极管两脚落到同一个网络）就是三个页各自对网表时发现的。
- 2026-11-20 · RUL-6 · 起作用：MCU 的 201 个球对 DS12110 图 10 逐球比过，0 处出入（之前只核了 102 个 GPIO 球和电源球的个数）。
- 2026-11-20 · RUL-9 · 碍事后绕开：`kicad-happy` 的 skill 不在这个会话的可用列表里，改成直接跑它的 `analyze_schematic.py`。85 条发现里 1 条 ERROR、5 条 WARNING，逐条看过全是误报（背光 PWM 的“5 V / 3.3 V 跨域”、NRST 没上拉、CAN 没终端、RJ45 没地脚、保险丝前后的 12 V 没有源）；规则没写 skill 调不了时怎么办。
- 2026-11-20 · RUL-10 · 起作用：读规格书推翻或收紧了方案里的五处说法（PHY 的上拉接哪条轨、Rocktech 排线是 0.8 mm、AIC3104 没有地址脚、上电顺序只是推荐、VCAP 两球在 AN4938 里是连在一起的），都记进了未核对项和 SPEC 变更记录，正文等用户定。
- 2026-11-20 · RUL-7 · 起作用：LCD 座按“座的第 k 号焊盘接面板第 41 − k 脚”画，符号上两个号都有，页上贴了 40 行的表。
- 2026-11-20 · RUL-8 · 起作用：`kisch` 的 `text()` 现在把换行转义；偶数个引脚的符号要放在半格上才对得上网格。
- 2026-12-03 · cite · RUL-6 · [issue 136](https://github.com/immorcoding/PCB/issues/136)：多单元 BGA 符号按引脚表生成，`schematic.check` 按“球 → 网络”表逐球核对网表（对调两个球的夹具正好点名这两个球）；封装内引线长度写进焊盘的 `die_length`，KiCad 的 `length` 约束和 `core.netlength` 都计入（实测）。
- 2026-12-08 · cite · RUL-6 · [issue 205](https://github.com/immorcoding/PCB/issues/205)：不用的球起了网络名以后（用户定，issue 99），“ERC 干净”按板子的名单判：`board.toml [schematic] erc_expected` 列出预期的 ERC 消息，报告和名单逐条相等才过，没有名单仍然要求 0 条；单引脚网络由 `schematic.check` 对照 `single_pin_nets` 把关，`isolated_pin_label` 只在写了名单的板子上忽略。规则的写法要不要加上“名单里的例外”，待提给用户。
- 2026-12-03 · friction · RUL-1 · [issue 136](https://github.com/immorcoding/PCB/issues/136)：板子自己手画的封装放哪里没有写明：`make_project`、`net2pcb` 只认 `<板子>/<lib>.pretty`，RK3568 板的 BGA-636 放在 `lib/` 下（`docs/tools.md` K77），阶段 2 挪。
- 2026-12-03 · cite · RUL-13 · [issue 97](https://github.com/immorcoding/PCB/issues/97)：规则由来。两次独立复核逐颗对 AIoT 原理图（SoC 76 颗、每颗颗粒 9 颗），都没有发现删减；第一次复核时去耦是照决定票的个数画的，检查全过而表本身是错的（AB24 没接地、容值全 100 nF）。
