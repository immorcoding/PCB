# Inbox: probe/rk3568-tools

- 2026-11-26 · cite · RUL-12 · 起作用：RK3568 BGA-636 的球距计算表由脚本出（`rk3568_ddr3_core/probes/survey/ring_capacity.py`，规格档 C 和嘉立创下限各一张），接上 11-24 那条“没有工具”的摩擦；脚本是探针，转不转正待定。
- 2026-11-26 · friction · LAY-2 · `placement.escape_check` 在 636 球上 342 / 342 个信号球都报“L1 不打孔出”（K43，逐球单独判，不算容量），对深球阵给不出结论；电源只认 GND 和 `+` 开头的网络名，RK 的 43 个电源要手写 `--plane`。
- 2026-11-26 · friction · RTE-13 · `planning.bga_fan` 写死了 H743 的结构（必须有 `[block] sdram`、每颗封装一个电源网络、电源球不共用过孔、不收不打孔的 L1 出法、`bus_prefix` 的网络不扇出）；只用数据绕过能在 636 球上跑（27089 变量，求解 14.9 s）。
- 2026-11-26 · friction · RUL-1 · 模板 C 的网络类匹配 `*/-*` 把 12 个带 `/-/` 的 RK 引脚全名分进了 PWR 类；正式起板用短网络名。
- 2026-11-26 · cite · PROC-14 · 起作用：#42 的“球阵斜 45°”对着数据手册封装图（第 21、22 页）和官方 PADS 封装逐球核对，球阵是正交 0.65 mm，636 / 636 一致；45° 是官方板上的摆放角度。
- 2026-12-03 · cite · RUL-2 · 起作用：RK3568 验证板区外 DDR 线宽按层写成四条规则（`ddr3_width_outer` / `_l4`、`ddr3_diff_width_outer` / `_l4`，正好等于，报错；#96 用户 2026-12-02），基准板每类在 L1、L4、L6 各一个合规和一个违规用例，区内和出区换宽另有 6 个；77 个用例 0 项不符，20 条规则都匹配到对象。L4 写 `In3.Cu`，条件里 `A.Layer == ...` 对 `track_width` 生效（K61 只说 `diff_pair_gap` 不行）。
- 2026-12-03 · friction · RUL-2 · `rules.dru_match` 把条件字符串里的 `'B.Cu'` 当成 B 一侧（正则 `\bB\.`），探针丢掉了 `(A.Layer == 'F.Cu' || A.Layer == 'B.Cu')` 一句，两条外层线宽规则报“A side only”：层的那一半没被探针证明，只靠基准板用例证明。
- 2026-12-03 · friction · RUL-1 · `cfg.rules()`（`busroute.profile._read_dru`）把 `ddr3_via_clearance`（条件里是 `!A.intersectsArea(...)`，区外规则）当成区内间距规则读：RK3568 板的 `clr_area` 读成 0.15，应是 `bga_clearance` 的 0.09；`b63c266` 起就这样，这次加的线宽规则不影响 `w_area`（仍 0.09）。用 `clr_area` 的工具在这块板上会拿错区内间距。
- 2026-12-03 · friction · PROC-8 · `spec_check` 对“外层铺铜最小铜宽”只能比 `copper.sketch` 铺地区的 `minwidth`：草图在阶段 5 才有区，现在写 `copper.sketch:L1_GND.minwidth` 会失败（no region），写 `copper.sketch:minwidth` 读到的是 `cu_sketch` 代码里的缺省 0.2（文件里没有这一行也不报），会把起点值 0.3 判成不一致。这一行暂不写数据源。
- 2026-12-03 · cite · RUL-2 · 起作用：RK3568 板复核后补的用例：DDR 线到异网络过孔盘正好 0.150 不报（d06、d07，#47 / #53 批准的排法正压在这个下限上）；四条区外线宽规则各从另一侧再破一次（a13–a15）；一根网络被两个类的模式同时匹配（DDR3 / DDR3_DIFF 加 PWR）时 KiCad 10.0.8 把类叫 `PWR,DDR3`，`A.NetClass == 'DDR3'` 和 `== 'PWR'` 都照样命中，和 `A.hasNetclass('DDR3')` 结果相同（m01–m04，两种写法各跑一次），规则保持 `==`。
- 2026-12-03 · friction · RUL-2 · 规则基准板的 `f.class_net` 只给一根网络一个类，`class_patterns` 还拦着板子自己的模式把它分进第二个类；要测“两个类”只能往 `f.classes` 里塞一个带 `*` 的模式键（`<net>*` -> PWR），用的是工具的内部字典，不是接口。
- 2026-12-03 · friction · RUL-1 · `make_project` 只把差分对的线宽、间隙写进网络类，`diff_pair_via_gap` 留着模板的 0.25（本板 0.20，`[project.diff_pairs]` 的 `via_gap` 只进了差分对尺寸表）；工具票 #132。
