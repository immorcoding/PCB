"""A board's configuration: <board dir>/board.toml, read with tomllib and checked.

    from Tools.KiCadDesignTools.core import config
    cfg = config.load("stm32h743_sdram")        # a folder (relative to the repository or absolute) or a board.toml
    cfg.name, cfg.dir, cfg.pcb, cfg.pro, cfg.dru  # stem and the three KiCad files
    cfg.layers                                    # [Layer(L="L1", kicad="F.Cu", id=0, role="signal", user=None), ...]
    cfg.kicad("L5") -> "In4.Cu";  cfg.L("In4.Cu") -> "L5";  cfg.signal_layers() -> ["L1", "L3", "L4", "L6"]
    cfg.groups                                    # [[route.group]] in build order (dicts)
    cfg.get("layout.edges", {})                   # any value by dotted path
    cfg.rules()                                   # the rule values of the board's .kicad_pro / .kicad_dru (busroute Profile;
                                                  # .area(name), .area_at(x, y): each rule area's own, issue 130)
    cfg.rule_areas()                              # the rule areas' names (place.toml [rule_areas] areas)
    cfg.copper_sketch(), cfg.copper_plane()       # the copper sketch; its plane clearance and minimum width (mm)
    config.find("stm32h743_sdram/out/route/x.kicad_pcb")   # the board folder holding a board file (or None)
    python -m Tools.KiCadDesignTools.core.config <board dir>       # print the checked configuration

The core block (decision #60, issue 71): a board folder may hold a folder `core/` with the data of a block that moves
from board to board unchanged, written in the block's own coordinates (the SoC centre at (0, 0), x east, y south):
`place.toml` (the block's parts, back-side capacitors too, its bodies and rule areas), `fan.toml` with the fan-out's
products, `tee.toml`, routes files, `length_groups.json`. board.toml places it:

    [core]
    origin = [27.0, 27.0]            # local mm (the board's [board] origin frame) of the block's (0, 0)

Translation only: a rotation or a mirror (keys rotation, mirror ..., or a third number in origin) is refused. The
tools read the block through these, and a board without core/ reads exactly what it read before:
    cfg.core                                      # Block (.dir, .origin, .holds(path), .datafile(name)) or None
    cfg.data_path("fan.toml")                     # a data file of the board folder or of core/ (one place, not both)
    cfg.frame(path)                               # (dx, dy) local mm of the frame a data file is written in
    cfg.placement()                               # place.toml with core/place.toml added (parts moved by the origin)
    cfg.rule_area_decls()                         # the rule areas of both, the block's first
    cfg.length_groups()                           # length_groups.json of both, merged

Layer roles: signal, ground, power, mixed (a ground or power layer is a plane layer: busroute refuses tracks on it,
docs/tools.md). L1 is F.Cu and Ln is B.Cu; the inner layers are In1.Cu .. In(n-2).Cu top to bottom; KiCad's layer
ids are 0 for F.Cu, 2 for B.Cu and 2 + 2k for Ink.Cu. Every board.toml key is described in Tools/KiCadDesignTools/README.md.
"""
import json, os, sys, tomllib
from dataclasses import dataclass

from Tools.KiCadDesignTools.core import paths

ROLES = {"signal", "ground", "power", "mixed"}
KICAD_TYPE = {"signal": "signal", "ground": "power", "power": "power", "mixed": "mixed"}
CORE = "core"                         # the core block's folder in a board folder (decision #60)
CORE_KEYS = {"origin"}                # board.toml [core]
TURNS = ("rotation", "rotate", "rot", "angle", "orientation", "mirror", "mirrored", "flip", "flipped", "side", "bottom")
CORE_PLACE = {"bodies", "rule_areas", "parts", "pads"}   # the sections core/place.toml may hold (the rest is the board's)


class ConfigError(ValueError):
    pass


