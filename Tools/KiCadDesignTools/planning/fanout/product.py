"""From the solver's raw result to the product of planning.fanout.assign, its own check and the report. Pure Python.

    build(P, raw)        -> the product (a dict; assign.py writes it as fan_assign.json)
    verify(P, product)   -> [problems]: the product recomputed against the problem, without the solver: every via at
                            a corner of its ball, outside the power channels, inside its block, one net per site and
                            no more balls on it than sharing allows; pinned items as pinned; every path from its ball
                            or via, step by step to a rim node of an allowed side; no strip over its capacity; no
                            pad-layer track over a via; pairs together; the lists and totals as counted
    report(P, product)   -> the text report (fan_assign.txt)

The product (coordinates in mm relative to the BGA centre, x to the east, y to the south, the part as placed):

    {"tool", "version", "share_mode", "capacity",
     "bga": {ref: {"pitch", "cols", "rows", "pad_layer", "layers", "rules", "caps", "centre" (in the geometry's frame),
                   "solve": {"status", "share", "out", "bound_out", "passes"},
                   "balls": {name: {"net", "kind", "pos", "ring", "group", "pin",
                                    "via": {"site", "corner", "pos"} | null,     # shared: the same site at two balls
                                    "layer": the layer it leaves on | null,
                                    "nodes": the graph nodes of its path (pad layer: via sites [i, j]; other layers:
                                             lattice points [c, r], -1 and cols / rows are the rim),
                                    "path": the same as points, "lanes": per step [m, n] = the m-th of n tracks of
                                             its flow in that strip (0 = the northern or western one),
                                    "exit": {"side", "pos"}}},
                   "vias": [{"site", "pos", "net", "balls", "role"}], "shared": [...], "left": [...], "no_via": [...],
                   "boundary": [...], "channels": [...], "pins": {...}, "totals": {...},
                   "crossings": [{"layer", "node", "pos", "balls"}]   tracks of two different flows crossing (listed),
                   "groups": {name: {"stubs": [{"ball", "net", "layer", "side", "pos"}] clockwise round the BGA,
                                     "order", "wanted", "inversions", "swaps": [{"ball", "net", "takes"}],
                                     "inversions_after"}}}}}
"""
import collections, math

from Tools.KiCadDesignTools.planning.fanout import data

VERSION = 1
ANG = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))        # N NE E SE S SW W NW, clockwise
SIDE_ANG = {"N": 0, "E": 2, "S": 4, "W": 6, "NE": 1, "ES": 3, "SW": 5, "NW": 7}


# ---------------------------------------------------------------------------------------------------- paths
def _paths(B, L, cls, flow, sinks, starts):
    """One layer, one flow class: the integral flow cut into one path per ball, no two crossing.

    flow: {(a, b): n} directed; sinks: {node: n}; starts: {ball: node}. -> {ball: (nodes, lanes, sink slot)}."""
    pad = L == B.pad_layer
    here = collections.defaultdict(dict)                     # node -> {diagonal angle: ball}
    for name, n in starts.items():
        b = B.balls[name]
        if pad:
            ang = {(n[0], n[1] - 1): 1, (n[0], n[1]): 3, (n[0] - 1, n[1]): 5, (n[0] - 1, n[1] - 1): 7}[(b.c, b.r)]
        else:
            s = b._site
            ang = {(n[0] + 1, n[1]): 1, (n[0] + 1, n[1] + 1): 3, (n[0], n[1] + 1): 5, (n[0], n[1]): 7}[s]
        here[n][ang] = name
    nodes = set(here) | set(sinks)
    for a, b2 in flow:
        nodes |= {a, b2}
    match = {}
    for n in nodes:
        items = []                                           # clockwise round the node: ("in" | "out", key)
        for ang, (dx, dy) in enumerate(ANG):
            if ang % 2:
                if ang in here[n]:
                    items.append(("in", ("src", here[n][ang])))
            else:
                nb = (n[0] + dx, n[1] + dy)
                asc = ang in (0, 2)                          # lane 0 is the northern / western track of a strip
                if (n, nb) in flow:
                    k = flow[n, nb]
                    items += [("out", ("edge", n, nb, m)) for m in (range(k) if asc else range(k - 1, -1, -1))]
                if (nb, n) in flow:
                    k = flow[nb, n]
                    items += [("in", ("edge", nb, n, m)) for m in (range(k) if asc else range(k - 1, -1, -1))]
            if n in sinks and SIDE_ANG.get(_side_key(B, L, n)) == ang:
                items += [("out", ("sink", n, m)) for m in range(sinks[n])]
        stack = []
        for kind, key in items:
            if stack and stack[-1][0] != kind:
                k2, key2 = stack.pop()
                match[key if kind == "in" else key2] = key2 if kind == "in" else key
            else:
                stack.append((kind, key))
        if stack:
            raise ValueError("%s %s: flow not balanced at node %s" % (B.ref, L, n))
    out = {}
    for name, n in starts.items():
        key, path, lanes = ("src", name), [n], []
        while True:
            nxt = match[key]
            if nxt[0] == "sink":
                out[name] = (path, lanes, nxt[2])
                break
            _, a, b2, m = nxt
            path.append(b2)
            lanes.append([m, flow[a, b2]])
            key = nxt
            if len(path) > 4 * (B.ncol + B.nrow + 4) ** 2:
                raise ValueError("%s %s: a path of ball %s does not end" % (B.ref, L, name))
    return out


