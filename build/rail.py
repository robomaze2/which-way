"""LIRR, Metro-North, PATH, NYC Ferry and the two AirTrains, in the same shape region.py uses for NJ Transit.
python rail.py <raw_dir> <out rail.json> <out bikes.json>
raw_dir needs lirr/ mnr/ ferry/ (unzipped GTFS), path.json (panynj.gov schedule page), bikes.json (Citi Bike stations)"""
import csv,json,math,re,sys,collections,datetime,html
R,O1,O2=sys.argv[1:4];r5=lambda v:round(float(v),5)
rd=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig')))
sec=lambda x:sum(int(a)*b for a,b in zip(x.strip().split(':'),(3600,60,1)))
today=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date()
near={(today+datetime.timedelta(k)).strftime('%Y%m%d') for k in range(-1,22)}
S=[];RT=[];seq={};pat=collections.defaultdict(lambda:collections.defaultdict(list));cal=[];MID=(40.752,-73.985)
far=lambda i:math.hypot((S[i]['la']-MID[0])*111,(S[i]['lo']-MID[1])*84)
def station(op,k,n,la,lo,acc,c,l):
    S.append(dict(i=f'~{op}{k}',n=n,b=op,c=c,la=r5(la),lo=r5(lo),N='',S='',t='',l=l,r=[],a=int(acc),x=3*int(acc)));return len(S)-1
def route(id,short,color,text,long,op): RT.append([id,short,color,text,long,op]);return len(RT)-1
def trip(r,D,head,ids,arr,dep,sv,no=''):
    for i in ids:
        if RT[r][0] not in S[i]['r']: S[i]['r'].append(RT[r][0])
    q=seq.setdefault((r,D,head,tuple(ids)),len(seq));run=[];p=dep[0]
    for a,d in zip(arr[1:],dep[1:]):
        run.append(str(round((a-p)/10)));p=a
        if round((d-a)/10)>0 and a!=arr[-1]: run.append('d'+str(round((d-a)/10)));p=a+round((d-a)/10)*10
    pat[q,' '.join(run)][sv].append((round(dep[0]/10),no))
# ---------- LIRR and Metro-North
for op,d,ag,base in(('L','lirr','LIRR',210000),('M','mnr','Metro-North',220000)):
    B=f'{R}/{d}/';rt={x['route_id']:x for x in rd(B+'routes.txt')};dates=collections.defaultdict(list)
    for x in rd(B+'calendar_dates.txt'):
        if x['exception_type']=='1' and x['date'] in near: dates[x['service_id']].append(x['date'])
    T={t['trip_id']:t for t in rd(B+'trips.txt') if t['service_id'] in dates};st=collections.defaultdict(list)
    for x in rd(B+'stop_times.txt'):
        if x['trip_id'] in T: st[x['trip_id']].append((int(x['stop_sequence']),x['stop_id'],sec(x['arrival_time']),sec(x['departure_time'])))
    stop={x['stop_id']:x for x in rd(B+'stops.txt')};ix={};used={s[1] for v in st.values() for s in v}
    for k in sorted(used,key=int):
        n=stop[k]['stop_name'].strip();c=base+int(k)
        if op=='L' and n=='Penn Station': n,c='New York Penn Station',9105
        if op=='L' and n=='Grand Central': n,c='Grand Central Madison',610001
        if op=='M' and n=='Grand Central': n,c='Grand Central Terminal',610001
        ix[k]=station(op,k,n,stop[k]['stop_lat'],stop[k]['stop_lon'],stop[k]['wheelchair_boarding']=='1',c,ag)
    rr={k:route(f'~{op}{k}','LIRR' if op=='L' else 'MNR',rt[k]['route_color'],rt[k]['route_text_color'] or 'FFFFFF',f"{ag} {rt[k]['route_long_name']}",op) for k in sorted({t['route_id'] for t in T.values()},key=int)};cs={}
    for t,v in st.items():
        v.sort();m=T[t];ids=[ix[x[1]] for x in v];sv=m['service_id']
        if len(ids)<2: continue
        if sv not in cs: cs[sv]=len(cal);cal.append(['0000000','0','0',sorted(dates[sv]),[]])
        trip(rr[m['route_id']],'N' if far(ids[-1])<far(ids[0]) else 'S',S[ids[-1]]['n'],ids,[x[2] for x in v],[x[3] for x in v],cs[sv],m['trip_short_name'])
    print(ag,'stations',len(ix),'trips',len(st))
