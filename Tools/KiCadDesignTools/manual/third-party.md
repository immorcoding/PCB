# third_party: KiCadRoutingTools (auto_tracks, auto_clean, auto_tidy)

什么时候读这页：only when an autorouter is used by exception (RTE-4: by default every track is scripted), or when
reading the two older test boards' `route.py`.

KiCadRoutingTools: `Tools/KiCadRoutingTools/`, a git repository of its own, git-ignored. Its scripts assume their own
folder as cwd and run with `.venv/Scripts/python.exe -X utf8`.

| Tool | Command | What | Rule |
|---|---|---|---|
| `auto_tracks`, `auto_clean`, `auto_tidy` | `-m ...third_party.<tool> ...` | KiCadRoutingTools output: to JSON for replay, clean-up, straighten | RTE-4 |

## 用 KiCadRoutingTools 时（两块测试板上的做法）

- 内层只做平面时给它 `--layers F.Cu B.Cu`。
- 手工铜皮要锁住：工程的 `route.py --no-pour <副本>`（`stm32f411_minsys/`、`steval_fcu001v2/` 各有一个）写出的副本里手工铜皮是锁定的；另设 `KICAD_RIP_PREEXISTING=0 KICAD_FINALIZE_RIP=0`，加 `--keep-input-copper`。不这样它会拆掉手工走的差分对重走。
- 不让它缩尺寸：默认它会把过孔缩到 0.25 mm、线宽缩到 0.089 mm。用 `--escalation off --fab-tier standard`；`--same-net-pad-clearance 0.1` 禁止盘中孔。
- 0.5 mm 间距 IC 的扇出它在精确尺寸下过不了（四层板第一次 17/24）。把要换层的引脚用 0.45/0.2 过孔交错排成两三排，总线整组手工走，它只接过孔之后的长线。
- 分批跑，先走最受限的；一批失败的网络和它的邻居一起重跑（`--skip` 把它们从回放里去掉）。
- 结果抽成 JSON 由工程的 `route.py` 回放（`python -m Tools.KiCadDesignTools.third_party.auto_tracks`）；每次导入结果后跑 `third_party.auto_clean`，全部走通后跑 `third_party.auto_tidy --clearance 0.13`，再 DRC，再 `analysis.track_shape`。它会用一串 0.2 mm 竖线加 0.035 mm 斜线拼出非 45° 的斜线，逐段的角度检查查不出来。
- 它的线头常停在过孔中心旁边 0.05–0.25 mm 处（靠铜皮重叠连通，DRC 不报），重走时接到中心。
- 它的 `route_planes.py` 不用来铺铜和分割电源层（PWR-4，用户 2026-11-16 否决）。当时在占位板上试的是 0.24.0：一层分给多个网络写成 `--nets "A|B|C"`，一次约 10 秒；它会在同网络的球和过孔之间补短线，会往 `.kicad_pro` 里写值，没有外层局部铜皮的功能。

Other open-source KiCad tools and what they do: [docs/wiki/kicad-external-tools.md](../../../docs/wiki/kicad-external-tools.md).