def crossing(a_in, a_out, b_in, b_out):
    """Two tracks through one node, each by the directions it comes from and leaves to (0 .. 7 = N NE E SE S SW W
    NW): do they cross? Tracks that share a direction (the same strip) are not judged here."""
    if len({a_in, a_out, b_in, b_out}) < 4:
        return False
    inside = lambda x: 0 < (x - a_in) % 8 < (a_out - a_in) % 8
    return inside(b_in) != inside(b_out)


def _crossings(B, balls):
    """Tracks of different flows (line groups with a side or a target of their own) that cross at a node: the model
    keeps the tracks of one flow from crossing, not those of two. Listed, for a pin or another target to cure."""
    step = {(0, -1): 0, (1, 0): 2, (0, 1): 4, (-1, 0): 6}
    at = collections.defaultdict(list)
    for name, d in balls.items():
        if not d["nodes"]:
            continue
        b, L = B.balls[name], d["layer"]
        nodes = [tuple(n) for n in d["nodes"]]
        n = nodes[0]
        if L == B.pad_layer:
            came = {(n[0], n[1] - 1): 1, (n[0], n[1]): 3, (n[0] - 1, n[1]): 5, (n[0] - 1, n[1] - 1): 7}[(b.c, b.r)]
        else:
            came = {(n[0] + 1, n[1]): 1, (n[0] + 1, n[1] + 1): 3, (n[0], n[1] + 1): 5, (n[0], n[1]): 7}[tuple(d["via"]["site"])]
        for i, n in enumerate(nodes):
            if i + 1 < len(nodes):
                to = step[nodes[i + 1][0] - n[0], nodes[i + 1][1] - n[1]]
            else:
                to = SIDE_ANG[_side_key(B, L, n)]
            at[L, n].append((name, b.cls, came, to))
            came = (to + 4) % 8
    out = []
    for (L, n), through in sorted(at.items()):
        for i, (na, ca, ai, ao) in enumerate(through):
            for nb, cb, bi, bo in through[i + 1:]:
                if ca != cb and crossing(ai, ao, bi, bo):
                    out.append({"layer": L, "node": list(n), "pos": list(B.node_xy(L, n)), "balls": sorted([na, nb])})
    return out


def _side_key(B, L, n):
    s = B.rim_sides(L, n)
    return s if s in SIDE_ANG else s[::-1]


def _exit_side(B, L, n, allowed):
    return next((s for s in B.rim_sides(L, n) if s in allowed), None)


# ---------------------------------------------------------------------------------------------------- the product
def build(P, raw):
    prod = {"tool": "planning.fanout.assign", "version": VERSION, "share_mode": raw["share_mode"], "capacity": raw["capacity"],
            "bga": {}}
    for ref, B in P.bgas.items():
        prod["bga"][ref] = _build_bga(P, B, raw["bga"][ref])
    _orders(P, prod)
    return prod


