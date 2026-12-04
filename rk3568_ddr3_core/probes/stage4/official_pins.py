"""Stage 4 (issue 99, OPEN.md #42): the official supply / ground via positions as pins of the SoC fan-out.

    python rk3568_ddr3_core/probes/stage4/official_pins.py [--mode all|supply|none] [--out FILE]

Reads lib/soc_decap_official.csv (the 57 under-package capacitors at their LP4X positions, with the official vias
their pads cover or touch) and lib/soc_vias_official.csv (every official supply / ground via inside the SoC body),
nets_u1.csv (ball -> net) and core/fan.toml (the power channels). Each official via the 57 capacitors need is put
on the fan-out's via-site lattice (the cell centres between four balls, multiples of 0.65 mm in the SoC-centre
frame); the ball it serves is the same-net ball at one of the site's four corners, chosen by a maximum matching of
all official LP4X plane vias on sites to their neighbouring balls of the same net (one via per ball, as on the
official board), so that two vias never pin one ball. Prints the [[pin]] tables for fan.toml (between markers) and
a report: vias off the lattice, on a closed power-channel site (#52 contradicts the official position), with no
same-net neighbour, and the pins (mode all: supply and ground; supply: supply only; none: nothing).
Pure Python, no KiCad.
"""
import csv, os, sys, tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.normpath(os.path.join(HERE, "..", ".."))
P = 0.65
ROWS = "A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH".split()
CORNER = {(0, 0): "NW", (1, 0): "NE", (0, 1): "SW", (1, 1): "SE"}


def ball_rc(name):
    i = 0
    while not name[i].isdigit():
        i += 1
    return ROWS.index(name[:i]), int(name[i:]) - 1           # row index (y), column index (x)


def site_of(x, y):
    """(i, j) of the via site at (x, y) (site_xy(i, j) = ((i - 14) * 0.65, (j - 14) * 0.65)), or None off the lattice."""
    i, j = x / P + 14, y / P + 14
    if abs(i - round(i)) > 0.01 or abs(j - round(j)) > 0.01:
        return None
    i, j = int(round(i)), int(round(j))
    return (i, j) if 0 <= i <= 28 and 0 <= j <= 28 else None


def channel_sites(fan):
    """The closed sites of fan.toml's [[bga.U1.channel]] (the four corners of every position from .. to)."""
    closed = set()
    for ch in fan.get("bga", {}).get("U1", {}).get("channel", []):
        (r0, c0), (r1, c1) = ball_rc(ch["from"]), ball_rc(ch["to"])
        for r in range(min(r0, r1), max(r0, r1) + 1):
            for c in range(min(c0, c1), max(c0, c1) + 1):
                for di in (0, 1):
                    for dj in (0, 1):
                        closed.add((c + di, r + dj))
    return closed


def parse_vias(cell):
    out = []
    for t in (cell or "").split():
        x, y, net = t.split(":")
        out.append((float(x), float(y), net))
    return out


def match(edges):
    """Maximum bipartite matching {via: ball} (augmenting paths); edges {via: [balls]} in a fixed order."""
    owner = {}

    def aug(v, seen):
        for b in edges[v]:
            if b in seen:
                continue
            seen.add(b)
            if b not in owner or aug(owner[b], seen):
                owner[b] = v
                return True
        return False
    for v in sorted(edges):
        aug(v, set())
    return {v: b for b, v in owner.items()}


