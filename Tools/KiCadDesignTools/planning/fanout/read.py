"""The fan-out's track ends for the tools that go on from them (spec #64 C, issue 75): routes files (busroute), the
fork tool (tee_plan), tables. Reads the geometry step's product fan_geom.json; pure Python.

    from Tools.KiCadDesignTools.planning.fanout import read
    fan = read.load(board_dir)                 # the board folder's fan_geom.json (or its core block's); local board mm
    fan = read.load(board_dir, board=job.board)   # ... positions in that board's frame (a busroute Board)
    fan = read.current(job.board)              # in a routes file: the fan-out of the routes file's board folder

    fan.refs                                   # the BGAs
    fan.stub("U1", "AG24")                     # one ball's track end -> Stub, or None when the ball has none
    fan.stubs("U1", side="W", layer="L1", group="byte0", nets=["DDR_DQ*"], pair="DDR_CLK")
                                               # the track ends that match, ordered by layer, side (N, E, S, W) and
                                               # along the side LEFT to RIGHT seen going out (busroute's lane order)
    fan.net("U1", "DDR_DQ3")                   # the track ends of one net ([Stub]; several balls of a supply)
    fan.lead("U1", "AG24")                     # the ball's copper as busroute route pieces, pad to track end:
                                               #   [("L1", ["U1.AG24", (x, y), ...])]                 from the pad
                                               #   [("L1", ["U1.AG24", via]), ("via", via, (d, h)), ("L4", [via, ...])]
                                               # a routes file that owns the net starts its route with them
    fan.track("U1", "AG24")                    # the same as drawn: [(layer, [points], [width per segment])]
    fan.vias("U1")                             # [{"pos", "net", "balls", "role", "size", "drill"}]

Stub: ref, ball, net, layer, side ("N" is the board's -y), pos (the end point, `stub` outside the BGA's rule area),
dir (unit vector going out), width (of the last piece), index / of (its place among the ends of that side and layer,
0 = leftmost going out), group (the line group of fan.toml), pair (the pair's base name), kind ("signal" | "track").

Coordinates: the product is relative to each BGA's centre and records that centre in local board mm, or in the
block's coordinates for a BGA that is a part of the core block (core/place.toml [parts]) and for any BGA of a product
in core/ (issues 71, 156; the block stands at board.toml [core] origin, core.config `cfg.part_frame`): a trial
product written outside core/ reads like the block's own. `load` gives positions in local board mm, or, with
`board`, in that busroute Board's frame (its origin: a routes file of the core block reads the board in the block's
coordinates, and gets the track ends in them). With `board` each BGA must stand on it where the data put it: its
ball array of the product's pitch and size, centred on that point (to 0.0001 mm), else ReadError (run the placement
again, or the fan-out). The product is never edited by hand; this module only reads it.
"""
import fnmatch, json, os

from Tools.KiCadDesignTools.core import config

TOL = 1e-4                  # mm: a BGA's centre on the board against the one the data give

SIDES = ("N", "E", "S", "W")
DIRS = {"N": (0.0, -1.0), "E": (1.0, 0.0), "S": (0.0, 1.0), "W": (-1.0, 0.0)}


class ReadError(ValueError):
    pass


class Stub:
    __slots__ = ("ref", "ball", "net", "layer", "side", "pos", "dir", "width", "index", "of", "group", "pair", "kind")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw[k])

    def __repr__(self):
        return "Stub(%s.%s %s %s %s @ (%.4f, %.4f))" % (self.ref, self.ball, self.net, self.layer, self.side, self.pos[0], self.pos[1])


def board_centre(board, ref):
    """The centre of a ball array on a board (a busroute Board): the middle of its outermost rows and columns."""
    pads = board.by_ref.get(ref)
    if not pads:
        raise ReadError("no part %s on the board" % ref)
    xs, ys = [p.pos[0] for p in pads], [p.pos[1] for p in pads]
    return (round((min(xs) + max(xs)) / 2, 6), round((min(ys) + max(ys)) / 2, 6))


