"""R13 = R8_fan.toml with the computed plan: [solve] plan = "file", the hand-written [[bga.U1.reserve]] and every
[[bga.U1.block]] (L3 and L6) removed, five [[bga.U1.supply]] (exits as the r3 copy run of PR #219) added.
python mkR13.py <R8_fan.toml> <out R13.toml>"""
import sys

src = open(sys.argv[1], encoding="utf-8").read().replace("\r\n", "\n")
lines = src.split("\n")
DROP_COMMENTS = (
    "# issue 196 follow-up: corridors from the official boards' ways out, reserved for the supply",
    "# issue 196 follow-up: blocks (the corridor itself: its ways and its sites +- 0.4), L3",
    "# issue 196 part 2: pad blocks on L6 (the core column of the issue's table, each edge 0.1 in from the via-site lines)",
)
SUPPLY = """# issue 204 part two: the big supplies and the sides their copper leaves by (as the r3 copy run, PR #219); their
# corridors, L3 territories, reserved sites and L6 pad blocks come from fan_plan.toml ([solve] plan = "file")
[[bga.U1.supply]]
net = "VCC_DDR"
exit = ["W", "N"]
[[bga.U1.supply]]
net = "VDD_CPU"
exit = ["N", "E"]
[[bga.U1.supply]]
net = "VDD_NPU"
exit = ["E"]
[[bga.U1.supply]]
net = "VDD_LOGIC"
exit = ["E"]
[[bga.U1.supply]]
net = "VDD_GPU"
exit = ["S"]
"""
out, skip, inserted, n_res, n_blk = [], False, False, 0, 0
for l in lines:
    s = l.strip()
    if s in ("[[bga.U1.reserve]]", "[[bga.U1.block]]"):
        n_res += s == "[[bga.U1.reserve]]"
        n_blk += s == "[[bga.U1.block]]"
        skip = True
        if not inserted:
            out.append(SUPPLY.rstrip("\n"))
            inserted = True
        continue
    if skip:
        if s.startswith("[") or s.startswith("#") or s == "":
            skip = False
        else:
            continue
    if s in DROP_COMMENTS:
        continue
    out.append(l)
    if s == "[solve]":
        out.append('plan = "file"                        # issue 204 part two: blocks and reserved sites from fan_plan.toml')
txt = "\n".join(out)
while "\n\n\n\n" in txt:
    txt = txt.replace("\n\n\n\n", "\n\n")
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(txt)
print("reserve removed", n_res, "block removed", n_blk, "supply inserted", inserted)
