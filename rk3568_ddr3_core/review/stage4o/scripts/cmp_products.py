"""Stage 4o (version F): compare a fan-out product (fan_assign.json / fan_geom.json) with J8's, times left out.

    python cmp_products.py <ours.json> <J8's.json>

A key counts as a time when its name is one of TIME_KEYS or ends in "_s" / "seconds"; every other difference is
listed with its path (at most 200)."""
import json, sys

TIME_KEYS = {"seconds", "time", "secs", "wall", "vt", "elapsed", "nominal_s", "budget_s", "started", "date"}


def is_time(k):
    k = str(k)
    return k in TIME_KEYS or k.endswith("_s") or k.endswith("seconds") or k.endswith("_secs")


out = []


def diff(a, b, p=""):
    if len(out) > 200:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if is_time(k):
                continue
            if k not in a or k not in b:
                out.append("only in %s: %s/%s" % ("ours" if k in a else "J8", p, k))
            else:
                diff(a[k], b[k], "%s/%s" % (p, k))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("length %s: %d / %d" % (p, len(a), len(b)))
        for i, (u, v) in enumerate(zip(a, b)):
            diff(u, v, "%s[%d]" % (p, i))
    elif a != b:
        out.append("value %s: %r / %r" % (p, str(a)[:120], str(b)[:120]))


A = json.load(open(sys.argv[1], encoding="utf-8"))
B = json.load(open(sys.argv[2], encoding="utf-8"))
diff(A, B)
print("%s vs %s: %s" % (sys.argv[1], sys.argv[2], "EQUAL (times left out)" if not out else "%d differences%s" % (
    len(out), " (first 200)" if len(out) > 200 else "")))
for line in out:
    print("  " + line)
