// Data, timetable, live feeds and route search. No page code here.
"use strict";
const NY={};
{
const FEEDS={'':'1 2 3 4 5 5X 6 6X 7 7X GS','-ace':'A C E H FS','-bdfm':'B D F FX M','-g':'G','-jz':'J Z','-nqrw':'N Q R W','-l':'L','-si':'SI'};
const BASE='https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/';
let X;                                   // the dataset
NY.live={};                              // feed -> {at, horizon:{route:sec}, trips:[]}
NY.load=async()=>{X=NY.X=await (await fetch('data.json')).json();
  X.ix=new Map(X.S.map((s,i)=>[s.i,i]));X.ri=new Map(X.R.map((r,i)=>[r[0],i]));
  X.cx=new Map();X.S.forEach((s,i)=>{(X.cx.get(s.c)||X.cx.set(s.c,[]).get(s.c)).push(i)});
  // Penn Station and Grand Central are several stations each: treat each group as one start or end
  X.pen=X.GR[0];X.sib=c=>X.GR.find(g=>g.includes(c))||[c];
  X.tr=X.S.map(()=>[]);X.T.forEach(([a,b,s,o])=>X.tr[a].push([b,s,o]));
  X.P.forEach(p=>{let t=0;const A=[0],D=[0];for(const w of p[1].split(' '))w[0]=='d'?(D[D.length-1]+=+w.slice(1),t+=+w.slice(1)):(t+=+w,A.push(t),D.push(t));p.A=A.map(v=>v*10);p.D=D.map(v=>v*10);
    p.st=p[2].map(([s,...g])=>{let u=0;return[s,g.map(v=>(u+=v)*10)]})});
  return X};
// New York clock, whatever zone the phone is in
const fmt=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',hourCycle:'h23',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'});
const parts=t=>Object.fromEntries(fmt.formatToParts(new Date(t*1000)).map(p=>[p.type,+p.value]));
// service day starts at noon minus 12h
NY.day=(t,off=0)=>{const p=parts(t),n=new Date(Date.UTC(p.year,p.month-1,p.day+off,17));let e=n/1000;e+=(12-parts(e).hour)*3600;
  return{zero:e-43200,ymd:n.toISOString().slice(0,10).replace(/-/g,''),dow:n.getUTCDay()}};
NY.at=(t,hm)=>{const[h,m]=hm.split(':').map(Number);return NY.day(t).zero+h*3600+m*60};
const runs=(c,d)=>c[4].includes(d.ymd)?false:c[3].includes(d.ymd)||(c[0][d.dow]=='1'&&d.ymd>=c[1]&&d.ymd<=c[2]);
// ---- tiny protobuf reader
const td=new TextDecoder;
function pb(b){const o={};let i=0;const vi=()=>{let r=0,m=1,x;do{x=b[i++];r+=(x&127)*m;m*=128}while(x&128);return r};
  while(i<b.length){const k=vi(),f=Math.floor(k/8),w=k&7;let v;if(w==0)v=vi();else if(w==2){const n=vi();v=b.subarray(i,i+n);i+=n}else if(w==5){v=0;i+=4}else if(w==1){v=0;i+=8}else throw Error('pb');(o[f]||(o[f]=[])).push(v)}return o}
const S1=(o,f)=>o[f]?td.decode(o[f][0]):'',M1=(o,f)=>o[f]?pb(o[f][0]):{};
NY.decode=(buf,feed)=>{const m=pb(new Uint8Array(buf)),h=M1(m,1),at=(h[3]||[0])[0],hor={};
  for(const p of M1(h,1001)[2]||[]){const q=pb(p);hor[S1(q,1)]=(M1(q,2)[2]||[at+1800])[0]}
  for(const r of FEEDS[feed].split(' '))hor[r]=hor[r]||at+1800;
  const trips=[];
  for(const e of m[2]||[]){const E=pb(e);if(!E[3])continue;const u=M1(E,3),t=M1(u,1),n=M1(t,1001),st=[],a=[],d=[],k=[];let D='';
    for(const s of u[2]||[]){const z=pb(s),id=S1(z,4),i=X.ix.get(id.slice(0,-1));if(i==null)continue;
      const ar=(M1(z,2)[2]||[0])[0],de=(M1(z,3)[2]||[0])[0],y=M1(z,1001);D=D||id.slice(-1);st.push(i);a.push(ar||de);d.push(de||ar);k.push(S1(y,2)||S1(y,1))}
    const r=X.ri.get(S1(t,5));if(st.length&&r!=null)trips.push({r,D,st,a,d,k,id:S1(t,1)+S1(t,3),key:X.R[r][0][0]+D+S1(t,3)+Math.round(parseInt(S1(t,1))*.6/30),live:1,sure:n[2]?n[2][0]:1})}
  return{at,hor,trips}};
