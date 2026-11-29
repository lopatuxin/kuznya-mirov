// Подгонка ходьбы Добрыни («ходьба_героя») поверх клипа «Ходьба» модели dobrynya.glb.
// Руки: поза строится от позы привязки сетки (A-поза), а не от догадок об осях. Плечо приводится к телу
// (отвод ABD от вертикали) с внутренним разворотом ROLL, локоть сгибается вокруг своей оси сгиба из позы
// привязки (FLEX0 + FLEXF в махе вперёд), разворот ладони к бедру (с наклоном назад PALM_BACK) делится
// между предплечьем (PE_SHARE) и кистью, кисть чуть согнута к ладони (WFLEX). Сторона ладони берётся
// из сгиба пальцев клипа. Мах AMP в противофазе одноимённой ноге (первая гармоника хода колена).
// Пальцы: от прямой позы привязки, сгиб CURL, веер и большой палец сведены. Ноги — legfix.mjs. Поправки — тройки XYZ движка (euler_quat), справа
// к локальному повороту клипа: поправка = клип⁻¹ · нужный локальный поворот.
// Запуск из корня репозитория (без последнего аргумента — только отчёт):
//   node art/byliny/hero/fit_walk/fit.mjs games/byliny/models/dobrynya.glb games/byliny/motions.json write
// Параметры можно переопределить: FIT='{"abd":16}' в окружении.
import fs from 'fs';
import {loadGlb,locals,globals,q,v} from './glb.mjs';
import {legCorrections} from './legfix.mjs';
const [,, glbPath, motionsPath, write] = process.argv;
const g=loadGlb(glbPath);const root=g.idx('Armature');
const P=JSON.parse(process.env.FIT||'{}');
const ABD=P.abd??14, AMP=P.amp??18, FLEX0=P.flex0??12, FLEXF=P.flexf??8, ROLL=P.roll??20, PALM_BACK=P.palmBack??15, PE_SHARE=P.peShare??0.4, WFLEX=P.wflex??6, KEYS=P.keys??16;
const CURL=P.curl??{Index:[12,22,10],Middle:[16,26,12],Ring:[20,30,14],Pinky:[24,32,14],Thumb:[0,12,10]};
const SPREAD_CUT=P.spreadCut??0.5, THUMB_IN=P.thumbIn??0.35;
const D2R=Math.PI/180;
const B=globals(g,g.rest,root);
const id=n=>g.idx('mixamorig:'+n);
const out={};const report={};
// leg phase
const S=64;
function harmonic(arr){let re=0,im=0;arr.forEach((a,i)=>{re+=a*Math.cos(2*Math.PI*i/arr.length);im-=a*Math.sin(2*Math.PI*i/arr.length);});return{phase:Math.atan2(im,re),amp:2*Math.hypot(re,im)/arr.length};}
const poses=[...Array(S)].map((_,i)=>globals(g,locals(g,i/S),root));
for(const side of ['Left','Right']){
  const s=B[id(side+'Arm')].p[0]>0?1:-1;
  const legZ=poses.map(G=>G[id(side+'Leg')].p[2]-G[id(side+'UpLeg')].p[2]);
  const leg=harmonic(legZ);
  const [iSh,iUp,iFo,iHa]=['Shoulder','Arm','ForeArm','Hand'].map(n=>id(side+n));
  const Bsh=B[iSh].r,Bup=B[iUp].r,Bfo=B[iFo].r,Bha=B[iHa].r;
  const dUp=v.norm(v.sub(B[iFo].p,B[iUp].p)), dFo=v.norm(v.sub(B[iHa].p,B[iFo].p)), dHa=q.rot(Bha,[0,1,0]);
  // palm normal in bind from finger curl of clip
  const C=poses[0];const loc=(G,n)=>q.rot(q.inv(G[iHa].r),v.sub(G[id(side+n)].p,G[iHa].p));
  const fdir=v.norm(loc(B,'HandMiddle1'));let curl=v.sub(loc(C,'HandMiddle3'),loc(B,'HandMiddle3'));curl=v.norm(v.sub(curl,v.scale(fdir,v.dot(curl,fdir))));
  const nPalmB=q.rot(Bha,curl);
  let hinge=v.norm(v.cross(dUp,dFo)); // forward flex hinge
  // sign: + flex must move forearm toward +Z
  const flexSign=q.rot(q.axis(hinge,0.2),dFo)[2]>dFo[2]?1:-1;
  const proSign=(axis)=>{const t=q.rot(q.axis(axis,0.2),nPalmB);return t[2]<nPalmB[2]?1:-1;}; // pronation turns palm from forward to back
  const target0=[s*Math.sin(ABD*D2R),-Math.cos(ABD*D2R),0];
  const Rroll=q.axis(dUp,proSign(dUp)*ROLL*D2R);
  const Ralign=q.mul(q.between(dUp,target0),Rroll);
  const flexAt=th=>FLEX0+FLEXF*Math.max(0,th/AMP);
  const palmFor=(pe,pw,th)=>{ // palm normal in world-bind frame for given twists at swing th
    const Ru=q.mul(q.axis([1,0,0],-th*D2R),Ralign);
    const Rh=q.axis(hinge,flexSign*flexAt(th)*D2R);
    const Rpe=q.axis(dFo,proSign(dFo)*pe*D2R),Rpw=q.axis(dHa,proSign(dHa)*pw*D2R);
    return q.rot(q.mul(Ru,q.mul(Rh,q.mul(Rpe,Rpw))),nPalmB);};
  const want=v.norm([-s*Math.cos(PALM_BACK*D2R),0,-Math.sin(PALM_BACK*D2R)]);
  let best=null;for(let tot=-60;tot<=150;tot+=0.5){const n=palmFor(tot*PE_SHARE,tot*(1-PE_SHARE),0);const h=[n[0],0,n[2]];const e=v.dot(v.norm(h),want);if(!best||e>best.e)best={tot,e};}
  const PE=best.tot*PE_SHARE,PW=best.tot*(1-PE_SHARE);
  const Rpe=q.axis(dFo,proSign(dFo)*PE*D2R),Rpw=q.axis(dHa,proSign(dHa)*PW*D2R);
  const wAxis=v.norm(v.cross(dHa,nPalmB));const wSign=q.rot(q.axis(wAxis,0.2),dHa).reduce((a,x,i)=>a+x*nPalmB[i],0)>v.dot(dHa,nPalmB)?1:-1;
  const Rwf=q.axis(wAxis,wSign*WFLEX*D2R);
  const keysUp=[],keysFo=[],keysHa=[];
  const thetaAt=ph=>-AMP*Math.cos(2*Math.PI*ph+leg.phase);
  const Lfo_of=th=>q.mul(q.inv(Bup),q.mul(q.mul(q.axis(hinge,flexSign*flexAt(th)*D2R),Rpe),Bfo));
  const Lha=q.mul(q.inv(Bfo),q.mul(q.mul(Rpw,Rwf),Bha));
  const prevE={};
  const euler=(name,qq)=>{let e=q.toEuler(qq);const p=prevE[name];if(p)e=e.map((x,i)=>{while(x-p[i]>180)x-=360;while(x-p[i]<-180)x+=360;return x;});prevE[name]=e;return e.map(x=>+x.toFixed(2));};
  for(let k=0;k<KEYS;k++){const ph=k/KEYS;const th=thetaAt(ph);
    const L=locals(g,ph);
    const Lup=q.mul(q.inv(Bsh),q.mul(q.mul(q.axis([1,0,0],-th*D2R),Ralign),Bup));
    keysUp.push({at:+ph.toFixed(4),turn:euler('up',q.mul(q.inv(L[iUp].r),Lup))});
    keysFo.push({at:+ph.toFixed(4),turn:euler('fo',q.mul(q.inv(L[iFo].r),Lfo_of(th)))});
    keysHa.push({at:+ph.toFixed(4),turn:euler('ha',q.mul(q.inv(L[iHa].r),Lha))});
  }
  out['mixamorig:'+side+'Arm']=keysUp;out['mixamorig:'+side+'ForeArm']=keysFo;out['mixamorig:'+side+'Hand']=keysHa;
  // fingers
  // Пальцы ставятся от прямой позы привязки: сгиб каждого сустава к ладони на CURL[палец][сустав] градусов,
  // веер сводится к среднему пальцу на SPREAD_CUT, большой палец подводится к указательному на THUMB_IN.
  // Сгиб клипа не берётся: клип держит кулак, и доля от него давала крючок у основания пальцев.
  const fingerPos=n=>B[id(`${side}Hand${n}`)].p;
  const midDir=v.norm(v.sub(fingerPos('Middle2'),fingerPos('Middle1')));
  for(const f of ['Index','Middle','Ring','Pinky','Thumb'])for(const jn of [1,2,3]){
    const name=`${side}Hand${f}${jn}`;const i=id(name);
    const dir=v.norm(jn<3?v.sub(fingerPos(f+(jn+1)),fingerPos(f+jn)):v.sub(fingerPos(f+3),fingerPos(f+2)));
    let hinge=v.norm(v.cross(dir,nPalmB));if(v.dot(q.rot(q.axis(hinge,0.2),dir),nPalmB)<v.dot(dir,nPalmB))hinge=v.scale(hinge,-1);
    let R=q.axis(hinge,CURL[f][jn-1]*D2R);
    if(jn===1){const toward=f==='Thumb'?v.norm(v.sub(fingerPos('Index2'),fingerPos('Index1'))):midDir;
      const cut=f==='Thumb'?THUMB_IN:SPREAD_CUT;const ang=Math.acos(Math.min(1,v.dot(dir,toward)));
      if(ang>1e-3){const ax=v.norm(v.cross(dir,toward));R=q.mul(R,q.axis(ax,ang*cut));}}
    const L=q.mul(q.inv(B[g.parent[i]].r),q.mul(R,B[i].r));
    out['mixamorig:'+name]=q.toEuler(q.mul(q.inv(locals(g,0)[i].r),L)).map(x=>+x.toFixed(2));}
  report[side]={s,legPhaseDeg:+(leg.phase/D2R).toFixed(1),hingeFlexSign:flexSign,palmBind:nPalmB.map(x=>+x.toFixed(2)),pronationTotal:best.tot,palmMatch:+best.e.toFixed(3),PE,PW,roll:ROLL};
}
const legs=legCorrections(g,P);Object.assign(out,legs.out);
// toe clearance with exact corrections
for(const side of ['Left','Right']){const ks=out['mixamorig:'+side+'UpLeg'],kk=out['mixamorig:'+side+'Leg'];const mins=[];ks.forEach((k,i)=>{const L=locals(g,k.at);const u=id(side+'UpLeg'),n=id(side+'Leg');L[u]={...L[u],r:q.mul(L[u].r,q.fromEuler(k.turn))};L[n]={...L[n],r:q.mul(L[n].r,q.fromEuler(kk[i].turn))};const G=globals(g,L,root);mins.push(+Math.min(G[id(side+'ToeBase')].p[1],G[id(side+'Foot')].p[1]).toFixed(3));});report[side].toeAnkleMinY=mins.join(' ');}
console.log(JSON.stringify(report));
if(write){const m=JSON.parse(fs.readFileSync(motionsPath,'utf8'));const e=m['ходьба_героя'];e.bones=out;fs.writeFileSync(motionsPath,(JSON.stringify(m,null,2)+'\n').replace(/\n/g,'\r\n'));console.log('written');}
