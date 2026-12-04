"""Side-by-side pictures. python -I plot.py <evb1.json> <ours.json> <evb1_res.json> <ours_res.json> <pics dir> <scripts dir>"""
import sys
sys.path.insert(0, sys.argv[6])
import json, math, re, os, collections
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
from matplotlib.collections import LineCollection
import lib

EB = lib.load(sys.argv[1]); OB = lib.load(sys.argv[2])
ER = json.load(open(sys.argv[3])); OR = json.load(open(sys.argv[4]))
PIC = sys.argv[5]

LCOL = {'L1': '#d62728', 'L4': '#2ca02c', 'L6': '#1f77b4', 'L3': '#9467bd'}


def lane_key(board, net):
    """colour class of a net."""
    if board == 'evb1':
        if re.search(r'DQS[LU]', net): return 'pair'
        if re.search(r'CLK[PN]', net): return 'ck'
        if re.search(r'DQL|DML', net): return 'low'
        if re.search(r'DQU|DMU', net): return 'up'
    else:
        if re.search(r'DQS\d', net): return 'pair'
        if re.search(r'CK_[PN]', net): return 'ck'
        m = re.search(r'DDR_(?:DQ|DM)(\d+)', net)
        if m:
            k = int(m.group(1))
            k = k // 8 if 'DQ' in m.group(0) else k
            return 'low' if k in (0, 2) else 'up'
    if net == 'GND': return 'gnd'
    if re.search(r'VCC|VDD', net): return 'pwr'
    if re.search(r'DDR', net): return 'addr'
    return 'other'

KCOL = {'low': '#e377c2', 'up': '#17becf', 'pair': '#ff7f0e', 'ck': '#8c564b', 'addr': '#2ca02c',
        'gnd': '#7f7f7f', 'pwr': '#bcbd22', 'other': '#c7c7c7'}


def short(net):
    return net.replace('DDR4_', '').replace('DDR_', '').replace('_A', '').replace('_B', '')


def draw_dram(ax, B, ref, kind, layer, win, title, R, label_balls=True):
    pkg = B['pk'][ref]; F = lib.Frame(pkg)
    ax.set_xlim(win[0], win[1]); ax.set_ylim(win[3], win[2]); ax.set_aspect('equal')
    fig = ax.figure
    bbox = ax.get_window_extent().transformed(fig.dpi_scale_trans.inverted())
    ppm = bbox.width * 72 / (win[1] - win[0])
    # boxes
    ax.add_patch(Rectangle((-F.box[0], -F.box[1]), 2 * F.box[0], 2 * F.box[1], fill=False, ls='--', lw=0.8, ec='k'))
    ax.add_patch(Rectangle((-F.half[0] - 0.4, -F.half[1] - 0.4), 2 * F.half[0] + 0.8, 2 * F.half[1] + 0.8, fill=False, ls=':', lw=0.6, ec='#555'))
    # tracks on this layer
    segs, cols, lws = [], [], []
    for t in B['tracks']:
        if t['L'] != layer: continue
        a, b = F.to(t['s']), F.to(t['e'])
        if not (win[0] - 1 < a[0] < win[1] + 1 and win[2] - 1 < a[1] < win[3] + 1) and not (win[0] - 1 < b[0] < win[1] + 1 and win[2] - 1 < b[1] < win[3] + 1):
            continue
        k = lane_key(kind, t['net'])
        segs.append([a, b]); cols.append(KCOL[k]); lws.append(max(t['w'] * ppm, 0.3))
    ax.add_collection(LineCollection(segs, colors=cols, linewidths=lws, capstyle='round', zorder=2))
    # pads (only L1 meaningful; drawn faint on other layers)
    for pd in pkg['pads']:
        u, v = F.to(pd['at'])
        k = lane_key(kind, pd['net'])
        ax.add_patch(Circle((u, v), pd['size'][0] / 2, fc=KCOL[k] if layer == 'L1' else 'none', ec='k', lw=0.3,
                            alpha=1.0 if layer == 'L1' else 0.35, zorder=3))
        if label_balls and k in ('low', 'up', 'pair', 'ck'):
            ax.text(u, v - 0.27, '%s\n%s' % (pd['n'], short(pd['net'])), fontsize=3.2, ha='center', va='bottom', zorder=6, clip_on=True)
    # vias
    for v in B['vias']:
        u, w = F.to(v['at'])
        if not (win[0] < u < win[1] and win[2] < w < win[3]): continue
        k = lane_key(kind, v['net'])
        ax.add_patch(Circle((u, w), v['w'] / 2, fc=KCOL[k], ec='k', lw=0.3, zorder=4))
        ax.add_patch(Circle((u, w), v['drill'] / 2, fc='white', ec='none', zorder=5))
    # SoC arrow
    su, sv = F.to(B['pk'][R['soc']['ref']]['at'])
    l = math.hypot(su, sv)
    ax.annotate('', xy=(su / l * 4.5, sv / l * 4.5), xytext=(0, 0), arrowprops=dict(arrowstyle='->', lw=1.5, color='k'), zorder=7)
    ax.text(su / l * 4.8, sv / l * 4.8, 'SoC', fontsize=7, ha='center', zorder=7)
    D = R['drams'][ref]
    for s, (x, y) in {'A': (0, -F.box[1] - 0.3), 'T': (0, F.box[1] + 0.6), 'C1': (-F.box[0] - 0.2, 0), 'C9': (F.box[0] + 0.2, 0)}.items():
        ax.text(x, y, '%s (%s)' % (s, D['compass'][s]), fontsize=6, ha='right' if s == 'C1' else 'left' if s == 'C9' else 'center',
                color='#333', rotation=90 if s in ('C1', 'C9') else 0, va='center')
    ax.set_title(title, fontsize=8)
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.2, alpha=0.4)


