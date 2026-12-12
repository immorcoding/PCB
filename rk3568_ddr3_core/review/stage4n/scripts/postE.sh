#!/bin/sh
# Stage 4n E, after geometry (exit 1 on the known VDD_LOGIC pad_block finding only): draw, refill + DRC, check.
WT=E:/Projects/claude_workspace/PCB/.claude/worktrees/rk3568-tools
B=$WT/rk3568_ddr3_core
PY=E:/Anaconda/Anaconda3/python
T=C:/Users/22137/.claude/jobs/bf26d5cb/tmp/stage4n
O=$B/out/stage4n/E
cd "$WT" || exit 9
mkdir -p "$O"
d0=$(date +%s)
"$PY" $T/hpy.py Tools.KiCadDesignTools.planning.fanout.draw "$B" --check "$O/drawcheck" > "$1.draw.log" 2>&1
echo "draw exit $? seconds $(( $(date +%s) - d0 ))" > "$1.post"
d0=$(date +%s)
"$PY" $T/drc.py "$B/rk3568_ddr3_core.kicad_pcb" "$O/drc.json" --refill > "$1.drc.log" 2>&1
echo "drc exit $? seconds $(( $(date +%s) - d0 ))" >> "$1.post"
d0=$(date +%s)
"$PY" $T/hpy.py Tools.KiCadDesignTools.planning.fanout.check "$B" --json "$O/fanout_check.json" --txt "$O/fanout_check.txt" > "$1.check.log" 2>&1
echo "check exit $? seconds $(( $(date +%s) - d0 ))" >> "$1.post"
date >> "$1.post"
