"""BGA fan-out check (spec #64 C, issue 73): reads the board, independent of the solver. Does the fan-out of each BGA
hold, how many tracks leave on each layer, how many vias, where are the shared vias.

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.planning.fanout.check <board dir> [board] [--fan FILE]
                                                                         [--assign FILE] [--json OUT] [--txt OUT]

<board>: the board file checked (default the board folder's own); the report goes to stdout (and --txt), the numbers
to --json. The route step of the build runs it when the board folder has a fan.toml.

Which parts: every [bga.<ref>] of the board folder's fan.toml (the file the assignment step reads, format in data.py).
The balls' kinds as there: a ball on board.toml [power] ground or a [power] nets pattern is a plane ball, unless a
fan.toml [[bga.<ref>.track]] names its net (a supply that leaves as tracks, judged like a signal); every other ball
with a net is a signal ball. The allowed layers and sides, pins and line groups of fan.toml are the assignment's
choices and are not judged here. The BGA's rule area: the named rule area of the board (one of those the rule file
names) whose rectangle holds every ball centre, the smallest when several.
Values: track width, clearance, via and hole to copper inside the rule area from the board folder's rule files,
those of the BGA's own rule area (core.config rules().area(name), issue 130; as for the assignment step);
pads and vias by their real size on the board. Differential pairs: board.toml [[pairs.group]] (nets <base>_P /
<base>_N), the board's one pair declaration (rules.len_rules reads it too); a pair counts here when both of its nets
are on balls of the BGA.

Failures (each listed with its place; exit 1 when there is one):
  no_exit     a signal ball (or a supply that leaves as tracks) whose copper has no track end outside the rule area
  no_via      a plane ball (ground, supply) whose own copper reaches no via: from its pad along tracks to the first
              via or pad (another pad ends the way: a top-layer tie to the next ball is not a via, and neither is
              the next ball's dog-bone, which starts where the tie ends, inside that pad; since issue 75, whose
              geometry draws such ties); a via in the pad counts
  pair        a declared pair whose balls leave the rule area on different layers or by different sides; since issue
              160 also, on one layer: its two track ends (where each track crosses the rule area's edge, its outer end)
              more than PAIR_TOL = 1.05 times the pair's pitch (the rule area's track + clearance) apart, another
              net's track or via between the two ends (or between the two points where they cross the edge), a track
              that runs alone (from its pad or via to where the two stay within BEND_TOL pitches to the end,
              geometry.lone) longer than fan.toml [pairs] uncoupled, and a pair the assignment (fan_assign.json, when
              there) left as two tracks, with its reason; per pair the report lists the ends' distance, what lies
              between, the lone lengths and where they join
  capacity    a strip of the ball field with more tracks through it than it has room for: on the pad layer between two
              neighbouring ball positions, on the other signal layers between two neighbouring via sites (the cell
              centres); the room is data.strip_cap with the rule's track width and clearance beside the obstacles that
              are there (the pads; the vias found on the sites, by their own size and hole), as the assignment step
              counts it
  hole_track  a via in the rule area whose hole edge is closer to a track of another net (any layer) than the rule's
              hole to copper
  corner      (issue 167) two tracks of one plane net (ground, supply: its ties and dog-bones) in the rule area, on one
              layer, that cross or meet at 90 degrees or less at a point outside every pad and via of their net (two ties through one empty via site, #68 of
              the RK3568 board; DRC's track_angle); a tie meeting a dog-bone inside a pad, or a shared via's dog-bones
              at its centre (the exception below), is not such a point
  steps       (issue 177) a ball's track (a signal, or a supply that leaves as tracks) whose width changes more than
              once on its way from its pad (pad layer) or its own via to where it leaves the rule area: the segments of
              its net on that layer chained end to end from the pad or via to the one that crosses the rule area's edge
              (a track that branches or does not get out is not judged here); per layer and kind of track (single
              signal, pair, [[track]] supply) the tracks, their changes, the most on one and the shortest run of one
              width on a track that changes are listed ("practice.steps"; analysis.compare_runs counts more changes
              as worse). Issue 181: a track of a declared pair fails on any change (a pair keeps one width inside
              the rule area); per pair the widths of its two tracks are listed (pair_ends "widths")
  exception   a KiCad group named fanout_shared_via* (planning.fanout.draw's, issue 128) in the rule area that is not
              exactly the dog-bones of one shared via: only tracks, at least two, all of the via's net, each from the
              via's centre to the pad of a ball that shares it. The rule file's corner_shared_via lets two tracks of
              such groups meet at 90 degrees; a group anywhere else would hide a real corner from DRC. Issue 179: a
              group fanout_lattice* (planning.fanout.draw's, the pad-layer copper of a mesh = "lattice" net; the
              rule file's corner_lattice lets two of its tracks meet down to 44 degrees) in the rule area that holds
              anything but tracks of a lattice net of the BGA on the pad layer, or a track end that is not on a node of
              the lattice (a ball position or a via site); a shared via of a lattice net counts as grouped when its
              dog-bones are in such a group
Issue 153, only for a BGA whose fan.toml uses it (the kinds below and their report lines appear only then):
  no_via      a ball of a [[bga.<ref>.plane]] net counts when its own copper reaches a via, or reaches the pad of
              another ball of its net (a tie, either way round) that does so within the entry's `reach` steps; listed
              with the steps it needs (none: no way at all)
  own_via     (issue 267, for the nets of [[plane]] and [[track]] entries) a net with fewer balls with a via of their own
              than its own_via / ratio asks. A ball has a via of its own when it can be matched to a via that carries
              its assigned dog-bone and is credited to no other ball (two balls on one via count once; a part's more
              via and a fill via never count). With the assignment (fan_assign.json): the via at the ball's assigned
              site that its own copper reaches, each credited to the first of its balls; without it, the copper alone
              (the vias its own copper reaches, one via to one ball, the most balls; fill and part vias not told apart),
              the report saying which. Each ball without one: why, its shortest way on the pad layer to a via of the
              net (through pads too), the balls passed, the length ("own_via" in the --json)
  per_via     a via of such a net that more balls' own copper reaches than per_via
  via_only    a ball of [[bga.<ref>.via_only]] whose own copper reaches no via
  reserve     another net's via on a site the plan reserved: a via of another net that meets a [[bga.<ref>.reserve]]
              rectangle (its diameter plus the clearance; the plan's corridor sites for a supply's way out, issue 204,
              or a rectangle written by hand; issue 278: the fill refuses such a site, reason `reserve`)
  plan_only   unconnected = "low" (issue 234: the plan-only balls, no net, never drawn): the board against the
              plan-only balls of the assignment (fan_assign.json next to
              the products, or --assign FILE; nothing of them is on the board): a via of the board on a plan-only ball's
              via site or on a site its pad-layer path passes, a strip whose tracks and plan-only balls together are
              more than its room (the plan-only balls' vias counted as obstacles)
  plan        (issue 173, with plan_only) the plan against the copper on the board, by the rules: a planned via (the
              rule area's via and hole at its site) nearer to a track of any layer or to a via than the clearance
              (pad) or the hole to copper (hole); a planned path (pad layer: from the pad through its nodes, and the
              dog-bone to its planned via; other layers: from the planned via) taken as a track of the narrow width on
              its centre line, nearer than the clearance to a track of a plane net (ties, dog-bones, links: copper the
              strips' count does not see) or to a via off the via sites. A via on the planned site is `plan_only`'s
  lattice     (issue 179, a BGA with a [[plane]] entry mesh = "lattice") a pad-layer track of such a net in the rule
              area from the pad of a ball of the net to the pad of its orthogonal neighbour of the net (straight, one
              pitch), or a track end of it on no pad and no via of the net that meets no other track of it (a loose
              end). For such a net a ball's own copper also ends where two of its tracks meet outside the pads and vias
              (the lattice's nodes: what lies beyond is the lattice's, no ball's dog-bone; issue 264: but a ball whose
              via the assignment (fan_assign.json, read for a lattice net) put on an empty position or a corridor
              midpoint goes on at its corner site along the track from there to that via: its bent dog-bone), and `corner` leaves out the
              lattice's nodes (its crossings and turns at the sites and positions; DRC's corner_angle still reports them)
Issue 76, only for a BGA with [[bga.<ref>.cap]] entries:
  caps        a capacitor of the entries standing on the side opposite the balls inside the rule area: a pad not
              joined to a via of its net (the via's centre in the pad, its copper over the pad, or a track of its net
              from the pad to the via), another net's track on that layer through its courtyard or via with its centre
              in it, a pad nearer than the clearance to another net's track on that layer or via, two courtyards that
              overlap. The capacitors' stubs are left out of the strips' count (capacity). "caps" and practice.caps
              (placed, in_rings, in / touch / stub per pad; compare_runs: fewer placed or more in the rings is worse);
              [reference.<ref>] caps compares placed, in_pad, touch, stub.
Issue 187, only for a BGA with a [[plane]] entry with `fill` (the assignment, fan_assign.json, is then read):
  fill        each via the assignment filled in ("fill") is on the board at its site, keeps the clearance and the hole
              to copper from every other net's track, via and pad, stands on no plan-only ball's planned via site or
              pad-layer path node and in no part's courtyard (the BGA's aside) unless on a pad of that part of its net
              (fill_item); a via of such a net on a via site neither the assignment nor its fill holds is a leftover of
              an earlier draw ("stale"). per_via never counts a filled via. practice.fill (filled vias, on the board) and
              per such net practice.planes.<net>.blocks / block_centres (2 x 2 blocks of its balls, those with a via of
              it at the centre; also for a net whose [reference.<ref>.planes.<net>] gives block_centres); compare_runs:
              fewer block centres is worse.
Issue 223, only for a BGA with a pad block: `pad_block` also reads the zones the draw step wrote (fanout-pad:<net>,
not the cuts): two zones of one net and layer that overlap or touch fail (they should have been one polygon), and a net
in more zones than its vias inside them make groups (two vias within check.PAD_GROUP = 3 pitches, Chebyshev, one group)
fails (a piece more than it needs, K273); "pad_zones" per layer and net: pieces, groups, area (a report line).
Issue 196, only for a BGA with a [[block]] that has `neck`:
  neck        a supply whose block (its region on the block's layer, planning.fanout.neck) leaves one of its vias in
              the rule area without a way to the field's edge at least `neck` wide, the other nets' vias on the board
              holed out at their own size (pad + clearance or hole + hole to copper) and the plan-only balls' planned
              vias at the rule area's; one failure per supply (least width, which via, where, between what); "power"
              lists every supply (a report line each).
  plan_only   also a plan-only ball the assignment left without a way out (user 2026-12-07: plan-only balls count like
              signals).
Issue 310, only for a BGA whose assignment (fan_assign.json) was made from a saved stage (assign --from; its "resumed"):
  resumed     that alone: such a product is for trials, a formal result is a whole run. The report's last lines say
              apart whether anything else fails.
Issue 178, only for a BGA with a [[track]] wide = "unit" entry: `steps` lets such a track with exit_width change its
width twice when the second change is wider and lies outside the via field (beyond the outermost via sites: its exit
widening); listed, not judged ("practice.small"): per net and in all the length of its tracks on the entry's layers
inside the ball field by width and layer, the share below the entry's width ("below"; compare_runs: larger is worse)
and at it or wider, the widths where its tracks cross the rule area's edge (the median in all), and with the
assignment (fan_assign.json) how many balls it left narrow ("thin"; compare_runs: more is worse); [reference.<ref>]
small (in_field: the share at the width; exit: the exit median) beside it.
Issue 188, only with [solve] small_first: `steps` lets a small supply of that level change its width twice when each
change is wider and the second lies within its entry's exit_from pitches of the ball field's edge (or outside it: its
thin start, its class width, its exit widening); with small_first = "must" a small supply's track may change its
width any number of times (the geometry's post-pass widen_small widens each piece as far as the copper beside it
allows); listed, not judged ("practice.small_first"): the length of their
tracks inside the ball field per width class (< 0.12, 0.12-0.2, 0.2-0.3, 0.3-0.5, > 0.5) and its share, the share at
0.2 or wider ("at_02"; compare_runs: smaller is worse; the share below 0.12 larger is worse), the pieces crossing the
field's edge and those at least 0.4 wide ("edge04"; compare_runs: fewer is worse); [reference.<ref>] small = {share,
edge04} beside them.
Issue 226, listed, not judged ("corridors", for a BGA whose footprint has corridors, data.find_corridors): per corridor
the vias in its zone by row (one flank row of via sites, the line, the other flank row), and per signal layer the room
straight along it summed over its positions and the nets that use it (corridors_item; the measurement of issue 226).
Issue 179, listed, not judged: per plane net "on_lattice" (the share of its pad-layer copper in the ball field on the
45 degree lines through the ball centres), "ortho" (orthogonal ball-to-ball tracks), "thin_mm" (narrower than `tie`)
in "practice.planes" (geometry.plane_stats, the official boards' measure); fan.toml [reference.<ref>.planes.<net>]
takes them too; compare_runs: a smaller share on the lattice and more pieces are worse.
Issue 161, listed, not judged ("practice" in the --json): the vias on the outermost row of via sites, ring 1's slots
with a via in front of them, the signal balls per ring that leave on the pad layer straight from their pad, each plane
net's vias in the rule area and its balls' pieces on the pad layer (largest piece), the least gap between a signal
track and another net's track on one layer and the share of the signal tracks' length at the clearance; with fan.toml
[reference.<ref>] the same numbers of a reference board beside them, the ones that differ much marked (no failure).
Issue 175, with fan.toml [geometry] space: per layer the share of the signal tracks' length below space, all and
inside the ball field ("practice.space.layers.<layer>.below_space", "below_space_field"; analysis.compare_runs counts
a larger one as worse).
A pair's pitch is the BGA's (data.py pair_gap: track + gap, else track + clearance).
Listed, not judged: the shared vias (one via that the own copper of two or more balls reaches) with their positions,
how many of them have their dog-bones grouped and which do not (DRC reports their corner, docs/tools.md K68),
the vias in the ball field that stand off the via sites (not counted as obstacles), strips at their capacity.
Counts: balls by kind, signal balls out, per layer (a ball counts on every layer it leaves the rule area on), vias in
the rule area. Positions in local mm (board.toml [board] origin); ball names as on the footprint.

Connectivity is read from the copper in the file: a track end on another track of the net (at its end or along it),
inside a via (within its radius), inside a pad (on the pad's layer); a via whose centre lies inside a pad. Zones are
not read: copper that connects only through a pour does not count.
Exit code: 0 the fan-out holds, 1 failures, 2 data the check cannot work with (no fan.toml, no rule area round a BGA,
a [[pairs.group]] pattern that finds one net of a pair).
"""
import argparse, collections, heapq, json, math, os, sys, tomllib

from Tools.KiCadDesignTools.core import config
from Tools.KiCadDesignTools.planning.fanout import data
from Tools.KiCadDesignTools.planning.fanout.draw import LATTICE, SHARED

EPS = 1e-4            # mm: contact of copper items, a point on a rectangle's edge
TOUCH = 1e-3          # mm: a track end on another track
CELL = 0.5            # mm: the buckets of the spatial index
KINDS = ("no_exit", "no_via", "pair", "capacity", "hole_track", "exception", "corner", "steps")
WTOL = 1e-6           # mm: two track widths that differ by no more are one width (issue 177)
MORE = ("own_via", "per_via", "via_only", "reserve", "plan_only", "plan", "lattice", "caps", "fill", "neck", "pad_block",
        "courtyard", "resumed")     # issue 153: only for a BGA that uses them (issue 229: courtyard, with [caps]
                                    # part_gap; issue 310: resumed, a product made from a saved stage)
TITLE = {"no_exit": "信号球没有线头到规则区外", "no_via": "电源或地的球没接过孔", "pair": "差分对不同层或不同出",
         "capacity": "通道占用超容量", "hole_track": "孔到线不足", "exception": "夹角例外的组不是共用过孔的狗骨",
         "corner": "同网络的线交叉或成 90° 以内的角（焊盘和过孔外）", "steps": "一根线的线宽变了不止一次",
         "own_via": "有自己过孔的球不够（球能配到一个带着它被分配的狗骨、且不记给别的球的过孔；两球同孔只算一个，器件的多出孔和补的孔不算）", "per_via": "一个过孔接的球超过 per_via", "via_only": "只要过孔的球没接过孔",
         "reserve": "规划留给某网络的位（[[reserve]] 矩形）上有别的网络的过孔", "plan_only": "只规划的球和板上的铜冲突",
         "plan": "只规划的球的计划的过孔位或路径旁有别的网络的铜（按规则间距）",
         "lattice": "格网（mesh = \"lattice\"）的网络有正交的球到球线或断头",
         "caps": "背面电容：焊盘没接过孔、外框里有别的网络的线或过孔、离别的铜太近或外框相交",
         "pad_block": "垫块里有别的网络的线或焊盘（issue 196 第 2 部分及后续）",
         "fill": "补的过孔：板上没有、离别的网络的铜太近、在只规划的球的计划上、在器件外框里，或板上留着不是这次分配的过孔",
         "neck": "电源块里有过孔到球区边的最宽通路不到 neck，或块里有别的网络的线",
         "courtyard": "背面器件：两个外框（封装的 courtyard）重叠或相接，或两颗的焊盘近于 part_gap（共用过孔的同网络焊盘除外）",
         "resumed": "从存下的阶段续跑的结果（assign --from），只供试验：正式结果要整趟跑"}


# ---------------------------------------------------------------------------------------------------- geometry
def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def in_poly(p, poly):
    x, y = p
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def in_pad(p, pad):
    if pad.shape == "circle":
        return math.hypot(p[0] - pad.pos[0], p[1] - pad.pos[1]) <= pad.r + EPS
    if pad.poly:
        return in_poly(p, pad.poly) or min(seg_dist(p, a, b) for a, b in zip(pad.poly, pad.poly[1:] + pad.poly[:1])) <= EPS
    x0, y0, x1, y1 = pad.box
    return x0 - EPS <= p[0] <= x1 + EPS and y0 - EPS <= p[1] <= y1 + EPS


def outside(p, rect):
    return p[0] < rect[0] - EPS or p[0] > rect[2] + EPS or p[1] < rect[1] - EPS or p[1] > rect[3] + EPS


def exit_side(a, b, rect):
    """The side of the rectangle (N = -y, E, S, W) a segment from a (inside) to b (outside) leaves by."""
    x0, y0, x1, y1 = rect
    best = None
    for side, k, lim in (("W", 0, x0), ("E", 0, x1), ("N", 1, y0), ("S", 1, y1)):
        d = b[k] - a[k]
        if (side in ("W", "N") and d < 0) or (side in ("E", "S") and d > 0):
            t = (lim - a[k]) / d
            if 0.0 <= t and (best is None or t < best[0]):
                best = (t, side)
    return best[1] if best else None