# ---------- PATH, from the schedule tables on the Port Authority's own page
PN={'newark':('Newark Penn Station PATH',40.73454,-74.16375,1),'harrison':('Harrison PATH',40.73942,-74.15587,1),'jsq':('Journal Square PATH',40.73342,-74.06289,1),'grove st':('Grove Street PATH',40.71966,-74.04245,1),'exchange':('Exchange Place PATH',40.71676,-74.03238,1),'wtc':('World Trade Center PATH',40.71271,-74.01193,1),'newport':('Newport PATH',40.72699,-74.03383,1),'hoboken':('Hoboken PATH',40.73586,-74.02922,1),'chris st':('Christopher St PATH',40.73295,-74.00707,0),'9 st':('9 St PATH',40.73424,-73.9991,0),'14 st':('14 St PATH',40.73735,-73.99684,0),'23 st':('23 St PATH',40.7429,-73.99278,0),'33 st':('33 St PATH',40.74912,-73.98827,1)}
px={k:station('P',n,v[0],v[1],v[2],v[3],230000+n,'PATH') for n,(k,v) in enumerate(PN.items())}
J=json.load(open(f'{R}/path.json'))[':children'];svP=[len(cal)+k for k in range(3)]
cal+=[['0111110','20200101','20991231',[],[]],['0000001','20200101','20991231',[],[]],['1000000','20200101','20991231',[],[]]]
COL={frozenset(('newark','wtc')):('D93A30','FFFFFF'),frozenset(('hoboken','wtc')):('65C100','10191E'),frozenset(('jsq','33 st')):('FF9900','10191E'),frozenset(('hoboken','33 st')):('4D92FB','10191E')};pr={};cnt=collections.Counter()
def tables(node):
    if isinstance(node,dict):
        for k,v in node.items():
            if k=='text' and isinstance(v,str) and '<t' in v and len(v)>2000: yield v
            else: yield from tables(v)
    elif isinstance(node,list):
        for v in node: yield from tables(v)
def tim(x):
    m=re.match(r'(\d+):(\d+)\s*([AP])M',x);return None if not m else (int(m[1])%12+12*(m[3]=='P'))*3600+int(m[2])*60
