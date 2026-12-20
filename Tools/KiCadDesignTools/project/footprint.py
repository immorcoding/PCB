"""Footprints made from data (board.toml [[footprints.made]], issue 143), and a reader of .kicad_mod files.

    from Tools.KiCadDesignTools.project import footprint
    fp = footprint.Made(entry)                 # one [[footprints.made]] table, checked (FootprintError lists every fault)
    text, notes = footprint.make(entry, min_clearance=0.09)    # the .kicad_mod text; notes: hints that do not stop
    footprint.read(path) / footprint.parse(text)                # a footprint file -> Footprint (pads, outlines, texts)
    footprint.pattern(fp)                                       # pad count, pad size, pitch (fp_find, fp_view)

Two kinds only (KINDS); any other is refused with the list. Every number of a part comes from its table; the module
holds only the drawing conventions of KiCad's stock footprints (line widths, text sizes, the Fab chamfer, the A1
mark, the shortest silk line), named below, the same for every part.

    [[footprints.made]]
    name = "C_0603_RK"
    kind = "chip2"                 # a two-terminal chip part
    pad = [0.80, 0.90]             # pad: along the part, across (mm)
    pitch = 1.40                   # centre to centre of the two pads
    body = [1.6, 0.8]              # the body (Fab)
    courtyard = 0.15               # courtyard beyond the box around pads and body, each side; or (issue 285) a table
                                   #   { from = "body", margin = 0.15 }: beyond the body alone (pads may reach out
                                   #   of it); from = "pads_body" is the number form written out; any other refused
    mask_margin = 0.0             # optional: each pad's own solder-mask margin (left out: the board setting)
    paste = true                   # optional (default true): the pads on the paste layer
    silk = "sides"                 # optional, chip2 only: "none" (default) or "sides": two lines along the body's
    silk_clearance = 0.2           #   long edges between the pads, ending silk_clearance from the pads (needed with
                                   #   "sides"; KiCad's stock chips use 0.2)
    model = "${KICAD10_3DMODEL_DIR}/..."   # optional: 3D model
    source = "..."                 # required: where the numbers come from (written into the footprint's descr)

    [[footprints.made]]
    name = "BGA-96_8x14_P0.8"
    kind = "grid"                  # a ball / land grid
    pad = 0.38                     # round pad diameter
    pitch = [0.8, 0.8]             # between columns, between rows
    rows = "ABCDEFGHJKLMNPRT"      # row names in order (a string: one letter a row; a list for names such as "AA")
    cols = 9                       # columns 1 .. cols
    skip = { cols = [4, 5, 6] }    # empty columns / rows (names) / single balls (balls = ["A1", ...])
    body = [8.0, 14.0]
    courtyard = 0.5
    source = "..."

What is written (KiCad 10's footprint file format, as its stock chip and BGA footprints are written): the pads on
F.Cu, F.Mask and F.Paste (without paste when paste = false; chip2: rounded rectangles with KiCad's ratio 0.25, pads
"1" at -x and "2" at +x; grid: circles marked as BGA pads, named <row><col>, row A at the top, column 1 on the left,
in row order), the body on F.Fab with its pin-1 / A1 corner chamfered, the courtyard (a rectangle on F.CrtYd: the
margin around the box of pads and body, or with from = "body" around the body alone), the
reference on F.SilkS above the courtyard and the value on F.Fab below it (TEXT_OFFSET beyond the courtyard), ${REFERENCE} on F.Fab in the middle, the
3D model, and on F.SilkS (never a silk outline): grid: the A1 mark alone (a filled triangle outside that corner);
chip2: nothing (silk = "none"), or with silk = "sides" the two lines KiCad's stock chips have (at y = -+(body / 2 +
0.11), the lines' centre outside the Fab line; each end where the line's edge is silk_clearance from the rounded pad:
silk_sides; this rule gives the stock C_0603_1608Metric's lines at 0.2 and C_0402_1005Metric's at 0.1 exactly),
left out with a note when a line would be shorter than SILK_MIN. The origin is the geometric centre (of the pads for chip2, of the full grid for grid). No uuid and no time stamp: the
same data give the same bytes. The file's generator is GENERATOR: a file in the board's library with another
generator was not written by this module (drawn by hand, or edited and saved in KiCad) and is never overwritten.

Checks (FootprintError, every fault of a table named): unknown kind (the supported ones listed), unknown or missing
keys, `source` missing or empty, silk = "sides" without silk_clearance, a courtyard table with an unknown or missing
key or an unknown `from` (COURTYARD_FROM), numbers that are not positive, row names twice, a skipped row / column / ball the
grid does not have, two pads overlapping, two pads closer than the board's minimum clearance (`min_clearance`, from
the board's .kicad_pro). A note, not an error: a body that does not reach every pad (chip2: shorter than the gap
between the pads; grid: smaller than the span of the ball centres).
"""
import math, os, re
from dataclasses import dataclass, field

