"""Builds data.json for the subway navigator from official MTA data + OpenStreetMap.
Usage: python build.py <raw_dir> <out_file>
raw_dir needs: sup/ (unzipped gtfs_supplemented.zip), stations.json, entrances.json, osm.json, streets.json"""
import csv,json,math,re,sys,collections,datetime
R,OUT=sys.argv[1],sys.argv[2]
J=lambda f:json.load(open(f'{R}/{f}',encoding='utf8'))
C=lambda f:csv.DictReader(open(f'{R}/sup/{f}',encoding='utf8'))
KX,KY=84390.0,111050.0           # metres per degree near NYC
xy=lambda la,lo:((lo+73.95)*KX,(la-40.73)*KY)
r5=lambda v:round(v,5)
# ---------- stations
S=[];ix={};sid={}
for s in J('stations.json'):
    ix[s['gtfs_stop_id']]=len(S)
    lab=lambda k:(s.get(k) or '').replace('NaN','').strip()
    S.append(dict(i=s['gtfs_stop_id'],n=s['stop_name'],b=s['borough'],c=int(s['complex_id']),la=r5(float(s['gtfs_latitude'])),lo=r5(float(s['gtfs_longitude'])),
      N=lab('north_direction_label'),S=lab('south_direction_label'),t=s['structure'],l=s['line'],r=s['daytime_routes'].split(),a=int(s['ada']),x=int(s['ada_northbound']=='1')+2*int(s['ada_southbound']=='1')));sid[s['station_id']]=int(s['complex_id'])
for s in C('stops.txt'):       # stops the station list lacks
    if s['location_type']=='1' and s['stop_id'] not in ix:
        print('no station row',s['stop_id'],s['stop_name'])
# ---------- timetable
T={t['trip_id']:t for t in C('trips.txt')}
sec=lambda x:sum(int(a)*b for a,b in zip(x.split(':'),(3600,60,1)))
rows=collections.defaultdict(list)
for t,s,a,d,q in list(csv.reader(open(f'{R}/sup/stop_times.txt')))[1:]:
    if s[:-1] in ix: rows[t].append((int(q),s,sec(a),sec(d)))
routes={r['route_id']:r for r in C('routes.txt')}
rl=sorted(set(T[t]['route_id'] for t in rows));svc=sorted(set(T[t]['service_id'] for t in rows))
seqs={};pats=collections.defaultdict(lambda:collections.defaultdict(list));head=collections.defaultdict(set)
for t,v in rows.items():
    if len(v)<2: continue
    v.sort();m=T[t];ids=[x[1] for x in v];D=ids[0][-1]
    if any(i[-1]!=D for i in ids): D=collections.Counter(i[-1] for i in ids).most_common(1)[0][0]
    k=(rl.index(m['route_id']),D,m['trip_headsign'],tuple(ix[i[:-1]] for i in ids))
    q=seqs.setdefault(k,len(seqs))
    for i in ids: head[i].add(m['trip_headsign'])
    # run between departures; dwell only kept when a train is held (>30s)
    run=[];p=v[0][3]
    for x in v[1:]:
        run.append(round((x[2]-p)/10));dw=x[3]-x[2]
        if dw>30: run.append('d%d'%round(dw/10))
        p=x[3] if dw>30 else x[2]
    pats[(q,tuple(run))][svc.index(m['service_id'])].append(round(v[0][3]/10))
PT=[]
for (q,run),d in pats.items():
    o=[]
    for s,ts in d.items():
        ts.sort();o.append([s]+[ts[0]]+[b-a for a,b in zip(ts,ts[1:])])
    PT.append([q,' '.join(map(str,run)),o])
cal={c['service_id']:[''.join(c[d] for d in('sunday','monday','tuesday','wednesday','thursday','friday','saturday')),c['start_date'],c['end_date'],[],[]] for c in C('calendar.txt')}
for c in C('calendar_dates.txt'):
    cal.setdefault(c['service_id'],['0000000','0','0',[],[]])[3 if c['exception_type']=='1' else 4].append(c['date'])
