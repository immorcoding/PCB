"""Pictures of footprints for review (issue 143): one PNG per footprint with its pads, Fab body, courtyard and silk,
dimensioned (pad size, pitch, gap, body, courtyard), optionally over a reference footprint drawn in another colour,
with a table of the differences on the picture.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.project.fp_view <board dir> [name ...] --out DIR [--against REF ...]
    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.project.fp_view <board dir> [name ...] --out DIR --placed NAME [--against REF ...]

KiCad's python (Pillow; without --placed no KiCad process is started). `name`: a [[footprints.made]]
table of board.toml (drawn from its data, as project.make_project writes it, whether or not the project step has run)
or a footprint of the board's own library <[board] lib>.pretty; none given: every made table. REF: `<lib>:<footprint>`
(found as KiCad finds it for this board: the board's fp-lib-table, its <lib>.pretty, KiCad's stock libraries) or the
path of a .kicad_mod file. One --against applies to every name; several pair with the names in order.

The picture: this footprint's pads filled red, its Fab body grey, courtyard magenta, silk black; the reference's pads,
body and courtyard as blue outlines (body and courtyard dashed). Dimensions in mm, of this footprint: two pads: the
pitch, pad length and width, the gap between the pads, the outer length, body, courtyard; a grid: pitch both ways,
the span of the ball centres, pad diameter, body, courtyard, the corner balls named. The table: each of these
numbers here, in the reference and the difference (here - reference); a grid also the balls at the same position by
name, those only here and only there. Scale: the drawing fills about 1500 x 1000 px whatever the footprint's size
(a 0201 at about 900 px/mm, a 19 mm BGA at about 70), the scale written in the title.

--placed NAME: instead, the footprints as a board shows them: a scratch board DIR/NAME_board/NAME.kicad_pcb (never
in the board folder; the made footprints written beside it into made.pretty) with one column per name, the made
footprint above and its reference below, designators C1, C2 ... (U1 ... for grids), each footprint's name in silk
under it; rendered top-down by KiCad as the finish step's pictures are (views.finish_view: kicad-cli's SVG of F.Cu,
F.Mask, F.SilkS with the mask subtracted, Edge.Cuts; headless Edge to the PNG; both through core.heavy) into
DIR/NAME.png, with a title.

Holds the heavy lock (core.heavy, below-normal priority) while it draws. Exit 0; 2 on bad arguments or data.
"""
import math, os, shutil, sys

from Tools.KiCadDesignTools.core import config, heavy
from Tools.KiCadDesignTools.project import footprint, make_project

AREA = (1500, 1000)                  # px: the drawing's room (the geometry is scaled to fit)
TIER = 64                            # px between dimension tiers
FIRST = 44                           # px from the geometry to the first tier
FONT, SMALL, TITLE = 26, 22, 30      # px
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
PAD = (220, 70, 50)
FAB = (110, 110, 110)
CRTYD = (230, 30, 210)
SILK = (20, 20, 20)
REF = (0, 90, 230)
DIM = (40, 40, 40)


