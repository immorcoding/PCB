# Copper trial: the ball region's supply copper after the fan-out (RK3568 + DDR3 core board, version F)

First use of the step "求解之后推荐做的事" of the fan-out guide (`Tools/KiCadDesignTools/planning/fanout/GUIDE.md` on
branch `docs/fanout-guide`, sections 1 and 8), on a **copy** of the board. Issue 99 follow-up; nothing of the board
folder (`rk3568_ddr3_core.kicad_pcb`, `copper.sketch`, `core/*`, `board.toml`) was changed (sha256 of the board file
before and after the trial: `167297aa…`, `logs/board_sha_before_apply.txt`).

## What was done

- **Scope**: U1's five large supplies (VCC_DDR, VDD_CPU, VDD_LOGIC, VDD_GPU, VDD_NPU) on L3, inside the rule area
  `BGA_SOC`. Not done: ground (L2 / L5, outer pours), the small supplies past their track ends, U2 / U3 (no territory
  planned by the solver: `plan.md` last section).
- **Copy**: `E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/` (the whole board folder, scratch). The
  resulting board is committed here as `rk3568_ddr3_core_trial.kicad_pcb` (filled, saved by kicad-cli).
- **Plan** (`plan.md`, data `plan_data.json`): the L3 territories rebuilt from `core/fan_plan.toml` (the product holds
  no polygon), pulled back by the planner's half gap, four 0.1 mm corner squares cut, one polygon per net, all edges
  0 / 90°. Sketch `trial.sketch`: `cu_sketch check` 0 errors / 0 warnings, with and without the board.
- **Result** (`result.md`, `result.csv`): every zone fills as one piece; 36 / 36 vias and 44 / 44 balls of the five nets
  joined; DRC 759 / 309 → 758 / 308, no new type, no hard type.
- **Pictures**: `views/before/` (copied from `../views/`) and `views/after/`, the twelve `views.layer_view` frames of
  version F. **All twelve after pictures are byte-equal to the before ones**: `layer_view` draws tracks, pads and vias,
  no zone fill. Extra: `views/copper_view/before|after/L3_u1.png`, `L6_u1.png` (`views.copper_view`, which draws the
  fills; before = the worktree board read only, after = the copy).

| Net | Zone asked / filled mm² | Pieces | Vias joined | Balls joined | Narrowest connection (`cu_sketch measure`) |
|---|---|---|---|---|---|
| VCC_DDR | 93.95 / 75.73 | 1 | 12 / 12 | 14 / 14 | 1.030 mm at (122.58, 124.85) |
| VDD_CPU | 84.01 / 67.78 | 1 | 9 / 9 | 10 / 10 | 2.098 mm at (131.40, 120.58) |
| VDD_LOGIC | 26.22 / 20.43 | 1 | 7 / 7 | 10 / 10 | 0.746 mm at (125.83, 125.83) |
| VDD_GPU | 25.09 / 19.80 | 1 | 4 / 4 | 5 / 5 | 0.906 mm at (125.39, 128.31) |
| VDD_NPU | 10.25 / 8.95 | 1 | 4 / 4 | 5 / 5 | 1.483 mm at (132.70, 125.45) |

## Commands, in order (worktree root; every KiCad job through `core.heavy`, one at a time)

```sh
# 0. the copy (scratch)
cp -a rk3568_ddr3_core E:/Projects/claude_workspace/PCB-copper-trial/
CP=E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core
T=rk3568_ddr3_core/review/stage4o/copper_trial
S=rk3568_ddr3_core/review/stage4o/scripts
# 1. plan: territories -> sketch text and plan tables (plain Python + numpy; imports planning.fanout.outline)
python $T/scripts/plan_l3.py $CP $T
python $T/scripts/plan_md.py $CP $T
cp $T/trial.sketch $CP/trial.sketch            # the sketch must sit in a board folder for its planes check
python -m Tools.KiCadDesignTools.copper.cu_sketch check $CP/trial.sketch
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch check $CP/trial.sketch --board $CP/rk3568_ddr3_core.kicad_pcb
# 2. before: refill + DRC on the copy (= version F; the saved board stayed byte-equal)
python $S/drc.py $CP/rk3568_ddr3_core.kicad_pcb $T/logs/drc_before.json --refill
# 3. write the zones (clears every saved fill), then refill + DRC
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch apply $CP/trial.sketch $CP/rk3568_ddr3_core.kicad_pcb
python $S/drc.py $CP/rk3568_ddr3_core.kicad_pcb $T/logs/drc_after.json --refill
# 4. numbers
python $S/hpy.py Tools.KiCadDesignTools.copper.cu_sketch measure $CP/rk3568_ddr3_core.kicad_pcb --drc $T/logs/drc_after.json --json $T/logs/measure.json
python $S/hpy.py Tools.KiCadDesignTools.copper.copper_table $CP $CP/rk3568_ddr3_core.kicad_pcb <out>   # refused, see below
python $S/hpy.py $(pwd -W)/$T/scripts/conn_l3.py $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/logs/conn_l3.json
python $S/hpy.py $(pwd -W)/$T/scripts/probe_passage.py $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/logs/conn_l3.json
python $T/scripts/result.py $T
# 5. pictures
python $T/scripts/views_trial.py               # views.layer_view x 12, as scripts/views_F.py
python $S/hpy.py Tools.KiCadDesignTools.views.copper_view $CP $CP/rk3568_ddr3_core.kicad_pcb $(pwd -W)/$T/views/copper_view/after L3 L6 --window 14.5 14.5 38.5 38.5 --name u1 --scale 60
```

