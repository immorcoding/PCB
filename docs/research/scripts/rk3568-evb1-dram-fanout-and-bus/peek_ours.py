import json,sys,collections
d=json.load(open(sys.argv[1]))
for p in d['packages']:
    if p['ref'] in ('U1','U2','U3'):
        print(p['ref'],p['value'],p['at'],p['rot'],p['layer'],len(p['pads']))
        if p['ref']=='U2':
            for pd in sorted(p['pads'],key=lambda q:(q['n'][0],int(q['n'][1:]))): print('  ',pd['n'],[round(x,3) for x in pd['at']],pd['net'],pd['size'])
print(collections.Counter((v['w'],v['drill'],tuple(v['layers'])) for v in d['vias']))
print(sorted(collections.Counter((t['layer'],round(t['w'],4)) for t in d['tracks']).items()))