from Tools.KiCadDesignTools.core import config

KINDS = ("chip2", "grid")
GENERATOR = "KiCadDesignTools.project.footprint"
VERSION = "20260206"                  # the format version of KiCad 10.0.8's stock footprints
KEYS = {"chip2": {"name", "kind", "pad", "pitch", "body", "courtyard", "mask_margin", "paste", "model", "source", "silk",
                  "silk_clearance"},
        "grid": {"name", "kind", "pad", "pitch", "rows", "cols", "skip", "body", "courtyard", "mask_margin", "paste",
                 "model", "source"}}
REQUIRED = {"chip2": ("name", "kind", "pad", "pitch", "body", "courtyard", "source"),
            "grid": ("name", "kind", "pad", "pitch", "rows", "cols", "body", "courtyard", "source")}
SKIP_KEYS = ("cols", "rows", "balls")
COURTYARD_FROM = ("pads_body", "body")       # issue 285: what the courtyard's margin is taken around

# drawing conventions of KiCad's stock footprints (kicad-footprint-generator, KLC F5), the same for every part
FAB_W, CRTYD_W, SILK_W = 0.1, 0.05, 0.12     # line widths
FAB_CHAMFER = (1.0, 0.25)                    # pin-1 chamfer of the Fab body: min(1 mm, 25 % of the shorter side)
TEXT = (1.0, 0.15)                           # reference and value: size, stroke
TEXT_OFFSET = 0.7                            # reference / value centre beyond the courtyard (stock chips: 1.43 - 0.73)
FAB_TEXT = (1.0, 0.5, 0.15)                  # ${REFERENCE}: at most 1 mm, half the shorter body side; stroke 15 %
SILK_GAP = 0.2                               # grid A1 mark: its corner this far outside the box around pads and body
SILK_LEG = (0.5, 0.5)                        # A1 mark legs: at most 0.5 mm (stock BGAs), half the box's shorter side
SILK_OFFSET = FAB_W / 2 + SILK_W / 2         # chip2 silk = "sides": the lines' centre this far outside the Fab body
SILK_MIN = 0.2                               # chip2 sides: a line shorter than this is not drawn (the stock chips'
                                             # shortest, C_0402_1005Metric's, is 0.216)
SILK_KINDS = ("none", "sides")
RRATIO = 0.25                                # chip pads: KiCad's rounded-rectangle ratio


class FootprintError(config.ConfigError):
    pass


# ---------------------------------------------------------------------------------------------------- numbers
def fmt(v):
    """A number as KiCad writes it: on the nanometre, no trailing zeros, no -0."""
    r = round(float(v), 6)
    if r == 0:
        return "0"
    return ("%.6f" % r).rstrip("0").rstrip(".")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _q(s):
    return '"%s"' % str(s).replace("\\", "\\\\").replace('"', '\\"')


# ---------------------------------------------------------------------------------------------------- the data
@dataclass
class PadSpec:
    name: str
    x: float
    y: float
    i: int = 0          # grid: row index (0 = the first row), column (1 ..)
    c: int = 0