def legend(fig):
    from matplotlib.lines import Line2D
    h = [Line2D([0], [0], color=KCOL[k], lw=3, label=n) for k, n in
         [('low', 'lower byte (rows E-J)'), ('up', 'upper byte (rows A-D)'), ('pair', 'DQS pairs'), ('ck', 'CK pair'),
          ('addr', 'addr / ctl'), ('gnd', 'GND'), ('pwr', 'supply')]]
    fig.legend(handles=h, loc='lower center', ncol=7, fontsize=7, frameon=False)


# ---------------------------------------------------------------- fig 1: per layer, official left, ours right
WIN = (-9.5, 9.5, -12.5, 12.5)
for (er, orf) in [('U3300', 'U2'), ('U3301', 'U3')]:
    for layer in ('L1', 'L4', 'L6'):
        fig, axs = plt.subplots(1, 2, figsize=(11, 8))
        draw_dram(axs[0], EB, er, 'evb1', layer, WIN, 'EVB1 %s (DDR4), layer %s  -- A1 top-left, u = column 1->9, v = row A->T' % (er, layer), ER)
        draw_dram(axs[1], OB, orf, 'ours', layer, WIN, 'ours %s (DDR3), layer %s  -- same frame and scale' % (orf, layer), OR)
        legend(fig)
        fig.tight_layout(rect=(0, 0.04, 1, 1))
        fig.savefig(os.path.join(PIC, 'dram_%s_vs_%s_%s.png' % (er, orf, layer)), dpi=220)
        plt.close(fig)

