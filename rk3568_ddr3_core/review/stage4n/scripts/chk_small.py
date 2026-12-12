# stage 4n: the corrected per-net method of stage4l counts.md (without the VDD_GPU / VDD_NPU / VDD_CPU_COM feedback lines)
import json, sys, importlib.util, os
sys.argv=[sys.argv[0]]
base=r"C:/Users/22137/.claude/jobs/bf26d5cb/tmp"
def load(p): return json.load(open(p,encoding="utf-8"))
E=9.1
def clip(s,e):
    # Liang-Barsky to square ±E
    x0,y0=s; x1,y1=e; dx,dy=x1-x0,y1-y0; t0,t1=0.0,1.0
    for p,q in ((-dx,x0+E),(dx,E-x0),(-dy,y0+E),(dy,E-y0)):
        if p==0:
            if q<0: return 0.0
        else:
            t=q/p
            if p<0: t0=max(t0,t)
            else: t1=min(t1,t)
    return max(0,t1-t0)*(dx*dx+dy*dy)**.5
for name,p in (("C",base+"/s4m/data/verC_n.json"),("E",base+"/stage4n/data/verE_n.json"),("EVB1",base+"/cmp_final/data/evb1_n.json"),("LP4X",base+"/cmp_final/data/lp4x_n.json")):
    d=load(p)
    if name=="C": print("keys",list(d.keys()), "track sample", d["tracks"][0])
    from collections import Counter,defaultdict
    nb=Counter(b["net"] for b in d["balls"].values())
    per=defaultdict(lambda:[0,0])
    for t in d["tracks"]:
        if t.get("layer") in ("L1","F.Cu"): continue
        L=clip(t["s"],t["e"])
        if L<=0: continue
        per[t["net"]][0]+=L
        if t["w"]>=0.199: per[t["net"]][1]+=L
    rows=[(n,nb[n],per[n][0],per[n][1]) for n in nb if n and n!="GND" and n in per and nb[n]<=6 and n not in ("VDD_GPU","VDD_NPU","VDD_CPU_COM") and any(k in n.upper() for k in ("VCC","VDD","AVDD","AVCC","VREF","0V9","1V8","3V3","VP"))]
    tot=sum(r[2] for r in rows); ge=sum(r[3] for r in rows)
    print(name,"nets",len(rows),"balls",sum(r[1] for r in rows),"len %.1f share %.1f%%"%(tot,ge/tot*100))
    if True:
        for r in sorted(rows,key=lambda r:-r[2]): print("   %-28s balls %d len %5.1f ge02 %3.0f%%"%(r[0],r[1],r[2],r[3]/r[2]*100 if r[2] else 0))
