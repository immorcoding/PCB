import sys, math, json
sys.path.insert(0, sys.argv[3])
import lib
for path, soc, drams in [(sys.argv[1], 'U1000', ['U3300', 'U3301']), (sys.argv[2], 'U1', ['U2', 'U3'])]:
    B = lib.load(path)
    S = B['pk'][soc]; sb = [pd['at'] for pd in S['pads']]
    print('==', path.split('/')[-1], soc, 'at', S['at'], 'rot', S['rot'], 'pads', len(sb))
    for d in drams:
        P = B['pk'][d]; db = [pd['at'] for pd in P['pads']]
        F = lib.Frame(P)
        m = min((math.dist(a, b), a, b) for a in sb for b in db)
        cc = math.dist(S['at'], F.c)
        suv = F.to(S['at'])
        ang = math.degrees(math.atan2(suv[1], suv[0]))
        # SoC frame coords of DRAM centre
        sf = lib.SocFrame(S); duv = sf.to(F.c)
        print(' ', d, 'centre', [round(x, 3) for x in F.c], 'rot', P['rot'], 'centre-centre %.2f' % cc,
              'min ball-ball %.2f' % m[0], 'SoC ball', [round(x, 2) for x in m[1]], 'DRAM ball', [round(x, 2) for x in m[2]],
              'SoC centre in DRAM canon', [round(x, 2) for x in suv], 'DRAM centre in SoC frame', [round(x, 2) for x in duv])
    a, b = [lib.Frame(B['pk'][d]) for d in drams]
    ba = [pd['at'] for pd in B['pk'][drams[0]]['pads']]; bb = [pd['at'] for pd in B['pk'][drams[1]]['pads']]
    print('  DRAM-DRAM centre %.2f, min ball-ball %.2f' % (math.dist(a.c, b.c), min(math.dist(x, y) for x in ba for y in bb)))
