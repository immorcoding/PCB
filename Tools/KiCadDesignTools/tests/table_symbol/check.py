"""Regression benchmark of schematic.table_symbol (multi-unit symbols from a pin table), Sheet.table_part (a multi-unit
part placed from a ball -> net table) and schematic.check's ball -> net table (issue 136).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.tests.table_symbol.check [--keep]

Fixture bga16_3units/: a 4 x 4 ball BGA of 0.8 mm pitch (bench.pretty, saved by KiCad 10.0.8), its pin table pins.csv
(16 balls: signals 8 in unit S, power 4 in unit P, ground 4 in unit G; the rows of S and P interleaved), its ball -> net
table nets.csv (B3 and B4 empty) and one page sch/main.py: sh.table_part("BGA16", "U1", "nets.csv", 10, 12,
per_page=2) and the flags of +3V3, +1V8, GND. Each case is a copy in out/bench_table_symbol/<case> of the repository
(git-ignored; a board folder is imported as a package), built by schematic.build and checked by schematic.check as the
driver's sch step runs them.

Expected (by hand):
  symbol    3 units in the order the table first names them: 1 signals, 2 power, 3 ground; unit 1 left A1 A2 A3 A4 (the
            first half in table order), right B1 B2 B3 B4; unit 2 top C1 C2 C3 C4 (table order: C1 C2 come before B1),
            nothing else; unit 3 bottom D1 D2 D3 D4; types from data/pin_types.toml: A1 (I/O) and A2 (IO) bidirectional,
            A3 output, A4 input, B4 (NC) no_connect, C3 (API) power_in, D3 (AG) power_in; every pin end on the 2.54 grid
  pages     main holds units 1 and 2, main_2 unit 3 (A3 paper both); every `at` / `xy` of both page files on the
            1.27 mm grid; no raw newline in a text
  build     exit 0, ERC 0 messages
  netlist   the 14 balls with a net on it (A3 and A4 on UART_LOOP, B1 and B2 on CLK_LOOP, C1 C2 +3V3, C3 C4 +1V8,
            D1 .. D4 GND, A1 GPIO0, A2 GPIO1), B3 and B4 unconnected
  check     exit 0; check 2 says 16 balls, 14 with a net, 2 empty, 0 wrong
  must fail D4 left out of pins.csv: build exit 2 naming the pad D4; A3's type empty: build exit 2 naming ball A3; the
            page's table with the nets of A1 and A2 swapped (nets_swapped.csv): build exit 0, check exit 1 naming A1 and
            A2 in check 2 and nothing in check 1 (the drawing is what the page asked for)
  problems  (pure Python) a ball twice, an unknown type, a ball the footprint lacks, a unit with two names: one line each

Prints one line, `OK ...` or `FAIL ...`; exit code 0 = pass. --keep leaves out/bench_table_symbol/.
"""
import csv, os, re, shutil, sys

from Tools.KiCadDesignTools.core import config, heavy, paths
from Tools.KiCadDesignTools.schematic import check as sch_check, kisch, pad_to_die, table_symbol

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "bga16_3units")
SCRATCH = "out/bench_table_symbol"
NETS = {"A1": "GPIO0", "A2": "GPIO1", "A3": "UART_LOOP", "A4": "UART_LOOP", "B1": "CLK_LOOP", "B2": "CLK_LOOP",
        "C1": "+3V3", "C2": "+3V3", "C3": "+1V8", "C4": "+1V8", "D1": "GND", "D2": "GND", "D3": "GND", "D4": "GND"}
OPEN = ("B3", "B4")
SIDES = {1: {"l": ["A1", "A2", "A3", "A4"], "r": ["B1", "B2", "B3", "B4"], "t": [], "b": []},
         2: {"l": [], "r": [], "t": ["C1", "C2", "C3", "C4"], "b": []},
         3: {"l": [], "r": [], "t": [], "b": ["D1", "D2", "D3", "D4"]}}
TYPES = {"A1": "bidirectional", "A2": "bidirectional", "A3": "output", "A4": "input", "B4": "no_connect",
         "C3": "power_in", "D3": "power_in"}


def copy(case, edit=None):
    """The fixture copied to out/bench_table_symbol/<case> with a project file; edit(folder) changes the copy."""
    d = os.path.join(paths.REPO, *SCRATCH.split("/"), case)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(FIXTURE, d, ignore=shutil.ignore_patterns("__pycache__"))
    open(os.path.join(d, "bench.kicad_pro"), "w").write("{}")
    with open(os.path.join(d, "fp-lib-table"), "w", encoding="utf-8") as f:      # as make_project writes it
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "bench") (type "KiCad") (uri "${KIPRJMOD}/bench.pretty") '
                '(options "") (descr "Project footprints"))\n)\n')
    if edit:
        edit(d)
    return d


