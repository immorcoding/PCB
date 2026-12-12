#!/bin/sh
# Stage 4n: pour review/stage4l/l3pour/zones_proposed.sketch on a COPY of version E's committed board and measure as
# stage4m did for C (tools: the board worktree's own, merge of 8b807a9). sh l3.sh E
X=$1
S=C:/Users/22137/.claude/jobs/bf26d5cb/tmp/stage4n
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools
SRC=$WT/rk3568_ddr3_core
KPY=D:/KiCad/bin/python.exe
PY=E:/Anaconda/Anaconda3/python
B=$S/l3_$X/board
rm -rf "$S/l3_$X"; mkdir -p "$S/l3_$X" "$S/out"
cp -r "$SRC" "$B" && rm -rf "$B/out" "$B/review" "$B/probes" "$B/__pycache__"
cp "$S/ver$X/rk3568_ddr3_core.kicad_pcb" "$B/"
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
