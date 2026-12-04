"""Measure DRAM fan-out, exits, pairs, order, bus run on one board.

    python -I analyze.py <board.json> <evb1|ours> <out.json> <scripts dir>
"""
import sys
sys.path.insert(0, sys.argv[4])
import json, math, re, collections, statistics
import lib

B = lib.load(sys.argv[1])
KIND = sys.argv[2]
OUT = sys.argv[3]

if KIND == 'evb1':
    SOC = 'U1000'
    DRAMS = ['U3300', 'U3301']
    SUF = {'U3300': '_A', 'U3301': '_B'}
    def lanes_of(ref):
        s = SUF[ref]
        L = {'L': ['DDR4_DQL%d%s' % (i, s) for i in range(8)] + ['DDR4_DML' + s, 'DDR4_DQSL_P' + s, 'DDR4_DQSL_N' + s],
             'U': ['DDR4_DQU%d%s' % (i, s) for i in range(8)] + ['DDR4_DMU' + s, 'DDR4_DQSU_P' + s, 'DDR4_DQSU_N' + s]}
        return {('%s-%s' % (ref, k)): v for k, v in L.items()}
    def pairs_of(ref):
        s = SUF[ref]
        return {'DQSL': ('DDR4_DQSL_P' + s, 'DDR4_DQSL_N' + s), 'DQSU': ('DDR4_DQSU_P' + s, 'DDR4_DQSU_N' + s),
                'CK': ('DDR4_CLKP' + s, 'DDR4_CLKN' + s)}
    SHORT = lambda n: n.replace('DDR4_', '').replace('_A', '').replace('_B', '')
else:
    SOC = 'U1'
    DRAMS = ['U2', 'U3']
    BY = {'U2': (0, 1), 'U3': (2, 3)}
    def lanes_of(ref):
        out = {}
        for k in BY[ref]:
            out['%s-byte%d' % (ref, k)] = ['DDR_DQ%d' % (8 * k + i) for i in range(8)] + ['DDR_DM%d' % k, 'DDR_DQS%d_P' % k, 'DDR_DQS%d_N' % k]
        return out
    def pairs_of(ref):
        a, b = BY[ref]
        return {'DQS%d' % a: ('DDR_DQS%d_P' % a, 'DDR_DQS%d_N' % a), 'DQS%d' % b: ('DDR_DQS%d_P' % b, 'DDR_DQS%d_N' % b),
                'CK': ('DDR_CK_P', 'DDR_CK_N')}
    SHORT = lambda n: n.replace('DDR_', '')


def role(net):
    if net in ('', None) or net.startswith('unconnected') or re.fullmatch(r'N\d+|Net_\d+', net):
        return 'nc/misc'
    if net == 'GND':
        return 'GND'
    if re.search(r'VCC|VDD', net):
        return 'supply'
    if 'VREF' in net:
        return 'vref'
    if re.search(r'DQS', net):
        return 'dqs'
    if re.search(r'_DQ\d|DQ[LU]\d|_DM|DM[LU]', net):
        return 'dq/dm'
    if re.search(r'CLK|_CK_', net):
        return 'ck'
    if re.search(r'ZQ|BG1/VSS', net):
        return 'nc/misc'
    return 'addr/ctl'


GR = {}
def graph(net):
    if net not in GR:
        GR[net] = lib.NetGraph(B, net)
    return GR[net]

socF = lib.SocFrame(B['pk'][SOC])


def box_exit(F, pts, box=None):
    """first crossing of the DRAM box walking the polyline from the pad: (layer, point, side, along)."""
    box = box or F.box
    prevL, prev = None, None
    for L, p in pts:
        if L == 'V':
            if not F.inside(p, box):
                return ('via', p, F.side(p, box), None)
            prev = p; continue
        if prev is not None and prevL == L and F.inside(prev, box) and not F.inside(p, box):
            lo, hi = 0.0, 1.0
            for _ in range(40):
                m = (lo + hi) / 2
                q = (prev[0] + (p[0] - prev[0]) * m, prev[1] + (p[1] - prev[1]) * m)
                if F.inside(q, box): lo = m
                else: hi = m
            q = (prev[0] + (p[0] - prev[0]) * hi, prev[1] + (p[1] - prev[1]) * hi)
            s = F.side(q, box); u, v = F.to(q)
            return (L, q, s, v if s in ('C1', 'C9') else u)
        prevL, prev = L, p
    return None