def _font(size):
    from PIL import ImageFont
    for name in ("arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


# ---------------------------------------------------------------------------------------------------- numbers
def measures(fp):
    """The numbers a picture labels and its table compares: {what: mm}, and the kind ("chip2" or "grid")."""
    pt = footprint.pattern(fp)
    out = {}
    body, crt = fp.outline("F.Fab"), fp.outline("F.CrtYd")
    if pt.n == 2:
        kind = "chip2"
        a, p = pt.size[0], pt.pitch[0]
        out.update({"pad along": a, "pad across": pt.size[1], "pitch": p, "gap": p - a, "outer": p + a})
    else:
        kind = "grid"
        out.update({"balls": pt.n, "pad": pt.size[0], "pitch x": pt.pitch[0], "pitch y": pt.pitch[1],
                    "span x": pt.span[0], "span y": pt.span[1]})
    if body:
        out.update({"body x": body[2] - body[0], "body y": body[3] - body[1]})
    if crt:
        out.update({"courtyard x": crt[2] - crt[0], "courtyard y": crt[3] - crt[1]})
    return kind, out


def by_name(a, b):
    """(same position, only in a, only in b, largest offset of the balls in both) of two footprints' numbered pads."""
    pa = {p.name: p for p in a.numbered()}
    pb = {p.name: p for p in b.numbered()}
    both = sorted(set(pa) & set(pb))
    off = [math.hypot(pa[n].x - pb[n].x, pa[n].y - pb[n].y) for n in both]
    same = sum(1 for d in off if d < 1e-6)
    return same, sorted(set(pa) - set(pb)), sorted(set(pb) - set(pa)), max(off) if off else 0.0


# ---------------------------------------------------------------------------------------------------- drawing
class Canvas:
    def __init__(self, box, tiers, rows):
        from PIL import Image, ImageDraw
        x0, y0, x1, y1 = box
        w, h = max(x1 - x0, 1e-3), max(y1 - y0, 1e-3)
        self.s = min(AREA[0] / w, AREA[1] / h)
        lt, tt, bt = tiers
        self.left = 70 + FIRST + TIER * lt + 60
        self.top = 150 + FIRST + TIER * tt
        self.x0, self.y0 = x0, y0
        gw, gh = int(w * self.s), int(h * self.s)
        self.width = max(self.left + gw + 140, 1300)
        self.table_y = self.top + gh + FIRST + TIER * bt + 40
        self.height = self.table_y + 40 + (SMALL + 12) * rows + 40
        self.img = Image.new("RGB", (self.width, self.height), WHITE)
        self.d = ImageDraw.Draw(self.img)
        self.f, self.fs, self.ft = _font(FONT), _font(SMALL), _font(TITLE)
        self.box = box

    def P(self, x, y):
        return (self.left + (x - self.x0) * self.s, self.top + (y - self.y0) * self.s)

    def line(self, pts, col, w=2, dash=None):
        pts = [self.P(*p) for p in pts]
        if not dash:
            self.d.line(pts, fill=col, width=w)
            return
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            L = math.hypot(bx - ax, by - ay)
            k = 0.0
            while k < L:
                e = min(k + dash, L)
                self.d.line([(ax + (bx - ax) * k / L, ay + (by - ay) * k / L), (ax + (bx - ax) * e / L, ay + (by - ay) * e / L)],
                            fill=col, width=w)
                k += 2 * dash

    def shape(self, s, col, w=2, dash=None):
        pts = s.pts
        if s.kind in ("rect", "poly"):
            pts = pts + pts[:1]
        if s.kind == "circle":
            (a, b), (c, d) = pts
            self.d.ellipse([self.P(a, b), self.P(c, d)], outline=col, width=w)
            return
        if s.fill and s.kind == "poly":
            self.d.polygon([self.P(*p) for p in s.pts], fill=col)
        if not dash:
            self.d.line([self.P(*p) for p in pts], fill=col, width=w, joint="curve")
            if w > 6:                                  # round ends, as a pen of that width draws them
                for q in pts:
                    x, y = self.P(*q)
                    self.d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=col)
            return
        self.line(pts, col, w, dash)

    def pad(self, p, fill=None, outline=None, w=3):
        a, b = self.P(p.x - p.w / 2, p.y - p.h / 2)
        c, d = self.P(p.x + p.w / 2, p.y + p.h / 2)
        box = [a, b, c, d]
        if p.shape == "circle":
            self.d.ellipse(box, fill=fill, outline=outline, width=w)
        elif p.shape in ("roundrect", "oval"):
            r = (p.rratio if p.shape == "roundrect" and p.rratio is not None else 0.5) * min(c - a, d - b)
            self.d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)
        else:
            self.d.rectangle(box, fill=fill, outline=outline, width=w)

    def text(self, xy, s, font=None, col=BLACK, anchor="mm", box=True):
        font = font or self.f
        if box:
            bb = self.d.textbbox(xy, s, font=font, anchor=anchor)
            self.d.rectangle([bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3], fill=WHITE)
        self.d.text(xy, s, font=font, fill=col, anchor=anchor)

    def _arrow(self, tip, dx, dy):
        L = 12
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        a = (tip[0] - ux * L - uy * L * 0.4, tip[1] - uy * L + ux * L * 0.4)
        b = (tip[0] - ux * L + uy * L * 0.4, tip[1] - uy * L - ux * L * 0.4)
        self.d.polygon([tip, a, b], fill=DIM)

    def hdim(self, xa, xb, y_from, side, tier, label):
        """A horizontal dimension from x = xa to xb (mm), drawn `tier` tiers above (side -1) or below (+1) the geometry,
        its extension lines from y_from (mm)."""
        x0, y0, x1, y1 = self.box
        yy = (self.P(0, y0)[1] - FIRST - TIER * tier) if side < 0 else (self.P(0, y1)[1] + FIRST + TIER * tier)
        pa, pb = self.P(xa, y_from), self.P(xb, y_from)
        for p in (pa, pb):
            self.d.line([(p[0], p[1] + side * 4), (p[0], yy + side * 10)], fill=(150, 150, 150), width=1)
        self.d.line([(pa[0], yy), (pb[0], yy)], fill=DIM, width=2)
        self._arrow((pa[0], yy), pa[0] - pb[0], 0)
        self._arrow((pb[0], yy), pb[0] - pa[0], 0)
        tw = self.d.textlength(label, font=self.f)
        if tw + 30 < abs(pb[0] - pa[0]):
            self.text(((pa[0] + pb[0]) / 2, yy - 2), label, anchor="mm")
        else:
            self.text((max(pa[0], pb[0]) + 18, yy - 2), label, anchor="lm")

    def vdim(self, ya, yb, x_from, tier, label):
        """A vertical dimension from y = ya to yb (mm), `tier` tiers left of the geometry, extension lines from x_from."""
        x0 = self.box[0]
        xx = self.P(x0, 0)[0] - FIRST - TIER * tier
        pa, pb = self.P(x_from, ya), self.P(x_from, yb)
        for p in (pa, pb):
            self.d.line([(p[0] - 4, p[1]), (xx - 10, p[1])], fill=(150, 150, 150), width=1)
        self.d.line([(xx, pa[1]), (xx, pb[1])], fill=DIM, width=2)
        self._arrow((xx, pa[1]), 0, pa[1] - pb[1])
        self._arrow((xx, pb[1]), 0, pb[1] - pa[1])
        tw = self.d.textlength(label, font=self.f)
        mid = (pa[1] + pb[1]) / 2
        if tw + 30 < abs(pb[1] - pa[1]):
            from PIL import Image, ImageDraw
            bb = self.d.textbbox((0, 0), label, font=self.f)
            im = Image.new("RGBA", (bb[2] + 10, bb[3] + 8), WHITE + (255,))
            ImageDraw.Draw(im).text((5, 2), label, font=self.f, fill=BLACK)
            im = im.rotate(90, expand=True)
            self.img.paste(im, (int(xx - im.width / 2), int(mid - im.height / 2)))
        else:
            self.text((xx, min(pa[1], pb[1]) - 22), label, anchor="mm")


