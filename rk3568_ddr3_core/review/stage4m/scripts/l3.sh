#!/bin/sh
# Stage 4m step 3: pour review/stage4l/l3pour/zones_proposed.sketch on a COPY of the board (version $1 = C or D, board
# state right after its commit) and measure as l3pour/measure.md. Tools: 3addedf worktree (cu_sketch, neck, heavy).
# sh l3.sh C
X=$1
S=C:/Users/22137/.claude/jobs/bf26d5cb/tmp/s4m
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/agent-a4c85d04e4eb5832a
SRC=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools/rk3568_ddr3_core
KPY=D:/KiCad/bin/python.exe
PY=E:/Anaconda/Anaconda3/python
B=$S/l3_$X/board
rm -rf "$S/l3_$X"; mkdir -p "$S/l3_$X"
cp -r "$SRC" "$B" && rm -rf "$B/out" "$B/review" "$B/probes" "$B/__pycache__"
cp "$S/ver$X/rk3568_ddr3_core.kicad_pcb" "$B/"   # the version's board as committed (stage4-verC / stage4-verD)
cp "$SRC/review/stage4l/l3pour/zones_proposed.sketch" "$B/"
cd "$WT" || exit 9
{
echo "== check"; "$KPY" -m Tools.KiCadDesignTools.copper.cu_sketch check "$B/zones_proposed.sketch" --board "$B/rk3568_ddr3_core.kicad_pcb"; echo "exit $?"
echo "== apply"; "$KPY" -m Tools.KiCadDesignTools.copper.cu_sketch apply "$B/zones_proposed.sketch" "$B/rk3568_ddr3_core.kicad_pcb"; echo "exit $?"
echo "== measure --refill"; "$KPY" -m Tools.KiCadDesignTools.copper.cu_sketch measure "$B/rk3568_ddr3_core.kicad_pcb" --refill --drc "$S/out/l3drc_$X.json" --json "$S/out/l3cu_$X.json"; echo "exit $?"
echo "== dump"; "$PY" "$S/hrun.py" py "$S/scripts/dump.py" "$B/rk3568_ddr3_core.kicad_pcb" "$S/data/l3$X.json" | tail -3
"$PY" -I "$S/scripts/norm.py" "$S/data/l3$X.json" "$S/data/l3${X}_n.json"
echo "== measure_l3"; "$PY" -I "$S/scripts/measure_l3.py" "$WT" "l3$X=$S/data/l3${X}_n.json"
echo "== drc_l3"; "$PY" -I "$S/scripts/drc_l3.py" "$S/out/l3drc_$X.json"
} > "$S/out/l3_$X.log" 2>&1
