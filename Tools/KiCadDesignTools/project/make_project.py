"""Create a board's KiCad project files from its template and board.toml (RUL-1).

    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.project.make_project <board dir>            writes .kicad_pro; .kicad_pcb only if missing
    D:\\KiCad\\bin\\python.exe -m Tools.KiCadDesignTools.project.make_project <board dir> --new-pcb  also replaces the board with an empty one

Starts from templates/<[board] template>/ (the rule profile's template, e.g. templates/C-bga-065/: its floors, track
widths, via sizes and net classes Default / PWR / XTAL are the profile's values, RUL-1) and applies the board's data
(board.toml):

  .kicad_pro   the template's, plus: board-level floors that differ from the profile ([project.floors], optional),
               track widths and via sizes when the board sets its own ([project], optional), differential pairs
               ([project.diff_pairs]: width, gap, via_gap), net classes ([netclasses]: a class of the template is
               changed in place, a new one is added after them; a class with diff_pair = "<pair>" takes that pair's
               width as its track and pair width, its gap and its via_gap as diff_pair_gap / diff_pair_via_gap) and
               the net-class membership ([netclass_patterns], partly from pins.csv)
  .kicad_pcb   empty board from the template's, with the copper layers of [layers] and the fab stackup [board]
               stackup (Tools/KiCadDesignTools/data/stackups/; true thicknesses: KiCad's length rules add the height of
               every via, so a default stackup gives wrong lengths); on an existing board only the copper rows of the
               layer table are brought to [layers] (core.boardtext.sync_layers)
  .kicad_dru   copied from the template only when the board has none; after that it is the board's, written by hand,
               except the block between the template's "rule areas" markers: the profile's rule-area rules, written
               on every run for the names of place.toml [rule_areas] areas (cfg.rule_areas(); no area: no such rule),
               so that the template names no board's areas. Every rule name of the template's rule file (its block
               as written for the board) is looked for in it: missing ones are listed (a warning, the board may have
               dropped a rule on purpose)
  <lib>.pretty, fp-lib-table   footprints derived from KiCad's stock ones ([[footprints.derived]])

The .kicad_pro is always regenerated (edit board.toml, not the file; KiCad also rewrites the file when the user closes
the project, RUL-4). The board is never overwritten without --new-pcb (PROC-13).
"""
import csv, json, os, re, sys

from Tools.KiCadDesignTools.core import boardtext, config, paths, stackup
from Tools.KiCadDesignTools.rules import drc_probe


def template(cfg):
    t = cfg.need("board.template")
    if not os.path.isfile(os.path.join(paths.TEMPLATES, t, t + ".kicad_pro")):
        raise config.ConfigError("%s: [board] template = %r: there is no templates/%s/%s.kicad_pro" % (cfg.toml, t, t, t))
    return os.path.join(paths.TEMPLATES, t, t)


def layers(cfg):
    """The copper rows of the layer table: (KiCad id, name, type, user name or None), top to bottom."""
    return [(l.id, l.kicad, l.kicad_type, l.user) for l in cfg.layers]


def stackup_text(st):
    out = ['\t\t(stackup', '\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))', '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))']
    n = 0
    for r in st.rows:
        if r[0] == "mask":
            side = "Top" if r[1].startswith("F") else "Bottom"
            out.append('\t\t\t(layer "%s" (type "%s Solder Mask") (thickness %g) (material "%s") (epsilon_r %g) (loss_tangent %g))'
                       % (r[1], side, r[2], r[3], r[4], st.mask_loss_tangent))
        elif r[0] == "cu":
            out.append('\t\t\t(layer "%s" (type "copper") (thickness %g))' % (r[1], r[2]))
        else:
            n += 1
            subs = " addsublayer ".join('(thickness %g) (material "%s") (epsilon_r %g) (loss_tangent %g)' % (s + (st.loss_tangent,))
                                        for s in r[2])
            out.append('\t\t\t(layer "dielectric %d" (type "%s") %s)' % (n, r[1], subs))
    out += ['\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))', '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))',
            '\t\t\t(copper_finish "%s")' % st.copper_finish, '\t\t\t(dielectric_constraints yes)', '\t\t)']
    return "\n".join(out) + "\n"


