import json,sys,collections
d=json.load(open(sys.argv[1]))
u=[p for p in d['packages'] if p['ref']=='U1000'][0]
ddr=[pd for pd in u['pads'] if 'DDR' in pd['net'] and 'VCC' not in pd['net']]
print(len(ddr))
for pd in sorted(ddr,key=lambda q:q['net']): print(pd['n'],pd['net'],pd['at'],pd['size'])
# which nets on both DRAMs
nets=collections.defaultdict(list)
for p in d['packages']+d['parts']:
    for pd in p['pads']:
        if 'DDR' in pd['net'] and 'VCC' not in pd['net']: nets[pd['net']].append(p['ref']+'.'+pd['n'])
for n in sorted(nets): print('NET',n,nets[n])
