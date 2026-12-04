import sys, json, collections, math
R = json.load(open(sys.argv[1]))
print('=====', R['kind'])
for ref, D in R['drams'].items():
    print('\n##', ref, 'SoC in canonical uv', [round(x, 2) for x in D['soc_uv']], 'facing order', D['facing'], 'compass', D['compass'])
    bal = D['balls']
    c = collections.Counter((r['role'], r['fan']) for r in bal.values())
    print(' role x fan:', sorted(c.items()))
    # signals: layer after first via, via offset
    sig = {b: r for b, r in bal.items() if r['role'] in ('dq/dm', 'dqs', 'ck', 'addr/ctl', 'vref', 'nc/misc') and 'exit' in r}
    lay = collections.Counter((r['role'], r['fan'], tuple(r['in_box_layers']), r['exit']['L'] if r['exit'] else None) for r in sig.values())
    for k, v in sorted(lay.items(), key=str): print('   sig', k, v)
    offs = collections.Counter()
    for b, r in bal.items():
        for v in r.get('vias', []):
            d, e = v['d'], v['e']
            offs[(r['role'] if r['role'] in ('GND', 'supply') else 'signal', round(d, 1), round(e, 1))] += 1
    print(' via offsets (role, du, dv): count')
    for k, v in sorted(offs.items(), key=lambda kv: (kv[0][0], -kv[1])): print('   ', k, v)
    pw = collections.Counter()
    for b, r in bal.items():
        if r['role'] in ('GND', 'supply'):
            pw[(r['role'], len(r.get('vias', [])), r.get('via_in_pad', 0), len(r.get('tied_pads', [])))] += 1
    print(' supply/GND (role, n dog-bone vias, via-in-pad, tied pads):', sorted(pw.items()))
    print(' shared vias:', D['shared_vias'])
    print(' vias in box:', D['vias_in_box'])
    print(' tracks in box:', D['tracks_in_box'])
    for lname, L in D['lanes'].items():
        c = collections.Counter((e[2], e[3]) for e in L['exits'])
        print(' lane', lname, 'exits (layer, side):', dict(c))
        print('     ', ' '.join('%s:%s/%s/%s' % (e[0].replace('DDR4_', '').replace('DDR_', ''), e[1], e[2], e[3]) for e in sorted(L['exits'], key=lambda e: e[1])))
    for pn, P in D['pairs'].items():
        print(' pair', pn, P['balls'], 'P', P['P_fan'], P['P_layers'], P['P_exit'] and (P['P_exit']['L'], P['P_exit']['side'], round(P['P_exit']['along'], 3)),
              'N', P['N_fan'], P['N_layers'], P['N_exit'] and (P['N_exit']['L'], P['N_exit']['side'], round(P['N_exit']['along'], 3)))
        print('      couple at uv', P['couple_uv'] and [round(x, 2) for x in P['couple_uv']], 'inside box', P['couple_inside_box'],
              'unc P %s N %s' % (P['unc_P'] and round(P['unc_P'], 2), P['unc_N'] and round(P['unc_N'], 2)),
              'between', P['between'], 'pitch in/out', P['pitch_in'] and round(P['pitch_in'], 3), P['pitch_out'] and round(P['pitch_out'], 3),
              'w in', P['w_in'], 'w out', P['w_out'], 'exit gap', P['exit_gap'] and round(P['exit_gap'], 3),
              'first vias', P['P_first_via'] and [round(x, 2) for x in P['P_first_via']['uv']], P['N_first_via'] and [round(x, 2) for x in P['N_first_via']['uv']])
print('\n== order')
for k, o in R['order'].items():
    print(k, 'inv', o['inv'], 'n', o['n'], 'tied', o['tied'])
    print('   SoC cw   ', ' '.join('%s(%s)' % tuple(x) for x in o['soc_order']))
    print('   DRAM want', ' '.join('%s(%s)' % tuple(x) for x in o['dram_wanted']))
if R.get('bus'):
    print('\n== bus')
    for lname, rows in R['bus'].items():
        lens = [r['len'] for r in rows]
        vc = collections.Counter(len(r['vias']) for r in rows)
        print(lname, 'n', len(rows), 'len %.2f-%.2f' % (min(lens), max(lens)), 'vias/net', dict(vc),
              'layer seqs', dict(collections.Counter(tuple(r['layers']) for r in rows)))
        for r in rows:
            print('   %-12s len %6.2f %s vias %s meander %s straight_after %s to %s' % (
                r['net'], r['len'], r['per_layer'], [(v['from_dram'], v['from_soc'], v['in_dram_box'], v['in_soc_box']) for v in r['vias']],
                [(m['L'], m['from_dram'], m['to_from_dram'], m['from_soc']) for m in r['meander']], r['straight_after'], r['to']))
    print('\n== spacing (edge to edge, mm)')
    for k, v in R['spacing'].items(): print(k, v)
    print('\n== tee')
    for t in R['tee']: print(t)
