"""BGA fan-out, the geometry step (spec #64 C, issue 75): what the assignment step decided, drawn. Pure Python, no
solver: every point follows from the assignment (each ball's via site, layer and path over the lattice) and the rule
values (the one search, issue 156, tries lane positions in a fixed order); a re-run writes the same bytes.

    python -m Tools.KiCadDesignTools.planning.fanout.geometry <board dir> [--fan FILE] [--assign FILE] [--out DIR]

    --fan FILE      another data file than <board dir>/fan.toml (or the core block's core/fan.toml, issue 71)
    --assign FILE   another assignment than fan_assign.json next to the products
    --out DIR       where the product goes (default: the board folder; for the core block's fan.toml its folder)

Each BGA's centre is recorded in the block's coordinates when the BGA is a part of the core block (core/place.toml
[parts]) or the fan.toml lies in core/, else in local board mm (issues 71, 156): a trial fan.toml outside core/ gives
the bytes core/ would.

Product: fan_geom.json and the report fan_geom.txt, to be committed and never edited by hand (a human intervention is
a `[[pin]]` in fan.toml, then assign and geometry again; the route step of the build redraws the geometry and stops on
a file that differs). planning.fanout.draw puts it on the board, planning.fanout.read gives the track ends to the
routes files and the fork tool.

What is drawn, per BGA (coordinates in mm relative to the BGA centre, on the 0.1 um grid; 0 / 45 / 90 degrees only):
  vias       one at every via site the assignment uses, of the rule area's via size.
  dog-bones  pad centre to via centre on the pad layer; a ground or supply ball's with fan.toml `bone` (when that is
             not clear of other copper: the track width, listed). Issue 264: a lattice net's ball whose via stands on
             an empty position (c, r, 0) or a corridor midpoint inside the field: bent at a corner site of the ball (a
             node of the lattice): two half-diagonals through the corner it shares with the position, or a
             half-diagonal to the corner on the midpoint's row (column) and the straight half pitch to the via; a corner
             with another net's via (drawn, filled later or planned) is not taken; where neither fits, the straight one
             and the reason (product "bent": bones, kept; links, links_kept).
  leads      every ball that leaves: from its pad (pad layer) or its via (other layers) through the strips of its path
             to `stub` outside the BGA's rule area. A ball of the outermost row leaves straight from its pad. Inside the
             field a track crosses each strip square to it, at its lane: the tracks of a strip keep track + clearance
             from centre to centre and stand as near the middle as the pads or vias at the strip's ends allow; between
             two strips it goes straight, or over one 45 degree piece (a turn round a pad or via, a change of lane, the
             way from its pad or via into the first strip). Where several tracks bend in one cell the 45 degree pieces
             are spread so that they keep the clearance; a track that starts on a pad or via may first run up to that
             pad's or via's radius along the cell's edge to make room. Issue 156: where that is not enough (three bends
             in one 0.8 mm cell: a lead from its pad, a change of lane and a turn), the tracks of one strip at the
             cell's sides, then of two, move within their strip's room, the smallest move first, until every cell at
             the ends of the moved strips fits and the tracks through them keep the clearance to the copper near them
             with no segment below the shortest; only such a cell is drawn otherwise than before.
  widths     `width` (the rule area's track width) everywhere; with fan.toml `wide`, the wider width wherever a piece
             is clear of pads, vias and other tracks at that width (rule profile C, RK3568: 0.1016, and 0.09 only
             where a track passes between two vias), in pieces not shorter than three widths.
  ties       fan.toml `tie`: orthogonally adjacent balls of one ground or supply net joined on the pad layer (the "井"
             pattern); a tie closer than the clearance to other copper (a via of another net in the cell beside it,
             a track through the strip) is left out and listed. A tie the assignment chose (issue 153: a ball of a
             [[bga.<ref>.plane]] net without a dog-bone of its own reaches one over it) must be drawn: not clear is a
             finding ("tie", exit 1), and without `tie` the step stops (exit 2).
  issue 153  a via-only ball: its via and dog-bone, no lead; a plan-only ball (a ball without a net the assignment
             planned): nothing drawn, not counted among the leads.
  track ends every lead's end outside the rule area with its layer, side, position and width, in order along each side.
  issue 160  a pair the assignment leaves as one unit: where its two tracks leave the field farther apart than the
             pair's pitch (one straight from an outermost pad, the other between two pads), the one that is not a
             pad's straight lead moves towards the other outside the field (one 45 degree piece on the rim nodes' line,
             or half a pitch beyond where that is not clear of other nets' pads and vias). Per pair the product has
             "unit", "why", "uncoupled" (each track's length from its pad or via to where the two stay within
             BEND_TOL = 1.1 pitches of each other to the end: lone(); 1.1 because at a 45 degree bend of two parallel
             tracks a corner stands pitch / cos 22.5 = 1.082 pitches from the other), "join" (that point on P) and
             "between" (the track ends between the two); the report lists them.
  issue 161  an outward via (a ring-1 plane ball's, one pitch beyond its pad) and its straight dog-bone; a pad-layer
             track that leaves between two of them keeps the via's clearance. fan.toml [geometry] space: the tracks
             of a strip side by side at track + space, and the 45 degree pieces of a cell as far apart, where they fit
             (else at the clearance); a pair unit's two tracks at the pair's pitch (data.py pair_gap); the product's
             "spacing" gives the least gap and the share of the leads' length at the clearance and below space. A
             [[track]] width: that supply's track at that width wherever it is clear (decided before the other
             leads), else the rule area's track. A [[plane]] entry with mesh = true: after everything else the
             diagonal neighbours of its nets joined through an empty via site where clear ("tie" tracks, like the
             orthogonal ones), and "mesh": {net: {"balls", "pieces", "largest", "diagonals", "ties"}} on the pad layer
             (ties, and dog-bones on a shared via). Without these keys the product is as before.
  issue 164  the mesh pass also joins a ball to a via of its net at one of its own corners (a neighbour's; the
             diagonal one's first; role "mesh", the via's "mesh" lists the balls, at most the entry's per_via on a via)
             and "mesh" counts why the balls outside the largest piece stay apart ("walled": only other nets between,
             "track", "via", "pad", "per_via"); a pair unit takes its pitch in every strip of its way or in none; a
             track straight through a cell keeps its line where the two strips differ by less than a 45 degree piece
             of the shortest segment.
  issue 167  [geometry] space is a preference that gives way (#69): a layer drawn with it whose cells do not fit or
             hold a segment below the shortest, where the layer drawn without it does not, is drawn again with those
             cells and the strips at their sides at the clearance, else without the preference at all; a layer without
             such a cell is drawn as before. The diagonal ties the assignment chose ([cost] plane_via) are drawn with the
             orthogonal ones (a finding when not clear); the mesh pass draws one diagonal through a via site, never two
             (#68). [bga.<ref>] pair_width: a pair unit's two tracks at that width from the point before the first
             strip they share, at pair_width + pair_gap apart; per pair "field" (width, gap, fell back to track +
             clearance or not, how long, where); the report notes a width below the rule area's narrowest.
  issue 169  [[plane]] link = true: after the mesh pass, links (role "link") join the net's pieces through the
             positions without a ball and the empty via sites (_links), and "mesh" counts them ("links").
  issue 171  a pair unit with a pitch of its own (pair_gap or pair_width): in a cell its two 45 degree pieces stand at
             the pitch (perpendicular), as its straight pieces do in the strips (each track's bend points offset
             accordingly; before, a cell spread them at track + clearance: the RK3568 DRAMs' 45 degree pieces at gap
             0.128 for 0.152), and with pair_width the pair's width starts where the two first run side by side at the
             pitch (the two 45 degree pieces into the first strip they share). A new finding `pair_gap` (with
             pair_gap): a segment of a unit at its pitch whose gap to the nearest parallel, overlapping segment of the
             other track (centre lines nearer than the pitch plus a track and a clearance) is more than 0.002 below
             pair_gap, or more than 0.002 above it where the two are within data.BEND_TOL pitches. [bga.<ref>]
             track_min: the width of the single tracks in the narrow places (the lanes', the signal dog-bones'), not
             below it; the supply and ground dog-bones' fallback and the links' keep the area's narrowest; values
             "track_min". Without pair_gap / pair_width / track_min the product is as before. Links (issue 169)
             as they come out on the board (#70): one that ends on a via keeps more than 90 degrees to the tracks of
             its net there (DRC judges a corner at a via centre, not at a pad centre: K68, K132), and one from a ball
             to a via counts on that via as the ball's dog-bone (the [[plane]] entry's per_via, as the fan-out check
             counts it).
  issue 173  the plan-only balls' plan (unconnected = "low"; still nothing of it drawn) is held by what is drawn after
             the assignment: a planned via stands for the lanes as a real via does (strips, cells, the moves of issue
             156, the close-up of issue 160), for the widths (a wide or [[track]] width falls back to the narrow one
             beside it) and for the supply and ground dog-bones (`bone` falls back); the ties not chosen by the
             assignment, the mesh pass's diagonals and dog-bones to a neighbour's via keep off the planned vias, dog-bones
             and pad-layer paths as the links do (left out: "plan_only" among the reasons in "mesh" apart). A new
             finding `plan` (only where there are plan-only balls): a track or via nearer to a planned via than the rules
             allow, a pad-layer dog-bone, tie, mesh dog-bone or link nearer to a planned pad-layer path or dog-bone (a
             track of the narrow width on its centre line) than the clearance. Every BGA: a wide piece needs exactly
             wide + clearance from another lead (before 0.1 um more: two lanes at track + space = wide + clearance,
             the RK3568 SoC's, stayed narrow from their last tight strip to the track end); with `wide` or a [[track]]
             width the product has "narrow" per layer (the share of the leads' length narrower than wanted, a pair's
             pair_width not counted; the median distance from the end of a lead's last narrow piece to the rule area's
             edge on its exit side, positive inside).
  issue 175  [geometry] space before `wide` (#79: lanes at track + space made wide + clearance, 0.1016 wide at gap
             0.090): a strip takes the first of wide + space (its single tracks at `wide`, a pair unit's at its pitch),
             track + space, track + clearance that fits; a cell its 45 degree pieces at wide + space where they fit;
             a cell worse with that (issue 167's test against the layer without any preference) gives the wide lanes
             up with the strips at its sides before it gives the space up; the width step widens a piece (`wide`, a
             [[track]] width) only where it keeps space from the other leads, so a wide track at the clearance from
             another lead does not occur. "spacing" has "layers": per layer the leads' length and the share below
             space, all and inside the ball field (the ball positions widened by half a pitch). Without space the
             product is as before.
  issue 179  [[plane]] mesh = "lattice" (`_lattice`): the official boards' pad-layer ground and big supplies inside the
             ball field, a regular 45 degree diamond lattice of half-diagonals between the ball positions and the via
             sites (R1 - R4 of the issue: from the net's balls and the positions without a ball to the corner sites
             that are empty or hold a via of the net, where clear at `tie`, else at each `thin` width, else at the rule
             area's narrowest; thin = false: `tie` only; no loose end, no island; two lines of the net cross at an empty
             site or position as a star), after everything else; no orthogonal ball-to-ball tie for these nets (R5; an
             assignment that chose one is refused: run it again). A ball's edge to another ball's via of the net is a
             dog-bone to it (role "mesh", within per_via, grouped with the via's dog-bones on the board as issue 164's);
             the other edges in straight runs, role "lattice", named by the balls at the run's ends ("A1-#3", "-#7");
             with link = true thin straight lines (R7, role "link") join what is left apart from the net's largest piece
             along a row of via sites or a column of empty positions. "mesh" per such net: plane_stats (the share on the
             lattice, orthogonal ball-to-ball tracks, lengths per width, thinner than `tie`, stars, tracks per ball,
             pieces / largest) and the pass's counts (edges, to_via, loose, islands, links, unjoined). A new finding
             `lattice`: an orthogonal ball-to-ball track or a loose end of such a net; the item `corner` leaves out the
             lattice's own nodes (its crossings and 90 degree turns there, which DRC's corner_angle still reports).
             Without mesh = "lattice" the product is as before.
  issue 76   the back-side capacitors the assignment placed: their stubs as tracks (role "cap", named "cap:<ref>", on
             the capacitors' layer) and "capacitors" ({"layer", "side", "placed": [{"ref", "lib", "pos", "theta", "side",
             "layer", "pads", "court"}], "stubs"}: what the draw step places); a new finding `caps`: a pad or stub nearer
             than the clearance to another net's track on that layer or to another net's via (hole to copper; a
             plan-only ball's planned via too), another net's track under a courtyard, a pad without its via, two
             courtyards overlapping. Without capacitors the product is as before.
  issue 178  a [[track]] wide = "unit" ball the assignment left wide ("wide" in fan_assign.json): its lane in every strip
             and its 45 degree pieces in every cell at its width (the room the assignment counted for it: k narrow
             tracks), so that its width (the [[track]] width, decided first, issue 161 / 177: narrow up to its last tight
             place, wide from there) holds from its via; with exit_width, from where the track has passed the outermost
             row of via sites (the via's keep and half the width beyond the point where it crosses that row) to its end
             exit_width where that piece is clear of the other nets' copper (tracks at [geometry] space), else 0.05 mm
             less at a time down to its width (_exits: a second width change, the only one allowed); a joined ball's
             track (role "join") from its via to its lead's at the lead's first width. "practice": {"small": per net and
             in all: balls, out, wide, thin, joined, in the ball field the length per width and layer and the share at
             the width ("at_width") and below it, the exit widths and how many got exit_width}. Without such an entry
             the product is as before.
  issue 188  [solve] small_first, the small supplies' level (fan_assign.json "small"): a small supply's lane at its class
             width in every strip whose vias leave it the room (the level gave it those strips alone), its bends too
             where they fit; two of them in the strips at the two sides of one empty via site `beside` apart (BESIDE);
             its width from the via the widest `thin` width clear up to where its class width is, `settle` past its last
             tight place its class width (once), then from the first point within exit_from pitches of the ball field's
             edge from which the rest is clear at exit_width that (else 0.05 less, down to above the class width;
             _small_exits): two width changes at most, each wider. Two small supplies keep `beside` from each other, a
             small supply and another track the clearance. A join on one via ("ball") draws its two dog-bones and no join
             track. "practice": {"small_first": small_first_practice (per ball its class, thin start, where it turns to
             its width, exit, width at the field's edge; in the field the length per width class and its share, at 0.2
             or wider, the balls at their class width, the tracks at least 0.4 at the field's edge)}; the report lists
             each ball on a line. Without small_first the product is as before. Fifth round, only with small_first =
             "must" (WIDEN): after everything is drawn (every net and layer, the fill and the planned vias known), each
             small supply's pieces below its class width as wide as the copper beside them allows (widen_small: the
             widest of its `thin` widths and class width clear of the other nets' tracks at their drawn width, vias'
             pads and holes, the pad layer's pads; never narrower than drawn; a segment cut where that width changes, no
             piece under WIDEN_MIN; the must balls first, then the others, each by name, a ball taken earlier at its new
             width; not on the capacitors' layer); its pieces may then change width any number of times
             ("practice.small_first": per ball "widths" in the field, "widened" what changed).
  issue 265  (SMALL_LINE; the user 2026-12-18: inside the channel the assignment gave a line, the width the earlier
             steps judged to fit) a small supply's single lane on a step the small level laid at its class width
             (fan_assign.json small.wide) that does not hold that width where it stands (issue 258's thin run keeps
             it on the middle line beside one via) moves inside its own strip, per straight run (small_moves): the
             fewest steps short of the width, then the fewest jogs shorter than a 45 degree piece of the class width,
             then the fewest jogs, then the least move; the BESIDE pair's lanes and the steps the level laid thin stay;
             a move that makes a cell worse is taken back as issue 177's are (listed). widen_small with the width
             step's margins and, on a segment left at one width, a 0.01 mm grid up to the class width. Product
             "small_line": {"moved", "back" (moves taken back and why), "thin": every piece narrower than SMALL_THIN
             with the level's record for its step, class "A" (laid at the class width) or "B" (the level had it thin;
             not this step's to change), an A piece's "left" reason}.
  issue 206  [bga.<ref>] empty_sites: a via on an empty ball position at its centre, its straight dog-bone; on the pad
             layer it keeps the lanes off as a pad there would; a fixed small supply's strip whose model kept only the
             side beside two empty positions free (data.ext_side) has its lane at its class width, off the other side's
             via towards the empty positions (a via assumed there, half a pitch beyond the free site).
  issue 226  a corridor's line sites (data.py corridor_sites): a via at an empty position's centre as issue 206's; a via
             at the midpoint between two empty positions with its straight diagonal dog-bone (0.727 mm at 0.65 mm); it
             stands at the flank of the strips beside it (data.line_effects) and at the two corners of the cells whose
             side it sits on (non-pad: the sites it clashes with; pad layer: the two empty positions); a track from it
             comes into its first cell at the middle of that side.
Not drawn, and listed: balls the assignment left; tracks of two line groups that cross (the assignment lists them:
never drawn across each other, the second of each two is left out); a pair whose balls leave by two sides is drawn
and counted as a failure (the fan-out check fails it too).

The product's own check (every finding listed with its place; any of them is exit 1): clearance between copper of
different nets (track, pad, via; the rule area's clearance), via hole to track of another net (hole to copper),
segments shorter than the rule files' shortest segment, corners other than 45 degrees, a strip with more tracks than
room, a cell whose bends cannot be spread even so (its balls, its centre, how much is missing), and (issue 167,
`corner`) ties or dog-bones of one net that cross or meet at 90 degrees or less outside its pads and vias, and (issue
196, `neck`, only with a [[block]] that has `neck`) a supply one of whose vias has no way out through its block to the
field's edge at least that wide, every via drawn (the fill's too) and the plan-only balls' planned ones holed out
(planning.fanout.neck; the product's "power" lists each supply, a report line each). Each finding of
copper names the nets and balls on both sides, the place and the distance. The strip count of the assignment does not
see everything (a turn and a lead in one cell between four pads lack 0.005 mm at 0.65 mm pitch unless the lead gives
way): what cannot be drawn clean is listed here, to be pinned in fan.toml, never left for the DRC to find.

Values, all from data: track width, clearance, via, hole to copper as the assignment has them (the rule values of
the BGA's rule area in the geometry file, issue 130); `wide`, `bone`, `tie`, `stub` of fan.toml [bga.<ref>] (wide
within the area's width range, bone and tie not below its narrowest width; stub: default the rule
values' `extend`, which planning.bga_dump writes since issue 153); the shortest segment `min_seg` of the rule values; the rule area: the named area of the geometry
file's `areas` that holds every ball (the smallest), as the fan-out check takes it from the board.

Exit code: 0 everything drawn and clean; 1 something left out or a finding (the product is written); 2 data the tool
cannot work with.
"""
import collections, json, math, os, sys

from Tools.KiCadDesignTools.planning.fanout import data, product

VERSION = 1
G = 10000                     # grid units per mm (0.1 um, busroute's grid)
MARGIN = 10                   # 1 um: 45 degree pieces keep this much more than the clearance (rounding on the grid)
WIDE_MIN = 3                  # a wide piece is at least this many wide widths long (else it stays narrow)
WIDE_GAP = 0                  # issue 173: grid units a wide piece keeps beyond the clearance from another lead (1 before:
                              # two lanes at exactly wide + clearance stayed narrow to the track end; a test sets it back)
RESPREAD = True               # issue 156: a cell whose bends do not fit moves the tracks of its strips (a test switches it off)
PAIR_GAP_TOL = 20             # issue 171: 2 um, a pair's gap on a segment its two tracks share may differ this much from pair_gap
MATES = True                  # issue 171: a pair unit's two 45 degree pieces in a cell at its pitch (a test switches it off)
PLAN = True                   # issue 173: the real copper keeps off the plan-only balls' plan (a test switches it off)
PLAN_NET = "\0plan"           # issue 173: the net of a plan-only ball's planned via among the real copper (no net matches it)
SPACE_FIRST = True            # issue 175: [geometry] space before `wide` (lanes, cells, widths; a test switches it off)
NECK = True                   # issue 177: a track changes its width once at most (narrow inside, wide outside; a test
                              # switches it off: every piece wide where clear, as before)
LANES = True                  # issue 177: a strip whose track just misses the wide width moves (a test switches it off)
LANES_TIGHT = True            # issue 236: no lane moves at the sides of a cell whose bends do not fit before any move (a
                              # test switches it off: such a cell, not fitting either way, did not count as made worse)
BESIDE = True                 # issue 188: two small supplies across one empty via site `beside` apart (a test switches it off)
WIDEN_STEP = 100              # issue 265: grid units (0.01 mm), widen_small's steps between the widest `thin` and the class width
SMALL_LINE = True             # issue 265: a small supply's line within its own channel at the width the lanes laid (a test switches it off)
WIDEN = True                  # issue 188 (fifth round): with small_first = "must", the small supplies' pieces below their
                              # class width widened after everything is drawn (widen_small; a test switches it off)
WIDEN_MIN = 0.3               # issue 188: mm, the shortest piece widen_small splits off a segment
REPAIR = True                 # issue 228 round 4: the local repair where the copper breaks a rule (a test switches it off)
PAIR_ONE = True               # issue 181: a pair's two tracks at one width from the pad or via to the track end (a test
                              # switches it off: `wide` and the narrow width on a pair as issue 177 drew them)
SQ2 = math.sqrt(2.0)
SIDE_DIR = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
CORNER = {1: "ne", 3: "se", 5: "sw", 7: "nw"}
MIRROR = {"N": "N", "S": "S", "E": "W", "W": "E", "nw": "ne", "ne": "nw", "sw": "se", "se": "sw"}


def gi(v):
    return int(round(float(v) * G))


def mm(v):
    return round(v / G, 4)


def r2(v):
    """A distance across a 45 degree line as a difference of intercepts, rounded up."""
    return int(math.ceil(v * SQ2 - 1e-9))


# ---------------------------------------------------------------------------------------------------- one cell
def _solve(items, sep, mate=None, seps=None):
    """Intercepts of the 45 degree pieces of one run of a cell, in order from the north-west corner: each within its
    lo .. hi, `sep` apart, as near its preferred value as that allows. A lead from a pad or via stands on its corner's
    line (intercept 0) and gives way only when the others do not fit: down (to lo .. -tmin) for a piece behind it,
    up (to tmin .. hi) when it is the one pushed. Issue 171: mate {k: intercept}: item k is the pair partner of item
    k - 1 and stands that far from it (not `sep`), the two moved together where their bounds allow, so that the two
    45 degree pieces keep the pair's pitch as its straight pieces do. Issue 178: seps {k: intercept}: item k stands
    that far from item k - 1 (a wide track beside it), nothing more. -> 0 when they fit, else how much of the
    intercept is missing (grid units; across the pieces that is this / sqrt 2); sets item["c"]."""
    mate = mate or {}
    seps = seps or {}
    gap = lambda k: mate.get(k, seps.get(k, sep))

    def bounds(it):
        if it["kind"] != "lead":
            return it["lo"], it["hi"]
        return {None: (0, 0), "down": (it["lo"], -it["tmin"]), "up": (it["tmin"], it["hi"])}[it.get("moved")]

    while True:
        low, fail = [], None
        for k, it in enumerate(items):
            lo, hi = bounds(it)
            v = lo if not low else max(lo, low[-1] + gap(k))
            low.append(v)
            if v > hi and fail is None:
                fail = k
        if fail is None:
            break
        free = [k for k, it in enumerate(items[:fail + 1]) if it["kind"] == "lead" and not it.get("moved")]
        if not free:
            break
        items[free[-1]]["moved"] = "up" if free[-1] == fail else "down"
    up = [None] * len(items)
    for k in range(len(items) - 1, -1, -1):
        hi = bounds(items[k])[1]
        up[k] = hi if k == len(items) - 1 else min(hi, up[k + 1] - gap(k + 1))
    prev = None
    for k, it in enumerate(items):
        lo, hi = bounds(it)
        want = it["pref"] if it["kind"] != "lead" else hi if it.get("moved") == "down" else lo
        if k in mate and prev is not None:                  # issue 171: a pair's second piece follows the first
            want = prev + gap(k)
        v = max(want, low[k])
        if prev is not None:
            v = max(v, prev + gap(k))
        v = min(v, up[k]) if fail is None else min(max(v, lo), max(hi, lo))
        it["c"] = prev = v
    if fail is None:                                         # issue 171: the first piece of a pair pushed up to its
        for k in sorted(mate):                               # partner where the partner stands farther than the pitch
            if 0 < k < len(items) and items[k]["c"] - items[k - 1]["c"] > gap(k):
                items[k - 1]["c"] = max(items[k - 1]["c"], min(items[k]["c"] - gap(k), bounds(items[k - 1])[1]))
    return 0 if fail is None else low[fail] - bounds(items[fail])[1]


def _cell(h, conns, present, V):
    """The inside of one cell: for each connection the points between its two ends, in the connection's direction.

    Local coordinates u (east), v (south) from the cell centre; the corners at (+-h, +-h). conns: [{"a", "b"}] with an
    end ("N" | "E" | "S" | "W", lane coordinate) on a side, ("src", corner) or ("sink", side). present: {corner: the
    distance a track's centre keeps from that pad or via, or None}. V: leg, emin, sep, tmin, tmax (grid units); issue
    171: mates {ball: its pair partner} and psep (the intercept between the two pieces of a pair at its pitch).
    -> ([points per connection], [what could not be done])."""
    out = [[] for _ in conns]
    bad = []
    if any(c["b"][0] == "sink" for c in conns):               # a rim cell: everything runs straight out
        return out, bad
    for frame in (1, -1):                                    # -1: mirrored east-west, so that "\" pieces read as "/"
        def side(t):
            if t[0] == "src":
                return ("src", MIRROR[t[1]] if frame < 0 else t[1])
            if frame < 0:
                return (MIRROR[t[0]], -t[1] if t[0] in "NS" else t[1])
            return t
        keep = {(MIRROR[k] if frame < 0 else k): v for k, v in present.items()}
        nw = -2 * h + r2(keep["nw"] + MARGIN) if keep["nw"] is not None else None
        se = 2 * h - r2(keep["se"] + MARGIN) if keep["se"] is not None else None
        wx = V.get("wx") or {}                               # issue 178: a wide track's half width more, in intercepts
        chords = []
        for k, c in enumerate(conns):
            ex = wx.get(c["ball"], 0)
            off_nw, off_se = ([nw + ex] if nw is not None else []), ([se - ex] if se is not None else [])   # clear of them
            a, b = side(c["a"]), side(c["b"])
            # issue 228 round 4: the track's own shortest segment (min_seg_k x its width: leg, emin, tmin of "v")
            cv = dict(V, **(c.get("v") or {}))
            free = side((c["free"], 0))[0] if c.get("free") else None     # issue 228: that side needs no leg
            leg = lambda sd, free=free, cv=cv: 0 if sd == free else cv["leg"]
            ends = {a[0]: a[1], b[0]: b[1]}
            it = {"k": k, "rev": False}
            if set(ends) == {"N", "S"}:
                un, us = ends["N"], ends["S"]
                it.update(alpha=un + h, rev=a[0] == "N")
                if un > us:
                    it.update(kind="jog", lo=max([un - h + leg("N")] + off_nw), hi=min([us + h - leg("S")] + off_se), pref=(us + un) // 2,
                              pts=lambda c_, us=us, un=un: [(us, c_ - us), (un, c_ - un)])
            elif set(ends) == {"E", "W"}:
                ve, vw = ends["E"], ends["W"]
                it.update(alpha=2 * h + ve + h, rev=a[0] == "W")
                if vw > ve:
                    it.update(kind="jog", lo=max([vw - h + leg("W")] + off_nw), hi=min([ve + h - leg("E")] + off_se), pref=(ve + vw) // 2,
                              pts=lambda c_, ve=ve, vw=vw: [(c_ - ve, ve), (c_ - vw, vw)])
            elif set(ends) == {"N", "W"}:
                un, vw = ends["N"], ends["W"]
                lo = max([vw - h + leg("W"), un - h + leg("N")] + off_nw)
                it.update(alpha=un + h, rev=a[0] == "W", kind="turn", lo=lo, hi=un + vw - cv["emin"], pref=lo,
                          pts=lambda c_, un=un, vw=vw: [(un, c_ - un), (c_ - vw, vw)])
            elif set(ends) == {"S", "E"}:
                us, ve = ends["S"], ends["E"]
                hi = min([ve + h - leg("E"), us + h - leg("S")] + off_se)
                it.update(alpha=2 * h + ve + h, rev=a[0] == "E", kind="turn", lo=us + ve + cv["emin"], hi=hi, pref=hi,
                          pts=lambda c_, us=us, ve=ve: [(us, c_ - us), (c_ - ve, ve)])
            elif a[0] == "src" and a[1] in ("sw", "ne"):
                # a lead: from the corner on its 45 degree line (intercept 0) to its lane, then square through the
                # gate; giving way, it first runs along the cell's edge inside its own pad or via: north or west of
                # the corner (intercept < 0) or east or south of it (> 0)
                if (a[1], b[0]) not in (("sw", "N"), ("sw", "E"), ("ne", "W"), ("ne", "S")):
                    bad.append("ball %s: its lead would turn back round its own pad or via" % c["ball"])
                    continue
                w_ = b[1]
                last = (lambda c_, w_=w_: (w_, c_ - w_)) if b[0] in "NS" else (lambda c_, w_=w_: (c_ - w_, w_))
                lo_end, hi_end = ([w_ - h + leg(b[0])], []) if b[0] in "NW" else ([], [w_ + h - leg(b[0])])
                first = (lambda c_: (-h, h + c_) if c_ < 0 else (-h + c_, h)) if a[1] == "sw" else \
                        (lambda c_: (h + c_, -h) if c_ < 0 else (h, -h + c_))
                it.update(alpha=2 * h if a[1] == "ne" else w_ + h if b[0] == "N" else 2 * h + w_ + h, kind="lead", tmin=cv["tmin"],
                          lo=max(lo_end + off_nw + [-V["tmax"]]), hi=min(hi_end + off_se + [V["tmax"]]),
                          pts=lambda c_, first=first, last=last: ([first(c_)] if c_ else []) + [last(c_)])
            else:
                continue                                     # a turn or a lead of the other diagonal: not across this one
            chords.append(it)
        chords.sort(key=lambda it: (it["alpha"], it["k"]))
        run = []
        for it in chords + [{}]:
            if it.get("kind"):
                run.append(it)
                continue
            if run:
                mates = V.get("mates") or {}                 # issue 171: a pair unit's two pieces side by side
                mate = {k: (V.get("psep_of") or {}).get(conns[run[k]["k"]]["ball"], V["psep"]) for k in range(1, len(run))
                        if mates.get(conns[run[k - 1]["k"]]["ball"]) == conns[run[k]["k"]]["ball"]}
                seps = {k: V["sep"] + wx.get(conns[run[k - 1]["k"]]["ball"], 0) + wx.get(conns[run[k]["k"]]["ball"], 0)
                        for k in range(1, len(run)) if wx.get(conns[run[k - 1]["k"]]["ball"]) or wx.get(conns[run[k]["k"]]["ball"])}
                short = _solve(run, V["sep"], mate, seps)
                if short > 0:
                    bad.append("the bends of %s do not fit (short by %.4f mm)" % (", ".join(sorted(conns[x["k"]]["ball"] for x in run)),
                                                                                short / SQ2 / G))
                for x in run:
                    pts = x["pts"](x["c"])
                    if x["rev"]:
                        pts = pts[::-1]
                    out[x["k"]] = [(-u if frame < 0 else u, v) for u, v in pts]
            run = []
    return out, bad


# ---------------------------------------------------------------------------------------------------- distances
def _pt_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _seg_seg(a, b, c, d):
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)
    if orient(a, b, c) != orient(a, b, d) and orient(c, d, a) != orient(c, d, b):
        return 0.0
    return min(_pt_seg(a, c, d), _pt_seg(b, c, d), _pt_seg(c, a, b), _pt_seg(d, a, b))


