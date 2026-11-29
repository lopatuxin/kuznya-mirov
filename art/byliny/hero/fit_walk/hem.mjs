// Подол Добрыни: штанины не должны выходить сквозь кафтан в ходьбе. Правит веса кожи glb на месте.
// У модели Tripo низ кафтана над ногой тянется своим бедром на 70–80 %, остальное — другой ногой и тазом,
// а штанина под ним — своим бедром целиком; в шаге штанина обгоняет подол и выходит сквозь него.
// 1. Низ кафтана (видимые точки пояса бёдер, не штаны) отдаёт долю чужого бедра своему: SH, от нуля у
//    пояса (YT) до полной к подолу (YB); середина, где кафтан расходится между ногами, не трогается.
// 2. Внутренние слои (изнанка, подклад, верх штанин под кафтаном) берут веса куска кафтана, который
//    накрывает их снаружи; что ничем не накрыто, но скрыто (не видно ни с одной из 8 сторон в позе
//    привязки), и верх видимых штанин (на FALL от кафтана) — веса ближайших точек кафтана не ниже себя.
// Штаны отличаются по цвету текстуры (коричневый, тёмный), связные куски, доходящие до колен.
// Повторный запуск отказывается: отметка extras.hemFix в сетке. После пересборки модели
// (rig_dobrynya.py rig и walk) запускать снова, из корня репозитория:
//   node art/byliny/hero/fit_walk/hem.mjs games/byliny/models/dobrynya.glb
import fs from 'fs';
import {createRequire} from 'module';
import {loadGlb,globals,v} from './glb.mjs';
const sharp=createRequire(new URL('../../../../tools/art/package.json',import.meta.url))('sharp');
const path=process.argv[2];
const buf=fs.readFileSync(path);const jl=buf.readUInt32LE(12);const J=JSON.parse(buf.slice(20,20+jl));const BIN=20+jl+8;
const mesh=J.meshes[0];if(mesh.extras?.hemFix)throw new Error('подол уже поправлен в '+path);
const pr=mesh.primitives[0];
const SIZE={5126:4,5125:4,5123:2,5121:1};
const view=i=>{const a=J.accessors[i],bv=J.bufferViews[a.bufferView];const n={SCALAR:1,VEC2:2,VEC3:3,VEC4:4}[a.type];const sz=SIZE[a.componentType];
  return {a,n,sz,off:BIN+(bv.byteOffset||0)+(a.byteOffset||0),st:bv.byteStride||n*sz};};
