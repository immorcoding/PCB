"""Placement of a board from its table <board dir>/place.toml: outline, mounting holes, rule areas and every part.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.placement.place <board dir> [--pcb <other board file>]
        [--rot REF=ANGLE ...] [--rot ANGLE]

--pcb and --rot are for trials on a copy of the board (line-order sketches of other rotations of a part placed beside
another): --rot REF=ANGLE replaces the rotation of part REF (repeatable), a bare --rot ANGLE that of the first part
placed beside another.

Local frame (mm): origin at [board] origin of board.toml, x right, y down. Rotations are KiCad footprint orientations
in degrees (counter-clockwise seen from the top). Re-running moves every part listed in [parts] back to its table
position, redraws Edge.Cuts (a rectangle, [outline]: corners rounded by corner_r, square with corner_r = 0: four
lines, no arc), the rule areas ([rule_areas]: package body + margin) and their F.Cu no-pour keep-outs, and parks every
part that is not listed in rows below the board.
A fourth element "B" puts a part on the bottom. A part can instead be placed beside another one, on any side and for
any number of parts (several main chips, memories on several sides):
    REF = { west_of = "U1", gap = 7.5, rot = 0, along = -4.0, name = "MEM_W" }
one of east_of / west_of / north_of / south_of names the part it stands beside (listed before it in [parts]); `gap`
is the room between the two package bodies ([bodies], at their rotations) on that side, or with gap_from = "balls"
(issue 71; default "body") between the two ball fields: the outermost pad centres on the sides that face each other
(read from the parts' pads on the board, LAY-7; turned and flipped by placement.ball_field, which views.sketch_view
reads from the footprint files without pcbnew, issue 141; the 7.5 mm of decision #34 is such a gap); `along` (default 0:
centres level) moves its centre along that side (y for east / west, x for north / south; board frame, y down);
`name` labels it in the message. Rotations of parts placed beside another, and of their anchors, are multiples of 90
degrees; a declaration the tool cannot place (anchor listed later, no body, two sides, another angle, another
gap_from) stops it with exit 2. [shifts] adds a block's (dx, dy) to the parts it lists; [fan] names the BGA block
plan (bga_fan.json) whose decoupling caps and placed parts replace the table's positions. The project file next to
the board keeps its bytes (SaveBoard rewrites it).

Issue 76: the parts of fan.toml [[bga.<ref>.cap]] (back-side capacitors) are the fan-out's to place (its draw step in
the route step): this step neither places nor parks them, names them in its line ("placed by the fan-out"), and refuses
a place.toml position for one of them.

A board with a core block (board.toml [core], issue 71) places the block's parts too: core/place.toml in the block's
coordinates (its [parts], [bodies], [rule_areas] with its own margin, [pads]), moved by [core] origin
(core.config `cfg.placement()`); the block's parts are placed first, so a board part may stand beside one of them.
"""
import fnmatch, json, math, os, sys

from Tools.KiCadDesignTools.core import config, uuids
from Tools.KiCadDesignTools.placement import ball_field

DATA = "place.toml"                   # the board's placement table, in the board folder
SIDES = {"east_of": "E", "west_of": "W", "north_of": "N", "south_of": "S"}   # a part placed beside another
EDGE_WIDTH = 0.1                      # Edge.Cuts line width, mm
PARK_BELOW, PARK_ROW, PARK_GAP = 12.0, 160.0, 1.0   # parked rows: start below the board, row length, gap between parts


