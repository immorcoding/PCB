import json, sys, collections
d = json.load(open(sys.argv[1], encoding="utf-8"))
print("keys", list(d))
print("layers", d["layers"])
for k in ("packages", "parts"):
    big = [p for p in d[k] if p["npads"] >= 600]
    for p in big:
        print(k, p["ref"], p["npads"], p["layer"], p["rot"], p["at"], p["fpid"])
        print(" pad sample", p["pads"][:2])
print("vias", len(d["vias"]), collections.Counter((v["drill"], v["w"], tuple(v["layers"])) for v in d["vias"]).most_common(8))
print("tracks", len(d["tracks"]), collections.Counter((t["layer"], t["w"]) for t in d["tracks"]).most_common(30))
print("zones", len(d["zones"]))
zc = collections.Counter((tuple(z["layers"]), z["net"]) for z in d["zones"])
for k, v in sorted(zc.items()):
    print("  ", k, v)