NY.fetchLive=async()=>{const r=await Promise.allSettled(Object.keys(FEEDS).map(async f=>{const c=new AbortController,x=setTimeout(()=>c.abort(),9000);
    try{const q=await fetch(BASE+'nyct%2Fgtfs'+f,{signal:c.signal,cache:'no-store'});if(!q.ok)throw Error(q.status);NY.live[f]=NY.decode(await q.arrayBuffer(),f)}finally{clearTimeout(x)}}));
  NY.memo=null;return r.filter(x=>x.status=='fulfilled').length};
// LIRR and Metro-North share one shape; trains are matched to the timetable by train number
const RAIL={L:'lirr%2Fgtfs-lirr',M:'mnr%2Fgtfs-mnr'};
const mid=i=>Math.hypot((X.S[i].la-40.752)*111,(X.S[i].lo+73.985)*84);
NY.decodeRail=(buf,op)=>{const m=pb(new Uint8Array(buf)),at=(M1(m,1)[3]||[0])[0],trips=[],gone=[];
  for(const e of m[2]||[]){const E=pb(e);if(!E[3])continue;const u=M1(E,3),t=M1(u,1),no=op=='M'?S1(E,1):S1(t,1).split('_').pop(),key=op+no+S1(t,3);if((t[4]||[0])[0]==3){gone.push(key);continue}
    const st=[],a=[],d=[];for(const s of u[2]||[]){const z=pb(s),i=X.ix.get('~'+op+S1(z,4));if(i==null||(z[5]||[0])[0]==1)continue;const ar=(M1(z,2)[2]||[0])[0],de=(M1(z,3)[2]||[0])[0];if(!(ar||de))continue;st.push(i);a.push(ar||de);d.push(de||ar)}
    const r=X.ri.get('~'+op+S1(t,5));if(st.length>1&&r!=null)trips.push({r,D:mid(st[st.length-1])<mid(st[0])?'N':'S',st,a,d,id:op+S1(t,1)+S1(t,3),key,no,live:1,sure:1})}
  return{at,hor:{},trips,gone,rail:1}};
NY.fetchRail=async()=>{const r=await Promise.allSettled(Object.entries(RAIL).map(async([op,p])=>{const c=new AbortController,x=setTimeout(()=>c.abort(),9000);
    try{const q=await fetch(BASE+p,{signal:c.signal,cache:'no-store'});if(!q.ok)throw Error(q.status);NY.live['~'+op]=NY.decodeRail(await q.arrayBuffer(),op)}finally{clearTimeout(x)}}));NY.memo=null;return r.filter(x=>x.status=='fulfilled').length};
NY.fetchAlerts=async()=>{const now=Date.now()/1000,o=[];for(const[file,pre]of[['subway',''],['lirr','~L'],['mnr','~M']]){let j;try{j=await(await fetch(BASE+'camsys%2F'+file+'-alerts.json')).json()}catch(e){if(!pre)throw e;continue}
  for(const e of j.entity||[]){const a=e.alert;if(!a)continue;const P=a.active_period||[];const p=P.find(p=>(p.end||9e12)>now);if(P.length&&!p)continue;
    const tx=x=>((x&&x.translation||[]).find(t=>t.language=='en')||{}).text||'';
    o.push({h:tx(a.header_text),d:tx(a.description_text).slice(0,700),k:(a['transit_realtime.mercury_alert']||{}).alert_type||'',s:p?p.start||0:0,e:p?p.end||0:0,
      r:[...new Set(a.informed_entity.map(x=>x.route_id&&pre+x.route_id).filter(Boolean))],p:[...new Set(a.informed_entity.map(x=>x.stop_id).filter(Boolean))]})}}
  return o.sort((a,b)=>a.s-b.s)};
// ---- elevators: live outages, and whether a platform side is step-free right now
NY.out={at:0,m:{},next:{}};
const when=x=>{const m=/(\d+)\/(\d+)\/(\d+) (\d+):(\d+):\d+ (AM|PM)/.exec(x||'');if(!m)return 0;const h=m[4]%12+(m[6]=='PM'?12:0);return NY.day(Date.UTC(+m[3],m[1]-1,+m[2],17)/1000).zero+h*3600+m[5]*60};
NY.fetchOut=async()=>{const j=await(await fetch(BASE+'nyct%2Fnyct_ene.json',{cache:'no-store'})).json(),o={at:Date.now()/1000,m:{},next:{}};
  for(const x of j){const v={w:x.reason,b:when(x.estimatedreturntoservice),s:when(x.outagedate)};if(x.isupcomingoutage=='Y'){if(!o.next[x.equipment]||v.s<o.next[x.equipment].s)o.next[x.equipment]=v}else o.m[x.equipment]=v}NY.out=o;NY.accM=null;return o};
