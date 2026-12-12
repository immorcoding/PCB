"""Shared helpers for the stage-4n comparison (A = stage4l board, C = stage4m board head, E = this run, EVB1, LP4X): load a normalised dump
(norm.py output; BGA-centre mm, x east, y south), classify nets. Coordinates stay BGA-centre (OFF = 0).
Adapted from cmp_run15/scripts/clib.py."""
import collections, json, math, os, tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "..")
FINAL = os.path.join(BASE, "..", "cmp_final", "data")
OFF = 0.0
P = 0.65
EDGE = 9.1
BIG = {"VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU", "VCC_DDR"}
PAIR_BALLS = {"CK": ("B4", "A4"), "DQS0": ("G1", "G2"), "DQS1": ("L2", "L1"), "DQS2": ("A11", "B11"), "DQS3": ("B15", "A15")}
COL = {"gnd": "#1e9e1e", "big": "#d62728", "small": "#1f5fd4", "sig": "#8a8a8a", "pair": "#d000d0", "none": "#c8c8c8"}
CLS_ZH = {"gnd": "地 GND", "big": "大电源（VDD_CPU/LOGIC/GPU/NPU、VCC_DDR）", "small": "小电源", "sig": "信号",
          "pair": "差分对", "none": "无网络 / 网络名丢失的铺铜"}
MUST = ["M20", "R20", "R21", "U20", "U21", "V17", "V18", "V19"]
V2 = os.path.join(BASE, "..", "cmp_v2")         # version A's dump and products (stage4l)
S4M = os.path.join(BASE, "..", "s4m")           # stage 4m: version C's dump and products
FILES = {"A": os.path.join(V2, "data", "verA_n.json"), "C": os.path.join(S4M, "data", "verC_n.json"),
         "E": os.path.join(BASE, "data", "verE_n.json"),
         "evb1": os.path.join(FINAL, "evb1_n.json"), "lp4x": os.path.join(FINAL, "lp4x_n.json")}
ASSIGN = {"A": os.path.join(V2, "verA", "fan_assign.json"), "C": os.path.join(S4M, "verC", "fan_assign.json"),
          "E": os.path.join(BASE, "verE", "fan_assign.json")}
# L3 / L6 blocks: A from its fan.toml [[bga.U1.block]]; C and E from the computed plan (fan_plan.toml, [solve] plan = "file")
TOML = {"A": os.path.join(V2, "verA", "fan.toml"), "C": os.path.join(S4M, "verC", "fan_plan.toml"),
        "E": os.path.join(BASE, "verE", "fan_plan.toml")}
GEOM = {"A": os.path.join(V2, "verA", "fan_geom.json"), "C": os.path.join(S4M, "verC", "fan_geom.json"),
        "E": os.path.join(BASE, "verE", "fan_geom.json")}


def load(b):
    d = json.load(open(FILES[b], encoding="utf-8"))
    th = math.radians(d.get("rotation_deg", 0.0))
    d["_c"], d["_s"] = math.cos(th), math.sin(th)
    d["cls"] = classifier(d, ASSIGN.get(b, ASSIGN["A"]))
    d["name"] = b
    return d


def blocks(b):
    if b not in TOML:
        return []
    return tomllib.load(open(TOML[b], "rb"))["bga"]["U1"].get("block", [])


def classifier(d, assign):
    A = json.load(open(assign, encoding="utf-8"))["bga"]["U1"]["balls"]
    K = {n: {"plane": "plane", "track": "small", "signal": "sig", "via": "sig", "placeholder": "sig"}.get(b["kind"], "sig")
         for n, b in A.items()}
    pair_balls = {x for v in PAIR_BALLS.values() for x in v}
    byn = collections.defaultdict(list)
    for n, bl in d["balls"].items():
        if bl["net"]:
            byn[bl["net"]].append(n)
    nets = {t["net"] for t in d["tracks"]} | set(byn)
    NK = {}
    for net, bs in byn.items():
        k = collections.Counter(K.get(x, "sig") for x in bs).most_common(1)[0][0]
        if k == "sig" and any(x in pair_balls for x in bs):
            k = "pair"
        NK[net] = k

    def cls(net):
        if not net:
            return "none"
        u = net.upper()
        if "GND" in u or "VSS" in u:
            return "gnd"
        if net in BIG:
            return "big"
        k = NK.get(net)
        if k == "plane":
            return "big"
        if k in ("small", "pair"):
            return k
        for a, b in (("_P", "_N"), ("_N", "_P"), ("P", "N"), ("N", "P"), ("DP", "DM"), ("DM", "DP")):
            if net.endswith(a) and net[: -len(a)] + b in nets:
                return "pair"
        if k == "sig":
            return "sig"
        if u.startswith(("VCC", "VDD", "AVDD", "DVDD", "VCCA", "VDDA")) or "_AVDD" in u or "_DVDD" in u:
            return "small"
        return "sig"
    return cls


def pad_rect(d, pad):
    a = math.radians(pad["rot"])
    dx, dy = math.cos(a), -math.sin(a)
    c, s = d["_c"], d["_s"]
    ux, uy = c * dx - s * dy, s * dx + c * dy
    vx, vy = -uy, ux
    sx, sy = (pad["size"] or [0.3, 0.3])
    hx, hy = sx / 2, sy / 2
    cx, cy = pad["at"]
    return [(cx + ux * hx * i + vx * hy * j, cy + uy * hx * i + vy * hy * j) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))]


def part_outline(d, f, m=0.05):
    pts = [q for p in f["pads"] for q in pad_rect(d, p)]
    if len(f["pads"]) >= 2:
        a, b = f["pads"][0]["at"], f["pads"][1]["at"]
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
    else:
        ang = 0.0
    ux, uy = math.cos(ang), math.sin(ang)
    vx, vy = -uy, ux
    cx, cy = f["at"]
    us = [(q[0] - cx) * ux + (q[1] - cy) * uy for q in pts]
    vs = [(q[0] - cx) * vx + (q[1] - cy) * vy for q in pts]
    u0, u1, v0, v1 = min(us) - m, max(us) + m, min(vs) - m, max(vs) + m
    return [(cx + ux * u + vx * v, cy + uy * u + vy * v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


def inf(p, m=0.0):
    return abs(p[0]) <= EDGE + m and abs(p[1]) <= EDGE + m


def clip_len(a, b, E=EDGE):
    """length of segment a-b inside the square |x|,|y| <= E (Liang-Barsky)"""
    x0, y0 = a
    dx, dy = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 + E), (dx, E - x0), (-dy, y0 + E), (dy, E - y0)):
        if p == 0:
            if q < 0:
                return 0.0
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
    return max(0.0, t1 - t0) * math.hypot(dx, dy)


def side(p):
    x, y = p
    if abs(x) >= abs(y):
        return "E" if x > 0 else "W"
    return "S" if y > 0 else "N"