def _build_bga(P, B, R):
    step = B.rules["track"] + B.rules["clearance"]
    balls, by_site = {}, collections.defaultdict(list)
    for name, b in B.balls.items():
        r = R["balls"].get(name, {})
        d = {"net": b.net, "kind": b.kind, "pos": list(B.xy(b.c, b.r)), "ring": B.ring(b.c, b.r), "group": b.group, "pin": b.pin,
             "via": None, "layer": r.get("layer"), "nodes": None, "path": None, "lanes": None, "exit": None}
        if r.get("site"):
            s = tuple(r["site"])
            d["via"] = {"site": list(s), "corner": b.corner_name(s), "pos": list(B.site_xy(*s))}
            by_site[s].append(name)
            b._site = s
        balls[name] = d
    # one path per ball
    for L, per_cls in R["flows"].items():
        for k, fl in per_cls.items():
            flow = {(tuple(a), tuple(b2)): n for a, b2, n in fl}
            sinks = {tuple(n): m for n, m in R["sinks"][L][k]}
            starts = {name: tuple(n) for name, n in R["start"].items()
                      if balls[name]["layer"] == L and B.balls[name].cls == int(k)}
            for name, (path, lanes, slot) in _paths(B, L, int(k), flow, sinks, starts).items():
                d = balls[name]
                end = path[-1]
                side = _exit_side(B, L, end, B.classes[int(k)]["sides"])
                x, y = B.node_xy(L, end)
                off = (slot - (sinks[end] - 1) / 2) * step
                if side in ("N", "S"):
                    x += off if side == "N" else -off
                else:
                    y += off if side == "E" else -off
                d["nodes"] = [list(n) for n in path]
                d["path"] = [list(B.node_xy(L, n)) for n in path]
                d["lanes"] = lanes
                d["exit"] = {"side": side, "pos": [round(x, 4), round(y, 4)]}
    vias = []
    for s in sorted(by_site):
        names = sorted(by_site[s])
        kinds = {B.balls[n].kind for n in names}
        vias.append({"site": list(s), "pos": list(B.site_xy(*s)), "net": B.balls[names[0]].net, "balls": names,
                     "role": "plane" if kinds == {"plane"} else "track" if kinds == {"track"} else "signal"})
    movers = [n for n, b in B.balls.items() if b.kind in ("signal", "track")]
    left = sorted((n for n in movers if not balls[n]["layer"]), key=lambda n: (B.balls[n].r, B.balls[n].c))
    no_via = sorted(n for n, b in B.balls.items() if b.kind in ("plane", "track") and not balls[n]["via"])
    used = R["passes"][R["used"]]
    by_layer = collections.Counter(balls[n]["layer"] for n in movers if balls[n]["layer"])
    pins = {n: {"pin": B.balls[n].pin, "out": bool(balls[n]["layer"]) or B.balls[n].kind == "plane"} for n in B.pins}
    return {
        "pitch": [B.px, B.py], "cols": B.ncol, "rows": B.nrow, "pad_layer": B.pad_layer, "layers": B.layers, "sides": B.sides,
        "centre": list(B.centre), "rules": B.rules, "caps": {"pad_layer": B.top_caps, "other": B.in_caps},
        "solve": {"status": "optimal" if R["status"] == 0 else "time limit" if R["status"] == 1 else R["message"],
                  "share": used["share"], "out": len(movers) - len(left),
                  "bound_out": min(len(movers), used["assign"]["bound_out"]) if "bound_out" in used["assign"] else None,
                  "passes": [{"share": p["share"], "left": p["left"], "no_via": len(p["no_via"]),
                              "status": p["assign"]["status"], "vars": p["assign"]["vars"], "cons": p["assign"]["cons"]}
                             for p in R["passes"]]},
        "balls": balls, "vias": vias,
        "shared": [v for v in vias if len(v["balls"]) > 1],
        "left": left, "no_via": no_via, "lost": R["lost"], "crossings": _crossings(B, balls),
        "boundary": sorted(n for n, b in B.balls.items() if b.boundary),
        "channels": [{"from": c["from"], "to": c["to"], "sites": [list(s) for s in c["sites"]], "balls": c["balls"]} for c in B.channels],
        "pins": pins, "groups": {},
        "totals": {"balls": len(B.balls), "signal": sum(b.kind == "signal" for b in B.balls.values()),
                   "plane": sum(b.kind == "plane" for b in B.balls.values()), "track": sum(b.kind == "track" for b in B.balls.values()),
                   "nc": sum(b.kind == "nc" for b in B.balls.values()), "out": len(movers) - len(left), "left": len(left),
                   "by_layer": {L: by_layer.get(L, 0) for L in B.layers}, "vias": len(vias),
                   "shared": sum(len(v["balls"]) > 1 for v in vias), "pairs": len(B.pairs)}}