# ---------- transfers
tr=set()
for t in C('transfers.txt'):
    a,b=t['from_stop_id'],t['to_stop_id']
    if a in ix and b in ix and a!=b: tr.add((ix[a],ix[b],int(t['min_transfer_time'] or 180),int(S[ix[a]]['c']!=S[ix[b]]['c'])))
have={(a,b) for a,b,_,_ in tr}
for a,x in enumerate(S):
    for b,y in enumerate(S):
        if a!=b and x['c']==y['c'] and (a,b) not in have: tr.add((a,b,240,0))
# ---------- which way is "N" at every station
nv=collections.defaultdict(lambda:[0,0])
for (r,D,h,ids) in seqs:
    for j,i in enumerate(ids):
        a,b=S[ids[max(0,j-1)]],S[ids[min(len(ids)-1,j+1)]]
        A,B=xy(a['la'],a['lo']),xy(b['la'],b['lo']);dx,dy=B[0]-A[0],B[1]-A[1];l=math.hypot(dx,dy) or 1
        g=1 if D=='N' else -1;nv[i][0]+=g*dx/l;nv[i][1]+=g*dy/l
def unit(v):
    l=math.hypot(*v) or 1;return v[0]/l,v[1]/l
nv={i:unit(v) for i,v in nv.items()}
# ---------- OSM platforms + tracks
osm=J('osm.json')['elements']
tag=lambda x:x.get('tags',{})
tracks=[]
for w in osm:
    if w['type']=='way' and tag(w).get('railway')=='subway' and tag(w).get('service') not in('yard','siding','crossover','spur'):
        g=[xy(p['lat'],p['lon']) for p in w['geometry']];pd=tag(w).get('railway:preferred_direction','');
        for a,b in zip(g,g[1:]): tracks.append((a,b,pd,tag(w).get('railway:track_ref',''),tag(w).get('name',''),tag(w).get('layer','')))
