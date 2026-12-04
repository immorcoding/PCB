import json, math, sys
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
d = json.load(open(sys.argv[1], encoding="utf-8"))
soc = [p for p in d["packages"] if p["ref"] == "U1000"][0]
pads = {p["n"]: p["at"] for p in soc["pads"] if p["n"]}
a1, a28, ah1 = pads["A1"], pads["A28"], pads["AH1"]
c = [sum(pads[k][i] for k in ("A1", "A28", "AH1", "AH28")) / 4 for i in (0, 1)]
ex = [(a28[i] - a1[i]) / (27 * 0.65) for i in (0, 1)]
ey = [(ah1[i] - a1[i]) / (27 * 0.65) for i in (0, 1)]
for p in d["packages"]:
    q = [p["at"][0] - c[0], p["at"][1] - c[1]]
    print(p["ref"], p["npads"], p["layer"], "frame (%.2f, %.2f)" % (q[0] * ex[0] + q[1] * ex[1], q[0] * ey[0] + q[1] * ey[1]))