NY.isOut=(id,t=Date.now()/1000)=>{const o=NY.out.m[id];if(o&&t-NY.out.at<86400&&(!o.b||o.b>t||t-NY.out.at<3600))return o;const n=NY.out.next[id];return n&&n.s<=t&&n.b>t?n:null};
const lm=(l,i)=>{for(let k=0;k<l[6].length;k+=2)if(l[6][k]==i)return l[6][k+1];return 0};
const all=/rest of (the )?complex|all lines/i;
// elevators (or escalators) that serve station i, direction D. street: can start at the sidewalk
NY.lifts=(i,D,type='EL',ada=true)=>{const c=X.S[i].c,b=D=='N'?1:D=='S'?2:3;const L=X.L.filter(l=>l[1]==type&&l[2]==c&&(!ada||type=='ES'||l[5]));
  let hit=L.filter(l=>lm(l,i)&b),st=hit.filter(l=>l[7].includes('S')),pl=hit.filter(l=>!st.includes(l));
  if(!st.length)st=L.filter(l=>l[7].includes('S')&&(all.test(l[3])||lm(l,i)));if(type=='EL'&&!hit.length&&!st.length)st=L.filter(l=>l[7].includes('S'));
  return{st,pl}};
// stations where you told the app the elevator is broken, for the next 3 hours
NY.bad={};
NY.markBad=c=>{NY.bad[c]=Date.now()/1000+10800;NY.accM=null};
// 1 yes, 0 never, -1 broken now. r: route, since platforms for different lines have their own elevators
NY.acc=(i,D,r)=>{const M=NY.accM||(NY.accM={}),k=i+D+(r??'');if(M[k]!=null)return M[k];const s=X.S[i],b=D=='N'?1:2;if(!(s.x&b)&&!(s.a==1))return M[k]=0;
  if((NY.bad[s.c]||0)>Date.now()/1000)return M[k]=-1;const{st,pl}=NY.lifts(i,D);if(st.length&&st.every(l=>NY.isOut(l[0])))return M[k]=-1;
  if(st.some(l=>l[7].includes('P')&&(lm(l,i)&b)&&!NY.isOut(l[0])))return M[k]=1;
  const dead=n=>pl.some(l=>l[7].includes('P')&&!l[10]&&NY.isOut(l[0])&&(!l[12]||l[12].includes(n)));
  if(r!=null)return M[k]=dead(X.R[r][0][0])?-1:1;const v=s.r.map(dead);return M[k]=v.length&&v.every(x=>x)?-1:1};
NY.broken=c=>X.cx.get(c).some(i=>['N','S'].some(D=>NY.acc(i,D)==-1||NY.acc(i,D)==1&&X.S[i].r.some(n=>{const q=X.ri.get(n);return q!=null&&NY.acc(i,D,q)==-1})));
NY.hasAcc=c=>X.sib(c).some(q=>X.cx.get(q).some(i=>NY.acc(i,'N')==1||NY.acc(i,'S')==1));
const spM={};
const samePlat=(i,a,b)=>spM[i+a+b]??(spM[i+a+b]=(()=>{const p=NY.plat(i,a).me,q=NY.plat(i,b).me;return p.length==1&&q.length==1&&p[0]==q[0]&&!!(p[0].e.L&&p[0].e.R)})());
// front/middle/back for the elevator you need when getting off
NY.liftCar=(i,D)=>{const m=NY.plat(i,D).me;if(m.length!=1)return null;const v=m[0].l||[];let f=v.length==1?v[0]:null;
  if(f==null){const l=NY.lifts(i,D).st.find(l=>l[8]&&l[7].includes('P'));if(!l)return null;const p=m[0],a=M(l[8],l[9]),c=M(...p.c);f=((a[0]-c[0])*p.x[0]+(a[1]-c[1])*p.x[1])/(p.L/2);if(Math.abs(f)>1.6)return null}
  if(D=='S')f=-f;return f>.33?'front':f<-.33?'back':'middle'};
