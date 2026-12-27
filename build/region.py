"""NJ Transit rail, NYC local buses, playgrounds, wider land outline.
python region.py <raw_dir> <out region.json> <out bus.json>
raw_dir needs njt/ and bus/<borough>/ (unzipped GTFS) and pg.json"""
import csv,json,math,re,sys,collections,datetime,os
R,O1,O2=sys.argv[1:4];r5=lambda v:round(float(v),5)
rd=lambda p:csv.DictReader(open(p,encoding='utf-8-sig'))
sec=lambda x:sum(int(a)*b for a,b in zip(x.strip().split(':'),(3600,60,1)))
# ---------- NJ Transit rail
N=f'{R}/njt/';rail={x['route_id']:x for x in rd(N+'routes.txt') if x['route_type']=='2'}
NM={'PRINCETON JCT.':'Princeton Junction','NEW YORK PENN STATION':'New York Penn Station','SECAUCUS LOWER LEVEL':'Secaucus Junction','SECAUCUS UPPER LEVEL':'Secaucus Junction','30TH ST. PHL.':'Philadelphia 30th St','TRENTON TRANSIT CENTER':'Trenton','NEWARK PENN STATION':'Newark Penn Station'}
def nice(n):
    n=n.strip()
    if n.startswith('NEWARK AIRPORT'): return 'Newark Airport'
    return NM.get(n) or re.sub(r"\b([A-Z])([A-Z']+)",lambda m:m[1]+m[2].lower(),n).replace(' Station','')
LN={'NEC':'Northeast Corridor','NJCL':'North Jersey Coast','NJCLL':'North Jersey Coast'}
# step-free only where NJ Transit's own pages name the station as accessible or list its elevators
OK={'Princeton Junction','Trenton','Hamilton','Edison','New Brunswick','Metropark','Newark Penn Station','Secaucus Junction','New York Penn Station','Linden','Elizabeth','North Elizabeth','Newark Airport'}
trips={t['trip_id']:t for t in rd(N+'trips.txt') if t['route_id'] in rail}
st=collections.defaultdict(list)
for x in rd(N+'stop_times.txt'):
    if x['trip_id'] in trips: st[x['trip_id']].append((int(x['stop_sequence']),x['stop_id'],sec(x['arrival_time']),sec(x['departure_time']),x['pickup_type'],x['drop_off_type']))
stop={x['stop_id']:x for x in rd(N+'stops.txt')};used={s[1] for v in st.values() for s in v}
KC=json.load(open(sys.path[0]+'/njt_codes.json'))
S=[];ix={}
for k in sorted(used,key=int):
    n=nice(stop[k]['stop_name']);ix[k]=len(S);c=9999 if n=='Secaucus Junction' else 9000+int(k) if int(k)<900 else 100000+int(k)
    if n.startswith('New York Penn'): c=9105
    S.append(dict(i='~'+k,k=KC.get(n,''),n=n,b='NJ',c=c,la=r5(stop[k]['stop_lat']),lo=r5(stop[k]['stop_lon']),N='',S='',t='',l='NJ Transit',r=[],a=int(n in OK),x=3*int(n in OK)))
NYP=(40.750046,-73.992358);far=lambda k:math.hypot(float(stop[k]['stop_lat'])-NYP[0],float(stop[k]['stop_lon'])-NYP[1])
seq={};pat=collections.defaultdict(lambda:collections.defaultdict(list));rs=sorted({t['route_id'] for t in trips.values()},key=int);sv=sorted({t['service_id'] for t in trips.values()},key=int)
for t,v in st.items():
    v.sort();m=trips[t];D='N' if far(v[-1][1])<far(v[0][1]) else 'S';ids=tuple(ix[x[1]] for x in v)
    for i in ids:
        rid='~'+rail[m['route_id']]['route_short_name']
        if rid not in S[i]['r']: S[i]['r'].append(rid)
    q=seq.setdefault((rs.index(m['route_id']),D,nice(m['trip_headsign']).split(' -')[0],ids),len(seq));run=[];p=v[0][3]
    for x in v[1:]: run.append(str(round((x[2]-p)/10)));p=x[2]
    pat[q,' '.join(run)][sv.index(m['service_id'])].append(round(v[0][3]/10))