def crosses(p, q, a, b, inner=0.0):
    """Does segment p-q cross the gate a-b inside it (its two ends, the obstacles, left out)? Half-open on the
    segment's side, so that a track bending on the gate line counts once. Issue 222, inner: mm of each end left out
    too (the obstacle's own copper: a lead that starts off its pad's centre, inside the pad, is in no strip)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    sp = dx * (p[1] - a[1]) - dy * (p[0] - a[0])
    sq = dx * (q[1] - a[1]) - dy * (q[0] - a[0])
    sp = 0.0 if abs(sp) < 1e-9 else sp
    sq = 0.0 if abs(sq) < 1e-9 else sq
    if not ((sp < 0 <= sq) or (sq < 0 <= sp)):
        return False
    t = sp / (sp - sq)
    x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
    u = ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy)
    e = 1e-6 + inner / math.sqrt(dx * dx + dy * dy)
    return e < u < 1 - e


class Grid:
    """Items by the CELL buckets their box touches."""

    def __init__(self):
        self.cells = collections.defaultdict(list)

    def add(self, item, box):
        for i in range(int(math.floor(box[0] / CELL)), int(math.floor(box[2] / CELL)) + 1):
            for j in range(int(math.floor(box[1] / CELL)), int(math.floor(box[3] / CELL)) + 1):
                self.cells[i, j].append(item)

    def near(self, box):
        seen = set()
        for i in range(int(math.floor(box[0] / CELL)), int(math.floor(box[2] / CELL)) + 1):
            for j in range(int(math.floor(box[1] / CELL)), int(math.floor(box[3] / CELL)) + 1):
                for it in self.cells.get((i, j), ()):
                    if it not in seen:
                        seen.add(it)
                        yield it


def _box(a, b, g=0.0):
    return (min(a[0], b[0]) - g, min(a[1], b[1]) - g, max(a[0], b[0]) + g, max(a[1], b[1]) + g)


# ---------------------------------------------------------------------------------------------------- copper
class Copper:
    """The board's copper as a graph per net: tracks ("s", k), vias ("v", k), pads ("p", k)."""

    def __init__(self, board):
        self.board = board
        self.segs = [(n, lay, a, c, w) for n, lay, a, c, w, _arc in board.tracks]
        self.vias = list(board.vias)                                     # (net, pos, diameter, drill)
        self.pads = board.all_pads()
        self.pad_key = {id(p): k for k, p in enumerate(self.pads)}
        self.by_net = collections.defaultdict(lambda: {"s": [], "v": [], "p": []})
        for k, s in enumerate(self.segs):
            self.by_net[s[0]]["s"].append(k)
        for k, v in enumerate(self.vias):
            self.by_net[v[0]]["v"].append(k)
        for k, p in enumerate(self.pads):
            if p.net:
                self.by_net[p.net]["p"].append(k)
        self._adj, self._joint = {}, {}

    def adj(self, net):
        if net in self._adj:
            return self._adj[net]
        it = self.by_net[net]
        g = Grid()
        for k in it["s"]:
            _, _, a, c, _ = self.segs[k]
            g.add(("s", k), _box(a, c, TOUCH))
        for k in it["v"]:
            _, p, d, _ = self.vias[k]
            g.add(("v", k), _box(p, p, d / 2))
        for k in it["p"]:
            g.add(("p", k), self.pads[k].box)
        A = collections.defaultdict(set)
        J = self._joint.setdefault(net, {})                      # where a track end meets another track or a via

        def link(x, y, at=None):
            A[x].add(y)
            A[y].add(x)
            if at is not None:
                J[x, y] = J[y, x] = at
        for k in it["s"]:
            _, lay, a, c, _ = self.segs[k]
            for e in (a, c):
                for o in g.near(_box(e, e, TOUCH)):
                    if o == ("s", k):
                        continue
                    if o[0] == "s":
                        s2 = self.segs[o[1]]
                        if s2[1] == lay and seg_dist(e, s2[2], s2[3]) <= TOUCH:
                            link(("s", k), o, e)
                    elif o[0] == "v":
                        _, p, d, _ = self.vias[o[1]]
                        if math.hypot(e[0] - p[0], e[1] - p[1]) <= d / 2 + EPS:
                            link(("s", k), o, e)
                    else:
                        pad = self.pads[o[1]]
                        if (pad.layers is None or lay in pad.layers) and in_pad(e, pad):
                            link(("s", k), o)
        for k in it["v"]:
            p = self.vias[k][1]
            for o in g.near(_box(p, p, EPS)):
                if o[0] == "p" and in_pad(p, self.pads[o[1]]):
                    link(("v", k), o)
        self._adj[net] = A
        return A

    def own(self, net, start, lattice=False, bend=None):
        """A pad's own copper: from the pad along tracks to the first via or pad. Another pad of the net ends the way,
        also where the track that arrives there (a tie between two balls) meets the next track or a via inside that
        pad: what lies beyond is the other pad's copper. Issue 179, lattice: a net of a [[plane]] entry with mesh =
        "lattice", whose tracks meet at the empty sites and positions of the ball field: two tracks meeting anywhere end
        the way too (what lies beyond is the lattice's, no pad's own copper). Issue 264: bend = (the ball's corner
        sites, its via) for a ball whose via the assignment put off the corner sites (an empty position, a corridor
        midpoint): its dog-bone bends at one of those corners, and the way goes on there along the track that runs
        from that corner to the via (only that one)."""
        A = self.adj(net)
        J = self._joint.get(net, {})
        others = [self.pads[k] for k in self.by_net[net]["p"] if ("p", k) != start]
        # issue 171: a via ends the way too where two tracks meet on it (a link of issue 169 from via to via): what
        # lies beyond is that via's copper, not the pad's
        vias = [self.vias[k] for k in self.by_net[net]["v"]]
        on_via = lambda at: any(math.hypot(at[0] - p[0], at[1] - p[1]) <= d / 2 + EPS for _, p, d, _h in vias)
        seen, todo = {start}, [start]
        while todo:
            x = todo.pop()
            if x != start and x[0] != "s":
                continue
            for y in A.get(x, ()):
                if y in seen:
                    continue
                at = J.get((x, y))
                # issue 76: only a pad on the track's own layer ends the way (a back-side capacitor's pad round a via of
                # the net is no end of a ball's dog-bone on the pad layer: K158)
                lay = self.segs[x[1]][1] if x[0] == "s" else None
                if at is not None and any(in_pad(at, q) for q in others if abs(q.pos[0] - at[0]) <= q.r + 1 and abs(q.pos[1] - at[1]) <= q.r + 1
                                          and (q.layers is None or lay is None or lay in q.layers)):
                    continue
                if at is not None and x[0] == "s" and y[0] == "s" and (lattice or on_via(at)) and not (bend and self._bent(at, y, bend)):
                    continue
                seen.add(y)
                todo.append(y)
        return seen

    def _bent(self, at, y, bend):
        """Issue 264: `at` is one of the ball's corner sites and track y runs from there to the ball's via."""
        corners, via = bend
        if not any(math.hypot(at[0] - c[0], at[1] - c[1]) <= TOUCH for c in corners):
            return False
        a, c = self.segs[y[1]][2], self.segs[y[1]][3]
        far = c if math.hypot(a[0] - at[0], a[1] - at[1]) <= math.hypot(c[0] - at[0], c[1] - at[1]) else a
        return math.hypot(far[0] - via[0], far[1] - via[1]) <= TOUCH

    def reach(self, net, start, through):
        """The items reached from `start`; `through(item)` says whether the way goes on past an item (the start
        always does)."""
        A = self.adj(net)
        seen, todo = {start}, [start]
        while todo:
            x = todo.pop()
            if x != start and not through(x):
                continue
            for y in A.get(x, ()):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen


# ---------------------------------------------------------------------------------------------------- loading
def load(board_dir, board_path=None, fan=None):
    """-> (cfg, the problem with the board's own geometry, the board snapshot, the rule values, the pair bases)."""
    from Tools.KiCadDesignTools.routing.busroute.board import Board
    from Tools.KiCadDesignTools.rules import len_rules
    try:
        cfg = config.load(board_dir)
        fan_path = fan or cfg.data_path("fan.toml") or os.path.join(cfg.dir, "fan.toml")   # or the core block's (issue 71)
    except config.ConfigError as e:
        raise data.FanError(str(e))
    if not os.path.isfile(fan_path):
        raise data.FanError("no %s: the check reads the BGAs of fan.toml [bga.<ref>]" % fan_path)
    board_path = board_path or cfg.pcb
    if not os.path.isfile(board_path):
        raise data.FanError("no board %s" % board_path)
    b = Board(board_path, cfg.origin)
    pr = cfg.rules()
    try:
        with open(fan_path, "rb") as f:
            refs = list(tomllib.load(f).get("bga", {}))
    except tomllib.TOMLDecodeError as e:
        raise data.FanError("%s: %s" % (fan_path, e))
    pads = []
    for ref in refs:
        for p in b.by_ref.get(ref, []):
            pads.append({"ref": ref, "num": p.num, "net": p.net or None, "pos": list(p.pos), "r": p.r, "box": list(p.box),
                         "layers": sorted(p.layers) if p.layers else None})
    # the rule areas and their in-area values (issue 130): each BGA takes the values of the rule area that holds it
    geo = {"board": b.path.replace("\\", "/"), "pads": pads,
           "areas": {n: {"rect": list(a["rect"])} for n, a in b.areas.items()
                     if a["is_rect"] and (pr.area_names is None or n in pr.area_names)},
           "rules": dict(pr.geo_rules(), hole_clr=pr.hole_clr)}
    geo["parts"] = board_parts(b)                            # issue 76: the capacitors' parts, as the board has them
    P = data.load(cfg.dir, fan_path, geo=geo)
    for B in P.bgas.values():                                # issue 188 (D): low-priority balls with a net are on the
        for x in B.balls.values():                           # board as signals (issue 234: all but the plan-only ones)
            if x.kind == "low" and not x.plan_only:
                x.kind = "signal"
    decls = cfg.get("pairs.group", [])
    try:
        len_rules.check_pairs(decls, [l.L for l in cfg.layers])
        bases = sorted({base for d in decls for base in len_rules.find_pairs(d, b.nets)})
    except len_rules.DataError as e:
        raise data.FanError(str(e))
    return cfg, P, b, pr, bases


def board_parts(b):
    """Issue 76: geo.json's `parts` from the board snapshot (the footprint's frame from its position, turn and side:
    data.part_local), enough for data.load to find the capacitors and their nets; the check itself reads the copper."""
    out = {}
    for ref, f in b.fp.items():
        back = f.get("side") == "B"
        loc = lambda p: [round(v, 4) for v in data.part_local(p, f["pos"], f["rot"], back)]
        pads = b.by_ref.get(ref, [])
        out[ref] = {"lib": f["lib"], "side": f.get("side"), "pos": list(f["pos"]), "rot": f["rot"],
                    "courtyard": [loc(p) for p in f["crt"]] if f.get("crt") else None}
        if len(pads) <= 4:
            out[ref]["pads"] = [{"num": p.num, "net": p.net, "pos": loc(p.pos), "size": [round(p.box[2] - p.box[0], 4), round(p.box[3] - p.box[1], 4)],
                                 "angle": 0.0, "rr": 0.0} for p in pads]
    return out


def _depth(poly, pb, B):
    """Issue 196 follow-up: how far a pad reaches into a pad block (the deepest corner, mm; 0 when only an edge)."""
    from Tools.KiCadDesignTools.planning.fanout import caps
    best = 0.0
    for q in poly:
        p = (q[0] - B.centre[0], q[1] - B.centre[1])
        if pb["region"]._in(p, 0.0):
            best = max(best, min(caps.seg_pt(p, a, e) for bp in pb["region"].shapes for a, e in zip(bp, bp[1:] + bp[:1])))
    return best


def _moved(pc, B):
    """Issue 223: a piece (BGA-centre mm) on the board."""
    return {"outline": [(x + B.centre[0], y + B.centre[1]) for x, y in pc["outline"]],
            "holes": [[(x + B.centre[0], y + B.centre[1]) for x, y in h] for h in pc["holes"]]}


PAD_GROUP = 3         # issue 223: two vias of a net within this many pitches (Chebyshev) are one group: the planner's pile
                      # of balls (plan.CLUSTER = 2) plus the half pitch each way to a ball's corner site


def pad_zones_item(B, b, cu, fail):
    """Issue 223, from the board: the zones the draw step wrote for the pad blocks (named planning.fanout.draw
    PAD_ZONE + net, not the cuts) per net and layer: two of them that overlap or touch fail `pad_block` (they should have
    been one polygon); the count of pieces against the groups of the net's vias inside them (PAD_GROUP pitches apart):
    more pieces than groups fails `pad_block` (a piece more than the net needs, docs/tools.md K273). -> {"<layer> <net>":
    {"pieces", "groups", "area"}}."""
    from Tools.KiCadDesignTools.planning.fanout import draw, outline
    by = collections.defaultdict(list)
    for z in b.zones:
        nm = z.get("name") or ""
        if nm.startswith(draw.PAD_ZONE) and not nm.startswith(draw.PAD_ZONE + "cut:"):
            for L in z["layers"]:
                by[L, z["net"]].append({"outline": [tuple(q) for q in z["poly"]], "holes": [[tuple(q) for q in h] for h in z.get("holes", [])]})
    out = {}
    for (L, net), pcs in sorted(by.items()):
        name = L
        for i, a in enumerate(pcs):
            for c in pcs[i + 1:]:
                if outline.poly_dist(a["outline"], c) <= 1e-6:
                    fail["pad_block"].append({"net": net, "what": "two zones of the pad block on %s overlap or touch (they should be "
                                              "one polygon)" % name, "pos": pt(a["outline"][0])})
        vias = [q for n, q, d, _h in cu.vias if n == net and any(outline.contains(pc, q, 1e-6) for pc in pcs)]
        groups = _groups(B, vias)
        out["%s %s" % (name, net)] = {"pieces": len(pcs), "groups": groups, "area": round(sum(outline.area(pc) for pc in pcs), 4)}
        if len(pcs) > max(1, groups):
            fail["pad_block"].append({"net": net, "what": "the pad block on %s is %d zones, its vias in them %d group(s) (%d pitches): "
                                      "a piece more than it needs" % (name, len(pcs), groups, PAD_GROUP), "pos": pt(pcs[0]["outline"][0])})
    return out


def _groups(B, vias):
    """Issue 223: the vias in groups, two within PAD_GROUP pitches (Chebyshev) joined."""
    left, n = list(vias), 0
    while left:
        n += 1
        todo = [left.pop()]
        while todo:
            p = todo.pop()
            near = [q for q in left if max(abs(q[0] - p[0]) / B.px, abs(q[1] - p[1]) / B.py) <= PAD_GROUP + 1e-6]
            for q in near:
                left.remove(q)
                todo.append(q)
    return n


def caps_item(P, B, b, cu, rect, fail):
    """Issue 76, the item `caps`: the capacitors of the [[bga.<ref>.cap]] entries that stand on the side opposite the
    balls within the rule area: each pad joined to a via of its net (the via's centre in the pad, its copper over the
    pad, or a track of the pad's net on that layer from the pad to the via), no other net's track on that layer through
    the courtyard nor via with its centre in it, a pad no nearer than the clearance to another net's track on that layer
    or via, no two courtyards overlapping. -> (the numbers for the report and compare_runs, the indices of the
    capacitors' stubs in cu.segs: not the strips' business)."""
    from Tools.KiCadDesignTools.planning.fanout import caps, outline
    L, side = B.cap_layer, ("B" if B.cap_layer != "L1" else "F")
    s = B.rules["clearance"]
    inside = lambda p: rect[0] <= p[0] <= rect[2] and rect[1] <= p[1] <= rect[3]
    placed, absent, stub_segs, courts = [], [], set(), []
    on_via = collections.defaultdict(list)                   # issue 186: (via, role) -> the pads joined to it
    pad_via, crts = {}, []                                   # issue 229
    pdist = lambda p, poly: 0.0 if caps.in_poly(p, poly) else min(caps.seg_pt(p, a, c) for a, c in zip(poly, poly[1:] + poly[:1]))
    for c in B.cap_parts:
        f = b.fp.get(c["ref"])
        if f is None or f.get("side") != side or not inside(f["pos"]):
            absent.append(c["ref"])
            continue
        court = [tuple(p) for p in (f.get("crt") or [])]
        if court:
            crts.append((c["ref"], list(court)))             # issue 229: the footprint's own courtyard
        if P.caps["gap"]:                                    # issue 186, third round: the body is the pads' envelope
            pp_ = [q for p in b.by_ref.get(c["ref"], []) for q in (p.poly or [(p.box[0], p.box[1]), (p.box[2], p.box[3])])]
            if pp_:
                court = caps.hull_box(pp_)
            two = b.by_ref.get(c["ref"], [])
            if pp_ and len(two) == 2:                        # issue 216 (K260): a part at 45 degrees, its envelope
                dx, dy = two[1].pos[0] - two[0].pos[0], two[1].pos[1] - two[0].pos[1]   # in its own axes
                n_ = math.hypot(dx, dy)
                if n_ > EPS and abs(dx * dy) > 1e-6 * n_ * n_:
                    u_, v_ = (dx / n_, dy / n_), (-dy / n_, dx / n_)
                    pts_ = [q for p in two for q in (p.poly or [(p.box[0], p.box[1]), (p.box[2], p.box[1]), (p.box[2], p.box[3]), (p.box[0], p.box[3])])]
                    us, vs = [q[0] * u_[0] + q[1] * u_[1] for q in pts_], [q[0] * v_[0] + q[1] * v_[1] for q in pts_]
                    court = [(a * u_[0] + b_ * v_[0], a * u_[1] + b_ * v_[1])
                             for a, b_ in ((min(us), min(vs)), (max(us), min(vs)), (max(us), max(vs)), (min(us), max(vs)))]
        courts.append((c["ref"], court))
        rec = {"ref": c["ref"], "pos": pt(f["pos"]), "rot": f["rot"], "pads": []}
        for p in b.by_ref.get(c["ref"], []):
            k = cu.pad_key[id(p)]
            poly = [tuple(q) for q in (p.poly or [(p.box[0], p.box[1]), (p.box[2], p.box[1]), (p.box[2], p.box[3]), (p.box[0], p.box[3])])]
            got = cu.reach(p.net, ("p", k), lambda x: x[0] == "s")
            if not (c.get("signal") and p.net == c["rail"]):    # issue 186: a signal's own track there is no stub
                stub_segs |= {k_ for t, k_ in got if t == "s"}
            way = None                                       # in, else touch, else a stub to a via
            near = [cu.vias[k_] for k_ in cu.by_net[p.net]["v"] if abs(cu.vias[k_][1][0] - p.pos[0]) < 2 and abs(cu.vias[k_][1][1] - p.pos[1]) < 2]
            if any(caps.in_poly(q, poly) for _, q, d, _h in near):
                way = "in"
            elif any(pdist(q, poly) < d / 2 - EPS for _, q, d, _h in near):
                way = "touch"
            elif any(t == "v" for t, _ in got):
                way = "stub"
            pb = (getattr(B, "pad_blocks", None) or {}).get(p.net)
            if way is None and pb is not None and all(pb["region"].contains((q[0] - B.centre[0], q[1] - B.centre[1]), pb["margin"] - 1e-3)
                                                      for q in poly):
                way = "block"                                # issue 196 part 2: on its pad block (the zone joins it)
            rec["pads"].append({"num": p.num, "net": p.net, "way": way})
            for bnet, pb_ in sorted((getattr(B, "pad_blocks", None) or {}).items()):     # issue 196 follow-up: a pad of
                if bnet == p.net or pb_.get("yield"):                                   # another net off the block (issue
                    continue                                                            # 216: a yielding one is cut back)
                d_ = min(outline.poly_dist(poly, _moved(pc, B)) for pc in pb_["pieces"])          # issue 223
                if d_ < s - EPS:
                    fail["pad_block"].append({"net": bnet, "what": "pad %s.%s of %s %s the pad block (clearance %g)" % (
                        c["ref"], p.num, p.net, "%.3f mm inside" % _depth(poly, pb_, B) if d_ <= 0 else "%.3f mm from" % d_, s),
                        "pos": pt(p.pos)})
            hit = [k_ for k_, (_, q, d, _h) in enumerate(cu.vias) if (k_ in cu.by_net[p.net]["v"]) and
                   (caps.in_poly(q, poly) or pdist(q, poly) < d / 2 - EPS)] if way in ("in", "touch") else                 [k_ for t, k_ in got if t == "v"][:1]
            # issue 223: of the vias the pad meets, the one in it, else the nearest (not the first in the board file's
            # order: a redraw in place keeps the copper but not its order, docs/tools.md K275)
            hit.sort(key=lambda k_: (not caps.in_poly(cu.vias[k_][1], poly), round(math.hypot(cu.vias[k_][1][0] - p.pos[0], cu.vias[k_][1][1] - p.pos[1]), 6),
                                     cu.vias[k_][1]))
            for k_ in hit[:1]:
                on_via[k_, "ground" if p.net == c["gnd"] else "rail"].append("%s.%s" % (c["ref"], p.num))
                pad_via[c["ref"], p.num] = k_                # issue 229: two pads on one via may stand closer
            if way is None:
                fail["caps"].append({"ref": c["ref"], "pad": p.num, "net": p.net, "what": "no via", "pos": pt(p.pos)})
            for k_, (n, lay, a, e, w) in enumerate(cu.segs):
                if n != p.net and lay == L and abs(a[0] - p.pos[0]) < 3 and abs(a[1] - p.pos[1]) < 3:
                    g = min(caps.seg_seg(a, e, x, y) for x, y in zip(poly, poly[1:] + poly[:1])) if not (caps.in_poly(a, poly) or caps.in_poly(e, poly)) else 0.0
                    if g - w / 2 < s - EPS:
                        fail["caps"].append({"ref": c["ref"], "pad": p.num, "net": p.net, "what": "track of %s %.4f mm" % (n, g - w / 2), "pos": pt(a)})
            for n, q, d, _h in cu.vias:
                if n != p.net and abs(q[0] - p.pos[0]) < 2 and abs(q[1] - p.pos[1]) < 2 and pdist(q, poly) - d / 2 < s - EPS:
                    fail["caps"].append({"ref": c["ref"], "pad": p.num, "net": p.net, "what": "via of %s %.4f mm" % (n, pdist(q, poly) - d / 2), "pos": pt(q)})
        if court:
            for n, lay, a, e, w in cu.segs:
                if n not in (c["rail"], c["gnd"]) and lay == L and abs(a[0] - f["pos"][0]) < 3 and abs(a[1] - f["pos"][1]) < 3 \
                        and caps.poly_seg(court, a, e) < w / 2 - EPS:
                    fail["caps"].append({"ref": c["ref"], "what": "track of %s under the body" % n, "pos": pt(a)})
            for n, q, d, _h in cu.vias:
                if n not in (c["rail"], c["gnd"]) and caps.in_poly(q, court):
                    fail["caps"].append({"ref": c["ref"], "what": "via of %s inside the courtyard" % n, "pos": pt(q)})
        x, y = f["pos"][0] - B.centre[0], f["pos"][1] - B.centre[1]
        depth = lambda q: min((B.ncol * B.px / 2 - abs(q[0] - B.centre[0])) / B.px, (B.nrow * B.py / 2 - abs(q[1] - B.centre[1])) / B.py)
        rec["in_rings"] = any(depth(q) < P.caps["signal_rings"] - EPS for p in b.by_ref.get(c["ref"], [])
                              for q in (p.poly or [p.pos]))
        placed.append(rec)
    for (k_, role), pads in sorted(on_via.items()):          # issue 186: at most [caps] per_via pads on one via
        if len(pads) > P.caps["per_via"][role]:
            fail["caps"].append({"ref": pads[0].split(".")[0], "what": "%d capacitor pads on one %s via (per_via %d): %s" % (
                len(pads), role, P.caps["per_via"][role], " ".join(pads)), "pos": pt(cu.vias[k_][1])})
    pg = P.caps.get("part_gap")
    if pg is not None and "courtyard" in fail:               # issue 229: no two courtyards overlap (nor touch: KiCad's
        box4 = lambda p: [(p.box[0], p.box[1]), (p.box[2], p.box[1]), (p.box[2], p.box[3]), (p.box[0], p.box[3])]    # DRC)
        for i, (ra, pa) in enumerate(crts):
            for rb, pb in crts[i + 1:]:
                if abs(pa[0][0] - pb[0][0]) > 4 or abs(pa[0][1] - pb[0][1]) > 4:
                    continue
                d = caps.poly_dist(pa, pb)
                if d < caps.CRT_MIN - 1e-9:
                    fail["courtyard"].append({"ref": ra, "what": "courtyard overlaps %s's" % rb if d <= 0 else
                                              "courtyard %.4f mm from %s's" % (d, rb), "pos": pt(pa[0])})
        pads_ = [(c["ref"], p) for c in B.cap_parts if c["ref"] not in absent for p in b.by_ref.get(c["ref"], [])]
        for i, (ra, p) in enumerate(pads_):
            for rb, q in pads_[i + 1:]:
                if ra == rb or abs(p.pos[0] - q.pos[0]) > 3 or abs(p.pos[1] - q.pos[1]) > 3:
                    continue
                if p.net == q.net and pad_via.get((ra, p.num)) is not None and pad_via.get((ra, p.num)) == pad_via.get((rb, q.num)):
                    continue                                 # two pads on one shared via
                d = caps.poly_dist([tuple(x) for x in (p.poly or box4(p))], [tuple(x) for x in (q.poly or box4(q))])
                if d < pg - 1e-3:
                    fail["courtyard"].append({"ref": ra, "what": "pad %s %.3f mm from %s.%s (part_gap %.3f)" % (p.num, d, rb, q.num, pg),
                                              "pos": pt(p.pos)})
        courts = []                                          # (the envelopes: the courtyards above)
    elif P.caps["gap"]:                                      # issue 186, third round: pad copper gap apart instead
        box4 = lambda p: [(p.box[0], p.box[1]), (p.box[2], p.box[1]), (p.box[2], p.box[3]), (p.box[0], p.box[3])]
        pads_of = {c["ref"]: [[tuple(q) for q in (p.poly or box4(p))] for p in b.by_ref.get(c["ref"], [])]
                   for c in B.cap_parts if c["ref"] not in absent}
        refs_ = sorted(pads_of)
        gap_ = {c["ref"]: data.gap_of(P.caps["gap"], c["lib"]) for c in B.cap_parts}     # issue 216: per package
        for i, ra in enumerate(refs_):
            for rb in refs_[i + 1:]:
                d = min((caps.poly_dist(x, y) for x in pads_of[ra] for y in pads_of[rb]), default=9.0)
                g = max(gap_[ra], gap_[rb])
                if d < g - 1e-3:
                    fail["caps"].append({"ref": ra, "what": "pads %.3f mm from %s's (gap %.3f)" % (d, rb, g),
                                         "pos": pt(pads_of[ra][0][0])})
        courts = []
    for i, (ra, pa) in enumerate(courts):
        A = caps.rect_of(pa)
        for rb, pb in courts[i + 1:]:
            Bx = caps.rect_of(pb)
            if A is not None and Bx is not None and A.meets(Bx):
                fail["caps"].append({"ref": ra, "what": "courtyard overlaps %s" % rb, "pos": pt(A.c)})
    for net, pb in sorted((getattr(B, "pad_blocks", None) or {}).items()):     # issue 196 part 2
        pcs = [_moved(pc, B) for pc in pb["pieces"]]                           # issue 223
        for k_, (n, lay, a, e, w) in enumerate(cu.segs):
            if pb.get("yield") and k_ in stub_segs:          # issue 216: a yielding block is cut back round the stubs
                continue
            # issue 213: a capacitor's own stub no nearer than the clearance (as its pads); any other track not in it
            lim = w / 2 + (B.rules["clearance"] if k_ in stub_segs else 0.0)
            if n != net and lay == L and any(outline.seg_dist(pc, a, e) < lim - EPS for pc in pcs):
                fail["pad_block"].append({"net": net, "what": "%s of %s %s the pad block" % (
                    "capacitor stub" if k_ in stub_segs else "track", n, "near" if k_ in stub_segs else "in"), "pos": pt(a)})
    ways = collections.Counter(p["way"] for r in placed for p in r["pads"])
    return ({"wanted": len(B.cap_parts), "placed": len(placed), "absent": absent, "in_rings": sum(1 for r in placed if r["in_rings"]),
             "in": ways.get("in", 0), "touch": ways.get("touch", 0), "stub": ways.get("stub", 0), "parts": placed}, stub_segs)


