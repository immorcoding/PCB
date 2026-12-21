"""Issue 275: run a solver-python script through core.heavy.run (machine-wide slots, low priority, four cores), with
PYTHONHASHSEED 0 (as the worker in nodes mode) and FANOUT_TRACE 1 (each solve on stderr); output to a log file.
Waits while the slots are busy. Refuses to start with less than 6 GB free. From the tools' worktree root:
    python hrunx.py <python> <log> <script> [args...]"""
import ctypes, os, subprocess, sys
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import heavy

PY = sys.argv.pop(1)


def free_gb():
    class MS(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = MS()
    m.dwLength = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.ullAvailPhys / 2 ** 30


log = sys.argv[1]
for k in range(200):
    g = free_gb()
    if g < 6.0:
        print("free %.1f GB < 6: waiting" % g, flush=True)
        heavy.rest(60)
        continue
    with open(log, "ab") as f:
        f.write(("== start, free %.1f GB: %s\n" % (g, " ".join(sys.argv[2:]))).encode())
        f.flush()
        r = heavy.run([PY] + sys.argv[2:], cwd=os.getcwd(), stdout=f, stderr=subprocess.STDOUT, timeout=10800,
                      env={"PYTHONHASHSEED": "0", "FANOUT_TRACE": "1", "PYTHONUNBUFFERED": "1"})
    if r.returncode != heavy.BUSY:
        break
    heavy.rest(30)
print("EXIT", r.returncode, flush=True)
sys.exit(r.returncode)
