"""Load two fan.toml files through planning.fanout.data.load (same board folder, same geo) and compare the problems."""
import sys, hashlib
from Tools.KiCadDesignTools.planning.fanout import data
board, f1, f2 = sys.argv[1:4]
use_plan = len(sys.argv) > 4 and sys.argv[4] == "plan"
SKIP = {"fan_path", "home", "frame", "part_frame", "dir"}
def canon(x, depth=0, seen=None):
    seen = seen if seen is not None else set()
    if depth > 12: return "<deep>"
    if isinstance(x, (str, int, float, bool, type(None))): return repr(x)
    if callable(x) and not hasattr(x, "__dict__"): return "<fn>"
    if id(x) in seen: return "<seen>"
    if isinstance(x, dict):
        return "{" + ",".join("%s:%s" % (canon(k, depth+1, seen), canon(v, depth+1, seen)) for k, v in sorted(x.items(), key=lambda kv: repr(kv[0]))) + "}"
    if isinstance(x, (list, tuple)): return "[" + ",".join(canon(v, depth+1, seen) for v in x) + "]"
    if isinstance(x, (set, frozenset)): return "{" + ",".join(sorted(canon(v, depth+1, seen) for v in x)) + "}"
    if hasattr(x, "__dict__"):
        seen = seen | {id(x)}
        return type(x).__name__ + "(" + ",".join("%s=%s" % (k, canon(v, depth+1, seen)) for k, v in sorted(vars(x).items()) if k not in SKIP and not callable(v)) + ")"
    return type(x).__name__
P1 = data.load(board, f1, use_plan=use_plan); P2 = data.load(board, f2, use_plan=use_plan)
c1, c2 = canon(P1), canon(P2)
print("loader problems equal:", c1 == c2, "len", len(c1), len(c2))
print(hashlib.sha256(c1.encode()).hexdigest()); print(hashlib.sha256(c2.encode()).hexdigest())
if c1 != c2:
    for i,(a,b) in enumerate(zip(c1,c2)):
        if a!=b: print(c1[max(0,i-300):i+200]); print('---'); print(c2[max(0,i-300):i+200]); break