def rule_area(b, pr, B):
    pts = [(B.centre[0] + B.xy(x.c, x.r)[0], B.centre[1] + B.xy(x.c, x.r)[1]) for x in B.balls.values()]
    hit = data.rule_area({n: tuple(a["rect"]) for n, a in b.areas.items()}, pts, pr.area_names)   # the geometry step's choice too
    if hit is None:
        raise data.FanError("%s: no rule area of the board holds its balls (the rule file names %s; the board has %s)" % (
            B.ref, ", ".join(pr.area_names or ["any"]), ", ".join(sorted(b.areas)) or "none"))
    name = hit[0]
    if not b.areas[name]["is_rect"]:
        raise data.FanError("%s: rule area %s is not an axis-parallel rectangle: not supported" % (B.ref, name))
    return name, tuple(b.areas[name]["rect"])


# ---------------------------------------------------------------------------------------------------- one BGA
def r4(v):
    return round(float(v) + 0.0, 4)


def pt(p):
    return [r4(p[0]), r4(p[1])]


def used_more(B):
    """The failure kinds of issue 153 a BGA's fan.toml calls for."""
    kinds = set()
    if B.planes:
        kinds.add("per_via")
    if getattr(B, "floors", None):
        kinds.add("own_via")                                # issue 267 (the [[plane]] and [[track]] nets)
    if any(x.kind == "via" for x in B.balls.values()):
        kinds.add("via_only")
    if B.reserves:
        kinds.add("reserve")
    if any(x.plan_only for x in B.balls.values()):
        kinds |= {"plan_only", "plan"}                    # issue 173: plan
    if lattice_of(B):
        kinds.add("lattice")                                # issue 179
    if B.cap_parts:
        kinds.add("caps")                                   # issue 76
        if getattr(B, "cap_exact", False):
            kinds.add("courtyard")                          # issue 229
        if getattr(B, "pad_blocks", None):
            kinds.add("pad_block")                          # issue 196 part 2
    if fill_nets(B):
        kinds.add("fill")                                   # issue 187
    if getattr(B, "necks", None):
        kinds.add("neck")                                   # issue 196
    return tuple(k for k in MORE if k in kinds)


def fill_nets(B):
    """Issue 187: the nets of the BGA's [[plane]] entries with `fill`."""
    from Tools.KiCadDesignTools.planning.fanout import fill
    return set(fill.wanted(B))


def lattice_of(B):
    """Issue 179: the nets of the BGA's [[plane]] entries with mesh = "lattice"."""
    return {x.net for x in B.balls.values() if x.kind == "plane" and x.policy is not None and B.planes[x.policy]["mesh"] == "lattice"}


def _lead(cu, net, layer, start, rect):
    """A ball's track on its exit layer as one polyline, from its pad or via to where it leaves the rule area: the
    net's segments on that layer reached from the ball's pad (`start`); the one segment that crosses the rule area's
    edge (its outer end is the track end), then the segments chained end to end back from its inner end to where the
    chain stops (the via or the pad). -> [points] or None (no such segment, or more than one)."""
    segs = [cu.segs[k] for t, k in cu.reach(net, start, lambda it: True) if t == "s" and cu.segs[k][1] == layer]
    ends = collections.defaultdict(list)
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    for i, s in enumerate(segs):
        ends[key(s[2])].append(i), ends[key(s[3])].append(i)
    cross = [i for i, s in enumerate(segs) if outside(s[2], rect) != outside(s[3], rect)]
    if len(cross) != 1:
        return None
    s = segs[cross[0]]
    pts, used = ([tuple(s[2]), tuple(s[3])] if outside(s[2], rect) else [tuple(s[3]), tuple(s[2])]), {cross[0]}
    while True:
        nxt = [i for i in ends[key(pts[-1])] if i not in used]
        if len(nxt) != 1:
            break
        i = nxt[0]
        used.add(i)
        s = segs[i]
        pts.append(tuple(s[3]) if key(s[2]) == key(pts[-1]) else tuple(s[2]))
    return pts[::-1]


def _chains_out(cu, net, layer, pad, vias, rect):
    """Issue 177: the tracks of `net` on `layer` from a ball's pad (`pad` on its layer, else None) or its own vias
    ([(position, diameter)]) to the rule area's edge: from a segment with an end on the pad or a via, segments chained
    end to end (one going on from each end, no branch) up to the one whose far end lies outside rect.
    -> [[segment index, ...] in order from the pad or via]."""
    mine = [k for k in cu.by_net[net]["s"] if cu.segs[k][1] == layer]
    key = lambda p: (round(p[0], 3), round(p[1], 3))
    ends = collections.defaultdict(list)
    for k in mine:
        ends[key(cu.segs[k][2])].append(k), ends[key(cu.segs[k][3])].append(k)
    on_start = lambda e: (pad is not None and in_pad(e, pad)) or any(math.hypot(e[0] - v[0], e[1] - v[1]) <= d / 2 + EPS for v, d in vias)
    out = []
    for k in mine:
        a, c = cu.segs[k][2], cu.segs[k][3]
        for s0, far in ((a, c), (c, a)):
            if not on_start(s0) or on_start(far) or outside(s0, rect):
                continue
            chain, at = [k], far
            while not outside(at, rect):
                nxt = [j for j in ends[key(at)] if j not in chain]
                if len(nxt) != 1:
                    chain = None
                    break
                j = nxt[0]
                chain.append(j)
                at = cu.segs[j][3] if key(cu.segs[j][2]) == key(at) else cu.segs[j][2]
            if chain:
                out.append(chain)
    return out


def _pair_ends(B, cu, base, p, n, layer, rect, pad_item, cfg_pairs, fails, planned):
    """Issue 160, one pair on the board: its two track ends at most PAIR_TOL times the pair's pitch (the rule area's
    track + clearance) apart with no other net's track or via between them, and how far each track runs alone (from
    its pad or via to where the two stay together, geometry.lone) against fan.toml [pairs] uncoupled. A pair the
    assignment did not leave as one unit (fan_assign.json, when there) fails with the assignment's reason. Appends
    to `fails`; -> the pair's numbers."""
    from Tools.KiCadDesignTools.planning.fanout import geometry, product
    pitch = B.pair_pitch                                     # issue 161: track + pair_gap, else track + clearance
    cls = (getattr(B, "pair_cls", None) or {}).get(p)       # issue 222: the class's pitch and budget
    if cls is not None:
        pitch = cls["pitch"]
        cfg_pairs = dict(cfg_pairs, uncoupled=float("inf"))     # (judged from the ball centre: pair_class)
    rec = {"pair": base, "balls": [p, n], "layer": layer, "pitch": None, "between": [], "uncoupled": None, "join": None, "unit": None}
    why = []
    lp, ln = _lead(cu, B.balls[p].net, layer, pad_item[p], rect), _lead(cu, B.balls[n].net, layer, pad_item[n], rect)
    # issue 228: a `late` pair is judged as a unit like any other; only its alone length is free (pair_class)
    if planned:
        r = next((r for r in planned if r["balls"] == [p, n]), None)
        if r is not None:
            rec["unit"] = r["unit"]
            if not r["unit"]:
                why.append("the assignment leaves it as two tracks: %s" % product.WHY.get(r["why"], r["why"]))
    if lp is None or ln is None:
        why.append("its tracks on %s do not form one line each from the ball to the track end" % layer)
    else:
        ep, en = lp[-1], ln[-1]
        rec["pitch"] = r4(math.hypot(ep[0] - en[0], ep[1] - en[1]))
        if rec["pitch"] > data.PAIR_TOL * pitch + 1e-6:
            why.append("track ends %.4f apart, the pair's pitch %.4f" % (rec["pitch"], pitch))
        # between the two ends, and between the two points where the tracks leave the rule area
        gates = [(ep, en)]
        cross = []
        for pts in (lp, ln):
            k = next((i for i in range(len(pts)) if outside(pts[i], rect)), None)
            if k:
                a, c = pts[k - 1], pts[k]
                for lim_k, lim in ((0, rect[0]), (0, rect[2]), (1, rect[1]), (1, rect[3])):
                    if (a[lim_k] - lim) * (c[lim_k] - lim) < 0:
                        t = (lim - a[lim_k]) / (c[lim_k] - a[lim_k])
                        cross.append((a[0] + t * (c[0] - a[0]), a[1] + t * (c[1] - a[1])))
                        break
        if len(cross) == 2:
            gates.append(tuple(cross))
        hit = set()
        for a, c in gates:
            for k, (net, lay, s0, s1, w) in enumerate(cu.segs):
                if lay == layer and net not in (B.balls[p].net, B.balls[n].net) and \
                        geometry._seg_seg(a, c, s0, s1) <= w / 2 + EPS:
                    hit.add(net)
            for net, pos, d, _ in cu.vias:
                if net not in (B.balls[p].net, B.balls[n].net) and seg_dist(pos, a, c) < d / 2 - EPS:
                    hit.add(net + " (via)")
        rec["between"] = sorted(hit)
        if hit:
            why.append("between its two ends: %s" % ", ".join(rec["between"]))
        got = geometry.lone(lp, ln, data.BEND_TOL * pitch, step=0.005)
        if got is None:
            why.append("its two tracks are not together at their ends")
        else:
            rec["uncoupled"], rec["join"] = [r4(got[0]), r4(got[1])], pt(got[2])
            if max(got[0], got[1]) > cfg_pairs["uncoupled"] + 1e-6:
                why.append("runs alone %.3f / %.3f mm, [pairs] uncoupled %g" % (got[0], got[1], cfg_pairs["uncoupled"]))
    if why:
        fails.append({"pair": base, "balls": [p, n], "layer": layer, "why": why, "pitch": rec["pitch"], "uncoupled": rec["uncoupled"]})
    return rec


