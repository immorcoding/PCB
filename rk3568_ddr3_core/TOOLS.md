# RK3568 + DDR3 核心块验证板：工具验证记录

每个工具在这块板上的验证，每个工具一行，在第一次用到它的阶段写（PROC-18；格式定在 [issue 38](https://github.com/immorcoding/PCB/issues/38) 的决议）。完整输出留在 `out/`，不贴进来；交付时并进审查清单。

结论只用这几种：**通过**（只写数据文件就跑完；输出至少 3 处和独立来源对上，由独立复核子任务在停点前抽查；指标表能进 `compare_runs`）、**能跑、未核对**（只满足第一条）、**不通过**、**不适用**、**通过、无基准**。`dru_match` 以“每条规则都命中”为准，不另抽。

| 工具 | 阶段 | 命令 | 提交号 | 结论 | 核对的数和来源 | 输出路径 |
|---|---|---|---|---|---|---|
| `build init`（骨架） | 1 | `build init rk3568_ddr3_core --parent out/init_rk`，再把 13 个文件搬进已有的板目录 | `b5386fd`（main 的工具） | 能跑、未核对（只算第一条：只写数据就能用）；不出指标表，不适用第三条 | 13 个文件和 `templates/skeleton/` 一致，板名换成了本板；板目录已存在时 `init` 拒绝（“exists already”），所以先起在临时目录 | 板目录本身 |
| `project.make_project`（构建的 `project` 一步） | 1 | `build rk3568_ddr3_core project` | `b5386fd` | 能跑、未核对（待独立复核抽查） | 自查三处：板厚 1.6504 mm 和 [板厂工艺能力](../docs/wiki/fab-capability.md) 的 3313E 合计 1.6504 一致；层表 L2_GND / L3_PWR / L4_SIG / L5_GND 和 #33 的层用途一致；网络类 `DDR3` 0.15、`DDR3_DIFF` 0.104 / 0.15、过孔 0.4 / 0.2 和 #46、#48 一致；规则区块写出了三个区名。不出指标表 | `rk3568_ddr3_core.kicad_pro`、`.kicad_pcb`、`.kicad_dru`、`fp-lib-table` |
| `rules.fixture`（规则基准板） | 1 | `build rk3568_ddr3_core rules --out rk3568_ddr3_core/out/stage1` | `b5386fd` | 能跑、未核对（待独立复核抽查） | 59 个用例 0 项不符（规格档 49 个 + 本板 10 个：e01–e02、d01–d05、d10–d12）；“没有被任何用例触发过的规则：无”；基准板上 16 条规则全部匹配到对象；只有规格档模板时是 49 个用例 0 项不符（`out/stage1_template`）。2026-12-03 加区外 DDR 线宽的四条规则（#96）后重跑：77 个用例 0 项不符（本板多 18 个：a01–a12、a20–a25），20 条规则全部匹配到对象，没有未触发的规则（`out/stage1_widths/rules/rules_fixture.txt`） | `out/stage1/rules/rules_fixture.txt`、`fixture.kicad_pcb` |
| `rules.dru_canary` | 1 | 同上（`rules` 一步） | `b5386fd` | 能跑、未核对 | `OK: custom rules loaded (corner_angle fired on the canary bend)` | `out/stage1/rules/canary.txt` |
| `rules.dru_match` | 1 | 同上（`rules` 一步，真板） | `b5386fd` | 不适用（阶段 1）：真板还没有对象，退出 2；“每条规则都命中”由基准板证明（`rules.fixture` 内部对基准板跑的同一检查：16 条、空匹配 0 条；2026-12-03 起 20 条、空匹配 0 条）。阶段 2、4 有对象后在真板上再验 | `FAIL: an unconditional probe matched nothing: the board has no objects to match` | `out/stage1/rules/dru_match.txt`、`.json` |
| `rules.len_rules` | 1 | 同上（`rules` 一步） | `b5386fd` | 不适用（阶段 1）：`length_groups.json` 和 `[[pairs.group]]` 还是空的（要网络名，`OPEN.md` #25），生成段为空，退出 0 | 生成段为空 | `out/stage1/rules/len_rules.txt` |
| `project.spec_check` | 1 | `python -m Tools.KiCadDesignTools.project.spec_check rk3568_ddr3_core` | `b5386fd` | 能跑、未核对 | 规格档 14 项都有行，`信号层数` 对 `board.toml:layers.roles` 一致（3 个信号层：信号 / 地 / 电源 / 信号 / 地 / 信号）；另 17 行规格档没有、不查。注意：写“待定：……”的 7 行被当成已填（只有单独的“待定”算空，#131）。2026-12-03 四项填了规格档起点值后重跑：退出 0，`decap_limit`、`island_min`、`big_cap_min` 三个数据源一致，“待定：……”剩 3 行（普通线的蛇形参数） | 终端输出（结论：齐全，和数据文件一致） |
| `analysis.compare_runs` | 1 | `python -m Tools.KiCadDesignTools.analysis.compare_runs rk3568_ddr3_core/out/stage1_template rk3568_ddr3_core/out/stage1` | `b5386fd` | 能跑、未核对 | 读进了 `rules` 一步的 6 个报告；标出 1 项变差：真板 `dru_match` 的空匹配 15 → 16（空板上每条规则都空，加了 `ddr3_via_clearance` 一条），可解释；基准板用例 49 → 59 | 终端输出 |