def _near_circle(a, b, c, dist):
    """The part of segment a-b nearer than `dist` to point c, as (t0, t1) in units of its length 0 .. 1, or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    if ln == 0:
        return (0.0, 1.0) if math.hypot(c[0] - a[0], c[1] - a[1]) < dist else None
    ux, uy = dx / ln, dy / ln
    along = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
    perp = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
    if perp >= dist:
        return None
    half = math.sqrt(dist * dist - perp * perp)
    t0, t1 = (along - half) / ln, (along + half) / ln
    return (max(0.0, t0), min(1.0, t1)) if t1 > 0 and t0 < 1 else None


def _near_seg(a, b, c, d, dist):
    """The part of segment a-b nearer than `dist` to segment c-d (a convex set: one interval), or None."""
    parts = [_near_circle(a, b, c, dist), _near_circle(a, b, d, dist)]
    ex, ey = d[0] - c[0], d[1] - c[1]
    le = math.hypot(ex, ey)
    if le > 0:
        ex, ey = ex / le, ey / le
        dx, dy = b[0] - a[0], b[1] - a[1]
        lo, hi = 0.0, 1.0
        # along c-d within 0 .. le, across it within +-dist: three pairs of linear bounds on t
        for f0, f1, m0, m1 in (((a[0] - c[0]) * ex + (a[1] - c[1]) * ey, dx * ex + dy * ey, 0.0, le),
                               ((a[0] - c[0]) * -ey + (a[1] - c[1]) * ex, dx * -ey + dy * ex, -dist, dist)):
            if abs(f1) < 1e-12:
                if not (m0 < f0 < m1) and not (m0 == 0.0 and m0 <= f0 <= m1):
                    lo, hi = 1.0, 0.0
                continue
            t0, t1 = (m0 - f0) / f1, (m1 - f0) / f1
            lo, hi = max(lo, min(t0, t1)), min(hi, max(t0, t1))
        if lo < hi:
            parts.append((lo, hi))
    parts = [p for p in parts if p]
    return (min(p[0] for p in parts), max(p[1] for p in parts)) if parts else None


class Index:
    """Items by the squares of a grid their box touches."""

    def __init__(self, cell):
        self.cell, self.at = cell, collections.defaultdict(list)

    def _keys(self, box):
        for i in range(int(math.floor(box[0] / self.cell)), int(math.floor(box[2] / self.cell)) + 1):
            for j in range(int(math.floor(box[1] / self.cell)), int(math.floor(box[3] / self.cell)) + 1):
                yield i, j

    def add(self, item, box):
        for k in self._keys(box):
            self.at[k].append(item)

    def near(self, box):
        seen = set()
        for k in self._keys(box):
            for it in self.at.get(k, ()):
                if id(it) not in seen:
                    seen.add(id(it))
                    yield it


def _box(a, b, g=0):
    return (min(a[0], b[0]) - g, min(a[1], b[1]) - g, max(a[0], b[0]) + g, max(a[1], b[1]) + g)


def net_corners(segs, tol, inside, cell):
    """Issue 167 (#68): tracks of one net on one layer that cross each other, or meet at a corner of 90 degrees or
    less, at a point outside every pad and via of their net (where a tie and a dog-bone meet inside a pad, or a shared
    via's dog-bones at its centre, is not such a place; DRC's track_angle reports what is left). segs: [(net, layer,
    a, b)] in any unit; tol: two points nearer than this are one; inside(net, layer, p): p lies on a pad or via of the
    net; cell: the spatial index's square. -> [{"net", "layer", "pos", "angle" (degrees between the two tracks going
    away from the point; a crossing: the smaller angle between them), "crossing", "segs": [i, j]}], one per point."""
    ix = Index(cell)
    for k, (net, lay, a, b) in enumerate(segs):
        if a != b:
            ix.add(k, _box(a, b, tol))
    near = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1]) <= tol
    ang = lambda u, v: math.degrees(math.acos(max(-1.0, min(1.0, (u[0] * v[0] + u[1] * v[1]) /
                                                         (math.hypot(*u) * math.hypot(*v))))))
    out, seen = [], set()
    for i, (net, lay, a, b) in enumerate(segs):
        if a == b:
            continue
        for j in ix.near(_box(a, b, tol)):
            if j <= i:
                continue
            n2, l2, c, d = segs[j]
            if n2 != net or l2 != lay:
                continue
            hit = None
            for e, e2 in ((a, b), (b, a)):
                for f, f2 in ((c, d), (d, c)):
                    if near(e, f):
                        k_ = ang((e2[0] - e[0], e2[1] - e[1]), (f2[0] - f[0], f2[1] - f[1]))
                        if k_ <= 90.5 and (hit is None or k_ < hit[1]):
                            hit = (e, k_, False)
            shared = any(near(e, f) for e in (a, b) for f in (c, d))
            if hit is None and not shared:
                for p, (s0, s1), (o0, o1) in ((a, (c, d), (a, b)), (b, (c, d), (b, a)), (c, (a, b), (c, d)), (d, (a, b), (d, c))):
                    if _pt_seg(p, s0, s1) <= tol and not near(p, s0) and not near(p, s1):    # a track's end on another
                        u = (o1[0] - o0[0], o1[1] - o0[1])
                        k_ = min(ang(u, (s1[0] - s0[0], s1[1] - s0[1])), ang(u, (s0[0] - s1[0], s0[1] - s1[1])))
                        hit = (p, k_, False)
                        break
                if hit is None and _seg_seg(a, b, c, d) == 0.0:                         # two tracks crossing
                    den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
                    if den:
                        t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
                        k_ = ang((b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1]))
                        hit = ((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), min(k_, 180.0 - k_), True)
            if hit is None or inside(net, lay, hit[0]):
                continue
            key = (net, lay, round(hit[0][0] / tol), round(hit[0][1] / tol))
            if key in seen:
                continue
            seen.add(key)
            out.append({"net": net, "layer": lay, "pos": hit[0], "angle": round(hit[1], 1), "crossing": hit[2], "segs": [i, j]})
    return out


def pair_coupled(ta, tb, near, tol=0.5):
    """Issue 171: where the two tracks of a pair run side by side, as DRC couples them: each segment of either track
    with the nearest segment of the other that is parallel to it and overlaps it along its direction by more than
    `tol`, when their centre lines are nearer than `near` (else something else may run between). ta, tb: [(a, b,
    width)] in any one unit. -> [(centre distance, segment of ta, segment of tb)], each couple once."""
    out, seen = [], set()
    for X, Y, flip in ((ta, tb, False), (tb, ta, True)):
        for i, (a, b, _) in enumerate(X):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy)
            if ln == 0:
                continue
            best = None
            for j, (c, d, _) in enumerate(Y):
                ex, ey = d[0] - c[0], d[1] - c[1]
                le = math.hypot(ex, ey)
                if le == 0 or abs(dx * ey - dy * ex) > 1e-9 * ln * le:
                    continue
                t0, t1 = sorted((((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / ln, ((d[0] - a[0]) * dx + (d[1] - a[1]) * dy) / ln))
                if min(ln, t1) - max(0.0, t0) <= tol:
                    continue
                perp = abs((c[0] - a[0]) * dy - (c[1] - a[1]) * dx) / ln
                if perp < near and (best is None or perp < best[0]):
                    best = (perp, j)
            if best is not None:
                key = (best[1], i) if flip else (i, best[1])
                if key not in seen:
                    seen.add(key)
                    out.append((best[0], ta[key[0]], tb[key[1]]))
    return out


def _beside(a, b, poly, pitch):
    """Issue 171: segment a-b runs beside a segment of the polyline `poly` at `pitch` (centre to centre, within 1 grid
    unit; parallel, overlapping along its direction)."""
    return any(abs(perp - pitch) <= 1 for perp, _, _ in pair_coupled([(a, b, 0)], [(c, d, 0) for c, d in zip(poly, poly[1:])],
                                                                     pitch + 2))


# ---------------------------------------------------------------------------------------------------- one BGA
class Seg:
    __slots__ = ("net", "layer", "a", "b", "w", "role", "ball")

    def __init__(self, net, layer, a, b, w, role, ball):
        self.net, self.layer, self.a, self.b, self.w, self.role, self.ball = net, layer, a, b, w, role, ball


def _clean(pts):
    """A polyline without repeated points and without points on a straight run."""
    out = []
    for p in pts:
        if out and p == out[-1]:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            if (b[0] - a[0]) * (p[1] - b[1]) == (b[1] - a[1]) * (p[0] - b[0]) and \
                    (b[0] - a[0]) * (p[0] - b[0]) + (b[1] - a[1]) * (p[1] - b[1]) > 0:
                out[-1] = p
                continue
        out.append(p)
    return out


def draw_bga(P, B, D, pick=False):
    """One BGA of the assignment D -> its part of the product. pick (issue 187, the assignment step's fill): the vias
    filled in are picked here (planning.fanout.fill) and returned as "fill_pick" too. Issue 188 (D): the low-priority
    balls with a net are drawn as signals (issue 234: every low-priority ball but the plan-only ones)."""
    drawn = [b for b in B.balls.values() if b.kind == "low" and not b.plan_only]
    for b in drawn:
        b.kind = "signal"
    try:
        out = _draw_bga(P, B, D, pick)
        if (getattr(P, "solve", None) or {}).get("small_window") == "C":
            # issue 252: a width change on a straight that still leaves a piece shorter than min_seg (the jog is set by
            # the lanes' offset, not by where on the straight it stands): that straight thin from bend to bend, the
            # line drawn again; every other straight as K348's rule draws it
            back = _short_straights(B, D, out)
            if back:
                B._thin_back = back
                try:
                    out = _draw_bga(P, B, D, pick)
                finally:
                    B._thin_back = None
                out["thin_back"] = sorted("%s %s-%s" % (n, list(e[0]), list(e[1])) for n, e in back)
        return out
    finally:
        for b in drawn:
            b.kind = "low"


def _short_straights(B, D, out):
    """Issue 252: the small supplies' straights (their path's steps in one direction, bend to bend) holding a `short`
    finding of that ball at a width change -> {(ball, step)} of their steps (thin_run's keys)."""
    got = set()
    for p in out.get("problems") or ():
        if p.get("kind") != "short" or not p.get("pos") or not p.get("layer"):
            continue
        for n in p.get("balls") or ():
            d = (D.get("balls") or {}).get(n) or {}
            b = B.balls.get(n)
            if b is None or not b.small or d.get("layer") != p["layer"] or not d.get("nodes"):
                continue
            nd = [tuple(q) for q in d["nodes"]]
            xy = [B.node_xy(p["layer"], q) for q in nd]
            near = min(range(len(nd) - 1), key=lambda j: _pt_seg(tuple(p["pos"]), xy[j], xy[j + 1]))
            dir_ = lambda j: (nd[j + 1][0] - nd[j][0], nd[j + 1][1] - nd[j][1])
            lo = hi = near
            while lo > 0 and dir_(lo - 1) == dir_(near):
                lo -= 1
            while hi < len(nd) - 2 and dir_(hi + 1) == dir_(near):
                hi += 1
            for j in range(lo, hi + 1):
                got.add((n, (min(nd[j], nd[j + 1]), max(nd[j], nd[j + 1]))))
    return got


def _draw_bga(P, B, D, pick=False):
    """draw_bga's body."""
    where = "%s [bga.%s]" % (os.path.basename(P.fan_path), B.ref)
    if abs(B.px - B.py) > 1e-9:
        raise data.FanError("%s: pitch %g x %g: the geometry step draws square arrays only" % (where, B.px, B.py))
    pitch = gi(B.px)
    if pitch % 2:
        raise data.FanError("%s: half the pitch %g is not on the 0.1 um grid" % (where, B.px))
    h = pitch // 2
    if set(D["balls"]) != set(B.balls) or any(D["balls"][n].get("net", b.net) != b.net for n, b in B.balls.items()):
        raise data.FanError("%s: the assignment's balls or nets are not the geometry's: run the assignment again" % where)
    R = B.rules
    w, s, rvia, rhole, h2c, rpad = gi(B.track), gi(R["clearance"]), gi(R["via"]) // 2, gi(R["hole"]) // 2, gi(R["hole_clearance"]), gi(R["pad"]) // 2
    # issue 171 (#72): w is the single tracks' (and the lanes') width in the narrow places, [bga.<ref>] track_min; the
    # rule area's narrowest (wn, w without the key) stays the supply and ground dog-bones', the links' fallback
    wn = gi(R["track"])
    wide = gi(B.draw["wide"]) if B.draw["wide"] else None
    bone = gi(B.draw["bone"]) if B.draw["bone"] else wn
    tie = gi(B.draw["tie"]) if B.draw["tie"] else None
    if B.draw["stub"] is None and "extend" not in P.geo_rules:
        raise data.FanError("%s: no `stub`, and the geometry's rule values have no `extend`" % where)
    stub = gi(B.draw["stub"] if B.draw["stub"] is not None else P.geo_rules["extend"])
    # issue 228 round 4 (user, 2026-12-11): a track's shortest segment is min_seg_k x its width (the rule values'
    # min_seg_k, data.MIN_SEG_K where the geometry file predates it): every piece the step draws, its corner pieces
    # too, and the self-check's `short`. The rule file's general shortest segment (min_seg, DRC's min_segment) is
    # what DRC holds outside the rule areas: a piece wholly outside the BGA's rule area keeps it as a floor too
    min_seg = gi(P.geo_rules.get("min_seg", 0.0))
    seg_k = float(P.geo_rules.get("min_seg_k", data.MIN_SEG_K))
    ms_w = lambda W_: max(int(math.ceil(seg_k * W_ - 1e-9)), 1)    # grid units

    def shortest(x):
        """The shortest a drawn piece (Seg) may be: min_seg_k x its width; wholly outside the rule area at least the
        rule file's min_seg as well."""
        out_ = max(x.a[0], x.b[0]) < rect[0] or min(x.a[0], x.b[0]) > rect[2] or max(x.a[1], x.b[1]) < rect[1] or \
            min(x.a[1], x.b[1]) > rect[3]
        return max(ms_w(x.w), min_seg) if out_ else ms_w(x.w)
    pts_abs =[(B.centre[0] + B.xy(b.c, b.r)[0], B.centre[1] + B.xy(b.c, b.r)[1]) for b in B.balls.values()]
    area = data.rule_area(P.areas, pts_abs)
    if area is None:
        raise data.FanError("%s: no rule area of the geometry holds its balls (`areas` of %s: %s)" % (
            where, os.path.basename(P.geo_path), ", ".join(sorted(P.areas)) or "none"))
    rect = [gi(area[1][0] - B.centre[0]), gi(area[1][1] - B.centre[1]), gi(area[1][2] - B.centre[0]), gi(area[1][3] - B.centre[1])]
    p_lane = w + s
    lane_pref = w + gi(B.space) if B.space else p_lane       # issue 161: [geometry] space, where there is room
    # issue 175: the preferred spacing before the preferred width. With [geometry] space a strip tries its single
    # tracks at `wide` and space apart first, then at the narrow width and space apart, then at the clearance; a cell
    # its 45 degree pieces likewise; the width step widens a piece only where it keeps space from the other leads (a
    # wide track at the clearance from another lead does not occur). Without space: the clearance, as before
    # (model.cell_jams draws a layer as the model counts it: "space_first" False there, the assignment unchanged)
    first = SPACE_FIRST and D.get("space_first", True)
    spc = gi(B.space) if B.space and first else s
    wide_first = bool(B.space and first and wide and wide > w)
    pwid = gi(B.draw["pair_width"]) if B.draw.get("pair_width") else None     # issue 167: the pair's own width
    # issue 181: a pair (a unit and a split one alike) at one width inside the rule area, from its pad or via to the
    # track end: pair_width, else the narrow width w; `wide` never; its lanes at that width in every strip; the
    # pitch that width + pair_gap. model.cell_jams draws the assignment's layers as before ("pair_one" False), so
    # that the assignment does not change
    one = PAIR_ONE and D.get("pair_one", True)
    pw = pwid or w                                           # the pairs' one width (one)
    in_pair = {n for n in B.balls if B.pair_base.get(n)} if one else set()
    lane_pair = gi(B.pair_pitch if one else B.pair_pitch_wide)     # issue 161: a pair's pitch (its width + pair_gap, else + s)
    pair_cut, pair_field = {}, {}                            # issue 167: where a unit's pair width starts; per pair what it got
    # issue 171: a pitch of the pair's own (pair_gap or pair_width): the two 45 degree pieces of a unit at it in every
    # cell, and the self-check holds every segment the two run side by side to pair_gap
    pair_own = B.draw.get("pair_gap") is not None or pwid is not None
    # issue 222: a pair of a class with its own width and gap (board.toml [[pairs.class]]) at those, every other pair
    # at the BGA's (pw, lane_pair) as before
    pw_of, lp_of, gap_of = {}, {}, {}
    for p_, c_ in sorted((getattr(B, "pair_cls", None) or {}).items()):
        if c_.get("own") and one:
            q_ = next(q for a_, q in B.pairs if a_ == p_)
            for n_ in (p_, q_):
                pw_of[n_], lp_of[n_], gap_of[n_] = gi(c_["width"]), gi(c_["width"]) + gi(c_["gap"]), gi(c_["gap"])
    pair_own = pair_own or bool(lp_of)
    offset_at = {}                                           # issue 222: ball -> how far its lead starts off its pad / via centre
    pair_narrow = {}                                         # issue 222 (round 3): ball -> its length at the narrowest width
    cell_at = []                                             # issue 228 round 4: (problem, layer, cell centre)
    kept = collections.defaultdict(set)                      # layer -> the pair units at their pitch (frozensets)
    # issue 177: a lane that misses the width it wants (`wide`, a [[track]] width) at a pad or via by at most
    # [geometry] lane_shift moves away from it where the other side has the room (model.cell_jams: "shift" False)
    want_w = {n: gi(b.width) for n, b in B.balls.items() if b.kind in ("track", "signal", "low") and b.width}   # (279: a
                                                             # signal's [[width]])
    shift_max = gi(B.lane_shift) if LANES and D.get("shift", True) and (wide or want_w) else 0
    lane_moved = {}                                          # layer -> [(strips, tracks, move)] as last drawn
    small_moved = {}                                         # issue 265: layer -> [(strips, {strip: move})] as last drawn
    small_back = {}                                          # issue 265: layer -> [(ball, why its move was taken back)]
    V = {"leg": max(ms_w(w) // 2, 1), "emin": max(r2(ms_w(w) / 2.0), w // 2, 1), "sep": r2(p_lane + MARGIN),
         "tmin": max(ms_w(w), w)}
    ball_xy = lambda c, r: ((2 * c - (B.ncol - 1)) * h, (2 * r - (B.nrow - 1)) * h)
    site_xy = lambda i, j: ((2 * i - B.ncol) * h, (2 * j - B.nrow) * h)
    # issue 161: an outward site; issue 226: a corridor's midpoint (half a pitch is whole grid units: h)
    vpos = lambda s_: tuple(int(round(v_)) for v_ in ball_xy(*data.mid_pos(s_))) if len(s_) == 3 and s_[2] else \
        ball_xy(s_[0], s_[1]) if len(s_) == 3 else site_xy(s_[0], s_[1])
    pad_layer = B.pad_layer
    problems = []

    def problem(kind, text, layer=None, pos=None, balls=()):
        problems.append({"kind": kind, "layer": layer, "pos": [mm(pos[0]), mm(pos[1])] if pos else None, "balls": sorted(balls), "text": text})

    # ---- vias and dog-bones
    via_at = {}
    plan_only = {n for n, b in B.balls.items() if b.plan_only}  # planned, never drawn (issue 153)
    for name in sorted(B.balls, key=lambda n: (B.balls[n].r, B.balls[n].c)):
        d = D["balls"][name]
        if d["via"] and name not in plan_only:
            site = tuple(d["via"]["site"])
            v = via_at.setdefault(site, {"pos": vpos(site), "net": B.balls[name].net, "balls": [], "role": B.balls[name].kind})
            v["balls"].append(name)
            if v["net"] != B.balls[name].net:
                raise data.FanError("%s: via site %s holds balls of two nets (%s)" % (where, list(site), ", ".join(v["balls"])))
    for m in D.get("more_vias") or ():                       # issue 252: a part's via joined to a ball by the half-diagonal
        site = tuple(m["site"])
        v = via_at.setdefault(site, {"pos": vpos(site), "net": m["net"], "balls": [], "role": B.balls[m["ball"]].kind})
        v["balls"].append(m["ball"])
        if v["net"] != m["net"]:
            raise data.FanError("%s: via site %s holds a more via of %s and a via of %s" % (where, list(site), m["net"], v["net"]))
    for m in D.get("own_vias") or ():                        # issue 295: a part's own ground via, joined to no ball
        site = tuple(m["site"])
        if site in via_at:
            raise data.FanError("%s: via site %s holds a part's own via of %s and a via of %s" % (where, list(site), m["net"], via_at[site]["net"]))
        via_at[site] = {"pos": vpos(site), "net": m["net"], "balls": [], "role": "part"}
    # issue 173:the plan-only balls' plan (unconnected = "low"; nothing of them is drawn): a planned via keeps the rule's
    # distance from the real copper as a via of another net does (the lanes beside it, the widths, the dog-bones), and
    # the pad-layer copper drawn after the assignment (ties, mesh, links) keeps off the planned pad-layer paths too
    plan_via, plan_lines = {}, []                            # site -> (pos, ball); [(layer, ball, points)]
    for g in sorted(plan_only, key=lambda n: (B.balls[n].r, B.balls[n].c)):
        dg, bg = D["balls"][g], B.balls[g]
        if dg.get("via"):
            plan_via.setdefault(tuple(dg["via"]["site"]), (vpos(dg["via"]["site"]), g))
        if dg.get("layer") and dg.get("nodes"):
            on_pad = dg["layer"] == pad_layer
            start = ball_xy(bg.c, bg.r) if on_pad else vpos(dg["via"]["site"]) if dg.get("via") else None
            if start is not None:
                plan_lines.append((dg["layer"], g, [start] + [site_xy(*q) if on_pad else ball_xy(*q) for q in dg["nodes"]]))
        if dg.get("via"):
            plan_lines.append((pad_layer, g, [ball_xy(bg.c, bg.r), vpos(dg["via"]["site"])]))    # its dog-bone
    # what the real copper keeps off (model.cell_jams draws a layer as the model counts it: "plan" False there)
    respect = PLAN and D.get("plan", True) and bool(plan_via or plan_lines)
    held = {k: v for k, v in plan_via.items() if k not in via_at} if respect else {}
    segs = []                                                # every piece of copper drawn, as Seg
    bones = []
    for name in sorted(B.balls, key=lambda n: (B.balls[n].r, B.balls[n].c)):
        d = D["balls"][name]
        if d["via"] and name not in plan_only:
            b = B.balls[name]
            bones.append(Seg(b.net, pad_layer, ball_xy(b.c, b.r), vpos(d["via"]["site"]), bone if b.kind in ("plane", "track") else w,
                             "bone", name))
    for m in D.get("more_vias") or ():                       # issue 252: its half-diagonal, a dog-bone of its ball
        b = B.balls[m["ball"]]
        bones.append(Seg(b.net, pad_layer, ball_xy(b.c, b.r), vpos(tuple(m["site"])), bone if b.kind in ("plane", "track") else w,
                         "bone", m["ball"]))
    # ---- the leads, layer by layer
    not_drawn = {}
    for c in D.get("crossings", []):
        if c["balls"][1] not in plan_only:
            not_drawn.setdefault(c["balls"][1], "crosses %s on %s (listed by the assignment)" % (c["balls"][0], c["layer"]))
    leads, exits, gate_at = {}, {}, {}
    via_keep = max(rvia + s, rhole + h2c)                    # a via: what its pad or its hole keeps from a track's edge
    for L in B.layers:
        pad = L == pad_layer
        paths, sites = {}, {}
        for name, d in D["balls"].items():
            if d["layer"] != L or not d["nodes"] or name in not_drawn or name in plan_only:
                continue
            b = B.balls[name]
            nodes = [tuple(q) for q in d["nodes"]]
            site = tuple(d["via"]["site"]) if d["via"] else None
            feed = set(b.corners()) if pad else set(B.feed(L, site))
            # issue 178: a joined lead does not start on the join's side of its via (a 45 degree corner on the via)
            feed -= {q for o, do in D["balls"].items() if do.get("join") == name and do.get("via") and site
                     for q in data.join_side(B, site, tuple(do["via"]["site"]))}
            while len(nodes) > 1 and nodes[1] in feed:       # a first step round its own pad or via: start beyond it
                nodes = nodes[1:]
            paths[name], sites[name] = nodes, site
        if not paths:
            continue
        paths, lanes, _, cross = product.embed(B, L, paths, sites, swap=False)
        for c in cross:
            not_drawn.setdefault(c["balls"][1], "crosses %s on %s" % (c["balls"][0], L))
        if any(n in not_drawn for n in paths):
            paths = {n: p for n, p in paths.items() if n not in not_drawn}
            paths, lanes, _, _ = product.embed(B, L, paths, sites, swap=False)
        paths = {n: [tuple(q) for q in p] for n, p in paths.items()}
        centre = (lambda n: site_xy(*n)) if pad else (lambda n: ball_xy(*n))

        def corners(n):
            if pad:
                return {"nw": (n[0] - 1, n[1] - 1), "ne": (n[0], n[1] - 1), "se": (n[0], n[1]), "sw": (n[0] - 1, n[1])}
            return {"nw": (n[0], n[1]), "ne": (n[0] + 1, n[1]), "se": (n[0] + 1, n[1] + 1), "sw": (n[0], n[1] + 1)}
        # issue 173: a plan-only ball's planned via is there for the lanes as a drawn via is (the assignment counted it so)
        there = (lambda k: k in B.at or (k[0], k[1], 0) in via_at) if pad else (lambda k: k in via_at or k in held)    # 206: a via
                                                             # on an empty position stands where a pad would
        keep_edge = rpad + s if pad else via_keep            # to a track's edge
        keep_mid = keep_edge + (w + 1) // 2                  # to a track's centre
        # issue 226: a corridor midpoint's via (drawn or planned) stands in the strips beside it as at their flank
        # (data.line_effects) and, in the cells it borders, at the two corners there (non-pad: the sites it clashes
        # with; pad layer: the two empty positions)
        mids_on = {k for k in list(via_at) + list(held) if len(k) == 3 and k[2]}
        phantom = collections.defaultdict(set)
        for m_ in mids_on:
            if pad:
                ce = (B.line_fx.get(m_) or {}).get("pad_closed") or []
                for nd in (ce[0] if ce else ()):
                    phantom[nd] |= set(data.mid_ends(m_))
            else:
                cl_ = {q for a_, q in B.clash if a_ == m_} | {a_ for a_, q in B.clash if q == m_}
                for nd in data.mid_ends(m_):
                    phantom[nd] |= {q for q in cl_ if len(q) == 2}
        via_keep_mid = via_keep + (w + 1) // 2

        # the strips: the tracks through each side by side, a track's centre to the next track + clearance; the room
        # (lo .. hi: where the middle of the tracks may stand) and where they stand (mid)
        open_ = (s + 1) // 2 + (w + 1) // 2
        strips, member = {}, {}
        rc = lambda n: (B.balls[n].r, B.balls[n].c)

        def gate(name, i):
            """The point where the ball's track crosses the strip of its step i."""
            key, m = member[name, i]
            S = strips[key]
            cx, cy = centre(key[0])
            p = S["mid"] - S["span"] // 2 + S["offs"][m]
            return (cx + h, cy - h + p) if S["ew"] else (cx - h + p, cy + h)    # east-west: from the north-east corner south
        # issue 161: who runs in which lane of a strip, the two tracks of a pair unit side by side
        in_lane = collections.defaultdict(dict)
        for name in paths:
            for i in range(len(paths[name]) - 1):
                a, b2 = paths[name][i], paths[name][i + 1]
                in_lane[(min(a, b2), max(a, b2))][lanes[name][i][0]] = name
        cells = collections.defaultdict(list)                # the connections of every cell
        side_of = {0: "N", 2: "E", 4: "S", 6: "W"}
        for name, nodes in paths.items():
            tr = product.trace(B, L, name, nodes, sites.get(name))
            for i, (n, came, to) in enumerate(tr):
                if i == 0 and sites.get(name) and len(sites[name]) == 3 and not sites[name][2]:     # issue 206: from a via
                    continue                                 # on its first point, straight out (no bend there; 226: a
                                                             # midpoint's track comes in at its cell's side)
                cells[n].append((name, i, came, to, i == len(tr) - 1))
        for n in cells:
            cells[n].sort(key=lambda c: rc(c[0]))
        partner, narrow_at = {}, {}                          # the pairs at their pitch; where the others gave it up
        Vc = dict(V, tmax=rpad if pad else rvia)
        # issue 178: the tracks the assignment left wide (a [[track]] wide = "unit" entry): their lanes and their 45
        # degree pieces at their width
        # (the lane 2 grid units wider: the width step wants its width + 1 unit clear of a via, K142)
        wide_lane = {n: gi(B.balls[n].width) + 2 for n in paths if D["balls"][n].get("wide") and B.balls[n].width and gi(B.balls[n].width) > w}
        # issue 188: a small supply's lane at its class width in each strip whose vias leave that width its room (the small
        # level's strips are its own), its bends too where they fit (else narrow, as issue 178's)
        small_lane = {n: gi(B.balls[n].width) + 2 for n in paths if B.balls[n].small and gi(B.balls[n].width) > w
                      and (D["balls"][n].get("small") or {}).get("fixed")}
        if wide_lane or small_lane:
            Vc["wx"] = {n: r2((W_ - w) / 2.0) for n, W_ in list(wide_lane.items()) + list(small_lane.items())}
        wpair = {n: r2((W_ - w) / 2.0) for n, W_ in pw_of.items() if n in paths and W_ > w}
        if wpair:                                            # issue 222: a class pair's own width in the bends too
            Vc["wx"] = dict(Vc.get("wx") or {}, **wpair)
        if pair_own and MATES:                               # issue 171: their 45 degree pieces at the pitch too
            Vc.update(mates=partner, psep=r2(lane_pair), psep_of={n_: r2(v_) for n_, v_ in lp_of.items()})     # 222: per pair
        # issue 167 (#69): [geometry] space is a preference. The strips of plain["strips"] (every strip with
        # plain["all"]) put their tracks at track + clearance, the cells of plain["cells"] (every cell) their bends
        plain = {"strips": set(), "cells": set(), "all": False}
        # issue 175: the strips of nowide["strips"] (every strip with nowide["all"]) and the cells of nowide["cells"]
        # give the wide lanes up first (narrow width, space apart), before plain gives the space up
        nowide = {"strips": set(), "cells": set(), "all": not wide_first}

        def centre_start(nm_):
            """Issue 228: the track starts at a via on an empty position's centre and its first strip's lane is on the
            via's line (a straight from the via to this cell's side)."""
            if tuple(sites.get(nm_) or ()) not in B.empty_sites or h < ms_w(lane_w(nm_)) or len(paths[nm_]) < 2:
                return False
            v0, g0 = vpos(sites[nm_]), gate(nm_, 0)
            return (v0[1] == g0[1]) if strips[member[nm_, 0][0]]["ew"] else (v0[0] == g0[0])

        def lane_w(nm_):
            """Issue 228 round 4: the width a track's lanes and bends are laid at (its shortest segment: min_seg_k x it)."""
            if nm_ in in_pair:
                return pw_of.get(nm_, pw)
            if nm_ in wide_lane or nm_ in small_lane:
                return (wide_lane.get(nm_) or small_lane[nm_]) - 2
            return w

        def seg_v(nm_):
            ms_ = ms_w(lane_w(nm_))
            return {"leg": max(ms_ // 2, 1), "emin": max(r2(ms_ / 2.0), w // 2, 1), "tmin": max(ms_, w)}

        def solve(n):
            """The inside of cell n with the strips as they stand -> ({(ball, step): points}, [what does not fit])."""
            cx, cy = centre(n)
            loc = lambda g, sd: (sd, g[0] - cx if sd in "NS" else g[1] - cy)
            conns = [{"ball": name, "i": i,                  # (issue 226: a midpoint's via at the middle of a side)
                      "a": (side_of[came], 0) if i == 0 and came in side_of else ("src", CORNER[came]) if i == 0 else loc(gate(name, i - 1), side_of[came]),
                      "b": ("sink", D["balls"][name]["exit"]["side"]) if last else loc(gate(name, i), side_of[to]),
                      # issue 228: the first cell of a track from a via on an empty position's centre: it comes in by a
                      # straight from the via (half a pitch to this cell's side, no bend behind it), so that side needs
                      # no leg of the shortest segment inside the cell
                      "free": side_of[came] if (i == 1 and not pad and came in side_of and centre_start(name)) else None,
                      "v": seg_v(name)}                       # issue 228 round 4: its own shortest segment
                     for name, i, came, to, last in cells[n]]
            present = {k: (keep_mid if there(q) else None) for k, q in corners(n).items()}
            if pad and B.empty_sites:                        # issue 211: a via on an empty position keeps a via's room
                for k, q in corners(n).items():
                    if q not in B.at and (q[0], q[1], 0) in via_at:
                        present[k] = max(keep_mid, via_keep + (w + 1) // 2)
            for k, q in corners(n).items():                  # issue 226: a corridor midpoint's via at this cell's side
                if q in phantom.get(n, ()):
                    present[k] = max(present[k] or 0, via_keep_mid)
            if not nowide["all"] and n not in nowide["cells"] and not plain["all"] and n not in plain["cells"]:
                # issue 175: the bends at wide + space where they fit
                pts, bad = _cell(h, [dict(c) for c in conns], present, dict(Vc, sep=r2(wide + spc + MARGIN)))
                if not bad:
                    return {(c["ball"], c["i"]): [(cx + u, cy + v) for u, v in p] for c, p in zip(conns, pts)}, bad
            if lane_pref > p_lane and not plain["all"] and n not in plain["cells"]:   # issue 161: the bends at space where they fit
                pts, bad = _cell(h, [dict(c) for c in conns], present, dict(Vc, sep=r2(lane_pref + MARGIN)))
                if not bad:
                    return {(c["ball"], c["i"]): [(cx + u, cy + v) for u, v in p] for c, p in zip(conns, pts)}, bad
            pts, bad = _cell(h, conns, present, Vc)
            if bad and Vc.get("wx") and any(c["ball"] in Vc["wx"] for c in conns):
                # issue 178: the wide tracks' bends as narrow ones where they do not fit wide (the width step then keeps
                # them narrow there)
                pts2, bad2 = _cell(h, [dict(c) for c in conns], present, dict(Vc, wx=wpair))     # (222: pairs keep theirs)
                if not bad2:
                    pts, bad = pts2, bad2
            return {(c["ball"], c["i"]): [(cx + u, cy + v) for u, v in p] for c, p in zip(conns, pts)}, bad

        def track(name):
            """The ball's track as it stands: its points from the pad or via to the track end, and its last inner point."""
            b = B.balls[name]
            nodes = paths[name]
            pts = [ball_xy(b.c, b.r) if pad else vpos(sites[name])]
            for i in range(len(nodes)):
                pts += inner.get((name, i), [])
                if i < len(nodes) - 1:
                    pts.append(gate(name, i))
            if not pad and tuple(sites[name]) in B.empty_sites and len(nodes) > 1:
                # issue 211: from a via on an empty position (its own lattice point, no cell there) to its first strip,
                # where its lane stands off the lattice line: a 45 degree piece from the via, then straight
                ex, ey = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
                k_ = min(abs(ex), abs(ey))
                if abs(ex) != abs(ey) and k_ * SQ2 >= ms_w(lane_w(name)):
                    pts.insert(1, (pts[0][0] + (k_ if ex > 0 else -k_), pts[0][1] + (k_ if ey > 0 else -k_)))
                # (a smaller step stays as it was and is reported: the track always starts on the via's centre)
            dx, dy = SIDE_DIR[D["balls"][name]["exit"]["side"]]
            last = pts[-1]
            end = (rect[0] - stub if dx < 0 else rect[2] + stub if dx > 0 else last[0],
                   rect[1] - stub if dy < 0 else rect[3] + stub if dy > 0 else last[1])
            return pts + [end], last, end
        inner, bad_at = {}, {}

        beside_set = set()                                   # issue 188 / 265: the BESIDE pair's strips of the last attempt

        def attempt():
            """The strips, the straight runs and the cells of this layer as `plain` has them. -> the cells that do not
            fit or hold a segment below the shortest (issue 167), the strips over their room."""
            partner.clear(), narrow_at.clear()
            for r in D.get("pairs", []):
                if r.get("unit") and r["layer"] == L:
                    partner[r["balls"][0]], partner[r["balls"][1]] = r["balls"][1], r["balls"][0]
            full = []
            # issue 228 (K284): the first strip of a track from a via on an empty position's centre is laid without the
            # `wide` try: at wide + space its room left the lane a few grid units off the via's line, too little for a
            # 45 degree piece and too much for a straight start (issue 211 moves it onto the line where the room allows)
            c_first = {(min(paths[n_][0], paths[n_][1]), max(paths[n_][0], paths[n_][1])) for n_ in paths
                       if not pad and len(paths[n_]) > 1 and tuple(sites.get(n_) or ()) in B.empty_sites}

            def small_wide_at(nm_, j):
                """Issue 258: does step j of small supply nm_ take its class width here (one track in the strip, its vias
                leaving the width its room, or the side beside empty positions free; as the strips below decide)."""
                nd_ = paths[nm_]
                k_ = (min(nd_[j], nd_[j + 1]), max(nd_[j], nd_[j + 1]))
                if lanes[nm_][j][1] != 1:
                    return False
                c_ = corners(k_[0])
                ew_ = nd_[j][0] != nd_[j + 1][0]
                at_, bt_ = (there(c_["ne"]), there(c_["se"])) if ew_ else (there(c_["sw"]), there(c_["se"]))
                if int(at_) + int(bt_) <= data.max_vias(B, B.balls[nm_].width, mm(2 * h)):
                    return True
                if pad or at_ == bt_:
                    return False
                fl_ = B.flank(L, *k_)[0]
                return any(fl_.index(s_) == (1 if at_ else 0) for s_, _par in data.ext_side(B, L, k_[0], k_[1], B.balls[nm_].width))

            # issue 258 (with the windows, small_window = "C"): a small supply's thin stretch runs on to the end of its straight run
            # (to the next bend): a width change on a straight line moves its lane off the via there, a 45 degree jog of
            # about 0.07 mm, shorter than a piece at the class width may be; at a bend the corner takes the change
            thin_run = set()
            if (getattr(P, "solve", None) or {}).get("small_window") == "C":
                for nm_ in small_lane:
                    nd_ = paths[nm_]
                    dir_ = lambda j, nd_=nd_: (nd_[j + 1][0] - nd_[j][0], nd_[j + 1][1] - nd_[j][1])
                    thin_ = False
                    for j in range(len(nd_) - 1):
                        if j and dir_(j) != dir_(j - 1):
                            thin_ = False
                        if not small_wide_at(nm_, j):
                            thin_ = True
                        elif thin_:
                            thin_run.add((nm_, (min(nd_[j], nd_[j + 1]), max(nd_[j], nd_[j + 1]))))
                thin_run |= set(getattr(B, "_thin_back", None) or ())     # issue 252: straights a short jog was found on
            for _pass in range(2):                          # issue 164: a pair unit at its pitch in every strip or in none
                strips.clear(), member.clear()
                full, narrow = [], set()
                for name in sorted(paths, key=rc):
                    nodes = paths[name]
                    for i in range(len(nodes) - 1):
                        a, b2 = nodes[i], nodes[i + 1]
                        key = (min(a, b2), max(a, b2))
                        m, n_tracks = lanes[name][i]
                        member[name, i] = (key, m)
                        if key in strips:
                            continue
                        cn = corners(key[0])
                        ew = a[0] != b2[0]
                        a_there, b_there = (there(cn["ne"]), there(cn["se"])) if ew else (there(cn["sw"]), there(cn["se"]))
                        # issue 161: the lanes' distances, preferred (a pair unit's two tracks at its pitch, other tracks
                        # at [geometry] space) where the strip has the room, else the pairs alone, else track + clearance
                        who = in_lane[key]
                        pairs_here = [partner.get(who.get(k)) == who.get(k + 1) and who.get(k + 1) is not None for k in range(n_tracks - 1)]
                        lpk = lambda k, who=who: lp_of.get(who.get(k), lane_pair)       # issue 222: the pair's own pitch
                        pref = p_lane if plain["all"] or key in plain["strips"] else lane_pref
                        tries = [[lpk(k) if pr else pref for k, pr in enumerate(pairs_here)], [lpk(k) if pr else p_lane for k, pr in enumerate(pairs_here)],
                                 [p_lane] * (n_tracks - 1)]
                        lw = [w] * n_tracks
                        if one:                                  # issue 181: a pair's tracks at its one width everywhere
                            lw = [pw_of.get(who.get(k), pw) if who.get(k) in in_pair else w for k in range(n_tracks)]
                            beside = lambda k, base: (lw[k] + lw[k + 1] + 1) // 2 + base - w
                            tries = [[lpk(k) if pr else beside(k, base) for k, pr in enumerate(pairs_here)] for base in (pref, p_lane)] + \
                                    [[beside(k, p_lane) for k in range(n_tracks - 1)]]
                            widths = [lw, lw, lw]
                        elif pwid:                               # issue 167: a pair unit's tracks at pair_width
                            lw = [pwid if (k and pairs_here[k - 1]) or (k < n_tracks - 1 and pairs_here[k]) else w for k in range(n_tracks)]
                            beside = lambda k, base: (lw[k] + lw[k + 1] + 1) // 2 + base - w
                            tries[:2] = [[lane_pair if pr else beside(k, base) for k, pr in enumerate(pairs_here)] for base in (pref, p_lane)]
                            widths = [lw, lw, [w] * n_tracks]
                        else:
                            widths = [lw, lw, [w] * n_tracks]
                        if not nowide["all"] and key not in nowide["strips"] and pref == lane_pref and key not in c_first:
                            # issue 175: first the single tracks at `wide`, space apart (a pair unit's at its pitch;
                            # issue 181: a pair's at its one width)
                            lwide = [lw[k] if (k and pairs_here[k - 1]) or (k < n_tracks - 1 and pairs_here[k]) or who.get(k) in in_pair
                                     else wide for k in range(n_tracks)]
                            tries.insert(0, [lpk(k) if pr else (lwide[k] + lwide[k + 1] + 1) // 2 + spc for k, pr in enumerate(pairs_here)])
                            widths.insert(0, lwide)
                        if wide_lane and any(who.get(k) in wide_lane for k in range(n_tracks)):
                            # issue 178: a wide = "unit" track's lane at its width in every way of laying the strip (the
                            # assignment gave it that room), the gaps beside it as before
                            for t_ in range(len(tries)):
                                old = widths[t_]
                                new = [wide_lane.get(who.get(k), old[k]) for k in range(n_tracks)]
                                tries[t_] = [g_ if pairs_here[k] else g_ - (old[k] + old[k + 1] + 1) // 2 + (new[k] + new[k + 1] + 1) // 2
                                             for k, g_ in enumerate(tries[t_])]
                                widths[t_] = new
                        if any(who.get(k) in pw_of and pw_of[who.get(k)] > w for k in range(n_tracks)):
                            # issue 222 (round 3): a class pair's track that must pass where its width does not fit (one
                            # track between two vias on adjacent sites) at the narrowest width there, as the official
                            # boards do; the width step narrows that stretch alone and reports its length
                            tries.append([p_lane if pr else (w + w + 1) // 2 + p_lane - w for pr in pairs_here])
                            widths.append([w] * n_tracks)
                        ext_ab = None                            # issue 206: the side beside empty positions
                        if thin_run and n_tracks == 1 and (who.get(0), key) in thin_run:
                            pass                                 # issue 258: the thin stretch runs on (narrow, as is)
                        elif small_lane and n_tracks == 1 and who.get(0) in small_lane and \
                                int(a_there) + int(b_there) <= data.max_vias(B, B.balls[who[0]].width, mm(2 * h)):
                            widths = [[small_lane[who[0]]] for _ in widths]      # issue 188: its strip, its width
                        elif small_lane and n_tracks == 1 and who.get(0) in small_lane and not pad and a_there != b_there:
                            fl_ = B.flank(L, *key)[0]
                            for s_, _par in data.ext_side(B, L, key[0], key[1], B.balls[who[0]].width):
                                if fl_.index(s_) == (1 if a_there else 0):
                                    ext_ab = fl_.index(s_)
                            if ext_ab is not None:               # its width, standing off the via towards the empty
                                widths = [[small_lane[who[0]]] for _ in widths]  # positions (half a pitch beyond the site)
                        ka = kb = keep_mid
                        st_ = data.stand_at(B, L, key, mids_on) if mids_on else (False, False)
                        if st_[0]:                               # issue 226: a corridor midpoint's via stands at a flank
                            a_there, ka = True, max(ka, via_keep_mid)
                        if st_[1]:
                            b_there, kb = True, max(kb, via_keep_mid)
                        if pad and B.empty_sites:                # issue 211: a via on an empty position keeps what a via
                            qa, qb = (cn["ne"], cn["se"]) if ew else (cn["sw"], cn["se"])      # keeps (its hole too)
                            if qa not in B.at and (qa[0], qa[1], 0) in via_at:
                                ka = max(ka, via_keep + (w + 1) // 2)
                            if qb not in B.at and (qb[0], qb[1], 0) in via_at:
                                kb = max(kb, via_keep + (w + 1) // 2)
                        rim = [q for q in key if B.rim_sides(L, q)] if pad else []
                        if rim:                                  # issue 161: a track that leaves between outward vias
                            oa, ob = (B.rim_out(rim[0]) + [None, None])[:2]
                            oa_, ob_ = oa in via_at or oa in held, ob in via_at or ob in held     # issue 173: planned too
                            ka = max(ka, via_keep + (w + 1) // 2) if oa_ else ka
                            kb = max(kb, via_keep + (w + 1) // 2) if ob_ else kb
                            a_there, b_there = a_there or oa_, b_there or ob_
                        if ext_ab == 1:                          # issue 206: a via there may stand on the empty
                            b_there, kb = True, keep_mid - h     # positions, half a pitch beyond the free site
                        elif ext_ab == 0:
                            a_there, ka = True, keep_mid - h
                        for t_, gaps in enumerate(tries):
                            span = sum(gaps)
                            da, db = (w - widths[t_][0]) // 2, (w - widths[t_][-1]) // 2     # issue 167: a narrower end lane (175: a wider one)
                            lo = (ka if a_there else open_) - da + (span + 1) // 2
                            hi = 2 * h - (kb if b_there else open_) + db - (span + 1) // 2
                            if lo <= hi:
                                break
                        if any(pr and g_ != lpk(k) for k, (pr, g_) in enumerate(zip(pairs_here, gaps))):
                            narrow |= {who.get(k) for k, pr in enumerate(pairs_here) if pr}
                            for k, pr in enumerate(pairs_here):  # issue 167: where the pair gave its pitch up
                                if pr:
                                    narrow_at.setdefault(who.get(k), key)
                        offs = [0]
                        for g_ in gaps:
                            offs.append(offs[-1] + g_)
                        # in the middle; with a pad or via at one end only, the track next to it on the strip's centre
                        # line (a track that goes on through strips with one track each then keeps its line) when the
                        # room allows
                        want = h + span // 2 if a_there and not b_there else h - span // 2 if b_there and not a_there else h
                        strips[key] = {"ew": ew, "span": span, "lo": lo, "hi": hi, "offs": offs,
                                       "mid": min(max(want, lo), hi) if lo <= hi else (lo + hi) // 2,
                                       # issue 177: what the pad or via at each end keeps from a track's edge, the gaps
                                       "ea": ka - (w + 1) // 2 if a_there else None, "eb": kb - (w + 1) // 2 if b_there else None,
                                       "gaps": gaps, "n": n_tracks}
                        if ext_ab is not None:                   # issue 206: no via at that end
                            strips[key]["ea" if ext_ab == 0 else "eb"] = None
                            strips[key]["ext"] = True
                        if lo > hi:
                            full.append((n_tracks, a, b2, name, i))
                if not narrow:
                    break
                for n_ in narrow:                            # those pairs at track + clearance everywhere
                    partner.pop(partner.pop(n_, None), None)
            beside_set.clear()
            if small_lane and BESIDE:
                # issue 188: two small supplies in the strips at the two sides of one empty via site (a row or column
                # without vias, the official boards' lane) run `beside` apart (the larger of their entries'), each as far
                # from that site as the other, where both strips have the room
                done_ = set()
                for key in sorted(strips):
                    S_ = strips[key]
                    if key in done_ or S_["n"] != 1 or in_lane[key].get(0) not in small_lane or S_["lo"] > S_["hi"] or S_["eb"] is not None:
                        continue
                    a_, b_ = key
                    nb = ((a_[0], a_[1] + 1), (b_[0], b_[1] + 1)) if S_["ew"] else ((a_[0] + 1, a_[1]), (b_[0] + 1, b_[1]))
                    T_ = strips.get(nb)
                    if nb in done_ or not T_ or T_["n"] != 1 or in_lane[nb].get(0) not in small_lane or T_["lo"] > T_["hi"] or T_["ea"] is not None:
                        continue
                    n1, n2 = in_lane[key][0], in_lane[nb][0]
                    G_ = (small_lane[n1] - 2 + small_lane[n2] - 2 + 1) // 2 + gi(max(B.balls[n1].beside, B.balls[n2].beside))
                    p1, p2 = 2 * h - (G_ + 1) // 2, G_ // 2
                    if S_["lo"] <= p1 <= S_["hi"] and T_["lo"] <= p2 <= T_["hi"]:
                        S_["mid"], T_["mid"] = p1, p2
                        done_ |= {key, nb}
                beside_set.update(done_)                     # (issue 265: these lanes stay)
            # issue 164: a track straight through a cell whose two strips put it less than a 45 degree piece of the
            # shortest segment apart (a pair's pitch beside track + clearance: 0.0115 mm) keeps its line: the second
            # strip moves by that much where its room allows
            if lane_pair != p_lane or lp_of or wide_lane or small_lane:    # issue 178: a wide lane beside narrow ones too (188: small)
                for name in sorted(paths, key=rc):
                    nodes = paths[name]
                    for i in range(1, len(nodes) - 1):
                        if (nodes[i][0] - nodes[i - 1][0], nodes[i][1] - nodes[i - 1][1]) != (nodes[i + 1][0] - nodes[i][0], nodes[i + 1][1] - nodes[i][1]):
                            continue
                        S = strips[member[name, i][0]]
                        g0, g1 = gate(name, i - 1), gate(name, i)
                        delta = (g0[1] - g1[1]) if S["ew"] else (g0[0] - g1[0])
                        # issue 266: at least a 45 degree piece as long as the track is wide, whatever min_seg_k: a jog
                        # that min_seg_k < 1 would allow is a new kink in a line that was straight (P10, H17 of the
                        # RK3568 core board at 0.7: a 0.125 mm jog, and their neighbours lost the exit width)
                        keep_ = max(ms_w(lane_w(name)), lane_w(name)) / SQ2
                        if 0 < abs(delta) < keep_ and S["lo"] <= S["mid"] + delta <= S["hi"]:
                            S["mid"] += delta
                        elif 0 < abs(delta) < keep_ and (name in wide_lane or name in small_lane):
                            S0 = strips[member[name, i - 1][0]]      # issue 178: else the first strip, the other way,
                            d0 = (nodes[i][0] - nodes[i - 1][0], nodes[i][1] - nodes[i - 1][1])
                            ahead = [member[name, j][0] for j in range(i, len(nodes) - 1)
                                     if all((nodes[m + 1][0] - nodes[m][0], nodes[m + 1][1] - nodes[m][1]) == d0 for m in range(i, j + 1))]
                            back = [member[name, j][0] for j in range(i - 1, -1, -1)
                                    if all((nodes[m + 1][0] - nodes[m][0], nodes[m + 1][1] - nodes[m][1]) == d0 for m in range(j, i))]
                            # the straight run behind it whole, or the one ahead, or the two strips each part of the way
                            if all(strips[k_]["lo"] <= strips[k_]["mid"] - delta <= strips[k_]["hi"] for k_ in back):
                                for k_ in back:
                                    strips[k_]["mid"] -= delta
                            elif all(strips[k_]["lo"] <= strips[k_]["mid"] + delta <= strips[k_]["hi"] for k_ in ahead):
                                for k_ in ahead:
                                    strips[k_]["mid"] += delta
                            else:
                                r1 = (S["hi"] - S["mid"]) if delta > 0 else (S["mid"] - S["lo"])
                                r0 = (S0["mid"] - S0["lo"]) if delta > 0 else (S0["hi"] - S0["mid"])
                                if r1 >= 0 and r0 >= 0 and r1 + r0 >= abs(delta):
                                    m1 = min(r1, abs(delta))
                                    sg = 1 if delta > 0 else -1
                                    S["mid"] += sg * m1
                                    S0["mid"] -= sg * (abs(delta) - m1)
            # issue 211: a track from a via on an empty position starts on that position's lattice point (no cell there):
            # its first straight run moves onto the via's line where the strips' room allows (else the first strip alone)
            if not pad and B.empty_sites:
                for name in sorted(paths, key=rc):
                    nodes = paths[name]
                    if len(nodes) < 2 or tuple(sites[name]) not in B.empty_sites:
                        continue
                    S = strips[member[name, 0][0]]
                    v0, g0 = vpos(sites[name]), gate(name, 0)
                    delta = (v0[1] - g0[1]) if S["ew"] else (v0[0] - g0[0])
                    if not delta:
                        continue
                    d0 = (nodes[1][0] - nodes[0][0], nodes[1][1] - nodes[0][1])
                    run = []
                    for j in range(len(nodes) - 1):
                        if (nodes[j + 1][0] - nodes[j][0], nodes[j + 1][1] - nodes[j][1]) != d0:
                            break
                        if member[name, j][0] not in run:
                            run.append(member[name, j][0])
                    # onto the line; else, where the step off it is too small for a 45 degree piece of the shortest
                    # segment (a via beside the strip keeps the track 0.9 um off the middle), far enough off for one
                    need = int(math.ceil(ms_w(lane_w(name)) / SQ2))
                    far = (delta - (need if delta > 0 else -need)) if 0 < abs(delta) < need else None
                    for sh in [delta] + ([far] if far is not None else []):
                        for ks in ((run, run[:1]) if sh == delta else (run,)):      # (the larger step: the whole run only)
                            if all(strips[k_]["lo"] <= strips[k_]["mid"] + sh <= strips[k_]["hi"] for k_ in ks):
                                for k_ in ks:
                                    strips[k_]["mid"] += sh
                                break
                        else:
                            continue
                        break
            base = {k: S_["mid"] for k, S_ in strips.items()}

            def lay(moved):
                """The cells with the strips where they stand, moved by `moved` (issue 177: {strip: grid units}) -> the
                cells that do not fit or hold a segment below the shortest (issue 167)."""
                for k, S_ in strips.items():
                    S_["mid"] = base[k] + moved.get(k, 0)
                inner.clear(), bad_at.clear()
                for n in sorted(cells):
                    got, bad_at[n] = solve(n)
                    inner.update(got)
                # a cell whose bends do not fit (issue 156): the tracks of the strips at its sides move within their room
                for n in sorted(cells):
                    if bad_at[n] and RESPREAD:
                        _respread(n, cells, member, strips, solve, track, inner, bad_at, dict(
                            pitch=pitch, step=max(1, p_lane // 4), w=w, s=s, ms=lambda nm_: ms_w(lane_w(nm_)), pad=pad, rpad=rpad, rvia=rvia, rhole=rhole, h2c=h2c,
                            centre=centre, pads=[(ball_xy(q.c, q.r), q.net) for q in B.balls.values()] if pad else [],
                            vias=[(v["pos"], v["net"]) for _, v in sorted(via_at.items())] + [(p_, PLAN_NET) for _, (p_, _g) in sorted(held.items())],
                            bones=[x for x in bones if pad], net=lambda nm_: B.balls[nm_].net))
                flagged = {n for n in cells if bad_at[n]}
                for name in paths:                               # issue 167: a segment below the shortest, by its cell
                    pts = _clean(track(name)[0])
                    for a, b2 in zip(pts, pts[1:]):
                        if math.hypot(b2[0] - a[0], b2[1] - a[1]) < ms_w(lane_w(name)) - 0.5:
                            mx, my = (a[0] + b2[0]) / 2.0 / h, (a[1] + b2[1]) / 2.0 / h
                            q = (int(round((mx + B.ncol) / 2)), int(round((my + B.nrow) / 2))) if pad else \
                                (int(round((mx + B.ncol - 1) / 2)), int(round((my + B.nrow - 1) / 2)))
                            if q in cells:
                                flagged.add(q)
                return flagged
            # issue 177: the lanes that just miss the width they want move; a move that makes a cell worse (one that
            # does not fit, or holds a segment below the shortest, where it did not before) is taken back with the
            # others of the strips at that cell's sides
            moves = lane_moves() if shift_max else []
            if SMALL_LINE and small_lane and not pad:      # issue 265: a small supply's line inside its own channel
                mine_ = small_moves()
                taken_ = {k for keys, _d in mine_ for k in keys}
                moves = [m for m in moves if not m[0] & taken_] + mine_
            small_back[L] = []                               # (the last attempt's)
            if not moves:
                flagged = lay({})
            else:
                before = lay({})
                if before and LANES_TIGHT:
                    # issue 236 (K328): a cell flagged before any move has no room to spare, and "worse" (flagged now,
                    # not before) cannot see it: the moves at its sides are not taken. The move itself is a few 0.1 um;
                    # what it buys is a track widened by the width step inside that cell, and the local repair, which
                    # makes such a cell clean afterwards, then has no room (the RK3568 core board's L6 cell [16, 2]: D17
                    # 0.1016 from 0.09 mm after its bend, its bend no longer able to move: 15 findings, none unmoved)
                    tight_ = {member[c[0], j][0] for n in before for c in cells[n] for j in (c[1] - 1, c[1]) if (c[0], j) in member}
                    for m in moves:                          # issue 265: a line beside a cell that did not fit before
                        if m[0] & tight_ and isinstance(m[1], dict):
                            small_back.setdefault(L, []).extend((in_lane[k].get(0), "beside a cell already flagged before any move (issue 236)")
                                                                for k in sorted(m[1])[:1])
                    moves = [m for m in moves if not m[0] & tight_]
                flagged = before                             # (the strips as lay({}) left them)
                while moves:
                    flagged = lay({k: (d[k] if isinstance(d, dict) else d) for keys, d in moves for k in keys})
                    worse = flagged - before
                    if not worse:
                        break
                    near_ = {member[c[0], j][0] for n in worse for c in cells[n] for j in (c[1] - 1, c[1]) if (c[0], j) in member}
                    keep_ = [m for m in moves if not m[0] & near_]
                    for m in moves:                          # issue 265: why a line was left where it stood
                        if m[0] & near_ and isinstance(m[1], dict):
                            small_back.setdefault(L, []).extend((in_lane[k].get(0), "; ".join(t_ for n_ in sorted(worse) for t_ in bad_at[n_]) or
                                                                 "a segment below the shortest in cell %s" % ", ".join(str(list(n_)) for n_ in sorted(worse)))
                                                                for k in sorted(m[1])[:1])
                    moves = keep_ if len(keep_) < len(moves) else []
                    if not moves:
                        flagged = lay({})
            lane_moved[L] = [(len(keys), sum(strips[k]["n"] for k in keys), d) for keys, d in moves if not isinstance(d, dict)]
            small_moved[L] = [(in_lane[min(d)].get(0), len(d), max(abs(v) for v in d.values())) for keys, d in moves if isinstance(d, dict)]
            return flagged, full

        def small_moves():
            """Issue 265 (the user, 2026-12-18: the geometry step draws, inside the channel the assignment gave a line,
            the width the lanes judged to fit): a small supply's single lane on a step the small level laid at its class
            width (fan_assign.json balls' small.wide) that does not hold that width where it stands (issue 258's thin
            run keeps it on the strip's middle line beside one via), or that meets its neighbour on the straight by a jog
            shorter than a 45 degree piece of its class width may be, moves within its own strip: per straight run of
            its path the lanes take one position each, within the strip's room at the class width (each flank's via, a
            via the fill puts there later or a planned via its keep, a free flank half the clearance), so that the
            fewest steps miss that width, then the fewest jogs shorter than the shortest piece, then the fewest jogs,
            then the least move. Never moved: a step the level laid thin (its record), a strip with more than one track,
            the BESIDE pair's strips, the pad layer. -> [(frozenset of the run's strips, {strip: move in grid units})]."""
            out = []
            fill_q = {tuple(v["site"]) for v in ((D.get("fill") or {}).get("vias") or ())}
            for nm_ in sorted(small_lane, key=rc):
                if nm_ not in paths or not (D["balls"][nm_].get("small") or {}).get("fixed"):
                    continue
                Wc = small_lane[nm_] - 2
                J_ = int(math.ceil(ms_w(Wc) / SQ2))
                dn_ = [tuple(q) for q in D["balls"][nm_]["nodes"] or ()]
                wide_ = (D["balls"][nm_].get("small") or {}).get("wide") or []
                wide_at = {(min(a_, b_), max(a_, b_)): bool(wide_[i_]) for i_, (a_, b_) in enumerate(zip(dn_, dn_[1:])) if i_ < len(wide_)}
                nd_ = paths[nm_]
                runs_, cur_ = [], []
                for j in range(len(nd_) - 1):
                    d_ = (nd_[j + 1][0] - nd_[j][0], nd_[j + 1][1] - nd_[j][1])
                    if cur_ and cur_[-1][1] != d_:
                        runs_.append(cur_)
                        cur_ = []
                    cur_.append((member[nm_, j][0], d_))
                if cur_:
                    runs_.append(cur_)
                for run in runs_:
                    keys = [k for k, _d in run]
                    info = []
                    for k in keys:
                        S_ = strips[k]
                        mov = S_["n"] == 1 and in_lane[k].get(0) == nm_ and wide_at.get(k, False) and k not in beside_set \
                            and not S_.get("ext")
                        room = None
                        if mov:
                            cn_ = corners(k[0])
                            qa_, qb_ = (cn_["ne"], cn_["se"]) if S_["ew"] else (cn_["sw"], cn_["se"])
                            ea_ = S_["ea"] if S_["ea"] is not None else (via_keep if qa_ in fill_q else None)
                            eb_ = S_["eb"] if S_["eb"] is not None else (via_keep if qb_ in fill_q else None)
                            open_c = (s + 1) // 2 + (Wc + 1) // 2
                            lo_c = ea_ + (Wc + 1) // 2 + 1 if ea_ is not None else open_c       # (+ 0.1 um: the width
                            hi_c = 2 * h - (eb_ + (Wc + 1) // 2 + 1 if eb_ is not None else open_c)    # step's margin)
                            room = (lo_c, hi_c) if lo_c <= hi_c else None
                        info.append((k, S_["mid"], mov and room is not None, room))
                    need = [i for i, (k, m_, mv, rm) in enumerate(info) if mv and not rm[0] <= m_ <= rm[1]]
                    if not need:
                        continue
                    pinned = [m_ for k, m_, mv, rm in info if not mv]
                    allv = [m_ for k, m_, mv, rm in info]
                    cand = []
                    for k, m_, mv, rm in info:
                        if not mv:
                            cand.append([m_])
                            continue
                        vs = {m_, rm[0], rm[1]} | {v for v in allv if rm[0] <= v <= rm[1]} | \
                            {v + sg * J_ for v in pinned for sg in (1, -1) if rm[0] <= v + sg * J_ <= rm[1]}
                        cand.append(sorted(vs))
                    BIG = 10 ** 12

                    def cost_at(i, v):
                        k, m_, mv, rm = info[i]
                        c_ = abs(v - m_)
                        if mv and not rm[0] <= v <= rm[1]:
                            c_ += 10 ** 9 if v == m_ else BIG     # a step that keeps missing its width / a move off its room
                        return c_

                    def cost_jog(i, u, v):
                        if u == v or (u == info[i - 1][1] and v == info[i][1]):
                            return 0                         # (a step as it was is no cost of this pass)
                        return (10 ** 5 if abs(u - v) < J_ else 10 ** 4) + 10 ** 3
                    best = {v: (cost_at(0, v), [v]) for v in cand[0]}
                    for i in range(1, len(info)):
                        nb_ = {}
                        for v in cand[i]:
                            c0, path0 = min(((c_ + cost_jog(i, u, v), p_) for u, (c_, p_) in best.items()), key=lambda t: t[0])
                            nb_[v] = (c0 + cost_at(i, v), path0 + [v])
                        best = nb_
                    c_, vals = min(best.values(), key=lambda t: t[0])
                    mv_ = {info[i][0]: vals[i] - info[i][1] for i in range(len(info)) if vals[i] != info[i][1]}
                    if mv_ and c_ < BIG:
                        out.append((frozenset(mv_), mv_))
            return out

        def lane_moves():
            """Issue 177: the strips whose end track (at a pad or via) misses the width it wants (`wide`, a [[track]]
            width; as the width step will judge it: the pad's or via's keep + half that width + 0.1 um) by at most
            lane_shift, where the strip's other end has the room. The strips one track runs straight through (no turn
            in the cell between) move together, by the least move that keeps every one of them within its room and
            each of their end tracks clear at its width (a strip whose two ends cannot both be clear does not count:
            it stays narrow). -> [(frozenset of strip keys, move in grid units)]."""
            par = {}

            def find(x):
                while par.setdefault(x, x) != x:
                    par[x] = par[par[x]]
                    x = par[x]
                return x
            for name in sorted(paths, key=rc):
                nodes = paths[name]
                for i in range(len(nodes) - 1):
                    find(member[name, i][0])
                for i in range(1, len(nodes) - 1):
                    if (nodes[i][0] - nodes[i - 1][0], nodes[i][1] - nodes[i - 1][1]) == (nodes[i + 1][0] - nodes[i][0], nodes[i + 1][1] - nodes[i][1]):
                        par[find(member[name, i - 1][0])] = find(member[name, i][0])
            wants = lambda nm_: None if nm_ is None or (pwid and B.pair_base.get(nm_)) or nm_ in in_pair else (want_w.get(nm_) or wide)
            groups = collections.defaultdict(list)
            for key in sorted(strips):
                groups[find(key)].append(key)
            # issue 226 (K249): a track from a via on an empty position starts on the via's line (issue 211 put its first
            # strips there): moving them off it by a few um left a first segment at no multiple of 45 degrees
            on_line = {member[n_, 0][0] for n_ in paths if not pad and sites.get(n_) and len(sites[n_]) == 3 and not sites[n_][2]
                       and len(paths[n_]) > 1}
            out = []
            for keys in sorted(groups.values()):
                if on_line & set(keys):
                    continue
                d_lo, d_hi, short = -10 ** 9, 10 ** 9, False
                for key in keys:
                    S_ = strips[key]
                    if S_["lo"] > S_["hi"]:
                        d_lo, d_hi = 1, 0                            # a strip over its room does not move
                        break
                    who, n_ = in_lane[key], S_["n"]
                    p0 = S_["mid"] - S_["span"] // 2
                    lo_, hi_ = -10 ** 9, 10 ** 9
                    for end, k, nb, g_ in (("ea", 0, 1, 0), ("eb", n_ - 1, n_ - 2, n_ - 2)):
                        Wt = wants(who.get(k)) if S_[end] is not None else None
                        if not Wt:
                            continue
                        if 0 <= nb < n_ and S_["gaps"][g_] < Wt / 2.0 + (wants(who.get(nb)) or (pw_of.get(who.get(nb), pw) if who.get(nb) in in_pair else w)) / 2.0 + spc:
                            continue                                 # next to another lead it stays narrow anyway
                        if end == "ea":
                            lo_ = S_["ea"] + (Wt + 1) // 2 + 1 - p0
                        else:
                            hi_ = 2 * h - S_["eb"] - (Wt + 1) // 2 - 1 - (p0 + S_["span"])
                    if lo_ > hi_:
                        lo_, hi_ = -10 ** 9, 10 ** 9                 # both ends: no room for the width, it stays narrow
                    short = short or lo_ > 0 or hi_ < 0
                    d_lo = max(d_lo, lo_, S_["lo"] - S_["mid"])
                    d_hi = min(d_hi, hi_, S_["hi"] - S_["mid"])
                if not short or d_lo > d_hi:
                    continue
                d = d_lo if d_lo > 0 else d_hi
                if 0 < abs(d) <= shift_max:
                    out.append((frozenset(keys), d))
            return out
        flagged, full = attempt()
        if flagged and lane_pref > p_lane:
            # issue 167 (#69): what the layer has without the preference is not the preference's doing; a cell that is
            # worse with it gives it up, with the strips at its sides, until none is left; where giving up every strip
            # round such cells is not enough, the whole layer is drawn without the preference. Issue 175: such a cell
            # and its strips first give up the wide lanes alone (narrow, space apart), then the space
            plain["all"] = True
            inherent, _ = attempt()
            plain["all"] = False
            flagged, full = attempt()
            while flagged - inherent and not plain["all"]:
                worse = flagged - inherent
                more = {member[c[0], j][0] for n in worse for c in cells[n] for j in (c[1] - 1, c[1]) if (c[0], j) in member}
                if not nowide["all"] and (worse - nowide["cells"] or more - nowide["strips"]):
                    nowide["cells"] |= worse
                    nowide["strips"] |= more
                    flagged, full = attempt()
                    continue
                plain["cells"] |= worse
                if more - plain["strips"]:
                    plain["strips"] |= more
                else:
                    plain["all"] = True
                flagged, full = attempt()
        for n_tracks, a, b2, name, i in full:
            problem("capacity", "%s: %d tracks through the strip %s-%s, more than it has room for" % (L, n_tracks, list(a), list(b2)),
                    L, gate(name, i))
        for n in sorted(cells):
            for t in bad_at[n]:
                problem("cell", "%s cell %s: %s" % (L, list(n), t), L, centre(n), [c[0] for c in cells[n]])
                cell_at.append((problems[-1], L, centre(n)))    # issue 228 round 4: dropped when the drawing there is clean
        kept[L] |= {frozenset(kv) for kv in partner.items()}  # issue 171: the units at their pitch on this layer
        # the tracks
        for name in sorted(paths, key=rc):
            pts, last, end = track(name)
            side = D["balls"][name]["exit"]["side"]
            dx, dy = SIDE_DIR[side]
            if (end[0] - last[0]) * dx + (end[1] - last[1]) * dy <= 0:
                problem("exit", "ball %s: its track end would lie inside the rule area" % name, L, last, [name])
            leads[name] = (L, _clean(pts))
            exits[name] = (L, side, end)
            gate_at[name] = last                             # issue 178: where it passes the outermost row of via sites
        # issue 167: a pair unit with pair_width: its two tracks at that width from the point before the first strip
        # where they run side by side (narrower than the strips and cells counted: never nearer other copper); a unit
        # that gave its pitch up is drawn as before, and the product says how long it ran so
        for r in D.get("pairs", []) if pwid else ():
            if not (r.get("unit") and r["layer"] == L and all(n in paths for n in r["balls"])):
                continue
            got = {}
            for name in r["balls"]:
                other = r["balls"][1] if name == r["balls"][0] else r["balls"][0]
                i0 = next((i for i in range(len(paths[name]) - 1) if other in
                           (in_lane[member[name, i][0]].get(member[name, i][1] - 1), in_lane[member[name, i][0]].get(member[name, i][1] + 1))), None)
                if i0 is None:
                    continue
                b = B.balls[name]
                pts = [ball_xy(b.c, b.r) if pad else vpos(sites[name])]
                cut = None
                for i in range(len(paths[name])):
                    pts += inner.get((name, i), [])
                    if i < len(paths[name]) - 1:
                        cut = pts[-1] if i == i0 else cut
                        pts.append(gate(name, i))
                got[name] = (pts, cut, other)
            for name, (pts, cut, other) in got.items():
                k = pts.index(cut)
                if pair_own and name in partner and other in got:
                    # issue 171 (#71): back over the pieces before the cut that already run beside the partner at the
                    # pitch (the two 45 degree pieces into the first strip they share): the pair's width there too
                    while k > 0 and (pts[k - 1] == pts[k] or _beside(pts[k - 1], pts[k], got[other][0], lp_of.get(name, lane_pair))):
                        k -= 1
                    cut = pts[k]
                run_ = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts[k:], pts[k + 1:]))
                if name in partner:
                    pair_cut[name] = cut
                at = narrow_at.get(name) or narrow_at.get(other)
                pair_field[name] = {"unit": name in partner, "mm": mm(run_), "at": [list(at[0]), list(at[1])] if at else None}
        # issue 160: a pair the assignment leaves as one unit whose two tracks leave the field farther apart than the
        # pair's pitch (one straight from an outermost pad, the other between two pads) closes up outside the field
        for r in D.get("pairs", []):
            if r.get("unit") and r["layer"] == L and all(n in leads for n in r["balls"]) and r["balls"][0] in (getattr(B, "pair_cls", None) or {}):
                # issue 222: the official boards' escape: the straight lead of the outer pad (or via) starts off its
                # centre towards its partner, so that the two are at the pair's pitch inside the field
                _offset_start(r["balls"], leads, exits, lp_of.get(r["balls"][0], lane_pair), dict(
                    w=pw_of.get(r["balls"][0], pw), s=s, h2c=h2c, rpad=rpad, rvia=rvia, rhole=rhole, pad=pad,
                    net=lambda nm_: B.balls[nm_].net,
                    pads=[(ball_xy(q.c, q.r), q.net) for q in B.balls.values()] if pad else [],
                    vias=[(v["pos"], v["net"]) for _, v in sorted(via_at.items())] + [(p_, PLAN_NET) for _, (p_, _g) in sorted(held.items())]),
                    offset_at)
            if r.get("unit") and r["layer"] == L and all(n in leads for n in r["balls"]):
                _close_up(r["balls"], leads, exits, L, lp_of.get(r["balls"][0], lane_pair), h, pad, B, max(min_seg, ms_w(lane_w(r["balls"][0]))), dict(
                    w=w, s=s, h2c=h2c, rpad=rpad, rvia=rvia, rhole=rhole, net=lambda nm_: B.balls[nm_].net,
                    pads=[(ball_xy(q.c, q.r), q.net) for q in B.balls.values()] if pad else [],
                    vias=[(v["pos"], v["net"]) for _, v in sorted(via_at.items())] + [(p_, PLAN_NET) for _, (p_, _g) in sorted(held.items())]))
    # ---- shape: 0 / 45 / 90 degree segments, 45 degree corners
    for name, (L, pts) in leads.items():
        dirs = []
        for a, b2 in zip(pts, pts[1:]):
            dx, dy = b2[0] - a[0], b2[1] - a[1]
            if dx and dy and abs(dx) != abs(dy):
                problem("angle", "ball %s: a segment that is not at 0, 45 or 90 degrees" % name, L, a, [name])
            dirs.append(math.atan2(dy, dx))
        for k in range(1, len(dirs)):
            turn = abs(math.degrees(math.remainder(dirs[k] - dirs[k - 1], 2 * math.pi)))
            if abs(turn - 45.0) > 0.01:
                problem("angle", "ball %s: a corner of %.0f degrees" % (name, 180 - turn), L, pts[k], [name])
    # ---- widths: the wide width where a piece is clear at that width
    pads = [(ball_xy(b.c, b.r), rpad, b.net, name) for name, b in B.balls.items()]
    via_list = [(v["pos"], v["net"]) for _, v in sorted(via_at.items())]
    via_balls = {v["pos"]: v["balls"] for v in via_at.values()}
    raw = collections.defaultdict(list)                      # layer -> [(net, a, b, ball)] the leads' segments
    for name, (L, pts) in leads.items():
        cut, after = pair_cut.get(name), False             # issue 167: a pair unit's width from its cut on
        if name in in_pair:                                  # issue 181: a pair's track at its one width all the way
            cut, after = None, True
        for a, b2 in zip(pts, pts[1:]):
            if cut is not None and not after:
                if a == cut:
                    after = True
                elif cut != b2 and _pt_seg(cut, a, b2) < 0.5:
                    raw[L].append((B.balls[name].net, a, cut, name))
                    a, after = cut, True
            raw[L].append((B.balls[name].net, a, b2, "pair:" + name if after else name))
    for sg in bones:
        if sg.role == "bone" and (B.balls[sg.ball].kind in ("signal", "via") or (B.balls[sg.ball].kind == "low" and B.balls[sg.ball].width)):
            # (issue 279: a low-priority ball's dog-bone too when it has a width of its own)
            raw[sg.layer].append((sg.net, sg.a, sg.b, "bone:" + sg.ball))
    cellsize = 2 * pitch
    # issue 161: a supply that leaves as a track with a [[track]] width: that width where it is clear (decided first,
    # against the other leads at the widest they may take), else the rule area's track
    prefw = {n: gi(B.balls[n].width) for n in leads if B.balls[n].kind == "track" and B.balls[n].width}
    # issue 279: a signal's own width ([[width]]) as a [[track]] width: its lead, and its dog-bone where it has one, at
    # that width where clear (a must signal's lanes are laid at it too: wide_lane), narrowed like a wide lead elsewhere
    own_w = {n: gi(B.balls[n].width) for n in B.balls if B.balls[n].kind in ("signal", "low") and B.balls[n].width}
    prefw.update({n: W_ for n, W_ in own_w.items() if n in leads})
    prefw.update({"bone:" + n: W_ for n, W_ in own_w.items() if D["balls"][n].get("via") and n not in plan_only})
    units_drawn = {n for n in leads if ((B.balls[n].kind == "track" and B.balls[n].unit) or data.sig_unit(B.balls[n]))
                   and D["balls"][n].get("wide")}            # issue 178 (279)
    small_set = {n for n in leads if B.balls[n].small}      # issue 188: the small level's
    small_cut = {}                                           # issue 188: ball -> (thin width, where it turns to its class width)
    decided = collections.defaultdict(list)
    units = collections.defaultdict(list)                    # issue 177: layer -> the pair units' two tracks
    for r in D.get("pairs", []):
        p_, q_ = r["balls"]
        if r.get("unit") and p_ in leads and q_ in leads and leads[p_][0] == leads[q_][0]:
            units[leads[p_][0]].append((p_, q_))
    for L, items in raw.items():
        if prefw:
            items = [it for it in items if it[3] in prefw] + [it for it in items if it[3] not in prefw]
        ix = Index(cellsize)
        for it in items:
            ix.add(it, _box(it[1], it[2]))
        pix = Index(cellsize)
        if L == pad_layer:
            for pd in pads:
                pix.add(("pad",) + pd, _box(pd[0], pd[0]))
        for pos, net in via_list + [(p_, PLAN_NET) for p_, _g in held.values()]:     # issue 173: planned vias too
            pix.add(("via", pos, None, net, None), _box(pos, pos))
        def tight(net, a, b2, owner, W):
            """The parts (t0, t1) of segment a-b2 of `owner` where width W is not clear."""
            narrow = []
            reach = max(W, wide or w, max(prefw.values() or [0])) + max(s, spc) + max(rpad, rvia) + h2c
            for kind, pos, rad, onet, _ in pix.near(_box(a, b2, reach)):
                if onet == net:
                    continue
                need = (rad + s if kind == "pad" else max(rvia + s, rhole + h2c)) + W / 2.0 + 1
                iv = _near_circle(a, b2, pos, need)
                if iv:
                    narrow.append(iv)
            for onet, c, d2, oo in ix.near(_box(a, b2, reach)):
                if onet == net:
                    continue
                # issue 178: two small supplies of wide = "unit" entries keep the clearance from each other, not space;
                # issue 188: two of the small level keep `beside` (the larger of theirs), one of them and another track
                # the clearance
                gap_ = s if owner in units_drawn and oo in units_drawn else \
                    gi(max(B.balls[owner].beside, B.balls[oo].beside)) if owner in small_set and oo in small_set else \
                    s if owner in small_set or oo in small_set else spc
                if oo in decided:                       # issue 161: a supply's track as it was drawn
                    for c2, d3, ow in decided[oo]:
                        iv = _near_seg(a, b2, c2, d3, W / 2.0 + ow / 2.0 + gap_ + WIDE_GAP)     # issue 175: space
                        if iv:
                            narrow.append(iv)
                    continue
                if owner in prefw or oo in prefw:
                    iv = _near_seg(a, b2, c, d2, W / 2.0 + (prefw.get(oo) or wide or w) / 2.0 + gap_ + WIDE_GAP)
                elif oo[5:] in in_pair and pw_of.get(oo[5:], pw) > (wide or w):     # issue 181: a pair wider than `wide` beside it
                    iv = _near_seg(a, b2, c, d2, W / 2.0 + pw_of.get(oo[5:], pw) / 2.0 + spc + WIDE_GAP)
                else:
                    iv = _near_seg(a, b2, c, d2, wide + spc + WIDE_GAP)
                if iv:
                    narrow.append(iv)
            return narrow

        def emit(owner, its, cuts, W):
            role, ball = ("bone", owner[5:]) if owner.startswith("bone:") else ("lead", owner)
            for (net, a, b2), pieces in zip(its, cuts):
                steps = max(abs(b2[0] - a[0]), abs(b2[1] - a[1]))
                for k0, k1, is_wide in pieces:
                    pa = (a[0] + (b2[0] - a[0]) * k0 // steps, a[1] + (b2[1] - a[1]) * k0 // steps)
                    pb = (a[0] + (b2[0] - a[0]) * k1 // steps, a[1] + (b2[1] - a[1]) * k1 // steps)
                    segs.append(Seg(net, L, pa, pb, W if is_wide else w, role, ball))
                    if owner in prefw:
                        decided[owner].append((pa, pb, W if is_wide else w))
        # issue 177: a track's segments together (one owner after the other, in order from its pad or via outward):
        # its width changes once at most (NECK; before, each segment on its own: wide wherever clear). The [[track]]
        # widths are decided first (the other leads are held against them as drawn), the other tracks after all of
        # them are known, so that a pair unit's two change at the same place
        groups = []
        for net, a, b2, owner in items:
            if not groups or groups[-1][0] != owner:
                groups.append((owner, []))
            groups[-1][1].append((net, a, b2))
        later = []
        for owner, its in groups:
            W = None if owner.startswith("pair:") else (prefw.get(owner) or wide)      # the width wanted here
            geo_ = [(max(abs(b2[0] - a[0]), abs(b2[1] - a[1])), math.hypot(b2[0] - a[0], b2[1] - a[1])) for _, a, b2 in its]
            geo_ = [(st, ln / st) for st, ln in geo_]
            narrow = [tight(net, a, b2, owner, W) for net, a, b2 in its] if W else None
            later.append((owner, its, geo_, narrow, W))
            if owner in small_set:
                # issue 188: from the via the widest `thin` width clear up to the last place its class width is not,
                # `settle` past that place the class width (once); the exit widening comes after (_small_exits)
                b_ = B.balls[owner]
                cut = _neck_at(geo_, narrow, ms_w(w), WIDE_MIN * W)
                if cut is not None:
                    cut = _settle(geo_, cut, gi(b_.settle), ms_w(w), WIDE_MIN * W)
                pieces = _pieces_at(geo_, cut)
                tw = w
                if cut is not None:
                    for t_ in b_.thin:
                        T_ = gi(t_)
                        if T_ <= w or all(not [iv for iv in tight(net, a, b2, owner, T_)
                                               if any(not is_w and iv[0] * st < k1 and iv[1] * st > k0 for k0, k1, is_w in pcs)]
                                          for (net, a, b2), pcs, (st, _) in zip(its, pieces, geo_)):
                            tw = max(T_, w)
                            break
                small_cut[owner] = (tw, cut)
                for (net, a, b2), pcs in zip(its, pieces):
                    steps = max(abs(b2[0] - a[0]), abs(b2[1] - a[1]))
                    for k0, k1, is_wide in pcs:
                        pa = (a[0] + (b2[0] - a[0]) * k0 // steps, a[1] + (b2[1] - a[1]) * k0 // steps)
                        pb = (a[0] + (b2[0] - a[0]) * k1 // steps, a[1] + (b2[1] - a[1]) * k1 // steps)
                        segs.append(Seg(net, L, pa, pb, W if is_wide else tw, "lead", owner))
                        decided[owner].append((pa, pb, W if is_wide else tw))
            elif owner in prefw:
                emit(owner, its, _neck(geo_, narrow, W, ms_w(w), WIDE_MIN * W) if NECK else
                     [_pieces(st, u, nw, W, ms_w(w), WIDE_MIN * W) for (st, u), nw in zip(geo_, narrow)], W)
        cut_at = {}
        if NECK:
            for owner, its, geo_, narrow, W in later:
                if W and owner not in prefw:
                    cut_at[owner] = _neck_at(geo_, narrow, ms_w(w), WIDE_MIN * W, owner in pair_cut)
            for _round in range(3):                      # a pair unit's two tracks change at the same place
                moved_ = False
                for p_, q_ in units.get(L, ()):
                    if p_ not in cut_at or q_ not in cut_at:
                        continue
                    for x_, y_ in ((p_, q_), (q_, p_)):
                        if cut_at[y_] is None:
                            continue
                        gx = next(g for g in later if g[0] == x_)
                        gy = next(g for g in later if g[0] == y_)
                        at_ = _along_at(gx[1], _point_at(gy[1], cut_at[y_]))
                        if cut_at[x_] is None or at_ > cut_at[x_]:
                            cut_at[x_] = _neck_at(gx[2], gx[3], ms_w(w), WIDE_MIN * gx[4], x_ in pair_cut, at_)
                            moved_ = True
                if not moved_:
                    break
        for owner, its, geo_, narrow, W in later:
            if owner in prefw:
                continue
            if owner.startswith("pair:"):                    # issue 167: a pair unit's track at pair_width (181: any
                nm_ = owner[5:]                              # pair's track at its one width)
                Wp = pw_of.get(nm_, pw) if nm_ in in_pair else pwid
                if nm_ in pw_of and Wp > w:                  # issue 222 (round 3): narrowest where a via is too near
                    for net, a, b2 in its:
                        steps = max(abs(b2[0] - a[0]), abs(b2[1] - a[1]))
                        near_ = []
                        for kind, pos, rad, onet, _ in pix.near(_box(a, b2, Wp + rvia + h2c + s)):
                            if kind != "pad" and onet != net:
                                iv = _near_circle(a, b2, pos, max(rvia + s, rhole + h2c) + Wp / 2.0 + 1)
                                if iv:
                                    near_.append(iv)
                        if not near_ or not steps:
                            segs.append(Seg(net, L, a, b2, Wp, "lead", nm_))
                            continue
                        unit_ = math.hypot(b2[0] - a[0], b2[1] - a[1]) / steps
                        for k0, k1, is_w in _pieces(steps, unit_, near_, Wp, ms_w(w), ms_w(Wp)):
                            pa = (a[0] + (b2[0] - a[0]) * k0 // steps, a[1] + (b2[1] - a[1]) * k0 // steps)
                            pb = (a[0] + (b2[0] - a[0]) * k1 // steps, a[1] + (b2[1] - a[1]) * k1 // steps)
                            segs.append(Seg(net, L, pa, pb, Wp if is_w else w, "lead", nm_))
                            if not is_w:
                                pair_narrow[nm_] = pair_narrow.get(nm_, 0) + math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                    continue
                for net, a, b2 in its:
                    segs.append(Seg(net, L, a, b2, Wp, "lead", nm_))
                continue
            if not W:
                emit(owner, its, [[(0, st, False)] for st, _ in geo_], W)
            elif NECK:
                emit(owner, its, _pieces_at(geo_, cut_at[owner]), W)
            else:
                emit(owner, its, [_pieces(st, u, nw, W, ms_w(w), WIDE_MIN * W) for (st, u), nw in zip(geo_, narrow)], W)
    # issue 178: a [[track]] wide = "unit" ball's exit (exit_width, else 0.05 less down to its width) and its joins
    small_exit = _exits(B, leads, exits, gate_at, segs, via_list + [(p_, PLAN_NET) for p_, _g in held.values()], pads, dict(
        w=w, s=s, spc=spc, rvia=rvia, rhole=rhole, h2c=h2c, via_keep=via_keep, ms=ms_w, pad_layer=pad_layer, cell=cellsize))
    small_out = {}
    if small_set:                                            # issue 188: the small level's exits
        small_out = _small_exits(B, leads, exits, segs, via_list + [(p_, PLAN_NET) for p_, _g in held.values()], pads, dict(
            s=s, rvia=rvia, rhole=rhole, h2c=h2c, via_keep=via_keep, ms=ms_w, pad_layer=pad_layer, cell=cellsize, h=h,
            beside=lambda nm_: gi(B.balls[nm_].beside)))
    joins_drawn = []
    for q in sorted(B.balls, key=lambda n_: (B.balls[n_].r, B.balls[n_].c)):
        p = D["balls"][q].get("join")
        if not p or p not in leads or not D["balls"][q].get("via") or not D["balls"][p].get("via"):
            continue
        if D["balls"][q].get("join_kind") == "ball":         # issue 188: on its lead's via: its dog-bone is all
            joins_drawn.append(q)
            continue
        first = next((x for x in segs if x.role == "lead" and x.ball == p), None)
        if first is None:
            continue
        if D["balls"][q].get("join_kind") == "tie":          # issue 252: pad to pad on the pad layer (its own via has
            bp_, bq_ = B.balls[p], B.balls[q]                # its dog-bone as every ball's)
            segs.append(Seg(bq_.net, pad_layer, ball_xy(bp_.c, bp_.r), ball_xy(bq_.c, bq_.r), first.w, "tie", p + "-" + q))
            joins_drawn.append(q)
            continue
        segs.append(Seg(B.balls[q].net, leads[p][0], vpos(D["balls"][q]["via"]["site"]), vpos(D["balls"][p]["via"]["site"]), first.w, "join", q))
        joins_drawn.append(q)

    # the dog-bones of ground and supply balls: `bone` wide where that is clear, else the track width
    def clear(sg, width, others, skip_net):
        """The first thing closer to segment sg at `width` than the rules allow, or None."""
        for o in others.near(_box(sg.a, sg.b, width + s + h2c + max(rpad, rvia))):
            if o[0] == "seg":
                x = o[1]
                if x.net == skip_net or x.layer != sg.layer or x is sg:
                    continue
                gap = _seg_seg(sg.a, sg.b, x.a, x.b) - width / 2.0 - x.w / 2.0
                if gap < s - 0.5:
                    return "the %s track of %s" % (x.layer, x.net)
            elif o[0] == "pad":
                if o[3] == skip_net or sg.layer != pad_layer:
                    continue
                if _pt_seg(o[1], sg.a, sg.b) - o[2] - width / 2.0 < s - 0.5:
                    return "the pad of %s (%s)" % (o[4], o[3])
            elif o[0] == "plan_only":                            # issue 173: a plan-only ball's planned via
                dist = _pt_seg(o[1], sg.a, sg.b) - width / 2.0
                if respect and (dist - rvia < s - 0.5 or dist - rhole < h2c - 0.5):
                    return "the plan-only plan (the planned via of %s)" % o[2]
            else:
                if o[2] == skip_net:
                    continue
                dist = _pt_seg(o[1], sg.a, sg.b) - width / 2.0
                if dist - rvia < s - 0.5 or dist - rhole < h2c - 0.5:
                    return "the via of %s" % o[2]
        return None

    def copper():
        ix = Index(cellsize)
        for x in segs:
            ix.add(("seg", x), _box(x.a, x.b))
        for pd in pads:
            ix.add(("pad", pd[0], pd[1], pd[2], pd[3]), _box(pd[0], pd[0]))
        for pos, net in via_list:
            ix.add(("via", pos, net), _box(pos, pos))
        for q, (pos, g) in sorted(plan_via.items()):           # issue 173: the plan-only balls' planned vias
            if q not in via_at:
                ix.add(("plan_only", pos, g), _box(pos, pos))
        return ix
    ix = copper()
    narrowed = []
    for sg in bones:
        if B.balls[sg.ball].kind in ("signal", "via"):
            continue
        if sg.w > wn and clear(sg, sg.w, ix, sg.net):
            narrowed.append({"ball": sg.ball, "net": sg.net, "why": clear(sg, sg.w, ix, sg.net)})
            sg.w = wn
        segs.append(sg)
    # the plan-only balls' planned pad-layer paths and vias (nothing of them is drawn): a link (issue 169) keeps off them
    # as it would off a track and a via, so that the fan-out check's plan_only item holds on the board; since issue
    # 173 the ties and the mesh pass too (planned(): the copper drawn after the assignment that the model did not count)
    gix = Index(cellsize)
    for g in sorted(plan_only):
        dg = D["balls"][g]
        bg = B.balls[g]
        if dg.get("via"):
            p_ = vpos(dg["via"]["site"])
            gix.add(("via", p_), _box(p_, p_))
            gix.add(("seg", ball_xy(bg.c, bg.r), p_), _box(ball_xy(bg.c, bg.r), p_))      # its dog-bone
        if dg.get("layer") == pad_layer and dg.get("nodes"):
            pts_ = [ball_xy(bg.c, bg.r)] + [site_xy(*q) for q in dg["nodes"]]
            for a_, b_ in zip(pts_, pts_[1:]):
                gix.add(("seg", a_, b_), _box(a_, b_))

    def plan_clear(sg, W):
        for o in gix.near(_box(sg.a, sg.b, W + s + via_keep)):
            if o[0] == "via" and _pt_seg(o[1], sg.a, sg.b) < W / 2.0 + via_keep:
                return False
            if o[0] == "seg" and _seg_seg(sg.a, sg.b, o[1], o[2]) < (W + w) / 2.0 + s:
                return False
        return True

    def planned(sg, W):
        """Issue 173: sg at width W in the way of a plan-only ball's plan (its planned via, dog-bone or pad-layer path)."""
        return "the plan-only plan" if respect and not plan_clear(sg, W) else None
    # ---- ties between orthogonally adjacent balls of one plane net; those the assignment chose (issue 153: a ball
    # without a dog-bone of its own reaches one over them) must be drawn: one that is not clear is a finding
    ties_drawn, ties_skipped = 0, []
    diag_at = {}                                             # issue 167: via site -> the diagonal tie through it
    # issue 179: the nets of a [[plane]] entry with mesh = "lattice" (the 45 degree lattice, _lattice below)
    lattice_nets = sorted({b.net for b in B.balls.values() if b.kind == "plane" and b.policy is not None
                           and B.planes[b.policy]["mesh"] == "lattice"})
    chosen = {frozenset(t["balls"]) for t in D.get("ties", [])}
    if chosen and not tie:
        raise data.FanError("%s: the assignment chose ties (a [[bga.%s.plane]] with reach), and `tie` is missing" % (where, B.ref))
    for t in D.get("ties", []):                              # issue 179: the lattice has no orthogonal tie
        p, q = (B.balls[n_] for n_ in t["balls"])
        if p.net in lattice_nets and abs(p.c - q.c) + abs(p.r - q.r) == 1:
            raise data.FanError("%s: the assignment chose the orthogonal tie %s - %s of %s, whose [[plane]] entry is mesh = "
                                "\"lattice\" (diagonal ties only): run the assignment again" % (where, t["balls"][0], t["balls"][1], p.net))
    if tie:
        ix = copper()
        for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            b = B.balls[name]
            if b.kind != "plane" or b.net in lattice_nets:      # issue 179: no orthogonal tie in the lattice (R5)
                continue
            for c2, r2_ in ((c + 1, r), (c, r + 1)):
                other = B.at.get((c2, r2_))
                if other is None or B.balls[other].kind != "plane" or B.balls[other].net != b.net:
                    continue
                sg = Seg(b.net, pad_layer, ball_xy(c, r), ball_xy(c2, r2_), tie, "tie", name + "-" + other)
                why = clear(sg, tie, ix, b.net)
                if not why and frozenset((name, other)) not in chosen:
                    why = planned(sg, tie)                   # issue 173 (the chosen ones were solved with the plan)
                if why and frozenset((name, other)) in chosen:
                    problem("tie", "the tie %s-%s (%s) the assignment chose is not clear of %s" % (name, other, b.net, why),
                            pad_layer, ball_xy(c, r), [name, other])
                elif why:
                    ties_skipped.append({"balls": [name, other], "net": b.net, "why": why})
                else:
                    segs.append(sg)
                    ties_drawn += 1
        # issue 167: the diagonal ties the assignment chose (through the empty via site between the two balls)
        for t in D.get("ties", []):
            p, q = t["balls"]
            bp, bq = B.balls[p], B.balls[q]
            mid = B.diag_site((bp.c, bp.r), (bq.c, bq.r))
            if mid is None:
                continue
            sg = Seg(bp.net, pad_layer, ball_xy(bp.c, bp.r), ball_xy(bq.c, bq.r), tie, "tie", p + "-" + q)
            why = clear(sg, tie, ix, bp.net) or ("the via at %s" % list(mid) if mid in via_at else None) or \
                ("the diagonal tie %s" % diag_at[mid] if mid in diag_at else None)
            if why:
                problem("tie", "the diagonal tie %s-%s (%s) the assignment chose is not clear of %s" % (p, q, bp.net, why),
                        pad_layer, ball_xy(bp.c, bp.r), [p, q])
                continue
            segs.append(sg)
            diag_at[mid] = sg.ball
            ties_drawn += 1
    # ---- issue 161: the nets of a [[plane]] entry with mesh = true: after everything assigned, every diagonal
    # neighbour of the net joined through the empty via site between them where that is clear (orthogonal ones are
    # the ties above); then each such net's pieces on the pad layer (ties, and dog-bones that meet on a shared via)
    mesh = {}
    mesh_nets = sorted({b.net for b in B.balls.values() if b.kind == "plane" and b.policy is not None and B.planes[b.policy]["mesh"] is True})
    if mesh_nets:
        ix = copper()
        diag, onvia = collections.Counter(), collections.Counter()
        for x in segs:                                       # issue 167: the diagonal ties the assignment chose
            if x.role == "tie" and x.a[0] != x.b[0] and x.a[1] != x.b[1]:
                diag[x.net] += 1
        why = collections.defaultdict(list)                  # ball -> what kept a link of it from being drawn
        kind = lambda t: "plan_only" if "plan-only" in t else "via" if "via" in t else "pad" if "pad" in t else "track"
        for x in ties_skipped:                               # the orthogonal ties left out above
            for n_ in x["balls"]:
                why[n_].append(kind(x["why"]))
        for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            b = B.balls[name]
            if b.kind != "plane" or b.net not in mesh_nets:
                continue
            for dc, mid in ((1, (c + 1, r + 1)), (-1, (c, r + 1))):
                other = B.at.get((c + dc, r + 1))
                if other is None or B.balls[other].kind != "plane" or B.balls[other].net != b.net or mid in via_at:
                    continue
                if mid in diag_at:                           # issue 167 (#68): one diagonal through a site, never two
                    why[name].append("diagonal"), why[other].append("diagonal")
                    continue
                sg = Seg(b.net, pad_layer, ball_xy(c, r), ball_xy(c + dc, r + 1), tie, "tie", name + "-" + other)
                bad = clear(sg, tie, ix, b.net) or planned(sg, tie)
                if bad:
                    why[name].append(kind(bad)), why[other].append(kind(bad))
                    continue
                segs.append(sg)
                ix.add(("seg", sg), _box(sg.a, sg.b))
                diag_at[mid] = sg.ball
                diag[b.net] += 1
        # issue 164: a ball to a via of its net at one of its own corners (a neighbour's: the diagonal one's first,
        # pad, via and neighbour then in one line; an orthogonal one's meets that dog-bone at 90 degrees, so the via's
        # dog-bones are grouped as a shared via's are, planning.fanout.draw); not beyond the entry's per_via
        for diagonal in (True, False):
            for (c, r), name in sorted(B.at.items(), key=lambda kv: (kv[0][1], kv[0][0])):
                b = B.balls[name]
                if b.kind != "plane" or b.net not in mesh_nets:
                    continue
                for q in b.corners():
                    v = via_at.get(q)
                    if v is None or v["net"] != b.net or name in v["balls"] or name in v.get("mesh", []) or not v["balls"]:
                        continue
                    opp = (2 * q[0] - 1 - c, 2 * q[1] - 1 - r)
                    if all((B.balls[o].c, B.balls[o].r) == opp for o in v["balls"]) != diagonal:
                        continue
                    if len(v["balls"]) + len(v.get("mesh", [])) + 1 > B.planes[b.policy]["per_via"]:
                        why[name].append("per_via")
                        continue
                    sg = Seg(b.net, pad_layer, ball_xy(c, r), v["pos"], tie, "mesh", name + "-" + v["balls"][0])
                    bad = clear(sg, tie, ix, b.net) or planned(sg, tie)
                    if bad:
                        why[name].append(kind(bad))
                        continue
                    segs.append(sg)
                    ix.add(("seg", sg), _box(sg.a, sg.b))
                    v.setdefault("mesh", []).append(name)
                    onvia[b.net] += 1
        # issue 169: links through the positions without a ball and the empty via sites (the official boards' way)
        links = collections.Counter()
        for net in mesh_nets:
            pol_ = next(B.planes[b.policy] for b in B.balls.values() if b.kind == "plane" and b.net == net and b.policy is not None)
            if pol_.get("link"):
                links[net] = _links(B, net, segs, ix, via_at, diag_at, clear, [tie, wn] if wn < tie else [tie], h, pad_layer, plan_clear)
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for x in segs:
            if x.role in ("tie", "mesh", "link") and x.net in mesh_nets:
                p_, q_ = x.ball.split("#")[0].split("-")
                parent[find(p_)] = find(q_)
        for v in via_at.values():
            if v["net"] in mesh_nets:
                for q_ in v["balls"][1:]:
                    parent[find(v["balls"][0])] = find(q_)
        for net in mesh_nets:
            mine = [n for n, b in B.balls.items() if b.kind == "plane" and b.net == net]
            sizes = collections.Counter(find(n) for n in mine)
            big = max(sizes, key=lambda k: (sizes[k], k))
            apart = [n for n in mine if find(n) != big]
            mesh[net] = {"balls": len(mine), "pieces": len(sizes), "largest": max(sizes.values()), "diagonals": diag[net],
                         "ties": sum(1 for x in segs if x.role == "tie" and x.net == net), "to_via": onvia[net],
                         "apart": dict(sorted(collections.Counter(k for n in apart for k in (set(why[n]) or {"walled"})).items())),
                         **({"links": links[net]} if net in links else {})}
    # ---- issue 264: a lattice net's dog-bone to a via off the corner sites bends at a corner site (before the lattice,
    # which takes the bent pieces as its edges; after the ties, which the assignment chose)
    bent, bent_end = None, {}
    if lattice_nets:
        import types
        bent, bent_end = _bend_bones(types.SimpleNamespace(
            B=B, D=D, segs=segs, via_at=via_at, held=held, plan_only=plan_only, lattice_nets=lattice_nets, clear=clear,
            planned=planned, copper=copper, ball_xy=ball_xy, site_xy=site_xy, vpos=vpos, h=h, pad_layer=pad_layer, bone=bone,
            wn=wn, shortest=shortest, narrowed=narrowed, rvia=rvia, rhole=rhole, s=s, h2c=h2c))
        bent.update(links=[], links_kept=[])
    # ---- issue 179: the nets of a [[plane]] entry with mesh = "lattice": the 45 degree lattice after everything else
    if lattice_nets:
        mesh.update(_lattice(B, lattice_nets, segs, via_at, clear, planned, copper, held, tie, wn, h, pad_layer, rpad, bent))
        # the item `lattice`: no orthogonal ball-to-ball track, no loose end of the lattice
        for net in lattice_nets:
            for kind_, text_, pos_, balls_ in lattice_faults(B, net, [x for x in segs if x.net == net and x.layer == pad_layer],
                                                             [v["pos"] for v in via_at.values() if v["net"] == net], h, rpad):
                problem("lattice", "%s %s: %s" % (pad_layer, net, text_), pad_layer, pos_, balls_)
    fill_last = True                                         # issue 252 / 259: the fill after the widening, always
    # ---- issue 188, fifth round: with small_first = "must" the small supplies' pieces below their class width as
    # wide as the copper drawn around them allows (widen_small: the must balls first, then the others, each by name;
    # not on the capacitors' layer, whose pads are placed after this)
    widened = None
    if WIDEN and P.solve["small_first"] in ("must", "lanes"):
        lanes_ = P.solve["small_first"] == "lanes"           # issue 211 round 4: the joiners' tracks too (U20 to U21's
        joiners_ = {x.ball for x in segs if x.role == "join"} if lanes_ else set()      # via was 0.18 from the via)
        mine_ = sorted((n for n in set(leads) | joiners_ if B.balls[n].small), key=lambda n: (not B.balls[n].must, _ball_key(B, n)))
        small_ = {n for n, b in B.balls.items() if b.small}
        segs[:], widened = widen_small(
            [(n, sorted({gi(t_) for t_ in B.balls[n].thin} | {gi(B.balls[n].width)})) for n in mine_], segs,
            via_list + [(pos, PLAN_NET) for q, (pos, g) in sorted(plan_via.items()) if q not in via_at],
            pads, pad_layer,
            dict(s=s, rvia=rvia, rhole=rhole, h2c=h2c, min_len=gi(WIDEN_MIN), ms=ms_w, cell=cellsize, grid=WIDEN_STEP if SMALL_LINE else 0,
                 grid_ok=lambda x_: _laid_wide(B, D, x_, ball_xy, site_xy, pad_layer),
                 skip={(D.get("capacitors") or {}).get("layer")} - {None}, joins=lanes_,
                 gap=lambda p_, q_: gi(max(B.balls[p_].beside, B.balls[q_].beside)) if p_ in small_ and q_ in small_ else s))
    if fill_last:                                            # (the fill lowest: nothing drawn yields to it; issue 259:
        # the old order, the fill and the neck item before the widening, went) ---- issue 187: the vias filled in last (planning.fanout.fill): picked here for the assignment step (pick), else
        # the assignment's D["fill"] drawn again; nothing without a `fill` entry or record
        from Tools.KiCadDesignTools.planning.fanout import fill as fill_mod
        import types
        fill_geo, fill_pick = fill_mod.overlay(types.SimpleNamespace(
            B=B, D=D, pick=pick, segs=segs, via_at=via_at, via_list=via_list, via_balls=via_balls, plan_via=plan_via,
            plan_lines=plan_lines, respect=respect, clear=clear, planned=planned, copper=copper, problem=problem, s=s,
            rvia=rvia, rhole=rhole, h2c=h2c, rpad=rpad, w=w, wn=wn, tie=tie, bone=bone, h=h, ball_xy=ball_xy, site_xy=site_xy,
            lattice_nets=lattice_nets, mesh=mesh, signal_layers=P.signal_layers, drawn=True))
        # ---- issue 196: the supplies' widest way out through their blocks (item `neck`; planning.fanout.neck)
        from Tools.KiCadDesignTools.planning.fanout import neck as neck_mod
        power_geo = neck_mod.geometry_item(B, via_at, plan_via, G, problem, segs=segs, plan_lines=plan_lines if respect else ())
    # ---- issue 228 round 4: a piece shorter than min_seg_k x its width (a short corner or step the width steps made
    # wide; the cells lay every track at its lane width). A signal: its one width change moves out past it (below).
    # Anything else (a supply): first the local repair moves its lines so that it reaches its length (below), and only
    # what it cannot mend takes the widest of its track's own widths and the width it is long enough for (on 0.01 mm),
    # not below the narrow width (narrow_rest): narrower copper keeps every clearance it had. One pass over everything drawn, whatever drew it; what is shorter than the
    # narrow width's shortest stays and is the self-check's `short`
    fit_short = {}
    widths_of = collections.defaultdict(set)
    for x in segs:
        widths_of[(x.net, x.ball)].add(x.w)
    # a signal's track (one width change, issue 177): its change moves out past the last such piece instead, narrow to
    # there; what is left wide shorter than a wide piece may be, narrow too
    by_ball = collections.defaultdict(list)
    for x in segs:
        if x.role == "lead" and B.balls.get(x.ball) is not None and B.balls[x.ball].kind == "signal" and x.ball not in in_pair:
            by_ball[x.ball].append(x)
    for nm_, its_ in by_ball.items():
        bad_ = [i for i, x in enumerate(its_) if x.w > w and math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) < shortest(x) - 0.5]
        if not bad_:
            continue
        rest_ = its_[bad_[-1] + 1:]
        if sum(math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) for x in rest_ if x.w > w) < WIDE_MIN * (wide or w):
            rest_ = []
        for x in its_[:len(its_) - len(rest_)]:
            if x.w > w:
                x.w = w
                fit_short[nm_] = fit_short.get(nm_, 0) + 1

    def narrow_rest():
        """The pieces still too short after the repair: the widest width they are long enough for (the last resort)."""
        gone, again = set(), False
        for x in segs:
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
            if ln >= shortest(x) - 0.5 or id(x) in gone:
                continue
            # a cut with no width change (two pieces of one width in line): one piece again
            y = next((y for y in segs if y is not x and id(y) not in gone and y.ball == x.ball and y.layer == x.layer and
                      y.role == x.role and y.w == x.w and (y.b == x.a or y.a == x.b) and
                      (y.b[0] - y.a[0]) * (x.b[1] - x.a[1]) == (y.b[1] - y.a[1]) * (x.b[0] - x.a[0])), None)
            if y is not None:
                if y.b == x.a:
                    y.b = x.b
                else:
                    y.a = x.a
                gone.add(id(x))
                continue
            fit_ = int(ln / seg_k) // 100 * 100              # (or the width it is long enough for, on 0.01 mm)
            cands = [W_ for W_ in widths_of[(x.net, x.ball)] | {w, wn, fit_} if max(w, wn) <= W_ < x.w and ln >= ms_w(W_) - 0.5] or \
                [W_ for W_ in (w, wn) if W_ < x.w and ln >= ms_w(W_) - 0.5]
            # a narrower piece of its own track in line with it (a width change inside one line): the two at that width
            # are one piece, long enough when together they are (the change moves, no new width)
            d_ = (x.b[0] - x.a[0], x.b[1] - x.a[1])
            for y in segs:
                if y is not x and y.ball == x.ball and y.layer == x.layer and y.role == x.role and y.w < x.w and \
                        (y.b == x.a or y.a == x.b) and (y.b[0] - y.a[0]) * d_[1] == (y.b[1] - y.a[1]) * d_[0] and \
                        ln + math.hypot(y.b[0] - y.a[0], y.b[1] - y.a[1]) >= ms_w(y.w) - 0.5:
                    cands.append(y.w)
            if cands:
                fit_short[x.ball] = fit_short.get(x.ball, 0) + 1
                x.w, again = max(cands), True
        if gone:
            segs[:] = [x for x in segs if id(x) not in gone]
        if again:                                            # issue 299: one narrowed to its neighbour's width is one
            narrow_rest()                                    # piece with it now (each pass narrows: it ends)
    # ---- issue 228 round 4: the local repair (planning.fanout.repair) where the copper as drawn breaks a rule: the
    # tracks round it keep their topology and directions, their lines move by the least total (an LP); a cell whose
    # bends did not fit is no finding when the copper drawn there breaks no rule. Nothing runs where nothing is found
    repaired = []
    if REPAIR and D.get("repair", True):                 # (model.cell_jams: without it, the cells as the solver left them)
        from Tools.KiCadDesignTools.planning.fanout import repair as repair_mod
        env_ = {L_: {"vias": via_list + [(p_, PLAN_NET) for p_, _g in held.values()],
                     "pads": [(pd[0], pd[1], pd[2]) for pd in pads] if L_ == pad_layer else []} for L_ in B.layers}
        pairs_ = collections.defaultdict(dict)
        if B.draw.get("pair_gap") is not None or gap_of:
            for L_, us_ in kept.items():
                for u in us_:
                    p_, n_ = sorted(u, key=lambda q: _ball_key(B, q))
                    gp_ = gap_of.get(p_, gi(B.draw["pair_gap"]) if B.draw.get("pair_gap") is not None else None)
                    if gp_ is not None:
                        lp_ = lp_of.get(p_, lane_pair)
                        pairs_[L_][p_], pairs_[L_][n_] = (n_, lp_, gp_, pw_of.get(p_)), (p_, lp_, gp_, pw_of.get(p_))
        RK = dict(s=s, rvia=rvia, rhole=rhole, h2c=h2c, w=w, cell=cellsize, pitch=pitch, shortest=shortest, pairs=pairs_,
                  coupled=pair_coupled, tol=PAIR_GAP_TOL, bend_tol=data.BEND_TOL, move_max=gi(repair_mod.MOVE_MAX),
                  window=int(repair_mod.WINDOW * pitch))
        repaired = repair_mod.repair(segs, env_, RK, Seg)
        for r_ in repaired:
            r_["pos"] = [mm(r_["pos"][0]), mm(r_["pos"][1])]
            for nm_ in r_["balls"]:                          # the leads as now drawn
                ch_ = repair_mod._chain(segs, nm_, r_["layer"])
                if ch_ and nm_ in leads:
                    leads[nm_] = (r_["layer"], _clean([ch_[0].a] + [x.b for x in ch_]))
        narrow_rest()
        for pr_, L_, c_ in cell_at:
            box_ = (c_[0] - h, c_[1] - h, c_[0] + h, c_[1] + h)
            if not repair_mod.faults([x for x in segs if x.layer == L_], env_[L_], dict(RK, pairs=pairs_.get(L_, {})), box_):
                problems.remove(pr_)
    else:
        narrow_rest()
    # ---- the product's own check
    ix = copper()
    seen = set()
    for x in segs:
        ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
        need_ = shortest(x)                                  # issue 228 round 4: min_seg_k x its width
        if ln < need_ - 0.5:
            problem("short", "%s %s: a segment of %.4f mm at %.4f wide (shortest allowed %.4f)" % (x.layer, x.net, ln / G, x.w / G, need_ / G), x.layer, x.a,
                    [x.ball] if x.role not in ("tie", "mesh", "link", "lattice") else [q for q in x.ball.split("#")[0].split("-") if q])
        for o in ix.near(_box(x.a, x.b, x.w + s + h2c + max(rpad, rvia))):
            if o[0] == "seg":
                y = o[1]
                if y.net == x.net or y.layer != x.layer or (id(y), id(x)) in seen:
                    continue
                seen.add((id(x), id(y)))
                gap = _seg_seg(x.a, x.b, y.a, y.b) - x.w / 2.0 - y.w / 2.0
                if gap < s - 0.5:
                    problem("clearance", "%s: tracks of %s (%s) and %s (%s) %.4f mm apart (clearance %.4f)" % (
                        x.layer, x.net, x.ball, y.net, y.ball, gap / G, s / G), x.layer, x.a, [q for q in (x.ball, y.ball) if "-" not in q])
            elif o[0] == "pad":
                if o[3] == x.net or x.layer != pad_layer:
                    continue
                gap = _pt_seg(o[1], x.a, x.b) - o[2] - x.w / 2.0
                if gap < s - 0.5:
                    problem("clearance", "%s: track of %s (%s) %.4f mm from the pad of %s (clearance %.4f)" % (
                        x.layer, x.net, x.ball, gap / G, o[4], s / G), x.layer, o[1], [x.ball] if "-" not in x.ball else [])
            elif o[0] == "plan_only":                            # issue 173: the item `plan` below
                continue
            else:
                if o[2] == x.net:
                    continue
                dist = _pt_seg(o[1], x.a, x.b) - x.w / 2.0
                if dist - rvia < s - 0.5:
                    problem("clearance", "%s: track of %s (%s) %.4f mm from the via of %s (%s) (clearance %.4f)" % (
                        x.layer, x.net, x.ball, (dist - rvia) / G, o[2], ", ".join(via_balls[o[1]]), s / G), x.layer, o[1],
                        [x.ball] if "-" not in x.ball else [])
                elif dist - rhole < h2c - 0.5:
                    problem("hole", "%s: track of %s (%s) %.4f mm from the hole of the via of %s (%s) (hole to copper %.4f)" % (
                        x.layer, x.net, x.ball, (dist - rhole) / G, o[2], ", ".join(via_balls[o[1]]), h2c / G), x.layer, o[1],
                        [x.ball] if "-" not in x.ball else [])
    # issue 76: the back-side capacitors (their stubs drawn, their pads and courtyards against the copper as drawn)
    cap_tracks, cap_rec = ([], None) if not D.get("capacitors") else _caps_drawn(B, D["capacitors"], segs, via_at, plan_via, problem)
    for t_ in cap_tracks:                                    # issue 228 round 4: a stub's piece shorter than min_seg_k x
        for i_, (a_, b_) in enumerate(zip(t_["pts"], t_["pts"][1:])):     # its width: the width it is long enough for
            ln_ = math.hypot(b_[0] - a_[0], b_[1] - a_[1])   # (0.01 mm steps), not below the narrow width; else `short`
            if ln_ < seg_k * t_["w"][i_] - 1e-6:
                fit_ = max(mm(wn), math.floor(ln_ / seg_k * 100 + 1e-9) / 100.0)
                if ln_ >= seg_k * fit_ - 1e-6 and fit_ < t_["w"][i_]:
                    t_["w"][i_] = fit_
                    fit_short[t_["ball"]] = fit_short.get(t_["ball"], 0) + 1
                else:
                    problem("short", "%s %s: a stub's segment of %.4f mm at %.4f wide (shortest allowed %.4f)" % (
                        t_["layer"], t_["net"], ln_, t_["w"][i_], seg_k * t_["w"][i_]), t_["layer"], (gi(a_[0]), gi(a_[1])), [])
    # issue 173: the plan-only balls' plan against the copper as drawn (finding `plan`, as the fan-out check's item of the
    # name on the board): a planned via nearer to a track or via than the rules allow (any layer: its pad the
    # clearance, its hole the hole to copper); a dog-bone, tie, mesh dog-bone or link on the pad layer nearer to a planned
    # pad-layer path or dog-bone (a track of the narrow width on its centre line) than the clearance. The leads are the
    # strips' business (the assignment counted them with the plan-only balls)
    if plan_via or plan_lines:
        pix2 = Index(cellsize)
        for q, (pos, g) in sorted(plan_via.items()):
            if q not in via_at:
                pix2.add(("via", pos, g), _box(pos, pos))
        for L_, g, pts_ in plan_lines:
            if L_ == pad_layer:
                for a_, b_ in zip(pts_, pts_[1:]):
                    pix2.add(("line", a_, b_, g), _box(a_, b_))
        said_ = set()
        fill_pos = {v["pos"] for v in via_at.values() if v.get("role") == "fill"} if fill_last else set()
        for x in segs:
            if fill_last and x.role == "fill":                # (issue 252: fill = "last" keeps no plan-only margin)
                continue
            for o in pix2.near(_box(x.a, x.b, x.w + s + via_keep)):
                if o[0] == "via":
                    dist = _pt_seg(o[1], x.a, x.b) - x.w / 2.0
                    if (dist - rvia < s - 0.5 or dist - rhole < h2c - 0.5) and (o[2], x.ball, x.layer) not in said_:
                        said_.add((o[2], x.ball, x.layer))
                        problem("plan", "%s: track of %s (%s) %.4f mm from the planned via of plan-only ball %s (its pad %.4f, its "
                                "hole %.4f: clearance %.4f, hole to copper %.4f)" % (
                                    x.layer, x.net, x.ball, (dist - rvia) / G, o[2], (dist - rvia) / G, (dist - rhole) / G, s / G, h2c / G),
                                x.layer, o[1], [q for q in [o[2]] + x.ball.split("#")[0].split("-") if q in B.balls])
                elif x.layer == pad_layer and x.role != "lead":
                    gap = _seg_seg(x.a, x.b, o[1], o[2]) - x.w / 2.0 - w / 2.0
                    if gap < s - 0.5 and (o[3], x.ball, "line") not in said_:
                        said_.add((o[3], x.ball, "line"))
                        problem("plan", "%s: %s of %s (%s) %.4f mm from the planned way of plan-only ball %s (clearance %.4f)" % (
                            x.layer, x.role, x.net, x.ball, gap / G, o[3], s / G), x.layer, x.a,
                            [q for q in [o[3]] + x.ball.split("#")[0].split("-") if q in B.balls])
        for pos, net in via_list:
            if pos in fill_pos:
                continue
            for o in pix2.near(_box(pos, pos, 2 * rvia + s + h2c)):
                if o[0] == "via":
                    dist = math.hypot(o[1][0] - pos[0], o[1][1] - pos[1]) - rvia
                    if dist - rvia < s - 0.5 or dist - rhole < h2c - 0.5:
                        problem("plan", "the via of %s (%s) %.4f mm from the planned via of plan-only ball %s" % (
                            net, ", ".join(via_balls[pos]), (dist - rvia) / G, o[2]), None, o[1], [o[2]])
    # issue 171 (#71): a pair unit at its pitch with pair_gap: every segment its two tracks run side by side at
    # pair_gap, on straight and 45 degree pieces alike. Side by side as DRC couples them (parallel, overlapping, nothing
    # else between: centre lines nearer than the pitch plus a track and a clearance): no gap below pair_gap anywhere,
    # and none above it where the two run together (within data.BEND_TOL pitches, issue 160's measure; farther apart
    # they are still on their way to each other)
    if B.draw.get("pair_gap") is not None or gap_of:
        for L in sorted(kept):
            for u in sorted(kept[L], key=lambda u_: sorted(_ball_key(B, q) for q in u_)):
                p, n = sorted(u, key=lambda q: _ball_key(B, q))
                gp_ = gap_of.get(p, gi(B.draw["pair_gap"]) if B.draw.get("pair_gap") is not None else None)     # issue 222
                if gp_ is None:
                    continue
                lp_ = lp_of.get(p, lane_pair)
                track_of = lambda q: [(x.a, x.b, x.w) for x in segs if x.role == "lead" and x.ball == q and x.layer == L]
                for perp, sa, sb in pair_coupled(track_of(p), track_of(n), lp_ + w + s):
                    g = perp - (sa[2] + sb[2]) / 2.0
                    if p in pw_of and (sa[2] < pw_of[p] or sb[2] < pw_of[p]) and g >= gp_ - PAIR_GAP_TOL:
                        continue                             # issue 222 (round 3): a narrowed stretch (listed): wider gap
                    if g < gp_ - PAIR_GAP_TOL or (
                            g > gp_ + PAIR_GAP_TOL and perp <= data.BEND_TOL * lp_):
                        deg = round(math.degrees(math.atan2(sa[1][1] - sa[0][1], sa[1][0] - sa[0][0]))) % 180
                        problem("pair_gap", "%s: pair %s (%s, %s): a gap of %.4f mm on a segment at %d degrees (pair_gap %.4f)" % (
                            L, B.pair_base.get(p, p), p, n, g / G, deg, gp_ / G), L, sa[0], [p, n])
    # issue 167 (#68): ties and dog-bones of one net that cross or meet at 90 degrees or less outside their pads and
    # vias (the leads' own corners are the angle item's)
    joins = [x for x in segs if x.role in ("tie", "mesh", "bone", "link", "lattice")]
    pad_of = collections.defaultdict(list)
    for name, b in B.balls.items():
        pad_of[b.net].append(ball_xy(b.c, b.r))
    via_of = collections.defaultdict(list)
    for v in via_at.values():
        via_of[v["net"]].append(v["pos"])
    # issue 179: the lattice crosses itself at the empty sites and positions (the official boards' stars), and turns
    # there by 90 degrees: a node of the lattice is no place for this item (DRC's track_angle still reports it)
    on_node = lambda net, lay, p: net in lattice_nets and lay == pad_layer and lattice_node(B, p, h)
    inside = lambda net, lay, p: any(math.hypot(p[0] - q[0], p[1] - q[1]) <= rpad for q in (pad_of[net] if lay == pad_layer else ())) \
        or any(math.hypot(p[0] - q[0], p[1] - q[1]) <= rvia for q in via_of[net]) or on_node(net, lay, p)
    for c in net_corners([(x.net, x.layer, x.a, x.b) for x in joins], 2, inside, cellsize):
        x, y = joins[c["segs"][0]], joins[c["segs"][1]]
        problem("corner", "%s %s: %s %s %s (%.0f degrees)" % (
            c["layer"], c["net"], x.ball, "crosses" if c["crossing"] else "meets, outside its pads and vias,", y.ball,
            c["angle"]), c["layer"], c["pos"], [q for z in (x, y) for q in z.ball.split("#")[0].split("-") if q in B.balls])
    # ---- track ends, in order along each side; pairs
    stubs = {}
    by_side = collections.defaultdict(list)
    for name, (L, side, end) in exits.items():
        by_side[L, side].append(name)
    last_w = {}
    for x in segs:
        if x.role == "lead" and x.b == exits[x.ball][2]:
            last_w[x.ball] = x.w
    for (L, side), names in by_side.items():
        key = {"N": lambda n: exits[n][2][0], "E": lambda n: exits[n][2][1], "S": lambda n: -exits[n][2][0], "W": lambda n: -exits[n][2][1]}[side]
        for k, name in enumerate(sorted(names, key=key)):
            b = B.balls[name]
            stubs[name] = {"net": b.net, "layer": L, "side": side, "pos": [mm(exits[name][2][0]), mm(exits[name][2][1])],
                           "width": mm(last_w.get(name, w)), "index": k, "of": len(names), "group": b.group,
                           "pair": B.pair_base.get(name), "kind": b.kind}
    pairs = []
    unit = {tuple(r["balls"]): r for r in D.get("pairs", [])}           # the assignment's pairs (issue 160)

    def lead_runs(q):
        """Issue 181: the runs of one width along ball q's lead, in order: [(width, where it starts)]."""
        out = []
        for x in segs:
            if x.role == "lead" and x.ball == q and (not out or out[-1][0] != x.w):
                out.append((x.w, x.a))
        return out
    for p, n in B.pairs:
        sp, sn = stubs.get(p), stubs.get(n)
        rec = {"pair": B.pair_base[p], "balls": [p, n], "layer": None, "side": None, "beside": None, "gap": None, "ok": False}
        if sp and sn:
            same = sp["layer"] == sn["layer"] and sp["side"] == sn["side"]
            rec.update(layer=[sp["layer"], sn["layer"]], side=[sp["side"], sn["side"]], ok=same,
                       beside=same and abs(sp["index"] - sn["index"]) == 1,
                       gap=round(math.hypot(sp["pos"][0] - sn["pos"][0], sp["pos"][1] - sn["pos"][1]), 4) if same else None)
            if not same:
                problem("pair", "pair %s (%s, %s): leaves on %s by %s and on %s by %s" % (rec["pair"], p, n, sp["layer"], sp["side"],
                                                                                       sn["layer"], sn["side"]), None, None, [p, n])
        # issue 181: the widths of each track from its pad or via to the track end, in order; a pair keeps one, a
        # change on either track is a finding (`steps`)
        runs_ = [lead_runs(q) for q in (p, n)]
        rec["widths"] = [[mm(x) for x, _ in r_] for r_ in runs_]
        for q, r_ in zip((p, n), runs_):
            if len(r_) > 1 and not (q in pair_narrow and {x for x, _ in r_} <= {w, pw_of.get(q)}):   # (222: narrowed, listed)
                problem("steps", "pair %s: the track of %s changes its width %d times (%s)" % (
                    rec["pair"], q, len(r_) - 1, " -> ".join("%g" % mm(x) for x, _ in r_)), leads[q][0], r_[1][1], [q])
        if (p, n) in unit:                                   # issue 160: the lone lengths as drawn, what lies between
            r = unit[p, n]
            rec["unit"], rec["why"] = r["unit"], r["why"]
            rec["between"] = sorted((q for q, st in stubs.items() if sp and sn and rec["ok"] and q not in (p, n) and st["layer"] == sp["layer"]
                                     and st["side"] == sp["side"] and min(sp["index"], sn["index"]) < st["index"] < max(sp["index"], sn["index"])),
                                    key=lambda q: _ball_key(B, q))
            rec["uncoupled"], rec["join"] = None, None
            f = pair_field.get(p)
            if pwid and r["unit"] and f:                     # issue 167: the width and gap it got in the field
                pw_, lp_ = pw_of.get(p, pwid), lp_of.get(p, lane_pair)
                rec["field"] = {"width": mm(pw_) if f["unit"] or one else mm(w), "gap": mm(lp_ - pw_) if f["unit"] else mm(s),
                                "back": not f["unit"], "back_mm": 0.0 if f["unit"] else f["mm"], "back_at": None if f["unit"] else f["at"]}
            if sp and sn and rec["ok"]:
                got = lone(leads[p][1], leads[n][1], data.BEND_TOL * lp_of.get(p, lane_pair))
                if got:
                    rec["uncoupled"] = [mm(got[0] + offset_at.get(p, 0)), mm(got[1] + offset_at.get(n, 0))]     # (222: from the centre)
                    rec["join"] = [mm(got[2][0]), mm(got[2][1])]
                    if p in (getattr(B, "pair_cls", None) or {}):     # issue 222: where the pitch is reached, from the
                        dx_, dy_ = SIDE_DIR[sp["side"]]               # field's edge (the outermost via sites' line),
                        edge_ = (B.ncol if dx_ else B.nrow) * h       # inside it > 0
                        rec["reach"] = mm(edge_ - (got[2][0] * dx_ + got[2][1] * dy_))
            if p in (getattr(B, "pair_cls", None) or {}):             # issue 222: the outer lead's start off its centre
                rec["offset"] = {q: mm(offset_at[q]) for q in (p, n) if q in offset_at}
                rec["narrowed"] = {q: mm(pair_narrow[q]) for q in (p, n) if pair_narrow.get(q)}     # round 3
        pairs.append(rec)
    # ---- the product
    tracks = []
    order = {"bone": 0, "lead": 1, "tie": 2, "mesh": 3, "link": 4, "lattice": 5, "join": 6, "fill": 7}     # issue 187: fill
    chains = collections.OrderedDict()
    for x in segs:                                           # (issue 252: a ball's more dog-bones each a track of its own)
        chains.setdefault((x.role, x.ball, x.layer) + ((bent_end.get(id(x), x.b),) if x.role == "bone" and D.get("more_vias") else ()), []).append(x)    # 264: a bent one ends on its via
    for (role, ball, L, *_), items in sorted(chains.items(), key=lambda kv: (order[kv[0][0]], _ball_key(B, kv[0][1]), kv[0][2])):
        pts, ws = [items[0].a], []
        for x in items:
            pts.append(x.b)
            ws.append(mm(x.w))
        tracks.append({"role": role, "ball": ball, "net": items[0].net, "layer": L, "pts": [[mm(p[0]), mm(p[1])] for p in pts], "w": ws})
    tracks += cap_tracks                                     # issue 76: role "cap", named by the capacitor
    extra_keys = {"mesh": mesh} if mesh_nets or lattice_nets else {}
    if cap_rec is not None:
        extra_keys["capacitors"] = cap_rec
    if fill_geo is not None:                                 # issue 187
        extra_keys["fill"] = fill_geo
    if bent is not None:                                     # issue 264
        extra_keys["bent"] = bent
    if SMALL_LINE and any(b.small for b in B.balls.values()):    # issue 265
        extra_keys["small_line"] = {
            "moved": [{"ball": n_, "layer": L_, "strips": k_, "max_mm": mm(d_)} for L_ in sorted(small_moved) for n_, k_, d_ in small_moved[L_]],
            "back": [{"ball": n_, "layer": L_, "why": t_} for L_ in sorted(small_back) for n_, t_ in small_back[L_]],
            "thin": small_thin(B, D, segs, ball_xy, site_xy, pad_layer, [(n_, t_) for L_ in sorted(small_back) for n_, t_ in small_back[L_]], ms_w)}
    if repaired:                                             # issue 228 round 4: the local repairs
        extra_keys["repair"] = repaired
    if fit_short:                                            # issue 228 round 4: pieces narrowed to their length
        extra_keys["fit_short"] = {n_: fit_short[n_] for n_ in sorted(fit_short, key=lambda n_: _ball_key(B, n_))}
    if power_geo is not None:                                # issue 196
        extra_keys["power"] = power_geo
    if pick:
        extra_keys["fill_pick"] = fill_pick
    if B.space:                                              # issue 161: how much of the leads fell back to the clearance
        extra_keys["spacing"] = spacing(segs, s, gi(B.space), cellsize, [-B.ncol * h, -B.nrow * h, B.ncol * h, B.nrow * h])
    if own_w:                                                # issue 279: the [[width]] balls as drawn
        extra_keys["widths"] = own_widths(B, D, segs, own_w, rect, problem)
    if wide or prefw:                                        # issue 173: where the leads are narrower than wanted
        extra_keys["narrow"] = narrow_stats(segs, leads, exits, prefw, wide, rect,     # issue 181: a pair at its one width
                                            in_pair if one else {n for n in pair_cut} if pwid else set(), pw if one else pwid)
        # issue 177: the width changes per layer and kind of track; the lanes moved
        extra_keys["steps"] = step_stats(tracks, lambda n: "pair" if B.pair_base.get(n) else "track" if B.balls[n].kind == "track" else "signal")
        mv = [(L, x) for L in sorted(lane_moved) for x in lane_moved[L]]
        extra_keys["lanes"] = {"strips": sum(x[0] for _, x in mv), "tracks": sum(x[1] for _, x in mv),
                               "max": mm(max((abs(x[2]) for _, x in mv), default=0)), "shift": mm(shift_max)}
    length = collections.Counter()
    for x in segs:
        if x.role == "lead":
            length["wide" if wide and x.w == wide else "narrow"] += math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) / G
    movers = [n for n, b in B.balls.items() if b.kind in ("signal", "track")]
    only = [n for n, b in B.balls.items() if b.kind == "via"]          # via-only balls: a via, no track end (issue 153)
    joined = {q for q in joins_drawn if D["balls"][q]["join"] in stubs}  # issue 178: out with its lead's track
    left = sorted([n for n in movers if n not in stubs and n not in joined] + [n for n in only if not D["balls"][n]["via"]], key=lambda n: _ball_key(B, n))
    if any(b.kind == "track" and b.unit for b in B.balls.values()):   # issue 178: the small supplies as drawn
        extra_keys["practice"] = {"small": small_practice(B, segs, stubs, small_exit, joined, h, D)}
    if B.small_first:                                        # issue 188: the small level's supplies as drawn
        extra_keys["practice"] = {"small_first": small_first_practice(B, segs, stubs, small_out, small_cut, joined, h, D,
                                                                      [(v["pos"], v["net"], v["balls"]) for v in via_at.values()]
                                                                      + [(p_, PLAN_NET, [g_]) for p_, g_ in held.values()],
                                                                      dict(s=s, rvia=rvia))}
        if widened is not None:                              # issue 188, fifth round: what widen_small changed
            extra_keys["practice"]["small_first"]["widened"] = {n: widened[n] for n in sorted(widened, key=lambda n: _ball_key(B, n))}
    by_layer = collections.Counter(v["layer"] for v in stubs.values())
    by_side_n = collections.Counter(v["side"] for v in stubs.values())
    kinds = collections.Counter(p["kind"] for p in problems)
    more = {}
    if product.extras(B):
        more = {"via_only": len(only), "via_only_drawn": sum(1 for n in only if D["balls"][n]["via"]), "plan_only": len(plan_only),
                "ties_chosen": len(chosen)}
    return dict(extra_keys, **{
        "centre": list(B.data_centre), "pitch": B.px, "cols": B.ncol, "rows": B.nrow, "pad_layer": pad_layer,
        "area": {"name": area[0], "rect": [mm(v) for v in rect]},
        "values": {"track": mm(wn), **({"track_min": mm(w)} if "track_min" in R else {}), "wide": mm(wide) if wide else None, "clearance": mm(s), "via": mm(2 * rvia), "hole": mm(2 * rhole),
                   "hole_clearance": mm(h2c), "bone": mm(bone), "tie": mm(tie) if tie else None, "stub": mm(stub), "min_seg": mm(min_seg), "min_seg_k": seg_k,
                   **({"pair_width": mm(pwid), "pair_pitch": mm(lane_pair)} if pwid else {})},
        "vias": [dict({"site": list(k), "pos": [mm(v["pos"][0]), mm(v["pos"][1])], "net": v["net"], "balls": v["balls"], "role": v["role"],
                       "size": mm(2 * rvia), "drill": mm(2 * rhole)}, **({"mesh": v["mesh"]} if v.get("mesh") else {}),
                      **({"fill": v["fill"]} if "fill" in v else {}))           # issue 187: the balls it joins
                 for k, v in sorted(via_at.items())],
        "tracks": tracks, "stubs": {n: stubs[n] for n in sorted(stubs, key=lambda n: _ball_key(B, n))},
        "pairs": pairs, "ties": {"drawn": ties_drawn, "skipped": ties_skipped}, "bones_narrowed": narrowed,
        "not_drawn": [{"ball": n, "net": B.balls[n].net, "why": why} for n, why in sorted(not_drawn.items(), key=lambda kv: _ball_key(B, kv[0]))],
        "left": left, "no_via": list(D.get("no_via", [])), "problems": problems,
        "totals": {"balls": len(B.balls), "movers": len(movers), "ends": len(stubs), "left": len(left),
                   "by_layer": {L: by_layer.get(L, 0) for L in B.layers}, "by_side": {sd: by_side_n.get(sd, 0) for sd in data.SIDES},
                   "vias": len(via_at), "vias_off_site": 0, "bones": len(bones), "ties": ties_drawn, "ties_skipped": len(ties_skipped),
                   "segments": len(segs), "lead_mm": {"narrow": round(length["narrow"], 3), "wide": round(length["wide"], 3)},
                   "pairs": len(pairs), "pairs_beside": sum(1 for p in pairs if p["beside"]),
                   "pairs_split": sum(1 for p in pairs if p["side"] and not p["ok"]),
                   "problems": {k: kinds[k] for k in sorted(kinds)}, **more,
                   **({"pairs_stepped": sum(1 for p in pairs if any(len(ws_) > 1 for ws_ in p["widths"]))} if pairs else {}),    # issue 181
                   **({"pairs_unit": sum(1 for p in pairs if p.get("unit")),
                       "pairs_together": sum(1 for p in pairs if p.get("uncoupled"))} if D.get("pairs") else {})}})


def small_practice(B, segs, stubs, small_exit, joined, h, D):
    """Issue 178: the [[track]] wide = "unit" nets as drawn, per net and in all ("all"): balls, out, wide (the
    assignment's), thin, joined; inside the ball field (the ball positions widened by half a pitch) the length of
    their tracks (leads and joins) per width and per layer, the share at their [[track]] width or wider ("at_width")
    and below it ("below"); the exit widths (each track end's) and how many got exit_width."""
    field = [-B.ncol * h, -B.nrow * h, B.ncol * h, B.nrow * h]
    nets = sorted({b.net for b in B.balls.values() if b.kind == "track" and b.unit})
    per = {}
    tot = {"balls": 0, "out": 0, "wide": 0, "thin": 0, "joined": 0, "field_mm": 0.0, "at_width_mm": 0.0, "widths": collections.Counter(),
           "layers": collections.Counter(), "exit": [], "exit_full": 0}
    for net in nets:
        mine = [n for n, b in B.balls.items() if b.kind == "track" and b.unit and b.net == net]
        W0 = gi(B.balls[mine[0]].width)
        r = {"balls": len(mine), "out": sum(1 for n in mine if n in stubs or n in joined),
             "wide": sum(1 for n in mine if D["balls"][n].get("wide") and n in stubs),
             "thin": sum(1 for n in mine if n in stubs and not D["balls"][n].get("wide")), "joined": sum(1 for n in mine if n in joined)}
        widths, layers, fmm, at = collections.Counter(), collections.Counter(), 0.0, 0.0
        for x in segs:
            if x.role not in ("lead", "join") or x.ball not in mine:
                continue
            part = _clip(x.a, x.b, field)
            if not part:
                continue
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) * (part[1] - part[0]) / G
            widths["%g" % mm(x.w)] += ln
            layers[x.layer] += ln
            fmm += ln
            at += ln if x.w >= W0 else 0.0
        ex = [stubs[n]["width"] for n in sorted(mine, key=lambda n: _ball_key(B, n)) if n in stubs]
        full = sum(1 for n in mine if (small_exit.get(n) or {}).get("got") == (small_exit.get(n) or {}).get("want") and small_exit.get(n, {}).get("got"))
        r.update(width=mm(W0), field_mm=round(fmm, 3), at_width=round(at / fmm, 4) if fmm else None,
                 below=round(1 - at / fmm, 4) if fmm else None, widths={k: round(v, 3) for k, v in sorted(widths.items(), key=lambda kv: float(kv[0]))},
                 layers={k: round(v, 3) for k, v in sorted(layers.items())}, exit=ex,
                 exit_width=mm(gi(B.balls[mine[0]].exit_w)) if B.balls[mine[0]].exit_w else None, exit_full=full)
        per[net] = r
        for k in ("balls", "out", "wide", "thin", "joined", "exit_full"):
            tot[k] += r[k]
        tot["field_mm"] += fmm
        tot["at_width_mm"] += at
        tot["widths"].update(widths)
        tot["layers"].update(layers)
        tot["exit"] += ex
    e = sorted(tot["exit"])
    allr = {k: tot[k] for k in ("balls", "out", "wide", "thin", "joined", "exit_full")}
    allr.update(field_mm=round(tot["field_mm"], 3), at_width=round(tot["at_width_mm"] / tot["field_mm"], 4) if tot["field_mm"] else None,
                below=round(1 - tot["at_width_mm"] / tot["field_mm"], 4) if tot["field_mm"] else None,
                widths={k: round(v, 3) for k, v in sorted(tot["widths"].items(), key=lambda kv: float(kv[0]))},
                layers={k: round(v, 3) for k, v in sorted(tot["layers"].items())},
                exit_median=(e[len(e) // 2] if len(e) % 2 else round((e[len(e) // 2 - 1] + e[len(e) // 2]) / 2.0, 4)) if e else None)
    return {"nets": per, "all": allr}


def width_class(x):
    """Issue 188: the class of a width (mm) as the official boards were measured: "<0.12", "0.12-0.2", "0.2-0.3",
    "0.3-0.5", ">0.5" (each from its lower bound on; 0.5 itself in 0.3-0.5)."""
    lo = data.SHARE_CLASSES
    if x < lo[0] - 1e-6:
        return "<0.12"
    if x < lo[1] - 1e-6:
        return "0.12-0.2"
    if x < lo[2] - 1e-6:
        return "0.2-0.3"
    if x <= lo[3] + 1e-6:
        return "0.3-0.5"
    return ">0.5"


CLASSES = ("<0.12", "0.12-0.2", "0.2-0.3", "0.3-0.5", ">0.5")


def small_first_practice(B, segs, stubs, exits_, cuts, joined, h, D, vias=(), K=None):
    """Issue 188: the small level's supplies as drawn. Per ball (one line in the report): its class width, layer, the
    thin start (its width, how long from the via), where it turns to its class width (the point, the lattice node and
    how many pitches inside the ball field's edge), the exit widening (width, pitches inside the edge), the width where
    it crosses the field's edge, the track end's width; joined balls name their lead. In all: inside the ball field (the
    ball positions widened by half a pitch) the length of their tracks per width class (CLASSES) and its share, the share
    at 0.2 or wider, the balls at their class width (a piece at that width before any exit widening, or wide from the
    via), the tracks at least 0.4 wide where they cross the field's edge ("edge04")."""
    field = [-B.ncol * h, -B.nrow * h, B.ncol * h, B.nrow * h]
    mine = sorted((n for n, b in B.balls.items() if b.small), key=lambda n: _ball_key(B, n))
    classes, per, at_class, edge04, n_out = collections.Counter(), {}, 0, 0, 0
    pitch = 2 * h

    def inside(p, side):                                     # how far inside the field's edge, along the way out (grid)
        dx, dy = SIDE_DIR[side]
        return (B.ncol if dx else B.nrow) * h - (p[0] * dx + p[1] * dy)
    for n in mine:
        b = B.balls[n]
        if n in joined:
            per[n] = {"joined": D["balls"][n]["join"], "kind": D["balls"][n].get("join_kind", "via")}
            n_out += 1
            continue
        if n not in stubs:
            continue
        n_out += 1
        W = gi(b.width)
        items = [x for x in segs if x.ball == n and x.role in ("lead", "join")]
        lead = [x for x in items if x.role == "lead"]
        side = stubs[n]["side"]
        cls, fmm, class_mm, by_w = collections.Counter(), 0.0, 0.0, collections.Counter()
        for x in items:
            part = _clip(x.a, x.b, field)
            if not part:
                continue
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) * (part[1] - part[0]) / G
            cls[width_class(mm(x.w))] += ln
            by_w[mm(x.w)] += ln
            fmm += ln
            if x.w == W:
                class_mm += ln
        classes.update(cls)
        tw, cut = cuts.get(n, (None, None))
        thin_mm = sum(math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) for x in lead if x.w < W) / G
        up = next((x.a for x in lead if x.w >= W), None)
        ex = exits_.get(n) or {}
        at_edge = None
        for x in lead:
            if inside(x.a, side) >= 0 > inside(x.b, side) or inside(x.a, side) > 0 >= inside(x.b, side):
                at_edge = mm(x.w)
                break
        if at_edge is not None and at_edge >= 0.4 - 1e-6:
            edge04 += 1
        ok = up is not None and (class_mm > 0 or not thin_mm)
        at_class += ok
        held = set()                                         # fourth round: what holds its pieces below the class width
        for x in lead:
            if x.w >= W or not K:
                continue
            for pos, net, names in vias:
                if net != b.net and _pt_seg(pos, x.a, x.b) < W / 2.0 + K["s"] + K["rvia"]:
                    held.add("via " + ",".join(names))
            for y in segs:
                if y.net != b.net and y.layer == x.layer and y.role in ("lead", "join") and \
                        _seg_seg(x.a, x.b, y.a, y.b) < W / 2.0 + y.w / 2.0 + K["s"]:
                    held.add("track " + y.ball)
        per[n] = {"net": b.net, "layer": stubs[n]["layer"], "class": b.width, "must": b.must, "held_by": sorted(held),
                  "thin": {"width": mm(min(x.w for x in lead)) if thin_mm else None,
                                                                                    "mm": round(thin_mm, 3)},
                  "up": None if up is None else {"pos": [mm(up[0]), mm(up[1])], "node": [int(round((up[0] / h + B.ncol - 1) / 2)), int(round((up[1] / h + B.nrow - 1) / 2))],
                                                 "inside": round(inside(up, side) / pitch, 2)},
                  "exit": {"width": mm(ex["got"]) if ex.get("got") else None, "inside": round(ex["inside"] / pitch, 2) if ex.get("got") else None},
                  "edge": at_edge, "end": stubs[n]["width"], "at_class": ok, "field_mm": round(fmm, 3),
                  "classes": {k: round(v, 3) for k, v in sorted(cls.items(), key=lambda kv: CLASSES.index(kv[0]))}}
        if any(x.must for x in B.balls.values()):            # fifth round: in the field, mm per width
            per[n]["widths"] = {"%g" % k: round(v, 3) for k, v in sorted(by_w.items())}
    tot = sum(classes.values())
    share = {k: round(classes.get(k, 0.0) / tot, 4) if tot else None for k in CLASSES}
    return {"balls": per, "all": {"balls": len(mine), "out": n_out, "tracks": sum(1 for r in per.values() if "joined" not in r),
                                  "field_mm": round(tot, 3), "mm": {k: round(classes.get(k, 0.0), 3) for k in CLASSES}, "share": share,
                                  "at_02": round(sum(classes.get(k, 0.0) for k in CLASSES[2:]) / tot, 4) if tot else None,
                                  "at_class": at_class, "edge04": edge04}}


def widen_small(tracks, segs, vias, pads, pad_layer, K):
    """Issue 188, fifth round: a post-pass over copper already drawn. tracks: [(ball, steps)] in the order they are
    taken, steps its widths on the grid (its `thin` widths and its class width); every "lead" segment of the ball
    narrower than its class width is set to the widest step that is clear of the other nets' copper as it stands
    (tracks at their width, a ball taken earlier at its new width; vias: their pad the clearance, their hole the hole
    to copper; pads on the pad layer the clearance; two small supplies `gap`), never below its present width. A
    segment at least twice K["min_len"] long is cut where that widest step changes, no piece shorter than min_len (a
    short piece takes its narrower neighbour's width, a short narrow one grows into the next piece). vias: [(pos, net)]
    (a plan-only ball's planned via with PLAN_NET); pads: [(pos, radius, net, name)]; K: s, rvia, rhole, h2c, min_len,
    cell, gap(ball, ball) the clearance between two leads (grid units), skip: layers left as they are, joins: a
    joiner's "join" segment (its track to its lead's via) widened like a lead (issue 211 round 4, small_first = "lanes").
    Issue 265: the clearances with the width step's margins (another track WIDE_GAP beyond the gap, a via or pad 0.1 um;
    0.2 um before, so that two small supplies exactly `beside` apart stayed 0.18); K["grid"] (grid units): a segment it
    leaves at one width throughout takes the widest width on that grid up to its class width (steps[-1]) that is clear
    over all of it and that it is long enough for (VDDA0V9_PMU's first piece on the RK3568 core board: 0.18 -> 0.35),
    where K["grid_ok"](segment) says so (the step the small level laid at its class width: the level's thin steps stay).
    -> (segs with the cut pieces in place, {ball: [[old width, new width, mm], ...]} its pieces that changed)."""
    s, rvia, rhole, h2c, min_len = K["s"], K["rvia"], K["rhole"], K["h2c"], K["min_len"]
    via_need = max(rvia + s, rhole + h2c)
    ix = Index(K["cell"])
    for x in segs:
        ix.add(("seg", x), _box(x.a, x.b))
    for pos, net in vias:
        ix.add(("via", pos, net), _box(pos, pos))
    for pd in pads:
        ix.add(("pad",) + tuple(pd), _box(pd[0], pd[0]))
    reach = max([via_need] + [pd[1] + s for pd in pads] + [x.w / 2.0 + max(s, K["gap"](x.ball, x.ball)) for x in segs]) + 4
    dead, put, rec = set(), {}, {}
    roles = ("lead", "join") if K.get("joins") else ("lead",)    # issue 211 round 4: a joiner's track to its lead's via
    for ball, steps in tracks:
        for x in [x for x in segs if x.role in roles and x.ball == ball]:
            top = steps[-1]
            if x.w >= top or x.layer in K.get("skip", ()):
                continue
            cands = [c for c in steps if c > x.w]
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
            if not cands or ln == 0:
                continue
            ivs = {}
            for c in cands:
                got = []
                for o in ix.near(_box(x.a, x.b, c / 2.0 + reach)):
                    if o[0] == "seg":
                        y = o[1]
                        if id(y) in dead or y.net == x.net or y.layer != x.layer:
                            continue
                        iv = _near_seg(x.a, x.b, y.a, y.b, c / 2.0 + y.w / 2.0 + K["gap"](x.ball, y.ball) + (WIDE_GAP if SMALL_LINE else 2))
                    elif o[0] == "via":
                        if o[2] == x.net:
                            continue
                        iv = _near_circle(x.a, x.b, o[1], c / 2.0 + via_need + 1)
                    else:
                        if x.layer != pad_layer or o[3] == x.net:
                            continue
                        iv = _near_circle(x.a, x.b, o[1], c / 2.0 + o[2] + s + (1 if SMALL_LINE else 2))
                    if iv:
                        got.append(iv)
                ivs[c] = got
            cuts = sorted({0.0, 1.0} | {min(1.0, max(0.0, t)) for iv_ in ivs.values() for iv in iv_ for t in iv})
            pieces = []                                      # [t0, t1, width]: the widest step clear over the piece
            for t0, t1 in zip(cuts, cuts[1:]):
                if t1 <= t0:
                    continue
                m = (t0 + t1) / 2.0
                best = max([c for c in cands if not any(lo < m < hi for lo, hi in ivs[c])] or [x.w])
                if pieces and pieces[-1][2] == best:
                    pieces[-1][1] = t1
                else:
                    pieces.append([t0, t1, best])
            if ln < 2 * min_len:
                pieces = [[0.0, 1.0, min(p[2] for p in pieces)]]
            short = lambda p: (p[1] - p[0]) * ln < max(min_len, K["ms"](p[2]) if "ms" in K else 0) - 0.5     # 228: x its width
            for _round in range(4 * len(pieces) + 4):
                bad = [i for i, p in enumerate(pieces) if short(p)]
                if not bad or len(pieces) == 1:
                    break
                i = min(bad, key=lambda i: (pieces[i][1] - pieces[i][0], i))
                nb = [j for j in (i - 1, i + 1) if 0 <= j < len(pieces)]
                lower = [j for j in nb if pieces[j][2] < pieces[i][2]]
                if lower:                                    # a short wide piece: its narrower neighbour's width
                    j = max(lower, key=lambda j: (pieces[j][2], -j))
                    lo, hi = min(i, j), max(i, j)
                    pieces[lo:hi + 1] = [[pieces[lo][0], pieces[hi][1], pieces[j][2]]]
                else:                                        # a short narrow piece grows into the next one
                    j = i + 1 if i + 1 < len(pieces) else i - 1
                    more = min_len / ln - (pieces[i][1] - pieces[i][0])
                    if (pieces[j][1] - pieces[j][0]) - more < min_len / ln:
                        lo, hi = min(i, j), max(i, j)
                        pieces[lo:hi + 1] = [[pieces[lo][0], pieces[hi][1], pieces[i][2]]]
                    elif j > i:
                        pieces[i][1] = pieces[j][0] = pieces[i][1] + more
                    else:
                        pieces[i][0] = pieces[j][1] = pieces[i][0] - more
                merged = []
                for p in pieces:
                    if merged and merged[-1][2] == p[2]:
                        merged[-1][1] = p[1]
                    else:
                        merged.append(p)
                pieces = merged
            if len(pieces) == 1 and K.get("grid") and K.get("grid_ok", lambda x_: True)(x):
                # issue 265: a segment at one width throughout: wider on a 0.01 mm grid up to the class width where that
                # is clear over all of it and it is long enough (the steps alone left it at the widest `thin`)
                g_ = K["grid"]
                for c in range(steps[-1] - g_, pieces[0][2], -g_):
                    c = c // g_ * g_
                    if c <= pieces[0][2] or ln < K["ms"](c) - 0.5:
                        continue
                    if _widen_clear(x, c, ix, dead, K, via_need, pad_layer, reach):
                        pieces[0][2] = c
                        break
            if len(pieces) == 1 and pieces[0][2] == x.w:
                continue
            steps_ = max(abs(x.b[0] - x.a[0]), abs(x.b[1] - x.a[1]))
            at = lambda t: (x.a[0] + (x.b[0] - x.a[0]) * int(round(t * steps_)) // steps_,
                            x.a[1] + (x.b[1] - x.a[1]) * int(round(t * steps_)) // steps_)
            new = []
            for t0, t1, wd in pieces:
                pa, pb = at(t0), at(t1)
                if pa != pb:
                    new.append(Seg(x.net, x.layer, pa, pb, wd, x.role, ball))
            if not new:
                continue
            dead.add(id(x))
            put[id(x)] = new
            for y in new:
                ix.add(("seg", y), _box(y.a, y.b))
                if y.w != x.w:
                    rec.setdefault(ball, []).append([mm(x.w), mm(y.w), round(math.hypot(y.b[0] - y.a[0], y.b[1] - y.a[1]) / G, 3)])
    out = []
    for x in segs:
        out.extend(put.get(id(x), [x]))
    return out, rec


def _laid_wide(B, D, x, ball_xy, site_xy, pad_layer):
    """Issue 265: segment x of a small supply lies (its middle nearest) on a step of its path that the small level laid at
    its class width (fan_assign.json small.fixed and small.wide)."""
    d = D["balls"].get(x.ball) or {}
    sm = d.get("small") or {}
    nodes = d.get("nodes") or []
    if not sm.get("fixed") or not sm.get("wide") or len(nodes) < 2 or d.get("layer") != x.layer:
        return False
    xy = [site_xy(*q) if x.layer == pad_layer else ball_xy(*q) for q in nodes]
    m = ((x.a[0] + x.b[0]) / 2.0, (x.a[1] + x.b[1]) / 2.0)
    j = min(range(len(nodes) - 1), key=lambda j_: _pt_seg(m, xy[j_], xy[j_ + 1]))
    return j < len(sm["wide"]) and bool(sm["wide"][j])


def _widen_clear(x, c, ix, dead, K, via_need, pad_layer, reach):
    """Issue 265: segment x clear at width c over all of its length, by widen_small's rules."""
    for o in ix.near(_box(x.a, x.b, c / 2.0 + reach)):
        if o[0] == "seg":
            y = o[1]
            if id(y) in dead or y.net == x.net or y.layer != x.layer:
                continue
            if _near_seg(x.a, x.b, y.a, y.b, c / 2.0 + y.w / 2.0 + K["gap"](x.ball, y.ball) + WIDE_GAP):
                return False
        elif o[0] == "via":
            if o[2] != x.net and _near_circle(x.a, x.b, o[1], c / 2.0 + via_need + 1):
                return False
        elif x.layer == pad_layer and o[3] != x.net and _near_circle(x.a, x.b, o[1], c / 2.0 + o[2] + K["s"] + 1):
            return False
    return True


def small_first_lines(S):
    """Issue 188: the report's lines of small_first_practice."""
    A = S["all"]
    pc = lambda v: "-" if v is None else "%.1f%%" % (100 * v)
    out = ["小电源（小电源一级）：%d 球，出去 %d（%d 条线）；球区内 %.3f mm，各宽度档 %s；0.2 及以上 %s；按档宽走的 %d 条；"
           "到球区边至少 0.4 的 %d 条" % (A["balls"], A["out"], A["tracks"], A["field_mm"],
                                    "，".join("%s %s" % (k, pc(v)) for k, v in A["share"].items()), pc(A["at_02"]), A["at_class"], A["edge04"])]
    for n, r in S["balls"].items():
        if "joined" in r:
            out.append("  %s：并到 %s（%s）" % (n, r["joined"], "同一过孔" if r["kind"] == "ball" else "线到它的过孔"))
            continue
        out.append("  %s %s %s：档宽 %g%s；细起始段 %s；%s；出口 %s；球区边 %s，线头 %s%s" % (
            n, r["net"], r["layer"], r["class"], "（必保）" if r.get("must") else "",
            "%g 宽 %.2f mm" % (r["thin"]["width"], r["thin"]["mm"]) if r["thin"]["width"] else "无",
            "在 %s（格 %s，离边 %.1f 个球距）升到档宽" % (r["up"]["pos"], r["up"]["node"], r["up"]["inside"]) if r["up"] else "没升到档宽",
            "%g（离边 %.1f 个球距起）" % (r["exit"]["width"], r["exit"]["inside"]) if r["exit"]["width"] else "不放宽",
            r["edge"] if r["edge"] is not None else "-", r["end"], "；细段旁：" + "、".join(r["held_by"]) if r.get("held_by") else ""))
    return out


def _exits(B, leads, exits, gate_at, segs, vias, pads, K):
    """Issue 178: the exit of each [[track]] wide = "unit" ball with exit_width: from where its track has passed the
    outermost row of via sites (the via's keep and half the width beyond the point where it crosses that row) to its
    end, exit_width where that piece is clear of the other nets' copper on its layer (tracks at [geometry] space, vias
    and pads at the rules), else 0.05 mm less at a time down to the width it has there (no change). Only where the
    track is already at its [[track]] width there (after its one change from narrow, issue 177), so its widths change
    twice at most and the second time here. Changes segs in place (the last lead segment cut, the piece outward of the
    cut at the exit width). -> {ball: {"want", "got", "at": cut point}} in grid units (got None: no change)."""
    out = {}
    names = sorted((n for n in leads if B.balls[n].kind == "track" and B.balls[n].exit_w and n in gate_at and not B.balls[n].small),
                   key=lambda n: (B.balls[n].r, B.balls[n].c))      # issue 188: the small level's: _small_exits
    if not names:
        return out
    G_ = lambda v: int(round(float(v) * G))
    ix = Index(K["cell"])
    for x in segs:
        ix.add(("seg", x), _box(x.a, x.b))
    for pos, net in vias:
        ix.add(("via", pos, net), _box(pos, pos))
    for pd in pads:
        ix.add(("pad", pd[0], pd[1], pd[2]), _box(pd[0], pd[0]))

    def clear(L, net, a, b, X):
        for o in ix.near(_box(a, b, X + K["spc"] + K["via_keep"] + max(K["rvia"], 1) + 4 * K["s"])):
            if o[0] == "seg":
                y = o[1]
                if y.net == net or y.layer != L:
                    continue
                if _seg_seg(a, b, y.a, y.b) - X / 2.0 - y.w / 2.0 < K["spc"] - 0.5:
                    return False
            elif o[0] == "via":
                if o[2] == net:
                    continue
                d = _pt_seg(o[1], a, b) - X / 2.0
                if d - K["rvia"] < K["s"] - 0.5 or d - K["rhole"] < K["h2c"] - 0.5:
                    return False
            elif L == K["pad_layer"] and o[3] != net:
                if _pt_seg(o[1], a, b) - o[2] - X / 2.0 < K["s"] - 0.5:
                    return False
        return True
    for n in names:
        b = B.balls[n]
        L, side, end = exits[n]
        gate = gate_at[n]
        dx, dy = SIDE_DIR[side]
        W0 = G_(b.width)
        mine = [x for x in segs if x.role == "lead" and x.ball == n]
        last = mine[-1] if mine else None
        rec = {"want": G_(b.exit_w), "got": None, "at": None}
        out[n] = rec
        if last is None or last.b != end or last.w < W0:
            continue
        along = lambda p: (p[0] - last.a[0]) * dx + (p[1] - last.a[1]) * dy
        if (last.b[0] - last.a[0]) * dy != (last.b[1] - last.a[1]) * dx:
            continue                                         # not straight out (it always is beyond the field)
        X = G_(b.exit_w)
        while X > W0:
            d = K["via_keep"] + (X + 1) // 2
            start = (gate[0] + dx * d, gate[1] + dy * d)
            if along(start) < 0:
                start = last.a                               # the last piece starts beyond that point already
            elif 0 < along(start) < K["ms"](last.w):              # issue 228 round 4: min_seg_k x each piece's width
                start = (last.a[0] + dx * K["ms"](last.w), last.a[1] + dy * K["ms"](last.w))
            if math.hypot(end[0] - start[0], end[1] - start[1]) >= K["ms"](X) and clear(L, b.net, start, end, X):
                if start != last.a:
                    last.b = start
                    segs.append(Seg(b.net, L, start, end, X, "lead", n))
                    ix.add(("seg", segs[-1]), _box(start, end))
                else:
                    last.w = X
                rec.update(got=X, at=start)
                break
            X -= G_(data.EXIT_STEP)
    return out


EXIT_SAMPLE = 0.05      # issue 188: mm, the points tried along a small supply's track for where its exit widening starts


def _small_exits(B, leads, exits, segs, vias, pads, K):
    """Issue 188: the exit of each small supply of the small level with exit_width: from the first point within its
    entry's exit_from pitches of the ball field's edge (and not before it is at its class width) from which the rest of
    its track at exit_width is clear of the other nets' copper on its layer (tracks at the clearance, vias and pads at
    the rules), the rest at exit_width; else 0.05 mm less at a time, down to above its class width (none: no change).
    So its width changes twice at most, the second time wider, near the edge. Points every EXIT_SAMPLE mm and at the
    corners; the pieces at least the shortest segment. Changes segs in place (the piece cut, the rest widened).
    -> {ball: {"want", "got", "at": the point (grid), "inside": how far inside the edge it starts (grid)}}."""
    out = {}
    names = sorted((n for n in leads if B.balls[n].small and B.balls[n].exit_w), key=lambda n: (B.balls[n].r, B.balls[n].c))
    if not names:
        return out
    G_ = lambda v: int(round(float(v) * G))
    ix = Index(K["cell"])
    for x in segs:
        ix.add(("seg", x), _box(x.a, x.b))
    for pos, net in vias:
        ix.add(("via", pos, net), _box(pos, pos))
    for pd in pads:
        ix.add(("pad", pd[0], pd[1], pd[2]), _box(pd[0], pd[0]))

    def clear(L, net, a, b, X, me):
        for o in ix.near(_box(a, b, X + K["s"] + K["via_keep"] + max(K["rvia"], 1) + 4 * K["s"])):
            if o[0] == "seg":
                y = o[1]
                if y.net == net or y.layer != L or y in me:
                    continue
                gap = K["s"] if not (B.balls.get(y.ball) and B.balls[y.ball].small) else K["beside"](y.ball)
                if _seg_seg(a, b, y.a, y.b) - X / 2.0 - y.w / 2.0 < gap - 0.5:
                    return False
            elif o[0] == "via":
                if o[2] == net:
                    continue
                d = _pt_seg(o[1], a, b) - X / 2.0
                if d - K["rvia"] < K["s"] - 0.5 or d - K["rhole"] < K["h2c"] - 0.5:
                    return False
            elif L == K["pad_layer"] and o[3] != net:
                if _pt_seg(o[1], a, b) - o[2] - X / 2.0 < K["s"] - 0.5:
                    return False
        return True
    step = G_(EXIT_SAMPLE)
    for n in names:
        b = B.balls[n]
        L, side, end = exits[n]
        dx, dy = SIDE_DIR[side]
        edge = (B.ncol if dx else B.nrow) * K["h"]               # the ball field's edge on that side, along the way out
        zone = edge - G_(b.exit_from * B.px)
        W0, want = G_(b.width), G_(b.exit_w)
        mine = [x for x in segs if x.role == "lead" and x.ball == n]
        rec = {"want": want, "got": None, "at": None, "inside": None}
        out[n] = rec
        if not mine or mine[-1].b != end:
            continue
        own = list(mine)
        first = next((i for i, x in enumerate(mine) if x.w >= W0), None)
        if first is None:
            continue
        X = want
        while X > W0:
            ok_after = [False] * len(mine)                       # every segment after i clear at X
            ok = True
            for i in range(len(mine) - 1, -1, -1):
                ok_after[i] = ok
                ok = ok and clear(L, b.net, mine[i].a, mine[i].b, X, own)
            got = None
            for i in range(first, len(mine)):
                x = mine[i]
                if not ok_after[i]:
                    continue
                st = max(abs(x.b[0] - x.a[0]), abs(x.b[1] - x.a[1]))
                ks = sorted(set(range(0, st, step)) | {0})
                for k in ks:
                    p = (x.a[0] + (x.b[0] - x.a[0]) * k // st, x.a[1] + (x.b[1] - x.a[1]) * k // st)
                    if p[0] * dx + p[1] * dy < zone:
                        continue
                    if k and (math.hypot(p[0] - x.a[0], p[1] - x.a[1]) < K["ms"](x.w) or math.hypot(x.b[0] - p[0], x.b[1] - p[1]) < K["ms"](X)):
                        continue
                    if clear(L, b.net, p, x.b, X, own):
                        got = (i, p)
                        break
                if got:
                    break
            if got:
                i, p = got
                x = mine[i]
                if p != x.a:
                    new = Seg(b.net, L, p, x.b, X, "lead", n)
                    x.b = p
                    segs.insert(segs.index(x) + 1, new)
                    ix.add(("seg", new), _box(new.a, new.b))
                else:
                    x.w = X
                for y in mine[i + 1:]:
                    y.w = X
                rec.update(got=X, at=p, inside=edge - (p[0] * dx + p[1] * dy))
                break
            X -= G_(data.EXIT_STEP)
    return out


def _caps_drawn(B, K, segs, via_at, plan_via, problem):
    """Issue 76: the capacitors the assignment placed (fan_assign.json "capacitors"): their stubs as tracks (role "cap",
    named "cap:<reference>", never a ball's name, on its layer) and the record the draw step places the parts by ("placed": ref,
    lib, pos (the footprint's origin, BGA-centre mm), theta, side, layer, pads); finding `caps` for a pad or stub nearer
    than the clearance to another net's track on that layer or to another net's via (its pad the clearance, its hole the
    hole to copper; a plan-only ball's planned via too), another net's track on that layer through a courtyard, a pad
    without its via at its site, two courtyards that overlap."""
    from Tools.KiCadDesignTools.planning.fanout import caps, outline
    R = B.rules
    clr, rvia, rhole, h2c = R["clearance"], R["via"] / 2, R["hole"] / 2, R["hole_clearance"]
    L = K["layer"]
    on_layer = [(mm(x.a[0]), mm(x.a[1]), mm(x.b[0]), mm(x.b[1]), mm(x.w), x.net, x.ball) for x in segs if x.layer == L]
    vias = [((mm(v["pos"][0]), mm(v["pos"][1])), v["net"], ", ".join(v["balls"])) for v in via_at.values()]
    vias += [((mm(pos[0]), mm(pos[1])), None, "plan-only ball %s" % g) for k, (pos, g) in sorted(plan_via.items()) if k not in via_at]
    tracks, placed = [], []
    say = lambda text, pos: problem("caps", text, L, (gi(pos[0]), gi(pos[1])), [])
    pcs = outline.of_records(K.get("pad_blocks", []))         # issue 223: one polygon per piece (an older product merged)
    for pb in K.get("pad_blocks", []):                       # issue 196 part 2: no other net's track through a pad block
        for x0, y0, x1, y1, w_, net, ball in on_layer:
            if net != pb["net"] and any(outline.seg_dist(pc, (x0, y0), (x1, y1)) < w_ / 2 - 1e-6 for pc in pcs[pb["net"]]):
                problem("pad_block", "%s's track (%s) on %s runs into the pad block of %s" % (ball, net, L, pb["net"]), L,
                        (gi(x0), gi(y0)), [])
    for r in K["placed"]:
        court = [tuple(p) for p in r["court"]]
        pads = []
        for k in ("rail_pad", "gnd_pad"):
            p = r[k]
            box = product.cap_box(p["box"])
            pads.append({"num": p["num"], "net": p["net"], "centre": p["box"]["centre"]})
            for pb in K.get("pad_blocks", []):               # issue 196 follow-up: no pad of another net in a pad block
                if pb["net"] != p["net"] and not pb.get("yield"):    # (issue 216: a yielding one is cut back instead)
                    d_ = min(outline.poly_dist(box.corners(), pc) for pc in pcs[pb["net"]])
                    if d_ < clr - 1e-6:
                        problem("pad_block", "%s pad %s (%s) %.3f mm from the pad block of %s (clearance %g)" % (
                            r["ref"], p["num"], p["net"], d_, pb["net"], clr), L, (gi(box.c[0]), gi(box.c[1])), [])
            if p.get("kind") == "block":                     # issue 196 part 2: on its pad block (the product checks it)
                pass
            elif tuple(p["site"]) not in via_at or via_at[tuple(p["site"])]["net"] != p["net"]:
                say("%s pad %s (%s): no via of its net at %s" % (r["ref"], p["num"], p["net"], p["site"]), p["box"]["centre"])
            path = [tuple(q) for q in p["path"]] if p["path"] else []
            for pb in K.get("pad_blocks", []) if path else []:     # issue 213: its stub off another net's pad block
                if pb["net"] != p["net"] and not pb.get("yield"):
                    d_ = min(outline.seg_dist(pc, a, b) for pc in pcs[pb["net"]]
                             for a, b in zip(path, path[1:])) - r["width"] / 2
                    if d_ < clr - 1e-6:
                        problem("pad_block", "%s pad %s (%s): its stub %.3f mm from the pad block of %s (clearance %g)" % (
                            r["ref"], p["num"], p["net"], d_, pb["net"], clr), L, (gi(path[0][0]), gi(path[0][1])), [])
            if path:
                tracks.append({"role": "cap", "ball": "cap:" + r["ref"], "net": p["net"], "layer": L, "pts": [list(q) for q in path],
                               "w": [r["width"]] * (len(path) - 1)})
            for x0, y0, x1, y1, w_, net, ball in on_layer:
                if net == p["net"]:
                    continue
                if box.seg_dist((x0, y0), (x1, y1)) - w_ / 2 < clr - 1e-6:
                    say("%s pad %s (%s): %.4f mm from the track of %s (%s)" % (r["ref"], p["num"], p["net"], box.seg_dist((x0, y0), (x1, y1)) - w_ / 2,
                                                                        net, ball), (x0, y0))
                if any(caps.seg_seg(a, b, (x0, y0), (x1, y1)) - (w_ + r["width"]) / 2 < clr - 1e-6 for a, b in zip(path, path[1:])):
                    say("%s: the stub of pad %s (%s) too near the track of %s (%s)" % (r["ref"], p["num"], p["net"], net, ball), (x0, y0))
            for pos, net, who in vias:
                if net == p["net"]:
                    continue
                d = box.dist(pos)
                if d - rvia < clr - 1e-6 or d - rhole < h2c - 1e-6:
                    say("%s pad %s (%s): %.4f mm from the via of %s (%s)" % (r["ref"], p["num"], p["net"], d - rvia, net, who), pos)
                if any(caps.seg_pt(pos, a, b) - r["width"] / 2 - rvia < clr - 1e-6 or caps.seg_pt(pos, a, b) - r["width"] / 2 - rhole < h2c - 1e-6
                       for a, b in zip(path, path[1:])):
                    say("%s: the stub of pad %s (%s) too near the via of %s (%s)" % (r["ref"], p["num"], p["net"], net, who), pos)
        for x0, y0, x1, y1, w_, net, ball in on_layer:
            if net not in (r["rail"], r["gnd"]) and caps.poly_seg(court, (x0, y0), (x1, y1)) < w_ / 2 - 1e-6:
                say("%s: the track of %s (%s) under its body" % (r["ref"], net, ball), (x0, y0))
        placed.append({"ref": r["ref"], "lib": r["lib"], "pos": r["pos"], "theta": r["theta"], "side": K["side"], "layer": L,
                       "pads": pads, "court": r["court"]})
    for i, a in enumerate(K["placed"]):
        ba = caps.rect_of([tuple(p) for p in a["court"]])
        for b in K["placed"][i + 1:]:
            bb = caps.rect_of([tuple(p) for p in b["court"]])
            if ba is not None and bb is not None and ba.meets(bb):
                say("the courtyards of %s and %s overlap" % (a["ref"], b["ref"]), a["centre"])
            if a.get("crt") and b.get("crt") and caps.box_sep(product.cap_box_of(a["crt"]), product.cap_box_of(b["crt"])) < caps.CRT_MIN - 1e-9:
                say("the courtyards of %s and %s overlap (issue 229: the footprints' own)" % (a["ref"], b["ref"]), a["centre"])
    tracks.sort(key=lambda t: (data._ref_key(t["ball"][4:]), t["net"]))
    unplaced = sorted((r["ref"] for r in K.get("not", [])), key=data._ref_key)      # the draw step parks these
    rec = {"layer": L, "side": K["side"], "placed": placed, "stubs": len(tracks), "unplaced": unplaced}
    for pb in K.get("pad_blocks", []):                       # issue 216: a yielding block still one piece after its cuts
        y = pb.get("yield")
        if y and not y["joined"]:
            c = pcs[pb["net"]][0]["outline"][0]
            problem("pad_block", "the pad block of %s, cut back round the other nets' parts, no longer joins its vias and pads "
                                 "at %.2f mm (%.2f at most)" % (pb["net"], y["need"], y["width"]), L, (gi(c[0]), gi(c[1])), [])
    if K.get("pad_blocks"):                                  # issue 196 part 2: the draw step makes them zones
        rec["pad_blocks"] = [dict({"net": pb["net"], "layer": pb["layer"], "pieces": [outline.as_json(pc) for pc in pcs[pb["net"]]]},
                                  **({"cuts": pb["yield"]["cuts"]} if pb.get("yield") else {})) for pb in K["pad_blocks"]]
    return tracks, rec


LINK_STEPS = 16       # issue 169: a link is at most this many half-pitch moves long


def _links(B, net, segs, ix, via_at, diag_at, clear, widths, h, pad_layer, plan_clear):
    """Issue 169, the official boards' way of joining a plane net's pieces on the pad layer (docs/tools.md K129):
    a link from a ball or via of one piece to a ball or via of another through the positions without a ball and the
    via sites without a via, as a polyline of 45 degree pieces (position <-> site) and straight pieces along a lattice
    line (position to position along an empty row or column, site to site between two balls), turning by 45 degrees
    at most (no corner of 90 degrees or less outside the pads and vias; no branch). Every piece clear of other copper at
    the width tried (`widths`, the widest first). After all else, nothing moves; the smallest pieces first; each link
    joins two pieces. Segments are appended to `segs` (role "link", ball "<a>-<b>#k") and `ix`. -> links drawn."""
    import heapq
    ncol, nrow = B.ncol, B.nrow
    xy = lambda U, V: ((U - (ncol - 1)) * h, (V - (nrow - 1)) * h)
    mine = [n for n, b in B.balls.items() if b.kind == "plane" and b.net == net]
    anchor = {}                                              # node -> the ball it stands for
    for n in mine:
        anchor[2 * B.balls[n].c, 2 * B.balls[n].r] = n
    for s, v in via_at.items():
        if len(s) == 2 and v["net"] == net and v["balls"]:       # (issue 295: a part's own via is no ball's anchor)
            anchor[2 * s[0] - 1, 2 * s[1] - 1] = v["balls"][0]

    taken = set()                                            # the nodes a link passes (no branch, no crossing there)

    def passable(U, V):
        if (U, V) in taken:
            return False
        if U % 2 == 0 and V % 2 == 0:
            c, r = U // 2, V // 2
            return 0 <= c < ncol and 0 <= r < nrow and (c, r) not in B.at
        if U % 2 and V % 2:
            s = ((U + 1) // 2, (V + 1) // 2)
            return 0 <= s[0] <= ncol and 0 <= s[1] <= nrow and s not in via_at and s not in diag_at
        return False
    DIRS = [(2, 0), (1, 1), (0, 2), (-1, 1), (-2, 0), (-1, -1), (0, -2), (1, -1)]
    edge_ok = {}

    # issue 171: on the board a link that ends on a via meets the via's dog-bones there, and DRC's corner rule judges
    # that corner (at a pad it does not, K68): no 90 degrees or less with any track of the net already on the via;
    # and a link from a ball to a via makes that ball's own copper reach the via, as a dog-bone does (the fan-out
    # check's per_via): not beyond the [[plane]] entry's per_via
    via_node = {(2 * s[0] - 1, 2 * s[1] - 1): v for s, v in via_at.items() if len(s) == 2 and v["net"] == net and v["balls"]}
    per_via = next((B.planes[B.balls[n].policy]["per_via"] for n in sorted(mine) if B.balls[n].policy is not None), 1)
    owners = {q: len(v["balls"]) + len(v.get("mesh", [])) for q, v in via_node.items()}

    def square(a, b):
        """No track of the net on the via end(s) of a-b at 90 degrees or less to it."""
        for p, q in ((a, b), (b, a)):
            if p not in via_node:
                continue
            P_, Q_ = xy(*p), xy(*q)
            u = (Q_[0] - P_[0], Q_[1] - P_[1])
            for o in ix.near(_box(P_, P_, 1)):
                if o[0] != "seg" or o[1].net != net or o[1].layer != pad_layer or P_ not in (o[1].a, o[1].b):
                    continue
                far = o[1].b if o[1].a == P_ else o[1].a
                v_ = (far[0] - P_[0], far[1] - P_[1])
                if u[0] * v_[0] + u[1] * v_[1] >= 0:            # 90 degrees or less between the two
                    return True
        return False

    def ok(a, b, W):
        k = (min(a, b), max(a, b), W)
        if k not in edge_ok:
            sg = Seg(net, pad_layer, xy(*a), xy(*b), W, "link", "x")
            edge_ok[k] = clear(sg, W, ix, net) is None and plan_clear(sg, W) and not any(
                o[0] == "seg" and o[1].net == net and o[1].layer == pad_layer and _seg_seg(sg.a, sg.b, o[1].a, o[1].b) == 0.0
                and not (o[1].a in (sg.a, sg.b) or o[1].b in (sg.a, sg.b)) for o in ix.near(_box(sg.a, sg.b, 1))) and not square(a, b)
        return edge_ok[k]

    def ball_to_via(goal):
        """The via end of a link from a ball to a via (issue 171), else None."""
        st = goal
        while st[1] >= 0:
            st = prev[st]
        ends = (st[0], goal[0])
        vias_ = [q for q in ends if q in via_node]
        return vias_[0] if len(vias_) == 1 else None

    def pieces():
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for x in segs:
            if x.role in ("tie", "mesh", "link") and x.net == net:
                p_, q_ = x.ball.split("#")[0].split("-")
                parent[find(p_)] = find(q_)
        for v in via_at.values():
            if v["net"] == net:
                for q_ in v["balls"][1:]:
                    parent[find(v["balls"][0])] = find(q_)
        return find
    drawn, k = 0, 0
    for W in widths:
        failed = set()
        while True:
            find = pieces()
            comp = collections.defaultdict(set)
            for n in mine:
                comp[find(n)].add(n)
            todo = sorted((m for root, m in comp.items() if frozenset(m) not in failed), key=lambda m: (len(m), sorted(m)))
            if len(comp) < 2 or not todo:
                break
            members = todo[0]
            starts = [q for q, n in anchor.items() if n in members]
            dist, heap, prev = {}, [], {}
            for q in starts:
                heapq.heappush(heap, (0.0, q, -1, 0))
                dist[q, -1] = 0.0
            goal = None
            while heap:
                d_, q, di, steps = heapq.heappop(heap)
                if dist.get((q, di), 1e18) < d_:
                    continue
                if di >= 0 and q in anchor and anchor[q] not in members:
                    bv = ball_to_via((q, di))
                    if bv is not None and owners[bv] + 1 > per_via:     # issue 171: as a dog-bone beyond per_via
                        continue
                    goal = (q, di)
                    break
                if steps >= LINK_STEPS:
                    continue
                for nd, (du, dv) in enumerate(DIRS):
                    if di >= 0 and (nd - di) % 8 not in (0, 1, 7):
                        continue
                    q2 = (q[0] + du, q[1] + dv)
                    if not (q2 in anchor and anchor[q2] not in members) and not passable(*q2):
                        continue
                    if not ok(q, q2, W):
                        continue
                    d2 = d_ + math.hypot(du, dv) + (0.1 if di >= 0 and nd != di else 0.0)
                    if d2 < dist.get((q2, nd), 1e18) - 1e-12:
                        dist[q2, nd] = d2
                        prev[q2, nd] = (q, di)
                        heapq.heappush(heap, (d2, q2, nd, steps + 1))
            if goal is None:
                failed.add(frozenset(members))
                continue
            path, st = [], goal
            while st[1] >= 0:
                path.append(st[0])
                st = prev[st]
            path.append(st[0])
            path.reverse()
            pts = _clean([xy(*q) for q in path])
            name = "%s-%s#%d" % (anchor[path[0]], anchor[path[-1]], k)
            k += 1
            for a, b in zip(pts, pts[1:]):
                sg = Seg(net, pad_layer, a, b, W, "link", name)
                segs.append(sg)
                ix.add(("seg", sg), _box(sg.a, sg.b))
            taken.update(path[1:-1])
            for a in path[1:-1]:
                if a[0] % 2 and a[1] % 2:
                    diag_at.setdefault(((a[0] + 1) // 2, (a[1] + 1) // 2), name)
            edge_ok.clear()                                  # the link is copper of this net now
            bv = ball_to_via(goal)
            if bv is not None:
                owners[bv] += 1
            drawn += 1
    return drawn


# ---------------------------------------------------------------------------------------------------- issue 179
LATTICE_ROUNDS = 4    # issue 179: draw, take the loose ends off, draw again (what they held may fit now): at most this often
THIN_STEPS = 8        # issue 179: a thin straight line (R7) runs at most this many pitches


def lattice_node(B, p, h, tol=2):
    """Issue 179: p (grid units from the BGA centre) is a node of the lattice: a ball position or a via site."""
    U, V = p[0] / h + (B.ncol - 1), p[1] / h + (B.nrow - 1)
    u, v = int(round(U)), int(round(V))
    return abs(U - u) * h <= tol and abs(V - v) * h <= tol and u % 2 == v % 2


def lattice_faults(B, net, items, vias, h, rpad):
    """Issue 179, the item `lattice` of the self-check: the pad-layer tracks `items` (Seg) of a lattice net, its vias'
    positions. -> [(kind, text, position, balls)]: an orthogonal track from a ball of the net to its orthogonal
    neighbour of the net (R5), a track end that is on no pad or via of the net and meets no other track of it."""
    pitch = 2 * h
    ball_at = {((2 * b.c - (B.ncol - 1)) * h, (2 * b.r - (B.nrow - 1)) * h): n for n, b in B.balls.items() if b.net == net}
    via_set = set(vias)
    ix = Index(2 * pitch)
    for k, x in enumerate(items):
        ix.add(k, _box(x.a, x.b, 1))
    out = []
    for k, x in enumerate(items):
        dx, dy = x.b[0] - x.a[0], x.b[1] - x.a[1]
        if (dx == 0) != (dy == 0) and abs(dx) + abs(dy) == pitch and x.a in ball_at and x.b in ball_at:
            out.append(("ortho", "an orthogonal track from ball to ball, %s - %s" % (ball_at[x.a], ball_at[x.b]), x.a,
                        sorted((ball_at[x.a], ball_at[x.b]))))
        for e in (x.a, x.b):
            if any(math.hypot(e[0] - q[0], e[1] - q[1]) <= rpad for q in ball_at if abs(e[0] - q[0]) <= rpad and abs(e[1] - q[1]) <= rpad):
                continue
            if e in via_set:
                continue
            if any(j != k and _pt_seg(e, items[j].a, items[j].b) <= 1 for j in ix.near(_box(e, e, 1))):
                continue
            out.append(("loose", "a loose end of %s (%s)" % (x.role, x.ball), e, [q for q in x.ball.split("#")[0].split("-") if q in B.balls]))
    return out


def plane_stats(B, net, items, tie, h, vias, rpad):
    """Issue 179: a plane net's pad-layer copper in the ball field (the ball positions widened by half a pitch), as the
    official boards were measured (cmp_mesh): items [(a, b, width)] in grid units from the BGA centre, its vias'
    positions. -> {"on_lattice": the share of the length on the 45 degree lines through the ball centres (they pass the
    via sites too), "ortho": orthogonal tracks from a ball to its orthogonal neighbour of the net, "widths": {mm: length},
    "thin_mm": the length narrower than `tie`, "stars": {"site": n, "position": n} (an empty site or position where three
    or more track ends or a track's end on another meet), "per_ball": {tracks with an end on a ball: balls},
    "pieces", "largest" (balls; tracks, pads and vias joined as the fan-out check joins them on the board)}."""
    pitch = 2 * h
    field = [-B.ncol * h, -B.nrow * h, B.ncol * h, B.nrow * h]
    balls = {((2 * b.c - (B.ncol - 1)) * h, (2 * b.r - (B.nrow - 1)) * h): n for n, b in B.balls.items() if b.net == net}
    others = {((2 * b.c - (B.ncol - 1)) * h, (2 * b.r - (B.nrow - 1)) * h) for b in B.balls.values() if b.net != net}
    tot, on, thin = 0.0, 0.0, 0.0
    widths = collections.Counter()
    ortho = 0
    for a, b, w in items:
        part = _clip(a, b, field)
        if not part:
            continue
        ln = math.hypot(b[0] - a[0], b[1] - a[1]) * (part[1] - part[0])
        tot += ln
        widths[mm(w)] += ln
        if tie and w < tie:
            thin += ln
        dx, dy = b[0] - a[0], b[1] - a[1]
        if dx and abs(dx) == abs(dy):
            c = a[0] - a[1] - (B.nrow - B.ncol) * h if dx * dy > 0 else a[0] + a[1] + (B.ncol + B.nrow - 2) * h
            if c % pitch == 0:
                on += ln
        elif (dx == 0) != (dy == 0) and abs(dx) + abs(dy) == pitch and a in balls and b in balls:
            ortho += 1
    # pieces: track ends joined to each other (end to end, end on a track), to the pads (within the pad) and the vias
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    ix = Index(2 * pitch)
    for k, (a, b, w) in enumerate(items):
        ix.add(k, _box(a, b, 1))
        parent[find(a)] = find(b)
    ends = collections.Counter()
    through = collections.Counter()
    for k, (a, b, w) in enumerate(items):
        for e in (a, b):
            ends[e] += 1
            for j in ix.near(_box(e, e, 1)):
                c, d, _ = items[j]
                if j != k and e not in (c, d) and _pt_seg(e, c, d) <= 1:
                    parent[find(e)] = find(c)
                    through[e] += 1
            for q in balls:
                if abs(e[0] - q[0]) <= rpad and abs(e[1] - q[1]) <= rpad and math.hypot(e[0] - q[0], e[1] - q[1]) <= rpad:
                    parent[find(e)] = find(q)
    for v in vias:
        for q in balls:                                      # a via in a pad
            if math.hypot(v[0] - q[0], v[1] - q[1]) <= rpad:
                parent[find(v)] = find(q)
    sizes = collections.Counter(find(q) for q in balls)
    per_ball = collections.Counter()
    for q in balls:
        per_ball[ends.get(q, 0)] += 1
    stars = {"site": 0, "position": 0}
    via_set = set(vias)
    for e, n in ends.items():
        if e in balls or e in others or e in via_set or n + 2 * through.get(e, 0) < 3 or not lattice_node(B, e, h, tol=0):
            continue
        stars["position" if (e[0] // h + B.ncol - 1) % 2 == 0 else "site"] += 1
    return {"on_lattice": round(on / tot, 4) if tot else 0.0, "ortho": ortho,
            "widths": {"%g" % k: round(v / G, 3) for k, v in sorted(widths.items())}, "thin_mm": round(thin / G, 3),
            "stars": stars, "per_ball": {str(k): per_ball[k] for k in sorted(per_ball)},
            "pieces": len(sizes), "largest": max(sizes.values()) if sizes else 0, "field_mm": round(tot / G, 3)}


def _lattice(B, nets, segs, via_at, clear, planned, copper, held, tie, wn, h, pad_layer, rpad, bent=None):
    """Issue 179, the official boards' pad-layer ground and big supplies inside the ball field: a regular 45 degree
    diamond lattice. Nodes are the ball positions and the via sites ("doubled" coordinates: a position (c, r) is
    (2c, 2r), a site (i, j) is (2i - 1, 2j - 1)); an edge is the half-diagonal from a position to one of its four corner
    sites. Per net, in the order of the [[plane]] entries:
      1. candidates: from each ball of the net and each position without a ball to its corner sites that are empty or
         hold a via of the net (not a plan-only ball's planned via); the dog-bones and the assignment's ties are there
         already (they count as edges, never taken off);
      2. drawn where clear of other nets' copper (the drawn copper, pads, vias, the plan-only balls' plan) at `tie`, else
         at each `thin` width in turn, else at the rule area's narrowest (thin = false: `tie` only); two edges of the net
         may meet anywhere at a node (a star). Order: a ball to another ball's via of the net (R1; within the entry's
         per_via, as a dog-bone to that via: role "mesh", in the via's "mesh" list), a ball through an empty site to a
         diagonal neighbour of the net (R4), a ball to an empty site, a position without a ball to a via of the net,
         a position to an empty site; the nets one after the other within each class;
      3. loose ends off: an edge whose site end holds no via of the net and no other edge, or whose position end (no
         ball) has no other edge, is taken off, again and again; then what joins no ball and no via of the net (an
         island). Candidates that were not clear are tried again with what was taken off gone (LATTICE_ROUNDS);
      4. with the entry's link = true, thin straight lines (R7): from a ball or via of a piece apart from the net's
         largest piece along a row or column of via sites or of positions without a ball (0 / 90 degrees, one 45
         degree piece at its start or end at most, THIN_STEPS pitches at most) to the nearest copper of the net in
         another piece, the widest of `thin` and the narrowest that is clear (thin = false: `tie`); the smallest pieces
         first, until no piece can be joined; a ball-to-via line counts on that via as a dog-bone (per_via). Role "link".
         Issue 264: a line's straight run is drawn as two 45 degree pieces through nodes (_link_bend) where its new
         nodes are free and its pieces clear at its width or wider; else it stays straight, listed with the reason
         (the two pieces are lattice edges, which step 2 draws wherever they are clear: such a bend is rare, docs/tools.md K357).
    Issue 264: a dog-bone bent at a corner site (_bend_bones) is two edges here (a midpoint's straight half pitch is no
    edge: the lattice keeps off what crosses it; its edges at the corner meet it at 45 degrees, at a node).
    Straight runs of edges through nodes where nothing else meets are one track (role "lattice", named by the balls
    at its two ends, "" where none, "#k" numbered per BGA). Segments are appended to `segs`.
    -> {net: the product's numbers (plane_stats and the pass's counts)}."""
    ncol, nrow = B.ncol, B.nrow
    xy = lambda q: ((q[0] - (ncol - 1)) * h, (q[1] - (nrow - 1)) * h)
    node = lambda p: (p[0] // h + (ncol - 1), p[1] // h + (nrow - 1))
    site_of = lambda q: ((q[0] + 1) // 2, (q[1] + 1) // 2)
    is_pos = lambda q: q[0] % 2 == 0
    in_field = lambda q: (0 <= q[0] <= 2 * (ncol - 1) and 0 <= q[1] <= 2 * (nrow - 1)) if is_pos(q) else \
        (-1 <= q[0] <= 2 * ncol - 1 and -1 <= q[1] <= 2 * nrow - 1)
    key = lambda q: (q[1], q[0])
    DIAG = ((-1, -1), (1, -1), (-1, 1), (1, 1))
    ball_at = {(2 * b.c, 2 * b.r): n for n, b in B.balls.items()}
    pol = {}
    for b in B.balls.values():
        if b.kind == "plane" and b.net in nets and b.policy is not None:
            pol.setdefault(b.net, B.planes[b.policy])
    # within each class the nets with fewer balls first (a supply has fewer ways to join its balls than the ground)
    count = collections.Counter(b.net for b in B.balls.values() if b.kind == "plane" and b.net in pol)
    nets = sorted(nets, key=lambda n: (count[n], n))
    rank = {n: k for k, n in enumerate(nets)}
    widths = {}
    for n in nets:
        th = pol[n].get("thin", [])
        ws = [tie] + ([] if th is False else sorted({gi(v) for v in th if gi(v) < tie}, reverse=True) + ([wn] if wn < tie else []))
        widths[n] = list(dict.fromkeys(ws))
    # the copper of each net already drawn on the pad layer, as edges between nodes (never taken off)
    must = collections.defaultdict(set)
    anchor = collections.defaultdict(set)                    # the balls and vias of the net
    for n_, b in B.balls.items():
        if b.net in nets and b.kind == "plane":
            anchor[b.net].add((2 * b.c, 2 * b.r))
    for s, v in via_at.items():
        if v["net"] in nets and not (len(s) == 3 and s[2]) and v["balls"]:      # (issue 226: a corridor midpoint is no
                                                             # lattice node; issue 295: nor a part's own via)
            anchor[v["net"]].add((2 * s[0] - 1, 2 * s[1] - 1) if len(s) == 2 else (2 * s[0], 2 * s[1]))
    mid_bones = collections.defaultdict(list)                # issue 226: the diagonal dog-bones to corridor midpoints
    for x in segs:
        if x.layer != pad_layer or x.net not in nets or x.role not in ("bone", "tie", "mesh", "link"):
            continue
        a, b2 = node(x.a), node(x.b)
        if (a[0] + a[1]) % 2 or (b2[0] + b2[1]) % 2:          # (a point between two nodes: no lattice edge; the lattice
            mid_bones[x.net].append((x.a, x.b))               # keeps off it, else a crossing at 63 / 72 degrees)
            continue
        if abs(a[0] - b2[0]) == 2 and abs(a[1] - b2[1]) == 2:      # a diagonal tie: through the site between
            mid = ((a[0] + b2[0]) // 2, (a[1] + b2[1]) // 2)
            must[x.net] |= {frozenset((a, mid)), frozenset((mid, b2))}
        else:
            must[x.net].add(frozenset((a, b2)))
    # 1. candidates, with their class (R1, R4, ball, position to via, position)
    cands = []
    for net in nets:
        for P in sorted((q for q in ((2 * c, 2 * r) for c in range(ncol) for r in range(nrow))), key=key):
            mine = P in anchor[net]
            if P in ball_at and not mine:
                continue
            for d in DIAG:
                S = (P[0] + d[0], P[1] + d[1])
                if not in_field(S):
                    continue
                s = site_of(S)
                v = via_at.get(s)
                if (v is not None and v["net"] != net) or s in held or frozenset((P, S)) in must[net]:
                    continue
                if any(_seg_seg(xy(P), xy(S), a_, b_) < 1 and not {tuple(xy(P)), tuple(xy(S))} & {tuple(a_), tuple(b_)}
                       for a_, b_ in mid_bones[net]):
                    continue                                 # issue 226: across a midpoint's dog-bone of the net
                if v is not None:                            # (issue 206: a via of the net on an empty position is an
                    cls = 0 if mine and P in ball_at else 3  # anchor, not a ball: no dog-bone from it)
                elif mine and P in ball_at:
                    far = (S[0] + d[0], S[1] + d[1])
                    cls = 1 if far in anchor[net] and far in ball_at else 2
                else:
                    cls = 4
                cands.append((cls, rank[net], key(P), key(S), net, P, S))
    cands.sort()
    # 1b. what could ever stay: clear of the fixed copper at the narrowest width, with partners (static loose ends off)
    ix = copper()
    sg_of = lambda net, P, S, W: Seg(net, pad_layer, xy(P), xy(S), W, "lattice", "x")
    possible = []
    for c in cands:
        net, P, S = c[4], c[5], c[6]
        sg = sg_of(net, P, S, widths[net][-1])
        if clear(sg, widths[net][-1], ix, net) is None and not planned(sg, widths[net][-1]):
            possible.append(c)

    def loose_off(edges, fixed):
        """Take off the islands (what joins no ball and no via of the net) and the loose ends of {net: set(edges)};
        fixed {net: edges never taken off}. -> {net: [edges taken off as loose ends]}, {net: [islands' edges]}."""
        gone, isl = collections.defaultdict(list), collections.defaultdict(list)
        for net in nets:
            E = edges[net]
            islands_of(net, E, fixed, isl)
            deg = collections.Counter()
            for e in E | fixed[net]:
                for q in e:
                    deg[q] += 1
            todo = [q for q in deg if deg[q] == 1 and q not in anchor[net]]
            while todo:
                q = todo.pop()
                if deg[q] != 1 or q in anchor[net]:
                    continue
                for e in [e for e in E if q in e]:
                    E.discard(e)
                    gone[net].append(e)
                    for q2 in e:
                        deg[q2] -= 1
                        if deg[q2] == 1 and q2 not in anchor[net]:
                            todo.append(q2)
        return gone, isl

    def islands_of(net, E, fixed, isl):
        """Take the edges of E off that join no ball and no via of the net (into isl[net])."""
        adj = collections.defaultdict(set)
        for e in E | fixed[net]:
            a, b2 = tuple(e)
            adj[a].add(b2), adj[b2].add(a)
        seen = set()
        for q in sorted(adj, key=key):
            if q in seen:
                continue
            comp, todo = {q}, [q]
            while todo:
                for q2 in adj[todo.pop()]:
                    if q2 not in comp:
                        comp.add(q2), todo.append(q2)
            seen |= comp
            if not comp & anchor[net]:
                for e in [e for e in E if next(iter(e)) in comp]:
                    E.discard(e)
                    isl[net].append(e)
    pot = collections.defaultdict(set)
    for c in possible:
        pot[c[4]].add(frozenset((c[5], c[6])))
    gone0, _ = loose_off(pot, must)                          # the candidates far from the net's copper: not counted
    possible = [c for c in possible if frozenset((c[5], c[6])) in pot[c[4]]]
    # 2. / 3. draw, loose ends off, again
    drawn = {}                                               # (net, edge) -> width
    r1 = {}                                                  # (net, edge) -> the via's balls (R1, a dog-bone to that via)
    taken_off = collections.Counter({n: len(gone0[n]) for n in nets})     # candidates that were loose ends from the start
    islands = collections.Counter()
    vias_net = {}
    for s, v in via_at.items():
        if len(s) == 2 and v["balls"]:                       # (issue 295: not a part's own via)
            vias_net[(2 * s[0] - 1, 2 * s[1] - 1)] = v
    for _round in range(LATTICE_ROUNDS):
        ix = copper()
        for (net, e), W in sorted(drawn.items(), key=lambda kv: (kv[0][0], sorted(map(key, kv[0][1])))):
            P, S = sorted(e)
            sg = sg_of(net, P, S, W)
            ix.add(("seg", sg), _box(sg.a, sg.b))
        added = 0
        for c in possible:
            cls, _, _, _, net, P, S = c
            e = frozenset((P, S))
            if (net, e) in drawn:
                continue
            if cls == 0:                                     # R1: as a dog-bone to that via, within per_via
                v = vias_net[S]
                if len(v["balls"]) + len(v.get("mesh", [])) + 1 > pol[net]["per_via"]:
                    continue
            for W in widths[net]:
                sg = sg_of(net, P, S, W)
                if clear(sg, W, ix, net) is None and not planned(sg, W):
                    drawn[net, e] = W
                    ix.add(("seg", sg), _box(sg.a, sg.b))
                    added += 1
                    if cls == 0:
                        v = vias_net[S]
                        v.setdefault("mesh", []).append(ball_at[P])
                        r1[net, e] = v["balls"][0]
                    break
        edges = {net: {e for (n_, e) in drawn if n_ == net} for net in nets}
        gone, isl = loose_off(edges, must)
        for net in nets:
            for e in gone[net]:
                del drawn[net, e]
            for e in isl[net]:
                del drawn[net, e]
            taken_off[net] += len(gone[net])
            islands[net] += len(isl[net])
        if not added and not any(gone.values()) and not any(isl.values()):
            break
    # the drawn edges into segs: R1 edges as dog-bones to the via ("mesh"); the other edges in straight runs
    counter = [0]

    def name(a, b2):
        k = counter[0]
        counter[0] += 1
        return "%s-%s#%d" % (ball_at.get(a, "") if a in anchor_net[0] else "", ball_at.get(b2, "") if b2 in anchor_net[0] else "", k)
    anchor_net = [set()]
    for net in nets:
        anchor_net[0] = anchor[net]
        for (n_, e), ball0 in sorted(r1.items(), key=lambda kv: (kv[0][0], sorted(map(key, kv[0][1])))):
            if n_ != net:
                continue
            P, S = sorted(e, key=lambda q: not is_pos(q))
            segs.append(Seg(net, pad_layer, xy(P), xy(S), drawn[net, e], "mesh", ball_at[P] + "-" + ball0))
        lat = {e: W for (n_, e), W in drawn.items() if n_ == net and (n_, e) not in r1}
        deg = collections.Counter()
        for e in set(lat) | must[net] | {e for (n_, e) in r1 if n_ == net}:
            for q in e:
                deg[q] += 1
        at = collections.defaultdict(list)
        for e in lat:
            for q in e:
                at[q].append(e)
        done = set()
        for e in sorted(lat, key=lambda e: sorted(map(key, e))):
            if e in done:
                continue
            a, b2 = sorted(e, key=key)
            d = (b2[0] - a[0], b2[1] - a[1])
            pts = [a, b2]
            done.add(e)
            for end, sgn in ((1, 1), (0, -1)):               # extend beyond b2, then before a
                while True:
                    q = pts[-1] if end else pts[0]
                    if q in anchor[net] or deg[q] != 2:
                        break
                    nxt = (q[0] + sgn * d[0], q[1] + sgn * d[1])
                    e2 = frozenset((q, nxt))
                    if e2 not in lat or e2 in done or lat[e2] != lat[e]:
                        break
                    done.add(e2)
                    if end:
                        pts.append(nxt)
                    else:
                        pts.insert(0, nxt)
            segs.append(Seg(net, pad_layer, xy(pts[0]), xy(pts[-1]), lat[e], "lattice", name(pts[0], pts[-1])))
    # 4. thin straight lines (R7)
    links = collections.Counter()
    unjoined = {}
    for net in nets:
        if not pol[net].get("link"):
            continue
        anchor_net[0] = anchor[net]
        ws = widths[net][1:] if len(widths[net]) > 1 else widths[net]
        got = _thin_lines(B, net, segs, via_at, clear, planned, copper, held, ws, h, pad_layer, anchor[net], ball_at, pol[net], name, bent)
        links[net], unjoined[net] = got
    # numbers per net
    out = {}
    for net in nets:
        items = [(x.a, x.b, x.w) for x in segs if x.net == net and x.layer == pad_layer]
        vias = [v["pos"] for v in via_at.values() if v["net"] == net]
        st = plane_stats(B, net, items, tie, h, vias, rpad)
        mine = [n_ for n_, b in B.balls.items() if b.kind == "plane" and b.net == net]
        out[net] = dict(st, balls=len(mine), edges=sum(1 for (n_, e) in drawn if n_ == net and (n_, e) not in r1),
                        to_via=sum(1 for (n_, e) in r1 if n_ == net), loose=taken_off[net], islands=islands[net],
                        **({"links": links[net], "unjoined": unjoined[net]} if pol[net].get("link") else {}))
    return out


def _thin_lines(B, net, segs, via_at, clear, planned, copper, held, widths, h, pad_layer, anchors, ball_at, pol, name, bent=None):
    """Issue 179, R7: thin straight lines that join what the lattice left apart from the net's largest piece (see
    _lattice, 4.). -> (lines drawn, [balls still apart from the largest piece])."""
    ncol, nrow = B.ncol, B.nrow
    xy = lambda q: ((q[0] - (ncol - 1)) * h, (q[1] - (nrow - 1)) * h)
    node = lambda p: (p[0] // h + (ncol - 1), p[1] // h + (nrow - 1))
    key = lambda q: (q[1], q[0])
    is_pos = lambda q: q[0] % 2 == 0
    in_field = lambda q: (0 <= q[0] <= 2 * (ncol - 1) and 0 <= q[1] <= 2 * (nrow - 1)) if is_pos(q) else \
        (-1 <= q[0] <= 2 * ncol - 1 and -1 <= q[1] <= 2 * nrow - 1)
    vias = {}
    for s, v in via_at.items():
        if len(s) == 2:
            vias[(2 * s[0] - 1, 2 * s[1] - 1)] = v
    owners = {q: len(v["balls"]) + len(v.get("mesh", [])) for q, v in vias.items() if v["net"] == net}
    STRAIGHT = ((2, 0), (-2, 0), (0, 2), (0, -2))
    DIAG = ((-1, -1), (1, -1), (-1, 1), (1, 1))
    drawn, k_ = 0, 0

    def graph():
        """The net's copper as a node graph: {node: root}, {root: balls}."""
        parent = {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        cover = set()
        for x in segs:
            if x.net != net or x.layer != pad_layer:
                continue
            a, b2 = node(x.a), node(x.b)
            n_ = max(abs(b2[0] - a[0]), abs(b2[1] - a[1]))
            step = ((b2[0] - a[0]) // n_, (b2[1] - a[1]) // n_) if n_ else (0, 0)
            pts = [(a[0] + step[0] * t, a[1] + step[1] * t) for t in range(n_ + 1)]
            # the nodes a track passes are on it (a diagonal tie passes its site; a run passes its nodes)
            for p, q in zip(pts, pts[1:]):
                parent[find(p)] = find(q)
            cover |= set(pts)
        for q in anchors:
            find(q)
        return find, cover
    failed = set()
    while True:
        find, cover = graph()
        mine = [q for q in anchors if q in ball_at and B.balls[ball_at[q]].net == net]
        sizes = collections.Counter(find(q) for q in mine)
        if len(sizes) < 2:
            break
        big = max(sizes, key=lambda r_: (sizes[r_], -min(key(q) for q in mine if find(q) == r_)[0], r_))
        pieces = collections.defaultdict(list)                # a piece's balls, vias and the nodes its lattice passes
        for q in anchors | {q for q in cover if in_field(q) and (q[0] % 2 == q[1] % 2)}:
            if find(q) != big:
                pieces[find(q)].append(q)
        todo = sorted((p_ for p_ in pieces if p_ not in failed), key=lambda r_: (sizes.get(r_, 0), sorted(map(key, pieces[r_]))))
        if not todo:
            break
        root = todo[0]
        starts = sorted(pieces[root], key=key)
        # the nearest copper of the net in another piece (the issue: "接到最近的本网络的铜"), the largest one or not
        target = lambda q: (q in cover or q in anchors) and find(q) != root
        best = None
        ix = copper()
        ok = lambda a, b2, W: clear(Seg(net, pad_layer, xy(a), xy(b2), W, "link", "x"), W, ix, net) is None and \
            not planned(Seg(net, pad_layer, xy(a), xy(b2), W, "link", "x"), W)
        Wn = widths[-1]

        def free(q):
            """A node a line may pass: no ball, no via, no copper of the net, not a plan-only ball's planned via."""
            if q in ball_at or q in cover or q in anchors or not in_field(q):
                return False
            if not is_pos(q):
                s = ((q[0] + 1) // 2, (q[1] + 1) // 2)
                if s in via_at or s in held:
                    return False
            return True
        for A in starts:
            firsts = [(None, A)]
            for d in DIAG:                                   # a 45 degree piece first
                q = (A[0] + d[0], A[1] + d[1])
                if free(q) and ok(A, q, Wn):
                    firsts.append((d, q))
            for d0, A1 in firsts:
                for dirn in STRAIGHT:
                    if d0 is not None and not (dirn[0] == 2 * d0[0] or dirn[1] == 2 * d0[1]):
                        continue                             # a 45 degree bend only
                    pts = [A] + ([A1] if d0 is not None else [])
                    q = A1
                    for step in range(THIN_STEPS):
                        q2 = (q[0] + dirn[0], q[1] + dirn[1])
                        if not in_field(q2) or not ok(q, q2, Wn):
                            break
                        if target(q2):
                            if len(pts) == 1 and A in ball_at and q2 in ball_at:
                                break                        # an orthogonal ball-to-ball tie: never (R5)
                            path = pts + [q2]
                            best = min(best, (_plen(path), key(A), path), key=lambda t: t[:2]) if best else (_plen(path), key(A), path)
                            break
                        if not free(q2):
                            break
                        q = q2
                        pts.append(q)
                        if d0 is None:                       # or a 45 degree piece at its end
                            for d in DIAG:
                                if not (dirn[0] == 2 * d[0] or dirn[1] == 2 * d[1]):
                                    continue
                                q3 = (q[0] + d[0], q[1] + d[1])
                                if in_field(q3) and target(q3) and ok(q, q3, Wn):
                                    path = pts + [q3]
                                    best = min(best, (_plen(path), key(A), path), key=lambda t: t[:2]) if best else (_plen(path), key(A), path)
        if best is None:
            failed.add(root)
            continue
        path = best[2]
        a, z = path[0], path[-1]
        via_end = [q for q in (a, z) if q in vias and vias[q]["net"] == net]
        ball_end = [q for q in (a, z) if q in ball_at]
        if via_end and ball_end:                             # a ball-to-via line counts on the via (per_via)
            if owners[via_end[0]] + 1 > pol["per_via"]:
                failed.add(root)
                continue
            owners[via_end[0]] += 1
        W = next((W for W in widths if all(ok(p, q, W) for p, q in zip(path, path[1:]))), Wn)
        nm = name(a, z)
        if bent is not None and any((p[0] == q[0]) != (p[1] == q[1]) for p, q in zip(path, path[1:])):
            # issue 264, rule 3: an orthogonal run bent into two 45 degree pieces through nodes, clear of the other
            # nets' copper and crossing none of the net's own between nodes; at the widest width of the line's that
            # is clear, not narrower than the straight one's (else it stays as it is, listed)
            def label(q):
                return "(%g, %g)" % (mm(xy(q)[0]), mm(xy(q)[1]))

            def taken(q):
                s_ = ((q[0] + 1) // 2, (q[1] + 1) // 2)
                return "outside the field" if not in_field(q) else "ball %s of %s" % (ball_at[q], B.balls[ball_at[q]].net) \
                    if q in ball_at else "%s's copper already" % net if q in cover or q in anchors else \
                    "the via of %s" % via_at[s_]["net"] if not is_pos(q) and s_ in via_at else \
                    "a plan-only ball's planned via" if not is_pos(q) and s_ in held else "taken"

            def step(p, q, W_):
                P_, Q_ = xy(p), xy(q)
                sg = Seg(net, pad_layer, P_, Q_, W_, "link", "x")
                bad = clear(sg, W_, ix, net) or planned(sg, W_)
                if bad is None and any(o[0] == "seg" and o[1].net == net and o[1].layer == pad_layer and _seg_seg(P_, Q_, o[1].a, o[1].b) < 1
                                       and _pt_seg(P_, o[1].a, o[1].b) > 1 and _pt_seg(Q_, o[1].a, o[1].b) > 1
                                       for o in ix.near(_box(P_, Q_, 1))):
                    bad = "crosses a track of %s" % net
                return bad
            got, why = None, None
            for W_ in [x_ for x_ in widths if x_ >= W]:
                got, why_ = _link_bend(path, free, lambda p, q, W_=W_: step(p, q, W_), label, taken)
                why = why or why_
                if got:
                    path, W = got, W_
                    break
            if got:
                bent["links"].append({"link": nm, "net": net, "w": mm(W)})
            else:
                bent["links_kept"].append({"link": nm, "net": net, "why": why})
        pts = _clean([xy(q) for q in path])
        for p, q in zip(pts, pts[1:]):
            segs.append(Seg(net, pad_layer, p, q, W, "link", nm))
        drawn += 1
    find, cover = graph()
    mine = [q for q in anchors if q in ball_at and B.balls[ball_at[q]].net == net]
    sizes = collections.Counter(find(q) for q in mine)
    big = max(sizes, key=lambda r_: (sizes[r_], -min(key(q) for q in mine if find(q) == r_)[0], r_)) if sizes else None
    apart = sorted((ball_at[q] for q in mine if find(q) != big), key=lambda n_: (B.balls[n_].r, B.balls[n_].c))
    return drawn, apart


def _plen(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))


# ---------------------------------------------------------------------------------------------------- issue 264
def _bend_bones(K):
    """Issue 264 (the user, 2026-12-18: the lattice joins its nodes only; a via off them joins it by a short piece of
    its own): the dog-bone of a lattice net's ball to its via on an empty position (c, r, 0) one pitch from it, or on a
    corridor midpoint (c, r, 1 | 2), bends at a corner site of the ball, a node of the lattice:
      empty position: two half-diagonals through one of the two corner sites the ball and the position share;
      midpoint: the half-diagonal to the ball's corner site on the via's row (column), then the straight half pitch to
        the via.
    A corner site is taken when it holds no via of another net (none drawn, none the assignment's fill puts there
    later, no plan-only ball's planned via), in this order: a track of the net from the ball through it already (its
    more via's dog-bone, issue 252, or a diagonal tie the assignment chose: only the second piece is new; "own"), an
    empty site, a filled via of the net, another via of the net within the [[plane]] entry's per_via (the ball then in
    the via's "mesh" list, as a dog-bone to it); two of one kind north (west) first.
    Each new piece at `bone` where it is clear of the other nets' copper (the drawn copper, pads, vias, the vias the
    fill puts in later, the plan-only balls' plan) and not shorter than the shortest segment, at the narrow width only
    where the straight dog-bone was narrowed too (never narrower than before). Else the straight dog-bone stays and is
    listed with the reason at each corner. A via outside the field (issue 161's outward sites) is left as it is.
    K: the step's state (types.SimpleNamespace). -> ({"bones": [...], "kept": [...]}, {id(piece): the via's point} for
    the new pieces: one product track per dog-bone)."""
    B, D, segs, via_at, h, pad_layer = K.B, K.D, K.segs, K.via_at, K.h, K.pad_layer
    fill_at = {tuple(v["site"]): v["net"] for v in ((D.get("fill") or {}).get("vias") or ())}
    site_of = lambda p: ((p[0] // h + B.ncol) // 2, (p[1] // h + B.nrow) // 2)
    sgn = lambda v: (v > 0) - (v < 0)
    at = lambda p: "(%g, %g)" % (mm(p[0]), mm(p[1]))

    def filled(a, c, W, net):
        """A via the fill puts in later (another net's) too near the piece a-c at width W."""
        for q, n_ in sorted(fill_at.items()):
            if n_ == net:
                continue
            dist = _pt_seg(K.site_xy(*q), a, c) - W / 2.0
            if dist - K.rvia < K.s - 0.5 or dist - K.rhole < K.h2c - 0.5:
                return "the filled via of %s" % n_
        return None
    done, kept, end_of = [], [], {}
    ix = K.copper()
    for x in [x for x in segs if x.role == "bone" and x.layer == pad_layer and x.net in K.lattice_nets]:
        b, d = B.balls[x.ball], D["balls"][x.ball]
        site = tuple(d["via"]["site"]) if d.get("via") else ()
        if b.kind != "plane" or x.ball in K.plan_only or len(site) != 3 or not (0 <= site[0] < B.ncol and 0 <= site[1] < B.nrow) \
                or x.a != K.ball_xy(b.c, b.r) or x.b != K.vpos(site):
            continue                                         # (a more via's dog-bone ends on a corner site already)
        dx, dy = x.b[0] - x.a[0], x.b[1] - x.a[1]
        kind = "midpoint" if site[2] else "position"
        rec = {"ball": x.ball, "net": x.net, "site": list(site), "kind": kind}
        if not site[2] and dx == 0 and abs(dy) == 2 * h:
            corners = [(x.a[0] - h, x.a[1] + sgn(dy) * h), (x.a[0] + h, x.a[1] + sgn(dy) * h)]
        elif not site[2] and dy == 0 and abs(dx) == 2 * h:
            corners = [(x.a[0] + sgn(dx) * h, x.a[1] - h), (x.a[0] + sgn(dx) * h, x.a[1] + h)]
        elif site[2] and sorted((abs(dx), abs(dy))) == [h, 2 * h]:
            corners = [(x.a[0] + sgn(dx) * h, x.a[1] + sgn(dy) * h)]
        else:
            kept.append(dict(rec, why="the via is not beside the ball (one pitch away, or a pitch and a half to a midpoint)"))
            continue
        why, tries = [], []
        for S in corners:
            q = site_of(S)
            v, fn = via_at.get(q), fill_at.get(q)
            own = next((y for y in segs if y.net == x.net and y.layer == pad_layer and y is not x
                        and _pt_seg(x.a, y.a, y.b) <= 1 and _pt_seg(S, y.a, y.b) <= 1), None)    # (a tie through S too)
            if q in K.held:
                why.append("%s: a plan-only ball's planned via" % at(S))
                continue
            if v is not None and v["net"] != x.net:
                why.append("%s: the via of %s" % (at(S), v["net"]))
                continue
            if fn is not None and fn != x.net:
                why.append("%s: the filled via of %s" % (at(S), fn))
                continue
            if own is not None:
                cls = 0
            elif v is not None:
                pv = B.planes[b.policy]["per_via"] if b.policy is not None else 1
                if len(v["balls"]) + len(v.get("mesh", [])) + 1 > pv:
                    why.append("%s: the via of %s has per_via %d balls" % (at(S), ", ".join(v["balls"]), pv))
                    continue
                cls = 3
            else:
                cls = 2 if fn is not None else 1
            tries.append((cls, S[1], S[0], S, own, v))
        got = None
        for cls, _, _, S, own, v in sorted(tries, key=lambda t: t[:3]):
            pieces = ([] if own is not None else [(x.a, S)]) + [(S, x.b)]
            first = None                                     # the reason at `bone`
            for W in [K.bone] + ([K.wn] if x.w < K.bone else []):
                bad = None
                for a, c in pieces:
                    sg = Seg(x.net, pad_layer, a, c, W, "bone", x.ball)
                    bad = ("shorter than %g mm" % mm(K.shortest(sg)) if math.hypot(c[0] - a[0], c[1] - a[1]) < K.shortest(sg) - 0.5 else None) \
                        or K.clear(sg, W, ix, x.net) or K.planned(sg, W) or filled(a, c, W, x.net)
                    if bad:
                        break
                first = first or bad
                if bad is None:
                    got = (cls, S, own, v, pieces, W, first)
                    break
            if got:
                break
            why.append("%s: %s" % (at(S), bad))
        if got is None:
            kept.append(dict(rec, why="; ".join(why)))
            continue
        cls, S, own, v, pieces, W, first = got
        segs[:] = [y for y in segs if y is not x]
        for a, c in pieces:
            y = Seg(x.net, pad_layer, a, c, W, "bone", x.ball)
            segs.append(y)
            end_of[id(y)] = x.b
        if cls == 3:
            v.setdefault("mesh", []).append(x.ball)
        if x.w < K.bone:                                     # the straight one was narrowed: as the bent one is, or not
            hit = next((r for r in K.narrowed if r["ball"] == x.ball and r["net"] == x.net), None)
            if hit is not None and W >= K.bone:
                K.narrowed.remove(hit)
            elif hit is not None and first:
                hit["why"] = first
        done.append(dict(rec, corner=[mm(S[0]), mm(S[1])], w=mm(W), at=("own", "empty", "fill", "via")[cls]))
        ix = K.copper()                                      # the straight one gone, the bent one there
    return {"bones": done, "kept": kept}, end_of


SMALL_THIN = 0.2      # issue 265: mm, the small supplies' pieces narrower than this are listed (fan_geom.json small_line.thin)


def small_thin(B, D, segs, ball_xy, site_xy, pad_layer, back=(), ms=None):
    """Issue 265: every piece of a small supply's track (lead, join) narrower than SMALL_THIN, cut by the step of its path
    it lies on (the nearest, every 5 um), with the small level's record for that step: class "A" when the level laid it
    at the class width (small.fixed and small.wide[step]), "B" when the level had it thin (its thin start, thin to the
    edge, or a line not fixed). A piece of class A says why it is still thin ("left"): the reason its line's move was
    taken back (back: {ball: text}), or a 45 degree piece shorter than a piece at the class width may be (ms: grid ->
    shortest), else the other copper the width step and widen_small kept it from.
    -> [{"ball", "net", "layer", "a", "b", "mm", "w", "step", "class", "why"(, "left")}]."""
    out = []
    for n in sorted(B.balls, key=lambda n_: _ball_key(B, n_)):
        b, d = B.balls[n], D["balls"].get(n) or {}
        sm = d.get("small")
        if not b.small or not sm or not d.get("nodes") or not d.get("layer"):
            continue
        L = d["layer"]
        nodes = [tuple(q) for q in d["nodes"]]
        xy = [site_xy(*q) if L == pad_layer else ball_xy(*q) for q in nodes]
        wide = sm.get("wide") or []
        for x in segs:
            if x.ball != n or x.role not in ("lead", "join") or x.layer != L or x.w >= gi(SMALL_THIN) - 0.5:
                continue
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
            k_ = max(1, int(ln // 50))
            parts = []
            for k in range(k_):
                m = (x.a[0] + (x.b[0] - x.a[0]) * (k + 0.5) / k_, x.a[1] + (x.b[1] - x.a[1]) * (k + 0.5) / k_)
                j = min(range(len(nodes) - 1), key=lambda j_: _pt_seg(m, xy[j_], xy[j_ + 1])) if len(nodes) > 1 else 0
                if parts and parts[-1][0] == j:
                    parts[-1][2] = k + 1
                else:
                    parts.append([j, k, k + 1])
            for j, k0, k1 in parts:
                pa = (x.a[0] + (x.b[0] - x.a[0]) * k0 / k_, x.a[1] + (x.b[1] - x.a[1]) * k0 / k_)
                pb = (x.a[0] + (x.b[0] - x.a[0]) * k1 / k_, x.a[1] + (x.b[1] - x.a[1]) * k1 / k_)
                A_ = bool(sm.get("fixed") and j < len(wide) and wide[j])
                why = "laid at %g by the small level (wide[%d])" % (b.width, j) if A_ else \
                    "not a fixed line (released)" if not sm.get("fixed") else \
                    "thin to the edge (the level's record)" if sm.get("thin") is None else "the level's thin start (%d steps)" % sm["thin"]
                rec = {"ball": n, "net": x.net, "layer": L, "a": [mm(pa[0]), mm(pa[1])], "b": [mm(pb[0]), mm(pb[1])],
                       "mm": round(math.hypot(pb[0] - pa[0], pb[1] - pa[1]) / G, 4), "w": mm(x.w), "step": j,
                       "class": "A" if A_ else "B", "why": why}
                if A_:
                    diag = x.a[0] != x.b[0] and x.a[1] != x.b[1]
                    need = ms(gi(b.width)) if ms else gi(b.width)
                    rec["left"] = dict(back).get(n) or ("a 45 degree piece of %.4f mm: a %g piece must be %g mm long" % (ln / G, b.width, mm(need))
                                                        if diag and ln < need - 0.5 else "the other nets' copper beside it")
                out.append(rec)
    return out


def _link_bend(path, free, clear, label=str, taken=lambda q: "taken"):
    """Issue 264, rule 3: each orthogonal run of a thin straight line (R7) bent into two 45 degree pieces along the
    lattice's lines: from the run's start k half-diagonals to a corner k pitches to the side of the run's middle, then
    k back to the run's end (k: the run's length in pitches), so that every piece passes and ends on nodes. path: the
    line's nodes in doubled coordinates (a step of 2 along a row or column is one pitch, a diagonal step of 1 half a
    pitch); free(q): a node the bent line may pass (its new nodes, the corner included); clear(p, q): None where the
    half-diagonal p-q may be drawn, else the reason. The side that carries a 45 degree piece before (after) the run on
    in one straight line first, else the run direction's left-hand normal in the field's axes (y down: south of an
    eastward run) first. label(q), taken(q): a node's name and what holds it, for the reasons. -> (the bent path, None),
    or (None, the reason at each side) when a run cannot bend (the line then stays as it is)."""
    steps = [(path[k + 1][0] - path[k][0], path[k + 1][1] - path[k][1]) for k in range(len(path) - 1)]
    diag = lambda e: e[0] != 0 and e[1] != 0
    unit = lambda e: ((e[0] > 0) - (e[0] < 0), (e[1] > 0) - (e[1] < 0))
    out, k = [path[0]], 0
    while k < len(steps):
        e = steps[k]
        if diag(e):
            out.append(path[k + 1])
            k += 1
            continue
        u = unit(e)
        j = k
        while j < len(steps) and not diag(steps[j]) and unit(steps[j]) == u:
            j += 1
        A, Z = path[k], path[j]
        n_ = (abs(Z[0] - A[0]) + abs(Z[1] - A[1])) // 2      # the run's length in pitches
        nrm = (-u[1], u[0])
        sides = [1, -1]
        if k > 0 and diag(steps[k - 1]):
            pref = steps[k - 1][0] * nrm[0] + steps[k - 1][1] * nrm[1]
        elif j < len(steps) and diag(steps[j]):
            pref = -(steps[j][0] * nrm[0] + steps[j][1] * nrm[1])
        else:
            pref = 1
        if pref < 0:
            sides = [-1, 1]
        why, got = [], None
        for sd in sides:
            nodes = [(A[0] + t * (u[0] + sd * nrm[0]), A[1] + t * (u[1] + sd * nrm[1])) for t in range(1, n_ + 1)]
            apex = nodes[-1]
            nodes += [(apex[0] + t * (u[0] - sd * nrm[0]), apex[1] + t * (u[1] - sd * nrm[1])) for t in range(1, n_ + 1)]
            bad = next(("%s%s" % ("" if q == apex else label(q) + " ", taken(q)) for q in nodes[:-1] if not free(q)), None)
            if bad is None:
                for p, q in zip([A] + nodes, nodes):
                    bad = clear(p, q)
                    if bad:
                        break
            if bad is None:
                got = nodes
                break
            why.append("corner %s: %s" % (label(apex), bad))
        if got is None:
            return None, "; ".join(why)
        out += got
        k = j
    return out, None


def _respread(n, cells, member, strips, solve, track, inner, bad_at, K):
    """Issue 156: cell n's bends do not fit with the tracks where the strips put them (three bends in one 0.8 mm cell:
    a lead from its pad, a lane change and a turn). Move the tracks of one strip at its sides within that strip's room,
    then of two, the smallest move first (on steps of a quarter lane and the room's two ends), until every cell at the
    ends of the moved strips fits and the tracks through those cells keep the clearance to every other copper near
    them (other tracks, pads, vias, dog-bones) with no segment below the shortest. -> True when moved (strips, inner
    and bad_at updated); else nothing changes and the cell is listed."""
    keys = sorted({member[name, j][0] for name, i, _, _, _ in cells[n] for j in (i - 1, i) if (name, j) in member})
    keys = [k for k in keys if strips[k]["lo"] <= strips[k]["hi"]]
    if not keys:
        return False
    opts = {}
    for k in keys:
        S = strips[k]
        m0, vals, d = S["mid"], {S["lo"], S["hi"]}, K["step"]
        while m0 - d >= S["lo"] or m0 + d <= S["hi"]:
            vals |= {v for v in (m0 - d, m0 + d) if S["lo"] <= v <= S["hi"]}
            d += K["step"]
        vals.discard(m0)
        opts[k] = sorted(vals, key=lambda v: (abs(v - m0), v))
    moved = lambda c: (sum(abs(v - strips[k]["mid"]) for k, v in c), [keys.index(k) for k, _ in c])
    combos = sorted(([(k, v)] for k in keys for v in opts[k]), key=moved)
    combos += sorted(([(k1, v1), (k2, v2)] for x, k1 in enumerate(keys) for k2 in keys[x + 1:] for v1 in opts[k1] for v2 in opts[k2]),
                     key=moved)    # what a move can change: the cells at the ends of these strips and the tracks through them; held against the
    # copper near those cells that stays where it is
    near = sorted({q for k in keys for q in k if q in cells})      # (issue 211: an empty position's via has no cell)
    names = sorted({c[0] for q in near for c in cells[q]})
    xs = [K["centre"](q)[0] for q in near]
    ys = [K["centre"](q)[1] for q in near]
    g = K["pitch"]
    region = (min(xs) - g, min(ys) - g, max(xs) + g, max(ys) + g)
    hit = lambda bx: bx[0] <= region[2] and bx[2] >= region[0] and bx[1] <= region[3] and bx[3] >= region[1]
    w, s = K["w"], K["s"]
    others = []
    for o in sorted({c[0] for cc in cells.values() for c in cc} - set(names)):
        pts = _clean(track(o)[0])
        others += [(K["net"](o), a, b, w) for a, b in zip(pts, pts[1:]) if hit(_box(a, b))]
    others += [(x.net, x.a, x.b, x.w) for x in K["bones"] if hit(_box(x.a, x.b))]
    pads = [(p, net) for p, net in K["pads"] if hit(_box(p, p, K["rpad"]))]
    vias = [(p, net) for p, net in K["vias"] if hit(_box(p, p, K["rvia"]))]

    def clean():
        segs = []
        for nm_ in names:
            pts = _clean(track(nm_)[0])
            segs += [(K["net"](nm_), a, b, K["ms"](nm_)) for a, b in zip(pts, pts[1:]) if hit(_box(a, b))]
        for x, (net, a, b, ms_) in enumerate(segs):
            if math.hypot(b[0] - a[0], b[1] - a[1]) < ms_ - 0.5:      # issue 228 round 4: min_seg_k x its width
                return False
            for onet, c, d, ow in others + [(y[0], y[1], y[2], w) for y in segs[x + 1:]]:
                if onet != net and _seg_seg(a, b, c, d) - w / 2.0 - ow / 2.0 < s - 0.5:
                    return False
            for p, onet in pads:
                if onet != net and _pt_seg(p, a, b) - K["rpad"] - w / 2.0 < s - 0.5:
                    return False
            for p, onet in vias:
                dist = _pt_seg(p, a, b) - w / 2.0
                if onet != net and (dist - K["rvia"] < s - 0.5 or dist - K["rhole"] < K["h2c"] - 0.5):
                    return False
        return True
    for combo in combos:
        old = {k: strips[k]["mid"] for k, _ in combo}
        for k, v in combo:
            strips[k]["mid"] = v
        touched = sorted({q for k, _ in combo for q in k if q in cells})
        got, fine = {}, True
        for q in touched:
            got_q, bad = solve(q)
            if bad:
                fine = False
                break
            got.update(got_q)
        if fine:
            keep = {key: inner[key] for key in got}
            inner.update(got)
            if clean():
                for q in touched:
                    bad_at[q] = []
                return True
            inner.update(keep)
        for k, v in old.items():
            strips[k]["mid"] = v
    return False


def _offset_start(balls, leads, exits, pitch, K, out):
    """Issue 222, the official boards' ring-1 / ring-2 escape: of a pair unit whose two tracks leave side by side, one a
    straight lead from its pad (pad layer) or via, the other in the channel beside it (half a pitch off), the straight
    one starts off its anchor's centre towards the other by (their distance - the pair's pitch), within the anchor
    (the track end inside the pad or via connects it), so that the two run at the pair's pitch from there on, inside
    the field. Only where the moved lead keeps the clearance (and the hole to copper) from other nets' pads and vias;
    nothing moves else. out {ball: offset (grid units)}."""
    (L, side, e1), (_, side2, e2) = exits[balls[0]], exits[balls[1]]
    if side != side2:
        return
    dx, dy = SIDE_DIR[side]
    lat = 0 if dx == 0 else 1
    gap = abs(e1[lat] - e2[lat])
    if gap <= pitch:
        return
    straight = [n for n in balls if len(leads[n][1]) == 2]
    if len(straight) != 1:
        return
    mover = straight[0]
    other = balls[1] if mover == balls[0] else balls[0]
    d = gap - pitch
    radius = K["rpad"] if K["pad"] else K["rvia"]
    if d >= radius:
        return
    sign = 1 if exits[other][2][lat] > exits[mover][2][lat] else -1
    pts = [(p[0] + sign * d, p[1]) if lat == 0 else (p[0], p[1] + sign * d) for p in leads[mover][1]]
    net = K["net"](mover)
    for p, onet in K["pads"]:
        if onet != net and _pt_seg(p, pts[0], pts[1]) - K["rpad"] - K["w"] / 2.0 < K["s"] - 0.5:
            return
    for p, onet in K["vias"]:
        dist = _pt_seg(p, pts[0], pts[1]) - K["w"] / 2.0
        if onet != net and (dist - K["rvia"] < K["s"] - 0.5 or dist - K["rhole"] < K["h2c"] - 0.5):
            return
    leads[mover] = (leads[mover][0], pts)
    exits[mover] = (L, side, pts[-1])
    out[mover] = d


def _close_up(balls, leads, exits, L, pitch, h, pad, B, min_seg, K):
    """Issue 160: the two tracks of a pair unit leave the ball field side by side in the model, but as drawn a track
    of an outermost ball leaves straight from its pad while the other comes out between two pads (half a pitch off).
    The one that is not a pad's straight lead (else the second) moves sideways towards the other until they are the
    pair's pitch apart: straight out to half a pitch beyond the field's rim, one 45 degree piece, straight on to the
    track end; the 45 degree piece starts on the line of the rim nodes, or half a pitch beyond it where that is not
    clear of the pads and vias of other nets (K: the rule values and that copper). Moving towards the other track it
    moves away from every other track. Nothing changes when there is no room before the track end."""
    (L1, side, e1), (_, _, e2) = exits[balls[0]], exits[balls[1]]
    if side != exits[balls[1]][1]:
        return
    dx, dy = SIDE_DIR[side]
    lat = 0 if dx == 0 else 1                                # the index of the coordinate across the side
    gap = abs(e1[lat] - e2[lat])
    if gap <= pitch:
        return
    mover = balls[1] if len(leads[balls[1]][1]) > 2 or len(leads[balls[0]][1]) == 2 else balls[0]
    other = balls[0] if mover == balls[1] else balls[1]
    pts = list(leads[mover][1])
    end, last = pts[-1], pts[-2]
    want = exits[other][2][lat] + (pitch if exits[mover][2][lat] > exits[other][2][lat] else -pitch)
    d = want - end[lat]
    out = lambda p: p[0] * dx + p[1] * dy                    # the coordinate outwards
    n = (B.ncol if dx else B.nrow) * h + (0 if pad else h)  # the rim nodes' line
    at = lambda o, l: (o * dx, l) if lat == 1 else (l, o * dy)
    net = K["net"](mover)

    def clear(segs):
        for a, b in segs:
            for p, onet in K["pads"]:
                if onet != net and _pt_seg(p, a, b) - K["rpad"] - K["w"] / 2.0 < K["s"] - 0.5:
                    return False
            for p, onet in K["vias"]:
                dist = _pt_seg(p, a, b) - K["w"] / 2.0
                if onet != net and (dist - K["rvia"] < K["s"] - 0.5 or dist - K["rhole"] < K["h2c"] - 0.5):
                    return False
        return True
    for o0 in (n, n + h):
        if o0 + abs(d) + min_seg > out(end) or o0 - out(last) < min_seg:
            continue
        a, b, e = at(o0, last[lat]), at(o0 + abs(d), last[lat] + d), at(out(end), end[lat] + d)
        if clear([(last, a), (a, b), (b, e)]):
            leads[mover] = (L, _clean(pts[:-1] + [a, b, e]))
            exits[mover] = (L1, side, e)
            return


def _covered(ivs):
    """The part of 0 .. 1 the intervals cover."""
    out, end = 0.0, 0.0
    for a, b in sorted(ivs):
        a = max(a, end)
        if b > a:
            out += b - a
            end = b
    return out


def _clip(a, b, rect):
    """The part (t0, t1) of segment a-b inside rect [x0, y0, x1, y1], or None."""
    t0, t1 = 0.0, 1.0
    for p, q, lo, hi in ((a[0], b[0] - a[0], rect[0], rect[2]), (a[1], b[1] - a[1], rect[1], rect[3])):
        if q == 0:
            if p < lo or p > hi:
                return None
            continue
        u, v = sorted(((lo - p) / q, (hi - p) / q))
        t0, t1 = max(t0, u), min(t1, v)
    return (t0, t1) if t1 > t0 else None


def spacing(segs, s, space, cell, field=None):
    """Issue 161: the leads against the tracks of other nets on their layer (grid units in, mm out): the least gap,
    the share of the leads' length that lies at the clearance (within 1 um of it) and below [geometry] space. Issue
    175: per layer ("layers") the leads' length and the share below space, all and inside the ball field (`field`,
    the rect of the ball positions widened by half a pitch: "field_mm", "below_space_field")."""
    ix = Index(cell)
    for x in segs:
        ix.add(x, _box(x.a, x.b))
    tot = at_min = below = 0.0
    least = None
    per = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])     # layer -> lead, below, lead in field, below in field
    for x in segs:
        if x.role != "lead":
            continue
        ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
        i_min, i_pref = [], []
        for y in ix.near(_box(x.a, x.b, x.w + space + 4 * s)):
            if y.net == x.net or y.layer != x.layer:
                continue
            gap = _seg_seg(x.a, x.b, y.a, y.b) - x.w / 2.0 - y.w / 2.0
            least = gap if least is None else min(least, gap)
            for lim, out in ((s + 10, i_min), (space - 0.5, i_pref)):
                iv = _near_seg(x.a, x.b, y.a, y.b, x.w / 2.0 + y.w / 2.0 + lim)
                if iv:
                    out.append(iv)
        tot += ln
        at_min += ln * _covered(i_min)
        below += ln * _covered(i_pref)
        q = per[x.layer]
        q[0] += ln
        q[1] += ln * _covered(i_pref)
        part = _clip(x.a, x.b, field) if field else None
        if part:
            q[2] += ln * (part[1] - part[0])
            q[3] += ln * _covered([(max(t0, part[0]), min(t1, part[1])) for t0, t1 in i_pref if min(t1, part[1]) > max(t0, part[0])])
    out = {"least": mm(least) if least is not None else None, "lead_mm": round(tot / G, 3),
           "at_min": round(at_min / tot, 4) if tot else 0.0, "below_space": round(below / tot, 4) if tot else 0.0,
           "space": mm(space)}
    if field:
        out["layers"] = {L: {"lead_mm": round(q[0] / G, 3), "below_space": round(q[1] / q[0], 4) if q[0] else 0.0,
                             "field_mm": round(q[2] / G, 3), "below_space_field": round(q[3] / q[2], 4) if q[2] else 0.0}
                         for L, q in sorted(per.items())}
    return out


def own_widths(B, D, segs, own_w, rect, problem):
    """Issue 279: each ball of a [[bga.<ref>.width]] entry as drawn: {ball: {"net", "width", "must", "layer", "lead_mm"
    (its lead in all), "at_width_mm", "below_mm" (narrower than its width), "narrowest", "field_below_mm" (of that, inside
    the rule area), "bone": {"mm", "below_mm"} (its dog-bone, when it has a via), "rule"}}; a ball without a lead has
    "left". A must ball's lead or dog-bone narrower than its width anywhere is a finding ("width")."""
    out = {}
    inside = lambda x: rect[0] <= min(x.a[0], x.b[0]) and max(x.a[0], x.b[0]) <= rect[2] and \
        rect[1] <= min(x.a[1], x.b[1]) and max(x.a[1], x.b[1]) <= rect[3]
    for n in sorted(own_w, key=lambda n_: _ball_key(B, n_)):
        b, W = B.balls[n], own_w[n]
        mine = [x for x in segs if x.ball == n and x.role in ("lead", "bone")]
        lead = [x for x in mine if x.role == "lead"]
        bone = [x for x in mine if x.role == "bone"]
        ln = lambda xs: sum(math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1]) for x in xs)
        below = [x for x in lead if x.w < W]
        r = {"net": b.net, "width": b.width, "must": b.width_must, "layer": lead[0].layer if lead else None,
             "lead_mm": round(ln(lead) / G, 4), "at_width_mm": round(ln([x for x in lead if x.w >= W]) / G, 4),
             "below_mm": round(ln(below) / G, 4), "field_below_mm": round(ln([x for x in below if inside(x)]) / G, 4),
             "narrowest": mm(min(x.w for x in lead)) if lead else None}
        if b.width_rule:
            r["rule"] = b.width_rule
        if bone:
            r["bone"] = {"mm": round(ln(bone) / G, 4), "below_mm": round(ln([x for x in bone if x.w < W]) / G, 4)}
        if not lead:
            r["left"] = True
        out[n] = r
        if b.width_must and lead and (r["below_mm"] > 0 or (bone and r["bone"]["below_mm"] > 0)):
            x0 = (below or [x for x in bone if x.w < W])[0]
            problem("width", "%s %s (ball %s): its width %g is required (must) but %.4f mm of its lead%s %s narrower (down to %g)" % (
                x0.layer, b.net, n, b.width, r["below_mm"], " and %.4f mm of its dog-bone" % r["bone"]["below_mm"] if bone and r["bone"]["below_mm"] else "",
                "is" if not (bone and r["bone"]["below_mm"]) else "are", mm(min(x.w for x in mine))), x0.layer, x0.a, [n])
    return out


def narrow_stats(segs, leads, exits, prefw, wide, rect, pairs, pwid):
    """Issue 173: per layer, how much of the leads' length is narrower than the width wanted there (a [[track]] width,
    else `wide`; a pair unit's pieces at pair_width are not counted), and where each lead's last narrow piece ends:
    its distance to the rule area's edge on the lead's exit side (mm, positive inside the area), the median of the
    leads that have one. Grid units in, mm out."""
    per = collections.defaultdict(lambda: {"lead": 0.0, "narrow": 0.0, "ends": []})
    by_ball = collections.defaultdict(list)
    for x in segs:
        if x.role == "lead":
            by_ball[x.ball].append(x)
    for name in sorted(by_ball):
        L, side = exits[name][0], exits[name][1]
        want = prefw.get(name) or wide
        if not want:
            continue
        last = None
        for x in by_ball[name]:
            if name in pairs and x.w == pwid:
                continue
            ln = math.hypot(x.b[0] - x.a[0], x.b[1] - x.a[1])
            per[L]["lead"] += ln
            if x.w < want:
                per[L]["narrow"] += ln
                last = x.b
        if last is not None:
            per[L]["ends"].append({"N": last[1] - rect[1], "S": rect[3] - last[1], "W": last[0] - rect[0], "E": rect[2] - last[0]}[side])
    out = {}
    for L in sorted(per):
        q = per[L]
        e = sorted(q["ends"])
        med = None if not e else (e[len(e) // 2] if len(e) % 2 else (e[len(e) // 2 - 1] + e[len(e) // 2]) / 2.0)
        out[L] = {"lead_mm": round(q["lead"] / G, 3), "narrow_mm": round(q["narrow"] / G, 3),
                  "share": round(q["narrow"] / q["lead"], 4) if q["lead"] else 0.0, "leads_narrow": len(e),
                  "end_to_edge": mm(med) if med is not None else None}
    return out


def step_stats(tracks, kind):
    """Issue 177: per layer and kind of track ("signal", "pair", "track": kind(ball)) the leads (tracks of role lead,
    product form, mm), the width changes along them, the most on one lead and the shortest run of one width on a lead
    that changes (mm; None: no lead changes)."""
    per = collections.defaultdict(lambda: {"leads": 0, "changes": 0, "max": 0, "shortest": None})
    for t in tracks:
        if t["role"] != "lead":
            continue
        q = per[t["layer"], kind(t["ball"])]
        runs = []
        for (a, b), x in zip(zip(t["pts"], t["pts"][1:]), t["w"]):
            ln = math.hypot(b[0] - a[0], b[1] - a[1])
            if runs and runs[-1][0] == x:
                runs[-1][1] += ln
            else:
                runs.append([x, ln])
        n = len(runs) - 1
        q["leads"] += 1
        q["changes"] += n
        q["max"] = max(q["max"], n)
        if n:
            low = round(min(r[1] for r in runs), 4)
            q["shortest"] = low if q["shortest"] is None else min(q["shortest"], low)
    out = collections.OrderedDict()
    for (L, k) in sorted(per):
        out.setdefault(L, {})[k] = per[L, k]
    return dict(out)


def _along(pts, step):
    """Points along a polyline every `step` (and its last point), each with the length from its start."""
    out, run = [], 0.0
    for a, b in zip(pts, pts[1:]):
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(math.ceil(ln / step)))
        for i in range(k):
            out.append(((a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k), run + ln * i / k))
        run += ln
    out.append((tuple(pts[-1]), run))
    return out


def lone(pa, pb, limit, step=None):
    """Issue 160: how far each of a pair's two tracks runs alone. pa, pb: the two polylines from the pad or via to the
    track end; limit: the largest centre distance that counts as together (PAIR_TOL times the pair's pitch). The
    tracks are together from the first point of each after which every point of it stays within `limit` of the other
    track. -> (length of a alone, length of b alone, the point where a joins) or None when the two are not together
    at their ends. Any unit: the lengths in the units of the points (step: the sampling, default limit / 20)."""
    step = step or limit / 20.0
    out = []
    for p, q in ((pa, pb), (pb, pa)):
        segs = list(zip(q, q[1:]))
        far = None
        pts = _along(p, step)
        for k, (x, _) in enumerate(pts):
            if min(_pt_seg(x, a, b) for a, b in segs) > limit + 1e-9:
                far = k
        if far == len(pts) - 1:
            return None
        k = 0 if far is None else far + 1
        out.append(pts[k])
    return out[0][1], out[1][1], out[0][0]


def _ball_key(B, name):
    b = B.balls.get(name.split("-")[0])
    return (b.r, b.c, name) if b else (10 ** 6, 0, name)


def _pieces(steps, unit, narrow, wide, min_len, wide_min):
    """A segment of `steps` grid steps (each `unit` grid units long) cut into narrow and wide pieces.

    narrow: [(t0, t1)] in 0 .. 1 where the wide width is not clear. A narrow piece is at least min_len long, a wide one
    at least wide_min (else narrow); a segment too short for a cut is one piece. -> [(k0, k1, is_wide)] in steps."""
    if not narrow:
        return [(0, steps, True)]
    need = lambda ln: int(math.ceil(ln / unit - 1e-9))
    iv = sorted((max(0, int(math.floor(t0 * steps)) - 1), min(steps, int(math.ceil(t1 * steps)) + 1)) for t0, t1 in narrow)
    merged = []
    for a, b in iv:
        if merged and a <= merged[-1][1] + need(wide_min):   # the wide piece between them would be too short
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out = []
    for a, b in merged:
        if b - a < need(min_len):                            # a narrow piece of the shortest length, about its middle
            mid = (a + b) // 2
            a = max(0, min(mid - need(min_len) // 2, steps - need(min_len)))
            b = min(steps, a + need(min_len))
        if a < need(wide_min):
            a = 0
        if steps - b < need(wide_min):
            b = steps
        if out and a <= out[-1][1] + need(wide_min):
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    pieces, at = [], 0
    for a, b in out:
        if a > at:
            pieces.append((at, a, True))
        pieces.append((a, b, False))
        at = b
    if at < steps:
        pieces.append((at, steps, True))
    return pieces


def _neck_at(geo, narrow, min_len, wide_min, whole=False, at=None):
    """Issue 177: where one track turns from narrow to wide, once. geo: its segments in order from its pad or via
    outward, each (steps, grid units per step); narrow: per segment the parts (t0, t1) where the wide width is not
    clear. The narrow width up to the end of the last such part (and not before `at`), the wide one from there on;
    the narrow piece of the segment it falls in at least min_len (else longer), the wide one too (else the whole
    segment narrow); a wide part shorter than wide_min in all, or `whole` (a pair unit's track before its pair_width
    starts) with any such part: narrow all the way. -> (segment, step) of the change, or None: wide all the way."""
    k = c = None
    for i, nw in enumerate(narrow):
        if nw:
            k, c = i, min(geo[i][0], int(math.ceil(max(t1 for _, t1 in nw) * geo[i][0])) + 1)
    if at is not None and (k is None or at > (k, c)):
        k, c = at
    if k is None:
        return None
    end = (len(geo) - 1, geo[-1][0])
    if whole:
        return end
    st, u = geo[k]
    need = int(math.ceil(min_len / u - 1e-9))
    if 0 < c < need:
        c = min(st, need)
    if st - c < need:
        c = st
    if (st - c) * u + sum(s_ * u_ for s_, u_ in geo[k + 1:]) < wide_min:
        return end
    if c == 0:
        return (k - 1, geo[k - 1][0]) if k else None
    return (k, c)


def _settle(geo, cut, d, min_len, wide_min):
    """Issue 188: a small supply's turn to its class width moved `d` grid units further out along its track (from the
    end of its last tight place, _neck_at), the pieces at either side at least min_len, a class-width part shorter than
    wide_min in all: thin to the end. -> (segment, step)."""
    k, c = cut
    end = (len(geo) - 1, geo[-1][0])
    while True:
        st, u = geo[k]
        room = (st - c) * u
        if d <= room or k == len(geo) - 1:
            c = min(st, c + int(math.ceil(d / u - 1e-9)))
            break
        d -= room
        k, c = k + 1, 0
    st, u = geo[k]
    need = int(math.ceil(min_len / u - 1e-9))
    if 0 < c < need:
        c = min(st, need)
    if 0 < st - c < need:
        c = st
    if (st - c) * u + sum(s_ * u_ for s_, u_ in geo[k + 1:]) < wide_min:
        return end
    if c == 0:
        return (k - 1, geo[k - 1][0]) if k else cut
    return (k, c)


def _pieces_at(geo, cut):
    """Issue 177: a track's segments cut at (segment, step) (None: wide all the way) -> per segment [(k0, k1, is_wide)]."""
    if cut is None:
        return [[(0, st, True)] for st, _ in geo]
    k, c = cut
    return [[(0, st, False)] if i < k else [(0, st, True)] if i > k else
            [(0, c, False)] + ([(c, st, True)] if c < st else []) for i, (st, _) in enumerate(geo)]


def _neck(geo, narrow, W, min_len, wide_min):
    return _pieces_at(geo, _neck_at(geo, narrow, min_len, wide_min))


def _point_at(its, cut):
    """Issue 177: the point of a track (its segments [(net, a, b)]) at (segment, step)."""
    k, c = cut
    a, b = its[k][1], its[k][2]
    st = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
    return (a[0] + (b[0] - a[0]) * c / st, a[1] + (b[1] - a[1]) * c / st)


def _along_at(its, p):
    """Issue 177: (segment, step) of the point of a track nearest to p (on a tie the later one, rounded outward)."""
    best = None
    for i, (_, a, b) in enumerate(its):
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        t_ = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        d = math.hypot(p[0] - a[0] - t_ * dx, p[1] - a[1] - t_ * dy)
        st = max(abs(dx), abs(dy))
        if best is None or d <= best[0] + 1e-9:
            best = (d, (i, min(st, int(math.ceil(t_ * st - 1e-9)))))
    return best[1]


# ---------------------------------------------------------------------------------------------------- product, report
def build(P, assignment):
    if assignment.get("tool") != "planning.fanout.assign":
        raise data.FanError("the assignment is not a product of planning.fanout.assign")
    prod = {"tool": "planning.fanout.geometry", "version": VERSION, "assign_version": assignment.get("version"), "bga": {}}
    for ref, B in P.bgas.items():
        if ref not in assignment["bga"]:
            raise data.FanError("the assignment has no BGA %s: run the assignment again" % ref)
        prod["bga"][ref] = draw_bga(P, B, assignment["bga"][ref])
    return prod


def dumps(prod):
    """The product as JSON text: one via, one track, one track end per line (a diff of two runs reads item by item)."""
    j = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)
    o = ["{"]
    for k in sorted(k for k in prod if k != "bga"):
        o.append(" %s: %s," % (j(k), j(prod[k])))
    o.append(' "bga": {')
    refs = sorted(prod["bga"])
    for ref in refs:
        D = prod["bga"][ref]
        o.append("  %s: {" % j(ref))
        keys = sorted(D)
        for k in keys:
            end = "" if k == keys[-1] else ","
            if k in ("vias", "tracks", "problems", "pairs") and D[k]:
                o.append("   %s: [\n" % j(k) + ",\n".join("    " + j(v) for v in D[k]) + "\n   ]" + end)
            elif k == "capacitors":                          # issue 76: one capacitor per line
                o.append('   "capacitors": {\n' + ",\n".join(
                    ('    %s: [\n' % j(kk) + ",\n".join("     " + j(v) for v in D[k][kk]) + "\n    ]") if kk == "placed" and D[k][kk]
                    else '    %s: %s' % (j(kk), j(D[k][kk])) for kk in sorted(D[k])) + "\n   }" + end)
            elif k == "stubs" and D[k]:
                o.append('   "stubs": {\n' + ",\n".join("    %s: %s" % (j(n), j(v)) for n, v in D[k].items()) + "\n   }" + end)
            else:
                o.append("   %s: %s%s" % (j(k), j(D[k]), end))
        o.append("  }" + ("" if ref == refs[-1] else ","))
    o.append(" }")
    o.append("}")
    return "\n".join(o) + "\n"


KIND = {"clearance": "间距不足", "hole": "孔到线不足", "short": "线段太短", "angle": "线形", "capacity": "通道超容量", "cell": "格内的折线排不开",
        "pair": "差分对不同层或不同出", "exit": "线头", "tie": "选中的连线画不下", "corner": "同网络的线交叉或成 90° 以内的角",
        "pair_gap": "差分对的间隙不对", "plan": "挡住只规划的球的计划", "lattice": "格网有正交球到球线或断头",
        "steps": "差分对的线变了线宽", "caps": "背面电容的焊盘、短线或外框碰到别的铜", "fill": "补的过孔放不下",
        "neck": "电源块里有过孔到球区边的最宽通路不到 neck", "width": "必须的自定线宽（[[width]] must）没画到"}


def report(P, prod):
    from Tools.KiCadDesignTools.planning.fanout import neck as neck_mod
    o = []
    w = o.append
    w("BGA 扇出：几何步（planning.fanout.geometry）")
    w("数据 %s；几何 %s" % (os.path.basename(P.fan_path), os.path.basename(P.geo_path)))
    for ref in prod["bga"]:
        D = prod["bga"][ref]
        T, v = D["totals"], D["values"]
        w("")
        w("== %s：%d × %d 位，球距 %g；规则区 %s %s（相对 BGA 中心）" % (ref, D["cols"], D["rows"], D["pitch"], D["area"]["name"], D["area"]["rect"]))
        w("取值：线 %g%s，间距 %g，过孔 %g / %g，孔到铜 %g；狗骨（电源和地）%g，“井”字 %s；线头伸出规则区 %g，最短线段 %g" % (
            v["track"], ("（单根线窄处 %g，track_min）" % v["track_min"] if "track_min" in v else "") +     # issue 171
            ("（空处 %g）" % v["wide"] if v["wide"] else ""), v["clearance"], v["via"], v["hole"], v["hole_clearance"], v["bone"],
            "%g" % v["tie"] if v["tie"] else "不画", v["stub"], v["min_seg"]))
        if v.get("pair_width"):                              # issue 167
            w("差分对成对走的一段：线宽 %g，中心距 %g%s" % (v["pair_width"], v["pair_pitch"], "（低于规则区最窄的线宽 %g：规则文件要给差分对放行，"
                                                                "否则 DRC 报线宽）" % v["track"] if v["pair_width"] < v["track"] - 1e-9 else ""))
        w("线头：%d / %d；各层 %s；各边 %s" % (T["ends"], T["movers"], "，".join("%s %d" % kv for kv in T["by_layer"].items()),
                                       "，".join("%s %d" % kv for kv in T["by_side"].items())))
        w("过孔 %d 个（全部在过孔位上），狗骨 %d 条%s；“井”字连线画了 %d 条，没画 %d 条" % (
            T["vias"], T["bones"], "（%d 条因间距改用线宽）" % len(D["bones_narrowed"]) if D["bones_narrowed"] else "", T["ties"], T["ties_skipped"]))
        w("出线长度：窄线 %.3f mm，宽线 %.3f mm；线段 %d 段" % (T["lead_mm"]["narrow"], T["lead_mm"]["wide"], T["segments"]))
        for net, f in (D.get("fill") or {}).get("nets", {}).items():      # issue 187
            w("补的过孔（fill）%s：%d 个（过孔 %d → %d）；2 × 2 块中心有孔 %d → %d / %d 块" % (
                net, f["added"], f["before"], f["after"], f["blocks_before"], f["blocks_after"], f["blocks"]))
        if D.get("power"):                                   # issue 196
            neck_mod.report(w, D["power"])
        if "ties_chosen" in T:                             # issue 153
            w("分配步选中的“井”字连线 %d 条（必须画出）；只要过孔的球 %d 个、画了过孔 %d 个；只规划的球 %d 个（不画）" % (
                T["ties_chosen"], T["via_only"], T["via_only_drawn"], T["plan_only"]))
        if D.get("spacing"):                                 # issue 161
            sp = D["spacing"]
            w("线到线：偏好间距 %g（[geometry] space），最小 %s；出线长度 %.3f mm 里贴着规则间距的占 %.1f%%，小于偏好间距的占 %.1f%%" % (
                sp["space"], sp["least"], sp["lead_mm"], 100 * sp["at_min"], 100 * sp["below_space"]))
            if sp.get("layers"):                             # issue 175
                w("线到线小于偏好间距的长度占比（每层，球区内 / 全部）：" + "；".join(
                    "%s %.1f%% / %.1f%%" % (L, 100 * q["below_space_field"], 100 * q["below_space"]) for L, q in sp["layers"].items()))
        if D.get("narrow"):                                  # issue 173
            w("窄段（比想要的线宽窄；差分对的 pair_width 不算）：" + "；".join(
                "%s 占出线长度 %.1f%%，%d 根有窄段，窄段结束点到区边中位 %s mm" % (
                    L, 100 * q["share"], q["leads_narrow"], "%g" % q["end_to_edge"] if q["end_to_edge"] is not None else "-")
                for L, q in D["narrow"].items()))
        if D.get("widths"):                                  # issue 279
            w("自定线宽（[[width]]）：" + "；".join(
                "%s %s %g%s：%s" % (n, r["net"], r["width"], "（必须）" if r["must"] else "", "没有线头" if r.get("left") else
                                   "出线 %.3f mm，达到线宽 %.3f mm，窄于线宽 %.3f mm（规则区内 %.3f），最窄 %g%s" % (
                                       r["lead_mm"], r["at_width_mm"], r["below_mm"], r["field_below_mm"], r["narrowest"],
                                       "；狗骨 %.3f mm，窄于线宽 %.3f mm" % (r["bone"]["mm"], r["bone"]["below_mm"]) if r.get("bone") else ""))
                for n, r in D["widths"].items()))
        if D.get("steps"):                                   # issue 177
            K_ = {"signal": "单根信号", "pair": "差分对", "track": "[[track]]"}
            w("线宽变化（每层每类：线数，变化点，一根最多，变化的线上最短的一段 mm）：" + "；".join(
                "%s %s %d 根 %d 处 最多 %d %s" % (L, K_.get(k, k), q["leads"], q["changes"], q["max"], "%g" % q["shortest"] if q["shortest"] is not None else "-")
                for L, by in D["steps"].items() for k, q in by.items()))
            ln_ = D["lanes"]
            w("差一点够宽的线道挪开（上限 %g，[geometry] lane_shift）：%d 条缝、%d 根线，最多挪 %g mm" % (ln_["shift"], ln_["strips"], ln_["tracks"], ln_["max"]))
        if (D.get("practice") or {}).get("small"):           # issue 178
            S_ = D["practice"]["small"]
            A_ = S_["all"]
            w("宽线出的小电源：%d 球，出去 %d（宽线 %d、细线 %d、并线 %d）；球区内 %.3f mm，达到 [[track]] width 的占 %s；各层 %s；"
              "出口线宽中位 %s，放到 exit_width 的 %d 根" % (
                  A_["balls"], A_["out"], A_["wide"], A_["thin"], A_["joined"], A_["field_mm"],
                  "%.1f%%" % (100 * A_["at_width"]) if A_["at_width"] is not None else "-",
                  "，".join("%s %.3f mm" % kv for kv in A_["layers"].items()) or "-", A_["exit_median"], A_["exit_full"]))
            for net, r in S_["nets"].items():
                w("  %s：%d 球（宽 %d、细 %d、并 %d），球区内 %.3f mm（%s），达到 %g 的占 %s；出口 %s" % (
                    net, r["balls"], r["wide"], r["thin"], r["joined"], r["field_mm"], "，".join("%s: %.3f" % kv for kv in r["widths"].items()),
                    r["width"], "%.1f%%" % (100 * r["at_width"]) if r["at_width"] is not None else "-", " / ".join("%g" % x for x in r["exit"]) or "-"))
        if (D.get("practice") or {}).get("small_first"):     # issue 188
            for line in small_first_lines(D["practice"]["small_first"]):
                w(line)
        for net, m in D.get("mesh", {}).items():          # issue 161
            if "on_lattice" in m:                            # issue 179
                w("焊盘层 45° 格网（mesh = \"lattice\"）%s：%d 个球连成 %d 块，最大一块 %d 球；格线 %d 段，到邻球过孔 %d 段，"
                  "去掉断头 %d 段、孤岛 %d 段%s" % (net, m["balls"], m["pieces"], m["largest"], m["edges"], m["to_via"], m["loose"],
                                            m["islands"], "；细直线 %d 条" % m["links"] if "links" in m else ""))
                w("  格线上的长度占比 %.1f%%（球区内 %.3f mm），正交球到球 %d 条，比 tie 细的 %.3f mm；各线宽 %s；星形交点 过孔位 %d、"
                  "空球位 %d；每球出线数 %s%s" % (
                      100 * m["on_lattice"], m["field_mm"], m["ortho"], m["thin_mm"], "，".join("%s %s mm" % kv for kv in m["widths"].items()),
                      m["stars"]["site"], m["stars"]["position"], "，".join("%s 根 %d 球" % kv for kv in m["per_ball"].items()),
                      "；没接上最大一块的球：%s" % "，".join(m["unjoined"]) if m.get("unjoined") else ""))
                continue
            w("焊盘层连成网（mesh）%s：%d 个球连成 %d 块，最大一块 %d 球；连线 %d 条（其中斜穿空孔位 %d 条）" % (
                net, m["balls"], m["pieces"], m["largest"], m["ties"], m["diagonals"]))
        if D.get("bent") is not None:                        # issue 264
            bt = D["bent"]
            w("格网外的过孔（空球位、走廊中点）的狗骨在角位拐弯：%d 条（空球位 %d、中点 %d），保留直线 %d 条；细直线改两段 45° %d 条，"
              "保留 %d 条" % (len(bt["bones"]), sum(1 for x in bt["bones"] if x["kind"] == "position"),
                           sum(1 for x in bt["bones"] if x["kind"] == "midpoint"), len(bt["kept"]), len(bt["links"]), len(bt["links_kept"])))
            for x in bt["kept"]:
                w("  保留直线 %s %s %s：%s" % (x["ball"], x["net"], x["site"], x["why"]))
            for x in bt["links_kept"]:
                w("  保留细直线 %s %s：%s" % (x["link"], x["net"], x["why"]))
        if D.get("small_line") is not None:                  # issue 265
            sl = D["small_line"]
            th = sl["thin"]
            mmA = sum(x["mm"] for x in th if x["class"] == "A")
            mmB = sum(x["mm"] for x in th if x["class"] == "B")
            w("小电源细于 %g 的段：%d 段 %.3f mm；A（小电源一级按档宽铺的步）%d 段 %.3f mm，B（一级本来就细或没铺）%d 段 %.3f mm；"
              "线在自己通道里挪开 %d 处%s" % (SMALL_THIN, len(th), mmA + mmB, sum(1 for x in th if x["class"] == "A"), mmA,
                                         sum(1 for x in th if x["class"] == "B"), mmB, len(sl["moved"]),
                                         "，挪了又退回 %d 处" % len(sl["back"]) if sl["back"] else ""))
            for x in th:
                w("  %s %s %s %s %s -> %s %.4f mm 宽 %g 第 %d 步：%s%s" % (x["class"], x["ball"], x["net"], x["layer"], x["a"], x["b"], x["mm"], x["w"], x["step"], x["why"],
                                                                    "；仍细：%s" % x["left"] if x.get("left") else ""))
            for x in sl["back"]:
                w("  退回 %s %s：%s" % (x["ball"], x["layer"], x["why"]))
        if D["left"]:
            w("没有线头的球（%d）：%s" % (len(D["left"]), "，".join(D["left"])))
        if D["not_drawn"]:
            w("没有画的线（%d）：%s" % (len(D["not_drawn"]), "；".join("%s %s：%s" % (x["ball"], x["net"], x["why"]) for x in D["not_drawn"])))
        if D["no_via"]:
            w("没有过孔的电源或地球（分配步列出的，%d）：%s" % (len(D["no_via"]), "，".join(D["no_via"])))
        if D["pairs"]:
            w("差分对 %d 对：线头相邻 %d 对，同层同边但不相邻 %d 对，不同层或不同出 %d 对%s" % (
                T["pairs"], T["pairs_beside"], sum(1 for p in D["pairs"] if p["ok"] and not p["beside"]), T["pairs_split"],
                "；有线宽变化的 %d 对" % T["pairs_stepped"] if "pairs_stepped" in T else ""))      # issue 181
            for p in D["pairs"]:
                if "unit" in p:                              # issue 160: every pair, as drawn
                    w("  %s（%s / %s）：%s %s，%s；未并行 %s；线头中心距 %s%s" % (
                        p["pair"], p["balls"][0], p["balls"][1], "/".join(sorted(set(p["layer"] or ["-"]))), "/".join(sorted(set(p["side"] or ["-"]))),
                        "成对出" if p["unit"] else "拆开出（%s）" % product.WHY.get(p["why"], p["why"]),
                        "%.3f / %.3f mm（并上于 %s）" % (p["uncoupled"][0], p["uncoupled"][1], p["join"]) if p["uncoupled"] else "两根到线头也没并上",
                        "%.4f" % p["gap"] if p["gap"] is not None else "-", "，中间夹着 " + "、".join(p["between"]) if p["between"] else ""))
                    if p.get("widths"):                      # issue 181: one width per track
                        w("    线宽：%s %s，%s %s" % (p["balls"][0], " → ".join("%g" % x for x in p["widths"][0]) or "-",
                                                p["balls"][1], " → ".join("%g" % x for x in p["widths"][1]) or "-"))
                    if "field" in p:                         # issue 167
                        F_ = p["field"]
                        w("    球区里：线宽 %g，间隙 %g%s" % (F_["width"], F_["gap"], "；退回线宽加间距 %.3f mm（%s 这条缝放不下）" % (
                            F_["back_mm"], F_["back_at"]) if F_["back"] else "，全程没有退回"))
                elif p["ok"] and not p["beside"]:
                    w("  不相邻：%s（%s，%s）%s %s，两线头相距 %.4f" % (p["pair"], p["balls"][0], p["balls"][1], p["layer"][0], p["side"][0], p["gap"]))
        if D["ties"]["skipped"]:
            why = collections.Counter(("异网络过孔" if "via" in x["why"] else "走线" if "track" in x["why"] else "焊盘") for x in D["ties"]["skipped"])
            w("没画的“井”字连线按原因：%s" % "，".join("%s %d 条" % kv for kv in sorted(why.items())))
        if D["problems"]:
            w("自查：%d 处（%s）" % (len(D["problems"]), "，".join("%s %d" % (KIND.get(k, k), n) for k, n in T["problems"].items())))
            for p in D["problems"]:
                w("  [%s] %s%s" % (p["kind"], p["text"], "（%.4f, %.4f）" % tuple(p["pos"]) if p["pos"] else ""))
        else:
            w("自查：通过（异网络铜的间距、孔到线、最短线段、45° 拐角、通道容量）")
    w("")
    w("口径：坐标相对 BGA 中心、0.1 µm 网格；线头的位置和顺序以本文件为准（分配步的 exit 是模型的估计）。板子上的结论由扇出检查读板子给。")
    return "\n".join(o) + "\n"


def failures(prod):
    return sum(len(D["problems"]) + len(D["left"]) + len(D["not_drawn"]) + len(D["no_via"]) for D in prod["bga"].values())


def run(board_dir, fan=None, assignment=None, out=None, quiet=False, write=True):
    """-> (exit code, product, report text). Writes fan_geom.json / .txt into `out` (default: the folder of fan.toml's
    products, the board folder or its core block)."""
    P = data.load(board_dir, fan)
    path = assignment or os.path.join(P.home, "fan_assign.json")
    try:
        A = json.load(open(path, encoding="utf-8")) if isinstance(path, str) else path
    except FileNotFoundError:
        raise data.FanError("no assignment %s (planning.fanout.assign writes it)" % path)
    prod = build(P, A)
    text = report(P, prod)
    out = out or P.home
    if write:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "fan_geom.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(dumps(prod))
        with open(os.path.join(out, "fan_geom.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    if not quiet:
        for ref, D in prod["bga"].items():
            T = D["totals"]
            print("%s: %d / %d track ends (%s), vias %d, ties %d (+%d left out); findings %d, not drawn %d" % (
                ref, T["ends"], T["movers"], ", ".join("%s %d" % kv for kv in T["by_layer"].items()), T["vias"], T["ties"],
                T["ties_skipped"], len(D["problems"]), len(D["not_drawn"])))
            for p in D["problems"][:20]:
                print("  [%s] %s" % (p["kind"], p["text"]))
        if write:
            print("wrote %s (.json, .txt)" % os.path.join(out, "fan_geom").replace("\\", "/"))
    return (1 if failures(prod) else 0), prod, text


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    opt = lambda k: argv[argv.index(k) + 1] if k in argv else None
    try:
        code, _, _ = run(argv[0], fan=opt("--fan"), assignment=opt("--assign"), out=opt("--out"))
    except data.FanError as e:
        print("fan.toml: %s" % e)
        return 2
    return code


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