def pair_class(B, cu, rec, layer, side, rect, at, pads, fails):
    """Issue 222, a class pair on the board (after _pair_ends): its class, layer and side, the via sites of its two
    balls in the rule area, the uncoupled length of each line from the ball centre, where the two first run at the
    pair's pitch (from the field's edge, the outermost via sites' line, inside > 0), any other net's track, via or pad
    between the two lines anywhere they run together inside the rule area, the nearest ground via to each signal via.
    Fails (appended to `fails`): a layer not of its class, vias not on adjacent sites, something between, uncoupled over
    the class's budget (not `late`; _pair_ends judges it)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry
    p, n = rec["balls"]
    cls = B.pair_cls[p]
    why = []
    rec.update({"class": cls["name"], "late": cls["late"], "side": side, "vias": [], "between_any": [], "reach": None,
                "gnd_via": []})
    if layer not in cls["layers"]:
        why.append("layer %s is not one of class %s (%s)" % (layer, cls["name"], " ".join(cls["layers"])))
    sites, vpos = [], []
    for q in (p, n):
        x = B.balls[q]
        vs = [cu.vias[k] for k in cu.by_net[x.net]["v"] if not outside(cu.vias[k][1], rect)]
        best = None
        for v in vs[:1]:
            loc = (v[1][0] - B.centre[0], v[1][1] - B.centre[1])
            i, j = int(round(loc[0] / B.px + B.ncol / 2.0)), int(round(loc[1] / B.py + B.nrow / 2.0))
            best = (i, j) if math.hypot(*(a_ - b_ for a_, b_ in zip(B.site_xy(i, j), loc))) < 0.25 * B.px else None
            if best is None:                                     # issue 226: a corridor's line site
                best = next((q for q in sorted(getattr(B, "line_sites", ())) if math.hypot(*(a_ - b_ for a_, b_ in zip(B.via_xy(q), loc))) < 0.1 * B.px), None)
        sites.append(list(best) if best else None)
        vpos.append(vs[0][1] if vs else None)
        gnd = [g for g in cu.vias if g[0] == "GND" or (g[0] or "").startswith("GND")]
        if vs:
            d = min((math.hypot(g[1][0] - vs[0][1][0], g[1][1] - vs[0][1][1]) for g in gnd), default=None)
            rec["gnd_via"].append(r4(d) if d is not None else None)
    rec["vias"] = sites
    if sites[0] and sites[1] and tuple(sites[1]) not in data.pair_adjacent(B, tuple(sites[0])):     # (226: a line's too)
        why.append("vias on sites %s and %s, not adjacent" % (sites[0], sites[1]))
    leads = [_lead(cu, B.balls[q].net, layer, ("p", cu.pad_key[id(pads[q])]), rect) for q in (p, n)]
    if leads[0] and leads[1]:
        # from the ball (or via) centre: the lead's first point may stand off it (the ring-1 lead started off its pad)
        for k, q in enumerate((p, n)):
            ctr = at(B.xy(B.balls[q].c, B.balls[q].r))
            if rec.get("uncoupled"):
                if not cls.get("own", True):             # a class of the BGA's pair_width / gap: measured as before
                    more = 0.0                           # (from the pad or via; fan.toml [pairs] uncoupled 1.67 was so)
                elif layer == B.pad_layer or vpos[k] is None:
                    more = math.hypot(leads[k][0][0] - ctr[0], leads[k][0][1] - ctr[1])
                else:                                     # the dog-bone, then from the via centre
                    more = math.hypot(vpos[k][0] - ctr[0], vpos[k][1] - ctr[1]) + math.hypot(leads[k][0][0] - vpos[k][0], leads[k][0][1] - vpos[k][1])
                rec["uncoupled"][k] = r4(rec["uncoupled"][k] + more)
        lim = None if cls["late"] else cls["uncoupled_l1"] if layer == B.pad_layer else cls["uncoupled_via"]
        if lim is not None and rec.get("uncoupled") and max(rec["uncoupled"]) > lim + 1e-6:
            why.append("runs alone %.3f / %.3f mm from the ball centre, class %s %g" % (rec["uncoupled"][0], rec["uncoupled"][1], cls["name"], lim))
        tol = data.BEND_TOL * cls["pitch"]
        got = geometry.lone(leads[0], leads[1], tol, step=0.005)
        if got is not None and side:
            dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[side]
            loc = (got[2][0] - B.centre[0], got[2][1] - B.centre[1])
            edge = (B.ncol if dx else B.nrow) * B.px / 2.0
            rec["reach"] = r4(edge - (loc[0] * dx + loc[1] * dy))
        # anything between the two lines where they run together: sample one line, its nearest point on the other
        hit = set()
        nets = (B.balls[p].net, B.balls[n].net)
        others = [sg for sg in cu.segs if sg[1] == layer and sg[0] not in nets]
        ovias = [v for v in cu.vias if v[0] not in nets]
        opads = [(q, pd) for q, pd in pads.items() if pd.net not in nets] if layer == B.pad_layer else []
        pts = []
        for a_, c_ in zip(leads[0], leads[0][1:]):
            L_ = math.hypot(c_[0] - a_[0], c_[1] - a_[1])
            for k in range(int(L_ / 0.02) + 1):
                t_ = min(1.0, k * 0.02 / L_) if L_ else 0.0
                pts.append((a_[0] + t_ * (c_[0] - a_[0]), a_[1] + t_ * (c_[1] - a_[1])))
        for q in pts:
            if outside(q, rect):
                continue
            best = None
            for a_, c_ in zip(leads[1], leads[1][1:]):
                dd = seg_dist(q, a_, c_)
                if best is None or dd < best[0]:
                    vx, vy = c_[0] - a_[0], c_[1] - a_[1]
                    ll = vx * vx + vy * vy
                    t_ = max(0.0, min(1.0, ((q[0] - a_[0]) * vx + (q[1] - a_[1]) * vy) / ll)) if ll else 0.0
                    best = (dd, (a_[0] + t_ * vx, a_[1] + t_ * vy))
            if best is None or best[0] > tol:
                continue
            m_ = best[1]
            for sg in others:
                if geometry._seg_seg(q, m_, sg[2], sg[3]) <= sg[4] / 2 + EPS:
                    hit.add(sg[0])
            for v in ovias:
                if seg_dist(v[1], q, m_) < v[2] / 2 - EPS:
                    hit.add(v[0] + " (via)")
            for name_, pd in opads:
                if getattr(pd, "r", None) and seg_dist(pd.pos, q, m_) < pd.r - EPS:
                    hit.add("%s (pad %s)" % (pd.net or "-", name_))
        rec["between_any"] = sorted(hit)
        if hit:
            why.append("between its two lines: %s" % ", ".join(rec["between_any"]))
    if why:
        fails.append({"pair": rec["pair"], "balls": [p, n], "layer": layer, "why": why, "pitch": rec.get("pitch"),
                      "uncoupled": rec.get("uncoupled")})
    rec["fail"] = [w_ for f_ in fails if f_.get("balls") == [p, n] for w_ in f_.get("why", [])]


def pair_totals(B, info):
    """Issue 222: the check's pairs in numbers (totals.pairs of the issue)."""
    cls = [e for e in info if "class" in e]
    return {"pairs": len(B.pairs), "checked": len(cls), "fail": sum(1 for e in cls if e.get("fail")),
            "split": sum(1 for e in cls if "pitch" not in e),
            "between": sum(1 for e in cls if e.get("between") or e.get("between_any")),
            "by_layer": dict(sorted(collections.Counter(e["layer"] for e in cls if e.get("layer")).items())),
            "reached_inside": sum(1 for e in cls if e.get("reach") is not None and e["reach"] > 0)}


def _l1_graph(cu, net, layer):
    """Issue 267: the net's copper on one layer as a graph with lengths (l1_way)."""
    P_ = lambda q: (round(q[0], 4), round(q[1], 4))
    E = collections.defaultdict(list)

    def edge(x, y, L):
        E[x].append((y, L)), E[y].append((x, L))
    g = Grid()
    segs = [k for k in cu.by_net[net]["s"] if cu.segs[k][1] == layer]
    for k in segs:
        g.add(("s", k), _box(cu.segs[k][2], cu.segs[k][3], TOUCH))
    for k in cu.by_net[net]["p"]:
        if cu.pads[k].layers is None or layer in cu.pads[k].layers:
            g.add(("p", k), cu.pads[k].box)
    for k in cu.by_net[net]["v"]:
        _, p, d, _ = cu.vias[k]
        g.add(("v", k), _box(p, p, d / 2))
    for k in segs:
        _, _, a, c, _ = cu.segs[k]
        edge(("q", P_(a)), ("q", P_(c)), math.hypot(c[0] - a[0], c[1] - a[1]))
        for e in (a, c):
            for o in g.near(_box(e, e, TOUCH)):
                if o == ("s", k):
                    continue
                if o[0] == "s":
                    _, _, a2, c2, _ = cu.segs[o[1]]
                    if seg_dist(e, a2, c2) <= TOUCH:
                        edge(("q", P_(e)), ("q", P_(a2)), math.hypot(e[0] - a2[0], e[1] - a2[1]))
                        edge(("q", P_(e)), ("q", P_(c2)), math.hypot(e[0] - c2[0], e[1] - c2[1]))
                elif o[0] == "p":
                    pd = cu.pads[o[1]]
                    if in_pad(e, pd):
                        edge(("q", P_(e)), o, math.hypot(e[0] - pd.pos[0], e[1] - pd.pos[1]))
                else:
                    _, p, d, _ = cu.vias[o[1]]
                    if math.hypot(e[0] - p[0], e[1] - p[1]) <= d / 2 + EPS:
                        edge(("q", P_(e)), o, math.hypot(e[0] - p[0], e[1] - p[1]))
    for kv in cu.by_net[net]["v"]:
        p = cu.vias[kv][1]
        for o in g.near(_box(p, p, EPS)):
            if o[0] == "p" and in_pad(p, cu.pads[o[1]]):
                edge(("v", kv), o, math.hypot(p[0] - cu.pads[o[1]].pos[0], p[1] - cu.pads[o[1]].pos[1]))
    return E


def l1_way(cu, net, layer, start):
    """Issue 267: the shortest way on `layer` along the net's copper from pad item `start` to a via of the net (tracks
    end to end, a track end on another track's length, a track end in a pad (to its centre) or a via (to its centre), a
    via centre in a pad). -> (via index, [pad items passed], mm) or None."""
    cache = cu.__dict__.setdefault("_l1", {})
    if (net, layer) not in cache:
        cache[net, layer] = _l1_graph(cu, net, layer)
    E = cache[net, layer]
    dist, prev, heap, done = {start: 0.0}, {}, [(0.0, 0, start)], set()
    tick = 0
    while heap:
        dd, _, x = heapq.heappop(heap)
        if x in done:
            continue
        done.add(x)
        if x[0] == "v":
            path, y = [], prev.get(x)
            while y is not None and y != start:
                if y[0] == "p":
                    path.append(y)
                y = prev.get(y)
            return x[1], path[::-1], dd
        for y, L in E.get(x, ()):
            if dd + L < dist.get(y, 1e18) - 1e-12:
                dist[y], prev[y] = dd + L, x
                tick += 1
                heapq.heappush(heap, (dd + L, tick, y))
    return None


def own_via_item(B, cu, balls, own_vias, pad_item, pad_ball, plan, at, fail):
    """Issue 267, the item own_via: per net of a [[plane]] or [[track]] entry (data B.floors) the balls with a via of
    their own on the board against its requirement. A ball has a via of its own when it can be matched to a via that
    carries its assigned dog-bone and is credited to no other ball (two balls on one via count once; a part's more via
    and a fill via never count). With the assignment (fan_assign.json): the via of the net on the board at the ball's
    assigned site that its own copper reaches, each such via credited to the first of its balls by row and column.
    Without it (the copper alone): the vias its own copper reaches, matched one via to one ball (the most balls; a fill
    or a part's via is not told apart then). Each ball without one: why ("shares" X's via, "tied" (its copper reaches
    no via), "left"), its shortest way on the pad layer to a via of the net, the balls passed, the length. A net short of
    its number fails. -> {"reading": "assignment" | "copper", "nets": {net: {...}}}."""
    reading = "assignment" if plan and plan.get("balls") else "copper"
    own_of = collections.defaultdict(set)                       # ball -> via indices its own copper reaches
    for k, names in own_vias.items():
        for n in names:
            own_of[n].add(k)
    key = lambda n: (B.balls[n].r, B.balls[n].c)
    out = {}
    for net, f in sorted(B.floors.items()):
        mine = sorted((n for n, x in B.balls.items() if x.net == net and x.kind == f["kind"] and not x.plan_only), key=key)
        credit = {}                                              # via index -> ball
        if reading == "assignment":
            for n in mine:
                s_ = ((plan["balls"].get(n) or {}).get("via") or {}).get("site")
                if not s_:
                    continue
                q = at(B.via_xy(tuple(s_)))
                hit = [k for k in own_of[n] if math.hypot(cu.vias[k][1][0] - q[0], cu.vias[k][1][1] - q[1]) <= 1e-3]
                if hit and hit[0] not in credit:
                    credit[hit[0]] = n
        else:                                                    # a matching, ball by ball (augmenting paths)
            match = {}

            def aug(n, seen):
                for k in sorted(own_of[n]):
                    if k in seen:
                        continue
                    seen.add(k)
                    if k not in match or aug(match[k], seen):
                        match[k] = n
                        return True
                return False
            for n in mine:
                aug(n, set())
            credit = match
        got = set(credit.values())
        lacking = []
        for n in mine:
            if n in got:
                continue
            w_ = l1_way(cu, net, B.pad_layer, pad_item[n])
            sharer = next((credit[k] for k in sorted(own_of[n]) if k in credit), None)
            why = "shares" if sharer else "left" if f["kind"] == "track" and not own_of[n] else "tied" if w_ and w_[1] else \
                "no via" if not w_ else "not credited"
            lacking.append({"ball": n, "why": why, "with": sharer, "pos": balls[n]["pos"],
                            "via": pt(cu.vias[w_[0]][1]) if w_ else None,
                            "through": [pad_ball[p] for p in w_[1] if p in pad_ball] if w_ else [],
                            "mm": r4(w_[2]) if w_ else None})
        rec = {"kind": f["kind"], "how": f["how"], "balls": f["balls"], "need": f["need"], "have": len(credit),
               "short": max(0, f["need"] - len(credit)), "lacking": lacking}
        out[net] = rec
        if rec["short"]:
            fail["own_via"].append({"net": net, "balls": f["balls"], "need": f["need"], "have": len(credit),
                                    "reading": reading, "lacking": [x["ball"] for x in lacking]})
    return {"reading": reading, "nets": out}