class Plan:
    """The board's place.toml resolved: parts in placing order, outline, rule areas. Pure Python (no pcbnew), so
    the views can read it too."""

    def __init__(self, cfg, rot=None, fan=True, field=None):
        """rot: trial rotations {ref: angle}; a bare number turns the first part placed beside another. field(ref,
        rot, bottom) -> (x0, y0, x1, y1): the box of the part's pad centres relative to its position at that rotation
        and side: main passes pad_field (the board's footprints, pcbnew), views.sketch_view ball_field.file_field (the
        footprint files); needed only by a part placed with gap_from = "balls"."""
        if not cfg.datafile(DATA):
            raise config.ConfigError("%s: no %s" % (cfg.dir, DATA))
        d = cfg.placement()
        self.cfg, self.field = cfg, field
        o = d["outline"]
        self.width, self.height, self.corner_r = o["width"], o["height"], o["corner_r"]
        half = min(self.width, self.height) / 2
        if not 0 <= self.corner_r < half:
            raise config.ConfigError("%s: [outline] corner_r = %g: from 0 (square corners) to below half the shorter "
                                     "side (%g)" % (DATA, self.corner_r, half))
        self.holes = list(d.get("holes", {}).get("refs", []))
        self.bodies = {k: tuple(v) for k, v in d.get("bodies", {}).items()}
        self.margin = d.get("rule_areas", {}).get("margin", 0.0)
        self.mask_zero = tuple(d.get("pads", {}).get("mask_margin_zero", []))
        self.park_skip = tuple(d.get("park", {}).get("skip", []))
        self.beside_parts = []        # (name, table centre, rotation) of every part placed beside another, table order
        shift = {}
        for blk in d.get("shifts", {}).values():
            for ref in blk.get("refs", []):
                shift[ref] = tuple(blk["d"])
        place = {}
        unknown = sorted(set(rot) - set(d["parts"])) if isinstance(rot, dict) else []
        if unknown:
            raise config.ConfigError("--rot: %s not in [parts] of %s" % (" ".join(unknown), DATA))
        for ref, v in d["parts"].items():
            if isinstance(v, dict):   # beside another part, on one side of it, `gap` between the package bodies
                of, side = beside_of(ref, v)
                r = v["rot"]
                if isinstance(rot, dict):
                    r = rot.get(ref, r)
                elif rot is not None and not self.beside_parts:
                    r = rot
                if of not in place:
                    raise config.ConfigError("%s: %s stands beside %s, which is not listed before %s in [parts]"
                                             % (DATA, ref, of, ref))
                place[ref] = (*self.beside(place, of, side, ref, v["gap"], r, v.get("along", 0.0), gap_from(ref, v)), r)
                self.beside_parts.append((v.get("name", ref), place[ref][:2], r))
                continue
            x, y, *rest = v
            if isinstance(rot, dict) and ref in rot:
                rest[0] = rot[ref]
            if ref in shift:
                dx, dy = shift[ref]
                x, y = round(x + dx, 4), round(y + dy, 4)
            place[ref] = (x, y, *rest)
        # rule areas: the parts' table positions (before the block plan), the bodies at their rotation
        self.areas = []
        for a in d.get("rule_areas", {}).get("areas", []):
            x, y = place[a["ref"]][:2]
            self.areas.append(dict(name=a["name"], ref=a["ref"], label=a.get("label", a["ref"]), no_pour=a.get("no_pour"),
                                   centre=(x, y), size=self.size(a["ref"], place[a["ref"]][2]),
                                   margin=a.get("margin", self.margin)))
        if fan and d.get("fan", {}).get("file"):
            path = cfg.path(d["fan"]["file"])
            if os.path.isfile(path):
                for _ref, _r in json.load(open(path, encoding="utf-8")).items():
                    for _c in (_r or {}).get("caps", []):
                        place[_c["ref"]] = (_c["pos"][0], _c["pos"][1], _c["rot"] % 360, "B")
                    for _ref2, _v in (_r or {}).get("placed", {}).items():
                        place[_ref2] = tuple(_v)
        self.place = place
        # issue 76: the back-side capacitors of fan.toml [[bga.<ref>.cap]] are the fan-out's to place (its draw step):
        # not here, and a position written for one of them in place.toml is an error
        from Tools.KiCadDesignTools.planning.fanout import data as fan_data
        self.by_fanout = fan_data.cap_patterns(cfg)
        bad = sorted(r for r in d["parts"] if any(fnmatch.fnmatchcase(r, p) for p in self.by_fanout))
        if bad:
            raise config.ConfigError("%s: [parts] gives %s a position, but fan.toml [[bga.<ref>.cap]] has the fan-out place %s "
                                     "(issue 76): take %s out of [parts]" % (DATA, " ".join(bad), "it" if len(bad) == 1 else "them",
                                                                            "it" if len(bad) == 1 else "them"))
        for r in [r for r in place if any(fnmatch.fnmatchcase(r, p) for p in self.by_fanout)]:
            del place[r]                                     # (the [fan] block plan's caps of an earlier tool)

    def fanout_parts(self, refs):
        """Issue 76: of the board's parts, those the fan-out places (fan.toml [[bga.<ref>.cap]] refs)."""
        return sorted(r for r in refs if any(fnmatch.fnmatchcase(r, p) for p in self.by_fanout))

    def size(self, ref, rot):
        """The package body (w, h) of ref at rotation rot (a multiple of 90 degrees)."""
        if ref not in self.bodies:
            raise config.ConfigError("%s: no package body of %s in [bodies]" % (DATA, ref))
        if rot % 90:
            raise config.ConfigError("%s: %s at rotation %s: a part with a package body turns by a multiple of 90 degrees"
                                     % (DATA, ref, rot))
        b = self.bodies[ref]
        return b if rot % 180 == 0 else (b[1], b[0])

    def beside(self, place, of, side, ref, gap, rot, along=0.0, kind="body"):
        """Centre of ref on side E / W / N / S of part `of` (at its table position and rotation): `gap` between the
        two bodies (kind "body") or the two ball fields ("balls": the boxes of their pad centres), the centre moved
        `along` that side (0: centres level)."""
        x, y = place[of][:2]
        if kind == "body":
            ow, oh = self.size(of, place[of][2])
            w, h = self.size(ref, rot)
            if side in "EW":
                s = 1 if side == "E" else -1
                return (x + s * (ow / 2 + gap + w / 2), y + along)
            s = 1 if side == "S" else -1
            return (x + along, y + s * (oh / 2 + gap + h / 2))
        for r_, p in ((place[of][2], of), (rot, ref)):
            if r_ % 90:
                raise config.ConfigError("%s: %s at rotation %s: a part placed beside another, and its anchor, turn by a "
                                         "multiple of 90 degrees" % (DATA, p, r_))
        if self.field is None:
            raise config.ConfigError("%s: %s: gap_from = \"balls\" needs the parts' pads: Plan(..., field=) "
                                     "(place.pad_field or ball_field.file_field)" % (DATA, ref))
        a = self.field(of, place[of][2], len(place[of]) > 3 and place[of][3] == "B")
        b = self.field(ref, rot, False)
        c = {"E": (x + a[2] + gap - b[0], y + along), "W": (x + a[0] - gap - b[2], y + along),
             "S": (x + along, y + a[3] + gap - b[1]), "N": (x + along, y + a[1] - gap - b[3])}[side]
        return (round(c[0], 6), round(c[1], 6))