NY.liveAge=()=>{const a=Object.values(NY.live).filter(f=>!f.rail).map(f=>f.at);return a.length?Date.now()/1000-Math.min(...a):1/0};
// ---- every train between t-3h and t+4h, live where we have it
NY.trains=t=>{const key=Math.floor(t/300);if(NY.memo&&NY.memo.key==key)return NY.memo.v;
  const now=Date.now()/1000,hor={},out=[],seen=new Set;
  for(const f of Object.values(NY.live))if(now-f.at<1200){for(const r in f.hor)hor[X.ri.get(r)]=f.hor[r];for(const k of f.gone||[])seen.add(k);for(const x of f.trips){seen.add(x.key);if(x.d[x.d.length-1]>t-60)out.push(x)}}
  for(const off of[-1,0,1]){const d=NY.day(t,off),on=X.cal.map(c=>runs(c,d));
    for(const p of X.P){const q=X.Q[p[0]],h=hor[q[0]]||0,len=p.A[p.A.length-1],op=X.R[q[0]][5];
      for(let e=0;e<p.st.length;e++){const[s,ts]=p.st[e];if(!on[s])continue;for(let y=0;y<ts.length;y++){const z=ts[y],u=d.zero+z,no=p[3]?p[3][e][y]:'';if(no&&seen.has(op+no+d.ymd)||u+len<t||u>t+14400||u<h||h&&seen.has(X.R[q[0]][0][0]+q[1]+d.ymd+Math.round(z/30)))continue;
        out.push({r:q[0],D:q[1],h:q[2],st:q[3],A:p.A,Dp:p.D,u,no,q:p[0]})}}}}
  for(const x of out)if(!x.a){x.a=x.A.map(v=>v+x.u);x.d=x.Dp.map(v=>v+x.u)}
  const g=new Map;for(const x of out){const k=x.r+x.D+x.st.join();(g.get(k)||g.set(k,[]).get(k)).push(x)}
  const v=[...g.values()].map(T=>({r:T[0].r,D:T[0].D,st:T[0].st,T:T.sort((a,b)=>a.d[a.d.length-1]-b.d[b.d.length-1])}));
  NY.memo={key,v};return v};
NY.head=x=>x.h||X.S[x.st[x.st.length-1]].n;
// ---- route search, by number of trains (RAPTOR)
function search(from,to,t,ban,sf){const L=NY.trains(t),n=X.S.length,INF=1/0,ds=X.sib(to),dst=ds.flatMap(c=>X.cx.get(c)),K=4;
  let tau=Array(n).fill(INF);for(const c of X.sib(from))for(const i of X.cx.get(c))tau[i]=t;
  const okBoard=(p,i,D,r)=>{if(!p||p.w!=null)return NY.acc(i,D,r)==1;const q=p.x.D;return samePlat(i,q,D)||NY.acc(i,q,p.x.r)==1&&NY.acc(i,D,r)==1};
  const p0=Array(n).fill(null);for(const c of X.sib(from))for(const i of X.cx.get(c))for(const[b,s,o]of X.tr[i])if(o>=2&&t+s<tau[b]){tau[b]=t+s;p0[b]={k:0,w:i,s,o}}
  const best=tau.slice(),par=[p0],rp=[Array(n).fill(null)],res=[];
  let bd=INF;
  for(let k=1;k<=K;k++){const nt=tau.slice(),P=par[k-1].slice(),R=rp[k-1].slice(),imp=new Set;
    for(const l of L){if(ban&&ban.has(l.r))continue;let c=null,bi=0;const s=l.st;
      for(let j=0;j<s.length;j++){const i=s[j];
        if(c&&c.a[j]<Math.min(best[i],bd)&&j>bi&&(!sf||NY.acc(i,l.D,l.r)==1||(!ds.includes(X.S[i].c)&&(samePlat(i,l.D,l.D)||samePlat(i,l.D,l.D=='N'?'S':'N'))))){nt[i]=best[i]=c.a[j];P[i]=R[i]={k,x:c,bi,j};imp.add(i);if(ds.includes(X.S[i].c))bd=Math.min(bd,c.a[j])}
        if(j<s.length-1&&tau[i]<INF&&(!sf||okBoard(par[k-1][i],i,l.D,l.r))){const rdy=tau[i]+(k>1?60:0);if(!c||c.d[j]>rdy){for(const x of l.T)if(x.d[j]>=rdy){if(!c||x.d[j]<c.d[j]){c=x;bi=j}break}}}}}
    for(const i of [...imp]){if(sf&&NY.acc(i,R[i].x.D,R[i].x.r)!=1)continue;const a=R[i].x.a[R[i].j]+(sf?120:0);for(const[b,s,o]of X.tr[i])if(a+s<best[b]){nt[b]=best[b]=a+s;P[b]={k,w:i,s,o}}}
    par.push(P);rp.push(R);tau=nt;
    let e=null;for(const i of dst){if(R[i]&&R[i].k==k&&(!e||R[i].x.a[R[i].j]<e[1]))e=[i,R[i].x.a[R[i].j]];const w=P[i];if(w&&w.w!=null&&w.k==k&&w.o>=2&&R[w.w]&&R[w.w].k==k&&!ds.includes(X.S[w.w].c)&&(!e||tau[i]<e[1]))e=[w.w,tau[i],[w.w,i,w.s,w.o]]}
    if(e&&!res.some(r=>r.arr<=e[1])){const legs=[];let i=e[0],p=R[i];
      while(p){const x=p.x;legs.unshift({r:x.r,no:x.no||'',D:x.D,h:NY.head(x),st:x.st.slice(p.bi,p.j+1),a:x.a.slice(p.bi,p.j+1),d:x.d.slice(p.bi,p.j+1),k:x.k?x.k.slice(p.bi,p.j+1):null,live:x.live||0,id:x.id||'',beyond:x.st[p.j+1]});
        i=x.st[p.bi];if(p.k==1){const q=p0[i];if(q)legs[0].walk=[q.w,q.s,q.o];break}let q=par[p.k-1][i];if(!q)break;
        if(q.w!=null){legs[0].walk=[q.w,q.s,q.o];q=rp[q.k][q.w]}p=q}
      res.push({legs,arr:e[1],dep:legs[0].d[0]-(legs[0].walk?legs[0].walk[1]:0),ew:e[2]||null})}}
  return res}
