"""Multi-unit symbols generated from a pin table (a large BGA drawn in parts, RUL-6): board.toml [[schematic.table_symbols]].

    python -m Tools.KiCadDesignTools.schematic.table_symbol <board dir> [--out DIR]     (any Python >= 3.11)

    [[schematic.table_symbols]]
    name = "RK3568"                       # the symbol's name in the board's library (<[board] lib>:RK3568)
    table = "lib/rk3568_pins.csv"         # columns ball, name, unit, unit_name, type (further columns are not read)
    footprint = "<lib>:<footprint>"       # the footprint whose pads are the balls
    ref = "U"                             # the reference prefix

schematic.generate calls register(cfg) before it draws the pages: every table symbol goes into the board's own symbol
library (<lib>.kicad_sym, with the page helpers' symbols), and a page places it with Sheet.table_part
(schematic.sheet). The command checks every table and prints the units (pins per side, box size); --out DIR also writes
the symbols alone as DIR/<lib>.kicad_sym; nothing is written into the board folder.

The symbol: one unit per value of `unit`, in the order of first appearance, named by its `unit_name`. In a unit the
pins go by the side their `type` gives (Tools/KiCadDesignTools/data/pin_types.toml, which also gives KiCad's electrical
type): supply on top, ground at the bottom, the rest left and right in table order (the first half left); pins 2.54 mm
long on the 2.54 mm grid, the box as large as the pin count and the longest names need (kisch.multi_box_symbol).

Stops (exit 2 from the command; ConfigError from register), listing every case, nothing guessed:
  - a `type` that the type table does not have, or an empty one (each ball with its name and the value)
  - a ball twice in the table; a ball the footprint has no pad for; a pad of the footprint the table does not have
  - a unit whose rows give two unit names; a table without one of the five columns; a footprint not found
The footprint file is found as KiCad finds it: the library `<lib>` of the board folder's fp-lib-table (make_project
writes it: ${KIPRJMOD}/<[board] lib>.pretty), else the board's <lib>.pretty, else KiCad's stock library <lib>.pretty.
"""
import collections, csv, os, re, sys, time, tomllib

from Tools.KiCadDesignTools.core import config, paths
from Tools.KiCadDesignTools.schematic import kisch

COLUMNS = ("ball", "name", "unit", "unit_name", "type")
TYPES_FILE = os.path.join(paths.DATA, "pin_types.toml")
SIDES = ("supply", "ground", "signal")
KICAD_TYPES = {"input", "output", "bidirectional", "tri_state", "passive", "free", "unspecified", "power_in",
               "power_out", "open_collector", "open_emitter", "no_connect"}


class TableError(config.ConfigError):
    pass


def load_types(path=TYPES_FILE):
    """{table value: (KiCad electrical type, side)} from the tool's type table."""
    with open(path, "rb") as f:
        data = tomllib.load(f)["types"]
    out = {}
    for k, v in data.items():
        if v.get("kicad") not in KICAD_TYPES or v.get("side") not in SIDES:
            raise TableError("%s: %r: kicad must be one of KiCad's electrical types, side one of %s" % (path, k, SIDES))
        out[k] = (v["kicad"], v["side"])
    return out


def read_table(path):
    """The rows of a pin table (csv, UTF-8): [{column: value stripped}] with the five columns."""
    if not os.path.isfile(path):
        raise TableError("pin table %s: no such file" % path)
    with open(path, encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f)
        miss = [c for c in COLUMNS if c not in (r.fieldnames or [])]
        if miss:
            raise TableError("pin table %s: no column %s (columns: %s)" % (path, ", ".join(miss), ", ".join(COLUMNS)))
        return [{c: (row[c] or "").strip() for c in COLUMNS} for row in r]


def _lib_table(path, lib, base):
    """The folder of library `lib` in an fp-lib-table file, or None."""
    text = open(path, encoding="utf-8").read()
    for m in re.finditer(r'\(lib\s+\(name\s+"([^"]*)"\).*?\(uri\s+"([^"]*)"\)', text):
        if m.group(1) == lib:
            uri = m.group(2).replace("${KIPRJMOD}", base)
            return re.sub(r"\$\{KICAD\d*_FOOTPRINT_DIR\}", paths.KICAD_FP.replace("\\", "/"), uri)
    return None


def footprint_file(cfg, fpid):
    """The .kicad_mod of `<lib>:<name>` as KiCad finds it for this board (module docstring)."""
    if ":" not in fpid:
        raise TableError("footprint %r: write it as <library>:<footprint>" % fpid)
    lib, name = fpid.split(":", 1)
    table = os.path.join(cfg.dir, "fp-lib-table")
    folder = _lib_table(table, lib, cfg.dir) if os.path.isfile(table) else None
    where = "the board's fp-lib-table"
    if folder is None:
        local = os.path.join(cfg.dir, lib + ".pretty")
        folder, where = (local, "the board folder") if lib == cfg.get("board.lib") or os.path.isdir(local) else \
            (os.path.join(paths.KICAD_FP, lib + ".pretty"), "KiCad's stock libraries")
    path = os.path.normpath(os.path.join(folder, name + ".kicad_mod"))
    if not os.path.isfile(path):
        raise TableError("footprint %s: no file %s (library %s from %s)" % (fpid, path, lib, where))
    return path


def footprint_pads(path):
    """The pad numbers of a .kicad_mod (pads without a number, such as paste windows, left out), in file order."""
    text = open(path, encoding="utf-8").read()
    return [n for n in re.findall(r'\(pad\s+"([^"]*)"', text) if n]