def dumps(prod):
    """The product as JSON text: one ball, one via per line (a diff of two runs reads ball by ball)."""
    import json
    j = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)
    o = ["{"]
    for k in sorted(k for k in prod if k != "bga"):
        o.append(' %s: %s,' % (j(k), j(prod[k])))
    o.append(' "bga": {')
    refs = sorted(prod["bga"])
    for ref in refs:
        D = prod["bga"][ref]
        o.append('  %s: {' % j(ref))
        keys = sorted(D)
        for k in keys:
            end = "" if k == keys[-1] else ","
            if k == "balls":
                o.append('   "balls": {\n' + ",\n".join('    %s: %s' % (j(n), j(D[k][n])) for n in D[k]) + "\n   }" + end)
            elif k in ("vias", "shared") and D[k]:
                o.append('   %s: [\n' % j(k) + ",\n".join("    " + j(v) for v in D[k]) + "\n   ]" + end)
            elif k == "groups" and D[k]:
                o.append('   "groups": {\n' + ",\n".join('    %s: %s' % (j(n), j(g)) for n, g in D[k].items()) + "\n   }" + end)
            else:
                o.append('   %s: %s%s' % (j(k), j(D[k]), end))
        o.append("  }" + ("" if ref == refs[-1] else ","))
    o.append(" }")
    o.append("}")
    return "\n".join(o) + "\n"


# ---------------------------------------------------------------------------------------------------- stub order
def _clockwise(stubs):
    """[(name, net, pos)] round the BGA centre clockwise (north, east, south, west), cut at the widest gap."""
    if not stubs:
        return []
    key = sorted(stubs, key=lambda s: (math.atan2(s[2][0], -s[2][1]) % (2 * math.pi), s[0]))
    ang = [math.atan2(s[2][0], -s[2][1]) % (2 * math.pi) for s in key]
    gaps = [((ang[(i + 1) % len(ang)] - ang[i]) % (2 * math.pi) or (2 * math.pi if len(ang) == 1 else 0.0), i) for i in range(len(ang))]
    cut = max(gaps, key=lambda g: (g[0], -g[1]))[1] + 1
    return key[cut:] + key[:cut]


def inversions(seq, wanted):
    """Pairs of `seq` (nets) that stand the other way round in `wanted`; nets not in both are left out."""
    rank = {n: i for i, n in enumerate(wanted)}
    r = [rank[n] for n in seq if n in rank]
    return sum(1 for i in range(len(r)) for j in range(i + 1, len(r)) if r[i] > r[j])


def _orders(P, prod):
    for ref, B in P.bgas.items():
        D = prod["bga"][ref]
        for g in B.groups:
            mem = [(n, d["net"], d["exit"]["pos"]) for n, d in D["balls"].items() if d["group"] == g["name"] and d["exit"]]
            seq = _clockwise(mem)
            rec = {"stubs": [{"ball": n, "net": net, "layer": D["balls"][n]["layer"], "side": D["balls"][n]["exit"]["side"],
                              "pos": pos} for n, net, pos in seq],
                   "order": [net for _, net, _ in seq], "wanted": None, "inversions": None, "swaps": [], "inversions_after": None}
            wanted = None
            if g["order"]:
                wanted = list(g["order"])
            elif g["peer"]:
                if g["peer"] not in P.bgas:
                    raise data.FanError("group %s: peer %s has no [bga] table" % (g["name"], g["peer"]))
                nets = {net for _, net, _ in mem}
                far = [(n, d["net"], d["exit"]["pos"]) for n, d in prod["bga"][g["peer"]]["balls"].items()
                       if d["net"] in nets and d["exit"]]
                wanted = [net for _, net, _ in _clockwise(far)][::-1]       # the far end read counter-clockwise
            if wanted is not None:
                rec["wanted"] = wanted
                rec["inversions"] = inversions(rec["order"], wanted)
                rank = {n: i for i, n in enumerate(wanted)}
                movable = [i for i, net in enumerate(rec["order"]) if net in rank and data._match(g["swap"], net)]
                new = list(rec["order"])
                for i, net in zip(movable, sorted((rec["order"][i] for i in movable), key=rank.get)):
                    new[i] = net
                rec["swaps"] = [{"ball": seq[i][0], "net": rec["order"][i], "takes": new[i]} for i in movable if new[i] != rec["order"][i]]
                rec["inversions_after"] = inversions(new, wanted)
            D["groups"][g["name"]] = rec


