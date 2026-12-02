"""The pair_check benchmark's routes file: nothing is routed from it, pair_check reads its TUNING["pair"] (spec #64 E:
the pair limits live in the routes file's TUNING). The serpentine keys carry profile C's values (busroute.tune
refuses a TUNING without one); the pair limits are docs/rule-profiles/if-ddr3.md's (差分对)."""
TUNING = {
    "groups": {},
    "margin": 0.3, "radius": 0.25, "amp": 0.5, "amp_max": 2.0, "pitch": {"default": 0.3},
    "end": 0.35, "clr": 0.19, "area_gap": 0.127, "keep": 0.7,
    "pair": {
        "ear_max": 0.20,             # ear height cap, mm
        "ear_legs": 3,               # ear legs edge to edge, in track widths (3W)
        "amp_max": 3.0,              # pair serpentine amplitude cap, mm
        "via_pitch": [0.60, 0.80],   # the two vias of a pair, centre to centre, mm
        "gnd_via": 0.635,            # nearest ground via of a pair via (25 mil, HS p.23), mm
        "guard": 0.20,               # ground copper this close to a line's outer edge guards it, mm
    },
}
