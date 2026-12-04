import json, collections, sys, math
sys.path.insert(0, "scripts")
from graph import Board, EDGE
for b in ("lp4x", "evb1", "ours"):
    d = json.load(open("data/%s_n.json" % b, encoding="utf-8"))
    a = json.load(open("data/%s_a.json" % b))
    B = Board(d)
    for net in ("GND", "VDD_CPU", "VDD_LOGIC", "VCC_DDR", "VDD_GPU", "VDD_NPU"):
        balls = [n for n, x in a["balls"].items() if x["our_net"] == net]
        start = [B.ball_node[n] for n in balls if n in B.ball_node]
        # L1-only components (through pads and L1 tracks; a via counts as an L1 node but its other layers are not used)
        comp = {}
        cid = 0
        out_comp = set()
        for s in start:
            if s in comp:
                continue
            cid += 1
            st = [s]; comp[s] = cid
            while st:
                u = st.pop()
                for v, w, info in B.adj[u]:
                    if v in comp:
                        continue
                    if B.nodes[u][0] == "via":
                        if info[1] != "L1":
                            continue
                    if info[0] in ("trk", "join") and info[1] != "L1":
                        continue
                    comp[v] = cid; st.append(v)
                    p = B.nodes[v][2:4]
                    if max(abs(p[0]), abs(p[1])) > EDGE + 0.6:
                        out_comp.add(cid)
        sizes = collections.Counter(comp[s] for s in start)
        big = max(sizes.values())
        print("%-5s %-9s balls %3d: L1 islands %3d, largest has %3d balls; islands reaching >0.6 mm outside the field on L1: %d (balls in them %d)" % (
            b, net, len(balls), len(sizes), big, len(out_comp), sum(v for k, v in sizes.items() if k in out_comp)))
