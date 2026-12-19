"""Per supply: each via's balls (by name, direct L1 length), as markdown lines. python -I listing.py out/<b>.json"""
import json, sys
o = json.load(open(sys.argv[1], encoding="utf-8"))
for g in ["VDD_CPU", "VDD_LOGIC", "VDD_GPU", "VDD_NPU", "VCC_DDR"]:
    s = o["groups"][g]
    parts = []
    for v in sorted(s["all_vias"], key=lambda v: (-len(v["balls"]), sorted(v["balls"]))):
        bl = v["balls"]
        lab = "+".join("%s %.2f" % (b, bl[b]) for b in sorted(bl)) or "(no ball on L1)"
        if v.get("role") == "fill":
            lab += " [fill]"
        parts.append("{" + lab + "}")
    print("- %s (%s): %s" % (g, ", ".join(s["nets"]), " ".join(parts)))
