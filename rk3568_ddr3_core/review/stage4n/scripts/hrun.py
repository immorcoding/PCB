"""Run one KiCad-python script or one kicad-cli command through the repository's heavy lock (core.heavy).
Usage (from the tools' repository root): <python> hrun.py py <script> [args...] | cli <args...>"""
import os, sys
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import heavy

kind, rest = sys.argv[1], sys.argv[2:]
if kind == "py":
    r = heavy.kicad_py(rest[0], *rest[1:], timeout=3600)
else:
    r = heavy.kicad_cli(*rest, timeout=3600)
out = getattr(r, "stdout", None)
if isinstance(out, bytes):
    out = heavy.decode(out)
err = getattr(r, "stderr", None)
if isinstance(err, bytes):
    err = heavy.decode(err)
print(out or "")
if err:
    print("STDERR:", err[-4000:])
print("exit", r.returncode)
sys.exit(0 if r.returncode in (0, 5) else r.returncode)
