"""Build driver: one board folder, one step; the board's data is <board dir>/board.toml.

    python -m Tools.KiCadDesignTools.build <board dir> <step> [--out DIR] [--skip-match] [--upto GROUP] [--stage N] [--no-render] [--dry-run] [--no-wait]
    python -m Tools.KiCadDesignTools.build <board dir> fanout [--only SUB | --from SUB] [--upto SUB] [--force] [--bga U2,U3] [--dry-run] [--no-wait]
    python -m Tools.KiCadDesignTools.build <board dir> fanout --from STAGE [--state resumed] [--accept NAMES] [--bga U1] [--upto SUB]
    python -m Tools.KiCadDesignTools.build <board dir> compare <out A> <out B>
    python -m Tools.KiCadDesignTools.build init NAME [--from DIR] [--parent DIR] [--dry-run]

Run it from the repository root, with KiCad's python (D:\\KiCad\\bin\\python.exe) or any Python >= 3.11; every tool
it starts runs under KiCad's python (Tools.KiCadDesignTools.core.paths.KICAD_PY), the Tools modules as `python -m Tools.KiCadDesignTools.<...>` from the
repository root. Reports go to <out>/<step folder>/, <out> = <board dir>/out unless --out is given.

  project     the project file, the derived and made footprints, the board's layer table (project.make_project)
  rules       project, rule fixture board, canary, rule matching on the board (--skip-match: left out, run `checks`
              once at the end), length-window rules
  sch         schematic: generate, upgrade, ERC, netlist, PDF (schematic.build); the ERC gate (schematic.erc_gate: no
              message, or exactly [schematic] erc_expected's); netlist checks (schematic.check; the single-pin nets
              against [schematic] single_pin_nets when given); kicad-happy review; the step's exit code is the
              checks' (the first non-zero of sch_check, erc_gate)
  pcb-update  the sch step's netlist into the board (schematic.net2pcb, KiCad's "Update PCB from Schematic"): missing
              footprints added, changed ones replaced in place, values and pad nets refreshed, placed positions kept;
              the project file first (the empty board when there is none) and again after the save
  layout      DESIGN.md's table 本板取值 first (project.spec_check, with --stage N passed on: the board checked as done
              up to stage N of its spec, a pending value due by then fails; stops on exit 1), placement (placement.place,
              place.toml), the line-order sketch on a copy ([layout] sketch), placement / escape / copper-sketch checks,
              measured trials (placement.layout_probe, [probe]); required: [layout] decap_limit, [power] ground; the
              sketch (escape runs then on the placed board), the copper sketch ([copper] sketch) and [probe] optional
  fanout      the BGA fan-out stage on a board that has no [[route.group]] yet (issue 276; PROC-22: before the layout of
              the other parts), its sub-steps in order, each only when it is out of date: dump (planning.bga_dump,
              KiCad's python: geo.json where fan.toml `geo` names it), plan (planning.fanout.plan, only with a
              [[bga.<ref>.supply]]), assign, geometry (the solver's Python: PCB_SOLVER_PY, else this one with scipy,
              else python on PATH), draw (zone fills dropped, the fan-out's own copper stripped, planning.fanout.draw
              --check, which places the back-side parts first: what the route step does for the fan-out, nothing of
              the groups), drc (refill, save, DRC, the project file again), check (planning.fanout.check). Out of date:
              no product, its last run did not run through, or an input newer than its product and with other content
              than it read (FanStage, out/fanout/state.json); the step's own writes never make an earlier sub-step out
              of date; a skipped one says "up to date" and why. --only SUB / --from SUB [--upto SUB]: those run
              whether out of date or not; --upto SUB alone ends the range; --force: every one in the range. A sub-step
              exiting with its verdict (assign 1 / 3, geometry 1, plan 1, check 1, drc 1 = a hard DRC type) lets the
              later ones run; one that does not run through stops those that need its product. A crashed assign (exit 4,
              or no product written whatever it exited with; issue 318): the step says that no product was made, the
              earlier one and its record stay as they were. Products where they
              are (beside fan.toml); logs, drc.json, fanout_check.txt / .json, summary.json under out/fanout/
              (assign.progress.log: assign's lines while its worker runs, appended, issue 301; watch it). Its
              lines end with one per BGA and one for the DRC and the check; exit 0 only when every sub-step of the
              range holds, else the first failing one's code. Pre-flight: fan.toml, place.toml [rule_areas] and a
              rule file in step with it (else: run the project step); no [[route.group]] needed. It does not stop on
              another kicad-cli running (it queues like core.heavy). --bga U2,U3 (issue 291): the assign sub-step
              runs (asked for) and solves only those BGAs, the others kept from the existing fan_assign.json
              (planning.fanout.assign --bga: refused, exit 2, when a kept BGA's data are not those its result was
              solved with); dump and plan run when out of date as always (per board; a kept BGA whose part of
              their products changed is refused by that check), geometry, draw, drc and check after it as usual on
              the merged product. state.json records the partial solve (assign's `bga`: solved, kept, unchecked);
              its inputs are recorded as for any run, so the next plain run takes assign as up to date. A --bga
              assign that does not run through leaves the product and its record as they were. When assign is out
              of date without --bga, a line says which BGAs' data changed (their fingerprints, a hint only).
              --from level2 / level3 / paths / window / product, or U1:level3 (issue 310): a stage of the solve instead
              of a sub-step: assign starts again from the state saved before that stage (out/fanout/stages/, written by
              every assign; planning.fanout.stages; --state resumed: the states of an earlier such run), then the
              sub-steps after it (--upto assign: only it). The result is marked and the check fails it: for trials
  copper      placement, pours, the power groups ([[copper.group]], optional) on the board and on the line-order
              sketch copy ([layout] sketch, needed with power groups), refill, measures, plane slots (on the sketch
              copy, else the board), pictures, table (its general part on every board, the power-group part with
              [copper.table] part_a; issue 77)
  route       every [[route.group]] stripped, placement, pours, the BGA fan-out drawn (when the board has a
              fan_geom.json: planning.fanout.draw, after the geometry is drawn again and compared with it), the groups
              rebuilt in order (--upto GROUP: only up to
              that one), the length-window rules from the routed lengths (len_rules; not with --upto), refill, DRC,
              measures, plane slots, escape check, BGA fan-out check (when the board has a fan.toml), core-area
              supply check (when board.toml has [supply_check]), canary, pictures, placement check, table
  finish      after every route: fiducials, inner pours and clean-up, stitching, silkscreen, teardrops, final DRC with
              schematic parity, canary, pictures (FINISH_BOARD=<copy> runs it on a copy, as build.sh did)
  checks      every rule of the rule file matches something (one DRC per rule, one at a time: about 30 minutes)
  publish     release pictures with net names (views.publish, [publish])
  all         the steps of board.toml [build] all in order (the H743 board: rules, sch, route, finish), by default
              project, rules, sch, pcb-update, layout, copper, route, finish: a board from its data files alone
  compare     compare_runs on two out trees, and board_diff on the board copies they hold (<name>.kicad_pcb)
  init NAME   a new board folder <parent>/NAME (parent: the repository root, or --parent, a folder inside the
              repository: board folders are imported as packages) from a template folder: by default the skeleton
              templates/skeleton (every data file, DESIGN.md, OPEN.md, TOOLS.md with their format and required keys,
              each key a commented line saying what it is, no part, net or coordinate); --from DIR copies another
              board folder whole, content included (--from templates/demo_board: the demo board, which `regress
              --board demo` builds). No out/, no generated KiCad files (those come from the steps); file names and
              the text of the data files with the template's board name (and folder path) replaced by NAME, except
              the core block's folder core/, copied byte for byte (issue 71). Then the
              data are filled in and `all` builds it (project, rules, sch, pcb-update, layout, copper, route, finish)

Before a step runs anything (--dry-run too) the driver checks the board's data for what the step needs (NEEDS: keys of
board.toml and the other data files, files they name, the schematic's page modules) and stops with exit 2 listing all
that is missing ("step <name>: missing ..."); `all` checks every step first and runs none when one lacks something.
A step that works on the board file stops the same way when there is none yet. A value a step's own code needs and
the list does not name stops the step with its name ("step <name> stopped: ..."), not a traceback.

Every step first looks for KiCad's lock files in the board folder (hidden ones too) and stops when one is there,
runs below normal priority on four cores and holds the machine-wide heavy lock; every child goes through
Tools.KiCadDesignTools.core.heavy.run (below normal, four cores, the lock, a pause of heavy.GAP seconds after the
previous heavy command, PCB_HEAVY_GAP), so that only one KiCad process runs at a time. --dry-run prints the commands
instead of running them. When another run holds the heavy lock the step queues: it waits up to heavy.WAIT seconds
(PCB_HEAVY_WAIT), saying who holds it, and runs when the lock is free; at the limit, or at once with --no-wait, it
exits 75 (heavy.BUSY: nothing ran), its last line "no heavy lock after ...". A kicad-cli running while the step holds
the lock (one outside the lock) stops it with exit 2 (not the fanout step: issue 276).

Every step calls Tools modules only, with the board folder as their first argument where they read board data
(stage 3 of the consolidation); the commands and their order are those of stm32h743_sdram/build.sh, except that the
route step runs len_rules itself (R3).

A step stops at the first child that fails and returns its exit code ("step <name> stopped: ..."): a non-zero exit
(a timeout: 124) or an expected output missing (a refill's DRC report: 3). A child whose exit code is a verdict
(findings) does not stop the step; its code is reported in the step's last line, as build.sh did: the rule fixture,
the canary, rule matching, len_rules, the schematic checks, the ERC gate and kicad-happy, the line-order sketch builds, the groups'
builds (their findings go to the tables), place_check, escape_check, the fan-out check, the supply check, the layout step's sketch check, the tables, the
finish step's clean-up (exit 10: keep-outs added, refill and run again) and the 3D renders.
"""
import json, os, re, shutil, sys, time, collections

from Tools.KiCadDesignTools.core import config, heavy, paths

STEPS = ("project", "rules", "sch", "pcb-update", "layout", "fanout", "copper", "route", "finish", "checks", "publish",
         "all", "compare", "init")
