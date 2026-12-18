"""planning.fanout.data.load of two board folders (each its own fan.toml, fan_plan.toml, geo.json) compared."""
import sys, hashlib, importlib.util
spec = importlib.util.spec_from_file_location("lc", sys.argv[0].replace("loadcmp2.py", "loadcmp_lib.py"))
from Tools.KiCadDesignTools.planning.fanout import data
SKIP = {"fan_path", "home", "frame", "part_frame", "dir"}
def canon(x, depth=0, seen=frozenset()):
    if depth > 14: return "<deep>"
    if isinstance(x, str): return repr(x.replace("\\", "/").replace(sys.argv[1], "<B>").replace(sys.argv[2], "<B>"))
    if isinstance(x, (int, float, bool, type(None))): return repr(x)
    if id(x) in seen: return "<seen>"
    if isinstance(x, dict):
        return "{" + ",".join("%s:%s" % (canon(k, depth+1, seen), canon(v, depth+1, seen)) for k, v in sorted(x.items(), key=lambda kv: repr(kv[0])) if k not in ("board",)) + "}"
    if isinstance(x, (list, tuple)): return "[" + ",".join(canon(v, depth+1, seen) for v in x) + "]"
    if isinstance(x, (set, frozenset)): return "{" + ",".join(sorted(canon(v, depth+1, seen) for v in x)) + "}"
    if hasattr(x, "__dict__") and not callable(x):
        return type(x).__name__ + "(" + ",".join("%s=%s" % (k, canon(v, depth+1, seen | {id(x)})) for k, v in sorted(vars(x).items()) if k not in SKIP and not callable(v)) + ")"
    return "<%s>" % type(x).__name__
c = [canon(data.load(b)) for b in sys.argv[1:3]]
print("loader problems equal:", c[0] == c[1], len(c[0]), len(c[1]))
for s in c: print(hashlib.sha256(s.encode()).hexdigest())
if c[0] != c[1]:
    i = next(i for i, (a, b) in enumerate(zip(*c)) if a != b)
    print(c[0][max(0, i-400):i+150]); print("---"); print(c[1][max(0, i-400):i+150])
