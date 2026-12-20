"""The numbers a route is drawn with: one block, read from the project files (rule profile C).

    Profile.from_project(board.kicad_pcb)   reads <board>.kicad_pro and <board>.kicad_dru next to the board

Where each number comes from:
  inside a rule area   track width (min and max),         the .kicad_dru rules whose condition holds only inside a
                       clearance, via, per rule area      rule area (rules.condition.area_scope "in"), grouped by the
                       (issue 130)                        areas the condition names (rules.condition.area_names): track
                                                           width (w = min, w_max = max) when an enclosedByArea term
                                                           must hold and the rule does not hold for one net class or
                                                           net only; clearance when an intersectsArea term must hold;
                                                           via when also A.Type == 'Via' must; a later rule overrides
                                                           an earlier one for the areas it names (KiCad: later rules
                                                           win). A rule with negated area terms
                                                           (`!A.intersectsArea(..) && ..`, "out") is an outside-area
                                                           rule and not read here; a rule whose condition is neither
                                                           and that sets one of these constraints stops the reading
                                                           (ConfigError naming the rule; issue 132). Fallback for a
                                                           value no rule gives: the board-level floors of the
                                                           .kicad_pro. area(name) -> AreaValues(w, w_max, clr, via);
                                                           area_at(x, y) -> the area's name (or None). The scalars
                                                           w_area, clr_area, via_area: the one set of values when
                                                           every area has the same; ConfigError (pointing to
                                                           area(name)) when they differ
  outside              track width, clearance, via        the net class of the net (.kicad_pro); for a tool that
                                                           does not know the net: the narrowest of the classes
                                                           (w_out(), clr_out(), via_out_min())
  everywhere           hole to copper, hole to hole, copper to board edge (.kicad_pro), shortest segment,
                       plated part holes (hole to copper, hole to hole: rules that require A.Pad_Type ==
                       'Through-hole'), via-count, length and skew limits per net
                       (.kicad_dru: rules whose condition only names nets, `A.NetClass == 'X'`, `A.hasNetclass('X')` or
                       `A.NetName == 'pattern'` with * and ?, joined by ||; class and net names compared without regard
                       to case (an assumption, not measured against KiCad);
                       the last such rule that sets a limit wins, as in KiCad)
  not in any file      `extend` (how far past a rule-area edge a track stays thin), `chamfer` (the `sharp`
                       rule of docs/design-rules.md), `lane_min_seg`, the plane numbers of a via field (`slot_max`:
                       no limit unless a routes file sets one, RTE-5)
A routes file may override any attribute with PROFILE = {"extend": 0.3, ...}.
"""
import collections, fnmatch, json, os, re

from Tools.KiCadDesignTools.rules import condition

# the in-area values of one rule area (issue 130): track width w (the narrowest, busroute's in-area width) up to w_max,
# clearance clr, via (diameter, drill)
AreaValues = collections.namedtuple("AreaValues", "w w_max clr via")
SCALARS = ("w_area", "clr_area", "via_area")      # one value for every area: only when the areas agree

AREA_VALUES = {"track_width", "clearance", "via_diameter", "hole_size"}    # constraints whose in-area value is read here
_TERM = re.compile(r"\(*\s*(?:A\.NetClass\s*==\s*'([^']*)'|A\.hasNetclass\(\s*'([^']*)'\s*\)|A\.NetName\s*==\s*'([^']*)')\s*\)*", re.I)     # property names: any case (docs/wiki/kicad-rules-drc.md)


def _net_terms(cond):
    """[("class" | "name", value)] when a rule condition only names nets, by class or by name (wildcards * and ?),
    joined by ||; else None (a rule that also tests type, layer, area ... does not set a net's limit here)."""
    if not cond.strip():
        return None
    out = []
    for part in cond.split("||"):
        k = _TERM.fullmatch(part.strip())
        if not k:
            return None
        out.append(("class", k.group(1)) if k.group(1) is not None else ("class", k.group(2)) if k.group(2) is not None else ("name", k.group(3)))
    return out


def _config_error(text):
    from Tools.KiCadDesignTools.core.config import ConfigError
    return ConfigError(text)


def min_seg_k_of(cfg):
    """Issue 266: the board's shortest-segment factor inside its rule areas: place.toml [rule_areas] min_seg_k (the
    board's, or its core block's core/place.toml; cfg.min_seg_k), else the profile's default Profile.min_seg_k. The one
    source: Profile.from_project (bga_dump's geo.json rules.min_seg_k, the fan-out steps), make_project's
    bga_min_segment rules and the rule fixture's cases."""
    k = cfg.min_seg_k() if cfg is not None else None
    return Profile.min_seg_k if k is None else k