# ---------------------------------------------------------------- fig 2: pair close-ups (all layers, pair highlighted)
def draw_pair(ax, B, ref, kind, R, pname, half):
    pkg = B['pk'][ref]; F = lib.Frame(pkg)
    P = R['drams'][ref]['pairs'][pname]
    bp, bn = P['balls']
    pads = {pd['n']: pd for pd in pkg['pads']}
    pu = F.to(pads[bp]['at']); nu = F.to(pads[bn]['at'])
    pts = [pu, nu]
    for e in ('P_exit', 'N_exit'):
        if P[e]: pts.append(P[e]['uv'])
    cx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2; cy = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
    win = (cx - half, cx + half, cy - half, cy + half)
    ax.set_xlim(win[0], win[1]); ax.set_ylim(win[3], win[2]); ax.set_aspect('equal')
    bbox = ax.get_window_extent().transformed(ax.figure.dpi_scale_trans.inverted())
    ppm = bbox.width * 72 / (win[1] - win[0])
    ax.add_patch(Rectangle((-F.box[0], -F.box[1]), 2 * F.box[0], 2 * F.box[1], fill=False, ls='--', lw=0.8, ec='k'))
    pn = {pads[bp]['net'], pads[bn]['net']}
    for L in ('L6', 'L4', 'L1'):
        segs, cols, lws = [], [], []
        for t in B['tracks']:
            if t['L'] != L: continue
            a, b = F.to(t['s']), F.to(t['e'])
            if not any(win[0] - 2 < q[0] < win[1] + 2 and win[2] - 2 < q[1] < win[3] + 2 for q in (a, b)): continue
            mine = t['net'] in pn
            segs.append([a, b]); cols.append(LCOL[L] if mine else matplotlib.colors.to_rgba(LCOL[L], 0.22))
            lws.append(max(t['w'] * ppm, 0.3))
        ax.add_collection(LineCollection(segs, colors=cols, linewidths=lws, capstyle='round', zorder=2 if L != 'L1' else 3))
    for pd in pkg['pads']:
        u, v = F.to(pd['at'])
        if not (win[0] - 1 < u < win[1] + 1 and win[2] - 1 < v < win[3] + 1): continue
        mine = pd['net'] in pn
        ax.add_patch(Circle((u, v), pd['size'][0] / 2, fc='#ffd27f' if mine else '#eeeeee', ec='k', lw=0.4, zorder=4))
        ax.text(u, v, '%s\n%s' % (pd['n'], short(pd['net'])[:7]), fontsize=3.6, ha='center', va='center', zorder=6, clip_on=True)
    for v in B['vias']:
        u, w = F.to(v['at'])
        if not (win[0] - 1 < u < win[1] + 1 and win[2] - 1 < w < win[3] + 1): continue
        mine = v['net'] in pn
        ax.add_patch(Circle((u, w), v['w'] / 2, fc='#ffa500' if mine else '#bbbbbb', ec='k', lw=0.3, zorder=5))
        ax.add_patch(Circle((u, w), v['drill'] / 2, fc='white', ec='none', zorder=5))
    if P['couple_uv']:
        ax.plot(*P['couple_uv'], marker='x', color='k', ms=6, zorder=7)
    for e in ('P_exit', 'N_exit'):
        if P[e]: ax.plot(*P[e]['uv'], marker='o', mfc='none', mec='k', ms=5, zorder=7)
    unc = 'coupled at x: unc. P %.2f / N %.2f mm' % (P['unc_P'], P['unc_N']) if P['unc_P'] is not None else 'not coupled before the track end'
    ax.set_title('%s %s %s/%s -- %s; ends %.2f mm apart%s' % (ref, pname, bp, bn, unc, P['exit_gap'] or -1,
                 ('; between: ' + ', '.join(short(x) for x in P['between'] if not x.startswith('via:GND') and not x.startswith('via:VCC'))) if P['between'] else ''), fontsize=6)
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.2, alpha=0.4)

rows = [('U3300', 'DQSL', 'U2', 'DQS0'), ('U3300', 'DQSU', 'U2', 'DQS1'), ('U3300', 'CK', 'U2', 'CK'),
        ('U3301', 'DQSL', 'U3', 'DQS2'), ('U3301', 'DQSU', 'U3', 'DQS3'), ('U3301', 'CK', 'U3', 'CK')]
for part in (0, 1):
    fig, axs = plt.subplots(3, 2, figsize=(10, 15))
    for i, (er, ep, orf, op) in enumerate(rows[part * 3:(part + 1) * 3]):
        draw_pair(axs[i][0], EB, er, 'evb1', ER, ep, 3.6)
        draw_pair(axs[i][1], OB, orf, 'ours', OR, op, 3.6)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([0], [0], color=LCOL[L], lw=3, label=L) for L in ('L1', 'L4', 'L6')] +
               [Line2D([0], [0], marker='x', color='k', lw=0, label='coupling starts'), Line2D([0], [0], marker='o', mfc='none', mec='k', lw=0, label='crossing of the 10 x 16 box')],
               loc='lower center', ncol=5, fontsize=8, frameon=False)
    fig.suptitle('Differential pairs at the DRAM: EVB1 (left) vs ours (right); same frame (A1 top-left), same scale; pair bright, other copper faint', fontsize=9)
    fig.tight_layout(rect=(0, 0.02, 1, 0.98))
    fig.savefig(os.path.join(PIC, 'pairs_%s_vs_%s.png' % (('U3300', 'U2'), ('U3301', 'U3'))[part]), dpi=220)
    plt.close(fig)

