import sys, json, math, collections
sys.path.insert(0, sys.argv[5])
import lib
for path, rpath, drams in [(sys.argv[1], sys.argv[3], ['U3300', 'U3301']), (sys.argv[2], sys.argv[4], ['U2', 'U3'])]:
    B = lib.load(path); R = json.load(open(rpath))
    print('==', path)
    for d in drams:
        F = lib.Frame(B['pk'][d]); D = R['drams'][d]
        ch = collections.Counter()
        for v in B['vias']:
            u, w = F.to(v['at'])
            if abs(u) < 1.2 and abs(w) <= 6.4:
                ch[v['net'] if 'DQS' in v['net'] or 'CLK' in v['net'] or '_CK' in v['net'] else ('GND' if v['net']=='GND' else 'other')] += 1
        print(d, 'vias in the centre channel (|u|<1.2, inside the ball rows):', dict(ch))
        # off-site signal vias (not at +-0.4,+-0.4)
        off = []
        for b, r in D['balls'].items():
            for v in r.get('vias', []):
                if not (abs(abs(v['d']) - 0.4) < 0.06 and abs(abs(v['e']) - 0.4) < 0.06):
                    off.append((b, r['role'], round(v['d'], 2), round(v['e'], 2)))
        sig = [o for o in off if o[1] not in ('GND', 'supply')]
        print('  signal vias not on the diagonal site:', len(sig), sig)
        print('  supply/GND vias not on the diagonal site:', len(off) - len(sig))
        # ball counts by role
        print('  balls by role', dict(collections.Counter(r['role'] for r in D['balls'].values())))
        # pairs: via spacing
        for pn, P in D['pairs'].items():
            a, b = P['P_first_via'], P['N_first_via']
            if a and b:
                print('  pair', pn, 'via centre distance %.3f' % math.dist(a['uv'], b['uv']), 'dog-bone P %.2f N %.2f' % (a['s'], b['s']))
    if R.get('bus'):
        # mid-bus vias per lane: those outside both boxes
        for lane, rows in R['bus'].items():
            if 'addr' in lane: continue
            mids = [(r['net'], v) for r in rows for v in r['vias'] if not v['in_dram_box'] and not v['in_soc_box']]
            if not mids: continue
            pts = [v['p'] for _, v in mids]
            dd = sorted(math.dist(p, q) for i, p in enumerate(pts) for q in pts[i + 1:])
            gv = [v for v in B['vias'] if v['net'] == 'GND']
            ng = [min(math.dist(p, g['at']) for g in gv) for p in pts]
            print(lane, 'mid-bus vias', len(mids), [(n, v['from_dram'], v['from_soc']) for n, v in mids], 'min spacing %.2f' % dd[0] if dd else '', 'nearest GND via %.2f-%.2f' % (min(ng), max(ng)))