class Made:
    """One [[footprints.made]] table, checked: .name, .kind, .pads [PadSpec], .size (w, h of a pad), .body (w, h),
    .courtyard (x0, y0, x1, y1; from .courtyard_from "pads_body" or "body" and .courtyard_margin), .box (x0, y0,
    x1, y1 around pads and body), and the optional keys."""

    def __init__(self, entry, where="[[footprints.made]]"):
        if not isinstance(entry, dict):
            raise FootprintError("%s: a table expected, got %r" % (where, entry))
        self.entry = entry
        self.name = entry.get("name")
        self.where = "%s %s" % (where, self.name if self.name else "(no name)")
        errs = []
        kind = entry.get("kind")
        if kind not in KINDS:
            raise FootprintError("%s: kind = %r is not supported; supported kinds: %s (two-pad chips, ball / land "
                                 "grids; no dual-row, quad or through-hole kinds)" % (self.where, kind, ", ".join(KINDS)))
        self.kind = kind
        bad = sorted(set(entry) - KEYS[kind])
        if bad:
            errs.append("unknown key(s) %s (kind %s takes %s)" % (", ".join(bad), kind, ", ".join(sorted(KEYS[kind]))))
        miss = [k for k in REQUIRED[kind] if k not in entry]
        if miss:
            errs.append("missing %s" % ", ".join(miss))
        if "source" in entry and not (isinstance(entry["source"], str) and entry["source"].strip()):
            errs.append("source is empty: say where the numbers come from (a datasheet page, a measured board)")
        if not (isinstance(self.name, str) and self.name and re.fullmatch(r"[^\\/:*?\"<>|]+", self.name)):
            errs.append("name = %r: a file name without \\ / : * ? \" < > |" % (self.name,))
        if errs:
            raise FootprintError("%s: %s" % (self.where, "; ".join(errs)))
        self.mask_margin = entry.get("mask_margin")
        if self.mask_margin is not None and not _num(self.mask_margin):
            errs.append("mask_margin = %r: a number (mm)" % (self.mask_margin,))
        self.paste = entry.get("paste", True)
        if not isinstance(self.paste, bool):
            errs.append("paste = %r: true or false" % (self.paste,))
        self.silk = entry.get("silk", "none")
        self.silk_clearance = entry.get("silk_clearance")
        if kind == "chip2":
            if self.silk not in SILK_KINDS:
                errs.append("silk = %r: one of %s" % (self.silk, ", ".join(SILK_KINDS)))
            elif self.silk == "sides" and not (_num(self.silk_clearance) and self.silk_clearance >= 0):
                errs.append('silk = "sides" needs silk_clearance = <mm>, the silk lines\' clearance to the pads '
                            "(KiCad's stock chips: 0.2)")
            elif self.silk == "none" and self.silk_clearance is not None:
                errs.append('silk_clearance is given but silk is not "sides"')
        self.model = entry.get("model")
        if self.model is not None and not (isinstance(self.model, str) and self.model):
            errs.append("model = %r: a path" % (self.model,))
        self.source = entry["source"].strip()
        self.body = self._pair(entry["body"], "body", errs)
        self.courtyard_from, self.courtyard_margin = self._courtyard(entry["courtyard"], errs)
        if kind == "chip2":
            self.size = self._pair(entry["pad"], "pad", errs)
            p = entry["pitch"]
            if not (_num(p) and p > 0):
                errs.append("pitch = %r: a number > 0 (mm)" % (p,))
            if errs:
                raise FootprintError("%s: %s" % (self.where, "; ".join(errs)))
            self.pitch = (float(p),)
            self.pads = [PadSpec("1", -p / 2, 0.0), PadSpec("2", p / 2, 0.0)]
            self.rows = self.cols = None
        else:
            d = entry["pad"]
            if not (_num(d) and d > 0):
                errs.append("pad = %r: the round pad's diameter, a number > 0 (mm)" % (d,))
            pitch = self._pair(entry["pitch"], "pitch", errs)
            rows = entry["rows"]
            if isinstance(rows, str):
                rows = list(rows)
            if not (isinstance(rows, list) and rows and all(isinstance(r, str) and r for r in rows)):
                errs.append("rows = %r: a string (one letter a row) or a list of row names" % (entry["rows"],))
                rows = []
            twice = sorted({r for r in rows if rows.count(r) > 1})
            if twice:
                errs.append("rows: %s named twice" % ", ".join(twice))
            cols = entry["cols"]
            if not (isinstance(cols, int) and not isinstance(cols, bool) and cols >= 1):
                errs.append("cols = %r: the column count, an integer >= 1" % (cols,))
                cols = 0
            skip = entry.get("skip", {})
            gone = set()
            if not isinstance(skip, dict):
                errs.append("skip = %r: a table { cols = [...], rows = [...], balls = [...] }" % (skip,))
                skip = {}
            bad = sorted(set(skip) - set(SKIP_KEYS))
            if bad:
                errs.append("skip: unknown key(s) %s (%s)" % (", ".join(bad), ", ".join(SKIP_KEYS)))
            for c in skip.get("cols", []):
                if not (isinstance(c, int) and 1 <= c <= cols):
                    errs.append("skip cols: %r is not a column 1 .. %d" % (c, cols))
                gone |= {(r, c) for r in rows}
            for r in skip.get("rows", []):
                if r not in rows:
                    errs.append("skip rows: %r is not a row (%s)" % (r, " ".join(rows)))
                gone |= {(r, c) for c in range(1, cols + 1)}
            names = {r + str(c): (r, c) for r in rows for c in range(1, cols + 1)}
            for b in skip.get("balls", []):
                if b not in names:
                    errs.append("skip balls: %r is not a ball of the grid (rows %s, columns 1 .. %d)" % (b, " ".join(rows), cols))
                else:
                    gone.add(names[b])
            if errs:
                raise FootprintError("%s: %s" % (self.where, "; ".join(errs)))
            px, py = pitch
            self.size = (float(d), float(d))
            self.pitch = (px, py)
            self.rows, self.cols = rows, cols
            n = len(rows)
            self.pads = [PadSpec(r + str(c), round((c - (cols + 1) / 2) * px, 9), round((i - (n - 1) / 2) * py, 9), i, c)
                         for i, r in enumerate(rows) for c in range(1, cols + 1) if (r, c) not in gone]
            if not self.pads:
                raise FootprintError("%s: every ball is skipped" % self.where)
        w, h = self.size
        bw, bh = self.body
        xs = [p.x - w / 2 for p in self.pads] + [p.x + w / 2 for p in self.pads] + [-bw / 2, bw / 2]
        ys = [p.y - h / 2 for p in self.pads] + [p.y + h / 2 for p in self.pads] + [-bh / 2, bh / 2]
        self.box = (min(xs), min(ys), max(xs), max(ys))
        c = self.courtyard_margin
        x0, y0, x1, y1 = self.box if self.courtyard_from == "pads_body" else (-bw / 2, -bh / 2, bw / 2, bh / 2)
        self.courtyard = (x0 - c, y0 - c, x1 + c, y1 + c)

    def _courtyard(self, cy, errs):
        """Issue 285: (from, margin) of the key courtyard: a number (the margin around the box of pads and body) or a
        table { from = "body" | "pads_body", margin = <mm> }."""
        if _num(cy):
            if cy < 0:
                errs.append("courtyard = %r: a number >= 0 (mm each side)" % (cy,))
            return "pads_body", float(cy)
        if not isinstance(cy, dict):
            errs.append('courtyard = %r: a number >= 0 (mm beyond the box around pads and body, each side) or a table '
                        '{ from = "body", margin = <mm> } (%s)' % (cy, ", ".join(COURTYARD_FROM)))
            return "pads_body", 0.0
        bad = sorted(set(cy) - {"from", "margin"})
        if bad:
            errs.append("courtyard: unknown key(s) %s (from, margin)" % ", ".join(bad))
        miss = [k for k in ("from", "margin") if k not in cy]
        if miss:
            errs.append("courtyard: missing %s" % ", ".join(miss))
        frm, mg = cy.get("from", "pads_body"), cy.get("margin", 0.0)
        if "from" in cy and frm not in COURTYARD_FROM:
            errs.append("courtyard from = %r: one of %s (body: around the body alone; pads_body: around the box of "
                        "pads and body)" % (frm, ", ".join(COURTYARD_FROM)))
            frm = "pads_body"
        if "margin" in cy and not (_num(mg) and mg >= 0):
            errs.append("courtyard margin = %r: a number >= 0 (mm each side)" % (mg,))
            mg = 0.0
        return frm, float(mg)

    def _pair(self, v, key, errs):
        if not (isinstance(v, list) and len(v) == 2 and all(_num(x) and x > 0 for x in v)):
            errs.append("%s = %r: two numbers > 0 [x, y] (mm)" % (key, v))
            return (1.0, 1.0)
        return (float(v[0]), float(v[1]))

    # ------------------------------------------------------------------ checks against the board
    def problems(self, min_clearance=None):
        """[text] faults that stop: two pads overlapping, a gap below the board's minimum clearance."""
        w, h = self.size
        if self.kind == "chip2":
            gap = self.pitch[0] - w
            pair = ("1", "2")
        else:
            gap, pair = self._grid_gap()
            if pair is None:
                return []
        if gap < -1e-9:
            return ["pads %s and %s overlap (%s)" % (pair[0], pair[1], self._why(gap))]
        if gap <= 1e-9:
            return ["pads %s and %s touch (%s)" % (pair[0], pair[1], self._why(gap))]
        if min_clearance is not None and gap < min_clearance - 1e-9:
            return ["pads %s and %s are %s mm apart, below the board's minimum clearance %s mm (%s)"
                    % (pair[0], pair[1], fmt(gap), fmt(min_clearance), self._why(gap))]
        return []

    def _why(self, gap):
        if self.kind == "chip2":
            return "pitch %s, pad length %s: gap %s" % (fmt(self.pitch[0]), fmt(self.size[0]), fmt(gap))
        return "pitch %s x %s, pad %s: gap %s" % (fmt(self.pitch[0]), fmt(self.pitch[1]), fmt(self.size[0]), fmt(gap))

    def _grid_gap(self):
        """(smallest edge-to-edge gap between two round pads, their names) over the populated neighbours."""
        at = {(p.i, p.c): p.name for p in self.pads}
        d = self.size[0]
        px, py = self.pitch
        best, pair = None, None
        for p in self.pads:
            for di, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                q = at.get((p.i + di, p.c + dc))
                if q:
                    g = math.hypot(dc * px, di * py) - d
                    if best is None or g < best - 1e-12:
                        best, pair = g, (p.name, q)
        return best, pair

    def notes(self):
        """[text] hints that do not stop: a body that does not reach every pad."""
        bw, bh = self.body
        if self.kind == "chip2":
            inner = self.pitch[0] - self.size[0]
            if bw <= inner + 1e-9:
                return ["note: %s: body length %s does not reach the pads (gap between them %s): check body" % (
                    self.name, fmt(bw), fmt(inner))]
            return []
        xs, ys = [p.x for p in self.pads], [p.y for p in self.pads]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        if bw < sx - 1e-9 or bh < sy - 1e-9:
            return ["note: %s: body %s x %s is smaller than the span of the ball centres %s x %s: check body" % (
                self.name, fmt(bw), fmt(bh), fmt(sx), fmt(sy))]
        return []