# ---------------------------------------------------------------------------------------------------- the check
def verify(P, prod):
    bad = []
    for ref, B in P.bgas.items():
        D = prod["bga"].get(ref)
        if D is None:
            bad.append("%s: not in the product" % ref)
            continue
        say = lambda msg: bad.append("%s: %s" % (ref, msg))
        if set(D["balls"]) != set(B.balls):
            say("the balls differ from the geometry")
            continue
        share = D["solve"]["share"]
        at_site = collections.defaultdict(list)
        for n, d in D["balls"].items():
            b = B.balls[n]
            if d["via"]:
                s = tuple(d["via"]["site"])
                at_site[s].append(n)
                if s not in b.corners():
                    say("ball %s: via site %s is not at one of its corners" % (n, s))
                if s in B.closed:
                    say("ball %s: via at %s inside a power channel" % (n, s))
                if s not in b.sites:
                    say("ball %s: via at %s, allowed %s (block, pin or channel)" % (n, s, b.sites))
            if b.kind == "nc" and (d["via"] or d["layer"]):
                say("ball %s has no net but a via or a layer" % n)
            if b.kind in ("plane", "track") and not d["via"] and n not in D["no_via"]:
                say("supply ball %s has no via and is not listed" % n)
            if b.kind == "plane" and d["layer"]:
                say("plane ball %s leaves on a layer" % n)
            if d["layer"]:
                if d["layer"] not in b.layers:
                    say("ball %s leaves on %s, allowed %s" % (n, d["layer"], b.layers))
                if (d["layer"] == B.pad_layer) != (d["via"] is None):
                    say("ball %s: layer %s %s a via" % (n, d["layer"], "with" if d["via"] else "without"))
                bad += ["%s: %s" % (ref, m) for m in _check_path(B, n, b, d)]
            elif b.kind == "signal" and d["via"]:
                say("ball %s is left but has a via" % n)
        for s, names in at_site.items():
            nets = {B.balls[n].net for n in names}
            if len(nets) > 1:
                say("site %s holds vias of %s" % (s, sorted(nets)))
            if len(names) > 1 and (any(B.balls[n].kind != "plane" for n in names) or len(names) > share):
                say("site %s is shared by %s (%d ball(s) per via allowed, plane balls only)" % (s, names, share))
        shared = sorted(tuple(v["site"]) for v in D["shared"])
        if shared != sorted(s for s, names in at_site.items() if len(names) > 1):
            say("the list of shared vias does not match the vias")
        if P.share["max"] is not None and len(shared) > P.share["max"]:
            say("%d shared vias, share.max is %s" % (len(shared), P.share["max"]))
        # strips: tracks through each against its capacity; no pad-layer track over a via
        vias = set(at_site)
        use = collections.Counter()
        for n, d in D["balls"].items():
            if d["layer"] and d["nodes"]:
                L = d["layer"]
                for a, b2 in zip(d["nodes"], d["nodes"][1:]):
                    use[L, min(tuple(a), tuple(b2)), max(tuple(a), tuple(b2))] += 1
                if L == B.pad_layer:
                    for q in d["nodes"]:
                        if tuple(q) in vias:
                            say("ball %s: its %s track runs over the via at %s" % (n, L, q))
        for (L, a, b2), k in sorted(use.items()):
            fl, width = B.flank(L, a, b2)
            cap = B.caps(L, width)[sum(1 for q in fl if (q in B.at if L == B.pad_layer else q in vias))]
            if k > cap:
                say("%s strip %s-%s: %d tracks, room for %d" % (L, a, b2, k, cap))
        for p, q in B.pairs:
            if D["balls"][p]["layer"] != D["balls"][q]["layer"]:
                say("pair %s / %s: layers %s / %s" % (p, q, D["balls"][p]["layer"], D["balls"][q]["layer"]))
        movers = [n for n, b in B.balls.items() if b.kind in ("signal", "track")]
        left = sorted(n for n in movers if not D["balls"][n]["layer"])
        if sorted(D["left"]) != left:
            say("the list of balls left does not match the balls")
        T = D["totals"]
        if T["out"] != len(movers) - len(left) or T["left"] != len(left) or T["vias"] != len(vias) or T["shared"] != len(shared):
            say("the totals do not match the balls")
        if any(sum(1 for n in movers if D["balls"][n]["layer"] == L) != k for L, k in T["by_layer"].items()):
            say("the per-layer totals do not match the balls")
    return bad