P=[]
for (q,run),d in pat.items(): P.append([q,run,[[s,ts[0]]+[b-a for a,b in zip(ts,ts[1:])] for s,ts in ((s,sorted(t)) for s,t in d.items())]])
dates=collections.defaultdict(list)
for x in rd(N+'calendar_dates.txt'):
    if x['exception_type']=='1': dates[x['service_id']].append(x['date'])
NJ=dict(S=S,R=[['~'+rail[r]['route_short_name'],'NJT',rail[r]['route_color'] or '1B4F9C','FFFFFF',LN.get(rail[r]['route_short_name'],rail[r]['route_long_name'])] for r in rs],Q=[[k[0],k[1],k[2],list(k[3])] for k in seq],P=P,cal=[['0000000','0','0',dates[s],[]] for s in sv],end=max(d for v in dates.values() for d in v))
# ---------- wider land for the journey map
L2=[]
tp=json.load(open(f'{R}/counties.json'));sc,tl=tp['transform']['scale'],tp['transform']['translate'];arc=[]
for a in tp['arcs']:
    x=y=0;o=[]
    for dx,dy in a: x+=dx;y+=dy;o.append((x*sc[0]+tl[0],y*sc[1]+tl[1]))
    arc.append(o)
want=lambda f:f[:2]=='34' or f in('36119','36059','36087','36071','36103','42017','42101','42045','09001','09190')
for g in tp['objects']['counties']['geometries']:
    if not want(str(g['id'])): continue
    for poly in (g['arcs'] if g['type']=='MultiPolygon' else [g['arcs']]):
        r=[]
        for k in poly[0]: s=arc[k] if k>=0 else arc[~k][::-1];r+=s[1:] if r else s
        if len(r)>5: L2.append([c for q in r for c in(round(q[1],3),round(q[0],3))])