const get=(V,k,c)=>{const o=V.off+k*V.st+c*V.sz;return V.a.componentType===5126?buf.readFloatLE(o):V.sz===4?buf.readUInt32LE(o):V.sz===2?buf.readUInt16LE(o):buf.readUInt8(o);};
const read=i=>{const V=view(i);return [...Array(V.a.count)].map((_,k)=>[...Array(V.n)].map((_,c)=>get(V,k,c)));};
const P=read(pr.attributes.POSITION),UV=read(pr.attributes.TEXCOORD_0),IDX=read(pr.indices).flat();
const VJ=view(pr.attributes.JOINTS_0),VW=view(pr.attributes.WEIGHTS_0);
if(VJ.sz!==1||VW.sz!==4)throw new Error('ожидались JOINTS_0 u8 и WEIGHTS_0 float');
const JO=read(pr.attributes.JOINTS_0),W=read(pr.attributes.WEIGHTS_0);
const joints=J.skins[0].joints.map(n=>J.nodes[n].name);const jid=n=>joints.indexOf('mixamorig:'+n);
const Y0=0.35,Y1=1.1,K=4,PX=0.004,SH=0.8,YT=0.85,YB=0.62,FALL=0.08,HMAX=0.12;
const NV=P.length,NT=IDX.length/3;
// видимость треугольников в позе привязки: буфер номеров, 8 сторон вокруг вертикали
const seen=new Uint8Array(NT),WN=Math.round(1/PX),HN=Math.round(1.76/PX);
for(let s=0;s<8;s++){const c=Math.cos(s*Math.PI/4),sn=Math.sin(s*Math.PI/4);
  const id=new Int32Array(WN*HN).fill(-1),z=new Float32Array(WN*HN).fill(-1e9);
  const pp=P.map(p=>[(p[0]*c-p[2]*sn+0.5)/PX,HN-1-p[1]/PX,p[0]*sn+p[2]*c]);
  for(let t=0;t<NT;t++){const a=pp[IDX[3*t]],b=pp[IDX[3*t+1]],d=pp[IDX[3*t+2]];
    const den=(b[1]-d[1])*(a[0]-d[0])+(d[0]-b[0])*(a[1]-d[1]);if(Math.abs(den)<1e-9)continue;
    const x0=Math.max(0,Math.floor(Math.min(a[0],b[0],d[0]))),x1=Math.min(WN-1,Math.ceil(Math.max(a[0],b[0],d[0])));
    const y0=Math.max(0,Math.floor(Math.min(a[1],b[1],d[1]))),y1=Math.min(HN-1,Math.ceil(Math.max(a[1],b[1],d[1])));
    for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const px=x+0.5,py=y+0.5;
      const l1=((b[1]-d[1])*(px-d[0])+(d[0]-b[0])*(py-d[1]))/den,l2=((d[1]-a[1])*(px-d[0])+(a[0]-d[0])*(py-d[1]))/den,l3=1-l1-l2;
      if(l1<0||l2<0||l3<0)continue;const zz=l1*a[2]+l2*b[2]+l3*d[2],k=y*WN+x;if(zz>z[k]){z[k]=zz;id[k]=t;}}}
  for(const t of id)if(t>=0)seen[t]=1;}
const vis=new Uint8Array(NV);for(let t=0;t<NT;t++)if(seen[t])for(let c=0;c<3;c++)vis[IDX[3*t+c]]=1;
// штаны по цвету текстуры: оттенок 17–50°, не ярче 150 (золото шитья ярче, красное сукно другого оттенка)
const im=J.images[J.textures[J.materials[pr.material].pbrMetallicRoughness.baseColorTexture.index].source];
const ibv=J.bufferViews[im.bufferView];
const tex=await sharp(buf.slice(BIN+(ibv.byteOffset||0),BIN+(ibv.byteOffset||0)+ibv.byteLength)).blur(2).raw().toBuffer({resolveWithObject:true});
const TW=tex.info.width,TH=tex.info.height,CH=tex.info.channels;
const hue=([r,g,b])=>{const mx=Math.max(r,g,b),mn=Math.min(r,g,b);if(mx-mn<8)return -1;const h=mx===r?((g-b)/(mx-mn))%6:mx===g?(b-r)/(mx-mn)+2:(r-g)/(mx-mn)+4;return h*60;};
const trT=new Uint8Array(NT);
for(let t=0;t<NT;t++){const vs=[0,1,2].map(c=>IDX[3*t+c]);const u=vs.reduce((a,v)=>a+UV[v][0],0)/3,w=vs.reduce((a,v)=>a+UV[v][1],0)/3,y=vs.reduce((a,v)=>a+P[v][1],0)/3;
  const o=(Math.min(TH-1,Math.max(0,Math.floor(w*TH)))*TW+Math.min(TW-1,Math.max(0,Math.floor(u*TW))))*CH;const col=[tex.data[o],tex.data[o+1],tex.data[o+2]];
  const h=hue(col);trT[t]=y>0.2&&y<0.8&&h>=17&&h<=50&&Math.max(...col)<150?1:0;}