cell=collections.defaultdict(list)
for t in tracks:
    n=int(math.hypot(t[1][0]-t[0][0],t[1][1]-t[0][1])//60)+1
    for k in range(n+1):
        cell[int((t[0][0]+(t[1][0]-t[0][0])*k/n)//100),int((t[0][1]+(t[1][1]-t[0][1])*k/n)//100)].append(t)
W=lambda s:re.sub(r'(st|nd|rd|th)\b','',s.lower().replace('avenue','av').replace('street','st').replace('heights','hts').replace('–','-'))
tok=lambda s:set(re.findall(r'[a-z0-9]+',W(s)))-{'st','av','the','line','irt','bmt','ind','and'}
plats=[]
for w in osm:
    t=tag(w)
    if w['type']!='way' or t.get('railway')!='platform' or t.get('subway')=='no' or 'NYC' not in t.get('network','NYC'): continue
    g=[xy(p['lat'],p['lon']) for p in w['geometry']]
    cx=(min(p[0] for p in g)+max(p[0] for p in g))/2;cy=(min(p[1] for p in g)+max(p[1] for p in g))/2
    best=None
    for i,s in enumerate(S):
        X,Y=xy(s['la'],s['lo']);d=math.hypot(cx-X,cy-Y)
        if d>230 or i not in nv: continue
        u=nv[i];pr=[p[0]*u[0]+p[1]*u[1] for p in g];pe=[p[0]*u[1]-p[1]*u[0] for p in g]
        L,Wd=max(pr)-min(pr),max(pe)-min(pe)
        sc=d+(150 if L<Wd*1.4 else 0)
        if t.get('gtfs:stop_id','')[:3]==s['i']: sc-=500
        nm=tok(t.get('name',''))
        if nm: sc-=60*len(nm&tok(s['n']))/max(1,len(nm|tok(s['n'])))
        nr=t.get('route_ref') or t.get('ref') or ''
        if nr and set(re.split('[;, ]+',nr))&set(s['r']): sc-=80
        if best is None or sc<best[0]: best=(sc,i,L,Wd)
    if not best or best[2]<60: continue
    i=best[1];u=nv[i];cen=(cx,cy)
    # long axis of the platform, pointing N
    a=max(((p,q) for p in g for q in g),key=lambda e:math.hypot(e[0][0]-e[1][0],e[0][1]-e[1][1]))
    ax=unit((a[1][0]-a[0][0],a[1][1]-a[0][1]))
    if ax[0]*u[0]+ax[1]*u[1]<0: ax=(-ax[0],-ax[1])
    al=[(p[0]-cx)*ax[0]+(p[1]-cy)*ax[1] for p in g]
    adj=collections.Counter();trk=collections.Counter();names=collections.Counter();seen=set()
    for gx in range(int((cx-250)//100),int((cx+250)//100)+1):
        for gy in range(int((cy-250)//100),int((cy+250)//100)+1):
            for tk in cell[gx,gy]:
                if tk in seen: continue
                seen.add(tk);A,B=tk[0],tk[1];d=unit((B[0]-A[0],B[1]-A[1]))
                if t.get('layer') and tk[5] and t['layer']!=tk[5]: continue
                ln=math.hypot(B[0]-A[0],B[1]-A[1]);n=int(ln//8)+1
                for k in range(n):
                    M=(A[0]+(B[0]-A[0])*(k+.5)/n,A[1]+(B[1]-A[1])*(k+.5)/n)
                    e,E=None,1e9     # nearest platform edge
                    for p,q in zip(g,g[1:]):
                        vx,vy=q[0]-p[0],q[1]-p[1];l2=vx*vx+vy*vy or 1
                        f=max(0,min(1,((M[0]-p[0])*vx+(M[1]-p[1])*vy)/l2));c=(p[0]+f*vx-M[0],p[1]+f*vy-M[1]);h=math.hypot(*c)
                        if h<E:E,e=h,c
                    if E>3.6: continue
                    dot=d[0]*u[0]+d[1]*u[1]
                    if abs(dot)<.6: continue
                    fw={'forward':1,'backward':-1}.get(tk[2],0)
                    D='?' if not fw else('N' if fw*dot>0 else 'S')
                    side='R' if (-e[0])*u[1]-(-e[1])*u[0]>0 else 'L'   # track is right/left of platform, facing N
                    adj[side,D]+=ln/n;names[tk[4]]+=1
    side={}
    for sd in 'LR':
        c={D:v for (s2,D),v in adj.items() if s2==sd}
        if c and max(c.values())>25: side[sd]=max(c,key=c.get)
    if '?' in side.values():
        dt=t.get('gtfs:stop_id','')[-1:];
        for sd in side:
            if side[sd]=='?': side[sd]=dt if dt in 'NS' and dt else ('N' if sd=='R' and 'L' in side else '?')
    plats.append(dict(s=i,g=[c for p in w['geometry'] for c in(r5(p['lat']),r5(p['lon']))],e=side,L=round(max(al)-min(al)),c=[r5(cy/KY+40.73),r5(cx/KX-73.95)],x=[round(ax[0],3),round(ax[1],3)],ly=t.get('level') or t.get('layer') or ''))
got=collections.defaultdict(set)
for p in plats: got[p['s']]|=set(p['e'].values())&{'N','S'}
print('platforms',len(plats),'stations with N&S platforms',sum(v=={'N','S'} for v in got.values()),'of',len(S))
print(collections.Counter(''.join(p['e'].get(k,'-') for k in 'LR') for p in plats))
# ---------- entrances
OE=[(xy(x['lat'],x['lon']),tag(x)) for x in osm if x['type']=='node' and tag(x).get('railway')=='subway_entrance']
ST=[]
for w in (J('streets.json')['elements']):
    ST.append((tag(w)['name'],[xy(p['lat'],p['lon']) for p in w['geometry']]))
ab=[('Street','St'),('Avenue','Av'),('Boulevard','Blvd'),('Road','Rd'),('Place','Pl'),('Parkway','Pkwy'),('Square','Sq'),('East ','E '),('West ','W '),('South','S'),('Broadway','Broadway')]
def short(n):
    for a,b in ab: n=re.sub(rf'\b{a.strip()}\b'+(r'(?= )' if a.endswith(' ') else ''),b.strip(),n)
    return re.sub(r'(\d+)(st|nd|rd|th)\b',r'\1',n)
sg=collections.defaultdict(list)
for n,g in ST:
    for a,b in zip(g,g[1:]):
        k0,k1=[int(min(a[i],b[i])//100) for i in(0,1)],[int(max(a[i],b[i])//100) for i in(0,1)]
        for p in range(k0[0]-1,k1[0]+2):
            for q in range(k0[1]-1,k1[1]+2): sg[p,q].append((n,a,b))
def corner(P):
    near={}
    for n,a,b in sg[int(P[0]//100),int(P[1]//100)]:
        vx,vy=b[0]-a[0],b[1]-a[1];l2=vx*vx+vy*vy or 1;f=max(0,min(1,((P[0]-a[0])*vx+(P[1]-a[1])*vy)/l2))
        dx,dy=P[0]-a[0]-f*vx,P[1]-a[1]-f*vy;h=math.hypot(dx,dy)
        if h<60 and (n not in near or h<near[n][0]): near[n]=(h,dx,dy,unit((vx,vy)))
    o=sorted(near.items(),key=lambda e:e[1][0])
    if not o: return ''
    m=o[0];x=next((e for e in o[1:] if abs(m[1][3][0]*e[1][3][0]+m[1][3][1]*e[1][3][1])<.8 and e[1][0]<45),None)
    # name corners by the local street grid (uptown = N in Manhattan), as people say them
    rot=math.degrees(math.atan2(m[1][3][0],m[1][3][1]))%90;rot=rot-90 if rot>45 else rot
    def comp(dx,dy):
        a=(math.degrees(math.atan2(dx,dy))-rot)%360;return['N','NE','E','SE','S','SW','W','NW'][int((a+22.5)//45)%8]
    if not x: return f"{short(m[0])}, {comp(m[1][1],m[1][2])} side" if m[1][0]>4 else short(m[0])
    q=unit((m[1][1],m[1][2]));w=unit((x[1][1],x[1][2]))
    return f"{comp(q[0]+w[0],q[1]+w[1])} corner, {short(m[0])} & {short(x[0])}"
KN='uptown bronx wakefield eastchester pelham woodlawn flushing 242nd'.split();KS='downtown flatbush lots coney ridge euclid rockaways canarsie broad brighton'.split()
def dirs(txt,i):
    t=tok(txt)-{'trains','to','train','all','or'};s=S[i];
    f=lambda D:(2*len(t&tok(s[D]))+max([len(t&tok(h)) for h in head[s['i']+D]] or [0])+sum(k in t for k in(KN if D=='N' else KS)))
    n,m=f('N'),f('S');return 0 if n==m else(1 if n>m else 2)
bycx=collections.defaultdict(list)
for i,s in enumerate(S): bycx[s['c']].append(i)
E=[];stat=collections.Counter();val=collections.Counter()
isl={i for i in range(len(S)) if any(set(p['e'].values())=={'N','S'} for p in plats if p['s']==i)}
for e in J('entrances.json'):
    P=xy(float(e['entrance_latitude']),float(e['entrance_longitude']));i=ix.get(e['gtfs_stop_id'])
    if i is None: continue
    c=int(e['complex_id']);o=min(OE,key=lambda q:math.hypot(q[0][0]-P[0],q[0][1]-P[1]));d=math.hypot(o[0][0]-P[0],o[0][1]-P[1])
    txt=o[1].get('description','') if d<22 else '';acc={}
    for cl in txt.split(';'):
        cl=cl.strip()
        if 'PATH' in cl or not re.search(r'\btrains\b',cl): continue
        allq=cl.startswith('all ');m=re.match(r'(?:all )?((?:<?[A-Z1-7]>?|SIR)(?:[, ]+(?:<?[A-Z1-7]>?)(?![a-z]))*)\s+trains\s*(.*)',cl)
        if not m: continue
        rs=set(re.findall(r'[A-Z1-7]',m[1]))
        for j in bycx[c]:
            sr=set(S[j]['r'])|({'J','Z'} if 'J' in S[j]['r'] else set())
            if rs&sr:
                k=3 if allq else dirs(m[2],j)
                if k: acc[j]=acc.get(j,0)|k
    src=1 if acc else 0
    # geometry guess: right-hand running, separate side platforms
    u=nv.get(i);ps=[p for p in plats if p['s']==i];g=0
    if u and ps and i not in isl and got[i]=={'N','S'} and len(bycx[c])==1:
        mid=[sum(xy(*p['c'])[k] for p in ps)/len(ps) for k in(0,1)]
        off=(P[0]-mid[0])*u[1]-(P[1]-mid[1])*u[0]
        if abs(off)>9: g=1 if off>0 else 2
    if g and acc.get(i) in(1,2): val['ok' if acc[i]==g else 'bad']+=1
    if g and acc.get(i)==3: val['actually both']+=1
    if not acc and i in isl and len(bycx[c])==1: acc={i:3};src=2
    elif not acc and g: acc={i:g};src=3
    E.append([i,r5(float(e['entrance_latitude'])),r5(float(e['entrance_longitude'])),e['entrance_type'].replace('Easement - ','Inside building, '),(e['entry_allowed']=='YES')+2*(e['exit_allowed']=='YES'),corner(P),[x for a in acc.items() for x in a],src])
hasboth={i for x in E if x[7]==1 for i,m in zip(x[6][::2],x[6][1::2]) if m==3}
for x in E:                              # a shared mezzanine exists here: don't guess a side
    if x[7]==3 and x[0] in hasboth: x[6]=[];x[7]=0
    stat[x[7]]+=1
print('entrances',len(E),'src 0none 1mapped 2island 3guess',stat,'guess check',val,'cornered',sum(bool(x[5]) for x in E))
tk=[]                                   # tracks for the station maps
for w in osm:
    if w['type']=='way' and tag(w).get('railway')=='subway' and tag(w).get('service') not in('yard','siding'):
        g=[xy(p['lat'],p['lon']) for p in w['geometry']]
        if any(math.hypot(q[0]-xy(*p['c'])[0],q[1]-xy(*p['c'])[1])<260 for q in g[::3] for p in plats):
            tk.append([c for p in w['geometry'] for c in(r5(p['lat']),r5(p['lon']))])
# ---------- elevators and escalators
cxs={s['c'] for s in S};LF=[];osmL=[]
for x in J('lifts.json')['elements']:
    c=x.get('center',x)
    if tag(x).get('highway')=='elevator': osmL.append((xy(c['lat'],c['lon']),tag(x)))
def bound(txt,i):
    if re.search(r'both directions',txt,re.I): return 3
    m=0
    for p in re.findall(r"((?:[\w'.]+[ -]){0,3}[\w'.]+)-bound",txt): m|=dirs(re.sub(r'.*\b(to|and|for|from)\b','',p),i)
    if re.search('uptown',txt,re.I): m|=1
    if re.search('downtown',txt,re.I): m|=2
    return m or 3
eqs=J('nyct_ene_equipments.json')
for q in eqs:
    if q['isactive']!='Y': continue
    ids=[ix[z] for z in q['elevatorsgtfsstopid'].split('/') if z in ix]
    if not ids: continue
    c=S[ids[0]]['c'];txt=q['serving'].strip();sh=q['shortdescription'].strip();lo=(sh+' '+txt).lower()
    st='S' if re.search(r'\bstreet\b|corner\)|sidewalk|entrance|plaza|colman',lo) else ''
    pl='P' if 'platform' in lo or re.search(r'(uptown|downtown|-bound) [a-z0-9/]+( to|$)',sh.lower()) else ''
    vt=re.sub(r'\bvia .*','',txt)
    ls=set(re.findall(r'[A-Z1-7]',' '.join(re.findall(r'(?:\b[A-Z1-7](?:[/,] ?[A-Z1-7])+\b|\b[A-Z1-7]\b(?= (?:platform|service|train))|(?<=bound )[A-Z1-7]\b)',vt)))) if pl else set()
    lsv=set(re.findall(r'[A-Z1-7]',q['linesservedbyelevator'] or ''))
    acc=[]
    for i in ids:
        r=set(S[i]['r'])
        if (ls&r) if ls and any(ls&set(S[j]['r']) for j in ids) else (not lsv or lsv&r or len(ids)==1): acc+=[i,bound(txt,i)]
    P=None
    if st:                                   # street end: match to a mapped elevator/escalator entrance by corner
        want=tok(txt);cor=re.search(r'\((NE|NW|SE|SW)',txt);cand=[]
        for e in E:
            if S[e[0]]['c']!=c or not re.search('Elevator' if q['equipmenttype']=='EL' else 'Escalator',e[3]): continue
            sc=len(want&tok(e[5]))+(1.5 if cor and e[5].startswith(cor[1]) else 0);cand.append((sc,e[1],e[2]))
        cand.sort(reverse=True)
        if cand and (cand[0][0]>=2 or len(cand)==1): P=cand[0][1:]
    LF.append([q['equipmentno'],q['equipmenttype'],c,txt,sh,int(q['ADA']=='Y'),acc,st+pl,*(P or (0,0)),int(q['redundant']),q['alternativeroute'].strip() if q['equipmenttype']=='EL' and q['ADA']=='Y' else '',''.join(sorted(ls))])
# lifts on a platform, for "ride near the front/back"
PL=[]
for p in plats:
    g=[xy(p['g'][k],p['g'][k+1]) for k in range(0,len(p['g']),2)];c=xy(*p['c']);best=[]
    for (X,Y),t in osmL:
        a=(X-c[0])*p['x'][0]+(Y-c[1])*p['x'][1];w=abs((X-c[0])*p['x'][1]-(Y-c[1])*p['x'][0]);wd=max(abs((q[0]-c[0])*p['x'][1]-(q[1]-c[1])*p['x'][0]) for q in g)
        if abs(a)<p['L']/2+4 and w<min(wd,9)+3 and t.get('level','')!='0' : best.append(round(a/(p['L']/2),2))
    p['l']=best
miss=[(s['n'],s['i'],D) for i,s in enumerate(S) for D in(1,2) if s['x']&D and s['t'] not in('At Grade',) and not any(l[1]=='EL' and l[5] and any(l[6][k]==i and l[6][k+1]&D for k in range(0,len(l[6]),2)) for l in LF)]
print('lifts',len(LF),'street',sum('S' in l[7] for l in LF),'placed',sum(bool(l[8]) for l in LF),'platforms with lift position',sum(bool(p['l']) for p in plats),'ADA sides without a matched lift',len(miss),miss[:30])
# ---------- restrooms: inside stations (MTA monthly amenities) and nearby (city list, with changing tables)
am=J('amen.json');mo=max(a['month'] for a in am);WHERE=json.load(open(sys.path[0]+'/restroom_doors.json'))
WS=[]
for m in sorted({a['station_mrn'].lstrip('0') for a in am if a['month']==mo and a['amenity_type']=='PUBLIC_RESTROOM'}): 
    c=sid.get(m) or (int(m) if m.isdigit() and int(m) in cxs else None)
    if c: WS.append([c,WHERE.get(m,'')])
    else: print('restroom without station',m)
WC=[]
for w in J('wc.json'):
    if w['status']!='Operational' or not w.get('latitude') or 'MTA' in w['facility_name']: continue
    ch=(w.get('changing_stations') or '').lower();k=0 if 'yes' not in ch else 2 if "women" in ch else 4 if "men's" in ch else 3 if 'single' in ch else 1
    P=(float(w['latitude']),float(w['longitude']))
    if min(math.hypot(xy(*P)[0]-xy(s['la'],s['lo'])[0],xy(*P)[1]-xy(s['la'],s['lo'])[1]) for s in S)<1100:
        WC.append([w['facility_name'],w.get('location_type',''),r5(P[0]),r5(P[1]),k,int(w.get('accessibility')=='Fully Accessible'),(w.get('hours_of_operation') or '')[:160],int(w.get('open')=='Seasonal')])
print('restrooms in stations',len(WS),'nearby',len(WC),'with changing table',sum(w[4]>0 for w in WC))
D=dict(v=3,**J('extras.json'),L=LF,WS=WS,WC=WC,built=datetime.datetime.now().isoformat(timespec='minutes'),valid=max(c[2] for c in cal.values()),exact=max(d for s,c in cal.items() if s.startswith('L') for d in c[3]) if any(s.startswith('L') for s in cal) else '',
  S=S,nv=[[round(x,3) for x in nv.get(i,(0,1))] for i in range(len(S))],R=[[r,routes[r]['route_short_name'],routes[r]['route_color'] or '6E7277',routes[r]['route_text_color'] or 'FFFFFF',routes[r]['route_long_name']] for r in rl],
  Q=[[k[0],k[1],k[2],list(k[3])] for k in seqs],P=PT,cal=[cal[s] for s in svc],T=sorted(tr),E=E,F=plats,K=tk)
# ---------- NJ Transit rail joins the same network
G=J('region.json');n=G['NJ'];s0,r0,q0,c0=len(D['S']),len(D['R']),len(D['Q']),len(D['cal'])
D['S']=D['S']+n['S'];D['nv']+=[[0,1]]*len(n['S']);D['R']+=n['R'];D['Q']+=[[q[0]+r0,q[1],q[2],[i+s0 for i in q[3]]] for q in n['Q']]
D['P']=D['P']+[[p[0]+q0,p[1],[[x[0]+c0]+x[1:] for x in p[2]]] for p in n['P']];D['cal']+=n['cal'];D['PG']=G['PG'];D['L2']=G['L2'];D['njt']=n['end']
pen=[i for i,s in enumerate(D['S'][:s0]) if s['n']=='34 St-Penn Station'];ny=next(i for i,s in enumerate(D['S']) if s['c']==9105);sec2=[i for i,s in enumerate(D['S']) if s['c']==9999]
D['T']=[list(t) for t in D['T']]+[[a,b,480,4] for i in pen for a,b in((i,ny),(ny,i))]+[[a,b,300,0] for a in sec2 for b in sec2 if a!=b]
# ---------- LIRR, Metro-North, PATH, ferries and AirTrains join too, with walking links to whatever is close
G=J('rail.json');s0,r0,q0,c0=len(D['S']),len(D['R']),len(D['Q']),len(D['cal']);nsub=len(S)
D['S']=D['S']+G['S'];D['nv']+=[[0,1]]*len(G['S']);D['R']+=G['R'];D['Q']+=[[q[0]+r0,q[1],q[2],[i+s0 for i in q[3]]] for q in G['Q']]
D['P']+=[[p[0]+q0,p[1],[[x[0]+c0]+x[1:] for x in p[2]]]+p[3:] for p in G['P']];D['cal']+=G['cal']
A=D['S'];reach={'F':750,'P':450};have={(t[0],t[1]) for t in D['T']}
SAME={(610,610001):420,(279,210000+102):300,(279,250001):300,(210000+102,250001):240,(198,250002):180,(9107,230000):300,(9063,230007):360,(137953,250020):180}
SAME={**SAME,**{(b,a):v for (a,b),v in SAME.items()}}
for i in range(s0,len(A)):
    for j in range(len(A)):
        if i==j or j>=s0 and j<i or A[i]['i'][:2]==A[j]['i'][:2] and A[i]['b'] in 'FPJE' or (i,j) in have: continue
        d=math.hypot((A[i]['la']-A[j]['la'])*111050,(A[i]['lo']-A[j]['lo'])*84390);k=SAME.get((A[i]['c'],A[j]['c']))
        if A[i]['c']==A[j]['c'] : k=300
        elif A[i]['c']==9105 and j in pen: k=420
        if k is None:
            if d>max(reach.get(A[i]['b'],330),reach.get(A[j]['b'],0)): continue
            k=round(d*1.35/1.2)+90
        # 2: go outside. 4: separate ticket, but the way there is indoors
        pr={A[i]['c'],A[j]['c']};ins=(A[i]['c'],A[j]['c']) in SAME or A[i]['c']==A[j]['c'] or 9105 in pr and j in pen or 230005 in pr and pr&{624,328,628} or 230012 in pr and '34 St-Herald Sq' in(A[i]['n'],A[j]['n'])
        D['T']+=[[i,j,k,4 if ins else 2],[j,i,k,4 if ins else 2]]
D['GR']=[[*sorted({A[i]['c'] for i in pen}),9105],[610,610001]]
print('network',len(A),'stations',len(D['P']),'patterns',len(D['T']),'links')
json.dump(D,open(OUT,'w'),separators=(',',':'),ensure_ascii=False)
import os,gzip;print('size',os.path.getsize(OUT),{k:len(json.dumps(v,separators=(',',':'))) for k,v in D.items() if not isinstance(v,(str,int))},'gz',len(gzip.compress(open(OUT,'rb').read())))