def soc_exit(pts):
    """walking from the SoC pad: the crossing of the SoC box."""
    prevL, prev = None, None
    for L, p in pts:
        if L == 'V':
            if not socF.inside(p):
                return ('via', p)
            prev = p; continue
        if prev is not None and prevL == L and socF.inside(prev) and not socF.inside(p):
            lo, hi = 0.0, 1.0
            for _ in range(40):
                m = (lo + hi) / 2
                q = (prev[0] + (p[0] - prev[0]) * m, prev[1] + (p[1] - prev[1]) * m)
                if socF.inside(q): lo = m
                else: hi = m
            return (L, (prev[0] + (p[0] - prev[0]) * hi, prev[1] + (p[1] - prev[1]) * hi))
        prevL, prev = L, p
    return None


def far_leaf(G, src, F=None):
    """our stubs: the reachable track node farthest (by path) from src."""
    import heapq
    dist = {src: 0.0}; h = [(0.0, src)]
    while h:
        d, n = heapq.heappop(h)
        if d > dist[n]: continue
        for m, l, k, o in G.adj[n]:
            if d + l < dist.get(m, 1e18) - 1e-12:
                dist[m] = d + l; heapq.heappush(h, (d + l, m))
    cand = [n for n in dist if n[0].startswith('L')]
    return max(cand, key=lambda n: dist[n]) if cand else None


def route(net, ref, pad):
    """polyline from the pad of `ref` to the SoC pad (or, if none reachable, the farthest copper)."""
    G = graph(net)
    src = G.pnode[(ref, pad)]
    dst = None
    for (r, n), pn in G.pnode.items():
        if r == SOC:
            dst = pn
    nodes = G.path(src, dst) if dst else None
    full = nodes is not None
    if not full:
        # other terminals (resistors) first
        others = [pn for (r, n), pn in G.pnode.items() if r != ref]
        for o in others:
            nodes = G.path(src, o)
            if nodes:
                break
        if nodes is None:
            leaf = far_leaf(G, src)
            nodes = G.path(src, leaf) if leaf else [src]
    return lib.path_polyline(nodes), full, nodes


def arclen_pts(pts):
    """polyline -> list of (s, L, p) with vias as zero-length layer switch."""
    out, s, prev, prevL = [], 0.0, None, None
    for L, p in pts:
        if prev is not None:
            s += math.dist(prev, p)
        out.append((s, L, p)); prev = p
    return out


R = {'kind': KIND, 'drams': {}, 'soc': {'ref': SOC, 'c': socF.c, 'rot': B['pk'][SOC]['rot']}}

