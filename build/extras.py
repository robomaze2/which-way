"""Slow-changing extras: typical busyness, places, borough outlines. python extras.py <raw_dir> <out>"""
import json,sys,math,collections
R=sys.argv[1];J=lambda f:json.load(open(f'{R}/{f}'));r5=lambda v:round(v,5)
h=collections.defaultdict(lambda:[[0]*24 for _ in range(3)])
for f,k,w in(('a',0,.5),('b',0,.5),('s',1,1),('u',2,1)):
    for x in J(f'ride_{f}.json'):
        if x['station_complex_id'].isdigit(): h[int(x['station_complex_id'])][k][int(x['transit_timestamp'][11:13])]+=float(x['r'])*w
BZ={c:[''.join(str(min(9,round(9*v/max(max(map(max,d)),1)))) for v in y) for y in d]+[round(max(map(max,d)))] for c,d in h.items()}
def inside(la,lo,polys):
    n=False
    for g in polys:
        for (x1,y1),(x2,y2) in zip(g,g[1:]):
            if (y1>la)!=(y2>la) and lo<(x2-x1)*(la-y1)/(y2-y1)+x1: n=not n
    return n
rings=[r for f in J('boro.json')['features'] for p in f['geometry']['coordinates'] for r in p[:1]]
def dp(p,t):
    if len(p)<3: return p
    a,b=p[0],p[-1];ax,ay=a[0]*84390,a[1]*111050;dx,dy=b[0]*84390-ax,b[1]*111050-ay;l=math.hypot(dx,dy);m,k=0,0
    for i in range(1,len(p)-1):
        x,y=p[i][0]*84390-ax,p[i][1]*111050-ay;d=abs(x*dy-y*dx)/l if l>1 else math.hypot(x,y)
        if d>m:m,k=d,i
    return dp(p[:k+1],t)[:-1]+dp(p[k:],t) if m>t else [a,b]
sys.setrecursionlimit(20000);LD=[]
for r in rings:
    ar=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:])))/2*84390*111050
    if ar>90000:
        m=len(r)//2;s=dp(r[:m+1],38)[:-1]+dp(r[m:],38);LD.append([c for q in s for c in(round(q[1],4),round(q[0],4))])
PL={}
for f,rank in(('pl1.json',2),('pl2.json',1),('pl6.json',0)):
    for x in J(f)['elements']:
        c=x.get('center',x);t=x['tags'];la,lo=c['lat'],c['lon']
        if inside(la,lo,rings): PL.setdefault((t['name'],round(la,2)),[t['name'],t.get('tourism') or t.get('leisure') or t.get('amenity') or t.get('shop') or 'place',r5(la),r5(lo),rank])
json.dump(dict(BZ=BZ,LD=LD,PL=list(PL.values())),open(sys.argv[2],'w'),separators=(',',':'),ensure_ascii=False)
import os;print(len(BZ),'busy',len(LD),'land',sum(map(len,LD))//2,'pts',len(PL),'places',os.path.getsize(sys.argv[2]))