def beside_of(ref, v):
    """(the part ref stands beside, its side E / W / N / S) of a [parts] entry written as a table."""
    keys = [k for k in SIDES if k in v]
    if len(keys) != 1:
        raise config.ConfigError("%s: %s needs exactly one side of the part it stands beside (one of %s), got %s"
                                 % (DATA, ref, " / ".join(SIDES), " and ".join(keys) or "none"))
    return v[keys[0]], SIDES[keys[0]]


GAP_FROM = ("body", "balls")


def gap_from(ref, v):
    """What the `gap` of a part placed beside another is measured between: "body" (default) or "balls"."""
    k = v.get("gap_from", "body")
    if k not in GAP_FROM:
        raise config.ConfigError("%s: %s: gap_from = %r (one of %s)" % (DATA, ref, k, " / ".join('"%s"' % g for g in GAP_FROM)))
    return k


def pad_field(fps):
    """field(ref, rot, bottom) for Plan: the box (x0, y0, x1, y1) of the part's pad centres relative to its position
    at rotation rot on that side, mm: the centres read from the board's footprint in its own frame (turned back to the
    top side at rotation 0 in place; main sets every placed part afterwards), turned and flipped by ball_field.box,
    the same as views.sketch_view's reading of the footprint file (issue 141)."""
    import pcbnew
    from pcbnew import ToMM

    def field(ref, rot, bottom):
        fp = fps.get(ref)
        if fp is None:
            raise config.ConfigError("%s: %s is not on the board (run net2pcb first)" % (DATA, ref))
        if fp.GetLayer() == pcbnew.B_Cu:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(0)
        c = fp.GetPosition()
        pts = [(ToMM(p.GetPosition().x - c.x), ToMM(p.GetPosition().y - c.y)) for p in fp.Pads()]
        if not pts:
            raise config.ConfigError("%s: %s has no pads: gap_from = \"balls\" measures between pad centres" % (DATA, ref))
        return ball_field.box(pts, rot, bottom)
    return field