def sync_layers(cfg, path):
    """Bring the copper rows of an existing board's layer table to [layers]. True when it wrote."""
    return boardtext.sync_layers(path, layers(cfg))


def make_pcb(cfg, path):
    st = stackup.for_board(cfg)
    s = open(template(cfg) + ".kicad_pcb", encoding="utf-8").read()
    s = re.sub(r"\(thickness [\d.]+\)", "(thickness %g)" % st.thickness(), s, count=1)
    cu = boardtext.layer_rows(layers(cfg))
    # the template's copper rows (two on templates/common, six on templates/C-bga-065) become the board's
    s, k = re.subn(r'(?:\t\t\(\d+ "(?:F|B|In\d+)\.Cu" (?:signal|power|mixed|jumper)(?: "[^"]*")?\)\n)+', lambda m: cu, s, count=1)
    assert k == 1, "template layer table not found"
    # the template's stackup (if it has one) is replaced by the board's
    s = re.sub(r"\t\t\(stackup\n.*?\n\t\t\)\n", "", s, count=1, flags=re.S)
    assert "(stackup" not in s
    s, k = re.subn(r"\t\(setup\n", lambda m: "\t(setup\n" + stackup_text(st), s, count=1)
    assert k == 1
    # pad_to_mask_clearance stays at the template value (0.1016); the two BGAs get 0 on the footprint when placed.
    open(path, "w", encoding="utf-8", newline="\n").write(s)


def net_patterns(cfg):
    """[(net class, pattern)]: the pins.csv rows of the listed groups, then [netclass_patterns] nets."""
    np = cfg.get("netclass_patterns", {})
    groups = np.get("groups", {})
    pats = []
    if np.get("pins"):
        for row in csv.DictReader(open(cfg.path(np["pins"]), encoding="utf-8")):
            cls = groups.get(row["group"])
            if cls and row["signal"]:
                pats.append((cls, row["signal"]))
    pats += [tuple(p) for p in np.get("nets", [])]
    return pats


def make_pro(cfg, path):
    d = json.load(open(template(cfg) + ".kicad_pro", encoding="utf-8"))
    ds = d["board"]["design_settings"]
    # the profile's floors are the template's; [project.floors] only where this board differs
    for k, v in cfg.get("project.floors", {}).items():
        assert k in ds["rules"], k
        ds["rules"][k] = v
    pr = cfg.get("project", {})
    pairs = pr.get("diff_pairs", {})
    if "track_widths" in pr:
        ds["track_widths"] = list(pr["track_widths"])
    if "via_dimensions" in pr:
        ds["via_dimensions"] = [{"diameter": v["diameter"], "drill": v["drill"]} for v in pr["via_dimensions"]]
    ds["diff_pair_dimensions"] = [{"gap": 0.0, "via_gap": 0.0, "width": 0.0}] + \
                                 [{"gap": p["gap"], "via_gap": p["via_gap"], "width": p["width"]} for p in pairs.values()]
    ns = d["net_settings"]
    # the template's classes (the profile's Default, PWR, XTAL) first, in their order; a board class of the same name
    # changes that one in place, the others follow in board.toml order (fields left out: Default's, priority required)
    classes = list(ns["classes"])
    base = next(c for c in classes if c["name"] == "Default")
    for name, nc in cfg.get("netclasses", {}).items():
        i = next((j for j, c in enumerate(classes) if c["name"] == name), None)
        if i is None and "priority" not in nc:
            raise config.ConfigError("%s: [netclasses] %s needs a priority (it is not a class of the template)" % (cfg.toml, name))
        c = dict(classes[i] if i is not None else base, name=name)
        for k in ("via_diameter", "via_drill", "priority", "clearance"):
            if k in nc:
                c[k] = nc[k]
        if nc.get("diff_pair"):
            p = pairs[nc["diff_pair"]]
            c.update(track_width=p["width"], diff_pair_width=p["width"], diff_pair_gap=p["gap"], diff_pair_via_gap=p["via_gap"])
        elif "track_width" in nc:
            c["track_width"] = nc["track_width"]
        if i is None:
            classes.append(c)
        else:
            classes[i] = c
    ns["classes"] = classes
    # Template patterns first (PWR and XTAL by name), then this board's. Wildcards: only '*' works.
    pats = [p for p in ns["netclass_patterns"]]
    have = {(p["netclass"], p["pattern"]) for p in pats}
    for cls, pat in net_patterns(cfg):
        if (cls, pat) not in have:
            pats.append({"netclass": cls, "pattern": pat}); have.add((cls, pat))
    ns["netclass_patterns"] = pats
    d["meta"]["filename"] = cfg.name + ".kicad_pro"
    d["pcbnew"]["last_paths"]["step"] = ""
    json.dump(d, open(path, "w", encoding="utf-8", newline="\n"), indent=2, ensure_ascii=False)
    return len(classes), len(pats)


