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
               the net-class membership ([netclass_patterns], partly from pins.csv); with [schematic]
               single_pin_nets the ERC check isolated_pin_label set to ignore (issue 205: those nets are checked
               against the list by schematic.check; without the key the template's ERC severities as they are)
  .kicad_pcb   empty board from the template's, with the copper layers of [layers] and the fab stackup [board]
               stackup (Tools/KiCadDesignTools/data/stackups/; true thicknesses: KiCad's length rules add the height of
               every via, so a default stackup gives wrong lengths); on an existing board only the copper rows of the
               layer table are brought to [layers] (core.boardtext.sync_layers)
  .kicad_dru   copied from the template only when the board has none; after that it is the board's, written by hand,
               except the block between the template's "rule areas" markers: the profile's rule-area rules, written
               on every run for the names of place.toml [rule_areas] areas (cfg.rule_areas(); no area: no such rule),
               so that the template names no board's areas. Per area (issue 130): an area of place.toml may give its
               own in-area values, `width = [min, max]` (a signal track wholly inside: min..max; a track that
               touches the area: at least min), `via = [diameter, drill]` (a via wholly inside: at least that;
               annular ring (diameter - drill) / 2), `clearance`; a key left out keeps the template's value. Areas
               with the same values are one group, numbered by their first area: group 1's rules keep the
               template's names (bga_width, bga_width_inside, bga_via, bga_clearance), group N's take the suffix _gN;
               each template rule is written once per group, in group order (an object that touches areas of two
               groups gets the later group's rule, KiCad's later-wins). With no area values the block is the one
               written before issue 130, byte for byte. Every rule name of the template's rule file (its block
               as written for the board) is looked for in it: missing ones are listed (a warning, the board may have
               dropped a rule on purpose)
  <lib>.pretty, fp-lib-table   footprints derived from KiCad's stock ones ([[footprints.derived]]) and made from data
               ([[footprints.made]]: kinds chip2 and grid, project.footprint, issue 143; checked before anything is
               written: a fault stops the step, exit 2, naming it; a made footprint no table declares any more is
               removed; a file this tool did not write is never overwritten)

The .kicad_pro is always regenerated (edit board.toml, not the file; KiCad also rewrites the file when the user closes
the project, RUL-4). The board is never overwritten without --new-pcb (PROC-13).
"""
import csv, json, os, re, sys

from Tools.KiCadDesignTools.core import boardtext, config, paths, stackup
from Tools.KiCadDesignTools.project import footprint
from Tools.KiCadDesignTools.rules import condition, drc_probe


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


def erc_settings(cfg, d):
    """The project's ERC severities for the board (issue 205): with [schematic] single_pin_nets, `isolated_pin_label`
    (a label on one pin) is ignored, those nets being checked against the list by schematic.check; without it the
    template's severities stay as they are. -> d"""
    if cfg.get("schematic.single_pin_nets"):
        d.setdefault("erc", {}).setdefault("rule_severities", {})["isolated_pin_label"] = "ignore"
    return d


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
    erc_settings(cfg, d)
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


AREA_KEYS = ("width", "via", "clearance")     # place.toml [rule_areas] areas: an area's own in-area values (issue 130)
_PLACEHOLDER = "__area__"


def _block_parts(tpl):
    """(head line, [text between rules or a rule's text], end line) of the template's block, the "#:" lines left
    out; None when the template has no block. A rule's text starts at its `(rule "` line and ends where its
    parentheses close (parentheses inside double quotes not counted)."""
    m = AREA_BLOCK.search(tpl)
    if not m:
        return None
    lines = [l for l in m.group(0).rstrip("\n").split("\n") if not l.startswith("#:")]
    parts, cur, depth = [], [], 0
    for l in lines[1:-1]:
        if depth == 0 and l.startswith("(rule "):
            if cur:
                parts.append(("text", "\n".join(cur)))
            cur = []
        cur.append(l)
        if depth or l.startswith("(rule "):
            depth += sum({"(": 1, ")": -1}.get(c, 0) for c in re.sub(r'"[^"]*"', '""', l))
            if depth == 0:
                parts.append(("rule", "\n".join(cur)))
                cur = []
    if cur:
        parts.append(("text", "\n".join(cur)))
    return lines[0], parts, lines[-1]