NY.plan=(from,to,t,sf,ban)=>{const all=[...search(from,to,t,ban,sf)];
  if(all.length){for(const j of all.slice(0,2))all.push(...search(from,to,t,new Set([j.legs[0].r,...(ban||[])]),sf));all.push(...search(from,to,Math.min(...all.map(j=>j.dep))+45,ban,sf))}
  const m=new Map;for(const j of all){j.sig=j.legs.map(l=>l.r+l.D+X.S[l.st[0]].c).join('-');const o=m.get(j.sig);if(!o||j.arr<o.arr)m.set(j.sig,j)}
  const cost=j=>j.arr+240*(j.legs.length-1)-(j.dep-t)*.1;const A=[...m.values()],v=A.filter(j=>!A.some(o=>o!=j&&o.dep>=j.dep&&o.arr<=j.arr&&o.legs.length<=j.legs.length&&(o.dep>j.dep||o.arr<j.arr||o.legs.length<j.legs.length))).sort((a,b)=>cost(a)-cost(b));
  return v.filter(j=>cost(j)<cost(v[0])+1500).slice(0,4)};
// latest trip that still arrives by t
NY.arrive=(from,to,t,sf)=>{let best=[];const seen=new Set;for(let back=20;back<=240;back+=back<90?8:15){const v=NY.plan(from,to,t-back*60,sf).filter(j=>j.arr<=t);for(const j of v){const k=j.sig+Math.round(j.dep/60);if(!seen.has(k)){seen.add(k);best.push(j)}}if(best.length>=3&&back>40)break}
  return best.sort((a,b)=>(b.dep-240*b.legs.length)-(a.dep-240*a.legs.length)).filter((j,k,a)=>a.findIndex(o=>o.sig==j.sig)==k).slice(0,4)};
NY.outdoor=j=>j.legs.reduce((s,l)=>s+(l.walk&&(l.walk[2]==1||l.walk[2]==2)?l.walk[1]:0),0)+(j.ew&&j.ew[3]==2?j.ew[2]:0);
// how crowded the stations you wait in usually are, 0-9 weighted by station size
NY.crowd=j=>{let s=0,n=0;for(const l of j.legs){const c=X.S[l.st[0]].c,b=NY.busy(c,l.d[0]);if(!b)continue;s+=b.now*Math.log10(10+(X.BZ[c][3]||0));n++}return n?s/n:null};
// last train of the night from any of these stations to another, and the first one after it
NY.lastTrain=(from,to,t)=>{const d=NY.day(t),h=(t-d.zero)/3600,end=(h<4?d.zero:d.zero+86400)+4*3600,o=[];
  for(const c of X.sib(from))for(const i of X.cx.get(c))for(const e of X.sib(to).flatMap(c=>X.cx.get(c)))for(const D of['N','S'])for(let q=t;q<end;q+=10800)for(const x of NY.deps(i,D,q,e,80))if(x.t<end)o.push(x);
  o.sort((a,b)=>a.t-b.t);const u=o.filter((x,k)=>!k||x.t!=o[k-1].t);if(!u.length)return null;const z=u[u.length-1];return{last:z,before:u.slice(-4,-1),gap:u.length>1?z.t-u[u.length-2].t:0}};