def fmt(v):
    return "%d" % v if isinstance(v, int) else footprint.fmt(v)


def draw(fp, out, title, ref=None, ref_name=None):
    """One picture of Footprint `fp` (and the reference Footprint `ref`) into the PNG `out`."""
    kind, m = measures(fp)
    pts = [(p.x + sx * p.w / 2, p.y + sy * p.h / 2) for p in fp.pads for sx in (-1, 1) for sy in (-1, 1)]
    pts += [q for s in fp.shapes for q in s.pts]
    if ref is not None:
        pts += [(p.x + sx * p.w / 2, p.y + sy * p.h / 2) for p in ref.pads for sx in (-1, 1) for sy in (-1, 1)]
        pts += [q for s in ref.shapes if s.layer in ("F.Fab", "F.CrtYd") for q in s.pts]
    box = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts))
    rows = 0
    if ref is not None:
        kr, mr = measures(ref)
        names = [k for k in m if k in mr]
        rows = len(names) + 2 + (3 if kind == "grid" else 0)
    tiers = (3, 3, 2) if kind == "chip2" else (4, 3, 1)
    c = Canvas(box, tiers, rows)
    # the reference below, then this footprint
    if ref is not None:
        for s in ref.shapes:
            if s.layer == "F.CrtYd":
                c.shape(s, REF, 2, dash=10)
            elif s.layer == "F.Fab":
                c.shape(s, REF, 2, dash=5)
    for s in fp.shapes:
        if s.layer == "F.CrtYd":
            c.shape(s, CRTYD, 2)
        elif s.layer == "F.SilkS":
            c.shape(s, SILK, max(1, int(s.width * c.s)))
    for p in fp.pads:
        if p.copper:
            c.pad(p, fill=PAD)
    for s in fp.shapes:                                # the body over the pads: its pin-1 chamfer stays visible
        if s.layer == "F.Fab":
            c.shape(s, FAB, 3)
    if ref is not None:
        for p in ref.pads:
            if p.copper:
                c.pad(p, outline=REF, w=3 if kind == "chip2" else 2)
    pads = {p.name: p for p in fp.numbered()}
    x0, y0, x1, y1 = fp.outline("F.Fab") or box
    cx0, cy0, cx1, cy1 = fp.outline("F.CrtYd") or box
    if kind == "chip2":
        a, b = sorted(fp.numbered(), key=lambda p: (p.x, p.y))[:2]
        top = min(a.y - a.h / 2, y0)
        c.hdim(a.x, b.x, top, -1, 0, "pitch %s" % fmt(m["pitch"]))
        c.hdim(x0, x1, y0, -1, 1, "body %s" % fmt(m["body x"]))
        c.hdim(cx0, cx1, cy0, -1, 2, "courtyard %s" % fmt(m["courtyard x"]))
        bot = a.y + a.h / 2
        c.hdim(a.x - a.w / 2, a.x + a.w / 2, bot, 1, 0, "pad %s" % fmt(m["pad along"]))
        c.hdim(a.x + a.w / 2, b.x - b.w / 2, bot, 1, 1, "gap %s" % fmt(m["gap"]))
        c.hdim(a.x - a.w / 2, b.x + b.w / 2, bot, 1, 2, "outer %s" % fmt(m["outer"]))
        c.vdim(a.y - a.h / 2, a.y + a.h / 2, a.x - a.w / 2, 0, "pad %s" % fmt(m["pad across"]))
        c.vdim(y0, y1, x0, 1, "body %s" % fmt(m["body y"]))
        c.vdim(cy0, cy1, cx0, 2, "courtyard %s" % fmt(m["courtyard y"]))
        c.text(c.P(a.x, a.y), "1", font=c.fs, col=WHITE, box=False)
        c.text(c.P(b.x, b.y), "2", font=c.fs, col=WHITE, box=False)
    else:
        xs = sorted({round(p.x, 6) for p in pads.values()})
        ys = sorted({round(p.y, 6) for p in pads.values()})
        px, py = m["pitch x"], m["pitch y"]
        c.hdim(xs[0], xs[0] + px, y0, -1, 0, "pitch %s" % fmt(px))
        c.hdim(xs[0], xs[-1], y0, -1, 1, "span %s" % fmt(m["span x"]))
        c.hdim(x0, x1, y0, -1, 2, "body %s" % fmt(m["body x"]))
        c.hdim(cx0, cx1, cy0, -1, 3, "courtyard %s" % fmt(m["courtyard x"]))
        last = [p for p in pads.values() if round(p.y, 6) == ys[-1]]
        q = min(last, key=lambda p: p.x)
        c.hdim(q.x - q.w / 2, q.x + q.w / 2, y1, 1, 0, "pad %s" % fmt(m["pad"]))
        c.vdim(ys[0], ys[0] + py, x0, 0, "pitch %s" % fmt(py))
        c.vdim(ys[0], ys[-1], x0, 1, "span %s" % fmt(m["span y"]))
        c.vdim(y0, y1, x0, 2, "body %s" % fmt(m["body y"]))
        c.vdim(cy0, cy1, cx0, 3, "courtyard %s" % fmt(m["courtyard y"]))
        first = min(pads.values(), key=lambda p: (round(p.y, 6), p.x))
        lastp = max(pads.values(), key=lambda p: (round(p.y, 6), p.x))
        for p, dy in ((first, -1), (lastp, 1)):
            c.text((c.P(p.x, p.y)[0], c.P(p.x, p.y)[1] + dy * (p.h * c.s / 2 + 16)), p.name, font=c.fs)
    c.text((40, 30), title, font=c.ft, anchor="lm", box=False)
    sub = "%s, %d pads; %.0f px/mm; red pads, grey body (Fab), magenta courtyard, black silk" % (kind, len(pads), c.s)
    c.text((40, 70), sub, font=c.fs, anchor="lm", box=False)
    if ref is not None:
        c.text((40, 102), "blue: the reference %s (pads; body and courtyard dashed)" % ref_name, font=c.fs, anchor="lm",
               box=False, col=REF)
    if ref is not None:
        y = c.table_y
        cols = (40, 330, 560, 790)
        for x, h in zip(cols, ("", "here", "reference", "here - ref")):
            c.text((x, y), h, font=c.fs, anchor="lm", box=False)
        y += SMALL + 12
        for k in names:
            dv = m[k] - mr[k]
            col = BLACK if abs(dv) < 1e-6 else (200, 0, 0)
            for x, s in zip(cols, (k, fmt(m[k]), fmt(mr[k]), ("%+d" % dv) if isinstance(dv, int) else "%+.3f" % (round(dv, 6) or 0.0))):
                c.text((x, y), s, font=c.fs, anchor="lm", box=False, col=col if x != cols[0] else BLACK)
            y += SMALL + 12
        if kind == "grid":
            same, here, there, worst = by_name(fp, ref)
            for k, v in (("same position, by name", "%d" % same), ("only here", "%d %s" % (len(here), " ".join(here[:8]))),
                         ("only in the reference", "%d %s" % (len(there), " ".join(there[:8]))),
                         ("largest offset by name", fmt(worst))):
                c.text((cols[0], y), k, font=c.fs, anchor="lm", box=False)
                c.text((cols[1] + 80, y), v, font=c.fs, anchor="lm", box=False)
                y += SMALL + 12
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    c.img.save(out)
    return out, (m, mr if ref is not None else None)


