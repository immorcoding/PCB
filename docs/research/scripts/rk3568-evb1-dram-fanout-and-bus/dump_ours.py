import pcbnew, json, sys
b = pcbnew.LoadBoard(sys.argv[1])
mm = pcbnew.ToMM
out = {'layers': [], 'packages': [], 'vias': [], 'tracks': [], 'arcs': 0}
lname = lambda l: b.GetLayerName(l)
for fp in b.GetFootprints():
    ref = fp.GetReference()
    pads = []
    for p in fp.Pads():
        pos = p.GetPosition(); sz = p.GetSize()
        pads.append({'n': p.GetNumber(), 'at': [mm(pos.x), mm(pos.y)], 'net': p.GetNetname(),
                     'size': [mm(sz.x), mm(sz.y)]})
    pos = fp.GetPosition()
    out['packages'].append({'ref': ref, 'value': fp.GetValue(), 'at': [mm(pos.x), mm(pos.y)],
                            'rot': fp.GetOrientationDegrees(), 'layer': lname(fp.GetLayer()), 'pads': pads})
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        out['vias'].append({'at': [mm(p.x), mm(p.y)], 'net': t.GetNetname(), 'w': mm(t.GetWidth(pcbnew.F_Cu)) if hasattr(t,'GetWidth') else None,
                            'drill': mm(t.GetDrillValue()), 'layers': [lname(t.TopLayer()), lname(t.BottomLayer())]})
    elif t.GetClass() == 'PCB_ARC':
        out['arcs'] += 1
    else:
        s = t.GetStart(); e = t.GetEnd()
        out['tracks'].append({'s': [mm(s.x), mm(s.y)], 'e': [mm(e.x), mm(e.y)], 'w': mm(t.GetWidth()),
                              'layer': lname(t.GetLayer()), 'net': t.GetNetname()})
ls = b.GetEnabledLayers().CuStack()
out['layers'] = [lname(l) for l in ls]
json.dump(out, open(sys.argv[2], 'w'))
print(len(out['packages']), len(out['vias']), len(out['tracks']), out['arcs'], out['layers'])