class Fan:
    def __init__(self, prod, board=None, path=None, offset=(0.0, 0.0)):
        """offset: where the (0, 0) of the product's frame stands in the frame the positions are given in; one for
        every BGA, or {ref: offset} (issue 156: a part of the core block is recorded in the block's coordinates)."""
        if prod.get("tool") != "planning.fanout.geometry":
            raise ReadError("%s is not a product of planning.fanout.geometry" % (path or "the file"))
        self.path, self.prod = path, prod
        self.refs = list(prod["bga"])
        self.centre = {}
        for ref, D in prod["bga"].items():
            off = offset.get(ref, (0.0, 0.0)) if isinstance(offset, dict) else offset
            c = (round(D["centre"][0] + off[0], 6), round(D["centre"][1] + off[1], 6))
            if board is not None:
                on = board_centre(board, ref)
                pads = board.by_ref[ref]
                span = (round(max(p.pos[0] for p in pads) - min(p.pos[0] for p in pads), 4),
                        round(max(p.pos[1] for p in pads) - min(p.pos[1] for p in pads), 4))
                want = (round((D["cols"] - 1) * D["pitch"], 4), round((D["rows"] - 1) * D["pitch"], 4))
                if span != want:
                    raise ReadError("%s on the board spans %s mm, the fan-out was made for %s: run assign and geometry again" % (ref, span, want))
                if abs(on[0] - c[0]) > TOL or abs(on[1] - c[1]) > TOL:
                    raise ReadError("%s stands centred at (%.4f, %.4f) on the board, the fan-out's data put its centre at "
                                    "(%.4f, %.4f) (this board's frame): run the placement again, or the fan-out (bga_dump, "
                                    "assign, geometry)" % (ref, on[0], on[1], c[0], c[1]))
            self.centre[ref] = c
        self._tracks = {ref: {} for ref in self.refs}
        for ref, D in prod["bga"].items():
            for t in D["tracks"]:
                self._tracks[ref].setdefault(t["ball"], []).append(t)

    def _bga(self, ref):
        if ref not in self.prod["bga"]:
            raise ReadError("no BGA %s in the fan-out (%s)" % (ref, ", ".join(self.refs)))
        return self.prod["bga"][ref]

    def at(self, ref, p):
        c = self.centre[ref]
        return (round(c[0] + p[0], 4), round(c[1] + p[1], 4))

    def _stub(self, ref, ball, s):
        return Stub(ref=ref, ball=ball, net=s["net"], layer=s["layer"], side=s["side"], pos=self.at(ref, s["pos"]), dir=DIRS[s["side"]],
                    width=s["width"], index=s["index"], of=s["of"], group=s["group"], pair=s["pair"], kind=s["kind"])

    def stub(self, ref, ball):
        s = self._bga(ref)["stubs"].get(ball)
        return self._stub(ref, ball, s) if s else None

    def stubs(self, ref, side=None, layer=None, group=None, nets=None, pair=None):
        D = self._bga(ref)
        out = []
        for ball, s in D["stubs"].items():
            if (side and s["side"] != side) or (layer and s["layer"] != layer) or (group and s["group"] != group) \
                    or (pair and s["pair"] != pair) or (nets and not any(fnmatch.fnmatchcase(s["net"] or "", n) for n in nets)):
                continue
            out.append(self._stub(ref, ball, s))
        return sorted(out, key=lambda x: (x.layer, SIDES.index(x.side), x.index))

    def net(self, ref, net):
        return [s for s in self.stubs(ref) if s.net == net]

    def vias(self, ref):
        return [dict(v, pos=self.at(ref, v["pos"])) for v in self._bga(ref)["vias"]]

    def track(self, ref, ball):
        """[(layer, [points], [width per segment])] of the ball's dog-bone and lead, as drawn (pad or via first)."""
        ts = [t for t in self._tracks[ref].get(ball, []) if t["role"] in ("bone", "lead")]
        return [(t["layer"], [self.at(ref, p) for p in t["pts"]], list(t["w"])) for t in sorted(ts, key=lambda t: t["role"] != "bone")]

    def lead(self, ref, ball):
        """The ball's copper as busroute route pieces from its pad to its track end (routes.py's format; widths and
        via sizes are busroute's own: the rule area's inside it)."""
        D = self._bga(ref)
        if ball not in D["stubs"]:
            raise ReadError("%s.%s has no track end in the fan-out" % (ref, ball))
        ts = {t["role"]: t for t in self._tracks[ref].get(ball, []) if t["role"] in ("bone", "lead")}
        lead = ts["lead"]
        pts = [self.at(ref, p) for p in lead["pts"]]
        pad = "%s.%s" % (ref, ball)
        if "bone" not in ts:
            return [(lead["layer"], [pad] + pts[1:])]
        via = next(v for v in D["vias"] if ball in v["balls"])
        vp = self.at(ref, via["pos"])
        return [(ts["bone"]["layer"], [pad, vp]), ("via", vp, (via["size"], via["drill"])), (lead["layer"], [vp] + pts[1:])]


def load(board_dir, board=None, geom=None):
    """The fan-out of a board folder (its fan_geom.json or its core block's, or `geom`); board_dir may be the core
    block's folder too (a routes file's own folder)."""
    try:
        cfg = config.find(os.path.join(board_dir, "fan_geom.json"))
        path = geom or (cfg.data_path("fan_geom.json") if cfg else None) or os.path.join(board_dir, "fan_geom.json")
    except config.ConfigError as e:
        raise ReadError(str(e))
    try:
        prod = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        raise ReadError("no %s (planning.fanout.geometry writes it)" % path)
    off = {}
    for ref in (prod.get("bga") or {}):
        try:
            o = cfg.part_frame(ref, path) if cfg else (0.0, 0.0)     # the product's frame of this BGA in local board mm
        except config.ConfigError as e:
            raise ReadError(str(e))
        if cfg is not None and board is not None:               # local board mm -> the board's frame
            o = (o[0] + cfg.origin[0] - board.origin[0], o[1] + cfg.origin[1] - board.origin[1])
        off[ref] = o
    return Fan(prod, board, path, off)


def current(board=None):
    """In a routes file: the fan-out of the board folder (or core block) that holds the routes file busroute is
    building."""
    from Tools.KiCadDesignTools.routing.busroute import job
    if not job.ROUTES_FILE:
        raise ReadError("no routes file is being built (busroute.job.load sets it): use read.load(<board dir>)")
    return load(os.path.dirname(job.ROUTES_FILE), board)