# ---------------------------------------------------------------------------------------------------- the file
def _effects(size, stroke, ind):
    return ["%s(effects" % ind, "%s\t(font" % ind, "%s\t\t(size %s %s)" % (ind, fmt(size), fmt(size)),
            "%s\t\t(thickness %s)" % (ind, fmt(stroke)), "%s\t)" % ind, "%s)" % ind]


def _stroke(w, ind):
    return ["%s(stroke" % ind, "%s\t(width %s)" % (ind, fmt(w)), "%s\t(type solid)" % ind, "%s)" % ind]


def _poly(pts, width, fill, layer):
    out = ["\t(fp_poly", "\t\t(pts", "\t\t\t" + " ".join("(xy %s %s)" % (fmt(x), fmt(y)) for x, y in pts), "\t\t)"]
    out += _stroke(width, "\t\t") + ["\t\t(fill %s)" % ("yes" if fill else "no"), '\t\t(layer "%s")' % layer, "\t)"]
    return out


def fab_outline(m):
    """The Fab body with its pin-1 / A1 corner (top left, -x -y) chamfered: [(x, y)]."""
    bw, bh = m.body
    c = min(FAB_CHAMFER[0], FAB_CHAMFER[1] * min(bw, bh))
    x0, y0, x1, y1 = -bw / 2, -bh / 2, bw / 2, bh / 2
    return [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]