class Block:
    """The core block of a board folder: its folder and where its (0, 0) stands in the board's local frame."""

    def __init__(self, folder, origin):
        self.dir, self.origin = folder, (float(origin[0]), float(origin[1]))
        self._data = {}

    def holds(self, path):
        """Whether `path` is a file of the block's folder (or below it)."""
        p, d = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(self.dir))
        return p.startswith(d + os.sep)

    def path(self, name):
        return os.path.join(self.dir, name)

    def datafile(self, name):
        """A TOML data file of the block's folder, read once; {} when it does not exist."""
        if name not in self._data:
            self._data[name] = _toml(self.path(name))
        return self._data[name]

    def move(self, x, y):
        """A block point in the board's local frame (mm, on the nanometre)."""
        return round(x + self.origin[0], 6), round(y + self.origin[1], 6)


def _toml(p):
    if not os.path.isfile(p):
        return {}
    with open(p, "rb") as f:
        try:
            return tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError("%s: %s" % (p, e))


@dataclass
class Layer:
    L: str
    kicad: str
    id: int
    role: str
    user: str | None

    @property
    def plane(self):
        return self.role in ("ground", "power")

    @property
    def kicad_type(self):
        return KICAD_TYPE[self.role]


class Board:
    def __init__(self, path):
        if os.path.isdir(path):
            path = os.path.join(path, "board.toml")
        if not os.path.isabs(path) and not os.path.exists(path):
            path = os.path.join(paths.REPO, path)
        self.toml = os.path.abspath(path)
        self.dir = os.path.dirname(self.toml)
        try:
            with open(self.toml, "rb") as f:
                self.data = tomllib.load(f)
        except FileNotFoundError:
            raise ConfigError("no board.toml in %s" % self.dir)
        except tomllib.TOMLDecodeError as e:
            raise ConfigError("%s: %s" % (self.toml, e))
        self._check()

    # ------------------------------------------------------------------ access
    def get(self, dotted, default=None):
        d = self.data
        for k in dotted.split("."):
            if not isinstance(d, dict) or k not in d:
                return default
            d = d[k]
        return d

    def need(self, dotted):
        v = self.get(dotted)
        if v is None:
            raise ConfigError("%s: %s is missing" % (self.toml, dotted))
        return v

    @property
    def name(self):
        return self.data["board"]["name"]

    def file(self, ext):
        return os.path.join(self.dir, self.name + ext)

    @property
    def pcb(self):
        return self.file(".kicad_pcb")

    @property
    def pro(self):
        return self.file(".kicad_pro")

    @property
    def dru(self):
        return self.file(".kicad_dru")

    @property
    def origin(self):
        return tuple(self.data["board"].get("origin", (0.0, 0.0)))

    def path(self, rel):
        """A path written in board.toml, relative to the board folder."""
        return rel if os.path.isabs(rel) else os.path.join(self.dir, rel)

    def kicad(self, L):
        return self._byL[L].kicad

    def L(self, kicad):
        return self._byK[kicad].L

    def signal_layers(self):
        return [l.L for l in self.layers if l.role in ("signal", "mixed")]

    def plane_layers(self):
        return [l.L for l in self.layers if l.plane]

    @property
    def groups(self):
        return list(self.get("route.group", []))

    def datafile(self, name):
        """Another TOML data file of the board folder (place.toml, silk.toml, bga_block.toml), read once; {} when the
        file does not exist."""
        cache = self.__dict__.setdefault("_data", {})
        if name not in cache:
            cache[name] = _toml(os.path.join(self.dir, name))
        return cache[name]

    # ------------------------------------------------------------------ the core block (issue 71)
    @property
    def core(self):
        """The core block (Block) when board.toml has [core], else None. [core] without the folder core/, or core/
        without [core] origin, is an error (said when a tool asks for the block)."""
        c = self.data.get("core")
        folder = os.path.join(self.dir, CORE)
        if c is None:
            if os.path.isdir(folder):
                raise ConfigError("%s: the folder %s/ holds a core block, but board.toml has no [core] origin (where "
                                  "the block's (0, 0) stands on this board)" % (self.toml, CORE))
            return None
        if not os.path.isdir(folder):
            raise ConfigError("%s: [core] origin is given but there is no folder %s/ (the core block's data)" % (self.toml, CORE))
        if "_core" not in self.__dict__:
            self._core = Block(folder, c["origin"])
        return self._core

    def data_path(self, name):
        """The path of the data file `name` (fan.toml, fan_geom.json, tee.toml ...): in the board folder or in its core
        block's folder, never both (one place per value: ConfigError); None when neither has it."""
        own = os.path.join(self.dir, name)
        blk = self.core
        there = [p for p in [own] + ([blk.path(name)] if blk else []) if os.path.isfile(p)]
        if len(there) > 1:
            raise ConfigError("%s: %s is both in the board folder and in its core block %s/: one of them" % (self.dir, name, CORE))
        return there[0] if there else None

    def frame(self, path):
        """(dx, dy): where the (0, 0) of the coordinates written in the data file `path` stands in the board's local
        frame: the block origin for a file of the core block, (0, 0) for any other."""
        blk = self.core
        return blk.origin if blk and blk.holds(path) else (0.0, 0.0)

    def part_frame(self, ref, path=None):
        """(dx, dy): where the (0, 0) of the coordinates recorded for part `ref` stands in the board's local frame:
        the block origin for a part of the core block (core/place.toml [parts]) wherever the data file lies, so that
        a trial data file outside core/ records what core/ would (issue 156), and for any part of a file of the block
        (`path`, as `frame`); (0, 0) otherwise."""
        blk = self.core
        if blk and (ref in (blk.datafile("place.toml").get("parts") or {}) or (path and blk.holds(path))):
            return blk.origin
        return (0.0, 0.0)

    def placement(self):
        """place.toml as the placement tools read it: with a core block, its core/place.toml added (issue 71): the
        block's parts first, their positions moved by the block origin (a part beside another keeps its declaration;
        a board part may stand beside a block part, not the other way round), its bodies, its rule areas first (each
        area with "margin", the [rule_areas] margin of the file that declares it), pads.mask_margin_zero of both. A
        ref, body or rule area in both files, or a section that is the board's own (outline, holes ...) in the block's
        file is an error. Without a core block: place.toml as it is."""
        d = self.datafile("place.toml")
        blk = self.core
        if blk is None:
            return d
        if "_placement" in self.__dict__:
            return self._placement
        c = blk.datafile("place.toml")
        where = os.path.join(CORE, "place.toml")
        bad = sorted(set(c) - CORE_PLACE)
        if bad:
            raise ConfigError("%s/%s: %s: the board's own, in the board's place.toml (the block holds %s)" % (
                self.dir, where, ", ".join("[%s]" % k for k in bad), ", ".join("[%s]" % k for k in sorted(CORE_PLACE))))
        out = {k: v for k, v in d.items()}
        parts = {}
        for ref, v in c.get("parts", {}).items():
            if isinstance(v, dict):
                parts[ref] = v
                continue
            if not (isinstance(v, list) and len(v) >= 3):
                raise ConfigError("%s/%s: [parts] %s = %r ([x, y, rot] or [x, y, rot, \"B\"])" % (self.dir, where, ref, v))
            parts[ref] = [*blk.move(v[0], v[1]), *v[2:]]
        both = sorted(set(parts) & set(d.get("parts", {})))
        if both:
            raise ConfigError("%s: %s in both place.toml and %s [parts]: one of them" % (self.dir, " ".join(both), where))
        out["parts"] = dict(parts, **d.get("parts", {}))
        bodies = c.get("bodies", {})
        both = sorted(set(bodies) & set(d.get("bodies", {})))
        if both:
            raise ConfigError("%s: the bodies of %s in both place.toml and %s: one of them" % (self.dir, " ".join(both), where))
        out["bodies"] = dict(bodies, **d.get("bodies", {}))
        ra, rb = c.get("rule_areas", {}), d.get("rule_areas", {})
        areas = [dict(a, margin=ra.get("margin", 0.0)) for a in ra.get("areas", [])]
        areas += [dict(a, margin=rb.get("margin", 0.0)) for a in rb.get("areas", [])]
        out["rule_areas"] = dict(rb, areas=areas)
        mz = list(c.get("pads", {}).get("mask_margin_zero", [])) + list(d.get("pads", {}).get("mask_margin_zero", []))
        if mz:
            out["pads"] = dict(d.get("pads", {}), mask_margin_zero=mz)
        self._placement = out
        return out

    def min_seg_k(self):
        """Issue 266: place.toml [rule_areas] min_seg_k (the board's place.toml or, for a core block's areas, its
        core/place.toml; both and different is an error): inside the rule areas a track's shortest segment is this x
        its width. None when neither gives it (the profile's default, routing.busroute.profile.Profile.min_seg_k)."""
        vals = []
        for where, d in (("place.toml", self.datafile("place.toml")),) + (((os.path.join(CORE, "place.toml"), self.core.datafile("place.toml")),) if self.core is not None else ()):
            k = (d.get("rule_areas") or {}).get("min_seg_k")
            if k is None:
                continue
            if isinstance(k, bool) or not isinstance(k, (int, float)) or not k > 0:
                raise ConfigError("%s: %s [rule_areas] min_seg_k = %r: a number above 0 (the shortest segment inside the rule "
                                  "areas, k x the track's width; issue 266)" % (self.dir, where, k))
            vals.append((where, float(k)))
        if len({v for _, v in vals}) > 1:
            raise ConfigError("%s: [rule_areas] min_seg_k given twice and different (%s): one of them" % (
                self.dir, ", ".join("%s %g" % kv for kv in vals)))
        return vals[0][1] if vals else None

    def rule_area_decls(self):
        """The rule areas' declarations ([rule_areas] areas of cfg.placement(): name, ref, label, no_pour, the in-area
        values), the core block's first."""
        return list(self.placement().get("rule_areas", {}).get("areas", []))

    def length_groups(self):
        """length_groups.json of the board folder ({} without one) with the core block's added: its groups, sums and
        fixed rules first. A group or fixed rule (`rule`) or a sum (`name`) in both is an error."""
        def read(p):
            if not os.path.isfile(p):
                return {}
            try:
                return json.load(open(p, encoding="utf-8"))
            except ValueError as e:
                raise ConfigError("%s: %s" % (p, e))
        own = read(os.path.join(self.dir, "length_groups.json"))
        blk = self.core
        c = read(blk.path("length_groups.json")) if blk else {}
        if not c:
            return own
        out = dict(own)
        for k, key in (("groups", "rule"), ("fixed", "rule"), ("sums", "name")):
            names = [g.get(key) for g in c.get(k, [])]
            both = sorted(set(names) & {g.get(key) for g in own.get(k, [])})
            if both:
                raise ConfigError("%s: length_groups.json %s %s in both the board's and %s/length_groups.json" % (
                    self.dir, k, " ".join(map(str, both)), CORE))
            if c.get(k) or own.get(k) is not None:
                out[k] = list(c.get(k, [])) + list(own.get(k, []))
        return out

    def rule_areas(self):
        """The names of the board's rule areas, place.toml [rule_areas] areas in order (the core block's first) (the
        one place they are named: placement.place draws them, project.make_project writes the profile's area rules for
        them, rules.fixture places them on the fixture board); [] when there are none yet."""
        areas = self.rule_area_decls()
        names = [a.get("name") for a in areas]
        if not all(isinstance(n, str) and n for n in names):
            raise ConfigError("%s: every area of place.toml [rule_areas] areas needs a name" % self.dir)
        dup = sorted({n for n in names if names.count(n) > 1})
        if dup:
            raise ConfigError("%s: rule areas named twice in place.toml [rule_areas]: %s" % (self.dir, dup))
        bad = [n for n in names if "'" in n or '"' in n]
        if bad:
            raise ConfigError("%s: a rule area name cannot hold a quote (the rule file quotes it): %s" % (self.dir, bad))
        return names

    @property
    def package(self):
        """The board folder as a Python package name, relative to the repository root ("stm32h743_sdram",
        "templates.demo_board"): routes files, rules_cases.py and schematic pages are imported as its modules."""
        rel = os.path.relpath(self.dir, paths.REPO)
        if rel.startswith(".."):
            raise ConfigError("%s is not inside the repository %s" % (self.dir, paths.REPO))
        return rel.replace(os.sep, ".").replace("/", ".")

    def module(self, name):
        """Import a Python data module of the board folder (e.g. "rules_cases", "routes_sdram", "sch.mcu")."""
        import importlib
        return importlib.import_module(self.package + "." + name)

    def rules(self):
        """The rule values of the board's .kicad_pro (floors, net classes) and .kicad_dru (rule-area widths,
        clearances and vias, plated holes, limits) as a routing.busroute.profile.Profile, read once: the one source
        of the rule profile's numbers for a tool (RUL-1; make_project writes them from templates/<[board] template>)."""
        if "_rules" not in self.__dict__:
            from Tools.KiCadDesignTools.routing.busroute.profile import Profile
            pr = Profile.from_project(self.pcb)
            pr.origin = self.origin                     # area_at(x, y) in the board's local mm
            self._check_area_values(pr)
            self._rules = pr
        return self._rules

    def _check_area_values(self, pr):
        """The rule file's in-area values of each rule area against place.toml [rule_areas] (issue 130: an area's own
        width / via / clearance, the template's where it gives none, project.make_project.area_values): a value the
        rule file says otherwise, or an area with values of its own that no rule names, means the rule file was not
        written again since place.toml changed (ConfigError). Boards without a template block: nothing to compare."""
        if not self.get("board.template") or not os.path.isfile(self.dru):
            return
        from Tools.KiCadDesignTools.project import make_project
        want = make_project.area_values(self)
        own = {a["name"] for a in self.rule_area_decls() if any(k in a for k in make_project.AREA_KEYS)}
        bad = []
        for name, v in want.items():
            got = pr.area_values.get(name)
            if got is None:
                if name in own:
                    bad.append("%s: no in-area rule of the rule file names it" % name)
                continue
            seg = pr.area_seg.get(name) or {}              # issue 266: bga_min_segment = min_seg_k x the widths
            for k_, x_ in (("seg", pr.min_seg_k * v.w), ("seg_wide", pr.min_seg_k * v.w_max)):
                if k_ in seg and abs(seg[k_] - round(x_, 6)) > 1e-6:
                    bad.append("%s: shortest segment %s (%s) in the rule file, %g x %g = %s from min_seg_k" % (
                        name, seg[k_], k_, pr.min_seg_k, v.w if k_ == "seg" else v.w_max, round(x_, 6)))
            for k, x in (("w", v.w), ("w_max", v.w_max), ("clr", v.clr), ("via", v.via)):
                have, need = (tuple(got[k]), tuple(x)) if k == "via" else ((got[k],), (x,)) if k in got else ((), ())
                if any(abs(p - q) > 1e-6 for p, q in zip(have, need)):
                    bad.append("%s: %s %s in the rule file, %s from place.toml" % (name, k, got[k], x))
        if bad:
            raise ConfigError("%s: the rule file's in-area values are not place.toml [rule_areas]'s (%s): the rule file "
                              "was not written again; run make_project (the project step)" % (self.dru, "; ".join(bad)))

    def copper_sketch(self):
        """The board's copper sketch ([copper] sketch) parsed by copper.cu_sketch, read once (its parameters in nm:
        .p["gap"], ["clearance"], ["plane_clearance"], ["minwidth"]; its regions)."""
        if "_sketch" not in self.__dict__:
            from Tools.KiCadDesignTools.copper import cu_sketch
            self._sketch = cu_sketch.load_sketch(self.path(self.need("copper.sketch")), len(self.layers))
        return self._sketch

    def copper_plane(self):
        """(plane clearance, minimum width) in mm of the board's copper sketch: the zone clearance its plane layers
        are written with (a foreign via's antipad) and the narrowest copper a zone keeps."""
        p = self.copper_sketch().p
        return p["plane_clearance"] / 1e6, p["minwidth"] / 1e6

    # ------------------------------------------------------------------ checks
    def _check(self):
        d = self.data
        for k in ("board", "layers"):
            if k not in d:
                raise ConfigError("%s: section [%s] is missing" % (self.toml, k))
        b = d["board"]
        for k in ("name",):
            if k not in b:
                raise ConfigError("%s: board.%s is missing" % (self.toml, k))
        roles = d["layers"].get("roles")
        if not roles or not isinstance(roles, list):
            raise ConfigError("%s: layers.roles must list one role per copper layer, top to bottom" % self.toml)
        n = len(roles)
        if n < 2 or n % 2:
            raise ConfigError("%s: %d copper layers (an even number >= 2 expected)" % (self.toml, n))
        bad = [r for r in roles if r not in ROLES]
        if bad:
            raise ConfigError("%s: unknown layer role(s) %s (one of %s)" % (self.toml, bad, sorted(ROLES)))
        users = d["layers"].get("names", [None] * n)
        if len(users) != n:
            raise ConfigError("%s: layers.names has %d entries for %d layers" % (self.toml, len(users), n))
        self.layers = []
        for i, role in enumerate(roles):
            if i == 0:
                kname, lid = "F.Cu", 0
            elif i == n - 1:
                kname, lid = "B.Cu", 2
            else:
                kname, lid = "In%d.Cu" % i, 2 + 2 * i
            self.layers.append(Layer("L%d" % (i + 1), kname, lid, role, users[i] or None))
        self._byL = {l.L: l for l in self.layers}
        self._byK = {l.kicad: l for l in self.layers}
        for g in d.get("route", {}).get("group", []):
            for k in ("name", "file"):
                if k not in g:
                    raise ConfigError("%s: a [[route.group]] without %s: %r" % (self.toml, k, g))
            if not os.path.isfile(self.path(g["file"])):
                raise ConfigError("%s: route group %s: %s does not exist" % (self.toml, g["name"], g["file"]))
        names = [g["name"] for g in d.get("route", {}).get("group", [])]
        dup = sorted({x for x in names if names.count(x) > 1})
        if dup:
            raise ConfigError("%s: route groups named twice: %s" % (self.toml, dup))
        c = d.get("core")
        if c is not None:                  # the block origin: translation only (decision #60, 6)
            if not isinstance(c, dict):
                raise ConfigError("%s: core must be a table [core] with origin = [x, y]" % self.toml)
            turn = sorted(k for k in c if k.lower() in TURNS)
            o = c.get("origin")
            if turn or (isinstance(o, list) and len(o) > 2):
                raise ConfigError("%s: [core] %s: the core block is placed by translation only (decision #60): no rotation, "
                                  "no mirror; origin = [x, y]" % (self.toml, ", ".join(turn) or "origin = %r" % (o,)))
            bad = sorted(set(c) - CORE_KEYS)
            if bad:
                raise ConfigError("%s: [core] unknown key(s) %s (only origin = [x, y])" % (self.toml, bad))
            if not (isinstance(o, list) and len(o) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in o)):
                raise ConfigError("%s: [core] origin = %r: two numbers [x, y], local mm of the block's (0, 0)" % (self.toml, o))


