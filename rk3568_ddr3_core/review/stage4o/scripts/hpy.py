"""Run one KiCad-python module through core.heavy (one at a time, waits while the lock is taken); prints exit and
output tails. Usage (repository root): python rk3568_ddr3_core/out/stage4l/diag/hpy.py <module> [args...]
   or: python .../hpy.py --cli <kicad-cli args...>"""
import os, sys
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import heavy
args = sys.argv[1:]
for k in range(40):
    if args[0] == "--cli":
        r = heavy.kicad_cli(*args[1:])
    else:
        r = heavy.kicad_py(*args)
    if r.returncode != heavy.BUSY:
        break
    heavy.rest(30)
print("EXIT", r.returncode)
print(heavy.decode(r.stdout or b"")[-4000:] if isinstance(r.stdout, bytes) else (r.stdout or "")[-4000:])
print(heavy.decode(r.stderr or b"")[-3000:] if isinstance(r.stderr, bytes) else (r.stderr or "")[-3000:])
sys.exit(r.returncode)