def _fill(text, names):
    """A rule text with its slots written for the areas `names`."""
    return AREA_SLOT.sub(lambda s: "(%s)" % " || ".join("%s.%s('%s')" % (s.group(1), s.group(2), a) for a in names), text)


def _role(rule_text):
    """What a template area rule sets (busroute.profile's reading, rules.condition): "width_in" (track width of a
    track wholly inside: min, opt = w, max = w_max), "width_touch" (a track that touches: min, opt = w), "via"
    (via_diameter, hole_size, annular_width minimums), "clearance", or None (copied as it is)."""
    from Tools.KiCadDesignTools.routing.busroute.profile import Profile
    if "(constraint track_segment_length" in rule_text:   # issue 228 round 4: the shortest segment, k x a width
        return "seg_wide" if "A.Width" in rule_text else "seg"
    p = Profile()
    p._read_dru(_fill(rule_text, [_PLACEHOLDER]))
    vals = p.area_values.get(_PLACEHOLDER, {})
    if "w" in vals:
        return "width_in"
    if "via" in vals:
        return "via"
    if "clr" in vals:
        return "clearance"
    sc = condition.area_scope(_fill(re.search(r'\(condition\s+"([^"]*)"\)', rule_text).group(1), [_PLACEHOLDER])) \
        if '(condition "' in rule_text else None
    if sc is not None and sc.kind == "in" and sc.touch and "(constraint track_width" in rule_text:
        return "width_touch"
    return None


def _num(v):
    return "%g" % round(v, 6)


def _set(text, constraint, field, value):
    """The rule text with `(field <old>mm)` of `(constraint <constraint> ...)` set to `value` (left as it is when the
    old value is the same, so that the template's own spelling stays)."""
    m = re.search(r"\(constraint\s+%s\b[^\n]*" % constraint, text)
    if not m:
        return text
    seg = m.group(0)
    k = re.search(r"\(%s\s+([-\d.]+)mm\)" % field, seg)
    if not k or abs(float(k.group(1)) - value) < 1e-9:
        return text
    seg2 = seg[:k.start(1)] + _num(value) + seg[k.end(1):]
    return text[:m.start()] + seg2 + text[m.end():]


def _with_values(rule_text, role, v, k=None):
    if role == "width_in":
        for f, x in (("min", v.w), ("opt", v.w), ("max", v.w_max)):
            rule_text = _set(rule_text, "track_width", f, x)
    elif role == "width_touch":
        for f, x in (("min", v.w), ("opt", v.w)):
            rule_text = _set(rule_text, "track_width", f, x)
    elif role == "via":
        rule_text = _set(rule_text, "via_diameter", "min", v.via[0])
        rule_text = _set(rule_text, "hole_size", "min", v.via[1])
        rule_text = _set(rule_text, "annular_width", "min", (v.via[0] - v.via[1]) / 2)
    elif role == "clearance":
        rule_text = _set(rule_text, "clearance", "min", v.clr)
    elif role in ("seg", "seg_wide"):                       # issue 228 round 4: min_seg_k x the area's narrowest
        from Tools.KiCadDesignTools.routing.busroute.profile import Profile        # (widest) width
        W = v.w if role == "seg" else v.w_max
        rule_text = _set(rule_text, "track_segment_length", "min", (Profile.min_seg_k if k is None else k) * W)     # 266: the board's
        if role == "seg_wide":
            rule_text = re.sub(r"A\.Width > [\d.]+mm", "A.Width > %smm" % _num(W), rule_text)
    return rule_text


def template_values(tpl):
    """The template block's in-area values (busroute.profile AreaValues: w, w_max, clr, via), read from its rules as
    the rule reader reads a board's; None when the template has no block."""
    from Tools.KiCadDesignTools.routing.busroute.profile import Profile
    parts = _block_parts(tpl)
    if parts is None:
        return None
    p = Profile()
    p._read_dru(_fill("\n".join(t for k, t in parts[1] if k == "rule"), [_PLACEHOLDER]))
    return p.area(_PLACEHOLDER)