# ------------------------------------------------------------------------------------------------ per DRAM
for ref in DRAMS:
    pkg = B['pk'][ref]
    F = lib.Frame(pkg)
    socuv = F.to(socF.c)
    D = {'c': F.c, 'ec': F.ec, 'er': F.er, 'soc_uv': socuv, 'balls': {}, 'lanes': {}, 'pairs': {}}
    # which box sides face the SoC
    face = sorted(['A', 'T', 'C1', 'C9'], key=lambda s: -(F.side_normal(s)[0] * socuv[0] + F.side_normal(s)[1] * socuv[1]))
    D['facing'] = face
    D['compass'] = {s: F.compass(*F.side_normal(s)) for s in ['A', 'T', 'C1', 'C9']}
    for pd in pkg['pads']:
        net = pd['net']; rl = role(net)
        uv = F.to(pd['at'])
        rec = {'net': net, 'role': rl, 'uv': uv}
        if rl == 'nc/misc' and not graph(net).segs and not graph(net).vias if net else True:
            rec['fan'] = 'none'
            D['balls'][pd['n']] = rec
            continue
        G = graph(net)
        src = G.pnode[(ref, pd['n'])]
        # L1 copper of this pad up to vias / other pads, inside the box
        seen = {src}; stack = [src]; vias = {}; pads = set(); l1len = 0.0
        while stack:
            n = stack.pop()
            for m, l, k, o in G.adj[n]:
                if m in seen: continue
                if m[0] == 'V':
                    vias[m] = o; continue
                if m[0] == 'P':
                    if m != src: pads.add(m[1:])
                    continue
                if m[0] != 'L1': continue
                if not F.inside(m[1:], (F.half[0] + 0.8, F.half[1] + 0.8)): continue
                seen.add(m); stack.append(m)
        # via in pad
        vip = [v for v in G.vias if math.dist(v['at'], pd['at']) <= 0.2]
        rec['vias'] = [{'uv': F.to(v['at']), 'd': F.to(v['at'])[0] - uv[0], 'e': F.to(v['at'])[1] - uv[1],
                        'w': v['w'], 'drill': v['drill']} for v in vias.values()]
        rec['via_in_pad'] = len(vip)
        rec['tied_pads'] = sorted(p[1] for p in pads if p[0] == ref)
        if rl in ('dq/dm', 'dqs', 'ck', 'addr/ctl', 'vref', 'nc/misc'):
            pts, full, nodes = route(net, ref, pd['n'])
            rec['full'] = full
            ex = box_exit(F, pts)
            fv = None; s = 0.0; prev = pts[0][1] if pts else None
            seq = []
            for L, p in pts:
                if prev is not None: s += math.dist(prev, p)
                prev = p
                if not F.inside(p): break
                if L == 'V' and fv is None:
                    fv = {'uv': F.to(p), 's': s}
                if L != 'V' and (not seq or seq[-1] != L): seq.append(L)
            rec['first_via'] = fv
            rec['in_box_layers'] = seq
            rec['exit'] = None if ex is None else {'L': ex[0], 'p': ex[1], 'uv': F.to(ex[1]), 'side': ex[2], 'along': ex[3],
                                                     'compass': D['compass'].get(ex[2])}
            rec['fan'] = 'L1 direct' if fv is None else 'via'
            rec['pts'] = pts
        else:
            rec['fan'] = 'via' if vias or vip else ('tie' if pads else 'none/pour')
        D['balls'][pd['n']] = rec
    # shared vias: a via reached from 2+ pads
    vcount = collections.Counter()
    for b, rec in D['balls'].items():
        for v in rec.get('vias', []):
            vcount[(round(v['uv'][0], 3), round(v['uv'][1], 3))] += 1
    D['shared_vias'] = sum(1 for k, c in vcount.items() if c > 1)
    # vias / tracks inside the box
    inv = [v for v in B['vias'] if F.inside(v['at'])]
    D['vias_in_box'] = {'n': len(inv), 'by_role': dict(collections.Counter(role(v['net']) for v in inv)),
                        'sizes': dict(collections.Counter('%.2f/%.2f' % (v['w'], v['drill']) for v in inv))}
    tl = collections.defaultdict(float); tn = collections.Counter(); tw = collections.defaultdict(collections.Counter)
    for t in B['tracks']:
        if F.inside(t['s']) or F.inside(t['e']):
            tl[t['L']] += math.dist(t['s'], t['e']); tn[t['L']] += 1; tw[t['L']]['%.4f' % t['w']] += 1
    D['tracks_in_box'] = {L: {'n': tn[L], 'len': round(tl[L], 2), 'widths': dict(tw[L])} for L in tn}
    # lanes
    for lname, nets in list(lanes_of(ref).items()) + [('%s-addr' % ref, None)]:
        if nets is None:
            nets = sorted({rec['net'] for rec in D['balls'].values() if rec['role'] in ('addr/ctl', 'ck')})
        recs = [(b, D['balls'][b]) for b in D['balls'] if D['balls'][b]['net'] in nets]
        D['lanes'][lname] = {'nets': nets,
                             'exits': [(rec['net'], b, rec['exit']['L'] if rec['exit'] else None, rec['exit']['side'] if rec['exit'] else None,
                                        rec['fan'], rec['in_box_layers']) for b, rec in recs]}
    # pairs at the DRAM
    for pname, (pn_, nn_) in pairs_of(ref).items():
        bp = [b for b, r in D['balls'].items() if r['net'] == pn_]
        bn = [b for b, r in D['balls'].items() if r['net'] == nn_]
        if not bp or not bn:
            continue
        P, N = D['balls'][bp[0]], D['balls'][bn[0]]
        D['pairs'][pname] = {'balls': (bp[0], bn[0]), 'uvP': P['uv'], 'uvN': N['uv']}
    R['drams'][ref] = D


