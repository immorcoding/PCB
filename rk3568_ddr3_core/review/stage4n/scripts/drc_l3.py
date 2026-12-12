"""Count the violations of a kicad-cli DRC JSON report that involve an L3 item (an item description naming the layer
L3_PWR / In2.Cu), by type; also every type over the whole board for context. python -I drc_l3.py <drc.json>"""
import collections, json, sys

r = json.load(open(sys.argv[1], encoding="utf-8"))
L3 = ("L3_PWR", "In2.Cu")
allc, l3c, ex = collections.Counter(), collections.Counter(), collections.defaultdict(list)
for key in ("violations", "unconnected_items", "schematic_parity"):
    for v in r.get(key, []):
        t = v.get("type", key)
        allc[t] += 1
        descs = [i.get("description", "") for i in v.get("items", [])]
        if any(any(l in d for l in L3) for d in descs):
            l3c[t] += 1
            if len(ex[t]) < 4:
                ex[t].append(" | ".join(descs) + " @ " + ", ".join("(%.3f, %.3f)" % (i["pos"]["x"], i["pos"]["y"]) for i in v.get("items", []) if "pos" in i))
print("whole board:", dict(allc.most_common()))
print("involving L3:", dict(l3c.most_common()) or "none")
for t, xs in ex.items():
    print(" ", t)
    for x in xs:
        print("    ", x)