# ---------------------------------------------------------------------------------------------------- the command
def resolve(cfg, ref):
    """A reference footprint file: a .kicad_mod path, or <lib>:<name> as KiCad finds it for the board."""
    if ref.endswith(".kicad_mod"):
        if not os.path.isfile(ref):
            raise config.ConfigError("--against %s: no such file" % ref)
        return ref
    from Tools.KiCadDesignTools.schematic import table_symbol
    return table_symbol.footprint_file(cfg, ref)


def made_footprint(cfg, name):
    """(Footprint, what it is, its text) of a [[footprints.made]] table as make_project writes it; Nones when no table
    has the name."""
    for k, e in enumerate(cfg.get("footprints.made", [])):
        if isinstance(e, dict) and e.get("name") == name:
            clr, _ = make_project.min_clearance(cfg)
            text, _ = footprint.make(e, clr, "%s [[footprints.made]] #%d" % (cfg.toml, k + 1))
            return footprint.parse(text, "%s (made)" % name), "made from board.toml", text
    return None, None, None


PLACED_GAP = 1.5          # mm between two parts' courtyards (or labels) on the scratch board
PLACED_EDGE = 1.5         # mm from the outermost text to the board edge
LABEL = 0.5               # mm: the footprint names under the parts (silk text); grids: 1.5 times
LABEL_W = 0.95            # a label's width per character, in text heights (KiCad's stroke font, measured)
PLACED_PX = (150, 2400)   # px/mm at most, px of the board's width at most