Run times: each heavy job 1–50 s (`cu_sketch measure` 48 s, refill + DRC 6–8 s, each picture under 1 s). Free memory
16–17 GB throughout. No environment variable set.

## Where the guide (and the tools it names) fell short

1. **The product holds no shape.** §8 says "按产物画一遍球区的电源铜皮", but `fan_assign.json` `outlines` has only
   `area`, `pieces`, `holes`, `closed` per (net, layer). The polygons have to be rebuilt from the plan file
   (`core/fan_plan.toml` `[[bga.U1.block]]` `rects`) with `planning.fanout.outline.pieces`, the way `neck.py` does it;
   the guide says neither. (Rebuilt areas equal the product's to 4 decimals.)
2. **Frames.** The product is in BGA-centre mm; the sketch in local mm with an `origin`; U1's position has to be read
   from the board. Not in the guide.
3. **The territories touch each other.** The planner applies its block `gap = 0.2` at plan time ("each keeps half off a
   shared edge", `neck.py` `Region`); the drawn copper needs the gap made explicit. The half offsets leave 0.1 /
   0.141 mm at T junctions and corners (`cu_sketch check`: 3 `[gap]` errors), so a second, non-product cut was needed
   (four 0.1 mm squares, `plan.md`). The guide gives no rule for either.
4. **Which gap.** Profile C / `DESIGN.md` 本板取值 / PWR-8 say 0.5 mm between L3 blocks; the planner plans with 0.2.
   The trial uses 0.2 (the product's meaning); with 0.5 each territory would lose 0.25 mm per shared edge. Undecided.
5. **Sketch parameters for this step are not given.** Needed: `gap 0.2`, `minedge 0.1` (the default 0.2 refused six
   0.100 / 0.125 mm edges that the half gap leaves on the planner's 0.325 mm rect steps), `area BGA_SOC minwidth=0.1
   layers=L3` (DESIGN 0.10), `plane_clearance` (left at 0.127, see 6).
6. **The clearance model differs from KiCad's fill.** The planner's necks assume clearance 0.09 / hole clearance 0.2
   (0.10 mm of copper between two other-net vias 0.65 apart). KiCad fills with the PWR net class's 0.127 from the via
   pad (the rule `bga_clearance` 0.09 excludes zones): **0.094–0.096 mm** of copper there
   (`logs/probe_passage.log`), below the zone's minimum width 0.1 and DESIGN's 0.10 — KiCad kept it, no DRC item. 4
   such passages filled empty (`result.csv` `empty_at`: VCC_DDR GND/GND at (125.175–125.825, 121.275); VDD_CPU
   VCCIO_FLASH/GND (129.075, 122.575–123.225), VCCIO_SD/GND (131.675–132.325, 123.875), USB3_OTG0_ID/SDMMC0_D1
   (132.0–132.65, 123.55)). Nothing was cut off by them on this board.
7. **The tools listed in §8 do not all fit this step.**
   - `copper.supply_check` measures each ball to the **board edge** and needs `board.toml [supply_check]`; copper that
     stops at the rule area reaches no edge, so every ball would read 0. Not run. No tool gives ball → zone across
     layers in one number.
   - `copper.copper_table` refused: `E:\Projects\claude_workspace\PCB-copper-trial\rk3568_ddr3_core\board.toml:
     copper.table.nets is missing` (ConfigError, exit 1); it also reads `<out>/measure.json` and `<out>/drc.json`. The
     guide quotes the README row but not these preconditions.
   - `cu_sketch measure` worked and gives the per-zone numbers; `apply` clears every saved fill on the board (the
     pad-block zones too), so a refill must follow — worth one line in the guide.
8. **Pictures.** The guide names no picture tool; version F's `views.layer_view` draws no zone, so its after set is
   byte-equal to the before set. `views.copper_view` draws the fills (it ran on this board as it is).
9. **Not said**: whether the step also redraws or keeps the L6 pad blocks (the draw step's `fanout-pad:` zones;
   `cu_sketch apply` leaves them, `cu_sketch read` was not tried on them); whether the copper should stop at the rule
   area or follow the planner's "at the field's edge the plane goes on" (the rects stop at ±10.4 inside `BGA_SOC` ±10.5,
   so nothing was clipped); what to do for the DRAM chips (no territory; VCC_DDR's 18 balls each on U2 / U3).
10. **No build step.** Everything is module calls through the stage-4o wrappers (`hpy.py`, `drc.py`); the guide could
    quote the command list above.

## What looks wrong or unfinished

- The 0.2 / 0.5 gap question (item 4) and the 0.096 mm passages (item 6) are open; both bear on PWR-8 / PWR-5 and on
  the planner's neck model.
- `measure`'s narrowest connection against `DESIGN.md` 大电源铜宽 near the balls (HDG): VCC_DDR 1.030 vs 3.05,
  VDD_CPU 2.098 vs 2.29, VDD_LOGIC 0.746 vs 1.52, VDD_GPU 0.906 vs 1.27, VDD_NPU 1.483 vs 1.27. Not the same measure
  (measure: the narrowest strip holding the zone's vias together; HDG: the supply's width near the balls), listed only.
  The guide says the step-4 copper is not accepted by area; the widths are checked at the pour stage.
- Unconnected items of the five nets after the trial: VCC_DDR 53, the others 2 each (VDD_LOGIC 3 → 2); every via and
  ball of these nets inside `BGA_SOC` is joined, so the rest involves items the trial does not cover (e.g. VDD_CPU's
  C31 pad at board (188.325, 156.1)); not looked into item by item.
- The pictures are for the user's review; they were checked only for existing and not being empty.
