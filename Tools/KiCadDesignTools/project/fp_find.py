"""Find a footprint with a given land pattern in KiCad's stock libraries and the board's own (issue 143), before making
one ([[footprints.made]], project.footprint).

    python -m Tools.KiCadDesignTools.project.fp_find --pads N --size A [B] --pitch P [Q] [--tol T] [--board DIR] [--lib L ...] [--top K]
    python -m Tools.KiCadDesignTools.project.fp_find <board dir> <name> [--tol T] [--lib L ...] [--top K]

Any Python >= 3.11 (text only, no KiCad run). The pattern: N pads of one size, A x B (two pads: along the part, across;
more: x, y; B left out: A, a round or square pad), pitch P (two pads: centre to centre; more: P between columns, Q
between rows, Q left out: P). The second form takes it from the board's [[footprints.made]] table `name` (a grid's
span of ball centres is compared only in this form).

Searched: every library folder of KiCad's stock footprints (--lib: only these, by name, e.g. Capacitor_SMD), and with a
board the board's own library <[board] lib>.pretty (its made footprint of the same name left out: it is the one asked
about). A footprint is compared on its SMD copper pads with a number (paste windows and unnumbered pads left out):
the same count, all of one size, two pads side by side on an axis (either axis) or a grid (also read turned by 90
degrees). It matches when every difference (pad size both ways, pitch; a grid also the span of its pad centres both
ways, which tells a 9 x 16 layout from another of the same count) is within the tolerance (default 0.02 mm).

Prints the matches, or says that none matches and lists the nearest K (default 3) with every difference (found minus
asked, mm) and the largest. Exit 0: a match; 1: none; 2: bad arguments or data.
"""
import os, re, sys, time

from Tools.KiCadDesignTools.core import config, paths
from Tools.KiCadDesignTools.project import footprint

TOL = 0.02          # mm: the ticket's default tolerance (issue 143)
TOP = 3
_PAD = re.compile(rb'\(pad\s+"([^"]*)"\s+(\w+)\s+(\w+)(.*?)\(layers\s+([^)]*)\)', re.S)
_AT = re.compile(rb'\(at\s+([-\d.e]+)\s+([-\d.e]+)(?:\s+([-\d.e]+))?\)')
_SIZE = re.compile(rb'\(size\s+([-\d.e]+)\s+([-\d.e]+)\)')


def quick_pads(data):
    """The pads of a footprint file's bytes, read by pattern (fast enough for the 15 000 stock files): [footprint.Pad]."""
    out = []
    for m in _PAD.finditer(data):
        a, s = _AT.search(m.group(4)), _SIZE.search(m.group(4))
        if not a or not s:
            continue
        ang = float(a.group(3)) if a.group(3) else 0.0
        w, h = float(s.group(1)), float(s.group(2))
        if round(ang) % 180 == 90:
            w, h = h, w
        layers = tuple(x.strip(b'"').decode() for x in m.group(5).split())
        out.append(footprint.Pad(m.group(1).decode("utf-8", "replace"), m.group(2).decode(), m.group(3).decode(),
                                 float(a.group(1)), float(a.group(2)), w, h, ang, layers))
    return out


def pattern_of(pads):
    pads = [p for p in pads if p.name and p.copper and p.type == "smd"]
    return footprint.pattern(footprint.Footprint("", pads, []))


def search(want, folders, tol=TOL, top=TOP, leave_out=()):
    """(matches, nearest, files read): each a list of (largest |difference|, "<lib>:<name>", diffs) sorted by the
    largest difference; nearest holds the `top` closest that do not match. folders: [(library name, folder)]."""
    found, n = [], 0
    for lib, folder in folders:
        for name, path in footprint.lib_footprints(folder).items():
            if (lib, name) in leave_out:
                continue
            n += 1
            data = open(path, "rb").read()
            if data.count(b"(pad ") < want.n:
                continue
            got = pattern_of(quick_pads(data))
            if got.n != want.n or not got.uniform or len(got.pitch) != len(want.pitch):
                continue
            d = footprint.diffs(want, got)
            found.append((max(abs(x[3]) for x in d), "%s:%s" % (lib, name), d))
    found.sort(key=lambda f: (round(f[0], 9), f[1]))
    match = [f for f in found if f[0] <= tol + 1e-9]
    return match, [f for f in found if f[0] > tol + 1e-9][:top], n


def describe(want):
    if want.n == 2:
        return "2 pads %s x %s (along x across), pitch %s" % tuple(footprint.fmt(v) for v in (*want.size, want.pitch[0]))
    return "%d pads %s x %s, pitch %s x %s, centres spanning %s x %s" % (
        (want.n,) + tuple(footprint.fmt(v) for v in (*want.size, *want.pitch, *want.span)))