def check_bga(cfg, P, B, b, pr, bases, cu, plan=None):
    """plan: the assignment's BGA (fan_assign.json), read only for the plan-only balls (unconnected = "low")."""
    area, rect = rule_area(b, pr, B)
    C = B.centre
    at = lambda xy: (C[0] + xy[0], C[1] + xy[1])
    pads = {p.num: p for p in b.by_ref[B.ref]}
    pad_item = {n: ("p", cu.pad_key[id(pads[n])]) for n in B.balls}
    pad_ball = {v: n for n, v in pad_item.items()}
    more = used_more(B)
    fail = {k: [] for k in KINDS + more}
    cap_res = None
    balls = {}
    lattice_nets = lattice_of(B)                                 # issue 179
    # issue 187: the vias the assignment filled in (fan_assign.json "fill"), site -> net, and the board's vias on them
    fill_at = {tuple(v["site"]): v["net"] for v in ((plan or {}).get("fill") or {}).get("vias", [])} if "fill" in more else {}
    fill_idx = {k for q, net in fill_at.items() for k in cu.by_net[net]["v"]
                if math.hypot(cu.vias[k][1][0] - at(B.site_xy(*q))[0], cu.vias[k][1][1] - at(B.site_xy(*q))[1]) <= 1e-3}
    # issue 264: a lattice net's ball whose via the assignment put on an empty position or a corridor midpoint inside
    # the field: its dog-bone bends at one of its corner sites (geometry._bend_bones); its corners and its via
    bend_at = {}
    for name, x in B.balls.items():
        s_ = tuple(((((plan or {}).get("balls") or {}).get(name) or {}).get("via") or {}).get("site") or ())
        if x.net in lattice_nets and x.kind == "plane" and len(s_) == 3 and 0 <= s_[0] < B.ncol and 0 <= s_[1] < B.nrow:
            bend_at[name] = ([at(B.site_xy(*q)) for q in x.corners()], at(B.via_xy(s_)))
    own_vias = collections.defaultdict(list)                     # via index -> balls whose own copper reaches it
    tied = {}                                                    # a [[plane]] ball without a via: the balls its copper reaches
    # each ball: its exits (signals) or its own vias (every ball with a net)
    for name, x in sorted(B.balls.items(), key=lambda kv: (kv[1].r, kv[1].c)):
        rec = {"net": x.net, "kind": x.kind, "pos": pt(at(B.xy(x.c, x.r)))}
        balls[name] = rec
        if x.kind == "nc" or x.plan_only:
            continue
        start = pad_item[name]
        first = cu.own(x.net, start, x.net in lattice_nets, bend_at.get(name))     # along tracks to the first via or pad
        vias = sorted(k for t, k in first if t == "v")
        rec["vias"] = [pt(cu.vias[k][1]) for k in vias]
        for k in vias:
            own_vias[k].append(name)
        if x.kind == "plane" and x.policy is not None:          # issue 153: may reach a via over ties, checked below
            tied[name] = sorted(pad_ball[it] for it in first if it in pad_ball and it != start)
            continue
        if x.kind == "plane":
            if not vias:
                fail["no_via"].append({"ball": name, "net": x.net, "pos": rec["pos"]})
            continue
        if x.kind == "via":                                      # a via-only ball: its own via, no track end
            if not vias:
                fail["via_only"].append({"ball": name, "net": x.net, "pos": rec["pos"]})
            continue
        comp = cu.reach(x.net, start, lambda it: True)
        exits = []
        any_out = False
        for t, k in sorted(comp):
            if t != "s":
                continue
            _, lay, a, c, _ = cu.segs[k]
            oa, oc = outside(a, rect), outside(c, rect)
            any_out = any_out or oa or oc
            if oa != oc:
                p, q = (c, a) if oa else (a, c)
                exits.append({"layer": lay, "side": exit_side(p, q, rect), "pos": pt(q)})
        rec["exits"] = exits
        rec["layers"] = sorted({e["layer"] for e in exits})
        rec["sides"] = sorted({e["side"] for e in exits})
        if not any_out:
            fail["no_exit"].append({"ball": name, "net": x.net, "pos": rec["pos"]})
    # issue 153: a ball of a [[bga.<ref>.plane]] net reaches a via over ties (its copper to the pad of another ball of
    # the net, either way round) within its entry's reach; each net its vias; at most per_via balls on one via
    if tied:
        link = collections.defaultdict(set)
        for n, others in tied.items():
            for m in others:
                if m in tied and B.balls[m].net == B.balls[n].net:
                    link[n].add(m), link[m].add(n)
        steps = {n: 0 for n in tied if balls[n]["vias"]}
        todo = sorted(steps)
        while todo:
            nxt = []
            for n in todo:
                for m in sorted(link[n]):
                    if m not in steps:
                        steps[m] = steps[n] + 1
                        nxt.append(m)
            todo = nxt
        for n in sorted(tied, key=lambda n: (B.balls[n].r, B.balls[n].c)):
            reach = B.planes[B.balls[n].policy]["reach"]
            balls[n]["steps"] = steps.get(n)
            if steps.get(n) is None or steps[n] > reach:
                fail["no_via"].append({"ball": n, "net": B.balls[n].net, "pos": balls[n]["pos"], "steps": steps.get(n), "reach": reach})
        for k, names in sorted(own_vias.items()):
            x = B.balls[names[0]]
            if k in fill_idx:                                    # issue 187: a filled via is no fault of per_via
                continue
            if x.kind == "plane" and x.policy is not None and len(names) > B.planes[x.policy]["per_via"]:
                fail["per_via"].append({"via": pt(cu.vias[k][1]), "net": x.net, "balls": sorted(names), "per_via": B.planes[x.policy]["per_via"]})
    own_rec = own_via_item(B, cu, balls, own_vias, pad_item, pad_ball, plan, at, fail) if getattr(B, "floors", None) else None
    # a site the plan reserved ([[reserve]] rectangle: a supply's way out, issue 204, or by hand): no via of another
    # net meets it (its diameter plus the clearance)
    for r in B.reserves:
        x0, y0, x1, y1 = r["rect"]
        bx = (C[0] + x0, C[1] + y0, C[0] + x1, C[1] + y1)
        for k, (n, p, d, h) in enumerate(cu.vias):
            if n == r["net"]:
                continue
            dx, dy = max(bx[0] - p[0], 0.0, p[0] - bx[2]), max(bx[1] - p[1], 0.0, p[1] - bx[3])
            if math.hypot(dx, dy) < d / 2 + B.rules["clearance"] - EPS:
                fail["reserve"].append({"net": r["net"], "rect": [r4(v) for v in bx], "via": pt(p), "via_net": n})
    # shared vias: one via that the own copper of two or more balls reaches
    shared = [{"pos": pt(cu.vias[k][1]), "net": cu.vias[k][0], "balls": sorted(n)} for k, n in sorted(own_vias.items()) if len(n) > 1]
    # the exception groups of the shared vias (issue 128): the rule file lets two tracks of such a group meet at 90
    # degrees, so each must be exactly the dog-bones of one shared via: tracks of its net from the via's centre to
    # the pads of the balls that share it
    vias_shared = [(cu.vias[k], sorted(n)) for k, n in sorted(own_vias.items()) if len(n) > 1]
    grouped = []
    lat_hg = geometry_gi(B.px) // 2
    on_node = lambda p: geometry_lattice_node(B, (geometry_gi(p[0] - C[0]), geometry_gi(p[1] - C[1])), lat_hg, tol=10)
    lat_ends = set()                                             # issue 179: the track ends in lattice groups
    for g in b.kgroups:
        # issue 179: a group fanout_lattice* (rule corner_lattice lets two of its tracks meet down to 44 degrees) holds
        # only tracks of a lattice net of this BGA on the pad layer, each vertex on a node of the lattice
        if g["name"].startswith(LATTICE) and any(not outside(p, rect) for t in g["tracks"] for p in t[2:]):
            T = g["tracks"]
            why = "%d members are not tracks" % g["other"] if g["other"] else \
                "a track of %s, not a net of a mesh = \"lattice\" entry" % next(t[0] for t in T if t[0] not in lattice_nets) \
                if any(t[0] not in lattice_nets for t in T) else \
                "a track on %s, not the pad layer" % next(t[1] for t in T if t[1] != B.pad_layer) if any(t[1] != B.pad_layer for t in T) else None
            # issue 228: a dog-bone of the net to its via on a corridor's line site (a midpoint is no lattice node: K284)
            line_at = [(C[0] + x, C[1] + y) for x, y in (B.via_xy(s) for s in getattr(B, "line_sites", ()) or ())]
            on_line = lambda p: any(math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-3 for q in line_at) and \
                any(v[0] in {t[0] for t in T} and math.hypot(v[1][0] - p[0], v[1][1] - p[1]) < 1e-3 for v in cu.vias)
            off = [e for t in T for e in t[2:] if not on_node(e) and not on_line(e)]
            if why is None and off:
                why = "%d track end(s) not on a node of the lattice, first (%.4f, %.4f)" % (len(off), off[0][0], off[0][1])
            if why:
                fail["exception"].append({"group": g["name"], "net": T[0][0] if T else None, "pos": pt(off[0] if off else T[0][2]) if T else None, "why": why})
            else:
                lat_ends |= {tuple(pt(e)) for t in T for e in t[2:]}
            continue
        if not g["name"].startswith(SHARED) or not any(not outside(p, rect) for t in g["tracks"] for p in t[2:]):
            continue
        T, why, hit = g["tracks"], None, None
        for (n, p, _, _), vb in vias_shared:
            if T and all(t[0] == n and min(math.hypot(e[0] - p[0], e[1] - p[1]) for e in t[2:]) <= TOUCH for t in T):
                hit = ((n, p), vb)
                break
        if g["other"]:
            why = "%d members are not tracks" % g["other"]
        elif len(T) < 2:
            why = "%d track(s): the exception is for two dog-bones meeting" % len(T)
        elif hit is None:
            why = "its tracks do not all end on one shared via of their net"
        else:
            (n, p), vb = hit
            far = [max(t[2:], key=lambda e: math.hypot(e[0] - p[0], e[1] - p[1])) for t in T]
            if not all(any((pads[x].layers is None or t[1] in pads[x].layers) and in_pad(e, pads[x]) for x in vb)
                       for t, e in zip(T, far)):
                why = "a track does not go from the via to a ball that shares it"
        if why:
            fail["exception"].append({"group": g["name"], "net": T[0][0] if T else None, "pos": pt(T[0][2]) if T else None, "why": why})
        else:
            grouped.append(pt(hit[0][1]))
    grouped += [v["pos"] for v in shared if v["net"] in lattice_nets and tuple(v["pos"]) in lat_ends]     # issue 179: in a lattice group
    ungrouped = [v for v in shared if v["pos"] not in grouped]
    # pairs: both nets on signal balls of this BGA
    net_balls = collections.defaultdict(list)
    for name, x in B.balls.items():
        if x.kind in ("signal", "track"):
            net_balls[x.net].append(name)
    pairs, pair_info = [], []
    cands = [(base, net_balls.get(base + "_P"), net_balls.get(base + "_N")) for base in bases] if not B.pair_cls else \
        [(B.pair_base[p_], [p_], [q_]) for p_, q_ in B.pairs]       # issue 222: the problem's pairs (detected, classes)
    for base, bp, bn in cands:
        if not bp or not bn:
            continue
        pairs.append(base)
        lp = sorted({L for n in bp for L in balls[n]["layers"]})
        ln = sorted({L for n in bn for L in balls[n]["layers"]})
        sp = sorted({s for n in bp for s in balls[n]["sides"]})
        sn = sorted({s for n in bn for s in balls[n]["sides"]})
        if not lp or not ln:
            continue                                               # a ball that does not get out: no_exit says so
        if lp != ln or sp != sn:
            fail["pair"].append({"pair": base, "balls": [sorted(bp), sorted(bn)], "layers": [lp, ln], "sides": [sp, sn]})
        elif len(bp) == 1 and len(bn) == 1 and len(lp) == 1:
            pair_info.append(_pair_ends(B, cu, base, bp[0], bn[0], lp[0], rect, pad_item, P.pairs, fail["pair"],
                                        (plan or {}).get("pairs")))
            if bp[0] in B.pair_cls:                                # issue 222: the class, vias, between, reach
                pair_class(B, cu, pair_info[-1], lp[0], sp[0] if len(sp) == 1 else None, rect, at, pads, fail["pair"])
        if B.pair_cls and bp and bp[0] in B.pair_cls and lp and ln and (lp != ln or sp != sn):
            pair_info.append({"pair": base, "balls": [bp[0], bn[0]], "class": B.pair_cls[bp[0]]["name"], "layer": None,
                              "layers": [lp, ln], "sides": [sp, sn], "fail": ["split by %s" % ("layer" if lp != ln else "side")]})
    # vias of the rule area, the via sites they stand on
    w, s, h2c = B.track, B.rules["clearance"], B.rules["hole_clearance"]     # issue 171: track_min, else the narrowest
    in_area = [k for k, v in enumerate(cu.vias) if not outside(v[1], rect)]
    lo, hi = at(B.site_xy(0, 0)), at(B.site_xy(B.ncol, B.nrow))
    field = (lo[0] - EPS, lo[1] - EPS, hi[0] + EPS, hi[1] + EPS)      # the ball field out to the outermost via sites
    site_via, off_site = {}, []
    tol = 0.25 * min(B.px, B.py)
    for k in in_area:
        _, p, d, h = cu.vias[k]
        i = round((p[0] - C[0]) / B.px + (B.ncol - 1) / 2 + 0.5)
        j = round((p[1] - C[1]) / B.py + (B.nrow - 1) / 2 + 0.5)
        sx, sy = at(B.site_xy(i, j))
        if 0 <= i <= B.ncol and 0 <= j <= B.nrow and math.hypot(p[0] - sx, p[1] - sy) <= tol:
            keep = max(d / 2 + s, h / 2 + h2c)
            if (i, j) not in site_via or keep > site_via[i, j][1]:
                site_via[i, j] = (k, keep)
        elif not outside(p, field):
            off_site.append({"net": cu.vias[k][0], "pos": pt(p)})
    # strips: tracks through each against its room (issue 76: the capacitors' stubs are not the strips' business)
    cap_res, cap_segs = caps_item(P, B, b, cu, rect, fail) if B.cap_parts else (None, set())
    zone_res = pad_zones_item(B, b, cu, fail) if getattr(B, "pad_blocks", None) else None     # issue 223
    on_layer = collections.defaultdict(list)
    for k, (n, lay, a, c, _) in enumerate(cu.segs):
        if k in cap_segs:
            continue
        bx = _box(a, c)
        if bx[2] >= field[0] and bx[0] <= field[2] and bx[3] >= field[1] and bx[1] <= field[3]:
            on_layer[lay].append(k)
    gates = []
    pad_half = {n: pads[n].r + s for n in B.balls}
    # issue 226: the vias on a corridor's midpoint sites: each stands at the flank of the strips beside it (data.line_effects)
    mid_via = {}
    for m in sorted(getattr(B, "mid_sites", None) or ()):
        mx, my = at(B.via_xy(m))
        for _, p_, d_, h_ in cu.vias:
            if abs(p_[0] - mx) <= tol and abs(p_[1] - my) <= tol:
                mid_via[m] = max(d_ / 2 + s, h_ / 2 + h2c)
                break

    def stand_half(L, e, k):
        st = data.stand_list(B, L, e)
        return [mid_via[m] for m in (st[k] if st else ()) if m in mid_via][:1]
    for c in range(B.ncol):
        for r in range(B.nrow):
            for c2, r2 in ((c + 1, r), (c, r + 1)):
                if c2 < B.ncol and r2 < B.nrow:
                    halves = [pad_half[B.at[q]] for q in ((c, r), (c2, r2)) if q in B.at]
                    if mid_via:                                  # issue 226: a midpoint's via standing at an empty end
                        e_ = ((c2, r), (c2, r + 1)) if c2 != c else ((c, r2), (c + 1, r2))
                        halves += [h_ for k_, q in enumerate(((c, r), (c2, r2))) if q not in B.at for h_ in stand_half(B.pad_layer, e_, k_)]
                    gates.append((B.pad_layer, (c, r), (c2, r2), at(B.xy(c, r)), at(B.xy(c2, r2)), halves,
                                  "%s-%s" % (B.label(c, r), B.label(c2, r2))))
    for L in cfg.signal_layers():
        if L == B.pad_layer:
            continue
        for i in range(B.ncol + 1):
            for j in range(B.nrow + 1):
                for i2, j2 in ((i + 1, j), (i, j + 1)):
                    if i2 <= B.ncol and j2 <= B.nrow:
                        halves = [site_via[q][1] for q in ((i, j), (i2, j2)) if q in site_via]
                        if mid_via:                              # issue 226: a midpoint's via standing at a flank
                            e_ = ((i, j - 1), (i, j)) if i2 != i else ((i - 1, j), (i, j))
                            halves += [h_ for k_, q in enumerate(((i, j), (i2, j2))) if q not in site_via for h_ in stand_half(L, e_, k_)]
                        gates.append((L, (i, j), (i2, j2), at(B.site_xy(i, j)), at(B.site_xy(i2, j2)), halves,
                                      "site %d,%d-%d,%d" % (i, j, i2, j2)))
    # the plan-only balls (issue 153): their via sites and strips as the assignment planned them, against the board
    ph_use, ph_site = collections.Counter(), {}
    if "plan_only" in more:
        if plan is None:
            raise data.FanError("%s: unconnected = \"low\": the check holds the board against the plan-only balls of the "
                                "assignment (fan_assign.json, or --assign FILE)" % B.ref)
        pkeep = max(B.rules["via"] / 2 + s, B.rules["hole"] / 2 + h2c)
        for n, x in sorted(B.balls.items(), key=lambda kv: (kv[1].r, kv[1].c)):
            d = plan["balls"].get(n) or {}
            if not x.plan_only:
                continue
            if not (d.get("layer") or d.get("via") or d.get("nodes")):  # issue 196 (user 2026-12-07): a plan-only ball counts
                fail["plan_only"].append({"ball": n, "what": "left", "pos": pt(at(B.xy(x.c, x.r)))})     # as a signal
                continue
            if d.get("via"):
                q = tuple(d["via"]["site"])
                if q in site_via:
                    fail["plan_only"].append({"ball": n, "what": "via site", "site": list(q), "pos": pt(at(B.site_xy(*q))),
                                                "net": cu.vias[site_via[q][0]][0]})
                else:
                    ph_site[q] = pkeep
            if d.get("layer") and d.get("nodes"):
                nodes = [tuple(q) for q in d["nodes"]]
                for a_, b_ in zip(nodes, nodes[1:]):
                    # flank wants the two nodes sorted (a step north or west would land a strip further on: issue 158)
                    ph_use[d["layer"], tuple(B.flank(d["layer"], min(a_, b_), max(a_, b_))[0])] += 1
                for q in (nodes if d["layer"] == B.pad_layer else ()):
                    if q in site_via:
                        fail["plan_only"].append({"ball": n, "what": "track over a via", "site": list(q), "pos": pt(at(B.site_xy(*q))),
                                                    "net": cu.vias[site_via[q][0]][0]})
    plan_notes = []
    if "plan" in more:
        fail["plan"] = plan_item(B, cu, plan, at, site_via, w, s, h2c, fill_idx=fill_idx)
        # issue 252: fill copper there is a note, not a failure
        plan_notes = [x for x in fail["plan"] if x.get("fill")]
        fail["plan"] = [x for x in fail["plan"] if not x.get("fill")]
    fill_res = None
    if "fill" in more:                                           # issue 187
        if plan is None:
            raise data.FanError("%s: fill: the check holds the board against the vias the assignment filled in "
                                "(fan_assign.json, or --assign FILE)" % B.ref)
        fail["fill"], fill_res = fill_item(B, b, cu, plan, at, site_via, fill_at, fill_idx, rect,
                                           drawn=True)    # (issue 259: [geometry] fill = "last" always)
    power_res = None
    if "neck" in more:                                           # issue 196: the supplies' widest way out
        from Tools.KiCadDesignTools.planning.fanout import neck
        fail["neck"], power_res = neck.check_item(B, cu, C, plan, s, h2c)
    full = 0
    used = collections.Counter()
    for L, qa, qb, a, c, halves, label in gates:
        # issue 222: in its own pad; issue 226 (K281): in its own via (a pair's lead that starts off its via's centre,
        # inside the via's copper, on a via at the gate's end: r4's L6 28,23-28,24)
        inner_ = (B.rules["pad"] / 2.0 if L == B.pad_layer else B.rules["via"] / 2.0) if B.pair_cls else 0.0
        nets = [cu.segs[k][0] for k in on_layer.get(L, ()) if crosses(cu.segs[k][2], cu.segs[k][3], a, c, inner_)]
        k_ph = ph_use.get((L, (qa, qb)), 0)
        if not nets and not k_ph:
            continue
        room = data.strip_cap(math.hypot(c[0] - a[0], c[1] - a[1]), w, s, halves)
        if nets:
            used[L] += 1
            if len(nets) > room:
                fail["capacity"].append({"layer": L, "between": label, "pos": pt(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)),
                                         "tracks": len(nets), "room": room, "obstacles": len(halves), "nets": sorted(nets)})
            elif len(nets) == room:
                full += 1
        if k_ph or (L != B.pad_layer and any(q in ph_site for q in (qa, qb))):
            halves2 = halves + ([ph_site[q] for q in (qa, qb) if q in ph_site] if L != B.pad_layer else [])
            room2 = data.strip_cap(math.hypot(c[0] - a[0], c[1] - a[1]), w, s, halves2)
            if len(nets) + k_ph > room2 and len(nets) <= room:
                fail["plan_only"].append({"what": "strip", "layer": L, "between": label, "pos": pt(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)),
                                            "tracks": len(nets), "plan_only": k_ph, "room": room2, "nets": sorted(nets)})
    # hole to track: every via of the rule area against the tracks of other nets
    tg = Grid()
    for k, (n, lay, a, c, tw) in enumerate(cu.segs):
        tg.add(k, _box(a, c, tw / 2))
    for k in in_area:
        n, p, d, h = cu.vias[k]
        for t in tg.near(_box(p, p, h / 2 + h2c)):
            tn, lay, a, c, tw = cu.segs[t]
            if tn == n:
                continue
            gap = seg_dist(p, a, c) - h / 2 - tw / 2
            if gap < h2c - EPS:
                fail["hole_track"].append({"via": pt(p), "net": n, "hole": r4(h), "track_net": tn, "layer": lay,
                                           "gap": r4(gap), "need": r4(h2c)})
    fail["hole_track"].sort(key=lambda f: (f["via"], f["layer"], f["track_net"]))
    # issue 167 (#68): tracks of a plane net (its ties and dog-bones) in the rule area that cross or meet at 90 degrees or
    # less outside the pads and vias of their net (two ties through one empty via site; DRC's track_angle)
    from Tools.KiCadDesignTools.planning.fanout import geometry
    plane_nets = {x.net for x in B.balls.values() if x.kind == "plane"}
    mine = [k for k, (n, lay, a, c, _) in enumerate(cu.segs) if n in plane_nets and not (outside(a, rect) and outside(c, rect))]

    hg = geometry.gi(B.px) // 2                                 # issue 179: half a pitch on the geometry's grid

    def on_own(net, lay, p):
        if any((cu.pads[k].layers is None or lay in cu.pads[k].layers) and in_pad(p, cu.pads[k]) for k in cu.by_net[net]["p"]):
            return True
        if net in lattice_nets and lay == B.pad_layer and \
                geometry.lattice_node(B, (geometry.gi(p[0] - C[0]), geometry.gi(p[1] - C[1])), hg):
            return True                                          # issue 179: the lattice's crossings and turns
        return any(math.hypot(p[0] - cu.vias[k][1][0], p[1] - cu.vias[k][1][1]) <= cu.vias[k][2] / 2 + EPS for k in cu.by_net[net]["v"])
    for c in geometry.net_corners([cu.segs[k][:4] for k in mine], TOUCH, on_own, CELL):
        fail["corner"].append({"net": c["net"], "layer": c["layer"], "pos": pt(c["pos"]), "angle": c["angle"], "crossing": c["crossing"]})
    if lattice_nets:                                             # issue 179: no orthogonal ball-to-ball track, no loose end
        fail["lattice"] = lattice_item(B, cu, pads, rect, lattice_nets)
    # issue 177: a ball's track changes its width once at most (narrow inside, wide outside); per layer and kind the
    # tracks, their changes, the most on one, the shortest run of one width on a track that changes
    steps = collections.defaultdict(lambda: {"tracks": 0, "changes": 0, "max": 0, "shortest": None})
    seen_ = set()
    pair_w = {}
    for name, x in sorted(B.balls.items(), key=lambda kv: (kv[1].r, kv[1].c)):
        if x.kind not in ("signal", "track"):
            continue
        rec = balls[name]
        vias = [(v[1], v[2]) for v in cu.vias if v[0] == x.net and pt(v[1]) in rec.get("vias", [])]
        for L in rec.get("layers", []):
            for chain in _chains_out(cu, x.net, L, pads[name] if L == B.pad_layer else None, vias, rect):
                if frozenset(chain) in seen_:
                    continue
                seen_.add(frozenset(chain))
                runs, joints, prev = [], [], None
                for k in chain:
                    _, _, a, c, tw = cu.segs[k]
                    ln = math.hypot(c[0] - a[0], c[1] - a[1])
                    if runs and abs(runs[-1][0] - tw) <= WTOL:
                        runs[-1][1] += ln
                    else:
                        runs.append([tw, ln, a if runs else None])
                        joints.append(None if prev is None else a if min(math.hypot(a[0] - e[0], a[1] - e[1]) for e in prev) <= TOUCH else c)
                    prev = (a, c)
                n = len(runs) - 1
                # issue 178: a [[track]] wide = "unit" track with exit_width may change twice, the second time wider,
                # outside the via field (its exit widening)
                second_exit = n == 2 and x.kind == "track" and bool(x.exit_w) and runs[2][0] > runs[1][0] + WTOL and outside(joints[2], field)
                if x.small and n == 2:                           # issue 188: a small supply of the small level: from its thin
                    edge_ = (C[0] - B.ncol * B.px / 2, C[1] - B.nrow * B.py / 2, C[0] + B.ncol * B.px / 2, C[1] + B.nrow * B.py / 2)
                    deep = x.exit_from * B.px + 2 * WTOL         # start to its class width, then its exit widening within
                    second_exit = runs[1][0] > runs[0][0] + WTOL and runs[2][0] > runs[1][0] + WTOL and joints[2] is not None and \
                        min(joints[2][0] - edge_[0], edge_[2] - joints[2][0], joints[2][1] - edge_[1], edge_[3] - joints[2][1]) <= deep
                in_pair = bool(B.pair_base.get(name))
                if in_pair:                                      # issue 181: per pair its tracks' widths
                    pair_w.setdefault(name, []).append([r4(r[0]) for r in runs])
                q = steps[L, "pair" if in_pair else "track" if x.kind == "track" else "signal"]
                q["tracks"] += 1
                q["changes"] += n
                q["max"] = max(q["max"], n)
                if n:
                    low = r4(min(r[1] for r in runs))
                    q["shortest"] = low if q["shortest"] is None else min(q["shortest"], low)
                if x.small and P.solve["small_first"] in ("must", "lanes"):     # issue 188, fifth round: widen_small's pieces
                    second_exit = True
                cls_ = B.pair_cls.get(name) or next((B.pair_cls[a_] for a_, b_ in B.pairs if b_ == name and a_ in B.pair_cls), None)
                if n and cls_ is not None and cls_.get("own") and {r4(r[0]) for r in runs} <= {r4(cls_["width"]), r4(B.rules["track"])}:
                    pass                                         # issue 222 (round 3): narrowed to the narrowest, listed
                elif (n > 1 and not second_exit) or (n and in_pair):    # issue 181: a pair's track keeps one width
                    fail["steps"].append({"ball": name, "net": x.net, "layer": L, "changes": n, "widths": [r4(r[0]) for r in runs],
                                          "pos": pt(runs[1][2])})
    for e in pair_info:                                          # issue 181: the widths of the pair's two tracks
        e["widths"] = [sorted({v for ch in pair_w.get(q, []) for v in ch}) for q in e["balls"]]
    movers = [n for n, x in B.balls.items() if x.kind in ("signal", "track")]
    out = [n for n in movers if balls[n]["layers"]]
    by_layer = {L: sum(1 for n in out if L in balls[n]["layers"]) for L in cfg.signal_layers()}
    kinds = collections.Counter(x.kind for x in B.balls.values())
    res = {"rule_area": area, "rect": [r4(v) for v in rect], "centre": pt(C), "pitch": [B.px, B.py], "cols": B.ncol, "rows": B.nrow,
           "pad_layer": B.pad_layer, "rules": B.rules,
           "balls_by_kind": {k: kinds.get(k, 0) for k in ("signal", "track", "plane", "nc")},
           "movers": len(movers), "balls_out": len(out), "by_layer": by_layer,
           "vias": len(in_area), "vias_on_sites": len(site_via), "off_site": off_site, "shared": shared,
           "shared_grouped": len(grouped), "shared_ungrouped": ungrouped,
           "pairs": pairs, "pair_ends": pair_info, "strips_used": dict(used), "strips_full": full,
           **({"pairs_222": pair_totals(B, pair_info)} if B.pair_cls else {}),
           **({"own_via": own_rec} if own_rec is not None else {}),                   # issue 267
           "fail": fail, "failures": sum(len(v) for v in fail.values()), "balls": balls}
    for k in ("via", "low"):                                 # issue 153: only where there are any (here "low": plan-only)
        if kinds.get(k):
            res["balls_by_kind"][k] = kinds[k]
    if kinds.get("via"):
        res["via_only"] = {"balls": kinds["via"], "with_via": sum(1 for n, x in B.balls.items() if x.kind == "via" and balls[n]["vias"])}
    if tied:
        res["planes"] = {}
        for net, (n_balls, want) in data.need_vias(B).items():
            mine = [n for n in tied if B.balls[n].net == net]
            res["planes"][net] = {"balls": n_balls, "need": want,
                                  "vias": len({k for k, names in own_vias.items() if B.balls[names[0]].net == net}),
                                  "boned": sum(1 for n in mine if balls[n]["steps"] == 0),
                                  "tied": sorted((n for n in mine if balls[n]["steps"]), key=lambda n: (B.balls[n].r, B.balls[n].c))}
    res["practice"] = practice(P, B, cu, balls, pad_item, site_via, in_area, rect)                  # issue 161
    # issue 187: the centres of 2 x 2 blocks of a plane net's balls holding a via of it, for a net with `fill` or one
    # whose [reference.<ref>.planes.<net>] gives block_centres; the filled vias on the board
    ref_blk = {net for net, d in P.reference.get(B.ref, {}).get("planes", {}).items() if "block_centres" in d}
    for net in sorted(fill_nets(B) | ref_blk):
        if net in res["practice"]["planes"]:
            from Tools.KiCadDesignTools.planning.fanout import fill
            blk = fill.blocks(B, net)
            res["practice"]["planes"][net].update(blocks=len(blk), block_centres=sum(
                1 for q in blk if q in site_via and cu.vias[site_via[q][0]][0] == net))
    if fill_res is not None:
        res["practice"]["fill"] = fill_res
    if plan_notes:                                               # issue 252: fill copper on a planned way (a note)
        res["practice"]["plan_fill"] = {"count": len(plan_notes), "balls": sorted({x["ball"] for x in plan_notes})}
    if power_res is not None:                                    # issue 196
        res["power"] = power_res
    res["practice"]["steps"] = {L: {k: steps[L, k] for k in sorted(k_ for L_, k_ in steps if L_ == L)} for L in sorted({L_ for L_, _ in steps})}
    if pair_info:                                                # issue 181: the pairs with a width change (compare_runs)
        res["practice"]["pairs_stepped"] = sum(1 for e in pair_info if any(len(ch) > 1 for q in e["balls"] for ch in pair_w.get(q, [])))
    if zone_res is not None:                                 # issue 223
        res["pad_zones"] = zone_res
    if getattr(B, "corridors", None):                        # issue 226: listed, not judged
        res["corridors"] = corridors_item(B, cu, C, cfg.signal_layers(), w, s, h2c)
    if cap_res is not None:                                  # issue 76
        res["caps"] = cap_res
        res["practice"]["caps"] = {"placed": cap_res["placed"], "in_rings": cap_res["in_rings"], "in": cap_res["in"],
                                   "touch": cap_res["touch"], "stub": cap_res["stub"]}
    if any(x.kind == "track" and x.unit for x in B.balls.values()):     # issue 178: listed, not judged
        res["practice"]["small"] = small_item(B, cu, rect, plan)
    if any(x.kind == "track" and x.small for x in B.balls.values()):    # issue 188: listed, not judged
        res["practice"]["small_first"] = small_first_item(B, cu)
    if B.ref in P.reference:
        res["reference"] = compare(res["practice"], P.reference[B.ref])
    return res