def load(path):
    return Board(path)


def find(path):
    """The board folder a board file belongs to: the nearest folder at or above the file's folder that holds a
    board.toml (a board folder, or its out/<step>/ copies), loaded; None when there is none. The tools that take
    only a board file read their board values (origin, ground net ...) through it."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isfile(os.path.join(d, "board.toml")):
            return Board(d)
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        cfg = load(argv[0])
    except ConfigError as e:
        print("board.toml: %s" % e)
        return 1
    print("board %s in %s" % (cfg.name, cfg.dir))
    print("layers: " + ", ".join("%s=%s %s%s" % (l.L, l.kicad, l.role, " (%s)" % l.user if l.user else "") for l in cfg.layers))
    print("signal layers: %s; plane layers: %s" % (" ".join(cfg.signal_layers()), " ".join(cfg.plane_layers())))
    print("route groups in build order: %s" % ", ".join("%s (%s)" % (g["name"], g["file"]) for g in cfg.groups))
    print("sections: %s" % ", ".join(sorted(cfg.data)))
    try:
        blk = cfg.core
    except ConfigError as e:
        print("core block: %s" % e)
        return 1
    if blk:
        print("core block %s/ at (%g, %g) local mm: %s" % (CORE, blk.origin[0], blk.origin[1],
                                                        ", ".join(sorted(os.listdir(blk.dir))) or "empty"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
