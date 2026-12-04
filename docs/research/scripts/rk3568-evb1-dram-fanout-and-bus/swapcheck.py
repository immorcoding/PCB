import sys, json, re, collections
sys.path.insert(0, sys.argv[4])
import lib
B = lib.load(sys.argv[1])
pins = {p['ball']: p for p in json.load(open(sys.argv[2], encoding='utf-8'))}
plen = json.load(open(sys.argv[3], encoding='utf-8'))
O = lib.load(sys.argv[5])
ours_ball = {}
for pd in O['pk']['U1']['pads']:
    if pd['net'].startswith('DDR_'): ours_ball[pd['net']] = pd['n']
R = json.load(open(sys.argv[6]))
u = B['pk']['U1000']
mism = []
for pd in u['pads']:
    n = pd['net']
    if not n.startswith('DDR4_') : continue
    p = pins.get(pd['n'])
    names = p['name'].split('/') if p else []
    ok = n in names or any(n.split('_A')[0] == x.split('_A')[0] for x in names)
    d3 = [x for x in names if x.startswith('DDR3_')]
    if n not in names:
        mism.append((pd['n'], n, p and p['name']))
print('EVB1 SoC balls whose net is not the ball\'s DDR4 name:', len(mism))
for m in mism: print('  ', m)
# lane correspondence: EVB1 lane SoC balls -> DDR3 names
for lane, rows in R['bus'].items():
    if 'addr' in lane: continue
    out = []
    tot = []
    for r in rows:
        net = r['full_net']
        b = [pd['n'] for pd in u['pads'] if pd['net'] == net]
        if not b:
            continue
        nm = pins[b[0]]['name'].split('/')
        d3 = [x for x in nm if x.startswith('DDR3_')]
        out.append('%s@%s=%s' % (r['net'], b[0], d3[0] if d3 else '?'))
        tot.append((r['net'], r['len'], plen.get(b[0]), r['len'] + plen.get(b[0], 0)))
    print(lane, ' '.join(out))
    L = [t[1] for t in tot]; T = [t[3] for t in tot]
    print('   board %.2f-%.2f (spread %.2f); board+package %.2f-%.2f (spread %.2f)' % (min(L), max(L), max(L) - min(L), min(T), max(T), max(T) - min(T)))
    dqs = [t for t in tot if 'DQS' in t[0]]
    ref = sum(t[3] for t in dqs) / len(dqs)
    print('   vs DQS avg (board+pkg %.2f): ' % ref + ' '.join('%s %+.2f' % (t[0], t[3] - ref) for t in sorted(tot, key=lambda t: t[3])))
# our SoC balls for the same DDR3 names
print('ours: DDR_DQ0 ball', ours_ball.get('DDR_DQ0'), 'DQ8', ours_ball.get('DDR_DQ8'), 'DQ16', ours_ball.get('DDR_DQ16'), 'DQ24', ours_ball.get('DDR_DQ24'))