# ------------------------------------------------------------------------------------------------ pair coupling
def seglist(pts):
    out = []
    for (L1, a), (L2, b) in zip(pts, pts[1:]):
        if L1 == L2 and L1 != 'V':
            out.append((L1, a, b))
    return out


def dir_of(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


def couple(Ppts, Npts, Pnet, Nnet, F, step=0.02, reach=0.42, need=0.5):
    """walk P from its pad; at each sample: nearest N segment on the same layer (centre distance), parallel?"""
    Ns = seglist(Npts)
    samples = []
    s = 0.0
    for L, a, b in seglist(Ppts):
        l = math.dist(a, b)
        k = max(1, int(l / step))
        for i in range(k):
            t = (i + 0.5) / k
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            best = None
            for L2, c, d in Ns:
                if L2 != L: continue
                dd, tt = lib.seg_pt_dist(p, c, d)
                if best is None or dd < best[0]:
                    q = (c[0] + (d[0] - c[0]) * tt, c[1] + (d[1] - c[1]) * tt)
                    ang = abs(math.sin(dir_of(a, b) - dir_of(c, d)))
                    best = (dd, q, ang)
            samples.append((s + l * t, L, p, best))
        s += l
    # coupled: same layer N within reach and parallel within ~10 deg, held for `need` mm
    cpt = None
    for i, (si, L, p, best) in enumerate(samples):
        ok = lambda bb: bb is not None and bb[0] <= reach and bb[2] < 0.18
        if ok(best):
            j = i; run = 0.0
            while j < len(samples) and ok(samples[j][3]):
                run = samples[j][0] - si; j += 1
            if run >= need or j == len(samples):
                cpt = i; break
    return samples, cpt


def between(p, q, L, exclude):
    """other copper crossing the line p-q on layer L (tracks) or any via circle on it."""
    hits = set()
    for t in B['tracks']:
        if t['L'] != L or t['net'] in exclude: continue
        a, b = t['s'], t['e']
        if max(a[0], b[0]) < min(p[0], q[0]) - 0.2 or min(a[0], b[0]) > max(p[0], q[0]) + 0.2: continue
        if max(a[1], b[1]) < min(p[1], q[1]) - 0.2 or min(a[1], b[1]) > max(p[1], q[1]) + 0.2: continue
        if lib.seg_inter(p, q, a, b):
            hits.add(t['net'])
    for v in B['vias']:
        if v['net'] in exclude: continue
        dd, t = lib.seg_pt_dist(v['at'], p, q)
        if dd < v['w'] / 2 and 0 < t < 1:
            hits.add('via:' + v['net'])
    return hits


for ref in DRAMS:
    D = R['drams'][ref]; F = lib.Frame(B['pk'][ref])
    for pname, PR in D['pairs'].items():
        bp, bn = PR['balls']
        P, N = D['balls'][bp], D['balls'][bn]
        samples, cpt = couple(P['pts'], N['pts'], P['net'], N['net'], F)
        sP = samples[cpt][0] if cpt is not None else None
        # N's arc length to the point nearest the coupling point
        sN = None
        if cpt is not None:
            q = samples[cpt][3][1]; acc = 0.0
            best = None
            for L, a, b in seglist(N['pts']):
                dd, t = lib.seg_pt_dist(q, a, b)
                if best is None or dd < best[0]: best = (dd, acc + math.dist(a, b) * t)
                acc += math.dist(a, b)
            sN = best[1]
        # what lies between before coupling
        mids = set()
        lim = cpt if cpt is not None else len(samples)
        for i in range(0, lim, 3):
            si, L, p, best = samples[i]
            if best is None: continue
            if best[0] > 2.5: continue
            mids |= between(p, best[1], L, {P['net'], N['net']})
        # pitch statistics inside / outside the box (coupled samples only)
        pin = [b[0] for s_, L, p, b in samples[cpt or 0:] if b and b[0] <= 0.42 and F.inside(p)] if cpt is not None else []
        pout = [b[0] for s_, L, p, b in samples[cpt or 0:] if b and b[0] <= 0.42 and not F.inside(p)] if cpt is not None else []
        wP = sorted({round(t['w'], 4) for t in B['tracks'] if t['net'] == P['net'] and (F.inside(t['s']) or F.inside(t['e']))})
        wPo = collections.Counter(round(t['w'], 4) for t in B['tracks'] if t['net'] == P['net'] and not F.inside(t['s']) and not F.inside(t['e']))
        cp = samples[cpt][2] if cpt is not None else None
        PR.update({'P_exit': P['exit'], 'N_exit': N['exit'], 'P_fan': P['fan'], 'N_fan': N['fan'],
                   'P_first_via': P['first_via'], 'N_first_via': N['first_via'],
                   'P_layers': P['in_box_layers'], 'N_layers': N['in_box_layers'],
                   'couple_at': cp, 'couple_uv': F.to(cp) if cp else None, 'couple_inside_box': F.inside(cp) if cp else None,
                   'unc_P': sP, 'unc_N': sN, 'between': sorted(mids),
                   'pitch_in': statistics.median(pin) if pin else None, 'pitch_out': statistics.median(pout) if pout else None,
                   'w_in': wP, 'w_out': dict(wPo),
                   'exit_gap': math.dist(P['exit']['p'], N['exit']['p']) if P['exit'] and N['exit'] else None})

# ------------------------------------------------------------------------------------------------ order (inversions)
def clockwise(items, centre):
    ang = lambda p: math.atan2(p[0] - centre[0], -(p[1] - centre[1])) % (2 * math.pi)
    key = sorted(items, key=lambda s: (ang(s[1]), s[0]))
    a = [ang(s[1]) for s in key]
    gaps = [((a[(i + 1) % len(a)] - a[i]) % (2 * math.pi), i) for i in range(len(a))]
    cut = max(gaps, key=lambda g: (g[0], -g[1]))[1] + 1
    return key[cut:] + key[:cut]


def inversions(order, pos, wanted):
    rank = {n: i for i, n in enumerate(wanted)}
    inv, tied = 0, []
    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            a, b = order[i], order[j]
            if math.dist(pos[a], pos[b]) < 1e-3:
                tied.append((a, b))
            elif rank[a] > rank[b]:
                inv += 1
    return inv, tied


R['order'] = {}
for ref in DRAMS:
    D = R['drams'][ref]; F = lib.Frame(B['pk'][ref])
    for lname, nets in lanes_of(ref).items():
        socx, dramx, layers_s, layers_d = [], [], {}, {}
        for net in nets:
            G = graph(net)
            sp = [k for k in G.pnode if k[0] == SOC]
            dp = [k for k in G.pnode if k[0] == ref]
            if not sp or not dp: continue
            # SoC end
            pts_s, full, _ = route_s = None, None, None
            src = G.pnode[sp[0]]
            dst = G.pnode[dp[0]]
            nodes = G.path(src, dst)
            if nodes is None:
                leaf = far_leaf(G, src); nodes = G.path(src, leaf)
            ps = lib.path_polyline(nodes)
            xs = soc_exit(ps)
            # DRAM end
            rec = D['balls'][dp[0][1]]
            if xs: socx.append((net, xs[1])); layers_s[net] = xs[0]
            if rec['exit']: dramx.append((net, rec['exit']['p'])); layers_d[net] = rec['exit']['L']
        names = [n for n, _ in socx if n in dict(dramx)]
        socx = [x for x in socx if x[0] in names]; dramx = [x for x in dramx if x[0] in names]
        order = [n for n, _ in clockwise(socx, socF.c)]
        wanted = [n for n, _ in clockwise(dramx, F.c)][::-1]
        inv, tied = inversions(order, dict(socx), wanted)
        R['order'][lname] = {'soc_order': [(SHORT(n), layers_s[n]) for n in order], 'dram_wanted': [(SHORT(n), layers_d[n]) for n in wanted],
                             'inv': inv, 'tied': [(SHORT(a), SHORT(b)) for a, b in tied], 'n': len(order)}

# ------------------------------------------------------------------------------------------------ bus run (full routes)
def box_dist(F, p):
    u, v = F.to(p)
    return math.hypot(max(abs(u) - F.box[0], 0), max(abs(v) - F.box[1], 0))


def soc_dist(p):
    u, v = socF.to(p)
    return math.hypot(max(abs(u) - socF.half, 0), max(abs(v) - socF.half, 0))


def meanders(pl, win=2.0, thr=0.7):
    """regions of the run (points list) where path length over a 2 mm window is > chord / 0.7."""
    s = [0.0]
    for a, b in zip(pl, pl[1:]): s.append(s[-1] + math.dist(a, b))
    hits = []
    j = 0
    for i in range(len(pl)):
        while j < len(pl) - 1 and s[j] - s[i] < win: j += 1
        if s[j] - s[i] >= win and math.dist(pl[i], pl[j]) < thr * (s[j] - s[i]):
            hits.append((i, j))
    return hits, s


R['bus'] = {}
if KIND == 'evb1':
    for ref in DRAMS:
        D = R['drams'][ref]; F = lib.Frame(B['pk'][ref])
        for lname, nets in list(lanes_of(ref).items()) + [('%s-addr' % ref, D['lanes']['%s-addr' % ref]['nets'])]:
            rows = []
            for net in nets:
                G = graph(net)
                dp = [k for k in G.pnode if k[0] == ref]
                sp = [k for k in G.pnode if k[0] == SOC]
                if not dp: continue
                if sp:
                    nodes = G.path(G.pnode[dp[0]], G.pnode[sp[0]])
                else:
                    nodes = None
                if nodes is None:
                    # CK / CKE / CS / ODT: DRAM -> 0R; continue on the SoC-side net
                    others = [k for k in G.pnode if k[0] != ref]
                    nodes = G.path(G.pnode[dp[0]], G.pnode[others[0]]) if others else None
                    if nodes is None: continue
                pts = lib.path_polyline(nodes)
                rn, vias = lib.runs(pts)
                per = collections.defaultdict(float)
                for L, pl in rn: per[L] += lib.plen(pl)
                vinfo = [{'p': v, 'from_dram': round(box_dist(F, v), 2), 'from_soc': round(soc_dist(v), 2),
                          'in_dram_box': F.inside(v), 'in_soc_box': socF.inside(v)} for v in vias]
                mz = []
                for L, pl in rn:
                    hits, s = meanders(pl)
                    if hits:
                        a = pl[hits[0][0]]; b = pl[hits[-1][1]]
                        mz.append({'L': L, 'from_dram': round(box_dist(F, a), 2), 'from_soc': round(soc_dist(a), 2),
                                   'to_from_dram': round(box_dist(F, b), 2), 'p': a, 'q': b})
                # first long straight (>= 1.5 mm) after leaving the DRAM box, by path length from the box
                straight = None; acc = 0.0; started = False
                for L, pl in rn:
                    for a, b in zip(pl, pl[1:]):
                        if not started and not F.inside(b): started = True
                        if started:
                            if math.dist(a, b) >= 1.5:
                                straight = round(acc, 2); break
                            acc += math.dist(a, b)
                    if straight is not None: break
                rows.append({'net': SHORT(net), 'full_net': net, 'len': round(sum(per.values()), 3),
                             'per_layer': {k: round(v, 3) for k, v in per.items()}, 'vias': vinfo,
                             'layers': [L for L, _ in rn], 'meander': mz, 'straight_after': straight,
                             'to': nodes[-1][1] if nodes[-1][0] == 'P' else None})
            R['bus'][lname] = rows
    # spacing inside the bundle: for every lane net, samples outside both boxes (>= 0.5 mm) on its layer runs
    lane_of = {}
    for ref in DRAMS:
        for lname, nets in lanes_of(ref).items():
            for n in nets: lane_of[n] = lname
    alltr = collections.defaultdict(list)
    for t in B['tracks']:
        alltr[t['L']].append(t)
    R['spacing'] = {}
    for ref in DRAMS:
        F = lib.Frame(B['pk'][ref])
        for lname, nets in lanes_of(ref).items():
            same, anyn, widths = [], [], collections.Counter()
            for net in nets:
                for t in B['tracks']:
                    if t['net'] != net or t['L'] not in ('L1', 'L4', 'L6'): continue
                    a, b = t['s'], t['e']; l = math.dist(a, b)
                    if l < 0.3: continue
                    for k in range(int(l / 0.25)):
                        p = (a[0] + (b[0] - a[0]) * (k + 0.5) / int(l / 0.25), a[1] + (b[1] - a[1]) * (k + 0.5) / int(l / 0.25))
                        if box_dist(F, p) < 0.5 or soc_dist(p) < 0.5: continue
                        widths[round(t['w'], 4)] += 1
                        bs, ba = 9.0, 9.0
                        for u in alltr[t['L']]:
                            if u['net'] == net: continue
                            dd, _ = lib.seg_pt_dist(p, u['s'], u['e'])
                            dd -= (u['w'] + t['w']) / 2       # edge to edge
                            if dd < ba: ba = dd
                            if u['net'] in nets and dd < bs: bs = dd
                        same.append((bs, t['w'])); anyn.append((ba, t['w']))
            def q(xs):
                xs = sorted(x for x, _ in xs if x < 9)
                if not xs: return None
                return {'min': round(xs[0], 3), 'p10': round(xs[len(xs) // 10], 3), 'median': round(xs[len(xs) // 2], 3), 'n': len(xs)}
            R['spacing'][lname] = {'same_lane_e2e': q(same), 'any_e2e': q(anyn), 'widths': dict(widths)}
    # address topology: branch point between the two DRAMs
    R['tee'] = []
    addr = sorted(set(R['drams'][DRAMS[0]]['lanes']['%s-addr' % DRAMS[0]]['nets']))
    for net in addr:
        G = graph(net)
        sp = [k for k in G.pnode if k[0] == SOC]
        d0 = [k for k in G.pnode if k[0] == DRAMS[0]]; d1 = [k for k in G.pnode if k[0] == DRAMS[1]]
        if not (sp and d0 and d1):
            R['tee'].append({'net': SHORT(net), 'note': 'per-DRAM net (0R branch)'}); continue
        a = G.path(G.pnode[sp[0]], G.pnode[d0[0]]); b = G.path(G.pnode[sp[0]], G.pnode[d1[0]])
        if not a or not b:
            R['tee'].append({'net': SHORT(net), 'note': 'not connected'}); continue
        k = 0
        while k < min(len(a), len(b)) and a[k] == b[k]: k += 1
        bp = a[k - 1]
        def L_of(nodes):
            pl = lib.path_polyline(nodes); return sum(math.dist(p, q) for (_, p), (_, q) in zip(pl, pl[1:]))
        tr = L_of(a[:k]); b0 = L_of(a[k - 1:]); b1 = L_of(b[k - 1:])
        R['tee'].append({'net': SHORT(net), 'branch_at': bp[1:] if bp[0] != 'P' else bp, 'branch_kind': bp[0],
                         'trunk': round(tr, 2), 'br_' + DRAMS[0]: round(b0, 2), 'br_' + DRAMS[1]: round(b1, 2),
                         'vias_trunk': sum(1 for n in a[:k] if n[0] == 'V'),
                         'vias_b0': sum(1 for n in a[k - 1:] if n[0] == 'V'), 'vias_b1': sum(1 for n in b[k - 1:] if n[0] == 'V')})

# drop heavy polylines from balls except signal ones (kept for plotting)
json.dump(R, open(OUT, 'w'), default=lambda o: list(o) if isinstance(o, (set, tuple)) else str(o))
print('ok', OUT)