def problems(rows, pads, types):
    """Everything wrong with a pin table against its footprint and the type table -> [text], one line per case."""
    out = []
    count = collections.Counter(r["ball"] for r in rows)
    for b in sorted(b for b, n in count.items() if n > 1):
        out.append("ball %s is in the table %d times" % (b, count[b]))
    for r in rows:
        if not r["ball"]:
            out.append("a row without a ball (name %r)" % r["name"])
        elif not r["type"]:
            out.append("ball %s (%s): type is empty" % (r["ball"], r["name"]))
        elif r["type"] not in types:
            out.append("ball %s (%s): type %r is not in the type table %s" % (r["ball"], r["name"], r["type"],
                                                                         os.path.relpath(TYPES_FILE, paths.REPO)))
        if r["ball"] and not r["unit"]:
            out.append("ball %s (%s): unit is empty" % (r["ball"], r["name"]))
    names = collections.defaultdict(set)
    for r in rows:
        names[r["unit"]].add(r["unit_name"])
    for u, n in names.items():
        if u and len(n) > 1:
            out.append("unit %s has the unit names %s" % (u, ", ".join(repr(x) for x in sorted(n))))
    have = set(pads)
    extra = sorted({r["ball"] for r in rows if r["ball"]} - have)
    if extra:
        out.append("balls the footprint has no pad for (%d): %s" % (len(extra), " ".join(extra)))
    miss = [p for p in dict.fromkeys(pads) if p not in count]
    if miss:
        out.append("pads of the footprint not in the table (%d): %s" % (len(miss), " ".join(miss)))
    return out


def units(rows, types):
    """[(unit name, left, right, top, bottom)] in the order units first appear; each side [(ball, name, KiCad type)]."""
    order = list(dict.fromkeys(r["unit"] for r in rows))
    out = []
    for u in order:
        mine = [r for r in rows if r["unit"] == u]
        side = {s: [(r["ball"], r["name"], types[r["type"]][0]) for r in mine if types[r["type"]][1] == s] for s in SIDES}
        sig = side["signal"]
        half = (len(sig) + 1) // 2
        out.append((mine[0]["unit_name"] or u, sig[:half], sig[half:], side["supply"], side["ground"]))
    return out


def make(cfg, spec, types=None):
    """(lib id, symbol s-expression, units) of one [[schematic.table_symbols]] entry; TableError listing every problem."""
    types = types or load_types()
    for k in ("name", "table", "footprint", "ref"):
        if not spec.get(k):
            raise TableError("%s: [[schematic.table_symbols]] %s is missing" % (cfg.toml, k))
    rows = read_table(cfg.path(spec["table"]))
    fp = footprint_file(cfg, spec["footprint"])
    bad = problems(rows, footprint_pads(fp), types)
    if bad:
        raise TableError("symbol %s from %s (footprint %s): %d problems\n  %s" % (
            spec["name"], spec["table"], spec["footprint"], len(bad), "\n  ".join(bad)))
    us = units(rows, types)
    sym = kisch.multi_box_symbol(spec["name"], us, ref=spec["ref"], footprint=spec["footprint"],
                                 description=spec.get("description", ""), datasheet=spec.get("datasheet", ""))
    return "%s:%s" % (cfg.need("board.lib"), spec["name"]), sym, us


def register(cfg):
    """Every [[schematic.table_symbols]] into the page helpers' project symbols (schematic.sheet.SYMBOLS), so that the
    board's library holds it and a page can place it (Sheet.table_part). -> [lib id]. Every problem of every table
    is listed before it stops (TableError)."""
    from Tools.KiCadDesignTools.schematic import sheet
    specs = cfg.get("schematic.table_symbols", [])
    types = load_types() if specs else None
    made, errors = [], []
    for spec in specs:
        try:
            lib_id, sym, _ = make(cfg, spec, types)
        except TableError as e:
            errors.append(str(e))
            continue
        sheet.SYMBOLS[lib_id] = sym
        kisch.register_symbol(lib_id, sym)
        made.append(lib_id)
    if errors:
        raise TableError("\n".join(errors))
    return made


def describe(name, us, sym):
    """Text lines: the units with their pins per side and box size."""
    lines = ["%s: %d units, %d pins" % (name, len(us), sum(len(s) for u in us for s in u[1:]))]
    for k, u in enumerate(us, 1):
        x0, y0, x1, y1 = kisch.unit_extent(sym, k)
        lines.append("  %2d %-40s %3d pins: left %d, right %d, top %d, bottom %d; %.2f x %.2f mm with the pins" % (
            k, u[0][:40], sum(len(s) for s in u[1:]), len(u[1]), len(u[2]), len(u[3]), len(u[4]), x1 - x0, y1 - y0))
    return lines


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    try:
        cfg = config.load(argv[0])
        specs = cfg.get("schematic.table_symbols", [])
        if not specs:
            print("%s: no [[schematic.table_symbols]]" % cfg.toml)
            return 2
        types, syms, errors = load_types(), [], []
        for spec in specs:
            t = time.time()
            try:
                lib_id, sym, us = make(cfg, spec, types)
            except TableError as e:
                errors.append(str(e))
                continue
            syms.append(sym)
            print("\n".join(describe(lib_id, us, sym)))
            print("  (%.2f s)" % (time.time() - t))
    except config.ConfigError as e:
        print("table_symbol: %s" % e)
        return 2
    if errors:
        print("\n".join(errors))
        return 2
    if out:
        os.makedirs(out, exist_ok=True)
        kisch.write_library(os.path.join(out, cfg.need("board.lib") + ".kicad_sym"), syms)
        print("wrote %s" % os.path.join(out, cfg.need("board.lib") + ".kicad_sym"))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