# The template rule file's block of rule-area rules: between these two marker lines (the first is matched by its
# start), {A.intersectsArea} / {A.enclosedByArea} (any of A, B and any area function) stand for the board's rule
# areas, and lines starting with "#:" are notes of the template only.
AREA_BEGIN = "# >>> rule areas"
AREA_END = "# <<< rule areas"
AREA_BLOCK = re.compile(r"^%s[^\n]*\n.*?^%s[^\n]*(?:\n|\Z)" % (re.escape(AREA_BEGIN), re.escape(AREA_END)), re.S | re.M)
AREA_SLOT = re.compile(r"\{([AB])\.(\w+)\}")


def area_block(tpl, areas):
    """The template's rule-area block written for the rule areas `areas` (names, in order): every slot
    {A.f} becomes (A.f('<area 1>') || A.f('<area 2>') ...); no rule at all when there are no areas. None when the
    template has no block."""
    m = AREA_BLOCK.search(tpl)
    if not m:
        return None
    lines = [l for l in m.group(0).rstrip("\n").split("\n") if not l.startswith("#:")]
    head, body, end = lines[0], "\n".join(lines[1:-1]), lines[-1]
    names = [r[0] for r in drc_probe.parse_rules(body)]
    if not areas:
        return "%s\n# No rule areas in place.toml [rule_areas] yet; the template's area rules are written here when there are:\n" \
               "# %s.\n%s\n" % (head, ", ".join(names), end)
    body = AREA_SLOT.sub(lambda s: "(%s)" % " || ".join("%s.%s('%s')" % (s.group(1), s.group(2), a) for a in areas), body)
    return "%s\n# Rule areas (place.toml [rule_areas]): %s\n%s\n%s\n" % (head, ", ".join(areas), body, end)


def rule_file(cfg, path):
    """The board's rule file. When there is none: the template's, its rule-area block written for the board's rule
    areas (place.toml [rule_areas]). An existing file is the board's, edited by hand: only its rule-area block (between
    the markers) is rewritten, when the areas or the template's block changed; a file without the block (written before
    it existed) keeps its own area rules, and the rule areas it does not name are reported.
    -> (what happened: "copied", "areas", "kept" or "none" (no template rule file), the template's rule names the
    board's file lacks, notes)."""
    src = template(cfg) + ".kicad_dru"
    if not os.path.isfile(src):
        return "none", [], []
    tpl = open(src, encoding="utf-8").read()
    areas = cfg.rule_areas()
    block = area_block(tpl, areas)
    want = tpl if block is None else AREA_BLOCK.sub(lambda m: block, tpl, count=1)
    notes = []
    if block is not None and not areas:
        notes.append("no rule areas in place.toml [rule_areas] yet: the template's area rules are left out")
    if not os.path.exists(path):
        open(path, "w", encoding="utf-8", newline="\n").write(want)
        return "copied", [], notes
    text, did = open(path, encoding="utf-8").read(), "kept"
    if block is not None:
        if AREA_BLOCK.search(text):
            new = AREA_BLOCK.sub(lambda m: block, text, count=1)
            if new != text:
                open(path, "w", encoding="utf-8", newline="\n").write(new)
                text, did = new, "areas"
        else:
            miss = [a for a in areas if "'%s'" % a not in text]
            if miss:
                notes.append("warning: the rule file has no rule-area block (markers %s ... %s) and names no rule area %s "
                             "of place.toml [rule_areas]" % (AREA_BEGIN, AREA_END, ", ".join(miss)))
    have = {r[0] for r in drc_probe.parse_rules(text)}
    return did, [r[0] for r in drc_probe.parse_rules(want) if r[0] not in have], notes