def run(module, *args):
    r = heavy.kicad_py("Tools.KiCadDesignTools.schematic." + module, *args, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def rewrite(path, fn):
    rows = list(csv.reader(open(path, encoding="utf-8")))
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(fn(rows))


def sides(sym, unit):
    """{"l", "r", "t", "b": [ball]} of a unit from its pin ends (left / right top-down, top / bottom left-right)."""
    x0, y0, x1, y1 = kisch.unit_extent(sym, unit)
    out = {"l": [], "r": [], "t": [], "b": []}
    for num, _n, x, y, _t in sorted(kisch.symbol_pins(sym, unit), key=lambda p: (-p[3], p[2])):
        out["l" if x <= x0 + 1e-6 else "r" if x >= x1 - 1e-6 else "t" if y >= y1 - 1e-6 else "b"].append(num)
    for k in ("t", "b"):
        out[k] = [n for n, *_ in sorted(((p[0], p[2]) for p in kisch.symbol_pins(sym, unit) if p[0] in out[k]), key=lambda q: q[1])]
    return out


def on_grid(v, g):
    return abs(v / g - round(v / g)) < 1e-6


def check_symbol(fails):
    cfg = config.load(FIXTURE)
    _lib, sym, us = table_symbol.make(cfg, cfg.get("schematic.table_symbols")[0])
    names = [u[0] for u in us]
    if names != ["signals", "power", "ground"] or kisch.unit_count(sym) != 3:
        fails.append("units %s, expected signals, power, ground" % names)
    for k, want in SIDES.items():
        got = sides(sym, k)
        if got != want:
            fails.append("unit %d sides %s, expected %s" % (k, got, want))
    types = {p[0]: p[4] for k in (1, 2, 3) for p in kisch.symbol_pins(sym, k)}
    for b, t in TYPES.items():
        if types.get(b) != t:
            fails.append("ball %s: type %s, expected %s" % (b, types.get(b), t))
    off = [p for k in (1, 2, 3) for p in kisch.symbol_pins(sym, k) if not (on_grid(p[2], 2.54) and on_grid(p[3], 2.54))]
    if off:
        fails.append("pin ends off the 2.54 grid: %s" % off)
    # problems(): one line per case
    rows = table_symbol.read_table(os.path.join(FIXTURE, "pins.csv"))
    pads = table_symbol.footprint_pads(table_symbol.footprint_file(cfg, cfg.get("schematic.table_symbols")[0]["footprint"]))
    types = table_symbol.load_types()
    bad = [dict(r) for r in rows] + [dict(rows[0])]                       # A1 twice
    bad[1]["type"] = "X"                                                  # A2 unknown
    bad[2]["ball"] = "E9"                                                 # a ball without a pad; A3's pad then not in the table
    bad[4]["unit_name"] = "supply"                                        # C1: unit P named twice
    got = table_symbol.problems(bad, pads, types)
    want = ["ball A1 is in the table 2 times", "ball A2 (GPIO1): type 'X' is not in the type table",
            "unit P has the unit names 'power', 'supply'", "balls the footprint has no pad for (1): E9",
            "pads of the footprint not in the table (1): A3"]
    if len(got) != len(want) or any(not g.startswith(w) for g, w in zip(got, want)):
        fails.append("problems(): %s, expected lines starting %s" % (got, want))


def build(d):
    code, out = run("build", d, os.path.join(d, "out"))
    erc = re.search(r"ERC messages: (\d+)", open(os.path.join(d, "out", "erc.rpt"), encoding="utf-8", errors="replace").read()) \
        if os.path.isfile(os.path.join(d, "out", "erc.rpt")) else None
    return code, out, int(erc.group(1)) if erc else None


def main(keep=False):
    fails = []
    check_symbol(fails)

    # the fixture as it is
    d = copy("ok")
    code, out, erc = build(d)
    if code != 0 or erc != 0:
        fails.append("build: exit %s, ERC %s messages (expected 0, 0)\n%s" % (code, erc, out[-1500:]))
    pages = {}
    for p in ("main", "main_2"):
        f = os.path.join(d, "bench_%s.kicad_sch" % p)
        if not os.path.isfile(f):
            fails.append("no page file %s" % os.path.basename(f))
            continue
        text = open(f, encoding="utf-8").read()
        a = text.index("(lib_symbols")
        text = text[:a] + text[pad_to_die.span(text, a):]                     # the placed items only
        pages[p] = sorted({int(u) for u in re.findall(r'\(lib_id "bench:BGA16"\)\s*\(at [^)]*\)\s*\(unit (\d+)\)', text)})
        # symbols, wire ends, global labels, no-connect marks (property texts may sit off the grid)
        spots = re.findall(r'\(lib_id "[^"]*"\)\s*\(at (-?[\d.]+) (-?[\d.]+)', text)
        spots += re.findall(r"\(xy (-?[\d.]+) (-?[\d.]+)\)", text)
        spots += re.findall(r'\(global_label "[^"]*"\s*\(shape \w+\)\s*\(at (-?[\d.]+) (-?[\d.]+)', text)
        spots += re.findall(r"\(no_connect\s*\(at (-?[\d.]+) (-?[\d.]+)", text)
        off = [m for m in spots if not (on_grid(float(m[0]), 1.27) and on_grid(float(m[1]), 1.27))]
        if len(spots) < 10:
            fails.append("%s: only %d positions found to check the grid on" % (p, len(spots)))
        if off:
            fails.append("%s: %d positions off the 1.27 grid, e.g. %s" % (p, len(off), off[:3]))
        if re.search(r'\(text "[^"]*\n', text):
            fails.append("%s: a text with a raw newline" % p)
        paper = re.search(r'\(paper "([^"]+)"\)', text).group(1)
        if paper != "A3":
            fails.append("%s: paper %s, expected A3" % (p, paper))
    if pages != {"main": [1, 2], "main_2": [3]}:
        fails.append("units by page %s, expected main [1, 2], main_2 [3]" % pages)
    net = os.path.join(d, "out", "bench.net")
    if os.path.isfile(net):
        got = {pin: n for n, pins in sch_check.read_netlist(net).items() for pin in pins}
        wrong = ["%s on %s" % (b, got.get(("U1", b))) for b, n in NETS.items() if got.get(("U1", b)) != n]
        wrong += ["%s on %s (expected unconnected)" % (b, got.get(("U1", b))) for b in OPEN
                  if not (got.get(("U1", b)) or "").startswith("unconnected-")]
        if wrong:
            fails.append("netlist: " + "; ".join(wrong))
        code, out = run("check", d, net)
        if code != 0 or "16 个球，14 个有网络、2 个空，0 处不符" not in out:
            fails.append("check: exit %s (expected 0)\n%s" % (code, out[-1500:]))
    else:
        fails.append("no netlist")

    # must fail: a pad the table lacks, an empty type
    d = copy("no_d4", lambda d: rewrite(os.path.join(d, "pins.csv"), lambda rows: [r for r in rows if r[0] != "D4"]))
    code, out, _ = build(d)
    if code != 2 or "pads of the footprint not in the table (1): D4" not in out:
        fails.append("D4 missing from the table: exit %s (expected 2 naming D4)\n%s" % (code, out[-800:]))
    d = copy("empty_type", lambda d: rewrite(os.path.join(d, "pins.csv"),
                                              lambda rows: [r[:4] + [""] + r[5:] if r[0] == "A3" else r for r in rows]))
    code, out, _ = build(d)
    if code != 2 or "ball A3 (TXD): type is empty" not in out:
        fails.append("A3's type empty: exit %s (expected 2 naming A3)\n%s" % (code, out[-800:]))

    # must fail: the page's table with A1 and A2 swapped
    def swap(d):
        rows =list(csv.reader(open(os.path.join(d, "nets.csv"), encoding="utf-8")))
        sw = {"GPIO0": "GPIO1", "GPIO1": "GPIO0"}
        with open(os.path.join(d, "nets_swapped.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([[r[0], sw.get(r[1], r[1])] for r in rows])
        p = os.path.join(d, "sch", "main.py")
        text = open(p, encoding="utf-8").read()
        open(p, "w", encoding="utf-8").write(text.replace('NETS = "nets.csv"', 'NETS = "nets_swapped.csv"'))
    d = copy("swapped", swap)
    code, out, _ = build(d)
    if code != 0:
        fails.append("swapped: build exit %s (expected 0)\n%s" % (code, out[-800:]))
    else:
        code, out = run("check", d, os.path.join(d, "out", "bench.net"))
        named = sorted(set(re.findall(r"球 ([A-D]\d) 应是", out)))
        if code != 1 or named != ["A1", "A2"] or "1. 网表对意图：" not in out or not re.search(r"1\. 网表对意图：.*，0 处不符", out):
            fails.append("swapped: check exit %s naming %s (expected 1 naming A1, A2; check 1 clean)\n%s" % (code, named, out[-1500:]))

    if not keep and not fails:                 # kept after a FAIL, as tests/kisch does
        shutil.rmtree(os.path.join(paths.REPO, *SCRATCH.split("/")), ignore_errors=True)
    if fails:
        print("FAIL table_symbol: %d problems" % len(fails))
        for f in fails:
            print("  " + f)
        return 1
    print("OK table_symbol: 3 units (8 / 4 / 4 pins) on main and main_2, ERC 0, 14 balls on their nets and 2 open, "
          "check 2 clean; must fail: D4 missing, A3's type empty, A1 / A2 swapped")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    heavy.low_priority()
    sys.exit(main("--keep" in sys.argv))