def silk_sides(m):
    """chip2 silk = "sides": (x, y): the two lines along the body's long edges run from -x to x at y = -+(body / 2 +
    SILK_OFFSET), as KiCad's stock chips draw them: each end silk_clearance + half the line width from the rounded
    pad (KiCad's ratio RRATIO). None when a line would be shorter than SILK_MIN. The distance from a point to a
    rounded rectangle is the distance to its inner rectangle (shrunk by the corner radius r) minus r."""
    a, b = m.size
    r = RRATIO * min(a, b)
    xi = m.pitch[0] / 2 - a / 2                        # the inner edge of pad 2 (pad 1's at -xi)
    ys = m.body[1] / 2 + SILK_OFFSET
    d = m.silk_clearance + SILK_W / 2
    dy = max(0.0, ys - (b / 2 - r))
    x = xi + r - math.sqrt((d + r) ** 2 - dy ** 2) if d + r > dy else m.body[0] / 2
    x = min(x, m.body[0] / 2)
    return (x, ys) if 2 * x >= SILK_MIN - 1e-9 else None


def silk_mark(m):
    """The pin-1 / A1 mark: a triangle pointing out of the top-left corner of the box around pads and body."""
    x0, y0, x1, y1 = m.box
    leg = min(SILK_LEG[0], SILK_LEG[1] * min(x1 - x0, y1 - y0))
    vx, vy = x0 - SILK_GAP, y0 - SILK_GAP
    return [(vx, vy), (vx - leg, vy), (vx, vy - leg)]


