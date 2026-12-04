import sys; sys.path.insert(0, sys.argv[2])
import json, lib, math
B = lib.load(sys.argv[1])
for r in ['R3300','R3301','R3302','R3303','R3304','R3305','R3306','R3308','R3310','R3313','R3318','R3319','R3320','R3321','R3322','R3323','C3301','C3303']:
    p = B['pk'].get(r)
    if p: print(r, p['value'], p['layer'], p['at'], p['rot'], [(pd['n'], pd['net']) for pd in p['pads']])
for ref in ['U3300','U3301']:
    F = lib.Frame(B['pk'][ref]); s = B['pk']['U1000']['at']
    print(ref, 'centre', F.c, 'ec', F.ec, 'er', F.er, 'SoC in canon', F.to(s))
    # parts on bottom under the DRAM box
    under = [ (q['ref'], q['value']) for q in B['pk'].values() if q.get('layer')=='BOTTOM' and F.inside(q['at'], (5.0,8.0))]
    print('  bottom parts in box', len(under), under)
    top = [ (q['ref'], q['value']) for q in B['pk'].values() if q.get('layer')=='TOP' and q['ref']!=ref and F.inside(q['at'], (5.0,8.0))]
    print('  top parts in box', top)
    zs=[(z['net'], z['Ls']) for z in B['zones'] if any(F.inside(p,(5,8)) for p in z['pts'])]
    print('  zones with a vertex in box', zs)