# `all` on a board without [build] all: a new board from its data files, init to the finished board
ALL = ("project", "rules", "sch", "pcb-update", "layout", "copper", "route", "finish")
PROJECT = "Tools.KiCadDesignTools.project.make_project"      # the project file, after every SaveBoard too
SPEC_CHECK = "Tools.KiCadDesignTools.project.spec_check"     # DESIGN.md's table 本板取值 against the profile and the data
PLACE = "Tools.KiCadDesignTools.placement.place"             # every part from <board dir>/place.toml
BOARDTEXT = "Tools.KiCadDesignTools.core.boardtext"          # unfill / strip / orphans (text edits of the board file)
SLOTS = "Tools.KiCadDesignTools.copper.plane_slots"          # plane slots, cut-off vias, feed necks ([copper.slots])
COPPER_TABLE = "Tools.KiCadDesignTools.copper.copper_table"  # the copper step's table ([copper.table])
COPPER_VIEW = "Tools.KiCadDesignTools.views.copper_view"     # pictures of the filled copper ([copper_view])
ROUTE_TABLE = "Tools.KiCadDesignTools.analysis.route_table"  # the route step's table ([route.table])
PUBLISH = "Tools.KiCadDesignTools.views.publish"             # release pictures with net names ([publish])
FANOUT_CHECK = "Tools.KiCadDesignTools.planning.fanout.check" # the BGA fan-out read from the board (fan.toml)
FANOUT_DRAW = "Tools.KiCadDesignTools.planning.fanout.draw"   # the fan-out's geometry (fan_geom.json) onto the board
SUPPLY_CHECK = "Tools.KiCadDesignTools.copper.supply_check"  # each supply ball's ways to the board edge ([supply_check])
FANOUT_GROUP = "fanout"                                      # planning.fanout.draw's group in <board>.busroute.json
NET2PCB = "Tools.KiCadDesignTools.schematic.net2pcb"         # netlist into the board (pcb-update)
ERC_GATE = "Tools.KiCadDesignTools.schematic.erc_gate"       # the ERC report against [schematic] erc_expected (sch)
INIT_FROM = "templates/skeleton"                             # init's default template folder: structure, no content
# What a step cannot run without, checked before it runs anything (also with --dry-run): board.toml keys (dotted) and
# "<file>:<key>" in another data file of the board folder ("<file>:" alone: the file). Missing = absent, "" or an empty
# table; NONEMPTY keys also when an empty list. A key whose value is a file of the board folder (FILE_KEYS) needs the
# file too. WHEN: keys needed only when the board has the first one (its optional parts). The products of earlier steps
# (the board file, the netlist) are checked when the step runs, not here. Every key named here has a line in the
# skeleton's data files (templates/skeleton; tests/init checks it).
PROJECT_KEYS = ("board.template", "board.stackup", "board.lib")
NEEDS = {
    "project": PROJECT_KEYS,
    "rules": PROJECT_KEYS + ("rules_cases.py:", "length_groups.json:"),
    "sch": ("board.title", "board.rev", "board.lib", "schematic.pages", "schematic.date", "schematic.power_symbols",
            "schematic.footprints"),
    "pcb-update": PROJECT_KEYS,
    "layout": ("board.profile", "DESIGN.md:", "place.toml:outline.width", "place.toml:outline.height",
               "place.toml:outline.corner_r", "place.toml:parts", "layout.decap_limit", "layout.hole_keepout",
               "layout.hole_refs", "layout.hole_drill_min", "layout.rail", "layout.ic", "layout.cap_refs",
               "layout.decap_max_nf", "layout.silk_height", "layout.silk_refs", "layout.tp_refs", "power.ground"),
    "copper": ("copper.sketch", "copper.skip_areas", "copper.pour_check", "copper.table.nets", "copper.slots.ref_layers",
               "copper.slots.report", "power.ground"),
    "route": ("route.group", "route.table.bus", "copper.sketch", "copper.skip_areas", "copper.pour_check",
              "copper.slots.ref_layers", "power.ground"),
    "finish": ("finish.rest", "finish.clean_passes", "finish.pour_layers", "finish.fiducials.footprint",
               "finish.fiducials.ref_text", "finish.fiducials.ref_offset", "finish.pour.layers", "finish.stitch.via",
               "finish.teardrops.params", "finish.teardrops.skip_boxes", "finish.view.close", "copper.pour_check",
               "copper.slots.ref_layers", "power.ground", "silk.toml:sizes", "silk.toml:place.icon_width",
               "silk.toml:place.pad_silk", "silk.toml:place.silk_gap", "silk.toml:place.body_in", "silk.toml:place.edge",
               "silk.toml:place.item_gap", "silk.toml:place.reach", "silk.toml:mask.fine", "silk.toml:a1.parts",
               "silk.toml:labels.texts", "silk.toml:labels.icons", "silk.toml:title"),
    # issue 276: fan.toml (the board folder's or its core block's) is checked in missing(), with the rule file
    "fanout": ("place.toml:rule_areas.areas",),
    "checks": (),
    "publish": ("publish.work", "publish.out", "publish.view", "publish.px", "publish.close_px", "publish.titles"),
}
WHEN = {
    "layout": (("layout.escape", "escape_check.margin", "escape_check.max_vias", "escape_check.grid",
                "escape_check.plane_nets"),),
    # power groups (routes files that write supply ties and vias, H743 style) are built on the line-order sketch copy
    # too, and the copper table's power-group part needs its keys (issue 77: a board without power groups needs none)
    "copper": (("copper.views", "copper_view"), ("copper.group", "layout.sketch.routes", "layout.sketch.out"),
               ("copper.table.part_a", "copper.table.part_b", "copper.table.rails", "copper.table.no_vias",
                "copper.table.loops", "copper.table.crystal_ground", "copper.table.decap_skip", "copper.table.clusters",
                "copper.table.bga_areas", "layout.decap_limit", "power.bga.gnd_via_max")),
    "route": (("route.views", "copper_view"),),
    # the two lists of issue 205, each optional: when given, its file must be there
    "sch": (("schematic.single_pin_nets", "schematic.single_pin_nets"), ("schematic.erc_expected", "schematic.erc_expected")),
}
NONEMPTY = {"schematic.pages", "schematic.footprints", "route.group", "place.toml:parts", "silk.toml:sizes",
            "place.toml:rule_areas.areas"}
FILE_KEYS = {"copper.sketch", "layout.sketch.routes", "schematic.single_pin_nets", "schematic.erc_expected"}
BOARD_FILE = {"layout", "fanout", "copper", "route", "finish", "checks", "publish"}    # steps that work on the board file
# what init leaves out of the template: the steps' outputs and KiCad's own files (fnmatch patterns on names)
GENERATED = ("out", "__pycache__", "publish", "*-backups", "*.kicad_pcb", "*.kicad_pro", "*.kicad_prl", "*.kicad_sch",
             "*.kicad_sym", "*.pretty", "fp-lib-table", "sym-lib-table", "*.busroute.json", "*.finish.json", "*.pdf",
             "*.lck", "_autosave-*", "fp-info-cache", "#auto_saved_files#")
TEXT = (".toml", ".py", ".json", ".md", ".csv", ".sketch", ".kicad_dru", ".txt")   # init replaces the name in these
KH = os.path.join(os.path.expanduser("~"), ".claude", "plugins", "marketplaces", "kicad-happy", "skills", "kicad", "scripts",
                  "analyze_schematic.py")


def fw(p):
    """Paths as build.sh handed them to the tools (Git Bash turns /e/x into E:/x): forward slashes."""
    return os.path.abspath(p).replace("\\", "/")


# ---------------------------------------------------------------------------------------------------- output filters
def _lines(data, keep):
    parts = data.split(b"\n")
    if parts and parts[-1] == b"":
        parts.pop()
    return b"".join(p + b"\n" for p in parts if keep(p))


def quiet(data):
    """build.sh's quiet(): grep -v "image handler"."""
    return _lines(data, lambda l: b"image handler" not in l)


def q2(data):
    """build.sh's q2() (finish step): the SWIG leak notice cut out, then no "image handler" lines and no empty lines."""
    data = re.sub(rb"swig/python detected a memory leak[^.\n]*found\.", b"", data)
    return _lines(data, lambda l: b"image handler" not in l and len(l) > 0)


def text(data):
    return data.decode("utf-8", "replace").replace("\r\n", "\n")


def grep(data, pattern, invert=False):
    rx = re.compile(pattern)
    return [l for l in text(data).splitlines() if bool(rx.search(l)) != invert]


class Stop(Exception):
    def __init__(self, code, why=""):
        super().__init__(why)
        self.code = code


KEEP = None          # Runner.run(ok=KEEP): any exit code is a verdict of the child, the step goes on
MISSING = 3          # the step's exit code when a child exited 0 but did not write an expected file


# ---------------------------------------------------------------------------------------------------- the runner
class Runner:
    """Runs (or, with dry=True, prints) the commands of one step, one at a time, from the repository root."""

    def __init__(self, dry):
        self.dry = dry

    def show(self, argv, env=None, out=None, append=False, note=""):
        e = " ".join("%s=%s" % (k, _q(str(v).replace("\n", "\\n"))) for k, v in (env or {}).items())
        cmd = " ".join(_q(a) for a in argv)
        red = (" >> " if append else " > ") + _q(out) if out else ""
        print("%s%s%s%s" % (e + " " if e else "", cmd, red, ("   # " + note) if note else ""))

    def run(self, argv, out=None, append=False, filt=None, env=None, timeout=None, note="", ok=(0,), outputs=()):
        """-> (exit code, output bytes after the filter). The output goes to `out` (a file) when given. argv items are
        written with str(): board.toml numbers as build.sh wrote them (27, 28.5, -1).
        ok: the exit codes that let the step go on (KEEP: any); outputs: files the child must write (removed first).
        Otherwise Stop (the step ends with the child's exit code, MISSING when it exited 0)."""
        argv = [str(a) for a in argv]
        if self.dry:
            self.show(argv, env, out, append, note)
            return 0, b""
        # set iteration over strings follows Python's per-process hash seed: escape_check's choice among equivalent
        # layers / partners (and bga_fan's program order) changed from run to run; a fixed seed makes them repeat
        e = {} if "PYTHONHASHSEED" in os.environ else {"PYTHONHASHSEED": "0"}
        e.update({k: str(v) for k, v in (env or {}).items()})
        # below normal priority on four cores, under the heavy lock (the driver holds it: re-entrant), after the gap
        r = heavy.run(argv, stdout=heavy.PIPE, stderr=heavy.STDOUT, env=e, cwd=paths.REPO, timeout=timeout, outputs=outputs)
        data, rc = r.stdout or b"", r.returncode
        if filt:
            data = filt(data)
        if out:
            os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
            with open(out, "ab" if append else "wb") as f:
                f.write(data)
        if (ok is not KEEP and rc not in ok) or r.missing:
            why = ("timed out after %s s" % timeout if r.timed_out else "exit %d" % rc if ok is not KEEP and rc not in ok
                   else "no %s" % ", ".join(r.missing))
            tail = heavy.decode(data).strip().splitlines()[-15:]
            raise Stop(rc or MISSING, "%s: %s%s" % (" ".join(_q(a) for a in argv[:6]), why,
                                                    "".join("\n    " + l for l in tail) + ("\n    (output: %s)" % out if out else "")))
        return rc, data

    def py(self, target, *args, **kw):
        """A Tools module ("Tools.KiCadDesignTools.x.y") or a script file, under KiCad's python."""
        if target.startswith("Tools.KiCadDesignTools."):
            return self.run([paths.KICAD_PY, "-m", target] + list(args), **kw)
        return self.run([paths.KICAD_PY, target] + list(args), **kw)

    def cli(self, *args, **kw):
        return self.run([paths.KICAD_CLI] + list(args), **kw)

    def copy(self, a, b):
        if self.dry:
            print("cp %s %s" % (_q(a), _q(b)))
        else:
            shutil.copyfile(a, b)

    def move(self, a, b):
        if self.dry:
            print("mv -f %s %s" % (_q(a), _q(b)))
        elif os.path.exists(a):
            os.replace(a, b)

    def remove(self, *files):
        if self.dry:
            print("rm -f %s" % " ".join(_q(f) for f in files))
            return
        for f in files:
            if os.path.exists(f):
                os.remove(f)

    def write(self, path, content):
        if self.dry:
            print("echo %s > %s" % (_q(content.rstrip("\n")), _q(path)))
        else:
            with open(path, "w", encoding="utf-8") as f:            # text mode: CRLF on Windows, as tee wrote it
                f.write(content)

    def rest(self, seconds):
        if self.dry:
            print("# rest %d s" % seconds)
        else:
            heavy.rest(seconds)


def _q(s):
    s = str(s)
    return s if s and re.fullmatch(r"[\w@%+=:,./\\-]+", s) else "'" + s.replace("'", "'\\''") + "'"


def echo(lines):
    for l in lines:
        print(l)