def make(entry, min_clearance=None, where="[[footprints.made]]"):
    """(the .kicad_mod text of a [[footprints.made]] table, [notes]). FootprintError on a fault (Made, problems)."""
    m = entry if isinstance(entry, Made) else Made(entry, where)
    errs = m.problems(min_clearance)
    if errs:
        raise FootprintError("%s: %s" % (m.where, "; ".join(errs)))
    cx0, cy0, cx1, cy1 = m.courtyard
    bw, bh = m.body
    descr = "%s; made from data by %s (%s)" % (m.source, GENERATOR, m.kind)
    L = ['(footprint %s' % _q(m.name), "\t(version %s)" % VERSION, "\t(generator %s)" % _q(GENERATOR), '\t(layer "F.Cu")',
         "\t(descr %s)" % _q(descr)]
    for key, val, y, layer in (("Reference", "REF**", cy0 - TEXT_OFFSET, "F.SilkS"), ("Value", m.name, cy1 + TEXT_OFFSET, "F.Fab")):
        L += ["\t(property %s %s" % (_q(key), _q(val)), "\t\t(at 0 %s 0)" % fmt(y), '\t\t(layer "%s")' % layer]
        L += _effects(TEXT[0], TEXT[1], "\t\t") + ["\t)"]
    L += ["\t(attr smd)", "\t(duplicate_pad_numbers_are_jumpers no)"]
    notes = []
    if m.kind == "grid":
        L += _poly(silk_mark(m), SILK_W, True, "F.SilkS")
    elif m.silk == "sides":
        s = silk_sides(m)
        if s is None:
            notes.append('note: %s: silk = "sides" left out: with silk_clearance %s the lines between the pads would be '
                         "shorter than %s mm" % (m.name, fmt(m.silk_clearance), fmt(SILK_MIN)))
        else:
            x, y = s
            for yy in (-y, y):
                L += ["\t(fp_line", "\t\t(start %s %s)" % (fmt(-x), fmt(yy)), "\t\t(end %s %s)" % (fmt(x), fmt(yy))]
                L += _stroke(SILK_W, "\t\t") + ['\t\t(layer "F.SilkS")', "\t)"]
    L += ["\t(fp_rect", "\t\t(start %s %s)" % (fmt(cx0), fmt(cy0)), "\t\t(end %s %s)" % (fmt(cx1), fmt(cy1))]
    L += _stroke(CRTYD_W, "\t\t") + ["\t\t(fill no)", '\t\t(layer "F.CrtYd")', "\t)"]
    L += _poly(fab_outline(m), FAB_W, False, "F.Fab")
    ts = min(FAB_TEXT[0], round(FAB_TEXT[1] * min(bw, bh), 2))
    L += ['\t(fp_text user "${REFERENCE}"', "\t\t(at 0 0 0)", '\t\t(layer "F.Fab")']
    L += _effects(ts, round(FAB_TEXT[2] * ts, 3), "\t\t") + ["\t)"]
    layers = '"F.Cu" "F.Mask"' + (' "F.Paste"' if m.paste else "")
    w, h = m.size
    for p in m.pads:
        if m.kind == "chip2":
            L += ["\t(pad %s smd roundrect" % _q(p.name)]
        else:
            L += ["\t(pad %s smd circle" % _q(p.name)]
        L += ["\t\t(at %s %s)" % (fmt(p.x), fmt(p.y)), "\t\t(size %s %s)" % (fmt(w), fmt(h))]
        if m.kind == "grid":
            L += ["\t\t(property pad_prop_bga)"]
        L += ["\t\t(layers %s)" % layers]
        if m.kind == "chip2":
            L += ["\t\t(roundrect_rratio %s)" % fmt(RRATIO)]
        if m.mask_margin is not None:
            L += ["\t\t(solder_mask_margin %s)" % fmt(m.mask_margin)]
        L += ["\t)"]
    L += ["\t(embedded_fonts no)"]
    if m.model:
        L += ["\t(model %s" % _q(m.model)]
        for k, v in (("offset", "0 0 0"), ("scale", "1 1 1"), ("rotate", "0 0 0")):
            L += ["\t\t(%s" % k, "\t\t\t(xyz %s)" % v, "\t\t)"]
        L += ["\t)"]
    L += [")"]
    return "\n".join(L) + "\n", m.notes() + notes