wk=J['/path/en/schedules-maps/weekday-schedules'][':items']['root'][':items'];we=J['/path/en/schedules-maps/weekend-schedules'][':items']['root'][':items']
acc=[k for k in we if k.startswith('accordionlist')];assert len(acc)==2 and any(k.startswith('accordionlist') for k in wk)
for d,node in enumerate(([v for k,v in wk.items() if k.startswith('accordionlist')],[we[acc[0]]],[we[acc[1]]])):
    for t in tables(node):
        rows=[[re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',c))).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.S)] for r in re.findall(r'<tr[^>]*>(.*?)</tr>',t,re.S)]
        head=None
        for r in rows:
            ks=[re.sub(r'\b(departures?|arrival at|arrival|st\.)\b\.?',lambda m:'st' if m[0]=='st.' else '',c.lower()).strip().replace('st.','st') for c in r]
            if all(k in px for k in ks) and len(ks)>2: head=ks;continue
            tt=[tim(c) for c in r]
            if not head or len(tt)!=len(head): continue
            z=[(px[k],v) for k,v in zip(head,tt) if v is not None]
            if len(z)<2: continue
            v=[z[0][1]]
            for _,x in z[1:]: v.append(x+86400*(x<v[-1]-40000))
            if any(b<a for a,b in zip(v,v[1:])): print('odd PATH row',r);continue
            via='hoboken' in head[1:-1];e=frozenset((head[0],head[-1]));co=COL[e];key=(e,via)
            if key not in pr:
                nm=lambda k:PN[k][0].replace(' PATH','');a,b=sorted(e,key=lambda k:k in('wtc','33 st'));pr[key]=route('~P'+str(len(pr)+1),'PATH',*co,f'PATH {nm(a)} to {nm(b)}'+(' via Hoboken' if via else ''),'P')
            trip(pr[key],'N' if head[-1] in('wtc','33 st') else 'S',PN[head[-1]][0].replace(' PATH',''),[p for p,_ in z],v,v,svP[d]);cnt[d]+=1
print('PATH trips',dict(cnt));assert min(cnt.get(k,0) for k in range(3))>300,'PATH schedule page changed'
# ---------- NYC Ferry
B=f'{R}/ferry/';rt={x['route_id']:x for x in rd(B+'routes.txt') if x['route_type']=='4'};T={t['trip_id']:t for t in rd(B+'trips.txt') if t['route_id'] in rt};st=collections.defaultdict(list)
for x in rd(B+'stop_times.txt'):
    if x['trip_id'] in T: st[x['trip_id']].append((int(x['stop_sequence']),x['stop_id'],sec(x['arrival_time']),sec(x['departure_time'])))
stop={x['stop_id']:x for x in rd(B+'stops.txt')};ix={};cs={};ex=collections.defaultdict(lambda:([],[]))
for x in rd(B+'calendar_dates.txt'): ex[x['service_id']][int(x['exception_type'])-1].append(x['date'])
for x in rd(B+'calendar.txt'): cs[x['service_id']]=len(cal);cal.append([x['sunday']+''.join(x[d] for d in('monday','tuesday','wednesday','thursday','friday','saturday')),x['start_date'],x['end_date'],*ex[x['service_id']]])
for k in sorted({s[1] for v in st.values() for s in v},key=int): ix[k]=station('F',k,re.sub(r'\bSt\.?$|\bStreet$','St',stop[k]['stop_name'].strip().replace('Vesey St.','Vesey St'))+' Ferry',stop[k]['stop_lat'],stop[k]['stop_lon'],stop[k]['wheelchair_boarding']=='1',240000+int(k),'NYC Ferry')
rr={k:route('~F'+k,'Ferry',rt[k]['route_color'],rt[k]['route_text_color'],'NYC Ferry '+rt[k]['route_long_name'],'F') for k in rt}
for t,v in st.items():
    v.sort();m=T[t];ids=[ix[x[1]] for x in v];keep=[n for n,i in enumerate(ids) if i not in ids[:n]]
    if len(keep)>1: trip(rr[m['route_id']],'N' if m['direction_id']=='1' else 'S',S[ids[keep[-1]]]['n'].replace(' Ferry',''),[ids[n] for n in keep],[v[n][2] for n in keep],[v[n][3] for n in keep],cs[m['service_id']])
print('ferry landings',len(ix),'trips',len(st))
# ---------- AirTrain: no timetable is published, so typical gaps and ride times. The app says "about".
AT=len(cal);cal.append(['1111111','20200101','20991231',[],[]])
def loop(op,r,ids,off,D,head,day,phase):
    t=phase
    while t<86400: trip(r,D,head,ids,[t+60*o for o in off],[t+60*o for o in off],AT);t+=day if 5*3600<=t<23.5*3600 else 900
a=lambda op,k,n,la,lo,c:station(op,k,n,la,lo,1,c,'AirTrain '+('JFK' if op=='J' else 'Newark'))
J0=a('J','JAM','Jamaica AirTrain',40.69876,-73.80883,250001);J1=a('J','HOW','Howard Beach AirTrain',40.66103,-73.82956,250002);J2=a('J','LEF','Lefferts Blvd AirTrain',40.66179,-73.82463,250003);J3=a('J','FED','JFK Federal Circle',40.65976,-73.80354,250004)
TT=[a('J','T1','JFK Terminal 1',40.6434,-73.78924,250005),a('J','T4','JFK Terminal 4',40.64392,-73.78241,250006),a('J','T5','JFK Terminal 5',40.64677,-73.7798,250007),a('J','T8','JFK Terminal 8',40.64676,-73.7888,250008)]
rj=route('~JJ','AirTrain','D7262E','FFFFFF','AirTrain JFK, Jamaica','J');rh=route('~JH','AirTrain','2E8B57','FFFFFF','AirTrain JFK, Howard Beach','J')
loop('J',rj,[J0,J3]+TT,[0,7,10,12,14,17],'S','JFK terminals',600,0);loop('J',rj,TT+[J3,J0],[0,2,4,7,10,17],'N','Jamaica',600,300)
loop('J',rh,[J1,J2,J3]+TT,[0,2,5,8,10,12,15],'S','JFK terminals',720,120);loop('J',rh,TT+[J3,J2,J1],[0,2,4,7,10,13,15],'N','Howard Beach',720,420)
E=[a('E','RAIL','Newark Airport AirTrain',40.70419,-74.19009,250020),a('E','P4','EWR P4 parking',40.69675,-74.18218,250021),a('E','C','EWR Terminal C',40.696,-74.17752,250022),a('E','B','EWR Terminal B',40.69076,-74.17663,250023),a('E','A','EWR Terminal A',40.68735,-74.19077,250024)]
re_=route('~EE','AirTrain','1C6FB5','FFFFFF','AirTrain Newark','E');loop('E',re_,E,[0,3,5,7,11],'S','Terminals',300,0);loop('E',re_,E[::-1],[0,4,6,8,11],'N','Newark Airport rail station',300,120)
P=[]
for (q,run),d in pat.items():
    o=[];no=[]
    for s,ts in d.items(): ts.sort();o.append([s,ts[0][0]]+[b[0]-a[0] for a,b in zip(ts,ts[1:])]);no.append([t[1] for t in ts])
    P.append([q,run,o]+([no] if no[0][0] else []))
json.dump(dict(S=S,R=RT,Q=[[k[0],k[1],k[2],list(k[3])] for k in seq],P=P,cal=cal),open(O1,'w'),separators=(',',':'),ensure_ascii=False)
# ---------- Citi Bike docks: names and places only, live counts load in the app
bk=[[x['name'].strip()[:60],r5(x['lat']),r5(x['lon']),x['station_id']] for x in json.load(open(f'{R}/bikes.json'))['data']['stations'] if x.get('capacity',1)>0 and 40.4<x['lat']<41 and -74.3<x['lon']<-73.6]
assert len(bk)>1500;json.dump(bk,open(O2,'w'),separators=(',',':'),ensure_ascii=False)
import os;print('rail stations',len(S),'patterns',len(P),'size',os.path.getsize(O1),'| docks',len(bk),os.path.getsize(O2))