# ---------------------------------------------------------------------------------------------------- the steps
class Build:
    def __init__(self, cfg, out_root, dry=False, skip_match=False, upto=None, render=True, stage=None, only=None,
                 start=None, force=False, bga=None, resume=None):
        self.cfg, self.dry, self.skip_match, self.upto, self.render = cfg, dry, skip_match, upto, render
        self.stage = stage                           # --stage: spec_check checks the board as done up to this stage
        self.only, self.start, self.force = only, start, force      # the fanout step's --only, --from, --force
        self.resume = resume                         # ... --from STAGE, --state, --accept (issue 310)
        self.bga = bga                               # the fanout step's --bga (issue 291): the BGAs assign solves
        self.r = Runner(dry)
        self.D = fw(cfg.dir)
        self.N = cfg.name
        self.BRD = self.D + "/" + self.N + ".kicad_pcb"
        self.out_root = fw(out_root)

    # helpers ---------------------------------------------------------------------------------------------------
    def out(self, step):
        folder = self.cfg.get("build.out.%s" % step, step)
        O = self.out_root + "/" + folder
        if not self.dry:
            os.makedirs(O, exist_ok=True)
        return O

    def L(self, text_):
        print(text_)

    def pr(self, data, n=None):
        lines = text(data).splitlines()
        echo(lines if n is None else lines[:n])

    def group(self, name):
        for g in self.cfg.groups:
            if g["name"] == name:
                return g
        raise config.ConfigError("no [[route.group]] named %s" % name)

    def busroute(self, routes, flags, O_group, log, env=None, after=(), ok=(0,)):
        """busroute.build <routes> <flags> --out <O_group> <after> (build.sh's order; build.py takes flags anywhere)."""
        args = [self.D + "/" + routes] + flags + ["--out", O_group] + list(after)
        return self.r.py("Tools.KiCadDesignTools.routing.busroute.build", *args, out=log, env=env, ok=ok)

    def escape(self, board, run, out, append):
        args = [self.D, board]
        for ref in run["refs"]:
            args += ["--ref", ref]
        if run.get("window"):
            args += ["--window"] + list(run["window"])
        # the layers tracks may use: the tool takes the board's signal layers (layer roles) unless the run names its own
        if run.get("layers"):
            args += ["--layers"] + list(run["layers"])
        return args

    def view(self, board, O, v):
        args = [board, O] + list(v["layers"])
        if "scale" in v:
            args += ["--scale", v["scale"]]
        if v.get("window"):
            args += ["--window"] + list(v["window"])
        if v.get("name"):
            args += ["--name", v["name"]]
        if v.get("slots"):
            args += ["--slots", O + "/" + v["slots"]]
        if v.get("via_labels"):
            args += ["--via-labels"]
        rc, data = self.r.py(COPPER_VIEW, self.D, *args, filt=quiet)                       # stops the step on a failure
        if data:
            print(" ".join(text(data).splitlines()) + " ")
        if v.get("rename"):
            a, b = v["rename"]
            self.r.move(O + "/" + a, O + "/" + b)

    def place_check(self, O, show):
        lay = self.cfg.get("layout", {})
        args = [self.BRD]
        if lay.get("allow_under"):
            args += ["--allow-under", ",".join(lay["allow_under"])]
        for ref, side in (lay.get("edges") or {}).items():
            args += ["--edge", "%s=%s" % (ref, side)]
        if lay.get("not_supply"):
            args += ["--not-supply", ",".join(lay["not_supply"])]
        if lay.get("silk_refs"):
            args += ["--silk-refs", lay["silk_refs"]]
        args += ["--limit", "%g" % self.cfg.need("layout.decap_limit")]      # LAY-2: the profile's value, DESIGN.md 本板取值
        args += ["--ground", self.cfg.need("power.ground")]                  # a decoupling capacitor has a pad on it
        args += ["--rules", self.D]                                          # LAY-4: rule files, [layout] big_cap_min
        args += ["--place", self.D]                                          # place.toml: parts declared beside others
        args += ["--json", O + "/place_check.json"]
        rc, data = self.r.py("Tools.KiCadDesignTools.placement.place_check", *args, out=O + "/place_check.txt", ok=KEEP)
        echo(show(data))
        return rc

    def project_quiet(self):
        """The project file again after a SaveBoard (KiCad rewrites it; its source is make_project and board.toml)."""
        self.r.py(PROJECT, self.D)

    def match_skipped(self, O, tee=True):
        msg = "dru_match skipped (SKIP_DRU_MATCH): run build.sh finish-checks once at the end"
        self.r.write(O + "/dru_match.txt", msg + "\n")
        if tee:
            print(msg)

    # steps -----------------------------------------------------------------------------------------------------
    def step_project(self):
        rc, data = self.r.py(PROJECT, self.D, filt=quiet, ok=KEEP)                 # its exit code is the step's
        self.pr(data)
        return rc

    def step_rules(self):
        O, T0 = self.out("rules"), time.time()
        rc, data = self.r.py(PROJECT, self.D, filt=quiet)
        self.pr(data)
        # 1. every rule behaves as written (fixture board with the project's own rules and stackup)
        FX, _ = self.r.py("Tools.KiCadDesignTools.rules.fixture", self.D, O, out=O + "/fixture.log", ok=KEEP)
        if not self.dry and os.path.isfile(O + "/rules_fixture.txt"):
            lines = open(O + "/rules_fixture.txt", encoding="utf-8").read().splitlines()
            echo(lines[:1] + [l for l in lines if l.startswith("FAIL") or l.startswith("规则区")])
        # 2. the real board: rule file loaded, rules that match nothing, length windows current
        rc, data = self.r.py("Tools.KiCadDesignTools.rules.dru_canary", self.BRD, filt=quiet, out=O + "/canary.txt", ok=KEEP)
        self.pr(data)
        if self.skip_match:
            self.match_skipped(O)
            DM = "-"
        else:
            DM, data = self.r.py("Tools.KiCadDesignTools.rules.dru_match", self.BRD, "--json", O + "/dru_match.json", out=O + "/dru_match.txt",
                                 ok=KEEP)
            echo(text(data).splitlines()[-1:])
        # exit 1: a length sum over its limit (reported in len_rules.txt); the generated block is written either way;
        # exit 2: the length data or the pair declarations cannot be turned into rules (the step stops)
        rc, data = self.r.py("Tools.KiCadDesignTools.rules.len_rules", self.BRD, filt=quiet, out=O + "/len_rules.txt", ok=(0, 1))
        self.pr(data)
        print("rules step: %d s; fixture exit %s, dru_match exit %s (2 = the board has no objects yet)" % (time.time() - T0, FX, DM))
        return FX

    def step_sch(self):
        O, T0 = self.out("sch"), time.time()
        rc, data = self.r.py("Tools.KiCadDesignTools.schematic.build", self.D, O, filt=quiet, out=O + "/sch_build.log")
        self.pr(data, 1)
        echo(grep(data, "ERC messages"))
        if not self.dry and os.path.isfile(O + "/erc.rpt"):
            c = collections.Counter(l for l in open(O + "/erc.rpt", encoding="utf-8", errors="replace").read().splitlines() if l.startswith("["))
            echo("%7d %s" % (n, l) for l, n in sorted(c.items()))
        # the ERC gate (issue 205): no message, or exactly the board's expected ones ([schematic] erc_expected)
        EG, data = self.r.py(ERC_GATE, self.D, O + "/erc.rpt", filt=quiet, out=O + "/erc_gate.txt", ok=KEEP)
        echo(l[:400] for l in text(data).splitlines() if l)
        SC, data = self.r.py("Tools.KiCadDesignTools.schematic.check", self.D, O + "/" + self.N + ".net", filt=quiet,
                             out=O + "/sch_check.txt", ok=KEEP)
        echo(l[:400] for l in text(data).splitlines() if l)
        if self.cfg.get("schematic.review", False):
            if os.path.isfile(KH):
                # kicad-happy's analyzer (RUL-9) under the system Python, in the out folder (it makes analysis/ there)
                self.r.run([shutil.which("python") or "python", KH, self.D + "/" + self.N + ".kicad_sch", "--text", "--stage",
                            "schematic"], note="cwd %s; stdout > kicad_happy_sch.txt, stderr > kicad_happy_sch.err" % O) if self.dry \
                    else self._kicad_happy(O)
            else:
                print("kicad-happy analyzer not found: schematic review not run")
        print("sch step: %d s; erc_gate exit %s, sch_check exit %s" % (time.time() - T0, EG, SC))
        return SC or EG

    def _kicad_happy(self, O):
        py = shutil.which("python") or "python"
        with open(O + "/kicad_happy_sch.txt", "wb") as so, open(O + "/kicad_happy_sch.err", "wb") as se:
            # its exit code is not judged (build.sh: `|| true`): the findings are triaged by hand
            heavy.run([py, KH, self.D + "/" + self.N + ".kicad_sch", "--text", "--stage", "schematic"], stdout=so, stderr=se, cwd=O)
        n = sum(1 for l in open(O + "/kicad_happy_sch.txt", encoding="utf-8", errors="replace") if l.startswith("  ["))
        print("kicad-happy: %d findings in %s/kicad_happy_sch.txt" % (n, O))

    def step_pcb_update(self):
        """The sch step's netlist into the board (schematic.net2pcb): footprints added or replaced, nets assigned,
        placed positions kept. make_project before (the empty board when there is none yet) and after (SaveBoard
        rewrites the project file)."""
        T0 = time.time()
        net = self.out_root + "/" + self.cfg.get("build.out.sch", "sch") + "/" + self.N + ".net"
        if not self.dry and not os.path.isfile(net):
            print("pcb-update: no netlist %s (run the sch step first)" % net)
            return 2
        rc, data = self.r.py(PROJECT, self.D, filt=quiet)
        self.pr(data)
        NU, data = self.r.py(NET2PCB, net, self.BRD, filt=quiet)
        self.pr(data)
        self.project_quiet()
        print("pcb-update step: %d s; net2pcb exit %s" % (time.time() - T0, NU))
        return NU

    def step_layout(self):
        O, T0 = self.out("layout"), time.time()
        # PROC-8: DESIGN.md's 本板取值 complete and in line with the data files before anything is placed
        SC, data = self.r.py(SPEC_CHECK, self.D, *(["--stage", self.stage] if self.stage is not None else []), filt=quiet,
                             out=O + "/spec_check.txt", ok=(0, 1))
        self.pr(data)
        if SC == 1:
            print("layout step: stopped, DESIGN.md's table 本板取值 is incomplete or disagrees with the data (%s/spec_check.txt)" % O)
            return 1
        lay = self.cfg.need("layout")
        rc, data = self.r.py(PLACE, self.D, filt=quiet)
        self.pr(data)
        # optional parts of the step: the line-order sketch ([layout] sketch; the escape runs use its copy, else the
        # placed board), the copper sketch check ([copper] sketch), the measured trials ([probe])
        sk, SK, SB = lay.get("sketch"), self.BRD, "-"
        if sk:
            SKO = self.D + "/" + sk["out"]
            SK = SKO + "/" + self.N + ".kicad_pcb"
            SB, data = self.busroute(sk["routes"], ["--sketch"], SKO, O + "/sketch_build.txt", ok=KEEP)
            print("== line-order sketch on the placed board")
            echo(grep(data, r"^\[间距\]|^结论") or text(data).splitlines()[-3:])
            echo(grep(data, r"^  ! "))
        else:
            print("== no line-order sketch ([layout] sketch): escape runs on the placed board")
        print("== placement (Tools.KiCadDesignTools.placement.place_check)")
        PC = self.place_check(O, lambda d: grep(quiet(d), r"keep-out \[", invert=True))
        print("== ways out of the fine-pitch parts (Tools.KiCadDesignTools.placement.escape_check)")
        for run in lay.get("escape", []):
            rc, data = self.r.py("Tools.KiCadDesignTools.placement.escape_check", *self.escape(SK, run, None, False), "--json", O + "/" + run["json"], filt=quiet,
                                 ok=KEEP)
            self.pr(data)
        if self.cfg.get("copper.sketch"):
            print("== copper region sketch (Tools.KiCadDesignTools.copper.cu_sketch check)")
            # a report here (the copper and route steps stop on a rejected sketch)
            rc, data = self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "check", self.D + "/" + self.cfg.need("copper.sketch"), "--board", self.BRD, filt=quiet,
                                 ok=KEEP)
            echo(text(data).splitlines()[-40:])
        else:
            print("== no copper region sketch ([copper] sketch): not checked")
        if self.cfg.get("probe"):
            print("== measured trial checks")
            rc, data = self.r.py("Tools.KiCadDesignTools.placement.layout_probe", self.D, "--json", O + "/layout_probe.json", filt=quiet)
            self.pr(data)
        print("layout step: %d s; sketch build exit %s, place_check exit %s" % (time.time() - T0, SB, PC))
        return 0

    def step_copper(self):
        O, T0 = self.out("copper"), time.time()
        cu, lay = self.cfg.need("copper"), self.cfg.get("layout", {})
        BRD = self.BRD
        sketch = self.D + "/" + cu["sketch"]
        print("== placement and pours")
        self.r.py(BOARDTEXT, self.D, "unfill", BRD, filt=quiet)
        self.r.py(PLACE, self.D, filt=quiet)
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "check", sketch, "--board", BRD, filt=quiet, out=O + "/sketch_check.txt")
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "apply", sketch, BRD, filt=quiet)
        echo(grep(data, r"^warning: a ~", invert=True))
        # the line-order sketch copy: the obstacles of the power groups, and where the plane slots are measured; a board
        # without one ([layout] sketch) has the slots and escape runs measured on the board itself (issue 77)
        SK, SB = None, "-"
        if lay.get("sketch"):
            SKO = self.D + "/" + lay["sketch"]["out"]
            SK = SKO + "/" + self.N + ".kicad_pcb"
            print("== line-order sketch on a copy of the board (the obstacles of the power groups)")
            self.r.py(BOARDTEXT, self.D, "unfill", SK, filt=quiet)
            SB, data = self.busroute(lay["sketch"]["routes"], ["--sketch"], SKO, O + "/sketch_build.txt", after=["--no-refill", "--no-pictures"], ok=KEEP)
            echo(grep(data, r"^\[间距\]|^结论") or text(data).splitlines()[-3:])
        else:
            print("== no line-order sketch ([layout] sketch): plane slots and escape runs on the board")
        codes, refilled = [], False
        for g in cu.get("group", []):
            print("== group %s on %s" % (g["name"], g.get("board", "board")))
            env = {k: self._fill(v, O, SK) for k, v in (g.get("env") or {}).items()}
            flags = ["--write-board"] + list(g.get("flags", [])) + ["--no-refill", "--no-pictures"]
            rc, data = self.busroute(g["file"], flags, O + "/" + g["out"], O + "/" + g["out"] + "_build.txt", env=env, ok=KEEP)
            codes.append(rc)
            echo(grep(data, r"^写入|^\[间距\]|^结论|^ERROR") or text(data).splitlines()[-5:])
            if g.get("after") == "refill_board":
                self.refill_measure(O, BRD, cu)
                refilled = True
        if not refilled:
            # no group refilled the board (a board without power groups, issue 77): the general part of the copper table
            # still needs the refilled board's measure and DRC
            self.refill_measure(O, BRD, cu)
        if SK:
            self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--units", "mm", "--format", "json", "-o",
                       O + "/sketch_drc.json", SK, outputs=[O + "/sketch_drc.json"])
        rc, data = self.r.py(SLOTS, self.D, SK or BRD, O, filt=quiet)
        echo(text(data).splitlines()[-12:])
        first = True
        for run in lay.get("escape", []):
            self.r.py("Tools.KiCadDesignTools.placement.escape_check", *self.escape(SK or BRD, run, None, False), "--json", O + "/" + run["json"], filt=quiet,
                      out=O + "/escape.txt", append=not first, ok=KEEP)
            first = False
        print("== pictures of the filled layers (qualitative review only)")
        for v in cu.get("views", []):
            self.view(SK if v.get("board") == "sketch" and SK else BRD, O, v)
        self.project_quiet()
        print("== copper table")
        CT, data = self.r.py(COPPER_TABLE, self.D, BRD, O, filt=quiet, env={"COPPER_SECONDS": "%d s" % (time.time() - T0)}, ok=KEEP)
        self.pr(data)
        print("copper step: %d s; sketch build exit %s, group exits %s, table exit %s" % (time.time() - T0, SB, codes, CT))
        return 0

    def refill_measure(self, O, BRD, cu):
        """The copper step's refill of the board (kicad-cli, saved), its copper measures and pour pieces without a via."""
        print("== refill and save (kicad-cli), measure")
        self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--units", "mm", "--format", "json", "-o",
                   O + "/drc.json", BRD, outputs=[O + "/drc.json"])
        self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "measure", BRD, "--drc", O + "/drc.json", "--json", O + "/measure.json",
                  "--skip-areas", ",".join(cu["skip_areas"]), out=O + "/measure.txt")
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.pour_islands", BRD, *cu["pour_check"], filt=quiet, out=O + "/pour_islands.txt")
        echo(grep(data, " 0 without", invert=True))

    def _fill(self, v, O, SK=None, obstacles=None):
        return (v.replace("{out}", O).replace("{board}", self.BRD).replace("{sketch}", SK or "")
                 .replace("{obstacles}", obstacles or ""))

    def step_route(self):
        O, T0 = self.out("route"), time.time()
        BRD, rt = self.BRD, self.cfg.need("route")
        groups = self.cfg.groups
        names = [g["name"] for g in groups]
        if self.upto and self.upto not in names:
            raise config.ConfigError("--upto %s: no such group (%s)" % (self.upto, ", ".join(names)))
        build = names[:names.index(self.upto) + 1] if self.upto else names
        rc, data = self.r.py(PROJECT, self.D, filt=quiet)
        echo(grep(data, "layer table"))
        print("== placement and pours (the groups are stripped first, then rebuilt in order)")
        self.r.py(BOARDTEXT, self.D, "unfill", BRD, filt=quiet)
        obst_group = rt.get("obstacles_group")
        OBST = O + "/obstacles.kicad_pcb"
        if obst_group:
            # the serpentines of this group need the other groups' copper as obstacles (tune.py, TUNE_OBSTACLES): a copy
            # of the board as the last build left it, without the group's own copper
            self.r.copy(BRD, OBST)
            self.r.copy(self.D + "/" + self.N + ".busroute.json", O + "/obstacles.busroute.json")
            self.r.py(BOARDTEXT, self.D, "strip", OBST, obst_group, filt=quiet)
        fan = self.cfg.data_path("fan_geom.json") is not None
        self.r.py(BOARDTEXT, self.D, "strip", BRD, *(names + ([FANOUT_GROUP] if fan else [])), filt=quiet)
        if rt.get("orphans", True):
            rc, data = self.r.py(BOARDTEXT, self.D, "orphans", BRD, filt=quiet, out=O + "/orphans.txt")
            self.pr(data)
        self.r.py(PLACE, self.D, filt=quiet)
        sketch = self.D + "/" + self.cfg.need("copper.sketch")
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "check", sketch, "--board", BRD, filt=quiet, out=O + "/sketch_check.txt")
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "apply", sketch, BRD, filt=quiet)
        echo(grep(data, r"^warning: a ~", invert=True))
        self.fanout_draw(O, BRD)
        codes = {}
        for g in groups:
            if g["name"] not in build:
                continue
            print("== group %s (%s) on the board" % (g["name"], g["file"]))
            env = {k: self._fill(v, O, obstacles=OBST) for k, v in (g.get("env") or {}).items()}
            # a group's findings (exit 1) or a group that could not be built (exit 2) go to the route table
            rc, data = self.busroute(g["file"], ["--write-board", "--no-refill", "--no-pictures"], O + "/" + g["name"],
                                     O + "/" + g["name"] + "_build.txt", env=env, ok=KEEP)
            codes[g["name"]] = rc
            echo(grep(data, r"^写入|^\[间距\]|^结论|^ERROR|^  ! [A-Z]") or text(data).splitlines()[-5:])
        if self.upto:
            print("== length-window rules left as they are (--upto: the board is built only in part)")
        else:
            # the windows of the rule file's generated block from the lengths just routed (RTE-2), before the DRC that
            # judges them: a board routed for the first time needs no second rules step. Exit 1: a sum over its
            # limit (a verdict, in len_rules.txt); the block is written either way, only when it changed. Exit 2:
            # the length data or the pair declarations cannot be turned into rules (the step stops).
            print("== length-window rules (Tools.KiCadDesignTools.rules.len_rules)")
            rc, data = self.r.py("Tools.KiCadDesignTools.rules.len_rules", BRD, filt=quiet, out=O + "/len_rules.txt", ok=(0, 1))
            self.pr(data)
        print("== refill and save (kicad-cli), DRC, measure")
        self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--units", "mm", "--format", "json", "-o",
                   O + "/drc.json", BRD, outputs=[O + "/drc.json"])
        self.project_quiet()
        cu = self.cfg.need("copper")
        self.r.py("Tools.KiCadDesignTools.copper.cu_sketch", "measure", BRD, "--drc", O + "/drc.json", "--json", O + "/measure.json", "--skip-areas",
                  ",".join(cu["skip_areas"]), out=O + "/measure.txt")
        for s in rt.get("slots", []):
            args = [self.D, BRD, O, "--window", s["name"]] + list(s["window"])
            if s.get("layers"):
                args += ["--layers"] + list(s["layers"])
            if s.get("stem"):
                args += ["--stem", s["stem"]]
            if s.get("part_b"):
                args += ["--part-b", O + "/" + s["part_b"]]
            rc, data = self.r.py(SLOTS, *args, filt=quiet)
            echo(grep(data, s["show"]) if s.get("show") else text(data).splitlines()[-int(s.get("tail", 8)):])
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.pour_islands", BRD, *cu["pour_check"], filt=quiet, out=O + "/pour_islands.txt")
        self.pr(data)
        first = True
        for run in rt.get("escape", []):
            self.r.py("Tools.KiCadDesignTools.placement.escape_check", *self.escape(BRD, run, None, False), "--json", O + "/" + run["json"], filt=quiet,
                      out=O + "/escape.txt", append=not first, ok=KEEP)
            first = False
        FC = self.fanout_check(O, BRD)
        SC = self.supply_check(O, BRD)
        self.r.py("Tools.KiCadDesignTools.rules.dru_canary", BRD, filt=quiet, out=O + "/canary.txt", ok=KEEP)
        if self.skip_match:
            self.match_skipped(O, tee=False)
        else:
            self.r.py("Tools.KiCadDesignTools.rules.dru_match", BRD, "--json", O + "/dru_match.json", out=O + "/dru_match.txt", ok=KEEP)
        print("== pictures (qualitative review only)")
        for v in rt.get("views", []):
            self.view(BRD, O, v)
        print("== placement (Tools.KiCadDesignTools.placement.place_check, as in the layout step)")
        PC = self.place_check(O, lambda d: grep(d, r"^\[(outside|overlap|keepout|under)\]"))
        print("== route table")
        listed = "\n" + "".join("%s %s\n" % (g["name"], g["file"]) for g in groups if g.get("in_report") and g["name"] in build)
        RT, data = self.r.py(ROUTE_TABLE, self.D, BRD, O, out=O + "/table.log",
                             env={"ROUTE2_GROUPS": listed, "ROUTE2_SECONDS": "%d s" % (time.time() - T0)}, ok=KEEP)
        lines = text(quiet(data)).splitlines()
        part = rt.get("table", {}).get("part_title")         # the full table's own part ends here; the bus part follows
        for l in lines:
            print(l)
            if l == part:
                break
        print("route step: %d s; group exits %s, place_check exit %s, fanout_check exit %s, supply_check exit %s, table exit %s" % (
            time.time() - T0, codes, PC, FC, SC, RT))
        return 0

    def fanout_draw(self, O, board):
        """The BGA fan-out onto `board` (planning.fanout.draw) when the board folder or its core block has a
        fan_geom.json, before the groups: the geometry is first drawn again from fan_assign.json into <O>/fanout and
        compared with the committed product; a product that differs (edited by hand, out of date) or cannot be drawn
        stops the step."""
        if self.cfg.data_path("fan_geom.json") is None:
            print("== no fan_geom.json: no BGA fan-out drawn")
            return "-"
        print("== BGA fan-out onto the board (Tools.KiCadDesignTools.planning.fanout.draw)")
        rc, data = self.r.py(FANOUT_DRAW, self.D, board, "--check", O + "/fanout", filt=quiet, out=O + "/fanout_draw.txt")
        self.pr(data)
        return rc

    def fanout_check(self, O, board):
        """The BGA fan-out check (planning.fanout.check) on `board` when the board folder or its core block has a
        fan.toml: its report to <O>/fanout_check.txt and .json; the exit code is a verdict (0 holds, 1 failures, 2
        data), "-" without a fan.toml."""
        if self.cfg.data_path("fan.toml") is None:
            print("== no fan.toml: BGA fan-out check not run")
            return "-"
        print("== BGA fan-out (Tools.KiCadDesignTools.planning.fanout.check)")
        rc, data = self.r.py(FANOUT_CHECK, self.D, board, "--json", O + "/fanout_check.json", filt=quiet,
                             out=O + "/fanout_check.txt", ok=KEEP)
        echo(grep(data, r"^== |^出到规则区外|^过孔|^\[\w+\] .*处$|^结论|^fanout check"))
        return rc

    def supply_check(self, O, board):
        """The core-area supply check (copper.supply_check, issue 78) on the refilled `board` when board.toml has
        [supply_check]: its report to <O>/supply_check.txt and .json; exit 0 (listed only: the failure lines are not
        decided), 2 data, 3 the worker failed; "-" without [supply_check]."""
        if not self.cfg.get("supply_check"):
            print("== no [supply_check]: core-area supply check not run")
            return "-"
        print("== core-area supply (Tools.KiCadDesignTools.copper.supply_check)")
        rc, data = self.r.py(SUPPLY_CHECK, self.D, board, "--json", O + "/supply_check.json", filt=quiet,
                             out=O + "/supply_check.txt", ok=KEEP)
        echo(grep(data, r"^== |^合计|^supply check"))
        return rc

    def step_finish(self):
        O, T0 = self.out("finish"), time.time()
        fin = self.cfg.need("finish")
        copy = os.environ.get("FINISH_BOARD")
        BRD = fw(copy) if copy else self.BRD
        rest = int(fin.get("rest", 20))
        F, D = "Tools.KiCadDesignTools.finishing.finish", self.D

        def refill(js):
            self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--units", "mm", "--format", "json", "-o", js, BRD,
                       outputs=[js])
            self.r.rest(rest)

        def p(rc_data):
            self.pr(rc_data[1])
            return rc_data[0]
        self.r.remove(O + "/clean_shape.txt", O + "/clean_anchor.txt")
        print("== strip, fiducials")
        p(self.r.py(BOARDTEXT, self.D, "unfill", BRD, filt=q2))
        p(self.r.py(F, D, "strip", BRD, filt=q2))
        # the fiducials stay first: their keep-outs must be on the board before the pours, the vias and the silkscreen
        p(self.r.py(F, D, "fiducials", BRD, filt=q2))
        print("== pours on the inner signal layers, pour keep-outs, clean-up of narrow copper and small pieces")
        p(self.r.py(F, D, "pours", BRD, O, filt=q2))
        refill(O + "/drc_pour.json")
        for P in range(1, int(fin.get("clean_passes", 2)) + 1):
            CL, data = self.r.py(F, D, "clean", BRD, O, "shape", out=O + "/clean.log", ok=(0, 10))
            self.pr(q2(data))
            if self.dry:
                print("# exit 10 (keep-outs added): refill %s/drc_clean%d.json and run the next pass" % (O, P))
            if CL != 10:
                break
            refill(O + "/drc_clean%d.json" % P)
        print("== ground stitching vias")
        p(self.r.py(F, D, "pieces", BRD, O, "before", filt=q2))
        p(self.r.py(F, D, "stitch", BRD, O, filt=q2))
        refill(O + "/drc_stitch.json")
        p(self.r.py(F, D, "stitch", BRD, O, "--pieces", filt=q2))      # the pieces the first pass's vias made or left on one via
        refill(O + "/drc_stitch2.json")
        # an inner piece the stitching could not hold (no legal site) goes by a keep-out
        CL, data = self.r.py(F, D, "clean", BRD, O, "anchor", out=O + "/clean.log", ok=(0, 10))
        self.pr(q2(data))
        if self.dry:
            print("# exit 10 (keep-outs added): refill %s/drc_anchor.json" % O)
        if CL == 10:
            refill(O + "/drc_anchor.json")
        p(self.r.py(F, D, "pieces", BRD, O, "after", filt=q2))
        rc, data = self.r.py("Tools.KiCadDesignTools.copper.pour_islands", BRD, *self.cfg.need("copper.pour_check"), filt=q2, out=O + "/pour_islands.txt")
        self.pr(data)
        p(self.r.py(F, D, "report", BRD, O, "after", filt=q2))
        print("== silkscreen")
        p(self.r.py(BOARDTEXT, self.D, "unfill", BRD, filt=q2))
        p(self.r.py(F, D, "silk", BRD, O, filt=q2))
        print("== teardrops")
        p(self.r.py(F, D, "teardrops", BRD, filt=q2))
        self.r.rest(rest)
        if not copy:
            self.project_quiet()                                    # SaveBoard may have rewritten the project file
        print("== final DRC (schematic parity), canary, rules matching nothing")
        self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--schematic-parity", "--units", "mm", "--format",
                   "json", "-o", O + "/drc.json", BRD, outputs=[O + "/drc.json"])
        self.r.rest(rest)
        if not copy:
            self.project_quiet()
        self.drc_summary(O + "/drc.json", O + "/drc_summary.txt")
        rc, data = self.r.py("Tools.KiCadDesignTools.rules.dru_canary", BRD, filt=quiet, out=O + "/canary.txt", ok=KEEP)
        self.pr(data)
        s = fin.get("slots")
        if s:
            # the planes after the new ground vias: no plane-net via cut off, feed necks, longest slots
            args = [self.D, BRD, O, "--window", s["name"]] + list(s["window"]) + ["--stem", s["stem"]]
            if s.get("part_b"):
                args += ["--part-b", self.out_root + "/" + self.cfg.get("build.out.route", "route") + "/" + s["part_b"]]
            rc, data = self.r.py(SLOTS, *args, filt=quiet)
            echo(grep(data, s["show"]))
        print("== pictures")
        rd = fin.get("render") or {}
        # 3D renders (user 2026-11-24): only under the limits every child gets here (below-normal priority, the
        # driver's four cores, one heavy run), a pause before and after each; --no-render or render.enabled = false
        # leaves them out
        sides = rd.get("sides", ["top", "bottom"]) if (rd.get("enabled", True) and self.render) else []
        if not sides:
            print("3D renders left out (--no-render / [finish] render.enabled = false)")
        elif not self.dry:
            self.r.rest(rest)
        for side in sides:
            rc, _ = self.r.cli("pcb", "render", "--side", side, "--width", rd.get("width", 1600), "--height", rd.get("height", 1410),
                               "--quality", rd.get("quality", "basic"), "--background", "opaque", "-o", O + "/render_%s.png" % side, BRD,
                               timeout=int(rd.get("timeout", 180)), ok=KEEP)
            if rc:
                print("render %s failed or took over %d s" % (side, int(rd.get("timeout", 180))))
            self.r.rest(rest)
        p(self.r.py("Tools.KiCadDesignTools.views.finish_view", D, BRD, O, filt=q2))
        print("finish step: %d s" % (time.time() - T0))
        return 0

    def drc_summary(self, js, out):
        if self.dry:
            print("# DRC summary of %s > %s" % (js, out))
            return
        d = json.load(open(js, encoding="utf-8"))
        c = collections.Counter(v["type"] for v in d["violations"])
        p = collections.Counter(v["type"] for v in d.get("schematic_parity", []))
        s = ("DRC by type: %s\nunconnected: %d\nschematic parity by type: %s\n"
             % (", ".join("%s %d" % kv for kv in sorted(c.items())) or "none", len(d["unconnected_items"]),
                ", ".join("%s %d" % kv for kv in sorted(p.items())) or "none"))
        print(s, end="")
        self.r.write(out, s)

    def step_checks(self):
        O, T0 = self.out("checks"), time.time()
        rc, data = self.r.py("Tools.KiCadDesignTools.rules.dru_match", self.BRD, "--json", O + "/dru_match.json", out=O + "/dru_match.txt",
                             ok=KEEP)
        echo(text(data).splitlines()[-1:])
        print("checks step: %d s" % (time.time() - T0))
        return 0

    def step_publish(self):
        T0 = time.time()
        rc, data = self.r.py(PUBLISH, self.D, "--rest", int(self.cfg.get("publish.rest", 20)), filt=quiet, ok=KEEP)   # the step's exit code
        self.pr(data)
        print("publish step: %d s" % (time.time() - T0))
        return rc

    def step_fanout(self):
        """The fan-out stage (issue 276): FanStage below."""
        return FanStage(self).run()

    def step_all(self):
        code = 0
        for s in all_steps(self.cfg):
            print("==== %s" % s)
            code = getattr(self, "step_" + s.replace("-", "_"))() or code
        return code