const vt=new Float32Array(NV),vn=new Float32Array(NV);for(let t=0;t<NT;t++)for(let c=0;c<3;c++){vn[IDX[3*t+c]]++;vt[IDX[3*t+c]]+=trT[t];}
let tv=[...Array(NV)].map((_,i)=>vis[i]&&vn[i]>0&&vt[i]/vn[i]>0.5);
const adj=[...Array(NV)].map(()=>[]);for(let t=0;t<NT;t++)for(let c=0;c<3;c++){const a=IDX[3*t+c],b=IDX[3*t+(c+1)%3];adj[a].push(b);adj[b].push(a);}
const comp=new Int32Array(NV).fill(-1),keep=new Set();
for(let i=0,nc=0;i<NV;i++,nc++){if(!tv[i]||comp[i]>=0)continue;const st=[i];comp[i]=nc;let low=false;
  while(st.length){const x=st.pop();if(P[x][1]<0.5)low=true;for(const y of adj[x])if(tv[y]&&comp[y]<0){comp[y]=nc;st.push(y);}}if(low)keep.add(nc);}
tv=tv.map((x,i)=>x&&keep.has(comp[i]));
const body=new Set(['Hips','Spine','LeftUpLeg','RightUpLeg'].map(jid));
const dom=i=>JO[i][W[i].indexOf(Math.max(...W[i]))];
// 1. низ кафтана к своему бедру
const Li=jid('LeftUpLeg'),Ri=jid('RightUpLeg');
const WS=W.map(x=>x.slice()),JS=JO.map(x=>x.slice());
for(let i=0;i<NV;i++){if(!vis[i]||tv[i]||P[i][1]>YT||P[i][1]<Y0||!body.has(dom(i)))continue;
  let a=0,b=0;for(let c=0;c<4;c++){if(JO[i][c]===Li)a+=W[i][c];if(JO[i][c]===Ri)b+=W[i][c];}if(a+b<0.05)continue;
  const s=Math.min(1,(YT-P[i][1])/(YT-YB)),cc=Math.min(1,Math.abs(a-b)/(a+b)/0.4),mv=SH*s*cc*Math.min(a,b);
  const mj=a>b?Li:Ri,mn=a>b?Ri:Li;let need=mv;
  for(let c=0;c<4;c++)if(JS[i][c]===mn){const d=Math.min(need,WS[i][c]);WS[i][c]-=d;need-=d;}
  let k=JS[i].indexOf(mj);if(k<0){k=WS[i].indexOf(Math.min(...WS[i]));if(WS[i][k]>0)continue;JS[i][k]=mj;}
  WS[i][k]+=mv-need;}
// 2. внутренние слои — веса кафтана, накрывающего снаружи: луч от оси таза через точку, по горизонтали
//    или, у края подола, наклонно вверх,
//    самый дальний встреченный видимый кусок кафтана не дальше HMAX; скрытая точка берёт его веса целиком,
//    видимая — так же до HMAX/2, дальше всё меньше. Не накрытые скрытые точки и верх штанин под подолом (на FALL
//    от кафтана) берут веса ближайших точек кафтана не ниже себя.
const cover=[];for(let t=0;t<NT;t++){if(!seen[t])continue;const vs=[0,1,2].map(c=>IDX[3*t+c]);
  if(vs.some(v=>tv[v]||!body.has(dom(v))))continue;const y=(P[vs[0]][1]+P[vs[1]][1]+P[vs[2]][1])/3;if(y>Y0-0.1&&y<Y1+0.1)cover.push(vs);}
const g=loadGlb(path);const hips=globals(g,g.rest,g.idx('Armature'))[g.idx('mixamorig:Hips')].p;
const hit=(p,d)=>{let best=null;for(const vs of cover){const [a,b,c]=vs.map(v=>P[v]);const e1=v.sub(b,a),e2=v.sub(c,a),h=v.cross(d,e2),det=v.dot(e1,h);
  if(Math.abs(det)<1e-12)continue;const s=v.sub(p,a),u=v.dot(s,h)/det;if(u<0||u>1)continue;const qq=v.cross(s,e1),w=v.dot(d,qq)/det;if(w<0||u+w>1)continue;
  const t=v.dot(e2,qq)/det;if(t>1e-4&&(!best||t<best.t))best={t,vs,bc:[1-u-w,u,w]};}return best;};