def _seg_seg(a, b, c, d):
    """The least distance between two segments."""
    if _xs(a, b, c, d):
        return 0.0
    return min(seg_dist(a, c, d), seg_dist(b, c, d), seg_dist(c, a, b), seg_dist(d, a, b))


def _xs(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2, d3, d4 = o(c, d, a), o(c, d, b), o(a, b, c), o(a, b, d)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4


def _pad_seg(pad, a, b):
    """The least distance from a pad's copper to segment a-b (0 when it meets it)."""
    if pad.shape == "circle":
        return max(0.0, seg_dist(pad.pos, a, b) - pad.r)
    poly = pad.poly or [(pad.box[0], pad.box[1]), (pad.box[2], pad.box[1]), (pad.box[2], pad.box[3]), (pad.box[0], pad.box[3])]
    if in_pad(a, pad) or in_pad(b, pad):
        return 0.0
    return min(_seg_seg(a, b, p, q) for p, q in zip(poly, poly[1:] + poly[:1]))


CORR_EDGE = 0.006         # issue 226: mm a track's copper stays inside the ball rows' centre lines in the corridors item
                          # (with 0.09 tracks at 0.65 mm the centres within 0.599 mm of the line: the measurement's band)


def corridors_item(B, cu, C, layers, w, s, h2c):
    """Issue 226, the item `corridors` (listed, never failed): per corridor of the footprint (data.find_corridors) the
    vias in its zone (across within 0.95 pitch of its line, along from half a pitch before its first position to half a
    pitch after its last) by row (the row of sites on one side, the line, the other side), and per layer and position
    the room and the use, as the measurement of issue 226 counts them (tmp/corridor ex.py): through each position a
    straight track one pitch long along the corridor, its centre at any offset across where its copper stays between
    the two ball rows' centre lines (|offset| < pitch - track / 2) and it keeps the rules from every via (pad + clearance,
    hole + hole to copper), the balls (pad layer: pad + clearance) and the other parts' pads on that layer (clearance);
    each run of such offsets holds 1 + floor(length / (track + clearance)) tracks. Used: the nets of the tracks that
    cross the position's middle line inside that band. -> {"corridors": [...], "totals": {...}}."""
    out, tot = [], {"room": collections.Counter(), "used": collections.Counter(), "vias": 0, "two_rows": 0, "line_vias": 0}
    at = lambda xy: (C[0] + xy[0], C[1] + xy[1])
    pitch_of = lambda d: B.py if d == "row" else B.px
    for k in getattr(B, "corridors", ()):
        P_ = pitch_of(k["dir"])
        A_ = B.px if k["dir"] == "row" else B.py                 # along: one position
        ln = (lambda c, r: (B.xy(c, r)[1], B.xy(c, r)[0])) if k["dir"] == "row" else (lambda c, r: (B.xy(c, r)[0], B.xy(c, r)[1]))
        line_at, a0 = ln(*k["cells"][0])
        a1 = ln(*k["cells"][-1])[1]
        to_xy = (lambda al, ac: at((al, line_at + ac))) if k["dir"] == "row" else (lambda al, ac: at((line_at + ac, al)))
        of_xy = (lambda p: (p[0] - C[0], p[1] - C[1] - line_at)) if k["dir"] == "row" else \
            (lambda p: (p[1] - C[1], p[0] - C[0] - line_at))
        rows = [[], [], []]
        for net, p, d, h in cu.vias:
            al, ac = of_xy(p)
            if abs(ac) < 0.95 * P_ and a0 - A_ / 2 - EPS <= al <= a1 + A_ / 2 + EPS:
                rows[min(2, max(0, int(round(ac / (P_ / 2))) + 1))].append(net)
        lim = P_ - w / 2 - CORR_EDGE
        per = {L: [] for L in layers}
        use = {L: [] for L in layers}

        def box_of(pd):                                      # a pad's copper as a box (along, across); a turned one by
            if pd.shape == "circle":                         # its polygon's bounding box (never less than the copper)
                return None
            pts = pd.poly or [(pd.box[0], pd.box[1]), (pd.box[2], pd.box[3])]
            q = [of_xy(p) for p in pts]
            return (min(x for x, _ in q), max(x for x, _ in q), min(y for _, y in q), max(y for _, y in q))
        for (c, r) in k["cells"]:
            al0 = ln(c, r)[1]
            lo_a, hi_a = al0 - A_ / 2, al0 + A_ / 2
            near_v = []
            for net, p, d, h in cu.vias:
                al, ac = of_xy(p)
                if abs(al - al0) <= A_ / 2 + 0.5 and abs(ac) <= 1.5 * P_ + 0.5:
                    near_v.append((al, ac, ac, max(d / 2 + s, h / 2 + h2c) + w / 2))
            for L in layers:
                bans = []                                    # open intervals of centre offsets a track may not take
                obs = list(near_v)
                for pd in cu.pads:
                    if not (pd.layers is None or L in pd.layers):
                        continue
                    al, ac = of_xy(pd.pos)
                    if abs(al - al0) > A_ / 2 + 0.8 or abs(ac) > 1.5 * P_ + 0.8:
                        continue
                    bx = box_of(pd)
                    if bx is None:
                        obs.append((al, ac, ac, pd.r + s + w / 2))
                    else:
                        obs.append((None, bx, None, s + w / 2))
                for al, ac, ac2, need in obs:
                    if al is None:                           # a box: along span ac[0..1], across ac[2..3]
                        bx = ac
                        dx = max(0.0, bx[0] - hi_a, lo_a - bx[1])
                        lo_y, hi_y = bx[2], bx[3]
                    else:
                        dx = max(0.0, abs(al - al0) - A_ / 2)
                        lo_y = hi_y = ac
                    if need > dx:
                        e = math.sqrt(need * need - dx * dx)
                        bans.append((lo_y - e, hi_y + e))
                runs, cur = [], -lim
                for lo, hi in sorted(bans) + [(lim, lim + 1.0)]:
                    if lo > cur + 1e-9:
                        runs.append((cur, min(lo, lim)))
                    cur = max(cur, hi)
                    if cur >= lim:
                        break
                room = sum(int((hi - lo) / (w + s) + 1e-6) + 1 for lo, hi in runs if hi >= lo)
                per[L].append(room)
                a_, b_ = to_xy(al0, -lim), to_xy(al0, lim)
                nets = {cu.segs[q][0] for q in range(len(cu.segs)) if cu.segs[q][1] == L and crosses(cu.segs[q][2], cu.segs[q][3], a_, b_)}
                use[L].append(len(nets))
        rec = {"name": k["name"], "dir": k["dir"], "positions": len(k["cells"]),
               "vias": {"side0": len(rows[0]), "line": len(rows[1]), "side1": len(rows[2])},
               "rows": sum(1 for x in rows if x), "two_rows": bool(rows[0]) and bool(rows[2]),
               "room": {L: sum(v) for L, v in per.items()}, "used": {L: sum(v) for L, v in use.items()},
               "room_per_position": per}
        out.append(rec)
        tot["vias"] += sum(len(x) for x in rows)
        tot["line_vias"] += len(rows[1])
        tot["two_rows"] += int(rec["two_rows"])
        for L in layers:
            tot["room"][L] += rec["room"][L]
            tot["used"][L] += rec["used"][L]
    return {"corridors": out, "totals": {"corridors": len(out), "vias": tot["vias"], "line_vias": tot["line_vias"],
                                         "two_rows": tot["two_rows"], "room": dict(tot["room"]), "used": dict(tot["used"])}}


def plan_item(B, cu, plan, at, site_via, w, s, h2c, fill_idx=None):
    """Issue 173, the item `plan`: the plan-only balls' plan (fan_assign.json) against the copper on the board. A planned
    via (the rule area's via and hole at its site) nearer than the rules to a track (any layer: its pad the clearance,
    its hole the hole to copper) or to a via (pad to pad the clearance, hole to copper either way); a via standing on the
    site is the `plan_only` item's. A planned path (pad-layer: from the pad through its nodes, and the dog-bone to its
    planned via; other layers: from the planned via through its nodes) as a track of the narrow width on its centre
    line, nearer than the clearance to a track of a plane net (ties, dog-bones, links: copper the assignment did not
    count in the strips) or to a via off the via sites. -> [failures]."""
    pv, ph = B.rules["via"] / 2, B.rules["hole"] / 2
    plane_nets = {x.net for x in B.balls.values() if x.kind == "plane"}
    g = Grid()
    for k, (n, lay, a, c, tw) in enumerate(cu.segs):
        g.add(("s", k), _box(a, c, tw / 2))
    on_site = {k for k, _ in site_via.values()}
    for k, (n, p, d, h) in enumerate(cu.vias):
        g.add(("v", k), _box(p, p, d / 2))
    out, seen = [], set()
    fpos = [cu.vias[k][1] for k in sorted(fill_idx or ())]  # issue 252, fill = "last": the filled vias and their joins
    is_fill_v = lambda k: k in (fill_idx or ())
    is_fill_s = lambda k: any(math.hypot(p[0] - q[0], p[1] - q[1]) <= 1e-3 for p in fpos for q in (cu.segs[k][2], cu.segs[k][3]))
    for name, x in sorted(B.balls.items(), key=lambda kv: (kv[1].r, kv[1].c)):
        if not x.plan_only:
            continue
        d = (plan or {}).get("balls", {}).get(name) or {}
        vp = at(B.via_xy(d["via"]["site"])) if d.get("via") else None
        if vp is not None and tuple(d["via"]["site"]) not in site_via:
            for t, k in g.near(_box(vp, vp, pv + max(s, h2c) + 1.0)):
                if t == "s":
                    n, lay, a, c, tw = cu.segs[k]
                    dist = seg_dist(vp, a, c) - tw / 2
                    if dist - pv < s - EPS or dist - ph < h2c - EPS:
                        out.append(dict({"ball": name, "what": "via", "site": list(d["via"]["site"]), "pos": pt(vp), "net": n,
                                         "layer": lay, "gap": r4(dist - pv), "hole_gap": r4(dist - ph)}, **({"fill": True} if is_fill_s(k) else {})))
                else:
                    n, p, dv, hv = cu.vias[k]
                    dist = math.hypot(p[0] - vp[0], p[1] - vp[1])
                    if dist - dv / 2 - pv < s - EPS or dist - dv / 2 - ph < h2c - EPS or dist - hv / 2 - pv < h2c - EPS:
                        out.append(dict({"ball": name, "what": "via", "site": list(d["via"]["site"]), "pos": pt(vp), "net": n,
                                         "layer": "via", "gap": r4(dist - dv / 2 - pv), "hole_gap": r4(min(dist - dv / 2 - ph, dist - hv / 2 - pv))},
                                        **({"fill": True} if is_fill_v(k) else {})))
        lines = []
        if d.get("layer") and d.get("nodes"):
            pad = d["layer"] == B.pad_layer
            start = at(B.xy(x.c, x.r)) if pad else vp
            if start is not None:
                pts = [start] + [at(B.site_xy(*q) if pad else B.xy(*q)) for q in d["nodes"]]
                lines += [(d["layer"], a, c) for a, c in zip(pts, pts[1:])]
        if vp is not None and tuple(d["via"]["site"]) not in site_via:     # its dog-bone (a via there: `plan_only`)
            lines.append((B.pad_layer, at(B.xy(x.c, x.r)), vp))
        for L, a, c in lines:
            for t, k in g.near(_box(a, c, w / 2 + s + 0.5)):
                if t == "s":
                    n, lay, p0, p1, tw = cu.segs[k]
                    if lay != L or n not in plane_nets:
                        continue
                    gap = geometry_seg_seg(a, c, p0, p1) - tw / 2 - w / 2
                    what = "track"
                else:
                    if k in on_site:
                        continue
                    n, p, dv, hv = cu.vias[k]
                    gap = seg_dist(p, a, c) - dv / 2 - w / 2
                    what = "via"
                if gap < s - EPS and (name, n, what, k) not in seen:
                    seen.add((name, n, what, k))
                    fl_ = is_fill_s(k) if t == "s" else is_fill_v(k)
                    out.append(dict({"ball": name, "what": "path", "layer": L, "pos": pt(((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)),
                                     "net": n, "by": what, "gap": r4(gap)}, **({"fill": True} if fl_ else {})))
    return out


def _pad_dist(p, pad):
    """Distance from point p to a pad's copper (0 inside)."""
    if in_pad(p, pad):
        return 0.0
    if pad.shape == "circle":
        return math.hypot(p[0] - pad.pos[0], p[1] - pad.pos[1]) - pad.r
    if pad.poly:
        return min(seg_dist(p, a, c) for a, c in zip(pad.poly, pad.poly[1:] + pad.poly[:1]))
    x0, y0, x1, y1 = pad.box
    return math.hypot(max(x0 - p[0], 0.0, p[0] - x1), max(y0 - p[1], 0.0, p[1] - y1))


def fill_item(B, b, cu, plan, at, site_via, fill_at, fill_idx, rect, drawn=False):
    """Issue 187, the item `fill`: the vias the assignment filled in (fan_assign.json "fill") on the board. Each must be
    there (a via of its net at its site: `missing` otherwise, the board drawn from another assignment), keep the
    clearance (its pad) and the hole to copper (its hole) from every other net's track (any layer), via and pad, stand
    on no plan-only ball's planned via site or pad-layer path node, and lie in no part's courtyard (the BGA's own aside)
    unless on a pad of that part of its own net; and a via of a fill net on a via site that neither the assignment nor
    its fill holds is a leftover of an earlier draw (`stale`). -> (failures, {"vias", "on_board"})."""
    from Tools.KiCadDesignTools.planning.fanout import caps as caps_
    s, h2c = B.rules["clearance"], B.rules["hole_clearance"]
    out, found = [], {}
    for q, net in sorted(fill_at.items()):
        p = at(B.site_xy(*q))
        k = next((k for k in sorted(fill_idx) if math.hypot(cu.vias[k][1][0] - p[0], cu.vias[k][1][1] - p[1]) <= 1e-3), None)
        if k is None:
            out.append({"what": "missing", "site": list(q), "net": net, "pos": pt(p), "by": "-"})
        else:
            found[q] = k
    g = Grid()
    for k, (n, lay, a, c, tw) in enumerate(cu.segs):
        g.add(("s", k), _box(a, c, tw / 2))
    for k, (n, p, d, h) in enumerate(cu.vias):
        g.add(("v", k), _box(p, p, d / 2))
    for k, pad in enumerate(cu.pads):
        g.add(("p", k), pad.box)
    planned = {}
    for name, d in plan.get("balls", {}).items():
        if name in B.balls and B.balls[name].plan_only:
            if d.get("via"):
                planned[tuple(d["via"]["site"])] = name
            if d.get("layer") == B.pad_layer:
                for q in d.get("nodes") or []:
                    planned.setdefault(tuple(q), name)
    for q, k in sorted(found.items()):
        net, p, dv, hv = cu.vias[k]
        hit = []
        for t, j in g.near(_box(p, p, dv / 2 + max(s, h2c) + 0.6)):
            if t == "s":
                n, lay, a, c, tw = cu.segs[j]
                if n == net:
                    continue
                dist = seg_dist(p, a, c) - tw / 2
                if dist - dv / 2 < s - EPS or dist - hv / 2 < h2c - EPS:
                    hit.append("%s track of %s %.4f mm" % (lay, n, dist - dv / 2))
            elif t == "v":
                n, p2, d2, h2 = cu.vias[j]
                if j == k or n == net:
                    continue
                dist = math.hypot(p2[0] - p[0], p2[1] - p[1])
                if dist - dv / 2 - d2 / 2 < s - EPS or dist - hv / 2 - d2 / 2 < h2c - EPS or dist - dv / 2 - h2 / 2 < h2c - EPS:
                    hit.append("via of %s %.4f mm" % (n, dist - dv / 2 - d2 / 2))
            else:
                pad = cu.pads[j]
                if (pad.net or None) == net:
                    continue
                dist = _pad_dist(p, pad)
                if dist - dv / 2 < s - EPS or dist - hv / 2 < h2c - EPS:
                    hit.append("pad of %s %.4f mm" % (pad.net or "no net", dist - dv / 2))
        if q in planned:
            hit.append("plan-only ball %s's planned way" % planned[q])
        for ref, f in sorted(b.fp.items()) if not drawn else ():     # (issue 252, fill = "last": pads and stubs by DRC)
            if ref == B.ref or not f.get("crt") or not caps_.in_poly(p, [tuple(c) for c in f["crt"]]):
                continue
            if not any((pd.net or None) == net and in_pad(p, pd) for pd in b.by_ref.get(ref, [])):
                hit.append("inside the courtyard of %s" % ref)
        for h_ in hit:
            out.append({"what": "near", "site": list(q), "net": net, "pos": pt(p), "by": h_})
    nets = fill_nets(B)
    assigned = {tuple(v["site"]) for v in plan.get("vias", [])}
    for q, (k, _keep) in sorted(site_via.items()):
        if cu.vias[k][0] in nets and q not in assigned and q not in fill_at:
            out.append({"what": "stale", "site": list(q), "net": cu.vias[k][0], "pos": pt(cu.vias[k][1]), "by": "-"})
    return out, {"vias": len(fill_at), "on_board": len(found)}


def lattice_item(B, cu, pads, rect, nets):
    """Issue 179, the item `lattice`: the pad-layer tracks of a net of a [[plane]] entry with mesh = "lattice" inside the
    rule area: a track from the pad of one ball of the net to the pad of its orthogonal neighbour of the net (straight,
    one pitch: the official boards have 2 of 140, the lattice none), and a track end that lies on no pad and no via of
    the net and meets no other track of it (a loose end). -> [failures]."""
    out = []
    pitch = min(B.px, B.py)
    for net in sorted(nets):
        mine = [k for k in cu.by_net[net]["s"] if cu.segs[k][1] == B.pad_layer and not (outside(cu.segs[k][2], rect) and outside(cu.segs[k][3], rect))]
        own_pads = [(n, pads[n]) for n, x in B.balls.items() if x.net == net]
        vias = [cu.vias[k] for k in cu.by_net[net]["v"]]
        g = Grid()
        for k in cu.by_net[net]["s"]:
            if cu.segs[k][1] == B.pad_layer:
                g.add(k, _box(cu.segs[k][2], cu.segs[k][3], TOUCH))
        pad_of = lambda e: next((n for n, p in own_pads if abs(e[0] - p.pos[0]) <= p.r + EPS and abs(e[1] - p.pos[1]) <= p.r + EPS
                                 and in_pad(e, p)), None)
        for k in mine:
            _, lay, a, c, _ = cu.segs[k]
            pa, pc = pad_of(a), pad_of(c)
            if pa and pc and pa != pc and (abs(a[0] - c[0]) <= EPS) != (abs(a[1] - c[1]) <= EPS) and \
                    abs(math.hypot(c[0] - a[0], c[1] - a[1]) - pitch) <= 0.01:
                out.append({"net": net, "what": "ortho", "balls": sorted((pa, pc)), "pos": pt(a)})
            for e, p_ in ((a, pa), (c, pc)):
                if p_ or outside(e, rect) or any(math.hypot(e[0] - v[1][0], e[1] - v[1][1]) <= v[2] / 2 + EPS for v in vias):
                    continue
                if any(j != k and seg_dist(e, cu.segs[j][2], cu.segs[j][3]) <= TOUCH for j in g.near(_box(e, e, TOUCH))):
                    continue
                out.append({"net": net, "what": "loose", "pos": pt(e)})
    return out


def geometry_gi(v):
    from Tools.KiCadDesignTools.planning.fanout import geometry
    return geometry.gi(v)


def geometry_lattice_node(B, p, h, tol):
    from Tools.KiCadDesignTools.planning.fanout import geometry
    return geometry.lattice_node(B, p, h, tol)


def geometry_seg_seg(a, b, c, d):
    from Tools.KiCadDesignTools.planning.fanout import geometry
    return geometry._seg_seg(a, b, c, d)


def practice(P, B, cu, balls, pad_item, site_via, in_area, rect):
    """Issue 161, numbers to set beside a reference board's (listed, never failed): the vias on the outermost row of
    via sites, ring 1's slots with a via in front of them (on that row), the signal balls per ring that leave on the pad
    layer straight from their pad (no via in their own copper), each plane net's vias in the rule area and its balls'
    pieces on the pad layer (pad-layer tracks and vias join them), and the least gap between a signal track and
    another net's track on one layer inside the rule area with the share of the signal tracks' length at the rule
    area's clearance (within 1 um of it)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry
    edge = sorted(q for q in site_via if B.is_edge(q))
    slots = B.slots()
    rings = collections.defaultdict(lambda: [0, 0])
    for n, x in B.balls.items():
        if x.kind == "signal":
            k = str(B.ring(x.c, x.r))
            rings[k][1] += 1
            rings[k][0] += 1 if B.pad_layer in balls[n].get("layers", []) and not balls[n].get("vias") else 0
    pad = B.pad_layer
    planes = {}
    for net in sorted({x.net for x in B.balls.values() if x.kind == "plane"}):
        mine = [n for n, x in B.balls.items() if x.kind == "plane" and x.net == net]
        item_ball = {pad_item[n]: n for n in mine}
        piece, sizes = {}, []
        for n in mine:
            if n in piece:
                continue
            got = cu.reach(net, pad_item[n], lambda it: it[0] != "s" or cu.segs[it[1]][1] == pad)
            members = sorted({item_ball[it] for it in got if it in item_ball} | {n})
            for m in members:
                piece[m] = len(sizes)
            sizes.append(len(members))
        planes[net] = {"balls": len(mine), "vias": sum(1 for k in in_area if cu.vias[k][0] == net), "pieces": len(sizes),
                       "largest": max(sizes) if sizes else 0}
        # issue 179: the lattice's numbers as the official boards were measured (geometry.plane_stats on the board's
        # pad-layer copper of the net, in the geometry step's grid units from the BGA centre)
        g_, C_ = geometry.gi, B.centre
        rel = lambda p: (g_(p[0] - C_[0]), g_(p[1] - C_[1]))
        items = [(rel(cu.segs[k][2]), rel(cu.segs[k][3]), g_(cu.segs[k][4])) for k in cu.by_net[net]["s"] if cu.segs[k][1] == pad]
        st = geometry.plane_stats(B, net, items, g_(B.draw["tie"]) if B.draw["tie"] else None, g_(B.px) // 2,
                                  [rel(cu.vias[k][1]) for k in cu.by_net[net]["v"]], g_(B.rules["pad"]) // 2)
        planes[net].update(on_lattice=st["on_lattice"], ortho=st["ortho"], thin_mm=st["thin_mm"] if B.draw["tie"] else None)
    # signal tracks against other nets' tracks, one layer, inside the rule area
    plane_nets = {x.net for x in B.balls.values() if x.kind == "plane"} | {P.ground}
    s = B.rules["clearance"]
    g = Grid()
    inside = [k for k, (n, lay, a, c, w) in enumerate(cu.segs) if not (outside(a, rect) and outside(c, rect))]
    for k in inside:
        g.add(k, _box(cu.segs[k][2], cu.segs[k][3]))
    least, tot, at_min = None, 0.0, 0.0
    # issue 175: with [geometry] space, per layer the share of the signal tracks' length below it, all (the tracks
    # counted here) and inside the ball field (the ball positions widened by half a pitch)
    space = B.space
    field = [B.centre[0] - B.ncol * B.px / 2, B.centre[1] - B.nrow * B.py / 2, B.centre[0] + B.ncol * B.px / 2, B.centre[1] + B.nrow * B.py / 2]
    per = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for k in inside:
        n, lay, a, c, w = cu.segs[k]
        if not n or n in plane_nets:
            continue
        ln = math.hypot(c[0] - a[0], c[1] - a[1])
        ivs, below = [], []
        for o in g.near(_box(a, c, w + max(4 * s, (space or 0) + w))):
            n2, lay2, a2, c2, w2 = cu.segs[o]
            if n2 == n or lay2 != lay:
                continue
            gap = geometry._seg_seg(a, c, a2, c2) - w / 2 - w2 / 2
            least = gap if least is None else min(least, gap)
            iv = geometry._near_seg(a, c, a2, c2, w / 2 + w2 / 2 + s + 0.001)
            if iv:
                ivs.append(iv)
            if space:
                iv = geometry._near_seg(a, c, a2, c2, w / 2 + w2 / 2 + space - 0.00005)
                if iv:
                    below.append(iv)
        tot += ln
        at_min += ln * geometry._covered(ivs)
        if space:
            q = per[lay]
            q[0] += ln
            q[1] += ln * geometry._covered(below)
            part = geometry._clip(a, c, field)
            if part:
                q[2] += ln * (part[1] - part[0])
                q[3] += ln * geometry._covered([(max(t0, part[0]), min(t1, part[1])) for t0, t1 in below if min(t1, part[1]) > max(t0, part[0])])
    out = {"edge_vias": len(edge), "edge_list": [{"site": list(q), "net": cu.vias[site_via[q][0]][0]} for q in edge],
           "ring1_slots": len(slots), "ring1_blocked": sum(1 for _, r in slots if r in site_via),
           "rings": {k: rings[k] for k in sorted(rings, key=int)}, "planes": planes,
           "track_gap": r4(least) if least is not None else None, "signal_mm": r4(tot), "at_min": round(at_min / tot, 4) if tot else 0.0}
    if space:
        out["space"] = {"space": space, "layers": {L: {"signal_mm": r4(q[0]), "below_space": round(q[1] / q[0], 4) if q[0] else 0.0,
                                                       "field_mm": r4(q[2]), "below_space_field": round(q[3] / q[2], 4) if q[2] else 0.0}
                                                   for L, q in sorted(per.items())}}
    return out


def small_item(B, cu, rect, plan=None):
    """Issue 178, listed, not judged: the nets of the [[track]] wide = "unit" entries on the board. Per net and in all
    ("all"): their tracks on the entry's layers inside the ball field (the ball positions widened by half a pitch) by
    width and layer, the share below the entry's width ("below", analysis.compare_runs: larger is worse) and at it or
    wider ("at_width"); the widths where their tracks cross the rule area's edge ("exit", the median in all); with the
    assignment (fan_assign.json) the balls it left narrow ("thin", compare_runs: more is worse)."""
    C = B.centre
    field = (C[0] - B.ncol * B.px / 2, C[1] - B.nrow * B.py / 2, C[0] + B.ncol * B.px / 2, C[1] + B.nrow * B.py / 2)
    from Tools.KiCadDesignTools.planning.fanout import geometry
    nets = sorted({x.net for x in B.balls.values() if x.kind == "track" and x.unit})
    per, tot = {}, {"mm": 0.0, "below": 0.0, "widths": collections.Counter(), "layers": collections.Counter(), "exit": []}
    for net in nets:
        W0 = next(x.width for x in B.balls.values() if x.kind == "track" and x.net == net)
        own = {L for x in B.balls.values() if x.kind == "track" and x.net == net for L in x.layers}   # not a capacitor's stub
        widths, layers, mm_, below, ex = collections.Counter(), collections.Counter(), 0.0, 0.0, []
        for k in cu.by_net[net]["s"]:
            _, lay, a, c, tw = cu.segs[k]
            if lay == B.pad_layer or lay not in own:
                continue
            if outside(a, rect) != outside(c, rect):
                ex.append(r4(tw))
            part = geometry._clip(a, c, field)
            if not part:
                continue
            ln = math.hypot(c[0] - a[0], c[1] - a[1]) * (part[1] - part[0])
            widths["%g" % r4(tw)] += ln
            layers[lay] += ln
            mm_ += ln
            below += ln if tw < W0 - WTOL else 0.0
        per[net] = {"width": W0, "field_mm": r4(mm_), "below": round(below / mm_, 4) if mm_ else None,
                    "at_width": round(1 - below / mm_, 4) if mm_ else None,
                    "widths": {k: r4(v) for k, v in sorted(widths.items(), key=lambda kv: float(kv[0]))},
                    "layers": {k: r4(v) for k, v in sorted(layers.items())}, "exit": sorted(ex)}
        tot["mm"] += mm_
        tot["below"] += below
        tot["widths"].update(widths)
        tot["layers"].update(layers)
        tot["exit"] += ex
    e = sorted(tot["exit"])
    out = {"nets": per, "all": {"field_mm": r4(tot["mm"]), "below": round(tot["below"] / tot["mm"], 4) if tot["mm"] else None,
                                "at_width": round(1 - tot["below"] / tot["mm"], 4) if tot["mm"] else None,
                                "widths": {k: r4(v) for k, v in sorted(tot["widths"].items(), key=lambda kv: float(kv[0]))},
                                "layers": {k: r4(v) for k, v in sorted(tot["layers"].items())},
                                "exit_median": (e[len(e) // 2] if len(e) % 2 else r4((e[len(e) // 2 - 1] + e[len(e) // 2]) / 2)) if e else None}}
    if plan is not None and plan.get("small") is not None:
        out["thin"] = len(plan["small"]["thin"])
        out["wide"] = plan["small"]["wide"]
    return out


def small_first_item(B, cu):
    """Issue 188, listed, not judged: the nets of the small level's supplies on the board, on their entries' layers (not
    the pad layer): inside the ball field (the ball positions widened by half a pitch) their length per width class
    (geometry.CLASSES) and its share, the share at 0.2 or wider ("at_02", analysis.compare_runs: smaller is worse), the
    pieces that cross the field's edge ("edge") and those at least 0.4 wide ("edge04", compare_runs: fewer is worse)."""
    from Tools.KiCadDesignTools.planning.fanout import geometry
    C = B.centre
    field = (C[0] - B.ncol * B.px / 2, C[1] - B.nrow * B.py / 2, C[0] + B.ncol * B.px / 2, C[1] + B.nrow * B.py / 2)
    nets = sorted({x.net for x in B.balls.values() if x.kind == "track" and x.small})
    cls, edge, edge04 = collections.Counter(), 0, 0
    for net in nets:
        own = {L for x in B.balls.values() if x.kind == "track" and x.net == net   # not a capacitor's stub; issue 240:
               for L in (x.win_layers or x.layers)}                                # with prefer, every layer of its entry
        for k in cu.by_net[net]["s"]:
            _, lay, a, c, tw = cu.segs[k]
            if lay == B.pad_layer or lay not in own:
                continue
            if outside(a, field) != outside(c, field):
                edge += 1
                edge04 += tw >= 0.4 - WTOL
            part = geometry._clip(a, c, field)
            if part:
                cls[geometry.width_class(tw)] += math.hypot(c[0] - a[0], c[1] - a[1]) * (part[1] - part[0])
    tot = sum(cls.values())
    return {"field_mm": r4(tot), "mm": {k: r4(cls.get(k, 0.0)) for k in geometry.CLASSES},
            "share": {k: round(cls.get(k, 0.0) / tot, 4) if tot else None for k in geometry.CLASSES},
            "at_02": round(sum(cls.get(k, 0.0) for k in geometry.CLASSES[2:]) / tot, 4) if tot else None,
            "edge": edge, "edge04": edge04}


def compare(got, ref):
    """Issue 161: the board's numbers beside a reference board's ([reference.<ref>]): a row per number given there, the
    references' values and whether the board's differs much (outside the references' range widened by tol, relative,
    and for counts by more than 2)."""
    rows = []

    def row(what, ours, refs, count=True):
        lo, hi = min(refs) * (1 - ref["tol"]), max(refs) * (1 + ref["tol"])
        far = ours is None or ((ours < lo or ours > hi) and (not count or min(abs(ours - x) for x in refs) > 2))
        rows.append({"what": what, "ours": ours, "ref": refs, "far": far})
    for k, name in (("edge_vias", "最外一排过孔位上的过孔"), ("ring1_blocked", "正前方有过孔的第 1 圈缝")):
        if k in ref:
            row(name, got[k], ref[k])
    for k, refs in ref["rings"].items():
        row("第 %s 圈从焊盘层直出的信号球" % k, got["rings"].get(k, [0, 0])[0], refs)
    for net, d in ref["planes"].items():
        mine = got["planes"].get(net)
        for k, name in (("vias", "过孔"), ("pieces", "焊盘层上的块数"), ("largest", "最大一块的球数"),
                        ("on_lattice", "格线上的长度占比"), ("ortho", "正交球到球连线"), ("thin_mm", "比 tie 细的线长 mm"),     # issue 179: three
                        ("block_centres", "2 × 2 块中心有孔的块数")):                                                         # issue 187
            if k in d:
                row("%s %s" % (net, name), mine.get(k) if mine else None, d[k], count=k not in ("on_lattice", "thin_mm"))
    if "track_gap" in ref:
        row("信号线到线的最小间距", got["track_gap"], ref["track_gap"], count=False)
    for k, name in (("placed", "背面电容摆上的颗数"), ("in_pad", "电容焊盘：孔在焊盘内"), ("touch", "电容焊盘：搭接"), ("stub", "电容焊盘：短线")):
        if k in ref.get("caps", {}):                         # issue 76
            row(name, (got.get("caps") or {}).get("in" if k == "in_pad" else k), ref["caps"][k])
    sm = (got.get("small") or {}).get("all") or {}
    for k, name, ours in (("in_field", "小电源球区内达到 width 的长度占比", sm.get("at_width")), ("exit", "小电源出口线宽中位", sm.get("exit_median"))):
        if k in ref.get("small", {}):                        # issue 178
            row(name, ours, ref["small"][k], count=False)
    sf = got.get("small_first") or {}
    for k, name, ours, cnt in (("share", "小电源球区内 0.2 及以上的长度占比", sf.get("at_02"), False),
                               ("edge04", "小电源到球区边至少 0.4 的条数", sf.get("edge04"), True)):
        if k in ref.get("small", {}) and sf:                 # issue 188
            row(name, ours, ref["small"][k], count=cnt)
    return {"boards": ref["boards"], "tol": ref["tol"], "rows": rows, "far": sum(1 for r in rows if r["far"])}


def run(board_dir, board_path=None, fan=None, assignment=None):
    """-> the result (a dict, the --json file). assignment: fan_assign.json (default: next to fan.toml's products),
    read only for the plan-only balls of a BGA with unconnected = "low" (issue 153) and the filled vias (issue 187)."""
    cfg, P, b, pr, bases = load(board_dir, board_path, fan)
    cu = Copper(b)
    res = {"tool": "planning.fanout.check", "board": b.path.replace("\\", "/"), "fan": P.fan_path.replace("\\", "/"),
           "pair_bases": bases, "bga": {}}
    plan = None
    path = assignment or os.path.join(P.home, "fan_assign.json")
    if any(x.plan_only for B in P.bgas.values() for x in B.balls.values()) or any(fill_nets(B) for B in P.bgas.values()):
        try:
            plan = json.load(open(path, encoding="utf-8"))["bga"]
        except FileNotFoundError:
            raise data.FanError("no %s: the check holds the board against the plan-only balls and the filled vias of the "
                                "assignment (unconnected = \"low\", [[plane]] fill; --assign FILE names another)" % path)
    elif any(B.pairs or any(x.kind == "track" and x.unit for x in B.balls.values()) or lattice_of(B) or getattr(B, "floors", None)
             for B in P.bgas.values()) and os.path.isfile(path):
        plan = json.load(open(path, encoding="utf-8"))["bga"]          # issue 160: which pairs it left as two tracks
                                                                       # (issue 178: and which wide tracks narrow;
                                                                       # issue 264: which lattice balls' vias are off the corner sites;
                                                                       # issue 267: the balls' assigned vias, own_via)
    for ref, B in P.bgas.items():
        res["bga"][ref] = check_bga(cfg, P, B, b, pr, bases, cu, plan.get(ref) if plan else None)
    try:                                                     # issue 310: a product resumed from a saved stage is for trials
        resumed = {r: D["resumed"] for r, D in json.load(open(path, encoding="utf-8"))["bga"].items() if D.get("resumed")}
    except (OSError, ValueError, KeyError):
        resumed = {}
    for ref, D in res["bga"].items():
        if ref in resumed:
            D["fail"]["resumed"] = [resumed[ref]]
            D["failures"] += 1
    res["failures"] = sum(D["failures"] for D in res["bga"].values())
    return res


# ---------------------------------------------------------------------------------------------------- report
def report(res):
    from Tools.KiCadDesignTools.planning.fanout import stages

    def rest(*Ds):
        """issue 310: a resumed product fails by itself; is anything else wrong?"""
        n = sum(len(D["fail"].get("resumed", ())) for D in Ds)
        more = sum(D["failures"] for D in Ds) - n
        return "" if not n else "（续跑的结果，此外没有别的问题）" if not more else "（续跑的结果，另有 %d 处）" % more
    o = []
    w = o.append
    w("BGA 扇出检查（planning.fanout.check，读板子）：%s" % os.path.basename(res["board"]))
    for ref, D in res["bga"].items():
        K, r = D["balls_by_kind"], D["rules"]
        w("")
        w("== %s：%d × %d 位，球距 %g × %g，焊盘层 %s；规则区 %s %s" % (ref, D["cols"], D["rows"], D["pitch"][0], D["pitch"][1],
                                                          D["pad_layer"], D["rule_area"], D["rect"]))
        w("球：信号 %d，走线的电源 %d，平面（电源和地）%d，无网络 %d；规则值：线 %g，间距 %g，孔到铜 %g，焊盘 %g" % (
            K["signal"], K["track"], K["plane"], K["nc"], r["track"], r["clearance"], r["hole_clearance"], r["pad"]))
        w("出到规则区外：%d / %d；各层：%s" % (D["balls_out"], D["movers"], "，".join("%s %d" % kv for kv in D["by_layer"].items())))
        w("过孔：规则区内 %d 个（在过孔位上 %d 个）；共用过孔 %d 处%s" % (D["vias"], D["vias_on_sites"], len(D["shared"]),
                                                       "：" if D["shared"] else ""))
        for v in D["shared"]:
            w("  %s：%s 共用（%.4f, %.4f）" % (v["net"], " + ".join(v["balls"]), v["pos"][0], v["pos"][1]))
        if D["shared"]:
            w("共用过孔的狗骨成组（%s*，规则 corner_shared_via 放行组内两条线的夹角）：%d / %d%s" % (
                SHARED, D["shared_grouped"], len(D["shared"]), "；没成组的（DRC 照报夹角）：" + "，".join(
                    "%s（%.4f, %.4f）" % (v["net"], *v["pos"]) for v in D["shared_ungrouped"]) if D["shared_ungrouped"] else ""))
        if D["off_site"]:
            w("球阵里不在过孔位上的过孔（只列出，不算通道的障碍；走廊线上的另算在通道里）：" + "，".join("%s（%.4f, %.4f）" % (v["net"], *v["pos"]) for v in D["off_site"]))
        if D.get("corridors"):                               # issue 226
            T = D["corridors"]["totals"]
            w("[corridors] 空球走廊 %d 条（只列出）：过孔 %d 个（线上 %d），两侧都有过孔的 %d 条；能顺走廊直走的线（每位置一个截面、"
              "求和）%s；用到 %s" % (T["corridors"], T["vias"], T["line_vias"], T["two_rows"],
                                  "，".join("%s %d" % kv for kv in sorted(T["room"].items())), "，".join("%s %d" % kv for kv in sorted(T["used"].items()))))
            for c in D["corridors"]["corridors"]:
                w("  %-10s 过孔 一侧 %d / 线上 %d / 另一侧 %d；直走 %s；用到 %s" % (
                    c["name"], c["vias"]["side0"], c["vias"]["line"], c["vias"]["side1"],
                    " ".join("%s %d" % kv for kv in sorted(c["room"].items())), " ".join("%s %d" % kv for kv in sorted(c["used"].items()))))
        w("差分对（board.toml [[pairs.group]]，两根都在本 BGA 上）：%s" % (" ".join(D["pairs"]) or "无"))
        for e in D.get("pair_ends", []):                     # issue 160: per pair, as on the board
            if "pitch" not in e:                             # issue 222: split by layer or side
                w("  %s（%s / %s）类 %s：拆开出，层 %s / %s，出口边 %s / %s" % (e["pair"], e["balls"][0], e["balls"][1], e["class"],
                                                                     e["layers"][0], e["layers"][1], e["sides"][0], e["sides"][1]))
                continue
            if "class" in e:                                 # issue 222
                w("  %s 类 %s%s，%s 边，过孔位 %s，到球区边 %s mm 处达到对距，最近的地过孔 %s%s" % (
                    e["pair"], e["class"], "（late）" if e["late"] else "", e["side"] or "-", " / ".join(str(v) for v in e["vias"]),
                    e["reach"], " / ".join(str(v) for v in e["gnd_via"]) or "-",
                    "；两根之间（全程）：" + "、".join(e["between_any"]) if e["between_any"] else ""))
            w("  %s（%s / %s）%s：线头中心距 %s，%s；未并行 %s%s" % (
                e["pair"], e["balls"][0], e["balls"][1], e["layer"], "%.4f" % e["pitch"] if e["pitch"] is not None else "-",
                "中间夹着 " + "、".join(e["between"]) if e["between"] else "中间没有别的线或过孔",
                "%.3f / %.3f mm（并上于 %s）" % (e["uncoupled"][0], e["uncoupled"][1], e["join"]) if e["uncoupled"] else "-",
                "" if e["unit"] is None else "；分配步%s" % ("成对出" if e["unit"] else "拆开出")) +
              ("；线宽 %s / %s" % tuple("/".join("%g" % v for v in ws) or "-" for ws in e["widths"]) if "widths" in e else ""))   # issue 181
        w("通道：用到的 %s；正好满的 %d 条（只列出）" % ("，".join("%s %d 条" % kv for kv in sorted(D["strips_used"].items())) or "无", D["strips_full"]))
        if "via_only" in D:
            w("只要过孔的球：%d 个，接到自己过孔的 %d 个" % (D["via_only"]["balls"], D["via_only"]["with_via"]))
        if "caps" in D:                                      # issue 76
            Q = D["caps"]
            w("背面电容：清单 %d 颗，在背面规则区内 %d 颗（进最外圈 %d 颗）；焊盘接过孔 孔在焊盘内 %d、搭接 %d、短线 %d%s" % (
                Q["wanted"], Q["placed"], Q["in_rings"], Q["in"], Q["touch"], Q["stub"],
                "；不在：" + " ".join(Q["absent"]) if Q["absent"] else ""))
        if D.get("pad_zones"):                               # issue 223
            w("垫块的铜皮（板上 %s*）：%s" % ("fanout-pad:", "，".join("%s %d 块（过孔 %d 组）%.2f mm²" % (k, v["pieces"], v["groups"], v["area"])
                                                               for k, v in D["pad_zones"].items())))
        for net, s in D.get("planes", {}).items():
            w("平面网络 %s：球 %d，过孔 %d，有自己狗骨 %d，经连线到过孔 %d%s" % (
                net, s["balls"], s["vias"], s["boned"], len(s["tied"]), "：" + "，".join(s["tied"]) if s["tied"] else ""))
        if D.get("own_via"):                                 # issue 267: per net, the balls with a via of their own
            from Tools.KiCadDesignTools.planning.fanout.product import OWN_TEXT_CN, own_rule
            O = D["own_via"]
            w(OWN_TEXT_CN + "（按%s）：" % ("分配（fan_assign.json）的过孔位" if O["reading"] == "assignment" else
                                          "板上的铜（没有 fan_assign.json：补的孔和器件的孔分不出来）"))
            why = {"shares": "与 %s 同孔", "tied": "自己的铜到不了过孔，经别的球", "left": "没出去（没有过孔）",
                   "no via": "焊盘层上到不了过孔", "not credited": "到得了过孔，但那个孔已记给别的球"}
            for net, s in O["nets"].items():
                w("  %s %s（%s）：%d 个球里 %d 个有%s" % ("平面网络" if s["kind"] == "plane" else "小电源", net,
                                                     own_rule(s["how"], s["need"], s["balls"]), s["balls"], s["have"],
                                                     "，差 %d，不通过" % s["short"] if s["short"] else ""))
                for x in s["lacking"]:
                    w("    %s：%s%s" % (x["ball"], why[x["why"]] % x["with"] if "%s" in why[x["why"]] else why[x["why"]],
                                      "；最近的过孔 (%.4f, %.4f)，焊盘层 %.3f mm%s" % (x["via"][0], x["via"][1], x["mm"],
                                      "，经过 " + " ".join(x["through"]) if x["through"] else "") if x["via"] else ""))
        X = D.get("practice")
        if X:                                                # issue 161: listed, not judged
            w("最外一排过孔位上的过孔 %d 个%s；第 1 圈的缝 %d 条，正前方有过孔 %d 条" % (
                X["edge_vias"], "（%s）" % "，".join("%s %s" % (e["net"], e["site"]) for e in X["edge_list"]) if X["edge_list"] else "",
                X["ring1_slots"], X["ring1_blocked"]))
            w("从焊盘层直出的信号球（每圈 直出 / 信号球）：" + "，".join("第 %s 圈 %d / %d" % (k, v[0], v[1]) for k, v in X["rings"].items()))
            w("平面网络在焊盘层：" + "；".join("%s 球 %d、区内过孔 %d、连成 %d 块、最大 %d 球、格线占比 %.1f%%、正交球到球 %d 条%s" % (
                net, p["balls"], p["vias"], p["pieces"], p["largest"], 100 * p["on_lattice"], p["ortho"],
                "、比 tie 细 %.3f mm" % p["thin_mm"] if p.get("thin_mm") is not None else "") +
                ("、2 × 2 块中心有孔 %d / %d 块" % (p["block_centres"], p["blocks"]) if "blocks" in p else "")      # issue 187
                for net, p in X["planes"].items()))
            if X.get("fill"):                                # issue 187
                w("分配步补的过孔：%d 个，板上有 %d 个" % (X["fill"]["vias"], X["fill"]["on_board"]))
            w("信号线到别的网络的线（同层、区内）：最小 %s mm；信号线 %.3f mm 里贴着规则间距 %g 的占 %.1f%%" % (
                X["track_gap"], X["signal_mm"], r["clearance"], 100 * X["at_min"]))
            if X.get("space"):                               # issue 175
                w("信号线到线小于偏好间距 %g 的长度占比（每层，球区内 / 全部）：%s" % (X["space"]["space"], "；".join(
                    "%s %.1f%% / %.1f%%" % (L, 100 * q["below_space_field"], 100 * q["below_space"]) for L, q in X["space"]["layers"].items())))
            if X.get("steps"):                               # issue 177
                K_ = {"signal": "单根信号", "pair": "差分对", "track": "[[track]]"}
                w("线宽变化（每层每类：线数，变化点，一根最多，变化的线上最短的一段 mm）：" + "；".join(
                    "%s %s %d 根 %d 处 最多 %d %s" % (L, K_.get(k, k), q["tracks"], q["changes"], q["max"],
                                                  "%g" % q["shortest"] if q["shortest"] is not None else "-")
                    for L, by in X["steps"].items() for k, q in by.items()))
            if "pairs_stepped" in X:                         # issue 181
                w("有线宽变化的差分对：%d 对" % X["pairs_stepped"])
            if X.get("small"):                               # issue 178
                A_ = X["small"]["all"]
                w("宽线出的小电源（[[track]] wide = \"unit\"）：球区内 %.3f mm，低于 width 的占 %s；各层 %s；出口线宽中位 %s%s" % (
                    A_["field_mm"], "%.1f%%" % (100 * A_["below"]) if A_["below"] is not None else "-",
                    "，".join("%s %.3f mm" % kv for kv in A_["layers"].items()) or "-", A_["exit_median"],
                    "；分配步按细线出 %d 球" % X["small"]["thin"] if "thin" in X["small"] else ""))
                for net, r in X["small"]["nets"].items():
                    w("  %s：球区内 %.3f mm（%s），低于 %g 的占 %s；出口 %s" % (
                        net, r["field_mm"], "，".join("%s: %.3f" % kv for kv in r["widths"].items()) or "-", r["width"],
                        "%.1f%%" % (100 * r["below"]) if r["below"] is not None else "-", " / ".join("%g" % v for v in r["exit"]) or "-"))
            if X.get("small_first"):                         # issue 188
                S_ = X["small_first"]
                pc = lambda v: "-" if v is None else "%.1f%%" % (100 * v)
                w("小电源（小电源一级）：球区内 %.3f mm，各宽度档 %s；0.2 及以上 %s；过球区边 %d 段，其中至少 0.4 的 %d 段" % (
                    S_["field_mm"], "，".join("%s %s" % (k, pc(v)) for k, v in S_["share"].items()), pc(S_["at_02"]), S_["edge"], S_["edge04"]))
        if D.get("power"):                                       # issue 196: one line per supply
            from Tools.KiCadDesignTools.planning.fanout import neck
            neck.report(w, D["power"])
        Rf = D.get("reference")
        if Rf:
            w("和参考板对照（%s；差得多的标 ≠，容差 %g 加计数差 > 2；只列出，不判）：" % ("、".join(Rf["boards"]) or "参考板", Rf["tol"]))
            for row in Rf["rows"]:
                w("  %s %s：本板 %s，参考 %s" % ("≠" if row["far"] else " ", row["what"], row["ours"],
                                            " / ".join("%g" % v for v in row["ref"])))
        F = D["fail"]
        for k in KINDS + tuple(x for x in MORE if x in F):
            items = F[k]
            if not items:
                w("[%s] %s：无" % (k, TITLE[k]))
                continue
            w("[%s] %s：%d 处" % (k, TITLE[k], len(items)))
            for f in items:
                if k == "no_via" and "reach" in f:
                    w("  %s %s（%.4f, %.4f）：%s，允许 %d 步" % (f["ball"], f["net"], f["pos"][0], f["pos"][1],
                                                         "经 %d 步连线才到过孔" % f["steps"] if f["steps"] else "连线也到不了过孔", f["reach"]))
                elif k in ("no_exit", "no_via", "via_only"):
                    w("  %s %s（%.4f, %.4f）" % (f["ball"], f["net"], f["pos"][0], f["pos"][1]))
                elif k == "fill":                            # issue 187
                    w("  %s %s（%.4f, %.4f）：%s" % (f["net"], f["site"], f["pos"][0], f["pos"][1], {
                        "missing": "分配步补的过孔板上没有", "stale": "板上的过孔不是这次分配的（上一次画的留下了）"}.get(f["what"], f["by"])))
                elif k == "resumed":                         # issue 310
                    for x in stages.lines(f):
                        w("  " + x)
                elif k == "caps":                            # issue 76
                    w("  %s%s（%.4f, %.4f）：%s" % (f["ref"], " 焊盘 %s %s" % (f["pad"], f["net"]) if "pad" in f else "", f["pos"][0], f["pos"][1], f["what"]))
                elif k == "neck":                            # issue 196
                    w("  %s %s：%d / %d 个过孔不到 %g，最窄 %s mm（%s），卡在 %s %s" % (
                        f["layer"], f["net"], f["below"], f["of"], f["neck"], f["least"], f["via"], " 和 ".join(f["between"]) or "-",
                        "(%.3f, %.3f)" % tuple(f["at"]) if f["at"] else ""))
                    if f.get("tracks"):                      # issue 196 follow-up
                        w("    块里有别的网络的线 %d 根：%s" % (len(f["tracks"]), "，".join(f["tracks"][:12])))
                elif k == "own_via":                         # issue 267
                    w("  %s：%d 个球，有自己过孔的 %d 个，要 %d 个（差 %d；按%s）：没有的 %s" % (
                        f["net"], f["balls"], f["have"], f["need"], f["need"] - f["have"],
                        "分配" if f["reading"] == "assignment" else "板上的铜", " ".join(f["lacking"])))
                elif k == "per_via":
                    w("  %s 过孔（%.4f, %.4f）接 %d 个球（%s），至多 %d" % (f["net"], f["via"][0], f["via"][1], len(f["balls"]),
                                                               " + ".join(f["balls"]), f["per_via"]))
                elif k == "reserve":
                    w("  留给 %s 的矩形 %s 里有 %s 的过孔（%.4f, %.4f）" % (f["net"], f["rect"], f["via_net"], f["via"][0], f["via"][1]))
                elif k == "plan_only" and f["what"] == "left":  # issue 196
                    w("  只规划的球 %s（%.4f, %.4f）：分配步没给它出路" % (f["ball"], f["pos"][0], f["pos"][1]))
                elif k == "plan_only" and f["what"] == "strip":
                    w("  %s %s（%.4f, %.4f）：板上 %d 根加只规划的球 %d 根，容得下 %d" % (f["layer"], f["between"], f["pos"][0], f["pos"][1],
                                                                  f["tracks"], f["plan_only"], f["room"]))
                elif k == "plan" and f["what"] == "via":       # issue 173
                    w("  只规划的球 %s 计划的过孔 %s（%.4f, %.4f）离 %s 的%s太近：焊盘间距 %.4f，孔到铜 %.4f" % (
                        f["ball"], f["site"], f["pos"][0], f["pos"][1], f["net"], "过孔" if f["layer"] == "via" else " %s 上的线" % f["layer"],
                        f["gap"], f["hole_gap"]))
                elif k == "plan":
                    w("  只规划的球 %s 计划的路径（%s，%.4f, %.4f）离 %s 的%s %.4f" % (f["ball"], f["layer"], f["pos"][0], f["pos"][1], f["net"],
                                                                "线" if f["by"] == "track" else "过孔", f["gap"]))
                elif k == "plan_only":
                    w("  只规划的球 %s 的%s %s（%.4f, %.4f）上有 %s 的过孔" % (f["ball"], "过孔位" if f["what"] == "via site" else "焊盘层的线经过的位",
                                                            f["site"], f["pos"][0], f["pos"][1], f["net"]))
                elif k == "pair" and "why" in f:                 # issue 160
                    w("  %s（%s / %s）%s：%s" % (f["pair"], f["balls"][0], f["balls"][1], f["layer"], "；".join(f["why"])))
                elif k == "pair":
                    w("  %s：%s / %s，层 %s / %s，出口边 %s / %s" % (f["pair"], ",".join(f["balls"][0]), ",".join(f["balls"][1]),
                                                           "+".join(f["layers"][0]), "+".join(f["layers"][1]),
                                                           "+".join(f["sides"][0]), "+".join(f["sides"][1])))
                elif k == "capacity":
                    w("  %s %s（%.4f, %.4f）：%d 根，容得下 %d（两侧障碍 %d）：%s" % (
                        f["layer"], f["between"], f["pos"][0], f["pos"][1], f["tracks"], f["room"], f["obstacles"], " ".join(f["nets"])))
                elif k == "exception":
                    w("  组 %s（%s，%s）：%s" % (f["group"], f["net"], "（%.4f, %.4f）" % tuple(f["pos"]) if f["pos"] else "-", f["why"]))
                elif k == "steps":                            # issue 177
                    w("  %s %s %s：线宽变了 %d 次（%s），第一处（%.4f, %.4f）%s" % (
                        f["ball"], f["net"], f["layer"], f["changes"], " → ".join("%g" % x for x in f["widths"]), f["pos"][0], f["pos"][1],
                        "；差分对的线不得变线宽" if f["changes"] == 1 else ""))   # issue 181
                elif k == "lattice":                          # issue 179
                    w("  %s（%.4f, %.4f）：%s" % (f["net"], f["pos"][0], f["pos"][1], "正交的球到球线 %s" % " - ".join(f["balls"])
                                                 if f["what"] == "ortho" else "断头（不在本网络的焊盘或过孔上，也不接别的线）"))
                elif k == "pad_block":                        # issue 196 part 2
                    w("  %s（%.4f, %.4f）：%s" % (f["net"], f["pos"][0], f["pos"][1], f["what"]))
                elif k == "courtyard":                        # issue 229 (its report line, issue 232)
                    w("  %s（%.4f, %.4f）：%s" % (f["ref"], f["pos"][0], f["pos"][1], f["what"]))
                elif k == "corner":                           # issue 167
                    w("  %s %s（%.4f, %.4f）：%s %.0f°" % (f["net"], f["layer"], f["pos"][0], f["pos"][1],
                                                     "两条线交叉，夹角" if f["crossing"] else "两条线相接，夹角", f["angle"]))
                else:
                    w("  过孔 %s（%.4f, %.4f）孔 %g 到 %s 上 %s 的线 %.4f，要 %g" % (
                        f["net"], f["via"][0], f["via"][1], f["hole"], f["layer"], f["track_net"], f["gap"], f["need"]))
        w("结论：%s" % ("扇出成立" if not D["failures"] else "不成立，%d 处" % D["failures"]) + rest(D))
    w("")
    w("合计：%s" % ("全部成立" if not res["failures"] else "%d 处不成立" % res["failures"]) + rest(*res["bga"].values()))
    return "\n".join(o) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("board_dir")
    ap.add_argument("board", nargs="?")
    ap.add_argument("--fan")
    ap.add_argument("--assign")
    ap.add_argument("--json")
    ap.add_argument("--txt")
    a = ap.parse_args(argv)
    try:
        res = run(a.board_dir, a.board, a.fan, a.assign)
    except data.FanError as e:
        print("fanout check: %s" % e)
        return 2
    text = report(res)
    print(text, end="")
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    if a.txt:
        with open(a.txt, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return 1 if res["failures"] else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