# ---------------------------------------------------------------------------------------------------- the fan-out stage
# Issue 276: the fan-out stage's seven commands as one step, on a board that has no [[route.group]] yet (PROC-22: on a
# board with a BGA the fan-out comes before the layout of the other parts).
FAN_SUBS = ("dump", "plan", "assign", "geometry", "draw", "drc", "check")
BGA_DUMP = "Tools.KiCadDesignTools.planning.bga_dump"
FANOUT_PLAN = "Tools.KiCadDesignTools.planning.fanout.plan"
FANOUT_ASSIGN = "Tools.KiCadDesignTools.planning.fanout.assign"
FANOUT_GEOMETRY = "Tools.KiCadDesignTools.planning.fanout.geometry"
# A sub-step's exit codes that are its verdict: it ran through, its product is written, it is recorded as done and the
# later sub-steps go on. Any other code: it did not run through (it runs again next time), and the sub-steps that need
# its product (FAN_NEEDS) do not run in this pass. drc's 1 is the step's own verdict: a hard DRC type.
FAN_VERDICT = {"dump": (0,), "plan": (0, 1), "assign": (0, 1, 3), "geometry": (0, 1), "draw": (0,), "drc": (0, 1),
               "check": (0, 1)}
FAN_CRASH = 4                 # issue 318: assign's exit code for a crash (planning.fanout.assign.CRASH): no product made
FAN_NEEDS = {"plan": ("dump",), "assign": ("dump", "plan"), "geometry": ("assign",), "draw": ("geometry",),
             "drc": ("draw",), "check": ("draw",)}
