"""Issue 232 round 3, board-library part of the patch: the chip footprints used under U1 (RK_0201 / RK_0402 / RK_0603)
get a courtyard of body + 0.15 mm on every side (bodies 0.6 x 0.3, 1.0 x 0.5, 1.6 x 0.8: the footprints' F.Fab), so that
two courtyards apart means two bodies 0.30 apart (the user's spacing decision, 2026-12-11) and KiCad's DRC agrees with
the tools. Applied to the library files (<board>/rk3568_ddr3_core.pretty) and to every placed instance in the board file.
python patch_crt.py <board copy dir>"""
import os, re, sys

NEW = {"RK_0201": (0.45, 0.30), "RK_0402": (0.65, 0.40), "RK_0603": (0.95, 0.55)}
d = sys.argv[1]
RECT = re.compile(r'(\(fp_rect\s*\(start )(-?[\d.]+) (-?[\d.]+)(\)\s*\(end )(-?[\d.]+) (-?[\d.]+)(\)(?:(?!\(fp_rect)[\s\S])*?\(layer "[FB]\.CrtYd"\))')


POLY = re.compile(r'(\(fp_poly\s*\(pts\s*)((?:\(xy -?[\d.]+ -?[\d.]+\)\s*){4})(\)(?:(?!\(fp_poly)[\s\S])*?\(layer "[FB]\.CrtYd"\))')


def fix(text, hu, hv):
    n = [0]

    def sub(m):
        n[0] += 1
        return "%s%s %s%s%s %s%s" % (m.group(1), _f(-hu), _f(-hv), m.group(4), _f(hu), _f(hv), m.group(7))

    def subp(m):                                             # a flipped instance's courtyard as four points
        n[0] += 1
        pts = re.findall(r'\(xy (-?[\d.]+) (-?[\d.]+)\)', m.group(2))
        new = " ".join("(xy %s %s)" % (_f(hu if float(x) > 0 else -hu), _f(hv if float(y) > 0 else -hv)) for x, y in pts)
        return m.group(1) + new + m.group(2)[len(m.group(2).rstrip()):] + m.group(3)
    text = RECT.sub(sub, text)
    return POLY.sub(subp, text), n[0]


def _f(x):
    return ("%.3f" % x).rstrip("0").rstrip(".")


total = {}
for name, (hu, hv) in NEW.items():
    p = os.path.join(d, "rk3568_ddr3_core.pretty", name + ".kicad_mod")
    s = open(p, encoding="utf-8").read()
    s2, n = fix(s, hu, hv)
    open(p, "w", encoding="utf-8", newline="").write(s2)
    total[name + " library"] = n
pcb = os.path.join(d, "rk3568_ddr3_core.kicad_pcb")
s = open(pcb, encoding="utf-8").read()
out, pos = [], 0
for m in re.finditer(r'\n\t\(footprint "[^"]*:(RK_0201|RK_0402|RK_0603)"', s):
    start = m.start()
    end = s.find('\n\t(footprint "', start + 10)
    end = len(s) if end < 0 else end
    nxt = s.find("\n\t(", start + 10)                        # the next top-level item ends this footprint
    while nxt >= 0 and s.startswith("\n\t((", nxt):
        nxt = s.find("\n\t(", nxt + 3)
    end = min(end, nxt) if nxt >= 0 else end
    out.append(s[pos:start])
    blk, n = fix(s[start:end], *NEW[m.group(1)])
    total[m.group(1) + " placed"] = total.get(m.group(1) + " placed", 0) + n
    out.append(blk)
    pos = end
out.append(s[pos:])
open(pcb, "w", encoding="utf-8", newline="").write("".join(out))
print(total)
