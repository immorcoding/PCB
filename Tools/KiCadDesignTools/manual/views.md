# views: pictures (pcb_view, layer_view, copper_view, place_view, finish_view, sketch_view, publish)

什么时候读这页：making a picture of a board, a layer, the copper, the placement, the silkscreen or the copper sketch,
or the release pictures. Pictures are qualitative only; numbers come from the tables (PROC-14).

| Tool | Command | What | Rules | Benchmark | Pitfalls |
|---|---|---|---|---|---|
| `pcb_view`, `layer_view` | `-m ...views.<tool> ...` | pictures with tracks and ratsnest (`[pcb_view] colours`, `[power] ground`); one layer with a coordinate grid in the board folder's local coordinates | PROC-14, RTE-6, RTE-9 | `tests/views` | |
| `copper_view` | `-m ...views.copper_view <board dir> <board> <out> [L1 ...] [--scale] [--window ... --name] [--slots] [--via-labels]` | the filled copper per layer (`[copper_view]`, `[power] ground`) | PROC-14 | `tests/views` (runs) | K31 |
| `place_view` | `-m ...views.place_view <board dir> dump [board]` (KiCad's python), then `... draw [x0 y0 x1 y1 name]` (matplotlib) | pads and courtyards of the placement, whole board or a window (`[place_view] label_strip`) | PROC-14, LAY-7 | `tests/views` (dump) | |
| `finish_view` | `-m ...views.finish_view <board dir> <board> <out>` (Edge) | the silkscreen over copper, both sides, close-ups of `[finish.view] close` | FIN-2, PROC-14 | | K31 |
| `sketch_view` | `-m ...views.sketch_view <board dir> <out>` (matplotlib, no pcbnew) | the copper sketch per layer with the package bodies, rule areas and holes of `place.toml` and `core/place.toml` (`[holes] r`: their drawn radius); a part with `gap_from = "balls"` where `placement.place` puts it, its ball field from the footprint file the board file names (`placement.ball_field`); without a copper sketch (no `[copper] sketch`, or no region on a layer) one placement picture `place.png`: outline, every part at its position (body or dot, reference, back side in orange), rule areas and holes; `sketch_plan(cfg)` gives the positions and `pictures(cfg)` what is drawn, both without matplotlib | LAY-1, LAY-7, PROC-14 | `tests/sketch_balls` (positions and pictures; the drawing is not checked) | K82, K83, K86 |
| `publish` | `-m ...views.publish <board dir> [--rest 20] [--stage all/dump/svg/png] [--only ...]` (Edge) | release pictures with net names (below) | PROC-11, PROC-14 | | K31 |

**发布用图**（驱动 `publish`，`views.publish <板目录> [--rest 20] [--stage all/dump/svg/png] [--only L1,L3,silk,all_layers,signal_layers]`）：板子拷到 `[publish] work`（`out/publish_work/`）只读；pcbnew 取线、圆弧、过孔、焊盘、铺铜填充，`kicad-cli pcb export svg --theme _builtin_default` 取层颜色和丝印，模块画 SVG 并加网络名，无头 Edge 按 ≤ 4000 px 分块截成 PNG 再拼。输出 `[publish] out`（`<板目录>/publish/`：每层整板 100 px/mm、MCU / SDRAM 局部 250 px/mm、叠层图，说明见那里的 `README.md`）。重活经 `core.heavy`、间隔 `--rest` 秒，约 15 分钟（每张 PNG 约 50 s）。不出 3D 图（3D 渲染在 `finish` 一步，或用户在 KiCad 的 3D 查看器里手工截）。

Known limit: `views.publish` handles at most 6 copper layers (a colour table by layer name); left so on purpose (user,
2026-11-30): boards above 6 layers are not planned, and the fix then is an interface for any layer count across the
tools, not a longer table.

`kicad-cli`'s console output is not UTF-8 (K31). To look at a local HTML page: Edge headless, see
[build.md](build.md).