const outer=(p,d)=>{let far=null,qp=p;for(let k=0;k<4;k++){const h=hit(qp,d);if(!h)break;const t=(far?far.t:0)+h.t;if(t>HMAX)break;far={t,vs:h.vs,bc:h.bc};qp=v.add(qp,v.scale(d,h.t));}return far;};
const coat=[...Array(NV).keys()].filter(i=>vis[i]&&!tv[i]&&P[i][1]>Y0-0.1&&P[i][1]<Y1+0.1&&body.has(dom(i)));
const W2=WS.map(x=>x.slice()),J2=JS.map(x=>x.slice());let covered=0,hidden=0,trousers=0;
const put=(i,acc)=>{const top=Object.entries(acc).sort((a,b)=>b[1]-a[1]).slice(0,4);const tt=top.reduce((a,e)=>a+e[1],0);
  for(let c=0;c<4;c++){J2[i][c]=top[c]?+top[c][0]:0;W2[i][c]=top[c]?top[c][1]/tt:0;}};
for(let i=0;i<NV;i++){const p=P[i];if(p[1]<Y0||p[1]>Y1||!body.has(dom(i)))continue;const hid=!vis[i];
  const r=[p[0]-hips[0],0,p[2]-hips[2]],rl=Math.hypot(r[0],r[2]);let h=null;
  if(rl>0.02)for(const up of [0,0.4,0.8]){h=outer(p,v.norm([r[0]/rl,up,r[2]/rl]));if(h&&h.t<=HMAX)break;h=null;}
  if(h){const f=hid?1:Math.min(1,2*(1-h.t/HMAX)),acc={};
    h.vs.forEach((j,k)=>{for(let c=0;c<4;c++)if(WS[j][c])acc[JS[j][c]]=(acc[JS[j][c]]||0)+f*h.bc[k]*WS[j][c];});
    for(let c=0;c<4;c++)if(WS[i][c])acc[JS[i][c]]=(acc[JS[i][c]]||0)+(1-f)*WS[i][c];put(i,acc);covered++;continue;}
  if(!hid&&!tv[i])continue;
  const nb=coat.filter(j=>P[j][1]>=p[1]-0.005).map(j=>[v.len(v.sub(p,P[j])),j]).sort((a,b)=>a[0]-b[0]).slice(0,K);
  if(!nb.length)continue;const f=hid?1:Math.max(0,1-nb[0][0]/FALL);if(f<=0)continue;if(hid)hidden++;else trousers++;
  const acc={};const s=nb.reduce((a,[d])=>a+1/(d+1e-4),0);
  for(const [d,j] of nb)for(let c=0;c<4;c++)if(WS[j][c])acc[JS[j][c]]=(acc[JS[j][c]]||0)+f*WS[j][c]/(d+1e-4)/s;
  for(let c=0;c<4;c++)if(W[i][c])acc[JO[i][c]]=(acc[JO[i][c]]||0)+(1-f)*W[i][c];put(i,acc);}
let changed=0;
for(let i=0;i<NV;i++){if(W2[i].every((w,c)=>w===W[i][c]&&J2[i][c]===JO[i][c]))continue;changed++;
  for(let c=0;c<4;c++){buf.writeUInt8(J2[i][c],VJ.off+i*VJ.st+c);buf.writeFloatLE(W2[i][c],VW.off+i*VW.st+c*4);}}
// отметка в JSON: длина куска JSON кратна 4, добивается пробелами
mesh.extras={...mesh.extras,hemFix:1};let jsb=Buffer.from(JSON.stringify(J));jsb=Buffer.concat([jsb,Buffer.alloc((4-jsb.length%4)%4,0x20)]);
const rest=buf.slice(20+jl);const head=Buffer.alloc(20);head.writeUInt32LE(0x46546C67,0);head.writeUInt32LE(2,4);
head.writeUInt32LE(20+jsb.length+rest.length,8);head.writeUInt32LE(jsb.length,12);head.writeUInt32LE(0x4E4F534A,16);
fs.writeFileSync(path,Buffer.concat([head,jsb,rest]));
console.log(JSON.stringify({changed,covered,hidden,trousers,trouserVerts:tv.filter(Boolean).length}));