def placed(cfg, items, out, name):
    """A scratch board <out>/<name>_board/<name>.kicad_pcb (never in the board folder) with the footprints `items`
    [(Footprint, its .kicad_mod path, label, column, row)] in columns and rows, designators C1, C2 ... (U1 ... for
    grids), each footprint's
    name in silk below it, rendered top-down as the finish step's pictures are (views.finish_view: kicad-cli's SVG of
    F.Cu, F.Mask, F.SilkS with the mask subtracted, Edge.Cuts; headless Edge to PNG; both through core.heavy) into
    <out>/<name>.png. -> the PNG."""
    import pcbnew
    from PIL import Image, ImageDraw
    from Tools.KiCadDesignTools.views import finish_view
    work = os.path.join(out, name + "_board")
    os.makedirs(work, exist_ok=True)
    mm = pcbnew.FromMM
    V = lambda x, y: pcbnew.VECTOR2I(mm(100 + x), mm(100 + y))
    b = pcbnew.BOARD()
    grid = any(footprint.pattern(f).n > 2 for f, _, _, _, _ in items)
    size = LABEL * (1.5 if grid else 1)
    boxes = []                       # per item: courtyard, top (reference text included), width with the label
    for f, _, label, _, _ in items:
        c = f.outline("F.CrtYd") or (-1, -1, 1, 1)
        ref = next((t for t in f.texts if t[0] == "Reference"), None)
        top = min(c[1], ref[4] - ref[5] / 2) if ref else c[1]
        boxes.append((c, top, max(c[2] - c[0], LABEL_W * size * len(label))))
    ncol, nrow = max(i[3] for i in items) + 1, max(i[4] for i in items) + 1
    colw = [max(bx[2] for it, bx in zip(items, boxes) if it[3] == k) for k in range(ncol)]
    cols = [sum(colw[:k]) + k * PLACED_GAP for k in range(ncol)]
    rows, y = [], 0.0                # per row: the origins' y, the labels' y
    for r in range(nrow):
        bx = [b_ for it, b_ in zip(items, boxes) if it[4] == r]
        oy = y - min(b_[1] for b_ in bx)
        ly = oy + max(b_[0][3] for b_ in bx) + 0.6 + size / 2
        rows.append((oy, ly))
        y = ly + size / 2 + PLACED_GAP
    k = 0
    for (f, path, label, col, row), (c, _, w) in zip(items, boxes):
        k += 1
        cx = cols[col] + colw[col] / 2
        fp = pcbnew.FootprintLoad(os.path.dirname(path), os.path.splitext(os.path.basename(path))[0])
        fp.SetReference("%s%d" % ("U" if footprint.pattern(f).n > 2 else "C", k))
        fp.SetPosition(V(cx - (c[0] + c[2]) / 2, rows[row][0]))
        b.Add(fp)
        t = pcbnew.PCB_TEXT(b)
        t.SetText(label)
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetPosition(V(cx, rows[row][1]))
        b.Add(t)
    x0, y0 = -PLACED_EDGE, -PLACED_EDGE
    x1, y1 = cols[-1] + colw[-1] + PLACED_EDGE, y - PLACED_GAP + PLACED_EDGE
    e = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    e.SetStart(V(x0, y0)); e.SetEnd(V(x1, y1)); e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(mm(0.05))
    b.Add(e)
    pcb = os.path.join(work, name + ".kicad_pcb")
    pcbnew.SaveBoard(pcb, b)
    W, H = x1 - x0, y1 - y0
    px = min(PLACED_PX[0], PLACED_PX[1] / W)
    shot = finish_view.shot(finish_view.svg(pcb, work, "F"), os.path.join(work, name + "_raw.png"), px, W, H)
    im = Image.open(shot).convert("RGB")
    head = 110
    pic = Image.new("RGB", (max(im.width, 1200), im.height + head), WHITE)
    pic.paste(im, (0, head))
    d = ImageDraw.Draw(pic)
    d.text((20, 30), "%s: placed on a scratch board (KiCad's rendering of F.Cu, F.Mask, F.SilkS, Edge.Cuts)" % name,
           font=_font(TITLE), fill=BLACK, anchor="lm")
    d.text((20, 75), "%.0f px/mm; each part's footprint named under it%s" % (
        px, "; top row: made from board.toml, below each its reference" if any(i[4] for i in items) else ""),
           font=_font(SMALL), fill=BLACK, anchor="lm")
    png = os.path.join(out, name + ".png")
    pic.save(png)
    im.close()
    return png