# ---------- playgrounds
PG=[[x['Name'],r5(x['lat']),r5(x['lon']),int(x.get('Accessible')=='Yes'),int(x.get('ada_accessible_public_restroom')=='Accessible'),int(str(x.get('pu_swing_frame_count') or 0)>'0')] for x in json.load(open(f'{R}/pg.json')) if x.get('lat') and x.get('lon')]
json.dump(dict(NJ=NJ,L2=L2,PG=PG),open(O1,'w'),separators=(',',':'),ensure_ascii=False)
print('NJ stations',len(S),'patterns',len(P),'to',NJ['end'],'| land',len(L2),'| playgrounds',len(PG),'|',os.path.getsize(O1))
# ---------- local buses: stop patterns and trips per hour
BS={};BL=[];BP=[];today=datetime.date.today()
for b in ('m','b','q','bx','si','busco'):
    B=f'{R}/bus/{b}/';rt={x['route_id']:x for x in rd(B+'routes.txt')};cal=collections.defaultdict(set)
    for off in range(-14,22):
        d=today+datetime.timedelta(off);k=d.strftime('%Y%m%d');w=d.strftime('%A').lower()
        for x in rd(B+'calendar.txt'):
            if x[w]=='1' and x['start_date']<=k<=x['end_date']: cal[k].add(x['service_id'])
    for x in rd(B+'calendar_dates.txt'):
        if x['date'] in cal: (cal[x['date']].add if x['exception_type']=='1' else cal[x['date']].discard)(x['service_id'])
    # each route: use the coming weekday, Saturday and Sunday that carry its fullest service
    T={t['trip_id']:t for t in rd(B+'trips.txt') if not re.match(r'(X\d|BM|BxM|QM|SIM)',rt[t['route_id']]['route_short_name'])};cnt=collections.defaultdict(collections.Counter)
    for t in T.values(): cnt[t['route_id']][t['service_id']]+=1
    pick={}
    for r in cnt:
        pick[r]=[]
        for f in(lambda d:d.weekday()<5,lambda d:d.weekday()==5,lambda d:d.weekday()==6):
            c=[(sum(cnt[r][s] for s in v),k) for k,v in cal.items() if f(datetime.datetime.strptime(k,'%Y%m%d'))];pick[r].append(cal[max(c)[1]] if c else set())
    T={k:t for k,t in T.items() if any(t['service_id'] in p for p in pick[t['route_id']])}
    ss={x['stop_id']:x for x in rd(B+'stops.txt')};ST=collections.defaultdict(list)
    f=csv.reader(open(B+'stop_times.txt',encoding='utf-8-sig'));h=next(f);a,c,e=h.index('trip_id'),h.index('arrival_time'),h.index('stop_id');z=h.index('stop_sequence')
    for x in f:
        if x[a] in T: ST[x[a]].append((int(x[z]),x[e],x[c]))
    g=collections.defaultdict(lambda:[None,[[0]*24 for _ in range(3)],0])
    for t,v in ST.items():
        v.sort();m=T[t];ids=tuple(x[1] for x in v);t0=sec(v[0][2]);q=g[m['route_id'],m['direction_id'],ids]
        for i in range(3):
            if m['service_id'] in pick[m['route_id']][i]: q[1][i][t0//3600%24]+=1
        q[2]+=1
        if q[0] is None or 11<=t0//3600<=14: q[0]=([round((sec(x[2])-t0)/60) for x in v],m['trip_headsign'])
    tot=collections.Counter()
    for (r,d,_),q in g.items(): tot[r,d]+=q[2]
    for (r,d,ids),q in g.items():
        if q[2]<.08*tot[r,d]: continue
        o=[]
        for s in ids:
            if s not in BS: BS[s]=len(BL);BL.append([ss[s]['stop_name'].title().replace(' Av/','Av & ').replace('/',' & ').replace('Av &',' Av &').replace('  ',' ').strip(),r5(ss[s]['stop_lat']),r5(ss[s]['stop_lon']),s])
            o.append(BS[s])
        off=q[0][0];BP.append([rt[r]['route_short_name'],q[0][1].title().replace('Select Bus ','').strip(),rt[r]['route_color'] or '1D59B3',o,[off[0]]+[y-x for x,y in zip(off,off[1:])],q[1]])
json.dump(dict(S=BL,P=BP),open(O2,'w'),separators=(',',':'),ensure_ascii=False)
print('bus stops',len(BL),'patterns',len(BP),'routes',len({p[0] for p in BP}),os.path.getsize(O2))
# ---------- small files for the phone widget: direct trains between New York Penn and each station, next 10 days
if len(sys.argv)>4:
    ny=ix['105'];W=collections.defaultdict(dict);os.makedirs(sys.argv[4],exist_ok=True)
    for off in range(-1,10):
        k=(today+datetime.timedelta(off)).strftime('%Y%m%d')
        for t,v in st.items():
            if k not in dates[trips[t]['service_id']]: continue
            p=next((n for n,x in enumerate(v) if ix[x[1]]==ny),None)
            if p is None: continue
            for n,x in enumerate(v):
                if n==p: continue
                a,b=(p,n) if p<n else (n,p);W[S[ix[x[1]]]['n']].setdefault(k,{'out':[],'in':[]})['out' if a==p else 'in'].append([v[a][3]//60,v[b][2]//60,b-a])
    names=[]
    for n,d in sorted(W.items()):
        for o in d.values(): o['out'].sort();o['in'].sort()
        g=re.sub('[^a-z0-9]+','-',n.lower()).strip('-');names.append(n);json.dump(dict(v=1,name=n,days=d),open(f'{sys.argv[4]}/{g}.json','w'),separators=(',',':'))
    print('widget files',len(names),names)