// trains leaving station i in direction D (optionally only ones that also stop at j)
NY.deps=(i,D,t,j,max=6)=>{const o=[];for(const l of NY.trains(t)){if(l.D!=D)continue;const p=l.st.indexOf(i);if(p<0||p==l.st.length-1)continue;if(j!=null&&l.st.indexOf(j)<=p)continue;
    for(const x of l.T)if(x.d[p]>=t-20)o.push({r:l.r,t:x.d[p],h:NY.head(x),live:x.live,no:x.no||'',trk:x.k&&x.k[p],away:x.live?p:null,near:x.live&&p?x.st[0]:null,arr:j!=null?x.a[l.st.indexOf(j)]:0,x,p})}
  return o.sort((a,b)=>a.t-b.t).slice(0,max)};
// ---- platforms and exits
const M=(la,lo)=>[(lo+73.95)*84390,(la-40.73)*111050];NY.xy=M;
NY.comp=(x,y)=>['north','northeast','east','southeast','south','southwest','west','northwest'][Math.round(((Math.atan2(x,y)*180/Math.PI)+360)%360/45)%8];
NY.nj=i=>X.S[i].i[0]=='~';
// who runs it: '' subway, NJ, L LIRR, M Metro-North, P PATH, F ferry, J AirTrain JFK, E AirTrain Newark
NY.op=r=>X.R[r][0][0]!='~'?'':X.R[r][5]||'NJ';
NY.plat=(i,D)=>{const all=X.F.filter(p=>p.s==i),me=all.filter(p=>p.e.L==D||p.e.R==D),O=D=='N'?'S':'N',u=X.nv[i];
  const sh=me.filter(p=>p.e.L==O||p.e.R==O),own=me.filter(p=>!sh.includes(p));let kind=!me.length?'none':sh.length&&!own.length?'shared':own.length&&!sh.length?(own.some(p=>p.e.L==D&&p.e.R==D)?'both':'own'):'mixed';
  let edge='';if(sh.length){const R=sh[0].e.R==D;edge=NY.comp(R?u[1]:-u[1],R?-u[0]:u[0])}
  const ds=new Set;for(const p of me)for(const z of['L','R'])if(p.e[z]==D)ds.add((z=='L')==(D=='N')?'right':'left');
  return{kind,edge,me,door:ds.size==1?[...ds][0]:'',n:me.length}};
NY.mask=(e,i)=>{for(let k=0;k<e[6].length;k+=2)if(e[6][k]==i)return e[6][k+1];return 0};
// entrances of a complex judged for station i, direction D: ok | wrong | unknown
NY.ents=(i,D,exit)=>{const c=X.S[i].c,bit=D=='N'?1:2,o=[];X.E.forEach((e,k)=>{if(X.S[e[0]].c!=c||!(e[4]&(exit?2:1)))return;const m=NY.mask(e,i);
    o.push({k,e,s:m&bit?'ok':m?'wrong':'unknown',guess:e[7]==3,own:e[0]==i})});return o};
NY.car=(i,D,e)=>{const p=NY.plat(i,D).me.sort((a,b)=>b.L-a.L)[0];if(!p||X.S[e[0]].c!=X.S[i].c)return null;const a=M(e[1],e[2]),c=M(...p.c);let f=((a[0]-c[0])*p.x[0]+(a[1]-c[1])*p.x[1])/(p.L/2);if(D=='S')f=-f;return Math.abs(f)>2.2&&e[0]!=i?null:f>.33?'Front':f<-.33?'Back':'Middle'};
// what you will meet at one end of a ride: elevator (1 ok, -1 out, 0 none), escalators [working, out], restroom
NY.feat=(i,D,r)=>{const c=X.S[i].c,es=NY.lifts(i,D,'ES'),E=[...new Set([...es.st,...es.pl])].filter(l=>!l[12]||r==null||l[12].includes(X.R[r][0][0])),o=E.filter(l=>NY.isOut(l[0])).length,el=NY.lifts(i,D);
  return{el:NY.acc(i,D,r)||(el.st.length+el.pl.length&&X.L.some(l=>l[2]==c&&l[1]=='EL'&&!l[5])?2:0),es:[E.length-o,o],wc:!!NY.wc(c)}};