def area_values(cfg, tpl=None):
    """{name: AreaValues} of the board's rule areas in place.toml order: an area's own `width` = [min, max],
    `via` = [diameter, drill], `clearance` (place.toml [rule_areas] areas, issue 130), the template block's value
    for a key it leaves out. {} when the template has no rule file or no block. ConfigError on a malformed value."""
    if tpl is None:
        src = template(cfg) + ".kicad_dru"
        if not os.path.isfile(src):
            return {}
        tpl = open(src, encoding="utf-8").read()
    base = template_values(tpl)
    if base is None:
        return {}
    names = cfg.rule_areas()
    out = {}
    where = "%s place.toml [rule_areas]" % cfg.dir
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0
    for a in cfg.rule_area_decls():
        v = base
        if "width" in a:
            w = a["width"]
            if not (isinstance(w, list) and len(w) == 2 and all(num(x) for x in w) and w[0] <= w[1]):
                raise config.ConfigError("%s: area %s: width = %r (two widths [min, max] in mm, min <= max)" % (where, a["name"], w))
            v = v._replace(w=float(w[0]), w_max=float(w[1]))
        if "via" in a:
            d = a["via"]
            if not (isinstance(d, list) and len(d) == 2 and all(num(x) for x in d) and d[0] > d[1]):
                raise config.ConfigError("%s: area %s: via = %r ([diameter, drill] in mm, diameter > drill)" % (where, a["name"], d))
            v = v._replace(via=(float(d[0]), float(d[1])))
        if "clearance" in a:
            if not num(a["clearance"]):
                raise config.ConfigError("%s: area %s: clearance = %r (mm, > 0)" % (where, a["name"], a["clearance"]))
            v = v._replace(clr=float(a["clearance"]))
        out[a["name"]] = v
    assert list(out) == names
    return out


def _key(v):
    return (round(v.w, 6), round(v.w_max, 6), round(v.clr, 6), round(v.via[0], 6), round(v.via[1], 6))


def area_groups(cfg, tpl=None):
    """[(suffix, [names], AreaValues)]: the rule areas with the same in-area values as one group, numbered in the
    order of their first area in place.toml; suffix "" for the first group (the template's rule names), "_g2",
    "_g3" ... for the others (issue 130). [] without areas or without a template block."""
    vals = area_values(cfg, tpl)
    groups = []
    for n, v in vals.items():
        g = next((g for g in groups if _key(g[2]) == _key(v)), None)
        if g is None:
            groups.append(("" if not groups else "_g%d" % (len(groups) + 1), [n], v))
        else:
            g[1].append(n)
    return groups


def _describe(v):
    return "track %s-%s, clearance %s, via %s / %s" % (_num(v.w), _num(v.w_max), _num(v.clr), _num(v.via[0]), _num(v.via[1]))