def signed(v):
    """A difference in mm with its sign, never -0.000."""
    return "%+.3f" % (round(v, 6) or 0.0)


def line(f, want):
    """One candidate: each difference (found, found - asked); two pads also the gap between them and their outer
    length (shown, not matched: they follow from the pad length and the pitch)."""
    worst, name, d = f
    text = "  ".join("%s %s (%s)" % (k, footprint.fmt(y), signed(dv)) for k, _, y, dv in d)
    if want.n == 2:
        (_, a0, a1, _), (_, _, _, _), (_, p0, p1, _) = d
        text += "  | gap %s (%s)  outer %s (%s)" % (footprint.fmt(p1 - a1), signed((p1 - a1) - (p0 - a0)),
                                                   footprint.fmt(p1 + a1), signed((p1 + a1) - (p0 + a0)))
    return "  %-44s %s   (largest %s)" % (name, text, footprint.fmt(worst))


def stock_folders(libs=None):
    have = sorted(f[:-len(".pretty")] for f in os.listdir(paths.KICAD_FP) if f.endswith(".pretty"))
    if libs:
        bad = [l for l in libs if l not in have]
        if bad:
            raise config.ConfigError("no stock library %s in %s" % (", ".join(bad), paths.KICAD_FP))
        have = [l for l in have if l in libs]
    return [(l, os.path.join(paths.KICAD_FP, l + ".pretty")) for l in have]


def run(argv):
    opts = {"--tol": TOL, "--top": TOP}
    libs, pos, nums = [], [], {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--tol", "--top", "--board"):
            opts[a] = argv[i + 1]
            i += 2
        elif a == "--lib":
            libs.append(argv[i + 1])
            i += 2
        elif a in ("--pads", "--size", "--pitch"):
            j = i + 1
            while j < len(argv) and not argv[j].startswith("--"):
                j += 1
            nums[a] = [float(x) for x in argv[i + 1:j]]
            i = j
        elif a.startswith("--"):
            raise config.ConfigError("unknown option %s" % a)
        else:
            pos.append(a)
            i += 1
    tol, top = float(opts["--tol"]), int(opts["--top"])
    cfg, leave = None, set()
    if pos:
        if len(pos) != 2 or nums:
            raise config.ConfigError("give <board dir> <name> or --pads / --size / --pitch, not both")
        cfg = config.load(pos[0])
        tables = [e for e in cfg.get("footprints.made", []) if isinstance(e, dict) and e.get("name") == pos[1]]
        if not tables:
            raise config.ConfigError("%s: no [[footprints.made]] table named %s" % (cfg.toml, pos[1]))
        want = footprint.made_pattern(footprint.Made(tables[0], "%s [[footprints.made]]" % cfg.toml))
        leave.add((cfg.need("board.lib"), pos[1]))
    else:
        if set(nums) != {"--pads", "--size", "--pitch"}:
            raise config.ConfigError("give --pads N --size A [B] --pitch P [Q] (or <board dir> <name>)")
        n, s, p = nums["--pads"], nums["--size"], nums["--pitch"]
        if len(n) != 1 or n[0] < 2 or n[0] != int(n[0]) or len(s) not in (1, 2) or len(p) not in (1, 2) or min(s + p) <= 0:
            raise config.ConfigError("--pads N (>= 2), --size A [B], --pitch P [Q]: numbers > 0")
        n = int(n[0])
        size = (s[0], s[-1])
        pitch = (p[0],) if n == 2 else (p[0], p[-1])
        want = footprint.Pattern(n, size, pitch)
        if "--board" in opts:
            cfg = config.load(opts["--board"])
    folders = stock_folders(libs)
    if cfg is not None:
        folders.append((cfg.need("board.lib"), os.path.join(cfg.dir, cfg.need("board.lib") + ".pretty")))
    t0 = time.time()
    match, near, count = search(want, folders, tol, top, leave)
    print("fp_find: %s; tolerance %s mm; %d footprints read in %d libraries (%s) in %.1f s" % (
        describe(want), footprint.fmt(tol), count, len(folders),
        "stock" + (" + the board's %s.pretty" % cfg.need("board.lib") if cfg is not None else ""), time.time() - t0))
    if match:
        print("%d match%s (found - asked, mm):" % (len(match), "" if len(match) == 1 else "es"))
        for f in match:
            print(line(f, want))
        return 0
    print("no footprint matches within %s mm. Nearest %d (found - asked, mm):" % (footprint.fmt(tol), len(near)))
    for f in near:
        print(line(f, want))
    return 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    try:
        return run(argv)
    except (config.ConfigError, ValueError, IndexError) as e:
        print("fp_find: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
