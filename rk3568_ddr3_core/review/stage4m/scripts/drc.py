"""Stage 4m: DRC of a board through core.heavy.kicad_cli (one at a time); with --refill the zones are refilled and the
board saved first (as build.py's refill_measure). Run from a tool worktree root: python drc.py <board.kicad_pcb> <out.json> [--refill]"""
import collections, json, os, sys
sys.path.insert(0, os.getcwd())
from Tools.KiCadDesignTools.core import heavy
B, out = sys.argv[1], sys.argv[2]
extra = ["--refill-zones", "--save-board"] if "--refill" in sys.argv[3:] else []
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
for k in range(40):
    r = heavy.kicad_cli("pcb", "drc", *extra, "--severity-all", "--units", "mm", "--format", "json", "-o", out, B, check=False)
    if r.returncode != heavy.BUSY:
        break
    heavy.rest(30)
print("kicad-cli exit", r.returncode)
R = json.load(open(out, encoding="utf-8"))
print("violations", len(R["violations"]), dict(sorted(collections.Counter(v["type"] for v in R["violations"]).items())))
print("unconnected", len(R.get("unconnected_items", [])))
for v in R["violations"]:
    if v["type"] in ("diff_pair_gap_out_of_range", "clearance", "shorting_items", "track_width", "track_angle",
                     "hole_clearance", "tracks_crossing", "copper_edge_clearance", "via_diameter", "drill_out_of_range"):
        print(v["type"], v["description"], [i.get("description") for i in v["items"]][:2])