# DRC types that are not hard errors at the fan-out stage (issue 276); unconnected items are listed apart. The length
# rules (skew_out_of_range, issue 280 length_out_of_range) judge lines not routed yet
DRC_SOFT = ("length_out_of_range", "silk_over_copper", "silk_overlap", "skew_out_of_range", "track_dangling",
            "via_dangling")
FAN_PROGRESS = "assign.progress.log"   # out/fanout/: assign's lines while its worker runs (issue 301; not a product)
FAN_STAGES = "stages"         # out/fanout/: assign's state after each stage of a BGA's solve (issue 310; not a product)
FAN_STATE = "state.json"      # out/fanout/: the record of each sub-step's last run (not a product, not for commit)


def fanout_missing(cfg, lacking):
    """The fanout step's pre-flight beyond NEEDS: fan.toml (the board folder's or its core block's) and, when the rest
    is there, the project's rule file in step with place.toml [rule_areas] (issue 130's in-area values and issue 266's
    shortest segment, config's check that asks for the project step; every rule area named by the rule file)."""
    try:
        fan = cfg.data_path("fan.toml")
    except config.ConfigError as e:
        return [str(e)]
    if fan is None:
        return ["the file fan.toml (in the board folder or its core block core/)"]
    if lacking:
        return []
    for f in (cfg.pro, cfg.dru):
        if not os.path.isfile(f):
            return ["the project file %s (run the project step)" % os.path.basename(f)]
    try:
        pr = cfg.rules()
    except config.ConfigError as e:
        return ["a rule file in step with place.toml [rule_areas]: %s" % e]
    gone = [n for n in cfg.rule_areas() if n not in pr.area_values]
    if gone:
        return ["a rule file in step with place.toml [rule_areas]: %s has no rule for the rule areas %s (run the "
                "project step)" % (os.path.basename(cfg.dru), ", ".join(gone))]
    return []


def file_sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None