NY.busy=(c,t)=>{const b=X.BZ[c];if(!b)return null;const p=NY.day(t),h=new Date(t*1000).toLocaleString('en-US',{timeZone:'America/New_York',hour:'numeric',hourCycle:'h23'})%24,k=p.dow==6?1:p.dow==0?2:0;return{now:+b[k][h],day:[...b[k]].map(Number),h,k}};
NY.places=q=>X.PL.filter(p=>(' '+p[0].toLowerCase()).includes(' '+q)).sort((a,b)=>b[4]-a[4]||a[0].length-b[0].length).slice(0,6);
// ---- buses: every NYC bus has a ramp or lift, so they fill the gaps between accessible stations
NY.loadBus=async()=>NY.B||(NY.B=await(await fetch('bus.json')).json().then(B=>{for(const p of B.P){let t=0;p[4]=p[4].map(v=>t+=v)}return B}));
NY.bus=(a,b,t)=>{const B=NY.B;if(!B)return[];const A=M(...a),Z=M(...b),nr=(P,m)=>{const o=new Map;B.S.forEach((s,i)=>{const q=M(s[1],s[2]),d=Math.hypot(q[0]-P[0],q[1]-P[1]);if(d<m)o.set(i,d)});return o},na=nr(A,650),nz=nr(Z,650),p=NY.day(t),h=Math.floor((t-p.zero)/3600)%24,k=p.dow==6?1:p.dow==0?2:0,m=new Map;
  for(const x of B.P){const f=x[5][k][h];if(!f)continue;let g=null;for(let i=0;i<x[3].length;i++){const d=na.get(x[3][i]);if(d==null)continue;for(let j=i+1;j<x[3].length;j++){const e=nz.get(x[3][j]);if(e==null)continue;const c=(d+e)*1.3/75+x[4][j]-x[4][i];if(!g||c<g.c)g={c,i,j,d,e}}}
    if(!g)continue;const y=m.get(x[0]);if(y){y.f+=f;if(g.c>=y.g.c)continue}m.set(x[0],{x,g,f:y?y.f:f})}
  return[...m.values()].map(o=>({r:o.x[0],h:o.x[1],col:o.x[2],on:B.S[o.x[3][o.g.i]],off:B.S[o.x[3][o.g.j]],n:o.g.j-o.g.i,ride:o.x[4][o.g.j]-o.x[4][o.g.i],wa:o.g.d*1.3/75,wz:o.g.e*1.3/75,ev:60/o.f,tot:o.g.c+Math.min(30,60/o.f/2)})).sort((a,b)=>a.tot-b.tot).slice(0,3)};
