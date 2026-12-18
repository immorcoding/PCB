"""Copper trial, step 5: the after pictures, the same twelve views as version F's before set (scripts/views_F.py:
same layers, frames and scales), drawn from the filled board copy, one views.layer_view at a time through core.heavy.
Run from the worktree root:
    python rk3568_ddr3_core/review/stage4o/copper_trial/scripts/views_trial.py [name ...]"""
import os, sys
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import heavy
B = "E:/Projects/claude_workspace/PCB-copper-trial/rk3568_ddr3_core/rk3568_ddr3_core.kicad_pcb"
O = "rk3568_ddr3_core/review/stage4o/copper_trial/views/after/"
os.makedirs(O, exist_ok=True)
LAY = {"L1": "F.Cu", "L3": "In2.Cu", "L4": "In3.Cu", "L6": "B.Cu"}
FRAMES = {"u1": (14.5, 14.5, 38.5, 38.5, 60), "u2": (0.5, 10.0, 13.5, 29.0, 80), "u3": (13.5, 0.5, 32.5, 13.5, 80)}
JOBS = [("%s_%s" % (u, L), L) + FRAMES[u] for u in ("u1", "u2", "u3") for L in ("L1", "L3", "L4", "L6")]
only = sys.argv[1:]
for name, L, x0, y0, x1, y1, sc in JOBS:
    if only and name not in only:
        continue
    for k in range(40):
        r = heavy.kicad_py("Tools.KiCadDesignTools.views.layer_view", B, O + name + ".png", LAY[L], x0, y0, x1, y1, sc)
        if r.returncode != heavy.BUSY:
            break
        heavy.rest(30)
    print(name, L, (x0, y0, x1, y1), sc, "exit", r.returncode, heavy.decode(r.stderr or b"")[-200:].strip()[-120:], flush=True)
