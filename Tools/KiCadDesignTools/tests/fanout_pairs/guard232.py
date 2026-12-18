"""Issue 232 (K323): the paths' rounds and the guard after the parts, by hand (model.solve_bga on a small array in the
solver's Python: numpy, scipy; check.py runs it through core.heavy).

A 6 x 6 array (tests/fanout_caps/syn.py), a low-priority pair PP / PN (B2 / B3, class "g" on L4 only: it leaves by two vias,
a strict unit) among ground balls, one 0201 between VA and GND on the back (L4) so that the parts' path (_caps_path)
runs and records what is out before the parts. The paths step is wrapped (`fake`): it loses the pair, as RK3568 r4's
paths lost MIPI_DSI_TX1_D1 ("as a unit, room") although the low-priority level counted it out,
   once     on the first pair of via sites the level gives it (any other pair of sites is laid): the path round bans
            that choice, the level gives other sites, the pair is out; no guard;
   always   on whatever sites: [solve] unknown = "go": the pair listed by the guard and lost; "stop" (the default):
            the assign step stops (data.FanError naming the pair and K323);
   off      `once` with [solve] path_rounds = 0 (the state before: the pair lost, unknown = "go" lists it);
   single   `once` for the low-priority single SX (D3): round 1 its window of whole tracks (K324; the stand-in still loses the
            same choice), round 2 the ban: SX out on another site or layer;
   ban      `once` for the pair with [solve] path_fix = "ban" (K323): out after one round;
   parts    SX lost whenever it leaves on the pad layer (L1) and every via site of SX closed by any placed part (a
            stand-in for a part's pads and via, `closing`): the path round puts SX off L1 (a via need), the level leaves
            it, C1 gives way (K325), SX out by a via; no guard.
   back     (issue 246) as `parts`, but SX lost on any choice: the round where C1 gives way is not kept (SX lost by
            its via too), so C1 is given back (placed in the product, rec caps and B.cap_fix as before the round).

Prints one JSON line: {"once": {...}, "always": {...}, "stop": "...", "off": {...}}."""
import json, shutil, sys, tempfile

from Tools.KiCadDesignTools.planning.fanout import data, model
from Tools.KiCadDesignTools.tests.fanout_caps import syn

MAP = """
A GND -  GND -  GND -
B -   PP PN  -  GND -
C GND -  GND VA GND -
D -   GND SX GND -  GND
E GND -  GND -  GND -
F -   GND -  GND -  GND
"""
BOARD = syn.BOARD + """
[pairs]
detect = true
[[pairs.class]]
name = "g"
match = ["P*"]
width = 0.09
gap = 0.12
layers = ["L4"]
"""
FAN = """[solve]
time = 30
[caps]
solve = "count"
[bga.U1]
layers = ["L1", "L4"]
outward = false
[[bga.U1.cap]]
refs = ["C1"]
[[group]]
name = "spare"
bga = "U1"
nets = ["PP", "PN"]
[[group]]
name = "sx"
bga = "U1"
nets = ["SX"]
[bga.U1.low]
nets = ["PP", "PN", "SX"]
"""
PAIR = ("B2", "B3")
SX = ("D3",)


def fake(mode, seen, who, full):
    """model.route wrapped: the balls of `who` (the pair, or the single SX) lost on their first choice of via sites and
    layer (once) or on any (always). seen: each choice as the paths got it."""
    real = model.route

    def route(P, B, raw, ties=(), coupled=()):
        got = list(real(P, B, raw, ties, coupled))
        r = [raw.get(n) or {} for n in who]
        if all(x.get("layer") in B.layers for x in r) and list(B.layers) == full:     # (not _pad_crossers' pad layer)
            key = tuple(tuple(x["site"]) if x.get("site") else None for x in r) + (r[0]["layer"],)
            seen.append(list(key))
            if mode == "always" or (mode == "pad" and r[0]["layer"] == B.pad_layer) or \
                    (mode == "once" and key == tuple(tuple(x) if isinstance(x, list) else x for x in seen[0])):
                got[3] = sorted(set(got[3]) | set(who))
                got[6] = {L: {k: u for k, u in U.items() if not set(u["pair"]) & set(who)} for L, U in got[6].items()}
        return tuple(got)
    return route, real


def closing(B, who):
    """model.cap_fix wrapped (K325): any placed part closes every via site of the balls of `who` to their nets, as a
    part's pads or via would (the parts' own vias stay allowed there)."""
    real = model.cap_fix
    corners = {tuple(s) for n in who for s in B.balls[n].corners()}
    mine = {B.balls[n].net for n in who}
    every = frozenset(b.net for b in B.balls.values() if b.net) | {"GND", "VA"}

    def cap_fix(C, chosen):
        fix = real(C, chosen)
        if list(chosen):
            for s in corners:
                fix["closed"][s] = fix["closed"].get(s, every) - mine
        return fix
    return cap_fix, real


def one(d, mode, unknown="go", rounds=None, who=PAIR, fix=None, close=False):
    P = data.load(d)
    P.solve["unknown"] = unknown
    if rounds is not None:
        P.solve["path_rounds"] = rounds
    if fix is not None:
        P.solve["path_fix"] = fix
    B = P.bgas["U1"]
    seen = []
    route, real = fake(mode, seen, who, list(B.layers))
    model.route = route
    cf, cf0 = closing(B, who) if close else (model.cap_fix, model.cap_fix)
    model.cap_fix = cf
    try:
        out = model.solve_bga(P, B, P.share["mode"], float(P.solve["time"]), False)
    finally:
        model.route, model.cap_fix = real, cf0
    return {"lost": sorted(out["lost"]), "sites": [(out["balls"].get(n) or {}).get("site") for n in who],
            "layers": [(out["balls"].get(n) or {}).get("layer") for n in who], "seen": seen,
            "rounds": [{k: r.get(k) for k in ("round", "lost", "kept", "windows", "banned", "parts_gave", "parts_back")} for r in out.get("path_rounds", [])],
            "parts": sorted(x["ref"] for x in (out.get("caps") or {}).get("placed", [])),
            "guard": out.get("guard"), "pre": {k: sorted(v) for k, v in (getattr(B, "_pre_parts", None) or {}).items()}}


def main():
    root = tempfile.mkdtemp(prefix="guard232_")
    res = {}
    try:
        d = syn.folder(root, "g", MAP, FAN, {"C1": ("0201", "VA", "GND")}, BOARD)
        res["once"] = one(d, "once")
        res["always"] = one(d, "always")
        try:
            one(d, "always", unknown="stop")
            res["stop"] = None
        except data.FanError as e:
            res["stop"] = str(e)
        res["off"] = one(d, "once", rounds=0)
        res["single"] = one(d, "once", who=SX, fix="window")     # K324: a window first, then the ban
        res["ban"] = one(d, "once", fix="ban")               # K323: the ban at once
        res["parts"] = one(d, "pad", who=SX, close=True)     # K325: off the pad layer, the part gives way
        res["back"] = one(d, "always", who=SX, close=True)   # issue 246: that round not kept: the part back
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(json.dumps(res, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
