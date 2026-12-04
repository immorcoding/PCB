import sys, math, json
sys.path.insert(0, sys.argv[3])
import lib
def ang(a, b):
    d = math.degrees(math.atan2(a[0]*b[1]-a[1]*b[0], a[0]*b[0]+a[1]*b[1])); return d
for path, soc, drams in [(sys.argv[1], 'U1000', ['U3300', 'U3301']), (sys.argv[2], 'U1', ['U2', 'U3'])]:
    B = lib.load(path); S = B['pk'][soc]; SF = lib.SocFrame(S)
    print('==', soc, 'board rot', S['rot'])
    for d in drams:
        P = B['pk'][d]; F = lib.Frame(P)
        c = SF.to(F.c)
        # DRAM axes in SoC frame
        o = SF.to(F.back((0, 0)))
        er = [a - b for a, b in zip(SF.to(F.back((0, 1))), o)]   # row axis A->T (long axis)
        ec = [a - b for a, b in zip(SF.to(F.back((1, 0))), o)]   # column axis 1->9
        relrot = math.degrees(math.atan2(ec[1], ec[0]))          # angle of column axis in SoC frame (y down)
        tosoc = (-c[0], -c[1])
        a_long = ang(er, tosoc)       # angle from row axis (A->T) to the line DRAM->SoC
        # facing edge: max dot of outward normal with direction to SoC (in DRAM canon)
        suv = F.to(SF.c if False else S['at'])
        normals = {'A (short, row A)': (0, -1), 'T (short, row T)': (0, 1), 'C1 (long, col 1)': (-1, 0), 'C9 (long, col 9)': (1, 0)}
        l = math.hypot(*suv)
        dots = {k: (n[0]*suv[0]+n[1]*suv[1])/l for k, n in normals.items()}
        # nearest-to-SoC distance of data-ball clusters and of the empty-column axis
        pads = {pd['n']: pd['at'] for pd in P['pads']}
        def socbox_dist(p):
            u, v = SF.to(p); h = 8.775
            return math.hypot(max(abs(u)-h, 0), max(abs(v)-h, 0))
        rowsU = [n for n in pads if n[0] in 'ABCD' and int(n[1:]) in (1,2,3,7,8,9)]
        rowsL = [n for n in pads if n[0] in 'EFGHJ' and int(n[1:]) in (1,2,3,7,8,9)]
        blk = lambda rows, cols: [pads[n] for n in rows if int(n[1:]) in cols]
        out = {}
        for name, pts in [('rows A-D cols 1-3', blk(rowsU, (1,2,3))), ('rows A-D cols 7-9', blk(rowsU, (7,8,9))),
                          ('rows E-J cols 1-3', blk(rowsL, (1,2,3))), ('rows E-J cols 7-9', blk(rowsL, (7,8,9)))]:
            out[name] = round(min(socbox_dist(p) for p in pts), 2)
        # empty columns: centre line u=0 from v=-6 to v=6; its direction vs line to SoC, and does its extension (beyond row A or T) hit the SoC ball field?
        hit = None
        for sgn in (-1, 1):
            for k in range(0, 600):
                v = sgn * (6 + k * 0.1)
                p = F.back((0, v)); uu, vv = SF.to(p)
                if abs(uu) <= 8.775 and abs(vv) <= 8.775:
                    hit = ('beyond row A' if sgn < 0 else 'beyond row T', round(k * 0.1, 1)); break
            if hit: break
        # perpendicular: does the line through the channel centre across columns (u axis) at v=0 hit SoC?
        print(d, 'centre in SoC frame', [round(x, 2) for x in c], 'DRAM rot rel. SoC %.0f' % ((P['rot'] - S['rot']) % 360),
              'column axis (1->9) angle in SoC frame %.0f deg' % relrot,
              '| angle long axis (A->T) vs line DRAM->SoC centre %.1f deg' % a_long,
              '| facing (cos):', {k: round(v, 2) for k, v in dots.items()},
              '| nearest distance to SoC ball field per data block', out,
              '| empty-column axis extended hits SoC ball field:', hit)