def make_footprints(cfg):
    """The board's footprint library <lib>.pretty: footprints derived from KiCad's stock ones ([[footprints.derived]]),
    and fp-lib-table naming it. -> the new footprint names."""
    name = cfg.need("board.lib")
    lib = os.path.join(cfg.dir, name + ".pretty")
    os.makedirs(lib, exist_ok=True)
    made = []
    for fp in cfg.get("footprints.derived", []):
        s = open(os.path.join(paths.KICAD_FP, fp["lib"] + ".pretty", fp["footprint"] + ".kicad_mod"), encoding="utf-8").read()
        a, b = fp["pad_size"]
        old, new = "(size %g %g)" % (a, a), "(size %g %g)" % (b, b)
        assert s.count(old) == fp["pads"], "stock footprint changed"
        s = s.replace(old, new).replace('(footprint "%s"' % fp["footprint"], '(footprint "%s"' % fp["name"], 1)
        assert '(footprint "%s"' % fp["name"] in s
        open(os.path.join(lib, fp["name"] + ".kicad_mod"), "w", encoding="utf-8", newline="\n").write(s)
        made.append(fp["name"])
    open(os.path.join(cfg.dir, "fp-lib-table"), "w", encoding="utf-8", newline="\n").write(
        '(fp_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.pretty") '
        '(options "") (descr "Project footprints"))\n)\n' % (name, name))
    return made


def main(argv):
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    try:
        return run(argv)
    except (config.ConfigError, stackup.StackupError) as e:     # a key or file the board has not given yet: named
        print("make_project: %s" % e)
        return 2


def run(argv):
    cfg = config.load(argv[0])
    NAME = cfg.name
    stem = os.path.join(cfg.dir, NAME)
    if any(f.endswith(".lck") for f in os.listdir(cfg.dir)):
        sys.exit("KiCad has this project open (lock file present): close it first, it would overwrite the .kicad_pro")
    st = stackup.for_board(cfg)
    nc, n = make_pro(cfg, stem + ".kicad_pro")
    print("wrote %s.kicad_pro: %d net classes, %d patterns" % (NAME, nc, n))
    if "--new-pcb" in argv[1:] or not os.path.exists(stem + ".kicad_pcb"):
        make_pcb(cfg, stem + ".kicad_pcb")
        print("wrote %s.kicad_pcb: empty, %d copper layers, stackup %.4f mm" % (NAME, len(cfg.layers), st.thickness()))
    else:
        print("kept the existing %s.kicad_pcb (pass --new-pcb to replace it with an empty board)%s" % (
            NAME, "; its layer table rewritten to LAYERS" if sync_layers(cfg, stem + ".kicad_pcb") else ""))
    tpl = cfg.need("board.template")
    did, miss, notes = rule_file(cfg, stem + ".kicad_dru")
    areas = cfg.rule_areas()
    if did == "copied":
        print("wrote %s.kicad_dru: the template's rule file (templates/%s), rule areas %s; edit it for this board (not "
              "between the rule-area markers)" % (NAME, tpl, ", ".join(areas) or "none"))
    elif did == "areas":
        print("rewrote the rule-area block of %s.kicad_dru: rule areas %s" % (NAME, ", ".join(areas) or "none"))
    for note in notes:
        print(note)
    if miss:
        print("warning: %s.kicad_dru has no rule %s of the template's rule file (templates/%s)" % (NAME, ", ".join(miss), tpl))
    elif did in ("kept", "areas"):
        print("%s.kicad_dru holds every rule name of the template's rule file (templates/%s)" % (NAME, tpl))
    made = make_footprints(cfg)
    if made:
        print("wrote %s.pretty/%s.kicad_mod and fp-lib-table" % (cfg.need("board.lib"), ", ".join(made)))
    else:
        print("wrote %s.pretty (no derived footprint: [[footprints.derived]]) and fp-lib-table" % cfg.need("board.lib"))
    vh = cfg.get("project.via_heights", [])
    if vh:
        print("via heights counted in net lengths: %s mm" % ", ".join(
            "%s-%s %.4f" % (a, b, st.via_height(cfg.kicad(a), cfg.kicad(b))) for a, b in vh))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
