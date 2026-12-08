# 推进流程 · tooling

指标、工具选型和构建速度。 索引：[process.md](process.md)。


## Rules

- **PROC-4** · exploring · 每一步构建输出自己的指标表（布局、铜皮、走线各一张，各表的列在 [工具索引](../../Tools/KiCadDesignTools/README.md)），格式每次相同；两次构建用 `analysis.compare_runs` 对比，变差的项标出来；任何一项比上次差，先解释或回退。 _Why:_ 六层废弃板上放宽走线规则让开路从 35 段降到 20 段，夹角项却从 98 条涨到 182 条，没有东西拦住这种交换；H743 板上三步各有一张表，每张只在自己那一步有意义，并成一张反而难读。
- **PROC-5** · exploring · 写新工具前先调研现成的，并记下为什么不用。 _Why:_ 六层废弃板上自研的协商布线、盘中孔、电源面补桥，和已公开的 Claude Code KiCad skill 的做法高度重合。 _Source:_ <https://github.com/Novin3dp/claude-KiCad-pcb-designer-skill>
- **PROC-6** · exploring · 快速构建（只重建正在调的那组，不重新铺铜）超过 1 分钟，先解决构建速度再继续；全量构建每次报各步的时间，比上一次明显变长时先查原因；构建按阶段分步，没改的步骤不重跑；每轮优化用快速构建，阶段交接前跑全量。KiCad 的一次 DRC、铺铜或渲染和一次求解本身就是多核任务，全机最多 3 个同时跑（各占四个核；用户 2026-12-07 定，试行，之前是一次一个），都经过 `core/heavy`（低优先级、限核、分名额、排队、停顿），不绕开它，这部分时间不省；批量计算先筛候选，再并行少数几个；派构建类子任务前查它要调的脚本里有没有进程池。 _Why:_ 六层废弃板的重建从 6 分钟涨到 70 分钟，后期每试一个想法要等一小时；H743 板上一个脚本并行跑 8 个 DRC，电脑硬复位两次；H743 的全量约 27 分钟，但迭代用的单组快速构建约 1 分钟，反馈回路是快的，原来“全量不超过 10 分钟”的门槛卡错了地方。
- **PROC-15** · exploring · 工具都在 `Tools/KiCadDesignTools/<类别>/`，板目录只放数据文件（`board.toml` 等、线束、原理图页），不放工具逻辑，每一步由构建入口 `python -m Tools.KiCadDesignTools.build <板目录> <步骤>` 跑。新工具直接按通用标准写进工具包：代码里没有板子或器件的角色，只按层用途、网络类和数据文件里的声明工作，不按层号和位号；不先在板子的分支上做原型、达标后再重写转正，`prototype/` 分支上试样子的脚本也不直接搬进工具包。每个工具配自带夹具的基准（`tests/<工具>/check.py`）和预期指标，`python -m Tools.KiCadDesignTools.regress` 一条命令跑完；排在用到它的那个阶段之前合入 `main`（PROC-17）。验收线还没定的检查（失败线、指标算式、阈值）先以“只列出”合入，板上有数后再开票定。 _Why:_ 六层废弃板的工具没有回归基线，改一处不知道坏了哪里；原型脚本是一次性的，带着已知缺口；H743 板的工具逻辑散在板目录的四十多个脚本里，下一块板要整份抄，2026-11-24 收进工具包后板目录只剩数据，重建逐字节不变；用户 2026-11-28：试样子的事已经由各张原型票做过，接口、数据文件、指标和带反例的夹具都已定；先原型后重写等于写两遍，还会让板子验证的不是最终合入的那一版。 _Source:_ [工具路线票](https://github.com/immorcoding/PCB/issues/19)、[工具 spec 的更正](https://github.com/immorcoding/PCB/issues/64#issuecomment-7240721716)
- **PROC-17** · exploring · 工具怎么改。新工具和现有工具的修改（通用化、修缺陷）一样走独立的执行 issue，和建板的 issue 分开，每张一个分支、一个 PR、带自带夹具的基准进 `main`，排在用到它的那个阶段之前合入；原型和验证板留在各自的分支，板子的分支在每个阶段开工前合并 `main`。在板上发现工具不对（新工具或已合并的修改），另开一张修工具的票改 `main`，不在板子的分支上就地修工具；每个工具仍在第一次用到它的阶段在真板上验，记进 `TOOLS.md`（PROC-18）。把关靠 `regress`：每次改跑该工具自己的基准，PR 合并前跑整套；预期数字因通用化而变时更新并写明原因。工具的基准夹具按它代表的情况命名和增加（间距、层数、拓扑），不带板名，新板只在带来没覆盖的情况时才加；板子自己的规则基准板（`rules_cases.py`）仍是每块板一份。做完的板在 `main` 上打工具标签并写进它的 `DESIGN.md`（用这个提交的工具可逐字节重建），之后工具改动不要求它还能重建。 _Why:_ 工具收进工具包时是原样搬的，二十多个模块还带着 H743 板的假定，改成面向通用后必然和原版本漂移，H743 的走线文件又直接调用工具接口；全量重建约 27 分钟，绑在每次修改上反馈回路太慢；修改攒在板子的分支上会和板子数据混成一个大合并，也绕开了基准；每块板一套夹具会让基准随板子数量增长；用户 2026-11-28：试样子的事已经由各张原型票做过，接口、数据文件、指标和带反例的夹具都已定；先原型后重写等于写两遍，还会让板子验证的不是最终合入的那一版。 _Source:_ [工具验证票](https://github.com/immorcoding/PCB/issues/38)
- **PROC-18** · exploring · 现有工具在新板型上先清查、再分类、再验。开工前清查工具里写死的板型假定，把工具分成原样验、小改后验、通用化后验、不验（冻结或被接替）；每个工具在第一次用到它的阶段、在真板上验。通过 = 只写数据文件就能跑完、输出至少 3 处和独立来源对上（独立复核子任务在停点前抽查）、指标表能进 `compare_runs`；只满足第一条记“能跑、未核对”。结果记在板目录的 `TOOLS.md`（每个工具一行：阶段、命令、提交号、结论、核对的数和来源、输出路径），交付时并进审查清单。不通过时：挡住阶段的修工具并加复现它的夹具；写死的值挪到数据文件，逻辑不分叉；用不到的记“不适用”；不挡阶段的记待办；绕开只用于已定要换掉的工具。 _Why:_ RK3568 首次摸底只跑了三个工具，就有两个给不出结论或跑不起来；没有口径时“能跑”会被当成“通过”。 _Source:_ [工具验证票](https://github.com/immorcoding/PCB/issues/38)
- **PROC-19** · exploring · 一块区域搬到下一块板靠数据文件，不复制板上的铜。要沿用的区域（核心块）的数据单独放在板目录的 `core/`，坐标以块里的主芯片中心为原点；板子在 `board.toml` 的 `[core] origin` 给块原点，只平移，不旋转不镜像。下一块板用 `build init --from` 新起，把 `core/` 原样带走重新生成。判“没走样”两条：`core/` 的文件和基线标签上的逐字节相同；冻结清单里的东西相对块原点的坐标和长度与基线相差不超过 0.001 mm。要改核心块，先回基线板改、重新过验收、打新标签，再带过去。 _Why:_ 用户 2026-11-28 定；复制板上的铜没法复查，重新生成加比对可以；摆位和走线文件原来都是板子左上角起算的绝对坐标，没有整块平移的功能。 _Source:_ [决定票](https://github.com/immorcoding/PCB/issues/60)

## Signals

- 2026-11-20 · PROC-15 · 起作用：`kisch.py` 分页、`impedance.py`、`dru_match.py`、`len_rules.py` 都配了 `scripts/tests/<工具>/check.py`，`scripts/regress.py` 一条命令跑完。摩擦：规则写“一块小基准板”，阻抗脚本没有板子，它的基准是闭式解加已公布的数；板子自己的规则基准板放在板目录，不在 `scripts/tests/`。
- 2026-11-20 · PROC-6 · 相关：规则这一步整套跑一遍约 3 分钟（基准板 1 分钟，逐条规则探测占大头，每条规则一次 DRC）。它只在改规则文件之后跑，不在每轮走线优化里跑；真板有了几千个对象之后的耗时没测过。
- 2026-11-20 · PROC-5 · 起作用，缺口同前：写阻抗脚本前查过现成的（`kicad-cli` 和自带的 pcbnew 都没有传输线计算；scikit-rf、atlc 等要另装，没装），结论只记在停点评论里，规则没说“为什么不用”记在哪。
- 2026-11-22 · PROC-6 · 相关：`build.sh route1` 全量 188 秒，快速构建不到 2 秒。`copper` 一步的电源过孔是对着线序草图副本放的，总线落到真板后由 `route1` 接替，不能再在真板上跑 `copper`。
- 2026-11-23 · PROC-5 · 被打破：规划工具写之前没调研求解器；事后在分叉会话里测了三个（scipy 自带的 HiGHS 1.2、HiGHS 1.16、CP-SAT 9.15，分支 `try/solver-test`，留档），带精确顺序约束的程序 7 分钟都到时限（114 / 110 / 109 个球），换求解器没用，是写法的问题。主会话之前向用户建议“装新求解器可能一次解出来”，这个建议是错的。
- 2026-11-24 · cite · PROC-15 · 起作用：工具从 `scripts/` 搬进 `Tools/KiCadDesignTools/` 后 7 个基准全过；busroute、track_shape 两个基准原来运行时从 `stm32h743_sdram/` 取空板叠层、工程文件、规则文件和 0.33 mm 焊盘的 BGA-90 封装，冻结进 `tests/busroute/fixture/`（`tests/track_shape/fixture/`）后预期数字一个没改就通过。
- 2026-11-24 · cite · PROC-6 · “一次只跑一个 KiCad 多核任务”现在由 `core.heavy.run` 对包里每一次 kicad-cli / KiCad python 启动强制（驱动、regress、手工直接跑工具、工具调工具都一样：低于正常优先级、四核、全机锁可重入、两次之间停 2 秒、查退出码）；两个并行开关 `BUSROUTE_PARALLEL`、`DRU_MATCH_JOBS` 已删。代价：两次之间的停顿让 `dru_match` 在规则基准板上 151 s → 212 s、`rules.fixture` 185 s → 256 s、一组走线构建 58 s → 70 s；H743 的 `route` 一步估计多 3–4 分钟，和 PROC-6 的“全量 ≤ 10 分钟”更远。停顿长短（`heavy.GAP`，`PCB_HEAVY_GAP`）要不要再调请主会话定。
- 2026-12-01 · friction · PROC-6 · [issue 73](https://github.com/immorcoding/PCB/issues/73)：重任务锁被占时 `regress` 直接退出、不排队，并行的子任务只好自己循环重试。
- 2026-12-02 · cite · PROC-6 · [issue 124](https://github.com/immorcoding/PCB/issues/124)：`regress` 和 `build` 现在排队等重任务锁（上限 `heavy.WAIT` = 3600 秒，`PCB_HEAVY_WAIT` 可改），打印在等谁；到上限或给了 `--no-wait` 时退出码 75，和“基准失败”的 1 分开。上面 issue 73 那条摩擦到此了结。
- 2026-12-02 · friction · PROC-6 · [issue 124](https://github.com/immorcoding/PCB/issues/124)：构建入口“已有 `kicad-cli` 在跑”的检查原先在拿锁之前，别的子任务持锁跑 `kicad-cli` 时这一步直接退出码 2 停下、不等；现在挪到拿锁之后。
- 2026-11-24 · friction · PROC-4 · R3：演示板的 `copper` 一步（`all` 里新加的）能跑完、退出 0，但其中的铜皮表 `copper.copper_table` 在演示板上崩溃（`[copper.table]` 没有 `part_a`）：这张表按 H743 的写法假定有一个 `routes_power.py` 电源组（`power_sites.json`、供电过孔、环路地过孔、晶振地），没有电源组的板没有表。表的退出码只是报告，不挡这一步；要不要把表拆成“铜皮连通 + 量的数”通用部分和电源组部分（后者可选）请主会话定。
- 2026-11-24 · cite · PROC-4 · 起作用：`analysis.compare_runs` 给有方向的项标“变差”（越少越好：未连接、DRC 和原理图一致性按类、`track_shape` 的缺陷数、几何发现和硬发现、有过孔上限的组每根的过孔数、等长组的 spread（基准组的窗口不算）、补线缺口、去耦超限和其他摆件问题、没有过孔的铺铜碎片、没匹配的规则；越多越好：布出的网络、组的结论、能出线的球；长度、坐标、槽长这类测量值没有方向），列在输出最前，有就退出 1（`--report-only` 只报）；process.md Signals 里 2026-11-24 那条“比数但不标变差”可以关掉。H743 的 `out/baseline` 对 `out/final`：356 个值不同，变差 0（local 组的硬发现 1 → 0、结论 False → True 是变好）。退出码的含义从“有差别就 1”改成“有变差才 1”，驱动的 `compare` 跟着变。
- 2026-11-27 · cite · PROC-15 · [差分对工具票](https://github.com/immorcoding/PCB/issues/36)：新工具的夹具用真实器件的尺寸（RK3568 的 0.65 球距、0.30 焊盘、五对真实的封装内引线差）和原型算出的数作预期，加四个必须报错的反例；先写检查后写生成。还没有写。
- 2026-11-27 · cite · PROC-4 · [差分对工具票](https://github.com/immorcoding/PCB/issues/36)：走线一步的指标表加差分对一节，每对一行，分“失败”和“只列出”两类。还没有写。
- 2026-11-27 · cite · PROC-15 · 起作用：摸底探针 `ring_capacity.py` 不搬进工具包，重写成新扇出工具的分配步，探针留在 `probe/rk3568-tools` 作对照，复现它四种情形的数是第一条基准；五组夹具在写工具之前定好，先写检查后写生成。
- 2026-11-27 · friction · PROC-15 · 碍事：`bga_fan` 是规则之前写的，没有任何基准，H743 入库的产物还被手工补丁过，重跑未必复现，这是这次不敢改它的主要原因。新工具定了“产物不许手改，人工干预写成数据文件里的钉住项”。
- 2026-11-27 · friction · PROC-15 · 写死项清查（只读）：工具收进 `Tools/KiCadDesignTools/` 时是原样搬的，二十多个模块仍带着 H743 板的假定（只有一个电源平面层和 `GND`、电源网络靠名字认、总线就是 SDRAM 字节组、一根网络两个焊盘、一个主芯片且存储器在东边、原点 100）。“板目录只放数据”做到了，“工具不依赖某块板”没有做到；位置清单在[工具验证票](https://github.com/immorcoding/PCB/issues/38)。`cu_sketch`、`busroute` 的 `tune` 和 `bundle`、`views.publish` 没读完。
- 2026-11-27 · user · PROC-15 · 用户更正：我先提议每次改工具都要 H743 全量重建且逐字节不变，用户指出工具改成面向通用后必然和原版本漂移，H743 的走线文件又直接调用工具接口，这个要求不成立。定为 H743 定在一个工具标签上，不再当回归基准（PROC-17）。
- 2026-11-27 · gap · PROC-4、PROC-15 · 没有规则写明“工具在新板上的验证记在哪里、怎样算通过”；定为板目录的 `TOOLS.md` 和三条通过口径（PROC-18），先在 RK3568 验证板上试。
- 2026-11-27 · PROC-17、PROC-18 · 用户在[工具验证票](https://github.com/immorcoding/PCB/issues/38)上逐条同意后新增，级别 exploring。整套 `regress` 的耗时（估十分钟上下）未实测。
- 2026-11-28 · cite · PROC-5、PROC-16 · [#55](https://github.com/immorcoding/PCB/issues/55)：用户在定 `planning/tee_plan` 的接口前要求先查 fly-by 和 T 型的设计指南；查完拓扑不变（维持 T 型），但分叉点要不要串 0 Ω 有了出处：只对 DDR4 的 T 型有要求（HDG 第 19 页、CHK 第 15 项）。
- 2026-11-28 · correction · PROC-15 · [#59](https://github.com/immorcoding/PCB/issues/59) 原型的做法：第 1 版只画圆点和连线、只按线宽之和估“放不放得下”，推荐了一个实际排不出来的排法；用户说看不出来，改成按真实线宽分层画、用脚本查间距后才发现。“样子”的原型要画出真实线宽的线并查间距。票上两处都记了这条（进展评论和决议）；PROC-15 管的是工具，原型怎么做没有规则。
- 2026-11-30 · cite · PROC-17 · H743 定在标签 `h743-toolchain`（`3518a9c`），重建核对通过（[issue 66](https://github.com/immorcoding/PCB/issues/66)）；四套旧夹具按情况改名（[issue 67](https://github.com/immorcoding/PCB/issues/67)），预期数字未动。
- 2026-11-30 · friction · PROC-17 · 依据里写整板重建约 27 分钟，2026-11-30 实测 `build stm32h743_sdram all` 41.7 分钟；`regress` 整套实测 5.7 分钟（14 个基准）。
- 2026-11-30 · friction · PROC-17 · “逐字节”重建在 `core.autocrlf=true` 的检出上只对入库内容成立：板文件、原理图、`finish.json` 写回时是 CRLF。用户 2026-11-30 定：换行符差异不算，内容一致就行。
- 2026-11-30 · cite · PROC-17 · 阻抗基准的新夹具按层序命名（`6layer_sgpsgs`、`6layer_sgssps`）。
- 2026-11-30 · cite · PROC-18 · [issue 72](https://github.com/immorcoding/PCB/issues/72)：“小改后验”一类的工具把写死的取值挪进了数据文件（`board.toml`、`silk.toml`、`place.toml`、叠层文件），逻辑没动、预期数字没变；清查时没读完的四个模块和工程模板补查了，属于模型改动的发现列在票上，留给各自的票。
- 2026-11-30 · contradiction · PROC-18 · [issue 72](https://github.com/immorcoding/PCB/issues/72)：工具索引写 `build init` 只取演示板的文件结构，实际把演示板的内容（H743 / SDRAM 的数据）整份复制；模板 C 的规则文件和规则用例也绑着 `BGA_MCU` / `BGA_SDRAM` 和 `HSE_*` 网络。起 RK3568 板时要留意，可能要另开一张骨架模板的票。
- 2026-11-30 · friction · PROC-17 · [issue 72](https://github.com/immorcoding/PCB/issues/72) 合并后 H743 板在 main 上的 `sch`、`layout`、`finish` 三步会停在新的必填项上，只能从标签 `h743-toolchain` 重建（规则里写明的后果，第一次真的发生）。
- 2026-12-01 · friction · PROC-17 · [issue 119](https://github.com/immorcoding/PCB/issues/119)：默认的 `regress` 到了 25 个基准、超过 10 分钟，`init` 一个就约 2 分钟。
- 2026-12-02 · friction · PROC-17 · [issue 124](https://github.com/immorcoding/PCB/issues/124)：默认的 `regress` 现在 27 个基准，约 11.5 分钟。
- 2026-12-01 · contradiction · PROC-15 · [issue 74](https://github.com/immorcoding/PCB/issues/74)：票上的验收数“341”取自摸底探针撞到时限时的现有解（界 342，未证明），新工具解出并证到 342。引用撞到时限的结果时要同时写界和“未证明”（`docs/tools.md` K63）。
- 2026-12-01 · cite · PROC-15 · [issue 74](https://github.com/immorcoding/PCB/issues/74)：扇出分配步是重写的，没有搬探针；基准先写，产物检查带五个必须报错的反例；整个 RK3568 求解（约 3 分钟）放在开关后面，默认一档 15 秒（PROC-6）。
- 2026-12-01 · cite · PROC-15 · [issue 73](https://github.com/immorcoding/PCB/issues/73)：扇出检查独立于求解，读板子；基准是一个手算的 5 × 5 球阵，五种失败各一个必须报错的反例，另有一例证明限值取自规则文件（孔到铜 0.2 改 0.21 后同一处由过变不过）。
- 2026-12-01 · friction · PROC-15 · [issue 81](https://github.com/immorcoding/PCB/issues/81)：只有票上要求的四个反例；另五种失败项（耳朵高度、腿距、蛇形幅度、过孔间距、不平行）有代码没有反例，补反例交给了 [issue 82](https://github.com/immorcoding/PCB/issues/82)。
- 2026-12-02 · cite · PROC-15 · [issue 75](https://github.com/immorcoding/PCB/issues/75)：扇出几何步直接写进工具包，夹具按情形命名（96 球 0.8 mm、201 球、636 球）；H743 的 BGA 只读比指标。重跑逐字节相同由基准断言。
- 2026-12-07 · change · PROC-6 · [issue 190](https://github.com/immorcoding/PCB/issues/190)：用户定，重任务从一次一个改成全机最多 3 个（试行，有问题回退）。起因：三个子任务排在一把锁后面，一次求解占锁一个多小时，另外两个空等；子任务按旧说法拒绝了用环境变量另起锁的做法。并行以后电脑有没有再复位，记在 `docs/tools.md` K98。