class FanStage:
    """The fanout step of one board: its sub-steps FAN_SUBS in order, each run when it is out of date.

    A sub-step is out of date when it has no product, when its last run did not run through, or when one of its
    inputs (self.inputs) is newer than its product (draw, whose product is the board itself: than its last run) and
    its content is not the content recorded when the sub-step last ran (out/fanout/state.json: a file rewritten with
    the same bytes, e.g. the project file by make_project, does not count). The step's own writes (the board by draw
    and by drc's refill and save, the project file by make_project after it) are recorded for that sub-step and the
    ones before it, so that they never make an earlier one (the solve) out of date; the sub-steps after see the file
    changed. A run broken off while it wrote (state.json `writing`) has what is there taken as its own the same way."""

    def __init__(self, b):
        import tomllib
        self.b, self.cfg, self.r = b, b.cfg, b.r
        cfg = self.cfg
        self.fan = cfg.data_path("fan.toml")
        try:
            with open(self.fan, "rb") as f:
                fan = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            raise config.ConfigError("%s: %s" % (self.fan, e))
        home = os.path.dirname(self.fan)
        # where planning.fanout.data reads the geometry (fan.toml `geo`, relative to the board folder)
        self.geo = os.path.normpath(cfg.path(fan.get("geo", os.path.join("out", "plan", "geo.json"))))
        self.plan_toml, self.assign, self.geom = (os.path.join(home, n) for n in ("fan_plan.toml", "fan_assign.json",
                                                                                  "fan_geom.json"))
        bga = fan.get("bga") if isinstance(fan.get("bga"), dict) else {}
        self.supplies = sorted(r for r, t in bga.items() if isinstance(t, dict) and t.get("supply"))
        self.refs = list(bga)                        # issue 291: --bga names some of them
        self.only_bga = None
        if b.bga is not None:
            names = [x.strip() for x in b.bga.split(",") if x.strip()]
            bad = [x for x in names if x not in bga]
            if not names or bad:
                raise config.ConfigError("--bga %s: no [bga.<ref>] table for %s in %s (its BGAs: %s)" % (
                    b.bga, ", ".join(bad) or "(none named)", self.rel(self.fan),
                    ", ".join(bga)))
            self.only_bga = names
        self.uses_plan = isinstance(fan.get("solve"), dict) and fan["solve"].get("plan") == "file"
        self.O = b.out("fanout")
        pcb, pro, dru, toml = cfg.pcb, cfg.pro, cfg.dru, cfg.toml
        place = [cfg.path("place.toml")] + ([cfg.core.path("place.toml")] if cfg.core is not None else [])
        plan = [self.plan_toml] if self.uses_plan else []
        # the sch step's netlist (what pcb-update put on the board), when there is one
        net = os.path.join(b.out_root, cfg.get("build.out.sch", "sch"), cfg.name + ".net")
        # the inputs of each sub-step: the board's data files it reads and the earlier sub-steps' products it reads.
        # The dump's are the data the board's state before the fan-out comes from (placement, nets, rule areas and
        # rule values), not the board file itself: after a draw the board holds the fan-out's own copper and parts, and
        # a dump of it would differ from the one the solve was made from (a hand edit of the board: --from dump)
        self.inputs = {
            "dump": [toml] + place + [pro, dru, net],
            "plan": [self.fan, toml, self.geo],
            "assign": [self.fan, toml, pro, self.geo] + plan,                # .kicad_pro: [bga.<ref>.low] netclasses
            "geometry": [self.fan, toml, pro, self.geo, self.assign] + plan,
            "draw": [self.fan, toml, self.geo, self.assign, self.geom, pcb],  # --check draws the geometry again
            "drc": [pcb, pro, dru],
            "check": [self.fan, toml, pro, dru, pcb, self.assign] + place + plan,
        }
        self.products = {"dump": [self.geo], "plan": [self.plan_toml], "assign": [self.assign], "geometry": [self.geom],
                         "draw": [], "drc": [self.O + "/drc.json"], "check": [self.O + "/fanout_check.json"]}
        self.own = {"draw": [pcb], "drc": [pcb, pro]}       # what the step itself writes besides its products
        self._solver = None
        self._said = []                              # the last plan / assign / geometry run's lines

    # files and the record -------------------------------------------------------------------------------------------
    def rel(self, p):
        return os.path.relpath(os.path.abspath(p), self.cfg.dir).replace("\\", "/")

    def state_path(self):
        return os.path.join(self.O, FAN_STATE)

    def load_state(self):
        st = _json(self.state_path()) or {}
        if not isinstance(st.get("subs"), dict):
            st = {"subs": {}}
        w = st.get("writing")
        if w in self.own:
            # broken off while it wrote the board: the board as it stands is this step's own (half-done) write
            self.note_own(st, w)
            if w in st["subs"]:
                st["subs"][w]["done"] = False
            print("== the last run was broken off in %s: the board as it stands is the step's own write; %s runs again"
                  % (w, w))
        st["writing"] = None
        return st

    def save_state(self, st):
        if self.b.dry:
            return
        tmp = self.state_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(st, f, indent=1, sort_keys=True)
        os.replace(tmp, self.state_path())

    def note_own(self, st, sub):
        """`sub`'s own writes (self.own) recorded for it and the sub-steps before it."""
        k = FAN_SUBS.index(sub)
        for f in self.own.get(sub, ()):
            if not os.path.isfile(f):
                continue
            key, h = self.rel(f), file_sha(f)
            for s in FAN_SUBS[:k + 1]:
                rec = st["subs"].get(s)
                if rec and key in rec.get("inputs", {}):
                    rec["inputs"][key] = h

    def stale(self, st, sub):
        """-> (why it runs, None) or (None, why it is up to date)."""
        rec = st["subs"].get(sub)
        if rec is not None and not rec.get("done"):
            return "its last run did not run through (exit %s)" % rec.get("exit"), None
        prods = self.products[sub]
        for p in prods:
            if not os.path.isfile(p):
                return "no %s" % self.rel(p), None
        if prods:
            t, what = min(os.path.getmtime(p) for p in prods), self.rel(prods[0])
        elif rec is not None:
            t, what = float(rec["at"]), "its last run"
        else:
            return "no record of its last run (%s)" % self.rel(self.state_path()), None
        same = []
        for f in self.inputs[sub]:
            if not os.path.isfile(f) or os.path.getmtime(f) <= t:
                continue
            if rec is not None and rec.get("inputs", {}).get(self.rel(f)) == file_sha(f):
                same.append(self.rel(f))
                continue
            return "%s is newer than %s" % (self.rel(f), what), None
        note = "%s is newer than its inputs" % what if not same else (
            "%s is newer than its inputs; %s newer but with the content it read" % (what, ", ".join(same)))
        if rec is None:
            note += "; no record of its exit code (%s)" % self.rel(self.state_path())
        elif rec.get("bga"):                          # issue 291: a partial solve
            note += "; its last run solved %s and kept %s (--bga)" % (", ".join(rec["bga"]["solved"]),
                                                                      ", ".join(rec["bga"]["kept"]) or "none")
        if rec is not None and rec.get("from"):       # issue 310
            note += "; its last run was a trial from a saved stage (--from %s)" % rec["from"]
        return None, note

    # options ---------------------------------------------------------------------------------------------------------
    @staticmethod
    def selection(b):
        """-> (the sub-steps of this run in order, those that run whether out of date or not) of Build `b`'s options."""
        for opt, v in (("--only", b.only), ("--from", b.start), ("--upto", b.upto)):
            if v is not None and v not in FAN_SUBS:
                raise config.ConfigError("%s %s: no such sub-step (%s)%s" % (
                    opt, v, ", ".join(FAN_SUBS), " or stage of the solve (level2, level3, paths, window, product)" if opt == "--from" else ""))
        if b.only and (b.start or b.upto):
            raise config.ConfigError("--only names one sub-step: no --from / --upto with it")
        if b.only:
            sel = [b.only]
        else:
            i = FAN_SUBS.index(b.start) if b.start else 0
            j = FAN_SUBS.index(b.upto) + 1 if b.upto else len(FAN_SUBS)
            if i >= j:
                raise config.ConfigError("--from %s comes after --upto %s (%s)" % (b.start, b.upto, ", ".join(FAN_SUBS)))
            sel = list(FAN_SUBS[i:j])
        # a sub-step named (--only, --from and the ones after it) runs as asked; --upto alone only ends the range
        forced = set(sel) if (b.force or b.only or b.start) else set()
        if b.bga is not None:                        # issue 291: --bga asks for the assign sub-step
            if "assign" not in sel:
                raise config.ConfigError("--bga belongs to the assign sub-step, which is not in this run's range (%s)"
                                         % ", ".join(sel))
            forced.add("assign")
        return sel, forced

    def solver(self):
        """The Python of plan, assign and geometry: the solver's (numpy, scipy; matplotlib for fan_plan.png):
        planning.fanout.assign's choice (PCB_SOLVER_PY, else this interpreter with scipy, else python on PATH)."""
        if self._solver is None:
            from Tools.KiCadDesignTools.planning.fanout import assign, data
            try:
                self._solver = assign.solver_python()
            except data.FanError as e:
                raise config.ConfigError(str(e))
        return self._solver

    # the run ---------------------------------------------------------------------------------------------------------
    def run(self):
        T0 = time.time()
        sel, forced = self.selection(self.b)
        st = self.load_state()
        res, would, said = {}, set(), False
        for sub in sel:
            if sub == "plan" and not self.supplies:
                print("== plan: not needed (fan.toml has no [[bga.<ref>.supply]])")
                res[sub] = {"ran": False, "exit": 0, "done": True, "why": "not needed"}
                continue
            failed = [d for d in FAN_NEEDS.get(sub, ()) if res.get(d, {}).get("ran") and not res[d]["done"]]
            failed += [d for d in FAN_NEEDS.get(sub, ()) if res.get(d, {}).get("blocked")]
            if failed:
                why = "%s did not run through" % failed[0]
                print("== %s: not run: %s" % (sub, why))
                res[sub] = {"ran": False, "exit": None, "done": False, "blocked": True, "why": why}
                continue
            why, note = ("asked for (%s)" % ("--force" if self.b.force else "--only" if self.b.only else "--from"),
                         None) if sub in forced else self.stale(st, sub)
            if why is None:
                rec = st["subs"].get(sub) or {}
                after = [d for d in FAN_NEEDS.get(sub, ()) if d in would]
                if after:                                  # a dry run: what an earlier sub-step writes is not known
                    print("== %s: up to date now (%s); runs when %s writes a product with other content" % (
                        sub, note, " / ".join(after)))
                    would.add(sub)
                else:
                    print("== %s: up to date (%s)" % (sub, note))
                res[sub] = {"ran": False, "exit": rec.get("exit"), "done": True, "why": "up to date: " + note,
                            "seconds": rec.get("seconds")}
                continue
            bad = [(s, x["exit"]) for s, x in res.items() if x.get("done") and x.get("exit")]
            if sub == "assign" and self.only_bga:
                why = "asked for (--bga %s)" % ",".join(self.only_bga)
            if sub == "assign" and self.b.resume:
                why = "asked for (%s--from %s)" % ("--bga %s " % ",".join(self.only_bga) if self.only_bga else "", self.b.resume[0])
            print("== %s: runs (%s)%s" % (sub, why, "; it runs although %s exited %s: the later sub-steps still run where "
                                          "they can" % bad[0] if bad and not said else ""))
            if sub == "assign" and not self.only_bga and not self.b.resume:
                self.hint()
            said = said or bool(bad)
            res[sub] = self.do(st, sub)
            if self.b.dry:
                would.add(sub)
        return self.finish(res, sel, T0)

    def do(self, st, sub):
        t0 = time.time()
        rec = None
        part = sub == "assign" and (self.only_bga or self.b.resume)     # (issue 310: a refused --from writes nothing either)
        before = file_sha(self.assign) if sub == "assign" and not self.b.dry and os.path.isfile(self.assign) else None
        if not self.b.dry:
            rec = {"at": t0, "inputs": {self.rel(f): file_sha(f) for f in self.inputs[sub] if os.path.isfile(f)}}
            if sub in self.own:
                st["writing"] = sub
                self.save_state(st)
        try:
            code = getattr(self, "sub_" + sub)()
        except Stop as s:
            print("%s did not run through: %s" % (sub, s))
            code = s.code
        done = code in FAN_VERDICT[sub]
        secs = round(time.time() - t0, 1)
        if rec is not None and (part or sub == "assign" and code == FAN_CRASH) and not done and before is not None and os.path.isfile(self.assign) \
                and file_sha(self.assign) == before and sub in st["subs"]:
            # issue 291: a --bga assign that did not run through wrote nothing: the product and its record stay as they
            # were (a plain run after it re-solves only when the data changed since that record); issue 318: a crash too
            print("assign%s did not run through (exit %s): %s and its record as they were" % (
                " --from" if self.b.resume else " --bga" if self.only_bga else "", code, self.rel(self.assign)))
            return {"ran": True, "exit": code, "done": False, "seconds": secs, "kept": True}
        if rec is not None:
            rec.update(done=done, exit=code, seconds=secs)
            if sub == "assign" and self.b.resume:    # issue 310
                rec["from"] = self.b.resume[0]
            if sub == "assign" and self.only_bga:    # issue 291: the partial solve
                said = "\n".join(self._said)
                rec["bga"] = {"solved": [r for r in self.refs if r in self.only_bga],
                              "kept": [r for r in self.refs if r not in self.only_bga],
                              "unchecked": re.findall(r"^\s*(\S+): kept from the existing product, its data not checked",
                                                      said, flags=re.M)}
            st["subs"][sub] = rec
            if sub in self.own:
                self.note_own(st, sub)
                st["writing"] = None
            self.save_state(st)
        return {"ran": True, "exit": code, "done": done, "seconds": secs}

    # the sub-steps ---------------------------------------------------------------------------------------------------
    def _made(self, rc, product):
        """A sub-step that exited 0 must have written its product."""
        if rc == 0 and not self.b.dry and not os.path.isfile(product):
            print("no %s written" % self.rel(product))
            return MISSING
        return rc

    def sub_dump(self):
        """planning.bga_dump (KiCad's python, pcbnew): the board as geo.json, where fan.toml `geo` names it."""
        rc, data = self.r.py(BGA_DUMP, self.b.D, self.b.BRD, "--out", fw(self.geo), filt=quiet, out=self.O + "/dump.log",
                             ok=KEEP)
        echo(text(data).splitlines()[-3:])
        return self._made(rc, self.geo)

    def _offline(self, module, log, show, *more):
        """plan / assign / geometry: pure Python on the board folder, in the solver's Python (through core.heavy as
        every child; assign's worker takes the same slot)."""
        rc, data = self.r.run([self.solver(), "-m", module, self.b.D] + list(more), out=self.O + "/" + log, filt=quiet,
                              ok=KEEP)
        self._said = text(data).splitlines()
        echo(show(text(data).splitlines()))
        return rc

    def sub_plan(self):
        rc = self._offline(FANOUT_PLAN, "plan.log", lambda ls: ls[-12:])
        return self._made(rc, self.plan_toml)

    def sub_assign(self):
        # the assign's own progress log stays beside its product (fan_assign.progress.log); issue 291: --bga passed on;
        # issue 301: the lines written while the worker runs go to out/fanout/assign.progress.log (appended)
        # issue 318: a verdict comes with a product written now; without one it crashed, whatever it exited with
        at = lambda: os.stat(self.assign).st_mtime_ns if os.path.isfile(self.assign) else None
        was = at()
        rc = self._offline(FANOUT_ASSIGN, "assign.log", lambda ls: [l for l in ls if not l.startswith("wrote ")],
                           *(("--bga", ",".join(self.only_bga)) if self.only_bga else ()),
                           *(x for k, v in zip(("--from", "--state", "--accept"), self.b.resume or ()) if v for x in (k, v)),
                           "--stages", fw(self.O + "/" + FAN_STAGES), "--progress", fw(self.O + "/" + FAN_PROGRESS))
        if not self.b.dry and rc in FAN_VERDICT["assign"] and at() == was:
            print("assign exited %s without writing %s" % (rc, self.rel(self.assign)))
            return FAN_CRASH
        return rc

    def hint(self):
        """Issue 291: when assign runs without --bga, which BGAs' data changed since the existing product (their
        fingerprints, planning.fanout.assign.changed); a line only, nothing else follows from it."""
        try:
            from Tools.KiCadDesignTools.planning.fanout import assign
            ch = assign.changed(self.cfg.dir)
        except Exception:
            return
        if not ch or len(ch) < 2:
            return
        same = [r for r, v in ch.items() if v == "same"]
        diff = [r for r, v in ch.items() if v != "same"]
        if same and diff:
            print("   (the data of %s changed or are not recorded, those of %s did not (fingerprints in %s): "
                  "--bga %s would keep %s)" % (", ".join("%s %s" % (r, ch[r]) for r in diff), ", ".join(same),
                                               self.rel(self.assign), ",".join(diff), ", ".join(same)))

    def sub_geometry(self):
        rc = self._offline(FANOUT_GEOMETRY, "geometry.log", lambda ls: ls[-8:])
        return self._made(rc, self.geom)

    def sub_draw(self):
        """What the route step does for the fan-out, nothing of the route groups: the zone fills dropped, the
        fan-out's own copper stripped, then planning.fanout.draw with --check (it places the back-side parts the
        fan-out placed first, issue 76; a product the geometry does not give again stops it, exit 3)."""
        B, D, O = self.b.BRD, self.b.D, self.O
        self.r.py(BOARDTEXT, D, "unfill", B, filt=quiet, out=O + "/draw.log")
        self.r.py(BOARDTEXT, D, "strip", B, FANOUT_GROUP, filt=quiet, out=O + "/draw.log", append=True)
        rc, data = self.r.py(FANOUT_DRAW, D, B, "--check", O + "/redraw", filt=quiet, out=O + "/draw.log", append=True,
                             ok=KEEP)
        echo(text(data).splitlines()[-6:])
        return rc

    def sub_drc(self):
        """Refill, save, DRC (the route step's command), then the project file again (KiCad rewrites it on a save).
        Exit 1 when the DRC has a hard type (any type but DRC_SOFT)."""
        js = self.O + "/drc.json"
        self.r.cli("pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--units", "mm", "--format", "json",
                   "-o", js, self.b.BRD, outputs=[js])
        self.b.project_quiet()
        if self.b.dry:
            return 0
        d = self.drc_counts()
        print(self.drc_line(d))
        return 1 if d["hard"] else 0

    def sub_check(self):
        rc, data = self.r.py(FANOUT_CHECK, self.b.D, self.b.BRD, "--json", self.O + "/fanout_check.json", filt=quiet,
                             out=self.O + "/fanout_check.txt", ok=KEEP)
        echo(grep(data, r"^== |^出到规则区外|^过孔|^\[\w+\] .*处$|^结论|^fanout check"))
        return self._made(rc, self.O + "/fanout_check.json") if rc in (0, 1) else rc

    # the summary -----------------------------------------------------------------------------------------------------
    def drc_counts(self):
        d = _json(self.O + "/drc.json")
        if d is None:
            return None
        c = collections.Counter(v["type"] for v in d.get("violations", []))
        return {"hard": dict(sorted((k, n) for k, n in c.items() if k not in DRC_SOFT)),
                "soft": dict(sorted((k, n) for k, n in c.items() if k in DRC_SOFT)),
                "unconnected": len(d.get("unconnected_items", []))}

    @staticmethod
    def drc_line(d):
        f = lambda m: ", ".join("%s %d" % kv for kv in m.items()) or "none"
        return "DRC: hard types %s; others %s; unconnected %d (apart)" % (f(d["hard"]), f(d["soft"]), d["unconnected"])

    def bga_lines(self):
        """One line per BGA from the assignment and the geometry; -> (lines, records)."""
        A, G = _json(self.assign), _json(self.geom)
        lines, recs = [], {}
        for ref, D in sorted(((A or {}).get("bga") or {}).items()):
            T, sv = D.get("totals", {}), D.get("solve", {})
            hi, lo = sv.get("high"), sv.get("low")
            pairs = D.get("pairs") or []
            caps = (D.get("capacitors") or {}).get("totals") or {}
            own = D.get("own_via") or {}
            gb = ((G or {}).get("bga") or {}).get(ref)
            rec = {"out": T.get("out"), "of": (T.get("out") or 0) + (T.get("left") or 0),
                   "high": [hi["out"], hi["of"]] if hi else None, "low": [lo["out"], lo["of"]] if lo else None,
                   "pairs": [sum(1 for p in pairs if not p.get("fail")), len(pairs)],
                   "parts": [caps.get("placed", 0), caps.get("wanted", 0)] if caps else None,
                   "own_via": {n: {"have": s.get("have"), "need": s.get("need"), "short": s.get("short", 0)}
                               for n, s in sorted(own.items())},
                   "geometry_findings": len(gb.get("problems") or []) if gb is not None else None}
            recs[ref] = rec
            lv = [("high %d / %d" % tuple(rec["high"])) if rec["high"] else None,
                  ("low %d / %d" % tuple(rec["low"])) if rec["low"] else None]
            lv = [x for x in lv if x]
            ov = ", ".join("%s %s / %s%s" % (n, s["have"], s["need"], " (%d short)" % s["short"] if s["short"] else " met")
                           for n, s in rec["own_via"].items()) or "none"
            lines.append("%s: balls %s / %s out%s, pairs %d / %d, back-side parts %s, own_via %s, geometry findings %s" % (
                ref, rec["out"], rec["of"], " (%s)" % ", ".join(lv) if lv else "", rec["pairs"][0], rec["pairs"][1],
                "%d / %d placed" % tuple(rec["parts"]) if rec["parts"] else "none listed", ov,
                "-" if rec["geometry_findings"] is None else rec["geometry_findings"]))
        return lines, recs

    def check_part(self):
        k = _json(self.O + "/fanout_check.json")
        if k is None:
            return None, "fan-out check: no report"
        kinds = collections.Counter()
        for B in (k.get("bga") or {}).values():
            for kind, n in (B.get("fail") or {}).items():
                kinds[kind] += n if isinstance(n, int) else len(n)
        kinds = {kk: n for kk, n in sorted(kinds.items()) if n}
        n = k.get("failures", 0)
        return {"failures": n, "kinds": kinds}, ("fan-out check: holds" if not n else "fan-out check: %d failures (%s)" % (
            n, ", ".join("%s %d" % kv for kv in kinds.items())))

    def finish(self, res, sel, T0):
        first = None
        for sub in sel:
            x = res.get(sub, {})
            if x.get("blocked") or x.get("exit") in (None, 0):
                continue
            first = (sub, x["exit"])
            break
        code = first[1] if first else 0
        parts = []
        for sub in sel:
            x = res[sub]
            if x.get("ran"):
                parts.append("%s runs" % sub if self.b.dry else "%s %s s exit %s" % (sub, x["seconds"], x["exit"]))
            elif x.get("blocked"):
                parts.append("%s not run" % sub)
            elif x.get("why") == "not needed":
                parts.append("%s not needed" % sub)
            else:
                parts.append("%s up to date (exit %s)" % (sub, "not recorded" if x.get("exit") is None else x["exit"]))
        print("fanout step: %d s; %s; exit %d%s" % (time.time() - T0, ", ".join(parts), code,
                                                   " (%s, the first sub-step that failed)" % first[0] if first else ""))
        if self.b.dry:
            return 0
        # the numbers from the products, unless the sub-step that writes them did not run through or was not run (its
        # product would be an older one); a sub-step outside the range: its product as it is
        ok = lambda s: res.get(s, {"done": True}).get("done")
        lines, recs = self.bga_lines() if ok("assign") else (["assign %s: no numbers" % (
            "not run" if res["assign"].get("blocked") else "did not run through")], {})
        if res.get("assign", {}).get("exit") == FAN_CRASH and not ok("assign"):      # issue 318
            lines = ["assign crashed (exit %d): no product made, no numbers (%s/assign.log)%s" % (
                FAN_CRASH, self.rel(self.O), "" if not os.path.isfile(self.assign) else "; %s is %s" % (self.rel(self.assign),
                "an earlier run's" if res["assign"].get("kept") else "not to be used (written before the crash, or without a record)"))]
        d = self.drc_counts() if ok("drc") else None
        chk, cline = self.check_part() if ok("check") else (None, "fan-out check: not run" if res["check"].get("blocked")
                                                              else "fan-out check: did not run through")
        echo(lines)
        print("%s; %s" % (self.drc_line(d) if d else "DRC: no report", cline))
        summary = {"exit": code, "first_failing": first[0] if first else None, "seconds": round(time.time() - T0, 1),
                   "subs": res, "bga": recs, "drc": d, "check": chk}
        with open(self.O + "/summary.json", "w", encoding="utf-8", newline="\n") as f:
            json.dump(summary, f, indent=1, sort_keys=True)
        return code