NY.play=(la,lo,n=6)=>{const p=M(la,lo);return X.PG.map(w=>{const q=M(w[1],w[2]);return{w,d:Math.hypot(p[0]-q[0],p[1]-q[1])}}).sort((a,b)=>a.d-b.d).slice(0,n)};
// ---- restrooms
NY.wc=c=>X.WS.find(w=>w[0]==c);
NY.wcOpen=(t=Date.now()/1000)=>{const h=parts(t).hour;return h>=7&&h<19&&h!=12};
NY.wcNear=(la,lo,change,n=6)=>{const p=M(la,lo);return X.WC.filter(w=>!change||w[4]).map(w=>{const q=M(w[2],w[3]);return{w,d:Math.hypot(p[0]-q[0],p[1]-q[1])}}).sort((a,b)=>a.d-b.d).slice(0,n)};
// ---- Citi Bike docks: places are stored, bikes and free docks are live
NY.loadBikes=async()=>NY.K||(NY.K=await(await fetch('bikes.json')).json());
NY.fetchBikes=async()=>{const j=await(await fetch('https://gbfs.citibikenyc.com/gbfs/en/station_status.json',{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'})).json();NY.KL={at:Date.now()/1000,m:new Map(j.data.stations.map(s=>[s.station_id,[+s.num_bikes_available||0,+s.num_ebikes_available||0,+s.num_docks_available||0,s.is_renting&&s.is_installed]]))}};
NY.docks=(la,lo,n=8)=>{const p=M(la,lo);return(NY.K||[]).map(k=>{const q=M(k[1],k[2]);return{k,d:Math.hypot(p[0]-q[0],p[1]-q[1]),v:NY.KL?NY.KL.m.get(k[3]):null}}).sort((a,b)=>a.d-b.d).slice(0,n)};
// ---- weather: one fixed Midtown forecast square for everyone, so your location is never sent
NY.wx={at:0,h:[]};
NY.fetchWx=async()=>{const j=await(await fetch('https://api.weather.gov/gridpoints/OKX/34,44/forecast/hourly',{credentials:'omit',referrerPolicy:'no-referrer'})).json();NY.wx={at:Date.now()/1000,h:j.properties.periods.slice(0,48).map(p=>[Date.parse(p.startTime)/1000,+p.temperature,+(p.probabilityOfPrecipitation?.value||0),String(p.shortForecast).slice(0,60),parseInt(p.windSpeed)||0])};return NY.wx};
NY.wxAt=t=>{if(Date.now()/1000-NY.wx.at>43200)return null;const h=NY.wx.h.find(h=>h[0]<=t&&h[0]+3600>t);return h?{f:h[1],p:h[2],s:h[3],w:h[4],wet:h[2]>=40&&/rain|shower|snow|sleet|storm|drizzle|ice/i.test(h[3]),snow:/snow|sleet|ice/i.test(h[3])}:null};
// ---- what a trip costs. Prices checked Dec 27 2026; NJ Transit's 'inside NJ' fares are not published in one place, so those come back as null
const day=(t)=>{const p=parts(t);return p.year*1e4+p.month*100+p.day};
const FARE_NY={'Secaucus Junction':[5.05,2.25],'Newark Penn Station':[6.3,2.9],'Metropark':[13.05,5.9],'New Brunswick':[17,7.55],'Princeton Junction':[19.5,8.95],'Trenton':[20.35,9.25]};
NY.cost=(L,fam,own={})=>{const o=[],{ad=1,kid=0,tot=0}=fam;let sub=0,path=0,fer=0,air=0,rr=null;
  const city=i=>X.S[i].la>40.49&&X.S[i].la<40.915&&X.S[i].lo<-73.7&&X.S[i].lo>-74.26,add=(n,a,k,w)=>o.push({n,a,k,sum:a==null?null:a*ad+(k??a)*kid,w});
  for(const l of L){const k=NY.op(l.r),a=X.S[l.st[0]],b=X.S[l.st[l.st.length-1]],p=NY.day(l.d[0]),h=(l.d[0]-p.zero)/3600,wk=p.dow%6!=0;
    if(l.stop&&!k)sub=0;if(!k){if(!sub){sub=1;add('Subway',3,3,'Kids under 44 inches ride free')}}
    else if(k=='P'){if(!path){path=1;const v=day(l.d[0])>=20270103?3.5:3.25;add('PATH',v,v,'Kids 5 and under ride free')}}
    else if(k=='F'){if(!fer){fer=1;add('NYC Ferry',5,5,'Kids under 44 inches ride free')}}
    else if(k=='J'){if(!air&&[a,b].some(s=>/^(Jamaica|Howard)/.test(s.n))){air=1;add('AirTrain JFK',8.75,8.75,'Kids under 5 ride free')}}
    else if(k=='E'){add('AirTrain Newark',0,0,'Included in your NJ Transit ticket')}
    else if(k=='NJ'){const ny=a.c==9105?b:b.c==9105?a:null,key='NJ '+[a.n,b.n].sort().join(' - '),f=own[key]||(ny&&FARE_NY[ny.n]),wkd=p.dow%6==0||p.dow==5&&h>=19;add('NJ Transit',f?f[0]:null,f?(wkd&&kid<=2*ad?0:f[1]):null,wkd?'Weekend: up to 2 kids 5 to 11 ride free per adult':'Kids 4 and under ride free');o[o.length-1].key=key}
    else{const ha=(l.a[l.a.length-1]-p.zero)/3600,pk=wk&&(l.D=='N'?ha>=6&&ha<10:h>=16&&h<20||k=='M'&&h>=6&&h<9),key=(k=='L'?'LIRR ':'MNR ')+[a.n,b.n].sort().join(' - ')+(pk?' peak':''),f=own[key]||(city(l.st[0])&&city(l.st[l.st.length-1])?[pk?7.25:5.25,1]:null);if(rr==k)continue;rr=k;add(k=='L'?'LIRR':'Metro-North',f?f[0]:null,f?f[1]:null,'Kids 5 to 17 pay $1 with an adult, under 5 free');o[o.length-1].key=key}}
  return{rows:o,sum:o.some(x=>x.sum==null)?null:o.reduce((s,x)=>s+x.sum,0),known:o.reduce((s,x)=>s+(x.sum||0),0)}};
NY.near=(la,lo)=>{const p=M(la,lo),o=[];for(const[c,m]of X.cx){const d=Math.min(...m.map(i=>{const q=M(X.S[i].la,X.S[i].lo);return Math.hypot(p[0]-q[0],p[1]-q[1])}));o.push([c,d])}return o.sort((a,b)=>a[1]-b[1])};
}
if(typeof module!='undefined')module.exports=NY;