def run(argv):
    names, refs, out, place = [], [], None, None
    i = 1
    while i < len(argv):
        if argv[i] == "--out":
            out = argv[i + 1]; i += 2
        elif argv[i] == "--placed":
            place = argv[i + 1]; i += 2
        elif argv[i] == "--against":
            refs.append(argv[i + 1]); i += 2
        elif argv[i].startswith("--"):
            raise config.ConfigError("unknown option %s" % argv[i])
        else:
            names.append(argv[i]); i += 1
    if not out:
        raise config.ConfigError("--out DIR is required")
    cfg = config.load(argv[0])
    if not names:
        names = [e.get("name") for e in cfg.get("footprints.made", []) if isinstance(e, dict)]
        if not names:
            raise config.ConfigError("%s: no [[footprints.made]] table and no name given" % cfg.toml)
    if len(refs) > 1 and len(refs) != len(names):
        raise config.ConfigError("%d --against for %d names: give one for all, or one per name" % (len(refs), len(names)))
    pairs = [(n, refs[0] if len(refs) == 1 else refs[k] if refs else None) for k, n in enumerate(names)]
    heavy.low_priority()
    with heavy.HeavyLock("Tools.KiCadDesignTools.project.fp_view %s" % cfg.name):
        items = []
        if place:
            shutil.rmtree(os.path.join(out, place + "_board"), ignore_errors=True)
        for n, r in pairs:
            fp, what, text = made_footprint(cfg, n)
            path = os.path.join(cfg.dir, cfg.need("board.lib") + ".pretty", n + ".kicad_mod")
            if fp is None:
                if not os.path.isfile(path):
                    raise config.ConfigError("%s: no [[footprints.made]] table %s and no %s" % (cfg.toml, n, path))
                fp, what = footprint.read(path), "from %s.pretty" % cfg.need("board.lib")
            elif place:                                   # the made text, written into the scratch board's folder
                lib = os.path.join(out, place + "_board", "made.pretty")
                os.makedirs(lib, exist_ok=True)
                path = os.path.join(lib, n + ".kicad_mod")
                open(path, "w", encoding="utf-8", newline="\n").write(text)
            rpath = resolve(cfg, r) if r else None
            rname = os.path.basename(r) if r and r.endswith(".kicad_mod") else r
            ref = footprint.read(rpath) if r else None
            if place:                                     # a column per name: made above, its reference below
                items.append((fp, path, n, len({i[3] for i in items}), 0))
                if ref is not None:
                    items.append((ref, rpath, rname.split(":")[-1].replace(".kicad_mod", ""), items[-1][3], 1))
                continue
            png = os.path.join(out, n + ".png")
            draw(fp, png, "%s (%s)" % (n, what), ref, rname)
            print("wrote %s%s" % (png, " (against %s)" % r if r else ""))
        if place:
            print("wrote %s (scratch board %s)" % (placed(cfg, items, out, place), os.path.join(out, place + "_board")))
    return 0


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    try:
        return run(argv)
    except config.ConfigError as e:
        print("fp_view: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