def need_keys(step):
    """Every key the pre-flight of `step` may name (NEEDS and WHEN)."""
    return list(NEEDS.get(step, ())) + [k for w in WHEN.get(step, ()) for k in w]


def _value(cfg, key):
    """(value or None, where it is written: "board.toml [layout] decap_limit") of a NEEDS key."""
    f, k = key.partition(":")[::2] if ":" in key else ("board.toml", key)
    if not k:
        return (True if os.path.isfile(cfg.path(f)) else None), f
    # place.toml with the core block's parts and areas (issue 71): a board may leave its own [parts] to the block
    d = cfg.data if f == "board.toml" else cfg.placement() if f == "place.toml" else cfg.datafile(f) if f.endswith(".toml") else {}
    for part in k.split("."):
        d = d.get(part) if isinstance(d, dict) else None
    sec, _, leaf = k.rpartition(".")
    return d, "%s [%s]%s" % (f, sec, " " + leaf) if sec else "%s [%s]" % (f, leaf)


def missing(cfg, step):
    """What `step` lacks in the board's data (NEEDS, WHEN, files named by keys, the schematic pages' modules, the
    template and stackup named): [text], empty when it can run."""
    out = []
    keys = list(NEEDS.get(step, ()))
    for w in WHEN.get(step, ()):
        if cfg.get(w[0]) is not None:
            keys += list(w[1:])
    for k in keys:
        v, where = _value(cfg, k)
        if v is None or v == "" or (k in NONEMPTY and not v):
            out.append(where if not k.endswith(":") else "the file %s" % where)
        elif k in FILE_KEYS and not os.path.isfile(cfg.path(v)):
            out.append("the file %s (%s)" % (v, where))
    if step == "sch" and cfg.get("schematic.pages"):
        for p in cfg.get("schematic.pages"):
            if not isinstance(p, dict) or not all(p.get(k) is not None for k in ("name", "number", "title")):
                out.append("board.toml [schematic] pages: name, number and title of every page (%r)" % (p,))
            elif not os.path.isfile(cfg.path(os.path.join("sch", p["name"] + ".py"))):
                out.append("the page module sch/%s.py" % p["name"])
    if step == "fanout":
        out += fanout_missing(cfg, bool(out))
    if step in ("project", "rules", "pcb-update"):
        t, s = cfg.get("board.template"), cfg.get("board.stackup")
        if t and not os.path.isfile(os.path.join(paths.TEMPLATES, t, t + ".kicad_pro")):
            out.append("board.toml board.template = %r: there is no templates/%s/%s.kicad_pro" % (t, t, t))
        if s and not os.path.isfile(os.path.join(paths.DATA, "stackups", s + ".toml")):
            out.append("board.toml board.stackup = %r: there is no Tools/KiCadDesignTools/data/stackups/%s.toml" % (s, s))
    return out


