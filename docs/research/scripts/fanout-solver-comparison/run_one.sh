#!/usr/bin/env bash
# One timing run: the quiet check (waits while another python / kicad process is busy, up to 30 min), then the runner
# through core/heavy (hrunx.py, cwd = the 0234f6a snapshot). Usage: run_one.sh <tag> <a|b|c> <model>
X=E:/Projects/claude_workspace/temp/pcb-scratch/solver-exp
cd /e/Projects/claude_workspace/temp/pcb-scratch/solver-exp/code_0234f6a || exit 2
tag=$1; s=$2; m=$3
case $s in
  a) PY=E:/Anaconda/Anaconda3/python; SC=run_scipy.py ;;
  b) PY=$X/../solver-venv/venv/Scripts/python.exe; SC=run_highspy.py ;;
  c) PY=$X/../solver-venv/venv/Scripts/python.exe; SC=run_cpsat.py ;;
esac
for k in $(seq 1 30); do
  q=$(E:/Anaconda/Anaconda3/python $X/quiet.py)
  echo "$(date +%T) $tag quiet check: $(echo "$q" | tail -1)" >> $X/runs.log
  echo "$q" | head -n -1 | sed 's/^/    /' >> $X/runs.log
  echo "$q" | tail -1 | grep -q '^QUIET' && break
  sleep 60
done
CPSAT_LIMIT=${CPSAT_LIMIT:-1800} python $X/hrunx.py $PY $X/$tag.log $X/$SC $X/$m.mps $X/$tag.json
echo "$(date +%T) $tag done: exit $?" >> $X/runs.log
grep -E "RESULT" $X/$tag.log | tail -1 | cut -c1-400