def main(argv):
    mode = "all"
    out = None
    if "--mode" in argv:
        mode = argv[argv.index("--mode") + 1]
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    net = {r["ball"]: r["net"] for r in csv.DictReader(open(os.path.join(BOARD, "nets_u1.csv")))}
    at = {}
    for b in net:
        r, c = ball_rc(b)
        at[(c, r)] = b
    with open(os.path.join(BOARD, "core", "fan.toml"), "rb") as f:
        fan = tomllib.load(f)
    closed = channel_sites(fan)
    ground = "GND"
    if "--no-channels" in argv:
        closed = set()
    # all official LP4X plane vias on the lattice -> candidate balls (same net, one of the four balls round the site)
    allv = {}
    for r in csv.DictReader(open(os.path.join(BOARD, "lib", "soc_vias_official.csv"))):
        if r["board"] != "LP4X":
            continue
        s = site_of(float(r["x"]), float(r["y"]))
        if s is None:
            continue
        allv[(s, r["net"])] = [at[(s[0] - di, s[1] - dj)] for di, dj in ((1, 1), (0, 1), (1, 0), (0, 0))
                               if (s[0] - di, s[1] - dj) in at and net[at[(s[0] - di, s[1] - dj)]] == r["net"]]
    # the vias the 57 capacitors need
    need = {}
    caps = list(csv.DictReader(open(os.path.join(BOARD, "lib", "soc_decap_official.csv"))))
    for c in caps:
        for col in ("rail_pad_vias", "gnd_pad_vias", "touching_vias"):
            for x, y, n in parse_vias(c[col]):
                need.setdefault((round(x, 3), round(y, 3), n), []).append(c["ref"])
    # one ball per needed via (the official board has more vias than balls for some nets): a maximum matching of the
    # needed vias on open sites to their same-net neighbour balls
    nsite = {}
    for (x, y, n) in need:
        s = site_of(x, y)
        if s is not None and s not in closed and allv.get((s, n)):
            nsite[(s, n)] = allv[(s, n)]
    owner = match(nsite)
    pins, off, chan, lone = [], [], [], []
    for (x, y, n), refs in sorted(need.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        s = site_of(x, y)
        if s is None:
            off.append((x, y, n, refs))
            continue
        if s in closed:
            chan.append((x, y, n, refs, s))
            continue
        b = owner.get((s, n))
        if b is None:
            lone.append((x, y, n, refs, s, allv.get((s, n))))
            continue
        r, c = ball_rc(b)
        pins.append({"ball": b, "net": n, "site": CORNER[(s[0] - c, s[1] - r)], "xy": (x, y), "refs": sorted(set(refs)),
                     "ground": n == ground})
    if mode == "supply":
        use = [p for p in pins if not p["ground"]]
    elif mode == "none":
        use = []
    else:
        use = pins
    lines = ["# >>> official via pins (probes/stage4/official_pins.py --mode %s): %d of the %d vias the 57 capacitors need"
             % (mode, len(use), len(need))]
    for p in sorted(use, key=lambda p: (ball_rc(p["ball"]))):
        lines.append('[[pin]]\nbga = "U1"\nballs = ["%s"]\nsite = "%s"            # %s via (%.3f, %.3f) of %s'
                     % (p["ball"], p["site"], p["net"], p["xy"][0], p["xy"][1], " ".join(p["refs"])))
    lines.append("# <<< official via pins")
    text = "\n".join(lines) + "\n"
    if out:
        open(out, "w", encoding="utf-8", newline="\n").write(text)
    else:
        print(text)
    rep = sys.stderr
    print("vias the 57 capacitors need: %d (supply %d, ground %d)" % (
        len(need), sum(1 for k in need if k[2] != ground), sum(1 for k in need if k[2] == ground)), file=rep)
    print("  pinnable: %d (supply %d, ground %d)" % (len(pins), sum(1 for p in pins if not p["ground"]),
                                                   sum(1 for p in pins if p["ground"])), file=rep)
    print("  off the site lattice: %d %s" % (len(off), ["%s (%.3f, %.3f) %s" % (n, x, y, "/".join(r)) for x, y, n, r in off]), file=rep)
    print("  on a closed power-channel site (#52 rule vs the official position): %d" % len(chan), file=rep)
    for x, y, n, r, s in chan:
        print("    %s via (%.3f, %.3f) site %s, needed by %s" % (n, x, y, s, " ".join(sorted(set(r)))), file=rep)
    print("  no same-net ball left at the site: %d %s" % (len(lone), ["%s (%.3f, %.3f) %s cand %s" % (n, x, y, "/".join(r), cand)
                                                                    for x, y, n, r, s, cand in lone]), file=rep)


if __name__ == "__main__":
    main(sys.argv[1:])