def preflight(cfg, steps):
    """Print what each of `steps` lacks -> True when every one can run."""
    bad = [(s, missing(cfg, s)) for s in steps]
    bad = [(s, m) for s, m in bad if m]
    for s, m in bad:
        print("step %s: missing %s" % (s, "; ".join(m)))
    if bad:
        print("nothing run: fill these in (the skeleton templates/skeleton has a line on each key; the keys in "
              "Tools/KiCadDesignTools/README.md), then run the step again")
    return not bad


def all_steps(cfg):
    """The steps of `all`: board.toml [build] all, or ALL (a board built from its data files alone)."""
    steps = list(cfg.get("build.all", ALL))
    bad = [s for s in steps if s not in STEPS or s in ("all", "compare", "init")]
    if bad:
        raise config.ConfigError("[build] all: %s are not steps (%s)" % (bad, ", ".join(ALL)))
    return steps


def compare(a, b, name):
    from Tools.KiCadDesignTools.analysis import board_diff, compare_runs
    code = compare_runs.main([a, b])
    pa, pb = os.path.join(a, name + ".kicad_pcb"), os.path.join(b, name + ".kicad_pcb")
    if os.path.isfile(pa) and os.path.isfile(pb):
        code = board_diff.main([pa, pb]) or code
    else:
        print("board_diff: no %s.kicad_pcb in both folders" % name)
    return code


def _repo_path(p):
    """A folder given on the command line: absolute, or relative to the repository root."""
    return os.path.normpath(p if os.path.isabs(p) else os.path.join(paths.REPO, p))


def template_name(src):
    """The board name of a template folder ([board] name of its board.toml). Read without config's checks: the
    skeleton has no layer roles yet."""
    import tomllib
    p = os.path.join(src, "board.toml")
    try:
        with open(p, "rb") as f:
            name = tomllib.load(f).get("board", {}).get("name")
    except FileNotFoundError:
        raise config.ConfigError("no board.toml in %s" % src)
    except tomllib.TOMLDecodeError as e:
        raise config.ConfigError("%s: %s" % (p, e))
    if not name:
        raise config.ConfigError("%s: [board] name is missing" % p)
    return name


def init(name, src=None, parent=None, dry=False):
    """A new board folder <parent>/<name> from a template folder (default the skeleton): its data files, the
    template's board name replaced. -> exit code (0 written, 2 refused)."""
    import fnmatch
    src = _repo_path(src or INIT_FROM)
    parent = _repo_path(parent or ".")
    dst = os.path.join(parent, name)
    if not name.isidentifier():
        print("init: %r is not a Python name (the board folder is imported as a package: letters, digits, _)" % name)
        return 2
    try:
        old_name = template_name(src)
    except config.ConfigError as e:
        print("init: the template %s: %s" % (src, e))
        return 2
    rel_src = os.path.relpath(src, paths.REPO).replace("\\", "/")
    rel_dst = os.path.relpath(dst, paths.REPO).replace("\\", "/")
    if rel_dst.startswith("..") or os.path.isabs(rel_dst):
        print("init: %s is not inside the repository %s (board folders are imported as packages of it)" % (dst, paths.REPO))
        return 2
    if not all(p.isidentifier() for p in rel_dst.split("/")):
        print("init: every folder of %s must be a Python name (the board folder is imported as a package)" % rel_dst)
        return 2
    if os.path.exists(dst):
        print("init: %s exists already: nothing written" % rel_dst)
        return 2
    skip = lambda n: any(fnmatch.fnmatch(n, g) for g in GENERATED)
    files = []
    for root, dirs, names in os.walk(src):
        dirs[:] = sorted(d for d in dirs if not skip(d))
        for n in sorted(names):
            if not skip(n):
                files.append(os.path.relpath(os.path.join(root, n), src))
    # the folder path first (comments and commands naming the template's folder), then the bare board name
    subs = [(rel_src, rel_dst), (rel_src.replace("/", "\\"), rel_dst.replace("/", "\\")),
            (rel_src.replace("/", "."), rel_dst.replace("/", ".")), (old_name, name)]
    print("# init %s from %s (template board %s): %d files" % (rel_dst, rel_src, old_name, len(files)))
    renamed = edited = 0
    for f in files:
        # the core block (issue 71, decision #60): carried to the new board byte for byte, no name replaced
        block = f.replace("\\", "/").split("/")[0] == config.CORE
        to = f if block else f.replace(old_name, name)
        a, b = os.path.join(src, f), os.path.join(dst, to)
        text = os.path.splitext(f)[1].lower() in TEXT and not block
        if dry:
            print("cp %s %s%s" % (_q(a), _q(b), "   # name replaced in the text" if text else ""))
            continue
        os.makedirs(os.path.dirname(b), exist_ok=True)
        data = open(a, "rb").read()
        if text:
            s = data.decode("utf-8")
            for x, y in subs:
                s = s.replace(x, y)
            edited += s.encode("utf-8") != data
            data = s.encode("utf-8")
        open(b, "wb").write(data)
        renamed += to != f
    if dry:
        return 0
    print("wrote %s: %d files (%d renamed, %d with the name replaced); board %s, package %s" % (
        rel_dst, len(files), renamed, edited, name, rel_dst.replace("/", ".")))
    try:
        cfg = config.load(dst)
        steps = all_steps(cfg)
    except config.ConfigError as e:
        # the skeleton: no layer roles yet
        print("board.toml: %s" % e)
        print("next: fill in the data files (each key has a commented line saying what it is), first board.toml [board] "
              "(%s) and [layers] roles; then python -m Tools.KiCadDesignTools.build %s project; every step lists what it "
              "still lacks" % (", ".join(k.split(".")[1] for k in PROJECT_KEYS + ("board.profile",)), rel_dst))
        return 0
    lack = [s for s in steps if missing(cfg, s)]
    print("next: python -m Tools.KiCadDesignTools.build %s all   (or one step at a time, in this order: %s)%s"
          % (rel_dst, " | ".join(steps), "; the data lack what the steps %s need (a step lists it)" % ", ".join(lack)
             if lack else ""))
    return 0


def main(argv):
    flags = {"--dry-run": False, "--skip-match": False, "--no-render": False, "--no-wait": False, "--force": False}
    out = upto = src = parent = stage = only = bga = state = accept = None
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in flags:
            flags[a] = True
        elif a in ("--out", "--upto", "--from", "--parent", "--stage", "--only", "--bga", "--state", "--accept"):
            if i + 1 >= len(argv):
                print("%s needs a value" % a)
                return 2
            v = argv[i + 1]
            if a == "--out":
                out = v
            elif a == "--upto":
                upto = v
            elif a == "--stage":
                stage = v                            # passed on to spec_check as it is (spec_check checks it)
            elif a == "--from":
                src = v                              # init: the template folder; fanout: the first sub-step
            elif a == "--only":
                only = v
            elif a == "--bga":
                bga = v
            elif a == "--state":
                state = v
            elif a == "--accept":
                accept = v
            else:
                parent = v
            i += 1
        elif a.startswith("--"):
            print("unknown option %s\n" % a + __doc__)
            return 2
        else:
            args.append(a)
        i += 1
    try:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)     # progress shows in a log file as it happens
    except Exception:
        pass
    if args[:1] == ["init"]:
        if len(args) != 2:
            print(__doc__)
            return 2
        return init(args[1], src, parent, dry=flags["--dry-run"])
    if len(args) < 2 or args[1] not in STEPS:
        print(__doc__)
        return 2
    fan = args[1] == "fanout"
    if parent or (src and not fan):
        print("--from / --parent belong to init (--from also to fanout: its first sub-step)")
        return 2
    if (only or flags["--force"] or bga) and not fan:
        print("--only / --force / --bga belong to the fanout step")
        return 2
    resume = None
    if fan and src and src not in FAN_SUBS:           # issue 310: a stage of the solve: assign from there
        from Tools.KiCadDesignTools.planning.fanout import stages
        if ":" in src or src in stages.FROM:
            resume, src = (src, state, accept), "assign"
    if (state or accept) and not resume:
        print("--state / --accept belong to the fanout step's --from with a stage of the solve (level2, level3, paths, window, product)")
        return 2
    if upto and args[1] not in ("route", "fanout", "all"):
        print("--upto belongs to the route step (a group) and the fanout step (a sub-step)")
        return 2
    try:
        cfg = config.load(args[0])
    except config.ConfigError as e:
        print("board.toml: %s" % e)
        return 2
    step = args[1]
    if step == "compare":
        if len(args) != 4:
            print("compare needs two out folders")
            return 2
        return compare(args[2], args[3], cfg.name)
    if len(args) != 2:
        print(__doc__)
        return 2
    try:
        steps = all_steps(cfg) if step == "all" else [step]
        if not preflight(cfg, steps):                # what the board's data lacks, before anything runs (also --dry-run)
            return 2
    except config.ConfigError as e:
        print("board data: %s" % e)
        return 2
    if step in BOARD_FILE and not flags["--dry-run"] and not os.path.isfile(cfg.pcb):
        print("step %s: there is no %s yet: run the project step (and sch, pcb-update for the parts) first"
              % (step, os.path.basename(cfg.pcb)))
        return 2
    b = Build(cfg, out or os.path.join(cfg.dir, "out"), dry=flags["--dry-run"], skip_match=flags["--skip-match"], upto=upto,
              render=not flags["--no-render"], stage=stage, only=only, start=src, force=flags["--force"], bga=bga,
              resume=resume)
    if fan:
        try:
            FanStage.selection(b)                    # the options named before anything waits or runs
        except config.ConfigError as e:
            print("step fanout: %s" % e)
            return 2
    if flags["--dry-run"]:
        print("# dry run: %s %s (out %s)" % (cfg.name, step, b.out_root))
        try:
            return getattr(b, "step_" + step.replace("-", "_"))()
        except config.ConfigError as e:
            print("step %s stopped: %s" % (step, e))
            return 2
    locks = heavy.kicad_lock(cfg.dir)
    if locks and not (step == "finish" and os.environ.get("FINISH_BOARD")):
        print("KiCad has the project open (%s): nothing written" % ", ".join(locks))
        return 2
    print("# %s" % heavy.low_priority())
    # another run holding the lock: queue (heavy.WAIT, PCB_HEAVY_WAIT; --no-wait: give up), exit heavy.BUSY at the limit
    with heavy.HeavyLock("Tools.KiCadDesignTools.build %s %s" % (cfg.name, step), wait=0 if flags["--no-wait"] else None):
        # with the lock had: a kicad-cli outside the lock (a stray one). Not for fanout (issue 276): it queues like
        # core.heavy and nothing more (issue 260's conflict stays as it is for the other steps)
        others = [] if fan else heavy.running(("kicad-cli.exe",))
        if others:
            print("a KiCad process is running already (%s): one at a time" % ", ".join(others))
            return 2
        try:
            return getattr(b, "step_" + step.replace("-", "_"))()
        except Stop as s:
            print("step %s stopped: %s" % (step, s))
            return s.code
        except config.ConfigError as e:                 # a value the pre-flight does not list: named, no traceback
            print("step %s stopped: %s" % (step, e))
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