def outline(board, plan, V):
    """Edge.Cuts: four lines and, with [outline] corner_r > 0, four quarter arcs at the corners. corner_r = 0 (a
    square-cornered board) draws the four lines only: an arc of radius 0 is an invalid outline to KiCad's DRC (issue
    147, docs/tools.md K84)."""
    import pcbnew
    from pcbnew import FromMM as mm
    w, h, r = plan.width, plan.height, plan.corner_r
    n = {"seg": 0, "arc": 0}                  # uuid keys: kind + index in drawing order
    def key(kind):
        n[kind] += 1
        return "place:outline:%s:%d" % (kind, n[kind] - 1)
    def seg(p, q):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT); uuids.stamp(s, key("seg"))
        s.SetStart(V(*p)); s.SetEnd(V(*q)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(EDGE_WIDTH)); board.Add(s)
    def arc(c, a0):
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_ARC); uuids.stamp(s, key("arc"))
        pt = lambda a: (c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))
        s.SetArcGeometry(V(*pt(a0)), V(*pt(a0 + 45)), V(*pt(a0 + 90)))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(EDGE_WIDTH)); board.Add(s)
    seg((r, 0), (w - r, 0)); seg((w, r), (w, h - r)); seg((w - r, h), (r, h)); seg((0, h - r), (0, r))
    if r > 0:
        arc((r, r), 180); arc((w - r, r), 270); arc((w - r, h - r), 0); arc((r, h - r), 90)


def rule_areas(board, plan):
    import pcbnew
    from pcbnew import FromMM as mm
    OX, OY = plan.cfg.origin
    areas = [(a["name"], (a["centre"], a["size"]), pcbnew.LSET.AllCuMask(), False, a["margin"]) for a in plan.areas]
    f_cu = pcbnew.LSET(); f_cu.AddLayer(pcbnew.F_Cu)
    areas += [(a["no_pour"], (a["centre"], a["size"]), f_cu, True, a["margin"]) for a in plan.areas if a["no_pour"]]
    for name, ((cx, cy), (bw, bh)), layers, no_fill, margin in areas:
        z = pcbnew.ZONE(board); uuids.stamp(z, "place:rule_area:%s" % name)
        z.SetIsRuleArea(True); z.SetZoneName(name); z.SetLayerSet(layers)
        for f in ("SetDoNotAllowTracks", "SetDoNotAllowVias", "SetDoNotAllowPads", "SetDoNotAllowFootprints"):
            getattr(z, f)(False)
        z.SetDoNotAllowZoneFills(no_fill)
        hx, hy = bw / 2 + margin, bh / 2 + margin
        ch = pcbnew.SHAPE_LINE_CHAIN()
        for x, y in ((cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)):
            ch.Append(mm(OX + x), mm(OY + y))
        ch.SetClosed(True)
        z.Outline().AddOutline(ch)
        board.Add(z)


def park(board, fps, plan):
    """Parts without a position yet: rows below the board, left to right by reference, on the top side."""
    import pcbnew
    from pcbnew import VECTOR2I, FromMM as mm, ToMM
    OX, OY = plan.cfg.origin
    x, y, row_h = 0.0, plan.height + PARK_BELOW, 0.0
    key = lambda fp: (fp.GetReference().rstrip("0123456789"), int("".join(ch for ch in fp.GetReference() if ch.isdigit()) or 0))
    for fp in sorted(fps, key=key):
        fp.SetOrientationDegrees(0)
        bb = fp.GetBoundingBox(False)
        w, h = ToMM(bb.GetWidth()) + PARK_GAP, ToMM(bb.GetHeight()) + PARK_GAP
        if x + w > PARK_ROW:
            x, y, row_h = 0.0, y + row_h, 0.0
        c = fp.GetPosition()
        fp.SetPosition(VECTOR2I(c.x + mm(OX + x) - bb.GetLeft(), c.y + mm(OY + y) - bb.GetTop()))
        x += w; row_h = max(row_h, h)