# ---------------------------------------------------------------- fig 3: EVB1 bus run in the SoC frame, per layer
def soc_view(ax, B, kind, R, layer, win, title, nets_only=True, tee=None):
    S = B['pk'][R['soc']['ref']]; SF = lib.SocFrame(S)
    ax.set_xlim(win[0], win[1]); ax.set_ylim(win[3], win[2]); ax.set_aspect('equal')
    bbox = ax.get_window_extent().transformed(ax.figure.dpi_scale_trans.inverted())
    ppm = bbox.width * 72 / (win[1] - win[0])
    ax.add_patch(Rectangle((-9.5, -9.5), 19, 19, fill=False, lw=0.8, ec='k'))
    ax.add_patch(Rectangle((-10.5, -10.5), 21, 21, fill=False, lw=0.6, ls='--', ec='k'))
    for ref in R['drams']:
        F = lib.Frame(B['pk'][ref])
        corners = [F.back((su * F.box[0], sv * F.box[1])) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ax.add_patch(Polygon([SF.to(c) for c in corners], closed=True, fill=False, ls='--', lw=0.6, ec='k'))
        corners = [F.back((su * 4.0, sv * 7.0)) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ax.add_patch(Polygon([SF.to(c) for c in corners], closed=True, fill=False, lw=0.8, ec='k'))
        a = SF.to(F.back((0, -6.0))); t = SF.to(F.back((0, 6.0)))
        ax.annotate('', xy=a, xytext=t, arrowprops=dict(arrowstyle='->', lw=0.8, color='#444'))
        ax.text(*SF.to(F.back((0, -7.0))), 'row A', fontsize=5, ha='center')
        ax.text(*SF.to(F.back((0, 9.0))), ref, fontsize=7, ha='center')
    segs, cols, lws = [], [], []
    for t in B['tracks']:
        if t['L'] != layer: continue
        k = lane_key(kind, t['net'])
        if nets_only and k in ('gnd', 'pwr', 'other'): continue
        a, b = SF.to(t['s']), SF.to(t['e'])
        if not any(win[0] - 1 < q[0] < win[1] + 1 and win[2] - 1 < q[1] < win[3] + 1 for q in (a, b)): continue
        segs.append([a, b]); cols.append(KCOL[k]); lws.append(max(t['w'] * ppm, 0.25))
    ax.add_collection(LineCollection(segs, colors=cols, linewidths=lws, capstyle='round', zorder=2))
    for v in B['vias']:
        k = lane_key(kind, v['net'])
        if k in ('gnd', 'pwr', 'other'): continue
        u, w = SF.to(v['at'])
        if not (win[0] < u < win[1] and win[2] < w < win[3]): continue
        ax.add_patch(Circle((u, w), v['w'] / 2, fc=KCOL[k], ec='k', lw=0.2, zorder=4))
    if tee:
        for p in tee:
            ax.plot(*SF.to(p), marker='+', color='k', ms=5, mew=0.8, zorder=6)
    ax.set_title(title, fontsize=8); ax.tick_params(labelsize=5); ax.grid(True, lw=0.2, alpha=0.4)


tee = [t['branch_at'] for t in ER['tee'] if 'branch_at' in t and isinstance(t['branch_at'], list) and len(t['branch_at']) == 2]
for r in ['R3302', 'R3303']:
    tee.append(EB['pk'][r]['at'])
WINS = (-33, 12, -33, 12)
fig, axs = plt.subplots(1, 3, figsize=(18, 6.6))
for ax, L in zip(axs, ('L1', 'L4', 'L6')):
    soc_view(ax, EB, 'evb1', ER, L, WINS, 'EVB1 DDR nets on %s, drawn in the SoC package frame (SoC unrotated, A1 corner top-left); + = T points' % L, tee=tee)
legend(fig)
fig.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig(os.path.join(PIC, 'evb1_bus_soc_frame.png'), dpi=220)
plt.close(fig)

# ---------------------------------------------------------------- fig 4: placement, both in the SoC frame (all layers)
fig, axs = plt.subplots(1, 2, figsize=(14, 7))
for ax, B, kind, R, title, tp in [(axs[0], EB, 'evb1', ER, 'EVB1 (DDR4, T): SoC frame, DDR nets all layers', tee),
                                 (axs[1], OB, 'ours', OR, 'ours (DDR3, T): SoC frame, fan-out stubs all layers; + = tee band centre (#59)', None)]:
    S = B['pk'][R['soc']['ref']]; SF = lib.SocFrame(S)
    for L in ('L6', 'L4', 'L1'):
        soc_view(ax, B, kind, R, L, WINS, title, tee=tp)
    if kind == 'ours':
        ax.plot(-17.79, -21.16, marker='+', color='k', ms=9, mew=1.2)
legend(fig)
fig.tight_layout(rect=(0, 0.05, 1, 1))
fig.savefig(os.path.join(PIC, 'placement_soc_frame.png'), dpi=200)
plt.close(fig)
print('pictures in', PIC)
