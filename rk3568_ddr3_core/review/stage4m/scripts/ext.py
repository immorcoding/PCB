"""Stage 4m (from i220/ext.py): the numbers acc.py does not print: python ext.py <core dir> <assign stdout>"""
import json, os, re, sys
d = sys.argv[1]
L = json.load(open(os.path.join(d, "fan_assign.log"), encoding="utf-8"))["U1"]
A = json.load(open(os.path.join(d, "fan_assign.json"), encoding="utf-8"))["bga"]["U1"]
p = L["passes"][0]
st = lambda x: "%s%s %.0fs" % ("opt" if x.get("status") == 0 else "TL" if x.get("status") == 1 else "st%s" % x.get("status"),
                               "" if x.get("bound") is None or x.get("status") == 0 else " (bound %s)" % x.get("bound"), x.get("seconds", 0))
print("levels: place %s | assign(cost) %s | count %s | placeholders %s (out %s bound %s) | route %s" % (
    st(p["place"]), st(p["assign"]), st(p["count"]), st(L["placeholders"]), L["placeholders"]["out"], L["placeholders"]["bound"],
    ", ".join("%s %s" % (r["layer"], st(r)) for r in L["route"])))
sm = p.get("small", {})
print("small/lanes: %s %.0fs; parts first %s" % (sm.get("message"), sm.get("seconds", 0), sm.get("parts")))
c = p.get("caps", {})
rs = c.get("rounds", [])
if rs:
    r0 = rs[0]
    print("placing model (round 0): placed %s, %s, caps_bound %s proven %s; out %s/%s lost %s" % (
        r0["placed"], st(r0.get("place", {})), r0.get("place", {}).get("caps_bound"), r0.get("place", {}).get("caps_proven"),
        r0.get("out"), r0.get("of"), r0.get("lost")))
    print("rounds: " + "; ".join("%s:%s lost %s ball %s culprit %s gave %s" % (r["round"], r["placed"], r.get("lost"), r.get("ball"),
                                                                              r.get("culprit"), r.get("gave")) for r in rs))
print("bound %s widened %s caps seconds %s given %s" % (c.get("bound"), c.get("widened"), c.get("seconds"), c.get("given")))
K = A["capacitors"]
print("final placed %s; not %s" % (K["totals"]["placed"], [(r["ref"], r["why"]) for r in K["not"]]))
pl = K["placed"]
print("45 deg by package:", K["totals"].get("angles"))
for line in open(sys.argv[2], encoding="utf-8"):
    if line.startswith("U1:") or line.strip().startswith("GND:") and "U1" not in line:
        print("  " + line.rstrip())
    if line.startswith("U2"):
        break
print("phase seconds: lanes %.0f, parts-first %s, caps %s, placeholders %.0f, route %.0f, assign %.0f, count %.0f" % (
    sm.get("seconds", 0), (sm.get("parts") or {}).get("seconds"), c.get("seconds"), L["placeholders"].get("seconds", 0),
    sum(r.get("seconds", 0) for r in L["route"]), p["assign"].get("seconds", 0), p["count"].get("seconds", 0)))