def generator(path):
    """The generator named in a .kicad_mod file, or None."""
    try:
        head = open(path, encoding="utf-8").read(2000)
    except OSError:
        return None
    k = re.search(r'\(generator\s+"?([^")\s]+)"?\)', head)
    return k.group(1) if k else None


# ---------------------------------------------------------------------------------------------------- reading
_TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def sexpr(text):
    """A KiCad s-expression -> nested lists of strings (quotes taken off)."""
    stack, cur = [], []
    for t in _TOK.findall(text):
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done, cur = cur, stack.pop()
            cur.append(done)
        elif t[0] == '"':
            cur.append(t[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
        else:
            cur.append(t)
    return cur[0] if cur else []


def _find(node, key):
    for n in node:
        if isinstance(n, list) and n and n[0] == key:
            return n
    return None


def _all(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]


@dataclass
class Pad:
    name: str
    type: str
    shape: str
    x: float
    y: float
    w: float            # size along x and y as drawn (a pad turned by 90 or 270 degrees has its sizes swapped)
    h: float
    angle: float
    layers: tuple
    mask_margin: float | None = None
    rratio: float | None = None

    @property
    def copper(self):
        return any(l.endswith(".Cu") for l in self.layers)


@dataclass
class Shape:
    kind: str           # line, rect, poly, circle, arc
    layer: str
    pts: list
    width: float
    fill: bool = False


@dataclass
class Footprint:
    name: str
    pads: list
    shapes: list
    texts: list = field(default_factory=list)       # (kind, text, layer, x, y, size)
    attr: str = ""
    model: str | None = None
    generator: str | None = None
    path: str | None = None

    def outline(self, layer):
        """(x0, y0, x1, y1) around the shapes of a layer, or None."""
        pts = [p for s in self.shapes if s.layer == layer for p in s.pts]
        if not pts:
            return None
        return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))

    def numbered(self):
        """The copper pads with a number (paste windows and unnamed pads left out)."""
        return [p for p in self.pads if p.name and p.copper]


def _xy(n):
    return (float(n[1]), float(n[2]))


def parse(text, path=None):
    root = sexpr(text)
    if not root or root[0] not in ("footprint", "module"):
        raise FootprintError("%s: not a footprint file" % (path or "text"))
    pads, shapes, texts = [], [], []
    for n in root[2:]:
        if not isinstance(n, list) or not n:
            continue
        k = n[0]
        if k == "pad":
            at, size = _find(n, "at"), _find(n, "size")
            ang = float(at[3]) if len(at) > 3 else 0.0
            w, h = float(size[1]), float(size[2])
            if round(ang) % 180 == 90:
                w, h = h, w
            lay = _find(n, "layers")
            mm = _find(n, "solder_mask_margin")
            rr = _find(n, "roundrect_rratio")
            pads.append(Pad(n[1], n[2], n[3], float(at[1]), float(at[2]), w, h, ang, tuple(lay[1:]) if lay else (),
                            float(mm[1]) if mm else None, float(rr[1]) if rr else None))
        elif k in ("fp_line", "fp_rect", "fp_poly", "fp_circle", "fp_arc"):
            lay = _find(n, "layer")[1]
            st = _find(n, "stroke")
            wd = float(_find(st, "width")[1]) if st and _find(st, "width") else 0.0
            fl = _find(n, "fill")
            fill = bool(fl) and fl[1] in ("yes", "solid")
            if k == "fp_line":
                pts = [_xy(_find(n, "start")), _xy(_find(n, "end"))]
            elif k == "fp_rect":
                (a, b), (c, d) = _xy(_find(n, "start")), _xy(_find(n, "end"))
                pts = [(a, b), (c, b), (c, d), (a, d)]
            elif k == "fp_poly":
                pts = [_xy(p) for p in _all(_find(n, "pts"), "xy")]
            elif k == "fp_circle":
                (cx, cy), (ex, ey) = _xy(_find(n, "center")), _xy(_find(n, "end"))
                r = math.hypot(ex - cx, ey - cy)
                pts = [(cx - r, cy - r), (cx + r, cy + r)]
            else:
                pts = [_xy(_find(n, "start")), _xy(_find(n, "mid")), _xy(_find(n, "end"))]
            shapes.append(Shape(k[3:], lay, pts, wd, fill))
        elif k in ("property", "fp_text"):
            at, lay = _find(n, "at"), _find(n, "layer")
            ef = _find(n, "effects")
            fo = _find(ef, "font") if ef else None
            sz = _find(fo, "size") if fo else None
            texts.append((n[1], n[2], lay[1] if lay else "", float(at[1]) if at else 0.0, float(at[2]) if at else 0.0,
                          float(sz[1]) if sz else 0.0))
    attr = _find(root, "attr")
    model = _find(root, "model")
    gen = _find(root, "generator")
    return Footprint(root[1], pads, shapes, texts, attr[1] if attr and len(attr) > 1 else "",
                     model[1] if model else None, gen[1] if gen else None, path)