def area_block(tpl, areas, groups=None, seg_k=None):
    """The template's rule-area block written for the rule areas `areas` (names, in order): every slot
    {A.f} becomes (A.f('<area 1>') || A.f('<area 2>') ...); no rule at all when there are no areas. None when the
    template has no block. groups: area_groups() (issue 130); each rule of the template is written once per group,
    in group order, the first group's under the template's name and the others' with the suffix _g2, _g3 ...,
    each naming its group's areas with its values (the template's for every value the areas leave out). seg_k: the
    shortest-segment factor of the bga_min_segment rules (issue 266: the board's, profile.min_seg_k_of; None: the
    profile's default). Without
    groups, or with one group of the template's values, the block is the one written before issue 130, byte for byte."""
    bp = _block_parts(tpl)
    if bp is None:
        return None
    head, parts, end = bp
    if not areas:
        names = [r[0] for r in drc_probe.parse_rules("\n".join(t for _, t in parts))]
        return "%s\n# No rule areas in place.toml [rule_areas] yet; the template's area rules are written here when there are:\n" \
               "# %s.\n%s\n" % (head, ", ".join(names), end)
    base = template_values(tpl)
    if not groups:
        groups = [("", list(areas), base)]
    out = []
    for kind, text in parts:
        if kind == "text":
            out.append(text)
            continue
        role = _role(text)
        for k, (sfx, names, v) in enumerate(groups):
            t = _fill(text, names)
            if sfx:
                t = re.sub(r'^\(rule "([^"]+)"', lambda m: '(rule "%s%s"' % (m.group(1), sfx), t, count=1)
            out.append(_with_values(t, role, v, seg_k))
    lines = ["%s" % head, "# Rule areas (place.toml [rule_areas]): %s" % ", ".join(areas)]
    if len(groups) > 1 or _key(groups[0][2]) != _key(base):
        lines.append("# In-area values by group (place.toml [rule_areas] width / via / clearance, the template's where an "
                     "area gives none; issue 130); the rules of group 1 have the template's names, those of group N the "
                     "suffix _gN:")
        lines += ["#   group %d: %s: %s" % (k + 1, ", ".join(n), _describe(v)) for k, (_, n, v) in enumerate(groups)]
    return "\n".join(lines) + "\n%s\n%s\n" % ("\n".join(out), end)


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
    from Tools.KiCadDesignTools.routing.busroute.profile import min_seg_k_of
    block = area_block(tpl, areas, area_groups(cfg, tpl), min_seg_k_of(cfg))     # issue 266: the board's min_seg_k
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
    if block is not None and AREA_BLOCK.search(text):     # issue 228 round 4: a general shortest segment after the
        after = AREA_BLOCK.split(text, maxsplit=1)[-1]      # block would win inside the areas too (later rules win)
        late = [r[0] for r in drc_probe.parse_rules(after) if "track_segment_length" in r[2] and "Area(" not in (r[1] or "")]
        if late:
            notes.append("warning: rule %s comes after the rule-area block: inside the areas it overrides bga_min_segment "
                         "(min_seg_k x the width, issue 228); move it above the block" % ", ".join(late))
    have = {r[0] for r in drc_probe.parse_rules(text)}
    return did, [r[0] for r in drc_probe.parse_rules(want) if r[0] not in have], notes


def min_clearance(cfg):
    """(the board's minimum clearance in mm, where it is written): the template's floor min_clearance, or the board's
    own in [project.floors] (what make_pro writes into the .kicad_pro)."""
    floors = cfg.get("project.floors", {})
    if "min_clearance" in floors:
        return float(floors["min_clearance"]), "%s [project.floors] min_clearance" % cfg.toml
    d = json.load(open(template(cfg) + ".kicad_pro", encoding="utf-8"))
    return float(d["board"]["design_settings"]["rules"]["min_clearance"]), "templates/%s min_clearance" % cfg.need("board.template")


def plan_footprints(cfg):
    """Every footprint of the board's library <lib>.pretty, checked before anything is written: ([(name, text, what)],
    [notes], [names of files this tool wrote earlier that no table declares any more]). The derived ones
    ([[footprints.derived]]: a stock footprint with other pad sizes) and the made ones ([[footprints.made]]: from
    data, project.footprint, issue 143). FootprintError (a ConfigError) names every fault: a table's own (no source,
    pads overlapping or closer than the board's minimum clearance, an unsupported kind ...), a name made twice, a made
    name that is also a derived one, or that a file of the library holds which this tool did not write (drawn by hand,
    or edited and saved in KiCad: never overwritten)."""
    lib = os.path.join(cfg.dir, cfg.need("board.lib") + ".pretty")
    out, notes, errs = [], [], []
    derived = list(cfg.get("footprints.derived", []))
    for fp in derived:
        s = open(os.path.join(paths.KICAD_FP, fp["lib"] + ".pretty", fp["footprint"] + ".kicad_mod"), encoding="utf-8").read()
        a, b = fp["pad_size"]
        old, new = "(size %g %g)" % (a, a), "(size %g %g)" % (b, b)
        assert s.count(old) == fp["pads"], "stock footprint changed"
        s = s.replace(old, new).replace('(footprint "%s"' % fp["footprint"], '(footprint "%s"' % fp["name"], 1)
        assert '(footprint "%s"' % fp["name"] in s
        out.append((fp["name"], s, "derived"))
    made = cfg.get("footprints.made", [])
    if not isinstance(made, list):
        raise footprint.FootprintError("%s: footprints.made must be [[footprints.made]] tables" % cfg.toml)
    dnames = {fp["name"] for fp in derived}
    have = footprint.lib_footprints(lib)
    clr, clr_where = min_clearance(cfg) if made else (None, "")
    seen = set()
    for k, e in enumerate(made):
        try:
            m = footprint.Made(e, "%s [[footprints.made]] #%d" % (cfg.toml, k + 1))
            text, n = footprint.make(m, clr)
        except footprint.FootprintError as x:
            errs.append(str(x) + (" (minimum clearance: %s)" % clr_where if "minimum clearance" in str(x) else ""))
            continue
        if m.name in seen:
            errs.append("%s: name made twice" % m.where)
        seen.add(m.name)
        if m.name in dnames:
            errs.append("%s: the name of a derived footprint ([[footprints.derived]]) too" % m.where)
        elif m.name in have and footprint.generator(have[m.name]) != footprint.GENERATOR:
            errs.append("%s: %s holds a footprint of that name not written by this tool (generator %s: drawn by hand, or "
                        "edited and saved in KiCad); rename the table, or delete or rename the file" % (
                            m.where, os.path.relpath(have[m.name], cfg.dir), footprint.generator(have[m.name])))
        out.append((m.name, text, "made: %s, %d pads" % (m.kind, len(m.pads))))
        notes += n
    if errs:
        raise footprint.FootprintError("\n".join(errs))
    stale = [n for n, p in have.items() if n not in seen and footprint.generator(p) == footprint.GENERATOR]
    return out, notes, stale