def _check_path(B, n, b, d):
    L, nodes = d["layer"], [tuple(q) for q in d["nodes"] or []]
    if not nodes:
        return ["ball %s leaves on %s without a path" % (n, L)]
    valid = set(B.nodes(L))
    first = b.corners() if L == B.pad_layer else B.feed(L, tuple(d["via"]["site"])) if d["via"] else []
    out = []
    if nodes[0] not in first:
        out.append("ball %s: its path starts at %s, not beside the ball or its via" % (n, nodes[0]))
    for a, c in zip(nodes, nodes[1:]):
        if abs(a[0] - c[0]) + abs(a[1] - c[1]) != 1 or c not in valid:
            out.append("ball %s: step %s-%s is not a strip" % (n, a, c))
        if B.rim_sides(L, a):
            out.append("ball %s: its path goes on after the rim node %s" % (n, a))
    side = _exit_side(B, L, nodes[-1], B.classes[b.cls]["sides"])
    if side is None:
        out.append("ball %s: its path ends at %s, not on a side it may leave by (%s)" % (n, nodes[-1], " ".join(B.classes[b.cls]["sides"])))
    elif not d["exit"] or d["exit"]["side"] != side:
        out.append("ball %s: exit %s, its path ends on side %s" % (n, d["exit"], side))
    return out


