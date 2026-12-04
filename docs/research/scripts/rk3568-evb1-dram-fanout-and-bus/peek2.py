import json,sys,collections
d=json.load(open(sys.argv[1]))
print(d['layers'])
for p in d['packages']:
    print(p['ref'],p['value'],p['layer'],p['at'],p['rot'],p['npads'])
    if p['ref'] in ('U3300','U3301'):
        for pd in sorted(p['pads'],key=lambda q:q['n'])[:200]:
            print('  ',pd['n'],pd['at'],pd['net'],pd['size'],pd['shape'],pd['layers'])
vs=collections.Counter((v['w'],v['drill'],tuple(v['layers'])) for v in d['vias'])
print(vs.most_common(20))
tw=collections.Counter((t['layer'],t['w']) for t in d['tracks'])
print(sorted(tw.items()))