def read(path):
    return parse(open(path, encoding="utf-8").read(), path)


# ---------------------------------------------------------------------------------------------------- pad patterns
@dataclass
class Pattern:
    """A footprint's pads as fp_find compares them: count, one pad size (along, across for two pads; x, y for more),
    pitch (two pads: centre to centre; more: (columns, rows), the smallest step between distinct centres), span (more
    than two pads: the extent of the pad centres in x and y), and `uniform` False when the pads are not all of one size
    or two pads are not side by side on an axis."""
    n: int
    size: tuple
    pitch: tuple
    uniform: bool = True
    span: tuple = ()


def pattern(fp):
    pads = fp.numbered()
    n = len(pads)
    if n == 0:
        return Pattern(0, (0.0, 0.0), (), False)
    sizes = {(round(p.w, 6), round(p.h, 6)) for p in pads}
    uniform = len(sizes) == 1 and all(round(p.angle) % 90 == 0 for p in pads)
    w, h = pads[0].w, pads[0].h
    if n == 1:
        return Pattern(1, (w, h), (), uniform)
    if n == 2:
        a, b = pads
        dx, dy = abs(b.x - a.x), abs(b.y - a.y)
        if dy < 1e-9:
            return Pattern(2, (w, h), (dx,), uniform)
        if dx < 1e-9:
            return Pattern(2, (h, w), (dy,), uniform)
        return Pattern(2, (w, h), (math.hypot(dx, dy),), False)

    def step(vals):
        v = sorted({round(x, 6) for x in vals})
        d = [b - a for a, b in zip(v, v[1:]) if b - a > 1e-6]
        return min(d) if d else 0.0
    xs, ys = [p.x for p in pads], [p.y for p in pads]
    return Pattern(n, (w, h), (step(xs), step(ys)), uniform, (max(xs) - min(xs), max(ys) - min(ys)))


def made_pattern(m):
    """The Pattern of a Made table (what its file will hold)."""
    if m.kind == "chip2":
        return Pattern(2, m.size, m.pitch)
    xs, ys = [p.x for p in m.pads], [p.y for p in m.pads]
    return Pattern(len(m.pads), m.size, m.pitch, True, (max(xs) - min(xs), max(ys) - min(ys)))


def diffs(want, got):
    """[(what, wanted, found, found - wanted)] between two Patterns of the same pad count; a grid compared also
    turned by 90 degrees (the closer reading is taken)."""
    if want.n == 2:
        names = ("pad along", "pad across", "pitch")
        a = list(want.size) + list(want.pitch)
        b = list(got.size) + list(got.pitch)
        return [(k, x, y, y - x) for k, x, y in zip(names, a, b)]
    names = ("pad x", "pad y", "pitch x", "pitch y", "span x", "span y")
    a = list(want.size) + list(want.pitch) + list(want.span)
    cands = [list(got.size) + list(got.pitch) + list(got.span)]
    if len(got.pitch) == 2:
        cands.append([got.size[1], got.size[0], got.pitch[1], got.pitch[0], got.span[1], got.span[0]])
    b = min(cands, key=lambda c: max(abs(x - y) for x, y in zip(a, c)))
    return [(k, x, y, y - x) for k, x, y in zip(names, a, b)]


def lib_footprints(folder):
    """{name: path} of the .kicad_mod files in a library folder."""
    if not os.path.isdir(folder):
        return {}
    return {f[:-len(".kicad_mod")]: os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.endswith(".kicad_mod")}