def make_footprints(cfg, plan=None):
    """The board's footprint library <lib>.pretty (plan_footprints: derived and made footprints; the made ones no
    table declares any more removed, hand-made files left alone), and fp-lib-table naming it. -> (the footprints
    written [(name, what)], the notes, the stale ones removed)."""
    name = cfg.need("board.lib")
    lib = os.path.join(cfg.dir, name + ".pretty")
    fps, notes, stale = plan if plan is not None else plan_footprints(cfg)
    os.makedirs(lib, exist_ok=True)
    for n, text, _ in fps:
        open(os.path.join(lib, n + ".kicad_mod"), "w", encoding="utf-8", newline="\n").write(text)
    for n in stale:
        os.remove(os.path.join(lib, n + ".kicad_mod"))
    open(os.path.join(cfg.dir, "fp-lib-table"), "w", encoding="utf-8", newline="\n").write(
        '(fp_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/%s.pretty") '
        '(options "") (descr "Project footprints"))\n)\n' % (name, name))
    return [(n, what) for n, _, what in fps], notes, stale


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
    fps = plan_footprints(cfg)                  # the footprints checked first: a fault stops before anything is written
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
    groups = area_groups(cfg)
    if len(groups) > 1 or any(k in a for a in cfg.rule_area_decls() for k in AREA_KEYS):
        print("in-area values by group (rule names: group 1 the template's, group N with _gN): %s" % "; ".join(
            "%d %s: %s" % (k + 1, ", ".join(n), _describe(v)) for k, (_, n, v) in enumerate(groups)))
    for note in notes:
        print(note)
    if miss:
        print("warning: %s.kicad_dru has no rule %s of the template's rule file (templates/%s)" % (NAME, ", ".join(miss), tpl))
    elif did in ("kept", "areas"):
        print("%s.kicad_dru holds every rule name of the template's rule file (templates/%s)" % (NAME, tpl))
    made, fp_notes, stale = make_footprints(cfg, fps)
    if made:
        print("wrote %s.pretty: %s; and fp-lib-table" % (cfg.need("board.lib"), ", ".join("%s (%s)" % m for m in made)))
    else:
        print("wrote %s.pretty (no footprint: [[footprints.derived]], [[footprints.made]]) and fp-lib-table" % cfg.need("board.lib"))
    for n in stale:
        print("removed %s.pretty/%s.kicad_mod: made earlier, no [[footprints.made]] table names it now" % (cfg.need("board.lib"), n))
    for note in fp_notes:
        print(note)
    vh = cfg.get("project.via_heights", [])
    if vh:
        print("via heights counted in net lengths: %s mm" % ", ".join(
            "%s-%s %.4f" % (a, b, st.via_height(cfg.kicad(a), cfg.kicad(b))) for a, b in vh))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
