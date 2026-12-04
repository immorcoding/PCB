"""Put a dump (dump.py) into the SoC-centre frame of our board: x east, y south, unrotated, ball (row r, column c),
0-based, at ((c - 13.5) * 0.65, (r - 13.5) * 0.65); A1 at the north-west corner. The frame is fitted by ball name over
all 636 balls (least-squares rigid transform, reflection tried too). Layers renamed L1..L6.
Usage: python -I norm.py <dump.json> <out.json>"""
import json, math, sys

ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
P = 0.65


def ball_rc(name):
    i = 0
    while i < len(name) and not name[i].isdigit():
        i += 1
    if i == 0 or i == len(name) or name[:i] not in ROWS:
        return None
    return ROWS.index(name[:i]), int(name[i:]) - 1


d = json.load(open(sys.argv[1], encoding="utf-8"))
LMAP = {l: "L%d" % (k + 1) for k, l in enumerate(d["layers"])}
src, dst, balls = [], [], {}
for p in d["soc"]["pads"]:
    rc = ball_rc(p["n"]) if p["n"] else None
    if rc is None:
        continue
    r, c = rc
    src.append(p["at"])
    dst.append(((c - 13.5) * P, (r - 13.5) * P))
    balls[p["n"]] = p
assert len(src) == 636, len(src)


def fit(refl):
    n = len(src)
    S = [((x, -y) if refl else (x, y)) for x, y in src]
    mx = sum(p[0] for p in S) / n
    my = sum(p[1] for p in S) / n
    nx = sum(p[0] for p in dst) / n
    ny = sum(p[1] for p in dst) / n
    a = b = 0.0
    for (x, y), (u, v) in zip(S, dst):
        x, y, u, v = x - mx, y - my, u - nx, v - ny
        a += x * u + y * v
        b += x * v - y * u
    th = math.atan2(b, a)
    c, s = math.cos(th), math.sin(th)

    def T(q):
        x, y = q
        if refl:
            y = -y
        x, y = x - mx, y - my
        return (c * x - s * y + nx, s * x + c * y + ny)
    res = max(math.dist(T(q), t) for q, t in zip(src, dst))
    return res, th, T


r0 = fit(False)
r1 = fit(True)
res, th, T = min(r0, r1, key=lambda r: r[0])
refl = r1[0] < r0[0]
print("fit residual %.4f mm (no reflection %.4f, reflection %.4f), rotation %.2f deg" % (res, r0[0], r1[0], math.degrees(th)))
assert res < 0.02
rd = lambda q: [round(v, 4) for v in T(q)]
out = {"file": d["file"], "layers": [LMAP[l] for l in d["layers"]], "layer_names": LMAP, "reflected": refl,
       "rotation_deg": math.degrees(th), "residual": res, "balls": {}, "vias": [], "tracks": [], "parts": [], "zones": []}
for n, p in balls.items():
    out["balls"][n] = {"at": rd(p["at"]), "net": p["net"], "size": p["size"]}
for v in d["vias"]:
    out["vias"].append({"at": rd(v["at"]), "net": v["net"], "drill": v["drill"], "w": v["w"],
                        "layers": [LMAP.get(l, l) for l in v["layers"]]})
for t in d["tracks"]:
    out["tracks"].append({"s": rd(t["s"]), "e": rd(t["e"]), "w": t["w"], "layer": LMAP.get(t["layer"], t["layer"]), "net": t["net"]})
for f in d["parts"]:
    out["parts"].append({"ref": f["ref"], "value": f["value"], "layer": LMAP.get(f["layer"], f["layer"]), "at": rd(f["at"]),
                         "pads": [{"n": p["n"], "at": rd(p["at"]), "net": p["net"], "size": p["size"], "rot": p["rot"],
                                   "layers": [LMAP.get(l, l) for l in p["layers"]]} for p in f["pads"]]})


def tp(polys):
    return [{"outline": [rd(q) for q in o["outline"]], "holes": [[rd(q) for q in h] for h in o["holes"]]} for o in polys]


for z in d["zones"]:
    if z["keepout"]:
        continue
    out["zones"].append({"net": z["net"], "layers": [LMAP.get(l, l) for l in z["layers"]], "outline": tp(z["outline"]),
                         "filled": {LMAP.get(k, k): tp(v) for k, v in z["filled"].items() if isinstance(v, list)}})
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"))
print("balls", len(out["balls"]), "vias", len(out["vias"]), "tracks", len(out["tracks"]), "parts", len(out["parts"]),
      "zones", len(out["zones"]), "layers", LMAP)
