"""The ball field of a part placed beside another with gap_from = "balls" (issues 71, 141): the box of its pad centres
relative to its position, at a rotation and on a side, in the board's frame (mm, x right, y down). No pcbnew.

    from Tools.KiCadDesignTools.placement import ball_field
    ball_field.box(centres, rot, bottom)    # (x0, y0, x1, y1) of pad centres given in the footprint's own frame
    field = ball_field.file_field(cfg)      # field(ref, rot, bottom) for placement.place.Plan, read from the
                                            # footprint files the board names (views.sketch_view)
    ball_field.footprint_file(cfg, "LIB:NAME")   # -> (project.footprint.Footprint, where it was read)

One turn and one flip for both steps: placement.place reads a part's pad centres from the board's footprint (pcbnew,
turned back to the top side at rotation 0, which is the footprint file's own frame), views.sketch_view reads them from
the footprint file the board names; both go through box(). KiCad's convention, measured (tests/sketch_balls): a
rotation turns the footprint counter-clockwise as seen from the top (x right, y down: (x, y) -> (x cos + y sin,
-x sin + y cos)); a part on the back at rotation 0 is its top-side footprint mirrored in y (pcbnew's left-right flip is
a top-bottom flip and a turn by 180 degrees), and its rotation turns that mirrored footprint the same way.

Which footprint: the board file (<board>.kicad_pcb, text) names each part's footprint "LIB:NAME", as the sch and
pcb-update steps put it there (net2pcb). Its file, the first that exists of:
  1. <board dir>/<LIB>.pretty/<NAME>.kicad_mod (the board's own library, net2pcb's first place);
  2. when LIB is the board's library ([board] lib) and the project step has not written the file yet: a
     [[footprints.made]] table of that name (its text made by project.footprint), or a [[footprints.derived]] one
     (its stock source: a derived footprint changes pad sizes only, not where the pads are);
  3. KiCad's stock library <KiCad share>/footprints/<LIB>.pretty/<NAME>.kicad_mod.
Every pad of the file counts (as pcbnew's Pads() does on the board). A part the board does not hold, a footprint
without a library name, a file in none of these places, or one without pads is an error that names the board file or
every place looked in; the body outline never stands in for the balls.
"""
import os, re

from Tools.KiCadDesignTools.core import config, paths
from Tools.KiCadDesignTools.project import footprint

TURN = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}     # rotation -> (cos, sin), exact


def box(centres, rot, bottom):
    """(x0, y0, x1, y1): the box of pad centres (x, y) given in the footprint's own frame (top side, rotation 0, mm),
    with the part at rotation rot (a multiple of 90 degrees) on the back (bottom) or the top, relative to its
    position; rounded to the nanometre."""
    if rot % 90:
        raise config.ConfigError("rotation %s: the ball field turns by a multiple of 90 degrees" % rot)
    if not centres:
        raise config.ConfigError("no pad centres")
    c, s = TURN[int(rot) % 360]
    pts = [(x * c + y * s, -x * s + y * c) for x, y in ((x, -y if bottom else y) for x, y in centres)]
    return tuple(round(v, 6) + 0.0 for v in (min(p[0] for p in pts), min(p[1] for p in pts),
                                             max(p[0] for p in pts), max(p[1] for p in pts)))


_FP = re.compile(r'^\s*\((?:footprint|module)\s+"((?:[^"\\]|\\.)*)"', re.M)
_REF = re.compile(r'\((?:property\s+"Reference"|fp_text\s+reference)\s+"((?:[^"\\]|\\.)*)"')


def board_footprints(path):
    """{reference: "LIB:NAME"} of the footprints in a board file (text; each footprint's block runs to the next)."""
    text = open(path, encoding="utf-8").read()
    marks = list(_FP.finditer(text))
    out = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        r = _REF.search(text, m.end(), end)
        if r:
            out[r.group(1)] = m.group(1)
    return out


def footprint_file(cfg, fpid):
    """(project.footprint.Footprint, where it was read) of the footprint "LIB:NAME" (module docstring: the order)."""
    lib, sep, name = fpid.partition(":")
    if not sep or not lib or not name:
        raise config.ConfigError("footprint %r names no library (LIB:NAME): its file cannot be found" % fpid)
    tried = []
    own = os.path.join(cfg.dir, lib + ".pretty", name + ".kicad_mod")
    tried.append(own)
    if os.path.isfile(own):
        return footprint.read(own), own
    if lib == cfg.get("board.lib"):
        made = cfg.get("footprints.made", [])
        for k, e in enumerate(made if isinstance(made, list) else []):
            if isinstance(e, dict) and e.get("name") == name:
                where = "%s [[footprints.made]] %s" % (cfg.toml, name)
                return footprint.parse(footprint.make(e, None, "%s [[footprints.made]] #%d" % (cfg.toml, k + 1))[0], where), where
        tried.append("%s [[footprints.made]] (no table named %s)" % (cfg.toml, name))
        derived = [e for e in cfg.get("footprints.derived", []) if e.get("name") == name]
        for e in derived:
            src = os.path.join(paths.KICAD_FP, e["lib"] + ".pretty", e["footprint"] + ".kicad_mod")
            tried.append("%s (the stock source of [[footprints.derived]] %s)" % (src, name))
            if os.path.isfile(src):
                return footprint.read(src), src
        if not derived:
            tried.append("%s [[footprints.derived]] (no table named %s)" % (cfg.toml, name))
    stock = os.path.join(paths.KICAD_FP, lib + ".pretty", name + ".kicad_mod")
    tried.append(stock)
    if os.path.isfile(stock):
        return footprint.read(stock), stock
    raise config.ConfigError("footprint %s: no file; looked in %s" % (fpid, "; ".join(tried)))


def file_field(cfg, pcb=None):
    """field(ref, rot, bottom) for placement.place.Plan: box() of the pad centres of the footprint file the board file
    (pcb, default the folder's) names for ref. ConfigError (a placement fault, place.toml named) when the board file
    or the part is missing, the footprint names no library, its file is found nowhere or has no pads."""
    pcb = pcb or cfg.pcb
    refs, centres = {}, {}

    def field(ref, rot, bottom):
        if not refs:
            if not os.path.isfile(pcb):
                raise config.ConfigError("place.toml: %s: gap_from = \"balls\" reads the part's footprint as the board "
                                         "names it, and there is no board file %s (run the pcb-update step first)" % (ref, pcb))
            refs.update(board_footprints(pcb))
        fpid = refs.get(ref)
        if fpid is None:
            raise config.ConfigError("place.toml: %s: gap_from = \"balls\": %s is not on the board %s (run the pcb-update "
                                     "step first)" % (ref, ref, pcb))
        if fpid not in centres:
            try:
                fp, where = footprint_file(cfg, fpid)
            except config.ConfigError as e:
                raise config.ConfigError("place.toml: %s: gap_from = \"balls\": %s" % (ref, e))
            if not fp.pads:
                raise config.ConfigError("place.toml: %s: gap_from = \"balls\" measures between pad centres, and the "
                                         "footprint %s has no pads (read from %s)" % (ref, fpid, where))
            centres[fpid] = [(p.x, p.y) for p in fp.pads]
        return box(centres[fpid], rot, bottom)
    return field