# ---------------------------------------------------------------------------------------------------- the report
def report(P, prod, problems=()):
    o = []
    w = o.append
    w("BGA 扇出：分配步（planning.fanout.assign）")
    w("数据 %s；几何 %s；共用过孔 %s%s" % (P.fan_path.replace("\\", "/").split("/")[-1], P.geo_path.replace("\\", "/").split("/")[-1],
                                  prod["share_mode"], "；只算容量（目标只有出得去的球数）" if prod["capacity"] else ""))
    for ref, B in P.bgas.items():
        D = prod["bga"][ref]
        T, S = D["totals"], D["solve"]
        w("")
        w("== %s：%d × %d 位，球距 %g × %g，%d 个球（信号 %d，平面 %d，走线的电源 %d，无网络 %d），差分对 %d 对" % (
            ref, B.ncol, B.nrow, B.px, B.py, T["balls"], T["signal"], T["plane"], T["track"], T["nc"], T["pairs"]))
        r = D["rules"]
        w("规则值：线 %g，间距 %g，过孔 %g / %g，孔到铜 %g，焊盘 %g%s" % (
            r["track"], r["clearance"], r["via"], r["hole"], r["hole_clearance"], r["pad"],
            "（fan.toml 覆盖了 %s）" % "、".join(r["override"]) if r["override"] else ""))
        w("通道容量（两侧 0 / 1 / 2 个障碍）：焊盘层 %s 焊盘之间 %s，其余层过孔之间 %s" % (
            B.pad_layer, D["caps"]["pad_layer"]["x"], D["caps"]["other"]["x"]))
        w("求解：%s；出得去 %d / %d%s；过孔 %d 个，共用 %d 处（每孔至多 %d 球）" % (
            {"optimal": "到停止条件", "time limit": "到时限"}.get(S["status"], S["status"]), T["out"], T["out"] + T["left"],
            "（上界 %s）" % S["bound_out"] if S["bound_out"] is not None else "", T["vias"], T["shared"], S["share"]))
        if len(S["passes"]) > 1:
            w("  先后两遍：" + "；".join("每孔 %d 球时剩 %d 个球、%d 个电源球没孔" % (p["share"], p["left"], p["no_via"]) for p in S["passes"]))
        w("各层出线：" + "，".join("%s %d" % (L, k) for L, k in T["by_layer"].items()))
        rings = collections.defaultdict(collections.Counter)
        for n, d in D["balls"].items():
            if d["kind"] in ("signal", "track"):
                rings[d["ring"]][d["layer"] or "left"] += 1
        w("按圈（第 1 圈最外）：")
        for k in sorted(rings):
            w("  第 %d 圈：%s%s" % (k, "，".join("%s %d" % (L, rings[k][L]) for L in B.layers if rings[k][L]),
                                 "；没出去 %d" % rings[k]["left"] if rings[k]["left"] else ""))
        w("没出去的球（%d）：%s" % (len(D["left"]), "，".join("%s %s（第 %d 圈%s）" % (
            n, D["balls"][n]["net"], D["balls"][n]["ring"], "，钉住 %s" % D["balls"][n]["pin"] if D["balls"][n]["pin"] else "")
            for n in D["left"]) or "无"))
        if D["no_via"]:
            w("没有过孔的电源或地球（%d）：%s" % (len(D["no_via"]), "，".join("%s %s" % (n, D["balls"][n]["net"]) for n in D["no_via"])))
        if D["lost"]:
            w("分到了层但画不出路径的球（%d）：%s" % (len(D["lost"]), "，".join(D["lost"])))
        if D["crossings"]:
            w("不同线组的线在同一层交叉（%d 处，模型不排除，要用钉住项或目标位置解开）：%s" % (len(D["crossings"]), "，".join(
                "%s %s 处 %s × %s" % (c["layer"], c["node"], c["balls"][0], c["balls"][1]) for c in D["crossings"])))
        w("共用过孔（%d 处，逐处）：%s" % (len(D["shared"]), "" if D["shared"] else "无"))
        for v in D["shared"]:
            w("  %s：%s 共用位 %s（%.4f, %.4f）" % (v["net"], " + ".join(v["balls"]), v["site"], v["pos"][0], v["pos"][1]))
        if D["channels"]:
            w("电源通道（两侧过孔背离通道，硬约束）：" + "；".join("%s–%s 关掉 %d 个过孔位" % (c["from"], c["to"], len(c["sites"])) for c in D["channels"]))
        if D["boundary"]:
            w("自己的铜皮块里没有过孔位的电源球（贴着块的边界，放开到任意位）：" + "，".join(D["boundary"]))
        if D["pins"]:
            w("钉住项（%d 个球）：%s" % (len(D["pins"]), "，".join("%s %s%s" % (
                n, " ".join("%s=%s" % kv for kv in sorted(p["pin"].items())), "" if p["out"] else "（没出去）") for n, p in sorted(D["pins"].items()))))
        for name, g in D["groups"].items():
            w("线组 %s：线头 %d 个，顺时针顺序：%s" % (name, len(g["stubs"]), " ".join(
                "%s(%s@%s%s)" % (s["net"], s["ball"], s["layer"], s["side"]) for s in g["stubs"]) or "无"))
            if g["wanted"] is not None:
                w("  对端顺序：%s；颠倒 %d 对" % (" ".join(g["wanted"]), g["inversions"]))
                if g["swaps"]:
                    w("  换位建议：" + "，".join("%s 处的 %s 改接 %s" % (s["ball"], s["net"], s["takes"]) for s in g["swaps"])
                      + "；换后颠倒 %d 对" % g["inversions_after"])
                else:
                    w("  换位建议：无%s" % ("（没有声明可换位的网络）" if g["inversions"] else ""))
    w("")
    if problems:
        w("产物自查：%d 处不符" % len(problems))
        for p in problems:
            w("  " + p)
    else:
        w("产物自查：通过（过孔位、通道、容量、路径、钉住项、差分对、清单和合计）")
    w("模型的口径：只按格点上的通道计数；不查线序、等长、差分对并行、背面电容；同一线组的线互不交叉，不同线组（各自有出口边或目标）")
    w("之间的交叉只列出、不排除。板子上的结论由扇出检查读板子给。")
    return "\n".join(o) + "\n"