def trial_rotations(argv):
    """--rot REF=ANGLE (repeatable) -> {ref: angle}; one bare --rot ANGLE -> the number (the first part placed beside
    another, as before parts could stand on any side)."""
    vals = [argv[i + 1] for i, a in enumerate(argv) if a == "--rot" and i + 1 < len(argv)]
    if not vals:
        return None
    pairs = [v.split("=", 1) for v in vals if "=" in v]
    bare = [v for v in vals if "=" not in v]
    if bare and (pairs or len(bare) > 1):
        raise config.ConfigError("--rot: either one bare ANGLE (the first part placed beside another) or REF=ANGLE ...")
    return int(bare[0]) if bare else {ref: int(a) for ref, a in pairs}


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    try:
        cfg = config.load(argv[0])
        rot = trial_rotations(argv)
    except config.ConfigError as e:
        print("place: %s" % e)
        return 2
    PCB = cfg.pcb
    if "--pcb" in argv:
        PCB = os.path.abspath(argv[argv.index("--pcb") + 1])
    import pcbnew
    from pcbnew import VECTOR2I, FromMM as mm
    OX, OY = cfg.origin
    V = lambda x, y: VECTOR2I(mm(OX + x), mm(OY + y))
    board = pcbnew.LoadBoard(PCB)
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    try:
        plan = Plan(cfg, rot, field=pad_field(fps))
    except config.ConfigError as e:
        print("place: %s" % e)
        return 2
    PLACE = plan.place
    missing = sorted(set(PLACE) - set(fps))
    if missing:
        sys.exit("not on the board (run net2pcb first): " + " ".join(missing))
    for ref, (x, y, rot_, *side) in PLACE.items():
        fp = fps[ref]
        if (fp.GetLayer() == pcbnew.B_Cu) != bool(side):
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(rot_)
        fp.SetPosition(V(x, y))
    for ref in plan.mask_zero:
        for pad in fps[ref].Pads():
            pad.SetLocalSolderMaskMargin(0)
    by_fanout = plan.fanout_parts(fps)                       # issue 76: left where they stand, the fan-out places them
    park(board, [fp for ref, fp in fps.items() if ref not in PLACE and ref not in by_fanout and not ref.startswith(plan.park_skip)], plan)
    # Everything that is read from the board is read above: after the first board.Remove() pcbnew's
    # collections are unusable in this process (docs/tools.md), so the old outline and rule areas are
    # listed first, removed together, and only then are the new ones added.
    names = {a["name"] for a in plan.areas} | {a["no_pour"] for a in plan.areas if a["no_pour"]}
    old = [d for d in board.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    old += [z for z in board.Zones() if z.GetIsRuleArea() and z.GetZoneName() in names]
    for item in old:
        board.Remove(item)
    outline(board, plan, V)
    rule_areas(board, plan)
    # SaveBoard also rewrites the project file next to the board (pcbnew's defaults filled in, classes reordered;
    # same rules). project.make_project is that file's source: keep its bytes.
    pro = os.path.splitext(PCB)[0] + ".kicad_pro"
    keep = open(pro, "rb").read() if os.path.isfile(pro) else None
    pcbnew.SaveBoard(PCB, board)
    if keep is not None:
        with open(pro, "wb") as f:
            f.write(keep)
    msg = "placed %d parts, parked %d; board %g x %g mm" % (len(PLACE), len(fps) - len(PLACE) - len(by_fanout), plan.width, plan.height)
    if by_fanout:                                            # issue 76
        msg += "; placed by the fan-out (由扇出摆放, fan.toml [[bga.<ref>.cap]]): %d (%s)" % (len(by_fanout), " ".join(by_fanout))
    for name, (x, y), r in plan.beside_parts:
        msg += "; %s at (%.2f, %.2f) rot %d" % (name, x, y, r)
    print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