def area_rects(pcb_text):
    """{name: (x0, y0, x1, y1)} board-file mm of the named rule areas in a board file's text that allow tracks and
    vias (KiCad 10: `(zone ... (name "X") ... (keepout (tracks allowed) (vias allowed) ...) ... (polygon (pts ...)))`
    at the top level; footprint zones are not read): the bounding box of the outline."""
    out = {}
    for m in re.finditer(r"\n\t\(zone\n(.*?)\n\t\)(?=\n)", pcb_text, re.S):      # the end not taken: zones follow zones
        z = m.group(1)
        name = re.search(r'^\t\t\(name "([^"]*)"\)', z, re.M)
        if not name or "(keepout" not in z or re.search(r"\((?:tracks|vias) not_allowed\)", z):
            continue
        pts = re.search(r"\(polygon\s*\(pts(.*?)\)\s*\)", z, re.S)
        xy = [(float(a), float(b)) for a, b in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", pts.group(1))] if pts else []
        if xy:
            out[name.group(1)] = (min(x for x, _ in xy), min(y for _, y in xy), max(x for x, _ in xy), max(y for _, y in xy))
    return out


class Profile:
    extend = 0.3             # the track stays thin for this much straight beyond the area edge
    hole_clr = 0.2            # via hole edge to copper of another net
    pth_hole_clr = 0.3        # plated pad hole edge to copper of another net
    hole_hole = 0.254         # hole edge to hole edge
    pth_hole_hole = 0.254     # plated pad hole edge to hole edge (the rule file's Through-hole rule, else hole_hole)
    edge_clr = 0.254          # copper to board edge
    min_seg = 0.1             # DRC: shortest track segment (outside the rule areas)
    min_seg_k = 0.7           # issue 228 round 4 (user 2026-12-11): inside the rule areas a track's shortest segment is
                              # this x its width (the fan-out geometry; make_project's bga_min_segment rules). Issue
                              # 266 (user 2026-12-19): 0.7, the profile's default (1.0 before: a 0.2 track could not
                              # move by 0.1 mm in its channel); a board's own: place.toml [rule_areas] min_seg_k
                              # (min_seg_k_of, read by from_project for the board folder of the board file)
    lane_min_seg = 0.15       # shortest piece a generator may draw
    chamfer = 0.35            # `sharp`: two corners the same way closer than this read as a right angle
    plane_clr = 0.2           # a plane's clearance round a via of another net (antipad = via + 2 x this); job.profile_of
                              # takes the board's copper sketch plane_clearance when there is one
    plane_web = 0.1           # copper that must remain between two antipads
    slot_max = None           # longest chain of merged antipads accepted in a via field, mm; None = no limit (RTE-5:
                              # the chains are only reported); a routes file may set one with PROFILE = {"slot_max": ..}
    tracks_per_channel = 1    # tracks between two neighbouring pads / two neighbouring vias
    area_free_classes = ()    # net classes whose pieces with a given width keep it inside rule areas (the .kicad_dru
                              # lets them be wider there, e.g. PWR); every other track is its area's width inside an area

    def __init__(self):
        self.floor = AreaValues(0.09, 0.09, 0.09, (0.30, 0.15))     # a value no area rule gives: the .kicad_pro floors
        self.area_values = {}                               # name -> {"w", "w_max", "clr", "via"}: what the rules say
        self.area_seg = {}                                  # issue 266: name -> {"seg", "seg_wide"}: the areas' shortest segment rules
        self.rects = None                                   # name -> rectangle for area_at(); None: from the board file
        self.origin = (0.0, 0.0)                            # subtracted from the board file's coordinates (area_at)
        self.pcb = None
        self.classes = {"Default": {"width": 0.2, "clearance": 0.2, "via": (0.6, 0.3), "priority": 1 << 31}}
        self.patterns = []                                  # (pattern, class)
        self.area_names = None                              # None = every named rule area without a keep-out flag
        self.limits = {}                                    # class -> {"length_max": mm, "via_max": n} (rules on one class)
        self.net_rules = []                                 # (rule name, [("class" | "name", value)], {key: limit}) in file order
        self.area_rules = []                                # (rule name, "none" | "in" | "out" | "unclear"), rules.condition
        self.width_rules = []                               # issue 279: (rule name, condition, {"min", "max"}) of every
                                                            # rule with a track_width constraint, in file order
        self.sources = {}
        self._cls = {}

    # ---- per net
    def net_class(self, net):
        if net not in self._cls:
            hit = [c for pat, c in self.patterns if fnmatch.fnmatchcase(net or "", pat) and c in self.classes]
            self._cls[net] = min(hit, key=lambda c: self.classes[c]["priority"]) if hit else "Default"
        return self._cls[net]

    def width(self, net):
        return self.classes[self.net_class(net)]["width"]

    def clr(self, net):
        return self.classes[self.net_class(net)]["clearance"]

    def via_out(self, net):
        return self.classes[self.net_class(net)]["via"]

    def limit(self, net, key):
        """A length / via-count / skew limit of a net (key length_max, via_max, skew_max): the value of the LAST rule
        of the .kicad_dru that sets it and whose condition names the net by its class or its name (KiCad: later
        rules override earlier ones); None when no such rule."""
        for _, terms, lim in reversed(self.net_rules):
            if key in lim and any(self._hit(net, kind, v) for kind, v in terms):
                return lim[key]
        return None

    def _hit(self, net, kind, v):
        if kind == "class":
            return self.net_class(net).lower() == v.lower()
        return fnmatch.fnmatchcase((net or "").lower(), v.lower())

    # ---- inside the rule areas (issue 130)
    def area(self, name):
        """AreaValues(w, w_max, clr, via) of a rule area: the rule file's values for that area, the .kicad_pro floors
        for a value no rule gives (also for an area no rule names)."""
        d, f = self.area_values.get(name, {}), self.floor
        w = d.get("w", f.w)
        return AreaValues(w, d.get("w_max", max(w, f.w_max)), d.get("clr", f.clr), tuple(d.get("via", f.via)))

    def area_rects(self):
        """{name: rectangle}, the rule areas of area_at(): the ones a caller set (self.rects, in its coordinates), else
        the board file's named rule areas less self.origin (local mm: core.config rules() sets the board's origin),
        only those the rule file names when it names any."""
        if self.rects is None:
            text = open(self.pcb, encoding="utf-8").read() if self.pcb and os.path.isfile(self.pcb) else ""
            ox, oy = self.origin
            self.rects = {n: (r[0] - ox, r[1] - oy, r[2] - ox, r[3] - oy) for n, r in area_rects(text).items()
                          if self.area_names is None or n in self.area_names}
        return self.rects

    def area_at(self, x, y, margin=0.0):
        """The name of the rule area that holds the point (x, y) at least `margin` inside its edge (the smallest when
        several), None outside every one. Coordinates: those of area_rects()."""
        hit = [((r[2] - r[0]) * (r[3] - r[1]), n) for n, r in self.area_rects().items()
               if r[0] + margin - 1e-9 <= x <= r[2] - margin + 1e-9 and r[1] + margin - 1e-9 <= y <= r[3] - margin + 1e-9]
        return min(hit)[1] if hit else None

    def track_width_rule(self, net, area):
        """Issue 279: the rule file's track_width for a track of `net` that lies wholly inside the rule area `area`
        (KiCad: the last rule whose condition holds wins): (rule name, min, max), min / max None where the rule gives
        none; (None, None, None) when no rule sets a track width for it. The condition is read for an object of type
        Track, the net's class and name, enclosed by and touching `area` and no other rule area (rules.condition
        evaluate); a rule after the winner that cannot be decided so (a layer, a width, B.*) raises ConfigError naming
        it, never guessed."""
        cls = self.net_class(net)
        props = {"A.Type": "Track", "A.NetClass": cls, "A.NetName": net or ""}
        for name, cond, tw in reversed(self.width_rules):
            v = condition.evaluate(cond, props, {area: (True, True)} if area else {}, [cls])
            if v is None:
                raise _config_error("rule %r: cannot tell whether it holds a track of %s (net class %s) inside rule area "
                                    "%s: %s" % (name, net, cls, area, cond))
            if v:
                return name, tw.get("min"), tw.get("max")
        return None, None, None

    def _uniform(self, what):
        vals = {n: self.area(n) for n in self.area_values}
        if len(set(vals.values())) > 1:
            raise _config_error("%s: the rule areas have different in-area values (%s): ask Profile.area(name) for the "
                                "area's own (issue 130)" % (what, "; ".join(
                                    "%s track %g-%g, clearance %g, via %g / %g" % (n, v.w, v.w_max, v.clr, *v.via)
                                    for n, v in sorted(vals.items()))))
        return next(iter(vals.values())) if vals else self.floor

    @property
    def w_area(self):
        """The in-area track width when every rule area has the same values; ConfigError when they differ (the
        tools take area(name)'s)."""
        return self._uniform("w_area").w

    @property
    def clr_area(self):
        return self._uniform("clr_area").clr

    @property
    def via_area(self):
        return self._uniform("via_area").via

    def uniform(self):
        """The one set of in-area values (AreaValues), or None when the rule areas differ."""
        try:
            return self._uniform("")
        except ValueError:
            return None

    def geo_rules(self):
        """The in-area values as the fan-out's geometry files hold them (`rules` of geo.json, issue 130):
        area_values {name: {"w", "w_max", "clr", "via"}} of every area the rule file gives values for, and w_area /
        clr_area / via_area only when the areas agree."""
        out = {"area_values": {n: {"w": v.w, "w_max": v.w_max, "clr": v.clr, "via": list(v.via)}
                               for n, v in ((n, self.area(n)) for n in sorted(self.area_values))}}
        u = self.uniform()
        if u is not None:
            out.update(w_area=u.w, clr_area=u.clr, via_area=list(u.via))
        return out

    # ---- outside the rule areas, any net: the narrowest net class (escape and site checks that do not know the net)
    def w_out(self):
        return min(c["width"] for c in self.classes.values())

    def clr_out(self):
        return min(c["clearance"] for c in self.classes.values())

    def via_out_min(self):
        """(diameter, drill) of the smallest class via."""
        return min(tuple(c["via"]) for c in self.classes.values())

    # ---- reading
    @classmethod
    def from_project(cls, pcb_path, override=None):
        p = cls()
        p.pcb = pcb_path
        stem = os.path.splitext(pcb_path)[0]
        if os.path.isfile(stem + ".kicad_pro"):
            d = json.load(open(stem + ".kicad_pro", encoding="utf-8"))
            r = d.get("board", {}).get("design_settings", {}).get("rules", {})
            f = p.floor
            w = r.get("min_track_width", f.w)
            p.floor = AreaValues(w, w, r.get("min_clearance", f.clr),
                                 (r.get("min_via_diameter", f.via[0]), r.get("min_through_hole_diameter", f.via[1])))
            p.hole_clr = p.pth_hole_clr = r.get("min_hole_clearance", p.hole_clr)
            p.hole_hole = p.pth_hole_hole = r.get("min_hole_to_hole", p.hole_hole)
            p.edge_clr = r.get("min_copper_edge_clearance", p.edge_clr)
            ns = d.get("net_settings", {})
            for c in ns.get("classes", []):
                p.classes[c["name"]] = {"width": c.get("track_width", 0.2), "clearance": c.get("clearance", 0.2),
                                        "via": (c.get("via_diameter", 0.6), c.get("via_drill", 0.3)), "priority": c.get("priority", 1 << 31)}
            p.patterns = [(x["pattern"], x["netclass"]) for x in ns.get("netclass_patterns") or []]
            p.sources["kicad_pro"] = os.path.basename(stem + ".kicad_pro")
        if os.path.isfile(stem + ".kicad_dru"):
            p._read_dru(open(stem + ".kicad_dru", encoding="utf-8").read())
            p.sources["kicad_dru"] = os.path.basename(stem + ".kicad_dru")
        cfg = None                                          # issue 266: the board's min_seg_k (place.toml [rule_areas])
        try:
            from Tools.KiCadDesignTools.core import config
            cfg = config.find(pcb_path)
        except Exception:
            cfg = None
        if cfg is not None:
            p.min_seg_k = min_seg_k_of(cfg)
            if cfg.min_seg_k() is not None:
                p.sources["min_seg_k"] = "place.toml [rule_areas]"
        for k, v in (override or {}).items():
            if k in SCALARS or k in ("floor", "area_values"):
                raise ValueError("PROFILE: %r comes from the rule file (place.toml [rule_areas] and make_project, issue "
                                 "130), not from a routes file" % k)
            if not hasattr(p, k):
                raise ValueError("PROFILE: unknown key %r" % k)
            setattr(p, k, v)
        return p

    def _read_dru(self, text):
        text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))
        names = []
        for m in re.finditer(r'\(rule\s+"([^"]+)"(.*?)(?=\n\(rule\s|\Z)', text, re.S):
            body = m.group(2)
            c = re.search(r'\(condition\s+"([^"]*)"\)', body)
            cond = c.group(1) if c else ""
            cons = {}
            for k in re.finditer(r"\(constraint\s+(\w+)((?:\s*\(\w+\s+[-\d.]+(?:mm)?\))*)", body):
                cons[k.group(1)] = {a: float(b) for a, b in re.findall(r"\((\w+)\s+([-\d.]+)", k.group(2))}
            names += re.findall(r"(?:intersectsArea|enclosedByArea)\('([^']+)'\)", cond)     # in or out: the board's areas
            # what the condition says about rule areas, from its structure (issue 132): a negated area term
            # (`!A.intersectsArea(...)`, an outside-area rule) is not an in-area rule; a condition that is neither is
            # refused when the rule sets a value read here, never guessed
            sc = condition.area_scope(cond)
            self.area_rules.append((m.group(1), sc.kind))
            if sc.kind == "unclear" and AREA_VALUES & set(cons):
                from Tools.KiCadDesignTools.core.config import ConfigError
                raise ConfigError("rule %r: cannot tell whether it is a rule-area rule (%s): %s; write its area terms as "
                                  "`(A.f('X') || ...)` for inside or `!A.f('X') && ...` for outside"
                                  % (m.group(1), sc.why, cond))
            inside, touch = sc.kind == "in" and sc.enclosed, sc.kind == "in" and sc.touch
            # the values of the areas the rule names (issue 130); a later rule overrides an earlier one for its areas
            put = {}
            tw = cons.get("track_width", {})
            if "track_width" in cons:                         # issue 279: track_width_rule()
                self.width_rules.append((m.group(1), cond, dict(tw)))
            if inside and "min" in tw and "max" in tw and not ({"a.netclass", "a.netname"} & condition.required_props(cond)):
                put.update(w=tw["min"], w_max=tw["max"])
            if touch and "min" in cons.get("clearance", {}):
                put["clr"] = cons["clearance"]["min"]
            if inside and condition.requires(cond, "A.Type", "Via") and "min" in cons.get("via_diameter", {}) and "min" in cons.get("hole_size", {}):
                put["via"] = (cons["via_diameter"]["min"], cons["hole_size"]["min"])
            if put:
                for n in condition.area_names(cond):
                    self.area_values.setdefault(n, {}).update(put)
            if "min" in cons.get("track_segment_length", {}) and sc.kind != "in":     # 228: not the areas' k x width
                self.min_seg = cons["track_segment_length"]["min"]
            elif "min" in cons.get("track_segment_length", {}) and touch:   # issue 266: bga_min_segment(_wide), k x the
                key_ = "seg_wide" if "a.width" in condition.required_props(cond) or "A.Width" in cond else "seg"     # widths
                for n in condition.area_names(cond):
                    self.area_seg.setdefault(n, {})[key_] = cons["track_segment_length"]["min"]
            th = condition.requires(cond, "A.Pad_Type", "Through-hole")
            if th and "min" in cons.get("hole_clearance", {}):
                self.pth_hole_clr = cons["hole_clearance"]["min"]
            if th and "min" in cons.get("hole_to_hole", {}):
                self.pth_hole_hole = cons["hole_to_hole"]["min"]
            terms = _net_terms(cond)
            lim = {}
            if "max" in cons.get("length", {}):
                lim["length_max"] = cons["length"]["max"]
            if "max" in cons.get("via_count", {}):
                lim["via_max"] = int(cons["via_count"]["max"])
            if "max" in cons.get("skew", {}):                  # within-pair or group skew: a length rule too
                lim["skew_max"] = cons["skew"]["max"]
            if terms and lim:
                self.net_rules.append((m.group(1), terms, lim))
                if len(terms) == 1 and terms[0][0] == "class":
                    self.limits.setdefault(terms[0][1], {}).update(lim)
        if names and self.area_names is None:
            self.area_names = sorted(set(names))

    def describe(self):
        u = self.uniform()
        return {"w_area": u.w if u else "per area", "clr_area": u.clr if u else "per area",
                "via_area": list(u.via) if u else "per area",
                "areas": {n: {"w": v.w, "w_max": v.w_max, "clr": v.clr, "via": list(v.via)}
                          for n, v in ((n, self.area(n)) for n in sorted(self.area_values))},
                "extend": self.extend,
                "hole_clr": self.hole_clr, "pth_hole_clr": self.pth_hole_clr, "hole_hole": self.hole_hole, "edge_clr": self.edge_clr,
                "min_seg": self.min_seg, "min_seg_k": self.min_seg_k, "lane_min_seg": self.lane_min_seg, "chamfer": self.chamfer, "plane_clr": self.plane_clr,
                "plane_web": self.plane_web, "slot_max": self.slot_max, "tracks_per_channel": self.tracks_per_channel,
                "area_free_classes": list(self.area_free_classes),
                "area_names": self.area_names, "limits": self.limits,
                "area_rules": {r: k for r, k in self.area_rules if k != "none"},
                "net_rules": [{"rule": r, "nets": ["%s %s" % t for t in terms], "limits": lim} for r, terms, lim in self.net_rules],
                "sources": self.sources}
